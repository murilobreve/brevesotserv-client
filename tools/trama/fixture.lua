-- A Trama: a whole board as the server would send it, to test the window
-- without the server (rules_test.lua; the fake server used for the browser
-- screenshots). Not the real content: the server's generator and the cells
-- of scripts/trama/cells decide that. The geometry is the plan's (hex radius
-- 6: 127 cells, 294 knots, pointy-topped cells, six corners).
--   local fixture = dofile('tools/trama/fixture.lua')
--   local raw = fixture.board()      -- the static board (one message)
--   local state = fixture.state(voc, level, knots)

local F = {}
local SQRT3 = math.sqrt(3)

-- clockwise from the north-east corner (screen y grows down)
F.SECTORS = { 'knight', 'paladin', 'druid', 'sorcerer', 'fortuna', 'monk' }
local CORNER_ANGLE = { knight = -60, paladin = 0, druid = 60, sorcerer = 120, fortuna = 180, monk = 240 }

local function centre(q, r)
    return SQRT3 * (q + r / 2), 1.5 * r
end

local function dist(q, r)
    return (math.abs(q) + math.abs(r) + math.abs(q + r)) / 2
end

local function angleOf(x, y)
    return math.deg(math.atan2(y, x))
end

local function norm(a)
    while a < -180 do a = a + 360 end
    while a >= 180 do a = a - 360 end
    return a
end

-- the stats a tema may name (the motor's vocabulary decides the real ones)
F.STATS = {
    damage = { name = { 'Dano', 'Damage' }, unit = '%', group = 'ataque' },
    fire = { name = { 'Dano de fogo', 'Fire damage' }, unit = '%', group = 'ataque' },
    ice = { name = { 'Dano de gelo', 'Ice damage' }, unit = '%', group = 'ataque' },
    holy = { name = { 'Dano sagrado', 'Holy damage' }, unit = '%', group = 'ataque' },
    physical = { name = { 'Dano f\237sico', 'Physical damage' }, unit = '%', group = 'ataque' },
    crit = { name = { 'Chance de cr\237tico', 'Critical chance' }, unit = '%', group = 'ataque' },
    area = { name = { 'Dano em \225rea', 'Area damage' }, unit = '%', group = 'ataque' },
    health = { name = { 'Vida m\225xima', 'Max health' }, unit = '%', group = 'defesa' },
    resist = { name = { 'Resist\234ncia', 'Resistance' }, unit = '%', group = 'defesa' },
    dodge = { name = { 'Esquiva', 'Dodge' }, unit = '%', group = 'defesa' },
    heal = { name = { 'Cura', 'Healing' }, unit = '%', group = 'sustento' },
    leech = { name = { 'Roubo de vida', 'Life leech' }, unit = '%', group = 'sustento' },
    mana = { name = { 'Mana m\225xima', 'Max mana' }, unit = '%', group = 'sustento' },
    speed = { name = { 'Velocidade', 'Speed' }, unit = '', group = 'sustento' },
}

F.TAGS = {
    fogo = { 'Fogo', 'Fire' }, gelo = { 'Gelo', 'Ice' }, terra = { 'Terra', 'Earth' }, energia = { 'Energia', 'Energy' },
    sagrado = { 'Sagrado', 'Holy' }, morte = { 'Morte', 'Death' }, fisico = { 'F\237sico', 'Physical' },
    area = { '\193rea', 'Area' }, alvo = { 'Alvo \250nico', 'Single target' }, cura = { 'Cura', 'Healing' },
    defesa = { 'Defesa', 'Defence' }, critico = { 'Cr\237tico', 'Critical' }, sorte = { 'Sorte', 'Luck' },
    risco = { 'Risco', 'Risk' }, grupo = { 'Grupo', 'Party' }, movimento = { 'Movimento', 'Movement' },
}

-- per sector: tema of its campos, its three Grandes Mitos, its Mito Jurado
-- and a few Mitos (names and one line, Portuguese and English)
local CONTENT = {
    knight = {
        temas = { 'physical', 'health', 'resist', 'leech' }, tags = { 'fisico', 'defesa', 'area', 'alvo' },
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
        temas = { 'holy', 'crit', 'damage', 'dodge' }, tags = { 'sagrado', 'alvo', 'critico', 'movimento' },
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
        temas = { 'ice', 'heal', 'mana', 'resist' }, tags = { 'gelo', 'terra', 'cura', 'grupo' },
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
        temas = { 'fire', 'damage', 'mana', 'crit' }, tags = { 'fogo', 'energia', 'morte', 'area' },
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
        temas = { 'crit', 'dodge', 'damage', 'speed' }, tags = { 'sorte', 'risco', 'critico', 'movimento' },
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
        temas = { 'physical', 'dodge', 'heal', 'speed' }, tags = { 'fisico', 'movimento', 'cura', 'alvo' },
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
F.CONTENT = CONTENT

local CAMPO_NAMES = {
    physical = { 'Fio de A\231o', 'Steel Thread' }, health = { 'F\244lego', 'Breath' }, resist = { 'Coura\231a', 'Plating' },
    leech = { 'Sede', 'Thirst' }, holy = { 'Brilho', 'Glow' }, crit = { 'Gume', 'Edge' }, damage = { 'F\250ria', 'Fury' },
    dodge = { 'Passo Leve', 'Light Step' }, ice = { 'Geada', 'Frost' }, heal = { 'Seiva', 'Sap' }, mana = { 'Fonte', 'Wellspring' },
    fire = { 'Brasa', 'Ember' }, speed = { 'Vento', 'Wind' }, area = { 'Onda', 'Wave' },
}
local CAMPO_VALUE = { physical = 3, health = 2, resist = 2, leech = 1.5, holy = 3, crit = 1.5, damage = 2, dodge = 1.5,
    ice = 3, heal = 3, mana = 3, fire = 3, speed = 3, area = 3 }

local function rotate(q, r, times)
    for _ = 1, times % 6 do
        q, r = 0 - r, q + r
    end
    return q, r
end

-- the board: cells, knots, starts
function F.board()
    -- every cell of radius 6
    local cells, byAxial = {}, {}
    for q = -6, 6 do
        for r = -6, 6 do
            if dist(q, r) <= 6 then
                local x, y = centre(q, r)
                local cell = { q = q, r = r, x = x, y = y }
                table.insert(cells, cell)
                byAxial[q .. ',' .. r] = cell
            end
        end
    end
    -- knots: the corners (pointy: -90 + 60 i), merged by position
    local knots, knotAt = {}, {}
    for _, cell in ipairs(cells) do
        cell.knots = {}
        for i = 0, 5 do
            local a = math.rad(-90 + 60 * i)
            local kx, ky = cell.x + math.cos(a), cell.y + math.sin(a)
            local key = string.format('%d:%d', math.floor(kx * 100 + 0.5), math.floor(ky * 100 + 0.5))
            local knot = knotAt[key]
            if not knot then
                knot = { id = #knots + 1, x = kx, y = ky }
                knots[#knots + 1] = knot
                knotAt[key] = knot
            end
            cell.knots[i + 1] = knot.id
        end
    end
    -- sectors by angle; the lines between them are the borders, the middle
    -- flower the heart
    for _, cell in ipairs(cells) do
        local d = dist(cell.q, cell.r)
        if d <= 1 then
            cell.sector = 'coracao'
        else
            local angle = angleOf(cell.x, cell.y)
            local best, bestDiff, second
            for _, sector in ipairs(F.SECTORS) do
                local diff = math.abs(norm(angle - CORNER_ANGLE[sector]))
                if not best or diff < bestDiff - 1e-6 then
                    second = best
                    best, bestDiff = sector, diff
                elseif math.abs(diff - bestDiff) <= 1e-6 then
                    second = sector
                end
            end
            if math.abs(bestDiff - 30) < 1e-6 and second then
                cell.sector = 'fronteira:' .. best .. '-' .. second
            else
                cell.sector = best
            end
        end
    end
    -- slots, the same in every sector: the knight's layout turned. Grandes
    -- Mitos in the knight's sector (axial, its corner at (6,-6) turned)
    local base = { G1 = { 3, -5 }, G2 = { 5, -3 }, G3 = { 2, -2 }, J1 = { 4, -4 }, M1 = { 6, -6 } }
    local order = { 'knight', 'paladin', 'druid', 'sorcerer', 'fortuna', 'monk' }
    local fronts = {}
    for turn, sector in ipairs(order) do
        local content = CONTENT[sector]
        local taken = {}
        for slot, at in pairs(base) do
            local q, r = rotate(at[1], at[2], turn - 1)
            local cell = byAxial[q .. ',' .. r]
            if cell and cell.sector == sector then
                cell.slot = slot
                taken[cell] = true
            end
        end
        -- the rest of the sector: Mitos and campos alternating outward
        local rest = {}
        for _, cell in ipairs(cells) do
            if cell.sector == sector and not taken[cell] then
                table.insert(rest, cell)
            end
        end
        table.sort(rest, function(a, b)
            local da, db = dist(a.q, a.r), dist(b.q, b.r)
            if da ~= db then return da > db end
            if a.q ~= b.q then return a.q < b.q end
            return a.r < b.r
        end)
        local m, c = 1, 0
        for index, cell in ipairs(rest) do
            if index % 2 == 0 and m < #content.mitos then
                m = m + 1
                cell.slot = 'M' .. m
            else
                c = c + 1
                cell.slot = 'C' .. c
            end
        end
    end
    for _, cell in ipairs(cells) do
        if cell.sector == 'coracao' then
            if cell.q == 0 and cell.r == 0 then
                cell.slot = 'H0'
            else
                local n = 0
                for i, dir in ipairs({ { 1, 0 }, { 1, -1 }, { 0, -1 }, { -1, 0 }, { -1, 1 }, { 0, 1 } }) do
                    if cell.q == dir[1] and cell.r == dir[2] then n = i end
                end
                cell.slot = 'H' .. n
            end
        elseif cell.sector:find('^fronteira') then
            fronts[cell.sector] = (fronts[cell.sector] or 0) + 1
            cell.slot = 'F' .. fronts[cell.sector]
        end
    end
    -- content of each slot
    local out = {}
    local H = {
        H0 = { 'Cora\231\227o da Trama', 'Heart of the Weave', 'Seu Mito mais forte vale o dobro.', 'Your strongest Mito counts twice.', 'Todos os outros Mitos -20%.', 'All other Mitos -20%.' },
        { 'Converg\234ncia', 'Convergence', 'Todo seu dano vira o elemento mais forte; ignora 15% da resist\234ncia.' },
        { 'Comunh\227o', 'Communion', '+4% de tudo por vocacao diferente no grupo (at\233 16%).' },
        { 'Fio Final', 'The Last Thread', 'Uma vez por chefe, a 0 de vida vira fantasma por 6 s com +100%.' },
        { 'Marca do Tecel\227o', 'Weaver\'s Mark', 'Cada n\243 de feito d\225 +1% de dano e cura.' },
        { 'Baluarte', 'Bulwark of Ages', 'Golpes acima de 10% da sua vida s\227o cortados ao meio.' },
        { 'Pacto com o Caos', 'Pact with Chaos', '+25% de dano; o elemento muda a cada 30 s.' },
    }
    local frontNames = {
        { 'Punho de Ferro', 'Iron Fist' }, { 'Investida', 'Shoulder Charge' }, { 'Folhas ao Vento', 'Breath of Leaves' },
        { 'Fogo e Gelo', 'Frostfire' }, { 'Esta\231\227o das Tempestades', 'Storm Season' }, { 'Flechas Arcanas', 'Arcane Arrows' },
        { 'Ca\231ador de Recompensas', 'Bounty Hunter' }, { 'Tiro de Efeito', 'Trick Shot' }, { 'Aposta do Duelista', 'Duellist\'s Wager' },
    }
    local frontIndex = 0
    for index, cell in ipairs(cells) do
        local c = { id = index, q = cell.q, r = cell.r, knots = cell.knots, sector = cell.sector, slot = cell.slot }
        local sector = cell.sector
        local content = CONTENT[sector]
        if content then
            local slot = cell.slot
            if slot:sub(1, 1) == 'G' then
                local g = content.grandes[tonumber(slot:sub(2))]
                c.kind = 'grande'
                c.name, c.text, c.cost, c.icon = { g[1], g[2] }, { g[3], g[4] }, { g[5], g[6] }, g[7]
                c.tags = { content.tags[1], content.tags[3] }
                c.tema = { stat = content.temas[1], value = 6 }
                c.voc = sector ~= 'fortuna' and sector or nil
            elseif slot == 'J1' then
                local j = content.jurado
                c.kind = 'mito'
                c.jurado = true
                c.name, c.text, c.icon = { j[1], j[2] }, { j[3], j[4] }, 'tag:risco'
                c.tags = { 'risco', content.tags[1] }
                c.tema = { stat = content.temas[2], value = 4 }
                c.voc = sector ~= 'fortuna' and sector or nil
            elseif slot:sub(1, 1) == 'M' then
                local m = content.mitos[tonumber(slot:sub(2))]
                c.kind = 'mito'
                c.name, c.text, c.icon = { m[1], m[2] }, { m[3], m[3] }, m[4]
                c.tags = { content.tags[(tonumber(slot:sub(2)) % 4) + 1] }
                c.tema = { stat = content.temas[(tonumber(slot:sub(2)) % 4) + 1], value = 4 }
                c.voc = (sector ~= 'fortuna' and m[4]:find('^asc')) and sector or nil
                if slot == 'M6' then c.kin = c.tags[1] end
                if slot == 'M5' then c.solitary = true end
            else
                local n = tonumber(slot:sub(2)) or 1
                local stat = content.temas[(n % #content.temas) + 1]
                local cn = CAMPO_NAMES[stat]
                local v = CAMPO_VALUE[stat] or 2
                c.kind = 'campo'
                c.name = { cn[1], cn[2] }
                c.text = { string.format('+%s%s %s.', v, F.STATS[stat].unit, F.STATS[stat].name[1]:lower()), string.format('+%s%s %s.', v, F.STATS[stat].unit, F.STATS[stat].name[2]:lower()) }
                c.tags = { content.tags[(n % #content.tags) + 1] }
                c.tema = { stat = stat, value = v }
                c.stats = { { stat = stat, value = v } }
                c.icon = 'tag:' .. c.tags[1]
            end
        elseif sector == 'coracao' then
            local h = H[cell.slot] or H[tonumber(cell.slot:sub(2))]
            c.kind = cell.slot == 'H0' and 'grande' or 'mito'
            c.name, c.text = { h[1], h[2] }, { h[3], h[4] or h[3] }
            if h[5] then c.cost = { h[5], h[6] } end
            c.tags = { 'risco' }
            c.tema = { stat = 'damage', value = 3 }
            c.icon = 'tag:' .. (cell.slot == 'H0' and 'sorte' or 'risco')
        else
            frontIndex = frontIndex + 1
            local f = frontNames[(frontIndex - 1) % #frontNames + 1]
            local a, b = sector:match('fronteira:(%w+)-(%w+)')
            c.kind = 'mito'
            c.name, c.text = { f[1], f[2] }, { 'Mistura ' .. a .. ' e ' .. b .. ': o melhor dos dois.', 'Blends ' .. a .. ' and ' .. b .. '.' }
            c.tags = { CONTENT[a].tags[1], CONTENT[b].tags[1] }
            c.tema = { stat = CONTENT[a].temas[1], value = 3 }
            c.icon = 'tag:' .. CONTENT[b].tags[1]
        end
        out[#out + 1] = c
    end
    -- each vocation's first knot: the corner knot of its corner cell, the
    -- one farthest from the middle
    local starts = {}
    for turn, sector in ipairs(order) do
        if sector ~= 'fortuna' then
            local q, r = rotate(6, -6, turn - 1)
            local cell = byAxial[q .. ',' .. r]
            local best, bestD
            for _, id in ipairs(cell.knots) do
                local k = knots[id]
                local d = k.x * k.x + k.y * k.y
                if not best or d > bestD then
                    best, bestD = id, d
                end
            end
            starts[sector] = best
        end
    end
    F.starts = starts
    F.cells = out
    F.knotCount = #knots
    local deeds = {
        { id = 'insano', name = { 'Primeiro chefe de task no Insano', 'First task boss on Insane' } },
        { id = 'ouro', name = { 'Medalha de Ouro numa task', 'A Gold medal in a task' } },
        { id = 'alavanca', name = { 'Dez chefes de alavanca', 'Ten lever bosses' } },
        { id = 'linked', name = { 'Linked Tasks: passo 25', 'Linked Tasks: step 25' } },
        { id = 'pits', name = { 'Pits of Inferno Infernal', 'Infernal Pits of Inferno' } },
        { id = 'warroom', name = { 'Vencer uma War Room', 'Win a War Room' } },
    }
    return {
        action = 'board', version = 1, layout = 'pointy',
        cells = out, starts = starts, stats = F.STATS, tags = F.TAGS, deeds = deeds,
    }
end

-- the corner cell of a vocation and its six knots, the first knot first
function F.cornerRing(sector)
    local order = { knight = 0, paladin = 1, druid = 2, sorcerer = 3, fortuna = 4, monk = 5 }
    local q, r = rotate(6, -6, order[sector])
    for _, c in ipairs(F.cells) do
        if c.q == q and c.r == r then
            local ring = {}
            local s
            for i, id in ipairs(c.knots) do
                if id == F.starts[sector] then s = i end
            end
            for i = 0, 5 do
                ring[#ring + 1] = c.knots[(s - 1 + i) % 6 + 1]
            end
            return ring, c
        end
    end
end

return F
