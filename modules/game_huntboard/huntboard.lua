-- Hunt Board: per-monster experience/loot rates that re-roll every few hours,
-- with a TP to each monster's hunt (the Hunts TP list: one place for the hunt
-- teleport rooms of every town), the hourly/daily/monthly hunting leaderboard
-- and the online coin reward. The leaderboard is the server's to switch off
-- (huntboard/00_config.lua leaderboard.enabled; paused since 2026-12-06):
-- then the rates say "leaderboard": false and the board { off = true }, and
-- its Ranking row, hub tab and window tab go away (setBoardOn).
-- Talks to the server scripts in data-otservbr-global/scripts/huntboard
-- through extended opcode HUNT_OPCODE with JSON payloads.

local HUNT_OPCODE = 121
local PAGE_SIZE = 40
-- the server ignores a request that comes within 300 ms of the previous one
-- (huntboard/02_events.lua), so requests leave at least this far apart
local SEND_INTERVAL = 350

-- The filters panel: which monsters (showBox), which rates (rateBox), an
-- element the monster is weak to or does not resist (elementBox), the sort,
-- and ranges of XP and gold per kill and of the recommended level.
local SHOWS = {
    { key = 'tp', label = 'Hunts with TP' },
    { key = 'all', label = 'All monsters' },
    { key = 'noBosses', label = 'All, no bosses' },
}

local RATE_FILTERS = {
    { key = 'any', label = 'Any rate' },
    { key = 'xp', label = 'Boosted XP (1.5x+)' },
    { key = 'loot', label = 'Boosted loot (1.5x+)' },
    { key = 'both', label = 'Double boost (2x+ both)' },
    { key = 'jackpot', label = 'Jackpot' },
    { key = 'nerfed', label = 'Below 1x' },
}

local SORTS = {
    { key = 'combined', label = 'Best combined rate' },
    { key = 'xp', label = 'Highest XP rate' },
    { key = 'loot', label = 'Highest loot rate' },
    { key = 'perKill', label = 'Most XP per kill' },
    { key = 'gold', label = 'Most gold per kill' },
    { key = 'xpPerHp', label = 'Most XP for its health' },
    { key = 'level', label = 'Lowest recommended level' },
    { key = 'exp', label = 'Base experience' },
    { key = 'hp', label = 'Most health' },
    { key = 'tp', label = 'Most hunts with TP' },
    { key = 'name', label = 'Name' },
}
-- sorts whose first rows get no medal colour
local NO_MEDALS = { name = true, level = true }

-- the "My level" button: the hunts of the daily task's level window
-- (hunt_tasks/00_config.lua, daily.levelWindow) and the wiki's "near my level"
-- and never less than MY_LEVEL_ROOM levels above: 1.1x of level 8 is 8, and
-- the list hid Troll and Bear (9), the best hunts of a new character
local MY_LEVEL, MY_LEVEL_ROOM = { 0.55, 1.1 }, 3

local function forLevel(monster, level)
    return (monster.lvl or 0) <= math.max(level + MY_LEVEL_ROOM, math.floor(level * MY_LEVEL[2]))
end

local PERIOD_LABELS = { hour = 'Hourly', day = 'Daily', month = 'Monthly' }
local MEDALS = {
    { text = '#ffe066' },
    { text = '#f0f0f0' },
    { text = '#ffc08a' },
}

local window
local filtersShown = false -- the filter panel and the detail columns (setFiltersShown)
local quickReady = false -- the level of the player went into the list once
local listStale = false -- rates came with the window closed: the list is built when it shows
local updateQuickBar
local toolbarButton -- old single button, when game_brevespanel is missing
local sectionButtons = {} -- rates / board rows in the Mythos panel
local toast
local toastEvent
local tickEvent

local currentTab = 'rates'
-- false while the server's leaderboard is off; an older server never says: on
local boardOn = true
local currentPeriod = 'hour'
local rates = { monsters = {}, nextAt = 0, interval = 7200, max = 100, lootMax = 30, rareMax = 40, slot = -1 }
local filtered = {}
local currentSort = 'combined'
local sortDesc = true -- the biggest first; a second click on a column title reverses it
local page = 1
local boards = {}
local timeOffset = 0 -- server time - local time
local online = { minutes = 0, goal = 60, amount = 1 }
local filterEvent
local ratesEvent
local sendQueue = {}
local sendEvent
local lastSendAt = 0
local tpReadyAt = 0 -- os.time() when the next hunt teleport is allowed
local tpButtons = {} -- the TP buttons of the page on screen
local tpMessageEvent

-- the hunts of an addon's items (the server's huntboard/04_addon_hunts.lua):
-- the addons the character can still take, and the one picked with, for
-- each monster of the list, the items it drops for it
local addonList = {} -- { k = key, n = outfit, a = 1 | 2 }
local hotMonster -- () -> the hunt "em alta" for his level (below)
local addonHunt -- the server's answer for the picked addon, plus byMonster
local addonWanted -- the key to pick once the server answers
local sortBeforeAddon -- { key, desc }: the order the list goes back to

-- ---------------------------------------------------------------- helpers

-- "x3.0" -> "x3,0" in Portuguese, like the chip under the health bars
local function commaRates(text)
    local locales = modules.client_locales
    local locale = locales and locales.getCurrentLocale and locales.getCurrentLocale()
    if locale and locale.name == 'pt' then
        text = text:gsub('x(%d+)%.(%d)', 'x%1,%2'):gsub('(%d+)%.(%d)x', '%1,%2x')
    end
    return text
end

local function formatNumber(value)
    return comma_value(math.floor(tonumber(value) or 0))
end

local function formatShort(value)
    value = tonumber(value) or 0
    if value >= 1000000000 then
        return oneDecimal(value / 1000000000) .. 'B'
    elseif value >= 1000000 then
        return oneDecimal(value / 1000000) .. 'M'
    elseif value >= 100000 then
        return oneDecimal(value / 1000) .. 'k'
    end
    return formatNumber(value)
end

-- The damage a monster takes from each element, in percent (100 = normal,
-- 0 = immune): the server sends the ones that are not 100, "ice:120,fire:80".
-- The colours are the monster wiki's.
local ELEMENTS = {
    physical = { 'Physical', '#b8bec6' },
    earth = { 'Earth', '#6cd13a' },
    fire = { 'Fire', '#ff6a2a' },
    death = { 'Death', '#a45ad6' },
    energy = { 'Energy', '#b56bff' },
    holy = { 'Holy', '#ffd84a' },
    ice = { 'Ice', '#52dcff' },
    lifedrain = { 'Life drain', '#e0485a' },
}
-- Every row has a column for each element a player deals, in the
-- Cyclopedia's order, under the element's icon in the list header
-- (huntboard.otui, ElementCells and ElementHead): the change in damage the
-- monster takes, "+10" green for a weakness, "-15" amber for a resistance,
-- "x" grey for an immunity, a faint dot for normal damage. Life drain, which
-- only monsters deal, is in the tooltip with the rest.
local ELEMENT_COLUMNS = { 'physical', 'earth', 'fire', 'death', 'energy', 'holy', 'ice' }
local IMMUNE_MARK = '\215' -- the multiplication sign of the fonts (cp1252)

-- the element filter: weak to it (takes more than 100%), or at least no
-- resistance (100% or more)
local ELEMENT_FILTERS = { { key = '', label = 'Any element' } }
for _, key in ipairs(ELEMENT_COLUMNS) do
    ELEMENT_FILTERS[#ELEMENT_FILTERS + 1] = { key = 'weak:' .. key, label = 'Weak to ' .. key }
end
for _, key in ipairs(ELEMENT_COLUMNS) do
    ELEMENT_FILTERS[#ELEMENT_FILTERS + 1] = { key = 'open:' .. key, label = 'No resistance to ' .. key }
end

-- what to hunt it with first (the biggest weakness first), then what not
-- to use: immunities, then the strongest resistances
local function elementOrder(a, b)
    local weakA, weakB = a.taken > 100, b.taken > 100
    if weakA ~= weakB then
        return weakA
    end
    if a.taken ~= b.taken then
        return weakA and a.taken > b.taken or (not weakA and a.taken < b.taken)
    end
    return a.key < b.key
end

-- the list for the tooltip and the damage taken by element key; nil when
-- the server sent none (an older server): nothing is said then
local function parseElements(text)
    if type(text) ~= 'string' then
        return nil
    end
    local list, taken = {}, {}
    for key, value in text:gmatch('(%a+):(%d+)') do
        if ELEMENTS[key] then
            value = tonumber(value)
            list[#list + 1] = { key = key, taken = value }
            taken[key] = value
        end
    end
    table.sort(list, elementOrder)
    return list, taken
end

local function elementChange(entry)
    if entry.taken == 0 then
        return tr('immune')
    end
    return string.format('%+d%%', entry.taken - 100)
end

-- The elements of a row as a few marks (huntboard.otui, ElementChip): the
-- weaknesses first, the biggest first, then a gap and what not to use, the
-- immunities and the strongest resistances first (the order of `list`).
-- An element the monster takes normal damage from has no mark.
local CHIP_ELEMENT = {}
for _, key in ipairs(ELEMENT_COLUMNS) do
    CHIP_ELEMENT[key] = true
end
local CHIP_STEP, CHIP_GAP = 17, 6

local function fillElementChips(holder, list)
    if not list then
        return
    end
    local x, weakDone = 0, false
    for _, entry in ipairs(list) do
        if CHIP_ELEMENT[entry.key] and entry.taken ~= 100 then
            local weak, immune = entry.taken > 100, entry.taken == 0
            if not weak and not weakDone then
                weakDone = true
                x = x > 0 and x + CHIP_GAP or 0
            end
            local chip = g_ui.createWidget('ElementChip', holder)
            chip:addAnchor(AnchorLeft, 'parent', AnchorLeft)
            chip:addAnchor(AnchorVerticalCenter, 'parent', AnchorVerticalCenter)
            chip:setMarginLeft(x)
            chip.icon:setImageSource('/game_cyclopedia/images/bestiary/icons/monster-icon-' .. entry.key .. '-resist')
            local name = tr(ELEMENTS[entry.key][1])
            if weak then
                -- a big weakness stands out
                chip:setBorderColor(entry.taken >= 115 and '#60f860' or '#3f8a36')
                chip:setBackgroundColor('#484848')
                chip:setTooltip(tr('%s: it takes %d%% more damage', name, entry.taken - 100))
            elseif immune then
                chip:setBorderColor('#272727')
                chip.icon:setOpacity(0.35)
                chip:setTooltip(tr('%s: immune', name))
            else
                chip:setBorderColor(entry.taken <= 60 and '#d9772e' or '#8a6a2a')
                chip:setBackgroundColor('#484848')
                chip.icon:setOpacity(0.75)
                chip:setTooltip(tr('%s: it takes %d%% less damage', name, 100 - entry.taken))
            end
            x = x + CHIP_STEP
        end
    end
end

-- the tooltip's lines: what it is weak to, what it resists, what it is immune to
local function elementLines(list)
    local weak, resists, immune = {}, {}, {}
    for _, entry in ipairs(list) do
        local name = tr(ELEMENTS[entry.key][1])
        if entry.taken == 0 then
            immune[#immune + 1] = name
        elseif entry.taken > 100 then
            weak[#weak + 1] = name .. ' ' .. elementChange(entry)
        else
            resists[#resists + 1] = name .. ' ' .. elementChange(entry)
        end
    end
    local lines = {}
    if #weak > 0 then
        lines[#lines + 1] = tr('Weak to: %s', table.concat(weak, ', '))
    end
    if #resists > 0 then
        lines[#lines + 1] = tr('Resists: %s', table.concat(resists, ', '))
    end
    if #immune > 0 then
        lines[#lines + 1] = tr('Immune to: %s', table.concat(immune, ', '))
    end
    if #lines == 0 then
        lines[1] = tr('Takes normal damage from every element')
    end
    return table.concat(lines, '\n')
end

local function formatDuration(seconds)
    seconds = math.max(0, math.floor(seconds))
    local days = math.floor(seconds / 86400)
    local hours = math.floor(seconds % 86400 / 3600)
    local minutes = math.floor(seconds % 3600 / 60)
    local secs = seconds % 60
    if days > 0 then
        return string.format('%dd %02dh %02dm', days, hours, minutes)
    end
    return string.format('%02d:%02d:%02d', hours, minutes, secs)
end

local function serverNow()
    return os.time() + timeOffset
end

-- from this experience rate (rounded) a monster counts as very strong: red
-- star with a "!", and the strong shader (the server's rates go up to 5x)
local RATE_ALERT = 4

-- inside this window XP is violet and loot gold, brighter the higher the
-- rate; red stays for real danger (the very strong monster on the map)
local function ramp(t, from, to)
    local function mix(k)
        return math.floor(from[k] + (to[k] - from[k]) * t + 0.5)
    end
    return string.format('#%02x%02x%02x', mix(1), mix(2), mix(3))
end

-- (a rate under 1x, should the server's bands have one again: it takes
-- something away, so it is the kit's red, deeper the lower it is. The server
-- rolls none under 1x since 2026-11-28)
local function lowTone(tenths)
    return ramp(math.max(0, math.min(1, (10 - tenths) / 5)), { 144, 144, 144 }, { 247, 95, 95 })
end

local function xpTone(tenths)
    if tenths < 10 then
        return lowTone(tenths)
    end
    return ramp(math.max(0, math.min(1, (tenths - 10) / 90)), { 144, 144, 144 }, { 255, 255, 255 })
end

-- loot goes from 1x to 3x (its own roll since 2026-10-31)
local function lootTone(tenths)
    if tenths < 10 then
        return lowTone(tenths)
    end
    return ramp(math.max(0, math.min(1, (tenths - 10) / 20)), { 144, 144, 144 }, { 255, 255, 255 })
end

-- rare monsters go from 1x to 4x
local function rareTone(tenths)
    if tenths < 10 then
        return lowTone(tenths)
    end
    return ramp(math.max(0, math.min(1, (tenths - 10) / 30)), { 144, 144, 144 }, { 255, 255, 255 })
end

-- XP 3.5x+ or loot 2.5x+ (the Jackpot filter; the names were orange from
-- XP 2.5x, so a monster marked could be missing from the Jackpot list)
local function isJackpot(monster)
    return (monster.xp or 0) >= 35 or (monster.loot or 0) >= 25
end

local function multText(tenths)
    return 'x' .. oneDecimal(tenths / 10)
end

local function flushSendQueue()
    sendEvent = nil
    local wait = lastSendAt + SEND_INTERVAL - g_clock.millis()
    if wait > 0 then
        sendEvent = scheduleEvent(flushSendQueue, wait)
        return
    end

    local data = table.remove(sendQueue, 1)
    if not data then
        return
    end
    local protocol = g_game.getProtocolGame()
    if protocol then
        protocol:sendExtendedJSONOpcode(HUNT_OPCODE, data)
        lastSendAt = g_clock.millis()
    end
    if #sendQueue > 0 then
        sendEvent = scheduleEvent(flushSendQueue, SEND_INTERVAL)
    end
end

local function send(data)
    -- a newer request of the same kind replaces one still waiting, so after
    -- Hourly, Monthly, Daily clicked quickly only Daily is sent after Hourly
    for i, queued in ipairs(sendQueue) do
        if queued.action == data.action then
            table.remove(sendQueue, i)
            break
        end
    end
    table.insert(sendQueue, data)
    if not sendEvent then
        flushSendQueue()
    end
end

local function clearSendQueue()
    if sendEvent then
        removeEvent(sendEvent)
        sendEvent = nil
    end
    sendQueue = {}
    -- the server forgets the cooldown on logout, so the next login starts fresh
    lastSendAt = 0
end

local function outfitOf(monster)
    return {
        type = monster.type,
        auxType = monster.typeEx,
        head = monster.head,
        body = monster.body,
        legs = monster.legs,
        feet = monster.feet,
        addons = monster.addons,
        mount = 0,
    }
end

local function setBar(bar, tenths, maxTenths, colorOf)
    maxTenths = math.max(maxTenths or rates.max or 100, 10)
    local inner = bar:getWidth() - 2
    local color = (colorOf or xpTone)(tenths)
    bar.fill:setWidth(math.max(1, math.floor(inner * math.min(tenths, maxTenths) / maxTenths)))
    bar.fill:setBackgroundColor(color .. 'b0')
    bar.mark:setMarginLeft(1 + math.floor(inner * 10 / maxTenths))
    bar.value:setText(multText(tenths))
end

-- ---------------------------------------------------------------- rates tab

-- A number typed in a range box: "6000", "6.000" and "6,000" (the marks
-- only group thousands), "6k", "1,5k", "2kk" and "2m" (Tibia's kk is a
-- million). nil when the box is empty, false when it is not a number.
local SUFFIXES = { [''] = 1, k = 1000, kk = 1000000, m = 1000000 }

local function parseAmount(text)
    text = (tostring(text or ''):lower():gsub('%s+', ''))
    if text == '' then
        return nil
    end
    local digits, suffix = text:match('^(%d[%d%.,]*)(%a*)$')
    local multiplier = digits and SUFFIXES[suffix]
    if not multiplier then
        return false
    end
    local value
    if multiplier > 1 then
        -- "1,5k" and "1.5k": here the mark is the decimal point
        value = tonumber((digits:gsub(',', '.')))
    else
        value = tonumber((digits:gsub('[%.,]', '')))
    end
    return value and math.floor(value * multiplier + 0.5) or false
end

local INPUT_COLOR, BAD_INPUT_COLOR = '#dfdfdf', '#f75f5f'

-- the two boxes of a range; a box that is not a number turns red and is
-- left out
local function readRange(minEdit, maxEdit)
    local low, high = parseAmount(minEdit:getText()), parseAmount(maxEdit:getText())
    minEdit:setColor(low == false and BAD_INPUT_COLOR or INPUT_COLOR)
    maxEdit:setColor(high == false and BAD_INPUT_COLOR or INPUT_COLOR)
    return low or nil, high or nil
end

-- the player's own experience gain now, which every "XP per kill" counts:
-- the simple view, the table, its filter and the details say one number
local function expGain()
    local skills = modules.game_skills
    return skills and skills.getExperienceRate and skills.getExperienceRate() or 1
end

local function inRange(value, low, high)
    value = value or 0
    return (not low or value >= low) and (not high or value <= high)
end

local function comboKey(combo, default)
    local option = combo:getCurrentOption()
    return option and option.data or default
end

-- every choice of the filters panel, read once per filtering
local function readFilters(section)
    local filters = {
        search = window.ratesPanel.quickBar.searchEdit:getText():lower():trim(),
        show = comboKey(section.showBox, 'tp'),
        rate = comboKey(section.rateBox, 'any'),
    }
    local mode, element = comboKey(section.elementBox, ''):match('^(%a+):(%a+)$')
    if element then
        filters.element, filters.weak = element, mode == 'weak'
    end
    filters.xpMin, filters.xpMax = readRange(section.xpMin, section.xpMax)
    filters.goldMin, filters.goldMax = readRange(section.goldMin, section.goldMax)
    filters.levelMin, filters.levelMax = readRange(section.levelMin, section.levelMax)
    return filters
end

local function matchesFilter(monster, filters)
    -- an addon picked: only the monsters that drop what it still asks for,
    -- the ones with no teleport of their own too
    if addonHunt and not addonHunt.byMonster[monster.lname] then
        return false
    end
    if (filters.show == 'tp' and monster.tp <= 0 and not addonHunt) or (filters.show == 'noBosses' and monster.boss == 1) then
        return false
    end
    if filters.search ~= '' and not monster.lname:find(filters.search, 1, true) then
        return false
    end
    local rate = filters.rate
    if (rate == 'xp' and monster.xp < 15) or (rate == 'loot' and monster.loot < 15)
        or (rate == 'both' and (monster.xp < 20 or monster.loot < 20))
        or (rate == 'jackpot' and not isJackpot(monster))
        or (rate == 'nerfed' and monster.xp >= 10 and monster.loot >= 10) then
        return false
    end
    if filters.element then
        -- an older server sends no elements: nothing to filter by
        local taken = monster.taken and (monster.taken[filters.element] or 100)
        if not taken or taken < 100 or (filters.weak and taken == 100) then
            return false
        end
    end
    if not inRange(monster.perKill * expGain(), filters.xpMin, filters.xpMax)
        or not inRange(monster.goldPerKill, filters.goldMin, filters.goldMax) then
        return false
    end
    -- the level of a monster an older server does not send stays in
    -- (with an addon picked every level shows: the item may drop from one
    -- monster only)
    if monster.lvl and not addonHunt and not inRange(monster.lvl, filters.levelMin, filters.levelMax) then
        return false
    end
    return true
end

-- the chance, in percent, that `monster` drops an item of the picked addon
-- at its loot rate of this roll (`chance` is out of 100000)
local function addonChance(monster, chance)
    return math.min(100, chance / 1000 * (monster.loot or 10) / 10)
end

local function chanceText(percent)
    if percent >= 10 then
        return string.format('%d%%', math.floor(percent + 0.5))
    elseif percent >= 1 then
        return string.format('%.1f%%', percent)
    end
    return string.format('%.2f%%', percent)
end

-- the best of them for the list's order
local function addonBest(monster)
    local drops = addonHunt and addonHunt.byMonster[monster.lname]
    return drops and addonChance(monster, drops[1].c) or 0
end

-- Every column of the list sorts (a click on its title, a second one
-- reverses it) and the panel's sort list holds the same keys.
-- key -> { a monster's value, biggest first by default, tie-break (biggest first) }
local SORT_SPECS = {
    combined = { function(m) return m.xp + m.loot + (m.hot and 100 or 0) end, true, function(m) return m.perKill end },
    xp = { function(m) return m.xp end, true, function(m) return m.perKill end },
    loot = { function(m) return m.loot end, true, function(m) return m.goldPerKill or 0 end },
    rare = { function(m) return m.rare end, true, function(m) return m.xp end },
    perKill = { function(m) return m.perKill end, true },
    gold = { function(m) return m.goldPerKill end, true },
    xpPerHp = { function(m) return m.xpPerHp end, true },
    level = { function(m) return m.lvl end, false },
    hp = { function(m) return m.hpNow end, true },
    spawns = { function(m) return m.spawns end, true },
    exp = { function(m) return m.exp end, true },
    name = { function(m) return m.lname end, false },
    tp = { function(m) return m.tp > 0 and (m.tpHunts and #m.tpHunts or 1) or 0 end, true },
    -- an addon picked: the best chance of one of its items first
    addon = { function(m) return addonBest(m) end, true, function(m) return m.spawns end },
}
-- an element's column: the damage the monster takes from it, the weakest first
for _, key in ipairs(ELEMENT_COLUMNS) do
    SORT_SPECS['el:' .. key] = { function(m) return m.taken and (m.taken[key] or 100) end, true }
    SORTS[#SORTS + 1] = { key = 'el:' .. key, label = 'Weakest to ' .. key }
end

local function sorterOf(key, desc)
    local spec = SORT_SPECS[key] or SORT_SPECS.combined
    local value, tie = spec[1], spec[3]
    return function(a, b)
        local va, vb = value(a), value(b)
        if va ~= vb then
            -- a number an older server does not send: always last
            if va == nil then
                return false
            elseif vb == nil then
                return true
            end
            if desc then
                return va > vb
            end
            return va < vb
        end
        if tie then
            local ta, tb = tie(a), tie(b)
            if ta ~= tb then
                return ta > tb
            end
        end
        return a.lname < b.lname
    end
end

-- the column titles that sort: { widget id, sort key, title, what it is }
local SORT_HEADS = {
    { 'sortName', 'name', 'Monster', 'Name of the monster.' },
    { 'sortLevel', 'level', 'Lvl', 'The level the Hunt Tasks recommend for the monster.' },
    { 'sortHp', 'hp', 'Health', 'Its health while this rate lasts.' },
    { 'sortXpKill', 'perKill', 'XP/kill', 'Experience per kill for you now.' },
    { 'sortGoldKill', 'gold', 'Gold/kill', 'Gold per kill at this loot rate, at the prices Gersao pays.' },
    { 'sortXpRate', 'xp', 'XP rate', 'The experience rate of this roll.' },
    { 'sortLootRate', 'loot', 'Loot rate', 'The loot rate of this roll.' },
    { 'sortRareRate', 'rare', 'Rare', 'How much more often this monster comes back Pale, Ashen or Obsidian in this roll.' },
    { 'sortTp', 'tp', 'Go', 'The monsters with a hunt teleport first.' },
}

-- the titles show which column sorts and which way
local function updateSortHeads()
    if not window then
        return
    end
    local head = window.ratesPanel.rateHeader
    for _, entry in ipairs(SORT_HEADS) do
        local widget = head[entry[1]]
        if widget then
            local active = entry[2] == currentSort
            widget:setText(tr(entry[3]) .. (active and (sortDesc and ' v' or ' ^') or ''))
            widget:setColor(active and '#f3dcae' or '#909090')
        end
    end
end

-- a column picked: again on the same one reverses it
local function setSort(key, toggle)
    if toggle and key == currentSort then
        sortDesc = not sortDesc
    else
        currentSort = SORT_SPECS[key] and key or 'combined'
        sortDesc = SORT_SPECS[currentSort][2]
    end
    local box = window and window.ratesPanel.filterSection.sortBox
    if box then
        box:setCurrentOptionByData(currentSort, true)
    end
end

-- the buttons show the wait between two hunt teleports (5 s); how many hunts
-- a monster with more than one has is in the tooltip
local warnedHunt, warnedUntil -- the hunt far over his level, clicked once
local function updateTpButtons()
    if warnedHunt and g_clock.millis() > warnedUntil then
        warnedHunt = nil
    end
    local left = math.max(0, tpReadyAt - os.time())
    for _, button in ipairs(tpButtons) do
        if button.go then
            -- the simple view's one button says what it does
            if left > 0 then
                button:setText(tr('Wait %d seconds', left))
            elseif warnedHunt and warnedHunt == button.hunt then
                button:setText(tr('Too strong for you: click again to go'))
            else
                button:setText(tr('Teleport to the hunt'))
            end
        elseif left > 0 then
            button:setText(left .. 's')
        else
            button:setText(tr('Go'))
        end
        button:setEnabled(left == 0)
    end
end

-- the fonts draw one glyph per byte (Latin-1); the server's texts are UTF-8
local function latin1(text)
    return (tostring(text):gsub('[\194\195][\128-\191]', function(pair)
        local a, b = pair:byte(1, 2)
        return string.char((a - 194) * 64 + b)
    end))
end

-- a refusal of the server, for a few seconds where the page count goes
local function showTpMessage(text)
    -- a TP asked from outside the list (the Hunter's Journey card)
    if not window or not window:isVisible() then
        if modules.game_textmessage and modules.game_textmessage.displayFailureMessage then
            modules.game_textmessage.displayFailureMessage(text)
        end
        return
    end
    local label = window.ratesPanel.pageLabel
    if tpMessageEvent then
        removeEvent(tpMessageEvent)
    end
    label:setText(text)
    label:setColor('#f75f5f')
    tpMessageEvent = scheduleEvent(function()
        tpMessageEvent = nil
        if window then
            label:setText(label.pageText or '')
            label:setColor('#c0c0c0')
        end
    end, 6000)
end

-- A hunt whose level shows in red asks for a second click, as the quests
-- do (a level 17 landed in a level 1595 hunt with one). True: not yet.
local function warnHunt(monster)
    local mine = g_game.getLocalPlayer() and g_game.getLocalPlayer():getLevel() or 0
    local lvl = tonumber(monster.lvl) or 0
    if lvl == 0 or mine >= lvl * 0.75 or lvl - mine <= 5 or warnedHunt == monster.name then
        warnedHunt = nil
        return false
    end
    warnedHunt, warnedUntil = monster.name, g_clock.millis() + 8000
    updateTpButtons()
    showTpMessage(tr('%s is level %d and you are %d. Click again to go anyway.', monster.name, lvl, mine))
    scheduleEvent(function()
        if window then
            updateTpButtons()
        end
    end, 8100)
    return true
end

local function teleportTo(name, option)
    if tpReadyAt > os.time() then
        return
    end
    send({ action = 'teleport', name = name, option = option })
end

-- a hunt teleport asked from another window (the Hunter's Journey card);
-- returns the seconds left to wait, 0 when it was sent
function teleportToHunt(name)
    local left = tpReadyAt - os.time()
    if left > 0 then
        return left
    end
    send({ action = 'teleport', name = name })
    return 0
end

-- a hunt of the menu: "2. Near Ventera  -  floor -4  -  346 spawns"
local function huntText(index, hunt)
    local z = tonumber(hunt[2]) or 7
    local floor = z == 7 and tr('ground floor') or tr('floor %+d', 7 - z)
    return string.format('%d. %s', index, tr('Near %s  -  %s', latin1(hunt[1] or '?'), floor))
end

-- a monster with more than one hunt: the player picks where to go
local function chooseHunt(monster)
    if tpReadyAt > os.time() or warnHunt(monster) then
        return
    end
    local menu = g_ui.createWidget('MythosComboBoxPopupMenu')
    menu:setGameMenu(true)
    for i, hunt in ipairs(monster.tpHunts) do
        menu:addOption(huntText(i, hunt), function()
            teleportTo(monster.name, i)
        end)
    end
    menu:display()
end

-- ---------------------------------------------------------------- simple view

-- The list as most players want it (the owner, 2026-11-19: "less information
-- right in front of the player"): each hunt is a name, its level and how
-- good it is in this roll; the chosen one shows the rest on the right, with
-- one button. The table with every column is behind "Table and filters".
local selectedName -- the hunt shown on the right
local cards = {} -- lname -> its row of the list

-- the colour of a level against the player's, and what it means
local function fitOf(lvl)
    local mine = g_game.getLocalPlayer() and g_game.getLocalPlayer():getLevel() or 0
    lvl = tonumber(lvl) or 0
    if lvl == 0 then
        return '#c0c0c0', ''
    elseif mine >= lvl then
        return '#60f860', tr('Good for your level')
    elseif mine >= lvl * 0.75 or lvl - mine <= 5 then
        return '#f7a55f', tr('A little above your level')
    end
    return '#f75f5f', tr('Far above your level')
end

local function tile(widget, key, value, color)
    widget.key:setText(key)
    widget.value:setText(value)
    widget.value:setColor(color or '#dfdfdf')
end

local ELEMENT_ICON = '/game_cyclopedia/images/bestiary/icons/monster-icon-'

local function showDetail(monster)
    local detail = window.ratesPanel.simplePanel.detail
    detail:setVisible(monster ~= nil)
    if not monster then
        return
    end
    selectedName = monster.lname
    for lname, card in pairs(cards) do
        card:setChecked(lname == selectedName)
    end
    detail.pedestal.creature:setOutfit(outfitOf(monster))
    -- the monster's name is the panel's caption
    detail.name:setText('')
    detail:setText(monster.name)
    local color, fit = fitOf(monster.lvl)
    -- its level, what hits harder in this roll, and the elements: weak to
    -- (green), resists (orange), immune to (dimmed); the words on hover
    local level = monster.lvl or '-'
    if monster.guard then
        level = string.format('%s (%s)', level, monster.guard)
        fit = tr('Level %d because of %s, who lives in this hunt.', monster.lvl or 0, monster.guard)
    end
    Facts.fill(detail.level, { { 'level', level, color = color, tip = fit ~= '' and fit or nil },
        monster.dmgMult >= 1.05 and { 'risk', multText(monster.dmgMult * 10), color = '#f7a55f', tip = commaRates(monster.hpMult > 1
            and tr('Stronger at this rate: health x%.1f, damage x%.1f', monster.hpMult, monster.dmgMult) or tr('Hits harder at this rate: damage x%.1f', monster.dmgMult)) } }, { gap = 16 })
    tile(detail.xpTile, tr('XP rate'), multText(monster.xp), xpTone(monster.xp))
    tile(detail.lootTile, tr('Loot rate'), multText(monster.loot), lootTone(monster.loot))
    tile(detail.rareTile, tr('Rare monsters'), multText(monster.rare), rareTone(monster.rare))
    -- what the player gets: the board's number times his own rate of now (a
    -- level 8 read 57 and got 12,937)
    local gain = expGain()
    tile(detail.killTile, tr('XP per kill'), formatShort(math.floor(monster.perKill * gain)))
    detail.killTile:setTooltip(tr('For you, now: your XP Gain Rate is counted.'))
    tile(detail.goldTile, tr('Gold per kill'), monster.goldPerKill and formatNumber(monster.goldPerKill) or '-', '#f7a55f')
    tile(detail.spawnTile, tr('Health'), formatShort(monster.hpNow))
    local entries = {}
    for _, group in ipairs({ 'weak', 'resist', 'immune' }) do
        for _, entry in ipairs(monster.elements or {}) do
            local kind = entry.taken == 0 and 'immune' or entry.taken > 100 and 'weak' or entry.taken < 100 and 'resist'
            if CHIP_ELEMENT[entry.key] and kind == group then
                local name = tr(ELEMENTS[entry.key][1])
                entries[#entries + 1] = { ELEMENT_ICON .. entry.key .. '-resist', kind == 'immune' and '0%' or elementChange(entry), size = 9, off = kind == 'immune',
                    color = kind == 'weak' and '#60f860' or kind == 'resist' and '#f7a55f' or nil,
                    tip = kind == 'weak' and tr('Weak to: %s', name) or kind == 'resist' and tr('Resists: %s', name) or tr('Immune to: %s', name) }
            end
        end
    end
    local half = math.ceil(#entries / 2)
    if #entries <= 5 then
        half = #entries
    end
    Facts.fill(detail.elements1, { unpack(entries, 1, half) }, { gap = 14 })
    Facts.fill(detail.elements2, { unpack(entries, half + 1) }, { gap = 14 })
    -- an addon picked: what this monster drops for it
    local note = ''
    local drops = addonHunt and addonHunt.byMonster[monster.lname]
    if drops then
        local parts = { tr('For the %s addon %d:', addonHunt.n, addonHunt.a) }
        for i = 1, math.min(4, #drops) do
            local drop = drops[i]
            parts[#parts + 1] = tr('%s: %s a kill (you have %d of %d)', drop.name, chanceText(addonChance(monster, drop.c)), math.min(drop.have, drop.count), drop.count)
        end
        if #drops > 4 then
            parts[#parts + 1] = tr('and %d more.', #drops - 4)
        end
        -- no teleport of its own: the hunt it lives in, when one leads there
        if monster.tp <= 0 then
            parts[#parts + 1] = drops.via and tr('It lives in the %s hunt: the teleport goes there.', drops.via) or tr('No hunt teleport leads to it.')
        end
        if addonHunt.summary ~= '' then
            parts[#parts + 1] = addonHunt.summary
        end
        note = table.concat(parts, '\n')
    end
    detail.addonNote:setText(note)
    -- the one action: the monster's own hunt, or the one it lives in
    local go = detail.go
    local goName = monster.tp > 0 and monster.name or (drops and drops.via)
    go:setVisible(goName ~= nil)
    detail.goIcon:setVisible(goName ~= nil)
    local many = goName ~= nil and monster.tp > 0 and monster.tpHunts ~= nil and #monster.tpHunts > 1
    detail.other:setVisible(many)
    detail.team:setVisible(goName ~= nil)
    if goName and modules.game_teamfinder then
        modules.game_teamfinder.dress(detail.team, 'hunt', goName)
    end
    detail.other:setMarginRight(goName and 132 or 0)
    go:setMarginRight((goName and 132 or 0) + (many and 126 or 0))
    if goName then
        go.go = true
        go.hunt = monster.name
        go.hunts = monster.tp > 0 and monster.tpHunts and #monster.tpHunts or 1
        -- one click goes to the first of its hunts; the others wait in a menu
        -- (a beginner had "Near Orc Fortress, floor +3" to choose from)
        go.onClick = function()
            if not warnHunt(monster) then
                teleportTo(goName)
            end
        end
        detail.other:setText(tr('Other places'))
        detail.other.onClick = function()
            chooseHunt(monster)
        end
        go:setTooltip(tr('Teleport to the %s hunt (every 5 seconds)', goName))
        local kept = {}
        for _, button in ipairs(tpButtons) do
            if button ~= go then
                kept[#kept + 1] = button
            end
        end
        kept[#kept + 1] = go
        tpButtons = kept
        updateTpButtons()
    end
end

local function renderCards(first, last)
    local panel = window.ratesPanel.simplePanel
    local list = panel.cardList
    list:destroyChildren()
    cards = {}
    local chosen
    -- the one of his level, the same as on Hoje; far over him, the server's own
    local hot, player = hotMonster(), g_game.getLocalPlayer()
    local level = player and player:getLevel() or 1
    for i = first, last do
        local monster = filtered[i]
        local card = g_ui.createWidget('HuntCard', list)
        local isHot = monster == hot or monster.hot and not forLevel(monster, level)
        card.frame.creature:setOutfit(outfitOf(monster))
        card.name:setText(monster.name)
        -- a jackpot rate: the name in orange, the same rule as the filter
        if isJackpot(monster) then
            card.name:setColor('#f7a55f')
            card:setTooltip(tr('One of the best now: XP x3.5 or more, or loot x2.5 or more.'))
        end
        if monster.guard then
            card:setTooltip(tr('Level %d because of %s, who lives in this hunt.', monster.lvl or 0, monster.guard))
        elseif isHot then
            card:setTooltip(tr('Hot now: the highest XP rate among the hunts of your level, until the rates change.'))
        end
        card.kill:setText(tr('%s XP', formatShort(math.floor(monster.perKill * expGain()))))
        card.kill:setTooltip(tr('For you, now: your XP Gain Rate is counted.'))
        Facts.put(card.level, 'level', monster.lvl or '-', (fitOf(monster.lvl)))
        -- an addon picked: the item of it this monster drops best, after its
        -- level (the list is of every level then)
        local drops = addonHunt and addonHunt.byMonster[monster.lname]
        if drops then
            local text = string.format('%s %s', drops[1].name, chanceText(addonChance(monster, drops[1].c)))
            if #drops > 1 then
                text = text .. string.format('  +%d', #drops - 1)
            end
            if monster.lvl then
                text = monster.lvl .. '  ' .. text
            end
            card.level:setText(text)
            card.level:setColor('#c0c0c0')
        end
        card.hot:setText(isHot and not drops and tr('Hot now') or '')
        if modules.game_teamfinder and monster.tp > 0 and not drops then
            modules.game_teamfinder.count(card.team, 'hunt', monster.name)
        end
        Facts.put(card.xp, 'exp', multText(monster.xp), xpTone(monster.xp))
        Facts.put(card.loot, 'loot', multText(monster.loot))
        card.onClick = function()
            showDetail(monster)
        end
        cards[monster.lname] = card
        if monster.lname == selectedName then
            chosen = monster
        end
    end
    -- the hunt that was open stays; else the first of the page
    showDetail(chosen or filtered[first])
    panel.cardEmpty:setVisible(#filtered == 0)
    panel.cardEmpty:setText(#rates.monsters == 0 and tr('Loading monster rates...') or addonHunt and addonHunt.emptyText or tr('No monster here with these filters. Try "Every level".'))
    panel.cardScroll:setValue(0)
end

local function renderPage()
    if not window then
        return
    end
    local panel = window.ratesPanel
    local list = panel.rateList
    list:destroyChildren()
    tpButtons = {}

    local pages = math.max(1, math.ceil(#filtered / PAGE_SIZE))
    page = math.max(1, math.min(page, pages))
    local first = (page - 1) * PAGE_SIZE + 1
    local last = math.min(#filtered, page * PAGE_SIZE)
    if not filtersShown then
        renderCards(first, last)
    end
    for i = first, filtersShown and last or first - 1 do
        local monster = filtered[i]
        local row = g_ui.createWidget(i % 2 == 0 and 'RateRowEven' or 'RateRow', list)
        row.creature:setOutfit(outfitOf(monster))
        row.name:setText(monster.boss == 1 and (monster.name .. '  [boss]') or monster.name)
        if isJackpot(monster) then
            row.name:setColor('#f7a55f')
            row.name:setTooltip(tr('One of the best now: XP x3.5 or more, or loot x2.5 or more.'))
        elseif monster.boss == 1 then
            row.name:setColor('#e07bff')
        end
        fillElementChips(row.elements, monster.elements)
        -- a column each: level, health (while this rate lasts), XP and gold
        -- per kill, the XP and loot rates
        row.level:setText(monster.lvl and tostring(monster.lvl) or '-')
        -- the same colours as the Quests and Bosses windows: green at or
        -- above the recommended level, orange not far below it, red below
        local mine = g_game.getLocalPlayer() and g_game.getLocalPlayer():getLevel() or 0
        local lvl = tonumber(monster.lvl) or 0
        row.level:setColor(lvl == 0 and '#c0c0c0' or mine >= lvl and '#60f860' or (mine >= lvl * 0.75 or lvl - mine <= 5) and '#f7a55f' or '#f75f5f')
        row.health:setText(formatShort(monster.hpNow))
        row.health:setColor(monster.hpMult > 1 and '#f7a55f' or '#c0c0c0')
        row.perKill:setText(formatShort(math.floor(monster.perKill * expGain())))
        row.perKill:setColor(xpTone(monster.xp))
        row.goldKill:setText(monster.goldPerKill and formatShort(monster.goldPerKill) or '-')
        setBar(row.xpBar, monster.xp)
        setBar(row.lootBar, monster.loot, rates.lootMax, lootTone)
        setBar(row.rareBar, monster.rare, rates.rareMax, rareTone)
        local tooltip = tr('%s\n%s XP per kill for you now (XP rate x%.1f)\nLoot: %.1fx the normal drop chances', monster.name,
            formatNumber(math.floor(monster.perKill * expGain())), monster.xp / 10, monster.loot / 10)
        if monster.goldPerKill then
            tooltip = tooltip .. '\n' .. tr('Gold: %s x %.1f = %s per kill (average, at the prices Gersao pays)',
                formatNumber(monster.gold), monster.loot / 10, formatNumber(monster.goldPerKill))
        end
        if monster.rare > 10 then
            tooltip = tooltip .. '\n' .. tr('Rare monsters: %.1fx more Pale, Ashen and Obsidian', monster.rare / 10)
        elseif monster.rare < 10 then
            tooltip = tooltip .. '\n' .. tr('Rare monsters: %.1fx, fewer Pale, Ashen and Obsidian than usual', monster.rare / 10)
        end
        if monster.lvl then
            tooltip = tooltip .. '\n' .. tr('Recommended level: %d', monster.lvl)
            if monster.guard then
                tooltip = tooltip .. '\n' .. tr('Level %d because of %s, who lives in this hunt.', monster.lvl, monster.guard)
            end
        end
        if monster.dmgMult > 1 then
            if monster.hpMult > 1 then
                tooltip = tooltip .. '\n' .. tr('Tougher while this rate lasts: health x%.2f, damage x%.2f', monster.hpMult, monster.dmgMult)
            else
                tooltip = tooltip .. '\n' .. tr('Hits harder while this rate lasts: damage x%.2f', monster.dmgMult)
            end
        end
        if monster.elements then
            tooltip = tooltip .. '\n' .. elementLines(monster.elements)
        end
        row:setTooltip((commaRates(tooltip)))
        row.tp:setVisible(monster.tp > 0)
        row.tpIcon:setVisible(monster.tp > 0)
        if monster.tp > 0 then
            row.tp.hunts = monster.tpHunts and #monster.tpHunts or 1
            if row.tp.hunts > 1 then
                row.tp:setTooltip(tr('%d hunts of %s: click to pick one (a TP every 5 seconds)', row.tp.hunts, monster.name))
                row.tp.onClick = function()
                    chooseHunt(monster)
                end
            else
                row.tp:setTooltip(tr('Teleport to the %s hunt (every 5 seconds)', monster.name))
                row.tp.onClick = function()
                    if not warnHunt(monster) then
                        teleportTo(monster.name)
                    end
                end
            end
            tpButtons[#tpButtons + 1] = row.tp
        end
    end
    updateTpButtons()

    panel.rateEmpty:setVisible(filtersShown and #filtered == 0)
    panel.rateEmpty:setText(#rates.monsters == 0 and tr('Loading monster rates...') or tr('No monster here with these filters. Try "Every level".'))
    -- a TP refusal on show keeps the label until it goes
    panel.pageLabel.pageText = string.format('%d / %d', page, pages)
    if addonHunt and pages == 1 and currentSort == 'addon' then
        -- why the list is what it is, while an addon is picked
        panel.pageLabel.pageText = tr('%d monsters drop what the %s addon %d still asks for, the best chance first', #filtered, addonHunt.n, addonHunt.a)
    elseif addonHunt and pages == 1 then
        panel.pageLabel.pageText = tr('%d monsters drop what the %s addon %d still asks for', #filtered, addonHunt.n, addonHunt.a)
    end
    if not tpMessageEvent then
        panel.pageLabel:setText(panel.pageLabel.pageText)
    end
    panel.prevPage:setEnabled(page > 1)
    panel.nextPage:setEnabled(page < pages)
    panel.rateScroll:setValue(0)
end

-- ---------------------------------------------------------------- quick bar

-- The list opens simple (the owner, 2026-11-19): the hunts of the player's
-- level, best rate first, with three orders and a name to search. "Filters"
-- opens the whole filter panel and the detail columns (health, elements);
-- the client remembers it open.
local FILTERS_KEY = 'huntboard-filters-shown'
local MINE_KEY = 'huntboard-my-level-off'
-- the order he chose; with none, the hunts of his level open by experience a
-- kill (the order of the page Hoje), every level by the best rate
local SORT_KEY = 'huntboard-sort'
local function chosenSort()
    local key = g_settings.getString(SORT_KEY)
    return SORT_SPECS[key] and key ~= 'addon' and key or nil
end

local function openingSort()
    if not addonHunt then
        setSort(chosenSort() or (g_settings.getBoolean(MINE_KEY) and 'combined' or 'perKill'), false)
    end
end
local rangeLevel -- the level the list was made for

local function myLevelRange()
    local player = g_game.getLocalPlayer()
    if not player then
        return nil
    end
    local level = player:getLevel()
    return tostring(math.floor(level * MY_LEVEL[1])), tostring(math.max(level + MY_LEVEL_ROOM, math.floor(level * MY_LEVEL[2])))
end

-- the chips show what the list is doing, whoever set it (a chip, the
-- filter panel, a column title)
updateQuickBar = function()
    if not window then
        return
    end
    local bar = window.ratesPanel.quickBar
    local section = window.ratesPanel.filterSection
    local low, high = section.levelMin:getText(), section.levelMax:getText()
    local mineLow, mineHigh = myLevelRange()
    -- an addon picked shows every level (an item may drop from one monster
    -- only): the chips say so, and the level ones wait until it is cleared
    bar.mineChip:setChecked(not addonHunt and mineLow ~= nil and low == mineLow and high == mineHigh)
    bar.allChip:setChecked(addonHunt ~= nil or (low == '' and high == ''))
    bar.mineChip:setEnabled(not addonHunt)
    bar.allChip:setEnabled(not addonHunt)
    bar.sortBest:setChecked(currentSort == 'combined' and sortDesc)
    bar.sortXp:setChecked(currentSort == 'perKill' and sortDesc)
    bar.sortGold:setChecked(currentSort == 'gold' and sortDesc)
    bar.filtersButton:setText(filtersShown and tr('Simple view') or tr('Table and filters'))
    bar.filtersButton:setTooltip(filtersShown and tr('Back to one hunt per card.') or tr('The table with every column and every filter.'))
end

local function setLevelRange(low, high)
    local section = window.ratesPanel.filterSection
    section.levelMin:setText(low or '')
    section.levelMax:setText(high or '')
end

function setFiltersShown(shown)
    filtersShown = shown and true or false
    if not window then
        return
    end
    local panel = window.ratesPanel
    panel.filterSection:setVisible(filtersShown)
    panel.filterSection:setHeight(filtersShown and 84 or 0)
    panel.filterSection:setMarginTop(filtersShown and 6 or 0)
    -- the table with every column goes with the filters; without them, the
    -- simple view (renderCards)
    panel.rateHeader:setVisible(filtersShown)
    panel.rateList:setVisible(filtersShown)
    panel.rateScroll:setVisible(filtersShown)
    panel.simplePanel:setVisible(not filtersShown)
end

function toggleFilters()
    setFiltersShown(not filtersShown)
    g_settings.set(FILTERS_KEY, filtersShown)
    updateQuickBar()
    renderPage()
end

local function applyFilters()
    if not window then
        return
    end
    local section = window.ratesPanel.filterSection
    local filters = readFilters(section)

    filtered = {}
    for _, monster in ipairs(rates.monsters) do
        if matchesFilter(monster, filters) then
            filtered[#filtered + 1] = monster
        end
    end
    table.sort(filtered, sorterOf(currentSort, sortDesc))
    -- the advanced filter's steps (advanced.lua) run over what is left
    local total, counts = #filtered, nil
    if advancedApply then
        filtered, counts = advancedApply(filtered)
        advancedShowResult(total, counts, #filtered, filtered)
    end
    local button = section.advancedButton
    if button then
        local count = advancedActiveCount and advancedActiveCount() or 0
        button:setText(count > 0 and tr('Advanced (%d)', count) or tr('Advanced'))
        button:setColor(count > 0 and '#60f860' or '#dfdfdf')
    end
    page = 1
    updateSortHeads()
    updateQuickBar()
    renderPage()
end

-- a step of the advanced filter changed
function onAdvancedChanged()
    applyFilters()
end

local RANGE_BOXES = { 'xpMin', 'xpMax', 'goldMin', 'goldMax', 'levelMin', 'levelMax' }

-- the panel's buttons, tooltips and the element icons of the list header
local function setupFilterPanel()
    local section = window.ratesPanel.filterSection
    local hint = tr('A number: 6000, 6.000, 6k or 1,5kk. Empty: no limit.')
    for _, id in ipairs(RANGE_BOXES) do
        section[id]:setTooltip(hint)
    end
    section.xpLabel:setTooltip(tr('Experience per kill for you now: the XP/kill column.'))
    section.goldLabel:setTooltip(tr('Gold per kill at this loot rate, at the prices Gersao pays: the Gold/kill column.'))
    section.levelLabel:setTooltip(tr('The level the Hunt Tasks recommend for the monster.'))
    section.rateBox:setTooltip(tr('One of the best now: XP x3.5 or more, or loot x2.5 or more.'))
    section.elementBox:setTooltip(tr('Weak to: it takes more damage from the element. No resistance: it takes at least the normal damage.'))

    section.myLevel.onClick = function()
        local player = g_game.getLocalPlayer()
        if not player then
            return
        end
        local level = player:getLevel()
        section.levelMin:setText(tostring(math.floor(level * MY_LEVEL[1])))
        section.levelMax:setText(tostring(math.max(level + MY_LEVEL_ROOM, math.floor(level * MY_LEVEL[2]))))
        onFilterChanged()
    end
    section.myLevel.onHoverChange = function(widget, hovered)
        local player = g_game.getLocalPlayer()
        if hovered and player then
            local level = player:getLevel()
            widget:setTooltip(tr('Monsters for your level: %d to %d.', math.floor(level * MY_LEVEL[1]), math.max(level + MY_LEVEL_ROOM, math.floor(level * MY_LEVEL[2]))))
        end
    end
    local bar = window.ratesPanel.quickBar
    bar.mineChip:setTooltip(tr('The hunts for your level.'))
    bar.allChip:setTooltip(tr('The hunts of every level.'))
    bar.sortBest:setTooltip(tr('XP rate and loot rate together, the best first.'))
    bar.sortXp:setTooltip(tr('The most experience per kill first.'))
    bar.sortGold:setTooltip(tr('The most gold per kill first.'))
    bar.mineChip.onClick = function()
        setLevelRange(myLevelRange())
        g_settings.set(MINE_KEY, false)
        if not chosenSort() then
            openingSort()
        end
        applyFilters()
    end
    bar.allChip.onClick = function()
        setLevelRange()
        g_settings.set(MINE_KEY, true)
        if not chosenSort() then
            openingSort()
        end
        applyFilters()
    end
    for id, key in pairs({ sortBest = 'combined', sortXp = 'perKill', sortGold = 'gold' }) do
        bar[id].onClick = function()
            setSort(key, false)
            g_settings.set(SORT_KEY, currentSort)
            applyFilters()
        end
    end
    section.advancedButton.onClick = function()
        openAdvanced()
    end
    section.advancedButton:setTooltip(tr('Filters that stack like a spreadsheet: keep only, sort by, keep the first N... over what the filters here let through.'))
    section.clearButton.onClick = function()
        advancedClear()
        window.ratesPanel.quickBar.searchEdit:setText('')
        for _, id in ipairs(RANGE_BOXES) do
            section[id]:setText('')
        end
        section.showBox:setCurrentIndex(1, true)
        section.rateBox:setCurrentIndex(1, true)
        section.elementBox:setCurrentIndex(1, true)
        applyFilters()
    end

    local sortHint = tr('Click to sort, click again to reverse.')
    window.ratesPanel.rateHeader.elementHead:setTooltip(tr('Green: the monster takes more damage from the element.\nAmber: it resists it.\nGrey: it is immune.'))
    -- every other column title sorts too
    local titles = window.ratesPanel.rateHeader
    for _, entry in ipairs(SORT_HEADS) do
        local widget = titles[entry[1]]
        if widget then
            widget:setTooltip(tr(entry[4]) .. '\n' .. sortHint)
            widget.onClick = function()
                setSort(entry[2], true)
                g_settings.set(SORT_KEY, currentSort)
                applyFilters()
            end
        end
    end
    updateSortHeads()
end

-- ---------------------------------------------------------------- leaderboard tab

local function valueText(category, value)
    if category == 'kills' then
        return tr('%s kills', formatNumber(value))
    end
    return tr('%s xp', formatShort(value))
end

local function fillColumn(column, category, entries, mine)
    column.list:destroyChildren()
    for i, entry in ipairs(entries or {}) do
        local row = g_ui.createWidget(i % 2 == 0 and 'BoardRowEven' or 'BoardRow', column.list)
        row.position:setText(tostring(i))
        local medal = MEDALS[i]
        if medal then
            row.position:setColor(medal.text)
        end
        row.name:setText(entry.name)
        row.info:setText(tr('Level %d %s', entry.level or 0, entry.vocation or ''))
        row.value:setText(valueText(category, entry.value))
        if entry.me then
            row:setBackgroundColor('#60f86022')
            row.name:setColor('#60f860')
        end
    end
    column.empty:setVisible(#(entries or {}) == 0)
    if mine and (mine[category] or 0) > 0 then
        column.mine:setText(tr('You: #%d with %s', mine[category .. 'Rank'] or 0, valueText(category, mine[category])))
        column.mine:setColor('#60f860')
    else
        column.mine:setText(tr('You have not scored in this period yet.'))
        column.mine:setColor('#909090')
    end
end

local function renderBoard()
    if not window then
        return
    end
    local panel = window.boardPanel
    panel.hourTab:setChecked(currentPeriod == 'hour')
    panel.dayTab:setChecked(currentPeriod == 'day')
    panel.monthTab:setChecked(currentPeriod == 'month')

    local board = boards[currentPeriod]
    local rewards = board and board.rewards or {}
    local prizeParts = {}
    for position, coins in ipairs(rewards) do
        prizeParts[#prizeParts + 1] = string.format('#%d: %s', position, formatNumber(coins))
    end
    panel.prize:setText(#prizeParts > 0 and tr('Prize per category  %s Mythos Coins', table.concat(prizeParts, '  ')) or '')

    panel.killsColumn:setText(tr('Most Monsters Killed - %s', tr(PERIOD_LABELS[currentPeriod])))
    panel.expColumn:setText(tr('Most Experience - %s', tr(PERIOD_LABELS[currentPeriod])))
    if not board then
        fillColumn(panel.killsColumn, 'kills', {}, nil)
        fillColumn(panel.expColumn, 'experience', {}, nil)
        return
    end
    fillColumn(panel.killsColumn, 'kills', board.kills, board.me)
    fillColumn(panel.expColumn, 'experience', board.experience, board.me)

    panel.history:destroyChildren()
    for _, entry in ipairs(board.recent or {}) do
        local line = g_ui.createWidget('HistoryLine', panel.history)
        line:setText(tr('%s, %s: %s was #%d in %s with %s and won %s Mythos Coins', tr(PERIOD_LABELS[entry.period] or ''), entry.when or '',
            entry.name or '?', entry.position or 1, entry.category == 'kills' and tr('kills') or tr('experience'),
            valueText(entry.category, entry.value), formatNumber(entry.coins)))
        if entry.period == 'month' then
            line:setColor('#f7a55f')
        elseif entry.period == 'day' then
            line:setColor('#3d9bff')
        end
    end
    if #(board.recent or {}) == 0 then
        local line = g_ui.createWidget('HistoryLine', panel.history)
        line:setText(tr('No period has closed yet.'))
        line:setColor('#909090')
    end
end

-- ---------------------------------------------------------------- timers

-- why the last online minute did not count (the board's onlineSkip), under
-- the bar: the coin counts only while hunting, for one character of the
-- account and a few accounts per connection
local ONLINE_SKIP_TEXTS = {
    idle = 'Counts only while you hunt (monster experience in the last %d min)',
    account = 'Another character of this account is counting',
    ip = 'Other accounts on this connection are already counting',
}

local function updateOnline()
    if not window then
        return
    end
    local bar = window.onlineBar
    local goal = math.max(1, online.goal)
    local minutes = math.min(online.minutes, goal)
    bar.fill:setWidth(math.max(1, math.floor((bar:getWidth() - 2) * minutes / goal)))
    bar.value:setText(tr('%d / %d min', minutes, goal))
    -- why the last minute did not count: in the tooltip, and the bar greys
    -- while it waits (it was an orange line under the bar, over the filters)
    local skip = ONLINE_SKIP_TEXTS[online.skip]
    bar.fill:setBackgroundColor(skip and '#707070' or '#f7a55f')
    local tip = tr('You get %d Mythos Coin(s) for every %d minutes hunting online.', online.amount, goal)
    if skip then
        tip = tr(skip, online.activeMinutes or 15) .. '\n' .. tip
    end
    bar:setTooltip(tip)
    bar.value:setTooltip(tip)
    window.onlineTitle:setTooltip(tip)
end

local function tick()
    tickEvent = nil
    if not window or not window:isVisible() then
        return
    end
    local now = serverNow()
    if rates.nextAt > 0 then
        local left = rates.nextAt - now
        if left <= 0 then
            window.countdown:setText(tr('Rolling new rates...'))
            if left < -5 and left > -20 and currentTab == 'rates' then
                rates.nextAt = 0
                send({ action = 'rates' })
            end
        else
            window.countdown:setText(tr('New rates in %s', formatDuration(left)))
        end
    end
    updateTpButtons()
    local board = boards[currentPeriod]
    if board and board.endsAt then
        local left = board.endsAt - now
        window.boardPanel.ends:setText(left > 0 and tr('%s leaderboard ends in %s', tr(PERIOD_LABELS[currentPeriod]), formatDuration(left)) or tr('Paying the winners...'))
    end
    tickEvent = scheduleEvent(tick, 1000)
end

local function startTick()
    if tickEvent then
        removeEvent(tickEvent)
    end
    tickEvent = scheduleEvent(tick, 10)
end

-- ---------------------------------------------------------------- toast

local function hideToast()
    if toastEvent then
        removeEvent(toastEvent)
        toastEvent = nil
    end
    if toast then
        toast:destroy()
        toast = nil
    end
end

local function showToast(title, text, iconSetup, seconds)
    hideToast()
    local parent = modules.game_interface and modules.game_interface.getRootPanel() or rootWidget
    toast = g_ui.createWidget('HuntToast', parent)
    toast:addAnchor(AnchorTop, 'parent', AnchorTop)
    toast:addAnchor(AnchorHorizontalCenter, 'parent', AnchorHorizontalCenter)
    toast:setMarginTop(40)
    toast.title:setText(title)
    toast.text:setText(text)
    if iconSetup then
        iconSetup(toast.icon)
    end
    toast.open.onClick = function()
        hideToast()
        if not window:isVisible() or currentTab ~= 'rates' then
            openSection('rates')
        end
    end
    toast.onClick = hideToast
    toastEvent = scheduleEvent(hideToast, (seconds or 12) * 1000)
end

-- ---------------------------------------------------------------- rate next to the monsters

-- the rates (tenths) of each monster, by lower-case name: { xp, loot, rare }
local rateByName = {}

---The XP a kill of this monster gives this player now, from its base XP: the
---number of this window, for the Quests and Bosses windows (they showed the
---base one: 450 against 101.2k)
function killXp(name, base)
    local rate = rateByName[tostring(name or ''):lower()]
    return math.floor((tonumber(base) or 0) * (rate and rate.xp / 10 or 1) * expGain())
end

-- the shader of a very strong monster (experience rate RATE_ALERT or more):
-- game_shaders' "Hunt - Strong", a red heartbeat. A rare tier's own shader
-- comes before it (Creature::setStrongShader).
local STRONG_SHADER = 'Hunt - Strong'

-- What a monster shows of its rates: the experience in words (ratetags.lua)
-- and, for loot and rare monsters, icons above its name
-- (Creature::setBoostBadges), from 2x, no number: the colour says how near
-- the rate is to the highest (green, yellow, orange, red at the top):
--   experience  the letters XP and, from RATE_ALERT, the strong shader:
--               that rate also makes the monster tougher
--   loot        a loot bag
--   rare        crystals: the chance of a rare monster
local function labelCreature(creature)
    if not creature or not creature.setRateText or not creature:isMonster() then
        return
    end
    -- the number beside the health bar gave way to the icons above the name
    creature:setRateText('')
    -- clients from before the badges and the shader have neither
    if not creature.setBoostBadges then
        return
    end
    local entry = rateByName[creature:getName():lower()]
    if not entry then
        creature:setBoostBadges(0, 0, 0)
        creature:setStrongShader('')
        RateTags.remove(creature)
        return
    end
    -- the experience in small words under the health bar, in place of the
    -- badge's letters
    RateTags.set(creature, entry.xp)
    creature:setBoostBadges(entry.loot, entry.rare, 10)
    creature:setStrongShader(math.floor(entry.xp / 10 + 0.5) >= RATE_ALERT and STRONG_SHADER or '')
end

local function labelAll()
    local player = g_game.getLocalPlayer()
    if not player then
        return
    end
    for _, creature in ipairs(g_map.getSpectators(player:getPosition(), true)) do
        labelCreature(creature)
    end
end

-- ---------------------------------------------------------------- server messages

local handlers = {}

-- ---------------------------------------------------------------- NEW RATES

-- the roll of rates the player has seen: opened the list, or closed the
-- new rates' chip over the map (brevespanel's point)
local SEEN_KEY = 'huntboard_rates_seen'

local function markRatesSeen()
    if rates.slot >= 0 and g_settings.getNumber(SEEN_KEY) ~= rates.slot then
        g_settings.set(SEEN_KEY, rates.slot)
        g_settings.save()
    end
end

-- The hunt "em alta" for him: the best experience rate among the hunts of his
-- level with a teleport, never far under it (a level 15 was sent to Rats).
-- The server's HuntBoard.hotFor picks the same way: change both together.
hotMonster = function()
    local player = g_game.getLocalPlayer()
    local level = player and player:getLevel() or 1
    local best
    for _, monster in ipairs(rates.monsters or {}) do
        if forLevel(monster, level) and (monster.lvl or 0) >= level * 0.75 and monster.tp > 0 and monster.boss ~= 1 and monster.exp > 0 and monster.xp > 10 then
            if not best or monster.xp > best.xp or monster.xp == best.xp and (monster.loot > best.loot or monster.loot == best.loot and monster.name < best.name) then
                best = monster
            end
        end
    end
    return best
end

-- once for every roll of the rates, until the player closes it or opens the list
local function pointNewRates()
    local panel = modules.game_brevespanel
    if not panel or not panel.point or rates.slot < 0 or #rates.monsters == 0 then
        return
    end
    if window and window:isVisible() and currentTab == 'rates' then
        markRatesSeen()
        panel.hidePoint('rates')
        return
    end
    if g_settings.getNumber(SEEN_KEY) == rates.slot then
        return
    end
    -- the Hunter's Journey card already points at the hunts
    local journey = modules.game_journey
    if journey and journey.isShowingCard and journey.isShowingCard() then
        return
    end
    -- the page Hoje's one, so both say the same (else the best rate of all)
    local player = g_game.getLocalPlayer()
    local level = player and player:getLevel() or 1
    local hot = hotMonster()
    local best = hot
    for _, monster in ipairs(hot and {} or rates.monsters) do
        if monster.tp > 0 and forLevel(monster, level) and (not best or monster.xp + monster.loot > best.xp + best.loot) then
            best = monster
        end
    end
    -- (one line, the HUD kit's chip: the best hunt's rates, 2026-12-07)
    panel.point('rates', hot and tr('Hot now') or tr('New rates'),
        best and commaRates(string.format('%s  XP x%.1f  Loot x%.1f', best.name, best.xp / 10, best.loot / 10)) or tr('Teleports to the hunts here'),
        markRatesSeen)
end

---The hot hunt, for the page Hoje (game_mythos): { name, xp } or nil.
function hotHunt()
    local best = hotMonster()
    return best and { name = best.name, xp = best.xp / 10 } or nil
end

function handlers.rates(data)
    timeOffset = (data.now or os.time()) - os.time()
    -- the server's leaderboard switch (nil from an older server: unchanged)
    if data.leaderboard ~= nil then
        setBoardOn(data.leaderboard ~= false)
    end
    rates.slot = data.slot or -1
    rates.nextAt = data.nextAt or 0
    rates.interval = data.interval or 7200
    rates.max = data.max or 100
    rates.lootMax = data.lootMax or 30
    rates.rareMax = data.rareMax or 40
    -- the top of each rate, for the colour of the icons on the monsters
    if Creature and Creature.setBoostMaxima then
        Creature.setBoostMaxima(rates.lootMax, rates.rareMax, rates.max)
    end
    local fields = data.fields or {}
    local index = {}
    for i, name in ipairs(fields) do
        index[name] = i
    end
    local monsters = {}
    for _, raw in ipairs(data.monsters or {}) do
        local monster = {}
        for name, i in pairs(index) do
            monster[name] = raw[i]
        end
        monster.name = tostring(monster.name or '?')
        monster.lname = monster.name:lower()
        monster.exp = tonumber(monster.exp) or 0
        monster.hp = tonumber(monster.hp) or 0
        monster.spawns = tonumber(monster.spawns) or 0
        -- how many hunts the TP goes to; with two or more, { town, floor, spawns } of each
        monster.tp = tonumber(monster.tp) or 0
        if type(monster.tpHunts) ~= 'table' or #monster.tpHunts < 2 then
            monster.tpHunts = nil
        end
        monster.xp = tonumber(monster.xp) or 10
        monster.loot = tonumber(monster.loot) or 10
        -- rare monsters rate (1x-4x); 1x with a server that does not send it
        monster.rare = tonumber(monster.rare) or 10
        -- the server's pick of this roll for a range of level
        monster.hot = tonumber(monster.hot) == 1
        monster.elements, monster.taken = parseElements(monster.elements)
        monster.perKill = monster.exp * monster.xp / 10
        -- the Hunt Tasks' recommended level; nil with a server that does not send it
        monster.lvl = tonumber(monster.lvl)
        monster.guard = type(monster.guard) == 'string' and monster.guard ~= '' and monster.guard or nil
        if monster.lvl and monster.lvl <= 0 then
            monster.lvl = nil
        end
        -- gold per kill: the server's average at the normal loot rate (what
        -- Gersao pays for the items, the coins at their worth) times this
        -- monster's loot rate; nil with a server that does not send it
        monster.gold = tonumber(monster.gold)
        monster.goldPerKill = monster.gold and math.floor(monster.gold * monster.loot / 10 + 0.5) or nil
        -- a monster with an experience rate above 1x is tougher (server:
        -- huntboard strength)
        monster.hpMult, monster.dmgMult = 1, 1
        local strength = data.strength
        local rate = monster.xp / 10
        if strength and rate > 1 and (monster.boss ~= 1 or strength.bosses == 1) then
            monster.hpMult = 1 + (rate - 1) * (tonumber(strength.hp) or 0) / 100
            monster.dmgMult = 1 + (rate - 1) * (tonumber(strength.dmg) or 0) / 100
        end
        monster.hpNow = math.floor(monster.hp * monster.hpMult)
        monster.xpPerHp = monster.perKill / math.max(1, monster.hpNow)
        monsters[#monsters + 1] = monster
    end
    rates.monsters = monsters
    rateByName = {}
    for _, monster in ipairs(monsters) do
        rateByName[monster.lname] = { xp = monster.xp, loot = monster.loot, rare = monster.rare }
    end
    labelAll()
    -- (the list is built when the window shows: the rates come a few seconds
    -- after the login and again at every roll, in the middle of a hunt, and
    -- sorting the whole list and building a page of rows behind a closed
    -- window was work nobody saw)
    if window then
        updateFooter()
        if window:isVisible() then
            applyFilters()
        else
            listStale = true
        end
    end
    pointNewRates()
    -- no best rate over the Teleports row (the owner, 2026-11-19): the row
    -- is the bar's gold one, and the window opens sorted by the best rate
    local panel = modules.game_brevespanel
    if panel and panel.setFeatureFlag then
        panel.setFeatureFlag('rates', nil)
    end
end

-- the hunts round the great black hole, his own (the server's hunt_orbit.lua)
function handlers.orbit(data)
    if modules.game_tplabels and modules.game_tplabels.setOrbit then
        modules.game_tplabels.setOrbit(data.spots)
    end
end

-- the experience rate of a monster in this roll, in tenths; nil: not known yet
function rateOf(name)
    local entry = rateByName[tostring(name or ''):lower()]
    return entry and entry.xp or nil
end

function handlers.board(data)
    timeOffset = (data.now or os.time()) - os.time()
    setBoardOn(not data.off)
    if not data.off then
        boards[data.period or 'hour'] = data
    end
    online.minutes = data.online or online.minutes
    online.goal = data.onlineGoal or online.goal
    online.amount = data.onlineAmount or online.amount
    online.skip = data.onlineSkip -- nil: the last minute counted
    online.activeMinutes = data.onlineActiveMinutes or online.activeMinutes
    updateOnline()
    if boardOn and data.period == currentPeriod then
        renderBoard()
    end
end

function handlers.ratesChanged(data)
    rates.nextAt = data.nextAt or rates.nextAt
    -- the labels on the monsters need the new rates too; the NEW RATES
    -- callout comes with them. Every client gets this notice in the same
    -- second, and the list is about 65 KB: each one asks a moment later, at
    -- random (soon when the window is open), not all at once
    if ratesEvent then
        removeEvent(ratesEvent)
    end
    local open = window and window:isVisible()
    ratesEvent = scheduleEvent(function()
        ratesEvent = nil
        if g_game.isOnline() then
            send({ action = 'rates' })
        end
    end, math.random(open and 200 or 1000, open and 2000 or 20000))
end

function handlers.coins(data)
    local text
    if data.reason == 'online' then
        online.minutes = 0
        updateOnline()
        text = tr('+%d Mythos Coin for playing 1 hour. Thanks for playing!', data.amount or 1)
    else
        text = tr('+%s Mythos Coins for winning the leaderboard!', formatNumber(data.amount or 0))
    end
    if data.balance then
        text = text .. '\n' .. tr('Balance: %s Mythos Coins', formatNumber(data.balance))
    end
    showToast(tr('Mythos Coins received'), text, function(icon)
        icon:setImageSource('/images/store/icon-tibiacoin')
        icon:setImageClip('0 0 0 0') -- whole image (an empty string is not a rect and threw)
    end, 8)
end

-- the server sends it under this name (old clients crashed on the toast)
handlers.coinsToast = handlers.coins

-- ---------------------------------------------------------------- addon hunts

local function addonLabel(entry)
    return tr('%s addon %d', entry.n, entry.a)
end

-- the chip in the list's place while an addon is picked: "Addon: <name> x",
-- a click clears it (the owner, 2026-12-03: the addon was "um pouco
-- estranho", a list far from the other filters that changed the list, its
-- order and the cards' text with nothing to say so)
local function updateAddonChip()
    local bar = window and window.ratesPanel.quickBar
    if not bar then
        return
    end
    local on = addonHunt ~= nil
    bar.addonBox:setVisible(not on)
    bar.addonChip:setVisible(on)
    if not on then
        return
    end
    local chip = bar.addonChip
    local name = addonHunt.n
    -- as much of the outfit's name as fits the chip; all of it in the tooltip
    local function label(cut)
        return tr('Addon: %s', (cut and (name:gsub('%s+$', '') .. '...') or name) .. ' ' .. addonHunt.a) .. '  ' .. IMMUNE_MARK
    end
    chip:setText(label(false))
    while #name > 3 and chip:getTextSize().width > chip:getWidth() - 12 do
        name = name:sub(1, -2)
        chip:setText(label(true))
    end
    bar.addonChip:setTooltip(tr('Only the monsters that drop what the %s still asks for, of every level, the best chance first.\nClick to go back to every hunt.',
        tr('%s addon %d', addonHunt.n, addonHunt.a)))
end

-- the list of the quick bar: nothing picked, then every addon the character
-- can still take for items
local function fillAddonBox()
    local box = window and window.ratesPanel.quickBar.addonBox
    if not box then
        return
    end
    local current = addonHunt and addonHunt.k or 0
    box.filling = true
    box:clearOptions()
    box:addOption(tr('Hunts for an addon...'), 0)
    local listed = false
    for _, entry in ipairs(addonList) do
        box:addOption(addonLabel(entry), entry.k)
        listed = listed or entry.k == current
    end
    if current ~= 0 and not listed then
        box:addOption(addonLabel(addonHunt), current)
    end
    box:setCurrentOptionByData(current, true)
    box.filling = false
    updateAddonChip()
end

-- an addon of the list picked (0: none): the server says which monsters
-- drop its items
function pickAddon(key)
    key = tonumber(key) or 0
    if key == 0 then
        addonWanted = nil
        if addonHunt then
            addonHunt = nil
            if currentSort == 'addon' and sortBeforeAddon then
                currentSort, sortDesc = sortBeforeAddon[1], sortBeforeAddon[2]
            end
            sortBeforeAddon = nil
        end
        fillAddonBox()
        applyFilters()
        return
    end
    addonWanted = key
    send({ action = 'addonHunt', k = key })
end

-- from the Customise Character window: the hunts of one of its addons
function showAddonHunt(key)
    if not window or not tonumber(key) then
        return
    end
    if not window:isVisible() then
        currentTab = 'rates'
        toggle()
    elseif currentTab ~= 'rates' then
        selectTab('rates')
    end
    window:raise()
    window:focus()
    pickAddon(key)
end

function handlers.addonList(data)
    addonList = type(data.addons) == 'table' and data.addons or {}
    for _, entry in ipairs(addonList) do
        entry.n = latin1(tostring(entry.n or ''))
    end
    fillAddonBox()
end

function handlers.addonHunt(data)
    if tonumber(data.k) ~= addonWanted then
        return
    end
    data.k = tonumber(data.k)
    data.n = latin1(tostring(data.n or ''))
    data.a = tonumber(data.a) or 1
    local items = type(data.items) == 'table' and data.items or {}
    -- the items still missing; all of them when nothing is
    local anyMissing = false
    for _, item in ipairs(items) do
        if (item.have or 0) < (item.count or 1) then
            anyMissing = true
        end
    end
    local byMonster, bossOnly, nowhere = {}, {}, {}
    for _, item in ipairs(items) do
        local have, count = tonumber(item.have) or 0, tonumber(item.count) or 1
        if not anyMissing or have < count then
            local name = latin1(tostring(item.name or ''))
            local drops = type(item.drops) == 'table' and item.drops or {}
            for _, drop in ipairs(drops) do
                local lname = tostring(drop[1]):lower()
                byMonster[lname] = byMonster[lname] or {}
                table.insert(byMonster[lname], { name = name, c = tonumber(drop[2]) or 0, have = have, count = count })
                if type(drop[3]) == 'string' and drop[3] ~= '' then
                    byMonster[lname].via = latin1(drop[3])
                end
            end
            -- the lever bosses that drop it, whether a hunt has it or not
            local bosses = type(item.bosses) == 'table' and item.bosses or {}
            if #bosses > 0 then
                bossOnly[#bossOnly + 1] = string.format('%s (%s)', name, latin1(table.concat(bosses, ', ')))
            elseif #drops == 0 then
                nowhere[#nowhere + 1] = name
            end
        end
    end
    for _, drops in pairs(byMonster) do
        table.sort(drops, function(a, b)
            return a.c > b.c
        end)
    end
    data.byMonster = byMonster
    -- what the list cannot show: the items only a boss drops, the gold
    local lines = {}
    if data.owned then
        lines[#lines + 1] = tr('You already have this addon.')
    end
    if #bossOnly > 0 then
        lines[#lines + 1] = tr('From bosses (the Bosses tab): %s.', table.concat(bossOnly, '; '))
    end
    if #nowhere > 0 then
        lines[#lines + 1] = tr('No monster drops: %s.', table.concat(nowhere, ', '))
    end
    if (tonumber(data.gold) or 0) > 0 then
        lines[#lines + 1] = tr('It also costs %s gold.', formatNumber(data.gold))
    end
    data.summary = table.concat(lines, '\n')
    data.emptyText = (next(byMonster) and tr('No monster here with these filters. Try "Every level".') or tr('No hunt monster drops what the %s addon %d still asks for.', data.n, data.a))
        .. (data.summary ~= '' and ('\n' .. data.summary) or '')

    if not addonHunt then
        sortBeforeAddon = { currentSort, sortDesc }
    end
    addonHunt = data
    currentSort, sortDesc = 'addon', true
    fillAddonBox()
    applyFilters()
end

-- answer to a TP (and, on opening, the wait left)
function handlers.teleport(data)
    tpReadyAt = os.time() + (tonumber(data.wait) or 0)
    updateTpButtons()
    if not data.text then
        return
    end
    local text = latin1(data.text)
    if data.ok then
        hide()
        if modules.game_textmessage and modules.game_textmessage.displayGameMessage then
            modules.game_textmessage.displayGameMessage(text)
        end
    else
        showTpMessage(text)
    end
end

local function onHuntOpcode(protocol, opcode, data)
    if type(data) ~= 'table' then
        return
    end
    local handler = handlers[data.action]
    if handler then
        handler(data)
    end
end

-- ---------------------------------------------------------------- public (otui)

function onFilterChanged()
    if filterEvent then
        removeEvent(filterEvent)
    end
    filterEvent = scheduleEvent(function()
        filterEvent = nil
        applyFilters()
    end, 250)
end

function changePage(delta)
    page = page + delta
    renderPage()
end

-- with the Mythos panel, Hunt Rates and Leaderboard open as two windows
-- (the same window showing one section, without the tabs)
local SECTIONS = {
    rates = { title = 'Hunts TP', intro = 'Pick a hunt and teleport to it.' },
    board = { title = 'Leaderboard', intro = 'Top hunters of the hour, day and month' },
}

function updateFooter()
    if not window then
        return
    end
    -- no explanation at the foot of the window: the countdown and the
    -- columns' tooltips say it
    window.footer:setText('')
end

local function updateSectionButtons()
    local visible = window and window:isVisible()
    for tab, button in pairs(sectionButtons) do
        button:setOn(visible and currentTab == tab)
    end
end

function selectTab(tab)
    if tab == 'board' and not boardOn then
        tab = 'rates'
    end
    currentTab = tab
    window.ratesTab:setChecked(tab == 'rates')
    window.boardTab:setChecked(tab == 'board')
    window.ratesPanel:setVisible(tab == 'rates')
    window.boardPanel:setVisible(tab == 'board')
    local split = next(sectionButtons) ~= nil
    window.ratesTab:setVisible(not split)
    window.boardTab:setVisible(not split and boardOn)
    -- the title row of the Hunts: when the rates roll again (the window's
    -- title says what it is); the Leaderboard's keeps its one line
    window.sectionIntro:setVisible(split and tab == 'board')
    window.countdown:setVisible(tab == 'rates')
    window.countdown:setMarginLeft(split and 0 or 296)
    if split then
        window:setText(tr(SECTIONS[tab].title))
        window.sectionIntro:setText(tr(SECTIONS[tab].intro))
    end
    -- the title bar holds the tabs of the hub (Hunts, Bosses, Quests,
    -- Ranking): the lit one says which this is
    if modules.game_brevespanel and modules.game_brevespanel.setHubCurrent then
        modules.game_brevespanel.setHubCurrent(window, tab == 'board' and 'board' or 'rates')
    end
    updateFooter()
    updateSectionButtons()
    if tab == 'board' then
        renderBoard()
        send({ action = 'board', period = currentPeriod })
    elseif window:isVisible() then
        -- the new rates are in front of the player: no NEW RATES callout
        markRatesSeen()
        if modules.game_brevespanel and modules.game_brevespanel.hidePoint then
            modules.game_brevespanel.hidePoint('rates')
        end
    end
end

function selectPeriod(period)
    currentPeriod = period
    renderBoard()
    send({ action = 'board', period = period })
end

-- the page Hoje's "Hunt em alta": the window opens on that hunt
function showHot()
    local hot = hotHunt()
    for _, monster in ipairs(hot and rates.monsters or {}) do
        if monster.name == hot.name then
            selectedName = monster.lname
            showDetail(monster)
            break
        end
    end
end

function show()
    if not window then
        return
    end
    -- the first time a character opens it: the hunts of its level, unless
    -- the player chose every level before
    if not quickReady and g_game.getLocalPlayer() then
        quickReady = true
        setFiltersShown(g_settings.getBoolean(FILTERS_KEY))
        if not g_settings.getBoolean(MINE_KEY) then
            setLevelRange(myLevelRange())
        end
        openingSort()
        applyFilters()
        listStale = false
        rangeLevel = g_game.getLocalPlayer():getLevel()
    end
    -- levels gained since: the list follows him while it is of his level
    local own = g_game.getLocalPlayer()
    if own and rangeLevel and rangeLevel ~= own:getLevel() then
        rangeLevel = own:getLevel()
        if not g_settings.getBoolean(MINE_KEY) and not addonHunt then
            setLevelRange(myLevelRange())
        end
        listStale = true
    end
    if listStale then
        listStale = false
        applyFilters()
    end
    -- (opened before any page was picked: its own two tabs lay under the strip's)
    if next(sectionButtons) ~= nil and window.ratesTab:isExplicitlyVisible() then
        selectTab(currentTab)
    end
    window:show()
    window:raise()
    window:focus()
    if toolbarButton then
        toolbarButton:setOn(true)
    end
    updateSectionButtons()
    startTick()
end

function hide()
    if not window then
        return
    end
    window:hide()
    -- an addon's hunts are asked for each time: kept, every other way into
    -- the window ("Em alta: Bear") showed that addon's monsters
    if addonHunt or addonWanted then
        pickAddon(0)
    end
    if toolbarButton then
        toolbarButton:setOn(false)
    end
    updateSectionButtons()
end

function toggle()
    if not window then
        return
    end
    if window:isVisible() then
        hide()
        return
    end
    show()
    selectTab(currentTab)
    send({ action = 'open', period = currentPeriod })
    -- the addons the character can still take, for the list of the top bar
    send({ action = 'addonList' })
end

-- the best XP per kill of the hunts the player can take now, for the Hoje
-- page (game_mythos): { name, level, xp per kill, outfit } each
function huntsForMe(count)
    local player = g_game.getLocalPlayer()
    local level = player and player:getLevel() or 8
    local found = {}
    for _, monster in ipairs(rates.monsters or {}) do
        local lvl = monster.lvl
        if lvl and forLevel(monster, level) and lvl >= level * MY_LEVEL[1] and monster.tp > 0 and monster.boss ~= 1 and monster.exp > 0 then
            found[#found + 1] = monster
        end
    end
    table.sort(found, function(a, b)
        if a.perKill ~= b.perKill then
            return a.perKill > b.perKill
        end
        return a.name < b.name
    end)
    local picked = {}
    for index = 1, math.min(count, #found) do
        local monster = found[index]
        picked[index] = { name = monster.name, level = monster.lvl, xp = math.floor(monster.perKill * expGain()), outfit = outfitOf(monster) }
    end
    return picked
end

-- the hunts of the player's level, whatever the list showed before (the
-- Quests window's "Hunts for your level")
function showMine()
    if not window then
        return
    end
    if window:isVisible() then
        selectTab('rates')
        window:raise()
    else
        currentTab = 'rates'
        toggle()
    end
    if not addonHunt then
        setLevelRange(myLevelRange())
        applyFilters()
    end
end

-- open the window on one section, or close it when that section is showing
function openSection(tab)
    if not window then
        return
    end
    if tab == 'board' and not boardOn then
        tab = 'rates'
    end
    if window:isVisible() then
        if currentTab == tab then
            hide()
        else
            selectTab(tab)
            window:raise()
            window:focus()
        end
        return
    end
    currentTab = tab
    toggle()
end

function toggleRates()
    openSection('rates')
end

function toggleBoard()
    openSection('board')
end

-- The server's leaderboard switch: off, the board's entry (and
-- with it the hub's Ranking tab and its news row) and the window's own tab
-- go, and a window on the Ranking shows the Hunts; on, they come back.
function setBoardOn(on)
    on = on and true or false
    if on == boardOn then
        return
    end
    boardOn = on
    boards = {}
    local panel = modules.game_brevespanel
    if on then
        if sectionButtons.rates and not sectionButtons.board and panel and panel.addFeature then
            sectionButtons.board = panel.addFeature('board', toggleBoard)
        end
    elseif sectionButtons.board then
        sectionButtons.board:destroy()
        sectionButtons.board = nil
    end
    if currentTab == 'board' and not on then
        currentTab = 'rates'
    end
    if window and window:isVisible() then
        selectTab(currentTab)
    end
end

-- ---------------------------------------------------------------- lifecycle

local function setupCombo(combo, options)
    combo:clearOptions()
    for _, option in ipairs(options) do
        combo:addOption(tr(option.label), option.key)
    end
    combo:setCurrentIndex(1, true)
    combo.onOptionChange = function()
        applyFilters()
    end
end

local function onGameStart()
    connect(Creature, { onAppear = labelCreature, onDisappear = RateTags.remove })
    connect(LocalPlayer, { onPositionChange = RateTags.onPlayerMove })
    if ratesEvent then
        removeEvent(ratesEvent)
    end
    -- each client at its own moment (g_game.spreadDelay): a login rush
    -- brings hundreds of clients in the same minute
    ratesEvent = scheduleEvent(function()
        ratesEvent = nil
        if g_game.isOnline() then
            send({ action = 'rates' })
        end
    end, g_game.spreadDelay and g_game.spreadDelay(4000, 10000) or 1000)
    if not next(sectionButtons) and modules.game_brevespanel then
        sectionButtons.rates = modules.game_brevespanel.addFeature('rates', toggleRates)
        sectionButtons.board = modules.game_brevespanel.addFeature('board', toggleBoard)
    end
    -- a new login: no Hunt Board ranking until this server says it is on
    -- (its `rates` answer, `leaderboard`): it showed beside the tasks'
    -- Ranking for the seconds before that answer (2026-12-07)
    setBoardOn(false)
    -- Hunts, Bosses and Quests as tabs in the title bar (the bar has one row for the three)
    if modules.game_brevespanel and modules.game_brevespanel.attachHub then
        modules.game_brevespanel.attachHub(window, currentTab == 'board' and 'board' or 'rates', hide)
    end
    if not next(sectionButtons) and not toolbarButton and modules.game_mainpanel then
        toolbarButton = modules.game_mainpanel.addToggleButton('huntBoardButton', tr('Hunt Board (rates & leaderboard)'),
            '/game_huntboard/images/button', toggle, false, 21)
    end
end

local function onGameEnd()
    disconnect(Creature, { onAppear = labelCreature, onDisappear = RateTags.remove })
    disconnect(LocalPlayer, { onPositionChange = RateTags.onPlayerMove })
    RateTags.clear()
    if ratesEvent then
        removeEvent(ratesEvent)
        ratesEvent = nil
    end
    clearSendQueue()
    rateByName = {}
    hide()
    hideToast()
    rates.monsters = {}
    rates.nextAt = 0
    boards = {}
    quickReady = false -- the next character has its own level
    addonList, addonHunt, addonWanted, sortBeforeAddon = {}, nil, nil, nil
    fillAddonBox()
end

function init()
    window = g_ui.displayUI('huntboard')
    window:hide()

    -- the hunts of an addon's items
    local addonBox = window.ratesPanel.quickBar.addonBox
    addonBox.onOptionChange = function(box, _, key)
        if not box.filling then
            pickAddon(key)
        end
    end
    addonBox:setTooltip(tr('Pick an addon: the list shows the monsters that drop the items it still asks for, and takes you to their hunt.'))
    fillAddonBox()

    local section = window.ratesPanel.filterSection
    setupCombo(section.showBox, SHOWS)
    setupCombo(section.rateBox, RATE_FILTERS)
    setupCombo(section.elementBox, ELEMENT_FILTERS)
    setupCombo(section.sortBox, SORTS)
    -- the panel's sort list and the column titles sort the same way
    section.sortBox.onOptionChange = function(_, _, key)
        setSort(key or 'combined', false)
        g_settings.set(SORT_KEY, currentSort)
        applyFilters()
    end
    advancedInit()
    setupFilterPanel()
    setFiltersShown(false)
    updateOnline()

    ProtocolGame.registerExtendedJSONOpcode(HUNT_OPCODE, onHuntOpcode)
    connect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
    if g_game.isOnline() then
        onGameStart()
    end
end

function terminate()
    advancedTerminate()
    disconnect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
    disconnect(Creature, { onAppear = labelCreature, onDisappear = RateTags.remove })
    disconnect(LocalPlayer, { onPositionChange = RateTags.onPlayerMove })
    RateTags.clear()
    ProtocolGame.unregisterExtendedJSONOpcode(HUNT_OPCODE)
    hideToast()
    if tickEvent then
        removeEvent(tickEvent)
        tickEvent = nil
    end
    if filterEvent then
        removeEvent(filterEvent)
        filterEvent = nil
    end
    if ratesEvent then
        removeEvent(ratesEvent)
        ratesEvent = nil
    end
    clearSendQueue()
    if toolbarButton then
        toolbarButton:destroy()
        toolbarButton = nil
    end
    for _, button in pairs(sectionButtons) do
        button:destroy()
    end
    sectionButtons = {}
    if window then
        window:destroy()
        window = nil
    end
end
