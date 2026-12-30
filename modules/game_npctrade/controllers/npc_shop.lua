-- The shop's window (templates/npcshop.otui): Buy and Sell, a list, what is
-- chosen beside it and one button that says what it will do. What the NPC
-- trades and what the player has is npc_trader.lua's; the talk is npc_dialog.lua's.

local ROWS = 40 -- rows made at once; more come as the list is scrolled
local SEARCH_FROM = 12 -- a list shorter than this needs no search
local VALUABLE = 10000 -- gold for one: sold only after the player says so once
local STACK_LIMIT, SINGLE_LIMIT = 10000, 100 -- the server's most for one order
local ORDER_GAP = 320 -- ms between two orders (the server refuses one within 250)
local ORDER_TRIES = 4 -- times an order the server found too soon goes again
local ORDER_WAIT = 1500 -- ms for the server's answer to an order
local BAG_PRICE, BAG_SLOTS = 20, 20 -- a shopping bag of "Buy in bags"
local LOOT_POUCH_ID = 23721
local SALE_OPCODE = 161 -- the server's "sell all" of the ticked ones only
local SALE_KINDS = 1200 -- the most it takes: a packet has a limit
local SALE_WAIT = 2500 -- ms for its answer; a server without it gives none

local GREEN, ORANGE, RED = '#60f860', '#f7a55f', '#f75f5f'
local WHITE, TEXT, DIM = '#ffffff', '#dfdfdf', '#7c7c7c'

-- what the server's "sell all" leaves in the bags (Npc::onPlayerSellAllLoot):
-- the tools a hunter carries
local KEPT_TOOLS = {}
for _, id in ipairs({ 3003, 3456, 3457, 3308, 3453, 3304, 3483, 5710, 9594, 9596, 9598, LOOT_POUCH_ID }) do
    KEPT_TOOLS[id] = true
end

-- the items' names are English: what a Brazilian types for them
local SEARCH_WORDS = {
    { 'po\231\227o', 'potion' }, { 'pocao', 'potion' }, { 'po\231\245es', 'potion' }, { 'pocoes', 'potion' },
    { 'vida', 'health potion' }, { 'cura', 'health potion' }, { 'mochila', 'backpack' }, { 'bolsa', 'bag' },
    { 'espada', 'sword' }, { 'machado', 'axe' }, { 'escudo', 'shield' }, { 'arco', 'bow' }, { 'besta', 'crossbow' },
    { 'flecha', 'arrow' }, { 'corda', 'rope' }, { 'runa', 'rune' }, { 'varinha', 'wand' }, { 'comida', 'meat' },
    { 'armadura', 'armor' }, { 'capacete', 'helmet' }, { 'bota', 'boots' }, { 'cal\231a', 'legs' }, { 'perna', 'legs' }, { 'anel', 'ring' },
}
-- the words a player looks a potion up by
local POTION_WORDS = { 'vida', 'health', 'mana', 'cura', 'heal' }

local trader = controllerNpcTrader
local window, sellWindow, box
local search = ''
local shown = 0 -- rows of the list on screen
local current = {} -- the entries of the list, in its order
local quantity = {} -- entry -> how many he can sell
local note -- what the amount he typed ran into
local writing = false -- the amount field is being written by us
local bags = false
local readyAt = 0 -- no order before this (a double click is one order)
local tabWaits = false -- the shop just opened: his goods say which page
local orders -- { list, index, count, gold, waiting, event }
local askedAt = 0 -- when the last order went, for the server's words about it

local function gold(value)
    return trader:formatGold(value)
end

local function withCurrency(value)
    return gold(value) .. trader:currencyWord()
end

local function selling()
    return trader.tradeMode == trader.SELL
end

local function alive(widget)
    return widget and not widget:isDestroyed()
end

-- a text longer than its room ends in "..." and not in a cut letter
local function fit(label, text, room)
    label:setText(text)
    if label:getTextSize().width <= room then
        return true
    end
    local cut = text
    while #cut > 3 do
        cut = cut:sub(1, -2):gsub('%s+$', '')
        label:setText(cut .. '...')
        if label:getTextSize().width <= room then
            break
        end
    end
    return false
end

-- ---------------------------------------------------------------------------
-- What "Sell all" keeps, by character: `kept` what he unticked, `sold` the
-- valuable things he said yes to. Neither: a valuable thing stays, the rest goes.

local memory

local function readMemory()
    local name = g_game.getCharacterName()
    if memory and memory.name == name then
        return memory
    end
    memory = { name = name, kept = {}, sold = {} }
    local saved = g_settings.getNode('game_npctrade') or {}
    for list, field in pairs({ kept = memory.kept, sold = memory.sold }) do
        for id in tostring(saved[name .. ' ' .. list] or ''):gmatch('%d+') do
            field[tonumber(id)] = true
        end
    end
    return memory
end

local function saveMemory()
    local saved = g_settings.getNode('game_npctrade') or {}
    for _, list in ipairs({ 'kept', 'sold' }) do
        local ids = {}
        for id in pairs(memory[list]) do
            ids[#ids + 1] = id
        end
        saved[memory.name .. ' ' .. list] = 'x' .. table.concat(ids, 'x')
    end
    g_settings.setNode('game_npctrade', saved)
    g_settings.save()
end

local function valuable(entry)
    return entry.price >= VALUABLE and trader:currencyWord() ~= ''
end

-- does it go in "Sell all"?
local function goes(entry)
    local mine = readMemory()
    if mine.kept[entry.id] then
        return false
    end
    return not valuable(entry) or mine.sold[entry.id] == true
end

local function setGoes(entry, yes)
    local mine = readMemory()
    mine.kept[entry.id] = not yes and true or nil
    if valuable(entry) then
        mine.sold[entry.id] = yes and true or nil
    end
end

-- ---------------------------------------------------------------------------
-- What he can sell

local bought = {} -- item id -> true: the NPC sells it too

local function countGoods()
    quantity = {}
    local worn = trader:getEquippedCounts()
    for _, entry in ipairs(trader.sellItems or {}) do
        quantity[entry] = trader:getSellQuantity(entry.ptr, worn)
    end
end

-- may "Sell all" take it at all? As the server's: no bag, no tool, nothing
-- that is used up and that this NPC sells (potions, runes, ammunition, food)
local function isLoot(entry)
    return (quantity[entry] or 0) > 0 and not KEPT_TOOLS[entry.id] and not entry.ptr:isContainer()
        and not (bought[entry.id] and entry.ptr:isStackable())
end

local function byWorth(a, b)
    local worthA, worthB = a.price * (quantity[a] or 0), b.price * (quantity[b] or 0)
    if worthA ~= worthB then
        return worthA > worthB
    end
    return a.displayName < b.displayName
end

-- the loot he carries, dearest first
local function lootList()
    local list = {}
    for _, entry in ipairs(trader.sellItems or {}) do
        if isLoot(entry) then
            list[#list + 1] = entry
        end
    end
    table.sort(list, byWorth)
    return list
end

local function sumOf(list, wanted)
    local count, worth, kept = 0, 0, 0
    for _, entry in ipairs(list) do
        if wanted(entry) then
            count = count + quantity[entry]
            worth = worth + quantity[entry] * entry.price
        else
            kept = kept + 1
        end
    end
    return count, worth, kept
end

-- ---------------------------------------------------------------------------
-- The amount

local function limitOf(entry)
    return entry.ptr:isStackable() and STACK_LIMIT or SINGLE_LIMIT
end

-- the places in a bag `amount` of it take, and what the bags cost
local function slotsOf(entry, amount)
    return entry.ptr:isStackable() and math.ceil(amount / 100) or amount
end

local function bagsCost(entry, amount)
    if not bags or trader:currencyWord() == '' or slotsOf(entry, amount) < 5 then
        return 0
    end
    return BAG_PRICE * math.ceil(slotsOf(entry, amount) / BAG_SLOTS)
end

-- the most he can buy or sell, and what stops him there: 'gold', 'cap' or 'limit'
local function mostOf(entry)
    if selling() then
        return quantity[entry] or 0, 'have'
    end
    local most, why = limitOf(entry), 'limit'
    local money = trader:getPlayerMoney()
    local affords = entry.price > 0 and math.floor(money / entry.price) or most
    if affords < most then
        most, why = affords, 'gold'
    end
    local player = g_game.getLocalPlayer()
    local carries = entry.weight > 0 and player and math.floor(player:getFreeCapacity() / entry.weight + 0.0001) or most
    if carries < most then
        most, why = carries, 'cap'
    end
    while most > 0 and most * entry.price + bagsCost(entry, most) > money do
        most = most - 1
        why = 'gold'
    end
    return math.max(0, most), why
end

local function writeAmount()
    if not alive(window) then
        return
    end
    writing = true
    window.choice.amount:setText(tostring(trader.amount))
    writing = false
end

-- ---------------------------------------------------------------------------
-- Drawing

local function setStatus(text, color)
    if alive(window) then
        fit(window.status, text, 660 - 32 - 76 - 92 - 6 - 8)
        window.status:setColor(color or GREEN)
    end
end

local function updateAct()
    local act = window.choice.act
    local entry = trader.selectedItem
    local amount = trader.amount
    if orders then
        act:setEnabled(false)
        act:setText(tr('One moment...'))
        return
    end
    local most = entry and mostOf(entry) or 0
    act:setEnabled(entry ~= nil and most > 0 and amount > 0 and g_clock.millis() >= readyAt)
    if not entry then
        act:setText(selling() and tr('Sell') or tr('Buy'))
    elseif selling() then
        act:setText(most > 0 and tr('Sell %s for %s', gold(amount), withCurrency(entry.price * amount)) or tr('Sell'))
    else
        act:setText(tr('Buy %s for %s', gold(amount), withCurrency(entry.price * amount + bagsCost(entry, amount))))
    end
end

local function updateChoice()
    local panel = window.choice
    local entry = trader.selectedItem
    for _, id in ipairs({ 'cell', 'item', 'each', 'have', 'weight', 'amountLabel', 'less', 'more', 'amount', 'quick',
        'totalSep', 'totalLabel', 'total', 'act', 'note' }) do
        panel[id]:setVisible(entry ~= nil)
    end
    panel.option:setVisible(false)
    if not entry then
        panel:setText('')
        return
    end
    local most, why = mostOf(entry)
    if most > 0 then
        trader.amount = math.max(1, math.min(trader.amount, most))
    else
        trader.amount = selling() and 0 or 1
    end
    local amount = trader.amount
    if not panel.amount:isFocused() then
        writeAmount()
    end
    local full = fit(panel, entry.displayName, 208)
    panel.item:setItem(entry.ptr)
    modules.game_wiki.WikiItems.hover(panel.item, entry.id, entry.displayName)
    panel:setTooltip(not full and entry.displayName or '')
    panel.each:setText(tr('%s each', withCurrency(entry.price)))
    local player = g_game.getLocalPlayer()
    local have = selling() and (quantity[entry] or 0) or player and player:getInventoryCount(entry.id) or 0
    panel.have:setText(tr('you have %s', gold(have)))
    panel.weight:setVisible(not selling())
    panel.weight:setText(tr('weighs %s', weightText(entry.weight * math.max(1, amount))))

    for _, id in ipairs({ 'less', 'more', 'amount' }) do
        panel[id]:setEnabled(most > 0 and not orders)
    end
    panel.less:setEnabled(amount > 1 and not orders)
    panel.more:setEnabled(amount < most and not orders)
    for _, button in ipairs(panel.quick:getChildren()) do
        button:setEnabled(most > 0 and not orders and (button.value == 'half' and most > 1 or button.value == 'all'
            or type(button.value) == 'number' and button.value <= most))
    end

    local cost = entry.price * amount + (selling() and 0 or bagsCost(entry, amount))
    panel.total:setText(withCurrency(cost))

    -- why not, or why not more
    local text, color = '', ORANGE
    if selling() then
        if most == 0 then
            text = tr('You carry none to sell.')
        elseif valuable(entry) and not goes(entry) then
            text = tr('Valuable: it stays out of Sell all.')
        end
    elseif most == 0 then
        color = RED
        if why == 'gold' then
            text = tr('You are %s short.', withCurrency(entry.price - trader:getPlayerMoney()))
        else
            local free = player and player:getFreeCapacity() or 0
            text = free < 1 and tr('You can carry nothing more.') or tr('Too heavy: you can carry %s oz more.', oneDecimal(free))
        end
    elseif note then
        text = why == 'gold' and tr('Your gold buys %s.', gold(most))
            or why == 'cap' and tr('You can carry %s.', gold(most))
            or why == 'have' and tr('You have %s.', gold(most))
            or tr('%s at a time.', gold(most))
    end
    panel.note:setText(text)
    panel.note:setColor(color)

    -- one tick: the bags of a large purchase, or what Sell all does with it
    local option = panel.option
    option.onCheckChange = nil
    if selling() then
        if isLoot(entry) then
            option:setVisible(true)
            option:setText(tr('Goes in Sell all'))
            option:setChecked(goes(entry))
            option.onCheckChange = function(_, checked)
                setGoes(entry, checked)
                saveMemory()
                trader:refreshPlayerGoods()
            end
        end
    elseif trader:currencyWord() ~= '' and slotsOf(entry, amount) >= 5 then
        option:setVisible(true)
        option:setText(tr('In bags (+%s gold)', gold(BAG_PRICE * math.ceil(slotsOf(entry, amount) / BAG_SLOTS))))
        option:setChecked(bags)
        option.onCheckChange = function(_, checked)
            bags = checked
            updateChoice()
        end
    end
    updateAct()
end

-- `typed`: the text in the field is his, it is only touched when it runs over
local function setAmount(amount, typed)
    local entry = trader.selectedItem
    if not entry then
        return
    end
    local most = mostOf(entry)
    note = amount > most and most > 0
    trader.amount = math.max(1, math.min(amount, math.max(1, most)))
    if not typed or note then
        writeAmount()
    end
    updateChoice()
end

local function choose(entry, keepAmount)
    if trader.selectedItem == entry and keepAmount then
        updateChoice()
        return
    end
    trader.selectedItem = entry
    note = nil
    -- all he has when selling, one when buying
    trader.amount = entry and selling() and math.max(1, quantity[entry] or 0) or 1
    for _, row in ipairs(window.goods.list:getChildren()) do
        row:setOn(entry ~= nil and row.entry == entry)
    end
    if entry then
        writeAmount()
    end
    updateChoice()
end

local function rowMenu(entry, mousePos)
    local menu = g_ui.createWidget('PopupMenu')
    menu:setGameMenu(true)
    menu:addOption(tr('Look'), function()
        g_game.inspectNpcTrade(entry.ptr)
    end)
    menu:addOption(tr('Inspect'), function()
        g_game.inspectionObject(InspectObjectTypes.INSPECT_CYCLOPEDIA, entry.id)
    end)
    menu:display(mousePos)
end

local function fillRow(row, entry)
    if row.entry ~= entry then
        row.entry = entry
        row.item:setItem(entry.ptr)
        fit(row.name, entry.displayName, 176)
        modules.game_wiki.WikiItems.hover(row.item, entry.id, entry.displayName)
    end
    row:setOn(entry == trader.selectedItem)
    local have, can, price, each = '', true, withCurrency(entry.price), ''
    if selling() then
        local count = quantity[entry] or 0
        can = count > 0
        if can then
            have = tr('you have %s', gold(count))
            if isLoot(entry) and not goes(entry) then
                have = have .. ', ' .. tr('put aside')
            end
            -- (with no loot at all the button is not there either)
            if not isLoot(entry) and #lootList() > 0 then
                have = have .. ', ' .. tr('not in Sell all')
            end
            price = withCurrency(entry.price * count)
            each = count > 1 and tr('%s each', gold(entry.price)) or ''
        end
    else
        local player = g_game.getLocalPlayer()
        local count = player and player:getInventoryCount(entry.id) or 0
        can = trader:getPlayerMoney() >= entry.price
        have = count > 0 and tr('you have %s', gold(count)) or ''
    end
    row.have:setText(have)
    row.price:setText(price)
    row.each:setText(each)
    -- a single line stands in the middle of the row
    row.name:setMarginTop(have == '' and 11 or 4)
    row.price:setMarginTop(each == '' and 11 or 4)
    row.name:setColor(can and WHITE or DIM)
    row.price:setColor(can and TEXT or DIM)
    row.item:setOpacity(can and 1 or 0.5)
end

local function drawRows(count)
    local list = window.goods.list
    shown = math.min(count, #current)
    for index = 1, shown do
        local row = list:getChildByIndex(index)
        if not row then
            row = g_ui.createWidget(index % 2 == 0 and 'NpcShopRowEven' or 'NpcShopRow', list)
            row.onClick = function(self)
                choose(self.entry)
            end
            row.onMouseRelease = function(self, mousePos, button)
                if button == MouseRightButton and self.entry then
                    choose(self.entry)
                    rowMenu(self.entry, mousePos)
                    return true
                end
                return false
            end
        end
        fillRow(row, current[index])
    end
    for index = list:getChildCount(), shown + 1, -1 do
        list:getChildByIndex(index):destroy()
    end
end

local function onScroll(scroll, value)
    if shown < #current and value >= scroll:getMaximum() - 120 then
        drawRows(shown + ROWS)
    end
end

-- the rare items he carries that Gersao buys (no other NPC does): they are
-- never in the list
local function rareCount()
    local rares = trader.creatureName == 'Gersao' and modules.game_raresell
    return rares and rares.rareCount and rares.rareCount() or 0
end

local function emptyText()
    if search ~= '' and selling() then
        return tr('Nothing found here.')
    end
    if search ~= '' then
        local hint = tr('The Wiki shows who sells each item.')
        local lower = search:lower()
        for _, word in ipairs(POTION_WORDS) do
            if lower:find(word, 1, true) or lower:sub(1, 2) == 'po' then
                hint = tr("Potions: Gersao sells them, beside Ventera's temple.")
                break
            end
        end
        return tr('Nothing found here.') .. '\n\n' .. hint
    end
    if not selling() then
        return tr('Nothing for sale here.')
    end
    if not trader.playerItems then
        return tr('Loading...')
    end
    if rareCount() > 0 then
        return tr('You only have rare items to sell.\nClick Sell rares.')
    end
    local text = tr('You carry nothing that %s buys.', trader.creatureName)
    local loots = modules.game_quickloot and modules.game_quickloot.QuickLoot
    -- (said where the loot is sold, not by a NPC that buys a few things)
    if #trader.sellItems > 200 and loots and loots.priceRuleActive and loots.priceRuleActive() then
        text = text .. '\n\n' .. tr('Auto Loot only takes what is worth %d gold or more.\nYou change the price in the Auto Loot window.', loots.priceMin())
    elseif #trader.sellItems > 1 then
        text = text .. '\n\n' .. tr('Search an item to see what it pays.')
    end
    return text
end

local function buildList()
    local lower = search:lower()
    local english = lower
    for _, word in ipairs(SEARCH_WORDS) do
        if #lower >= 3 and (word[1]:find(lower, 1, true) == 1 or lower:find(word[1], 1, true) == 1) then
            english = word[2]
            break
        end
    end
    current = {}
    for _, entry in ipairs(selling() and trader.sellItems or trader.buyItems) do
        local name = entry.name:lower()
        local wanted
        if search ~= '' then
            wanted = name:find(lower, 1, true) or name:find(english, 1, true)
        else
            -- (Gersao buys 1.700 things: only what he carries is listed)
            wanted = not selling() or (quantity[entry] or 0) > 0
        end
        if wanted then
            current[#current + 1] = entry
        end
    end
    if selling() then
        table.sort(current, byWorth)
    else
        -- potions first, cheapest first: what a player comes back to buy
        table.sort(current, function(a, b)
            local potionA = a.name:lower():find('potion', 1, true) ~= nil
            local potionB = b.name:lower():find('potion', 1, true) ~= nil
            if potionA ~= potionB then
                return potionA
            end
            if potionA and a.price ~= b.price then
                return a.price < b.price
            end
            return a.name:lower() < b.name:lower()
        end)
    end
end

local function updateSellAll()
    local button = window.goods.tools.sellAll
    button:setVisible(selling())
    window.goods.tools.why:setVisible(false)
    if not selling() then
        return
    end
    if orders and #orders.list > 1 then
        button:setEnabled(false)
        button:setText(tr('Selling %d of %d', math.min(orders.index, #orders.list), #orders.list))
        return
    end
    local list = lootList()
    local _, worth = sumOf(list, goes)
    -- (tools, bags and what this NPC sells never go in it: a grey button
    -- would not say so, and a disabled one takes no tooltip)
    local why = window.goods.tools.why
    why:setVisible(#list == 0 and #current > 0 and rareCount() == 0)
    button:setVisible(#list > 0 or #current == 0)
    button:setEnabled(#list > 0 and not orders)
    button:setText(worth > 0 and tr('Sell all: %s', withCurrency(worth)) or tr('Sell all'))
end

-- the way to game_raresell's window, on both pages: with rare items and no
-- other loot the shop opens on Buy
local function updateRares()
    local strip = window.goods.rares
    local count = rareCount()
    strip:setVisible(count > 0)
    strip:setHeight(count > 0 and 28 or 0)
    if count > 0 then
        strip.text:setText(count == 1 and tr('1 rare item to sell') or tr('%d rare items to sell', count))
    end
end

-- the page again: `fresh` from the top with its first row, else as it stands
local function render(fresh)
    if not alive(window) then
        return
    end
    countGoods()
    local place
    for index, entry in ipairs(current) do
        if entry == trader.selectedItem then
            place = index
            break
        end
    end
    buildList()
    local wallet = trader:getPlayerMoney()
    window.wallet:setText(gold(wallet))
    drawRows(fresh and ROWS or math.max(ROWS, shown))
    if fresh then
        window.goods.scroll:setValue(0)
    end
    window.goods.empty:setVisible(#current == 0)
    if #current == 0 then
        window.goods.empty:setText(emptyText())
    end
    updateRares()
    updateSellAll()

    local still = false
    for _, entry in ipairs(current) do
        if entry == trader.selectedItem then
            still = true
            break
        end
    end
    if still and not fresh then
        choose(trader.selectedItem, true)
        return
    end
    -- what is sold out leaves the list, and the row that takes its place is
    -- chosen; a new page starts on the first he can pay (or sell cheaply)
    local pick = not fresh and place and current[math.min(place, #current)] or nil
    -- (never his rope or shovel: the same button would sell it next)
    if pick and selling() and search == '' and not isLoot(pick) then
        pick = nil
    end
    if not pick then
        for index = 1, math.min(8, #current) do
            local entry = current[index]
            if selling() and (search ~= '' or isLoot(entry) and not valuable(entry)) or not selling() and trader:getPlayerMoney() >= entry.price then
                pick = entry
                break
            end
        end
    end
    trader.selectedItem = nil
    -- (with only his rope and shovel left, none waits chosen beside a big Sell)
    local first = (not selling() or search ~= '' or #lootList() > 0) and current[1] or nil
    choose(pick or first)
end

local function setTab(mode)
    trader.tradeMode = mode
    window.tabBuy:setChecked(mode == trader.BUY)
    window.tabSell:setChecked(mode == trader.SELL)
    search = ''
    window.goods.tools.search:setText('')
    window.goods.tools.searchClear:setVisible(false)
    local many = #(mode == trader.BUY and trader.buyItems or trader.sellItems) > SEARCH_FROM
    window.goods.tools.search:setVisible(many)
    window.goods.tools:setVisible(many or mode == trader.SELL)
    window.goods.tools:setHeight((many or mode == trader.SELL) and 26 or 0)
    fit(window.goods, mode == trader.BUY and tr('What %s sells', trader.creatureName)
        or tr('What you can sell to %s', trader.creatureName), 360)

    local quick = window.choice.quick
    quick:destroyChildren()
    local picks = mode == trader.BUY and { { '1', 1 }, { '10', 10 }, { '100', 100 }, { '1000', 1000 }, { tr('Max'), 'all' } }
        or { { '1', 1 }, { tr('Half'), 'half' }, { tr('All of it'), 'all' } }
    local width = math.floor((221 - (#picks - 1) * 4) / #picks)
    for index, pick in ipairs(picks) do
        local button = g_ui.createWidget('NpcShopQuick', quick)
        button:setWidth(index < #picks and width or 221 - (width + 4) * (#picks - 1))
        button:setText(pick[1])
        button.value = pick[2]
        button.onClick = function()
            local entry = trader.selectedItem
            if not entry then
                return
            end
            local most = mostOf(entry)
            setAmount(pick[2] == 'all' and most or pick[2] == 'half' and math.floor(most / 2) or pick[2])
        end
    end
end

-- which page he came for: a loot buyer's opens on Sell if he has loot
local function firstTab()
    if #trader.sellItems == 0 then
        return trader.BUY
    elseif #trader.buyItems == 0 then
        return trader.SELL
    end
    countGoods()
    if #trader.sellItems > #trader.buyItems and #lootList() > 0 then
        return trader.SELL
    end
    return trader.BUY
end

function trader:setTradeMode(mode)
    if alive(window) then
        if mode ~= self.tradeMode then
            setStatus('')
        end
        setTab(mode)
        render(true)
    end
end

-- ---------------------------------------------------------------------------
-- Orders: one when he buys or sells one thing, many when Sell all keeps
-- something and the server cannot take the ticked ones at once (onSaleAnswer).
-- Each waits for the last.

local function endOrders()
    local done = orders
    orders = nil
    if not done then
        return
    end
    removeEvent(done.event)
    if #done.list > 1 and alive(window) then
        setStatus(tr('Sold %s items for %s gold.', gold(done.count), gold(done.gold)))
    end
    if alive(window) then
        render()
    end
end

local function nextOrder()
    if not orders then
        return
    end
    if orders.again then
        orders.again = false
    else
        orders.index = orders.index + 1
        orders.tries = 1
    end
    local order = orders.list[orders.index]
    if not order or not trader.isTradeOpen or not g_game.isOnline() then
        endOrders()
        return
    end
    askedAt = g_clock.millis()
    orders.waiting = true
    orders.sentAt = askedAt
    if order.buy then
        g_game.buyItem(order.ptr, order.amount, false, order.bags)
    else
        g_game.sellItem(order.ptr, order.amount, true)
    end
    if alive(window) then
        updateSellAll()
    end
    -- (no answer: refused, or lost)
    orders.event = scheduleEvent(nextOrder, ORDER_WAIT)
end

local function startOrders(list)
    if orders or #list == 0 then
        return
    end
    orders = { list = list, index = 0, count = 0, gold = 0 }
    readyAt = g_clock.millis() + 450
    if alive(window) then
        updateChoice()
    end
    nextOrder()
end

-- the goods that come after each sale: the next may go
function trader:onQueueGoods()
    if tabWaits then
        tabWaits = false
        if alive(window) then
            setTab(firstTab())
            render(true)
        end
    end
    if not orders or not orders.waiting then
        return
    end
    orders.waiting = false
    removeEvent(orders.event)
    -- (what a double click asks for twice is asked once)
    local gap = #orders.list > 1 and ORDER_GAP or 450
    orders.event = scheduleEvent(nextOrder, math.max(1, gap - (g_clock.millis() - orders.sentAt)))
end

-- "Bought ..." and "Sold ...": `raw` as the server wrote it
function trader:addTradeLine(text, raw)
    if not self.isTradeOpen then
        return
    end
    self:addTalkLine(text)
    if orders then
        local count, worth = tostring(raw or ''):match('^Sold (%d+)x .- for (%d+)')
        orders.count = orders.count + (tonumber(count) or 0)
        orders.gold = orders.gold + (tonumber(worth) or 0)
        if #orders.list > 1 then
            return
        end
    end
    -- the bags took none of it, or only a part (he paid for what came)
    local bought = tonumber(tostring(raw or ''):match('^Bought (%d+)x '))
    local asked = orders and orders.list[orders.index]
    if bought == 0 then
        setStatus(tr('Your backpack is full.'), RED)
    elseif bought and asked and asked.buy and bought < asked.amount then
        setStatus(text .. ' ' .. tr('Your backpack is full.'), ORANGE)
    else
        setStatus((text:gsub('%d%d%d%d+', gold)))
    end
end

-- the queue of a Sell all: whole kinds, so an order asked twice takes nothing more
local function queueOf(list)
    local queue = {}
    for _, entry in ipairs(list) do
        local left, limit = quantity[entry] or 0, limitOf(entry)
        while left > 0 do
            queue[#queue + 1] = { ptr = entry.ptr, amount = math.min(left, limit), whole = true }
            left = left - limit
        end
    end
    return queue
end

-- A Sell all that keeps something: the server is told which kinds go and sells
-- them at once. While it answers the shop waits, as for an order.
local function askSale()
    local protocol = g_game.getProtocolGame()
    local text = {}
    for index, entry in ipairs(orders.sale) do
        local id = entry.id
        text[index] = string.char(48 + math.floor(id / 4096), 48 + math.floor(id / 64) % 64, 48 + id % 64)
    end
    askedAt = g_clock.millis()
    trader.saleAskedAt = askedAt
    protocol:sendExtendedOpcode(SALE_OPCODE, 'sell:' .. table.concat(text))
    orders.event = scheduleEvent(function() trader:onSaleAnswer('queue') end, SALE_WAIT)
end

local function startSale(list)
    if orders then
        return
    end
    orders = { list = {}, index = 0, count = 0, gold = 0, sale = list, tries = 1 }
    readyAt = g_clock.millis() + 450
    askSale()
    if alive(window) then
        render()
    end
end

function trader:onSaleAnswer(answer)
    if not orders or not orders.sale then
        return
    end
    removeEvent(orders.event)
    if answer == 'wait' and orders.tries < ORDER_TRIES then
        orders.tries = orders.tries + 1
        orders.event = scheduleEvent(askSale, ORDER_GAP)
        return
    end
    local list = orders.sale
    orders = nil
    if answer ~= 'ok' and self.isTradeOpen and g_game.isOnline() then
        -- one kind at a time, what is still there of each
        self.saleAskedAt = nil
        countGoods()
        startOrders(queueOf(list))
    end
    if alive(window) then
        render()
    end
end

-- the server refused what was just asked ("not enough room"); too soon after
-- something else he did, it is asked again
function trader:onTradeFailure(text, raw)
    -- (a goods list that came late, of the sale before, may have passed for this
    -- order's answer: a whole kind is asked again, or it would stay in the bag)
    local order = orders and orders.list[orders.index]
    if order and (orders.waiting or order.whole) and tostring(raw):find('exhausted') then
        if orders.tries < ORDER_TRIES then
            orders.tries = orders.tries + 1
            orders.waiting = false
            orders.again = true
            removeEvent(orders.event)
            orders.event = scheduleEvent(nextOrder, ORDER_GAP)
            return
        end
    end
    if self.isTradeOpen and g_clock.millis() - askedAt < 1200 then
        setStatus(text, RED)
    end
end

-- the answer to the server's own "sell all"
function trader:onSaleMessage(text, raw)
    if not self.isTradeOpen or g_clock.millis() - (self.saleAskedAt or -9999) > 5000 then
        return
    end
    self.saleAskedAt = nil
    local count, worth = tostring(raw or ''):match('^You sold (%d+) items? from your bags for (%d+)')
    if count then
        setStatus(tr('Sold %s items for %s gold.', gold(count), gold(worth)))
    else
        setStatus(text, ORANGE)
    end
end

local function closeBox()
    if alive(box) then
        box:destroy()
    end
    box = nil
end

function trade()
    local entry = trader.selectedItem
    if not entry or orders or g_clock.millis() < readyAt then
        return
    end
    local most = mostOf(entry)
    local amount = math.min(trader.amount, most)
    if amount < 1 then
        return
    end
    if not selling() then
        startOrders({ { ptr = entry.ptr, amount = amount, buy = true, bags = bags and bagsCost(entry, amount) > 0 } })
        return
    end
    local function sell()
        closeBox()
        local list, left, limit = {}, amount, limitOf(entry)
        while left > 0 do
            list[#list + 1] = { ptr = entry.ptr, amount = math.min(left, limit) }
            left = left - limit
        end
        startOrders(list)
    end
    if valuable(entry) and not alive(box) then
        box = displayGeneralBox(tr('Sell'), tr('Sell %s %s for %s?\nThis is a valuable item. A sold item does not come back.',
            gold(amount), entry.displayName, withCurrency(entry.price * amount)),
            { { text = tr('Sell'), callback = sell }, { text = tr('Cancel'), callback = closeBox } }, nil, closeBox)
        return
    end
    sell()
end

-- ---------------------------------------------------------------------------
-- Sell all

function closeSellAll()
    if alive(sellWindow) then
        sellWindow:destroy()
    end
    sellWindow = nil
end

local function updateSellWindow()
    local list = {}
    for _, row in ipairs(sellWindow.list:getChildren()) do
        list[#list + 1] = row.entry
        local ticked = row.pick:isChecked()
        row.name:setColor(ticked and WHITE or DIM)
        row.price:setColor(ticked and TEXT or DIM)
        row.item:setOpacity(ticked and 1 or 0.5)
    end
    local count, worth = sumOf(list, function(entry) return sellWindow.ticks[entry] end)
    sellWindow.sell:setEnabled(count > 0)
    sellWindow.sell:setText(count == 0 and tr('Nothing ticked')
        or count == 1 and tr('Sell %s for %s', 1, withCurrency(worth))
        or tr('Sell %s items for %s', gold(count), withCurrency(worth)))
end

function openSellAll()
    if not alive(window) or orders then
        return
    end
    closeSellAll()
    countGoods()
    local list = lootList()
    if #list == 0 then
        return
    end
    -- the valuable ones he never decided about come first, unticked; then what
    -- goes, and what stays at the end (report 219, 2026-12-29)
    local function place(entry)
        if goes(entry) then
            return 2
        end
        return readMemory().kept[entry.id] and 3 or 1
    end
    table.sort(list, function(a, b)
        local placeA, placeB = place(a), place(b)
        if placeA ~= placeB then
            return placeA < placeB
        end
        return byWorth(a, b)
    end)
    sellWindow = g_ui.loadUI('/game_npctrade/templates/npcsellall', rootWidget)
    sellWindow:setText(tr('Sell all to %s', trader.creatureName))
    local whole, room = 36 + 16 + 14 + 8 + 2 + #list * 36 + 8 + 28 + 8 + 2 + 8 + 28, math.min(440, rootWidget:getHeight() - 20)
    sellWindow:setHeight(math.min(whole, room))
    sellWindow.scroll:setVisible(whole > room)
    sellWindow.ticks = {}
    for index, entry in ipairs(list) do
        local row = g_ui.createWidget(index % 2 == 0 and 'NpcSellAllRowEven' or 'NpcSellAllRow', sellWindow.list)
        row.entry = entry
        row.item:setItem(entry.ptr)
        modules.game_wiki.WikiItems.hover(row.item, entry.id, entry.displayName)
        local asks = valuable(entry) and not goes(entry)
        fit(row.name, gold(quantity[entry]) .. 'x ' .. entry.displayName, asks and 125 or 220)
        if asks then
            row.name:setText(row.name:getText() .. ' (' .. tr('valuable') .. ')')
        end
        row.price:setText(withCurrency(entry.price * quantity[entry]))
        sellWindow.ticks[entry] = goes(entry)
        row.pick:setChecked(goes(entry))
        row.onClick = function(self)
            local yes = not self.pick:isChecked()
            self.pick:setChecked(yes)
            sellWindow.ticks[entry] = yes
            updateSellWindow()
        end
    end
    updateSellWindow()
    sellWindow:raise()
    sellWindow:focus()
end

-- something worn that the server's count leaves out (a ring half used) hides
-- an unused one in the bag from our list, and the server's "sell all" would
-- take that one unseen
local function hidesOne(entry)
    if (quantity[entry] or 0) > 0 or (trader.playerItems or {})[entry.id .. '_' .. entry.ptr:getSubType()] == nil then
        return false
    end
    local ptr = entry.ptr
    return ptr:hasWearOut() or ptr:hasExpire() or ptr:hasClockExpire() or ptr:hasExpireStop()
end

function sellTicked()
    if not alive(sellWindow) or orders then
        return
    end
    countGoods()
    local list, everything = {}, true
    for _, row in ipairs(sellWindow.list:getChildren()) do
        local entry = row.entry
        local ticked = sellWindow.ticks[entry]
        -- his last choice is the next one's start, the valuable ones too
        -- (report 230, 2026-12-29: he ticked them one by one every time)
        setGoes(entry, ticked == true)
        if not ticked then
            everything = false
        elseif (quantity[entry] or 0) > 0 then
            list[#list + 1] = entry
        end
    end
    saveMemory()
    -- (loot that came into the bags while the window was open was not on it)
    for _, entry in ipairs(lootList()) do
        if not sellWindow.ticks[entry] then
            everything = false
        end
    end
    for _, entry in ipairs(trader.sellItems) do
        if hidesOne(entry) then
            everything = false
        end
    end
    closeSellAll()
    if everything and #list > 1 then
        -- asked to sell the loot pouch itself, the server sells what this NPC
        -- buys from every bag, but nothing worn, rare, tiered, imbued or
        -- marked by a quest, no tool and no supply it sells
        trader.saleAskedAt = g_clock.millis()
        askedAt = trader.saleAskedAt
        readyAt = askedAt + 450
        g_game.sellItem(Item.create(LOOT_POUCH_ID), 1, true)
        updateAct()
        scheduleEvent(function()
            if alive(window) then
                updateAct()
            end
        end, 460)
        return
    end
    -- (a NPC paid in something else sells kind by kind)
    if #list > 1 and #list <= SALE_KINDS and trader:currencyWord() ~= '' and g_game.getProtocolGame() then
        startSale(list)
        return
    end
    startOrders(queueOf(list))
end

-- ---------------------------------------------------------------------------
-- The window

-- a low screen makes the list shorter
local function fitWindow()
    if alive(window) then
        window:setHeight(math.min(500, rootWidget:getHeight() - 16))
    end
end

local function build()
    window = g_ui.loadUI('/game_npctrade/templates/npcshop', rootWidget)
    window.tabBuy.onClick = function() trader:setTradeMode(trader.BUY) end
    window.tabSell.onClick = function() trader:setTradeMode(trader.SELL) end
    connect(window.goods.scroll, { onValueChange = onScroll })

    local tools = window.goods.tools
    tools.search.onTextChange = function(_, text)
        if text == search then
            return
        end
        search = text
        tools.searchClear:setVisible(text ~= '')
        render(true)
    end

    local choice = window.choice
    choice.amount:setValidCharacters('0123456789')
    choice.amount.onTextChange = function(_, text)
        if writing then
            return
        end
        setAmount(tonumber(text) or 1, true)
    end
    choice.amount.onFocusChange = function(_, focused)
        if focused then
            choice.amount:selectAll()
        else
            writeAmount()
        end
    end
    choice.amount.onMouseWheel = function(_, _, direction)
        setAmount(trader.amount + (direction == MouseWheelUp and 1 or -1))
        return true
    end
    choice.amount.onKeyDown = function(_, keyCode)
        if keyCode == KeyEnter or keyCode == KeyNumEnter then
            trade()
            return true
        end
        return false
    end
    -- held, the steps grow
    for id, way in pairs({ less = -1, more = 1 }) do
        g_mouse.bindAutoPress(choice[id], function(_, _, _, held)
            if choice[id]:isEnabled() then
                setAmount(trader.amount + way * (held > 2500 and 25 or held > 1200 and 5 or 1))
            end
        end, 350, MouseLeftButton, 60)
    end
    connect(rootWidget, { onGeometryChange = fitWindow })
    window.onDestroy = function()
        disconnect(rootWidget, { onGeometryChange = fitWindow })
        window = nil
    end
end

function trader:openShopWindow(again)
    bought = {}
    for _, entry in ipairs(self.buyItems) do
        bought[entry.id] = true
    end
    if not again then
        self.playerItems = nil
        bags = false
    end
    self:nameWho()
    self:hideTalk()
    if not alive(window) then
        build()
        again = false
    end
    window:setText(self.creatureName)
    fitWindow()
    if type(self.outfit) == 'table' then
        window.npc:setOutfit(self.outfit)
        window.npc:setCenter(true)
    end
    local coins = self:currencyWord() ~= ''
    window.walletLabel:setText(coins and tr('Your gold') or tr('You have'))
    window.wallet.gold:setVisible(coins)
    window.wallet.coin:setVisible(not coins)
    window.wallet.coin:setItemId(self.currencyId)
    window.wallet:setTooltip(coins and tr('What you carry and what is in the bank') or self.currencyName)
    -- a NPC that only sells has one page
    local both = #self.buyItems > 0 and #self.sellItems > 0
    window.tabSell:setVisible(#self.sellItems > 0)
    window.tabBuy:setVisible(#self.buyItems > 0)
    window.tabSell:setMarginLeft(both and 4 or -128)
    setStatus('')
    window:show()
    window:raise()
    window:focus()
    if again then
        render()
        return
    end
    setTab(firstTab())
    render(true)
    tabWaits = true
end

function trader:refreshPlayerGoods()
    render()
    if alive(sellWindow) and orders then
        closeSellAll()
    end
end

-- every way out of the shop
function trader:closeShopWindow()
    if orders then
        removeEvent(orders.event)
        orders = nil
    end
    if self.goodsRefreshEvent then
        removeEvent(self.goodsRefreshEvent)
        self.goodsRefreshEvent = nil
    end
    closeBox()
    closeSellAll()
    tabWaits = false
    current, quantity, shown = {}, {}, 0
    if alive(window) then
        window:destroy()
    end
    window = nil
end

function trader:shopIsShown()
    return alive(window) and window:isVisible()
end

-- Close, Escape: the shop and the talk (the server stops sending the goods)
function closeShop()
    local open = trader.isTradeOpen
    trader:onCloseNpcTrade()
    if g_game.isOnline() then
        if open then
            g_game.closeNpcTrade()
        end
        trader:endTalk()
    end
end

function clearSearch()
    if alive(window) then
        window.goods.tools.search:setText('')
    end
end

function openRares()
    -- (it stands over the shop: nothing of the shop stays open under it)
    closeBox()
    closeSellAll()
    setStatus('')
    if modules.game_raresell and modules.game_raresell.askList then
        modules.game_raresell.askList()
    end
end

-- game_raresell: how many rare items he carries that this NPC buys
function trader:onRareCount()
    if alive(window) then
        updateRares()
        if #current == 0 then
            window.goods.empty:setText(emptyText())
        end
    end
end

trader:registerExtendedOpcode(SALE_OPCODE, function(_, _, answer)
    trader:onSaleAnswer(answer)
end)
