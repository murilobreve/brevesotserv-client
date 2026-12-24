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

local board = G.build(G.fromProtocol(F.board()))

-- the plan's geometry: 127 cells, 294 knots, every cell six knots, edges
-- of a hex patch of radius 6 (9n^2+15n+6 = 420)
check(#board.cellList == 127, 'cells: ' .. #board.cellList)
check(#board.knotList == 294, 'knots: ' .. #board.knotList)
check(#board.edges == 420, 'edges: ' .. #board.edges)
check(board.layout == 'flat', 'layout ' .. tostring(board.layout))
for _, knot in ipairs(board.knotList) do
    check(#knot.nbr >= 2 and #knot.nbr <= 3, 'knot neighbours ' .. #knot.nbr)
    check(#knot.cells >= 1 and #knot.cells <= 3, 'knot cells')
end
local inner = 0
for _, cell in ipairs(board.cellList) do
    if #cell.nbr == 6 then inner = inner + 1 end
end
check(inner == 91, 'inner cells ' .. inner)

-- the server's lattice is the geometry: a knot is one radius from the
-- centre of each cell it touches, neighbours one radius apart
for _, cell in ipairs(board.cellList) do
    for _, id in ipairs(cell.knots) do
        local k = board.knots[id]
        check(math.abs(math.sqrt((k.x - cell.x) ^ 2 + (k.y - cell.y) ^ 2) - 1) < 1e-6, 'knot on its cell')
    end
end
for _, edge in ipairs(board.edges) do
    local a, b = board.knots[edge.a], board.knots[edge.b]
    check(math.abs(math.sqrt((a.x - b.x) ^ 2 + (a.y - b.y) ^ 2) - 1) < 1e-6, 'edge of one radius')
end

-- with no positions from the server, the corner convention is found
-- whatever the order of a cell's knots (reversed and turned lists)
local bare = G.fromProtocol(F.board())
for _, cell in ipairs(bare.cells) do
    cell.px, cell.py = nil, nil
    local k = cell.knots
    cell.knots = { k[3], k[2], k[1], k[6], k[5], k[4] }
end
for _, knot in ipairs(bare.knots) do
    knot.x, knot.y = nil, nil
end
local board2 = G.build(bare)
check(board2.layout == 'flat', 'flat found')
for _, knot in ipairs(board.knotList) do
    local other = board2.knots[knot.id]
    check(math.abs(other.x - knot.x) < 1e-6 and math.abs(other.y - knot.y) < 1e-6, 'convention: knot ' .. knot.id)
end

-- the board split in parts and joined gives the same cells
local parts = F.parts(3)
local joined = {}
for _, part in ipairs(parts) do
    for _, cell in ipairs(part.cells) do table.insert(joined, cell.id) end
end
check(#joined == 127 and parts[1].knots and not parts[2].knots, 'parts')
-- a board with no content: every cell inert, nothing named
local inert = G.build(G.fromProtocol(F.board(true)))
for _, cell in ipairs(inert.cellList) do
    check(cell.inert and cell.name == nil, 'inert cell')
end

-- hit testing: every cell's centre finds that cell, every knot itself
for _, cell in ipairs(board.cellList) do
    check(G.cellAt(board, cell.x, cell.y) == cell.id, 'cellAt ' .. cell.id)
end
for _, knot in ipairs(board.knotList) do
    check(G.knotAt(board, knot.x + 0.05, knot.y - 0.05, 0.3) == knot.id, 'knotAt ' .. knot.id)
end
check(G.cellAt(board, 40, 40) == nil, 'outside the board')
-- a point inside a cell near its corner still finds it
for _, cell in ipairs(board.cellList) do
    local k = board.knots[cell.knots[1]]
    check(G.cellAt(board, cell.x + (k.x - cell.x) * 0.8, cell.y + (k.y - cell.y) * 0.8) == cell.id, 'near a corner')
end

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

-- one click: a point's way, a bonus on, the same click off. Two thousand
-- random boards: the way is made of points beside tied ones and turns the
-- bonus on; turned off, it is off, every other bonus is still on (a Grande
-- Mito may lose a petal), all in one piece, and no point is left hanging
do
    math.randomseed(20261224)
    local cells = board.cellList
    local voices = {}
    for voc in pairs(board.starts) do voices[#voices + 1] = voc end
    table.sort(voices)
    local turned, refused, back, kept = 0, 0, 0, 0
    for round = 1, 2000 do
        local first = board.starts[voices[math.random(#voices)]]
        local set = { [first] = true }
        local cost = 0
        for _ = 1, math.random(0, 5) do
            local cell = cells[math.random(#cells)]
            if cell.kind ~= 'grande' or #cell.nbr == 6 then
                local way = G.pathTo(board, set, cell.id, first)
                for _, id in ipairs(way) do set[id] = true end
                cost = cost + #way
            end
        end
        check(G.cost(set, first) == cost, 'each point of a way is a new one')
        for _ = 1, math.random(0, 6) do -- single points too
            local near = G.toList(G.tieable(board, set, first))
            set[near[math.random(#near)]] = true
        end
        local knots = board.knotList
        local far = knots[math.random(#knots)].id
        local step = G.wayTo(board, set, far, first)
        check((#step == 0) == (set[far] == true) and (set[far] or step[#step] == far), 'the way to a point ends on it')
        local before = G.awake(board, set)
        local cell = cells[math.random(#cells)]
        if (cell.kind ~= 'grande' or #cell.nbr == 6) and not before[cell.id] then
            local on = G.copy(set)
            for _, id in ipairs(G.pathTo(board, set, cell.id, first)) do
                check(G.tieable(board, on, first)[id], 'each step beside a tied point')
                on[id] = true
            end
            local awakeOn = G.awake(board, on)
            check(awakeOn[cell.id], 'one click turns it on')
            local off = G.turnOff(board, on, cell.id, first)
            if off then
                turned = turned + 1
                local now = G.awake(board, off)
                check(not now[cell.id], 'the same click turns it off')
                check(G.count(G.connected(board, off, first)) == G.count(off) and off[first], 'one piece, with the first point')
                local lost = {}
                for id in pairs(awakeOn) do
                    if not now[id] then lost[#lost + 1] = id end
                end
                for _, id in ipairs(lost) do
                    local other = board.cells[id]
                    local petal, great = false, other.kind == 'grande'
                    for _, n in ipairs(other.nbr) do
                        petal = petal or n == cell.id
                    end
                    check(id == cell.id or great or (cell.kind == 'grande' and petal), 'another bonus went: ' .. id)
                end
                for id in pairs(off) do check(on[id], 'nothing new') end
                -- (a way that also closed another ring leaves that bonus on)
                local more = false
                for id in pairs(now) do more = more or not before[id] end
                if G.count(off) <= G.count(set) then
                    back = back + 1
                elseif not more then
                    -- (a way that joined two loose branches: part of a loop now)
                    kept = kept + 1
                end
            else
                refused = refused + 1
            end
        end
    end
    check(turned > 1000 and refused < 50 and kept < turned * 0.03, string.format('%d turned off, %d refused, %d kept points', turned, refused, kept))
    print(string.format('one click: %d turned on and off, %d gave every point back, %d had closed another bonus on the way, %d joined a loop', turned, back, turned - back - kept, kept))
end

-- a knot's bonus: a third of each cell's tema
local k = board.knots[ring[2]]
local bonus = G.knotBonus(board, ring[2])
local total = 0
for _, b in ipairs(bonus) do total = total + b.value end
local expect = 0
for _, cellId in ipairs(k.cells) do expect = expect + board.cells[cellId].tema.value / 3 end
check(math.abs(total - expect) < 0.02, 'knot bonus ' .. total .. ' ' .. expect)

-- every corner has its first knot on the board's edge
for voc, id in pairs(board.starts) do
    check(board.knots[id] and #board.knots[id].cells == 1, 'start of ' .. voc .. ' on a corner')
end
check(G.count(G.toSet({ board.starts.knight, board.starts.paladin, board.starts.druid, board.starts.sorcerer, board.starts.fortuna, board.starts.monk })) == 6, 'six corners')

-- the server's knot bonus is used as sent
local sent = board.knots[ring[2]].bonus
check(sent and #sent >= 1, 'knot bonus from the server')

-- the eighteen tags: Latin-1 (as the server sends), UTF-8 and plain all
-- find their icon; an unknown tag draws a neutral dot, never an error
dofile('modules/game_trama/board.lua')
local B = TramaBoard
check(#B.TAG_ORDER == 18, 'eighteen tags')
check(B.tagKey('a\231o') == 'aco' and B.tagKey('a\195\167o') == 'aco' and B.tagKey('aco') == 'aco', 'aço')
check(B.tagKey('\225rea') == 'area' and B.tagKey('\195\161rea') == 'area', 'área')
check(B.tagKey('nada') == nil and B.tagIcon('nada'):find('tag_dot$'), 'unknown tag: a dot')
check(B.tagIcon('') == nil and B.tagIcon(nil) == nil, 'no tag: no icon')
for _, key in ipairs(B.TAG_ORDER) do
    local f = io.open('modules/game_trama/images/tag_' .. key .. '.png', 'rb')
    check(f, 'icon of ' .. key)
    f:close()
end

print('ok')
