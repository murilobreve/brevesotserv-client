-- Atordoado: the stars over a creature a skillshot stunned (the designer's
-- art v3, images/atordoado, layers.lua), for every vocation: the Salto do
-- Tita, the Gancho do Carrasco, the Passo Fantasma. The Estilhaco de Gelo
-- keeps its own crown of crystals and the Raizes Errantes their roots. The
-- server sends (scripts/skillshot/skillshot.lua, Skillshot.stunned, fx
-- "stun"):
--   on   the creature `id` is held for `ms`: three stars turn over its
--        head, with a thin ring under them, and are gone when it ends
-- The designer's curve is for 1500 ms: in by 80, out over the last 200.

local FULL_MS = 1500
local SPIN_MS = 600 -- the stars' 8 frames, looped

local art = newLayerSet(5500, '/game_skillshot/images/atordoado/', 'Atordoado')
art.add('atordoado_anel', { size = { 96, 48 }, anchor = { 48, 24 }, additive = true })
art.add('atordoado_estrelas', { size = { 96, 64 }, anchor = { 48, 32 }, frames = 'loop', ms = SPIN_MS })

local stunned = {} -- creature id -> { untilMs, placed = { ... } }

function registerStunArt()
    art.register()
end

local function forget(id)
    local stun = stunned[id]
    stunned[id] = nil
    for _, placed in ipairs(stun and stun.placed or {}) do
        detachArt(placed)
    end
end

function clearStunArt()
    for id in pairs(stunned) do
        forget(id)
    end
end

function unregisterStunArt()
    clearStunArt()
    art.unregister()
end

function onStunArt(data)
    local id = tonumber(data.id)
    if data.k ~= 'on' or not id then
        return
    end
    local now = g_clock.millis()
    for other, stun in pairs(stunned) do
        if stun.untilMs <= now then
            stunned[other] = nil
        end
    end
    -- stunned again while the stars still turn: one set of them
    forget(id)
    local creature = g_map.getCreatureById(id)
    if not creature or (creature.isDead and creature:isDead()) then
        return
    end
    local ms = math.max(300, math.min(10000, tonumber(data.ms) or FULL_MS))
    local stun = { untilMs = now + ms, placed = {} }
    for _, name in ipairs({ 'atordoado_anel', 'atordoado_estrelas' }) do
        local placed = art.play(name, creature, { moment = 'atordoado', scaleTime = ms / FULL_MS })
        if placed then
            table.insert(stun.placed, placed)
        end
    end
    stunned[id] = stun
end
