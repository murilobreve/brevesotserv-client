-- The Trama window's rules (modules/game_trama/geom.lua) on a whole board
-- (fixture.lua). From the repository root:  luajit tools/trama/rules_test.lua
-- (or lua5.1). Ends with "ok"; any broken rule stops it with an error.

dofile('modules/game_trama/geom.lua')
local F = dofile('tools/trama/fixture.lua')
local G = TramaGeom

local function check(cond, text)
    if not cond then
        error(text, 2)
    end
end

local raw = F.board()
local board = G.build(raw)

-- the plan's geometry: 127 cells, 294 knots, every cell six knots, edges
-- of a hex patch of radius 6 (9n^2+15n+6 = 420)
check(#board.cellList == 127, 'cells: ' .. #board.cellList)
check(#board.knotList == 294, 'knots: ' .. #board.knotList)
check(#board.edges == 420, 'edges: ' .. #board.edges)
check(board.layout == 'pointy', 'layout ' .. tostring(board.layout))
for _, knot in ipairs(board.knotList) do
    check(#knot.nbr >= 2 and #knot.nbr <= 3, 'knot neighbours ' .. #knot.nbr)
    check(#knot.cells >= 1 and #knot.cells <= 3, 'knot cells')
end
local inner = 0
for _, cell in ipairs(board.cellList) do
    if #cell.nbr == 6 then inner = inner + 1 end
end
check(inner == 91, 'inner cells ' .. inner)

-- the convention is found whatever the order of a cell's knots: reversed
-- and turned lists give the same knot positions
local turned = F.board()
for _, cell in ipairs(turned.cells) do
    local k = cell.knots
    cell.knots = { k[3], k[2], k[1], k[6], k[5], k[4] }
end
local board2 = G.build(turned)
for _, knot in ipairs(board.knotList) do
    local other = board2.knots[knot.id]
    check(math.abs(other.x - knot.x) < 1e-6 and math.abs(other.y - knot.y) < 1e-6, 'convention: knot ' .. knot.id)
end

-- hit testing: every cell's centre finds that cell, every knot itself
for _, cell in ipairs(board.cellList) do
    check(G.cellAt(board, cell.x, cell.y) == cell.id, 'cellAt ' .. cell.id)
end
for _, knot in ipairs(board.knotList) do
    check(G.knotAt(board, knot.x + 0.05, knot.y - 0.05, 0.3) == knot.id, 'knotAt ' .. knot.id)
end
check(G.cellAt(board, 40, 40) == nil, 'outside the board')

-- rule 1: the corner Mito awakens with its six knots, not with five
local ring, corner = F.cornerRing('paladin')
local start = board.starts.paladin
check(ring[1] == start, 'first knot on the corner cell')
local set = G.toSet({ ring[1], ring[2], ring[3] })
check(not G.awake(board, set)[corner.id], 'three knots: asleep')
check(G.ringCount(board, board.cells[corner.id], set) == 3, 'ring 3/6')
check(G.cost(set, start) == 2, 'the first knot is free')
local tie = G.tieable(board, set, start)
check(tie[ring[4]] and tie[ring[6]] and not tie[ring[5]], 'tieable: next to a tied knot only')
set[ring[4]], set[ring[5]] = true, true
check(not G.awake(board, set)[corner.id], 'five knots: asleep')
set[ring[6]] = true
check(G.awake(board, set)[corner.id], 'six knots: awake')

-- nothing tied: only the first knot can be tied
local empty = G.tieable(board, {}, start)
check(empty[start] and G.count(empty) == 1, 'empty board: the first knot')

-- untie: a knot in the middle of a line takes what hung from it; the first
-- knot never goes
local line = G.toSet({ ring[1], ring[2], ring[3], ring[4] })
local cut = G.untie(board, line, ring[2], start)
check(cut[ring[1]] and not cut[ring[2]] and not cut[ring[3]] and not cut[ring[4]], 'untie cuts the branch')
check(G.untie(board, line, start, start)[start], 'the first knot stays')

-- rule 2: a Grande Mito needs its ring AND its six petals
local grande
for _, cell in ipairs(board.cellList) do
    if cell.kind == 'grande' and cell.sector == 'paladin' then grande = cell break end
end
check(grande and #grande.nbr == 6, 'a paladin Grande Mito with six petals')
local flower = {}
for _, id in ipairs(grande.knots) do flower[id] = true end
check(not G.awake(board, flower)[grande.id], 'ring alone: asleep')
for _, other in ipairs(grande.nbr) do
    for _, id in ipairs(board.cells[other].knots) do flower[id] = true end
end
local awake = G.awake(board, flower)
check(awake[grande.id], 'ring and petals: awake')
check(G.count(flower) == 24, 'a lone flower is 24 knots: ' .. G.count(flower))
check(select(1, G.petals(board, grande, awake)) == 6, 'six petals')

-- the cheapest way: from the half-tied ring, the corner Mito costs 3
local half = G.toSet({ ring[1], ring[2], ring[3] })
local path = G.pathTo(board, half, corner.id, start)
check(path and #path == 3, 'path to the corner Mito: ' .. (path and #path or -1))
-- and the path is connected and, tied, awakens the cell
local after = G.copy(half)
for _, id in ipairs(path) do
    check(G.tieable(board, after, start)[id], 'each step next to a tied knot')
    after[id] = true
end
check(G.awake(board, after)[corner.id], 'the path awakens it')
-- a Grande Mito's path brings its petals
local gpath = G.pathTo(board, after, grande.id, start)
local gset = G.copy(after)
for _, id in ipairs(gpath) do gset[id] = true end
check(G.awake(board, gset)[grande.id], 'the path to a Grande Mito awakens it')
check(G.count(G.connected(board, gset, start)) == G.count(gset), 'one piece')

-- a knot's bonus: a third of each cell's tema
local k = board.knots[ring[2]]
local bonus = G.knotBonus(board, ring[2])
local total = 0
for _, b in ipairs(bonus) do total = total + b.value end
local expect = 0
for _, cellId in ipairs(k.cells) do expect = expect + board.cells[cellId].tema.value / 3 end
check(math.abs(total - expect) < 1e-9, 'knot bonus')

-- every vocation has its first knot on the board's edge
for voc, id in pairs(board.starts) do
    check(board.knots[id] and #board.knots[id].cells == 1, 'start of ' .. voc .. ' on a corner')
end

print('ok')
