-- The hunts' hub (Thais round the black hole, and the wormhole of the Linked
-- Tasks; the server's tools/mapper/blackhole.py): while the player stands there
-- the map is drawn through shaders/fragment/rift.frag, the city in a colder light
-- and the light that goes through the tunnel. The shader finds its place by
-- itself from the frame's first tile; how many tiles the frame has it cannot
-- know, so there is one to each size of the view.
-- The way between the temple and the hub is through a black hole, and one sees
-- himself go: he falls to the middle of the hole he steps into and comes out of
-- the middle of the other (the owner, 2026-12-25: "tem que deixar meio claro que
-- voce ta entrando e saindo do buraco negro"). Only he moves: nothing darkens,
-- blinks or shakes ("bem suave, nao irritante"). To the other portals, nothing.
local SOURCE = 'shaders/fragment/rift.frag'
local BEYOND = 'images/temple' -- what is seen deep in the great hole: the temple, 8 x 8 tiles from 601,1032
-- as in tools/custom-assets/build_props.py: BLACKHOLE + 64; the first step in
-- WORMHOLE, 4 tiles after its beginning, and how far from there the last is
local HOLE = { x = 5500, y = 1040, z = 7, west = 70, east = 70, high = 70, radius = 1 }
local WORMHOLE = { x = 5412, y = 1180, z = 7, west = 32, east = 208, high = 14, define = '#define WORMHOLE 176.0\n', name = ' - Wormhole' }
-- where the temple's small hole and the wormhole's way in stand
local TEMPLE = { x = 611, y = 1040, z = 7 }
-- the two ends of the way (the server's hunt_hub.lua): the tiles that take one,
-- by their item, and where one stands once he is out
local HOLES = {
    [60524] = { x = TEMPLE.x, y = TEMPLE.y, z = 7, out = { x = 611, y = 1039, z = 7 } },
    [60525] = { x = HOLE.x, y = HOLE.y, z = 7, out = { x = 5500, y = 1042, z = 7 } }
}
local FALL = 430 -- ms: the server holds him in the hole for 400, and its answer has a way to come
local RISE = 650 -- ms
local LOST = 1600 -- ms: nobody stays unseen for longer, whatever the server does
local CHECK = 300 -- ms between two looks at the size of the view, only in the hub
local MAKING = 5000 -- ms: a shader not made by then is one this card cannot make
-- the wormhole's floor (build_props.py): three large pictures, loaded in the
-- temple, or the first who goes in sees the place flat blue for a moment
local FLOOR = { 60526, 60527, 60528 }

local source, event
local asked = {} -- [name] = when, made or being made
local current
local crossings = {} -- creature id -> who is going through a hole
local drawing -- their event
local myStep -- the player's last one: { x, y }
local arrived = 0 -- when he last came to a place not on foot
local watching = false

-- the place of the two where `pos` is
local function placeOf(pos)
    for _, place in ipairs({ HOLE, WORMHOLE }) do
        if pos and pos.z == place.z and pos.x >= place.x - place.west and pos.x <= place.x + place.east and math.abs(pos.y - place.y) <= place.high then
            return place
        end
    end
end

local function near(pos, spot, reach)
    return pos and pos.z == spot.z and math.abs(pos.x - spot.x) <= reach and math.abs(pos.y - spot.y) <= reach
end

local function mapPanel()
    return modules.game_interface and modules.game_interface.getMapPanel()
end

-- the shader for the view as it is now; nil: not made yet
local function shaderFor(map, place)
    if source == nil then
        local path = resolvepath(SOURCE)
        source = path and g_resources.fileExists(path) and g_resources.readFileContents(path) or false
        if not source then
            g_logger.error('Rift shader: ' .. SOURCE .. ' not found')
        end
    end
    if not source then
        return nil, true
    end
    -- the frame has three tiles more than what is seen (MapView::updateGeometry)
    local size = map:getVisibleDimension()
    local mode = tonumber(modules.client_options and modules.client_options.getOption('antialiasingMode')) or 1
    local name = string.format('Map - Rift %dx%d-%d%s', size.width + 3, size.height + 3, mode, place.name or '')
    if not asked[name] then
        asked[name] = g_clock.millis()
        g_shaders.createFragmentShaderFromCode(name, string.format('#define DIM vec2(%d.0, %d.0)\n#define HOLE vec2(%d.0, %d.0)\n#define SIDE %d.0\n%s%s',
            size.width + 3, size.height + 3, place.x, place.y, mode == 2 and 64 or 32, mode == 1 and '#define CRISP\n' or '', place.define or '') .. source, false)
        g_shaders.setupMapShader(name)
        if place == HOLE then
            g_shaders.addMultiTexture(name, resolvepath(BEYOND))
        end
    end
    return g_shaders.getShader(name) and name or nil, g_clock.millis() - asked[name] > MAKING
end

-- (a picture is loaded as it is drawn: each in a single pixel, for a while)
local floorAsked
local function loadFloor(map)
    if floorAsked then
        return
    end
    floorAsked = true
    for index, id in ipairs(FLOOR) do
        local dot = g_ui.createWidget('UIItem', map)
        dot:setVirtual(true)
        dot:setPhantom(true)
        dot:setFocusable(false)
        dot:setSize({ width = 1, height = 1 })
        dot:addAnchor(AnchorTop, 'parent', AnchorTop)
        dot:addAnchor(AnchorLeft, 'parent', AnchorLeft)
        dot:setMarginLeft(index)
        dot:setItemId(id)
        dot:setOpacity(0.05)
        scheduleEvent(function()
            if not dot:isDestroyed() then
                dot:destroy()
            end
        end, 20000)
    end
end

local function clear(map)
    if current then
        map:setShader('Map - Default')
        current = nil
    end
end

local function look()
    if event then
        removeEvent(event)
        event = nil
    end
    local map, player = mapPanel(), g_game.getLocalPlayer()
    if not map then
        return
    end
    local place = g_game.isOnline() and player and placeOf(player:getPosition())
    if not place then
        clear(map)
        return
    end
    local name, failed = shaderFor(map, place)
    if name and name ~= current then
        clear(map)
        map:setShader(name, 0, 0)
        current = name
    end
    event = scheduleEvent(function() look() end, (name or failed) and CHECK or 30)
end

-- ------------------------------------------------- through the hole

-- Who goes through is hidden meanwhile and a figure of him moves over the map:
-- the way he is drawn there cannot be made smaller, turned and lost in the dark.
local function finishCrossing(id)
    local done = crossings[id]
    crossings[id] = nil
    done.creature:setDrawable(true)
    -- (the map may be a picture behind: a moment with both, not with none)
    scheduleEvent(function()
        if not done.figure:isDestroyed() then
            done.figure:destroy()
        end
    end, 40)
end

local function finishAll()
    for id in pairs(crossings) do
        finishCrossing(id)
    end
end

local function makeFigure(creature, map)
    local figure = g_ui.createWidget('UICreature', map)
    figure:setPhantom(true)
    figure:setFocusable(false)
    figure:setCenter(false)
    figure:setOpacity(0)
    map:lowerChild(figure) -- under the boxes over the map
    figure:setOutfit(creature:getOutfit())
    for _, layer in ipairs(creature:getPaperdolls()) do -- what he wears
        if layer:canDrawOnUI() then
            figure:getCreature():attachPaperdoll(layer:clone())
        end
    end
    return figure
end

local function smooth(from, to, value)
    local t = math.max(0, math.min(1, (value - from) / (to - from)))
    return t * t * (3 - 2 * t)
end

-- where one is drawn, in tiles: the step he is still taking included
local function drawnAt(creature, step)
    local pos = creature:getPosition()
    if not pos then
        return
    end
    local left = step and creature:isWalking() and math.max(0, 1 - creature:getStepProgress()) or 0
    return pos.x - (step and step.x or 0) * left, pos.y - (step and step.y or 0) * left
end

local function stepOf(pos, old)
    return old and near(old, pos, 1) and { x = pos.x - old.x, y = pos.y - old.y } or nil
end

-- A figure is drawn in a square of 2 x 2 tiles, he stands in the lower right one;
-- it is made smaller and turned round this point of the square, his chest.
local CHEST = 44 / 64

-- false: he is through
local function drawCrossing(crossing, now)
    local creature, hole, figure, map = crossing.creature, crossing.hole, crossing.figure, mapPanel()
    -- (a slow picture, as the first one of a new place, takes nothing of it away)
    crossing.passed = crossing.passed + math.min(40, now - crossing.last)
    crossing.last = now
    local t = math.min(1, crossing.passed / (crossing.rising and RISE or FALL))
    if not map or figure:isDestroyed() or now - crossing.begun > LOST or crossing.rising and t == 1 then
        return false
    end
    local player = g_game.getLocalPlayer()
    local hereX, hereY = drawnAt(player, myStep) -- the middle of the view
    local x, y = drawnAt(creature, creature == player and myStep or crossing.step)
    if not hereX or not x then
        return false
    end

    -- how far he is from where he stands (0) to the middle of the hole (1), his
    -- size, how much he is turned and how much of him is seen
    local far, size, turn, seen
    if crossing.rising then
        far = (1 - t) ^ 3
        size = 1 - 0.88 * far
        turn = -50 * far
        seen = smooth(0, 0.40, t)
    else
        far = smooth(0, 1, t)
        size = 1 - 0.88 * smooth(0, 1.02, t)
        turn = 80 * t * t
        seen = 1 - smooth(0.62, 0.98, t)
    end

    local kind = g_things.getThingType(creature:getOutfit().type, ThingCategoryCreature)
    local offX, offY = kind and kind:getDisplacementX() or 0, kind and kind:getDisplacementY() or 0
    local chest = CHEST * 64 - 32 - 16
    x = (x + (chest - offX) / 32) * (1 - far) + hole.x * far - hereX
    y = (y + (chest - offY) / 32) * (1 - far) + hole.y * far - hereY

    local tile = modules.game_interface.getMapTileSize()
    local rect, side = map:getRect(), 2 * tile * size
    -- (a widget turns round its own middle)
    local arm, angle = (0.5 - CHEST) * side, math.rad(turn)
    local cos, sin = math.cos(angle), math.sin(angle)
    x = rect.x + rect.width / 2 + x * tile + arm * (cos - sin) - side / 2
    y = rect.y + rect.height / 2 + y * tile + arm * (sin + cos) - side / 2
    side = math.max(2, math.floor(side + 0.5))
    figure:setRect({ x = math.floor(x + 0.5), y = math.floor(y + 0.5), width = side, height = side })
    figure:setRotation(turn)
    figure:setOpacity(seen)
    figure:setDirection(creature:getDirection())
    return true
end

local function drawCrossings()
    drawing = nil
    local now = g_clock.millis()
    for id, crossing in pairs(crossings) do
        if not drawCrossing(crossing, now) then
            finishCrossing(id)
        end
    end
    if next(crossings) then
        drawing = scheduleEvent(drawCrossings, 8)
    end
end

local function startCrossing(creature, hole, rising, step)
    local map, id = mapPanel(), creature:getId()
    if not map or not creature.setDrawable or creature:getOutfit().type == 0 then
        return
    end
    local figure = crossings[id] and crossings[id].figure
    if not figure or figure:isDestroyed() then
        figure = makeFigure(creature, map)
    end
    local now = g_clock.millis()
    crossings[id] = { creature = creature, hole = hole, rising = rising, step = step, begun = now, last = now, passed = 0, figure = figure }
    creature:setDrawable(false)
    if creature:isLocalPlayer() then
        -- a key still held would only be refused, or walk him right back in
        creature:lockWalk(rising and RISE * 0.6 or FALL + 200)
    end
    if not drawing then
        drawCrossings()
    end
end

-- the hole that takes who stands there
local function holeAt(pos)
    if not near(pos, TEMPLE, 0) and not near(pos, HOLE, HOLE.radius) then
        return
    end
    local tile = g_map.getTile(pos)
    for _, item in ipairs(tile and tile:getItems() or {}) do
        if HOLES[item:getId()] then
            return HOLES[item:getId()]
        end
    end
end

local function holeBefore(pos) -- the one that lets him out there
    for _, hole in pairs(HOLES) do
        if near(pos, hole.out, 0) then
            return hole
        end
    end
end

local function cross(player, pos, old)
    myStep = stepOf(pos, old)
    if not myStep then
        arrived = g_clock.millis()
    end
    local mine, hole = crossings[player:getId()], holeAt(pos)
    if hole then
        if not mine or mine.rising or mine.hole ~= hole then
            startCrossing(player, hole, false)
        end
    elseif old and not myStep and holeBefore(pos) then
        startCrossing(player, holeBefore(pos), true)
    elseif mine and not mine.rising then
        finishCrossing(player:getId()) -- taken somewhere else, or not let in
    end
end

-- the server did not let him in after all
local function onCancelWalk(player)
    local mine = crossings[player:getId()]
    if mine and not mine.rising and not holeAt(player:getPosition()) then
        finishCrossing(player:getId())
    end
end

-- The others, seen by who is near one of the holes. An `onAppear` is also who
-- comes into view, at its edges, or all who are there when one arrives himself.
local others = {}

function others.onWalk(creature, old, pos)
    local hole = holeAt(pos)
    if hole and not creature:isLocalPlayer() then
        startCrossing(creature, hole, false, stepOf(pos, old))
    end
end

function others.onAppear(creature)
    local pos, player = creature:getPosition(), g_game.getLocalPlayer()
    local hole = pos and holeBefore(pos)
    if hole and player and creature:isPlayer() and not creature:isLocalPlayer() and near(pos, player:getPosition(), 4) and g_clock.millis() - arrived > 500 then
        startCrossing(creature, hole, true)
    end
end

local function watchOthers(watch)
    if watch ~= watching then
        watching = watch;
        (watch and connect or disconnect)(Creature, others)
    end
end

local function onMove(player, pos, old)
    local map = mapPanel()
    if not map then
        return
    end
    watchOthers(near(pos, TEMPLE, 12) or near(pos, HOLE, 12))
    cross(player, pos, old)
    local place = placeOf(pos)
    if place then
        if not event or not old or placeOf(old) ~= place then
            look()
        end
    elseif event then
        -- Out of them. The picture on the screen is still the old place's: without
        -- its shader it would blink. The next look() takes it off, and until then
        -- it changes nothing: it draws only its own place.
        return
    elseif near(pos, TEMPLE, 12) then -- made before they are needed
        shaderFor(map, HOLE)
        shaderFor(map, WORMHOLE)
        loadFloor(map)
    end
end

local function onStart()
    local player = g_game.getLocalPlayer()
    if player then
        current = nil -- the module has just taken every shader off the map
        onMove(player, player:getPosition())
    end
end

local function onEnd()
    finishAll()
    watchOthers(false)
    look()
end

-- The way by the mouse goes round every teleport, so a click on the middle of
-- the great hole found no way: it walks to the edge that is nearest instead
-- (any part of the hole takes one back to the temple).
local engineWalk
local function walk(player, destination, ...)
    local from, r = player:getPosition(), HOLE.radius
    if destination and from and destination.z == HOLE.z and from.z == HOLE.z and math.abs(destination.x - HOLE.x) <= r and math.abs(destination.y - HOLE.y) <= r then
        destination = {
            x = math.max(HOLE.x - r, math.min(HOLE.x + r, from.x)),
            y = math.max(HOLE.y - r, math.min(HOLE.y + r, from.y)),
            z = HOLE.z
        }
    end
    return engineWalk(player, destination, ...)
end

function initRift()
    engineWalk = LocalPlayer.autoWalk
    LocalPlayer.autoWalk = walk
    connect(LocalPlayer, { onPositionChange = onMove, onCancelWalk = onCancelWalk })
    connect(g_game, { onGameStart = onStart, onGameEnd = onEnd })
    onStart()
end

function terminateRift()
    LocalPlayer.autoWalk = engineWalk
    finishAll()
    watchOthers(false)
    disconnect(LocalPlayer, { onPositionChange = onMove, onCancelWalk = onCancelWalk })
    disconnect(g_game, { onGameStart = onStart, onGameEnd = onEnd })
    if event then
        removeEvent(event)
        event = nil
    end
    local map = mapPanel()
    if map then
        clear(map)
    end
    asked = {} -- the module takes the engine's shaders away with it
end
