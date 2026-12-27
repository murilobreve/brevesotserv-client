-- Poker, Texas Hold'em, on the map itself (the owner, 2026-12-23: "no estilo
-- do truco, mas melhor ainda; um pouco mais lento; o dealer pra organizar
-- tudo; mostrar suas fichas pros outros"). The player's character sits on a
-- chair of the table and plays there:
--   - on the table lie only the board, the pot, the backs of the cards of who
--     is in the hand and the dealer's button, each on the felt: nothing is
--     ever drawn over a person;
--   - each player has a plate beside him, away from the table: his chips,
--     what he did, his time to act, and his cards when they are turned up;
--   - the dealer's words are in a balloon over him, who has to act has an
--     arrow, an all-in or a full house bursts over a head;
--   - along the map's bottom: his own chips, his two cards, and a box that
--     says what is asked of him, with a button for each thing he may do.
-- The arrows (game_walk hands them over: seated, there is nowhere to walk)
-- and Space, the buttons in the keyboard's order:
--   down          folds
--   up            pays, or passes for free; comes in, comes back
--   Space         raises; left and right choose how much. Turns his cards up
--                 after a win by folds
-- Who only passes by sees the table being played.
--
-- The server is scripts/poker/poker.lua (opcode OPCODE, JSON; the messages
-- are listed there).

local OPCODE = 157
local IMAGES = '/game_poker/images/'
local ROWS = 9 -- rows of the map shown while he sits (odd)
local NEAR = 5 -- tiles from the table's middle within which a passer-by gets its line
local GO, WAIT, HURRY, NOTE, GOLD, DIM = '#60f860', '#c0c0c0', '#f75f5f', '#f7a55f', '#ffd93b', '#909090'
local HOLD_MS = 260 -- a key held down is one press
local ASK_MS = 1000 -- coming in costs gold: no key answers sooner than this
local DEALER = { 0, -2 }
-- Where things lie, in tiles from the table's middle, for each seat (clockwise
-- from the dealer's left): the chair, the backs of his cards and the button on
-- the felt, and his plate. A figure is drawn up and left of its tile (from a
-- tile before to a fifth after, BODY its middle), so the plates right of the
-- table start nearer than the ones left of it. `side`: 1 the plate's left edge
-- is at x, -1 its right edge, 0 its middle; `flat`: its words beside the chips.
local BODY = { -0.4, -0.45 }
local SPOTS = {
    { at = { 2, -2 }, cards = { 1.36, -0.52 }, button = { 0.98, -0.52 }, plate = { 1.74, -1.45 }, side = -1 },
    { at = { 3, -1 }, cards = { 1.84, -0.42 }, button = { 1.84, -0.1 }, plate = { 3.32, -1.45 }, side = 1 },
    { at = { 3, 1 }, cards = { 1.84, 0.36 }, button = { 1.84, 0.68 }, plate = { 3.32, 0.5 }, side = 1 },
    { at = { 2, 2 }, cards = { 1.2, 0.66 }, button = { 1.52, 0.68 }, plate = { 2.32, 1.6 }, side = 1 },
    { at = { 0, 2 }, cards = { -0.1, 0.66 }, button = { 0.26, 0.68 }, plate = { -0.35, 2.28 }, side = 0, flat = true },
    { at = { -2, 2 }, cards = { -1.3, 0.66 }, button = { -0.94, 0.68 }, plate = { -3.1, 1.6 }, side = -1 },
    { at = { -3, 1 }, cards = { -1.72, 0.36 }, button = { -1.72, 0.68 }, plate = { -4.1, 0.5 }, side = -1 },
    { at = { -3, -1 }, cards = { -1.72, -0.42 }, button = { -1.72, -0.1 }, plate = { -4.2, -1.45 }, side = -1 },
    { at = { -2, -2 }, cards = { -1.28, -0.52 }, button = { -0.9, -0.52 }, plate = { -2.47, -1.45 }, side = 1 },
}
local BOARD = { x = 0.06, y = 0.07, step = 0.6, wide = 0.57 }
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
local askedAt = 0 -- when he was asked with how much he comes in
local step, stepOf = 1, nil -- the chosen raise, and the turn it belongs to
local seenBoard = 0 -- cards of the board already turned
local paid = {} -- seat -> what he had put in this street when last drawn
local throw, measure
local lower = 0 -- rows the camera looks under the table's middle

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

local function potPile(value)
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

local function lookAtTable()
    local panel = mapPanel()
    if seatedView or not panel or not state or not state.at then
        return
    end
    seatedView = true
    modules.game_interface.focusMap(state.at, ROWS)
    -- (a small window: the table higher, or the hand would lie over who sits
    -- on its near side)
    lower = 0
    if (ROWS / 2 - 2.3) * tileSize() < measure().high + 10 then
        lower = 1
        modules.game_interface.focusMap({ x = state.at.x, y = state.at.y + 1, z = state.at.z }, ROWS)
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

-- chips on their way from who bets to the pot
function throw(seat, amount)
    local widget = hang('PokerChips')
    if not widget then
        return
    end
    local spot, start = SPOTS[seat], g_clock.millis()
    pile(widget, potPile(amount), 0.6)
    pops[widget] = true
    local event
    local function frame()
        local part = (g_clock.millis() - start) / 420
        if part >= 1 or not alive(widget) then
            removeEvent(event)
            pops[widget] = nil
            if alive(widget) then
                widget:destroy()
            end
            return
        end
        local left = (1 - part) * (1 - part)
        centre(widget, BOARD.x + (spot.cards[1] - BOARD.x) * left, -0.57 + (spot.cards[2] + 0.57) * left)
    end
    event = cycleEvent(frame, 16)
    frame()
end

local function drawBoard()
    local board = state.board or {}
    if #board < seenBoard then
        seenBoard = 0
    end
    for index, card in ipairs(board) do
        local x, y = BOARD.x + (index - 3) * BOARD.step, BOARD.y
        local entry = put('board' .. index, 'PokerPiece', x, y, function(widget, made, self)
            if self.card ~= card then
                self.card = card
                widget:setImageSource(IMAGES .. 'cards/' .. card)
            end
            sized(widget, BOARD.wide, 1.4)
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
    -- the pot over it: a pile and its worth side by side, on the felt
    if (state.pot or 0) > 0 and state.phase ~= 'idle' then
        put('pot', 'PokerPot', BOARD.x, -0.57, function(widget)
            pile(widget.pile, potPile(state.pot), 0.6)
            widget.value:setText(chips(state.pot))
            widget:setSize({ width = widget.pile:getWidth() + 5 + widget.value:getTextSize().width, height = math.max(14, widget.pile:getHeight()) })
        end)
    end
end

-- what he did, or what he had, and its colour
local function wordOf(entry)
    local over = state.phase == 'over'
    local had = entry.h and entry.h:match('^[^,]+') -- ("Dois pares"; the dealer says of what)
    if entry.off then
        return L('caiu'), DIM
    elseif entry.out then
        return L('fora'), DIM
    elseif entry.new then
        return L('sem fichas'), DIM
    elseif over and entry.w and entry.w > 0 then
        return had or '+' .. chips(entry.w), GO
    elseif over and had then
        return had, '#d0d0d0'
    elseif not entry.k then
        return state.phase == 'play' and L('na próxima') or nil, DIM
    elseif entry.f then
        return L(LAST.fold), DIM
    elseif entry.a then
        return entry.b and 'ALL-IN ' .. chips(entry.b) or 'ALL-IN', HURRY
    elseif entry.l == 'check' then
        return L(LAST.check), '#d0d0d0'
    elseif entry.b then
        return L(LAST[entry.l] or 'blind') .. ' ' .. chips(entry.b), GOLD
    end
    return nil
end

-- his plate: his chips and what they are worth (his cards instead, turned up
-- at the end), what he did under it, and his time while he thinks
local function drawPlate(seat, spot, entry)
    local over = state.phase == 'over'
    local won = over and entry.w and entry.w > 0
    local acts = state.turn == seat and state.phase == 'play'
    local word, color = wordOf(entry)
    if not word and entry.c <= 0 and not entry.up then
        return
    end
    put('plate' .. seat, 'PokerPlate', spot.plate[1], spot.plate[2], function(widget, _, self)
        local size = tileSize()
        local wide, high = 0, 0 -- the first row
        for index = 1, 2 do
            local card, face = entry.up and entry.up[index], widget['card' .. index]
            face:setVisible(card ~= nil)
            if card then
                face:setImageSource(IMAGES .. 'cards/' .. card)
                sized(face, 0.5, 1.4)
                face:setMarginLeft(4 + (index - 1) * (face:getWidth() + 2))
                face:setImageColor((won and lit(card)) and '#fff2a8' or 'white')
                wide, high = index * (face:getWidth() + 2) - 2, face:getHeight()
            end
        end
        local rich = not entry.up and entry.c > 0
        widget.pile:setVisible(rich)
        widget.value:setVisible(rich)
        if rich then
            pile(widget.pile, pileOf(entry.c), 0.62)
            widget.value:setText(chips(entry.c))
            widget.value:setColor(entry.f and DIM or '#ffffff')
            wide = widget.pile:getWidth() + 5 + widget.value:getTextSize().width
            high = math.max(14, widget.pile:getHeight())
            widget.pile:setMarginTop(3 + math.floor((high - widget.pile:getHeight()) / 2))
            widget.value:setMarginLeft(4 + widget.pile:getWidth() + 5)
            widget.value:setMarginTop(3 + math.floor((high - 14) / 2))
        end
        if entry.up and won and entry.h then
            -- (what he takes, beside the cards he shows)
            widget.value:setVisible(true)
            widget.value:setText('+' .. chips(entry.w))
            widget.value:setColor(GO)
            widget.value:setMarginLeft(4 + wide + 6)
            widget.value:setMarginTop(3 + math.floor((high - 14) / 2))
            wide = wide + 6 + widget.value:getTextSize().width
        end
        widget.word:setText(word or '')
        widget.word:setColor(color or '#ffffff')
        local said = word and widget.word:getTextSize().width or 0
        local width, height
        if spot.flat then
            widget.word:setMarginLeft(4 + wide + (wide > 0 and said > 0 and 6 or 0))
            widget.word:setMarginTop(3 + math.max(0, math.floor((high - 13) / 2)))
            width, height = wide + (wide > 0 and said > 0 and 6 or 0) + said + 8, math.max(high, 13) + 6
        else
            widget.word:setMarginLeft(4)
            widget.word:setMarginTop(3 + high + (high > 0 and 1 or 0))
            width, height = math.max(wide, said) + 8, high + (word and 14 or 0) + 6
        end
        widget.time:setVisible(acts)
        if acts then
            width = math.max(width, math.floor(size * 0.95))
            height = height + 5
            widget.time:setWidth(width - 6)
        end
        widget:setSize({ width = width, height = height })
        widget:setBorderColor(acts and GO or (won and GOLD or '#00000000'))
        self.x = spot.plate[1] + spot.side * width / size / 2
        self.y = spot.plate[2]
        self.time = acts and widget.time or nil
    end)
    local plate = pieces['plate' .. seat]
    if plate then
        centre(plate.widget, plate.x, plate.y)
    end
end

local function drawSeat(seat)
    local spot, entry = SPOTS[seat], state.seats and state.seats[seat]
    if not entry then
        return
    end
    local own = seat == state.me -- (his own chips and cards are at the bottom)
    if not own then
        drawPlate(seat, spot, entry)
    end
    -- the backs of his cards on the felt, while he is in the hand
    if not own and entry.k and not entry.up and not entry.f and not (state.phase == 'over' and state.folded == nil) then
        local deal = state.street == 0 and state.phase == 'play'
        for index = 1, 2 do
            local bx, by = spot.cards[1] + (index - 1.5) * 0.14, spot.cards[2]
            put('back' .. seat .. index, 'PokerPiece', bx, by, function(widget, made, self)
                widget:setImageSource(IMAGES .. 'cards/back')
                sized(widget, 0.21, 1.4)
                if made and deal and self.hands ~= state.hands then
                    slide(self, BODY[1], -1, bx, by, 240, ((seat - (state.button or 0) - 1) % 9 + (index - 1) * 9) * 45)
                end
                self.hands = state.hands
            end)
        end
    end
    -- what he puts in slides to the pot
    local put_, before = entry.b or 0, paid[seat] or 0
    paid[seat] = put_
    if put_ > before and state.phase == 'play' then
        throw(seat, put_ - before)
    end
    if state.button == seat and state.phase ~= 'idle' then
        put('button', 'PokerChips', spot.button[1], spot.button[2], function(widget)
            widget:setImageSource(IMAGES .. 'chips/button')
            local width = tileSize() * 0.3
            widget:setSize({ width = math.floor(width), height = math.floor(width * 34 / 36) })
        end)
    end
    -- whose turn it is
    if state.turn == seat and state.phase == 'play' and not (own and tileSize() < 48) then
        put('arrow', 'PokerArrow', spot.at[1] + BODY[1], spot.at[2] - 1.42, function(_, _, self)
            self.x, self.y = spot.at[1] + BODY[1], spot.at[2] - 1.42
        end)
    end
end

local function drawSpeech()
    if not speech or g_clock.millis() - speechAt > 6500 then
        return
    end
    local entry = put('speech', 'PokerSpeech', BODY[1], DEALER[2] - 1.9, function(widget, made, self)
        if self.text ~= speech or made then
            self.text = speech
            widget:setTextWrap(false)
            widget:setText(speech)
            local size = widget:getTextSize()
            -- (one line whenever it fits between the map's corners: two would
            -- come down over who sits beside him)
            local panel = mapPanel()
            local room = state.me and panel and panel:getWidth() - 50 or 300
            local width = math.min(math.max(200, math.min(room, 440)), size.width + 18)
            widget:setTextWrap(true)
            widget:setWidth(width)
            widget:setHeight(math.ceil(size.width / math.max(1, width - 18) - 0.02) * 14 + 9)
        end
    end)
    if entry and state.me then
        -- (at the very top of what he sees, over the names)
        local top = lower - ROWS / 2 + (4 + entry.widget:getHeight() / 2) / tileSize()
        centre(entry.widget, BODY[1], math.min(DEALER[2] - 1.5, top))
    end
end

-- (worth nothing, a table is free, or the house's people play for who watches)
local function house()
    for _, entry in pairs(state.seats or {}) do
        if entry and entry.bot then
            return true
        end
    end
    return false
end

-- what it costs to play here, over the dealer's head (the owner, 2026-12-24);
-- at a free table, the least it may cost: who sits first chooses
local function blindsText()
    if (state.stake or 0) > 0 then
        return L('Blinds %s/%s', chips(state.small), chips(state.big))
    elseif state.from and not house() then
        return L('Blinds a partir de %s/%s', chips(state.from[1]), chips(state.from[2]))
    end
    return nil
end

-- who comes by on the near side has the dealer at the map's edge, his head
-- under the table's line: the line says the blinds then
local function dealerSeen()
    if state.me then
        return true
    end
    local player, panel = g_game.getLocalPlayer(), mapPanel()
    local pos = player and player:getPosition()
    return pos ~= nil and panel ~= nil and pos.y - (state.at.y + DEALER[2]) <= panel:getVisibleDimension().height / 2 - 2
end

local function drawBlinds()
    local text = dealerSeen() and blindsText()
    if text then
        -- (a line above his name, which is drawn 0.84 of a tile over his own)
        put('blinds', 'PokerBlinds', BODY[1], DEALER[2] - 0.84 - 16 / tileSize(), function(widget)
            widget:setText(text)
        end)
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
    local width, stay = big and 1.9 or 1.35, big and 1700 or 950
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
            scale = 0.5 + 0.6 * at / 130
        elseif at < 230 then
            scale = 1.1 - 0.1 * (at - 130) / 100
        end
        local full = tileSize() * width * scale
        widget:setSize({ width = math.floor(full), height = math.floor(full * 0.28) })
        -- (over his head, not on it)
        centre(widget, spot.at[1] + BODY[1], math.max(lower - ROWS / 2 + 1, spot.at[2] - 1.55))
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
    leaveBox = displayGeneralBox(L('Poker'), L('Sair no meio da mão é correr: o que já apostou fica no pote.'), {
        { text = L('Sair da mesa'), callback = function()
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
    -- (seated, the pot is on the table and what it costs over the dealer)
    if state.me or not near() then
        if alive(bar) then
            bar:destroy()
        end
        bar = nil
        return
    end
    if not alive(bar) then
        bar = g_ui.createWidget('PokerBar', panel)
    end
    bar.about:setText(not dealerSeen() and blindsText() or house() and L('O pessoal da casa joga') or (state.stake or 0) == 0 and L('Mesa livre') or '')
    bar.pot:setText((state.phase ~= 'idle' and (state.pot or 0) > 0) and L('Pote %s', chips(state.pot)) or L("Poker"))
    bar.record:setText(state.record or L('Sente para jogar, vale gold'))
    local left, right = bar.about:getTextSize().width, bar.record:getTextSize().width
    local width = 2 * (math.max(left, right) + 26) + bar.pot:getTextSize().width
    if width > panel:getWidth() - 430 then
        -- (no room between what stands in the map's corners: the pot says enough)
        bar.record:setText('')
        width = 2 * (left + 26) + bar.pot:getTextSize().width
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

-- The hand's sizes in this window: his cards as large as it allows (96 x 135
-- is the picture; in a low window they would lie over the table), his chips
-- left of them where there is room, and the box with what he may do.
function measure()
    local panel = mapPanel()
    local room, tall = panel:getWidth() - 12, panel:getHeight()
    local card = math.floor(math.max(44, math.min(96, tall * 0.155)))
    local size = { card = card, small = room < 800, high = math.floor(card * 1.4) }
    size.cards = card * 2 + 5
    size.stack = size.small and 0 or 92
    size.leave = size.small and 40 or 92
    size.box = math.min(560, room - size.cards - size.stack - 8 - size.leave - 6)
    size.key = size.small and 22 or 36
    -- (a narrow window: the raise in a row of its own)
    size.rows = size.small and 2 or 1
    size.boxHigh = 44 + size.rows * (size.key + 3) - 3
    size.width = size.stack + size.cards + 8 + size.box + 6 + size.leave
    return size
end

-- his own chips, left of his cards
local function drawStack(size)
    local entry = mine()
    local box = hand.stack
    local value = entry and entry.c or 0
    local shown = entry ~= nil and state.bought ~= nil
    box:setVisible(shown and not size.small)
    hand.prompt.chips:setText((shown and size.small) and L('Fichas: %s', chips(value)) or '')
    if not shown then
        return
    end
    local index = pileOf(value)
    box.pile:setVisible(value > 0)
    box.pile:setImageSource(IMAGES .. 'chips/chips' .. index)
    box.pile:setSize({ width = math.floor(PILES[index][1] * 0.9), height = math.floor(PILES[index][2] * 0.9) })
    box.value:setText(value > 0 and chips(value) or (entry.a and 'ALL-IN' or '0'))
    box.value:setColor((entry.w and state.phase == 'over') and GO or (entry.a and HURRY or '#ffffff'))
    local bet = state.phase == 'play' and entry.b or nil
    box.bet:setText(bet and L('apostou %s', chips(bet)) or '')
end

-- What each key does now: { down, up, space, side } of { word, what it means,
-- action }; then the box's line, its colour, and the quieter line under it.
local function choices()
    local keys, me = {}, mine() or {}
    local has = (state.hint and state.hint ~= '') and L('Você tem: ') .. state.hint or ''
    local function stand()
        send({ a = 'stand' })
    end
    if not state.bought then
        -- with how much he comes in: 50 or 100 big blinds
        keys.down = { L('LEVANTAR'), L('sai da mesa'), stand }
        for index, name in ipairs({ 'up', 'space' }) do
            local amount = state.entries and state.entries[index]
            if amount then
                keys[name] = { L('ENTRAR %s', chips(amount)), L('%d big blinds', math.floor(amount / math.max(1, state.big or 1))), function()
                    send({ a = 'buy', v = index })
                end }
            end
        end
        return keys, L('Com quanto você entra?'), GOLD, L('Você tem %s gold. Ao levantar, volta para o banco', chips(state.have))
    end
    if state.out then
        keys.up = { L('VOLTAR'), L('joga a próxima mão'), function() send({ a = 'buy' }) end }
        keys.down = { L('LEVANTAR'), L('sai da mesa'), stand }
        return keys, L('Você está fora das próximas mãos'), NOTE, ''
    end
    if state.phase == 'over' then
        if state.mayShow then
            keys.space = { L('MOSTRAR AS CARTAS'), L('só se você quiser'), function() send({ a = 'show' }) end }
        end
        if me.w and me.w > 0 then
            return keys, L('Você levou %s!', chips(me.w)), GO, has
        end
        return keys, (state.hand and not state.folded_) and L('Não foi desta vez') or L('A próxima mão já vem...'), WAIT, has
    end
    if state.phase == 'idle' then
        return keys, L('Esperando mais gente na mesa...'), WAIT, L('Com dois jogadores a mão já começa')
    end
    if not state.hand then
        return keys, L('Você entra na próxima mão'), WAIT, ''
    end
    if state.folded_ then
        return keys, L('Você correu desta mão'), WAIT, L('A próxima já vem')
    end
    if myTurn() then
        local can, text = state.can, nil
        local list = raises()
        if can.check then
            keys.up = { L('PASSAR'), L('de graça'), function() act('check') end }
            text = #list > 0 and L('Sua vez: passe de graça ou aposte') or L('Sua vez: passe de graça')
        else
            local all = can.call >= (me.c or 0)
            keys.up = { L('PAGAR %s', chips(can.call)), all and L('todas as suas fichas') or L('continua'), function() act('call') end }
            keys.down = { L('CORRER'), L('desiste'), function() act('fold') end }
            text = L('Sua vez: pague %s ou corra', chips(can.call))
        end
        if #list > 0 then
            step = math.max(1, math.min(step, #list))
            local chosen = list[step]
            local all = chosen.to >= can.raise[2]
            keys.space = { all and L('ALL-IN %s', chips(chosen.to)) or L(can.bet and 'APOSTAR %s' or 'AUMENTAR %s', chips(chosen.to)),
                all and L('todas as suas fichas') or chosen.name, function() act('raise', chosen.to) end }
            if #list > 1 then
                keys.side = { step > 1, step < #list }
            end
        end
        return keys, text, GO, has
    end
    if me.a then
        return keys, L('Você está de ALL-IN'), HURRY, has
    end
    local turn = state.turn and state.seats[state.turn]
    return keys, turn and L('Vez de %s', turn.n) or L('O dealer vira as cartas'), WAIT, has
end

local function choose(by)
    local count = myTurn() and #raises() or 0
    if count > 1 then
        step = math.max(1, math.min(count, step + by))
        render()
    end
end

local function press(name)
    local keys = state and state.me and choices()
    if keys and keys[name] then
        -- (who walks up to the chair pressing up again and again, or bets and
        -- loses it all with a finger on the key, buys nothing by it)
        if not state.bought and name ~= 'down' and g_clock.millis() - askedAt < ASK_MS then
            return
        end
        keys[name][3]()
    end
end

local function drawPrompt()
    local size = measure()
    local keys, text, color, under = choices()
    if note and g_clock.millis() - noteAt < 5000 and not myTurn() then
        text, color = note, NOTE
    end
    local prompt = hand.prompt
    -- (without a thing to choose it is only a line: when it grows, it is his turn)
    prompt:setSize({ width = size.box, height = size.boxHigh - (next(keys) and 0 or size.rows * (size.key + 3) - 1) })
    prompt.text:setText(text)
    prompt.text:setColor(color)
    prompt.under:setText(under)
    prompt:setBorderWidth(myTurn() and 1 or 0)
    -- the buttons keep their places from turn to turn: down, up, Space, and
    -- the two arrows that choose how much
    local inner, gap = size.box - 16, 4
    local arrows = 2 * 26 + gap
    local part = math.floor((inner - arrows - 3 * gap) * 0.29)
    if not myTurn() then
        part = math.min(180, math.floor((inner - gap) / 2)) -- (nothing to raise: room for more words)
    end
    local wide = 220
    if keys.space and keys.up and not myTurn() then
        part = math.floor((inner - 2 * gap) / 3)
        wide = part
    end
    local places = {
        down = { 0, part, 0 },
        up = { part + gap, part, 0 },
        space = myTurn() and { 2 * (part + gap), inner - arrows - 3 * gap - 2 * part, 0 } or { keys.up and 2 * (part + gap) or 0, wide, 0 },
        less = { inner - arrows, 26, 0 },
        more = { inner - 26, 26, 0 },
    }
    if size.rows == 2 then
        local half, above = math.floor((inner - gap) / 2), size.key + 3
        places.down = { 0, half, above }
        places.up = { half + gap, inner - half - gap, above }
        places.space = { 0, inner - arrows - gap, 0 }
    end
    for name, place in pairs(places) do
        local button = prompt[name]
        button:setMarginLeft(place[1])
        button:setMarginBottom(place[3])
        button:setSize({ width = place[2], height = size.key })
    end
    for _, name in ipairs({ 'down', 'up', 'space' }) do
        local key, button = keys[name], prompt[name]
        button:setVisible(key ~= nil)
        if key then
            button.word:setText(key[1])
            button.means:setText(size.small and '' or key[2])
            local cap = button.cap:getWidth() + 5
            local wide = math.max(button.word:getTextSize().width, button.means:getTextSize().width)
            local left = math.max(4, math.floor((places[name][2] - cap - wide) / 2))
            button.cap:setMarginLeft(left)
            button.word:setMarginLeft(left + cap)
            button.means:setMarginLeft(left + cap)
            button.word:setMarginTop(size.small and 4 or 5)
        end
    end
    prompt.less:setVisible(keys.side ~= nil)
    prompt.more:setVisible(keys.side ~= nil)
    if keys.side then
        prompt.less:setOpacity(keys.side[1] and 1 or 0.35)
        prompt.more:setOpacity(keys.side[2] and 1 or 0.35)
    end
end

local function drawHand()
    local panel = mapPanel()
    if not panel then
        return
    end
    if not alive(hand) then
        hand = g_ui.createWidget('PokerHand', panel)
        for _, name in ipairs({ 'down', 'up', 'space' }) do
            hand.prompt[name].onClick = function()
                press(name)
            end
        end
        hand.prompt.down.cap:setImageSource('/game_truco/images/key_down')
        hand.prompt.up.cap:setImageSource('/game_truco/images/key_up')
        hand.prompt.space.cap:setImageSource('/images/ui/hud/button')
        hand.prompt.space.cap:setImageBorder(3)
        hand.prompt.space.cap:setText(L('Espaço'))
        hand.prompt.space.cap:setWidth(48)
        hand.leave.onClick = function()
            local me = state and mine()
            if me and me.k and not me.f and state.phase == 'play' then
                askLeave()
            else
                send({ a = 'stand' })
            end
        end
        hand.prompt.less.onClick = function()
            choose(-1)
        end
        hand.prompt.more.onClick = function()
            choose(1)
        end
    end
    local size = measure()
    local over = state.phase == 'over'
    hand:setSize({ width = size.width, height = math.max(size.high + 4, size.boxHigh + 28) })
    for index = 1, 2 do
        local card, widget = state.hand and state.hand[index], hand['card' .. index]
        widget:setSize({ width = size.card, height = size.high })
        widget:setMarginLeft(size.stack + (index - 1) * (size.card + 5))
        widget:setVisible(card ~= nil)
        if card then
            widget:setImageSource(IMAGES .. 'cards/big/' .. card)
            widget:setOpacity(state.folded_ and 0.45 or ((over and state.best and not lit(card)) and 0.7 or 1))
            widget:setImageColor((over and lit(card) and (mine() or {}).w) and '#fff2a8' or 'white')
        end
    end
    drawStack(size)
    drawPrompt()
    -- (without chips "levantar" is one of the keys)
    hand.leave:setVisible(state.bought ~= nil and not state.out)
    hand.leave:setText(size.small and L('Sair') or L('Sair da mesa'))
    hand.leave:setWidth(size.leave)
    hand:raise()
    hand:setMarginBottom(6)

    -- what the table is worth, for who sits alone and has not come in yet: a
    -- row over the box
    if state.stakes then
        local sign = tostring(state.stake)
        if alive(options) and options.sign ~= sign then
            options:destroy()
            options = nil
        end
        if not alive(options) then
            options = g_ui.createWidget('PokerOptions', hand)
            options.sign = sign
            local width = 0
            local function add(style, text, on, action)
                local widget = g_ui.createWidget(style, options)
                widget:setText(text)
                widget:setMarginLeft(width)
                if action then
                    widget:setOn(on)
                    widget.onClick = action
                end
                width = width + widget:getWidth() + 4
            end
            add('PokerOptionsTitle', L('Mesa de:'))
            for _, stake in ipairs(state.stakes) do
                add('PokerOption', chips(stake), stake == state.stake, function()
                    send({ a = 'stake', v = stake })
                end)
            end
            options:setWidth(width + 4)
        end
        options:setMarginBottom(size.boxHigh + 3)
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
    drawBlinds()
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
        hand.prompt.time:setWidth(myTurn() and math.floor((hand.prompt:getWidth() - 2) * part) or 0)
        hand.prompt.time:setBackgroundColor(color)
    end
    for _, piece in pairs(pieces) do
        if piece.time and alive(piece.time) then
            piece.time.fill:setWidth(math.floor((piece.time:getWidth() - 2) * part))
            piece.time.fill:setBackgroundColor(color)
        end
    end
    local arrow = pieces.arrow
    if arrow and alive(arrow.widget) then
        centre(arrow.widget, arrow.x, arrow.y + 0.08 * math.sin(g_clock.millis() / 150))
    end
end

-- Space is the action key while he sits (game_minigame holds it)
local function onSpace()
    press('space')
end

local function holdSpace(on)
    local minigame = modules.game_minigame
    if minigame and minigame.holdSpace then
        minigame.holdSpace('poker', on and onSpace or nil)
    end
end

-- the tavern's box (game_truco) lies where his cards go
local function tellTavern(on)
    if modules.game_truco and modules.game_truco.seatedAtPoker then
        modules.game_truco.seatedAtPoker(on)
    end
end

local function closeAll()
    tellTavern(false)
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
    speech, seenBoard, paid = nil, 0, {}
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
        choose(dir == East and 1 or -1)
        return true
    end
    press(dir == North and 'up' or 'down')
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
        if data.me and not data.bought and (not state or not state.me or state.bought) then
            askedAt = g_clock.millis()
        end
        state, stateAt = data, g_clock.millis()
        if first then
            seenBoard = #(data.board or {}) -- who comes by does not see them dealt
            for seat, entry in ipairs(data.seats or {}) do
                paid[seat] = entry and entry.b or 0
            end
        end
        -- each turn of his starts at the least raise
        local turn = data.can and string.format('%s:%s:%s', data.hands or 0, data.street or 0, data.mine or 0)
        if turn ~= stepOf then
            step, stepOf = 1, turn
        end
        tellTavern(data.me ~= nil)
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
