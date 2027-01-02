-- Item card: a look at an item, or the mouse resting on one in a backpack or
-- slot, shows the item as a card in the website's colours instead of a line
-- of green text: the name and grade, the element tags, the stats, each
-- rarity bonus with a bar for how good its roll is, the requirements and who
-- found it. The server describes the item (scripts/item_card/item_card.lua);
-- this module draws it.
--
-- Opcode OPCODE, JSON both ways:
--   server -> client { action = 'card', mode = 'look' | 'hover', key, card }
--   client -> server { action = 'hover', key, id, pos = { x, y, z } }

local OPCODE = 128

-- 'both': on a look and on hover; 'look': on a look only; 'off': the old
-- green text (Interface, in the Menu Mythos)
local MODE_SETTING = 'itemcard_mode'

local HOVER_DELAY = 220 -- ms the mouse rests on an item before its card shows
local SCRUB_WINDOW = 400 -- ms after a card closes when the next shows at once
local LOOK_TEXT_WINDOW = 1500 -- ms a look card takes the place of its look text
local LOOK_DISMISS_DISTANCE = 280 -- px the mouse may move away from a look card
local CACHE_TTL = 10000

local GRADES = {
    uncommon = '#63c08a',
    rare = '#4f8fe8',
    epic = '#a679e6',
    legendary = '#e2a443',
    mythic = '#e8e4ff',
    -- a unique item (the server's scripts/rarity/unique.lua): not a grade,
    -- its own ember
    unique = '#ff6a2c',
}

local INK = '#f3ead9'
local DIM = '#909090'
local STONE = '#707070'
local PLAIN_BAR = '#707070'
local GOOD = '#78d04c'
local BAD = '#d2442f'
local WARN = '#f0a030'
-- the server's line on a rarity item out of charge (Rarity.SPENT_LINE)
local SPENT_LINE = 'Out of charge: its bonuses come back when it is recharged.'
-- the Store's training weapons (the server writes it on them)
local FAST_TRAINING_LINE = 'Store weapon: trains twice as fast and gives 15% more skill.'

-- the card's own words in Portuguese: the locale file translates some of
-- them as verbs ("Attack" is "Atacar" on a button)
local PT = {
    ['Store weapon: trains twice as fast and gives 15% more skill.'] = 'Arma da Loja: treina 2x mais rápido e dá 15% mais skill.',
    ['Out of charge: its bonuses come back when it is recharged.'] = 'Sem carga: os bônus voltam quando você recarregar.',
    ['Attack'] = 'Ataque',
    ['Hands'] = 'Mãos',
    ['Two-handed'] = 'Duas mãos',
    ['One-handed'] = 'Uma mão',
    ['Defence'] = 'Defesa',
    ['Armor'] = 'Armadura',
    ['Range'] = 'Alcance',
    ['Hit Chance'] = 'Chance de acerto',
    ['Volume'] = 'Volume',
    ['Protection'] = 'Proteção',
    ['Reflection'] = 'Reflexo de dano',
    ['Magic Shield'] = 'Escudo mágico',
    ['Perfect Shot'] = 'Tiro perfeito',
    ['Cleave'] = 'Cleave',
    ['Spell'] = 'Magia',
    ['Speed'] = 'Velocidade',
    ['Magic level'] = 'Magic level',
    ['Sword fighting'] = 'Espada',
    ['Axe fighting'] = 'Machado',
    ['Club fighting'] = 'Clava',
    ['Distance fighting'] = 'Distância',
    ['Fist fighting'] = 'Punhos',
    ['Shielding'] = 'Escudo',
    ['Fishing'] = 'Pesca',
    ['Critical hit chance'] = 'Chance de crítico',
    ['Critical extra damage'] = 'Dano crítico',
    ['Life leech'] = 'Roubo de vida',
    ['Mana leech'] = 'Roubo de mana',
    ['Faster regeneration'] = 'Regeneração rápida',
    ['Rarity bonuses'] = 'Bônus de raridade',
    ['Details'] = 'Detalhes',
    ['Requires'] = 'Requer',
    ['Imbuements'] = 'Imbuements',
    ['Weight'] = 'Peso',
    ['Charges'] = 'Cargas',
    ['Level'] = 'Level',
    ['Magic Level'] = 'Magic level',
    ['Premium'] = 'Premium',
    ['PERFECT'] = 'PERFEITO',
    ['Found by'] = 'Achado por',
    ['Unique effect'] = 'Efeito único',
    ['and'] = 'e',
    ["Bonuses +%d%% in its finder's hands"] = 'Bônus +%d%% nas mãos de quem achou',
    ['With your +%d%% for finding it'] = 'Já com os seus +%d%% por ter achado',
    -- the flat bonuses as the server names them (RarityConfig.flatPhrases)
    ['%s damage on every hit and spell'] = '%s de dano em cada golpe e magia',
    ['%s damage from every monster hit'] = '%s no dano de cada golpe de monstro',
    ['(%s at your level, all of it from level %d)'] = '(%s no seu level, inteiro a partir do level %d)',
    ['(%s at your level)'] = '(%s no seu level)',
    ['Classification'] = 'Classificação',
    ['%d free slot'] = '%d espaço livre',
    ['%d free slots'] = '%d espaços livres',
}

-- the fonts draw one glyph per byte (Latin-1); this file and the server's
-- JSON are UTF-8, so every text is turned into Latin-1 once
local function latin1(text)
    return (tostring(text):gsub('[\194\195][\128-\191]', function(pair)
        local a, b = pair:byte(1, 2)
        return string.char((a - 194) * 64 + b)
    end))
end

local function convertStrings(value)
    for key, v in pairs(value) do
        if type(v) == 'string' then
            value[key] = latin1(v)
        elseif type(v) == 'table' then
            convertStrings(v)
        end
    end
    return value
end

convertStrings(PT)

-- the two scrolls of the hunts, told apart at a glance: which one makes a
-- normal item rare and which only raises a rare one (the owner, 2026-12-27).
-- Known by how the server's line begins, today's and the one the scrolls
-- players already have were made with
local SCROLLS = {
    {
        from = { 'Turns a normal weapon', 'Use it on a weapon or armor you carry to roll' },
        name = { pt = 'Pergaminho de Raridade', en = 'Rarity Scroll' },
        does = { pt = 'Transforma um item normal em item raro.', en = 'Turns a normal item into a rare one.' },
        rest = {
            { pt = 'Chances: Communis 40%, Rarus 32%, Praeclarus 18%, Legendarius 10%.', en = 'Chances: Communis 40%, Rarus 32%, Praeclarus 18%, Legendarius 10%.' },
            { pt = 'Num item que já é raro, sorteia tudo de novo: pode vir melhor ou pior.', en = 'On an item that is already rare it rolls everything again, for better or worse.' },
        },
    },
    {
        from = { 'Turns an item that has no rarity' },
        name = { pt = 'Pergaminho Rarus', en = 'Rarus Scroll' },
        does = { pt = 'Transforma um item sem raridade em Rarus, sempre.', en = 'Turns an item with no rarity into a Rarus one, always.' },
        rest = {
            { pt = 'Os bônus são sorteados: um ou dois.', en = 'Its bonuses are rolled: one or two.' },
            { pt = 'Não funciona em item que já é raro.', en = 'It does not work on an item that is already rare.' },
        },
    },
    {
        from = { 'Use it and pick any mount' },
        name = { pt = 'Voucher de montaria', en = 'Mount voucher' },
        does = { pt = 'Use e escolha qualquer montaria da Store que você não tem.', en = 'Use it and pick any mount of the Store that you do not have.' },
        rest = {
            { pt = 'Vale uma montaria, para este personagem.', en = 'Good for one mount, for this character.' },
        },
    },
    {
        from = { 'Use it and pick a boss' },
        name = { pt = 'Poção de boss', en = 'Boss reset potion' },
        does = { pt = 'Use e escolha um boss: a espera dele acaba na hora.', en = 'Use it and pick a boss: its wait ends at once.' },
        rest = {
            { pt = 'Uma por dia, contando a dos Hunt Points.', en = 'One a day, together with the Hunt Points one.' },
        },
    },
    {
        from = { 'Raises an item that is already rare', 'Use it on an item with rarity to raise' },
        name = { pt = 'Pergaminho de Ascensão', en = 'Ascension Scroll' },
        does = { pt = 'Sobe um grau de um item que já é raro.', en = 'Raises an item that is already rare by one grade.' },
        rest = {
            { pt = 'Não funciona em item normal.', en = 'It does not work on a normal item.' },
            { pt = 'Vai até Legendarius. O item ganha um bônus novo e mantém os que já tem.', en = 'Up to Legendarius. The item gains one new bonus and keeps the ones it has.' },
        },
    },
}
convertStrings(SCROLLS)

local function scrollOf(data)
    local line = (data.lines or {})[1]
    for _, scroll in ipairs(type(line) == 'string' and SCROLLS or {}) do
        for _, from in ipairs(scroll.from) do
            if line:sub(1, #from) == from then
                return scroll
            end
        end
    end
end

-- between the parts of a line: "Knights · Level 55"
local SEPARATOR = latin1('  ·  ')

local function isPortuguese()
    local locales = modules.client_locales
    local locale = locales and locales.getCurrentLocale and locales.getCurrentLocale()
    return locale ~= nil and locale.name == 'pt'
end

local function t(text)
    return isPortuguese() and PT[text] or text
end

local card -- the card on screen (one at a time)
local cardMode -- 'look' or 'hover'
local cardAnchor -- the item widget it stands next to, or a point { point = true, x, y }
local lookEvent
local lookShownAt = 0
local lookTextTaken = true
local lastClosedAt = 0

local hoverWidget, hoverKey, hoverEvent
local cache = {}
local cacheSize = 0

-- ---------------------------------------------------------------- settings

function getMode()
    local mode = g_settings.getString(MODE_SETTING, 'both')
    if mode ~= 'look' and mode ~= 'off' then
        mode = 'both'
    end
    return mode
end

function setMode(mode)
    g_settings.set(MODE_SETTING, mode)
    if mode ~= 'both' then
        hideHover()
    end
    if mode == 'off' then
        hide()
        lookTextTaken = true
    end
end

-- ---------------------------------------------------------------- building

local SMALL_WORDS = { ['of'] = true, ['the'] = true, ['and'] = true, ['e'] = true, ['de'] = true, ['da'] = true, ['do'] = true }

local function titleCase(text)
    local first = true
    return (text:gsub("(%a)([%w']*)", function(letter, rest)
        local word = letter .. rest
        if not first and SMALL_WORDS[word:lower()] then
            return word:lower()
        end
        first = false
        return letter:upper() .. rest
    end))
end

local function percentText(quality)
    return string.format('%d%%', math.floor((quality or 0) * 100 + 0.5))
end

local function addSection(parent, title)
    local section = g_ui.createWidget('ItemCardSection', parent)
    section.title:setText(title)
    return section
end

local function addStat(parent, label, value, valueColor)
    value = value or ''
    -- a value that cannot share the line with its label goes under it
    local long = #label + #value > 34
    local row = g_ui.createWidget(long and 'ItemCardStatLong' or 'ItemCardStat', parent)
    row.label:setText(label)
    row.value:setText(value)
    if valueColor then
        row.value:setColor(valueColor)
    end
    if value == '' then
        row.label:setColor(INK)
    end
    return row
end

-- the server's look text says "46.00 oz"
local function weightLine(text)
    local oz = tostring(text):match('^([%d%.]+) oz$')
    return oz and weightText(oz) or text
end

local function addLine(parent, text, color)
    local line = g_ui.createWidget('ItemCardLine', parent)
    line:setText(text)
    if color then
        line:setColor(color)
    end
    return line
end

local function fillHeader(widget, data, gradeColor, called)
    local header = g_ui.createWidget('ItemCardHeader', widget)
    local item = Item.create(data.id or 0, math.max(1, data.count or 1))
    local rarity = data.rarity
    if rarity and rarity.grade then
        -- the frame and the corner gems, as in the backpack
        local tooltip = '#rarity:' .. rarity.grade
        local unique = rarity.grade == 'unique' and type(rarity.unique) == 'table' and rarity.unique or nil
        if unique and type(unique.key) == 'string' then
            tooltip = tooltip .. '\n#unique:' .. unique.key
        end
        if rarity.tags and #rarity.tags > 0 then
            tooltip = tooltip .. '\n#elements:' .. table.concat(rarity.tags, ',')
        end
        item:setTooltip(tooltip)
        -- drawn in the look the backpack draws it in: the server says which
        -- (an older one only a unique's)
        local shader = unique and unique.shader or rarity.shader
        if type(shader) == 'string' and shader ~= '' then
            item:setShader(shader)
        end
    end
    header.slot:setItem(item)
    if rarity then
        ItemsDatabase.setItemRarityFrame(header.slot, item)
    end

    local name = called or titleCase(data.name or '')
    header.name:setText(name)
    header.name:setColor(gradeColor or INK)
    if #name > 19 then
        header.name:setFont('Verdana Bold-11px')
    end

    local sub = header.sub
    if rarity then
        local grade = g_ui.createWidget('ItemCardGrade', sub)
        local label = ItemsDatabase.itemRarity[rarity.grade] and ItemsDatabase.itemRarity[rarity.grade].label or rarity.gradeName or ''
        grade:setText(label:upper())
        grade:setColor(gradeColor or INK)
        for _, tag in ipairs(rarity.tags or {}) do
            local gem = g_ui.createWidget('ItemCardGem', sub)
            gem:setImageColor(ItemsDatabase.elementColors[tag] or '#c9c0cf')
            local text = g_ui.createWidget('ItemCardTag', sub)
            text:setText(tag)
        end
    elseif (data.count or 1) > 1 then
        g_ui.createWidget('ItemCardSubText', sub):setText('x' .. data.count)
    end
    -- a grade with two or three elements, or a long name, is wider than the
    -- card: the card grows by what is missing (the rows below measure it)
    local parts = sub:getChildren()
    local need = math.max(0, #parts - 1) * 3
    for _, part in ipairs(parts) do
        need = need + part:getWidth() + part:getMarginLeft() + part:getMarginRight()
    end
    need = math.max(need, header.name:getTextSize().width)
    local room = widget:getWidth() - widget:getPaddingLeft() - widget:getPaddingRight() - header.slot:getWidth() - header.name:getMarginLeft()
    if need > room then
        widget:setWidth(widget:getWidth() + need - room)
    end
    if sub:getChildCount() == 0 then
        -- the name alone: in the middle of the slot
        header.name:breakAnchors()
        header.name:addAnchor(AnchorLeft, 'slot', AnchorRight)
        header.name:addAnchor(AnchorRight, 'parent', AnchorRight)
        header.name:addAnchor(AnchorVerticalCenter, 'slot', AnchorVerticalCenter)
        header.name:setMarginLeft(9)
    end
end

-- what a bonus row holds beside its text (ItemCardBonus in itemcard.otui):
-- the gem and its margin, the text's margin, the bar and the percentage
local BONUS_GEM_ROOM = 7 + 6
local BONUS_BAR_ROOM = 6 + 52 + 5 + 30
local BONUS_LINE_HEIGHT = 13

-- a bonus line that does not fit beside its bar takes a row of its own, and
-- the bar goes under it: lines like "+89% Energy Resist Pierce" or "+21% Exevo
-- Gran Mas Flam Damage" were cut short
local function bonusRow(widget, text, hasBar)
    local width = widget:getWidth() - widget:getPaddingLeft() - widget:getPaddingRight()
    local probe = g_ui.createWidget('ItemCardBonus', widget)
    probe.text:setText(text)
    local textWidth = probe.text:getTextSize().width
    if not hasBar then
        -- no bar: the line takes the whole row
        probe.text:removeAnchor(AnchorRight)
        probe.text:addAnchor(AnchorRight, 'parent', AnchorRight)
        probe.text:setMarginRight(0)
        if textWidth <= width - BONUS_GEM_ROOM then
            return probe
        end
    elseif textWidth <= width - BONUS_GEM_ROOM - BONUS_BAR_ROOM then
        return probe
    end
    probe:destroy()
    local row = g_ui.createWidget('ItemCardBonusLong', widget)
    row.text:setText(text)
    local lines = math.max(1, math.ceil(textWidth / math.max(1, width - BONUS_GEM_ROOM - 4)))
    row.text:setHeight(lines * BONUS_LINE_HEIGHT + 1)
    row:setHeight(lines * BONUS_LINE_HEIGHT + (hasBar and 18 or 3))
    return row
end

-- a bonus by its one name (bonusnames.lua) and, for a flat one when the
-- looker's level lets less of it through, what he gets now
local function bonusLine(bonus)
    local text = bonusInLanguage(bonus.text or '')
    local function signed(v)
        return (bonus.sign or '+') .. tostring(math.floor((tonumber(v) or 0) + 0.5))
    end
    if tonumber(bonus.now) then
        text = text .. ' ' .. (tonumber(bonus.fullLevel) and string.format(t('(%s at your level, all of it from level %d)'), signed(bonus.now), tonumber(bonus.fullLevel))
            or string.format(t('(%s at your level)'), signed(bonus.now)))
    end
    return text
end

local function fillBonuses(widget, rarity)
    addSection(widget, t('Rarity bonuses'))
    for _, bonus in ipairs(rarity.bonuses or {}) do
        -- only the bonus in its colour: no quality bar nor percentage
        -- (2026-11-14, the owner's call; the colour says how good it is)
        local row = bonusRow(widget, bonusLine(bonus), false)
        local color = bonus.color or nil
        row.text:setColor(color or INK)
        row.gem:setImageColor(color or PLAIN_BAR)
        if row.track then
            row.track:hide()
        end
        if row.percent then
            row.percent:hide()
        end
    end
end

-- a unique's texts come in both languages ({ pt, en }; a plain string too)
local function localText(value)
    if type(value) == 'table' then
        value = isPortuguese() and (value.pt or value.en) or (value.en or value.pt)
    end
    return type(value) == 'string' and value or ''
end

-- `text` broken into lines that fit the card, word by word, each line
-- measured in the line's own font. The engine's wrap is not trusted with a
-- long sentence: seen 2026-12-21 in the browser client, a unique's effect
-- ("... (no maximo a cada 2 s): 10% do golpe a cada ...") had one line of
-- 257 px in the card's 232 and lost its end under the border.
local function wrapped(widget, text)
    local width = widget:getWidth() - widget:getPaddingLeft() - widget:getPaddingRight() - 2
    -- (a label of no parent: it is never laid out in the card)
    local probe = g_ui.createWidget('Label')
    probe:setFont('verdana-11px-antialised')
    probe:setTextAutoResize(true)
    local lines, line = {}, ''
    for word in tostring(text):gmatch('%S+') do
        local candidate = line == '' and word or (line .. ' ' .. word)
        probe:setText(candidate)
        if line ~= '' and probe:getTextSize().width > width then
            lines[#lines + 1] = line
            line = word
        else
            line = candidate
        end
    end
    if line ~= '' then
        lines[#lines + 1] = line
    end
    probe:destroy()
    return table.concat(lines, '\n')
end

-- a unique's effect under its bonuses, then its line of lore, muted
local function fillUnique(widget, unique)
    local effect = localText(unique.effect)
    local lore = localText(unique.lore)
    if effect ~= '' then
        addSection(widget, t('Unique effect'))
        addLine(widget, wrapped(widget, effect), INK)
    end
    if lore ~= '' then
        addLine(widget, wrapped(widget, '"' .. lore .. '"'), DIM)
    end
end

local function wieldText(wield)
    local player = g_game.getLocalPlayer()
    local parts, short = {}, false
    if wield.vocations then
        parts[#parts + 1] = titleCase((wield.vocations:gsub(' and ', ' ' .. t('and') .. ' ')))
    end
    if wield.level then
        parts[#parts + 1] = t('Level') .. ' ' .. wield.level
        short = short or (player and player:getLevel() < wield.level)
    end
    if wield.magic then
        parts[#parts + 1] = t('Magic Level') .. ' ' .. wield.magic
        short = short or (player and player:getMagicLevel() < wield.magic)
    end
    if wield.premium then
        parts[#parts + 1] = t('Premium')
    end
    return table.concat(parts, SEPARATOR), short
end

-- "Empty Slot, Empty Slot, Powerful Strike" -> "Powerful Strike, 2 free slots"
local function imbuementText(list)
    local names, empty = {}, 0
    for _, name in ipairs(list) do
        if name == 'Empty Slot' then
            empty = empty + 1
        else
            names[#names + 1] = name
        end
    end
    if empty > 0 then
        names[#names + 1] = string.format(t(empty == 1 and '%d free slot' or '%d free slots'), empty)
    end
    return table.concat(names, ', ')
end

-- the look's "Classification: 3 Tier: 1." as a detail: "3  ·  Tier 1"
-- (tier 0 is every item's, left out)
local function classificationOf(line)
    local class, tier = line:match('^Classification: (%d+)%s*Tier: (%d+)%.?$')
    class = class or line:match('^Classification: (%d+)%.?$')
    if not class then
        return nil
    end
    tier = tonumber(tier) or 0
    return tier > 0 and (class .. SEPARATOR .. 'Tier ' .. tier) or class
end

local function fill(widget, data)
    local rarity = data.rarity
    local gradeColor = rarity and GRADES[rarity.grade] or nil

    local accent = g_ui.createWidget('ItemCardAccent', widget)
    accent:setBackgroundColor(gradeColor or STONE)

    local scroll = scrollOf(data)
    fillHeader(widget, data, gradeColor, scroll and localText(scroll.name))
    g_ui.createWidget('ItemCardDivider', widget)

    for _, stat in ipairs(data.stats or {}) do
        addStat(widget, t(stat.label or ''), stat.label == 'Hands' and t(stat.value or '') or stat.value)
    end

    if rarity and rarity.bonuses and #rarity.bonuses > 0 then
        fillBonuses(widget, rarity)
    end
    if rarity and rarity.grade == 'unique' and type(rarity.unique) == 'table' then
        fillUnique(widget, rarity.unique)
    end

    local details = {}
    if data.wield then
        local text, short = wieldText(data.wield)
        if text ~= '' then
            details[#details + 1] = { t('Requires'), text, short and BAD or nil }
        end
    end
    if data.imbuements and #data.imbuements > 0 then
        details[#details + 1] = { t('Imbuements'), imbuementText(data.imbuements) }
    end
    local lines = {}
    for _, line in ipairs(data.lines or {}) do
        local class = type(line) == 'string' and classificationOf(line)
        if class then
            details[#details + 1] = { t('Classification'), class }
        else
            lines[#lines + 1] = line
        end
    end
    -- the charges as a detail, like the weight; the note only said them
    local note = data.note
    if tonumber(data.charges) then
        details[#details + 1] = { t('Charges'), tostring(data.charges) }
        note = nil
    end
    if #details > 0 or note or #lines > 0 or data.weight then
        addSection(widget, t('Details'))
        for _, detail in ipairs(details) do
            addStat(widget, detail[1], detail[2], detail[3])
        end
        if note then
            addLine(widget, note, INK)
        end
        if scroll then
            addLine(widget, wrapped(widget, localText(scroll.does)), GOOD)
            for _, line in ipairs(scroll.rest) do
                addLine(widget, wrapped(widget, localText(line)), INK)
            end
            lines = {}
        end
        for _, line in ipairs(lines) do
            -- what a sign says, without the server's "You read:"
            local text = type(line) == 'string' and line:match('^You read: (.+)$')
            if line == SPENT_LINE then
                addLine(widget, wrapped(widget, t(line)), WARN)
            elseif line == FAST_TRAINING_LINE then
                addLine(widget, wrapped(widget, t(line)), GOOD)
            else
                addLine(widget, text or line, text and INK or nil)
            end
        end
        if data.weight then
            addStat(widget, t('Weight'), weightLine(data.weight))
        end
    end

    -- who found it, last, as the site's Hall of Fame signs a find
    local finder = rarity and rarity.finder
    if finder then
        local text = t('Found by') .. ' ' .. (finder.name or '?')
        if finder.date then
            text = text .. SEPARATOR .. finder.date
        end
        g_ui.createWidget('ItemCardFinder', widget):setText(text)
        if finder.bonus and finder.bonus > 0 then
            -- green when the finder is the one looking; the server then sends
            -- the numbers with the share in (finder.included)
            local share = finder.included and 'With your +%d%% for finding it' or "Bonuses +%d%% in its finder's hands"
            addLine(widget, string.format(t(share), finder.bonus), finder.you and GOOD or DIM)
        end
    end
end

-- ---------------------------------------------------------------- placing

local function rectOf(anchor)
    if not anchor then
        return nil
    elseif anchor.point then
        return { x = anchor.x, y = anchor.y, width = 0, height = 0 }
    elseif anchor:isDestroyed() then
        return nil
    end
    local pos = anchor:getPosition()
    return { x = pos.x, y = pos.y, width = anchor:getWidth(), height = anchor:getHeight() }
end

-- where the player watches during a look at the map: the character with the
-- bars over it, and the arcs of life and mana around it
local function middleOfMap(map)
    local x, y = map:getX() + map:getWidth() / 2, map:getY() + map:getHeight() / 2
    local left, right, top, bottom = x - 48, x + 48, y - 64, y + 40
    local arcs = modules.game_healthcircle
    for _, arc in ipairs(arcs and { arcs.healthCircle, arcs.manaCircle } or {}) do
        if arc:isVisible() then
            left, right = math.min(left, arc:getX()), math.max(right, arc:getX() + arc:getWidth())
            top, bottom = math.min(top, arc:getY()), math.max(bottom, arc:getY() + arc:getHeight())
        end
    end
    return left - 6, right + 6, top - 6, bottom + 6
end

-- A look at the map opens by the mouse, and what is looked at is often one
-- step away: the card of a sign hid the character, its life and its mana for
-- as long as it takes to read. Then it goes beside them, on the mouse's side
-- where that fits, or under or over them.
local function besideMiddle(x, y, width, height, mouseX)
    local map = modules.game_interface and modules.game_interface.getMapPanel()
    if not map or not map:isVisible() then
        return x, y
    end
    local left, right, top, bottom = middleOfMap(map)
    if x >= right or x + width <= left or y >= bottom or y + height <= top then
        return x, y
    end
    local mapLeft, mapRight = map:getX(), map:getX() + map:getWidth()
    local places = {}
    if right + width <= mapRight then
        places[#places + 1] = { right, y }
    end
    if left - width >= mapLeft then
        table.insert(places, mouseX < (left + right) / 2 and 1 or #places + 1, { left - width, y })
    end
    if bottom + height <= map:getY() + map:getHeight() then
        places[#places + 1] = { x, bottom }
    end
    if top - height >= map:getY() then
        places[#places + 1] = { x, top - height }
    end
    -- a map too small for any of them: its edge, over one arc at most
    local best = places[1] or { mouseX < (left + right) / 2 and mapLeft or mapRight - width, y }
    return best[1], best[2]
end

local placing = false
local function place()
    if not card or placing then
        return
    end
    local rect = rectOf(cardAnchor)
    if not rect then
        return
    end
    placing = true
    local width, height = card:getWidth(), card:getHeight()
    local screenWidth, screenHeight = rootWidget:getWidth(), rootWidget:getHeight()
    local gap = rect.width > 0 and 8 or 18
    local x = rect.x + rect.width + gap
    if x + width > screenWidth - 4 then
        x = rect.x - width - (rect.width > 0 and 8 or 12)
    end
    x = math.max(4, math.min(x, screenWidth - width - 4))
    local y = rect.width > 0 and rect.y or (rect.y - 12)
    y = math.max(4, math.min(y, screenHeight - height - 4))
    if cardMode == 'look' and cardAnchor.point then
        x, y = besideMiddle(x, y, width, height, cardAnchor.x)
    end
    card:setPosition({ x = math.floor(x), y = math.floor(y) })
    placing = false
end

local function onMouseMove(widget, mousePos)
    if card and cardMode == 'look' and cardAnchor and cardAnchor.point then
        local dx, dy = mousePos.x - cardAnchor.x, mousePos.y - cardAnchor.y
        if dx * dx + dy * dy > LOOK_DISMISS_DISTANCE * LOOK_DISMISS_DISTANCE then
            hide()
        end
    end
end

-- ---------------------------------------------------------------- showing

function hide()
    removeEvent(lookEvent)
    lookEvent = nil
    disconnect(rootWidget, { onMouseMove = onMouseMove })
    if card then
        g_effects.cancelFade(card)
        card:destroy()
        card = nil
        lastClosedAt = g_clock.millis()
    end
    cardMode, cardAnchor = nil, nil
end

local function show(data, mode, anchor)
    hide()
    card = g_ui.createWidget('ItemCard', rootWidget)
    card:setOpacity(0)
    local ok, err = pcall(fill, card, data)
    if not ok then
        g_logger.warning('[ItemCard] ' .. tostring(err))
        hide()
        return false
    end
    cardMode, cardAnchor = mode, anchor
    card.onGeometryChange = place
    place()
    card:raise()
    g_effects.fadeIn(card, 120)
    return true
end

-- the card of an item that is not in the player's hands (a quest reward to
-- pick, game_quests): `data` as the server builds it (ItemCard.build), next
-- to `anchor`; hide() takes it off
function showFor(data, anchor)
    if type(data) ~= 'table' or not anchor then
        return false
    end
    return show(data, 'hover', anchor)
end

-- a label of the card in the player's language ("Attack" -> "Ataque")
function translate(text)
    return t(text)
end

local function lookDuration(data)
    local rows = #(data.stats or {}) + #(data.lines or {})
    if data.rarity then
        rows = rows + #(data.rarity.bonuses or {}) + 2
        -- a unique's effect and lore take a few lines more to read
        if data.rarity.grade == 'unique' then
            rows = rows + 5
        end
    end
    return math.min(12000, 5000 + rows * 450)
end

local function showLook(data)
    if getMode() == 'off' then
        return
    end
    -- looked at in a backpack: next to the item; on the map: by the mouse
    local anchor
    if hoverWidget and not hoverWidget:isDestroyed() and hoverWidget:isHovered() then
        local item = hoverWidget:getItem()
        if item and item:getId() == data.id then
            anchor = hoverWidget
        end
    end
    if not anchor then
        local mouse = g_window.getMousePosition()
        anchor = { point = true, x = mouse.x, y = mouse.y }
    end
    removeEvent(hoverEvent)
    hoverEvent = nil
    if not show(data, 'look', anchor) then
        return
    end
    lookShownAt = g_clock.millis()
    lookTextTaken = false
    lookEvent = scheduleEvent(function()
        lookEvent = nil
        if card and cardMode == 'look' then
            local closing = card
            g_effects.fadeOut(closing, 250)
            lookEvent = scheduleEvent(function()
                lookEvent = nil
                if card == closing then
                    hide()
                end
            end, 260)
        end
    end, lookDuration(data))
    if anchor.point then
        connect(rootWidget, { onMouseMove = onMouseMove })
    end
end

-- the look message of an item whose card is on screen goes to the console
-- only (game_textmessage asks)
function takeLookText()
    if lookTextTaken or g_clock.millis() - lookShownAt > LOOK_TEXT_WINDOW then
        return false
    end
    lookTextTaken = true
    return true
end

-- ---------------------------------------------------------------- hover

local function clearCache()
    cache = {}
    cacheSize = 0
end

local function keyOf(item)
    local pos = item:getPosition()
    return string.format('%d:%d:%d:%d:%d:%s', item:getId(), item:getCountOrSubType(), pos.x, pos.y, pos.z, item:getTooltip() or '')
end

local function cached(key)
    local entry = cache[key]
    if entry and g_clock.millis() - entry.at < CACHE_TTL then
        return entry.card
    end
    return nil
end

function hideHover()
    removeEvent(hoverEvent)
    hoverEvent = nil
    hoverKey = nil
    if card and cardMode == 'hover' then
        hide()
    end
end

local function showHover(widget, key)
    local data = cached(key)
    if data then
        show(data, 'hover', widget)
        return
    end
    local protocol = g_game.getProtocolGame()
    local item = widget:getItem()
    if not protocol or not item then
        return
    end
    local pos = item:getPosition()
    protocol:sendExtendedJSONOpcode(OPCODE, {
        action = 'hover',
        key = key,
        id = item:getId(),
        pos = { x = pos.x, y = pos.y, z = pos.z },
    })
end

local function wantsCard(widget)
    if getMode() ~= 'both' or not g_game.isOnline() or widget:isVirtual() then
        return nil
    end
    local item = widget:getItem()
    if not item then
        return nil
    end
    local pos = item:getPosition()
    -- an inventory slot or a backpack slot: the server can find it
    if not pos or pos.x ~= 65535 then
        return nil
    end
    return item
end

-- UIItem:onHoverChange asks first; true means the card takes the place of the
-- plain tooltip
function onItemHover(widget, hovered)
    if not hovered then
        if hoverWidget == widget then
            hideHover()
        end
        return wantsCard(widget) ~= nil
    end
    hoverWidget = widget
    local item = wantsCard(widget)
    if not item then
        return false
    end
    if g_mouse.isPressed() or g_ui.getDraggingWidget() then
        return true
    end
    -- a look card stays until it times out; the hover card replaces it
    local key = keyOf(item)
    hoverKey = key
    removeEvent(hoverEvent)
    local delay = (card or g_clock.millis() - lastClosedAt < SCRUB_WINDOW) and 0 or HOVER_DELAY
    hoverEvent = scheduleEvent(function()
        hoverEvent = nil
        if hoverWidget == widget and hoverKey == key and not widget:isDestroyed() and widget:isHovered()
            and not g_mouse.isPressed() and not g_ui.getDraggingWidget() then
            showHover(widget, key)
        end
    end, delay)
    return true
end

-- ---------------------------------------------------------------- opcode

local function onOpcode(protocol, opcode, data)
    if type(data) ~= 'table' or data.action ~= 'card' or type(data.card) ~= 'table' then
        return
    end
    convertStrings(data.card)
    if data.mode == 'look' then
        showLook(data.card)
    elseif data.mode == 'hover' and data.key then
        if cacheSize > 300 then
            clearCache()
        end
        if not cache[data.key] then
            cacheSize = cacheSize + 1
        end
        cache[data.key] = { card = data.card, at = g_clock.millis() }
        if hoverKey == data.key and hoverWidget and not hoverWidget:isDestroyed() and hoverWidget:isHovered() then
            show(data.card, 'hover', hoverWidget)
        end
    end
end

local function onGameEnd()
    hide()
    hideHover()
    clearCache()
    hoverWidget = nil
end

function init()
    g_ui.importStyle('itemcard')
    ProtocolGame.registerExtendedJSONOpcode(OPCODE, onOpcode)
    connect(g_game, { onGameEnd = onGameEnd })
    -- anything that moves or changes in the bags makes the cached cards old
    -- (first in line: a handler before it that returns true stops the rest)
    connect(Container, { onAddItem = clearCache, onRemoveItem = clearCache, onUpdateItem = clearCache }, true)
    connect(LocalPlayer, { onInventoryChange = clearCache }, true)
end

function terminate()
    ProtocolGame.unregisterExtendedJSONOpcode(OPCODE)
    disconnect(g_game, { onGameEnd = onGameEnd })
    disconnect(Container, { onAddItem = clearCache, onRemoveItem = clearCache, onUpdateItem = clearCache })
    disconnect(LocalPlayer, { onInventoryChange = clearCache })
    onGameEnd()
end
