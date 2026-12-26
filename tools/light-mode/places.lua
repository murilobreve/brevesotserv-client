-- What stills.js draws: the places of modules/game_shaders with their shader, as JSON.
-- luajit places.lua <client folder>
local root = arg[1] .. '/modules/game_shaders/'
modules = {} -- (horizon.lua looks for the hour's events: none here)
dofile(root .. 'universe.lua')
dofile(root .. 'horizon.lua')

local function json(value)
    if type(value) == 'table' then
        local parts = {}
        if #value > 0 then
            for _, one in ipairs(value) do
                parts[#parts + 1] = json(one)
            end
            return '[' .. table.concat(parts, ',') .. ']'
        end
        for key, one in pairs(value) do
            parts[#parts + 1] = json(key) .. ':' .. json(one)
        end
        return '{' .. table.concat(parts, ',') .. '}'
    end
    return type(value) == 'number' and tostring(value) or '"' .. value:gsub('\\', '\\\\'):gsub('"', '\\"'):gsub('\n', '\\n') .. '"'
end

local horizon = HorizonMap.define()
print(json({
    { x = UniverseMap.x, y = UniverseMap.y, source = 'shaders/fragment/universe.frag', beyond = 'images/temple.png', define = UniverseMap.define({ x = 611, y = 1040 }), stills = UniverseMap.stills() },
    { x = HorizonMap.x, y = HorizonMap.y, source = 'shaders/fragment/horizon.frag', beyond = 'images/events.png', define = horizon, stills = HorizonMap.stills() },
}))
