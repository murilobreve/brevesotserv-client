--[[
    Bosses drawn bigger than the monsters that share their look (Demodras
    beside a Dragon Lord). A creature's picture is at most 64x64, so the
    engine draws the boss scaled: Creature::draw keeps the bottom right
    corner of its picture's box where it is (the feet on its tile) and grows
    the rest up and to the left; mount, paper dolls, effects, name and bars
    go with it. A creature at size 1 costs nothing.

    The server says who is bigger and by how much (BossScale in
    data-otservbr-global/scripts/custom/boss_scale.lua of brevesotserv: the
    table of sizes is there), on extended opcode BossScale.OPCODE, as text:
        client -> server: ?<creature id>,<creature id>,...
            the monsters it starts to see, each id once a session
        server -> client: <creature id>:<percent>;...
            only the ones drawn at another size (150 = one and a half)
]]

BossScale = BossScale or {}
BossScale.OPCODE = 154

local ASK_DELAY = 150 -- ms: the monsters that come into view together are asked about at once
local ASK_MAX = 40 -- ids in one question
local ASKED_MAX = 20000 -- ids remembered as asked before the list starts again

controller = Controller:new()

local sizes = {} -- creature id -> its size, as the server said (bosses only)
local asked = {} -- creature id -> true once asked
local askedCount = 0
local toAsk = {}
local askEvent = nil

local function apply(creature, size)
    if creature:getScaleFactor() ~= size then
        creature:setScaleFactor(size, 0)
    end
end

local function askNow()
    askEvent = nil
    local ids = {}
    for id in pairs(toAsk) do
        ids[#ids + 1] = tostring(id)
        toAsk[id] = nil
        if #ids >= ASK_MAX then
            break
        end
    end
    if #ids > 0 then
        controller:sendExtendedOpcode(BossScale.OPCODE, '?' .. table.concat(ids, ','))
    end
    if next(toAsk) then
        askEvent = scheduleEvent(askNow, ASK_DELAY)
    end
end

-- a monster seen (again): its size at once when known, else the server asked once
local function onSeen(creature)
    if not creature:isMonster() then
        return
    end
    local id = creature:getId()
    local size = sizes[id]
    if size then
        apply(creature, size)
        return
    end
    if asked[id] then
        return
    end
    if askedCount >= ASKED_MAX then
        asked, askedCount = {}, 0
    end
    asked[id] = true
    askedCount = askedCount + 1
    toAsk[id] = true
    if not askEvent then
        askEvent = scheduleEvent(askNow, ASK_DELAY)
    end
end

local function onOpcode(protocol, opcode, buffer)
    for id, percent in buffer:gmatch('(%d+):(%d+)') do
        id, percent = tonumber(id), tonumber(percent)
        if percent >= 50 and percent <= 300 then
            local size = percent / 100
            sizes[id] = size
            local creature = g_map.getCreatureById(id)
            if creature then
                apply(creature, size)
            end
        end
    end
end

local function forget()
    sizes, asked, toAsk, askedCount = {}, {}, {}, 0
    if askEvent then
        removeEvent(askEvent)
        askEvent = nil
    end
end

controller:registerExtendedOpcode(BossScale.OPCODE, onOpcode)
controller:registerEvents(Creature, { onAppear = onSeen })

function controller:onGameEnd()
    forget()
end

-- a question scheduled when the module is reloaded or closed is not sent from a module that is gone
function controller:onTerminate()
    forget()
end
