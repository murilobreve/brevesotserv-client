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
    ['Hey, |P|! I buy all the loot the other NPCs buy, at the best price. I also sell knight and monk weapons, bows, crossbows, ammunition and backpacks.'] = 'Opa, |P|! Compro todo o loot que os outros NPCs compram, pelo melhor preço. Vendo armas de knight e monk, arcos, bestas, munição e mochilas.',
    ['Just ask for a {trade}: your rarity items show up next to it, in their own list, so none is sold by accident.'] = 'Diga {trade}: seus itens de raridade aparecem ao lado, numa lista só deles, para nenhum ser vendido sem querer.',
    ['Hey, |P|! I buy all the loot the other NPCs buy, at the best price. I also sell knight and monk weapons, bows, crossbows, ammunition and backpacks. Just ask for a {trade}: your rarity items show up next to it, in their own list, so none is sold by accident.'] = 'Opa, |P|! Compro todo o loot que os outros NPCs compram, pelo melhor preço. Vendo armas de knight e monk, arcos, bestas, munição e mochilas. Diga {trade}: seus itens de raridade aparecem ao lado, numa lista só deles, para nenhum ser vendido sem querer.',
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
    ['Take a look. The sell tab only shows the items you carry.'] = 'Dê uma olhada. Na aba Vender, os itens que você carrega vêm primeiro.',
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
}

function ServerText.npc(text)
    local locales = modules.client_locales
    local locale = locales and locales.getCurrentLocale and locales.getCurrentLocale()
    if type(text) ~= 'string' or not locale or locale.name ~= 'pt' then
        return text
    end
    local found = SPEECH[text]
    if found then
        return found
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
