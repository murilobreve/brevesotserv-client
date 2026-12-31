-- Rarity Market: buy and sell the rarity items that drop from monsters.
-- Talks to the server script custom_market.lua through extended opcode
-- MARKET_OPCODE with JSON payloads; every rule (ownership, prices, races)
-- is enforced on the server, this window only displays and asks.

local MARKET_OPCODE = 120

-- one entry per rarity grade the server writes into rar_rarity
local RARITIES = {
    none      = { label = 'Common',    color = '#c8c8c8' },
    uncommon  = { label = 'Communis',  color = '#63c08a' },
    rare      = { label = 'Rarus',     color = '#4f8fe8' },
    epic      = { label = 'Praeclarus',color = '#a679e6' },
    legendary = { label = 'Legendarius',color = '#e2a443' },
    mythic    = { label = 'Mythicus',  color = '#e8e4ff' },
    -- a unique item (the server's scripts/rarity/unique.lua): its icon carries
    -- its own shader (entry.shader, "Unique - <key>")
    unique    = { label = 'Unicus',    color = '#ff6a2c' },
}

local ELEMENT_COLORS = {
    Igneus = '#ff6a3d',
    Terrenus = '#8bc34a',
    Fulmineus = '#b388ff',
    Glacialis = '#4dd0e1',
    Sacer = '#ffe082',
    Mortifer = '#b07ad8',
    Corporalis = '#b0bec5',
}

local CATEGORIES = {
    { key = nil, label = 'All types' },
    { key = 'weapon', label = 'Weapons' },
    { key = 'shield', label = 'Shields' },
    { key = 'armor', label = 'Armor' },
    { key = 'jewelry', label = 'Rings & Amulets' },
    { key = 'other', label = 'Other' },
}

-- the grade quick filter over the list: a chip each
local GRADE_CHIPS = {
    { key = nil, label = 'All grades', width = 72 },
    { key = 'uncommon' }, { key = 'rare' }, { key = 'epic' }, { key = 'legendary' }, { key = 'mythic' },
    -- { key = 'unique' }: off with the unique items (the server's RarityUniques.enabled)
}

-- the last one shows the auctions alone, the closest to the end first
local SORTS = {
    { key = 'newest', label = 'Newest first' },
    { key = 'price_asc', label = 'Lowest price' },
    { key = 'price_desc', label = 'Highest price' },
    { key = 'ending', label = 'Auctions', kind = 'auction' },
}

-- where a sellable item is (custom_market.lua findSellableCandidates)
local LOCATIONS = { Backpack = 'Backpack', ['Loot Pouch'] = 'Loot pouch', Depot = 'Depot' }

local window
local marketButton
local currentTab = 'browse'
local selected -- { kind = 'offer'|'sell'|'own'|'sold', data = <entry> }
local browseState = { page = 1, pages = 1 }
local gradeFilter -- nil: every grade
local gradeChips = {}
-- the filter by bonus and price (toggleFilters), in the place of the details
local filtersOpen = false
local bonusByKey -- the server's bonuses by key; nil: an older server, no filter
local bonusesForSale = {} -- { { key, highest value }, ... } of the current search
local picks = {} -- the ticked ones: { key, min, row }
local topPrice -- nil: any price
local searchEvent
local maxPrice = 999999999
local bank = 0
-- auctions (custom_market.lua): the times a seller may pick, the least raise
-- and the market fee, as the server says on open
local auctionHours = { 1, 3, 6, 12, 24 }
local auctionStep = 5
local marketFee = 5
local sellMode = 'fixed'
local priceIsGood = false -- what is typed can be sold or auctioned (onPriceChanged)
local auctionClock

local function formatNumber(value)
    return comma_value(math.floor(tonumber(value) or 0))
end

-- 8000 -> "8k", 21500 -> "21,5k", 1250000 -> "1,25kk"
local function goldShort(value)
    value = math.floor(tonumber(value) or 0)
    local unit, size, digits = '', 1, 0
    if value >= 1000000 then
        unit, size, digits = 'kk', 1000000, 2
    elseif value >= 1000 then
        unit, size, digits = 'k', 1000, 1
    else
        return formatNumber(value)
    end
    -- cut, not rounded: a price never reads as more than it is
    local steps = 10 ^ digits
    local text = string.format('%.' .. digits .. 'f', math.floor(value * steps / size) / steps):gsub('%.?0+$', '')
    local _, decimal = localeSeparators()
    return text:gsub('%.', decimal) .. unit
end

local function rarityOf(key)
    return RARITIES[key or 'none'] or RARITIES.none
end

local function send(data)
    local protocol = g_game.getProtocolGame()
    if protocol then
        protocol:sendExtendedJSONOpcode(MARKET_OPCODE, data)
    end
end

local function setStatus(text, ok)
    if not window then
        return
    end
    window.status:setText(text or '')
    window.status:setColor(ok == false and '#f75f5f' or '#60f860')
end

-- the item's picture on the light of its grade (a card, or the details' stage)
local function showPicture(widget, entry, light)
    local color = rarityOf(entry.rarity).color
    local item = Item.create(entry.itemId, 1)
    if entry.shader and entry.shader ~= '' then
        item:setShader(entry.shader)
    end
    widget.item:setItem(item)
    widget.glow:setImageColor(color)
    widget.glow:setOpacity(light)
    widget.bar:setBackgroundColor(color)
end

-- the showcase is quiet: only the best grades shine in it (the others have the
-- line of their colour); the details' stage lights any of them
local SHINES = { legendary = 0.7, mythic = 1, unique = 1 }

-- the grade and essence words the server adds to a rare item's name
local SUFFIXES = {
    communis = true, rarus = true, praeclarus = true, legendarius = true, mythicus = true,
    igneus = true, terrenus = true, fulmineus = true, glacialis = true, sacer = true, mortifer = true, corporalis = true,
}
local SMALL_WORDS = { of = true, the = true, ['and'] = true, a = true, de = true, da = true, ['do'] = true }

-- "wand of voodoo Praeclarus" -> "Wand of Voodoo": the grade and essence
-- show on their own lines
local function itemName(text)
    local words = {}
    for word in (text or ''):gmatch('%S+') do
        table.insert(words, word)
    end
    while #words > 1 and SUFFIXES[words[#words]:lower()] do
        table.remove(words)
    end
    for index, word in ipairs(words) do
        if index == 1 or not SMALL_WORDS[word:lower()] then
            words[index] = word:sub(1, 1):upper() .. word:sub(2)
        else
            words[index] = word:lower()
        end
    end
    return table.concat(words, ' ')
end

-- The name of a card, whole: a long one takes two lines, and the picture moves up
-- for it (raritymarket.otui: MarketCard). Measured: counted in letters, "Boots of
-- Homecoming" lost both its ends and one name in five was cut. The smaller font is
-- for the few names with a line that does not fit ("Siphoning Inferniarch").
local NAME_ROOM = 115 -- the narrower card, with 3 px at each side
local NAME_FONTS = { 'verdana-11px-antialised', 'Verdana-10px-antialiased' }

local function fitName(card, text)
    local label = card.name
    local function width(line)
        label:setText(line)
        return label:getTextSize().width
    end
    if width(text) <= NAME_ROOM then
        return
    end
    local words, lines, least = {}, nil, nil
    for word in text:gmatch('%S+') do
        table.insert(words, word)
    end
    for _, font in ipairs(NAME_FONTS) do
        label:setFont(font)
        for last = 1, #words - 1 do
            local first, second = table.concat(words, ' ', 1, last), table.concat(words, ' ', last + 1)
            local widest = math.max(width(first), width(second))
            -- the most even two lines, and "of" begins the second one
            local cost = widest + (SMALL_WORDS[words[last]:lower()] and NAME_ROOM or 0)
            if widest <= NAME_ROOM and (not lines or cost < least) then
                lines, least = first .. '\n' .. second, cost
            end
        end
        if lines then
            label:setText(lines)
            label:setHeight(28)
            label:setMarginTop(-4)
            card.item:setMarginTop(-1)
            card.sale:setMarginTop(-1)
            return
        end
    end
    while #text > 1 and width(text .. '...') > NAME_ROOM do
        text = text:sub(1, -2):gsub('%s+$', '')
    end
end

-- "2h 13m", "4m 05s", "Ended"
local function timeText(seconds)
    seconds = math.max(0, math.floor(seconds or 0))
    if seconds <= 0 then
        return tr('Ended')
    elseif seconds >= 86400 then
        return string.format('%dd %02dh', math.floor(seconds / 86400), math.floor(seconds % 86400 / 3600))
    elseif seconds >= 3600 then
        return string.format('%dh %02dm', math.floor(seconds / 3600), math.floor(seconds % 3600 / 60))
    end
    return string.format('%dm %02ds', math.floor(seconds / 60), seconds % 60)
end

-- an auction's seconds left now (endsIn was counted when it arrived)
local function secondsLeft(entry)
    return (entry.endsIn or 0) - math.floor((g_clock.millis() - (entry.receivedAt or g_clock.millis())) / 1000)
end

local function afterFee(price)
    return price - math.floor(price * marketFee / 100)
end

-- "1500000", "1,500,000", "1.5kk", "1,5kk", "150k", "2kk" -> a number of gold
local function readGold(text)
    text = (text or ''):lower():gsub('%s', '')
    if text == '' then
        return nil
    end
    local number, unit = text:match('^([%d%.,]+)(k*)$')
    if not number then
        return nil
    end
    if unit == '' then
        return tonumber((number:gsub('[^%d]', '')))
    end
    if #unit > 2 then
        return nil
    end
    -- with k or kk a single "," or "." is a decimal point
    local value = tonumber((number:gsub(',', '.')))
    if not value then
        return nil
    end
    return math.floor(value * (unit == 'k' and 1000 or 1000000) + 0.5)
end

-- "Legendarius  Sacer  Mortifer", each word in its colour
local function gradeText(entry)
    local rarity = rarityOf(entry.rarity)
    local parts = { string.format('[color=%s]%s[/color]', rarity.color, rarity.label) }
    for _, tag in ipairs(entry.tags or {}) do
        table.insert(parts, string.format('[color=%s]%s[/color]', ELEMENT_COLORS[tag] or '#c0c0c0', tag))
    end
    return table.concat(parts, '   ')
end

-- "Attack 48   Defense 20"
local function numbersText(entry)
    local parts = {}
    for _, fact in ipairs({ { 'Attack:', entry.attack }, { 'Defense:', entry.defense }, { 'Armor:', entry.armor }, { 'Tier:', entry.tier } }) do
        if (fact[2] or 0) > 0 then
            table.insert(parts, tr(fact[1]):gsub(':$', '') .. ' ' .. fact[2])
        end
    end
    return table.concat(parts, '    ')
end

local VOCATIONS = {
    knight = { 'Knight', 'isKnight' },
    paladin = { 'Paladin', 'isPaladin' },
    sorcerer = { 'Sorcerer', 'isSorcerer' },
    druid = { 'Druid', 'isDruid' },
    monk = { 'Monk', 'isMonk' },
}

-- "Vocation: Knight, Paladin" and "Level 200", each with whether this player
-- has it (an older server says neither: nothing is shown)
local function wearerText(entry)
    if type(entry.vocations) ~= 'table' then
        return '', true, '', true
    end
    local player = g_game.getLocalPlayer()
    local names, mine = {}, false
    for _, key in ipairs(entry.vocations) do
        local vocation = VOCATIONS[key]
        if vocation then
            table.insert(names, tr(vocation[1]))
            mine = mine or (player and player[vocation[2]](player))
        end
    end
    local level = tonumber(entry.level) or 0
    return #names > 0 and tr('Vocation:') .. ' ' .. table.concat(names, ', ') or tr('Any vocation'), #names == 0 or mine,
        level > 0 and tr('Level') .. ' ' .. level or '', not player or player:getLevel() >= level
end

-- ---------------------------------------------------------------- details

local function addFact(parent, caption, value, color, gold)
    local row = g_ui.createWidget('FactRow', parent)
    row.caption:setText(caption)
    row.value:setText(value or '')
    if color then
        row.value:setColor(color)
    end
    if gold then
        row.gold:setVisible(true)
        row.value:setMarginRight(16)
    end
    return row
end

local function detailsWidget(id)
    return window.details.content:recursiveGetChildById(id)
end

local function clearDetails(message, ok)
    selected = nil
    if not window then
        return
    end
    window.details.preview = nil
    detailsWidget('previewHint'):setVisible(false)
    window.details.message = message
    window.details.messageUntil = message and g_clock.millis() + 2500 or 0
    detailsWidget('actionBox'):setVisible(true)
    window.details.content:setVisible(false)
    if message and filtersOpen then
        -- what happened is read where the filter was
        filtersOpen = false
        window.browsePanel.filterButton:setChecked(false)
    end
    window.details.filters:setVisible(filtersOpen)
    window.details.placeholder:setVisible(not filtersOpen)
    window.details.placeholder:setText(message or tr('Select an item to see its details.') .. '\n' .. (currentTab == 'browse' and tr('You pay with the gold in your bank.')
        or tr('The sale goes to your bank, minus the %d%% fee.', marketFee)))
    window.details.placeholder:setColor(message and (ok == false and '#f75f5f' or '#60f860') or '#909090')
end

-- the numbers of an auction under the card: time, current bid, who leads
local function auctionFacts(box, entry, own)
    local left = secondsLeft(entry)
    local timeRow = addFact(box, tr('Ends in:'), timeText(left), left > 0 and left < 3600 and '#f7a55f' or nil)
    timeRow:setId('timeFact')
    if entry.bids then
        local leader = entry.myBid and tr('you') or (own and tr('someone bid') or tr('another player'))
        addFact(box, tr('Leading:'), leader, entry.myBid and '#60f860' or nil)
    end
end

-- everything about the item itself
local function showItem(entry)
    local content = window.details.content
    window.details.placeholder:setVisible(false)
    content:setVisible(true)
    -- many bonuses need the room of the picture's margin (the form of an auction
    -- comes up from the bottom)
    content.stage:setHeight(#(entry.lines or {}) > 3 and 100 or 136)
    showPicture(content.stage, entry, 1)
    content.name:setText(itemName(entry.name))
    content.name:setColor(rarityOf(entry.rarity).color)
    content.rarity:parseColoredText(gradeText(entry))
    content.facts:setText(numbersText(entry))
    local vocations, mine, level, reached = wearerText(entry)
    content.wearer:setText(vocations)
    content.wearer:setColor(mine and '#f0f0f0' or '#f75f5f')
    content.wearerLevel:setText(level)
    content.wearerLevel:setColor(reached and '#c0c0c0' or '#f75f5f')
    content.sale:setVisible(entry.price ~= nil)
    content.sale:setHeight(entry.price and 22 or 0)
    content.sale.price:setText(formatNumber(entry.price))

    content.lines:destroyChildren()
    for index, line in ipairs(entry.lines or {}) do
        local label = g_ui.createWidget('AffixLine', content.lines)
        label:setText(bonusInLanguage(line))
        -- a bonus near its top in the roulette's colour (from the server)
        local color = entry.lineColors and entry.lineColors[index]
        if color and color ~= '' then
            label:setColor(color)
        end
    end
    if #(entry.lines or {}) == 0 then
        local label = g_ui.createWidget('AffixLine', content.lines)
        label:setText(tr('No bonus attributes'))
        label:setColor('#909090')
    end
    content.found:setText(entry.foundBy and entry.foundBy ~= '' and tr('Found by %s', entry.foundBy) or '')
end

-- the item under the mouse, over the chosen one: only its card, so what was
-- typed for the chosen one stays
local previewEvent

local function endPreview()
    if previewEvent then
        removeEvent(previewEvent)
        previewEvent = nil
    end
    if not window or not window.details.preview then
        return
    end
    window.details.preview = nil
    detailsWidget('actionBox'):setVisible(true)
    detailsWidget('previewHint'):setVisible(false)
    if selected then
        showItem(selected.data)
    else
        window.details.content:setVisible(false)
        window.details.placeholder:setVisible(not filtersOpen)
    end
end

local function preview(entry, hovered)
    if previewEvent then
        removeEvent(previewEvent)
        previewEvent = nil
    end
    if hovered and g_clock.millis() < (window.details.messageUntil or 0) then
        -- "you bought it" is read before the next item takes its place
        return
    end
    if not hovered then
        -- the gap between two cards does not bring the chosen one back
        previewEvent = scheduleEvent(function()
            previewEvent = nil
            endPreview()
        end, 40)
    elseif selected and selected.data == entry then
        endPreview()
    else
        window.details.preview = entry
        detailsWidget('actionBox'):setVisible(false)
        -- no button under an item that is only shown: the note says how to get it
        local hint = detailsWidget('previewHint')
        hint:setText(currentTab == 'sell' and tr('Click the item to sell it')
            or entry.auction and tr('Click the item to bid on it') or tr('Click the item to buy it'))
        hint:setVisible(currentTab == 'sell' or currentTab == 'browse' and not entry.own)
        showItem(entry)
    end
end

local function showDetails(kind, entry)
    endPreview()
    selected = { kind = kind, data = entry }
    local details = window.details
    filtersOpen = false
    details.filters:setVisible(false)
    window.browsePanel.filterButton:setChecked(false)
    details.message = nil
    showItem(entry)

    -- what can be done with it
    local isSell = kind == 'sell'
    local isAuction = entry.auction and true or false
    local biddable = kind == 'offer' and isAuction and not entry.own
    local auctionSell = isSell and sellMode == 'auction'
    local box = detailsWidget('actionFacts')
    local breakdown = detailsWidget('breakdown')
    local priceRow, buyNowRow, hoursRow = detailsWidget('priceRow'), detailsWidget('buyNowRow'), detailsWidget('hoursRow')
    local priceEdit, buyNowEdit = detailsWidget('priceEdit'), detailsWidget('buyNowEdit')
    local button, buyNowButton = detailsWidget('actionButton'), detailsWidget('buyNowButton')
    box:destroyChildren()
    breakdown:destroyChildren()
    detailsWidget('modeRow'):setVisible(isSell)
    -- an auction this player already leads takes no bid from him
    local bidding = biddable and not entry.myBid
    priceRow:setVisible(isSell or bidding)
    buyNowRow:setVisible(auctionSell)
    hoursRow:setVisible(auctionSell)
    breakdown:setVisible(isSell or bidding)
    box:setVisible(true)

    -- the main button takes the whole width unless Buy Now sits next to it
    local withBuyNow = biddable and (entry.buyNow or 0) > 0
    button:breakAnchors()
    button:addAnchor(AnchorTop, 'parent', AnchorTop)
    button:addAnchor(AnchorBottom, 'parent', AnchorBottom)
    button:addAnchor(AnchorLeft, 'parent', AnchorLeft)
    button:addAnchor(AnchorRight, 'parent', withBuyNow and AnchorHorizontalCenter or AnchorRight)
    button:setMarginRight(withBuyNow and 2 or 0)
    buyNowButton:setVisible(withBuyNow)
    if withBuyNow then
        buyNowButton:setText(tr('Buy now %s', goldShort(entry.buyNow)))
        buyNowButton:setTooltip(tr('Buy it now for %s gold and end the auction', formatNumber(entry.buyNow)))
        buyNowButton:setEnabled(secondsLeft(entry) > 0 and bank >= entry.buyNow)
    end
    button:setVisible(true)
    button:setEnabled(true)
    button:setTooltip('')

    if kind == 'offer' then
        addFact(box, tr('Seller:'), entry.own and tr('you') or (entry.seller or ''), entry.own and '#60f860' or nil)
        if isAuction then
            auctionFacts(box, entry, entry.own)
        else
            if not entry.own then
                local rest = bank - (entry.price or 0)
                if rest < 0 then
                    addFact(box, tr('Missing:'), formatNumber(-rest), '#f75f5f', true)
                end
            end
        end
        if entry.own then
            button:setText(isAuction and tr('This is your auction') or tr('This is your offer'))
            button:setEnabled(false)
        elseif isAuction then
            priceRow.caption:setText(tr('Your bid:'))
            priceEdit:setText(formatNumber(entry.minBid or 0))
            if entry.myBid then
                button:setText(tr('Your bid leads'))
                button:setEnabled(false)
            end
        else
            if bank >= (entry.price or 0) then
                button:setText(tr('Buy for %s', goldShort(entry.price)))
            else
                button:setText(tr('Not enough gold in the bank'))
                button:setEnabled(false)
            end
        end
    elseif kind == 'sell' then
        detailsWidget('modeFixed'):setChecked(not auctionSell)
        detailsWidget('modeAuction'):setChecked(auctionSell)
        priceRow.caption:setText(auctionSell and tr('Starting bid:') or tr('Your price:'))
        buyNowRow.caption:setText(tr('Buy now:'))
        hoursRow.caption:setText(tr('Duration:'))
        priceEdit:setText('')
        buyNowEdit:setText('')
        priceEdit:focus()
    elseif kind == 'own' then
        if isAuction then
            auctionFacts(box, entry, true)
            button:setText(entry.bids and tr('It has bids: cannot cancel') or tr('Cancel auction'))
            button:setEnabled(not entry.bids)
        else
            addFact(box, tr('You get when it sells:'), formatNumber(afterFee(entry.price or 0)), '#60f860', true)
            button:setText(tr('Cancel offer'))
        end
        button:setTooltip(tr('The item comes back to you'))
    else
        addFact(box, tr('You got:'), formatNumber(afterFee(entry.price or 0)), '#60f860', true)
        button:setVisible(false)
    end
    -- by the kind, never by button:isVisible(): inside a hidden row the button
    -- is not visible either, so after one sold item no other got it back
    detailsWidget('buttonRow'):setVisible(kind ~= 'sold')
    onPriceChanged()
end

-- ---------------------------------------------------------------- lists

local function showTimeLeft(card)
    local left = secondsLeft(card.auctionEntry)
    -- its largest unit: "1d", "17h", "42m"
    card.time:setText(left <= 0 and tr('Ended') or left >= 86400 and math.floor(left / 86400) .. 'd'
        or left >= 3600 and math.floor(left / 3600) .. 'h' or math.ceil(left / 60) .. 'm')
    card.time:setVisible(true)
    card.time:setColor(left > 0 and left < 3600 and '#f7a55f' or '#909090')
end

-- "+12%", "-30", "+7.2%": a value as the item's lines write it
local function bonusValue(bonus, value)
    local sign = bonus.sign ~= '' and bonus.sign or '+'
    return sign .. string.format(value == math.floor(value) and '%d' or '%.1f', value) .. (bonus.unit or '')
end

-- in the corner of a card, the values of the bonuses it was filtered by
local function showWanted(card, entry)
    local lines = {}
    for _, pick in ipairs(type(entry.wanted) == 'table' and picks or {}) do
        local value = tonumber(entry.wanted[pick.key])
        if value then
            table.insert(lines, bonusValue(bonusByKey[pick.key], value))
        end
    end
    card.wanted:setText(table.concat(lines, '\n'))
    card.wanted:setVisible(#lines > 0)
end

-- under the name: the price, or where the item to sell is; in the corner, the
-- time of an auction or whose the offer is
local function fillCardSale(card, entry, kind)
    local price = card.sale.price
    if kind == 'sell' then
        card.sale.gold:setVisible(false)
        price:setFont('verdana-11px-antialised')
        price:setText(entry.location and entry.location ~= '' and tr(LOCATIONS[entry.location] or entry.location) or '')
        price:setColor('#909090')
        return
    end
    price:setText(goldShort(entry.price))
    if entry.auction and kind ~= 'sold' then
        card.auctionEntry = entry
        showTimeLeft(card)
    elseif kind == 'offer' and entry.own then
        card.time:setText(tr('yours'))
        card.time:setVisible(true)
    end
end

-- the showcase's grid (raritymarket.otui: MarketList)
local CARDS_PER_LINE, CARD_LINE, CARD_GAP = 5, 114, 8

-- no scroll bar beside a list that fits (its lines of five cards)
local function showBar(list)
    local bar = window:recursiveGetChildById((list:getId():gsub('List$', 'Scroll')))
    if bar then
        bar:setVisible(list:isVisible() and list:getChildCount() > math.floor((list:getHeight() + CARD_GAP) / CARD_LINE) * CARDS_PER_LINE)
    end
end

local function fillList(list, entries, kind, emptyLabel, emptyText)
    endPreview()
    list:destroyChildren()
    -- the selection may be a row of another kind in this list (a bid in My Offers)
    local previousId = selected and (selected.kind == kind or selected.kind == 'offer') and (selected.data.id or selected.data.token)
    local reselect
    for _, entry in ipairs(entries or {}) do
        local kind = entry._kind or kind
        entry.receivedAt = entry.receivedAt or g_clock.millis()
        local row = g_ui.createWidget('MarketCard', list)
        row.kind, row.entry = kind, entry
        showPicture(row, entry, SHINES[entry.rarity] or 0)
        fitName(row, itemName(entry.name))
        fillCardSale(row, entry, kind)
        showWanted(row, entry)
        row.onHoverChange = function(_, hovered)
            preview(entry, hovered)
        end
        row.onFocusChange = function(widget, focused)
            if focused then
                showDetails(kind, entry)
            end
        end
        -- a list with one row focuses it as soon as it is created, before
        -- onFocusChange is set: clicking it then changes no focus
        row.onClick = function()
            if not selected or selected.data ~= entry then
                showDetails(kind, entry)
            end
        end
        if previousId and (entry.id or entry.token) == previousId then
            reselect = row
        end
    end
    showBar(list)
    if emptyLabel then
        emptyLabel:setVisible(#(entries or {}) == 0)
        if emptyText then
            emptyLabel:setText(emptyText)
        end
    end
    -- the shop window opens on its first item; after a purchase the panel says
    -- what happened instead, and the filter stays while it is used
    if not reselect and kind == 'offer' and not window.details.message and not filtersOpen then
        reselect = list:getFirstChild()
    end
    if reselect then
        list:focusChild(reselect, MouseFocusReason)
        -- (a lone card has the focus since it was made: no change of focus)
        if not selected or selected.data ~= reselect.entry then
            showDetails(reselect.kind, reselect.entry)
        end
    else
        -- the list focuses a row by itself as it is made: it would look
        -- chosen with nothing in the detail panel
        list:focusChild(nil, ActiveFocusReason)
        if selected and (selected.kind == kind or (kind == 'own' and selected.kind == 'offer')) and list:isVisible() then
            clearDetails()
        end
    end
end

-- "Carregando..." over a list until the server answers
local function showLoading(list, emptyLabel)
    list:destroyChildren()
    emptyLabel:setText(tr('Loading...'))
    emptyLabel:setVisible(true)
end

-- ---------------------------------------------------------------- requests

local function sortKind(key)
    for _, option in ipairs(SORTS) do
        if option.key == key then
            return option.kind
        end
    end
end

local function currentFilters()
    local panel = window.browsePanel
    local bonuses
    for index, pick in ipairs(picks) do
        bonuses = bonuses or {}
        bonuses[index] = { key = pick.key, min = pick.min }
    end
    return {
        action = 'browse',
        page = browseState.page,
        search = panel.searchEdit:getText(),
        category = panel.categoryBox:getCurrentOption().data,
        rarity = gradeFilter,
        kind = sortKind(panel.sortBox:getCurrentOption().data),
        sort = panel.sortBox:getCurrentOption().data,
        bonuses = bonuses,
        maxPrice = topPrice,
    }
end

local function filtered()
    local panel = window.browsePanel
    return panel.searchEdit:getText() ~= '' or panel.categoryBox:getCurrentIndex() > 1 or gradeFilter ~= nil
        or #picks > 0 or topPrice ~= nil
end

local function requestBrowse(resetPage)
    if resetPage then
        browseState.page = 1
    end
    send(currentFilters())
end

function changePage(delta)
    local page = browseState.page + delta
    if page < 1 or page > browseState.pages then
        return
    end
    browseState.page = page
    requestBrowse(false)
end

function onSearchChanged()
    if searchEvent then
        removeEvent(searchEvent)
    end
    searchEvent = scheduleEvent(function()
        searchEvent = nil
        requestBrowse(true)
    end, 450)
end

local function refreshGradeChips()
    for _, chip in ipairs(gradeChips) do
        chip:setChecked(chip.gradeKey == gradeFilter)
    end
end

function setGradeFilter(key)
    gradeFilter = key
    refreshGradeChips()
    requestBrowse(true)
end

-- ---------------------------------------------------------------- the filter

-- a search ignores accents and capitals: "critico" finds the one with its accent
local PLAIN = {}
for letters, plain in pairs({ ['\224\225\226\227\228'] = 'a', ['\232\233\234'] = 'e', ['\236\237'] = 'i', ['\242\243\244\245'] = 'o', ['\249\250\252'] = 'u', ['\231'] = 'c' }) do
    for letter in letters:gmatch('.') do
        PLAIN[letter] = plain
        PLAIN[string.char(letter:byte() - 32)] = plain
    end
end

-- a spell or a rune by its name alone: "Exevo Gran Mas Frigo", "Sudden Death Rune"
local function shortName(label)
    return label:match('^(Ex.+) Damage$') or label:match('^(Ex.+) Healing$') or label:match('^(.+ Rune) Damage$')
        or bonusInLanguage(label)
end

local function plainText(text)
    return (text:gsub('[\192-\255]', PLAIN):lower())
end

-- the button says how many are on, also with the filter closed
local function refreshFilterButton()
    local button = window.browsePanel.filterButton
    local count = #picks + (topPrice and 1 or 0)
    button:setText(count > 0 and tr('Filters (%d)', count) or tr('Filters'))
    button:setChecked(filtersOpen)
    -- (an older server does not know it: no button)
    button:setWidth(bonusByKey and 84 or 0)
    button:setVisible(bonusByKey ~= nil)
    window.details.filters.clearButton:setEnabled(filtered())
end

local function pickedBonus(key)
    for index, pick in ipairs(picks) do
        if pick.key == key then
            return index, pick
        end
    end
end

local function layPicked()
    window.details.filters.picked:setHeight(math.max(0, #picks * 22 - 2))
end

local function bonusRow(parent, bonus, onClick)
    local row = g_ui.createWidget('BonusRow', parent)
    row.name:setText(shortName(bonus.label))
    row.onClick = onClick
    return row
end

-- the bonuses the offers of this search have, less the ticked ones
function refreshBonuses()
    local pane = window and window.details.filters
    if not pane or not bonusByKey then
        return
    end
    local query = plainText(pane.bonusEdit:getText()):trim()
    pane.bonusList:destroyChildren()
    local count = 0
    for _, entry in ipairs(bonusesForSale) do
        local bonus, highest = bonusByKey[entry[1]], tonumber(entry[2])
        if bonus and highest and not pickedBonus(bonus.key)
            and (query == '' or plainText(bonusInLanguage(bonus.label)):find(query, 1, true) or plainText(bonus.label):find(query, 1, true)) then
            local row = bonusRow(pane.bonusList, bonus, function()
                pickBonus(bonus.key)
            end)
            row.bonusKey = bonus.key
            row.highest:setText(bonusValue(bonus, highest))
            count = count + 1
        end
    end
    pane.caption:setVisible(count > 0)
    pane.bonusEmpty:setVisible(count == 0 and query ~= '')
    pane.bonusScroll:setVisible(count * 20 > pane.bonusList:getHeight())
end

local function readMin(text)
    local number = text:gsub(',', '.'):match('^%s*(%d+%.?%d*)')
    number = tonumber(number)
    return number and number > 0 and number or nil
end

-- ticked: it goes to the top with the field of its least value, ready to type
function pickBonus(key)
    local bonus = bonusByKey and bonusByKey[key]
    if not bonus or pickedBonus(key) then
        return
    end
    local pick = { key = key }
    pick.row = bonusRow(window.details.filters.picked, bonus, function()
        unpickBonus(key)
    end)
    pick.row.check:setChecked(true)
    pick.row.name:setColor('#ffffff')
    pick.row.highest:setVisible(false)
    local edit = pick.row.min
    edit:setVisible(true)
    edit:mergeStyle({ placeholder = tr('min.') .. (bonus.unit ~= '' and ' ' .. bonus.unit or '') })
    edit.onTextChange = function(_, text)
        local min = readMin(text)
        if min ~= pick.min then
            pick.min = min
            onSearchChanged()
        end
    end
    table.insert(picks, pick)
    layPicked()
    -- (the name it was found by is done with)
    window.details.filters.bonusEdit:setText('', true)
    refreshBonuses()
    refreshFilterButton()
    requestBrowse(true)
    -- (the keyboard goes to it only with all that holds it in focus)
    local widget = edit
    while widget and widget ~= window do
        widget:focus()
        widget = widget:getParent()
    end
end

function unpickBonus(key)
    local index, pick = pickedBonus(key)
    if not index then
        return
    end
    table.remove(picks, index)
    pick.row:destroy()
    layPicked()
    refreshBonuses()
    refreshFilterButton()
    requestBrowse(true)
end

function onTopPriceChanged()
    local price = readGold(window.details.filters.priceRow.topEdit:getText())
    price = price and price > 0 and price < maxPrice and price or nil
    if price ~= topPrice then
        topPrice = price
        refreshFilterButton()
        onSearchChanged()
    end
end

function toggleFilters()
    filtersOpen = not filtersOpen
    clearDetails()
    refreshFilterButton()
    local list = window.browsePanel.offersList
    if filtersOpen then
        list:focusChild(nil, ActiveFocusReason)
        refreshBonuses()
        return
    end
    -- closed: the first item again, as the window opens
    local first = list:getFirstChild()
    if first then
        list:focusChild(first, MouseFocusReason)
        if not selected then
            showDetails(first.kind, first.entry)
        end
    end
end

-- Enter, which only the window hears: the first bonus found is ticked; what was
-- typed anywhere else is searched at once
function onFilterEnter()
    local pane = window.details.filters
    if pane:isVisible() and pane.bonusEdit:isActive() then
        local first = pane.bonusList:getFirstChild()
        if first then
            pickBonus(first.bonusKey)
        end
    elseif searchEvent then
        removeEvent(searchEvent)
        searchEvent = nil
        requestBrowse(true)
    end
end

local function closeFilters()
    if filtersOpen then
        filtersOpen = false
        clearDetails()
        refreshFilterButton()
    end
end

-- the bonuses the server knows (handlers.open)
local function setBonuses(list)
    bonusByKey = nil
    if type(list) == 'table' then
        bonusByKey = {}
        for _, bonus in ipairs(list) do
            bonusByKey[bonus.key] = bonus
        end
    else
        bonusesForSale = {}
        topPrice = nil
    end
    for index = #picks, 1, -1 do
        if not bonusByKey or not bonusByKey[picks[index].key] then
            picks[index].row:destroy()
            table.remove(picks, index)
        end
    end
    layPicked()
    refreshFilterButton()
end

function clearFilters()
    local panel = window.browsePanel
    panel.searchEdit:setText('', true)
    if searchEvent then
        removeEvent(searchEvent)
        searchEvent = nil
    end
    panel.categoryBox:setCurrentIndex(1, true)
    gradeFilter = nil
    refreshGradeChips()
    for _, pick in ipairs(picks) do
        pick.row:destroy()
    end
    picks, topPrice = {}, nil
    window.details.filters.bonusEdit:setText('', true)
    window.details.filters.priceRow.topEdit:setText('', true)
    layPicked()
    refreshBonuses()
    refreshFilterButton()
    requestBrowse(true)
end

function selectTab(tab)
    currentTab = tab
    closeFilters()
    window.browseTab:setChecked(tab == 'browse')
    window.sellTab:setChecked(tab == 'sell')
    window.myTab:setChecked(tab == 'my')
    window.browsePanel:setVisible(tab == 'browse')
    window.sellPanel:setVisible(tab == 'sell')
    window.myPanel:setVisible(tab == 'my')
    showBar(window.browsePanel.offersList)
    clearDetails()
    setStatus('')
    if tab == 'browse' then
        requestBrowse(false)
    elseif tab == 'sell' then
        showLoading(window.sellPanel.sellList, window.sellPanel.sellEmpty)
        send({ action = 'sellList' })
    else
        showLoading(window.myPanel.activeList, window.myPanel.activeEmpty)
        window.myPanel.soldList:destroyChildren()
        window.myPanel.soldEmpty:setVisible(false)
        send({ action = 'myOffers' })
    end
end

local function parsePrice(edit)
    return readGold((edit or detailsWidget('priceEdit')):getText())
end

function onPriceChanged()
    if not selected or not window then
        return
    end
    local price = parsePrice()
    local button = detailsWidget('actionButton')
    local breakdown = detailsWidget('breakdown')
    if selected.kind == 'sell' then
        breakdown:destroyChildren()
        local priceText = detailsWidget('priceEdit'):getText()
        local valid = price ~= nil and price > 0 and price <= maxPrice
        local ok = valid
        if sellMode == 'auction' then
            local buyNowText = detailsWidget('buyNowEdit'):getText()
            local buyNow = parsePrice(detailsWidget('buyNowEdit'))
            local buyNowOk = buyNowText:gsub('%s', '') == '' or (buyNow ~= nil and valid and buyNow > price and buyNow <= maxPrice)
            ok = valid and buyNowOk
            if valid then
                addFact(breakdown, tr('Market fee:'), tr('%d%% of the final bid', marketFee))
                addFact(breakdown, tr('You get at least:'), formatNumber(afterFee(price)), '#60f860', true)
            elseif priceText ~= '' then
                addFact(breakdown, tr('Starting bid:'), tr('type an amount like 500k'), '#f75f5f')
            end
            if valid and not buyNowOk then
                addFact(breakdown, tr('Buy now:'), tr('must be above the starting bid'), '#f75f5f')
            end
            button:setText(ok and tr('Start auction at %s', goldShort(price)) or tr('Start auction'))
        else
            if valid then
                addFact(breakdown, tr('Market fee (%d%%):', marketFee), '-' .. formatNumber(price - afterFee(price)), nil, true)
                addFact(breakdown, tr('You get:'), formatNumber(afterFee(price)), '#60f860', true)
            elseif priceText ~= '' then
                addFact(breakdown, tr('Price:'), tr('type an amount like 150k or 1,5kk'), '#f75f5f')
            else
                addFact(breakdown, tr('Market fee:'), tr('%d%% of the price', marketFee))
            end
            button:setText(valid and tr('Sell for %s', goldShort(price)) or tr('Sell'))
        end
        -- lit even without a price (greyed out it did not look like the button
        -- that sells): the click says what is missing (askPrice)
        button:setEnabled(true)
        priceIsGood = ok
    elseif selected.kind == 'offer' and selected.data.auction and not selected.data.own and not selected.data.myBid then
        local entry = selected.data
        breakdown:destroyChildren()
        local minBid = entry.minBid or 0
        local open = secondsLeft(entry) > 0
        if price and price >= minBid and price > bank then
            addFact(breakdown, tr('Missing:'), formatNumber(price - bank), '#f75f5f', true)
        elseif not price or price < minBid then
            addFact(breakdown, tr('Least bid:'), formatNumber(minBid), '#f75f5f', true)
        end
        local ok = price ~= nil and price >= minBid and price <= bank and open
        button:setEnabled(ok)
        button:setText(not open and tr('Ended') or (price and price >= minBid and tr('Bid %s', goldShort(price)) or tr('Place bid')))
    end
end

function setSellMode(mode)
    sellMode = mode
    if selected and selected.kind == 'sell' then
        -- what was typed stays
        local price, buyNow = detailsWidget('priceEdit'):getText(), detailsWidget('buyNowEdit'):getText()
        showDetails('sell', selected.data)
        detailsWidget('priceEdit'):setText(price)
        detailsWidget('buyNowEdit'):setText(buyNow)
        onPriceChanged()
    end
end

local confirmBox

local function confirm(title, message, callback)
    if confirmBox then
        confirmBox:destroy()
        confirmBox = nil
    end
    local function yes()
        confirmBox:destroy()
        confirmBox = nil
        callback()
    end
    local function no()
        confirmBox:destroy()
        confirmBox = nil
    end
    confirmBox = displayGeneralBox(title, message, {
        { text = tr('Yes'), callback = yes },
        { text = tr('No'), callback = no },
        anchor = AnchorHorizontalCenter,
    }, yes, no)
end

function onBuyNow()
    if not selected or selected.kind ~= 'offer' or not selected.data.auction then
        return
    end
    local entry = selected.data
    confirm(tr('Confirm purchase'), tr('Buy %s now for %s gold and end the auction?\nThe gold is taken from your bank balance.', itemName(entry.name), formatNumber(entry.buyNow)), function()
        send({ action = 'buy', id = entry.id })
    end)
end

-- Sell with no price, or with one the market does not take: the box to fill
-- takes the cursor and the line over the button says what goes in it
local function askPrice()
    local price = parsePrice()
    local missing = not price or price <= 0 or price > maxPrice
    local edit = detailsWidget(missing and 'priceEdit' or 'buyNowEdit')
    edit:focus()
    if missing then
        local breakdown = detailsWidget('breakdown')
        breakdown:destroyChildren()
        addFact(breakdown, sellMode == 'auction' and tr('Starting bid:') or tr('Price:'), tr('type an amount like 150k or 1,5kk'), '#f75f5f')
    end
end

function onAction()
    -- Enter in a box acts only when the button would
    if not selected or not detailsWidget('actionButton'):isEnabled() or not detailsWidget('actionButton'):isVisible() then
        return
    end
    local entry = selected.data
    local name = itemName(entry.name)
    if selected.kind == 'offer' and entry.auction then
        local amount = parsePrice()
        if not amount or amount < (entry.minBid or 0) then
            return
        end
        confirm(tr('Confirm bid'), tr('Bid %s gold on %s?\nThe gold leaves your bank now and comes back if someone outbids you.', formatNumber(amount), name), function()
            send({ action = 'bid', id = entry.id, amount = amount })
        end)
    elseif selected.kind == 'offer' then
        confirm(tr('Confirm purchase'), tr('Buy %s from %s for %s gold?\nThe gold is taken from your bank balance: %s left.', name, entry.seller or '', formatNumber(entry.price), formatNumber(bank - (entry.price or 0))), function()
            send({ action = 'buy', id = entry.id })
        end)
    elseif selected.kind == 'sell' and not priceIsGood then
        askPrice()
    elseif selected.kind == 'sell' and sellMode == 'auction' then
        local start = parsePrice()
        local buyNow = parsePrice(detailsWidget('buyNowEdit')) or 0
        local option = detailsWidget('hoursBox'):getCurrentOption()
        local hours = option and tonumber(option.data) or auctionHours[1]
        local text = tr('Auction %s for %d hours, starting at %s gold?', name, hours, formatNumber(start))
        if buyNow > 0 then
            text = text .. '\n' .. tr('Buy Now: %s gold.', formatNumber(buyNow))
        end
        text = text .. '\n' .. tr('The best bid wins at the end; the market keeps %d%%. With no bid the item comes back to you.', marketFee)
        confirm(tr('Confirm auction'), text, function()
            send({ action = 'sell', token = entry.token, mode = 'auction', startBid = start, buyNow = buyNow, hours = hours })
        end)
    elseif selected.kind == 'sell' then
        local price = parsePrice()
        -- the market keeps marketFee% of the sale (custom_market.lua SALE_TAX_PERCENT)
        confirm(tr('Confirm listing'), tr('Sell %s for %s gold?\nWhen it sells you get %s gold: the market keeps %d%%.\nThe item leaves your inventory until it sells or you cancel the offer.', name, formatNumber(price), formatNumber(afterFee(price)), marketFee), function()
            send({ action = 'sell', token = entry.token, price = price })
        end)
    elseif selected.kind == 'own' and entry.auction then
        confirm(tr('Cancel auction'), tr('Cancel the auction of %s and get the item back?', name), function()
            send({ action = 'cancel', id = entry.id })
        end)
    elseif selected.kind == 'own' then
        confirm(tr('Cancel offer'), tr('Cancel the offer of %s and get the item back?', name), function()
            send({ action = 'cancel', id = entry.id })
        end)
    end
end

-- ---------------------------------------------------------------- server

-- nil: not known yet (the window shows no balance until the server's)
local function setBank(amount)
    bank = tonumber(amount) or 0
    if window then
        window.bankLabel:setText(amount and tr('Bank: %s', formatNumber(bank)) or '')
        window.bankGold:setVisible(amount ~= nil)
    end
end

local handlers = {}
local askedOpen = false -- the window itself asked the server to open (toggle)

-- how many items were listed since the player last opened the market: the
-- number on the Market row of the bar (the server counts at login and then
-- tells each new listing as it happens)
local newListings = 0
local newsEvent

local function showNews()
    if modules.game_brevespanel and modules.game_brevespanel.setFeatureState then
        modules.game_brevespanel.setFeatureState('rarity', newListings > 0 and (newListings == 1 and tr('1 new') or tr('%d new', newListings)) or nil, '#7fd35a')
    end
end

function handlers.news(data)
    if window and window:isVisible() then
        -- the market is open: its list is what is new
        newListings = 0
    elseif data.count then
        newListings = tonumber(data.count) or 0
    else
        newListings = newListings + (tonumber(data.add) or 0)
    end
    showNews()
end

function handlers.open(data)
    newListings = 0
    showNews()
    maxPrice = data.maxPrice or maxPrice
    marketFee = tonumber(data.fee) or marketFee
    auctionStep = tonumber(data.auctionStep) or auctionStep
    if type(data.auctionHours) == 'table' and #data.auctionHours > 0 then
        auctionHours = data.auctionHours
    end
    local hoursBox = detailsWidget('hoursBox')
    hoursBox:clearOptions()
    for _, hours in ipairs(auctionHours) do
        hoursBox:addOption(hours > 24 and hours % 24 == 0 and tr('%d days', hours / 24) or tr('%d hours', hours), hours)
    end
    hoursBox:setCurrentIndex(math.min(3, #auctionHours), true)
    setBank(data.bank)
    setBonuses(data.bonuses)
    show()
    currentTab = 'browse'
    window.browseTab:setChecked(true)
    window.sellTab:setChecked(false)
    window.myTab:setChecked(false)
    window.browsePanel:setVisible(true)
    window.sellPanel:setVisible(false)
    window.myPanel:setVisible(false)
    if window.browsePanel.offersList:getChildCount() == 0 then
        showLoading(window.browsePanel.offersList, window.browsePanel.offersEmpty)
    end
    -- opened by the server (!market): its first page knows nothing of the filters
    -- this window kept
    if not askedOpen and (filtered() or window.browsePanel.sortBox:getCurrentIndex() > 1) then
        requestBrowse(true)
    end
    askedOpen = false
end

function handlers.balance(data)
    setBank(data.bank)
    -- what can be bought follows the balance
    if selected and selected.kind == 'offer' then
        showDetails('offer', selected.data)
    end
end

function handlers.browse(data)
    browseState.page = data.page or 1
    browseState.pages = data.pages or 1
    local panel = window.browsePanel
    local total = data.total or 0
    local isFiltered = filtered()
    if type(data.bonuses) == 'table' then
        bonusesForSale = data.bonuses
        refreshBonuses()
    end
    window.details.filters.clearButton:setEnabled(isFiltered)
    fillList(panel.offersList, data.offers, 'offer', panel.offersEmpty,
        isFiltered and tr('No offers match your filters.') or tr('No items are for sale right now. Be the first: open Sell.'))
    panel.clearFilters:setVisible(isFiltered and total == 0)
    if total == 0 then
        panel.pageLabel:setText('')
    elseif browseState.pages > 1 then
        panel.pageLabel:setText(tr('Page %d of %d - %d offers', browseState.page, browseState.pages, total))
    else
        panel.pageLabel:setText(total == 1 and tr('1 offer') or tr('%d offers', total))
    end
    panel.prevPage:setEnabled(browseState.page > 1)
    panel.nextPage:setEnabled(browseState.page < browseState.pages)
end

function handlers.sellList(data)
    fillList(window.sellPanel.sellList, data.items, 'sell', window.sellPanel.sellEmpty,
        tr('You have no rare item to sell. Rare items drop from rare monsters.'))
end

function handlers.myOffers(data)
    local panel = window.myPanel
    -- the auctions this player leads come after their own offers
    local active = {}
    for _, entry in ipairs(data.active or {}) do
        active[#active + 1] = entry
    end
    for _, entry in ipairs(data.bids or {}) do
        entry._kind = 'offer'
        active[#active + 1] = entry
    end
    fillList(panel.activeList, active, 'own', panel.activeEmpty,
        tr('You are selling nothing. Open Sell to put a rare item up for sale.'))
    fillList(panel.soldList, data.sold, 'sold', panel.soldEmpty)
    panel.activeTitle:setText(tr('For sale and your bids (%d)', #active))
    panel.soldTitle:setText(tr('Sold (%d)', #(data.sold or {})))
end

-- the server answers in English (custom_market.lua): the sentences with a
-- name or a price are read back and translated with their numbers
local function translateResult(message)
    if type(message) ~= 'string' then
        return message
    end
    local name, price, net, fee = message:match("^'(.+)' is now listed for (%d+) gold%. When it sells you get (%d+) %((%d+)%% market fee%)%.$")
    if name then
        return tr("%s is for sale for %s gold. When it sells you get %s.", itemName(name), formatNumber(tonumber(price)), formatNumber(tonumber(net)))
    end
    name, price = message:match("^You bought '(.+)' for (%d+) gold%.$")
    if name then
        return tr("You bought %s for %s gold. It went to your backpack (or to your store inbox if it did not fit).", itemName(name), formatNumber(tonumber(price)))
    end
    local amount
    amount, name = message:match("^Your bid of (%d+) gold on '(.+)' is the highest now%.$")
    if amount then
        return tr("Your bid of %s gold on %s is the highest now.", formatNumber(tonumber(amount)), itemName(name))
    end
    amount = message:match("^The bid must be at least (%d+) gold%.$")
    if amount then
        return tr('The bid must be at least %s gold.', formatNumber(tonumber(amount)))
    end
    local hours, start
    name, hours, start = message:match("^'(.+)' is up for auction for (%d+) hours, starting at (%d+) gold")
    if name then
        return tr("%s is up for auction for %d hours, starting at %s gold.", itemName(name), tonumber(hours), formatNumber(tonumber(start)))
    end
    name = message:match("^Your listing was cancelled%. '(.+)' has been returned to you%.$")
    if name then
        return tr("Offer cancelled: %s is back with you.", itemName(name))
    end
    if message:find('%', 1, true) then
        return message
    end
    return tr(message)
end

function handlers.result(data)
    local text = translateResult(data.message)
    if data.ok then
        -- the detail panel says what happened, where the item was
        setStatus('')
        clearDetails(text, true)
    else
        setStatus(text, false)
    end
    if data.refresh == 'browse' and currentTab == 'browse' then
        requestBrowse(false)
    elseif data.ok and currentTab == 'my' then
        -- a bid or Buy Now from My Offers
        send({ action = 'myOffers' })
    end
end

local function onMarketOpcode(protocol, opcode, data)
    if type(data) ~= 'table' then
        return
    end
    local handler = handlers[data.action]
    if handler and window then
        handler(data)
    end
end

-- ---------------------------------------------------------------- window

local function setupCombo(combo, options)
    combo:clearOptions()
    for _, option in ipairs(options) do
        combo:addOption(tr(option.label), option.key)
    end
    combo:setCurrentIndex(1, true)
    combo.onOptionChange = function()
        requestBrowse(true)
    end
end

-- the names are Latin: the tooltip says which grade is the stronger one
local GRADE_ORDER = {
    uncommon = 'Grade 1 of 5, the weakest',
    rare = 'Grade 2 of 5',
    epic = 'Grade 3 of 5',
    legendary = 'Grade 4 of 5, the best the Upgrade makes',
    mythic = 'Grade 5 of 5, the best: the Upgrade does not reach it',
}

local function setupGradeChips()
    local holder = window.browsePanel.grades
    holder:destroyChildren()
    gradeChips = {}
    -- the grades share what "All grades" leaves of the row (the panel's
    -- width: the row's own is not laid out while the window is hidden)
    local spacing = 4
    local width = window.browsePanel:getWidth()
    local rest = width - GRADE_CHIPS[1].width - spacing * (#GRADE_CHIPS - 1)
    -- each grade's share goes by the length of its word (equal shares no
    -- longer fit "Legendarius" since the unique grade got its chip)
    local weights, total = {}, 0
    for index, chip in ipairs(GRADE_CHIPS) do
        weights[index] = chip.key and (#rarityOf(chip.key).label + 3) or 0
        total = total + weights[index]
    end
    local used = 0
    for index, chip in ipairs(GRADE_CHIPS) do
        local widget = g_ui.createWidget('GradeChip', holder)
        widget.gradeKey = chip.key
        if chip.key then
            local rarity = rarityOf(chip.key)
            widget:setText(rarity.label)
            -- in the style, not setColor: the hover and checked states give
            -- the style's colour back when they end
            widget:mergeStyle({ color = rarity.color })
            widget:setTooltip(tr(GRADE_ORDER[chip.key] or 'Only %s items', rarity.label))
            local share = index == #GRADE_CHIPS and (rest - used) or math.floor(rest * weights[index] / total)
            used = used + share
            widget:setWidth(share)
        else
            widget:setText(tr(chip.label))
            widget:setWidth(chip.width)
        end
        widget.onClick = function()
            setGradeFilter(chip.key)
        end
        table.insert(gradeChips, widget)
    end
    refreshGradeChips()
end

function show()
    if not window then
        return
    end
    window:show()
    window:raise()
    window:focus()
    if marketButton then
        marketButton:setOn(true)
    end
end

function hide()
    if not window then
        return
    end
    closeFilters()
    window:hide()
    if marketButton then
        marketButton:setOn(false)
    end
    if confirmBox then
        confirmBox:destroy()
        confirmBox = nil
    end
end

function toggle()
    if window and window:isVisible() then
        hide()
    else
        -- (with what the window still filters by, so its first page is right)
        local request = currentFilters()
        request.action, request.page = 'open', 1
        askedOpen = true
        send(request)
    end
end

local function onGameStart()
    if not marketButton and modules.game_brevespanel then
        marketButton = modules.game_brevespanel.addFeature('rarity', toggle)
    end
    if not marketButton and modules.game_mainpanel then
        marketButton = modules.game_mainpanel.addToggleButton('rarityMarketButton', tr('Rarity Market'),
            '/game_raritymarket/images/button', toggle, false, 20)
    end
    -- the new listings, each client at its own moment after the login
    if newsEvent then
        removeEvent(newsEvent)
    end
    newsEvent = scheduleEvent(function()
        newsEvent = nil
        if g_game.isOnline() then
            send({ action = 'news' })
        end
    end, g_game.spreadDelay and g_game.spreadDelay(3000, 9000) or 3000)
end

local function onGameEnd()
    hide()
    clearDetails()
    newListings = 0
    if window then
        window.browsePanel.offersList:destroyChildren()
    end
    if newsEvent then
        removeEvent(newsEvent)
        newsEvent = nil
    end
end

-- the auction clocks of the list and the details, once a second
local function tickAuctions()
    if not window or not window:isVisible() then
        return
    end
    for _, list in ipairs({ window.browsePanel.offersList, window.myPanel.activeList }) do
        for _, row in ipairs(list:getChildren()) do
            if row.auctionEntry then
                showTimeLeft(row)
            end
        end
    end
    if selected and selected.data.auction and (selected.kind == 'offer' or selected.kind == 'own') then
        local entry = selected.data
        local left = secondsLeft(entry)
        local timeRow = detailsWidget('timeFact')
        if timeRow then
            timeRow.value:setText(timeText(left))
            timeRow.value:setColor(left > 0 and left < 3600 and '#f7a55f' or '#c0c0c0')
        end
        if left <= 0 and selected.kind == 'offer' then
            detailsWidget('actionButton'):setEnabled(false)
            detailsWidget('buyNowButton'):setEnabled(false)
        end
    end
end

-- a window made lower (fitToScreen) keeps the words and the buttons and gives
-- up the big picture, which the item's card has
local STAGE_HEIGHT = 136

local function fitStage()
    local stage = window.details.content.stage
    local height = STAGE_HEIGHT - (window.fullHeight - window:getHeight())
    if height < 72 then
        height = 0
    end
    stage:setHeight(height)
    stage:setVisible(height > 0)
    local item = height < 104 and 64 or 96
    stage.item:setSize({ width = item, height = item })
    for _, list in ipairs({ window.browsePanel.offersList, window.sellPanel.sellList, window.myPanel.soldList }) do
        showBar(list)
    end
end

function init()
    window = g_ui.displayUI('raritymarket')
    window:hide()
    window.browsePanel.offersList:setVerticalScrollBar(window.offersScroll)
    window.fullHeight = window:getHeight()
    connect(window, { onGeometryChange = fitStage })
    window:fitToScreen(560)

    setupCombo(window.browsePanel.categoryBox, CATEGORIES)
    setupCombo(window.browsePanel.sortBox, SORTS)
    window.browsePanel.categoryBox:setTooltip(tr('Item type'))
    window.browsePanel.sortBox:setTooltip(tr('Order of the list'))
    setupGradeChips()
    detailsWidget('buyNowEdit').onEnter = onAction
    detailsWidget('priceEdit').onEnter = onAction
    auctionClock = cycleEvent(tickAuctions, 1000)
    window.details.filters.priceRow.caption:setText(tr('Price up to'))
    window.onEnter = onFilterEnter
    refreshFilterButton()
    setBank(nil)

    ProtocolGame.registerExtendedJSONOpcode(MARKET_OPCODE, onMarketOpcode)
    connect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
    if g_game.isOnline() then
        onGameStart()
    end
end

function terminate()
    if auctionClock then
        removeEvent(auctionClock)
        auctionClock = nil
    end
    disconnect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
    ProtocolGame.unregisterExtendedJSONOpcode(MARKET_OPCODE)
    if searchEvent then
        removeEvent(searchEvent)
        searchEvent = nil
    end
    if confirmBox then
        confirmBox:destroy()
        confirmBox = nil
    end
    if marketButton then
        marketButton:destroy()
        marketButton = nil
    end
    gradeChips = {}
    picks = {}
    if window then
        window:destroy()
        window = nil
    end
end
