-- Mythos bar: the server's own systems (tasks, hunt rates, leaderboard,
-- rarity market, heal bot) in a bar under the game screen, just above the
-- spell bar: four framed sections side by side, Tasks, Hunts, Rarity and
-- Tools, and the VIP button after them. It cannot be closed; it sits right
-- under the map, which is made that much shorter, so it covers no tile.
-- The news window lists the systems on the first login after an update.
--
-- The feature modules register their row with addFeature() and get back the
-- button, which they use like the old toolbar button (setOn, setTooltip).
-- point() puts a callout over a row (NEW RATES over Teleports).
--
-- Not every feature has a row (2026-11-19): Bosses and Quests open from the
-- Teleports row's window, which has the three of them as tabs in its title
-- bar (attachHub), the Auto Loot opens from the Heal Bot's Loot page, and
-- the Daily Task is a tab of the Trail row's window.
-- Their modules still call addFeature and setFeatureState as before.

local NEWS_VERSION = 15

-- rows are shown in this order, whatever order the modules load in
local FEATURES = {
    { id = 'vip', group = 'vip', label = 'Mythos VIP', icon = 'vip',
      news = 'Mythos VIP: +10%% experience, loot and training, the Fusca, Uno and Gol mounts and more. The row shows your days left and opens the Store.' },
    -- TODAY: the day's contract and everything that is open right now
    -- (game_mythos; the owner, 2026-11-29: the bar in three doors, "Caçar,
    -- Desafiar, Evoluir", and one button for what to do now)
    { id = 'mythos', group = 'today', label = 'Contract', short = 'Contract', icon = 'trail', primary = true,
      tip = 'The contract of the day, the weekly vault, the season and what is open right now.',
      news = 'Today: three goals a day, one of each door, open the chest of the day. The contracts of a week open the vault, the season has a prize for every level, and the divisions rank your best hour of hunting.' },
    -- HUNT
    { id = 'rates', group = 'hunt', label = 'Hunts', icon = 'teleport', primary = true,
      tip = 'Hunts, bosses and quests, each with a free TP.',
      news = 'Every hunt in one list: the XP and loot rate of each monster, which change every 2 hours, and a TP to its hunt every 30 seconds.' },
    { id = 'trail', group = 'hunt', label = 'Linked Tasks', short = 'Linked', icon = 'tasks',
      tip = 'Go hunt: free teleport to the monster.',
      news = 'The hunt monsters in order, from the weakest to the strongest, with a bonus every 5 steps.' },
    -- (ids of the names they had: the daily task and the Hunter's Trail)
    { id = 'tasks', group = 'hunt', label = 'Free Task', short = 'Task', icon = 'tasks', inside = 'trail',
      tip = 'Go hunt: free teleport to the monster.',
      news = 'A monster you pick, in three steps: Normal, Heroico (within a time, more Hunt Points) and Mythos (a shorter time and no death). A task done gives the seal of its monster: more damage against it for good.' },
    -- CHALLENGE
    { id = 'bosses', group = 'dare', label = 'Bosses', icon = 'bosses',
      news = 'The bosses of the official quests, each in its own lever room: pick one, go there with your team and pull the lever. A win tells your time, your record and the record of the week.' },
    { id = 'quests', group = 'dare', label = 'Quests', icon = 'quests', inside = 'bosses',
      tip = 'The quests of the map and their harder versions.',
      news = 'The quests of the teleport room, each with what it gives and a teleport to its start, and the harder versions of the Pits of Inferno and the Inquisition (Infernal and Abissal).' },
    -- (the id is still the War Room's, which this row first was: the owner,
    -- 2026-11-29, "em vez de War Room, colocar os eventos, e aí dentro os
    -- Bombermans, o tudo". It opens game_minigame's Eventos window.)
    { id = 'warroom', group = 'dare', label = 'Eventos', short = 'Eventos', icon = 'war',
      tip = 'One event opens every hour: the War Room, the Bomb Arena and football.',
      news = 'Events: one opens every hour, in turn. The War Room (everyone with the same level and items), the Bomb Arena and football, each with a prize in gold.' },
    { id = 'board', group = 'dare', label = 'Leaderboard', short = 'Ranking', icon = 'board',
      news = 'Who kills the most monsters and who makes the most XP in the hour, the day and the month. The top hunters win Mythos Coins.' },
    -- EVOLVE: where what was earned is spent
    { id = 'bonus', group = 'grow', label = 'Roulette', icon = 'bonus',
      tip = 'New bonuses for your rare items.',
      news = 'Every bonus of the rarity items you wear, the total of each one and the item it comes from.' },
    { id = 'rarity', group = 'grow', label = 'Rarity Market', short = 'Market', icon = 'market',
      news = 'Buy and sell the rarity items that drop from monsters, paid with the gold in your bank.' },
    { id = 'maestria', group = 'grow', label = 'Maestria', short = 'Maestria', icon = 'rarity',
      tip = 'Permanent bonuses bought with gold.',
      news = 'Maestria: four tracks of ten ranks bought with gold. Each rank is +1%% for good: loot, experience, rare monsters and a cheaper Roulette.' },
    { id = 'ascensao', group = 'grow', label = 'Ascens\227o', short = 'Ascens\227o', icon = 'ascensao',
      news = 'Ascens\227o: from level 50 you earn 1 point every 10 levels for three paths of your vocation. The first circle of each path teaches one of the new aimed spells, and every circle makes it stronger, up to level 1500.' },
    { id = 'taskshop', group = 'grow', label = 'Shop', icon = 'taskshop',
      news = 'Hunt Points buy XP potions, rarity scrolls, Rarity XP, Mythos Coins, the Bag of Mythical and more. Bosses, the War Room and the contract of the day pay Hunt Points too.' },
    -- TOOLS: settings, not places to go (the first rows to shrink to an icon)
    { id = 'healbot', group = 'tools', label = 'Heal Bot', short = 'Bot', icon = 'healbot',
      news = 'Heals you with spells and potions, heals your friends and keeps your buffs up. You choose the rules.' },
    { id = 'loot', group = 'tools', label = 'Auto Loot', short = 'Loot', icon = 'loot', inside = 'healbot',
      news = 'Choose what the auto loot picks up without opening a corpse: your recent drops and a search by name, each with a Take box.' },
    { id = 'messages', group = 'tools', label = 'Interface', icon = 'messages',
      news = 'Interface settings, such as where the look, loot and warning messages show on the game screen.' },
    { id = 'wiki', group = 'tools', label = 'Wiki', icon = 'wiki',
      news = 'Rare monsters, rarity items and every bonus explained, with the real numbers from the server.' },
    -- only when the game runs in a browser
    { id = 'fullscreen', group = 'tools', label = 'Fullscreen', short = 'Tela', icon = 'fullscreen', browserOnly = true,
      news = 'Plays in full screen (also F11 or Ctrl+Shift+F). In full screen the browser leaves the game keys alone: Ctrl+N, Ctrl+W, Esc and the others reach the game.' },
}

-- the sections, left to right: today, then the three doors (hunt, challenge,
-- evolve) and the tools; the VIP row sits after them on its own
local SECTORS = {
    { id = 'today', label = 'Today', icon = 'trail' },
    { id = 'hunt', label = 'Hunt', icon = 'rates' },
    { id = 'dare', label = 'Dare', icon = 'bosses' },
    { id = 'grow', label = 'Evolve', icon = 'rarity' },
    { id = 'tools', label = 'Tools', icon = 'healbot' },
}

local panel, newsWindow
local buttons = {}
local callbacks = {}
local states = {}
local toggles = {}
local labels = {} -- per-row text that replaces the feature name
local labelColors = {} -- row id -> the color of its text (labels)
local actions = {} -- row id -> { text, tooltip, enabled, callback }: a small button on the row
local flags = {} -- row id -> { text, color, short }: a pill in the header of the row's section
local placeFlagsLater -- set where the pills are placed, further down
local highlights = {} -- row id -> true: the row's gold light breathes
local sectors = {} -- section id -> section widget
local vipHolder -- the VIP button's box in the bar
local stash -- holds, out of sight, the buttons of the features with no row (inside)
local hubs = {} -- window -> { current, tabs, strip, shown }: the Hunts, Bosses and Quests pages (attachHub)
local refreshHubs

local BUTTON_SPACING = 2 -- between the buttons of a section (otui)
local SECTOR_SPACING = 4 -- between the sections (otui)
local SECTOR_PADDING = 8 -- the buttons' margins, left and right
local TITLE_ROOM = 18 + 16 + 6 + 22 -- header art end, icon, gap, the other end
local ICON_ONLY = 24 -- a button's width with its icon alone
local VIP_MIN_WIDTH = 64 -- the gold VIP button with a short text
local VIP_ICON_ONLY = 52 -- the gold VIP button with its crown alone
-- how much the buttons show: their names, short names, the icon with its
-- state (ON / OFF, points, minutes), the icon alone
local FULL, SHORT, STATES, ICONS = 0, 1, 2, 3
local density = FULL
-- when the bar is short of room the rows give up their names one at a time,
-- the least needed first and the task rows last (resize); each one keeps its
-- icon and its state (ON / OFF, points, minutes), its name in the tooltip
local COLLAPSE_ORDER = { 'fullscreen', 'wiki', 'messages', 'healbot', 'loot', 'board', 'taskshop', 'ascensao', 'rarity', 'maestria', 'quests', 'warroom', 'bonus', 'bosses', 'rates', 'trail', 'tasks', 'mythos' }
local levels = {} -- row id -> its own density in this layout (else `density`)
local tiny = false -- the sections show their icon without their title
local vipHidden = false -- the VIP button left out: the last step (resize)
local TOGGLE_WIDTH = 28 -- a switch's badge, as wide for ON as for OFF
-- the widest each row's badge and quick action have been since login: what
-- changes by itself (the teleport countdown, points, minutes) never makes
-- the bar jump. The name is measured as it is, so a row gets narrow again
-- when its text does (another monster on the task row)
local widest = {}
-- the task rows in short ("Lost Th. 0/65", "Hunt"): the first thing the
-- bar gives up when it is short of room (resize)
local compact = false
local shortLabels = {} -- row id -> its label in short (setFeatureLabel)

local styleButton
local iconRoom -- the spaces that leave an action's icon its room (styleButton)
local placeCallout, closeCallout -- the callout over a row (point)

-- the rows that work on a war character (addFeature); the Heal Bot and its
-- loot are not among them: everyone plays there without the bot
local WAR_ROWS = { warroom = true, ascensao = true, messages = true, fullscreen = true }

local function featureOf(id)
    for index, feature in ipairs(FEATURES) do
        if feature.id == id then
            return feature, index
        end
    end
end

-- the text color of a row: its label's (setFeatureLabel), else the plain one
local function labelColor(id)
    if labels[id] and labelColors[id] then
        return labelColors[id]
    end
    local feature = featureOf(id)
    return id == 'vip' and '#fff4d8' or (feature and feature.primary and '#ffe7b0') or '#e6e0f2'
end

local function iconPath(name)
    return '/game_brevespanel/images/' .. name
end

local function refreshBadge(id)
    local button = buttons[id]
    if not button then
        return
    end
    local badge = button.badge
    local state = states[id]
    local feature = featureOf(id)
    -- "Roulette: Roulette" read as a mistake: the label only when it says more
    local name = tr(feature.label)
    local tooltip = (labels[id] and labels[id] ~= name) and (name .. ': ' .. labels[id]) or name
    if feature.tip then
        tooltip = tooltip .. '\n' .. tr(feature.tip)
    end
    button:setTooltip(tooltip)
    if state then
        badge:setText(state.text)
        badge:setColor(state.color)
        badge:setBackgroundColor('#00000080')
        -- a feature with a toggle switches on a click on its badge, without
        -- opening the window
        badge:setPhantom(toggles[id] == nil)
        badge:setBorderWidth(toggles[id] and 1 or 0)
        badge:setTooltip(toggles[id] and tr('Click to turn it on or off') or '')
        -- a switch keeps one width, so turning it on or off never moves the bar
        badge:setTextAutoResize(not toggles[id])
        if toggles[id] then
            badge:setWidth(math.max(TOGGLE_WIDTH, badge:getTextSize().width + 8))
        end
        badge.onClick = function()
            if toggles[id] then
                toggles[id]()
            end
            return true
        end
        badge:show()
    else
        badge:hide()
    end
end

local function widestOf(key, width)
    widest[key] = math.max(widest[key] or 0, width)
    return widest[key]
end

-- a button is as wide as its icon, its name and its badge
local function buttonWidth(button)
    local id = button:getId()
    if (levels[id] or density) == ICONS and id ~= 'vip' then
        return ICON_ONLY
    end
    local width = button:getText() == '' and ICON_ONLY or 23 + button:getTextSize().width + 4
    local feature = featureOf(id)
    if feature and feature.primary and button:getText() ~= '' then
        width = width + 6 -- its frame
    end
    if button.badge:isVisible() then
        width = width + widestOf(id .. ':badge', button.badge:getWidth()) + 4
    end
    if button.action:isVisible() then
        width = width + widestOf(id .. (compact and ':short' or ':action'), button.action:getWidth()) + 6
    end
    return width
end

-- a row's count as boxes, the lit ones first ("1/3": one of three); only
-- for a count of up to five, else the row keeps its number alone
local function countBoxes(button, show)
    local state = states[button:getId()]
    local have, need = (state and state.text or ''):match('^(%d+)/(%d+)$')
    have, need = tonumber(have), tonumber(need)
    local holder = button.count
    if not show or not need or need < 1 or need > 5 then
        holder:hide()
        return
    end
    while holder:getChildCount() > need do
        holder:getLastChild():destroy()
    end
    while holder:getChildCount() < need do
        g_ui.createWidget('BrevesCountBox', holder)
    end
    for index, box in ipairs(holder:getChildren()) do
        box:setBackgroundColor(index <= have and '#f1d399' or '#00000080')
    end
    holder:setWidth(need * 8 + (need - 1) * 3)
    holder:show()
end

-- sizes every row and section; returns the sections shown and how wide they
-- are side by side
local function measureSections(restyle)
    if restyle ~= false then
        for id in pairs(buttons) do
            styleButton(id)
        end
    end
    local blocks, total = {}, 0
    for _, sector in ipairs(SECTORS) do
        local widget = sectors[sector.id]
        widget.title:setText(tiny and '' or tr(sector.label))
        local children = widget.rows:getChildren()
        widget:setVisible(#children > 0)
        if #children > 0 then
            local rows = 0
            for _, button in ipairs(children) do
                button:setWidth(buttonWidth(button))
                rows = rows + button:getWidth()
            end
            rows = rows + (#children - 1) * BUTTON_SPACING
            local title = TITLE_ROOM + widget.title:getWidth()
            widget:setWidth(math.max(rows, title) + SECTOR_PADDING)
            -- a section's only row is as wide as the section: narrower than
            -- the title over it, it sat to one side. Without its name, its
            -- count ("1/3") is drawn too, as boxes between icon and number
            local lone = #children == 1 and title > rows and density ~= ICONS
            if lone then
                children[1]:setWidth(title)
            end
            for _, button in ipairs(children) do
                countBoxes(button, lone and button:getText() == '')
            end
            blocks[#blocks + 1] = widget
            total = total + widget:getWidth() + (total > 0 and SECTOR_SPACING or 0)
        end
    end
    return blocks, total
end

-- widths of the buttons and the sections. The bar keeps to one line (a
-- second one is a black strip over the spell bars). Short of room, step by
-- step until everything fits, the VIP button first trying its full text,
-- its days ("16d") and its crown alone at each step:
--   the task rows in short ("Lost Th. 0/65", "Hunt"),
--   the short names ("Market", "Bot"),
--   the rows' names one at a time (COLLAPSE_ORDER), down to icon and state,
--   the icons alone, the sections' titles, and last the VIP button.
-- Only a map too narrow even for that (four side columns on the smallest
-- window) gives it a second line, with the icons alone
local lines = 1
local barHeight
local collapsed = false
local function resize()
    if not panel then
        return
    end
    local room = panel:getWidth() - 24
    local vip = buttons.vip
    local function vipWidth(text)
        vip:setText(text)
        vip:setWidth(text == '' and VIP_ICON_ONLY or math.max(VIP_MIN_WIDTH, vip:getTextSize().width + 58))
        vipHolder:setWidth(vip:getWidth())
        return vip:getWidth()
    end
    local blocks, width
    -- true when the layout as it is now fits on one line (it measures it)
    local function fits(restyle)
        blocks, width = measureSections(restyle)
        if room <= 0 then
            -- not laid out yet
            if vip then
                vipWidth(vip:getText())
            end
            return true
        end
        if not vip or vipHidden then
            return width <= room
        end
        -- styleButton gave the VIP button its full text back
        local full = labels.vip or tr(featureOf('vip').label)
        local days = full:match('(%d+)')
        local texts = { full }
        if days then
            texts[#texts + 1] = days .. 'd'
        end
        texts[#texts + 1] = ''
        for _, text in ipairs(texts) do
            if width + SECTOR_SPACING + vipWidth(text) <= room then
                return true
            end
        end
        return false
    end
    local function layout()
        levels, tiny, vipHidden = {}, false, false
        density, compact = FULL, false
        if fits() then
            return true
        end
        -- the first name to go is the contract's: its section's title
        -- ("HOJE") is over it, and its count says the rest. The task row's
        -- progress is worth more room than that word.
        if buttons.mythos then
            levels.mythos = STATES
            styleButton('mythos')
            if fits(false) then
                return true
            end
        end
        compact = true
        if fits() then
            return true
        end
        density = SHORT
        if fits() then
            return true
        end
        for _, id in ipairs(COLLAPSE_ORDER) do
            if buttons[id] and not featureOf(id).inside then
                levels[id] = STATES
                styleButton(id)
                if fits(false) then
                    return true
                end
            end
        end
        levels, density = {}, ICONS
        if fits() then
            return true
        end
        tiny = true
        if fits() then
            return true
        end
        -- (it is in the Store too)
        vipHidden = vip ~= nil
        return fits()
    end
    if not layout() then
        -- the icons alone on two lines, so nothing runs past the edge
        vipHidden = false
        blocks = measureSections()
        if vip then
            vipWidth('')
        end
    end
    if vipHolder then
        vipHolder:setVisible(vip ~= nil and not vipHidden)
    end
    if vip and not vipHidden then
        blocks[#blocks + 1] = vipHolder
    end
    local strips = { panel.strip, panel.strip2 }
    local wanted = { {}, {} }
    local used, line = 0, 1
    for _, block in ipairs(blocks) do
        local width = block:getWidth() + (used > 0 and SECTOR_SPACING or 0)
        if line == 1 and used > 0 and room > 0 and used + width > room then
            line, used = 2, 0
            width = block:getWidth()
        end
        table.insert(wanted[line], block)
        used = used + width
    end
    for index, strip in ipairs(strips) do
        for _, block in ipairs(wanted[index]) do
            if block:getParent() ~= strip then
                block:getParent():removeChild(block)
                strip:addChild(block)
            end
        end
        -- the hidden sections stay on the first line, out of the way
        if index == 1 then
            for _, sector in ipairs(SECTORS) do
                local widget = sectors[sector.id]
                if not widget:isVisible() and widget:getParent() ~= strip then
                    widget:getParent():removeChild(widget)
                    strip:addChild(widget)
                end
            end
        end
        -- reorderChildren wants every child: the hidden ones go after
        local order = {}
        for _, block in ipairs(wanted[index]) do
            order[#order + 1] = block
        end
        for _, child in ipairs(strip:getChildren()) do
            if not table.contains(order, child) then
                order[#order + 1] = child
            end
        end
        strip:reorderChildren(order)
    end
    lines = #wanted[2] > 0 and 2 or 1
    panel.strip2:setVisible(lines == 2 and not collapsed)
    if not collapsed then
        panel:setHeight(barHeight())
    end
    placeCallout()
    if placeFlagsLater then
        placeFlagsLater()
    end
end

-- the rows' changes lay the bar out once, on the next frame: every row
-- restyled at each level is slow, and an area spell that kills a few
-- monsters changes the task row several times at once (the browser froze)
local resizeEvent
local function resizeSoon()
    if not resizeEvent then
        resizeEvent = scheduleEvent(function()
            resizeEvent = nil
            resize()
        end, 1)
    end
end

styleButton = function(id)
    local button = buttons[id]
    local feature = featureOf(id)
    if not button or not feature then
        return
    end
    -- the VIP button keeps its text: it is the one that sells
    local level = id == 'vip' and FULL or levels[id] or density
    local name = (compact and shortLabels[id]) or labels[id] or tr(level == SHORT and feature.short or feature.label)
    button:setText(level >= STATES and '' or name)
    -- without its name, the name is in the tooltip (refreshBadge)
    refreshBadge(id)
    local iconsOnly = level == ICONS
    if iconsOnly then
        button.badge:hide()
    end
    -- the row's quick action, left of the badge; none in the icons-only bar
    local action = actions[id]
    button.action:setVisible(action ~= nil and not iconsOnly)
    button.actionIcon:setVisible(action ~= nil and action.icon ~= nil and not iconsOnly)
    if action then
        -- its icon goes over the left end of the action, whose text starts
        -- after it: spaces before the text make that room (the button takes
        -- its width from its text)
        local text = (level >= SHORT or compact) and action.short or action.text
        if action.icon then
            if not iconRoom then
                button.action:setText('    ')
                local space = button.action:getTextSize().width / 4
                iconRoom = space > 0 and string.rep(' ', math.ceil(13 / space)) or ''
            end
            text = iconRoom .. text
            button.actionIcon:setImageSource(iconPath(action.icon))
        end
        button.action:setText(text)
        button.action:setTooltip(action.tooltip or '')
        button.action:setEnabled(action.enabled ~= false)
        button.action.onClick = function()
            action.callback()
            return true
        end
    end
    button.badge:setMarginRight((action and not iconsOnly) and (button.action:getWidth() + 6) or 3)
end

local function sortRows(parent)
    local children = parent:getChildren()
    table.sort(children, function(a, b)
        return select(2, featureOf(a:getId())) < select(2, featureOf(b:getId()))
    end)
    parent:reorderChildren(children)
end

function open(id)
    -- the row's callout has been read
    closeCallout(id)
    if callbacks[id] then
        callbacks[id]()
    end
end

-- id: one of FEATURES; callback opens or closes the feature's window.
-- Returns the row button; setOn / setTooltip work on it like on a toolbar button.
function addFeature(id, callback)
    local feature = featureOf(id)
    if not feature or not panel then
        return nil
    end
    -- On the account's war character (modules/game_warroom) the server
    -- answers the War Room's window alone: the other Mythos windows would
    -- open empty, so their rows say why instead. The interface settings and
    -- the fullscreen are the client's own and stay. The heal bot is the
    -- client's too, but off there (the owner, 2026-11-30: everyone plays
    -- without the bot; game_healbot's setWarLock), and its row says so.
    callbacks[id] = function(...)
        local war = modules.game_warroom
        if not WAR_ROWS[id] and war and war.isWarCharacter and war.isWarCharacter() then
            if modules.game_textmessage then
                local text = tr('In the War Room only its own window works. Go back to your character to use this one.')
                if id == 'healbot' or id == 'loot' then
                    text = tr('Na War Room todos jogam sem bot: o Heal Bot volta no seu personagem.')
                end
                modules.game_textmessage.displayStatusMessage(text)
            end
            return
        end
        return callback(...)
    end
    local button = buttons[id]
    if not button then
        if feature.group == 'vip' then
            -- last in the bar, after Tools, where the eye ends its sweep
            vipHolder = vipHolder or g_ui.createWidget('BrevesVipHolder', panel.strip)
            local line = vipHolder:getParent()
            line:moveChildToIndex(vipHolder, line:getChildCount())
            button = g_ui.createWidget('BrevesVipButton', vipHolder)
            -- the crown clear of the pointed end
            button.icon:setMarginLeft(18)
        elseif feature.inside then
            -- no row in the bar: the button its module works on stays out of sight
            if not stash then
                stash = g_ui.createWidget('UIWidget', panel)
                stash:setSize({ width = 0, height = 0 })
                stash:setPhantom(true)
                stash:hide()
            end
            button = g_ui.createWidget('BrevesFeatureButton', stash)
        else
            button = g_ui.createWidget(feature.primary and 'BrevesPrimaryButton' or 'BrevesFeatureButton', sectors[feature.group].rows)
        end
        button:setId(id)
        button:setText(tr(feature.label))
        -- a label set before the row existed
        if labels[id] then
            button:setColor(labelColor(id))
        end
        button.icon:setImageSource(iconPath(feature.icon))
        button.onClick = function() open(id) end
        -- the end of a hover or of the open window puts the style's color
        -- back: the row's own color (the task's gold) comes back with it
        connect(button, { onStyleApply = function(widget)
            if not widget:isOn() and not widget:isHovered() then
                widget:setColor(labelColor(id))
            end
        end })
        buttons[id] = button
        -- a flag set before the row was added
        if flags[id] then
            scheduleEvent(function() setFeatureFlag(id, flags[id] and flags[id].text, flags[id] and flags[id].color, flags[id] and flags[id].short) end, 1)
        end
        -- the feature module destroys its button on unload
        button.onDestroy = function()
            if buttons[id] == button then
                buttons[id] = nil
                callbacks[id] = nil
                scheduleEvent(resize, 1)
                scheduleEvent(refreshHubs, 1)
            end
        end
        if feature.group ~= 'vip' and not feature.inside then
            sortRows(sectors[feature.group].rows)
        end
    end
    styleButton(id)
    resize()
    refreshHubs()
    return button
end

-- ---------------------------------------------------------------- hub

-- Hunts, Bosses and Quests are one place, the teleports: each of their
-- windows carries the same strip of pages under its title bar, as the
-- Cyclopedia does (the pressed page says which window this is, and the
-- title bar names it), with how many bosses are ready and how many quests
-- are open (their rows' states). The Ranking is not one of them (the owner,
-- 2026-11-27: "tira o ranking da parte de teleportes"): the Hunt Board
-- window shows it with no strip, under its own title (setHubCurrent).
local HUB = { 'rates', 'bosses', 'quests' }
local HUB_LABEL = { rates = 'Hunts', bosses = 'Bosses', quests = 'Quests' }
local HUB_ICON = { rates = 'teleport', bosses = 'bosses', quests = 'quests' }
local HUB_TIP = {
    rates = 'Every hunt, with a free TP.',
    bosses = 'The bosses and their lever rooms.',
    quests = 'The quests of the map and their harder versions.',
}
local HUB_COUNT = { bosses = '%s bosses ready for you', quests = '%s quests to do' }
-- the strip and the gap under it: the window grows by this much, so that
-- what it holds keeps its room
local HUB_ROOM = 44

-- the strip there or not: the window's top padding and its height follow
local function setHubShown(window, hub, shown)
    if hub.shown == shown then
        return
    end
    hub.shown = shown
    local room = shown and HUB_ROOM or -HUB_ROOM
    window:setPaddingTop(window:getPaddingTop() + room)
    window:setHeight(window:getHeight() + room)
    hub.strip:setVisible(shown)
end

refreshHubs = function()
    for window, hub in pairs(hubs) do
        if hub.shown then
            window:setText(tr(HUB_LABEL[hub.current] or ''))
        end
        for _, id in ipairs(HUB) do
            local tab = hub.tabs[id]
            local state = HUB_COUNT[id] and states[id]
            local tooltip = tr(HUB_TIP[id])
            tab:setText(tr(HUB_LABEL[id]))
            tab:setChecked(id == hub.current)
            tab:setVisible(callbacks[id] ~= nil or id == hub.current)
            tab.count:setVisible(state ~= nil and state.text ~= nil)
            if state and state.text then
                tab.count:setText(state.text)
                tooltip = tooltip .. '\n' .. tr(HUB_COUNT[id], state.text)
            end
            tab:setTooltip(tooltip)
        end
    end
end

-- window: one of the hub's; current: its feature id; hideWindow closes it
function attachHub(window, current, hideWindow)
    if not window or hubs[window] then
        return
    end
    local strip = g_ui.createWidget('BrevesHubStrip', window)
    strip:setId('hubStrip')
    strip:addAnchor(AnchorTop, 'parent', AnchorTop)
    strip:addAnchor(AnchorLeft, 'parent', AnchorLeft)
    strip:addAnchor(AnchorRight, 'parent', AnchorRight)
    strip:setMarginTop(-HUB_ROOM)
    strip:setVisible(false)
    local tabs, previous = {}, nil
    for _, id in ipairs(HUB) do
        local tab = g_ui.createWidget('BrevesHubTab', strip)
        tab:setId('hubTab_' .. id)
        tab.icon:setImageSource(iconPath(HUB_ICON[id]))
        tab:addAnchor(AnchorVerticalCenter, 'parent', AnchorVerticalCenter)
        if previous then
            tab:addAnchor(AnchorLeft, previous:getId(), AnchorRight)
            tab:setMarginLeft(2)
        else
            tab:addAnchor(AnchorLeft, 'parent', AnchorLeft)
            tab:setMarginLeft(4)
        end
        tab.onClick = function()
            local hub = hubs[window]
            if hub and id ~= hub.current and callbacks[id] then
                hideWindow()
                callbacks[id]()
            end
        end
        tabs[id] = tab
        previous = tab
    end
    local hub = { current = current, tabs = tabs, strip = strip, shown = false }
    hubs[window] = hub
    connect(window, { onDestroy = function() hubs[window] = nil end })
    setHubShown(window, hub, HUB_LABEL[current] ~= nil)
    refreshHubs()
end

-- which page of the hub a window is showing now. A page that is not of the
-- hub (the Hunt Board window's Ranking) takes the strip off: the window is
-- on its own then, and its module names it.
function setHubCurrent(window, current)
    local hub = hubs[window]
    if hub then
        hub.current = current
        setHubShown(window, hub, HUB_LABEL[current] ~= nil)
        refreshHubs()
    end
end

-- ---------------------------------------------------------------- gains

local GAIN_STEPS, GAIN_STEP_MS = 40, 40 -- the count up takes about 1.6 seconds
local FLOAT_STEPS, FLOAT_STEP_MS = 70, 40 -- the "+N" pill rises for about 2.8 seconds
local FLOAT_RISE = 46 -- pixels the pill climbs
local gainEvents = {} -- row id -> the running count up
-- row id -> the "+N" pill in the air: { label, sum, at }. A gain that comes
-- while the row's pill is still young is added to it instead of making
-- another (an area spell that kills five rare monsters sent five gains in a
-- frame: five pills and 350 timers)
local floats = {}
local FLOAT_MERGE_MS = 600

-- the first number in a badge ("2.990 pts", "65 XP"), whatever thousands mark it uses
local function numberIn(text)
    local digits = text and text:match('%d[%d.,]*')
    if not digits then
        return nil
    end
    return tonumber((digits:gsub('[.,]', ''))), digits
end

-- `template` with its number swapped for `value`, written with the same thousands mark
local function withNumber(template, value)
    local _, digits = numberIn(template)
    local mark = digits and digits:match('[.,]')
    local text = tostring(math.floor(value))
    if mark then
        text = text:reverse():gsub('(%d%d%d)', '%1' .. mark):reverse():gsub('^%' .. mark, '')
    end
    return (template:gsub('%d[%d.,]*', text, 1))
end

-- a gold pill with "+500 pts" over the row: it pops in, climbs, holds and
-- fades; it never takes a click
local function floatGain(button, text)
    local root = panel and panel:getParent()
    if not root then
        return
    end
    local label = g_ui.createWidget('BrevesGainLabel', root)
    label:setText(text)
    local size = label:getTextSize()
    label:setSize({ width = size.width + 24, height = size.height + 10 })
    local pos = button:getPosition()
    local x = math.max(0, pos.x + math.floor((button:getWidth() - label:getWidth()) / 2))
    local y = pos.y - label:getHeight() - 8
    label:setPosition({ x = x, y = y })
    label:raise()
    for step = 1, FLOAT_STEPS do
        scheduleEvent(function()
            if label:isDestroyed() then
                return
            end
            if step == FLOAT_STEPS then
                label:destroy()
                return
            end
            local t = step / FLOAT_STEPS
            -- climbs fast, then slows; a small pop at the start
            local rise = math.floor(FLOAT_RISE * (1 - (1 - t) ^ 3))
            local pop = step <= 4 and (4 - step) * 2 or 0
            label:setPosition({ x = x, y = y - rise - pop })
            -- fully visible for the first 60%, then fades out
            label:setOpacity(t < 0.6 and 1 or math.max(0, 1 - (t - 0.6) / 0.4))
        end, step * FLOAT_STEP_MS)
    end
    return label
end

local function sizePill(label)
    local size = label:getTextSize()
    label:setSize({ width = size.width + 24, height = size.height + 10 })
end

-- the badge counts from `from` up to the number in `text`; the row pulses
-- gold, and the badge blinks when it lands on the new value
local function animateGain(id, from, to, text)
    local button = buttons[id]
    if not button or (levels[id] or density) == ICONS or not button.badge:isVisible() then
        return
    end
    if gainEvents[id] then
        removeEvent(gainEvents[id])
        gainEvents[id] = nil
    end
    local badge = button.badge
    local pill = floats[id]
    if pill and not pill.label:isDestroyed() and g_clock.millis() - pill.at < FLOAT_MERGE_MS then
        pill.sum = pill.sum + (to - from)
        pill.label:setText('+' .. withNumber(text, pill.sum))
        sizePill(pill.label)
    else
        local label = floatGain(button, '+' .. withNumber(text, to - from))
        floats[id] = label and { label = label, sum = to - from, at = g_clock.millis() } or nil
    end
    button.glow:show()
    local step = 0
    local blinks = 6 -- after the count: three gold flashes of the badge
    local function tick()
        step = step + 1
        if buttons[id] ~= button or not states[id] or states[id].text ~= text then
            button.glow:hide()
            gainEvents[id] = nil
            return
        end
        if step <= GAIN_STEPS then
            -- eases out: fast at first, settling on the new value
            local t = 1 - (1 - step / GAIN_STEPS) ^ 3
            badge:setText(step == GAIN_STEPS and text or withNumber(text, from + (to - from) * t))
            badge:setBackgroundColor('#f1d39955')
            badge:setBorderColor('#ffe7b0')
            badge:setBorderWidth(1)
            -- the row breathes: two slow pulses during the count
            button.glow:setOpacity(0.18 + 0.32 * (0.5 + 0.5 * math.cos(step / GAIN_STEPS * math.pi * 4)))
        else
            local blink = step - GAIN_STEPS
            local on = blink % 2 == 1
            badge:setBackgroundColor(on and '#f1d399aa' or '#f1d39933')
            button.glow:setOpacity(on and 0.5 or 0.12)
            if blink >= blinks then
                badge:setBackgroundColor('#00000080')
                badge:setBorderColor('#6a5226')
                badge:setBorderWidth(toggles[id] and 1 or 0)
                button.glow:hide()
                gainEvents[id] = nil
                return
            end
            gainEvents[id] = scheduleEvent(tick, 140)
            return
        end
        gainEvents[id] = scheduleEvent(tick, GAIN_STEP_MS)
    end
    tick()
end

-- a short state on the right of a row, e.g. ON / OFF; when the number in it
-- goes up (Hunt Points, Rarity XP) the badge counts up to the new value
function setFeatureState(id, text, color)
    color = color or '#dfdfdf'
    local old = states[id]
    if (old and old.text) == text and (not text or old.color == color) then
        return
    end
    local before = numberIn(old and old.text)
    states[id] = text and { text = text, color = color } or nil
    styleButton(id)
    resizeSoon()
    -- (the hub's tabs show only these rows' counts: a Rarity XP gain, once a
    -- rare kill, walked every hub window for nothing)
    if table.contains(HUB, id) then
        refreshHubs()
    end
    local after = numberIn(text)
    if before and after and after > before then
        animateGain(id, before, after, text)
    end
end

-- replaces the name shown on a row (nil puts the feature name back), e.g.
-- the Hunt Tasks row shows the current monster and kills; `short` is the
-- text when the bar is short of room (the tooltip keeps the full one)
function setFeatureLabel(id, text, color, short)
    local same = labels[id] == text and labelColors[id] == color and shortLabels[id] == short
    labels[id] = text
    labelColors[id] = color
    shortLabels[id] = text and short or nil
    local button = buttons[id]
    if button and not same then
        button:setColor(labelColor(id))
        styleButton(id)
        resizeSoon()
    end
end

-- a small button on the right of a row (nil text removes it), e.g. the Trail
-- row's hunt teleport; `enabled` false greys it, for a cooldown; `short` is
-- its text when the bar is short of room
-- icon: an image of this folder drawn before the text ('teleport_small':
-- the action takes the player somewhere)
function setFeatureAction(id, text, tooltip, callback, enabled, short, icon)
    local old = actions[id]
    if not (text and callback) then
        if not old then
            return
        end
        actions[id] = nil
    elseif old and old.text == text and old.short == (short or text) and old.tooltip == tooltip and old.enabled == enabled and old.icon == icon then
        -- the same button: its click runs the newest callback
        old.callback = callback
        return
    else
        actions[id] = { text = text, short = short or text, tooltip = tooltip, callback = callback, enabled = enabled, icon = icon }
    end
    if buttons[id] then
        styleButton(id)
        resizeSoon()
    end
end

-- makes the state badge of a row a switch: a click runs `callback`
function setFeatureToggle(id, callback)
    toggles[id] = callback
    refreshBadge(id)
end

-- the pill of a row (the spins the Roulette has) shows in its section's
-- header, after the title. Over the row's own corner, where it first was, it
-- covered the title ("99+ GIROS" over "EVOLUIR"), and the engine draws no
-- child that is wholly outside its parent, so it cannot hang off the row.
-- With no room for the full text it shows the short one (the count alone).
local function placeFlags()
    for _, sector in ipairs(SECTORS) do
        local widget = sectors[sector.id]
        local flag
        for _, feature in ipairs(FEATURES) do
            if feature.group == sector.id and flags[feature.id] and buttons[feature.id] then
                flag = flags[feature.id]
                break
            end
        end
        if widget then
            local pill = widget.flag
            pill:setVisible(flag ~= nil)
            if flag then
                local room = widget:getWidth() - (18 + 16 + 6 + widget.title:getWidth() + 8) - 16
                pill:setBackgroundColor(flag.color)
                pill:setText(flag.text)
                if pill:getWidth() > room and flag.short then
                    pill:setText(flag.short)
                end
                pill:setVisible(pill:getWidth() <= room)
            end
        end
    end
end
placeFlagsLater = placeFlags

-- a small pill for a row (nil removes it), e.g. the spins the Roulette has;
-- `short` is its text where the full one has no room
function setFeatureFlag(id, text, color, short)
    flags[id] = text and { text = text, color = color or '#d8483e', short = short } or nil
    if panel then
        placeFlags()
    end
end

-- a row that wants a click (the Hunter's Journey's next step): its gold light
-- breathes until it is turned off
local HIGHLIGHT_MS = 50
local highlightEvent, highlightStart

local function highlightTick()
    highlightEvent = nil
    if not next(highlights) then
        return
    end
    -- one slow breath every 1.6 seconds
    local t = (g_clock.millis() - highlightStart) / 1600
    local opacity = 0.08 + 0.3 * (0.5 + 0.5 * math.sin(t * math.pi * 2))
    for id in pairs(highlights) do
        local button = buttons[id]
        if button and not gainEvents[id] then
            button.glow:show()
            button.glow:setOpacity(opacity)
        end
    end
    highlightEvent = scheduleEvent(highlightTick, HIGHLIGHT_MS)
end

function setFeatureHighlight(id, on)
    on = on and true or nil
    if highlights[id] == on then
        return
    end
    highlights[id] = on
    local button = buttons[id]
    if not on and button and not gainEvents[id] then
        button.glow:hide()
    end
    if on and not highlightEvent then
        highlightStart = highlightStart or g_clock.millis()
        highlightTick()
    end
end

-- the row that stands for a feature: its own, or the one it opens from
local function rowOf(id)
    local feature = featureOf(id)
    return feature and feature.inside or id
end

-- true when the feature has no row of its own in the bar
function isInside(id)
    local feature = featureOf(id)
    return feature ~= nil and feature.inside ~= nil
end

-- the row button of a feature (the tour points at it), or nil
function getFeatureButton(id)
    return buttons[rowOf(id)]
end

-- the bar itself (the tour points at it), or nil
function getPanel()
    return panel
end

-- ---------------------------------------------------------------- notices

local notice, noticeEvent
local NOTICE_SECONDS = 20

function hideNotice()
    if noticeEvent then
        removeEvent(noticeEvent)
        noticeEvent = nil
    end
    if notice then
        notice:destroy()
        notice = nil
    end
end

-- a small notice in the corner of the game screen with a button that opens
-- the feature `id` (onOpen replaces the row's own action); it closes by
-- itself and never takes the focus from the game
function notify(id, text, buttonText, onOpen)
    local root = modules.game_interface and modules.game_interface.getRootPanel()
    if not root or not g_game.isOnline() then
        return
    end
    hideNotice()
    notice = g_ui.createWidget('BrevesNotice', root)
    notice:addAnchor(AnchorTop, 'gameMapPanel', AnchorTop)
    notice:addAnchor(AnchorRight, 'gameMapPanel', AnchorRight)
    notice:setMarginTop(8)
    notice:setMarginRight(8)
    notice.text:setText(text)
    notice:setHeight(math.max(66, notice.text:getHeight() + 12 + 24))
    notice.openButton:setText(buttonText or tr('Open'))
    notice.openButton.onClick = function()
        hideNotice()
        if onOpen then
            onOpen()
        else
            open(id)
        end
    end
    notice.closeButton.onClick = hideNotice
    noticeEvent = scheduleEvent(function()
        noticeEvent = nil
        hideNotice()
    end, NOTICE_SECONDS * 1000)
end

-- ---------------------------------------------------------------- news window

-- the delayed first showing of the news window (see onGameStart)
local newsEvent

function hideNews()
    if newsEvent then
        removeEvent(newsEvent)
        newsEvent = nil
    end
    if newsWindow then
        newsWindow:destroy()
        newsWindow = nil
    end
end

function showNews()
    hideNews()
    -- its buttons open game windows: never on the login screen
    if not g_game.isOnline() then
        return
    end
    newsWindow = g_ui.createWidget('BrevesNewsWindow', rootWidget)
    for _, feature in ipairs(FEATURES) do
        if not feature.browserOnly or g_platform.isBrowser() then
            local row = g_ui.createWidget('BrevesNewsRow', newsWindow.rows)
            row.icon:setImageSource(iconPath(feature.icon))
            row.name:setText(tr(feature.label))
            row.text:setText(tr(feature.news))
            row.open.onClick = function()
                hideNews()
                open(feature.id)
            end
            row.open:setEnabled(callbacks[feature.id] ~= nil)
        end
    end
    newsWindow:raise()
    newsWindow:focus()
end


local BAR_HEIGHT, LINE_HEIGHT, FOLDED_HEIGHT = 53, 50, 22

-- open: one line of sections, or two when the map is narrow
barHeight = function()
    return BAR_HEIGHT + (lines == 2 and LINE_HEIGHT or 0)
end

-- folds the bar to one line or opens it
local function setCollapsed(fold)
    collapsed = fold
    if not panel then
        return
    end
    panel:setHeight(fold and FOLDED_HEIGHT or barHeight())
    panel.strip:setVisible(not fold)
    panel.strip2:setVisible(not fold and lines == 2)
    panel.tutorialButton:setVisible(not fold)
    panel.collapsedLabel:setVisible(fold)
    panel.collapseButton:setOn(fold)
    panel.collapseButton:setTooltip(fold and tr('Show the Mythos bar') or tr('Hide the Mythos bar'))
    placeCallout()
end

function toggleCollapsed()
    setCollapsed(not collapsed)
end

-- the bar is always there; the tour calls this to have it open
function togglePanel()
    if panel then
        panel:show()
        setCollapsed(false)
    end
end

-- ---------------------------------------------------------------- callouts

-- a callout over a row of the bar, e.g. NEW RATES over Teleports: it stays
-- until the player closes it (x) or opens the row (a click on it or on the
-- row), and follows the row as the bar changes; folded, the bar hides it
local callout, calloutId, calloutClose, calloutButton
local CALLOUT_TIP = 8 -- the tip's room under the box (brevespanel.otui)

placeCallout = function()
    if not callout then
        return
    end
    local button = buttons[calloutId]
    local feature = featureOf(calloutId)
    local sector = feature and sectors[feature.group]
    if collapsed or not button or not sector or not panel:isVisible() then
        callout:hide()
        return
    end
    callout:show()
    callout:raise()
    local root = callout:getParent()
    local center = button:getX() + math.floor(button:getWidth() / 2)
    local x = center - math.floor(callout:getWidth() / 2)
    x = math.max(root:getX() + 4, math.min(x, root:getX() + root:getWidth() - callout:getWidth() - 4))
    -- the tip touches the top of the row's section
    callout:setPosition({ x = x, y = sector:getY() - callout:getHeight() + 2 })
    callout.tip:setMarginLeft(center - x - math.floor(callout.tip:getWidth() / 2))
end

-- closes the callout of row `id` (any row when nil) and runs its onClose
closeCallout = function(id)
    if not callout or (id and id ~= calloutId) then
        return
    end
    local onClose = calloutClose
    if calloutButton then
        disconnect(calloutButton, { onGeometryChange = placeCallout })
    end
    callout:destroy()
    callout, calloutId, calloutClose, calloutButton = nil, nil, nil, nil
    if onClose then
        onClose()
    end
end

-- gone without having been read (logout): onClose does not run
local function dropCallout()
    calloutClose = nil
    closeCallout()
end

-- the callout over row `id`: a title, a text and an optional detail line;
-- onClose runs once it is closed or the row is opened
function point(id, title, text, detail, onClose)
    id = rowOf(id)
    local button = buttons[id]
    if not panel or not button then
        return
    end
    dropCallout()
    callout = g_ui.createWidget('BrevesCallout', panel:getParent())
    calloutId, calloutClose, calloutButton = id, onClose, button
    callout.title:setText(title)
    callout.text:setText(text)
    callout.detail:setText(detail or '')
    callout.detail:setVisible(detail ~= nil)
    local height = 8 + callout.title:getHeight() + callout.divider:getHeight() + callout.text:getHeight() + 10
    if detail then
        height = height + 3 + callout.detail:getHeight()
    end
    callout:setHeight(height + CALLOUT_TIP)
    callout.onClick = function()
        open(id)
    end
    callout.closeButton.onClick = function()
        closeCallout(id)
        return true
    end
    connect(button, { onGeometryChange = placeCallout })
    placeCallout()
    -- once the bar has laid itself out
    scheduleEvent(placeCallout, 50)
end

function hidePoint(id)
    if not id or id == calloutId then
        dropCallout()
    end
end

-- the bar lies over the bottom of the map (the owner, 2026-11-19: no black
-- band at its sides, the game shows behind it): the map keeps its whole
-- height, and the status line of the game ("You see...", "Sorry, not
-- possible.") rises above the bar
local MAP_MARGIN = 1 -- gameMapPanel's own margin-bottom (gameinterface.otui)
local STATUS_MARGIN = 7 -- statusLabel's own margin-bottom (textmessage.otui)
local function fitMap()
    local map = modules.game_interface and modules.game_interface.getMapPanel()
    if map then
        map:setMarginBottom(MAP_MARGIN)
    end
    local height = (panel and panel:isVisible()) and panel:getHeight() or 0
    local messages = modules.game_textmessage and modules.game_textmessage.messagesPanel
    local status = messages and not messages:isDestroyed() and messages:recursiveGetChildById('statusLabel')
    if status then
        status:setMarginBottom(STATUS_MARGIN + height)
    end
end

-- the bar sits over the bottom of the map, just above the spell bars
local function placeBar()
    local root = modules.game_interface and modules.game_interface.getRootPanel()
    if panel or not root then
        return panel ~= nil
    end
    panel = g_ui.createWidget('BrevesBar', root)
    panel:addAnchor(AnchorLeft, 'gameMapPanel', AnchorLeft)
    panel:addAnchor(AnchorRight, 'gameMapPanel', AnchorRight)
    panel:addAnchor(AnchorBottom, 'gameMapPanel', AnchorBottom)
    for _, sector in ipairs(SECTORS) do
        local widget = g_ui.createWidget('BrevesSector', panel.strip)
        widget:setId('sector_' .. sector.id)
        widget.title:setText(tr(sector.label))
        widget.icon:setImageSource(iconPath(sector.icon))
        widget:hide()
        sectors[sector.id] = widget
    end
    -- names or icons follow the width of the map; the map follows the
    -- bar's height (open or folded)
    panel.onGeometryChange = function(widget, oldRect, newRect)
        if oldRect.width ~= newRect.width then
            resize()
        end
        if oldRect.height ~= newRect.height then
            fitMap()
        end
    end
    panel.onVisibilityChange = fitMap
    fitMap()
    return true
end

-- the browser's full screen: the game keys stop being the browser's
local function toggleFullscreen()
    g_window.setFullscreen(not g_window.isFullscreen())
end

local function onGameStart()
    -- another character: its rows measure afresh
    widest = {}
    placeBar()
    if g_platform.isBrowser() then
        addFeature('fullscreen', toggleFullscreen)
    end
    -- open on every login, whatever it was when the player left
    setCollapsed(false)
    resize()
    fitMap()
    if g_settings.getNumber('breves_news_version') < NEWS_VERSION then
        g_settings.set('breves_news_version', NEWS_VERSION)
        -- written now: a client that crashes never saves its settings on exit
        g_settings.save()
        -- after the feature modules added their rows; kept, so a logout
        -- before it fires cancels it (hideNews)
        newsEvent = scheduleEvent(function()
            newsEvent = nil
            showNews()
        end, 1500)
    end
end

local function onGameEnd()
    hideNews()
    hideNotice()
    dropCallout()
end

function init()
    g_ui.importStyle('brevespanel')
    placeBar()
    connect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
    if g_game.isOnline() then
        onGameStart()
    end
end

function terminate()
    disconnect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
    if resizeEvent then
        removeEvent(resizeEvent)
        resizeEvent = nil
    end
    hideNews()
    hideNotice()
    dropCallout()
    if panel then
        panel:destroy()
        panel = nil
    end
    -- the map whole again
    fitMap()
    for id, event in pairs(gainEvents) do
        removeEvent(event)
    end
    gainEvents = {}
    if highlightEvent then
        removeEvent(highlightEvent)
        highlightEvent = nil
    end
    highlights = {}
    flags = {}
    buttons = {}
    callbacks = {}
    actions = {}
    sectors = {}
    vipHolder = nil
end
