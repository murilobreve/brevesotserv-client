-- Eventos: the window of the server's events (the owner, 2026-11-29: the
-- bar's button says Eventos, and inside it the War Room, the Bomb Arena and
-- football, one opening each hour). A game that is not open can be opened by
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
local chosen -- the key of the row picked (ROOMS: the Bomb Arena's rooms)
local ROOMS = 'rooms'
local roomsShown = 'rooms' -- the page of the rooms' panel: 'rooms' or 'rank'
-- each row's picture (32 px items of the game): the war's sword, the Bomb
-- Arena's barrel, its rooms' bonus rune, the ball, the tavern's mug
local PICTURES = { war = 3264, bomb = 60151, [ROOMS] = 3192, ball = 2990, truco = 2880, poker = 60432 }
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

-- a row's countdown, short enough for the list ("em 35min 0" was cut)
local function inMinutes(seconds)
    local minutes = math.max(1, math.ceil(seconds / 60))
    if minutes >= 60 then
        return string.format('em %dh%02d', math.floor(minutes / 60), minutes % 60)
    end
    return string.format('em %dmin', minutes)
end

local function eventNow()
    for _, event in ipairs(hub and hub.events or {}) do
        if (event.live or event.open) and not event.truco and not event.blocked then
            return event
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
    local opening = hub and hub.upcoming and hub.upcoming[1]
    if not opening or not opening.name then
        return nil
    end
    return L('%s às %s', opening.name, opening.hour or '?')
end

-- the page Hoje's "Próximo evento": the window opens on that one
function selectNext()
    local opening = eventNow() or hub and hub.upcoming and hub.upcoming[1]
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

-- what is said of an event's state, and its colour; `short` for a row of
-- the list, which has no room for the countdown of an open event
local function statusOf(event, short)
    if event.truco then
        -- the tavern is always open (a row of the list has ~190 px: the
        -- long texts were cut there, "... 2 partidas agor")
        local games, players = tonumber(event.games) or 0, tonumber(event.players) or 0
        if games > 0 then
            if short then
                return games == 1 and L('1 partida agora') or L('%d partidas agora', games), '#60f860'
            end
            return games == 1 and L('Sempre aberto · 1 partida agora') or L('Sempre aberto · %d partidas agora', games), '#60f860'
        end
        if short then
            return players > 0 and L('Aberto · %d na taverna', players) or L('Sempre aberto'), '#60f860'
        end
        return players > 0 and L('Sempre aberto · %d na taverna', players) or L('Sempre aberto'), '#60f860'
    end
    if event.war then
        -- the island is always open for practice; its hour is a round with
        -- a prize (it read "Abre às ..." in grey, as if shut)
        if event.live then
            if short then
                return L('Rodada valendo'), '#60f860'
            end
            return L('Rodada com prêmio valendo · termina em %s', clock(left(event.left))), '#60f860'
        end
        if event.blocked then
            return L('Rodada às %s', event.hour or '?'), '#909090'
        end
        if short then
            return L('Treino livre · rodada %s', event.hour or '?'), '#60f860'
        end
        return L('Treino livre agora · rodada com prêmio às %s (%s)', event.hour or '?', inMinutes(left(event.next))), '#60f860'
    end
    if event.joined then
        if event.open then
            return L(short and 'Inscrito · começa em %s' or 'Você está inscrito · começa em %s', clock(left(event.left))), '#60f860'
        end
        return L('Você está jogando'), '#60f860'
    end
    if short and event.live then
        return L('Em andamento'), '#f7a55f'
    elseif short and event.open then
        return L('Inscrições abertas'), '#f7a55f'
    end
    if event.live then
        if event.left then
            return L('Valendo agora · termina em %s', clock(left(event.left))), '#60f860'
        end
        return L('Valendo agora'), '#60f860'
    elseif event.open then
        if event.opener then
            return L('Aberto por %s · começa em %s', event.opener, clock(left(event.left))), '#f7a55f'
        end
        return L('Inscrições abertas · começa em %s', clock(left(event.left))), '#f7a55f'
    end
    return L('Abre às %s (%s)', event.hour or '?', inMinutes(left(event.next))), '#909090'
end

-- the state on top of the chosen event: a word in its colour, and the line
-- under it (its clock, who opened it, how many are in)
local function headOf(event)
    local players = tonumber(event.players) or 0
    if event.truco then
        local games = tonumber(event.games) or 0
        local sub = players > 0 and L(event.poker and '%d à mesa' or '%d na taverna', players) or L('Sente e jogue: tem sempre alguém na taverna')
        if games > 0 then
            sub = (games == 1 and L('1 partida agora') or L('%d partidas agora', games)) .. L(' · ') .. sub
        end
        return L('Sempre aberto'), '#60f860', sub
    end
    if event.war then
        if event.live then
            return L('Rodada com prêmio valendo'), '#60f860', L('%d na arena agora', players), left(event.left), L('termina em')
        end
        return event.blocked and L('Fechada para você') or L('Treino livre agora'), event.blocked and '#f7a55f' or '#60f860', L('Rodada com prêmio às %s', event.hour or '?'), left(event.next), L('rodada em')
    end
    if event.joined then
        if event.open then
            return L('Você está inscrito'), '#60f860', L('%d de %d jogadores', players, tonumber(event.max) or 0), left(event.left), L('começa em')
        end
        return L('Você está jogando'), '#60f860', L('Boa sorte!')
    end
    if event.open then
        local sub = L('%d de %d jogadores', players, tonumber(event.max) or 0)
        if event.opener then
            sub = L('Aberto por %s · %s', event.opener, sub)
        end
        return event.full and L('Lotado') or L('Inscrições abertas'), event.full and '#f75f5f' or '#f7a55f', sub, left(event.left), L('começa em')
    end
    if event.live then
        return L('Partida em andamento'), '#f7a55f', L('%d jogando · a próxima abre às %s', players, event.hour or '?')
    end
    local sub = event.fee and L('Ou abra agora: %s gold', shortGold(event.fee)) or L('No horário da rotação')
    return L('Abre às %s', event.hour or '?'), '#dfdfdf', sub, left(event.next), L('abre em')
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

-- a fact of the detail ("Prêmio: ..."); an empty one takes no room
local function fact(key, value, name, text, color)
    text = text or ''
    local shown = text ~= ''
    key:setText(shown and name or '')
    key:setHeight(shown and 14 or 0)
    key:setMarginTop(shown and 4 or 0)
    value:setText(text)
    if not shown then
        value:setHeight(0)
    end
    value:setColor(color or '#c0c0c0')
end

local function renderHead(event)
    local head = window.detail.head
    local state, color, sub, seconds, caption = headOf(event)
    head.state:setText(state)
    head.state:setColor(color)
    head.sub:setText(sub or '')
    head.clock:setVisible(seconds ~= nil)
    head.clockCaption:setVisible(seconds ~= nil)
    if seconds then
        head.clock:setText(clock(seconds))
        head.clockCaption:setText(caption or '')
    end
end

local howShown = false
local renderDetail
renderDetail = function()
    local detail = window.detail
    local event = eventOf(chosen)
    if not event then
        detail:setText('')
        detail.head:setVisible(hub ~= nil)
        detail.head:setHeight(hub and 44 or 0)
        detail.about:setText(hub and '' or L('Carregando os eventos...'))
        detail.about:setColor('#909090')
        fact(detail.prizeKey, detail.prize, '', '')
        fact(detail.playersKey, detail.players, '', '')
        fact(detail.lastKey, detail.last, '', '')
        detail.how:setText('')
        detail.howButton:setVisible(false)
        detail.note:setText('')
        detail.go:setVisible(false)
        detail.roomsLink:setVisible(false)
        return
    end
    detail:setText(event.name or '')
    detail.head:setVisible(true)
    detail.head:setHeight(44)
    detail.head.picture:setItemId(PICTURES[event.key] or 0)
    renderHead(event)
    detail.about:setText(event.about or '')
    detail.about:setColor('#c0c0c0')
    local players = tonumber(event.players) or 0
    local count
    if event.poker then
        count = L('%d à mesa agora (até 9 em cada uma)', players)
    elseif event.truco then
        count = L('%d na taverna (%d sentados às mesas)', players, tonumber(event.seated) or 0)
    elseif event.war then
        count = players == 1 and L('1 na arena agora') or L('%d na arena agora', players)
    elseif event.open or event.live then
        count = L('%d inscritos (de %d a %d)', players, event.min or 0, event.max or 0)
    else
        count = L('de %d a %d', event.min or 0, event.max or 0)
    end
    fact(detail.prizeKey, detail.prize, L('Prêmio'), event.prize or '')
    fact(detail.playersKey, detail.players, L('Jogadores'), count)
    -- a game out of its hours: how the last one ended, his own gold green
    local closed = not event.war and not event.truco and not event.open and not event.live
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
    fact(detail.lastKey, detail.last, L('Última'), last, event.lastMine and '#60f860' or '#c0c0c0')
    -- how to play, on demand
    local how = event.how or ''
    detail.howButton:setVisible(how ~= '')
    detail.howButton:setText(L('Como jogar'))
    detail.howButton:setChecked(howShown)
    detail.howButton.onClick = function()
        howShown = not howShown
        addEvent(renderDetail)
    end
    detail.how:setText(howShown and how or '')
    -- over the button: why not now (orange), else how it works (the fee,
    -- how to leave)
    local note, noteColor = '', '#909090'
    if closed then
        if event.why then
            note, noteColor = event.why, '#f7a55f'
        else
            -- (its rule is the button's tooltip)
            note = ''
        end
    elseif not event.war and not event.truco and (event.open or event.joined) then
        if event.open and not event.joined and event.blocked then
            note, noteColor = event.blocked, '#f7a55f'
        else
            -- (how to leave: only to who is in)
            note = event.joined and event.leave or ''
        end
    end
    if event.war and event.blocked then
        note, noteColor = event.blocked, '#f7a55f'
    end
    detail.note:setText(note)
    detail.note:setColor(noteColor)
    -- the Bomb Arena out of its hour, or under way without him: the rooms
    -- are open now, for free (a new player paid 20k to open an event
    -- nobody came to, or gave up)
    local link = detail.roomsLink
    link:setVisible((event.key == 'bomb' and hub.rooms ~= nil and not event.open and not event.joined) or event.free ~= nil)
    if event.key == 'ball' then
        -- (a match for nothing, with bots: the server's M.openFree)
        link:setText(L('Jogar agora, grátis'))
        link:setTooltip(L('Uma pelada sem custo e sem prêmio: os bots completam os times.'))
    else
        link:setText(L('Jogar numa sala'))
        link:setTooltip(L('As Salas de Bombas abrem a qualquer hora, sem custo: entre e chame alguém.'))
    end
    local go = detail.go
    go:setVisible(true)
    go:setTooltip('')
    if event.truco then
        go:setText(L('Sentar e jogar'))
        go:setEnabled(true)
    elseif event.war then
        go:setText(L('Abrir a War Room'))
        go:setEnabled(not event.blocked)
        go:setTooltip(event.blocked or '')
    elseif event.joined then
        -- (who leaves a game under way is paid nothing)
        go:setText(event.live and L('Sair do evento (sem prêmio)') or L('Sair do evento'))
        go:setEnabled(true)
    elseif event.open then
        -- the server's own answer to it: full, or why not (in a room, at
        -- the tavern, in a fight)
        go:setText(event.full and L('Lotado') or L('Participar'))
        go:setEnabled(not event.full and not event.blocked)
        go:setTooltip(event.blocked or '')
    elseif event.live then
        go:setText(L('Já começou · volta às %s', event.hour or '?'))
        go:setEnabled(false)
    elseif event.fee then
        go:setText(L('Abrir agora (%s gold)', shortGold(event.fee)))
        go:setEnabled(event.can and true or false)
        go:setTooltip(event.why and ((event.rule or '') .. '\n' .. event.why) or (event.rule or ''))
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
    panel:setText(L('Salas de Bombas'))
    panel.roomsTab:setText(L('Salas'))
    panel.rankTab:setText(L('Ranking'))
    panel.roomsTab:setChecked(roomsShown == 'rooms')
    panel.rankTab:setChecked(roomsShown == 'rank')
    panel.roomsView:setVisible(roomsShown == 'rooms')
    panel.rankView:setVisible(roomsShown == 'rank')

    local view = panel.roomsView
    view.about:setText(rooms and (rooms.about or '') or L('Carregando as salas...'))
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
        renderHead(event)
    end
    renderRoomClocks()
end

function render()
    if not window then
        return
    end
    -- (not "Um evento por hora": the Truco and the rooms are at any hour)
    window.listBox:setText(L('Eventos'))
    window.close:setText(L('Fechar'))
    local list = window.listBox.list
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
    -- the rooms' row under the Bomb Arena's: the same game at any hour
    local keys, roomsRow = {}, hasRooms or chosen == ROOMS
    for _, event in ipairs(events) do
        keys[#keys + 1] = event.key
        if event.key == 'bomb' and roomsRow then
            keys[#keys + 1] = ROOMS
            roomsRow = false
        end
    end
    if roomsRow then
        keys[#keys + 1] = ROOMS
    end
    local signature = table.concat(keys, ',')
    if signature ~= listKeys then
        listKeys = signature
        list:destroyChildren()
        for _, key in ipairs(keys) do
            local row = g_ui.createWidget('EventsListRow', list)
            row.key = key
            row.picture:setItemId(PICTURES[key] or 0)
            row.onClick = function()
                chosen = key
                addEvent(render)
            end
        end
    end
    -- (the list's own focus marks the chosen row; a colour set by hand left
    -- the mark on the row the list had focused by itself)
    for _, row in ipairs(list:getChildren()) do
        local event = eventOf(row.key)
        row.name:setText(row.key == ROOMS and L('Salas de Bombas') or (event and event.name or ''))
        row.name:setColor(row.key == chosen and '#ffffff' or '#c0c0c0')
        if row.key == chosen and list:getFocusedChild() ~= row then
            list:focusChild(row, KeyboardFocusReason)
        end
    end
    -- the next openings under the list (four fit)
    local nextList = window.listBox.nextList
    nextList:destroyChildren()
    local openings = hub and hub.upcoming or {}
    for index, opening in ipairs(openings) do
        if index <= 4 then
            local row = g_ui.createWidget('EventsNextRow', nextList)
            row.hour:setText(opening.hour or '')
            row.name:setText(opening.name or '')
        end
    end
    window.listBox.nextTitle:setText(#openings > 0 and L('Próximas aberturas') or '')
    window.detail:setVisible(chosen ~= ROOMS)
    window.rooms:setVisible(chosen == ROOMS)
    if chosen == ROOMS then
        renderRooms()
    end
    renderStatuses()
    renderDetail()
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

-- an event that opened since the last answer: the bar's notice, with the
-- button that joins it (the server pushes the answer to every client when
-- one opens; closed, the window asks only once a minute)
local function notifyOpened()
    local panel = modules.game_brevespanel
    local visible = window and window:isVisible()
    local open = {}
    for _, event in ipairs(hub and hub.events or {}) do
        if event.open and not event.war and not event.truco then
            open[event.key] = true
            -- (not in a room or at the tavern: he could not join from there)
            -- (nor in the first minutes of a new character: it hid the hunt)
            local player = g_game.getLocalPlayer()
            local rookie = player and player:getLevel() < 20 and os.time() - onlineAt < 900
            local can = not rookie and not event.joined and not event.full and (not event.blocked or event.fight)
            if not wasOpen[event.key] and can and not visible and not onWarCharacter() and panel and panel.notify then
                local text = event.opener and L('%s abriu %s! Começa em %s.', event.opener, event.name or '', clock(left(event.left)))
                    or L('%s abriu! Começa em %s.', event.name or '', clock(left(event.left)))
                panel.notify('warroom', text, L('Participar'), function()
                    send('join')
                end)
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
    -- the pages of Desafiar (Bosses, Quests, Eventos) under the title bar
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
    window:setText(L('Eventos'))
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
