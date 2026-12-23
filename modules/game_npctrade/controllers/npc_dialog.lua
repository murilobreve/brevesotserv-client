local showHighlightedUnderline = false
local NPC_DIALOG_HEADER_COLOR = "white"

local function getHighlightedText(text, color, highlightColor)
    color = color or "white"
    highlightColor = highlightColor or "#1f9ffe"
    local firstBrace = text:find("{", 1, true)
    if not firstBrace then
        return string.format("{%s, %s}", text, color)
    end
    local parts = {}
    local lastPos = 1
    for startPos, content, endPos in text:gmatch("()%{([^}]*)%}()") do
        if startPos > lastPos then
            parts[#parts + 1] = string.format("{%s, %s}", text:sub(lastPos, startPos - 1), color)
        end
        local textPart = content:match("([^,]+)") or content
        local trimmed = textPart
        local highlighted = trimmed
        if showHighlightedUnderline then
            highlighted = string.format("[text-event]%s[/text-event]", trimmed)
        else
            highlighted = string.format("[text-event]%s%s[/text-event]", string.char(1), trimmed)
        end
        parts[#parts + 1] = string.format("{%s, %s}", highlighted, highlightColor)
        lastPos = endPos
    end
    if lastPos <= #text then
        parts[#parts + 1] = string.format("{%s, %s}", text:sub(lastPos), color)
    end
    return table.concat(parts)
end

local function createDialogLabel(consoleBuffer, entry)
    local label = g_ui.createWidget('ConsoleLabel', consoleBuffer)
    label:setId("consoleLabel" .. consoleBuffer:getChildCount())

    if entry.coloredData then
        label:setColoredText(entry.coloredData)
        label.coloredData = entry.coloredData
    else
        label:setText(entry.text or "")
    end

    if entry.color then
        label:setColor(entry.color)
    end

    if entry.name then
        label.name = entry.name
    end

    if entry.clickable and not label:hasEventListener(EVENT_TEXT_CLICK) then
        label:setEventListener(EVENT_TEXT_CLICK)
        connect(label, {
            onTextClick = function(w, t)
                controllerNpcTrader:onConsoleTextClicked(w, t)
            end
        })
    end

    return label
end

local function buildTalkingToEntry(npcName, timestamp)
    local prefix = timestamp and (timestamp .. " ") or ""
    return {
        text = prefix .. tr("Talking to %s", npcName),
        color = NPC_DIALOG_HEADER_COLOR
    }
end

function controllerNpcTrader:ensureDialogHeader(consoleBuffer)
    if not consoleBuffer or consoleBuffer:getChildCount() > 0 or not self.creatureName or self.creatureName == "" then
        return
    end

    createDialogLabel(consoleBuffer, buildTalkingToEntry(self.creatureName, os.date('%H:%M')))
end

-- what a purchase or a sale did, said in the window it was made in
function controllerNpcTrader:addTradeLine(text)
    local consoleBuffer = self.isTradeOpen and self:findWidget("#consoleBuffer")
    if consoleBuffer then
        createDialogLabel(consoleBuffer, { text = os.date('%H:%M') .. ' ' .. text, color = '#9fd16b' })
    end
end

function controllerNpcTrader:onConsoleTextClicked(widget, text)
    if type(widget) == "string" and not text then
        text = widget
        widget = nil
    end

    if not text or text == "" then
        return
    end

    local npcTab = modules.game_console.consoleTabBar:getTab("NPCs")
    if npcTab then
        modules.game_console.sendMessage(text, npcTab)
        onNpcTalk(g_game.getCharacterName(), 0, MessageModes.NpcTo, text)
    end
    if text == "bye" then
        controllerNpcTrader:onCloseNpcTrade()
    end
end

function controllerNpcTrader:cloneConsoleMessages()
    local consoleBuffer = self:findWidget("#consoleBuffer")

    if consoleBuffer then
        consoleBuffer:destroyChildren()
        self:ensureDialogHeader(consoleBuffer)
    end
end

-- temp fix. can't drag the left panel to move the window.
function controllerNpcTrader:setupWindowDragBehavior()
    if not self.ui then
        return
    end
    local dragHandle = self:findWidget("#dragHandle")
    if not dragHandle then
        return
    end
    dragHandle:setDraggable(true)
    dragHandle.onDragEnter = function(widget, mousePos)
        return self.ui:onDragEnter(mousePos)
    end
    dragHandle.onDragMove = function(widget, mousePos, mouseMoved)
        self.ui:onDragMove(mousePos, mouseMoved)
        return true
    end
    dragHandle.onDragLeave = function(widget, droppedWidget, mousePos)
        self.ui:onDragLeave(droppedWidget, mousePos)
        return true
    end
end

function controllerNpcTrader:initNpcWindow(creature, buttons)
    if self:isLegacyMode() then
        return
    end
    self:connectNpcTalkEvent()
    local before = self.ui and self.ui:isVisible() and self.creatureName
    self.widthConsole = self.DEFAULT_CONSOLE_WIDTH
    self.isTradeOpen = false
    if creature then
        self.creatureName = creature:getName() or "Unknown"
        self.outfit = creature:getOutfit()
    elseif self.lastClicked then
        -- (a trade that comes before its window does not say whose it is)
        self.creatureName = self.lastClicked.name
        self.outfit = self.lastClicked.outfit
    else
        self.creatureName = 'NPC'
        self.outfit = "/game_npctrade/assets/images/icon-npcdialog-multiplenpcs"
        -- (he typed "hi": the NPC beside him)
        local me = g_game.getLocalPlayer()
        local here = me and me:getPosition()
        local best
        for _, other in ipairs(here and g_map.getSpectators(here, false) or {}) do
            local at = other:isNpc() and other:getPosition()
            local far = at and math.max(math.abs(at.x - here.x), math.abs(at.y - here.y))
            if far and far <= 4 and (not best or far < best) then
                best = far
                self.creatureName = other:getName()
                self.outfit = other:getOutfit()
            end
        end
    end
    self.buttons = buttons or self.buttons or self.buttonsDefault
    self:updateChatButton()
    if not self.ui or not self.ui:isVisible() then
        self:loadHtml('templates/game_npctrader.html')
    end
    self:translateWindow()
    self:setupWindowDragBehavior()
    local creatureOutfit = self:findWidget("#creatureOutfit")
    if creatureOutfit then
        if type(self.outfit) == "string" then
            creatureOutfit:setImageSource(self.outfit)
        else
            creatureOutfit:setOutfit(self.outfit)
        end
    end
    -- (the same NPC again, its shop asked for in the talk: the talk stays)
    if before ~= self.creatureName then
        self:cloneConsoleMessages()
    end
end

-- the template's own words, in the player's language
function controllerNpcTrader:translateWindow()
    for id, text in pairs({ tabBuy = 'Buy', tabSell = 'Sell', amountLabel = 'Amount', totalLabel = 'Total',
        toggleButton = 'Buy', sellLootButton = 'Sell all' }) do
        local widget = self:findWidget('#' .. id)
        if widget then
            widget:setText(tr(text))
        end
    end
    local all = self:findWidget('#sellLootButton')
    if all then
        all:setTooltip(tr('Sells everything in your bags that this NPC buys. Equipped items, rarity items, tools and the supplies this NPC sells are kept.'))
    end
    for class, text in pairs({ inputConsole = 'Type here to chat', tradeSearchInput = 'Search' }) do
        local input = self:findWidget('.' .. class)
        if input then
            -- (setPlaceholder is not bound to Lua: the style attribute does it)
            input:mergeStyle({ placeholder = tr(text) })
        end
    end
end

-- what a button of the NPC says, in words (the click still sends the server's)
local BUTTON_TIPS = { yes = 'Yes', no = 'No', bye = 'End the conversation', trade = 'See what it buys and sells',
    ['deposit all'] = 'Deposit all your gold', withdraw = 'Withdraw gold', balance = 'See your balance', sail = 'Travel' }

function controllerNpcTrader:buttonTip(text)
    local tip = BUTTON_TIPS[tostring(text or ''):lower()]
    return tip and tr(tip) or text
end

-- a NPC the player clicked opens its shop at once: the greeting asked for one
-- more click on a small icon (gameinterface.lua, talkToNpc, says which NPC)
local TRADE_ICONS = {
    [KeywordButtonIcon.KEYWORDBUTTONICON_GENERALTRADE] = true,
    [KeywordButtonIcon.KEYWORDBUTTONICON_POTIONTRADE] = true,
    [KeywordButtonIcon.KEYWORDBUTTONICON_EQUIPMENTTRADE] = true,
}
local clicked -- { name, at }

function expectShop(name, npc)
    controllerNpcTrader.lastClicked = npc and { name = name, outfit = npc:getOutfit() } or nil
    clicked = { name = name, at = g_clock.millis() }
end

local function openShop(creature, buttons)
    local expected = clicked
    if not expected or creature:getName() ~= expected.name or g_clock.millis() - expected.at > 12000 then
        return
    end
    clicked = nil
    local word
    for _, button in ipairs(buttons or {}) do
        if TRADE_ICONS[button.id] then
            if word then
                return -- several shops: the player picks one
            end
            word = button.text
        end
    end
    local tab = word and modules.game_console.consoleTabBar:getTab('NPCs')
    if tab then
        modules.game_console.sendMessage(word, tab)
    end
end

function onNpcChatWindow(data)
    if controllerNpcTrader:isLegacyMode() then
        controllerNpcTrader:legacy_show()
        return
    end
    if type(data) ~= "table" or type(data.npcIds) ~= "table" or #data.npcIds == 0 then
        return
    end
    -- The server appends every greeting NPC to the list and builds the buttons from the
    -- LAST id (the active conversation); npcIds[1] is the oldest, e.g. a bystander that
    -- happened to be in talk range. Showing npcIds[1] paints the wrong name and outfit.
    local creature = g_map.getCreatureById(data.npcIds[#data.npcIds])
    if creature then
        controllerNpcTrader:initNpcWindow(creature, data.buttons)
        openShop(creature, data.buttons)
    end
end

function controllerNpcTrader:onConsoleKeyPress(event)
    if event.value == KeyEnter then
        local input = controllerNpcTrader:findWidget(".inputConsole")
        if input then
            local text = input:getText()
            if text and #text > 0 then
                controllerNpcTrader:onConsoleTextClicked(nil, text)
                input:clearText()
            end
        end
    end
end

function onNpcTalk(name, level, mode, text, channelId, creaturePos)
    if not controllerNpcTrader.ui or not controllerNpcTrader.ui:isVisible() then
        return
    end

    if mode == MessageModes.NpcTo or mode == MessageModes.NpcFrom or mode == MessageModes.NpcFromStartBlock then
        local consoleBuffer = controllerNpcTrader:findWidget("#consoleBuffer")
        if consoleBuffer then
            controllerNpcTrader:ensureDialogHeader(consoleBuffer)
            local consoleModule = modules.game_console
            local SpeakTypes = consoleModule and consoleModule.SpeakTypes or {}
            local color = '#5FF7F7'
            if SpeakTypes[mode] and SpeakTypes[mode].color then
                color = SpeakTypes[mode].color
            end
            local fullText = text
            if mode == MessageModes.NpcFrom or mode == MessageModes.NpcFromStartBlock then
                fullText = name .. ": " .. modules.game_textmessage.ServerText.npc(text)
            elseif mode == MessageModes.NpcTo then
                fullText = name .. ": " .. text
            end
            local entry = {
                text = fullText,
                color = color,
                name = mode == MessageModes.NpcTo and g_game.getCharacterName() or name,
                clickable = true
            }
            if getHighlightedText then
                entry.coloredData = getHighlightedText(fullText, color, "#1f9ffe")
            end
            createDialogLabel(consoleBuffer, entry)
        end
    end
end

function controllerNpcTrader:updateChatButton()
    local isChatEnabled = modules.game_console.isChatEnabled()
    self.chatMode = isChatEnabled and tr('Chat On') or tr('Chat Off')
    local inputConsole = self:findWidget(".inputConsole")
    if inputConsole then
        inputConsole:setEnabled(isChatEnabled)
    end
end

function controllerNpcTrader:toggleChatMode()
    modules.game_console.toggleChat()
    self:updateChatButton()
end
