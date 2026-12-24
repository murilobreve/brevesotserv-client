-- A Trama: the board's geometry and its two rules, on the client. Pure Lua
-- (no widget, no engine call): tools/trama/rules_test.lua runs it alone.
--
-- The server (data-otservbr-global/scripts/trama, opcode 140) sends the
-- board once a session: cells by axial coordinates, each with its six knots.
-- From that this file works out where every knot sits, which knots are
-- neighbours (along a cell's ring), which cells are neighbours, and answers
-- what the window asks while the player plans:
--   - which cells a set of tied knots awakens (rule 1: a cell awakens when
--     the six knots of its ring are tied; rule 2: a Grande Mito also needs
--     its six neighbouring cells awake);
--   - which knots can be tied now (next to a tied one);
--   - the cheapest connected way to tie what a cell still misses;
--   - what a knot gives (a third of the tema of each cell it touches).
-- The server decides: it validates every build it is sent. This only shows.

TramaGeom = TramaGeom or {}
local G = TramaGeom

local SQRT3 = math.sqrt(3)

-- an id as the server sent it: numbers stay numbers, digits in a string too
local function idOf(value)
    return tonumber(value) or value
end
G.idOf = idOf

-- the centre of a cell, in units of the cell's radius
local function centreOf(q, r, flat)
    if flat then
        return 1.5 * q, SQRT3 * (r + q / 2)
    end
    return SQRT3 * (q + r / 2), 1.5 * r
end

-- the corner of a cell at `index` (0..5) for a convention: its first angle
-- and its direction
local function cornerOf(x, y, index, first, step)
    local angle = math.rad(first + step * 60 * index)
    return x + math.cos(angle), y + math.sin(angle)
end

local AXIAL_DIRS = { { 1, 0 }, { 1, -1 }, { 0, -1 }, { -1, 0 }, { -1, 1 }, { 0, 1 } }

-- which way the server lists a cell's six knots: tried until every knot
-- shared by two cells falls on the same point from both (the generator's
-- convention is not part of the protocol; the geometry is)
local function findConvention(cells, flat)
    local firsts = flat and { 0, 60, 120, 180, 240, 300 } or { -90, -30, 30, 90, 150, 210 }
    for _, first in ipairs(firsts) do
        for _, step in ipairs({ 1, -1 }) do
            local seen, ok = {}, true
            for _, cell in ipairs(cells) do
                for index, knot in ipairs(cell.knots) do
                    local x, y = cornerOf(cell.x, cell.y, index - 1, first, step)
                    local other = seen[knot]
                    if other then
                        if math.abs(other[1] - x) > 0.01 or math.abs(other[2] - y) > 0.01 then
                            ok = false
                            break
                        end
                    else
                        seen[knot] = { x, y }
                    end
                end
                if not ok then
                    break
                end
            end
            if ok then
                return first, step, seen
            end
        end
    end
end

-- the server's board message (opcode 140, its parts joined) in the shape
-- G.build reads. The server's lattice (x, y integers: px = x * size / 2,
-- py = y * size * sqrt(3) / 2) becomes units of the cell radius; its field
-- names become the window's. An empty list may come as {} (an object).
local LATTICE_Y = SQRT3 / 2

local function list(value)
    return type(value) == 'table' and value or {}
end

function G.fromProtocol(msg)
    local raw = { layout = 'flat', starts = msg.starts or {}, version = msg.v, cv = msg.cv, sectors = msg.sectors,
        cells = {}, knots = {} }
    for _, c in ipairs(list(msg.cells)) do
        local cell = {}
        for key, value in pairs(c) do
            cell[key] = value
        end
        cell.knots = list(c.k)
        cell.nbr = list(c.n)
        cell.sector = c.sec or c.sector
        cell.jurado = c.oath == 1 or c.oath == true or nil
        cell.solitary = c.solo == 1 or c.solo == true or c.solitary or nil
        cell.inert = c.inert == 1 or c.inert == true or nil
        if tonumber(c.x) and tonumber(c.y) then
            cell.px, cell.py = tonumber(c.x) / 2, tonumber(c.y) * LATTICE_Y
            cell.lx, cell.ly = tonumber(c.x), tonumber(c.y)
        end
        cell.k, cell.n, cell.x, cell.y = nil, nil, nil, nil
        table.insert(raw.cells, cell)
    end
    for _, k in ipairs(list(msg.knots)) do
        local knot = { id = k.id, n = list(k.n), b = list(k.b) }
        if tonumber(k.x) and tonumber(k.y) then
            knot.x, knot.y = tonumber(k.x) / 2, tonumber(k.y) * LATTICE_Y
            knot.lx, knot.ly = tonumber(k.x), tonumber(k.y)
        end
        table.insert(raw.knots, knot)
    end
    return raw
end

-- the board as the window uses it, from the server's message:
--   raw.cells = { { id, q, r, knots = { six knot ids }, sector, slot, kind,
--                   name, text, cost, tags, icon, voc, tema }, ... }
--   raw.knots = { { id, x?, y?, n? = { neighbour ids } }, ... } (optional)
--   raw.starts = { knight = knotId, ... }; raw.layout = 'pointy' | 'flat'
function G.build(raw)
    local board = {
        cells = {}, cellList = {}, knots = {}, knotList = {}, edges = {}, edgeOf = {},
        byAxial = {}, starts = {}, layout = raw.layout,
    }
    for _, src in ipairs(raw.cells or {}) do
        local q, r = tonumber(src.q) or 0, tonumber(src.r) or 0
        local cell = {}
        for key, value in pairs(src) do
            cell[key] = value
        end
        cell.id = idOf(src.id)
        cell.q, cell.r = q, r
        cell.knots = {}
        for index, knot in ipairs(src.knots or {}) do
            cell.knots[index] = idOf(knot)
        end
        local given = src.nbr
        cell.nbr = {}
        for _, other in ipairs(type(given) == 'table' and given or {}) do
            table.insert(cell.nbr, idOf(other))
        end
        cell.given = #cell.nbr > 0
        board.cells[cell.id] = cell
        board.byAxial[q .. ',' .. r] = cell.id
        table.insert(board.cellList, cell)
    end
    -- where the knots sit: the server's own positions, or worked out from
    -- the cells (pointy-topped cells unless the board says otherwise; flat
    -- tried when pointy does not fit)
    local flat = raw.layout == 'flat'
    local first, step, seen
    local placed = #board.cellList > 0
    for _, cell in ipairs(board.cellList) do
        if not cell.px then
            placed = false
        end
    end
    if placed then
        -- the server placed everything (its lattice): nothing to work out
        for _, cell in ipairs(board.cellList) do
            cell.x, cell.y = cell.px, cell.py
        end
        board.layout = flat and 'flat' or 'pointy'
    end
    for _, tryFlat in ipairs(placed and {} or { flat, not flat }) do
        for _, cell in ipairs(board.cellList) do
            cell.x, cell.y = centreOf(cell.q, cell.r, tryFlat)
        end
        first, step, seen = findConvention(board.cellList, tryFlat)
        if first then
            board.layout = tryFlat and 'flat' or 'pointy'
            break
        end
    end
    board.first, board.step = first, step
    seen = seen or {}
    local function knotOf(id)
        local knot = board.knots[id]
        if not knot then
            local at = seen[id] or { 0, 0 }
            knot = { id = id, x = at[1], y = at[2], cells = {}, nbr = {}, nbrSet = {} }
            board.knots[id] = knot
            table.insert(board.knotList, knot)
        end
        return knot
    end
    local function link(a, b)
        if a == b then
            return
        end
        local ka, kb = knotOf(a), knotOf(b)
        if ka.nbrSet[b] then
            return
        end
        ka.nbrSet[b], kb.nbrSet[a] = true, true
        table.insert(ka.nbr, b)
        table.insert(kb.nbr, a)
        local edge = { a = a, b = b }
        table.insert(board.edges, edge)
        board.edgeOf[tostring(a) .. ':' .. tostring(b)] = edge
        board.edgeOf[tostring(b) .. ':' .. tostring(a)] = edge
    end
    for _, src in ipairs(raw.knots or {}) do
        local knot = knotOf(idOf(src.id))
        if tonumber(src.x) and tonumber(src.y) then
            knot.x, knot.y = tonumber(src.x), tonumber(src.y)
        end
        knot.lx, knot.ly = tonumber(src.lx), tonumber(src.ly)
        -- its bonus as the server worked it out: { { stat, value }, ... }
        if type(src.b) == 'table' and #src.b > 0 then
            knot.bonus = {}
            for _, entry in ipairs(src.b) do
                if type(entry) == 'table' and entry[1] and tonumber(entry[2]) then
                    table.insert(knot.bonus, { stat = entry[1], value = tonumber(entry[2]) })
                end
            end
        end
    end
    for _, cell in ipairs(board.cellList) do
        local ring = cell.knots
        for index, id in ipairs(ring) do
            table.insert(knotOf(id).cells, cell.id)
            link(id, ring[index % #ring + 1])
        end
    end
    for _, src in ipairs(raw.knots or {}) do
        for _, other in ipairs(src.n or {}) do
            link(idOf(src.id), idOf(other))
        end
    end
    -- neighbouring cells: the server's, or by axial direction
    for _, cell in ipairs(board.cellList) do
        for _, dir in ipairs(cell.given and {} or AXIAL_DIRS) do
            local other = board.byAxial[(cell.q + dir[1]) .. ',' .. (cell.r + dir[2])]
            if other then
                table.insert(cell.nbr, other)
            end
        end
    end
    for voc, id in pairs(raw.starts or {}) do
        board.starts[voc] = idOf(id)
    end
    -- the server's integer lattice (x2 in x, y / (sqrt(3) / 2) in y): the
    -- window draws on it, a whole number of pixels per lattice step
    local function lattice(item)
        if not item.lx or not item.ly then
            item.lx = math.floor(item.x * 2 + 0.5)
            item.ly = math.floor(item.y / (SQRT3 / 2) + 0.5)
        end
    end
    for _, knot in ipairs(board.knotList) do
        lattice(knot)
    end
    for _, cell in ipairs(board.cellList) do
        lattice(cell)
    end
    -- the board's extent, for the canvas
    local minX, minY, maxX, maxY = math.huge, math.huge, -math.huge, -math.huge
    for _, knot in ipairs(board.knotList) do
        minX, maxX = math.min(minX, knot.x), math.max(maxX, knot.x)
        minY, maxY = math.min(minY, knot.y), math.max(maxY, knot.y)
    end
    if minX == math.huge then
        minX, minY, maxX, maxY = 0, 0, 0, 0
    end
    board.minX, board.minY, board.maxX, board.maxY = minX, minY, maxX, maxY
    local minLx, minLy, maxLx, maxLy = math.huge, math.huge, -math.huge, -math.huge
    for _, knot in ipairs(board.knotList) do
        minLx, maxLx = math.min(minLx, knot.lx), math.max(maxLx, knot.lx)
        minLy, maxLy = math.min(minLy, knot.ly), math.max(maxLy, knot.ly)
    end
    if minLx == math.huge then
        minLx, minLy, maxLx, maxLy = 0, 0, 0, 0
    end
    board.minLx, board.minLy, board.maxLx, board.maxLy = minLx, minLy, maxLx, maxLy
    return board
end

-- ---------------------------------------------------------------- sets

function G.toSet(list)
    local set = {}
    for _, id in ipairs(list or {}) do
        set[idOf(id)] = true
    end
    return set
end

function G.toList(set)
    local list = {}
    for id in pairs(set) do
        table.insert(list, id)
    end
    table.sort(list, function(a, b)
        return tostring(a) < tostring(b)
    end)
    return list
end

function G.copy(set)
    local out = {}
    for id in pairs(set) do
        out[id] = true
    end
    return out
end

function G.count(set)
    local n = 0
    for _ in pairs(set) do
        n = n + 1
    end
    return n
end

-- points a set costs: every knot but the free first one
function G.cost(set, start)
    local n = G.count(set)
    if start ~= nil and set[start] then
        n = n - 1
    end
    return math.max(0, n)
end

-- ---------------------------------------------------------------- rules

-- how many knots of a cell's ring are tied
function G.ringCount(board, cell, set)
    local n = 0
    for _, id in ipairs(cell.knots) do
        if set[id] then
            n = n + 1
        end
    end
    return n
end

-- the cells a set awakens: { [cellId] = true }. Rule 1 for every cell; rule
-- 2 for the Grandes Mitos (kind 'grande'), whose six neighbours must be
-- awake too (a Grande Mito beside another waits for it: repeated until
-- nothing changes)
function G.awake(board, set)
    local awake = {}
    local grandes = {}
    for _, cell in ipairs(board.cellList) do
        if #cell.knots > 0 and G.ringCount(board, cell, set) == #cell.knots then
            if cell.kind == 'grande' then
                table.insert(grandes, cell)
            else
                awake[cell.id] = true
            end
        end
    end
    local changed = true
    while changed do
        changed = false
        for _, cell in ipairs(grandes) do
            -- (one on the rim, with fewer than six petals, never awakens)
            if not awake[cell.id] and #cell.nbr == 6 then
                local all = true
                for _, other in ipairs(cell.nbr) do
                    if not awake[other] then
                        all = false
                        break
                    end
                end
                if all then
                    awake[cell.id] = true
                    changed = true
                end
            end
        end
    end
    return awake
end

-- the awake cells that do nothing for a character of `voc`: { [id] = why }
-- 'inert' (no content), 'voc' (another vocation's), 'solo' (a Solitário
-- with an awake neighbour) - the server's R.working
function G.idle(board, awake, voc)
    local out = {}
    for id in pairs(awake) do
        local cell = board.cells[id]
        if cell.inert then
            out[id] = 'inert'
        elseif cell.voc and voc and cell.voc ~= voc then
            out[id] = 'voc'
        elseif cell.solitary then
            for _, other in ipairs(cell.nbr) do
                if awake[other] then
                    out[id] = 'solo'
                    break
                end
            end
        end
    end
    return out
end

-- a Grande Mito's petals: how many of its neighbours are awake, of how many
function G.petals(board, cell, awake)
    local n = 0
    for _, other in ipairs(cell.nbr) do
        if awake[other] then
            n = n + 1
        end
    end
    return n, #cell.nbr
end

-- the knots that can be tied now: untied, next to a tied one. With nothing
-- tied, the vocation's first knot
function G.tieable(board, set, start)
    local out = {}
    local any = false
    for id in pairs(set) do
        any = true
        local knot = board.knots[id]
        if knot then
            for _, other in ipairs(knot.nbr) do
                if not set[other] then
                    out[other] = true
                end
            end
        end
    end
    if not any and start ~= nil then
        out[start] = true
    end
    return out
end

-- the part of a set still joined to the first knot
function G.connected(board, set, start)
    local out = {}
    if start == nil or not set[start] then
        return out
    end
    local queue, head = { start }, 1
    out[start] = true
    while queue[head] do
        local knot = board.knots[queue[head]]
        head = head + 1
        for _, other in ipairs(knot and knot.nbr or {}) do
            if set[other] and not out[other] then
                out[other] = true
                table.insert(queue, other)
            end
        end
    end
    return out
end

-- a knot untied: it and whatever hung only from it (the first knot stays)
function G.untie(board, set, id, start)
    if id == start then
        return G.copy(set)
    end
    local rest = G.copy(set)
    rest[id] = nil
    return G.connected(board, rest, start)
end

-- the knots a cell still needs: its ring, and for a Grande Mito the rings of
-- its petals that are not awake yet
function G.missing(board, cellId, set)
    local cell = board.cells[cellId]
    local need = {}
    if not cell then
        return need
    end
    local cells = { cell }
    if cell.kind == 'grande' then
        local awake = G.awake(board, set)
        for _, other in ipairs(cell.nbr) do
            if not awake[other] then
                table.insert(cells, board.cells[other])
            end
        end
    end
    for _, each in ipairs(cells) do
        for _, id in ipairs(each.knots) do
            if not set[id] then
                need[id] = true
            end
        end
    end
    return need
end

-- the cheapest connected way to tie the knots of `need`, as the list of
-- knots to add in order. Greedy: from all that is tied, the nearest needed
-- knot by a shortest path through untied knots, again and again (a ring's own
-- knots then follow one by one). nil when nothing can reach them.
local function reach(board, set, need, start)
    local have = G.copy(set)
    if not next(have) then
        if start == nil then
            return nil
        end
        have[start] = true
    end
    local added = {}
    if start ~= nil and not set[start] then
        table.insert(added, start)
    end
    for id in pairs(have) do
        need[id] = nil
    end
    while next(need) do
        -- breadth first from everything held
        local from, queue, head = {}, {}, 1
        for id in pairs(have) do
            from[id] = false
            table.insert(queue, id)
        end
        local found
        while queue[head] and not found do
            local id = queue[head]
            head = head + 1
            local knot = board.knots[id]
            for _, other in ipairs(knot and knot.nbr or {}) do
                if from[other] == nil then
                    from[other] = id
                    if need[other] then
                        found = other
                        break
                    end
                    table.insert(queue, other)
                end
            end
        end
        if not found then
            return nil
        end
        local path, id = {}, found
        while id and not have[id] do
            table.insert(path, 1, id)
            id = from[id]
        end
        for _, step in ipairs(path) do
            have[step] = true
            need[step] = nil
            table.insert(added, step)
        end
    end
    return added
end

-- the way to a cell (all it needs, G.missing), and to a single knot
function G.pathTo(board, set, cellId, start)
    return reach(board, set, G.missing(board, cellId, set), start)
end

function G.wayTo(board, set, knotId, start)
    return reach(board, set, set[knotId] and {} or { [knotId] = true }, start)
end

-- a bonus turned off: the set without the points only it was using, or nil
-- when others use every point of its ring. The other bonuses stay on, all
-- still joined to the first knot (but a Grande Mito that loses a petal). A
-- Grande Mito goes with its petals, but one that another Grande Mito needs.
function G.turnOff(board, set, cellId, start)
    local awake = G.awake(board, set)
    local cell = board.cells[cellId]
    if not cell or not awake[cellId] then
        return nil
    end
    local function neededByAnother(petalId)
        for _, other in ipairs(board.cells[petalId].nbr) do
            if other ~= cellId and awake[other] and board.cells[other].kind == 'grande' then
                return true
            end
        end
        return false
    end
    local off = { [cellId] = true }
    if cell.kind == 'grande' then
        for _, petalId in ipairs(cell.nbr) do
            if board.cells[petalId].kind ~= 'grande' and not neededByAnother(petalId) then
                off[petalId] = true
            end
        end
    end
    -- what must stay: the first knot and the ring of every other bonus on
    local held = {}
    if start ~= nil then
        held[start] = true
    end
    for id in pairs(awake) do
        if not off[id] then
            for _, knotId in ipairs(board.cells[id].knots) do
                held[knotId] = true
            end
        end
    end
    local free, listed = {}, {}
    for id in pairs(off) do
        for _, knotId in ipairs(board.cells[id].knots) do
            if not held[knotId] and not listed[knotId] then
                listed[knotId] = true
                table.insert(free, knotId)
            end
        end
    end
    -- one point out, then all that can follow it, outward: a point goes when
    -- the rest stays in one piece without it
    local total = G.count(set)
    local function from(first)
        local rest, size = G.copy(set), total
        local gone, head = {}, 1
        local function take(id)
            if not rest[id] or held[id] then
                return
            end
            rest[id] = nil
            if G.count(G.connected(board, rest, start)) == size - 1 then
                size = size - 1
                table.insert(gone, id)
            else
                rest[id] = true
            end
        end
        take(first)
        while gone[head] do
            for _, id in ipairs(board.knots[gone[head]].nbr) do
                take(id)
            end
            head = head + 1
        end
        return rest, size
    end
    -- (a ring opens on either side of what hangs from it: the side that gives
    -- the most points back)
    local best, least = nil, total
    for _, id in ipairs(free) do
        local rest, size = from(id)
        if size < least then
            best, least = rest, size
        end
    end
    if not best or G.awake(board, best)[cellId] then
        return nil
    end
    return best
end

-- what a knot gives: a third of the tema of each cell it touches, summed by
-- stat: { { stat, value }, ... } in a stable order
function G.knotBonus(board, id)
    local knot = board.knots[id]
    if knot and knot.bonus then
        return knot.bonus
    end
    local sums, order = {}, {}
    for _, cellId in ipairs(knot and knot.cells or {}) do
        local cell = board.cells[cellId]
        local tema = cell and cell.tema
        if type(tema) == 'table' and tema.stat and tonumber(tema.value) then
            if not sums[tema.stat] then
                sums[tema.stat] = 0
                table.insert(order, tema.stat)
            end
            sums[tema.stat] = sums[tema.stat] + tonumber(tema.value) / 3
        end
    end
    local out = {}
    for _, stat in ipairs(order) do
        table.insert(out, { stat = stat, value = sums[stat] })
    end
    return out
end

-- the cell under a point of the board (units of the cell radius), or nil:
-- the nearest centre, within a radius (a hexagon is the set of points
-- nearest its centre; no axial convention needed)
function G.cellAt(board, x, y)
    local best, bestD = nil, 1.0001
    for _, cell in ipairs(board.cellList) do
        local dx, dy = cell.x - x, cell.y - y
        if dx > -1.01 and dx < 1.01 and dy > -1.01 and dy < 1.01 then
            local d = dx * dx + dy * dy
            if d < bestD then
                best, bestD = cell.id, d
            end
        end
    end
    return best
end

-- the knot nearest a point within `radius` units, or nil
function G.knotAt(board, x, y, radius)
    local best, bestD = nil, radius * radius
    local cellId = G.cellAt(board, x, y)
    local candidates = {}
    if cellId then
        local cell = board.cells[cellId]
        for _, id in ipairs(cell.knots) do
            table.insert(candidates, id)
        end
        for _, other in ipairs(cell.nbr) do
            for _, id in ipairs(board.cells[other].knots) do
                table.insert(candidates, id)
            end
        end
    else
        for _, knot in ipairs(board.knotList) do
            table.insert(candidates, knot.id)
        end
    end
    for _, id in ipairs(candidates) do
        local knot = board.knots[id]
        local dx, dy = knot.x - x, knot.y - y
        local d = dx * dx + dy * dy
        if d <= bestD then
            best, bestD = id, d
        end
    end
    return best
end

-- the distance in cells between two cells
function G.cellDistance(a, b)
    local dq, dr = a.q - b.q, a.r - b.r
    return (math.abs(dq) + math.abs(dr) + math.abs(dq + dr)) / 2
end

return G
