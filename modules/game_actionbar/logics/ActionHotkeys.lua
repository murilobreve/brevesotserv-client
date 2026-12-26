local function getUsedHotkeyButton(key)
    if not key or key == "" then
        return nil
    end

    local normalizedKey = key:lower()
    for _, actionbar in pairs(activeActionBars) do
        for _, button in pairs(actionbar.tabBar:getChildren()) do
            local hotkey = button.cache and button.cache.hotkey
            if hotkey and hotkey:lower() == normalizedKey then
                return button
            end
        end
    end
    return nil
end

local function invalidateHotkeyButtonCache()
    if clearHotkeyCache then
        clearHotkeyCache()
    end
end

local function isHotkeyUsedInternal(key, chatType, checkSecondary)
    if not key or not ApiJson.hasCurrentHotkeySet() then
        return false
    end

    for _, data in ipairs(ApiJson.getHotkeyEntries(chatType)) do
        if data["actionsetting"] and data["keysequence"] then
            local keyMatch = data["keysequence"]:lower() == key:lower()
            if checkSecondary then
                if data["secondary"] and keyMatch then
                    return true
                end
            elseif not data["secondary"] and keyMatch then
                return true
            end
        end
    end
    return false
end

local function isHotkeyUsed(key, secondary)
    if not secondary then
        secondary = false
    end

    local chatMode = modules.game_console.isChatEnabled() and 'chatOn' or 'chatOff'
    return isHotkeyUsedInternal(key, chatMode, secondary)
end

local function manageKeyPress(window, keyCode, keyboardModifiers, keyText)
    local keyCombo = determineKeyComboDesc(keyCode, keyboardModifiers, keyText)
    local resetCombo = {"Shift", "Ctrl", "Alt"}
    if table.contains(resetCombo, keyCombo) then
        window.display:setText('')
        window.display.combo = ''
        window.warning:setVisible(false)
        window.buttonOk:setEnabled(true)
        return true
    end

    local shortCut = (keyCombo == "HalfQuote" and "'" or keyCombo)
    window.display:setText(shortCut)
    window.display.combo = keyCombo
    window.warning:setVisible(false)
    window.buttonOk:setEnabled(true)
    if isHotkeyUsed(keyCombo) then
        window.warning:setVisible(true)
        window.warning:setText("This hotkey is already in use and will be overwritten.")
    end

    if table.contains(blockedKeys, keyCombo) then
        window.warning:setVisible(true)
        window.warning:setText("This hotkey is already in use and cannot be overwritten.")
        window.buttonOk:setEnabled(false)
    end
    return true
end

-- check game_hotkeys
local function isHotkeyUsedByGameHotkeys(keyCombo)
    if not keyCombo or keyCombo == "" then
        return false
    end

    if modules.game_hotkeys and modules.game_hotkeys.isHotkeyUsedByManager then
        return modules.game_hotkeys.isHotkeyUsedByManager(keyCombo)
    end

    return false
end

-- (a new profile has a row for each F key there, all of them empty)
local function doesSomethingInGameHotkeys(keyCombo)
    local list = modules.game_hotkeys and modules.game_hotkeys.currentHotkeys
    local row = list and list:getChildById(keyCombo)
    return row ~= nil and (row.itemId ~= nil or row.action ~= nil or (row.value or '') ~= '')
end

local function removeHotkeyFromGameHotkeys(keyCombo)
    if not keyCombo or keyCombo == "" then
        return false
    end

    if modules.game_hotkeys and modules.game_hotkeys.removeHotkeyByCombo then
        return modules.game_hotkeys.removeHotkeyByCombo(keyCombo)
    end

    return false
end

-- check keybind
local function isHotkeyUsedByKeybinds(keyCombo)
    if not keyCombo or keyCombo == "" then
        return false
    end

    if Keybind and Keybind.isKeyComboUsed then
        if Keybind.isKeyComboUsed(keyCombo, nil, nil, CHAT_MODE.ON) then
            return true
        end
        if Keybind.isKeyComboUsed(keyCombo, nil, nil, CHAT_MODE.OFF) then
            return true
        end
    end

    return false
end

function removeHotkeyFromActionBar(keyCombo)
    if not keyCombo or keyCombo == "" then
        return false
    end
    local button = getUsedHotkeyButton(keyCombo)
    if button then
        ApiJson.removeHotkey(button:getId())
        unbindHotkey(keyCombo)
        invalidateHotkeyButtonCache()
        updateButton(button)
        return true
    end
    return false
end
-- /*=============================================
-- =            Windows hotkeys html             =
-- =============================================*/
function assignHotkey(button)
    if ActionBarController.ui then
        ActionBarController:unloadHtml()
    end
    local actionbar = button:getParent():getParent()
    if actionbar.locked then
        alert('Action bar is locked')
        return
    end
    ActionBarController:loadHtml('html/hotkeys.html')
    local ui = ActionBarController.ui

    ActionBarController:scheduleEvent(function()
        ui:centerIn('parent')
    end, 1, "lazyHtml")

    ui:show()
    ui:raise()
    ui:focus()

    local assignWindow = ui
    assignWindow.hotkeyBlock = modules.game_hotkeys.createHotkeyBlock("actionbar_assign_hotkey")
    assignWindow.onDestroy = function()
        if assignWindow.hotkeyBlock then
            assignWindow.hotkeyBlock:release()
            assignWindow.hotkeyBlock = nil
        end
    end

    ui:setTitle(tr('Edit Hotkey for Action Button %s', button:getId()))

    local chatMode = ActionBarController:findWidget("#chatMode")
    local display = ActionBarController:findWidget("#display")
    local desc = ActionBarController:findWidget("#desc")
    local warning = ActionBarController:findWidget("#warning")
    local buttonOk = ActionBarController:findWidget("#buttonOk")
    local buttonClear = ActionBarController:findWidget("#buttonClear")
    local buttonClose = ActionBarController:findWidget("#buttonClose")

    desc:setText(tr('Press the new key and click Ok. Clear takes the key off this button.'))

    local currentHotkey = (button.cache and button.cache.hotkey) or ""
    if currentHotkey ~= "" then
        display:setText(currentHotkey)
    else
        display:setText("")
    end
    display.combo = currentHotkey

    local chatOn = modules.game_console.isChatEnabled()
    if chatOn then
        chatMode:setText(tr('Mode: %s', tr('Chat On')))
    else
        chatMode:setText(tr('Mode: %s', tr('Chat Off')))
    end

    ui:grabKeyboard()
    ui.onKeyDown = function(window, keyCode, keyboardModifiers, keyText)
        local keyCombo = determineKeyComboDesc(keyCode, keyboardModifiers, keyText)
        local resetCombo = {"Shift", "Ctrl", "Alt"}
        if table.contains(resetCombo, keyCombo) then
            display:setText('')
            display.combo = ''
            warning:setVisible(false)
            buttonOk:setEnabled(true)
            return true
        end

        local shortCut = (keyCombo == "HalfQuote" and "'" or keyCombo)
        local fixbugHtmlSystem = ActionBarController.ui.display:getFirstChild()
        if fixbugHtmlSystem then
            fixbugHtmlSystem:setText(shortCut) -- Temp
        end
        display:setText(shortCut)
        display.combo = keyCombo
        warning:setVisible(false)
        buttonOk:setEnabled(true)
        if isHotkeyUsed(keyCombo) then
            warning:setVisible(true)
            warning:setText(tr('Another action button uses this key: it moves to this one.'))
        elseif doesSomethingInGameHotkeys(keyCombo) then
            warning:setVisible(true)
            warning:setText(tr('The hotkey window uses this key: it moves to this button.'))
        end

        -- check keybinds
        if isHotkeyUsedByKeybinds(keyCombo) and Keybind.givesWay(keyCombo) then
            warning:setVisible(true)
            warning:setText(tr('This key opens a window of the game: the action button goes first.'))
        elseif isHotkeyUsedByKeybinds(keyCombo) then
            warning:setVisible(true)
            warning:setText(tr('This key belongs to another command (Options, Hotkeys). Choose another one.'))
            buttonOk:disable()
            return true
        end
        if table.contains(blockedKeys, keyCombo) then
            warning:setVisible(true)
            warning:setText(tr('This key cannot be used here. Choose another one.'))
            buttonOk:setEnabled(false)
        end
        return true
    end

    local okFunc = function()
        local lastHotkey = (button.cache and button.cache.hotkey) or ""
        local hotkey = display.combo or ""

        if hotkey == "" then
            if lastHotkey ~= "" then
                ApiJson.removeHotkey(button:getId())
                unbindHotkey(lastHotkey)
                invalidateHotkeyButtonCache()
                updateButton(button)
            end

            ActionBarController:unloadHtml()
            return true
        end

        ApiJson.clearHotkey(hotkey)
       if isHotkeyUsedByGameHotkeys(hotkey) then
            removeHotkeyFromGameHotkeys(hotkey)
        end
        local usedButton = getUsedHotkeyButton(hotkey)
        if usedButton then
            ApiJson.removeHotkey(usedButton:getId())
            unbindHotkey(hotkey)
        else
            unbindHotkey(hotkey)
        end

        if lastHotkey ~= "" and lastHotkey ~= hotkey then
            ApiJson.removeHotkey(button:getId(), hotkey)
            unbindHotkey(lastHotkey)
        end

        ApiJson.updateActionBarHotkey("TriggerActionButton_" .. button:getId(), hotkey)
        invalidateHotkeyButtonCache()
        if usedButton and usedButton ~= button then
            updateButton(usedButton)
        end
        updateButton(button)

        ActionBarController:unloadHtml()
    end

    local clearFunc = function()
        local assignedHotkey = (button.cache and button.cache.hotkey) or ""
        ApiJson.removeHotkey(button:getId())
        if assignedHotkey ~= '' then
            unbindHotkey(assignedHotkey)
        end

        invalidateHotkeyButtonCache()
        updateButton(button)
        display:setText('')
        display.combo = ''
        ActionBarController:unloadHtml()
    end

    local closeFunc = function()
        ActionBarController:unloadHtml()
    end

    buttonOk.onClick = okFunc
    buttonClear.onClick = clearFunc
    buttonClose.onClick = closeFunc

    ui.onEnter = okFunc
    ui.onEscape = closeFunc
end

function unbindHotkey(hotkey)
    if not gameRootPanel or not hotkey or hotkey == '' then
        return
    end

    g_keyboard.unbindKeyPress(hotkey, nil, gameRootPanel)
    g_keyboard.unbindKeyDown(hotkey, nil, gameRootPanel)
    g_keyboard.unbindKeyUp(hotkey, nil, gameRootPanel)
end
