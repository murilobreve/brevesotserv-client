-- The scenes of game_reveal: what everyone in view sees over a player's head
-- while it happens (the owner, 2026-12-27: "esse baú ele tem que ser aberto
-- apenas pela backpack ou pelo store, não é pela interface ... o que ele vê é
-- o que todo mundo vê também"). The opener's client and the others' draw the
-- same message to the same clock; there is no window and nothing to click.
--   "crate"  one of the Store's four chests: it drops in, its lid opens, a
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

Scene = { KINDS = { crate = true, quest = true } }

-- the Store's chests (tools/mythos-art/chests): their picture and colour
local CHESTS = {
    [60230] = { art = 'emerald', color = '#4fdc8c' },
    [60231] = { art = 'sapphire', color = '#5aa9ff' },
    [60232] = { art = 'amethyst', color = '#bf8cff' },
    [60233] = { art = 'ruby', color = '#ff6b78' },
}
local SHEET = { width = 104, height = 118, row = 7, frames = 14 }

local CELL, GAP, SEEN, PAD = 34, 4, 5, 4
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
    card.chest = card.kind == 'crate' and (CHESTS[card.box] or CHESTS[60230]) or nil
    card.color = card.chest and card.chest.color or nil
    card.line2 = true
    -- the prize comes at T; a big one opens in steps before
    card.strikes = card.T
    card.T = card.T + card.walk
    card.S = round(34 * (card.s + 1))
    -- the chest follows the map's zoom, in quarters
    card.chestScale = card.chest and math.max(0.75, math.min(2, math.floor(card.k / 1.5 * 4 + 0.5) / 4)) or 0
end

-- the places of the parts, from the widget's top: { chest, strip, slot, text, height }
local function places(card)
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
    local shown = card.landed or card.closed
    if not full then
        slot:setSize({ width = compactSize, height = compactSize })
        slot:setMarginTop(0)
        slot:setVisible(true)
        for _, id in ipairs({ 'chest', 'strip', 'line1', 'line2', 'word', 'gz' }) do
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
    ui(card, 'line1'):setVisible(not card.closed)
    ui(card, 'line2'):setVisible(not card.closed)
    ui(card, 'word'):setVisible(card.closed == true)
    ui(card, 'gz'):setVisible(true)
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

---What the scene shows from its start to the prize (buildTimeline).
function Scene.steps(card)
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
