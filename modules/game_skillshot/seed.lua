-- Raizes Errantes: the designer's art (images/raizes: the roots on each
-- creature from "Ascensao - artes v2", the eruption of the ground from the
-- v3, layers.lua). The server sends each moment of a cast (scripts/
-- skillshot/druid.lua, fx "seed"; a client that reports "seed2" has the
-- eruption):
--   erupt the 3x3 around `p` opens at once: thick roots come up in a
--         spiral from its middle and sink again, the cracked ground stays
--         for `ms` (as long as the roots hold), the screen trembles
--   hit   on each one caught (p): a green burst and clods of earth, the
--         map lit; on the creature held (id, for `ms`) the roots grow and
--         close, hold it pulsing and let go at its end; the poison's
--         bubbles on it once a second for 5 s
--   miss  a sqm of the 3x3 with nobody on it: a sprout

local GROW_MS = 550 -- the roots grown and closed: held from then
local PULSE_MS = 250 -- the hold's squeeze, out and back
local POISON_TICKS = 5
local ERUPT = 'erupção' -- the moment's name in curvas.csv
local ERUPT_HOLD = 2500 -- ms the designer's cracked ground stays
local LIGHT = layerLight('#4FAE4A')

local art = newLayerSet(3900, '/game_skillshot/images/raizes/', 'Raizes')
art.add('acerto_nucleo', { size = { 128, 128 }, anchor = { 64, 64 }, additive = true })
for index = 1, 2 do
    art.add('terra_' .. index, { size = { 32, 32 }, anchor = { 16, 16 } })
end
art.add('raizes_crescendo', { size = { 128, 128 }, anchor = { 64, 64 }, frames = 'once', ms = 600 })
art.add('raizes_presas', { size = { 128, 128 }, anchor = { 64, 64 } })
art.add('raizes_soltando', { size = { 128, 128 }, anchor = { 64, 64 }, frames = 'once', ms = 480 })
for index = 1, 2 do
    art.add('bolha_' .. index, { size = { 32, 32 }, anchor = { 16, 16 }, additive = true })
end
art.add('broto', { size = { 64, 64 }, anchor = { 32, 32 }, frames = 'once', ms = 640 })
art.add('erupcao_chao', { size = { 192, 192 }, anchor = { 96, 96 }, ground = true })
art.add('erupcao_raizes', { size = { 192, 192 }, anchor = { 96, 96 }, frames = 'once', ms = 250 })
art.add('erupcao_brilho', { size = { 192, 192 }, anchor = { 96, 96 }, additive = true })

local events = {} -- the poison's ticks still to come

function registerSeedArt()
    art.register()
end

function clearSeedArt()
    for _, event in ipairs(events) do
        removeEvent(event)
    end
    events = {}
end

function unregisterSeedArt()
    clearSeedArt()
    art.unregister()
end

-- the closed roots from `from` to `to` ms: in, the squeeze, out
local function heldKeys(from, to)
    local keys = { { t = from, scale = 1.12, opacity = 0, x = 0, y = 0, rot = 0, ease = 2 } }
    local t, wide = from + 70, false
    while t < to - 60 do
        keys[#keys + 1] = { t = t, scale = wide and 1.456 or 1.4, opacity = wide and 0.8 or 1, x = 0, y = 0, rot = 0, ease = 2 }
        t, wide = t + PULSE_MS, not wide
    end
    keys[#keys + 1] = { t = math.max(from + 80, to - 60), scale = 1.4, opacity = 1, x = 0, y = 0, rot = 0, ease = 2 }
    keys[#keys + 1] = { t = math.max(from + 90, to), scale = 1.33, opacity = 0, x = 0, y = 0, rot = 0, ease = 2 }
    return keys
end

local handlers = {}

function handlers.erupt(data)
    -- the cracked ground stays as long as the roots hold
    local ms = math.max(600, math.min(10000, tonumber(data.ms) or ERUPT_HOLD))
    local ground = {}
    for index, key in ipairs(art.keys(ERUPT, 'erupcao_chao') or {}) do
        ground[index] = { t = key.t < ERUPT_HOLD and key.t or ms + key.t - ERUPT_HOLD, scale = key.scale, opacity = key.opacity, x = 0, y = 0, rot = 0, ease = key.ease }
    end
    art.play('erupcao_chao', data.p, { keys = ground })
    art.play('erupcao_raizes', data.p, { moment = ERUPT })
    art.play('erupcao_brilho', data.p, { moment = ERUPT })
    art.tremor(ERUPT, data.p)
end

function handlers.hit(data)
    local at = data.p
    art.play('acerto_nucleo', at, { moment = 'acerto', light = { keys = art.lightKeys('acerto'), color = LIGHT } })
    art.particles('acerto', at)
    local id = tonumber(data.id)
    local creature = id and g_map.getCreatureById(id)
    if not creature then
        return
    end
    local ms = math.max(GROW_MS + 100, tonumber(data.ms) or 2500)
    local grow = 30
    art.play('raizes_crescendo', creature, { moment = 'prende', shift = grow })
    art.play('raizes_presas', creature, { keys = heldKeys(grow + GROW_MS, grow + ms) })
    art.play('raizes_soltando', creature, { moment = 'solta', shift = grow + ms })
    -- the poison's bubbles where it is, once a second, while it lives: one
    -- killed while held is still found by its id, with no position (the
    -- bubble after its death closed the Windows client)
    for tick = 1, POISON_TICKS do
        table.insert(events, scheduleEvent(function()
            local at = layerCreaturePosition(id)
            if at then
                art.particles('veneno', at)
            end
        end, tick * 1000))
    end
    while #events > 40 do
        table.remove(events, 1)
    end
end

function handlers.miss(data)
    art.play('broto', data.p, { moment = 'erro' })
end

function onSeedArt(data)
    local handler = handlers[data.k]
    if handler and data.p then
        handler(data)
    end
end
