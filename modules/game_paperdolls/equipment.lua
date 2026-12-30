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
    changes; the client asks about the players it starts to see, and about
    the npcs in the body: they may stand for a player (the podiums of the
    hunts' square):
        ?<creature id>,<creature id>,...

    And, for the same layers, what each looks like by its bonuses:
        m<creature id>:<layer>=<theme><second>,...
    two digits 0-9, the THEME and SECOND of game_shaders' rarity_doll.frag:
    the theme of the item's best bonus and of the next one. A server that
    does not send it: the theme goes by the element (ELEMENT_THEMES).

    The player himself may choose the items' own colours, without the
    rarity's (the outfit window's "Original colours"): the server then sends
    the others no "r" nor "m" entry of his, and to him one more:
        p<creature id>:<1 or 0>
    "p?" asks for it (a server that knows it answers), "p1" and "p0" choose.

    This client draws the layer in the material of that grade and theme
    (game_shaders' rarityDollShader, for the kind of layer it is:
    equipment_shades.lua). A material is made the first time it is worn: the
    piece shows plain for the moment that takes (waiting, below).

    A figure wearing Mythicus pieces stands on a thin seal in the colours of
    the theme most of them have; one in SEAL_LEGENDARY or more Legendary
    pieces and no Mythicus, on a gold one. A second ring from SEAL_FULL pieces
    on. One still picture under the figure, set when what he wears changes,
    nothing done per frame.
]]

EquipmentDolls = EquipmentDolls or {}
EquipmentDolls.OPCODE = 153
EquipmentDolls.BASE = 3200
-- every layer: its outfit, its name, the order it is drawn in (the legs first, the boots over them, the armour,
-- the helmet, a shield and a weapon last) and the ways it is drawn behind the body (behind = { 1, 2 }, on a mount behindMounted if it is there). The table is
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
local plain = {} -- the player's id -> true: he chose the items' own colours; false: he did not; nil: not told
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
        end
        -- on a mount a bow is held another way
        for _, way in ipairs(layer.behindMounted or layer.behind) do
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

-- Equipment variants share their original material profile unless measured separately.
for _, layer in ipairs(EquipmentDolls.LAYERS) do
    if layer.sourceLook and not shades[layer.look] then
        shades[layer.look] = shades[layer.sourceLook]
    end
end

-- the seal under a figure in rare pieces, centred under the feet (AURA_FEET: sprite px from the tile's top left
-- corner, as the rare monsters' auras of game_attachedeffects are placed), under the figure, in the map only: a
-- picture for each theme (0-9 as in rarity_doll.frag, "gold") and size, made by tools/spriter/paperdoll_auras.py
local SEAL_LEGENDARY, SEAL_FULL = 3, 4
local SEAL_SIDE = 44 -- the pictures' width and height, sprite px
local SEAL_THEMES = { 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 'gold' }
-- AURA_FEET, measured on the body's joints (tools/spriter/tibia-body.json, look 3200 fitted to them; frame px - 40,
-- the 32 of a 64 px frame plus its displacement 8): the middle of both ankles and toes, standing, is N (17.9, 20.6),
-- E (21.1, 17.3), S (17.5, 21.0), W (21.2, 17.6); the mean of the 8 walking phases is within 2.3 px of these.
-- The engine turns only a thing's attached effect with its creature (Thing::setAttachedEffectDirection), so an image
-- keeps the North offset and setDirOffset cannot follow the way faced: one point serves the four, the one nearest
-- to all of them (at most 2.7 px off standing, 2.2 px off the walking means). { 16, 25 }, measured on South
-- only, left the pool 4 px low facing N/S and 5 px left and 7.5 px low facing E/W (the owner, 2026-12-02: "torta").
local AURA_FEET = { 19, 19 }
local seals = {} -- "<theme>_<size>" -> its attached-effect id
for index, theme in ipairs(SEAL_THEMES) do
    for size = 1, 2 do
        -- an attached-effect id nothing else registers (game_voice and game_reveal have 65021-65037, the
        -- modules' sets 1-5599); a module reload finds it still registered
        local key, id = theme .. '_' .. size, 65100 + 2 * index + size
        g_attachedEffects.remove(id)
        if g_attachedEffects.registerByImage(id, 'Paper Doll Seal ' .. key, '/game_paperdolls/images/seal_' .. key, false) then
            seals[key] = id
        end
    end
end

-- the seal `key` under the creature, nil for none
local function setSeal(creature, key)
    local wanted = key and seals[key]
    for _, id in pairs(seals) do
        if id ~= wanted and creature:getAttachedEffectById(id) then
            creature:detachEffectById(id)
        end
    end
    if not wanted or creature:getAttachedEffectById(wanted) then
        return
    end
    local effect = g_attachedEffects.getById(wanted)
    if not effect then
        return
    end
    effect:setPermanent(true) -- the server's creature updates take off only its own (temporary) effects
    effect:setOnTop(false)
    effect:setCanDrawOnUI(false)
    effect:setSize({ width = SEAL_SIDE, height = SEAL_SIDE })
    effect:setOffset(SEAL_SIDE / 2 - AURA_FEET[1], SEAL_SIDE / 2 - AURA_FEET[2])
    effect:setOpacity(0.9)
    creature:attachEffect(effect)
end

-- which seal the pieces worn give: `mythic` the theme of each Mythicus piece (the armour's first), `legendary` how
-- many Legendary ones
local function sealOf(mythic, legendary)
    if #mythic == 0 then
        return legendary >= SEAL_LEGENDARY and 'gold_' .. (legendary >= SEAL_FULL and 2 or 1) or nil
    end
    local count, best = {}, mythic[1]
    for _, theme in ipairs(mythic) do
        count[theme] = (count[theme] or 0) + 1
    end
    for _, theme in ipairs(mythic) do
        if count[theme] > count[best] then
            best = theme
        end
    end
    return best .. '_' .. (#mythic >= SEAL_FULL and 2 or 1)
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

-- the theme of a piece and of its trims
local function themeOf(element, themes)
    if themes then
        return themes[1], themes[2]
    end
    return ELEMENT_THEMES[element] or 1, 0
end

-- the shader a layer is drawn with ('' for none), and whether it is there already
local function shaderOf(look, grade, element, themes)
    local shaders = modules.game_shaders
    if not shaders or not shaders.rarityDollShader then
        return '', true
    end
    local name, ready
    if grade == UNIQUE_GRADE then
        -- a unique item: its own shader, the quieter one made for a figure
        name, ready = shaders.uniqueDollShader(element)
    else
        local theme, second = themeOf(element, themes)
        name, ready = shaders.rarityDollShader(grade, theme, second, shades[look])
    end
    if not name then
        return '', true
    end
    return ready and name or '', ready
end

local apply
local waiting, waitEvent = {}, nil -- creature id -> true: a material of his was still being made
local madeBefore = 0 -- game_shaders' count at the last look

local function applyWaiting()
    waitEvent = nil
    local made = modules.game_shaders and modules.game_shaders.dollShadersMade() or 0
    if made == madeBefore then
        waitEvent = scheduleEvent(applyWaiting, WAIT_DELAY)
        return
    end
    madeBefore = made
    local ids = waiting
    waiting = {}
    for id in pairs(ids) do
        local creature = g_map.getCreatureById(id)
        if creature then
            apply(creature)
        end
    end
end

-- a player, or an npc in the body: it stands for a player (`was`: the outfit it had, an npc may leave the body)
local function wears(creature, was)
    if not creature or not creature.isPlayer then
        return false
    end
    return creature:isPlayer() or creature:isNpc()
        and (creature:getOutfit().type == EquipmentDolls.BASE or was ~= nil and was.type == EquipmentDolls.BASE)
end

-- the creature's layers made what the server said, while its outfit is the body (only the layers it has and the
-- ones it should have are looked at: there are a thousand)
function apply(creature)
    local id = creature:getId()
    local wanted = worn[id] or {}
    local shaders, themes = not plain[id] and shaded[id] or {}, themed[id] or {}
    local body = creature:getOutfit().type == EquipmentDolls.BASE
    for _, paperdoll in ipairs(creature:getPaperdolls()) do
        local look = paperdoll:getId()
        if layers[look] and not (body and wanted[look]) then
            creature:detachPaperdollById(look)
        end
    end
    local mythic, legendary = {}, 0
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
                    table.insert(mythic, layers[look].priority == 3 and 1 or #mythic + 1, (themeOf(shade[2], themes[look])))
                elseif shade and shade[1] == 4 then
                    legendary = legendary + 1
                end
            end
        end
    end
    -- no such layer worn, or not the body: no seal (the outfit change takes it off here)
    setSeal(creature, sealOf(mythic, legendary))
end

-- What the player wears as layers, for a figure drawn in a window (the outfit window): as the server last said
-- while his outfit is the body; in any other outfit the server says nothing, and the items worn say it by name
-- (plain: the rarity's material comes from the server).
local WORN_SLOTS = { InventorySlotHead, InventorySlotBody, InventorySlotLeg, InventorySlotFeet, InventorySlotLeft,
    InventorySlotRight }
local lookOfName

-- Monk weapons occupy both hands. An outfit preview or a late equipment
-- update can still include the previous offhand in either slot order.
local function monkWeapon(look)
    return look and look >= 4324 and look <= 4354
end

local function layersWorn(player)
    if player:getOutfit().type == EquipmentDolls.BASE then
        return player:getPaperdolls()
    end
    if not lookOfName then
        lookOfName = {}
        for look, layer in pairs(layers) do
            if not layer.sourceLook then
                lookOfName[layer.name:lower()] = look
            end
        end
    end
    local looks, monk = {}, false
    for _, slot in ipairs(WORN_SLOTS) do
        local item = player:getInventoryItem(slot)
        local data = item and item:getMarketData()
        local look = item and EquipmentDolls.LOOK_BY_ITEM and EquipmentDolls.LOOK_BY_ITEM[item:getId()]
        look = look or (data and data.name and lookOfName[data.name:lower()])
        if look and layers[look] then
            looks[#looks + 1] = look
            monk = monk or monkWeapon(look)
        end
    end
    local list = {}
    for _, look in ipairs(looks) do
        if not monk or layers[look].priority ~= 5 then
            list[#list + 1] = g_paperdolls.getById(look)
        end
    end
    return list
end

-- a figure's layer in the colours asked for, whatever the player's own show now; false: its material is being made
local function shadeLayer(paperdoll, id, asPlain)
    local look = paperdoll:getId()
    local shade = not asPlain and shaded[id] and shaded[id][look]
    if not shade then
        paperdoll:setShader('')
        return true
    end
    local name, ready = shaderOf(look, shade[1], shade[2], themed[id] and themed[id][look])
    paperdoll:setShader(name)
    return ready
end

-- the figure `creature` of a window: with what the player wears when `body` (its outfit is the body), bare if not;
-- `asPlain`: in the items' own colours or the rarity's (nil: as he is seen now)
function EquipmentDolls.dress(creature, body, asPlain, tries)
    creature.dollDressed = (creature.dollDressed or 0) + 1
    for _, paperdoll in ipairs(creature:getPaperdolls()) do
        if layers[paperdoll:getId()] then
            creature:detachPaperdollById(paperdoll:getId())
        end
    end
    local player = body and g_game.getLocalPlayer()
    local made = true
    for _, paperdoll in ipairs(player and layersWorn(player) or {}) do
        if layers[paperdoll:getId()] and paperdoll:canDrawOnUI() then
            local copy = paperdoll:clone()
            if asPlain ~= nil then
                made = shadeLayer(copy, player:getId(), asPlain) and made
            end
            creature:attachPaperdoll(copy)
        end
    end
    tries = tries or 0
    if not made and tries < 30 then
        -- dressed again once the materials are there, unless it was dressed otherwise meanwhile
        local mine = creature.dollDressed
        scheduleEvent(function()
            if creature.dollDressed == mine then
                EquipmentDolls.dress(creature, body, asPlain, tries + 1)
            end
        end, 100)
    end
end

-- whether the player chose the items' own colours; nil while the server has not said (one that does not know it never does)
function EquipmentDolls.isPlain()
    local player = g_game.getLocalPlayer()
    return player and plain[player:getId()]
end

function EquipmentDolls.askPlain()
    controller:sendExtendedOpcode(EquipmentDolls.OPCODE, 'p?')
end

function EquipmentDolls.setPlain(on)
    controller:sendExtendedOpcode(EquipmentDolls.OPCODE, on and 'p1' or 'p0')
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
    if not wears(creature) then
        return
    end
    apply(creature)
    if creature:getOutfit().type == EquipmentDolls.BASE then
        ask(creature)
    end
end

local function onOutfitChange(creature, outfit, oldOutfit)
    if not wears(creature, oldOutfit) then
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
            local set, monk = {}, false
            for look in list:gmatch('%d+') do
                look = tonumber(look)
                if layers[look] then
                    set[look] = true
                    monk = monk or monkWeapon(look)
                end
            end
            if monk then
                for look in pairs(set) do
                    if layers[look].priority == 5 then
                        set[look] = nil
                    end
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
                else
                    id, list = entry:match('^p(%d+):([01])$')
                    id = tonumber(id)
                    if id then
                        plain[id] = list == '1'
                        told[id] = true
                        if modules.game_outfit and modules.game_outfit.updatePlainRow then
                            modules.game_outfit.updatePlainRow(true)
                        end
                    end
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
    worn, shaded, themed, toAsk, missing, waiting, plain = {}, {}, {}, {}, {}, {}, {}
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
