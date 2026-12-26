-- The hub of the hunts as a universe (the server's tools/mapper/universe.py,
-- world/custom/universe.otbm): the places of its wormholes, for its shader
-- (shaders/fragment/universe.frag) and for who goes through them (rift.lua).
-- In tiles from the middle of the black hole. A gate, at the rim of the glass
-- floor, is 2 x 2 tiles, so its middle is a corner of them; on the piece of the
-- world it leads to one stands beside a well, 3 x 3 tiles, the wormhole's other
-- end and the way back: the tube comes up to it from the south, over the broken
-- edge, so that who lands there sees the wormhole behind (the owner, 2026-12-25:
-- "a pessoa ter nocao que ela veio pelo buraco de minhoca").
UniverseMap = { x = 5500, y = 1360, z = 7 }

-- the pieces hang on this oval round the hole
local ORBIT = { 70, 47.5 }
-- how far south of where one lands on a piece the middle of its well is
local WELL = 2
-- a wormhole's last part is a bend that turns it to the north: its radius (more
-- where it turns little, so that it is past the broken edge before it begins),
-- how far south of where one lands it ends, and how much of the tube opens to the
-- well; how wide the tube is there, and the well (half of each)
local BEND, BEHIND, TURNED, HORN = 5, 3.4, 3.5, 2.6
local SLIM, OPEN = 0.80, 1.03
-- the fountain of the first piece: its middle and half its width and height
local WATER = { -70, -9, 2.5, 2.5 }

-- the orbits of the hunts "em alta" round the great hole (the server's hunt_orbit.lua
-- has their tiles: -3 0, 4 1, -4 3, 5 3): how far each is from the hole's edge to the
-- floor's rim, and how fast its light goes round, the nearer the faster
local ORBITS = { { 0.2219, 0.90 }, { 0.3552, 0.50 }, { 0.4793, 0.32 }, { 0.5691, 0.22 } }

-- Clockwise from who arrives: the Linked Tasks (their wormhole ends in no
-- piece: another place, WORMHOLE in rift.lua), the twelve groups of levels, the
-- quests. `piece`: where one lands there; `out`: where one stands who comes back
-- through the gate; `light`: its colour, by how hard the hunts are; `side`: to
-- where its last bend turns, 1 right or -1 left (so that no two of them meet
-- between the pieces).
local WAYS = {
    { gate = { -1.5, 6.5 }, piece = { -64, 19 }, light = { 0.25, 0.62, 1 } },
    { gate = { -4.5, 6.5 }, out = { -4, 5 }, piece = { -70, -6 }, side = 1, light = { 0.30, 0.86, 0.46 } },
    { gate = { -7.5, 5.5 }, out = { -6, 5 }, piece = { -56, -28 }, side = 1, light = { 0.25, 0.83, 0.54 } },
    { gate = { -8.5, 2.5 }, out = { -7, 2 }, piece = { -34, -42 }, side = 1, light = { 0.20, 0.80, 0.62 } },
    { gate = { -8.5, -0.5 }, out = { -7, 0 }, piece = { -8, -47 }, side = 1, light = { 0.50, 0.42, 1 } },
    { gate = { -6.5, -2.5 }, out = { -5, -2 }, piece = { 19, -45 }, side = -1, light = { 0.562, 0.415, 0.995 } },
    { gate = { -3.5, -3.5 }, out = { -3, -2 }, piece = { 44, -37 }, side = -1, light = { 0.678, 0.405, 0.985 } },
    { gate = { 3.5, -3.5 }, out = { 3, -2 }, piece = { 64, -19 }, side = -1, light = { 0.74, 0.40, 0.98 } },
    { gate = { 6.5, -2.5 }, out = { 5, -2 }, piece = { 70, 6 }, side = -1, light = { 1, 0.43, 0.68 } },
    { gate = { 8.5, -0.5 }, out = { 7, 0 }, piece = { 56, 28 }, side = -1, light = { 1, 0.37, 0.52 } },
    { gate = { 8.5, 2.5 }, out = { 7, 2 }, piece = { 34, 42 }, side = 1, light = { 1, 0.30, 0.36 } },
    { gate = { 7.5, 5.5 }, out = { 6, 5 }, piece = { 8, 47 }, side = 1, light = { 1, 0.23, 0.22 } },
    { gate = { 4.5, 6.5 }, out = { 4, 5 }, piece = { -19, 45 }, side = 1, light = { 0.96, 0.13, 0.09 } },
    { gate = { 1.5, 6.5 }, out = { 1, 5 }, piece = { -44, 37 }, side = 1, light = { 1, 0.76, 0.36 } },
}

-- the ends of the wormholes for rift.lua: the middle of each, how many tiles
-- of it there are from there to each side, where one stands who came out, and the
-- colour of the light he comes out with
function UniverseMap.mouths()
    local mouths = {}
    local function add(x, y, reach, out, light)
        mouths[#mouths + 1] = {
            x = UniverseMap.x + x, y = UniverseMap.y + y, z = UniverseMap.z, reach = reach, light = light,
            out = out and { x = UniverseMap.x + out[1], y = UniverseMap.y + out[2], z = UniverseMap.z } or nil
        }
    end
    for _, way in ipairs(WAYS) do
        local light = '#'
        for i = 1, 3 do
            light = light .. string.format('%02x', math.floor(way.light[i] * 255 + 0.5))
        end
        add(way.gate[1], way.gate[2], 0.5, way.out, light)
        if way.out then
            add(way.piece[1], way.piece[2] + WELL, 1, way.piece, light)
        end
    end
    return mouths
end

-- For the light mode, which runs no shader: pictures of all this, made once from the
-- shader (tools/light-mode: to be run again when something here changes). One of the
-- glass floor and, smaller, one of each piece. In tiles from the middle: the first
-- one a picture has, how many across and down, and where the player stands.
function UniverseMap.stills()
    local stills = { { picture = 'images/still/universe', x = -24, y = -12, across = 49, down = 28, detail = 32, player = { 0, 2 } } }
    for index, way in ipairs(WAYS) do
        if way.side then
            stills[#stills + 1] = { picture = 'images/still/universe' .. index, x = way.piece[1] - 24, y = way.piece[2] - 13, across = 49, down = 26, detail = 16, player = way.piece }
        end
    end
    return stills
end

-- (0 in the south, clockwise)
local function angle(spot)
    return math.atan2(-spot[1], spot[2]) % (2 * math.pi)
end

local function length(x, y)
    return math.sqrt(x * x + y * y)
end

local function orbit(a)
    return ORBIT[1] * ORBIT[2] / length(ORBIT[2] * math.sin(a), ORBIT[1] * math.cos(a))
end

-- Where the last bend of a wormhole begins, from the middle of the hole, how
-- much it turns and its radius. The way comes there straight away from the hole.
local function bendOf(way)
    local x, y, heading, radius = way.piece[1], way.piece[2], 0, 0
    if not way.side then
        return x, y, heading, radius
    end
    for _ = 1, 30 do
        heading = math.atan2(x, -y) -- (0 the north, clockwise)
        radius = y < 0 and math.max(BEND, BEHIND / math.abs(math.sin(heading))) or BEND
        x = way.piece[1] + way.side * radius * (1 - math.cos(heading))
        y = way.piece[2] + TURNED - way.side * radius * math.sin(heading)
    end
    return x, y, (-way.side * heading) % (2 * math.pi), radius
end

-- The numbers of a wormhole for the shader (its W): the angle of its gate, how
-- far it turns up to its bend, from how far of the hole to how far; how
-- fast it turns at first and until where its gate's width goes; its length, and
-- how many of its own widths there are to the bend and in all.
local function curveOf(way)
    local x, y, bend, radius = bendOf(way)
    local from, start, last = angle(way.gate), length(way.gate[1], way.gate[2]), length(x, y)
    local turn, out = (angle({ x, y }) - from) % (2 * math.pi), last - start
    -- (it leaves the gate as if it went to the piece itself: there the tubes lie side by side)
    local straight = orbit(from) - start
    local first = 2 * ((angle(way.piece) - from) % (2 * math.pi)) * out / (straight * turn)
    local slim = 0.42 * straight / out
    local long, oldX, oldY = 0, nil, nil
    for i = 0, 200 do
        local t = i / 200
        local a, r = from + turn * (first * t * (1 - t) ^ 2 + t * t * (3 - 2 * t)), start + t * out
        local newX, newY = -math.sin(a) * r, math.cos(a) * r
        if oldX then
            long = long + length(newX - oldX, newY - oldY)
        end
        oldX, oldY = newX, newY
    end
    local toBend = long * (1.72 - 0.74 * slim / 3 - 0.47 * 0.38 / 3) + (out - long) / SLIM / 3
    local all = toBend
    if way.side then
        all = all + (radius * bend + TURNED - WELL) / SLIM - (1 / SLIM - 1 / OPEN) * HORN / 3
    end
    return { from = from, turn = turn, start = start, last = last, first = first, slim = slim, long = long, toBend = toBend, all = all, bend = bend, radius = radius }
end

-- the same places for the shader, as it reads them, and where one comes from
function UniverseMap.define(temple)
    local gates, ways, pieces, orbits = {}, {}, {}, {}
    for index, one in ipairs(ORBITS) do
        orbits[index] = string.format('O(%.4f, %.2f, %.2f)', one[1], one[2], index * 0.29)
    end
    for index, way in ipairs(WAYS) do
        local light, curve = string.format('%.3f, %.3f, %.3f', way.light[1], way.light[2], way.light[3]), curveOf(way)
        gates[index] = string.format('G(%.1f, %.1f, %s)', way.gate[1], way.gate[2], light)
        ways[index] = string.format('W(%.6f, %.6f, %.4f, %.4f, %.4f, %.4f, %.3f, %.3f, %.2f, %s)', curve.from / (2 * math.pi), curve.turn / (2 * math.pi), curve.start, curve.last,
            curve.first, curve.slim, curve.long, curve.all, way.side and 2 or 0.90, light)
        if way.side then
            pieces[#pieces + 1] = string.format('P(%d.0, %d.0, %.3f, %.5f, %.3f, %.3f, %.4f, %s)', way.piece[1], way.piece[2], way.side * curve.radius, curve.bend,
                curve.toBend, curve.all, curve.from / (2 * math.pi), light)
        end
    end
    return string.format('#define WATER vec4(%.1f, %.1f, %.1f, %.1f)\n#define TEMPLE vec2(%d.0, %d.0)\n#define TURN vec3(%.1f, %.1f, %.1f)\n#define GATES %s\n#define WAYS %s\n#define PIECES %s\n#define ORBITS %s\n',
        WATER[1], WATER[2], WATER[3], WATER[4], temple.x - UniverseMap.x, temple.y - UniverseMap.y, TURNED, WELL, HORN,
        table.concat(gates, ' '), table.concat(ways, ' '), table.concat(pieces, ' '), table.concat(orbits, ' '))
end
