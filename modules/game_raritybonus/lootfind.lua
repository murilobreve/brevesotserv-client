-- A rare find on screen (art and motion: the design kit "Loot raro, o valor
-- do impossivel"). The server sends it (scripts/rarity/loot.lua):
--   drop      everyone who sees the corpse: a beam and a floor mark in the
--             grade's colour, and a gem over the corpse while the item lies in
--             it; the finder also sees the item fly to them when it went
--             straight into the backpack
--   dropgone  the item left the corpse (looted, or the corpse rotted away)
--   dropmove  someone dragged the corpse to the next tile: the gem goes along
--   find      the finder's card, lower right corner of the map (the finder's
--             party gets it too, "found by")
--   banner    a Mythicus or a unique find, at the top of everyone's map
-- Each grade grows in height, geometry and duration: Communis a quick glint,
-- Mythicus a find people remember.
--
-- A unique item (grade "unique": a named item with fixed bonuses and one
-- effect, five times rarer than a Mythicus; the server's
-- scripts/rarity/unique.lua) is not one more grade and has its own moment
-- (uniqueFrame): the air over the corpse tears open and flashes (rasgo), a
-- shock wave runs over the floor twice (onda), the beam rises taller than a
-- Mythicus and beats like a heart while it stands, the gem waits over the
-- corpse and the comet takes it to its finder. The finder's map darkens for
-- the moment the tear opens. Its card and its banner are its own too.

LOOT_GRADES = {
    uncommon = { folder = 'communis', name = 'Communis', rank = 1, color = '#63c08a', h = .72, g = .65, d = .80, ba = .48, ga = .35, gem = .27 },
    rare = { folder = 'rarus', name = 'Rarus', rank = 2, color = '#4f8fe8', h = 1.45, g = .95, d = 1.20, ba = .60, ga = .46, gem = .32 },
    epic = { folder = 'praeclarus', name = 'Praeclarus', rank = 3, color = '#af78ea', h = 2.15, g = 1.30, d = 1.70, ba = .68, ga = .53, gem = .37 },
    legendary = { folder = 'legendarius', name = 'Legendarius', rank = 4, color = '#e2a443', h = 2.95, g = 1.75, d = 2.25, ba = .76, ga = .62, gem = .43 },
    mythic = { folder = 'mythicus', name = 'Mythicus', rank = 5, color = '#e8e4ff', h = 3.85, g = 2.20, d = 3.10, ba = .84, ga = .70, gem = .49 },
    -- d: the whole moment (the beam stands about twice a Mythicus' time)
    unique = { folder = 'unicus', name = 'Unicus', rank = 6, color = '#ff6a2c', h = 4.75, g = 2.55, d = 6.4, ba = .92, ga = .76, gem = .56, unique = true },
}
-- the layers every grade has, and the unique's own (the tear, and the floor
-- wave twice: two effects on one picture, so the waves can overlap)
local LOOT_LAYERS = { chao = 1, feixe = 2, gema = 3, coleta = 4, rasgo = 5, onda = 6, onda2 = 7 }
local UNIQUE_LAYERS = { rasgo = true, onda = true, onda2 = true }
local LAYER_FILES = { onda2 = 'onda' }
local FLOOR_LAYERS = { chao = true, onda = true, onda2 = true }
local LOOT_EFFECT_BASE = 3100
local NUMERALS = { 'I', 'II', 'III', 'IV', 'V', 'VI' }
-- the beam's texture: 224 of its 256 px are the visible height, and its foot
-- sits 240 px down
local BEAM_SCALE = 256 / 224
-- the tear's texture: the crack runs from 18 to 238 px of its 256
local TEAR_FOOT = 238 / 256
-- the kit's sizes, drawn LOOT_SCALE times bigger on the game's screen
local LOOT_SCALE = 1.45
local CARD_SHOWS = 5.35
local BANNER_SHOWS = 5.7

-- the unique's moment, in seconds from the drop
local UNIQUE = {
    tearFlash = .12,  -- the tear at its brightest
    tearGone = 1.0,   -- ...and closed
    dim = .7,         -- the finder's map darkens this long
    dimDepth = .55,
    waves = { { at = .18, length = .85, size = 4.4, opacity = .95 }, { at = .62, length = 1.0, size = 5.2, opacity = .5 } },
    beamAt = .45,     -- the beam rises after the tear
    beatAt = 1.0,     -- the heart starts once it stands
    beat = 1.45,      -- two beats and a rest
    gemAt = .9,
    travelAt = 1500,  -- ms: the comet leaves once the moment has been seen
    travel = 850,
    card = .9,        -- the card comes in after the tear
    cardShows = 9.0,
}

local lootDrops = {}
local cards = {}
local bannerQueue = {}
local banner
-- one-off events of this file (a slot's glow, a demo's steps): out on logout
local pending = {}
-- the slots' glows on screen (a plain table: AGENTS.md, never weak keys)
local glows = {}

local function later(fn, delay)
    local event
    event = scheduleEvent(function()
        pending[event] = nil
        fn()
    end, delay)
    pending[event] = true
    return event
end

-- the fonts draw one glyph per byte (Latin-1); the server's JSON is UTF-8
local function latin1(text)
    return (tostring(text or ''):gsub('[\194\195][\128-\191]', function(pair)
        local a, b = pair:byte(1, 2)
        return string.char((a - 194) * 64 + b)
    end))
end

local function clamp01(x)
    return math.max(0, math.min(1, x))
end

local function smooth(x)
    x = clamp01(x)
    return x * x * (3 - 2 * x)
end

local function titleCase(text)
    return (tostring(text or ''):gsub("(%a)([%w']*)", function(first, rest)
        return first:upper() .. rest
    end))
end

local function lootEffectId(gradeKey, layer)
    return LOOT_EFFECT_BASE + LOOT_GRADES[gradeKey].rank * 10 + LOOT_LAYERS[layer]
end

-- the layers a grade has art for
local function gradeLayers(grade)
    local layers = {}
    for layer in pairs(LOOT_LAYERS) do
        if grade.unique or not UNIQUE_LAYERS[layer] then
            layers[#layers + 1] = layer
        end
    end
    return layers
end

-- the floor in the ground-border pass, under corpses and every creature; the
-- beam, the gem and the flight over them
function registerLootTextures()
    for gradeKey, grade in pairs(LOOT_GRADES) do
        for _, layer in ipairs(gradeLayers(grade)) do
            local id = lootEffectId(gradeKey, layer)
            local file = LAYER_FILES[layer] or layer
            local path = string.format('/game_raritybonus/images/loot/%s/loot_%s_%s', grade.folder, grade.folder, file)
            g_attachedEffects.remove(id)
            local effect = g_attachedEffects.registerByImage(id, 'Loot ' .. grade.folder .. ' ' .. layer, path, true)
            if effect then
                local floor = FLOOR_LAYERS[layer] == true
                effect:setPermanent(true)
                effect:setOnTop(not floor)
                effect:setDrawOrder(floor and 1 or 3)
            end
        end
    end
end

function unregisterLootTextures()
    for gradeKey, grade in pairs(LOOT_GRADES) do
        for _, layer in ipairs(gradeLayers(grade)) do
            g_attachedEffects.remove(lootEffectId(gradeKey, layer))
        end
    end
end

-- the client speaks Portuguese (the server's texts come in both)
local function isPortuguese()
    local locales = modules.client_locales
    local locale = locales and locales.getCurrentLocale and locales.getCurrentLocale()
    return locale ~= nil and locale.name == 'pt'
end

-- a unique's text in the client's language ({ pt = ..., en = ... } or a
-- plain string), in Latin-1
local function localText(value)
    if type(value) == 'table' then
        value = isPortuguese() and (value.pt or value.en) or (value.en or value.pt)
    end
    return latin1(value or '')
end

local function uniqueOf(data)
    return type(data.unique) == 'table' and data.unique or {}
end

-- the item as the backpack shows it: its shader (a unique's own, a grade's
-- "Rarity - <Grade> - <Theme>"; never "Rarity - Unique", which does not exist) and the
-- tooltip lines the rarity frame reads
local function lootItem(data)
    local item = Item.create(tonumber(data.clientId) or 0, 1)
    if not item then
        return nil
    end
    local elements = type(data.elements) == 'table' and data.elements or {}
    local tooltip
    local shader
    if data.grade == 'unique' then
        local unique = uniqueOf(data)
        -- as the server writes it: a Mythicus to every system that sorts by
        -- grade, and the "#unique:" line the client shows it by
        tooltip = type(unique.key) == 'string' and unique.key ~= '' and ('#rarity:mythic\n#unique:' .. unique.key) or '#rarity:unique'
        shader = type(unique.shader) == 'string' and unique.shader ~= '' and unique.shader or nil
    else
        tooltip = '#rarity:' .. tostring(data.grade)
        shader = type(data.shader) == 'string' and data.shader ~= '' and data.shader
            or ItemsDatabase.itemRarity[data.grade] and ('Rarity - ' .. titleCase(data.grade)) or nil
    end
    if #elements > 0 then
        tooltip = tooltip .. '\n#elements:' .. table.concat(elements, ',')
    end
    item:setTooltip(tooltip)
    if shader then
        item:setShader(shader)
    end
    return item
end

-- a sound for the tear (gamelib's MythosSound: the roulette's best result);
-- nothing may fail here, a sound file missing included
local function uniqueSound()
    if MythosSound and MythosSound.event then
        pcall(MythosSound.event, 'win', 1200)
    end
end

-- ---------------------------------------------------------------------------
-- on the map
-- ---------------------------------------------------------------------------

local function dropLootEffects(id)
    local entry = lootDrops[id]
    lootDrops[id] = nil
    if not entry then
        return
    end
    removeEvent(entry.event)
    if entry.dim then
        if not entry.dim:isDestroyed() then
            entry.dim:destroy()
        end
        entry.dim = nil
    end
    local tile = g_map.getTile(entry.pos)
    if tile then
        for _, effect in pairs(entry.effects) do
            tile:detachEffect(effect)
        end
    end
end

-- a texture of `size` tiles whose point (fx, fy) (fractions of the texture)
-- sits at (x, y), in 32 px units from the tile's corner (an attached effect is
-- drawn at the tile's corner minus its offset)
local function placeLootLayer(entry, tile, layer, size, opacity, x, y, fx, fy)
    local effect = entry.effects[layer]
    if not effect then
        effect = g_attachedEffects.getById(lootEffectId(entry.grade, layer))
        if not effect then
            return
        end
        entry.effects[layer] = effect
    end
    local side = math.max(1, math.floor(size * LOOT_SCALE * 32 + 0.5))
    effect:setSize({ width = side, height = side })
    effect:setOffset(math.floor(side * fx - x + 0.5), math.floor(side * fy - y + 0.5))
    effect:setOpacity(clamp01(opacity))
    if not tile:getAttachedEffectById(effect:getId()) then
        tile:attachEffect(effect)
    end
end

local function hideLootLayer(entry, layer)
    if entry.effects[layer] then
        entry.effects[layer]:setOpacity(0)
    end
end

-- the corpse's middle: a 2x2 corpse (a dragon's) is drawn up and left of its
-- tile
local function corpseShift(pos)
    local tile = g_map.getTile(pos)
    local corpse = tile and tile:getTopUseThing()
    if corpse and corpse:isItem() then
        local thingType = g_things.getThingType(corpse:getId(), ThingCategoryItem)
        if thingType then
            return (math.max(1, math.min(2, math.max(thingType:getWidth(), thingType:getHeight()))) - 1) * 16
        end
    end
    return 0
end

-- the unique's heart while its beam stands: two beats and a rest (0..1)
local function uniqueBeat(t)
    if t < UNIQUE.beatAt then
        return 0
    end
    local f = ((t - UNIQUE.beatAt) % UNIQUE.beat) / UNIQUE.beat
    local lub, dub = (f - .05) / .045, (f - .24) / .05
    return math.min(1, math.exp(-lub * lub) + .7 * math.exp(-dub * dub))
end

-- the finder's map goes dark while the tear opens: over the map only, and
-- never in the way of a click or a key
local function createDim()
    local interface = modules.game_interface
    local panel = interface and interface.getMapPanel and interface.getMapPanel()
    if not panel then
        return nil
    end
    local dim = g_ui.createWidget('LootFindDim', panel)
    dim:setOpacity(0)
    dim:raise()
    return dim
end

local function stepDim(entry, t)
    local dim = entry.dim
    if not dim then
        return
    end
    local d = t / UNIQUE.dim
    if d >= 1 or dim:isDestroyed() then
        if not dim:isDestroyed() then
            dim:destroy()
        end
        entry.dim = nil
        return
    end
    dim:setOpacity(UNIQUE.dimDepth * smooth(d / .16) * (1 - smooth((d - .5) / .5)))
end

-- one step of a unique's moment at time t (s); the comet is the grades'
local function uniqueFrame(entry, grade, tile, t)
    local s = entry.shift
    local cx, cy = 16 - s, 16 - s
    -- a corpse rising as a rare monster keeps its own floor
    local reviving = reviveActiveAt and reviveActiveAt(entry.key)
    -- the tear: from the corpse up, all at once; a flash, then it closes
    if t < UNIQUE.tearGone then
        local open = smooth(t / .06)
        local flash = 1 - .32 * smooth((t - UNIQUE.tearFlash) / .25)
        local close = 1 - smooth((t - .55) / (UNIQUE.tearGone - .55))
        placeLootLayer(entry, tile, 'rasgo', 2.3 * (.55 + .45 * smooth(t / .16)), open * flash * close, cx, cy + 6, .5, TEAR_FOOT)
    else
        hideLootLayer(entry, 'rasgo')
    end
    -- the shock wave over the floor, twice, the second fainter and wider
    for i, wave in ipairs(UNIQUE.waves) do
        local layer = i == 1 and 'onda' or 'onda2'
        local p = (t - wave.at) / wave.length
        if p >= 0 and p < 1 and not reviving then
            local reach = 1 - (1 - p) ^ 3
            placeLootLayer(entry, tile, layer, .6 + (wave.size - .6) * reach, wave.opacity * smooth(p / .08) * (1 - p) ^ 1.4, cx, cy + 4, .5, .5)
        else
            hideLootLayer(entry, layer)
        end
    end
    -- the beam rises after the tear, taller than a Mythicus', and beats
    local rise = smooth((t - UNIQUE.beamAt) / .45)
    local out = 1 - smooth((t - (grade.d - 1.3)) / 1.3)
    local beat = uniqueBeat(t) * out
    if rise * out > 0.005 then
        if reviving then
            hideLootLayer(entry, 'chao')
        else
            placeLootLayer(entry, tile, 'chao', grade.g * (.72 + .28 * smooth((t - UNIQUE.beamAt) / 1.2)) * (1 + .08 * beat), grade.ga * rise * out * (.8 + .2 * beat), cx, cy + 4, .5, .5)
        end
        placeLootLayer(entry, tile, 'feixe', grade.h * BEAM_SCALE * (.38 + .62 * rise) * (1 + .045 * beat), grade.ba * rise * out * (.7 + .3 * beat), 16 - s / 2, 28 - s / 2, .5, 240 / 256)
    else
        hideLootLayer(entry, 'chao')
        hideLootLayer(entry, 'feixe')
    end
    -- the gem, once the tear has closed, beating with the beam
    if entry.marker then
        local lift = .5 + .035 * math.sin(t * 2)
        local glow = smooth((t - UNIQUE.gemAt) / .5) * (.84 + .06 * math.sin(t * 2) + .1 * beat)
        placeLootLayer(entry, tile, 'gema', grade.gem * BEAM_SCALE * (1 + .06 * beat), glow, cx, cy - lift * 32, .5, .5)
    end
end

function showLootDrop(data)
    local grade = LOOT_GRADES[data.grade]
    if not grade or not data.x or not data.id then
        return
    end
    local existing = lootDrops[data.id]
    if existing and data.quiet then
        return -- a gem already on screen, sent again for whoever came later
    end
    dropLootEffects(data.id)
    local pos = { x = data.x, y = data.y, z = data.z }
    local entry = {
        id = data.id,
        pos = pos,
        key = pos.x .. ':' .. pos.y .. ':' .. pos.z,
        grade = data.grade,
        marker = data.marker == true,
        -- a gem sent to someone who came into view later: no beam
        starts = g_clock.millis() - (data.quiet and 10000 or 0),
        effects = {},
        shift = corpseShift(pos),
        travelMs = grade.unique and UNIQUE.travel or 700,
    }
    local player = g_game.getLocalPlayer()
    local mine = player and data.finder == player:getId()
    if data.picked and mine then
        -- (nil for a moment after a death or a change of floor)
        local me = player:getPosition()
        if me then
            entry.travel = { dx = me.x - pos.x, dy = me.y - pos.y }
            entry.travelAt = entry.starts + (grade.unique and UNIQUE.travelAt or 650)
        end
    end
    lootDrops[data.id] = entry
    if grade.unique and not data.quiet then
        uniqueSound()
        if mine then
            entry.dim = createDim()
        end
    end

    local function frame()
        if lootDrops[data.id] ~= entry then
            return
        end
        local t = (g_clock.millis() - entry.starts) / 1000
        local beamDone = t > grade.d
        local travelDone = not entry.travel or g_clock.millis() - entry.travelAt > entry.travelMs + 50
        stepDim(entry, t)
        if beamDone and travelDone and not entry.marker then
            dropLootEffects(data.id)
            return
        end
        local tile = g_map.getTile(entry.pos)
        if tile and grade.unique then
            uniqueFrame(entry, grade, tile, t)
        elseif tile then
            local s = entry.shift
            local cx, cy = 16 - s, 16 - s
            local presence = smooth(t / .22) * (1 - smooth((t - grade.d * .58) / (grade.d * .42)))
            if presence > 0.005 then
                -- a corpse rising as a rare monster keeps its own floor
                if reviveActiveAt and reviveActiveAt(entry.key) then
                    hideLootLayer(entry, 'chao')
                else
                    placeLootLayer(entry, tile, 'chao', grade.g * (.72 + .28 * smooth(t / (grade.d * .6))), grade.ga * presence, cx, cy + 4, .5, .5)
                end
                placeLootLayer(entry, tile, 'feixe', grade.h * BEAM_SCALE * (.38 + .62 * smooth(t / .38)), grade.ba * presence, 16 - s / 2, 28 - s / 2, .5, 240 / 256)
            else
                hideLootLayer(entry, 'chao')
                hideLootLayer(entry, 'feixe')
            end
            if entry.marker then
                local lift = .47 + .035 * math.sin(t * 2)
                placeLootLayer(entry, tile, 'gema', grade.gem * BEAM_SCALE, smooth((t - .15) / .4) * (.85 + .05 * math.sin(t * 2)), cx, cy - lift * 32, .5, .5)
            end
        end
        if tile and entry.travel then
            -- the item flies to its finder, only once the server put it in
            -- the backpack (a unique's comet arcs higher)
            local cx, cy = 16 - entry.shift, 16 - entry.shift
            local p = (g_clock.millis() - entry.travelAt) / entry.travelMs
            if p >= 0 and p <= 1 then
                local e = smooth(p)
                local x = cx + entry.travel.dx * 32 * e
                local y = cy + entry.travel.dy * 32 * e - math.sin(math.pi * p) * (grade.unique and 22 or 14)
                placeLootLayer(entry, tile, 'coleta', .7 + .08 * grade.rank, math.sin(math.pi * p), x, y, .5, .5)
            else
                hideLootLayer(entry, 'coleta')
            end
        end
        -- off screen (no tile) nothing is drawn: look again twice a second
        -- instead of twenty times (a gem can wait up to half an hour)
        local wait = (beamDone and travelDone) and 50 or 30
        if not tile and beamDone and travelDone then
            wait = 500
        end
        entry.event = scheduleEvent(frame, wait)
    end
    frame()
end

-- the item left the corpse: it flies to whoever took it, if they are on
-- screen, and the finder's card says where it went
function removeLootDrop(data)
    if data.taken then
        local player = g_game.getLocalPlayer()
        if player and data.taken == player:getId() then
            updateLootCard(data.id, data.into == 'pouch' and 'pouch' or 'backpack')
        else
            updateLootCard(data.id, 'taken', data.takenBy)
        end
    end
    local entry = data.id and lootDrops[data.id]
    if not entry then
        return
    end
    local taker = data.taken and g_map.getCreatureById(data.taken)
    -- (a taker who died in that moment has no position: the handler threw
    -- and the gem's marker stayed on the corpse)
    local to = taker and taker:getPosition()
    if not to then
        dropLootEffects(data.id)
        return
    end
    entry.marker = false
    if entry.effects.gema then
        entry.effects.gema:setOpacity(0)
    end
    entry.travel = { dx = to.x - entry.pos.x, dy = to.y - entry.pos.y }
    entry.travelAt = g_clock.millis()
end

-- the corpse was dragged to the next tile: the gem goes with it
function moveLootDrop(data)
    local entry = data.id and lootDrops[data.id]
    if not entry or not data.x then
        return
    end
    local tile = g_map.getTile(entry.pos)
    if tile then
        for _, effect in pairs(entry.effects) do
            tile:detachEffect(effect)
        end
    end
    entry.pos = { x = data.x, y = data.y, z = data.z }
    entry.key = entry.pos.x .. ':' .. entry.pos.y .. ':' .. entry.pos.z
    entry.shift = corpseShift(entry.pos)
end

-- ---------------------------------------------------------------------------
-- the slot the item went to lights up once
-- ---------------------------------------------------------------------------

local function destinationSlot(clientId, gradeKey, openOnly)
    local found
    for _, container in pairs(g_game.getContainers()) do
        if container.itemsPanel then
            for index, item in ipairs(container:getItems()) do
                if item:getId() == clientId and ItemsDatabase.getItemRarityGrade(item) == gradeKey then
                    found = container.itemsPanel:getChildById('item' .. (index - 1)) or found
                end
            end
        end
    end
    -- the backpack is closed: its slot in the inventory (the loot pouch has
    -- none)
    return found or (not openOnly and rootWidget:recursiveGetChildById('backpack')) or nil
end

local function pulseSlot(clientId, gradeKey, openOnly)
    local target = destinationSlot(clientId, gradeKey, openOnly)
    local grade = LOOT_GRADES[gradeKey]
    if not target or not grade then
        return
    end
    local glow = g_ui.createWidget('UIWidget', target)
    glow:setPhantom(true)
    glow:setFocusable(false)
    glow:fill('parent')
    glow:setBackgroundColor(grade.color)
    glow:setOpacity(0)
    glows[glow] = true
    local starts = g_clock.millis()
    local function step()
        if glow:isDestroyed() then
            glows[glow] = nil
            return
        end
        local p = (g_clock.millis() - starts) / 550
        if p >= 1 then
            glows[glow] = nil
            glow:destroy()
            return
        end
        glow:setOpacity(.45 * math.sin(math.pi * p))
        later(step, 30)
    end
    step()
end

-- ---------------------------------------------------------------------------
-- the finder's card
-- ---------------------------------------------------------------------------

-- the part of the map panel the map is drawn in (it keeps its aspect: the
-- panel can be taller or wider than the map)
local function mapRect()
    local panel = modules.game_interface and modules.game_interface.getMapPanel()
    if not panel then
        return nil
    end
    local rect = panel:getRect()
    local dim = panel:getVisibleDimension()
    if not dim or dim.width <= 0 or dim.height <= 0 then
        return rect
    end
    local tile = math.min(rect.width / dim.width, rect.height / dim.height)
    local width, height = math.floor(dim.width * tile), math.floor(dim.height * tile)
    return {
        x = rect.x + math.floor((rect.width - width) / 2),
        y = rect.y + math.floor((rect.height - height) / 2),
        width = width,
        height = height,
    }
end

-- the free part of the map: the Tasks/Hunts bar lies over its bottom
local function freeBottom(rect)
    local bottom = rect.y + rect.height
    local root = modules.game_interface and modules.game_interface.getRootPanel()
    local bar = root and root:getChildById('brevespanel')
    if bar and bar:isVisible() then
        bottom = math.min(bottom, bar:getY())
    end
    return bottom
end

local function layoutCards()
    local rect = mapRect()
    if not rect then
        return
    end
    local bottom = freeBottom(rect) - 16
    for i = #cards, 1, -1 do
        local card = cards[i]
        if not card.widget:isDestroyed() then
            bottom = bottom - card.widget:getHeight()
            card.widget:setPosition({ x = rect.x + rect.width - card.widget:getWidth() - 16, y = bottom })
            bottom = bottom - 8
        end
    end
    -- the bar's corner notice stands over the cards (brevespanel placeNotice)
    local panel = modules.game_brevespanel
    if panel and panel.placeNotice then
        panel.placeNotice()
    end
end

-- the height the cards take over the bar, with their gaps (0 for none): the
-- corner notice of the bar stands over them
function cardsHeight()
    local height = 0
    for _, card in ipairs(cards) do
        if not card.widget:isDestroyed() then
            height = height + card.widget:getHeight() + 8
        end
    end
    return height
end

local function dropCard(card)
    for i, other in ipairs(cards) do
        if other == card then
            table.remove(cards, i)
            break
        end
    end
    removeEvent(card.event)
    if not card.widget:isDestroyed() then
        card.widget:destroy()
    end
    layoutCards()
end

local DESTINATIONS = {
    backpack = 'In your backpack: wear it for its bonuses',
    pouch = 'In your loot pouch',
    corpse = 'In the corpse, ready to loot',
    full = 'No room or capacity: it stayed in the corpse',
    -- the backpack was full: the server put it in the Store inbox
    inbox = 'Backpack full: sent to your Store inbox',
    -- a rare boss's item, in the player's own reward bag (scripts/rarity/boss_tiers.lua)
    reward = 'In your reward bag, at the Reward Chest',
}
-- the same find on a party member's card
local PARTY_DESTINATIONS = {
    backpack = 'Found by %s, in their backpack',
    corpse = 'Found by %s, in the corpse to loot',
    full = 'Found by %s, it stayed in the corpse',
    inbox = 'Found by %s, sent to their Store inbox',
}

local function wonText(data)
    return tr('%s won', latin1(data.finder or '?'))
end

local function destinationText(state, finder, taker)
    if state == 'taken' then
        return tr('Looted by %s', latin1(taker or '?'))
    end
    if finder then
        return tr(PARTY_DESTINATIONS[state] or PARTY_DESTINATIONS.corpse, latin1(finder))
    end
    return tr(DESTINATIONS[state] or DESTINATIONS.corpse)
end

-- the bonuses in two columns of three rows; how many rows they took
local function fillBonuses(panel, data)
    local count = 0
    for i, bonus in ipairs(type(data.bonuses) == 'table' and data.bonuses or {}) do
        if i > 6 then
            break
        end
        local label = g_ui.createWidget('LootFindText', panel)
        local value = tonumber(bonus.value) or 0
        local text = string.format('%s%s%s %s', bonus.sign or '+', math.floor(value) == value and tostring(math.floor(value)) or string.format('%.1f', value), bonus.unit or '', bonus.label or '')
        text = bonusInLanguage(text)
        if bonus.perfect then
            text = text .. '  ' .. tr('perfect')
            label:setColor('#ffe7a6')
        end
        label:setText(text:find('[\195\194]') and latin1(text) or text)
        label:addAnchor(AnchorTop, 'parent', AnchorTop)
        label:addAnchor(AnchorLeft, 'parent', AnchorLeft)
        label:setMarginTop(math.floor((i - 1) / 2) * 17)
        label:setMarginLeft(((i - 1) % 2) * 168)
        count = i
    end
    return math.ceil(count / 2)
end

local function fillCard(widget, data, grade)
    widget:setImageSource('/game_raritybonus/images/loot/skin_' .. grade.folder)
    widget.grade:setText(grade.name:upper() .. ' ' .. NUMERALS[grade.rank])
    widget.grade:setColor(grade.color)
    widget.name:setText(latin1(titleCase(data.name)))
    widget.dot:setBackgroundColor(grade.color)
    if data.won then
        -- individual loot: it is a party member's own, so the card opens with
        -- who won it and the grade goes to its foot
        widget.destination:setText(widget.grade:getText())
        widget.destination:setColor(grade.color)
        widget.grade:setText(wonText(data))
        widget.grade:setFont('Verdana Bold-11px')
        widget.grade:setColor('#dfdfdf')
        widget.grade:setMarginTop(20)
        widget.name:setColor(grade.color)
    else
        widget.destination:setText(destinationText(data.state, data.finder))
    end

    local item = lootItem(data)
    if item then
        widget.icon:setItem(item)
        ItemsDatabase.setItemRarityFrame(widget.icon, item)
    end
    fillBonuses(widget.bonuses, data)
end

-- `text` in lines of at most `width` px in `label`'s font, `maxLines` at
-- most (the last one cut with "..."); the lines and how many
local function wrapLines(label, text, width, maxLines)
    local lines, line = {}, ''
    for word in tostring(text):gmatch('%S+') do
        local candidate = line == '' and word or (line .. ' ' .. word)
        label:setText(candidate)
        if line ~= '' and label:getTextSize().width > width then
            table.insert(lines, line)
            line = word
        else
            line = candidate
        end
    end
    if line ~= '' then
        table.insert(lines, line)
    end
    if #lines > maxLines then
        local last = table.concat(lines, ' ', maxLines)
        lines = { unpack(lines, 1, maxLines - 1) }
        label:setText(last .. '...')
        while #last > 3 and label:getTextSize().width > width do
            last = last:sub(1, -2)
            label:setText(last .. '...')
        end
        table.insert(lines, last .. '...')
    end
    return table.concat(lines, '\n'), #lines
end

-- "fire sword" -> "Fire Sword", word by word (a Latin-1 letter is left as
-- it is: titleCase's %a would capitalise the letter after it)
local function capitalWords(text)
    return (tostring(text or ''):gsub('(%S)(%S*)', function(first, rest)
        return first:upper() .. rest
    end))
end

-- "Item unico . Fire Sword": what a unique is, under its name
local function uniqueSubtitle(data)
    local base = capitalWords(latin1(uniqueOf(data).base or ''))
    if base == '' then
        return tr('Unique item')
    end
    return tr('Unique item') .. '  \183  ' .. base
end

local UNIQUE_LINE = 14 -- the height of a line of verdana-11px-antialised

-- a unique's card: its name in its colour, what it is, the bonuses, the
-- effect (wrapped, the card grows for it) and its line of lore
local function fillUniqueCard(widget, data, grade)
    local unique = uniqueOf(data)
    widget:setImageSource('/game_raritybonus/images/loot/skin_' .. grade.folder)
    -- a unique's name is written as it is ("Brasa Viva", "Olho da Mare")
    widget.name:setText(latin1(unique.name or data.name or ''))
    widget.name:setColor(grade.color)
    widget.sub:setText(uniqueSubtitle(data))
    widget.dot:setBackgroundColor(grade.color)
    widget.destination:setText(data.won and wonText(data) or destinationText(data.state, data.finder))
    if data.won then
        widget.destination:setColor('#dfdfdf')
    end

    local item = lootItem(data)
    if item then
        widget.icon:setItem(item)
        ItemsDatabase.setItemRarityFrame(widget.icon, item)
    end
    local rows = fillBonuses(widget.bonuses, data)
    widget.bonuses:setHeight(math.max(1, rows * 17))

    local width = widget:getWidth() - widget.effect:getMarginLeft() - widget.effect:getMarginRight()
    local y = 86 + rows * 17 + (rows > 0 and 6 or 0)
    local effect = localText(unique.effect)
    widget.effect:setMarginTop(y)
    if effect ~= '' then
        local text, lines = wrapLines(widget.effect, effect, width, 6)
        widget.effect:setText(text)
        widget.effect:setHeight(lines * UNIQUE_LINE)
        y = y + lines * UNIQUE_LINE + 5
    else
        widget.effect:setText('')
        widget.effect:setHeight(0)
    end
    local lore = localText(unique.lore)
    widget.lore:setMarginTop(y)
    if lore ~= '' then
        local text, lines = wrapLines(widget.lore, '"' .. lore .. '"', width, 3)
        widget.lore:setText(text)
        widget.lore:setHeight(lines * UNIQUE_LINE)
        y = y + lines * UNIQUE_LINE
    else
        widget.lore:setText('')
        widget.lore:setHeight(0)
    end
    -- the destination's line under it all, as on the grades' card
    widget.dot:setMarginTop(y + 12)
    widget:setHeight(y + 23)
end

function showLootCard(data)
    local grade = LOOT_GRADES[data.grade]
    if not grade then
        return
    end
    local widget = g_ui.createWidget(grade.unique and 'LootFindUniqueCard' or 'LootFindCard', rootWidget)
    if grade.unique then
        fillUniqueCard(widget, data, grade)
    else
        fillCard(widget, data, grade)
    end
    widget:setOpacity(0)
    local card = { widget = widget, rank = grade.rank, starts = g_clock.millis(), dropId = data.dropId, clientId = tonumber(data.clientId), grade = data.grade, own = not data.finder, won = data.won }
    table.insert(cards, card)
    -- two at most: the lowest grade goes (the older of two alike, the new
    -- card itself when it is the lowest), so a stream of Communis never
    -- pushes a better find away (a unique outranks every grade)
    if #cards > 2 then
        local lowest = #cards
        for i = #cards - 1, 1, -1 do
            if cards[i].rank <= cards[lowest].rank then
                lowest = i
            end
        end
        dropCard(cards[lowest])
        if widget:isDestroyed() then
            return
        end
    end
    layoutCards()

    -- a unique's card comes in once the tear has opened, and stays longer
    local shows = grade.unique and UNIQUE.cardShows or CARD_SHOWS
    local comesIn = grade.unique and UNIQUE.card or .25
    local function step()
        if widget:isDestroyed() then
            return
        end
        local t = (g_clock.millis() - card.starts) / 1000
        if t >= shows then
            dropCard(card)
            return
        end
        widget:setOpacity(smooth((t - comesIn) / .18) * (1 - smooth((t - (shows - .3)) / .3)))
        card.event = scheduleEvent(step, 30)
    end
    step()

    if data.state == 'backpack' and card.own then
        later(function()
            pulseSlot(tonumber(data.clientId), data.grade)
        end, grade.unique and 2400 or 1250)
    end
end

-- the item of a card on screen left the corpse: into this player's backpack
-- or loot pouch (auto loot, or they looted it), or someone else took it
function updateLootCard(dropId, state, taker)
    for _, card in ipairs(cards) do
        if card.dropId == dropId and not card.won and not card.widget:isDestroyed() then
            card.widget.destination:setText(destinationText(state, nil, taker))
            if state == 'backpack' or state == 'pouch' then
                later(function()
                    pulseSlot(card.clientId, card.grade, state == 'pouch')
                end, 700)
            end
        end
    end
end

-- ---------------------------------------------------------------------------
-- the banner over everyone's map, one at a time: a Mythicus find, a unique
-- ---------------------------------------------------------------------------

local BANNERS = {
    mythic = { skin = 'skin_mythicus', shows = BANNER_SHOWS, color = '#dfdfdf' },
    unique = { skin = 'skin_unicus', shows = 7.4, color = LOOT_GRADES.unique.color, item = true },
}

-- the title, the line and the note of a banner
local function bannerTexts(data)
    if data.grade == 'unique' then
        local unique = uniqueOf(data)
        -- written in capitals (string.upper knows no accent: AGENTS.md)
        return tr('A UNIQUE ITEM WAS FOUND'),
            tr('%s found %s', latin1(data.finder or ''), latin1(unique.name or data.name or '')),
            uniqueSubtitle(data)
    end
    return latin1(tr('A Mythicus find')):upper(),
        latin1(tr('%s found %s', data.finder or '', titleCase(data.name))),
        latin1(tr('A find for the history of the server.'))
end

local function nextBanner()
    if banner or #bannerQueue == 0 then
        return
    end
    local data = table.remove(bannerQueue, 1)
    local rect = mapRect()
    if not rect then
        return
    end
    local kind = BANNERS[data.grade] or BANNERS.mythic
    local widget = g_ui.createWidget('LootFindBanner', rootWidget)
    widget:setImageSource('/game_raritybonus/images/loot/' .. kind.skin)
    local title, line, note = bannerTexts(data)
    widget.title:setText(title)
    widget.title:setColor(kind.color)
    widget.line:setText(line)
    widget.note:setText(note)
    -- a unique shows itself, in its own colours, where the star goes
    widget.star:setVisible(not kind.item)
    widget.iconBox:setVisible(kind.item == true)
    widget.icon:setVisible(kind.item == true)
    if kind.item then
        local item = lootItem(data)
        if item then
            widget.icon:setItem(item)
            ItemsDatabase.setItemRarityFrame(widget.icon, item)
        end
    end
    widget:setPosition({ x = rect.x + math.floor((rect.width - widget:getWidth()) / 2), y = rect.y + 12 })
    widget:setOpacity(0)
    banner = { widget = widget, starts = g_clock.millis() }
    local current = banner
    local function step()
        if widget:isDestroyed() or banner ~= current then
            return
        end
        local t = (g_clock.millis() - current.starts) / 1000
        if t >= kind.shows then
            widget:destroy()
            banner = nil
            nextBanner()
            return
        end
        widget:setOpacity(smooth((t - .45) / .28) * (1 - smooth((t - (kind.shows - .4)) / .4)))
        current.event = scheduleEvent(step, 30)
    end
    step()
end

function showLootBanner(data)
    local key = tostring(data.finder) .. '|' .. tostring(data.name)
    for _, queued in ipairs(bannerQueue) do
        if queued.key == key then
            return
        end
    end
    data.key = key
    table.insert(bannerQueue, data)
    nextBanner()
end

function clearLootFinds()
    for event in pairs(pending) do
        removeEvent(event)
    end
    pending = {}
    for glow in pairs(glows) do
        if not glow:isDestroyed() then
            glow:destroy()
        end
    end
    glows = {}
    for id in pairs(lootDrops) do
        dropLootEffects(id)
    end
    for i = #cards, 1, -1 do
        dropCard(cards[i])
    end
    bannerQueue = {}
    if banner then
        removeEvent(banner.event)
        if not banner.widget:isDestroyed() then
            banner.widget:destroy()
        end
        banner = nil
    end
end

-- ---------------------------------------------------------------------------
-- Developer entry (the console only, not in any window):
--   modules.game_raritybonus.demoUnique(key, spectator)
-- a unique's whole moment at the local player's feet: the drop (as its
-- finder, or as a spectator with `spectator` true), the card, the banner,
-- and after 7 s the finder loots it (the comet). The messages go through the
-- same functions as the server's (UTF-8 texts, as the server's JSON).
-- ---------------------------------------------------------------------------

local DEMO_UNIQUES = {
    brasa_viva = {
        name = 'Brasa Viva', base = 'fire sword', clientId = 3280,
        elements = { 'Igneus' },
        bonuses = {
            { label = 'Fire Damage', value = 18, unit = '%', sign = '+' },
            { label = 'Critical Hit Chance', value = 8, unit = '%', sign = '+' },
            { label = 'Life Leech', value = 5, unit = '%', sign = '+' },
            { label = 'Sword Fighting', value = 4, unit = '', sign = '+' },
        },
        effect = {
            pt = 'Cada golpe deixa uma brasa no alvo. A terceira brasa explode em fogo ao redor dele: 150% do dano do golpe em at\195\169 4 inimigos, e voc\195\170 recupera 2% da vida m\195\161xima por inimigo atingido.',
            en = 'Every hit leaves an ember in the target. The third ember bursts into fire around it: 150% of the hit\'s damage to up to 4 enemies, and you recover 2% of your maximum health per enemy hit.',
        },
        lore = {
            pt = 'Forjada no cora\195\167\195\163o de um vulc\195\163o que ainda respira.',
            en = 'Forged in the heart of a volcano that still breathes.',
        },
    },
}
local demoSerial = 0

function demoUnique(key, spectator)
    local player = g_game.getLocalPlayer()
    local pos = player and player:getPosition()
    if not pos then
        return nil
    end
    key = DEMO_UNIQUES[key] and key or 'brasa_viva'
    local spec = DEMO_UNIQUES[key]
    demoSerial = demoSerial + 1
    local id = -demoSerial
    local unique = { key = key, name = spec.name, base = spec.base, shader = 'Unique - ' .. key, effect = spec.effect, lore = spec.lore }
    local finderName = spectator and 'Ayla' or player:getName()
    showLootDrop({ action = 'drop', id = id, x = pos.x, y = pos.y, z = pos.z, grade = 'unique', marker = true, picked = false,
        finder = spectator and 0 or player:getId() })
    showLootCard({ action = 'find', grade = 'unique', rank = 6, gradeName = 'Unicus', name = spec.name, clientId = spec.clientId,
        bonuses = spec.bonuses, elements = spec.elements, state = 'corpse', dropId = id, finder = spectator and finderName or nil, unique = unique })
    later(function()
        showLootBanner({ action = 'banner', grade = 'unique', finder = finderName, name = spec.name, clientId = spec.clientId, unique = unique })
    end, 400)
    if not spectator then
        later(function()
            local me = g_game.getLocalPlayer()
            if me then
                removeLootDrop({ action = 'dropgone', id = id, taken = me:getId(), takenBy = me:getName(), into = 'backpack' })
            end
        end, 7000)
    end
    return id
end
