-- The words of the search box that are not in any name of the game: the
-- Portuguese of the names ("espada gigante" finds the Giant Sword), the short
-- names players use ("gs", "boh") and the words that say what they want to
-- know about the thing ("quem dropa", "fraqueza"). Read by search.lua.
-- ASCII, no accents: the search drops them before it looks.

-- a Portuguese word = the English words of the names it may stand for
local PORTUGUESE = [[
espada espadas = sword blade sabre longsword
machado machados = axe greataxe hatchet
clava porrete maca = club mace
martelo = hammer warhammer maul
lanca = spear lance
faca = knife
adaga punhal = dagger
foice = scythe sickle
arco = bow longbow
besta = crossbow arbalest
flecha flechas = arrow
virote dardo = bolt
aljava aljavas = quiver
varinha varinhas = wand
cajado cajados = rod staff
escudo escudos = shield
armadura armaduras = armor mail plate
capacete capacetes elmo elmos = helmet
chapeu = hat
mascara = mask
coroa = crown tiara
calca calcas perneira = legs
bota botas = boots shoes
luva luvas = gloves gauntlet
anel aneis = ring
amuleto amuletos = amulet talisman
colar = necklace amulet
manto tunica vestes = robe
capa = cape cloak
mochila mochilas = backpack
bolsa sacola = bag purse
pocao pocoes pote potes pot pots poti = potion
runa runas = rune
pergaminho pergaminhos = scroll
livro = book tome
moeda moedas = coin
corda = rope
pa = shovel
picareta = pick
vara = rod
facao = machete
tocha = torch
chave = key
bau = chest
comida = food
carne = meat
presunto = ham
peixe = fish
camarao = shrimp
pao = bread
queijo = cheese
ovo ovos = egg
maca = apple
banana = banana
uva uvas = grapes
cogumelo cogumelos = mushroom
biscoito = cookie
bolo = cake
mel = honey
cenoura = carrot
minhoca minhocas = worm
vida = health life
cura = healing health
mana = mana
espirito = spirit
forca = strength
protecao = protection
velocidade = haste speed
tempo = time
roubo = draining
grande = great giant big
gigante = giant
pequeno pequena = small
velho velha = old
quebrado quebrada = broken
encantado encantada = enchanted
magico magica = magic
sagrado sagrada = holy blessed
amaldicoado = cursed
morto = dead undead
antigo antiga ancestral = ancient elder
negro negra preto preta = black dark
branco branca = white
vermelho vermelha = red
azul = blue
verde = green
amarelo amarela = yellow
roxo roxa = purple violet
laranja = orange
dourado dourada = golden gold gilded
ouro = gold golden
prata prateado = silver
platina = platinum
bronze = bronze
aco = steel
ferro = iron
cristal = crystal crystalline
diamante = diamond
rubi = ruby
esmeralda = emerald
safira = sapphire
ametista = amethyst
perola = pearl
gema = gem
pedra pedras = stone rock
madeira = wood wooden
couro = leather
escama escamas = scale
osso ossos = bone
pele = fur hide pelt skin
pena penas = feather
dente dentes = tooth teeth fang
presa presas = fang tusk
garra garras = claw talon
chifre chifres = horn antlers
rabo cauda = tail
asa asas = wing
olho olhos = eye
cabeca = head
coracao = heart
cerebro = brain
lingua = tongue
mao maos = hand
sangue = blood bloody
cranio caveira = skull
essencia = essence
trofeu = trophy
bandeira = banner flag
travesseiro = pillow
tapete = carpet
estatua = statue
planta = plant herb
flor flores = flower
folha = leaf
semente sementes = seeds
fogo = fire fiery
gelo = ice icy frost
terra = earth terra
energia = energy
raio = lightning energy
morte = death
subita subito = sudden
agua = water
vento = wind
sol = sun
lua = moon
estrela = star
sombra = shadow
luz = light
trovao = thunder
tempestade = storm thunderstorm
explosao = explosion
parede = wall
guerra = war
batalha = battle
guerreiro guerreira = warrior
cavaleiro cavaleiros = knight
paladino = paladin
arqueiro = archer
cacador cacadora = hunter
mago = mage magician
feiticeiro = sorcerer warlock
bruxo bruxa = witch warlock
druida = druid
monge = monk
sacerdote sacerdotisa = priest priestess
rei = king
rainha = queen
principe = prince
ladrao = thief robber
bandido = bandit
pirata piratas = pirate
soldado = soldier
guarda = guard
assassino assassina = assassin
barbaro = barbarian
amazona = amazon
anao anoes = dwarf dwarven
elfo elfos = elf elven
duende = goblin
fada = fairy pixie
dragao dragoes = dragon
demonio demonios demoniaco demoniaca = demon demonic
diabo = devil
fantasma fantasmas = ghost phantom
vampiro vampiros vampira = vampire
lobisomem = werewolf
zumbi zumbis = zombie
mumia = mummy
esqueleto esqueletos = skeleton
aranha aranhas = spider tarantula
rato ratos = rat
lobo lobos = wolf
urso ursos = bear
leao = lion
tigre = tiger
elefante = elephant
macaco macacos = monkey ape
cachorro cao = dog hound
gato = cat
coelho = rabbit
galinha = chicken
porco = pig
javali = boar
ovelha = sheep
cavalo = horse
cervo veado = deer
raposa = fox
morcego = bat
cobra cobras = snake cobra
serpente serpentes = serpent snake
lagarto lagartos = lizard
crocodilo jacare = crocodile
tartaruga = tortoise turtle
sapo = toad frog
caranguejo = crab
polvo = octopus
lula = squid
tubarao = shark
abelha = bee
vespa = wasp
besouro = beetle
escorpiao = scorpion
inseto = bug insect
larva = larva
verme = worm maggot
mariposa = moth
borboleta = butterfly
hidra = hydra
ciclope ciclopes = cyclops
minotauro minotauros = minotaur
medusa = medusa
grifo = griffin
unicornio = unicorn
pesadelo = nightmare
destruidor = destroyer
gargula = gargoyle
golem = golem
ogro ogros = ogre
]]

-- a short name = the whole names it may stand for, the commonest first
local SHORT = [[
gs = giant sword, giant spider
sd = sudden death rune
uh = ultimate healing rune
ih = intense healing rune
gfb = great fireball rune
hmm = heavy magic missile rune
mw = magic wall rune
mwall = magic wall rune
wg = wild growth rune
para = paralyse rune
ava = avalanche rune
avas = avalanche rune
ts = thunderstorm rune
ss = stone shower rune
explo = explosion rune
fb = fire bomb rune
eb = energy bomb rune
gmp = great mana potion
smp = strong mana potion
ump = ultimate mana potion
ghp = great health potion
uhp = ultimate health potion
shp = supreme health potion
gsp = great spirit potion
usp = ultimate spirit potion
mpa = magic plate armor
boh = boots of haste
dsm = dragon scale mail
dsl = dragon scale legs
dsh = dragon scale helmet
ssa = stone skin amulet
aol = amulet of loss
might = might ring
cc = crystal coin
pp = platinum coin
gp = gold coin
mms = mastermind shield
vamp = vampire shield
glegs = golden legs
dlegs = demon legs
dh = demon helmet
ds = demon shield, dragon shield
da = demon armor
gh = golden helmet
ga = golden armor
ca = crown armor
pa = paladin armor
wh = warrior helmet
ch = crusader helmet
rh = royal helmet
roh = ring of healing
lr = life ring
wotd = wand of dragonbreath
bod = bag you desire
byd = bag you desire
byc = bag you covet
star = assassin star
dl = dragon lord
fd = frost dragon
bk = black knight
necro = necromancer
behe = behemoth
jugger = juggernaut
hh = hellhound
softs = pair of soft boots
soft = pair of soft boots
]]

-- what the player wants to know: a topic and the words or expressions that ask
-- for it. The first line that has one of its expressions in the text wins.
local WANTS = {
    { 'sell', 'quem compra', 'quem que compra', 'npc que compra', 'npc compra', 'onde vendo', 'onde vender', 'onde eu vendo', 'vender', 'vendo', 'quanto vale', 'vale quanto', 'valor', 'who buys', 'where to sell', 'where can i sell', 'sell' },
    { 'buy', 'quem vende', 'onde vende', 'onde vendem', 'vende', 'vendem', 'venda', 'comprar', 'compro', 'compra', 'quanto custa', 'custa', 'preco', 'buy', 'who sells', 'sells', 'price', 'loja', 'shop' },
    { 'drop', 'dropa', 'dropam', 'dropar', 'dropado', 'dropo', 'drop', 'drops', 'droppa', 'loot', 'cai', 'caem', 'cair', 'drop de' },
    { 'imbue', 'imbuement', 'imbuements', 'imbuir', 'imbui', 'imbue', 'imbu' },
    { 'rare', 'raridade', 'raro', 'rara', 'rarity', 'rare' },
    { 'weak', 'fraqueza', 'fraquezas', 'fraco', 'fraca', 'weak', 'weakness', 'elemento', 'elementos', 'resistencia', 'imune', 'imunidade', 'imunidades' },
    { 'attacks', 'ataques', 'habilidade', 'habilidades', 'golpes', 'abilities', 'attacks' },
    { 'stats', 'atributo', 'atributos', 'status', 'stats', 'ataque', 'defesa', 'atk', 'def', 'peso', 'attack', 'defence' },
    { 'hunt', 'hunt', 'hunts', 'cacar', 'caca', 'caco', 'hunto', 'huntar', 'upo', 'upar', 'spawn', 'respawn', 'nasce', 'teleporte', 'teleport' },
    { 'get', 'onde', 'aonde', 'cade', 'pegar', 'pega', 'pego', 'achar', 'acho', 'encontrar', 'encontro', 'consigo', 'conseguir', 'conseguiria', 'farmar', 'where', 'find', 'get' },
}

-- a kind of item = the words that ask for all of them
local KINDS = [[
sword = sword swords espada espadas
axe = axe axes machado machados
club = club clubs clava clavas maca macas martelo martelos
distance = bow bows arco arcos crossbow crossbows besta bestas distancia distance
ammo = ammo municao flecha flechas arrow arrows virote virotes bolt bolts
wand = wand wands varinha varinhas
rod = rod rods cajado cajados
fist = fist fists punho punhos
training = exercise treino training
helmet = helmet helmets capacete capacetes elmo elmos
armor = armor armors armadura armaduras
legs = legs calca calcas
boots = boots bota botas
shield = shield shields escudo escudos
spellbook = spellbook spellbooks
quiver = quiver quivers aljava aljavas
amulet = amulet amulets amuleto amuletos colar colares necklace
ring = ring rings anel aneis
potion = potion potions pocao pocoes pot pots pote potes
rune = rune runes runa runas
food = food foods comida comidas
tool = tool tools ferramenta ferramentas
container = bag bags bolsa bolsas mochila mochilas backpack backpacks bp bps
]]

WikiWords = { portuguese = {}, short = {}, wants = WANTS, kinds = {} }

for line in KINDS:gmatch('[^\n]+') do
    local kind, words = line:match('^(%S+) = (.+)$')
    for word in words:gmatch('%S+') do
        WikiWords.kinds[word] = kind
    end
end

for line in PORTUGUESE:gmatch('[^\n]+') do
    local from, to = line:match('^(.-) = (.+)$')
    for word in from:gmatch('%S+') do
        WikiWords.portuguese[word] = WikiWords.portuguese[word] or {}
        for name in to:gmatch('%S+') do
            table.insert(WikiWords.portuguese[word], name)
        end
    end
end

for line in SHORT:gmatch('[^\n]+') do
    local from, to = line:match('^(.-) = (.+)$')
    local names = {}
    for name in to:gmatch('[^,]+') do
        names[(name:gsub('^%s+', ''))] = true
    end
    WikiWords.short[from] = names
end
