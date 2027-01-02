-- The Store's sentences and names in Portuguese. The server's catalog stays in
-- English (the ids and the purchase use it); only what is drawn changes. A
-- sentence that is not here is shown as it came. Latin-1.
StoreText = {}

local LINES = {
    ['The most loved street dog of Brazil. Nobody knows where he came from, nobody knows how old he is, and everybody in the village swears he is theirs. He wags his tail at dragons, sleeps in front of the depot and will follow you to the end of the world for half a ham.'] = 'O vira-lata mais amado do Brasil. Ninguém sabe de onde veio nem quantos anos tem, e todo mundo da vila jura que é o dono. Abana o rabo para dragão, dorme na frente do depot e vai com você até o fim do mundo por meio presunto.',
    ['The strongest cat of the Americas walks through the flooded plains of the Pantanal without a sound. Cowboys left the saddle and the red blanket on a fence one night. In the morning the jaguar was wearing them, and nobody dared to ask for them back.'] = 'O felino mais forte das Américas anda pelo Pantanal sem fazer barulho. Uma noite os peões deixaram a sela e a manta vermelha na cerca. De manhã a onça estava vestida com elas, e ninguém teve coragem de pedir de volta.',
    ['They say she gallops from village to village on the nights from Thursday to Friday, with fire where her head should be. She has no eyes, yet she never misses a turn. Do not ask how she eats.'] = 'Dizem que ela galopa de vila em vila nas noites de quinta para sexta, com fogo no lugar da cabeça. Não tem olhos e nunca erra uma curva. Não pergunte como ela come.',
    ['Raised on the bread crumbs of a city square until the square became too small. It fears nothing, it moves for nobody, and it will never, ever let go of that piece of bread.'] = 'Criado com migalhas numa praça, até a praça ficar pequena. Não tem medo de nada, não sai da frente de ninguém e nunca vai soltar aquele pedaço de pão.',
    ['While the other caimans argued about who owns the river, this one bought a flowered shirt and a pair of sunglasses. He is never in a hurry, he is never late, and he looks better than you.'] = 'Enquanto os outros jacarés brigavam pelo rio, este comprou uma camisa florida e óculos escuros. Nunca tem pressa, nunca se atrasa e é mais estiloso que você.',
    ['only usable by purchasing character'] = 'só o personagem que comprou pode usar',
    ['can be used by all characters that have access to the house'] = 'qualquer personagem com acesso à casa pode usar',
    ['comes in a box which can only be unwrapped by purchasing character'] = 'vem numa caixa que só quem comprou pode abrir',
    ['will be sent to your Store inbox and can only be stored there and in depot box'] = 'vai para a sua Store inbox; só pode ficar lá ou no depot',
    ['can only be unwrapped in a house owned by the purchasing character'] = 'só abre numa casa do personagem que comprou',
    ['can only be purchased once'] = 'só dá para comprar uma vez',
    ['will be wrapped back and sent to inbox if the purchasing character is no longer the house owner'] = 'volta embalado para o inbox se quem comprou deixar de ser dono da casa',
    ['only buyable if fitting vocation and level of purchasing character'] = 'só compra quem tem a vocação e o level do item',
    ['provides character with a speed boost'] = 'deixa o personagem mais rápido',
    ['activated at purchase'] = 'ativa na hora da compra',
    ['cannot be purchased by characters with protection zone block or battle sign'] = 'não dá para comprar em combate nem com PZ travado',
    ['cannot be purchased if capacity is exceeded'] = 'não dá para comprar sem capacidade livre',
    ['can be used'] = 'pode ser usado',
    ['can be purchased with Mythos Coins'] = 'compra com Mythos Coins',
    ['maximum amount that can be owned by character: %s'] = 'máximo por personagem: %s',
    ['colours can be changed using the Outfit dialog'] = 'as cores mudam em Roupa e montaria',
    ['includes basic outfit and 2 addons which can be selected individually'] = 'vem a roupa e os 2 addons, que você liga separado',
    ['use it to open up some storage space'] = 'use para abrir um espaço de guardar itens',
    ['Sleep in a bed to restore soul, mana and hit points and to train your skills!'] = 'Durma na cama para recuperar alma, mana e vida e treinar as skills!',
    ['comes in 2 boxes which can only be unwrapped by purchasing character, put the 2 parts together to get a functional bed'] = 'vem em 2 caixas que só quem comprou pode abrir; junte as 2 partes para montar a cama',
    ['if not already occupied, it can be used by every Premium character that has access to the house'] = 'se estiver livre, qualquer personagem com acesso à casa pode usar',
    ['use it to sleep in it'] = 'use para dormir',
    ['added directly to the Record of Blessings'] = 'entra direto no seu registro de bênçãos',
    ['can be used to fill up potions by all characters that have access to the house'] = 'qualquer personagem com acesso à casa pode encher poções',
    ['potions created from this cask will be sent to your Store inbox and can only be stored there and in depot box'] = 'as poções vão para a sua Store inbox; só podem ficar lá ou no depot',
    ['potions created from this keg will be sent to your Store inbox and can only be stored there and in depot box'] = 'as poções vão para a sua Store inbox; só podem ficar lá ou no depot',
    ['saves capacity because it\'s constant weight equals only 250 potions'] = 'economiza capacidade: pesa sempre o mesmo que 250 poções',
    ['Restores your character\'s hit points.'] = 'Recupera a sua vida.',
    ['Refills your character\'s mana.'] = 'Recupera a sua mana.',
    ['Restores your character\'s hit points and mana.'] = 'Recupera a sua vida e a sua mana.',
    ['Reduces your character\'s chance to lose any items as well as the amount of your character\'s experience and skill loss upon death:'] = 'Ao morrer, você perde menos XP e menos skill, e tem menos chance de perder itens:',
    ['characters with a red or black skull will always lose all equipment upon death'] = 'quem tem caveira vermelha ou preta sempre perde todo o equipamento ao morrer',
    ['can only be used for hirelings of the purchasing character'] = 'só serve nos hirelings de quem comprou',
    ['bought once, all your hirelings can wear the dress'] = 'uma compra só: todos os seus hirelings podem usar a roupa',
    ['the purchased dress can be used by all hirelings, however, how many hirelings can wear this outfit at the same time depends on the number of dresses you own'] = 'serve em todos os seus hirelings, um de cada vez por roupa comprada',
    ['number that can be purchased depends on the amount of hirelings you own'] = 'a quantidade depende de quantos hirelings você tem',
    ['Use it to train your magic level on an exercise dummy!'] = 'Treina o seu magic level num exercise dummy!',
    ['trains twice as fast as the common one'] = 'treina 2 vezes mais rápido que a comum',
    -- the vocation packs of 2027-01-02
    ['Everything to start strong, 20% cheaper than buying each thing apart.'] = 'Tudo para começar forte, 20% mais barato que comprar cada coisa separada.',
    ['1 mount of your choice: use the voucher and pick any mount of the Store'] = '1 montaria à sua escolha: use o voucher e pegue qualquer montaria da Store',
    ['launch pack: for a limited time, later it leaves the Store'] = 'pacote de lançamento: por tempo limitado, depois sai da Loja',
    ['1 Ascension Scroll'] = '1 Pergaminho de Ascensão (sobe um item raro um grau)',
    ['1 Rarus Scroll'] = '1 Pergaminho Rarus (deixa um item normal raro)',
    ['everything goes to your Store inbox; the weapon and the voucher cannot be traded'] = 'tudo vai para a sua Store inbox; a arma e o voucher não podem ser trocados',
    ['10% more XP for 7 days, for this character; the days start now and add up'] = 'mais 10% de XP por 7 dias neste personagem; conta a partir da compra, e os dias somam',
    ['gives 15% more skill with each charge'] = 'dá 15% mais skill em cada carga',
    ['use it on an exercise dummy to train your magic level'] = 'use num exercise dummy para treinar o magic level',
    ['Place it in your house and fill up potions to restore your hit points!'] = 'Ponha na sua casa e encha poções de vida!',
    ['Place it in your house and fill up potions to refill your mana!'] = 'Ponha na sua casa e encha poções de mana!',
    ['Place it in your house and fill up potions to restore your hit points and mana!'] = 'Ponha na sua casa e encha poções de vida e mana!',
    ['Fill up potions to restore your hit points no matter where you are!'] = 'Encha poções de vida em qualquer lugar!',
    ['Fill up potions to refill your mana no matter where you are!'] = 'Encha poções de mana em qualquer lugar!',
    ['Fill up potions to restore your hit points and mana no matter where you are!'] = 'Encha poções de vida e mana em qualquer lugar!',
    ['added directly to Prey dialog'] = 'entra direto na janela Presas',
    ['Protects your character\'s regular blessings if you are unfortunate enough to die in a PvP fight. An Amulet of Loss is spent all the same.'] = 'Protege as suas bênçãos se você morrer num PvP. O Amulet of Loss é gasto do mesmo jeito.',
    ['Protects your character\'s regular blessings or an Amulet of Loss if you are unfortunate enough to die in a PvP fight.'] = 'Protege as suas bênçãos se você morrer num PvP. O Amulet of Loss é gasto do mesmo jeito.',
    ['does not work for characters with a red or black skull'] = 'não funciona com caveira vermelha ou preta',
    ['Use Prey Wildcards to reroll the bonus of an active prey, to lock your active prey or to select a prey of your choice.'] = 'Use para sortear de novo o bônus de uma presa, travar a presa ativa ou escolher a presa que quiser.',
    ['valid for all characters on this account'] = 'vale para todos os personagens da conta',
    ['use it to open'] = 'use para abrir',
    ['use it to open it'] = 'use para abrir',
    ['Purchase a boost that increases the experience points your character gains from hunting by 50%!'] = 'Mais 50% de XP nas suas hunts!',
    ['lasts for 1 hour hunting time'] = 'dura 1 hora de hunt, e começa na hora da compra',
    ['paused if stamina falls under 14 hours'] = 'pausa se a stamina cair abaixo de 14 horas',
    ['can be purchased up to 5 times between 2 server saves'] = 'até 5 compras por dia (entre um server save e outro)',
    ['price increases with every purchase'] = 'o preço sobe a cada compra',
    ['cannot be purchased if an XP boost is already active'] = 'não dá para comprar com um XP Boost ativo',
    -- the four of 2027-01-02, and why they cannot be bought now
    ['50% more experience for you and your whole party!'] = 'Mais 50% de XP para você e a party inteira!',
    ['goes to everyone online in your party'] = 'vale para todos da party que estão online',
    ['who already has an XP boost active is left out'] = 'quem já tem um XP Boost ativo fica de fora',
    ['each character can have it once a day'] = 'cada personagem recebe uma vez por dia',
    ['Gives back 1 hour of stamina.'] = 'Devolve 1 hora de stamina.',
    ['up to 42 hours'] = 'até 42 horas',
    ['once a day'] = 'uma vez por dia',
    ['one a day'] = 'uma por dia',
    ['Every kill counts twice in the Bestiary for 1 hour.'] = 'Cada monstro conta em dobro no Bestiary por 1 hora.',
    ['use it to start the hour'] = 'use para começar a hora',
    ['Ends the wait of one boss: fight it again right away.'] = 'Zera a espera de um boss: lute com ele de novo na hora.',
    ['use it and pick a boss you are waiting for'] = 'use e escolha o boss que está em espera',
    ['one a day, together with the Hunt Points one'] = 'uma por dia, contando a dos Hunt Points',
    ["the week's Hard and Insane stay locked"] = 'o Difícil e o Insano da semana não voltam',
    ['The product is currently not available for this character. See the buy button tooltip for details.'] = 'Este personagem não pode comprar agora. Passe o mouse no botão Comprar para ver por quê.',
    ['The product is not available for this character:'] = 'Este personagem não pode comprar agora:',
    ['You need to be in a party.'] = 'Você precisa estar numa party.',
    ['You already have an active XP boost.'] = 'Você já tem um XP Boost ativo.',
    ['You already had a party XP boost today.'] = 'Você já recebeu o XP Boost da party hoje.',
    ['Nobody else in your party can take the boost now.'] = 'Ninguém mais da party pode receber agora.',
    ['You already bought stamina today.'] = 'Você já comprou stamina hoje.',
    ['Your stamina is almost full: it takes the whole hour from 41 hours down.'] = 'Sua stamina está quase cheia: compre com 41 horas ou menos.',
    ["You can't buy XP Boost for today."] = 'Você já comprou os 5 XP Boosts de hoje.',
    ['Reduces the penalty of your character\'s most recent death.'] = 'Diminui o que você perdeu na última morte.',
    ['can only be used for the most recent death and only within 24 hours after this death'] = 'só vale para a última morte, até 24 horas depois',
    ['Tired of your current character name? Purchase a new one!'] = 'Cansou do nome do personagem? Troque!',
    ['relog required after purchase to finalise the name change'] = 'saia e entre de novo para o nome mudar',
    ['Turns your female character into a male one - or vice versa.'] = 'Troca o sexo do personagem.',
    ['you will keep all outfits you have purchased or earned in quest'] = 'você fica com todas as roupas que comprou ou ganhou',
    ['An endless pouch for your loot. Whatever it holds weighs nothing, so it never uses your capacity.'] = 'Uma bolsa sem fim para o loot. O que está nela não pesa nada.',
    ['quick loot and auto loot go straight into it, unless you picked another loot container'] = 'o loot rápido e o Auto Loot vão direto para ela, se você não escolheu outra bolsa',
    ['only loot goes in: you cannot drag items into it, but you can take them out'] = 'só entra loot: não dá para arrastar itens para dentro, mas dá para tirar',
    ['holds any item except other containers'] = 'guarda qualquer item, menos outras bolsas',
    ['always placed on the first position of your Store inbox'] = 'fica sempre no primeiro lugar da Store inbox',
    ['No matter where you are in Tibia, claim your daily reward on the spot!'] = 'Pegue a recompensa diária de onde você estiver!',
    ['added to your reward wall'] = 'entra na janela da recompensa diária',
    ['Assign as many of your unlocked Charms as you like and get a 25% discount whenever you are removing a Charm from a creature!'] = 'Use quantos charms liberados quiser, e pague 25% menos para tirar um charm de uma criatura!',
    ['Get an additional prey slot to activate additional prey!'] = 'Mais um espaço de presa, para ter mais uma presa ativa!',
    ['Permanently expand every weekly task cycle.'] = 'Aumenta para sempre as tasks da semana.',
    ['increases Kill Tasks from 6 to 9'] = 'tasks de matar: de 6 para 9',
    ['increases Delivery Tasks from 6 to 9'] = 'tasks de entrega: de 6 para 9',
    ['Changes either a stack of 100 gold pieces into 1 platinum coin, or a stack of 100 platinum coins into 1 crystal coin!'] = 'Troca 100 gold coins por 1 platinum coin, ou 100 platinum coins por 1 crystal coin!',
    ['use it on a stack of 100 to change it to the superior currency'] = 'use numa pilha de 100 para trocar pela moeda maior',
    ['Changes automatically either a stack of 100 gold pieces into 1 platinum coin, or a stack of 100 platinum coins into 1 crystal coin!'] = 'Troca sozinho 100 gold coins por 1 platinum coin, ou 100 platinum coins por 1 crystal coin!',
    ['use it to activate or deactivate the automatic conversion'] = 'use para ligar ou desligar a troca automática',
    ['converts all stacks of 100 gold or platinum in the inventory whenever it is activated'] = 'ligado, troca todas as pilhas de 100 da sua mochila',
    ['deactivated upon purchase'] = 'vem desligado',
    ['Teleports you instantly to your home temple.'] = 'Leva você na hora para o templo da sua cidade.',
    ['use it to teleport you to your home temple'] = 'use para ir ao templo da sua cidade',
    ['does not work in no-logout zones or close to a character\'s home temple'] = 'não funciona perto do templo nem onde não dá para sair do jogo',
    ['Mythos VIP for your whole account. Every coin helps pay for the server.'] = 'Mythos VIP para a conta toda. Cada coin ajuda a pagar o servidor.',
    ['- +10% experience'] = '- +10% de XP',
    ['- +10% loot'] = '- +10% de loot',
    ['- +10% skill and magic level training'] = '- +10% no treino de skill e magic level',
    ['- +10% Hunt Points and one more free change of the daily task'] = '- +10% de Hunt Points e mais uma troca grátis da task livre',
    ['- +10% chance of rare monsters (Pale, Ashen, Obsidian, Lord of Death)'] = '- +10% de chance de monstro raro (Pale, Ashen, Obsidian, Lord of Death)',
    ['- 30% off blessings (!bless)'] = '- 30% de desconto nas bênçãos (!bless)',
    ['- the VIP mount: Capybara (while the VIP lasts)'] = '- a montaria VIP: Capivara (enquanto o VIP durar)',
    ['- a VIP mark when someone looks at you'] = '- a marca VIP quando alguém olha para você',
    ['days add up: buying again extends the end date. Type !vip in game to see it.'] = 'os dias somam: comprar de novo aumenta o prazo. Digite !vip para ver.',
    ['225 coins a month: 10% off'] = '225 coins por mês: 10% de desconto',
    ['213 coins a month: 15% off'] = '213 coins por mês: 15% de desconto',
    ['200 coins a month: 20% off'] = '200 coins por mês: 20% de desconto',
    ['Rolls a new rarity on a weapon or armor you carry.'] = 'Sorteia uma raridade nova numa arma ou armadura sua.',
    ['Turns a normal weapon or piece of equipment into a rare one.'] = 'Transforma um item normal em item raro.',
    ['on an item that is already rare it rolls everything again, for better or worse'] = 'num item que já é raro, sorteia tudo de novo: pode vir melhor ou pior',
    ['Raises an item that is already rare by one grade: Communis, Rarus, Praeclarus, Legendarius.'] = 'Sobe um grau de um item que já é raro: Communis, Rarus, Praeclarus, Legendarius.',
    ['it does not work on a normal item: use a Rarity Scroll on it first'] = 'não funciona em item normal: use antes um Pergaminho de Raridade nele',
    ['Turns an item that has no rarity into a Rarus one, always.'] = 'Transforma um item sem raridade em Rarus, sempre.',
    ['the grade is always Rarus; its bonuses are rolled, one or two of them'] = 'o grau é sempre Rarus; os bônus são sorteados, um ou dois',
    ['it does not work on an item that is already rare'] = 'não funciona em item que já é raro',
    ['it does not work on a normal item: use a Rarus Scroll on it first'] = 'não funciona em item normal: use antes um Pergaminho Rarus nele',
    ['use it on the weapon or armor'] = 'use na arma ou armadura',
    ['12% cheaper than ten packs of 500'] = '12% mais barato que dez pacotes de 500',
    ['about 7% cheaper than three packs of 500'] = 'cerca de 7% mais barato que três pacotes de 500',
    ['a reroll rolls the whole item again: how many bonuses, which ones and their values'] = 'a Roleta sorteia o item de novo: quantos bônus, quais e os valores',
    ['added to this character at once'] = 'entra na hora neste personagem',
    ['also earned by killing Pale, Ashen, Obsidian and Lord of Death monsters'] = 'também vem de matar monstros Pale, Ashen, Obsidian e Lord of Death',
    ['Swaps the three relics a task offers you for three others.'] = 'Troca as três relíquias que a task oferece por outras três.',
    ['used on the card of the relics, up to 3 times on each offer'] = 'use no cartão das relíquias, até 3 vezes em cada escolha',
    ['also earned in the Season and by the time online'] = 'também vem da Temporada e do tempo online',
    ['costs grow with the item\'s grade and level (Mythicus reroll: 700)'] = 'o custo sobe com o grau e o level do item (girar um Mythicus: 700)',
    ['it stops at Legendarius: Mythicus only comes from monsters and the Golden Chest'] = 'para no Legendarius',
    ['it stops at Legendarius'] = 'para no Legendarius',
    ['grade chances: Communis 40%, Rarus 32%, Praeclarus 18%, Legendarius 10%'] = 'chances: Communis 40%, Rarus 32%, Praeclarus 18%, Legendarius 10%',
    ['also works on an item that already has a rarity'] = 'também funciona num item que já tem raridade',
    ['Raises the rarity of an item one grade: Communis, Rarus, Praeclarus, Legendarius.'] = 'Sobe a raridade do item em um grau: Communis, Rarus, Praeclarus, Legendarius.',
    ['use it on an item with rarity that you carry'] = 'use num item com raridade que está com você',
    ['adds one new bonus, rolled at the new grade; the bonuses it has stay the same'] = 'ganha um bônus novo, do grau novo; os que ele já tem ficam iguais',
    ['the item needs a rarity first (a drop or a Rarity Scroll)'] = 'o item já precisa ter raridade (de um drop ou do Pergaminho de Raridade)',
    ['Opens into one Soul War item: a soul weapon, a piece of soul armor, legs or boots, or the Soulbastion.'] = 'Abre em um item da Soul War: arma, armadura, calça ou bota soul, ou o Soulbastion.',
    ['Opens into a random weapon, armor or shield that is already Mythicus, the highest rarity.'] = 'Abre em uma arma, armadura ou escudo que já vem Mythicus, a maior raridade.',
    ['the item comes from the equipment the monsters of this server drop'] = 'o item sai dos equipamentos que os monstros daqui dropam',
    -- the key of the cases (the server's catalog/coin_chests.lua)
    ['Opens any of the ten cases. The cases come from monsters: the stronger and the rarer the monster, the better the chance.'] = 'Abre qualquer uma das dez caixas. As caixas caem dos monstros: quanto mais forte e mais raro o monstro, maior a chance.',
    ['use the case, with the key on you'] = 'use a caixa, com a chave na mochila ou na Store inbox',
    ['One prize per case:'] = 'Um prêmio por caixa:',
    ["A piece of the case's kind, for your vocation and level; if your vocation uses none, of another vocation."] = 'Uma peça do tipo da caixa, para a sua vocação e o seu level; se a sua vocação não usa, vem de outra vocação.',
    ['goes to your Store inbox; you can move it to your backpack'] = 'vai para a sua Store inbox; dá para passar para a mochila',
    ['it cannot be traded'] = 'não dá para trocar com outros jogadores',
    ['goes to your Store inbox'] = 'vai para a sua Store inbox',
    ['paid in gold, from your backpack and your bank; the price changes once a day, with the gold players have'] = 'paga com gold, da mochila e do banco; o preço muda uma vez por dia, conforme o gold dos jogadores',
    ['it can be traded'] = 'dá para trocar com outros jogadores',
    ['One of these:'] = 'Vem um destes:',
}

local NAMES = {
    ['Cases'] = 'Caixas',
    ['Mythos Key'] = 'Chave Mythos',
    ['Wand Case'] = 'Caixa de Wands',
    ['Weapon Case'] = 'Caixa de Armas',
    ['Distance Case'] = 'Caixa de Distance',
    ['Armor Case'] = 'Caixa de Armaduras',
    ['Helmet Case'] = 'Caixa de Helmets',
    ['Legs Case'] = 'Caixa de Legs',
    ['Boots Case'] = 'Caixa de Botas',
    ['Shield Case'] = 'Caixa de Escudos',
    ['Mount Case'] = 'Caixa de Montarias',
    ['Utility Case'] = 'Caixa de Utilidades',
    ['Home'] = 'Início',
    ['Consumables'] = 'Consumíveis',
    ['Cosmetics'] = 'Visual',
    ['Houses'] = 'Casa',
    ['Boosts'] = 'Boosts',
    ['Party XP Boost'] = 'XP Boost da party',
    ['Stamina +1 hour'] = 'Stamina +1 hora',
    ['Bestiary Betterment'] = 'Bestiary em dobro',
    ['Boss Reset'] = 'Zerar boss',
    ['Extras'] = 'Extras',
    ['Tournament'] = 'Torneio',
    ['Rarity'] = 'Raridade',
    ['Blessings'] = 'Bênçãos',
    ['All Regular Blessings'] = 'Todas as bênçãos comuns',
    ['Prey Wildcard'] = 'Carta de presa',
    ['Relic Reroll'] = 'Reroll de relíquia',
    ['Prey Wildcards'] = 'Cartas de presa',
    ['Casks'] = 'Barris para a casa',
    ['Kegs'] = 'Barris de levar',
    ['Exercise Weapons'] = 'Armas de treino',
    ['Potions'] = 'Poções',
    ['Runes'] = 'Runas',
    ['Mounts'] = 'Montarias',
    ['Outfits'] = 'Roupas',
    ['Extra Services'] = 'Nome e sexo',
    ['Useful Things'] = 'Itens úteis',
    ['Beds'] = 'Camas',
    ['Decorations'] = 'Decoração',
    ['Furniture'] = 'Móveis',
    ['Hireling Dresses'] = 'Roupas de hireling',
    ['Hirelings'] = 'Hirelings',
    ['Upgrades'] = 'Melhorias',
    ['Exclusive Offers'] = 'Ofertas exclusivas',
    ['Tickets'] = 'Ingressos',
    ['Rarity Scroll'] = 'Pergaminho de Raridade',
    ['Launch Packs'] = 'Pacotes de lançamento',
    ['Sorcerer Launch Pack'] = 'Pacote de lançamento Sorcerer',
    ['Druid Launch Pack'] = 'Pacote de lançamento Druid',
    ['Paladin Launch Pack'] = 'Pacote de lançamento Paladin',
    ['Monk Launch Pack'] = 'Pacote de lançamento Monk',
    ['Knight Launch Pack (Sword)'] = 'Pacote de lançamento Knight (Sword)',
    ['Knight Launch Pack (Axe)'] = 'Pacote de lançamento Knight (Axe)',
    ['Knight Launch Pack (Club)'] = 'Pacote de lançamento Knight (Club)',
    ['Rarus Scroll'] = 'Pergaminho Rarus',
    ['Ascension Scroll'] = 'Pergaminho de Ascensão',
    ['Character Name Change'] = 'Trocar de nome',
    ['Character Sex Change'] = 'Trocar de sexo',
    ['Permanent Prey Slot'] = 'Espaço de presa permanente',
    ['Permanent Weekly Task Expansion'] = 'Mais tasks por semana',
    ['Instant Reward Access'] = 'Recompensa diária onde estiver',
    ['Charm Expansion'] = 'Expansão de charms',
    ['Mythos VIP 1 month'] = 'Mythos VIP 1 mês',
    ['Mythos VIP 3 months'] = 'Mythos VIP 3 meses',
    ['Mythos VIP 6 months'] = 'Mythos VIP 6 meses',
    ['Mythos VIP 12 months'] = 'Mythos VIP 12 meses',
    ['Caramel Mutt'] = 'Caramelo',
    ['Pantanal Jaguar'] = 'Onça-pintada',
    ['Headless Mule'] = 'Mula sem Cabeça',
    ['Giant City Pigeon'] = 'Pombo Gigante',
    ['Cool Caiman'] = 'Jacaré Estiloso',
}

local SKILLS = {
    ['axe fighting skill'] = 'luta com machado',
    ['distance fighting skill'] = 'luta à distância',
    ['club fighting skill'] = 'luta com clava',
    ['sword fighting skill'] = 'luta com espada',
    ['shielding skill'] = 'defesa',
    ['fist skill'] = 'luta com punhos',
}

-- a chest's prizes, as its list writes them
local PRIZES = {
    { '^Exercise weapon %(500 charges%)$', function() return 'Arma de treino (500 usos)' end },
    { '^(%d+) exercise weapons %(500 charges%)$', function(n) return n .. ' armas de treino (500 usos)' end },
    { '^Lasting exercise weapon %(14,400 charges%)$', function() return 'Arma de treino lasting (14.400 usos)' end },
    { '^XP potion %(%+50%%, 1 hour%)$', function() return 'Poção de XP (+50%, 1 hora)' end },
    { '^(%d+) XP potions %(%+50%%, 1 hour%)$', function(n) return n .. ' poções de XP (+50%, 1 hora)' end },
    { '^(%d+) Prey Wildcards$', function(n) return n .. ' cartas de presa' end },
    { '^(%a+) piece$', function(grade) return 'Peça ' .. grade end },
    { '^(%d+) days of Mythos VIP$', function(n) return n .. ' dias de Mythos VIP' end },
    { '^A Store mount you do not have$', function() return 'Uma montaria da loja que você não tem' end },
    { '^Ascension Scroll$', function() return 'Pergaminho de Ascensão' end },
    { '^Rarity Scroll$', function() return 'Pergaminho de Raridade' end },
}

local PATTERNS = {
    { '^%- ([%d%.]+)%% (.+)$', function(chance, prize)
        for _, entry in ipairs(PRIZES) do
            local a, b = prize:match(entry[1])
            if a then
                prize = entry[2](a, b)
                break
            end
        end
        return '- ' .. chance:gsub('%.', ',') .. '% ' .. prize
    end },
    -- the cases of equipment, one after the other
    { '^(%a+ Case, .+)$', function(list)
        return (list:gsub('[^,]+', function(name)
            local space, case = name:match('^(%s*)(.+)$')
            return space .. (NAMES[case] or case)
        end))
    end },
    { '^(%a+ Case)$', function(name) return NAMES[name] end },
    { '^Strength of the piece, for your level: (.+)$', function(bands)
        return 'Força da peça, para o seu level: ' .. bands:gsub('basic', 'básico'):gsub('good', 'bom'):gsub('strong', 'forte'):gsub('top', 'topo')
    end },
    { '^Lasting Exercise (%a+) with (%d+) charges: trains twice as fast and gives 15%% more skill$', function(piece, n)
        return string.format('Lasting Exercise %s de %s usos: treina 2 vezes mais rápido e dá 15%% mais skill', piece, StoreText.number(n))
    end },
    { '^This pack is for the (%a+)%.$', function(vocation) return 'Este pacote é do ' .. vocation .. '.' end },
    { '^usable (%d+) times a piece$', function(n) return StoreText.number(n) .. ' usos cada' end },
    { '^maximum amount that can be owned by character: (%d+)$', function(n) return 'máximo por personagem: ' .. n end },
    { '^%- (%d) blessing = ([%d%.]+)%% less Skill / XP loss, (%d+)%% equipment protection$', function(n, less, gear)
        return string.format('- %s %s: perde %d%% menos skill e XP, %s%% de proteção dos itens', n, n == '1' and 'bênção' or 'bênçãos', tonumber(less), gear)
    end },
    { '^Use it to train your (.+) on an exercise dummy!$', function(name) return SKILLS[name] and 'Treina ' .. SKILLS[name] .. ' num exercise dummy!' end },
    { '^use it on an exercise dummy to train your (.+)$', function(name) return SKILLS[name] and 'use num exercise dummy para treinar ' .. SKILLS[name] end },
}

local function portuguese()
    local locales = modules.client_locales
    local locale = locales and locales.getCurrentLocale and locales.getCurrentLocale()
    return locale and locale.name == 'pt'
end

-- 1300 as "1.300" (Portuguese) or "1,300"
function StoreText.number(value)
    local text = tostring(value)
    if not text:match('^%d+$') then
        return text
    end
    return (text:reverse():gsub('(%d%d%d)', '%1' .. (portuguese() and '.' or ',')):reverse():gsub('^[.,]', ''))
end

-- a text the Portuguese store would show in English
function StoreText.isEnglish(text)
    return portuguese() and StoreText.line(text) == (text:gsub('%s+', ' '))
end

function StoreText.line(text)
    if type(text) ~= 'string' or not portuguese() then
        return text
    end
    -- (a bullet of the description comes as "-" and two spaces)
    text = text:gsub('%s+', ' ')
    if LINES[text] then
        return LINES[text]
    end
    for _, entry in ipairs(PATTERNS) do
        local a, b, c = text:match(entry[1])
        if a then
            return entry[2](a, b, c) or text
        end
    end
    return text
end

function StoreText.name(text)
    if type(text) ~= 'string' then
        return text
    end
    local outfit = text:match('^Full (.+) Outfit$')
    local known = portuguese() and (NAMES[text] or outfit and 'Roupa ' .. outfit .. ' completa') or text
    -- "1500 Rarity XP" as the numbers of every window
    return (known:gsub('^%d%d%d%d+', StoreText.number))
end
