-- Passo Fantasma: the designer's art (images/passo: the blur, the streak
-- and the arrival from "Ascensao - artes v2", the wave of the arrival from
-- the v3, layers.lua). The server sends one moment per step (scripts/
-- skillshot/monk.lua, fx "step", k "dash"): the monk leaves a blur of ki
-- where he was (f) with jade sparks, a jade streak runs to where he lands
-- (t), and there a ring, a flash and a wave of ki that opens to the edge
-- of the 3x3 (the ones it stuns), the map lit, the screen shaken a
-- little. The stars over the stunned are stun.lua's.

local NATIVE_LENGTH = 4 -- sqm, the streak's image
local PREVIEW_DASH_SQM = 7
local LIGHT = layerLight('#5FD1B0')

local art = newLayerSet(4200, '/game_skillshot/images/passo/', 'Passo')
art.add('saida_vulto', { size = { 128, 128 }, anchor = { 64, 64 } })
for index = 1, 2 do
    art.add('fagulha_' .. index, { size = { 32, 32 }, anchor = { 16, 16 }, additive = true })
end
art.add('rastro', { size = { 256, 32 }, anchor = { 128, 16 }, additive = true })
art.add('chegada_onda', { size = { 192, 192 }, anchor = { 96, 96 }, ground = true })
art.add('chegada_onda_brilho', { size = { 192, 192 }, anchor = { 96, 96 }, additive = true, ground = true })
art.add('chegada_anel', { size = { 128, 128 }, anchor = { 64, 64 }, ground = true })
art.add('chegada_flash', { size = { 96, 96 }, anchor = { 48, 48 }, additive = true })

function registerStepArt()
    art.register()
end

function clearStepArt()
end

function unregisterStepArt()
    art.unregister()
end

local handlers = {}

function handlers.dash(data)
    local from, to = data.f, data.t
    if type(from) ~= 'table' or type(to) ~= 'table' then
        return
    end
    art.play('saida_vulto', from, { moment = 'saída' })
    art.particles('saída', from)
    local angle = layerAngle(from, to)
    local length = math.max(1, math.sqrt((to.x - from.x) ^ 2 + (to.y - from.y) ^ 2))
    local keys = {}
    for index, key in ipairs(art.keys('avanço', 'rastro') or {}) do
        local copy = {}
        for field, value in pairs(key) do
            copy[field] = value
        end
        copy.x = key.x * length / PREVIEW_DASH_SQM
        copy.stretch = length / NATIVE_LENGTH
        keys[index] = copy
    end
    art.play('rastro', from, { keys = keys, angle = angle, face = angle })
    for _, name in ipairs({ 'chegada_onda', 'chegada_onda_brilho', 'chegada_anel' }) do
        art.play(name, to, { moment = 'chegada' })
    end
    art.play('chegada_flash', to, { moment = 'chegada', light = { keys = art.lightKeys('chegada'), color = LIGHT } })
    art.tremor('chegada', to)
end

function onStepArt(data)
    local handler = handlers[data.k]
    if handler then
        handler(data)
    end
end
