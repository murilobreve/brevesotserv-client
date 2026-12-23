-- What the NPCs of our map say first (greetings, goodbyes, the shop's
-- sentences) in Portuguese: only what is drawn changes. |P| is the player's
-- name; the words in braces are what the NPC answers to, so they stay. A
-- sentence that is not here is shown as it came. Latin-1.
local SPEECH = {
    ['Hello |P|. Well, you can do a {quest}, it is my {mission}...'] = 'Olá, |P|. Você pode fazer uma {quest}: é a minha {mission}...',
    ['Hello |P|. After years of research I found a way to reach the {galaxy}.'] = 'Olá, |P|. Depois de anos de pesquisa achei um jeito de chegar à {galaxy}.',
    ['Welcome to Archery\'s shop!'] = 'Bem-vindo à loja de arcos e flechas!',
    ['Ashari Lillithy, so we meet again! What brings you here this time, {create}, {improve} or {transform}?'] = 'Ashari Lillithy, nos vemos de novo! O que vai ser desta vez: {create} (criar), {improve} (melhorar) ou {transform} (transformar)?',
    ['Be mourned, |P|, pilgrim in flesh. If you are looking for potions, seek no further.'] = 'Salve, |P|, peregrino de carne. Se procura poções, achou o lugar certo.',
    ['Hello there, mate. Here for a {trade}? My stock\'s just been refilled.'] = 'Olá! Veio comprar? Diga {trade}: o estoque acabou de chegar.',
    ['Hello |P|. I sell food and backpacks, just ask for a {trade}. I also repair {soft boots}.'] = 'Olá, |P|. Vendo comida e mochilas: diga {trade}. Também conserto {soft boots}.',
    ['Greetings |P|. Can you help me? If you help me, I will reward you with beautiful addons! Say {addons} or {help} if you do not know what to do.'] = 'Saudações, |P|. Pode me ajudar? Em troca eu dou addons lindos! Diga {addons}, ou {help} se não souber o que fazer.',
    ['Hello |P|. You are probably here for the third {mission} of the Trox Quest.'] = 'Olá, |P|. Você deve ter vindo pela terceira {mission} da Trox Quest.',
    ['Howdy |P|. I\'m a farmer and cook, maybe I can interest you in a {trade} with food? You can also ask me for general {hints} about the game.'] = 'Opa, |P|. Sou fazendeiro e cozinheiro. Quer comida? Diga {trade}. Também dou {hints} (dicas) sobre o jogo.',
    ['Hello, my friend |P|! Welcome to the {bank}! What can we do for you?'] = 'Olá, |P|! Bem-vindo ao {bank} (banco)! O que vai ser?',
    ['Welcome to the magic emporium, child. Ask me for a trade if you need {runes}, {wands}, or spellbooks.'] = 'Bem-vindo ao empório mágico. Diga trade se precisar de {runes} (runas), {wands} (varinhas) ou livros de magia.',
    ['Hello |P|. I buy swords, clubs, axes, helmets, boots, legs, shields and armors. I can also sell you a {mount}.'] = 'Olá, |P|. Compro espadas, clavas, machados, capacetes, botas, calças, escudos e armaduras. Também vendo uma {mount} (montaria).',
    ['I am still on the good side of the force, but you know I will turn evil, so evil that I will kill Lord Voldemort to be the most evil one on the server. Anyway, you are probably here for a {task}...'] = 'Ainda estou do lado bom da força, mas um dia viro o mais malvado do servidor. Enfim, você deve ter vindo por uma {task}...',
    ['I welcome thee, |P|! I suppose you are looking for a trade in fine weapons!'] = 'Seja bem-vindo, |P|! Imagino que procure boas armas!',
    ['Welcome to Kroox Quality Armor, |P|! Wanna take a look, ask me for a trade.'] = 'Bem-vindo às armaduras do Kroox, |P|! Para ver tudo, diga trade.',
    ['Hello, |P|! Many come to me hoping to finish off the {demon} {oak}.'] = 'Olá, |P|! Muitos vêm até mim querendo derrubar o {demon} {oak}.',
    ['Oh, please come in, |P|. What do you need?'] = 'Entre, |P|. Do que você precisa?',
    ['Hello |P|. Let us start the sixth {mission} of the Trox Quest.'] = 'Olá, |P|. Vamos começar a sexta {mission} da Trox Quest.',
    ['KAME-HAMEEEEEE.. No, wait... wrong one hehe. Anyway, hello to you who has {time} and comes looking for missions.'] = 'KAME-HAMEEEEEE... não, pera, errei hehe. Olá para você que tem {time} (tempo) e procura missões.',
    ['Hi there |P|, and welcome to the {magic} store.'] = 'Olá, |P|, bem-vindo à loja de {magic} (magia).',
    ['AHAHAAAHA! You may be Santa Claus but I am Bozo AHAHAHA, maybe I have a {quest} for you, wretch!'] = 'AHAHAAAHA! Você pode ser o Papai Noel, mas eu sou o Bozo AHAHAHA! Talvez eu tenha uma {quest} para você!',
    ['Welcome, |P|. I sell every material the imbuing shrines ask for, and imbuement scrolls ready to use on your gear. Hunting them is cheaper, but if you are in a hurry, ask for a {trade}.'] = 'Bem-vindo, |P|. Vendo todo material dos altares de imbuement e pergaminhos prontos para usar no equipamento. Caçar sai mais barato, mas se tiver pressa, diga {trade}.',
    -- (the server says a long greeting in two parts)
    ['Hey, |P|! I buy all the loot the other NPCs buy, at the best price. I also sell knight and monk weapons, bows, crossbows, ammunition, backpacks and potions.'] = 'Opa, |P|! Compro todo o loot que os outros NPCs compram, pelo melhor preço. Vendo armas de knight e monk, arcos, bestas, munição, mochilas e poções.',
    ['Just ask for a {trade}: your rarity items show up next to it, in their own list, so none is sold by accident.'] = 'Diga {trade}: seus itens de raridade aparecem ao lado, numa lista só deles, para nenhum ser vendido sem querer.',
    ['Hey, |P|! I buy all the loot the other NPCs buy, at the best price. I also sell knight and monk weapons, bows, crossbows, ammunition, backpacks and potions. Just ask for a {trade}: your rarity items show up next to it, in their own list, so none is sold by accident.'] = 'Opa, |P|! Compro todo o loot que os outros NPCs compram, pelo melhor preço. Vendo armas de knight e monk, arcos, bestas, munição, mochilas e poções. Diga {trade}: seus itens de raridade aparecem ao lado, numa lista só deles, para nenhum ser vendido sem querer.',
    ['Hello |P|. I repair {firewalker} {boots}.'] = 'Olá, |P|. Eu conserto {firewalker} {boots}.',
    ['Hail, my friend. I bring challenges to those who seek my {permission}.'] = 'Salve! Trago desafios para quem busca a minha {permission} (permissão).',
    ['Dear |P|. Surely you want my permission to take the pirate hat, right? Well, I have a {mission}.'] = 'Caro |P|, você quer a minha permissão para usar o chapéu de pirata, certo? Então, eu tenho uma {mission}.',
    ['Dear |P|. Surely you want my permission to take the Winged Helmet, right? Well, I have a {mission}.'] = 'Caro |P|, você quer a minha permissão para usar o Winged Helmet, certo? Então, eu tenho uma {mission}.',
    ['Be greeted, human |P|. How can a humble djinn be of service? Say {job} to see what I have to offer you.'] = 'Saudações, humano |P|. Como um humilde djinn pode ajudar? Diga {job} para ver o que eu ofereço.',
    ['Hello, stranger. If you are a new player, I can {help} you learn the basics of the server.'] = 'Olá! Se você é novo por aqui, eu ensino o básico do servidor: diga {help}.',
    ['Hello, my loyal |P|. Say {mission}.'] = 'Olá, meu leal |P|. Diga {mission}.',
    ['Hello |P|. I have a {mission} for you.'] = 'Olá, |P|. Tenho uma {mission} para você.',
    ['Hello |P|. I trade 10 giant spider silks for 1 {spool} of yarn.'] = 'Olá, |P|. Troco 10 giant spider silks por 1 {spool} of yarn.',
    ['Welcome to my little garden, adventurer |P|!'] = 'Bem-vindo ao meu jardinzinho, |P|!',
    ['What brings you here, knight? I need help to restore my {armor}...'] = 'O que traz você aqui? Preciso de ajuda para restaurar a minha {armor} (armadura)...',
    ['Well... |P|, I run some games of chance, in case you want to {bet}.'] = 'Bom... |P|, eu cuido de uns jogos de sorte. Se quiser apostar, diga {bet}.',
    ['Aaa |P|, you wretch. I sell some items and buy almost everything those disgusting students drop, say {trade}. I can also offer you a {mission}...'] = 'Aaa, |P|. Vendo alguns itens e compro quase tudo que aqueles alunos nojentos deixam: diga {trade}. Também posso oferecer uma {mission}...',
    ['Hello |P|. Strangers looking for a journey are always welcome, I may have {something} for you.'] = 'Olá, |P|. Quem procura uma jornada é sempre bem-vindo: talvez eu tenha {something} (algo) para você.',
    ['Your journey reaches its last mission! Become a {Brave} Warrior now...'] = 'A sua jornada chegou à última missão! Torne-se um {Brave} Warrior...',
    ['Hmm... welcome, {adventurer}!'] = 'Hmm... bem-vindo, {adventurer}!',
    ['Hello |P|! Say {task} to take a new mission, then {report} when it is done. Say {list} to see every mission, {monsters} to learn which creatures count for your current one, and {reward} to travel to the reward room.'] = 'Olá, |P|! Diga {task} para pegar uma missão e {report} quando terminar. {list} mostra todas, {monsters} diz quais criaturas valem para a sua, e {reward} leva até a sala de prêmios.',
    ['Hello, stranger... I like to guide adventurers, and I can use my magic to take you to the {temple}.'] = 'Olá... Eu gosto de guiar aventureiros, e a minha magia leva você ao {temple} (templo).',
    ['Hello |P|. {Szuszkin} probably sent you here.'] = 'Olá, |P|. O {Szuszkin} deve ter mandado você aqui.',
    ['Greetings, |P|.'] = 'Saudações, |P|.',
    ['General goods and paperware for sale!'] = 'Artigos gerais e papelaria!',
    ['Bread, cheese, ham and meat! All fresh!'] = 'Pão, queijo, presunto e carne! Tudo fresco!',
    ['Need food? I have plenty for sale!'] = 'Quer comida? Tenho bastante!',
    ['Buying many types of food and ingredients, too!'] = 'Também compro vários tipos de comida e ingredientes!',
    ['Buying fresh dead rats!'] = 'Compro ratos mortos fresquinhos!',
    ['Imbuement materials! No hunting needed, just a heavy purse. Say {trade}.'] = 'Materiais de imbuement! Sem caçar, só com a bolsa cheia. Diga {trade}.',
    ['Vampire teeth, demon horns, wyrm scales... every material, for a price.'] = 'Dentes de vampiro, chifres de demon, escamas de wyrm... tudo tem seu preço.',
    ['Imbuement scrolls ready to use: no shrine, no chance to fail. Say {trade}.'] = 'Pergaminhos de imbuement prontos: sem altar, sem chance de falhar. Diga {trade}.',
    ['May your gear shine.'] = 'Que o seu equipamento brilhe.',
    ['Yeah, bye.'] = 'Falou.',
    ['Everything an adventurer needs!'] = 'Tudo que um aventureiro precisa!',
    ['A rope is the adventurer\'s best friend!'] = 'A corda é a melhor amiga do aventureiro!',
    ['Fresh meat! Durable provisions! Ropes and shovels!'] = 'Carne fresca! Mantimentos! Cordas e pás!',
    ['Don\'t forget to always have a rope with you! Buy one here, only the best quality!'] = 'Tenha sempre uma corda com você! Compre aqui, da melhor qualidade!',
    ['Come in, young mages! Purchase the latest in runes and wands!'] = 'Entrem, jovens magos! As novidades em runas e varinhas!',
    ['Perhaps I need to bake them hotter? Or was it longer?'] = 'Será que preciso assar mais quente? Ou por mais tempo?',
    ['Offering all sorts of magic equipment!'] = 'Todo tipo de equipamento mágico!',
    ['Now where did Alaistar put the wood for the new wands?'] = 'Onde será que o Alaistar pôs a madeira das varinhas novas?',
    ['Hmmm.. Maybe those crushed gems caused the strange side effect?'] = 'Hmm... Será que as gemas moídas causaram aquele efeito estranho?',
    ['Wands and rods, the true magician\'s weapons of choice!'] = 'Varinhas e bastões, as armas do verdadeiro mago!',
    ['Take care, child.'] = 'Cuide-se, criança.',
    ['Ah, the impetuosity of youth.'] = 'Ah, a pressa da juventude.',
    ['Good hunting!'] = 'Boa caçada!',
    ['Come into my tavern and share some stories!'] = 'Entre na minha taverna e conte umas histórias!',
    ['Selling all sorts of magic equipment. Come and have a look'] = 'Vendo todo tipo de equipamento mágico. Venha ver',
    ['See you, |P|.'] = 'Até logo, |P|.',
    ['Farewell, human.'] = 'Adeus, humano.',
    ['At your service, just browse through my wares.'] = 'Às ordens. Veja o que tenho.',
    ['Check out my good and sturdy weapons!'] = 'Venha ver minhas armas, boas e fortes!',
    ['Hello! I buy and sell here. Say {trade}, or click the bag, and I show you everything.'] = 'Olá! Eu compro e vendo. Diga {trade}, ou clique no saquinho, e eu mostro tudo.',
    ['Feeling like a bit of treasure-seeking? Buy a shovel or a pick and investigate likely-looking stone piles and cracks!'] = 'Quer caçar um tesouro? Compre uma pá ou picareta e procure nas pedras e rachaduras!',
    ['Don\'t complain to ME when you fell down a hole without a rope to get you out! You can buy one here now!'] = 'Depois não reclame COMIGO se cair num buraco sem corda! Compre uma aqui!',
    ['And godspeed, too.'] = 'E boa viagem.',
    ['Hmm, hmm, now which ingredients do I need...'] = 'Hmm, de quais ingredientes eu preciso...',
    ['Argh, if I only had a pan!'] = 'Ah, se eu tivesse uma panela!',
    ['Add one fresh dead rat and stir it well... '] = 'Junte um rato fresco e mexa bem...',
    ['HOW RUDE!'] = 'QUE FALTA DE EDUCAÇÃO!',
    ['Good bye, |P|.'] = 'Até mais, |P|.',
    ['Good bye.'] = 'Até mais.',
    ['Good bye!'] = 'Até mais!',
    ['Bye.'] = 'Tchau.',
    ['Bye!'] = 'Tchau!',
    ['Please come back from time to time.'] = 'Volte sempre.',
    ['Have fun!'] = 'Divirta-se!',
    ['May enlightenment be your path, |P|.'] = 'Que a luz guie o seu caminho, |P|.',
    ['Sure.'] = 'Claro. Escolha à direita.',
    ['Of course, just browse through my wares.'] = 'Claro, escolha à vontade.',
    ['Take a look. The sell tab only shows the items you carry.'] = 'Dê uma olhada. Na aba Vender está o que você carrega.',
    ['I don\'t know that word. Say {trade} and I show you what I buy and sell.'] = 'Não conheço essa palavra. Diga {trade} e eu mostro o que compro e vendo.',
    ['I don\'t know that word. Try one of the coloured words I said.'] = 'Não conheço essa palavra. Tente uma das palavras coloridas que eu disse.',
    ['I buy all your loot! Say {trade} to me.'] = 'Compro todo o seu loot! Clique em mim.',
    ['Knight weapons, bows, crossbows, every kind of ammunition and backpacks.'] = 'Armas de knight, bows, crossbows, munição de todo tipo e mochilas.',
    ['Potions brewed by the leading alchemists of the land!'] = 'Potions feitas pelos melhores alquimistas da terra!',
    ['Expensive, I know. The monsters drop them for free.'] = 'É caro, eu sei. Os monstros deixam de graça.',
    ['Thank you, come back whenever you\'re in need of something else.'] = 'Obrigado, volte quando precisar de mais alguma coisa.',
    ['You don\'t have enough money.'] = 'Você não tem gold suficiente.',
    ['You don\'t have so many.'] = 'Você não tem tantos.',
    ['You do not have this object.'] = 'Você não tem esse item.',
    ['There is not enought room.'] = 'Não há espaço na mochila.',
    ['You do not have enough capacity for all items.'] = 'A sua capacidade não aguenta tudo isso.',
    ['Then not.'] = 'Então não.',
    ['Sorry, I\'m not offering anything.'] = 'Não estou vendendo nada.',
    ['|P|, I am already talking to you.'] = '|P|, já estou falando com você.',
    -- the bank (Rokyn)
    ['We can change money for you. You can also access your bank account: {balance}, {deposit}, {withdraw} and {transfer} gold to another character.'] = 'Aqui você pode ver o {saldo}, {depositar}, {sacar}, {transferir} gold para outro personagem ou {trocar} moedas.',
    ['Who would you like to transfer the gold to?'] = 'Para quem você quer transferir?',
    ['Fill in a receiver that is not yourself.'] = 'Escolha outro personagem, não você.',
    ['This player does not exist.'] = 'Esse personagem não existe.',
    ['Please tell me the amount of gold you would like to transfer.'] = 'Quanto gold você quer transferir?',
    ['There is not enough gold on your account.'] = 'Você não tem tudo isso no banco.',
    ['This transfer could not be made.'] = 'Não deu para fazer essa transferência.',
    ['Alright, is there something else I can do for you?'] = 'Certo. Mais alguma coisa?',
    ['You don\'t have any gold with you.'] = 'Você não está carregando gold.',
    ['You are joking, aren\'t you??'] = 'Zero? Está brincando comigo?',
    ['You do not have enough gold.'] = 'Você não tem tudo isso com você.',
    ['Please tell me how much gold it is you would like to deposit.'] = 'Quanto gold você quer depositar?',
    ['I am inconsolable, but it seems you have lost your gold. I hope you get it back.'] = 'Parece que você já não tem esse gold.',
    ['As you wish. Is there something else I can do for you?'] = 'Como quiser. Mais alguma coisa?',
    ['Sure, you want nothing you get nothing!'] = 'Zero? Então está feito!',
    ['You don\'t have any money on your bank account.'] = 'Você não tem gold no banco.',
    ['Please tell me how much gold you would like to withdraw.'] = 'Quanto gold você quer sacar?',
    ['You don\'t have room in your backpack for these coins. Make some space and come back.'] = 'As moedas não cabem na sua mochila. Abra espaço e volte.',
    ['The customer is king! Come back anytime you want to if you wish to withdraw your money.'] = 'Tudo bem. Quando quiser sacar, é só voltar.',
    ['How many platinum coins would you like to get?'] = 'Quantas platinum coins você quer?',
    ['Hmm, can I help you with something else?'] = 'Mais alguma coisa?',
    ['Well, can I help you with something else?'] = 'Mais alguma coisa?',
    ['Here you are.'] = 'Aqui está.',
    ['Sorry, you do not have enough gold coins.'] = 'Você não tem gold coins suficientes.',
    ['Sorry, you do not have enough platinum coins.'] = 'Você não tem platinum coins suficientes.',
    ['Sorry, you do not have enough crystal coins.'] = 'Você não tem crystal coins suficientes.',
    ['Would you like to change your platinum coins into gold or crystal?'] = 'Quer trocar platinum por {gold} ou por {crystal}?',
    ['How many platinum coins would you like to change into gold?'] = 'Quantas platinum coins você quer trocar por gold?',
    ['How many crystal coins would you like to get?'] = 'Quantas crystal coins você quer?',
    ['How many crystal coins would you like to change into platinum?'] = 'Quantas crystal coins você quer trocar por platinum?',
    ['There are three different coin types in Tibia: 100 gold coins equal 1 platinum coin, 100 platinum coins equal 1 crystal coin. So if you\'d like to change 100 gold into 1 platinum, simply say \'{change gold}\' and then \'1 platinum\'.'] = '100 gold valem 1 platinum, e 100 platinum valem 1 crystal. O que você quer trocar: {trocar gold}, {trocar platinum} ou {trocar crystal}?',
}

-- the same with numbers and names in it: the sentence's pattern, and what is
-- drawn (%1, %2 as string.gsub's; a number gets its dots)
local COUNTED = {
    { '^Your account balance is (%-?%d+) gold%.$', 'Você tem %1 gold no banco.' },
    { '^Would you really like to deposit (%d+) gold%?$', 'Depositar %1 gold?' },
    { '^Alright, we have added the amount of (%d+) gold to your balance%. You can withdraw your money anytime you want to%.$', 'Pronto, guardei %1 gold. É só voltar quando quiser sacar.' },
    { '^Are you sure you wish to withdraw (%d+) gold from your bank account%?$', 'Sacar %1 gold?' },
    { '^Here you are, (%d+) gold%. Please let me know if there is something else I can do for you%.$', 'Aqui estão %1 gold. Mais alguma coisa?' },
    { '^Your backpack only had room for (%d+) gold, the rest stays in your account%.$', 'Só couberam %1 gold na mochila. O resto continua no banco.' },
    { '^Who would you like to transfer (%d+) gold to%?$', 'Para quem você quer transferir %1 gold?' },
    { '^So you would like to transfer (%d+) gold to (.+)%?$', 'Transferir %1 gold para %2?' },
    { '^Very well%. You have transferred (%d+) gold to (.+)%.$', 'Pronto. %2 recebeu %1 gold.' },
    { '^So you would like me to change (%d+) of your (%a+) coins into (%d+) (%a+) coins', 'Trocar %1 %2 por %3 %4?' },
}

local function dots(value)
    if not value:find('^%-?%d+$') then
        return value
    end
    local sign, digits = value:match('^(%-?)(%d+)$')
    return sign .. digits:reverse():gsub('(%d%d%d)', '%1.'):reverse():gsub('^%.', '')
end

-- what the player's own click or word says to an NPC, as he reads it (the
-- server gets the English word)
local SAID = { hi = 'Oi', yes = 'Sim', no = 'Não', bye = 'Tchau', trade = 'Comprar e vender', comprar = 'Comprar e vender', ['deposit all'] = 'Guardar tudo', withdraw = 'Sacar', balance = 'Saldo', sail = 'Viajar', bank = 'Banco' }
function ServerText.toNpc(text)
    local locales = modules.client_locales
    local locale = locales and locales.getCurrentLocale and locales.getCurrentLocale()
    if type(text) ~= 'string' or not locale or locale.name ~= 'pt' then
        return text
    end
    return SAID[text:lower()] or text
end

-- the words he may say in Portuguese, which the server knows too
local function ownWords(text)
    return (text:gsub('{trade}', '{comprar}'):gsub('([Dd])iga trade%f[%A]', '%1iga {comprar}'):gsub('{bank} %(banco%)', '{banco}'))
end

local speech
function ServerText.npc(text)
    local shown = speech(text)
    return shown ~= text and ownWords(shown) or shown
end

speech = function(text)
    local locales = modules.client_locales
    local locale = locales and locales.getCurrentLocale and locales.getCurrentLocale()
    if type(text) ~= 'string' or not locale or locale.name ~= 'pt' then
        return text
    end
    local found = SPEECH[text]
    if found then
        return found
    end
    -- a shop with parts: "...look only at {runes}, {wands} and {others}."
    local parts = text:match('look only at (.+)%.$')
    if parts then
        return 'Dê uma olhada. Se quiser ver só uma parte, diga ' .. parts:gsub(' and ', ' ou ') .. '.'
    end
    parts = text:match('^Of course, just browse through my wares%. You can also look at (.+)%.$')
    if parts then
        return 'Dê uma olhada. Tenho também ' .. parts:gsub(' or ', ', ') .. '.'
    end
    for _, entry in ipairs(COUNTED) do
        local found = { text:match(entry[1]) }
        if found[1] then
            return (entry[2]:gsub('%%(%d)', function(index) return dots(found[tonumber(index)] or '') end))
        end
    end
    local name = g_game.getCharacterName()
    if not name or name == '' then
        return text
    end
    -- (plain find: a name may hold characters of a pattern)
    local from, to = text:find(name, 1, true)
    if not from then
        return text
    end
    found = SPEECH[text:sub(1, from - 1) .. '|P|' .. text:sub(to + 1)]
    return found and (found:gsub('|P|', function() return name end)) or text
end
