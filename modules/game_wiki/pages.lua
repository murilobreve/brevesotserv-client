-- Mythos Wiki content. The numbers of the rarity pages come from the
-- server's rarity config (data-otservbr-global/scripts/rarity/00_config.lua)
-- and the engine's forge stack formulas; keep them in sync when that file is
-- rebalanced. Items, NPCs, spells, hunts and the Mythos systems come from the
-- server itself (wiki_catalog.lua) and need no sync.
--
-- A page is a list of blocks; wiki.lua turns each block type into widgets:
--   lead, p, h      text (lead is the larger intro paragraph)
--   note            framed text for a rule that is easy to miss
--   tierstrip       the four monster tiers side by side, same monster
--   tier            one tier: live preview with its shader and aura + stats
--   grades          the five item grades with a tinted item each
--   table           head + rows; a cell can be { text, color }
--   links           buttons to other pages
--   monsterlist     every monster of the server, searchable (monsters.lua,
--                   which also builds each monster's page)
--   itemlist        the items of some categories, a tab each (items.lua,
--                   which also builds each item's page)
--   imbuementlist   every imbuement, its levels and materials (items.lua)
--   npclist         every NPC on the map (npcs.lua, and each NPC's page)
--   npcrows         a list of NPCs with where they stand (npcs.lua)
--   spelllist       every spell, a tab per vocation (spells.lua)
--   huntlist        every hunt of the Hunts TP by level (monsters.lua)
--   cards           big links with a picture, for the home pages
--   ratesinfo, ascensaoinfo, tasksinfo, vipinfo
--                   the Mythos systems from the server's config (systems.lua)

-- this file runs again when the modules reload (changing the language does
-- it): its tables are UTF-8 once more, so wiki.lua must convert them again
WIKI_CONVERTED = false

-- example: a real roll of the server for each grade (scripts/rarity), on a
-- weapon; the grade's item is that weapon
WIKI_GRADES = {
    { key = 'uncommon', name = 'Communis', color = '#63c08a', frame = 1, item = 3271, shader = 'Rarity - Uncommon', bonuses = 1, band = '25% a 50%',
      example = { 'Spike Sword', '+6% Melee Skills' } },
    { key = 'rare', name = 'Rarus', color = '#4f8fe8', frame = 2, item = 3280, shader = 'Rarity - Rare', bonuses = 2, minBonuses = 1, band = '30% a 55%',
      example = { 'Fire Sword', '+19% Cleave Damage, +9% Melee Skills' } },
    { key = 'epic', name = 'Praeclarus', color = '#a679e6', frame = 3, item = 3071, shader = 'Rarity - Epic', bonuses = 3, minBonuses = 1, band = '35% a 75%',
      example = { 'Wand of Inferno', '+21% Exevo Gran Mas Flam Damage, +6% Critical Hit Chance, +3% Onslaught' } },
    { key = 'legendary', name = 'Legendarius', color = '#e2a443', frame = 4, item = 3288, shader = 'Rarity - Legendary', bonuses = 4, minBonuses = 1, band = '35% a 90%',
      example = { 'Magic Sword', '+40% Attack Spell Damage, +14% Melee Skills, +6% Critical Hit Chance, +4% Onslaught' } },
    { key = 'mythic', name = 'Mythicus', color = '#e8e4ff', frame = 5, item = 3296, shader = 'Rarity - Mythic', bonuses = 5, minBonuses = 1, band = '45% a 100%',
      example = { 'Warlord Sword', '+33% Melee Skills, +26 Attack, +22% Life Leech, +15% Critical Hit Chance, +5% Onslaught' } },
}

-- stack: forge stack the tier gives the monster. The engine turns it into
-- HP x(1 + (15*stack + 35)/100), attack x(1.35 + (stack-1)*0.1) and
-- experience x(stack + 10)/10; the tier's healthFactor, damageFactor and
-- experienceFactor multiply them again and rarity tiers get no forge defense.
WIKI_TIERS = {
    pale = {
        name = 'Pale', color = '#c9d6e3', shader = 'Rarity - Pale', outfit = 34, monster = 'Dragon',
        chance = '1,2%', hp = 'x1,75', attack = 'x1,1', defense = 'x1', xp = 'x3,85',
        loot = 'x3', rolls = '+1', gold = 'x10', affix = '0,45 por morte', skull = 'Branca',
        grades = { 66, 28, 5.2, 0.75, 0.05 },
        arrival = '"You sense something pale stirring..." e um brilho azul no corpo.',
    },
    ashen = {
        name = 'Ashen', color = '#9aa0a8', shader = 'Rarity - Ashen', outfit = 55, monster = 'Behemoth',
        chance = '0,8%', hp = 'x2,15', attack = 'x1,15', defense = 'x1', xp = 'x4,73',
        loot = 'x6', rolls = '+1', gold = 'x30', affix = '0,72 por morte', skull = 'Vermelha',
        grades = { 50, 33, 12.5, 3.9, 0.6 },
        arrival = 'Fogo no chão, fumaça em volta e "*the ground scorches*".',
    },
    obsidian = {
        name = 'Obsidian', color = '#9b7bff', shader = 'Rarity - Obsidian', outfit = 121, monster = 'Hydra',
        chance = '0,6%', hp = 'x2,65', attack = 'x1,2', defense = 'x1', xp = 'x5,83',
        loot = 'x12', rolls = '+2', gold = 'x50', affix = '0,9 por morte', skull = 'Preta',
        grades = { 33, 32, 23, 8, 4 },
        arrival = 'Explosões, anéis de morte e "IT HAS ARRIVED!".',
    },
    deathlord = {
        name = 'Lord of Death', color = '#e04848', shader = 'Rarity - Lord of Death', outfit = 25, monster = 'Minotaur',
        effect = 20,
        chance = '0,2%', hp = 'x3,30', attack = 'x1,3', defense = 'x1', xp = 'x7,26',
        loot = 'x20', rolls = '+3', gold = 'x50', affix = '1,16 por morte', skull = 'Preta',
        grades = { 20, 20, 20, 28, 12 },
        arrival = 'A luz some, o pentagrama preto aparece e tudo em volta morre.',
    },
}

WIKI_TIER_ORDER = { 'pale', 'ashen', 'obsidian', 'deathlord' }

local function gradeName(i)
    return { WIKI_GRADES[i].name, WIKI_GRADES[i].color }
end

local GRADE_HEAD = { 'Tier', 'Communis', 'Rarus', 'Praeclarus', 'Legendarius', 'Mythicus' }

local function gradeRow(label, color, weights)
    local row = { { label, color } }
    for i, w in ipairs(weights) do
        local text = w == 0 and '-' or (tostring(w):gsub('%.', ',') .. '%')
        table.insert(row, { text, w == 0 and '#5a5a5a' or WIKI_GRADES[i].color })
    end
    return row
end

-- the wiki has two halves, a tab each: what is Tibia's (creatures, items,
-- NPCs, spells: TibiaWiki's ground) and what only Mythos has
WIKI_SECTIONS = {
    { key = 'tibia', title = 'Wiki do Tibia', tab = 'Tibia', home = 'home' },
    { key = 'mythos', title = 'Wiki do Mythos', tab = 'Mythos', home = 'mythos' },
}

WIKI_GROUPS = {
    { section = 'tibia', title = 'Início', pages = { 'home' } },
    { section = 'tibia', title = 'Criaturas', pages = { 'monsters' } },
    { section = 'tibia', title = 'Itens', pages = { 'weapons', 'equipment', 'supplies', 'loot', 'otheritems', 'imbuements' } },
    { section = 'tibia', title = 'NPCs e quests', pages = { 'npcs', 'quests' } },
    { section = 'tibia', title = 'Magias', pages = { 'spells' } },
    { section = 'tibia', title = 'Hunts e viagem', pages = { 'hunts', 'travel' } },
    { section = 'mythos', title = 'Início', pages = { 'mythos' } },
    { section = 'mythos', title = 'Monstros raros', pages = { 'tiers', 'pale', 'ashen', 'obsidian', 'deathlord', 'huntboard' } },
    { section = 'mythos', title = 'Itens raros', pages = { 'items', 'grades', 'quality', 'pools' } },
    { section = 'mythos', title = 'Bônus', pages = { 'affixes', 'stacking', 'experience' } },
    { section = 'mythos', title = 'Sistemas Mythos', pages = { 'rates', 'hunttasks', 'bosses', 'ascensao', 'bless', 'vip' } },
    { section = 'mythos', title = 'Progresso', pages = { 'contract', 'maestria', 'seals', 'season', 'presence' } },
    { section = 'mythos', title = 'Loot', pages = { 'autoloot' } },
}

WIKI_PAGES = {}

-- ---------------------------------------------------------------- home pages

WIKI_PAGES.home = {
    menu = 'Página inicial',
    title = 'Wiki do Tibia',
    blocks = {
        { 'lead', 'As criaturas, os itens, os NPCs e as magias do nosso mundo, como na TibiaWiki, com os números direto do servidor: vida, XP, elementos, loot com as chances, quem dropa cada item e quanto um NPC paga por ele.' },
        { 'cards', {
            { page = 'monsters', title = 'Criaturas', text = 'Filtre por classe, fraqueza e pelo item que dropa.', outfit = 34 },
            { page = 'weapons', title = 'Armas', text = 'Ataque, defesa, level e vocação de cada arma.', item = 3288 },
            { page = 'equipment', title = 'Equipamentos', text = 'Capacetes, armaduras, calças, botas, escudos, anéis e amuletos.', item = 3381 },
            { page = 'supplies', title = 'Poções, runas e comida', text = 'Quem vende, por quanto e a magia de cada runa.', item = 239 },
            { page = 'loot', title = 'Loot', text = 'Os itens que os monstros dropam e quanto os NPCs pagam.', item = 3043 },
            { page = 'imbuements', title = 'Imbuements', text = 'Os três níveis de cada um, efeitos e materiais.', item = 3061 },
            { page = 'npcs', title = 'NPCs', text = 'Onde ficam e o que compram e vendem.', outfit = 128, colors = { 78, 69, 58, 76 } },
            { page = 'quests', title = 'Quests', text = 'As linhas de quests com NPCs e o que dão.', item = 2854 },
            { page = 'spells', title = 'Magias', text = 'Por vocação, com o cooldown real e como aprender.', item = 3155 },
            { page = 'hunts', title = 'Hunts', text = 'As hunts do Hunts TP por level, perto do seu.', outfit = 129, colors = { 95, 116, 121, 115 } },
        } },
        { 'h', 'Quem dropa um item?' },
        { 'p', 'Na lista de criaturas, escreva o nome do item em "Dropa o item": aparecem só as criaturas que o dropam, da maior chance para a menor, com a chance de cada uma. A página de cada item também mostra quem o dropa e quais NPCs compram e vendem.' },
        { 'links', { 'monsters', 'loot' } },
    },
}

WIKI_PAGES.mythos = {
    menu = 'Página inicial',
    title = 'Wiki do Mythos',
    blocks = {
        { 'lead', 'O que só o Mythos tem: monstros raros que voltam mais fortes, itens raros com bônus sorteados, o Hunt Board, as Hunt Tasks, a Ascensão e o VIP.' },
        { 'tierstrip' },
        { 'cards', {
            { page = 'tiers', title = 'Monstros raros', text = 'Pale, Ashen, Obsidian e Lord of Death: mais vida, XP e loot.', tier = 'obsidian' },
            { page = 'items', title = 'Itens raros', text = 'De Communis a Mythicus, com 1 a 5 bônus sorteados.', item = 3288, shader = 'Rarity - Legendary' },
            { page = 'affixes', title = 'Bônus', text = 'Cada bônus, quanto rola e como eles somam.', item = 3296, shader = 'Rarity - Mythic' },
            { page = 'huntboard', title = 'Hunt Board', text = 'Rates de XP e loot de cada monstro, sorteadas a cada 2 horas.', outfit = 121 },
            { page = 'hunttasks', title = 'Hunt Tasks', text = 'As Linked Tasks, a task livre e os Hunt Points.', item = 3043 },
            { page = 'contract', title = 'Contrato do dia', text = 'Três objetivos por dia, o baú, o cofre da semana e o que fazer depois.', item = 2854 },
            { page = 'maestria', title = 'Maestria', text = 'Graus comprados com gold: +1% para sempre.', item = 3043 },
            { page = 'seals', title = 'Selos e troféus', text = 'O que a caça deixa no personagem: dano contra o monstro e outfits.', outfit = 289 },
            { page = 'season', title = 'Temporada e divisões', text = 'A escada do mês e a melhor hora de caça da semana.', item = 3155 },
            { page = 'presence', title = 'Presença, Fôlego e Alfa', text = 'Prêmios por estar online, XP guardado e o Alfa de cada hunt.', outfit = 34 },
            { page = 'bosses', title = 'Bosses', text = 'Mais de 100 bosses pela janela Bosses, que podem surgir raros.', outfit = 12 },
            { page = 'ascensao', title = 'Ascensão', text = 'Os caminhos de cada vocação e seus skillshots.', item = 3155 },
            { page = 'rates', title = 'Rates e experiência', text = 'As rates do servidor e o que as aumenta.', item = 239 },
            { page = 'vip', title = 'VIP', text = 'O que o VIP dá e como conseguir.', item = 3381 },
            { page = 'autoloot', title = 'Autoloot', text = 'Como o loot vai sozinho para a sua bolsa.', item = 2854 },
        } },
    },
}

WIKI_PAGES.monsters = {
    menu = 'Todas as criaturas',
    title = 'Criaturas',
    blocks = {
        { 'lead', 'As criaturas do nosso mundo, como na TibiaWiki: vida, experiência, elementos, habilidades, comportamento e loot de cada uma, direto do servidor.' },
        { 'p', 'Filtre pelo nome, pelo item que ela dropa, pela classe do bestiário ou pela fraqueza, e clique no título de uma coluna para ordenar. "Gold/kill" é quanto uma kill rende em média vendendo o loot.' },
        { 'monsterlist' },
    },
}

-- ---------------------------------------------------------------- items

local function itemPage(id, menu, title, lead)
    return { menu = menu, title = title, blocks = { { 'lead', lead }, { 'itemlist', id } } }
end

WIKI_PAGES.weapons = itemPage('weapons', 'Armas', 'Armas', 'Todas as armas do servidor, com ataque, defesa, level e vocação. Clique numa arma para ver quem dropa, quem vende, quanto um NPC paga por ela e se pode vir rara.')
WIKI_PAGES.equipment = itemPage('equipment', 'Equipamentos', 'Equipamentos', 'Capacetes, armaduras, calças, botas, escudos, spellbooks, aljavas, amuletos e anéis, com os atributos de cada um.')
WIKI_PAGES.supplies = itemPage('supplies', 'Suprimentos', 'Poções, runas e comida', 'O que se gasta caçando: poções, runas e comida, com quem vende e o preço. A página de cada runa mostra a magia que a faz.')
WIKI_PAGES.loot = itemPage('loot', 'Loot', 'Loot', 'Os itens que os monstros do nosso mundo dropam, com o valor que os NPCs pagam. "Valor" ordena pelo que dá mais dinheiro.')
WIKI_PAGES.otheritems = itemPage('otheritems', 'Outros itens', 'Outros itens', 'Ferramentas, bolsas, fontes de luz, itens para domar montarias, imbuement scrolls, chaves e tokens que dá para conseguir aqui.')

WIKI_PAGES.imbuements = {
    menu = 'Imbuements',
    title = 'Imbuements',
    blocks = {
        { 'lead', 'Imbuements dão bônus temporários a armas e equipamentos com slots de imbuement. Cada um tem três níveis (Basic, Intricate e Powerful), e cada nível pede materiais que os monstros dropam.' },
        { 'p', 'A Morvena, em Ventera, vende todos os materiais e imbuement scrolls prontos, se você estiver com pressa. A página de cada material mostra quais monstros o dropam.' },
        { 'imbuementlist' },
    },
}

-- ---------------------------------------------------------------- NPCs and quests

WIKI_PAGES.npcs = {
    menu = 'Todos os NPCs',
    title = 'NPCs',
    blocks = {
        { 'lead', 'Todos os NPCs do mapa: onde ficam, o que fazem e o que vendem e compram. Busque por nome, cidade ou pelo que procura ("poções", "runas", "banco", "addons").' },
        { 'npclist' },
    },
}

WIKI_PAGES.quests = {
    menu = 'Quests',
    title = 'Quests com NPCs',
    blocks = {
        { 'lead', 'As linhas de missões dos NPCs, na ordem em que se faz cada uma. Fale com o NPC e diga a palavra destacada na fala dele (mission, task...). Clique num NPC para ver onde ele fica.' },
        { 'h', 'Trox Quest (10 missões)' },
        { 'npcrows', { { '1ª missão', 'Lenado' }, { '2ª missão', 'Hamax' }, { '3ª missão', 'Amareth' }, { '4ª missão', 'Trutth' }, { '5ª missão', 'Embermane' },
            { '6ª missão', 'Egon' }, { '7ª missão', 'Sirius Black' }, { '8ª missão', 'Hatuso' }, { '9ª missão', 'Marx' }, { '10ª missão', 'Rei Tiberius' },
            { 'Ajuda', 'Bazith' }, { 'Ajuda', 'Fray' }, { 'Ajuda', 'Lais' } } },
        { 'h', 'Brave Warriors (5 missões)' },
        { 'npcrows', { { '1ª missão', 'Perseu' }, { '2ª missão', 'Saprohem' }, { '3ª missão', 'Barbosa' }, { '4ª missão', 'Lost Marcos' }, { '5ª missão', 'Dorbin' } } },
        { 'h', 'Gladiators Missions (8 missões)' },
        { 'npcrows', { { '1ª missão', 'Dundara' }, { '2ª missão', 'Shiryu' }, { '3ª missão', 'Gaara' }, { '4ª missão', 'Saski' }, { '5ª missão', 'Viggo' },
            { '6ª missão', 'Helena' }, { '7ª missão', 'Anakin' }, { '8ª missão', 'Hue' } } },
        { 'h', 'Outras missões' },
        { 'npcrows', { { 'Demon Oak', 'Oldrak' }, { 'Fundadores', 'Meteor Furious' }, { 'Bem ou mal', 'Palimuth' }, { 'Bem ou mal', 'Yalaharian' },
            { 'Pirate hat', 'Lissy' }, { 'Winged Helmet', 'Thandruil' }, { 'Permissão', 'Walter' }, { 'Bozo', 'Bozo' }, { 'Bellatrix', 'Bellatrix Lestrange' },
            { 'Glooth Fairy', 'Flora' }, { 'Galaxy', 'Magnus' }, { 'Sala de prêmios', 'Floaten' } } },
    },
}

-- ---------------------------------------------------------------- Mythos systems
-- (systems.lua builds them from the server's config)

WIKI_PAGES.rates = {
    menu = 'Rates e experiência',
    title = 'Rates do servidor',
    blocks = {
        { 'lead', 'A experiência, as skills e o magic level sobem em estágios: quanto mais alto o level, menor a rate. Os números abaixo vêm direto da configuração do servidor.' },
        { 'ratesinfo' },
        { 'links', { 'experience', 'huntboard' } },
    },
}

WIKI_PAGES.hunttasks = {
    menu = 'Hunt Tasks',
    title = 'Hunt Tasks (Szuszkin)',
    blocks = {
        { 'lead', 'As Tasks são as Linked Tasks, uma sequência de monstros do mais fraco ao mais forte, e a task livre, com o monstro que você escolher (até 3 por dia, por uma recompensa menor). As tasks pagam experiência, Hunt Points e charm points; os pontos compram itens na Loja de Tasks.' },
        { 'tasksinfo' },
        { 'links', { 'hunts', 'npcs' } },
    },
}

WIKI_PAGES.ascensao = {
    menu = 'Ascensão',
    title = 'Ascensão',
    blocks = {
        { 'lead', 'A Ascensão é a árvore de poder de cada vocação: três caminhos com cinco círculos cada, que melhoram as suas magias e liberam uma magia nova por caminho.' },
        { 'ascensaoinfo' },
        { 'links', { 'spells' } },
    },
}

WIKI_PAGES.bosses = {
    menu = 'Bosses',
    title = 'Bosses',
    blocks = {
        { 'lead', 'A janela Bosses (barra Mythos) leva você e o seu time até a sala da alavanca de mais de 100 bosses: os das quests do mapa oficial, os das raids e os old school, como Demodras, Orshabaal, Morgaroth e Ferumbras.' },
        { 'h', 'Como funciona' },
        { 'p', 'De uma área protegida, ou fora de combate, escolha o boss e vá para a sala dele. O time fica nos pisos marcados e alguém puxa a alavanca: todos entram na arena e o boss aparece. Quando ele morre, abre um portal de volta para o templo onde vocês entraram.' },
        { 'table', widths = { 150, 370 }, head = { 'Regra', 'Como é' },
          rows = {
              { 'Nível', 'Cada boss tem um nível calculado pela vida e pelo dano que ele tem de verdade no servidor: é o nível recomendado que a janela mostra. A alavanca abre para o time todo na metade desse nível, para quem quer tentar antes com um time maior' },
              { 'Espera', '4 horas entre duas lutas contra o mesmo boss das arenas novas; nos outros, a espera do mapa oficial. A janela mostra a de cada boss' },
              { 'Tempo', '20 minutos para matar o boss; depois a arena esvazia' },
              { 'Time', 'De 1 a 5 jogadores, nos pisos marcados' },
          } },
        { 'p', 'A janela lista os bosses pela experiência que dão, do maior para o menor, e mostra o que impede a luta antes de você ir: o nível, a sua espera, a de alguém da sua party ou um time que já está lutando.' },
        { 'h', 'Loot nas reward bags' },
        { 'p', 'O loot dos bosses vai para reward bags de quem lutou, conforme o dano e a cura de cada um. Elas ficam no baú de recompensas (Reward Chest) dos templos. No baú, o botão Pegar tudo leva os itens de todas as bags para os seus containers de loot, como o quick loot, até 200 por vez.' },
        { 'h', 'Bosses raros' },
        { 'p', 'Quando o time entra na arena, o boss pode surgir Pale, Ashen, Obsidian ou Lord of Death, como os monstros raros: com o nome (Pale Demodras), a cor, a aura, a caveira e as magias marcadas no chão do tier. Fica mais forte, e a reward bag de cada um que lutou ganha mais loot, mais gold, itens raros e Rarity XP.' },
        { 'table', widths = { 105, 55, 55, 55, 250 }, head = { 'Tier', 'Chance', 'Vida', 'Dano', 'Em cada reward bag' },
          rows = {
              { 'Pale', '20%', '+50%', '+15%', '1 rolagem extra de loot, gold x2, 75% de 1 item raro' },
              { 'Ashen', '10%', '+80%', '+25%', '1 rolagem extra, gold x3, 1 item raro e 4% de outro' },
              { 'Obsidian', '5%', '+120%', '+35%', '2 rolagens extras, gold x4, 1 item raro e 10% de outro' },
              { 'Lord of Death', '1%', '+170%', '+50%', '3 rolagens extras, gold x5, 1 item raro, e 20% de chance de um 2º e de um 3º' },
          } },
        { 'p', 'A chance vale por luta, e um VIP no time aumenta todas. As rolagens extras multiplicam a chance de cada item do loot do boss (até 50% por rolagem; itens abaixo de 0,3% não sobem). O item raro é uma peça do loot da bag que vira rara, ou uma peça comum quando a bag não tem equipamento. As magias do tier batem conforme o nível do boss. O boss raro não renasce, não mata os monstros em volta, e morrer para ele não traz a maldição do Lord of Death.' },
    },
}

-- The progress systems of the server's scripts/mythos (the owner, 2026-11-29:
-- the bar in doors, "caçar tem que ser o mais importante"). The numbers are
-- those files' own config tables: contract.lua, maestria.lua, seals.lua,
-- trophies.lua, season.lua, divisions.lua, presence.lua, alpha.lua,
-- milestones.lua, points.lua and hunt_tasks/00_config.lua (daily.degrees).
-- Keep them in sync when one of them is rebalanced.
WIKI_PAGES.contract = {
    menu = 'Contrato do dia',
    title = 'Contrato do dia e cofre da semana',
    blocks = {
        { 'lead', 'A barra do Mythos tem três portas: Caçar, Desafiar e Evoluir. Todo dia o botão Hoje traz um contrato com um objetivo de cada porta. Fechar os três abre o baú do dia.' },
        { 'table', widths = { 110, 430 }, head = { 'Porta', 'O objetivo do dia pode ser' },
          rows = {
              { 'Caçar', 'Completar uma task, completar uma task no Difícil ou no Insano, matar 250 monstros do seu level ou matar 3 monstros raros' },
              { 'Desafiar', 'Vencer um boss (o pódio da War Room também conta) ou vencer um boss no Heroico ou no Mythos' },
              { 'Evoluir', 'Usar a Roleta, a loja de Hunt Points ou a Maestria' },
          } },
        { 'h', 'O baú do dia' },
        { 'p', '15 Hunt Points e 100 Rarity XP. Cada dia seguido soma 1 ponto ao baú, até 5. Um dia sem jogar não zera a sequência.' },
        { 'h', 'Contratos guardados' },
        { 'p', 'O dia que termina com o contrato aberto fica guardado, até 2. Depois de fechar o de hoje, abra o guardado na janela: quem joga só no sábado faz os contratos da semana.' },
        { 'h', 'Cofre da semana' },
        { 'p', 'Os contratos fechados na semana (de segunda a domingo) abrem opções no cofre da semana seguinte. Você escolhe uma.' },
        { 'table', widths = { 270, 270 }, head = { 'Contratos na semana', 'Opções no cofre' },
          rows = { { '1', '1' }, { '3', '2' }, { '5', '3' } } },
        { 'p', 'O cofre pode trazer Hunt Points, Rarity XP, poções de XP, exercise weapons, gold, Prey Wildcards e, mais raramente, um Pergaminho de Ascensão, um Pergaminho de Raridade, uma Bag You Desire ou uma Bag of Mythical.' },
        { 'note', 'Depois do contrato nada trava. As Linked Tasks não têm limite por dia; a task livre paga cheio 3 vezes por dia (4 com VIP) e, depois disso, metade dos pontos e um quarto da experiência; bosses, War Room, eventos e a hunt continuam pagando.' },
        { 'h', 'Hunt Points de todas as portas' },
        { 'table', widths = { 330, 210 }, head = { 'De onde', 'Hunt Points' },
          rows = {
              { 'Boss vencido no Heroico', '5' },
              { 'Boss vencido no Mythos', '15' },
              { 'Pódio da War Room (os 3 primeiros do dia)', '10' },
              { 'Baú do dia', '15, mais 1 por dia seguido' },
              { 'Marco de level (a cada 50 levels)', 'level dividido por 5' },
          } },
        { 'p', 'Os bosses pagam nas 6 primeiras vitórias do dia, Heroico e Mythos somados. O Mythos VIP soma 10% a todos eles, como nas tasks.' },
        { 'links', { 'hunttasks', 'maestria', 'season' } },
    },
}

WIKI_PAGES.maestria = {
    menu = 'Maestria',
    title = 'Maestria',
    blocks = {
        { 'lead', 'A Maestria é para onde vai o gold de quem já tem equipamento: quatro trilhas de dez graus, cada grau um bônus pequeno para sempre. Nenhuma delas dá dano: o que dá força é caçar.' },
        { 'table', widths = { 100, 190, 250 }, head = { 'Trilha', 'Cada grau', 'O feito que ela pede' },
          rows = {
              { 'Fortuna', '+1% de loot', 'Etapas das Linked Tasks' },
              { 'Sabedoria', '+1% de experiência', 'Tasks no Difícil ou no Insano' },
              { 'Faro', '+2% de chance de monstro raro', 'Monstros raros mortos' },
              { 'Forja', '-2% no gold da Roleta', 'Bosses vencidos no Heroico ou no Mythos' },
          } },
        { 'h', 'Preço e level' },
        { 'p', 'O grau custa 1 milhão de gold vezes o grau ao quadrado e pede level 100 vezes o grau.' },
        { 'table', widths = { 80, 150, 150, 160 }, head = { 'Grau', 'Level', 'Preço', 'Total da trilha' },
          rows = {
              { '1', '100', '1 mi', '1 mi' },
              { '3', '300', '9 mi', '14 mi' },
              { '5', '500', '25 mi', '55 mi' },
              { '8', '800', '64 mi', '204 mi' },
              { '10', '1000', '100 mi', '385 mi' },
          } },
        { 'note', 'Os bônus multiplicam com o resto. Fortuna 5, Mythos VIP e uma hunt com loot em 1,3x: 1,05 x 1,10 x 1,30 = 1,50x de loot.' },
        { 'links', { 'contract', 'seals', 'vip' } },
    },
}

WIKI_PAGES.seals = {
    menu = 'Selos e troféus',
    title = 'Selos de monstro, troféus e marcos de level',
    blocks = {
        { 'lead', 'O que você caça fica no personagem. Cada task feita dá o selo do monstro, e os grandes feitos dão outfits que ninguém vende.' },
        { 'h', 'As três dificuldades da task' },
        { 'table', widths = { 90, 240, 100, 110 }, head = { 'Dificuldade', 'Regra', 'Hunt Points', 'Selo' },
          rows = {
              { { 'Normal (1 caveira)', '#60f860' }, 'Matar a quantidade, sem relógio', 'x1', 'nível 1' },
              { { 'Difícil (2 caveiras)', '#f7a55f' }, 'Dentro do tempo da task (level 100)', 'x1,5', 'nível 2' },
              { { 'Insano (3 caveiras)', '#f75f5f' }, 'Num tempo menor e sem morrer (level 200)', 'x2,5', 'nível 3' },
          } },
        { 'p', 'Vale para a task livre e para cada Linked Task. Se o tempo acabar, ou se você morrer no Insano, a task é perdida com as kills feitas (uma Linked Task volta a zero). O relógio só anda com você online.' },
        { 'h', 'O selo' },
        { 'p', 'Cada nível do selo é +1% de dano contra aquele monstro (e os que valem para a task dele), para sempre. No nível 3, +3% no loot dele. Uma Linked Task dá o selo de nível 1.' },
        { 'h', 'Troféus' },
        { 'table', widths = { 130, 250, 160 }, head = { 'Troféu', 'Como se ganha', 'Completo' },
          rows = {
              { 'Caçador (outfit Demon Hunter)', 'Um terço das Linked Tasks: o outfit. Dois terços: o primeiro add-on. Todas: o segundo.', { '+2% de dano em monstros', '#63c08a' } },
              { 'Matador (outfit Fiend Slayer)', '5 bosses diferentes no Heroico: o outfit. 10: o primeiro add-on. 10 no Mythos: o segundo.', { '+2% de dano em bosses', '#63c08a' } },
          } },
        { 'p', 'O bônus vale com qualquer outfit vestido. Os outfits da Store são só visuais.' },
        { 'h', 'Marcos de level' },
        { 'p', 'A cada 50 levels: Hunt Points (level dividido por 5), Rarity XP (igual ao level) e gold (level x 1.000). A cada 100, uma exercise weapon da sua vocação. Quem já tinha passado de marcos quando eles chegaram recebe o último que alcançou.' },
        { 'h', 'Recordes de boss' },
        { 'p', 'Cada vitória num boss de alavanca mostra o seu tempo, o seu recorde e o recorde da semana no servidor, por dificuldade.' },
        { 'links', { 'hunttasks', 'bosses', 'maestria' } },
    },
}

WIKI_PAGES.season = {
    menu = 'Temporada e divisões',
    title = 'Temporada do mês e divisões da semana',
    blocks = {
        { 'lead', 'Duas disputas em que todo mundo que joga ganha: a temporada, uma escada de 30 níveis por mês, e as divisões, que comparam a sua melhor hora de caça da semana.' },
        { 'h', 'Temporada' },
        { 'p', 'Tudo dá XP de temporada, e caçar dá mais. Cada 2.000 XP é um nível. Os prêmios aparecem desde o primeiro dia e são pegos na janela. A segunda trilha é do Mythos VIP.' },
        { 'p', 'Começou tarde ou ficou uns dias fora? Quem está atrás do ritmo do mês (a temporada inteira em 21 dias) ganha XP de temporada em dobro até alcançá-lo.' },
        { 'table', widths = { 330, 210 }, head = { 'O que você faz', 'XP de temporada' },
          rows = {
              { 'Matar um monstro do seu level', '1' },
              { 'Matar um monstro raro', '5' },
              { 'Cada Hunt Point ganho', '5' },
              { 'Fechar o contrato do dia', '300' },
              { 'Vencer um boss (Roleta, Heroico, Mythos)', '50, 100, 200' },
              { 'Pódio da War Room', '100' },
              { 'Cada hora online', '10' },
          } },
        { 'p', 'Prêmios da trilha livre: Rarity XP, Hunt Points, gold, poções de XP e exercise weapons; no nível 10 um Pergaminho de Ascensão, no 20 um Pergaminho de Raridade e no 30 uma Bag You Desire. Os itens da trilha vêm presos ao personagem.' },
        { 'h', 'Divisões' },
        { 'p', 'Sua nota é a melhor hora de caça da semana: a experiência base dos monstros que você matou numa hora cheia. Vale a melhor hora, não o total de horas, e bônus comprados não entram na conta. Você compete com personagens da sua faixa de level: 8 a 149, 150 a 299, 300 a 499, 500 a 799 e 800 ou mais.' },
        { 'table', widths = { 100, 220, 220 }, head = { 'Divisão', 'Quem', 'Prêmio na virada da semana' },
          rows = {
              { 'Mythos', 'Os 10% do topo da faixa', '150 Hunt Points e 500 Rarity XP' },
              { 'Ouro', 'Os 20% seguintes', '80 Hunt Points e 300 Rarity XP' },
              { 'Prata', 'Os 30% seguintes', '40 Hunt Points e 150 Rarity XP' },
              { 'Bronze', 'Todos os outros que caçaram', '5 Hunt Points' },
          } },
        { 'p', 'Numa faixa com 10 contas ou mais, as três primeiras contas ganham também 50, 30 e 20 Mythos Coins (uma colocação por conta). Os prêmios chegam no seu próximo login.' },
        { 'links', { 'contract', 'huntboard', 'vip' } },
    },
}

WIKI_PAGES.presence = {
    menu = 'Presença, Fôlego e Alfa',
    title = 'Presença, Fôlego, servidor cheio e o Alfa',
    blocks = {
        { 'lead', 'Estar online vale prêmio, mesmo treinando, e quanto mais gente online, melhor para todo mundo.' },
        { 'h', 'Presença' },
        { 'table', widths = { 200, 340 }, head = { 'Online no dia', 'Prêmio (na Store Inbox)' },
          rows = {
              { '1 hora', '1 exercise weapon (500 cargas)' },
              { '3 horas', '1 exercise weapon e 100 Rarity XP' },
              { '6 horas', '1 exercise weapon e 10 Hunt Points' },
              { '10 horas', '2 exercise weapons e 1 poção de XP' },
          } },
        { 'p', 'Os prêmios vêm presos ao personagem: são para usar, não para vender. Quem treina com exercise weapon não é desconectado por inatividade. Contam até 4 personagens por endereço.' },
        { 'h', 'Primeira semana' },
        { 'p', 'Os 7 primeiros dias que a sua conta joga 30 minutos (com um personagem level 20 ou mais) pagam um prêmio cada, um melhor que o outro. Não precisa ser seguido. A página Hoje mostra os sete e o que vem amanhã.' },
        { 'table', widths = { 100, 440 }, head = { 'Dia', 'Prêmio (preso ao personagem)' },
          rows = {
              { '1', '20 Hunt Points e 100 Rarity XP' },
              { '2', 'Poção de XP (+50% por 1 hora)' },
              { '3', '2 exercise weapons (500 cargas)' },
              { '4', '40 Hunt Points e 200 Rarity XP' },
              { '5', '5 Prey Wildcards' },
              { '6', '3 exercise weapons (500 cargas)' },
              { '7', 'Pergaminho de Raridade e 50 Hunt Points' },
          } },
        { 'h', 'De volta depois de um tempo' },
        { 'p', 'Ficou 10 dias ou mais sem jogar? Ao voltar, a conta ganha 3 horas de Fôlego (+25% de experiência caçando) e uma poção de XP. Os contratos dos dias fora ficam guardados, até 2. Uma vez a cada 30 dias.' },
        { 'h', 'Fôlego' },
        { 'p', 'Cada hora online sem caçar guarda 10 minutos de +25% de experiência para a próxima caça, até 2 horas guardadas. O Fôlego só é gasto enquanto você está matando monstros.' },
        { 'h', 'Servidor cheio' },
        { 'table', widths = { 200, 170, 170 }, head = { 'Jogadores online', 'Experiência', 'Loot' },
          rows = {
              { '30', '+3%', '-' },
              { '60', '+5%', '+3%' },
              { '100', '+8%', '+5%' },
              { '150', '+10%', '+8%' },
          } },
        { 'h', 'O Alfa da hunt' },
        { 'p', 'Cada monstro com hunt tem um contador com as kills de todos os jogadores. Quando ele enche, o Alfa nasce ao lado de quem deu a última kill: aquele monstro como Obsidian, com o dobro da vida. Quem fez 2% das kills (no mínimo 10, e só contam kills de um monstro de pelo menos 55% do seu level) desde o último Alfa recebe 10 Hunt Points, Rarity XP e XP de temporada quando ele cai, online ou não. O loot de Obsidian fica com quem matar.' },
        { 'p', 'O rastreador ao lado do mapa mostra quanto falta para o Alfa da hunt em que você está.' },
        { 'h', 'A meta do servidor' },
        { 'p', 'Toda semana o servidor inteiro tem uma meta de kills. Cada kill de um monstro do seu level, de qualquer jogador, soma. A meta tem três marcas, e cada uma paga quem fez a sua parte de kills na semana, online ou não. Veja a barra na página Hoje.' },
        { 'table', widths = { 150, 150, 240 }, head = { 'Marca', 'Suas kills na semana', 'Prêmio' },
          rows = {
              { '1/3 da meta', '150', '15 Hunt Points' },
              { '2/3 da meta', '300', '30 Hunt Points e 100 Rarity XP' },
              { 'Meta inteira', '450', '60 Hunt Points, 200 Rarity XP e 1 exercise weapon' },
          } },
        { 'p', 'A meta é fixada no começo da semana: 90% das kills que o servidor fez na semana anterior, com mínimo de 15.000.' },
        { 'links', { 'tiers', 'season', 'contract' } },
    },
}

WIKI_PAGES.bless = {
    menu = 'Bênçãos (bless)',
    title = 'Bênçãos (bless)',
    -- the numbers: the server's data/libs/systems/blessing.lua (prices and
    -- losses), scripts/vip/vip.lua (blessDiscount), scripts/rarity/
    -- 00_config.lua (deathCurse) and config.lua (adventurersBlessingLevel)
    blocks = {
        { 'lead', 'As bênçãos protegem você na morte: com todas elas você não perde nenhum item e perde muito menos experiência e skills. No Mythos é simples: digite !bless e pague.' },
        { 'h', 'Como pegar' },
        { 'p', 'Digite !bless no chat, em qualquer lugar, fora de combate. Aparece uma janela com o preço; ao confirmar, você recebe de uma vez todas as bênçãos que faltam. O gold sai da mochila ou do banco. Não precisa visitar NPC nem fazer quest.' },
        { 'table', widths = { 170, 370 }, head = { 'Regra', 'Como é' },
          rows = {
              { 'Até o nível 150', { 'Grátis: você recebe todas as bênçãos ao entrar no jogo', '#63c08a' } },
              { 'Acima do nível 150', 'Paga com gold pelo !bless, depois de cada morte' },
              { 'Mythos VIP', { '30% de desconto no preço', '#f7a55f' } },
              { 'Onde ver', 'Clique no ícone de bênçãos do inventário (ao lado do colar): dourado ou verde = protegido, cinza = falta bênção' },
              { 'Depois de morrer', 'As bênçãos são gastas na morte. Digite !bless de novo antes de voltar a caçar' },
          } },
        { 'h', 'Quanto custa' },
        { 'p', 'O preço sobe com o nível. Valores para comprar todas as 8 bênçãos de uma vez:' },
        { 'table', widths = { 120, 210, 210 }, head = { 'Nível', 'Preço', 'Com Mythos VIP (-30%)' },
          rows = {
              { '200', '234.000 gold', { '163.800 gold', '#f7a55f' } },
              { '300', '305.500 gold', { '213.850 gold', '#f7a55f' } },
              { '500', '420.500 gold', { '294.350 gold', '#f7a55f' } },
              { '1000', '708.000 gold', { '495.600 gold', '#f7a55f' } },
          } },
        { 'h', 'O que você perde ao morrer' },
        { 'p', 'Cada bênção tira 8% da perda de experiência e skills. Os itens dependem de quantas bênçãos você tem (sem amulet of loss):' },
        { 'table', widths = { 150, 195, 195 }, head = { 'Bênçãos', 'Perder a mochila', 'Perder cada item equipado' },
          rows = {
              { 'Nenhuma', { '100%', '#f75f5f' }, { '10%', '#f75f5f' } },
              { '1', '70%', '7%' },
              { '2', '45%', '4,5%' },
              { '3', '25%', '2,5%' },
              { '4', '10%', '1%' },
              { '5 ou mais (o !bless dá todas)', { '0%', '#63c08a' }, { '0%', '#63c08a' } },
          } },
        { 'p', 'Quem morre com caveira vermelha ou preta perde tudo, com ou sem bênção.' },
        { 'h', 'Atenção: Lord of Death' },
        { 'note', 'Se um Lord of Death matar você, há 70% de chance de a maldição dele cobrar, além da perda normal da morte, a experiência de 2 levels inteiros do seu level. Os itens seguem a regra normal: as bênçãos e o amulet of loss protegem como em qualquer morte.' },
        { 'p', 'A maldição vale só para o Lord of Death das hunts. Pale, Ashen e Obsidian não têm maldição, e morrer para um boss raro da janela Bosses também não.' },
        { 'links', { 'deathlord', 'vip' } },
    },
}

WIKI_PAGES.vip = {
    menu = 'VIP',
    title = 'Mythos VIP',
    blocks = {
        { 'lead', 'O Mythos VIP é um bônus mensal para a conta inteira, comprado com Mythos Coins.' },
        { 'vipinfo' },
    },
}

-- ---------------------------------------------------------------- spells

WIKI_PAGES.spells = {
    menu = 'Todas as magias',
    title = 'Magias',
    blocks = {
        { 'lead', 'Todas as magias de cada vocação com os números deste servidor: level, mana, cooldown e como aprender. As magias da sua vocação são suas ao chegar no level; as da Ascensão e da Roda do Destino têm o próprio caminho.' },
        { 'spelllist' },
    },
}

WIKI_PAGES.tiers = {
    menu = 'Como funciona',
    title = 'Monstros raros',
    blocks = {
        { 'lead', 'Qualquer monstro comum que você mata pode voltar dos mortos mais forte. O corpo treme, cinco avisos tocam no lugar e, 7 segundos depois, ele se levanta com um prefixo no nome, uma cor própria e um loot muito melhor.' },
        { 'tierstrip' },
        { 'h', 'As quatro camadas' },
        { 'table', widths = { 110, 64, 58, 58, 52, 52, 58 },
          head = { 'Tier', 'Chance', 'Vida', 'Ataque', 'XP', 'Loot', 'Ouro' },
          rows = {
              { { 'Pale', '#c9d6e3' }, '1,2%', 'x1,75', 'x1,1', 'x3,85', 'x3', 'x10' },
              { { 'Ashen', '#9aa0a8' }, '0,8%', 'x2,15', 'x1,15', 'x4,73', 'x6', 'x30' },
              { { 'Obsidian', '#9b7bff' }, '0,6%', 'x2,65', 'x1,2', 'x5,83', 'x12', 'x50' },
              { { 'Lord of Death', '#e04848' }, '0,2%', 'x3,30', 'x1,3', 'x7,26', 'x20', 'x50' },
          } },
        { 'p', 'Nas Tasks (Linked Tasks e task livre), um monstro raro conta como várias mortes, pela XP dele: Pale 3, Ashen 4, Obsidian 5 e Lord of Death 7.' },
        { 'p', 'Um monstro raro tem bem mais vida, mas o golpe e as magias normais dele batem quase como os do monstro comum (a coluna Ataque). Armadura e defesa são as do monstro normal, então o seu dano entra inteiro.' },
        { 'note', 'O perigo são as magias do tier: cada uma aparece marcada no chão antes de cair e bate muito forte. Saia da marca.' },
        { 'p', 'A chance é por morte de monstro. O sorteio começa pela camada mais alta, então um mesmo monstro nunca vira duas coisas ao mesmo tempo. Loot multiplica a chance de cada item da lista do próprio monstro nas rolagens extras, até no máximo 50% por rolagem, para o corpo não vir sempre com os mesmos itens; itens muito raros (abaixo de 0,3% de chance) não são multiplicados.' },
        { 'p', 'Ouro multiplica o ouro que o monstro dá normalmente: um Dragon Lord Obsidian deixa uns 4.600 de ouro em vez de uns 90. Ele vem em crystal e platinum coins.' },
        { 'p', 'O monstro que volta com tier não pertence a nenhum spawn: se ficar 5 minutos sem nenhum jogador a até 10 sqm, ele some.' },
        { 'h', 'Regras' },
        { 'p', 'A chance é a mesma para qualquer monstro comum. Um monstro raro que morre não volta de novo: matar um Pale não deixa um Ashen ou outro Pale mais provável. Bosses, summons e monstros de treino nunca voltam; os bosses da janela Bosses podem surgir já raros quando o time entra na arena (veja Bosses).' },
        { 'p', 'Só os monstros raros dão itens raros. Um monstro comum nunca dá.' },
        { 'p', 'Cada monstro raro lança a sua magia: o chão marca a área uns 3 segundos antes e o mapa fica na cor dele (azul gelado no Pale, brasa no Ashen, roxo escuro no Obsidian, escuro no Lord of Death). Saia da área marcada.' },
        { 'p', 'Todo o loot de um monstro raro vai para uma Loot Bag dentro do corpo. A bag não sai do corpo, só os itens de dentro.' },
        { 'p', 'Nada é anunciado para o servidor: só quem está perto vê os avisos.' },
        { 'p', 'Se o monstro estiver com rate alta no Hunt Board, as chances sobem. Veja a página do Hunt Board.' },
        { 'links', { 'pale', 'ashen', 'obsidian', 'deathlord', 'huntboard' } },
    },
}

local function tierPage(key, menu, extra)
    local tier = WIKI_TIERS[key]
    local blocks = {
        { 'tier', key },
        { 'h', 'Grau do item que ele dá' },
        { 'table', widths = { 90, 74, 60, 80, 86, 70 }, head = GRADE_HEAD,
          rows = { gradeRow(tier.name, tier.color, tier.grades) } },
    }
    for _, block in ipairs(extra) do
        table.insert(blocks, block)
    end
    return { menu = menu, title = tier.name, blocks = blocks }
end

WIKI_PAGES.pale = tierPage('pale', 'Pale', {
    { 'p', 'A camada mais comum: 1,2% das mortes (1 em 83). Tem 1,75 vez a vida, bate pouco mais que o monstro comum, dá quase 4 vezes a XP e o triplo de loot. As magias dele, marcadas no chão, são o que machuca. Em 45% das vezes ele deixa um item raro.' },
    { 'p', 'Ele tem caveira branca e uma cor fria, quase sem saturação.' },
    { 'links', { 'tiers', 'ashen' } },
})

WIKI_PAGES.ashen = tierPage('ashen', 'Ashen', {
    { 'p', 'Cinza de cinzas, com tons doentes de verde e violeta. Aparece em 0,8% das mortes (1 em 125), com caveira vermelha e fumaça em volta.' },
    { 'p', 'O loot é 6 vezes maior. Em 72% das vezes ele deixa um item raro.' },
    { 'links', { 'pale', 'obsidian' } },
})

WIKI_PAGES.obsidian = tierPage('obsidian', 'Obsidian', {
    { 'p', 'Roxo e azul, com caveira preta. Aparece em 0,6% das mortes (1 em 167).' },
    { 'p', 'Em 90% das vezes ele deixa um item raro. O corpo tem 2 rolagens extras de loot. Um terço dos raros já sai Praeclarus ou melhor.' },
    { 'links', { 'ashen', 'deathlord' } },
})

WIKI_PAGES.deathlord = tierPage('deathlord', 'Lord of Death', {
    { 'p', 'O monstro mais raro do jogo: 1 em 500 mortes. Deixa um item raro sempre e, em 16% das vezes, um segundo; 40% deles saem Legendarius ou Mythicus. Fica todo preto, com o pentagrama preto embaixo dele.' },
    { 'h', 'Quando ele chega' },
    { 'p', 'Todo outro monstro a até 6 sqm, no mesmo andar, morre na hora. Eles não dão loot nem XP e voltam pelo respawn normal. Bosses e summons de jogadores não morrem.' },
    { 'h', 'Se ele matar você' },
    { 'note', 'Em 70% das mortes para ele, a maldição cobra a experiência de 2 levels inteiros do seu level, além da perda normal. Os itens seguem a regra normal das bênçãos.' },
    { 'p', 'Vale quando ele dá o último golpe ou quando foi quem mais causou dano. Nos outros 30% das vezes não há perda extra.' },
    { 'h', 'O prêmio' },
    { 'p', 'Os itens raros podem sair de qualquer grau, mas 40% deles saem Legendarius ou Mythicus, mesmo de monstro fraco. Se o monstro não tiver equipamento na lista de loot dele (um rato, por exemplo), o corpo recebe equipamentos comuns sorteados, já raros.' },
    { 'links', { 'obsidian', 'grades' } },
})

WIKI_PAGES.huntboard = {
    menu = 'Hunt Board e raros',
    title = 'Hunt Board e monstros raros',
    blocks = {
        { 'lead', 'A cada rotação do Hunt Board, cada monstro sorteia três bônus separados: XP, loot e chance de monstros raros.' },
        { 'h', 'XP' },
        { 'p', 'A rate de XP vai de 1x a 3x. Cerca de dois em cada três monstros ficam em 1x e as rates altas são raras: só 4% passam de 2x. A média fica perto de 1,2x.' },
        { 'h', 'Monstros raros' },
        { 'p', 'A chance de o monstro voltar Pale, Ashen ou Obsidian tem o seu próprio sorteio, de 1x a 4x, com média perto de 1,2x. O Lord of Death mantém a chance dele.' },
        { 'table', widths = { 80, 70, 70, 80, 100 },
          head = { 'Rate de raros', 'Pale', 'Ashen', 'Obsidian', 'Lord of Death' },
          rows = {
              { '1x', '1,2%', '0,8%', '0,6%', '0,2%' },
              { '2x', '2,4%', '1,6%', '1,2%', '0,2%' },
              { '3x', '3,6%', '2,4%', '1,8%', '0,2%' },
              { { '4x', '#ffd27a' }, '4,8%', '3,2%', '2,4%', '0,2%' },
          } },
        { 'h', 'Loot' },
        { 'p', 'O loot tem o seu próprio sorteio, separado da XP: de 1x a 3x, com média perto de 1,2x. Um monstro pode estar com XP alta e loot em 1x, ou o contrário. Acima de 1x o monstro rola o loot mais vezes; itens únicos nunca saem duas vezes.' },
        { 'h', 'Força' },
        { 'p', 'Com XP acima de 1x o monstro também bate mais forte: dano x (1 + (rate - 1) x 0,125). A 2x ele bate 1,125 vez mais forte; a 3x, 1,25 vez. A vida dele não muda. Um monstro raro (Pale, Ashen, Obsidian, Lord of Death) bate mais forte na mesma medida e ainda ganha vida: 1,5 vez a 2x e 2 vezes a 3x, além da força do próprio tier.' },
        { 'p', 'O Hunt Board (no painel Mythos, à direita) mostra a rate de cada monstro agora. A rotação muda a cada 2 horas.' },
        { 'p', 'Os três bônus do sorteio aparecem em cima do nome de cada monstro, a partir de 2x, cada um com um ícone e o valor arredondado ao lado (2x, 3x, 4x). Em 1x não aparece nada.' },
        { 'p', 'A estrela é a rate de XP: clara em 2x e laranja em 3x. As moedas douradas são o loot e os cristais azuis são a chance de monstros raros: quanto maior o bônus, mais moedas ou cristais. No valor mais alto (XP 3x, loot 3x, raros 4x) o ícone brilha de tempos em tempos.' },
        { 'h', 'Prêmios do ranking' },
        { 'p', 'A hora só paga quando foi uma disputa de verdade: o primeiro precisa de 300 kills ou 10 milhões de XP na hora, e o ranking precisa de 3 contas concorrentes, de 3 conexões diferentes, cada uma com 100 kills ou 3,3 milhões de XP. Contam só os monstros que o próprio personagem feriu: a XP dividida da party não faz de ninguém um concorrente.' },
        { 'p', 'Uma conta leva no máximo 75 coins por dia dos prêmios de hora; passando disso, o prêmio vai para a próxima conta do ranking. Cada conta leva um prêmio por período.' },
        { 'p', 'A coin por hora online só conta enquanto você caça (XP de monstro nos últimos 15 minutos), para um personagem por conta e poucas contas por conexão. A janela do Hunt Board avisa embaixo da barra quando o seu tempo não está contando.' },
        { 'links', { 'tiers', 'experience' } },
    },
}

WIKI_PAGES.items = {
    menu = 'Item vira raro',
    title = 'Como um item vira raro',
    blocks = {
        { 'lead', 'Itens raros caem dos monstros raros (Pale, Ashen, Obsidian e Lord of Death) e de baús de quest. Eles têm de 1 a 5 bônus, uma cor própria e uma moldura com a cor do grau.' },
        { 'h', 'De onde vêm' },
        { 'table', widths = { 210, 300 },
          head = { 'Origem', 'Itens raros por morte' },
          rows = {
              { 'Monstro comum', 'Nunca: itens raros só caem de monstros raros' },
              { { 'Pale', '#c9d6e3' }, '0,45 (45% de chance de um)' },
              { { 'Ashen', '#9aa0a8' }, '0,72 (72% de chance de um)' },
              { { 'Obsidian', '#9b7bff' }, '0,9 (90% de chance de um)' },
              { { 'Lord of Death', '#e04848' }, '1,16 (um sempre, 16% de chance de outro)' },
              { 'Recompensa de quest', '25% de chance' },
          } },
        { 'p', 'Monstros raros sempre pagam: se não houver equipamento no corpo, um equipamento da lista de loot do próprio monstro é escolhido.' },
        { 'p', 'Qual equipamento vira raro é sorteado entre todos os da lista de loot do monstro, não só entre os que caíram, e os itens que caem muito não dominam o sorteio. Um raro de Dragon é steel shield 14% das vezes (seriam 37% pela chance de drop) e dragon shield 6% (seria 0,6%). Itens muito raros da lista (abaixo de 0,3% de chance) ficam de fora desse sorteio, mas se um deles cair ele pode virar raro.' },
        { 'p', 'Itens com carga ou tempo de uso nunca viram raros: eles se gastam ou viram outro item, e o raro sumiria junto. Ficam de fora o ice rapier, as armas de glooth, as armas shimmer, void boots, tiara of power, firewalker boots, os rainbow shields e parecidos.' },
        { 'h', 'Como o item é sorteado' },
        { 'p', 'Primeiro sai o grau. O grau decide quantos bônus o item tem e em que parte da faixa de cada bônus o valor cai. Depois saem os bônus, sempre do tipo do item: espada rola bônus de corpo a corpo, wand rola magia, bota rola velocidade.' },
        { 'h', 'Cada item tem o seu jeito' },
        { 'p', 'Os bônus de um item dependem uns dos outros. O item sorteia uma força só, dentro da faixa do grau, e essa força é dividida entre os bônus ao acaso. Um bônus que leva uma parte grande deixa menos para os outros: uma espada com Attack muito alto costuma ter os outros bônus mais baixos, e outra espada do mesmo grau pode ter tudo equilibrado. Em média, cada grau continua com a mesma força.' },
        { 'h', 'Menos bônus, bônus mais fortes' },
        { 'p', 'O número de bônus também é sorteado. Um Mythicus pode ter de 1 a 5, e a força do grau é a mesma: com menos bônus, cada um recebe mais. Num Mythicus de 2 bônus, cada bônus fica em média com 52% da faixa; num de 5, com 36%. Os valores altos são raros: a maioria dos itens fica na parte de baixo da faixa do grau.' },
        { 'p', 'Nenhum bônus passa do topo da faixa do grau, tenha o item um bônus ou cinco: o grau define o teto. Um bônus que vai de 1 a 20 (como Fire Resist num item de qualidade 0%) chega no máximo a:' },
        { 'table', widths = { 140, 90 }, head = { 'Grau', 'Teto' },
          rows = {
              { { 'Communis', '#63c08a' }, '11' },
              { { 'Rarus', '#4f8fe8' }, '11' },
              { { 'Praeclarus', '#a679e6' }, '15' },
              { { 'Legendarius', '#e2a443' }, '18' },
              { { 'Mythicus', '#e8e4ff' }, '20' },
          } },
        { 'p', 'Os itens sorteados antes de 26/11/2026 mantêm os valores que tinham, mesmo os que passavam do topo (um item de poucos bônus chegava a 1,5 vez a faixa).' },
        { 'table', widths = { 140, 74, 60, 80, 86, 70 }, head = { 'Quantos bônus', '1', '2', '3', '4', '5' },
          rows = {
              { { 'Communis', '#63c08a' }, '100%', '', '', '', '' },
              { { 'Rarus', '#4f8fe8' }, '45%', '55%', '', '', '' },
              { { 'Praeclarus', '#a679e6' }, '25%', '35%', '40%', '', '' },
              { { 'Legendarius', '#e2a443' }, '15%', '25%', '30%', '30%', '' },
              { { 'Mythicus', '#e8e4ff' }, '10%', '20%', '25%', '25%', '20%' },
          } },
        { 'p', 'Nenhum grau passa do teto que só o grau acima alcança, e nenhum bônus fica abaixo da metade do começo da faixa do grau (num Mythicus, nunca abaixo de 15% da faixa do bônus). Refazer o item na janela Rarity Bonuses sorteia tudo de novo, inclusive quantos bônus ele tem.' },
        { 'table', widths = { 140, 74, 60, 80, 86, 70 }, head = { 'Origem', 'Communis', 'Rarus', 'Praeclarus', 'Legendarius', 'Mythicus' },
          rows = {
              gradeRow('Quest', '#c8c8c8', { 40, 32, 18, 8, 2 }),
          } },
        { 'h', 'Qualquer monstro raro, qualquer grau' },
        { 'p', 'Todo monstro raro pode dar todos os graus, do rat ao demon. O que muda a chance é o tier: um Pale quase nunca dá Legendarius ou Mythicus, um Obsidian dá com frequência e o Lord of Death dá Legendarius ou Mythicus em 40% dos itens.' },
        { 'h', 'Bônus de quem achou' },
        { 'p', 'Quem matou o monstro tem o nome gravado no item ("Found by ..."). Enquanto essa pessoa usa o item, todos os bônus dele ficam 20% mais fortes. Para qualquer outro jogador, o item vale o valor que aparece na descrição.' },
        { 'h', 'Rolagem perfeita' },
        { 'p', 'Um bônus que cai exatamente no máximo da faixa é perfeito. Isso acontece mais ou menos uma vez a cada 100 mil itens, e o servidor inteiro fica sabendo. Mythicus também é anunciado para todos; Legendarius só para quem achou.' },
        { 'links', { 'grades', 'quality', 'pools', 'affixes' } },
    },
}

WIKI_PAGES.grades = {
    menu = 'Graus de raridade',
    title = 'Graus de raridade',
    blocks = {
        { 'lead', 'São cinco graus. Cada um tem uma cor no item e na moldura, um número máximo de bônus e uma faixa de valores. Quanto mais alto o grau, mais bônus o item pode ter e mais fortes eles são. Embaixo de cada grau, um exemplo real de arma sorteada pelo servidor.' },
        { 'grades' },
        { 'p', 'Um item pode ter menos bônus que o máximo do grau: o número também é sorteado, e com menos bônus cada um fica mais forte (a força do item é dividida entre eles).' },
        { 'p', 'A faixa diz de onde os valores saem dentro do mínimo e do máximo de cada bônus. Nos três graus de cima, os valores se concentram perto da parte de baixo da faixa e ficam cada vez mais raros perto do topo. Em um bônus de 1 a 20, metade dos Mythicus fica entre 7 e 10 e só uns 2% passam de 18.' },
        { 'p', 'Cada bônus rola sozinho: um item pode ter um bônus alto e os outros baixos.' },
        { 'links', { 'items', 'quality', 'pools' } },
    },
}

WIKI_PAGES.quality = {
    menu = 'Qualidade do item',
    title = 'Qualidade do item base',
    blocks = {
        { 'lead', 'Um raro feito de um item bom do Tibia é mais forte. Cada item tem uma qualidade de 0% a 100%, e ela aumenta a faixa dos bônus: um Legendarius de falcon plate passa um Mythicus de leather armor.' },
        { 'h', 'Como a qualidade é calculada' },
        { 'p', 'Metade vem do armor, da defesa ou do ataque do item (com o dano de elemento), comparado com os melhores do mesmo tipo: capacetes, armaduras, calças, botas, escudos e armas de uma e de duas mãos, cada um com os seus. 35% vêm do level exigido (level 400 conta tudo) e 15% dos slots de imbuement (dois contam tudo).' },
        { 'p', 'Wands, rods, armas de distância, anéis e amuletos não têm um valor desses no item, então usam o level (85%) e os slots (15%).' },
        { 'h', 'Quanto os bônus crescem' },
        { 'p', 'Dano, cura, leech, resistências, skills, magic level, vida e mana máximas e o dano de magia do elemento crescem até 3 vezes: x(1 + 2 x qualidade). Critical Hit Chance, Physical Resist, o Attack das armas de distância, Speed, Cleave, Splinter, Long Shot, Frenzy, Onslaught, Momentum, Ally Healing e Physical Reflect crescem até 2 vezes. Attack Speed, Cooldown Reduction e Dodge Chance não mudam.' },
        { 'p', 'Armor, Defense e o Attack das armas corpo a corpo são uma parte do valor do próprio item: Armor de 10% a 80% do armor do item, Defense de 8% a 60% da defesa e Attack de 8% a 50% do ataque com o elemento. Uma leather armor ganha de +1 a +3 de armor; uma falcon plate, de +2 a +14.' },
        { 'table', widths = { 200, 100, 120 }, head = { 'Item', 'Qualidade', 'Bônus até' },
          rows = {
              { 'leather armor', '11%', 'x1,22' }, { 'plate armor', '28%', 'x1,56' },
              { 'magic plate armor', '62%', 'x2,24' }, { 'falcon plate', '95%', 'x2,91' },
              { 'soulshell', '100%', 'x3,00' }, { 'spike sword', '37%', 'x1,74' },
              { 'magic sword', '75%', 'x2,50' }, { 'demon shield', '51%', 'x2,02' },
              { 'wand of vortex', '10%', 'x1,21' }, { 'wand of inferno', '24%', 'x1,49' },
              { 'soulhexer', '100%', 'x3,00' }, { 'ethereal ring', '85%', 'x2,70' },
          } },
        { 'p', 'A descrição do item mostra a qualidade dele, por exemplo Base quality 95% (bonuses up to x2.91).' },
        { 'h', 'Limite de um item' },
        { 'p', 'Num item de qualidade alta as faixas crescem, mas um bônus sozinho não passa de 2/3 do teto antigo do bônus (Healing Received para em 66%, uma resistência em 33%), vezes o topo da faixa do grau: Communis 50%, Rarus 55%, Praeclarus 75%, Legendarius 90%, Mythicus 100%. Armor, Defense e Attack não passam do valor do próprio item.' },
        { 'h', 'Itens que você já tinha' },
        { 'p', 'Os raros que já existiam ganharam o multiplicador do item uma vez, no mesmo lugar da faixa, e nenhum bônus diminuiu. Um Armor, Defense ou Attack antigo maior que a nova faixa continua como estava.' },
        { 'p', 'O Finisher saiu: um item que tinha ganhou outro bônus do seu tipo no lugar, no mesmo lugar da faixa.' },
        { 'p', 'O Perfect Shot saiu: um arco ou besta que tinha ganhou Long Shot no lugar, no mesmo lugar da faixa.' },
        { 'p', 'Wand/Rod Damage subiu de 15%-150% para 30%-250%: as wands e rods que já existiam ganharam x5/3 nesse bônus, uma vez.' },
        { 'p', 'Espadas, machados e clavas agora rolam Melee Skills, que sobe sword, axe e club juntas. Um Sword, Axe ou Club antigo virou Melee Skills com o mesmo valor.' },
        { 'p', 'Os bônus de dano (skills, magic level, crítico, dano de magia, bônus de magia de dano, wand/rod, pierce, cleave, perfect shot e splinter) e Max Health e Max Mana ficaram 50% mais fortes, nas faixas e nos tetos. Os itens que já existiam ganharam x1,5 nesses bônus, uma vez. Healing Received, Life Leech, Mana Leech e os bônus de magia de cura ficaram como estavam.' },
        { 'links', { 'pools', 'affixes' } },
    },
}

local function poolTable(rows)
    return { 'table', widths = { 200, 110, 200 }, head = { 'Bônus', 'Faixa', 'Observação' }, rows = rows }
end

WIKI_PAGES.pools = {
    menu = 'O que cada item rola',
    title = 'O que cada item pode rolar',
    blocks = {
        { 'lead', 'Cada tipo de item tem a sua lista de bônus. Um item com 5 bônus nunca repete o mesmo bônus.' },
        { 'note', 'As faixas abaixo são as de um item de qualidade 0%. A qualidade do item base aumenta a maioria delas, até 3 vezes (página Qualidade do item).' },
        { 'p', 'Magic Level, skills, Damage per Hit e Damage Taken per Hit vêm em pontos e crescem com o level do item. Damage per Hit vai de 8% a 38% de um golpe típico do level do item: no level 400, onde uma Great Fireball tira uns 380, de +47 a +144. Anel e amuleto sem level contam como level 100. Os exemplos são de um Mythicus. Itens rolados antes de 05/12/2026 com Magic Level ou skill em % (+20% Magic Level) continuam valendo igual.' },
        { 'h', 'Armas corpo a corpo' },
        poolTable({
            { 'Attack', '8% a 50%', 'do ataque da arma, com o elemento' }, { 'Melee Skills', 'pontos', 'sword, axe, club e fist juntas (punho: Fist Skill); level 270: +15 a +47' },
            { 'Damage per Hit', 'pontos', 'em cada golpe e magia; level 270: +46 a +117' },
            { 'Critical Hit Chance', '1% a 10%', '' }, { 'Critical Hit Damage', '2% a 38%', '' },
            { 'Life Leech', '1% a 12%', '' },
            { 'Attack Speed', '3% a 45%', 'duas mãos: 5% a 68%' }, { 'Cleave Damage', '5% a 23%', 'duas mãos: 8% a 38%' },
            { 'Attack Spell Damage', '5% a 23%', '' }, { 'Bônus de magia', '8% a 53%', 'até dois; knight (fist: monk); cura: 5% a 35%' },
            { 'Onslaught', '1% a 6%', 'golpe fatal, +60% de dano' },
        }),
        { 'h', 'Arcos e armas de distância' },
        poolTable({
            { 'Attack', '1 a 20', '' }, { 'Distance Skill', 'pontos', 'level 600: +20 a +63' },
            { 'Damage per Hit', 'pontos', 'em cada golpe e magia; level 300: +48 a +124' },
            { 'Critical Hit Chance', '1% a 10%', '' }, { 'Critical Hit Damage', '2% a 38%', '' },
            { 'Attack Speed', '3% a 45%', 'duas mãos: 5% a 68%' }, { 'Long Shot Damage', '4% a 20%', 'em monstros a 3 sqm ou mais' },
            { 'Splinter Chance', '5% a 23%', 'duas mãos: 8% a 18%' },
            { 'Attack Spell Damage', '5% a 23%', '' }, { 'Bônus de magia', '8% a 53%', 'até dois; paladin' },
            { 'Life Leech', '1% a 12%', '' }, { 'Mana Leech', '2% a 20%', '' },
            { 'Onslaught', '1% a 6%', 'golpe fatal, +60% de dano' },
        }),
        { 'h', 'Wands e rods' },
        poolTable({
            { 'Magic Level', 'pontos', 'level 6: +2 a +3; level 300: +13 a +41' }, { 'Damage per Hit', 'pontos', 'em cada golpe e magia; level 300: +48 a +124' },
            { 'Mana Leech', '2% a 20%', '' }, { 'Critical Hit Chance', '2% a 15%', '' },
            { 'Critical Hit Damage', '8% a 60%', '' }, { 'Wand/Rod Damage', '30% a 250%', '' }, { 'Max Mana', '3% a 23%', '' },
            { 'Cooldown Reduction', '2% a 14%', '' },
            { 'Dano de magia do elemento', '6% a 30%', 'elemento da própria arma (ex.: Death Spell Damage); nunca holy' }, { 'Ally Healing', '5% a 30%', 'só rods de druid' },
            { 'Attack Spell Damage', '5% a 23%', '' }, { 'Bônus de magia', '8% a 53%', 'até dois; wand: sorcerer, rod: druid; cura: 5% a 35%' },
            { 'Onslaught', '1% a 6%', 'golpe fatal, +60% de dano' },
        }),
        { 'h', 'Escudos' },
        poolTable({
            { 'Defense', '8% a 60%', 'da defesa do escudo' }, { 'Resistência', '1% a 15%', 'pode vir duas' }, { 'Healing Received', '5% a 30%', '' },
            { 'Max Health', '2% a 15%', '' }, { 'Physical Reflect', '1% a 15%', '' },
            { 'Damage Taken per Hit', 'pontos', 'menos dano em cada golpe de monstro; level 400: -49 a -92' },
        }),
        { 'h', 'Spellbooks' },
        poolTable({
            { 'Magic Level', 'pontos', 'level 220: +11 a +35' }, { 'Max Mana', '3% a 23%', '' }, { 'Defense', '8% a 60%', 'da defesa do livro' },
            { 'Resistência', '1% a 15%', 'pode vir duas' }, { 'Ally Healing', '5% a 30%', 'só livros de druid' }, { 'Cooldown Reduction', '2% a 14%', '' },
            { 'Dano de magia do elemento', '6% a 30%', 'elemento sorteado, nunca holy' }, { 'Attack Spell Damage', '5% a 23%', '' },
            { 'Damage Taken per Hit', 'pontos', 'menos dano em cada golpe de monstro' },
            { 'Bônus de magia', '8% a 53%', 'um; da vocação do livro; cura: 5% a 35%' },
        }),
        { 'h', 'Capacetes, armaduras e calças' },
        poolTable({
            { 'Armor', '10% a 80%', 'do armor do item' }, { 'Resistência', '1% a 15%', 'pode vir até três' }, { 'Healing Received', '5% a 30%', '' },
            { 'Skill da vocação', 'pontos', 'ML, melee, distance ou fist, pelo level do item' },
            { 'Damage Taken per Hit', 'pontos', 'menos dano em cada golpe de monstro; level 400: -49 a -92' },
            { 'Dodge Chance', '1% a 6%', '' }, { 'Physical Reflect', '1% a 15%', '' }, { 'Cooldown Reduction', '2% a 14%', '' },
            { 'Speed', '5 a 50', 'só calças' },
            { 'Life Leech', '1% a 6%', 'só capacete e armadura' }, { 'Mana Leech', '1% a 10%', 'só capacete e armadura' },
            { 'Momentum', '2% a 16%', 'só capacete' }, { 'Transcendence', '1% a 2%', 'só calça' },
        }),
        { 'h', 'Botas' },
        poolTable({
            { 'Armor', '10% a 80%', 'do armor da bota' }, { 'Speed', '5 a 50', '' }, { 'Resistência', '1% a 15%', 'pode vir duas' },
            { 'Healing Received', '5% a 30%', '' }, { 'Max Health', '2% a 15%', '' }, { 'Dodge Chance', '1% a 6%', '' },
            { 'Damage Taken per Hit', 'pontos', 'menos dano em cada golpe de monstro' },
        }),
        { 'h', 'Anéis e amuletos' },
        { 'p', 'Só os que não têm carga nem tempo de uso.' },
        poolTable({
            { 'Max Health', '2% a 12%', '' }, { 'Resistência', '1% a 10%', 'pode vir duas' },
            { 'Transcendence', '1% a 2%', '' }, { 'Frenzy', '1% a 3%', 'por monstro morto, até 5' },
            { 'Momentum', '2% a 12%', '' }, { 'Onslaught', '1% a 4%', 'golpe fatal, +60% de dano' },
            { 'Critical Hit Damage', '2% a 25%', '' },
            { 'Attack Spell Damage', '3% a 15%', '' }, { 'Life Leech', '1% a 6%', '' }, { 'Mana Leech', '1% a 10%', '' },
            { 'Healing Received', '5% a 20%', '' }, { 'Dodge Chance', '1% a 4%', '' },
            { 'Damage per Hit', 'pontos', 'em cada golpe e magia; level 400: +56 a +144' },
        }),
        { 'p', 'Physical Resist vai até 14% por item: é a resistência mais forte.' },
        { 'links', { 'quality', 'affixes', 'stacking' } },
    },
}

-- the rows still carry the cap each bonus had (third value); the total
-- caps are off on the server (RarityConfig.capTotals), so it is not shown
local function affixTable(rows)
    local shown = {}
    for i, row in ipairs(rows) do
        shown[i] = { row[1], row[2] }
    end
    return { 'table', widths = { 120, 390 }, head = { 'Bônus', 'O que faz' }, rows = shown }
end

WIKI_PAGES.affixes = {
    menu = 'Lista de bônus',
    title = 'Lista de bônus',
    blocks = {
        { 'lead', 'Todos os bônus que um item raro pode ter. O total dos bônus de ataque não tem teto: o que todos os seus itens juntos dão não é cortado. Os defensivos têm: Life Leech 35%, resistência a um elemento 50% (física 20%) e Cooldown Reduction 30%. Bônus em porcentagem de vários itens se combinam com retorno decrescente (veja Como os bônus somam); o servidor para Attack Speed, Dodge e Cleave Damage em 100%. Na janela Rarity Bonuses e na roleta, o (i) ao lado de um bônus explica o que ele faz.' },
        { 'h', 'Ataque' },
        affixTable({
            { 'Attack', 'Ataque a mais na arma. Nas armas corpo a corpo é uma parte do ataque da própria arma.', '' },
            { 'Melee Skills', 'Pontos a mais em sword, axe, club e fist ao mesmo tempo (+6 Melee Skills). Vem de espadas, machados, clavas e armaduras de knight. Todos os itens juntos dão no máximo 5 mais 25% do seu level.', '' },
            { 'Fist Skill', 'Pontos a mais em fist fighting. Vem das armas de punho e das armaduras de monk.', '' },
            { 'Distance Skill', 'Pontos a mais em distance.', '' },
            { 'Damage per Hit', 'Dano a mais em cada golpe e magia num monstro (+120 Damage per Hit: +120 em cada golpe), nunca mais que o próprio golpe; magia de área dá metade a cada monstro depois do primeiro. Não vale em jogador, queimadura, campo, invocação, splinter, cleave nem reflect. Vem de armas, wands, rods, anéis e amuletos. Todos os itens juntos dão no máximo metade de um golpe típico do seu level: 100 no level 100, 190 no 400, 307 no 1000. Um item acima disso mostra quanto vale no seu level.', '' },
            { 'Hit Chance', 'Chance de acerto a mais na arma de distância.', '' },
            { 'Critical Hit Chance', 'Chance de golpe crítico.', '50%' },
            { 'Critical Hit Damage', 'Dano a mais no golpe crítico.', '100%' },
            { 'Life Leech', 'Parte do dano volta como vida.', '35%' },
            { 'Mana Leech', 'Parte do dano volta como mana.', '40%' },
            { 'Attack Speed', 'Ataca mais rápido. Só vem da arma: até 100% numa arma de duas mãos Mythicus com um bônus só, e até 66% numa de uma mão.', '100%' },
            { 'Cleave Damage', 'Golpes corpo a corpo e magias corpo a corpo de alvo único (exori ico, exori gran ico, exori hur e os golpes de alvo único do monk) acertam os dois sqm ao lado do alvo com essa parte do dano. Um item chega a 75% com um bônus só e a 50% com todos os bônus do grau.', '75%' },
            { 'Long Shot Damage', 'Dano a mais nos ataques e magias em monstros a 3 sqm ou mais de você. Vem de arcos e bestas.', '30%' },
            { 'Splinter Chance', 'Chance de o ataque básico de arma de distância, wand ou rod estilhaçar: o mesmo dano acerta todos os monstros nos 8 sqm em volta do alvo. Vale também com diamond, burst e poison arrow e viper star (no monstro atacado).', '38%' },
            { 'Wand/Rod Damage', 'Dano a mais no ataque de wand e rod. No máximo quadruplica o dano.', '300%' },
            { 'Dano de magia do elemento', 'Mais dano das magias e runas de um elemento (Fire, Earth, Energy, Ice, Holy ou Death Spell Damage). Vem de wands, rods e spellbooks.', '75%' },
        }),
        { 'p', 'Item que cai e item roletado sorteiam do mesmo jeito, com as mesmas faixas. A única diferença é o item que você mesmo achou: enquanto você usa, todos os bônus dele ficam 20% mais fortes.' },
        { 'h', 'Magia' },
        affixTable({
            { 'Magic Level', 'Níveis a mais de magic level (+5 Magic Level). Todos os itens juntos dão no máximo 4 mais 20% do seu level. Num item antigo pode vir em %: porcentagem do seu ML base, ML 100 com +5% vira 105.', '' },
            { 'Max Mana', 'Mana máxima a mais.', '52%' },
            { 'Cooldown Reduction', 'Cooldowns das magias mais curtos, e a espera entre duas magias de ataque ou de cura encurta metade disso (20% deixa os 2 s em 1,8 s). Vem de wands, rods, spellbooks, capacetes, armaduras e calças.', '20%' },
            { 'Ally Healing', 'Cura a mais em outro jogador (exura sio, mass healing). Não vale em você.', '40%' },
            { 'Attack Spell Damage', 'Dano a mais em todas as magias de ataque (as faladas, não runas). Vem das armas e dos spellbooks.', '60%' },
            { 'Bônus de magia', 'Dano a mais em uma magia ou runa, ou cura a mais se for magia de cura. Soma com Attack Spell Damage.', '150%' },
        }),
        { 'h', 'Bônus de magia por vocação' },
        { 'p', 'Cada arma só rola magias da vocação que usa ela. No item aparece com as palavras da magia, por exemplo +18% Exori Gran Damage ou +20% Exura Vita Healing. Espadas, machados e clavas rolam magias de knight, armas de punho de monk, arcos e bestas de paladin, wands de sorcerer, rods de druid, e spellbooks da vocação do livro.' },
        { 'table', widths = { 80, 430 }, head = { 'Vocação', 'Magias' },
          rows = {
              { 'Knight', 'exori, exori gran, exori ico, exori gran ico' },
              { 'Paladin', 'exevo mas san, exori gran con' },
              { 'Sorcerer', 'exevo gran mas flam, exevo gran mas vis, exevo vis hur, exevo gran flam hur; só wands: runas sudden death, great fireball e thunderstorm' },
              { 'Druid', 'exevo gran mas tera, exevo gran mas frigo, exevo gran frigo hur, exura gran mas res, exura vita e exura sio (cura); só rods: runas sudden death, avalanche e stone shower' },
              { 'Monk', 'exori gran mas pug, exori mas pug, exori gran pug, exori gran nia, exori mas nia, exori pug, exori med pug, exori nia, exori amp pug, exura gran tio e exura mas nia (cura)' },
          } },
        { 'h', 'Defesa' },
        affixTable({
            { 'Armor, Defense', 'Armor ou defesa a mais no item, uma parte do valor do próprio item.', '' },
            { 'Max Health', 'Vida máxima a mais.', '75%' },
            { 'Resistência', 'Menos dano de fire, earth, energy, ice, holy ou death.', '37%' },
            { 'Physical Resist', 'Menos dano físico. A mais forte e a mais rara.', '15%' },
            { 'Healing Received', 'Magias, runas e poções curam mais. Leech não conta.', '100%' },
            { 'Dodge Chance', 'Chance de desviar de um golpe.', '12%' },
            { 'Physical Reflect', 'Devolve parte do dano físico que um monstro causa em você.', '15%' },
            { 'Damage Taken per Hit', 'Cada golpe de monstro tira esse tanto a menos de dano (-30 Damage Taken per Hit), depois de armor e resistências, nunca mais que metade do golpe. Não vale em queimadura, campo nem golpe de jogador. Forte contra muitos monstros, fraco contra boss. Todos os itens juntos dão no máximo um quinto do golpe de um monstro do seu level: 24 no level 100, 92 no 400, 190 no 1000.', '' },
            { 'Speed', 'Velocidade a mais. Vem de botas e calças.', '80' },
        }),
        { 'h', 'Anéis e amuletos' },
        affixTable({
            { 'Frenzy', 'Cada monstro que você mata dá esse dano a mais por 8 s, até 5 vezes; matar de novo renova. Bom em hunt de muitos monstros, fraco em boss. Antes se chamava Momentum.', '5% (x5)' },
        }),
        { 'h', 'Bônus da Exaltation Forge' },
        { 'p', 'Os mesmos efeitos que a forja dá pelo tier do item. Um item raro não entra na forja, então em cada slot vale o tier ou o raro; os dois somam se vierem de slots diferentes (arma forjada e bota rara, por exemplo). A Ruse da forja é o Dodge Chance das armaduras.' },
        affixTable({
            { 'Onslaught', 'Chance de um golpe ou magia de ataque ser Fatal: 60% de dano a mais. Vem de armas, wands e rods (forja tier 10: 9%).', '9%' },
            { 'Momentum', 'Em combate, a cada 2 s, chance de tirar 2 s de todos os cooldowns. Vem de capacetes (forja tier 10: 24%).', '24%' },
            { 'Transcendence', 'Em combate, a cada 2 s, chance de virar o avatar da vocação por 7 s: 15% menos dano recebido e todo golpe crítico. Vem de calças, anéis e amuletos (forja tier 10: 2,35%).', '4%' },
        }),
        { 'h', 'Resistências e a cor da gema' },
        { 'table', widths = { 120, 120 }, head = { 'Elemento', 'Nome no item' },
          rows = {
              { 'Fire', { 'Igneus', '#ff6a3d' } }, { 'Earth', { 'Terrenus', '#8bc34a' } },
              { 'Energy', { 'Fulmineus', '#b388ff' } }, { 'Ice', { 'Glacialis', '#4dd0e1' } },
              { 'Holy', { 'Sacer', '#ffe082' } }, { 'Death', { 'Mortifer', '#b07ad8' } },
              { 'Physical', { 'Corporalis', '#b0bec5' } },
          } },
        { 'h', 'Rarity XP: refazer o item' },
        { 'p', 'Matar um monstro Pale, Ashen, Obsidian ou Lord of Death dá Rarity XP para quem tem o loot: a experiência do monstro dividida por 100, vezes 1 (Pale), 2 (Ashen), 4 (Obsidian) ou 10 (Lord of Death). Um Pale Dragon dá 7, um Obsidian Dragon dá 28.' },
        { 'p', 'Também dá para comprar Rarity XP na loja de Hunt Tasks: 50 por 30 pontos ou 500 por 300.' },
        { 'p', 'Na janela Rarity Bonuses, cada item raro que você está usando tem o botão Refazer. Ele sorteia o item inteiro de novo, no mesmo grau: quantos bônus, quais bônus e os valores. O item, o grau e o nome de quem achou continuam. Os bônus antigos são perdidos e os novos podem sair melhores ou piores; não tem volta.' },
        { 'p', 'A roleta gira um espaço de bônus de cada vez. Um bônus aparece com o valor que teria se todos os espaços seguintes também tivessem bônus; cada espaço que cai em sem bônus deixa os bônus de cima mais fortes, até o valor real do item.' },
        { 'table', widths = { 160, 120 }, head = { 'Grau do item', 'Refazer' },
          rows = {
              { 'Communis', '20' }, { 'Rarus', '50' }, { 'Praeclarus', '125' },
              { 'Legendarius', '300' }, { 'Mythicus', '700' },
          } },
        { 'p', 'O preço depende também do item: quanto melhor ele é no seu slot (armor, ataque ou defesa comparados aos melhores, level exigido e slots de imbuement), mais caro fica refazer, selar um bônus ou ascender. Vai de 0,6x a 5x o preço da tabela: anel ou amuleto sem level 0,6x, plate armor 1,25x, golden armor 2,3x, magic plate armor 2,75x, falcon plate 4,7x, itens soul 5x. Refazer um Mythicus custa 871 numa plate armor e 3500 num soulshell.' },
        { 'p', 'A Store também vende Rarity XP na categoria Rarity: 500 por 250 coins, 1500 por 700 e 5000 por 2200.' },
        { 'h', 'Subir o grau' },
        { 'p', 'Na aba Upgrade da roleta o item sobe um grau, por gold e Rarity XP. Se der certo, ele mantém os bônus que tinha e ganha um bônus novo do grau novo. Pode não acontecer nada, e o item pode quebrar e sumir; a barra de proteção diminui a chance de quebrar por um preço maior.' },
        { 'h', 'Desmanchar' },
        { 'p', 'O botão Desmanchar da roleta destrói o item raro e devolve Rarity XP: 5 (Communis), 15 (Rarus), 40 (Praeclarus), 100 (Legendarius) ou 250 (Mythicus), vezes o mesmo multiplicador do item que encarece o refazer. Serve para os raros que você não vai usar nem vender.' },
        { 'h', 'Vender itens raros' },
        { 'p', 'Nenhum NPC compra item raro na janela de troca, nem no vender tudo, então um raro nunca é vendido sem querer. Para vender, fale hi e depois raros (ou rare) ao Gersao, no templo de Ventera.' },
        { 'p', 'Abre uma janela com os itens raros das suas mochilas que o Gersao compra, com os bônus de cada um e o preço: o que o Gersao paga pelo item comum, mais 300 gold, vezes o grau (Communis x1, Rarus x2, Praeclarus x3, Legendarius x4, Mythicus x5). Uma espada que ele compra por 100 sai por 400 Communis e 2.000 Mythicus. Marque um por um ou use os botões de grau (por exemplo, Communis marca todos os Communis), confira o total e clique em Vender marcados. O ouro vai para o banco.' },
        { 'p', 'Itens equipados não aparecem: tire o item do corpo antes. Se no meio da venda tiver um Legendarius, um Mythicus ou um item com rolagem perfeita, a confirmação avisa.' },
        { 'links', { 'stacking', 'pools' } },
    },
}

WIKI_PAGES.stacking = {
    menu = 'Como os bônus somam',
    title = 'Como os bônus somam',
    blocks = {
        { 'lead', 'Bônus em porcentagem de vários itens não se somam direto. Eles se combinam como a esquiva do Dota: cada item age sobre o que sobrou dos outros.' },
        { 'h', 'A conta' },
        { 'p', 'Total = 1 - (1 - a) x (1 - b) x (1 - c) ...' },
        { 'table', widths = { 220, 120, 120 }, head = { 'Itens', 'Soma direta', 'Total real' },
          rows = {
              { 'Dodge 4% + 4% + 4%', '12%', '11,5%' },
              { 'Fire Resist 10% + 10%', '20%', '19%' },
              { 'Critical Hit Chance 10% + 10%', '20%', '19%' },
              { 'Onslaught 5% + 5%', '10%', '9,75%' },
          } },
        { 'p', 'Bônus fixos, como Attack, Armor e Speed, somam direto. O total não tem teto: em porcentagem, cada item a mais rende um pouco menos que o anterior, e o total chega perto de 100% sem passar.' },
        { 'h', 'Com imbuements e a forja' },
        { 'p', 'Os bônus de raridade somam com os imbuements, e com a Exaltation Forge. Crit e leech da raridade se juntam aos do Strike e do Vampirism/Void.' },
        { 'note', 'A chance de crítico da raridade se junta aos 10% do Strike.' },
        { 'h', 'Bônus de quem achou' },
        { 'p', 'Os 20% a mais do item que você mesmo achou entram no valor do item, antes de combinar com os outros.' },
        { 'links', { 'affixes', 'experience' } },
    },
}

WIKI_PAGES.experience = {
    menu = 'Experiência',
    title = 'Bônus de experiência',
    blocks = {
        { 'lead', 'Todos os bônus de XP multiplicam um ao outro. Nenhum deles anula outro.' },
        { 'table', widths = { 200, 160, 150 }, head = { 'Fonte', 'Bônus', 'Como entra' },
          rows = {
              { 'Monstro raro', 'x3,85 a x7,26', 'multiplica' },
              { 'Boosted creature', 'x2', 'multiplica, vale para a versão rara' },
              { 'Prey de XP', 'o valor do slot', 'multiplica' },
              { 'XP Boost e level baixo', 'o valor de cada', 'somam entre si' },
              { 'Stamina', 'a da sua stamina', 'multiplica' },
              { 'Rate do servidor', 'a do seu level', 'multiplica' },
              { 'Hunt Board', 'a rate do monstro', 'multiplica' },
          } },
        { 'h', 'Exemplo' },
        { 'p', 'Um Ashen Dragon (700 de XP base) que é o boosted creature do dia, com um anel de +10% e o Dragon a 2x no Hunt Board:' },
        { 'p', '700 x 1,9 x 2 x 1,1 x 2 = 5.852, e depois a stamina e a rate do servidor.' },
        { 'p', 'Monstros invocados por outros monstros não recebem a rate do Hunt Board.' },
        { 'links', { 'huntboard', 'stacking' } },
    },
}

-- ---------------------------------------------------------------- auto loot

WIKI_PAGES.autoloot = {
    menu = 'Auto Loot',
    title = 'Auto Loot',
    blocks = {
        { 'lead', 'O auto loot está ligado para todo mundo. Quando um monstro morre, o servidor pega o loot e coloca na sua bag sozinho, sem você clicar no corpo.' },
        { 'h', 'Quando o loot vai direto para a bag' },
        { 'p', 'Tudo isto precisa valer ao mesmo tempo:' },
        { 'table', widths = { 230, 290 }, head = { 'Regra', 'Se não valer' },
          rows = {
              { 'Você deu mais dano no monstro', 'Só quem deu mais dano recebe o auto loot. Se um summon seu deu a maior parte do dano, ninguém recebe' },
              { 'Dá para andar até o corpo', 'Corpo atrás de parede, num buraco ou em outro andar fica inteiro no chão' },
              { 'O item está com Pegar marcado', 'O item fica no corpo' },
              { 'Você aguenta o peso', 'O item fica no corpo, com o aviso de que está pesado demais' },
              { 'A bag de destino tem espaço', 'O item fica no corpo, com o aviso de que a bag está cheia' },
              { 'Não é um boss de reward chest', 'O loot do boss vai para o reward chest, como sempre' },
          } },
        { 'p', 'Os itens raros que caem dentro da caixa de raridade saem da caixa e vão para a bag como qualquer outro item.' },
        { 'h', 'Para qual bag vai' },
        { 'table', widths = { 40, 480 }, head = { '', 'O servidor tenta nesta ordem' },
          rows = {
              { '1', 'A loot pouch, se você tiver uma' },
              { '2', 'A bag que você escolheu para a categoria do item na janela Auto Loot (armas, poções, ouro...). Uma categoria com bag própria ganha da loot pouch' },
              { '3', 'A bag padrão (Unassigned Loot)' },
              { '4', 'A backpack principal, se "Usar a backpack principal se faltar bag" estiver marcado' },
          } },
        { 'p', 'Se nenhuma dessas existir, o item fica no corpo. Bags e backpacks que caem no loot não entram na loot pouch: vão para a bag da categoria ou para a backpack principal. Itens da Store vão para a Store Inbox.' },
        { 'p', 'Só o auto loot e o "Pegar loot do corpo" põem itens na loot pouch. Arrastar um item para dentro dela não funciona, mas tirar itens de lá funciona normal.' },
        { 'h', 'Quando precisa clicar no corpo' },
        { 'p', 'Clique com o botão direito no corpo e escolha "Pegar loot do corpo". O servidor anda até o corpo e pega de novo tudo que está com Pegar marcado. Use depois de liberar espaço ou peso, ou quando o corpo estava longe ou atrás de alguma coisa.' },
        { 'p', '"Pegar loot do corpo" segue a mesma lista, então um item desmarcado continua no corpo. Para levar um item desmarcado, escolha "Abrir" e arraste o item para a sua bag.' },
        { 'h', 'Escolher o que pegar' },
        { 'p', 'Abra o painel Mythos e clique em Auto Loot. Com a busca vazia aparecem os seus drops recentes, cada um com a caixa Pegar. Para um item que ainda não caiu, digite o nome na busca.' },
        { 'p', 'Pegar marcado: o auto loot leva o item. Desmarcado: o item fica no corpo. A lista vale para o personagem e fica salva entre logins.' },
        { 'h', 'Pegar pelo preço do Gersao' },
        { 'p', 'Já vem ligado em 500: um personagem novo pega as moedas e todo item que o Gersao compra por 500 gold ou mais. Para mudar, digite outro valor em "Pegar se o Gersao paga >=", ou desmarque para escolher item por item. Cada item da lista mostra quanto o Gersao paga.' },
        { 'p', 'Moedas e itens raros (de Communis a Mythicus) são sempre pegos, mesmo abaixo do valor. Uma caixa Pegar que você muda na mão vale mais que o preço: dá para levar um item barato ou deixar um caro. Com a regra ligada, as listas Skipped e Accepted ficam paradas, e o botão de limpar apaga só essas exceções.' },
        { 'p', 'Do lado esquerdo da janela você escolhe a bag de cada categoria. Desmarque "Usar a backpack principal se faltar bag" se não quiser loot caindo solto na backpack principal.' },
    },
}

-- ---------------------------------------------------------------- hunts and travel

WIKI_PAGES.hunts = {
    menu = 'Hunts por nível',
    title = 'Hunts por nível',
    blocks = {
        { 'lead', 'Todas as hunts que o Hunts TP do Hunt Board alcança, do nível mais baixo ao mais alto. O nível é o recomendado pelas Hunt Tasks para o monstro, já contando o ritmo do servidor: aqui o XP sobe bem mais rápido que skill e magic level, então um monstro pede mais nível do que no Tibia normal (um Dragon pede 165, um Demon 440); "Perto de" é a cidade mais perto da hunt.' },
        { 'p', '"Perto do meu level" mostra só as hunts de 55% a 110% do seu level. Clique num monstro para ver a página dele.' },
        { 'huntlist' },
        { 'links', { 'travel', 'huntboard' } },
    },
}

WIKI_PAGES.travel = {
    menu = 'Como se locomover',
    title = 'Como se locomover',
    blocks = {
        { 'lead', 'Ventera é a cidade principal. Do templo dá para ir a qualquer hunt, cidade ou evento sem andar muito.' },
        { 'h', 'No templo de Ventera' },
        { 'table', widths = { 150, 396 }, rows = {
            { { 'Teleportes', '#ffd27a' }, 'Leva ao prédio de teleports: a sala das hunts, o salão das Novas Hunts, a sala dos Iniciantes, os Eventos e, um andar abaixo, a sala das cidades.' },
            { { 'Trainers', '#ffd27a' }, 'Leva à sala de treino, para treinar skills com armas de exercício.' },
            { { 'Bank System', '#ffd27a' }, 'O banco (NPC Rokyn).' },
        } },
        { 'p', 'O Gersao, no templo de Ventera, compra o loot pelo melhor preço. A promoção da vocação se compra com o comando !promotion.' },
        { 'h', 'Hunts TP' },
        { 'p', 'Na janela do Hunt Board, o Hunts TP leva direto até a hunt de qualquer monstro que tem teleport de hunt, sem passar pelas salas. É de graça, tem 30 segundos de espera entre um teleport e outro e só funciona fora de luta: numa área protegida ou sem o sinal de batalha, nunca com PZ. A janela de Tasks usa o mesmo teleport para a task livre e para as Linked Tasks.' },
        { 'h', 'Cidades' },
        { 'p', 'A sala das cidades, no prédio de teleports, tem teleports para Melrose, Cidade Real, Carlin, Basco, Namrah, Paw Port, Storvik, Torvena, Astier e Pinegarden, além do Castle. Nas cidades, o teleport "Voltar" leva de volta para Ventera.' },
        { 'links', { 'hunts', 'npcs' } },
    },
}
