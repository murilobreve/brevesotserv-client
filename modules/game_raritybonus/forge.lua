-- Roleta de Raridade (forge.otui): four tabs, the rare items on the left
-- (worn on top, the backpack's below; a hover shows an item's card, a click
-- picks it).
--   Roll: the item, the reel and one line per bonus slot of its grade (a lock
--     keeps one bonus, for gold). The reel starts on the click, before the
--     server's answer, and never jumps: with the answer it goes on to the
--     first bonus, slows down and stops; the bonus lights up, its number runs
--     up on its line, and the reel goes for the next one. A click skips.
--     Every bonus that can come, the likeliest first, is behind "Ver chances".
--   Upgrade: the item, its next grade, the odds as a strip and the price; a
--     needle runs over the strip and stops on the roll. It stops at
--     Legendarius (the server's `topMade`): no upgrade makes a Mythicus.
--   Break down: many items at once for Rarity XP (breakmany.lua).
--   My bonuses: the totals of what is worn.
-- The server (scripts/rarity/bonus_window.lua, extended opcode 123) rolls;
-- the window only shows, and says when it stopped (PrizeReel.ended): until
-- then the item stays as it was. raritybonus.lua routes the opcode here.
-- One timer (tick), only while something moves.

Forge = {}

local OPCODE = 123
local ANSWER_TIMEOUT = 8000

local GRADES = {
    uncommon  = { label = 'Communis',    color = '#5fc36e', pips = 1 },
    rare      = { label = 'Rarus',       color = '#5a9bff', pips = 2 },
    epic      = { label = 'Praeclarus',  color = '#b77cff', pips = 3 },
    legendary = { label = 'Legendarius', color = '#f0a33c', pips = 4 },
    mythic    = { label = 'Mythicus',    color = '#f2eeff', pips = 5 },
    -- a unique item (the server's scripts/rarity/unique.lua): it comes as it
    -- is and stays so (rerollCost 0, no upgrade, no dismantle, no lock)
    unique    = { label = 'Unicus',      color = '#ff6a2c', pips = 6 },
}

-- where a roll fell in its range: name and colour
local QUALITY = {
    { 0.999, 'Perfect', '#ffd75f' },
    { 0.85, 'Excellent', '#6fb2ff' },
    { 0.6, 'Good', '#7fd36a' },
    { 0.3, 'Average', '#e2e2e2' },
    { 0, 'Weak', '#9a9a9a' },
}

-- a picture for each bonus on the reel (images/forge/bonus,
-- cut from the client's imbuement icons): the element ones by their
-- element, the rest by kind
local BONUS_ICONS = {
    critical_chance = 'crit', critical_damage = 'crit', perfect_shot = 'crit', executioner = 'crit', onslaught = 'crit',
    spell_damage = 'flame_phys', physical_resist = 'shield_phys', reflect = 'shield_phys',
    life_leech = 'life', max_health = 'life', health_regen = 'life', mending = 'life', emergency_heal = 'life',
    ally_heal = 'life', vital_barrier = 'life', vanguard = 'life',
    mana_leech = 'mana', max_mana = 'mana', mana_regen = 'mana',
    melee_skill = 'sword', sword_skill = 'sword', attack = 'sword', axe_skill = 'axe', cleave = 'axe',
    club_skill = 'club', fist_skill = 'fist', distance_skill = 'bow', hit_chance = 'bow', long_shot = 'bow',
    shoot_range = 'bow', splinter = 'bow', ammo_saver = 'bow', quiver_slots = 'bow', magic_level = 'wand', magic_level_pct = 'wand', wand_damage = 'wand',
    amplification = 'wand', transcendence = 'wand', armor = 'shield', defense = 'shield', dodge = 'shield',
    speed = 'wings', attack_speed = 'wings', cooldown_reduction = 'wings', cooldown_chance = 'wings',
    momentum = 'boots', tier_momentum = 'boots', loot = 'backpack', rarity_find = 'backpack', experience = 'backpack',
}
for _, element in ipairs({ 'fire', 'ice', 'energy', 'earth', 'holy', 'death' }) do
    BONUS_ICONS[element .. '_resist'] = 'shield_' .. element
    BONUS_ICONS[element .. '_pierce'] = 'flame_' .. element
    BONUS_ICONS[element .. '_spell_damage'] = 'flame_' .. element
end

-- the reel's cells: the colour of the bar, by what the bonus is (its icon):
-- attack and weapon skills, magic, plain defence, life, mana, speed and
-- gains, and each element in its own colour
local FAMILY_COLORS = {
    attack = '#b5594a', magic = '#8a8296', defense = '#5b84a8', life = '#c0566f', mana = '#5272c4', utility = '#b8924a',
    fire = '#d9713a', earth = '#5fa35f', energy = '#a366c4', ice = '#5fa9c9', holy = '#d6b356', death = '#7a7488',
    phys = '#8c979f',
}
local ICON_FAMILY = {
    crit = 'attack', sword = 'attack', axe = 'attack', club = 'attack', fist = 'attack', bow = 'attack',
    wand = 'magic', shield = 'defense', life = 'life', mana = 'mana',
    wings = 'utility', boots = 'utility', backpack = 'utility',
}
local function familyColor(iconName)
    -- shield_fire, flame_ice...: the element after the underscore
    return FAMILY_COLORS[ICON_FAMILY[iconName] or iconName:match('_(%a+)$')] or FAMILY_COLORS.magic
end

-- The reel. It moves at REEL_SPEED (pixels per millisecond) from the click
-- on, and slows down as a cube, so the speed never jumps: a stop of `ms`
-- takes REEL_SPEED * ms / 3 pixels. The server waits these long at the most
-- (FIRST_MS and NEXT_MS in bonus_window.lua).
local CELL, PITCH = 96, 100
local REEL_SPEED = 2.4
local REEL_START = 160       -- from still to its speed
local STOP_FIRST, STOP_NEXT = 2300, 1200
local OFF_MIDDLE = 26        -- it stops this far from the cell's middle, at most...
local GLIDE_MS = 240         -- ...and glides to it
local VALUE_MS = 420         -- the number running up on its line
local LOOP_LEAST, LOOP_MOST = 10, 18 -- cells of the strip before it repeats
local FRAME_MS = 25
-- how long a bonus is looked at, and how strong its light: the better the
-- roll, the more (by the quality's place in QUALITY: Perfect first)
local LOOK = {
    { ms = 1300, light = 0.75, beats = 2 },
    { ms = 1000, light = 0.65, beats = 1 },
    { ms = 750, light = 0.55, beats = 1 },
    { ms = 660, light = 0.45, beats = 1 },
    { ms = 600, light = 0.32, beats = 1 },
}

local window
local data -- the last summary from the server
local items, bySlot = {}, {}
local totalsByKey = {}
local selected -- slotId of the item shown
local tab = 'roll'
local requestedTab
local manyOn = false -- the tab "Break down" shows: its list was asked for
function Forge.requestTab(name)
    requestedTab = (name == 'roll' or name == 'up' or name == 'many' or name == 'totals') and name or nil
end
local seals = {} -- slotId -> bonus key kept on the next roll
local deltas = {} -- after a roll: bonus index -> change (number or 'new')
local deltaSlot
local showOdds = false -- the odds over the reel
local rarityXp, gold = 0, 0
local confirmBox
local answerEvent
local pendingData -- a refresh that came in while an animation runs

local roll -- { phase = 'wait'|'spin'|'look', slot, before, lock, after, order, k, ... }
local asc -- { phase = 'forging', slot, offer, fromKey, gold, xp, breakChance, pos, answer, ... }
local result -- the Upgrade's result screen
-- protection against breaking chosen on the Upgrade page, in percent (0: none,
-- 100: the item cannot break), and the item it was chosen for
local protect, protectSlot = 0, nil
local SKIP_AFTER = 500 -- ms of a spin before a click skips it
local PROTECT = { 0, 25, 50, 75, 100 } -- percent, the steps of the Upgrade page
local tickEvent
local effects = {} -- what fades or counts now: { widget, from, ms, step(widget, 0..1) }

-- ---------------------------------------------------------------------------
-- small helpers, shared with raritybonus.lua
-- ---------------------------------------------------------------------------

function Forge.send(request)
    local protocol = g_game.getProtocolGame()
    if protocol then
        protocol:sendExtendedJSONOpcode(OPCODE, request)
    end
end

-- 12 -> "12", 14.4 -> "14.4"
function Forge.number(value)
    value = tonumber(value) or 0
    if math.floor(value) == value then
        return tostring(math.floor(value))
    end
    return oneDecimal(value)
end
local number = Forge.number

-- 25000000 -> "25kk", 3500000 -> "3.5kk", 800000 -> "800k"
function Forge.formatGold(value)
    value = tonumber(value) or 0
    if value >= 1000000 then
        local kk = value / 1000000
        return (math.floor(kk) == kk and string.format('%d', kk) or oneDecimal(math.floor(kk * 10) / 10)) .. 'kk'
    elseif value >= 1000 then
        return string.format('%dk', math.floor(value / 1000))
    end
    return tostring(value)
end
local formatGold = Forge.formatGold

function Forge.titleCase(text)
    -- a Latin-1 letter is no %a (a unique's name, "Cora\231\227o" came out
    -- "Cora\231\227O"): such a text has only its words' first letters raised
    if (text or ''):find('[\128-\255]') then
        return (text:gsub('(%S)(%S*)', function(first, rest) return first:upper() .. rest end))
    end
    return ((text or ''):gsub("(%a)([%w']*)", function(first, rest) return first:upper() .. rest end))
end

-- the item's name without the grade and element words the server adds
local SUFFIXES = {
    communis = true, rarus = true, praeclarus = true, legendarius = true, mythicus = true,
    igneus = true, terrenus = true, fulmineus = true, glacialis = true, sacer = true, mortifer = true, corporalis = true,
}
local function titleCase(text)
    local words = {}
    for word in (text or ''):gmatch('%S+') do
        table.insert(words, word)
    end
    while #words > 1 and SUFFIXES[words[#words]:lower()] do
        table.remove(words)
    end
    return Forge.titleCase(table.concat(words, ' '))
end

-- a tooltip in lines of about `width` letters
function Forge.wrapTip(text, width)
    width = width or 56
    local paragraphs = {}
    for paragraph in (text .. '\n'):gmatch('(.-)\n') do
        local lines, line = {}, ''
        for word in paragraph:gmatch('%S+') do
            if line ~= '' and #line + 1 + #word > width then
                table.insert(lines, line)
                line = word
            else
                line = line == '' and word or (line .. ' ' .. word)
            end
        end
        table.insert(lines, line)
        table.insert(paragraphs, table.concat(lines, '\n'))
    end
    return table.concat(paragraphs, '\n')
end

-- what a bonus does: the server's sentence, translated
local function describe(key)
    local entry = totalsByKey[key or '']
    if type(entry) ~= 'table' or type(entry.desc) ~= 'string' or entry.desc == '' then
        return nil
    end
    local args = type(entry.descArgs) == 'table' and entry.descArgs or {}
    return Forge.wrapTip(tr(entry.desc, unpack(args)))
end

-- `warning`: a last paragraph, in red
function Forge.confirm(title, message, callback, warning)
    if confirmBox then
        confirmBox:destroy()
    end
    local function close()
        if confirmBox then
            confirmBox:destroy()
            confirmBox = nil
        end
    end
    confirmBox = displayGeneralBox(title, warning and message .. '\n\n' .. warning or message, {
        { text = tr('Yes'), callback = function() close(); callback() end },
        { text = tr('No'), callback = close },
        anchor = AnchorHorizontalCenter,
    }, function() close(); callback() end, close)
    if warning then
        confirmBox.content:setColoredText('{' .. message .. '\n\n, #c0c0c0}{' .. warning .. ', #ff6b6b}')
    end
end

function Forge.xp()
    return rarityXp
end

-- a bonus the server marks with a sign of its own reads "-30 Damage Taken"
-- (Flat Mitigation); every other one "+N"
local function plus(value, unit, sign)
    -- a negative total turns the sign ("+-12%" was a cost read as a bonus)
    if (tonumber(value) or 0) < 0 then
        return (sign == '-' and '+' or '-') .. number(-value) .. (unit or '')
    end
    return (sign or '+') .. number(value) .. (unit or '')
end

-- A bonus goes by one name in the whole game (gamelib/bonusnames.lua; the
-- client's dictionary has some of those words with another meaning: "Attack"
-- is the menu's "Atacar").
local function bonusName(bonus)
    -- (the Trama's rows come in both languages: labelPt)
    if bonus.labelPt then
        local locale = modules.client_locales and modules.client_locales.getCurrentLocale()
        if not locale or locale.name == 'pt' then
            return bonus.labelPt
        end
    end
    return bonusInLanguage(bonus.label or '')
end

-- the totals mix the items' bonuses with the Opus's: there a bonus has the
-- Opus's Portuguese name, the same as in its window
local function totalName(bonus)
    local vocab = modules.game_trama and modules.game_trama.TramaVocab
    local known = not bonus.labelPt and vocab and vocab.stats[bonus.key or '']
    local locale = modules.client_locales and modules.client_locales.getCurrentLocale()
    if known and (not locale or locale.name == 'pt') then
        return (known[1]:gsub('\195(.)', function(c) return string.char(c:byte() + 64) end))
    end
    return bonusName(bonus)
end

-- what the player's level lets through of a flat bonus, or nil
local function nowText(bonus)
    local now = tonumber(bonus.now)
    if not now then
        return nil
    end
    local full = tonumber(bonus.fullLevel)
    return full and tr('(%s at your level, the full value from level %d)', plus(now, bonus.unit, bonus.sign), full)
        or tr('(%s for your level)', plus(now, bonus.unit, bonus.sign))
end

-- "-4 Dano recebido por golpe": the value and the bonus's one name (the
-- server's sentence for the flat ones was a second name for the same thing),
-- and what the player's level lets through of a flat one now (`short`:
-- without that, for a row that has no room; its tooltip says it)
local function bonusText(bonus, short)
    local text = plus(bonus.value, bonus.unit, bonus.sign) .. ' ' .. bonusName(bonus)
    local now = not short and nowText(bonus)
    if now then
        text = text .. ' ' .. now
    end
    return text
end

-- 0 (lowest roll) to 1 (top) for a bonus, or nil when the server sent none
local function qualityOf(bonus)
    if bonus.perfect then
        return 1
    end
    local q = tonumber(bonus.quality)
    if q then
        return math.max(0, math.min(1, q))
    end
    local min, max, value = tonumber(bonus.min), tonumber(bonus.max), tonumber(bonus.value)
    if min and max and value and max > min then
        return math.max(0, math.min(1, (value - min) / (max - min)))
    end
    return nil
end

local function quality(q, perfect)
    if perfect then
        return QUALITY[1]
    end
    for i = 2, #QUALITY do
        if (q or 0) >= QUALITY[i][1] then
            return QUALITY[i]
        end
    end
    return QUALITY[#QUALITY]
end

local function grade(key)
    return GRADES[key] or GRADES.uncommon
end

-- the item as the inventory shows it: its grade's shader and, from the
-- tooltip the server sends ("#rarity:<grade>" and the element tags), the
-- rarity frame with its gems. `gradeKey` shows it at another grade (the
-- Upgrade's next one)
local function setItem(widget, entry, gradeKey)
    local item = Item.create(entry.itemId or 0, 1)
    if entry.shader and entry.shader ~= '' then
        item:setShader(entry.shader)
    end
    local tooltip = entry.tooltip
    if gradeKey then
        tooltip = '#rarity:' .. gradeKey .. ((tooltip or ''):match('(\n.*)$') or '')
    end
    if tooltip and item.setTooltip then
        item:setTooltip(tooltip)
    end
    widget:setItem(item)
    if ItemsDatabase and ItemsDatabase.setItemRarityFrame then
        ItemsDatabase.setItemRarityFrame(widget, item)
    end
end

-- the game's item card (game_itemcard) on hover, as in the inventory
local function itemCard()
    local itemcard = modules.game_itemcard
    return itemcard and itemcard.showFor and itemcard or nil
end

local function hideCard()
    local itemcard = itemCard()
    if itemcard then
        itemcard.hide()
    end
end

local function hoverCard(widget, entry)
    widget.onHoverChange = function(w, hovered)
        local itemcard = itemCard()
        if not itemcard or type(entry.card) ~= 'table' then
            return
        end
        if hovered then
            itemcard.showFor(entry.card, w)
        else
            itemcard.hide()
        end
    end
end

-- the line at the window's foot: what happened, or what is missing
local STATUS_MAX = 84
local function setStatus(text, color)
    if window then
        text = text or ''
        window.status:setText(#text > STATUS_MAX and (text:sub(1, STATUS_MAX - 3) .. '...') or text)
        window.status:setTooltip(#text > STATUS_MAX and Forge.wrapTip(text) or nil)
        window.status:setColor(color or '#60f860')
    end
end
function Forge.setStatus(text, color)
    setStatus(text, color)
end

local function sameKey(list, key)
    for _, bonus in ipairs(list or {}) do
        if bonus.key == key then
            return bonus
        end
    end
end

local function busy()
    return roll ~= nil or (asc ~= nil and asc.phase == 'forging')
end

local function page()
    return window.body.right
end

-- ---------------------------------------------------------------------------
-- what moves: one timer for the reel, the needle and the lights, stopped when
-- there is nothing left
-- ---------------------------------------------------------------------------

local rollStep, upStep -- set below

local function stopTick()
    if tickEvent then
        removeEvent(tickEvent)
        tickEvent = nil
    end
end

local function stepEffects(now)
    for i = #effects, 1, -1 do
        local effect = effects[i]
        local t = math.max(0, math.min(1, (now - effect.from) / effect.ms))
        if effect.widget:isDestroyed() then
            table.remove(effects, i)
        else
            effect.step(effect.widget, t)
            if t >= 1 then
                table.remove(effects, i)
            end
        end
    end
end

local function tick()
    if not window then
        stopTick()
        return
    end
    local now = g_clock.millis()
    stepEffects(now)
    if roll then
        rollStep(now)
    elseif asc and asc.phase == 'forging' then
        upStep(now)
    end
    if #effects == 0 and not busy() then
        stopTick()
    end
end

local function startTick()
    if not tickEvent then
        tickEvent = cycleEvent(tick, FRAME_MS)
    end
end

local function animate(widget, ms, step)
    step(widget, 0)
    table.insert(effects, { widget = widget, from = g_clock.millis(), ms = ms, step = step })
    startTick()
end

-- every light and number to its end, now
local function endEffects()
    local list = effects
    effects = {}
    for _, effect in ipairs(list) do
        if not effect.widget:isDestroyed() then
            effect.step(effect.widget, 1)
        end
    end
end

-- a light in `color` that comes up fast and goes slowly, `beats` times
local function light(widget, color, strength, ms, beats)
    beats = beats or 1
    if widget:getId() == 'burst' then
        widget:setImageColor(color)
    else
        widget:setBackgroundColor(color)
    end
    animate(widget, ms, function(w, t)
        if t >= 1 then
            w:setOpacity(0)
            return
        end
        local u = (t * beats) % 1
        w:setOpacity(strength * (u < 0.14 and u / 0.14 or ((1 - u) / 0.86) ^ 2))
    end)
end

local AURA = 0.2 -- the light of the stage at rest
local AURA_MORE = 0.14 -- and what the reel adds as it stops
local GLOW = 0.3 -- the light behind an item at rest
local function glow(hero, color, strength, ms)
    hero.glow:setImageColor(color)
    animate(hero.glow, ms, function(w, t)
        local u = t < 0.18 and t / 0.18 or ((1 - t) / 0.82) ^ 2
        w:setOpacity(GLOW + (strength - GLOW) * u)
    end)
end

-- ---------------------------------------------------------------------------
-- the items on the left
-- ---------------------------------------------------------------------------

local function itemTip(entry)
    local lines = { titleCase(entry.name) .. ' (' .. grade(entry.rarity).label .. ')' }
    for _, bonus in ipairs(entry.bonuses or {}) do
        table.insert(lines, bonusText(bonus))
    end
    if entry.bag then
        table.insert(lines, tr('(in the backpack)'))
    end
    return table.concat(lines, '\n')
end

local function pickItem(slot)
    if busy() then
        return
    end
    if confirmBox and slot ~= selected then
        confirmBox:destroy()
        confirmBox = nil
    end
    Forge.closeBreak()
    if slot ~= selected then
        setStatus('')
        deltas, deltaSlot = {}, nil
    end
    selected = slot
    if tab == 'totals' then
        tab = 'roll'
    end
    result = nil
    Forge.refresh()
end

local function fillGrid(grid, list)
    grid:destroyChildren()
    for _, entry in ipairs(list) do
        local w = g_ui.createWidget('ForgeSlot', grid)
        setItem(w.item, entry)
        if entry.slotId == selected then
            w:setBackgroundColor('#585858')
            w:setBorderColor('#c0c0c0')
        end
        if type(entry.card) == 'table' then
            hoverCard(w, entry)
        else
            w:setTooltip(itemTip(entry))
        end
        w.onClick = function() pickItem(entry.slotId) end
    end
end

local function fillItems()
    local left = window.body.left
    local worn, bag = {}, {}
    for _, entry in ipairs(items) do
        table.insert(entry.bag and bag or worn, entry)
    end
    fillGrid(left.wornGrid, worn)
    left.wornGrid:setHeight(math.max(1, math.ceil(#worn / 3)) * 40 - 4)
    hideCard()
    fillGrid(left.bagGrid, bag)
    -- the scrollbar only when the backpack's items need it
    left.bagScroll:setVisible(math.ceil(#bag / 3) * 40 - 4 > left.bagGrid:getHeight())
    -- the count beside the title: the narrow column has no room for words
    left.bagNote:setText('(' .. #bag .. ')')
end

local function fillHero(hero, entry, gradeKey)
    setItem(hero.box.item, entry, gradeKey)
    hero.glow:setImageColor(grade(gradeKey or entry.rarity).color)
    hero.glow:setOpacity(GLOW)
    hoverCard(hero.box, entry)
end

local function fillHead(entry)
    local rp = page().rollPage
    local g = grade(entry.rarity)
    fillHero(rp.hero, entry)
    rp.stage.aura:setImageColor(g.color)
    rp.stage.aura:setOpacity(AURA)
    rp.name:setText(titleCase(entry.name))
    rp.grade:setText(entry.bag and (g.label .. ' ' .. tr('(in the backpack)')) or g.label)
    rp.grade:setColor(g.color)
    rp.grade:setTooltip(entry.finder and tr('Found by you: +20%') or nil)
end

-- ---------------------------------------------------------------------------
-- Roll: the reel
-- ---------------------------------------------------------------------------

-- `loop`: the bonuses in the order they pass; the strip has them once and
-- then the first ones again, so it goes round by its margin alone
-- `offset`: how far it has gone; `slot`, `key`: what it was made for
local reel = { loop = {}, offset = 0 }

local function bonusIcon(key, size)
    return '/game_raritybonus/images/forge/bonus/s' .. size .. '/' .. (BONUS_ICONS[key or ''] or 'wand')
end

local function fillCell(cell, entry)
    cell.icon:setImageSource(bonusIcon(entry.key, 40))
    cell.name:setText(bonusName(entry))
    cell.bar:setBackgroundColor(familyColor(BONUS_ICONS[entry.key or ''] or 'wand'))
    local span = entry.min and (number(entry.min) .. (entry.unit or '') .. ' - ' .. number(entry.max) .. (entry.unit or '')) or ''
    cell:setTooltip(bonusName(entry) .. (span ~= '' and ('\n' .. span) or ''))
end

local function restCells(opacity)
    for _, cell in ipairs(page().rollPage.reel.strip:getChildren()) do
        cell:setOpacity(opacity)
        cell:setBorderColor('#272727')
        cell.flash:setOpacity(0)
    end
    page().rollPage.reel.burst:setOpacity(0)
end

local function loopWidth()
    return math.max(1, #reel.loop) * PITCH
end

local function placeReel()
    page().rollPage.reel.strip:setMarginLeft(-math.floor(reel.offset % loopWidth() + 0.5))
end

local function reelWidth()
    local width = page().rollPage.reel:getWidth()
    return width > 0 and width or 516
end

-- the offset that puts cell `index` of the loop under the mark
local function offsetOf(index)
    return (index - 1) * PITCH + CELL / 2 - reelWidth() / 2
end

-- the pool in an order of its own (always the same for an item: it does not
-- shuffle under the player's eyes), without the bonus kept
local function buildReel(entry)
    local lock = seals[entry.slotId]
    local key = table.concat({ entry.slotId, entry.itemId or 0, entry.rarity or '', #(entry.pool or {}), lock or '' }, ':')
    if reel.key == key then
        return
    end
    reel.key, reel.offset = key, 0
    local pool = {}
    for _, bonus in ipairs(entry.pool or {}) do
        if bonus.key ~= lock then
            table.insert(pool, bonus)
        end
    end
    if #pool == 0 then
        -- (a unique: its own bonuses, that never change)
        for _, bonus in ipairs(entry.bonuses or {}) do
            table.insert(pool, bonus)
        end
    end
    local seed = tonumber(entry.itemId) or 7
    for i = #pool, 2, -1 do
        seed = (seed * 1103 + 12345) % 65536
        local j = seed % i + 1
        pool[i], pool[j] = pool[j], pool[i]
    end
    local loop = {}
    while #pool > 0 and #loop < math.max(LOOP_LEAST, math.min(LOOP_MOST, #pool)) do
        table.insert(loop, pool[#loop % #pool + 1])
    end
    reel.loop = loop
    local strip = page().rollPage.reel.strip
    local count = #loop > 0 and (#loop + math.ceil(reelWidth() / PITCH) + 1) or 0
    while strip:getChildCount() < count do
        g_ui.createWidget('ForgeCell', strip)
    end
    strip:setWidth(math.max(1, count * PITCH))
    for i, cell in ipairs(strip:getChildren()) do
        cell:setVisible(i <= count)
        if i <= count then
            fillCell(cell, loop[(i - 1) % #loop + 1])
        end
    end
    restCells(entry.unique and 0.5 or 0.8)
    -- at rest one cell stands under the mark, never the gap between two
    reel.offset = #loop > 0 and offsetOf(math.min(3, #loop)) or 0
    placeReel()
end

-- the cell of the loop with this bonus: the next one the reel comes to; one
-- not on the strip (a long pool shows only some) takes the place of a cell
-- far from the box
local function cellOf(bonus)
    local width = loopWidth()
    local best, bestAhead
    for i, entry in ipairs(reel.loop) do
        if entry.key == bonus.key then
            local ahead = (offsetOf(i) - reel.offset) % width
            if not best or ahead < bestAhead then
                best, bestAhead = i, ahead
            end
        end
    end
    if best then
        return best
    end
    local n = #reel.loop
    local index = (math.floor((reel.offset % width + reelWidth()) / PITCH) + 2) % n + 1
    reel.loop[index] = bonus
    for i, cell in ipairs(page().rollPage.reel.strip:getChildren()) do
        if cell:isVisible() and (i - 1) % n + 1 == index then
            fillCell(cell, bonus)
        end
    end
    return index
end

-- the cell under the mark, now
local function cellUnderMark()
    local index = math.floor((reel.offset % loopWidth() + reelWidth() / 2) / PITCH) + 1
    return page().rollPage.reel.strip:getChildByIndex(index)
end

-- the reel sets off (at once, whatever the server is doing)
local function reelStart(now)
    roll.from, roll.startedAt, roll.stopAt = reel.offset, now, nil
    restCells(1)
end

-- it knows where to stop: at its speed until the slowing down fits exactly
local function reelStop(now, bonus, ms)
    local path = REEL_SPEED * ms / 3
    local index = cellOf(bonus)
    roll.middle = offsetOf(index)
    local full = roll.startedAt + REEL_START          -- when it has its speed
    local at = roll.from + REEL_SPEED * REEL_START / 2 -- and where
    local since = math.max(0, now - full)
    local there = at + REEL_SPEED * since
    local off = math.random(-OFF_MIDDLE, OFF_MIDDLE)
    local target = roll.middle + off
    -- the first time round that leaves room to slow down
    target = target + math.ceil((there + path - target) / loopWidth()) * loopWidth()
    roll.target, roll.middle, roll.path, roll.stopMs = target, target - off, path, ms
    roll.stopAt = full + (target - path - at) / REEL_SPEED
end

-- where it is; true when it has stopped
local function reelMove(now)
    local el = now - roll.startedAt
    local done = false
    if el < REEL_START then
        reel.offset = roll.from + REEL_SPEED * el * el / (2 * REEL_START)
    elseif not roll.stopAt or now < roll.stopAt then
        reel.offset = roll.from + REEL_SPEED * (REEL_START / 2 + el - REEL_START)
    else
        local t = math.min(1, (now - roll.stopAt) / roll.stopMs)
        reel.offset = roll.target - roll.path * (1 - t) ^ 3
        -- the stage gets lighter while it slows down
        page().rollPage.stage.aura:setOpacity(AURA + AURA_MORE * t)
        done = t >= 1
    end
    placeReel()
    local under = math.floor((reel.offset + reelWidth() / 2) / PITCH)
    if under ~= roll.under then
        roll.under = under
        if now - (roll.tickAt or 0) >= 70 then
            roll.tickAt = now
            MythosSound.play('tick', 0.35)
        end
    end
    return done
end

-- the landing is lit in the item's grade; how strong and how long says how
-- good the bonus is
local function stageColor(color, slot)
    local holder = bySlot[slot]
    return holder and grade(holder.rarity).color or color
end

-- the bonus under the mark lights up, the others go back in the dark
local function lightCell(cell, color, look)
    for _, other in ipairs(page().rollPage.reel.strip:getChildren()) do
        if other ~= cell then
            other:setOpacity(0.3)
        end
    end
    if not cell then
        return
    end
    cell:setBorderColor(color)
    light(cell.flash, color, look.light, look.ms, look.beats)
    light(page().rollPage.reel.burst, color, look.light, look.ms, look.beats)
    animate(cell.icon, 300, function(icon, t)
        local size = 36 + math.floor(12 * math.sin(math.pi * t) * (1 - t * 0.5) + 0.5)
        icon:setSize({ width = size, height = size })
    end)
end

-- ---------------------------------------------------------------------------
-- Roll: the lines and the price
-- ---------------------------------------------------------------------------

-- its grade has room for two bonuses: the lines keep the lock's place and the
-- gold stays on top whatever came out, so nothing jumps after a spin
local function mayLock(entry)
    return entry and not entry.unique and (tonumber(entry.maxBonuses) or 0) >= 2
end

local function lockable(entry)
    return entry and (tonumber(entry.lockCost) or 0) > 0 and #(entry.bonuses or {}) >= 2
end

local ROWS_HEIGHT, ROW_MOST = 128, 34

-- one line shows `bonus` (nil: a slot with nothing, `waiting` while the reel
-- has not come to it)
local function fillRow(row, entry, bonus, waiting, kept)
    row.waiting = waiting
    row.seal:setVisible(bonus ~= nil and lockable(entry) and (not roll or kept == true))
    local shift = (mayLock(entry) or lockable(entry)) and 24 or 0
    row.icon:setMarginLeft(8 + shift)
    row.icon:setVisible(bonus ~= nil)
    row.text:setMarginLeft((bonus and 36 or 12) + shift)
    row.delta:setText('')
    row.quality:setText('')
    row.meter:setVisible(false)
    row.onClick = nil
    if not bonus then
        row:setBackgroundColor('#00000000')
        row.text:setFont('verdana-11px-antialised')
        row.text:setText(waiting and '?' or tr('Empty'))
        row.text:setColor(waiting and '#909090' or '#606060')
        row:setTooltip('')
        return
    end
    row.icon:setImageSource(bonusIcon(bonus.key, 24))
    row:setBackgroundColor(kept and '#ffffff1c' or '#ffffff09')
    row:setBorderColor(kept and '#a0a0a0' or '#272727')
    row.text:setFont('Verdana Bold-11px')
    row.text:setText(bonusText(bonus, true))
    row.text:setColor('#dfdfdf')
    row.seal:setChecked(kept)
    local q = qualityOf(bonus)
    local look = quality(q, bonus.perfect)
    if roll and kept then
        row.quality:setText(tr('kept'))
        row.quality:setColor('#c0c0c0')
    elseif q then
        row.quality:setText(tr(look[2]))
        row.quality:setColor(look[3])
        row.meter:setVisible(true)
        row.meter.meterFill:setImageColor(look[3])
        row.meter.meterFill:setWidth(math.max(2, math.floor((row.meter:getWidth() - 2) * q + 0.5)))
    end
    -- what the bonus does and its range, under the mouse
    local rangeTip = ''
    if bonus.min ~= nil and q ~= nil then
        rangeTip = tr('From %s to %s', number(bonus.min) .. (bonus.unit or ''), number(bonus.max) .. (bonus.unit or ''))
    end
    local tip = describe(bonus.key)
    if nowText(bonus) then
        tip = bonusText(bonus) .. (tip and ('\n\n' .. tip) or '')
    end
    if rangeTip ~= '' then
        tip = (tip and tip ~= '') and (tip .. '\n\n' .. rangeTip) or rangeTip
    end
    row:setTooltip(tip or '')
end

-- the lines for `list`, one per slot of the item's grade
local function fillRows(entry, list, waitFrom, kept)
    local rows = page().rollPage.rows
    rows:destroyChildren()
    local max = math.max(1, #list, tonumber(entry.maxBonuses) or 0)
    local height = math.min(ROW_MOST, math.floor((ROWS_HEIGHT + 2) / max) - 2)
    local made = {}
    for i = 1, max do
        local row = g_ui.createWidget('ForgeRow', rows)
        row:setHeight(height)
        local bonus = list[i]
        local isKept = bonus ~= nil and kept ~= nil and bonus.key == kept
        -- (with a bonus locked the number stays: no "?" on the empty lines)
        local waiting = waitFrom ~= nil and i >= waitFrom and not isKept and (kept == nil or i <= #list)
        fillRow(row, entry, not waiting and bonus or nil, waiting, isKept)
        made[i] = row
    end
    return made
end

local function restRows(entry)
    local lock = seals[entry.slotId]
    local made = fillRows(entry, entry.bonuses or {}, nil, lock)
    local mixed = false
    for i = 1, #(entry.bonuses or {}) do
        mixed = mixed or deltas[i] ~= 'new'
    end
    local lockTip = tr('Keep this bonus on the next roll: %s gold', formatGold(entry.lockCost or 0))
        .. '\n' .. tr('The number of bonuses does not change.')
    for i, row in ipairs(made) do
        local bonus = (entry.bonuses or {})[i]
        if bonus then
            row.seal:setTooltip(lockTip)
            row.seal.onCheckChange = function(_, checked)
                if busy() then
                    return
                end
                if checked then
                    seals[entry.slotId] = bonus.key
                elseif seals[entry.slotId] == bonus.key then
                    seals[entry.slotId] = nil
                end
                deltas, deltaSlot = {}, nil
                Forge.refresh()
            end
            -- a click anywhere on the line keeps or frees the bonus
            row.onClick = function()
                if row.seal:isVisible() then
                    row.seal:setChecked(not row.seal:isChecked())
                end
            end
            local d = deltaSlot == entry.slotId and deltas[i] or nil
            -- (the word only helps beside a bonus that stayed)
            if d == 'new' and mixed then
                row.delta:setText(tr('new'))
                row.delta:setColor('#909090')
            elseif d and d ~= 'new' then
                local same = math.abs(d) < 0.05
                row.delta:setText(same and tr('the same came out') or tr('it was %s', plus((tonumber(bonus.value) or 0) - d, bonus.unit, bonus.sign)))
                row.delta:setColor(same and '#f7a55f' or d > 0 and '#60f860' or '#f75f5f')
            end
        end
    end
end

-- a button's word and what it costs (nil or 0: not shown), in red what the
-- player has not got
local function setPrice(button, word, xp, needGold)
    local price = button.price
    price.word:setText(word)
    local enabled = button:isEnabled()
    price.word:setColor(enabled and '#ffffff' or '#909090')
    xp, needGold = tonumber(xp) or 0, tonumber(needGold) or 0
    price.gap:setVisible(xp > 0 or needGold > 0)
    price.xpIcon:setVisible(xp > 0)
    price.xp:setVisible(xp > 0)
    price.xp:setText(formatMoney(xp, '.'))
    price.xp:setColor(rarityXp >= xp and '#dfdfdf' or '#f75f5f')
    price.goldIcon:setVisible(needGold > 0)
    price.gold:setVisible(needGold > 0)
    price.gold:setText(formatGold(needGold))
    price.gold:setColor(gold >= needGold and '#dfdfdf' or '#f75f5f')
end

-- the chance (percent) that a roll leaves the item with fewer bonuses than it
-- has: the number is drawn again too (the owner, 2026-12-28: it must be
-- told). nil: it cannot, or a kept bonus holds the number
local function fewerChance(entry, lock)
    local has, sum = #(entry.bonuses or {}), 0
    if entry.unique or has < 2 or sameKey(entry.bonuses, lock) then
        return nil
    end
    for i, pct in ipairs(entry.counts or {}) do
        if i < has then
            sum = sum + (tonumber(pct) or 0)
        end
    end
    return sum > 0 and math.floor(sum + 0.5) or nil
end

local function fillOdds(entry)
    local box = page().rollPage.odds
    box:setVisible(showOdds and not roll)
    page().rollPage.oddsButton:setText(showOdds and tr('Back') or tr('See the chances'))
    if not box:isVisible() then
        return
    end
    -- (a kept bonus holds the number: these chances would be a promise the
    -- roll does not keep)
    local counts, sealed = {}, sameKey(entry.bonuses, seals[entry.slotId])
    for i, pct in ipairs(not sealed and entry.counts or {}) do
        table.insert(counts, tr(i == 1 and '1 bonus %s%%' or '%d bonuses %s%%', i == 1 and number(pct) or i, number(pct)))
    end
    box.counts:setText(sealed and tr('Bonus locked: the number does not change, the item stays with %d bonuses', #entry.bonuses)
        or #counts > 0 and table.concat(counts, ',  ') or tr('1 bonus'))
    local list = {}
    for _, bonus in ipairs(entry.pool or {}) do
        table.insert(list, bonus)
    end
    table.sort(list, function(a, b)
        local ca, cb = tonumber(a.chance) or 0, tonumber(b.chance) or 0
        if ca ~= cb then
            return ca > cb
        end
        return bonusName(a) < bonusName(b)
    end)
    box.list:destroyChildren()
    for i, bonus in ipairs(list) do
        local row = g_ui.createWidget('ForgeOdd', box.list)
        row:setBackgroundColor(i % 2 == 0 and '#ffffff08' or '#00000000')
        row.icon:setImageSource(bonusIcon(bonus.key, 16))
        row.name:setText(bonusName(bonus))
        row.span:setText(bonus.min and tr('%s to %s', number(bonus.min) .. (bonus.unit or ''), number(bonus.max) .. (bonus.unit or '')) or '')
        row.chance:setText(bonus.chance and (number(bonus.chance) .. '%') or '')
        row:setTooltip(describe(bonus.key) or '')
    end
    box.listScroll:setVisible(#list * 20 > box.list:getHeight())
end

function forgeOdds()
    if busy() then
        return
    end
    showOdds = not showOdds
    Forge.refresh()
end

local function fillRoll(entry)
    local rp = page().rollPage
    fillHead(entry)
    buildReel(entry)
    restRows(entry)
    fillOdds(entry)
    local sealed = sameKey(entry.bonuses, seals[entry.slotId])
    local cost = tonumber(entry.rerollCost) or 0
    local fewer = cost > 0 and fewerChance(entry, seals[entry.slotId])
    rp.risk:setText(sealed and cost > 0 and tr('Bonus locked: the number does not change, the item stays with %d bonuses', #entry.bonuses)
        or fewer and tr('A roll can leave fewer than %d bonuses: %d%% chance', #entry.bonuses, fewer) or '')
    rp.risk:setColor(sealed and '#9fd08a' or '#ff6b6b')
    local lockGold = sealed and (tonumber(entry.lockCost) or 0) or 0
    local short, poor = rarityXp < cost, gold < lockGold
    local scrap = tonumber(entry.dismantleXp) or 0
    rp.skipArea:setVisible(false)
    rp.oddsButton:setVisible(#(entry.pool or {}) > 0)
    rp.dismantleButton:setVisible(scrap > 0)
    rp.dismantleButton:setTooltip(entry.bag and trNumbers('Destroy this item for %d Rarity XP', scrap)
        or tr('Take the item off before breaking it down.'))
    if entry.keep then
        rp.dismantleButton:setTooltip(tr('Locked: unlock it first.'))
    end
    rp.dismantleButton:setOpacity(entry.bag and not entry.keep and 1 or 0.55)
    local gives = rp.dismantleButton.price
    gives.word:setText(tr('Break down'))
    gives.word:setColor('#ff9a6b')
    gives.xp:setText('+' .. formatMoney(scrap, '.'))
    gives.xp:setColor('#d9b0ff')
    gives.goldIcon:setVisible(false)
    gives.gold:setVisible(false)
    -- (a unique has no price: it never rolls)
    rp.rollButton:setVisible(cost > 0)
    rp.rollButton:setEnabled(cost > 0 and not short and not poor)
    if short then
        setPrice(rp.rollButton, tr('Missing %s Rarity XP', formatMoney(cost - rarityXp, '.')))
    else
        local again = deltaSlot == entry.slotId and next(deltas) ~= nil
        setPrice(rp.rollButton, again and tr('Roll again') or tr('Roll'), cost, lockGold)
    end
    if entry.unique then
        setStatus(tr('A unique item keeps its bonuses.'), GRADES.unique.color)
    elseif short then
        setStatus(tr('Rarity XP comes from rare monsters and chests.'), '#f7a55f')
    elseif poor then
        setStatus(tr('Not enough gold to keep it'), '#f7a55f')
    end
end

-- ---------------------------------------------------------------------------
-- Upgrade
-- ---------------------------------------------------------------------------

-- "7", "7.5": a chance with at most one decimal
local function percentText(value)
    value = math.floor((tonumber(value) or 0) * 10 + 0.5) / 10
    return number(value)
end

-- what an upgrade costs and its break chance with `pct` percent of protection
-- (the server's protectedOffer does the same sum and is the one that counts)
local function upgradePrice(offer, pct)
    local full = tonumber(offer.breakChance) or 0
    pct = full > 0 and math.max(0, math.min(100, tonumber(pct) or 0)) or 0
    local share = (pct / 100) ^ (tonumber(offer.protectPower) or 1)
    local needGold = (tonumber(offer.gold) or 0) + math.ceil((tonumber(offer.protectGold) or 0) * share)
    local needXp = (tonumber(offer.xp) or 0) + math.ceil((tonumber(offer.protectXp) or 0) * share)
    return needGold, needXp, math.floor(full * (100 - pct) / 100 * 10 + 0.5) / 10
end

local function fillUp(entry)
    local up = page().upPage
    local res = up.result
    local showing = result ~= nil and result.slot == entry.slotId
    res:setVisible(showing)
    local offer = (asc and asc.slot == entry.slotId and asc.offer) or entry.upgrade
    local has = offer ~= nil and not showing
    for _, id in ipairs({ 'pair', 'odds', 'chance', 'breakChance', 'nothingChance', 'protectBox', 'upButton' }) do
        up[id]:setVisible(has)
    end
    up.name:setVisible(not showing)
    up.top:setVisible(not has and not showing)
    up.skipArea:setVisible(asc ~= nil)
    up.stage.aura:setImageColor(grade(showing and result.grade or offer and offer.to or entry.rarity).color)
    up.stage.aura:setOpacity(showing and result.broken and 0.06 or AURA)
    if showing then
        local g = grade(result.grade)
        res.title:setText(result.win and tr('Now it is %s!', g.label) or (result.broken and tr('The item broke!') or tr('Nothing changed')))
        res.title:setColor(result.win and g.color or (result.broken and '#f75f5f' or '#dfdfdf'))
        res.hero:setOpacity(result.broken and 0.35 or 1)
        fillHero(res.hero, entry, result.grade)
        res.grade:setText(titleCase(entry.name))
        res.grade:setColor('#dfdfdf')
        res.text:setText(result.text)
        res.text:setColor(result.color or '#c0c0c0')
        return
    end
    up.name:setText(titleCase(entry.name))
    local from = grade(entry.rarity)
    if not has then
        fillHero(up.top.hero, entry)
        up.top.grade:setText(from.label)
        up.top.grade:setColor(from.color)
        -- (a Legendarius: no upgrade makes a Mythicus, RarityConfig.madeBy)
        up.top.text:setText(entry.unique and tr('A unique item has no grade to rise to.')
            or entry.rarity == 'mythic' and tr('This is the highest grade.')
            or tr('Mythicus only comes from monsters, quests and the Golden Chest.'))
        setStatus('')
        return
    end
    local to = grade(offer.to)
    fillHero(up.pair.fromBox, entry)
    fillHero(up.pair.toBox, entry, offer.to)
    up.pair.fromGrade:setText(from.label)
    up.pair.fromGrade:setColor(from.color)
    up.pair.toGrade:setText(to.label)
    up.pair.toGrade:setColor(to.color)
    local forging = asc ~= nil and asc.phase == 'forging' and asc.slot == entry.slotId
    if protectSlot ~= entry.slotId and not forging then
        protect, protectSlot = 0, entry.slotId
    end
    -- while it forges: what was paid for, not what the slider says now
    local needGold, needXp, breaks
    if forging then
        needGold, needXp, breaks = asc.gold, asc.xp, asc.breakChance
    else
        needGold, needXp, breaks = upgradePrice(offer, protect)
    end
    local chance = tonumber(offer.chance) or 0
    local fullBreak = tonumber(offer.breakChance) or 0
    -- the strip: success from the left, break from the right
    local width = math.max(1, up.odds:getWidth() - 2)
    up.odds.win:setWidth(math.max(0, math.floor(width * chance / 100 + 0.5)))
    up.odds.lose:setVisible(breaks > 0)
    up.odds.lose:setWidth(math.max(2, math.floor(width * breaks / 100 + 0.5)))
    up.odds.needle:setVisible(forging)
    up.chance:setText(tr('Goes up: %s%%', percentText(chance)))
    up.nothingChance:setText(tr('Nothing happens: %s%%', percentText(math.max(0, 100 - chance - breaks))))
    up.breakChance:setText(breaks > 0 and tr('Breaks: %s%%', percentText(breaks)) or tr('Does not break'))
    up.breakChance:setColor(breaks > 0 and '#f75f5f' or '#60f860')
    -- the protection slider (nothing to protect when the item cannot break)
    local box = up.protectBox
    box:setVisible(fullBreak > 0)
    if fullBreak > 0 then
        local chosen = math.floor((forging and asc.protect or protect) + 0.5)
        for _, pct in ipairs(PROTECT) do
            local step = box.steps['p' .. pct]
            if not step then
                step = g_ui.createWidget('ForgeStep', box.steps)
                step:setId('p' .. pct)
                step:setText(pct .. '%')
                step.onClick = function() forgeProtect(pct) end
            end
            step:setOn(pct == chosen)
            step:setEnabled(not busy())
        end
        local extraGold, extraXp = needGold - (tonumber(offer.gold) or 0), needXp - (tonumber(offer.xp) or 0)
        box.extra:setText((extraGold > 0 or extraXp > 0) and trNumbers('+%s gold, +%d Rarity XP', formatGold(extraGold), extraXp) or '')
    end
    local poor, short = gold < needGold, rarityXp < needXp
    up.upButton:setEnabled(not busy() and not poor and not short)
    if forging then
        up.upButton:setEnabled(true)
        setPrice(up.upButton, tr('Skip'))
        return
    end
    setPrice(up.upButton, tr('Upgrade'), needXp, needGold)
    if short then
        setStatus(tr('Rarity XP comes from rare monsters and chests.'), '#f7a55f')
    elseif poor then
        setStatus(tr('Missing %s gold', formatGold(needGold - gold)), '#f7a55f')
    end
end

-- a step of the protection was picked
function forgeProtect(pct)
    local entry = bySlot[selected]
    if busy() or not entry or not entry.upgrade then
        return
    end
    protect, protectSlot = pct, entry.slotId
    if tab == 'up' and not result then
        fillUp(entry)
    end
end

-- ---------------------------------------------------------------------------
-- My bonuses
-- ---------------------------------------------------------------------------

-- what he wears, head to ring: the slot's number and its name
local WORN = {
    { 1, 'Head' }, { 2, 'Neck' }, { 4, 'Body' }, { 6, 'Left hand' }, { 5, 'Right hand' },
    { 7, 'Legs' }, { 8, 'Feet' }, { 9, 'Ring' },
}

-- the worn items over the totals: a rare one says its grade and opens its
-- card, any other (or an empty slot) its place's name, dimmed
local function fillWorn(holder)
    holder:destroyChildren()
    local player = g_game.getLocalPlayer()
    for _, place in ipairs(WORN) do
        local cell = g_ui.createWidget('ForgeWorn', holder)
        local entry
        for _, known in ipairs(items) do
            if not known.bag and known.slotId == place[1] then
                entry = known
            end
        end
        local item = player and player:getInventoryItem(place[1])
        if entry then
            setItem(cell.slot.item, entry)
            cell.name:setText(grade(entry.rarity).label)
            cell.name:setColor(grade(entry.rarity).color)
            hoverCard(cell.slot, entry)
            cell.slot.onClick = function() pickItem(entry.slotId) end
        else
            if item then
                cell.slot.item:setItemId(item:getId())
            end
            cell.slot:setEnabled(false)
            cell.slot.item:setOpacity(0.6)
            cell.name:setText(tr(place[2]))
        end
    end
end

local BAG_SLOTS = 4 -- backpack items shown under the totals, as not counting

local function fillTotals()
    local tp = page().totalsPage
    fillWorn(tp.worn)
    tp.list:destroyChildren()
    local totals = (data and data.totals) or {}
    -- two columns, read down each: the grid fills across, so the second
    -- half of the list goes on the right
    local rows = math.ceil(#totals / 2)
    -- the rare items that do not count, for what they are: not worn
    local bag = {}
    for _, entry in ipairs(items) do
        if entry.bag then
            table.insert(bag, entry)
        end
    end
    tp.bag:setVisible(#bag > 0)
    local shown = math.min(#bag, BAG_SLOTS)
    tp.bag:setHeight(shown > 0 and 18 + math.ceil(shown / 2) * 42 or 0)
    tp.bag.slots:destroyChildren()
    for i = 1, shown do
        local entry = bag[i]
        local row = g_ui.createWidget('ForgeBagRow', tp.bag.slots)
        setItem(row.slot.item, entry)
        row.name:setText(titleCase(entry.name))
        row.name:setColor(grade(entry.rarity).color)
        local gives = {}
        for _, bonus in ipairs(entry.bonuses or {}) do
            table.insert(gives, bonusText(bonus, true))
        end
        row.gives:setText(#gives > 1 and gives[1] .. ' ' .. tr('and %d more', #gives - 1) or gives[1] or '')
        if type(entry.card) == 'table' then
            hoverCard(row.slot, entry)
        else
            row.slot:setTooltip(itemTip(entry))
        end
        row.slot.onClick = function() pickItem(entry.slotId) end
    end
    tp.bag.more:setText(#bag > shown and tr('and %d more', #bag - shown) or '')
    tp.listScroll:setVisible(rows * 22 > tp.list:getHeight())
    -- nothing rare worn: say so in the empty middle (the Opus alone still lists)
    tp.none:setVisible(#items == #bag)
    tp.none:setText(#bag > 0 and tr('Wear a rare item and its bonuses add up here.')
        or tr('Wear a rare item and its bonuses add up here.\nRare monsters and chests give them.'))
    for cell = 0, rows * 2 - 1 do
        local t = totals[(cell % 2) * rows + math.floor(cell / 2) + 1]
        if not t then
            g_ui.createWidget('UIWidget', tp.list)
        else
            local row = g_ui.createWidget('ForgeTotalRow', tp.list)
            local unit = t.unit or ''
            -- the server can have the total caps off (RarityConfig.capTotals):
            -- then no bonus brings one
            local cap = not t.perItem and tonumber(t.cap) or nil
            if cap and cap <= 0 then
                cap = nil
            end
            local sum = tonumber(t.total) or 0
            local full = cap and (t.capped or sum >= cap)
            row.name:setText(totalName(t))
            row.name:setColor(full and '#dfdfdf' or '#c0c0c0')
            row.total:setText(plus(sum, unit, t.sign) .. (cap and tr(' (max. %s)', number(cap) .. unit) or '')
                .. (#(t.sources or {}) == 1 and t.sources[1].name == 'O Opus' and tr(', from the Opus') or ''))
            -- a cost of the Trama (or any total under zero) reads as one
            local cost = t.cost or sum < 0
            row.total:setColor(cost and '#f7a55f' or '#dfdfdf')
            -- the items that give it, under the mouse
            local lines = { totalName(t) }
            for _, src in ipairs(t.sources or {}) do
                local it = items[tonumber(src.item) or 0]
                table.insert(lines, titleCase(src.name or (it and it.name) or '') .. '  ' .. plus(src.value, unit, t.sign))
            end
            local desc = describe(t.key)
            if desc then
                table.insert(lines, '')
                table.insert(lines, desc)
            end
            row:setTooltip(table.concat(lines, '\n'))
        end
    end
end

-- ---------------------------------------------------------------------------
-- the window
-- ---------------------------------------------------------------------------

-- the way to the chests, from a window with nothing to roll
local function linkChests(button)
    local mythos = modules.game_mythos
    button:setVisible(mythos ~= nil and mythos.openTarget ~= nil)
    setPrice(button, tr('See chests'))
    button.onClick = function()
        if not busy() and mythos and mythos.openTarget then
            modules.game_raritybonus.hide()
            mythos.openTarget('chests')
        end
    end
end

function Forge.refresh()
    if not window then
        return
    end
    window.xpLabel:setText(tr('%s Rarity XP', formatMoney(math.floor(rarityXp), '.')))
    window:setText(tab == 'totals' and tr('My bonuses') or tab == 'up' and tr('Upgrade') or tab == 'many' and tr('Break down') or tr('Rarity Roulette'))
    window.tabs.tabRoll:setOn(tab == 'roll')
    window.tabs.tabUp:setOn(tab == 'up')
    window.tabs.tabMany:setOn(tab == 'many')
    window.tabs.tabTotals:setOn(tab == 'totals')
    -- the items to break down: a page of its own over the two sides
    local many = tab == 'many'
    window.body.manyPage:setVisible(many)
    window.body.left:setVisible(not many)
    window.body.right:setVisible(not many)
    if many then
        window.goldIcon:setVisible(false)
        window.goldLabel:setVisible(false)
        hideCard()
        if not manyOn then
            manyOn = true
            Forge.many.open()
        end
        return
    end
    manyOn = false
    local right = page()
    local entry = bySlot[selected]
    -- the item that broke is no longer in the list: its result screen shows
    -- what it was, until it is closed or another item is picked
    if result and result.broken and tab == 'up' then
        entry = result.entry
    end
    local empty = not entry and tab ~= 'totals'
    -- the totals take the whole width: they are of everything worn
    local left = window.body.left
    local list = tab ~= 'totals' and #items > 0
    left:setVisible(list)
    left:setWidth(list and 148 or 0)
    right:setMarginLeft(list and 10 or 0)
    if list then
        fillItems()
    end
    -- the gold where something is paid with it
    local showGold = entry ~= nil and (tab == 'up' or (tab == 'roll' and mayLock(entry)))
    window.goldIcon:setVisible(showGold)
    window.goldLabel:setVisible(showGold)
    right.empty:setVisible(empty)
    if empty then
        setStatus('')
        right.empty.title:setText(tr('No rare items yet'))
        right.empty.hint:setText(tab == 'up' and tr('Here a rare item goes up one grade, up to Legendarius.\nRare monsters and chests give them.')
            or tr('Here you swap the bonuses of a rare item.\nRare monsters and chests give them.'))
        linkChests(right.empty.chests)
    end
    right.rollPage:setVisible(entry ~= nil and tab == 'roll')
    right.upPage:setVisible(entry ~= nil and tab == 'up')
    right.totalsPage:setVisible(tab == 'totals' and not empty)
    if empty then
        return
    end
    if tab == 'totals' then
        fillTotals()
    elseif entry and tab == 'roll' then
        fillRoll(entry)
    elseif entry then
        fillUp(entry)
    end
end

function forgeTab(name)
    if busy() then
        return
    end
    Forge.closeConfirm()
    tab = name
    result = nil
    -- (a click on "Break down" asks for its list again)
    manyOn = false
    setStatus('')
    Forge.refresh()
    if tab ~= 'many' and Forge.many.takeChanged() then
        Forge.send({ action = 'open' })
    end
end

---An item was broken or locked by the right click: the open window's list is
---another now
function Forge.reload()
    if not window or not window:isVisible() or busy() then
        return
    end
    if tab == 'many' then
        Forge.many.open()
        return
    end
    -- (the server drops what comes within 400 ms of the last request)
    scheduleEvent(function()
        if window and window:isVisible() and not busy() then
            Forge.send({ action = 'open' })
        end
    end, 500)
end

-- ---------------------------------------------------------------------------
-- Roll: how it plays
-- ---------------------------------------------------------------------------

-- the server leaves the item as it was until the reel or the needle stops,
-- then gives the roll (the owner, 2026-12-06: no spoiler): this says it
-- stopped (gamelib PrizeReel.ended, the answer's `pid`)
local function landed(d)
    local res = type(d) == 'table' and type(d.result) == 'table' and d.result
    if res and res.pid and PrizeReel and PrizeReel.ended then
        PrizeReel.ended(res.pid)
    end
end

local function lookOf(bonus)
    local q = quality(qualityOf(bonus), bonus.perfect)
    for i, known in ipairs(QUALITY) do
        if known == q then
            return LOOK[i], q[3], i
        end
    end
    return LOOK[#LOOK], q[3], #QUALITY
end

-- the best bonus of what came out: 1 (Perfect) .. #QUALITY
local function bestOf(list, lock)
    local best = #QUALITY
    for _, bonus in ipairs(list or {}) do
        if bonus.key ~= lock then
            local _, _, place = lookOf(bonus)
            best = math.min(best, place)
        end
    end
    return best
end

local function sound(place)
    if place == 1 then
        MythosSound.play('bell', 0.9)
    end
    MythosSound.event(place <= 2 and 'win' or 'plain', 0)
end

-- the end: everything the roll gave on its lines, the item with it
local function finishRoll()
    if not roll then
        return
    end
    landed(pendingData)
    local before, after, slot, lock = roll.before or {}, roll.after or {}, roll.slot, roll.lock
    local place = bestOf(after, lock)
    deltas, deltaSlot = {}, slot
    for i, bonus in ipairs(after) do
        if bonus.key ~= lock then
            local old = sameKey(before, bonus.key)
            deltas[i] = old and ((tonumber(bonus.value) or 0) - (tonumber(old.value) or 0)) or 'new'
        end
    end
    roll = nil
    local d = pendingData
    pendingData = nil
    if d then
        Forge.apply(d)
    else
        Forge.refresh()
    end
    setStatus(place == 1 and tr('Perfect roll!') or '', '#ffd75f')
    -- the item takes it: a pulse in its grade's light
    local entry = bySlot[slot]
    if entry and window:isVisible() and tab == 'roll' then
        local rp, ms = page().rollPage, place <= 2 and 1000 or 600
        glow(rp.hero, grade(entry.rarity).color, place <= 2 and 1 or 0.7, ms)
        animate(rp.stage.aura, ms, function(w, t)
            w:setOpacity(AURA + (place <= 2 and 0.3 or AURA_MORE) * (1 - t) ^ 2)
        end)
    end
end

-- the reel stopped on bonus `k`: its light, and its number runs up on its line
local function landBonus(now)
    local index = roll.order[roll.k]
    local bonus = roll.after[index]
    local look, color, place = lookOf(bonus)
    roll.phase, roll.lookUntil, roll.glideAt = 'look', now + look.ms, now
    lightCell(cellUnderMark(), stageColor(color, roll.slot), look)
    if place <= 2 or roll.k == #roll.order then
        sound(place)
    else
        MythosSound.play('tick', 0.9)
    end
    local row = roll.rows[index]
    local entry = bySlot[roll.slot]
    if not row or not entry then
        return
    end
    fillRow(row, entry, bonus, false, false)
    light(row.flash, color, look.light * 0.7, look.ms, look.beats)
    local value = tonumber(bonus.value) or 0
    local from = math.min(value, tonumber(bonus.min) or 0)
    local whole = math.floor(value) == value
    local fill = row.meter.meterFill:getWidth()
    local shown = {}
    for key, v in pairs(bonus) do
        shown[key] = v
    end
    animate(row, VALUE_MS, function(w, t)
        local e = 1 - (1 - t) ^ 3
        local v = from + (value - from) * e
        shown.value = t >= 1 and value or (whole and math.floor(v + 0.5) or math.floor(v * 10 + 0.5) / 10)
        w.text:setText(bonusText(shown, true))
        w.meter.meterFill:setWidth(math.max(1, math.floor(fill * e + 0.5)))
        w.quality:setVisible(t >= 1)
    end)
end

rollStep = function(now)
    if roll.phase == 'look' then
        -- from where it stopped to the middle of the cell
        local t = math.min(1, (now - roll.glideAt) / GLIDE_MS)
        reel.offset = roll.target + (roll.middle - roll.target) * (1 - (1 - t) ^ 3)
        placeReel()
        if now < roll.lookUntil then
            return
        end
        if roll.k >= #roll.order then
            finishRoll()
            return
        end
        roll.k = roll.k + 1
        roll.phase = 'spin'
        reelStart(now)
        reelStop(now, roll.after[roll.order[roll.k]], STOP_NEXT)
        return
    end
    if reelMove(now) and roll.phase == 'spin' then
        landBonus(now)
    end
end

-- the server's answer: the reel goes on to the first bonus
local function showRoll(after)
    roll.after = after
    roll.order = {}
    for i, bonus in ipairs(after) do
        if bonus.key ~= roll.lock then
            table.insert(roll.order, i)
        end
    end
    if #roll.order == 0 or roll.skip then
        finishRoll()
        return
    end
    roll.phase, roll.k = 'spin', 1
    window.xpLabel:setText(tr('%s Rarity XP', formatMoney(math.floor(rarityXp), '.')))
    local entry = bySlot[roll.slot]
    if entry then
        -- (the bonus kept may stand on another line now)
        roll.rows = fillRows(entry, after, 1, roll.lock)
    end
    reelStop(g_clock.millis(), after[roll.order[1]], STOP_FIRST)
end

-- a roll that would lose something worth a second thought is asked first
local function worthAsking(entry, lock)
    if entry.rarity == 'legendary' or entry.rarity == 'mythic' then
        return true
    end
    for _, bonus in ipairs(entry.bonuses or {}) do
        if bonus.key ~= lock and (qualityOf(bonus) or 0) >= QUALITY[2][1] then
            return true
        end
    end
    return false
end

function forgeRoll()
    if roll then
        forgeSkip()
        return
    end
    local entry = bySlot[selected]
    -- (a unique never rolls; the server refuses it too)
    if not entry or busy() or entry.unique then
        return
    end
    local lock = seals[selected]
    local again = deltaSlot == selected and next(deltas) ~= nil
    local slot, itemId = selected, entry.itemId
    local function go()
        local now = bySlot[slot]
        if not now or now.itemId ~= itemId then
            setStatus(tr('The item changed: pick it and try again.'), '#f75f5f')
            return
        end
        selected = slot
        showOdds = false
        endEffects()
        deltas, deltaSlot = {}, nil
        fillRoll(now)
        setStatus('')
        roll = { phase = 'wait', sentAt = g_clock.millis(), slot = slot, before = now.bonuses or {}, lock = lock }
        Forge.send({ action = 'rerollItem', slot = now.bag and nil or slot, fid = now.fid, lock = lock })
        Forge.expectAnswer()
        local rp = page().rollPage
        rp.odds:setVisible(false)
        rp.risk:setText('')
        rp.skipArea:setVisible(true)
        rp.oddsButton:setVisible(false)
        rp.dismantleButton:setVisible(false)
        setPrice(rp.rollButton, tr('Skip'))
        roll.rows = fillRows(now, now.bonuses or {}, 1, lock)
        reelStart(g_clock.millis())
        startTick()
    end
    if again or not worthAsking(entry, lock) then
        go()
        return
    end
    local text = lock and tr('Roll %s?\n\nThe locked bonus stays and the others change.\nThe number does not change: it stays with %d bonuses.', titleCase(entry.name), #entry.bonuses)
        or tr('Roll %s?\n\nThe bonuses it has now are lost.', titleCase(entry.name))
    local fewer, warning = fewerChance(entry, lock), nil
    if fewer then
        local has = #entry.bonuses
        warning = tr('It has %d bonuses and can end up with fewer: %d%% chance.\nNothing guarantees %d again.', has, fewer, has)
        if lockable(entry) then
            text = text .. ' ' .. tr('Lock one bonus and it stays with %d.', has)
        end
    end
    Forge.confirm(tr('Roll'), text, go, warning)
end

-- straight to the end, of the reel or of the needle
function forgeSkip()
    -- (the second click of a double click on the button is not a skip)
    local since = roll and roll.sentAt or asc and asc.startedAt
    if since and g_clock.millis() - since < SKIP_AFTER then
        return
    end
    if roll then
        if roll.phase == 'wait' then
            roll.skip = true
            return
        end
        -- the reel stands on the last bonus, and every line lights up
        endEffects()
        local slot, after, order = roll.slot, roll.after, roll.order
        local last = after[order[#order]]
        local from = roll.phase == 'look' and roll.k + 1 or roll.k
        if last and (roll.phase ~= 'look' or roll.k < #order) then
            reel.offset = offsetOf(cellOf(last))
            placeReel()
        end
        local place = bestOf(after, roll.lock)
        finishRoll()
        local entry = bySlot[slot]
        if not entry or not window:isVisible() or tab ~= 'roll' then
            return
        end
        restCells(1)
        if last then
            local look, color = lookOf(last)
            lightCell(cellUnderMark(), stageColor(color, slot), look)
        end
        local rows = page().rollPage.rows:getChildren()
        for k = from, #order do
            local look, color = lookOf(after[order[k]])
            local row = rows[order[k]]
            if row then
                light(row.flash, color, look.light * 0.7, look.ms, 1)
            end
        end
        sound(place)
    elseif asc and asc.phase == 'forging' then
        asc.skip = true
    end
end

-- ---------------------------------------------------------------------------
-- Upgrade: the needle and the result
-- ---------------------------------------------------------------------------

local function upResult(answer)
    local entry = bySlot[asc.slot] or asc.entry or {}
    local res = answer.result or {}
    local win = res.code == 'rerolled' and res.upgrade
    local r = { slot = asc.slot, win = win }
    local spent = tr('Spent: %s gold and %s Rarity XP.', formatGold(res.gold or asc.gold), formatMoney(tonumber(win and res.cost or res.xp or asc.xp) or 0, '.'))
    if win then
        r.grade = res.rarity or asc.offer.to
        -- the one bonus it did not have
        local had = {}
        for _, bonus in ipairs(asc.entry.bonuses or {}) do
            had[bonus.key] = true
        end
        for _, line in ipairs(res.rolled or {}) do
            if not had[line.key] then
                r.text = tr('New bonus: %s', bonusText(line, true))
                r.color = quality(tonumber(line.quality), line.perfect)[3]
            end
        end
        r.text = r.text or spent
    elseif res.code == 'upgradeBroken' then
        -- the item is gone from the list: the screen keeps what it was
        r.broken, r.entry, r.grade, r.text = true, asc.entry, asc.fromKey, spent
    else
        r.grade, r.text = asc.fromKey, tr('It stays %s, as it was.', grade(asc.fromKey).label) .. '\n' .. spent
    end
    return r
end

-- The needle of the odds strip. While the server rolls it runs from end to
-- end; with the answer it slows down and stops on the roll (0..100: under the
-- success chance the item is raised, in the last `breakChance` it breaks).
local NEEDLE_SPEED = 100 / 330 -- strip percent per millisecond
local NEEDLE_MIN = 900 -- it runs at least this long
local NEEDLE_SETTLE = 1700 -- slowing down to the roll
local NEEDLE_HOLD = 550 -- standing on the result before its screen

-- back and forth over the strip: 0..100..0 every 200
local function bounce(u)
    u = u % 200
    return u <= 100 and u or 200 - u
end

-- where the needle stops for this answer
local function needleTarget(res)
    local chance = tonumber(asc.offer.chance) or 0
    local breaks = tonumber(res.breakChance) or asc.breakChance or 0
    local at = tonumber(res.roll)
    if not at then
        -- an older server sends no roll: the middle of the result's zone
        if res.code == 'rerolled' then
            at = chance / 2
        elseif res.code == 'upgradeBroken' then
            at = 100 - breaks / 2
        else
            at = (chance + 100 - breaks) / 2
        end
    end
    return math.max(0.4, math.min(99.6, at))
end

local function placeNeedle()
    local odds = page().upPage.odds
    local width = math.max(1, odds:getWidth() - 2)
    odds.needle:setMarginLeft(1 + math.max(0, math.min(width - 3, math.floor(width * (asc.pos or 0) / 100) - 1)))
end

local function finishUp()
    local d = asc.answer
    landed(d)
    result = upResult(d)
    asc = nil
    pendingData = nil
    setStatus('')
    Forge.apply(d)
    local win = result and result.win
    if window:isVisible() and tab == 'up' and result then
        if win then
            glow(page().upPage.result.hero, grade(result.grade).color, 1, 1100)
            animate(page().upPage.stage.aura, 1100, function(w, t)
                w:setOpacity(AURA + 0.4 * (1 - t) ^ 2)
            end)
        end
        MythosSound.event(win and 'win' or 'plain', 0)
    end
end

upStep = function(now)
    if asc.skip and asc.answer then
        finishUp()
        return
    end
    if asc.settleAt then
        local t = math.min(1, (now - asc.settleAt) / NEEDLE_SETTLE)
        asc.pos = bounce(asc.from + (asc.to - asc.from) * (1 - (1 - t) ^ 3))
        if t >= 1 then
            asc.stoppedAt = asc.stoppedAt or now
        end
    else
        local u = (now - asc.startedAt) * NEEDLE_SPEED
        asc.pos = bounce(u)
        if asc.answer and now - asc.startedAt >= NEEDLE_MIN then
            -- the first pass over the roll at least 160 further on
            local target = needleTarget(asc.answer.result or {})
            local to
            for lap = 0, 8 do
                for _, candidate in ipairs({ lap * 200 + target, lap * 200 + 200 - target }) do
                    if candidate >= u + 160 and (not to or candidate < to) then
                        to = candidate
                    end
                end
                if to then
                    break
                end
            end
            asc.settleAt, asc.from, asc.to = now, u, to or (u + 200)
        end
    end
    placeNeedle()
    if asc.stoppedAt and now - asc.stoppedAt >= NEEDLE_HOLD then
        finishUp()
    end
end

function forgeUpgrade()
    if asc then
        forgeSkip()
        return
    end
    local entry = bySlot[selected]
    local up = entry and entry.upgrade
    if not up or busy() then
        return
    end
    local slot, itemId = selected, entry.itemId
    local pct = protectSlot == slot and protect or 0
    local needGold, needXp, breaks = upgradePrice(up, pct)
    local function go()
        local now = bySlot[slot]
        if not now or now.itemId ~= itemId or not now.upgrade then
            setStatus(tr('The item changed: pick it and try again.'), '#f75f5f')
            return
        end
        selected = slot
        result = nil
        asc = { phase = 'forging', slot = slot, offer = up, fromKey = now.rarity, entry = now, pos = 0, startedAt = g_clock.millis(),
            protect = pct, gold = needGold, xp = needXp, breakChance = breaks }
        setStatus('')
        Forge.send({ action = 'upgradeItem', slot = now.bag and nil or slot, fid = now.fid, protect = pct })
        Forge.expectAnswer()
        Forge.refresh()
        placeNeedle()
        startTick()
    end
    -- (asked only where the item can be lost)
    if breaks <= 0 then
        go()
        return
    end
    local text = tr('Upgrade %s to %s?', titleCase(entry.name), up.label or '') .. '\n\n'
        .. tr('Chance that it breaks and is gone: %s%%.', percentText(breaks))
    Forge.confirm(tr('Upgrade'), text, go)
end

-- Dismantle: the picked item is destroyed for Rarity XP
function forgeDismantle()
    local entry = bySlot[selected]
    local scrap = entry and tonumber(entry.dismantleXp) or 0
    if not entry or scrap <= 0 or busy() then
        return
    end
    -- the item in use is not broken by a wrong click (the server refuses too)
    if not entry.bag then
        setStatus(tr('Take the item off before breaking it down.'), '#f75f5f')
        return
    end
    if entry.keep then
        setStatus(tr('Locked: unlock it first.'), '#f75f5f')
        return
    end
    local slot, itemId = entry.slotId, entry.itemId
    local function go()
        local now = bySlot[slot]
        if not now or now.itemId ~= itemId then
            setStatus(tr('The item changed: pick it and try again.'), '#f75f5f')
            return
        end
        Forge.send({ action = 'dismantle', slot = now.bag and nil or slot, fid = now.fid, sure = entry.used and true or nil })
        Forge.expectAnswer()
    end
    Forge.askBreak(entry, go)
end

-- what breakdown.lua uses of this window
Forge.kit = {
    grade = grade, setItem = setItem, bonusIcon = bonusIcon, bonusText = bonusText, quality = quality, qualityOf = qualityOf,
    light = light, animate = animate, titleCase = titleCase,
}

function forgeCloseResult()
    result = nil
    Forge.refresh()
end

-- ---------------------------------------------------------------------------
-- the server's answers
-- ---------------------------------------------------------------------------

-- the server's UTF-8 to Latin-1, the fonts' charset (as game_itemcard does)
local function latin1(value)
    if type(value) == 'string' then
        return (value:gsub('[\194\195][\128-\191]', function(pair)
            local a, b = pair:byte(1, 2)
            return string.char((a - 194) * 64 + b)
        end))
    elseif type(value) == 'table' then
        for k, v in pairs(value) do
            value[k] = latin1(v)
        end
    end
    return value
end

local function messageOf(d)
    local res = d.result
    if type(res) ~= 'table' then
        return d.message and tr(latin1(d.message)) or nil
    end
    local code = res.code
    if code == 'rerolled' and res.upgrade then
        return trNumbers('Upgrade! -%s gold, -%d Rarity XP', formatGold(res.gold), tonumber(res.cost) or 0)
    elseif code == 'rerolled' then
        -- the lines show what came out: this only says what it cost
        local text = trNumbers('Rolled: -%d Rarity XP', tonumber(res.cost) or 0)
        if (tonumber(res.gold) or 0) > 0 then
            text = text .. tr(', -%s gold', formatGold(res.gold))
        end
        if res.perfect then
            text = text .. '. ' .. tr('Perfect roll!')
        end
        return text
    elseif code == 'top' then
        return tr('Mythicus only comes from monsters, quests and the Golden Chest.')
    elseif code == 'kept' then
        return tr('Locked: unlock it first.')
    elseif code == 'dismantled' then
        return trNumbers('%s was dismantled: +%d Rarity XP', titleCase(res.name), tonumber(res.xp) or 0)
    elseif code == 'upgradeBroken' then
        return trNumbers('%s broke in the forge and is gone. (-%s gold, -%d Rarity XP)', titleCase(res.name), formatGold(res.gold), tonumber(res.xp) or 0)
    elseif code == 'upgradeFailed' then
        return trNumbers('The upgrade to %s failed (%d%% chance): %s stays as it was. (-%s gold, -%d Rarity XP)', res.to or '', tonumber(res.chance) or 0, titleCase(res.name), formatGold(res.gold), tonumber(res.xp) or 0)
    elseif code == 'xp' then
        return trNumbers('You need %d Rarity XP and have %d. Kill Pale, Ashen, Obsidian and Lord of Death monsters to earn more.', tonumber(res.cost) or 0, tonumber(res.balance) or 0)
    elseif code == 'gone' then
        return tr('That item is no longer equipped or in your backpack.')
    elseif code == 'gold' then
        return tr('You need %s gold in your backpack and bank.', formatGold(res.gold))
    elseif code == 'bought' then
        return res.currency == 'coins' and trNumbers('+%d Rarity XP! (-%d Mythos Coins)', tonumber(res.xp) or 0, tonumber(res.price) or 0)
            or trNumbers('+%d Rarity XP! (-%d Hunt Points)', tonumber(res.xp) or 0, tonumber(res.price) or 0)
    elseif code == 'coins' then
        return trNumbers('This pack costs %d Mythos Coins and you have %d.', tonumber(res.price) or 0, tonumber(res.have) or 0)
    elseif code == 'points' then
        return trNumbers('This pack costs %d Hunt Points and you have %d.', tonumber(res.price) or 0, tonumber(res.have) or 0)
    elseif code == 'pack' then
        return tr('This pack is not sold any more.')
    end
    return d.message and tr(latin1(d.message)) or nil
end

function Forge.messageOf(d)
    return messageOf(d)
end

-- a summary from the server becomes the window's data
function Forge.apply(d)
    data = d
    if not d.cardsReady then
        d.cardsReady = true
        for _, entry in ipairs(d.items or {}) do
            if type(entry.card) == 'table' then
                latin1(entry.card)
            end
            -- a unique's name is the server's text (the base items' names
            -- are plain ASCII)
            if type(entry.unique) == 'table' then
                latin1(entry.unique)
                entry.name = latin1(entry.name)
            end
        end
    end
    rarityXp = tonumber(d.rarityXp) or rarityXp
    gold = tonumber(d.gold) or gold
    -- the place in the backpack's list of the item that was picked: when it is
    -- broken down the next one there is picked, never a worn item (a player
    -- broke the wrong one that way)
    local place, wasBag = 0, bySlot[selected] and bySlot[selected].bag
    if wasBag then
        for _, entry in ipairs(items) do
            place = place + (entry.bag and 1 or 0)
            if entry.slotId == selected then
                break
            end
        end
    end
    items, bySlot, totalsByKey = d.items or {}, {}, {}
    for _, entry in ipairs(items) do
        bySlot[entry.slotId] = entry
        if seals[entry.slotId] and not sameKey(entry.bonuses, seals[entry.slotId]) then
            seals[entry.slotId] = nil
        end
    end
    for _, t in ipairs(d.totals or {}) do
        totalsByKey[t.key or ''] = t
    end
    if requestedTab then
        tab, requestedTab = requestedTab, nil
        result = nil
        if tab == 'up' and not (bySlot[selected] and bySlot[selected].upgrade) then
            for _, candidate in ipairs(items) do
                if candidate.upgrade then selected = candidate.slotId break end
            end
        end
    end
    if not bySlot[selected] then
        local bag = {}
        for _, entry in ipairs(wasBag and items or {}) do
            if entry.bag then
                bag[#bag + 1] = entry.slotId
            end
        end
        selected = bag[math.min(place, #bag)] or items[1] and items[1].slotId or nil
    end
    Forge.refresh()
end

-- every 'bonuses' answer: an animation may be waiting for it
function Forge.onBonuses(d)
    local res = type(d.result) == 'table' and d.result or nil
    if answerEvent and res then
        removeEvent(answerEvent)
        answerEvent = nil
    end
    local message = messageOf(d)
    local color = d.ok == false and '#f75f5f' or '#60f860'
    if res and res.code == 'dismantled' then
        color = '#d9b0ff'
        Forge.breakDone(true)
    elseif d.ok == false then
        Forge.breakDone(false)
    end
    rarityXp = tonumber(d.rarityXp) or rarityXp
    gold = tonumber(d.gold) or gold
    if res and roll and roll.phase == 'wait' then
        if res.code == 'rerolled' and not res.upgrade then
            pendingData = d
            -- the new bonuses as the window shows them (finder's share in)
            local after
            for _, entry in ipairs(d.items or {}) do
                if entry.slotId == roll.slot then
                    after = entry.bonuses
                end
            end
            if not after then
                after = {}
                for _, line in ipairs(res.rolled or {}) do
                    table.insert(after, {
                        key = line.key, label = line.label, unit = line.unit, sign = line.sign, quality = line.quality, perfect = line.perfect,
                        min = line.min, max = line.max, value = tonumber((line.text or ''):match('^[%+%-](%-?[%d%.]+)')) or 0,
                    })
                end
            end
            showRoll(after)
            return
        end
        -- refused (no XP, too fast, gone...): the reel stops
        roll, reel.key = nil, nil
        Forge.apply(d)
        setStatus(message, color)
        return
    end
    if res and asc and asc.phase == 'forging' then
        if (res.code == 'rerolled' and res.upgrade) or res.code == 'upgradeFailed' or res.code == 'upgradeBroken' then
            asc.answer = d
            pendingData = d
            -- (the window was closed meanwhile)
            if asc.skip then
                finishUp()
            end
            return
        end
        asc = nil
        Forge.apply(d)
        setStatus(message, color)
        return
    end
    if busy() then
        -- a refresh while the reel or the needle moves: after them. Not over
        -- the answer being shown: the server keeps the item as it was until
        -- it stops, so a refresh now has the old bonuses (and no pid)
        if not (pendingData and type(pendingData.result) == 'table') then
            pendingData = d
        end
        return
    end
    Forge.apply(d)
    if message then
        setStatus(message, color)
    end
end

-- the Rarity XP balance changed (a kill, the Store)
-- Rarity XP comes once per kill: an area spell brings many in one frame, so
-- the open window is redone once, on the next frame
local xpRefresh
function Forge.onXp(xp)
    rarityXp = tonumber(xp) or rarityXp
    if window and window:isVisible() and not xpRefresh then
        xpRefresh = scheduleEvent(function()
            xpRefresh = nil
            if window and window:isVisible() and not busy() then
                Forge.refresh()
            end
        end, 1)
    end
end

-- no answer to a roll or an upgrade: stop waiting and ask again
function Forge.expectAnswer()
    if answerEvent then
        removeEvent(answerEvent)
    end
    answerEvent = scheduleEvent(function()
        answerEvent = nil
        local stuck = (roll and roll.phase == 'wait') or (asc and asc.phase == 'forging' and not asc.answer)
        if not stuck then
            return
        end
        roll, asc, reel.key = nil, nil, nil
        setStatus(tr('No answer from the server. Try again.'), '#f75f5f')
        Forge.send({ action = 'open' })
    end, ANSWER_TIMEOUT)
end

function Forge.showBank(d)
    if not window then
        return
    end
    local bank = tonumber(d.bank)
    local backpack = tonumber(d.backpack)
    local amount = bank and backpack and (bank + backpack) or tonumber(d.gold) or gold
    window.goldLabel:setText(formatMoney(math.floor(amount), '.'))
    local tooltip = bank and backpack
        and tr('Bank: %s gold\nBackpack: %s gold', formatMoney(bank, '.'), formatMoney(backpack, '.'))
        or tr('Your gold, backpack and bank.')
    window.goldLabel:setTooltip(tooltip)
end

function Forge.window()
    return window
end

function Forge.busy()
    return busy()
end

function Forge.create()
    window = g_ui.displayUI('forge')
    window:hide()
end

---The window closes: what still moves goes to its end, so the roll is given
---now (one the server has not answered yet is given as it answers).
function Forge.close()
    if roll and roll.phase ~= 'wait' then
        window:hide()
        finishRoll()
    elseif roll then
        roll.skip = true
    elseif asc then
        asc.skip = true
        if asc.answer then
            window:hide()
            finishUp()
            result = nil
        end
    end
    window:hide()
    manyOn = false
    endEffects()
    stopTick()
    showOdds = false
    Forge.closeConfirm()
end

function Forge.reset()
    requestedTab = nil
    stopTick()
    effects = {}
    if xpRefresh then
        removeEvent(xpRefresh)
        xpRefresh = nil
    end
    if answerEvent then
        removeEvent(answerEvent)
        answerEvent = nil
    end
    roll, asc, result, pendingData = nil, nil, nil, nil
    if confirmBox then
        confirmBox:destroy()
        confirmBox = nil
    end
    Forge.closeBreak()
    Forge.many.reset()
    manyOn = false
    -- the next character starts clean: a seal left from this one would be
    -- charged on its item in the same slot with the same bonus
    seals, deltas, deltaSlot, selected, tab = {}, {}, nil, nil, 'roll'
    reel.key, showOdds = nil, false
end

function Forge.destroy()
    Forge.reset()
    if window then
        window:destroy()
        window = nil
    end
end

function Forge.closeConfirm()
    hideCard()
    Forge.many.closeConfirm()
    Forge.closeBreak()
    if confirmBox then
        confirmBox:destroy()
        confirmBox = nil
    end
end
