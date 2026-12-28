-- Salão dos Bosses: the bosses fought from a lever, each in its lever room
-- (copied from the official map). The window (bosses.otui): filters (name or
-- quest, an item of the loot, the state, the kind of equipment, experience,
-- quest, level, party, favourites), the list sorted as the player picks (a
-- dot for the state), and the boss picked: its numbers, its rarest and
-- strongest loot and the party; the button takes the player to the lever
-- room (from a protection zone or out of combat) whatever those say: the
-- lever is what refuses. The rows are made once and only hidden or moved.
-- When the team pulls a lever the server rolls the boss's tier and every
-- member sees the roulette over the map for a few seconds before the arena
-- ("rareRoll", scripts/rarity/boss_tiers.lua).
-- Talks to data-otservbr-global/scripts/custom/boss_portal.lua through
-- extended opcode BOSS_OPCODE with JSON payloads.

local BOSS_OPCODE = 133

local window
local panelButton
local toolbarButton
local state -- last "state" from the server
local receivedAt = 0 -- os.time() when it came: the waits count down from there
local selectedName
local subtab = 'diff' -- the chosen boss opens on its difficulty (the owner, 2026-11-29); the loot is a tab away
local filters = { ready = false, fav = false }
local sortDesc = false -- the list opens by level, the lowest on top (the owner, 2026-11-29)
local favorites = {}
local lootCache = {} -- boss name -> its loot (server "loot")
local guideCache = {} -- boss name -> how its fight goes (with the loot)
local itemQuery = '' -- the item searched in the loot
local itemFound -- set of boss names whose loot has it (server "search")
local rows = {} -- boss name -> row of the list
local tickEvent
local messageEvent
local searchEvent
local ticks = 0
local roulette -- the roulette over the map
local quietCombo = false -- filling the quest combo must not rebuild the list
local REFRESH_SECONDS = 15 -- the open window asks for the arenas again

local TIER_COLORS = { pale = '#c9d6e3', ashen = '#a7adb5', obsidian = '#a98bff', deathlord = '#ff6b6b', normal = '#3a3342',
    -- the rarity grades (a quest reward's roulette)
    uncommon = '#63c08a', rare = '#4f8fe8', epic = '#af78ea', legendary = '#e2a443', mythic = '#e8e4ff' }
local CATS = {
    { 'weapon', 'Arma' }, { 'armor', 'Armadura' }, { 'helmet', 'Elmo' }, { 'legs', 'Calça' },
    { 'boots', 'Botas' }, { 'shield', 'Escudo' }, { 'jewel', 'Joia' },
}
-- the first one is the order the window opens with: what the player can do
-- now on top (the owner, 2026-12-03), each state by level, the lowest first
local SORTS = {
    { 'ready', 'Prontos primeiro' }, { 'level', 'Level' }, { 'xp', 'Experiência' }, { 'hp', 'Vida' },
    { 'name', 'Nome' }, { 'fav', 'Favoritos primeiro' },
}

-- ---------------------------------------------------------------- helpers

-- the fonts draw one glyph per byte (Latin-1); this file and the server's JSON are UTF-8
local function latin1(text)
    return (tostring(text):gsub('[\194\195][\128-\191]', function(pair)
        local a, b = pair:byte(1, 2)
        return string.char((a - 194) * 64 + b)
    end))
end

local function tr(text, ...)
    if select('#', ...) > 0 then
        text = string.format(text, ...)
    end
    return latin1(text)
end

local function convertStrings(value)
    if type(value) == 'string' then
        return latin1(value)
    elseif type(value) == 'table' then
        for k, v in pairs(value) do
            value[k] = convertStrings(v)
        end
    end
    return value
end

local function formatNumber(value)
    local text = tostring(math.floor(tonumber(value) or 0))
    while true do
        local replaced, count = text:gsub('^(-?%d+)(%d%d%d)', '%1.%2')
        text = replaced
        if count == 0 then
            return text
        end
    end
end

-- 3250000 -> "3,25 mi", 75000 -> "75.000"
local function shortNumber(value)
    value = tonumber(value) or 0
    if value >= 1000000 then
        return (string.format('%.2f', value / 1000000):gsub('%.', ',')) .. ' mi'
    end
    return formatNumber(value)
end

-- 12.5 -> "12,5%", 0.05 -> "0,05%"
local function percent(chance)
    chance = tonumber(chance) or 0
    local text
    if chance >= 10 then
        text = string.format('%d', math.floor(chance + 0.5))
    elseif chance >= 1 then
        text = string.format('%.1f', chance)
    else
        text = string.format('%.2f', chance)
    end
    if text:find('.', 1, true) then
        text = text:gsub('0+$', ''):gsub('%.$', '')
    end
    return (text:gsub('%.', ',')) .. '%'
end

-- how rare a drop is, by its colour (the item grades' colours)
local function rareColor(chance)
    chance = tonumber(chance) or 100
    if chance < 0.1 then
        return '#e8e4ff'
    elseif chance < 0.5 then
        return '#e2a443'
    elseif chance < 2 then
        return '#af78ea'
    elseif chance < 10 then
        return '#4f8fe8'
    end
    return '#909090'
end

local function titleCase(text)
    return ((text or ''):gsub("(%a)([%w']*)", function(first, rest)
        local word = first .. rest
        if word == 'of' or word == 'the' then
            return word
        end
        return first:upper() .. rest
    end))
end

local function send(data)
    local protocol = g_game.getProtocolGame()
    if protocol then
        protocol:sendExtendedJSONOpcode(BOSS_OPCODE, data)
    end
end

-- server outfit array: { type, head, body, legs, feet, addons, typeEx }
local function outfitOf(raw)
    raw = raw or {}
    return {
        type = raw[1] or 0,
        head = raw[2] or 0,
        body = raw[3] or 0,
        legs = raw[4] or 0,
        feet = raw[5] or 0,
        addons = raw[6] or 0,
        auxType = raw[7] or 0,
        mount = 0,
    }
end

local function waitLeft(boss)
    return math.max(0, (boss.cooldown or 0) - (os.time() - receivedAt))
end

local function formatWait(seconds)
    local hours = math.floor(seconds / 3600)
    local minutes = math.ceil(seconds % 3600 / 60)
    if minutes == 60 then
        hours, minutes = hours + 1, 0
    end
    if hours > 0 then
        return string.format('%dh%02d', hours, minutes)
    end
    return string.format('%d min', math.max(1, minutes))
end

local function longWait(seconds)
    local days = math.floor(seconds / 86400)
    if days > 0 then
        return string.format('%d d %d h', days, math.floor(seconds % 86400 / 3600))
    end
    return formatWait(seconds)
end

-- The difficulty of the pulls this player makes (the server's
-- scripts/custom/boss_difficulty.lua), picked on the bar over the list: 1
-- Boss Roleta (the server's key "normal"), 2 Heroico, 3 Mythos ("mythic").
-- It is one choice for every boss, so the whole window follows it: the level
-- each boss asks, the week's wait, who is ready.
local function diffIndex()
    local info = state and state.difficulty
    if info and info.levels then
        for index, entry in ipairs(info.levels) do
            if entry.key == info.current then
                return index, entry
            end
        end
        return 1, info.levels[1]
    end
    return 1, nil
end

-- the level the lever asks of every member in the picked difficulty
local function gateOf(boss)
    local index = diffIndex()
    if index > 1 and boss.dgate and boss.dgate[index - 1] then
        return boss.dgate[index - 1]
    end
    return boss.level or 0
end

-- what is left of the week's wait of a Heroico or Mythos boss already faced
local function lockLeft(boss)
    local index = diffIndex()
    local wait = index > 1 and boss.dwait and boss.dwait[index - 1] or 0
    return math.max(0, wait - (os.time() - receivedAt))
end

local function canFight(boss)
    local gate = gateOf(boss)
    return gate == 0 or (state and state.level or 0) >= gate
end

-- players in the arena now
local function busy(boss)
    return tonumber(boss.busy) or 0
end

-- seconds until the arena's time runs out, or nil
local function busyLeft(boss)
    if not boss.busyLeft then
        return nil
    end
    return math.max(0, boss.busyLeft - (os.time() - receivedAt))
end

-- The same colours in every Mythos window for "can I do this?": green at or
-- above the recommended level, orange between the lever's level and it, red
-- below the lever's level.
local READY, RISKY, LOCKED = '#60f860', '#f7a55f', '#f75f5f'

local function recommended(boss)
    -- Heroico and Mythos ask the level they are made for
    if diffIndex() > 1 then
        -- (never under the Normal one's: it is the same boss, stronger)
        return math.max(gateOf(boss), tonumber(boss.suggested) or 0)
    end
    return math.max(tonumber(boss.suggested) or 0, boss.level or 0)
end

local function readiness(boss)
    local level = state and state.level or 0
    if level < gateOf(boss) then
        return LOCKED
    end
    return level >= recommended(boss) and READY or RISKY
end

-- The boss's state for the player, one of four, each with its colour (the
-- owner, 2026-12-03: "questão de indicativo", which boss can I do now):
--   ready  Pronto            green   the lever takes him now
--   busy   Em luta           orange  a team is in the arena
--   wait   em 3h20           grey    his own wait (or the week's, Heroico/Mythos)
--   level  Bloqueado         red     below the lever's level
-- Returns key, the list's word, colour, and the chosen boss's longer line.
local function statusOf(boss)
    if not canFight(boss) then
        return 'level', tr('Bloqueado'), '#f75f5f', tr('Abre no level %d', gateOf(boss))
    end
    local left = math.max(waitLeft(boss), lockLeft(boss))
    if left > 0 then
        return 'wait', tr('em %s', longWait(left)), '#909090', tr('Libera para você em %s', longWait(left))
    end
    if busy(boss) > 0 then
        local free = busyLeft(boss)
        return 'busy', tr('Em luta'), '#f7a55f', free and tr('Em luta: a sala libera em até %s', formatWait(free)) or tr('Em luta: um time está na sala')
    end
    return 'ready', tr('Pronto'), '#60f860', tr('Pronto')
end

local function isReady(boss)
    return canFight(boss) and waitLeft(boss) == 0 and lockLeft(boss) == 0 and busy(boss) == 0
end

local function paintPill(pill, boss)
    local _, _, color, text = statusOf(boss)
    pill:setText(text)
    pill:setColor(color)
end

-- the colour of a row's second line: the level in the readiness colour
-- while the boss is ready, else dimmed (one red a row: Bloqueado says it)
local function infoColor(boss, key)
    if key ~= 'ready' then
        return '#909090'
    end
    return recommended(boss) > 0 and readiness(boss) or '#909090'
end

-- the list's state, in a word and in its colour; a boss that is not ready
-- now is dimmed, so the ready ones stand out
local function paintDot(dot, boss)
    local key, text, color = statusOf(boss)
    if dot.stateKey ~= key or dot.stateText ~= text then
        local changed = dot.stateKey ~= key
        dot.stateKey, dot.stateText = key, text
        -- (ready: a tick, the word is what the others wait for)
        dot:setText(key == 'ready' and '' or text)
        dot:setColor(color)
        dot:getParent().ready:setVisible(key == 'ready')
        local row = dot:getParent()
        if row and changed then
            row.name:setColor(key == 'ready' and '#dfdfdf' or '#909090')
            row.frame:setOpacity(key == 'ready' and 1 or 0.5)
            row.info:setColor(infoColor(boss, key))
        end
    end
end

-- what would stop the lever now, one line each
local function warningsOf(boss)
    local lines = {}
    if busy(boss) > 0 then
        local left = busyLeft(boss)
        lines[#lines + 1] = left and tr('Um time está lutando agora: a alavanca libera quando a sala esvaziar (em até %s).', formatWait(left))
            or tr('Um time está lutando agora: a alavanca libera quando a sala esvaziar.')
    end
    local wait = waitLeft(boss)
    if wait > 0 then
        lines[#lines + 1] = tr('Você já fez esse boss: a alavanca libera para você em %s.', formatWait(wait))
    end
    local lock = lockLeft(boss)
    if lock > 0 then
        lines[#lines + 1] = tr('Você já enfrentou esse boss nesta dificuldade: libera para você em %s.', longWait(lock))
    end
    if not canFight(boss) then
        lines[#lines + 1] = tr('Todo o time precisa ter level %d para entrar.', gateOf(boss))
    end
    return lines
end

-- the party members the lever would refuse: { name, text, colour }
local function teamOf(boss)
    local list = {}
    for _, member in ipairs(boss.team or {}) do
        local memberWait = math.max(0, (tonumber(member[2]) or 0) - (os.time() - receivedAt))
        if memberWait > 0 then
            list[#list + 1] = { member[1], tr('espera %s', formatWait(memberWait)), '#e8c77a' }
        elseif member[3] == 1 then
            list[#list + 1] = { member[1], tr('não tem o level %d', boss.level), '#f75f5f' }
        end
    end
    return list
end

local function findBoss(name)
    for _, boss in ipairs(state and state.bosses or {}) do
        if boss.name == name then
            return boss
        end
    end
end

local function showMessage(text, ok)
    if not window then
        return
    end
    if messageEvent then
        removeEvent(messageEvent)
    end
    window.message:setText(text or '')
    window.message:setColor(ok and '#60f860' or '#f75f5f')
    messageEvent = scheduleEvent(function()
        messageEvent = nil
        if window then
            window.message:setText('')
        end
    end, 8000)
end

local function catsOf(boss)
    local set = {}
    for key in (boss.cats or ''):gmatch('[^,]+') do
        set[key] = true
    end
    return set
end

local function loadFavorites()
    favorites = {}
    local saved = g_settings.getNode('bossFavorites')
    if type(saved) == 'table' then
        for name, on in pairs(saved) do
            if on then
                favorites[name] = true
            end
        end
    end
end

local function saveFavorites()
    g_settings.setNode('bossFavorites', favorites)
end

local function tierName(tiers, key)
    for _, tier in ipairs(tiers or {}) do
        if tier.key == key then
            return tier.name
        end
    end
    return tr('Normal')
end

local function multiplier(value)
    return tr('×') .. (tostring(tonumber(value) or 1):gsub('%.', ','))
end

-- ---------------------------------------------------------------- Hall

local function bossLoot(boss)
    return lootCache[boss.name]
end

-- One search for everything (the owner, 2026-11-27): the text is looked for
-- in the boss's name and quest here, and in the loot by the server (from 3
-- letters: `itemFound`). A boss passes with either.
local function passes(boss)
    local query = window.quickSearch:getText():lower():gsub('^%s+', ''):gsub('%s+$', '')
    if query ~= '' then
        local named = (boss.name .. ' ' .. (boss.quest or '')):lower():find(query, 1, true)
        local drops = itemQuery == query and itemFound and itemFound[boss.name]
        if not named and not drops then
            return false
        end
    end
    if filters.ready and not isReady(boss) then
        return false
    end
    if filters.fav and not favorites[boss.name] then
        return false
    end
    return true
end

local function sortKey()
    local option = window.pages.hall.middle.sort:getCurrentOption()
    return option and option.data or 'ready'
end

local SORT_VALUE = {
    xp = function(b) return b.experience or 0 end,
    hp = function(b) return b.health or 0 end,
    -- ready, then in a fight, then waiting (the soonest free first), then
    -- below the lever's level (the nearest first); ready and in a fight by
    -- the level the row shows
    ready = function(b)
        local key = statusOf(b)
        if key == 'ready' then
            return recommended(b)
        elseif key == 'busy' then
            return 1e9 + recommended(b)
        elseif key == 'wait' then
            return 2e9 + math.max(waitLeft(b), lockLeft(b))
        end
        return 3e9 + gateOf(b)
    end,
    rare = function(b) return -(tonumber(b.rare) or 100) end,
    -- the level the row shows (the recommended one), not the lever's gate
    level = function(b) return recommended(b) end,
    fav = function(b) return favorites[b.name] and 1 or 0 end,
}

local function sortedBosses()
    local list = {}
    for _, boss in ipairs(state and state.bosses or {}) do
        if passes(boss) then
            list[#list + 1] = boss
        end
    end
    local value = SORT_VALUE[sortKey()]
    table.sort(list, function(a, b)
        if value then
            local va, vb = value(a), value(b)
            if va ~= vb then
                if sortDesc then
                    return va > vb
                end
                return va < vb
            end
        end
        if not value and not sortDesc then
            return a.name:lower() > b.name:lower()
        end
        return a.name:lower() < b.name:lower()
    end)
    return list
end

local renderDetail

local function fillFilters()
    window.favChip:setOn(filters.fav and true or false)
end

local function fillRow(row, boss)
    -- what never changes is set once, when the row is made
    if not row.filled then
        row.filled = true
        row.frame.creature:setOutfit(outfitOf(boss.outfit))
        row.name:setText(boss.name)
        row.star.onClick = function()
            favorites[boss.name] = not favorites[boss.name] or nil
            saveFavorites()
            row.star:setImageSource(favorites[boss.name] and '/game_bosses/images/star_on' or '/game_bosses/images/star')
            if filters.fav or sortKey() == 'fav' then
                addEvent(refreshList)
            end
        end
        -- two quick clicks on the star are two toggles, not the row's
        -- double click (that one takes the player to the boss)
        row.star.onDoubleClick = function()
            return true
        end
    end
    paintDot(row.status, boss)
    -- only the level in the row (2026-11-19): the experience and the health
    -- are on the right, with the rest of the chosen boss. It is the level of
    -- the difficulty picked on the bar, so it changes with it
    -- (below the lever's level the line says the one that opens it, the one
    -- number that matters then; the word at the right says Bloqueado)
    local locked = not canFight(boss)
    local levelText = locked and tostring(gateOf(boss)) or recommended(boss) > 0 and tostring(recommended(boss)) or '-'
    if row.levelText ~= levelText then
        row.levelText = levelText
        Facts.put(row.info, locked and 'lock' or 'level', levelText)
    end
    row.info:setColor(infoColor(boss, (statusOf(boss))))
    if modules.game_teamfinder and row.teamOf ~= boss.name then
        row.teamOf = boss.name
        modules.game_teamfinder.count(row.team, 'boss', boss.name)
    end
    local fav = favorites[boss.name] and true or false
    if row.fav ~= fav then
        row.fav = fav
        row.star:setImageSource(fav and '/game_bosses/images/star_on' or '/game_bosses/images/star')
    end
end

local rebuilding = false

function refreshList()
    if not window or not state or quietCombo then
        return
    end
    local middle = window.pages.hall.middle
    local list = middle.list
    -- the rows are made once per boss and kept: a filter or a new order only
    -- hides them or moves them, which costs far less than making them again
    rebuilding = true
    local bosses = sortedBosses()
    local shown = {}
    local keep
    for index, boss in ipairs(bosses) do
        local row = rows[boss.name]
        if not row or row:isDestroyed() then
            row = g_ui.createWidget('BossRow', list)
            local name = boss.name
            row.onFocusChange = function(widget, focused)
                if focused and not rebuilding then
                    selectedName = name
                    renderDetail()
                end
            end
            row.onDoubleClick = function()
                selectedName = name
                goSelected()
                return true
            end
            rows[name] = row
        end
        fillRow(row, boss)
        shown[boss.name] = true
        row:setVisible(true)
        if list:getChildIndex(row) ~= index then
            list:moveChildToIndex(row, index)
        end
        if boss.name == selectedName then
            keep = row
        end
    end
    for name, row in pairs(rows) do
        if not shown[name] and not row:isDestroyed() then
            row:setVisible(false)
        end
    end
    -- the quick choice over the list: the bosses the player can do now, or all
    middle.readyChip:setChecked(filters.ready and true or false)
    middle.allChip:setChecked(not filters.ready)
    middle.empty:setText(filters.ready and tr('Nenhum boss pronto agora: veja Todos.') or tr('Nenhum boss encontrado.'))
    middle.empty:setVisible(#bosses == 0)
    local focus = keep or (bosses[1] and rows[bosses[1].name])
    if focus then
        if list:getFocusedChild() ~= focus then
            list:focusChild(focus, KeyboardFocusReason)
            list:ensureChildVisible(focus)
        end
        if not keep then
            selectedName = bosses[1].name
        end
    end
    rebuilding = false
    fillFilters()
    renderDetail()
end

-- the quick choice over the list (bosses.otui: readyChip, allChip)
function setReady(ready)
    filters.ready = ready and true or false
    refreshList()
end

function toggleFavorites()
    filters.fav = not filters.fav
    refreshList()
end

-- the search box: the name and the quest at once, the loot when the server answers
function onSearch(text)
    refreshList()
    searchItem(text)
end

function flipSort()
    sortDesc = not sortDesc
    window.pages.hall.middle.dir:setText(sortDesc and 'v' or '^')
    refreshList()
end

-- an item of the loot: the server says which bosses drop it
function searchItem(text)
    text = (text or ''):lower():gsub('^%s+', ''):gsub('%s+$', '')
    if searchEvent then
        removeEvent(searchEvent)
        searchEvent = nil
    end
    if #text < 3 then
        itemQuery, itemFound = '', nil
        refreshList()
        return
    end
    searchEvent = scheduleEvent(function()
        searchEvent = nil
        itemQuery = text
        send({ action = 'search', item = text })
    end, 350)
end

local function setSubtab(name)
    subtab = name
    renderDetail()
end

-- What the difficulty picked on the bar asks and pays at this boss, row by
-- row (the first tab of the chosen boss).
local function renderDifficulty(panel, boss)
    local info = state and state.difficulty
    panel.rows:destroyChildren()
    if not info or not info.levels then
        panel.note:setText(tr('Dificuldades indisponíveis neste servidor.'))
        return
    end
    panel.note:setText('')
    local index, level = diffIndex()
    -- one number a tile; its colour only says a state (green, orange, red)
    local function tile(name, text, color, tip)
        local widget = g_ui.createWidget('BossStatTile', panel.rows)
        widget.key:setText(tr(name))
        widget.value:setText(text)
        if color then
            widget.value:setColor(color)
        end
        if tip then
            widget:setTooltip(tip)
        end
    end
    local mine = state.level or 0
    local gate, left, price = boss.level or 0, waitLeft(boss), 0
    if index > 1 then
        gate = boss.dgate and boss.dgate[index - 1] or 0
        left = math.max(0, (boss.dwait and boss.dwait[index - 1] or 0) - (os.time() - receivedAt))
        price = math.floor((boss.power or 0) * (level.goldPerLevel or 0))
    end
    tile('Level mínimo', gate > 0 and tostring(gate) or tr('livre'), mine < gate and '#f75f5f' or nil)
    tile('Entrada', price > 0 and tr('%s gold', shortNumber(price)) or tr('grátis'), nil,
        price > 0 and tr('%s gold por jogador', formatNumber(price)) or nil)
    if left > 0 then
        tile('Espera', index > 1 and longWait(left) or formatWait(left), '#f7a55f', tr('O tempo que falta para você enfrentar de novo'))
    else
        tile('Espera', index > 1 and tr('%d dias', level.lockDays or 7) or formatWait(boss.wait or 0), nil, tr('O tempo entre uma luta e a outra'))
    end
    if index == 1 then
        -- (2026-12-06, D3: "Roleta" is only the item roulette)
        tile('Boss raro', tr('pode vir'), nil, tr('A alavanca sorteia: Pale, Ashen, Obsidian ou Lord of Death, com loot melhor.'))
        return
    end
    -- about what a mark of the difficulty's tier spells takes at this boss,
    -- the weakest and the strongest spell (by the boss's level)
    local hit = boss.dhit and boss.dhit[index - 1]
    local known = type(hit) == 'table' and (hit[2] or 0) > 0
    tile('Dano a mais', tr('+%d%%', math.floor(((level.damage or 1) - 1) * 100 + 0.5)), nil, tr('Contra o mesmo boss no Normal.')
        .. (known and tr('\nCada magia especial dele tira de %s a %s de vida.', shortNumber(hit[1]), shortNumber(hit[2])) or ''))
    local items = level.items or 0
    tile('Item raro', items > 100 and tr('1 ou 2') or items == 100 and tr('1 garantido') or tr('%d%% de chance', items), '#e2a443',
        items > 100 and tr('1 item raro na bag do boss, e %d%% de chance de outro', items - 100) or items == 100 and tr('1 item raro na bag do boss') or tr('%d%% de 1 item raro na bag do boss', items))
    if (level.points or 0) > 0 then
        tile('Hunt Points', '+' .. level.points, nil, info.pointsPerDay and tr('Nas %d primeiras vitórias do dia, somando todos os bosses.', info.pointsPerDay) or nil)
    end
end

-- The bar over the list: the three difficulties, always in sight (the owner,
-- 2026-11-29: "não tá tão claro a questão da dificuldade, uma forma simples de
-- mostrar que tem o normal, o heroico e o mítico; talvez seja a primeira
-- coisa que apareça"). The note says in one line what the picked one is.
-- The names: the game's one ladder, Normal / Difícil / Insano (the owner,
-- 2026-12-06, D2 of Phase 1), by the server's key; a key this client does not
-- know shows the server's own name. (The server said "Roleta", "Heroico" and
-- "Mythos", shown as "Boss Roleta"...)
local DIFF_WORDS = { normal = 'Normal', heroic = 'Difícil', mythic = 'Insano' }
local DIFF_COLORS = { normal = '#60f860', heroic = '#f7a55f', mythic = '#f75f5f' } -- (TaskTier's)
local updateStatuses

local function diffNote(entry)
    if not entry.health then
        return tr('O boss como ele é. A alavanca sorteia se ele vem raro: Pale, Ashen, Obsidian ou Lord of Death.')
    end
    local items = entry.items or 0
    local reward = items > 100 and tr('1 item raro na bag do boss e %d%% de outro', items - 100) or items == 100 and tr('1 item raro na bag do boss')
        or tr('%d%% de um item raro na bag do boss', items)
    return tr('Vida %s e dano %s, sem boss raro. %s. Cada boss 1 vez a cada %d dias, com entrada em gold.', multiplier(entry.health),
        multiplier(entry.damage or 1), reward, entry.lockDays or 7)
end

local function renderDiffBar()
    local bar = window and window.diffBar
    if not bar then
        return
    end
    local info = state and state.difficulty
    local levels = info and info.levels or {}
    local picks = bar.picks
    if picks:getChildCount() ~= #levels then
        picks:destroyChildren()
        for _, entry in ipairs(levels) do
            local pick = g_ui.createWidget('BossDiffPick', picks)
            pick:setText(DIFF_WORDS[entry.key] and tr(DIFF_WORDS[entry.key]) or tr('Boss %s', latin1(entry.name)))
            pick.onClick = function()
                local now = state and state.difficulty
                if not now or entry.key == now.current then
                    return
                end
                now.current = entry.key
                send({ action = 'difficulty', key = entry.key })
                -- (after the click: the rows of the list are painted again)
                addEvent(function()
                    renderDiffBar()
                    refreshList()
                    updateStatuses()
                    renderDetail()
                end)
            end
        end
    end
    for index, entry in ipairs(levels) do
        local pick = picks:getChildByIndex(index)
        local on = entry.key == info.current
        pick:setOn(on)
        pick:setColor(on and (DIFF_COLORS[entry.key] or '#ffffff') or '#c0c0c0')
        pick:setTooltip(diffNote(entry))
    end
end

-- what the item is, under the mouse (the Wiki's item data), and its page with
-- a click
local function aboutItem(widget, item)
    local wiki = modules.game_wiki
    if wiki and wiki.WikiItems and wiki.WikiItems.hover then
        wiki.WikiItems.hover(widget, item.id, titleCase(item.name), tr('Chance: %s. Clique para abrir o item na Wiki.', percent(item.chance)))
        widget.onClick = function()
            wiki.show('i:' .. item.id)
        end
    else
        widget:setTooltip(titleCase(item.name))
    end
end

renderDetail = function()
    if not window then
        return
    end
    local d = window.pages.hall.detail
    local boss = findBoss(selectedName)
    for _, child in ipairs(d:getChildren()) do
        child:setVisible(boss ~= nil)
    end
    if not boss then
        d:setText('')
        return
    end
    local key = statusOf(boss)
    d.pedestal.creature:setOutfit(outfitOf(boss.outfit))
    paintPill(d.status, boss)
    d:setText(boss.name)
    local levelText = recommended(boss) > 0 and tr('level %d', recommended(boss)) or tr('level livre')
    d.quest:setText(boss.quest or '')
    -- the picked difficulty's own wait, as in the tab under it
    local difIndex, difLevel = diffIndex()
    local waitText = difIndex > 1 and tr('%d dias', difLevel and difLevel.lockDays or 7) or formatWait(boss.wait or 0)
    local levelTip = (gateOf(boss) > 0 and tr('Level recomendado: %d. A alavanca abre no level %d.', recommended(boss), gateOf(boss)) or '')
        .. (difIndex > 1 and tr('\nNesta dificuldade o boss é bem mais forte: vá com mais level ou com um time.') or '')
    Facts.fill(d.facts, { { 'level', recommended(boss) > 0 and tr(difIndex > 1 and 'recomendado %d ou mais' or 'recomendado %d', recommended(boss)) or '-', color = recommended(boss) > 0 and readiness(boss) or nil, tip = levelTip ~= '' and levelTip or levelText },
        { 'time', waitText, tip = tr('Espera de %s depois de enfrentar', waitText) } }, { gap = 16 })
    d.stats:destroyChildren()
    -- (the health is the picked difficulty's; the experience is the same in
    -- the three)
    local _, picked = diffIndex()
    local more = state.difficulty and state.difficulty.teamHealth or 0
    local health = (boss.health or 0) * (picked and picked.health or 1)
    for _, stat in ipairs({ { 'XP para você', shortNumber(modules.game_huntboard and modules.game_huntboard.killXp and modules.game_huntboard.killXp(boss.name, boss.experience) or boss.experience), difIndex > 1 and tr('A XP é a mesma do Normal. O que muda é o loot, o item raro e os Hunt Points.') },
        { 'Vida', shortNumber(health), difIndex > 1 and tr('%s a do Normal. O tempo para vencer também é maior: %s.', multiplier(picked.health or 1), multiplier(picked.time or 1)) },
        { 'Jogadores', boss.players > 1 and boss.players .. '+' or '1-5', more > 0 and tr('Cada jogador a mais dá +%d%% de vida ao boss.', math.floor(more * 100 + 0.5))
            .. (difIndex > 1 and tr('\nTodos do time escolhem a mesma dificuldade.') or '') } }) do
        local tile = g_ui.createWidget('BossStatTile', d.stats)
        tile.key:setText(tr(stat[1]))
        tile.value:setText(stat[2])
        if stat[3] then
            tile:setTooltip(stat[3])
        end
    end
    d.subtabs:destroyChildren()
    -- (a server from before the fights' texts sends no `guides`: no tab then,
    -- or every fight would read as a plain one)
    local hasDiff = state.difficulty and state.difficulty.levels and true or false
    if (not state.guides and subtab == 'guide') or (not hasDiff and subtab == 'diff') then
        subtab = hasDiff and 'diff' or 'loot'
    end
    local tabs = {}
    if hasDiff then
        tabs[#tabs + 1] = { 'diff', 'Dificuldade' }
    end
    if state.guides then
        tabs[#tabs + 1] = { 'guide', 'A luta' }
    end
    tabs[#tabs + 1] = { 'loot', 'Loot' }
    tabs[#tabs + 1] = { 'party', 'Sua party' }
    for _, entry in ipairs(tabs) do
        local tab = g_ui.createWidget('BossTab', d.subtabs)
        tab:setText(tr(entry[2]))
        tab:setOn(subtab == entry[1])
        -- a fight with something to know: its tab in the gold of a notice
        if entry[1] == 'guide' and boss.guide and subtab ~= 'guide' then
            tab:setColor('#e8c77a')
        end
        tab.onClick = function() addEvent(function() setSubtab(entry[1]) end) end
    end
    d.loot:setVisible(subtab == 'loot')
    d.guide:setVisible(subtab == 'guide')
    d.party:setVisible(subtab == 'party')
    d.diff:setVisible(subtab == 'diff')
    renderDifficulty(d.diff, boss)
    -- how the fight goes: the text comes with the boss's loot
    local guide = guideCache[boss.name]
    if not boss.guide then
        d.guide.title:setText(tr('Luta direta'))
        d.guide.body.text:setText(tr('O boss ataca sozinho: não há nada de especial para fazer nesta luta.'))
    elseif guide then
        d.guide.title:setText(tr('O que esta luta tem de diferente'))
        d.guide.body.text:setText(latin1(guide))
    else
        d.guide.title:setText(tr('O que esta luta tem de diferente'))
        d.guide.body.text:setText(lootCache[boss.name] and tr('O servidor não mandou a explicação desta luta.') or tr('Carregando...'))
    end

    -- the loot: asked once per boss
    local loot = bossLoot(boss)
    local l = d.loot
    l.strong:destroyChildren()
    l.sure:destroyChildren()
    l.sureTitle:setVisible(false)
    d.diff.best:destroyChildren()
    l.strongTitle:setText(tr('Mais raros e mais fortes'))
    l.lootWait:setText(tr('Carregando o loot...'))
    l.lootWait:setVisible(loot == nil)
    if loot and #loot == 0 then
        l.lootWait:setText(tr('Sem loot próprio: ele dá XP. No Difícil e no Insano, também 1 item raro e Hunt Points.'))
        l.lootWait:setVisible(true)
    end
    l.strongTitle:setVisible(loot ~= nil and #loot > 0 and subtab == 'loot')
    if not loot then
        if not lootCache[boss.name .. '#asked'] then
            lootCache[boss.name .. '#asked'] = true
            send({ action = 'loot', name = boss.name })
        end
    else
        local pool = {}
        -- a loot that always comes, but for a few pieces of equipment (The
        -- Dreadorian): how many of each, the gold too, in place of a row of
        -- "100%", with the pieces and their chance over them
        local whole, pieces, always = 0, 0, true
        for _, item in ipairs(loot) do
            if (item.chance or 0) >= 100 then
                whole = whole + 1
            else
                pieces = pieces + 1
                always = always and item.kind ~= nil
            end
        end
        always = always and whole > pieces
        local function sure(item)
            return always and (item.chance or 0) >= 100
        end
        if always and pieces == 0 then
            l.strongTitle:setText(tr('Sempre cai'))
        elseif always then
            l.sureTitle:setText(tr('Sempre cai'))
            l.sureTitle:setMarginTop(math.ceil(pieces / 2) * 38 + 9)
        end
        l.sureTitle:setVisible(always and pieces > 0)
        local function amount(item)
            if not sure(item) then
                return percent(item.chance)
            end
            local least, most = item.min or 1, item.max or 1
            return most > least and tr('%d a %d', least, most) or tostring(most)
        end
        for _, item in ipairs(loot) do
            if always or not item.name:lower():find('coin', 1, true) then
                pool[#pool + 1] = item
            end
        end
        -- equipment first, then single pieces, then the rest; rarest first in each
        local function group(item)
            if sure(item) then return 3 end
            if item.kind then return 0 end
            if (item.max or 1) <= 1 then return 1 end
            return 2
        end
        table.sort(pool, function(a, b)
            local ga, gb = group(a), group(b)
            if ga ~= gb then return ga < gb end
            if sure(a) then return (a.max or 1) > (b.max or 1) or (a.max or 1) == (b.max or 1) and a.id < b.id end
            return (a.chance or 0) < (b.chance or 0)
        end)
        for i = 1, math.min(10, #pool) do
            local item = pool[i]
            local card = g_ui.createWidget('BossStrongItem', pieces > 0 and sure(item) and l.sure or l.strong)
            card.frame.item:setItemId(item.id)
            local color = rareColor(item.chance)
            card.frame:setBorderColor(color .. '99')
            local label = titleCase(item.name)
            if #label > 18 then
                label = label:sub(1, 16):gsub('%s+$', '') .. '...'
            end
            card.name:setText(label)
            card.chance:setText(amount(item))
            card.chance:setColor(color)
            aboutItem(card, item)
            -- the first ones, under the difficulty's numbers too
            if i <= 7 then
                local cell = g_ui.createWidget('BossBestItem', d.diff.best)
                cell.frame.item:setItemId(item.id)
                cell.chance:setText(amount(item))
                cell.chance:setColor(color)
                aboutItem(cell, item)
            end
        end
    end

    -- the party: who the lever would refuse, and why
    local p = d.party
    p.rows:destroyChildren()
    local mine = g_ui.createWidget('BossPartyRow', p.rows)
    local _, text, color = statusOf(boss)
    mine.name:setText(tr('Você'))
    mine.text:setText(text)
    mine.dot:setImageColor(color)
    for _, member in ipairs(teamOf(boss)) do
        local row = g_ui.createWidget('BossPartyRow', p.rows)
        row.name:setText(member[1])
        row.text:setText(member[2])
        row.dot:setImageColor(member[3])
    end
    local warnings = warningsOf(boss)
    local team = teamOf(boss)
    if #team > 0 then
        warnings[#warnings + 1] = tr('Quem está acima não passa pela alavanca agora.')
    end
    if #warnings > 0 then
        p.note:setText(table.concat(warnings, '\n'))
        p.note:setColor('#f7a55f')
    else
        p.note:setText(tr('Ninguém da sua party está impedido.'))
        p.note:setColor('#60f860')
    end

    d.wiki:setText('Wiki')
    -- (the line under the name says when the room is taken: "Ir para a sala
    -- (ocupada agora)" ran under the portal)
    -- (a boss he has no level for: the button says so, it answered "Saia do
    -- combate antes" to who could not go anyway)
    local mine = g_game.getLocalPlayer() and g_game.getLocalPlayer():getLevel() or 0
    local shut = mine > 0 and mine < gateOf(boss)
    d.go:setText(shut and tr('Abre no level %d', gateOf(boss)) or tr('Ir para a sala'))
    d.go:setEnabled(not shut)
    if modules.game_teamfinder then
        modules.game_teamfinder.dress(d.team, 'boss', boss.name, nil, not shut)
    end
end

-- ---------------------------------------------------------------- Rare boss

local function tiersOf()
    return state and state.rare or {}
end

-- the roulette over the map: the server rolled the boss's tier at the pull
-- of the lever; the team sees it for `ms` before the arena
local rouletteQueue = {} -- rolls that came while another one turns

local function say(pt, en)
    local locales = modules.client_locales
    local locale = locales and locales.getCurrentLocale and locales.getCurrentLocale()
    return latin1((locale == nil or locale.name == 'pt') and pt or en)
end

local TIER_SHADERS = { deathlord = 'Rarity - Lord of Death' }
local ROULETTE_SHOWN_MS = { boss = 2600, reward = 2200 } -- the result, before it goes

-- the line under the name while it turns, and a reward's result: the tiers by
-- name in their colours, the one of `key` lit
local function lightTier(key)
    for _, label in ipairs(roulette.plate.tiers:getChildren()) do
        label:setOpacity(label.tierKey == key and 1 or 0.6)
    end
end

local function fillTiers(tiers)
    local panel = roulette.plate.tiers
    local total, labels = 0, {}
    for _, tier in ipairs(tiers) do
        if (tonumber(tier.chance) or 0) > 0 then
            local label = g_ui.createWidget('BossRouletteTier', panel)
            label.tierKey = tier.key
            label:setText(tier.name or '')
            label:setColor(TIER_COLORS[tier.key] or '#c0c0c0')
            total = total + label:getTextSize().width + (#labels > 0 and 10 or 0)
            labels[#labels + 1] = label
        end
    end
    local left = math.max(0, math.floor((panel:getWidth() - total) / 2))
    for _, label in ipairs(labels) do
        label:setMarginLeft(left)
        left = left + label:getTextSize().width + 10
    end
end

-- the plate's name, in the small letters when the large ones do not fit
local function nameRoulette(text, color)
    local plate = roulette.plate
    plate.big:setText(text)
    plate.small:setText(text)
    plate.big:setColor(color)
    plate.small:setColor(color)
    local fits = plate.big:getTextSize().width <= plate:getWidth() - 16
    plate.big:setVisible(fits)
    plate.small:setVisible(not fits)
end

local showRoulette

local function endRoulette()
    if roulette then
        BossWheelMotion.stop(roulette.wheel)
        if roulette.leave then
            removeEvent(roulette.leave)
        end
        g_effects.cancelFade(roulette)
        roulette:destroy()
        roulette = nil
    end
end

showRoulette = function(data)
    if roulette then
        rouletteQueue[#rouletteQueue + 1] = data
        return
    end
    roulette = g_ui.createWidget('BossRoulette', rootWidget)
    -- a quest reward's rarity (scripts/rarity/01_core.lua questRewardRoll) or
    -- a boss's tier at the lever (boss_tiers.lua preRoll)
    local reward = data.action == 'rewardRoll'
    local ms = math.max(2500, tonumber(data.ms) or 4000)
    local tiers = data.tiers or {}
    local name = reward and titleCase(data.name or '') or (data.boss or '')
    local wheel, plate = roulette.wheel, roulette.plate
    wheel.creature:setVisible(not reward)
    wheel.item:setVisible(reward)
    if reward then
        wheel.item:setItemId(tonumber(data.item) or 0)
    else
        wheel.creature:setOutfit(outfitOf(data.outfit))
    end
    nameRoulette(name, '#ffffff')
    fillTiers(tiers)
    BossWheelMotion.paint(wheel, tiers, TIER_COLORS)
    roulette:raise()
    g_effects.fadeIn(roulette, 180)
    local key = data.result or 'normal'
    if key == 'none' then
        key = 'normal'
    end
    BossWheelMotion.spin(wheel, key, ms - 600, lightTier, function()
        -- a quest reward's grade is written on the item now (the server's
        -- pending prize; the owner, 2026-12-06: no spoiler in the backpack)
        if reward and PrizeReel and PrizeReel.ended then
            PrizeReel.ended(data.pid)
        end
        if not roulette then
            return
        end
        MythosSound.event(key == 'normal' and 'plain' or key == 'deathlord' and 'deathlord' or 'win', 0)
        if key == 'normal' then
            plate.tiers:hide()
            plate.note:setText(reward and say('Sem raridade', 'No rarity') or 'Normal')
        else
            local tier = tierName(tiers, key)
            nameRoulette((reward and tier or data.name or tier) .. ' ' .. name, TIER_COLORS[key] or '#ffffff')
            local shader = TIER_SHADERS[key] or 'Rarity - ' .. key:gsub('^%l', string.upper)
            local shown = reward and wheel.item:getItem() or not reward and wheel.creature:getCreature()
            if shown then
                shown:setShader(shader)
            end
            if not reward then
                plate.tiers:hide()
                Facts.fill(plate.facts, {
                    data.health and { 'health', multiplier(data.health) },
                    data.damage and { 'risk', multiplier(data.damage), color = '#f7a55f' },
                    { 'rarity', say('itens raros', 'rare items') },
                }, { center = true, phantom = true, gap = 16 })
            end
        end
        roulette.leave = scheduleEvent(function()
            if not roulette then
                return
            end
            g_effects.fadeOut(roulette, 240)
            roulette.leave = scheduleEvent(function()
                endRoulette()
                local nextRoll = table.remove(rouletteQueue, 1)
                if nextRoll then
                    showRoulette(nextRoll)
                end
            end, 260)
        end, (reward and ROULETTE_SHOWN_MS.reward or ROULETTE_SHOWN_MS.boss) - 260)
    end)
end

-- ---------------------------------------------------------------- pages

function showPage()
    refreshList()
end

-- the waits count down without asking the server again
updateStatuses = function()
    if not state then
        return
    end
    local ready = 0
    for _, boss in ipairs(state.bosses) do
        if isReady(boss) then
            ready = ready + 1
        end
        local row = rows[boss.name]
        if row and not row:isDestroyed() then
            paintDot(row.status, boss)
        end
    end
    if window then
        -- the counts on the quick choices (they were a line at the top right)
        local middle = window.pages.hall.middle
        middle.readyChip:setText(tr('Prontos agora (%d)', ready))
        middle.allChip:setText(tr('Todos (%d)', #state.bosses))
        local boss = findBoss(selectedName)
        if boss then
            paintPill(window.pages.hall.detail.status, boss)
        end
    end
    local panel = modules.game_brevespanel
    if panel and panel.setFeatureState then
        panel.setFeatureState('bosses', ready > 0 and tostring(ready) or nil, '#7fd35a')
    end
end

function goSelected()
    if not findBoss(selectedName) then
        return
    end
    send({ action = 'go', name = selectedName })
end

-- the boss's page in the Wiki: loot, health, damage, weaknesses
function openWiki()
    local wiki = modules.game_wiki
    if not selectedName or not wiki or not wiki.show then
        return
    end
    wiki.show('m:' .. selectedName)
end

-- ---------------------------------------------------------------- server

local handlers = {}

function handlers.state(data)
    state = data
    receivedAt = os.time()
    renderDiffBar()
    if window and window:isVisible() then
        -- the rows are kept: only their state and the order change
        refreshList()
    end
    updateStatuses()
end

-- the boss of the fight the player is in, over the map (bossbar.lua)
function handlers.bar(data)
    BossBar.onData(data)
end

function handlers.message(data)
    showMessage(data.text, data.ok)
    if data.went then
        hide()
    end
end

function handlers.loot(data)
    if type(data.name) == 'string' then
        lootCache[data.name] = data.items or {}
        guideCache[data.name] = type(data.guide) == 'string' and data.guide or nil
        if window and window:isVisible() and data.name == selectedName then
            renderDetail()
        end
    end
end

function handlers.search(data)
    if (data.item or ''):lower() ~= itemQuery then
        return
    end
    itemFound = {}
    for _, name in ipairs(data.bosses or {}) do
        itemFound[name] = true
    end
    refreshList()
end

function handlers.rareRoll(data)
    showRoulette(data)
end

function handlers.rewardRoll(data)
    showRoulette(data)
end

local function onBossOpcode(protocol, opcode, data)
    if type(data) ~= 'table' then
        return
    end
    local handler = handlers[data.action]
    if handler then
        handler(convertStrings(data))
    end
end

-- ---------------------------------------------------------------- window

local function setOn(value)
    if panelButton then
        panelButton:setOn(value)
    end
    if toolbarButton then
        toolbarButton:setOn(value)
    end
end

local function tick()
    updateStatuses()
    -- the arenas fill and empty: the open window asks again now and then
    ticks = ticks + 1
    if ticks % REFRESH_SECONDS == 0 and window and window:isVisible() then
        send({ action = 'open' })
    end
end

function show()
    if not window then
        return
    end
    window:show()
    window:raise()
    window:focus()
    setOn(true)
    if not tickEvent then
        tickEvent = cycleEvent(tick, 1000)
    end
    refreshList()
    send({ action = 'open' })
end

function hide()
    if not window then
        return
    end
    window:hide()
    setOn(false)
    if tickEvent then
        removeEvent(tickEvent)
        tickEvent = nil
    end
end

function toggle()
    if window and window:isVisible() then
        hide()
    else
        show()
    end
end

-- ---------------------------------------------------------------- lifecycle

local function onGameStart()
    if not panelButton and modules.game_brevespanel then
        panelButton = modules.game_brevespanel.addFeature('bosses', toggle)
    end
    if modules.game_brevespanel and modules.game_brevespanel.attachHub then
        modules.game_brevespanel.attachHub(window, 'bosses', hide)
    end
    if not panelButton and not toolbarButton and modules.game_mainpanel then
        toolbarButton = modules.game_mainpanel.addToggleButton('bossesButton', tr('Bosses'),
            '/images/mythos/atlas/bosses16', toggle, false, 23)
    end
    loadFavorites()
    -- ask once, quietly, so the bar row can show how many are ready; each
    -- client at its own moment (g_game.spreadDelay): a login rush
    scheduleEvent(function()
        if g_game.isOnline() and not state then
            send({ action = 'open' })
        end
    end, g_game.spreadDelay and g_game.spreadDelay(4000, 10000) or 4000)
end

local function onGameEnd()
    hide()
    state = nil
    selectedName = nil
    rows, lootCache, guideCache = {}, {}, {}
    itemQuery, itemFound = '', nil
    if searchEvent then
        removeEvent(searchEvent)
        searchEvent = nil
    end
    if window then
        -- (with no state, the change of text redraws nothing)
        window.quickSearch:setText('')
    end
    rouletteQueue = {}
    endRoulette()
    if window then
        window.pages.hall.middle.list:destroyChildren()
    end
end

function init()
    BossBar.init()
    window = g_ui.displayUI('bosses')
    window:hide()
    window:setText(tr('Salão dos Bosses'))
    if window.quickSearch.setPlaceholder then window.quickSearch:setPlaceholder(tr('Boss, quest ou loot')) end
    window.favChip:setText(tr('Favoritos'))
    window.favChip:setTooltip(tr('Só os bosses que você marcou com a estrela'))
    local m = window.pages.hall.middle
    m.sortLabel:setText('')
    for _, entry in ipairs(SORTS) do
        m.sort:addOption(tr(entry[2]), entry[1])
    end
    m.dir:setText(sortDesc and 'v' or '^')
    m.dir:setTooltip(tr('Inverter a ordem'))

    ProtocolGame.registerExtendedJSONOpcode(BOSS_OPCODE, onBossOpcode)
    connect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
    if g_game.isOnline() then
        onGameStart()
    end
end

function terminate()
    BossBar.terminate()
    disconnect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
    ProtocolGame.unregisterExtendedJSONOpcode(BOSS_OPCODE)
    for _, event in ipairs({ tickEvent, messageEvent, searchEvent }) do
        removeEvent(event)
    end
    tickEvent, messageEvent, searchEvent = nil, nil, nil
    if panelButton then
        panelButton:destroy()
        panelButton = nil
    end
    if toolbarButton then
        toolbarButton:destroy()
        toolbarButton = nil
    end
    endRoulette()
    if window then
        window:destroy()
        window = nil
    end
end
