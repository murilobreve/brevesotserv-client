--[[
    Equipment on the character, a prototype: a player whose outfit is the
    body with nothing on (EquipmentDolls.BASE) shows what he wears as paper
    dolls, one layer per item, each drawn in the body's own frame (the same
    way, the same walking phase, mounted or not). The body and the layers
    are made by tools/spriter/paperdoll.py, in data/things/custom.

    A layer is an outfit whose pictures are in its first addon's place and
    is registered with onlyAddon and addon 1: the client draws it from
    there once, on foot and mounted (the outfit's own place, drawn without
    onlyAddon, would be drawn twice and mounted both standing and seated).

    The server (data-otservbr-global/scripts/paperdoll/equipment.lua in
    brevesotserv) says which layers each player wears, on extended opcode
    EquipmentDolls.OPCODE, as text:
        <creature id>:<layer>,<layer>,...;<creature id>:...
    a layer being its outfit's id, nothing after the colon when nothing is
    worn. It says it to everyone who sees a player whenever what he wears
    changes; the client asks about the players it starts to see:
        ?<creature id>,<creature id>,...
]]

EquipmentDolls = {
    OPCODE = 153,
    BASE = 3200,
    -- every layer: its outfit, its name and the order it is drawn in (the
    -- legs first, the boots over them, the armour, the helmet, the weapon
    -- carried on the back last)
    LAYERS = {
        { look = 3201, name = 'leather helmet', priority = 4 },
        { look = 3202, name = 'leather armor', priority = 3 },
        { look = 3203, name = 'leather legs', priority = 1 },
        { look = 3204, name = 'leather boots', priority = 2 },
        { look = 3205, name = 'steel helmet', priority = 4 },
        { look = 3206, name = 'plate armor', priority = 3 },
        { look = 3207, name = 'plate legs', priority = 1 },
        { look = 3208, name = 'steel boots', priority = 2 },
        { look = 3209, name = 'demon helmet', priority = 4 },
        { look = 3210, name = 'demon armor', priority = 3 },
        { look = 3211, name = 'demon legs', priority = 1 },
        { look = 3212, name = 'dragon scale mail', priority = 3 },
        { look = 3213, name = 'giant sword', priority = 5, back = true },
    },
}

local ASK_DELAY = 150 -- ms: the players that come into view together are asked about at once
local ASK_MAX = 40 -- ids in one question

local layers = {} -- outfit id -> its entry in LAYERS
local worn = {} -- creature id -> { [layer] = true }, as the server last said
local toAsk = {}
local askEvent = nil

for _, layer in ipairs(EquipmentDolls.LAYERS) do
    layers[layer.look] = layer
    local config = {
        priority = layer.priority,
        onlyAddon = true,
        addon = 1,
        useMountPattern = true,
    }
    if layer.back then
        -- a weapon on the back: behind the body when the figure faces east or south (an offset of 0, 0
        -- and onTop false: lib.lua reads a lone false as no offset at all)
        config.dirOffset = { [East] = { 0, 0, false }, [South] = { 0, 0, false } }
        config.mountDirOffset = { [East] = { 0, 0, false }, [South] = { 0, 0, false } }
    end
    PaperdollManager.register(layer.look, layer.name, layer.look, config)
end

local function isPlayer(creature)
    return creature and creature.isPlayer and creature:isPlayer()
end

-- the creature's layers made what the server said, while its outfit is the body
local function apply(creature)
    local wanted = worn[creature:getId()] or {}
    local body = creature:getOutfit().type == EquipmentDolls.BASE
    for look in pairs(layers) do
        local has = creature:getPaperdollById(look) ~= nil
        local want = body and wanted[look] or false
        if want and not has then
            local paperdoll = g_paperdolls.getById(look)
            if paperdoll then
                creature:attachPaperdoll(paperdoll:clone())
            end
        elseif has and not want then
            creature:detachPaperdollById(look)
        end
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
        controller:sendExtendedOpcode(EquipmentDolls.OPCODE, '?' .. table.concat(ids, ','))
    end
    if next(toAsk) then
        askEvent = scheduleEvent(askNow, ASK_DELAY)
    end
end

local function ask(creature)
    toAsk[creature:getId()] = true
    if not askEvent then
        askEvent = scheduleEvent(askNow, ASK_DELAY)
    end
end

-- a player seen (again): his layers as last known at once, and the server asked what he wears now
local function onSeen(creature)
    if not isPlayer(creature) then
        return
    end
    apply(creature)
    if creature:getOutfit().type == EquipmentDolls.BASE then
        ask(creature)
    end
end

local function onOutfitChange(creature, outfit, oldOutfit)
    if not isPlayer(creature) then
        return
    end
    apply(creature)
    if outfit.type == EquipmentDolls.BASE and (not oldOutfit or oldOutfit.type ~= EquipmentDolls.BASE) then
        ask(creature)
    end
end

local function onOpcode(protocol, opcode, buffer)
    for entry in buffer:gmatch('[^;]+') do
        local id, list = entry:match('^(%d+):([%d,]*)$')
        id = tonumber(id)
        if id then
            local set = {}
            for look in list:gmatch('%d+') do
                look = tonumber(look)
                if layers[look] then
                    set[look] = true
                end
            end
            worn[id] = set
            local creature = g_map.getCreatureById(id)
            if creature then
                apply(creature)
            end
        end
    end
end

controller:registerExtendedOpcode(EquipmentDolls.OPCODE, onOpcode)
controller:registerEvents(Creature, { onAppear = onSeen, onOutfitChange = onOutfitChange })
controller:registerEvents(LocalPlayer, { onAppear = onSeen, onOutfitChange = onOutfitChange })

local gameEnd = controller.onGameEnd
function controller:onGameEnd()
    if gameEnd then
        gameEnd(self)
    end
    worn, toAsk = {}, {}
    if askEvent then
        removeEvent(askEvent)
        askEvent = nil
    end
end
