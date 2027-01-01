-- Teleport labels: the server sends the list of teleports with their names
-- when the client asks for it (extended opcode 126, JSON). Each one in sight on the
-- player's floor gets its name fixed over the tile, in the same orange as
-- the old floating text, instead of text that blinks every few seconds.
-- The portals of the hunts' hub (the city of Thais round a black hole) are
-- holes one looks into, windows to where they lead: a hunt's or a boss's
-- monster is seen deep inside its own, and comes out while the player is beside
-- it; in the big hole of a gate, the way to more portals, the monsters of its
-- hunts pass by one at a time; a quest's prize floats in its golden hole.
-- The hub in its other form, the universe, has wormholes for gates ("way"):
-- game_shaders draws them, here is only what is seen in there and the words.
-- The events' room (game_shaders/horizon.lua) has portals drawn there too
-- ("event"): here is the name under each, and the hour of the one that opens next.
-- The Linked Tasks' portals have their number: the steps done are faint, the
-- player's own is in gold, and so is the portal that leads to it. In the hub the
-- same gold says which way and which hunts are for the player's own level.
-- Round the universe's great hole are the hunts "em alta" for the player ("orbit";
-- the server's hunt_orbit.lua, through game_huntboard), the nearer the higher the rate:
-- at a new roll the hole draws them in and others come. On the pieces a hunt whose
-- monster gives twice the experience or more says so at its hole, as over the monster.
-- The client answers "ok" so the server stops the floating text.

local OPCODE = 126
local RANGE_X, RANGE_Y = 9, 7

local labels = {}   -- { pos = {x,y,z}, text, level = the hunt's or nil, plate = bool, title = bool,
                    -- outfit = its monster's or nil, step = of the Linked Tasks, mine = bool,
                    -- kind = 'hunt', 'boss', 'quest', 'gate', 'way', 'event' or nil (no hole: only words),
                    -- monster = its name, rate = of an 'orbit', in tenths,
                    -- event = which one, as the Eventos window calls it,
                    -- item = the prize's id, crowd = the outfits of a gate's monsters }
local orbit = {}    -- the labels round the great hole: the player's own, they come by themselves
local shown = {}    -- key -> widget
local refreshEvent
local seen = {}     -- keys already faded in once, so a re-attach does not blink
local lastStep = { x = 0, y = 0 } -- of the player: the view slides after it

-- the middle of the great hole (UniverseMap of game_shaders)
local UniverseMiddle = { x = 5500, y = 1360 }

local function key(p)
    return p.x .. ':' .. p.y .. ':' .. p.z
end

local function viewRange()
    local panel = modules.game_interface and modules.game_interface.getMapPanel()
    local dim = panel and panel:getVisibleDimension()
    if not dim or dim.width <= 0 then
        return RANGE_X, RANGE_Y
    end
    -- the plate pokes above its tile, so the top row is left out
    return math.floor((dim.width - 1) / 2), math.floor((dim.height - 1) / 2) - 1
end

-- (not the map's size by the tiles in view: on a wide screen those at the edges are cut)
local function tileWidth()
    return modules.game_interface and modules.game_interface.getMapTileSize() or 32
end

-- Whether the whole of a hole is in the view, and its words under it: at the
-- edge of the map nothing would cut them, and they would stand over the frame.
-- During a step the view is still sliding: what comes in waits for its end.
local function inView(label, hole, me, walking)
    local panel = modules.game_interface and modules.game_interface.getMapPanel()
    local dim = panel and panel:getVisibleDimension()
    if not dim or dim.width <= 0 then
        dim = { width = 2 * RANGE_X + 1, height = 2 * RANGE_Y + 1 }
    end
    local x, y = label.pos.x + hole.middle - 0.5 - me.x, label.pos.y + hole.middle - 0.5 - me.y
    local right, low = math.abs(x) + hole.ring, math.abs(y) + hole.ring
    local whole = right <= dim.width / 2 and low <= dim.height / 2
    local late = walking and (x * lastStep.x > 0 and right + 1 > dim.width / 2 or y * lastStep.y > 0 and low + 1 > dim.height / 2)
    return whole and not late, whole and late, y <= 0 or low + 15 / tileWidth() <= dim.height / 2
end

-- the Linked Task the player is at (past the last one when all are done)
local function ownStep()
    local tasks = modules.game_hunttasks
    local state = tasks and tasks.getState and tasks.getState()
    local trail = state and state.trail
    return trail and tonumber(trail.index) or nil
end

-- the level the hunts of the player's own strength have: the highest one he has reached
local function ownLevel()
    local player = g_game.getLocalPlayer()
    local level, best = player and player:getLevel() or 0, 0
    for _, label in ipairs(labels) do
        if label.kind == 'hunt' and not label.step and label.level and label.level <= level then
            best = math.max(best, label.level)
        end
    end
    return best
end

-- whether a way of the universe ("190 a 230", "540 ou mais") is that of a level;
-- between two of them it is the easier one
local function leadsTo(label, best)
    local low, high = label.text:match('(%d+) a (%d+)')
    if low then
        return best >= tonumber(low) and best <= tonumber(high)
    end
    low = label.text:match('^%D*(%d+) ou mais')
    return low ~= nil and best >= tonumber(low)
end

local function alive(widget)
    -- the map drops attached widgets when it re-reads a tile from the server
    return widget and not widget:isDestroyed() and widget:getParent() ~= nil
end

-- The holes of a hunt, of a quest or a boss, and of a gate, in tiles: the
-- radius of the black disc, where the light round it ends, and the middle, from
-- the upper left corner of the label's tile
local HOLE = { name = 'Hole', disc = 12.8 / 32, ring = 15 / 32, middle = 0.5 }
local GOLD = { name = 'Hole', disc = 11.7 / 32, ring = 15.5 / 32, middle = 0.5 }
local GATE = { name = 'Gate', disc = 22.8 / 32, ring = 29.5 / 32, middle = 0 }
-- (`foot`: where the words begin, under its lip)
local WAY = { name = 'Gate', disc = 25 / 32, ring = 29.5 / 32, foot = 34 / 32, middle = 0, drawn = true }
local BIG = { gate = GATE, way = WAY }
-- (round the great hole, on nothing but glass: a little bigger)
local ORB = { name = 'Hole', disc = 17.5 / 32, ring = 20 / 32, middle = 0.5 }
local EVENT = { ring = 46 / 32, foot = 48 / 32, middle = 0.5 }
-- the numbers of their shaders (hole.frag): how small a small and a big monster
-- are drawn (hundredths), as sharp as the size of the window needs
local ZOOMS = { Hole = { small = 140, big = 220, radius = 24 }, Gate = { small = 90, big = 140, radius = 32 } }
local SMALL_BODY = 22 -- the radius of a monster in its picture, in pixels: more is a big one

local OUT = 200        -- ms a monster takes to come out of its hole, or to go back
local STAY = 2600      -- ms a monster stays in a gate, at least
local CHANGE = 380     -- ms it takes to go, and the next one to come
local FLOAT = 3600     -- ms a prize takes to go up and down once
local BREATH = 4200    -- ms the light round the player's own way takes to come and go
local OWN = '#ffd75e'  -- what is the player's own
-- the quests' names, short enough to stand under a hole
local SHORT = {
    ['Helmet of the Ancients'] = 'Ancients', ['Master Annihilation'] = 'Master Anni', ['Dragon Scale Legs'] = 'Dragon Legs',
    ['Ferumbras Ascending'] = 'Ferumbras'
}
local HEAT = 20        -- a rate, in tenths, from which a hunt's hole says it
local PULL, COME = 1100, 700 -- ms the great hole takes to draw a monster in, and the next one to appear
local ASIDE, UP = 0.2, 0.34 -- tiles a monster that is out keeps away from the player: not over him and his name

local beat             -- the one timer of all that moves
local hurry = false    -- a monster is to come out, or to go back: do not wait for the slow beat
local changing         -- the gate whose monster is going: one at a time
local nextChange = 0

-- Hunts of the same level with the same monster are told apart by a number, in the order one reads them
local ROMAN = { 'I', 'II', 'III', 'IV', 'V', 'VI', 'VII', 'VIII', 'IX', 'X', 'XI', 'XII' }

local function shaderName(hole, small)
    return 'Teleport ' .. hole.name .. (small and ' small' or ' big')
end

local function getShader(name)
    return g_shaders and g_shaders.getShader and g_shaders.getShader(name)
end

-- four shaders for all the monsters (the engine has room for 255 in all)
local function makeShaders()
    if getShader(shaderName(HOLE, true)) or not (g_shaders and g_shaders.createFragmentShaderFromCode) then
        return
    end
    -- (the light mode runs no shader: the monster is drawn small)
    if g_window.isLightMode and g_window.isLightMode() then
        return
    end
    local path = '/game_tplabels/hole.frag'
    local code = g_resources.fileExists(path) and g_resources.readFileContents(path)
    if not code then
        return
    end
    for _, hole in ipairs({ HOLE, GATE }) do
        for _, small in ipairs({ true, false }) do
            local zooms = ZOOMS[hole.name]
            local zoom = small and zooms.small or zooms.big
            local numbers = string.format('#define RADIUS %d.0\n#define ZOOM %d.%02d\n', zooms.radius, math.floor(zoom / 100), zoom % 100)
            g_shaders.createFragmentShaderFromCode(shaderName(hole, small), numbers .. code, true)
            g_shaders.setupOutfitShader(shaderName(hole, small))
        end
    end
end

-- Where a monster stands in its picture and its radius (bodies.lua); one that
-- was not measured is taken as centred, small or big by the shape of the picture
local function bodyOf(outfit)
    local body = MONSTER_BODIES and MONSTER_BODIES[outfit.type]
    if body then
        return body
    end
    local thing = outfit.type > 0 and g_things.getThingType(outfit.type, ThingCategoryCreature)
    local small = not thing or thing:getWidth() * thing:getHeight() < 2 or thing:getDisplacementX() >= 8
    return { 0, 0, small and 18 or 33 }
end

local function square(size)
    size = math.floor(size + 0.5)
    return { width = size, height = size }
end

-- a monster's picture with its body `lift` pixels over the middle of the hole
-- and `side` to its right: scale, how many pixels of the screen one of its own
-- takes; size, of the widget
local function put(creature, body, scale, size, lift, side)
    size = math.floor(size + 0.5)
    creature:setSize({ width = size, height = size })
    creature:setMarginLeft(math.floor(0.5 - body[1] * scale + side))
    creature:setMarginTop(math.floor(0.5 - body[2] * scale - lift))
end

-- The monster in its window, the bigger ones a little bigger. The shader draws
-- it smooth; without it (not made yet, or a monster that is an item) the engine
-- draws it small, and that is all
local function dress(widget, outfit)
    local hole, inside, body = widget.hole, widget.inside, bodyOf(outfit)
    local zooms, small = ZOOMS[hole.name], body[3] <= SMALL_BODY
    local name = shaderName(hole, small)
    if widget.outfit ~= outfit then
        widget.outfit = outfit
        inside:setOutfit(outfit)
        if not widget.crowd then
            widget.out:setOutfit(outfit)
        end
    end
    local grown = math.max(0, math.min(1, (body[3] - 14) / 20))
    local scale = hole.disc * widget.tile * (0.72 + 0.18 * grown) * (widget.boss and 1.05 or 1) / body[3]
    local smooth = outfit.type > 0 and getShader(name) ~= nil
    inside:setShader(smooth and name or '')
    put(inside, body, scale, 64 * scale * (smooth and (small and zooms.small or zooms.big) / 100 or 1), 0, 0)
    -- and out of it: as big as in the game, a little less for the big ones
    widget.scale = scale
    widget.full = math.min((0.48 + 0.12 * grown) * widget.tile / body[3], 1.15 * widget.tile / 32) * (widget.boss and 1.15 or 1)
    widget.lift = math.max(0, body[3] * widget.full * 0.8 - 0.28 * widget.tile)
end

-- how far the monster is out of its hole (widget.open, 0 to 1): small and deep
-- in it, or as big as in the game and a little over it, with its name
local function pose(widget)
    local open = widget.open
    local ease = open * open * (3 - 2 * open)
    if widget.outfit and not widget.crowd then
        local light = widget.faint and 0.45 or 1
        widget.inside:setOpacity(light * (1 - ease))
        widget.out:setVisible(open > 0)
        if open > 0 then
            local scale = widget.scale + (widget.full - widget.scale) * ease
            put(widget.out, bodyOf(widget.outfit), scale, 64 * scale, (widget.lift + widget.up) * ease, widget.side * ease)
            widget.out:setOpacity(math.min(1, open * 2) * light)
        end
    end
    widget.name:setOpacity(widget.named and 1 or ease)
end

-- the one that comes next in a gate is drawn already, as a dot nobody sees:
-- its picture has to be there when it is its turn
local function fetch(widget)
    if #widget.crowd > 1 then
        widget.out:setOutfit(widget.crowd[widget.turn % #widget.crowd + 1])
        widget.out:setSize({ width = 2, height = 2 })
        widget.out:setOpacity(0.02)
        widget.out:setVisible(true)
    end
end

-- a monster on its way from its portal to the great hole: slow at first, then faster
-- and smaller, till it is gone
local function pull(widget, part)
    local ease = part * part * part
    local zooms, body = ZOOMS[widget.hole.name], bodyOf(widget.outfit)
    local scale = widget.scale * (1 - 0.85 * ease)
    local smooth = getShader(shaderName(widget.hole, body[3] <= SMALL_BODY)) ~= nil
    put(widget.inside, body, scale, 64 * scale * (smooth and (body[3] <= SMALL_BODY and zooms.small or zooms.big) / 100 or 1), -widget.toHole.y * widget.tile * ease, widget.toHole.x * widget.tile * ease)
    widget.inside:setOpacity(1 - ease * ease * ease)
end

-- the next monster of a gate
local function nextOf(widget)
    widget.turn = widget.turn % #widget.crowd + 1
    dress(widget, widget.crowd[widget.turn])
    fetch(widget)
end

-- One timer for all that moves on the screen: quick while a monster comes out
-- or changes, slow for the prizes, none when nothing moves. The gates change
-- one after the other, the one that waited the longest first.
local function pulse()
    beat, hurry = nil, false
    local now = g_clock.millis()
    local quick, slow = false, false
    local waiting
    if changing and (not alive(changing) or not changing.crowd) then
        changing = nil
    end
    for _, widget in pairs(shown) do
        if widget.hole and alive(widget) then
            if widget.open ~= widget.goal then
                local step = (now - widget.moved) / OUT
                widget.moved = now
                if widget.open < widget.goal then
                    widget.open = math.min(widget.goal, widget.open + step)
                else
                    widget.open = math.max(widget.goal, widget.open - step)
                end
                pose(widget)
                quick = quick or widget.open ~= widget.goal
            end
            if widget.pulled then
                quick = true
                pull(widget, math.min(1, (now - widget.pulled) / PULL))
            elseif widget.came then
                local part = math.min(1, (now - widget.came) / COME)
                quick = quick or part < 1
                widget.inside:setOpacity(part * (1 - widget.open))
                widget.came = part < 1 and widget.came or nil
            end
            if widget.crowd and #widget.crowd > 1 then
                slow = true
                if now - widget.since >= STAY and (not waiting or widget.since < waiting.since) then
                    waiting = widget
                end
            end
            if widget.own then
                slow = true
                widget.glow:setOpacity(0.55 + 0.35 * math.sin(now % BREATH / BREATH * 2 * math.pi))
            end
            if widget.floats then
                slow = true
                local lift = math.floor(math.sin((now % FLOAT / FLOAT + widget.phase) * 2 * math.pi) * 2 * widget.tile / 32 + 0.5)
                if lift ~= widget.floated then
                    widget.floated = lift
                    widget.prize:setMarginBottom(lift)
                end
            end
        end
    end
    if not changing and waiting and now >= nextChange then
        changing = waiting
        changing.since, changing.went = now, false
    end
    if changing then
        local part = (now - changing.since) / CHANGE
        if part >= 1 and not changing.went then
            changing.went = true
            nextOf(changing)
        end
        changing.inside:setOpacity(part < 1 and 1 - part or math.min(1, part - 1))
        if part >= 2 then
            changing, nextChange = nil, now + 300
        end
    end
    if quick or slow or changing then
        beat = scheduleEvent(pulse, quick and 20 or changing and 45 or 100)
    end
end

-- the words over the wormhole to the player's own Linked step, and over its
-- portal: "Linked Tasks" and nothing more
local function fillOwn(widget, label)
    widget.name:setText(label.text)
    widget.level:setText('')
    widget:setHeight(widget.name:getHeight() + math.floor(tileWidth() * 1.2))
end

-- an event's name, and under it that it is open, or its hour if it is the next
local function fillEvent(widget, label)
    local when, soonest = '', nil
    for _, event in ipairs(modules.game_minigame and modules.game_minigame.openings and modules.game_minigame.openings() or {}) do
        if event.open and event.key == label.event then
            when = 'Aberto agora'
        elseif not soonest or event.wait < soonest.wait then
            soonest = event
        end
    end
    if when == '' and soonest and soonest.key == label.event then
        when = soonest.hour
    end
    local tile = tileWidth()
    local drawn = when .. '|' .. tile
    if widget.drawn == drawn then
        return
    end
    widget.drawn = drawn
    for index, text in ipairs({ widget.title, widget.hour }) do
        if tile >= 44 then
            text:setTTFFont('verdana-bold', math.floor(tile * (index == 1 and 0.215 or 0.185) + 0.5), 1, '#000000')
        else
            text:setFont('verdana-11px-rounded')
        end
    end
    widget.title:setText(label.text)
    widget.hour:setText(when)
    widget:setSize({ width = math.max(widget.title:getWidth(), widget.hour:getWidth()), height = widget.title:getHeight() + widget.hour:getHeight() + 2 })
end

-- the experience rate of a monster now, in tenths (game_huntboard)
local function rateOf(name)
    local board = modules.game_huntboard
    return board and board.rateOf and board.rateOf(name) or 10
end

-- a title in the events' room, over the champions
local function fillTitle(widget)
    local tile = tileWidth()
    if widget.tile == tile then
        return
    end
    widget.tile = tile
    if tile >= 44 then
        widget:setTTFFont('verdana-bold', math.floor(tile * 0.215 + 0.5), 1, '#000000')
    else
        widget:setFont('verdana-11px-rounded')
    end
    widget:resizeToText()
end

local function makeHole(label)
    local widget = g_ui.createWidget('TeleportHole')
    widget:setId('tplabel_' .. key(label.pos))
    widget.hole = BIG[label.kind] or label.kind == 'hunt' and HOLE or label.kind == 'orbit' and ORB or GOLD
    widget.phase = (label.pos.x * 7 + label.pos.y * 13) % 16 / 16 -- (no two next to each other move together)
    widget.boss = label.kind == 'boss'
    widget.open, widget.goal, widget.moved, widget.side, widget.up = 0, 0, 0, 0, 0
    if BIG[label.kind] and not label.mine then
        widget.crowd = #label.crowd > 0 and label.crowd or label.outfit and { label.outfit } or nil
        widget.turn = widget.crowd and (label.pos.x + label.pos.y) % #widget.crowd + 1
        widget.since = g_clock.millis()
    end
    if label.kind == 'quest' then
        widget.depth:setImageSource('/game_tplabels/images/depth-gold')
        widget.name:setColor('#ffe2a0')
    elseif label.kind == 'boss' then
        widget.depth:setImageSource('/game_tplabels/images/depth-gold')
    end
    if label.kind == 'orbit' then
        widget.mark:setImageSource('/game_tplabels/images/orbit')
        widget.toHole = label.toHole
    end
    if widget.hole.drawn then
        widget.depth:setVisible(false)
        widget.rim:setVisible(false)
    end
    if label.item and not label.outfit and not widget.crowd then
        widget.prize:setItemId(label.item)
        widget.prize:setVisible(true)
        widget.rim:setVisible(false)
        widget.floats = label.kind == 'quest'
    end
    return widget
end

local function fillHole(widget, label, me, own, best)
    local dx, dy = math.abs(label.pos.x - me.x), math.abs(label.pos.y - me.y)
    local near = not BIG[label.kind] and dx <= 1 and dy <= 2
    if label.kind == 'quest' then
        near = dx <= 3 and dy <= 1
    end
    if widget.pulled then
        return
    end
    local heat = label.kind == 'hunt' and label.monster and rateOf(label.monster) or 0
    local current = label.step ~= nil and label.step == own
    local fit = best > 0 and (label.kind == 'way' and leadsTo(label, best) or label.kind == 'hunt' and not label.step and label.level == best)
    local tile = tileWidth()
    if widget.goal ~= (near and 1 or 0) then
        widget.goal = near and 1 or 0
        widget.moved = g_clock.millis()
        hurry = true
    end
    if near then
        local side = (label.pos.x > me.x and ASIDE or label.pos.x < me.x and -ASIDE or 0) * tile
        local up = label.pos.y < me.y and UP * tile or 0
        if side ~= widget.side or up ~= widget.up then
            widget.side, widget.up, widget.drawn = side, up, nil
        end
    end
    -- (on a phone the wormholes are so close that their words would lie over each
    -- other: there each has them as he comes near)
    local read = not widget.hole.drawn or tile >= 25 or math.max(dx, dy) <= 2
    local ready = getShader(shaderName(widget.hole, true)) ~= nil
    local drawn = table.concat({ near and 1 or 0, own or 0, tile, ready and 1 or 0, read and 1 or 0, fit and 1 or 0, heat, label.kind == 'orbit' and label.text .. label.rate or '' }, '|')
    if widget.drawn == drawn then
        return
    end
    widget.drawn = drawn
    widget.tile = tile
    widget.named = current
    widget.faint = label.step and own and label.step < own
    widget:setSize({ width = math.floor(tile * 5), height = math.floor(tile * 5) })
    widget.depth:setSize(square(widget.hole.disc * 2 * tile))
    widget.rim:setSize(square(widget.hole.disc * 2 * tile))
    local monster = widget.crowd and widget.crowd[widget.turn] or label.outfit
    if label.mine then
        monster = nil -- in the wormhole of the Linked Tasks, that of the step he is at
        for _, other in ipairs(labels) do
            monster = monster or other.step and other.step == own and other.outfit
        end
    end
    if monster then
        dress(widget, monster)
        if widget.crowd then
            fetch(widget)
        end
    end
    -- (gold round what is of his own level: a ring that stays, and in a wormhole a light that breathes)
    widget.mark:setVisible(fit or label.kind == 'orbit')
    widget.mark:setSize(square(widget.hole.ring * 2 * tile * 1.02 / 0.80))
    widget.own = fit and label.kind == 'way'
    widget.glow:setVisible(widget.own)
    widget.glow:setSize(square(widget.hole.disc * 2 * tile * 1.6))
    widget.prize:setSize(square((BIG[label.kind] and 1.05 or 0.76) * tile))
    -- the words: the level or the step far away, all of it beside the hole
    local foot = ''
    if BIG[label.kind] then
        foot = read and label.text:gsub('^[Ll]evel ', '') or ''
    elseif label.kind == 'orbit' then
        foot = string.format('x%.1f xp', label.rate / 10):gsub('%.', ',')
    elseif label.level and (near or current) then
        foot = 'level ' .. label.level
    elseif label.step then
        foot = label.step .. '.'
    elseif label.level then
        -- (of several with the same monsters, which one: "265 IV")
        foot = label.level .. (label.which > 1 and ' ' .. (ROMAN[label.which] or label.which) or '')
    elseif label.kind == 'quest' or label.kind == 'boss' then
        foot = SHORT[label.text] or label.text
    end
    -- (larger on a large screen: they are read from all over it, on snow and sand too)
    if tile >= 44 then
        widget.level:setTTFFont('verdana-bold', math.floor(tile * (widget.hole.drawn and 0.23 or label.level and 0.205 or 0.185) + 0.5), 1, '#000000')
    else
        widget.level:setFont('verdana-11px-rounded')
    end
    widget.level:setText(foot)
    widget.level:setMarginTop(math.floor((widget.hole.foot or widget.hole.ring) * tile + 1))
    widget.level:setOpacity(widget.faint and not near and 0.45 or 1)
    -- (a quest and a boss have their name under the hole, always)
    widget.name:setText((label.kind == 'hunt' or label.kind == 'orbit' or label.step) and label.text or '')
    if label.step then
        widget.name:setColor(current and '#ffd75e' or '#f4ead6')
        widget.level:setColor(current and '#ffd75e' or '#ffffff')
    elseif label.kind == 'hunt' or label.kind == 'way' then
        widget.level:setColor(fit and OWN or '#ffffff')
    elseif label.kind == 'orbit' then
        widget.level:setColor(OWN)
    end
    -- (x3, on the ring's shoulder: out of the way of the monster's name)
    widget.heat:setVisible(heat >= HEAT and not near)
    if heat >= HEAT then
        if tile >= 44 then
            widget.heat:setTTFFont('verdana-bold', math.floor(tile * 0.215 + 0.5), 1, '#000000')
        else
            widget.heat:setFont('verdana-11px-rounded')
        end
        widget.heat:setText('x' .. math.floor(heat / 10 + 0.5))
        widget.heat:setMarginLeft(math.floor(0.34 * tile))
        widget.heat:setMarginBottom(math.floor(0.24 * tile))
    end
    -- (over the monster, out of its hole; the player's own step has it always)
    widget.rise = widget.hole.ring * tile
    if widget.outfit and (near or not current) then
        widget.rise = math.max(widget.rise, widget.lift + widget.up + bodyOf(widget.outfit)[3] * widget.full * 0.85)
    end
    widget.rise = math.floor(widget.rise + 2)
    widget.name:setMarginBottom(widget.rise + math.floor(widget.name:getHeight() / 2))
    pose(widget)
end

-- The pictures of the monsters are read from the disk (in the browser, from the
-- net) the first time each is drawn, and until then its hole is empty: all are
-- drawn once, one after the other, as a dot nobody sees, those of the gates first.
local warming, warmer
local function warm()
    if warming then
        removeEvent(warming)
        warming = nil
    end
    local queue, known = {}, {}
    local function add(outfit)
        local id = outfit and outfit.type or 0
        if id > 0 and not known[id] then
            known[id] = true
            queue[#queue + 1] = outfit
        end
    end
    for _, label in ipairs(labels) do
        for _, outfit in ipairs(label.crowd) do
            add(outfit)
        end
    end
    for _, label in ipairs(labels) do
        add(label.outfit)
    end
    local at = 0
    local function step()
        warming = nil
        at = at + 1
        local map = modules.game_interface and modules.game_interface.getMapPanel()
        if not queue[at] or not map then
            if warmer and not warmer:isDestroyed() then
                warmer:destroy()
            end
            warmer = nil
            return
        end
        if not warmer or warmer:isDestroyed() then
            warmer = g_ui.createWidget('TeleportWarm', map)
        end
        warmer:setOutfit(queue[at])
        warming = scheduleEvent(step, 90)
    end
    if #queue > 0 then
        warming = scheduleEvent(step, 1500)
    end
end

local function crossed(a, b)
    return a.left < b.right and b.left < a.right and a.top < b.bottom and b.top < a.bottom
end

-- where a text is, in pixels of the map
local function textBox(text, x, top)
    local half = text:getWidth() / 2
    return { left = x - half - 2, right = x + half + 2, top = top + 1, bottom = top + text:getHeight() - 1 }
end

-- No two texts over each other: of the names shown, the farther ones go up a
-- line, and none is over the player's own; a level that a name covers is left
-- out, and a plate goes down past the level of the hole over it
local function tidy(wanted, me)
    local tw = tileWidth()
    -- (the player's name and bars, over his head)
    local x, y = (me.x + 0.5) * tw, (me.y - 0.4) * tw
    local texts = { { left = x - 32, right = x + 32, top = y - 8, bottom = y + 13 } }
    local names, levels, plates = {}, {}, {}
    for k, label in pairs(wanted) do
        local widget = shown[k]
        if widget and alive(widget) then
            if widget.hole then
                widget.midX, widget.midY = (label.pos.x + widget.hole.middle) * tw, (label.pos.y + widget.hole.middle) * tw
                widget.far = (math.abs(label.pos.x - me.x) + math.abs(label.pos.y - me.y)) * 1000 + label.pos.x % 1000
                levels[#levels + 1] = widget
                if (widget.goal == 1 or widget.named) and widget.name:getText() ~= '' then
                    names[#names + 1] = widget
                end
            elseif label.plate then
                plates[#plates + 1] = { widget = widget, x = (label.pos.x + 0.5) * tw, top = label.pos.y * tw + widget.atY }
            end
        end
    end
    table.sort(names, function(a, b) return a.far < b.far end)
    for _, widget in ipairs(names) do
        local high = widget.name:getHeight()
        local up = 0
        for _ = 1, 4 do
            local box = textBox(widget.name, widget.midX, widget.midY - widget.rise - up - high)
            local under
            for _, other in ipairs(texts) do
                if crossed(box, other) then
                    under = math.min(under or other.top, other.top)
                end
            end
            if not under then
                texts[#texts + 1] = box
                break
            end
            up = math.ceil(widget.midY - widget.rise - under)
        end
        widget.name:setMarginBottom(math.floor(widget.rise + up + high / 2))
    end
    local boxes = {}
    for i, widget in ipairs(levels) do
        local box = textBox(widget.level, widget.midX, widget.midY + (widget.hole.foot or widget.hole.ring) * tw + 1)
        local free = true
        for n = 2, #texts do
            free = free and not crossed(box, texts[n])
        end
        widget.level:setVisible(widget.footed and (free or widget.goal == 1))
        boxes[i] = box
    end
    for _, plate in ipairs(plates) do
        local box = textBox(plate.widget, plate.x, plate.top)
        for _, level in ipairs(boxes) do
            if crossed(box, level) then
                plate.widget.atY = plate.widget.atY + math.ceil(level.bottom - box.top + 3)
                break
            end
        end
    end
end

local function makeWidget(label)
    if label.mine and not label.kind then
        local widget = g_ui.createWidget('TeleportOwn')
        widget:setId('tplabel_' .. key(label.pos))
        return widget
    end
    if label.kind == 'event' then
        local widget = g_ui.createWidget('TeleportEvent')
        widget:setId('tplabel_' .. key(label.pos))
        return widget
    end
    if label.kind then
        return makeHole(label)
    end
    local widget = g_ui.createWidget(label.title and 'TeleportTitle' or label.plate and 'TeleportPlate' or 'TeleportLabel')
    widget:setId('tplabel_' .. key(label.pos))
    if label.level then
        -- the level under the name, paler: "Dragons" / "level 60"
        widget:setColoredText(string.format('{%s, #fe6500}{\nlevel %d, #f0e6d0}', label.text:gsub('[{}]', ''), label.level))
    else
        widget:setText(label.text)
    end
    widget:resizeToText()
    return widget
end

-- where a widget goes: its corner from its tile's (put there at the end of refresh)
local function place(widget)
    -- centred over the tile, where the old floating text used to appear
    local tw = tileWidth()
    if widget.hole then
        -- round the middle of the hole: a gate's is a corner of its tile
        local middle = widget.hole.middle * tw
        widget.atX = math.floor(middle - widget:getWidth() / 2 + 0.5)
        widget.atY = math.floor(middle - widget:getHeight() / 2 + 0.5)
        return
    end
    if widget.hour then -- (an event's: under its portal)
        widget.atX = math.floor(EVENT.middle * tw - widget:getWidth() / 2 + 0.5)
        widget.atY = math.floor((EVENT.middle + EVENT.foot) * tw + 0.5)
        return
    end
    if widget.level then
        -- the words of the way to one's own step, over and under the portal
        widget.atX = math.floor((tw - widget:getWidth()) / 2)
        widget.atY = math.floor(tw + 6 - widget:getHeight())
        return
    end
    widget.atX = math.floor((tw - widget:getWidth()) / 2)
    widget.atY = -math.floor(widget:getHeight() * 0.5)
end

-- Labels of one row that would overlap (the temple's "Teleportes" and
-- "Trainers" stand on next-door teleports, and both centred read
-- "TelepoTrainers"): from left to right, a label that would run into the
-- last one left on the line goes up one line. Runs after place().
local function separate(wanted)
    local tw = tileWidth()
    local rows = {}
    for k, label in pairs(wanted) do
        local widget = shown[k]
        if widget and not widget:isDestroyed() and not widget.level then
            local row = label.pos.y .. ':' .. label.pos.z
            rows[row] = rows[row] or {}
            table.insert(rows[row], { x = label.pos.x, widget = widget })
        end
    end
    for _, row in pairs(rows) do
        if #row > 1 then
            table.sort(row, function(a, b) return a.x < b.x end)
            local lastRight
            for _, entry in ipairs(row) do
                local width = entry.widget:getWidth()
                local left = entry.x * tw + (tw - width) / 2
                if lastRight and left < lastRight + 10 then
                    entry.widget.atY = entry.widget.atY - entry.widget:getHeight()
                else
                    lastRight = left + width
                end
            end
        end
    end
end

local function clear()
    if beat then
        removeEvent(beat)
        beat = nil
    end
    changing = nil
    for k, widget in pairs(shown) do
        if not widget:isDestroyed() then
            widget:destroy()
        end
        shown[k] = nil
    end
end

local scheduleRefresh

-- (the map drops all the labels of what it reads again: one refresh for them all)
local refresh, pending
local function again()
    if not pending then
        pending = true
        addEvent(function()
            pending = false
            refresh()
        end)
    end
end

function refresh()
    local player = g_game.getLocalPlayer()
    if not player or #labels == 0 then
        return
    end
    local me = player:getPosition()
    if not me then
        return
    end
    local rx, ry = viewRange()
    local wanted, footed = {}, {}
    local walking, waits = player:isWalking(), false
    local own, before = ownStep(), false
    local best = ownLevel()
    for _, label in ipairs(labels) do
        local p = label.pos
        if label.step and label.step == own and p.z == me.z and math.abs(p.x - me.x) <= 1 and math.abs(p.y - me.y) <= 2 then
            before = true
        end
        if p.z == me.z and math.abs(p.x - me.x) <= rx + 1 and math.abs(p.y - me.y) <= ry + 2 then
            if label.kind then
                local whole, late, foot = inView(label, BIG[label.kind] or label.kind == 'event' and EVENT or label.kind == 'orbit' and ORB or HOLE, me, walking)
                waits = waits or late
                if whole and (foot or label.kind ~= 'event') then
                    wanted[key(p)], footed[key(p)] = label, foot
                end
            elseif math.abs(p.x - me.x) <= rx and p.y - me.y >= -ry and p.y - me.y <= ry + 1 then
                wanted[key(p)] = label
            end
        end
    end
    for k, widget in pairs(shown) do
        if not wanted[k] or not alive(widget) then
            if not widget:isDestroyed() then
                widget:destroy()
            end
            shown[k] = nil
        end
    end
    for k, label in pairs(wanted) do
        local widget = shown[k]
        if not widget then
            local tile = g_map.getTile(label.pos)
            if tile then
                widget = makeWidget(label)
                tile:attachWidget(widget)
                if not widget:getParent() then
                    -- the map was never drawn yet (he came in with the tab hidden or
                    -- the window minimized) and takes no widget: all of them at the
                    -- next tick. Kept as shown, this one was taken for dropped and made
                    -- again without end, until the memory was over (2027-01-01)
                    widget:destroy()
                    break
                end
                widget.onDetached = again
                widget:lower() -- (under the panels over the map)
                shown[k] = widget
                if seen[k] then
                    widget:setOpacity(1)
                else
                    seen[k] = true
                    g_effects.fadeIn(widget, 250)
                end
            end
        end
        if widget then
            if label.mine and not label.kind then
                fillOwn(widget, label)
            elseif widget.hour then
                fillEvent(widget, label)
            elseif label.title then
                fillTitle(widget)
            elseif widget.hole then
                widget.footed = footed[k]
                fillHole(widget, label, me, own, best)
            end
            place(widget)
        end
    end
    separate(wanted)
    tidy(wanted, me)
    for k in pairs(wanted) do
        if alive(shown[k]) then
            modules.game_interface.moveOnMap(shown[k], shown[k].atX, shown[k].atY)
        end
    end
    if hurry or not beat then
        if beat then
            removeEvent(beat)
        end
        pulse()
    end
    -- the difficulties of his Linked step, at its portal (traildoor.lua)
    local tasks = modules.game_hunttasks
    if tasks and tasks.atOwnStep then
        tasks.atOwnStep(before)
    end
    if waits then
        scheduleRefresh(player:getStepTicksLeft() + 20)
    end
end

function scheduleRefresh(wait)
    if refreshEvent then
        removeEvent(refreshEvent)
    end
    refreshEvent = scheduleEvent(function()
        refreshEvent = nil
        refresh()
    end, wait or 50)
end

local function outfitOf(o)
    if type(o) ~= 'table' or not o[1] then
        return nil
    end
    return { type = o[1], head = o[2], body = o[3], legs = o[4], feet = o[5], addons = o[6], auxType = o[7], mount = 0 }
end

-- the labels with those of the orbit, that may come before or after the rest
local function withOrbit()
    for index = #labels, 1, -1 do
        if labels[index].kind == 'orbit' then
            table.remove(labels, index)
        end
    end
    for _, label in ipairs(orbit) do
        labels[#labels + 1] = label
    end
end

-- the hunts round the great hole: { x, y, z, name, level, xp = in tenths, outfit }
-- each, inwards first; a new roll's take the place of the old ones as the hole draws those in
local changeEvent
function setOrbit(spots)
    if changeEvent then
        removeEvent(changeEvent)
        changeEvent = nil
    end
    local before, now, drawn = {}, g_clock.millis(), {}
    for _, label in ipairs(orbit) do
        before[key(label.pos)] = label.text
    end
    orbit = {}
    for _, spot in ipairs(type(spots) == 'table' and spots or {}) do
        orbit[#orbit + 1] = {
            pos = { x = spot.x, y = spot.y, z = spot.z },
            text = tostring(spot.name),
            level = tonumber(spot.level),
            rate = tonumber(spot.xp) or 10,
            outfit = outfitOf(spot.outfit),
            kind = 'orbit',
            toHole = { x = UniverseMiddle.x - spot.x, y = UniverseMiddle.y - spot.y },
            crowd = {},
        }
    end
    for _, label in ipairs(orbit) do
        local k = key(label.pos)
        if before[k] == label.text then
            before[k] = nil
        end
    end
    for k in pairs(before) do
        local widget = shown[k]
        if widget and alive(widget) and widget.outfit then
            widget.pulled, widget.goal, widget.open = now, 0, 0
            widget.out:setVisible(false)
            widget.name:setOpacity(0)
            widget.level:setText('')
            drawn[#drawn + 1] = widget
        end
    end
    local function change()
        changeEvent = nil
        for _, widget in ipairs(drawn) do
            if not widget:isDestroyed() then
                widget.pulled, widget.drawn, widget.came = nil, nil, g_clock.millis()
            end
        end
        withOrbit()
        hurry = true
        scheduleRefresh()
    end
    if #drawn > 0 then
        hurry = true
        scheduleRefresh()
        changeEvent = scheduleEvent(change, PULL + 150)
    else
        change()
    end
end

local KINDS = { g = 'gate', w = 'way', q = 'quest', b = 'boss', e = 'event' }

-- (`which`)
local function number()
    local groups = {}
    for _, label in ipairs(labels) do
        if label.kind == 'hunt' and not label.step and label.level then
            local same = label.outfit.type .. ':' .. (label.outfit.auxType or 0) .. ':' .. label.level
            groups[same] = groups[same] or {}
            table.insert(groups[same], label)
        end
    end
    for _, group in pairs(groups) do
        table.sort(group, function(a, b) return a.pos.y < b.pos.y or a.pos.y == b.pos.y and a.pos.x < b.pos.x end)
        for which, label in ipairs(group) do
            label.which = which
        end
    end
end

local function onLabels(protocol, opcode, buffer)
    local ok, data = pcall(function() return json.decode(buffer) end)
    if not ok or type(data) ~= 'table' then
        return
    end
    clear()
    labels = {}
    for _, item in ipairs(data) do
        if item.x and item.t then
            local outfit = outfitOf(item.o)
            local crowd = {}
            for _, o in ipairs(type(item.c) == 'table' and item.c or {}) do
                crowd[#crowd + 1] = outfitOf(o)
            end
            labels[#labels + 1] = {
                pos = { x = item.x, y = item.y, z = item.z },
                text = item.t,
                level = tonumber(item.l),
                plate = item.b ~= nil,
                title = item.b == 2,
                outfit = outfit,
                step = tonumber(item.s),
                mine = item.m ~= nil,
                kind = KINDS[item.k] or outfit and 'hunt' or nil,
                event = item.e,
                monster = item.n,
                item = tonumber(item.i),
                crowd = crowd,
            }
        end
    end
    number()
    withOrbit()
    protocol:sendExtendedOpcode(OPCODE, 'ok')
    scheduleRefresh()
    warm()
end

local function onPositionChange(creature, pos, old)
    if creature:isLocalPlayer() then
        local x, y = pos and old and pos.x - old.x or 0, pos and old and pos.y - old.y or 0
        lastStep = math.max(math.abs(x), math.abs(y)) <= 1 and { x = x, y = y } or { x = 0, y = 0 }
        scheduleRefresh()
    end
end

-- the teleports with a name ({ pos = {x, y, z}, text }): the Hunter's Journey
-- (game_journey) notices the player next to the one of the hunts
function getLabels()
    return labels
end

local tick
local function loop()
    refresh()
    tick = scheduleEvent(loop, 1000)
end

local function requestLabels()
    local protocol = g_game.getProtocolGame()
    if protocol then
        protocol:sendExtendedOpcode(OPCODE, 'get')
    end
end


-- The map's panel has another size (its divider is being pulled): the labels go
-- with it in the next frame, not in the next second. One at a time, so that a
-- pull that sends a size a frame does not put it off for ever.
local sizing
local function onMapSize(panel, old, new)
    if sizing or #labels == 0 or old and new and old.width == new.width and old.height == new.height then
        return
    end
    sizing = scheduleEvent(function()
        sizing = nil
        refresh()
    end, 1)
end

local function onGameStart()
    scheduleEvent(requestLabels, g_game.spreadDelay(500, 2500))
    if not tick then
        loop()
    end
end

local function onGameEnd()
    if tick then
        removeEvent(tick)
        tick = nil
    end
    clear()
    labels, orbit = {}, {}
    seen = {}
    if changeEvent then
        removeEvent(changeEvent)
        changeEvent = nil
    end
    if warming then
        removeEvent(warming)
        warming = nil
    end
    if warmer and not warmer:isDestroyed() then
        warmer:destroy()
    end
    warmer = nil
end

function init()
    g_ui.importStyle('tplabels')
    makeShaders()
    ProtocolGame.registerExtendedOpcode(OPCODE, onLabels)
    connect(LocalPlayer, { onPositionChange = onPositionChange })
    connect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
    connect(modules.game_interface.getMapPanel(), { onGeometryChange = onMapSize })
    if g_game.isOnline() then
        onGameStart()
    end
end

function terminate()
    disconnect(LocalPlayer, { onPositionChange = onPositionChange })
    disconnect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
    local panel = modules.game_interface and modules.game_interface.getMapPanel()
    if panel and not panel:isDestroyed() then
        disconnect(panel, { onGeometryChange = onMapSize })
    end
    ProtocolGame.unregisterExtendedOpcode(OPCODE)
    onGameEnd()
end
