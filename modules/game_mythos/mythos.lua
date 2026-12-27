-- Mythos: the day's contract and the week's vault (Hoje), the Maestria, the
-- season and what the character has done (Conquistas: trophies, seals,
-- boss records). The server's
-- scripts/mythos, extended opcode 147 with JSON:
--   client -> { action = 'state' }
--   server -> { action = 'state', contract, presence, path, trophies, seals,
--               records, maestria, season, welcome, tracker }
--   client -> { action = 'maestria', track } | { action = 'vault', pick }
--             | { action = 'contract_next' } | { action = 'season_claim' }
--   server -> { action = 'message', ok, text }, then the state again
--   server -> { action = 'toast', kind, title, text }
--   server -> { action = 'tracker', contract }
-- Every page is one list of rows (mythos.otui). Texts are Portuguese, in
-- UTF-8 here and from the server: latin1() at the boundary.

local OPCODE = 147

local window, panelButton, setOn
local state, receivedAt
local page = 'today'
local tickEvent, messageEvent
local trackerData
-- what waits for the player (the tracker's `pending`, Phase 2): the server's
-- table and the os.time() it came at; nil with a server that does not send it
local pending, pendingAt

local ART = '/images/mythos/atlas/'
local PAGES = {
    { id = 'today', art = 'today', text = { 'Hoje', 'Today' } },
    { id = 'chests', art = 'gold', text = { 'Baús', 'Chests' } },
    -- (`section`: what of the state the page draws. The server sends none
    -- while the system is off there: then the page has no tab)
    { id = 'season', art = 'season', section = 'season', text = { 'Temporada', 'Season' } },
    { id = 'maestria', art = 'maestria', section = 'maestria', text = { 'Maestria', 'Maestria' } },
    { id = 'feats', art = 'feats', text = { 'Conquistas', 'Achievements' } },
    { id = 'wiki', art = 'wiki', text = { 'Wiki', 'Wiki' } },
}
-- (Caçar, Desafiar and Evoluir were pages here too, with other lists than the
-- menus of the same names: three players who never saw the game got lost
-- between the two, 2026-12-23. The Menu Mythos has every place now)

-- state colours of the kit (AGENTS.md): done, close, missing
local READY, RISKY, LOCKED = '#60f860', '#f7a55f', '#f75f5f'
local TEXT, DIM, BRIGHT = '#c0c0c0', '#909090', '#ffffff'
local DOOR_NAMES = { hunt = 'Caçar', dare = 'Desafiar', grow = 'Evoluir' }
-- a lever boss's difficulty: Normal / Difícil / Insano (the owner,
-- 2026-12-06, D2 of Phase 1; they were Roleta / Heroico / Mythos)
local DIFF_NAMES = { normal = 'Normal', heroic = 'Difícil', mythic = 'Insano' }
local MONTHS = { 'janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro' }

-- the client's own translation (data/locales), before the local tr below
-- takes the name: the currencies' sentences of Phase 1 are written there once
local localeTr = tr

-- the fonts draw one glyph per byte: this file and the server's JSON are UTF-8
local function latin1(text)
    return (tostring(text):gsub('[\194\195][\128-\191]', function(pair)
        local a, b = pair:byte(1, 2)
        return string.char((a - 194) * 64 + b)
    end))
end

local function tr(text, ...)
    text = latin1(text)
    if select('#', ...) > 0 then
        return string.format(text, ...)
    end
    return text
end

-- capitals of a UTF-8 text, accents included: string.upper alone leaves
-- "CAçAR" and "MARçO"
local function upper(text)
    return (tostring(text):upper():gsub('\195([\160-\182\184-\190])', function(low)
        return '\195' .. string.char(low:byte() - 32)
    end))
end

-- The server drops a request that comes within 300 ms of the one before
-- (scripts/mythos/hub.lua): a button pressed right after the page's poll
-- was lost. A poll that close is skipped, a button's request waits its turn.
local GAP_MS = 350
local lastSent = 0

local function send(data)
    local protocol = g_game.getProtocolGame()
    if not protocol then
        return
    end
    local wait = lastSent + GAP_MS - g_clock.millis()
    if wait > 0 then
        if data.action == 'state' then
            return
        end
        lastSent = lastSent + GAP_MS
        scheduleEvent(function()
            local again = g_game.getProtocolGame()
            if again then
                again:sendExtendedJSONOpcode(OPCODE, data)
            end
        end, wait)
        return
    end
    lastSent = g_clock.millis()
    protocol:sendExtendedJSONOpcode(OPCODE, data)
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

-- 3250000 -> "3,25 mi", 480000 -> "480 mil"
local function shortNumber(value)
    value = tonumber(value) or 0
    if value >= 1000000 then
        local text = string.format('%.2f', value / 1000000):gsub('0+$', ''):gsub('%.$', ''):gsub('%.', ',')
        return text .. ' mi'
    elseif value >= 10000 then
        return formatNumber(math.floor(value / 1000)) .. ' mil'
    end
    return formatNumber(value)
end

local function duration(seconds)
    seconds = math.max(0, math.floor(tonumber(seconds) or 0))
    if seconds >= 86400 then
        return string.format('%dd %dh', math.floor(seconds / 86400), math.floor(seconds % 86400 / 3600))
    elseif seconds >= 3600 then
        return string.format('%dh %02dmin', math.floor(seconds / 3600), math.floor(seconds % 3600 / 60))
    elseif seconds >= 60 then
        return string.format('%d min', math.floor(seconds / 60))
    end
    return string.format('%d s', seconds)
end

local function clock(seconds)
    seconds = math.max(0, math.floor(tonumber(seconds) or 0))
    return string.format('%d:%02d', math.floor(seconds / 60), seconds % 60)
end

-- the seconds a countdown of the state has left now
local function left(seconds)
    return (tonumber(seconds) or 0) - (receivedAt and (os.time() - receivedAt) or 0)
end

-- ------------------------------------------------------------------ rows

local rowCount = 0

local function list()
    return window.list
end

local function head(name, value)
    local row = g_ui.createWidget('MythosHeadRow', list())
    row.name:setText(tr(name))
    row.value:setText(value and tr(value) or '')
    rowCount = 0
    return row
end

local function line(name, value, color)
    rowCount = rowCount + 1
    local row = g_ui.createWidget(rowCount % 2 == 0 and 'MythosLineRowEven' or 'MythosLineRow', list())
    row.name:setText(tr(name))
    row.value:setText(value and tr(value) or '')
    if color then
        row.value:setColor(color)
    end
    return row
end

local function bar(name, value, have, need, color)
    local row = g_ui.createWidget('MythosBarRow', list())
    row.name:setText(tr(name))
    row.value:setText(value and tr(value) or '')
    need = math.max(1, tonumber(need) or 1)
    local percent = math.max(0, math.min(100, (tonumber(have) or 0) * 100 / need))
    row.bar:setPercent(percent)
    row.bar:setBackgroundColor(color or (percent >= 100 and READY or '#c0c0c0'))
    if color then
        row.value:setColor(color)
    elseif percent >= 100 then
        row.value:setColor(READY)
    end
    rowCount = 0
    return row
end

local function action(name, buttonText, onClick, enabled, tooltip)
    local row = g_ui.createWidget('MythosActionRow', list())
    row.name:setText(tr(name))
    row.button:setText(tr(buttonText))
    row.button:setEnabled(enabled ~= false)
    if tooltip then
        row.button:setTooltip(tr(tooltip))
    end
    row.button.onClick = onClick
    rowCount = 0
    return row
end

local function note(text, lines)
    local row = g_ui.createWidget('MythosNoteRow', list())
    row.name:setText(tr(text))
    row:setHeight(6 + 14 * (lines or 2))
    rowCount = 0
    return row
end

-- ------------------------------------------------------------------ pages

-- ------------------------------------------------------------------ Hoje

-- a goal's picture and where a click on its card goes (an entry of the menu)
-- a goal's picture is an item at its own size (the bar's 16 px icons doubled
-- looked pixelated): a task's parchment, a skull for the kills, the exalted
-- core of the rares, a demon trophy for a boss, the Hunt Points' gold token
local GOAL_ITEM = { task = 19132, hardtask = 19132, kills = 3114, rare = 37110, boss = 7393, hardboss = 7393, grow = 22721 }
local GOAL_ROW = { task = 'trail', hardtask = 'trail', kills = 'rates', rare = 'rates', boss = 'bosses', hardboss = 'bosses', grow = 'bonus' }
local CHEST_ITEM = 2469 -- a chest of no tier yet (drawn as the simple one)

-- a meter of a card of fixed size: `width` is the meter's own
local function setMeter(meter, width, have, need, text, color)
    need = math.max(1, tonumber(need) or 1)
    local share = math.max(0, math.min(1, (tonumber(have) or 0) / need))
    meter.fill:setWidth(math.floor((width - 2) * share))
    meter.fill:setBackgroundColor(color or (share >= 1 and '#4f9e36' or '#6e7f96'))
    meter.value:setText(text or '')
end

-- where the page being drawn puts its rows: Hoje's panel, else the list
local function holder()
    return page == 'today' and window.today or window.list
end

local function caption(name, value)
    local row = g_ui.createWidget('MythosCaption', holder())
    row.name:setText(tr(name))
    row.value:setText(value and tr(value) or '')
    return row
end

local function cardRow(height)
    local row = g_ui.createWidget('MythosCardRow', holder())
    row:setHeight(height)
    rowCount = 0
    return row
end

local function pips(parent, lit, total, style)
    for index = 1, total do
        g_ui.createWidget(style or 'MythosPip', parent):setOn(index <= lit)
    end
end

local function openRow(id)
    local panel = modules.game_brevespanel
    if panel and panel.open then
        hide()
        panel.open(id)
    end
end

-- A prize's picture: an item of the game. What is no item (Rarity XP, Hunt
-- Points, Prey Wildcards) gets one that stands for it, drawn at its own
-- size; the bar's 16 px icons doubled looked pixelated (the owner,
-- 2026-12-03, of the Temporada: "os ícones pixelados são feios").
local ICON_ART = {
    rarity = { image = PrizeReel.picture(0, 'rarity') }, -- the bar's gem
    taskshop = { image = PrizeReel.picture(0, 'points') }, -- the token
    rates = { image = '/images/game/prey/prey_select' }, -- Prey Wildcards
}

-- a picture in a cell that holds an item and an icon (`cell.item`,
-- `cell.icon`): `view` = { item } or { icon = one of ICON_ART's keys }
local function setPicture(cell, view)
    view = view or {}
    local art = (view.item or view.image) and view or ICON_ART[view.icon or 'taskshop'] or ICON_ART.taskshop
    -- (the server names Rarity XP and Hunt Points by an item)
    local picture = art.item and PrizeReel.picture(art.item)
    if picture then
        art = { image = picture }
    end
    if art.item then
        cell.item:setVisible(true)
        cell.icon:setVisible(false)
        cell.item:setItemId(art.item)
        local count = tonumber(view.count) or 1
        if art.item == 3043 then
            -- a pile of coins, without the pile's number on it
            count = 100
        end
        cell.item:setItemCount(count)
        if cell.item.setShowCount then
            cell.item:setShowCount(art.item ~= 3043 and count > 1)
        end
    else
        cell.item:setVisible(false)
        cell.icon:setVisible(true)
        cell.icon:setImageSource(art.image)
    end
    return art.item and cell.item or cell.icon
end

-- the first week in one line: the day, and what today or tomorrow brings
-- (its seven days are on the Baús page)
local function renderWelcomeLine(w)
    local days = w.days or {}
    local total = #days
    local taken = w.taken or 0
    local nextDay = days[taken + 1]
    local status, color
    -- (before its level nothing has begun: no "1 / 7" beside "level 20")
    local early = taken < total and not w.today and (w.level or 0) < (w.minLevel or 0)
    if taken >= total then
        status, color = 'semana completa!', READY
    elseif w.today then
        -- (a prize kept for a later day says which day in its own text)
        local text = nextDay and nextDay.text or ''
        status, color = (text:find('(guardado para', 1, true) and '' or 'amanhã: ') .. text, TEXT
    elseif early then
        status, color = string.format('%d prêmios, a partir do level %d', total - taken, w.minLevel), DIM
    else
        status, color = '30 min hoje: ' .. (nextDay and nextDay.text or ''), RISKY
    end
    local row = g_ui.createWidget('MythosLinkRow', holder())
    row.name:setText(early and tr('Primeira semana') or tr(string.format('Primeira semana  %d / %d', math.max(1, math.min(total, taken + (w.today and 0 or 1))), total)))
    row.value:setText(tr(status))
    row.value:setColor(color)
    row:setTooltip(tr(string.format('Cada dia que você joga 30 minutos (level %d ou mais) paga um prêmio, um dia por vez.\nNão precisa ser seguido. Uma vez por personagem.\nClique para ver os sete dias.', w.minLevel or 20)))
    row.onClick = function()
        openPage('chests')
        showFreeChests()
    end
end

-- the height of Hoje: the window is shorter there than on the pages that
-- scroll, as tall as what the page holds. CHROME: the title bar, the pages'
-- tabs, the message line, the margins and the footer; the parts are stacked
-- 4 px apart (the panel's layout)
local BASE_HEIGHT, CHROME, PART_GAP = 580, 132, 4
local CONTRACT_HEIGHT, WELCOME_HEIGHT = 192, 22 -- contract, welcome

-- ------------------------------------------------------------------ O que te espera

-- Phase 2 of the interface (the owner, 2026-12-06: "pode fazer segundo sua
-- recomendação"; 2026-12-07: "pode seguir com a interface"). His complaint:
-- information hidden, "alertas ... sem ser extremamente irritante". The
-- tracker brings `pending` (scripts/mythos/pending.lua on the server), what
-- is the player's, most urgent first, at most 8 rows: class 1 expires (with
-- `until`), class 2 waits to be taken, class 3 is a balance that buys
-- something now. The server decides the rows; here they are drawn on top of
-- Hoje, counted on the door (classes 1 and 2) and warned once, an hour
-- before the loss. No `pending` (an older server): none of this shows.
local WAIT_SHOWN, WAIT_ROW, WAIT_NONE = 4, 38, 38 -- rows before it scrolls; heights
local HOUR, SOON = 3600, 6 * 3600 -- the countdown is red under HOUR, orange under SOON
local pendingKey -- the row ids in order: the list is made again only when they change
local waitRows = {} -- the list's rows, made once per set of ids
local warnEvent
local demo, langOverride, demoNoContract -- demoPending's rows, language, contract off (local QA only)
local updateRows, render -- (the bar's door and the page: below)

local function english()
    if langOverride then
        return langOverride == 'en'
    end
    local locales = modules.client_locales
    local locale = locales and locales.getCurrentLocale and locales.getCurrentLocale()
    return locale ~= nil and locale.name ~= 'pt'
end

-- a { pt, en } pair of the server, or two texts of ours, in Latin-1
local function say(pt, en)
    if type(pt) == 'table' then
        pt, en = pt[1], pt[2]
    end
    return latin1((english() and en or pt) or pt or '')
end

local function waitList()
    return type(pending) == 'table' and type(pending.rows) == 'table' and pending.rows or {}
end

-- the seconds a row has left, counted from when the message came
local function rowLeft(row)
    local now = tonumber(pending and pending.now) or pendingAt or os.time()
    return (tonumber(row['until']) or 0) - now - (os.time() - (pendingAt or os.time()))
end

local function expires(row)
    return tonumber(row.class) == 1 and tonumber(row['until']) ~= nil
end

-- the countdown: a short word in a state's colour (grey, orange under 6 h,
-- red under 1 h)
local function leftText(seconds)
    if seconds <= 0 then
        return say('venceu', 'expired'), LOCKED
    end
    return duration(seconds), seconds < HOUR and LOCKED or (seconds < SOON and RISKY or DIM)
end

-- the pictures a row may name (`icon.pic`; the server sends "bosses" and
-- "ascensao", which is the Opus): the menu's own icon drawn at this size,
-- never the 16 px one doubled (pixelated: the owner, 2026-12-03)
local PICTURES = {
    bosses = { image = ART .. 'bosses32' },
    ascensao = { image = ART .. 'opus32' },
    tasks = { image = ART .. 'tasks32' },
    rarity = { icon = 'rarity' }, taskshop = { icon = 'taskshop' }, rates = { icon = 'rates' },
}

-- the same for a task, which the server names by an item
local ITEM_PICTURES = { [19132] = PICTURES.tasks }

-- the picture of a goal of the day's contract (19132 is the Ascension Scroll's
-- own picture now: a task shows the menu's)
local function goalPicture(kind)
    local item = GOAL_ITEM[kind] or 19132
    return ITEM_PICTURES[item] or { item = item }
end

local function fillPicture(cell, icon)
    icon = type(icon) == 'table' and icon or {}
    local item = tonumber(icon.item)
    local pic = icon.pic and PICTURES[tostring(icon.pic):lower()]
    if item and item > 0 then
        setPicture(cell, ITEM_PICTURES[item] or { item = item })
    elseif pic then
        setPicture(cell, pic)
    else
        -- no picture: the empty dark box
        cell.item:setVisible(false)
        cell.icon:setVisible(false)
    end
end

-- where a row's button goes: the window of the place, opened (never toggled
-- shut when it already shows). A `go` not here hides the button.
local function mythosPage(id)
    return function()
        if window and window:isVisible() then
            openPage(id)
            return
        end
        page = id
        show()
    end
end

local function tasksSection(tab)
    return function()
        hide()
        modules.game_hunttasks.showSection(tab)
    end
end

local GO = {
    taskboss = { mod = 'game_hunttasks', open = tasksSection('tasks') }, -- the boss's block is on the free task's tab
    tasks = { mod = 'game_hunttasks', open = tasksSection('tasks') },
    shop = { mod = 'game_hunttasks', open = tasksSection('shop') },
    chests = { open = mythosPage('chests') },
    today = { open = mythosPage('today') },
    season = { open = mythosPage('season') },
    maestria = { open = mythosPage('maestria') },
    feats = { open = mythosPage('feats') },
    bosses = { mod = 'game_bosses', open = function() hide() modules.game_bosses.show() end },
    ascensao = { mod = 'game_ascensao', open = function() hide() modules.game_ascensao.show() end },
    market = { mod = 'game_raritymarket', open = function()
        hide()
        -- (its row is pressed while its window shows: then only raised)
        local panel = modules.game_brevespanel
        local row = panel and panel.getMenuRow and panel.getMenuRow('rarity')
        if row and row:isOn() then
            modules.game_raritymarket.show()
        else
            modules.game_raritymarket.toggle()
        end
    end },
}

for target, tab in pairs({ roleta = 'roll', upgrade = 'up', totals = 'totals' }) do
    GO[target] = { mod = 'game_raritybonus', open = function()
        local rarity = modules.game_raritybonus
        hide()
        if rarity.openPage then rarity.openPage(tab) else rarity.request() end
    end }
end
for _, id in ipairs({ 'rates', 'ranking', 'board', 'quests', 'warroom', 'trama', 'wiki' }) do
    GO[id] = { registered = true, open = function() openRow(id) end }
end
GO.trail = { mod = 'game_hunttasks', open = tasksSection('trail') }

local function canGo(target)
    local entry = GO[target]
    if entry and entry.registered then
        local bar = modules.game_brevespanel
        return bar ~= nil and bar.atlasAvailable ~= nil and bar.atlasAvailable(target)
    end
    return entry ~= nil and (not entry.mod or modules[entry.mod] ~= nil)
end

---Opens the place a row of the list goes to (its `go`); false when unknown.
function openTarget(target)
    local war = modules.game_warroom
    if war and war.isWarCharacter and war.isWarCharacter() and target ~= 'warroom' and target ~= 'trama' then
        return false
    end
    if not canGo(target) then
        return false
    end
    GO[target].open()
    return true
end

local function refreshLeft(row, data)
    if expires(data) then
        local text, color = leftText(rowLeft(data))
        row.left:setText(text)
        row.left:setColor(color)
    else
        row.left:setText('')
    end
end

local function fillWaitRow(row, data)
    -- the art of what the row opens, as in the Menu Mythos
    local symbols = { chests = 'gold', shop = 'points', roleta = 'roulette', season = 'season',
        tasks = 'tasks', taskboss = 'bosses', bosses = 'bosses', maestria = 'maestria' }
    if symbols[data.go] then
        setPicture(row.cell, { image = ART .. symbols[data.go] .. '32' })
    else
        fillPicture(row.cell, data.icon)
    end
    local title, sub = say(data.title), say(data.sub)
    row.title:setText(title)
    row.sub:setText(sub)
    -- (the whole of both lines, should the font cut one)
    row:setTooltip(sub ~= '' and (title .. '\n' .. sub) or title)
    -- (a chest's prize kept for want of room is taken on the Baús page, and
    -- the Hunt Points that pay a chest open it there, not in the shop)
    local chest = data.id == 'chestprize' or data.id == 'points'
    local target = chest and 'chests' or data.go
    row.go:setVisible(canGo(target))
    row.go:setText(data.btn and data.id ~= 'points' and say(data.btn) or say('Abrir', 'Open'))
    row.go.onClick = function()
        openTarget(target)
    end
    refreshLeft(row, data)
end

-- the block's height: the caption, the list (four rows, the rest scrolls)
local function waitHeight()
    local count = #waitList()
    return 16 + 4 + (count == 0 and WAIT_NONE or math.min(count, WAIT_SHOWN) * WAIT_ROW) + 2
end

-- Hoje's height: what waits, the contract and the vault (only from a server
-- that still sends them), the first week's line
-- Read the task state already delivered by opcode 122. No extra poll or
-- window rebuild on each kill. A free task takes priority over the chain.
local function activeTask()
    if state and state.contract then return end
    local tasks = modules.game_hunttasks
    local data = tasks and tasks.getState and tasks.getState()
    local daily = data and data.daily
    if daily and not daily.done and daily.monster and (tonumber(daily.need) or 0) > 0 then
        return 'tasks', daily.monster, daily.kills or 0, daily.need
    end
    local trail = data and data.trail
    local step = trail and not trail.finished and not trail.paused and (trail.steps or {})[trail.index]
    if step and step.name and (tonumber(step.need) or 0) > 0 then
        return 'trail', step.name, trail.kills or 0, step.need
    end
end

local function updateTask()
    local row = window.today.currentTask
    local target, name, have, need = activeTask()
    row:setVisible(target ~= nil)
    window.today.waiting:setVisible(pending ~= nil and (not target or #waitList() > 0))
    if not target then return end
    row.monsterName:setText(name)
    local tasks = modules.game_hunttasks
    local pace = tasks.taskPace and tasks.taskPace(target == 'trail' and 'trail' or 'daily') or ''
    row.pace:setText(pace)
    row.monsterName:setWidth(pace == '' and 440 or 196)
    row.monsterName:setTooltip(name)
    setMeter(row.meter, 440, have, need, formatNumber(have) .. ' / ' .. formatNumber(need), '#486656')
    row.open:setText(say('Ver', 'View'))
    row.open.onClick = function() openTarget(target) end
end

-- what is on right now: the hot hunt of his level and the next event, each a
-- row that goes there (from the lists those windows already have)
function nowLines()
    local lines = {}
    local hunts, events = modules.game_huntboard, modules.game_minigame
    local hot = hunts and hunts.hotHunt and hunts.hotHunt()
    if hot then
        lines[#lines + 1] = { say('Hunt em alta', 'Hot hunt'), hot.name .. '  XP x' .. oneDecimal(hot.xp), function()
            openTarget('rates')
            if hunts.showHot then hunts.showHot() end
        end }
    end
    local event, isNow
    if events and events.nextEvent then
        event, isNow = events.nextEvent()
    end
    if event then
        lines[#lines + 1] = { isNow and say('Evento agora', 'Event now') or say('Próximo evento', 'Next event'), event, function()
            if events.selectNext then events.selectNext() end
            openTarget('warroom')
        end }
    end
    return lines
end

local function todayHeight()
    local parts = {}
    if not (state and state.contract) then
        parts[#parts + 1] = 118
    end
    local task = activeTask()
    if pending and (not task or #waitList() > 0) then
        parts[#parts + 1] = waitHeight()
    end
    if task then parts[#parts + 1] = 48 end
    if state and state.contract then
        parts[#parts + 1] = CONTRACT_HEIGHT
    end
    if state and state.welcome then
        parts[#parts + 1] = WELCOME_HEIGHT
    end
    for _ = 1, #nowLines() do
        parts[#parts + 1] = WELCOME_HEIGHT
    end
    local height = CHROME
    for index, part in ipairs(parts) do
        height = height + part + (index > 1 and PART_GAP or 0)
    end
    return height
end

-- The list, made again only when its ids change; a new `pending` with the
-- same rows (the tracker is pushed after kills) only sets their texts.
local function updateWaiting()
    if not window then
        return
    end
    local block = window.today.waiting
    if not pending then
        if pendingKey then
            block.list:destroyChildren()
            waitRows, pendingKey = {}, nil
        end
        block:setVisible(false)
        return
    end
    local rows = waitList()
    local ids = {}
    for index, data in ipairs(rows) do
        ids[index] = tostring(data.id)
    end
    local key = '#' .. table.concat(ids, '\n')
    if key ~= pendingKey then
        pendingKey = key
        block.list:destroyChildren()
        waitRows = {}
        if #rows == 0 then
            -- Reuse the normal row and its real destination, even for a
            -- first login without a deadline. Opening the list never starts a task.
            local first = g_ui.createWidget('MythosWaitRow', block.list)
            fillWaitRow(first, {
                icon = { pic = 'tasks' },
                title = { 'Escolha uma task', 'Choose a task' },
                sub = { 'Ela paga Hunt Points.', 'It pays Hunt Points.' },
                go = 'tasks', btn = { 'Ver', 'View' },
            })
        end
        for index in ipairs(rows) do
            waitRows[index] = g_ui.createWidget(index % 2 == 0 and 'MythosWaitRowEven' or 'MythosWaitRow', block.list)
        end
        local scrolls = #rows > WAIT_SHOWN
        block.scroll:setVisible(scrolls)
        block.list:setMarginRight(scrolls and 14 or 0)
        block.scroll:setValue(0)
        block:setHeight(waitHeight())
        block.caption.name:setText(#rows == 0 and say('POR ONDE COMEÇAR', 'GET STARTED')
            or say('PENDÊNCIAS', 'PENDING'))
    end
    for index, data in ipairs(rows) do
        fillWaitRow(waitRows[index], data)
    end
    block:setVisible(true)
end

-- the countdowns, from the window's tick while Hoje shows
local function refreshWaiting()
    for index, data in ipairs(waitList()) do
        if waitRows[index] then
            refreshLeft(waitRows[index], data)
        end
    end
end

-- The two balances of the heading: an icon and a number, each the way to
-- where it is spent. No balance is guessed before the reply.
local function fillWallet()
    local tasks = modules.game_hunttasks
    local taskState = tasks and tasks.getState and tasks.getState()
    local points = taskState and tonumber(taskState.points)
    local rarity = modules.game_raritybonus
    local xp = rarity and rarity.Forge and rarity.Forge.xp and tonumber(rarity.Forge.xp())
    local head = window.heading
    for _, entry in ipairs({ { head.points, points, 'shop', localeTr('Hunt Points come from tasks, bosses on Hard or Insane and the War Room.') },
        { head.xp, xp, 'roleta', localeTr('Rarity XP: it comes from rare monsters and chests, and pays the Roulette.') } }) do
        entry[1]:setText(entry[2] and formatNumber(entry[2]) or '-')
        entry[1]:setTooltip(entry[4])
        entry[1]:setEnabled(canGo(entry[3]))
    end
end

-- what the door counts: classes 1 and 2; urgent when one expires within the hour
local function waitCount()
    local count, urgent, titles = 0, false, {}
    for _, data in ipairs(waitList()) do
        local class = tonumber(data.class)
        if class == 1 or class == 2 then
            count = count + 1
            titles[#titles + 1] = say(data.title)
            if expires(data) then
                local seconds = rowLeft(data)
                urgent = urgent or (seconds > 0 and seconds < HOUR)
            end
        end
    end
    return count, urgent, titles
end

-- ---- the warning: one bar notice per thing, an hour before it is lost

local WARNED_KEY, WARNED_MAX = 'mythos_warned', 30

local function warnKey(data)
    return string.format('%s:%s:%s', g_game.getCharacterName() or '', tostring(data.id), tostring(data['until']))
end

-- the things already warned ({ key, until }), so a relog does not repeat one
local function warnedList()
    local node = g_settings.getNode(WARNED_KEY)
    return type(node) == 'table' and node or {}
end

-- an entry's field: g_settings gives the stored pairs back with string
-- keys ("1", "2"), so entry[1] alone never matched and every relog warned
-- again (found in the browser client, 2026-12-07)
local function warnedField(entry, index)
    local value = entry[index]
    if value == nil then
        value = entry[tostring(index)]
    end
    return value
end

local function wasWarned(key)
    for _, entry in pairs(warnedList()) do
        if type(entry) == 'table' and warnedField(entry, 1) == key then
            return true
        end
    end
    return false
end

local function markWarned(list)
    local kept = {}
    for _, entry in pairs(warnedList()) do
        -- (a day past its deadline it can no longer come back)
        if type(entry) == 'table' and (tonumber(warnedField(entry, 2)) or 0) > os.time() - 86400 then
            kept[#kept + 1] = { warnedField(entry, 1), tonumber(warnedField(entry, 2)) }
        end
    end
    for _, data in ipairs(list) do
        kept[#kept + 1] = { warnKey(data), tonumber(data['until']) or 0 }
    end
    while #kept > WARNED_MAX do
        table.remove(kept, 1)
    end
    g_settings.setNode(WARNED_KEY, kept)
end

-- the boss bar or a minigame's panel is up: the top of the map is the fight's
local function warnBlocked()
    local bosses = modules.game_bosses
    local bar = bosses and bosses.BossBar
    if bar and bar.isShown and bar.isShown() then
        return true
    end
    local map = modules.game_interface and modules.game_interface.getMapPanel()
    for _, child in ipairs(map and map:getChildren() or {}) do
        if child:getStyleName() == 'MinigameHud' and child:isVisible() then
            return true
        end
    end
    return false
end

local function showWarning(due)
    local panel = modules.game_brevespanel
    if not panel or not panel.notify then
        return
    end
    if #due == 1 then
        local data = due[1]
        local seconds = rowLeft(data)
        local line = seconds >= HOUR - 60 and say('vence em menos de 1 hora', 'expires in less than 1 hour')
            or say('vence em ' .. duration(seconds), 'expires in ' .. duration(seconds))
        -- (the row's own item, as on the Hoje page)
        local picture = type(data.icon) == 'table' and tonumber(data.icon.item) or nil
        if canGo(data.go) then
            panel.notify('today_due', say(data.title) .. '\n' .. line, data.btn and say(data.btn) or say('Abrir', 'Open'), function()
                openTarget(data.go)
            end, picture)
        else
            panel.notify('today_due', say(data.title) .. '\n' .. line, say('Ver', 'See'), GO.today.open, picture)
        end
    else
        panel.notify('today_due', say(string.format('%d coisas vencem\nem menos de 1 hora', #due), string.format('%d things expire\nin less than 1 hour', #due)),
            say('Ver', 'See'), GO.today.open)
    end
end

-- ONE event, at the nearest deadline less an hour; made again with every
-- new `pending`, cancelled at the game's end
local planWarning
planWarning = function()
    if warnEvent then
        removeEvent(warnEvent)
        warnEvent = nil
    end
    if not pending or not g_game.isOnline() then
        return
    end
    local due, nextIn = {}, nil
    for _, data in ipairs(waitList()) do
        if expires(data) then
            local seconds = rowLeft(data)
            if seconds > 0 and not wasWarned(warnKey(data)) then
                if seconds <= HOUR then
                    due[#due + 1] = data
                else
                    nextIn = math.min(nextIn or math.huge, seconds - HOUR)
                end
            end
        end
    end
    if #due > 0 then
        if warnBlocked() then
            -- a minute later
            warnEvent = scheduleEvent(planWarning, 60000)
            return
        end
        -- (on Hoje already, the red countdown says it)
        if not (window and window:isVisible() and page == 'today') then
            showWarning(due)
        end
        markWarned(due)
    end
    if nextIn then
        -- (the door turns urgent at that moment too)
        warnEvent = scheduleEvent(function()
            warnEvent = nil
            updateRows()
            planWarning()
        end, math.min(nextIn, 6 * HOUR) * 1000 + 500)
    end
end

-- (the server with the contract switched off: demoPending's opts.contract = false)
local function stripContract(data)
    if demoNoContract and type(data) == 'table' then
        data.contract = nil
        if type(data.tracker) == 'table' then
            data.tracker.contract = nil
        end
    end
    return data
end

-- a tracker (pushed, or in the window's state) arrived: its `pending`
local function receivePending(value)
    if demo ~= nil then
        value = demo or nil
    elseif type(value) ~= 'table' then
        value = nil
    end
    local had, rows = pending ~= nil, #waitList()
    pending, pendingAt = value, os.time()
    updateWaiting()
    planWarning()
    if window and window:isVisible() and page == 'today' and state then
        if had ~= (pending ~= nil) or rows ~= #waitList() then
            -- the list and the wallet come or go, or the list has another
            -- size and the hunts under it other room: the page again
            render()
        else
            updateTask()
            window:setHeight(math.max(BASE_HEIGHT, todayHeight()))
        end
    end
end

local function updateStanding()
    local button = window.today.scene.standings
    local available = canGo('ranking')
    button:setVisible(available)
    if not available then return end
    local tasks, ranking = modules.game_hunttasks, modules.game_taskranking
    local data = tasks and tasks.getState and tasks.getState()
    local weekly = data and data.ranking
    local me = weekly and ranking and ranking.recentStanding and ranking.recentStanding()
    local label = 'Ranking'
    if me then
        label = string.format('#%d   %s', me.pos, formatNumber(me.points))
    end
    button:setText(label)
    button:setTooltip(me and say('Última consulta ao ranking semanal. Clique para atualizar.', 'Last weekly standings. Click to refresh.') or label)
end

-- the room the contract leaves (it starts later) holds the hunts of his
-- level: a new player opened Hoje on a half empty window
local HUNT_ROW = 44
local function renderHunts(room)
    local board = modules.game_huntboard
    local fit = math.min(4, math.floor((room - 16 - PART_GAP) / (HUNT_ROW + PART_GAP)))
    local hunts = fit > 0 and board and board.huntsForMe and board.huntsForMe(fit) or {}
    if #hunts == 0 then
        return
    end
    caption(say('Hunts do seu level', 'Hunts for your level'))
    for _, hunt in ipairs(hunts) do
        local row = g_ui.createWidget('MythosHuntRow', holder())
        row.cell.creature:setOutfit(hunt.outfit)
        row.name:setText(hunt.name)
        row.level:setText('Level ' .. hunt.level)
        row.xp:setText(say(formatNumber(hunt.xp) .. ' XP por kill', formatNumber(hunt.xp) .. ' XP per kill'))
        row.go:setText(say('Ir', 'Go'))
        row.go.onClick = function()
            local left = board.teleportToHunt(hunt.name)
            if left > 0 then
                modules.game_textmessage.displayFailureMessage(say('Espere ' .. left .. ' segundos.', 'Wait ' .. left .. ' seconds.'))
            else
                hide()
            end
        end
    end
end

-- the Fôlego, the XP he stored resting (the server's scripts/mythos/
-- presence.lua): a line of the banner under his level, over the button that
-- spends it, only while he has some
local function updateFolego()
    local scene, rest = window.today.scene, state.presence
    local stored = rest and tonumber(rest.folego) or 0
    local shown = stored >= 60
    scene.folego:setVisible(shown)
    scene.playerName:setMarginTop(shown and 12 or 18)
    scene.level:setMarginTop(shown and 3 or 5)
    if not shown then
        return
    end
    scene.folego:setText(say('Fôlego: +%d%% de XP por %s', 'Fôlego: +%d%% XP for %s'):format(rest.folegoBonus or 25, duration(stored)))
    scene.folego:setTooltip(say('Ficar online sem caçar guarda XP extra para a próxima caça, até 2 horas.\nEla só é gasta enquanto você mata monstros.', 'Being online without hunting stores extra XP for the next hunt, up to 2 hours.\nIt is only spent while you kill monsters.'))
    scene.folego.onClick = function()
        local wiki = modules.game_wiki
        if wiki and wiki.show then
            hide()
            wiki.show('presence')
        end
    end
end

local function renderToday()
    updateTask()
    local scene = window.today.scene
    local player = g_game.getLocalPlayer()
    scene:setVisible(not state.contract)
    scene.playerName:setText(player and player:getName() or 'Mythos')
    scene.level:setText(player and ('Level ' .. tostring(player:getLevel())) or '')
    updateFolego()
    scene.hunt:setText(say('Caçar', 'Hunt'))
    scene.hunt:setEnabled(canGo('rates'))
    scene.hunt.onClick = function() openTarget('rates') end
    scene.tasks:setText('Tasks')
    scene.tasks:setEnabled(canGo('tasks'))
    scene.tasks.onClick = function() openTarget('tasks') end
    updateStanding()
    scene.standings.onClick = function() openTarget('ranking') end
    local c = state.contract
    if c then
        caption('CONTRATO DO DIA', c.done and 'fechado' or ('fecha em ' .. duration(left(c.dayEnds))))
        local row = cardRow(64)
        for _, goal in ipairs(c.goals or {}) do
            local card = g_ui.createWidget('MythosGoalChip', row)
            setPicture(card.cell, goalPicture(goal.kind))
            card.door:setText(tr(upper(DOOR_NAMES[goal.door] or goal.door)))
            card.text:setText(tr(goal.short or goal.text))
            card:setTooltip(tr(goal.text .. '\nClique para ir.'))
            setMeter(card.meter, 140, goal.have, goal.need, goal.done and tr('feito') or string.format('%s / %s', formatNumber(goal.have), formatNumber(goal.need)))
            if goal.done then
                card.door:setColor(READY)
            end
            card.onClick = function() openRow(GOAL_ROW[goal.kind] or 'rates') end
        end
        -- the day's chest at the end of the row
        local chest = g_ui.createWidget('MythosDayChest', row)
        local reward = c.chest or {}
        chest.chest:setImageSource(PrizeReel.picture(reward.item) or PrizeReel.picture(CHEST_ITEM))
        chest.title:setText(tr('BAÚ DO DIA'))
        pips(chest.streak, c.streak or 0, c.streakMax or 5, 'MythosSmallPip')
        local lines = { 'Feche os três objetivos e o baú é seu.' }
        if reward.text then
            lines[#lines + 1] = reward.text
        end
        lines[#lines + 1] = 'Cada dia seguido soma 1 Hunt Point, até 5. Um dia sem jogar não zera a sequência.'
        if (c.kept or 0) > 0 then
            lines[#lines + 1] = string.format('Contratos guardados: %d de %d (os dias que terminaram abertos).', c.kept, c.keep or 2)
        end
        chest:setTooltip(tr(table.concat(lines, '\n')))
        if c.done and (c.kept or 0) > 0 then
            chest.state:setVisible(false)
            chest.next:setVisible(true)
            chest.next:setText(tr(string.format('Abrir guardado (%d)', c.kept)))
            chest.next.onClick = function() send({ action = 'contract_next' }) end
        elseif c.done then
            chest.state:setText(tr('recebido'))
            chest.state:setColor(READY)
        else
            chest.state:setText(tr(reward.short or 'feche os 3'))
        end

        -- the vault: what is there to pick, else what the week is opening
        local picking = not c.vaultTaken and #(c.vault or {}) > 0
        caption('COFRE DA SEMANA', picking and 'escolha um prêmio' or ('a semana vira em ' .. duration(left(c.weekEnds))))
        row = cardRow(84)
        local week = g_ui.createWidget('MythosWeekCard', row)
        local most = 5
        for _, step in ipairs(c.vaultSteps or {}) do
            most = math.max(most, step.contracts)
        end
        week.count:setText(tostring(c.weekCount or 0))
        week.title:setText(tr((c.weekCount or 0) == 1 and 'contrato na semana' or 'contratos na semana'))
        pips(week.pips, c.weekCount or 0, most)
        week.hint:setText(tr(picking and 'O cofre fecha na virada.' or 'Mais contratos, mais opções.'))
        for index = 1, 3 do
            local slot = g_ui.createWidget('MythosVaultSlot', row)
            local option = picking and c.vault[index]
            local step = (c.vaultSteps or {})[index]
            if option then
                setPicture(slot.cell, option)
                slot.text:setText(tr(option.text))
                slot.lock:setVisible(false)
                slot.pick:setVisible(true)
                slot.pick:setText(tr('Escolher'))
                slot.pick.onClick = function() send({ action = 'vault', pick = index }) end
            else
                local open = step and (c.weekCount or 0) >= step.contracts
                setPicture(slot.cell, { item = CHEST_ITEM }):setOpacity(open and 1 or 0.3)
                slot.text:setText(tr(string.format('Opção %d', index)))
                slot.text:setColor(open and TEXT or DIM)
                if picking then
                    slot.lock:setText(tr('vazia desta vez'))
                elseif step then
                    slot.lock:setText(tr(open and 'garantida' or string.format('com %d contrato%s', step.contracts, step.contracts > 1 and 's' or '')))
                    slot.lock:setColor(open and READY or DIM)
                end
            end
        end
    end
    if state.welcome then
        renderWelcomeLine(state.welcome)
    end
    for _, line in ipairs(nowLines()) do
        local row = g_ui.createWidget('MythosLinkRow', holder())
        row.name:setText(line[1])
        row.value:setText(line[2])
        row.value:setColor(TEXT)
        row.onClick = line[3]
    end
    if not state.contract then
        renderHunts(BASE_HEIGHT - todayHeight())
    end
end

-- Conquistas: what the character has done for good (the owner, 2026-12-03,
-- found the Carreira "estranho"; its level path went to Baús, the next
-- milestone being the next chest)
local function renderFeats()
    local row = cardRow(112)
    local parts = { 'Outfit', '1° add-on', '2° add-on' }
    for _, trophy in ipairs(state.trophies or {}) do
        local card = g_ui.createWidget('MythosTrophyCard', row)
        local player = g_game.getLocalPlayer()
        local mine = player and player:getOutfit() or {}
        -- the outfit in the character's own colours, with the addons earned
        card.cell.creature:setOutfit({ type = trophy.lookType, head = mine.head or 0, body = mine.body or 0, legs = mine.legs or 0, feet = mine.feet or 0, addons = trophy.owned >= 3 and 3 or (trophy.owned == 2 and 1 or 0) })
        if trophy.owned == 0 then
            card.cell.creature:setOpacity(0.45)
        end
        card.name:setText(tr(string.format('%s: %s', trophy.name, trophy.outfit)))
        pips(card.pips, trophy.owned, 3)
        card.pieces:setText(string.format('%d / 3', trophy.owned))
        card.bonus:setText(tr(trophy.bonus))
        card.bonus:setColor(trophy.owned >= 3 and READY or DIM)
        local nextPiece
        for index, piece in ipairs(trophy.pieces or {}) do
            if not piece.done and not nextPiece then
                nextPiece = { index = index, piece = piece }
            end
        end
        if nextPiece then
            card.gain:setText(tr((nextPiece.piece.text:gsub('^%l', string.upper))))
            setMeter(card.meter, 186, nextPiece.piece.have, nextPiece.piece.need, string.format('%d / %d', nextPiece.piece.have, nextPiece.piece.need))
        else
            card.gain:setText(tr('Troféu completo'))
            card.gain:setColor(READY)
            setMeter(card.meter, 186, 1, 1, tr('completo'))
        end
        local lines = { string.format('%s (outfit %s)', trophy.name, trophy.outfit) }
        for index, piece in ipairs(trophy.pieces or {}) do
            lines[#lines + 1] = string.format('%s: %s%s', parts[index] or '?', piece.text, piece.done and ' (conquistado)' or '')
        end
        lines[#lines + 1] = string.format('Completo: %s, com qualquer outfit vestido.', trophy.bonus)
        card:setTooltip(tr(table.concat(lines, '\n')))
    end

    local seals = state.seals
    if seals then
        local by = seals.byLevel or {}
        local cap = caption('SELOS', tostring(seals.total or 0))
        cap:setTooltip(tr('Cada task feita dá o selo do monstro: +1% de dano contra ele por dificuldade (Normal, Difícil, Insano), para sempre. No level 3, +3% de loot.'))
        if (seals.total or 0) == 0 then
            note('Um selo por monstro, ao terminar a task dele.', 1)
        end
        local sealRow
        for index, seal in ipairs(seals.list or {}) do
            if index > 30 then
                break
            end
            if (index - 1) % 10 == 0 then
                sealRow = cardRow(62)
                sealRow:getLayout():setSpacing(3)
            end
            local cell = g_ui.createWidget('MythosSealCell', sealRow)
            if seal.outfit and (seal.outfit.type or 0) > 0 then
                cell.creature:setOutfit(seal.outfit)
            end
            for level = 1, 3 do
                g_ui.createWidget('MythosSmallPip', cell.pips):setOn(level <= seal.level)
            end
            cell:setTooltip(tr(string.format('%s\nSelo level %d: +%d%% de dano%s', seal.name, seal.level, seal.level, seal.level >= 3 and ' e +3% de loot' or '')))
        end
    end

    local records = state.records
    if records and (records.total or 0) > 0 then
        caption('RECORDES DE BOSS', string.format('%d', records.total or 0))
        for _, record in ipairs(records.list or {}) do
            local week = record.weekSeconds and string.format('   semana: %s (%s)', clock(record.weekSeconds), record.weekName or '?') or ''
            line(string.format('%s (%s)', (record.boss:gsub('(%a)([%w\']*)', function(first, rest) return first:upper() .. rest end)), DIFF_NAMES[record.difficulty] or record.difficulty), clock(record.seconds) .. week, record.weekSeconds and record.seconds <= record.weekSeconds and READY or nil)
        end
    end
end

-- ------------------------------------------------------------------ Maestria

-- a track's picture, an item at its own size or the page's art: the crystal
-- coins, the XP potion, the exalted core of the rares, the Roulette's wheel
local TRACK_PICTURE = {
    fortuna = { item = 3043 },
    sabedoria = { item = 9173 },
    faro = { item = 37110 },
    forja = { image = ART .. 'roulette32' },
}

-- one thing the next rank asks: ticked when he has it, locked and red if not
local function trackNeed(panel, has, text)
    Facts.fill(panel, { { has and 'done' or 'lock', tr(text), color = has and DIM or LOCKED } }, { phantom = true })
end

-- Four tracks of ten ranks bought with gold, each rank a small bonus for good
-- (the owner took it out on 2026-12-23 and asked for it back the next day:
-- "Volta ela").
local function renderMaestria()
    local m = state.maestria
    if not m then
        note('A Maestria está fechada agora.', 1)
        return
    end
    local cap = caption(say('BÔNUS PERMANENTES', 'PERMANENT BONUSES'))
    cap:setTooltip(tr('Quatro trilhas de dez graus. Cada grau é um bônus pequeno para sempre, pago com gold.\nNenhum deles é dano: o que dá força é caçar.'))
    Facts.fill(cap.facts, { { 'gold', shortNumber(m.gold), tip = tr('Seu gold: ' .. formatNumber(m.gold or 0) .. '\nInvestido: ' .. formatNumber(m.spent or 0)) } }, { right = true })
    local row
    for index, track in ipairs(m.tracks or {}) do
        if index % 2 == 1 then
            row = cardRow(164)
        end
        local card = g_ui.createWidget('MythosTrackCard', row)
        setPicture(card.cell, TRACK_PICTURE[track.key])
        card.name:setText(tr(track.name))
        card.rank:setText(string.format('%d / %d', track.rank, track.max))
        pips(card.pips, track.rank, track.max)
        card.now.name:setText(say('Agora', 'Now'))
        card.now.value:setText(track.rank > 0 and tr(track.bonus) or say('sem bônus', 'no bonus'))
        card.now.value:setColor(track.rank > 0 and READY or DIM)
        local nextRank = track.next
        if not nextRank then
            Facts.fill(card.level, { { 'done', say('Trilha completa', 'Track complete'), color = READY } }, { phantom = true })
            card.buy:setVisible(false)
        else
            local at = track.rank + 1
            card.gain.name:setText(say('Grau %d', 'Rank %d'):format(at))
            card.gain.value:setText(tr(nextRank.bonus))
            local hasLevel = (m.level or 0) >= nextRank.level
            local hasDeed = nextRank.deedHave >= nextRank.deedNeed
            local hasGold = (m.gold or 0) >= nextRank.price
            local deed = nextRank.deedText or nextRank.deedShort or ''
            trackNeed(card.level, hasLevel, string.format('Level %d', nextRank.level))
            trackNeed(card.deed, hasDeed, string.format('%s / %s %s', formatNumber(math.min(nextRank.deedHave, nextRank.deedNeed)), formatNumber(nextRank.deedNeed), deed))
            trackNeed(card.gold, hasGold, shortNumber(nextRank.price) .. ' gold')
            card.buy:setText(say('Comprar', 'Buy'))
            card.buy:setEnabled(hasLevel and hasDeed and hasGold)
            card.buy.onClick = function() send({ action = 'maestria', track = track.key }) end
            -- a greyed button says what it waits for
            local missing = {}
            if not hasLevel then
                missing[#missing + 1] = string.format('level %d (você tem %d)', nextRank.level, m.level or 0)
            end
            if not hasDeed then
                missing[#missing + 1] = string.format('%s %s', formatNumber(nextRank.deedNeed - nextRank.deedHave), deed)
            end
            if not hasGold then
                missing[#missing + 1] = string.format('%s gold', formatNumber(nextRank.price - (m.gold or 0)))
            end
            if #missing > 0 then
                card.buy:setTooltip(tr('Falta:\n  ' .. table.concat(missing, '\n  ')))
            else
                card.buy:setTooltip(tr(string.format('Compra o grau %d de %s por %s gold, para sempre.', at, track.name, formatNumber(nextRank.price))))
            end
        end
    end
end

-- ------------------------------------------------------------------ Temporada

-- The month's ladder: thirty levels, a prize in each and another for the VIP
-- (it left with the Maestria and came back with it: "Deixa eles por enquanto").
local function renderSeason()
    local s = state.season
    if not s then
        note('A Temporada está fechada agora.', 1)
        return
    end
    local level, levels = s.level or 0, s.levels or 30
    local cap = caption(upper(MONTHS[(tonumber(s.month) or 0) % 100] or ''), say('acaba em ', 'ends in ') .. duration(left(s.ends)))
    -- (the contract only while the server has it: off since 2026-12-07)
    cap:setTooltip(tr('Tudo dá XP de temporada, e caçar dá mais: kills do seu level, Hunt Points ganhos,\n' .. (state.contract and 'contrato do dia, ' or '') .. 'bosses, War Room e horas online.'))
    local card = g_ui.createWidget('MythosSummaryCard', cardRow(60))
    card.big:setText(say('Level %d de %d', 'Level %d of %d'):format(level, levels))
    if level >= levels then
        card.text:setText(say('temporada completa', 'season complete'))
        setMeter(card.meter, 250, 1, 1, '')
    else
        local into = (s.xp or 0) - level * (s.perLevel or 1)
        card.text:setText(string.format('%s / %s XP', formatNumber(into), formatNumber(s.perLevel)))
        setMeter(card.meter, 250, into, s.perLevel, '')
    end
    -- behind the pace of the month: the season XP is multiplied
    if s.catchUp then
        card.extra:setText(say('x%d até o level %d', 'x%d until level %d'):format(s.catchUp, s.pace or 0))
        card.extra:setTooltip(tr(string.format('Quem está atrás do ritmo do mês ganha %d vezes a XP de temporada até alcançá-lo.\nDá para completar a temporada mesmo começando no meio do mês.', s.catchUp)))
    end
    -- what waits to be taken, what was taken, and what the VIP's line holds
    local list = s.list or {}
    local freeTaken, vipTaken, waiting, vipReached = 0, 0, 0, 0
    for _, entry in ipairs(list) do
        local reached = entry.level <= level
        freeTaken = freeTaken + (entry.freeTaken and 1 or 0)
        vipTaken = vipTaken + (entry.vipTaken and 1 or 0)
        if reached and not entry.freeTaken then
            waiting = waiting + 1
        end
        if reached and not entry.vipTaken then
            vipReached = vipReached + 1
            if s.isVip then
                waiting = waiting + 1
            end
        end
    end
    local function claim()
        send({ action = 'season_claim' })
    end
    if waiting > 0 then
        card.button:setVisible(true)
        card.button:setText(say('Pegar %d', 'Claim %d'):format(waiting))
        card.button.onClick = claim
    end
    local vipText
    if s.isVip then
        vipText = string.format('VIP  %d / %d', vipTaken, #list)
    elseif vipReached > 0 then
        vipText = say('Com VIP, mais %d agora', 'With VIP, %d more now'):format(vipReached)
    else
        vipText = say('Com VIP, mais 1 por level', 'With VIP, 1 more per level')
    end
    local legend = caption(say('PRÊMIOS  %d / %d', 'PRIZES  %d / %d'):format(freeTaken, #list), vipText)
    legend.value:setColor(s.isVip and TEXT or '#e8c77a')
    legend:setTooltip(tr('Marcado: prêmio já pego.\nBorda verde: level alcançado, pronto para pegar.\nCadeado: prêmio da linha VIP, só para quem tem Mythos VIP.'))

    local function prize(parent, entry, view, text, taken, reached, locked)
        local cell = g_ui.createWidget('MythosSeasonPrize', parent)
        local picture = setPicture(cell, view)
        local status
        if locked then
            -- (seen well enough to want it: it is what the VIP gives more)
            cell.lock:setVisible(true)
            picture:setOpacity(0.65)
            status = 'só com Mythos VIP'
        elseif taken then
            cell.tick:setVisible(true)
            picture:setOpacity(0.45)
            status = 'já pego'
        elseif reached then
            cell:setOn(true)
            cell.onClick = claim -- (the button's: it takes every one that waits)
            status = 'pronto para pegar'
        else
            picture:setOpacity(0.8)
            status = string.format('no level %d', entry.level)
        end
        cell:setTooltip(tr(string.format('%s\n%s', text or '', status)))
    end

    local block
    for index, entry in ipairs(list) do
        if index % 10 == 1 then
            block = g_ui.createWidget('MythosSeasonBlock', cardRow(100))
            block.vipName:setColor(s.isVip and '#e8c77a' or DIM)
        end
        local reached = entry.level <= level
        prize(block.free, entry, entry.freeView, entry.free, entry.freeTaken, reached, false)
        local step = g_ui.createWidget('MythosSeasonStep', block.steps)
        step.number:setText(tostring(entry.level))
        step.rail:setOn(reached)
        step.number:setColor(reached and READY or (entry.level == level + 1 and BRIGHT or DIM))
        prize(block.vip, entry, entry.vipView, entry.vip, entry.vipTaken, reached, not s.isVip)
    end
end

-- ------------------------------------------------------------------ Baús

-- The three chests, large (the owner, 2026-12-23: "bonito, simples e óbvio"):
-- each with the best of what it may give, its price in Hunt Points and one
-- button. A chest he earned opens first and costs nothing; without one the
-- button buys and opens in one click (game_hunttasks sends it: buyChest).
-- The page shows one thing at a time (`chestView`): the cards; the odds of
-- one chest; the free chests to come; or the stage, where one opens.
--
-- The server rolls and records the prize, then sends the strip of prizes and
-- where it stops ("chestResult"). The strip runs from the click on and slows
-- down until the prize is in the middle (gamelib prizereel.lua); the server
-- gives the prize when it stops (PrizeReel.ended(pid); the owner,
-- 2026-12-06: no spoiler). The slide decides nothing: a click anywhere on the
-- stage, Space (skipReel), another page or the window closing only end it
-- sooner. Nothing here is rebuilt while it slides (`reel.busy`).
--
-- The chests are alive (the owner, 2026-12-24: the old ones "não tem muita
-- vida"; "nesse estilo do CS, sem ser muito medieval": hard cases with the
-- shield of Mythos): a glint runs over them now and then, light breathes in the
-- seam of the silver and the gold one; the one being opened drops its padlock,
-- lifts its lid and the light comes out, then the strip runs. All slow and
-- soft, by one timer that is there only while the page shows a chest
-- (chestLife). The sheets are drawn by tools/mythos-art/chests into
-- data/images/mythos/chests.

-- the server's keys: of the earned chests, of the same chest in the shop
local CHESTS = { { 'wood', 'madeira' }, { 'silver', 'prata' }, { 'gold', 'ouro' } }
local CHEST_BEST = 5 -- the pictures under each chest
local CHEST_WAIT_MS = 6000
-- a press this close to the one before is the second of a double one: after
-- "Abrir" it skips nothing, after the prize it neither opens nor closes
local DOUBLE_MS = 500
local CHEST_ART = '/images/mythos/chests/'
-- the glint's sheet and the opening's: size of a frame, frames a row and in
-- all, how long one shows; `every`: from one glint to the next
local GLINT = { width = 184, height = 170, row = 8, count = 15, ms = 72, every = 7000 }
local LID = { width = 208, height = 236, row = 7, count = 14, ms = 48 }
local SHUT_MS, SHUT_REST_MS = 20, 130 -- "Abrir outro": the lid falls, a moment shut
local BREATH_MS, LIGHT_MS = 4200, 5400 -- the seam's breath, the open chest's light
-- the timer's step: the cards, the lid going up, the open chest
local CARDS_MS, LID_MS, REST_MS = 30, 16, 60
-- asking: the server was asked (the list the strip runs over meanwhile);
-- result: the prize the stage shows; lid: the one going up, { key, from,
-- shutting, open, done }; held: an answer that came before it was up; ahead:
-- sheets to load before a click needs them, { widget, picture }; skip: the
-- player waits no more, the prize shows as the answer comes; openedAt: the
-- click on "Abrir"; shownAt: the prize; spent: the last key pressed went to
-- the skip
local reel = { asking = false, prizes = {}, ahead = {} }
local chestView, oddsOf = 'cards', nil
local renderChests

local function chanceText(value)
    value = tonumber(value) or 0
    -- (two decimals under 1%: a wooden chest's Mythicus is 0,03%)
    local text = string.format(value < 1 and '%.2f' or '%.1f', value)
    text = text:gsub('0+$', ''):gsub('%.$', '')
    text = text:gsub('%.', ',')
    return text .. '%'
end

-- "Baú de Prata": the name in the player's language
local function chestName(view, offer)
    local entry = offer or view or {}
    return say(entry.name or '', entry.nameEn)
end

-- the picture of a prize that is no item
local function prizeImage(icon)
    return icon == 'wildcards' and ICON_ART.rates.image or ICON_ART.taskshop.image
end

-- a prize's name in the player's language (the server's few English ones:
-- "Exercise weapon (500 cargas)", "5 Prey Wildcards")
local function prizeName(prize)
    return localeTr(tr(tostring(prize.label or '')))
end

local function fillPrize(cell, prize)
    local item = tonumber(prize.item) or 0
    -- (no item and no word of Prey Wildcards: Hunt Points)
    local picture = PrizeReel.picture(item, prize.icon) or item == 0 and prizeImage(prize.icon) or nil
    cell.item:setVisible(not picture)
    cell.icon:setVisible(picture ~= nil)
    if picture then
        cell.icon:setImageSource(picture)
    else
        cell.item:setItemId(item)
    end
    cell.bar:setBackgroundColor(PrizeReel.tierColor(prize.tier))
end

local function shopState()
    local tasks = modules.game_hunttasks
    return tasks and tasks.getState and tasks.getState() or {}
end

-- what the page knows of chest `key` (wood, silver, gold; simple is only
-- ever earned): { key, offer = the shop's, view = the earned one's, have }
local function chestOf(key)
    local c = state and state.chests or {}
    local chest = { key = key, have = (c.counts or {})[key] or 0 }
    for _, view in ipairs(c.tiers or {}) do
        if view.key == key then
            chest.view = view
        end
    end
    for _, entry in ipairs(CHESTS) do
        for _, offer in ipairs(entry[1] == key and shopState().chests or {}) do
            if offer.key == entry[2] then
                chest.offer = offer
            end
        end
    end
    -- (the server draws another piece of equipment for the picture each time:
    -- the ones first seen stay while the page is open)
    local prizes = (chest.view or chest.offer or {}).prizes
    if prizes and not reel.prizes[key] then
        -- the best first; in a grade, the rarest
        table.sort(prizes, function(a, b)
            if a.tier ~= b.tier then
                return a.tier > b.tier
            end
            return a.chance < b.chance
        end)
        reel.prizes[key] = prizes
    end
    chest.prizes = reel.prizes[key] or {}
    chest.name = chestName(chest.view, chest.offer)
    return chest
end

local function showFrame(widget, sheet, index)
    widget:setImageClip({ x = index % sheet.row * sheet.width, y = math.floor(index / sheet.row) * sheet.height,
        width = sheet.width, height = sheet.height })
end

-- the glint over a card's chest at frame `at`: that one fades as the next
-- comes up (from nothing at the start, to nothing at the end)
local function showGlint(art, at)
    local index = math.floor(at)
    for widget, frame in pairs({ [art.glint] = index, [art.nextGlint] = index + 1 }) do
        local on = frame >= 0 and frame < GLINT.count
        widget:setVisible(on)
        if on then
            showFrame(widget, GLINT, frame)
            widget:setOpacity(1 - math.abs(at - frame))
        end
    end
end

local function stopLife()
    if reel.life then
        removeEvent(reel.life)
        reel.life = nil
    end
end

local chestLife

-- the timer, at one step every `ms`
local function startLife(ms)
    if reel.life and reel.lifeMs == ms then
        return
    end
    stopLife()
    reel.lifeFrom, reel.breathAt, reel.lifeMs = g_clock.millis(), 0, ms
    -- (wood, silver, gold: one glint after the other)
    for index, card in ipairs(window.chestsPage.cards:getChildren()) do
        card.glintAt = reel.lifeFrom + 500 + index * 420
    end
    reel.life = cycleEvent(function() chestLife() end, ms)
end

-- the lid is up: the strip runs (runReel)
local function lidUp(stage, now)
    reel.lid.shutting, reel.lid.open, reel.lid.from = false, true, now
    showFrame(stage.art, LID, LID.count - 1)
    stage.art.full:setVisible(true)
    startLife(REST_MS)
    reel.lid.done()
end

-- the stage's chest at `now`: the lid by the clock (a slow machine drops
-- frames, it does not take longer), then the light that stays
local function liftLid(stage, now)
    local lid = reel.lid
    if not lid then
        return
    end
    local passed = now - lid.from
    if lid.shutting then
        showFrame(stage.art, LID, math.max(0, LID.count - 1 - math.floor(passed / SHUT_MS)))
        if passed >= LID.count * SHUT_MS + SHUT_REST_MS then
            lid.shutting, lid.from = false, now
        end
    elseif not lid.open then
        local index = math.floor(passed / LID.ms)
        if index >= LID.count - 1 then
            lidUp(stage, now)
        else
            showFrame(stage.art, LID, index)
        end
    else
        for index = 1, 3 do
            local wave = math.cos(2 * math.pi * (passed / LIGHT_MS - (index - 1) / 3))
            local light = stage.art['light' .. index]
            light:setVisible(wave > 0)
            light:setOpacity(math.max(0, wave) * math.min(1, passed / 900))
        end
    end
end

-- one step of what moves on the page; it ends by itself when nothing shows
chestLife = function()
    if not window or not window:isVisible() or page ~= 'chests' or not state or not state.chests
        or (chestView ~= 'cards' and not (chestView == 'stage' and reel.lid)) then
        stopLife()
        return
    end
    local now = g_clock.millis()
    if chestView == 'stage' then
        liftLid(window.chestsPage.stage, now)
        return
    end
    -- (one sheet a step, so that no step is long)
    local sheet = table.remove(reel.ahead, 1)
    if sheet then
        sheet[1]:setImageSource(sheet[2])
    end
    -- (the breath is slow: ten steps a second are plenty)
    local breathe = now - reel.breathAt >= 100
    if breathe then
        reel.breathAt = now
    end
    for index, card in ipairs(window.chestsPage.cards:getChildren()) do
        local at = (now - card.glintAt) / GLINT.ms
        showGlint(card.art, at)
        if at >= GLINT.count then
            card.glintAt = card.glintAt + GLINT.every
        end
        if breathe then
            card.art.glow:setOpacity(0.5 - 0.5 * math.cos(2 * math.pi * ((now - reel.lifeFrom) / BREATH_MS + index * 0.3)))
        end
    end
end

-- The lid of `key` goes up (an open one of before falls shut first), then
-- `done`.
local function openLid(key, done)
    local stage = window.chestsPage.stage
    stage.reel:setVisible(false)
    local again = reel.lid ~= nil and reel.lid.open and reel.lid.key == key
    reel.lid = { key = key, from = g_clock.millis(), shutting = again, open = false, done = done }
    stage.art:setImageSource(CHEST_ART .. key .. '_open')
    showFrame(stage.art, LID, again and LID.count - 1 or 0)
    stage.art.full:setImageSource(CHEST_ART .. key .. '_full')
    stage.art.full:setVisible(false)
    for index = 1, 3 do
        stage.art['light' .. index]:setImageSource(CHEST_ART .. key .. '_light')
        stage.art['light' .. index]:setVisible(false)
    end
    startLife(LID_MS)
end

local function endAsk()
    reel.asking, reel.skip = false, nil
    if reel.waitEvent then
        removeEvent(reel.waitEvent)
        reel.waitEvent = nil
    end
end

local function chestBusy()
    return reel.asking or reel.held ~= nil or (reel.strip ~= nil and reel.strip:isRolling())
end

local function showChestView(name)
    chestView = name
    if window and window:isVisible() and page == 'chests' then
        renderChests()
    end
end

-- no prize came: the cards again, with what the server said
local function chestRefused()
    endAsk()
    reel.lid, reel.held = nil, nil
    if reel.strip then
        reel.strip:stop()
    end
    showChestView('cards')
end

-- the chest stands open: the strip runs, on to the prize if it is known
local function runReel()
    local box, data = window.chestsPage.stage.reel, reel.held
    reel.held = nil
    box:setVisible(true)
    g_effects.fadeIn(box, 220)
    renderChests()
    if data then
        reel.strip:start(data)
    elseif reel.asking then
        reel.strip:spin(reel.asking)
    end
end

-- the strip stops on the prize, now (the lid too, if it is still going up)
local function finishReel()
    if reel.held then
        lidUp(window.chestsPage.stage, g_clock.millis())
    end
    if reel.strip then
        reel.strip:finish()
    end
end

local function doubled(since)
    return since ~= nil and g_clock.millis() - since < DOUBLE_MS
end

-- The player does not wait: a click on the stage, Space, Enter or Escape, from
-- the moment the chest starts to open. Before the server's answer it is kept
-- for it (onChestResult). True when there was something to skip.
local function skipReel()
    if page ~= 'chests' or not chestBusy() or reel.skip then
        return false
    end
    if reel.asking then
        reel.skip = true
        renderChests()
    else
        finishReel()
    end
    return true
end

-- One press of a key. The rest of a double one ends here too: with the chat
-- off, Space attacks. (Escape closes the window on its KeyPress, which comes
-- again and again while it is held: onEscape)
local function skipKey()
    reel.spent = skipReel() or page == 'chests' and (reel.skip or doubled(reel.shownAt)) or false
    return reel.spent
end

-- the words under the strip: only what works now (the keys are the window's
-- while it has the focus)
local function skipWords()
    if reel.skip then
        return say('Abrindo...', 'Opening...')
    elseif window:isFocused() and not g_platform.isMobile() then
        return say('Clique ou aperte Espaço para pular', 'Click or press Space to skip')
    end
    return say('Clique para pular', 'Click to skip')
end

-- the strip stopped: what came, in its colour
local function onReelFinish(data)
    reel.result, reel.shownAt = data, g_clock.millis()
    if window and window:isVisible() and page == 'chests' then
        renderChests()
    end
end

-- the server's answer to "Abrir": the strip
local function onChestResult(data)
    local skip = reel.skip
    endAsk()
    if not window or not window:isVisible() or page ~= 'chests' or type(data.strip) ~= 'table' or not data.strip[tonumber(data.stop) or 0] then
        -- no strip to show: the server gives it now
        if PrizeReel and PrizeReel.ended then
            PrizeReel.ended(data.pid)
        end
        if data.text then
            window.message:setText(tr(data.text))
        end
        return
    end
    reel.result = nil
    chestView = 'stage'
    if reel.lid and not reel.lid.open then
        -- (runReel, once the lid is up)
        reel.held = data
    else
        renderChests()
        reel.strip:start(data)
    end
    if skip then
        finishReel()
    end
end

-- the shop's answer to a chest bought here
local function onChestBought(data, text)
    if data then
        onChestResult(data)
    else
        window.message:setText(latin1(text or ''))
        window.message:setColor(LOCKED)
        chestRefused()
    end
end

local function openChest(chest)
    if chestBusy() or doubled(reel.shownAt) then
        return
    end
    local owned = chest.have > 0
    local tasks = modules.game_hunttasks
    if not owned and not (chest.offer and tasks and tasks.buyChest and tasks.buyChest(chest.offer.key, onChestBought)) then
        return
    end
    -- (what the strip runs over until the server answers)
    local list = {}
    for _, prize in ipairs(chest.prizes) do
        list[#list + 1] = { i = prize.item, c = prize.icon, t = prize.tier }
    end
    reel.asking, reel.result, reel.key, reel.openedAt = list, nil, chest.key, g_clock.millis()
    window.message:setText('')
    if owned then
        -- `safe`: the page said here is safe; the server refuses if it is not
        -- any more (the player walked out of the protection zone since)
        send({ action = 'chest_open', tier = chest.key, safe = state.chests.shelter and 1 or nil })
    end
    chestView = 'stage'
    openLid(chest.key, runReel)
    renderChests()
    reel.waitEvent = scheduleEvent(function()
        reel.waitEvent = nil
        if reel.asking then
            chestRefused()
        end
    end, CHEST_WAIT_MS)
end

-- the button that opens `chest`: { text, enabled }
local function chestButton(chest)
    if state.chests.fight then
        return say('Vença o Mímico', 'Beat the Mimic'), false
    end
    if chest.have > 0 then
        return say('Abrir', 'Open'), true
    end
    local missing = (chest.offer and chest.offer.price or 0) - (tonumber(shopState().points) or 0)
    if not chest.offer or missing > 0 then
        return say('Faltam %s', '%s more'):format(formatNumber(math.max(0, missing))), false
    end
    return say('Abrir', 'Open'), true
end

local function renderChestCards(p)
    local c = state.chests
    reel.lid = nil
    startLife(CARDS_MS)
    for index, entry in ipairs(CHESTS) do
        local card, chest = p.cards:getChildByIndex(index), chestOf(entry[1])
        card.name:setText(chest.name)
        local best = card.best:getChildren()
        for at, cell in ipairs(best) do
            local prize = chest.prizes[at]
            cell:setVisible(prize ~= nil)
            if prize then
                fillPrize(cell, prize)
                cell:setTooltip(prizeName(prize) .. '  ' .. chanceText(prize.chance))
            end
        end
        local free = chest.have > 0
        if free then
            card.price:setText(chest.have == 1 and say('Você tem 1', 'You have 1') or say('Você tem %d', 'You have %d'):format(chest.have))
        else
            card.price:setText(chest.offer and formatNumber(chest.offer.price) or '')
        end
        card.price:setColor(free and READY or BRIGHT)
        card.price:setMarginLeft(free and 0 or 11)
        card.coin:setVisible(not free and chest.offer ~= nil)
        local text, enabled = chestButton(chest)
        card.open:setText(text)
        card.open:setEnabled(enabled)
        if enabled and not card.loaded then
            card.loaded = true
            -- (before the glints: the click may come at once)
            for _, sheet in ipairs({ { card.light, '_light' }, { card.full, '_full' }, { card.lid, '_open' } }) do
                table.insert(reel.ahead, 1, { sheet[1], CHEST_ART .. chest.key .. sheet[2] })
            end
        end
        card.open.onClick = function() openChest(chestOf(chest.key)) end
        card.odds:setText(say('Ver chances', 'See the odds'))
        card.odds.onClick = function()
            oddsOf = chest.key
            showChestView('odds')
        end
    end

    -- the line under the cards: one thing, the one that matters now
    local pending = shopState().chestPending
    local simple = chestOf('simple')
    local foot = p.foot
    local held = simple.have
    for _, entry in ipairs(CHESTS) do
        held = held + chestOf(entry[1]).have
    end
    foot.icon:setVisible(false)
    foot.go:setVisible(false)
    foot.text:setText('')
    if pending then
        -- a prize a full backpack left waiting: it comes before another chest
        foot.text:setText(say('Mochila cheia. Guardado: ', 'Backpack full. Kept: ') .. latin1(tostring(pending)))
        foot.text:setColor(RISKY)
        foot.go:setText(say('Receber', 'Collect'))
        foot.go:setVisible(true)
        foot.go.onClick = function() modules.game_hunttasks.takeChestPrize() end
    elseif c.fight then
        foot.text:setText(say('O baú era um Mímico! Vença em %s.', 'The chest was a Mimic! Beat it in %s.'):format(clock(left(c.fight.left))))
        foot.text:setColor(LOCKED)
    elseif simple.have > 0 then
        foot.icon:setVisible(true)
        foot.text:setText(simple.name .. (simple.have > 1 and ' x' .. simple.have or ''))
        foot.text:setColor(BRIGHT)
        foot.go:setText(say('Abrir', 'Open'))
        foot.go:setVisible(true)
        foot.go.onClick = function() openChest(chestOf('simple')) end
    elseif held > 0 and not c.shelter then
        foot.text:setText(say('Fora da PZ, %d%% dos baús viram monstro.', 'Outside a PZ, %d%% of chests turn into a monster.'):format(c.mimic or 0))
        foot.text:setColor(RISKY)
    end
    foot.text:setMarginLeft(foot.icon:isVisible() and 44 or 4)
    foot.free:setText(say('Baús grátis', 'Free chests'))
    foot.free:setVisible(#(c.ahead or {}) > 0)
    foot.free.onClick = function() showChestView('free') end
end

local function renderChestOdds(p)
    local chest, box = chestOf(oddsOf), p.odds
    box.art:setImageSource(ART .. chest.key .. '56')
    box.name:setText(chest.name)
    -- (only the earned ones have it; the shop's never do)
    local c = state.chests
    box.luck:setText(chest.have > 0 and say('Dos que você ganhou, %d%% só têm gold. Fora da PZ, %d%% viram monstro.',
        'Of the ones you earned, %d%% only hold gold. Outside a PZ, %d%% turn into a monster.'):format(c.dud or 0, c.mimic or 0) or '')
    box.list:destroyChildren()
    for _, prize in ipairs(chest.prizes) do
        local row = g_ui.createWidget('MythosOddsRow', box.list)
        fillPrize(row.cell, prize)
        row.name:setText(prizeName(prize))
        row.name:setColor(PrizeReel.tierColor(prize.tier))
        row.chance:setText(chanceText(prize.chance))
    end
end

local function renderChestStage(p)
    local stage, chest, result = p.stage, chestOf(reel.key or 'wood'), reel.result
    if reel.lid then
        -- (the window closed and opened again meanwhile)
        startLife(reel.lid.open and REST_MS or LID_MS)
    end
    stage.name:setText(result and '' or chest.name)
    local label, grade = '', ''
    if result then
        -- (the server writes the grade after an item's name: "battle hammer (Rarus)")
        label = prizeName(result.prize)
        local base, tier = label:match('^(.-) %((%a+)%)$')
        if base then
            label, grade = base:gsub('^%l', string.upper), tier
        end
    end
    local color = result and (result.prize.dud and RISKY or PrizeReel.tierColor(result.prize.tier)) or TEXT
    stage.prize:setText(label)
    stage.prize:setColor(color)
    stage.grade:setText(result and grade or skipWords())
    stage.grade:setColor(result and color or DIM)
    -- (the Baú Simples is never sold: with none left there is no other)
    stage.again:setVisible(result ~= nil and (chest.have > 0 or chest.offer ~= nil))
    stage.back:setVisible(result ~= nil)
    stage.roulette:setVisible(grade ~= '' and canGo('roleta'))
    if not result then
        return
    end
    local text, enabled = chestButton(chest)
    if enabled then
        text = chest.have > 0 and say('Abrir outro', 'Open another')
            or say('Abrir outro por %s', 'Open another for %s'):format(formatNumber(chest.offer.price))
    end
    stage.again:setText(text)
    stage.again:setEnabled(enabled)
    stage.again.onClick = function() openChest(chestOf(chest.key)) end
    stage.back:setText(say('Voltar', 'Back'))
    stage.back.onClick = function()
        if not doubled(reel.shownAt) then
            showChestView('cards')
        end
    end
    stage.roulette:setText(say('Roleta de Raridade', 'Rarity Roulette'))
    stage.roulette.onClick = function()
        if not doubled(reel.shownAt) then
            openTarget('roleta')
        end
    end
end

local function aheadRow(parent, line, tiers)
    local row = g_ui.createWidget('MythosAheadRow', parent)
    local tierView = line.tier and tiers[line.tier]
    row.chest:setImageSource(ART .. (tierView and tierView.key or 'simple') .. '32')
    row.chest:setOpacity(tierView and 1 or 0.35)
    row.title:setText(tr(line.title or ''))
    row.text:setText(tr(line.text or ''))
    row.text:setColor(line.done and READY or TEXT)
    local tip = line.tip or ''
    if tierView then
        tip = (tip ~= '' and (tip .. '\n') or '') .. 'Dá: ' .. tierView.name
    end
    row:setTooltip(tr(tip))
    local steps = line.steps or {}
    if line.need and #steps <= 4 then
        setMeter(row.meter, 140, line.have, line.need, '', line.done and '#4f9e36' or nil)
    else
        row.meter:setVisible(false)
    end
    if line.days then
        -- the first week's seven days take the room of the meter too
        row.steps:setWidth(7 * 47)
        row.title:setWidth(210)
        row.text:setWidth(210)
    end
    for _, step in ipairs(steps) do
        local box = g_ui.createWidget('MythosAheadStep', row.steps)
        local stepTier = step.tier and tiers[step.tier]
        if stepTier then
            box.icon:setSize({ width = 16, height = 16 })
            box.icon:setImageSource(ART .. stepTier.key .. '16')
            box.icon:setVisible(true)
            box.item:setVisible(false)
        elseif step.item or step.icon then
            setPicture(box, step)
        elseif step.kind then
            -- a goal of the day's contract: its picture on Hoje, and room
            -- for the door's name ("Desafiar")
            setPicture(box, goalPicture(step.kind))
            box:setWidth(50)
        else
            box.item:setVisible(false)
        end
        box.label:setText(tr(step.now or step.label or ''))
        if step.done then
            box:setOn(true)
            box.label:setColor(READY)
            box.item:setOpacity(0.5)
            if stepTier then
                box.icon:setOpacity(0.5)
            end
        elseif step.now then
            box.label:setColor(step.now == 'hoje' and RISKY or BRIGHT)
        end
        box:setTooltip(tr((step.tip or step.label or '') .. (step.done and '\n(feito)' or '')))
    end
    return row
end

local function renderChestFree(p)
    local c, byKey = state.chests, {}
    for _, view in ipairs(c.tiers or {}) do
        byKey[view.key] = view
    end
    p.free.list:destroyChildren()
    for _, line in ipairs(c.ahead or {}) do
        aheadRow(p.free.list, line, byKey)
    end
end

renderChests = function()
    local p = window.chestsPage
    if not state.chests or (reel.strip and reel.strip:isRolling()) then
        -- (drawn again when the strip stops)
        return
    end
    local ahead = state.chests.ahead or {}
    if chestView == 'free' and #ahead == 0 then
        chestView = 'cards'
    end
    p.cards:setVisible(chestView == 'cards')
    p.foot:setVisible(chestView == 'cards')
    p.odds:setVisible(chestView == 'odds')
    p.free:setVisible(chestView == 'free')
    p.stage:setVisible(chestView == 'stage')
    if chestView == 'odds' then
        renderChestOdds(p)
    elseif chestView == 'free' then
        renderChestFree(p)
    elseif chestView == 'stage' then
        renderChestStage(p)
    else
        renderChestCards(p)
    end
end

function showFreeChests()
    if not chestBusy() then
        showChestView('free')
    end
end

-- the page's parts that are made once
local function makeChests()
    local p = window.chestsPage
    for _, entry in ipairs(CHESTS) do
        local card, picture = g_ui.createWidget('MythosChestCard', p.cards), CHEST_ART .. entry[1]
        card.art:setImageSource(picture)
        table.insert(reel.ahead, { card.art.glint, picture .. '_glint' })
        table.insert(reel.ahead, { card.art.nextGlint, picture .. '_glint' })
        -- (wood has no stone)
        if entry[1] ~= 'wood' then
            card.art.glow:setImageSource(picture .. '_glow')
            card.art.glow:setVisible(true)
        end
        -- the mouse on a chest wakes its glint (not twice in a row)
        card.onHoverChange = function(_, hovered)
            local wait = (card.glintAt or 0) - g_clock.millis()
            if hovered and wait > 0 and wait < GLINT.every - 3000 then
                card.glintAt = g_clock.millis()
            end
        end
        for _ = 1, CHEST_BEST do
            g_ui.createWidget('MythosPrizeCell', card.best)
        end
    end
    for _, box in ipairs({ p.odds, p.free }) do
        box.back:setText(say('Voltar', 'Back'))
        box.back.onClick = function() showChestView('cards') end
    end
    p.free.name:setText(say('O que dá os próximos baús', 'What gives the next chests'))
    reel.strip = PrizeReel.create({
        box = p.stage.reel,
        strip = p.stage.reel.strip,
        marker = p.stage.reel.marker,
        cellStyle = 'MythosReelCell',
        cell = 76,
        frameMs = 16,
        iconImage = prizeImage,
        onFinish = onReelFinish,
    })
    p.stage.onClick = function()
        if not doubled(reel.openedAt) then
            skipReel()
        end
    end
    for _, key in ipairs({ 'Space', 'Enter', 'Escape' }) do
        g_keyboard.bindKeyDown(key, skipKey, window)
    end
    connect(window, { onFocusChange = function()
        if chestView == 'stage' and chestBusy() then
            p.stage.grade:setText(skipWords())
        end
    end })
end

---The Hunt Points or the shop's chests changed (game_hunttasks).
function onShopState()
    if window and window:isVisible() and page == 'chests' and state then
        fillWallet()
        renderChests()
    end
end

-- what a place says right now, as facts (gamelib/facts.lua), or nil: only
-- what the client already has, nothing is asked for it
local function stateOf(target)
    local bar = modules.game_brevespanel
    local function badge(id)
        return bar and bar.getFeatureState and bar.getFeatureState(id)
    end
    local tasks = modules.game_hunttasks
    local ts = tasks and tasks.getState and tasks.getState()
    if target == 'tasks' and ts then
        local daily = ts.daily
        if daily and not daily.done and (daily.need or 0) > 0 then
            return { { 'kills', string.format('%s / %s', formatNumber(daily.kills or 0), formatNumber(daily.need)) } }
        end
        return (ts.dailyLimit or 0) > 0 and { { 'done', string.format('%d / %d', ts.dailyCount or 0, ts.dailyLimit), off = (ts.dailyCount or 0) == 0 } } or nil
    elseif target == 'trail' and ts and ts.trail then
        local all = #(ts.trail.steps or {})
        return all > 0 and { { 'done', string.format('%d / %d', ts.trail.finished and all or (ts.trail.index or 1) - 1, all), off = (ts.trail.index or 1) <= 1 } } or nil
    elseif target == 'ranking' then
        local ranking = modules.game_taskranking
        local me = ranking and ranking.recentStanding and ranking.recentStanding()
        return me and { { 'star', '#' .. me.pos } } or nil
    elseif target == 'bosses' or target == 'quests' then
        local b = badge(target)
        return b and { { target == 'bosses' and 'boss' or 'done', b.text, color = READY } } or nil
    elseif target == 'warroom' then
        local b = badge(target)
        return b and { { 'time', b.text, color = b.color } } or nil
    elseif target == 'shop' then
        return ts and tonumber(ts.points) and { { 'points', formatNumber(ts.points) } } or nil
    elseif target == 'market' then
        local b = badge('rarity')
        return b and { { 'star', b.text, color = READY } } or nil
    elseif target == 'trama' then
        local b = badge(target)
        return b and { { 'level', b.text, color = READY } } or nil
    elseif target == 'feats' and state then
        local have, all = 0, 0
        for _, trophy in ipairs(state.trophies or {}) do
            have, all = have + (trophy.owned or 0), all + 3
        end
        return all > 0 and { { 'star', string.format('%d / %d', have, all), off = have == 0 } } or nil
    end
end

local RENDER = { today = renderToday, chests = function() renderChests() end, feats = renderFeats, maestria = renderMaestria, season = renderSeason }

local function layoutNavigation()
    local narrow = rootWidget and rootWidget:getWidth() < 830
    local width = narrow and 44 or 144
    if window:getWidth() ~= 636 + width then window:setWidth(636 + width) end
    window.pages:setWidth(width)
    local heading
    for _, entry in ipairs(PAGES) do
        local tab = window.pages:getChildById('page_' .. entry.id)
        if tab then
            local title = say(entry.text)
            tab:setWidth(width)
            tab:setText(narrow and '' or title)
            tab:setTooltip(title)
            tab:setChecked(entry.id == page)
            tab:setVisible(not entry.section or not state or state[entry.section] ~= nil)
            if entry.id == 'wiki' then tab:setEnabled(canGo('wiki')) end
        end
        if page == entry.id then heading = entry.text end
    end
    window.heading.name:setText(say(heading or 'Mythos'))
    window.heading.back:setVisible(false)
end

render = function()
    if not window or not window:isVisible() then
        return
    end
    -- (the title is the page's name, as the bar calls it)
    for _, entry in ipairs(PAGES) do
        if entry.id == page then
            window:setText(say(entry.text))
        end
    end
    layoutNavigation()
    fillWallet()
    local scroll = window.listScroll:getValue()
    window.list:destroyChildren()
    -- (the list of what waits is made once and stays: updateWaiting)
    for _, child in ipairs(window.today:getChildren()) do
        if child ~= window.today.waiting and child ~= window.today.scene and child ~= window.today.currentTask then
            child:destroy()
        end
    end
    -- Hoje and Baús are panels of their own; the other pages are a list
    local cards = page == 'today' and state ~= nil
    local chests = page == 'chests' and state ~= nil and state.chests ~= nil
    -- one height for every page: the menu never moves under the mouse
    window:setHeight(math.max(BASE_HEIGHT, cards and todayHeight() or 0))
    window.destinations:setVisible(false)
    window.today:setVisible(cards)
    window.chestsPage:setVisible(chests)
    window.list:setVisible(not cards and not chests)
    window.listScroll:setVisible(not cards and not chests)
    rowCount = 0
    if not state or (page == 'chests' and not chests) then
        note('Carregando...', 1)
        return
    end
    RENDER[page]()
    -- (the list was rebuilt: back to where the player was reading)
    scheduleEvent(function()
        if window and window:isVisible() then
            window.listScroll:setValue(math.min(scroll, window.listScroll:getMaximum()))
        end
    end, 1)
end

function openPage(id)
    if RENDER[id] then
        if page == 'chests' and id ~= 'chests' then finishReel() end
        -- (the page opens on its cards; what is being asked keeps the stage)
        if not chestBusy() then chestView, reel.prizes = 'cards', {} end
        page = id
        if window and window:isVisible() then
            window.listScroll:setValue(0)
            setOn(true)
            render()
            send({ action = 'state' })
        end
    end
end

-- ------------------------------------------------------------------ the bar's rows and the tracker

updateRows = function()
    local panel = modules.game_brevespanel
    if not panel or not panel.setFeatureState then
        return
    end
    -- what expires or waits (classes 1 and 2) before the contract; the
    -- tooltip names the first three
    local count, urgent, titles = waitCount()
    if count > 0 then
        local lines = { count == 1 and say('1 coisa te espera:', '1 thing waits for you:')
            or say(string.format('%d coisas te esperam:', count), string.format('%d things wait for you:', count)) }
        for index = 1, math.min(3, #titles) do
            lines[#lines + 1] = '  ' .. titles[index]
        end
        if count > 3 then
            lines[#lines + 1] = '  ' .. say(string.format('e mais %d', count - 3), string.format('and %d more', count - 3))
        end
        panel.setFeatureState('mythos', tostring(count), urgent and LOCKED or READY, table.concat(lines, '\n'))
        return
    end
    local contract = (state and state.tracker and state.tracker.contract) or (trackerData and trackerData.contract)
    if trackerData and trackerData.contract then
        contract = trackerData.contract
    end
    local chests = (trackerData and trackerData.chests) or (state and state.tracker and state.tracker.chests) or 0
    if contract and (contract.total or 0) > 0 then
        if contract.closed and chests > 0 then
            -- the day is done and chests wait on the Baús page
            panel.setFeatureState('mythos', chests == 1 and tr('1 baú') or tr(string.format('%d baús', chests)), READY)
        elseif contract.closed then
            panel.setFeatureState('mythos', 'OK', READY)
        else
            panel.setFeatureState('mythos', string.format('%d/%d', contract.done or 0, contract.total), (contract.done or 0) > 0 and RISKY or nil)
        end
    else
        -- nothing waits and no contract (off since 2026-12-07, the owner:
        -- "o contrato só complica"): no badge, never "0/3"
        panel.setFeatureState('mythos', nil)
    end
end

---For the bar (game_brevespanel): the day's contract and the chests that
---wait, { done, total, closed, chests }, or nil before the server said.
function summary()
    local data = trackerData or (state and state.tracker)
    if not data then
        return nil
    end
    local contract = data.contract or {}
    return { done = contract.done or 0, total = contract.total or 0, closed = contract.closed or false, chests = data.chests or 0 }
end

local function trackerOn()
    return g_settings.getBoolean('mythos_tracker', true)
end

-- the contract's line under the task, on the "what I'm doing" card
-- (game_hunttasks: setTrackerLine; one card since 2026-12-07, the HUD kit)
local function setTrackerLine(text, color)
    local tasks = modules.game_hunttasks
    if tasks and tasks.setTrackerLine then
        tasks.setTrackerLine('mythos', text, color)
    end
end

local function hideTracker()
    setTrackerLine(nil)
end

-- the footer's switch of the box over the map: only while there is a
-- contract to track (the box shows nothing else)
local function placeTrackerButton()
    local contract = trackerData and trackerData.contract
    if window then
        window.tracker:setVisible(contract ~= nil and (contract.total or 0) > 0)
    end
end

local function renderTracker()
    placeTrackerButton()
    local data = trackerData
    if not trackerOn() or not data or not g_game.isOnline() then
        hideTracker()
        return
    end
    -- one line: the day's count (its goals are on the Hoje page)
    local contract = data.contract
    if not contract or (contract.total or 0) <= 0 or contract.closed then
        hideTracker()
        return
    end
    local done, total = contract.done or 0, contract.total
    setTrackerLine(say(string.format('Contrato do dia: %d de %d', done, total), string.format('Daily contract: %d of %d', done, total)), done >= total and READY or '#a0a0a0')
end

function toggleTracker()
    g_settings.set('mythos_tracker', not trackerOn())
    if window then
        window.tracker:setText(tr(trackerOn() and 'Rastreador na tela: ligado' or 'Rastreador na tela: desligado'))
    end
    renderTracker()
end

-- ------------------------------------------------------------------ the server

local function showMessage(text, ok)
    if not window then
        return
    end
    window.message:setText(text and tr(text) or '')
    window.message:setColor(ok == false and LOCKED or READY)
    if messageEvent then
        removeEvent(messageEvent)
    end
    messageEvent = scheduleEvent(function()
        messageEvent = nil
        if window then
            window.message:setText('')
        end
    end, 9000)
end

local handlers = {}

function handlers.state(data)
    state = stripContract(data)
    receivedAt = os.time()
    if data.tracker then
        trackerData = data.tracker
        renderTracker()
        receivePending(data.tracker.pending)
    end
    updateRows()
    render()
end

function handlers.message(data)
    showMessage(data.text, data.ok)
    if reel.asking and not data.ok then
        -- the chest did not open (a Mímico, a refusal)
        chestRefused()
    end
    if data.ok and MythosSound and MythosSound.play then
        MythosSound.play('plain', 0.6)
    end
end

handlers.chestResult = onChestResult

function handlers.tracker(data)
    trackerData = stripContract(data)
    renderTracker()
    receivePending(data.pending)
    updateRows()
end

function handlers.toast(data)
    local panel = modules.game_brevespanel
    local text = data.title or ''
    if data.text and data.text ~= '' then
        text = text .. '\n' .. data.text
    end
    if panel and panel.notify then
        panel.notify('mythos', tr(text), tr('Abrir'), function()
            show()
            if data.kind == 'chest' or data.kind == 'mimic' or data.kind == 'level' or data.kind == 'presence' or data.kind == 'welcome' then
                openPage('chests')
            elseif data.kind == 'seal' or data.kind == 'trophy' then
                openPage('feats')
            elseif data.kind == 'maestria' or data.kind == 'season' then
                openPage(data.kind)
            else
                openPage('today')
            end
        end)
    end
    if MythosSound and MythosSound.event then
        MythosSound.event((data.kind == 'trophy' or data.kind == 'vault' or data.kind == 'welcome' or data.kind == 'mimic') and 'win' or 'plain')
    end
    -- what was earned changed what the window shows
    if window and window:isVisible() then
        send({ action = 'state' })
    end
end

local function onOpcode(protocol, opcode, data)
    local handler = type(data) == 'table' and handlers[data.action]
    if handler then
        handler(data)
    end
end

-- the countdowns of the page and the minutes online: once a second would
-- rebuild the list for nothing, every 30 s is what they need; the Baús page
-- every 5 s (whether the character stands in a protection zone is said
-- before its button)
local ticks = 0
local seconds = 0

local function tick()
    -- A precise task clock on Hoje. Other page refreshes and server
    -- requests keep their original 5 and 30 second intervals.
    seconds = (seconds + 1) % 5
    if seconds ~= 0 then
        if page == 'today' and window and window:isVisible() and state and not state.contract then
            local row = window.today.currentTask
            if row:isVisible() then
                local target = activeTask()
                local tasks = modules.game_hunttasks
                if target and tasks and tasks.taskPace then
                    row.pace:setText(tasks.taskPace(target == 'trail' and 'trail' or 'daily'))
                end
            end
        end
        return
    end
    ticks = ticks + 1
    if window and window:isVisible() and rootWidget then
        local width = rootWidget:getWidth() < 830 and 680 or 780
        if window:getWidth() ~= width then layoutNavigation() end
    end
    if window and window:isVisible() and state and not chestBusy() and (page == 'chests' or ticks % 6 == 0) then
        send({ action = 'state' })
    end
    -- the countdowns of the list, in place
    if page == 'today' and window and window:isVisible() and state then
        refreshWaiting()
        if not state.contract then updateStanding() end
        updateTask()
        local height = math.max(BASE_HEIGHT, todayHeight())
        if window:getHeight() ~= height then window:setHeight(height) end
        fillWallet()
    end
end

-- ------------------------------------------------------------------ QA

-- The server's rows (scripts/mythos/pending.lua) with their longest texts
-- (it cuts title, sub and btn to 40, 70 and 10 characters), for
-- demoPending. `left`: seconds to the loss.
local DEMO_ROWS = {
    { id = 'streak', class = 1, left = 5400, icon = { item = 19132 }, go = 'tasks',
      title = { '4 dias seguidos de task livre', '4 days in a row of free task' },
      sub = { 'Uma task livre hoje mantém o bônus de +5 Hunt Points', 'One free task today keeps the bonus of +5 Hunt Points' },
      btn = { 'Caçar', 'Hunt' } },
    { id = 'taskboss:free', class = 1, left = 8040, icon = { pic = 'bosses' }, go = 'taskboss',
      title = { 'Boss da task: Grand Master Oberon', 'Task boss: Grand Master Oberon' },
      sub = { 'Restam 3 de 3 tentativas · Frost Dragon Hatchling no Difícil', '3 of 3 tries left · Frost Dragon Hatchling on Hard' },
      btn = { 'Enfrentar', 'Fight' } },
    { id = 'taskboss:linked', class = 1, left = 30000, icon = { pic = 'bosses' }, go = 'taskboss',
      title = { 'Boss da task: Morgaroth', 'Task boss: Morgaroth' },
      sub = { 'Restam 2 de 3 tentativas · Undead Dragon no Insano', '2 of 3 tries left · Undead Dragon on Insane' },
      btn = { 'Enfrentar', 'Fight' } },
    { id = 'season', class = 1, left = 191000, icon = { item = 3043 }, go = 'season',
      title = { '12 prêmios da temporada para pegar', '12 season prizes to claim' },
      sub = { '7 da linha livre e 5 da linha VIP; a temporada vira em 2 dias', '7 of the free line and 5 of the VIP line; the season turns in 2 days' },
      btn = { 'Pegar', 'Claim' } },
    { id = 'chests', class = 2, icon = { item = 24875 }, go = 'chests',
      title = { '14 baús para abrir', '14 chests to open' },
      sub = { '2 de Ouro, 4 de Prata, 7 de Madeira, 1 Simples', '2 Golden, 4 Silver, 7 Wooden, 1 Simple' },
      btn = { 'Abrir', 'Open' } },
    { id = 'chestprize', class = 2, icon = { item = 2478 }, go = 'shop',
      title = { 'Prêmio de baú guardado', 'Chest prize kept for you' },
      sub = { 'Faltou espaço: Bag of Mythical, 2 poções de XP e 1 exercise weapon', 'No room left: Bag of Mythical, 2 XP potions and 1 exercise weapon' },
      btn = { 'Receber', 'Collect' } },
    { id = 'points', class = 3, icon = { item = 22721 }, go = 'shop',
      title = { '3.281 Hunt Points', '3,281 Hunt Points' },
      sub = { 'Dá para um Baú de Ouro (600 Hunt Points)', 'Enough for a Golden Chest (600 Hunt Points)' },
      btn = { 'Loja', 'Shop' } },
    { id = 'roleta', class = 3, icon = { item = 37110 }, go = 'roleta',
      title = { '10.186 Rarity XP', '10,186 Rarity XP' },
      sub = { 'Dá para refazer Mythicus Magic Plate Armor na Roleta de Raridade', 'Enough to reroll Mythicus Magic Plate Armor in the Rarity Roulette' },
      btn = { 'Refazer', 'Reroll' } },
}

---Local QA only (like game_reveal's demo): the list as if the server sent
---`n` rows of DEMO_ROWS (0: the empty list; false: no `pending`, an older
---server; nil: back to the server's own; a table: that `pending` as sent).
---opts.first: the first row's seconds left (a row under 1 hour);
---opts.lang: 'pt' or 'en' for the rows and the list's own words;
---opts.contract: false drops the contract and the vault (the server's switch off);
---opts.due: the first `due` rows that expire are put under 1 hour (the warning).
function demoPending(n, opts)
    opts = opts or {}
    langOverride = opts.lang
    demoNoContract = opts.contract == false
    stripContract(state)
    stripContract(trackerData)
    renderTracker()
    pendingKey = nil
    if n == nil or n == false then
        demo = n
        receivePending(trackerData and trackerData.pending)
    elseif type(n) == 'table' then
        -- (a server's push, its `now` moved to this moment)
        local shift = os.time() - (tonumber(n.now) or os.time())
        local rows = {}
        for index, row in ipairs(n.rows or {}) do
            local copy = {}
            for key, value in pairs(row) do
                copy[key] = value
            end
            if copy['until'] then
                copy['until'] = copy['until'] + shift
            end
            rows[index] = copy
        end
        demo = { now = os.time(), rows = rows }
        receivePending(demo)
    else
        local now = os.time()
        local rows = {}
        for index = 1, math.min(n, #DEMO_ROWS) do
            local row = {}
            for key, value in pairs(DEMO_ROWS[index]) do
                row[key] = value
            end
            if row.left then
                row['until'] = now + ((index == 1 and opts.first) or (index <= (opts.due or 0) and 1500 + index * 300) or row.left)
            end
            row.left = nil
            rows[index] = row
        end
        demo = { now = now, rows = rows }
        receivePending(demo)
    end
    updateRows()
    render()
    if not demoNoContract then
        -- (a contract dropped by an earlier call comes back with the state)
        send({ action = 'state' })
    end
    return #waitList()
end

-- ------------------------------------------------------------------ window

setOn = function(on)
    if panelButton then
        panelButton:setOn(on)
    end
end

function show()
    if not window then
        return
    end
    layoutNavigation()
    -- (Baús opens on its three chests, not on the odds read last time)
    if not window:isVisible() and not chestBusy() then
        chestView, reel.result = 'cards', nil
    end
    window:show()
    window:raise()
    window:focus()
    setOn(true)
    if not tickEvent then
        seconds = 0
        tickEvent = cycleEvent(tick, 1000)
    end
    render()
    send({ action = 'state' })
end

function hide()
    if not window then
        return
    end
    -- (a strip that slides stops: its prize is given now)
    finishReel()
    window:hide()
    setOn(false)
    if tickEvent then
        removeEvent(tickEvent)
        tickEvent = nil
    end
end

---Escape closes the window, but not with the press that went to a chest's
---prize: that one stays to be read (skipKey).
function onEscape()
    if not reel.spent then
        hide()
    end
end

function toggle()
    if window and window:isVisible() and page == 'today' then
        hide()
    else
        -- The Today door is also the way back from a reward or mastery page.
        page = 'today'
        show()
    end
end

local function onGameStart()
    state, trackerData = nil, nil
    if modules.game_brevespanel then
        if not panelButton then
            panelButton = modules.game_brevespanel.addFeature('mythos', toggle)
            modules.game_brevespanel.addFeature('chests', mythosPage('chests'))
            modules.game_brevespanel.addFeature('maestria', mythosPage('maestria'))
        end
    end
    -- the contract's lines and the row's badge, without the window: a
    -- moment after the login, spread among the players of a server start
    scheduleEvent(function()
        if g_game.isOnline() and not state then
            send({ action = 'state' })
        end
    end, g_game.spreadDelay and g_game.spreadDelay(3000, 7000) or 3000)
end

local function onGameEnd()
    hide()
    endAsk()
    reel.result, reel.lid, reel.prizes, chestView = nil, nil, {}, 'cards'
    hideTracker()
    state, trackerData = nil, nil
    if warnEvent then
        removeEvent(warnEvent)
        warnEvent = nil
    end
    pending, pendingAt = nil, nil
    updateWaiting()
end

function init()
    window = g_ui.displayUI('mythos')
    window:hide()
    window:setText('Mythos')
    window.heading.points.onClick = function() openTarget('shop') end
    makeChests()
    for _, entry in ipairs(PAGES) do
        local tab = g_ui.createWidget('MythosPage', window.pages)
        tab:setId('page_' .. entry.id)
        tab.art:setImageSource(ART .. entry.art .. '32')
        tab.onClick = function()
            if entry.id == 'wiki' then
                openTarget('wiki')
                return
            end
            openPage(entry.id)
        end
    end
    window.tracker:setText(tr(trackerOn() and 'Rastreador na tela: ligado' or 'Rastreador na tela: desligado'))
    -- (shown once the server sends a contract to track: placeTrackerButton)
    window.tracker:setVisible(false)
    ProtocolGame.registerExtendedJSONOpcode(OPCODE, onOpcode)
    connect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
    if g_game.isOnline() then
        onGameStart()
    end
end

function terminate()
    disconnect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
    ProtocolGame.unregisterExtendedJSONOpcode(OPCODE)
    if tickEvent then
        removeEvent(tickEvent)
    end
    if messageEvent then
        removeEvent(messageEvent)
    end
    if warnEvent then
        removeEvent(warnEvent)
    end
    tickEvent, messageEvent, warnEvent = nil, nil, nil
    hideTracker()
    if panelButton then
        panelButton:destroy()
    end
    panelButton = nil
    endAsk()
    stopLife()
    if reel.strip then
        reel.strip:destroy()
        reel.strip = nil
    end
    if window then
        window:destroy()
        window = nil
    end
end
