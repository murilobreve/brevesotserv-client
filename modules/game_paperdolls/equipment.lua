--[[
    Equipment on the character, a prototype: a player whose outfit is the
    body with nothing on (EquipmentDolls.BASE) shows what he wears as paper
    dolls, one layer per item, each drawn in the body's own frame (the same
    way, the same walking phase, mounted or not). The body and the layers
    are made by tools/spriter/paperdoll_all.py (paperdoll.py for the engine),
    in data/things/custom; the table of layers is equipment_layers.lua.

    A layer is an outfit whose pictures are in its first addon's place and
    is registered with onlyAddon and addon 1: the client draws it from
    there once, on foot and mounted (the outfit's own place, drawn without
    onlyAddon, would be drawn twice and mounted both standing and seated).

    The server (data-otservbr-global/scripts/paperdoll/equipment.lua in
    brevesotserv) says which layers each player wears, on extended opcode
    EquipmentDolls.OPCODE, as text:
        <creature id>:<layer>,<layer>,...;<creature id>:...
    a layer being its outfit's id, nothing after the colon when nothing is
    worn. When the item of a layer has a rarity shader (its inventory icon's),
    the player's entry is followed by one more:
        r<creature id>:<layer>=<grade><element>,...
    grade 1-5 and element 0-8 as SHADER_GRADES and SHADER_ELEMENTS below; the
    layer of that creature is drawn with "Rarity - <Grade>[ - <Element>]"
    (game_shaders). A player's entry with no "r" entry after it has none. The
    clients before this read only ^(%d+):([%d,]*)$ and skip the "r" entries.
    It says it to everyone who sees a player whenever what he wears
    changes; the client asks about the players it starts to see:
        ?<creature id>,<creature id>,...
]]

EquipmentDolls = EquipmentDolls or {}
EquipmentDolls.OPCODE = 153
EquipmentDolls.BASE = 3200
-- every layer: its outfit, its name, the order it is drawn in (the legs first, the boots over them, the armour,
-- the helmet, a shield and a weapon last) and the ways it is drawn behind the body (behind = { 1, 2 }). The table is
-- written by tools/spriter/paperdoll_all.py into equipment_layers.lua, loaded before this file.
EquipmentDolls.LAYERS = EquipmentDolls.LAYERS or {}

local ASK_DELAY = 150 -- ms: the players that come into view together are asked about at once
local ASK_MAX = 40 -- ids in one question

-- the shaders the "r" entries name: game_shaders' rarity item shaders (element 0 is the plain grade one)
local SHADER_GRADES = { 'Uncommon', 'Rare', 'Epic', 'Legendary', 'Mythic' }
local SHADER_ELEMENTS = { 'None', 'Igneus', 'Terrenus', 'Fulmineus', 'Glacialis', 'Sacer', 'Mortifer', 'Corporalis' }

local layers = {} -- outfit id -> its entry in LAYERS
local worn = {} -- creature id -> { [layer] = true }, as the server last said
local shaded = {} -- creature id -> { [layer] = shader name }, as the server last said
local missing = {} -- layers this client's things do not have (an older pack): looked for once, not on every change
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
    if layer.behind then
        -- the ways the layer is drawn behind the body (a weapon on the back facing east or south): an offset of
        -- 0, 0 and onTop false (lib.lua reads a lone false as no offset at all); a shield on the arm or a wand in
        -- the hand is on top everywhere, the body in front of it already cut out of its pictures
        config.dirOffset, config.mountDirOffset = {}, {}
        for _, way in ipairs(layer.behind) do
            config.dirOffset[way] = { 0, 0, false }
            config.mountDirOffset[way] = { 0, 0, false }
        end
    end
    PaperdollManager.register(layer.look, layer.name, layer.look, config)
end

local function isPlayer(creature)
    return creature and creature.isPlayer and creature:isPlayer()
end

-- the creature's layers made what the server said, while its outfit is the body (only the layers it has and the
-- ones it should have are looked at: there are a thousand)
local function apply(creature)
    local id = creature:getId()
    local wanted = worn[id] or {}
    local shaders = shaded[id] or {}
    local body = creature:getOutfit().type == EquipmentDolls.BASE
    for _, paperdoll in ipairs(creature:getPaperdolls()) do
        local look = paperdoll:getId()
        if layers[look] and not (body and wanted[look]) then
            creature:detachPaperdollById(look)
        end
    end
    if body then
        for look in pairs(wanted) do
            local paperdoll = not missing[look] and creature:getPaperdollById(look)
            if paperdoll == nil then
                local registered = g_paperdolls.getById(look)
                if registered then
                    -- this creature's own copy (Paperdoll::clone): a shader set on it is drawn on this creature only
                    paperdoll = registered:clone()
                    creature:attachPaperdoll(paperdoll)
                else
                    missing[look] = true
                end
            end
            if paperdoll then
                -- set on every apply, "" taking it off (g_shaders has no shader of that name): an item that lost its
                -- grade, or was swapped for a plain one, is drawn plain again
                paperdoll:setShader(shaders[look] or '')
            end
        end
    end
end

-- "<grade><element>" of an "r" entry -> the shader's name, nil when this client does not know it
local function shaderName(code)
    local grade, element = code:match('^(%d)(%d)$')
    grade = SHADER_GRADES[tonumber(grade or 0)]
    element = tonumber(element or -1)
    if not grade or element < 0 or element > #SHADER_ELEMENTS then
        return nil
    end
    local name = 'Rarity - ' .. grade
    if element > 0 then
        name = name .. ' - ' .. SHADER_ELEMENTS[element]
    end
    return name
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
    -- the whole message first: a player's "r" entry comes after his layers, and he is drawn once
    local told = {}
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
            shaded[id] = nil
            told[id] = true
        else
            id, list = entry:match('^r(%d+):([%d,=]*)$')
            id = tonumber(id)
            if id then
                local set = {}
                for look, code in list:gmatch('(%d+)=(%d+)') do
                    look = tonumber(look)
                    local name = layers[look] and shaderName(code)
                    if name then
                        set[look] = name
                    end
                end
                shaded[id] = next(set) and set or nil
                told[id] = true
            end
        end
    end
    for id in pairs(told) do
        local creature = g_map.getCreatureById(id)
        if creature then
            apply(creature)
        end
    end
end

controller:registerExtendedOpcode(EquipmentDolls.OPCODE, onOpcode)
controller:registerEvents(Creature, { onAppear = onSeen, onOutfitChange = onOutfitChange })
controller:registerEvents(LocalPlayer, { onAppear = onSeen, onOutfitChange = onOutfitChange })

local function forget()
    worn, shaded, toAsk, missing = {}, {}, {}, {}
    if askEvent then
        removeEvent(askEvent)
        askEvent = nil
    end
end

local gameEnd = controller.onGameEnd
function controller:onGameEnd()
    if gameEnd then
        gameEnd(self)
    end
    forget()
end

-- a question scheduled when the module is reloaded or closed is not sent from a module that is gone
local terminate = controller.onTerminate
function controller:onTerminate()
    forget()
    if terminate then
        terminate(self)
    end
end
