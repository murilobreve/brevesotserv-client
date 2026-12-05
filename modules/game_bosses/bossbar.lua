-- The boss bar (the owner, 2026-11-29: "uma barra no meio superior, que nem
-- no Skyrim, com o life dele, porcentagem de vida, a imagem do boneco, se é
-- Mythos ou não; não no bicho, porque no bicho remete muito a um monstro").
--
-- The server (scripts/custom/boss_bar.lua) tells the players of a lever's
-- fight which boss it is, over the Bosses window's opcode:
--   { action = 'bar', id, name, diff, tier, outfit, hp }         the boss
--   { action = 'bar', id, hp }                                   its health
--   { action = 'bar', off = 1 }                                  no boss
-- once a second; between two of those the bar follows the creature itself
-- when it is on the screen (onHealthPercentChange).
BossBar = {}

local bar
local current -- { id, hp }

-- the fight's difficulty, or the roulette's tier of a Boss Roleta
local DIFFS = { heroic = { 'HEROICO', '#b9a3ff' }, mythic = { 'MYTHOS', '#ff7b7b' } }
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

function BossBar.hide()
    current = nil
    if bar and not bar:isDestroyed() then
        bar:hide()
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
        bar.name:setText(tostring(data.name))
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
        bar.tag:setText(tag and tag[1] or '')
        bar.tag:setColor(tag and tag[2] or '#c0c0c0')
        bar:show()
        bar:raise()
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
    if bar and not bar:isDestroyed() then
        bar:destroy()
    end
    bar = nil
end
