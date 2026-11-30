-- Eventos: the window of the server's events (the owner, 2026-11-29: the
-- bar's button says Eventos, and inside it the War Room, the Bomb Arena and
-- football, one opening each hour). A game that is not open can be opened by
-- the player himself for a fee (`fee`, `can`, `why`, `rule` of its row). The server answers `{ hub = 1, events,
-- upcoming }` on the minigames' opcode (scripts/minigames/00_core.lua,
-- M.sendHub); minigame.lua hands it here.
--
-- A game of the minigames is joined from here (the same as !evento); the War
-- Room keeps its own window (modules/game_warroom), opened from its row. On
-- the account's war character the server answers the War Room's window
-- alone, so the bar's button opens that one.
--
-- The Bomb Arena has rooms too, open at any hour (the owner, 2026-11-30:
-- "entrar no bomberman ao momento que eu quiser e chamar alguém"; the
-- server's scripts/minigames/30_bomb_rooms.lua): the answer's `rooms` (the
-- five rooms and who is in each) and `rank` (the week's and the all-time
-- ranking, and the player's own numbers). They are one more row of the list,
-- "Salas de Bombas", whose side of the window is a panel of its own with two
-- pages: the rooms (enter one, call someone by name) and the ranking. An
-- invitation arrives as `{ invite = { from, room } }` and is shown as the
-- bar's notice, with a button that enters the room.

local OPCODE = 151
local REFRESH_SECONDS = 5 -- the open window asks again
local QUIET_SECONDS = 60 -- closed, for the bar's badge

local window
local hub -- the server's last answer
local receivedAt = 0
local chosen -- the key of the row picked (ROOMS: the Bomb Arena's rooms)
local ROOMS = 'rooms'
local roomsShown = 'rooms' -- the page of the rooms' panel: 'rooms' or 'rank'
local roomRows -- the five rows of the rooms' list, made once
local tickEvent
local ticks = 0
local panelButton

-- the fonts draw one glyph per byte (Latin-1); this file is UTF-8, what the
-- server sends already is Latin-1
local function L(text, ...)
    text = (tostring(text):gsub('[\194\195][\128-\191]', function(pair)
        local a, b = pair:byte(1, 2)
        return string.char((a - 194) * 64 + b)
    end))
    if select('#', ...) > 0 then
        return string.format(text, ...)
    end
    return text
end

local function send(action, key)
    local protocol = g_game.getProtocolGame()
    if protocol then
        protocol:sendExtendedOpcode(OPCODE, json.encode({ action = action, key = key }))
    end
end

-- (the fonts draw Latin-1 and the server reads its own names in it: what the
-- player typed goes as it is)
local function trim(text)
    return (tostring(text or ''):gsub('^%s+', ''):gsub('%s+$', ''))
end

local function onWarCharacter()
    local war = modules.game_warroom
    return war and war.isWarCharacter and war.isWarCharacter() or false
end

local function clock(seconds)
    seconds = math.max(0, math.floor(seconds))
    if seconds >= 3600 then
        return string.format('%d:%02d:%02d', math.floor(seconds / 3600), math.floor(seconds / 60) % 60, seconds % 60)
    end
    return string.format('%d:%02d', math.floor(seconds / 60), seconds % 60)
end

-- 20000 -> "20k"
local function shortGold(value)
    value = tonumber(value) or 0
    if value >= 1000 and value % 1000 == 0 then
        return (value / 1000) .. 'k'
    end
    return tostring(value)
end

-- seconds of an answer, counted down here since it came
local function left(value)
    return math.max(0, (tonumber(value) or 0) - (os.time() - receivedAt))
end

local function eventOf(key)
    for _, event in ipairs(hub and hub.events or {}) do
        if event.key == key then
            return event
        end
    end
    return nil
end

-- what is said of an event's state, and its colour; `short` for a row of
-- the list, which has no room for the countdown of an open event
local function statusOf(event, short)
    if event.truco then
        -- the tavern is always open
        local games, players = tonumber(event.games) or 0, tonumber(event.players) or 0
        if games > 0 then
            return games == 1 and L('Sempre aberto · 1 partida agora') or L('Sempre aberto · %d partidas agora', games), '#60f860'
        end
        return players > 0 and L('Sempre aberto · %d na taverna', players) or L('Sempre aberto'), '#60f860'
    end
    if short and event.live then
        return L('Valendo agora'), '#60f860'
    elseif short and event.open then
        return L('Inscrições abertas'), '#f7a55f'
    end
    if event.live then
        if event.left then
            return L('Valendo agora · termina em %s', clock(left(event.left))), '#60f860'
        end
        return L('Valendo agora'), '#60f860'
    elseif event.open then
        return L('Inscrições abertas · começa em %s', clock(left(event.left))), '#f7a55f'
    end
    return L('Abre às %s (em %s)', event.hour or '?', clock(left(event.next))), '#909090'
end

local function renderBadge()
    local panel = modules.game_brevespanel
    if not panel or not panel.setFeatureState then
        return
    end
    local text, color
    for _, event in ipairs(hub and hub.events or {}) do
        if event.open then
            text, color = L('ABERTO'), '#f7a55f'
            break
        elseif event.live then
            text, color = L('AO VIVO'), '#e8c77a'
        end
    end
    panel.setFeatureState('warroom', text, color)
end

local function renderDetail()
    local detail = window.detail
    local event = eventOf(chosen)
    if not event then
        detail:setText('')
        detail.about:setText(hub and '' or L('Carregando os eventos...'))
        for _, id in ipairs({ 'how', 'prize', 'players', 'status', 'rule' }) do
            detail[id]:setText('')
        end
        detail.go:setVisible(false)
        return
    end
    detail:setText(event.name or '')
    detail.about:setText(event.about or '')
    detail.how:setText(event.how or '')
    detail.prize:setText(L('Prêmio: %s', event.prize or ''))
    local players = tonumber(event.players) or 0
    if event.truco then
        detail.players:setText(L('Na taverna agora: %d (%d sentados às mesas)', players, tonumber(event.seated) or 0))
    elseif event.war then
        detail.players:setText(players == 1 and L('Na arena agora: 1 jogador') or L('Na arena agora: %d jogadores', players))
    elseif event.open or event.live then
        detail.players:setText(L('Jogadores: %d (de %d a %d)', players, event.min or 0, event.max or 0))
    else
        detail.players:setText(L('Jogadores: de %d a %d', event.min or 0, event.max or 0))
    end
    local text, color = statusOf(event)
    detail.status:setText(text)
    detail.status:setColor(color)
    -- a game the player may open himself, outside its hours: the rule, and
    -- why not now when he cannot
    local closed = not event.war and not event.truco and not event.open and not event.live
    if closed and event.rule then
        detail.rule:setText(event.why and (event.rule .. ' ' .. event.why) or event.rule)
    else
        detail.rule:setText('')
    end
    local go = detail.go
    go:setVisible(true)
    go:setTooltip('')
    if event.truco then
        go:setText(L('Abrir o Truco'))
        go:setEnabled(true)
    elseif event.war then
        go:setText(L('Abrir a War Room'))
        go:setEnabled(true)
    elseif event.joined then
        go:setText(L('Sair do evento'))
        go:setEnabled(true)
    elseif event.open then
        go:setText(L('Participar'))
        go:setEnabled(true)
    elseif event.live then
        go:setText(L('Já começou'))
        go:setEnabled(false)
    elseif event.fee then
        go:setText(L('Abrir agora (%s gold)', shortGold(event.fee)))
        go:setEnabled(event.can and true or false)
        go:setTooltip(event.why or '')
    else
        go:setText(L('Abre às %s', event.hour or '?'))
        go:setEnabled(false)
    end
end

-- ---------------------------------------------------------------- the rooms

-- what the list's row of the rooms says under its name
local function roomsStatus()
    local rooms = hub and hub.rooms
    local playing, waiting = 0, 0
    for _, room in ipairs(rooms and rooms.list or {}) do
        local count = tonumber(room.count) or 0
        if room.state == 'play' then
            playing = playing + count
        else
            waiting = waiting + count
        end
    end
    if playing > 0 then
        return L('%d jogando agora', playing + waiting), '#60f860'
    elseif waiting > 0 then
        return waiting == 1 and L('1 jogador esperando') or L('%d jogadores esperando', waiting), '#f7a55f'
    end
    return L('A qualquer hora'), '#909090'
end

-- who is in a room and what it is doing, in one line
local function roomState(room)
    local names = table.concat(type(room.names) == 'table' and room.names or {}, ', ')
    if room.state == 'play' then
        return L('Em partida: %s', names), '#60f860'
    elseif room.state == 'soon' then
        return L('%s · começa em %s', names, clock(left(room.left))), '#f7a55f'
    elseif room.state == 'wait' then
        return L('%s · espera mais um', names), '#f7a55f'
    end
    return L('Vazia'), '#909090'
end

local function rankRows(list, rows, empty)
    list:destroyChildren()
    rows = type(rows) == 'table' and rows or {}
    if #rows == 0 then
        local row = g_ui.createWidget('RankRow', list)
        row.name:setText(empty)
        row.name:setColor('#909090')
        row.wins:setText('')
        return
    end
    local me = g_game.getCharacterName and g_game.getCharacterName() or ''
    for place, entry in ipairs(rows) do
        local row = g_ui.createWidget('RankRow', list)
        row.name:setText(string.format('%d. %s', place, entry.name or ''))
        row.wins:setText(tostring(tonumber(entry.wins) or 0))
        local color = entry.name == me and '#60f860' or (place <= 3 and '#ffffff' or '#c0c0c0')
        row.name:setColor(color)
        row.wins:setColor(color)
        row:setTooltip(L('%d vitórias em %d partidas', tonumber(entry.wins) or 0, tonumber(entry.matches) or 0))
    end
end

local function renderRooms()
    local panel = window.rooms
    local rooms = hub and hub.rooms
    local rank = hub and hub.rank
    panel:setText(L('Arena de Bombas'))
    panel.roomsTab:setText(L('Salas'))
    panel.rankTab:setText(L('Ranking'))
    panel.roomsTab:setChecked(roomsShown == 'rooms')
    panel.rankTab:setChecked(roomsShown == 'rank')
    panel.roomsView:setVisible(roomsShown == 'rooms')
    panel.rankView:setVisible(roomsShown == 'rank')

    local view = panel.roomsView
    view.about:setText(rooms and (rooms.about or '') or L('Carregando as salas...'))
    view.prize:setText(rooms and rooms.prize or '')
    view.prize:setTooltip(rooms and rooms.rule or '')
    if not roomRows then
        roomRows = {}
        for index = 1, 5 do
            local row = g_ui.createWidget('RoomRow', view.list)
            row.name:setText(L('Sala %d', index))
            roomRows[index] = row
        end
    end
    local mine = rooms and tonumber(rooms.mine) or nil
    for index, row in ipairs(roomRows) do
        local room = rooms and rooms.list and rooms.list[index]
        row:setVisible(room ~= nil or not rooms)
        local text, color = L('...'), '#909090'
        local go = row.go
        if room then
            text, color = roomState(room)
            -- (the line is cut with long names: the whole of it under the mouse)
            row.state:setTooltip((tonumber(room.count) or 0) > 0 and text or '')
            local full = (tonumber(room.count) or 0) >= (tonumber(rooms.max) or 8)
            if room.mine then
                go:setText(L('Sair'))
                go:setEnabled(true)
                go.onClick = function() send('leave') end
            else
                go:setText(full and L('Cheia') or L('Entrar'))
                -- (in a room already: leave it first)
                go:setEnabled(not full and not mine)
                go.onClick = function() roomEnter(index) end
            end
            row:setTooltip(room.state == 'play' and L('Tem uma partida em andamento: quem entra joga a próxima.') or '')
        else
            go:setText(L('Entrar'))
            go:setEnabled(false)
        end
        row.state:setText(text)
        row.state:setColor(color)
    end
    -- in a room: who to call. In none: the room that suits
    view.enter:setText(L('Entrar numa sala'))
    view.enter:setVisible(not mine)
    view.enter:setEnabled(rooms ~= nil)
    view.invitee:setVisible(mine ~= nil)
    view.invite:setVisible(mine ~= nil)
    view.invite:setText(L('Convidar'))
    view.invite:setTooltip(L('Chama um jogador online para a sua sala: ele recebe um aviso com o botão de entrar.'))
    if view.invitee.setPlaceholder then
        view.invitee:setPlaceholder(L('Nome do jogador'))
    end

    view = panel.rankView
    view.weekTitle:setText(L('Semana'))
    view.allTitle:setText(L('Geral'))
    rankRows(view.weekList, rank and rank.week, rank and L('Ninguém jogou nesta semana') or L('Carregando...'))
    rankRows(view.allList, rank and rank.all, rank and L('Ninguém jogou ainda') or '')
    local me = rank and rank.me
    if me then
        view.me:setText(L('Você: %d vitórias em %d partidas na semana · %d no total', tonumber(me.weekWins) or 0, tonumber(me.weekMatches) or 0, tonumber(me.wins) or 0))
    else
        view.me:setText('')
    end
    view.prize:setText(rank and rank.prize or '')
end

-- the countdown of a room about to start, between two answers
local function renderRoomClocks()
    local rooms = hub and hub.rooms
    if not roomRows or not rooms then
        return
    end
    for index, row in ipairs(roomRows) do
        local room = rooms.list and rooms.list[index]
        if room and room.state == 'soon' then
            row.state:setText((roomState(room)))
        end
    end
end

function roomsPage(page)
    roomsShown = page == 'rank' and 'rank' or 'rooms'
    if window then
        renderRooms()
    end
end

function roomEnter(index)
    send('room', tonumber(index) or 0)
end

function roomInvite()
    if not window then
        return
    end
    local input = window.rooms.roomsView.invitee
    local name = trim(input:getText())
    if name == '' then
        input:focus()
        return
    end
    send('invite', name)
    input:clearText()
end

-- the server's invitation: the bar's notice, whose button enters the room
function onInvite(invite)
    if type(invite) ~= 'table' or onWarCharacter() then
        return
    end
    local room = tonumber(invite.room) or 0
    local from = tostring(invite.from or ''):gsub('[^%w \'%-%.]', '')
    local panel = modules.game_brevespanel
    if panel and panel.notify and from ~= '' then
        panel.notify('warroom', L('%s te chamou para a Arena de Bombas (sala %d).', from, room), L('Entrar'), function()
            roomEnter(room)
        end)
    end
end

local function renderStatuses()
    if not window or not hub then
        return
    end
    for _, row in ipairs(window.listBox.list:getChildren()) do
        local event = eventOf(row.key)
        if event then
            local text, color = statusOf(event, true)
            row.status:setText(text)
            row.status:setColor(color)
        elseif row.key == ROOMS then
            local text, color = roomsStatus()
            row.status:setText(text)
            row.status:setColor(color)
        end
    end
    local event = eventOf(chosen)
    if event then
        local text, color = statusOf(event)
        window.detail.status:setText(text)
        window.detail.status:setColor(color)
    end
    renderRoomClocks()
end

local function render()
    if not window then
        return
    end
    window.listBox:setText(L('Um evento por hora'))
    window.close:setText(L('Fechar'))
    local list = window.listBox.list
    list:destroyChildren()
    local events = hub and hub.events or {}
    local hasRooms = hub ~= nil and hub.rooms ~= nil
    -- in a room: its panel is what he came to see
    if hasRooms and hub.rooms.mine and not chosen then
        chosen = ROOMS
    end
    if chosen == ROOMS and not hasRooms and hub then
        chosen = nil
    end
    if chosen ~= ROOMS and not eventOf(chosen) then
        -- the one that is open or running first, else the next to open
        chosen = nil
        local soonest
        for _, event in ipairs(events) do
            if event.open or event.live then
                chosen = chosen or event.key
            end
            if not soonest or (tonumber(event.next) or 0) < (tonumber(soonest.next) or 0) then
                soonest = event
            end
        end
        chosen = chosen or (soonest and soonest.key)
    end
    for _, event in ipairs(events) do
        local row = g_ui.createWidget('EventRow', list)
        row.key = event.key
        row.name:setText(event.name or '')
        row.name:setColor(event.key == chosen and '#ffffff' or '#c0c0c0')
        row.onClick = function()
            chosen = event.key
            addEvent(render)
        end
    end
    if hasRooms or chosen == ROOMS then
        local row = g_ui.createWidget('EventRow', list)
        row.key = ROOMS
        row.name:setText(L('Salas de Bombas'))
        row.name:setColor(chosen == ROOMS and '#ffffff' or '#c0c0c0')
        row.onClick = function()
            chosen = ROOMS
            addEvent(render)
        end
    end
    -- (the list's own focus marks the chosen row; a colour set by hand left
    -- the mark on the row the list had focused by itself)
    for _, row in ipairs(list:getChildren()) do
        if row.key == chosen then
            list:focusChild(row, KeyboardFocusReason)
        end
    end
    -- (four fit the window's width)
    local parts = {}
    for index, opening in ipairs(hub and hub.upcoming or {}) do
        if index <= 4 then
            parts[#parts + 1] = string.format('%s %s', opening.hour or '', opening.name or '')
        end
    end
    window.upcoming:setText(#parts > 0 and L('Próximos: %s', table.concat(parts, L('  ·  '))) or '')
    window.detail:setVisible(chosen ~= ROOMS)
    window.rooms:setVisible(chosen == ROOMS)
    if chosen == ROOMS then
        renderRooms()
    end
    renderStatuses()
    renderDetail()
end

-- the one button of the chosen event
function eventGo()
    local event = eventOf(chosen)
    if not event then
        return
    end
    if event.truco then
        hideEvents()
        if modules.game_truco then
            modules.game_truco.show()
        end
    elseif event.war then
        hideEvents()
        if modules.game_warroom then
            modules.game_warroom.show()
        end
    elseif event.joined then
        send('leave')
    elseif event.open then
        send('join')
        hideEvents()
    elseif event.can then
        -- (the server opens it, puts the player in it and tells everyone)
        send('open', event.key)
        hideEvents()
    end
end

-- the server's answer (minigame.lua's opcode handler)
function onHub(data)
    hub = data
    receivedAt = os.time()
    renderBadge()
    if window and window:isVisible() then
        render()
    end
end

local function tick()
    ticks = ticks + 1
    if not g_game.isOnline() or onWarCharacter() then
        return
    end
    local visible = window and window:isVisible()
    if visible then
        renderStatuses()
    end
    if (visible and ticks % REFRESH_SECONDS == 0) or ticks % QUIET_SECONDS == 0 then
        send('hub')
    end
end

function showEvents()
    if not window or not g_game.isOnline() then
        return
    end
    -- (a war character: the server answers the War Room's window alone)
    if onWarCharacter() then
        if modules.game_warroom then
            modules.game_warroom.show()
        end
        return
    end
    window:show()
    window:raise()
    window:focus()
    if panelButton then
        panelButton:setOn(true)
    end
    render()
    send('hub')
end

function hideEvents()
    if not window then
        return
    end
    window:hide()
    if panelButton then
        panelButton:setOn(false)
    end
end

function toggleEvents()
    if window and window:isVisible() then
        hideEvents()
    else
        showEvents()
    end
end

function eventsGameStart()
    hub, chosen = nil, nil
    -- (the badge of the character before this one would stay: a war
    -- character never asks for the list)
    renderBadge()
    if not panelButton and modules.game_brevespanel then
        panelButton = modules.game_brevespanel.addFeature('warroom', toggleEvents)
    end
    if not tickEvent then
        tickEvent = cycleEvent(tick, 1000)
    end
    -- once, quietly, for the bar's badge; each client at its own moment
    scheduleEvent(function()
        if g_game.isOnline() and not hub and not onWarCharacter() then
            send('hub')
        end
    end, g_game.spreadDelay and g_game.spreadDelay(3000, 7000) or 3000)
end

function eventsGameEnd()
    hideEvents()
    hub = nil
    renderBadge()
end

function initEvents()
    window = g_ui.displayUI('events')
    window:hide()
    window:setText(L('Eventos'))
    if g_game.isOnline() then
        eventsGameStart()
    end
end

function terminateEvents()
    roomRows = nil
    if tickEvent then
        removeEvent(tickEvent)
        tickEvent = nil
    end
    if panelButton then
        panelButton:destroy()
        panelButton = nil
    end
    if window then
        window:destroy()
        window = nil
    end
end
