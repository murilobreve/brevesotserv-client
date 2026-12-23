-- Poker, Texas Hold'em, on the map itself (the owner, 2026-12-23: "no estilo
-- do truco, mas melhor ainda; um pouco mais lento; o dealer pra organizar
-- tudo; mostrar suas fichas pros outros"). The player's character sits on a
-- chair of the table and plays there:
--   - the board lies in the middle with the pot over it, each player's bet
--     before him, his pile of chips with its value under him, higher the more
--     he has, the backs of his cards at the table's edge;
--   - the dealer's words are in a balloon over him, who has to act has an
--     arrow and a bar of time, an all-in or a full house bursts over a head;
--   - his own two cards are under the map's middle with what they make so far,
--     and a box with what each key does now.
-- The arrows (game_walk hands them over: seated, there is nowhere to walk)
-- and Space:
--   up            pays, or passes for free; comes in, comes back
--   down          folds
--   left, right   how much to raise
--   Space         raises to that; turns his cards up after a win by folds
-- Who only passes by sees the table being played.
--
-- The server is scripts/poker/poker.lua (opcode OPCODE, JSON; the messages
-- are listed there).

local OPCODE = 157
local IMAGES = '/game_poker/images/'
local ROWS = 11 -- rows of the map shown while he sits
local rows = ROWS -- ... in this window
local NEAR = 5 -- tiles from the table's middle within which a passer-by gets its line
local GO, WAIT, HURRY, NOTE, GOLD = '#60f860', '#c0c0c0', '#f75f5f', '#f7a55f', '#ffd93b'
local HOLD_MS = 260 -- a key held down is one press
local DEALER = { 0, -2 }
-- where things lie, in tiles from the table's middle, for each seat (clockwise
-- from the dealer's left): the character, his cards, his bet, the button
local SPOTS = {
    { at = { 2, -2 }, cards = { 1.55, -0.98 }, bet = { 1.02, -0.74 }, button = { 1.08, -1.16 } },
    { at = { 3, -1 }, cards = { 2.14, -0.5 }, bet = { 1.98, -0.12 }, button = { 2.3, -0.98 } },
    { at = { 3, 1 }, cards = { 2.22, 0.62 }, bet = { 1.98, 0.3 }, button = { 2.3, 1.05 } },
    { at = { 2, 2 }, cards = { 1.72, 1.08 }, bet = { 1.3, 0.72 }, button = { 1.24, 1.12 } },
    { at = { 0, 2 }, cards = { 0, 1.08 }, bet = { 0, 0.72 }, button = { -0.48, 1.12 } },
    { at = { -2, 2 }, cards = { -1.72, 1.08 }, bet = { -1.3, 0.72 }, button = { -1.24, 1.12 } },
    { at = { -3, 1 }, cards = { -2.22, 0.62 }, bet = { -1.98, 0.3 }, button = { -2.3, 1.05 } },
    { at = { -3, -1 }, cards = { -2.14, -0.5 }, bet = { -1.98, -0.12 }, button = { -2.3, -0.98 } },
    { at = { -2, -2 }, cards = { -1.55, -0.98 }, bet = { -1.02, -0.74 }, button = { -1.08, -1.16 } },
}
local LAST = { fold = 'correu', check = 'mesa', call = 'pagou', bet = 'apostou', raise = 'aumentou', allin = 'ALL-IN' }
local BIG_CRIES = { allin = true, sequencia = true, flush = true, fullhouse = true, quadra = true, straightflush = true, royal = true, blefe = true }

local state, stateAt = nil, 0
local bar, hand, options -- the boxes over the map
local pieces = {} -- name -> the widget over the table
local pops = {} -- the shouts on the screen
local seatedView = false
local tickEvent
local leaveBox
local note, noteAt = nil, 0
local speech, speechAt = nil, 0
local lastKey = {}
local step, stepOf = 1, nil -- the chosen raise, and the turn it belongs to
local seenBoard = 0 -- cards of the board already turned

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

-- 1.240, 50k; from a hundred thousand on 120k, 1,5kk
local function chips(value)
    value = math.floor(tonumber(value) or 0)
    if value >= 1000000 then
        return (string.format('%.2f', math.floor(value / 10000) / 100):gsub('0+$', ''):gsub('%.$', ''):gsub('%.', ',')) .. 'kk'
    elseif value >= 100000 or (value >= 10000 and value % 1000 == 0) then
        return math.floor(value / 1000) .. 'k'
    end
    local text = tostring(value):reverse():gsub('(%d%d%d)', '%1.'):reverse()
    return (text:gsub('^%.', ''))
end

-- which of the six piles an amount is, against what one comes in with
local function pileOf(value)
    local part = value / math.max(1, state.buy or 1000)
    return part <= 0.05 and 1 or (part <= 0.25 and 2 or (part <= 0.8 and 3 or (part <= 1.6 and 4 or (part <= 3.2 and 5 or 6))))
end

local function betPile(value)
    local part = value / math.max(1, state.big or 20)
    return part <= 1 and 1 or (part <= 5 and 2 or (part <= 15 and 3 or 4))
end

local function secondsLeft()
    return math.max(0, (tonumber(state and state.left) or 0) - (g_clock.millis() - stateAt) / 1000)
end

local function mine()
    return state.me and state.seats and state.seats[state.me] or nil
end

local function myTurn()
    return state.phase == 'play' and state.can ~= nil
end

-- ------------------------------------------------------------ the camera

local function tileSize()
    return modules.game_interface.getMapTileSize()
end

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

-- the table in the upper half: his hand is under it
local function lookAtTable()
    local panel = mapPanel()
    if seatedView or not panel or not state or not state.at then
        return
    end
    seatedView = true
    local at = { x = state.at.x, y = state.at.y + 1, z = state.at.z }
    rows = ROWS
    modules.game_interface.focusMap(at, rows)
    if tileSize() < 36 then
        -- (a small window: closer, the words over the table keep their size)
        rows = 9
        modules.game_interface.focusMap(at, rows)
    end
    hideArcs(true)
end

local function goBack()
    if not seatedView then
        return
    end
    seatedView = false
    hideArcs(false)
    modules.game_interface.releaseMap()
end

-- ------------------------------------------------------------ on the table

local function drop(name)
    local entry = pieces[name]
    if entry then
        if entry.event then
            removeEvent(entry.event)
        end
        if alive(entry.widget) then
            entry.widget:destroy()
        end
        pieces[name] = nil
    end
end

local function dropAll()
    for name in pairs(pieces) do
        drop(name)
    end
    for widget in pairs(pops) do
        if alive(widget) then
            widget:destroy()
        end
        pops[widget] = nil
    end
end

local function hang(style)
    local tile = g_map.getTile(state.at)
    if not tile then
        return nil
    end
    local widget = g_ui.createWidget(style)
    tile:attachWidget(widget)
    if not widget:getParent() then
        widget:destroy()
        return nil
    end
    return widget
end

-- the middle of a widget at (x, y), in tiles from the table's middle
local function centre(widget, x, y)
    local size = tileSize()
    modules.game_interface.moveOnMap(widget, (size - widget:getWidth()) / 2 + x * size, (size - widget:getHeight()) / 2 + y * size)
end

local marked -- the names this drawing used: the others go
-- a widget over the table, by name; the map drops it when it reads the tile
-- again, and then it is made anew
local function put(name, style, x, y, setup)
    marked[name] = true
    local entry = pieces[name]
    if entry and (not alive(entry.widget) or not entry.widget:getParent()) then
        drop(name)
        entry = nil
    end
    local made = false
    if not entry then
        local widget = hang(style)
        if not widget then
            return nil
        end
        entry = { widget = widget }
        pieces[name] = entry
        made = true
    end
    setup(entry.widget, made, entry)
    if not entry.event then
        centre(entry.widget, x, y)
    end
    return entry
end

-- it slides from one place to another in `ms`, after `wait`
local function slide(entry, fromX, fromY, x, y, ms, wait)
    local widget, start = entry.widget, g_clock.millis() + (wait or 0)
    local function frame()
        if not alive(widget) then
            if entry.event then
                removeEvent(entry.event)
                entry.event = nil
            end
            return
        end
        local part = math.max(0, math.min(1, (g_clock.millis() - start) / ms))
        local left = (1 - part) * (1 - part)
        widget:setOpacity(part > 0 and 1 or 0)
        centre(widget, x + (fromX - x) * left, y + (fromY - y) * left)
        if part >= 1 and entry.event then
            removeEvent(entry.event)
            entry.event = nil
        end
    end
    entry.event = cycleEvent(frame, 16)
    frame()
end

local function sized(widget, part, ratio)
    local width = tileSize() * part
    widget:setSize({ width = math.floor(width), height = math.floor(width * ratio) })
end

-- pixel art of 32 pixels a tile, `part` of its size
local PILES = { { 28, 22 }, { 26, 32 }, { 56, 40 }, { 76, 46 }, { 82, 60 }, { 94, 76 } }
local function pile(widget, index, part)
    local scale = tileSize() / 64 * part
    widget:setImageSource(IMAGES .. 'chips/chips' .. index)
    widget:setSize({ width = math.floor(PILES[index][1] * scale), height = math.floor(PILES[index][2] * scale) })
end

local function lit(card)
    for _, best in ipairs(state.best or {}) do
        if best == card then
            return true
        end
    end
    return false
end

local function drawBoard()
    local board = state.board or {}
    if #board < seenBoard then
        seenBoard = 0
    end
    for index, card in ipairs(board) do
        local x, y = (index - 3) * 0.72, 0
        local entry = put('board' .. index, 'PokerPiece', x, y, function(widget, made, self)
            if self.card ~= card then
                self.card = card
                widget:setImageSource(IMAGES .. 'cards/' .. card)
            end
            sized(widget, 0.68, 1.4)
            local over = state.phase == 'over' and state.best ~= nil
            if not self.event then
                widget:setOpacity((over and not lit(card)) and 0.4 or 1)
            end
            widget:setImageColor((over and lit(card)) and '#fff2a8' or 'white')
            if made and index > seenBoard then
                slide(self, 0, -1.2, x, y, 260, (index <= 3 and index - 1 or 0) * 140)
            end
        end)
        if not entry then
            break
        end
    end
    seenBoard = #board
    -- the pot over it
    if (state.pot or 0) > 0 and state.phase ~= 'idle' then
        local text = chips(state.pot)
        put('potchips', 'PokerChips', -0.42, -0.74, function(widget)
            pile(widget, betPile(state.pot), 0.8)
        end)
        put('pot', 'PokerTag', 0.16, -0.72, function(widget)
            widget:setText(text)
            widget:setColor(GOLD)
        end)
    end
end

local function drawSeat(seat)
    local spot, entry = SPOTS[seat], state.seats and state.seats[seat]
    if not entry then
        return
    end
    local x, y = spot.at[1], spot.at[2]
    local over = state.phase == 'over'
    local won = over and entry.w and entry.w > 0
    -- his pile and what it is worth, for everybody to see
    -- (his own is beside his cards, drawStack; the others' keeps clear of
    -- the cards on the table and of his)
    local feet = y + 0.66
    if x ~= 0 and y ~= -2 then
        x = x + (x > 0 and 0.3 or -0.3)
    end
    if entry.new and seat ~= state.me then
        put('stack' .. seat, 'PokerNote', x, feet, function(widget)
            widget:setText(L('sem fichas'))
        end)
    elseif seat ~= state.me then
        local index = pileOf(entry.c)
        local shift = PILES[index][1] / 64 * 0.5 * 0.5
        if entry.c > 0 then
            put('pile' .. seat, 'PokerChips', x - 0.42, feet - PILES[index][2] / 64 * 0.3 + 0.12, function(widget)
                pile(widget, index, 0.72)
            end)
        end
        put('stack' .. seat, 'PokerTag', x + (entry.c > 0 and shift + 0.12 or 0), feet, function(widget)
            widget:setText(entry.c > 0 and chips(entry.c) or (entry.a and 'ALL-IN' or '0'))
            widget:setColor(won and GO or (entry.a and HURRY or (entry.f and '#909090' or '#ffffff')))
        end)
    end
    -- what he did, or what he had
    local word, color
    if entry.off then
        word, color = L('caiu'), '#909090'
    elseif entry.out then
        word, color = L('fora'), '#909090'
    elseif won then
        word, color = '+' .. chips(entry.w), GO
    elseif over and entry.h then
        word, color = entry.h, '#d0d0d0'
    elseif entry.l and entry.k then
        word, color = L(LAST[entry.l] or entry.l), entry.l == 'allin' and HURRY or (entry.l == 'fold' and '#909090' or '#d0d0d0')
    elseif not entry.k and not entry.new and state.phase == 'play' then
        word, color = L('na próxima'), '#909090'
    end
    if word and seat ~= state.me then
        local side = put('word' .. seat, 'PokerNote', x, feet + 0.33, function(widget)
            widget:setText(word)
            widget:setColor(color)
        end)
        if side and state.me and y == 2 and x ~= 0 then
            -- (a long one would go under the cards of who looks)
            local half = side.widget:getWidth() / tileSize() / 2
            centre(side.widget, (x > 0 and 1 or -1) * math.max(math.abs(x), 1.85 + half), feet + 0.33)
        end
    end
    -- his cards: turned up, or their backs while he is in the hand
    local cx, cy = spot.cards[1], spot.cards[2]
    if entry.up then
        for index = 1, 2 do
            local card = entry.up[index]
            put('up' .. seat .. index, 'PokerPiece', cx + (index - 1.5) * 0.46, cy, function(widget)
                widget:setImageSource(IMAGES .. 'cards/' .. card)
                sized(widget, 0.52, 1.4)
                widget:setOpacity((over and state.best and won and not lit(card)) and 0.55 or 1)
                widget:setImageColor((over and won and lit(card)) and '#fff2a8' or 'white')
            end)
        end
    elseif entry.k and not entry.f and not (over and state.folded == nil) then
        local deal = state.street == 0 and state.phase == 'play'
        for index = 1, 2 do
            local bx = cx + (index - 1.5) * 0.24
            put('back' .. seat .. index, 'PokerPiece', bx, cy, function(widget, made, self)
                widget:setImageSource(IMAGES .. 'cards/back')
                sized(widget, 0.34, 1.4)
                widget:setRotation(index == 1 and -6 or 7)
                if made and deal and self.hands ~= state.hands then
                    slide(self, DEALER[1], DEALER[2] + 0.9, bx, cy, 240, ((seat - (state.button or 0) - 1) % 9 + (index - 1) * 9) * 45)
                end
                self.hands = state.hands
            end)
        end
    end
    -- what he has put in this street
    if entry.b then
        local bx, by = spot.bet[1], spot.bet[2]
        put('betchips' .. seat, 'PokerChips', bx - 0.24, by, function(widget)
            pile(widget, betPile(entry.b), 0.62)
        end)
        put('bet' .. seat, 'PokerNote', bx + 0.2, by, function(widget)
            widget:setText(chips(entry.b))
            widget:setColor('#ffffff')
        end)
    end
    if state.button == seat and state.phase ~= 'idle' then
        put('button', 'PokerChips', spot.button[1], spot.button[2], function(widget)
            widget:setImageSource(IMAGES .. 'chips/button')
            local size = tileSize() / 64
            widget:setSize({ width = math.floor(36 * size * 0.8), height = math.floor(34 * size * 0.8) })
        end)
    end
    -- whose turn it is
    if state.turn == seat and state.phase == 'play' then
        put('arrow', 'PokerArrow', x - 0.2, y - 1.2, function(widget, _, self)
            self.x, self.y = x - 0.2, y - 1.2
        end)
        if seat ~= state.me then
            put('time', 'PokerTime', x, feet + 0.62, function(widget)
                widget:setWidth(math.floor(tileSize() * 0.9))
            end)
        end
    end
end

local function drawSpeech()
    if not speech or g_clock.millis() - speechAt > 6500 then
        return
    end
    local entry = put('speech', 'PokerSpeech', DEALER[1], DEALER[2] - 1.62, function(widget, made, self)
        if self.text ~= speech or made then
            self.text = speech
            widget:setTextWrap(false)
            widget:setText(speech)
            local size = widget:getTextSize()
            local width = math.min(300, size.width + 18)
            widget:setTextWrap(true)
            widget:setWidth(width)
            widget:setHeight(math.ceil(size.width / math.max(1, width - 18) - 0.02) * 14 + 9)
        end
    end)
    if entry and state.me then
        -- (under the table's line, at the top of what he sees)
        local top = 1 - rows / 2 + (32 + entry.widget:getHeight() / 2) / tileSize()
        centre(entry.widget, DEALER[1], math.max(DEALER[2] - 1.62, top))
    end
end

-- a shout that pops up over a seat, stands and goes
local function pop(word, seat)
    local spot = SPOTS[seat]
    if not spot or not state or not state.at then
        return
    end
    local widget = hang('PokerCry')
    if not widget then
        return
    end
    local big = BIG_CRIES[word]
    local width, stay = big and 2.7 or 1.8, big and 1900 or 950
    widget:setImageSource(IMAGES .. 'cries/' .. word)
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
            scale = 0.3 + 0.95 * at / 130
        elseif at < 230 then
            scale = 1.25 - 0.25 * (at - 130) / 100
        elseif big and at < 800 then
            scale = 1 + 0.03 * math.sin(at / 25) -- it shakes
        end
        local full = tileSize() * width * scale
        widget:setSize({ width = math.floor(full), height = math.floor(full * 0.28) })
        centre(widget, spot.at[1], spot.at[2] - 0.45)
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

-- ------------------------------------------------------------ the table's line

local function near()
    if state.me then
        return true
    end
    local player = g_game.getLocalPlayer()
    local pos = player and player:getPosition()
    return pos and pos.z == state.at.z and math.max(math.abs(pos.x - state.at.x), math.abs(pos.y - state.at.y)) <= NEAR
end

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
    leaveBox = displayGeneralBox(L('Poker'), L('Você está na mão: levantar agora é correr, e o que já apostou fica no pote. Levantar mesmo assim?'), {
        { text = L('Levantar'), callback = function()
            close()
            send({ a = 'stand' })
        end },
        { text = L('Ficar'), callback = close },
        anchor = AnchorHorizontalCenter,
    }, nil, close)
end

local function drawBar()
    local panel = mapPanel()
    if not panel then
        return
    end
    if not near() then
        if alive(bar) then
            bar:destroy()
        end
        bar = nil
        return
    end
    if not alive(bar) then
        bar = g_ui.createWidget('PokerBar', panel)
        bar.leave:setText(L('Levantar'))
        bar.leave.onClick = function()
            local me = state and mine()
            if me and me.k and not me.f and state.phase == 'play' then
                askLeave()
            else
                send({ a = 'stand' })
            end
        end
    end
    bar.blinds:setText((state.stake or 0) > 0 and L('Valendo gold, blinds %s/%s', chips(state.small), chips(state.big)) or L('Blinds %s/%s', chips(state.small), chips(state.big)))
    bar.pot:setText((state.phase ~= 'idle' and (state.pot or 0) > 0) and L('Pote %s', chips(state.pot)) or L("Poker"))
    bar.leave:setVisible(state.me ~= nil)
    bar.record:setText(state.me and '' or (state.record or L('Sente em uma cadeira para jogar')))
    local left = bar.blinds:getTextSize().width
    local right = bar.record:getTextSize().width + bar.leave:getWidth()
    local width = 2 * (math.max(left, right) + 26) + bar.pot:getTextSize().width
    if width > panel:getWidth() - 430 then
        -- (no room between what stands in the map's corners: the pot says enough)
        bar.record:setText('')
        width = 2 * (math.max(left, bar.leave:getWidth()) + 26) + bar.pot:getTextSize().width
    end
    bar:setWidth(math.min(panel:getWidth() - 8, math.max(380, width)))
end

-- ------------------------------------------------------------ the hand

-- the raises to choose from: { to, name }
local function raises()
    local can = state.can and state.can.raise
    if not can then
        return {}
    end
    local least, most = can[1], can[2]
    local unit = math.max(1, state.small or 1)
    local facing = (state.mine or 0) + (state.can.call or 0)
    local pot = (state.pot or 0) + (state.can.call or 0)
    local list = {}
    local function add(to, name)
        to = math.floor(to / unit + 0.5) * unit
        to = math.max(least, math.min(most, to))
        if to >= most then
            to, name = most, L('ALL-IN')
        end
        for _, other in ipairs(list) do
            if other.to == to then
                return
            end
        end
        list[#list + 1] = { to = to, name = name }
    end
    add(least, L('o mínimo'))
    add(facing + pot * 0.5, L('meio pote'))
    add(facing + pot * 0.75, L('3/4 do pote'))
    add(facing + pot, L('o pote'))
    add(facing + pot * 2, L('2x o pote'))
    add(most, L('ALL-IN'))
    table.sort(list, function(a, b)
        return a.to < b.to
    end)
    return list
end

local function act(kind, to)
    send({ a = 'act', k = kind, to = to })
end

-- his cards are as large as the window allows: 83 x 117, less in a low one,
-- where they would lie over the table
local function handScale()
    return math.max(0.55, math.min(1, mapPanel():getHeight() / 540))
end

-- his own chips, left of his cards
local function drawStack()
    local entry = mine()
    local box = hand.stack
    local value = entry and entry.c or 0
    local shown = entry ~= nil and state.bought ~= nil
    box:setVisible(shown)
    if not shown then
        return
    end
    local index = pileOf(value)
    box.pile:setVisible(value > 0)
    box.pile:setImageSource(IMAGES .. 'chips/chips' .. index)
    box.pile:setSize({ width = PILES[index][1], height = PILES[index][2] })
    box.value:setText(value > 0 and chips(value) or (entry.a and 'ALL-IN' or '0'))
    box.value:setColor((entry.w and state.phase == 'over') and GO or (entry.a and HURRY or '#ffffff'))
end

-- what each key does now: { up, down, space, side } of { word, action }, the
-- box's text and its colour
local function choices()
    local keys, me = {}, mine() or {}
    local gold = (state.stake or 0) > 0
    if not state.bought then
        keys.down = { L('levantar'), function() send({ a = 'stand' }) end }
        if gold then
            keys.up = { L('entrar com %s gold', chips(state.buy)), function() send({ a = 'buy' }) end }
            return keys, L('Mesa valendo: cada ficha é 1 gold seu'), GOLD
        end
        return keys, L('Você entra na próxima mão'), WAIT
    end
    if state.out then
        keys.up = { L('voltar ao jogo'), function() send({ a = 'buy' }) end }
        keys.down = { L('levantar'), function() send({ a = 'stand' }) end }
        return keys, L('Você está fora das próximas mãos'), NOTE
    end
    if state.phase == 'over' then
        if state.mayShow then
            keys.space = { L('mostrar as cartas'), function() send({ a = 'show' }) end }
        end
        if me.w and me.w > 0 then
            return keys, L('Você levou %s!', chips(me.w)), GO
        end
        return keys, (state.hint and not state.folded_) and L('Não foi desta vez: ') .. state.hint or L('A próxima mão já vem...'), WAIT
    end
    if state.phase == 'idle' then
        return keys, L('Esperando mais gente na mesa...'), WAIT
    end
    if not state.hand then
        return keys, L('Você entra na próxima mão'), WAIT
    end
    if state.folded_ then
        return keys, L('Você correu desta mão'), WAIT
    end
    local hint = state.hint or ''
    if myTurn() then
        local can = state.can
        if can.check then
            keys.up = { L('mesa (passa)'), function() act('check') end }
        else
            keys.up = { can.call >= (me.c or 0) and L('paga %s (ALL-IN)', chips(can.call)) or L('paga %s', chips(can.call)), function() act('call') end }
            keys.down = { L('corre'), function() act('fold') end }
        end
        local list = raises()
        if #list > 0 then
            step = math.max(1, math.min(step, #list))
            local chosen = list[step]
            local word = chosen.to >= can.raise[2] and L('ALL-IN: %s', chips(chosen.to))
                or L(can.bet and 'aposta %s' or 'aumenta para %s', chips(chosen.to))
            if #list > 1 then
                keys.side = { chosen.name, function()
                    step = step % #list + 1
                    render()
                end }
            end
            keys.space = { word, function() act('raise', chosen.to) end }
        end
        return keys, L('Sua vez: ') .. hint, GO
    end
    if me.a then
        return keys, L('ALL-IN com ') .. hint, HURRY
    end
    local turn = state.turn and state.seats[state.turn]
    return keys, (turn and L('Vez de %s', turn.n) or L('O dealer vira as cartas')) .. L('   ·   ') .. hint, WAIT
end

local ORDER = { { 'side', 34 }, { 'up', 23 }, { 'down', 23 }, { 'space' } }

local function drawPrompt()
    local keys, text, color = choices()
    if note and g_clock.millis() - noteAt < 5000 and not myTurn() then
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
    if box.sign ~= sign then
        box.sign = sign
        box:destroyChildren()
        local width, rows, widest = 0, 1, 0
        for _, order in ipairs(ORDER) do
            local key = keys[order[1]]
            if key then
                local cap = g_ui.createWidget('PokerKey', box)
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
                    local now = state and state.me and choices()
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
    prompt:setWidth(math.max(220, box:getWidth() + 24, prompt.text:getTextSize().width + 24))
    -- (a key outside the hand's own width would not be drawn)
    hand:setWidth(math.max(340, prompt:getWidth()))
end

local function drawHand()
    local panel = mapPanel()
    if not panel then
        return
    end
    if not alive(hand) then
        hand = g_ui.createWidget('PokerHand', panel)
        hand.cards = {}
        for index = 1, 2 do
            local card = g_ui.createWidget('PokerHandCard', hand)
            card:addAnchor(AnchorTop, 'parent', AnchorTop)
            card:addAnchor(AnchorHorizontalCenter, 'parent', AnchorHorizontalCenter)
            hand.cards[index] = card
        end
        hand.stack = g_ui.createWidget('PokerStack', hand)
        hand.prompt = g_ui.createWidget('PokerPrompt', hand)
    end
    local over = state.phase == 'over'
    local scale = handScale()
    hand:setHeight(math.floor(117 * scale) + 70)
    hand.stack:setMarginLeft(-math.floor(85 * scale + 57))
    hand.stack:setMarginTop(math.floor(117 * scale) - 103)
    for index = 1, 2 do
        local card, widget = state.hand and state.hand[index], hand.cards[index]
        widget:setSize({ width = math.floor(83 * scale), height = math.floor(117 * scale) })
        widget:setMarginLeft(math.floor((index - 1.5) * 88 * scale))
        widget:setVisible(card ~= nil)
        if card then
            widget:setImageSource(IMAGES .. 'cards/big/' .. card)
            widget:setMarginTop(myTurn() and 2 or 12)
            widget:setOpacity(state.folded_ and 0.45 or ((over and state.best and not lit(card)) and 0.7 or 1))
            widget:setImageColor((over and lit(card) and (mine() or {}).w) and '#fff2a8' or 'white')
        end
    end
    drawStack()
    drawPrompt()
    hand:raise()
    -- over the bar at the map's bottom
    local below = modules.game_brevespanel
    hand:setMarginBottom(6 + (below and below.barRoom and below.barRoom() or 0))

    -- what the table is worth (who sits alone chooses), and the regulars
    if state.stakes or state.bots then
        local sign = (state.stakes and 's' or '') .. tostring(state.stake) .. tostring(state.bots)
        if alive(options) and options.sign ~= sign then
            options:destroy()
            options = nil
        end
        if not alive(options) then
            options = g_ui.createWidget('PokerOptions', panel)
            options.sign = sign
            options:addAnchor(AnchorBottom, 'parent', AnchorBottom)
            options:addAnchor(AnchorHorizontalCenter, 'parent', AnchorHorizontalCenter)
            local function button(text, on, action)
                local widget = g_ui.createWidget('PokerOption', options)
                widget:setText(text)
                widget:setOn(on)
                widget.onClick = action
            end
            local function title(text)
                g_ui.createWidget('PokerOptionsTitle', options):setText(text)
            end
            if state.stakes then
                title(L('Entrada'))
                for _, stake in ipairs(state.stakes) do
                    button(stake == 0 and L('de graça') or chips(stake) .. ' gold', stake == state.stake, function()
                        send({ a = 'stake', v = stake })
                    end)
                end
            end
            if state.bots then
                title(L('Pessoal da casa'))
                button(state.bots == 1 and L('jogando') or L('fora'), state.bots == 1, function()
                    send({ a = 'bots' })
                end)
            end
        end
        -- (right of the keys, or over them in a narrow window)
        local wanted, free = hand.prompt:getWidth() / 2 + 54, panel:getWidth() / 2 - 50
        options:setMarginLeft(math.floor(math.min(wanted, free)))
        options:setMarginBottom(hand:getMarginBottom() + (wanted > free and hand:getHeight() + 4 or 0))
    elseif alive(options) then
        options:destroy()
        options = nil
    end
end

local function clearHand()
    if alive(hand) then
        hand:destroy()
    end
    hand = nil
    if alive(options) then
        options:destroy()
    end
    options = nil
end

-- ------------------------------------------------------------ everything

function render()
    if not state or not state.at then
        return
    end
    marked = {}
    drawBoard()
    for seat = 1, #SPOTS do
        drawSeat(seat)
    end
    drawSpeech()
    for name in pairs(pieces) do
        if not marked[name] then
            drop(name)
        end
    end
    drawBar()
    if state.me then
        drawHand()
    else
        clearHand()
    end
end

-- the bars of time, the arrow, and what the map dropped meanwhile
local ticks = 0
local function tick()
    if not state then
        return
    end
    ticks = ticks + 1
    if ticks % 10 == 0 then
        render()
    end
    local left, total = secondsLeft(), tonumber(state.total) or 30
    local part = math.min(1, left / total)
    local color = part > 0.5 and GO or (part > 0.25 and NOTE or HURRY)
    if alive(hand) then
        hand.prompt.time:setWidth(myTurn() and math.floor((hand.prompt:getWidth() - 4) * part) or 0)
        hand.prompt.time:setBackgroundColor(color)
    end
    local time = pieces.time
    if time and alive(time.widget) then
        time.widget.fill:setWidth(math.floor((time.widget:getWidth() - 2) * part))
        time.widget.fill:setBackgroundColor(color)
    end
    local arrow = pieces.arrow
    if arrow and alive(arrow.widget) then
        centre(arrow.widget, arrow.x, arrow.y + 0.08 * math.sin(g_clock.millis() / 150))
    end
end

-- Space is the action key while he sits (game_minigame holds it)
local function onSpace()
    local keys = state and state.me and choices()
    if keys and keys.space then
        keys.space[2]()
    end
end

local function holdSpace(on)
    local minigame = modules.game_minigame
    if minigame and minigame.holdSpace then
        minigame.holdSpace('poker', on and onSpace or nil)
    end
end

local function closeAll()
    dropAll()
    clearHand()
    if alive(bar) then
        bar:destroy()
    end
    bar = nil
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
    speech, seenBoard = nil, 0
    state = nil
end

---An arrow of his (game_walk, before the step): true when the table takes it.
function onWalkKey(dir)
    if not state or not state.me then
        return false
    end
    -- a key held down repeats: only its first call counts
    local now = g_clock.millis()
    local held = now - (lastKey[dir] or 0) < HOLD_MS
    lastKey[dir] = now
    if held then
        return true
    end
    if dir == West or dir == East then
        local count = myTurn() and #raises() or 0
        if count > 1 then
            step = math.max(1, math.min(count, step + (dir == East and 1 or -1)))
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

local function onOpcode(protocol, opcode, data)
    if type(data) ~= 'table' then
        return
    end
    if data.table == 1 then
        if state and state.t ~= data.t then
            closeAll()
        end
        local first = state == nil
        if data.me and not (state and state.me) then
            -- (the key he walked onto the chair with, still held, chooses nothing)
            local now = g_clock.millis()
            for _, dir in ipairs({ North, East, South, West }) do
                lastKey[dir] = now
            end
        end
        state, stateAt = data, g_clock.millis()
        if first then
            seenBoard = #(data.board or {}) -- who comes by does not see them dealt
        end
        -- each turn of his starts at the least raise
        local turn = data.can and string.format('%s:%s:%s', data.hands or 0, data.street or 0, data.mine or 0)
        if turn ~= stepOf then
            step, stepOf = 1, turn
        end
        if data.me then
            lookAtTable()
            holdSpace(true)
        else
            holdSpace(false)
            goBack()
        end
        if not tickEvent then
            tickEvent = cycleEvent(tick, 100)
        end
        render()
    elseif data.table == 0 then
        if not state or not data.t or state.t == data.t then
            closeAll()
        end
    elseif data.cry then
        if state and state.t == data.t then
            pop(data.cry, data.s)
        end
    elseif data.d then
        if state and state.t == data.t then
            speech, speechAt = data.d, g_clock.millis()
            render()
        end
    elseif data.note then
        note, noteAt = data.note, g_clock.millis()
        if state and state.me and alive(hand) then
            drawPrompt()
        end
    end
end

---The Eventos window's button: to a chair of the tavern's poker rooms.
function show()
    send({ a = 'quick' })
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
    g_ui.importStyle('poker')
    ProtocolGame.registerExtendedJSONOpcode(OPCODE, onOpcode)
    connect(g_game, { onGameStart = onGameStart, onGameEnd = closeAll })
    if g_game.isOnline() then
        onGameStart()
    end
end

function terminate()
    disconnect(g_game, { onGameStart = onGameStart, onGameEnd = closeAll })
    ProtocolGame.unregisterExtendedJSONOpcode(OPCODE)
    closeAll()
end
