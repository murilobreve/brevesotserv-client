-- Eventos: the window of the server's events (the owner, 2026-11-29: the
-- bar's button says Eventos, and inside it the Bomb Arena and football, one
-- opening each hour; the War Room closed on 2026-12-31, and its row comes back
-- with the server's). A game that is not open can be opened by
-- the player himself for a fee (`fee`, `can`, `why`, `rule` of its row). The server answers `{ hub = 1, events,
-- upcoming }` on the minigames' opcode (scripts/minigames/00_core.lua,
-- M.sendHub); minigame.lua hands it here. An open game's row says whether
-- this player may join it (`blocked`, the server's reason; `full`), who
-- opened it (`opener`) and how to leave it (`leave`); a closed one, how the
-- last one ended (`last`, `lastMine`). The server pushes the answer to every
-- client when an event opens, which the bar's notice tells.
--
-- A game of the minigames is joined from here (the same as !evento); the War
-- Room keeps its own window (modules/game_warroom), opened from its row. On
-- the account's war character the server answers the War Room's window
-- alone, so the bar's button opens that one.
--
-- The window is a list (the owner, 2026-12-23: "deixa mais simples sem muito
-- texto, so fala a hora q abre"): a row is a picture, a name and the hour it
-- opens in the player's own time, or "Aberto agora" and the button to go.
-- Prize, players and rules are on the event's page, a click away.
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
local onlineAt = 0 -- when the character came in

local window
local hub -- the server's last answer
local receivedAt = 0
local chosen -- nil: the list; a key: that event's page (ROOMS: the Bomb Arena's rooms)
local ROOMS = 'rooms'
local roomsShown = 'rooms' -- the page of the rooms' panel: 'rooms' or 'rank'
-- each row's picture (32 px items of the game): the war's sword, the Bomb
-- Arena's barrel, its rooms' bonus rune, the ball, the poker's chips; the
-- Truco's is three cards of its own deck (tools/minigames/truco_icon.py)
local PICTURES = { war = 3264, bomb = 60151, [ROOMS] = 60607, ball = 2990, poker = 60432 }
local IMAGES = { truco = '/game_minigame/images/truco' }
-- (events.otui) the window is as tall as its rows, and never less than Bosses and
-- Quests, the other pages of its door. FRAME: the window without its list
local ROW_HEIGHT, LEAST_HEIGHT, FRAME = 54, 536, 93
local roomRows -- the five rows of the rooms' list, made once
local tickEvent
local ticks = 0
local panelButton
-- the list's keys as its rows were made: made again only when they change
-- (every answer remade them, every five seconds, and the mouse's mark
-- blinked under the pointer)
local listKeys
-- a button that sends the player somewhere (Participar, Abrir agora, a
-- room's Entrar) closes the window when the answer says he is there, not
-- at the click: a refused one leaves the window with the reason in it
local pendingClose, pendingAt = nil, 0
local wasOpen = {} -- key -> true while the event is open (the bar's notice, once)
local inviteNote -- { ok, text }: the server's answer to Convidar, kept while in the room
local leaveBox
local render -- (the whole window; defined below the parts it draws)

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

-- (notice = 1: this client shows an opening event in the bar's corner
-- notice, so the server may leave out its "[Evento] ... vai começar" line:
-- one event, one channel, the owner's Phase 1 of 2026-12-06)
local function send(action, key)
    local protocol = g_game.getProtocolGame()
    if protocol then
        protocol:sendExtendedOpcode(OPCODE, json.encode({ action = action, key = key, notice = 1 }))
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
    return string.format('%dmin %02ds', math.floor(seconds / 60), seconds % 60)
end

local function eventNow()
    for _, event in ipairs(hub and hub.events or {}) do
        if (event.live or event.open) and not event.truco and not event.blocked then
            return event
        end
    end
    return nil
end

-- the next opening he can enter at his level (the War Room opens at 50)
local function nextOpening()
    for _, opening in ipairs(hub and hub.upcoming or {}) do
        local shut = false
        for _, event in ipairs(hub.events or {}) do
            shut = shut or event.key == opening.key and event.war and event.blocked ~= nil
        end
        if not shut then
            return opening
        end
    end
    return nil
end

---The next opening, for the page Hoje: "Futebol às 05:00", or nil.
function nextEvent()
    -- (one he can enter right now comes first)
    local now = eventNow()
    if now then
        return L(now.live and '%s: valendo agora' or '%s: inscrições abertas', now.name), true
    end
    local opening = nextOpening()
    if not opening or not opening.name then
        return nil
    end
    return L('%s às %s', opening.name, opening.hour or '?')
end

-- the page Hoje's "Próximo evento": the window opens on that one
function selectNext()
    local opening = eventNow() or nextOpening()
    if opening and opening.key then
        chosen = opening.key
        if window and window:isVisible() then
            render()
        end
    end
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

-- what an event is, in one line, on its page (the server's own text for one
-- this client does not know)
local ABOUT = {
    war = 'Todos começam iguais e ninguém perde nada. Aberta para treino o dia todo; na hora marcada, vale prêmio.',
    bomb = 'Solte bombas, quebre as caixas e fuja da explosão. O último de pé vence.',
    ball = 'Futebol com bola no pé, carrinho e chute. Sozinho, você joga contra um bot; com mais gente, só jogadores.',
    truco = 'Truco paulista, 1 contra 1 ou em duplas. Só entre jogadores.',
    poker = 'Texas Hold\'em, até 9 na mesa. Sempre valendo gold, só entre jogadores.',
}

local WEEKDAYS = { 'domingo', 'segunda', 'terça', 'quarta', 'quinta', 'sexta', 'sábado' }

-- when an event opens, in the player's own time: "hoje", "21:00". The server
-- sends the seconds left, so its hour never needs a time zone here
local function whenOf(event)
    local at = receivedAt + (tonumber(event.next) or 0)
    at = math.floor(at / 60 + 0.5) * 60
    local day, now = os.date('*t', at), os.date('*t')
    local word
    if day.yday == now.yday and day.year == now.year then
        word = 'hoje'
    else
        local tomorrow = os.date('*t', os.time({ year = now.year, month = now.month, day = now.day + 1, hour = 12 }))
        word = day.yday == tomorrow.yday and 'amanhã' or WEEKDAYS[day.wday]
    end
    return L(word), string.format('%02d:%02d', day.hour, day.min)
end

-- The events of the hours for their room (game_shaders/horizon.lua draws the
-- clock round the next one's portal, game_tplabels writes its hour under it):
-- { { key, wait = seconds until it opens, hour = "21:00", open } }; nil until
-- the server's first answer. coming(): the events of the next hours, the soonest
-- first, { { key, wait } }: one opens at every hour, and the Bomb Arena comes
-- many times.
function coming()
    if not hub then
        return nil
    end
    -- (the first of them opens with the hour, as the nearest event does)
    local first
    for _, event in ipairs(hub.events or {}) do
        local wait = not event.truco and tonumber(event.next)
        first = wait and math.min(first or wait, wait) or first
    end
    local list, gone = {}, os.time() - receivedAt
    for index, opening in ipairs(first and hub.upcoming or {}) do
        local wait = first + (index - 1) * 3600 - gone
        if wait >= 0 then
            list[#list + 1] = { key = opening.key, wait = wait }
        end
    end
    return list
end

function openings()
    if not hub then
        return nil
    end
    local list = {}
    for _, event in ipairs(hub.events or {}) do
        if tonumber(event.next) and not event.truco then -- (truco and poker have no hour)
            list[#list + 1] = event
        end
    end
    for index, event in ipairs(list) do
        local _, hour = whenOf(event)
        -- (an answer from before the hour: when it comes again)
        local wait = tonumber(event.next) - (os.time() - receivedAt)
        for _, opening in ipairs(wait < 0 and coming() or {}) do
            wait = wait < 0 and opening.key == event.key and opening.wait or wait
        end
        list[index] = { key = event.key, wait = wait, hour = hour, open = event.open ~= nil or event.war ~= nil and event.live ~= nil }
    end
    return list
end

-- the server's reason for a closed door, in the few words a row has room for
local function shortReason(event)
    if event.full then
        return L('Lotado')
    end
    local why = tostring(event.blocked or '')
    local level = (event.war or event.truco) and why:match('level (%d+)')
    if level then
        return L('Abre no level %s', level)
    elseif event.fight then
        return L('Saia do combate')
    elseif why:find('sala', 1, true) and why:find('Bombas', 1, true) then
        return L('Saia da sua sala')
    elseif why:find('Taverna', 1, true) then
        return L('Saia da taverna')
    end
    return L('Fechado para você')
end

-- The one thing a row says at its right: { day, hour } while it is closed;
-- { open = its words, go = the button's } when he can go now; { why } when he
-- cannot. `order`: what he can enter now, then by the hour (one above his
-- level too, by its own), then what has no hour and is shut to him.
local function stateOf(event)
    if event.truco then
        if event.blocked then
            return { why = shortReason(event), order = 200000 }
        end
        return { open = L('Aberto agora'), go = L('Jogar'), order = -1 }
    elseif event.war and event.blocked then
        -- (its next hour too, in the place of the others')
        local day, hour = whenOf(event)
        return { why = shortReason(event), day = day, hour = hour, order = tonumber(event.next) or 0 }
    elseif event.war and event.live then
        return { open = L('Aberto agora'), go = L('Entrar'), order = -2 }
    elseif event.joined then
        return { open = event.open and L('Você está inscrito') or L('Você está jogando'), order = -3 }
    elseif event.open then
        if event.full or event.blocked then
            return { why = shortReason(event), order = 0 }
        end
        return { open = L('Aberto agora'), go = L('Entrar'), order = -2 }
    end
    local day, hour = whenOf(event)
    return { day = day, hour = hour, order = tonumber(event.next) or 0 }
end

local function roomsState()
    local mine = hub and hub.rooms and hub.rooms.mine
    if mine then
        return { open = L('Você está na sala %d', tonumber(mine) or 0), order = -4 }
    end
    return { open = L('Aberto agora'), go = L('Jogar'), order = -1.5 }
end

-- `size`: 36 in a row, 72 on the event's page
local function setPicture(box, key, size)
    local image = IMAGES[key]
    box.item:setVisible(not image)
    box.image:setVisible(image ~= nil)
    if image then
        box.image:setImageSource(image .. size)
    else
        box.item:setItemId(PICTURES[key] or 0)
    end
end

local function renderBadge()
    local panel = modules.game_brevespanel
    if not panel or not panel.setFeatureState then
        return
    end
    local text, color
    for _, event in ipairs(hub and hub.events or {}) do
        if event.joined then
            -- (he is in it: ABERTO read as if he still had to join)
            text, color = L('INSCRITO'), '#60f860'
            break
        elseif event.open then
            text, color = L('ABERTO'), '#f7a55f'
        elseif event.live and not text and not event.blocked then
            text, color = L('AO VIVO'), '#e8c77a'
        end
    end
    panel.setFeatureState('warroom', text, color)
end

-- a fact of the page ("Prêmio"  "..."); an empty one takes no room
local function fact(widget, name, text, color)
    text = text or ''
    widget.name:setText(name)
    widget.value:setText(text)
    widget.value:setColor(color or '#c0c0c0')
    widget:setVisible(text ~= '')
    widget:setHeight(text ~= '' and math.max(16, widget.value:getTextSize().height) or 0)
    widget:setMarginTop(text ~= '' and 10 or 0)
end

local howShown = false

-- the page of one event: what it is in a line, the prize, and one button
local renderDetail
renderDetail = function()
    local detail = window.detail
    local event = eventOf(chosen)
    if not event then
        return
    end
    setPicture(detail.picture, event.key, 72)
    detail.name:setText(event.name or '')
    local closed = not event.war and not event.truco and not event.open and not event.live and not event.joined
    -- its state under the name, as the row says it (with the clock of one
    -- about to start)
    local s = stateOf(event)
    local line, color
    if (event.open or event.live) and event.left then
        line = L(event.open and 'Começa em %s' or 'Termina em %s', clock(left(event.left)))
        color = '#60f860'
        if s.why then
            line, color = s.why, '#f7a55f'
        end
    elseif s.why then
        line, color = s.why, '#f7a55f'
    elseif s.open then
        line, color = s.open, '#60f860'
    else
        line, color = L(event.war and 'Vale prêmio %s às %s' or 'Abre %s às %s', s.day, s.hour), '#ffffff'
    end
    if s.why and s.hour then
        line = L('%s. Vale prêmio %s às %s', s.why, s.day, s.hour)
    end
    detail.when:setText(line)
    detail.when:setColor(color)

    detail.about:setText(howShown and (event.how or '') or ABOUT[event.key] and L(ABOUT[event.key]) or event.about or '')
    local prize = event.prize or ''
    fact(detail.prize, L('Prêmio'), prize ~= '' and (prize:sub(1, 1):upper() .. prize:sub(2)) or '')
    local players = tonumber(event.players) or 0
    local count
    if event.truco or event.war then
        count = players > 0 and L('%d agora', players) or ''
    elseif event.open or event.live then
        count = L('%d de %d', players, event.max or 0)
    else
        count = L('de %d a %d', event.min or 0, event.max or 0)
    end
    fact(detail.players, L('Jogadores'), count)
    -- a game out of its hours: how the last one ended, his own gold green
    local last = closed and event.last or ''
    if last ~= '' then
        -- ("Última partida (há 12 min): Kaito venceu." -> "Kaito venceu (há 12 min).")
        local when, what = last:match('(%b()):%s*(.+)$')
        if what then
            last = what:gsub('%.$', '') .. ' ' .. when .. '.'
        end
        if event.lastMine then
            last = last .. ' ' .. event.lastMine
        end
    end
    fact(detail.last, L('Última'), last, event.lastMine and '#60f860' or '#c0c0c0')

    -- how to play, in the place of the line that says what it is
    detail.how:setVisible((event.how or '') ~= '')
    detail.how:setText(howShown and L('Voltar ao resumo') or L('Como jogar'))
    detail.how.onClick = function()
        howShown = not howShown
        addEvent(function()
            if window and eventOf(chosen) then
                renderDetail()
            end
        end)
    end

    -- the page's button; a second, quiet one where there is another way in
    local go, other, note = detail.go, detail.other, ''
    go:setVisible(true)
    go:setEnabled(true)
    go:setTooltip('')
    other:setVisible(false)
    other:setEnabled(true)
    other:setTooltip('')
    if event.truco then
        go:setText(L('Jogar'))
        go:setVisible(not event.blocked)
        go.onClick = eventGo
    elseif event.war then
        go:setText(event.live and L('Entrar') or L('Treinar agora'))
        go:setVisible(not event.blocked)
        go.onClick = eventGo
    elseif event.joined then
        -- (who leaves a game under way is paid nothing)
        go:setText(L('Sair do evento'))
        go.onClick = eventGo
        note = event.live and L('Quem sai no meio da partida não ganha nada.') or ''
    elseif event.open then
        go:setText(L('Entrar'))
        go:setVisible(not event.full and not event.blocked)
        go.onClick = eventGo
        note = event.blocked or ''
    else
        -- closed: play now for nothing (a room, a friendly match), or pay to
        -- open the event itself
        local free = event.key == 'bomb' and hub.rooms ~= nil or event.free ~= nil
        -- (under the level that may open one, the offer is no news to him)
        local pay = event.fee and not event.live and not tostring(event.why or ''):find('level', 1, true)
        go:setVisible(free or pay or false)
        if free then
            go:setText(event.key == 'ball' and L('Jogar agora, sem prêmio') or L('Jogar agora numa sala'))
            go.onClick = freeGo
        end
        if pay then
            local button = free and other or go
            button:setVisible(true)
            button:setText(L('Abrir por %s gold', shortGold(event.fee)))
            button:setEnabled(event.can and true or false)
            button:setTooltip(event.rule or '')
            button.onClick = eventGo
            note = not event.can and event.why or ''
        end
    end
    detail.note:setText(note)
end

-- ---------------------------------------------------------------- the rooms

-- what a room is doing (a word in its colour) and who is in it
local function roomState(room)
    local names = table.concat(type(room.names) == 'table' and room.names or {}, ', ')
    if room.state == 'play' then
        return L('Em partida'), '#60f860', names
    elseif room.state == 'soon' then
        -- (Space in the arena: ready; with everyone ready it starts sooner)
        return L('Começa em %s · prontos %d/%d', clock(left(room.left)), tonumber(room.ready) or 0, tonumber(room.count) or 0), '#f7a55f', names
    elseif room.state == 'wait' then
        return L('Esperando mais um'), '#f7a55f', names
    end
    return L('Vazia'), '#909090', ''
end

local function rankRows(list, rows, empty)
    list:destroyChildren()
    rows = type(rows) == 'table' and rows or {}
    if #rows == 0 then
        -- (the empty list says so in its middle, whole)
        local note = g_ui.createWidget('Label', list)
        note:setFont('verdana-11px-antialised')
        note:setColor('#909090')
        note:setTextWrap(true)
        note:setTextAlign(AlignCenter)
        note:setHeight(70)
        note:setText(empty)
        return
    end
    local me = g_game.getCharacterName and g_game.getCharacterName() or ''
    for place, entry in ipairs(rows) do
        local row = g_ui.createWidget('EventsRankRow', list)
        if place % 2 == 0 then
            row:setBackgroundColor('#ffffff0a')
        end
        row.place:setText(place .. '.')
        row.name:setText(entry.name or '')
        row.wins:setText(tostring(tonumber(entry.wins) or 0))
        local color = entry.name == me and '#60f860' or (place <= 3 and '#ffffff' or '#c0c0c0')
        row.name:setColor(color)
        row.wins:setColor(color)
        row.place:setColor(place <= 3 and '#dfdfdf' or '#909090')
        row:setTooltip(L('%s: %d vitórias em %d partidas', entry.name or '', tonumber(entry.wins) or 0, tonumber(entry.matches) or 0))
    end
end

local function renderRooms()
    local panel = window.rooms
    local rooms = hub and hub.rooms
    local rank = hub and hub.rank
    -- (not "Arena de Bombas": that is the hour's event, a row of its own)
    panel.roomsTab:setText(L('Salas'))
    panel.rankTab:setText(L('Ranking'))
    panel.roomsTab:setChecked(roomsShown == 'rooms')
    panel.rankTab:setChecked(roomsShown == 'rank')
    panel.roomsView:setVisible(roomsShown == 'rooms')
    panel.rankView:setVisible(roomsShown == 'rank')

    local view = panel.roomsView
    view.about:setText(rooms and L('Entre e chame alguém. Com dois na sala, a partida começa.') or L('Carregando as salas...'))
    view.prize:setText(rooms and rooms.prize or '')
    -- (the rules under the (i): "passe o mouse aqui" said a line had a tooltip)
    view.rule:setVisible(rooms ~= nil and (rooms.rule or '') ~= '')
    view.rule:setTooltip(rooms and rooms.rule or '')
    if not roomRows then
        roomRows = {}
        for index = 1, 5 do
            local row = g_ui.createWidget('EventsRoomRow', view.list)
            row.name:setText(L('Sala %d', index))
            roomRows[index] = row
        end
    end
    local mine = rooms and tonumber(rooms.mine) or nil
    local max = rooms and tonumber(rooms.max) or 8
    for index, row in ipairs(roomRows) do
        local room = rooms and rooms.list and rooms.list[index]
        row:setVisible(room ~= nil or not rooms)
        local text, color, names = L('...'), '#909090', ''
        local go = row.go
        local count = room and tonumber(room.count) or 0
        if room then
            text, color, names = roomState(room)
            -- (the names are cut when long: the whole of them under the mouse)
            row.names:setTooltip(count > 0 and names or '')
            local full = count >= max
            if room.mine then
                go:setText(L('Sair'))
                go:setEnabled(true)
                go:setTooltip(L('Sair da sala (o mesmo que !sair)'))
                go.onClick = function() roomLeave() end
            else
                go:setText(full and L('Cheia') or L('Entrar'))
                -- (in a room already: leave it first)
                go:setEnabled(not full and not mine)
                go:setTooltip(mine and L('Saia da sua sala primeiro') or '')
                go.onClick = function() roomEnter(index) end
            end
            row:setTooltip(room.state == 'play' and L('Tem uma partida em andamento: quem entra joga a próxima.') or '')
        else
            go:setText(L('Entrar'))
            go:setEnabled(false)
        end
        row:setOn(room ~= nil and room.mine ~= nil)
        row.state:setText(text)
        row.state:setColor(color)
        row.names:setText(names)
        row.names:setColor(count > 0 and '#c0c0c0' or '#707070')
        row.count:setText(room and string.format('%d/%d', count, max) or '')
    end
    -- in a room: who to call, and the way out. In none: the room that suits
    view.enter:setText(L('Entrar numa sala livre'))
    view.enter:setTooltip(L('Entra na sala que já tem alguém esperando, ou numa vazia'))
    view.enter:setVisible(not mine)
    view.enter:setEnabled(rooms ~= nil)
    view.inviteCaption:setVisible(mine ~= nil)
    view.inviteCaption:setText(L('Chamar um jogador para a sala %d:', mine or 0))
    view.invitee:setVisible(mine ~= nil)
    view.invite:setVisible(mine ~= nil)
    view.leave:setVisible(mine ~= nil)
    view.leave:setText(L('Sair da sala'))
    -- the answer to Convidar: the field is emptied only when it went
    if rooms and type(rooms.note) == 'table' then
        inviteNote = { ok = rooms.note.ok and true or false, text = tostring(rooms.note.text or '') }
        -- (once: this answer is drawn again on a change of page)
        rooms.note = nil
        if inviteNote.ok then
            view.invitee:clearText()
        end
    end
    if not mine then
        inviteNote = nil
    end
    view.inviteNote:setVisible(inviteNote ~= nil)
    view.inviteNote:setText(inviteNote and inviteNote.text or '')
    view.inviteNote:setColor(inviteNote and (inviteNote.ok and '#60f860' or '#f75f5f') or '#909090')
    view.invite:setText(L('Convidar'))
    view.invite:setTooltip(L('Chama um jogador online para a sua sala: ele recebe um aviso com o botão de entrar.'))
    if view.invitee.setPlaceholder then
        view.invitee:setPlaceholder(L('Nome do jogador'))
    end

    view = panel.rankView
    view.weekTitle:setText(L('Esta semana'))
    view.allTitle:setText(L('Desde o início'))
    for _, head in ipairs({ view.weekHead, view.allHead }) do
        head:setText(L('#     Jogador'))
        head.wins:setText(L('Vitórias'))
    end
    rankRows(view.weekList, rank and rank.week, rank and L('Ninguém venceu nesta semana ainda: entre numa sala e seja o primeiro.') or L('Carregando...'))
    rankRows(view.allList, rank and rank.all, rank and L('Ninguém venceu ainda.') or '')
    local me = rank and rank.me
    view.meBox:setVisible(me ~= nil)
    if me then
        view.meBox.me:setText(L('Você: %d vitórias em %d partidas na semana · %d no total', tonumber(me.weekWins) or 0, tonumber(me.weekMatches) or 0, tonumber(me.wins) or 0))
    else
        view.meBox.me:setText('')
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

-- `select`: the rooms' row chosen too (the Bomb Arena's "Jogar agora numa sala")
function roomsPage(page, select)
    roomsShown = page == 'rank' and 'rank' or 'rooms'
    if not window then
        return
    end
    if select then
        chosen = ROOMS
        render()
    else
        renderRooms()
    end
end

-- (the window closes when the answer has him in the room: it stood over the
-- arena, where a match may start in seconds)
local function expect(key)
    if window and window:isVisible() then
        pendingClose, pendingAt = key, os.time()
    end
end

function roomEnter(index)
    expect(ROOMS)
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
    -- the field let go of the keyboard: it kept Space (ready, a barrel)
    -- until a click on the map. Emptied when the answer says it went
    input:getParent():focusChild(nil, ActiveFocusReason)
end

-- the room's way out (the same as !sair)
function roomLeave()
    send('leave')
end

-- the name's field of the room's call, ready to type (the HUD's "Chamar alguém")
function focusInvite()
    if window and window:isVisible() and chosen == ROOMS then
        local input = window.rooms.roomsView.invitee
        if input:isVisible() then
            input:focus()
        end
    end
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

-- what a click on a row's button does: the same as its page's
local function goTo(key)
    chosen = key
    if key == ROOMS then
        addEvent(render)
        return
    end
    eventGo()
    -- (it is on its way, or the reason comes as a message: the list stays)
    chosen = nil
end

local function fillRow(row, key)
    local event = eventOf(key)
    local s = key == ROOMS and roomsState() or stateOf(event)
    row.name:setText(key == ROOMS and L('Salas de Bombas') or event.name or '')
    row.name:setColor(s.why and '#909090' or '#ffffff')
    row.picture:setOpacity(s.why and 0.5 or 1)
    row.hour:setText(s.hour or '')
    row.day:setText(s.day or '')
    row.go:setVisible(s.go ~= nil)
    row.go:setText(s.go or '')
    row.state:setText(s.open or s.why or '')
    row.state:setColor(s.open and '#60f860' or '#f7a55f')
    -- (beside the button or the hour; alone, at the row's end)
    row.state:setMarginRight(s.go and 108 or s.hour and 130 or 14)
    row:setTooltip(s.why and event and event.blocked or '')
end

local function renderStatuses()
    if not window or not hub then
        return
    end
    if chosen == nil then
        for _, row in ipairs(window.list:getChildren()) do
            if row.key == ROOMS or eventOf(row.key) then
                fillRow(row, row.key)
            end
        end
    elseif eventOf(chosen) then
        renderDetail()
    end
    renderRoomClocks()
end

function render()
    if not window then
        return
    end
    window.close:setText(L('Fechar'))
    window.back:setText(L('Voltar'))
    local events = hub and hub.events or {}
    local hasRooms = hub ~= nil and hub.rooms ~= nil
    if hub and (chosen == ROOMS and not hasRooms or chosen ~= ROOMS and not eventOf(chosen)) then
        chosen = nil
    end
    local order, keys = {}, {}
    for index, event in ipairs(events) do
        keys[#keys + 1] = event.key
        order[event.key] = stateOf(event).order + index / 100
    end
    if hasRooms then
        keys[#keys + 1] = ROOMS
        order[ROOMS] = roomsState().order
    end
    table.sort(keys, function(a, b)
        return order[a] < order[b]
    end)
    local signature = table.concat(keys, ',')
    local list = window.list
    if signature ~= listKeys then
        listKeys = signature
        list:destroyChildren()
        local bar = modules.game_brevespanel
        window:setHeight((bar and bar.getHubRoom and bar.getHubRoom(window) or 0) + math.max(LEAST_HEIGHT, FRAME + #keys * ROW_HEIGHT))
        for _, key in ipairs(keys) do
            local row = g_ui.createWidget('EventsListRow', list)
            row.key = key
            setPicture(row.picture, key, 36)
            row.onClick = function()
                chosen, howShown = key, false
                addEvent(render)
            end
            row.go.onClick = function()
                goTo(key)
            end
        end
    end
    window.loading:setText(hub and '' or L('Carregando os eventos...'))
    list:setVisible(chosen == nil)
    window.detail:setVisible(chosen ~= nil and chosen ~= ROOMS)
    window.rooms:setVisible(chosen == ROOMS)
    window.back:setVisible(chosen ~= nil)
    window:setText(chosen == ROOMS and L('Salas de Bombas') or L('Eventos'))
    if chosen == ROOMS then
        renderRooms()
    end
    renderStatuses()
end

---Back to the list (the window's "Voltar").
function eventsBack()
    chosen = nil
    render()
end

local function closeLeaveBox()
    if leaveBox then
        leaveBox:destroy()
        leaveBox = nil
    end
end

-- the one button of the chosen event
-- the button beside it: football for nothing, else the Bomb Arena's rooms
function freeGo()
    local event = eventOf(chosen)
    if event and event.key == 'ball' then
        expect('ball')
        send('free', 'ball')
    else
        roomsPage('rooms', true)
    end
end

function eventGo()
    local event = eventOf(chosen)
    if not event then
        return
    end
    if event.joined and event.live then
        -- under way, leaving costs the prize: asked first
        closeLeaveBox()
        local leave = function()
            closeLeaveBox()
            send('leave')
        end
        leaveBox = displayGeneralBox(L('Sair do evento'), L('Quem sai no meio da partida não ganha nada. Sair mesmo assim?'), {
            { text = L('Sair'), callback = leave },
            { text = L('Ficar'), callback = closeLeaveBox },
            anchor = AnchorHorizontalCenter,
        }, leave, closeLeaveBox)
        return
    end
    if event.truco then
        hideEvents()
        -- (the poker is a row like the Truco's: always open, in the tavern)
        local cards = event.poker and modules.game_poker or modules.game_truco
        if cards then
            cards.show()
        end
    elseif event.war then
        hideEvents()
        if modules.game_warroom then
            modules.game_warroom.show()
        end
    elseif event.joined then
        send('leave')
    elseif event.open then
        expect(event.key)
        send('join')
    elseif event.can then
        -- (the server opens it, puts the player in it and tells everyone)
        expect(event.key)
        send('open', event.key)
    end
end

-- (the colours of their lines beside the chat too: game_textmessage)
local ACCENTS = { ball = '#7be37b', bomb = '#ffc94d' }

-- an event that opened since the last answer: the bar's notice, with the
-- button that joins it (the server pushes the answer to every client when
-- one opens; closed, the window asks only once a minute)
local function notifyOpened()
    local panel = modules.game_brevespanel
    local player = g_game.getLocalPlayer()
    -- (in the events' room the portal says it: game_tplabels, "Aberto agora")
    local room, pos = modules.game_shaders and modules.game_shaders.HorizonMap, player and player:getPosition()
    local there = room and pos and pos.z == room.z and math.abs(pos.x - room.x) < 30 and math.abs(pos.y - room.y) < 30
    local told = there or window and window:isVisible()
    local open = {}
    for _, event in ipairs(hub and hub.events or {}) do
        if event.open and not event.war and not event.truco then
            open[event.key] = true
            if event.key == 'bomb' and not wasOpen.bomb then
                warmArena()
            end
            -- (not in a room or at the tavern: he could not join from there)
            -- (nor in the first minutes of a new character: it hid the hunt)
            local rookie = player and player:getLevel() < 20 and os.time() - onlineAt < 900
            local can = not rookie and not event.joined and not event.full and (not event.blocked or event.fight)
            if not wasOpen[event.key] and can and not told and not onWarCharacter() and panel and panel.notify then
                local text = (event.name or '') .. '\n' .. (event.opener and L('%s abriu! Começa em %s.', event.opener, clock(left(event.left)))
                    or L('Abriu! Começa em %s.', clock(left(event.left))))
                panel.notify('warroom', text, L('Participar'), function()
                    send('join')
                end, nil, nil, nil, nil, nil, ACCENTS[event.key])
            end
        end
    end
    wasOpen = open
end

-- the server's answer (minigame.lua's opcode handler)
function onHub(data)
    hub = data
    receivedAt = os.time()
    renderBadge()
    notifyOpened()
    -- the place a button sent him to: he is there, or the window stays with
    -- the reason (a few seconds at most)
    if pendingClose then
        local there
        if pendingClose == ROOMS then
            there = hub.rooms ~= nil and hub.rooms.mine ~= nil
        else
            local event = eventOf(pendingClose)
            there = event ~= nil and event.joined ~= nil
        end
        if there then
            pendingClose = nil
            hideEvents()
            return
        elseif os.time() - pendingAt > 3 then
            pendingClose = nil
        end
    end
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
    pendingClose = nil
    -- (the next time it opens on the list)
    chosen, howShown = nil, false
    closeLeaveBox()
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
    onlineAt = os.time()
    hub, chosen, wasOpen, inviteNote = nil, nil, {}, nil
    -- (the badge of the character before this one would stay: a war
    -- character never asks for the list)
    renderBadge()
    if not panelButton and modules.game_brevespanel then
        panelButton = modules.game_brevespanel.addFeature('warroom', toggleEvents)
    end
    -- the tabs Bosses, Quests and Eventos under the title bar
    if window and modules.game_brevespanel and modules.game_brevespanel.attachHub then
        modules.game_brevespanel.attachHub(window, 'warroom', hideEvents)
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
    if g_game.isOnline() then
        eventsGameStart()
    end
end

function terminateEvents()
    roomRows, listKeys = nil, nil
    closeLeaveBox()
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
