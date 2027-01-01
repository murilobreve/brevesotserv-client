-- Revelacoes (social reveals; the owner, 2026-12-05: "bem refinadinho"): a
-- chest, a scroll, the Bag of Mythical or the Roleta's upgrade opened by
-- someone in view shows over his head as a small card: what he opens, a
-- few prizes going by and slowing down, what he won in its rarity's frame,
-- a glow (and from Legendarius a beam and the odds), then it fades. A
-- spectator clicks a landed card to send "gz".
--
-- The server decides everything and sends it on extended opcode 155 (JSON;
-- the contract: "show", "more" folds further results into the card, "gz");
-- this module only draws. It says "hello" when the game starts and when one
-- of its two options changes (Options, Interface, HUD); until then the
-- server sends it nothing.
--
-- The card is a widget attached to the opener (creature:attachWidget, as
-- game_npcsigns): the engine moves it with him, so Lua runs only at its
-- content changes (a timeline of a few dozen steps over ~10 s, one event
-- pending at a time), never per frame. The glow, beam, ring and sparkles are
-- image attached effects whose curves the engine plays (game_skillshot's
-- layers): no Lua per frame either.
--
-- Three kinds are a scene (scene.lua): "found", a case a monster left;
-- "crate", one opened in the hand; "quest", the rarity roulette of a quest's
-- reward.
--
-- Developer entry (the console only, not in any window):
--   modules.game_reveal.demo(kind, level, who)  kind: chest shop mimic dust
--       up scroll asc bag; level 0..5 (Comum..Mythicus; for "up" the result:
--       1 success, 0 failed, -1 broke); who: 'me' (default), 'near' or an id
--   modules.game_reveal.demoAll()    every kind and grade, me and a neighbour
--   modules.game_reveal.demoCrowd()  up to 7 openers at once (the 4-card cap)
--   modules.game_reveal.demoFold()   a chest, then two more folded into it
--   modules.game_reveal.demoFound(case, who)        case 1..10
--   modules.game_reveal.demoCrate(case, level, who) case 1..10; level 1..5
--   modules.game_reveal.demoQuest(level, who)       level 0 (none) .. 5
--   modules.game_reveal.demoGz()     someone near sends gz to the last card
-- They feed fake messages through the same handler the server's go through.

local OPCODE = 155
local VERSION = 2 -- (2: the scenes, scene.lua)
local KINDS = { chest = true, shop = true, mimic = true, dust = true, up = true, scroll = true, asc = true, bag = true, crate = true, quest = true, found = true }

local FULL_CARDS = 4      -- full cards on screen, the nearest; the rest icon only
local MAX_CARDS = 12      -- cards at all; the farthest go
local POP_MS = 600        -- an instant kind (ms 0) still pops for this long
local FADE_MS = 390       -- three steps of opacity, then gone
local GZ_EVERY = 10000    -- one gz per player per 10 s (the server checks too)
local GZ_YOUNGER = 15000  -- only for a reveal younger than this
local NAME_ROOM = 17      -- screen px from the creature's point (the foot of its name) to the card
local MAX_TEXT = 168      -- a line's widest (px): a longer one ends in an ellipsis
local MARK_ROOM = 30      -- the "+N" and "gz N" marks right of the slot
local COMPACT = 24        -- an icon-only card's slot (px at 1x)
local IMAGES = '/game_reveal/images/'
local FRAMES = '/images/ui/item_rarity_frames'
local WILDCARDS_IMAGE = '/images/game/prey/prey_select'

-- levels 0..5: Comum, Communis, Rarus, Praeclarus, Legendarius, Mythicus.
-- The colours are LOOT_GRADES' (game_raritybonus/lootfind.lua), read from
-- there when it is loaded; Comum is the Tasks shop's tier 1 grey.
local LEVELS = {
    [0] = { color = '#c0c0c0', hold = 1500 },
    [1] = { key = 'uncommon', color = '#63c08a', hold = 1500 },
    [2] = { key = 'rare', color = '#4f8fe8', hold = 3000, glow = 'glow2', peak = .85, rest = .55 },
    [3] = { key = 'epic', color = '#af78ea', hold = 3000, glow = 'glow3', peak = .9, rest = .6 },
    [4] = { key = 'legendary', color = '#e2a443', hold = 5000, glow = 'glow4', peak = 1, rest = .7, beam = 'beam4', sparkles = 3 },
    [5] = { key = 'mythic', color = '#e8e4ff', hold = 5000, glow = 'glow5', peak = 1, rest = .75, beam = 'beam5', ring = 'ring5', sparkles = 6 },
}
local HOLD = { failed = 2000, broke = 3000, mimic = 3000, dust = 1500 }
local COLORS = { title = '#c0c0c0', grey = '#909090', orange = '#f7a55f', red = '#f75f5f' }

-- the art, registered once per load (ids nothing else takes: 65021-65023
-- are the voice icon and the paper doll auras)
local EFFECTS = {
    glow2 = { id = 65030, path = IMAGES .. 'glow_rarus' },
    glow3 = { id = 65031, path = IMAGES .. 'glow_praeclarus' },
    glow4 = { id = 65032, path = IMAGES .. 'glow_legendarius' },
    glow5 = { id = 65033, path = IMAGES .. 'glow_mythicus' },
    sparkle = { id = 65034, path = IMAGES .. 'sparkle' },
    beam4 = { id = 65035, path = '/game_raritybonus/images/loot/legendarius/loot_legendarius_feixe', smooth = true },
    beam5 = { id = 65036, path = '/game_raritybonus/images/loot/mythicus/loot_mythicus_feixe', smooth = true },
    ring5 = { id = 65037, path = '/game_raritybonus/images/loot/mythicus/loot_mythicus_chao', smooth = true },
}
local CURVE_SCALE, CURVE_STRETCH, CURVE_OPACITY = 0, 1, 2
local LINEAR, EASE_IN, EASE_OUT, EASE_IN_OUT, OUT_STRONG, OVERSHOOT = 0, 1, 2, 3, 4, 5
local DRAW_GROUND, DRAW_CREATURES, DRAW_ABOVE_ALL = 1, 2, 4

local cards = {}      -- opener's creature id -> card
local pops = {}       -- clicker's creature id -> the "gz!" over his head
local overrides = {}  -- 'show' / 'share' -> the value an option just took
local registered = {}
local helloEvent
local lastGz = -GZ_EVERY
local handlerFailed = false
local demoSerial = 0

-- ---------------------------------------------------------------------------
-- small helpers
-- ---------------------------------------------------------------------------

-- the fonts draw one glyph per byte (Latin-1); the server's JSON is UTF-8
local function latin1(text)
    return (tostring(text or ''):gsub('[\194\195][\128-\191]', function(pair)
        local a, b = pair:byte(1, 2)
        return string.char((a - 194) * 64 + b)
    end))
end

-- the server cuts titles at 24 characters and labels at 28, sometimes
-- mid-word ("2 exercise weapons (500 carg"): a text that arrives at that
-- length ends in an ellipsis (cp1252 0x85, in the font); never wrapped
local function cut(text, most)
    text = tostring(text or '')
    local chars = select(2, text:gsub('[^\128-\191]', ''))
    text = latin1(text)
    if chars >= most then
        text = text:gsub('%s+$', '') .. '\133'
    end
    return text
end

local function locale()
    local locales = modules.client_locales
    return locales and locales.getCurrentLocale and locales.getCurrentLocale() or nil
end

local function thousands(n)
    local sep = (locale() or {}).thousandsSeperator or '.'
    local text = tostring(math.floor(n + 0.5))
    while true do
        local replaced, count = text:gsub('^(-?%d+)(%d%d%d)', '%1' .. sep .. '%2')
        text = replaced
        if count == 0 then
            return text
        end
    end
end

-- 23 -> "23%", 3.5 -> "3,5%"
local function percent(value)
    local text = string.format('%.1f', value):gsub('%.0$', '')
    return (text:gsub('%.', (locale() or {}).decimalSeperator or ',')) .. '%'
end

-- the chance as people read it: "1 em 40", "1 em 150", "1 em 1.000"
-- (whole numbers under 100, two significant digits above)
function oddsText(odds)
    odds = tonumber(odds)
    if not odds or odds <= 0 or odds >= 5 then
        return nil
    end
    local n = 100 / odds
    if n < 100 then
        n = math.floor(n + 0.5)
    else
        local step = 10 ^ (math.floor(math.log10(n)) - 1)
        n = math.floor(n / step + 0.5) * step
    end
    return tr('1 in %s', thousands(n))
end

local function gradeColor(level)
    local spec = LEVELS[level] or LEVELS[0]
    local raritybonus = modules.game_raritybonus
    local grades = raritybonus and raritybonus.LOOT_GRADES
    local grade = grades and spec.key and grades[spec.key]
    return grade and grade.color or spec.color
end

local function clampLevel(value)
    return math.max(0, math.min(5, math.floor(tonumber(value) or 0)))
end

-- the client colours by grade when there is one, else by the table's tier
local function levelOf(prize)
    if prize.g > 0 then
        return clampLevel(prize.g)
    end
    return clampLevel(prize.t - 1)
end

local function localPlayer()
    return g_game.getLocalPlayer()
end

local function alive(creature)
    return creature and not creature:isDead() and creature:getPosition() ~= nil
end

local function option(which)
    if overrides[which] ~= nil then
        return overrides[which]
    end
    local options = modules.client_options
    local value = options and options.getOption and options.getOption(which == 'show' and 'showOthersReveals' or 'shareMyReveals')
    return value ~= false
end

-- UI px per sprite px (the map's tile / 32), and the card's own scale:
-- the slot grows with the map between 1x and 2x, in half steps
local function tileScale()
    local interface = modules.game_interface
    local panel = interface and interface.getMapPanel and interface.getMapPanel()
    local dim = panel and panel:getVisibleDimension()
    if not dim or dim.width <= 0 or dim.height <= 0 then
        return 1, nil
    end
    return math.min(panel:getWidth() / dim.width, panel:getHeight() / dim.height) / 32, dim
end

-- the outfit's displacement, the mount's when it rides (as game_voice)
local function displacement(creature)
    local outfit = creature.getOutfit and creature:getOutfit()
    local id = outfit and ((outfit.mount or 0) > 0 and outfit.mount or outfit.type)
    local kind = id and g_things.getThingType(id, ThingCategoryCreature)
    if not kind or g_game.getFeature(GameNegativeOffset) then
        return 8, 8
    end
    return kind:getDisplacementX(), kind:getDisplacementY()
end

local function distance(a, b)
    if not a or not b then
        return 99
    end
    return math.max(math.abs(a.x - b.x), math.abs(a.y - b.y))
end

-- ---------------------------------------------------------------------------
-- a timeline: steps { at = ms after t0, fn }, run in order; one event
-- pending at a time. A step whose time passed (a late attach) runs at once.
-- ---------------------------------------------------------------------------

local function addStep(object, at, fn)
    object.steps[#object.steps + 1] = { at = math.floor(at), fn = fn, n = #object.steps }
end

local function sortSteps(object)
    table.sort(object.steps, function(a, b)
        if a.at ~= b.at then
            return a.at < b.at
        end
        return a.n < b.n
    end)
end

local function run(object)
    object.event = nil
    if object.dead then
        return
    end
    local now = g_clock.millis() - object.t0
    while object.steps[object.next] and object.steps[object.next].at <= now do
        local step = object.steps[object.next]
        object.next = object.next + 1
        step.fn()
        if object.dead then
            return
        end
    end
    local step = object.steps[object.next]
    if step then
        object.event = scheduleEvent(function()
            run(object)
        end, math.max(1, step.at - now))
    end
end

-- the steps still to come are dropped (a fold re-lands the card)
local function truncate(object)
    for i = #object.steps, object.next, -1 do
        table.remove(object.steps, i)
    end
    if object.event then
        removeEvent(object.event)
        object.event = nil
    end
end

-- flip times for a spin from `from` to `to`: the gaps grow from 90 to
-- 560 ms (geometric, an ease-out like the owner's strip), as many as fit
local function spinTimes(from, to)
    local span = to - from
    if span < 800 then
        return {}
    end
    local first, last = 90, 560
    local best, bestN, bestQ = nil, 3, 1
    for n = 3, 40 do
        local q = (last / first) ^ (1 / (n - 1))
        local sum = first * (q ^ n - 1) / (q - 1)
        if not best or math.abs(sum - span) < best then
            best, bestN, bestQ = math.abs(sum - span), n, q
        end
    end
    local sum = first * (bestQ ^ bestN - 1) / (bestQ - 1)
    local times, t = {}, from
    for i = 0, bestN - 1 do
        times[#times + 1] = t
        t = t + first * bestQ ^ i * span / sum
    end
    return times
end

-- ---------------------------------------------------------------------------
-- effects (the engine plays their curves)
-- ---------------------------------------------------------------------------

local function registerEffects()
    if not g_attachedEffects then
        return
    end
    for name, spec in pairs(EFFECTS) do
        g_attachedEffects.remove(spec.id)
        registered[name] = g_attachedEffects.registerByImage(spec.id, 'Reveal ' .. name, spec.path, spec.smooth == true) ~= nil
    end
end

local function unregisterEffects()
    if not g_attachedEffects then
        return
    end
    for name, spec in pairs(EFFECTS) do
        if registered[name] then
            g_attachedEffects.remove(spec.id)
        end
    end
    registered = {}
end

local function flat(keys)
    local out = {}
    for _, key in ipairs(keys) do
        out[#out + 1] = key[1]
        out[#out + 1] = key[2]
        out[#out + 1] = key[3] or LINEAR
    end
    return out
end

-- an effect of `w` x `h` sprite px whose point (ax, ay) sits at (x, y),
-- sprite px from the opener's tile corner; `spec`: curves, onTop, order, ms
local function effectOn(card, name, w, h, ax, ay, x, y, spec)
    if not registered[name] then
        return nil
    end
    local creature = g_map.getCreatureById(card.id)
    if not alive(creature) then
        return nil
    end
    -- (its curves count from here: taken right before it is attached)
    local effect = g_attachedEffects.getById(EFFECTS[name].id)
    if not effect then
        return nil
    end
    effect:setSize({ width = math.max(1, math.floor(w + 0.5)), height = math.max(1, math.floor(h + 0.5)) })
    effect:setAnchor({ x = math.floor(ax + 0.5), y = math.floor(ay + 0.5) })
    effect:setOffset(math.floor(ax - x + 0.5), math.floor(ay - y + 0.5))
    effect:setOnTop(spec.onTop == true)
    effect:setDrawOrder(spec.order or DRAW_CREATURES)
    effect:setFollowOwner(true)
    for channel, keys in pairs(spec.curves) do
        effect:setCurve(channel, flat(keys))
    end
    if spec.additive then
        effect:setAdditive(true)
    end
    if spec.motion then
        effect:setMotion(spec.motion[1], spec.motion[2], spec.motion[3], spec.motion[4])
    end
    effect:setDuration(math.max(1, math.floor(spec.ms)))
    creature:attachEffect(effect)
    card.effects[#card.effects + 1] = effect
    return effect
end

local function clearEffects(card)
    local creature = g_map.getCreatureById(card.id)
    for _, effect in ipairs(card.effects) do
        if creature then
            creature:detachEffect(effect)
        end
    end
    card.effects = {}
end

-- the card's middle, in sprite px from the opener's tile corner
local function cardCentre(card)
    local px, py = 16 - card.dx, -(card.dy + 2)
    return px + (card.nudge or 0) / card.k, py + card.centreY / card.k
end

local function celebrate(card, level, hold)
    local spec = LEVELS[level]
    if card.compact or not spec.glow then
        return
    end
    local cx, cy = cardCentre(card)
    local finish = hold + FADE_MS
    -- the glow: hugs the slot (its middle 34 of 64 px is the slot)
    local side = card.S * 64 / 34 / card.k
    local scale = { { 0, .8 }, { 240, 1, OVERSHOOT } }
    if level >= 5 then
        -- Mythicus breathes, twice, slowly
        for _, key in ipairs({ { 1300, 1 }, { 1750, 1.07, EASE_IN_OUT }, { 2200, 1, EASE_IN_OUT }, { 2650, 1.07, EASE_IN_OUT }, { 3100, 1, EASE_IN_OUT } }) do
            scale[#scale + 1] = key
        end
    end
    -- (from Legendarius added to what is under it: a gold or white halo is
    -- lost on the temple's gold sand when merely laid over it)
    effectOn(card, spec.glow, side, side, side / 2, side / 2, cx, cy, {
        onTop = true, order = DRAW_ABOVE_ALL, ms = finish, additive = level >= 4,
        curves = {
            [CURVE_OPACITY] = { { 0, 0 }, { 130, spec.peak, EASE_OUT }, { 700, spec.rest, EASE_IN_OUT }, { hold, spec.rest }, { finish, 0, EASE_IN } },
            [CURVE_SCALE] = scale,
        },
    })
    -- the beam rises from his feet behind him, then goes; the glow stays
    local fx, fy = 16 - card.dx, 30 - card.dy
    if spec.beam then
        local beamSide = level >= 5 and 104 or 84
        local beamEnd = level >= 5 and 3400 or 2600
        effectOn(card, spec.beam, beamSide, beamSide, beamSide / 2, beamSide * 240 / 256, fx, fy, {
            onTop = false, order = DRAW_CREATURES, ms = beamEnd, additive = true,
            curves = {
                [CURVE_OPACITY] = { { 0, 0 }, { 90, .8, EASE_OUT }, { 1400, .65 }, { beamEnd, 0, EASE_IN } },
                [CURVE_SCALE] = { { 0, .3 }, { 420, 1, OUT_STRONG } },
                [CURVE_STRETCH] = { { 0, .5 }, { 420, 1, EASE_OUT } },
            },
        })
    end
    if spec.ring then
        effectOn(card, spec.ring, 64, 64, 32, 32, fx, fy - 2, {
            onTop = false, order = DRAW_GROUND, ms = 3600,
            curves = {
                [CURVE_OPACITY] = { { 0, 0 }, { 160, .75, EASE_OUT }, { 2600, .55 }, { 3600, 0, EASE_IN } },
                [CURVE_SCALE] = { { 0, .55 }, { 600, 1, EASE_OUT } },
            },
        })
    end
    -- sparkles leave the slot's edge outwards (Mythicus: a second, smaller
    -- wave a moment later)
    local waves = { { count = spec.sparkles or 0, delay = 0 } }
    if level >= 5 then
        waves[2] = { count = 3, delay = 700 }
    end
    local edge = card.S / 2 / card.k
    for _, wave in ipairs(waves) do
        for i = 1, wave.count do
            local way = (i / wave.count) * 2 * math.pi + math.random() * 0.6
            local speed = 26 + math.random() * 16
            local life = 700 + math.random() * 250
            local size = 9 * (0.8 + math.random() * 0.4)
            local d = wave.delay
            effectOn(card, 'sparkle', size, size, size / 2, size / 2, cx + math.cos(way) * edge, cy + math.sin(way) * edge, {
                onTop = true, order = DRAW_ABOVE_ALL, ms = d + life,
                motion = { math.cos(way) * speed, math.sin(way) * speed, 30, (math.random() < 0.5 and -1 or 1) * 240 },
                curves = {
                    [CURVE_OPACITY] = { { d, 0 }, { d + 60, 1, EASE_OUT }, { d + life * 0.55, 1 }, { d + life, 0, EASE_IN } },
                },
            })
        end
    end
end

-- ---------------------------------------------------------------------------
-- the card
-- ---------------------------------------------------------------------------

local rank, stagger -- (further down: which cards are full, which icon only)

local function ui(card, id)
    return card.widget:recursiveGetChildById(id)
end

-- the element of a rarity shader ("Rarity - Legendary - Mortifer"): the
-- frame's corner gems, as ItemsDatabase.setItemRarityFrame draws them
local function elementsOf(shader)
    local element = type(shader) == 'string' and shader:match('^Rarity %- %a+ %- (%a+)@?%d?$')
    local colors = ItemsDatabase and ItemsDatabase.elementColors
    if element and colors and colors[element] then
        return { element }
    end
    return {}
end

-- a grade's frame on `frame` (0: Comum's; nil: none)
local function gradeFrame(frame, level)
    if level == nil then
        frame:setVisible(false)
        return
    end
    if level <= 0 then
        frame:setImageSource(IMAGES .. 'frame_comum')
        frame:setImageClip({ x = 0, y = 0, width = 34, height = 34 })
    else
        frame:setImageSource(FRAMES)
        frame:setImageClip({ x = (level - 1) * 34, y = 0, width = 34, height = 34 })
    end
    frame:setVisible(true)
end

local function setFrame(card, level, shader)
    local frame = ui(card, 'frame')
    if ItemsDatabase and ItemsDatabase.setFrameGems then
        ItemsDatabase.setFrameGems(frame, elementsOf(shader))
    end
    gradeFrame(frame, level)
end

-- the picture of a prize that is no item, or nil (draw the item)
local function pictureOf(id, icon)
    id = tonumber(id) or 0
    if id == 0 and icon == 'vip' then
        return '/images/mythos/atlas/vip40'
    elseif id == 0 and icon == 'wildcards' then
        return WILDCARDS_IMAGE
    end
    return PrizeReel and PrizeReel.picture(id, icon or 'points')
end

-- the picture in the slot: an item as the inventory draws a rare one (its
-- grade's shader, "#rarity:" on the item, the kit's rarity frame)
local function setPicture(card, id, count, level, shader, icon)
    local slot = ui(card, 'item')
    id = tonumber(id) or 0
    -- Rarity XP and the prizes with no item: their own picture
    local picture = pictureOf(id, icon)
    ui(card, 'icon'):setVisible(picture ~= nil)
    if picture then
        ui(card, 'icon'):setImageSource(picture)
        slot:setItemId(0)
        return
    end
    local item = Item.create(id, math.max(1, tonumber(count) or 1))
    if not item then
        return
    end
    local key = level and LEVELS[level] and LEVELS[level].key
    if key and item.setTooltip then
        item:setTooltip('#rarity:' .. key)
    end
    if shader and shader ~= '' then
        item:setShader(shader)
    end
    slot:setItem(item)
end

-- the text as it fits in MAX_TEXT px, cut with an ellipsis (cp1252 0x85)
local function fit(label, text)
    text = text or ''
    label:setText(text)
    if label:getTextSize().width <= MAX_TEXT then
        return text
    end
    local base = text:gsub('\133$', '')
    for n = #base - 1, 1, -1 do
        local cut = base:sub(1, n):gsub('%s+$', '') .. '\133'
        label:setText(cut)
        if label:getTextSize().width <= MAX_TEXT then
            return cut
        end
    end
    return text
end

local function setLine(card, id, text, color)
    local label = ui(card, id)
    label:setText(fit(label, text))
    if color then
        label:setColor(color)
    end
end

local function setMarks(card)
    ui(card, 'more'):setText(card.more > 0 and ('+' .. card.more) or '')
    ui(card, 'gz'):setText(card.gz > 0 and ('gz ' .. card.gz) or '')
end

-- sizes, the parts shown in this mode, and where it hangs
local function place(card, width, height, S)
    local widget = card.widget
    widget:setSize({ width = width, height = height })
    widget:setMarginLeft(-math.floor(width / 2) + (card.nudge or 0))
    local top = -(NAME_ROOM + height)
    if card.under then
        -- in the map's top rows the card would leave the map: under his feet
        top = math.floor(37 * card.k + 0.5)
    end
    card.top = top
    if card.under then
        card.lift, card.nudge = 0, 0
        widget:setMarginLeft(-math.floor(width / 2))
    end
    widget:setMarginTop(top - (card.lift or 0))
    card.centreY = top - (card.lift or 0) + (card.slotTop or 0) + S / 2
end

local function layout(card)
    if card.scene then
        local size = math.floor(COMPACT * card.s + 0.5)
        local width, height, slotTop = Scene.layout(card, size)
        card.slotTop = slotTop
        place(card, width, height, card.compact and size or card.S)
        return
    end
    -- an icon-only card (beyond the nearest four) is a smaller slot: the
    -- crowd stays readable around the full ones
    local S = card.compact and math.floor(COMPACT * card.s + 0.5) or card.S
    local m = math.floor(card.s + 0.5)
    local slot = ui(card, 'slot')
    slot:setSize({ width = S, height = S })
    ui(card, 'item'):setMargin(m)
    ui(card, 'icon'):setSize({ width = S - 2 * m, height = S - 2 * m })
    local bar = ui(card, 'bar')
    bar:setWidth(S)
    local up = card.kind == 'up'
    local full = not card.compact
    bar:setVisible(up and full)
    ui(card, 'line1'):setVisible(full)
    ui(card, 'line2'):setVisible(full and card.line2 == true)
    ui(card, 'gz'):setVisible(full)
    ui(card, 'line1'):setMarginTop(up and 7 or 1)
    local width = S + 2 * MARK_ROOM
    local height = S
    if full then
        width = math.max(width, card.textWidth + 8)
        height = S + (up and 6 or 0) + 1 + 14 + (card.line2 and 12 or 0)
    end
    place(card, width, height, S)
end

local function setCompact(card, compact)
    if card.compact == compact and card.laidOut then
        return
    end
    card.compact = compact
    card.laidOut = true
    if card.widget then
        layout(card)
        if compact then
            clearEffects(card)
        end
    end
end

local function destroyCard(card)
    if card.dead then
        return
    end
    card.dead = true
    if card.event then
        removeEvent(card.event)
        card.event = nil
    end
    if card.retryEvent then
        removeEvent(card.retryEvent)
        card.retryEvent = nil
    end
    Scene.stop(card)
    clearEffects(card)
    if card.widget and not card.widget:isDestroyed() then
        card.widget:destroy()
    end
    if cards[card.id] == card then
        cards[card.id] = nil
    end
end

local function kill(card)
    destroyCard(card)
    rank()
end

local function fadeSteps(card, from, hold)
    local at = from + hold
    addStep(card, at, function() card.widget:setOpacity(0.7) end)
    addStep(card, at + 130, function() card.widget:setOpacity(0.4) end)
    addStep(card, at + 260, function() card.widget:setOpacity(0.15) end)
    addStep(card, at + FADE_MS, function() kill(card) end)
end

local function canGz(card)
    return card.landed and not card.dead and not card.own and not card.gzSent
        and g_clock.millis() - card.t0 - (card.scene and card.T or 0) < GZ_YOUNGER
end

local function setTooltip(card, title)
    local slot = ui(card, 'slot')
    local extra = canGz(card) and tr('Click: send gz') or nil
    local id = card.shownItem or 0
    local wiki = modules.game_wiki
    if id > 0 and wiki and wiki.WikiItems and wiki.WikiItems.hover then
        wiki.WikiItems.hover(slot, id, title, extra)
    else
        slot:setTooltip(extra and (title .. '\n' .. extra) or title)
    end
end

local popGz
local handlers = {}

local function tryGz(card)
    local now = g_clock.millis()
    if not canGz(card) or now - lastGz < GZ_EVERY then
        return
    end
    local player = localPlayer()
    if not player or not alive(g_map.getCreatureById(card.id)) then
        return
    end
    lastGz = now
    card.gzSent = true
    setTooltip(card, card.title)
    -- the server may refuse it (it decides who saw the card, the 10 s, one
    -- per card): the "gz!" over our own head waits for its answer
    if card.r > 0 then
        local protocol = g_game.getProtocolGame()
        if protocol then
            protocol:sendExtendedJSONOpcode(OPCODE, { a = 'gz', r = card.r, id = card.id })
        end
    else
        -- a demo card: the server's answer, here
        scheduleEvent(function()
            handlers.gz({ a = 'gz', r = card.r, id = card.id, from = player:getId(), n = card.gz + 1 })
        end, 80)
    end
end

-- the result, on the card (again: a fold brought a better one, or only
-- keeps the card up)
local function land(card, again)
    local p, kind = card.p, card.kind
    local level = levelOf(p)
    local now = g_clock.millis() - card.t0
    local hold = LEVELS[level].hold
    local item, title, color = p.i, p.l, gradeColor(level)
    local frameLevel, celebrateLevel = level, level
    local slot = ui(card, 'slot')
    slot:setMarginLeft(0)
    ui(card, 'item'):setOpacity(1)
    if card.scene then
        hold = Scene.land(card, level, hold)
    end
    if kind == 'up' then
        ui(card, 'needle'):setMarginLeft(card.needleAt)
        ui(card, 'needle'):setVisible(true)
        if card.ok == 0 then
            title, color, hold = tr('Failed'), COLORS.orange, HOLD.failed
            frameLevel, celebrateLevel = card.beforeLevel, nil
        elseif card.ok < 0 then
            title, color, hold = tr('Broke!'), COLORS.red, HOLD.broke
            frameLevel, celebrateLevel = card.beforeLevel, nil
            ui(card, 'item'):setOpacity(0.35)
            ui(card, 'zone'):setBackgroundColor(COLORS.red)
        end
    elseif kind == 'mimic' then
        -- what woke (the server's label: the monster's name) under the word
        item = p.i > 0 and p.i or card.box
        title = tr('Mimic!')
        color, hold, frameLevel, celebrateLevel = COLORS.red, HOLD.mimic, 0, nil
        setLine(card, 'line2', p.l)
    elseif kind == 'dust' then
        item = p.i > 0 and p.i or card.box
        title = p.l ~= '' and p.l or tr('Dust')
        color, hold, frameLevel, celebrateLevel = COLORS.grey, HOLD.dust, 0, nil
    end
    if title == '' then
        title = card.n
    end
    -- a rare item (a grade) is drawn as the inventory draws it; a prize
    -- with only a table tier (points, potions) keeps its own picture
    local rare = p.g > 0 and kind ~= 'mimic' and kind ~= 'dust'
    local shader = rare and p.sh or ''
    if rare and shader == '' then
        shader = 'Rarity - ' .. LEVELS[p.g].key:gsub('^%l', string.upper)
    end
    setPicture(card, item, p.c, rare and p.g or nil, shader, p.ic)
    if card.scene and p.m > 0 then
        ui(card, 'item'):setVisible(false)
        ui(card, 'mount'):setOutfit({ type = p.m })
        ui(card, 'mount'):setVisible(true)
        item = 0
    end
    card.shownItem = item
    setFrame(card, frameLevel, (kind == 'up' and card.ok <= 0 or rare) and p.sh or nil)
    setLine(card, 'line1', title, color)
    if kind ~= 'up' and kind ~= 'mimic' then
        if card.scene then
            setLine(card, 'line2', Scene.note(card, level))
        else
            setLine(card, 'line2', card.oddsText or '')
        end
    end
    card.title = title
    card.landed = true
    if card.scene then
        layout(card)
    end
    -- a landed card is what can be clicked (gz) and hovered (the item)
    slot:setPhantom(false)
    setTooltip(card, title)
    if celebrateLevel and (not again or celebrateLevel > (card.shownLevel or -1)) then
        clearEffects(card)
        celebrate(card, celebrateLevel, hold)
        card.shownLevel = celebrateLevel
    end
    fadeSteps(card, now, hold)
    sortSteps(card)
end

-- what the card shows from its arrival to its result
local function buildTimeline(card)
    local T = card.T
    local kind = card.kind
    if card.scene then
        Scene.steps(card)
        -- (a case that fell ends by itself: it is in the backpack)
        addStep(card, T, function()
            if card.found then
                kill(card)
            else
                land(card, false)
            end
        end)
        sortSteps(card)
        return
    end
    -- appear: what is opened and its name, faded in in three steps
    addStep(card, 0, function()
        card.widget:setOpacity(0.35)
        if kind == 'up' then
            local before = LEVELS[card.beforeLevel].key
            local shader = card.ok <= 0 and card.p.sh ~= '' and card.p.sh or (before and ('Rarity - ' .. before:gsub('^%l', string.upper))) or nil
            setPicture(card, card.p.i, 1, card.beforeLevel > 0 and card.beforeLevel or nil, shader)
            setFrame(card, card.beforeLevel, card.ok <= 0 and card.p.sh or nil)
            setLine(card, 'line2', card.percent)
        else
            setPicture(card, card.box, 1, nil, nil)
            setFrame(card, card.box > 0 and 0 or nil, nil)
        end
        setLine(card, 'line1', card.n, COLORS.title)
    end)
    addStep(card, 60, function() card.widget:setOpacity(0.7) end)
    addStep(card, 120, function() card.widget:setOpacity(1) end)
    local from = math.min(450, math.floor(T * 0.12))
    if kind == 'up' then
        -- the chance fills in, then the needle swings and slows down onto
        -- where the roll fell (inside the green: success)
        local inner = card.S - 2
        local zone = math.floor(inner * card.odds / 100 + 0.5)
        for j = 1, 3 do
            addStep(card, from + (j - 1) * 80, function()
                ui(card, 'zone'):setWidth(math.floor(zone * j / 3 + 0.5))
            end)
        end
        -- full sweeps end to end at first, each narrower, closing on the roll
        local final = card.needleFraction
        local times = spinTimes(from + 300, T)
        for i, at in ipairs(times) do
            local d = 0.78 ^ (i - 1)
            local side = (i % 2 == 1) and 1 or -1
            local x = math.max(0, math.min(1, 0.5 + (final - 0.5) * (1 - d) + side * d * 0.5))
            addStep(card, at, function()
                local needle = ui(card, 'needle')
                needle:setVisible(true)
                needle:setMarginLeft(1 + math.floor(x * (inner - 1) + 0.5))
            end)
        end
        card.needleAt = 1 + math.floor(final * (inner - 1) + 0.5)
    elseif #card.cells > 0 then
        -- the prizes go by, slower and slower (an icon-only card stays still)
        local times = spinTimes(from, T)
        for i, at in ipairs(times) do
            local cell = card.cells[(i - 1) % #card.cells + 1]
            addStep(card, at, function()
                if card.compact then
                    return
                end
                local level = clampLevel(cell.t - 1)
                setPicture(card, cell.i, 1, nil, nil)
                setFrame(card, level, nil)
            end)
        end
    end
    if kind == 'mimic' then
        -- the chest shudders before it bites
        for i, dx in ipairs({ 2, -2, 2, -1 }) do
            addStep(card, T - 400 + i * 80, function()
                ui(card, 'slot'):setMarginLeft(math.floor(dx * card.s + 0.5))
            end)
        end
    end
    addStep(card, T, function()
        land(card, false)
    end)
    sortSteps(card)
end

local function textWidth(card, texts)
    local label = ui(card, 'line1')
    local widest = 0
    for _, text in ipairs(texts) do
        if text and text ~= '' then
            label:setText(fit(label, text))
            widest = math.max(widest, label:getTextSize().width)
        end
    end
    label:setText('')
    return widest
end

local MAX_RETRIES, RETRY_MS = 8, 120

local attach
attach = function(card, tries)
    card.retryEvent = nil
    if card.dead then
        return
    end
    local creature = g_map.getCreatureById(card.id)
    if not alive(creature) then
        destroyCard(card)
        return
    end
    local widget = g_ui.createWidget(card.scene and 'RevealScene' or 'RevealCard')
    widget:setId('reveal_' .. card.id)
    widget:setOpacity(0)
    creature:attachWidget(widget)
    if not widget:getParent() then
        -- right after the login the map is not drawn yet and takes no
        -- widget: once more in a moment (the timeline keeps its clock)
        widget:destroy()
        if tries < MAX_RETRIES then
            card.retryEvent = scheduleEvent(function()
                attach(card, tries + 1)
            end, RETRY_MS)
        else
            destroyCard(card)
        end
        return
    end
    card.widget = widget
    card.textWidth = textWidth(card, { card.n, card.p.l, card.oddsText, card.percent, card.kind == 'up' and tr('Failed') or nil,
        card.kind == 'up' and tr('Broke!') or nil, card.kind == 'mimic' and tr('Mimic!') or nil })
    ui(card, 'slot').onClick = function()
        tryGz(card)
    end
    setMarks(card)
    layout(card)
    card.laidOut = true
    rank()
    run(card)
end

-- ---------------------------------------------------------------------------
-- which cards are full: the nearest FULL_CARDS (his own first)
-- ---------------------------------------------------------------------------

-- two full cards side by side (openers a tile or two apart on about the
-- same row) would cross their texts: first they lean apart sideways (at
-- most half a tile each, so each still stands over its owner), then the
-- later one goes up only as far as needed to clear the other (its slot and
-- its text are boxes of their own). Worked out only when the set of cards
-- changes, never per frame.
local function boxes(card, cx, cy, lift)
    local top = cy + card.top - lift
    if card.scene then
        local half = card.widget:getWidth() / 2
        return { { cx - half, top, cx + half, top + card.widget:getHeight() } }
    end
    local S = card.S
    local textTop = top + S + (card.kind == 'up' and 7 or 1)
    local textHeight = 14 + (card.line2 and 12 or 0)
    local half = math.max(card.textWidth, S) / 2
    return {
        { cx - S / 2, top, cx + S / 2, top + S },
        { cx - half, textTop, cx + half, textTop + textHeight },
    }
end

local function crosses(a, b)
    for _, p in ipairs(a) do
        for _, q in ipairs(b) do
            if p[1] < q[3] + 1 and q[1] < p[3] + 1 and p[2] < q[4] + 2 and q[2] < p[4] + 2 then
                return true
            end
        end
    end
    return false
end

stagger = function(list)
    local tile = tileScale() * 32
    local maxNudge = math.floor(tile / 2)
    local entries = {}
    for _, card in ipairs(list) do
        local creature = card.widget and not card.compact and not card.under and g_map.getCreatureById(card.id)
        local pos = creature and creature:getPosition()
        if pos then
            entries[#entries + 1] = { card = card, x = pos.x * tile, y = pos.y * tile, nudge = 0, lift = 0 }
        end
    end
    table.sort(entries, function(a, b)
        if a.x ~= b.x then
            return a.x < b.x
        end
        return a.card.t0 < b.card.t0
    end)
    -- sideways: each pair of neighbours on about the same row leans apart
    for i = 2, #entries do
        local a, b = entries[i - 1], entries[i]
        if math.abs(a.y - b.y) <= tile then
            local need = (math.max(a.card.textWidth, a.card.S) + math.max(b.card.textWidth, b.card.S)) / 2 + 12 - ((b.x + b.nudge) - (a.x + a.nudge))
            if need > 0 then
                local left = math.min(maxNudge + a.nudge, math.ceil(need / 2))
                a.nudge = a.nudge - left
                b.nudge = math.min(maxNudge, b.nudge + (need - left))
            end
        end
    end
    -- upwards: the least lift (in small steps) that clears every card placed
    local placed = {}
    for _, entry in ipairs(entries) do
        local card = entry.card
        local limit = card.widget:getHeight() + 4
        while entry.lift < limit do
            local mine = boxes(card, entry.x + entry.nudge, entry.y, entry.lift)
            local clear = true
            for _, other in ipairs(placed) do
                if crosses(mine, boxes(other.card, other.x + other.nudge, other.y, other.lift)) then
                    clear = false
                    break
                end
            end
            if clear then
                break
            end
            entry.lift = entry.lift + 4
        end
        placed[#placed + 1] = entry
    end
    for _, card in ipairs(list) do
        card.newLift, card.newNudge = 0, 0
    end
    for _, entry in ipairs(entries) do
        entry.card.newLift, entry.card.newNudge = math.floor(entry.lift), math.floor(entry.nudge)
    end
    for _, card in ipairs(list) do
        if card.widget and ((card.lift or 0) ~= card.newLift or (card.nudge or 0) ~= card.newNudge) then
            card.lift, card.nudge = card.newLift, card.newNudge
            card.widget:setMarginTop(card.top - card.lift)
            card.widget:setMarginLeft(-math.floor(card.widget:getWidth() / 2) + card.nudge)
            card.centreY = card.top - card.lift + (card.slotTop or 0) + card.S / 2
        end
    end
end

rank = function()
    local player = localPlayer()
    local here = player and player:getPosition()
    local list = {}
    for _, card in pairs(cards) do
        if not card.dead then
            local creature = g_map.getCreatureById(card.id)
            card.dist = card.own and -1 or distance(here, creature and creature:getPosition())
            list[#list + 1] = card
        end
    end
    table.sort(list, function(a, b)
        if a.dist ~= b.dist then
            return a.dist < b.dist
        end
        return a.t0 > b.t0
    end)
    for i = #list, MAX_CARDS + 1, -1 do
        destroyCard(list[i])
        list[i] = nil
    end
    for i, card in ipairs(list) do
        setCompact(card, i > FULL_CARDS)
    end
    stagger(list)
end

-- ---------------------------------------------------------------------------
-- the messages
-- ---------------------------------------------------------------------------

local function parsePrize(p)
    if type(p) ~= 'table' then
        return nil
    end
    return {
        i = math.max(0, math.floor(tonumber(p.i) or 0)),
        c = math.max(1, math.floor(tonumber(p.c) or 1)),
        t = math.max(0, math.min(6, math.floor(tonumber(p.t) or 0))),
        g = clampLevel(p.g),
        sh = type(p.sh) == 'string' and p.sh or '',
        l = cut(type(p.l) == 'string' and p.l or '', 28),
        ic = type(p.ic) == 'string' and p.ic or nil,
        m = math.max(0, math.floor(tonumber(p.m) or 0)),
    }
end

local function better(a, b)
    local la, lb = levelOf(a), levelOf(b)
    if la ~= lb then
        return la > lb
    end
    return a.t > b.t
end

function handlers.show(data)
    local id, r = tonumber(data.id), tonumber(data.r)
    local kind = data.k
    local prize = parsePrize(data.p)
    local player = localPlayer()
    if not id or not r or not KINDS[kind] or not prize or not player then
        return
    end
    local own = id == player:getId()
    if not own and not option('show') then
        return
    end
    local creature = g_map.getCreatureById(id)
    local here, there = player:getPosition(), creature and creature:getPosition()
    if not alive(creature) or not here or there.z ~= here.z then
        return
    end
    if cards[id] then
        destroyCard(cards[id])
    end
    local cells = {}
    if type(data.cells) == 'table' then
        for _, cell in ipairs(data.cells) do
            if #cells >= (Scene.KINDS[kind] and 40 or 8) then
                break
            end
            if type(cell) == 'table' and tonumber(cell[1]) then
                cells[#cells + 1] = { i = math.floor(tonumber(cell[1])), t = tonumber(cell[2]) or 1, c = type(cell[3]) == 'string' and cell[3] or nil }
            end
        end
    end
    local k, dim = tileScale()
    -- the slot keeps the kit's 34 px (crisp, smaller than a tile at the
    -- usual zooms) and doubles only on a map drawn 2.25x or more
    local s = k >= 2.25 and 2 or 1
    local dx, dy = displacement(creature)
    local card = {
        id = id, r = r, kind = kind, own = own, p = prize, cells = cells,
        box = math.max(0, math.floor(tonumber(data.box) or 0)),
        n = cut(type(data.n) == 'string' and data.n or '', 24),
        odds = tonumber(data.odds), ok = tonumber(data.ok) or 1,
        t0 = g_clock.millis(), T = math.max(POP_MS, math.min(10000, tonumber(data.ms) or 0)),
        k = k, s = s, S = math.floor(34 * s + 0.5), dx = dx, dy = dy,
        steps = {}, next = 1, effects = {}, more = 0, gz = 0, textWidth = 0,
    }
    if Scene.KINDS[kind] then
        Scene.fill(card, data)
        if levelOf(prize) >= 3 then
            card.oddsText = oddsText(card.odds)
        end
    elseif kind == 'up' then
        local odds = math.max(0, math.min(100, card.odds or 0))
        card.odds = odds
        card.percent = percent(odds)
        card.line2 = true
        -- the item's grade before the roll: one under a success's
        local level = levelOf(prize)
        card.beforeLevel = card.ok > 0 and math.max(0, level - 1) or level
        local f = odds / 100
        if card.ok > 0 then
            card.needleFraction = f * (0.25 + math.random() * 0.55)
        elseif card.ok == 0 then
            card.needleFraction = f + (1 - f) * (0.2 + math.random() * 0.55)
        else
            card.needleFraction = 0.97
        end
    elseif kind ~= 'mimic' and kind ~= 'dust' and levelOf(prize) >= 4 then
        card.oddsText = oddsText(card.odds)
        card.line2 = card.oddsText ~= nil
    elseif kind == 'mimic' then
        card.line2 = prize.l ~= ''
        -- (ms 0: long enough to see the chest shudder before it bites)
        card.T = math.max(card.T, 1200)
    end
    -- in the map's top rows the card hangs under his feet
    if dim and here then
        local row = there.y - (here.y - math.floor(dim.height / 2))
        local height = card.scene and Scene.height(card) or card.S + 15 + (card.line2 and 18 or 0)
        card.under = row * k * 32 - (dy + 2) * k < NAME_ROOM + height
    end
    cards[id] = card
    buildTimeline(card)
    attach(card, 0)
end

function handlers.more(data)
    local card = cards[tonumber(data.id) or -1]
    if not card or card.dead or card.r ~= tonumber(data.r) then
        return
    end
    card.more = math.max(card.more + 1, math.floor(tonumber(data.more) or 0))
    local prize = parsePrize(data.p)
    local improved = prize and better(prize, card.p)
    if improved then
        card.p = prize
        -- (no odds come with a fold: the card's own were the first prize's)
        card.oddsText = nil
    end
    if card.widget then
        setMarks(card)
    end
    -- landed: the best so far takes its place and the card stays up its time
    -- again (a card still spinning lands on it by itself)
    if card.landed and card.widget then
        truncate(card)
        card.widget:setOpacity(1)
        land(card, true)
        run(card)
    end
end

function handlers.gz(data)
    local id, from = tonumber(data.id), tonumber(data.from)
    local card = id and cards[id]
    if card and not card.dead and card.r == tonumber(data.r) and card.widget then
        card.gz = math.max(card.gz, math.floor(tonumber(data.n) or 0))
        setMarks(card)
    end
    if from then
        popGz(from)
    end
end

local function onOpcode(protocol, opcode, buffer)
    if type(buffer) ~= 'string' or #buffer == 0 or #buffer > 8192 then
        return
    end
    local ok, data = pcall(json.decode, buffer)
    if not ok or type(data) ~= 'table' or type(data.a) ~= 'string' then
        return
    end
    local handler = handlers[data.a]
    if not handler then
        return -- an action of a later version
    end
    local fine, err = pcall(handler, data)
    if not fine and not handlerFailed then
        -- once a session, never per message (the browser's log is the page's)
        handlerFailed = true
        g_logger.warning('[game_reveal] ' .. tostring(err))
    end
end

-- ---------------------------------------------------------------------------
-- "gz!" over the clicker
-- ---------------------------------------------------------------------------

local function dropPop(id)
    local pop = pops[id]
    if not pop then
        return
    end
    pops[id] = nil
    pop.dead = true
    if pop.event then
        removeEvent(pop.event)
    end
    if pop.widget and not pop.widget:isDestroyed() then
        pop.widget:destroy()
    end
end

popGz = function(id)
    local creature = g_map.getCreatureById(id)
    local player = localPlayer()
    local here = player and player:getPosition()
    if not alive(creature) or not here or creature:getPosition().z ~= here.z then
        return
    end
    dropPop(id)
    local widget = g_ui.createWidget('RevealGz')
    widget:setId('revealgz_' .. id)
    widget:recursiveGetChildById('text'):setText('gz!')
    widget:setOpacity(0)
    creature:attachWidget(widget)
    if not widget:getParent() then
        widget:destroy()
        return
    end
    -- over his name, or over his own card when he has one up
    local card = cards[id]
    local top = -(NAME_ROOM + widget:getHeight())
    if card and card.widget and not card.dead and not card.under then
        top = card.top - widget:getHeight() - 2
    end
    widget:setMarginLeft(-math.floor(widget:getWidth() / 2))
    widget:setMarginTop(top)
    local pop = { widget = widget, t0 = g_clock.millis(), steps = {}, next = 1 }
    pops[id] = pop
    addStep(pop, 0, function() widget:setOpacity(0.5) end)
    addStep(pop, 60, function() widget:setOpacity(1) end)
    addStep(pop, 250, function() widget:setMarginTop(top - 2) end)
    addStep(pop, 500, function() widget:setMarginTop(top - 4) end)
    addStep(pop, 900, function() widget:setOpacity(0.6) end)
    addStep(pop, 1050, function() widget:setOpacity(0.3) end)
    addStep(pop, 1200, function() dropPop(id) end)
    run(pop)
end

-- ---------------------------------------------------------------------------
-- hello, options, the game's events
-- ---------------------------------------------------------------------------

function sendHello()
    if helloEvent then
        removeEvent(helloEvent)
        helloEvent = nil
    end
    local protocol = g_game.isOnline() and g_game.getProtocolGame()
    if not protocol then
        return
    end
    protocol:sendExtendedJSONOpcode(OPCODE, { a = 'hello', v = VERSION, show = option('show') and 1 or 0, share = option('share') and 1 or 0 })
end

-- client_options calls this when "show" or "share" changes (and once while
-- it loads, before the game: nothing is sent then)
function onOption(which, value)
    overrides[which] = value and true or false
    if which == 'show' and not value then
        local player = localPlayer()
        for id, card in pairs(cards) do
            if not (player and id == player:getId()) then
                destroyCard(card)
            end
        end
    end
    if g_game.isOnline() then
        -- one hello for a burst of changes (the server takes 4 a second)
        if helloEvent then
            removeEvent(helloEvent)
        end
        helloEvent = scheduleEvent(sendHello, 300)
    end
end

local function clear()
    for _, card in pairs(cards) do
        destroyCard(card)
    end
    cards = {}
    for id in pairs(pops) do
        dropPop(id)
    end
    pops = {}
end

local function onGameStart()
    if helloEvent then
        removeEvent(helloEvent)
    end
    helloEvent = scheduleEvent(sendHello, g_game.spreadDelay(300, 2000))
end

local function onGameEnd()
    if helloEvent then
        removeEvent(helloEvent)
        helloEvent = nil
    end
    clear()
end

-- gone, a floor away (a teleport is a disappear here too) or dead
local function onCreatureGone(creature)
    local id = creature and creature:getId()
    if not id then
        return
    end
    if cards[id] then
        kill(cards[id])
    end
    dropPop(id)
end

-- the player changed floor: the cards of the floor he left go
local function onPlayerMove(player, newPos, oldPos)
    if newPos and oldPos and newPos.z == oldPos.z then
        return
    end
    for id, card in pairs(cards) do
        if not card.own then
            destroyCard(card)
        end
    end
    rank()
end

-- the light behind a big prize while it opens in steps
local function beam(card, ms)
    if card.compact then
        return
    end
    local side = 104
    effectOn(card, 'beam4', side, side, side / 2, side * 240 / 256, 16 - card.dx, 30 - card.dy, {
        onTop = false, order = DRAW_CREATURES, ms = ms, additive = true,
        curves = {
            [CURVE_OPACITY] = { { 0, 0 }, { ms * 0.5, .5, EASE_IN_OUT }, { ms, 1, EASE_IN } },
            [CURVE_SCALE] = { { 0, .4 }, { ms, 1.1, EASE_OUT } },
        },
    })
end

function init()
    Scene.setup({
        addStep = addStep, setLine = setLine, setPicture = setPicture, frame = gradeFrame, pictureOf = pictureOf,
        levelOf = levelOf, gradeColor = gradeColor, relayout = layout, beam = beam,
    })
    g_ui.importStyle('reveal')
    registerEffects()
    ProtocolGame.registerExtendedOpcode(OPCODE, onOpcode)
    connect(Creature, { onDisappear = onCreatureGone, onDeath = onCreatureGone })
    connect(LocalPlayer, { onPositionChange = onPlayerMove })
    connect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
    if g_game.isOnline() then
        onGameStart()
    end
end

function terminate()
    disconnect(Creature, { onDisappear = onCreatureGone, onDeath = onCreatureGone })
    disconnect(LocalPlayer, { onPositionChange = onPlayerMove })
    disconnect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
    ProtocolGame.unregisterExtendedOpcode(OPCODE)
    onGameEnd()
    unregisterEffects()
end

-- ---------------------------------------------------------------------------
-- developer demo (console only): fake messages through the same handler
-- ---------------------------------------------------------------------------

-- the server's own messages, captured live (SERVER_NOTES, 2026-12-05);
-- UTF-8 as it sends them. demo() changes only the opener, the serial and,
-- when a level is asked, the prize
local SAMPLES = {
    shop = '{"cells":[[37110,3],[3377,3],[37110,3],[34109,6],[37110,4],[3377,3],[37110,4],[37110,3]],"r":2,"box":24875,"odds":22.5,"near":1,"a":"show","id":0,"ms":5200,"k":"shop","v":1,"p":{"g":3,"t":4,"c":1,"i":3282,"l":"morning star","sh":"Rarity - Epic - None"},"n":"Ba\195\186 de Ouro"}',
    chest = '{"cells":[[3289,2],[28552,2],[37110,2],[3565,2],[37110,2],[3327,3],[3293,4],[37110,4]],"r":3,"box":7160,"odds":13,"near":1,"a":"show","id":0,"ms":5200,"k":"chest","v":1,"p":{"g":0,"t":3,"c":2,"i":9173,"l":"2 Po\195\167\195\181es de XP","sh":""},"n":"Ba\195\186 de Prata"}',
    dust = '{"cells":[[3404,4],[37110,2],[0,3],[3290,4],[3405,5],[0,3],[9173,3],[3353,2]],"r":4,"box":7160,"odds":5,"near":1,"a":"show","id":0,"ms":5200,"k":"dust","v":1,"p":{"g":0,"t":1,"c":1,"i":3031,"l":"Poeira (5.000 gold)","sh":""},"n":"Ba\195\186 de Prata"}',
    mimic = '{"cells":[],"r":5,"box":2472,"odds":8,"near":1,"a":"show","id":0,"ms":0,"k":"mimic","v":1,"p":{"g":0,"t":0,"c":1,"i":0,"l":"Pale Lizard Templar","sh":""},"n":"Ba\195\186 de Madeira"}',
    up = '{"cells":[],"r":12,"box":3351,"odds":15,"near":1,"a":"show","id":0,"ms":3000,"ok":-1,"k":"up","v":1,"p":{"g":4,"t":5,"c":1,"i":3351,"l":"steel helmet","sh":"Rarity - Legendary - Mortifer"},"n":"Roleta: Mythicus"}',
    scroll = '{"cells":[],"r":20,"box":28488,"odds":32,"near":1,"a":"show","id":0,"ms":0,"k":"scroll","v":1,"p":{"g":2,"t":3,"c":1,"i":3351,"l":"steel helmet","sh":"Rarity - Rare - None"},"n":"Pergaminho de Raridade"}',
    asc = '{"cells":[],"r":21,"box":19132,"near":1,"a":"show","id":0,"ms":0,"k":"asc","v":1,"p":{"g":3,"t":4,"c":1,"i":3351,"l":"steel helmet","sh":"Rarity - Epic - None"},"n":"Pergaminho de Ascens\195\163o"}',
    bag = '{"cells":[],"r":22,"box":39546,"near":1,"a":"show","id":0,"ms":0,"k":"bag","v":1,"p":{"g":5,"t":6,"c":1,"i":3430,"l":"copper shield","sh":"Rarity - Mythic - None"},"n":"Bag of Mythical"}',
}
-- a prize of each level for the chests, and the table's chance of it
local DEMO_PRIZES = {
    [0] = { i = 3271, t = 1, g = 0, l = 'spike sword' },
    [1] = { i = 3280, t = 2, g = 1, l = 'fire sword', sh = 'Rarity - Uncommon - None' },
    [2] = { i = 0, t = 3, g = 0, l = '+150 Hunt Points' },
    [3] = { i = 3071, t = 4, g = 3, l = 'wand of inferno', sh = 'Rarity - Epic - Igneus' },
    [4] = { i = 3288, t = 5, g = 4, l = 'magic sword', sh = 'Rarity - Legendary - None' },
    [5] = { i = 3296, t = 6, g = 5, l = 'warlord sword', sh = 'Rarity - Mythic - Sacer' },
}
local DEMO_ODDS = { [0] = 20, 12, 6, 3.5, 0.5, 0.1 }

local function feed(message)
    onOpcode(nil, OPCODE, type(message) == 'string' and message or json.encode(message))
end

local function demoTarget(who)
    local player = localPlayer()
    if not player then
        return nil
    end
    if type(who) == 'number' then
        return who
    end
    if who == 'near' then
        local best, bestDist
        for _, creature in ipairs(g_map.getSpectators(player:getPosition(), false) or {}) do
            local d = distance(player:getPosition(), creature:getPosition())
            if not creature:isLocalPlayer() and alive(creature) and creature:getPosition().z == player:getPosition().z and (not bestDist or d < bestDist) then
                best, bestDist = creature, d
            end
        end
        return best and best:getId() or nil
    end
    return player:getId()
end

function demoPrize(level)
    local base = DEMO_PRIZES[clampLevel(level)]
    return { i = base.i, c = 1, t = base.t, g = base.g, sh = base.sh or '', l = base.l }
end

-- kind and level as in demo(); `id` the opener
function demoMessage(kind, level, id)
    demoSerial = demoSerial + 1
    local message = json.decode(SAMPLES[kind] or SAMPLES.shop)
    message.id, message.r = id, -demoSerial
    level = tonumber(level)
    if level and (kind == 'shop' or kind == 'chest') then
        message.p = demoPrize(level)
        message.odds = DEMO_ODDS[clampLevel(level)]
    elseif level and kind == 'up' then
        -- 1 success (the helmet becomes Mythicus), 0 failed, -1 broke
        message.ok = level > 0 and 1 or level
        if level > 0 then
            message.p.g, message.p.t, message.p.sh = 5, 6, 'Rarity - Mythic - None'
        end
    elseif level and kind == 'scroll' then
        local names = { 'Uncommon', 'Rare', 'Epic', 'Legendary', 'Mythic' }
        local g = math.max(1, clampLevel(level))
        message.p.g, message.p.t, message.p.sh = g, g + 1, 'Rarity - ' .. names[g] .. ' - None'
        message.odds = ({ 40, 32, 18, 10, 0 })[g]
    end
    return message
end

function demo(kind, level, who)
    if not g_game.isOnline() or not KINDS[kind or 'chest'] then
        return nil
    end
    local id = demoTarget(who or 'me')
    if not id then
        return nil
    end
    local message = demoMessage(kind or 'chest', level, id)
    feed(message)
    return message.r, id
end

local DEMO_ALL = {
    { 'chest', 0 }, { 'chest', 1 }, { 'shop', 2 }, { 'shop', 3 }, { 'shop', 4 }, { 'shop', 5 },
    { 'up', 1 }, { 'up', 0 }, { 'up', -1 }, { 'mimic' }, { 'dust' }, { 'chest' }, { 'scroll', 5 }, { 'asc' }, { 'bag' },
}

function demoAll()
    for i, entry in ipairs(DEMO_ALL) do
        scheduleEvent(function()
            demo(entry[1], entry[2], (i % 2 == 0) and 'near' or 'me')
        end, math.floor((i - 1) / 2) * 11000 + (i % 2 == 0 and 400 or 0))
    end
end

-- the strip of a scene for the demo, as the server's
local function demoCells(count, make)
    local cells = {}
    for at = 1, count do
        cells[at] = make(at)
    end
    return cells
end

local DEMO_CASES = { 'Wands', 'Armas', 'Distance', 'Armaduras', 'Helmets', 'Legs', 'Botas', 'Escudos', 'Montarias', 'Utilidades' }

function demoFound(case, who)
    local id = demoTarget(who or 'me')
    if not id then
        return nil
    end
    demoSerial = demoSerial + 1
    local name = 'Caixa de ' .. DEMO_CASES[case or 1]
    feed({ a = 'show', v = 2, r = -demoSerial, id = id, k = 'found', box = 60229 + (case or 1), near = 1, ms = 4200, n = name, cells = {}, stop = 1, walk = 0,
        p = { i = 60229 + (case or 1), c = 1, t = 5, g = 0, sh = '', l = name } })
    return -demoSerial, id
end

function demoCrate(case, level, who)
    local id = demoTarget(who or 'me')
    if not id then
        return nil
    end
    demoSerial = demoSerial + 1
    level = clampLevel(level or 3)
    local strip = { { 28552, 2 }, { 37110, 2 }, { 9173, 3 }, { 3280, 2 }, { 3071, 3 }, { 0, 3, 'wildcards' }, { 3288, 5 }, { 0, 4, 'vip' }, { 3071, 4 } }
    local prize = demoPrize(level)
    feed({
        a = 'show', v = 2, r = -demoSerial, id = id, k = 'crate', box = 60229 + (case or 1), near = 1, ms = 7000,
        n = 'Caixa de ' .. DEMO_CASES[case or 1],
        cells = demoCells(34, function(at) return at == 30 and { prize.i, prize.t } or strip[math.random(#strip)] end),
        stop = 30, walk = level >= 4 and 3000 or 0, w = 'sword', odds = DEMO_ODDS[level], p = prize,
    })
    return -demoSerial, id
end

function demoQuest(level, who)
    local id = demoTarget(who or 'near')
    if not id then
        return nil
    end
    demoSerial = demoSerial + 1
    level = clampLevel(level or 0)
    local names = { 'Uncommon', 'Rare', 'Epic', 'Legendary', 'Mythic' }
    feed({
        a = 'show', v = 2, r = -demoSerial, id = id, k = 'quest', box = 3288, near = 1, ms = 3500, n = 'Quest: magic sword',
        cells = demoCells(26, function(at) return { 3288, at == 22 and level + 1 or math.random(1, 6) } end), stop = 22, walk = 0,
        odds = DEMO_ODDS[level], p = { i = 3288, c = 1, t = level + 1, g = level, l = 'magic sword', sh = level > 0 and 'Rarity - ' .. names[level] or '' },
    })
    return -demoSerial, id
end

function demoCrowd()
    local player = localPlayer()
    if not player then
        return
    end
    local count = 0
    for _, creature in ipairs(g_map.getSpectators(player:getPosition(), false) or {}) do
        if count < 7 and alive(creature) and creature:getPosition().z == player:getPosition().z then
            count = count + 1
            local id, level = creature:getId(), count % 6
            scheduleEvent(function()
                feed(demoMessage('shop', level, id))
            end, count * 150)
        end
    end
end

function demoFold()
    local r, id = demo('shop', 3, 'me')
    if not r then
        return
    end
    -- as the server: when each folded strip lands, the total and the best
    scheduleEvent(function()
        feed({ a = 'more', r = r, id = id, more = 1, p = demoPrize(3) })
    end, 6000)
    scheduleEvent(function()
        feed({ a = 'more', r = r, id = id, more = 3, p = demoPrize(5) })
    end, 7200)
end

function demoGz()
    local from = demoTarget('near')
    local newest
    for _, card in pairs(cards) do
        if not newest or card.t0 > newest.t0 then
            newest = card
        end
    end
    if newest and from then
        feed({ a = 'gz', r = newest.r, id = newest.id, from = from, n = newest.gz + 1 })
    end
end
