-- The boss bar (the owner, 2026-11-29: "uma barra no meio superior, que nem
-- no Skyrim, com o life dele, porcentagem de vida, a imagem do boneco, se é
-- Mythos ou não; não no bicho, porque no bicho remete muito a um monstro").
--
-- The server (scripts/custom/boss_bar.lua) tells the players of a lever's
-- fight which boss it is, over the Bosses window's opcode:
--   { action = 'bar', id, name, diff, tier, outfit, hp }         the boss
--   { action = 'bar', id, hp }                                   its health
--   { action = 'bar', off = 1 }                                  no boss
--   { action = 'bar', id, wound, wpct, wheal, wsecs }            a task boss's
--     open wound on this player: a small chip in his language ("Ferida x8:
--     dano +120%, cura -50%"), gone after wsecs (TaskArena.barWound)
-- A task boss's room puts its clock and its exit on the bar's line
-- (BossBar.setRoom, game_hunttasks/taskboss.lua), so the corner chip does
-- not name the boss a second time.
-- once a second; between two of those the bar follows the creature itself
-- when it is on the screen (onHealthPercentChange).
BossBar = {}

local bar
local current -- { id, hp }
local woundEvent

local function portuguese()
    local locales = modules.client_locales
    local locale = locales and locales.getCurrentLocale and locales.getCurrentLocale()
    return locale == nil or locale.name == 'pt'
end

local function say(pt, en, ...)
    return string.format(portuguese() and pt or en, ...)
end

-- the fight's difficulty, or the roulette's tier of a Boss Roleta
-- (Normal / Difícil / Insano, the game's one ladder: the owner, 2026-12-06,
-- D2 of Phase 1; they were HEROICO and MYTHOS. Written in capitals here:
-- string.upper knows no accent)
-- (Latin-1 bytes: the fonts draw one glyph per byte, and a UTF-8 'Í' came
-- out as two glyphs, QA 2026-12-13)
local DIFFS = { heroic = { 'DIF\205CIL', '#b9a3ff', 'HARD' }, mythic = { 'INSANO', '#ff7b7b', 'INSANE' } }
local TIERS = {
    pale = { 'PALE', '#c9d6e3' }, ashen = { 'ASHEN', '#a7adb5' }, obsidian = { 'OBSIDIAN', '#a98bff' },
    deathlord = { 'LORD OF DEATH', '#ff6b6b' },
}

-- the colours of a creature's health bar in Tibia
local function healthColor(percent)
    if percent > 92 then
        return '#00bc00'
    elseif percent > 60 then
        return '#50a150'
    elseif percent > 30 then
        return '#a1a100'
    elseif percent > 8 then
        return '#bf0a0a'
    elseif percent > 3 then
        return '#910f0f'
    end
    return '#850c0c'
end

local function ensure()
    if bar and not bar:isDestroyed() then
        return bar
    end
    local map = modules.game_interface and modules.game_interface.getMapPanel()
    if not map then
        return nil
    end
    bar = g_ui.createWidget('BossTopBar', map)
    bar:addAnchor(AnchorTop, 'parent', AnchorTop)
    bar:addAnchor(AnchorHorizontalCenter, 'parent', AnchorHorizontalCenter)
    bar:setMarginTop(8)
    bar:hide()
    return bar
end

local function setHealth(percent)
    if not bar or bar:isDestroyed() or not current then
        return
    end
    percent = math.max(0, math.min(100, math.floor(tonumber(percent) or 0)))
    current.hp = percent
    local track = bar.track
    -- (the track's 1 px bevel and the fill's 1 px margin on each side)
    local room = math.max(0, track:getWidth() - 2)
    track.fill:setWidth(math.floor(room * percent / 100 + 0.5))
    track.fill:setBackgroundColor(healthColor(percent))
    track.percent:setText(percent .. '%')
end

local BAR_WIDTH, BAR_MAX = 430, 600 -- the box's width, and how wide a long line may make it
local NAME_LEFT = 54 -- the name's left edge: the portrait (6 + 40) and its gap

-- the name's line: name, the wound, ..., the room's clock, the tier or the
-- task's skulls. The box widens for a long line (up to BAR_MAX, never past
-- the map) and the name is cut last ("..."; whole in the tooltip): a long
-- name with a wound and a clock wrote them over the tier (QA 2026-12-13)
local function fitLine(right)
    local full = bar.fullName or bar.name:getText()
    bar.name:setText(full)
    local wound = bar.wound:isVisible() and (bar.wound:getTextSize().width + 10) or 0
    local clock = bar.clock:getText() ~= '' and (bar.clock:getTextSize().width + 10) or 0
    local need = NAME_LEFT + bar.name:getTextSize().width + wound + clock + right
    local map = bar:getParent()
    local most = BAR_MAX
    if map then
        most = math.max(BAR_WIDTH, math.min(BAR_MAX, map:getWidth() - 16))
    end
    local width = math.max(BAR_WIDTH, math.min(most, need))
    if bar:getWidth() ~= width then
        bar:setWidth(width)
        -- the corners' boxes step under a wider bar (tasktier.lua)
        local tasks = modules.game_hunttasks
        if tasks and tasks.TaskTier and tasks.TaskTier.placeCorners then
            addEvent(tasks.TaskTier.placeCorners)
        end
    end
    local room = width - NAME_LEFT - wound - clock - right
    if bar.name:getTextSize().width > room then
        local cut = full
        while #cut > 3 and bar.name:getTextSize().width > room do
            cut = cut:sub(1, -2):gsub('%s+$', '')
            bar.name:setText(cut .. '...')
        end
    end
    bar.name:setTooltip(bar.name:getText() ~= full and full or '')
end

-- the right side of the bar: the room's clock left of the task's skulls, the
-- track short of the exit button
local function layoutRight()
    if not bar or bar:isDestroyed() then
        return
    end
    local right = 8
    if bar.taskChip and not bar.taskChip:isDestroyed() and bar.taskChip:isVisible() then
        right = right + bar.taskChip:getWidth() + 10
    elseif bar.tag:getText() ~= '' then
        right = right + bar.tag:getTextSize().width + 10
    end
    bar.clock:setMarginRight(right)
    bar.track:setMarginRight(bar.leave:isVisible() and (bar.leave:getWidth() + 14) or 8)
    fitLine(right)
    -- (the fill's width follows the track's)
    if current then
        local percent = current.hp
        addEvent(function()
            if bar and not bar:isDestroyed() and current and current.hp == percent then
                local room = math.max(0, bar.track:getWidth() - 2)
                bar.track.fill:setWidth(math.floor(room * percent / 100 + 0.5))
            end
        end)
    end
end

local function setWound(stacks, pct, seconds, cut)
    if woundEvent then
        removeEvent(woundEvent)
        woundEvent = nil
    end
    if not bar or bar:isDestroyed() then
        return
    end
    stacks = tonumber(stacks) or 0
    if stacks <= 0 then
        bar.wound:hide()
        layoutRight()
        return
    end
    -- (a server from before 2026-12-29 does not send the healing's cut)
    cut = tonumber(cut) or 0
    if cut > 0 then
        bar.wound:setText(say('Ferida x%d: dano +%d%%, cura -%d%%', 'Wound x%d: damage +%d%%, healing -%d%%', stacks, tonumber(pct) or 0, cut))
    else
        bar.wound:setText(say('Ferida x%d: dano +%d%%', 'Wound x%d: damage +%d%%', stacks, tonumber(pct) or 0))
    end
    bar.wound:setTooltip(say('Cada marca que te acerta abre mais a ferida: o boss te causa mais dano e sua cura rende menos. Some se nada te acertar por %d s.',
        'Each mark that hits you opens the wound further: the boss deals you more damage and your healing does less. It closes when nothing hits you for %d s.', tonumber(seconds) or 15))
    bar.wound:show()
    layoutRight()
    woundEvent = scheduleEvent(function()
        woundEvent = nil
        if bar and not bar:isDestroyed() then
            bar.wound:hide()
            layoutRight()
        end
    end, math.max(1, tonumber(seconds) or 15) * 1000)
end

function BossBar.isShown()
    return current ~= nil and bar ~= nil and not bar:isDestroyed() and bar:isVisible()
end

-- a task boss's room: its clock ("Luta 5:37") and its button ("Sair da
-- sala") on the bar; nil text clears both
function BossBar.setRoom(text, button, onClick, enabled)
    if not bar or bar:isDestroyed() then
        return
    end
    bar.clock:setText(text or '')
    bar.leave:setVisible(text ~= nil and button ~= nil)
    if button then
        bar.leave:setText(button)
        -- (the HUD kit's button: 12 px each side of the word)
        bar.leave:setWidth(math.max(70, bar.leave:getTextSize().width + 24))
        bar.leave:setEnabled(enabled ~= false)
        bar.leave.onClick = onClick
    end
    layoutRight()
end

local function changed()
    local tasks = modules.game_hunttasks
    if tasks and tasks.TaskBuild and tasks.TaskBuild.refreshBosses then
        tasks.TaskBuild.refreshBosses()
    end
    -- the corners' boxes step under the bar, or back up (tasktier.lua)
    if tasks and tasks.TaskTier and tasks.TaskTier.placeCorners then
        addEvent(tasks.TaskTier.placeCorners)
    end
end

function BossBar.hide()
    local was = current ~= nil
    current = nil
    setWound(0)
    if bar and not bar:isDestroyed() then
        BossBar.setRoom(nil)
        bar:hide()
    end
    if was then
        changed()
    end
end

-- the server's "bar"
function BossBar.onData(data)
    if data.off then
        BossBar.hide()
        return
    end
    local id = tonumber(data.id)
    if not id then
        return
    end
    if data.wound then
        if current and current.id == id then
            setWound(data.wound, data.wpct, data.wsecs, data.wheal)
        end
        return
    end
    if data.name then
        if not ensure() then
            return
        end
        current = { id = id, hp = 100 }
        local raw = data.outfit or {}
        bar.portrait.creature:setOutfit({
            type = raw[1] or 0, head = raw[2] or 0, body = raw[3] or 0, legs = raw[4] or 0, feet = raw[5] or 0,
            addons = raw[6] or 0, auxType = raw[7] or 0, mount = 0,
        })
        bar.fullName = tostring(data.name)
        bar.name:setText(bar.fullName)
        local tag = DIFFS[data.diff] or TIERS[data.tier]
        -- a task's boss: its difficulty's skulls and word (game_hunttasks'
        -- TaskTier), not a lever's Heroico / Mythos
        local tier = data.task and modules.game_hunttasks and modules.game_hunttasks.TaskTier
        if tier then
            tag = nil
            if not bar.taskChip or bar.taskChip:isDestroyed() then
                bar.taskChip = g_ui.createWidget('TaskTierChip', bar)
                bar.taskChip:addAnchor(AnchorTop, 'name', AnchorTop)
                bar.taskChip:addAnchor(AnchorRight, 'parent', AnchorRight)
                bar.taskChip:setMarginTop(1)
                bar.taskChip:setMarginRight(8)
            end
            tier.fill(bar.taskChip, data.task)
            bar.taskChip:show()
        elseif bar.taskChip and not bar.taskChip:isDestroyed() then
            bar.taskChip:hide()
        end
        bar.tag:setText(tag and ((tag[3] and not portuguese()) and tag[3] or tag[1]) or '')
        bar.tag:setColor(tag and tag[2] or '#c0c0c0')
        setWound(0)
        layoutRight()
        bar:show()
        bar:raise()
        changed()
        -- the boss comes: a Mythos or a Heroico one, a Lord of Death, a rare tier
        local sound = data.diff == 'mythic' and 'mythic' or data.diff == 'heroic' and 'heroic' or data.tier == 'deathlord' and 'deathlord' or data.tier and 'rare'
        if sound then
            MythosSound.event(sound)
        end
    end
    if current and current.id == id and data.hp then
        setHealth(data.hp)
    end
end

local function onHealthPercentChange(creature, percent)
    if current and creature:getId() == current.id then
        setHealth(percent)
    end
end

function BossBar.init()
    g_ui.importStyle('bossbar')
    connect(Creature, { onHealthPercentChange = onHealthPercentChange })
    connect(g_game, { onGameEnd = BossBar.hide })
end

function BossBar.terminate()
    disconnect(Creature, { onHealthPercentChange = onHealthPercentChange })
    disconnect(g_game, { onGameEnd = BossBar.hide })
    current = nil
    if woundEvent then
        removeEvent(woundEvent)
        woundEvent = nil
    end
    if bar and not bar:isDestroyed() then
        bar:destroy()
    end
    bar = nil
end
