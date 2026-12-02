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
    worn. A layer whose item is a rarity item has its shader in a second
    entry for the same creature, after its own:
        <creature id>=<layer>.<grade><element>,...
    two digits, rarity_item.frag's GRADE (1..5) and ELEMENT (0..7): the
    layer is drawn with the doll variant of the item's own shader
    (game_shaders, rarityDollShader). Older clients skip that entry (it is
    not "<id>:"), an older server never sends it: no shader, as before.
    It says it to everyone who sees a player whenever what he wears
    changes; the client asks about the players it starts to see:
        ?<creature id>,<creature id>,...

    A figure wearing Mythicus pieces stands in a soft pool of light (AURA),
    wider, brighter and with more light around it the more pieces: one
    still picture under the figure and a light source, set when what he
    wears changes, nothing done per frame.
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

local layers = {} -- outfit id -> its entry in LAYERS
local worn = {} -- creature id -> { [layer] = true }, as the server last said
local shades = {} -- creature id -> { [layer] = shader code (51: Mythicus, Igneus) }, as the server last said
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

-- the pool of light under a figure in Mythicus pieces: the forge window's soft glow, squashed flat on the floor,
-- centred under the feet (AURA_FEET: sprite px from the tile's top left corner, as the rare monsters' auras of
-- game_attachedeffects are placed), under the figure, in the map only
local AURA_ID = 65022 -- an attached-effect id nothing else registers (game_voice has 65021, the modules' sets 1-5599)
local AURA_IMAGE = '/game_raritybonus/images/forge/glow'
local AURA_FEET = { 16, 25 }
local AURA_LIGHT = 173 -- the 8-bit colour of a pale opal (4, 4, 5)
-- a module reload finds it still registered
g_attachedEffects.remove(AURA_ID)
local auraReady = g_attachedEffects.registerByImage(AURA_ID, 'Mythicus Paper Doll', AURA_IMAGE, true) ~= nil

-- the aura for `count` Mythicus pieces worn (0: none); each piece more makes it a little wider and brighter
local function setAura(creature, count)
    local effect = creature:getAttachedEffectById(AURA_ID)
    if count == 0 or not auraReady then
        if effect then
            creature:detachEffectById(AURA_ID)
        end
        return
    end
    local attach = effect == nil
    if attach then
        effect = g_attachedEffects.getById(AURA_ID)
        if not effect then
            return
        end
        effect:setPermanent(true) -- the server's creature updates take off only its own (temporary) effects
        effect:setOnTop(false)
        effect:setCanDrawOnUI(false)
    end
    local n = math.min(count, 6)
    local width, height = 40 + 5 * n, 16 + 2 * n
    effect:setSize({ width = width, height = height })
    effect:setOffset(math.floor(width / 2) - AURA_FEET[1], math.floor(height / 2) - AURA_FEET[2])
    effect:setOpacity(0.20 + 0.04 * n)
    effect:setLight({ color = AURA_LIGHT, intensity = 1 + math.ceil(n / 2) })
    if attach then
        creature:attachEffect(effect)
    end
end

-- the doll shader of a code the server sent, '' for none (game_shaders makes them)
local function shaderOf(code)
    local shaders = modules.game_shaders
    local name = code and shaders and shaders.rarityDollShader and
        shaders.rarityDollShader(math.floor(code / 10), code % 10)
    return name or ''
end

local function isPlayer(creature)
    return creature and creature.isPlayer and creature:isPlayer()
end

-- the creature's layers made what the server said, while its outfit is the body (only the layers it has and the
-- ones it should have are looked at: there are a thousand)
local function apply(creature)
    local wanted = worn[creature:getId()] or {}
    local shaded = shades[creature:getId()] or {}
    local body = creature:getOutfit().type == EquipmentDolls.BASE
    for _, paperdoll in ipairs(creature:getPaperdolls()) do
        local look = paperdoll:getId()
        if layers[look] and not (body and wanted[look]) then
            creature:detachPaperdollById(look)
        end
    end
    local mythic = 0
    if body then
        for look in pairs(wanted) do
            local paperdoll = not missing[look] and creature:getPaperdollById(look)
            if paperdoll == nil then
                paperdoll = g_paperdolls.getById(look)
                if paperdoll then
                    paperdoll = paperdoll:clone()
                    creature:attachPaperdoll(paperdoll)
                else
                    missing[look] = true
                end
            end
            if paperdoll then
                -- every time: the same layer may now be a rarer copy of the item, or a common one
                paperdoll:setShader(shaderOf(shaded[look]))
                if shaded[look] and math.floor(shaded[look] / 10) == 5 then
                    mythic = mythic + 1
                end
            end
        end
    end
    setAura(creature, mythic)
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
    local said, codes = {}, {}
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
            said[id] = true
        else
            -- the shaders of that creature's layers ("<id>=<layer>.<code>,..."); anything else is skipped, as an
            -- older client skips these
            id, list = entry:match('^(%d+)=([%d.,]*)$')
            id = tonumber(id)
            if id then
                local set = {}
                for look, code in list:gmatch('(%d+)%.(%d%d)') do
                    set[tonumber(look)] = tonumber(code)
                end
                codes[id] = set
                said[id] = true
            end
        end
    end
    -- a creature's layers said without shaders have none (an older server never sends them)
    for id in pairs(said) do
        shades[id] = codes[id]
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
    worn, shades, toAsk, missing = {}, {}, {}, {}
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
