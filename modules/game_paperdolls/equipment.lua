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
    grade 1-5 and element 0-8 as SHADER_GRADES and SHADER_ELEMENTS below: the
    item of that creature's layer has "Rarity - <Grade>[ - <Element>]"
    (game_shaders). A player's entry with no "r" entry after it has none. The
    clients before this read only ^(%d+):([%d,]*)$ and skip the "r" entries.
    It says it to everyone who sees a player whenever what he wears
    changes; the client asks about the players it starts to see:
        ?<creature id>,<creature id>,...

    And, for the same layers, what each looks like by its bonuses:
        m<creature id>:<layer>=<theme><second>,...
    two digits 0-9, the THEME and SECOND of game_shaders' rarity_doll.frag:
    the theme of the item's best bonus and of the next one. A server that
    does not send it: the theme goes by the element (ELEMENT_THEMES).

    This client draws the layer in the material of that grade and theme
    (game_shaders' rarityDollShader, for the kind of layer it is:
    equipment_shades.lua). A material is made the first time it is worn: the
    piece shows plain for the moment that takes (waiting, below).

    A figure wearing Mythicus pieces stands in a soft pool of opal light
    (AURAS), wider and brighter the more pieces; with Legendary pieces and no
    Mythicus, a quieter warm one: one still picture under the figure,
    set when what he wears changes, nothing done per frame. No light source:
    an attached effect's light is centred on the tile's corner, not on him.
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
local WAIT_DELAY = 60 -- ms between two looks at whether a material being made is there

-- the shaders the "r" entries name: game_shaders' rarity item shaders (element 0 is the plain grade one)
local SHADER_GRADES = { 'Uncommon', 'Rare', 'Epic', 'Legendary', 'Mythic' }
local SHADER_ELEMENTS = { 'None', 'Igneus', 'Terrenus', 'Fulmineus', 'Glacialis', 'Sacer', 'Mortifer', 'Corporalis' }

local layers = {} -- outfit id -> its entry in LAYERS
local shades = {} -- outfit id -> its row in SHADES: what the material's shader needs to know about the layer
local worn = {} -- creature id -> { [layer] = true }, as the server last said
local shaded = {} -- creature id -> { [layer] = { grade, element } of its "r" entry }, as the server last said
local themed = {} -- creature id -> { [layer] = { theme, second } of its "m" entry }, as the server last said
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

-- { main colour classes, low, high, gain, skin, "3201,3205-3210" }: the layers of each kind
for _, shade in ipairs(EquipmentDolls.SHADES or {}) do
    for first, last in shade[6]:gmatch('(%d+)%-?(%d*)') do
        for look = tonumber(first), tonumber(last) or tonumber(first) do
            shades[look] = shade
        end
    end
end

-- the pool of light under a figure in rare pieces, centred under the feet (AURA_FEET: sprite px from the tile's top
-- left corner, as the rare monsters' auras of game_attachedeffects are placed), under the figure, in the map only.
-- Mythicus pieces: an opal pool (a pale core, a ring of opal fire); with none of those, Legendary pieces: a quieter
-- warm one. Each picture is images/aura_*.png, made for this; the client squashes it flat on the floor.
local AURAS = {
    mythic = { id = 65022, image = '/game_paperdolls/images/aura_mythic', name = 'Mythicus Paper Doll' },
    legendary = { id = 65023, image = '/game_paperdolls/images/aura_legendary', name = 'Legendary Paper Doll' },
}
-- AURA_FEET, measured on the body's joints (tools/spriter/tibia-body.json, look 3200 fitted to them; frame px - 40,
-- the 32 of a 64 px frame plus its displacement 8): the middle of both ankles and toes, standing, is N (17.9, 20.6),
-- E (21.1, 17.3), S (17.5, 21.0), W (21.2, 17.6); the mean of the 8 walking phases is within 2.3 px of these.
-- The engine turns only a thing's attached effect with its creature (Thing::setAttachedEffectDirection), so an image
-- keeps the North offset and setDirOffset cannot follow the way faced: one point serves the four, the one nearest
-- to all of them (at most 2.7 px off standing, 2.2 px off the walking means). { 16, 25 }, measured on South
-- only, left the pool 4 px low facing N/S and 5 px left and 7.5 px low facing E/W (the owner, 2026-12-02: "torta").
local AURA_FEET = { 19, 19 }
for _, aura in pairs(AURAS) do
    -- an attached-effect id nothing else registers (game_voice has 65021, the modules' sets 1-5599); a module
    -- reload finds it still registered
    g_attachedEffects.remove(aura.id)
    aura.ready = g_attachedEffects.registerByImage(aura.id, aura.name, aura.image, true) ~= nil
end

-- its size and opacity for `n` pieces (1..6): each piece more makes it a little wider and brighter; 6% smaller
-- and 14% fainter than on 2026-12-02 (the owner's "medio")
local function auraLook(kind, n)
    local width, height, opacity
    if kind == 'mythic' then
        width, height, opacity = 38 + 4 * n, 14 + 2 * n, 0.65 + 0.06 * n
    else
        width, height, opacity = 34 + 2 * n, 12 + n, 0.30 + 0.04 * n
    end
    return math.floor(width * 0.94 + 0.5), math.floor(height * 0.94 + 0.5), opacity * 0.86
end

-- the aura for `mythic` Mythicus and `legendary` Legendary pieces worn (none: no aura)
local function setAura(creature, mythic, legendary)
    local kind = (mythic > 0 and 'mythic') or (legendary > 0 and 'legendary') or nil
    for other, aura in pairs(AURAS) do
        if other ~= kind and creature:getAttachedEffectById(aura.id) then
            creature:detachEffectById(aura.id)
        end
    end
    local aura = kind and AURAS[kind]
    if not aura or not aura.ready then
        return
    end
    local effect = creature:getAttachedEffectById(aura.id)
    local attach = effect == nil
    if attach then
        effect = g_attachedEffects.getById(aura.id)
        if not effect then
            return
        end
        effect:setPermanent(true) -- the server's creature updates take off only its own (temporary) effects
        effect:setOnTop(false)
        effect:setCanDrawOnUI(false)
    end
    local width, height, opacity = auraLook(kind, math.min(kind == 'mythic' and mythic or legendary, 6))
    effect:setSize({ width = width, height = height })
    effect:setOffset(math.floor(width / 2) - AURA_FEET[1], math.floor(height / 2) - AURA_FEET[2])
    effect:setOpacity(opacity)
    if attach then
        creature:attachEffect(effect)
    end
end

-- A unique item in an "r" entry: five digits, a 9 and a number of four worked out from its key, the same sum as
-- the server's PaperdollEquipment.uniqueCode. UNIQUE_GRADE stands where a grade goes in `shaded`, and the key
-- where the element goes.
local UNIQUE_GRADE = 9
local uniqueKeys

local function uniqueKeyOf(code)
    if not uniqueKeys then
        uniqueKeys = {}
        for _, look in ipairs(UniqueItems and UniqueItems.list or {}) do
            local sum = 0
            for i = 1, #look.key do
                sum = (sum * 31 + look.key:byte(i)) % 9973
            end
            uniqueKeys[string.format('9%04d', sum)] = look.key
        end
    end
    return uniqueKeys[code]
end

-- "<grade><element>" of an "r" entry -> grade, element, nil when this client does not know them
local function codeOf(code)
    if #code == 5 then
        local key = uniqueKeyOf(code)
        if key then
            return UNIQUE_GRADE, key
        end
        return nil
    end
    local grade, element = code:match('^(%d)(%d)$')
    grade, element = tonumber(grade or 0), tonumber(element or -1)
    if not SHADER_GRADES[grade] or element < 0 or element > #SHADER_ELEMENTS then
        return nil
    end
    return grade, element
end

-- the theme of an item whose "m" entry did not come, by its element (0 none, 1 None, 2 Igneus ...)
local ELEMENT_THEMES = { [0] = 1, 1, 3, 8, 9, 5, 4, 7, 4 }

-- the shader a layer is drawn with ('' for none), and whether it is there already
local function shaderOf(look, grade, element, themes)
    if grade == UNIQUE_GRADE then
        -- a unique item: its own shader, the quieter one made for a figure
        return UniqueItems and UniqueItems.shader(element, true) or '', true
    end
    local shaders = modules.game_shaders
    if not shaders or not shaders.rarityDollShader then
        return '', true
    end
    local theme, second = ELEMENT_THEMES[element] or 1, 0
    if themes then
        theme, second = themes[1], themes[2]
    end
    local name, ready = shaders.rarityDollShader(grade, theme, second, shades[look])
    if not name then
        return '', true
    end
    return ready and name or '', ready
end

local apply
local waiting, waitEvent = {}, nil -- creature id -> true: a material of his was still being made

local function applyWaiting()
    waitEvent = nil
    local ids = waiting
    waiting = {}
    for id in pairs(ids) do
        local creature = g_map.getCreatureById(id)
        if creature then
            apply(creature)
        end
    end
end

local function isPlayer(creature)
    return creature and creature.isPlayer and creature:isPlayer()
end

-- the creature's layers made what the server said, while its outfit is the body (only the layers it has and the
-- ones it should have are looked at: there are a thousand)
function apply(creature)
    local id = creature:getId()
    local wanted = worn[id] or {}
    local shaders, themes = shaded[id] or {}, themed[id] or {}
    local body = creature:getOutfit().type == EquipmentDolls.BASE
    for _, paperdoll in ipairs(creature:getPaperdolls()) do
        local look = paperdoll:getId()
        if layers[look] and not (body and wanted[look]) then
            creature:detachPaperdollById(look)
        end
    end
    local mythic, legendary = 0, 0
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
                local shade = shaders[look]
                local name, ready = '', true
                if shade then
                    name, ready = shaderOf(look, shade[1], shade[2], themes[look])
                end
                paperdoll:setShader(name)
                if not ready then
                    waiting[id] = true
                    waitEvent = waitEvent or scheduleEvent(applyWaiting, WAIT_DELAY)
                end
                if shade and shade[1] == 5 then
                    mythic = mythic + 1
                elseif shade and shade[1] == 4 then
                    legendary = legendary + 1
                end
            end
        end
    end
    -- no shaded layer worn, or not the body: no aura (the outfit change takes it off here)
    setAura(creature, mythic, legendary)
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
            themed[id] = nil
            told[id] = true
        else
            id, list = entry:match('^r(%d+):([%d,=]*)$')
            id = tonumber(id)
            if id then
                local set = {}
                for look, code in list:gmatch('(%d+)=(%d+)') do
                    look = tonumber(look)
                    local grade, element = codeOf(code)
                    if layers[look] and grade then
                        set[look] = { grade, element }
                    end
                end
                shaded[id] = next(set) and set or nil
                told[id] = true
            else
                id, list = entry:match('^m(%d+):([%d,=]*)$')
                id = tonumber(id)
                if id then
                    local set = {}
                    for look, theme, second in list:gmatch('(%d+)=(%d)(%d)') do
                        set[tonumber(look)] = { tonumber(theme), tonumber(second) }
                    end
                    themed[id] = set
                    told[id] = true
                end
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
    worn, shaded, themed, toAsk, missing, waiting = {}, {}, {}, {}, {}, {}
    if waitEvent then
        removeEvent(waitEvent)
        waitEvent = nil
    end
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
