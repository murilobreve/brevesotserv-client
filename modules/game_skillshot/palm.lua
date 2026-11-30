-- Palma Sonica: the designer's art (images/palma: the wave and the palm
-- from "Ascensao - artes v2", its streak and the blow's curve from the v3,
-- layers.lua). One press: the wave flies and the blow lands where it
-- hits. The server sends each moment of a cast (scripts/skillshot, fx
-- "palm"):
--   fly   the sonic crescent goes on a sqm, `ms` a sqm, turned to its
--         way, two fainter echoes behind it and a streak of ki
--   hit   when it gets there, the monk's hardest blow: a giant palm of ki
--         the way the wave came, rings and a wave on the ground, ink
--         splashed, the map lit, the screen shaken
--   miss  the wave comes apart at the end of its way

local PALM_FORGET_MS = 1000 -- a cast with no news for this long is cleared
local TRAIL = { name = 'onda_rastro', length = 4, lag = 0.3 }
local LIGHT = layerLight('#FFC86B')

local art = newLayerSet(3400, '/game_skillshot/images/palma/', 'Palma')
art.add('onda', { size = { 96, 96 }, anchor = { 48, 48 }, additive = true })
art.add('onda_rastro', { size = { 256, 64 }, anchor = { 128, 32 }, additive = true })
art.add('acerto_onda', { size = { 192, 192 }, anchor = { 96, 96 }, ground = true })
art.add('acerto_nucleo', { size = { 96, 96 }, anchor = { 48, 48 }, additive = true })
art.add('golpe_palma', { size = { 192, 192 }, anchor = { 96, 96 }, additive = true })
art.add('golpe_onda', { size = { 320, 320 }, anchor = { 160, 160 }, ground = true })
for index = 1, 3 do
    art.add('tinta_' .. index, { size = { 32, 32 }, anchor = { 16, 16 } })
end
art.add('erro', { size = { 96, 96 }, anchor = { 48, 48 }, frames = 'once', ms = 420 })

-- the crescent and its two echoes (runtime.json's "ecos")
local HEADS = {
    onda = { face = true },
    eco_1 = { image = 'onda', face = true, delay = 45, opacity = 0.35 },
    eco_2 = { image = 'onda', face = true, delay = 90, opacity = 0.15 }
}

local casts = {} -- cast id -> { flight, forget }

function registerPalmArt()
    art.register()
end

local function forget(id, fade)
    local cast = casts[id]
    if not cast then
        return
    end
    casts[id] = nil
    removeEvent(cast.forget)
    cast.flight.stop(fade)
end

function clearPalmArt()
    for id in pairs(casts) do
        forget(id)
    end
end

function unregisterPalmArt()
    clearPalmArt()
    art.unregister()
end

local handlers = {}

function handlers.fly(data)
    local cast = casts[data.c]
    if not cast then
        cast = { flight = art.flight(data.f, HEADS, TRAIL) }
        casts[data.c] = cast
    end
    removeEvent(cast.forget)
    cast.forget = scheduleEvent(function()
        forget(data.c, 100)
    end, PALM_FORGET_MS)
    cast.flight.step(data.t, tonumber(data.ms) or 50)
end

function handlers.hit(data)
    local cast = casts[data.c]
    local wait = cast and cast.flight.arrivesIn() or 0
    local angle = cast and cast.flight.angle() or 0
    forget(data.c, 60)
    local at = data.p
    art.play('acerto_nucleo', at, { moment = 'acerto', shift = wait, light = { keys = art.lightKeys('acerto'), color = LIGHT } })
    art.play('acerto_onda', at, { moment = 'acerto', shift = wait })
    -- the palm strikes the way the wave came
    art.play('golpe_palma', at, { moment = 'acerto', shift = wait, angle = angle, turn = true })
    art.play('golpe_onda', at, { moment = 'acerto', shift = wait })
    art.particles('acerto', at, { shift = wait })
    if wait > 0 then
        scheduleEvent(function()
            art.tremor('acerto', at)
        end, wait)
    else
        art.tremor('acerto', at)
    end
end

function handlers.miss(data)
    local cast = casts[data.c]
    local wait = cast and cast.flight.arrivesIn() or 0
    forget(data.c, 60)
    art.play('erro', data.p, { moment = 'erro', shift = wait })
end

function onPalmArt(data)
    local handler = handlers[data.k]
    if handler and type(data.c) == 'number' and (data.p or (data.f and data.t)) then
        handler(data)
    end
end
