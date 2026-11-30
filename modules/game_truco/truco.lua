-- Truco: the card tables of the tavern (the server's scripts/truco, opcode
-- OPCODE, JSON). The window has two faces: the tavern's tables, to pick a
-- chair from, and the table the player sits at or stands by: the four seats
-- around the felt (his own at the bottom), the cards played, the vira, his
-- hand to click, the buttons of what he may do now and the table's log.
-- The server sends `{ hub = 1, ... }` (the tables), `{ table = 1, ... }`
-- (the table as this player sees it; `table = 0` when he leaves it),
-- `{ log = "..." }` lines and `{ note = "..." }` (why he could not sit). The Eventos window's Truco row opens this one.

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
local MINE, THEIRS, TURN = '#9fe89f', '#f7c58f', '#ffffff'

local window
local hub -- the tavern's tables
local state -- the table the player sits at or watches
local stateAt = 0
local logLines = {}
local tickEvent
local ticks = 0
local standAsked = 0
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
    lobby.intro:setText(L('A taverna do truco: três salas, uma mesa de quatro cadeiras em cada. Norte e Sul jogam juntos contra Leste e Oeste; com dois sentados em lados diferentes dá para jogar 1 contra 1. Escolha uma cadeira livre.'))
    local inside = hub and hub.inside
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

local function renderStatus()
    if not window or not state then
        return
    end
    local status = window.game.status
    if state.phase == 'lobby' then
        local stake = (tonumber(state.stake) or 0) > 0 and L('mesa de %s gold por jogador', shortGold(state.stake)) or L('sem gold na mesa')
        status:setText(L('Esperando todos marcarem Pronto  ·  %s', stake))
        status:setColor('#c0c0c0')
        return
    end
    if banner then
        status:setText(banner)
        status:setColor('#e8c77a')
        return
    end
    if state.phase == 'over' then
        status:setText(L('Partida encerrada'))
        status:setColor('#e8c77a')
        return
    end
    local wait = state.wait
    if not wait then
        status:setText(state.handOver and L('Próxima mão...') or '')
        status:setColor('#c0c0c0')
        return
    end
    local left = secondsLeft()
    local me = state.me
    local mine = false
    for _, seat in ipairs(wait.seats or {}) do
        mine = mine or seat == me
    end
    if wait.k == 'play' then
        local seat = wait.seats and wait.seats[1]
        status:setText(mine and L('Sua vez  ·  %d s', left) or L('Vez de %s  ·  %d s', seatName(seat), left))
    elseif wait.k == 'answer' then
        local asked = state.asked or {}
        local word = L(BETS[asked.v] or 'Truco'):upper()
        status:setText(mine and L('%s pediu %s: aceitar, correr ou pedir mais?  ·  %d s', seatName(asked.s), word, left) or L('%s pediu %s  ·  %d s', seatName(asked.s), word, left))
    else
        status:setText(mine and L('Mão de onze: jogar (vale 3) ou correr?  ·  %d s', left) or L('Mão de onze: o outro lado decide  ·  %d s', left))
    end
    status:setColor(mine and '#ffffff' or '#c0c0c0')
end

local function renderGame()
    local game = window.game
    local me = state.me
    local viewer = me or 3 -- who stands by sees the table from the south
    local myTeam = teamOf(viewer)
    window:setText(L('Truco  ·  Sala %d', state.t or 0))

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
    local turnSeat
    if state.wait and state.wait.k == 'play' then
        turnSeat = state.wait.seats and state.wait.seats[1]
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
                if state.dealer == seat then
                    text = text .. L(' (deu as cartas)')
                end
                if entry.off then
                    text = text .. L(' (sem conexão)')
                end
            end
            label:setText(seat == turnSeat and ('> ' .. text .. ' <') or text)
            label:setColor(seat == turnSeat and TURN or (teamOf(seat) == myTeam and MINE or THEIRS))
        else
            label:setText(L('%s: cadeira livre', SEAT_NAMES[seat]))
            label:setColor('#7f9f86')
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
    local center = ''
    if state.phase == 'lobby' then
        center = L('Sentem e marquem Pronto')
    elseif state.phase == 'over' then
        local winner = state.winner or 0
        if duel then
            center = winner == myTeam and L('Você venceu a partida!') or L('%s venceu a partida.', rival)
        else
            center = me and (winner == myTeam and L('Vocês venceram a partida!') or L('Eles venceram a partida.')) or (winner == 1 and L('Norte e Sul venceram!') or L('Leste e Oeste venceram!'))
        end
    elseif state.handOver then
        local winner = state.handWinner or 0
        if winner == 0 then
            center = L('Ninguém leva a mão')
        elseif duel then
            center = winner == myTeam and L('A mão é sua!') or L('A mão é de %s.', rival)
        elseif me then
            center = winner == myTeam and L('A mão é nossa!') or L('A mão é deles.')
        else
            center = winner == 1 and L('Mão de Norte e Sul') or L('Mão de Leste e Oeste')
        end
    elseif state.blind then
        center = L('Mão de ferro')
    end
    felt.center:setText(#shown == 0 and center or '')
    banner = (#shown > 0 and (state.handOver or state.phase == 'over')) and center or nil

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
        a1 = { entry.ready and L('Não estou pronto') or L('Pronto'), function()
            send({ a = 'ready' })
        end }
        if state.owner == me then
            a2 = { L('Mesa: %s', (tonumber(state.stake) or 0) > 0 and shortGold(state.stake) or L('sem gold')), function()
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

    window.tavern:setVisible(true)
    window.tavern:setText(L('Sair da taverna'))
    window.tavern.onClick = function()
        if me and state.phase == 'play' and os.time() - standAsked > 4 then
            standAsked = os.time()
            window.tavern:setText(L('Sair perde a partida. Sair?'))
            return
        end
        send({ a = 'leave' })
    end
    window.stand:setVisible(me ~= nil)
    window.stand:setText(L('Sair da mesa'))
    window.stand.onClick = function()
        if state and state.phase == 'play' and os.time() - standAsked > 4 then
            standAsked = os.time()
            window.stand:setText(L('Perder a partida?'))
            return
        end
        send({ a = 'stand' })
    end
    renderStatus()
end

local function renderLog()
    if window then
        window.game.logBox.log:setText(table.concat(logLines, '\n'))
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

local function onOpcode(protocol, opcode, data)
    if type(data) ~= 'table' then
        return
    end
    if data.hub then
        hub = data
        if not state then
            render()
        end
    elseif data.table == 1 then
        local sat = data.me and not (state and state.me)
        local other = not state or state.t ~= data.t
        state = data
        stateAt = os.time()
        if other then
            logLines = {}
        end
        if sat and window and not window:isVisible() then
            show()
            return
        end
        if window and window:isVisible() then
            render()
        end
    elseif data.table == 0 then
        state = nil
        logLines = {}
        if window and window:isVisible() then
            render()
            send({ a = 'hub' })
        end
    elseif data.note then
        note, noteAt = data.note, os.time()
        if window and window:isVisible() and not state then
            render()
        end
    elseif data.log then
        logLines[#logLines + 1] = '- ' .. data.log
        while #logLines > MAX_LOG do
            table.remove(logLines, 1)
        end
        if window and window:isVisible() and state then
            renderLog()
        end
    end
end

local function tick()
    ticks = ticks + 1
    if not window or not window:isVisible() then
        return
    end
    if state then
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
    window:hide()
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

local function onGameEnd()
    hub, state, logLines = nil, nil, {}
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
