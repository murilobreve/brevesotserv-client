-- What the Opus card shows of each bonus instead of its sentence (the owner,
-- 2026-12-26: "não pode ficar um monte de texto... ver uma imagem, uma
-- explicação concisa, um esquema"): a play for the stage (scene.lua) and
-- blocks of short lines. A block is { when, line, line... }:
--   when  { picture, pt, en, wait } what makes it happen (nil: always on);
--         `wait` = { pt, en } at the right, how often
--   line  { picture, value, pt, en } what it gives
-- `cost` holds blocks too. `teach` is the spell it teaches: { words, pt, en,
-- { its name, in English } }.
--
-- No number of the server's is written here: $1, $2... are the numbers of the
-- bonus's own text in Portuguese, in order, #1, #2... those of its cost, and
-- $1*10 one of them times ten. So a balance patch that only moves numbers
-- needs nothing here. When the words of the text change, its line in
-- scheme_sums.lua no longer matches and the card falls back to the sentence
-- until this file follows: tools/trama/schemes_test.lua says which, and
-- checks that every number of every text is on its card. `uses` are the ones
-- the card says without writing (once every, a die's face): { [index] = value },
-- `tens` those that are ten times another: { [index] = the other's }.
--
-- [word] is explained with Alt held (words.lua). Pictures: images/pic_*, tag_*.
-- This file is UTF-8, as trama.lua (T turns it into the game's letters).

TramaSchemes = {}
local C = TramaSchemes
local S = TramaScene

-- ---------------------------------------------------------------- when

local function when(base, pt, en)
    return { base[1], base[2], base[3], pt and { pt, en } or nil }
end
local STRIKE = { 'mira', 'Golpe de [alvo único]', '[Single-target] hit' }
local AREA = { 'area', 'Magia de área', 'Area spell' }
local CRIT = { 'crit', 'Acerto crítico', 'Critical hit' }
local TAKEN = { 'hurt', 'Ao levar um golpe', 'When you are hit' }
local MOVING = { 'passo', 'Andando', 'While moving' }
local MARKED = { 'marca', 'Alvo [marcado] por você', 'Target you [marked]' }
local SLOWED = { 'slow', 'Alvo [lento]', '[Slowed] target' }
local BUBBLE = { 'bubble', 'Com magic shield', 'Under magic shield' }
local FULLHARM = { 'harmonia', 'Com a [harmonia] cheia', 'At full [harmony]' }
local ALONE = { 'alone', 'Só funciona sem vizinho ligado', 'Only with no neighbour on' }
local function still(n)
    return { 'still', 'Parado há ' .. n .. ' s', 'Standing still for ' .. n .. ' s' }
end
local function beside(n)
    return { 'beside', n .. ' ou mais monstros [colados]', n .. ' or more monsters [beside you]' }
end
local function falls(n)
    return { 'lowlife', 'Sua vida abaixo de ' .. n, 'Your health under ' .. n }
end
local function foeUnder(n)
    return { 'foelow', 'Alvo abaixo de ' .. n .. ' de vida', 'Target under ' .. n .. ' health' }
end
-- a cost that comes with a condition: one line, the condition its picture
local function crowdCost(v, n)
    return { 'beside', v, 'de dano com ' .. n .. ' ou mais [colados]', 'damage with ' .. n .. '+ [beside you]' }
end
local function walkCost(v, n)
    return { 'passo', v, 'de dano andando (últimos ' .. n .. ' s)', 'damage while moving (last ' .. n .. ' s)' }
end
local function bossCost(v)
    return { 'boss', v, 'de dano em bosses', 'damage to bosses', brief = { 'bosses', 'bosses' } }
end
local function strikeCost(v)
    return { 'mira', v, 'de dano em [alvo único]', '[single-target] damage', brief = { '[alvo único]', '[single-target]' } }
end
-- (its numbers are one neighbour's: the card shows what the ones that are on
-- give together, trama.lua's cellSpec)
local function neighbours(tag, pt, en)
    return { tag, 'Vizinhos ' .. pt, en .. ' neighbours', kin = true }
end

-- ---------------------------------------------------------------- lines that repeat

local function dmg(v, pt, en)
    return { 'dmg', v, pt or 'de dano', en or 'damage' }
end
local function area(v)
    return { 'area', v, 'de dano em área', 'area damage' }
end
local function strike(v)
    return { 'mira', v, 'em golpes de [alvo único]', '[single-target] damage' }
end
local function basic(v)
    return { 'basic', v, 'no ataque básico', 'basic attack damage' }
end
local function less(v)
    return { 'armor', v, 'de dano recebido', 'damage taken' }
end
local function boss(v)
    return { 'boss', v, 'de dano em bosses', 'damage to bosses' }
end
local function critChance(v)
    return { 'crit', v, 'de chance de crítico', 'critical chance' }
end
local function critDamage(v)
    return { 'crit', v, 'de dano crítico', 'critical damage' }
end
local function dodge(v)
    return { 'dodge', v, 'de esquiva', 'dodge' }
end
local function heal(v, pt, en)
    return { 'cura', v, pt or 'nas suas curas', en or 'to your heals' }
end
local function allies(v)
    return { 'allyheal', v, 'de cura em aliados', 'healing on allies' }
end
local function shield(v, s)
    return { 'guarda', v, 'da vida em [escudo], por ' .. s .. ' s', 'of your health as a [shield], for ' .. s .. ' s' }
end
local NOPOTION = { 'nopotion', 'Qualquer poção zera o [Fervor]', 'Any potion resets your [Fervor]' }
-- what ends the oath (the server's afterCombat: broken, the Fervor is gone)
local function resets(pt, en)
    return { 'blocked', '', pt .. ' zera o [Fervor]', en .. ' resets your [Fervor]', bad = true }
end
local BROKEN = resets('Usar um deles', 'Using one of them')
-- what does not break it (his first question)
local ALLOWED = { 'free', '', 'Pode: runa e magia de cura', 'Allowed: healing runes and spells' }
-- a vow: what ten points of Fervor give (the large number), and what each does
-- (and how it fills, at the right: words.lua's)
local EACHFERVOR = { 'fervor', 'Com o [Fervor] cheio (10)', 'At full [Fervor] (10)', { '+1 em 3 s', '+1 in 3 s' } }
-- (`same`: the line over it already says how much each point is)
local function vowed(line, n, same)
    line[2] = '$' .. n .. '*10'
    if same then
        return line
    end
    line[3], line[4] = line[3] .. ' ($' .. n .. ' por [Fervor])', line[4] .. ' ($' .. n .. ' per [Fervor])'
    return line
end

-- ---------------------------------------------------------------- plays

-- how each corner hits: beside the monster, or from afar
local HIT = {
    knight = { near = true, fx = 'hit' },
    monk = { near = true, fx = 'slash' },
    fortuna = { near = true, fx = 'hit' },
    paladin = { ani = 'ethereal', fx = 'holy' },
    druid = { ani = 'smallearth', fx = 'poison' },
    ice = { ani = 'smallice', fx = 'icehit' },
    sorcerer = { ani = 'energy', fx = 'energy' },
    fire = { ani = 'fire', fx = 'burn' },
    death = { ani = 'sd', fx = 'death' },
    bow = { ani = 'arrow', fx = 'blood' },
}

local function strikes(s, me, foe, how)
    how = HIT[how] or HIT.knight
    if how.near then
        s:swing(me, foe, how.fx)
    else
        s:throw(me, foe, how.ani, how.fx)
    end
end

local function duel(s, how)
    if HIT[how].near then
        return s:me(3, 1), s:foe(4, 1)
    end
    return s:me(1, 1), s:foe(5, 1)
end

-- the hit, then what it leaves on the monster: `n` ticks of `value`
local function dot(how, icon, fx, colour, n, value)
    return function(s, v)
        local me, foe = duel(s, how)
        s:wait(400)
        strikes(s, me, foe, how)
        s:drain(foe, 0.5)
        s:num(foe, '100', S.WHITE)
        s:badge(foe, icon)
        s:wait(900)
        for i = 1, n do
            s:fx(foe, fx)
            s:num(foe, (tostring(v[value]):gsub('%%', '')), colour)
            s:chip(icon, TramaScheme.times(v[value], i):gsub('%%', '') .. S.say(' de ', ' of ') .. TramaScheme.times(v[value], n):gsub('%%', ''))
            s:drain(foe, 0.5 - 0.03 * i)
            s:wait(700)
        end
        s:num(foe, TramaScheme.times(v[value], n), colour, icon)
        s:light(TramaScheme.times(v[value], n))
        s:wait(1500)
    end
end

-- some hits, a mark, then the hit that is worth more on it
local function marks(how, before, value, chip)
    return function(s, v)
        local me, foe = duel(s, how)
        local pips = before > 1 and s:pips(before)
        s:wait(350)
        for i = 1, before do
            strikes(s, me, foe, how)
            if chip then
                s:fx(foe, 'crit')
            end
            s:drain(foe, 1 - 0.1 * i)
            if pips then
                s:fill(pips, i)
            end
            s:wait(420)
        end
        s:badge(foe, 'marca')
        s:fx(foe, 'redsmoke')
        s:wait(650)
        strikes(s, me, foe, how)
        s:num(foe, v[value], S.GOLD)
        s:drain(foe, 0.4)
        s:wait(900)
    end
end

-- a hit worth more on a monster that carries `icon`
local function onBadge(how, icon, value)
    return function(s, v)
        local me, foe = duel(s, how)
        s:badge(foe, icon)
        s:wait(600)
        strikes(s, me, foe, how)
        s:num(foe, v[value], S.GOLD)
        s:drain(foe, 0.6)
        s:wait(1100)
    end
end

-- monsters come beside him; then a hit in area worth more
local function crowded(n, value, colour, target)
    return function(s, v)
        local me = s:me(3, 1)
        s:wait(300)
        local list = {}
        for i = 1, n do
            local at = ({ { 4, 1 }, { 3, 2 }, { 2, 1 }, { 3, 0 }, { 4, 2 }, { 4, 0 }, { 2, 2 }, { 2, 0 } })[i]
            local foe = s:foe(at[1], at[2])
            s:fx(foe, 'poff')
            table.insert(list, foe)
            s:wait(260)
        end
        me.w:raise()
        s:chip('beside', tostring(n) .. (n < 8 and '+' or ''))
        s:wait(300)
        if target == 'me' then
            s:swing(list[1], me, 'block')
            s:num(me, v[value], colour or S.BLUE)
        else
            for _, foe in ipairs(list) do
                s:fx(foe, 'hit')
                s:drain(foe, 0.6)
            end
            s:num(list[1], v[value], colour or S.GOLD)
        end
        s:wait(1100)
    end
end

-- still for a moment, then a hit worth more (or a blow that hurts less)
local function planted(how, seconds, value, taken)
    return function(s, v)
        local me, foe = duel(s, how)
        s:chip('still', '0 s')
        s:wait(500)
        for i = 1, tonumber(v[seconds]) or 2 do
            s:chip('still', i .. ' s')
            s:wait(450)
        end
        s:paint({ { me.x, me.y } }, S.GOLD, '50')
        if taken then
            s:throw(foe, me, 'rock', 'block')
            s:num(me, v[value], S.BLUE)
        else
            strikes(s, me, foe, how)
            s:num(foe, v[value], S.GOLD)
            s:drain(foe, 0.6)
        end
        s:wait(1000)
    end
end

-- a blow on him while he walks, worth less
local function walking(value, second)
    return function(s, v)
        local me, foe = s:me(1, 1), s:foe(6, 0)
        s:chip('passo')
        s:wait(250)
        s:go(me, 3, 1, 700)
        s:fx(me, 'block')
        s:num(me, v[value], S.BLUE)
        s:go(me, 5, 1, 700)
        if second then
            s:swing(me, foe, 'hit')
            s:num(foe, v[second], S.GOLD)
            s:drain(foe, 0.6)
        end
        s:wait(900)
    end
end

-- his health falls; then what saves him
local function saved(fn)
    return function(s, v)
        local me, foe = s:me(3, 1), s:foe(4, 1)
        s:wait(300)
        for i = 1, 3 do
            s:swing(foe, me, 'blood')
            s:drain(me, 1 - 0.25 * i)
            s:wait(320)
        end
        s:chip('lowlife')
        s:wait(300)
        fn(s, v, me, foe)
        s:wait(1100)
    end
end

-- a blow on him, then what it does
local function struck(fn, before)
    return function(s, v)
        local me, foe = s:me(3, 1), s:foe(4, 1)
        s:wait(350)
        for _ = 1, before or 1 do
            s:swing(foe, me, 'blood')
            s:drain(me, math.max(0.5, me.hp - 0.12))
            s:wait(300)
        end
        fn(s, v, me, foe)
        s:wait(1100)
    end
end

-- a monster dies; then what goes to the ones beside it
local function deathBeside(how, fn, marked)
    return function(s, v)
        local me = s:me(1, 1)
        local foe, b, c = s:foe(4, 1), s:foe(5, 1), s:foe(4, 2)
        s:hp(foe, 0.3)
        if marked then
            s:badge(foe, 'marca')
        end
        s:wait(500)
        strikes(s, me, foe, how)
        s:drain(foe, 0, 150)
        s:wait(150)
        s:die(foe)
        s:wait(250)
        fn(s, v, foe, { b, c }, me)
        s:wait(1000)
    end
end

-- the oath: Fervor climbs while he fights without `icon`, then a hit
-- (`heal`: which of its numbers heals)
local function oath(icon, value, heal)
    return function(s, v)
        local me, foe = s:me(3, 1), s:foe(4, 1)
        local pips = s:pips(10, '#ffb02e', 'fervor')
        s:chip(icon)
        for i = 1, 10 do
            if i % 2 == 1 then
                s:swing(me, foe, 'hit')
                s:wait(110)
            else
                s:wait(220)
            end
            s:fill(pips, i)
        end
        s:num(me, TramaScheme.times(v[value], 10), S.GOLD, 'dmg')
        if heal then
            s:wait(1000)
            s:fx(me, 'blue')
            s:num(me, TramaScheme.times(v[heal], 10), S.GREEN, 'cura')
        end
        s:fx(me, 'red')
        s:wait(1300)
    end
end

-- what always holds, acted out one after the other: { what, which number }
local ALWAYS = {
    crit = function(s, me, foe, text)
        s:swing(me, foe, 'slash')
        s:num(foe, text, S.GOLD, 'crit')
        s:drain(foe, math.max(0.2, foe.hp - 0.3))
    end,
    hit = function(s, me, foe, text, icon)
        s:swing(me, foe, 'hit')
        s:num(foe, text, S.GOLD, icon)
        s:drain(foe, math.max(0.2, foe.hp - 0.2))
    end,
    spell = function(s, me, foe, text)
        s:fx(foe, 'thunder')
        s:num(foe, text, S.ENERGY, 'energia')
        s:drain(foe, math.max(0.2, foe.hp - 0.25))
    end,
    armor = function(s, me, foe, text, icon)
        s:swing(foe, me, 'block')
        s:num(me, text, S.BLUE, icon)
    end,
    dodge = function(s, me, foe, text)
        s:swing(foe, me, 'dodge')
        s:num(me, text, S.WHITE, 'dodge')
    end,
    heal = function(s, me, _, text, icon)
        s:hp(me, 0.5)
        s:wait(250)
        s:fx(me, 'blue')
        s:num(me, text, S.GREEN, icon)
        s:drain(me, 0.95)
    end,
    mana = function(s, me, _, text)
        s:fx(me, 'blue')
        s:num(me, text, S.BLUE, 'mana')
    end,
}
local function always(...)
    local acts = { ... }
    return function(s, v)
        local me, foe = s:me(3, 1), s:foe(4, 1)
        s:wait(500)
        for _, act in ipairs(acts) do
            if act[4] then
                s:chip(act[4])
                s:bubble(me)
                s:wait(300)
            end
            ALWAYS[act[1]](s, me, foe, v[act[2]], act[3])
            s:wait(1500)
        end
    end
end

-- the neighbours of this bonus on his own board, the ones that count lit
local function kin(value)
    return function(s, v)
        local near = s:hexes(v.near)
        s:wait(350)
        local n = 0
        for i, hex in pairs(near) do
            if v.near[i].counts and v.near[i].on then
                n = n + 1
                s:lightHex(hex, S.GOLD, nil, v.kin)
                s:count(n, v[value])
                s:wait(260)
            end
        end
        if n == 0 then
            s:count(0, v[value])
        end
        s:wait(3000)
    end
end

-- first the board (nothing on beside it), then what it does
local function solo(play)
    return function(s, v)
        local near = s:hexes(v.near)
        s:wait(250)
        local alone = true
        for i, hex in pairs(near) do
            if v.near[i].on then
                s:lightHex(hex, S.RED, true)
                alone = false
            end
        end
        s:verdict(alone)
        s:wait(1700)
        s:noHexes()
        play(s, v)
    end
end

-- ---------------------------------------------------------------- Knight

C['knight/M1'] = {
    play = dot('knight', 'sangue', 'blood', S.BLOOD, 3, 2),
    { when(STRIKE, 'a cada $4 s', 'every $4 s'), { 'sangue', '$1x $2', 'do golpe, sangrando por $3 s', 'of the hit, bleeding for $3 s' } },
}
C['knight/J1'] = {
    play = oath('noshield', 1),
    { { 'fervor', 'Com o [Fervor] cheio ($3)', 'At full [Fervor] ($3)', { '+1 em 3 s', '+1 in 3 s' } }, vowed(dmg('$1'), 1), vowed({ 'basic', '$2', 'no ataque básico', 'on basic attacks' }, 2, true) },
    rule = { 'noshield', 'Sem escudo: usar um zera o [Fervor]', 'No shield: using one resets your [Fervor]' },
}
C['knight/G1'] = {
    teach = { 'exori tera ico', 'Racha o chão até 5 sqm: um golpe forte no primeiro monstro, 50% maior se ele tem menos de 30% de vida.', 'Cracks the ground up to 5 sqm: a hard blow on the first monster, 50% harder if it is under 30% health.', { 'Corte Sísmico', 'Corte Sísmico' },
        short = { 'golpe forte a até 5 sqm', 'a hard blow up to 5 sqm' }, mana = 250, cool = 10 },
    facts = { { 'skillshot/knight.lua', 'crack:mana(250)' }, { 'skillshot/knight.lua', 'crack:cooldown(10 * 1000)' }, { 'skillshot/knight.lua', 'CRACK_RANGE = 5\n' }, { 'skillshot/knight.lua', 'CRACK_EXECUTE_BELOW = 0.3 ' }, { 'skillshot/knight.lua', 'CRACK_EXECUTE = 1.5\n' } },
    play = function(s, v)
        local me, foe, big = s:me(3, 1), s:foe(4, 1), nil
        s:hp(foe, 0.2)
        s:chip('foelow', v[1])
        s:wait(700)
        s:cast(me, 'exori gran ico')
        s:swing(me, foe, 'slash')
        s:fx(foe, 'death')
        s:drain(foe, 0, 120)
        s:wait(120)
        s:die(foe)
        s:wait(900)
        s:chip()
        s:go(me, 2, 1, 200)
        big = s:foe(6, 1)
        s:hp(big, 0.7)
        s:wait(350)
        s:cast(me, 'exori tera ico')
        for x = 3, 6 do
            s:fx(x, 1, 'shake')
            s:wait(70)
        end
        s:fx(big, 'explosion')
        s:drain(big, 0.2)
        s:wait(1200)
    end,
    { { 'execute', 'exori gran ico', 'exori gran ico' },
        { 'execute', 'Mata', 'alvo abaixo de $1 de vida', 'a target under $1 health' },
        { 'boss', '$2', 'de dano nele se for boss', 'damage instead on a boss' } },
    { foeUnder('$4'), dmg('$3') },
    cost = {
        { nil, { 'foefull', '#1', 'de dano em alvo com a vida cheia', 'damage to a target at full health' } },
        { nil, crowdCost('#2', '#3') },
    },
}
C['knight/M2'] = {
    play = marks('knight', 3, 3),
    { { 'mira', 'A cada $1 golpes de [alvo único]', 'Every $1 [single-target] hits' }, { 'marca', '$2 s', 'com o alvo [marcado]', 'with the target [marked]' } },
    { MARKED, dmg('$3') },
}
C['knight/M4'] = {
    play = kin(1),
    { neighbours('aco', 'de aço', 'Steel'), dmg('$1', 'de dano em monstros', 'damage to monsters') },
    uses = { [2] = '+2,4%' }, -- (six times: the ring says it)
}
C['knight/C1'] = {
    play = marks('knight', 1, 4),
    { when(STRIKE, 'a cada $3 s', 'every $3 s'), { 'marca', '$1 s', 'com o alvo [marcado]', 'with the target [marked]' } },
    { MARKED, dmg('$4') },
    uses = { [2] = '1' },
}
C['knight/C2'] = {
    play = function(s, v)
        local me, foe = s:me(3, 1), s:foe(4, 1)
        s:badge(foe, 'marca')
        s:hp(foe, 0.3)
        s:chip('clock', 'exori gran ico')
        s:wait(700)
        s:swing(me, foe, 'slash')
        s:num(foe, v[1], S.GOLD)
        s:drain(foe, 0, 150)
        s:wait(200)
        s:die(foe)
        s:wait(350)
        s:chip('free', 'exori gran ico')
        s:fx(me, 'green')
        s:wait(1300)
    end,
    { { 'marca', 'Matar um alvo [marcado]', 'Killing a [marked] target' }, { 'free', 'Pronto', 'o exori gran ico, sem recarga', 'exori gran ico, no cooldown' } },
    { foeUnder('$2'), dmg('$1') },
}
C['knight/C3'] = {
    play = function(s, v)
        local me, foe = s:me(1, 1), s:foe(5, 1)
        s:wait(400)
        s:cast(me, 'exori hur')
        s:throw(me, foe, 'axe', 'hit')
        s:drain(foe, 0.7)
        s:throw(foe, { 6, 1 }, 'axe')
        s:throw({ 6, 1 }, foe, 'axe', 'hit')
        s:num(foe, v[1], S.GOLD)
        s:drain(foe, 0.55)
        s:throw(foe, me, 'axe')
        s:wait(900)
    end,
    { { 'again', 'O machado do exori hur volta', 'The exori hur axe comes back' }, dmg('$1', 'do dano, mais uma vez', 'of the damage, once more') },
}
C['knight/C7'] = {
    play = function(s, v)
        local me, foe = s:me(3, 1), s:foe(5, 1, true)
        s:go(me, 4, 1, 300)
        s:swing(me, foe, 'hit')
        s:num(foe, v[1], S.GOLD)
        s:drain(foe, 0.8)
        s:wait(1300)
    end,
    { nil, boss('$1') },
}
C['knight/G2'] = {
    teach = { 'exani gran ico', 'Salta até 5 sqm e atordoa por 1 s quem está a 2 sqm. Fere quase o dobro do exori gran.', 'Leaps up to 5 sqm and stuns for 1 s everything within 2 sqm. Hits almost twice as hard as exori gran.', { 'Salto do Titã', 'Salto do Titã' },
        short = { 'salta 5 sqm, atordoa 1 s em volta', 'leap 5 sqm, stun for 1 s around' }, mana = 200, cool = 16 },
    facts = { { 'ascensao/03_knight.lua', 'wildAround(player:getPosition(), 2) >= 8' }, { 'trama/motor/01_keys.lua', 'exori gran não gasta mana e alcança 1 sqm a mais' }, { 'skillshot/knight.lua', 'leap:mana(200)' }, { 'skillshot/knight.lua', 'leap:cooldown(16 * 1000)' }, { 'skillshot/knight.lua', 'LEAP_RANGE = 5\n' }, { 'skillshot/knight.lua', 'LEAP_RADIUS = 2\n' }, { 'skillshot/knight.lua', 'LEAP_STUN_MS = 1000\n' }, { 'skillshot/knight.lua', 'LEAP_POWER = 1.9 -- of Fierce Berserk' } },
    play = function(s, v)
        local me = s:me(1, 1)
        local list = { s:foe(2, 1), s:foe(4, 1), s:foe(3, 2), s:foe(3, 0), s:foe(4, 0), s:foe(2, 2) }
        s:wait(400)
        s:cast(me, 'exani gran ico')
        s:fx(me, 'poff')
        s:go(me, 3, 1, 260)
        s:boom(s:around(3, 1, 2), 'shake')
        for _, foe in ipairs(list) do
            s:drain(foe, 0.85)
            s:badge(foe, 'stun')
        end
        s:wait(900)
        for _, foe in ipairs(list) do
            s:unbadge(foe)
        end
        s:chip('beside', '6')
        s:cast(me, 'exori')
        s:boom(s:around(3, 1, 1, true), 'hit')
        for _, foe in ipairs(list) do
            s:drain(foe, 0.6)
        end
        s:wait(450)
        s:num({ 3, -0.35 }, v[3], S.GOLD, 'area')
        s:light(v[1])
        s:wait(1700)
    end,
    { { 'beside2', 'A cada $2 monstros [colados]', 'Every $2 monsters [beside you]' }, { 'area', '$1', 'de dano em área (até $3)', 'area damage (up to $3)' } },
    { { 'within2', '$4 ou mais monstros a até 2 sqm', '$4 or more monsters within 2 sqm' }, { 'free', 'exori gran', 'sem mana, alcance +1', 'no mana, reach +1' } },
    cost = {
        { nil, { 'dmg', '#1', 'de dano em quem não está [colado]', 'damage to who is not [beside you]', brief = { 'não [colados]', 'those not [beside you]' } }, bossCost('#2'), strikeCost('#3') },
    },
}
C['knight/M3'] = {
    play = function(s, v)
        local me = s:me(3, 1)
        local a, b = s:foe(6, 1), s:foe(1, 1)
        s:wait(350)
        s:cast(me, 'exori gran')
        s:paint(s:around(3, 1, 3), S.GOLD, '22')
        s:wait(350)
        s:go(a, 4, 1, 220)
        s:go(b, 2, 1, 220)
        s:boom({ { 4, 1 }, { 2, 1 } }, 'hit')
        s:wait(700)
        s:cast(me, 'exori mas')
        local floor = s:paint(s:around(3, 1, 1, true), S.FIRE, '40')
        for i = 1, 3 do
            s:boom({ { 4, 1 }, { 2, 1 }, { 3, 2 }, { 3, 0 } }, 'shake')
            s:num(a, v[4], S.FIRE)
            s:drain(a, 1 - 0.2 * i)
            s:drain(b, 1 - 0.2 * i)
            s:wait(520)
        end
        floor:destroy()
        s:wait(400)
    end,
    { { 'pull', 'exori gran', 'exori gran' }, { 'pull', 'Puxa', 'até $1 monstros a $2 sqm', 'up to $1 monsters within $2 sqm' } },
    { { 'area', 'exori mas', 'exori mas' }, { 'area', '$3x $4', 'do golpe no chão, em $5 s', 'of the hit on the ground, over $5 s' } },
}
C['knight/C5'] = {
    play = function(s, v)
        local me = s:me(3, 1)
        local list = { s:foe(4, 1), s:foe(3, 2), s:foe(2, 1) }
        s:hp(me, 0.5)
        me.w:raise()
        s:wait(450)
        s:cast(me, 'exori')
        s:boom(s:around(3, 1, 1, true), 'hit')
        for i, foe in ipairs(list) do
            s:drain(foe, 0.7)
            s:num(me, v[1], S.GREEN)
            s:drain(me, 0.5 + 0.1 * i, 150)
            s:wait(230)
        end
        s:badge(list[1], 'sangue')
        for i = 1, 3 do
            s:fx(list[1], 'blood')
            s:num(list[1], v[5], S.BLOOD)
            s:drain(list[1], 0.7 - 0.12 * i)
            s:wait(480)
        end
    end,
    { { 'area', 'exori', 'exori' }, heal('$1', 'da vida por monstro atingido (até $2)', 'of your health per monster hit (up to $2)') },
    { AREA, { 'sangue', '$3', 'de chance de sangrar: $4x $5', 'chance to bleed: $4x $5' } },
    { { 'sangue', 'Alvo sangrando', 'Bleeding target' }, area('$6') },
}
C['knight/C4'] = {
    play = solo(struck(function(s, v, me, foe)
        s:fx(foe, 'thorns')
        s:num(foe, v[1], S.GOLD)
        s:drain(foe, 0.8)
        s:fx(5, 1, 'thorns')
    end)),
    { ALONE },
    { when(TAKEN, 'a cada $2 s', 'every $2 s'), { 'again', '$1', 'do [golpe médio] em quem bateu e em volta', 'of your [average hit] on the attacker and around' } },
    { nil, less('$3') },
}
C['knight/G3'] = {
    teach = { 'exori grip', 'Puxa um monstro de até 7 sqm, atordoa por 2 s e te dá um [escudo] de 15% da vida por 6 s.', 'Drags a monster from up to 7 sqm, stuns it for 2 s and gives you a [shield] of 15% of your health for 6 s.', { 'Gancho do Carrasco', 'The Hook' },
        short = { 'puxa 1 monstro, [escudo] de 15% por 6 s', 'pulls 1 monster, 15% [shield] for 6 s' }, mana = 120, cool = 12 },
    facts = { { 'skillshot/knight.lua', 'hook:mana(120)' }, { 'skillshot/knight.lua', 'hook:cooldown(12 * 1000)' }, { 'skillshot/knight.lua', 'HOOK_RANGE = 7\n' }, { 'skillshot/knight.lua', 'HOOK_STUN_MS = 2000\n' }, { 'skillshot/knight.lua', 'HOOK_SHIELD = 0.15 ' }, { 'skillshot/knight.lua', 'HOOK_SHIELD_MS = 6000\n' } },
    play = function(s, v)
        local me, foe = s:me(2, 1), s:foe(3, 1)
        s:hp(me, 0.5)
        s:wait(400)
        s:swing(foe, me, 'blood')
        s:drain(me, 0.25, 120)
        s:chip('lowlife', v[1])
        s:wait(400)
        s:bubble(me)
        s:num(me, v[2], S.BLUE, 'guarda')
        s:wait(700)
        s:swing(foe, me, 'block')
        s:wait(1100)
        s:bubble(me, false)
        s:chip()
        s:hp(me, 1)
        local ally = s:ally(1, 1)
        s:fx(ally, 'blue')
        s:chip('party')
        s:wait(700)
        s:throw(ally, foe, 'spear', 'hit')
        s:num({ 1.5, 1 }, v[7], S.GOLD, 'dmg')
        s:wait(1100)
        s:swing(foe, me, 'block')
        s:num({ 1.5, 1 }, v[8], S.BLUE, 'armor')
        s:wait(1100)
        s:num(me, v[5], S.RED, 'hurt')
        s:drain(me, 0.85)
        s:wait(1300)
        s:chip()
        s:light('')
        s:die(ally)
        s:die(foe)
        s:wait(400)
        foe = s:foe(4, 1)
        s:go(me, 1, 1, 200)
        s:light('exori grip')
        s:wait(700)
        s:cast(me, 'exori grip')
        s:throw(me, foe, 'spear', 'hit')
        s:go(foe, 2, 1, 260)
        s:fx(foe, 'stun')
        s:bubble(me)
        s:wait(1500)
    end,
    { when(falls('$1'), '1x a cada $4 min', '1x every $4 min'), shield('$2', '$3') },
    { { 'party', 'Você e a party a até $6 sqm', 'You and the party within $6 sqm' },
        dmg('$7'), { 'armor', '$8', 'dano recebido', 'damage taken' } },
    cost = { { nil, dmg('#1', 'de dano em monstros', 'damage to monsters') }, { nil, { 'hurt', '$5', 'do dano na party cai em você', 'of the party\'s damage hits you' } } },
}
C['knight/C6'] = {
    play = function(s, v)
        local me = s:me(3, 1)
        local a, b, c = s:foe(6, 1), s:foe(1, 1), s:foe(5, 2)
        s:wait(400)
        s:cast(me, 'exeta res')
        s:paint(s:around(3, 1, 3), S.GOLD, '22')
        s:wait(300)
        s:go(a, 4, 1, 220)
        s:go(b, 2, 1, 220)
        s:go(c, 4, 2, 220)
        s:chip('beside', '3+')
        s:swing(a, me, 'block')
        s:num(me, v[4], S.BLUE)
        s:wait(1200)
    end,
    { { 'pull', 'exeta res', 'exeta res' }, { 'pull', 'Puxa', 'e desafia até $1 monstros a $2 sqm', 'and taunts up to $1 monsters within $2 sqm' } },
    { beside('$3'), less('$4') },
}
C['knight/C8'] = {
    play = always({ 'armor', 1, 'armor' }),
    { nil, { 'armor', '$1', 'de dano recebido de monstros', 'damage taken from monsters' } },
}
C['knight/C9'] = {
    play = function(s, v)
        local me = s:me(3, 1)
        local list = { s:foe(4, 1), s:foe(4, 2), s:foe(3, 2) }
        s:chip('beside', v[1])
        s:wait(450)
        s:swing(list[1], me, 'block')
        s:wait(200)
        for i, foe in ipairs(list) do
            s:fx(foe, 'thorns')
            s:drain(foe, 0.8)
            if i < 3 then
                s:num(foe, v[3], S.GOLD)
            end
        end
        s:wait(1300)
    end,
    { when({ 'beside', 'Golpe levado com $1 [colados]', 'Hit with $1 [beside you]' }, 'a cada $2 s', 'every $2 s'),
        { 'again', '$3', 'do [golpe médio] em quem bateu e em volta', 'of your [average hit] on the attacker and around' } },
}

-- ---------------------------------------------------------------- Monk

local function harmony(s, n, colour)
    local pips = s:pips(5, '#f0a040')
    s:fill(pips, n)
    return pips
end

C['monk/M1'] = {
    play = function(s, v)
        local me, foe = s:me(3, 1), s:foe(4, 1)
        local pips = harmony(s, 0)
        for i = 1, 5 do
            s:swing(me, foe, 'hit')
            s:fill(pips, i)
            s:wait(130)
        end
        s:wait(300)
        s:cast(me, 'exori nia')
        s:swing(me, foe, 'slash')
        s:fill(pips, 0)
        s:drain(foe, 0.5)
        s:wait(380)
        s:fx(foe, 'spark')
        s:num(foe, v[2], S.GOLD)
        s:drain(foe, 0.35)
        s:wait(1100)
    end,
    { when({ 'harmonia', 'Soltar $1 de [harmonia]', 'Releasing $1 [harmony]' }, 'a cada $3 s', 'every $3 s'), { 'again', '$2', 'do [golpe médio], mais uma vez', 'of your [average hit], once more' } },
}
C['monk/J1'] = {
    play = oath('nopotion', 1, 2),
    { EACHFERVOR, vowed(dmg('$1'), 1), vowed(heal('$2', 'de cura', 'healing'), 2) },
    { nil, ALLOWED, after = true },
    rule = NOPOTION,
    { { 'morte', 'Cada monstro morto', 'Each monster killed' }, { 'mana', '$3', 'de mana', 'mana' } },
}
C['monk/G1'] = {
    teach = { 'exori sonic pug', 'Um golpe forte no primeiro monstro até 7 sqm. Dá 2 de [harmonia].', 'A hard blow on the first monster up to 7 sqm. Gives 2 [harmony].', { 'Palma Sônica', 'Palma Sônica' },
        short = { 'golpe a até 7 sqm, dá 2 de [harmonia]', 'a blow up to 7 sqm, gives 2 [harmony]' }, mana = 110, cool = 10 },
    facts = { { 'skillshot/skillshot.lua', 'palm:mana(110)' }, { 'skillshot/skillshot.lua', 'palm:cooldown(10 * 1000)' }, { 'skillshot/skillshot.lua', 'PALM_RANGE = 7\n' }, { 'skillshot/skillshot.lua', 'PALM_HARMONY = 2\n' } },
    play = function(s, v)
        local me, foe = s:me(3, 1), s:foe(4, 1)
        local pips = harmony(s, 5)
        s:wait(500)
        s:cast(me, 'exori gran nia')
        s:swing(me, foe, 'slash')
        s:fill(pips, 0)
        s:drain(foe, 0.6)
        s:wait(420)
        s:swing(me, foe, 'slash')
        s:num(foe, v[2], S.GOLD)
        s:drain(foe, 0.4)
        s:wait(900)
        s:cast(me, 'exori sonic pug')
        s:go(foe, 6, 1, 300)
        s:throw(me, foe, 'flash', 'spark')
        s:drain(foe, 0.1)
        s:wait(1000)
    end,
    { { 'harmonia', 'Soltar $1 de [harmonia] num só alvo', 'Releasing $1 [harmony] on one target' }, { 'again', '$2', 'do golpe, mais uma vez', 'of the hit, once more' } },
    cost = { { nil, area('#1') }, { nil, crowdCost('#2', '#3') } },
}
C['monk/M4'] = {
    play = function(s, v)
        local me, foe = s:me(3, 1), s:foe(4, 1)
        local pips = s:pips(tonumber(v[4]) or 6)
        for i = 1, tonumber(v[4]) or 6 do
            s:swing(me, foe, 'hit')
            s:fill(pips, i)
            s:drain(foe, 1 - 0.12 * i)
            s:num(foe, v[2], S.GOLD)
            s:wait(330)
        end
        s:wait(800)
    end,
    { when(STRIKE, '$1 por segundo', '$1 a second'), strike('$2'), { 'clock', '$4x', 'acumula, cada um por $3 s', 'stacks, each for $3 s' } },
}
C['monk/M2'] = {
    play = kin(2),
    { when({ 'dmg', 'Um golpe seu', 'A hit of yours' }, 'a cada $1 s', 'every $1 s'), { 'fogo', 'Fogo', 'em volta do alvo', 'around the target' } },
    { neighbours('aco', 'de aço', 'Steel'), { 'fogo', '$2', 'do golpe em fogo', 'of the hit as fire' } },
}
C['monk/C1'] = {
    play = function(s, v)
        local me, foe = s:me(3, 1), s:foe(4, 1)
        s:chip('beside1', '1')
        s:wait(500)
        s:swing(me, foe, 'slash')
        s:num(foe, v[1], S.GOLD)
        s:drain(foe, 0.6)
        s:wait(1300)
    end,
    { { 'beside1', 'Um só monstro [colado]', 'Just one monster [beside you]' }, strike('$1') },
}
C['monk/C2'] = {
    play = function(s, v)
        local me, foe = s:me(3, 1), s:foe(4, 1)
        harmony(s, 5)
        s:wait(450)
        s:swing(me, foe, 'slash')
        s:num(foe, v[1], S.GOLD)
        s:drain(foe, 0.7)
        s:wait(900)
        s:cast(me, 'exori gran nia')
        s:swing(me, foe, 'slash')
        s:badge(foe, 'root')
        s:drain(foe, 0.4)
        s:wait(1200)
    end,
    { FULLHARM, strike('$1') },
    { { 'spell', 'exori gran nia', 'exori gran nia' }, { 'root', '$2 s', 'com o alvo [preso]', 'with the target [rooted]' } },
}
C['monk/C3'] = {
    play = solo(walking(1, 2)),
    { ALONE },
    { MOVING, less('$1'), dmg('$2', 'de dano em monstros', 'damage to monsters') },
}
C['monk/C7'] = {
    play = function(s, v)
        local me, foe = s:me(3, 1), s:foe(4, 1)
        s:hp(foe, 0.3)
        s:chip('foelow', v[2])
        s:wait(600)
        s:swing(me, foe, 'slash')
        s:num(foe, v[1], S.GOLD)
        s:drain(foe, 0.1)
        s:wait(1300)
    end,
    { foeUnder('$2'), dmg('$1') },
}
C['monk/G2'] = {
    teach = { 'exori dra pug', 'Um dragão corre 5 sqm na mira, 3 de largura, e fere tudo. Gasta a [harmonia] para bater mais.', 'A dragon runs 5 sqm along your aim, 3 wide, and hits it all. It spends [harmony] to hit harder.', { 'Chute do Dragão', 'Chute do Dragão' },
        short = { 'fere tudo 5 sqm à frente', 'hits all 5 sqm ahead' }, mana = 160, cool = 12 },
    facts = { { 'skillshot/monk.lua', 'kick:mana(160)' }, { 'skillshot/monk.lua', 'kick:cooldown(12 * 1000)' }, { 'skillshot/monk.lua', 'KICK_LENGTH = 5\n' } },
    play = function(s, v)
        local me = s:me(1, 1)
        local list = { s:foe(3, 1), s:foe(4, 0), s:foe(5, 1), s:foe(6, 2) }
        s:wait(400)
        s:cast(me, 'exori dra pug')
        for x = 2, 6 do
            s:boom({ { x, 0 }, { x, 1 }, { x, 2 } }, 'fire')
            s:wait(90)
        end
        for _, foe in ipairs(list) do
            s:drain(foe, 0.5)
        end
        for i = 1, 4 do
            s:num(me, TramaScheme.times(v[1], i), '#c8e6f0')
            s:wait(300)
        end
        s:go(list[1], 2, 1, 200)
        s:swing(list[1], me, 'dodge')
        s:wait(1100)
    end,
    { { 'area', 'Cada monstro atingido em área', 'Each monster hit by an area blow' }, { 'dodge', '$1', 'de esquiva por $3 s (até $2)', 'dodge for $3 s (up to $2)' } },
    { beside('$4'), area('$5') },
    cost = {
        { nil, { 'still', '#1', 'de dano recebido, parado #2 s', 'damage taken, still for #2 s' } },
        { nil, bossCost('#3'), strikeCost('#4') },
    },
}
C['monk/M3'] = {
    play = function(s, v)
        local me = s:me(3, 1)
        local list = { s:foe(4, 1), s:foe(3, 2), s:foe(2, 1), s:foe(5, 2), s:foe(1, 0), s:foe(4, 0) }
        local pips = harmony(s, 2)
        me.w:raise()
        s:wait(450)
        s:swing(me, list[1], 'slash')
        for i = 2, 3 do
            s:fx(list[i], 'slash')
            s:drain(list[i], 0.7)
        end
        s:num(list[3], v[1], S.GOLD)
        s:drain(list[1], 0.6)
        s:wait(500)
        s:fill(pips, 4)
        s:num(me, v[4], '#f0a040')
        s:wait(1200)
    end,
    { { 'mira', 'flurry', 'flurry' }, { 'beside', '$1', 'do golpe em quem está [colado] em você', 'of the hit on whoever is [beside you]' } },
    { { 'beside', '$2 monstros a $3 sqm', '$2 monsters within $3 sqm' }, { 'harmonia', '$4', 'de [harmonia] por flurry', '[harmony] per flurry' } },
}
C['monk/C4'] = {
    play = crowded(3, 1),
    { beside('$2'), area('$1') },
}
C['monk/C5'] = {
    play = function(s, v)
        local me = s:me(1, 1)
        local a, b, c = s:foe(2, 1), s:foe(4, 0), s:foe(5, 2)
        s:wait(450)
        s:cast(me, 'exori med pug')
        s:swing(me, a, 'slash')
        s:drain(a, 0.6)
        s:throw(a, b, 'flash', 'spark')
        s:drain(b, 0.6)
        s:throw(b, c, 'flash', 'spark')
        s:drain(c, 0.6)
        s:wait(1200)
    end,
    { { 'spell', 'exori med pug', 'exori med pug' }, { 'again', '+$1', 'alvos: o golpe salta', 'targets: the hit leaps' } },
    { nil, area('$2') },
}
C['monk/G3'] = {
    teach = { 'exani tera pug', 'Aparece até 4 sqm de onde estava e atordoa por 1,5 s quem está ao lado. Dá 1 de [harmonia].', 'You appear up to 4 sqm away and stun for 1.5 s whoever is beside you. Gives 1 [harmony].', { 'Passo Fantasma', 'Passo Fantasma' },
        short = { 'salta 4 sqm, atordoa 1,5 s ao lado', 'leap 4 sqm, stun 1.5 s beside you' }, mana = 100, cool = 18 },
    facts = { { 'skillshot/monk.lua', 'step:mana(100)' }, { 'skillshot/monk.lua', 'step:cooldown(18 * 1000)' }, { 'skillshot/monk.lua', 'STEP_RANGE = 4\n' }, { 'skillshot/monk.lua', 'STEP_STUN_MS = 1500\n' }, { 'skillshot/monk.lua', 'STEP_HARMONY = 1\n' } },
    play = saved(function(s, v, me, foe)
        s:fx(me, 'blue')
        s:num(me, v[3], S.GREEN)
        s:drain(me, 0.55)
        s:bubble(me)
        s:wait(900)
        s:swing(me, foe, 'slash')
        s:drain(foe, 0.7)
        s:num(me, v[1], S.GREEN)
        s:drain(me, 0.65)
        s:wait(700)
        s:bubble(me, false)
        s:cast(me, 'exani tera pug')
        s:fx(me, 'purple')
        s:go(me, 6, 1, 60)
        s:fx(6, 1, 'spark')
    end),
    { when({ 'dmg', 'Um golpe seu', 'A hit of yours' }, '1 por segundo', 'once a second'), heal('$1', 'do dano dele vira cura', 'of its damage heals you') },
    { when(falls('$2'), '1x a cada $6 min', '1x every $6 min'), heal('$3', 'da sua vida, na hora', 'of your health, at once'), shield('$4', '$5') },
    cost = { { nil, dmg('#1', 'de dano em monstros', 'damage to monsters') } },
}
C['monk/C6'] = {
    play = function(s, v)
        local me, foe = s:me(3, 1), s:foe(4, 1)
        harmony(s, 5)
        s:wait(500)
        s:swing(foe, me, 'block')
        s:num(me, v[1], S.BLUE)
        s:drain(me, 0.9)
        s:wait(1300)
    end,
    { FULLHARM, { 'armor', '$1', 'de dano recebido de monstros', 'damage taken from monsters' } },
}
C['monk/C8'] = {
    play = function(s, v)
        local me = s:me(3, 1)
        s:hp(me, 0.6)
        s:wait(500)
        s:fx(me, 'teleport')
        s:wait(250)
        s:num(me, v[1], S.GREEN)
        s:drain(me, 0.8)
        s:wait(400)
        s:num(me, v[1], S.BLUE)
        s:wait(1200)
    end,
    { when({ 'harmonia', 'Assumir uma [virtude]', 'Taking a [virtue]' }, 'a cada $3 s', 'every $3 s'), { 'life', '$1', 'da sua vida de volta', 'of your health back' }, { 'mana', '$1', 'da sua mana de volta', 'of your mana back' } },
    uses = { [2] = '1' },
}
local function healsParty(words, value, n)
    return function(s, v)
        local me = s:me(3, 1)
        local list = { s:ally(5, 1), s:ally(1, 2) }
        for _, a in ipairs(list) do
            s:hp(a, 0.4)
        end
        s:hp(me, 0.4)
        s:wait(450)
        s:cast(me, words)
        s:paint(s:around(3, 1, 3), S.GREEN, '20')
        s:fx(me, 'blue')
        s:drain(me, 0.9)
        s:wait(250)
        for _, a in ipairs(list) do
            s:fx(a, 'blue')
            s:num(a, v[value], S.GREEN)
            s:drain(a, 0.7)
        end
        s:wait(1300)
    end
end
C['monk/C9'] = {
    play = healsParty('exura mas nia', 2),
    { { 'spell', 'restore balance', 'restore balance' }, { 'party', '$2', 'da cura também na party a $1 sqm', 'of the heal also on the party within $1 sqm' } },
    { nil, allies('$3') },
}

-- ---------------------------------------------------------------- Paladin

C['paladin/M1'] = {
    play = marks('paladin', 1, 2),
    { STRIKE, { 'marca', '$1 s', 'com o alvo [marcado]', 'with the target [marked]' } },
    { MARKED, dmg('$2') },
}
C['paladin/J1'] = {
    play = oath('nopotion', 1, 2),
    { EACHFERVOR, vowed(dmg('$1'), 1), vowed(heal('$2', 'de cura', 'healing'), 2) },
    { nil, ALLOWED, after = true },
    rule = NOPOTION,
    tens = { [3] = 1, [4] = 2 },
}
C['paladin/G1'] = {
    teach = { 'exori gran san vis', 'Uma flecha de até 12 sqm. Quanto mais longe o alvo, mais fere e por mais tempo ele fica [preso].', 'An arrow that flies 12 sqm. The farther the target, the harder it hits and the longer it stays [rooted].', { 'Flecha do Crepúsculo', 'Flecha do Crepúsculo' },
        short = { 'flecha de 12 sqm, deixa [preso]', 'an arrow, 12 sqm, leaves [rooted]' }, mana = 140, cool = 14 },
    facts = { { 'skillshot/paladin.lua', 'arrow:mana(140)' }, { 'skillshot/paladin.lua', 'arrow:cooldown(14 * 1000)' }, { 'skillshot/paladin.lua', 'ARROW_RANGE = 12\n' } },
    play = function(s, v)
        local me, foe = s:me(1, 1), s:foe(6, 1)
        s:chip('still', '0 s')
        s:wait(450)
        s:chip('still', v[1] .. ' s')
        s:paint({ { 1, 1 } }, S.GOLD, '50')
        s:cast(me, 'exori gran san vis')
        s:throw(me, foe, 'holy', 'holyarea')
        s:num(foe, v[2], S.GOLD)
        s:drain(foe, 0.6)
        s:wait(1000)
        local pips = s:pips(3)
        for i = 1, 3 do
            if i == 1 then
                s:cast(me, 'exori con')
            end
            s:throw(me, foe, 'ethereal', 'hit')
            s:fill(pips, i)
            s:drain(foe, 0.6 - 0.08 * i)
            s:wait(300)
        end
        s:throw(me, foe, 'ethereal', 'hit')
        s:throw(me, foe, 'ethereal', 'hit')
        s:drain(foe, 0.1)
        s:wait(1000)
    end,
    { still('$1'), { 'mira', '$2', 'em golpes e flechas', 'to strikes and arrows' } },
    { { 'mira', '$3º exori con seguido no mesmo alvo', 'exori con no. $3 in a row on one target' }, { 'again', '$4x', 'lanças de uma vez', 'spears at once' } },
    cost = {
        { nil, walkCost('#2', '#1') },
        { nil, crowdCost('#4', '#3') },
        { nil, area('#5') },
    },
}
C['paladin/C1'] = {
    play = planted('paladin', 1, 2),
    { still('$1'), strike('$2') },
}
C['paladin/C2'] = {
    play = marks('bow', 1, 3, true),
    { when(CRIT, '$2 por segundo', '$2 a second'), { 'marca', '$1 s', 'com o alvo [marcado]', 'with the target [marked]' } },
    { MARKED, dmg('$3') },
}
C['paladin/C3'] = {
    play = solo(function(s, v)
        local me, foe = s:me(1, 1), s:foe(5, 1)
        s:hp(foe, 0.15)
        s:chip('foelow', v[1])
        s:wait(600)
        s:throw(me, foe, 'arrow', 'holyarea')
        s:drain(foe, 0, 100)
        s:wait(120)
        s:die(foe)
        s:wait(1200)
    end),
    { ALONE },
    { { 'basic', 'Ataque básico', 'Basic attack' }, { 'execute', 'Mata', 'monstro abaixo de $1 de vida', 'a monster under $1 health' }, { 'boss', 'Não', 'vale em bosses e raros', 'on bosses and rares' } },
}
C['paladin/C7'] = {
    play = function(s, v)
        local me, a, b = s:me(1, 1), s:foe(4, 1), s:foe(5, 1)
        s:wait(450)
        s:cast(me, 'exori con')
        s:throw(me, a, 'ethereal', 'hit')
        s:drain(a, 0.6)
        s:throw(a, b, 'ethereal', 'hit')
        s:num(b, v[1], S.GOLD)
        s:drain(b, 0.8)
        s:wait(1200)
    end,
    { { 'mira', 'exori con atravessa o alvo', 'exori con goes through the target' }, { 'again', '$1', 'do golpe em quem está logo atrás', 'of the hit on who is right behind' } },
}
C['paladin/M2'] = {
    play = function(s, v)
        local me, foe = s:me(1, 1), s:foe(5, 1)
        s:wait(400)
        s:throw(me, foe, 'ethereal', 'roots')
        s:badge(foe, 'root')
        s:badge(foe, 'slow')
        s:drain(foe, 0.8)
        s:wait(800)
        s:throw(me, foe, 'ethereal', 'hit')
        s:num(foe, v[4], S.GOLD)
        s:drain(foe, 0.5)
        s:wait(1200)
    end,
    { when(STRIKE, 'a cada $1 s', 'every $1 s'), { 'root', '$2 s', 'com o alvo [preso]', 'with the target [rooted]' }, { 'slow', '$3 s', 'com ele [lento]', 'with it [slowed]' } },
    { { 'root', 'Alvo [preso]', '[Rooted] target' }, dmg('$4') },
}
C['paladin/M4'] = {
    play = function(s, v)
        local me = s:me(1, 1)
        local a, b, c = s:foe(5, 1), s:foe(6, 1), s:foe(5, 2)
        local pips = s:pips(8)
        s:fill(pips, 5)
        s:wait(300)
        for i = 6, 8 do
            s:throw(me, a, 'arrow', 'blood')
            s:fill(pips, i)
            s:drain(a, 1.5 - i * 0.1)
            s:wait(250)
        end
        s:boom(s:around(5, 1, 1), 'holy')
        for _, foe in ipairs({ a, b, c }) do
            s:num(foe, v[2], S.HOLY)
            s:drain(foe, foe.hp - 0.3)
        end
        s:wait(1300)
    end,
    { { 'basic', 'A cada $1 ataques básicos', 'Every $1 basic attacks' }, { 'sagrado', '$2', 'da flecha em luz, no alvo e em volta', 'of the arrow as light, on the target and around' } },
}
C['paladin/G2'] = {
    teach = { 'exevo gran san vis', 'Um círculo de 3x3 na mira. Raios caem 1 s depois, o dobro no centro.', 'A 3x3 circle at your aim. Lightning falls 1 s later, double in the middle.', { 'Chuva de Juízo', 'Chuva de Juízo' },
        short = { 'raios em 3x3, o dobro no centro', 'lightning on 3x3, double inside' }, mana = 400, cool = 20 },
    facts = { { 'skillshot/paladin.lua', 'judgement:mana(400)' }, { 'skillshot/paladin.lua', 'judgement:cooldown(20 * 1000)' }, { 'skillshot/paladin.lua', 'JUDGEMENT_DELAY = 1000 ' }, { 'skillshot/paladin.lua', 'JUDGEMENT_CENTER = 2 ' } },
    play = function(s, v)
        local me = s:me(1, 1)
        local list = { s:foe(5, 1), s:foe(6, 1), s:foe(5, 2) }
        s:wait(350)
        s:cast(me, 'exevo gran san vis')
        local ring = s:paint(s:around(5, 1, 1), S.HOLY, '40')
        s:wait(900)
        ring:destroy()
        s:boom(s:around(5, 1, 1), 'holyarea')
        for _, foe in ipairs(list) do
            s:drain(foe, 0.45)
        end
        s:wait(700)
        s:go(list[1], 2, 1, 350)
        s:go(list[3], 1, 2, 350)
        s:chip('beside', '2+')
        s:swing(me, list[1], 'holy')
        s:num(list[1], v[2], S.GOLD)
        s:drain(list[1], 0.2)
        s:wait(1200)
    end,
    { { 'beside', '$1 ou mais [colados]', '$1 or more [beside you]' }, dmg('$2') },
    { { 'beside', '$3 ou mais [colados]', '$3 or more [beside you]' }, less('$4') },
    { { 'morte', '$5 mortes em área', '$5 area kills' }, { 'area', 'Maior', 'a próxima divine caldera', 'the next divine caldera' } },
    cost = {
        { nil, { 'beside0', '#1', 'de dano sem monstro [colado]', 'damage with none [beside you]' } },
        { nil, bossCost('#2'), { 'mira', '#3', 'em [alvo único] e ataque básico', '[single-target] and basic attack', brief = { '[alvo único] e ataque básico', '[single-target] and basic attack' } } },
    },
}
C['paladin/C4'] = {
    play = deathBeside('paladin', function(s, v, foe, near)
        s:boom(s:around(foe.x, foe.y, 1), 'holyarea')
        for _, a in ipairs(near) do
            s:num(a, v[3], S.HOLY)
            s:drain(a, 0.6)
        end
    end),
    { { 'morte', 'Morto pela divine caldera', 'Killed by divine caldera' }, { 'sagrado', '$3', 'do [golpe médio] dela, em $1x$2 sqm', 'of its [average hit], over $1x$2 sqm' } },
}
C['paladin/C5'] = {
    play = function(s, v)
        local me = s:me(3, 1)
        local list = { s:foe(5, 1), s:foe(1, 2) }
        s:wait(350)
        s:cast(me, 'exevo mas san')
        s:boom(s:around(3, 1, 2), 'holyarea')
        local floor = s:paint(s:around(3, 1, 2), S.HOLY, '34')
        for i = 1, 3 do
            s:wait(620)
            for _, foe in ipairs(list) do
                s:fx(foe, 'holy')
                s:num(foe, v[2], S.HOLY)
                s:drain(foe, 0.8 - 0.15 * i)
            end
        end
        s:wait(700)
        floor:destroy()
    end,
    { { 'area', 'divine caldera', 'divine caldera' }, { 'sagrado', '$1x $2', 'do golpe no chão, 1 por segundo', 'of the hit on the ground, 1 a second' } },
    { { 'area', 'divine grenade', 'divine grenade' }, { 'again', '$3', 'do golpe, mais uma vez', 'of the hit, once more' } },
}
C['paladin/M3'] = {
    play = function(s, v)
        local n, most = 0, 0
        for side, info in pairs(v.near) do
            most = most + (side > 0 and info.counts and 1 or 0)
            n = n + (side > 0 and info.counts and info.on and 1 or 0)
        end
        local me = s:me(1, 1)
        local a, b, c = s:foe(4, 1), s:foe(5, 1), s:foe(4, 2)
        s:wait(350)
        s:chip('risco', v[1])
        s:boom({ { 4, 1 }, { 5, 1 }, { 4, 2 }, { 5, 2 } }, 'holy')
        for _, foe in ipairs({ a, b, c }) do
            s:drain(foe, 0.7)
        end
        s:wait(850)
        s:boom(s:around(5, 1, 1), 'holyarea')
        s:light(v[4])
        s:num(b, TramaScheme.times(v[4], n > 0 and n or most), S.HOLY, 'sagrado')
        s:drain(a, 0.45)
        s:drain(b, 0.4)
        s:drain(c, 0.45)
        s:wait(1900)
        local near = s:hexes(v.near)
        s:wait(250)
        for i, hex in pairs(near) do
            if v.near[i].counts and v.near[i].on then
                s:lightHex(hex, S.GOLD)
            end
        end
        s:count(n, v[4])
        s:light('sagrado')
        s:wait(2300)
        s:noHexes()
    end,
    { { 'area', 'Monstro atingido em área', 'Monster hit by an area spell', { '$1', '$1' } }, { 'sagrado', '$4', 'do golpe explode', 'of the hit bursts' }, { 'clock', '$2 s', 'depois, a $3 sqm em volta', 'later, $3 sqm all around' } },
    { neighbours('sagrado', 'sagrados', 'Holy') },
}
C['paladin/G3'] = {
    teach = { 'exori con vis', 'Uma lança que salta para mais 3 monstros, 15% mais forte a cada salto.', 'A spear that leaps to 3 more monsters, 15% harder each time.', { 'Lança Ricochete', 'Lança Ricochete' },
        short = { 'salta para mais 3, +15% cada', 'leaps to 3 more, +15% each' }, mana = 120, cool = 1 },
    facts = { { 'skillshot/paladin.lua', 'spear:mana(120)' }, { 'skillshot/paladin.lua', 'spear:cooldown(1000)' }, { 'skillshot/paladin.lua', 'SPEAR_BOUNCES = 3\n' }, { 'skillshot/paladin.lua', 'SPEAR_BOUNCE_BONUS = 0.15\n' } },
    play = saved(function(s, v, me, foe)
        s:bubble(me)
        s:num(me, v[4], S.BLUE)
        s:wait(700)
        s:swing(foe, me, 'block')
        s:wait(400)
        local b, c = s:foe(6, 0), s:foe(6, 2)
        s:cast(me, 'exori con vis')
        s:throw(me, foe, 'spear', 'hit')
        s:drain(foe, 0.6)
        s:throw(foe, b, 'spear', 'hit')
        s:drain(b, 0.6)
        s:throw(b, c, 'spear', 'hit')
        s:drain(c, 0.6)
    end),
    { nil, heal('$1', 'de cura, em você e em aliados', 'healing, on you and on allies'), less('$2') },
    { when(falls('$3'), '1x a cada $6 min', '1x every $6 min'), shield('$4', '$5') },
    cost = { { nil, dmg('#1', 'de dano em monstros', 'damage to monsters') } },
}
C['paladin/C6'] = {
    play = function(s)
        local me, foe = s:me(1, 1), s:foe(6, 0)
        s:wait(300)
        s:cast(me, 'utamo tempo san')
        s:go(me, 2, 1, 260)
        s:throw(me, foe, 'arrow', 'blood')
        s:drain(foe, 0.7)
        s:go(me, 4, 1, 260)
        s:throw(me, foe, 'arrow', 'blood')
        s:drain(foe, 0.4)
        s:wait(1100)
    end,
    { { 'passo', 'swift foot', 'swift foot' }, { 'basic', 'Ataca', 'enquanto corre', 'while you run: you can attack' } },
}
C['paladin/C8'] = {
    play = healsParty('exura gran san', 2),
    { { 'cura', 'exura gran san', 'exura gran san' }, { 'party', '$2', 'da cura também na party a $1 sqm', 'of the heal also on the party within $1 sqm' } },
}
C['paladin/C9'] = {
    play = struck(function(s, v, me, foe)
        s:fx(foe, 'holyarea')
        s:badge(foe, 'sagrado')
        s:chip('risco', v[1])
        s:wait(600)
        s:swing(foe, me, 'block')
        s:num(me, v[2], S.BLUE)
    end),
    { when(TAKEN, 'a cada $5 s', 'every $5 s'), { 'risco', '$1', 'de chance de ofuscar quem bate', 'chance to dazzle the attacker' }, { 'armor', '$2', 'de dano recebido por $3 s', 'damage taken for $3 s' } },
    uses = { [4] = '1' },
}

-- ---------------------------------------------------------------- Druid

C['druid/M1'] = {
    play = dot('druid', 'poison', 'poison', S.POISON, 4, 1),
    { STRIKE, { 'poison', '$1*4', 'do golpe em veneno, em $3 s', 'of the hit as poison, over $3 s' } },
    uses = { [1] = '4%', [2] = '2' },
}
C['druid/J1'] = {
    play = oath('noshield', 1, 2),
    { EACHFERVOR, vowed(dmg('$1'), 1), vowed(heal('$2', 'de cura', 'healing'), 2) },
    { nil, BROKEN, after = true },
    rule = { 'noshield', 'Lute sem escudo, livro ou magic shield', 'No shield, spellbook or magic shield' },
}
C['druid/G1'] = {
    teach = { 'exori frigo vis', 'Um golpe forte de gelo no primeiro monstro até 8 sqm, que fica atordoado por 1,5 s.', 'A hard blow of ice on the first monster up to 8 sqm, stunned for 1.5 s.', { 'Estilhaço de Gelo', 'Ice Shard' },
        short = { 'gelo a até 8 sqm, atordoa 1,5 s', 'ice up to 8 sqm, stuns 1.5 s' }, mana = 220, cool = 10 },
    facts = { { 'skillshot/druid.lua', 'shard:mana(220)' }, { 'skillshot/druid.lua', 'shard:cooldown(10 * 1000)' }, { 'skillshot/druid.lua', 'SHARD_RANGE = 8\n' }, { 'skillshot/druid.lua', 'SHARD_STUN_MS = 1500\n' }, { cell = { status = 'slow', pct = 40, ms = 4000 } } },
    play = function(s, v)
        local me, foe, b = s:me(1, 1), s:foe(5, 1), s:foe(6, 1)
        s:wait(350)
        s:cast(me, 'exori frigo vis')
        s:throw(me, foe, 'ice', 'icehit')
        s:badge(foe, 'marca')
        s:drain(foe, 0.6)
        s:wait(800)
        s:throw(me, foe, 'smallice', 'icehit')
        s:num(foe, v[1], S.GOLD)
        s:drain(foe, 0.35)
        s:badge(foe, 'slow')
        s:wait(800)
        s:throw(me, foe, 'smallice', 'icehit')
        s:drain(foe, 0, 100)
        s:die(foe)
        s:wait(200)
        s:boom(s:around(5, 1, 1), 'ice')
        s:drain(b, 0.6)
        s:wait(1100)
    end,
    { { 'mira', 'Golpes e runas', 'Strikes and runes' }, dmg('$1', 'de dano, e alvo [marcado]', 'damage, target [marked]'), { 'slow', '40%', 'mais [lento] por 4 s (e waves)', '[slower] for 4 s (waves too)' } },
    { { 'morte', 'Alvo [lento] que morre', 'A [slowed] target dies' }, { 'gelo', 'Explode', 'em gelo e fere a 1 sqm', 'into ice, hurting 1 sqm' } },
    cost = { { nil, area('#1') }, { nil, crowdCost('#2', '#3') } },
}
C['druid/C1'] = {
    play = deathBeside('druid', function(s, v, foe, near)
        s:boom(s:around(foe.x, foe.y, 1), 'venom')
        for _, a in ipairs(near) do
            s:badge(a, 'poison')
        end
        for i = 1, 3 do
            for _, a in ipairs(near) do
                s:num(a, v[2], S.POISON)
                s:drain(a, 1 - 0.2 * i)
            end
            s:wait(650)
        end
    end),
    { { 'morte', 'Cada monstro que você mata', 'Each monster you kill' }, { 'poison', '$2', 'do [golpe médio] a cada $3 s, por $4 s, em quem está a $1 sqm', 'of your [average hit] every $3 s, for $4 s, within $1 sqm' } },
}
C['druid/C2'] = {
    play = function(s, v)
        local me, foe = s:me(1, 1), s:foe(5, 1)
        s:wait(350)
        s:cast(me, 'exori max frigo')
        s:throw(me, foe, 'ice', 'giantice')
        s:badge(foe, 'slow')
        s:drain(foe, 0.6)
        s:wait(900)
        s:throw(me, foe, 'smallearth', 'poison')
        s:num(foe, v[2], S.GOLD)
        s:drain(foe, 0.4)
        s:wait(1200)
    end,
    { { 'gelo', 'exori max frigo', 'exori max frigo' }, { 'slow', '$1 s', 'com o alvo [lento]', 'with the target [slowed]' } },
    { SLOWED, dmg('$2') },
}
C['druid/C3'] = {
    play = solo(function(s, v)
        local me = s:me(1, 1)
        local list = { s:foe(5, 0), s:foe(6, 2) }
        s:chip('clock', v[1] .. ' s')
        s:wait(500)
        s:fx(3, 1, 'bigplants')
        local tree = s:icon(3, 1, 'tree', 32)
        s:paint({ { 3, 1 } }, S.GREEN, '40')
        for i = 1, 4 do
            local foe = list[i % 2 + 1]
            s:throw({ x = 3, y = 1 }, foe, 'earth', 'thorns')
            s:drain(foe, foe.hp - 0.25)
            s:wait(400)
        end
        s:wait(700)
        tree:setVisible(true)
    end),
    { ALONE },
    { when({ 'basic', 'Em combate', 'In combat' }, 'a cada $1 s', 'every $1 s'), { 'tree', '$3 s', 'com uma árvore que fere a $2 sqm', 'with a tree that hits within $2 sqm' } },
}
C['druid/C7'] = {
    play = onBadge('ice', 'slow', 1),
    { SLOWED, { 'gelo', '$1', 'no exori gran frigo', 'to exori gran frigo' } },
}
C['druid/M2'] = {
    play = function(s, v)
        local me = s:me(1, 1)
        local foe, b, c = s:foe(4, 1), s:foe(5, 1), s:foe(4, 2)
        s:badge(foe, 'fogo')
        s:fx(foe, 'burn')
        s:wait(600)
        s:throw(me, foe, 'smallice', 'icehit')
        s:wait(150)
        s:boom(s:around(4, 1, 1), 'poff')
        s:unbadge(foe)
        for _, a in ipairs({ foe, b, c }) do
            s:num(a, v[2], S.ICE)
            s:badge(a, 'slow')
            s:drain(a, 0.65)
        end
        s:wait(1500)
    end,
    { when({ 'fogo', 'Gelo em alvo em chamas', 'Ice on a burning target' }, 'a cada $1 s', 'every $1 s'), { 'gelo', '$2', 'do golpe em gelo, a $3 sqm', 'of the hit as ice, within $3 sqm' }, { 'slow', '$4 s', 'com os atingidos [lentos]', 'with those hit [slowed]' } },
}
C['druid/M4'] = {
    play = kin(1),
    { neighbours('terra', 'de terra', 'Earth'), dmg('$1', 'de dano de golpes e de área', 'strike and area damage'), heal('$2', 'de cura', 'healing') },
}
C['druid/G2'] = {
    teach = { 'exevo frigo grav', 'Uma parede de 5 sqm por 5 s. Ninguém passa; quem encosta se fere e fica 40% mais [lento].', 'A wall 5 sqm wide for 5 s. Nothing walks through; who touches it is hurt and 40% [slower].', { 'Muralha Glacial', 'Glacial Wall' },
        short = { 'parede de 5 sqm por 5 s', 'a 5 sqm wall for 5 s' }, mana = 300, cool = 24 },
    facts = { { 'skillshot/druid.lua', 'wall:mana(300)' }, { 'skillshot/druid.lua', 'wall:cooldown(24 * 1000)' }, { 'skillshot/druid.lua', 'WALL_HALF = 2 ' }, { 'skillshot/druid.lua', 'WALL_MS = 5000 ' }, { 'skillshot/druid.lua', 'WALL_SLOW = -0.4 ' }, { cell = { status = 'slow', pct = 40, ms = 3000 } } },
    play = function(s, v)
        local me = s:me(1, 1)
        local list = { s:foe(6, 1), s:foe(5, 0), s:foe(6, 2) }
        s:wait(350)
        s:cast(me, 'exevo frigo grav')
        s:boom({ { 4, 0 }, { 4, 1 }, { 4, 2 } }, 'giantice')
        local wall = s:paint({ { 4, 0 }, { 4, 1 }, { 4, 2 } }, S.ICE, 'a0')
        s:go(list[1], 5, 1, 350)
        s:fx(list[1], 'icehit')
        s:drain(list[1], 0.8)
        s:wait(700)
        wall:destroy()
        s:chip('still', v[1] .. ' s')
        s:cast(me, 'exevo gran mas frigo')
        s:boom(s:around(5, 1, 2), 'tornado')
        for _, foe in ipairs(list) do
            s:badge(foe, 'root')
            s:drain(foe, 0.4)
        end
        s:num(list[1], v[5], S.GOLD)
        s:wait(1300)
    end,
    { still('$1'), area('$5'), { 'root', '$2 s', 'com os atingidos [presos], a cada $4 s', 'with those hit [rooted], every $4 s' }, { 'slow', '40%', 'mais [lentos] por 3 s, até a $3 sqm', '[slower] for 3 s, up to $3 sqm' } },
    { when({ 'area', '[UE]', '[UE]' }, 'a cada $6 s', 'every $6 s'), { 'area', 'Maior', 'a área atingida', 'the area it hits' } },
    cost = {
        { nil, walkCost('#1', '#2') },
        { nil, bossCost('#3'), strikeCost('#4') },
    },
}
C['druid/M3'] = {
    facts = { { cell = { status = 'slow', pct = 30, ms = 3000 } } },
    play = function(s, v)
        local me = s:me(1, 1)
        local a, b = s:foe(5, 1), s:foe(6, 2)
        local pips = s:pips(3)
        for i = 1, 3 do
            s:boom({ { 5, 1 }, { 6, 1 }, { 5, 2 }, { 6, 2 } }, 'poison')
            s:fill(pips, i)
            s:drain(a, 1 - 0.08 * i)
            s:drain(b, 1 - 0.08 * i)
            s:wait(420)
        end
        for _ = 1, 2 do
            s:boom(s:around(5, 1, 2), 'ice')
            for _, foe in ipairs({ a, b }) do
                s:num(foe, v[4], S.ICE)
                s:drain(foe, foe.hp - 0.2)
            end
            s:wait(700)
        end
        s:badge(a, 'slow')
        s:badge(b, 'slow')
        s:wait(900)
    end,
    { { 'area', '$1 magias de área ou $2 acertos de runa', '$1 area spells or $2 rune hits' }, { 'gelo', '$3x $4', 'do golpe em granizo, a $5 sqm', 'of the hit as hail, within $5 sqm' }, { 'slow', '30%', 'mais [lento] por 3 s, quem está ali', '[slower] for 3 s, whoever is there' } },
}
C['druid/C4'] = {
    play = function(s, v)
        local me = s:me(1, 1)
        local list = { s:foe(4, 1), s:foe(5, 0), s:foe(6, 2) }
        s:wait(350)
        s:cast(me, 'exevo gran mas frigo')
        s:boom(s:around(5, 1, 2), 'tornado')
        for _, foe in ipairs(list) do
            s:badge(foe, 'slow')
            s:drain(foe, 0.7)
        end
        s:wait(1200)
        for _, foe in ipairs(list) do
            s:unbadge(foe)
        end
        s:cast(me, 'exevo gran mas tera')
        s:boom(s:around(5, 1, 2), 'bigplants')
        for _, foe in ipairs(list) do
            s:badge(foe, 'root')
            s:drain(foe, 0.4)
        end
        s:wait(1300)
    end,
    { { 'gelo', 'eternal winter', 'eternal winter' }, { 'slow', '$1 s', 'com os atingidos [lentos]', 'with those hit [slowed]' } },
    { { 'terra', 'wrath of nature', 'wrath of nature' }, { 'root', '$2 s', 'com os atingidos [presos]', 'with those hit [rooted]' } },
}
C['druid/C5'] = {
    play = planted('druid', 2, 1),
    { still('$2'), { 'area', '$1', 'de dano em área e de runas', 'area and rune damage' } },
    { { 'morte', 'Cada morte pela [UE]', 'Each kill by a [UE]' }, { 'party', '$3', 'da vida em cura na party (até $4)', 'of their health healed on the party (up to $4)' } },
}
C['druid/G3'] = {
    teach = { 'exori tera vis', 'Raízes de 3x3 deixam [presos] por 2,5 s. Neles, suas magias ferem 20% mais.', 'Roots of 3x3 hold for 2.5 s. Your spells hit what is [rooted] 20% harder.', { 'Raízes Errantes', 'Wandering Roots' },
        short = { 'deixa [presos] em 3x3 por 2,5 s', 'a 3x3 [rooted] for 2.5 s' }, mana = 240, cool = 16 },
    facts = { { 'skillshot/druid.lua', 'seed:mana(240)' }, { 'skillshot/druid.lua', 'seed:cooldown(16 * 1000)' }, { 'skillshot/druid.lua', 'SEED_ROOT_MS = 2500\n' }, { 'skillshot/druid.lua', 'SEED_BONUS = 1.2 ' } },
    play = function(s, v)
        local me, foe = s:me(3, 1), s:foe(4, 1)
        s:hp(me, 0.6)
        s:wait(500)
        s:cast(me, 'exura vita')
        s:fx(me, 'blue')
        s:drain(me, 1)
        s:wait(350)
        s:fx(foe, 'thorns')
        s:num(foe, v[4], S.POISON)
        s:drain(foe, 0.8)
        s:wait(1300)
        s:swing(foe, me, 'blood')
        s:drain(me, 0.25, 150)
        s:chip('lowlife', v[1])
        s:wait(450)
        s:fx(me, 'blue')
        s:num(me, v[2], S.GREEN)
        s:drain(me, 0.55)
        s:wait(1300)
        s:cast(me, 'exori tera vis')
        s:fx(foe, 'roots')
        s:badge(foe, 'root')
        s:light('exori tera vis')
        s:drain(foe, 0.6)
        s:wait(1200)
    end,
    { { 'cura', 'Cada cura sua', 'Each heal of yours' }, { 'terra', '$4', 'dela fere os [colados] no curado', 'of it hurts those [beside] the healed' } },
    { when(falls('$1'), '1x a cada $3 min', '1x every $3 min'), heal('$2', 'da sua vida, na hora', 'of your health, at once') },
    cost = { { nil, dmg('#1', 'de dano de golpes e de área', 'strike and area damage') } },
}
C['druid/C6'] = {
    play = function(s, v)
        local me, ally = s:me(1, 1), s:ally(5, 1)
        s:hp(ally, 0.4)
        s:hp(me, 0.5)
        s:wait(450)
        s:cast(me, 'exura sio')
        s:fx(ally, 'blue')
        s:drain(ally, 0.9)
        s:wait(350)
        s:fx(me, 'blue')
        s:num(me, v[1], S.GREEN)
        s:drain(me, 0.75)
        s:wait(1300)
    end,
    { { 'cura', 'exura sio', 'exura sio' }, { 'life', '$1', 'da cura em você também', 'of the heal on you too' } },
    { nil, allies('$2') },
}
C['druid/C8'] = {
    play = function(s, v)
        local me, ally = s:me(3, 1), s:ally(5, 1)
        s:hp(me, 0.4)
        s:hp(ally, 0.4)
        s:badge(ally, 'poison')
        s:badge(ally, 'fogo')
        s:wait(500)
        s:cast(me, 'exura gran mas res')
        s:boom(s:around(4, 1, 1), 'plants')
        s:unbadge(ally)
        for i = 1, 4 do
            for _, a in ipairs({ me, ally }) do
                s:num(a, v[1], S.GREEN)
                s:drain(a, 0.4 + 0.12 * i)
            end
            s:wait(560)
        end
    end,
    { { 'cura', 'mass healing deixa flores', 'mass healing leaves flowers' }, heal('$1', 'da vida por segundo, por $2 s', 'of health a second, for $2 s'), { 'free', 'Limpa', 'veneno, fogo e sangramento da party', 'poison, fire and bleeding from the party' } },
}
C['druid/C9'] = {
    play = struck(function(s, v, _, foe)
        s:fx(foe, 'icehit')
        s:badge(foe, 'slow')
        s:num(foe, v[1] .. ' s', S.ICE)
    end),
    { when(TAKEN, 'a cada $3 s', 'every $3 s'), { 'slow', '$1 s', 'com quem bateu [lento]', 'with the attacker [slowed]' } },
    { nil, less('$4') },
    uses = { [2] = '1' },
}

-- ---------------------------------------------------------------- Sorcerer

C['sorcerer/M1'] = {
    play = function(s, v)
        local me = s:me(1, 1)
        local a, b, c = s:foe(5, 1), s:foe(6, 1), s:foe(5, 2)
        local pips = s:pips(3)
        for i = 1, 3 do
            s:throw(me, a, 'energy', 'energy')
            s:fill(pips, i)
            s:drain(a, 1 - 0.12 * i)
            s:wait(330)
        end
        for _, foe in ipairs({ a, b, c }) do
            s:fx(foe, 'purple')
            s:num(foe, v[2], S.ENERGY)
            s:drain(foe, foe.hp - 0.25)
        end
        s:wait(1400)
    end,
    { { 'mira', 'A cada $1 golpes de [alvo único]', 'Every $1 [single-target] hits' }, { 'energia', '$2', 'do golpe em energia, no alvo e em volta', 'of the hit as energy, on the target and around' } },
}
C['sorcerer/J1'] = {
    play = oath('noshield', 1),
    { EACHFERVOR, vowed(dmg('$1'), 1) },
    { nil, BROKEN, after = true },
    rule = { 'noshield', 'Lute sem magic shield e sem livro', 'No magic shield and no spellbook' },
    tens = { [2] = 1 },
}
C['sorcerer/G1'] = {
    teach = { 'exevo gran vis', 'Diga uma vez para carregar, até 1,5 s, e outra para soltar um raio de 4 a 10 sqm.', 'Say it once to charge, up to 1.5 s, and again to release a beam of 4 to 10 sqm.', { 'Raio Arcano', 'Raio Arcano' },
        short = { 'raio carregado, até 10 sqm', 'a charged beam, up to 10 sqm' }, mana = 500 },
    facts = { { 'skillshot/sorcerer.lua', 'BEAM_MANA = 500\n' }, { 'skillshot/sorcerer.lua', 'BEAM_FULL_MS = 1500\n' }, { 'skillshot/sorcerer.lua', 'BEAM_MIN_LENGTH = 4\n' }, { 'skillshot/sorcerer.lua', 'BEAM_MAX_LENGTH = 10\n' },
        { 'ascensao/06_sorcerer.lua', 'getMaxHealth() * 0.25' }, { 'ascensao/06_sorcerer.lua', 'pw(player, "dread", 5, 60)' }, { 'ascensao/06_sorcerer.lua', 'hit.value * 0.4, hit.value * 0.5' } },
    play = function(s, v)
        local me, foe = s:me(1, 1), s:foe(4, 1)
        s:hp(foe, 0.1)
        s:chip('foelow', v[1])
        s:wait(600)
        s:throw(me, foe, 'sd', 'death')
        s:drain(foe, 0, 100)
        s:wait(120)
        s:die(foe)
        s:wait(800)
        s:chip()
        local a, b = s:foe(4, 1), s:foe(6, 1)
        s:cast(me, 'exevo gran vis')
        s:fx(me, 'spark')
        s:wait(700)
        for x = 2, 7 do
            s:fx(x, 1, 'energy')
        end
        s:drain(a, 0.4)
        s:drain(b, 0.4)
        s:wait(1200)
    end,
    { STRIKE, { 'execute', 'Mata', 'abaixo de $1 de vida (não boss)', 'under $1 health (not bosses)' } },
    { foeUnder('$3'), dmg('$2') },
    { { 'morte', 'exori mort em alvo abaixo de 25%', 'exori mort on a target under 25%' }, dmg('+60%'), { 'area', '40% a 50%', 'a 1 sqm, se matar', 'within 1 sqm, if it kills', en = '40 to 50%' } },
    cost = { { nil, area('#1') }, { nil, crowdCost('#2', '#3') } },
}
C['sorcerer/C1'] = {
    play = marks('death', 1, 3),
    { when(STRIKE, 'a cada $1 s', 'every $1 s'), { 'marca', '$2 s', 'com o alvo [marcado]', 'with the target [marked]' } },
    { MARKED, dmg('$3') },
}
C['sorcerer/C2'] = {
    play = function(s, v)
        local me, foe = s:me(1, 1), s:foe(5, 1)
        s:chip('clock', v[1] .. ' s')
        s:wait(500)
        s:fx(me, 'death')
        s:num(me, '-' .. v[2], S.RED)
        s:drain(me, 0.85)
        s:wait(800)
        s:chip('aco', v[3])
        s:throw(me, foe, 'sd', 'death')
        s:num(foe, v[3], S.GOLD)
        s:drain(foe, 0.6)
        s:wait(1200)
    end,
    { when({ 'basic', 'Em combate', 'In combat' }, 'a cada $1 s', 'every $1 s'), { 'life', '-$2', 'da sua vida', 'of your health' }, dmg('$3', 'de dano por $4 s', 'damage for $4 s') },
}
C['sorcerer/C3'] = {
    play = function(s, v)
        local me, foe = s:me(1, 1), s:foe(5, 1)
        s:chip('risco', v[1])
        s:wait(400)
        s:cast(me, 'exori max vis')
        s:throw(me, foe, 'energy', 'thunder')
        s:drain(foe, 0.55)
        s:wait(500)
        s:throw(me, foe, 'energy', 'thunder')
        s:num(foe, v[2], S.GOLD)
        s:drain(foe, 0.3)
        s:wait(800)
        s:cast(me, 'exori mort')
        s:throw(me, foe, 'death', 'death')
        s:drain(foe, 0, 100)
        s:die(foe)
        s:wait(250)
        s:num(me, v[3], S.BLUE)
        s:wait(1100)
    end,
    { { 'mira', 'exori max', 'exori max' }, { 'risco', '$1', 'de chance de repetir com $2', 'chance to repeat at $2' } },
    { { 'morte', 'Matar com exori mort', 'Killing with exori mort' }, { 'mana', '$3', 'da mana', 'of your mana' }, { 'clock', '-$4 s', 'na recarga do exori max', 'on the exori max cooldown' } },
}
C['sorcerer/C7'] = {
    play = onBadge('death', 'marca', 1),
    { MARKED, dmg('$1') },
    { { 'marca', 'Quem marca', 'What marks' }, { 'morte', '', 'Maldição Profunda, Sobrecarga e Peste', 'Deep Curse, Overcharge and Plague' } },
}
C['sorcerer/M4'] = {
    play = deathBeside('death', function(s, _, _, near)
        for _, a in ipairs(near) do
            s:fx(a, 'redsmoke')
            s:badge(a, 'marca')
        end
        s:wait(600)
    end, true),
    { { 'morte', 'Morre um monstro [marcado]', 'A [marked] monster dies' }, { 'marca', '$1 s', 'com os vizinhos dele [marcados]', 'with its neighbours [marked]' } },
    { neighbours('marca', 'de marca', 'Mark'), { 'marca', '$2', 'de dano em alvos [marcados]', 'damage on [marked] targets' } },
}
C['sorcerer/M2'] = {
    play = function(s, v)
        local me, foe = s:me(1, 1), s:foe(5, 1)
        s:chip('risco', v[1])
        s:wait(450)
        s:throw(me, foe, 'energy', 'energy')
        s:drain(foe, 0.7)
        s:wait(300)
        s:fx(foe, 'sky')
        s:fx(foe, 'thunder')
        s:num(foe, v[2], S.ENERGY)
        s:drain(foe, 0.35)
        s:wait(1400)
    end,
    { { 'dmg', 'Cada acerto', 'Each hit' }, { 'risco', '$1', 'de chance de um raio', 'chance of a lightning bolt' }, { 'energia', '$2', 'do golpe, no elemento mais fraco do alvo', 'of the hit, in the target\'s weakest element' } },
    { { 'lowlife', 'Você abaixo de $3 de vida', 'You under $3 health' }, { 'risco', '$4', 'de chance', 'chance' } },
}
C['sorcerer/G2'] = {
    teach = { 'exevo meteor', 'Cai na mira depois de 1,5 s, o dobro no centro, e o chão queima por 3 s.', 'Falls at your aim after 1.5 s, double in the middle, and the ground burns for 3 s.', { 'Meteoro', 'Meteoro' },
        short = { 'cai na mira e queima por 3 s', 'falls at your aim, burns for 3 s' }, mana = 900, cool = 60 },
    facts = { { 'skillshot/skillshot.lua', 'meteor:mana(900)' }, { 'skillshot/skillshot.lua', 'meteor:cooldown(60 * 1000)' }, { 'skillshot/skillshot.lua', 'METEOR_DELAY = 1500 ' }, { 'skillshot/skillshot.lua', 'METEOR_BURN_TICKS = 3 ' } },
    play = function(s, v)
        local me = s:me(1, 1)
        local list = { s:foe(5, 1), s:foe(6, 1), s:foe(5, 2), s:foe(4, 0) }
        s:wait(350)
        s:cast(me, 'exevo meteor')
        local ring = s:paint(s:around(5, 1, 1), S.FIRE, '40')
        s:fx(5, 1, 'redsmoke')
        s:wait(800)
        s:throw({ 7, -1 }, { 5, 1 }, 'rock')
        ring:destroy()
        s:boom(s:around(5, 1, 1), 'fire')
        s:fx(5, 1, 'explosion')
        for _, foe in ipairs(list) do
            s:drain(foe, 0.45)
        end
        s:wait(900)
        s:cast(me, 'exevo gran mas flam')
        s:boom(s:around(5, 1, 2), 'fireball')
        for _, foe in ipairs(list) do
            s:drain(foe, 0.15)
        end
        s:num(me, '-' .. v[1] .. ' s', S.FIRE)
        s:wait(1300)
    end,
    { { 'area', 'A cada $2 [UE]s', 'Every $2 [UE]s' }, { 'fogo', '1', 'meteoro cai de graça', 'meteor falls for free' } },
    { { 'area', 'Cada [UE]', 'Each [UE]' }, { 'clock', '-$1 s', 'na recarga do Meteoro', 'on the Meteoro cooldown' } },
    { beside('$3'), area('$4') },
    cost = {
        { nil, { 'beside', '#1', 'de dano recebido com #2+ [colados]', 'damage taken with #2+ [beside]' } },
        { nil, bossCost('#3'), strikeCost('#4') },
    },
}
C['sorcerer/M3'] = {
    play = deathBeside('fire', function(s, v, foe, near)
        s:boom(s:around(foe.x, foe.y, 1), 'fire')
        for _, a in ipairs(near) do
            s:num(a, v[1], S.FIRE)
            s:drain(a, 0.7)
        end
    end),
    { when({ 'morte', 'Monstro que você mata', 'Monster you kill' }, 'a cada $2 s', 'every $2 s'), { 'fogo', '$1', 'do [golpe médio] nos vizinhos dele', 'of your [average hit] on its neighbours' } },
}
C['sorcerer/C5'] = {
    play = function(s, v)
        local me = s:me(1, 1)
        local foe, b = s:foe(5, 1), s:foe(4, 2)
        s:wait(300)
        s:cast(me, 'exevo gran mas flam')
        s:boom(s:around(5, 1, 2), 'fireball')
        local floor = s:paint(s:around(5, 1, 2), S.FIRE, '30')
        for i = 1, 3 do
            s:wait(480)
            s:fx(foe, 'burn')
            s:fx(b, 'burn')
            s:num(foe, v[2], S.FIRE)
            s:drain(foe, 0.8 - 0.12 * i)
            s:drain(b, 0.8 - 0.12 * i)
        end
        s:wait(500)
        floor:destroy()
        s:cast(me, 'exevo gran mas vis')
        s:boom(s:around(5, 1, 1), 'energy')
        s:badge(foe, 'energia')
        s:badge(b, 'energia')
        s:wait(700)
        s:throw(me, foe, 'fire', 'burn')
        s:num(foe, v[4], S.GOLD)
        s:drain(foe, 0.15)
        s:wait(1100)
    end,
    { { 'fogo', 'hell\'s core queima o chão', 'hell\'s core burns the ground' }, { 'fogo', '$1x $2', 'do golpe', 'of the hit' } },
    { { 'energia', 'rage of the skies eletrifica', 'rage of the skies electrifies' }, { 'fogo', '$4', 'do seu fogo neles, por $3 s', 'from your fire on them, for $3 s' } },
}
C['sorcerer/C4'] = {
    play = solo(function(s, v)
        local me, foe, b = s:me(1, 1), s:foe(3, 1), s:foe(5, 1)
        s:chip('risco', v[2])
        s:light(v[2])
        s:wait(400)
        s:throw(me, foe, 'energy', 'energy')
        s:drain(foe, 0.7)
        s:wait(300)
        -- (it does not touch him: his square is not painted)
        local floor = {}
        for _, at in ipairs(s:around(3, 1, 2)) do
            if at[1] ~= 1 or at[2] ~= 1 then
                table.insert(floor, at)
            end
        end
        s:paint(floor, S.ENERGY, '20')
        s:fx(foe, 'sky')
        s:fx(b, 'sky')
        s:fx(b, 'thunder')
        s:fx(foe, 'thunder')
        s:num(foe, v[3], S.ENERGY)
        s:num(b, v[3], S.ENERGY)
        s:drain(foe, 0.45)
        s:drain(b, 0.6)
        s:wait(1300)
    end),
    { ALONE },
    { nil, dmg('$1') },
    { STRIKE, { 'risco', '$2', 'de chance de um raio', 'chance of a lightning bolt' }, { 'energia', '$3', 'do golpe, nele e a até $4 sqm', 'of the hit, on it and within $4 sqm' } },
}
C['sorcerer/G3'] = {
    teach = { 'exevo vis mort', 'Puxa para o centro os monstros a 2 sqm da mira e os deixa 60% mais [lentos] por 3 s.', 'Pulls monsters within 2 sqm of your aim to the middle, 60% [slower] for 3 s.', { 'Esfera do Vazio', 'Esfera do Vazio' },
        short = { 'puxa a 2 sqm, 60% mais [lentos]', 'pulls within 2 sqm, 60% [slower]' }, mana = 400, cool = 18 },
    facts = { { 'skillshot/sorcerer.lua', 'orb:mana(400)' }, { 'skillshot/sorcerer.lua', 'orb:cooldown(18 * 1000)' }, { 'skillshot/sorcerer.lua', 'ORB_RADIUS = 2\n' }, { 'skillshot/sorcerer.lua', 'ORB_SLOW = -0.6 ' }, { 'skillshot/sorcerer.lua', 'ORB_SLOW_MS = 3000\n' } },
    play = function(s, v)
        local me = s:me(1, 1)
        local list = { s:foe(4, 0), s:foe(6, 2), s:foe(5, 2) }
        s:wait(350)
        s:cast(me, 'exevo vis mort')
        s:fx(5, 1, 'purple')
        s:paint({ { 5, 1 } }, S.ENERGY, '60')
        s:go(list[1], 5, 0, 200)
        s:go(list[2], 6, 1, 200)
        s:fx(5, 1, 'death')
        for _, foe in ipairs(list) do
            s:badge(foe, 'slow')
            s:drain(foe, 0.7)
        end
        s:wait(800)
        s:bubble(me)
        s:go(list[3], 2, 1, 450)
        s:swing(list[3], me, 'energy')
        s:wait(200)
        s:fx(list[3], 'energy')
        s:num(list[3], v[1], S.ENERGY)
        s:drain(list[3], 0.5)
        s:wait(1200)
    end,
    { BUBBLE, { 'again', '$1', 'de cada golpe volta em quem bateu', 'of each blow goes back to the attacker' }, { 'armor', '-$2', 'de dano recebido', 'damage taken' } },
    cost = { { nil, { 'beside1', '#1', 'de dano com monstro [colado]', 'damage with a monster [beside you]' } } },
}
C['sorcerer/C6'] = {
    play = function(s, v)
        local me, foe = s:me(3, 1), s:foe(4, 1)
        s:bubble(me)
        s:wait(500)
        s:swing(foe, me, 'energy')
        s:num(me, '-' .. v[1], S.BLUE)
        s:wait(1400)
    end,
    { BUBBLE, { 'armor', '-$1', 'de dano recebido', 'damage taken' } },
}
C['sorcerer/C8'] = {
    play = function(s, v)
        local me, foe = s:me(1, 1), s:foe(5, 1)
        s:hp(foe, 0.3)
        s:wait(500)
        s:throw(me, foe, 'energy', 'energy')
        s:drain(foe, 0, 100)
        s:wait(120)
        s:die(foe)
        s:wait(250)
        s:fx(me, 'blue')
        s:num(me, v[1], S.BLUE)
        s:wait(1300)
    end,
    { { 'morte', 'Cada monstro morto', 'Each monster killed' }, { 'mana', '$1', 'da sua mana de volta', 'of your mana back' } },
}
C['sorcerer/C9'] = {
    play = function(s, v)
        local me = s:me(1, 1)
        s:wait(500)
        s:cast(me, 'exani vis')
        s:fx(me, 'teleport')
        s:wait(150)
        s:paint({ { 2, 1 }, { 3, 1 }, { 4, 1 } }, S.ENERGY, '30')
        s:go(me, 4, 1, 40)
        s:fx(4, 1, 'teleport')
        s:wait(1500)
    end,
    { { 'spell', 'Magia nova: exani vis', 'New spell: exani vis' }, { 'teleport', '$1 sqm', 'de teleporte para onde você olha', 'of teleport towards where you look' } },
}

-- ---------------------------------------------------------------- Fortuna

local function face(n)
    return 'die' .. n
end

C['fortuna/G1'] = {
    play = function(s, v)
        local me, foe = s:me(3, 1), s:foe(4, 1)
        s:wait(350)
        s:swing(me, foe, 'crit')
        s:dice(me, 6)
        s:fx(foe, 'explosion')
        s:num(foe, '+' .. v[4], S.GOLD)
        s:drain(foe, 0.4)
        s:wait(1000)
        s.rolled:destroy()
        s:swing(me, foe, 'crit')
        s:drain(foe, 0.2)
        s:dice(me, 1)
        s:num(me, '-' .. v[8], S.RED)
        s:wait(1100)
    end,
    { nil, critChance('$10') },
    { when({ 'crit', 'Crítico rola um dado', 'A critical rolls a die' }, 'a cada $2 s', 'every $2 s'),
        { face(6), '+$4', 'no crítico', 'to the critical' }, { face(5), '+$6', 'no crítico', 'to the critical' }, { face(1), '-$8', 'do seu dano por $9 s', 'of your damage for $9 s' } },
    cost = { { nil, area('#1') }, { nil, crowdCost('#2', '#3') } },
    uses = { [1] = '1', [3] = '6', [5] = '5', [7] = '1' },
}
C['fortuna/G2'] = {
    play = function(s, v)
        local me, foe = s:me(3, 1), s:foe(4, 1)
        local pips = s:pips(4)
        for i = 1, 4 do
            s:swing(foe, me, 'blood')
            s:drain(me, 1 - 0.12 * i)
            s:fill(pips, i)
            s:num(me, v[1], S.GOLD)
            s:wait(380)
        end
        s:wait(250)
        s:boom(s:around(3, 1, 1, true), 'hit')
        s:num(foe, v[3], S.GOLD)
        s:drain(foe, 0.4)
        s:wait(1200)
    end,
    { { 'hurt', 'Cada golpe de monstro que você leva', 'Each monster hit you take' }, { 'area', '$1', 'de dano em área por $2 s (até $3)', 'area damage for $2 s (up to $3)' } },
    cost = {
        { nil, { 'hurt', '#1', 'de dano recebido por golpe levado, por #2 s (até #3)', 'damage taken per hit you take, for #2 s (up to #3)' } },
        { nil, boss('#4') },
    },
}
C['fortuna/G3'] = {
    -- the six, in a small table (the numbers are the server's faces, in its
    -- order; schemes_test.lua compares them)
    omens = {
        { 'omen1', '-10%', 'dano', 'damage', 'Corvo', 'Crow' },
        { 'omen2', '+6%', 'dano, [alvo único]', '[single-target]', 'Lobo', 'Wolf' },
        { 'omen3', '+6%', 'dano em área', 'area damage', 'Matilha', 'Pack' },
        { 'omen4', '-3%', 'dano recebido', 'damage taken', 'Casco', 'Shell' },
        { 'omen5', '+10%', 'cura, 3% da vida', 'healing, 3% life', 'Fonte', 'Spring' },
        { 'omen6', '+4%', '-2% recebido', '-2% taken', 'Sol', 'Sun', tail = { 'dano', 'dealt' } },
    },
    play = function(s, v)
        local me, foe = s:me(3, 1), s:foe(4, 1)
        s:swing(me, foe, 'hit')
        s:wait(300)
        s:dice(me, 2)
        s:omen(2)
        s:wait(700)
        s:over(me, 'omen2')
        s:fx(me, 'green')
        s:swing(me, foe, 'slash')
        s:drain(foe, 0.7)
        s:wait(1100)
        s:over(me, nil)
        s:omen(nil)
        s:dice(me, 5)
        s:omen(5)
        s:wait(700)
        s:over(me, 'omen5')
        s:fx(me, 'blue')
        s:wait(1400)
        s:omen(nil)
    end,
    { { 'clock', 'Em combate', 'In combat' }, { 'die6', 'Sorteia', '1 de 6 [presságios] a cada $1 s', '1 of 6 [omens] every $1 s', en = 'Rolls' } },
    uses = { [2] = '15' }, -- (each lasts until the next)
    cost = { { nil, dmg('#1', 'de dano, sempre', 'damage, always') } },
    usesCost = { [2] = '1', [3] = '6', [4] = '10%' }, -- (the crow's, in the table)
}
C['fortuna/J1'] = {
    play = oath('nopotion', 1),
    { EACHFERVOR, vowed(dmg('$1'), 1) },
    { nil, ALLOWED, after = true },
    rule = NOPOTION,
    { when({ 'risco', 'O dado rola na luta', 'The die rolls in combat' }, 'a cada $2 s', 'every $2 s'), { face(6), 'Enche', 'o [Fervor]', 'your [Fervor] is filled', en = 'Full' }, { face(1), 'Zera', 'o [Fervor]', 'your [Fervor] is gone', en = 'Zero' } },
    uses = { [3] = '6', [4] = '1' },
}
C['fortuna/M1'] = {
    play = function(s, v)
        local me, foe = s:me(3, 1), s:foe(4, 1)
        s:chip('risco', v[1])
        s:swing(me, foe, 'hit')
        s:drain(foe, 0.8)
        s:wait(200)
        local coin = s:icon(3, 0, 'coin', 22)
        s:wait(500)
        s:swing(me, foe, 'slash')
        s:num(foe, v[3], S.GOLD)
        s:drain(foe, 0.55)
        s:wait(900)
        coin:destroy()
        s:swing(me, foe, 'hit')
        s:icon(3, 0, 'coinback', 22)
        s:wait(450)
        s:num(me, v[4], S.RED)
        s:drain(me, 0.85)
        s:wait(1100)
    end,
    { when({ 'coin', '$1 dos golpes jogam a moeda', '$1 of hits toss the coin' }, '$2 por s', '$2 a s'), { 'coin', '$3', 'do golpe, mais uma vez (cara)', 'of the hit, once more (heads)' }, { 'coinback', '$4', 'da sua vida (coroa)', 'of your health (tails)' } },
}
C['fortuna/M2'] = {
    play = function(s, v)
        local me = s:me(3, 1)
        local a, b, c = s:foe(4, 1), s:foe(5, 1), s:foe(4, 2)
        s:chip('risco', v[1])
        s:wait(400)
        s:swing(me, a, 'crit')
        s:drain(a, 0.6)
        s:wait(250)
        s:boom({ { 5, 1 }, { 4, 2 }, { 5, 0 }, { 5, 2 } }, 'explosion')
        for _, foe in ipairs({ b, c }) do
            s:num(foe, v[2], S.GOLD)
            s:drain(foe, 0.7)
        end
        s:wait(1300)
    end,
    { { 'crit', '$1 dos seus críticos estouram', '$1 of your criticals burst' }, { 'area', '$2', 'do golpe em quem está a $3 sqm do alvo', 'of the hit within $3 sqm of the target' } },
}
C['fortuna/M3'] = {
    play = saved(function(s, v, me)
        s:dice(me, 6)
        s:fx(me, 'blue')
        s:num(me, v[4], S.GREEN)
        s:drain(me, 0.45)
        s:bubble(me)
    end),
    { when({ 'lowlife', 'Ao cair abaixo de $1, rola o dado', 'Falling under $1 rolls the die' }, 'a cada $2 s', 'every $2 s'),
        { face(6), '$4', 'de cura, e o [escudo]', 'healed, and the [shield]' }, { face(5), '$7', 'da vida em [escudo] ($5 ou $6)', 'of your health as a [shield] ($5 or $6)' },
        { face(3), '$10', 'de dano ($8 ou $9)', 'damage ($8 or $9)' }, { face(1), '-$12', 'de dano', 'damage' } },
    uses = { [3] = '6', [6] = '5', [8] = '2', [9] = '3', [11] = '1' },
}
C['fortuna/M4'] = {
    play = kin(3),
    { when(TAKEN, 'a cada $1 s', 'every $1 s'), { 'again', 'Revida', 'em tudo a $2 sqm de quem bateu', 'at all within $2 sqm of the attacker', en = 'Hits back' } },
    { neighbours('risco', 'de risco', 'Risk'), dmg('$3', 'do [golpe médio] no revide', 'of your [average hit]') },
}
C['fortuna/C1'] = {
    play = planted('fortuna', 2, 1),
    { still('$2'), strike('$1') },
}
C['fortuna/C2'] = {
    play = always({ 'crit', 1 }),
    { nil, critDamage('$1') },
}
C['fortuna/C3'] = {
    play = function(s, _)
        local me, foe = s:me(3, 1), s:foe(4, 1)
        s:swing(me, foe, 'crit')
        s:dice(me, 6)
        s:wait(500)
        s.rolled:destroy()
        s:dice(me, 6)
        s:num(foe, '2x', S.GOLD)
        s:fx(foe, 'explosion')
        s:drain(foe, 0.3)
        s:wait(1300)
    end,
    { { 'risco', 'Seu dado deu $1 ou $2: rola de novo', 'Your die shows $1 or $2: rolls again' }, { 'again', '2x', 'o efeito, se repetir a face', 'the effect, if the face repeats' } },
    { nil, critDamage('$3') },
}
C['fortuna/C7'] = {
    play = always({ 'crit', 1 }),
    { nil, critChance('$1') },
}
C['fortuna/C4'] = {
    play = saved(function(s, v, me, foe)
        s:boom(s:around(me.x, me.y, 1, true), 'hit')
        s:num(foe, v[1], S.GOLD)
        s:drain(foe, 0.5)
    end),
    { { 'lowlife', 'Você abaixo de $2 de vida', 'You under $2 health' }, area('$1') },
}
C['fortuna/C5'] = {
    play = crowded(3, 1),
    { beside('$2'), area('$1') },
}
C['fortuna/C6'] = {
    play = function(s)
        local me, foe = s:me(3, 1), s:foe(4, 1)
        s:swing(me, foe, 'crit')
        s:dice(me, 1)
        s:wait(600)
        s.rolled:destroy()
        s:dice(me, 5)
        s:fx(me, 'green')
        s:wait(1300)
    end,
    { { face(1), 'Seu dado deu $1', 'Your die shows $1' }, { 'again', 'Rola', 'de novo, uma vez', 'again, once', en = 'Rolls' } },
}
C['fortuna/C8'] = {
    play = always({ 'dodge', 1 }),
    { nil, dodge('$1') },
}
C['fortuna/C9'] = {
    play = always({ 'armor', 1, 'armor' }),
    { nil, { 'armor', '$1', 'de dano recebido de monstros', 'damage taken from monsters' } },
}

-- ---------------------------------------------------------------- the heart

C['coracao/H0'] = {
    play = saved(function(s, v, me, foe)
        for _ = 1, 3 do
            s:swing(foe, me, 'blood')
            s:num(me, v[2], S.GOLD)
            s:wait(320)
        end
        s:swing(me, foe, 'explosion')
        s:drain(foe, 0.2)
    end),
    { { 'lowlife', 'Abaixo de $1, a cada golpe que leva', 'Under $1, for each hit you take' }, dmg('$2'), less('$3'), { 'clock', '$5x', 'acumula, cada um por $4 s', 'stacks, each for $4 s' } },
    cost = { { nil, dmg('#1', 'de dano em monstros', 'damage to monsters'), heal('#2', 'na cura das suas magias', 'to your spells\' healing') } },
}
C['coracao/H1'] = {
    play = crowded(2, 3, S.BLUE, 'me'),
    { nil, less('$1') },
    { beside('$2'), { 'armor', '$3', 'de dano recebido, somado', 'damage taken, on top' } },
}
C['coracao/H2'] = {
    play = always({ 'crit', 1 }, { 'hit', 2, 'basic' }),
    { nil, critChance('$1'), basic('$2') },
}
C['coracao/H3'] = {
    play = always({ 'heal', 1, 'cura' }, { 'heal', 2, 'allyheal' }),
    { nil, heal('$1', 'na cura das suas magias', 'to your spells\' healing'), allies('$2') },
}
C['coracao/H4'] = {
    play = always({ 'spell', 1 }, { 'mana', 2 }),
    { nil, { 'energia', '$1', 'de dano de magias', 'spell damage' }, { 'mana', '$2', 'de mana máxima', 'maximum mana' } },
}
C['coracao/H5'] = {
    play = function(s, v)
        local me, foe = s:me(3, 1), s:foe(4, 1)
        local pips = s:pips(2)
        s:wait(300)
        for i = 1, 2 do
            s:swing(me, foe, 'crit')
            s:fill(pips, i)
            s:num(me, v[2], S.GOLD)
            s:drain(foe, 1 - 0.25 * i)
            s:wait(750)
        end
        s:wait(700)
    end,
    { nil, critChance('$1') },
    { CRIT, dmg('$2', 'de dano por $3 s', 'damage for $3 s'), { 'clock', '$4x', 'acumula', 'stacks' } },
}
C['coracao/H6'] = {
    play = walking(2),
    { nil, dodge('$1') },
    { MOVING, { 'armor', '$2', 'de dano recebido de monstros', 'damage taken from monsters' } },
}

-- ---------------------------------------------------------------- the borders

C['fronteira:druid-sorcerer/F1'] = {
    play = always({ 'armor', 1, 'resist' }, { 'armor', 2, 'armor', 'bubble' }),
    { nil, { 'resist', '$1', 'de resistência a fogo, gelo, terra e energia', 'resistance to fire, ice, earth and energy' } },
    { BUBBLE, less('$2') },
}
C['fronteira:druid-sorcerer/F2'] = {
    facts = { { cell = { status = 'slow', pct = 30, ms = 3000 } } },
    play = function(s, v)
        local me, foe = s:me(1, 1), s:foe(5, 1)
        s:badge(foe, 'slow')
        s:wait(450)
        s:throw(me, foe, 'fire', 'burn')
        s:drain(foe, 0.7)
        s:wait(400)
        s:fx(foe, 'fire')
        s:num(foe, v[2], S.FIRE)
        s:drain(foe, 0.5)
        s:wait(1300)
    end,
    { when({ 'slow', 'Fogo em alvo [lento]', 'Fire on a [slowed] target' }, 'a cada $1 s', 'every $1 s'), { 'fogo', '$2', 'do golpe, mais uma vez', 'of the hit, once more' } },
    { { 'area', 'A cada $3 magias de área', 'Every $3 area spells' }, { 'slow', '30%', 'mais [lento] por 3 s, quem ela atinge', '[slower] for 3 s, whoever it hits' } },
}
C['fronteira:druid-sorcerer/F3'] = {
    play = onBadge('fire', 'slow', 1),
    { SLOWED, dmg('$1') },
    { nil, { 'fogo', '$2', 'em magias de fogo e de gelo', 'fire and ice spell damage' } },
}
C['fronteira:fortuna-monk/F1'] = {
    play = struck(function(s, v, me)
        s:chip('risco', v[2])
        s:bubble(me)
        s:num(me, v[3], S.BLUE)
    end, 2),
    { when({ 'still', 'Golpe levado, parado há $1 s', 'Hit after standing still $1 s' }, 'a cada $5 s', 'every $5 s'), { 'risco', '$2', 'de chance de um [escudo]', 'chance of a [shield]' }, shield('$3', '$4') },
}
C['fronteira:fortuna-monk/F2'] = {
    play = function(s, v)
        local me = s:me(3, 1)
        local a, b = s:foe(4, 1), s:foe(3, 2)
        local pips = s:pips(6)
        for i = 1, 6 do
            s:swing(me, a, 'hit')
            s:fill(pips, i)
            s:drain(a, 1 - 0.07 * i)
            s:wait(170)
        end
        s:chip('risco', v[3])
        s:boom({ { 4, 1 }, { 4, 2 }, { 3, 2 }, { 5, 1 }, { 5, 0 } }, 'spark')
        s:num(a, v[4], S.GOLD)
        s:num(b, v[4], S.GOLD)
        s:drain(a, 0.4)
        s:drain(b, 0.8)
        s:wait(1300)
    end,
    { { 'beside', '$2 acertos com $1 ou mais [colados]', '$2 hits with $1 or more [beside you]' }, { 'risco', '$3', 'de chance de um golpe em volta', 'chance of a hit around' }, { 'area', '$4', 'do golpe em volta do alvo', 'of the hit around the target' } },
}
C['fronteira:fortuna-monk/F3'] = {
    play = always({ 'dodge', 1 }, { 'crit', 2 }),
    { nil, dodge('$1'), critChance('$2') },
}
C['fronteira:knight-paladin/F1'] = {
    play = function(s, v)
        local me, foe = s:me(3, 1), s:foe(4, 1)
        s:wait(450)
        s:swing(me, foe, 'crit')
        s:drain(foe, 0.6)
        s:wait(200)
        s:bubble(me)
        s:num(me, v[1], S.BLUE)
        s:wait(600)
        s:swing(foe, me, 'block')
        s:wait(1100)
    end,
    { when(CRIT, 'a cada $3 s', 'every $3 s'), shield('$1', '$2') },
}
C['fronteira:knight-paladin/F2'] = {
    play = function(s, v)
        local me, foe = s:me(3, 1), s:foe(4, 1)
        local pips = s:pips(5)
        for i = 1, 5 do
            s:swing(me, foe, 'blood')
            s:fill(pips, i)
            s:drain(foe, 1 - 0.1 * i)
            s:wait(260)
        end
        s:swing(me, foe, 'slash')
        s:num(foe, v[3], S.GOLD)
        s:drain(foe, 0.3)
        s:wait(1200)
    end,
    { nil, basic('$1') },
    { { 'basic', 'A cada $2 ataques básicos', 'Every $2 basic attacks' }, { 'again', '$3', 'do golpe, mais uma vez', 'of the hit, once more' } },
}
C['fronteira:knight-paladin/F3'] = {
    play = solo(function(s, v)
        local me, foe = s:me(1, 1), s:foe(5, 1)
        s:wait(300)
        s:throw(me, foe, 'arrow', 'crit')
        s:num(foe, v[1], S.GOLD)
        s:drain(foe, 0.6)
        s:wait(1200)
    end),
    { ALONE },
    { nil, basic('$1'), critChance('$2') },
}
C['fronteira:monk-knight/F1'] = {
    play = crowded(2, 3, S.BLUE, 'me'),
    { nil, { 'resist', '$1', 'de resistência física', 'physical resistance' } },
    { beside('$2'), less('$3') },
}
C['fronteira:monk-knight/F2'] = {
    play = kin(1),
    { neighbours('aco', 'de aço', 'Steel'), area('$1'), less('$2') },
}
C['fronteira:monk-knight/F3'] = {
    play = always({ 'hit', 1, 'skill' }, { 'armor', 2, 'resist' }),
    { nil, { 'skill', '$1', 'nas skills de luta e de punho', 'melee and fist skills' }, { 'resist', '$2', 'de resistência física', 'physical resistance' } },
}
C['fronteira:paladin-druid/F1'] = {
    play = function(s, v)
        local me, ally = s:me(1, 1), s:ally(4, 1)
        local a, b = s:foe(5, 1), s:foe(4, 2)
        s:hp(ally, 0.4)
        s:wait(450)
        s:cast(me, 'exura sio')
        s:fx(ally, 'blue')
        s:drain(ally, 0.9)
        s:wait(200)
        for _, foe in ipairs({ a, b }) do
            s:fx(foe, 'holy')
            s:num(foe, v[3], S.HOLY)
            s:drain(foe, 0.75)
        end
        s:wait(1300)
    end,
    { nil, allies('$1') },
    { when({ 'cura', 'Uma cura sua', 'A heal of yours' }, 'a cada $2 s', 'every $2 s'), { 'sagrado', '$3', 'dela nos monstros [colados] no curado', 'of it on monsters [beside] the healed' } },
}
C['fronteira:paladin-druid/F2'] = {
    play = function(s, v)
        s:me(1, 1)
        local a, b = s:foe(5, 1), s:foe(6, 2)
        local pips = s:pips(4)
        for i = 1, 4 do
            s:boom({ { 5, 1 }, { 6, 1 }, { 6, 2 }, { 5, 2 } }, 'holy')
            s:fill(pips, i)
            s:drain(a, 1 - 0.06 * i)
            s:drain(b, 1 - 0.06 * i)
            s:wait(330)
        end
        local floor = s:paint(s:around(5, 1, 2), S.HOLY, '34')
        for _ = 1, 2 do
            s:wait(500)
            for _, foe in ipairs({ a, b }) do
                s:fx(foe, 'holyarea')
                s:num(foe, v[3], S.HOLY)
                s:drain(foe, foe.hp - 0.2)
            end
        end
        s:wait(1000)
        floor:destroy()
    end,
    { { 'area', 'A cada $1 magias de área', 'Every $1 area spells' }, { 'sagrado', '$2x $3', 'do golpe no chão, a $4 sqm do alvo', 'of the hit on the ground, within $4 sqm' } },
}
C['fronteira:paladin-druid/F3'] = {
    play = planted('druid', 1, 2, true),
    { still('$1'), { 'armor', '$2', 'de dano recebido de monstros', 'damage taken from monsters' } },
}
C['fronteira:sorcerer-fortuna/F1'] = {
    play = struck(function(s, v, me)
        s:chip('risco', v[1])
        s:bubble(me)
        s:num(me, v[2], S.BLUE)
    end),
    { when(TAKEN, 'a cada $4 s', 'every $4 s'), { 'risco', '$1', 'de chance de um [escudo]', 'chance of a [shield]' }, shield('$2', '$3') },
}
C['fronteira:sorcerer-fortuna/F2'] = {
    play = function(s, v)
        local me = s:me(1, 1)
        local a, b = s:foe(5, 1), s:foe(6, 1)
        s:chip('risco', v[1])
        s:wait(400)
        s:throw(me, a, 'fire', 'burn')
        s:drain(a, 0.7)
        s:wait(900)
        s:boom(s:around(5, 1, 1), 'energy')
        for _, foe in ipairs({ a, b }) do
            s:num(foe, v[3], S.ENERGY)
            s:drain(foe, foe.hp - 0.3)
        end
        s:wait(1300)
    end,
    { { 'spell', 'Cada magia sua', 'Each spell of yours' }, { 'risco', '$1', 'de chance de explodir em $2 s', 'chance to burst in $2 s' }, { 'energia', '$3', 'do golpe em energia, em volta do alvo', 'of the hit as energy, around the target' } },
}
C['fronteira:sorcerer-fortuna/F3'] = {
    play = always({ 'crit', 1 }, { 'crit', 2 }),
    { nil, critChance('$1'), critDamage('$2') },
}
