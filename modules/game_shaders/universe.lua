-- The hub of the hunts as a universe (the server's tools/mapper/universe.py,
-- world/custom/universe.otbm): the places of its wormholes, for its shader
-- (shaders/fragment/universe.frag) and for who goes through them (rift.lua).
-- In tiles from the middle of the black hole. A gate, at the rim of the glass
-- floor, is 2 x 2 tiles, so its middle is a corner of them; on the piece of the
-- world it leads to one stands beside a well, 3 x 3 tiles, the wormhole's other
-- end and the way back.
UniverseMap = { x = 5500, y = 1360, z = 7 }

-- the pieces hang on this oval round the hole
local ORBIT = { 62, 42 }
-- how far south of where one lands on a piece the middle of its well is
local WELL = 2
-- the fountain of the first piece: its middle and half its width and height
local WATER = { -62, -8, 2.5, 2.5 }

-- Clockwise from who arrives: the Linked Tasks (their wormhole ends in no
-- piece: another place, WORMHOLE in rift.lua), the twelve groups of levels, the
-- quests. `piece`: where one lands there; `out`: where one stands who comes back
-- through the gate; `light`: its colour, by how hard the hunts are.
local WAYS = {
    { gate = { -1.5, 6.5 }, piece = { -57, 17 }, light = { 0.25, 0.62, 1 } },
    { gate = { -4.5, 6.5 }, out = { -4, 5 }, piece = { -62, -5 }, light = { 0.30, 0.86, 0.46 } },
    { gate = { -7.5, 5.5 }, out = { -6, 5 }, piece = { -50, -25 }, light = { 0.25, 0.83, 0.54 } },
    { gate = { -8.5, 2.5 }, out = { -7, 2 }, piece = { -30, -37 }, light = { 0.20, 0.80, 0.62 } },
    { gate = { -8.5, -0.5 }, out = { -7, 0 }, piece = { -7, -42 }, light = { 0.50, 0.42, 1 } },
    { gate = { -6.5, -2.5 }, out = { -5, -2 }, piece = { 17, -40 }, light = { 0.562, 0.415, 0.995 } },
    { gate = { -3.5, -3.5 }, out = { -3, -2 }, piece = { 39, -33 }, light = { 0.678, 0.405, 0.985 } },
    { gate = { 3.5, -3.5 }, out = { 3, -2 }, piece = { 57, -17 }, light = { 0.74, 0.40, 0.98 } },
    { gate = { 6.5, -2.5 }, out = { 5, -2 }, piece = { 62, 5 }, light = { 1, 0.34, 0.52 } },
    { gate = { 8.5, -0.5 }, out = { 7, 0 }, piece = { 50, 25 }, light = { 1, 0.329, 0.486 } },
    { gate = { 8.5, 2.5 }, out = { 7, 2 }, piece = { 30, 37 }, light = { 1, 0.305, 0.41 } },
    { gate = { 7.5, 5.5 }, out = { 6, 5 }, piece = { 7, 42 }, light = { 1, 0.281, 0.334 } },
    { gate = { 4.5, 6.5 }, out = { 4, 5 }, piece = { -17, 40 }, light = { 1, 0.27, 0.30 } },
    { gate = { 1.5, 6.5 }, out = { 1, 5 }, piece = { -39, 33 }, light = { 1, 0.76, 0.36 } },
}

-- the ends of the wormholes for rift.lua: the middle of each, how many tiles
-- of it there are from there to each side, and where one stands who came out
function UniverseMap.mouths()
    local mouths = {}
    local function add(x, y, reach, out)
        mouths[#mouths + 1] = {
            x = UniverseMap.x + x, y = UniverseMap.y + y, z = UniverseMap.z, reach = reach,
            out = out and { x = UniverseMap.x + out[1], y = UniverseMap.y + out[2], z = UniverseMap.z } or nil
        }
    end
    for _, way in ipairs(WAYS) do
        add(way.gate[1], way.gate[2], 0.5, way.out)
        if way.out then
            add(way.piece[1], way.piece[2] + WELL, 1, way.piece)
        end
    end
    return mouths
end

-- (0 in the south, clockwise)
local function angle(spot)
    return math.atan2(-spot[1], spot[2]) % (2 * math.pi)
end

-- how long a wormhole is, in tiles: the curve of the shader's onWay
local function lengthOf(from, turn, start)
    local sum, oldX, oldY = 0, nil, nil
    for i = 0, 100 do
        local t = i / 100
        local a = from + turn * (1 - (1 - t) ^ 2)
        local far = ORBIT[1] * ORBIT[2] / math.sqrt((ORBIT[2] * math.sin(a)) ^ 2 + (ORBIT[1] * math.cos(a)) ^ 2)
        local r = start + t * (far - start)
        local x, y = -math.sin(a) * r, math.cos(a) * r
        if oldX then
            sum = sum + math.sqrt((x - oldX) ^ 2 + (y - oldY) ^ 2)
        end
        oldX, oldY = x, y
    end
    return sum
end

-- the same places for the shader, as it reads them, and where one comes from
function UniverseMap.define(temple)
    local gates, ways, pieces = {}, {}, {}
    for index, way in ipairs(WAYS) do
        local light = string.format('%.3f, %.3f, %.3f', way.light[1], way.light[2], way.light[3])
        local from, start = angle(way.gate), math.sqrt(way.gate[1] ^ 2 + way.gate[2] ^ 2)
        local turn = (angle(way.piece) - from) % (2 * math.pi)
        gates[index] = string.format('G(%.1f, %.1f, %s)', way.gate[1], way.gate[2], light)
        ways[index] = string.format('W(%.4f, %.4f, %.4f, %.2f, %s)', from, turn, start, lengthOf(from, turn, start), light)
        if way.out then
            pieces[#pieces + 1] = string.format('P(%d.0, %d.0, %s)', way.piece[1], way.piece[2], light)
        end
    end
    return string.format('#define ORBIT vec2(%d.0, %d.0)\n#define WATER vec4(%.1f, %.1f, %.1f, %.1f)\n#define TEMPLE vec2(%d.0, %d.0)\n#define GATES %s\n#define WAYS %s\n#define PIECES %s\n',
        ORBIT[1], ORBIT[2], WATER[1], WATER[2], WATER[3], WATER[4], temple.x - UniverseMap.x, temple.y - UniverseMap.y,
        table.concat(gates, ' '), table.concat(ways, ' '), table.concat(pieces, ' '))
end
