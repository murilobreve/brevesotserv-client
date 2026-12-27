-- The car workshop's window (the server's scripts/car_workshop, extended opcode
-- OPCODE, JSON; what each number looks like is in cars.lua). The mechanic on
-- Ventera's square opens it. `draft` is the car as the window shows it: when all
-- of it is the player's it goes to the server and onto the real car; when
-- something is not, the line under the car adds up what is missing and "Comprar" buys it at
-- once, car and parts together. The server knows the prices and decides.
-- At login the server sends the look of the character's cars, for the outfit
-- window (Cars.wear through modules.game_cars.dress).
-- UTF-8 here: latin1() at the boundary.

local OPCODE = 161
local TEXT, SHORT = '#c0c0c0', '#f75f5f'
local COIN = '/images/store/icon-tibiacoin'
local TURN_MS = 1500
local SEND_MS = 250 -- the last click of a row of clicks is the one sent
local LEAVE = 8 -- tiles away from the mechanic, the window closes
local DIRECTIONS = { South, East, North, West }
local KINDS = { 'paint', 'sticker', 'wheels', 'neon' }
local LETTER = { paint = 'p', sticker = 's', wheels = 'w', neon = 'n' }

local window
local loaded = false
local sell -- the server's list: { cars = { { mount, client, coins, points } }, paint = { { coins, points } }, ... }
local state = { coins = 0, points = 0, cars = {}, parts = {}, styles = {} }
local mountOf, clientOf = {}, {} -- client id <-> mount id
local draft -- { client, paint, sticker, wheels, neon, open }
local page = 'cars'
local stickerColour -- the one the player picked, or nil: one that shows on this car
local facing = 1
local turnEvent, sendEvent, box
local openedAt
local riding = false -- the car just put on is to be driven too

local function latin1(text)
    return (tostring(text):gsub('[\194\195][\128-\191]', function(pair)
        local a, b = pair:byte(1, 2)
        return string.char((a - 194) * 64 + b)
    end))
end

local function english()
    local locales = modules.client_locales
    local locale = locales and locales.getCurrentLocale and locales.getCurrentLocale()
    return locale ~= nil and locale.name ~= 'pt'
end

local function say(pt, en, ...)
    local text = english() and en or pt
    if select('#', ...) > 0 then
        text = string.format(text, ...)
    end
    return latin1(text)
end

local function nameOf(look)
    return latin1(english() and look[2] or look[1])
end

local function carName(client)
    local car = Cars.models[client]
    return car and latin1(car.name) or ''
end

-- 3000 -> "3.000" (EN "3,000")
local function number(value)
    local text = tostring(math.floor(value))
    local left = #text % 3
    local out = left > 0 and text:sub(1, left) or ''
    for at = left + 1, #text, 3 do
        out = out .. (out ~= '' and (english() and ',' or '.') or '') .. text:sub(at, at + 2)
    end
    return out
end

local function send(data)
    local protocol = g_game.getProtocolGame()
    if protocol then
        protocol:sendExtendedJSONOpcode(OPCODE, data)
    end
end

local function closeBox()
    if box then
        box:destroy()
        box = nil
    end
end

-- ------------------------------------------------------------------ the look

local FACTORY = { paint = 0, sticker = 0, wheels = 0, neon = 0, open = 0 }

local function styleOf(client)
    local saved = state.styles[client] or FACTORY
    return { client = client, paint = saved.paint, sticker = saved.sticker, wheels = saved.wheels, neon = saved.neon, open = saved.open }
end

-- the player's own clothes, in that car
local function outfitIn(style)
    local player = g_game.getLocalPlayer()
    local mine = player and player:getOutfit() or {}
    return Cars.wear({ type = (mine.type or 0) > 0 and mine.type or 128, head = mine.head, body = mine.body, legs = mine.legs, feet = mine.feet, addons = mine.addons }, style.client, style)
end

-- the part of a kind that a look has: 0 for what comes with every car
local function partOf(kind, style)
    if kind == 'sticker' then
        return (Cars.stickerParts(style.sticker))
    end
    return style[kind]
end

local function hasPart(kind, id)
    return id == 0 or state.parts[LETTER[kind] .. id] == true
end

local function hasCar(client)
    return state.cars[client] == true
end

-- what the look costs: coins, Hunt Points, how many things
local function costOf(style)
    local coins, points, things = 0, 0, 0
    if not hasCar(style.client) then
        for _, car in ipairs(sell.cars) do
            if car[2] == style.client then
                coins, points, things = coins + car[3], points + car[4], things + 1
            end
        end
    end
    for _, kind in ipairs(KINDS) do
        local id = partOf(kind, style)
        if not hasPart(kind, id) then
            local price = sell[kind][id]
            coins, points, things = coins + price[1], points + price[2], things + 1
        end
    end
    return coins, points, things
end

local function setPrice(widget, icon, amount, color)
    widget:setVisible(amount ~= nil)
    widget.icon:setImageSource(icon)
    widget.amount:setText(amount and number(amount) or '')
    widget.amount:setColor(color or TEXT)
    widget:setWidth(amount and 12 + 3 + widget.amount:getWidth() or 0)
end

-- ------------------------------------------------------------------ sending

local function sendUse(buy, coins, points)
    send({ a = 'use', car = mountOf[draft.client], buy = buy and 1 or nil, coins = coins, points = points,
        style = { paint = draft.paint, sticker = draft.sticker, wheels = draft.wheels, neon = draft.neon, open = draft.open } })
end

-- all of it is his: put it on the real car, after the last click
local function wearSoon()
    removeEvent(sendEvent)
    sendEvent = scheduleEvent(function()
        sendEvent = nil
        if window and window:isVisible() and draft and select(3, costOf(draft)) == 0 then
            riding = true
            sendUse(false)
        end
    end, SEND_MS)
end

-- into the car: the server puts its look on
local function drive(client)
    local player = g_game.getLocalPlayer()
    local outfit = player and player:getOutfit()
    if outfit and outfit.mount ~= client then
        outfit.mount = client
        g_game.changeOutfit(outfit)
    end
end

-- ------------------------------------------------------------------ the window

local refresh -- (below)

local function choose(changes)
    for key, value in pairs(changes) do
        draft[key] = value
    end
    refresh()
    if select(3, costOf(draft)) == 0 then
        wearSoon()
    end
end

local function drawStage()
    window.stage.car:setOutfit(outfitIn(draft))
    window.stage.car:setDirection(DIRECTIONS[facing])
end

local function turn()
    facing = facing % #DIRECTIONS + 1
    window.stage.car:setDirection(DIRECTIONS[facing])
end

local function keepTurning()
    removeEvent(turnEvent)
    turnEvent = scheduleEvent(function()
        turnEvent = nil
        if window and window:isVisible() then
            turn()
            keepTurning()
        end
    end, TURN_MS)
end

-- the price of a tile; what he bought already has a check there, what comes with every
-- car a word or nothing
local function setTilePrice(tile, price, owned, word)
    if tile.price then
        tile.price:destroy()
        tile.price = nil
    end
    tile.word:setText(not price and word or '')
    tile.check:setVisible(price ~= nil and owned)
    if owned or not price then
        return
    end
    local tag = g_ui.createWidget('CarPrice', tile)
    local coins = price[1] > 0
    local short = price[1] > state.coins or price[2] > state.points
    setPrice(tag, coins and COIN or PrizeReel.picture(0, 'points'), coins and price[1] or price[2], short and SHORT or TEXT)
    tag:addAnchor(AnchorBottom, 'parent', AnchorBottom)
    if tile.name then
        tag:addAnchor(AnchorRight, 'parent', AnchorRight)
        tag:setMarginRight(6)
    else
        tag:addAnchor(AnchorHorizontalCenter, 'parent', AnchorHorizontalCenter)
    end
    tag:setMarginBottom(3)
    tile.price = tag
end

local pages = {}

local function gridOf(grid, width)
    grid:getLayout():setCellSize({ width = width, height = 98 })
end

-- a page draws its tiles once; each keeps `marks`, called at every change
local function carTile(grid, name)
    local tile = g_ui.createWidget('CarTileLarge', grid)
    tile.name:setText(name)
    tile.picture:hide()
    tile.car:setSharp(true)
    tile.car:setDirection(East)
    return tile
end

-- the car as it is on the turntable, with this changed (and its roof on)
local function draftWith(changes)
    changes.open = 0
    return setmetatable(changes, { __index = draft })
end

function pages.cars(grid)
    gridOf(grid, 130)
    for _, car in ipairs(sell.cars) do
        local client = car[2]
        if Cars.models[client] then
            local tile = carTile(grid, carName(client))
            tile.marks = function()
                local style = styleOf(client)
                style.open = 0
                tile.car:setOutfit(outfitIn(draft.client == client and draftWith({}) or style))
                tile:setOn(draft.client == client)
                setTilePrice(tile, { car[3], car[4] }, hasCar(client))
            end
            tile.onClick = function()
                if draft.client ~= client then
                    choose(styleOf(client))
                end
            end
        end
    end
end

function pages.paint(grid)
    gridOf(grid, 63)
    for id = 0, #Cars.paints do
        local look = Cars.paints[id]
        if id == 0 or sell.paint[id] then
            local tile = g_ui.createWidget('CarTileSmall', grid)
            tile.picture:setImageSource('/game_cars/images/paints')
            tile:setTooltip(look and nameOf(look) or say('Original de fábrica', 'As from the factory'))
            tile.marks = function()
                local ball = id > 0 and id or Cars.models[draft.client].paint
                tile.picture:setImageClip({ x = (ball - 1) * 48, y = 0, width = 48, height = 48 })
                tile:setOn(draft.paint == id)
                setTilePrice(tile, sell.paint[id], hasPart('paint', id), id == 0 and say('Original', 'Original') or nil)
            end
            tile.onClick = function()
                choose({ paint = id })
            end
        end
    end
end

function pages.wheels(grid)
    gridOf(grid, 130)
    for id = 0, #Cars.wheels do
        local look = Cars.wheels[id]
        if id == 0 or sell.wheels[id] then
            local tile = carTile(grid, look and nameOf(look) or say('Originais', 'Original'))
            tile.car:hide()
            tile.picture:show()
            tile.picture:setImageSource('/game_cars/images/wheels')
            tile.picture:setImageClip({ x = id * 72, y = 0, width = 72, height = 72 })
            tile.marks = function()
                tile:setOn(draft.wheels == id)
                setTilePrice(tile, sell.wheels[id], hasPart('wheels', id))
            end
            tile.onClick = function()
                choose({ wheels = id })
            end
        end
    end
end

function pages.neon(grid)
    gridOf(grid, 130)
    for id = 0, #Cars.neons do
        local look = Cars.neons[id]
        if id == 0 or sell.neon[id] then
            local tile = carTile(grid, look and nameOf(look) or say('Sem neon', 'No neon'))
            tile.marks = function()
                tile.car:setOutfit(outfitIn(draftWith({ neon = id })))
                tile:setOn(draft.neon == id)
                setTilePrice(tile, sell.neon[id], hasPart('neon', id))
            end
            tile.onClick = function()
                choose({ neon = id })
            end
        end
    end
end

local function stickerInk()
    if stickerColour then
        return stickerColour
    end
    -- white on a dark car, black on a light one
    local id = draft.paint > 0 and draft.paint or Cars.models[draft.client].paint
    return Cars.isLight(id) and 1 or 0
end

function pages.sticker(grid, dots)
    gridOf(grid, 130)
    local function tileOf(name, number, drawing)
        local tile = carTile(grid, name)
        tile.marks = function()
            tile.car:setOutfit(outfitIn(draftWith({ sticker = number() })))
            if drawing then
                tile:setOn(Cars.stickerParts(draft.sticker) == drawing)
                setTilePrice(tile, sell.sticker[drawing], hasPart('sticker', drawing))
            else
                tile:setOn(draft.sticker == number() or draft.sticker < 2 and not Cars.models[draft.client].sticker)
            end
        end
        tile.onClick = function()
            choose({ sticker = number() })
        end
    end
    if Cars.models[draft.client].sticker then
        tileOf(say('Original', 'Original'), function() return 0 end)
    end
    tileOf(say('Sem adesivo', 'No sticker'), function() return 1 end)
    for drawing, look in ipairs(Cars.stickers) do
        if sell.sticker[drawing] then
            tileOf(nameOf(look), function() return Cars.sticker(drawing, stickerInk()) end, drawing)
        end
    end
    for index, colour in ipairs(Cars.stickerColours) do
        local dot = g_ui.createWidget('CarDot', dots)
        dot.ink:setBackgroundColor('#' .. colour)
        dot.marks = function()
            dot:setOn(stickerInk() == index - 1)
        end
        dot.onClick = function()
            stickerColour = index - 1
            local drawing = Cars.stickerParts(draft.sticker)
            choose(drawing > 0 and { sticker = Cars.sticker(drawing, stickerColour) } or {})
        end
    end
end

local TABS = { { 'cars', 'Carro', 'Car' }, { 'paint', 'Cor', 'Colour' }, { 'sticker', 'Adesivo', 'Sticker' }, { 'wheels', 'Rodas', 'Wheels' }, { 'neon', 'Neon', 'Neon' } }

local function showPage(name)
    page = name
    for index, tab in ipairs(window.tabs:getChildren()) do
        tab:setOn(TABS[index][1] == name)
    end
    window.page.grid:destroyChildren()
    window.page.dots:destroyChildren()
    pages[name](window.page.grid, window.page.dots)
    refresh()
end

refresh = function()
    drawStage()
    window.carName:setText(carName(draft.client))
    window.open:setChecked(draft.open == 1, true)
    for _, holder in ipairs({ window.page.grid, window.page.dots }) do
        for _, tile in ipairs(holder:getChildren()) do
            if tile.marks then
                tile.marks()
            end
        end
    end
    for index, tab in ipairs(window.tabs:getChildren()) do
        local kind = TABS[index][1]
        tab.unpaid:setVisible(kind == 'cars' and not hasCar(draft.client) or kind ~= 'cars' and not hasPart(kind, partOf(kind, draft)))
    end
    window.coins.icon:setImageSource(COIN)
    window.coins.amount:setText(number(state.coins))
    window.points.icon:setImageSource(PrizeReel.picture(0, 'points'))
    window.points.amount:setText(number(state.points))
    local coins, points, things = costOf(draft)
    setPrice(window.costCoins, COIN, coins > 0 and coins or nil, coins > state.coins and SHORT or '#ffffff')
    setPrice(window.costPoints, PrizeReel.picture(0, 'points'), points > 0 and points or nil, points > state.points and SHORT or '#ffffff')
    window.costPoints:setMarginLeft(coins > 0 and 12 or 0)
    window.buy:setVisible(things > 0)
    window.buy:setEnabled(coins <= state.coins and points <= state.points)
    window.note:setText('')
end

-- a look out of everything there is, for the car on the turntable
local function random()
    local function any(list)
        return math.random(#list)
    end
    local colour = math.random(#Cars.stickerColours) - 1
    stickerColour = colour
    choose({
        paint = any(sell.paint),
        sticker = math.random(3) > 1 and Cars.sticker(any(sell.sticker), colour) or 1,
        wheels = any(sell.wheels),
        neon = math.random(2) == 1 and any(sell.neon) or 0,
    })
end

local function askBuy()
    local coins, points = costOf(draft)
    local cost = {}
    if coins > 0 then
        cost[#cost + 1] = number(coins) .. ' Mythos Coins'
    end
    if points > 0 then
        cost[#cost + 1] = number(points) .. ' Hunt Points'
    end
    local text = table.concat(cost, say(' e ', ' and '))
    closeBox()
    local function yes()
        closeBox()
        riding = true
        sendUse(true, coins, points)
    end
    local title = hasCar(draft.client) and say('Comprar itens', 'Buy parts') or say('Comprar %s', 'Buy the %s', '%s'):gsub('%%s', carName(draft.client))
    box = displayGeneralBox(title, say('Vai custar %s. Comprar?', 'It costs %s. Buy?', text), {
        { text = say('Comprar', 'Buy'), callback = yes },
        { text = say('Cancelar', 'Cancel'), callback = closeBox },
        anchor = AnchorHorizontalCenter,
    }, yes, closeBox)
end

local function show()
    window:show()
    window:raise()
    window:focus()
    local player = g_game.getLocalPlayer()
    openedAt = player and player:getPosition()
    keepTurning()
end

-- ------------------------------------------------------------------ the server

local function readState(data)
    state.coins, state.points = tonumber(data.coins) or 0, tonumber(data.points) or 0
    if data.sell then
        sell = data.sell
    end
    for _, car in ipairs(sell and sell.cars or {}) do
        mountOf[car[2]], clientOf[car[1]] = car[1], car[2]
    end
    state.cars, state.parts, state.styles = {}, {}, {}
    for mount in tostring(data.cars or ''):gmatch('%d+') do
        local client = clientOf[tonumber(mount)] or Cars.clientOf(tonumber(mount))
        if client then
            state.cars[client] = true
        end
    end
    for key in tostring(data.parts or ''):gmatch('%S+') do
        state.parts[key] = true
    end
    for mount, text in pairs(data.styles or {}) do
        local client = clientOf[tonumber(mount)] or Cars.clientOf(tonumber(mount))
        local paint, sticker, wheels, neon, open = tostring(text):match('^(%d+),(%d+),(%d+),(%d+),(%d+)$')
        if client and paint then
            state.styles[client] = { paint = tonumber(paint), sticker = tonumber(sticker), wheels = tonumber(wheels), neon = tonumber(neon), open = tonumber(open) }
        end
    end
end

local handlers = {}

function handlers.state(data)
    readState(data)
    if not window or not sell then
        return
    end
    if data.open == 1 then
        -- the car he drives, or his first, or the first of the list
        local player = g_game.getLocalPlayer()
        local mine = player and player:getOutfit().mount
        local first = hasCar(mine) and mine
        for _, car in ipairs(sell.cars) do
            first = first or hasCar(car[2]) and car[2]
        end
        draft = styleOf(first or sell.cars[1][2])
        local drawing, colour = Cars.stickerParts(draft.sticker)
        stickerColour = drawing > 0 and colour or nil
        show()
        showPage(page)
    elseif window:isVisible() then
        refresh()
    end
end

local WHY = {
    far = { 'Chegue mais perto do Biela.', 'Come closer to Biela.' },
    price = { 'O preço mudou. Confira de novo.', 'The price has changed. Check it again.' },
    coins = { 'Faltam Mythos Coins.', 'Not enough Mythos Coins.' },
    points = { 'Faltam Hunt Points.', 'Not enough Hunt Points.' },
    error = { 'Não deu certo e nada foi cobrado.', 'It did not work and nothing was charged.' },
}

function handlers.done(data)
    local wants = riding
    riding = false
    if data.code then
        if window and window:isVisible() then
            local why = WHY[data.code] or WHY.error
            -- (the state that comes with it clears the line first)
            scheduleEvent(function()
                if window and window:isVisible() then
                    window.note:setText(say(why[1], why[2]))
                end
            end, 100)
        end
        return
    end
    if wants then
        drive(clientOf[tonumber(data.car)])
    end
end

local function onOpcode(protocol, opcode, data)
    local handler = type(data) == 'table' and handlers[data.a]
    if handler then
        handler(data)
    end
end

local function onWalk(player, position)
    if openedAt and window and window:isVisible() and position and
        (position.z ~= openedAt.z or math.max(math.abs(position.x - openedAt.x), math.abs(position.y - openedAt.y)) > LEAVE) then
        hide()
    end
end

-- ------------------------------------------------------------------ public

function hide()
    closeBox()
    removeEvent(turnEvent)
    turnEvent = nil
    if window then
        window:hide()
    end
end

---The look of the player's own car on an outfit that has it as mount (the outfit
---window's preview); the outfit itself for every other mount.
function dress(outfit)
    if outfit and Cars.models[outfit.mount or 0] then
        Cars.wear(outfit, outfit.mount, styleOf(outfit.mount))
    end
    return outfit
end

---Is this mount one of the cars? (the battle list leaves the show car out)
function isCar(mount)
    return Cars.models[mount or 0] ~= nil
end

local function onGameEnd()
    hide()
    removeEvent(sendEvent)
    sendEvent = nil
    state = { coins = 0, points = 0, cars = {}, parts = {}, styles = {} }
end

function init()
    loaded = Cars.load()
    if not loaded then
        return
    end
    window = g_ui.displayUI('workshop')
    window:hide()
    window:setText(say('Oficina do Biela', "Biela's workshop"))
    window.closeButton:setText(say('Fechar', 'Close'))
    window.buy:setText(say('Comprar', 'Buy'))
    window.random:setText(say('Sortear', 'Surprise me'))
    window.open:setText(say('Teto aberto', 'Roof open'))
    window.random.onClick = random
    window.buy.onClick = askBuy
    window.stage.car:setSharp(true)
    window.stage.onClick = function()
        turn()
        keepTurning()
    end
    window.open.onCheckChange = function(_, checked)
        if draft and (draft.open == 1) ~= checked then
            choose({ open = checked and 1 or 0 })
        end
    end
    for _, tab in ipairs(TABS) do
        local widget = g_ui.createWidget('CarTab', window.tabs)
        widget:setText(say(tab[2], tab[3]))
        widget.onClick = function()
            showPage(tab[1])
        end
    end
    ProtocolGame.registerExtendedJSONOpcode(OPCODE, onOpcode)
    connect(g_game, { onGameEnd = onGameEnd })
    connect(LocalPlayer, { onPositionChange = onWalk })
end

function terminate()
    if not loaded then
        return
    end
    onGameEnd()
    disconnect(LocalPlayer, { onPositionChange = onWalk })
    disconnect(g_game, { onGameEnd = onGameEnd })
    ProtocolGame.unregisterExtendedJSONOpcode(OPCODE)
    window:destroy()
    window = nil
end
