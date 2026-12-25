-- Rarity Market: buy and sell the rarity items that drop from monsters.
-- Talks to the server script custom_market.lua through extended opcode
-- MARKET_OPCODE with JSON payloads; every rule (ownership, prices, races)
-- is enforced on the server, this window only displays and asks.

local MARKET_OPCODE = 120
local FRAME_SIZE = 34

-- one entry per rarity grade the server writes into rar_rarity
local RARITIES = {
    none      = { label = 'Common',    color = '#c8c8c8', frame = 0 },
    uncommon  = { label = 'Communis',  color = '#63c08a', frame = 1 },
    rare      = { label = 'Rarus',     color = '#4f8fe8', frame = 2 },
    epic      = { label = 'Praeclarus',color = '#a679e6', frame = 3 },
    legendary = { label = 'Legendarius',color = '#e2a443', frame = 4 },
    mythic    = { label = 'Mythicus',  color = '#e8e4ff', frame = 5 },
    -- a unique item (the server's scripts/rarity/unique.lua): frames.png has
    -- its frame seventh; its icon carries its own shader (entry.shader,
    -- "Unique - <key>", drawn by applyFrame as any other)
    unique    = { label = 'Unicus',    color = '#ff6a2c', frame = 6 },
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

-- what a category is called on one item (the card's "type" line)
local CATEGORY_NAMES = {
    weapon = 'Weapon', shield = 'Shield', armor = 'Body armor', jewelry = 'Ring or amulet', other = 'Other item',
}

-- the grade quick filter over the list: a chip each
local GRADE_CHIPS = {
    { key = nil, label = 'All grades', width = 72 },
    { key = 'uncommon' }, { key = 'rare' }, { key = 'epic' }, { key = 'legendary' }, { key = 'mythic' },
    -- { key = 'unique' }: off with the unique items (the server's RarityUniques.enabled)
}

local SORTS = {
    { key = 'newest', label = 'Newest first' },
    { key = 'price_asc', label = 'Lowest price' },
    { key = 'price_desc', label = 'Highest price' },
    { key = 'ending', label = 'Ending soon' },
    { key = 'oldest', label = 'Oldest first' },
}

-- fixed prices, auctions or both (custom_market.lua: request.kind)
local KINDS = {
    { key = nil, label = 'Price and auction' },
    { key = 'fixed', label = 'Fixed price' },
    { key = 'auction', label = 'Auctions' },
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
local searchEvent
local maxPrice = 999999999
local bank = 0
-- auctions (custom_market.lua): the times a seller may pick, the least raise
-- and the market fee, as the server says on open
local auctionHours = { 1, 3, 6, 12, 24 }
local auctionStep = 5
local marketFee = 5
local sellMode = 'fixed'
local auctionClock

local function formatNumber(value)
    return comma_value(math.floor(tonumber(value) or 0))
end

-- 8000 -> "8k", 21500 -> "21,5k", 1200000 -> "1,2kk" (as the Tasks window)
local function goldShort(value)
    value = tonumber(value) or 0
    local function short(v, unit)
        local text = (math.floor(v * 10 + 0.5) % 10 == 0) and string.format('%d', math.floor(v + 0.5)) or oneDecimal(math.floor(v * 10) / 10)
        return text .. unit
    end
    if value >= 1000000 then
        return short(value / 1000000, 'kk')
    elseif value >= 1000 then
        return short(value / 1000, 'k')
    end
    return formatNumber(value)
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

local function applyFrame(frame, entry, size)
    local rarity = rarityOf(entry.rarity)
    frame:setImageClip(string.format('%d 0 %d %d', rarity.frame * FRAME_SIZE, FRAME_SIZE, FRAME_SIZE))
    local itemWidget = frame.item
    local item = Item.create(entry.itemId, 1)
    if entry.shader and entry.shader ~= '' then
        item:setShader(entry.shader)
    end
    itemWidget:setItem(item)
    if size then
        itemWidget:setSize({ width = size, height = size })
    end
    if ItemsDatabase and ItemsDatabase.setFrameGems then
        local tags = {}
        for _, tag in ipairs(entry.tags or {}) do
            if #tags < 2 and ItemsDatabase.elementColors[tag] then
                table.insert(tags, tag)
            end
        end
        ItemsDatabase.setFrameGems(frame, tags)
    end
end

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

local function shorten(text, maxLen)
    if #text <= maxLen then
        return text
    end
    return text:sub(1, maxLen - 3) .. '...'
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

-- a "[color=..]Legendarius[/color]  Sacer  Mortifer" line
local function gradeText(entry, withType)
    local rarity = rarityOf(entry.rarity)
    local parts = { string.format('[color=%s]%s[/color]', rarity.color, rarity.label) }
    for _, tag in ipairs(entry.tags or {}) do
        table.insert(parts, string.format('[color=%s]%s[/color]', ELEMENT_COLORS[tag] or '#c0c0c0', tag))
    end
    if withType and entry.category and CATEGORY_NAMES[entry.category] then
        table.insert(parts, string.format('[color=#909090]%s[/color]', tr(CATEGORY_NAMES[entry.category])))
    end
    return table.concat(parts, '[color=#707070]  -  [/color]')
end

local function affixSummary(entry)
    if entry.lines and #entry.lines > 0 then
        local lines = {}
        for i, line in ipairs(entry.lines) do
            lines[i] = bonusInLanguage(line)
        end
        return table.concat(lines, ', ')
    end
    return tr('No bonus attributes')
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

local function clearDetails(message, ok)
    selected = nil
    if not window then
        return
    end
    window.details:setText(tr('Details'))
    window.details.content:setVisible(false)
    window.details.placeholder:setVisible(true)
    window.details.placeholder:setText(message or tr('Select an item to see its details.') .. '\n' .. (currentTab == 'browse' and tr('You pay with the gold in your bank.')
        or tr('The sale goes to your bank, minus the %d%% fee.', marketFee)))
    window.details.placeholder:setColor(message and (ok == false and '#f75f5f' or '#60f860') or '#909090')
end

local function detailsWidget(id)
    return window.details.content:recursiveGetChildById(id)
end

-- the numbers of an auction under the card: time, current bid, who leads
local function auctionFacts(box, entry, own)
    local left = secondsLeft(entry)
    local timeRow = addFact(box, tr('Ends in:'), timeText(left), left > 0 and left < 3600 and '#f7a55f' or nil)
    timeRow:setId('timeFact')
    if entry.bids then
        local leader = entry.myBid and tr('you') or (own and tr('someone bid') or tr('another player'))
        addFact(box, tr('Current bid:'), formatNumber(entry.bid or entry.price), entry.myBid and '#60f860' or '#dfdfdf', true)
        addFact(box, tr('Leading:'), leader, entry.myBid and '#60f860' or nil)
    else
        addFact(box, tr('Starting bid:'), formatNumber(entry.startBid or entry.price), '#dfdfdf', true)
        addFact(box, tr('Bids:'), tr('none yet'))
    end
end

local function showDetails(kind, entry)
    selected = { kind = kind, data = entry }
    local details = window.details
    local content = details.content
    details.placeholder:setVisible(false)
    content:setVisible(true)

    local rarity = rarityOf(entry.rarity)
    applyFrame(content.bigFrame, entry, 64)

    content.name:setText(itemName(entry.name))
    content.name:setColor(rarity.color)
    content.rarity:setText(rarity.label)
    content.rarity:setColor(rarity.color)
    if entry.tags and #entry.tags > 0 then
        local parts = {}
        for _, tag in ipairs(entry.tags) do
            table.insert(parts, string.format('[color=%s]%s[/color]', ELEMENT_COLORS[tag] or '#c0c0c0', tag))
        end
        content.tags:parseColoredText(string.format('[color=#909090]%s[/color] %s', tr('Essence:'), table.concat(parts, '  ')))
    else
        content.tags:setText(tr('No essence'))
        content.tags:setColor('#707070')
    end
    content.kindLabel:setText(entry.category and CATEGORY_NAMES[entry.category] and tr(CATEGORY_NAMES[entry.category]) or '')

    -- the item's own numbers
    content.facts:destroyChildren()
    if (entry.attack or 0) > 0 then
        addFact(content.facts, tr('Attack:'), tostring(entry.attack))
    end
    if (entry.defense or 0) > 0 then
        addFact(content.facts, tr('Defense:'), tostring(entry.defense))
    end
    if (entry.armor or 0) > 0 then
        addFact(content.facts, tr('Armor:'), tostring(entry.armor))
    end
    if (entry.tier or 0) > 0 then
        addFact(content.facts, tr('Tier:'), tostring(entry.tier))
    end
    if (entry.weight or 0) > 0 then
        addFact(content.facts, tr('Weight:'), weightText(entry.weight / 100))
    end

    local count = #(entry.lines or {})
    content.linesTitle:setText(count == 1 and tr('1 bonus') or tr('%d bonuses', count))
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
    if count == 0 then
        local label = g_ui.createWidget('AffixLine', content.lines)
        label:setText(tr('No bonus attributes'))
        label:setColor('#909090')
    end

    if entry.foundBy and entry.foundBy ~= '' then
        local text = tr('Found by %s', entry.foundBy)
        if entry.foundDate and entry.foundDate ~= '' then
            text = text .. ' ' .. tr('on %s', entry.foundDate)
        end
        content.found:setText(text)
    else
        content.found:setText('')
    end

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
        details:setText(isAuction and tr('Auction') or tr('For sale'))
        addFact(box, tr('Seller:'), entry.own and tr('you') or (entry.seller or ''), entry.own and '#60f860' or nil)
        if isAuction then
            auctionFacts(box, entry, entry.own)
            if withBuyNow then
                addFact(box, tr('Buy now:'), formatNumber(entry.buyNow), nil, true)
            end
        else
            addFact(box, tr('Price:'), formatNumber(entry.price), '#ffffff', true)
            if not entry.own then
                local rest = bank - (entry.price or 0)
                if rest >= 0 then
                    addFact(box, tr('Bank after buying:'), formatNumber(rest), nil, true)
                else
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
        details:setText(tr('Sell'))
        local where = entry.location and entry.location ~= '' and tr(LOCATIONS[entry.location] or entry.location) or nil
        if where then
            addFact(box, tr('Where it is:'), where)
        end
        detailsWidget('modeFixed'):setChecked(not auctionSell)
        detailsWidget('modeAuction'):setChecked(auctionSell)
        priceRow.caption:setText(auctionSell and tr('Starting bid:') or tr('Your price:'))
        buyNowRow.caption:setText(tr('Buy now:'))
        hoursRow.caption:setText(tr('Duration:'))
        priceEdit:setText('')
        buyNowEdit:setText('')
        priceEdit:focus()
    elseif kind == 'own' then
        details:setText(tr('Your offer'))
        if isAuction then
            auctionFacts(box, entry, true)
            button:setText(entry.bids and tr('It has bids: cannot cancel') or tr('Cancel auction'))
            button:setEnabled(not entry.bids)
        else
            addFact(box, tr('Price:'), formatNumber(entry.price), '#ffffff', true)
            addFact(box, tr('You get when it sells:'), formatNumber(afterFee(entry.price or 0)), '#60f860', true)
            button:setText(tr('Cancel offer'))
        end
        button:setTooltip(tr('The item comes back to you'))
    else
        details:setText(tr('Sold'))
        addFact(box, tr('Sold for:'), formatNumber(entry.price), '#ffffff', true)
        addFact(box, tr('You got:'), formatNumber(afterFee(entry.price or 0)), '#60f860', true)
        button:setVisible(false)
    end
    detailsWidget('buttonRow'):setVisible(button:isVisible())
    onPriceChanged()
end

-- ---------------------------------------------------------------- lists

-- the right column of a row: price, then who and what kind of sale
local function fillRowSale(row, entry, kind)
    row.price:setText(formatNumber(entry.price))
    row.price:setColor((kind == 'offer' and not entry.own and not entry.auction and (entry.price or 0) > bank) and '#f75f5f' or '#dfdfdf')
    row.gold:setVisible(true)
    row.auctionEntry = nil
    row.sale:setColor('#909090')
    row.seller:setColor('#909090')
    if kind == 'sold' then
        row.seller:setText(tr('sold'))
        row.sale:setText(tr('you got %s', goldShort(afterFee(entry.price or 0))))
        return
    end
    if kind == 'own' then
        row.seller:setText(entry.auction and tr('your auction') or tr('your offer'))
    elseif entry.own then
        row.seller:setText(tr('your offer'))
        row.seller:setColor('#60f860')
    elseif entry.myBid then
        row.seller:setText(tr('your bid leads'))
        row.seller:setColor('#60f860')
    else
        row.seller:setText(entry.seller or '')
    end
    if entry.auction then
        row.auctionEntry = entry
        local left = secondsLeft(entry)
        row.sale:setText(tr('auction %s', timeText(left)))
        row.sale:setColor(left > 0 and left < 3600 and '#f7a55f' or '#909090')
    else
        row.sale:setText('')
    end
end

local function fillList(list, entries, kind, emptyLabel, emptyText)
    list:destroyChildren()
    -- the selection may be a row of another kind in this list (a bid in My Offers)
    local previousId = selected and (selected.kind == kind or selected.kind == 'offer') and (selected.data.id or selected.data.token)
    local reselect
    for index, entry in ipairs(entries or {}) do
        local kind = entry._kind or kind
        entry.receivedAt = entry.receivedAt or g_clock.millis()
        local row = g_ui.createWidget(index % 2 == 0 and 'MarketRowEven' or 'MarketRow', list)
        local rarity = rarityOf(entry.rarity)
        applyFrame(row.frame, entry)
        row.name:setText(shorten(itemName(entry.name), 34))
        row.name:setColor(rarity.color)
        row.grade:parseColoredText(gradeText(entry, true))
        row.info:setText(shorten(affixSummary(entry), 52))
        if kind == 'sell' then
            row.price:setText('')
            row.gold:setVisible(false)
            row.seller:setText(entry.location and entry.location ~= '' and tr(LOCATIONS[entry.location] or entry.location) or '')
            row.sale:setText('')
        else
            fillRowSale(row, entry, kind)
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
    if emptyLabel then
        emptyLabel:setVisible(#(entries or {}) == 0)
        if emptyText then
            emptyLabel:setText(emptyText)
        end
    end
    if reselect then
        list:focusChild(reselect, MouseFocusReason)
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

local function currentFilters()
    local panel = window.browsePanel
    return {
        action = 'browse',
        page = browseState.page,
        search = panel.searchEdit:getText(),
        category = panel.categoryBox:getCurrentOption().data,
        rarity = gradeFilter,
        kind = panel.kindBox:getCurrentOption().data,
        sort = panel.sortBox:getCurrentOption().data,
    }
end

local function filtered()
    local panel = window.browsePanel
    return panel.searchEdit:getText() ~= '' or panel.categoryBox:getCurrentIndex() > 1 or panel.kindBox:getCurrentIndex() > 1 or gradeFilter ~= nil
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

function clearFilters()
    local panel = window.browsePanel
    panel.searchEdit:setText('', true)
    if searchEvent then
        removeEvent(searchEvent)
        searchEvent = nil
    end
    panel.categoryBox:setCurrentIndex(1, true)
    panel.kindBox:setCurrentIndex(1, true)
    gradeFilter = nil
    refreshGradeChips()
    requestBrowse(true)
end

function selectTab(tab)
    currentTab = tab
    window.browseTab:setChecked(tab == 'browse')
    window.sellTab:setChecked(tab == 'sell')
    window.myTab:setChecked(tab == 'my')
    window.browsePanel:setVisible(tab == 'browse')
    window.sellPanel:setVisible(tab == 'sell')
    window.myPanel:setVisible(tab == 'my')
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
            button:setText(valid and tr('Start auction at %s', goldShort(price)) or tr('Start auction'))
        else
            if valid then
                addFact(breakdown, tr('Market fee (%d%%):', marketFee), '-' .. formatNumber(price - afterFee(price)), nil, true)
                addFact(breakdown, tr('You get:'), formatNumber(afterFee(price)), '#60f860', true)
            elseif priceText ~= '' then
                addFact(breakdown, tr('Price:'), tr('type an amount like 150k or 1,5kk'), '#f75f5f')
            else
                addFact(breakdown, tr('Market fee:'), tr('%d%% of the price', marketFee))
            end
            button:setText(valid and tr('Sell for %s', goldShort(price)) or tr('Type a price'))
        end
        button:setEnabled(ok)
    elseif selected.kind == 'offer' and selected.data.auction and not selected.data.own and not selected.data.myBid then
        local entry = selected.data
        breakdown:destroyChildren()
        local minBid = entry.minBid or 0
        local open = secondsLeft(entry) > 0
        if price and price >= minBid and price > bank then
            addFact(breakdown, tr('Missing:'), formatNumber(price - bank), '#f75f5f', true)
        else
            addFact(breakdown, tr('Least bid:'), formatNumber(minBid), (price and price < minBid) and '#f75f5f' or nil, true)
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
    elseif selected.kind == 'sell' and sellMode == 'auction' then
        local start = parsePrice()
        if not start or start <= 0 then
            return
        end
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
        if not price or price <= 0 then
            return
        end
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
        send({ action = 'open' })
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
            local entry = row.auctionEntry
            if entry then
                local left = secondsLeft(entry)
                row.sale:setText(tr('auction %s', timeText(left)))
                row.sale:setColor(left > 0 and left < 3600 and '#f7a55f' or '#909090')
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

function init()
    window = g_ui.displayUI('raritymarket')
    window:hide()

    setupCombo(window.browsePanel.categoryBox, CATEGORIES)
    setupCombo(window.browsePanel.sortBox, SORTS)
    setupCombo(window.browsePanel.kindBox, KINDS)
    window.browsePanel.categoryBox:setTooltip(tr('Item type'))
    window.browsePanel.kindBox:setTooltip(tr('Fixed price, auction or both'))
    window.browsePanel.sortBox:setTooltip(tr('Order of the list'))
    setupGradeChips()
    detailsWidget('buyNowEdit').onEnter = onAction
    detailsWidget('priceEdit').onEnter = onAction
    auctionClock = cycleEvent(tickAuctions, 1000)
    window.browsePanel.searchEdit.onEnter = function()
        requestBrowse(true)
    end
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
    if window then
        window:destroy()
        window = nil
    end
end
