-- Truco, on the map itself (the owner, 2026-12-23: "tinha que ser fácil de o
-- cara jogar; não precisaria entrar uma janela nova, usar o próprio boneco").
-- The player's character sits on a chair of the tavern and plays there:
--   - the map comes closer and centres on the table;
--   - every card played lies on the table before who played it, the vira in
--     the middle; the cards the others hold are backs before them;
--   - his own hand is under the map's middle, a box with what each key does
--     now over the screen's bottom, the score at the top;
--   - an arrow and a bar of time are over and under whoever has to act, and
--     a "TRUCO!" bursts over the head that shouts it.
-- Four keys do everything, the arrows (game_walk hands them over: seated,
-- there is nowhere to walk) and Space:
--   left, right   choose a card
--   up            plays it; yes to what was asked; another match
--   down          no: runs, gets up; on his turn turns the card face down
--   Space         TRUCO! (and seis, nove, doze); with no match, where the server
--                 lets them play (`bots`), calls the tavern's regulars to the
--                 empty chairs
-- Who only stands in the room sees the table and the score.
--
-- The server is scripts/truco/truco.lua (opcode OPCODE, JSON; the messages
-- are listed there).

local OPCODE = 152
local CARDS = '/game_truco/images/cards/'
local CRIES = '/game_truco/images/cries/'
local ZOOM = 9 -- rows of the map shown while he sits (the map wants it odd)
-- Where the cards lie, in tiles from the table's middle, all of them on its top
-- (from -0.85 to 1.25 across, from -1.02 down to 0.72: under that is the head
-- of who sits on the near side, whom no card may cover): what each seat plays,
-- the backs of what he still holds (and the way they are spread), and the vira.
local PLAYED = { { 0.2, -0.66 }, { 0.77, -0.08 }, { 0.2, 0.35 }, { -0.33, -0.08 } }
local HELD = { { -0.42, -0.82, 1, 0 }, { 1.14, 0.06, 0, 1 }, { -0.42, 0.5, 1, 0 }, { -0.73, -0.08, 0, 1 } }
local VIRA = { 0.96, -0.7 }
local RANK_NAMES = { 'Quatro', 'Cinco', 'Seis', 'Sete', 'Dama', 'Valete', 'Rei', 'Ás', 'Dois', 'Três' }
local SUIT_NAMES = { 'Ouros', 'Espadas', 'Copas', 'Paus' }
local BETS = { [3] = 'TRUCO', [6] = 'SEIS', [9] = 'NOVE', [12] = 'DOZE' }
-- a sign's button and what the partner reads over the one who makes it (the
-- server's config.signs, in its order)
local SIGNS = { 'Zap', 'Copas', 'Espadas', 'Ouros', 'Três', 'Nada', 'Truca!' }
local STEP = { { 0, -1 }, { 1, 0 }, { 0, 1 }, { -1, 0 } } -- from the table to each seat
local TILT = { 4, -5, -3, 6 } -- a card thrown is never quite straight
local OURS, THEIRS, TIED = '#5fbf5f', '#d9904f', '#a0a0a0'
local GO, WAIT, HURRY, NOTE = '#60f860', '#c0c0c0', '#f75f5f', '#f7a55f'
local EXIT_FLAG = 15 -- the minimap's red arrow down: the hall's door
local HOLD_MS = 260 -- a key held down is one press

local state, stateAt = nil, 0
local hud, hand, quit, signs, stakes -- the boxes over the map
local onTable = {} -- name -> the widget attached to a tile
local picked = 1 -- the card chosen in the hand
local covered = false -- it will be played face down
local seatedView = false -- the map is close to the table
local zoomEvent, tickEvent
local pops = {} -- the shouts on the screen
local leaveBox
local note, noteAt = nil, 0
local exitFlag
local inside = false -- a guest of the tavern (not of the temple's table)
local atPoker = false -- on a chair of the poker, in the same tavern
local tavern -- the box of a guest on his feet: what to do there, and the way out
local lastKey = {}
local lastHand -- the hand (its number of cards dealt) the choice belongs to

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

local turnedAt = 0
local function send(data)
    local protocol = g_game.getProtocolGame()
    if not protocol then
        return
    end
    protocol:sendExtendedJSONOpcode(OPCODE, data)
    -- the server puts out who neither walks nor turns for a quarter of an
    -- hour, and at the table he only sits: a turn to where he looks already
    local player = g_game.getLocalPlayer()
    if player and data.a ~= 'hub' and data.a ~= 'stand' and g_clock.millis() - turnedAt > 60000 then
        turnedAt = g_clock.millis()
        g_game.turn(player:getDirection())
    end
end

local function mapPanel()
    return modules.game_interface and modules.game_interface.getMapPanel()
end

local function alive(widget)
    return widget and not widget:isDestroyed()
end

local function teamOf(seat)
    return (seat - 1) % 2 + 1
end

local function cardName(id)
    if not id or id <= 0 then
        return L('carta virada')
    end
    return RANK_NAMES[math.floor((id - 1) / 4) + 1] .. ' de ' .. SUIT_NAMES[(id - 1) % 4 + 1]
end

local function isManilha(id)
    return state and id and id > 0 and state.manilha == math.floor((id - 1) / 4) + 1
end

local function seatName(seat)
    local entry = state and state.seats and state.seats[seat]
    return entry and entry.n or '?'
end

local function shortGold(value)
    value = tonumber(value) or 0
    return value >= 1000 and value % 1000 == 0 and (value / 1000) .. 'k' or tostring(value)
end

local function secondsLeft()
    return math.max(0, (tonumber(state and state.left) or 0) - (g_clock.millis() - stateAt) / 1000)
end

local function seatedCount()
    local count = 0
    for seat = 1, 4 do
        count = count + (state.seats and state.seats[seat] and 1 or 0)
    end
    return count
end

-- ------------------------------------------------------------ the camera

local function tileSize()
    return modules.game_interface.getMapTileSize()
end

local render

local function stopZoom()
    if zoomEvent then
        removeEvent(zoomEvent)
        zoomEvent = nil
    end
end

-- closer in a few steps, the table a little over the middle: his hand is
-- under it
local function comeCloser()
    local panel = mapPanel()
    if seatedView or not panel or not state or not state.at then
        return
    end
    seatedView = true
    local at = { x = state.at.x, y = state.at.y + 1, z = state.at.z }
    local rows = math.max(ZOOM, math.floor(panel:getZoom() / 2) * 2 + 1)
    modules.game_interface.focusMap(at, rows)
    stopZoom()
    zoomEvent = cycleEvent(function()
        rows = rows - 2
        if rows <= ZOOM or not seatedView then
            stopZoom()
        end
        if seatedView then
            modules.game_interface.focusMap(at, math.max(ZOOM, rows))
            if rows <= ZOOM then
                render()
            end
        end
    end, 90)
end

-- the life and mana arcs would lie over the table
local function hideArcs(hidden)
    local arcs = modules.game_healthcircle
    if arcs and arcs.hideCircles then
        arcs.hideCircles(hidden)
    end
    local panel = modules.game_brevespanel
    if panel and panel.quietMap then
        panel.quietMap(hidden)
    end
end

local function goBack()
    if not seatedView then
        return
    end
    seatedView = false
    stopZoom()
    hideArcs(false)
    modules.game_interface.releaseMap()
end

-- ------------------------------------------------------------ on the table

local function drop(name)
    local entry = onTable[name]
    if entry then
        if entry.event then
            removeEvent(entry.event)
        end
        if alive(entry.widget) then
            entry.widget:destroy()
        end
        onTable[name] = nil
    end
end

local function dropAll()
    for name in pairs(onTable) do
        drop(name)
    end
    for widget in pairs(pops) do
        if alive(widget) then
            widget:destroy()
        end
        pops[widget] = nil
    end
end

-- a widget on a tile, `dx`, `dy` tiles from the table's middle, its own
-- middle on the tile's. The map drops it when it reads the tile again: then
-- the next render makes it anew
local function place(name, style, dx, dy, setup)
    local entry = onTable[name]
    if entry and (not alive(entry.widget) or not entry.widget:getParent() or entry.dx ~= dx or entry.dy ~= dy) then
        drop(name)
        entry = nil
    end
    local made = false
    if not entry then
        local pos = { x = state.at.x + dx, y = state.at.y + dy, z = state.at.z }
        local tile = g_map.getTile(pos)
        if not tile then
            return nil
        end
        local widget = g_ui.createWidget(style)
        tile:attachWidget(widget)
        if not widget:getParent() then
            widget:destroy()
            return nil
        end
        entry = { widget = widget, dx = dx, dy = dy }
        onTable[name] = entry
        made = true
    end
    setup(entry.widget, made, entry)
    return entry.widget
end

local function centre(widget, ox, oy)
    local size = tileSize()
    modules.game_interface.moveOnMap(widget, (size - widget:getWidth()) / 2 + (ox or 0) * size, (size - widget:getHeight()) / 2 + (oy or 0) * size)
end

-- a card flies from its owner to its place
local function fly(entry, seat)
    local widget = entry.widget
    local step = STEP[seat]
    local start = g_clock.millis()
    -- (it hangs from the tile before its owner)
    local ox, oy = PLAYED[seat][1] - step[1], PLAYED[seat][2] - step[2]
    centre(widget, ox + step[1], oy + step[2])
    entry.event = cycleEvent(function()
        if not alive(widget) then
            removeEvent(entry.event)
            entry.event = nil
            return
        end
        local part = math.min(1, (g_clock.millis() - start) / 200)
        local left = (1 - part) * (1 - part)
        centre(widget, ox + step[1] * left, oy + step[2] * left)
        if part >= 1 then
            removeEvent(entry.event)
            entry.event = nil
        end
    end, 16)
end

local function cardSize(part)
    local size = tileSize() * part
    return { width = math.floor(size * 50 / 70), height = math.floor(size) }
end

-- a shout that pops up over a seat (or the table's middle), stands and goes
local function pop(picture, dx, dy, width, stay)
    if not state or not state.at then
        return
    end
    local tile = g_map.getTile({ x = state.at.x + dx, y = state.at.y + dy, z = state.at.z })
    if not tile then
        return
    end
    local widget = g_ui.createWidget('TrucoCry')
    widget:setImageSource(CRIES .. picture)
    tile:attachWidget(widget)
    if not widget:getParent() then
        widget:destroy()
        return
    end
    pops[widget] = true
    local start = g_clock.millis()
    local event
    local function frame()
        if not alive(widget) then
            removeEvent(event)
            pops[widget] = nil
            return
        end
        local at = g_clock.millis() - start
        local scale = 1
        if at < 130 then
            scale = 0.5 + 0.6 * at / 130
        elseif at < 230 then
            scale = 1.1 - 0.1 * (at - 130) / 100
        end
        local full = tileSize() * width * scale
        widget:setSize({ width = math.floor(full), height = math.floor(full * 0.33) })
        centre(widget, 0, dy < 0 and -0.35 or -0.55)
        if at > stay then
            widget:setOpacity(math.max(0, 1 - (at - stay) / 250))
        end
        if at > stay + 250 then
            removeEvent(event)
            pops[widget] = nil
            widget:destroy()
        end
    end
    event = cycleEvent(frame, 16)
    frame()
end

local function drawTable()
    local tile = tileSize()
    local played, over = state.played or {}, false
    if #played == 0 and state.last then
        played, over = state.last.p or {}, true
    end
    local shown = {}
    for _, play in ipairs(state.phase ~= 'lobby' and played or {}) do
        shown[play.s] = play.c
    end
    local acting = {}
    if state.phase == 'play' and state.wait then
        for _, seat in ipairs(state.wait.seats or {}) do
            acting[seat] = true
        end
    end
    for seat = 1, 4 do
        local step = STEP[seat]
        local entry = state.seats and state.seats[seat]
        local id = shown[seat]
        local name = 'card' .. seat
        -- the card he played, before him
        if id then
            local old = onTable[name]
            if old and (old.id ~= id or old.over and not over) then
                drop(name)
            end
            place(name, 'TrucoCard', step[1], step[2], function(card, made, self)
                self.id, self.over = id, over
                card:setSize(cardSize(0.72))
                card:setImageSource(CARDS .. (id > 0 and id or 'back'))
                card:setRotation(TILT[seat])
                -- the round is over: the card that took it stays bright
                card:setOpacity((over and state.last.s ~= seat) and 0.45 or 1)
                card:setImageColor((isManilha(id) and not over) and '#fff2b0' or 'white')
                if made and not over then
                    fly(self, seat)
                elseif not self.event then
                    centre(card, PLAYED[seat][1] - step[1], PLAYED[seat][2] - step[2])
                end
            end)
        else
            drop(name)
        end
        -- the backs of the cards he still holds, at the table's edge
        local held = (entry and state.phase == 'play' and seat ~= state.me) and tonumber(entry.cards) or 0
        for index = 1, 3 do
            local back = 'back' .. seat .. index
            if index <= held then
                place(back, 'TrucoBack', step[1], step[2], function(card)
                    local height = math.floor(tile * 0.34)
                    card:setSize({ width = math.floor(height * 0.7), height = height })
                    local along, at = (index - (held + 1) / 2) * 0.2, HELD[seat]
                    centre(card, at[1] + along * at[3] - step[1], at[2] + along * at[4] - step[2])
                end)
            else
                drop(back)
            end
        end
        -- whose turn it is
        if acting[seat] and entry then
            place('arrow' .. seat, 'TrucoArrow', step[1] * 2, step[2] * 2, function(arrow)
                -- (the score is over the seat at the top: there it goes beside him)
                centre(arrow, seat == 1 and -1.05 or -0.2, seat == 1 and -0.35 or -1.2)
            end)
            -- (his own time is on the box of the keys: his cards lie there)
            place('time' .. seat, 'TrucoTime', step[1] * 2, step[2] * 2, function(bar)
                bar:setVisible(seat ~= state.me)
                bar:setWidth(math.floor(tile * 0.8))
                centre(bar, 0, 0.5)
            end)
        else
            drop('arrow' .. seat)
            drop('time' .. seat)
        end
        -- ready or not, before a match
        if state.phase == 'lobby' and entry and not entry.ready then
            place('tag' .. seat, 'TrucoTag', step[1] * 2, step[2] * 2, function(tag)
                tag:setText(L('pensando...'))
                centre(tag, 0, 0.55)
            end)
        elseif not (onTable['tag' .. seat] and onTable['tag' .. seat].sign) then
            drop('tag' .. seat)
        end
    end
    -- the deck and the vira
    if state.phase ~= 'lobby' and state.vira then
        if onTable.vira and onTable.vira.id ~= state.vira then
            drop('vira')
        end
        place('deck', 'TrucoCard', 0, 0, function(card)
            card:setSize(cardSize(0.56))
            card:setImageSource(CARDS .. 'back')
            card:setRotation(-14)
            centre(card, VIRA[1] - 0.14, VIRA[2] - 0.02)
        end)
        place('vira', 'TrucoCard', 0, 0, function(card, made, self)
            self.id = state.vira
            card:setSize(cardSize(0.56))
            card:setImageSource(CARDS .. state.vira)
            card:setRotation(8)
            centre(card, VIRA[1] + 0.05, VIRA[2])
        end)
    else
        drop('deck')
        drop('vira')
    end
end

-- ------------------------------------------------------------ the score

local function askLeave()
    if leaveBox then
        return
    end
    local function close()
        if leaveBox then
            leaveBox:destroy()
            leaveBox = nil
        end
    end
    -- (against bots there is nothing to lose, nobody is left waiting)
    local people = 0
    for seat = 1, 4 do
        local entry = state.seats and state.seats[seat]
        people = people + ((entry and not entry.bot) and 1 or 0)
    end
    if people < 2 and (state.pot or 0) == 0 then
        send({ a = 'stand' })
        return
    end
    local text = state.pot and state.pot > 0 and L('Desistir? O outro lado leva a partida e o gold da mesa.')
        or L('Desistir? O outro lado leva a partida.')
    leaveBox = displayGeneralBox(L('Truco'), text, {
        { text = L('Desistir'), callback = function()
            close()
            send({ a = 'stand' })
        end },
        { text = L('Continuar'), callback = close },
        anchor = AnchorHorizontalCenter,
    }, nil, close)
end

-- who only passes by, further than this from the table (the one in the
-- temple is on everybody's screen), gets the cards but not the score's box
local NEAR = 4
local function near()
    local player = not state.me and g_game.getLocalPlayer()
    local pos = player and player:getPosition()
    return not pos or (pos.z == state.at.z and math.max(math.abs(pos.x - state.at.x), math.abs(pos.y - state.at.y)) <= NEAR)
end

-- the task card steps under the score's box, and back up when it goes
local function placeCorners()
    addEvent(function()
        local tasks = modules.game_hunttasks
        if tasks and tasks.TaskTier then
            tasks.TaskTier.placeCorners()
        end
    end)
end

local function dropScore()
    if alive(hud) then
        hud:destroy()
        placeCorners()
    end
    hud = nil
end

local function drawScore()
    local panel = mapPanel()
    if not panel then
        return
    end
    -- (between two games there is no score, nor with the chairs empty: only
    -- who sits there keeps the box, for the stake)
    local seated = false
    for seat = 1, 4 do
        seated = seated or (state and state.seats and state.seats[seat]) and true or false
    end
    if not near() or not state.me and (state.phase == 'lobby' or not seated) then
        dropScore()
        return
    end
    if not alive(hud) then
        hud = g_ui.createWidget('TrucoScore', panel)
        for index = 1, 3 do
            local dot = g_ui.createWidget('TrucoRound', hud.rounds)
            dot:setId('round' .. index)
            dot:addAnchor(AnchorLeft, 'parent', AnchorLeft)
            dot:addAnchor(AnchorVerticalCenter, 'parent', AnchorVerticalCenter)
            dot:setMarginLeft((index - 1) * 16)
        end
    end
    local mine = state.me and teamOf(state.me) or 1
    local score = state.score or { 0, 0 }
    local names = { {}, {} }
    for seat = 1, 4 do
        if state.seats and state.seats[seat] then
            table.insert(names[teamOf(seat)], state.seats[seat].n)
        end
    end
    local function side(team)
        if state.me and team == mine then
            return L('Nós')
        end
        return #names[team] == 1 and names[team][1] or (state.me and L('Eles') or table.concat(names[team], ' e '))
    end
    hud.points:setText(string.format('%d  x  %d', score[mine] or 0, score[3 - mine] or 0))
    hud.us:setText(side(mine))
    hud.them:setText(side(3 - mine))
    local worth = ''
    if state.phase == 'lobby' then
        worth = state.stake and state.stake > 0 and L('Valendo %s por jogador', shortGold(state.stake)) or L('Até %d, pela honra', 12)
        hud.points:setText('')
        hud.us:setText('')
        hud.them:setText('')
    elseif state.phase == 'play' then
        worth = (state.value or 1) > 1 and L('A mão vale %d', state.value) or L('Vale 1')
    end
    hud.worth:setText(worth)
    hud.manilha:setText((state.phase == 'play' and state.manilha) and L('Manilha: %s', RANK_NAMES[state.manilha]) or '')
    -- the points in the middle, so both sides are as wide as the wider one
    local left = 54 + hud.manilha:getTextSize().width + 10 + hud.us:getTextSize().width
    local right = hud.them:getTextSize().width + 14 + hud.worth:getTextSize().width
    local width = 2 * (math.max(left, right) + 24) + hud.points:getTextSize().width
    if width > panel:getWidth() - 8 then
        hud.manilha:setText('')
        width = 2 * (math.max(54 + hud.us:getTextSize().width, right) + 24) + hud.points:getTextSize().width
    end
    local before = hud:getWidth()
    hud:setWidth(math.min(panel:getWidth() - 8, math.max(360, width)))
    if hud:getWidth() ~= before or not hud.placed then
        hud.placed = true
        placeCorners()
    end
    for index = 1, 3 do
        local winner = state.rounds and state.rounds[index]
        local dot = hud.rounds:getChildById('round' .. index)
        dot:setVisible(state.phase == 'play')
        dot:setBackgroundColor(winner == nil and '#1c1c1c' or (winner == 0 and TIED or (winner == mine and OURS or THEIRS)))
    end
end

-- ------------------------------------------------------------ the hand

local function play(index)
    if not (state and state.can and state.can.play and state.hand and state.hand[index]) then
        return
    end
    send({ a = 'play', i = index, c = (covered and state.can.cover) and 1 or nil })
    covered = false
end

-- what each key does now: { up, down, space, side } of { word, action }, the
-- box's text and its colour
local function choices()
    local can = state.can or {}
    local keys = {}
    if state.phase == 'over' then
        local won = state.winner == teamOf(state.me)
        keys.up = { L('jogar outra'), function() send({ a = 'go' }) end }
        keys.down = { L('levantar'), function() send({ a = 'stand' }) end }
        local text = won and L('Vitória! %d a %d', state.score[teamOf(state.me)], state.score[3 - teamOf(state.me)])
            or L('Perdeu esta. %d a %d', state.score[teamOf(state.me)], state.score[3 - teamOf(state.me)])
        if won and state.paid then
            text = text .. L('  +%s gold', shortGold(state.paid))
        end
        return keys, text, won and GO or NOTE
    end
    if state.phase == 'lobby' then
        local entry = state.seats[state.me] or {}
        local count = seatedCount()
        keys.down = { L('levantar'), function() send({ a = 'stand' }) end }
        if not entry.ready then
            keys.up = { L('aceitar'), function() send({ a = 'go' }) end }
            return keys, state.stake > 0 and L('A mesa vale %s gold por jogador', shortGold(state.stake)) or L('Jogar?'), NOTE
        end
        if state.bots and state.stake == 0 and count < 4 then
            keys.space = { count == 1 and L('chamar um bot') or L('completar com bots (2 x 2)'), function() send({ a = 'bots' }) end }
        end
        if state.startIn then
            keys.up = { L('já!'), function() send({ a = 'go' }) end }
            return keys, L('Começa em %d...', math.max(0, math.ceil(state.startIn - (g_clock.millis() - stateAt) / 1000))), GO
        end
        return keys, count == 3 and L('Falta um para a dupla') or (count == 1 and L('Falta alguém na mesa') or L('Esperando a mesa')), WAIT
    end
    if can.eleven then
        keys.up = { L('joga (vale 3)'), function() send({ a = 'eleven', p = 1 }) end }
        keys.down = { L('corre'), function() send({ a = 'eleven' }) end }
        return keys, L('Mão de onze: joga?'), NOTE
    end
    if can.answer then
        local asked = state.asked or {}
        keys.up = { L('desce!'), function() send({ a = 'answer', w = 'accept' }) end }
        keys.down = { L('corre'), function() send({ a = 'answer', w = 'run' }) end }
        if can.raise then
            keys.space = { (BETS[can.raise] or '') .. '!', function() send({ a = 'answer', w = 'raise' }) end }
        end
        return keys, L('%s pediu %s! Vale %d', seatName(asked.s), BETS[asked.v] or 'TRUCO', asked.v or 3), HURRY
    end
    if can.play then
        keys.side = { L('escolher'), function() end }
        keys.up = { covered and L('jogar virada') or L('jogar'), function() play(picked) end }
        if can.cover then
            keys.down = { covered and L('desvirar') or L('virar a carta'), function()
                covered = not covered
                render()
            end }
        end
        if can.raise then
            keys.space = { (BETS[can.raise] or '') .. '!', function() send({ a = 'raise' }) end }
        end
        local id = state.hand and state.hand[picked]
        local text = L('Sua vez')
        if id and id > 0 then
            text = text .. L(': ') .. cardName(id) .. (isManilha(id) and L(' (manilha!)') or '')
        end
        return keys, text, GO
    end
    if state.handOver then
        if state.handWinner == 0 then
            return keys, L('Empatou: ninguém pontua'), WAIT
        end
        local ours = state.handWinner == teamOf(state.me)
        return keys, ours and L('A mão é nossa: +%d', state.points or 1) or L('A mão é deles: +%d', state.points or 1), ours and GO or NOTE
    end
    if state.wait and state.wait.k ~= 'play' then
        return keys, L('Esperando a resposta...'), WAIT
    end
    local who = state.wait and state.wait.seats and state.wait.seats[1]
    return keys, who and L('Vez de %s', seatName(who)) or '', WAIT
end

-- the keys in the order they are shown: an arrow's picture, or a word
local ORDER = { { 'side', 34 }, { 'up', 23 }, { 'down', 23 }, { 'space' } }

local function drawPrompt()
    local keys, text, color = choices()
    if note and g_clock.millis() - noteAt < 5000 then
        text, color = note, NOTE
    end
    local prompt = hand.prompt
    prompt.text:setText(text)
    prompt.text:setColor(color)
    local box = prompt.keys
    -- (made again only when a key changes: the box is drawn every second)
    local room = mapPanel():getWidth() - 36
    local sign = tostring(room)
    for _, order in ipairs(ORDER) do
        sign = sign .. '|' .. (keys[order[1]] and keys[order[1]][1] or '')
    end
    local width = 0
    if box.sign ~= sign then
        box.sign = sign
        box:destroyChildren()
        local rows, widest = 1, 0
        for _, order in ipairs(ORDER) do
            local key = keys[order[1]]
            if key then
                local cap = g_ui.createWidget('TrucoKey', box)
                if order[2] then
                    cap.cap:setTextAutoResize(false)
                    cap.cap:setPadding(0)
                    cap.cap:setImageBorder(0)
                    cap.cap:setImageSource('/game_truco/images/key_' .. order[1])
                    cap.cap:setSize({ width = order[2], height = 18 })
                else
                    cap.cap:setText(L('Espaço'))
                end
                cap.word:setText(key[1])
                cap.word:setColor(order[1] == 'space' and '#f7c56f' or '#dfdfdf')
                cap:setWidth(cap.cap:getWidth() + 5 + cap.word:getTextSize().width + 2)
                cap:addAnchor(AnchorLeft, 'parent', AnchorLeft)
                cap:addAnchor(AnchorTop, 'parent', AnchorTop)
                if width > 0 and width + cap:getWidth() > room then
                    -- (a narrow window: the rest under them)
                    widest, width, rows = math.max(widest, width), 0, rows + 1
                end
                cap:setMarginLeft(width)
                cap:setMarginTop((rows - 1) * 24)
                width = width + cap:getWidth() + 14
                local name = order[1]
                cap.onClick = function()
                    local now = state and choices()
                    if now and now[name] then
                        now[name][2]()
                    end
                end
            end
        end
        box.rows = (rows > 1 or width > 0) and rows or 0
        box:setWidth(math.max(0, widest - 14, width - 14))
        box:setHeight(math.max(22, box.rows * 24 - 2))
    end
    prompt:setHeight(box.rows == 0 and 28 or 32 + 24 * box.rows)
    prompt:setWidth(math.max(200, box:getWidth() + 24, prompt.text:getTextSize().width + 24))
    -- (a key outside the hand's own width would not be drawn)
    hand:setWidth(math.max(340, prompt:getWidth()))
end

-- his cards are as large as the window allows: 83 x 117, less in a low one,
-- where they would lie over the table
local function handScale()
    return math.max(0.55, math.min(1, mapPanel():getHeight() / 540))
end

-- a column of buttons right of the keys, or over them in a narrow window. It
-- stays where the widest keys of the match put it: a button does not move away
-- from the mouse when the turn passes
local reach = 216 -- (his turn: four keys)
local function beside(column, above)
    local free = mapPanel():getWidth() / 2 - column:getWidth() / 2 - 4
    reach = math.max(reach, hand.prompt:getWidth() / 2)
    local wanted = reach + column:getWidth() / 2 + 8
    column:setMarginLeft(math.floor(math.min(free, wanted)))
    column:setMarginBottom(hand:getMarginBottom() + (wanted > free and hand:getHeight() + 4 or 0) + (above or 0))
end

local function drawHand()
    local panel = mapPanel()
    if not panel then
        return
    end
    if not alive(hand) then
        hand = g_ui.createWidget('TrucoHand', panel)
        hand.prompt = g_ui.createWidget('TrucoPrompt', hand)
        hand.cards = {}
    end
    local cards = state.phase == 'play' and state.hand or {}
    picked = math.max(1, math.min(picked, math.max(1, #cards)))
    local mine = state.can and state.can.play
    local scale = handScale()
    hand:setHeight(math.floor(117 * scale) + 70)
    for index = 1, 3 do
        local id = cards[index]
        local widget = hand.cards[index]
        if id then
            if not alive(widget) then
                widget = g_ui.createWidget('TrucoHandCard', hand)
                widget:addAnchor(AnchorTop, 'parent', AnchorTop)
                widget:addAnchor(AnchorHorizontalCenter, 'parent', AnchorHorizontalCenter)
                hand.cards[index] = widget
                widget.onClick = function()
                    picked = index
                    play(index)
                end
                widget.onHoverChange = function(_, hovered)
                    if hovered and state and state.can and state.can.play and picked ~= index then
                        picked, covered = index, false
                        render()
                    end
                end
            end
            local chosen = mine and index == picked
            widget:setImageSource(CARDS .. 'big/' .. ((id > 0 and not (chosen and covered)) and id or 'back'))
            widget:setSize({ width = math.floor(83 * scale), height = math.floor(117 * scale) })
            widget:setMarginLeft(math.floor((index - (#cards + 1) / 2) * 90 * scale))
            widget:setMarginTop(chosen and 0 or 12)
            widget:setRotation(0)
            widget:setOpacity(mine and 1 or 0.85)
            widget:setImageColor(isManilha(id) and '#fff2b0' or 'white')
            widget:setTooltip(cardName(id))
        elseif alive(widget) then
            widget:destroy()
            hand.cards[index] = nil
        end
    end
    drawPrompt()
    hand:raise() -- (a notice that comes later lies under it)
    hand:setMarginBottom(6)

    -- giving up, while there is a match (before and after it "levantar" is one
    -- of the keys). Not in the box: it grows on his turn, and a key would be
    -- under the mouse that was going to the button
    if state.phase == 'play' then
        if not alive(quit) then
            quit = g_ui.createWidget('TrucoQuit', panel)
            quit:setText(L('Desistir'))
            quit:addAnchor(AnchorBottom, 'parent', AnchorBottom)
            quit:addAnchor(AnchorHorizontalCenter, 'parent', AnchorHorizontalCenter)
            quit.onClick = askLeave
        end
        beside(quit)
    elseif alive(quit) then
        quit:destroy()
        quit = nil
    end

    -- the signs, with a partner at the table
    local partner = state.me and state.phase == 'play' and state.seats and state.seats[(state.me + 1) % 4 + 1]
    if partner and not partner.bot then
        if not alive(signs) then
            signs = g_ui.createWidget('TrucoSigns', panel)
            signs:addAnchor(AnchorBottom, 'parent', AnchorBottom)
            signs:addAnchor(AnchorHorizontalCenter, 'parent', AnchorHorizontalCenter)
            for index, word in ipairs(SIGNS) do
                local button = g_ui.createWidget('TrucoSign', signs)
                button:setText(L(word))
                button.onClick = function()
                    send({ a = 'sign', n = index })
                end
            end
        end
        beside(signs, quit:getHeight() + 4)
    elseif alive(signs) then
        signs:destroy()
        signs = nil
    end

    -- the gold of the table: who sat first chooses, before a match
    if state.phase == 'lobby' and state.stakes and state.owner == state.me then
        if alive(stakes) and stakes.shown ~= state.stake then
            stakes:destroy()
            stakes = nil
        end
        if not alive(stakes) then
            stakes = g_ui.createWidget('TrucoStakes', panel)
            stakes.shown = state.stake
            stakes:addAnchor(AnchorBottom, 'parent', AnchorBottom)
            stakes:addAnchor(AnchorHorizontalCenter, 'parent', AnchorHorizontalCenter)
            for _, stake in ipairs(state.stakes) do
                local button = g_ui.createWidget('TrucoStake', stakes)
                button:setText(stake == 0 and L('pela honra') or shortGold(stake) .. ' gold')
                button:setOn(stake == state.stake)
                button.onClick = function()
                    send({ a = 'stake', v = stake })
                end
            end
        end
        beside(stakes)
    elseif alive(stakes) then
        stakes:destroy()
        stakes = nil
    end
end

local function clearHand()
    if alive(hand) then
        hand:destroy()
    end
    hand = nil
    reach = 216 -- (his turn: four keys)
    if alive(quit) then
        quit:destroy()
    end
    quit = nil
    if alive(signs) then
        signs:destroy()
    end
    signs = nil
    if alive(stakes) then
        stakes:destroy()
    end
    stakes = nil
end

-- ------------------------------------------------------------ everything

render = function()
    if not state or not state.at then
        return
    end
    drawTable()
    drawScore()
    if state.me then
        drawHand()
    else
        clearHand()
    end
end

-- the bars of time, the countdown, and what the map dropped meanwhile
local ticks = 0
local function tick()
    if not state then
        return
    end
    ticks = ticks + 1
    if ticks % 10 == 0 then
        render()
    end
    local left, total = secondsLeft(), tonumber(state.total) or 25
    if alive(hand) then
        local mine = state.phase == 'play' and state.can and (state.can.play or state.can.answer or state.can.eleven)
        local part = mine and math.min(1, left / total) or 0
        hand.prompt.time:setWidth(math.floor((hand.prompt:getWidth() - 4) * part))
        hand.prompt.time:setBackgroundColor(part > 0.5 and GO or (part > 0.25 and NOTE or HURRY))
    end
    for seat = 1, 4 do
        local bar = onTable['time' .. seat]
        if bar and alive(bar.widget) then
            local part = math.min(1, left / total)
            bar.widget.fill:setWidth(math.floor((bar.widget:getWidth() - 2) * part))
            bar.widget.fill:setBackgroundColor(part > 0.5 and GO or (part > 0.25 and NOTE or HURRY))
        end
        local arrow = onTable['arrow' .. seat]
        if arrow and alive(arrow.widget) then
            centre(arrow.widget, seat == 1 and -1.05 or -0.2, (seat == 1 and -0.35 or -1.2) + 0.08 * math.sin(g_clock.millis() / 150))
        end
    end
end

-- Space is the action key while he sits (game_minigame holds it, with the
-- chat on too)
local function onSpace()
    local keys = state and state.me and choices()
    if keys and keys.space then
        keys.space[2]()
    end
end

local function holdSpace(on)
    local minigame = modules.game_minigame
    if minigame and minigame.holdSpace then
        minigame.holdSpace('truco', on and onSpace or nil)
    end
end

local function closeAll()
    dropAll()
    clearHand()
    dropScore()
    if tickEvent then
        removeEvent(tickEvent)
        tickEvent = nil
    end
    if leaveBox then
        leaveBox:destroy()
        leaveBox = nil
    end
    holdSpace(false)
    goBack()
    state = nil
end

---An arrow of his (game_walk, before the step): true when the table takes it.
function onWalkKey(dir)
    if not state or not state.me then
        return false
    end
    -- a key held down repeats: only its first call counts (the sides go on)
    local now = g_clock.millis()
    local held = now - (lastKey[dir] or 0) < HOLD_MS
    lastKey[dir] = now
    if held then
        return true
    end
    if dir == West or dir == East then
        local cards = state.phase == 'play' and state.hand or {}
        if #cards > 1 then
            picked = (picked - 1 + (dir == East and 1 or -1)) % #cards + 1
            covered = false
            render()
        end
        return true
    end
    local keys = choices()
    local key = (dir == North and keys.up) or (dir == South and keys.down)
    if key then
        key[2]()
    end
    return true
end

-- a mark on the guest's minimap over the hall's door
local function markExit(pos)
    local map = modules.game_minimap and modules.game_minimap.getMiniMapUi and modules.game_minimap.getMiniMapUi()
    if not map then
        return
    end
    if exitFlag then
        map:removeFlag(exitFlag)
        exitFlag = nil
    end
    if type(pos) == 'table' and pos.x then
        exitFlag = { x = pos.x, y = pos.y, z = pos.z }
        map:addFlag(exitFlag, EXIT_FLAG, L('Saída da taverna'), true)
    end
end

-- on his feet in the tavern: over the bottom, where his cards go when he sits
-- (the owner, 2026-12-27: is it clear how to leave each event?)
local function drawTavern()
    local panel = mapPanel()
    if not inside or atPoker or (state and state.me) or not panel then
        if alive(tavern) then
            tavern:destroy()
        end
        tavern = nil
        return
    end
    if alive(tavern) then
        return
    end
    tavern = g_ui.createWidget('TrucoTavern', panel)
    tavern.title:setText(L('Taverna'))
    tavern.text:setText(L('Sente em uma cadeira livre para jogar'))
    tavern.leave:setText(L('Sair da taverna'))
    tavern.leave.onClick = function()
        send({ a = 'leave' })
    end
    tavern:setWidth(tavern.text:getTextSize().width + tavern.leave:getWidth() + 32)
end

---The poker table's (game_poker): he sat down there, or got up.
function seatedAtPoker(on)
    if atPoker ~= on then
        atPoker = on
        drawTavern()
    end
end

local function say(text)
    note, noteAt = text, g_clock.millis()
    if state and state.me and alive(hand) then
        drawPrompt()
    end
end

local function onOpcode(protocol, opcode, data)
    if type(data) ~= 'table' then
        return
    end
    if data.hub then
        markExit(data.inside and data.exit or nil)
        inside = data.inside ~= nil
        drawTavern()
    elseif data.table == 1 then
        local before = state
        if before and before.t ~= data.t then
            closeAll()
            before = nil
        end
        if data.me and not (state and state.me) then
            -- (the key he walked onto the chair with, still held, chooses nothing)
            local now = g_clock.millis()
            for _, dir in ipairs({ North, East, South, West }) do
                lastKey[dir] = now
            end
        end
        state, stateAt = data, g_clock.millis()
        -- new cards: the choice starts at the first one again
        if data.phase == 'play' and #(data.hand or {}) == 3 and lastHand ~= data.vira then
            picked, covered = 1, false
        end
        lastHand = data.phase == 'play' and data.vira or nil
        -- (shouted at whoever saw the match end: not at who gave it up, whom the
        -- table let go of first, nor at who walks by a match already over)
        if data.phase == 'over' and before and before.phase ~= 'over' and data.at then
            local won = data.me == nil or data.winner == teamOf(data.me)
            pop(won and 'vitoria' or 'derrota', 0, 0, 2.5, 2000)
        end
        if data.me then
            comeCloser()
            hideArcs(true)
            holdSpace(true)
        else
            holdSpace(false)
            goBack()
        end
        if not tickEvent then
            tickEvent = cycleEvent(tick, 100)
        end
        render()
        drawTavern()
    elseif data.table == 0 then
        if not state or not data.t or state.t == data.t then
            closeAll()
        end
        drawTavern()
    elseif data.cry then
        if state and STEP[data.s] then
            local big = data.cry ~= 'desce' and data.cry ~= 'corro' and data.cry ~= 'joga'
            pop(data.cry, STEP[data.s][1] * 2, STEP[data.s][2] * 2, big and 2 or 1.4, big and 1200 or 900)
        end
    elseif data.sign then
        local word = L(SIGNS[data.n] or '')
        if state and STEP[data.s] then
            -- over whoever made it, a few seconds
            local step, name = STEP[data.s], 'tag' .. data.s
            drop(name)
            place(name, 'TrucoTag', step[1] * 2, step[2] * 2, function(tag, _, self)
                self.sign = true
                tag:setText(L('sinal: ') .. word)
                tag:setColor('#9fe89f')
                centre(tag, 0, 0.75)
            end)
            local mine = onTable[name]
            scheduleEvent(function()
                if mine and onTable[name] == mine then
                    drop(name)
                end
            end, 4000)
        end
    elseif data.note then
        say(data.note)
    end
end

---The Eventos window's button: to a chair of the tavern.
function show()
    send({ a = 'quick' })
end

local function onGameEnd()
    closeAll()
    exitFlag = nil
    inside = false
    drawTavern()
end

-- back in the game (a connection that dropped, a module loaded again) with
-- his character still on the chair: the table is asked for
local function onGameStart()
    scheduleEvent(function()
        if g_game.isOnline() then
            send({ a = 'hub' })
        end
    end, 700)
end

function init()
    g_ui.importStyle('truco')
    ProtocolGame.registerExtendedJSONOpcode(OPCODE, onOpcode)
    connect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
    if g_game.isOnline() then
        onGameStart()
    end
end

function terminate()
    disconnect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
    ProtocolGame.unregisterExtendedJSONOpcode(OPCODE)
    closeAll()
    inside = false
    drawTavern()
end
