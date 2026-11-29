-- Chute do Dragao: the designer's art (images/chute: the roar and the
-- shock from "Ascensao - artes v2", the running dragon from the v3,
-- layers.lua). The server sends (scripts/skillshot/monk.lua, fx "kick"; a
-- client that reports "kick2" has the v3 moments):
--   kick   the ki dragon roars over the first sqm of the way (p), turned
--          the way it goes (`w`); the ground trembles
--   run    the dragon runs the lane: from the monk over `n` sqm of the
--          middle of the way (p is the first), `ms` each, 3 sqm wide; the
--          lane of ki stays on the ground a moment longer. `h` is the
--          harmony it released (0 to 5): bigger and brighter with more
--   bump   it ran into someone: a flash and a shock wave
--   end    it comes apart on the last sqm (at the end of its way or
--          before a wall)
-- The designer's run is 5 sqm in 450 ms, from the monk's sqm (x 0) to the
-- last one (x 5); the preview's shock is at (3.5, 0).

local KICK_STEP_MS = 90 -- monk.lua's KICK_STEP
local RUN_SQM, RUN_MS = 5, 450 -- the designer's run
local LANE_SQM = 4 -- faixa_ki as drawn: the game stretches it over the lane
local SPARKS = 0.4 -- a share of the sparks for each sqm run
local LOOP_MS = 400 -- the running dragon's 8 frames
local SMALL, DIM = 0.8, 0.45 -- with no harmony: its size, its glow
local STOP = { 3.5, 0 }
local LIGHT = 205 -- golden ki

local art = newLayerSet(4600, '/game_skillshot/images/chute/', 'Chute')
art.add('dragao', { size = { 192, 192 }, anchor = { 96, 96 }, frames = 'once', ms = 520 })
art.add('dragao_brilho', { size = { 192, 192 }, anchor = { 96, 96 }, additive = true })
art.add('faixa_ki', { size = { 256, 192 }, anchor = { 128, 96 }, additive = true, ground = true })
art.add('dragao_corrida', { size = { 256, 192 }, anchor = { 128, 96 }, frames = 'loop', ms = LOOP_MS })
art.add('dragao_corrida_brilho', { size = { 256, 192 }, anchor = { 128, 96 }, additive = true })
art.add('fim_dissipa', { size = { 192, 192 }, anchor = { 96, 96 }, frames = 'once', ms = 400 })
art.add('atropelo_nucleo', { size = { 128, 128 }, anchor = { 64, 64 }, additive = true })
art.add('atropelo_onda', { size = { 192, 192 }, anchor = { 96, 96 } })
for index = 1, 2 do
    art.add('ki_fagulha_' .. index, { size = { 32, 32 }, anchor = { 16, 16 }, additive = true })
end

function registerKickArt()
    art.register()
end

function clearKickArt()
end

function unregisterKickArt()
    art.unregister()
end

local function wayOf(data)
    local way = type(data.w) == 'table' and data.w or {}
    return tonumber(way[1]) or 1, tonumber(way[2]) or 0
end

local function angleOf(data)
    local sx, sy = wayOf(data)
    return math.deg(math.atan2(sy, sx))
end

-- 0 with no harmony released, 1 with all 5
local function harmonyOf(data)
    return math.max(0, math.min(5, tonumber(data.h) or 0)) / 5
end

-- the designer's points of a layer of the run for a lane of `sqm` in `ms`:
-- change(key, copy) sets what the layer does with them
local function runKeys(name, ms, change)
    local keys = {}
    for index, key in ipairs(art.keys('corrida', name) or {}) do
        local copy = { t = key.t, scale = key.scale, opacity = key.opacity, x = key.x, y = 0, rot = 0, ease = key.ease }
        -- the run made the lane's time; what comes after it (the lane
        -- fading) keeps its own
        copy.t = key.t <= RUN_MS and key.t * ms / RUN_MS or ms + key.t - RUN_MS
        change(key, copy)
        keys[index] = copy
    end
    return keys
end

local handlers = {}

function handlers.kick(data)
    local angle = angleOf(data)
    for _, name in ipairs({ 'dragao', 'dragao_brilho' }) do
        art.play(name, data.p, { moment = 'partida', angle = angle, turn = true })
    end
    art.tremor('partida', data.p)
end

function handlers.run(data)
    local sx, sy = wayOf(data)
    local angle = angleOf(data)
    local sqm = math.max(1, math.min(8, math.floor(tonumber(data.n) or RUN_SQM)))
    local step = math.max(30, math.min(400, tonumber(data.ms) or KICK_STEP_MS))
    local ms = sqm * step
    -- a diagonal sqm is longer on the screen than a straight one
    local long = (sx ~= 0 and sy ~= 0) and math.sqrt(2) or 1
    local harmony = harmonyOf(data)
    local size = SMALL + (1 - SMALL) * harmony
    -- p is the first sqm of the lane: the monk is one behind it
    local function along(key, copy)
        copy.x = (key.x * sqm / RUN_SQM - 1) * long
        copy.scale = key.scale * size
    end
    art.play('faixa_ki', data.p, {
        keys = runKeys('faixa_ki', ms, function(key, copy)
            copy.x = (sqm - 1) / 2 * long
            copy.stretch = sqm / LANE_SQM * long
            copy.opacity = key.opacity * (DIM + (1 - DIM) * harmony)
        end), angle = angle, turn = true
    })
    art.play('dragao_corrida', data.p, { keys = runKeys('dragao_corrida', ms, along), angle = angle, turn = true })
    art.play('dragao_corrida_brilho', data.p, {
        keys = runKeys('dragao_corrida_brilho', ms, function(key, copy)
            along(key, copy)
            copy.opacity = key.opacity * (DIM + (1 - DIM) * harmony)
        end), angle = angle, turn = true,
        light = { color = LIGHT, keys = {
            { t = 0, value = 0, ease = 0 }, { t = 60, value = 3 + 2 * harmony, ease = 2 },
            { t = ms, value = 3 + 2 * harmony, ease = 0 }, { t = ms + 200, value = 0, ease = 0 }
        } }
    })
    for index = 1, sqm do
        local at = { x = data.p.x + sx * (index - 1), y = data.p.y + sy * (index - 1), z = data.p.z }
        art.particles('corrida', at, { angle = angle, count = SPARKS, shift = (index - 1) * step })
    end
end

function handlers.bump(data)
    art.play('atropelo_nucleo', data.p, { moment = 'batida', home = STOP, light = { keys = art.lightKeys('batida'), color = LIGHT } })
    art.play('atropelo_onda', data.p, { moment = 'batida', home = STOP })
end

handlers['end'] = function(data)
    local keys = {}
    local size = SMALL + (1 - SMALL) * harmonyOf(data)
    for index, key in ipairs(art.keys('fim', 'fim_dissipa') or {}) do
        keys[index] = { t = key.t, scale = key.scale * size, opacity = key.opacity, x = 0, y = 0, rot = 0, ease = key.ease }
    end
    art.play('fim_dissipa', data.p, { keys = keys, angle = angleOf(data), turn = true })
end

function onKickArt(data)
    local handler = handlers[data.k]
    if handler and data.p then
        handler(data)
    end
end
