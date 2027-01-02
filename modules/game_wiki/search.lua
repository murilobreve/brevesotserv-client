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
    preco valor vale custa custo price usar uso use mapa quest quests level lvl loot
    atributo atributos status stats ataque ataques defesa atk def peso fraco fraca fraqueza fraquezas weak weakness elemento elementos
    resistencia imune imunidade imunidades habilidade habilidades golpes spawn respawn nasce cai caem cair dropam dropado dropo drops
    farmar caco caca hunto huntar teleporte teleport raridade rarity imbuement imbuements imbuir imbui imbue imbu sells buys vendido mata matar]]):gmatch('%S+') do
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

-- edit distance (two letters swapped are one), stopping above `most`
local function distance(a, b, most)
    if math.abs(#a - #b) > most then
        return most + 1
    end
    local before, older = {}, nil
    for j = 0, #b do
        before[j] = j
    end
    for i = 1, #a do
        local now, best = { [0] = i }, i
        for j = 1, #b do
            local cost = a:byte(i) == b:byte(j) and 0 or 1
            now[j] = math.min(before[j] + 1, now[j - 1] + 1, before[j - 1] + cost)
            if older and j > 1 and a:byte(i) == b:byte(j - 1) and a:byte(i - 1) == b:byte(j) then
                now[j] = math.min(now[j], older[j - 2] + 1)
            end
            best = math.min(best, now[j])
        end
        if best > most then
            return most + 1
        end
        older, before = before, now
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
                    table.insert(out.faq, { item = doc.item, page = doc.page, score = score, all = row[3] == #query.subject })
                end
            else
                topPage = topPage or score
                if #out.pages < mostPages and score >= topPage * 0.4 then
                    local piece = bestPiece(doc, all)
                    table.insert(out.pages, { page = doc.page, title = doc.title, heading = doc.heading, text = piece or '', score = score, all = row[3] == #query.subject })
                end
            end
        end
    end
    return out
end

-- ---------------------------------------------------------------- names

-- a list's words, once: { every word of it, and each row's own words }
local lists = setmetatable({}, { __mode = 'k' })

-- little words of the names that nobody types
local SMALL = { of = true, the = true, a = true, an = true, ['and'] = true }

local function listOf(rows)
    local known = lists[rows]
    if known then
        return known
    end
    known = { words = {}, parts = {}, sizes = {}, names = {} }
    local seen = {}
    for number, row in ipairs(rows) do
        local parts, size, count = {}, 0, 0
        for part in (row.words .. ' ' .. (row.more or '')):gmatch('%w+') do
            if not SMALL[part] then
                table.insert(parts, part)
                if not seen[part] then
                    seen[part] = true
                    table.insert(known.words, part)
                end
            end
        end
        -- (a spell's rows have its words too, an NPC's its town and work)
        for part in (row.title or row.words):gmatch('%w+') do
            count = count + (SMALL[part] and 0 or 1)
            size = size + ((SMALL[part] or FILLER[part]) and 0 or 1)
        end
        known.parts[number], known.sizes[number], known.names[number] = parts, math.max(1, size), count
    end
    lists[rows] = known
    return known
end

-- the words of a list that a typed word stands for: { word -> how well, 0 to 1 },
-- and whether they are only written almost like it
local function meanings(typed, known)
    local found = {}
    local function put(word, like)
        if like > (found[word] or 0) then
            found[word] = like
        end
    end
    local function look(source, factor)
        for _, word in ipairs(known.words) do
            if word == source or word .. 's' == source or source .. 's' == word then
                put(word, factor)
            elseif #source >= 2 and word:sub(1, #source) == source then
                put(word, factor * math.max(0.4, 0.75 * #source / #word))
            elseif #source >= 5 and word:find(source, 1, true) then
                put(word, factor * 0.4)
            end
        end
    end
    look(typed, 1)
    for _, other in ipairs(WikiWords.portuguese[typed] or {}) do
        look(other, 0.95)
    end
    local guessed = not next(found)
    if guessed and #typed >= 4 then
        local most = #typed >= 7 and 2 or 1
        for _, word in ipairs(known.words) do
            if #word >= 4 then
                local apart = distance(typed, word, most)
                if apart <= most then
                    put(word, 0.85 - 0.15 * apart)
                end
            end
        end
    end
    return found, guessed
end

-- the typed words that may be of a name, and the ones that only ask something
local function nameWords(text)
    local wanted, asking = {}, {}
    for _, word in ipairs(WikiSearch.query(text).subject) do
        table.insert(INTENT[word] and asking or wanted, word)
    end
    if #wanted == 0 then
        wanted, asking = asking, {}
    end
    return wanted, asking
end

-- names of a server list for a text, the best first: rows with `words` (plain)
-- and, when that has more than the name, `title`; `more` has words that are not
-- of the name but find it too (its kind, its vocation). Also how well each answers
-- (row -> 0 to 1; 1 is the whole name) and how many there are.
function WikiSearch.names(rows, text, most)
    local wanted, asking = nameWords(text)
    if #wanted == 0 then
        return {}, {}, 0
    end
    local known = listOf(rows)
    local senses, extra, guessing = {}, {}, false
    for i, word in ipairs(wanted) do
        local guessed
        senses[i], guessed = meanings(word, known)
        guessing = guessing or guessed
    end
    -- "loot pouch": a word that usually asks may be of the name
    for i, word in ipairs(asking) do
        extra[i] = { [word] = 1 }
    end
    local short = WikiWords.short[table.concat(wanted, ' ')]
    local whole = ' ' .. WIKI_TEXT.plain(text):gsub('%s+', ' ') .. ' '
    local found = {}
    for number, row in ipairs(rows) do
        local parts, size, count = known.parts[number], known.sizes[number], known.names[number]
        local sum, all = 0, true
        for _, sense in ipairs(senses) do
            local top = 0
            for place, part in ipairs(parts) do
                -- past the name there is only the rest of `words`
                local like = (sense[part] or 0) * (place <= count and 1 or 0.3)
                if like > top then
                    top = like
                end
            end
            sum = sum + top
            all = all and top > 0
        end
        local name = row.title or row.words
        local quality
        if short and short[name] or whole == ' ' .. name .. ' ' then
            quality = 1
        elseif all then
            local words = #senses
            for _, sense in ipairs(extra) do
                for place, part in ipairs(parts) do
                    if place <= count and sense[part] then
                        sum, words = sum + 1, words + 1
                        break
                    end
                end
            end
            quality = sum / math.max(size, words)
        elseif #name >= 4 and whole:find(' ' .. name .. ' ', 1, true) then
            -- more typed than the name: "dragon lord com 200"
            quality = 0.65 + 0.25 * math.min(1, size / #wanted)
        end
        if row.w and row.w ~= '' and whole:find(' ' .. WIKI_TEXT.plain(row.w) .. ' ', 1, true) then
            quality = math.max(quality or 0, 0.6 + 0.4 * #row.w / (#whole - 2))
        end
        if quality and not (guessing and quality < 0.5) then
            table.insert(found, { row, quality, quality * (row.here == false and 0.3 or row.faint and 0.8 or 1), #name, number })
        end
    end
    table.sort(found, function(a, b)
        if a[3] ~= b[3] then
            return a[3] > b[3]
        elseif a[4] ~= b[4] then
            return a[4] < b[4]
        end
        return a[5] < b[5]
    end)
    -- what has little of the text says nothing beside what has all of it
    local out, quality, count = {}, {}, 0
    for i, entry in ipairs(found) do
        if entry[3] < found[1][3] * (found[1][2] >= 0.9 and 0.3 or 0.15) then
            break
        end
        count = i
        if i <= most then
            out[i] = entry[1]
            quality[entry[1]] = entry[3]
        end
    end
    return out, quality, count
end

-- what the text asks about the thing: a topic of WikiWords.wants, or nil
function WikiSearch.wants(text)
    local whole = ' ' .. table.concat(wordsOf(text), ' ') .. ' '
    for _, line in ipairs(WikiWords.wants) do
        for i = 2, #line do
            if whole:find(' ' .. line[i] .. ' ', 1, true) then
                return line[1]
            end
        end
    end
    return nil
end
