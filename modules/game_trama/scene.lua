-- The Opus card's little stage: a few squares of floor where the player's own
-- character, monsters and the game's own effects act out what a bonus does
-- (schemes.lua says the play of each). The owner, 2026-12-26: "passar em cima
-- e ver uma imagem, um esquema", not a paragraph.
--
-- A play is a function(s, v) run as a coroutine: it puts actors on the floor,
-- waits (s:wait), hits, and when it ends the stage is emptied and it starts
-- again. `v` holds the numbers of the bonus's own text, so a play never says
-- a number of its own. Everything here is a few plain widgets made while the
-- card shows and destroyed with it: nothing runs with the card closed.

TramaScene = TramaScene or {}
local S = TramaScene

-- a square of the stage, 1.3 of the game's own: a creature is read at a glance.
-- Eight columns and three rows; the first and the last column stand half
-- outside, so a play uses 1 to 6 for who matters
local TILE = 42
local K = TILE / 32 -- what the game draws at 32 is drawn this much larger
local TOP, LEFT = 15, -28
S.COLS, S.ROWS = 8, 3
S.WIDTH, S.HEIGHT = 280, 142
local LOW, HIGH = 142, 142 + 2 * TILE -- (with room on the card: more floor above and below)
local BAR = 27 -- a life bar's width, the game's: two monsters side by side keep theirs apart

local IMG = '/game_trama/images/'

-- the looks: monsters every player knows, drawn at their own size
local TROLL, DEMON, ALLY = { type = 15 }, { type = 35 }, { type = 138, head = 114, body = 94, legs = 78, feet = 79 }

S.say = function(pt) return pt end -- (trama.lua's own: the player's language, Latin-1)
S.GOLD, S.GREEN, S.RED, S.BLUE, S.WHITE = '#ffd45a', '#7cf07c', '#ff7a6a', '#8cc4ff', '#ffffff'
S.POISON, S.FIRE, S.ICE, S.ENERGY, S.HOLY, S.BLOOD, S.DEATH = '#8ee05a', '#ff9a4a', '#a0e0ff', '#c49aff', '#ffe88a', '#ff6a6a', '#c8a8e8'

-- effect and missile ids (the server's CONST_ME_*, CONST_ANI_*)
S.FX = {
    blood = 1, poff = 3, block = 4, boom = 5, explosion = 6, fire = 7, hit = 10, energy = 12, blue = 13, red = 14,
    green = 15, burn = 16, poison = 17, death = 18, venom = 21, stun = 32, shake = 35, fireball = 37, holy = 40,
    ice = 42, tornado = 43, icehit = 44, stones = 45, plants = 46, purple = 48, holyarea = 50, bigplants = 51,
    giantice = 53, thorns = 55, thunder = 73, redsmoke = 167, crit = 173, roots = 210, slash = 216, dodge = 231,
    teleport = 11, spark = 176, sky = 171, hearts = 36,
}
S.ANI = {
    arrow = 3, fire = 4, energy = 5, death = 11, rock = 12, bolt = 14, star = 8, spear = 21, axe = 26, ice = 29,
    earth = 30, holy = 31, sd = 32, smallice = 37, smallholy = 38, smallearth = 39, ethereal = 28, flash = 33,
}

-- the floor: the game's own stone tile, so a square reads as a sqm
local FLOOR = 429
local NUDGE_X, NUDGE_Y = 18, 14 -- a creature's picture stands up and left of its square: brought onto it

local stage, run, token = nil, nil, 0

-- ---------------------------------------------------------------- widgets

local function box(widget, x, y, w, h)
    widget:setSize({ width = w, height = h })
    widget:setMarginLeft(math.floor(x + 0.5))
    widget:setMarginTop(math.floor(y + 0.5))
end

local function new(class, parent, x, y, w, h)
    local widget = g_ui.createWidget(class, parent)
    widget:setPhantom(true)
    widget:setFocusable(false)
    widget:addAnchor(AnchorLeft, 'parent', AnchorLeft)
    widget:addAnchor(AnchorTop, 'parent', AnchorTop)
    box(widget, x, y, w, h)
    return widget
end

local function picture(parent, image, x, y, w, h)
    local widget = new('UIWidget', parent, x, y, w, h or w)
    widget:setImageSource(image)
    return widget
end

-- how tall the stage is on this card: the squares of the plays stay in the middle
function S.setHeight(height)
    S.HEIGHT = math.max(LOW, math.min(HIGH, height or LOW))
    TOP = 15 + math.floor((S.HEIGHT - LOW) / 2)
end

local function px(x)
    return LEFT + x * TILE
end
local function py(y)
    return TOP + y * TILE
end

-- ---------------------------------------------------------------- motion

local function tick()
    if not run then
        return
    end
    local now = g_clock.millis()
    for i = #run.moves, 1, -1 do
        local move = run.moves[i]
        local p = math.min(1, (now - move.t0) / move.ms)
        move.step(p)
        if p >= 1 then
            table.remove(run.moves, i)
            if move.done then
                move.done()
            end
        end
        if not run then
            return
        end
    end
end

local function animate(ms, step, done)
    table.insert(run.moves, { t0 = g_clock.millis(), ms = ms, step = step, done = done })
end

local function later(ms, fn)
    local mine = token
    table.insert(run.events, scheduleEvent(function()
        if run and token == mine then
            fn()
        end
    end, ms))
end

local start

local function resume()
    if not run then
        return
    end
    local ok, ms = coroutine.resume(run.co, run.s, run.values)
    if not ok then
        g_logger.error('[trama] scene: ' .. tostring(ms))
        S.stop()
        return
    end
    if coroutine.status(run.co) == 'dead' then
        -- the last picture stays a moment, then the play starts again
        later(900, function()
            local play, values = run.play, run.values
            start(play, values)
        end)
        return
    end
    later(ms or 0, resume)
end

-- ---------------------------------------------------------------- the play's words

local P = {}
P.__index = P

function P:wait(ms)
    coroutine.yield(ms)
end

-- the card's line that is being played: its number, its spell's words or its
-- condition's picture (numbers, casts, corners and badges say it themselves)
function P:light(what)
    if self.values and self.values.light then
        self.values.light(what)
    end
end

local function actor(s, outfit, x, y, dir, bar)
    local a = { x = x, y = y, hp = 1 }
    a.w = new('UICreature', s.creatures, px(x) - TILE + NUDGE_X, py(y) - TILE + NUDGE_Y, 2 * TILE, 2 * TILE)
    a.w:setCreatureSize(2 * TILE)
    a.w:setOutfit(outfit)
    a.w:setDirection(dir)
    if bar ~= false then
        a.back = new('UIWidget', s.top, 0, 0, BAR, 4)
        a.back:setBackgroundColor('#000000')
        a.fill = new('UIWidget', a.back, 1, 1, BAR - 2, 2)
    end
    a.badges = {}
    s:place(a)
    s:hp(a, 1)
    return a
end

function P:place(a)
    local x, y = a.x, a.y
    box(a.w, px(x) - TILE + NUDGE_X, py(y) - TILE + NUDGE_Y, 2 * TILE, 2 * TILE)
    if a.back then
        box(a.back, px(x) + (TILE - BAR) / 2, math.max(1, py(y) - (a.tall or 7)), BAR, 4)
    end
    for i, badge in ipairs(a.badges) do
        box(badge, px(x) + TILE - 13 - (i - 1) * 17, math.max(0, py(y) - (a.tall or 7) - 4), 18, 18)
    end
end

function P:me(x, y, dir)
    local player = g_game.getLocalPlayer()
    local a = actor(self, player and player:getOutfit() or ALLY, x, y, dir or 1)
    a.me = true
    -- where you stand: a pale square under you
    a.spot = new('UIWidget', self.ground, px(x), py(y), TILE, TILE)
    a.spot:setBackgroundColor('#ffffff16')
    a.spot:setBorderWidth(1)
    a.spot:setBorderColor('#ffffff50')
    self.hero = a
    return a
end

function P:foe(x, y, boss)
    local a = actor(self, boss and DEMON or TROLL, x, y, 3)
    if boss then
        a.tall = 28
        self:place(a)
    end
    return a
end

function P:ally(x, y)
    return actor(self, ALLY, x, y, 2)
end

-- n monsters beside `me`, in the order that reads best
local BESIDE = { { 1, 0 }, { 0, 1 }, { -1, 0 }, { 0, -1 }, { 1, 1 }, { 1, -1 }, { -1, 1 }, { -1, -1 } }
function P:crowd(me, n)
    local list = {}
    for i = 1, n do
        local at = BESIDE[i]
        local a = self:foe(me.x + at[1], me.y + at[2])
        a.w:setDirection(at[1] > 0 and 3 or at[1] < 0 and 1 or at[2] > 0 and 0 or 2)
        list[i] = a
    end
    me.w:raise()
    return list
end

function P:hp(a, part)
    a.hp = part
    if a.fill then
        a.fill:setWidth(math.max(1, math.floor((BAR - 2) * part + 0.5)))
        a.fill:setVisible(part > 0)
        a.fill:setBackgroundColor(part > 0.6 and '#30c030' or part > 0.3 and '#d0c020' or '#e03030')
    end
end

-- the bar runs to `part` in ms
function P:drain(a, part, ms)
    local from = a.hp
    animate(ms or 250, function(p)
        self:hp(a, from + (part - from) * p)
    end)
end

function P:go(a, x, y, ms)
    local fx, fy = a.x, a.y
    local dir = x > fx and 1 or x < fx and 3 or y > fy and 2 or 0
    a.w:setDirection(dir)
    local creature = a.w:getCreature()
    local steps = math.max(math.abs(x - fx), math.abs(y - fy), 1)
    creature:setStaticWalking(math.max(60, math.floor(ms / steps / 6)))
    animate(ms, function(p)
        a.x, a.y = fx + (x - fx) * p, fy + (y - fy) * p
        self:place(a)
        if a.spot then
            box(a.spot, px(a.x), py(a.y), TILE, TILE)
        end
        if a.bubble then
            box(a.bubble, px(a.x) - 8, py(a.y) - 8, TILE + 16, TILE + 16)
        end
    end, function()
        creature:setStaticWalking(0)
    end)
    coroutine.yield(ms + 30)
end

function P:die(a)
    local back = a.back
    if back then
        back:hide()
    end
    for _, badge in ipairs(a.badges) do
        badge:hide()
    end
    animate(350, function(p)
        a.w:setOpacity(1 - p)
    end)
    a.dead = true
end

-- a small picture over an actor's head, until unbadge: what is on him
function P:badge(a, name)
    self:light(name)
    local badge = picture(self.top, S.icon(name), 0, 0, 18)
    badge.name = name
    table.insert(a.badges, badge)
    self:place(a)
    return badge
end

function P:unbadge(a)
    for _, badge in ipairs(a.badges) do
        badge:destroy()
    end
    a.badges = {}
end

function P:bubble(a, on)
    if a.bubble then
        a.bubble:destroy()
        a.bubble = nil
    end
    if on ~= false then
        a.bubble = picture(self.top, IMG .. 'scene_bubble', px(a.x) - 8, py(a.y) - 8, TILE + 16)
    end
end

function P:fx(x, y, name)
    if type(x) == 'table' then
        x, y, name = x.x, x.y, y
    end
    local id = S.FX[name] or name
    if type(id) ~= 'number' then
        return
    end
    local widget = new('UIEffect', self.effects, 0, 0, TILE, TILE)
    widget:setEffectId(id)
    local effect = widget:getEffect()
    local size = math.max(TILE, (effect and effect:getExactSize() or 32) * K)
    box(widget, px(x) - (size - TILE), py(y) - (size - TILE), size, size)
    later(700, function()
        widget:destroy()
    end)
end

function P:boom(cells, name)
    for _, at in ipairs(cells) do
        self:fx(at[1], at[2], name)
    end
end

-- the squares within r of (x, y) that are on the stage
function P:around(x, y, r, hollow)
    local list = {}
    for j = -r, r do
        for i = -r, r do
            local X, Y = x + i, y + j
            if X >= 0 and X < S.COLS and Y >= 0 and Y < S.ROWS and not (hollow and i == 0 and j == 0) then
                table.insert(list, { X, Y })
            end
        end
    end
    return list
end

-- squares of the floor in a colour, until the handle is destroyed
function P:paint(cells, colour, alpha)
    local group = new('UIWidget', self.ground, 0, 0, S.WIDTH, S.HEIGHT)
    for _, at in ipairs(cells) do
        local tile = new('UIWidget', group, px(at[1]), py(at[2]), TILE, TILE)
        tile:setBackgroundColor(colour .. (alpha or '38'))
        tile:setBorderWidth(1)
        tile:setBorderColor(colour .. '60')
    end
    return group
end

-- a number that rises from an actor or a square
-- (`icon`: what the number is of, where two could be mistaken)
function P:num(at, text, colour, icon)
    self:light(text)
    local label = g_ui.createWidget('UILabel', self.top)
    label:setPhantom(true)
    label:setFocusable(false)
    label:setText(text)
    label:setTTFFont('verdana-bold', 17, 1, '#000000')
    label:setColor(colour or S.WHITE)
    label:addAnchor(AnchorLeft, 'parent', AnchorLeft)
    label:addAnchor(AnchorTop, 'parent', AnchorTop)
    local size = label:getTextSize()
    local X, Y = at.x or at[1], at.y or at[2]
    local x = math.max(1, math.min(S.WIDTH - size.width - 3, px(X) + (TILE - size.width) / 2))
    local y = math.max(8, py(Y) - 25)
    if icon then
        x = math.max(20, math.min(S.WIDTH - size.width - 3, x + 9))
    end
    box(label, x, y, size.width + 2, size.height)
    local sign = icon and picture(self.top, S.icon(icon), x - 19, y + 3, 16)
    -- (one at a time over a head: the next takes the place of the last)
    local spot = math.floor(X + 0.5) .. ',' .. math.floor(Y + 0.5)
    if self.nums[spot] and not self.nums[spot]:isDestroyed() then
        self.nums[spot]:setVisible(false)
        if self.nums[spot].sign and not self.nums[spot].sign:isDestroyed() then
            self.nums[spot].sign:setVisible(false)
        end
    end
    self.nums[spot] = label
    label.sign = sign
    if self.said and not self.said:isDestroyed() then
        self.said:setVisible(false) -- (the spell's words give way to what it did)
    end
    animate(1300, function(p)
        label:setMarginTop(math.max(0, math.floor(y - 8 * math.min(1, p * 3))))
        label:setOpacity(p < 0.75 and 1 or (1 - p) / 0.25)
        if sign then
            sign:setMarginTop(math.max(0, math.floor(y - 8 * math.min(1, p * 3))) + 3)
            sign:setOpacity(p < 0.75 and 1 or (1 - p) / 0.25)
        end
    end, function()
        if sign then
            sign:destroy()
        end
        if self.nums[spot] == label then
            self.nums[spot] = nil
        end
        label:destroy()
    end)
end

-- the words of a spell over the head of who says them, as the game shows them
function P:cast(a, words)
    self:light(words)
    local label = g_ui.createWidget('UILabel', self.top)
    label:setPhantom(true)
    label:setFocusable(false)
    label:setFont('verdana-11px-rounded')
    label:setText(words)
    label:setColor('#f0b400')
    label:addAnchor(AnchorLeft, 'parent', AnchorLeft)
    label:addAnchor(AnchorTop, 'parent', AnchorTop)
    local size = label:getTextSize()
    box(label, math.max(1, math.min(S.WIDTH - size.width - 1, px(a.x) + (TILE - size.width) / 2)), math.max(0, py(a.y) - 24), size.width, size.height)
    self.said = label
    later(1100, function()
        label:destroy()
    end)
end

local function towards(a, b)
    local dx, dy = b.x - a.x, b.y - a.y
    if math.abs(dx) >= math.abs(dy) then
        return dx >= 0 and 1 or 3
    end
    return dy >= 0 and 2 or 0
end

-- a blow with the hands: a lunge, then the effect on who takes it
function P:swing(a, b, name)
    local dx, dy = b.x - a.x, b.y - a.y
    local far = math.max(math.abs(dx), math.abs(dy), 1)
    a.w:setDirection(towards(a, b))
    local x, y = px(a.x) - TILE + NUDGE_X, py(a.y) - TILE + NUDGE_Y
    animate(200, function(p)
        local k = math.sin(p * math.pi) * 10
        a.w:setMarginLeft(math.floor(x + dx / far * k))
        a.w:setMarginTop(math.floor(y + dy / far * k))
    end)
    coroutine.yield(110)
    self:fx(b, name or 'hit')
end

local DIRS = { ['0,-1'] = 0, ['1,0'] = 1, ['0,1'] = 2, ['-1,0'] = 3, ['1,-1'] = 4, ['1,1'] = 5, ['-1,1'] = 6, ['-1,-1'] = 7 }

-- something thrown from a to b
function P:throw(a, b, missile, name)
    local ax, ay, bx, by = a.x or a[1], a.y or a[2], b.x or b[1], b.y or b[2]
    if a.w then
        a.w:setDirection(towards(a, { x = bx, y = by }))
    end
    local widget = new('UIMissile', self.effects, px(ax), py(ay), TILE, TILE)
    widget:setMissileId(S.ANI[missile] or missile)
    local dx, dy = bx - ax, by - ay
    local sx = math.abs(dx) * 2 < math.abs(dy) and 0 or (dx > 0 and 1 or dx < 0 and -1 or 0)
    local sy = math.abs(dy) * 2 < math.abs(dx) and 0 or (dy > 0 and 1 or dy < 0 and -1 or 0)
    widget:setDirection(DIRS[sx .. ',' .. sy] or 1)
    local ms = 90 + 50 * math.max(math.abs(dx), math.abs(dy))
    animate(ms, function(p)
        box(widget, px(ax + dx * p), py(ay + dy * p), TILE, TILE)
    end, function()
        widget:destroy()
    end)
    coroutine.yield(ms)
    if name then
        self:fx(bx, by, name)
    end
end

-- the corner of the stage: a picture and a word (a time, a count), one at a
-- time
function P:chip(name, text)
    if self.corner then
        self.corner:destroy()
        self.corner = nil
    end
    if not name then
        return
    end
    self:light(name)
    local chip = new('UIWidget', self.top, 0, 3, 10, 18)
    chip:setBackgroundColor('#000000b0')
    picture(chip, S.icon(name), 3, 1, 16)
    local label = g_ui.createWidget('UILabel', chip)
    label:setPhantom(true)
    label:setFont('verdana-11px-antialised')
    label:setColor('#ffffff')
    label:setText(text or '')
    label:addAnchor(AnchorLeft, 'parent', AnchorLeft)
    label:addAnchor(AnchorTop, 'parent', AnchorTop)
    local w = text and label:getTextSize().width or 0
    box(label, 22, 2, w, 14)
    local wide = text and 27 + w or 22
    chip:setWidth(wide)
    chip:setMarginLeft(S.WIDTH - wide - 3)
    self.corner = chip
end

-- a row of studs that fills: Fervor, harmony, the third blow
function P:pips(max, colour)
    local row = new('UIWidget', self.top, 3, 4, max * 10 + 4, 14)
    row:setBackgroundColor('#000000b0')
    row.list = {}
    for i = 1, max do
        local pip = new('UIWidget', row, 3 + (i - 1) * 10, 3, 8, 8)
        pip:setBackgroundColor('#ffffff20')
        pip:setBorderWidth(1)
        pip:setBorderColor('#000000')
        row.list[i] = pip
    end
    row.colour = colour or S.GOLD
    return row
end

function P:fill(row, n)
    for i, pip in ipairs(row.list) do
        pip:setBackgroundColor(i <= n and row.colour or '#ffffff20')
    end
end

-- the die over somebody's head: it rolls, then shows its face
function P:dice(a, face)
    local widget = picture(self.top, IMG .. 'scene_die', px(a.x) + (TILE - 26) / 2, math.max(0, py(a.y) - 36), 26)
    local function show(n)
        widget:setImageClip(torect((n - 1) * 26 .. ' 0 26 26'))
    end
    for i = 1, 6 do
        show((face + i * 2) % 6 + 1)
        coroutine.yield(70)
    end
    show(face)
    self.rolled = widget
    return widget
end

-- a picture of ours on a square
-- the omen the die gave, lit in the card's table (card.lua, omens)
-- a picture over a head, in the die's place (nil: none)
function P:over(a, name)
    if self.rolled and not self.rolled:isDestroyed() then
        self.rolled:destroy()
        self.rolled = nil
    end
    if name then
        self.rolled = picture(self.top, S.icon(name), px(a.x) + (TILE - 31) / 2, math.max(0, py(a.y) - 38), 31)
    end
end

function P:omen(n)
    if self.values and self.values.omen then
        self.values.omen(n)
    end
end

function P:icon(x, y, name, size)
    size = (size or 24) * K
    return picture(self.top, S.icon(name), px(x) + (TILE - size) / 2, py(y) + (TILE - size) / 2, size)
end

-- a type's picture on a hexagon's corner, on a dark disc of its own: over a
-- bonus with the same picture the two ran together
local function corner(hex, tag)
    local x = 27 * hex.k + 3 * (hex.k - 1)
    picture(hex, IMG .. 'scene_disc', x, 0, 20)
    picture(hex, tag, x + 3, 3, 14)
end

-- the bonus among its neighbours, as on his board: v.near = { { icon, clip,
-- counts, on }... } from trama.lua, the middle one first (side 0 to 5 the
-- rest). Returns the neighbours' plates.
local HEX = 23
function P:hexes(near, large)
    local k = large and S.HEIGHT >= 200 and 1.2 or 1
    local HEX = HEX * k
    local group = new('UIWidget', self.top, 0, 0, S.WIDTH, S.HEIGHT)
    group:setBackgroundColor('#14110fd0')
    self.board = group
    local cx, cy = 82, S.HEIGHT / 2
    local list = {}
    local function plate(x, y, info)
        local hex = picture(group, IMG .. 'scene_hex', x - 23 * k, y - 21 * k, 47 * k, 43 * k)
        hex.k = k
        hex.lit = picture(hex, IMG .. 'scene_hex_lit', 0, 0, 47 * k, 43 * k)
        hex.lit:hide()
        if info and info.icon then
            -- (one with a picture of its own fills its hexagon)
            hex.icon = info.face and picture(hex, info.icon, 4 * k, 4 * k, 39 * k, 35 * k) or picture(hex, info.icon, 12 * k, 10 * k, 23 * k, 23 * k)
            if info.clip and not info.face then
                hex.icon:setImageClip(torect(info.clip))
            end
            hex.icon:setOpacity(info.on and 0.75 or info.counts and 0.55 or 0.3)
        end
        -- (which of them would count, before any is on)
        if info and info.counts and not info.on and self.values and self.values.kin then
            corner(hex, self.values.kin)
        end
        return hex
    end
    for side, info in pairs(near or {}) do
        if side > 0 then
            local angle = math.rad(60 * side - 30)
            local far = HEX * math.sqrt(3) + 1
            list[side] = plate(cx + math.cos(angle) * far, cy + math.sin(angle) * far, info)
        end
    end
    local middle = near and near[0]
    middle = plate(cx, cy, middle and { icon = middle.icon, face = middle.face, clip = middle.clip, on = true })
    middle.lit:setImageColor('#ffffff')
    middle.lit:show()
    if middle.icon then
        middle.icon:setOpacity(1)
    end
    return list
end

-- `tag`: what makes it count, on its corner
function P:lightHex(hex, colour, cross, tag)
    hex.lit:setImageColor(colour)
    hex.lit:show()
    if hex.icon then
        hex.icon:setOpacity(1)
    end
    if cross then
        picture(hex, S.icon('blocked'), 14, 12, 18)
    end
    if tag then
        corner(hex, tag)
    end
end

function P:noHexes()
    if self.board then
        self.board:destroy()
        self.board = nil
    end
end

local function line(parent, x, y, text, font, colour)
    local label = g_ui.createWidget('UILabel', parent)
    label:setPhantom(true)
    label:setColor(colour)
    label:setText(text)
    if font then
        label:setFont(font)
    else
        label:setTTFFont('verdana-bold', 20, 1, '#000000')
    end
    label:addAnchor(AnchorLeft, 'parent', AnchorLeft)
    label:addAnchor(AnchorTop, 'parent', AnchorTop)
    local size = label:getTextSize()
    box(label, x, y, size.width + 2, size.height)
    return size.width
end

-- beside the hexes: how many count, times what each gives, and the sum
function P:count(n, each)
    if self.sum then
        self.sum:destroy()
    end
    self.sum = new('UIWidget', self.board or self.top, 172, S.HEIGHT / 2 - 24, S.WIDTH - 172, 60)
    line(self.sum, 0, 0, TramaScheme.times(each, n), nil, n > 0 and S.WHITE or '#ff9a5a')
    if n > 0 then
        line(self.sum, 0, 28, n .. ' x ' .. each, 'verdana-11px-antialised', '#cac6c0')
    else
        line(self.sum, 0, 28, S.say('nenhum ao lado', 'none beside it'), 'verdana-11px-antialised', '#ff9a5a')
    end
    -- (as much as this place can give)
    local most = 0
    for side, info in pairs(self.values and self.values.near or {}) do
        most = most + (side > 0 and info.counts and 1 or 0)
    end
    if n < most then
        line(self.sum, 0, 43, S.say('aqui, até ', 'up to ') .. TramaScheme.times(each, most) .. S.say('', ' here'), 'verdana-11px-antialised', '#cac6c0')
    end
end

-- beside the board: it works like this, or it does not
function P:verdict(works)
    local group = new('UIWidget', self.board or self.top, 152, S.HEIGHT / 2 - 12, S.WIDTH - 146, 24)
    picture(group, S.icon(works and 'on' or 'blocked'), 0, 0, 24)
    local label = g_ui.createWidget('UILabel', group)
    label:setPhantom(true)
    label:setFont('Verdana Bold-13px')
    label:setColor(works and '#7ce07c' or '#ff7a6a')
    label:setText(works and S.say('funciona aqui', 'works here') or S.say('não funciona', 'does not work'))
    label:addAnchor(AnchorLeft, 'parent', AnchorLeft)
    label:addAnchor(AnchorTop, 'parent', AnchorTop)
    local size = label:getTextSize()
    box(label, 28, 5, size.width + 1, size.height)
end

function P:fade(widget, ms)
    animate(ms or 300, function(p)
        if not widget:isDestroyed() then
            widget:setOpacity(1 - p)
        end
    end)
end

-- ---------------------------------------------------------------- the stage

-- a picture's file by its short name: ours, else the tag's
function S.icon(name)
    local path = IMG .. 'pic_' .. name
    if g_resources.fileExists(path .. '.png') then
        return path
    end
    return IMG .. 'tag_' .. name
end

function S.stop()
    token = token + 1
    if not run then
        return
    end
    for _, event in ipairs(run.events) do
        removeEvent(event)
    end
    removeEvent(run.ticker)
    run = nil
    if stage and not stage:isDestroyed() then
        stage:destroyChildren()
    end
end

-- everything but the floor goes, and the play starts from its first line
local function clear()
    token = token + 1
    for _, event in ipairs(run and run.events or {}) do
        removeEvent(event)
    end
    if run and run.scene then
        run.scene:destroy()
    end
end

start = function(play, values)
    clear()
    run = { play = play, values = values, moves = {}, events = {}, ticker = run and run.ticker or cycleEvent(tick, 33) }
    local s = setmetatable({ nums = {}, values = values }, P)
    run.scene = new('UIWidget', stage, 0, 0, S.WIDTH, S.HEIGHT)
    for _, layer in ipairs({ 'ground', 'creatures', 'effects', 'top' }) do
        s[layer] = new('UIWidget', run.scene, 0, 0, S.WIDTH, S.HEIGHT)
    end
    run.s = s
    run.co = coroutine.create(play)
    s:light('')
    resume()
end

function S.floor(widget)
    for y = -2, S.ROWS do
        for x = -1, S.COLS do
            local tile = new('UIItem', widget, px(x), py(y), TILE, TILE)
            tile:setItemId(FLOOR)
            tile:setVirtual(true)
            tile:setOpacity(0.5)
        end
    end
end

-- `widget` becomes the stage of `play` until S.stop or the next one
function S.show(widget, play, values)
    S.stop()
    stage = widget
    S.floor(widget)
    start(play, values or {})
end
