-- What an NPC sells and buys, what the player has and what a sale does with
-- it. The window that shows it is npc_shop.lua.

-- " gold" after a price; nothing for a shop of tokens (the wallet names them)
function controllerNpcTrader:currencyWord()
    return self.currencyId == controllerNpcTrader.DEFAULT_CURRENCY_ID and ' gold' or ''
end

-- the server's npc files with a `currency`
local TOKEN_SHOPS = { Cledwyn = { 22516, 'Silver Token' }, Yana = { 22721, 'Gold Token' } }

local function newTradeEntry(ptr, name, weight, price)
    return {
        ptr = ptr,
        id = ptr:getId(),
        name = name,
        -- (the server sends some names capitalised and some not)
        displayName = name:sub(1, 1):upper() .. name:sub(2),
        weight = weight,
        price = price
    }
end

function controllerNpcTrader:onOpenNpcTrade(items, currencyId, currencyName)
    -- a list sent again while the shop is open (its prices changed) keeps the page
    local again = self.isTradeOpen
    self.isTradeOpen = true
    self:nameWho()
    -- (the client does not say the currency yet: the two that take tokens)
    local tokens = TOKEN_SHOPS[self.creatureName] or {}
    self.currencyId = currencyId or tokens[1] or self.DEFAULT_CURRENCY_ID
    self.currencyName = currencyName or tokens[2] or self.DEFAULT_CURRENCY_NAME
    self.ignoreCapacity = self.DEFAULT_IGNORE_CAPACITY
    self.ignoreEquipped = self.DEFAULT_IGNORE_EQUIPPED
    self.buyItems = {}
    self.sellItems = {}
    self.selectedItem = nil
    for _, itemData in ipairs(type(items) == "table" and items or {}) do
        local ptr, name, weight, buyPrice, sellPrice = itemData[1], itemData[2], itemData[3] / 100, itemData[4], itemData[5]
        if buyPrice > 0 then
            table.insert(self.buyItems, newTradeEntry(ptr, name, weight, buyPrice))
        end
        if sellPrice > 0 then
            table.insert(self.sellItems, newTradeEntry(ptr, name, weight, sellPrice))
        end
    end
    self:openShopWindow(again)
end

function controllerNpcTrader:getPlayerMoney()
    if self.currencyId ~= self.DEFAULT_CURRENCY_ID then
        local me = g_game.getLocalPlayer()
        return me and me:getResourceBalance(ResourceTypes.NPC_TRADE) or 0
    end
    if self.playerMoney ~= nil then
        return self.playerMoney
    end
    local player = g_game.getLocalPlayer()
    return player and player:getTotalMoney() or 0
end

-- Equipped items with an active imbuement are already excluded from the goods
-- count the server sends (Item::hasMarketAttributes), so subtracting them again
-- here would hide sellable copies the player carries in containers.
function controllerNpcTrader:onUpdateEquippedImbuements(items)
    local counts = {}
    for _, entry in ipairs(items or {}) do
        local ptr = entry.item
        if ptr then
            local hasActiveImbuement = false
            for _, slot in pairs(entry.slots or {}) do
                if slot.duration and slot.duration > 0 then
                    hasActiveImbuement = true
                    break
                end
            end
            if hasActiveImbuement then
                local id = ptr:getId()
                counts[id] = (counts[id] or 0) + ptr:getCount()
            end
        end
    end
    self.equippedImbuedCounts = counts

    if self:isLegacyMode() then
        refreshPlayerGoods()
    elseif self.isTradeOpen then
        self:refreshPlayerGoods()
    end
end

function controllerNpcTrader:getEquippedImbuedCount(itemId)
    return (self.equippedImbuedCounts and self.equippedImbuedCounts[itemId]) or 0
end

function controllerNpcTrader:startEquippedImbuementsTracking()
    self.equippedImbuedCounts = {}
    if g_game.getClientVersion() >= 1100 then
        g_game.imbuementDurations(true)
    end
end

function controllerNpcTrader:stopEquippedImbuementsTracking()
    self.equippedImbuedCounts = {}
    if g_game.getClientVersion() < 1100 or not g_game.isOnline() then
        return
    end
    local tracker = modules.game_imbuementtracker
    local trackerOn = tracker and tracker.imbuementTrackerButton and tracker.imbuementTrackerButton:isOn() or false
    g_game.imbuementDurations(trackerOn)
end

-- count of each id_subType in the equipment slots, read once per call site.
-- Rarity items are left out: the server never counts them as sellable, so
-- taking a worn Legendarius golden armor off the total would hide the plain
-- one in the backpack.
function controllerNpcTrader:getEquippedCounts()
    local counts = {}
    local player = g_game.getLocalPlayer()
    if not player then
        return counts
    end
    for i = 1, 10 do
        local item = player:getInventoryItem(i)
        if item and not ItemsDatabase.getItemRarityGrade(item) then
            local key = item:getId() .. "_" .. item:getSubType()
            counts[key] = (counts[key] or 0) + item:getCount()
        end
    end
    return counts
end

function controllerNpcTrader:getSellQuantity(itemPtr, equippedCounts)
    if not itemPtr then
        return 0
    end
    local id = itemPtr:getId()
    local key = id .. "_" .. itemPtr:getSubType()
    local inventoryTotal = self.playerItems and self.playerItems[key] or 0
    if inventoryTotal == 0 then
        return 0
    end

    if self.ignoreEquipped then
        equippedCounts = equippedCounts or self:getEquippedCounts()
        local equippedCount = math.max(0, (equippedCounts[key] or 0) - self:getEquippedImbuedCount(id))
        return math.max(0, inventoryTotal - equippedCount)
    end

    return inventoryTotal
end

-- 52131501 -> 52.131.501
function controllerNpcTrader:formatGold(value)
    local text = tostring(math.floor(tonumber(value) or 0))
    local formatted = text:reverse():gsub('(%d%d%d)', '%1.'):reverse()
    return (formatted:gsub('^%.', ''))
end

function controllerNpcTrader:canTradeItem(item, equippedCounts)
    if self.tradeMode == controllerNpcTrader.BUY then
        local playerMoney = self:getPlayerMoney()
        -- Add capacity check if needed, but for now we'll just check price
        return playerMoney >= item.price
    else
        return self:getSellQuantity(item.ptr, equippedCounts) > 0
    end
end

function controllerNpcTrader:onPlayerGoods(money, items)
    if not items or type(items) ~= "table" then
        return
    end
    self.playerMoney = money
    local newPlayerItems = {}
    for _, itemData in ipairs(items) do
        local ptr = itemData[1]
        local key = ptr:getId() .. "_" .. ptr:getSubType()
        local count = itemData[2]
        newPlayerItems[key] = (newPlayerItems[key] or 0) + count
    end
    self.playerItems = newPlayerItems
    self:onQueueGoods()
    self:scheduleGoodsRefresh()
end

-- every sale sends a new goods list, and a sale of many items one per item:
-- the window follows once, after they stop coming
function controllerNpcTrader:scheduleGoodsRefresh()
    if self.goodsRefreshEvent then
        removeEvent(self.goodsRefreshEvent)
    end
    self.goodsRefreshEvent = scheduleEvent(function()
        self.goodsRefreshEvent = nil
        if self.isTradeOpen then
            self:refreshPlayerGoods()
        end
    end, 100)
end

-- Moving an item between a bag and an equipment slot sends no new goods list,
-- but it changes how many the Sell tab offers (what is worn is never sold).
function controllerNpcTrader:onInventoryChange()
    if self.isTradeOpen and self.ignoreEquipped and self.tradeMode == controllerNpcTrader.SELL then
        self:scheduleGoodsRefresh()
    end
end

function controllerNpcTrader:sellAll(delayed, exceptions)
    if type(delayed) == "table" then
        exceptions = delayed
        delayed = false
    end
    exceptions = exceptions or {}

    if self.sellAllWithDelayEvent then
        removeEvent(self.sellAllWithDelayEvent)
        self.sellAllWithDelayEvent = nil
    end

    local queue = {}
    if not self.sellItems or #self.sellItems == 0 then
        return
    end

    local equippedCounts = self:getEquippedCounts()
    for _, entry in ipairs(self.sellItems or {}) do
        local id = entry.ptr:getId()
        if not table.find(exceptions, id) then
            local sellQuantity = self:getSellQuantity(entry.ptr, equippedCounts)
            while sellQuantity > 0 do
                local maxPossible = g_game.getFeature(GameDoubleShopSellAmount) and 10000 or 100
                local maxAmount = math.min(sellQuantity, maxPossible)

                if delayed then
                    g_game.sellItem(entry.ptr, maxAmount, self.ignoreEquipped)
                    self.sellAllWithDelayEvent = scheduleEvent(function()
                        self:sellAll(true, exceptions)
                    end, 1100)
                    return
                end

                table.insert(queue, {entry.ptr, maxAmount, self.ignoreEquipped})
                sellQuantity = sellQuantity - maxAmount
            end
        end
    end

    for _, entry in ipairs(queue) do
        g_game.sellItem(entry[1], entry[2], entry[3])
    end
end
