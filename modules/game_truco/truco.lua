-- Truco: the card tables of the tavern (the server's scripts/truco, opcode
-- OPCODE, JSON). The window has two faces: the tavern's tables, to pick a
-- chair from, and the table the player sits at or stands by: the four seats
-- around the felt (his own at the bottom), the cards played, the vira, his
-- hand to click, the buttons of what he may do now and the table's log.
-- (2026-12-13, "meio toscão": the table redrawn: a scoreboard of tentos and
-- rounds, plates for the seats on a felt, a duel always across the table,
-- big cards with their keys, only the valid buttons with their values.)
-- The server sends `{ hub = 1, ... }` (the tables), `{ table = 1, ... }`
-- (the table as this player sees it; `table = 0` when he leaves it),
-- `{ log = "..." }` lines and `{ note = "..." }` (what the server told him
-- alone: in the lobby's note, or in the log and the status bar at a table).
-- The Eventos window's Truco row opens this one; it opens by itself when the
-- player has to act, so a closed window never loses a turn.

local OPCODE = 152
local REFRESH_SECONDS = 4 -- the tavern's tables are asked again while shown
local TICK_MS = 500 -- the turn's bar and seconds
local MAX_LOG = 16
local CARDS = '/game_truco/images/cards/'
local SEAT_NAMES = { 'Norte', 'Leste', 'Sul', 'Oeste' }
local RANK_NAMES = { 'Quatro', 'Cinco', 'Seis', 'Sete', 'Dama', 'Valete', 'Rei', 'Ás', 'Dois', 'Três' }
local SUIT_NAMES = { 'Ouros', 'Espadas', 'Copas', 'Paus' }
local RANK_SHORT = { '4', '5', '6', '7', 'Q', 'J', 'K', 'A', '2', '3' }
local BETS = { [3] = 'Truco', [6] = 'Seis', [9] = 'Nove', [12] = 'Doze' }
local ORDINAL = { '1ª', '2ª', '3ª' }
-- where a seat is drawn, by how far clockwise it is from the viewer's
local SIDES = { [0] = 'Bottom', [1] = 'Left', [2] = 'Top', [3] = 'Right' }
local MINE, THEIRS = '#9fe89f', '#f7c58f'
-- the tentos of each side on the scoreboard (a spectator's are plain)
local PIP_MINE, PIP_THEIRS, PIP_PLAIN = '#5fbf5f', '#d9904f', '#c0c0c0'
-- the four manilhas by suit (ouros, espadas, copas, paus), weakest first
local MANILHA_NAMES = { 'Pica-fumo', 'Espadilha', 'Copas', 'Zap' }
local upper = string.upper -- (only for the bets' words: ASCII)
-- the status bar: his turn, another's, little time left, something said to him
local GO, WAIT, HURRY, NOTE = '#60f860', '#c0c0c0', '#f75f5f', '#f7a55f'
local HIGHLIGHT = '#e8c77a' -- a truco, a hand or a match decided in the log
local BAR_WIDTH = 486 -- the status bar's inside
local EXIT_FLAG = 15 -- the minimap's red arrow down: the hall's door, to the south
local ACTS = { play = 'joga', answer = 'responde', eleven = 'decide' }

local window
local hub -- the tavern's tables
local state -- the table the player sits at or watches
local stateAt = 0 -- g_clock.millis() when the table came
local logLines = {}
local tickEvent
local ticks = 0
local leaveBox -- the confirmation of leaving a match
local wasMine = false -- he had to act at the last table update
local rematch -- who sat at the match that just ended (a signature of the seats)
local exitFlag -- the hall's door marked on the minimap while he is a guest
local banner -- the hand's or the match's result, while its cards are still on the felt
local note, noteAt = nil, 0 -- what the server said to this player last
local NOTE_SECONDS = 8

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

for index, name in ipairs(RANK_NAMES) do
    RANK_NAMES[index] = L(name)
end

local function send(data)
    local protocol = g_game.getProtocolGame()
    if protocol then
        protocol:sendExtendedJSONOpcode(OPCODE, data)
    end
end

local function shortGold(value)
    value = tonumber(value) or 0
    if value >= 1000 and value % 1000 == 0 then
        return (value / 1000) .. 'k'
    end
    return tostring(value)
end

local function teamOf(seat)
    return (seat - 1) % 2 + 1
end

local function cardName(id)
    if not id or id <= 0 then
        return L('carta coberta')
    end
    local rank, suit = math.floor((id - 1) / 4) + 1, (id - 1) % 4 + 1
    return L(RANK_NAMES[rank] .. ' de ' .. SUIT_NAMES[suit])
end

-- big: the hand's card (64 x 90), else the felt's (50 x 70)
local function cardImage(id, big)
    return CARDS .. (big and 'big/' or '') .. ((id and id > 0) and id or 'back')
end

local function isManilha(id)
    if not state or not id or id <= 0 or not state.manilha then
        return false
    end
    return math.floor((id - 1) / 4) + 1 == state.manilha
end

local function secondsLeft()
    return math.max(0, (tonumber(state and state.left) or 0) - (g_clock.millis() - stateAt) / 1000)
end

local function seatName(seat)
    local entry = state and state.seats and state.seats[seat]
    return entry and entry.n or L(SEAT_NAMES[seat])
end

-- the names of some seats, "A ou B"
local function seatNames(seats)
    local list = {}
    for _, seat in ipairs(seats or {}) do
        list[#list + 1] = seatName(seat)
    end
    return table.concat(list, L(' ou '))
end

-- the partner of a seat sitting at the table, his name
local function partnerName(seat)
    for other = 1, 4 do
        if seat and other ~= seat and teamOf(other) == teamOf(seat) and state.seats and state.seats[other] then
            return state.seats[other].n
        end
    end
    return nil
end

-- what this player has to do now: 'answer', 'eleven', 'play' or nil
local function myAction(data)
    local can = data and data.can or {}
    if not data or data.phase ~= 'play' then
        return nil
    end
    return can.answer and 'answer' or can.eleven and 'eleven' or can.play and 'play' or nil
end

local function seatsKey(seats)
    local list = {}
    for seat = 1, 4 do
        list[seat] = seats and seats[seat] and seats[seat].n or ''
    end
    return table.concat(list, '|')
end

local function noteFresh()
    return note ~= nil and os.time() - noteAt < NOTE_SECONDS
end

local function minimap()
    local module = modules.game_minimap
    local ok, widget = pcall(function()
        return module and module.getMiniMapUi and module.getMiniMapUi()
    end)
    return ok and widget or nil
end

-- the hall's door on the minimap, while he is in the tavern
local function markExit(pos)
    if pos and exitFlag and tonumber(pos.x) == exitFlag.x and tonumber(pos.y) == exitFlag.y and tonumber(pos.z) == exitFlag.z then
        return
    end
    local widget = minimap()
    if exitFlag and widget then
        local flag = widget:getFlag(exitFlag)
        if flag then
            flag:destroy()
        end
    end
    exitFlag = nil
    if pos and widget and tonumber(pos.x) then
        exitFlag = { x = tonumber(pos.x), y = tonumber(pos.y), z = tonumber(pos.z) }
        widget:addFlag(exitFlag, EXIT_FLAG, L('Saída da taverna'), true)
    end
end

local function popup(options)
    local menu = g_ui.createWidget('MythosComboBoxPopupMenu')
    menu:setGameMenu(true)
    for _, option in ipairs(options) do
        menu:addOption(option[1], option[2])
    end
    menu:display()
end

-- ------------------------------------------------------------ the tavern

local function renderLobby()
    local lobby = window.lobby
    window:setText(L('Truco'))
    lobby.note:setText((note and os.time() - noteAt < NOTE_SECONDS) and note or '')
    local inside = hub and hub.inside
    lobby.intro:setText(L('A taverna do truco: três salas, uma mesa de quatro cadeiras em cada. Com quatro, Norte e Sul jogam juntos contra Leste e Oeste; com dois, em qualquer cadeira, é 1 contra 1. Escolha uma cadeira livre.') .. (inside and L(' Você está na taverna: para ir embora, saia pela porta ao sul do salão (a seta vermelha no minimapa).') or ''))
    for index = 1, 3 do
        local row = lobby['table' .. index]
        local entry = hub and hub.tables and hub.tables[index]
        row.name:setText(L('Sala %d', index))
        if not entry then
            row.status:setText(hub and '' or L('carregando...'))
        else
            local parts = {}
            if entry.live then
                parts[#parts + 1] = entry.score and L('partida em andamento: %d a %d', entry.score[1], entry.score[2]) or L('partida em andamento')
            else
                local count = 0
                for seat = 1, 4 do
                    count = count + (entry.seats[seat] and 1 or 0)
                end
                parts[#parts + 1] = count == 0 and L('mesa vazia') or (count == 1 and L('1 sentado, esperando') or L('%d sentados, esperando', count))
            end
            parts[#parts + 1] = (tonumber(entry.stake) or 0) > 0 and L('%s gold por jogador', shortGold(entry.stake)) or L('sem gold na mesa')
            row.status:setText(table.concat(parts, L('  ·  ')))
        end
        for seat = 1, 4 do
            local button = row['seat' .. seat]
            local name = entry and entry.seats and entry.seats[seat]
            button:setText(name and name or L('%s: livre', SEAT_NAMES[seat]))
            button:setEnabled(entry ~= nil and not name and not entry.live)
            button:setTooltip(name and L('%s (%s)', name, SEAT_NAMES[seat]) or L('Sentar na cadeira %s da sala %d', SEAT_NAMES[seat]:lower(), index))
            button.onClick = function()
                send({ a = 'sit', t = index, s = seat })
            end
        end
    end
    -- the strength of the cards, made once
    local strength = lobby.strength
    if strength.common:getChildCount() == 0 then
        strength:setText(L('Força das cartas'))
        strength.commonCaption:setText(L('Da mais fraca para a mais forte:'))
        for rank = 1, 10 do
            local entry = g_ui.createWidget('TrucoStrengthCard', strength.common)
            local id = (rank - 1) * 4 + (rank % 4) + 1
            entry.card:setImageSource(cardImage(id))
            entry.name:setText(RANK_SHORT[rank])
            entry:setTooltip(RANK_NAMES[rank])
        end
        strength.manilhaCaption:setText(L('Acima de todas, as manilhas (a carta seguinte à vira):'))
        -- (the example: a vira 4, so the fives are the manilhas)
        for suit = 1, 4 do
            local entry = g_ui.createWidget('TrucoStrengthCard', strength.manilhas)
            entry:setWidth(52)
            entry.card:setImageSource(cardImage(4 + suit))
            entry.name:setText(L(MANILHA_NAMES[suit]))
            entry:setTooltip(L('%s: a manilha de %s (com a vira 4, os cincos são as manilhas)', MANILHA_NAMES[suit], SUIT_NAMES[suit]:lower()))
        end
    end
    local goal = hub and hub.goal or 12
    lobby.rules:setText(L('Truco paulista até %d tentos: três cartas, melhor de três rodadas, a carta seguinte à vira é a manilha (paus, copas, espadas, ouros). A mão vale 1; Truco pede 3, depois 6, 9 e 12. Da segunda rodada em diante dá para jogar coberta. Quem senta primeiro pode pôr gold na mesa: cada um paga do banco e quem vence leva tudo.', goal))
    window.tavern:setVisible(true)
    window.tavern:setText(inside and L('Sair da taverna') or L('Ir para a taverna'))
    window.tavern:setTooltip(inside and L('Volta agora para onde você estava (o mesmo que sair pela porta ao sul do salão).') or '')
    window.tavern.onClick = function()
        send({ a = inside and 'leave' or 'enter' })
    end
    window.stand:setVisible(false)
end

-- ------------------------------------------------------------ a table

local function setButton(button, text, onClick, tooltip)
    button:setVisible(text ~= nil)
    if text then
        button:setText(text)
        button:setTooltip(tooltip or '')
        button.onClick = onClick
    end
end

-- texts: one, or a list from the longest to the shortest; the first that
-- fits the bar is shown (names of any length come in them)
local function setStatus(texts, color, fraction)
    local status = window.game.status
    if type(texts) ~= 'table' then
        texts = { texts or '' }
    end
    for index, text in ipairs(texts) do
        status.text:setText(text)
        if index == #texts or status.text:getTextSize().width <= BAR_WIDTH - 8 then
            break
        end
    end
    status.text:setColor(color)
    status.fill:setVisible(fraction ~= nil)
    if fraction then
        status.fill:setWidth(math.max(0, math.min(BAR_WIDTH, math.floor(BAR_WIDTH * fraction))))
        status.fill:setBackgroundColor(color)
    end
end

local function stakeText()
    return (tonumber(state.stake) or 0) > 0 and L('aposta %s por jogador', shortGold(state.stake)) or L('sem aposta')
end

-- the first sentence of a note, for the bar (the whole of it is in the log);
-- a leading "Truco: " is the server's prefix, not a sentence
local function firstSentence(text)
    local body = text:gsub('^Truco:%s*', '')
    return body:match('^(.-[%.;!%?])%s') or body
end

-- the seat a plate of the felt shows and the place of that plate: from the
-- viewer's seat at the bottom, clockwise; one against one (two seated, a
-- match on), the other player sits across, at the top, whatever chairs
local function layout()
    local me = state.me
    local viewer = me or 3 -- who stands by sees the table from the south
    local seated = {}
    for seat = 1, 4 do
        if state.seats and state.seats[seat] then
            seated[#seated + 1] = seat
        end
    end
    local sides = {}
    if #seated == 2 and state.phase ~= 'lobby' then
        local bottom = (me and state.seats[me]) and me or seated[1]
        for _, seat in ipairs(seated) do
            sides[seat] = seat == bottom and 'Bottom' or 'Top'
        end
        return sides, true, bottom
    end
    for seat = 1, 4 do
        sides[seat] = SIDES[(seat - viewer) % 4]
    end
    return sides, false, viewer
end

local function setPips(box, count, goal, color)
    local children = box:getChildren()
    if #children ~= goal then
        box:destroyChildren()
        for _ = 1, goal do
            g_ui.createWidget('TrucoPip', box)
        end
        box:setWidth(goal * 8 + (goal - 1) * 2)
        children = box:getChildren()
    end
    for index, pip in ipairs(children) do
        pip:setBackgroundColor(index <= count and color or '#262626')
    end
end

-- the scoreboard: the tentos of each side, what the hand is worth now (and
-- what is being asked) and who took each round of the hand
local function renderScore(myTeam, duel, rival)
    local board = window.game.score
    local me = state.me
    local score = state.score or { 0, 0 }
    local goal = math.max(1, math.min(15, tonumber(state.goal) or (hub and hub.goal) or 12))
    local first, second, firstTip, secondTip
    local function names(team)
        local list = {}
        for seat = 1, 4 do
            if state.seats and state.seats[seat] and teamOf(seat) == team then
                list[#list + 1] = state.seats[seat].n
            end
        end
        return table.concat(list, L(' e '))
    end
    local us, them = myTeam, 3 - myTeam
    if duel and me then
        first, second = L('Você'), rival
    elseif me then
        first, second = L('Nós'), L('Eles')
    else
        first, second = L('Norte/Sul'), L('Leste/Oeste')
        us, them = 1, 2
    end
    firstTip, secondTip = names(us), names(them)
    board.usName:setText(first)
    board.usName:setTooltip(firstTip)
    board.themName:setText(second)
    board.themName:setTooltip(secondTip)
    board.usName:setColor(me and MINE or '#dfdfdf')
    board.themName:setColor(me and THEIRS or '#dfdfdf')
    board.usPoints:setText(tostring(score[us] or 0))
    board.themPoints:setText(tostring(score[them] or 0))
    setPips(board.usPips, score[us] or 0, goal, me and PIP_MINE or PIP_PLAIN)
    setPips(board.themPips, score[them] or 0, goal, me and PIP_THEIRS or PIP_PLAIN)
    board.usPips:setTooltip(L('%d de %d tentos', score[us] or 0, goal))

    local playing = state.phase == 'play' and state.value ~= nil
    local asked = state.wait and state.wait.k == 'answer' and state.asked
    local eleven = state.wait and state.wait.k == 'eleven'
    board.worthCaption:setText(playing and (asked and L('pedido') or L('mão vale')) or '')
    board.worth:setText(playing and tostring(asked and asked.v or (eleven and 3) or state.value or 1) or '')
    board.worth:setColor(asked and NOTE or '#ffffff')
    board.worth:setTooltip(playing and (asked and L('%s pediu %s: aceito, a mão passa a valer %d; quem corre dá %d ao outro lado.', seatName(asked.s), BETS[asked.v] or '?', asked.v, state.value or 1) or L('O que esta mão dá a quem levar.')) or '')
    board.worthSep:setVisible(playing)
    board.roundsCaption:setVisible(playing)
    local rounds = state.rounds or {}
    for index = 1, 3 do
        local marker = board['round' .. index]
        local winner = rounds[index]
        marker:setVisible(playing)
        marker:setText(L(ORDINAL[index]))
        local color, edge, tip = '#707070', '#3a3a3a', L('%s rodada: ainda não jogada', L(ORDINAL[index]))
        if winner == 0 then
            color, edge, tip = '#c0c0c0', '#808080', L('%s rodada: empatou (cangou)', L(ORDINAL[index]))
        elseif winner then
            local ours = winner == us
            if me then
                color = ours and GO or NOTE
            else
                color = '#ffffff'
            end
            edge = color
            local who = me and (ours and (duel and L('você') or L('vocês')) or (duel and rival or L('eles'))) or (winner == 1 and L('Norte e Sul') or L('Leste e Oeste'))
            tip = L('%s rodada: %s', L(ORDINAL[index]), who)
        elseif index == (tonumber(state.round) or 0) and not state.handOver then
            color, edge = '#dfdfdf', '#909090'
            tip = L('%s rodada: em jogo', L(ORDINAL[index]))
        end
        marker:setColor(color)
        marker:setBorderColor(edge)
        marker:setTooltip(tip)
    end
end

-- the bar under the felt: whose turn it is, what he must do and the time
-- left, or why the match has not started
local function renderStatus()
    if not window or not state then
        return
    end
    local can = state.can or {}
    local action = myAction(state)
    local me = state.me
    local felt = window.game.felt
    for _, side in pairs(SIDES) do
        felt['seat' .. side].timer:setWidth(0)
    end
    -- what the server said to him, unless he has to act: that comes first
    if noteFresh() and not action then
        setStatus({ note, firstSentence(note) }, NOTE)
        return
    end
    if state.phase == 'lobby' then
        local count, missing = 0, {}
        for seat = 1, 4 do
            local entry = state.seats and state.seats[seat]
            if entry then
                count = count + 1
                if not entry.ready then
                    missing[#missing + 1] = seat == me and L('você') or entry.n
                end
            end
        end
        local mine = me and state.seats and state.seats[me]
        local text
        if rematch and rematch == seatsKey(state.seats) and mine and not mine.ready then
            text = L('Fim de partida: marque Revanche para jogar de novo')
        elseif count <= 1 then
            text = L('Esperando um adversário sentar (1 contra 1)')
        elseif count == 3 then
            text = L('Com três não começa: falta um, ou um sai')
        elseif #missing > 0 then
            text = L('Falta marcar Pronto: %s', table.concat(missing, ', '))
        else
            text = L('Todos prontos: começando...')
        end
        setStatus({ text .. L('  ·  ') .. stakeText(), text }, WAIT)
        return
    end
    if banner then
        setStatus(banner.text, banner.color)
        return
    end
    if state.phase == 'over' then
        setStatus(L('Partida encerrada: a mesa volta à espera em instantes'), WAIT)
        return
    end
    local wait = state.wait
    if not wait then
        setStatus(state.handOver and L('Próxima mão...') or '', WAIT)
        return
    end
    local left = secondsLeft()
    local shown = math.ceil(left)
    local total = math.max(1, tonumber(state.total) or tonumber(state.left) or 1)
    local mine = action ~= nil
    local idle = mine and tonumber(state.idle) or 0
    local raise = can.raise and BETS[can.raise] and L(' ou peça %s', upper(BETS[can.raise])) or ''
    local texts
    if wait.k == 'play' then
        local seat = wait.seats and wait.seats[1]
        if mine then
            texts = { L('SUA VEZ: clique em uma carta (1, 2, 3)%s', raise), L('SUA VEZ: clique em uma carta%s', raise), L('SUA VEZ: jogue uma carta') }
        else
            local partner = me and seat ~= me and teamOf(seat) == teamOf(me)
            texts = { L('Vez de %s%s: jogar uma carta', seatName(seat), partner and L(' (seu parceiro)') or ''), L('Vez de %s: jogar uma carta', seatName(seat)), L('Vez de %s', seatName(seat)) }
        end
    elseif wait.k == 'answer' then
        local asked = state.asked or {}
        local word = upper(BETS[asked.v] or 'Truco')
        if me and asked.s == me then
            texts = { L('Você pediu %s: esperando %s responder', word, seatNames(wait.seats)), L('Você pediu %s: esperando a resposta', word) }
        elseif mine then
            local partner = #(wait.seats or {}) > 1 and partnerName(me)
            local ask = L('%s pediu %s! Aceite, corra%s', seatName(asked.s), word, raise)
            texts = { ask .. (partner and L(' (você ou %s)', partner) or ''), ask, L('%s! Aceite, corra%s', word, raise) }
        else
            texts = { L('%s pediu %s: %s responde', seatName(asked.s), word, seatNames(wait.seats)), L('%s pediu %s', seatName(asked.s), word) }
        end
    else
        if mine then
            texts = { L('MÃO DE ONZE: jogar (vale 3) ou correr (1 para eles)?'), L('MÃO DE ONZE: jogar ou correr?') }
        else
            texts = { L('Mão de onze: %s decide se joga', seatNames(wait.seats)), L('Mão de onze: eles decidem') }
        end
    end
    local tail = L('  ·  %d s', shown)
    if idle > 0 then
        -- the third turn out of time in a row gives the match away
        tail = L('  ·  esgotado %d de %d', idle, tonumber(state.idleMax) or 3) .. tail
    end
    for index, text in ipairs(texts) do
        texts[index] = text .. tail
    end
    local color = mine and GO or WAIT
    if left <= 5 then
        color = HURRY
    end
    setStatus(texts, color, left / total)
    -- the time of each seat that has to act, under its plate
    local sides = layout()
    for _, seat in ipairs(wait.seats or {}) do
        local plate = sides[seat] and felt['seat' .. sides[seat]]
        if plate then
            plate.timer:setWidth(math.floor((plate:getWidth() - 4) * math.max(0, math.min(1, left / total))))
            plate.timer:setBackgroundColor(left <= 5 and HURRY or GO)
        end
    end
end

-- leaving in a match gives it away (and the gold on the table): asked in a
-- box, not by a second click on a button every table update rewrote
local function confirmLeave(action)
    if leaveBox then
        leaveBox:destroy()
        leaveBox = nil
    end
    local pot = tonumber(state and state.pot) or 0
    local text = pot > 0 and L('Sair agora entrega a partida ao outro lado, e com ela os %s gold da mesa. Sair?', shortGold(pot)) or L('Sair agora entrega a partida ao outro lado. Sair?')
    local function close()
        if leaveBox then
            leaveBox:destroy()
            leaveBox = nil
        end
    end
    leaveBox = displayGeneralBox(L('Truco'), text, {
        { text = L('Sair'), callback = function()
            close()
            send({ a = action })
        end },
        { text = L('Ficar'), callback = close },
        anchor = AnchorHorizontalCenter,
    }, nil, close)
end

-- the main thing the player can do, also by key: a card (1 to 3) or the
-- primary button (T asks truco; Enter is left to the chat)
local keyActions = {}

local function playCard(index)
    local can = state and state.can or {}
    local hand = state and state.hand or {}
    if not can.play or not hand[index] then
        return
    end
    local cover = window.game.actions.cover
    send({ a = 'play', i = index, c = (can.cover and cover:isChecked()) and 1 or nil })
    cover:setChecked(false)
end

local function renderSeats(sides, duel, viewer, myTeam)
    local felt = window.game.felt
    -- every seat that has to act now (a card, a truco's answer, the mao de
    -- onze) gets a green edge, what it is doing and its time
    local acting = {}
    if state.phase == 'play' and state.wait then
        for _, seat in ipairs(state.wait.seats or {}) do
            acting[seat] = true
        end
    end
    local shown, dim = state.played or {}, false
    if #shown == 0 and state.last then
        shown, dim = state.last.p or {}, true
    end
    local bySeat = {}
    for _, play in ipairs(shown) do
        bySeat[play.s] = play.c
    end
    local asked = state.wait and state.wait.k == 'answer' and state.asked
    local used = {}
    for seat = 1, 4 do
        local side = sides[seat]
        local entry = state.seats and state.seats[seat]
        if side and (entry or not duel) then
            used[side] = true
            local plate = felt['seat' .. side]
            plate:setVisible(true)
            local info = ''
            if entry then
                plate.name:setText(entry.n .. (seat == state.me and L(' (você)') or ''))
                plate.name:setColor(teamOf(seat) == myTeam and MINE or THEIRS)
                if state.phase == 'lobby' then
                    info = entry.ready and L('pronto') or L('ainda não pronto')
                    plate.info:setColor(entry.ready and GO or '#909090')
                else
                    plate.info:setColor('#909090')
                    if entry.off then
                        info = L('sem conexão')
                        plate.info:setColor(HURRY)
                    elseif acting[seat] then
                        info = L(ACTS[state.wait.k] or 'joga') .. '...'
                        plate.info:setColor(GO)
                    elseif asked and asked.s == seat then
                        -- who asked the truco being answered
                        info = L('pediu %s!', upper(BETS[asked.v] or 'Truco'))
                        plate.info:setColor(NOTE)
                    elseif state.dealer == seat then
                        info = L('deu as cartas')
                    end
                end
                local partner = state.me and seat ~= state.me and teamOf(seat) == myTeam
                plate:setTooltip(L('%s  ·  cadeira %s%s', entry.n, SEAT_NAMES[seat], partner and L(' (seu parceiro)') or ''))
            else
                plate.name:setText(L('%s: livre', SEAT_NAMES[seat]))
                plate.name:setColor('#7f9f86')
                plate.info:setColor('#7f9f86')
                info = teamOf(seat) == myTeam and state.me and L('lugar do parceiro') or ''
                plate:setTooltip(L('Cadeira %s, livre', SEAT_NAMES[seat]))
            end
            plate.info:setText(info)
            plate:setOn(acting[seat] == true)
            -- the cards the seat still holds, face down (not his own: they
            -- are under the felt)
            local held = (entry and seat ~= state.me and state.phase == 'play') and math.max(0, math.min(3, tonumber(entry.cards) or 0)) or 0
            local backs = plate.backs
            plate.info:setMarginRight(6 + held * 12)
            if backs:getChildCount() ~= held then
                backs:destroyChildren()
                for _ = 1, held do
                    g_ui.createWidget('TrucoBack', backs)
                end
            end
            local card = felt['play' .. side]
            local id = bySeat[seat]
            card:setVisible(id ~= nil)
            if id then
                card:setImageSource(cardImage(id))
                local winner = dim and state.last.s == seat
                card:setOpacity((dim and not winner) and 0.4 or 1)
                card:setTooltip(id > 0 and (cardName(id) .. (isManilha(id) and L(' (manilha)') or '')) or L('jogada coberta'))
            end
        end
    end
    for _, side in pairs(SIDES) do
        if not used[side] then
            felt['seat' .. side]:setVisible(false)
            felt['play' .. side]:setVisible(false)
        end
    end
    return shown
end

local function renderGame()
    local game = window.game
    local me = state.me
    local sides, across, viewer = layout()
    local myTeam = teamOf(viewer)
    window:setText(L('Truco  ·  Sala %d', state.t or 0) .. (myAction(state) and L('  ·  SUA VEZ') or ''))

    -- who plays against whom
    local score = state.score or { 0, 0 }
    local alone, rival = true, nil
    for seat = 1, 4 do
        if state.seats and state.seats[seat] then
            if teamOf(seat) == myTeam then
                alone = alone and seat == viewer
            else
                rival = rival == nil and state.seats[seat].n or false
            end
        end
    end
    local duel = across or (me ~= nil and alone and rival and true or false)
    renderScore(myTeam, duel, rival)

    -- the felt
    local felt = game.felt
    local shown = renderSeats(sides, across, viewer, myTeam)
    felt.vira:setVisible(state.vira ~= nil)
    if state.vira then
        felt.vira:setImageSource(cardImage(state.vira))
        felt.vira:setTooltip(L('A vira: %s. A carta seguinte a ela é a manilha.', cardName(state.vira)))
        felt.viraLabel:setText(L('VIRA'))
        felt.manilha:setText(state.manilha and L('manilha: %s', RANK_NAMES[state.manilha]) or '')
        felt.manilha:setTooltip(L('As quatro cartas %s são as manilhas, as mais fortes da mão. Da mais forte: Zap (paus), Copas, Espadilha (espadas), Pica-fumo (ouros). Depois: 3, 2, Ás, Rei, Valete, Dama, 7, 6, 5, 4.', state.manilha and RANK_NAMES[state.manilha] or ''))
    else
        felt.viraLabel:setText('')
        felt.manilha:setText('')
        felt.manilha:setTooltip('')
    end
    local center, color = '', '#ffffff'
    local ours = score[myTeam] or 0
    local theirs = score[3 - myTeam] or 0
    if state.phase == 'lobby' then
        center = '' -- (the bar says what is missing)
    elseif state.phase == 'over' then
        local winner = state.winner or 0
        local won = me and winner == myTeam
        local prize = (won and (tonumber(state.paid) or 0) > 0) and L(' +%s gold no banco', shortGold(state.paid)) or ''
        if me and alone then
            -- (1 against 1; the rival may have left the table already)
            center = won and L('Você venceu por %d a %d!', ours, theirs) or (rival and L('%s venceu por %d a %d.', rival, theirs, ours) or L('Você perdeu por %d a %d.', theirs, ours))
        elseif me then
            center = won and L('Vocês venceram por %d a %d!', ours, theirs) or L('Eles venceram por %d a %d.', theirs, ours)
        else
            center = winner == 1 and L('Norte e Sul venceram por %d a %d!', score[1] or 0, score[2] or 0) or L('Leste e Oeste venceram por %d a %d!', score[2] or 0, score[1] or 0)
        end
        center = center .. prize
        color = me and (won and GO or NOTE) or '#ffffff'
    elseif state.handOver then
        local winner = state.handWinner or 0
        local points = tonumber(state.points) or 1
        local won = me and winner == myTeam
        if winner == 0 then
            center = L('Ninguém leva a mão (%d a %d)', ours, theirs)
        elseif duel and me then
            center = won and L('A mão é sua! +%d  (%d a %d)', points, ours, theirs) or L('A mão é de %s: +%d  (%d a %d)', rival or '?', points, ours, theirs)
        elseif me then
            center = won and L('A mão é nossa! +%d  (%d a %d)', points, ours, theirs) or L('A mão é deles: +%d  (%d a %d)', points, ours, theirs)
        else
            center = L('Mão de %s: +%d  (%d a %d)', winner == 1 and L('Norte e Sul') or L('Leste e Oeste'), points, score[1] or 0, score[2] or 0)
        end
        color = (me and winner ~= 0) and (won and GO or NOTE) or '#ffffff'
    elseif state.blind then
        center = L('Mão de ferro: todos jogam às cegas')
    end
    -- why the match ended early (left, dropped, out of time)
    local full = center
    if state.phase == 'over' and state.why then
        full = full .. L(' (%s)', state.why)
    end
    -- the result stays in the middle of the felt, over the cards' gap
    felt.banner:setVisible(full ~= '')
    felt.banner.text:setText(full)
    felt.banner.text:setColor(color)
    felt.banner:setBorderColor(color ~= '#ffffff' and color or '#00000000')
    -- between the side seats when they are at the table, else wider
    local narrow = felt.seatLeft:isVisible() or felt.seatRight:isVisible()
    felt.banner:setWidth(narrow and 168 or 320)
    felt.banner.text:setText(full)
    -- (about 7 px a letter of the bold font; the label wraps)
    local lines = math.ceil(#full * 7 / ((narrow and 168 or 320) - 16))
    felt.banner:setHeight(lines > 1 and (8 + 14 * math.min(3, lines)) or 30)
    banner = (#shown > 0 and (state.handOver or state.phase == 'over')) and { text = center, color = color ~= '#ffffff' and color or WAIT } or nil

    -- the hand
    local can = state.can or {}
    local hand = state.hand or {}
    local box = game.handBox
    for index = 1, 3 do
        local button = box['hand' .. index]
        local key = box['key' .. index]
        local id = hand[index]
        button:setVisible(id ~= nil)
        key:setVisible(id ~= nil)
        if id then
            local manilha = isManilha(id)
            button:setImageSource(cardImage(id, true))
            button:setEnabled(can.play and true or false)
            button:setTooltip(id > 0 and (cardName(id) .. (manilha and L(' (manilha: %s)', MANILHA_NAMES[(id - 1) % 4 + 1]) or '')) or L('Mão de ferro: às cegas'))
            button.onClick = function()
                playCard(index)
            end
            local text = can.play and tostring(index) or ''
            if manilha then
                text = (text ~= '' and (text .. L('  ·  ')) or '') .. MANILHA_NAMES[(id - 1) % 4 + 1]
            end
            key:setText(text)
            key:setColor(manilha and NOTE or (can.play and '#dfdfdf' or '#909090'))
        end
    end

    -- what he may do now: the main action on top, the others under it
    local actions = game.actions
    local main, a, b
    keyActions = {}
    if me and state.phase == 'lobby' then
        local entry = state.seats[me] or {}
        local stake = tonumber(state.stake) or 0
        local again = rematch and rematch == seatsKey(state.seats)
        local ready = again and L('Revanche') or (stake > 0 and L('Pronto (%s gold)', shortGold(stake)) or L('Pronto'))
        main = { entry.ready and L('Não estou pronto') or ready, function()
            send({ a = 'ready' })
        end, stake > 0 and L('Ao começar, %s gold saem do seu banco; quem vence leva tudo.', shortGold(stake)) or nil }
        if state.owner == me then
            a = { L('Aposta: %s', stake > 0 and shortGold(stake) or L('nada')), function()
                local options = {}
                for _, stake in ipairs(state.stakes or {}) do
                    options[#options + 1] = { stake > 0 and L('%s gold por jogador', shortGold(stake)) or L('Sem gold: só pela honra'), function()
                        send({ a = 'stake', v = stake })
                    end }
                end
                popup(options)
            end, L('Quem sentou primeiro escolhe o gold da mesa: cada jogador paga do banco quando a partida começa e quem vence leva tudo.') }
        end
    elseif me and can.answer then
        local asked = state.asked or {}
        main = { L('Aceitar  ·  vale %d', tonumber(asked.v) or 3), function()
            send({ a = 'answer', w = 'accept' })
        end, L('A mão passa a valer %d.', tonumber(asked.v) or 3) }
        a = { L('Correr (dá %d)', tonumber(state.value) or 1), function()
            send({ a = 'answer', w = 'run' })
        end, L('Desiste da mão: o outro lado leva %d.', tonumber(state.value) or 1) }
        if can.raise then
            b = { L('Pedir %s', upper(BETS[can.raise] or '?')), function()
                send({ a = 'answer', w = 'raise' })
            end, L('Aceita e pede mais: a mão passa a valer %d se o outro lado aceitar.', can.raise) }
        end
    elseif me and can.eleven then
        main = { L('Jogar a mão  ·  vale 3'), function()
            send({ a = 'eleven', p = 1 })
        end, L('Joga a mão de onze: ela vale 3.') }
        a = { L('Correr (dá 1)'), function()
            send({ a = 'eleven', p = 0 })
        end, L('Não joga: o outro lado leva 1.') }
    elseif me and can.play and can.raise then
        main = { L('%s!  ·  vale %d', upper(BETS[can.raise] or '?'), can.raise), function()
            send({ a = 'raise' })
        end, L('Pede %d tentos por esta mão: o outro lado aceita, corre ou pede mais. Tecla T, com a janela em foco.', can.raise) }
        keyActions.t = main[2]
    end
    setButton(actions.actPrimary, main and main[1], main and main[2], main and main[3])
    setButton(actions.actA, a and a[1], a and a[2], a and a[3])
    setButton(actions.actB, b and b[1], b and b[2], b and b[3])
    -- one button under the main one takes the whole row
    actions.actA:setWidth(b and 118 or actions:getWidth())

    actions.cover:setVisible(can.cover and true or false)
    actions.cover:setText(L('Jogar coberta (não vale nada)'))
    actions.cover:setTooltip(L('Da segunda rodada em diante: a carta vai virada para baixo e não vale nada na rodada.'))
    if not can.cover then
        actions.cover:setChecked(false)
    end
    actions.partner:destroyChildren()
    if state.partner and #state.partner > 0 then
        actions.partnerLabel:setText(L('Cartas do parceiro:'))
        for _, id in ipairs(state.partner) do
            local card = g_ui.createWidget('TrucoCard', actions.partner)
            card:setSize({ width = 25, height = 35 })
            card:setImageSource(cardImage(id))
            card:setTooltip(cardName(id))
            card:setPhantom(false)
        end
    else
        actions.partnerLabel:setText('')
    end

    -- signs to the partner, in a match of four
    local partner = false
    for seat = 1, 4 do
        if me and seat ~= me and teamOf(seat) == myTeam and state.seats[seat] then
            partner = true
        end
    end
    setButton(actions.signs, (me and partner and state.phase == 'play' and hub and hub.signs and not (state.partner and #state.partner > 0)) and L('Fazer um sinal ao parceiro...') or nil, function()
        local options = {}
        for index, sign in ipairs(hub.signs or {}) do
            options[#options + 1] = { sign.means, function()
                send({ a = 'sign', n = index })
            end }
        end
        popup(options)
    end, L('Um sinal que só o seu parceiro vê.'))

    local inMatch = me ~= nil and state.phase == 'play'
    window.tavern:setVisible(true)
    window.tavern:setText(L('Sair da taverna'))
    window.tavern:setTooltip(L('Volta agora para onde você estava (o mesmo que sair pela porta ao sul do salão).'))
    window.tavern.onClick = function()
        if state and state.me and state.phase == 'play' then
            confirmLeave('leave')
        else
            send({ a = 'leave' })
        end
    end
    window.stand:setVisible(me ~= nil)
    window.stand:setText(L('Sair da mesa'))
    window.stand:setTooltip(inMatch and L('Na partida, sair da mesa entrega a partida ao outro lado.') or '')
    window.stand.onClick = function()
        if state and state.me and state.phase == 'play' then
            confirmLeave('stand')
        else
            send({ a = 'stand' })
        end
    end
    renderStatus()
end

-- the keys of the table, while the window has the focus: 1 to 3 play a
-- card, T asks truco (or the next raise)
local function onKey(key)
    if not state or not window or not window:isVisible() then
        return false
    end
    if key == '1' or key == '2' or key == '3' then
        if state.can and state.can.play then
            playCard(tonumber(key))
            return true
        end
    elseif key == 'T' and keyActions.t then
        keyActions.t()
        return true
    end
    return false
end

-- each line is { text, color }: a truco, a result and what was said to him
-- stand out of the plain lines (setColoredText's "{text, #color}")
local function renderLog()
    if not window then
        return
    end
    local parts = {}
    for index, line in ipairs(logLines) do
        local text = line[1]:gsub('[{}]', '')
        parts[index] = line[2] and ('{' .. text .. ', ' .. line[2] .. '}') or text
    end
    window.game.logBox.log:setColoredText(table.concat(parts, '\n'))
end

local function addLog(text, color)
    logLines[#logLines + 1] = { text, color }
    while #logLines > MAX_LOG do
        table.remove(logLines, 1)
    end
end

local function render()
    if not window then
        return
    end
    window.close:setText(L('Fechar'))
    local atTable = state ~= nil
    window.lobby:setVisible(not atTable)
    window.game:setVisible(atTable)
    if atTable then
        renderGame()
        renderLog()
    else
        renderLobby()
    end
end

-- ------------------------------------------------------------ the server

local tick

local function onOpcode(protocol, opcode, data)
    if type(data) ~= 'table' then
        return
    end
    if data.hub then
        hub = data
        markExit(data.inside and data.exit or nil)
        if not state then
            render()
        end
    elseif data.table == 1 then
        local sat = data.me and not (state and state.me)
        local other = not state or state.t ~= data.t
        if other then
            logLines = {}
            rematch = nil
        end
        -- the seats of a match that just ended: the same people may play again
        if data.phase == 'over' then
            rematch = seatsKey(data.seats)
        elseif data.phase == 'play' then
            rematch = nil
        end
        -- a match starting: what was said about sitting down is old news
        if data.phase == 'play' and not (state and state.phase == 'play') then
            note = nil
        end
        state = data
        stateAt = g_clock.millis()
        -- his turn comes with the window closed: it opens again, without the
        -- keyboard (the chat keeps it), so a turn is never lost unseen
        local action = myAction(data)
        local reopen = action ~= nil and not wasMine
        wasMine = action ~= nil
        if (sat or reopen) and window and not window:isVisible() then
            window:show()
            window:raise()
            if not tickEvent then
                tickEvent = cycleEvent(tick, TICK_MS)
            end
            render()
            if sat then
                send({ a = 'hub' })
            end
            return
        end
        if window and window:isVisible() then
            render()
        end
    elseif data.table == 0 then
        state = nil
        logLines = {}
        wasMine, rematch = false, nil
        if leaveBox then
            leaveBox:destroy()
            leaveBox = nil
        end
        if window and window:isVisible() then
            render()
            send({ a = 'hub' })
        end
    elseif data.note then
        note, noteAt = data.note, os.time()
        if state then
            -- at a table the lobby's note is hidden: the log and the bar say it
            addLog('* ' .. data.note, NOTE)
            if window and window:isVisible() then
                renderLog()
                renderStatus()
            end
        elseif window and window:isVisible() then
            render()
        end
    elseif data.log then
        if data.sign then
            -- a sign is read at once: on the bar too, for a while
            note, noteAt = data.log, os.time()
        end
        addLog('- ' .. data.log, data.sign and GO or (data.hi and HIGHLIGHT) or nil)
        if window and window:isVisible() and state then
            renderLog()
            renderStatus()
        end
    end
end

tick = function()
    ticks = ticks + 1
    if not window or not window:isVisible() then
        return
    end
    if state then
        if note and os.time() - noteAt >= NOTE_SECONDS then
            note = nil
        end
        renderStatus()
    else
        if note and os.time() - noteAt >= NOTE_SECONDS then
            note = nil
            render()
        end
        if ticks % (REFRESH_SECONDS * 1000 / TICK_MS) == 0 then
            send({ a = 'hub' })
        end
    end
end

function show()
    if not window then
        return
    end
    window:show()
    window:raise()
    window:focus()
    if not tickEvent then
        tickEvent = cycleEvent(tick, TICK_MS)
    end
    render()
    send({ a = 'hub' })
end

function hide()
    if not window then
        return
    end
    if leaveBox then
        leaveBox:destroy()
        leaveBox = nil
    end
    window:hide()
    if tickEvent then
        removeEvent(tickEvent)
        tickEvent = nil
    end
end

-- Esc clears a target or the chat too: in his own match it does not close
-- the window (the Fechar button does, and the window comes back on his turn)
function onEscape()
    if not (state and state.me and state.phase == 'play') then
        hide()
    end
end

function toggle()
    if window and window:isVisible() then
        hide()
    else
        show()
    end
end

local function onGameEnd()
    hub, state, logLines = nil, nil, {}
    wasMine, rematch = false, nil
    markExit(nil)
    hide()
end

function init()
    window = g_ui.displayUI('truco')
    window:hide()
    ProtocolGame.registerExtendedJSONOpcode(OPCODE, onOpcode)
    connect(g_game, { onGameEnd = onGameEnd })
    for _, key in ipairs({ '1', '2', '3', 'T' }) do
        g_keyboard.bindKeyDown(key, function()
            return onKey(key)
        end, window)
    end
end

function terminate()
    disconnect(g_game, { onGameEnd = onGameEnd })
    ProtocolGame.unregisterExtendedJSONOpcode(OPCODE)
    removeEvent(tickEvent)
    tickEvent = nil
    if window then
        window:destroy()
        window = nil
    end
end
