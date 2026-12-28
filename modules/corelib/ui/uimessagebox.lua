if not UIMiniWindow then
    dofile 'uiminiwindow'
end

-- @docclass
UIMessageBox = extends(UIMiniWindow, 'UIMessageBox')

-- messagebox cannot be created from otui files
function UIMessageBox.create(title, okCallback, cancelCallback)
    local calendar = UIMessageBox.internalCreate()
    return calendar
end

-- A message taller than the screen scrolls inside the box: its buttons stay
-- in sight, the last line can be read.
local function scrollContent(messageBox, innerWidth, innerHeight)
    local content = messageBox.content
    local area = g_ui.createWidget('ScrollablePanel', messageBox)
    area:setId('contentArea')
    area:addAnchor(AnchorTop, 'parent', AnchorTop)
    area:addAnchor(AnchorLeft, 'parent', AnchorLeft)
    area:setMarginTop(36)
    area:setMarginLeft(16)
    area:setSize({ width = innerWidth, height = innerHeight })

    local bar = g_ui.createWidget('VerticalScrollBar', messageBox)
    bar:setId('contentBar')
    bar:addAnchor(AnchorTop, 'contentArea', AnchorTop)
    bar:addAnchor(AnchorBottom, 'contentArea', AnchorBottom)
    bar:addAnchor(AnchorRight, 'contentArea', AnchorRight)
    bar:setStep(28)

    local line = messageBox:getChildById('messageBoxSeparator')
    line:breakAnchors()
    line:addAnchor(AnchorLeft, 'parent', AnchorLeft)
    line:addAnchor(AnchorRight, 'parent', AnchorRight)
    line:addAnchor(AnchorTop, 'contentArea', AnchorBottom)

    content:breakAnchors()
    content:setParent(area)
    content:addAnchor(AnchorTop, 'parent', AnchorTop)
    content:addAnchor(AnchorLeft, 'parent', AnchorLeft)
    content:setMarginTop(0)
    content:setMarginLeft(0)
    area:setVerticalScrollBar(bar)
end

function UIMessageBox.display(title, message, buttons, onEnterCallback, onEscapeCallback)
    local rootWidth = rootWidget and rootWidget:getWidth() or 956
    local rootHeight = rootWidget and rootWidget:getHeight() or 656
    local staticSizes = {
        width = {
            max = math.min(916, math.max(260, rootWidth - 40)),
            min = 246
        },
        height = {
            min = 56,
            max = math.min(616, math.max(120, rootHeight - 40))
        }
    }
    local horizontalPadding = 32
    -- room beside the words for the bar of a message that has to scroll (and
    -- for the end of a full line, which goes a little over its label)
    local barRoom = 40
    local maxContentWidth = staticSizes.width.max - horizontalPadding - barRoom
    local currentSizes = {
        width = 0,
        height = 0
    }

    local messageBox = g_ui.createWidget('MessageBoxWindow', rootWidget)
    messageBox.title = messageBox:getChildById('title')
    messageBox.title:setText(title)

    messageBox.content = messageBox:getChildById('content')
    messageBox.content:setTextWrap(true)
    messageBox.content:setWidth(maxContentWidth)
    messageBox.content:setText(message)
    messageBox.content:resizeToText()
    currentSizes.width = currentSizes.width + math.min(maxContentWidth, math.max(messageBox.content:getWidth(), messageBox.content:getTextSize().width)) + horizontalPadding
    currentSizes.height = currentSizes.height + messageBox.content:getHeight() + 20

    messageBox.holder = messageBox:getChildById('holder')

    currentSizes.height = currentSizes.height + 22
    local buttonsWidth = horizontalPadding - 8
    -- the buttons line up from the right edge: the last one is created first,
    -- so the first one (Yes, Ok, Sell...) ends up on the left
    for i = #buttons, 1, -1 do
        local button = messageBox:addButton(buttons[i].text, buttons[i].callback)
        button:addAnchor(AnchorTop, 'parent', AnchorTop)
        if i == #buttons then
            button:addAnchor(AnchorRight, 'parent', AnchorRight)
            currentSizes.height = currentSizes.height + button:getHeight() + 22
        else
            button:addAnchor(AnchorRight, 'prev', AnchorLeft)
            button:setMarginRight(8)
        end
        buttonsWidth = buttonsWidth + button:getWidth() + 8
    end

    local finalWidth = math.min(staticSizes.width.max - barRoom,
        math.max(staticSizes.width.min, currentSizes.width, buttonsWidth))
    messageBox:setWidth(finalWidth)
    messageBox.content:setWidth(finalWidth - horizontalPadding)
    messageBox.content:resizeToText()

    -- 36 over the words, 16 under; the line and the buttons with their gaps
    currentSizes.height = messageBox.content:getHeight() + 36 + 16
    if #buttons > 0 then
        currentSizes.height = currentSizes.height + 44
    end
    messageBox:setHeight(math.min(staticSizes.height.max, math.max(staticSizes.height.min, currentSizes.height)))
    if currentSizes.height > staticSizes.height.max then
        finalWidth = finalWidth + barRoom
        messageBox:setWidth(finalWidth)
        scrollContent(messageBox, finalWidth - horizontalPadding,
            staticSizes.height.max - (currentSizes.height - messageBox.content:getHeight()))
    end

    if onEnterCallback then
        connect(messageBox, {
            onEnter = onEnterCallback
        })
    end
    if onEscapeCallback then
        connect(messageBox, {
            onEscape = onEscapeCallback
        })
    end

    return messageBox
end

function alert(msg)
    displayInfoBox("Alert", msg)
end

function displayInfoBox(title, message)
    local messageBox
    local defaultCallback = function()
        messageBox:ok()
    end
    messageBox = UIMessageBox.display(title, message, { {
        text = 'Ok',
        callback = defaultCallback
    } }, defaultCallback, defaultCallback)
    return messageBox
end

function displayErrorBox(title, message)
    local messageBox
    local defaultCallback = function()
        messageBox:ok()
    end
    messageBox = UIMessageBox.display(title, message, { {
        text = 'Ok',
        callback = defaultCallback
    } }, defaultCallback, defaultCallback)
    return messageBox
end

function displayCancelBox(title, message)
    local messageBox
    local defaultCallback = function()
        messageBox:cancel()
    end
    messageBox = UIMessageBox.display(title, message, { {
        text = tr('Cancel'),
        callback = defaultCallback
    } }, defaultCallback, defaultCallback)
    return messageBox
end

function displayGeneralBox(title, message, buttons, onEnterCallback, onEscapeCallback)
    return UIMessageBox.display(title, message, buttons, onEnterCallback, onEscapeCallback)
end

function displayGeneralSHOPBox(title, message, description, buttons, onEnterCallback, onEscapeCallback)
    return UIMessageBox.displaySHOP(title, message, description, buttons, onEnterCallback, onEscapeCallback)
end

function UIMessageBox:addButton(text, callback, style)
    local holder = self:getChildById('holder')
    -- the kit's button, as in every window: 86 px, wider only for a long word
    local button = g_ui.createWidget(style or 'MythosButton', holder)
    button:setText(text)
    button:setWidth(math.max(86, button:getTextSize().width + 20))
    connect(button, {
        onClick = callback
    })
    return button
end

function UIMessageBox:ok()
    signalcall(self.onOk, self)
    self.onOk = nil
    self:destroy()
end

function UIMessageBox:cancel()
    signalcall(self.onCancel, self)
    self.onCancel = nil
    self:destroy()
end

function UIMessageBox.displaySHOP(title, message, description, buttons, onEnterCallback, onEscapeCallback)
    local staticSizes = {
        width = {
            max = 390,
            min = 390
        },
        height = {
            min = 216,
            max = 216
        }
    }
    local currentSizes = {
        width = 0,
        height = 0
    }

    local messageBox = g_ui.createWidget('MessageBoxShopWindow', rootWidget)
    messageBox.title = messageBox:getChildById('title')
    messageBox.title:setText(title)
    messageBox.title:setTextAutoResize(true)

    messageBox.content = messageBox:getChildById('content')
    messageBox.content:setText(message)
    messageBox.content:setTextAutoResize(true)
    messageBox.content:setTextWrap(true)
    messageBox.content:setTextAlign(AlignCenter)

    messageBox.additionalLabel:setText(description)
    messageBox.additionalLabel:setTextWrap(true)
    messageBox.additionalLabel:setTextAlign(AlignCenter)

    local contentWidth = messageBox.content:getTextSize().width + messageBox.content:getPaddingLeft() +
    messageBox.content:getPaddingRight()
    local contentHeight = messageBox.content:getHeight() + messageBox.content:getPaddingTop() +
    messageBox.content:getPaddingBottom()

    currentSizes.width = contentWidth + 32
    currentSizes.height = contentHeight + 20

    messageBox.holder = messageBox:getChildById('holder')

    currentSizes.height = currentSizes.height + 22
    -- as in display: the first button (Buy, the kit's primary) on the left
    for i = #buttons, 1, -1 do
        local button = messageBox:addButton(buttons[i].text, buttons[i].callback,
            i == 1 and 'MythosPrimaryButton' or nil)
        button:addAnchor(AnchorTop, 'parent', AnchorTop)
        if i == #buttons then
            button:addAnchor(AnchorRight, 'parent', AnchorRight)
            currentSizes.height = currentSizes.height + button:getHeight() + 22
        else
            button:addAnchor(AnchorRight, 'prev', AnchorLeft)
            button:setMarginRight(8)
        end
    end

    messageBox:setWidth(math.max(staticSizes.width.min, currentSizes.width))
    messageBox:setHeight(math.min(staticSizes.height.max, math.max(staticSizes.height.min, currentSizes.height)))

    if onEnterCallback then
        connect(messageBox, {
            onEnter = onEnterCallback
        })
    end
    if onEscapeCallback then
        connect(messageBox, {
            onEscape = onEscapeCallback
        })
    end

    return messageBox
end
