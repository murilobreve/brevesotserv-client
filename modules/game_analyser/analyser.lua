analyserMiniWindow = nil
analyserButton = nil
if not configPopupWindow then
  configPopupWindow = {}
end

openedWindows = {}
cancelNextRelease = nil

-- Party member tracking
partyMemberCheckEvent = nil
local lastPartyMembers = {}

-- XP gained this frame, for the analysers at once (addPendingXpGain)
local pendingXpGain = 0
local xpGainEvent

local analyserWindows = {
  huntingButton = 'styles/hunting',
  lootButton = 'styles/loot',
  supplyButton = 'styles/supply',
  impactButton = 'styles/impact',
  damageButton = 'styles/input',
  xpButton = 'styles/xp',
  dropButton = 'styles/droptracker',
  partyButton = 'styles/partyhunt',
  bossButton = 'styles/boss'
}

-- Utility function to get combat name from effect ID
function getCombatName(effectId)
  if not effectId then
    return "Unknown"
  end
  
  -- Use the clientCombat table from player.lua
  if clientCombat and clientCombat[effectId] then
    return clientCombat[effectId].id or "Unknown"
  end
  
  -- Fallback names if clientCombat is not available
  local combatNames = {
    [0] = "Physical",
    [1] = "Fire", 
    [2] = "Earth",
    [3] = "Energy",
    [4] = "Ice",
    [5] = "Holy",
    [6] = "Death",
    [7] = "Healing",
    [8] = "Drown",
    [9] = "Lifedrain",
    [10] = "Manadrain"
  }
  
  return combatNames[effectId] or "Unknown"
end

-- objects
function init()

  analyserButton = modules.game_mainpanel.addToggleButton('analyzerButton', 
                                                            tr('Open analytics selector window'),
                                                            '/images/options/analyzers',
                                                            toggle)

  analyserButton:setOn(false)
    
  analyserMiniWindow = g_ui.loadUI('analyser')
  analyserMiniWindow:disableResize()
  analyserMiniWindow:close()
  analyserMiniWindow:setup()

  -- Hide buttons we don't want in the main analyser selector window
  local toggleFilterButton = analyserMiniWindow:recursiveGetChildById('toggleFilterButton')
  if toggleFilterButton then
    toggleFilterButton:setVisible(false)
  end
  
  local newWindowButton = analyserMiniWindow:recursiveGetChildById('newWindowButton')
  if newWindowButton then
    newWindowButton:setVisible(false)
  end

  -- Position contextMenuButton where toggleFilterButton was (to the left of minimize button)
  local contextMenuButton = analyserMiniWindow:recursiveGetChildById('contextMenuButton')
  local minimizeButton = analyserMiniWindow:recursiveGetChildById('minimizeButton')
  
  if contextMenuButton and minimizeButton then
    contextMenuButton:setVisible(true)
    contextMenuButton:breakAnchors()
    contextMenuButton:addAnchor(AnchorTop, minimizeButton:getId(), AnchorTop)
    contextMenuButton:addAnchor(AnchorRight, minimizeButton:getId(), AnchorLeft)
    contextMenuButton:setMarginRight(7)  -- Same margin as toggleFilterButton had
    contextMenuButton:setMarginTop(0)
  end

  -- Position lockButton to the left of contextMenuButton
  local lockButton = analyserMiniWindow:recursiveGetChildById('lockButton')
  
  if lockButton and contextMenuButton then
    lockButton:setVisible(true)
    lockButton:breakAnchors()
    lockButton:addAnchor(AnchorTop, contextMenuButton:getId(), AnchorTop)
    lockButton:addAnchor(AnchorRight, contextMenuButton:getId(), AnchorLeft)
    lockButton:setMarginRight(2)  -- Same margin as in miniwindow style
    lockButton:setMarginTop(0)
  end

  configPopupWindow["lootButton"] = g_ui.displayUI('styles/lootTarget')
  configPopupWindow["lootButton"]:hide()

  configPopupWindow["impactButton"] = g_ui.displayUI('styles/dpshpsTarget')
  configPopupWindow["impactButton"]:hide()

  configPopupWindow["xpButton"] = g_ui.displayUI('styles/xpTarget')
  configPopupWindow["xpButton"]:hide()

  configPopupWindow["dropButton"] = g_ui.displayUI('styles/dropTarget')
  configPopupWindow["dropButton"]:hide()

  huntingButton = analyserMiniWindow:recursiveGetChildById("huntingButton")
  lootButton = analyserMiniWindow:recursiveGetChildById("lootButton")
  supplyButton = analyserMiniWindow:recursiveGetChildById("supplyButton")
  impactButton = analyserMiniWindow:recursiveGetChildById("impactButton")
  damageButton = analyserMiniWindow:recursiveGetChildById("damageButton")
  xpButton = analyserMiniWindow:recursiveGetChildById("xpButton")
  dropButton = analyserMiniWindow:recursiveGetChildById("dropButton")
  partyButton = analyserMiniWindow:recursiveGetChildById("partyButton")
  bossButton = analyserMiniWindow:recursiveGetChildById("bossButton")

  for id, style in pairs(analyserWindows) do
    openedWindows[id] = g_ui.loadUI(style)
    if openedWindows[id] then
      openedWindows[id]:setup()
      openedWindows[id].closeButton.onClick = function() toggleAnalysers(id) end
      openedWindows[id]:close()
      connect(openedWindows[id], {
        onOpen = function() onAnalyserOpen(id) end,
        onClose = function() onAnalyserClose(id) end
      })
      local scrollbar = openedWindows[id]:getChildById('miniwindowScrollBar')
      scrollbar:mergeStyle({ ['$!on'] = { }})
    end
  end

  HuntingAnalyser:create()
  HuntingAnalyser:updateWindow()

  LootAnalyser:create()
  LootAnalyser:updateWindow()

  SupplyAnalyser:create()
  SupplyAnalyser:updateWindow()

  ImpactAnalyser:create()
  ImpactAnalyser:updateWindow()

  InputAnalyser:create()
  InputAnalyser:updateWindow()

  XPAnalyser:create()
  XPAnalyser:updateWindow()

  DropTrackerAnalyser:create()
  DropTrackerAnalyser:updateWindow()

  PartyHuntAnalyser:create()
  PartyHuntAnalyser:updateWindow()
  PartyLoot.create()

  BossCooldown:create()
  BossCooldown:updateWindow()

  connect(g_game, {
    onGameStart = onlineAnalyser,
    onGameEnd = offlineAnalyser,
    onSaveState = onSaveState,
    onSupplyTracker = onSupplyTracker,
    onLootStats = onLootStats,
    onImpactTracker = onImpactTracker,
    onKillTracker = onKillTracker,
    onPartyAnalyzer = onPartyAnalyzer,
    onBossCooldown = onBossCooldown,
    onUpdateExperience = onUpdateExperience,
  })

  connect(LocalPlayer, {
    onExperienceChange = onExperienceChange,
    onLevelChange = onLevelChange,
    onPartyMembersChange = onPartyMembersChange
  })

  connect(Creature, {
      onShieldChange = onShieldChange,
  })
  
  -- Set up party member tracking as backup (less frequent since shield changes trigger it)
  if partyMemberCheckEvent then
    partyMemberCheckEvent:cancel()
  end
  partyMemberCheckEvent = cycleEvent(checkPartyMembersChange, 5000) -- Every 5 seconds as backup

end

function terminate()
  PartyLoot.terminate()
  if xpGainEvent then
    removeEvent(xpGainEvent)
    xpGainEvent = nil
  end
  pendingXpGain = 0
  if analyserButton then
    analyserButton:destroy()
    analyserButton = nil
  end

  if analyserMiniWindow then
    analyserMiniWindow:destroy()
    analyserMiniWindow = nil
  end

  for _, w in pairs(openedWindows) do
    w:destroy()
  end
  openedWindows = {}

  for _, w in pairs(configPopupWindow) do
    w:destroy()
  end
  configPopupWindow = {}

  disconnect(g_game, {
    onGameStart = onlineAnalyser,
    onGameEnd = offlineAnalyser,
    onSaveState = onSaveState,
    onSupplyTracker = onSupplyTracker,
    onLootStats = onLootStats,
    onImpactTracker = onImpactTracker,
    onKillTracker = onKillTracker,
    onPartyAnalyzer = onPartyAnalyzer,
    onBossCooldown = onBossCooldown,
    onUpdateExperience = onUpdateExperience,
  })
  disconnect(LocalPlayer, {
    onExperienceChange = onExperienceChange,
    onLevelChange = onLevelChange,
    onPartyMembersChange = onPartyMembersChange
  })

  disconnect(Creature, {
      onShieldChange = onShieldChange,
  })
  
  -- Clean up party member tracking
  if partyMemberCheckEvent then
    partyMemberCheckEvent:cancel()
    partyMemberCheckEvent = nil
  end

end

-- The options of the analysers, one file each under /characterdata/<id>. They are
-- written a second after the player changes one, and not only at the logout: a
-- tab that is closed or a program that is killed never gets there.
local SAVE_DELAY = 1000
local saveEvent
local loading = false
local written = {}

-- (only when something changed: the interface asks for it from time to time)
function saveCharacterFile(name, config)
  local player = g_game.getLocalPlayer()
  if not player then
    return
  end
  local directory = '/characterdata/' .. player:getId()
  local file = directory .. '/' .. name
  local encoded, text = pcall(json.encode, config, 2)
  if not encoded then
    return g_logger.error('Analyser: ' .. file .. ' not saved. ' .. tostring(text))
  end
  if written[file] == text then
    return
  end
  pcall(function() g_resources.makeDir('/characterdata') end)
  pcall(function() g_resources.makeDir(directory) end)
  if pcall(function() g_resources.writeFileContents(file, text) end) then
    written[file] = text
  end
end

local function saveAnalysers()
  if saveEvent then
    removeEvent(saveEvent)
    saveEvent = nil
  end
  if loading or not g_game.getLocalPlayer() then
    return
  end
  HuntingAnalyser:saveConfigJson()
  ImpactAnalyser:saveConfigJson()
  InputAnalyser:saveConfigJson()
  XPAnalyser:saveConfigJson()
  DropTrackerAnalyser:saveConfigJson()
  saveGainAndWastConfigJson()
end
onSaveState = saveAnalysers

function saveAnalysersSoon()
  if loading or saveEvent or not g_game.isOnline() then
    return
  end
  saveEvent = scheduleEvent(function()
    saveEvent = nil
    saveAnalysers()
  end, SAVE_DELAY)
end

-- login: another character is in the game, with his own options ("Start New
-- Session" of the hunting analyser only clears the numbers)
function startNewSession(login)
  loading = true
  for _, analyser in ipairs({ HuntingAnalyser, LootAnalyser, SupplyAnalyser, ImpactAnalyser, InputAnalyser, XPAnalyser, DropTrackerAnalyser }) do
    -- (one with a broken file does not take the others with it)
    local ok, err = pcall(function()
      analyser:reset()
      if login and analyser.loadConfigJson then
        analyser:loadConfigJson()
      end
      analyser:updateWindow(true, true)
    end)
    if not ok then
      g_logger.error('Analyser: ' .. tostring(err))
    end
  end
  if login then
    loadGainAndWastConfigJson()
  end
  loading = false

  PartyHuntAnalyser:reset()
  PartyHuntAnalyser:updateWindow(true, true)
  PartyHuntAnalyser:startEvent()
  ControllerAnalyser:startEvent()
end

-- Who left the game last, and when
local lastPlayed

-- The same character back in the game (he died, the connection dropped): the
-- hunt goes on from where it was, without the time he was away. Another one
-- starts from zero.
local function resumeSession()
  local player = g_game.getLocalPlayer()
  if not lastPlayed or not player or lastPlayed.id ~= player:getId() then
    return false
  end
  local millis = math.max(0, g_clock.millis() - lastPlayed.millis)
  local seconds = math.max(0, os.time() - lastPlayed.time)
  for _, analyser in ipairs({ HuntingAnalyser, LootAnalyser, SupplyAnalyser, ImpactAnalyser, InputAnalyser, XPAnalyser, DropTrackerAnalyser }) do
    analyser.launchTime = (analyser.launchTime or 0) + millis
    -- (0: "Reset Data", counted from nothing)
    if (analyser.session or 0) > 0 then
      analyser.session = analyser.session + seconds
    end
    if analyser.lastMinuteUpdate then
      analyser.lastMinuteUpdate = analyser.lastMinuteUpdate + millis
    end
  end
  return true
end

function onlineAnalyser()
  if resumeSession() then
    -- (nobody is in a party right after the login)
    PartyHuntAnalyser:reset()
    PartyHuntAnalyser:updateWindow(true, true)
    PartyHuntAnalyser:startEvent()
    ControllerAnalyser:startEvent(true)
  else
    startNewSession(true)
  end
  lastPlayed = nil
  PartyLoot.onGameStart()

  -- the windows as this character left them
  analyserMiniWindow:setupOnStart()
  for _, window in pairs(openedWindows) do
    window:setupOnStart()
  end
end

function offlineAnalyser()
  saveAnalysers()
  local player = g_game.getLocalPlayer()
  lastPlayed = player and { id = player:getId(), millis = g_clock.millis(), time = os.time() }
  -- (the experience of the next login is not a gain)
  HuntingAnalyser.lastExp = nil
  XPAnalyser.lastExp = nil
  BossCooldown.cooldown = {}
end

-- A window with no column yet gets one with room for it
local function placeWindow(window)
  if window:getParent() then
    return true
  end
  local panel = modules.game_interface.findContentPanelAvailable(window, window:getMinimumHeight())
  if not panel then
    return false
  end
  panel:addChild(window)
  return true
end

function toggle()
  if analyserMiniWindow:isVisible() then
    hide()
  else
    show()
  end
end

function hide()
  analyserMiniWindow:close()
end

function onOpen()
  if not analyserMiniWindow.minimized then
    analyserMiniWindow:setHeight(237)
  end
  analyserButton:setOn(true)
end

function onClose()
  if analyserButton then
    analyserButton:setOn(false)
  end
end

function show()
  if placeWindow(analyserMiniWindow) then
    analyserMiniWindow:open()
  end
end

-- However it opens (its button, the login), the analyser is drawn as its
-- options say and its button is lit
function onAnalyserOpen(id)
  local button = analyserMiniWindow:recursiveGetChildById(id)
  if button then
    button:setOn(true)
  end
  if id == 'impactButton' then
    ImpactAnalyser:checkAnchos()
  elseif id == 'damageButton' then
    InputAnalyser:checkAnchos()
  elseif id == 'xpButton' then
    XPAnalyser:checkAnchos()
    XPAnalyser:forceUpdateUI()  -- Update UI with any accumulated XP data
  end
end

function onAnalyserClose(id)
  local button = analyserMiniWindow and analyserMiniWindow:recursiveGetChildById(id)
  if button then
    button:setOn(false)
  end
  if id == 'bossButton' then
    toggleBossCDFocus(false)
  end
end

function toggleAnalysers(buttonId)
  local widget = openedWindows[buttonId]
  if not widget then
    return
  end

  if widget:isVisible() then
    widget:close()
  elseif placeWindow(widget) then
    -- the last one asked for goes to the end of the column
    widget:getParent():moveChildToIndex(widget, widget:getParent():getChildCount())
    widget:open()
    if buttonId == 'bossButton' then
      toggleBossCDFocus(false)
      widget:focus()
    end
  end
end

-- the XP of the kills of one frame goes to the analysers at once: they
-- redraw their windows and graphs on every gain, and an area spell that
-- killed many monsters did it once per monster
local function addPendingXpGain()
  xpGainEvent = nil
  local gain = pendingXpGain
  pendingXpGain = 0
  if gain > 0 then
    HuntingAnalyser:addRawXPGain(gain)
    HuntingAnalyser:addXpGain(gain)
    XPAnalyser:addRawXPGain(gain)
    XPAnalyser:addXpGain(gain)
  end
end

function onExperienceChange(localPlayer, value)
  -- This function is called when the player's total experience changes
  -- We should track the experience progression here
  
  -- Calculate XP gain BEFORE setting up start exp
  local previousExp = XPAnalyser.lastExp
  
  -- Setup start experience if this is the first time
  HuntingAnalyser:setupStartExp(value)
  XPAnalyser:setupStartExp(value)
  
  -- Calculate XP gain from experience change using the previous value
  -- Only calculate gain if we have a previous value and current value is higher
  if previousExp and previousExp > 0 and value > previousExp then
    pendingXpGain = pendingXpGain + (value - previousExp)
    if not xpGainEvent then
      xpGainEvent = scheduleEvent(addPendingXpGain, 1)
    end
  end
  
  -- Update the last experience for next comparison
  XPAnalyser.lastExp = value
  HuntingAnalyser.lastExp = value
end

function onUpdateExperience(rawExp, exp)
end

-- Mythos: the server's prices (game_quickloot asks for them at login). The
-- normal loot value comes through Cyclopedia.Items.getNpcValue; these two
-- cover what that can't: rarity items and supplies.

-- What Gersao's rare window pays for one rarity `item` ((his normal price +
-- flat) x the grade's multiplier), nil for a normal item or one he doesn't buy
function serverRarePrice(item)
  local quickLoot = modules.game_quickloot and modules.game_quickloot.QuickLoot
  local rule = quickLoot and quickLoot.rareSell
  local normal = rule and quickLoot.prices and quickLoot.prices[item:getId()]
  local grade = normal and ItemsDatabase and ItemsDatabase.getItemRarityGrade(item)
  if not grade then
    return nil
  end
  local multiplier = (rule.multiplier or {})[grade] or 1
  return math.floor((normal + (rule.flat or 0)) * multiplier)
end

-- The cheapest an NPC on the map sells `itemId` for, nil when unknown
function serverSupplyPrice(itemId)
  local quickLoot = modules.game_quickloot and modules.game_quickloot.QuickLoot
  return quickLoot and quickLoot.supplyPrices and quickLoot.supplyPrices[itemId] or nil
end

function onLootStats(item, name)
  HuntingAnalyser:addLootedItems(item, name)
  LootAnalyser:addLootedItems(item, name)
end

function onSupplyTracker(itemId)
  HuntingAnalyser:addSuppliesItems(itemId)
  SupplyAnalyser:addSuppliesItems(itemId)
end

function onImpactTracker(analyzerType, amount, effect, target)
  if analyzerType == ANALYZER_HEAL then
    HuntingAnalyser:addHealing(amount)
    ImpactAnalyser:addHealing(amount)
  elseif analyzerType == ANALYZER_DAMAGE_DEALT then
    HuntingAnalyser:addDealDamage(amount)
    ImpactAnalyser:addDealDamage(amount, effect)
  elseif analyzerType == ANALYZER_DAMAGE_RECEIVED then
    InputAnalyser:addInputDamage(amount, effect, target)
  end
end

function onKillTracker(monsterName, monsterOutfit, dropItems)
  HuntingAnalyser:addMonsterKilled(monsterName)
  DropTrackerAnalyser:checkMonsterKilled(monsterName, monsterOutfit, dropItems)
end


-- Loot and Wast file
function loadGainAndWastConfigJson()
  local config = {
    gainGaugeTarget = 0,
    gainGaugeVisible = true,
    gainGraphVisible = true,
    wasteGaugeTarget = 0,
    wasteGaugeVisible = true,
    wasteGraphVisible = true,
  }

  local player = g_game.getLocalPlayer()
  if not player then return end

  local file = "/characterdata/" .. player:getId() .. "/gainandwaste.json"
  if g_resources.fileExists(file) then
    local status, result = pcall(function()
      return json.decode(g_resources.readFileContents(file))
    end)

    if not status then
      return g_logger.error("Error while reading characterdata file. Details: " .. result)
    end

    config = result
  end

  LootAnalyser:setLootPerHourGauge(config.gainGaugeVisible)
  LootAnalyser:setLootPerHourGraph(config.gainGraphVisible)
  LootAnalyser:setTarget(config.gainGaugeTarget)

  SupplyAnalyser:setSupplyPerHourGauge(config.wasteGaugeVisible)
  SupplyAnalyser:setSupplyPerHourGraph(config.wasteGraphVisible)
  SupplyAnalyser:setTarget(config.wasteGaugeTarget)
end

function saveGainAndWastConfigJson()
  saveCharacterFile('gainandwaste.json', {
    gainGaugeTarget = LootAnalyser:getTarget(),
    gainGaugeVisible = LootAnalyser:gaugeIsVisible(),
    gainGraphVisible = LootAnalyser:graphIsVisible(),
    wasteGaugeTarget = SupplyAnalyser:getTarget(),
    wasteGaugeVisible = SupplyAnalyser:gaugeIsVisible(),
    wasteGraphVisible = SupplyAnalyser:graphIsVisible(),
  })
end

function checkNumber(self, text)
  local number = tonumber(text)
  if (not number or number < 0) and #text > 1 then
    self:setText('0', false)
  end
end

function onLevelChange(localPlayer, value, percent)
  -- See game_skills/skills.lua onLevelChange: the callback passes the level percent raw
  -- (centipercent with GameLevelPercentU16, protocol >= 1520). Normalize it with
  -- getLevelPercent() or the analyser bar renders full.
  if not localPlayer then
    return
  end
  XPAnalyser:setupLevel(value, localPlayer:getLevelPercent())
end

function managerDropTracker(itemId, checked)
  DropTrackerAnalyser:managerDropItem(itemId, checked)
end

function isInDropTracker(itemId)
  return DropTrackerAnalyser:isInDropTracker(itemId)
end

function onPartyAnalyzer(startTime, leaderID, lootType, membersData, membersName)
  PartyHuntAnalyser:onPartyAnalyzer(startTime, leaderID, lootType, membersData, membersName)
end

function onPartyMembersChange(self, members)
  PartyHuntAnalyser.onPartyMembersChange(self, members)
end

-- Simplified party checking - no longer needed as PartyState handles everything
function checkPartyMembersChange()
  -- This function is now redundant as PartyState manages all party tracking
  -- Keeping it for compatibility but it does nothing
end

function onBossCooldown(cooldown)
  BossCooldown:setupCooldown(cooldown)
end


function onPlayerLoad()

end

function onPlayerUnload()

end

function moveAnalyser(panel, height, minimzed)
  analyserMiniWindow:setParent(panel)
  analyserMiniWindow:open()

  if minimzed then
    analyserMiniWindow:setHeight(height)
    analyserMiniWindow:minimize()
  else
    -- Hardcoded height
    if height < 237 then
      height = 237
    end

    analyserMiniWindow:maximize()
    analyserMiniWindow:setHeight(height)
  end

  return analyserMiniWindow
end

function moveChildAnalyser(type, panel, height, minimzed)
  local window = {
    ['bossCooldowns'] = 'bossButton',
    ['damageInputAnalyser'] = 'damageButton',
    ['lootTracker'] = 'dropButton',
    ['huntingSessionAnalyser'] = 'huntingButton',
    ['impactAnalyser'] = 'impactButton',
    ['lootAnalyser'] = 'lootButton',
    ['partyHuntAnalyser'] = 'partyButton',
    ['wasteAnalyser'] = 'supplyButton',
    ['xpAnalyser'] = 'xpButton'
  }

  local widget = openedWindows[window[type]]
  if widget then
    widget:setParent(panel)
    widget:open()

    if minimzed then
      widget:setHeight(height)
      widget:minimize()
    else
      widget:maximize()
      widget:setHeight(height)
    end

    if type == 'xpAnalyser' then
      XPAnalyser:checkAnchos()
    end

    -- check
    local buttonWidget = analyserMiniWindow:recursiveGetChildById(window[type])
    if buttonWidget then
      buttonWidget:setOn(true)
    end
  end

  return widget
end
