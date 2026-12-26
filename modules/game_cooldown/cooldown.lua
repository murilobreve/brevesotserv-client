local ProgressCallback = {
    update = 1,
    finish = 2
}

cooldownWindow = nil

contentsPanel = nil
cooldownPanel = nil
timesPanel = nil
lastPlayer = nil

cooldown = {}
groupCooldown = {}
tierUpgradeFeatureEnabled = false

-- How long the player's own temporary spells last, in seconds. The server
-- tells that one was cast (its cooldown) and which states are on, never how
-- much is left: the seconds are here, and a state that goes off ends the
-- count sooner. Of one kind the last one cast counts, also when it is shorter
-- (a charge ends the haste before it).
local HASTE, BUFF, SHIELD = PlayerStates.Haste, PlayerStates.PartyBuff, PlayerStates.NewManaShield
local TIMED = {
    [6] = { seconds = 30, kind = 'haste', state = HASTE }, -- utani hur
    [39] = { seconds = 22, kind = 'haste', state = HASTE }, -- utani gran hur
    [131] = { seconds = 5, kind = 'haste', state = HASTE }, -- utani tempo hur
    [134] = { seconds = 10, kind = 'haste', state = HASTE }, -- utamo tempo san
    [132] = { seconds = 13, kind = 'fight', state = BUFF }, -- utamo tempo
    [133] = { seconds = 10, kind = 'fight', state = BUFF }, -- utito tempo
    [135] = { seconds = 10, kind = 'fight', state = BUFF }, -- utito tempo san
    [44] = { seconds = 180, kind = 'shield', state = SHIELD }, -- utamo vita
    [45] = { seconds = 200, kind = 'invisible' }, -- utana vid
    [159] = { seconds = 60, kind = 'recovery', state = BUFF }, -- utura
    [160] = { seconds = 60, kind = 'recovery', state = BUFF }, -- utura gran
    [126] = { seconds = 120, kind = 'train', state = BUFF }, -- utito mas sio
    [127] = { seconds = 120, kind = 'protect', state = BUFF }, -- utamo mas sio
    [128] = { seconds = 120, kind = 'heal', state = BUFF }, -- utura mas sio
    [129] = { seconds = 120, kind = 'enchant', state = BUFF }, -- utori mas sio
    [278] = { seconds = 300, kind = 'enlighten', state = BUFF }, -- utevo mas sio
    -- the avatars
    [264] = { seconds = 15, kind = 'avatar' },
    [265] = { seconds = 15, kind = 'avatar' },
    [266] = { seconds = 15, kind = 'avatar' },
    [267] = { seconds = 15, kind = 'avatar' },
    [283] = { seconds = 15, kind = 'avatar' },
}
local TICK = 250
local running = {} -- kind -> { widget, ends, state }
local ready = {} -- spell id -> when its cooldown is over
local enteredAt = 0
local tickEvent

local function stopTime(kind)
    if running[kind] then
        running[kind].widget:destroy()
        running[kind] = nil
    end
end

function clearTimes()
    removeEvent(tickEvent)
    tickEvent = nil
    for kind in pairs(running) do
        stopTime(kind)
    end
end

local function tick()
    tickEvent = nil
    local player = g_game.getLocalPlayer()
    local now = g_clock.millis()
    for kind, time in pairs(running) do
        local left = math.ceil((time.ends - now) / 1000)
        if not player or left <= 0 or kind == 'invisible' and time.shown and not player:isInvisible() then
            stopTime(kind)
        else
            -- (the outfit changes a moment after the cast)
            time.shown = time.shown or player:isInvisible()
            local label = time.widget:getChildById('time')
            label:setText(left > 60 and string.format('%d:%02d', math.floor(left / 60), left % 60) or left .. 's')
            label:setColor(left <= 3 and '#f75f5f' or '#dfdfdf')
        end
    end
    if next(running) then
        tickEvent = scheduleEvent(tick, TICK)
    end
end

local function onSpellCast(spellId, cooldown)
    local now = g_clock.millis()
    -- the same message also shortens a cooldown that is running, and gives the
    -- ones still running at the login: neither is a cast
    local cast = cooldown > 0 and now > (ready[spellId] or 0) - 250 and now - enteredAt > 2000
    ready[spellId] = now + cooldown
    local timed = TIMED[spellId]
    if not timed or not cast or not modules.client_options.getOption('showSpellTimes') then
        return
    end
    local spell, profile, name = Spells.getSpellByIcon(spellId)
    local settings = profile and SpelllistSettings[profile]
    if not settings then
        return
    end
    local before = running[timed.kind]
    local widget = before and before.widget or g_ui.createWidget('SpellTimeLeft', timesPanel)
    local icon = widget:getChildById('icon')
    icon:setImageSource(settings.iconsForGameCooldown)
    icon:setImageClip(Spells.getImageClipCooldown(spell.clientId, profile))
    widget:setTooltip(tr('%s: time left', name))
    running[timed.kind] = { widget = widget, ends = now + timed.seconds * 1000, state = timed.state }
    removeEvent(tickEvent)
    tick()
end

-- a shield that broke, a haste that a paralysis took
local function onStatesChange(player, states)
    for kind, time in pairs(running) do
        if time.state and not player:hasState(time.state, states) then
            stopTime(kind)
        end
    end
end

function init()
    connect(g_game, {
        onGameEnd = offline,
        onGameStart = online,
        onSpellGroupCooldown = onSpellGroupCooldown,
        onSpellCooldown = onSpellCooldown
    })
    connect(LocalPlayer, { onStatesChange = onStatesChange })

    if modules.client_options.getOption('showSpellGroupCooldowns') then
        modules.client_options.setOption('showSpellGroupCooldowns', true)
    else
        modules.client_options.setOption('showSpellGroupCooldowns', false)
    end

    cooldownWindow = g_ui.loadUI('cooldown', modules.game_interface.getBottomPanel())
    contentsPanel = cooldownWindow:getChildById('contentsPanel2')
    cooldownPanel = contentsPanel:getChildById('cooldownPanel')
    timesPanel = contentsPanel:getChildById('timesPanel')

    -- preload cooldown images
    for k, v in pairs(SpelllistSettings) do
        g_textures.preload(v.iconFile)
        g_textures.preload(v.iconsForGameCooldown)
    end

    if g_game.isOnline() then
        online()
    end
end

function terminate()
    disconnect(g_game, {
        onGameEnd = offline,
        onGameStart = online,
        onSpellGroupCooldown = onSpellGroupCooldown,
        onSpellCooldown = onSpellCooldown
    })
    disconnect(LocalPlayer, { onStatesChange = onStatesChange })
    clearTimes()

    cooldownWindow:destroy()
end

function loadIcon(iconId)
    local spell, profile, spellName = Spells.getSpellByIcon(iconId)
    if not spellName then
        print('[WARNING] loadIcon: empty spellName for server spell id: ' .. iconId)
        return nil, nil
    end
    if not profile then
        print('[WARNING] loadIcon: empty profile for server spell id: ' .. iconId)
        return nil, nil
    end

    local icon = cooldownPanel:getChildById(iconId)
    if not icon then
        icon = g_ui.createWidget('SpellIcon')
        icon:setId(iconId)
    end

    local spellSettings = SpelllistSettings[profile]
    if spellSettings then
        icon:setImageSource(spellSettings.iconsForGameCooldown)
        icon:setImageClip(Spells.getImageClipCooldown(spell.clientId, profile))
        icon.spellName = spellName
        local progressRect = icon:getChildById(iconId)
        local isNewProgressRect = false
        if not progressRect then
            progressRect = g_ui.createWidget('SpellProgressRect', icon)
            progressRect:setId(iconId)
            progressRect:fill('parent')
            isNewProgressRect = true
        end
        progressRect.icon = icon
        progressRect:setTooltip(spellName .. " (" .. (spell.exhaustion / 1000) .. " sec. cooldown)")
        if isNewProgressRect then
            progressRect:setPercent(0)
        end
    else
        print('[WARNING] loadIcon: empty spell icon for server spell id: ' .. iconId)
        icon = nil
    end
    return icon, spellName
end

function online()
    enteredAt = g_clock.millis()
    ready = {}
    tierUpgradeFeatureEnabled = g_game.getFeature(GameForgeSkillStats) or g_game.getFeature(GameCharacterSkillStats)

    local console = modules.game_console.consolePanel
    if console then
        console:addAnchor(AnchorTop, cooldownWindow:getId(), AnchorBottom)
    end
    if not g_game.getFeature(GameSpellList) then
        modules.client_options.setOption('showSpellGroupCooldowns', false)
        return
    end
    local children = contentsPanel:getChildren()
    local oldProtocol = g_game.getClientVersion() > 1100
    local monkFeature = g_game.getFeature(GameVocationMonk)
    for i = 9, #children - 3 do -- hide group icons old protocol
        local widget = children[i]
        if widget then
            local id = widget:getId()
            local visible = oldProtocol
            if id and string.find(id, 'Virtue') then
                visible = monkFeature
            end
            widget:setVisible(visible)
            widget:setWidth(visible and 22 or 0)
        end
    end

    if not lastPlayer or lastPlayer ~= g_game.getCharacterName() then
        refresh()
        lastPlayer = g_game.getCharacterName()
    end
end

function offline()
    tierUpgradeFeatureEnabled = false
    clearTimes()

    local console = modules.game_console.consolePanel
    if console then
        console:removeAnchor(AnchorTop)
        console:fill('parent')
    end
    if g_game.getFeature(GameSpellList) then
        --cooldownWindow:setParent(nil, true)
    end
end

function refresh()
    if cooldownPanel then
        cooldownPanel:destroyChildren()
    end
end

function removeCooldown(progressRect)
    removeEvent(progressRect.event)
    if progressRect.icon then
        progressRect.icon:destroy()
        progressRect.icon = nil
    end
    progressRect = nil
end

function turnOffCooldown(progressRect)
    removeEvent(progressRect.event)
    progressRect.event = nil
    progressRect.callback = nil
    if progressRect.icon then
        progressRect.icon:setOn(false)
        progressRect.icon = nil
    end

    -- create particles
    --[[local particle = g_ui.createWidget('GroupCooldownParticles', progressRect)
  particle:fill('parent')
  scheduleEvent(function() particle:destroy() end, 1000) -- hack until onEffectEnd]]

    progressRect = nil
end

function initCooldown(progressRect, updateCallback, finishCallback)
    progressRect:setPercent(0)

    progressRect.callback = {}
    progressRect.callback[ProgressCallback.update] = updateCallback
    progressRect.callback[ProgressCallback.finish] = finishCallback

    updateCallback()
end

function hasTierUpgradeFeature()
    return tierUpgradeFeatureEnabled
end

function updateCooldown(progressRect, duration)
    if not progressRect or progressRect:isDestroyed() then
        return
    end

    local callbacks = progressRect.callback
    if not callbacks then
        return
    end
    progressRect:setPercent(progressRect:getPercent() + 10000 / duration)

    if progressRect:getPercent() < 100 then
        removeEvent(progressRect.event)
        local updateCallback = callbacks[ProgressCallback.update]
        if not updateCallback then
            return
        end
        progressRect.event = scheduleEvent(function()
            if progressRect and not progressRect:isDestroyed() and progressRect.callback then
                updateCallback()
            end
        end, 100)
    else
        local finishCallback = callbacks[ProgressCallback.finish]
        if finishCallback then
            finishCallback()
        end
    end
end

function isGroupCooldownIconActive(groupId)
    if hasTierUpgradeFeature() then
        local current = groupCooldown[groupId]
        return type(current) == 'number' and g_clock.millis() < current
    else
        return groupCooldown[groupId] == true
    end
end

function isCooldownIconActive(iconId)
    if hasTierUpgradeFeature() then
        local current = cooldown[iconId]
        return type(current) == 'number' and g_clock.millis() < current
    else
        return cooldown[iconId] == true
    end
end

function onSpellCooldown(iconId, duration)
    onSpellCast(iconId, duration)
    if not cooldownWindow:isVisible() then
        return
    end
    local icon, spellName = loadIcon(iconId)
    if not icon then
        print('[WARNING] Can not load cooldown icon on spell with id: ' .. iconId)
        return
    end
    icon:setParent(cooldownPanel)

    local progressRect = icon:getChildById(iconId)
    if not progressRect then
        progressRect = g_ui.createWidget('SpellProgressRect', icon)
        progressRect:setId(iconId)
        progressRect:fill('parent')
    end
    progressRect.icon = icon
    progressRect:setPercent(0)

    local updateFunc = function()
        updateCooldown(progressRect, duration)
    end
    local finishFunc = function()
        removeCooldown(progressRect)
        cooldown[iconId] = nil
    end
    initCooldown(progressRect, updateFunc, finishFunc)
    if hasTierUpgradeFeature() then
        cooldown[iconId] = g_clock.millis() + duration
    else
        cooldown[iconId] = true
    end
end

function onSpellGroupCooldown(groupId, duration)
    if not cooldownWindow:isVisible() then
        return
    end
    if not SpellGroups[groupId] then
        return
    end

    local icon = contentsPanel:getChildById('groupIcon' .. SpellGroups[groupId])
    local progressRect = contentsPanel:getChildById('progressRect' .. SpellGroups[groupId])
    if icon then
        icon:setOn(true)
        removeEvent(icon.event)
    end

    if progressRect then
        progressRect.icon = icon
        removeEvent(progressRect.event)
        local updateFunc = function()
            updateCooldown(progressRect, duration)
        end
        local finishFunc = function()
            turnOffCooldown(progressRect)
            groupCooldown[groupId] = nil
        end
        initCooldown(progressRect, updateFunc, finishFunc)
        if hasTierUpgradeFeature() then
            groupCooldown[groupId] = g_clock.millis() + duration
        else
            groupCooldown[groupId] = true
        end
    end
end

function setSpellGroupCooldownsVisible(visible)
    if visible then
        cooldownWindow:setHeight(30)
        cooldownWindow:show()
    else
        cooldownWindow:hide()
        cooldownWindow:setHeight(10)
    end
end
