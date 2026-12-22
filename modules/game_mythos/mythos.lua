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

local window, panelButton, maestriaButton, setOn
local state, receivedAt
local page = 'today'
local tickEvent, messageEvent
local trackerData
-- what waits for the player (the tracker's `pending`, Phase 2): the server's
-- table and the os.time() it came at; nil with a server that does not send it
local pending, pendingAt

local ART = '/images/mythos/atlas/'
local PAGES = {
    { id = 'today', art = 'compass', text = { 'Hoje', 'Today' } },
    { id = 'hunt', art = 'dragon', text = { 'Caçar', 'Hunt' } },
    { id = 'challenge', art = 'demon', text = { 'Desafios', 'Challenges' } },
    { id = 'arsenal', art = 'forge', text = { 'Arsenal', 'Equipment' } },
    { id = 'chests', art = 'gold', text = { 'Baús', 'Chests' } },
    { id = 'character', art = 'book', text = { 'Personagem', 'Character' } },
    { id = 'wiki', art = 'scroll', text = { 'Wiki', 'Wiki' } },
}
local INNER = { season = { 'Temporada', 'Season' }, feats = { 'Conquistas', 'Achievements' },
    maestria = { 'Maestria', 'Mastery' } }

-- Presentation only. Every destination reuses the feature's own controller.
local DIRECTORY = {
    hunt = {
        { 'rates', 'portal', 'Hunts', 'Hunts', 'Compare XP e loot e escolha o TP da hunt.', 'Compare XP and loot and choose a teleport.', 'Ver hunts', 'Find hunts' },
        { 'tasks', 'scroll', 'Task livre', 'Free task', 'Escolha o monstro e a dificuldade para ganhar Hunt Points.', 'Pick a monster and a difficulty to earn Hunt Points.', 'Escolher task', 'Select task' },
        { 'trail', 'dragon', 'Linked Tasks', 'Linked Tasks', 'Siga a sequência de monstros. Ganhe um bônus a cada 5 etapas.', 'Follow the monster chain. Earn a bonus every 5 steps.', 'Ver etapas', 'View stages' },
        { 'ranking', 'trophy', 'Ranking', 'Ranking', 'Confira a disputa da semana e os recordes por monstro.', 'Check weekly standings and records by monster.', 'Ver ranking', 'View ranking' },
        { 'board', 'banner', 'Ranking de caça', 'Hunt leaderboard', 'Compare a XP e as kills das hunts.', 'Compare XP and kills.', 'Ver ranking', 'View ranking' },
    },
    challenge = {
        { 'bosses', 'demon', 'Bosses', 'Bosses', 'Confira o level, o tempo de espera e as dificuldades.', 'Check levels, cooldowns and difficulties.', 'Ver bosses', 'View bosses' },
        { 'quests', 'scroll', 'Quests', 'Quests', 'Veja quais quests estão disponíveis e o que elas dão.', 'See available quests and their rewards.', 'Ver quests', 'View quests' },
        { 'warroom', 'banner', 'Eventos', 'Events', 'Veja o próximo evento e as salas abertas.', 'Check the next event and open rooms.', 'Ver eventos', 'View events' },
    },
    arsenal = {
        { 'totals', 'crystal', 'Meus bônus', 'My bonuses', 'Confira o que cada bônus do seu set faz.', 'See how your equipped bonuses add up.', 'Ver bônus', 'View bonuses' },
        { 'roleta', 'wheel', 'Roleta de bônus', 'Bonus roulette', 'Gaste Rarity XP para trocar os bônus de um item raro.', 'Spend Rarity XP to reroll a rare item.', 'Escolher item', 'Choose item' },
        { 'upgrade', 'forge', 'Upgrade', 'Upgrade', 'Veja o custo e o risco de subir a raridade do item.', 'Check the cost and risk of raising item rarity.', 'Ver chances', 'Check odds' },
        { 'market', 'purse', 'Mercado de raros', 'Rarity market', 'Compre e venda itens raros por gold.', 'Trade rare items for gold.', 'Ver ofertas', 'View offers' },
        { 'shop', 'gold', 'Loja de Hunt Points', 'Hunt Points shop', 'Troque pontos de tasks e bosses por baús e itens.', 'Spend task and boss points on chests and items.', 'Ver loja', 'View shop' },
    },
    character = {
        { 'trama', 'book', 'Opus', 'Opus', 'Distribua pontos e conecte os seis nós de uma célula.', 'Spend points and connect the six nodes around a cell.', 'Montar build', 'Plan build' },
        { 'maestria', 'laurel', 'Maestria', 'Mastery', 'Use gold para desbloquear bônus permanentes.', 'Unlock permanent bonuses with gold.', 'Ver bônus', 'View bonuses' },
        { 'season', 'banner', 'Temporada', 'Season', 'Acompanhe seu progresso e resgate os prêmios disponíveis.', 'Track progress and claim available prizes.', 'Ver prêmios', 'View rewards' },
        { 'feats', 'trophy', 'Conquistas', 'Achievements', 'Confira seus troféus e o que falta para o próximo.', 'See trophies and your next milestone.', 'Ver troféus', 'View trophies' },
    },
}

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

local ICONS = '/game_brevespanel/images/'
-- a goal's picture and where a click on its card goes (a row of the bar)
-- a goal's picture is an item at its own size (the bar's 16 px icons doubled
-- looked pixelated): a task's parchment, a skull for the kills, the exalted
-- core of the rares, a demon trophy for a boss, the Hunt Points' gold token
local GOAL_ITEM = { task = 19132, hardtask = 19132, kills = 3114, rare = 37110, boss = 7393, hardboss = 7393, grow = 22721 }
local GOAL_ROW = { task = 'trail', hardtask = 'trail', kills = 'rates', rare = 'rates', boss = 'bosses', hardboss = 'bosses', grow = 'bonus' }
local CHEST_ITEM = 2478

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
    rarity = { item = 37110 }, -- exalted core: the chests' Rarity XP already
    taskshop = { item = 22721 }, -- gold token: Hunt Points
    rates = { image = '/images/game/prey/prey_select' }, -- Prey Wildcards
}

-- a picture in a cell that holds an item and an icon (`cell.item`,
-- `cell.icon`): `view` = { item } or { icon = one of ICON_ART's keys }
local function setPicture(cell, view)
    view = view or {}
    local art = (view.item or view.image) and view or ICON_ART[view.icon or 'taskshop'] or ICON_ART.taskshop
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
    if taken >= total then
        status, color = 'semana completa!', READY
    elseif w.today then
        status, color = 'amanhã: ' .. (nextDay and nextDay.text or ''), TEXT
    elseif (w.level or 0) < (w.minLevel or 0) then
        status, color = string.format('conta a partir do level %d', w.minLevel), DIM
    else
        status, color = 'jogue 30 min hoje: ' .. (nextDay and nextDay.text or ''), RISKY
    end
    local row = g_ui.createWidget('MythosLinkRow', holder())
    row.name:setText(tr(string.format('Primeira semana: dia %d de %d', math.min(total, taken + (w.today and 0 or 1)), total)))
    row.value:setText(tr(status))
    row.value:setColor(color)
    row:setTooltip(tr(string.format('Cada dia que você joga 30 minutos (level %d ou mais) paga um prêmio, um dia por vez.\nNão precisa ser seguido. Uma vez por personagem.\nClique para ver os sete dias.', w.minLevel or 20)))
    row.onClick = function() openPage('chests') end
end

-- the height of Hoje: the window is shorter there than on the pages that
-- scroll, as tall as what the page holds. CHROME: the title bar, the pages'
-- tabs, the message line, the margins and the footer; the parts are stacked
-- 4 px apart (the panel's layout)
local BASE_HEIGHT, CHROME, PART_GAP = 600, 124, 4
local CONTRACT_HEIGHT, WELCOME_HEIGHT, WALLET_HEIGHT = 192, 22, 48 -- contract, welcome, wallet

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

-- the pictures a row may name (`icon.pic`; the server sends the bar's image
-- names "bosses" and "ascensao"): an item at its own size or the page's art,
-- never the bar's 16 px icon doubled (pixelated: the owner, 2026-12-03)
local PICTURES = {
    bosses = { item = 7393 }, -- the demon trophy of the contract's boss goal
    ascensao = { item = 19132 }, -- the scroll the Pergaminho de Ascensão is given as
    rarity = { icon = 'rarity' }, taskshop = { icon = 'taskshop' }, rates = { icon = 'rates' },
}

local function fillPicture(cell, icon)
    icon = type(icon) == 'table' and icon or {}
    local item = tonumber(icon.item)
    local pic = icon.pic and PICTURES[tostring(icon.pic):lower()]
    if item and item > 0 then
        setPicture(cell, { item = item })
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
    season = { open = mythosPage('season') },
    today = { open = mythosPage('today') },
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
    local symbols = { chests = 'gold', shop = 'purse', roleta = 'wheel', season = 'banner',
        tasks = 'scroll', taskboss = 'demon', bosses = 'demon', maestria = 'laurel' }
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
    local target = data.go
    row.go:setVisible(canGo(target))
    row.go:setText(data.btn and say(data.btn) or say('Abrir', 'Open'))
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
-- that still sends them), the first week's line, the wallet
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
    row.monsterName:setWidth(pace == '' and 450 or 172)
    row.monsterName:setTooltip(name)
    setMeter(row.meter, 450, have, need, formatNumber(have) .. ' / ' .. formatNumber(need), '#486656')
    row.open:setText(say('Ver task', 'View task'))
    row.open.onClick = function() openTarget(target) end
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
    parts[#parts + 1] = WALLET_HEIGHT
    local height = CHROME
    for index, part in ipairs(parts) do
        height = height + part + (index > 1 and PART_GAP or 0)
    end
    return math.max(height, 444)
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
                icon = { pic = 'rates' },
                title = { 'Escolha uma task', 'Choose a task' },
                sub = { 'Escolha o monstro, use o TP e complete a task para ganhar Hunt Points.',
                        'Pick a monster, teleport and finish the task to earn Hunt Points.' },
                go = 'tasks', btn = { 'Ver tasks', 'View tasks' },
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

-- Keep the currency and the action that uses it together. These routes
-- only open windows. No balance or price is guessed before the reply.
local walletRow, walletKey
local function fillWallet()
    local row = walletRow
    local tasks = modules.game_hunttasks
    local taskState = tasks and tasks.getState and tasks.getState()
    local points = taskState and tonumber(taskState.points)
    local rarity = modules.game_raritybonus
    local xp = rarity and rarity.Forge and rarity.Forge.xp and tonumber(rarity.Forge.xp())
    local head = window.heading
    head.points:setText(points and (shortNumber(points) .. ' Hunt Points') or 'Hunt Points')
    head.xp:setText(xp and (shortNumber(xp) .. ' Rarity XP') or 'Rarity XP')
    head.points:setEnabled(canGo('shop'))
    head.xp:setEnabled(canGo('roleta'))
    head.points:setVisible(page ~= 'chests')
    head.xp:setVisible(page ~= 'chests')
    if not row or row:isDestroyed() or page ~= 'today' then return end
    local chestCount = 0
    local chests = state and state.chests
    for _, count in pairs(chests and chests.counts or {}) do
        chestCount = chestCount + (tonumber(count) or 0)
    end
    local key = table.concat({ tostring(points), tostring(xp), tostring(chests and chestCount),
        tostring(canGo('shop')), tostring(canGo('roleta')), tostring(english()) }, ':')
    if key == walletKey then
        return
    end
    walletKey = key
    row:destroyChildren()
    local function shortcut(target, art, title, context, tip)
        local tile = g_ui.createWidget('MythosWalletTile', row)
        setPicture(tile.cell, art)
        tile.action:setText(title)
        tile.context:setText(context)
        tile:setTooltip(tip)
        tile:setEnabled(canGo(target))
        tile.onClick = function() openTarget(target) end
    end
    local function balance(value, name)
        if not value then
            return name
        end
        local number = formatNumber(value)
        return (english() and number:gsub('%.', ',') or number) .. ' ' .. name
    end
    shortcut('chests', { image = ART .. 'gold32' }, say('Meus baús', 'My chests'),
        not chests and say('Ver recompensas', 'View rewards')
        or chestCount == 0 and say('Como ganhar', 'How to earn them')
        or say(chestCount .. ' para abrir', chestCount .. ' to open'),
        say('Veja os baús que você ganhou e como conseguir o próximo.', 'See earned chests and how to earn the next one.'))
    shortcut('shop', { image = ART .. 'purse32' }, say('Loja de baús e itens', 'Chests and items'), balance(points, 'Hunt Points'),
        localeTr('Hunt Points: they come from tasks, bosses and the War Room, and are spent in the Shop of the Evolve door.'))
    shortcut('roleta', { image = ART .. 'wheel32' }, say('Roleta de bônus', 'Bonus roulette'), balance(xp, 'Rarity XP'),
        localeTr('Rarity XP: it comes from chests and from breaking down rare items, and pays the Rarity Roulette.'))
end

local function renderWallet()
    walletRow, walletKey = g_ui.createWidget('MythosWalletRow', holder()), nil
    fillWallet()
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
    local had = pending ~= nil
    pending, pendingAt = value, os.time()
    updateWaiting()
    planWarning()
    if window and window:isVisible() and page == 'today' and state then
        if had ~= (pending ~= nil) then
            -- the list and the wallet come or go: the page again
            render()
        else
            updateTask()
            window:setHeight(todayHeight())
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
    local label = weekly and say('Ranking semanal', 'Weekly ranking') or say('Ranking', 'Rankings')
    if me then
        label = string.format('Ranking  #%d   %s pts', me.pos, formatNumber(me.points))
    end
    button:setText(label)
    button:setTooltip(me and say('Última consulta ao ranking semanal. Clique para atualizar.', 'Last weekly standings. Click to refresh.') or label)
end

local function renderToday()
    updateTask()
    local scene = window.today.scene
    local player = g_game.getLocalPlayer()
    scene:setVisible(not state.contract)
    scene.playerName:setText(player and player:getName() or 'Mythos')
    scene.level:setText(player and ('Level ' .. tostring(player:getLevel())) or '')
    scene.hunt:setText(say('Escolher hunt', 'Find a hunt'))
    scene.hunt:setEnabled(canGo('rates'))
    scene.hunt.onClick = function() openTarget('rates') end
    scene.tasks:setText(say('Ver tasks', 'View tasks'))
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
            setPicture(card.cell, { item = GOAL_ITEM[goal.kind] or 19132 })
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
        chest.chest:setItemId(reward.item or CHEST_ITEM)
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
                slot.cell.item:setItemId(CHEST_ITEM)
                slot.cell.item:setOpacity(open and 1 or 0.3)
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
    renderWallet()
end

-- Conquistas: what the character has done for good (the owner, 2026-12-03,
-- found the Carreira "estranho"; its level path went to Baús, the next
-- milestone being the next chest)
local function renderFeats()
    caption('TROFÉUS')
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
        card.pieces:setText(tr(string.format('%d de 3 peças', trophy.owned)))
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
            setMeter(card.meter, 200, nextPiece.piece.have, nextPiece.piece.need, string.format('%d / %d', nextPiece.piece.have, nextPiece.piece.need))
        else
            card.gain:setText(tr('Troféu completo'))
            card.gain:setColor(READY)
            setMeter(card.meter, 200, 1, 1, tr('completo'))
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
        local cap = caption('SELOS DE MONSTRO', string.format('%d selos', seals.total or 0))
        cap:setTooltip(tr('Cada task feita dá o selo do monstro: +1% de dano contra ele por dificuldade (Normal, Difícil, Insano), para sempre. No nível 3, +3% de loot.'))
        if (seals.total or 0) == 0 then
            note('Complete a task de um monstro para ganhar o selo dele.', 1)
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
            cell:setTooltip(tr(string.format('%s\nSelo nível %d: +%d%% de dano%s', seal.name, seal.level, seal.level, seal.level >= 3 and ' e +3% de loot' or '')))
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

local TRACK_PICTURE = {
    fortuna = { item = 3043 },
    sabedoria = { item = 9173 },
    faro = { image = ICONS .. 'rarity' },
    forja = { image = ICONS .. 'bonus' },
}

local function renderMaestria()
    local m = state.maestria
    if not m then
        return
    end
    local cap = caption('MAESTRIA', string.format('seu gold: %s    investido: %s', shortNumber(m.gold), shortNumber(m.spent)))
    cap:setTooltip(tr('Quatro trilhas de dez graus. Cada grau é um bônus pequeno para sempre, pago com gold.\nNenhum deles é dano: o que dá força é caçar.'))
    local row
    for index, track in ipairs(m.tracks or {}) do
        if (index - 1) % 2 == 0 then
            row = cardRow(150)
        end
        local card = g_ui.createWidget('MythosTrackCard', row)
        setPicture(card.cell, TRACK_PICTURE[track.key])
        card.name:setText(tr(track.name))
        card.rank:setText(tr(string.format('grau %d de %d', track.rank, track.max)))
        pips(card.pips, track.rank, track.max)
        card.bonus:setText(tr(track.rank > 0 and ('Agora: ' .. track.bonus) or 'Sem bônus ainda'))
        card.bonus:setColor(track.rank > 0 and READY or DIM)
        local nextRank = track.next
        if not nextRank then
            card.gain:setText('')
            card.level:setText(tr('Trilha completa'))
            card.level:setColor(READY)
            card.buy:setVisible(false)
        else
            -- what the next rank gives, so a track with no rank says what it is
            card.gain:setText(tr(string.format('Grau %d: %s', track.rank + 1, nextRank.bonus)))
            local hasLevel = (m.level or 0) >= nextRank.level
            local hasDeed = nextRank.deedHave >= nextRank.deedNeed
            local hasGold = (m.gold or 0) >= nextRank.price
            card.level:setText(tr(string.format('level %d', nextRank.level)))
            card.level:setColor(hasLevel and READY or LOCKED)
            card.deed:setText(tr(string.format('%s de %s %s', formatNumber(nextRank.deedHave), formatNumber(nextRank.deedNeed), nextRank.deedShort or nextRank.deedText or '')))
            card.deed:setColor(hasDeed and READY or LOCKED)
            card.buy:setText(tr(string.format('Grau %d por %s', track.rank + 1, shortNumber(nextRank.price))))
            card.buy:setEnabled(hasLevel and hasDeed and hasGold)
            card.buy.onClick = function() send({ action = 'maestria', track = track.key }) end
            -- a greyed button says what it waits for (the card's lines in
            -- red say it too, the button alone did not)
            local missing = {}
            if not hasLevel then
                missing[#missing + 1] = string.format('level %d (você tem %d)', nextRank.level, m.level or 0)
            end
            if not hasDeed then
                missing[#missing + 1] = string.format('%s %s', formatNumber(nextRank.deedNeed - nextRank.deedHave), nextRank.deedText or nextRank.deedShort or '')
            end
            if not hasGold then
                missing[#missing + 1] = string.format('%s gold', formatNumber(nextRank.price - (m.gold or 0)))
            end
            if #missing > 0 then
                card.buy:setTooltip(tr('Falta:\n  ' .. table.concat(missing, '\n  ')))
            else
                card.buy:setTooltip(tr(string.format('Compra o grau %d de %s por %s gold, para sempre.', track.rank + 1, track.name, formatNumber(nextRank.price))))
            end
            card:setTooltip(tr(string.format('%s, grau %d: %s\nPede level %d e %s de %s.\nPreço: %s gold.', track.name, track.rank + 1, nextRank.bonus, nextRank.level, formatNumber(nextRank.deedNeed), nextRank.deedText, formatNumber(nextRank.price))))
        end
    end
end

local function renderSeason()
    local s = state.season
    if not s then
        return
    end
    local month = MONTHS[(tonumber(s.month) or 0) % 100] or ''
    local cap = caption('TEMPORADA DE ' .. upper(month), 'termina em ' .. duration(left(s.ends)))
    -- (the contract only while the server has it: off since 2026-12-07)
    cap:setTooltip(tr('Tudo dá XP de temporada, e caçar dá mais: kills do seu level, Hunt Points ganhos,\n' .. (state.contract and 'contrato do dia, ' or '') .. 'bosses, War Room e horas online.'))
    local level = s.level or 0
    local row = cardRow(52)
    local card = g_ui.createWidget('MythosSummaryCard', row)
    card.big:setText(tr(string.format('Nível %d', level)))
    if level >= (s.levels or 30) then
        card.text:setText(tr('temporada completa'))
        setMeter(card.meter, 250, 1, 1, '')
    else
        local into = (s.xp or 0) - level * (s.perLevel or 1)
        card.text:setText(tr(string.format('próximo nível: %s de %s XP', formatNumber(into), formatNumber(s.perLevel))))
        setMeter(card.meter, 250, into, s.perLevel, '')
    end
    -- behind the pace of the month: the season XP is multiplied
    if s.catchUp then
        local catch = caption(string.format('RECUPERAÇÃO: XP DE TEMPORADA x%d', s.catchUp), string.format('até alcançar o nível %d', s.pace or 0))
        catch.name:setColor(READY)
        catch:setTooltip(tr(string.format('Quem está atrás do ritmo do mês ganha %d vezes a XP de temporada até alcançá-lo.\nDá para completar a temporada mesmo começando no meio do mês.', s.catchUp)))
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
    if waiting > 0 then
        card.button:setVisible(true)
        card.button:setText(tr(waiting == 1 and 'Pegar 1 prêmio' or string.format('Pegar %d prêmios', waiting)))
        card.button.onClick = function() send({ action = 'season_claim' }) end
    end
    local vipText
    if s.isVip then
        vipText = string.format('VIP: %d de %d pegos', vipTaken, #list)
    elseif vipReached > 0 then
        vipText = string.format('com Mythos VIP: mais %d %s agora', vipReached, vipReached == 1 and 'prêmio' or 'prêmios')
    else
        vipText = 'com Mythos VIP: um prêmio a mais por nível'
    end
    local legend = caption(string.format('PRÊMIOS: %d DE %d PEGOS', freeTaken, #list), vipText)
    legend.value:setColor(s.isVip and TEXT or '#e8c77a')
    legend:setTooltip(tr('Marcado: prêmio já pego.\nBorda verde: nível alcançado, pronto para pegar.\nCadeado: prêmio da linha VIP, só para quem tem Mythos VIP.'))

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
            status = 'pronto para pegar'
        else
            picture:setOpacity(0.8)
            status = string.format('no nível %d', entry.level)
        end
        cell:setTooltip(tr(string.format('%s\n%s', text or '', status)))
    end

    local block
    for index, entry in ipairs(list) do
        if (index - 1) % 10 == 0 then
            block = g_ui.createWidget('MythosSeasonBlock', cardRow(94))
            block.vipName:setColor(s.isVip and '#e8c77a' or DIM)
            block.vipIcon:setOpacity(s.isVip and 1 or 0.5)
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

-- The chests the character earned (the server's scripts/mythos/chests.lua):
-- the server rolls and records the prize, then sends the strip of prizes
-- and where it stops ("chestResult"); the strip slides here and slows down
-- until the prize is under the mark, as the Tasks shop's chests do (the
-- owner, 2026-11-30: "tipo do CS"), and the server gives the prize when it
-- stops (PrizeReel.ended(pid); the owner, 2026-12-06: no spoiler). The slide decides nothing: another page,
-- the window closing or "Pular" only end it sooner. The cells are made once
-- and moved as one (the strip's margin); the page is not redrawn while it
-- slides (`reel.rolling`).

-- the tiers of the prizes, in the grades' colours of the rarity windows
local TIER_COLORS = { '#c0c0c0', '#63c08a', '#4f8fe8', '#af78ea', '#e2a443', '#e8e4ff' }
local CELL, CELL_GAP = 46, 4
local REEL_MS, REEL_FRAME_MS = 5200, 25
local reel = { rolling = false, waiting = false }
local chosenTier, previewTier
-- the odds by grade show only when asked (the owner, 2026-12-03: "muita
-- informação"); the luck line says the risk all the time
local showOdds = false

local function chanceText(value)
    local text = string.format('%.1f', tonumber(value) or 0)
    text = text:gsub('%.0$', '')
    text = text:gsub('%.', ',')
    return text .. '%'
end

local function reelParts()
    local p = window.chestsPage
    return p.reel, p.reel.strip, p.reel.marker, p.openRow.result
end

-- a cell of the strip: the prize's picture and its tier's colour
local function fillCell(cell, itemId, icon, tier)
    local hasItem = (tonumber(itemId) or 0) > 0
    cell.item:setVisible(hasItem)
    cell.icon:setVisible(not hasItem)
    if not hasItem and icon ~= 'wildcards' then
        -- Hunt Points: the gold token, as on the other pages (ICON_ART)
        itemId, hasItem = ICON_ART.taskshop.item, true
        cell.item:setVisible(true)
        cell.icon:setVisible(false)
    end
    if hasItem then
        cell.item:setItemId(itemId)
    else
        cell.icon:setImageSource(ICON_ART.rates.image)
    end
    cell.bar:setBackgroundColor(TIER_COLORS[tonumber(tier) or 1] or TIER_COLORS[1])
    cell:setBorderColor('#272727')
end

local function stripCells(count)
    local _, strip = reelParts()
    while strip:getChildCount() < count do
        g_ui.createWidget('MythosReelCell', strip)
    end
    local cells = strip:getChildren()
    for index, cell in ipairs(cells) do
        cell:setVisible(index <= count)
    end
    strip:setWidth(count * (CELL + CELL_GAP))
    return cells
end

local function stopReelEvents()
    if reel.event then
        removeEvent(reel.event)
        reel.event = nil
    end
    if reel.waitEvent then
        removeEvent(reel.waitEvent)
        reel.waitEvent = nil
    end
end

local renderChests

-- the strip stops on the prize, now
local function finishReel()
    if not reel.rolling then
        return
    end
    reel.rolling = false
    stopReelEvents()
    local data = reel.data
    reel.result = data
    -- the server gives the prize now (gamelib prizereel.lua)
    if data and PrizeReel and PrizeReel.ended then
        PrizeReel.ended(data.pid)
    end
    if window and data then
        local _, strip, _, result = reelParts()
        strip:setMarginLeft(-math.floor(reel.target + 0.5))
        local color = TIER_COLORS[tonumber(data.prize.tier) or 1] or TIER_COLORS[1]
        local cell = strip:getChildren()[data.stop]
        if cell then
            cell:setBorderColor(color)
        end
        result:setColor(data.prize.dud and RISKY or color)
        result:setText(tr(data.text or data.prize.label or ''))
        if MythosSound and MythosSound.event then
            local tier = tonumber(data.prize.tier) or 1
            if tier >= 6 and MythosSound.play then
                MythosSound.play('bell', 0.9)
            end
            MythosSound.event(tier >= 4 and 'win' or 'plain', 0)
        end
    end
    -- the state that came while it slid
    if window and window:isVisible() and page == 'chests' then
        renderChests()
    end
end

local function stepReel()
    if not reel.rolling or not window then
        return
    end
    local box, strip = reelParts()
    local t = math.min(1, (g_clock.millis() - reel.startedAt) / REEL_MS)
    -- fast at first, then slower and slower
    local offset = math.floor(reel.target * (1 - (1 - t) ^ 4) + 0.5)
    strip:setMarginLeft(-offset)
    local under = math.floor((offset + box:getWidth() / 2) / (CELL + CELL_GAP))
    if under ~= reel.lastCell then
        reel.lastCell = under
        local now = g_clock.millis()
        if now - reel.lastTick >= 70 and MythosSound and MythosSound.play then
            reel.lastTick = now
            MythosSound.play('tick', 0.35)
        end
    end
    if t >= 1 then
        finishReel()
    end
end

local function startReel(data)
    local box, strip, marker, result = reelParts()
    local cells = stripCells(#data.strip)
    for index, cell in ipairs(data.strip) do
        fillCell(cells[index], cell.i, cell.c, cell.t)
        cells[index]:setTooltip('')
    end
    marker:setVisible(true)
    result:setText('')
    -- the prize's cell under the mark, a little off its middle
    local middle = (data.stop - 1) * (CELL + CELL_GAP) + CELL / 2 + math.random(-15, 15)
    reel.target = math.max(0, middle - box:getWidth() / 2)
    reel.data, reel.result = data, nil
    reel.startedAt, reel.lastCell, reel.lastTick = g_clock.millis(), 0, 0
    reel.rolling = true
    reel.waiting = false
    strip:setMarginLeft(0)
    stopReelEvents()
    reel.event = cycleEvent(stepReel, REEL_FRAME_MS)
    window.chestsPage.mineCaption.shop:setEnabled(false)
    local button = window.chestsPage.openRow.open
    button:setText(tr('Pular'))
    button:setEnabled(true)
end

local function openChest(tier, safe)
    if reel.rolling then
        -- the button reads "Pular"; the second click of a double click on
        -- "Abrir" is not a skip
        if g_clock.millis() - (reel.sentAt or 0) >= 700 then
            finishReel()
        end
        return
    end
    if reel.waiting then
        return
    end
    reel.waiting, reel.result = true, nil
    window.chestsPage.mineCaption.roulette:hide()
    reel.sentAt = g_clock.millis()
    window.chestsPage.mineCaption.shop:setEnabled(false)
    local button = window.chestsPage.openRow.open
    button:setEnabled(false)
    button:setText(tr('Abrindo...'))
    -- `safe`: the page said here is safe; the server refuses if it is not
    -- any more (the player walked out of the protection zone since)
    send({ action = 'chest_open', tier = tier, safe = safe and 1 or nil })
    reel.waitEvent = scheduleEvent(function()
        reel.waitEvent = nil
        if reel.waiting then
            reel.waiting = false
            if window and window:isVisible() and page == 'chests' then
                renderChests()
            end
        end
    end, 6000)
end

local SHELTER_TEXT = {
    pz = 'Zona de proteção: abrir aqui é seguro.',
    boss = 'Na arena de um boss não há Mímico.',
    event = 'Num evento não há Mímico.',
    war = 'Na War Room não há Mímico.',
}

-- one tier as the strip draws it at rest: what it holds, the best first
local function restStrip(view)
    local _, strip, marker, result = reelParts()
    local prizes = view and view.prizes or {}
    local cells = stripCells(#prizes)
    for index = 1, #prizes do
        local prize = prizes[#prizes + 1 - index]
        fillCell(cells[index], prize.item, prize.icon, prize.tier)
        cells[index]:setTooltip(tr(tostring(prize.label) .. ' (' .. chanceText(prize.chance) .. ')'))
    end
    strip:setMarginLeft(4)
    marker:setVisible(false)
    if not reel.result then
        result:setText('')
    end
end

local function aheadRow(parent, line, tiers)
    local row = g_ui.createWidget('MythosAheadRow', parent)
    local tierView = line.tier and tiers[line.tier]
    if tierView then
        row.chest:setItemId(tierView.item)
    else
        row.chest:setItemId(CHEST_ITEM)
        row.chest:setOpacity(0.35)
    end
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
        row.title:setWidth(190)
        row.text:setWidth(190)
    end
    for _, step in ipairs(steps) do
        local box = g_ui.createWidget('MythosAheadStep', row.steps)
        local stepTier = step.tier and tiers[step.tier]
        if stepTier then
            box.item:setItemId(stepTier.item)
        elseif step.item or step.icon then
            setPicture(box, step)
        elseif step.kind then
            -- a goal of the day's contract: its picture on Hoje, and room
            -- for the door's name ("Desafiar")
            setPicture(box, { item = GOAL_ITEM[step.kind] or 19132 })
            box:setWidth(50)
        else
            box.item:setVisible(false)
        end
        box.label:setText(tr(step.now or step.label or ''))
        if step.done then
            box:setOn(true)
            box.label:setColor(READY)
            box.item:setOpacity(0.5)
        elseif step.now then
            box.label:setColor(step.now == 'hoje' and RISKY or BRIGHT)
        end
        box:setTooltip(tr((step.tip or step.label or '') .. (step.done and '\n(feito)' or '')))
    end
    return row
end

renderChests = function()
    local p = window.chestsPage
    local c = state.chests
    if not c then
        return
    end
    if reel.rolling then
        -- (drawn again when the strip stops)
        return
    end
    local tiers, byKey = c.tiers or {}, {}
    for _, view in ipairs(tiers) do
        byKey[view.key] = view
    end
    local counts = c.counts or {}
    local total = 0
    for _, view in ipairs(tiers) do
        total = total + (counts[view.key] or 0)
    end
    -- the last chest of a tier just opened: its tier stays chosen, so its
    -- prize stays on the line under the strip
    local justOpened = reel.result and reel.result.tier == chosenTier
    -- An explicit choice of an empty tier is a preview of its odds.
    -- Do not silently move the Open button to another tier on the next poll.
    if (counts[chosenTier] or 0) > 0 then
        previewTier = nil
    end
    if not chosenTier or not byKey[chosenTier] or ((counts[chosenTier] or 0) == 0 and total > 0 and not justOpened and not previewTier) then
        chosenTier = nil
        for _, view in ipairs(tiers) do
            if not chosenTier and (counts[view.key] or 0) > 0 then
                chosenTier = view.key
            end
        end
        chosenTier = chosenTier or 'wood'
    end
    local chosen = byKey[chosenTier]

    local shop = p.mineCaption.shop
    shop:setText(say('Loja de Hunt Points', 'Hunt Points shop'))
    shop:setEnabled(canGo('shop') and not reel.waiting)
    shop.onClick = function()
        if not reel.waiting and not reel.rolling then
            openTarget('shop')
        end
    end
    local roulette = p.mineCaption.roulette
    roulette:setVisible(reel.result ~= nil and canGo('roleta'))
    roulette:setText(say('Roleta de bônus', 'Bonus roulette'))
    roulette.onClick = function()
        if not reel.waiting and not reel.rolling then
            openTarget('roleta')
        end
    end
    p.mineCaption.value:setMarginRight(reel.result and 282 or 162)
    p.mineCaption.name:setText(say('BAÚS GANHOS', 'EARNED CHESTS'))
    p.mineCaption.value:setText(tr(total == 0 and 'nenhum para abrir' or (total == 1 and '1 para abrir' or string.format('%d para abrir', total))))

    -- one card a tier, the chosen one lit
    p.tierRow:destroyChildren()
    for _, view in ipairs(tiers) do
        local card = g_ui.createWidget('MythosTierCard', p.tierRow)
        local count = counts[view.key] or 0
        local skin = view.key == 'wood' or view.key == 'silver' or view.key == 'gold'
        card.cell.art:setVisible(skin)
        card.cell.item:setVisible(not skin)
        if skin then
            card.cell.art:setImageSource(ART .. view.key .. '40')
            card.cell.art:setOpacity(count > 0 and 1 or 0.45)
        else
            card.cell.item:setItemId(view.item)
            card.cell.item:setOpacity(count > 0 and 1 or 0.4)
        end
        -- (the caption says they are chests: "Madeira", not "Baú de Madeira")
        card.name:setText(tr((view.name:gsub('^Baú de ', ''):gsub('^Baú ', ''))))
        card.name:setColor(count > 0 and BRIGHT or DIM)
        -- the source of the one that opens next
        local source
        for _, chest in ipairs(c.list or {}) do
            if chest.tier == view.key and not source then
                source = chest.source
            end
        end
        card.count:setText(tr(count == 0 and 'nenhum' or (count == 1 and '1 para abrir' or string.format('%d para abrir', count))))
        card.count:setColor(count > 0 and READY or DIM)
        card:setOn(view.key == chosenTier)
        card:setTooltip(tr(string.format('%s: vale em média %d Hunt Points.%s', view.name, view.value or 0, source and ('\nO próximo veio de: ' .. source) or '')))
        card.onClick = function()
            if reel.rolling or reel.waiting then
                return
            end
            previewTier = count == 0
            chosenTier = view.key
            reel.result = nil
            renderChests()
        end
    end

    if not reel.result or reel.result.tier ~= chosenTier then
        reel.result = nil
        restStrip(chosen)
        -- where the one that opens next came from
        for _, chest in ipairs(c.list or {}) do
            if chest.tier == chosenTier then
                p.openRow.result:setColor(DIM)
                p.openRow.result:setText(tr(string.format('%s: %s%s', chosen and chosen.name or '', chest.source or '', chest.safe and ' (seguro)' or '')))
                break
            end
        end
    end

    -- the luck, said before the button
    local luck
    if c.fight then
        luck = { string.format('Um Mímico está acordado: vença-o em %s e o baú sobe um nível.', clock(left(c.fight.left))), LOCKED }
    elseif c.shelter then
        luck = { string.format('%s Chance de Poeira (um pouco de gold): %d%%.', SHELTER_TEXT[c.shelter] or SHELTER_TEXT.pz, c.dud or 0), READY }
    else
        luck = { string.format('Fora da proteção: %d%% de Mímico (vença: o baú sobe um nível; morra: ele se perde). Poeira: %d%%.', c.mimic or 0, c.dud or 0), RISKY }
    end
    local luckLabel = p.luck
    luckLabel:setText(tr(luck[1]))
    luckLabel:setColor(luck[2])
    luckLabel:setTooltip(tr('Abrir numa zona de proteção é sempre seguro.\nFora dela, o baú pode ser um Mímico: um monstro raro do seu level acorda ao seu lado.\nVença-o (alguém pode ajudar) e o baú volta um nível melhor; se você morrer, ele se perde;\nse o Mímico for embora, o baú volta fechado.'))

    local count = counts[chosenTier] or 0
    if count == 0 and not reel.result then
        p.openRow.result:setColor(TEXT)
        p.openRow.result:setText(total > 0 and say('Selecione um baú que você tem.', 'Select a chest you own.')
            or say('Veja abaixo como ganhar seu próximo baú.', 'See how to earn your next chest below.'))
    end
    local button = p.openRow.open
    if reel.waiting then
        button:setText(tr('Abrindo...'))
        button:setEnabled(false)
    else
        button:setText(c.fight and say('Mímico ativo', 'Mimic active')
            or count > 0 and tr('Abrir ' .. (chosen and chosen.name or '')) or say('Sem baú', 'No chest'))
        button:setEnabled(count > 0 and not c.fight)
    end
    local safe = c.shelter ~= nil
    button.onClick = function()
        openChest(chosenTier, safe)
    end

    -- the odds of the chosen tier, one line a grade (the shop's)
    p.odds:destroyChildren()
    for _, tier in ipairs(chosen and chosen.tiers or {}) do
        local parts = {}
        for _, prize in ipairs(chosen.prizes) do
            if prize.tier == tier.tier then
                parts[#parts + 1] = tostring(prize.label) .. ' ' .. chanceText(prize.chance)
            end
        end
        local label = g_ui.createWidget('MythosOddsLine', p.odds)
        label:setColor(TIER_COLORS[tier.tier] or TIER_COLORS[1])
        label:setText(tr(tostring(tier.name) .. ' ' .. chanceText(tier.chance) .. ': ' .. table.concat(parts, ', ')))
        label:setTooltip(label:getText())
    end
    p.odds:setHeight(8 + 14 * math.max(1, #(chosen and chosen.tiers or {})))
    p.odds:setVisible(showOdds)
    local toggle = p.openRow.oddsToggle
    toggle:setText(tr(showOdds and 'esconder chances' or 'ver chances'))
    toggle:setTooltip(tr(string.format('O que pode sair de um %s e a chance de cada prêmio.', chosen and chosen.name or 'baú')))
    toggle.onClick = function()
        showOdds = not showOdds
        if not reel.rolling then
            renderChests()
        else
            p.odds:setVisible(showOdds)
            toggle:setText(tr(showOdds and 'esconder chances' or 'ver chances'))
        end
    end

    -- what gives the next chests
    p.aheadCaption.name:setText(tr('PRÓXIMOS BAÚS'))
    p.aheadCaption.value:setText('')
    p.ahead:destroyChildren()
    local rows = 0
    for _, line in ipairs(c.ahead or {}) do
        aheadRow(p.ahead, line, byKey)
        rows = rows + 1
    end
    p.ahead:setHeight(math.max(0, rows * 44 - 4))
end

-- the server's answer to "Abrir": the strip
local function onChestResult(data)
    if not window or not data.strip or not data.stop then
        -- no strip to show: the server gives it now
        if PrizeReel and PrizeReel.ended then
            PrizeReel.ended(data.pid)
        end
        return
    end
    if page ~= 'chests' then
        openPage('chests')
    end
    previewTier = nil
    chosenTier = data.tier or chosenTier
    startReel(data)
end

local function renderDirectory()
    local list = window.destinations
    local key = page .. tostring(english())
    for _, spec in ipairs(DIRECTORY[page]) do
        key = key .. (canGo(spec[1]) and '1' or '0')
    end
    if list.lastAtlasKey == key then return end
    list.lastAtlasKey = key
    list:destroyChildren()
    for _, spec in ipairs(DIRECTORY[page]) do
        local target = spec[1]
        local enabled = canGo(target)
        if enabled or target ~= 'board' then
            local row = g_ui.createWidget('MythosAtlasRow', list)
            row.art:setImageSource(ART .. spec[2] .. '40')
            row.name:setText(say(spec[3], spec[4]))
            row.hint:setText(say(spec[5], spec[6]))
            row.action:setText(enabled and say(spec[7], spec[8]) or say('Indisponível', 'Unavailable'))
            row:setEnabled(enabled)
            row.onClick = function() openTarget(target) end
        end
    end
end

local RENDER = { today = renderToday, chests = function() renderChests() end, feats = renderFeats, maestria = renderMaestria, season = renderSeason }

for id in pairs(DIRECTORY) do RENDER[id] = renderDirectory end

local function layoutNavigation()
    local narrow = rootWidget and rootWidget:getWidth() < 830
    local width = narrow and 44 or 144
    if window:getWidth() ~= 672 + width then window:setWidth(672 + width) end
    window.pages:setWidth(width)
    local section = INNER[page] and 'character' or page
    local heading = INNER[page]
    for _, entry in ipairs(PAGES) do
        local tab = window.pages:getChildById('page_' .. entry.id)
        if tab then
            local title = say(entry.text)
            tab:setWidth(width)
            tab:setText(narrow and '' or title)
            tab:setTooltip(title)
            tab:setChecked(entry.id == section)
            if entry.id == 'wiki' then tab:setEnabled(canGo('wiki')) end
        end
        if page == entry.id then heading = entry.text end
    end
    window.heading.name:setText(say(heading or 'Mythos'))
    window.heading.back:setVisible(INNER[page] ~= nil)
    window.heading.back:setText(say('Personagem', 'Character'))
end

render = function()
    if not window or not window:isVisible() then
        return
    end
    layoutNavigation()
    if page ~= 'today' or not state then fillWallet() end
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
    local directory = DIRECTORY[page] ~= nil
    window:setHeight(cards and todayHeight() or (directory and 454 or BASE_HEIGHT))
    window.destinations:setVisible(directory)
    window.today:setVisible(cards)
    window.chestsPage:setVisible(chests)
    window.list:setVisible(not cards and not chests and not directory)
    window.listScroll:setVisible(not cards and not chests and not directory)
    rowCount = 0
    if (not state and not directory) or (page == 'chests' and not chests) then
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
        if id ~= 'chests' then previewTier = nil end
        page = id
        if window and window:isVisible() then
            window.listScroll:setValue(0)
            setOn(true)
            render()
            if not DIRECTORY[id] then send({ action = 'state' }) end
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
    if reel.waiting and not data.ok then
        -- the chest did not open (a Mímico, a refusal): the button again
        reel.waiting = false
        if reel.waitEvent then
            removeEvent(reel.waitEvent)
            reel.waitEvent = nil
        end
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
            if data.kind == 'maestria' then
                openPage('maestria')
            elseif data.kind == 'chest' or data.kind == 'mimic' or data.kind == 'level' or data.kind == 'presence' or data.kind == 'welcome' then
                openPage('chests')
            elseif data.kind == 'season' then
                openPage('season')
            elseif data.kind == 'seal' or data.kind == 'trophy' then
                openPage('feats')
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
        local width = rootWidget:getWidth() < 830 and 716 or 816
        if window:getWidth() ~= width then layoutNavigation() end
    end
    if window and window:isVisible() and DIRECTORY[page] then
        renderDirectory()
        fillWallet()
        return
    end
    if window and window:isVisible() and state and not reel.rolling and (page == 'chests' or ticks % 6 == 0) then
        send({ action = 'state' })
    end
    -- the countdowns of the list, in place
    if page == 'today' and window and window:isVisible() and state then
        refreshWaiting()
        if not state.contract then updateStanding() end
        updateTask()
        local height = todayHeight()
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
      title = { 'Chefe da task: Grand Master Oberon', 'Task boss: Grand Master Oberon' },
      sub = { 'Restam 3 de 3 tentativas · Frost Dragon Hatchling no Difícil', '3 of 3 tries left · Frost Dragon Hatchling on Hard' },
      btn = { 'Enfrentar', 'Fight' } },
    { id = 'taskboss:linked', class = 1, left = 30000, icon = { pic = 'bosses' }, go = 'taskboss',
      title = { 'Chefe da task: Morgaroth', 'Task boss: Morgaroth' },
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
        panelButton:setOn(on and page ~= 'maestria')
    end
    if maestriaButton then
        maestriaButton:setOn(on and page == 'maestria')
    end
end

function show()
    if not window then
        return
    end
    layoutNavigation()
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

function toggle()
    if window and window:isVisible() and page == 'today' then
        hide()
    else
        -- The Today door is also the way back from a reward or mastery page.
        page = 'today'
        previewTier = nil
        show()
    end
end

function returnToAtlas(section)
    if not DIRECTORY[section] then return end
    local bar = modules.game_brevespanel
    if bar and bar.atlasAvailable and bar.atlasAvailable('mythos') then
        page = section
        show()
    end
end

function toggleMaestria()
    if window and window:isVisible() and page == 'maestria' then
        hide()
    else
        page = 'maestria'
        show()
    end
end

local function onGameStart()
    state, trackerData = nil, nil
    if modules.game_brevespanel then
        if not panelButton then
            panelButton = modules.game_brevespanel.addFeature('mythos', toggle)
        end
        if not maestriaButton then
            maestriaButton = modules.game_brevespanel.addFeature('maestria', toggleMaestria)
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
    reel.waiting, reel.result, chosenTier, previewTier = false, nil, nil, nil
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
    window.heading.back.onClick = function() openPage('character') end
    window.heading.points.onClick = function() openTarget('shop') end
    window.heading.xp.onClick = function() openTarget('roleta') end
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
    if maestriaButton then
        maestriaButton:destroy()
    end
    panelButton, maestriaButton = nil, nil
    if window then
        window:destroy()
        window = nil
    end
end
