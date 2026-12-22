-- The wheel of the roulette over the map (bosses.lua: showRoulette): a ring
-- with one arc per tier, as long as its chance, and a light that runs it and
-- slows down on the result the server already rolled. The art is
-- images/wheel, drawn by tools/boss-wheel/make.py: every picture shares the
-- wheel's centre, so a frame only turns or tints a widget.
BossWheelMotion = {}

local IMAGES = '/game_bosses/images/wheel/'
local NORMAL = '#4a4a55' -- the stretch that gives nothing
local PIECES = { 128, 64, 32, 16, 8, 4, 2, 1 } -- the arcs drawn, in degrees
local MIN_ARC = 4 -- a 0.5% tier can still be seen
local TURNS = 5
local FRAME_MS = 16
local WAVE_MS = 650

local function channel(value)
    return math.max(0, math.min(255, math.floor(value + 0.5)))
end

-- `color` ("#rrggbb") towards `other` by `share` (0 to 1)
local function blend(color, other, share)
    local out = '#'
    for i = 2, 6, 2 do
        local a, b = tonumber(color:sub(i, i + 1), 16), tonumber(other:sub(i, i + 1), 16)
        out = out .. string.format('%02x', channel(a + (b - a) * share))
    end
    return out
end

local function piece(holder, degrees, from, color)
    local widget = g_ui.createWidget('BossWheelLayer', holder)
    widget:setImageSource(IMAGES .. 'arc_' .. degrees)
    widget:setImageColor(color)
    widget:setRotation(from)
    return widget
end

---Draws the ring. `tiers` = { { key, chance } } in percent, `colors` by key.
---The rare arcs stand apart, a stretch of nothing between each two.
function BossWheelMotion.paint(wheel, tiers, colors)
    local rare, taken = {}, 0
    for _, tier in ipairs(tiers or {}) do
        local chance = tonumber(tier.chance) or 0
        if chance > 0 then
            local degrees = math.max(MIN_ARC, math.floor(chance * 3.6 + 0.5))
            rare[#rare + 1] = { key = tier.key, degrees = degrees, color = colors[tier.key] or '#c0c0c0' }
            taken = taken + degrees
        end
    end
    -- (never more than the ring holds, whatever a server sends)
    local limit = 360 - #rare
    if taken > limit then
        local share = limit / taken
        taken = 0
        for _, slice in ipairs(rare) do
            slice.degrees = math.max(1, math.floor(slice.degrees * share))
            taken = taken + slice.degrees
        end
    end
    local slices, at, gone = {}, 0, 0
    local function add(key, degrees, color)
        if degrees > 0 then
            slices[#slices + 1] = { key = key, from = at, to = at + degrees, color = color, pieces = {} }
            at = at + degrees
        end
    end
    for i, slice in ipairs(rare) do
        add(slice.key, slice.degrees, slice.color)
        local upTo = math.floor((360 - taken) * i / #rare + 0.5)
        add('normal', upTo - gone, NORMAL)
        gone = upTo
    end
    if #rare == 0 then
        add('normal', 360, NORMAL)
    end
    for _, slice in ipairs(slices) do
        local from, left = slice.from, slice.to - slice.from
        for _, degrees in ipairs(PIECES) do
            while left >= degrees do
                slice.pieces[#slice.pieces + 1] = piece(wheel.arcs, degrees, from, slice.color)
                from, left = from + degrees, left - degrees
            end
        end
    end
    wheel.slices = slices
end

local function sliceAt(wheel, angle)
    angle = angle % 360
    for _, slice in ipairs(wheel.slices) do
        if angle < slice.to then
            return slice
        end
    end
    return wheel.slices[#wheel.slices]
end

-- 0 to 1: a quick start, then a long brake that never jerks
local START, BRAKE = 0.12, 3.4
local TOTAL = START / 2 + (1 - START) / BRAKE
local function travelled(p)
    if p < START then
        return p * p / (2 * START) / TOTAL
    end
    return (START / 2 + (1 - START) / BRAKE * (1 - ((1 - p) / (1 - START)) ^ BRAKE)) / TOTAL
end

local function stopEvent(wheel)
    if wheel.motion then
        removeEvent(wheel.motion)
        wheel.motion = nil
    end
end

-- the stop: the other arcs go dark; a rare result opens a ring of light and
-- its rays turn behind the picture
local function land(wheel, slice)
    for _, other in ipairs(wheel.slices) do
        local color = other == slice and blend(other.color, '#ffffff', slice.key == 'normal' and 0.1 or 0.2) or blend(other.color, '#141416', 0.65)
        for _, widget in ipairs(other.pieces) do
            widget:setImageColor(color)
        end
    end
    if slice.key == 'normal' then
        return
    end
    wheel.rays:setImageColor(slice.color)
    wheel.wave:setImageColor(slice.color)
    wheel.rays:setOpacity(0)
    wheel.rays:setVisible(true)
    wheel.wave:setVisible(true)
    local size = wheel:getWidth()
    local began = g_clock.millis()
    local function step()
        wheel.motion = nil
        if wheel:isDestroyed() then
            return
        end
        local gone = g_clock.millis() - began
        wheel.rays:setRotation(gone * 0.014 % 360)
        wheel.rays:setOpacity(math.min(1, gone / 350))
        local p = math.min(1, gone / WAVE_MS)
        local out = 1 - (1 - p) ^ 3
        local wide = math.floor(size * (0.92 + 0.3 * out) + 0.5)
        wheel.wave:setSize({ width = wide, height = wide })
        wheel.wave:setOpacity((1 - p) ^ 1.5)
        wheel.motion = scheduleEvent(step, FRAME_MS)
    end
    step()
end

---Runs the light for `ms` and stops it on an arc of `key`; then onDone().
---onPass(key) is told each time it enters another tier.
function BossWheelMotion.spin(wheel, key, ms, onPass, onDone)
    local fits = {}
    for _, slice in ipairs(wheel.slices) do
        if slice.key == key then
            fits[#fits + 1] = slice
        end
    end
    local slice = fits[math.random(math.max(1, #fits))] or wheel.slices[#wheel.slices]
    local target = TURNS * 360 + slice.from + (slice.to - slice.from) * (0.2 + math.random() * 0.6)
    local began = g_clock.millis()
    local under, notch
    stopEvent(wheel)
    local function step()
        wheel.motion = nil
        if wheel:isDestroyed() then
            return
        end
        local p = math.min(1, (g_clock.millis() - began) / ms)
        local angle = target * travelled(p)
        wheel.comet:setRotation(angle % 360)
        local now = p >= 1 and slice or sliceAt(wheel, angle)
        if now ~= under then
            under = now
            wheel.comet:setImageColor(now.key == 'normal' and '#ffffff' or blend(now.color, '#ffffff', 0.45))
            if onPass then
                onPass(now.key)
            end
        end
        -- a tick for every twelfth of a turn: fast, then slower
        local passed = math.floor(angle / 30)
        if passed ~= notch then
            notch = passed
            MythosSound.play('tick', 0.5)
        end
        if p >= 1 then
            land(wheel, slice)
            onDone()
            return
        end
        wheel.motion = scheduleEvent(step, FRAME_MS)
    end
    step()
end

BossWheelMotion.stop = stopEvent
