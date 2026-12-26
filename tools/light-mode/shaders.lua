-- The shaders colours.js measures, with their whole source, as JSON: read from
-- modules/game_shaders itself, by running its registration with the engine's
-- functions put aside.
-- luajit shaders.lua <client folder>
local root = arg[1] .. '/modules/'
local folder = root .. 'game_shaders/'
local wanted = {}

local function read(path)
    local file = io.open(path, 'rb')
    local text = file and file:read('*a')
    if file then
        file:close()
    end
    return text
end

local made = {}
g_shaders = setmetatable({
    createFragmentShader = function(name, path)
        made[#made + 1] = { name = name, code = read(folder .. path) }
    end,
    createFragmentShaderFromCode = function(name, code)
        made[#made + 1] = { name = name, code = code }
    end,
}, { __index = function() return function() end end })
g_resources = { fileExists = function(path) return read(path) ~= nil end, readFileContents = read }
g_logger = { error = error }
g_window = {}
function resolvepath(path)
    return path and folder .. path
end
Controller = { new = function() return {} end }
Keybind = setmetatable({}, { __index = function() return function() end end })
KEY_DOWN = 0
dofile(root .. 'gamelib/uniqueitems.lua')
SOFT_COLORS = {}
dofile(folder .. 'shaders.lua')
ShaderController:onInit()

local base = {}
for _, look in ipairs(UniqueItems.list) do
    base[UniqueItems.shader(look.key)] = look.base
end
for _, one in ipairs(made) do
    local name, code = one.name, one.code
    if base[name] then
        wanted[#wanted + 1] = { name = name, code = code, kind = 'items', item = base[name] }
    elseif code:find('#define ICON 1', 1, true) then
        -- (many names are the same drawing: by grade and theme, as shaders.lua looks for it)
        local grade, theme = code:match('#define GRADE (%d+)'), code:match('#define THEME (%d+)')
        wanted[#wanted + 1] = { name = 'Grade ' .. grade .. ' ' .. (tonumber(grade) >= 4 and theme or 0), code = code, kind = 'items' }
    elseif name:find('^Rarity %- ') or name == 'Hunt - Strong' or name == 'Outfit - cyclopedia-black' then
        wanted[#wanted + 1] = { name = name, code = code, kind = 'monsters' }
    end
end

table.sort(wanted, function(a, b) return a.name < b.name end)
local parts = {}
local function text(value)
    return '"' .. value:gsub('[%c"\\]', function(c) return string.format('\\u%04x', c:byte()) end) .. '"'
end
for _, one in ipairs(wanted) do
    parts[#parts + 1] = string.format('{"name":%s,"kind":%s,"item":%s,"code":%s}', text(one.name), text(one.kind), one.item or 'null', text(one.code))
end
print('[' .. table.concat(parts, ',\n') .. ']')
