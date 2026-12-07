-- A Trama: the board drawn (the window around it is trama.lua).
--
-- Measured before choosing (2026-12-07, the browser build, software GL): a
-- canvas of ~1,070 plain widgets moved by its margins pans at the frame rate
-- of an empty one less ~15%, so the board is plain Lua widgets, no C++:
--   - one widget a cell: its stone (tile_<kind>, which also draws the faint
--     thread of its six sides: the lattice the knots sit on), with children
--     for the light of an awake cell, the arc of a ring partly tied, a Grande
--     Mito's petals, the icon and, near, the name;
--   - one widget a knot; one rotated widget per TIED thread (a pool);
--   - the halos behind awake cells in a layer under the stones.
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

-- ---------------------------------------------------------------- state

local board -- TramaGeom board
local viewport, canvas
local layers = {} -- emblems, glows, cells, threads, knots: parents in draw order
local cellW = {} -- cell id -> its widget
local glowW = {} -- cell id -> its halo
local knotW = {} -- knot id -> its widget
local threadPool = {}
local emblems = {}
local hoverCell, hoverKnot -- the outlines under the mouse
local targetCell -- the outline of the cell a way is offered to
local zoom = 2
local offsetX, offsetY = 0, 0
local view = {}
local handlers = {} -- onHover(kind, id, pos), onClick(kind, id, pos), onLeave(), onPan()

local function R()
    return B.ZOOMS[zoom]
end

local PAD = 0
local function updatePad()
    PAD = math.floor(PAD_UNITS * R() + 0.5)
end

-- a point of the board (units) in canvas px
local function toCanvas(x, y)
    return (x - board.minX) * R() + PAD, (y - board.minY) * R() + PAD
end

local function anchorTopLeft(widget)
    widget:addAnchor(AnchorTop, 'parent', AnchorTop)
    widget:addAnchor(AnchorLeft, 'parent', AnchorLeft)
end

local function place(widget, cx, cy, w, h)
    widget:setMarginLeft(math.floor(cx - w / 2 + 0.5))
    widget:setMarginTop(math.floor(cy - h / 2 + 0.5))
    widget:setSize({ width = w, height = h })
end

local function newWidget(parent, image)
    local widget = g_ui.createWidget('UIWidget', parent)
    widget:setPhantom(true)
    widget:setFocusable(false)
    anchorTopLeft(widget)
    if image then
        widget:setImageSource(IMG .. image)
    end
    return widget
end

local function fillChild(parent, image)
    local widget = g_ui.createWidget('UIWidget', parent)
    widget:setPhantom(true)
    widget:setFocusable(false)
    widget:fill('parent')
    if image then
        widget:setImageSource(IMG .. image)
    end
    return widget
end

-- ---------------------------------------------------------------- build

local function destroyAll()
    for _, layer in pairs(layers) do
        if not layer:isDestroyed() then
            layer:destroy()
        end
    end
    layers, cellW, glowW, knotW, threadPool, emblems = {}, {}, {}, {}, {}, {}
    hoverCell, hoverKnot, targetCell = nil, nil, nil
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

-- the direction (0..5) from a cell to its neighbour, as its petal is drawn
-- (petal_i points at 30 + 60 i degrees: the sides of a flat-topped cell)
local function petalIndex(cell, other)
    local angle = math.deg(math.atan2(other.y - cell.y, other.x - cell.x))
    return math.floor(((angle - 30) % 360 + 30) / 60) % 6
end

local function makeCell(cell)
    local widget = newWidget(layers.cells, 'tile_' .. tileKind(cell))
    widget.lit = fillChild(widget, 'lit_' .. tileKind(cell))
    widget.lit:hide()
    widget.arc = fillChild(widget)
    widget.arc:hide()
    if cell.kind == 'grande' then
        widget.petalTrack = fillChild(widget, 'petals')
        widget.petals = {}
        for _, otherId in ipairs(cell.nbr) do
            local other = board.cells[otherId]
            local petal = fillChild(widget, 'petal_' .. petalIndex(cell, other))
            petal:hide()
            widget.petals[otherId] = petal
        end
    end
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
    widget.name = g_ui.createWidget('UILabel', widget)
    widget.name:setPhantom(true)
    widget.name:setFont('verdana-11px-rounded')
    widget.name:setTextAlign(AlignCenter)
    widget.name:addAnchor(AnchorHorizontalCenter, 'parent', AnchorHorizontalCenter)
    widget.name:addAnchor(AnchorBottom, 'parent', AnchorBottom)
    widget.name:hide()
    widget.color = B.sectorColor(cell.sector)
    widget.lit:setImageColor(widget.color)
    widget.arc:setImageColor(widget.color)
    cellW[cell.id] = widget

    local glow = newWidget(layers.glows, 'glow')
    glow:setImageColor(widget.color)
    glow:hide()
    glowW[cell.id] = glow
end

-- the sector marks, outside the board beside each corner (where a sector's
-- cells lie farthest from the middle)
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
        local widget = newWidget(layers.emblems, 'emblem_' .. sector)
        if g_resources.fileExists(IMG .. 'emblem_' .. sector .. '.png') then
            widget:setImageColor(B.COLORS[sector])
            widget:setOpacity(0.5)
            local len = math.sqrt(entry.d)
            emblems[sector] = { widget = widget, x = entry.cell.x * (len + 1.75) / len, y = entry.cell.y * (len + 1.75) / len }
        else
            widget:destroy()
        end
    end
end

function B.setBoard(newBoard)
    destroyAll()
    board = newBoard
    if not board or not canvas then
        return
    end
    for _, name in ipairs({ 'emblems', 'glows', 'cells', 'marks', 'threads', 'knots', 'top' }) do
        local layer = g_ui.createWidget('UIWidget', canvas)
        layer:setPhantom(true)
        layer:fill('parent')
        layers[name] = layer
    end
    makeEmblems()
    for _, cell in ipairs(board.cellList) do
        makeCell(cell)
    end
    hoverCell = newWidget(layers.marks, 'hover')
    hoverCell:hide()
    targetCell = newWidget(layers.marks, 'pulse')
    targetCell:hide()
    for _, knot in ipairs(board.knotList) do
        knotW[knot.id] = newWidget(layers.knots, 'knot_untied')
    end
    hoverKnot = newWidget(layers.top, 'knot_hover')
    hoverKnot:hide()
    B.layout()
end

function B.getBoard()
    return board
end

-- ---------------------------------------------------------------- layout

-- flat-topped cells, as the server's board (its art is drawn so)
local function cellSize()
    return 2 * R(), math.floor(R() * SQRT3 + 0.5)
end

local function knotSize()
    return math.max(12, math.floor(R() * 0.62 + 0.5))
end

local function threadSize()
    return math.max(6, math.floor(R() * 0.2 + 0.5))
end

local function iconSize()
    return math.floor(R() * 0.78 + 0.5)
end

function B.canvasSize()
    if not board then
        return 0, 0
    end
    return math.floor((board.maxX - board.minX) * R() + 2 * PAD + 0.5), math.floor((board.maxY - board.minY) * R() + 2 * PAD + 0.5)
end

-- the canvas inside the viewport: centred when it fits, else kept from
-- leaving more than a margin empty
local function clampOffset()
    local cw, ch = B.canvasSize()
    local vw, vh = viewport:getWidth(), viewport:getHeight()
    if cw <= vw then
        offsetX = math.floor((vw - cw) / 2)
    else
        offsetX = math.max(vw - cw, math.min(0, offsetX))
    end
    if ch <= vh then
        offsetY = math.floor((vh - ch) / 2)
    else
        offsetY = math.max(vh - ch, math.min(0, offsetY))
    end
end

local function applyOffset()
    clampOffset()
    canvas:setMarginLeft(offsetX)
    canvas:setMarginTop(offsetY)
end

-- a thread between two knots, from the pool
local threadsUsed = 0
local function threadAt(index)
    local widget = threadPool[index]
    if not widget then
        widget = newWidget(layers.threads, 'thread')
        threadPool[index] = widget
    end
    return widget
end

local function placeThread(widget, a, b)
    local ax, ay = toCanvas(a.x, a.y)
    local bx, by = toCanvas(b.x, b.y)
    local len = math.sqrt((bx - ax) ^ 2 + (by - ay) ^ 2)
    local h = threadSize()
    place(widget, (ax + bx) / 2, (ay + by) / 2, math.floor(len + 2), h)
    widget:setRotation(math.deg(math.atan2(by - ay, bx - ax)))
end

function B.layout()
    if not board or not canvas then
        return
    end
    updatePad()
    local cw, ch = B.canvasSize()
    canvas:setSize({ width = cw, height = ch })
    local w, h = cellSize()
    local glowSize = math.floor(w * 2.1)
    local icon = iconSize()
    for _, cell in ipairs(board.cellList) do
        local x, y = toCanvas(cell.x, cell.y)
        local widget = cellW[cell.id]
        place(widget, x, y, w, h)
        widget.icon:setSize({ width = icon, height = icon })
        widget.name:setWidth(w - 6)
        place(glowW[cell.id], x, y, glowSize, glowSize)
        widget.glowSize = glowSize
    end
    local ks = knotSize()
    for _, knot in ipairs(board.knotList) do
        local x, y = toCanvas(knot.x, knot.y)
        place(knotW[knot.id], x, y, ks, ks)
    end
    local es = math.floor(R() * 1.3)
    for _, entry in pairs(emblems) do
        local x, y = toCanvas(entry.x, entry.y)
        place(entry.widget, x, y, es, es)
    end
    hoverKnot:setSize({ width = ks, height = ks })
    hoverCell:setSize({ width = w, height = h })
    targetCell:setSize({ width = w, height = h })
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
    step = math.max(1, math.min(#B.ZOOMS, step))
    if step == zoom then
        return
    end
    local ax = at and at.x or viewport:getWidth() / 2
    local ay = at and at.y or viewport:getHeight() / 2
    local bx = (ax - offsetX - PAD) / R() + board.minX
    local by = (ay - offsetY - PAD) / R() + board.minY
    zoom = step
    updatePad()
    offsetX = math.floor(ax - PAD - (bx - board.minX) * R())
    offsetY = math.floor(ay - PAD - (by - board.minY) * R())
    B.layout()
    applyOffset()
end

-- centre the view on a point of the board (units)
function B.centreOn(x, y, step)
    if not board then
        return
    end
    if step then
        zoom = math.max(1, math.min(#B.ZOOMS, step))
        B.layout()
    end
    offsetX = math.floor(viewport:getWidth() / 2 - PAD - (x - board.minX) * R())
    offsetY = math.floor(viewport:getHeight() / 2 - PAD - (y - board.minY) * R())
    applyOffset()
end

-- ---------------------------------------------------------------- paint

-- the view: { tied, plan, path, awakeNow, awakePlan, start, voc, filter =
-- { [cellId] = colour } or nil, near = { [cellId] = true } (out of the fog) }
local KNOT_IMAGES = {}
local function setKnot(widget, state)
    if widget.state ~= state then
        widget.state = state
        widget:setImageSource(KNOT_IMAGES[state] or (IMG .. 'knot_' .. state))
    end
end

local function setCellOpacity(widget, value)
    if widget.opacity ~= value then
        widget.opacity = value
        widget:setOpacity(value)
    end
end

-- a name broken in two lines at most to fit `width` (the engine's wrap
-- misreads Latin-1 accents: game_ascensao's wrapLines)
local function wrapName(label, text, width)
    local lines, line = {}, ''
    for word in text:gmatch('%S+') do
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
    if #lines > 2 then
        lines = { lines[1], table.concat(lines, ' ', 2) }
    end
    return table.concat(lines, '\n'), #lines
end

B.nameOf = function(cell)
    return tostring(cell.id)
end

function B.paint(newView)
    view = newView or view
    if not board or not canvas or not view.plan then
        return
    end
    local plan, tied = view.plan, view.tied or {}
    local path = view.path or {}
    local awakeNow, awakePlan = view.awakeNow or {}, view.awakePlan or {}
    local tieable = G.tieable(board, plan, view.start)
    local near = view.near
    local filter = view.filter
    local nearZoom = zoom == B.NEAR
    local icon = iconSize()
    local _, h = cellSize()

    local idle = view.idle or {}
    for _, cell in ipairs(board.cellList) do
        local widget = cellW[cell.id]
        local glow = glowW[cell.id]
        local isAwake = awakePlan[cell.id]
        local wasAwake = awakeNow[cell.id]
        local count = G.ringCount(board, cell, plan)
        local other = (cell.voc and view.voc and cell.voc ~= view.voc) or idle[cell.id] == 'voc'
        local quiet = idle[cell.id] == 'solo' or idle[cell.id] == 'inert'
        local fog = near and not near[cell.id] and not isAwake
        -- the light inside: awake, about to awaken (the plan), or about to
        -- sleep (the plan unties it); an awake cell that does nothing (a
        -- Solitario silenced, a cell with no content) has no halo
        if isAwake then
            widget.lit:show()
            widget.lit:setImageColor(widget.color)
            widget.lit:setOpacity((wasAwake and 1 or 0.55) * (quiet and 0.5 or 1))
            glow:setVisible(not other and not quiet)
            glow:setOpacity(wasAwake and 0.42 or 0.25)
            widget.arc:hide()
        elseif wasAwake then
            widget.lit:show()
            widget.lit:setImageColor('#909090')
            widget.lit:setOpacity(0.35)
            glow:hide()
            widget.arc:hide()
        else
            widget.lit:hide()
            glow:hide()
            -- a ring partly tied: an arc of n sixths; a Grande Mito with its
            -- ring closed, waiting for its petals: the whole circle
            if count > 0 and count <= #cell.knots and zoom > B.FAR then
                widget.arc:setImageSource(IMG .. 'arc_' .. math.min(6, count))
                widget.arc:show()
            else
                widget.arc:hide()
            end
        end
        widget.glowing = isAwake and not other and not quiet
        if widget.petals then
            for otherId, petal in pairs(widget.petals) do
                local lit = awakePlan[otherId]
                petal:setVisible(lit and true or false)
                if lit then
                    petal:setImageColor(widget.color)
                end
            end
        end
        -- the icon: always near; far only on awake cells and Grandes Mitos
        local showIcon = widget.hasIcon and not fog and (zoom > B.FAR or isAwake or cell.kind == 'grande')
        widget.icon:setVisible(showIcon and true or false)
        if showIcon then
            widget.icon:setOpacity((isAwake or wasAwake) and 1 or 0.55)
            -- near, an awake cell's name goes under its icon: the icon
            -- smaller and higher
            local name = nearZoom and isAwake and cell.kind ~= 'campo'
            local size = name and math.floor(icon * 0.8) or icon
            widget.icon:setMarginTop(name and -math.floor(h * 0.2) or 0)
            widget.icon:setSize({ width = size, height = size })
        end
        -- names of awake Mitos and Grandes Mitos, near only (a campo's name
        -- is in its card: the territory would read as a page of words)
        local named = nearZoom and isAwake and cell.kind ~= 'campo'
        if named then
            local text = B.nameOf(cell)
            if widget.nameText ~= text then
                local wrapped, lines = wrapName(widget.name, text, widget:getWidth() - 10)
                widget.name:setText(wrapped)
                widget.name:setHeight(lines * 12 + 2)
                widget.nameText = text
            end
            widget.name:setMarginBottom(math.floor(h * 0.1))
            widget.name:setColor('#ffffff')
            widget.name:show()
        else
            widget.name:hide()
        end
        -- dimmed: another vocation's cell, the fog, a filter that leaves it out
        local opacity = 1
        if fog then
            opacity = 0.3
        elseif other then
            opacity = 0.42
        end
        if filter and not filter[cell.id] then
            opacity = math.min(opacity, 0.25)
        end
        setCellOpacity(widget, opacity)
    end

    -- the knots
    for _, knot in ipairs(board.knotList) do
        local id = knot.id
        local state
        if id == view.start and plan[id] then
            state = 'start'
        elseif path[id] then
            state = 'path'
        elseif plan[id] and not tied[id] then
            state = 'plan'
        elseif tied[id] and not plan[id] then
            state = 'drop'
        elseif plan[id] then
            state = 'tied'
        elseif tieable[id] then
            state = 'open'
        else
            state = 'untied'
        end
        local widget = knotW[id]
        setKnot(widget, state)
        widget:setOpacity(1)
    end

    -- the threads: an edge with both ends in the plan (or on the offered way)
    local used = 0
    for _, edge in ipairs(board.edges) do
        local a, b = edge.a, edge.b
        local inA, inB = plan[a] or path[a], plan[b] or path[b]
        if inA and inB then
            used = used + 1
            local widget = threadAt(used)
            local planned = (not tied[a] or not tied[b]) or path[a] or path[b]
            local image = planned and 'thread_plan' or 'thread'
            if widget.image ~= image then
                widget.image = image
                widget:setImageSource(IMG .. image)
            end
            if widget.edge ~= edge or widget.zoom ~= zoom then
                widget.edge, widget.zoom = edge, zoom
                placeThread(widget, board.knots[a], board.knots[b])
            end
            widget:show()
        end
    end
    for index = used + 1, #threadPool do
        threadPool[index]:hide()
        threadPool[index].edge = nil
    end
    threadsUsed = used
    -- the cell a way is offered to: a white line around it
    local target = view.target and cellW[view.target]
    if target then
        targetCell:setMarginLeft(target:getMarginLeft())
        targetCell:setMarginTop(target:getMarginTop())
        targetCell:show()
    else
        targetCell:hide()
    end
    B.markHover()
end

-- ---------------------------------------------------------------- hover

local hovered = {} -- { kind, id }

function B.markHover()
    if not hoverCell then
        return
    end
    hoverCell:hide()
    hoverKnot:hide()
    if hovered.kind == 'cell' and cellW[hovered.id] then
        local widget = cellW[hovered.id]
        hoverCell:setMarginLeft(widget:getMarginLeft())
        hoverCell:setMarginTop(widget:getMarginTop())
        hoverCell:setImageColor(widget.color)
        hoverCell:show()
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
    local x = (pos.x - offsetX - PAD) / R() + board.minX
    local y = (pos.y - offsetY - PAD) / R() + board.minY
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
local anims = {} -- { t0, ms, step(p) , done() }
local breathing = false

local function tick()
    local now = g_clock.millis()
    local alive = {}
    for _, anim in ipairs(anims) do
        local p = math.min(1, (now - anim.t0) / anim.ms)
        if p >= 0 then
            anim.step(p)
        end
        if p < 1 then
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
            elseif s == 'path' then
                widget:setOpacity(0.8 + 0.2 * math.sin(now / 260))
            end
        end
        for index = 1, threadsUsed do
            local widget = threadPool[index]
            if widget.image == 'thread_plan' then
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
    if #anims == 0 and not breathing then
        removeEvent(ticker)
        ticker = nil
    end
end

local function ensureTicker()
    if not ticker then
        ticker = cycleEvent(tick, 33)
    end
end

function B.setBreathing(on)
    breathing = on and true or false
    if breathing then
        ensureTicker()
    end
end

function B.stopAnimations()
    removeEvent(ticker)
    ticker = nil
    anims = {}
    breathing = false
end

local function ease(p)
    return 1 - (1 - p) * (1 - p) * (1 - p)
end

-- The moment a ring closes: the cell awakens. A calm second: the halo
-- swells from nothing past its size and settles, the light fills the stone,
-- one line of light leaves the ring outward and fades, the icon comes up.
function B.awaken(cellId, delay)
    local widget, glow = cellW[cellId], glowW[cellId]
    if not widget or not canvas then
        return
    end
    local cell = board.cells[cellId]
    local cx, cy = toCanvas(cell.x, cell.y)
    local size = widget.glowSize or 60
    local w, h = cellSize()
    local pulse = newWidget(layers.top, 'pulse')
    pulse:setImageColor(widget.color)
    pulse:hide()
    local t0 = g_clock.millis() + (delay or 0)
    local glowOn = widget.glowing
    table.insert(anims, {
        t0 = t0, ms = 1100,
        step = function(p)
            local e = ease(p)
            -- the halo: 0 -> 1.25 -> 1
            local s = p < 0.55 and (e * 1.25 / ease(0.55)) or (1.25 - 0.25 * ((p - 0.55) / 0.45))
            s = math.max(0.05, s)
            local gs = math.floor(size * s)
            place(glow, cx, cy, gs, gs)
            glow:setVisible(glowOn)
            glow:setOpacity(0.42 * math.min(1, p * 2.2))
            widget.lit:show()
            widget.lit:setOpacity(math.min(1, p * 1.6))
            widget.icon:setOpacity(0.55 + 0.45 * math.min(1, p * 1.4))
            -- the line of light going out
            pulse:show()
            local ps = 1 + 0.9 * e
            place(pulse, cx, cy, math.floor(w * ps), math.floor(h * ps))
            pulse:setOpacity(math.max(0, 1 - p * 1.15))
        end,
        done = function()
            place(glow, cx, cy, size, size)
            glow:setOpacity(0.42)
            widget.lit:setOpacity(1)
            if not pulse:isDestroyed() then
                pulse:destroy()
            end
        end,
    })
    ensureTicker()
end

-- the knots of a ring light one after the other (a path just tied)
function B.flashKnots(ids)
    for index, id in ipairs(ids) do
        local widget = knotW[id]
        if widget then
            local ks = knotSize()
            local knot = board.knots[id]
            local x, y = toCanvas(knot.x, knot.y)
            table.insert(anims, {
                t0 = g_clock.millis() + (index - 1) * 70, ms = 360,
                step = function(p)
                    local s = 1 + 0.6 * math.sin(p * math.pi)
                    place(widget, x, y, math.floor(ks * s), math.floor(ks * s))
                end,
                done = function()
                    place(widget, x, y, ks, ks)
                end,
            })
        end
    end
    ensureTicker()
end
