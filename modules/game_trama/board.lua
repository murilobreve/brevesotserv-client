-- A Trama: the board drawn (the window around it is trama.lua).
--
-- Measured before choosing (2026-12-07, the browser build, software GL): a
-- canvas of ~1,070 plain widgets moved by its margins pans at the frame rate
-- of an empty one less ~15%, so the board is plain Lua widgets, no C++:
--   - the lattice is the net itself: one widget per edge (420), knot centre
--     to knot centre, and one per knot (294), each a picture drawn for its
--     zoom step at its final size (images/z<n>, build_art.py) on whole
--     pixels: never scaled, never turned (2026-12-07, the owner: "ficou um
--     pouco quebrado as linhas"; the old net was each cell's picture
--     scaled, and the tied threads turned widgets);
--   - one widget a cell: its stone, an even margin inside its ring, with
--     the light of an awake cell, the picture in its hexagon frame
--     (B.faceOf); a Grande Mito's frame has a jewel a side, alight when the
--     neighbour there is on (its petals), and burns when all six are;
--     an awake cell's ring glows as one hexagon on the lattice;
--   - a ring's progress is its own six threads lighting as its knots are
--     tied (the rule, "close the mesh", and the progress are one picture).
-- Every widget of the board is phantom: the viewport alone takes the mouse
-- and finds the knot or cell under it here (TramaGeom.knotAt / cellAt), so a
-- hover costs a few lines of Lua, not a style update on hundreds of widgets.
-- Widgets are made once per board and changed in place (paint).
-- There is no zoom of a widget tree: each step lays every widget again.

TramaBoard = TramaBoard or {}
local B = TramaBoard
local G = TramaGeom

local IMG = '/game_trama/images/'
local SQRT3 = math.sqrt(3)
-- room around the board, in cell radii (the sectors' emblems sit there)
local PAD_UNITS = 1.7

-- the cell radius in px at each step: the whole board, a region, a corner
B.ZOOMS = { 19, 32, 48 }
B.FAR, B.NEAR = 1, 3

-- each sector's colour (the board's own, as elements have theirs)
B.COLORS = {
    knight = '#e0604f', paladin = '#ecc85c', druid = '#6cc46a',
    sorcerer = '#a77cf2', fortuna = '#3fc9b6', monk = '#f09a4c',
    coracao = '#f2e8d2',
}

local function hexByte(s, i)
    return tonumber(s:sub(i, i + 1), 16)
end

local function blend(a, b)
    return string.format('#%02x%02x%02x', (hexByte(a, 2) + hexByte(b, 2)) / 2,
        (hexByte(a, 4) + hexByte(b, 4)) / 2, (hexByte(a, 6) + hexByte(b, 6)) / 2)
end

-- 'knight', 'fronteira:knight-paladin', 'coracao'
function B.sectorColor(sector)
    sector = tostring(sector or '')
    if B.COLORS[sector] then
        return B.COLORS[sector]
    end
    local a, b = sector:match('^fronteira:(%a+)%-(%a+)$')
    if a and B.COLORS[a] and B.COLORS[b] then
        return blend(B.COLORS[a], B.COLORS[b])
    end
    return '#d8cfb8'
end

-- the picture of a cell's icon key: 'asc:<voc>/<file>' (the Ascensão's
-- art), 'spell:<words>' (the game's spell icon), 'tag:<tag>' (ours);
-- returns source, clip or nil
-- the authors' closed list of eighteen tags (the lead, 2026-12-07). The
-- server's text comes Latin-1 ("a\231o"); this file may see UTF-8 too, or
-- the plain spelling: all three find the icon (images/tag_<ascii>)
local TAG_ICONS = {
    aco = true, sangue = true, guarda = true, mira = true, sagrado = true, fogo = true, gelo = true,
    terra = true, energia = true, morte = true, cura = true, harmonia = true, passo = true, area = true,
    marca = true, sorte = true, risco = true, voto = true,
}
local TAG_ALIAS = {
    ['a\231o'] = 'aco', ['a\195\167o'] = 'aco', ['\225rea'] = 'area', ['\195\161rea'] = 'area',
}
B.TAG_ORDER = { 'aco', 'sangue', 'guarda', 'mira', 'marca', 'passo', 'area', 'harmonia', 'voto',
    'fogo', 'gelo', 'terra', 'energia', 'sagrado', 'morte', 'cura', 'sorte', 'risco' }

-- a tag's key among the eighteen, or nil
function B.tagKey(tag)
    tag = tostring(tag or ''):lower()
    tag = TAG_ALIAS[tag] or tag
    return TAG_ICONS[tag] and tag or nil
end

-- its icon; an unknown tag still draws (a neutral dot), an empty one not
function B.tagIcon(tag)
    if tag == nil or tag == '' then
        return nil
    end
    local key = B.tagKey(tag)
    return IMG .. 'tag_' .. (key or 'dot')
end

-- an icon key's picture: source, clip (or nil)
local function pictureOf(key)
    local kind, rest = tostring(key or ''):match('^(%a+):(.+)$')
    if kind == 'asc' then
        local path = '/game_ascensao/images/' .. rest
        if g_resources.fileExists(path .. '.png') then
            return path
        end
    elseif kind == 'sigil' then
        local path = IMG .. 'sigil_' .. rest
        if g_resources.fileExists(path .. '.png') then
            return path
        end
    elseif kind == 'spell' and Spells and Spells.getSpellDataByWords then
        local spell = Spells.getSpellDataByWords(rest)
        if spell and spell.clientId then
            return SpelllistSettings['Default'].iconFile, Spells.getImageClip(spell.clientId, 'Default')
        end
    elseif kind == 'tag' and B.tagKey(rest) then
        return B.tagIcon(rest)
    end
end

-- the picture of a spell by its words, as in the spell list
function B.spellPicture(words)
    return pictureOf('spell:' .. tostring(words))
end

-- a cell's picture: the server's own icon key, else icons.lua's by sector
-- and slot (the Mitos' and Grandes Mitos' pictures), else its first tag's
function B.iconOf(cell)
    local source, clip = pictureOf(cell.icon)
    if source then
        return source, clip
    end
    local mapped = TramaIcons and TramaIcons[tostring(cell.sector) .. '/' .. tostring(cell.slot)]
    source, clip = pictureOf(mapped)
    if source then
        return source, clip
    end
    for _, tag in ipairs(cell.tags or {}) do
        if B.tagKey(tag) then
            return B.tagIcon(tag)
        end
    end
end

-- a bonus's picture framed as a hexagon (tools/trama/build_faces.py), one file
-- per zoom step at its final size, or nil. FACES: its width and height
local FACES = {
    { grande = { 37, 33 }, mito = { 25, 23 }, campo = { 19, 17 } },
    { grande = { 59, 53 }, mito = { 43, 37 }, campo = { 35, 31 } },
    { grande = { 85, 75 }, mito = { 63, 55 }, campo = { 49, 43 } },
    { grande = { 69, 61 } }, -- (a Grande Mito's on its card)
}
-- (`off`: a Grande Mito that is not on, its frame dark)
function B.faceOf(cell, step, off)
    local path = IMG .. 'z' .. step .. '/face_' .. tostring(cell.sector):gsub('[^%w]', '_') .. '_' .. tostring(cell.slot) .. (off and cell.kind == 'grande' and '_off' or '')
    if cell.icon or not g_resources.fileExists(path .. '.png') then
        return nil
    end
    local size = FACES[step][cell.kind == 'jurado' and 'mito' or cell.kind] or FACES[step].grande
    return path, size[1], size[2]
end

-- each Grande Mito's own light: its jewels and its fire (tools/trama/
-- build_faces.py draws the jewels of a lit frame in the same)
local FIRE = {
    ['knight/G1'] = '#ff3424', ['knight/G2'] = '#ff9228', ['knight/G3'] = '#54a4ff',
    ['druid/G1'] = '#5cbeff', ['druid/G2'] = '#82e2ff', ['druid/G3'] = '#7ede42',
    ['fortuna/G1'] = '#ff546e', ['fortuna/G2'] = '#ff3e2c', ['fortuna/G3'] = '#b8a4ff',
    ['monk/G1'] = '#ffce68', ['monk/G2'] = '#ffa030', ['monk/G3'] = '#8cbeff',
    ['paladin/G1'] = '#ff7c60', ['paladin/G2'] = '#ffe254', ['paladin/G3'] = '#6ea8ff',
    ['sorcerer/G1'] = '#5c8cff', ['sorcerer/G2'] = '#ff8424', ['sorcerer/G3'] = '#bc62ff',
    ['coracao/H0'] = '#ff385c',
}
function B.fireOf(cell)
    return cell.kind == 'grande' and (FIRE[tostring(cell.sector) .. '/' .. tostring(cell.slot)] or '#ffb83a') or nil
end

-- the heart of a fire: its colour half way to yellow, or to white if cold
local function hotter(hex)
    local r, g, b = tonumber(hex:sub(2, 3), 16), tonumber(hex:sub(4, 5), 16), tonumber(hex:sub(6, 7), 16)
    local cold = b > r
    return string.format('#%02x%02x%02x', (r + 255) / 2, (g + (cold and 255 or 226)) / 2, (b + (cold and 255 or 120)) / 2)
end

-- the fire's pictures (tools/trama/build_fire.py): a frame's size at each
-- zoom, how far down the hexagon's middle is; twelve frames, four to a row
local FLAME = { { 72, 78, 48 }, { 114, 124, 76 }, { 166, 180, 110 } }
local FLAMES, FLAME_ROW, FLAME_MS = 12, 4, 85

-- ---------------------------------------------------------------- state

local board -- TramaGeom board
local viewport, canvas
local layers = {} -- parents in draw order
local cellW = {} -- cell id -> its plate
local ringW = {} -- cell id -> its ring (the glow of an awake cell)
local glowW = {} -- cell id -> its halo
local fireW = {} -- a Grande Mito's cell id -> its fire: { body, core }
local waking = {} -- cell id -> true: on, but its turn to light has not come
local landing = {} -- a Grande Mito's cell id -> true: on, but its moment (B.awaken) has not come
local ghostW = {} -- the stones past the rim: { widget, lx, ly }
local knotW = {} -- knot id -> its stud
local edgeW = {} -- edge -> its thread
local emblems = {}
local hoverCell, hoverKnot -- the outlines under the mouse
local zoom = 2
local offsetX, offsetY = 0, 0
local view = {}
local handlers = {} -- onHover(kind, id, pos), onClick(kind, id, pos), onLeave(), onPan()

-- Each zoom step is a whole number of pixels per step of the server's
-- lattice: sx a step in x (a knot is 2 steps from its cell's centre), sy a
-- step in y (sy = round(sx * sqrt(3)), under 1% off a true hexagon). Every
-- knot sits on an exact pixel, every edge of one direction is the same
-- picture, and the pieces (images/z<n>, tools/trama/build_art.py) are drawn
-- at their final size: nothing is scaled or turned at run time. These
-- numbers and the art's must match.
local STEPS = {
    { sx = 10, sy = 17, knot = 7, edge = 2, ring = 4 },
    { sx = 16, sy = 28, knot = 9, edge = 3, ring = 6 },
    { sx = 24, sy = 42, knot = 12, edge = 4, ring = 8 },
}
B.ZOOMS = { 20, 32, 48 } -- the cell radius at each step (2 sx)
B.FAR, B.NEAR = 1, 3

local function Z()
    return STEPS[zoom]
end

local function R()
    return 2 * STEPS[zoom].sx
end

local function art(name)
    return IMG .. 'z' .. zoom .. '/' .. name
end

-- room around the board, in cell radii (the sectors' emblems sit there)
local PAD_UNITS = 1.7
local PAD = 0
local function updatePad()
    PAD = math.floor(PAD_UNITS * R() + 0.5)
end

-- a lattice point in canvas pixels (whole)
local function toCanvasL(lx, ly)
    return (lx - board.minLx) * Z().sx + PAD, (ly - board.minLy) * Z().sy + PAD
end

-- a point of the board in units of the cell radius, in canvas pixels
local function toCanvas(x, y)
    return toCanvasL(x * 2, y / (SQRT3 / 2))
end

-- canvas pixels back to units of the cell radius
local function fromCanvas(px, py)
    local lx = (px - PAD) / Z().sx + board.minLx
    local ly = (py - PAD) / Z().sy + board.minLy
    return lx / 2, ly * SQRT3 / 2
end

local function anchorTopLeft(widget)
    widget:addAnchor(AnchorTop, 'parent', AnchorTop)
    widget:addAnchor(AnchorLeft, 'parent', AnchorLeft)
end

local function setBox(widget, x, y, w, h)
    widget:setMarginLeft(x)
    widget:setMarginTop(y)
    widget:setSize({ width = w, height = h })
end

-- a centred box (for what is scaled: halos, icons, emblems)
local function place(widget, cx, cy, w, h)
    setBox(widget, math.floor(cx - w / 2 + 0.5), math.floor(cy - h / 2 + 0.5), w, h)
end

local function newWidget(parent, image, class)
    local widget = g_ui.createWidget(class or 'UIWidget', parent)
    widget:setPhantom(true)
    widget:setFocusable(false)
    anchorTopLeft(widget)
    if image then
        widget:setImageSource(image)
    end
    return widget
end

local function fillChild(parent)
    local widget = g_ui.createWidget('UIWidget', parent)
    widget:setPhantom(true)
    widget:setFocusable(false)
    widget:fill('parent')
    return widget
end

local function setImage(widget, name)
    local path = art(name)
    if widget.image ~= path then
        widget.image = path
        widget:setImageSource(path)
    end
end

-- ---------------------------------------------------------------- build

local function destroyAll()
    for _, layer in pairs(layers) do
        if not layer:isDestroyed() then
            layer:destroy()
        end
    end
    layers, cellW, ringW, glowW, knotW, edgeW, emblems, ghostW = {}, {}, {}, {}, {}, {}, {}, {}
    fireW, landing, waking = {}, {}, {}
    hoverCell, hoverKnot = nil, nil
end

local function tileKind(cell)
    if cell.kind == 'grande' then
        return 'grande'
    elseif cell.jurado or cell.slot == 'J1' then
        return 'jurado'
    elseif cell.kind == 'mito' then
        return 'mito'
    end
    return 'campo'
end

-- the side (0..5) of a cell that faces a neighbour (side i joins knots i
-- and i+1 of E SE SW W NW NE: it faces 30 + 60 i degrees)
local function petalIndex(cell, other)
    local angle = math.deg(math.atan2(other.y - cell.y, other.x - cell.x))
    return math.floor(((angle - 30) % 360 + 30) / 60) % 6
end

-- an edge's direction on the lattice and its two ends, left first
local function edgeShape(edge)
    local a, b = board.knots[edge.a], board.knots[edge.b]
    if b.lx < a.lx or (b.lx == a.lx and b.ly < a.ly) then
        a, b = b, a
    end
    local dir
    if a.ly == b.ly then
        dir = 'h'
    elseif b.ly > a.ly then
        dir = 'd1'
    else
        dir = 'd2'
    end
    return dir, a, b
end

-- stones past the rim, two rows of them, going out into the dark: the board
-- ends as if it went on, not in a black hole
local AROUND = { { 0, 2 }, { 0, -2 }, { 3, 1 }, { 3, -1 }, { -3, 1 }, { -3, -1 } }
local function makeGhosts()
    local taken, rim = {}, {}
    for _, cell in ipairs(board.cellList) do
        taken[cell.lx .. ',' .. cell.ly] = true
        table.insert(rim, cell)
    end
    for _, light in ipairs({ 0.17, 0.09 }) do
        local out = {}
        for _, each in ipairs(rim) do
            for _, step in ipairs(AROUND) do
                local lx, ly = each.lx + step[1], each.ly + step[2]
                if not taken[lx .. ',' .. ly] then
                    taken[lx .. ',' .. ly] = true
                    local widget = newWidget(layers.emblems)
                    widget:setOpacity(light)
                    table.insert(ghostW, { widget = widget, lx = lx, ly = ly })
                    table.insert(out, { lx = lx, ly = ly })
                end
            end
        end
        rim = out
    end
end

local function makeCell(cell)
    local kind = tileKind(cell)
    local widget = newWidget(layers.cells)
    widget.kind = kind
    widget.lit = fillChild(widget)
    widget.lit:hide()
    widget.icon = g_ui.createWidget('UIWidget', widget)
    widget.icon:setPhantom(true)
    widget.icon:addAnchor(AnchorHorizontalCenter, 'parent', AnchorHorizontalCenter)
    widget.icon:addAnchor(AnchorVerticalCenter, 'parent', AnchorVerticalCenter)
    local source, clip = B.iconOf(cell)
    if source then
        widget.icon:setImageSource(source)
        if clip then
            widget.icon:setImageClip(torect(clip))
        end
        widget.hasIcon = true
    end
    widget.color = B.sectorColor(cell.sector)
    widget.lit:setImageColor(widget.color)
    if cell.kind == 'grande' then
        widget.fire = B.fireOf(cell)
        widget.petals = {}
        for _, otherId in ipairs(cell.nbr) do
            local petal = fillChild(widget)
            petal.side = petalIndex(cell, board.cells[otherId])
            petal:setImageColor(widget.fire)
            petal:hide()
            widget.petals[otherId] = petal
        end
        local body, core = newWidget(layers.fires), newWidget(layers.fires)
        body:setImageColor(widget.fire)
        core:setImageColor(hotter(B.fireOf(cell)))
        fireW[cell.id] = { body = body, core = core }
        body:hide()
        core:hide()
    end
    cellW[cell.id] = widget

    local ring = newWidget(layers.rings)
    ring:setImageColor(widget.color)
    ring:hide()
    ringW[cell.id] = ring

    local glow = newWidget(layers.glows, IMG .. 'glow')
    glow:setImageColor(widget.color)
    glow:hide()
    glowW[cell.id] = glow
end

-- the sector marks, outside the board beside each corner
local function makeEmblems()
    local far = {}
    for _, cell in ipairs(board.cellList) do
        local sector = tostring(cell.sector or '')
        if B.COLORS[sector] and sector ~= 'coracao' then
            local d = cell.x * cell.x + cell.y * cell.y
            if not far[sector] or d > far[sector].d then
                far[sector] = { d = d, cell = cell }
            end
        end
    end
    for sector, entry in pairs(far) do
        if g_resources.fileExists(IMG .. 'emblem_' .. sector .. '.png') then
            local widget = newWidget(layers.emblems, IMG .. 'emblem_' .. sector)
            widget:setImageColor(B.COLORS[sector])
            widget:setOpacity(0.7)
            -- (whose corner it is)
            local name = newWidget(widget)
            name:setFont('Verdana Bold-11px')
            name:setColor(B.COLORS[sector])
            name:setText(B.sectorName and B.sectorName(sector) or '')
            name:setTextAutoResize(true)
            name:breakAnchors()
            -- (on the side away from the board, which would cover it)
            local above = entry.cell.y < 0 and math.abs(entry.cell.y) > math.abs(entry.cell.x)
            name:addAnchor(above and AnchorBottom or AnchorTop, 'parent', above and AnchorTop or AnchorBottom)
            name:addAnchor(AnchorHorizontalCenter, 'parent', AnchorHorizontalCenter)
            local len = math.sqrt(entry.d)
            emblems[sector] = { widget = widget, x = entry.cell.x * (len + 1.75) / len, y = entry.cell.y * (len + 1.75) / len }
        end
    end
end

function B.setBoard(newBoard)
    B.stopAnimations()
    destroyAll()
    board = newBoard
    if not board or not canvas then
        return
    end
    for _, name in ipairs({ 'emblems', 'glows', 'cells', 'rings', 'fires', 'edges', 'marks', 'knots', 'top' }) do
        local layer = g_ui.createWidget('UIWidget', canvas)
        layer:setPhantom(true)
        layer:fill('parent')
        layer:setId('trama_' .. name)
        layers[name] = layer
    end
    makeGhosts()
    makeEmblems()
    for _, cell in ipairs(board.cellList) do
        makeCell(cell)
    end
    -- one direction after another: neighbours of one picture draw together
    for _, dir in ipairs({ 'h', 'd1', 'd2' }) do
        for _, edge in ipairs(board.edges) do
            if edgeShape(edge) == dir then
                local widget = newWidget(layers.edges)
                widget.dir = dir
                edgeW[edge] = widget
            end
        end
    end
    hoverCell = newWidget(layers.marks)
    hoverCell:hide()
    for _, knot in ipairs(board.knotList) do
        knotW[knot.id] = newWidget(layers.knots)
    end
    hoverKnot = newWidget(layers.top)
    hoverKnot:hide()
    B.layout()
end

function B.getBoard()
    return board
end

-- ---------------------------------------------------------------- layout

local function iconSize()
    return math.floor(R() * 0.78 + 0.5)
end

-- a cell's box: its ring (4 sx + 1 by 2 sy + 1) and the art's margin
local function cellBox(cell)
    local z = Z()
    local px, py = toCanvasL(cell.lx, cell.ly)
    return px - 2 * z.sx - z.ring, py - z.sy - z.ring, 4 * z.sx + 1 + 2 * z.ring, 2 * z.sy + 1 + 2 * z.ring
end

function B.canvasSize()
    if not board then
        return 0, 0
    end
    updatePad()
    return (board.maxLx - board.minLx) * Z().sx + 2 * PAD + 1, (board.maxLy - board.minLy) * Z().sy + 2 * PAD + 1
end

-- the canvas inside the viewport: centred when it fits, else kept from
-- leaving more than a margin empty
local topRoom = 0

local function clampOffset()
    local cw, ch = B.canvasSize()
    local vw, vh = viewport:getWidth(), viewport:getHeight()
    if cw <= vw then
        offsetX = math.floor((vw - cw) / 2)
    else
        offsetX = math.max(vw - cw, math.min(0, offsetX))
    end
    -- (under a strip over the board's top, topRoom px, the board may come
    -- down that far, so its top cell is not hidden under it)
    if ch <= vh - topRoom then
        offsetY = topRoom + math.floor((vh - topRoom - ch) / 2)
    else
        offsetY = math.max(math.min(0, vh - ch), math.min(math.max(0, topRoom - PAD), offsetY))
    end
end

local function applyOffset()
    clampOffset()
    canvas:setMarginLeft(offsetX)
    canvas:setMarginTop(offsetY)
end

-- room kept free at the top of the viewport (the first-opening sentence)
function B.setTopRoom(px)
    px = px or 0
    if topRoom ~= px then
        topRoom = px
        if board and canvas then
            applyOffset()
        end
    end
end

function B.layout()
    if not board or not canvas then
        return
    end
    local cw, ch = B.canvasSize()
    canvas:setSize({ width = cw, height = ch })
    local z = Z()
    local icon = iconSize()
    for _, ghost in ipairs(ghostW) do
        local x, y, w, h = cellBox(ghost)
        setBox(ghost.widget, x, y, w, h)
        ghost.widget:setImageSource(art('plate_campo'))
    end
    for _, cell in ipairs(board.cellList) do
        local x, y, w, h = cellBox(cell)
        local widget = cellW[cell.id]
        setBox(widget, x, y, w, h)
        widget:setImageSource(art('plate_' .. widget.kind))
        widget.lit:setImageSource(art('lit_' .. widget.kind))
        for _, petal in pairs(widget.petals or {}) do
            petal:setImageSource(art('petal_' .. petal.side))
        end
        local face, fw, fh = B.faceOf(cell, zoom)
        widget.face = face -- (B.paint: the dark one while it is off)
        if face then
            widget.icon:setImageSource(face)
            widget.icon:setImageClip(torect('0 0 0 0'))
            widget.icon:setSize({ width = fw, height = fh })
        else
            widget.icon:setSize({ width = icon, height = icon })
        end
        local ring = ringW[cell.id]
        setBox(ring, x, y, w, h)
        ring:setImageSource(art('ring'))
        local px, py = toCanvasL(cell.lx, cell.ly)
        local g = math.floor(4 * z.sx * 2.1)
        place(glowW[cell.id], px, py, g, g)
        widget.glowSize = g
        local fire = fireW[cell.id]
        if fire then
            local size = FLAME[zoom]
            for name, part in pairs({ fire = fire.body, fire_core = fire.core }) do
                setBox(part, math.floor(px - size[1] / 2 + 0.5), math.floor(py - size[3] + 0.5), size[1], size[2])
                part:setImageSource(art(name))
                part:setImageClip(torect('0 0 ' .. size[1] .. ' ' .. size[2]))
            end
            fire.frame = nil
        end
    end
    local k = z.knot
    for _, knot in ipairs(board.knotList) do
        local px, py = toCanvasL(knot.lx, knot.ly)
        local widget = knotW[knot.id]
        setBox(widget, px - k, py - k, 2 * k + 1, 2 * k + 1)
        widget.image = nil
    end
    for edge, widget in pairs(edgeW) do
        local dir, a, b = edgeShape(edge)
        local ax, ay = toCanvasL(a.lx, a.ly)
        local bx, by = toCanvasL(b.lx, b.ly)
        local p = z.edge
        setBox(widget, ax - p, math.min(ay, by) - p, bx - ax + 1 + 2 * p, math.abs(by - ay) + 1 + 2 * p)
        widget.image = nil
    end
    local es = math.floor(R() * 1.3)
    for _, entry in pairs(emblems) do
        local x, y = toCanvas(entry.x, entry.y)
        place(entry.widget, x, y, es, es)
    end
    setBox(hoverKnot, 0, 0, 2 * k + 1, 2 * k + 1)
    hoverKnot:setImageSource(art('knot_hover'))
    hoverCell:setImageSource(art('ring'))
    B.paint(view)
end

function B.getZoom()
    return zoom
end

-- zoom to a step keeping the board point under `at` (viewport px) still
function B.setZoom(step, at)
    if not board then
        return
    end
    step = math.max(1, math.min(#STEPS, step))
    if step == zoom then
        return
    end
    local ax = at and at.x or viewport:getWidth() / 2
    local ay = at and at.y or viewport:getHeight() / 2
    local bx, by = fromCanvas(ax - offsetX, ay - offsetY)
    zoom = step
    updatePad()
    local cx, cy = toCanvas(bx, by)
    offsetX = math.floor(ax - cx)
    offsetY = math.floor(ay - cy)
    B.layout()
    applyOffset()
end

-- centre the view on a point of the board (units)
function B.centreOn(x, y, step)
    if not board then
        return
    end
    if step then
        zoom = math.max(1, math.min(#STEPS, step))
        B.layout()
    end
    local cx, cy = toCanvas(x, y)
    offsetX = math.floor(viewport:getWidth() / 2 - cx)
    offsetY = math.floor(viewport:getHeight() / 2 - cy)
    applyOffset()
end

-- ---------------------------------------------------------------- paint

local function setCellOpacity(widget, value)
    if widget.opacity ~= value then
        widget.opacity = value
        widget:setOpacity(value)
    end
end

-- the picture of what the mouse points at, whole while it does
local burning = false -- a Grande Mito is on: its fire moves
local raised
local function lower()
    if raised and not raised.icon:isDestroyed() then
        raised.icon:setOpacity(raised.was)
        if raised.widget.face then
            raised.icon:setImageSource(raised.widget.face)
        end
        setCellOpacity(raised.widget, raised.whole)
    end
    raised = nil
end

local anims = {} -- what moves now: { t0, ms, step(p), done(), cell }
local way = {} -- what the mouse lights (B.showWay): { widget, image }, the picture under it

-- the view: { tied, plan, awakeNow, awakePlan, idle, start, voc,
-- filter = { [cellId] = true } or nil, near = { [cellId] = true } (out of
-- the fog), can = { [cellId] = true } (a click turns it on: he has the
-- points) }
function B.paint(newView)
    view = newView or view
    if not board or not canvas or not view.plan then
        return
    end
    B.hideWay()
    lower()
    -- (a bonus turned off while it was still turning on, "Undo" or "Clear
    -- all": its show ends here, or its light would stay on the board)
    for _, anim in ipairs(anims) do
        if anim.cell and not anim.gone and not (view.awakePlan or {})[anim.cell] then
            anim.gone = true
            landing[anim.cell], waking[anim.cell] = nil, nil
            anim.done()
        end
    end
    local plan, tied = view.plan, view.tied or {}
    local awakeNow, awakePlan = view.awakeNow or {}, view.awakePlan or {}
    local idle = view.idle or {}
    local can = view.can or {}
    local near = view.near
    local filter = view.filter
    burning = false

    for _, cell in ipairs(board.cellList) do
        local widget = cellW[cell.id]
        local glow, ring = glowW[cell.id], ringW[cell.id]
        local isAwake = awakePlan[cell.id] and not landing[cell.id]
        local wasAwake = awakeNow[cell.id] and not landing[cell.id]
        local other = (cell.voc and view.voc and cell.voc ~= view.voc) or idle[cell.id] == 'voc'
        local quiet = idle[cell.id] == 'solo' or idle[cell.id] == 'inert'
        local fog = near and not near[cell.id] and not isAwake
        -- an awake cell: the light in its stone, its ring one glowing
        -- hexagon on the lattice, a soft halo; the plan's (not applied)
        -- softer, breathing; one the plan unties in grey
        if isAwake then
            widget.lit:show()
            widget.lit:setImageColor(widget.color)
            widget.lit:setOpacity((wasAwake and 1 or 0.55) * (quiet and 0.5 or 1))
            ring:setVisible(not other)
            ring:setOpacity(wasAwake and 0.9 or 0.5)
            glow:setVisible(not other and not quiet)
            glow:setOpacity(wasAwake and 0.32 or 0.18)
        elseif wasAwake then
            widget.lit:show()
            widget.lit:setImageColor('#909090')
            widget.lit:setOpacity(0.35)
            ring:hide()
            glow:hide()
        else
            widget.lit:hide()
            -- what his points turn on now: its colour round it and its icon
            -- bright; the rest stays back
            ring:setVisible(can[cell.id] and not other or false)
            ring:setOpacity(0.85)
            glow:hide()
        end
        widget.glowing = isAwake and not other and not quiet
        -- a Grande Mito: a jewel alight for each neighbour that is on; all
        -- six and it burns, its frame gold
        local burns = false
        if widget.petals then
            burns = isAwake and not other and not quiet
            for otherId, petal in pairs(widget.petals) do
                petal:setVisible(awakePlan[otherId] and not waking[otherId] and not burns and not other and true or false)
            end
            local face = B.faceOf(cell, zoom, not burns)
            if face and widget.face ~= face then
                widget.face = face
                widget.icon:setImageSource(face)
            end
            fireW[cell.id].body:setVisible(burns and not (filter and not filter[cell.id]))
            fireW[cell.id].core:setVisible(burns and not (filter and not filter[cell.id]))
            burning = burning or burns
        end
        -- the icon: always near; far only on awake cells and Grandes Mitos
        -- (one far from his points: a shadow of it, so its stone is not empty)
        local showIcon = widget.hasIcon and (zoom > B.FAR or isAwake or cell.kind == 'grande')
        widget.icon:setVisible(showIcon and true or false)
        -- (no name on the board: the card says it, and it pushed the picture
        -- off the hexagon's middle; the owner, 2026-12-26)
        if showIcon then
            widget.icon:setOpacity((isAwake or wasAwake) and 1 or can[cell.id] and 0.95 or cell.kind == 'grande' and 0.66 or 0.6)
        end
        local opacity = 1
        if fog then
            opacity = 0.5
        elseif other then
            opacity = 0.42
        end
        if filter and (other or not filter[cell.id]) then
            opacity = math.min(opacity, 0.26)
        end
        setCellOpacity(widget, opacity)
        -- a type looked for: its small picture on the ones that have it, since
        -- each shows its own
        local tagged = view.filterIcon and filter and filter[cell.id] and not other
        if tagged and not widget.tag then
            widget.tag = newWidget(layers.top, IMG .. 'scene_disc')
            widget.tag:breakAnchors()
            widget.tag:addAnchor(AnchorTop, 'parent', AnchorTop)
            widget.tag:addAnchor(AnchorLeft, 'parent', AnchorLeft)
            widget.tag.icon = newWidget(widget.tag, view.filterIcon)
        end
        if widget.tag then
            widget.tag:setVisible(tagged and true or false)
            if tagged then
                local side = math.max(14, math.floor(R() * 0.46))
                widget.tag.icon:setImageSource(view.filterIcon)
                local x, y = cellBox(cell)
                setBox(widget.tag, math.floor(x + R() * 1.42 - side / 2), math.floor(y + R() * 0.3 - side / 2), side, side)
                setBox(widget.tag.icon, math.floor(side * 0.15), math.floor(side * 0.15), math.floor(side * 0.72), math.floor(side * 0.72))
            end
        end
        -- (what is on lends it no light; the ones still off are what he looks
        -- for: a white ring round them)
        -- (a click turns it on: white, as the legend under the board says)
        ring:setImageColor(isAwake and widget.color or '#f0ece4')
        if filter then
            glow:hide()
            if isAwake then
                ring:setImageColor('#ffd98a')
            end
            if not filter[cell.id] then
                ring:setOpacity(0)
            elseif not isAwake and not other then
                ring:setImageColor('#ffffff')
                ring:setVisible(true)
                ring:setOpacity(0.8)
                widget.icon:setOpacity(0.85)
            end
        end
    end

    -- the threads: tied at both ends a bright gold thread; one end tied a
    -- faint one; planned pale and dashed; the rest the iron of the net
    for edge, widget in pairs(edgeW) do
        local a, b = edge.a, edge.b
        local inA, inB = plan[a], plan[b]
        local state
        if inA and inB then
            state = tied[a] and tied[b] and 'tied' or 'plan'
        elseif inA or inB then
            state = 'half'
        else
            state = 'free'
        end
        widget.state = state
        setImage(widget, 'edge_' .. widget.dir .. '_' .. state)
        widget:setOpacity(filter and 0.2 or 1)
    end

    -- the knots: free, planned, tied (and the first, and one the plan
    -- unties). (The ones beside a tied point had a circle: it called the
    -- click to a dot of 12 px instead of to the bonus, 2026-12-24)
    for _, knot in ipairs(board.knotList) do
        local id = knot.id
        local state
        if id == view.start and plan[id] then
            state = 'start'
        elseif plan[id] and not tied[id] then
            state = 'plan'
        elseif tied[id] and not plan[id] then
            state = 'drop'
        elseif plan[id] then
            state = 'tied'
        else
            state = 'free'
        end
        local widget = knotW[id]
        widget.state = state
        setImage(widget, 'knot_' .. state)
        widget:setOpacity(filter and 0.2 or 1)
    end

    B.markHover()
    if burning then
        B.ensureTicker()
    end
end

-- The way a click would turn on, lit while the mouse rests on a bonus or a
-- point (`ids`: its points), each point with its number, in the order they are
-- walked: the price can be counted on the board. The ones he has no points for
-- (past `left`) in orange. Only these points and threads are touched: a hover
-- is no repaint of the board.
local function inOrder(ids, set, plan)
    local list, seen = {}, {}
    local function add(id)
        if set[id] and not seen[id] then
            seen[id] = true
            table.insert(list, id)
        end
    end
    -- (from what he has on, outward; with nothing on, from the first point)
    for _, id in ipairs(ids) do
        for _, other in ipairs(board.knots[id].nbr) do
            if plan[other] then
                add(id)
            end
        end
    end
    if #list > 1 then
        for i = 2, #list do
            seen[list[i]] = nil
        end
        list = { list[1] }
    end
    if #list == 0 then
        add(set[view.start] and view.start or ids[1])
    end
    -- (each one beside the last where there is one, so the numbers go round a
    -- bonus and not from side to side)
    local back = #list
    while back > 0 do
        local size = #list
        for _, other in ipairs(board.knots[list[back]].nbr) do
            if #list == size then
                add(other)
            end
        end
        back = #list > size and #list or back - 1
    end
    for _, id in ipairs(ids) do
        add(id)
    end
    return list
end

local WAY_NUMBER = { 0, 10, 12 } -- the number's size at each zoom (0: none)

-- (`gains`: the bonuses it turns on, lit as they will be)
function B.showWay(ids, left, gains, target)
    B.hideWay()
    if not board or not ids or #ids == 0 then
        return
    end
    local plan, set = view.plan or {}, G.toSet(ids)
    local function light(widget, image)
        table.insert(way, { widget = widget, image = image.under })
        setImage(widget, image.lit)
        widget:setOpacity(1)
    end
    for _, id in ipairs(gains or {}) do
        local widget = cellW[id]
        if widget and not widget.lit:isVisible() then
            table.insert(way, { cell = widget, was = widget.icon:getOpacity(), whole = widget.opacity or 1 })
            widget.lit:show()
            widget.lit:setImageColor('#ffd98a')
            widget.lit:setOpacity(0.5)
            widget.icon:setOpacity(1)
            setCellOpacity(widget, 1)
        end
    end
    local size = WAY_NUMBER[zoom] or 0
    for n, id in ipairs(inOrder(ids, set, plan)) do
        local widget = knotW[id]
        light(widget, { under = 'knot_' .. widget.state, lit = 'knot_plan' })
        widget:setImageColor(n > left and '#ffa060' or '#ffffff')
        -- (the way's price where it ends: the point, and how many)
        if size > 0 and n == #ids then
            local tag = newWidget(layers.knots, nil)
            local label = g_ui.createWidget('UILabel', tag)
            label:setPhantom(true)
            label:setText(tostring(n))
            label:setTTFFont('verdana-bold', size, 0, '#000000')
            label:setColor(n > left and '#ffb27c' or '#ffffff')
            local text = label:getTextSize()
            local w, h = text.width + 9 + 14, text.height + 5
            local coin = g_ui.createWidget('UIWidget', tag)
            coin:setPhantom(true)
            coin:setImageSource(IMG .. 'pic_point')
            coin:addAnchor(AnchorLeft, 'parent', AnchorLeft)
            coin:addAnchor(AnchorVerticalCenter, 'parent', AnchorVerticalCenter)
            coin:setMarginLeft(4)
            coin:setSize({ width = 12, height = 12 })
            -- (outside the bonus it turns on, clear of the corner)
            local x, y = widget:getMarginLeft() + widget:getWidth() / 2, widget:getMarginTop() + widget:getHeight() / 2
            local cell = target and board.cells[target]
            if cell then
                local cx, cy = toCanvasL(cell.lx, cell.ly)
                local far = math.max(1, math.sqrt((x - cx) ^ 2 + (y - cy) ^ 2))
                x, y = x + (x - cx) / far * (w / 2 + 7), y + (y - cy) / far * (h / 2 + 8)
            end
            place(tag, x, y, w, h)
            tag:setBackgroundColor('#14100d')
            tag:setBorderWidth(1)
            tag:setBorderColor(n > left and '#ffb27c' or '#ffffff')
            label:addAnchor(AnchorLeft, 'parent', AnchorLeft)
            label:addAnchor(AnchorTop, 'parent', AnchorTop)
            label:setMarginLeft(18)
            label:setMarginTop(2)
            label:setSize({ width = text.width + 1, height = text.height })
            table.insert(way, { label = tag })
        end
    end
    for edge, widget in pairs(edgeW) do
        local a, b = edge.a, edge.b
        if (set[a] and (set[b] or plan[b])) or (set[b] and plan[a]) then
            light(widget, { under = 'edge_' .. widget.dir .. '_' .. widget.state, lit = 'edge_' .. widget.dir .. '_path' })
        end
    end
end

function B.hideWay()
    for _, each in ipairs(way) do
        if each.label then
            if not each.label:isDestroyed() then
                each.label:destroy()
            end
        elseif each.cell then
            if not each.cell:isDestroyed() then
                each.cell.lit:hide()
                each.cell.icon:setOpacity(each.was)
                setCellOpacity(each.cell, each.whole)
            end
        elseif not each.widget:isDestroyed() then
            setImage(each.widget, each.image)
            each.widget:setImageColor('#ffffff')
            each.widget:setOpacity(view.filter and 0.2 or 1)
        end
    end
    way = {}
end

-- ---------------------------------------------------------------- hover

local hovered = {} -- { kind, id }

-- a bonus lit from outside the board (its line in the panel), or nil
local pointed
function B.pointAt(id)
    pointed = id
    B.markHover()
end

function B.markHover()
    if not hoverCell then
        return
    end
    hoverCell:hide()
    hoverKnot:hide()
    lower()
    local id = hovered.kind == 'cell' and hovered.id or not hovered.kind and pointed
    if id and board.cells[id] then
        local x, y, w, h = cellBox(board.cells[id])
        setBox(hoverCell, x, y, w, h)
        hoverCell:setImageColor(cellW[id].color)
        hoverCell:setOpacity(0.7)
        hoverCell:show()
        local widget = cellW[id]
        raised = { widget = widget, icon = widget.icon, was = widget.icon:getOpacity(), whole = widget.opacity or 1 }
        widget.icon:setOpacity(1)
        -- (a big one in its gold, as it will be)
        if board.cells[id].kind == 'grande' then
            widget.icon:setImageSource((B.faceOf(board.cells[id], zoom)))
        end
        setCellOpacity(widget, 1)
    elseif hovered.kind == 'knot' and knotW[hovered.id] then
        local widget = knotW[hovered.id]
        hoverKnot:setMarginLeft(widget:getMarginLeft())
        hoverKnot:setMarginTop(widget:getMarginTop())
        hoverKnot:show()
    end
end

-- what is under a point of the viewport: 'knot', id | 'cell', id | nil
function B.hitTest(pos)
    if not board then
        return nil
    end
    local x, y = fromCanvas(pos.x - offsetX, pos.y - offsetY)
    local knot = G.knotAt(board, x, y, math.max(0.2, 7 / R()))
    if knot then
        return 'knot', knot
    end
    local cell = G.cellAt(board, x, y)
    if cell then
        return 'cell', cell
    end
end

-- the screen rect of a cell or knot (for the card to stay clear of it)
function B.rectOf(kind, id)
    local widget = kind == 'cell' and cellW[id] or knotW[id]
    return widget and widget:getRect()
end

local function setHovered(kind, id, pos)
    if hovered.kind == kind and hovered.id == id then
        return
    end
    hovered = { kind = kind, id = id }
    B.markHover()
    if kind and handlers.onHover then
        handlers.onHover(kind, id, pos)
    elseif not kind and handlers.onLeave then
        handlers.onLeave()
    end
end

function B.clearHover()
    setHovered(nil, nil)
end

-- ---------------------------------------------------------------- mouse

local press -- { pos, x, y, dragging }

local function localPos(mousePos)
    local rect = viewport:getRect()
    return { x = mousePos.x - rect.x, y = mousePos.y - rect.y }
end

local function onMousePress(widget, mousePos, button)
    if button ~= MouseLeftButton then
        return button == MouseRightButton
    end
    press = { pos = mousePos, x = offsetX, y = offsetY, dragging = false }
    return true
end

local function onMouseMove(widget, mousePos, moved)
    if press then
        local dx, dy = mousePos.x - press.pos.x, mousePos.y - press.pos.y
        if not press.dragging and dx * dx + dy * dy >= 16 then
            press.dragging = true
            setHovered(nil, nil)
        end
        if press.dragging then
            offsetX, offsetY = press.x + dx, press.y + dy
            applyOffset()
            if handlers.onPan then
                handlers.onPan()
            end
            return true
        end
    end
    -- (the move comes here with another window over the board too: its cards
    -- showed over that window)
    if not press and not widget:isHovered() then
        setHovered(nil, nil)
        return false
    end
    local kind, id = B.hitTest(localPos(mousePos))
    setHovered(kind, id, mousePos)
    return false
end

local function onMouseRelease(widget, mousePos, button)
    local was = press
    press = nil
    if button == MouseLeftButton and was and not was.dragging then
        local kind, id = B.hitTest(localPos(mousePos))
        if handlers.onClick then
            handlers.onClick(kind, id, mousePos, 'left')
        end
        return true
    elseif button == MouseRightButton and widget:containsPoint(mousePos) then
        local kind, id = B.hitTest(localPos(mousePos))
        if handlers.onClick then
            handlers.onClick(kind, id, mousePos, 'right')
        end
        return true
    end
    return was ~= nil
end

local function onMouseWheel(widget, mousePos, direction)
    B.setZoom(zoom + (direction == MouseWheelUp and 1 or -1), localPos(mousePos))
    setHovered(nil, nil)
    return true
end

local function onHoverChange(widget, hoveredNow)
    if not hoveredNow and not press then
        setHovered(nil, nil)
    end
end

-- the viewport (a clipping widget of the window) and what the window does
-- on hover and click
function B.attach(widget, callbacks)
    viewport = widget
    handlers = callbacks or {}
    canvas = g_ui.createWidget('UIWidget', viewport)
    canvas:setPhantom(true)
    anchorTopLeft(canvas)
    viewport.onMousePress = onMousePress
    viewport.onMouseMove = onMouseMove
    viewport.onMouseRelease = onMouseRelease
    viewport.onMouseWheel = onMouseWheel
    viewport.onHoverChange = onHoverChange
    viewport.onGeometryChange = function()
        if board then
            applyOffset()
        end
    end
end

function B.detach()
    B.stopAnimations()
    destroyAll()
    if canvas and not canvas:isDestroyed() then
        canvas:destroy()
    end
    canvas, viewport, board, view = nil, nil, nil, {}
end

-- ---------------------------------------------------------------- motion

-- One ticker for everything that moves (the planned knots breathing, the
-- awakening), running only while there is something to move.
local ticker
local breathing = false

local function tick()
    local now = g_clock.millis()
    local alive = {}
    for _, anim in ipairs(anims) do
        local p = math.min(1, (now - anim.t0) / anim.ms)
        if p >= 0 and not anim.gone then
            anim.step(p)
        end
        if anim.gone then
            -- (ended by B.paint)
        elseif p < 1 then
            table.insert(alive, anim)
        elseif anim.done then
            anim.done()
        end
    end
    anims = alive
    if breathing and view.plan then
        local a = 0.62 + 0.38 * math.sin(now / 260)
        for id, widget in pairs(knotW) do
            local s = widget.state
            if s == 'plan' or s == 'drop' then
                widget:setOpacity(a)
            end
        end
        for _, widget in pairs(edgeW) do
            if widget.state == 'plan' then
                widget:setOpacity(0.5 + 0.5 * a)
            end
        end
        -- cells the plan would awaken breathe too
        for id, widget in pairs(cellW) do
            if view.awakePlan and view.awakePlan[id] and not (view.awakeNow or {})[id] then
                widget.lit:setOpacity(0.35 + 0.3 * math.sin(now / 260))
            end
        end
    end
    if burning then
        local frame = math.floor(now / FLAME_MS) % FLAMES
        local size = FLAME[zoom]
        for id, fire in pairs(fireW) do
            -- (each at its own moment of the loop)
            local mine = (frame + id * 5) % FLAMES
            if fire.frame ~= mine and fire.body:isVisible() then
                fire.frame = mine
                local clip = torect(string.format('%d %d %d %d', mine % FLAME_ROW * size[1], math.floor(mine / FLAME_ROW) * size[2], size[1], size[2]))
                fire.body:setImageClip(clip)
                fire.core:setImageClip(clip)
            end
        end
    end
    if #anims == 0 and not breathing and not burning then
        removeEvent(ticker)
        ticker = nil
    end
end

local function ensureTicker()
    if not ticker then
        ticker = cycleEvent(tick, 33)
    end
end
B.ensureTicker = ensureTicker

function B.setBreathing(on)
    breathing = on and true or false
    if breathing then
        ensureTicker()
    end
end

function B.stopAnimations()
    removeEvent(ticker)
    ticker = nil
    -- (what was under way ends now: nothing of it stays on the board)
    local left = anims
    anims = {}
    for _, anim in ipairs(left) do
        if anim.done and not anim.gone then
            anim.done()
        end
    end
    breathing = false
    burning = false
    removeEvent(ticker)
    ticker = nil
end

local function ease(p)
    return 1 - (1 - p) * (1 - p) * (1 - p)
end

-- A Grande Mito turns on: the prize of the board (the owner, 2026-12-26). It
-- falls on its stone from above; at the blow a flash, its rays, three rings
-- and sparks in its own light, the board shakes, its name comes up large, and
-- it burns from then on.
local FALL, LAND_MS, SPARKS = 170, 2300, 26
local function land(cellId, delay, more)
    local cell, widget = board.cells[cellId], cellW[cellId]
    landing[cellId] = true
    B.paint()
    local colour = widget.fire
    local pale = '#fff2d0'
    local made = {}
    local function make(image, tint, class)
        local piece = newWidget(layers.top, image, class)
        if tint then
            piece:setImageColor(tint)
        end
        piece:hide()
        table.insert(made, piece)
        return piece
    end
    local rays, blow = make(IMG .. 'burst', colour), make(IMG .. 'glow', pale)
    local rings = { make(art('ring'), pale), make(art('ring'), colour), make(art('ring'), colour) }
    -- (how many small ones came with it: its neighbours answer one by one)
    more = more and more > 0 and B.moreOf and more or nil
    local pops = {}
    for _, other in ipairs(more and cell.nbr or {}) do
        if board.cells[other] and #pops < more then
            local path, w, h = B.faceOf(board.cells[other], zoom)
            table.insert(pops, { ring = make(art('ring'), '#ffe9a8'), piece = make(path), cell = board.cells[other], w = w or 2 * R(), h = h or 2 * R() })
        end
    end
    local falling = make((B.faceOf(cell, zoom)))
    local sparks = {}
    for i = 1, SPARKS do
        local a = (i + math.random() * 0.8) / SPARKS * 2 * math.pi
        local far = (1.4 + math.random() * 2.4)
        sparks[i] = { piece = make(IMG .. 'spark', i % 3 == 0 and pale or colour), x = math.cos(a) * far, y = math.sin(a) * far * 0.8 - 0.5, size = math.random(8, 16), life = 0.45 + math.random() * 0.55 }
    end
    -- (a dark place for its words, over whatever is lit under them)
    local shade = make()
    shade:setBackgroundColor('#120e0b')
    shade:setBorderWidth(1)
    shade:setBorderColor('#d9b36a') -- (the gold of what is on)
    local name = make(nil, nil, 'UILabel')
    name:setTTFFont('verdana-bold', 26, 2, '#140c06')
    name:setColor('#ffe9a8')
    name:setText(B.cellName and B.cellName(cell) or '')
    local text = name:getTextSize()
    name:setSize({ width = text.width + 4, height = text.height })
    local gain = make(nil, nil, 'UILabel')
    gain:setTTFFont('verdana-bold', 13, 1, '#000000')
    gain:setColor('#ffffff')
    gain:setText(B.gainOf and B.gainOf(cell) or '')
    gain:setSize(gain:getTextSize())
    local with = make(nil, nil, 'UILabel')
    with:setTTFFont('verdana-bold', 13, 1, '#000000')
    with:setColor('#ffd45a')
    with:setText(more and B.moreOf(more) or '')
    with:setSize(with:getTextSize())
    local under = more and 38 or 19
    local told
    local struck = false
    local function finish()
        for _, piece in ipairs(made) do
            if not piece:isDestroyed() then
                piece:destroy()
            end
        end
        if canvas and struck then
            canvas:setMarginLeft(offsetX)
            canvas:setMarginTop(offsetY)
        end
        if landing[cellId] then
            landing[cellId] = nil
            if board and cellW[cellId] == widget then
                B.paint()
            end
        end
    end
    table.insert(anims, {
        cell = cellId, t0 = g_clock.millis() + (delay or 0), ms = LAND_MS,
        step = function(p)
            local ms = p * LAND_MS
            local cx, cy = toCanvasL(cell.lx, cell.ly)
            local r = R()
            local _, w, h = B.faceOf(cell, zoom)
            w, h = w or 2 * r, h or 2 * r
            if ms < FALL then
                local k = (ms / FALL) ^ 2
                local s = 1.9 - 0.9 * k
                falling:show()
                falling:setOpacity(1)
                widget.icon:setOpacity(0) -- (its picture is the one that falls)
                place(falling, cx, cy - (1 - k) * r * 1.6, math.floor(w * s), math.floor(h * s))
                return
            end
            if not struck then
                struck = true
                landing[cellId] = nil
                B.paint()
                widget.icon:setOpacity(1)
                if MythosSound and MythosSound.play then
                    MythosSound.play('win', 0.8)
                end
            end
            local t = ms - FALL -- since the blow
            -- it presses into its stone and comes back
            -- (and stays over its rays)
            falling:setVisible(t < 1250)
            if t < 1250 then
                local s = 1 + 0.16 * math.sin(math.min(1, t / 260) * math.pi * 2) * math.max(0, 1 - t / 260)
                falling:setOpacity(1)
                place(falling, cx, cy, math.floor(w * s), math.floor(h * s))
            end
            local shake = math.max(0, 1 - t / 340)
            canvas:setMarginLeft(offsetX + math.floor(math.sin(t / 17) * 5 * shake + 0.5))
            canvas:setMarginTop(offsetY + math.floor(math.cos(t / 13) * 6 * shake + 0.5))
            local q = math.min(1, t / 420)
            blow:setVisible(q < 1)
            blow:setOpacity((1 - q) ^ 1.5)
            place(blow, cx, cy, math.floor(r * (3 + ease(q))), math.floor(r * (3 + ease(q))))
            -- (its six, one after the other, and their count)
            for i, pop in ipairs(pops) do
                local u = (t - 160 - i * 110) / 340
                local up = u > 0 and u < 1
                pop.piece:setVisible(up)
                pop.ring:setVisible(up)
                if up then
                    local px, py = toCanvasL(pop.cell.lx, pop.cell.ly)
                    local s = 1 + 0.42 * math.sin(math.pi * math.sqrt(u))
                    place(pop.piece, px, py, math.floor(pop.w * s), math.floor(pop.h * s))
                    pop.ring:setOpacity(1 - u * u)
                    place(pop.ring, px, py, math.floor(2.36 * r * (0.9 + 0.25 * u)), math.floor(2.1 * r * (0.9 + 0.25 * u)))
                end
            end
            q = math.min(1, t / 900)
            rays:setVisible(q < 1)
            rays:setOpacity(math.min(1, 1.3 * (1 - q)))
            rays:setRotation(q * 34)
            local size = math.floor(r * (4.5 + 5.5 * ease(q)))
            place(rays, cx, cy, size, size)
            for i, ring in ipairs(rings) do
                local u = (t - (i - 1) * 110) / 620
                ring:setVisible(u > 0 and u < 1)
                if u > 0 and u < 1 then
                    local s = 1 + 2.6 * ease(u)
                    ring:setOpacity((1 - u) * (i == 1 and 0.55 or 0.9))
                    place(ring, cx, cy, math.floor(2.36 * r * s), math.floor(2.1 * r * s))
                end
            end
            for _, spark in ipairs(sparks) do
                local u = t / (1100 * spark.life)
                spark.piece:setVisible(u < 1)
                if u < 1 then
                    local e = ease(u)
                    spark.piece:setOpacity(math.min(1, (1 - u) * 1.8))
                    place(spark.piece, cx + spark.x * r * e, cy + spark.y * r * e + r * 1.1 * u * u, spark.size, spark.size)
                end
            end
            -- its name, on the side of it with room, inside the view
            -- (clear of its six neighbours)
            local reach = r * 2.7
            local below = cy + offsetY < reach + text.height + under + 12
            local rise = 1 - ease(math.min(1, t / 240))
            local x = math.max(8 - offsetX, math.min(viewport:getWidth() - text.width - 12 - offsetX, cx - text.width / 2))
            name:show()
            name:setOpacity(math.min(1, t / 120, math.max(0, (LAND_MS - FALL - t) / 380)))
            local top = math.floor((below and cy + reach + 6 or math.max(math.min(cy - reach - text.height - under - 6, 12 - offsetY), cy - reach - text.height - under - 60)) + rise * 14 * (below and -1 or 1))
            setBox(name, math.floor(x), top, text.width + 4, text.height)
            -- and what it gives, under the name
            local wide = gain:getWidth()
            x = math.max(8 - offsetX, math.min(viewport:getWidth() - wide - 12 - offsetX, cx - wide / 2))
            gain:show()
            gain:setOpacity(math.min(1, math.max(0, t - 160) / 160, math.max(0, (LAND_MS - FALL - t) / 380)))
            setBox(gain, math.floor(x), top + text.height + 1, wide, gain:getHeight())
            local broad = math.max(wide, text.width)
            shade:show()
            shade:setOpacity(name:getOpacity())
            broad = math.max(broad, with:getWidth())
            local left = math.floor(math.max(6 - offsetX, math.min(viewport:getWidth() - broad - 34 - offsetX, cx - broad / 2 - 14)))
            setBox(shade, left, top - 5, broad + 28, text.height + under + 12)
            if more then
                with:show()
                with:setOpacity(gain:getOpacity())
                local count = math.max(1, math.min(more, math.floor((t - 160) / 110)))
                if count ~= told then
                    told = count
                    with:setText(B.moreOf(count))
                    with:setSize(with:getTextSize())
                end
                setBox(with, math.floor(left + (broad + 28 - with:getWidth()) / 2), top + text.height + 20, with:getWidth(), with:getHeight())
            end
        end,
        done = finish,
    })
    ensureTicker()
end

-- The moment a ring closes: the cell awakens. A calm second: the halo
-- swells from nothing past its size and settles, the light fills the stone,
-- one line of light leaves the ring outward and fades, the icon comes up.
-- (`more`: what a big one says of the ones that came on with it)
function B.awaken(cellId, delay, more)
    local widget, glow, ring = cellW[cellId], glowW[cellId], ringW[cellId]
    if not widget or not canvas then
        return
    end
    local cell = board.cells[cellId]
    if cell.kind == 'grande' then
        return land(cellId, delay, more)
    end
    -- the jewels it lights on the big ones beside it: with its own light, and
    -- a tick each when one of them is about to fall
    waking[cellId] = true
    local function jewels(on)
        for _, other in ipairs(cell.nbr) do
            local big = cellW[other]
            if big and big.petals and big.petals[cellId] and not (on and fireW[other].body:isVisible()) then
                big.petals[cellId]:setVisible(on and (view.awakePlan or {})[cellId] and true or false)
                if on and landing[other] and MythosSound and MythosSound.play then
                    MythosSound.play('tick', 0.5)
                end
            end
        end
    end
    jewels(false)
    local cx, cy = toCanvasL(cell.lx, cell.ly)
    local size = widget.glowSize or 60
    local _, _, w, h = cellBox(cell)
    -- (the one piece scaled at run time: a line of light leaving the ring)
    local pulse = newWidget(layers.top, art('ring'))
    pulse:setImageColor(widget.color)
    pulse:hide()
    local t0 = g_clock.millis() + (delay or 0)
    local glowOn = widget.glowing
    table.insert(anims, {
        cell = cellId, t0 = t0, ms = 1100,
        step = function(p)
            local e = ease(p)
            if waking[cellId] then
                waking[cellId] = nil
                jewels(true)
            end
            -- the halo: 0 -> 1.25 -> 1
            local s = p < 0.55 and (e * 1.25 / ease(0.55)) or (1.25 - 0.25 * ((p - 0.55) / 0.45))
            s = math.max(0.05, s)
            local gs = math.floor(size * s)
            place(glow, cx, cy, gs, gs)
            glow:setVisible(glowOn)
            glow:setOpacity(0.32 * math.min(1, p * 2.2))
            ring:setOpacity(0.9 * math.min(1, p * 2))
            widget.lit:show()
            widget.lit:setOpacity(math.min(1, p * 1.6))
            widget.icon:setOpacity(0.55 + 0.45 * math.min(1, p * 1.4))
            pulse:show()
            local ps = 1 + 0.6 * e
            place(pulse, cx, cy, math.floor(w * ps), math.floor(h * ps))
            pulse:setOpacity(math.max(0, 0.9 - p))
        end,
        done = function()
            waking[cellId] = nil
            place(glow, cx, cy, size, size)
            glow:setOpacity(0.32)
            widget.lit:setOpacity(1)
            if not pulse:isDestroyed() then
                pulse:destroy()
            end
        end,
    })
    ensureTicker()
end

-- the knots of a ring light one after the other (a path just tied): a
-- short brightening, the stud keeps its exact place and size
function B.flashKnots(ids)
    for index, id in ipairs(ids) do
        local widget = knotW[id]
        if widget then
            table.insert(anims, {
                t0 = g_clock.millis() + (index - 1) * 70, ms = 360,
                step = function(p)
                    widget:setOpacity(0.4 + 0.6 * p)
                end,
                done = function()
                    widget:setOpacity(1)
                end,
            })
        end
    end
    ensureTicker()
end
