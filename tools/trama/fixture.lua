-- A Trama: a whole board in the server's own messages (opcode 140, the
-- protocol of data-otservbr-global/scripts/trama/04_window.lua), to test the
-- window without the server: rules_test.lua, and the fake server of the
-- browser screenshots. The geometry is the server's (00_board.lua, mirrored
-- here): flat-topped cells, axial (q, r), lattice centre (3q, 2r + q), knots
-- at the centre plus E SE SW W NW NE, ids sorted top to bottom then left to
-- right, corners clockwise from the top: knight, paladin, druid, sorcerer,
-- fortuna, monk; the same slots in every sector by rotation. The CONTENT is
-- made up (the content authors write the real cells); stat keys are the
-- motor's (scripts/trama/motor/00_vocab.lua).
--   local F = dofile('tools/trama/fixture.lua')
--   local msg = F.board()          -- the static board, joined
--   local parts = F.parts(2)       -- the same split as the server sends it

local F = {}
F.SECTORS = { 'knight', 'paladin', 'druid', 'sorcerer', 'fortuna', 'monk' }

F.TAGS = { 'a\231o', 'sangue', 'guarda', 'mira', 'sagrado', 'fogo', 'gelo', 'terra', 'energia', 'morte',
    'cura', 'harmonia', 'passo', '\225rea', 'marca', 'sorte', 'risco', 'voto' }

local CONTENT = {
    knight = {
        temas = { 'skill_melee', 'max_health', 'physical_resist', 'life_leech' }, tags = { 'aco', 'guarda', '\225rea', 'mira' },
        grandes = {
            { 'Ceifador', 'Reaver', 'Exori gran ico executa abaixo de 20% de vida.', 'Exori gran ico executes under 20% health.', 'Seus golpes em \225rea fazem 15% menos.', 'Your area blows deal 15% less.', 'asc:knight' },
            { 'Colosso', 'Juggernaut', 'Com 8 ou mais monstros em volta, exori gran \233 gr\225tis e 5x5.', 'With 8 or more monsters around, exori gran is free and 5x5.', 'Exori ico custa o dobro.', 'Exori ico costs twice as much.', 'spell:exori gran' },
            { 'Basti\227o', 'Bastion', 'O dano que o escudo bloqueia vira muni\231\227o do pr\243ximo exori.', 'Damage your shield blocks fuels your next exori.', '-10% de velocidade.', '-10% speed.', 'spell:exori' },
        },
        jurado = { 'Juramento do In\225bal\225vel', 'Oath of the Unmoving', 'Fique parado: o Fervor sobe e sua defesa cresce. Andar quebra o voto.', 'Stand still: Fervor rises and so does your defence. Walking breaks the vow.' },
        mitos = {
            { 'Marca do Corte', 'Cleaving Mark', 'Exori ico marca o alvo: o pr\243ximo exori gran ico nele faz +20%.', 'spell:exori ico' },
            { 'Machado que Volta', 'Returning Axe', 'O machado de exori hur volta e acerta de novo (40%).', 'spell:exori hur' },
            { 'Rachadura', 'Cracked Ground', 'Exori mas deixa o ch\227o rachado por 4 s.', 'spell:exori mas' },
            { 'Escudo do Grupo', 'Party Shield', 'Recebe 25% do dano dos aliados a 3 sqm.', 'spell:utamo tempo' },
            { 'Desafio', 'Challenge', 'Monstros desafiados causam 10% menos por 6 s.', 'spell:exeta res' },
            { 'Sangue Frio', 'Cold Blood', 'Abaixo de 25% de vida, 3 s imune (2 min).', 'spell:exura gran ico' },
        },
    },
    paladin = {
        temas = { 'holy_spell_damage', 'critical_chance', 'damage', 'dodge' }, tags = { 'sagrado', 'mira', 'marca', 'passo' },
        grandes = {
            { 'Olho de Falc\227o', 'Hawkeye', 'Parado 2 s, a pr\243xima flecha faz +35% e atravessa.', 'Standing 2 s, your next arrow deals +35% and pierces.', 'Andar zera a mira.', 'Moving resets your aim.', 'asc:paladin/emblema_paladin_hawkeye' },
            { 'Radiante', 'Radiant', 'A caldeira deixa ch\227o sagrado; mortes nela explodem 3x3.', 'Caldera leaves holy ground; kills on it explode 3x3.', 'Seus tiros simples fazem 10% menos.', 'Your single shots deal 10% less.', 'asc:paladin/emblema_paladin_radiant' },
            { 'Sentinela', 'Warden', 'Salvation cura o grupo a 3 sqm e d\225 um escudo.', 'Salvation heals the party within 3 sqm and shields.', 'Sua cura em voc\234 cai 20%.', 'Your self healing drops 20%.', 'asc:paladin/emblema_paladin_warden' },
        },
        jurado = { 'Juramento da Dist\226ncia', 'Oath of Distance', 'Nunca deixe um monstro encostar: o Fervor sobe a cada tiro.', 'Never let a monster touch you: Fervor rises with each shot.' },
        mitos = {
            { 'Lan\231a Perfurante', 'Piercing Spear', 'Exori con atravessa e acerta o de tr\225s (50%).', 'asc:paladin/circulo_paladin_hawkeye_2' },
            { 'Chuva Tripla', 'Triple Rain', 'O terceiro exori con seguido vira uma chuva de lan\231as.', 'asc:paladin/circulo_paladin_hawkeye_5' },
            { 'Ch\227o Sagrado', 'Holy Ground', 'A caldeira deixa ch\227o sagrado por 3 batidas.', 'asc:paladin/circulo_paladin_radiant_2' },
            { 'Granada Dupla', 'Double Grenade', 'A granada explode de novo (50%).', 'asc:paladin/circulo_paladin_radiant_4' },
            { 'P\233 Ligeiro', 'Swift Foot', 'Swift foot n\227o impede mais de atacar.', 'asc:paladin/circulo_paladin_warden_2' },
            { 'Ofuscar', 'Dazzle', 'Divine dazzle faz os monstros errarem 30% por 3 s.', 'asc:paladin/circulo_paladin_warden_3' },
        },
    },
    druid = {
        temas = { 'ice_spell_damage', 'healing_done', 'max_mana', 'physical_resist' }, tags = { 'gelo', 'terra', 'cura', 'voto' },
        grandes = {
            { 'Presa de Gelo', 'Frostfang', 'Alvo lento que morre explode em gelo.', 'A slowed target that dies explodes in ice.', 'Seu dano de terra cai 15%.', 'Your earth damage drops 15%.', 'asc:druid/emblema_druid_frostfang' },
            { 'Tempestade', 'Tempest', 'A cada 8 s em combate o pr\243ximo UE tem +2 sqm.', 'Every 8 s in combat your next UE gets +2 sqm.', 'Seus golpes \250nicos fazem 10% menos.', 'Your single strikes deal 10% less.', 'asc:druid/emblema_druid_tempest' },
            { 'Verdejante', 'Verdant', 'Salva voc\234 ou um aliado da morte a 30% (5 min).', 'Saves you or an ally from death at 30% (5 min).', 'Seu dano cai 10%.', 'Your damage drops 10%.', 'asc:druid/emblema_druid_verdant' },
        },
        jurado = { 'Juramento da Seiva', 'Oath of the Sap', 'Cure antes de atacar: o Fervor sobe a cada cura no grupo.', 'Heal before you strike: Fervor rises with each party heal.' },
        mitos = {
            { 'Ra\237zes', 'Roots', 'Wrath of nature prende por 1 s.', 'asc:druid/circulo_druid_tempest_2' },
            { 'Inverno Eterno', 'Eternal Winter', 'Eternal winter deixa lento por 4 s.', 'asc:druid/circulo_druid_tempest_3' },
            { 'Flores', 'Flowers', 'Mass healing deixa flores que curam 3%/s.', 'asc:druid/circulo_druid_verdant_3' },
            { 'Purificar', 'Cleanse', 'Mass healing limpa venenos e fogo.', 'asc:druid/circulo_druid_verdant_4' },
            { 'Frio Cortante', 'Biting Cold', 'Exori max frigo deixa lento por 4 s.', 'asc:druid/circulo_druid_frostfang_2' },
            { 'Veneno', 'Venom', 'Exori tera envenena (5x8%).', 'asc:druid/circulo_druid_frostfang_3' },
        },
    },
    sorcerer = {
        temas = { 'fire_spell_damage', 'damage', 'max_mana', 'critical_chance' }, tags = { 'fogo', 'energia', 'morte', '\225rea' },
        grandes = {
            { 'Pavor', 'Dread', 'Exori mort faz +60% abaixo de 25% de vida e a alma explode.', 'Exori mort deals +60% under 25% health and the soul explodes.', 'Sua mana m\225xima cai 10%.', 'Your max mana drops 10%.', 'asc:sorcerer/emblema_sorcerer_dread' },
            { 'Inferno', 'Inferno', 'Mortes por UE explodem 3x3; o 5\186 UE traz um meteoro.', 'UE kills explode 3x3; every 5th UE brings a meteor.', 'Seus golpes \250nicos fazem 10% menos.', 'Your single strikes deal 10% less.', 'asc:sorcerer/emblema_sorcerer_inferno' },
            { 'Arcanista', 'Arcanist', 'Sob o escudo m\225gico, reflete 10% e ensina a Transloca\231\227o.', 'Under magic shield, reflect 10% and learn Translocation.', 'Seu dano cai 8%.', 'Your damage drops 8%.', 'asc:sorcerer/emblema_sorcerer_arcanist' },
        },
        jurado = { 'Juramento da Chama', 'Oath of the Flame', 'S\243 fogo: o Fervor sobe enquanto voc\234 n\227o usar outro elemento.', 'Only fire: Fervor rises while you use no other element.' },
        mitos = {
            { 'Eco', 'Echo', 'Exori max tem 15% de chance de ecoar (50%).', 'asc:sorcerer/circulo_sorcerer_dread_3' },
            { 'Ch\227o em Chamas', 'Burning Ground', 'Hell\'s core deixa o ch\227o em chamas.', 'asc:sorcerer/circulo_sorcerer_inferno_2' },
            { 'C\233u Furioso', 'Raging Sky', 'Rage of the skies faz o alvo levar +15% do seu fogo.', 'asc:sorcerer/circulo_sorcerer_inferno_3' },
            { 'Alma Faminta', 'Hungry Soul', 'Matar com exori mort d\225 1% de mana.', 'asc:sorcerer/circulo_sorcerer_dread_4' },
            { 'Translocar', 'Translocate', 'Ensina exani vis: um salto de 3 sqm.', 'asc:sorcerer/circulo_sorcerer_arcanist_3' },
            { 'Escudo Vivo', 'Living Shield', '-10% de dano sofrido sob o escudo m\225gico.', 'asc:sorcerer/circulo_sorcerer_arcanist_1' },
        },
    },
    fortuna = {
        temas = { 'critical_chance', 'dodge', 'damage', 'speed' }, tags = { 'sorte', 'risco', 'marca', 'passo' },
        grandes = {
            { 'Favorito da Sorte', 'Fortune\'s Favourite', 'Cada sorte a seu favor rola duas vezes: fica a melhor.', 'Every roll in your favour is rolled twice: the better stays.', 'As contra voc\234 tamb\233m: fica a pior.', 'Those against you too: the worse stays.', 'tag:sorte' },
            { 'Dado Viciado', 'Loaded Die', 'Seus cr\237ticos rolam um dado: 6 \233 dano triplo.', 'Your crits roll a die: 6 is triple damage.', '1 \233 um golpe que n\227o faz nada.', '1 is a blow that deals nothing.', 'tag:risco' },
            { 'Mito de Vidro', 'Glass Myth', '+40% de dano.', '+40% damage.', '-40% de vida m\225xima.', '-40% max health.', 'tag:critico' },
        },
        jurado = { 'Juramento do Apostador', 'Gambler\'s Oath', 'Lute abaixo de 50% de vida: o Fervor sobe; curar acima quebra o voto.', 'Fight under 50% health: Fervor rises; healing above breaks the vow.' },
        mitos = {
            { 'Press\225gio', 'Omen', 'A cada 10 min um press\225gio, bom ou ruim, por 2 min.', 'tag:sorte' },
            { 'Sangue e Ouro', 'Blood Money', 'Mortes abaixo de 30% de vida: +20% de sorte no cr\237tico.', 'tag:risco' },
            { 'Moeda no Ar', 'Coin Toss', 'Ao ser acertado, 10% de chance de esquivar o pr\243ximo.', 'tag:movimento' },
            { 'Olho da Ca\231a', 'Eye of the Hunt', '+10% de dano em monstros raros.', 'tag:critico' },
            { 'Tudo ou Nada', 'Double or Nothing', 'Cr\237ticos fazem +30%; golpes normais -5%.', 'tag:risco' },
            { 'Trevo', 'Clover', '+3% de chance de cr\237tico por c\233lula de sorte vizinha.', 'tag:sorte' },
        },
    },
    monk = {
        temas = { 'skill_melee', 'dodge', 'healing_done', 'speed' }, tags = { 'aco', 'passo', 'cura', 'mira' },
        grandes = {
            { 'Garra de Tigre', 'Tigerclaw', 'Soltar 5 de harmonia num golpe s\243 acerta de novo (50%).', 'Releasing 5 harmony in one blow hits again (50%).', 'Seus golpes em \225rea fazem 10% menos.', 'Your area blows deal 10% less.', 'asc:monk/emblema_monk_tigerclaw' },
            { 'Redemoinho', 'Whirlwind', 'Com 6 ou mais monstros perto, os golpes em \225rea geram harmonia.', 'With 6 or more monsters near, area blows build harmony.', 'Sua cura cai 15%.', 'Your healing drops 15%.', 'asc:monk/emblema_monk_whirlwind' },
            { 'Sereno', 'Serene', 'Salva da morte a 30% com 2 s de imunidade (3 min).', 'Saves from death at 30% with 2 s immune (3 min).', 'Seu dano cai 10%.', 'Your damage drops 10%.', 'asc:monk/emblema_monk_serene' },
        },
        jurado = { 'Juramento do Ritmo', 'Oath of Rhythm', 'Alterne construtor e gasto: o Fervor sobe; repetir quebra o voto.', 'Alternate builder and spender: Fervor rises; repeating breaks the vow.' },
        mitos = {
            { 'Golpe Seguido', 'Chained Blow', '+4% por golpe seguido no mesmo alvo (at\233 16%).', 'asc:monk/circulo_monk_tigerclaw_2' },
            { 'Raiz do Punho', 'Rooting Fist', 'Exori gran nia prende por 1 s.', 'asc:monk/circulo_monk_tigerclaw_3' },
            { 'Rajada', 'Flurry', 'Flurry acerta tamb\233m os vizinhos (50%).', 'asc:monk/circulo_monk_whirlwind_2' },
            { 'Esquiva do Vento', 'Wind Dodge', '+2% de esquiva por monstro acertado (at\233 12%).', 'asc:monk/circulo_monk_whirlwind_3' },
            { 'Virtude', 'Virtue', 'Receber uma virtude cura 5% de vida e mana.', 'asc:monk/circulo_monk_serene_2' },
            { 'Equil\237brio', 'Balance', 'Restore balance cura o grupo (50%).', 'asc:monk/circulo_monk_serene_4' },
        },
    },
}

-- ---------------------------------------------------------------- geometry

local LAYOUT = {
    ['0,-6'] = 'M1', ['-1,-5'] = 'J1',
    ['1,-5'] = 'G1', ['1,-6'] = 'C1', ['0,-5'] = 'C2', ['2,-6'] = 'C3', ['0,-4'] = 'M4', ['1,-4'] = 'C7', ['2,-5'] = 'M2',
    ['-2,-3'] = 'G2', ['-2,-4'] = 'C4', ['-1,-4'] = 'C5', ['-1,-3'] = 'M3',
    ['0,-2'] = 'G3', ['0,-3'] = 'C6', ['1,-3'] = 'C8', ['-1,-2'] = 'C9',
}
local FRONT = { [2] = 'F1', [4] = 'F2', [6] = 'F3' }
local KINDS = { G = 'grande', J = 'mito', M = 'mito', C = 'campo', F1 = 'mito', F2 = 'mito', F3 = 'campo', H0 = 'grande', H = 'mito' }
local VERTEX = { { 2, 0 }, { 1, 1 }, { -1, 1 }, { -2, 0 }, { -1, -1 }, { 1, -1 } }
local NEIGHBOUR = { { 1, 0 }, { 1, -1 }, { 0, -1 }, { -1, 0 }, { -1, 1 }, { 0, 1 } }

local function key(q, r)
    return string.format('%d,%d', q, r)
end

local function ringOf(q, r)
    return math.max(math.abs(q), math.abs(r), math.abs(q + r))
end

local function rotate(q, r)
    return 0 - r, q + r
end

local CORNER = { { 0, -1 } }
for i = 2, 6 do
    CORNER[i] = { rotate(CORNER[i - 1][1], CORNER[i - 1][2]) }
end

local function dots(q, r)
    local x, y = 3 * q * 0.5, (2 * r + q) * 0.8660254
    local out = {}
    for i, c in ipairs(CORNER) do
        local cx, cy = 3 * c[1] * 0.5, (2 * c[2] + c[1]) * 0.8660254
        out[i] = { i, (x * cx + y * cy) / math.sqrt(cx * cx + cy * cy) }
    end
    table.sort(out, function(a, b) return a[2] > b[2] end)
    return out
end

local function placeOf(q, r)
    local s = -q - r
    if ringOf(q, r) <= 1 then
        return 'coracao'
    end
    local d = dots(q, r)
    if q == r or r == s or q == s then
        local a, b = d[1][1], d[2][1]
        if (a % 6) + 1 ~= b then
            a, b = b, a
        end
        return 'fronteira', a, b
    end
    return 'sector', d[1][1]
end

local function toKnightFrame(q, r, i)
    for _ = 1, (7 - i) % 6 do
        q, r = rotate(q, r)
    end
    return q, r
end

-- the board (geometry only), as 00_board.lua builds it
function F.geometry()
    local raw = {}
    for q = -6, 6 do
        for r = -6, 6 do
            if ringOf(q, r) <= 6 then
                raw[#raw + 1] = { q = q, r = r, x = 3 * q, y = 2 * r + q, ring = ringOf(q, r) }
            end
        end
    end
    local function byYX(a, b)
        if a.y ~= b.y then return a.y < b.y end
        return a.x < b.x
    end
    table.sort(raw, byYX)
    local vset, vlist = {}, {}
    for _, c in ipairs(raw) do
        for _, d in ipairs(VERTEX) do
            local k = key(c.x + d[1], c.y + d[2])
            if not vset[k] then
                vset[k] = { x = c.x + d[1], y = c.y + d[2] }
                vlist[#vlist + 1] = vset[k]
            end
        end
    end
    table.sort(vlist, byYX)
    local knots, knotAt = {}, {}
    for id, v in ipairs(vlist) do
        knots[id] = { id = id, x = v.x, y = v.y, n = {}, c = {} }
        knotAt[key(v.x, v.y)] = id
    end
    local cells, cellAt = {}, {}
    for id, c in ipairs(raw) do
        local cell = { id = id, q = c.q, r = c.r, x = c.x, y = c.y, ring = c.ring, k = {}, n = {} }
        for i, d in ipairs(VERTEX) do
            local kid = knotAt[key(c.x + d[1], c.y + d[2])]
            cell.k[i] = kid
            table.insert(knots[kid].c, id)
        end
        cells[id] = cell
        cellAt[key(c.q, c.r)] = id
    end
    local seen = {}
    for _, cell in ipairs(cells) do
        for i = 1, 6 do
            local a, b = cell.k[i], cell.k[i % 6 + 1]
            local ek = a < b and (a .. '-' .. b) or (b .. '-' .. a)
            if not seen[ek] then
                seen[ek] = true
                table.insert(knots[a].n, b)
                table.insert(knots[b].n, a)
            end
        end
    end
    for _, cell in ipairs(cells) do
        for _, d in ipairs(NEIGHBOUR) do
            local nid = cellAt[key(cell.q + d[1], cell.r + d[2])]
            if nid then
                table.insert(cell.n, nid)
            end
        end
        table.sort(cell.n)
        local place, a, b = placeOf(cell.q, cell.r)
        local slot
        if place == 'coracao' then
            cell.sec = 'coracao'
            if cell.ring == 0 then
                slot = 'H0'
            else
                for i, c in ipairs(CORNER) do
                    if c[1] == cell.q and c[2] == cell.r then slot = 'H' .. i end
                end
            end
        elseif place == 'fronteira' then
            cell.sec = 'fronteira:' .. F.SECTORS[a] .. '-' .. F.SECTORS[b]
            slot = FRONT[cell.ring]
        else
            cell.sec = F.SECTORS[a]
            local kq, kr = toKnightFrame(cell.q, cell.r, a)
            slot = LAYOUT[key(kq, kr)]
        end
        cell.slot = slot or '?'
        cell.kind = KINDS[cell.slot] or KINDS[cell.slot:sub(1, 1)] or 'campo'
        cell.oath = cell.slot == 'J1' and 1 or nil
    end
    local starts = {}
    for i, c in ipairs(CORNER) do
        local cell = cells[cellAt[key(c[1] * 6, c[2] * 6)]]
        for v = 1, 6 do
            local k = knots[cell.k[v]]
            local prev = knots[cell.k[(v + 4) % 6 + 1]]
            if #k.c == 1 and #prev.c == 1 then
                starts[F.SECTORS[i]] = k.id
            end
        end
    end
    return cells, knots, starts
end

-- ---------------------------------------------------------------- content

local CAMPO_NAMES = {
    skill_melee = { 'Fio de A\231o', 'Steel Thread' }, max_health = { 'F\244lego', 'Breath' }, physical_resist = { 'Coura\231a', 'Plating' },
    life_leech = { 'Sede', 'Thirst' }, holy_spell_damage = { 'Brilho', 'Glow' }, critical_chance = { 'Gume', 'Edge' }, damage = { 'F\250ria', 'Fury' },
    dodge = { 'Passo Leve', 'Light Step' }, ice_spell_damage = { 'Geada', 'Frost' }, healing_done = { 'Seiva', 'Sap' }, max_mana = { 'Fonte', 'Wellspring' },
    fire_spell_damage = { 'Brasa', 'Ember' }, speed = { 'Vento', 'Wind' },
}
local STAT_TEXT = {
    skill_melee = { '+%s nas skills corpo a corpo.', '+%s melee skills.', '' }, max_health = { '+%s%% de vida m\225xima.', '+%s%% max health.' },
    physical_resist = { '+%s%% de resist\234ncia f\237sica.', '+%s%% physical resist.' }, life_leech = { '+%s%% de roubo de vida.', '+%s%% life leech.' },
    holy_spell_damage = { '+%s%% de dano de magias sagradas.', '+%s%% holy spell damage.' }, critical_chance = { '+%s%% de chance de cr\237tico.', '+%s%% critical chance.' },
    damage = { '+%s%% de dano em monstros.', '+%s%% damage to monsters.' }, dodge = { '+%s%% de esquiva.', '+%s%% dodge.' },
    ice_spell_damage = { '+%s%% de dano de magias de gelo.', '+%s%% ice spell damage.' }, healing_done = { '+%s%% de cura das suas magias.', '+%s%% healing done.' },
    max_mana = { '+%s%% de mana m\225xima.', '+%s%% max mana.' }, fire_spell_damage = { '+%s%% de dano de magias de fogo.', '+%s%% fire spell damage.' },
    speed = { '+%s de velocidade.', '+%s speed.' },
}
local CAMPO_VALUE = { skill_melee = 2, max_health = 2, physical_resist = 1, life_leech = 1, holy_spell_damage = 3, critical_chance = 1.5,
    damage = 2, dodge = 1, ice_spell_damage = 3, healing_done = 3, max_mana = 3, fire_spell_damage = 3, speed = 3 }

local HEART = {
    H0 = { 'Cora\231\227o da Trama', 'Heart of the Weave', 'Seu Mito mais forte vale o dobro.', 'Your strongest Myth counts twice.', 'Todos os outros Mitos -20%.', 'All your other Myths -20%.' },
    { 'Converg\234ncia', 'Convergence', 'Todo seu dano vira o elemento mais forte; ignora 15% da resist\234ncia.', 'All your damage takes your strongest element; ignores 15% resistance.' },
    { 'Comunh\227o', 'Communion', '+4% de tudo por voca\231\227o diferente no grupo (at\233 16%).', '+4% to all per different vocation in the party (up to 16%).' },
    { 'Fio Final', 'The Last Thread', 'Uma vez por chefe, a 0 de vida vira fantasma por 6 s com +100%.', 'Once per boss, at 0 health you become a ghost for 6 s with +100%.' },
    { 'Marca do Tecel\227o', 'Weaver\'s Mark', 'Cada feito d\225 +1% de dano e cura.', 'Each deed gives +1% damage and healing.' },
    { 'Baluarte', 'Bulwark of Ages', 'Golpes acima de 10% da sua vida s\227o cortados ao meio.', 'Hits above 10% of your health are halved.' },
    { 'Pacto com o Caos', 'Pact with Chaos', '+25% de dano; o elemento muda a cada 30 s.', '+25% damage; the element changes every 30 s.' },
}
local FRONT_NAMES = {
    { 'Punho de Ferro', 'Iron Fist' }, { 'Investida', 'Shoulder Charge' }, { 'Folhas ao Vento', 'Breath of Leaves' },
    { 'Fogo e Gelo', 'Frostfire' }, { 'Esta\231\227o das Tempestades', 'Storm Season' }, { 'Flechas Arcanas', 'Arcane Arrows' },
    { 'Ca\231ador de Recompensas', 'Bounty Hunter' }, { 'Tiro de Efeito', 'Trick Shot' }, { 'Aposta do Duelista', 'Duellist\'s Wager' },
    { 'Ritmo e Raiz', 'Rhythm and Root' }, { 'Brasa Fria', 'Cold Ember' }, { 'Golpe de Sorte', 'Lucky Blow' },
}

local function third(v)
    return math.floor(v / 3 * 100 + 0.5) / 100
end

-- the content of a cell by its sector and slot (nil: the cell is inert)
local function contentOf(cell, frontIndex)
    local sector, slot = cell.sec, cell.slot
    local content = CONTENT[sector]
    local c = {}
    if content then
        local head, n = slot:sub(1, 1), tonumber(slot:sub(2)) or 1
        local voc = sector ~= 'fortuna' and sector or nil
        if head == 'G' then
            local g = content.grandes[n]
            c.name, c.text, c.cost, c.icon = { g[1], g[2] }, { g[3], g[4] }, { g[5], g[6] }, g[7]
            c.tags = { content.tags[1], content.tags[3] }
            c.tema = { stat = content.temas[1], value = 6 }
            c.voc = voc
        elseif slot == 'J1' then
            local j = content.jurado
            c.name, c.text, c.icon = { j[1], j[2] }, { j[3], j[4] }, 'tag:risco'
            c.tags = { 'risco', content.tags[1] }
            c.tema = { stat = content.temas[2], value = 3 }
            c.voc = voc
        elseif head == 'M' then
            local m = content.mitos[n]
            c.name, c.text, c.icon = { m[1], m[2] }, { m[3], m[3] }, m[4]
            c.tags = { content.tags[(n % 4) + 1] }
            c.tema = { stat = content.temas[(n % 4) + 1], value = 3 }
            c.voc = (voc and m[4]:find('^asc')) and voc or nil
            if n == 3 then c.solo = 1 end
            if n == 2 then c.kin = c.tags[1] end
        else
            local stat = content.temas[(n % #content.temas) + 1]
            local cn = CAMPO_NAMES[stat]
            local v = CAMPO_VALUE[stat] or 2
            local t = STAT_TEXT[stat]
            c.name = { cn[1], cn[2] }
            c.text = { string.format(t[1], v), string.format(t[2], v) }
            c.tags = { content.tags[(n % #content.tags) + 1] }
            c.tema = { stat = stat, value = v }
            c.icon = 'tag:' .. c.tags[1]
        end
    elseif sector == 'coracao' then
        local h = HEART[slot] or HEART[tonumber(slot:sub(2))]
        c.name, c.text = { h[1], h[2] }, { h[3], h[4] }
        if h[5] then c.cost = { h[5], h[6] } end
        c.tags = { 'risco' }
        c.tema = { stat = 'damage', value = 3 }
        c.icon = slot == 'H0' and 'tag:sorte' or 'tag:risco'
    else
        local f = FRONT_NAMES[(frontIndex - 1) % #FRONT_NAMES + 1]
        local a, b = sector:match('fronteira:(%a+)%-(%a+)')
        c.name = { f[1], f[2] }
        c.text = { 'O melhor das duas pontas da fronteira.', 'The best of both sides of the border.' }
        c.tags = { CONTENT[a].tags[1], CONTENT[b].tags[1] }
        c.tema = { stat = CONTENT[a].temas[1], value = 3 }
        c.icon = 'tag:' .. CONTENT[b].tags[1]
    end
    return c
end

F.DEEDS = {
    { key = 'insano', name = { 'Primeiro chefe de task no Insano', 'First task boss on Insane' }, text = { 'Ven\231a um chefe de task no Insano.', 'Beat a task boss on Insane.' } },
    { key = 'ouro', name = { 'Medalha de Ouro', 'Gold medal' }, text = { 'Uma task com medalha de Ouro.', 'A task with a Gold medal.' } },
    { key = 'alavanca', name = { 'Chefes de alavanca', 'Lever bosses' }, text = { 'Dez chefes de alavanca.', 'Ten lever bosses.' } },
    { key = 'elo10', name = { 'Elo 10', 'Link 10' }, text = { 'Conclua a Linked Task 10.', 'Finish Linked Task 10.' } },
    { key = 'elo25', name = { 'Elo 25', 'Link 25' }, text = { 'Conclua a Linked Task 25.', 'Finish Linked Task 25.' } },
    { key = 'pits', name = { 'Pits Infernal', 'Infernal Pits' }, text = { 'Pits of Inferno Infernal.', 'Infernal Pits of Inferno.' } },
}

-- the static board joined (what the client has once every part came);
-- `bare` leaves every cell inert (a server with no content yet)
function F.board(bare)
    local cells, knots, starts = F.geometry()
    local front = 0
    local byId = {}
    for _, cell in ipairs(cells) do
        if cell.sec:find('^fronteira') then
            front = front + 1
        end
        if bare then
            cell.inert = 1
        else
            for k, v in pairs(contentOf(cell, front)) do
                cell[k] = v
            end
        end
        byId[cell.id] = cell
    end
    for _, knot in ipairs(knots) do
        local sums, order = {}, {}
        for _, cid in ipairs(knot.c) do
            local tema = byId[cid].tema
            if tema then
                if not sums[tema.stat] then
                    sums[tema.stat] = 0
                    table.insert(order, tema.stat)
                end
                sums[tema.stat] = sums[tema.stat] + tema.value
            end
        end
        table.sort(order)
        knot.b = {}
        for _, stat in ipairs(order) do
            table.insert(knot.b, { stat, third(sums[stat]) })
        end
    end
    F.starts = starts
    F.cells = cells
    F.knots = knots
    return {
        action = 'board', v = 1, cv = bare and 'bare' or 'fixture', sectors = F.SECTORS, starts = starts,
        size = { cells = #cells, knots = #knots }, knots = knots, cells = cells,
    }
end

-- the same in `count` parts (cells split in id order, the rest in part 1)
function F.parts(count, bare)
    local all = F.board(bare)
    local parts = {}
    local per = math.ceil(#all.cells / count)
    for i = 1, count do
        local part = { action = 'board', part = i, parts = count, cells = {} }
        if i == 1 then
            for k, v in pairs(all) do
                if k ~= 'cells' then part[k] = v end
            end
            part.part, part.parts = 1, count
        end
        for id = (i - 1) * per + 1, math.min(#all.cells, i * per) do
            table.insert(part.cells, all.cells[id])
        end
        parts[i] = part
    end
    return parts
end

-- the corner cell of a sector and its ring, the first knot first, clockwise
function F.cornerRing(sector)
    if not F.cells then
        F.board()
    end
    local start = F.starts[sector]
    for _, cell in ipairs(F.cells) do
        for i, id in ipairs(cell.k) do
            if id == start then
                local ring = {}
                for j = 0, 5 do
                    ring[#ring + 1] = cell.k[(i - 1 + j) % 6 + 1]
                end
                return ring, cell
            end
        end
    end
end

return F
