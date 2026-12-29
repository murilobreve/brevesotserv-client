-- The search of the Mythos Wiki. A player types a doubt the way it comes
-- ("onde vende food", "como sai do war room", "pot de mana"), so the search
-- looks at each word: accents, plurals and filler words do not matter, a word
-- counts for its synonyms and a typo still finds the word that exists.
--
-- What it reads: the questions of faq.lua, and every section of pages.lua.
-- The creatures, items, NPCs and spells come from the server's lists, by name
-- (WikiSearch.names). wiki.lua draws what it answers.

WikiSearch = {}

-- words that say nothing about the subject; they only break a tie
local FILLER = {}
for word in ([[a o as os um uma uns umas de do da dos das no na nos nas num numa em ao aos e ou que q eu me mim meu
    minha meus minhas se com sem por pelo pela pra para pro pros pras como onde aonde ond cade qual quais quando quanto
    quantos quanta quantas quem porque pq oq tem ter tinha ha existe existem esta estao ta to tava fica ficam ficar eh sao ser
    seria era foi isso isto esse essa esses essas este estes estas aqui ali la ai aquele aquela jogo posso pode podem
    poderia consigo consegue conseguem conseguir conseguiria faz fazer faco fazem feito quero queria preciso vc vcs voce voces
    cara mano adm gm god alguem sabe sabem dizer diz oi ola favor qualquer mais muito mt bem so ja ainda tbm tambem entao
    dar da dah deu vai vou ir nao n nem ne kk kkk lugar coisa negocio funciona funcionam serve significa
    the how where what is are does do can i my to of in on for an and it at there who which when why with from get you]]):gmatch('%S+') do
    FILLER[word] = true
end

-- words that say what the player wants, not which thing: an item or NPC is
-- found by its name even with one of these beside it ("onde vende rope")
local INTENT = {}
for word in ([[comprar compra compro vende vendem vender vendo venda buy sell loja shop npc npcs item itens items monstro bicho
    bixo mob monster dropa dropar drop pegar pego achar acho encontrar encontro find hunt hunts cacar magia spell runa
    preco valor custa custo price usar uso use mapa quest quests level lvl loot]]):gmatch('%S+') do
    INTENT[word] = true
end

-- each line is one idea; a word finds the others of its line
local SAME = [[
sair sai saio saida saindo leave exit escapar preso presa travado stuck deslogar logout
comprar compra compro comprei comprando vende vendem buy loja shop adquirir
vender vendo vendi venda vende vendem sell
xp exp experiencia experience
level lvl lv nivel levels leveis niveis
upar upa upo upando subir evoluir
magia magias spell spells feitico
montaria montarias mount mounts montar cavalo
roupa roupas outfit outfits skin skins visual
addon addons adon
comida food comer fome ham meat
pocao pocoes potion potions pot pots pote potes poti
templo temple
depot dp deposito locker armario
banco bank banqueiro depositar sacar
gold dinheiro money ouro grana gp gps
coin coins moeda moedas
bomba bombas bomb bombs bomberman
futebol football soccer bola gol chutar
evento eventos event events
casa casas house houses
morrer morte morri morreu morro die death dead
raro rara raros raras raridade rare rarity rarus
quest quests missao missoes mission
boss bosses chefe chefao
monstro monstros bicho bichos bixo bixos mob mobs criatura criaturas monster monsters
bot healbot macro automatico
bug bugs erro problema defeito reportar relatar relato ticket issue report bugado
vip premium premmy
senha password
tecla teclas hotkey hotkeys atalho atalhos keybind
chave chaves key keys
bau baus caixa caixas case cases chest chests box
carro carros car cars oficina
mercado market leilao auction
vocacao vocacoes classe vocation class
knight ek kina kinas
paladin rp pally pala
druid ed
sorcerer ms sorc mage mago
monk monge
guild guilda cla
party pt grupo time equipe team
treinar treino treina trainer trainers training dummy dummies
hunt hunts cacar caca cave spawn respawn
teleporte teleportes teleport tp tps portal portais
voltar volta volto retornar
desmanchar quebrar quebra quebro destruir destroi destroy dismantle break desmontar
roleta roulette girar rolar reroll roll enchant
imbuement imbuements imbuir imbui imbue imbuing
bless bencao bencoes blessing blessings
promocao promotion promote promover promovido
opus ascensao trama ascension
runa runas rune runes
flecha flechas arrow arrows municao ammo bolt virote
backpack mochila mochilas bp bag bolsa container
cooldown cd recarga
lag lento travando fps delay lagado
crash fechou caiu travou crashou queda
celular mobile android iphone telefone
chat conversa canal channel
amigo amigos friend friends
sprite aparencia
corda rope
pa shovel
cor cores color colour pintar
site website pagina
transferir transfer passar
preco valor custa custo price
ligar ativar habilitar enable liga ativa
desligar desativar tirar remover disable desliga retirar
mapa minimapa map minimap
arma armas weapon weapons
armadura armor set
escudo shield
capacete helmet elmo
bota botas boots
calca legs
anel aneis ring rings
amuleto amulet colar necklace
varinha wand wands rod rods
arco bow bows besta crossbow
vida hp health
mana mp
cura curar heal healing
summon summons familiar familiares invocar pet
personagem char character boneco
conta account
nome name
trocar troco troca trocando mudar mudo muda mudando change
criar crio cria criando create
lancar lanca lancamento launch abertura estreia
dormir cama bed
]]

-- one word typed for two
local JOINED = {
    warroom = { 'war', 'room' }, warrom = { 'war', 'room' }, autoloot = { 'auto', 'loot' }, autocast = { 'auto', 'cast' }, quickloot = { 'auto', 'loot' },
    huntpoints = { 'hunt', 'points' }, healbot = { 'heal', 'bot' }, spellbook = { 'spellbook' }, goldcoin = { 'gold', 'coin' },
}

local same = {} -- word -> { other word = true }
for line in SAME:gmatch('[^\n]+') do
    local group = {}
    for word in line:gmatch('%S+') do
        table.insert(group, word)
    end
    for _, word in ipairs(group) do
        same[word] = same[word] or {}
        for _, other in ipairs(group) do
            if other ~= word then
                same[word][other] = true
            end
        end
    end
end

-- the site's Wiki searches with the same words (its tools/wiki/export_wiki_pages.lua)
WikiSearch.WORDS = { filler = FILLER, same = SAME, joined = JOINED }

local docs = {}  -- the questions and the sections: { kind, page, title, text, pieces, len }
local index = {} -- word -> { doc number -> weight }
local vocabulary = {} -- list of the words of `index`

local function wordsOf(text)
    local out = {}
    for word in WIKI_TEXT.plain(text):gmatch('[%w!]+') do
        table.insert(out, word)
    end
    return out
end

-- ---------------------------------------------------------------- the index

local function addWords(number, text, weight)
    for _, word in ipairs(wordsOf(text)) do
        word = word:gsub('^!+', '')
        if #word > 1 or word:find('%d') then
            local row = index[word]
            if not row then
                row = {}
                index[word] = row
                table.insert(vocabulary, word)
            end
            if (row[number] or 0) < weight then
                row[number] = weight
            end
        end
    end
end

local function addDoc(doc)
    table.insert(docs, doc)
    return #docs
end

function WikiSearch.clear()
    docs, index, vocabulary = {}, {}, {}
end

-- a question of faq.lua: found by both of its languages
function WikiSearch.addQuestion(item, topic, page)
    local size = math.min(#WikiSearch.query(item.q).subject, #WikiSearch.query(item.qe or item.q).subject)
    local number = addDoc({ kind = 'faq', item = item, page = page, size = size })
    addWords(number, item.q, 5)
    addWords(number, item.qe or '', 5)
    addWords(number, item.k or '', 4)
    addWords(number, topic, 2)
    addWords(number, item.a, 1.6)
    addWords(number, item.ae or '', 1.2)
end

local function cellText(cell)
    return type(cell) == 'table' and tostring(cell[1] or '') or tostring(cell or '')
end

-- a page of pages.lua, a document per section
function WikiSearch.addPage(id, page)
    local doc, number
    local function open(heading)
        doc = { kind = 'page', page = id, title = page.title, heading = heading, pieces = {} }
        number = addDoc(doc)
        addWords(number, page.title, heading and 2 or 4)
        addWords(number, page.menu, heading and 2 or 4)
        if heading then
            addWords(number, heading, 3.5)
        end
    end
    local function piece(text, weight)
        if text ~= '' then
            table.insert(doc.pieces, text)
            addWords(number, text, weight)
        end
    end
    open(nil)
    for _, block in ipairs(page.blocks) do
        local kind, arg = block[1], block[2]
        if kind == 'h' then
            open(arg)
        elseif kind == 'lead' or kind == 'p' or kind == 'note' then
            piece(arg, 1)
        elseif kind == 'table' then
            for _, row in ipairs(block.rows) do
                local cells = {}
                for i = 1, #block.widths do
                    local text = cellText(row[i])
                    if text ~= '' then
                        table.insert(cells, text)
                    end
                end
                piece(table.concat(cells, ': '), 1)
                addWords(number, cellText(row[1]), 2)
            end
        elseif kind == 'npcrows' then
            for _, row in ipairs(arg) do
                piece(cellText(row[1]) .. ': ' .. cellText(row[2]), 1)
            end
        end
    end
end

-- ---------------------------------------------------------------- one word

-- edit distance, stopping above `most`
local function distance(a, b, most)
    if math.abs(#a - #b) > most then
        return most + 1
    end
    local before = {}
    for j = 0, #b do
        before[j] = j
    end
    for i = 1, #a do
        local now, best = { [0] = i }, i
        for j = 1, #b do
            local cost = a:byte(i) == b:byte(j) and 0 or 1
            now[j] = math.min(before[j] + 1, now[j - 1] + 1, before[j - 1] + cost)
            best = math.min(best, now[j])
        end
        if best > most then
            return most + 1
        end
        before = now
    end
    return before[#b]
end

-- how well a typed word says a word of the text: 1 the same, 0 another word
local function likeness(typed, word)
    if typed == word then
        return 1
    end
    -- 100 is not 1000
    if typed:find('^%d+$') then
        return 0
    end
    if #typed >= 3 and word:sub(1, #typed) == typed then
        return #word - #typed <= 2 and 0.9 or 0.65
    end
    if #word >= 4 and #typed > #word and typed:sub(1, #word) == word then
        return #typed - #word <= 2 and 0.85 or 0.5
    end
    -- compro, comprar: the same start
    local least = math.min(#typed, #word)
    if least >= 5 and math.abs(#typed - #word) <= 3 and typed:sub(1, least - 1) == word:sub(1, least - 1) then
        return 0.7
    end
    return 0
end

-- the words of the text that a typed word finds: { word -> how well }
local function expand(typed)
    local found = {}
    local function try(source, factor)
        for _, word in ipairs(vocabulary) do
            local like = likeness(source, word) * factor
            if like > (found[word] or 0) then
                found[word] = like
            end
        end
    end
    try(typed, 1)
    -- the word itself is there: one that only starts alike is another (celular, celula)
    if found[typed] then
        for word, like in pairs(found) do
            if like < 1 and word .. 's' ~= typed and typed .. 's' ~= word then
                found[word] = math.min(like, #word > #typed and 0.5 or 0.3)
            end
        end
    end
    for other in pairs(same[typed] or {}) do
        if index[other] then
            found[other] = math.max(found[other] or 0, 0.8)
        end
    end
    if not next(found) and #typed >= 4 then
        local most = #typed >= 7 and 2 or 1
        for _, word in ipairs(vocabulary) do
            if #word >= 4 then
                local apart = distance(typed, word, most)
                if apart <= most then
                    found[word] = 0.7 - 0.15 * apart
                    for other in pairs(same[word] or {}) do
                        if index[other] then
                            found[other] = math.max(found[other] or 0, 0.4)
                        end
                    end
                end
            end
        end
    end
    return found
end

-- the typed text as { subject = the words that matter, filler = the others }
function WikiSearch.query(text)
    local subject, filler, seen = {}, {}, {}
    local function add(word)
        word = word:gsub('^!+', '')
        if word ~= '' and not seen[word] then
            seen[word] = true
            table.insert(FILLER[word] and filler or subject, word)
        end
    end
    for _, word in ipairs(wordsOf(text)) do
        for _, part in ipairs(JOINED[word] or { word }) do
            add(part)
        end
    end
    if #subject == 0 then
        subject, filler = filler, {}
    end
    return { subject = subject, filler = filler }
end

-- ---------------------------------------------------------------- the answer

-- the piece of a section that has most of the words, and how many
local function bestPiece(doc, found)
    local best, bestScore = doc.pieces[1], 0
    for _, text in ipairs(doc.pieces) do
        local score = 0
        local words = wordsOf(text)
        for _, words2 in ipairs(found) do
            local top = 0
            for _, word in ipairs(words) do
                top = math.max(top, words2[word] or 0)
            end
            score = score + top
        end
        if score > bestScore + 0.01 then
            best, bestScore = text, score
        end
    end
    return best, bestScore
end

-- questions and sections for a text, the best first:
-- { faq = { { item, page }, ... }, pages = { { page, title, heading, text }, ... } }
function WikiSearch.find(text, mostQuestions, mostPages)
    local query = WikiSearch.query(text)
    local scores, hits = {}, {}
    local all = {}
    for number, word in ipairs(query.subject) do
        local found = expand(word)
        all[number] = found
        local top = {}
        for other, like in pairs(found) do
            local row = index[other]
            local count = 0
            for _ in pairs(row) do
                count = count + 1
            end
            local rarity = math.log(1 + #docs / count)
            for doc, weight in pairs(row) do
                local score = like * weight * rarity
                if score > (top[doc] or 0) then
                    top[doc] = score
                end
            end
        end
        for doc, score in pairs(top) do
            scores[doc] = (scores[doc] or 0) + score
            hits[doc] = (hits[doc] or 0) + 1
        end
    end
    for _, word in ipairs(query.filler) do
        for doc, weight in pairs(index[word] or {}) do
            if scores[doc] then
                scores[doc] = scores[doc] + 0.08 * weight
            end
        end
    end
    local ranked, bestHits = {}, 0
    for doc, score in pairs(scores) do
        bestHits = math.max(bestHits, hits[doc])
        score = score * (hits[doc] / #query.subject) ^ 1.5
        -- between two questions with the word, the one that is only about it,
        -- and the ones players ask most
        local question = docs[doc]
        if question.size then
            score = score * (1 + 0.3 * math.min(1, hits[doc] / math.max(1, question.size))) * (question.item.top and 1.12 or 1)
        end
        table.insert(ranked, { question, score, hits[doc], doc })
    end
    table.sort(ranked, function(a, b)
        if a[2] ~= b[2] then
            return a[2] > b[2]
        end
        return a[4] < b[4]
    end)
    local out = { faq = {}, pages = {}, words = query, full = bestHits == #query.subject }
    local topQuestion, topPage
    for _, row in ipairs(ranked) do
        local doc, score = row[1], row[2]
        -- a row with much less of the words than the best one is noise
        if row[3] >= math.min(bestHits, math.max(1, bestHits - 1)) then
            if doc.kind == 'faq' then
                topQuestion = topQuestion or score
                if #out.faq < mostQuestions and score >= topQuestion * 0.45 then
                    table.insert(out.faq, { item = doc.item, page = doc.page, score = score })
                end
            else
                topPage = topPage or score
                if #out.pages < mostPages and score >= topPage * 0.4 then
                    local piece = bestPiece(doc, all)
                    table.insert(out.pages, { page = doc.page, title = doc.title, heading = doc.heading, text = piece or '', score = score })
                end
            end
        end
    end
    return out
end

-- names of a server list for a text: rows with `words` (plain); the rows with
-- most of the typed words, the shortest names first
function WikiSearch.names(rows, text, most)
    local query = WikiSearch.query(text)
    local words, wanted = query.subject, 0
    for _, word in ipairs(words) do
        if not INTENT[word] then
            wanted = wanted + 1
        end
    end
    if #words == 0 then
        return {}
    end
    local whole = WIKI_TEXT.plain(text)
    local function look(fuzzy)
        local found = {}
        for number, row in ipairs(rows) do
            local subject, any = 0, 0
            for _, word in ipairs(words) do
                local hit
                if fuzzy then
                    if #word >= 4 then
                        for part in row.words:gmatch('%w+') do
                            if #part >= 4 and distance(word, part, #word >= 7 and 2 or 1) <= (#word >= 7 and 2 or 1) then
                                hit = true
                                break
                            end
                        end
                    end
                else
                    hit = #word >= 2 and row.words:find(word, 1, true)
                    -- a plural finds the name: dragons, wands
                    if not hit and #word >= 5 and word:sub(-1) == 's' then
                        hit = row.words:find(word:sub(1, -2), 1, true)
                    end
                end
                if hit then
                    any = any + 1
                    if not INTENT[word] then
                        subject = subject + 1
                    end
                end
            end
            -- every word of the subject; or, with more typed than the name,
            -- the whole name inside of the text ("dragon lord com 200")
            local name = row.title or row.words
            if (wanted > 0 and subject == wanted) or (wanted == 0 and any == #words)
                or (#name >= 4 and subject > 0 and (' ' .. whole .. ' '):find(' ' .. name .. ' ', 1, true)) then
                local score = any * 100 - #name - (name:sub(1, #words[1]) == words[1] and 0 or 5)
                if row.title and row.title:find(words[1], 1, true) then
                    score = score + 60
                end
                if row.here == false then
                    score = score - 1000
                end
                table.insert(found, { row, score, number })
            end
        end
        return found
    end
    local found = look(false)
    if #found == 0 then
        found = look(true)
    end
    table.sort(found, function(a, b)
        if a[2] ~= b[2] then
            return a[2] > b[2]
        end
        return a[3] < b[3]
    end)
    local out = {}
    for i = 1, math.min(most, #found) do
        out[i] = found[i][1]
    end
    return out
end
