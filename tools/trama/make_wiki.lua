-- Writes modules/game_wiki/trama_data.lua: what the wiki's Trama page shows,
-- from the server's own files, so it never goes out of date (run it again
-- after any balance patch, beside make_icons.lua):
--   lua5.1 tools/trama/make_wiki.lua <server working copy>
-- Per sector (and the fronteiras, the Coração): every cell with content, its
-- slot, kind, name, text and cost in PT and EN; the points by level (the
-- rules' table) and the twelve Feitos.

local server = arg[1] or '/home/user/brevesotserv'
local DP = server .. '/data-otservbr-global/scripts/trama/'

TramaCells = {}
for _, f in ipairs({ 'knight', 'paladin', 'druid', 'sorcerer', 'fortuna', 'monk', 'coracao', 'fronteiras' }) do
    dofile(DP .. 'cells/' .. f .. '.lua')
end
Trama = {}
dofile(DP .. '01_rules.lua')
local points = Trama.config.points

-- the Feitos, read from 03_deeds.lua's lines (the file needs the engine)
local deeds = {}
do
    local f = io.open(DP .. '03_deeds.lua', 'rb')
    local text = f:read('*a')
    f:close()
    for pt, en, tpt, ten in text:gmatch('name = { "([^"]+)", "([^"]+)" }, text = { "([^"]+)", "([^"]+)" }') do
        table.insert(deeds, { pt, en, tpt, ten })
    end
end

local function q(s)
    return string.format('%q', tostring(s or ''))
end
local function pair(t)
    if type(t) ~= 'table' then
        return 'nil'
    end
    return '{ ' .. q(t[1]) .. ', ' .. q(t[2] or t[1]) .. ' }'
end

local ORDER = { 'knight', 'paladin', 'druid', 'sorcerer', 'monk', 'fortuna', 'coracao' }
local fronteiras = {}
for sector in pairs(TramaCells) do
    if sector:find('^fronteira') then
        table.insert(fronteiras, sector)
    end
end
table.sort(fronteiras)

local RANK = { G = 1, H = 1, J = 2, M = 3, F = 3, C = 4 }
local function slots(sector)
    local list = {}
    for slot, def in pairs(TramaCells[sector] or {}) do
        if type(def) == 'table' and def.name then
            table.insert(list, slot)
        end
    end
    table.sort(list, function(a, b)
        local ra, rb = RANK[a:sub(1, 1)] or 9, RANK[b:sub(1, 1)] or 9
        if a == 'H0' then ra = 0 end
        if b == 'H0' then rb = 0 end
        if ra ~= rb then
            return ra < rb
        end
        return (tonumber(a:sub(2)) or 0) < (tonumber(b:sub(2)) or 0)
    end)
    return list
end

local out = {}
local function w(s)
    out[#out + 1] = s
end
w('-- The Opus (A Trama) for the wiki (modules/game_wiki/systems.lua, the page "Opus").')
w('-- Made by tools/trama/make_wiki.lua from the server\'s cells: do not edit,')
w('-- run the tool again after a change of the cells.')
w('')
w('WIKI_TRAMA = {')
w('    points = {')
for _, p in ipairs(points) do
    if p[2] > 0 then
        w(string.format('        { %d, %d },', p[1], p[2]))
    end
end
w('    },')
w('    deeds = {')
for _, d in ipairs(deeds) do
    w(string.format('        { %s, %s, %s, %s },', q(d[1]), q(d[2]), q(d[3]), q(d[4])))
end
w('    },')
w('    sectors = {')
local function sector(key, label)
    w(string.format('        { key = %s, label = %s, cells = {', q(key), label))
    for _, slot in ipairs(slots(key)) do
        local def = TramaCells[key][slot]
        local kind = (slot:match('^G') or slot == 'H0') and 'grande' or (slot == 'J1' and 'jurado') or (slot:match('^C') and 'campo') or 'mito'
        w(string.format('            { slot = %s, kind = %s, name = %s, text = %s, cost = %s, voc = %s },', q(slot), q(kind), pair(def.name), pair(def.text), pair(def.cost), def.voc and q(def.voc) or 'nil'))
    end
    w('        } },')
end
local LABEL = {
    knight = '{ "Knight", "Knight" }', paladin = '{ "Paladin", "Paladin" }', druid = '{ "Druid", "Druid" }',
    sorcerer = '{ "Sorcerer", "Sorcerer" }', monk = '{ "Monk", "Monk" }', fortuna = '{ "Fortuna", "Fortuna" }',
    coracao = '{ "Coração", "Heart" }',
}
for _, key in ipairs(ORDER) do
    sector(key, LABEL[key])
end
for _, key in ipairs(fronteiras) do
    local a, b = key:match('fronteira:(%w+)%-(%w+)')
    local function cap(s) return s:sub(1, 1):upper() .. s:sub(2) end
    sector(key, string.format('{ "Fronteira %s|%s", "Border %s|%s" }', cap(a), cap(b), cap(a), cap(b)))
end
w('    },')
w('}')
local f = io.open('modules/game_wiki/trama_data.lua', 'wb')
f:write(table.concat(out, '\n') .. '\n')
f:close()
local n = 0
for _, line in ipairs(out) do
    if line:find('slot = ') then n = n + 1 end
end
print(string.format('trama_data.lua: %d cells, %d Feitos, %d level marks', n, #deeds, #points))
