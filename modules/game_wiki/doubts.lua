-- The "Dúvidas" part of the Mythos Wiki: the questions players ask (faq.lua),
-- a page per topic, and the page of the search box, with the answers first and
-- then the pages, creatures, items, NPCs and spells the text finds.

WikiFaq = {}

local WARM = '#e6c884'
local DIM = '#909090'

local T = WIKI_TEXT.T

local function english()
    local locale = modules.client_locales and modules.client_locales.getCurrentLocale()
    return locale ~= nil and locale.name ~= 'pt'
end

local function P(pt, en, ...)
    return T(english() and en or pt, ...)
end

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
    WikiFaq.forget()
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
        menu = P('Mais perguntadas', 'Most asked'),
        title = P('Dúvidas', 'Questions'),
        blocks = {
            { 'lead', P('Escreva a sua dúvida na busca, do jeito que você falaria: "onde compro comida", "como saio do evento", "pot de mana".',
                'Type your question in the search box the way you would say it: "where to buy food", "how to leave the event", "mana pot".') },
            { 'faq', first },
            { 'h', P('Todos os assuntos', 'All the topics') },
            { 'table', widths = { 250, 200, 90 }, head = { P('Assunto', 'Topic'), P('Parte', 'Part'), P('Perguntas', 'Questions') }, rows = rows },
        },
    }
    table.insert(groups, 1, { section = 'faq', title = P('Início', 'Start'), pages = { 'faq' } })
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
end

-- ---------------------------------------------------------------- the search page

local lastText, lastFound

function WikiFaq.forget()
    lastText, lastFound = nil, nil
end

local function find(text)
    if lastText ~= text then
        lastText, lastFound = text, WikiSearch.find(text, 6, 6)
    end
    return lastFound
end

-- the pages of the menu that have the text: { page id -> true }
function WikiFaq.pagesOf(text)
    local found, pages = find(text), {}
    for _, hit in ipairs(found.faq) do
        pages[hit.page] = true
    end
    for _, hit in ipairs(found.pages) do
        pages[hit.page] = true
    end
    return pages
end

-- at most `most` letters, cut between two words
local function cut(text, most)
    if #text <= most then
        return text
    end
    return (text:sub(1, most):gsub('%s+%S*$', ''):gsub('[%.,;:]+$', '')) .. '...'
end

local function nameTables(text)
    local tables, exact = {}, false
    local whole = WIKI_TEXT.plain(text)
    local function add(title, rows, line)
        if #rows == 0 then
            return
        end
        local lines = {}
        for _, row in ipairs(rows) do
            exact = exact or (row.title or row.words) == whole
            table.insert(lines, line(row))
        end
        table.insert(tables, { 'h', title })
        table.insert(tables, { 'table', widths = { 180, 360 }, rows = lines })
    end
    add(P('NPCs', 'NPCs'), WikiNpcs.search(text, 5), function(row)
        return { { row.name, WARM }, cut(row.role ~= '' and row.role or row.town, 150), link = 'n:' .. row.name }
    end)
    add(P('Itens', 'Items'), WikiItems.search(text, 8), function(row)
        local from = WikiItems.sourcesOf(row)
        return { { row.name, WARM }, from ~= '' and P('Vem de: %s. Clique para ver quem dropa, quem vende e o preço.', 'From: %s. Click to see who drops it, who sells it and the price.', from)
            or P('Clique para ver os detalhes.', 'Click for the details.'), link = 'i:' .. row.id }
    end)
    add(P('Monstros', 'Monsters'), WikiMonsters.search(text, 6), function(row)
        if not row.here then
            return { row.name, { P('Não existe no nosso mapa.', 'It is not on our map.'), DIM }, link = 'm:' .. row.name }
        end
        local parts = { P('Vida %s, XP %s', 'Health %s, XP %s', WIKI_TEXT.num(row.health), WIKI_TEXT.num(row.experience)) }
        if row.hunts > 0 then
            table.insert(parts, P('com teleporte na janela Hunts', 'with a teleport in the Hunts window'))
        end
        return { { row.name, WARM }, table.concat(parts, ', ') .. '.', link = 'm:' .. row.name }
    end)
    add(P('Magias', 'Spells'), WikiSpells.search(text, 5), function(row)
        return { { WikiSpells.nameOf(row), WARM }, row.w .. (row.lv > 0 and P(', level %d', ', level %d', row.lv) or ''), link = 's:' .. row.n }
    end)
    return tables, exact
end

function WikiFaq.results(text)
    local found = find(text)
    local names, exact = nameTables(text)
    local answers = {}
    if #found.faq > 0 then
        local items = {}
        for _, hit in ipairs(found.faq) do
            table.insert(items, hit.item)
        end
        table.insert(answers, { 'faq', items })
    end
    if #found.pages > 0 then
        local rows = {}
        for _, hit in ipairs(found.pages) do
            table.insert(rows, { { hit.heading or hit.title, WARM }, cut(hit.text, 170), link = hit.page, section = hit.heading })
        end
        table.insert(answers, { 'h', P('Nas páginas da Wiki', 'On the pages of the Wiki') })
        table.insert(answers, { 'table', widths = { 180, 360 }, rows = rows })
    end
    local blocks = {}
    local function put(list)
        for _, block in ipairs(list) do
            table.insert(blocks, block)
        end
    end
    -- the name of a thing opens the thing; a doubt opens its answer
    if exact or (#names > 0 and not found.full) then
        put(names)
        put(answers)
    else
        put(answers)
        put(names)
    end
    if #blocks == 0 then
        blocks = {
            { 'p', P('Nada com essas palavras. Tente uma palavra só, como "vender", "task" ou "sair", ou pergunte no canal Help.',
                'Nothing with these words. Try a single word, such as "sell", "task" or "leave", or ask in the Help channel.') },
            { 'h', P('Mais perguntadas', 'Most asked') },
            WIKI_PAGES.faq.blocks[2],
        }
    end
    return { menu = '', title = P('Busca: %s', 'Search: %s', cut(text, 40)), blocks = blocks }
end

-- ---------------------------------------------------------------- blocks

-- questions with their answers and the pages that say more
function WIKI_BUILDERS.faq(parent, block)
    for _, item in ipairs(block[2]) do
        g_ui.createWidget('WikiQuestion', parent):setText(inLanguage(item.q, item.qe))
        g_ui.createWidget('WikiText', parent):setText(inLanguage(item.a, item.ae))
        if item.to and #item.to > 0 then
            WIKI_BUILDERS.links(parent, { 'links', item.to, small = true })
        end
    end
end
