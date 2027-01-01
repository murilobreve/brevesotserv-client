local ApiJson = {}
local state = {
    actionBar = {},
    actionBarMappings = {},
    clientOptions = {},
    chatOptions = {},
    isChatOnEnabled = false,
    bootstrapComplete = false
}

local DEFAULT_SETTINGS_FILE = "/settings/clientoptions.json"
-- Mythos: a copy of every save, read in its place if the file is ever left
-- half-written (a client closed while writing it): one of the two is always
-- whole, and the player's hotkeys never go back to the defaults
local BACKUP_SETTINGS_FILE = "/settings/clientoptions.backup.json"
local BROKEN_SETTINGS_FILE = "/settings/clientoptions.broken.json"
local DEFAULT_OPTIONS_FILE = "/modules/game_actionbar/json/cipsoft-default-options-minimal.json"

local SAVED_TOP_LEVEL_KEYS = {
    chatOptions = true,
    hotkeyOptions = true,
    options = true,
    profiles = true,
    actionBarVisibility = true,
}

local function isSequentialArray(value)
    local count = 0
    local maxIndex = 0

    for key in pairs(value) do
        if type(key) ~= 'number' or key <= 0 or key % 1 ~= 0 then
            return false, 0
        end

        if key > maxIndex then
            maxIndex = key
        end

        count = count + 1
    end

    return count == maxIndex, maxIndex
end

local function sanitizeValue(value, visited)
    local valueType = type(value)
    if valueType ~= 'table' then
        if valueType == 'number' or valueType == 'string' or valueType == 'boolean' or value == nil then
            return value
        end
        return nil
    end

    visited = visited or {}
    if visited[value] then
        return visited[value]
    end

    local isArray, maxIndex = isSequentialArray(value)
    local sanitized = {}
    visited[value] = sanitized

    if isArray then
        for index = 1, maxIndex do
            local entry = sanitizeValue(value[index], visited)
            if entry ~= nil then
                sanitized[#sanitized + 1] = entry
            end
        end
    else
        for key, entry in pairs(value) do
            local keyType = type(key)
            if keyType == 'string' or keyType == 'number' then
                local sanitizedEntry = sanitizeValue(entry, visited)
                if sanitizedEntry ~= nil then
                    sanitized[keyType == 'number' and tostring(key) or key] = sanitizedEntry
                end
            end
        end
    end

    return sanitized
end

local function sanitizeTopLevelArray(array)
    if type(array) ~= 'table' then
        array = {}
    end

    local sanitized = {}
    for key in pairs(SAVED_TOP_LEVEL_KEYS) do
        local value = array[key]
        if value ~= nil then
            sanitized[key] = sanitizeValue(value, {})
        end
    end

    sanitized.options = sanitized.options or {}
    sanitized.chatOptions = sanitized.chatOptions or {}
    sanitized.hotkeyOptions = sanitized.hotkeyOptions or {}
    sanitized.hotkeyOptions.hotkeySets = sanitizeValue(sanitized.hotkeyOptions.hotkeySets or {}, {})

    sanitized.profiles = sanitizeValue(sanitized.profiles or {}, {})

    return sanitized
end

local replace = {
    ["Ins"] = "Insert",
    ["Del"] = "Delete",
    ["PgUp"] = "PageUp",
    ["PgDown"] = "PageDown",
    ["Num+1"] = "N1",
    ["Num+2"] = "N2",
    ["Num+3"] = "N3",
    ["Num+4"] = "N4",
    ["Num+5"] = "N5",
    ["Num+6"] = "N6",
    ["Num+7"] = "N7",
    ["Num+8"] = "N8",
    ["Num+9"] = "N9",
    ["Num+0"] = "N0",
    ["Return"] = "Enter",
    ["Alt+Return"] = "Alt+Enter",
    ["Shift+Return"] = "Shift+Enter",
    ["Ctrl+Return"] = "Ctrl+Enter",
    ["Alt+PgUp"] = "Alt+PageUp",
    ["Alt+PgDown"] = "Alt+PageDown"
}

local function ensureState()
    state.actionBar = state.actionBar or {}
    state.actionBarMappings = state.actionBarMappings or {}
    state.clientOptions = state.clientOptions or {}
    state.chatOptions = state.chatOptions or {}
    return state
end

local function readJsonFile(file)
    if not g_resources.fileExists(file) then
        return nil
    end

    local status, result = pcall(function()
        return json.decode(g_resources.readFileContents(file))
    end)

    if not status then
        return nil
    end

    return result
end

-- What this game last read or wrote, and that file as it was. Another window of
-- the game (another tab, a second client) writes the same file: a save puts
-- there only what was changed here since, and the other's keys stay
local syncedArray, syncedText = nil, nil

local function sameValue(a, b)
    if type(a) ~= 'table' or type(b) ~= 'table' then
        return a == b
    end
    for key, value in pairs(a) do
        if not sameValue(value, b[key]) then
            return false
        end
    end
    for key in pairs(b) do
        if a[key] == nil then
            return false
        end
    end
    return true
end

local function isList(value)
    return type(value) == 'table' and next(value) ~= nil and (isSequentialArray(value))
end

-- lists (the keys of a chat mode, the slots) are taken whole: the other's
-- unless it was changed here
local function mergeValue(mine, before, theirs)
    if sameValue(mine, before) then
        return theirs
    end
    if type(mine) ~= 'table' or type(before) ~= 'table' or type(theirs) ~= 'table' or
        isList(mine) or isList(before) or isList(theirs) then
        return mine
    end
    local merged = {}
    for key, value in pairs(mine) do
        merged[key] = mergeValue(value, before[key], theirs[key])
    end
    for key, value in pairs(theirs) do
        -- not here: new in the other window, or taken away here
        if mine[key] == nil and before[key] == nil then
            merged[key] = value
        end
    end
    return merged
end

local function getDefaultProfileFromFile(name)
    local default = readJsonFile(DEFAULT_OPTIONS_FILE)
    if not default then
        return nil
    end

    local hotkeyOptions = default.hotkeyOptions
    if not hotkeyOptions or not hotkeyOptions.hotkeySets then
        return nil
    end

    return hotkeyOptions.hotkeySets[name]
end

local function sanitizeHotkeyAssignments()
    local options = ensureState()
    local array = options.array
    if not array then
        return
    end

    local hotkeyOptions = array.hotkeyOptions
    if not hotkeyOptions or not hotkeyOptions.hotkeySets then
        return
    end
end

local function rebuildStateFromArray()
    local options = ensureState()
    options.actionBarMappingsIndex = nil
    local array = options.array

    if not array then
        options.actionBar = {}
        options.actionBarMappings = {}
        options.clientOptions = {}
        options.chatOptions = {}
        options.hotkeySets = nil
        options.profiles = nil
        options.currentHotkeySet = nil
        options.currentHotkeySetName = nil
        options.isChatOnEnabled = false
        return false
    end

    options.profiles = array.profiles

    local hotkeyOptions = array.hotkeyOptions or {}
    array.hotkeyOptions = hotkeyOptions

    options.hotkeySets = hotkeyOptions.hotkeySets or {}
    hotkeyOptions.hotkeySets = options.hotkeySets

    if not options.profiles then
        options.profiles = {}
        array.profiles = options.profiles
        for profileName in pairs(options.hotkeySets) do
            table.insert(options.profiles, profileName)
        end
    end

    local hotkeySetName = options.currentHotkeySetName or hotkeyOptions.currentHotkeySetName
    options.currentHotkeySet = nil

    if hotkeySetName and options.hotkeySets then
        options.currentHotkeySetName = hotkeySetName
        options.currentHotkeySet = options.hotkeySets[hotkeySetName]
    end

    if not options.currentHotkeySet and options.profiles and #options.profiles > 0 then
        options.currentHotkeySetName = options.profiles[1]
        hotkeyOptions.currentHotkeySetName = options.currentHotkeySetName
        options.currentHotkeySet = options.hotkeySets[options.currentHotkeySetName]
    end

    if not options.currentHotkeySet then
        return false
    end

    options.actionBarOptions = options.currentHotkeySet.actionBarOptions
    if not options.actionBarOptions then
        options.actionBarOptions = {}
        options.currentHotkeySet.actionBarOptions = options.actionBarOptions
    end

    options.actionBarMappings = options.actionBarOptions.mappings
    if not options.actionBarMappings then
        options.actionBarMappings = {}
        options.actionBarOptions.mappings = options.actionBarMappings
    end

    options.clientOptions = array.options or {}
    array.options = options.clientOptions

    local visJson = array.actionBarVisibility or {}
    local actionBar = {}
    local lockedBottom = g_settings.getBoolean("actionBarBottomLocked") or false
    for i = 1, 3 do
        local key = "actionBarShowBottom" .. i
        local isVisible = visJson[key]
        if isVisible == nil then isVisible = g_settings.getBoolean(key) end
        if isVisible == nil then isVisible = (i == 1) end
        actionBar[#actionBar + 1] = {
            isVisible = isVisible,
            isLocked = lockedBottom and true or false
        }
    end

    local lockedLeft = g_settings.getBoolean("actionBarLeftLocked") or false
    for i = 1, 3 do
        local key = "actionBarShowLeft" .. i
        local isVisible = visJson[key]
        if isVisible == nil then isVisible = g_settings.getBoolean(key) end
        if isVisible == nil then isVisible = false end
        actionBar[#actionBar + 1] = {
            isVisible = isVisible,
            isLocked = lockedLeft and true or false
        }
    end

    local lockedRight = g_settings.getBoolean("actionBarRightLocked") or false
    for i = 1, 3 do
        local key = "actionBarShowRight" .. i
        local isVisible = visJson[key]
        if isVisible == nil then isVisible = g_settings.getBoolean(key) end
        if isVisible == nil then isVisible = false end
        actionBar[#actionBar + 1] = {
            isVisible = isVisible,
            isLocked = lockedRight and true or false
        }
    end

    options.actionBar = actionBar

    options.chatOptions = array.chatOptions or {}
    array.chatOptions = options.chatOptions
    options.isChatOnEnabled = options.chatOptions.chatModeOn and true or false

    sanitizeHotkeyAssignments()
    return true
end

local function validateHotkeySet()
    ApiJson.bootstrap()
    local options = ensureState()

    if options.currentHotkeySet then
        return options.currentHotkeySet
    end

    local array = options.array
    if not array then
        return nil
    end

    local hotkeyOptions = array.hotkeyOptions
    if not hotkeyOptions or not hotkeyOptions.hotkeySets then
        return nil
    end

    local setName = options.currentHotkeySetName or hotkeyOptions.currentHotkeySetName
    if setName then
        options.currentHotkeySetName = setName
        options.currentHotkeySet = hotkeyOptions.hotkeySets[setName]
    end

    return options.currentHotkeySet
end

local function getCurrentHotkeyEntries(chatMode)
    local set = validateHotkeySet()
    if not set then
        return nil
    end

    chatMode = chatMode or (ensureState().isChatOnEnabled and 'chatOn' or 'chatOff')
    return set[chatMode]
end

local function ensureActionBars()
    ApiJson.bootstrap()
    return ensureState().actionBar
end

local function getMappingKey(barId, buttonId)
    if not barId or not buttonId then
        return nil
    end

    return string.format('%d:%d', barId, buttonId)
end

local function ensureMappingIndex(options)
    options = options or ensureState()

    if options.actionBarMappingsIndex then
        return options.actionBarMappingsIndex
    end

    local index = {}
    local mappings = options.actionBarMappings or {}
    for _, entry in pairs(mappings) do
        local barId = tonumber(entry["actionBar"])
        local buttonId = tonumber(entry["actionButton"])
        if barId and buttonId then
            entry["actionBar"] = barId
            entry["actionButton"] = buttonId
            local key = getMappingKey(barId, buttonId)
            index[key] = entry
        end
    end

    options.actionBarMappingsIndex = index
    return index
end

local function ensureMappings()
    ApiJson.bootstrap()
    local options = ensureState()
    if not options.actionBarMappings then
        options.actionBarMappings = {}
        if options.actionBarOptions then
            options.actionBarOptions.mappings = options.actionBarMappings
        end
    end

    ensureMappingIndex(options)
    return options.actionBarMappings
end

local function findMappingEntry(mappings, barId, buttonId)
    barId = tonumber(barId)
    buttonId = tonumber(buttonId)
    if not barId or not buttonId then
        return nil
    end

    local index = ensureMappingIndex()
    local key = getMappingKey(barId, buttonId)
    local entry = index[key]
    if entry then
        return entry
    end

    for _, candidate in pairs(mappings) do
        local candidateBar = tonumber(candidate["actionBar"])
        local candidateButton = tonumber(candidate["actionButton"])
        if candidateBar and candidateButton then
            candidate["actionBar"] = candidateBar
            candidate["actionButton"] = candidateButton
            if candidateBar == barId and candidateButton == buttonId then
                index[key] = candidate
                return candidate
            end
        end
    end
end

local function getOrCreateMappingEntry(barId, buttonId)
    barId = tonumber(barId)
    buttonId = tonumber(buttonId)
    if not barId or not buttonId then
        return nil
    end

    local mappings = ensureMappings()
    local entry = findMappingEntry(mappings, barId, buttonId)
    if not entry then
        entry = {
            ["actionBar"] = barId,
            ["actionButton"] = buttonId
        }
        mappings[#mappings + 1] = entry
        local index = ensureMappingIndex()
        index[getMappingKey(barId, buttonId)] = entry
    end

    return entry
end

local function isCustomAction(data)
    return not data["actionsetting"] or not data["actionsetting"]["action"]
end

local function isHotkeyConflicting(keyCombo)
    if not keyCombo or keyCombo == "" then
        return false
    end
    if modules.game_hotkeys and modules.game_hotkeys.isHotkeyUsedByManager then
        if modules.game_hotkeys.isHotkeyUsedByManager(keyCombo) then
            return true
        end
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

local function removeConflictingDefaultHotkeys(defaultData)
    if not defaultData or not defaultData.hotkeyOptions or not defaultData.hotkeyOptions.hotkeySets then
        return defaultData
    end
    local hotkeySets = defaultData.hotkeyOptions.hotkeySets
    for profileName, profile in pairs(hotkeySets) do
        if profile.chatOff then
            local filtered = {}
            for _, entry in ipairs(profile.chatOff) do
                if entry.keysequence then
                    if not isHotkeyConflicting(entry.keysequence) then
                        table.insert(filtered, entry)
                    else
                        g_logger.debug(string.format(
                            "[ActionBar] Skipping default hotkey '%s' for profile '%s' (chatOff) - already in use",
                            entry.keysequence, profileName))
                    end
                else
                    table.insert(filtered, entry)
                end
            end
            profile.chatOff = filtered
        end
        if profile.chatOn then
            local filtered = {}
            for _, entry in ipairs(profile.chatOn) do
                if entry.keysequence then
                    if not isHotkeyConflicting(entry.keysequence) then
                        table.insert(filtered, entry)
                    else
                        g_logger.debug(string.format(
                            "[ActionBar] Skipping default hotkey '%s' for profile '%s' (chatOn) - already in use",
                            entry.keysequence, profileName))
                    end
                else
                    table.insert(filtered, entry)
                end
            end
            profile.chatOn = filtered
        end
    end
    return defaultData
end

function ApiJson.loadData(file)
    local result = readJsonFile(file)
    if not result then
        return false
    end

    state.array = sanitizeTopLevelArray(result)
    syncedArray = sanitizeTopLevelArray(result)
    syncedText = g_resources.readFileContents(file)
    state.actionBarMappingsIndex = nil
    state.bootstrapComplete = false
    return true
end

local SAVE_DELAY = 1000
local pendingSaveEvent = nil

-- coalesces bursts of edits (drag & drop, multi-slot changes) into a single disk write
function ApiJson.scheduleSave()
    if pendingSaveEvent then
        return
    end

    pendingSaveEvent = scheduleEvent(function()
        pendingSaveEvent = nil
        ApiJson.saveData()
    end, SAVE_DELAY)
end

function ApiJson.saveData()
    if pendingSaveEvent then
        removeEvent(pendingSaveEvent)
        pendingSaveEvent = nil
    end

    if not state.array then
        ApiJson.bootstrap()
    end

    if not state.array then
        return
    end

    local mine = sanitizeTopLevelArray(state.array)
    local data = mine
    if syncedArray and g_resources.fileExists(DEFAULT_SETTINGS_FILE) and
        g_resources.readFileContents(DEFAULT_SETTINGS_FILE) ~= syncedText then
        local theirs = readJsonFile(DEFAULT_SETTINGS_FILE)
        if type(theirs) == 'table' then
            data = sanitizeTopLevelArray(mergeValue(mine, syncedArray, sanitizeTopLevelArray(theirs)))
        end
    end
    local status, result = pcall(function()
        return json.encode(data)
    end)

    if not status then
        return onError("Error while saving general options settings. Data won't be saved. Details: " .. result)
    end

    if result:len() > 100 * 1024 * 1024 then
        return onError("Something went wrong, file is above 100MB, won't be saved")
    end

    if not g_resources.directoryExists("/settings/") then
        g_resources.makeDir("/settings/")
    end

    -- the copy only from a file that was written whole: written anyway, a
    -- full disk cut both at the same point
    if g_resources.writeFileContents(DEFAULT_SETTINGS_FILE, result) then
        g_resources.writeFileContents(BACKUP_SETTINGS_FILE, result)
        -- (with something of the other's in it, the next save compares again)
        syncedArray, syncedText = mine, data == mine and result or nil
    end
end

function ApiJson.createDefaultSettings()
    if not g_resources.directoryExists("/settings/") then
        g_resources.makeDir("/settings/")
    end

    local defaultData = readJsonFile(DEFAULT_OPTIONS_FILE)
    if defaultData then
        defaultData = removeConflictingDefaultHotkeys(defaultData)
        state.array = sanitizeTopLevelArray(defaultData)
        state.actionBarMappingsIndex = nil
        state.bootstrapComplete = false
        ApiJson.saveData()
    end
end

function ApiJson.refreshState()
    state.bootstrapComplete = rebuildStateFromArray()
    return state.bootstrapComplete
end

function ApiJson.bootstrap()
    if state.bootstrapComplete then
        return true
    end

    if not state.array then
        if not ApiJson.loadData(DEFAULT_SETTINGS_FILE) then
            -- Mythos: a file that is there but can't be read is never
            -- replaced by the defaults: its copy comes back instead
            if ApiJson.loadData(BACKUP_SETTINGS_FILE) then
                g_logger.warning("[ActionBar] clientoptions.json could not be read: its copy was used")
                ApiJson.saveData()
            else
                if g_resources.fileExists(DEFAULT_SETTINGS_FILE) then
                    -- neither reads: the broken file is kept aside
                    g_resources.writeFileContents(BROKEN_SETTINGS_FILE, g_resources.readFileContents(DEFAULT_SETTINGS_FILE))
                end
                ApiJson.createDefaultSettings()
            end
        end
    end

    if not state.array then
        g_logger.error("Failed to load clientoptions.json")
        state.bootstrapComplete = false
        return false
    end

    return ApiJson.refreshState()
end

-- at each login: a character of another window of the game may have changed his
-- keys since this one last read them
function ApiJson.readAgain()
    if state.bootstrapComplete and not pendingSaveEvent and ApiJson.loadData(DEFAULT_SETTINGS_FILE) then
        ApiJson.refreshState()
    end
end

function ApiJson.getClientOptions()
    ApiJson.bootstrap()
    return ensureState().clientOptions
end

function ApiJson.getMappings()
    return ensureMappings()
end

function ApiJson.getMapping(barId, buttonId)
    barId = tonumber(barId)
    buttonId = tonumber(buttonId)
    if not barId or not buttonId then
        return nil
    end

    return findMappingEntry(ApiJson.getMappings(), barId, buttonId)
end

function ApiJson.createOrUpdateText(barId, buttonId, text, sendAutomatic)
    barId = tonumber(barId)
    buttonId = tonumber(buttonId)
    if not barId or not buttonId then
        return
    end

    local entry = getOrCreateMappingEntry(barId, buttonId)
    entry["actionsetting"] = {
        ["chatText"] = text,
        ["sendAutomatically"] = sendAutomatic
    }
end

function ApiJson.createOrUpdateAction(barId, buttonId, useMode, itemId, itemTier)
    barId = tonumber(barId)
    buttonId = tonumber(buttonId)
    if not barId or not buttonId then
        return
    end

    local entry = getOrCreateMappingEntry(barId, buttonId)
    entry["actionsetting"] = {
        ["upgradeTier"] = itemTier,
        ["useObject"] = itemId,
        ["useType"] = useMode
    }
end

function ApiJson.createOrUpdatePassive(barId, buttonId, passiveId)
    barId = tonumber(barId)
    buttonId = tonumber(buttonId)
    if not barId or not buttonId then
        return
    end

    local entry = getOrCreateMappingEntry(barId, buttonId)
    entry["actionsetting"] = {
        ["passiveAbility"] = passiveId
    }
end

function ApiJson.createOrUpdateSpecialAction(barId, buttonId, specialAction)
    barId = tonumber(barId)
    buttonId = tonumber(buttonId)
    if not barId or not buttonId or not specialAction then
        return
    end

    local entry = getOrCreateMappingEntry(barId, buttonId)
    entry["actionsetting"] = {
        ["specialAction"] = specialAction
    }
end

function ApiJson.removeAction(barId, buttonId)
    barId = tonumber(barId)
    buttonId = tonumber(buttonId)
    if not barId or not buttonId then
        return
    end

    local mappings = ApiJson.getMappings()
    local key = getMappingKey(barId, buttonId)
    for index = #mappings, 1, -1 do
        local entry = mappings[index]
        if entry["actionBar"] == barId and entry["actionButton"] == buttonId then
            table.remove(mappings, index)
            if key then
                local mappingIndex = ensureMappingIndex()
                mappingIndex[key] = nil
            end
            break
        end
    end
end

local function ensureMultiActionsSlot(entry, slotIndex)
    if not entry["actionsetting"] then
        entry["actionsetting"] = {}
    end
    local actionsetting = entry["actionsetting"]
    local multiActions = actionsetting["multiActions"]
    if type(multiActions) ~= "table" then
        multiActions = {{}, {}, {}}
        actionsetting["multiActions"] = multiActions
    end
    for i = 1, 3 do
        if type(multiActions[i]) ~= "table" then
            multiActions[i] = {}
        end
    end
    slotIndex = tonumber(slotIndex)
    if not slotIndex or slotIndex < 1 or slotIndex > 3 then
        return nil, multiActions
    end
    return slotIndex, multiActions
end

function ApiJson.createOrUpdateMultiAction(barId, buttonId, slotIndex, useMode, itemId, itemTier, smartMode)
    barId = tonumber(barId)
    buttonId = tonumber(buttonId)
    if not barId or not buttonId then
        return
    end

    local entry = getOrCreateMappingEntry(barId, buttonId)
    local slot, multiActions = ensureMultiActionsSlot(entry, slotIndex)
    if not slot then
        return
    end
    multiActions[slot] = {
        ["useObject"] = itemId,
        ["useType"] = useMode,
        ["upgradeTier"] = itemTier,
        ["useEquipSmartMode"] = smartMode and true or false
    }
end

function ApiJson.createOrUpdateMultiText(barId, buttonId, slotIndex, text, sendAutomatic)
    barId = tonumber(barId)
    buttonId = tonumber(buttonId)
    if not barId or not buttonId then
        return
    end

    local entry = getOrCreateMappingEntry(barId, buttonId)
    local slot, multiActions = ensureMultiActionsSlot(entry, slotIndex)
    if not slot then
        return
    end
    multiActions[slot] = {
        ["chatText"] = text,
        ["sendAutomatically"] = sendAutomatic and true or false
    }
end

function ApiJson.removeMultiAction(barId, buttonId, slotIndex)
    barId = tonumber(barId)
    buttonId = tonumber(buttonId)
    slotIndex = tonumber(slotIndex)
    if not barId or not buttonId or not slotIndex then
        return
    end

    local entry = ApiJson.getMapping(barId, buttonId)
    if not entry or not entry["actionsetting"] then
        return
    end
    local multiActions = entry["actionsetting"]["multiActions"]
    if type(multiActions) ~= "table" then
        return
    end

    if slotIndex >= 1 and slotIndex <= 3 then
        multiActions[slotIndex] = {}
    end

    local allEmpty = true
    for i = 1, 3 do
        local slot = multiActions[i]
        if type(slot) == "table" and next(slot) ~= nil then
            allEmpty = false
            break
        end
    end
    if allEmpty then
        entry["actionsetting"]["multiActions"] = nil
    end
end

-- a set keeps two lists of keys, one for each chat mode. A key that also
-- answers while the player types (F1 to F12, with Ctrl or Alt) is the same in
-- both: given in one only, it went back to the vocation's own on turning the
-- chat on or off. A letter or a number belongs to Chat Off, where the player may
-- want it on a slot that is on an F key with the chat on
local function answersWhileTyping(keyCombo)
    return keyCombo:find('Ctrl+', 1, true) ~= nil or keyCombo:find('Alt+', 1, true) ~= nil or
        keyCombo:find('Cmd+', 1, true) ~= nil or keyCombo:find('Option+', 1, true) ~= nil or
        keyCombo:find('F%d+') ~= nil
end

local function entriesForKey(keyCombo)
    local chatOn = modules.game_console.isChatEnabled()
    if chatOn or answersWhileTyping(keyCombo) then
        return { getCurrentHotkeyEntries('chatOn') or {}, getCurrentHotkeyEntries('chatOff') or {} }
    end
    return { getCurrentHotkeyEntries('chatOff') or {} }
end

-- without `newKey` the slot is left with no key
function ApiJson.removeHotkey(buttonId, newKey)
    if not buttonId then
        return
    end

    -- (the id is text: as a number, slot "1.10" was slot 1.1)
    local action = "TriggerActionButton_" .. buttonId
    local chatOn = modules.game_console.isChatEnabled()
    local entries = getCurrentHotkeyEntries(chatOn and 'chatOn' or 'chatOff')
    if not entries then
        return
    end

    local removed = {}
    for index = #entries, 1, -1 do
        local data = entries[index]
        if data["actionsetting"] and data["actionsetting"]["action"] == action then
            removed[data["keysequence"] or ''] = true
            table.remove(entries, index)
        end
    end

    -- the F key stays with the chat on when the slot takes a letter for Chat Off
    if newKey and not answersWhileTyping(newKey) then
        return
    end
    local others = getCurrentHotkeyEntries(chatOn and 'chatOff' or 'chatOn') or {}
    for index = #others, 1, -1 do
        local data = others[index]
        local key = data["keysequence"] or ''
        if data["actionsetting"] and data["actionsetting"]["action"] == action and removed[key] and answersWhileTyping(key) then
            table.remove(others, index)
        end
    end
end

function ApiJson.clearHotkey(hotkey)
    if not hotkey or hotkey == "" then
        return
    end

    for _, entries in ipairs(entriesForKey(hotkey)) do
        for index = #entries, 1, -1 do
            local data = entries[index]
            if isCustomAction(data) then
                if data.keysequence == hotkey then
                    data.keysequence = ""
                end
                if data.secondarySequence == hotkey then
                    data.secondarySequence = ""
                end
            elseif data.keysequence == hotkey then
                table.remove(entries, index)
            end
        end
    end
end

local function giveKey(entries, actionName, hotkey)
    for _, data in ipairs(entries) do
        if data["actionsetting"] and data["actionsetting"]["action"] == actionName then
            data["keysequence"] = hotkey
            return
        end
    end
    entries[#entries + 1] = {
        ["actionsetting"] = {
            ["action"] = actionName
        },
        ["keysequence"] = hotkey
    }
end

function ApiJson.updateActionBarHotkey(actionName, hotkey)
    if not actionName or not hotkey then
        return
    end

    for _, entries in ipairs(entriesForKey(hotkey)) do
        giveKey(entries, actionName, hotkey)
    end
end

-- the keys as the vocation's template left them: F1 to F12 on slots 1 to 12
local function hasTemplateKeys(entries)
    local count = 0
    for _, data in ipairs(entries) do
        local action = data.actionsetting and data.actionsetting.action or ''
        local slot = action:match('^TriggerActionButton_(.+)$')
        if slot and (data.keysequence or '') ~= '' then
            if slot:match('^1%.(%d+)$') ~= data.keysequence:match('^F(%d+)$') then
                return false
            end
            count = count + 1
        end
    end
    return count == 12
end

-- once for each set: keys the player gave in one chat mode, before a key went
-- to both, go to the other mode too when that one is as the template left it
local function shareKeysOnce(set)
    if set.keysShared then
        return
    end
    set.keysShared = true
    local on, off = set.chatOn or {}, set.chatOff or {}
    local onStock, offStock = hasTemplateKeys(on), hasTemplateKeys(off)
    if onStock == offStock then
        return
    end
    local mine, stock = onStock and off or on, onStock and on or off
    for _, data in ipairs(mine) do
        local action = data.actionsetting and data.actionsetting.action or ''
        local key = data.keysequence or ''
        if action:match('^TriggerActionButton_') and key ~= '' and answersWhileTyping(key) then
            for index = #stock, 1, -1 do
                if stock[index].keysequence == key and not isCustomAction(stock[index]) then
                    table.remove(stock, index)
                end
            end
            giveKey(stock, action, key)
        end
    end
end

function ApiJson.getActionBar(barIndex)
    barIndex = tonumber(barIndex)
    if not barIndex then
        return nil
    end

    local actionBars = ensureActionBars()
    return actionBars[barIndex]
end

function ApiJson.isBarLocked(barIndex)
    local bar = ApiJson.getActionBar(barIndex)
    return bar and bar.isLocked or false
end

function ApiJson.setBarLocked(barIndex, locked)
    local bar = ApiJson.getActionBar(barIndex)
    if bar then
        bar.isLocked = locked and true or false
    end
end

function ApiJson.setBarVisibility(barIndex, optionKey, visible, markCreated)
    visible = visible and true or false
    local bar = ApiJson.getActionBar(barIndex)
    if bar then
        bar.isVisible = visible
        if markCreated then
            bar.created = true
        end
    end

    if state.array then
        state.array.actionBarVisibility = state.array.actionBarVisibility or {}
        state.array.actionBarVisibility[optionKey] = visible
    end

    g_settings.set(optionKey, visible)
end

function ApiJson.getClientOption(optionKey)
    return g_settings.getBoolean(optionKey)
end

function ApiJson.setClientOption(optionKey, value)
    g_settings.set(optionKey, value)
end

function ApiJson.setCurrentHotkeySetName(name)
    if not name or name == "" then
        return false
    end

    ApiJson.bootstrap()
    local options = ensureState()
    local array = options.array
    if not array then
        return false
    end

    local hotkeyOptions = array.hotkeyOptions or {}
    array.hotkeyOptions = hotkeyOptions

    local hotkeySets = hotkeyOptions.hotkeySets or options.hotkeySets or {}
    hotkeyOptions.hotkeySets = hotkeySets

    if not hotkeySets[name] then
        return false
    end

    hotkeyOptions.currentHotkeySetName = name
    options.currentHotkeySetName = name
    options.currentHotkeySet = hotkeySets[name]

    options.actionBarOptions = options.currentHotkeySet.actionBarOptions
    if not options.actionBarOptions then
        options.actionBarOptions = {}
        options.currentHotkeySet.actionBarOptions = options.actionBarOptions
    end

    options.actionBarMappings = options.actionBarOptions.mappings
    if not options.actionBarMappings then
        options.actionBarMappings = {}
        options.actionBarOptions.mappings = options.actionBarMappings
    end

    options.actionBarMappingsIndex = nil
    shareKeysOnce(options.currentHotkeySet)
    return true
end

function ApiJson.createHotkeySet(name, sourceName)
    if not name or name == "" then
        return false
    end

    ApiJson.bootstrap()
    local options = ensureState()
    local array = options.array
    if not array then
        return false
    end

    local hotkeyOptions = array.hotkeyOptions or {}
    array.hotkeyOptions = hotkeyOptions

    local hotkeySets = hotkeyOptions.hotkeySets or options.hotkeySets or {}
    hotkeyOptions.hotkeySets = hotkeySets
    options.hotkeySets = hotkeySets

    if hotkeySets[name] then
        return false
    end

    local source = nil
    if sourceName then
        source = hotkeySets[sourceName]
        if not source then
            return false
        end
    end

    local newSet = source and table.recursivecopy(source) or {
        actionBarOptions = {
            mappings = {}
        },
        chatOn = {},
        chatOff = {}
    }

    hotkeySets[name] = newSet

    local profiles = array.profiles or options.profiles or {}
    array.profiles = profiles
    options.profiles = profiles
    if not table.contains(profiles, name) then
        table.insert(profiles, name)
    end

    return true
end

function ApiJson.renameHotkeySet(oldName, newName)
    if not oldName or oldName == "" or not newName or newName == "" then
        return false
    end

    ApiJson.bootstrap()
    local options = ensureState()
    local array = options.array
    if not array then
        return false
    end

    local hotkeyOptions = array.hotkeyOptions or {}
    array.hotkeyOptions = hotkeyOptions

    local hotkeySets = hotkeyOptions.hotkeySets or options.hotkeySets or {}
    hotkeyOptions.hotkeySets = hotkeySets
    options.hotkeySets = hotkeySets

    if not hotkeySets[oldName] or hotkeySets[newName] then
        return false
    end

    hotkeySets[newName] = hotkeySets[oldName]
    hotkeySets[oldName] = nil

    local profiles = array.profiles or options.profiles or {}
    array.profiles = profiles
    options.profiles = profiles
    for i, profileName in ipairs(profiles) do
        if profileName == oldName then
            profiles[i] = newName
            break
        end
    end

    -- the characters that played on it follow the new name
    for character, setName in pairs(hotkeyOptions.characterSets or {}) do
        if setName == oldName then
            hotkeyOptions.characterSets[character] = newName
        end
    end

    local currentName = options.currentHotkeySetName or hotkeyOptions.currentHotkeySetName
    if currentName == oldName then
        hotkeyOptions.currentHotkeySetName = newName
        options.currentHotkeySetName = newName
        options.currentHotkeySet = hotkeySets[newName]
        options.actionBarOptions = options.currentHotkeySet.actionBarOptions or {}
        options.currentHotkeySet.actionBarOptions = options.actionBarOptions
        options.actionBarMappings = options.actionBarOptions.mappings or {}
        options.actionBarOptions.mappings = options.actionBarMappings
        options.actionBarMappingsIndex = nil
    end

    return true
end

function ApiJson.removeHotkeySet(name)
    if not name or name == "" then
        return false
    end

    ApiJson.bootstrap()
    local options = ensureState()
    local array = options.array
    if not array then
        return false
    end

    local hotkeyOptions = array.hotkeyOptions or {}
    array.hotkeyOptions = hotkeyOptions

    -- the characters that played on it choose again on their next login
    for character, setName in pairs(hotkeyOptions.characterSets or {}) do
        if setName == name then
            hotkeyOptions.characterSets[character] = nil
        end
    end

    local hotkeySets = hotkeyOptions.hotkeySets or options.hotkeySets or {}
    hotkeyOptions.hotkeySets = hotkeySets
    options.hotkeySets = hotkeySets

    if not hotkeySets[name] then
        return false
    end

    hotkeySets[name] = nil

    local profiles = array.profiles or options.profiles or {}
    array.profiles = profiles
    options.profiles = profiles
    table.removevalue(profiles, name)

    local currentName = options.currentHotkeySetName or hotkeyOptions.currentHotkeySetName
    if currentName == name then
        local fallback = nil
        for _, profileName in ipairs(profiles) do
            if hotkeySets[profileName] then
                fallback = profileName
                break
            end
        end
        if not fallback then
            for profileName, _ in pairs(hotkeySets) do
                fallback = profileName
                break
            end
        end
        hotkeyOptions.currentHotkeySetName = fallback
        options.currentHotkeySetName = fallback
        options.currentHotkeySet = fallback and hotkeySets[fallback] or nil
        if options.currentHotkeySet then
            options.actionBarOptions = options.currentHotkeySet.actionBarOptions or {}
            options.currentHotkeySet.actionBarOptions = options.actionBarOptions
            options.actionBarMappings = options.actionBarOptions.mappings or {}
            options.actionBarOptions.mappings = options.actionBarMappings
        else
            options.actionBarOptions = nil
            options.actionBarMappings = nil
        end
        options.actionBarMappingsIndex = nil
    end

    return true
end

-- Mythos: per-vocation hotkey sets (logics/VocationTemplates.lua)
local VOCATION_SET_NAMES = { Sorcerer = true, Druid = true, Paladin = true, Knight = true, Monk = true }

-- Mythos: the hotkey set each character played with last
-- (hotkeyOptions.characterSets, saved with the hotkeys). It comes back on
-- that character's login whatever set another character, or the Options,
-- left in use. Then a set named after the character; nil for a character
-- with neither (it goes on its vocation's set).
function ApiJson.getCharacterHotkeySet(characterName)
    if not characterName or characterName == "" then
        return nil
    end
    ApiJson.bootstrap()
    local array = ensureState().array
    local hotkeyOptions = array and array.hotkeyOptions
    local sets = hotkeyOptions and hotkeyOptions.hotkeySets
    if not sets then
        return nil
    end
    local remembered = hotkeyOptions.characterSets and hotkeyOptions.characterSets[characterName]
    if remembered and sets[remembered] then
        return remembered
    end
    if sets[characterName] then
        return characterName
    end
    return nil
end

--- Remembers `setName` as the set of `characterName`; true when it changed
--- (the caller saves)
function ApiJson.rememberCharacterHotkeySet(characterName, setName)
    if not characterName or characterName == "" or not setName or setName == "" then
        return false
    end
    ApiJson.bootstrap()
    local array = ensureState().array
    if not array then
        return false
    end
    array.hotkeyOptions = array.hotkeyOptions or {}
    local characterSets = array.hotkeyOptions.characterSets or {}
    array.hotkeyOptions.characterSets = characterSets
    if characterSets[characterName] == setName then
        return false
    end
    characterSets[characterName] = setName
    return true
end

local function sameSetting(a, b)
    if type(a) ~= 'table' or type(b) ~= 'table' then
        return a == b
    end
    for key, value in pairs(a) do
        if b[key] ~= value then
            return false
        end
    end
    for key in pairs(b) do
        if a[key] == nil then
            return false
        end
    end
    return true
end

-- still the bar the client ships (or an empty one): nothing of the player's
local function isStockHotkeySet(set)
    local mappings = set and set.actionBarOptions and set.actionBarOptions.mappings or {}
    if #mappings == 0 then
        return true
    end
    local stock = getDefaultProfileFromFile('Knight')
    local stockMappings = stock and stock.actionBarOptions and stock.actionBarOptions.mappings or {}
    if #mappings ~= #stockMappings then
        return false
    end
    for _, wanted in ipairs(stockMappings) do
        local found = false
        for _, entry in ipairs(mappings) do
            if tonumber(entry.actionBar) == wanted.actionBar and tonumber(entry.actionButton) == wanted.actionButton and
                sameSetting(entry.actionsetting, wanted.actionsetting) then
                found = true
                break
            end
        end
        if not found then
            return false
        end
    end
    return true
end

-- bar 1, buttons 1..n from the template, on F1..Fn (chat on and off); the
-- set's other hotkeys stay
local function templateMappings(template)
    local mappings = {}
    for index, entry in ipairs(template) do
        local setting
        if type(entry[1]) == 'number' then
            setting = { useObject = entry[1], useType = entry[2] or 'UseOnTarget' }
        else
            setting = { chatText = entry[1], sendAutomatically = true }
        end
        mappings[#mappings + 1] = { actionBar = 1, actionButton = index, actionsetting = setting }
    end
    return mappings
end

-- the bar exactly as a template left it: nothing of the player's
local function isTemplateSet(set, template)
    local mappings = set and set.actionBarOptions and set.actionBarOptions.mappings or {}
    local wanted = templateMappings(template)
    if #mappings ~= #wanted then
        return false
    end
    for index, entry in ipairs(wanted) do
        local mine = mappings[index]
        if tonumber(mine.actionBar) ~= entry.actionBar or tonumber(mine.actionButton) ~= entry.actionButton or
            not sameSetting(mine.actionsetting, entry.actionsetting) then
            return false
        end
    end
    return true
end

local function fillFromTemplate(set, template)
    local count = #template
    local mappings = templateMappings(template)
    set.actionBarOptions = set.actionBarOptions or {}
    set.actionBarOptions.mappings = mappings

    for _, mode in ipairs({ 'chatOff', 'chatOn' }) do
        local kept = {}
        for _, data in ipairs(set[mode] or {}) do
            local action = data.actionsetting and data.actionsetting.action or ''
            local button = tonumber(action:match('^TriggerActionButton_1%.(%d+)$'))
            local fKey = tonumber((data.keysequence or ''):match('^F(%d+)$'))
            if not (button and button <= count) and not (fKey and fKey <= count) then
                kept[#kept + 1] = data
            end
        end
        for index = 1, count do
            kept[#kept + 1] = {
                actionsetting = { action = 'TriggerActionButton_1.' .. index },
                keysequence = 'F' .. index
            }
        end
        set[mode] = kept
    end
end

--- Moves the player onto the hotkey set `setName`, filled from `template`
--- while it is still stock. A set named after the character, or any set that
--- isn't one of the vocation sets, is the player's choice and is kept.
function ApiJson.useVocationHotkeySet(setName, template, characterName, earlier)
    ApiJson.bootstrap()
    local options = ensureState()
    local array = options.array
    if not array or not template then
        return false
    end

    local hotkeyOptions = array.hotkeyOptions or {}
    array.hotkeyOptions = hotkeyOptions
    hotkeyOptions.hotkeySets = hotkeyOptions.hotkeySets or options.hotkeySets or {}
    local sets = hotkeyOptions.hotkeySets

    if characterName and sets[characterName] then
        return false
    end
    local current = options.currentHotkeySetName or hotkeyOptions.currentHotkeySetName
    if current and sets[current] and not VOCATION_SET_NAMES[current] then
        return false
    end

    if not sets[setName] and not ApiJson.createHotkeySet(setName) then
        return false
    end
    sets = hotkeyOptions.hotkeySets

    -- once: everyone played on the "Knight" set before; a bar built there
    -- goes with the first character that logs in
    if not g_settings.getBoolean('breves_vocation_sets') then
        g_settings.set('breves_vocation_sets', true)
        local previous = current and sets[current]
        if previous and current ~= setName and not isStockHotkeySet(previous) and isStockHotkeySet(sets[setName]) then
            sets[setName] = table.recursivecopy(previous)
        end
    end

    local untouched = isStockHotkeySet(sets[setName])
    for _, before in ipairs(earlier or {}) do
        untouched = untouched or isTemplateSet(sets[setName], before)
    end
    if untouched then
        fillFromTemplate(sets[setName], template)
    end

    -- also refreshes the cached mappings of the set in use
    ApiJson.setCurrentHotkeySetName(setName)
    return true
end

function ApiJson.toggleLockGroup(optionKey, rangeStart, rangeEnd)
    local newState = not ApiJson.getClientOption(optionKey)
    ApiJson.setClientOption(optionKey, newState)

    if rangeStart and rangeEnd then
        for index = rangeStart, rangeEnd do
            ApiJson.setBarLocked(index, newState)
        end
    end

    return newState
end

function ApiJson.getCurrentHotkeySetName()
    ApiJson.bootstrap()
    local options = ensureState()
    local hotkeyOptions = options.array and options.array.hotkeyOptions or {}
    return options.currentHotkeySetName or hotkeyOptions.currentHotkeySetName
end

function ApiJson.hasCurrentHotkeySet()
    return validateHotkeySet() ~= nil
end

function ApiJson.getHotkeyEntries(chatMode)
    local entries = getCurrentHotkeyEntries(chatMode)
    if not entries then
        return {}
    end

    return entries
end

-- every mutation is persisted shortly after it happens, so action bars and
-- hotkeys survive a crash or a forced close instead of only a clean exit
local PERSISTED_MUTATIONS = {
    'createOrUpdateText', 'createOrUpdateAction', 'createOrUpdatePassive', 'createOrUpdateSpecialAction',
    'removeAction', 'createOrUpdateMultiAction', 'createOrUpdateMultiText', 'removeMultiAction',
    'removeHotkey', 'clearHotkey', 'updateActionBarHotkey', 'setBarLocked', 'setBarVisibility',
    'setClientOption', 'setCurrentHotkeySetName', 'createHotkeySet', 'renameHotkeySet', 'removeHotkeySet',
    'toggleLockGroup'
}

local function packResults(...)
    return { n = select('#', ...), ... }
end

for _, name in ipairs(PERSISTED_MUTATIONS) do
    local original = ApiJson[name]
    if original then
        ApiJson[name] = function(...)
            local results = packResults(original(...))
            ApiJson.scheduleSave()
            return unpack(results, 1, results.n)
        end
    end
end

return ApiJson
