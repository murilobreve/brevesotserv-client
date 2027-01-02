-- Mythos Wiki: one window, a search box and the page under it. The text and
-- numbers of the guides live in pages.lua; this file builds the window.
-- A page of a thing (item, monster, NPC) comes in parts, and the row of
-- buttons under its title shows one of them alone: who drops it, its loot.

local window
local current
local history = {}
local partOf = {} -- page id -> the part chosen in it (nil: all of them)
local drawing -- the part of the page being drawn

local HOME = 'inicio' -- doubts.lua

-- what is typed in the search box: its answers are the page 'search'
local RESULTS = 'search'
local searchText = ''
local searchEvent
local beforeSearch -- the page that was open when the search began

local BAND_BAR = 158

-- the section a search answer opens: its heading, and the widget of it
local goTo, goToWidget

-- The client's bitmap fonts are cp1252: pages.lua is written in UTF-8, so
-- every string is turned into latin-1 once, when the module loads.
local function latin1(text)
    return (text:gsub('([\194\195])([\128-\191])', function(lead, cont)
        return string.char((lead:byte() - 194) * 64 + cont:byte())
    end))
end

local function convertAll(value)
    for key, v in pairs(value) do
        if type(v) == 'string' then
            value[key] = latin1(v)
        elseif type(v) == 'table' then
            convertAll(v)
        end
    end
end

-- search ignores accents: "bonus" finds "bônus"
local PLAIN = {}
for from, to in pairs({ ['àáâãä'] = 'a', ['éêè'] = 'e', ['íì'] = 'i', ['óôõò'] = 'o', ['úùü'] = 'u', ['ç'] = 'c' }) do
    for _, ch in ipairs({ latin1(from):byte(1, -1) }) do
        PLAIN[string.char(ch)] = to
    end
end

local function plain(text)
    -- the capitals of latin-1 are 32 below their small letters
    text = text:gsub('[\192-\222]', function(ch) return string.char(ch:byte() + 32) end)
    return (text:lower():gsub('[\192-\255]', function(ch) return PLAIN[ch:lower()] or PLAIN[ch] or ch end))
end

local function T(text, ...)
    return string.format(latin1(text), ...)
end

-- 12639 -> "12.639"
local function num(n)
    local digits = tostring(math.floor(math.abs(tonumber(n) or 0)))
    local out = digits:reverse():gsub('(%d%d%d)', '%1.'):reverse():gsub('^%.', '')
    return ((tonumber(n) or 0) < 0 and '-' or '') .. out
end

local function titleCase(text)
    return (tostring(text or ''):gsub("(%a)([%w']*)", function(first, rest) return first:upper() .. rest end))
end

local function english()
    local locale = modules.client_locales and modules.client_locales.getCurrentLocale()
    return locale ~= nil and locale.name ~= 'pt'
end

-- a text of the window in the player's language
local function P(pt, en, ...)
    return T(english() and en or pt, ...)
end

-- for monsters.lua, items.lua, npcs.lua and spells.lua (pages built from
-- what the server sends)
WIKI_TEXT = { T = T, P = P, english = english, latin1 = latin1, plain = plain, num = num, titleCase = titleCase }

-- the wiki's server answers (extended opcode 134, registered by monsters.lua):
-- action -> function(data)
WIKI_HANDLERS = {}

function WIKI_REQUEST(data)
    local protocol = g_game.getProtocolGame()
    if protocol then
        protocol:sendExtendedJSONOpcode(134, data)
    end
end

-- ---------------------------------------------------------------- helpers

-- a page of pages.lua, or one built from the server's data: a monster
-- ("m:<name>", monsters.lua), an item ("i:<id>", items.lua), an NPC
-- ("n:<name>", npcs.lua) or a spell ("s:<name>", spells.lua)
local function pageOf(id)
    if type(id) ~= 'string' then
        return nil
    end
    local prefix = id:sub(1, 2)
    if prefix == 'm:' then
        return WikiMonsters.page(id)
    elseif prefix == 'i:' then
        return WikiItems.page(id)
    elseif prefix == 'n:' then
        return WikiNpcs.page(id)
    elseif prefix == 's:' then
        return WikiSpells.page(id)
    elseif id == RESULTS then
        return searchText ~= '' and WikiFaq.results(searchText) or nil
    end
    return WIKI_PAGES[id]
end

local function groupOf(id)
    local prefix = id:sub(1, 2)
    if prefix == 'm:' then
        id = 'monsters'
    elseif prefix == 'i:' then
        id = WikiItems.listPageOf(id)
    elseif prefix == 'n:' then
        id = 'npcs'
    elseif prefix == 's:' then
        id = 'spells'
    end
    for _, group in ipairs(WIKI_GROUPS) do
        for _, pageId in ipairs(group.pages) do
            if pageId == id then
                return group
            end
        end
    end
end

local function cellText(cell)
    if type(cell) == 'table' then
        return cell[1], cell[2]
    end
    return tostring(cell or ''), nil
end

local function previewCreature(widget, tier)
    widget:setOutfit({ type = tier.outfit })
    local creature = widget:getCreature()
    if not creature then
        return
    end
    creature:setDirection(Directions.South)
    if tier.shader then
        creature:setShader(tier.shader)
    end
    if tier.effect and g_attachedEffects then
        local effect = g_attachedEffects.getById(tier.effect)
        if effect then
            creature:attachEffect(effect)
        end
    end
end

-- ---------------------------------------------------------------- blocks

local builders = {}
WIKI_BUILDERS = builders

-- true while that part is drawn alone: a long list shows all it has
function WIKI_ALONE(key)
    return drawing == key
end

-- the button under a list that shows only its first rows
function WIKI_MORE(parent, text, onClick)
    local links = g_ui.createWidget('WikiSmallLinks', parent)
    local button = g_ui.createWidget('WikiLinkButton', links)
    button:setText(text)
    button:setWidth(button:getTextSize().width + 24)
    button.onClick = onClick
end

-- a row of buttons: { { key, text }, ... }, the chosen one pressed
function WIKI_CHIPS(parent, chips, chosen, onPick)
    for _, chip in ipairs(chips) do
        local button = g_ui.createWidget('WikiChip', parent)
        button:setText(chip[2])
        button:setWidth(button:getTextSize().width + 16)
        button:setChecked(chip[1] == chosen)
        button.onClick = function() onPick(chip[1]) end
    end
end

function builders.lead(parent, block)
    g_ui.createWidget('WikiLead', parent):setText(block[2])
end

function builders.p(parent, block)
    g_ui.createWidget('WikiText', parent):setText(block[2])
end

function builders.h(parent, block)
    local heading = g_ui.createWidget('WikiHeading', parent)
    heading:setText(block[2])
    if goTo == block[2] then
        goToWidget = heading
    end
end

function builders.note(parent, block)
    local note = g_ui.createWidget('WikiNote', parent)
    note.text:setText(block[2])
    note:setHeight(note.text:getHeight() + 12)
end

function builders.table(parent, block)
    local tbl = g_ui.createWidget('WikiTable', parent)
    local widths = block.widths
    if block.head then
        local head = g_ui.createWidget('WikiTableHead', tbl)
        local x = 0
        for i, text in ipairs(block.head) do
            local cell = g_ui.createWidget('WikiHeadCell', head)
            cell:addAnchor(AnchorTop, 'parent', AnchorTop)
            cell:addAnchor(AnchorBottom, 'parent', AnchorBottom)
            cell:addAnchor(AnchorLeft, 'parent', AnchorLeft)
            cell:setMarginLeft(x)
            cell:setWidth(widths[i])
            cell:setText(text)
            x = x + widths[i]
        end
    end
    for r, row in ipairs(block.rows) do
        local line = g_ui.createWidget(r % 2 == 0 and 'WikiTableRowEven' or 'WikiTableRow', tbl)
        local x, height = 0, 18
        for i = 1, #widths do
            local text, color = cellText(row[i])
            local cell = g_ui.createWidget('WikiCell', line)
            cell:addAnchor(AnchorTop, 'parent', AnchorTop)
            cell:addAnchor(AnchorLeft, 'parent', AnchorLeft)
            cell:setMarginLeft(x)
            cell:setWidth(widths[i])
            cell:setText(i == 1 and bonusInLanguage(text) or text)
            if color then
                cell:setColor(color)
            end
            height = math.max(height, cell:getHeight())
            x = x + widths[i]
        end
        line:setHeight(height)
        if row.link then
            line:setTooltip(T('Abrir %s', cellText(row[1])))
            line.onClick = function() show(row.link, row.section) end
        end
    end
end

function builders.tierstrip(parent)
    local strip = g_ui.createWidget('WikiStrip', parent)
    for _, key in ipairs(WIKI_TIER_ORDER) do
        local tier = WIKI_TIERS[key]
        local cell = g_ui.createWidget('WikiStripCell', strip)
        -- the same monster under each tier, so only the tier changes
        previewCreature(cell.creature, { outfit = 25, shader = tier.shader })
        cell.name:setText(tier.name)
        cell.name:setColor(tier.color)
        cell.chance:setText(T('%s das mortes', tier.chance))
        cell.onClick = function() show(key) end
    end
end

function builders.tier(parent, block)
    local tier = WIKI_TIERS[block[2]]
    local card = g_ui.createWidget('WikiTierCard', parent)
    previewCreature(card.stage.creature, tier)
    card.monster:setText(T('%s %s', tier.name, tier.monster))
    card.chance:setText(tier.chance)
    card.chance:setColor(tier.color)
    card.chanceText:setText(T('das mortes de monstros comuns voltam como %s.', tier.name))
    local stats = {
        { T('Vida'), tier.hp }, { T('Loot'), tier.loot },
        { T('Ataque'), tier.attack }, { T('Rolagens extras'), tier.rolls },
        { T('Ouro'), tier.gold }, { T('Itens raros'), tier.affix },
        { T('Experiência'), tier.xp }, { T('Caveira'), tier.skull },
    }
    for _, stat in ipairs(stats) do
        local box = g_ui.createWidget('WikiStat', card.stats)
        box.key:setText(stat[1])
        box.value:setText(stat[2])
    end
    card.arrival:setText(T('Chegada: %s', tier.arrival))
end

function builders.grades(parent)
    for _, grade in ipairs(WIKI_GRADES) do
        local row = g_ui.createWidget('WikiGradeRow', parent)
        row.frame:setImageClip({ x = grade.frame * 34, y = 0, width = 34, height = 34 })
        row.frame.item:setItemId(grade.item)
        local item = row.frame.item:getItem()
        if item and grade.shader then
            item:setShader(grade.shader)
        end
        row.name:setText(grade.name)
        row.name:setColor(grade.color)
        if grade.minBonuses and grade.minBonuses < grade.bonuses then
            row.bonuses:setText(T('%d a %d bônus', grade.minBonuses, grade.bonuses))
        else
            row.bonuses:setText(grade.bonuses == 1 and T('1 bônus') or T('%d bônus', grade.bonuses))
        end
        row.band:setText(grade.band)
        local from, to = grade.band:match('(%d+)%% a (%d+)%%')
        from, to = tonumber(from) or 0, tonumber(to) or 100
        row.bar.fill:setMarginLeft(1 + math.floor(BAND_BAR * from / 100))
        row.bar.fill:setWidth(math.max(2, math.floor(BAND_BAR * (to - from) / 100)))
        row.bar.fill:setBackgroundColor(grade.color)
        row.bar:setTooltip(T('Os valores saem entre %s do mínimo e do máximo de cada bônus.', grade.band))
        -- a real roll of this grade, under its row
        if grade.example then
            local example = g_ui.createWidget('WikiText', parent)
            example:setText(T('Exemplo: %s %s: %s', grade.example[1], grade.name, grade.example[2]))
            example:setColor(grade.color)
        end
    end
end

function builders.links(parent, block)
    local names = {}
    for _, id in ipairs(block[2]) do
        local prefix, name = id:sub(1, 2), nil
        if prefix == 'i:' then
            name = WikiItems.nameOf(tonumber(id:sub(3)) or 0)
        elseif prefix == 'n:' or prefix == 'm:' or prefix == 's:' then
            name = id:sub(3)
        elseif WIKI_PAGES[id] then
            name = WIKI_PAGES[id].menu
        end
        if name then
            table.insert(names, { id, name })
        end
    end
    if #names == 0 then
        return
    end
    local links = g_ui.createWidget(block.small and 'WikiSmallLinks' or 'WikiLinks', parent)
    for _, entry in ipairs(names) do
        local button = g_ui.createWidget('WikiLinkButton', links)
        button:setText(entry[2])
        button.onClick = function() show(entry[1]) end
    end
end

-- big links with a picture: { page, title, text, outfit | item (+ shader) | tier }
function builders.cards(parent, block)
    local grid = g_ui.createWidget('WikiCards', parent)
    for _, card in ipairs(block[2]) do
        if WIKI_PAGES[card.page] then
            local widget = g_ui.createWidget('WikiCard', grid)
            widget.title:setText(card.title or WIKI_PAGES[card.page].menu)
            widget:setTooltip(card.text or '')
            if card.tier and WIKI_TIERS[card.tier] then
                widget.creature:setVisible(true)
                previewCreature(widget.creature, WIKI_TIERS[card.tier])
            elseif card.outfit then
                widget.creature:setVisible(true)
                widget.creature:setOutfit({ type = card.outfit, head = card.colors and card.colors[1] or 0, body = card.colors and card.colors[2] or 0,
                    legs = card.colors and card.colors[3] or 0, feet = card.colors and card.colors[4] or 0 })
                local creature = widget.creature:getCreature()
                if creature then
                    creature:setDirection(Directions.South)
                end
            elseif card.item then
                widget.item:setVisible(true)
                widget.item:setItemId(card.item)
                local item = widget.item:getItem()
                if item and card.shader then
                    item:setShader(card.shader)
                end
            end
            widget.onClick = function() show(card.page) end
        end
    end
end

-- ---------------------------------------------------------------- window

-- (below)
local render

-- the blocks to draw: what comes before the first part is always there, and
-- of the parts only the chosen one. Also the parts, for the row of buttons.
local function partsOf(page, chosen)
    local parts, blocks, open = {}, {}, true
    local has = false
    for _, block in ipairs(page.blocks) do
        has = has or (block[1] == 'part' and block[2] == chosen)
    end
    chosen = has and chosen or nil
    for _, block in ipairs(page.blocks) do
        if block[1] == 'part' then
            table.insert(parts, { block[2], block[4] and string.format('%s %s', block[3], num(block[4])) or block[3] })
            open = chosen == nil or chosen == block[2]
        elseif open then
            table.insert(blocks, block)
        end
    end
    return parts, blocks, chosen
end

local function drawChips(id, parts, chosen)
    local row = window.chips
    row:destroyChildren()
    row:setVisible(#parts > 1)
    row:setHeight(#parts > 1 and 22 or 0)
    row:setMarginTop(#parts > 1 and 6 or 0)
    if #parts > 1 then
        table.insert(parts, 1, { 'all', P('Tudo', 'All') })
        WIKI_CHIPS(row, parts, chosen or 'all', function(key)
            partOf[id] = key ~= 'all' and key or nil
            render(id)
        end)
    end
end

render = function(id)
    local page = pageOf(id)
    local group = groupOf(id)
    local parts, blocks, chosen = partsOf(page, partOf[id])
    -- the search and its answers need no title: the box says it
    window.head:setVisible(not page.plain)
    window.head:setHeight(page.plain and 0 or 42)
    window.head.group:setText(group and group.title or '')
    window.head.title:setText(page.title)
    drawChips(id, parts, chosen)
    window.page:destroyChildren()
    drawing = chosen
    for _, block in ipairs(blocks) do
        local builder = builders[block[1]]
        if builder then
            builder(window.page, block)
        end
    end
    drawing = nil
    window.pageScroll:setValue(0)
    if goToWidget then
        -- the heights of the page are only known after its layout
        local widget = goToWidget
        goToWidget = nil
        scheduleEvent(function()
            if window and not widget:isDestroyed() then
                window.pageScroll:setValue(math.max(0, widget:getY() - window.page:getY() + window.pageScroll:getValue()))
            end
        end, 60)
    end
    goTo = nil
    window.backButton:setEnabled(#history > 0)
    window.homeButton:setEnabled(id ~= HOME)
end

-- heading: the section to open the page at (a search's answer); part: the one
-- of its parts to show alone ('drop', 'loot')
function show(id, heading, part)
    id = pageOf(id) and id or current or HOME
    goTo = heading
    if not window then
        window = g_ui.displayUI('wiki')
        WikiFaq.build()
        g_keyboard.bindKeyPress('Enter', openBest, window.searchEdit)
        window.backButton:setText(P('Voltar', 'Back'))
        window.homeButton:setText(P('Início', 'Start'))
    end
    if current and current ~= id then
        table.insert(history, current)
    end
    current = id
    partOf[id] = part
    render(id)
    window:show()
    window:raise()
    window:focus()
end

-- one part of the open page alone
function showPart(key)
    partOf[current] = key
    render(current)
end

-- the server answered: draw the page again if it is the one open, or the one
-- the search's answer shows a part of
function refresh(id)
    if window and (current == id or (current == RESULTS and WikiFaq.shows(id))) then
        local scroll = window.pageScroll:getValue()
        render(current)
        window.pageScroll:setValue(scroll)
    end
end

function isOpen(id)
    return window ~= nil and (current == id or (current == RESULTS and WikiFaq.shows(id)))
end

-- the first page, with the box clean
function home()
    clearSearch()
    history = {}
    current = nil
    show(HOME)
    window.searchEdit:focus()
end

-- Enter in the box: the best answer, at the part that was asked for
function openBest()
    runSearch()
    local best = current == RESULTS and WikiFaq.best(searchText)
    if best then
        openThing(best)
    end
end

-- the x of the box
function emptySearch()
    window.searchEdit:setText('')
    runSearch()
    window.searchEdit:focus()
end

-- writes in the box and answers at once (an example of the first page)
function searchFor(text)
    window.searchEdit:setText(text)
    window.searchEdit:setCursorPos(#text)
    window.searchEdit:focus()
    runSearch()
end

-- the open page back to its top (the creature list's pages)
function scrollTop()
    if window then
        window.pageScroll:setValue(0)
    end
end

-- draw the open page again if its id starts with `prefix` (a list it uses
-- arrived: monster looks on an item page, the spells)
function refreshCurrent(prefix)
    if window and current and current:sub(1, #prefix) == prefix then
        refresh(current)
    end
end

function back()
    local id = table.remove(history)
    -- a search whose text is gone has no page to go back to
    while id == RESULTS and searchText == '' do
        id = table.remove(history)
    end
    if id and window then
        current = id
        render(id)
    end
end

function hide()
    if window then
        window:destroy()
        window = nil
    end
    history = {}
    partOf = {}
    searchText = ''
    if searchEvent then
        removeEvent(searchEvent)
        searchEvent = nil
    end
    if current == RESULTS then
        current = beforeSearch
    end
end

function toggle()
    if window and window:isVisible() then
        hide()
    else
        show(current)
        window.searchEdit:focus()
    end
end

-- the text in the box goes away without a key pressed
function clearSearch()
    searchText = ''
    if window and window.searchEdit:getText() ~= '' then
        window.searchEdit:setText('')
    end
end

function runSearch()
    if searchEvent then
        removeEvent(searchEvent)
        searchEvent = nil
    end
    if not window then
        return
    end
    local text = window.searchEdit:getText():trim()
    if #text < 2 then
        text = ''
    end
    if text == searchText then
        return
    end
    searchText = text
    partOf[RESULTS] = nil
    if text == '' then
        if current == RESULTS then
            current = nil
            show(beforeSearch or HOME)
        end
    elseif current == RESULTS then
        refresh(RESULTS)
        window.pageScroll:setValue(0)
    else
        beforeSearch = current
        show(RESULTS)
    end
end

-- the box: the answer comes when the typing stops for a moment
function onSearch()
    if not window then
        return
    end
    window.searchClear:setVisible(window.searchEdit:getText() ~= '')
    if searchEvent then
        removeEvent(searchEvent)
    end
    searchEvent = scheduleEvent(runSearch, 180)
end

-- a list arrived (monsters, items, NPCs, spells) while something was typed
-- in the search box
function searchAgain()
    if window and searchText ~= '' then
        refresh(RESULTS)
    end
end

-- ---------------------------------------------------------------- module

local wikiButton

local function onGameStart()
    if not wikiButton and modules.game_brevespanel then
        wikiButton = modules.game_brevespanel.addFeature('wiki', toggle)
    end
    if not wikiButton and modules.game_mainpanel then
        wikiButton = modules.game_mainpanel.addToggleButton('wikiButton', tr('Mythos Wiki'),
            '/game_wiki/images/button', toggle, false, 30)
    end
end

local function onGameEnd()
    hide()
    WikiMonsters.reset()
    WikiItems.reset()
    WikiNpcs.reset()
    WikiSpells.reset()
    WikiSystems.reset()
end

function init()
    if not WIKI_CONVERTED then
        convertAll(WIKI_GRADES)
        convertAll(WIKI_TIERS)
        convertAll(WIKI_GROUPS)
        convertAll(WIKI_PAGES)
        convertAll(WIKI_SECTIONS)
        convertAll(WIKI_FAQ)
        WIKI_CONVERTED = true
    end
    WikiFaq.build()
    WikiMonsters.init()
    WikiItems.reset()
    WikiNpcs.reset()
    WikiSpells.reset()
    WikiSystems.reset()
    connect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
    if g_game.isOnline() then
        onGameStart()
    end
end

function terminate()
    disconnect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
    hide()
    WikiMonsters.terminate()
    if wikiButton then
        wikiButton:destroy()
        wikiButton = nil
    end
end
