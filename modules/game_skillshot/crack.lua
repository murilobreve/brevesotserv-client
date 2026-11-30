-- Corte Sismico: the designer's art (images/corte: the crack and its burst
-- from "Ascensao - artes v2", the blow and the execution from the v3,
-- layers.lua). One press, no charge. The server sends (scripts/skillshot/
-- knight.lua, fx "crack"):
--   swing   the knight (p) strikes toward `t`: an arc of the blade with
--           embers in front of him and a spark where it meets the ground
--   cut     one sqm of the crack (p), the way it runs (o: h, v, ne, nw):
--           the ground splits with magma, dust and stones thrown. With
--           `hit` it broke under someone: a burst and a shock wave; with
--           `x` too it was an execution (the one under 30% of its health):
--           a bigger, redder burst of magma and a crater that stays a
--           second and cools, embers thrown, the screen shaken hard

local GLOW_TURN = { h = 0, v = 90, ne = -45, nw = 45 } -- the magma's glow along the crack
local EXECUTION = 'execução' -- the moment's name in curvas.csv
local LIGHT = layerLight('#FF7A2A')
local LIGHT_EXECUTION = layerLight('#FF3B1E')

local art = newLayerSet(4100, '/game_skillshot/images/corte/', 'Corte')
art.add('golpe_arco', { size = { 128, 128 }, anchor = { 64, 64 }, additive = true })
art.add('golpe_faisca', { size = { 64, 64 }, anchor = { 32, 32 }, additive = true })
for way in pairs(GLOW_TURN) do
    art.add('fenda_' .. way, { size = { 64, 64 }, anchor = { 32, 32 }, ground = true, frames = 'once', ms = 640 })
end
art.add('fenda_brilho', { size = { 64, 64 }, anchor = { 32, 32 }, additive = true, ground = true })
art.add('poeira', { size = { 128, 128 }, anchor = { 64, 64 } })
for index = 1, 3 do
    art.add('rocha_' .. index, { size = { 32, 32 }, anchor = { 16, 16 } })
end
art.add('acerto_nucleo', { size = { 128, 128 }, anchor = { 64, 64 }, additive = true })
art.add('acerto_onda', { size = { 192, 192 }, anchor = { 96, 96 }, ground = true })
art.add('execucao_fenda', { size = { 192, 192 }, anchor = { 96, 96 }, ground = true })
art.add('execucao_nucleo', { size = { 192, 192 }, anchor = { 96, 96 }, additive = true })
for index = 1, 2 do
    art.add('execucao_brasa_' .. index, { size = { 32, 32 }, anchor = { 16, 16 }, additive = true })
end

function registerCrackArt()
    art.register()
end

function clearCrackArt()
end

function unregisterCrackArt()
    art.unregister()
end

local handlers = {}

function handlers.swing(data)
    if type(data.t) ~= 'table' then
        return
    end
    local angle = layerAngle(data.p, data.t)
    art.play('golpe_arco', data.p, { moment = 'golpe', angle = angle, turn = true })
    art.play('golpe_faisca', data.p, { moment = 'golpe', angle = angle })
end

function handlers.cut(data)
    local at, way = data.p, GLOW_TURN[data.o] and data.o or 'h'
    art.play('fenda_' .. way, at, { keys = art.keys('corte', 'fenda_h') })
    art.play('fenda_brilho', at, { moment = 'corte', face = GLOW_TURN[way] })
    art.play('poeira', at, { moment = 'corte' })
    art.particles('corte', at)
    if data.hit and data.x then
        art.play('execucao_fenda', at, { moment = EXECUTION })
        art.play('execucao_nucleo', at, { moment = EXECUTION, light = { keys = art.lightKeys('acerto'), color = LIGHT_EXECUTION } })
        art.particles(EXECUTION, at)
        art.tremor(EXECUTION, at)
    elseif data.hit then
        art.play('acerto_nucleo', at, { moment = 'acerto', light = { keys = art.lightKeys('acerto'), color = LIGHT } })
        art.play('acerto_onda', at, { moment = 'acerto' })
        art.tremor('acerto', at)
    end
end

function onCrackArt(data)
    local handler = handlers[data.k]
    if handler and data.p then
        handler(data)
    end
end
