local statesOutft = {
    available = 0,
    store = 1,
    goldenOutfitTooltip = 2
}

local window = nil
local appearanceGroup = nil
local colorModeGroup = nil
local colorBoxGroup = nil

local floor = nil
local movementCheck = nil
local showFloorCheck = nil
local showOutfitCheck = nil
local showMountCheck = nil
local showWingsCheck = nil
local showAuraCheck = nil
local showShaderCheck = nil
local showBarsCheck = nil
local showTitleCheck = nil
local showEffectsCheck = nil
local showFamiliarCheck = nil
local colorBoxes = {}
local currentColorBox = nil

local previewCreature = nil
local previewFamiliar = nil

ignoreNextOutfitWindow = 0
local floorTiles = 7
local settingsFile = "/settings/outfit.json"
local settings = {}

local tempOutfit = {}
local ServerData = {
    currentOutfit = {},
    outfits = {},
    mounts = {},
    familiars = {},
    wings = {},
    auras = {},
    shaders = {},
    healthBars = {},
    effects = {},
    title = {}
}

local lastSelectAura = "None"
local lastSelectWings = "None"
local lastSelectEffects = 0
local lastSelectShader = "Outfit - Default"
local lastSelectTitle = "None"

local function checkPresetsValidity(presets)
    for i, preset in ipairs(presets) do
        if type(preset) == "number" and preset > 0 then
            return true
        end
    end
    return false
end

local function attachEffectIfValid(UICreature, value)
    local creature = UICreature:getCreature()
    if checkPresetsValidity({ value }) then
        if creature then
            creature:attachEffect(g_attachedEffects.getById(value))
        end
    end
end

local function attachOrDetachEffect(Id, attach)
    local creature = previewCreature:getCreature()
    if checkPresetsValidity({ Id }) then
        if creature then
            if attach then
                if not creature:getAttachedEffectById(Id) then
                    local effect = g_attachedEffects.getById(Id)
                    if effect then
                        creature:attachEffect(effect)
                    end
                end
            else
                creature:detachEffectById(Id)
            end
        end
    end
end

local function showSelectionList(data, tempValue, tempField, onSelectCallback)
    window.presetsList:hide()
    window.presetsScroll:hide()
    window.presetButtons:hide()

    window.selectionList.onChildFocusChange = nil
    window.selectionList:destroyChildren()

    local focused = nil
    do
        local button = g_ui.createWidget("SelectionButton", window.selectionList)
        button:setId("0")

        button.name:setText(tr("None"))
        if tempValue == 0 then
            focused = 0
        end
    end
    if data and #data > 0 then
        for _, itemData in ipairs(data) do
            local button = g_ui.createWidget("SelectionButton", window.selectionList)
            button:setId(tostring(itemData[1]))

            local Category = modules.game_attachedeffects.getCategory(itemData[1])
            if Category == 1 then
                button.outfit:setOutfit({
                    type = modules.game_attachedeffects.thingId(itemData[1])
                })

                button.outfit:setMarginBottom(15)
                button.outfit:setCenter(true)
            elseif Category == 2 then
                button.outfit:setOutfit(previewCreature:getCreature():getOutfit())
                button.outfit:getCreature():attachEffect(g_attachedEffects.getById(itemData[1]))
            elseif Category == 5 then
                button.outfit:setImageSource(modules.game_attachedeffects.getTexture(itemData[1]))
            end

            button.name:setText(modules.game_attachedeffects.getName(itemData[1]))
            if tempValue == itemData[1] then
                focused = (itemData[1])
            end
        end
    end
    if focused ~= nil then
        local w = window.selectionList[focused]
        w:focus()
        window.selectionList:ensureChildVisible(w, {
            x = 0,
            y = 196
        })
    end

    window.selectionList.onChildFocusChange = onSelectCallback
    window.selectionList:show()
    window.selectionScroll:show()
    window.listSearch:show()
end

local AppearanceData = { "preset", "outfit", "mount", "familiar", "wings", "aura", "effects", "shader", "healthBar",
    "title" }

-- ------------------------------------------------------- Store outfits and mounts
-- The Store's outfits and mounts show their price on the card (a coin and
-- the amount) and are bought right here: the bar at the bottom while one is
-- selected, or Ok on it (server: scripts/outfit_shop/outfit_shop.lua,
-- extended opcode 137). Short of coins, Buy offers the site's coins page.

local SHOP_OPCODE = 137
local storePrices = { outfit = {}, mount = {} } -- kind -> id -> { price, name }
local storeCoins = 0
-- what the Store does not sell and the game gives another way: kind -> id ->
-- { way = 'points' | 'vip' | 'workshop' | 'items', price }; nil until the server says it
-- (workshop: a car, for Mythos Coins (price) or for Hunt Points (points))
local otherWays = nil
local shopBox = nil

-- what differs between an outfit and a mount: where the window keeps it (and
-- the index of its state there) and the texts
local SHOP_KINDS = {
    outfit = {
        list = function() return ServerData.outfits end,
        stateIndex = 4,
        title = 'Buy outfit',
        bought = 'Yours now! Press Ok to wear it.',
        errors = { owned = 'You already have this outfit.', offer = 'This outfit is not sold in the Store.' },
    },
    mount = {
        list = function() return ServerData.mounts end,
        stateIndex = 3,
        title = 'Buy mount',
        bought = 'Yours now! Tick Mount and press Ok to ride it.',
        errors = { owned = 'You already have this mount.', offer = 'This mount is not sold in the Store.' },
    },
}

local function sendShop(data)
    local protocol = g_game.getProtocolGame()
    if protocol then
        protocol:sendExtendedJSONOpcode(SHOP_OPCODE, data)
    end
end

local function closeShopBox()
    if shopBox then
        shopBox:destroy()
        shopBox = nil
    end
end

local function askShop(title, message, onYes)
    closeShopBox()
    shopBox = displayGeneralBox(title, message, {
        { text = tr('Yes'), callback = function() closeShopBox(); onYes() end },
        { text = tr('No'), callback = closeShopBox },
        anchor = AnchorHorizontalCenter,
    }, function() closeShopBox(); onYes() end, closeShopBox)
end

local function tellShop(title, message)
    closeShopBox()
    shopBox = displayInfoBox(title, message)
    shopBox.onDestroy = function() shopBox = nil end
end

local function openCoinsSite()
    local url = Services and Services.getCoinsUrl or ''
    if url ~= '' then
        g_platform.openUrl(url)
    end
end

-- the window's entry of an outfit (by look type) or a mount (by client id)
local function shopEntry(kind, id)
    for _, entry in ipairs(SHOP_KINDS[kind].list() or {}) do
        if entry[1] == id then
            return entry
        end
    end
    return nil
end

-- a Store outfit or mount the player does not have yet: its price
local function forSale(kind, id)
    local entry = kind and id and shopEntry(kind, id)
    if entry and entry[SHOP_KINDS[kind].stateIndex] == statesOutft.store then
        return storePrices[kind][id]
    end
    return nil
end

-- one he does not have and the coins do not buy: how the game gives it
local function wayOf(kind, id)
    local entry = kind and id and shopEntry(kind, id)
    if otherWays and entry and entry[SHOP_KINDS[kind].stateIndex] == statesOutft.store and not storePrices[kind][id] then
        return otherWays[kind][id]
    end
    return nil
end

-- the same in words, for the bar under the list and for Ok
local function wayText(way)
    if way.way == 'points' then
        return tr('%d Hunt Points, in the Hunt Points shop', way.price or 0)
    elseif way.way == 'vip' then
        return tr('Comes with Mythos VIP')
    elseif way.way == 'workshop' then
        return tr("At Biela's workshop, on the square")
    end
    return tr('Trade items for it in "Get addons"')
end

-- a look he does not have and nothing in the game gives is not listed
local function dropUnknown()
    if not otherWays then
        return
    end
    for kind, info in pairs(SHOP_KINDS) do
        local list = info.list() or {}
        for i = #list, 1, -1 do
            local id = list[i][1]
            if list[i][info.stateIndex] == statesOutft.store and not storePrices[kind][id] and not otherWays[kind][id] then
                table.remove(list, i)
            end
        end
    end
end

-- the kind of the list on screen, if it sells
local function shownKind()
    if not window then
        return nil
    end
    local handler = window.selectionList.onChildFocusChange
    if handler == onOutfitSelect then
        return 'outfit'
    elseif handler == onMountSelect then
        return 'mount'
    end
    return nil
end

local function setPriceTag(button, kind)
    if button.priceTag then
        button.priceTag:destroy()
        button.priceTag = nil
    end
    local offer = forSale(kind, tonumber(button:getId()))
    if offer then
        local tag = g_ui.createWidget('OutfitPriceTag', button)
        tag.price:setText(offer.price)
        tag:setWidth(3 + 12 + 3 + tag.price:getWidth() + 4)
        button.priceTag = tag
        return
    end
    local way = wayOf(kind, tonumber(button:getId()))
    if way then
        local tag = g_ui.createWidget('OutfitPriceTag', button)
        local points = way.way == 'points' and way.price or way.points
        if points then
            tag.coin:setImageSource(PrizeReel.picture(0, 'points'))
        elseif way.way ~= 'workshop' then
            tag.coin:setWidth(0)
            tag.price:setMarginLeft(1)
        end
        tag.price:setText(points or way.way == 'workshop' and way.price or way.way == 'vip' and 'VIP' or tr('Items'))
        tag:setWidth(3 + tag.coin:getWidth() + 3 + tag.price:getWidth() + 4)
        button.priceTag = tag
    end
end

-- the name the Store shows ("Cool Caiman" here was "Jacaré Estiloso" there)
local function shopName(name)
    local store = modules.game_store and modules.game_store.StoreText
    return store and store.name and store.name(name) or name
end

-- the bar follows the selected outfit or mount: its price and Buy, or that
-- it was just bought
local function updateBuyBar()
    local bar = window and window.buyBar
    if not bar then
        return
    end
    local kind = shownKind()
    local focused = kind and window.selectionList:getFocusedChild()
    local id = focused and tonumber(focused:getId())
    local offer = forSale(kind, id)
    local way = not offer and wayOf(kind, id)
    bar.way = way and way.way or nil
    bar.kind = offer and kind or nil
    bar.id = offer and id or nil
    if offer then
        bar.coin:show()
        bar.coin:setImageSource('/images/store/icon-tibiacoin')
        bar.buyButton:setText(tr('Buy'))
        bar.buyButton:show()
        bar.price:setText(offer.price)
        bar.text:setColor('#dfdfdf')
        bar.text:setText(shopName(offer.name))
        bar.have:setText(tr('you have %d coins', storeCoins))
        bar.have:setColor(storeCoins >= offer.price and '#9a9a9a' or '#e06c6c')
        bar:show()
    elseif way then
        bar.coin:hide()
        bar.price:setText('')
        bar.text:setColor('#dfdfdf')
        bar.text:setText(wayText(way))
        bar.have:setText('')
        -- (items: "Get addons" is on the window already)
        bar.buyButton:setText(tr('Open'))
        bar.buyButton:setVisible(way.way ~= 'items' and way.way ~= 'workshop')
        bar:show()
    elseif id and bar.bought == kind .. ':' .. id then
        bar.coin:hide()
        bar.buyButton:hide()
        bar.price:setText('')
        bar.text:setColor('#7ed67e')
        bar.text:setText(tr(SHOP_KINDS[kind].bought))
        bar.have:setText('')
        bar:show()
    else
        bar:hide()
    end
end

local function askCoins(offer)
    askShop(tr('Mythos Coins'), tr('The %s costs %d Mythos Coins and you have %d.\n\nOpen the site to get more coins?', shopName(offer.name), offer.price, storeCoins), openCoinsSite)
end

local function buyShop(kind, id)
    local offer = forSale(kind, id)
    if not offer then
        return false
    end
    if storeCoins < offer.price then
        askCoins(offer)
    else
        askShop(tr(SHOP_KINDS[kind].title), tr('Buy the %s for %d Mythos Coins?\n\nYou have %d coins.', shopName(offer.name), offer.price, storeCoins), function()
            sendShop({ action = 'buy', kind = kind, id = id })
        end)
    end
    return true
end

-- ------------------------------------------------------- Addons for items
-- The selected outfit's addons that Varkhal trades for items: what each asks
-- for and how much of it the player has, and "Obter addon" takes them right
-- here (server: scripts/outfit_shop/outfit_shop.lua, the same opcode).

-- the fonts draw one glyph per byte (Latin-1); the server's JSON is UTF-8
local function latin1(text)
    return (tostring(text):gsub('[\194\195][\128-\191]', function(pair)
        local a, b = pair:byte(1, 2)
        return string.char((a - 194) * 64 + b)
    end))
end

local function money(value)
    local text = tostring(math.floor(tonumber(value) or 0)):reverse():gsub('(%d%d%d)', '%1.'):reverse()
    return (text:gsub('^%.', ''))
end

local addonLookType = nil
local addonAskedAt = 0
local addonAnswered = false
local addonRetry = nil
local addonData = nil -- the server's last answer for addonLookType
local addonWindow = nil

function closeAddonWindow()
    if addonWindow then
        addonWindow:destroy()
        addonWindow = nil
    end
end

-- the addons of `lookType`, or of the outfit being worn/previewed when nil:
-- they show from the moment the window opens, on every tab. The same outfit
-- asked again within a second (colour clicks redraw the list) is skipped
-- unless `force` (after taking an addon).
local function requestAddons(lookType, force)
    lookType = tonumber(lookType) or (tempOutfit and tonumber(tempOutfit.type))
    if not lookType or lookType == 0 then
        return
    end
    local now = g_clock.millis()
    -- the server ignores the same request again within 150 ms
    if lookType == addonLookType and now - addonAskedAt < (force and 300 or 1000) then
        return
    end
    if lookType ~= addonLookType then
        -- another outfit: the lines and the window wait for its answer
        addonData = nil
        local area = window and window.configure and window.configure.addonArea
        if area then
            area:setVisible(false)
        end
        closeAddonWindow()
    end
    addonLookType, addonAskedAt, addonAnswered = lookType, now, false
    sendShop({ action = 'addons', lookType = lookType })
    -- no answer (dropped by the cooldown, or lost): ask once more
    removeEvent(addonRetry)
    addonRetry = scheduleEvent(function()
        addonRetry = nil
        if window and not addonAnswered and addonLookType == lookType then
            addonAskedAt = g_clock.millis()
            sendShop({ action = 'addons', lookType = lookType })
        end
    end, 1500)
end

-- what an addon still lacks, in words, and how many of its items are in
local function addonProgress(addon)
    local missing, have, total = {}, 0, 0
    for _, item in ipairs(addon.items or {}) do
        total = total + 1
        if item.have >= item.count then
            have = have + 1
        else
            missing[#missing + 1] = string.format('%dx %s', item.count - item.have, item.name)
        end
    end
    if (addon.gold or 0) > 0 then
        total = total + 1
        if (addon.haveGold or 0) >= addon.gold then
            have = have + 1
        else
            missing[#missing + 1] = money(addon.gold - (addon.haveGold or 0)) .. ' gold'
        end
    end
    return missing, have, total
end

local function renderAddonWindow()
    if not addonWindow or not addonData then
        return
    end
    addonWindow:setText(latin1('Addons por itens'))
    addonWindow.close:setText(tr('Close'))
    addonWindow.boxes:destroyChildren()
    -- five items a row: the window grows with the longest list (the Mage's
    -- first addon asks for thirteen)
    local rows = 2
    for _, addon in ipairs(addonData.addons or {}) do
        if not addon.owned then
            rows = math.max(rows, math.ceil(#(addon.items or {}) / 5))
        end
    end
    addonWindow:setHeight(356 + (rows - 2) * 56)
    for _, addon in ipairs(addonData.addons or {}) do
        local box = g_ui.createWidget('AddonShopBox', addonWindow.boxes)
        box:setText(latin1(tr('Addon %d', addon.addon)))
        box.items:setHeight(rows * 56 - 4)
        box.where:setText(latin1('Onde conseguir'))
        box.where:setTooltip(latin1('Abre os Hunts só com os monstros que dropam os itens deste addon, com o teleporte.'))
        local hunts = modules.game_huntboard
        if addon.owned or not addon.key or not (hunts and hunts.showAddonHunt) then
            box.where:hide()
        else
            local key = addon.key
            box.where.onClick = function()
                closeAddonWindow()
                destroy()
                hunts.showAddonHunt(key)
            end
        end
        if addon.owned then
            box.items:hide()
            box.gold:setText('')
            box.state:setText(latin1('Você já tem este addon.'))
            box.state:setColor('#60f860')
            box.take:hide()
        else
            for _, item in ipairs(addon.items or {}) do
                local cell = g_ui.createWidget('AddonShopCell', box.items)
                cell.item:setItemId(item.id)
                local enough = item.have >= item.count
                cell.count:setText(string.format('%d/%d', math.min(item.have, item.count), item.count))
                cell.count:setColor(enough and '#60f860' or '#f75f5f')
                -- the item's stats under the mouse (the Wiki's tooltip)
                local title = latin1(tostring(item.name or '')):gsub('^%l', string.upper)
                local extra = latin1(string.format('Você tem %d de %d', item.have, item.count))
                local wiki = modules.game_wiki
                if wiki and wiki.WikiItems and wiki.WikiItems.hover then
                    wiki.WikiItems.hover(cell, item.id, title, extra)
                else
                    cell:setTooltip(title .. '\n' .. extra)
                end
            end
            if (addon.gold or 0) > 0 then
                local enough = (addon.haveGold or 0) >= addon.gold
                box.gold:setText(latin1(string.format('Custa também %s gold', money(addon.gold))))
                box.gold:setColor(enough and '#c0c0c0' or '#f75f5f')
            else
                box.gold:setText('')
            end
            local missing = addonProgress(addon)
            if addon.premium and not addon.ready and #missing == 0 then
                box.state:setText(latin1('Só para contas premium.'))
                box.state:setColor('#f7a55f')
            elseif #missing > 0 then
                -- the first few by name; each item says its own under the mouse
                local shown = {}
                for i = 1, math.min(4, #missing) do
                    shown[i] = missing[i]
                end
                local text = 'Faltam: ' .. table.concat(shown, ', ')
                if #missing > #shown then
                    text = text .. string.format(' e mais %d', #missing - #shown)
                end
                box.state:setText(latin1(text .. '.'))
                box.state:setColor('#909090')
            else
                box.state:setText(latin1('Tudo pronto: os itens saem da sua mochila.'))
                box.state:setColor('#60f860')
            end
            box.take:setEnabled(addon.ready and true or false)
            local number = addon.addon
            box.take.onClick = function()
                askShop(latin1(tr('Addon %d', number)), latin1('Entregar os itens e liberar o addon?'), function()
                    sendShop({ action = 'addon', lookType = addonLookType, addon = number })
                end)
            end
        end
    end
end

-- the window with what each addon asks for (the Configure panel's button)
function openAddonWindow()
    if not addonData or not window then
        return
    end
    if not addonWindow then
        addonWindow = g_ui.createWidget('AddonShopWindow', rootWidget)
    end
    renderAddonWindow()
    addonWindow:show()
    addonWindow:raise()
    addonWindow:focus()
end

local function showAddons(data)
    local area = window and window.configure and window.configure.addonArea
    if not area or tonumber(data.lookType) ~= addonLookType then
        return
    end
    addonAnswered = true
    addonData = data
    if not area.line1 then
        g_ui.createWidget('AddonShopLine', area):setId('line1')
        g_ui.createWidget('AddonShopLine', area):setId('line2')
        local open = g_ui.createWidget('AddonShopOpen', area)
        open:setId('open')
        open.onClick = openAddonWindow
    end
    local lines = { area.line1, area.line2 }
    local count, open = 0, 0
    for index, line in ipairs(lines) do
        local addon = (data.addons or {})[index]
        line:setVisible(addon ~= nil)
        if addon then
            count = count + 1
            line.title:setText(latin1(tr('Addon %d', addon.addon)))
            if addon.owned then
                line.state:setText(latin1('já tem'))
                line.state:setColor('#60f860')
            else
                open = open + 1
                local _, have, total = addonProgress(addon)
                if addon.ready then
                    line.state:setText(latin1('pronto'))
                    line.state:setColor('#60f860')
                else
                    line.state:setText(string.format('%d/%d', have, total))
                    line.state:setColor('#f7a55f')
                end
            end
        end
    end
    area.open:setText(latin1(open > 0 and 'Obter addons' or 'Ver addons'))
    area.open:setTooltip(latin1('O que cada addon desta roupa pede, e o que você já tem.'))
    area:setVisible(count > 0)
    renderAddonWindow()
end

local function onShopMessage(protocol, opcode, data)
    if type(data) ~= 'table' then
        return
    end
    if data.action == 'addons' then
        showAddons(data)
        return
    elseif data.action == 'addonResult' then
        local lookType = tonumber(data.lookType)
        if data.ok then
            local entry = lookType and shopEntry('outfit', lookType)
            if entry then
                entry[3] = tonumber(data.addons) or entry[3]
            end
            local focused = window and window.selectionList:getFocusedChild()
            if focused and tonumber(focused:getId()) == lookType and shownKind() == 'outfit' then
                local creature = focused.outfit and focused.outfit:getCreature()
                if creature then
                    local outfit = creature:getOutfit()
                    outfit.addons = tonumber(data.addons) or outfit.addons
                    creature:setOutfit(outfit)
                end
                configureAddons(tonumber(data.addons) or 0)
            end
        end
        tellShop(latin1(tr('Addon %d', tonumber(data.addon) or 0)), latin1(data.message or ''))
        return
    end
    storeCoins = tonumber(data.coins) or storeCoins
    if data.action == 'prices' then
        storePrices = { outfit = {}, mount = {} }
        for kind, entries in pairs({ outfit = data.outfits, mount = data.mounts }) do
            for _, entry in ipairs(entries or {}) do
                local id = tonumber(entry.lookType or entry.clientId)
                if id then
                    storePrices[kind][id] = { price = tonumber(entry.price) or 0, name = tostring(entry.name or '') }
                end
            end
        end
        if type(data.ways) == 'table' then
            otherWays = { outfit = {}, mount = {} }
            for _, entry in ipairs(data.ways) do
                local id = tonumber(entry.id)
                if id and otherWays[entry.kind] then
                    otherWays[entry.kind][id] = { way = entry.way, price = tonumber(entry.price), points = tonumber(entry.points) }
                end
            end
            dropUnknown()
        end
        local kind = shownKind()
        if kind then
            for _, child in ipairs(window.selectionList:getChildren()) do
                local id = tonumber(child:getId())
                if id and id > 0 and not shopEntry(kind, id) and not child:isFocused() then
                    child:destroy()
                end
            end
            for _, child in ipairs(window.selectionList:getChildren()) do
                setPriceTag(child, kind)
            end
        end
        updateBuyBar()
    elseif data.action == 'result' then
        local kind = SHOP_KINDS[data.kind] and data.kind or 'outfit'
        local id = tonumber(data.id or data.lookType)
        if data.ok then
            -- the player's now: an ordinary card, ready to use
            local entry = id and shopEntry(kind, id)
            if entry then
                entry[SHOP_KINDS[kind].stateIndex] = statesOutft.available
                if kind == 'outfit' then
                    entry[3] = tonumber(data.addons) or entry[3]
                end
            end
            if window and window.buyBar then
                window.buyBar.bought = kind .. ':' .. tostring(id)
            end
            local button = shownKind() == kind and window.selectionList:getChildById(tostring(id))
            if button then
                button.state = statesOutft.available
                button:setImageSource('/images/ui/button-grey-qt')
                setPriceTag(button, kind)
                if kind == 'outfit' and button:isFocused() and entry then
                    configureAddons(entry[3])
                end
            end
            updateBuyBar()
        elseif data.code == 'coins' then
            local offer = id and storePrices[kind][id]
            if offer then
                askCoins(offer)
            end
        else
            tellShop(tr(SHOP_KINDS[kind].title), tr(SHOP_KINDS[kind].errors[data.code] or 'Something went wrong: nothing was bought.'))
        end
    end
end

function init()
    connect(g_game, {
        onOpenOutfitWindow = create,
        onGameEnd = destroy
    })
    ProtocolGame.registerExtendedJSONOpcode(SHOP_OPCODE, onShopMessage)
end

function terminate()
    disconnect(g_game, {
        onOpenOutfitWindow = create,
        onGameEnd = destroy
    })
    pcall(ProtocolGame.unregisterExtendedJSONOpcode, SHOP_OPCODE)
    destroy()
end

function onOutfitChange(creature, outfit, oldOutfit)
    -- Dummy function to handle engine callbacks
    -- This prevents the "luaCallLuaField(onOutfitChange) is being called outside the context of the lua call" warnings
end

function onMovementChange(checkBox, checked)
    local walkingSpeed = checked and 1000 or 0

    local mainCreature = previewCreature:getCreature()
    if mainCreature then
        mainCreature:setStaticWalking(walkingSpeed)
    end

    if g_game.getFeature(GamePlayerFamiliars) then
        local familiarCreature = previewFamiliar:getCreature()
        if familiarCreature then
            familiarCreature:setStaticWalking(walkingSpeed)
        end
    end

    settings.movement = checked
end

function onShowFloorChange(checkBox, checked)
    if checked then
        floor:show()

        -- Magic!
        local delay = 50
        periodicalEvent(function()
            if movementCheck:isChecked() then
                local direction = previewCreature:getDirection()
                if direction == Directions.North then
                    local newMargin = floor:getMarginTop() + 8
                    floor:setMarginTop(newMargin)
                    if newMargin >= 96 then
                        for i = 1, floorTiles do
                            floor:moveChildToIndex(floor:getChildByIndex(floorTiles * floorTiles), 1)
                        end
                        floor:setMarginTop(32)
                    end
                elseif direction == Directions.South then
                    local newMargin = floor:getMarginBottom() + 8
                    floor:setMarginBottom(newMargin)
                    if newMargin >= 64 then
                        for i = 1, floorTiles do
                            floor:moveChildToIndex(floor:getChildByIndex(1), floorTiles * floorTiles)
                        end
                        floor:setMarginBottom(0)
                    end
                elseif direction == Directions.East then
                    local newMargin = floor:getMarginRight() + 8
                    floor:setMarginRight(newMargin)
                    if newMargin >= 64 then
                        floor:setMarginRight(0)
                    end
                elseif direction == Directions.West then
                    local newMargin = floor:getMarginLeft() + 8
                    floor:setMarginLeft(newMargin)
                    if newMargin >= 64 then
                        floor:setMarginLeft(0)
                    end
                end
            else
                floor:setMargin(0)
            end
        end, function()
            return window and floor and showFloorCheck:isChecked()
        end, delay, delay)
    else
        floor:hide()
    end

    settings.showFloor = checked
end

function onShowMountChange(checkBox, checked)
    settings.showMount = checked
    updatePreview()
end

function onShowFamiliarChange(checkBox, checked)
    settings.showFamiliar = checked
    updatePreview()
end

function onShowOutfitChange(checkBox, checked)
    settings.showOutfit = checked
    showMountCheck:setEnabled(settings.showOutfit)
    showFamiliarCheck:setEnabled(settings.showOutfit)
    showWingsCheck:setEnabled(settings.showOutfit)
    showAuraCheck:setEnabled(settings.showOutfit)
    showShaderCheck:setEnabled(settings.showOutfit)
    showBarsCheck:setEnabled(settings.showOutfit)
    showEffectsCheck:setEnabled(settings.showEffects)
    updatePreview()
end

function onShowAuraChange(checkBox, checked)
    settings.showAura = checked
    updatePreview()
end

function onShowWingsChange(checkBox, checked)
    settings.showWings = checked
    updatePreview()
end

function onShowShaderChange(checkBox, checked)
    settings.showShader = checked
    updatePreview()
end

function onShowTitleChange(checkBox, checked)
    settings.showTitle = checked
    updatePreview()
end

function onShowBarsChange(checkBox, checked)
    settings.showBars = checked
    updatePreview()
end

function onShowEffectsChange(checkBox, checked)
    settings.showEffects = checked
    updatePreview()
end

local PreviewOptions = {
    ["showFloor"] = onShowFloorChange,
    ["showOutfit"] = onShowOutfitChange,
    ["showMount"] = onShowMountChange,
    ["showFamiliar"] = onShowFamiliarChange,
    ["showWings"] = onShowWingsChange,
    ["showAura"] = onShowAuraChange,
    ["showShader"] = onShowShaderChange,
    ["showBars"] = onShowBarsChange,
    ["showTitle"] = onShowTitleChange,
    ["showEffects"] = onShowEffectsChange
}

-- The body that shows what the player wears (game_paperdolls, "Paper Doll" in the server's outfits.xml) heads the
-- list, before the Citizen, under a name that says it (the owner, 2026-12-23)
local DOLL = 3200

local function dollFirst(outfits)
    local list = {}
    for _, entry in ipairs(outfits or {}) do
        if entry[1] == DOLL then
            entry = table.copy(entry)
            entry[2] = tr('Your equipment')
            table.insert(list, 1, entry)
        else
            list[#list + 1] = entry
        end
    end
    return list
end

-- a figure of the window in the doll's body wears what the player wears, any other nothing of it
local function dressDoll(uiCreature, lookType)
    local dolls = modules.game_paperdolls and modules.game_paperdolls.EquipmentDolls
    local creature = uiCreature:getCreature()
    if dolls and dolls.dress and creature then
        local asPlain = nil -- as he is seen now
        if window and dolls.isPlain and dolls.isPlain() ~= nil then
            asPlain = window.configure.plain.check:isChecked()
        end
        dolls.dress(creature, lookType == DOLL, asPlain)
    end
end

function create(player, outfitList, creatureMount, mountList, familiarList, wingsList, auraList, effectsList, shaderList)
    if ignoreNextOutfitWindow and g_clock.millis() < ignoreNextOutfitWindow + 1000 then
        return
    end
    local currentOutfit = player:getOutfit()
    if window then
        destroy()
    end

    if currentOutfit.shader == "" then
        currentOutfit.shader = "Outfit - Default"
    end

    loadSettings()
    outfitList = dollFirst(outfitList)
    ServerData = {
        currentOutfit = currentOutfit,
        outfits = outfitList,
        mounts = mountList,
        familiars = familiarList,
        wings = wingsList,
        auras = auraList,
        effects = effectsList,
        shaders = shaderList
        --[[
        healthBars = barsList,
        title = titleList]]

    }
    dropUnknown()

    window = g_ui.displayUI("outfitwindow")

    floor = window.preview.panel.floor
    for i = 1, floorTiles * floorTiles do
        g_ui.createWidget("FloorTile", floor)
    end
    floor:hide()

    for _, appKey in ipairs(AppearanceData) do
        updateAppearanceText(appKey, "None")
    end

    previewCreature = window.preview.panel.creature
    previewCreature:setCreatureSize(128)
    previewCreature:setCenter(true)

    previewFamiliar = window.preview.panel.UIfamiliar
    previewFamiliar:setCreatureSize(128)
    previewFamiliar:setCenter(true)
    -- previewCreature:setBorderColor('red')
    -- previewCreature:setBorderWidth(2)

    if settings.currentPreset == nil then
        loadDefaultSettings()
        print("game_outfit error funtion loadSettings()")
    end
    if settings.currentPreset > 0 then
        local preset = settings.presets[settings.currentPreset]
        tempOutfit = table.copy(preset.outfit)

        updateAppearanceText("preset", preset.title)
    else
        tempOutfit = currentOutfit
    end

    updatePreview()

    updateAppearanceTexts(currentOutfit)

    if g_game.getFeature(GamePlayerMounts) then
        local isMount = g_game.getLocalPlayer():isMounted()
        if isMount then
            window.configure.mount.check:setEnabled(true)
            window.configure.mount.check:setChecked(true)
        else
            window.configure.mount.check:setEnabled(currentOutfit.mount > 0)
            window.configure.mount.check:setChecked(isMount and currentOutfit.mount > 0)
        end
    end

    if currentOutfit.addons == 3 then
        window.configure.addon1.check:setChecked(true)
        window.configure.addon2.check:setChecked(true)
    elseif currentOutfit.addons == 2 then
        window.configure.addon1.check:setChecked(false)
        window.configure.addon2.check:setChecked(true)
    elseif currentOutfit.addons == 1 then
        window.configure.addon1.check:setChecked(true)
        window.configure.addon2.check:setChecked(false)
    end
    window.configure.addon1.check.onCheckChange = onAddonChange
    window.configure.addon2.check.onCheckChange = onAddonChange

    configureAddons(currentOutfit.addons)
    window.configure.plain.check.onCheckChange = redressDolls
    updatePlainRow(true)
    local dolls = modules.game_paperdolls and modules.game_paperdolls.EquipmentDolls
    if dolls and dolls.askPlain then
        dolls.askPlain()
    end

    movementCheck = window.preview.panel.movement
    showFloorCheck = window.preview.options.showFloor.check
    showOutfitCheck = window.preview.options.showOutfit.check
    showMountCheck = window.preview.options.showMount.check
    showFamiliarCheck = window.preview.options.showFamiliar.check
    showWingsCheck = window.preview.options.showWings.check
    showAuraCheck = window.preview.options.showAura.check
    showShaderCheck = window.preview.options.showShader.check
    showBarsCheck = window.preview.options.showBars.check
    showEffectsCheck = window.preview.options.showEffects.check
    showTitleCheck = window.preview.options.showTitle.check

    movementCheck.onCheckChange = onMovementChange
    for _, option in ipairs(window.preview.options:getChildren()) do
        option.check.onCheckChange = PreviewOptions[option:getId()]
    end

    movementCheck:setChecked(settings.movement)
    showFloorCheck:setChecked(settings.showFloor)

    if not settings.showOutfit then
        showMountCheck:setEnabled(false)
        showFamiliarCheck:setEnabled(false)
        showWingsCheck:setEnabled(false)
        showAuraCheck:setEnabled(false)
        showShaderCheck:setEnabled(false)
        showBarsCheck:setEnabled(false)
        showTitleCheck:setEnabled(false)
        showEffectsCheck:setEnabled(false)
    end

    showOutfitCheck:setChecked(settings.showOutfit)
    showMountCheck:setChecked(settings.showMount)
    showFamiliarCheck:setChecked(settings.showFamiliar)
    showWingsCheck:setChecked(settings.showWings)
    showAuraCheck:setChecked(settings.showAura)
    showShaderCheck:setChecked(settings.showShader)
    showBarsCheck:setChecked(settings.showBars)
    showEffectsCheck:setChecked(settings.showEffects)
    showTitleCheck:setChecked(settings.showTitle)

    colorBoxGroup = UIRadioGroup.create()
    for j = 0, 6 do
        for i = 0, 18 do
            local colorBox = g_ui.createWidget("ColorBox", window.appearance.colorBoxPanel)
            local outfitColor = getOutfitColor(j * 19 + i)
            colorBox:setBackgroundColor(outfitColor)
            colorBox:setId("colorBox" .. j * 19 + i)
            colorBox.colorId = j * 19 + i

            if colorBox.colorId == currentOutfit.head then
                currentColorBox = colorBox
                colorBox:setChecked(true)
            end
            colorBoxGroup:addWidget(colorBox)
        end
    end

    colorBoxGroup.onSelectionChange = onColorCheckChange

    appearanceGroup = UIRadioGroup.create()
    appearanceGroup:addWidget(window.appearance.settings.preset.check)
    appearanceGroup:addWidget(window.appearance.settings.outfit.check)
    appearanceGroup:addWidget(window.appearance.settings.mount.check)
    appearanceGroup:addWidget(window.appearance.settings.familiar.check)
    appearanceGroup:addWidget(window.appearance.settings.aura.check)
    appearanceGroup:addWidget(window.appearance.settings.wings.check)
    appearanceGroup:addWidget(window.appearance.settings.shader.check)
    appearanceGroup:addWidget(window.appearance.settings.healthBar.check)
    appearanceGroup:addWidget(window.appearance.settings.effects.check)
    appearanceGroup:addWidget(window.appearance.settings.title.check)
    appearanceGroup.onSelectionChange = onAppearanceChange
    -- the name of what one wears is a button too: it opens its list, as the
    -- small circle beside it does
    for _, key in ipairs({ 'preset', 'outfit', 'mount', 'familiar' }) do
        local row = window.appearance.settings[key]
        row.name:setPhantom(false)
        row.name.onClick = function()
            appearanceGroup:selectWidget(row.check)
        end
    end
    -- (the clothes first: what the player opened the window for)
    appearanceGroup:selectWidget(window.appearance.settings.outfit.check)

    colorModeGroup = UIRadioGroup.create()
    colorModeGroup:addWidget(window.appearance.colorMode.head)
    colorModeGroup:addWidget(window.appearance.colorMode.primary)
    colorModeGroup:addWidget(window.appearance.colorMode.secondary)
    colorModeGroup:addWidget(window.appearance.colorMode.detail)

    colorModeGroup.onSelectionChange = onColorModeChange
    colorModeGroup:selectWidget(window.appearance.colorMode.head)

    window.preview.options.showMount:setVisible(g_game.getFeature(GamePlayerMounts))
    window.configure.mount:setVisible(g_game.getFeature(GamePlayerMounts))
    window.appearance.settings.mount:setVisible(g_game.getFeature(GamePlayerMounts))

    window.preview.options.showFamiliar:setVisible(g_game.getFeature(GamePlayerFamiliars))
    window.appearance.settings.familiar:setVisible(g_game.getFeature(GamePlayerFamiliars))

    local checks = {
        { window.preview.options.showWings,     ServerData.wings },
        { window.preview.options.showAura,      ServerData.auras },
        { window.preview.options.showShader,    ServerData.shaders },
        { window.preview.options.showBars,      ServerData.healthBars },
        { window.preview.options.showEffects,   ServerData.effects },
        { window.preview.options.showTitle,     ServerData.title },
        { window.preview.options.showFamiliar,  ServerData.familiars },
        { window.appearance.settings.familiar,  ServerData.familiars },
        { window.appearance.settings.wings,     ServerData.wings },
        { window.appearance.settings.aura,      ServerData.auras },
        { window.appearance.settings.shader,    ServerData.shaders },
        { window.appearance.settings.healthBar, ServerData.healthBars },
        { window.appearance.settings.effects,   ServerData.effects },
        { window.appearance.settings.title,     ServerData.title },
    }

    for _, check in ipairs(checks) do
        local widget, data = check[1], check[2]
        if not table.empty(data) then
            widget:setVisible(true)
        else
            widget:setVisible(false)
        end
    end
    previewCreature:getCreature():setDirection(2)
    window.listSearch.search.onKeyPress = onFilterSearch
    window.listSearch.onlyMine.onCheckChange = onFilterOnlyMine

    local buyBar = g_ui.createWidget('OutfitBuyBar', window)
    buyBar.buyButton.onClick = function()
        if buyBar.kind then
            buyShop(buyBar.kind, buyBar.id)
        elseif buyBar.way == 'points' then
            destroy()
            modules.game_brevespanel.open('taskshop')
        elseif buyBar.way == 'vip' then
            destroy()
            modules.game_store.openCategory('Mythos VIP')
        end
    end
    sendShop({ action = 'prices' })
    requestAddons(tempOutfit and tempOutfit.type, true)
end

function destroy()
    closeShopBox()
    removeEvent(addonRetry)
    addonRetry, addonLookType, addonData = nil, nil, nil
    closeAddonWindow()
    if window then
        floor = nil
        movementCheck = nil
        showFloorCheck = nil
        showOutfitCheck = nil
        showMountCheck = nil
        showFamiliarCheck = nil
        showWingsCheck = nil
        showAuraCheck = nil
        showShaderCheck = nil
        showBarsCheck = nil
        showEffectsCheck = nil
        showTitleCheck = nil
        colorBoxes = {}
        currentColorBox = nil
        previewCreature:destroy()
        previewCreature = nil
        if previewFamiliar then
            previewFamiliar:destroy()
            previewFamiliar = nil
        end
        if appearanceGroup then
            appearanceGroup:destroy()
            appearanceGroup = nil
        end
        colorModeGroup:destroy()
        colorModeGroup = nil
        colorBoxGroup:destroy()
        colorBoxGroup = nil

        ServerData = {
            currentOutfit = {},
            outfits = {},
            mounts = {},
            familiars = {},
            wings = {},
            auras = {},
            shaders = {},
            healthBars = {},
            effects = {},
            title = {}
        }

        saveSettings()
        settings = {}
        window:destroy()
        window = nil
        lastSelectAura = "None"
        lastSelectWings = "None"
        lastSelectEffects = 0
        lastSelectShader = "Outfit - Default"
    end
end

-- the figures in the doll's body, in the colours the box says
function redressDolls()
    updatePreview()
    local button = shownKind() == 'outfit' and window.selectionList:getChildById(tostring(DOLL))
    if button and button.outfit then
        dressDoll(button.outfit, DOLL)
    end
end

-- "Original colours" is of the doll in the player's equipment only, and of a server that knows it; `told`: the
-- server has just said which one is his
function updatePlainRow(told)
    if not window then
        return
    end
    local dolls = modules.game_paperdolls and modules.game_paperdolls.EquipmentDolls
    local plain = dolls and dolls.isPlain and dolls.isPlain()
    local row = window.configure.plain
    row:setVisible(plain ~= nil and tempOutfit.type == DOLL)
    if told and plain ~= nil and row.check:isChecked() ~= plain then
        row.check:setChecked(plain)
    end
end

function configureAddons(addons)
    local hasAddon1 = addons == 1 or addons == 3
    local hasAddon2 = addons == 2 or addons == 3
    window.configure.addon1.check:setEnabled(hasAddon1)
    window.configure.addon2.check:setEnabled(hasAddon2)
    window.configure.addon1:setOpacity(hasAddon1 and 1 or 0.5)
    window.configure.addon2:setOpacity(hasAddon2 and 1 or 0.5)

    window.configure.addon1.check.onCheckChange = nil
    window.configure.addon2.check.onCheckChange = nil
    window.configure.addon1.check:setChecked(false)
    window.configure.addon2.check:setChecked(false)
    if tempOutfit.addons == 3 then
        window.configure.addon1.check:setChecked(true)
        window.configure.addon2.check:setChecked(true)
    elseif tempOutfit.addons == 2 then
        window.configure.addon1.check:setChecked(false)
        window.configure.addon2.check:setChecked(true)
    elseif tempOutfit.addons == 1 then
        window.configure.addon1.check:setChecked(true)
        window.configure.addon2.check:setChecked(false)
    end
    window.configure.addon1.check.onCheckChange = onAddonChange
    window.configure.addon2.check.onCheckChange = onAddonChange
end

-- the empty list says what it is for
function updatePresetHint()
    local empty = #window.presetsList:getChildren() == 0
    window.presetsList:setText(empty and tr('No outfit saved yet.\nClick New to keep the one you wear.') or '')
end

function newPreset()
    if not settings.presets then
        settings.presets = {}
    end

    local presetWidget = g_ui.createWidget("PresetButton", window.presetsList)
    local presetId = #settings.presets + 1
    presetWidget:setId(presetId)
    presetWidget.title:setText("New Preset")
    local outfitCopy = table.copy(tempOutfit)
    presetWidget.creature:setOutfit(outfitCopy)
    --  presetWidget.creature:setCenter(true)

    settings.presets[presetId] = {
        title = "New Preset",
        outfit = outfitCopy,
        aura = "None",
        effects = 0,
        wings = "None",
        shader = "None",
        mounted = window.configure.mount.check:isChecked(),
        familiar = "None"
    }

    updatePresetHint()
    presetWidget:focus()
    window.presetsList:ensureChildVisible(presetWidget, {
        x = 0,
        y = 196
    })

    lastSelectAura = "None"
    lastSelectWings = "None"
    lastSelectEffects = 0
    lastSelectShader = "Outfit - Default"
    lastSelectTitle = "None"
end

function deletePreset()
    local presetId = settings.currentPreset
    if presetId == 0 then
        local focused = window.presetsList:getFocusedChild()
        if focused then
            presetId = tonumber(focused:getId())
        end
    end

    if not presetId or presetId == 0 then
        return
    end

    table.remove(settings.presets, presetId)
    window.presetsList[presetId]:destroy()
    updatePresetHint()
    settings.currentPreset = 0
    local newId = 1
    for _, child in ipairs(window.presetsList:getChildren()) do
        child:setId(newId)
        newId = newId + 1
    end

    if previewCreature then
        local creature = previewCreature:getCreature()
        if creature then
            creature:clearAttachedEffects()
            creature:setShader("Outfit - Default")
        end
    end
    updateAppearanceText("preset", "None")
    updateAppearanceText("shader", "Outfit - Default")
    updateAppearanceText("aura", "None")
    updateAppearanceText("wings", "None")
    updateAppearanceText("effects", "None")
end

function savePreset()
    local presetId = settings.currentPreset
    if presetId == 0 then
        local focused = window.presetsList:getFocusedChild()
        if focused then
            presetId = tonumber(focused:getId())
        end
    end

    if not presetId or presetId == 0 then
        return
    end

    window.presetsList[presetId].creature:getCreature():clearAttachedEffects()
    local outfitCopy = table.copy(tempOutfit)

    window.presetsList[presetId].creature:setOutfit(outfitCopy)

    settings.presets[presetId].outfit = outfitCopy
    settings.presets[presetId].mounted = window.configure.mount.check:isChecked()
    settings.presets[presetId].familiar = tempOutfit.familiar or 0
    settings.presets[presetId].shader = "Outfit - Default"
    settings.presets[presetId].auras = lastSelectAura or "None"
    settings.presets[presetId].effects = lastSelectEffects or 0
    settings.presets[presetId].wings = lastSelectWings or "None"
    settings.presets[presetId].shaders = lastSelectShader or "None"

    settings.currentPreset = presetId

    attachEffectIfValid(window.presetsList[presetId].creature, lastSelectAura)
    attachEffectIfValid(window.presetsList[presetId].creature, lastSelectEffects)
    attachEffectIfValid(window.presetsList[presetId].creature, lastSelectWings)
    local presets = { lastSelectAura, lastSelectEffects, lastSelectWings }
    local hasValidAE = checkPresetsValidity(presets)
    local thingType = g_things.getThingType(tempOutfit.type, ThingCategoryCreature)

    if (hasValidAE and window.presetsList[presetId].creature:getCreatureSize() == 0) then
        -- TODO: Try changing square clipping size from Mehah PR
        window.presetsList[presetId].creature:setCreatureSize(thingType:getRealSize())
        window.presetsList[presetId].creature:setCenter(true)
    elseif not g_game.getFeature(GameWingsAurasEffectsShader) then
        window.presetsList[presetId].creature:setCreatureSize(thingType:getRealSize() + 32)
        window.presetsList[presetId].creature:setCenter(true)
    else
        window.presetsList[presetId].creature:setCreatureSize(thingType:getRealSize())
        window.presetsList[presetId].creature:setCenter(true)
    end



    if lastSelectShader ~= "None" and lastSelectShader ~= nil then
        if window.presetsList[presetId].creature then
            local creature = window.presetsList[presetId].creature:getCreature()
            if creature then
                creature:setShader(lastSelectShader)
            end
        end
    end

    --[[     if lastSelectTitle ~= "None" then
        window.presetsList[presetId].creature:getCreature():setTitle(lastSelectTitle, "verdana-11px-rounded", "#0000ff")
    end ]]
    -- @
end

function renamePreset()
    local presetId = settings.currentPreset
    if presetId == 0 then
        local focused = window.presetsList:getFocusedChild()
        if focused then
            presetId = tonumber(focused:getId())
        end
    end

    if not presetId or presetId == 0 then
        return
    end

    local presetWidget = window.presetsList[presetId]
    presetWidget.title:hide()
    presetWidget.rename.input:setText("")
    presetWidget.rename.save.onClick = function()
        saveRename(presetId)
    end
    presetWidget.rename:show()
end

function saveRename(presetId)
    local presetWidget = window.presetsList[presetId]
    if not presetWidget then
        return
    end

    local newTitle = presetWidget.rename.input:getText():trim()
    presetWidget.rename.input:setText("")
    presetWidget.rename:hide()
    presetWidget.title:setText(newTitle)
    presetWidget.title:show()
    settings.presets[presetId].title = newTitle

    if presetId == settings.currentPreset then
        updateAppearanceText("preset", newTitle)
    end
end

function onAppearanceChange(widget, selectedWidget)
    local id = selectedWidget:getParent():getId()
    if id == "preset" then
        showPresets()
    elseif id == "outfit" then
        showOutfits()
    elseif id == "mount" then
        showMounts()
    elseif id == "familiar" then
        showFamiliars()
    elseif id == "aura" then
        showSelectionList(ServerData.auras, tempOutfit.auras, "aura", onAuraSelect)
    elseif id == "wings" then
        showSelectionList(ServerData.wings, tempOutfit.wings, "wings", onWingsSelect)
    elseif id == "effects" then
        showSelectionList(ServerData.effects, tempOutfit.effects, "effects", onEffectBarSelect)
        -- strings
    elseif id == "shader" then
        showShaders()
    elseif id == "healthBar" then
        showHealthBars()
    elseif id == "title" then
        showTitle()
    end
    updateBuyBar()
    filterList()
end

function showPresets()
    requestAddons(nil)
    window.listSearch:hide()
    window.selectionList:hide()
    window.selectionScroll:hide()

    local focused = nil
    if window.presetsList:getChildCount() == 0 and settings.presets then
        for presetId, preset in ipairs(settings.presets) do
            local presetWidget = g_ui.createWidget("PresetButton", window.presetsList)
            presetWidget:setId(presetId)
            presetWidget.title:setText(preset.title)
            presetWidget.creature:setOutfit(preset.outfit)
            dressDoll(presetWidget.creature, preset.outfit.type)

            attachEffectIfValid(presetWidget.creature, preset.auras)
            attachEffectIfValid(presetWidget.creature, preset.effects)
            attachEffectIfValid(presetWidget.creature, preset.wings)

            local presets = { preset.auras, preset.effects, preset.wings }
            local hasValidAE = checkPresetsValidity(presets)
            local thingType = g_things.getThingType(tempOutfit.type, ThingCategoryCreature)

            if (hasValidAE and presetWidget.creature:getCreatureSize() == 0) then
                -- TODO: Try changing square clipping size from Mehah PR
                presetWidget.creature:setCenter(true)
            elseif not g_game.getFeature(GameWingsAurasEffectsShader) then
                presetWidget.creature:setCreatureSize(thingType:getRealSize() + 32)
                presetWidget.creature:setCenter(true)
            else
                presetWidget.creature:setCenter(true)
            end

            if preset.shaders ~= "None" then
                presetWidget.creature:getCreature():setShader(preset.shaders)
                lastSelectShader = preset.shaders
            end

            if presetId == settings.currentPreset then
                focused = presetId
            end
        end
    end

    if focused then
        local w = window.presetsList[focused]

        w:focus()
        window.presetsList:ensureChildVisible(w, {
            x = 0,
            y = 196
        })
        onPresetSelect(nil, window.presetsList[focused])
    end

    window.presetsList.onChildFocusChange = onPresetSelect
    window.presetsList:show()
    window.presetsScroll:show()
    window.presetButtons:show()
    updatePresetHint()
end

function showOutfits()
    window.presetsList:hide()
    window.presetsScroll:hide()
    window.presetButtons:hide()

    window.selectionList.onChildFocusChange = nil
    window.selectionList:destroyChildren()

    local focused = nil
    for _, outfitData in ipairs(ServerData.outfits) do
        local button = g_ui.createWidget("SelectionButton", window.selectionList)
        button:setId(outfitData[1])

        local outfit = table.copy(previewCreature:getCreature():getOutfit())
        outfit.type = outfitData[1]
        outfit.addons = outfitData[3]
        outfit.mount = 0
        outfit.familiar = 0
        outfit.auras = 0
        outfit.wings = 0
        outfit.shader = "Outfit - Default"
        outfit.healthBar = 0
        outfit.effects = 0
        button.outfit:setOutfit(outfit)

        button.outfit:setCenter(true)
        if outfitData[1] == DOLL then
            dressDoll(button.outfit, DOLL)
            button:setTooltip(tr('Your character shows the armor and the weapons it wears.'))
        end

        local state = outfitData[4]
        if state then
            button.state = state
            if state ~= statesOutft.available then
                button:setImageSource("/images/ui/button-blue-qt")
            end
            if state == statesOutft.store then
                setPriceTag(button, 'outfit')
            end
        end

        button.name:setText(outfitData[2])
        if tempOutfit.type == outfitData[1] then
            focused = outfitData[1]
            configureAddons(outfitData[3])
        end
    end

    if focused then
        local w = window.selectionList[focused]
        w:focus()
        window.selectionList:ensureChildVisible(w, {
            x = 0,
            y = 196
        })
    end

    window.selectionList.onChildFocusChange = onOutfitSelect
    window.selectionList:show()
    window.selectionScroll:show()
    window.listSearch:show()
    updateBuyBar()
    -- the outfit focused above got no onOutfitSelect: its addons now
    requestAddons(focused)
    filterList()
end

-- the ones he can ride first, the locked ones after them, each group in the
-- order of the server
local function mineFirst(list, stateIndex)
    local mine, locked = {}, {}
    for _, entry in ipairs(list) do
        local state = entry[stateIndex]
        table.insert((not state or state == statesOutft.available) and mine or locked, entry)
    end
    for _, entry in ipairs(locked) do
        table.insert(mine, entry)
    end
    return mine
end

function showMounts()
    requestAddons(nil)
    window.presetsList:hide()
    window.presetsScroll:hide()
    window.presetButtons:hide()

    window.selectionList.onChildFocusChange = nil
    window.selectionList:destroyChildren()

    local focused = nil

    local button = g_ui.createWidget("SelectionButton", window.selectionList)
    button:setId(0)
    button.name:setText(tr("None"))
    button.state = 0
    focused = 0

    for _, mountData in ipairs(mineFirst(ServerData.mounts, SHOP_KINDS.mount.stateIndex)) do
        local button = g_ui.createWidget("SelectionButton", window.selectionList)
        button:setId(mountData[1])

        button.outfit:setOutfit({
            type = mountData[1]
        })

        button.outfit:setCenter(true)

        button.name:setText(shopName(mountData[2]))
        if tempOutfit.mount == mountData[1] then
            focused = mountData[1]
        end

        local state = mountData[3]
        if state then
            button.state = state
            if state ~= statesOutft.available then
                button:setImageSource("/images/ui/button-blue-qt")
            end
            if state == statesOutft.store then
                setPriceTag(button, 'mount')
            end
        end
    end

    if #ServerData.mounts == 1 then
        window.selectionList:focusChild(nil)
    end

    window.configure.mount.check:setEnabled(focused)
    window.configure.mount.check:setChecked(g_game.getLocalPlayer():isMounted() and focused)

    if focused ~= nil then
        local w = window.selectionList[focused]
        w:focus()
        window.selectionList:ensureChildVisible(w, {
            x = 0,
            y = 196
        })
    end

    window.selectionList.onChildFocusChange = onMountSelect
    window.selectionList:show()
    window.selectionScroll:show()
    window.listSearch:show()
    updateBuyBar()
end

function showFamiliars()
    requestAddons(nil)
    window.presetsList:hide()
    window.presetsScroll:hide()
    window.presetButtons:hide()

    window.selectionList.onChildFocusChange = nil
    window.selectionList:destroyChildren()

    local focused = nil

    local button = g_ui.createWidget("SelectionButton", window.selectionList)
    button:setId(0)
    button.name:setText(tr("None"))
    focused = 0
    for _, familiarData in ipairs(ServerData.familiars) do
        local button = g_ui.createWidget("SelectionButton", window.selectionList)
        button:setId(familiarData[1])

        button.outfit:setOutfit({
            type = familiarData[1]
        })

        button.name:setText(familiarData[2])

        button.outfit:setCenter(true)

        if tempOutfit.familiar == familiarData[1] then
            focused = familiarData[1]
        end
    end

    if #ServerData.familiars == 1 then
        window.selectionList:focusChild(nil)
    end

    if focused then
        local w = window.selectionList[focused]
        w:focus()
        window.selectionList:ensureChildVisible(w, {
            x = 0,
            y = 196
        })
    end

    window.selectionList.onChildFocusChange = onFamiliarSelect
    window.selectionList:show()
    window.selectionScroll:show()
    window.listSearch:show()
end

function showShaders()
    requestAddons(nil)
    window.presetsList:hide()
    window.presetsScroll:hide()
    window.presetButtons:hide()

    window.selectionList.onChildFocusChange = nil
    window.selectionList:destroyChildren()

    local focused = nil
    do
        local button = g_ui.createWidget("SelectionButton", window.selectionList)
        button:setId("Outfit - Default")

        button.outfit:setOutfit({
            type = tempOutfit.type,
            addons = tempOutfit.addons
        })

        button.outfit:setCenter(true)

        button.outfit:getCreature():setShader("Outfit - Default")
        button.name:setText("Outfit - Default")
        if tempOutfit.shaders == "Outfit - Default" then
            focused = "Outfit - Default"
        end
    end

    if ServerData.shaders and #ServerData.shaders > 0 then
        for _, shaderData in ipairs(ServerData.shaders) do
            local button = g_ui.createWidget("SelectionButton", window.selectionList)
            button:setId(shaderData[2])

            button.outfit:setOutfit({
                type = tempOutfit.type,
                addons = tempOutfit.addons

            })

            button.outfit:setCenter(true)

            button.outfit:getCreature():setShader(shaderData[2])

            button.name:setText(shaderData[2])

            if tempOutfit.shaders == shaderData[2] then
                focused = shaderData[2]
            end
        end
    end
    if focused ~= nil then
        local w = window.selectionList[focused]
        w:focus()
        window.selectionList:ensureChildVisible(w, {
            x = 0,
            y = 196
        })
    end

    window.selectionList.onChildFocusChange = onShaderSelect
    window.selectionList:show()
    window.selectionScroll:show()
    window.listSearch:show()
end

function showHealthBars()
    requestAddons(nil)
    window.presetsList:hide()
    window.presetsScroll:hide()
    window.presetButtons:hide()

    window.selectionList.onChildFocusChange = nil
    window.selectionList:destroyChildren()

    local focused = nil
    do
        local button = g_ui.createWidget("SelectionButton", window.selectionList)
        button:setId("0")

        button.outfit:hide()
        button.name:setText(tr("None"))
        if tempOutfit.healthBar == 0 then
            focused = 0
        end
    end
    if ServerData.healthBars and #ServerData.healthBars > 0 then
        for _, barData in ipairs(ServerData.healthBars) do
            local button = g_ui.createWidget("SelectionButton", window.selectionList)
            button:setId(barData)

            local Category = modules.game_attachedeffects.getCategory(barData)
            if Category == 5 then
                button.outfit:setImageSource(modules.game_attachedeffects.getTexture(barData))
                button.outfit:setWidth(64)
                button.outfit:setHeight(32)
            else
                button.outfit:setOutfit(previewCreature:getCreature():getOutfit())
                button.outfit:getCreature():attachEffect(g_attachedEffects.getById(barData))
            end

            button.bar:show()

            button.name:setText(barData)
            if tempOutfit.healthBar == barData then
                focused = barData
            end
        end
    end
    if focused ~= nil then
        local w = window.selectionList[focused]
        w:focus()
        window.selectionList:ensureChildVisible(w, {
            x = 0,
            y = 196
        })
    end

    window.selectionList.onChildFocusChange = onHealthBarSelect
    window.selectionList:show()
    window.selectionScroll:show()
    window.listSearch:show()
end

function showTitle()
    requestAddons(nil)
    window.presetsList:hide()
    window.presetsScroll:hide()
    window.presetButtons:hide()

    window.selectionList.onChildFocusChange = nil
    window.selectionList:destroyChildren()

    local focused = nil
    do
        local button = g_ui.createWidget("SelectionButton", window.selectionList)
        button:setId("0")


        button.name:setText(tr("None"))
        if tempOutfit.tile == 0 then
            focused = 0
        end
    end
    if ServerData.title and #ServerData.title > 0 then
        for _, titleData in ipairs(ServerData.title) do
            local button = g_ui.createWidget("SelectionButton", window.selectionList)
            button:setId(tostring(titleData))

            button.outfit:setOutfit(previewCreature:getCreature():getOutfit())
            button.outfit:getCreature():getCreature():setTitle(titleData, "verdana-11px-rounded", "#0000ff")

            button.name:setText(tostring(titleData))
            if tempOutfit.tile == titleData then
                focused = tostring(titleData)
            end
        end
    end
    if focused ~= nil then
        local w = window.selectionList[focused]
        w:focus()
        window.selectionList:ensureChildVisible(w, {
            x = 0,
            y = 196
        })
    end

    window.selectionList.onChildFocusChange = onTitleSelect
    window.selectionList:show()
    window.selectionScroll:show()
    window.listSearch:show()
end

function onPresetSelect(list, focusedChild, unfocusedChild, reason)
    if focusedChild then
        local presetId = tonumber(focusedChild:getId())
        local preset = settings.presets[presetId]
        tempOutfit = table.copy(preset.outfit)

        for _, outfitData in ipairs(ServerData.outfits) do
            if tempOutfit.type == outfitData[1] then
                configureAddons(outfitData[3])
                break
            end
        end

        if g_game.getFeature(GamePlayerMounts) then
            window.configure.mount.check:setChecked(preset.mounted and tempOutfit.mount > 0)
        end

        settings.currentPreset = presetId

        updatePreview()
        requestAddons(tempOutfit.type)

        updateAppearanceTexts(tempOutfit)

        updateAppearanceText("preset", preset.title)
        if g_game.getFeature(GameWingsAurasEffectsShader) then
            updateAppearanceText("aura", modules.game_attachedeffects.getName(preset.auras))
            updateAppearanceText("wings", modules.game_attachedeffects.getName(preset.wings))
            updateAppearanceText("shader", preset.shaders or "Outfit - Default")
            updateAppearanceText("effects", modules.game_attachedeffects.getName(preset.effects))
        end

        previewCreature:getCreature():clearAttachedEffects()

        if settings.showEffects and preset.effects then
            attachEffectIfValid(previewCreature, preset.effects)
        end

        if settings.showWings and preset.wings then
            attachEffectIfValid(previewCreature, preset.wings)
        end

        if settings.showAura and preset.auras then
            attachEffectIfValid(previewCreature, preset.auras)
        end

        if not settings.showShader or preset.shaders == "None" then
            if previewCreature then
                local creature = previewCreature:getCreature()
                if creature then
                    creature:setShader("Outfit - Default")
                end
            end
        else
            if previewCreature then
                local creature = previewCreature:getCreature()
                if creature then
                    creature:setShader(preset.shaders)
                end
            end
        end

        tempOutfit.wings = preset.wings
        tempOutfit.auras = preset.auras
        tempOutfit.shaders = preset.shaders
        tempOutfit.effects = preset.effects
        lastSelectAura = preset.auras
        lastSelectWings = preset.wings
        lastSelectEffects = preset.effects
        lastSelectShader = preset.shaders
    end
end

function onOutfitSelect(list, focusedChild, unfocusedChild, reason)
    if focusedChild then
        local outfitType = tonumber(focusedChild:getId())
        local outfit = focusedChild.outfit:getCreature():getOutfit()
        tempOutfit.type = outfit.type
        tempOutfit.addons = outfit.addons

        deselectPreset()

        configureAddons(outfit.addons)

        if showOutfitCheck:isChecked() then
            updatePreview()
        end
        updateAppearanceText("outfit", focusedChild.name:getText())
        requestAddons(outfitType)
    end
    updateBuyBar()
end

function onMountSelect(list, focusedChild, unfocusedChild, reason)
    if focusedChild then
        local mountType = tonumber(focusedChild:getId())
        tempOutfit.mount = mountType

        deselectPreset()

        if showMountCheck:isChecked() then
            updatePreview()
        end

        window.configure.mount.check:setEnabled(tempOutfit.mount > 0)
        window.configure.mount.check:setChecked(g_game.getLocalPlayer():isMounted() and tempOutfit.mount > 0)

        updateAppearanceText("mount", focusedChild.name:getText())
    end
    updateBuyBar()
end

function onFamiliarSelect(list, focusedChild, unfocusedChild, reason)
    if focusedChild then
        local familiarType = tonumber(focusedChild:getId())

        tempOutfit.familiar = familiarType

        deselectPreset()

        -- Only set outfit if familiarType is valid (not 0/None)
        if familiarType and familiarType > 0 then
            previewFamiliar:setOutfit({
                type = familiarType
            })
        else
            -- Hide/clear the familiar when "None" is selected
            previewFamiliar:setVisible(false)
        end

        updatePreview()

        if settings.showFamiliar and g_game.getFeature(GamePlayerFamiliars) and familiarType ~= nil and familiarType > 0 then
            previewCreature:setMarginRight(50)
            previewFamiliar:setCreatureSize(124)
            previewFamiliar:setCenter(true)
            previewFamiliar:setMarginLeft(70)
        else
            previewCreature:setMarginRight(0)
            previewFamiliar:setMarginLeft(0)
            window.preview.panel.bars:setMarginRight(20)
        end

        updateAppearanceText("familiar", focusedChild.name:getText())
    end
end

function onAuraSelect(list, focusedChild, unfocusedChild, reason)
    local auraName = window.appearance.settings["aura"].name:getText()
    if auraName ~= "None" then
        local auraId = tonumber(lastSelectAura)
        if auraId then
            previewCreature:getCreature():detachEffectById(auraId)
        end
    end
    if focusedChild then
        local auraType = tonumber(focusedChild:getId())

        if checkPresetsValidity({ auraType }) then
            previewCreature:getCreature():attachEffect(g_attachedEffects.getById(auraType))
            lastSelectAura = auraType
            tempOutfit.auras = auraType
            updatePreview()
            deselectPreset()
            updateAppearanceText("aura", modules.game_attachedeffects.getName(auraType))
        else
            lastSelectAura = "None"
            tempOutfit.auras = 0
            updateAppearanceText("aura", "None")
        end
    end
end

function onWingsSelect(list, focusedChild, unfocusedChild, reason)
    local wingsName = window.appearance.settings["wings"].name:getText()
    if wingsName ~= "None" then
        local wingsId = tonumber(lastSelectWings)
        if wingsId then
            previewCreature:getCreature():detachEffectById(wingsId)
        end
    end

    if focusedChild then
        local wingsType = tonumber(focusedChild:getId())

        if checkPresetsValidity({ wingsType }) then
            previewCreature:getCreature():attachEffect(g_attachedEffects.getById(wingsType))
            lastSelectWings = wingsType
            tempOutfit.wings = wingsType
            updatePreview()
            deselectPreset()
            updateAppearanceText("wings", modules.game_attachedeffects.getName(wingsType))
        else
            lastSelectWings = "None"
            tempOutfit.wings = 0
            updateAppearanceText("wings", "None")
        end
    end
end

function onShaderSelect(list, focusedChild, unfocusedChild, reason)
    if focusedChild then
        local shaderType = focusedChild:getId()
        if previewCreature then
            local creature = previewCreature:getCreature()
            if creature then
                if shaderType ~= "None" then
                    -- Enable shader display when selecting a shader
                    settings.showShader = true
                    -- Update checkbox without triggering event
                    if showShaderCheck then
                        showShaderCheck.onCheckChange = nil
                        showShaderCheck:setChecked(true)
                        showShaderCheck.onCheckChange = onShowShaderChange
                    end

                    lastSelectShader = shaderType
                    tempOutfit.shaders = shaderType
                    creature:setShader(shaderType)
                else
                    lastSelectShader = "Outfit - Default"
                    tempOutfit.shaders = "Outfit - Default"
                    creature:setShader("Outfit - Default")
                end
            end
        end

        deselectPreset()

        updateAppearanceText("shader", focusedChild.name:getText())
    end
end

function onHealthBarSelect(list, focusedChild, unfocusedChild, reason)
    if window.appearance.settings["healthBar"].name:getText() ~= "None" then
        previewCreature:getCreature():detachEffectById(tonumber(window.appearance.settings["healthBar"].name:getText()))
    end
    if focusedChild then
        local barType = tonumber(focusedChild:getId())
        tempOutfit.healthBar = barType
        updatePreview()
        if barType > 0 then
            previewCreature:getCreature():attachEffect(g_attachedEffects.getById(barType))
        end

        deselectPreset()

        updateAppearanceText("healthBar", focusedChild.name:getText())
    end
end

function onEffectBarSelect(list, focusedChild, unfocusedChild, reason)
    local effectName = window.appearance.settings["effects"].name:getText()
    if effectName ~= "None" then
        local effectId = tonumber(lastSelectEffects)
        if effectId then
            previewCreature:getCreature():detachEffectById(effectId)
        end
    end

    if focusedChild then
        local effect_id = tonumber(focusedChild:getId())

        if checkPresetsValidity({ effect_id }) then
            previewCreature:getCreature():attachEffect(g_attachedEffects.getById(effect_id))
            lastSelectEffects = effect_id
            tempOutfit.effects = effect_id
            updatePreview()
            deselectPreset()
            updateAppearanceText("effects", modules.game_attachedeffects.getName(effect_id))
        else
            lastSelectEffects = 0
            tempOutfit.effects = 0
            updateAppearanceText("effects", "None")
        end
    end
end

function onTitleSelect(list, focusedChild, unfocusedChild, reason)
    if window.appearance.settings["title"].name:getText() ~= "None" then
        previewCreature:getCreature():clearTitle()
    end

    if focusedChild then
        local titleType = tostring(focusedChild:getId())

        if titleType ~= "None" then
            previewCreature:getCreature():setTitle(titleType, "verdana-11px-rounded", "#0000ff")
            lastSelectTitle = titleType
        else
            lastSelectTitle = "None"
            previewCreature:getCreature():clearTitle()
        end

        updatePreview()
        deselectPreset()
        updateAppearanceText("title", focusedChild.name:getText())
    end
end

function updateAppearanceText(widget, text)
    if window.appearance.settings[widget] then
        if text == "None" then
            text = (widget == "preset" or widget == "familiar") and tr("None saved") or tr("None")
        end
        window.appearance.settings[widget].name:setText(text)
    end
end

function updateAppearanceTexts(outfit)
    for _, appKey in ipairs(AppearanceData) do
        updateAppearanceText(appKey, "None")
    end

    for key, value in pairs(outfit) do
        local newKey = key
        local appKey = key
        if key == "type" then
            newKey = "outfits"
            appKey = "outfit"
        end
        local dataTable = ServerData[newKey]
        if dataTable then
            for _, data in ipairs(dataTable) do
                if outfit[key] == data[1] or outfit[key] == data[2] then
                    if appKey and data[2] then
                        updateAppearanceText(appKey, data[2])
                    end
                end
            end
        end
    end
end

function deselectPreset()
    settings.currentPreset = 0
end

function onAddonChange(widget, checked)
    local addonId = widget:getParent():getId()

    local addons = tempOutfit.addons
    if addonId == "addon1" then
        addons = checked and addons + 1 or addons - 1
    elseif addonId == "addon2" then
        addons = checked and addons + 2 or addons - 2
    end

    settings.currentPreset = 0

    tempOutfit.addons = addons
    updatePreview()
    if appearanceGroup:getSelectedWidget() == window.appearance.settings.outfit.check then
        showOutfits()
    end
end

function onColorModeChange(widget, selectedWidget)
    local colorMode = selectedWidget:getId()
    if colorMode == "head" then
        colorBoxGroup:selectWidget(window.appearance.colorBoxPanel["colorBox" .. tempOutfit.head])
    elseif colorMode == "primary" then
        colorBoxGroup:selectWidget(window.appearance.colorBoxPanel["colorBox" .. tempOutfit.body])
    elseif colorMode == "secondary" then
        colorBoxGroup:selectWidget(window.appearance.colorBoxPanel["colorBox" .. tempOutfit.legs])
    elseif colorMode == "detail" then
        colorBoxGroup:selectWidget(window.appearance.colorBoxPanel["colorBox" .. tempOutfit.feet])
    end
end

function onColorCheckChange(widget, selectedWidget)
    local colorId = selectedWidget.colorId
    local colorMode = colorModeGroup:getSelectedWidget():getId()
    if colorMode == "head" then
        tempOutfit.head = colorId
    elseif colorMode == "primary" then
        tempOutfit.body = colorId
    elseif colorMode == "secondary" then
        tempOutfit.legs = colorId
    elseif colorMode == "detail" then
        tempOutfit.feet = colorId
    end

    updatePreview()

    if appearanceGroup:getSelectedWidget() == window.appearance.settings.outfit.check then
        showOutfits()
    end
end

function updatePreview()
    local direction = previewCreature:getDirection()
    local previewOutfit = table.copy(tempOutfit)

    if not settings.showOutfit then
        previewCreature:hide()
    else
        previewCreature:show()
    end

    if not settings.showMount then
        previewOutfit.mount = 0
    end

    if not settings.showFamiliar or previewOutfit.familiar == 0 then
        previewOutfit.familiar = 0
        previewCreature:setMarginRight(0)
        previewFamiliar:setMarginLeft(0)
        window.preview.panel.bars:setMarginRight(20)
        previewFamiliar:setVisible(false)
    else
        if previewOutfit.familiar and previewOutfit.familiar > 0 then
            previewFamiliar:setVisible(true)
            previewCreature:setMarginRight(50)
            window.preview.panel.bars:setMarginRight(40)
            previewFamiliar:setCreatureSize(124)
            previewFamiliar:setCenter(true)
            previewFamiliar:setMarginLeft(70)
        end
    end

    if settings.showAura then
        attachOrDetachEffect(lastSelectAura, true)
    else
        attachOrDetachEffect(lastSelectAura, false)
    end

    if settings.showWings then
        attachOrDetachEffect(lastSelectWings, true)
    else
        attachOrDetachEffect(lastSelectWings, false)
    end

    if settings.showEffects then
        attachOrDetachEffect(lastSelectEffects, true)
    else
        attachOrDetachEffect(lastSelectEffects, false)
    end

    if not settings.showShader then
        if previewCreature then
            local creature = previewCreature:getCreature()
            if creature then
                creature:setShader("Outfit - Default")
            end
        end
    else
        if previewCreature and lastSelectShader then
            local creature = previewCreature:getCreature()
            if creature then
                creature:setShader(lastSelectShader)
            end
        end
    end

    if not settings.showBars then
        previewOutfit.healthBar = 0
        window.preview.panel.bars:hide()
    else
        if g_game.getFeature(GamePlayerMounts) and settings.showMount and previewOutfit.mount > 0 then
            window.preview.panel.bars:setMarginTop(-10)
            window.preview.panel.bars:setMarginLeft(60)
        else
            window.preview.panel.bars:setMarginTop(-10)
            window.preview.panel.bars:setMarginLeft(50)
        end
        local name = g_game.getCharacterName()
        window.preview.panel.bars.name:setText(name)
        if name:find("g") or name:find("j") or name:find("p") or name:find("q") or name:find("y") then
            window.preview.panel.bars.name:setHeight(14)
        else
            window.preview.panel.bars.name:setHeight(11)
        end
        window.preview.panel.bars.name:setMarginLeft(-43)

        local healthBar = window.preview.panel.bars.healthBar
        local manaBar = window.preview.panel.bars.manaBar
        manaBar:setMarginTop(0)
        healthBar:setMarginTop(1)
        healthBar.image:setMargin(0)
        healthBar.image:hide()
        manaBar.image:setMargin(0)
        manaBar.image:hide(0)

        window.preview.panel.bars:show()
    end

    -- (a car of his, as he left it at the workshop)
    if modules.game_cars then
        modules.game_cars.dress(previewOutfit)
    end
    previewCreature:setOutfit(previewOutfit)
    previewCreature:getCreature():setDirection(direction)

    dressDoll(previewCreature, previewOutfit.type)
    updatePlainRow()
end

function rotate(value)
    if not previewCreature then
        return
    end

    local creature = previewCreature:getCreature()
    if not creature then
        return
    end

    local direction = previewCreature:getDirection()

    direction = direction + value

    if direction > Directions.West then
        direction = Directions.North
    elseif direction < Directions.North then
        direction = Directions.West
    end

    creature:setDirection(direction)
    if g_game.getFeature(GamePlayerFamiliars) and previewFamiliar then
        local familiarCreature = previewFamiliar:getCreature()
        if familiarCreature then
            familiarCreature:setDirection(direction)
        end
    end
    if floor then
        floor:setMargin(0)
    end
end

-- What the list shows: "Only mine" and the search together, on every page (a
-- page built anew takes them too: the mounts showed all, report 177). A thing
-- with no state is his: the server sends only those.
function filterList()
    addEvent(function()
        if not window then
            return
        end
        local mine = window.listSearch.onlyMine:isChecked()
        local wanted = window.listSearch.search:getText():lower():trim()
        local list = window.selectionList
        for _, child in ipairs(list:getChildren()) do
            local shown = (not mine or not child.state or child.state == 0)
                and (wanted == '' or child.name:getText():lower():find(wanted, 1, true) ~= nil)
            if not shown and mine and list:getFocusedChild() == child then
                list:focusChild(nil)
            end
            child:setVisible(shown)
        end
    end)
end

function onFilterOnlyMine()
    filterList()
end

function onFilterSearch()
    filterList()
end

function saveSettings()
    if not g_resources.fileExists(settingsFile) then
        g_resources.makeDir("/settings")
        -- Safely attempt to write initial file
        local writeStatus, writeError = pcall(function()
            return g_resources.writeFileContents(settingsFile, "[]")
        end)

        if not writeStatus then
            g_logger.debug("Could not create outfit settings file during logout: " .. tostring(writeError))
            return
        end
    end

    local fullSettings = {}
    do
        local json_status, json_data = pcall(function()
            return json.decode(g_resources.readFileContents(settingsFile))
        end)

        if not json_status then
            g_logger.error("[saveSettings] Couldn't load JSON: " .. json_data)
            return
        end
        fullSettings = json_data
    end

    fullSettings[g_game.getCharacterName()] = settings

    local json_status, json_data = pcall(function()
        return json.encode(fullSettings)
    end)

    if not json_status then
        g_logger.error("[saveSettings] Couldn't save JSON: " .. json_data)
        return
    end

    -- Safely attempt to write the settings file
    local writeStatus, writeError = pcall(function()
        return g_resources.writeFileContents(settingsFile, json.encode(fullSettings))
    end)

    if not writeStatus then
        g_logger.debug("Could not save outfit settings during logout: " .. tostring(writeError))
    end
end

function loadSettings()
    if not g_resources.fileExists(settingsFile) then
        g_resources.makeDir("/settings")
    end

    if g_resources.fileExists(settingsFile) then
        local json_status, json_data = pcall(function()
            return json.decode(g_resources.readFileContents(settingsFile))
        end)

        if not json_status then
            g_logger.error("[loadSettings] Couldn't load JSON: " .. json_data)
            return
        end

        settings = json_data[g_game.getCharacterName()]
        if not settings then
            loadDefaultSettings()
        end
    else
        loadDefaultSettings()
    end
end

function loadDefaultSettings()
    settings = {
        movement = true,
        showFloor = true,
        showOutfit = true,
        showMount = true,
        showFamiliar = true,
        showWings = true,
        showAura = true,
        showShader = true,
        showBars = true,
        showTitle = true,
        showEffects = true,
        presets = {},
        currentPreset = 0
    }
    settings.currentPreset = 0
end

function accept()
    -- a mount he only looked at, then went on to the clothes without ticking
    -- "Montar": his own stays (it blocked the free outfit he had picked)
    local looked = tempOutfit.mount and tempOutfit.mount > 0 and shopEntry('mount', tempOutfit.mount)
    if looked and looked[SHOP_KINDS.mount.stateIndex] ~= statesOutft.available
        and not window.configure.mount.check:isChecked() and not window.appearance.settings.mount.check:isChecked() then
        local mine = g_game.getLocalPlayer():getOutfit()
        tempOutfit.mount = mine and mine.mount or 0
    end
    -- a Store outfit or mount can't be used before it is bought: Ok offers it
    if buyShop('outfit', tempOutfit.type) or buyShop('mount', tempOutfit.mount) then
        return
    end
    -- a mount or outfit he does not have: the server would refuse the whole
    -- change without a word (the colours too)
    for _, kind in ipairs({ 'outfit', 'mount' }) do
        local id = kind == 'outfit' and tempOutfit.type or tempOutfit.mount
        local entry = id and id > 0 and shopEntry(kind, id)
        if entry and entry[SHOP_KINDS[kind].stateIndex] ~= statesOutft.available then
            local way = wayOf(kind, id)
            tellShop(tr('Customise Character'), way and tr('You do not have %s yet.', tostring(entry[2])) .. '\n' .. wayText(way) .. '.'
                or tr('You do not have %s yet. Pick another one; "Only mine" shows what you have.', tostring(entry[2])))
            return
        end
    end
    if g_game.getFeature(GamePlayerMounts) then
        local player = g_game.getLocalPlayer()
        local isMountedChecked = window.configure.mount.check:isChecked()
        if not player:isMounted() and isMountedChecked then
            player:mount()
        elseif player:isMounted() and not isMountedChecked then
            player:dismount()
        end
        if settings.currentPreset > 0 then
            settings.presets[settings.currentPreset].mounted = isMountedChecked
        end
    end
    if g_game.getFeature(GamePlayerFamiliars) then
        if settings.currentPreset > 0 then
            -- Check if familiar configuration exists before accessing it
            if window.configure.familiar and window.configure.familiar.check then
                settings.presets[settings.currentPreset].familiar = window.configure.familiar.check:isChecked()
            else
                -- Default to false if the familiar check doesn't exist
                settings.presets[settings.currentPreset].familiar = false
            end
        end
    end
    local plainRow = window.configure.plain
    if plainRow:isVisible() then
        local dolls = modules.game_paperdolls.EquipmentDolls
        if dolls.isPlain() ~= plainRow.check:isChecked() then
            dolls.setPlain(plainRow.check:isChecked())
        end
    end
    g_game.changeOutfit(tempOutfit)
    destroy()
end
