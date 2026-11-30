-- Esfera do Vazio: the designer's art (images/esfera: the implosion and
-- the burst from "Ascensao - artes v2", the circle, the threads and the
-- ring of the slow from the v3, layers.lua). One press: the void opens on
-- the spot under the mouse. The server sends (scripts/skillshot/
-- sorcerer.lua, fx "orb"):
--   burst   at the cast: the Arconte's circle opens on the ground around
--           `p` (2 sqm), turns and closes as the void implodes; then it
--           bursts, dark fragments thrown out, the map lit violet
--   pull    as it bursts: a thread of void from the middle (p) to where
--           each one pulled stood (`w`: { { dx, dy }, ... } from p), which
--           shortens as it is dragged in; a ring of void at the feet of
--           the slowed (`ids`) for `ms`

local IMPLODE_MS = 260 -- the implosion, then the burst
local THREAD_SQM = 4 -- puxao_fio as drawn: the game stretches it to the creature
local SLOW_FULL_MS = 3000 -- the designer's curve of the ring
local LIGHT = layerLight('#6B2BD9') -- violet

local art = newLayerSet(3800, '/game_skillshot/images/esfera/', 'Esfera')
art.add('abertura', { size = { 192, 192 }, anchor = { 96, 96 }, ground = true })
art.add('lento_anel', { size = { 96, 96 }, anchor = { 48, 48 }, ground = true })
art.add('puxao_fio', { size = { 256, 32 }, anchor = { 128, 16 }, additive = true })
art.add('implosao', { size = { 256, 256 }, anchor = { 128, 128 } })
art.add('explosao_nucleo', { size = { 192, 192 }, anchor = { 96, 96 }, additive = true })
art.add('explosao_onda', { size = { 320, 320 }, anchor = { 160, 160 }, ground = true })
for index = 1, 3 do
    art.add('fragmento_' .. index, { size = { 32, 32 }, anchor = { 16, 16 } })
end

local slowed = {} -- creature id -> the ring placed on it

function registerOrbArt()
    art.register()
end

function clearOrbArt()
    for id, placed in pairs(slowed) do
        detachArt(placed)
        slowed[id] = nil
    end
end

function unregisterOrbArt()
    clearOrbArt()
    art.unregister()
end

local handlers = {}

function handlers.burst(data)
    local center = data.p
    art.play('abertura', center, { moment = 'implosão' })
    art.play('implosao', center, { moment = 'implosão', light = { keys = art.lightKeys('implosão'), color = LIGHT } })
    art.play('explosao_nucleo', center, { moment = 'explosão', shift = IMPLODE_MS, light = { keys = art.lightKeys('explosão'), color = LIGHT } })
    art.play('explosao_onda', center, { moment = 'explosão', shift = IMPLODE_MS })
    art.particles('explosão', center, { shift = IMPLODE_MS })
end

function handlers.pull(data)
    local center = data.p
    -- the designer shortens the thread by its scale: here it is its
    -- length, one end kept on the middle
    local thread = art.keys('puxão', 'puxao_fio') or {}
    for _, way in ipairs(type(data.w) == 'table' and data.w or {}) do
        local dx, dy = tonumber(way[1]) or 0, tonumber(way[2]) or 0
        local length = math.sqrt(dx * dx + dy * dy)
        if length > 0 and length <= 8 then
            local keys = {}
            for index, key in ipairs(thread) do
                keys[index] = {
                    t = key.t, scale = 1, stretch = math.max(0.01, key.scale * length / THREAD_SQM), opacity = key.opacity,
                    x = key.scale * length / 2, y = 0, rot = 0, ease = key.ease
                }
            end
            art.play('puxao_fio', center, { keys = keys, angle = math.deg(math.atan2(dy, dx)), turn = true })
        end
    end
    local ms = math.max(300, math.min(15000, tonumber(data.ms) or SLOW_FULL_MS))
    for _, id in ipairs(type(data.ids) == 'table' and data.ids or {}) do
        local creature = g_map.getCreatureById(id)
        if creature and layerCreaturePosition(id) then
            detachArt(slowed[id])
            slowed[id] = art.play('lento_anel', creature, { moment = 'lento', scaleTime = ms / SLOW_FULL_MS })
        end
    end
end

function onOrbArt(data)
    local handler = handlers[data.k]
    if handler and data.p then
        handler(data)
    end
end
