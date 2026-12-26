-- Every bonus of the Opus has its scheme (modules/game_trama/schemes.lua), and
-- every number of its sentence is on its card. Run from the repository root,
-- with the server's folder (the texts live there):
--
--     luajit tools/trama/schemes_test.lua ../brevesotserv          (checks)
--     luajit tools/trama/schemes_test.lua ../brevesotserv --write  (scheme_sums.lua,
--         after reading that each card still says what its sentence says)
--     luajit tools/trama/schemes_test.lua ../brevesotserv --show [sector]

local server = arg[1] or '../brevesotserv'
local mode, only = arg[2], arg[3]
local MOD = 'modules/game_trama/'

TramaScene = setmetatable({}, { __index = function() return function() end end })
dofile(MOD .. 'scheme.lua')
dofile(MOD .. 'schemes.lua')
pcall(dofile, MOD .. 'scheme_sums.lua')
TramaSchemeSums = TramaSchemeSums or {}

TramaCells = {}
local cells = server .. '/data-otservbr-global/scripts/trama/cells/'
for _, name in ipairs({ 'knight', 'paladin', 'druid', 'sorcerer', 'fortuna', 'monk', 'coracao', 'fronteiras' }) do
    dofile(cells .. name .. '.lua')
end

local bad, count, sums = 0, 0, {}
local function fail(key, what)
    bad = bad + 1
    print('FAIL ' .. key .. ': ' .. what)
end

local keys = {}
for sector, slots in pairs(TramaCells) do
    for slot, cell in pairs(slots) do
        if type(cell) == 'table' and cell.text then
            table.insert(keys, { sector .. '/' .. slot, cell })
        end
    end
end
table.sort(keys, function(a, b) return a[1] < b[1] end)

-- the faces of the die a bonus rolls, wherever its actions keep them
local function facesOf(node, depth)
    depth = depth or 0
    if type(node) ~= 'table' or depth > 8 then
        return nil
    end
    if type(node.faces) == 'table' then
        return node.faces
    end
    for _, each in pairs(node) do
        local found = facesOf(each, depth + 1)
        if found then
            return found
        end
    end
end

-- does the cell hold a table with all these fields?
local function holds(node, want, depth)
    if type(node) ~= 'table' or depth > 8 then
        return false
    end
    local all = true
    for field, value in pairs(want) do
        all = all and node[field] == value
    end
    if all then
        return true
    end
    for _, each in pairs(node) do
        if holds(each, want, depth + 1) then
            return true
        end
    end
    return false
end

local files = {}
local function source(name)
    if not files[name] then
        local file = assert(io.open(server .. '/data-otservbr-global/scripts/' .. name))
        files[name] = file:read('*a'):gsub('\r', '')
        file:close()
    end
    return files[name]
end

local seen = {}
for _, entry in ipairs(keys) do
    local key, cell = entry[1], entry[2]
    local scheme = TramaSchemes[key]
    local text, cost = cell.text[1], cell.cost and cell.cost[1] or ''
    count = count + 1
    seen[key] = true
    if not scheme then
        fail(key, 'no scheme: ' .. text)
    else
        local sum = TramaScheme.sum(text, cost)
        sums[key] = sum
        -- every number of the sentence is on the card (or named in `uses`:
        -- said by the play or by the card's other words)
        local used = {}
        local function look(value)
            if type(value) == 'string' then
                for kind, index in value:gmatch('([%$#])(%d+)') do
                    used[kind .. index] = true
                end
            elseif type(value) == 'table' then
                for _, each in pairs(value) do
                    look(each)
                end
            end
        end
        for index = 1, table.maxn(scheme) do
            look(scheme[index])
        end
        look(scheme.cost)
        for index, value in pairs(scheme.uses or {}) do
            used['$' .. index] = true
            if TramaScheme.numbers(text)[index] ~= value then
                fail(key, 'number $' .. index .. ' is no longer ' .. value .. ': ' .. text)
            end
        end
        for index, value in pairs(scheme.usesCost or {}) do
            used['#' .. index] = true
            if TramaScheme.numbers(cost)[index] ~= value then
                fail(key, 'cost number #' .. index .. ' is no longer ' .. value .. ': ' .. cost)
            end
        end
        -- the numbers its sentence does not have (a taught spell's, a slow's):
        -- still what the server's code says
        for _, fact in ipairs(scheme.facts or {}) do
            if fact.cell then
                if not holds(cell, fact.cell, 0) then
                    fail(key, 'its cell no longer has that ' .. tostring(fact.cell.status))
                end
            elseif not source(fact[1]):find(fact[2], 1, true) then
                fail(key, fact[1] .. ' no longer says ' .. fact[2])
            end
        end
        if (key:match('^%l+/[GJ]') ~= nil) ~= (scheme.gist ~= nil) then
            fail(key, 'a big bonus has its one sentence, and only it')
        end
        for _, gist in ipairs(scheme.gist or {}) do
            local said = TramaScheme.fill(gist, TramaScheme.numbers(text), {})
            local marks = select(2, said:gsub('%*', ''))
            if said:find('%?') or marks ~= 2 and marks ~= 4 then
                fail(key, 'its sentence has one number or two, each between two *: ' .. said)
            end
        end
        -- the omens' table against the server's faces, in the same order
        local faces = scheme.omens and facesOf(cell)
        for _, omen in ipairs(scheme.omens or {}) do
            local face = faces and faces[tonumber(omen[1]:match('%d'))]
            if not face then
                fail(key, 'no face for the omen ' .. omen[5])
            end
            for _, act in ipairs(face and (face.actions or { face }) or {}) do
                local n = tostring(math.abs(tonumber(act.pct or act.value) or 0))
                if not (omen[2] .. omen[3]):find(n .. '%', 1, true) or not (omen[2] .. omen[4]):find(n .. '%', 1, true) then
                    fail(key, 'the omen ' .. omen[5] .. ' does not say ' .. n .. '%')
                end
            end
        end
        for i, n in ipairs(TramaScheme.numbers(text)) do
            if not used['$' .. i] then
                fail(key, 'number $' .. i .. ' = ' .. n .. ' is not on the card: ' .. text)
            end
        end
        for i, n in ipairs(TramaScheme.numbers(cost)) do
            if not used['#' .. i] then
                fail(key, 'cost number #' .. i .. ' = ' .. n .. ' is not on the card: ' .. cost)
            end
        end
        if cost ~= '' and not scheme.cost then
            fail(key, 'its cost is not on the card: ' .. cost)
        end
        for _, english in ipairs({ false, true }) do
            for _, block in ipairs(TramaScheme.blocks(scheme, text, cost, english)) do
                local function check(words)
                    if words and words:find('%?') then
                        fail(key, 'asks for a number the text does not have: ' .. words)
                    end
                end
                check(block.when and block.when.text)
                check(block.when and block.when.wait)
                for _, line in ipairs(block) do
                    check(line.value)
                    check(line.text)
                end
            end
        end
        if mode ~= '--write' and mode ~= '--show' and TramaSchemeSums[key] ~= sum then
            fail(key, 'the words of its text changed: read the card against it, then --write')
        end
        if mode == '--show' and (not only or key:find(only, 1, true)) then
            print('\n== ' .. key .. '  ' .. cell.name[1])
            print('   ' .. text .. (cost ~= '' and ('\n   CUSTO ' .. cost) or ''))
            for _, english in ipairs({ false, true }) do
                for _, block in ipairs(TramaScheme.blocks(scheme, text, cost, english)) do
                    local line = (english and 'EN ' or 'PT ') .. (block.bad and '(-) ' or '')
                    if block.when then
                        line = line .. '[' .. block.when.icon .. '] ' .. block.when.text .. (block.when.wait and (' <' .. block.when.wait .. '>') or '') .. ' => '
                    end
                    for i, each in ipairs(block) do
                        line = line .. (i > 1 and ' ; ' or '') .. '*' .. each.value .. '* ' .. each.text
                    end
                    print('   ' .. line)
                end
            end
        end
    end
end
for key in pairs(TramaSchemes) do
    if not seen[key] then
        fail(key, 'a scheme of no bonus')
    end
end

if mode == '--write' and bad == 0 then
    local out = { '-- Made by tools/trama/schemes_test.lua --write: the sum of the words (numbers', '-- out) of each bonus\'s text and cost when its scheme was last read against', '-- them. A bonus whose text says other words shows the sentence.', '', 'TramaSchemeSums = {' }
    for _, entry in ipairs(keys) do
        table.insert(out, string.format("    ['%s'] = '%s',", entry[1], sums[entry[1]]))
    end
    table.insert(out, '}\n')
    local file = assert(io.open(MOD .. 'scheme_sums.lua', 'w'))
    file:write(table.concat(out, '\n'))
    file:close()
end
print(bad == 0 and ('ok ' .. count .. ' bonuses') or (bad .. ' wrong of ' .. count))
os.exit(bad == 0 and 0 or 1)
