-- Auxiliar miniWindows
local acceptWindow = nil
local changeNameWindow = nil
local transferPointsWindow = nil
local processingWindow = nil
local messageBox = nil


local oldProtocol = false
local a0xF2 = true
-- Mythos has one currency (Mythos Coins), kept in two balances by the server:
-- the store shows and spends the sum of both, but the coins won by playing
-- stay on the account: only `giftableCoins` of them can be given away
local brevesCoins = 0
local giftableCoins = 0

local offerDescriptions = {}
local reasonCategory = {}
local bannersHome = {}

local currentIndex = 1

-- /*=============================================
-- =            To-do                  =
-- =============================================*/
-- - Fix filter functionality
-- - Correct HTML string syntax
-- - cache
-- - try on outfit
-- - improve homePanel/hystoryPanel

GameStore = {}
-- == Enums ==--
GameStore.website = {
    WEBSITE_GETCOINS = Services and Services.getCoinsUrl or "",
    --IMAGES_URL =  "http://localhost/images/store/" --./game_store --https://docs.opentibiabr.com/opentibiabr/downloads/website-applications/applications#store-for-client-13-1
}

GameStore.CoinType = {
    Coin = 0,
    Transferable = 1,
    Gold = 2, -- paid in gold, from the backpack and the bank
}

-- A price in gold: its own coin beside it. How much gold he has is not known
-- here (the bank is only told at a banker), so the button stays open and the
-- server says when it is not enough.
local function showGoldPrice(label, offer)
    if offer.coinType ~= GameStore.CoinType.Gold then
        return false
    end
    label:setIcon('/game_store/images/gold')
    label:setColor('white')
    return true
end

GameStore.ClientOfferTypes = {
	CLIENT_STORE_OFFER_OTHER = 0,
	CLIENT_STORE_OFFER_NAMECHANGE = 1,
	CLIENT_STORE_OFFER_WORLD_TRANSFER = 2,
	CLIENT_STORE_OFFER_HIRELING = 3, --idk
	CLIENT_STORE_OFFER_CHARACTER = 4,--idk
	CLIENT_STORE_OFFER_TOURNAMENT = 5,--idk
	CLIENT_STORE_OFFER_CONFIRM = 6,--idk
}

GameStore.States = {
    STATE_NONE = 0,
    STATE_NEW = 1,
    STATE_SALE = 2,
    STATE_TIMED = 3
}

GameStore.SendingPackets = {
    S_CoinBalance = 0xDF, -- 223
    S_StoreError = 0xE0, -- 224
    S_RequestPurchaseData = 0xE1, -- 225
    S_CoinBalanceUpdating = 0xF2, -- 242
    S_OpenStore = 0xFB, -- 251
    S_StoreOffers = 0xFC, -- 252
    S_OpenTransactionHistory = 0xFD, -- 253
    S_CompletePurchase = 0xFE -- 254
}

GameStore.RecivedPackets = {
    C_StoreEvent = 0xE9, -- 233
    C_TransferCoins = 0xEF, -- 239
    C_ParseHirelingName = 0xEC, -- 236
    C_OpenStore = 0xFA, -- 250
    C_RequestStoreOffers = 0xFB, -- 251
    C_BuyStoreOffer = 0xFC, -- 252
    C_OpenTransactionHistory = 0xFD, -- 253
    C_RequestTransactionHistory = 0xFE -- 254
}

-- /*=============================================
-- =            Local Function auxiliaries      =
-- =============================================*/

local function showPanel(panel)
    if panel == "HomePanel" then
        controllerShop.ui.HomePanel:setVisible(true)
        controllerShop.ui.panelItem:setVisible(false)
        controllerShop.ui.transferHistory:setVisible(false)
    elseif panel == "transferHistory" then
        controllerShop.ui.HomePanel:setVisible(false)
        controllerShop.ui.panelItem:setVisible(false)
        controllerShop.ui.transferHistory:setVisible(true)
    elseif panel == "panelItem" then
        controllerShop.ui.HomePanel:setVisible(false)
        controllerShop.ui.panelItem:setVisible(true)
        controllerShop.ui.transferHistory:setVisible(false)
    end
end

local function destroyWindow(windows)
    if type(windows) == "table" then
        for _, window in ipairs(windows) do
            if window and not window:isDestroyed() then
                window:destroy()
                window = nil
            end
        end
    else
        if windows and not windows:isDestroyed() then
            windows:destroy()
            windows = nil
        end
    end
end

local function getPageLabelHistory()
    local text = controllerShop.ui.transferHistory.lblPage:getText()
    local currentPage, pageCount = text:match("(%d+)%s*/%s*(%d+)")
    return tonumber(currentPage), tonumber(pageCount)
end

-- category icons drawn from item sprites of the game, so the list does not
-- depend on the website having the Tibia store images
local CATEGORY_ITEMS = {
    ['Category_PremiumTime.png'] = 14758,
    ['Category_Consumables.png'] = 239,
    ['Category_Chests.png'] = 60240,
    ['Category_Packs.png'] = 2854, -- a backpack
    ['Category_Blessings.png'] = 3077,
    ['Category_Casks.png'] = 2874,
    ['Category_ExerciseWeapons.png'] = 35285,
    ['Category_Kegs.png'] = 25903,
    ['Category_Potions.png'] = 7643,
    ['Category_Runes.png'] = 3155,
    ['Category_Cosmetics.png'] = 5911,
    ['Category_Mounts.png'] = 12308,
    ['Category_Outfits.png'] = 894,
    ['Category_HouseTools.png'] = 2972,
    ['Category_HouseDecorations.png'] = 316,
    ['Category_HouseFurniture.png'] = 2378,
    ['Category_Beds.png'] = 2394,
    ['Category_HouseUpgrades.png'] = 3460,
    ['Category_HouseTools_NPCApprenticeships.png'] = 29432,
    ['Category_HouseTools_NPCDresses.png'] = 3568,
    ['Category_Boosts.png'] = 9173,
    ['Category_Extras.png'] = 173,
    ['Category_ExtraServices.png'] = 3505,
    ['Category_UsefulThings.png'] = 23721,
    ['Category_Tournament.png'] = 22721,
    ['Category_Tickets.png'] = 22722,
    ['Category_ExclusiveOffers.png'] = 3381,
    ['Category_Rarity.png'] = 39546,
    ['Category_MythosVip.png'] = 3385, -- crown helmet, until images/13 has the crown
}

-- these use their own picture (images/13/...) when the client has it
local CATEGORY_PICTURES = {
    ['Category_MythosVip.png'] = true,
}

local function setCategoryItem(widget, itemId)
    widget:setIcon('')
    local item = widget:getChildById('categoryItem')
    if not item then
        item = g_ui.createWidget('UIItem', widget)
        item:setId('categoryItem')
        item:setVirtual(true)
        item:setPhantom(true)
        item:setSize({ width = 20, height = 20 })
        item:addAnchor(AnchorHorizontalCenter, 'parent', AnchorHorizontalCenter)
        item:addAnchor(AnchorVerticalCenter, 'parent', AnchorVerticalCenter)
    end
    item:setItemId(itemId)
end

local function setImagenHttp(widget, url, isIcon)
    local fileName = url:match('([^/]+)$') or ''
    local categoryItem = isIcon and CATEGORY_ITEMS[fileName]
    if categoryItem and CATEGORY_PICTURES[fileName] and g_resources.fileExists("/game_store/images/13/" .. fileName) then
        categoryItem = nil
    end
    if categoryItem then
        setCategoryItem(widget, categoryItem)
        return
    end
    -- images shipped with the client (the Home banners, the Mythos VIP
    -- icons) win over the website
    local localPath = "/game_store/images/" .. url:gsub("^/+", "")
    if g_resources.fileExists(localPath) then
        if isIcon then
            widget:setIcon(localPath)
        else
            widget:setImageSource(localPath)
        end
        return
    end
    if GameStore.website.IMAGES_URL then
        HTTP.downloadImage(GameStore.website.IMAGES_URL .. url, function(path, err)
            if err then
                g_logger.warning("HTTP error: " .. err .. " - " .. GameStore.website.IMAGES_URL .. url)
                if isIcon then
                    widget:setIcon("/game_store/images/dynamic-image-error")
                else
                    widget:setImageSource("/game_store/images/dynamic-image-error")
                    widget:setImageFixedRatio(false)
                end
                return
            end
            if isIcon then
                widget:setIcon(path)
            else
                widget:setImageSource(path)
            end
        end)
    else
        if not g_resources.fileExists("/game_store/images/" .. url) then
            widget:setImageSource("/game_store/images/dynamic-image-error")
            widget:setImageFixedRatio(false)
        else
            widget:setImageSource("/game_store/images/" .. url)
        end

    end
end

local STORE_ICON_PATH = "/game_store/images/store-icons-inline"
local STORE_ICON_TAGS = {
    ["{info}"]                    = {clip = "0 0 13 13",   text = ""},
    ["{character}"]               = {clip = "13 0 13 13",  text = "only usable by purchasing character"},
    ["{charactericon}"]           = {clip = "13 0 13 13",  text = ""},
    ["{usablebyall}"]             = {clip = "26 0 13 13",  text = "can be used by all characters that have access to the house"},
    ["{usablebyallicon}"]         = {clip = "26 0 13 13",  text = ""},
    ["{box}"]                     = {clip = "39 0 13 13",  text = "comes in a box which can only be unwrapped by purchasing character"},
    ["{boxicon}"]                 = {clip = "39 0 13 13",  text = ""},
    ["{storeinbox}"]              = {clip = "52 0 13 13",  text = "will be sent to your Store inbox and can only be stored there and in depot box"},
    ["{storeinboxicon}"]          = {clip = "52 0 13 13",  text = ""},
    ["{house}"]                   = {clip = "65 0 13 13",  text = "can only be unwrapped in a house owned by the purchasing character"},
    ["{houseicon}"]               = {clip = "65 0 13 13",  text = ""},
    ["{once}"]                    = {clip = "78 0 13 13",  text = "can only be purchased once"},
    ["{onceicon}"]                = {clip = "78 0 13 13",  text = ""},
    ["{backtoinbox}"]             = {clip = "91 0 13 13",  text = "will be wrapped back and sent to inbox if the purchasing character is no longer the house owner"},
    ["{backtoinboxicon}"]         = {clip = "91 0 13 13",  text = ""},
    ["{vocationlevelcheck}"]      = {clip = "104 0 13 13", text = "only buyable if fitting vocation and level of purchasing character"},
    ["{vocationlevelcheckicon}"]  = {clip = "104 0 13 13", text = ""},
    ["{speedboost}"]              = {clip = "117 0 13 13", text = "provides character with a speed boost"},
    ["{speedboosticon}"]          = {clip = "117 0 13 13", text = ""},
    ["{activated}"]               = {clip = "130 0 13 13", text = "activated at purchase"},
    ["{activatedicon}"]           = {clip = "130 0 13 13", text = ""},
    ["{battlesign}"]              = {clip = "143 0 13 13", text = "cannot be purchased by characters with protection zone block or battle sign"},
    ["{battlesignicon}"]          = {clip = "143 0 13 13", text = ""},
    ["{capacity}"]                = {clip = "156 0 13 13", text = "cannot be purchased if capacity is exceeded"},
    ["{capacityicon}"]            = {clip = "156 0 13 13", text = ""},
    ["{use}"]                     = {clip = "169 0 13 13", text = "can be used"},
    ["{useicon}"]                 = {clip = "169 0 13 13", text = ""},
    ["{transferableprice}"]       = {clip = "182 0 13 13", text = "can be purchased with Mythos Coins"},
    ["{transferablepriceicon}"]   = {clip = "182 0 13 13", text = ""},
    ["{star}"]                    = {localImg = "/game_store/images/icon-star-gold", text = ""},
}

local function matchIconTag(line)
    if line:byte(1) ~= 123 then return nil end -- fast bail if not '{'
    local s, e, cap = line:find("^{limit|(%d+)}")
    if s then
        return {clip = "78 0 13 13", text = "maximum amount that can be owned by character: %s"}, e, cap
    end
    local close = line:find("}", 1, true)
    if close then
        local info = STORE_ICON_TAGS[line:sub(1, close)]
        if info then return info, close, nil end
    end
end

local function addDescriptionLine(container, lineText, color)
    if not lineText:match("%S") then return end
    -- a story (in <i>) with no Portuguese of its own is left out of a
    -- Portuguese store: what the item does is in the other lines
    if lineText:find("<i>", 1, true) then
        local story = lineText:match("<i>(.-)</i>") or lineText
        if StoreText.isEnglish(story:match("^%s*(.-)%s*$")) then
            return
        end
    end
    lineText = lineText:gsub("<[^>]+>", ""):gsub("&nbsp;", " "):gsub("&#8226;", "- ")

    local widget = g_ui.createWidget('DescriptionLine', container)
    if not widget then return end

    local iconWidget = widget:getChildById('icon')
    local textWidget = widget:getChildById('text')
    if not iconWidget or not textWidget then return end
    if color then textWidget:setColor(color) end

    local info, tagEnd, cap = matchIconTag(lineText)
    if info then
        iconWidget:setVisible(true)
        if info.localImg then
            iconWidget:setImageSource(info.localImg)
        else
            iconWidget:setImageSource(STORE_ICON_PATH)
            iconWidget:setImageClip(info.clip)
        end
        local tagText = (cap and info.text:format(cap)) or info.text
        tagText = (cap and StoreText.line(info.text):format(cap)) or StoreText.line(info.text)
        local rest    = StoreText.line(lineText:sub(tagEnd + 1):match("^%s*(.-)%s*$"))
        textWidget:setMarginLeft(16)
        textWidget:setText(tagText ~= "" and (tagText .. " " .. rest) or rest)
    else
        textWidget:setMarginLeft(0)
        textWidget:setText(StoreText.line((lineText:match("^%s*(.-)%s*$"))))
    end

    widget:setHeight(math.max(14, textWidget:getTextSize().height + 2))
end

local function renderDescription(panel, text, errorText)
    local descPanel = panel:getChildById('descriptionPanel')
    local container = descPanel and descPanel:getChildById('descriptionScrollArea')
    if not container or container:isDestroyed() then return end
    container:destroyChildren()

    if errorText then
        for line in errorText:gmatch("[^\r\n]+") do
            addDescriptionLine(container, line, "#d33c3c")
        end
    end

    if text and text ~= "" then
        for line in text:gmatch("[^\r\n]+") do
            addDescriptionLine(container, line, nil)
        end
    end
end

-- returns normal, transferable like before; with one currency everything is
-- "transferable", so both kinds of offer check the same Mythos Coins balance
local function getCoinsBalance()
    return 0, brevesCoins
end

local function setBrevesCoins(amount)
    brevesCoins = math.max(0, tonumber(amount) or 0)
    if controllerShop.ui then
        controllerShop.ui.lblCoins.lblTibiaCoins:setText(comma_value(brevesCoins) .. " Mythos Coins")
    end
end

local function fixServerNoSend0xF2()
    if a0xF2 then
        local player = g_game.getLocalPlayer()
        local coinBalance = player:getResourceBalance(ResourceTypes.COIN_NORMAL) or 0
        local transferBalance = player:getResourceBalance(ResourceTypes.COIN_TRANSFERRABLE) or 0
        local balance = math.max(coinBalance, transferBalance)
        giftableCoins = transferBalance
        if balance ~= brevesCoins then
            setBrevesCoins(balance)
            local packet2 = GameStore.SendingPackets.S_CoinBalanceUpdating
            g_logger.warning(string.format("[game_store BUG] Check 0x%X (%d) on server  onParseStoreGetCoin", packet2, packet2))
        end 
    end
end

local function convert_timestamp(timestamp)
    local fecha_hora = os.date("%Y-%m-%d, %H:%M:%S", timestamp)
    return fecha_hora
end

-- the vocation packs ("Knight Launch Pack (Sword)"): everything the pack gives in one
-- pile (tools/custom-assets/build_packs.py), not the weapon alone
local function pictureOfPack(product)
    local vocation, weapon = tostring(product.name):match('^(%a+) Launch Pack%s*%(?(%a*)%)?$')
    if not vocation then
        return nil
    end
    local path = '/game_store/images/packs/' .. (weapon == '' and vocation or vocation .. '_' .. weapon):lower()
    return g_resources.fileExists(path .. '.png') and path or nil
end

local function getProductData(product)
    local pack = pictureOfPack(product)
    if pack then
        return { VALOR = "picture", ID = pack, large = pack .. '_large' }
    end
    -- (Rarity XP is no item: the gem it has in every other window)
    if tostring(product.name):find('Rarity XP', 1, true) then
        return { VALOR = "picture", ID = '/images/mythos/currency/rarity_xp64' }
    end
    -- (the cases: their painted picture, larger than the item's)
    local item = tonumber(product.itemId or product.itemType) or 0
    if item >= 60230 and item <= 60239 then
        return { VALOR = "picture", ID = PrizeReel.picture(item, nil, 80) }
    end
    if product.itemId or product.itemType then
        return {
            VALOR = "item",
            ID = product.itemId or product.itemType
        }
    elseif product.icon then
        return {
            VALOR = "icon",
            ID = product.icon
        }
    elseif product.outfitId or product.mountId or product.sexId then
        return {
            VALOR = "mountId",
            ID = product.outfitId or product.mountId or product.sexId
        }
    elseif product.maleOutfitId then
        return {
            VALOR = "outfitId",
            ID = product.maleOutfitId
        }
    end
end

local function createProductImage(imageParent, data)
    if data.VALOR == "item" then
        local itemWidget = g_ui.createWidget('Item', imageParent)
        itemWidget:setId(data.ID)
        itemWidget:setItemId(data.ID)
        itemWidget:setVirtual(true)
        itemWidget:fill('parent')
    elseif data.VALOR == "picture" then
        local widget = g_ui.createWidget('UIWidget', imageParent)
        widget:setImageSource(imageParent:getWidth() > 70 and data.large or data.ID)
        widget:setImageSmooth(true)
        widget:setPhantom(true)
        widget:fill('parent')
    elseif data.VALOR == "icon" then
        local widget = g_ui.createWidget('UIWidget', imageParent)
        setImagenHttp(widget, "/64/" .. data.ID, false)
        widget:fill('parent')
    elseif data.VALOR == "mountId" or data.VALOR:find("outfitId") then
        local creature = g_ui.createWidget('Creature', imageParent)
        creature:setOutfit({
            type = data.ID
        })
        creature:getCreature():setStaticWalking(1000)
        creature:fill('parent')
    end
end

-- /*=============================================
-- =    behavior categories and subcategories    =
-- =============================================*/

local function disableAllButtons()
    local panel = controllerShop.ui.panelItem
    panel:getChildById('StackOffers'):destroyChildren()
    panel:getChildById('image'):destroyChildren()
    for i = 1, controllerShop.ui.listCategory:getChildCount() do
        local widget = controllerShop.ui.listCategory:getChildByIndex(i)
        if widget and widget.Button then
            widget.Button:setEnabled(false)
            if widget.subCategories then
                for subId, _ in ipairs(widget.subCategories) do
                    local subWidget = widget:getChildById(subId)
                    if subWidget and subWidget.Button then
                        subWidget.Button:setEnabled(false)
                    end
                end
            end
        end
    end
    offerDescriptions = {}
end

local function enableAllButtons()
    for i = 1, controllerShop.ui.listCategory:getChildCount() do
        local widget = controllerShop.ui.listCategory:getChildByIndex(i)
        if widget and widget.Button then
            widget.Button:setEnabled(true)
            if widget.subCategories then
                for subId, _ in ipairs(widget.subCategories) do
                    local subWidget = widget:getChildById(subId)
                    if subWidget and subWidget.Button then
                        subWidget.Button:setEnabled(true)
                    end
                end
            end
        end
    end
end

local function toggleSubCategories(parent, isOpen)
    for subId, _ in ipairs(parent.subCategories) do
        local subWidget = parent:getChildById(subId)
        if subWidget then
            subWidget:setVisible(isOpen)
            if subId == 1 then
                subWidget.Button:setChecked(true)
                subWidget.Button.Arrow:setVisible(true)
                subWidget.Button.Arrow:setImageSource("/images/ui/icon-arrow7x7-right")
            end
        end
    end
    parent:setHeight(isOpen and parent.openedSize or parent.closedSize)
    parent.opened = isOpen
    parent.Button.Arrow:setVisible(not isOpen)
end

local function close(parent)
    if parent.subCategories then
        toggleSubCategories(parent, false)
    end
end

local function open(parent)
    local oldOpen = controllerShop.ui.openedCategory
    if oldOpen and oldOpen ~= parent then
        close(oldOpen)
    end
    toggleSubCategories(parent, true)
    controllerShop.ui.openedCategory = parent
end

-- a category pressed: the one open before closes, and its own subcategories
-- show. False for one that has none
local function expand(parent)
    local oldOpen = controllerShop.ui.openedCategory
    if oldOpen and oldOpen ~= parent then
        if oldOpen.Button then
            oldOpen.Button:setChecked(false)
            oldOpen.Button.Arrow:setImageSource("/images/ui/icon-arrow7x7-down")
        end
        close(oldOpen)
    end
    if not parent.subCategoriesSize then
        return false
    end
    parent.closedSize = parent.closedSize or parent:getHeight() / (parent.subCategoriesSize + 1) + 15
    parent.openedSize = parent.openedSize or parent:getHeight() * (parent.subCategoriesSize + 1) - 6
    open(parent)
    return true
end

local function closeCategoryButtons()
    for i = 1, controllerShop.ui.listCategory:getChildCount() do
        local widget = controllerShop.ui.listCategory:getChildByIndex(i)
        if widget and widget.subCategories then
            for subId, _ in ipairs(widget.subCategories) do
                local subWidget = widget:getChildById(subId)
                if subWidget then
                    subWidget.Button:setChecked(false)
                    subWidget.Button.Arrow:setVisible(false)
                end
            end
        end
    end
end

local function createSubWidget(parent, subId, subButton)
    local subWidget = g_ui.createWidget("storeCategory", parent)
    subWidget:setId(subId)
    setImagenHttp(subWidget.Button.Icon, subButton.icon, true)
    subWidget.Button.Title:setText(StoreText.name(subButton.text))
    subWidget:setVisible(false)
    subWidget.open = subButton.open
    subWidget:setMarginLeft(15)
    subWidget.Button:setSize('165 22')
    function subWidget.Button.onClick()
        disableAllButtons()
        local selectedOption = controllerShop.ui.selectedOption
        closeCategoryButtons()
        parent.Button:setChecked(false)
        parent.Button.Arrow:setVisible(true)
        parent.Button.Arrow:setImageSource("")
        subWidget.Button:setChecked(true)
        subWidget.Button.Arrow:setVisible(true)
        subWidget.Button.Arrow:setImageSource("/images/ui/icon-arrow7x7-right")
        controllerShop.ui.openedSubCategory = subWidget

        if selectedOption then
            selectedOption:hide()
        end
        if subWidget.open == "Home" then
            g_game.sendRequestStoreHome()
        else
            g_game.requestStoreOffers(subButton.text,"", 0, 1)
        end
    end

    subWidget:addAnchor(AnchorHorizontalCenter, "parent", AnchorHorizontalCenter)
    if subId == 1 then
        subWidget:addAnchor(AnchorTop, "parent", AnchorTop)
        subWidget:setMarginTop(20)
    else
        subWidget:addAnchor(AnchorTop, "prev", AnchorBottom)
        subWidget:setMarginTop(-1)
    end

    return subWidget
end

-- /*=============================================
-- =            Controller                   =
-- =============================================*/
controllerShop = Controller:new()
g_ui.importStyle("style/ui.otui")
controllerShop:setUI('game_store')
function controllerShop:onInit()
    controllerShop.ui:hide()

    for k, v in pairs({{tr('Most popular first'), 'MostPopularFist'}, {tr('Alphabetically'), 'Alphabetically'},
                       {tr('Newest first'), 'NewestFist'}}) do
        controllerShop.ui.panelItem.comboBoxContainer.MostPopularFirst:addOption(v[1], v[2])
    end

    controllerShop.ui.transferPoints.onClick = transferPoints
    -- Enter did nothing: only the X of the box searched, and nobody clicks an X
    -- for that (report 225, 2026-12-29)
    controllerShop.ui.SearchEdit.onKeyPress = function(_, keyCode)
        if keyCode == KeyEnter then
            search()
            return true
        end
        return false
    end
    controllerShop.ui.panelItem.listProduct.onChildFocusChange = chooseOffert
    controllerShop.ui.HomePanel.HomeRecentlyAdded.HomeProductos.onChildFocusChange = chooseHome
    -- /*=============================================
    -- =            Parse                         =
    -- =============================================*/

    controllerShop:registerEvents(g_game, {
        onParseStoreGetCoin = onParseStoreGetCoin,
        onParseStoreGetCategories = onParseStoreGetCategories,
        onParseStoreCreateHome = onParseStoreCreateHome,
        onParseStoreCreateProducts = onParseStoreCreateProducts,
        onParseStoreGetHistory = onParseStoreGetHistory,
        onParseStoreGetPurchaseStatus = onParseStoreGetPurchaseStatus,
        onParseStoreOfferDescriptions = onParseStoreOfferDescriptions,
        onParseStoreError = onParseStoreError,
        onStoreInit = onStoreInit
    })
end

function controllerShop:onGameStart()
    oldProtocol = g_game.getClientVersion() < 1310
end

function controllerShop:onGameEnd()
    if controllerShop.ui:isVisible() then
        controllerShop.ui:hide()
    end

    destroyWindow({transferPointsWindow, changeNameWindow, acceptWindow, processingWindow,messageBox})
end

function controllerShop:onTerminate()
    destroyWindow({transferPointsWindow, changeNameWindow, acceptWindow, processingWindow,messageBox})
end

-- /*=============================================
-- =            Parse                           =
-- =============================================*/

function onStoreInit(url, coinsPacketSize)
    if not GameStore.website.IMAGES_URL then
        GameStore.website.IMAGES_URL = url
    end
end

function onParseStoreGetCoin(getTibiaCoins, getTransferableCoins)
    a0xF2 = false
    -- the store script sends (total, transferable): the larger one is the balance
    giftableCoins = getTransferableCoins or 0
    setBrevesCoins(math.max(getTibiaCoins or 0, getTransferableCoins or 0))
end

function onParseStoreOfferDescriptions(offerId, description)
    offerDescriptions[offerId] = {
        id = offerId,
        description = description
    }
end

function onParseStoreGetPurchaseStatus(purchaseStatus)
    destroyWindow({processingWindow, messageBox})
    controllerShop.ui:hide()
    messageBox = g_ui.createWidget('confirmarSHOP', g_ui.getRootWidget())
    local amount, name = tostring(purchaseStatus):match('^You have transfered (%d+) coins to (.+) successfully$')
    messageBox.Box:setText(amount and tr('You gave %s Mythos Coins to %s.', amount, name) or purchaseStatus)
    messageBox.buttonAnimation.animation:setImageClip("0 0 108 108")
    messageBox.buttonAnimation.onClick = function(widget)
        messageBox.buttonAnimation:disable()
        local phase = 0
        local animationEvent = periodicalEvent(function()
            if messageBox and messageBox.buttonAnimation and messageBox.buttonAnimation.animation then
                messageBox.buttonAnimation.animation:setImageClip((phase % 13 * 108) .. " 0 108 108")
                phase = phase + 1
                if phase >= 12 then
                    phase = 11
                end
            end
        end, function()
            return messageBox and messageBox.buttonAnimation and messageBox.buttonAnimation.animation
        end, 120, 120)
        controllerShop:scheduleEvent(function()
            destroyWindow({messageBox})
            controllerShop.ui:show()
            if animationEvent then
                removeEvent(animationEvent)
                animationEvent = nil
            end
            fixServerNoSend0xF2()
            g_game.sendRequestStorePremiumBoost() -- fix: request and refresh store to prevent XP Boost purchase bug
        end, 2000)
    end
end

function onParseStoreCreateProducts(storeProducts)
    local comboBox = controllerShop.ui.panelItem.comboBoxContainer.showAll
    comboBox:clearOptions()
    comboBox:addOption(tr("Show all"), 0)

    if #storeProducts.menuFilter > 0 then
        for k, t in pairs(storeProducts.menuFilter) do
            comboBox:addOption(t, k - 1)
        end
--[[         comboBox.onOptionChange = function(a, b, c, d)
            pdump(a:getCurrentOption())
        end ]]
    end
    reasonCategory = storeProducts.disableReasons
    local listProduct = controllerShop.ui.panelItem.listProduct
    listProduct:destroyChildren()
    if not storeProducts then
        return
    end
    for _, product in ipairs(storeProducts.offers) do
        local row = g_ui.createWidget('RowStore', listProduct)
        row.product, row.type = product, product.type

        local nameLabel = row:getChildById('lblName')
        nameLabel:setText(StoreText.name(product.name))
        nameLabel:setTextAlign(AlignCenter)
        nameLabel:setMarginRight(10)

        local subOffers = product.subOffers or { product }
        for _, subOffer in ipairs(subOffers) do
            local offerI = g_ui.createWidget('stackOfferPanel', row:getChildById('StackOffers'))
            offerI:setId(subOffer.id)
            if subOffer.disabled then
                offerI:disable()
                row:setOpacity(0.5)
            end
            local priceLabel = offerI:getChildById('lblPrice')
            priceLabel:setText(StoreText.number(subOffer.price))

            if subOffer.count and subOffer.count > 0 then
                -- (a name that says the amount needs no "1500x" beside it)
                local said = tostring(product.name):match('^%d+') == tostring(subOffer.count)
                offerI:getChildById('count'):setText(said and '' or (StoreText.number(subOffer.count) .. "x"))
            end
            fixServerNoSend0xF2()
            local coinsBalance2, coinsBalance1 = getCoinsBalance()
            local isTransferable = subOffer.coinType == GameStore.CoinType.Transferable
            local price = subOffer.price
            local balance = isTransferable and coinsBalance1 or (coinsBalance1 + coinsBalance2)
            if not showGoldPrice(priceLabel, subOffer) then
                priceLabel:setColor(balance < price and "#d33c3c" or "white")
            end

        end
        local data = getProductData(product)
        if data then
            createProductImage(row:getChildById('image'), data)
        end
    end

    controllerShop:scheduleEvent(function()
        local redirectId = storeProducts.redirectId
        if redirectId and type(redirectId) == "number" and redirectId ~= 0 then -- home behavior 
            for _, child in ipairs(listProduct:getChildren()) do
                for _, subOffer in ipairs(child.product.subOffers or { child.product }) do
                    if subOffer.id == redirectId then
                        listProduct:focusChild(child)
                        listProduct:ensureChildVisible(child)
                        return
                    end
                end
            end
        else
            local firstChild = listProduct:getFirstChild()
            -- openCategory(name, offer): select the first offer whose name has it
            if pendingOffer then
                for _, child in ipairs(listProduct:getChildren()) do
                    if child.product and child.product.name and child.product.name:find(pendingOffer, 1, true) then
                        firstChild = child
                        break
                    end
                end
                pendingOffer = nil
            end
            if firstChild and firstChild:isEnabled() then
                listProduct:focusChild(firstChild)
                listProduct:ensureChildVisible(firstChild)
            end
        end
    end, 300, 'onParseStoreOfferDescriptionsSafeDelay')

    enableAllButtons()
    showPanel("panelItem")
    fixServerNoSend0xF2()
end

function onParseStoreCreateHome(offer)
    local homeProductos = controllerShop.ui.HomePanel.HomeRecentlyAdded.HomeProductos
    -- opening the Store can bring this page twice: the second one in the place
    -- of the first
    homeProductos:destroyChildren()
    for _, product in ipairs(offer.offers) do
        local row = g_ui.createWidget('RowStore', homeProductos)
        row.product, row.type = product, product.type

        local nameLabel = row:getChildById('lblName')
        nameLabel:setText(StoreText.name(product.name))
        nameLabel:setTextAlign(AlignCenter)
        nameLabel:setMarginRight(10)
        
        local subOfferWidget = g_ui.createWidget('stackOfferPanel', row:getChildById('StackOffers'))

        subOfferWidget.lblPrice:setText(StoreText.number(product.price))
        showGoldPrice(subOfferWidget.lblPrice, product)

        local data = getProductData(product)
        if data then
            createProductImage(row:getChildById('image'), data)
        end
    end

    local ramdomImg = offer.banners[math.random(1, #offer.banners)].image
    setImagenHttp(controllerShop.ui.HomePanel.HomeImagen, ramdomImg, false)
    enableAllButtons()
    bannersHome = table.copy(offer.banners)
    showPanel("HomePanel")
    fixServerNoSend0xF2()
    if pendingCategory then
        -- the server ignores a store request that comes right after another
        -- one (UI exhaustion): give the Home request a moment first
        local name = pendingCategory
        controllerShop:scheduleEvent(function()
            if pendingCategory == name then
                pendingCategory = nil
                clickCategory(name)
            end
        end, 1200, 'openCategoryAfterHome')
    end
end

function onParseStoreGetHistory(currentPage, pageCount, historyData)
    local transferHistory = controllerShop.ui.transferHistory.historyPanel
    transferHistory:destroyChildren()
    local headerRow = g_ui.createWidget("historyData2", transferHistory)
    headerRow:setBackgroundColor("#363636")
    headerRow:setBorderColor("#00000077")
    headerRow:setBorderWidth(1)
    headerRow.date:setText(tr("Date"))
    headerRow.Balance:setText(tr("Balance"))
    headerRow.Description:setText(tr("Description"))
    controllerShop.ui.transferHistory.lblPage:setText(tr("Page %d/%d", currentPage + 1, pageCount))
    for i, data in ipairs(historyData) do
        local row = g_ui.createWidget("historyData2", transferHistory)
        row.date:setText(convert_timestamp(data[1]))
        local balance = data[3]
        row.Balance:setText(comma_value(balance))
        row.Balance:setColor(balance < 0 and "#D33C3C" or "#3CD33C")
        row.Description:setText(data[5])
        row.Balance:setIcon("images/ui/tibiaCoin")
        row:setBackgroundColor(i % 2 == 0 and "#ffffff12" or "#00000012")
    end
    showPanel("transferHistory")
end

function onParseStoreGetCategories(buttons)
    if controllerShop.ui.listCategory:getChildCount() > 0 then
        return
    end
    controllerShop.ui.listCategory:destroyChildren()

    local categories = {}
    if not oldProtocol then
        categories = {
            ["Home"] = {
                ["subCategories"] = {},
                ["name"] = "Home",
                ["icons"] = {
                    [1] = "icon-store-home.png"
                },
                ["state"] = 0
            }
        }
    end

    local subcategories = {}

    for _, button in ipairs(buttons) do
        if not button.parent then
            categories[button.name] = button
            categories[button.name].subCategories = {}
        else
            table.insert(subcategories, button)
        end
    end

    for _, subcat in ipairs(subcategories) do
        if categories[subcat.parent] then
            table.insert(categories[subcat.parent].subCategories, subcat)
        end
    end

    local orderedCategoryNames = {"Home", "Premium Time", "Consumables", "Cosmetics", "Houses", "Boosts", "Extras",
                                "Tournament"}

    local priority = {}
    for index, name in ipairs(orderedCategoryNames) do
        priority[name] = index
    end

    local categoryArray = {}
    for name, data in pairs(categories) do
        table.insert(categoryArray, data)
    end

    -- Ordenar el array
    table.sort(categoryArray, function(a, b)
        local prioA = priority[a.name] or math.huge
        local prioB = priority[b.name] or math.huge
        return prioA < prioB
    end)

    -- (no tournaments here: its one ticket had no picture, text or use)
    for index = #categoryArray, 1, -1 do
        if categoryArray[index].name == "Tournament" then
            table.remove(categoryArray, index)
        end
    end

    for _, category in ipairs(categoryArray) do
        local widget = g_ui.createWidget("storeCategory", controllerShop.ui.listCategory)
        widget:setId(category.name)
            -- widget.Button.Icon:setIcon("/game_store/images/13/" .. category.icons[1])
            if category.icons[1] == "icon-store-home.png" then
                widget.Button.Icon:setIcon("/game_store/images/icon-store-home")
            else
                setImagenHttp(widget.Button.Icon, "/13/" .. category.icons[1], true)
            end

            widget.Button.Title:setText(StoreText.name(category.name))
            widget.open = category.name

            if #category.subCategories > 0 then
                widget.subCategories = category.subCategories
                widget.subCategoriesSize = #category.subCategories
                widget.Button.Arrow:setVisible(true)

                for subId, subButton in ipairs(category.subCategories) do
                    local subWidget = createSubWidget(widget, subId, {
                        text = subButton.name,
                        icon = "/13/" .. subButton.icons[1],
                        open = subButton.name
                    })
                end
            end

            widget:setMarginTop(10)

            widget.Button.onClick = function()
                disableAllButtons()
                local parent = widget
                local panel = controllerShop.ui.panelItem
                local btnBuy = panel:getChildById('btnBuy')
                local image = panel:getChildById('image')
                local lblPrice = panel:getChildById('lblPrice')
                local btnBuy = panel:getChildById('StackOffers')

                image:setImageSource("")
                btnBuy:destroyChildren()

                local firstChild = image:getFirstChild()
                if image:getChildCount() ~= 0 and firstChild then
                    local styleClass = firstChild:getStyle().__class
                    if styleClass == "UIItem" then
                        firstChild:setItemId(nil)
                    elseif styleClass == "UICreature" then
                        firstChild:setOutfit({
                            type = nil
                        })
                    else
                        firstChild:setImageSource("")
                    end
                end

                if not expand(parent) then
                    widget.Button:setChecked(true)
                end

                widget.Button.Arrow:setImageSource("/images/ui/icon-arrow7x7-right")
                widget.Button.Arrow:setVisible(true)

                if controllerShop.ui.selectedOption then
                    controllerShop.ui.selectedOption:hide()
                end
                if category.name == "Home" then
                    controllerShop.ui.HomePanel.HomeRecentlyAdded.HomeProductos:destroyChildren()
                    g_game.sendRequestStoreHome()
                else
                    g_game.requestStoreOffers(category.name,"", 0, 1)
                end
                controllerShop.ui.openedCategory = parent
            end
        end
        local firstCategory = controllerShop.ui.listCategory:getChildByIndex(1)
        if controllerShop.ui.openedCategory == nil and firstCategory then
            controllerShop.ui.openedCategory = firstCategory
            firstCategory.Button:onClick()
        end
        -- openCategory() asked for a category before the list arrived: it is
        -- clicked once the Home page that just got requested is shown
        -- (onParseStoreCreateHome), or else Home would cover it

end

function onParseStoreError(errorMessage)
    destroyWindow(processingWindow)
    local searched = tostring(errorMessage):match('^No results found for "(.*)"%.$')
    if searched then
        errorMessage = tr('Nothing in the Store with "%s".', searched)
    elseif not tostring(errorMessage):find('%', 1, true) then
        errorMessage = tr(StoreText.line(errorMessage))
    end
    displayErrorBox(controllerShop.ui:getText(), errorMessage)
end

-- /*=============================================
-- =            buttons                          =
-- =============================================*/

function hide()
    if not controllerShop.ui then
        return
    end
    controllerShop.ui:hide()
end

function toggle()
    if not controllerShop.ui then
        return
    end

    if controllerShop.ui:isVisible() then
        return hide()
    end
    show()
end

function show()
    if not controllerShop.ui then
        return
    end

    controllerShop.ui:show()
    controllerShop.ui:raise()
    controllerShop.ui:focus()

    g_game.openStore()
    controllerShop:scheduleEvent(function()
        if controllerShop.ui.listCategory:getChildCount() == 0 then
            g_game.sendRequestStoreHome() -- fix 13.10
            local packet1 = GameStore.RecivedPackets.C_OpenStore
            g_logger.warning(string.format("[game_store BUG] Check 0x%X (%d) L827", packet1, packet1))
        end
    end, 1000, function() return 'serverNoSendPackets0xF20xFA' end)
end



-- Opens the Store on a category (other modules: the Rarity Bonuses window
-- opens it on "Rarity" to buy Rarity XP). The category list arrives after
-- the store opens the first time, so the click waits for it.
pendingCategory = nil
pendingOffer = nil

function clickCategory(name)
    local widget = controllerShop.ui and controllerShop.ui.listCategory:getChildById(name)
    if widget and widget.Button then
        widget.Button:onClick()
        return true
    end
    -- a subcategory ("Useful Things", in Extras): the parent opens without
    -- asking for its own offers, whose answer would cover these
    for _, parent in ipairs(controllerShop.ui and controllerShop.ui.listCategory:getChildren() or {}) do
        for subId, sub in ipairs(parent.subCategories or {}) do
            local subWidget = sub.name == name and parent:getChildById(subId)
            if subWidget and subWidget.Button then
                expand(parent)
                subWidget.Button:onClick()
                return true
            end
        end
    end
    return false
end

function openCategory(name, offer)
    if not controllerShop.ui then
        return
    end
    pendingOffer = offer
    if controllerShop.ui:isVisible() then
        controllerShop.ui:raise()
        controllerShop.ui:focus()
        clickCategory(name)
        return
    end
    -- opening sends the store's own requests (categories, Home): the click
    -- waits for the Home page (onParseStoreCreateHome) or, at worst, a while
    pendingCategory = name
    show()
    controllerShop:scheduleEvent(function()
        if pendingCategory == name then
            pendingCategory = nil
            clickCategory(name)
        end
    end, 3000, 'openCategoryFallback')
end

function getUI()
    return controllerShop.ui
end

function getCoinsWebsite()
    if GameStore.website.WEBSITE_GETCOINS ~= "" then
        g_platform.openUrl(GameStore.website.WEBSITE_GETCOINS)
    else
        displayErrorBox(tr("Error"), tr("No data for store URL."))
    end
end
-- /*=============================================
-- =            History                         =
-- =============================================*/

function toggleTransferHistory()
    if controllerShop.ui.transferHistory:isVisible() then
        if controllerShop.ui.openedCategory and controllerShop.ui.openedCategory:getId() == "Home" then
            showPanel("HomePanel")
        else
            showPanel("panelItem")
        end
    else
        g_game.requestTransactionHistory()
    end
end

function requestTransactionHistory(widget)
    local currentPage, pageCount = getPageLabelHistory()
    local newPage = currentPage + (widget:getId() == "btnNextPage" and 1 or -1)
    
    if newPage > 0 and newPage <= pageCount then
        g_game.requestTransactionHistory(newPage - 1)
    end
end

-- /*=============================================
-- =            focusedChild                     =
-- =============================================*/

function chooseOffert(self, focusedChild)
    if not focusedChild then
        return
    end

    local product = focusedChild.product
    local panel = controllerShop.ui.panelItem
    panel:getChildById('lblName'):setText(StoreText.name(product.name))
    local description = product.description or ""
    local subOffers = product.subOffers or {}
    if not table.empty(subOffers) then
        local descriptionInfo = offerDescriptions[subOffers[1].id] or { id = 0xFFFF, description = "" }
        description = descriptionInfo.description
    end

    renderDescription(panel, description)

    local data = getProductData(product)
    local imagePanel = panel:getChildById('image')
    imagePanel:destroyChildren()
    if data then
        createProductImage(imagePanel, data)
    end
    fixServerNoSend0xF2()

    -- example use getCoinsBalance
    local normalCoins, transferableCoins = getCoinsBalance()
    local offerStackPanel = panel:getChildById('StackOffers')
    offerStackPanel:destroyChildren()

    local offers = not table.empty(subOffers) and subOffers or { product }
    for _, offer in ipairs(offers) do
        local offerPanel = g_ui.createWidget('OfferPanel2', offerStackPanel)

        local priceLabel = offerPanel:getChildById('lblPrice')
        priceLabel:setText(StoreText.number(offer.price))

        local itemCount = (offer.count and offer.count > 0) and offer.count or 1
        local said = tostring(product.name):match('^%d+') == tostring(itemCount)
        if itemCount > 1 and not said then
            offerPanel:getChildById('btnBuy'):setText(tr("Buy") .. " " .. StoreText.number(itemCount) .. "x")
        end

        if product.configurable then
            offerPanel:getChildById('btnBuy'):setText(tr("Configurable"))
        end

        local isTransferable = offer.coinType == GameStore.CoinType.Transferable
        local currentBalance = isTransferable and transferableCoins or (normalCoins + transferableCoins)

        priceLabel:setIcon("images/ui/tibiaCoin")

        local forGold = showGoldPrice(priceLabel, offer)
        if forGold then
            offerPanel:getChildById('btnBuy'):enable()
        elseif currentBalance < offer.price then
            priceLabel:setColor("#d33c3c")
            offerPanel:getChildById('btnBuy'):disable()
            -- why it is grey
            offerPanel:getChildById('btnBuy'):setText(tr('%s short', StoreText.number(offer.price - currentBalance)))
        else
            priceLabel:setColor("white")
            offerPanel:getChildById('btnBuy'):enable()
        end

        if offer.disabled then
            local btnBuy = offerPanel:getChildById('btnBuy')
            btnBuy:disable()
            btnBuy:setOpacity(0.8)
            renderDescription(panel, description,
                StoreText.line("The product is currently not available for this character. See the buy button tooltip for details."))
            if offer.reasonIdDisable then
                local tooltipOverlay = g_ui.createWidget('UIWidget', offerPanel)
                tooltipOverlay:setId('tooltipOverlay')
                tooltipOverlay:setFocusable(false)
                tooltipOverlay:setSize(btnBuy:getSize())
                tooltipOverlay:setPosition(btnBuy:getPosition())
                local reasonText = oldProtocol and offer.reasonIdDisable or reasonCategory[offer.reasonIdDisable + 1]
                tooltipOverlay:parseColoreDisplayToolTip(string.format(
                    "[color=#ff0000]" .. StoreText.line("The product is not available for this character:") .. "\n\n- %s[/color]",
                    StoreText.line(reasonText)
                ))
                tooltipOverlay:setOpacity(0)
                tooltipOverlay:addAnchor(AnchorLeft, btnBuy:getId(), AnchorLeft)
                tooltipOverlay:addAnchor(AnchorTop, btnBuy:getId(), AnchorTop)
            end
        end

        -- 👇 Confirmação corrigida
        offerPanel:getChildById('btnBuy').onClick = function(widget)
            if acceptWindow then
                destroyWindow(acceptWindow)
            end

            if product.configurable or product.name == "Character Name Change" then
                return displayChangeName(offer)
            end

            if product.name == "Hireling Apprentice" then
                return displayErrorBox(controllerShop.ui:getText(), "not yet, UI missing")
            end

            local function acceptFunc()
                fixServerNoSend0xF2()
                local latestNormal, latestTransferable = getCoinsBalance()
                local latestCurrentBalance = isTransferable and latestTransferable or (latestNormal + latestTransferable)

                if forGold or latestCurrentBalance >= offer.price then
                    g_game.buyStoreOffer(offer.id, GameStore.ClientOfferTypes.CLIENT_STORE_OFFER_OTHER)
                    local closeWindow = function() destroyWindow(processingWindow) end
                    controllerShop.ui:hide()
                    processingWindow = displayGeneralBox(
                        'Processing purchase.', 
                        'Your purchase is being processed',
                        {
                          { text = tr('ok'),  callback = closeWindow },
                          anchor = 50
                        }, 
                        closeWindow, 
                        closeWindow
                    )
                else
                    displayErrorBox(controllerShop.ui:getText(), tr("You don't have enough coins"))
                end
                destroyWindow(acceptWindow)
            end

            local function cancelFunc()
                destroyWindow(acceptWindow)
            end

            local coinType = forGold and "gold" or "Mythos Coins"
            local name, price = StoreText.name(product.name), StoreText.number(offer.price)
            local confirmationMessage = tr('Buy %s for %s %s?', name, price, coinType)

            local itemCountConfirm = (offer.count and offer.count > 0) and offer.count or 1
            local said = tostring(product.name):match('^%d+') == tostring(itemCountConfirm)
            local detailsMessage = (said and '' or StoreText.number(itemCountConfirm) .. 'x ') .. name
                .. '\n' .. tr('Price: %s %s', price, coinType)

            acceptWindow = displayGeneralSHOPBox(
                tr('Confirmation of Purchase'),
                confirmationMessage,
                detailsMessage,
                {
                    { text = tr('Buy'), callback = acceptFunc },
                    { text = tr('Cancel'), callback = cancelFunc },
                    anchor = AnchorHorizontalCenter
                },
                acceptFunc,
                cancelFunc
            )
            if data then
                createProductImage(acceptWindow.Box, data)
            end
        end
    end
end


-- /*=============================================
-- =            Home                             =
-- =============================================*/

function chooseHome(self, focusedChild)
    if not focusedChild then
        return
    end
    local product = focusedChild.product
    local panel = controllerShop.ui.HomePanel.HomeRecentlyAdded.HomeProductos
    g_game.sendRequestStoreOfferById(product.id)
end

function changeImagenHome(direction)
    if direction == "nextImagen" then
        currentIndex = currentIndex + 1
        if currentIndex > #bannersHome then
            currentIndex = 1
        end
    elseif direction == "prevImagen" then
        currentIndex = currentIndex - 1
        if currentIndex < 1 then
            currentIndex = #bannersHome
        end
    end
    local currentBanner = bannersHome[currentIndex]
    -- a store with no banners: the arrows have nothing to show
    if not currentBanner then
        return
    end
    local imagePath = currentBanner.image
    setImagenHttp(controllerShop.ui.HomePanel.HomeImagen, imagePath, false)
end

-- /*=============================================
-- =            Behavior  Change Name            =
-- =============================================*/

function displayChangeName(offer)
    controllerShop.ui:hide()
    g_game.buyStoreOffer(offer.id, GameStore.ClientOfferTypes.CLIENT_STORE_OFFER_OTHER) -- canary send this packets?
    destroyWindow(changeNameWindow)
    changeNameWindow = g_ui.displayUI('style/changename')
    changeNameWindow:show()
    local newName = changeNameWindow:getChildById('transferPointsText')
    newName:setText('')
    local function closeWindow()
        newName:setText('')
        changeNameWindow:setVisible(false)
    end
    changeNameWindow.closeButton.onClick = closeWindow
    changeNameWindow.buttonOk.onClick = function()
        g_game.buyStoreOffer(offer.id, GameStore.ClientOfferTypes.CLIENT_STORE_OFFER_NAMECHANGE,newName:getText() )
        closeWindow()
    end
    changeNameWindow.onEscape = function()
        destroyWindow(changeNameWindow)
    end
end

-- /*=============================================
-- =            Button TransferPoints            =
-- =============================================*/

function transferPoints()
    local player = g_game.getLocalPlayer()
    if not player then
        return
    end
    destroyWindow(transferPointsWindow)
    transferPointsWindow = g_ui.displayUI('style/transferpoints')
    transferPointsWindow:show()

    fixServerNoSend0xF2()
    local playerBalance = giftableCoins
    local bound = brevesCoins - giftableCoins

    transferPointsWindow.giftable:setText(comma_value(playerBalance))
    if bound > 0 then
        transferPointsWindow.bound:setText(tr('The other %s were won by playing and stay on your account.', comma_value(bound)))
        transferPointsWindow.bound:setVisible(true)
        transferPointsWindow:setHeight(transferPointsWindow:getHeight() + 34)
    end
    transferPointsWindow.buttonOk:setEnabled(playerBalance >= 25)

    local initialValue, minimumValue = 0, 0
    if playerBalance >= 25 then
        initialValue = 25
        minimumValue = 25
    end

    transferPointsWindow.amountBar:setStep(25)
    transferPointsWindow.amountBar:setMinimum(minimumValue)
    local maxStep = math.floor(playerBalance / 25) * 25 -- coins multiple 25
    transferPointsWindow.amountBar:setMaximum(maxStep)
    transferPointsWindow.amountBar:setValue(initialValue)
    transferPointsWindow.amount:setText(comma_value(initialValue))

    local sliderButton = transferPointsWindow.amountBar:getChildById('sliderButton')
    if sliderButton then
        sliderButton:setEnabled(true)
        sliderButton:setVisible(true)
    end

    transferPointsWindow.onEscape = function()
        destroyWindow(transferPointsWindow)
    end

    local lastDisplayedValue = initialValue
    transferPointsWindow.amountBar.onValueChange = function(scrollbar, value)
        -- Round to the nearest multiple of 25
        local val = math.floor((value + 12) / 25) * 25
        
        -- Only update the display if the value has changed
        if val ~= lastDisplayedValue then
            lastDisplayedValue = val
            transferPointsWindow.amount:setText(comma_value(val))
        end
    end

    transferPointsWindow.closeButton.onClick = function()
        destroyWindow(transferPointsWindow)
    end

    transferPointsWindow.buttonOk.onClick = function()
        local receipient = transferPointsWindow.transferPointsText:getText():trim()
        local amount = transferPointsWindow.amountBar:getValue()

        if receipient:len() < 3 then
            return
        end
        if amount < 1 or playerBalance < amount then
            return
        end

        g_game.transferCoins(receipient, amount)
        destroyWindow(transferPointsWindow)
    end
end




-- /*=============================================
-- =            Search Button            =
-- =============================================*/

function search()
    if  controllerShop.ui.openedCategory ~= nil then
        close(controllerShop.ui.openedCategory)
    end
    g_game.sendRequestStoreSearch(controllerShop.ui.SearchEdit:getText(), 0, 1)
end

-- the X of the box: the text goes, and the Home page comes back if there was one
function clearSearch()
    local edit = controllerShop.ui.SearchEdit
    if edit:getText() ~= '' then
        edit:setText('')
        search()
    end
    edit:focus()
end
