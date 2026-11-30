-- Truco: the card tables of the tavern (the server's scripts/truco, opcode
-- OPCODE, JSON). The window has two faces: the tavern's tables, to pick a
-- chair from, and the table the player sits at or stands by: the four seats
-- around the felt (his own at the bottom), the cards played, the vira, his
-- hand to click, the buttons of what he may do now and the table's log.
-- The server sends `{ hub = 1, ... }` (the tables), `{ table = 1, ... }`
-- (the table as this player sees it; `table = 0` when he leaves it),
-- `{ log = "..." }` lines and `{ note = "..." }` (what the server told him
-- alone: in the lobby's note, or in the log and the status bar at a table).
-- The Eventos window's Truco row opens this one; it opens by itself when the
-- player has to act, so a closed window never loses a turn.

local OPCODE = 152
local REFRESH_SECONDS = 4 -- the tavern's tables are asked again while shown
local MAX_LOG = 16
local CARDS = '/game_truco/images/cards/'
local SEAT_NAMES = { 'Norte', 'Leste', 'Sul', 'Oeste' }
local RANK_NAMES = { 'Quatro', 'Cinco', 'Seis', 'Sete', 'Dama', 'Valete', 'Rei', 'Ás', 'Dois', 'Três' }
local SUIT_NAMES = { 'Ouros', 'Espadas', 'Copas', 'Paus' }
local BETS = { [3] = 'Truco', [6] = 'Seis', [9] = 'Nove', [12] = 'Doze' }
local ORDINAL = { '1ª', '2ª', '3ª' }
-- where a seat is drawn, by how far clockwise it is from the viewer's
local SIDES = { [0] = 'Bottom', [1] = 'Left', [2] = 'Top', [3] = 'Right' }
local MINE, THEIRS = '#9fe89f', '#f7c58f'
-- the status bar: his turn, another's, little time left, something said to him
local GO, WAIT, HURRY, NOTE = '#60f860', '#c0c0c0', '#f75f5f', '#f7a55f'
local HIGHLIGHT = '#e8c77a' -- a truco, a hand or a match decided in the log
local BAR_WIDTH = 408 -- the status bar's inside
local EXIT_FLAG = 15 -- the minimap's red arrow down: the hall's door, to the south
local ACTS = { play = 'joga', answer = 'responde', eleven = 'decide' }

local window
local hub -- the tavern's tables
local state -- the table the player sits at or watches
local stateAt = 0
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

local function cardImage(id)
    return CARDS .. ((id and id > 0) and id or 'back')
end

local function isManilha(id)
    if not state or not id or id <= 0 or not state.manilha then
        return false
    end
    return math.floor((id - 1) / 4) + 1 == state.manilha
end

local function secondsLeft()
    return math.max(0, (tonumber(state and state.left) or 0) - (os.time() - stateAt))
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

-- the bar under the felt: whose turn it is, what he must do and the time
-- left, or why the match has not started
local function renderStatus()
    if not window or not state then
        return
    end
    local can = state.can or {}
    local action = myAction(state)
    local me = state.me
    -- what the server said to him, unless he has to act: that comes first
    if noteFresh() and not action then
        -- the whole of it is in the log; the bar keeps its first sentence
        setStatus({ note, (note:match('^(.-[%.:;!])%s') or note) }, NOTE)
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
        setStatus(L('Partida encerrada'), WAIT)
        return
    end
    local wait = state.wait
    if not wait then
        setStatus(state.handOver and L('Próxima mão...') or '', WAIT)
        return
    end
    local left = secondsLeft()
    local total = math.max(1, tonumber(state.total) or tonumber(state.left) or 1)
    local mine = action ~= nil
    local idle = mine and tonumber(state.idle) or 0
    local raise = can.raise and BETS[can.raise] and L(' ou peça %s', BETS[can.raise]:upper()) or ''
    local texts
    if wait.k == 'play' then
        local seat = wait.seats and wait.seats[1]
        if mine then
            texts = { L('SUA VEZ: clique em uma carta%s', raise), L('SUA VEZ: jogue uma carta') }
        else
            local partner = me and seat ~= me and teamOf(seat) == teamOf(me)
            texts = { L('Vez de %s%s: jogar uma carta', seatName(seat), partner and L(' (seu parceiro)') or ''), L('Vez de %s: jogar uma carta', seatName(seat)), L('Vez de %s', seatName(seat)) }
        end
    elseif wait.k == 'answer' then
        local asked = state.asked or {}
        local word = (BETS[asked.v] or 'Truco'):upper()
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
    local tail = L('  ·  %d s', left)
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

local function renderGame()
    local game = window.game
    local me = state.me
    local viewer = me or 3 -- who stands by sees the table from the south
    local myTeam = teamOf(viewer)
    window:setText(L('Truco  ·  Sala %d', state.t or 0) .. (myAction(state) and L('  ·  SUA VEZ') or ''))

    -- the score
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
    local duel = me ~= nil and alone and rival -- his name: one against one
    if duel then
        game.score.us:setText(L('Você %d', score[myTeam] or 0))
        game.score.them:setText(L('%s %d', rival, score[3 - myTeam] or 0))
    elseif me then
        game.score.us:setText(L('Nós %d', score[myTeam] or 0))
        game.score.them:setText(L('Eles %d', score[3 - myTeam] or 0))
    else
        game.score.us:setText(L('Norte e Sul %d', score[1] or 0))
        game.score.them:setText(L('Leste e Oeste %d', score[2] or 0))
    end
    game.score.worth:setText(state.phase == 'lobby' and '' or L('vale %d', state.value or 1))
    local rounds = {}
    for index, winner in ipairs(state.rounds or {}) do
        local who = winner == 0 and L('empate') or (me and (winner == myTeam and (duel and L('você') or L('nós')) or (duel and L('ele') or L('eles'))) or (winner == 1 and L('N/S') or L('L/O')))
        rounds[#rounds + 1] = L(ORDINAL[index]) .. ' ' .. who
    end
    game.score.rounds:setText(table.concat(rounds, L('  ·  ')))

    -- the seats and the cards on the table
    local felt = game.felt
    -- every seat that has to act now (a card, a truco's answer, the mao de
    -- onze) gets a green edge and what it is doing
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
    for seat = 1, 4 do
        local side = SIDES[(seat - viewer) % 4]
        local label = felt['seat' .. side]
        local entry = state.seats and state.seats[seat]
        if entry then
            local text = entry.n
            if state.phase == 'lobby' then
                text = text .. (entry.ready and L(' (pronto)') or '')
            else
                -- (what a seat is doing takes the dealer's mark's room: the
                -- two side seats share one line of the felt)
                if state.dealer == seat and not acting[seat] then
                    text = text .. L(' (deu as cartas)')
                end
                if entry.off then
                    text = text .. L(' (sem conexão)')
                end
                if acting[seat] then
                    text = text .. L('  ·  ') .. L(ACTS[state.wait.k] or 'joga')
                end
            end
            label:setText(text)
            label:setColor(teamOf(seat) == myTeam and MINE or THEIRS)
            label:setOn(acting[seat] == true)
        else
            label:setText(L('%s: cadeira livre', SEAT_NAMES[seat]))
            label:setColor('#7f9f86')
            label:setOn(false)
        end
        local card = felt['play' .. side]
        local id = bySeat[seat]
        card:setVisible(id ~= nil)
        if id then
            card:setImageSource(cardImage(id))
            card:setOpacity((dim and state.last.s ~= seat) and 0.45 or 1)
        end
    end
    felt.vira:setVisible(state.vira ~= nil)
    if state.vira then
        felt.vira:setImageSource(cardImage(state.vira))
        felt.viraLabel:setText(L('Vira'))
        felt.manilha:setText(state.manilha and L('Manilha: %s', RANK_NAMES[state.manilha]) or '')
    else
        felt.viraLabel:setText('')
        felt.manilha:setText('')
    end
    local center, color = '', '#ffffff'
    local ours = score[myTeam] or 0
    local theirs = score[3 - myTeam] or 0
    if state.phase == 'lobby' then
        center = L('Sentem e marquem Pronto')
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
        elseif duel then
            center = won and L('A mão é sua! +%d  (%d a %d)', points, ours, theirs) or L('A mão é de %s: +%d  (%d a %d)', rival, points, ours, theirs)
        elseif me then
            center = won and L('A mão é nossa! +%d  (%d a %d)', points, ours, theirs) or L('A mão é deles: +%d  (%d a %d)', points, ours, theirs)
        else
            center = L('Mão de %s: +%d  (%d a %d)', winner == 1 and L('Norte e Sul') or L('Leste e Oeste'), points, score[1] or 0, score[2] or 0)
        end
        color = (me and winner ~= 0) and (won and GO or NOTE) or '#ffffff'
    elseif state.blind then
        center = L('Mão de ferro')
    end
    -- why the match ended early (left, dropped, out of time), on the felt
    local full = center
    if state.phase == 'over' and state.why then
        full = full .. L(' (%s)', state.why)
    end
    felt.center:setText(#shown == 0 and full or '')
    felt.center:setColor(color)
    banner = (#shown > 0 and (state.handOver or state.phase == 'over')) and { text = center, color = color ~= '#ffffff' and color or WAIT } or nil

    -- the hand
    local can = state.can or {}
    local hand = state.hand or {}
    for index = 1, 3 do
        local button = game['hand' .. index]
        local id = hand[index]
        button:setVisible(id ~= nil)
        if id then
            button:setImageSource(cardImage(id))
            button:setEnabled(can.play and true or false)
            button:setOn(can.play and true or false)
            button:setTooltip(id > 0 and (cardName(id) .. (isManilha(id) and L(' (manilha)') or '')) or L('Mão de ferro: às cegas'))
            button.onClick = function()
                send({ a = 'play', i = index, c = (can.cover and game.cover:isChecked()) and 1 or nil })
                game.cover:setChecked(false)
            end
        end
    end
    game.cover:setVisible(can.cover and true or false)
    game.cover:setText(L('jogar coberta (não vale nada)'))
    if not can.cover then
        game.cover:setChecked(false)
    end
    game.partner:destroyChildren()
    if state.partner and #state.partner > 0 then
        game.partnerLabel:setText(L('Cartas do parceiro:'))
        for _, id in ipairs(state.partner) do
            local card = g_ui.createWidget('TrucoCard', game.partner)
            card:setSize({ width = 25, height = 35 })
            card:setImageSource(cardImage(id))
            card:setTooltip(cardName(id))
            card:setPhantom(false)
        end
    else
        game.partnerLabel:setText('')
    end

    -- what he may do now
    local a1, a2, a3
    if me and state.phase == 'lobby' then
        local entry = state.seats[me] or {}
        local stake = tonumber(state.stake) or 0
        local again = rematch and rematch == seatsKey(state.seats)
        local ready = again and L('Revanche') or (stake > 0 and L('Pronto (%s)', shortGold(stake)) or L('Pronto'))
        a1 = { entry.ready and L('Não estou pronto') or ready, function()
            send({ a = 'ready' })
        end, stake > 0 and L('Ao começar, %s gold saem do seu banco; quem vence leva tudo.', shortGold(stake)) or nil }
        if state.owner == me then
            a2 = { L('Aposta: %s...', stake > 0 and shortGold(stake) or L('nada')), function()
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
        a1 = { L('Aceitar'), function()
            send({ a = 'answer', w = 'accept' })
        end }
        a2 = { L('Correr'), function()
            send({ a = 'answer', w = 'run' })
        end }
        if can.raise then
            a3 = { L('Pedir %s', BETS[can.raise] or '?'), function()
                send({ a = 'answer', w = 'raise' })
            end }
        end
    elseif me and can.eleven then
        a1 = { L('Jogar (vale 3)'), function()
            send({ a = 'eleven', p = 1 })
        end }
        a2 = { L('Correr'), function()
            send({ a = 'eleven', p = 0 })
        end }
    elseif me and can.play and can.raise then
        a1 = { L('%s!', (BETS[can.raise] or '?'):upper()), function()
            send({ a = 'raise' })
        end, L('Pede %d tentos por esta mão: o outro lado aceita, corre ou pede mais.', can.raise) }
    end
    setButton(game.act1, a1 and a1[1], a1 and a1[2], a1 and a1[3])
    setButton(game.act2, a2 and a2[1], a2 and a2[2], a2 and a2[3])
    setButton(game.act3, a3 and a3[1], a3 and a3[2], a3 and a3[3])

    -- signs to the partner, in a match of four
    local partner = false
    for seat = 1, 4 do
        if me and seat ~= me and teamOf(seat) == myTeam and state.seats[seat] then
            partner = true
        end
    end
    setButton(game.signs, (me and partner and state.phase == 'play' and hub and hub.signs) and L('Sinal...') or nil, function()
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
        state = data
        stateAt = os.time()
        -- his turn comes with the window closed: it opens again, without the
        -- keyboard (the chat keeps it), so a turn is never lost unseen
        local action = myAction(data)
        local reopen = action ~= nil and not wasMine
        wasMine = action ~= nil
        if (sat or reopen) and window and not window:isVisible() then
            window:show()
            window:raise()
            if not tickEvent then
                tickEvent = cycleEvent(tick, 1000)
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
        if ticks % REFRESH_SECONDS == 0 then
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
        tickEvent = cycleEvent(tick, 1000)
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
