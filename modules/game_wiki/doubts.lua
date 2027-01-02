-- The first page of the Mythos Wiki, the questions players ask (faq.lua, a page
-- per topic) and the answers of the search box: the thing the text names, with
-- a button for each thing one may want to know about it, then the other items,
-- monsters, NPCs, spells, questions and guides it finds.

WikiFaq = {}

local WARM = '#e6c884'
local DIM = '#909090'

local T, P, english = WIKI_TEXT.T, WIKI_TEXT.P, WIKI_TEXT.english

local function inLanguage(pt, en)
    return english() and en ~= nil and en ~= '' and en or pt
end

local function pageId(topic)
    return 'faq-' .. topic.id
end

-- ---------------------------------------------------------------- the pages

local built -- the language the pages were made in

-- the topics as pages of the wiki's menu, and everything in the search
function WikiFaq.build()
    local language = english() and 'en' or 'pt'
    if built == language then
        return
    end
    built = language
    for i = #WIKI_GROUPS, 1, -1 do
        if WIKI_GROUPS[i].section == 'faq' then
            table.remove(WIKI_GROUPS, i)
        end
    end
    WikiSearch.clear()
    local first = {}
    local groups, byArea = {}, {}
    local rows = {}
    for _, topic in ipairs(WIKI_FAQ) do
        local id, title = pageId(topic), inLanguage(topic.t, topic.te)
        local area = inLanguage(topic.area, topic.areaEn)
        if not byArea[area] then
            byArea[area] = { section = 'faq', title = area, pages = {} }
            table.insert(groups, byArea[area])
        end
        table.insert(byArea[area].pages, id)
        WIKI_PAGES[id] = { menu = topic.menu and inLanguage(topic.menu, topic.menuEn) or title, title = title, blocks = { { 'faq', topic.items } } }
        for _, item in ipairs(topic.items) do
            WikiSearch.addQuestion(item, topic.t .. ' ' .. (topic.te or ''), id)
            if item.top then
                table.insert(first, item)
            end
        end
        table.insert(rows, { { title, WARM }, area, tostring(#topic.items), link = id })
    end
    table.sort(first, function(a, b) return a.top < b.top end)
    WIKI_PAGES.faq = {
        menu = P('Dúvidas', 'Questions'),
        title = P('Dúvidas', 'Questions'),
        blocks = {
            { 'table', widths = { 250, 200, 90 }, head = { P('Assunto', 'Topic'), P('Parte', 'Part'), P('Perguntas', 'Questions') }, rows = rows },
        },
    }
    table.insert(groups, 1, { section = 'faq', title = P('Dúvidas', 'Questions'), pages = { 'faq' } })
    for i, group in ipairs(groups) do
        table.insert(WIKI_GROUPS, i, group)
    end
    for _, group in ipairs(WIKI_GROUPS) do
        if group.section ~= 'faq' then
            for _, id in ipairs(group.pages) do
                WikiSearch.addPage(id, WIKI_PAGES[id])
            end
        end
    end
    WikiFaq.buildFirst(first)
end

-- the first page, the one of all the kinds of item, and the list of every guide
function WikiFaq.buildFirst(first)
    local asked = {}
    for i = 1, math.min(6, #first) do
        asked[i] = first[i]
    end
    WIKI_PAGES.inicio = {
        menu = P('Início', 'Start'), title = 'Mythos Wiki', plain = true,
        blocks = {
            { 'examples', english() and { 'who drops giant sword', 'dragon lord weakness', 'who buys demon shield' }
                or { 'quem dropa giant sword', 'fraqueza do dragon lord', 'espada de fogo' } },
            { 'cards', {
                { page = 'monsters', title = P('Monstros', 'Monsters'), text = P('Filtre por classe, fraqueza e pelo item que dropa.', 'Filter by class, weakness and the item they drop.'), outfit = 34 },
                { page = 'allitems', title = P('Itens', 'Items'), text = P('Armas, equipamentos, poções, runas e loot.', 'Weapons, equipment, potions, runes and loot.'), item = 3288 },
                { page = 'npcs', title = 'NPCs', text = P('Onde ficam e o que compram e vendem.', 'Where they are and what they buy and sell.'), outfit = 128, colors = { 78, 69, 58, 76 } },
                { page = 'spells', title = P('Magias', 'Spells'), text = P('Por vocação, com o cooldown e como aprender.', 'By vocation, with the cooldown and how to learn them.'), item = 3155 },
                { page = 'quests', title = 'Quests', text = P('As quests, os NPCs e o que dão.', 'The quests, their NPCs and what they give.'), item = 2854 },
                { page = 'hunts', title = 'Hunts', text = P('As hunts com teleporte, por level.', 'The hunts with a teleport, by level.'), outfit = 129, colors = { 95, 116, 121, 115 } },
                { page = 'items', title = P('Itens raros', 'Rare items'), text = P('De Communis a Mythicus, com bônus sorteados.', 'From Communis to Mythicus, with drawn bonuses.'), item = 3288, shader = 'Rarity - Legendary' },
                { page = 'mythos', title = P('Sistemas do Mythos', 'Mythos systems'), text = P('Tasks, Opus, Maestria, temporada, bosses e mais.', 'Tasks, Opus, Maestria, season, bosses and more.'), tier = 'obsidian' },
                { page = 'faq', title = P('Dúvidas', 'Questions'), text = P('Todas as perguntas, por assunto.', 'Every question, by topic.'), item = 2906 },
            } },
            { 'h', P('Mais perguntadas', 'Most asked') },
            { 'faq', asked },
            { 'links', { 'guides' }, small = true },
        },
    }
    WIKI_PAGES.allitems = { menu = P('Itens', 'Items'), title = P('Itens', 'Items'), blocks = { { 'cards', {
        { page = 'weapons', title = P('Armas', 'Weapons'), item = 3288 },
        { page = 'equipment', title = P('Equipamentos', 'Equipment'), item = 3381 },
        { page = 'supplies', title = P('Poções, runas e comida', 'Potions, runes and food'), item = 239 },
        { page = 'loot', title = 'Loot', item = 3043 },
        { page = 'otheritems', title = P('Outros itens', 'Other items'), item = 3003 },
        { page = 'imbuements', title = 'Imbuements', item = 3061 },
        { page = 'items', title = P('Itens raros', 'Rare items'), item = 3288, shader = 'Rarity - Legendary' },
        { page = 'forja', title = P('Forja', 'Forge'), item = 37110 },
        { page = 'caixas', title = P('Caixas', 'Chests'), item = 2472 },
    } } } }
    WIKI_PAGES.mythos.title = P('Sistemas do Mythos', 'Mythos systems')
    local blocks = {}
    for _, group in ipairs(WIKI_GROUPS) do
        if group.section ~= 'faq' then
            local pages = {}
            for _, id in ipairs(group.pages) do
                -- (the cards of the first page stand for these two)
                if id ~= 'home' and id ~= 'mythos' then
                    table.insert(pages, id)
                end
            end
            if #pages > 0 then
                table.insert(blocks, { 'h', group.title })
            end
            for at = 1, #pages, 3 do
                table.insert(blocks, { 'links', { pages[at], pages[at + 1], pages[at + 2] }, small = true })
            end
        end
    end
    WIKI_PAGES.guides = { menu = P('Todas as páginas', 'All the pages'), title = P('Todas as páginas', 'All the pages'), blocks = blocks }
end

-- ---------------------------------------------------------------- the search page

local SURE = 0.75 -- how well a name has to answer for the text to be about it
local ROWS = 60 -- of a kind, at most: who wants more types more
local FEW = 4 -- rows of a kind while the answers of every kind are on the page

-- at most `most` letters, cut between two words
local function cut(text, most)
    if #text <= most then
        return text
    end
    return (text:sub(1, most):gsub('%s+%S*$', ''):gsub('[%.,;:]+$', '')) .. '...'
end

-- the kinds of thing that have a name: how each one is found, drawn and opened
local KINDS
KINDS = {
    {
        key = 'items', name = { 'Itens', 'Items' }, source = function() return WikiItems end,
        id = function(row) return 'i:' .. row.id end,
        look = function(row) return { item = row.id } end,
        kind = function(row) return WikiItems.kindOf(row) end,
        line = function(row)
            local parts = {}
            if row.sum ~= '' then
                table.insert(parts, row.sum)
            end
            local from = WikiItems.sourcesOf(row)
            if from ~= '' then
                table.insert(parts, P('Vem de %s', 'From %s', from))
            end
            if row.value > 0 then
                table.insert(parts, P('NPC paga %s', 'NPC pays %s', WIKI_TEXT.num(row.value)))
            end
            return table.concat(parts, '. ')
        end,
    },
    {
        key = 'monsters', name = { 'Monstros', 'Monsters' }, source = function() return WikiMonsters end,
        id = function(row) return 'm:' .. row.name end,
        look = function(row) return row.look end,
        kind = function(row) return row.boss and 'Boss' or P('Monstro', 'Monster') end,
        line = function(row)
            if not row.here then
                return P('Não existe no nosso mapa.', 'It is not on our map.')
            end
            return P('Vida %s, XP %s', 'Health %s, XP %s', WIKI_TEXT.num(row.health), WIKI_TEXT.num(row.experience))
                .. (row.hunts > 0 and P('. Com teleporte na janela Hunts', '. With a teleport in the Hunts window') or '')
        end,
    },
    {
        key = 'npcs', name = { 'NPCs', 'NPCs' }, source = function() return WikiNpcs end,
        id = function(row) return 'n:' .. row.name end,
        look = function(row) return row.look end,
        kind = function() return 'NPC' end,
        line = function(row) return row.role ~= '' and row.role or row.town end,
    },
    {
        key = 'spells', name = { 'Magias', 'Spells' }, source = function() return WikiSpells end,
        id = function(row) return 's:' .. row.n end,
        look = function(row) return { spell = row.n } end,
        title = function(row) return WikiSpells.nameOf(row) end,
        kind = function() return P('Magia', 'Spell') end,
        line = function(row) return row.w .. (row.lv > 0 and P(', level %d', ', level %d', row.lv) or '') end,
    },
}

-- what each topic (WikiSearch.wants) is most often asked of: between an item
-- and a monster of the same words, the one asked about goes first
local ABOUT = { sell = 'items', buy = 'items', imbue = 'items', rare = 'items', stats = 'items', drop = 'items', weak = 'monsters', hunt = 'monsters', attacks = 'monsters' }

-- a thing found, ready to draw
local function thingOf(kind, row, quality)
    return {
        kind = kind, row = row, quality = quality, id = kind.id(row), look = kind.look(row),
        title = kind.title and kind.title(row) or row.name, tag = kind.kind(row), line = kind.line(row),
    }
end

local last -- the answer on the page: { text, best, topic, shows }

-- the best answer, for Enter: { id, part }
function WikiFaq.best(text)
    return last and last.text == text and last.best or nil
end

-- true if the answers on the page have a part of that page in them
function WikiFaq.shows(id)
    return last ~= nil and last.shows == id
end

-- a spell with a name of one word ("Food", "Haste") is rarely what the word asks
-- for, unless it is its own words ("exura")
local function loosen(rows, quality, text)
    local whole = WIKI_TEXT.plain(text)
    for _, row in ipairs(rows) do
        if not row.title:find(' ', 1, true) and WIKI_TEXT.plain(row.w) ~= whole then
            quality[row] = quality[row] * 0.8
        end
    end
end

function WikiFaq.results(text)
    local found = WikiSearch.find(text, 30, 30)
    local topic = WikiSearch.wants(text)
    local lists, best = {}, nil
    local most = 0
    for _, kind in ipairs(KINDS) do
        local rows, quality = kind.source().search(text, 400)
        if kind.key == 'spells' then
            loosen(rows, quality, text)
        end
        local list = { kind = kind, rows = {}, count = 0 }
        for _, row in ipairs(rows) do
            -- what nobody can get here only comes by its own name
            if not (row.faint or row.here == false) or quality[row] >= 0.25 and (kind.key == 'monsters' or quality[row] >= 0.7) then
                list.count = list.count + 1
                if list.count <= ROWS then
                    table.insert(list.rows, thingOf(kind, row, quality[row]))
                end
            end
        end
        local first = list.rows[1]
        if first then
            local score = first.quality + (ABOUT[topic] == kind.key and 0.1 or 0)
            if score > most then
                best, most = first, score
            end
            list.score = score
            table.insert(lists, list)
        end
    end
    -- the name of a thing opens the thing; a doubt opens its answer
    local named = best ~= nil and (best.quality >= SURE or not found.full and best.quality >= 0.3 or #found.faq + #found.pages == 0)
    -- a thing named outright: a question with only some of the words is noise
    if named and best.quality >= SURE then
        for _, hits in ipairs({ found.faq, found.pages }) do
            for i = #hits, 1, -1 do
                if not hits[i].all then
                    table.remove(hits, i)
                end
            end
        end
    end
    local whole = WIKI_TEXT.plain(text)
    local guide
    for _, hit in ipairs(found.pages) do
        local page = WIKI_PAGES[hit.page]
        if not guide and (WIKI_TEXT.plain(page.title) == whole or WIKI_TEXT.plain(page.menu) == whole) and not (named and best.quality >= 0.95) then
            guide, named = hit, false
        end
    end
    local blocks = {}
    last = { text = text, topic = topic }

    local function add(...)
        table.insert(blocks, { ... })
    end
    -- a kind of item by itself ("capacete"): all of them, in their list
    local words = WikiSearch.query(text).subject
    local kind = #words == 1 and WikiWords.kinds[words[1]]
    local title, many
    if kind then
        title, many = WikiItems.aboutKind(kind)
        kind = many > 1 and kind or nil
    end
    if kind then
        named, guide, best = true, nil, nil
        last.best = { kind = kind }
        for _, list in ipairs(lists) do
            list.score = list.score + (list.kind.key == 'items' and 2 or 0)
        end
        table.sort(lists, function(a, b) return a.score > b.score end)
        local first = lists[1] and lists[1].rows[1]
        add('finds', { { title = title, look = first and first.look, tag = P('Lista', 'List'), kind = kind,
            line = P('Os %d que existem no nosso mundo, com filtro por nome, level e valor.', 'The %d of our world, with filters by name, level and value.', many) } })
    elseif named then
        local parts = best.kind.source()
        local part = topic and parts.partFor and parts.partFor(best.row, topic) or nil
        last.best = { id = best.id, part = part }
        add('best', best, part)
        -- asked outright ("quem dropa giant sword"): the answer itself, here
        if part and best.quality >= SURE then
            last.shows = best.id
            local page = parts.page(best.id)
            local open = page.blocks[1][1] == 'p'
            for _, block in ipairs(page.blocks) do
                if block[1] == 'part' then
                    open = block[2] == part
                elseif open then
                    table.insert(blocks, block)
                end
            end
        end
    elseif guide then
        last.best = { id = guide.page }
        add('finds', { { id = guide.page, title = WIKI_PAGES[guide.page].title, tag = P('Guia', 'Guide'), line = cut(guide.text, 150) } })
    elseif found.faq[1] then
        last.best = { id = found.faq[1].page }
    end

    -- the other answers, a part per kind
    local function things(from, to)
        table.sort(lists, function(a, b) return a.score > b.score end)
        for i = from or 1, math.min(#lists, to or #lists) do
            local list = lists[i]
            local rows = {}
            for _, thing in ipairs(list.rows) do
                if not (named and thing == best) then
                    table.insert(rows, thing)
                end
            end
            if #rows > 0 then
                local count = list.count - (#list.rows - #rows)
                add('part', list.kind.key, P(list.kind.name[1], list.kind.name[2]), count)
                add('h', P(list.kind.name[1], list.kind.name[2]))
                add('finds', rows, list.kind.key)
            end
        end
    end
    local function doubts()
        if #found.faq > 0 then
            local items = {}
            for _, hit in ipairs(found.faq) do
                table.insert(items, hit.item)
            end
            add('part', 'faq', P('Dúvidas', 'Questions'), #items)
            add('h', P('Dúvidas', 'Questions'))
            table.insert(blocks, { 'faq', items, few = FEW, part = 'faq', open = not named and not guide })
        end
        local rows = {}
        for _, hit in ipairs(found.pages) do
            if not guide or hit.page ~= guide.page or hit.heading then
                table.insert(rows, { id = hit.page, heading = hit.heading, title = hit.heading or hit.title, tag = P('Guia', 'Guide'), line = cut(hit.text, 150) })
            end
        end
        if #rows > 0 then
            add('part', 'guides', P('Guias', 'Guides'), #rows)
            add('h', P('Guias', 'Guides'))
            add('finds', rows, 'guides')
        end
    end
    if kind then
        things(1, 1)
        doubts()
        things(2)
    elseif named then
        things()
        doubts()
    else
        doubts()
        things()
    end
    if #blocks == 0 then
        blocks = {
            { 'p', P('Nada com essas palavras. Tente uma palavra só, como "vender", "task" ou "sair", ou pergunte no canal Help.',
                'Nothing with these words. Try a single word, such as "sell", "task" or "leave", or ask in the Help channel.') },
            { 'h', P('Mais perguntadas', 'Most asked') },
            WIKI_PAGES.inicio.blocks[4],
        }
    end
    return { menu = '', title = '', plain = true, blocks = blocks }
end

-- ---------------------------------------------------------------- blocks

-- searches to click on, over the cards of the first page
function WIKI_BUILDERS.examples(parent, block)
    local row = g_ui.createWidget('WikiChips', parent)
    local label = g_ui.createWidget('WikiChipsLabel', row)
    label:setText(P('Experimente:', 'Try:'))
    label:setWidth(label:getTextSize().width + 4)
    local chips = {}
    for _, text in ipairs(block[2]) do
        table.insert(chips, { text, text })
    end
    WIKI_CHIPS(row, chips, nil, searchFor)
end

-- the picture of a thing: an item, a monster, an NPC or a spell
local function setPicture(frame, look)
    frame.item:setVisible(false)
    frame.creature:setVisible(false)
    frame.icon:setVisible(false)
    if not look then
        return false
    elseif look.item then
        frame.item:setVisible(true)
        frame.item:setItemId(look.item)
    elseif look.spell then
        frame.icon:setVisible(true)
        WikiSpells.setIcon(frame.icon, look.spell)
    else
        WikiMonsters.setLook(frame.creature, frame.item, look)
    end
    return true
end

-- the best answer: the thing, and a button for each thing to see about it
function WIKI_BUILDERS.best(parent, block)
    local thing, asked = block[2], block[3]
    local card = g_ui.createWidget('WikiBest', parent)
    setPicture(card.frame, thing.look)
    card.title:setText(thing.title)
    card.tag:setText(thing.tag)
    card.line:setText(thing.line)
    card.onClick = function() show(thing.id) end
    local source = thing.kind.source()
    local chips = { { 'all', P('Ver tudo', 'See all') } }
    for _, key in ipairs(source.partsOf and source.partsOf(thing.row) or {}) do
        table.insert(chips, { key, source.partName(key) })
    end
    if asked == 'imbue' then
        table.insert(chips, { asked, source.partName(asked) })
    end
    if #chips == 1 then
        card.chips:setVisible(false)
        card:setHeight(80)
        return
    end
    WIKI_CHIPS(card.chips, chips, asked, function(key) show(thing.id, nil, key ~= 'all' and key or nil) end)
end

function openThing(thing)
    if thing.kind and not thing.id then
        WikiItems.openKind(thing.kind)
    else
        show(thing.id, thing.heading, thing.part)
    end
end

-- rows of things found: { id, title, tag, line, look, heading }, ...
function WIKI_BUILDERS.finds(parent, block)
    local rows, part = block[2], block[3]
    local few = part and not WIKI_ALONE(part) and #rows > FEW + 1
    local box = g_ui.createWidget('WikiFinds', parent)
    for i, thing in ipairs(rows) do
        if few and i > FEW then
            break
        end
        local row = g_ui.createWidget(i % 2 == 0 and 'WikiFindEven' or 'WikiFind', box)
        if not setPicture(row, thing.look) then
            row.title:setMarginLeft(8)
        end
        row.title:setText(thing.title)
        row.tag:setText(thing.tag)
        row.line:setText(cut(thing.line, thing.look and 80 or 86))
        row.onClick = function() openThing(thing) end
    end
    if few then
        WIKI_MORE(parent, P('Ver mais', 'See more'), function() showPart(part) end)
    end
end

-- questions; a click opens the answer and the pages that say more
function WIKI_BUILDERS.faq(parent, block)
    local few = block.part and not WIKI_ALONE(block.part) and #block[2] > block.few + 1
    for i, item in ipairs(block[2]) do
        if few and i > block.few then
            WIKI_MORE(parent, P('Ver mais', 'See more'), function() showPart(block.part) end)
            break
        end
        local box = g_ui.createWidget('WikiDoubt', parent)
        box.question.text:setText(inLanguage(item.q, item.qe))
        box.question:setHeight(box.question.text:getHeight() + 10)
        local opened
        local function toggle()
            opened = not opened
            box.question.sign:setText(opened and '-' or '+')
            box.question:setChecked(opened)
            if not opened then
                while box:getChildCount() > 1 do
                    box:getChildByIndex(2):destroy()
                end
                return
            end
            g_ui.createWidget('WikiAnswer', box):setText(inLanguage(item.a, item.ae))
            if item.to and #item.to > 0 then
                WIKI_BUILDERS.links(box, { 'links', item.to, small = true })
            end
        end
        box.question.onClick = toggle
        if block.open and i == 1 then
            toggle()
        end
    end
end
