-- The hunts' hub (Thais round the black hole, and the wormhole of the Linked
-- Tasks; the server's tools/mapper/blackhole.py): while the player stands there
-- the map is drawn through shaders/fragment/rift.frag, the city a little out of
-- the world and the light that goes through the tunnel. The shader finds its
-- place by itself from the frame's first tile; how many tiles the frame has it
-- cannot know, so there is one to each size of the view.
-- Who comes in, or falls through the hole back to the temple, sees the picture
-- settle for a moment (the owner: "bem suave, nao irritante"); from one portal of
-- the hub to another, or out to a hunt, nothing.
local SOURCE = 'shaders/fragment/rift.frag'
local BEYOND = 'images/temple' -- what is seen deep in the great hole: the temple, 8 x 8 tiles from 601,1032
-- as in tools/custom-assets/build_props.py: BLACKHOLE + 64; the first step in
-- WORMHOLE, 4 tiles after its beginning, and how far from there the last is
local HOLE = { x = 5500, y = 1040, z = 7, west = 70, east = 70, high = 70, radius = 2 }
local WORMHOLE = { x = 5412, y = 1180, z = 7, west = 32, east = 208, high = 14, define = '#define WORMHOLE 176.0\n', name = ' - Wormhole' }
-- where one falls out of either, beside the temple's small hole
local TEMPLE = { x = 611, y = 1039, z = 7, define = '#define TEMPLE\n', name = ' - Temple' }
local OPENING = 0.5 -- seconds
local CHECK = 300 -- ms between two looks at the size of the view, only in the hub
local MAKING = 5000 -- ms: a shader not made by then is one this card cannot make
-- the wormhole's floor (build_props.py): three large pictures, loaded in the
-- temple, or the first who goes in sees the place flat blue for a moment
local FLOOR = { 60526, 60527, 60528 }

local source, event, ending
local asked = {} -- [name] = when, made or being made
local current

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
    if ending then
        removeEvent(ending)
        ending = nil
    end
    if current then
        map:setShader('Map - Default')
        current = nil
    end
end

local function look(opening)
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
        map:setShader(name, opening and OPENING or 0, 0)
        current = name
    end
    -- (a shader that comes late comes without the way through: he is there already)
    event = scheduleEvent(function() look() end, (name or failed) and CHECK or 30)
end

local function fallOut(map)
    local name = shaderFor(map, TEMPLE)
    clear(map)
    if name then
        map:setShader(name, OPENING, 0)
        current = name
        ending = scheduleEvent(function()
            ending = nil
            clear(map)
        end, OPENING * 1000 + 50)
    end
end

local function onMove(player, pos, old)
    local map = mapPanel()
    if not map then
        return
    end
    local place = placeOf(pos)
    if place then
        if not event or not old or placeOf(old) ~= place then
            look(old and placeOf(old) ~= place)
        end
    elseif event then -- out of them
        removeEvent(event)
        event = nil
        if near(pos, TEMPLE, 3) then
            fallOut(map)
        else
            clear(map)
        end
    elseif near(pos, TEMPLE, 12) then -- made before they are needed
        shaderFor(map, HOLE)
        shaderFor(map, WORMHOLE)
        shaderFor(map, TEMPLE)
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
    connect(LocalPlayer, { onPositionChange = onMove })
    connect(g_game, { onGameStart = onStart, onGameEnd = onEnd })
    onStart()
end

function terminateRift()
    LocalPlayer.autoWalk = engineWalk
    disconnect(LocalPlayer, { onPositionChange = onMove })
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
