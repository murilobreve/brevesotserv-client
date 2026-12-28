-- The scenes of game_reveal: what everyone in view sees over a player's head
-- while it happens (the owner, 2026-12-27: "esse baú ele tem que ser aberto
-- apenas pela backpack ou pelo store, não é pela interface ... o que ele vê é
-- o que todo mundo vê também"). The opener's client and the others' draw the
-- same message to the same clock; there is no window and nothing to click.
--   "found"  a case a monster left ("uma animação bem legal ... diferente"):
--            it falls beside whoever killed it, in a burst of light of its own
--            colour, says what it is, rattles and goes into his backpack.
--   "crate"  one of those cases, opened with a key: it drops in, its lid opens, a
--            strip of prizes slides and stops ("tipo baú de CS"). A big prize
--            goes by as a closed golden card, and opens in steps, as FIFA's
--            packs do: its grade, what it is, then the prize ("é um lendário,
--            é uma weapon, é tal item").
--   "quest"  the rarity roulette of a quest's reward: the item in the grades
--            it may come in, and where it stopped ("mostrar se vai cair ou
--            não"). The one who did the quest has his own roulette on screen.
--
-- reveal.lua owns the card (its clock, its place over the head, the prize in
-- its frame, the effects, gz, the fade); this file has the chest, the strip
-- and the steps. The strip is a ring of a few cells, refilled as they come
-- in: one margin moves a frame (the browser build is slow).

Scene = { KINDS = { crate = true, quest = true, found = true } }

-- the cases monsters drop (tools/mythos-art/chests): their picture and colour
local CHESTS = {
    [60230] = { art = 'wand', color = '#c08cff' },
    [60231] = { art = 'weapon', color = '#ff6b62' },
    [60232] = { art = 'distance', color = '#5fe07c' },
    [60233] = { art = 'armor', color = '#6aa2ff' },
    [60234] = { art = 'helmet', color = '#f1f1f4' },
    [60235] = { art = 'legs', color = '#a9b6c9' },
    [60236] = { art = 'boots', color = '#e8c894' },
    [60237] = { art = 'shield', color = '#ff9650' },
    [60238] = { art = 'mount', color = '#d98a55' },
    [60239] = { art = 'utility', color = '#4fdcf2' },
    -- of the quest A Segunda Mensagem, opened without a key
    [60241] = { art = 'blackhole', color = '#ffb347', hole = true },
}
local SHEET = { width = 104, height = 118, row = 7, frames = 14 }

local CELL, GAP, SEEN, PAD = 34, 4, 5, 4
local LID_ROOM = 40        -- of the picture, over the shut case
local FRAME_MS = 30
local OVERLAP = 12          -- the strip covers the foot of the chest's picture
local SETTLE_MS = 400       -- stopped on the prize, before it comes out
local CHEST_AT, LID_AT, LID_MS, STRIP_AT = 0, 750, 75, 1300
local WALK_WORD, WALK_KIND, WALK_SHAKE = 350, 1300, 2350
local HOLD_MS = 4500        -- the prize stays at least this long
local CLOSED_TIER = 5       -- from this tier a chest's prize goes by closed

local WORDS = {
    sword = 'Sword', axe = 'Axe', club = 'Club', fist = 'Fist weapon', bow = 'Bow', crossbow = 'Crossbow', wand = 'Wand', rod = 'Rod',
    shield = 'Shield', spellbook = 'Spellbook', helmet = 'Helmet', armor = 'Body armor', legs = 'Leg armor', boots = 'Boots', ring = 'Ring',
    amulet = 'Amulet', equipment = 'Equipment', mount = 'New mount', scroll = 'Scroll', bag = 'Bag',
}
local GRADES = { 'Communis', 'Rarus', 'Praeclarus', 'Legendarius', 'Mythicus' }

local kit -- reveal.lua's helpers

function Scene.setup(helpers)
    kit = helpers
end

local function ui(card, id)
    return card.widget:recursiveGetChildById(id)
end

local function round(value)
    return math.floor(value + 0.5)
end

local function sound(card, name, gain)
    -- (the opener's in full, a neighbour's low, a far one's not at all)
    if not (MythosSound and MythosSound.play) or not card.own and (card.compact or (card.dist or 99) > 5) then
        return
    end
    MythosSound.play(name, card.own and gain or gain * 0.4)
end

-- ---------------------------------------------------------------------------
-- the message, and the sizes
-- ---------------------------------------------------------------------------

---What a scene adds to the card (handlers.show): the strip, the chest.
function Scene.fill(card, data)
    card.scene = true
    card.stop = math.max(1, math.min(#card.cells, math.floor(tonumber(data.stop) or 1)))
    card.walk = math.max(0, math.min(10000, tonumber(data.walk) or 0))
    card.word = WORDS[data.w]
    card.found = card.kind == 'found'
    card.chest = card.kind ~= 'quest' and (CHESTS[card.box] or CHESTS[60230]) or nil
    card.color = card.chest and card.chest.color or nil
    card.line2 = true
    -- the prize comes at T; a big one opens in steps before
    card.strikes = card.T
    card.T = card.T + card.walk
    card.S = round(34 * (card.s + 1))
    -- the chest follows the map's zoom, in quarters
    card.chestScale = card.chest and math.max(0.75, math.min(2, math.floor(card.k / 1.5 * 4 + 0.5) / 4)) or 0
    if card.found then
        -- (the owner, of the first one: "uns 30% menor")
        card.chestScale = 0.7 * math.min(2, card.chestScale + 0.25)
    end
end

-- the places of the parts, from the widget's top: { chest, strip, slot, text, height }
local function places(card)
    if card.found then
        -- no strip nor slot: what it is, over the case (its picture has the
        -- room of the open lid there)
        local lines = 22 + 14
        local over = math.max(0, round(lines - LID_ROOM * card.chestScale))
        return round(SHEET.height * card.chestScale), over, 0, math.max(0, round(LID_ROOM * card.chestScale - lines)), over + round(SHEET.height * card.chestScale), 0
    end
    local cell = CELL * card.s
    local stripHeight = cell + 2 * PAD
    local chest = card.chest and round(SHEET.height * card.chestScale) or 0
    local strip = card.chest and chest - OVERLAP or math.max(0, round((card.S - stripHeight) / 2))
    local slot = strip + round((stripHeight - card.S) / 2)
    local text = slot + card.S + 1
    return chest, strip, slot, text, text + 14 + 12, stripHeight
end

function Scene.height(card)
    return (select(5, places(card)))
end

local function stripWidth(card)
    return SEEN * (CELL * card.s + GAP) + GAP
end

---The scene's half of layout(): the sizes, and what an icon-only card hides.
---Returns the widget's width and height, and where the slot is in it.
function Scene.layout(card, compactSize)
    local slot = ui(card, 'slot')
    local full = not card.compact
    local shown = (card.landed or card.closed) and not card.found
    if not full then
        slot:setSize({ width = compactSize, height = compactSize })
        slot:setMarginTop(0)
        slot:setVisible(true)
        for _, id in ipairs({ 'chest', 'strip', 'line1', 'line2', 'word', 'gz', 'shade', 'rays', 'glow', 'ring' }) do
            ui(card, id):setVisible(false)
        end
        ui(card, 'icon'):setSize({ width = compactSize - 2, height = compactSize - 2 })
        return compactSize + 2 * 30, compactSize, 0
    end
    local _, stripTop, slotTop, textTop, height, stripHeight = places(card)
    slot:setSize({ width = card.S, height = card.S })
    slot:setMarginTop(slotTop)
    slot:setVisible(shown == true)
    ui(card, 'icon'):setSize({ width = card.S - 4, height = card.S - 4 })
    local chest = ui(card, 'chest')
    chest:setVisible(card.chest ~= nil)
    if card.chest then
        chest:setSize({ width = round(SHEET.width * card.chestScale), height = round(SHEET.height * card.chestScale) })
    end
    local strip = ui(card, 'strip')
    strip:setHeight(stripHeight)
    strip:setMarginTop(stripTop)
    strip:setVisible(card.running == true)
    ui(card, 'belt'):setMarginTop(PAD)
    ui(card, 'belt'):setHeight(stripHeight - 2 * PAD)
    ui(card, 'line1'):setMarginTop(textTop)
    ui(card, 'word'):setMarginTop(textTop - 2)
    ui(card, 'line1'):setVisible(not card.closed and not card.found)
    ui(card, 'line2'):setVisible(not card.closed)
    ui(card, 'line2'):setMarginTop(card.found and 6 or -2)
    ui(card, 'word'):setVisible(card.closed == true or card.found)
    ui(card, 'gz'):setVisible(true)
    if card.found then
        local word = ui(card, 'word')
        word:setText(card.n)
        return math.max(stripWidth(card), word:getTextSize().width + 12), height, slotTop
    end
    return math.max(stripWidth(card), card.textWidth + 8, card.S + 60), height, slotTop
end

-- ---------------------------------------------------------------------------
-- the strip
-- ---------------------------------------------------------------------------

local function fillCell(card, cell, entry)
    local level = math.max(0, math.min(5, (entry.t or 1) - 1))
    local item, icon, frame = cell:getChildById('item'), cell:getChildById('icon'), cell:getChildById('frame')
    local closed = card.kind == 'crate' and entry.t >= CLOSED_TIER
    local picture = closed and '/game_reveal/images/closed' or kit.pictureOf(entry.i, entry.c)
    icon:setVisible(picture ~= nil)
    item:setVisible(picture == nil)
    if picture then
        icon:setImageSource(picture)
    else
        item:setItemId(entry.i)
    end
    kit.frame(frame, closed and 4 or level)
end

local function moveStrip(card, offset)
    local size = CELL * card.s + GAP
    local first = math.floor((offset - GAP) / size)
    for n = first, first + SEEN + 1 do
        local entry = card.cells[n + 1]
        local cell = card.ring[n % (SEEN + 2) + 1]
        if cell.at ~= n then
            cell.at = n
            cell.widget:setVisible(entry ~= nil)
            if entry then
                fillCell(card, cell.widget, entry)
                cell.widget:setMarginLeft(GAP + n * size)
            end
        end
    end
    ui(card, 'belt'):setMarginLeft(-round(offset))
end

function Scene.stop(card)
    if card.loop then
        removeEvent(card.loop)
        card.loop = nil
    end
end

local function startStrip(card, from, to)
    if card.compact or #card.cells == 0 then
        return
    end
    local size, width = CELL * card.s + GAP, stripWidth(card)
    local belt = ui(card, 'belt')
    belt:setWidth(#card.cells * size + GAP)
    card.ring = {}
    for i = 1, SEEN + 2 do
        local widget = g_ui.createWidget('RevealCell', belt)
        widget:addAnchor(AnchorTop, 'parent', AnchorTop)
        widget:addAnchor(AnchorLeft, 'parent', AnchorLeft)
        widget:setSize({ width = CELL * card.s, height = CELL * card.s })
        card.ring[i] = { widget = widget }
    end
    card.running = true
    local strip = ui(card, 'strip')
    strip:setWidth(2)
    strip:setVisible(true)
    local middle = GAP + (card.stop - 1) * size + CELL * card.s / 2 - width / 2
    local target = middle + (math.random() - 0.5) * CELL * card.s * 0.7
    local lastUnder, lastTick = 0, 0
    Scene.stop(card)
    card.loop = cycleEvent(function()
        if card.dead or not card.widget or card.widget:isDestroyed() or card.compact then
            Scene.stop(card)
            return
        end
        local now = g_clock.millis() - card.t0
        strip:setWidth(math.min(width, math.max(2, round(width * (now - from) / 180))))
        local offset
        if now < to then
            offset = target * (1 - (1 - math.max(0, now - from) / (to - from)) ^ 3)
            local under = math.floor((offset + width / 2) / size)
            if under ~= lastUnder and now - lastTick >= 70 then
                lastUnder, lastTick = under, now
                sound(card, 'tick', 0.35)
            end
        else
            local t = math.min(1, (now - to) / 200)
            offset = target + (middle - target) * t
            if t >= 1 then
                Scene.stop(card)
            end
        end
        moveStrip(card, offset)
    end, FRAME_MS)
end

local function hideStrip(card)
    Scene.stop(card)
    card.running = false
    ui(card, 'strip'):setVisible(false)
    ui(card, 'belt'):destroyChildren()
    card.ring = nil
end

-- ---------------------------------------------------------------------------
-- the steps
-- ---------------------------------------------------------------------------

local function chestFrame(card, frame)
    local at = frame - 1
    ui(card, 'chest'):setImageClip({ x = (at % SHEET.row) * SHEET.width, y = math.floor(at / SHEET.row) * SHEET.height, width = SHEET.width, height = SHEET.height })
end

local function setWord(card, text, color)
    local word = ui(card, 'word')
    word:setText(text)
    word:setColor(color)
end

-- the closed card where the strip stopped; its grade; its shape and what it
-- is. land() then opens it
local function walkSteps(card, at)
    local level = kit.levelOf(card.p)
    local color = kit.gradeColor(level)
    kit.addStep(card, at, function()
        hideStrip(card)
        card.closed = true
        ui(card, 'closed'):setVisible(true)
        ui(card, 'item'):setItemId(0)
        ui(card, 'icon'):setVisible(false)
        kit.frame(ui(card, 'frame'), 4)
        setWord(card, '', color)
        kit.relayout(card)
        kit.beam(card, card.walk)
        sound(card, 'rise', 0.7)
    end)
    kit.addStep(card, at + WALK_WORD, function()
        kit.frame(ui(card, 'frame'), level)
        setWord(card, card.p.g > 0 and GRADES[card.p.g] or tr('Rare prize'), color)
        sound(card, 'bell', 0.6)
    end)
    kit.addStep(card, at + WALK_KIND, function()
        if card.word then
            setWord(card, tr(card.word), '#ffffff')
        end
        -- (its shape: the item all black on the card's gold)
        if card.p.i > 0 and not card.compact then
            ui(card, 'item'):setItemId(card.p.i)
            ui(card, 'item'):setColor('#000000')
            ui(card, 'closed'):setImageSource('/game_reveal/images/open')
        end
        sound(card, 'tick', 0.8)
    end)
    for i, dx in ipairs({ 2, -2, 3, -3, 4, -4, 3, -3 }) do
        kit.addStep(card, at + WALK_SHAKE + (i - 1) * 75, function()
            ui(card, 'slot'):setMarginLeft(dx * card.s)
        end)
    end
end

-- ---------------------------------------------------------------------------
-- a case that fell
-- ---------------------------------------------------------------------------

local FALL, HOP, SECOND = 320, 560, 700 -- it lands; the end of each bounce
local NAME_AT, RATTLES, TAKEN = 480, { 1500, 2150 }, 700 -- (TAKEN: the last ms, into the backpack)
local SPARKS = 9
local FLOOR, MIDDLE = 111, 80 -- in the picture: where the case stands, its middle

local function outBack(t)
    return 1 + 2.7 * (t - 1) ^ 3 + 1.7 * (t - 1) ^ 2
end

local function clamp01(value)
    return math.max(0, math.min(1, value))
end

-- a picture of the light, `w` x `h`, its middle at (x, y) from the scene's top middle
local function put(widget, w, h, x, y, opacity)
    widget:setVisible(opacity > 0.01 and w >= 1)
    widget:setSize({ width = math.max(1, round(w)), height = math.max(1, round(h)) })
    widget:setMarginLeft(round(x))
    widget:setMarginTop(round(y - h / 2))
    widget:setOpacity(opacity)
end

-- everything of the fall is a function of the time since it began
local function drawFound(card, now)
    local z, left, over = card.chestScale, card.T - now, card.over
    local taken = clamp01(1 - left / TAKEN) ^ 2
    local width, height, lift, x = SHEET.width * z, SHEET.height * z, 0, 0
    if now < FALL then
        lift = 150 * z * (1 - (now / FALL) ^ 2)
    elseif now < HOP then
        local t = (now - FALL) / (HOP - FALL)
        lift = 60 * z * t * (1 - t)
    elseif now < SECOND then
        local t = (now - HOP) / (SECOND - HOP)
        lift = 20 * z * t * (1 - t)
    end
    -- squashed as it lands, for a moment
    local squash = now >= FALL and 0.2 * math.exp(-(now - FALL) / 70) or 0
    for _, at in ipairs(RATTLES) do
        local t = now - at
        if t >= 0 and t < 420 then
            x = math.sin(t / 420 * math.pi * 8) * 3 * z * (1 - t / 420)
            lift = lift + 6 * z * math.abs(math.sin(t / 420 * math.pi * 3)) * (1 - t / 420)
        end
    end
    -- into the backpack: small and down, to the one who found it
    local size = 1 - 0.8 * taken
    local w, h = width * (1 + squash * 0.7) * size, height * (1 - squash) * size
    local chest = ui(card, 'chest')
    chest:setSize({ width = round(w), height = round(h) })
    chest:setMarginLeft(round(x))
    chest:setMarginTop(round(over + FLOOR * z - lift - FLOOR / SHEET.height * h + 46 * z * taken))
    chest:setOpacity(1 - clamp01((taken - 0.7) / 0.3))
    local since = now - FALL
    local grown = since > 0 and outBack(clamp01(since / 340)) or 0
    local breath = 1 + 0.05 * math.sin(now / 210)
    local gone = 1 - taken
    local rays = ui(card, 'rays')
    rays:setRotation((now / 1000 * 26) % 360)
    put(rays, 236 * z * grown * breath * gone, 236 * z * grown * breath * gone, 0, over + MIDDLE * z, clamp01(since / 120) * gone)
    -- (the light is lost on a bright floor without a shade under it)
    put(ui(card, 'shade'), 290 * z * grown * gone, 230 * z * grown * gone, 0, over + MIDDLE * z, 0.75 * clamp01(since / 120) * gone)
    put(ui(card, 'glow'), 210 * z * grown * gone, 170 * z * grown * gone, 0, over + MIDDLE * z, clamp01(since / 120) * gone)
    -- the wave on the ground as it hits, a smaller one at each rattle
    local wave, reach = clamp01(since / 460), 210
    for _, at in ipairs(RATTLES) do
        if now >= at then
            wave, reach = clamp01((now - at) / 380), 140
        end
    end
    local spread = 1 - (1 - wave) ^ 2
    put(ui(card, 'ring'), reach * z * spread, reach * 0.4 * z * spread, 0, over + (FLOOR - 6) * z, since > 0 and (1 - wave) * 0.9 or 0)
    for _, spark in ipairs(card.sparks) do
        local t = since / spark.life
        local far = t > 0 and 1 - (1 - math.min(1, t)) ^ 2 or 0
        local side = spark.size * z * (1 - 0.5 * clamp01(t))
        put(spark.widget, side, side, spark.x * far * z, over + (MIDDLE + spark.y * far + 46 * clamp01(t) ^ 2) * z, t > 0 and t < 1 and 1 - t ^ 3 or 0)
    end
    -- its name comes up from the case
    local word = clamp01((now - NAME_AT) / 200)
    local name, note = ui(card, 'word'), ui(card, 'line2')
    name:setOpacity(math.min(word, clamp01(left / 300)))
    note:setOpacity(math.min(clamp01((now - NAME_AT - 250) / 200), clamp01(left / 300)))
end

local function foundSteps(card)
    kit.addStep(card, 0, function()
        card.widget:setOpacity(1)
        kit.setPicture(card, card.box, 1, nil, nil) -- (an icon-only card)
        kit.frame(ui(card, 'frame'), 0)
        ui(card, 'chest'):setImageSource('/images/mythos/chests/' .. card.chest.art .. '_scene')
        ui(card, 'chest'):setImageClip({ x = 0, y = 0, width = SHEET.width, height = SHEET.height })
        local word = ui(card, 'word')
        word:setText(card.n)
        word:setColor(card.color)
        kit.setLine(card, 'line2', card.own and tr('Yours: it is with you') or tr('Dropped by a monster'), '#e6e6e6')
        for _, id in ipairs({ 'rays', 'glow', 'ring' }) do
            ui(card, id):setImageColor(card.color)
        end
        card.over = select(2, places(card))
        card.sparks = {}
        for i = 1, SPARKS do
            local way = math.pi * (0.08 + 0.84 * (i - 0.5) / SPARKS) + (math.random() - 0.5) * 0.25
            local far = 58 + math.random() * 34
            local widget = g_ui.createWidget('RevealSpark', card.widget)
            widget:setImageColor(i % 3 == 0 and '#ffffff' or card.color)
            card.sparks[i] = { widget = widget, x = math.cos(way) * far, y = -math.sin(way) * far, life = 620 + math.random() * 380, size = 9 + math.random() * 5 }
        end
        drawFound(card, 0)
        Scene.stop(card)
        card.loop = cycleEvent(function()
            if card.dead or not card.widget or card.widget:isDestroyed() then
                Scene.stop(card)
            elseif not card.compact then
                drawFound(card, math.min(card.T, g_clock.millis() - card.t0))
            end
        end, FRAME_MS)
    end)
    kit.addStep(card, FALL, function()
        -- (a late or an icon-only card has none of the noise of the fall)
        sound(card, 'plain', 0.8)
        sound(card, 'bell', 0.55)
    end)
    for _, at in ipairs(RATTLES) do
        for n = 0, 2 do
            kit.addStep(card, at + n * 110, function() sound(card, 'tick', 0.6) end)
        end
    end
    kit.addStep(card, card.T - TAKEN, function() sound(card, 'rise', 0.35) end)
end

-- the black hole's case pulls the light in as it opens: sparks that turn round
-- its mouth, closer and closer, and go out in it
local PULL_MS, PULLED, MOUTH = 1500, 16, 62

local function pull(card)
    local z, color = card.chestScale, card.color
    local sparks = {}
    for i = 1, PULLED do
        local widget = g_ui.createWidget('RevealSpark', card.widget)
        widget:setImageColor(i % 4 == 0 and '#ffffff' or color)
        sparks[i] = { widget = widget, from = i / PULLED * 760, way = math.random() * math.pi * 2, far = 58 + math.random() * 30, size = 7 + math.random() * 5 }
    end
    local event
    event = cycleEvent(function()
        local gone = card.dead or not card.widget or card.widget:isDestroyed()
        local now = gone and 0 or g_clock.millis() - card.t0 - 250
        if gone or card.compact or now >= PULL_MS then
            removeEvent(event)
            for _, spark in ipairs(gone and {} or sparks) do
                spark.widget:destroy()
            end
            return
        end
        for _, spark in ipairs(sparks) do
            local t = clamp01((now - spark.from) / (PULL_MS - 760))
            local far, way = spark.far * (1 - t * t) * z, spark.way + 5 * t * t
            local side = spark.size * z * (1 - 0.6 * t)
            put(spark.widget, side, side, math.cos(way) * far, MOUTH * z + math.sin(way) * far * 0.55, t > 0 and t < 1 and math.min(1, t * 5) or 0)
        end
    end, FRAME_MS)
end

---What the scene shows from its start to the prize (buildTimeline).
function Scene.steps(card)
    if card.found then
        foundSteps(card)
        return
    end
    local crate = card.chest ~= nil
    kit.addStep(card, 0, function()
        card.widget:setOpacity(crate and 0.4 or 0.6)
        -- (an icon-only card: what is opened)
        kit.setPicture(card, card.box, 1, nil, nil)
        kit.frame(ui(card, 'frame'), 0)
        kit.setLine(card, 'line1', card.n, card.color or '#dfdfdf')
        kit.setLine(card, 'line2', '')
        if crate then
            ui(card, 'chest'):setImageSource('/images/mythos/chests/' .. card.chest.art .. '_scene')
            chestFrame(card, 1)
        end
    end)
    kit.addStep(card, 60, function() card.widget:setOpacity(1) end)
    local from = 150
    if crate then
        from = STRIP_AT
        for i, y in ipairs({ -30, -17, -7, 0, -5, -2, 0 }) do
            kit.addStep(card, CHEST_AT + (i - 1) * 40, function() ui(card, 'chest'):setMarginTop(y) end)
        end
        for i, dx in ipairs({ 2, -2, 3, -3, 2, 0 }) do
            kit.addStep(card, LID_AT - 330 + (i - 1) * 55, function() ui(card, 'chest'):setMarginLeft(dx) end)
        end
        for frame = 2, SHEET.frames do
            kit.addStep(card, LID_AT + (frame - 2) * LID_MS, function() chestFrame(card, frame) end)
        end
        kit.addStep(card, LID_AT, function() sound(card, 'plain', 0.6) end)
        if card.chest.hole then
            kit.addStep(card, 0, function() pull(card) end)
        end
    end
    kit.addStep(card, from, function() startStrip(card, from, card.strikes - SETTLE_MS) end)
    if card.walk > 0 then
        walkSteps(card, card.strikes)
    end
end

---The prize is out: what land() leaves to the scene, before it draws the
---card. Returns how long it stays.
function Scene.land(card, level, hold)
    hideStrip(card)
    card.closed = false
    ui(card, 'closed'):setVisible(false)
    ui(card, 'item'):setColor('#ffffff')
    if MythosSound and MythosSound.event and card.own then
        MythosSound.event(level >= 3 and 'win' or 'plain', 0)
    else
        sound(card, level >= 3 and 'win' or 'plain', 0.7)
    end
    return math.max(hold, HOLD_MS)
end

---The second line of a landed scene: the odds of a chest's rare prize; a
---quest's grade, or that none came.
function Scene.note(card, level)
    if card.kind == 'quest' then
        if card.p.g <= 0 then
            return tr('No rarity'), '#c0c0c0'
        end
        return GRADES[card.p.g] .. (card.oddsText and (', ' .. card.oddsText) or ''), kit.gradeColor(level)
    end
    return card.oddsText or (card.p.g > 0 and GRADES[card.p.g]) or '', '#c0c0c0'
end
