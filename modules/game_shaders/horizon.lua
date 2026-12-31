-- The events' room, the event horizon (the server's tools/mapper/horizon.py,
-- world/custom/horizon.otbm): the places on its deck, for its shader
-- (shaders/fragment/horizon.frag), for who goes through its portals (rift.lua)
-- and for the words under them (game_tplabels). The black hole swallowed time;
-- this is its edge, where time stands still (the owner, 2026-12-25: "uma sala
-- ali de eventos bonita", "com a historia assim").
-- In tiles from the middle, y to the south.
HorizonMap = { x = 5500, y = 1500, z = 7 }

-- where one arrives, on the pier, and its end, the way out: a step into the hole
local ARRIVAL, WAY_OUT = { 0, -1 }, { 0, -2 }
-- the great hole, for who stands in the middle, and how much of each of his steps
-- it goes with him: it is far away
local HOME, FOLLOWS = { 0, -3.55 }, 0.75

-- The portals, 3 x 3 tiles: the middle of each, where one stands who comes back
-- out of it, and its picture in images/events.png (column and row; a real picture
-- of each game). `key`: as the server's MythosEvents names the hour's events.
local PORTALS = {
    { key = 'truco', at = { -8, 0 }, out = { -6, 0 }, cell = { 0, 1 } },
    { key = 'war', at = { -4, 2 }, out = { -4, 0 }, cell = { 3, 0 } },
    { key = 'ball', at = { 0, 3 }, out = { 0, 1 }, cell = { 1, 0 } },
    { key = 'bomb', at = { 4, 2 }, out = { 4, 0 }, cell = { 2, 0 } },
    { key = 'poker', at = { 8, 0 }, out = { 6, 0 }, cell = { 1, 1 } },
}
-- the first, the second and the third in level and in tasks
local STANDS = { { { -8, -4 }, { 8, -4 } }, { { -9, -3 }, { 7, -3 } }, { { -7, -2 }, { 9, -2 } } }

local HOUR = 3600

local function spot(at)
    return { x = HorizonMap.x + at[1], y = HorizonMap.y + at[2], z = HorizonMap.z }
end

-- for rift.lua: the middle of each hole, how many tiles of it there are from
-- there to each side, and where one stands who came out. Into the great one one
-- falls from the end of the pier, and out of it he comes to the middle of the
-- pier: `into` and `from`, where its middle is for who stands there. A click
-- anywhere on it (`wide`, its corners) is a click on that end.
function HorizonMap.mouths()
    local mouths = {}
    for _, portal in ipairs(PORTALS) do
        local mouth = spot(portal.at)
        mouth.reach, mouth.out = 1, spot(portal.out)
        mouths[#mouths + 1] = mouth
    end
    local great = spot(WAY_OUT)
    great.reach, great.out = 0, spot(ARRIVAL)
    great.into = spot({ HOME[1] + WAY_OUT[1] * FOLLOWS, HOME[2] + WAY_OUT[2] * FOLLOWS })
    great.from = spot({ HOME[1] + ARRIVAL[1] * FOLLOWS, HOME[2] + ARRIVAL[2] * FOLLOWS })
    great.wide = { spot({ -3, -7 }), spot({ 3, -3 }) }
    mouths[#mouths + 1] = great
    return mouths
end

-- for the light mode, as UniverseMap.stills
function HorizonMap.stills()
    return { { picture = 'images/still/horizon', x = -25, y = -15, across = 51, down = 30, detail = 32, player = { 0, 1 } } }
end

-- the portal of an event, by its key: the tile of its middle
function HorizonMap.portal(key)
    for _, portal in ipairs(PORTALS) do
        if portal.key == key then
            return spot(portal.at)
        end
    end
end

-- The hour's events in their turn, { { key, wait } }, the soonest first (wait: in
-- so many seconds), from the Eventos window's list; nil until the server sent it.
-- (that list is lost at each logout, the turn is not: who comes back into the room
-- finds the shader he left, and no second one is made for him)
local seen, seenAt
local function openings()
    local events = modules.game_minigame and modules.game_minigame.openings and modules.game_minigame.openings()
    if events then
        seen, seenAt = events, os.time()
    end
    local list = {}
    for _, event in ipairs(seen or {}) do
        if HorizonMap.portal(event.key) then
            list[#list + 1] = { key = event.key, wait = (event.wait - (os.time() - seenAt)) % (HOUR * #seen) }
        end
    end
    table.sort(list, function(a, b) return a.wait < b.wait end)
    return #list > 0 and list or nil
end

-- What the shader has to know, and a name for it. It counts the time by itself
-- from there on (u_Time begins as it is made): the ring round the portal that
-- opens next closes as the hour goes, and at the hour it goes on to the next one.
function HorizonMap.define()
    local portals, stands, turns = {}, {}, {}
    for _, portal in ipairs(PORTALS) do
        portals[#portals + 1] = string.format('P(%d.0, %d.0, %d.0, %d.0)', portal.at[1], portal.at[2], portal.cell[1], portal.cell[2])
    end
    for place, both in ipairs(STANDS) do
        for _, at in ipairs(both) do
            stands[#stands + 1] = string.format('S(%d.0, %d.0, %d.0)', at[1], at[2], place)
        end
    end
    local text = string.format('#define ARRIVAL vec2(%d.0, %d.0)\n#define HOME vec2(%.2f, %.2f)\n#define FOLLOWS %.2f\n#define PORTALS %s\n#define STANDS %s\n',
        ARRIVAL[1], ARRIVAL[2], HOME[1], HOME[2], FOLLOWS, table.concat(portals, ' '), table.concat(stands, ' '))
    local next_ = openings()
    if not next_ then
        return text, ''
    end
    for index, event in ipairs(next_) do
        local at = HorizonMap.portal(event.key)
        turns[index] = string.format('T(%d.0, %d.0, %d.0)', index - 1, at.x - HorizonMap.x, at.y - HorizonMap.y)
    end
    text = text .. string.format('#define GONE %.1f\n#define COUNT %d.0\n#define TURNS %s\n', (HOUR - next_[1].wait) % HOUR, #turns, table.concat(turns, ' '))
    return text, ' hours'
end
