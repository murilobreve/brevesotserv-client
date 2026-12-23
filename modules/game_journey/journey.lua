-- Hunter's Journey (Jornada do Caçador): the first steps of a new player.
-- The server (data-otservbr-global/scripts/journey/journey.lua, extended
-- opcode 136) keeps three steps - go to a hunt with the Teleports list, go to
-- the task monster with "Go hunt", spin the Rarity Roulette - and pays a
-- reward when all three are done. This module shows them:
--   * a mini window on the left with the three steps and their buttons;
--   * the bar rows of the next step breathe gold, the Roulette row shows the
--     spins the player can pay (game_brevespanel);
--   * a card with the best hunt for the player's level over the map, on
--     login and when the player stands idle in a protection zone;
--   * a celebration when the first rarity item drops;
--   * a hint when the player walks up to the hunts teleport of a temple.
-- Each of them closes with its x. Closing the window turns the journey off
-- for the character (no glow, card or hint); the "?" of the bar, which
-- starts the tour, brings it back (reopen).

local OPCODE = 136
-- The journey left the game (the owner, 2026-12-23: "a primeira hora tambem
-- tira", and of its panel "tbm tira isso"): no window, no steps, no gold
-- rows, whatever the server answers (PANEL).
-- What is left is ONE card, for a character that never went hunting: the hunt
-- for its level and "Hunt now". It goes away for good with the first hunt or
-- its x.
local PANEL = false
local IDLE_SECONDS = 25 -- standing still in a protection zone, before the card
local CARD_COOLDOWN = 10 * 60 -- seconds between two idle cards
local PORTAL_RANGE = 2 -- sqm from the hunts teleport of a temple

-- The steps by the server's key. Their order comes with the state
-- (`order`, the server's Journey.config.steps); a server without it has the
-- three of before (OLD_ORDER). The owner, 2026-12-06 (Phase 1): step 3 was
-- "Spin your luck", a Roulette a newcomer has nothing to roll in; the server
-- puts "boss" (face the task's boss, the very next thing after the first
-- task) in its place. A key this client does not know is left out.
local STEP_DEFS = {
    hunt = { key = 'hunt', icon = '/game_brevespanel/images/rates', title = 'Go hunting' },
    task = { key = 'task', icon = '/game_brevespanel/images/tasks', title = 'Do your task' },
    roulette = { key = 'roulette', icon = '/game_brevespanel/images/bonus', title = 'Spin your luck' },
    boss = { key = 'boss', icon = '/game_brevespanel/images/bosses', title = 'Beat the boss' },
}
local OLD_ORDER = { 'hunt', 'task', 'roulette' }
local MAX_STEPS = 3 -- the window's step widgets (journey.otui)

-- The panel is for newcomers (2026-12-06): a character from this level on
-- does not get it, whatever is left of its steps (the audit saw it on a
-- level 260); nor one whose steps were all done before this login.
local SHOW_BELOW_LEVEL = 50

local STEPS = {} -- the steps shown, in order (stepsOf)

local GRADE_COLORS = {
    uncommon = '#63c08a', rare = '#4f8fe8', epic = '#af78ea', legendary = '#e2a443', mythic = '#e8e4ff',
    -- a unique item as the first rare find (its shader comes in info.shader)
    unique = '#ff6a2c',
}

local window, card, rareWindow
local journey -- the server's state (see the server file)
local taskState -- game_hunttasks' state: the daily task and the Trail
local cardDismissed = false -- the card's x: no idle card again this login
local cardShownAt = 0
local cardTask = false -- the card on the screen is the task's, not a hunt's
local lastMoveAt = 0
local portalHinted = false
local hintShown = false -- the portal hint is on the Teleports row
local checkEvent, raysEvent, firstStateEvent
local wentAt -- when the card's button was pressed: the teleport that follows closes it
local closeForGood -- the journey window's own close (below)

local function send(data)
    local protocol = g_game.getProtocolGame()
    if protocol then
        protocol:sendExtendedJSONOpcode(OPCODE, data)
    end
end

local function panel()
    return modules.game_brevespanel
end

-- the player closed the journey (per character)
local function hiddenKey()
    return 'journey_hidden_' .. (g_game.getCharacterName() or '')
end

local outgrown

local function isHidden()
    return g_settings.getBoolean(hiddenKey()) or outgrown()
end

-- the server's steps in its order (OLD_ORDER from a server of before)
local function stepsOf(data)
    local list = {}
    local order = type(data) == 'table' and type(data.order) == 'table' and data.order or OLD_ORDER
    for _, key in ipairs(order) do
        if STEP_DEFS[key] and #list < MAX_STEPS then
            list[#list + 1] = STEP_DEFS[key]
        end
    end
    return list
end

local function allDone()
    if not journey or not journey.steps or #STEPS == 0 then
        return false
    end
    for _, def in ipairs(STEPS) do
        if not journey.steps[def.key] then
            return false
        end
    end
    return true
end

-- the character has hunted already. A server with the journey off says every
-- step is done (for older clients): there the tasks tell, a kill or a later
-- step
function hunted()
    if not journey then
        return false
    end
    if not journey.off then
        return (journey.steps or {}).hunt and true or false
    end
    local trail, daily = taskState and taskState.trail, taskState and taskState.daily
    return trail ~= nil and ((trail.kills or 0) > 0 or (trail.index or 1) > 1)
        or daily ~= nil and ((daily.kills or 0) > 0 or (daily.monster ~= nil and not daily.done)) or false
end

-- done before this login, or a character past a newcomer's levels: no panel
local finishedAtLogin = false
function outgrown()
    local player = g_game.getLocalPlayer()
    return finishedAtLogin or (player and player:getLevel() >= SHOW_BELOW_LEVEL) or false
end

-- ---------------------------------------------------------------- the bar

-- the next step's rows breathe gold; the Roulette shows its spins
local function updateBar()
    local bar = panel()
    if not bar or not bar.setFeatureHighlight or not journey then
        return
    end
    -- a closed journey asks for nothing
    local hidden = not PANEL or isHidden()
    local steps = journey.steps or {}
    bar.setFeatureHighlight('rates', not hidden and not steps.hunt)
    bar.setFeatureHighlight('tasks', not hidden and not steps.task)
    bar.setFeatureHighlight('trail', not hidden and not steps.task)
    local spins = journey.spins or {}
    local count = tonumber(spins.count) or 0
    local roulette = false
    for _, def in ipairs(STEPS) do
        roulette = roulette or def.key == 'roulette'
    end
    bar.setFeatureHighlight('bonus', not hidden and roulette and spins.worn and count > 0 and not steps.roulette or false)
    local flag, short
    if hidden then
        flag = nil
    elseif spins.worn and count == 1 then
        flag, short = tr('1 SPIN'), '1'
    elseif spins.worn and count > 1 then
        short = count > 99 and '99+' or tostring(count)
        flag = tr('%s SPINS', short)
    end
    bar.setFeatureFlag('bonus', flag, '#d8483e', short)
end

-- ---------------------------------------------------------------- the window

local function taskOf()
    local state = taskState
    if not state then
        return nil
    end
    local daily = state.daily
    if daily and daily.monster and not daily.done and state.teleportDaily then
        return { which = 'daily', name = daily.monster, outfit = daily.outfit, kills = daily.kills or 0, need = daily.need or 0 }
    end
    local trail = state.trail
    local step = trail and not trail.finished and trail.steps and trail.steps[trail.index]
    if step then
        return { which = state.teleportTrail and 'trail' or nil, name = step.name, outfit = step.outfit, kills = trail.kills or 0, need = step.need or 0 }
    end
    return nil
end

local function stepHeight(step)
    local height = 6 + 18 + 6
    if step.text:isVisible() then
        height = height + 4 + step.text:getHeight()
    end
    if step.bar:isVisible() then
        height = height + 4 + 6
    end
    if step.action:isVisible() then
        height = height + 6 + step.action:getHeight()
    end
    return height
end

-- each step: its title, a short line only when it says something (the task's
-- kills) and the button that does it
local function fillStep(widget, index, done, active)
    local def = STEPS[index]
    widget:setOn(active)
    widget:setOpacity(done and 0.7 or 1)
    widget.icon:setImageSource(def.icon)
    widget.title:setText(tr(def.title))
    widget.title:setColor(done and '#c0c0c0' or '#ffd682')
    widget.mark:setImageSource(done and '/game_journey/images/step_done' or (active and '/game_journey/images/step_active' or '/game_journey/images/step_next'))
    widget.number:setText(done and '' or tostring(index))
    widget.number:setColor(active and '#363636' or '#dfdfdf')
    widget.bar:hide()
    local text, button, onClick
    if def.key == 'hunt' then
        button = tr('TELEPORTS')
        onClick = function()
            if panel() then
                panel().open('rates')
            end
        end
    elseif def.key == 'boss' then
        -- the task's boss waits in the Tasks window's first page, its block
        -- with "Enfrentar chefe" (where the boss tracker's click goes too)
        button = tr('FACE')
        onClick = function()
            local tasks = modules.game_hunttasks
            if tasks and tasks.openSection then
                tasks.openSection('tasks')
            elseif panel() then
                panel().open('tasks')
            end
        end
    elseif def.key == 'task' then
        local task = taskOf()
        if task and not done then
            text = string.format('%s  %d/%d', task.name, task.kills, task.need)
            if task.need > 0 then
                widget.bar:show()
                local width = math.floor(widget.bar:getWidth() * math.min(1, task.kills / task.need))
                widget.bar.fill:setWidth(math.max(0, width))
            end
        end
        button = tr('GO HUNT')
        onClick = function()
            local t = taskOf()
            if t and t.which and modules.game_hunttasks and modules.game_hunttasks.teleport then
                modules.game_hunttasks.teleport(t.which)
            elseif panel() then
                panel().open('tasks')
            end
        end
    else
        button = tr('SPIN')
        onClick = function()
            if modules.game_raritybonus and modules.game_raritybonus.request then
                modules.game_raritybonus.request()
            end
        end
    end
    widget.text:setText(text or '')
    widget.text:setVisible(text ~= nil)
    widget.action:setText(button)
    widget.action.onClick = onClick
    widget.action:setEnabled(true)
    -- a done step needs no button
    widget.action:setVisible(not done)
end

local REWARD_HEIGHT = 30 -- two lines of verdana-11px-rounded

local layoutPending = false

local function layoutWindow()
    if not window or layoutPending then
        return
    end
    layoutPending = true
    local contents = window.contentsPanel
    -- the text wraps to the width it has: measured once it is laid out
    scheduleEvent(function()
        layoutPending = false
        if not window or window:isDestroyed() then
            return
        end
        local total = 0
        local count = 0
        for _, child in ipairs(contents:getChildren()) do
            if child:isVisible() then
                if child:getId():match('^step') then
                    child:setHeight(stepHeight(child))
                end
                local height = child:getHeight()
                -- the reward wraps to a second line in a narrow column
                -- ('+ 50 Hunt Points') and may not have wrapped yet: room
                -- for two lines, so the end is never cut
                if child:getId() == 'reward' then
                    height = math.max(height, REWARD_HEIGHT)
                end
                total = total + height + child:getMarginTop() + child:getMarginBottom()
                count = count + 1
            end
        end
        total = total + math.max(0, count - 1) * 5 + contents:getPaddingTop() + contents:getPaddingBottom() + 2
        window:setContentMinimumHeight(math.min(total, 200))
        window:setContentHeight(total)
    end, 20)
end

local function fillWindow()
    if not window or not journey then
        return
    end
    local contents = window.contentsPanel
    window.miniwindowTitle:setText(tr("Hunter's Journey"))
    local steps = journey.steps or {}
    local reward = journey.reward or {}
    local doneCount = 0
    local active
    for index, def in ipairs(STEPS) do
        if steps[def.key] then
            doneCount = doneCount + 1
        elseif not active then
            active = index
        end
    end
    local finished = doneCount == #STEPS
    contents.subtitle:setText(tr('Journey complete!'))
    contents.subtitle:setVisible(finished)
    for index = 1, MAX_STEPS do
        local widget = contents['step' .. index]
        widget:setVisible(STEPS[index] ~= nil)
        if STEPS[index] then
            fillStep(widget, index, steps[STEPS[index].key], index == active)
        end
    end
    -- the server says when the reward waits for a level (pendingLevel) and
    -- pays it once per account: another character took it when it comes
    -- marked rewarded with nothing in it
    local rarityXp, huntPoints = reward.rarityXp or 0, reward.huntPoints or 0
    local rewardText
    if journey.pendingLevel then
        rewardText = tr('Reward at level %d: %d Rarity XP + %d Hunt Points', tonumber(journey.pendingLevel) or 0, rarityXp, huntPoints)
    elseif journey.rewarded and rarityXp == 0 and huntPoints == 0 then
        rewardText = tr('Reward already paid on this account')
    elseif finished then
        rewardText = tr('You got: %d Rarity XP + %d Hunt Points', rarityXp, huntPoints)
    else
        rewardText = tr('Reward: %d Rarity XP + %d Hunt Points', rarityXp, huntPoints)
    end
    contents.reward:setText(rewardText)
    contents.doneButton:setVisible(finished)
    contents.doneButton:setText(tr('Close'))
    contents.doneButton.onClick = function()
        closeForGood()
    end
    layoutWindow()
end

local function ensureWindow()
    if window then
        return window
    end
    local interface = modules.game_interface
    if not interface then
        return nil
    end
    local left = interface.getLeftPanel and interface.getLeftPanel()
    local parent = (left and left:isVisible() and left:getWidth() > 0) and left or nil
    window = g_ui.createWidget('JourneyWindow', parent or interface.getRightPanel())
    if not parent and interface.findContentPanelAvailable then
        local found = interface.findContentPanelAvailable(window, 200)
        if found and found ~= window:getParent() then
            window:setParent(found)
        end
    end
    window:setup()
    -- only minimize and close: the title needs the room
    for _, id in ipairs({ 'toggleFilterButton', 'contextMenuButton', 'newWindowButton', 'lockButton' }) do
        local button = window:recursiveGetChildById(id)
        if button then
            button:setVisible(false)
        end
    end
    local closeButton = window:recursiveGetChildById('closeButton')
    if closeButton then
        closeButton.onClick = function()
            closeForGood()
            return true
        end
    end
    -- the journey goes first in its column
    local column = window:getParent()
    if column and column.moveChildToIndex then
        column:moveChildToIndex(window, 1)
    end
    return window
end

local function showWindow()
    if not PANEL or isHidden() or not ensureWindow() then
        return
    end
    window:open(true)
    fillWindow()
end

-- the window's x (or Close once complete): the journey is off for good. Not
-- every close() (the interface also closes a window it moves to another
-- column), so the button says it
function closeForGood()
    g_settings.set(hiddenKey(), true)
    g_settings.save()
    updateBar()
    if window then
        window:close()
    end
end

-- ---------------------------------------------------------------- the hunt card

local function hideCard()
    if card then
        card:destroy()
        card = nil
    end
end

local function outfitOf(raw)
    raw = raw or {}
    return {
        type = raw.lookType or 0, head = raw.lookHead or 0, body = raw.lookBody or 0,
        legs = raw.lookLegs or 0, feet = raw.lookFeet or 0, addons = raw.lookAddons or 0,
    }
end

local function showCard(hunt)
    hideCard()
    local interface = modules.game_interface
    local root = interface and interface.getRootPanel and interface.getRootPanel()
    if not hunt or not root or not g_game.isOnline() then
        return
    end
    -- the tour comes first
    if modules.game_tutorial and modules.game_tutorial.isRunning and modules.game_tutorial.isRunning() then
        return
    end
    card = g_ui.createWidget('JourneyHuntCard', root)
    card:addAnchor(AnchorLeft, 'gameMapPanel', AnchorLeft)
    card:addAnchor(AnchorBottom, 'gameMapPanel', AnchorBottom)
    -- over the bar, which it would cover
    local bar = panel() and panel().roomOverMap and panel().roomOverMap() or 0
    card:setMarginLeft(8)
    card:setMarginBottom(bar + 8)
    -- the task running is the first hunt: the task card on screen and this one
    -- never point at two monsters. Without a task, the hunt for the level
    local task = taskOf()
    if task and not task.which then
        task = nil
    end
    cardTask = task ~= nil
    if task then
        local o = task.outfit or {}
        card.title:setText(tr('Your first task: %s', task.name))
        card.rates:setText(tr('Kill %d. The teleport is free.\nClick the monster to attack.', task.need))
        card.creature:setOutfit({ type = o[1] or 0, head = o[2] or 0, body = o[3] or 0, legs = o[4] or 0, feet = o[5] or 0, addons = o[6] or 0 })
    else
        card.title:setText(tr('%s, for your level', hunt.name))
        local rates = tr('XP x%.1f    Loot x%.1f', tonumber(hunt.xp) or 1, tonumber(hunt.loot) or 1)
        local locale = modules.client_locales.getCurrentLocale()
        card.rates:setText(locale and locale.name == 'pt' and rates:gsub('(%d)%.(%d)', '%1,%2') or rates)
        card.creature:setOutfit(outfitOf(hunt.outfit))
    end
    card.goButton:setText(tr('Hunt now'))
    card.goButton.onClick = function()
        wentAt = os.time()
        if task and modules.game_hunttasks and modules.game_hunttasks.teleport then
            modules.game_hunttasks.teleport(task.which)
            return
        end
        local board = modules.game_huntboard
        if board and board.teleportToHunt then
            local wait = board.teleportToHunt(hunt.name)
            if wait > 0 then
                modules.game_textmessage.displayFailureMessage(tr('The hunt teleport is back in %d seconds.', wait))
            end
        end
    end
    card.allButton:setText(tr('Other hunts'))
    card.allButton.onClick = function()
        if panel() then
            panel().open('rates')
        end
    end
    card.closeButton.onClick = function()
        cardDismissed = true
        closeForGood()
        hideCard()
    end
    card:raise()
    cardShownAt = os.time()
    -- the card says it better than the board's callout
    if panel() and panel().hidePoint then
        panel().hidePoint('rates')
    end
end

-- ---------------------------------------------------------------- first rare

local function hideRare()
    if raysEvent then
        removeEvent(raysEvent)
        raysEvent = nil
    end
    if rareWindow then
        rareWindow:destroy()
        rareWindow = nil
    end
end

local function showRare(data)
    hideRare()
    local interface = modules.game_interface
    local root = interface and interface.getRootPanel and interface.getRootPanel()
    local info = data.item or {}
    if not root then
        return
    end
    local color = GRADE_COLORS[info.grade] or '#e2a443'
    rareWindow = g_ui.createWidget('JourneyRareWindow', root)
    rareWindow:addAnchor(AnchorHorizontalCenter, 'gameMapPanel', AnchorHorizontalCenter)
    rareWindow:addAnchor(AnchorVerticalCenter, 'gameMapPanel', AnchorVerticalCenter)
    rareWindow.rays:setImageColor(color)
    rareWindow.frame:setBorderColor(color)
    local item = Item.create(tonumber(info.id) or 0, 1)
    if info.shader and info.shader ~= '' then
        item:setShader(info.shader)
    end
    rareWindow.frame.item:setItem(item)
    local box = rareWindow.box
    box.title:setText(tr('RARE ITEM!'))
    -- the name already says the grade; its colour too
    box.name:setText((info.name or ''):gsub('(%a)([%w\']*)', function(a, b) return a:upper() .. b end))
    box.name:setColor(color)
    -- (the Roulette it introduced left on 2026-12-23)
    box.text:setText(tr('Its bonuses count while you wear it.'))
    box.spinButton:setText(tr('My bonuses'))
    box.spinButton.onClick = function()
        hideRare()
        if modules.game_raritybonus and modules.game_raritybonus.openPage then
            modules.game_raritybonus.openPage('totals')
        end
    end
    box.laterButton:setText(tr('Later'))
    box.laterButton.onClick = hideRare
    box.closeButton.onClick = hideRare
    rareWindow:raise()
    rareWindow:focus()
    -- the rays breathe
    local started = g_clock.millis()
    local function tick()
        raysEvent = nil
        if not rareWindow or rareWindow:isDestroyed() then
            return
        end
        local t = (g_clock.millis() - started) / 1400
        rareWindow.rays:setOpacity(0.55 + 0.45 * (0.5 + 0.5 * math.sin(t * math.pi * 2)))
        raysEvent = scheduleEvent(tick, 40)
    end
    tick()
end

-- ---------------------------------------------------------------- triggers

-- the hunts teleport of a temple: its name says hunts (or Teleportes, the
-- one into the teleport building with the hunts room)
local function nearHuntsPortal(pos)
    local labels = modules.game_tplabels and modules.game_tplabels.getLabels and modules.game_tplabels.getLabels()
    for _, label in ipairs(labels or {}) do
        local p = label.pos
        if p and p.z == pos.z and math.abs(p.x - pos.x) <= PORTAL_RANGE and math.abs(p.y - pos.y) <= PORTAL_RANGE
            and (tostring(label.text or ''):lower():find('hunt', 1, true) or tostring(label.text or ''):lower():find('teleport', 1, true)) then
            return true
        end
    end
    return false
end

local function onPositionChange(creature, newPos, oldPos)
    if not creature:isLocalPlayer() then
        return
    end
    -- (any far teleport: he went to a hunt of his own choice, and the card
    -- followed him there still pointing at the Troll)
    if card and newPos and oldPos
        and math.max(math.abs(newPos.x - oldPos.x), math.abs(newPos.y - oldPos.y)) > 10 then
        closeForGood()
        hideCard()
    end
    lastMoveAt = os.time()
    -- the card already says it
    if portalHinted or card or isHidden() or not journey or hunted() or not newPos then
        return
    end
    if nearHuntsPortal(newPos) and panel() and panel().point then
        portalHinted = true
        hintShown = true
        panel().point('rates', tr('SHORTCUT'), tr('Any hunt from here, no walking.'), nil, function()
            hintShown = false
        end)
    end
end

-- every few seconds: a player standing still in a protection zone, journey
-- not done, gets the card again (not too often)
local function check()
    checkEvent = scheduleEvent(check, 5000)
    local player = g_game.getLocalPlayer()
    if not player or not journey or hunted() or card or rareWindow or cardDismissed or isHidden() then
        return
    end
    if os.time() - lastMoveAt < IDLE_SECONDS or os.time() - cardShownAt < CARD_COOLDOWN then
        return
    end
    if player:hasState(PlayerStates.Pz) then
        send({ action = 'card' })
        cardShownAt = os.time()
    end
end

-- ---------------------------------------------------------------- server

local handlers = {}

function handlers.state(data)
    local first = journey == nil
    journey = data
    STEPS = stepsOf(data)
    if first then
        finishedAtLogin = not data.off and allDone()
    end
    updateBar()
    if hintShown and hunted() and panel() and panel().hidePoint then
        hintShown = false
        panel().hidePoint('rates')
    end
    showWindow()
    if window and window:isVisible() then
        fillWindow()
    end
    -- the card of the first hunt: until it is done, or its x
    if hunted() then
        hideCard()
    elseif first and data.hunt and not isHidden() then
        firstStateEvent = scheduleEvent(function()
            firstStateEvent = nil
            if journey and not hunted() then
                showCard(journey.hunt)
            end
        end, 1200)
    end
end

function handlers.card(data)
    if data.hunt then
        showCard(data.hunt)
    end
end

-- The window refilled once a packet: the server sends `spins` after every
-- Rarity XP change (a rare kill) and the tasks tell every kill, with this
-- window open during a new player's hunt. Now at most once every FILL_EVERY.
local FILL_EVERY = 100
local fillPending = false

local function fillSoon()
    if fillPending then
        return
    end
    fillPending = true
    scheduleEvent(function()
        fillPending = false
        if window and not window:isDestroyed() and window:isVisible() and journey then
            fillWindow()
        end
    end, FILL_EVERY)
end

function handlers.spins(data)
    if not journey then
        return
    end
    journey.spins = data.spins or {}
    updateBar()
    if window and window:isVisible() then
        fillSoon()
    end
end

function handlers.firstRare(data)
    showRare(data)
end

-- ---------------------------------------------------------------- introductions

-- Phase 4 of the interface (2026-12-07): the server (scripts/mythos/intro.lua)
-- tells once, at its moment, that a system can be used now: a chest won, the
-- Hunt Points that buy something, the first task boss and its deadline, the
-- first lever boss open. ONE notice in the bar's corner (no window, no chat
-- line, no tour: the owner, 2026-12-07, "a interface tem que ser tão boa que
-- não precise de tour"), its button opens the place, and the door that holds
-- it breathes gold for a while. The server spaces them (5 minutes, never in a
-- fight) and remembers them; this side only shows.
local INTRO_LIGHT_MS = 30000
-- ids of the bar whose gold light the journey itself keeps (updateBar)
local JOURNEY_LIGHTS = { rates = true, tasks = true, trail = true, bonus = true }

-- the fonts draw one glyph per byte: the server's JSON is UTF-8
local function latin1(text)
    return (tostring(text or ''):gsub('[\194\195][\128-\191]', function(pair)
        local a, b = pair:byte(1, 2)
        return string.char((a - 194) * 64 + b)
    end))
end

local function english()
    local locales = modules.client_locales
    local locale = locales and locales.getCurrentLocale and locales.getCurrentLocale()
    return locale ~= nil and locale.name ~= 'pt'
end

-- the button: the window of the bar's feature `open`, on `page` when it has
-- pages (the Mythos window's Baús, the Tasks window's sections)
local function openIntro(data)
    local open, page = data.open, data.page
    local mythos = modules.game_mythos
    if open == 'mythos' and mythos and mythos.show then
        if page and mythos.openPage then
            mythos.openPage(page)
        end
        mythos.show()
        return
    end
    local tasks = modules.game_hunttasks
    if (open == 'tasks' or open == 'taskshop') and tasks then
        local section = page or 'tasks'
        if tasks.showSection then
            tasks.showSection(section)
            return
        elseif tasks.openSection then
            tasks.openSection(section)
            return
        end
    end
    if panel() and open then
        panel().open(open)
    end
end

local introLightEvent

-- the notice's picture of an introduction, by its key (the server sends
-- none): the Hunt Points' gold token, the Bosses' demon trophy
local INTRO_PICTURES = { loja = 22721, bosses = 7393 }

function handlers.intro(data)
    local bar = panel()
    if not bar or not bar.notify then
        return
    end
    local en = english()
    local title = latin1(en and data.titleEn or data.title)
    local text = latin1(en and data.textEn or data.text)
    local button = latin1(en and data.buttonEn or data.button)
    bar.notify('intro', title .. '\n' .. text, button ~= '' and button or tr('Open'), function()
        openIntro(data)
    end, INTRO_PICTURES[data.key])
    -- the door that holds it: its gold light, for a while (not the rows the
    -- journey lights itself)
    local light = data.open
    if light and not JOURNEY_LIGHTS[light] and bar.setFeatureHighlight then
        bar.setFeatureHighlight(light, true)
        if introLightEvent then
            removeEvent(introLightEvent)
        end
        introLightEvent = scheduleEvent(function()
            introLightEvent = nil
            if panel() and panel().setFeatureHighlight then
                panel().setFeatureHighlight(light, false)
            end
        end, INTRO_LIGHT_MS)
    end
end

-- LOCAL QA ONLY (the browser test's --eval; no window calls it): the exact
-- messages scripts/mythos/intro.lua sends, through the same handler.
--   modules.game_journey.demoIntro('baus' | 'loja' | 'taskboss' | 'bosses')
local DEMO_INTROS = {
    taskboss = { key = 'taskboss', title = 'Chefe da task', titleEn = 'Task boss',
        text = 'Ele espera 24 h (ou até a próxima task acabar) e dá 3 tentativas.',
        textEn = 'It waits 24 h (or until your next task ends) and gives 3 tries.',
        button = 'Ver chefe', buttonEn = 'See boss', open = 'tasks', page = 'tasks' },
    baus = { key = 'baus', title = 'Você ganhou um Baú de Madeira', titleEn = 'You won a Wooden Chest',
        text = 'Ele espera na página Baús. Abra numa área protegida: fora dela pode vir um Mímico.',
        textEn = 'It waits on the Chests page. Open it in a protection zone: outside, a Mimic may come.',
        button = 'Abrir', buttonEn = 'Open', open = 'mythos', page = 'chests' },
    loja = { key = 'loja', title = 'Loja de Hunt Points', titleEn = 'Hunt Points Shop',
        text = 'Seus Hunt Points já compram algo: baús, poções de XP e mais.',
        textEn = 'Your Hunt Points can buy something now: chests, XP potions and more.',
        button = 'Ver loja', buttonEn = 'See shop', open = 'taskshop', page = 'shop' },
    bosses = { key = 'bosses', title = 'O primeiro boss abriu', titleEn = 'Your first boss is open',
        text = 'A janela Bosses leva você e o seu time até a sala da alavanca de cada boss.',
        textEn = "The Bosses window takes you and your team to each boss's lever room.",
        button = 'Ver bosses', buttonEn = 'See bosses', open = 'bosses' },
}

function demoIntro(key)
    local data = DEMO_INTROS[key]
    if not data then
        return 'unknown'
    end
    data.action = 'intro'
    handlers.intro(data)
    return 'ok'
end

-- the button of the notice on screen, as a click (QA)
function demoIntroClick()
    local root = modules.game_interface and modules.game_interface.getRootPanel()
    for _, child in ipairs(root and root:getChildren() or {}) do
        if child:getStyleName() == 'BrevesNotice' and child.openButton then
            child.openButton.onClick()
            return 'clicked'
        end
    end
    return 'none'
end

local function onOpcode(protocol, opcode, data)
    if type(data) ~= 'table' then
        return
    end
    local handler = handlers[data.action]
    if handler then
        handler(data)
    end
end

-- game_hunttasks tells the task and its kills
function onTaskState(state)
    taskState = state
    if card and hunted() then
        hideCard()
    elseif card and not cardTask and journey and journey.hunt then
        -- the card came before the task: two monsters on the screen at once
        local task = taskOf()
        if task and task.which then
            showCard(journey.hunt)
        end
    end
    if window and window:isVisible() and journey then
        fillSoon()
    end
end

-- whether the player wears a rare item (the server's `spins`); nil before
-- the journey's state came (game_raritybonus asks before a Rarity XP notice)
function wearsRare()
    if not journey or type(journey.spins) ~= 'table' then
        return nil
    end
    return journey.spins.worn and true or false
end

-- the hunt card is on screen (game_huntboard holds its NEW RATES callout)
function isShowingCard()
    return card ~= nil
end

-- the tour points at the journey window
function getWindow()
    return window
end

-- the "?" of the bar: the journey again, for a player who closed it
function reopen()
    g_settings.set(hiddenKey(), false)
    if journey then
        showWindow()
        updateBar()
    end
end

-- called by the tour when it ends: the card it held back
function onTourEnd()
    if journey and journey.hunt and not card and not hunted() then
        showCard(journey.hunt)
    end
end

local function onGameStart()
    journey = nil
    finishedAtLogin = false
    cardDismissed = false
    portalHinted = false
    cardShownAt = os.time()
    lastMoveAt = os.time()
    if modules.game_hunttasks and modules.game_hunttasks.getState then
        taskState = modules.game_hunttasks.getState()
    end
    -- each client at its own moment (g_game.spreadDelay), a little sooner
    -- than the other windows: the server reads only memory for it, and a
    -- new player's guide waits for it
    scheduleEvent(function()
        if g_game.isOnline() then
            -- (`intro = 1`: this client shows the server's introductions,
            -- handlers.intro; a server without them ignores the field)
            send({ action = 'state', intro = 1 })
        end
    end, g_game.spreadDelay and g_game.spreadDelay(1500, 4000) or 800)
    if not checkEvent then
        checkEvent = scheduleEvent(check, 5000)
    end
end

local function onGameEnd()
    if checkEvent then
        removeEvent(checkEvent)
        checkEvent = nil
    end
    if firstStateEvent then
        removeEvent(firstStateEvent)
        firstStateEvent = nil
    end
    hideCard()
    hideRare()
    if window then
        window:destroy()
        window = nil
    end
    journey = nil
end

function init()
    g_ui.importStyle('journey')
    ProtocolGame.registerExtendedJSONOpcode(OPCODE, onOpcode)
    connect(LocalPlayer, { onPositionChange = onPositionChange })
    connect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
    if g_game.isOnline() then
        onGameStart()
    end
end

function terminate()
    disconnect(LocalPlayer, { onPositionChange = onPositionChange })
    disconnect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
    pcall(ProtocolGame.unregisterExtendedJSONOpcode, OPCODE)
    onGameEnd()
end
