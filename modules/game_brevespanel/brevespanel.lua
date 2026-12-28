-- Menu Mythos: every system of the server behind one button of the right
-- panel, just over the Store (the owner, 2026-12-24: "um lugar bem claro,
-- menu mitos ... clica aqui ... tudo unificado no mesmo lugar"). It took the
-- place of the bar of doors that lay under the game screen.
--
-- Under the button, in the panel itself, six small tiles (FEATURES' `tile`):
-- what matters most is in sight and one click away, the bot and its auto cast
-- have their switches there, and the three dots open the menu. The arrow on the
-- button folds the tiles away (the owner,
-- 2026-12-25: "eu preciso que fique mais claro que tem o bot ... E o cara que é
-- novo, ele precisa entrar").
--
-- The button opens one menu beside it, with the rest: a grid of icons, four to
-- a line, then what is seldom opened, small (`foot`), and the VIP. Only where
-- the panel shows no tiles (folded, or a phone) the menu begins with what
-- matters most in big rows, the task with its count and its way there.
-- Names only, no sentence that explains (the owner: "quantidade de texto,
-- quase zero").
--
-- The feature modules register with addFeature() and get back a button, which
-- they use like a toolbar button (setOn, setTooltip). What they have to say
-- reaches the entry in the menu: states (setFeatureState), names
-- (setFeatureLabel), a quick action (setFeatureAction), a switch
-- (setFeatureToggle), a pill (setFeatureFlag), a light (setFeatureHighlight).
-- point() puts a feature's chip over the map's bottom left (the new rates).
--
-- Not every feature has an entry of its own (inside): the Auto Loot opens from
-- the bot's Loot page, and the free task is shown by the Tasks row, whose
-- window has it as a tab. Their modules still call addFeature and
-- setFeatureState as before.

-- The news window (Novidades). The owner, 2026-12-06 (Phase 1, "silenciar e
-- limpar"): a new character never gets it (its first login is the outfit
-- window alone); a returning player gets it only when a row is newer than
-- what he saw, at most NEWS_ROWS rows, newest first. A row is new while its
-- `since` (the NEWS_VERSION that added or rewrote it) is above the version
-- the player saw; rows with no `since` are old.
local NEWS_VERSION = 19
local NEWS_ROWS = 3

-- In the order of the menu, whatever order the modules load in: the big rows
-- (`main`), the grid, line by line, and the foot. `icon` is a
-- picture of data/images/mythos/atlas. `tile`: it has one in the panel, whose
-- name is `short` or its label
local FEATURES = {
    { id = 'healbot', main = true, tile = true, switch = true, label = 'Bot', icon = 'bot',
      news = 'Heals you with spells and potions, heals your friends and keeps your buffs up. You choose the rules.' },
    -- the bot's Caster page: spells and runes on the monster by themselves
    -- (the owner: "onde está o auto cast, o bot, isso é importantíssimo")
    { id = 'autocast', main = true, tile = true, switch = true, label = 'Auto cast', icon = 'autocast' },
    { id = 'rates', main = true, tile = true, short = 'Hunts', label = 'Hunts and TPs', icon = 'hunts',
      news = 'Every hunt in one list: the XP and loot rate of each monster, which change every hour, and a TP to its hunt every 5 seconds.' },
    -- (ids of the names they had: the daily task and the Hunter's Trail. The
    -- row shows the free task while one runs, else the Linked Tasks' step)
    { id = 'trail', main = true, tile = true, label = 'Tasks', icon = 'tasks',
      news = 'Linked Tasks: the hunt monsters in order, from the weakest to the strongest, with a bonus every 5 steps.' },
    { id = 'tasks', label = 'Free Task', icon = 'tasks', inside = 'trail',
      since = 16,
      news = 'You pick the monster and the difficulty: Normal, Hard or Insane. On the way you choose bonuses, and a boss with prizes waits at the end.' },
    { id = 'rarity', main = true, tile = true, short = 'Market', label = 'Market of rarities', icon = 'market',
      tip = 'Buy and sell rare items for gold.',
      news = 'Buy and sell the rarity items that drop from monsters, paid with the gold in your bank.' },

    -- the challenges
    { id = 'bosses', label = 'Bosses', icon = 'bosses',
      tip = 'The bosses and their lever rooms.',
      news = 'The bosses of the official quests, each in its own lever room: pick one, go there with your team and pull the lever. A win tells your time, your record and the record of the week.' },
    { id = 'quests', label = 'Quests', icon = 'quests',
      tip = 'The quests of the map and their harder versions.',
      news = 'The quests of the teleport room, each with what it gives and a teleport to its start, and the harder versions of the Pits of Inferno and the Inquisition (Infernal and Abissal).' },
    -- (the id is still the War Room's, which this entry first was. It opens
    -- game_minigame's Eventos window.)
    { id = 'warroom', label = 'Events', icon = 'events',
      tip = 'One event opens every hour: the War Room, the Bomb Arena and football.',
      since = 16,
      news = 'One opens every hour, in turn: the War Room (everyone with the same level and items), the Bomb Arena and football, each with a prize in gold. And Truco, at the tavern tables.' },
    { id = 'ranking', label = 'Ranking', icon = 'ranking',
      tip = 'The week\'s task championship, every task\'s records and your own.',
      since = 19,
      news = 'Ranking: the week\'s championship of the tasks. Each task scores its medal (Gold 3, Silver 2, Bronze 1) and each server record you hold +2. Also the records of every monster and your own.' },

    -- the rare items
    { id = 'bonus', label = 'Roulette', icon = 'roulette',
      tip = 'New bonuses for your rare items.',
      news = 'New bonuses for your rare items, paid with Rarity XP, and the Upgrade to a better grade.' },
    { id = 'mybonuses', label = 'My bonuses', icon = 'bonuses',
      tip = 'Everything your rare items give you, added up.' },
    -- (the board of the build, game_trama)
    { id = 'trama', label = 'Opus', icon = 'opus',
      tip = 'Your build: spend points on bonuses.',
      since = 18,
      news = 'The Opus: one board for every vocation. Spend points on the lines around a bonus and it turns on. Free to change, three saved builds.' },
    -- the character
    -- (a page of the Mythos window. Out on 2026-12-23, back the next day: the
    -- owner, "Volta ela")
    { id = 'maestria', label = 'Maestria', icon = 'maestria',
      tip = 'Permanent bonuses bought with gold.',
      news = 'Maestria: four tracks of ten ranks bought with gold. Each rank is a small bonus for good: loot, experience, rare monsters or a cheaper Roulette.' },
    { id = 'taskshop', label = 'Hunt Points', icon = 'points',
      tip = 'Chests and items for Hunt Points.',
      news = 'Hunt Points buy XP potions, rarity scrolls, Rarity XP, Mythos Coins and more. Bosses and the War Room pay Hunt Points too.' },
    { id = 'chests', label = 'Chests', icon = 'gold',
      tip = 'Your chests, what each one can give and what brings the next.' },
    { id = 'mythos', label = 'Today', icon = 'today',
      tip = 'What expires and what waits for you, your chests, the season and your achievements.',
      since = 19,
      news = 'What of yours expires or waits for you, the most urgent first, each with a button that takes you there. And your chests, the season and your achievements.' },
    -- (from the hunt's portal straight to the temple: game_hunttasks)
    { id = 'home', short = 'To town', label = 'Back to town', icon = 'home',
      tip = 'From the hunt back to the temple.' },

    -- the foot: what is seldom opened, by its name alone
    -- (the game's own window: nobody found it behind a right click)
    { id = 'outfit', foot = true, label = 'Outfit', icon = 'outfit',
      tip = 'Your clothes, their colours, the addons and the mount.' },
    { id = 'wiki', foot = true, label = 'Wiki', icon = 'wiki',
      tip = 'How everything in Mythos works.',
      news = 'Rare monsters, rarity items and every bonus explained, with the real numbers from the server.' },
    { id = 'messages', foot = true, label = 'Interface', icon = 'interface',
      tip = 'Where the messages show on the game screen.',
      news = 'Interface settings, such as where the look, loot and warning messages show on the game screen.' },
    -- only when the game runs in a browser
    { id = 'fullscreen', foot = true, label = 'Fullscreen', icon = 'screen', browserOnly = true,
      tip = 'In full screen the game keys reach the game.',
      news = 'Plays in full screen (also F11 or Ctrl+Shift+F). In full screen the browser leaves the game keys alone: Ctrl+N, Ctrl+W, Esc and the others reach the game.' },
    -- (`optional`: the server can switch it off, game_huntboard's setBoardOn;
    -- with no entry the news window leaves it out. Its coin race is paused)
    { id = 'board', label = 'Leaderboard', icon = 'ranking', optional = true },

    -- the VIP, under the grid
    { id = 'vip', label = 'Mythos VIP', icon = 'vip',
      news = 'Mythos VIP: +10%% experience, loot and training, the Fusca, Uno and Gol mounts and more. The row shows your days left and opens the Store.' },
    -- (a tab beside the hunts and beside the bosses: who looks for a team)
    { id = 'teams', label = 'Teams', icon = 'teams', inside = 'bosses' },
    { id = 'loot', label = 'Auto Loot', icon = 'bot', inside = 'healbot',
      news = 'Choose what the auto loot picks up without opening a corpse: your recent drops and a search by name, each with a Take box.' },
}

local ART = '/images/mythos/atlas/'

-- an entry that opens another window than its own: the Tasks row opens the
-- free task's page (its window has the Linked Tasks as a tab); open('trail')
-- from elsewhere still opens the Linked Tasks
local ENTRY_OPENS = { trail = 'tasks' }

local holder -- the button's strip in the right panel
local menu -- what it opens, a child of the root widget
local entries = {} -- feature id -> its row or its cell in the menu
local tiles = {} -- feature id -> its tile under the button; `more`: the three dots
local buttons = {} -- feature id -> what its module holds: the entry, but for the bot (its icon in the right panel)
local callbacks = {}
local states = {}
local toggles = {} -- feature id -> what its switch does
local labels = {} -- feature id -> what its module wrote ("Hydra 120/400")
local labelColors = {}
local shortLabels = {} -- the same in short
local actions = {} -- feature id -> { text, tooltip, enabled, callback }: a small button on the row
local flags = {} -- feature id -> { text, short }: a pill of its module (the Roulette's spins)
local highlights = {} -- feature id -> true: its light breathes
local stash -- holds, out of sight, the buttons of the features with no entry (inside)
local newsWindow
local hubs = {} -- window -> { current, group, tabs, strip, shown }: the pages of a group (attachHub)
local refreshHubs
local placeCallout, closeCallout -- the chip over the map (point)

local MENU_PADDING, ROW_HEIGHT, ROW_GAP = 8, 44, 2 -- (brevespanel.otui)
local HEAD_HEIGHT, CELL_WIDTH, CELL_HEIGHT, COLUMNS, FOOT_HEIGHT, VIP_HEIGHT = 30, 74, 58, 4, 40, 25
-- a phone on its side (610x274 there): the rows and the grid side by side,
-- and the button over the right column, whose foot is out of the screen
local SIDE_ROWS, SIDE_GAP, SHORT_COLUMN = 216, 8, 390
local side = false -- the menu is laid out side by side
-- the tiles' pictures (the owner, 2026-12-26: "tá muito grande ali"), and no
-- tiles in a window under TILES_FROM, where the battle list below would lose
-- its room, nor when the player folded them (toggleFold)
local TILE_ICON, TILES_FROM = 24, 560
local FOLD_KEY = 'mythos_menu_folded'

-- what works on a war character (addFeature); the bot and its loot do not:
-- everyone plays there without it
local WAR_ROWS = { warroom = true, trama = true, messages = true, fullscreen = true }

local function featureOf(id)
    for index, feature in ipairs(FEATURES) do
        if feature.id == id then
            return feature, index
        end
    end
end

-- the entry that stands for a feature: its own, or the one it opens from
local function rowOf(id)
    local feature = featureOf(id)
    return feature and feature.inside or id
end

local function onWarCharacter()
    local war = modules.game_warroom
    return war and war.isWarCharacter and war.isWarCharacter() or false
end

local function usable(id)
    return WAR_ROWS[id] == true or not onWarCharacter()
end

-- whose name and action a row shows: the Tasks row shows the free task while
-- one runs (its label or teleport), else the Linked Tasks
local function sourceOf(id)
    if id == 'trail' and (labels.tasks or actions.tasks) then
        return 'tasks'
    end
    return id
end

local function iconPath(name)
    return ART .. name .. '16'
end

-- ---------------------------------------------------------------- the entries

-- What waits for the player behind an entry of the grid: a number, '' (a dot
-- alone) or nil. Only what asks for him: never how many Hunt Points he has or
-- how many quests there are
local WAITS = { mythos = true, trama = true, rarity = true, warroom = true }
local function waitOf(id)
    if not entries[id] or not usable(id) then
        return nil
    end
    if flags[id] then
        return flags[id].short or flags[id].text
    end
    local text = WAITS[id] and states[id] and states[id].text
    -- (the contract of the day's "1/3" waits for nobody)
    if not text or text == 'OK' or text:find('/', 1, true) then
        return nil
    end
    return text:match('^%d+$') or text:match('^(%d+) ') or ''
end

-- (a touch leaves the tooltip of what is under the finger on the screen: none
-- in the menu of a phone)
local function setTip(widget, text)
    widget:setTooltip(g_platform.isMobile() and '' or text)
end

local iconRoom -- the spaces that leave an action's icon its room

-- a big row: its name, the live line under it (the task's monster and
-- count), and on the right its switch or its quick action
local function styleRow(id, entry)
    local switch, action = toggles[id], actions[sourceOf(id)]
    entry.switch:setVisible(switch ~= nil)
    entry.switch:setOn(states[id] ~= nil and states[id].text == 'ON')
    entry.action:setVisible(action ~= nil)
    entry.actionIcon:setVisible(action ~= nil and action.icon ~= nil)
    if action then
        local text = action.text
        if action.icon then
            if not iconRoom then
                entry.action:setText('    ')
                local space = entry.action:getTextSize().width / 4
                iconRoom = space > 0 and string.rep(' ', math.ceil(14 / space)) or ''
            end
            text = iconRoom .. text
            entry.actionIcon:setImageSource(ART .. action.icon)
        end
        entry.action:setText(text)
        setTip(entry.action, action.tooltip or '')
        entry.action:setEnabled(action.enabled ~= false)
    end
    local source = sourceOf(id)
    local note = labels[source]
    entry.note:setVisible(note ~= nil)
    if note then
        entry.note:setText(note)
        local room = (side and SIDE_ROWS or entry:getWidth()) - 54 - (action and entry.action:getWidth() + 14 or 8)
        if entry.note:getTextSize().width > room and shortLabels[source] then
            entry.note:setText(shortLabels[source])
        end
        entry.note:setColor(labelColors[source] or '#d8d2c4')
    end
    -- (alone, the name sits in the middle of the row)
    entry.title:setMarginTop(note and -8 or 1)
end

local function styleCell(id, entry)
    if entry.dot then
        entry.dot:setVisible(waitOf(id) ~= nil)
    end
end

local function entryTooltip(id)
    local feature = featureOf(id)
    local lines = {}
    if feature.tip then
        lines[1] = tr(feature.tip)
    end
    -- (a module's own words for what its number counts: the page Hoje's list
    -- of what waits)
    local state = states[id]
    if state and state.tip and waitOf(id) then
        lines[#lines + 1] = state.tip
    end
    if not usable(id) then
        lines[#lines + 1] = tr('In the War Room only its own window works. Go back to your character to use this one.')
    end
    return table.concat(lines, '\n')
end

local function styleEntry(id)
    local entry = entries[id]
    if not entry then
        return
    end
    -- on a war character what would open empty is dimmed; a click says why
    entry:setOpacity(usable(id) and 1 or 0.45)
    setTip(entry, entryTooltip(id))
    if featureOf(id).main then
        styleRow(id, entry)
    else
        styleCell(id, entry)
    end
end

local function sortEntries(parent)
    local children = parent:getChildren()
    table.sort(children, function(a, b)
        return select(2, featureOf(a:getId())) < select(2, featureOf(b:getId()))
    end)
    parent:reorderChildren(children)
end

-- ---------------------------------------------------------------- the menu

-- the big rows are for where the panel has no tiles (a phone): beside the
-- tiles they would say the same twice
local function hasRows()
    return not (holder and holder.picture)
end

-- the menu's height with one part under the other
local function menuHeight()
    local rows, lines = menu.main:getChildCount(), math.ceil(menu.more:getChildCount() / COLUMNS)
    return MENU_PADDING * 2 + (hasRows() and rows * (ROW_HEIGHT + ROW_GAP) or 0) + HEAD_HEIGHT + lines * CELL_HEIGHT + FOOT_HEIGHT + (buttons.vip and VIP_HEIGHT or 0)
end

local function menuShows()
    return menu ~= nil and menu:isVisible()
end

-- three to a line, the one in the middle wider: it has the longest names
local TILE_LEFT, TILE_WIDTH, TILE_HEIGHT = { 2, 52, 108 }, { 50, 56, 50 }, 40
local function placeTiles()
    local at = 0
    for _, tile in ipairs(holder.block.tiles:getChildren()) do
        if tile:isExplicitlyVisible() then
            local column = at % 3 + 1
            tile:setMarginLeft(TILE_LEFT[column])
            tile:setMarginTop(2 + math.floor(at / 3) * TILE_HEIGHT)
            tile:setWidth(TILE_WIDTH[column])
            at = at + 1
        end
    end
end

-- the tiles: which of them show, the points of the bot and its auto cast, and
-- on the three dots how many of the menu's things have something waiting
local function styleTiles(waits)
    for id, tile in pairs(tiles) do
        if id == 'more' then
            tile:setOn(menuShows())
            tile.lit:setVisible(menuShows())
            tile.dot:setVisible(waits > 0)
        else
            tile:setVisible(callbacks[id] ~= nil)
            tile:setOpacity(usable(id) and 1 or 0.45)
            tile.state:setVisible(toggles[id] ~= nil and usable(id))
            tile.state:setOn(states[id] ~= nil and states[id].text == 'ON')
            setTip(tile, usable(id) and '' or entryTooltip(id)) -- (else it would lie over the names)
        end
    end
    if holder then
        placeTiles()
    end
end

-- where there is no room for the tiles (a phone), a red dot on the button
-- tells that something new waits inside, until the menu is opened
local seen = {} -- feature id -> what waited there when the menu was last open
local function styleButton()
    if not holder then
        return
    end
    local waits, new = 0, false
    for id in pairs(entries) do
        local wait = waitOf(id)
        if wait then
            waits = waits + (featureOf(id).main and 0 or 1)
            local had = seen[id]
            new = new or not had or (tonumber(wait) or 0) > (tonumber(had) or 0)
        end
    end
    local button = holder.button
    button.dot:setVisible(new and not holder.picture and not menuShows())
    button:setOn(menuShows())
    styleTiles(waits)
end

local function anchor(widget, list)
    widget:breakAnchors()
    for _, one in ipairs(list) do
        widget:addAnchor(one[1], one[2], one[3])
    end
end

-- the sizes and places of the menu's parts: one under the other, or side by
-- side where the window is too short for that (a phone)
local arranged -- what the parts were last sized for
local function arrangeMenu()
    local root = menu:getParent()
    local key = table.concat({ root:getWidth(), root:getHeight(), menu.main:getChildCount(), menu.more:getChildCount(), tostring(buttons.vip ~= nil), tostring(hasRows()) }, ' ')
    if key == arranged then
        return
    end
    arranged = key
    local rows = hasRows()
    local on = rows and root:getHeight() < menuHeight() + 8
    local lines = math.ceil(menu.more:getChildCount() / COLUMNS)
    local row, cell, wide = ROW_HEIGHT, CELL_HEIGHT, CELL_WIDTH
    if on then
        cell = math.min(CELL_HEIGHT, math.floor((root:getHeight() - 4 - HEAD_HEIGHT - MENU_PADDING * 2 - FOOT_HEIGHT) / lines))
        wide = math.min(CELL_WIDTH, math.floor((root:getWidth() - 24 - MENU_PADDING * 2 - SIDE_ROWS - SIDE_GAP) / COLUMNS))
        local vip = buttons.vip and VIP_HEIGHT or 0
        row = math.min(ROW_HEIGHT, math.floor((lines * cell + FOOT_HEIGHT - vip + ROW_GAP) / menu.main:getChildCount()) - ROW_GAP)
    end
    for _, entry in ipairs(menu.main:getChildren()) do
        entry:setHeight(rows and row or 0)
        entry:setVisible(rows)
    end
    menu.foot:getLayout():setCellSize({ width = wide, height = FOOT_HEIGHT - 4 })
    menu.more:getLayout():setCellSize({ width = wide, height = cell })
    for _, entry in ipairs(menu.more:getChildren()) do
        entry.icon:setMarginTop(math.max(1, cell - 54))
        entry.title:setMarginTop(cell < CELL_HEIGHT and 2 or 4)
    end
    if on ~= side then
        side = on
        if on then
            anchor(menu.main, { { AnchorTop, 'sky', AnchorBottom }, { AnchorLeft, 'parent', AnchorLeft } })
            anchor(menu.more, { { AnchorTop, 'main', AnchorTop }, { AnchorLeft, 'main', AnchorRight }, { AnchorRight, 'parent', AnchorRight } })
            anchor(menu.vip, { { AnchorBottom, 'parent', AnchorBottom }, { AnchorHorizontalCenter, 'main', AnchorHorizontalCenter } })
        else
            anchor(menu.main, { { AnchorTop, 'sky', AnchorBottom }, { AnchorLeft, 'parent', AnchorLeft }, { AnchorRight, 'parent', AnchorRight } })
            anchor(menu.more, { { AnchorTop, 'main', AnchorBottom }, { AnchorLeft, 'parent', AnchorLeft }, { AnchorRight, 'parent', AnchorRight } })
            anchor(menu.vip, { { AnchorBottom, 'parent', AnchorBottom }, { AnchorHorizontalCenter, 'parent', AnchorHorizontalCenter } })
        end
        menu.more:setMarginLeft(on and SIDE_GAP or 0)
        menu.more:setMarginTop(on and 0 or 1)
    end
    if on then
        menu.main:setWidth(SIDE_ROWS)
        menu:setSize({ width = MENU_PADDING * 2 + SIDE_ROWS + SIDE_GAP + COLUMNS * wide, height = MENU_PADDING * 2 + HEAD_HEIGHT + lines * cell + FOOT_HEIGHT })
    else
        menu:setSize({ width = MENU_PADDING * 2 + COLUMNS * wide, height = menuHeight() })
    end
end

local function layoutMenu()
    arrangeMenu()
    menu.vip:setVisible(buttons.vip ~= nil)
    for id in pairs(entries) do
        styleEntry(id)
    end
    styleButton()
end

-- beside the right panel, its first row by the button, or as high as it must be
-- to fit
local function placeMenu()
    local root = menu:getParent()
    local y = math.min(holder.button:getY(), root:getHeight() - menu:getHeight() - (side and 2 or 4))
    menu:setPosition({ x = math.max(side and 2 or 4, holder:getX() - menu:getWidth() - 3), y = math.max(side and 2 or 4, y) })
end

local used -- the menu was used: the new player's light goes out

function closeMenu()
    if not menuShows() then
        return
    end
    menu:ungrabMouse()
    menu:hide()
    if g_tooltip then -- (gone first when the game closes)
        g_tooltip.hide()
    end
    g_keyboard.unbindKeyDown('Escape', closeMenu)
    styleButton()
    placeCallout()
end

local function showMenu()
    if not menu or not holder or not g_game.isOnline() then
        return
    end
    used()
    g_tooltip.hide()
    for id in pairs(entries) do
        seen[id] = waitOf(id)
    end
    menu:show()
    menu:raise()
    layoutMenu()
    placeMenu()
    -- a click anywhere else closes it (onMousePress)
    menu:grabMouse()
    g_keyboard.bindKeyDown('Escape', closeMenu)
    placeCallout()
end

function toggleMenu()
    if menuShows() then
        closeMenu()
    else
        showMenu()
    end
end

-- changes come many at once (an area spell kills five monsters of the task):
-- one refresh on the next frame, and of the hidden menu only its dot
local refreshEvent
local function refreshSoon()
    if not refreshEvent then
        refreshEvent = scheduleEvent(function()
            refreshEvent = nil
            if menuShows() then
                layoutMenu()
            else
                styleButton()
            end
        end, 1)
    end
end

-- what an entry of the menu opens, and its tile
local function openEntry(id)
    g_tooltip.hide() -- (a tile's would stay half behind the window it opens)
    local target = ENTRY_OPENS[id]
    open((target and callbacks[target]) and target or id)
end

local function makeMenu()
    menu = g_ui.createWidget('MythosMenu', rootWidget)
    menu:hide()
    -- the mouse is the menu's while it shows: a press outside it closes it (and
    -- on a tile opens that one)
    menu.onMousePress = function(widget, mousePos, mouseButton)
        if widget:containsPoint(mousePos) then
            return false
        end
        closeMenu()
        for id, tile in pairs(tiles) do
            if id ~= 'more' and mouseButton == MouseLeftButton and tile:isVisible() and tile:containsPoint(mousePos) then
                if tile.state:isVisible() and tile.state:containsPoint(mousePos) then
                    toggles[id]()
                else
                    openEntry(id)
                end
            end
        end
        return true
    end
end

local function makeEntry(feature)
    local id = feature.id
    local parent = feature.main and menu.main or feature.foot and menu.foot or menu.more
    local entry = g_ui.createWidget(feature.main and 'MythosMenuRow' or feature.foot and 'MythosMenuFoot' or 'MythosMenuCell', parent)
    entry:setId(id)
    entry.icon:setImageSource(feature.foot and '/images/mythos/foot_' .. feature.icon or ART .. feature.icon .. '32')
    entry.title:setText(tr(not feature.main and feature.short or feature.label))
    entry.onClick = function() openEntry(id) end
    if feature.main then
        entry.switch.onClick = function()
            if toggles[id] then
                toggles[id]()
            end
            return true
        end
        entry.action.onClick = function()
            local action = actions[sourceOf(id)]
            closeMenu()
            if action then
                action.callback()
            end
            return true
        end
    end
    entries[id] = entry
    sortEntries(parent)
    return entry
end

local function makeTiles()
    for _, feature in ipairs(FEATURES) do
        if feature.tile then
            local id = feature.id
            local tile = g_ui.createWidget('MythosMenuTile', holder.block.tiles)
            tile:setId(id)
            tile.icon:setImageSource(ART .. feature.icon .. TILE_ICON)
            -- (the picture makes room for the switch beside it)
            tile.icon:setMarginRight(feature.switch and 7 or 0)
            tile.title:setText(tr(feature.short or feature.label))
            tile.onClick = function()
                used()
                openEntry(id)
            end
            tile.state.onClick = function()
                used()
                if toggles[id] then
                    toggles[id]()
                end
                return true
            end
            -- a right click anywhere on it does the same
            tile.onMouseRelease = function(widget, mousePos, mouseButton)
                if mouseButton == MouseRightButton and toggles[id] and usable(id) and widget:containsPoint(mousePos) then
                    used()
                    toggles[id]()
                    return true
                end
                return widget:isPressed()
            end
            tiles[id] = tile
        end
    end
    tiles.more = g_ui.createWidget('MythosMenuMore', holder.block.tiles)
    tiles.more:setId('more')
    tiles.more.title:setText(tr('More'))
end

-- The directory uses the same registration, optional features and War Room
-- restrictions as the menu. It never executes a quick action.
function atlasAvailable(id)
    return callbacks[id] ~= nil and usable(id)
end

function open(id)
    -- the feature's chip has been read
    closeCallout(id)
    closeMenu()
    if callbacks[id] then
        callbacks[id]()
    end
end

-- id: one of FEATURES; callback opens or closes the feature's window.
-- Returns the feature's button; setOn / setTooltip work on it like on a
-- toolbar button.
function addFeature(id, callback)
    local feature = featureOf(id)
    if not feature or not menu then
        return nil
    end
    -- On the account's war character (modules/game_warroom) the server
    -- answers the War Room's window alone: the other Mythos windows would
    -- open empty, so their entries say why instead. The interface settings
    -- and the fullscreen are the client's own and stay. The bot is the
    -- client's too, but off there (the owner, 2026-11-30: everyone plays
    -- without the bot; game_healbot's setWarLock), and its row says so.
    callbacks[id] = function(...)
        if not usable(id) then
            if modules.game_textmessage then
                local text = tr('In the War Room only its own window works. Go back to your character to use this one.')
                if id == 'healbot' or id == 'autocast' or id == 'loot' then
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
        if id == 'vip' then
            button = menu.vip
            button.onClick = function() open(id) end
        elseif feature.inside then
            -- no entry: the button its module works on stays out of sight
            if not stash then
                stash = g_ui.createWidget('UIWidget', menu)
                stash:setSize({ width = 0, height = 0 })
                stash:setPhantom(true)
                stash:hide()
            end
            button = g_ui.createWidget('UIButton', stash)
        else
            button = makeEntry(feature)
        end
        if id == 'healbot' then
            -- (its small icon of the right panel: out of sight, as its tile
            -- says it all, but for a player who arranged his icons with it;
            -- game_mainpanel's QUIET_BUTTONS). A right click on it turns the
            -- bot on or off
            local main = modules.game_mainpanel
            button = main and main.addToggleButton and main.addToggleButton('breves_healbot', tr(feature.label),
                '/game_healbot/images/button', function() open(id) end, false, 25) or button
            button.onMouseRelease = function(widget, mousePos, mouseButton)
                if not widget:containsPoint(mousePos) or mouseButton == MouseMidButton then
                    return false
                end
                if mouseButton == MouseRightButton and toggles.healbot then
                    toggles.healbot()
                else
                    open(id)
                end
                return true
            end
        end
        buttons[id] = button
        -- the feature module destroys its button on unload
        button.onDestroy = function()
            if buttons[id] == button then
                local entry = entries[id]
                buttons[id], callbacks[id], entries[id] = nil, nil, nil
                -- (the bot's row, when its icon went)
                if entry and entry ~= button and not entry:isDestroyed() then
                    entry:destroy()
                end
                scheduleEvent(refreshSoon, 1)
                scheduleEvent(refreshHubs, 1)
            end
        end
    end
    refreshSoon()
    refreshHubs()
    return button
end

-- ---------------------------------------------------------------- hub

-- The windows that belong together carry each other's pages under their title bar, as
-- Tibia's Cyclopedia does (the pressed page says which window this is, and the
-- title bar names it): the hunts' windows show Hunts | Tasks | Ranking, the
-- challenges' Bosses | Quests | Eventos, with how many bosses are ready,
-- how many quests are open and whether an event is open (their states).
local HUBS = {
    -- (the board, the Hunt Board's paused leaderboard, shows only when its
    -- server turns it on again)
    hunt = { 'rates', 'trail', 'ranking', 'teams', 'board' },
    dare = { 'bosses', 'quests', 'warroom', 'teams' },
}
-- a page of both groups shows the tabs he came by
local HUB_SHARED = { teams = 'hunt' }
-- a page shown by another's tab (the free task is a tab of the Tasks window)
local HUB_ALIAS = { tasks = 'trail' }
local HUB_LABEL = { rates = 'Hunts', trail = 'Tasks', ranking = 'Ranking', board = 'Ranking de caça', bosses = 'Bosses', quests = 'Quests', warroom = 'Events', teams = 'Teams' }
local HUB_TIP = {
    rates = 'Every hunt, with a free TP.',
    trail = 'The free task and the Linked Tasks, with a free teleport to the monster.',
    ranking = 'The week\'s task championship, every task\'s records and your own.',
    board = 'Who kills the most monsters and who makes the most XP in the hour, the day and the month.',
    bosses = 'The bosses and their lever rooms.',
    quests = 'The quests of the map and their harder versions.',
    warroom = 'One event opens every hour: the War Room, the Bomb Arena and football.',
    teams = 'Who looks for a team now, for a hunt, a boss or a quest.',
}
local HUB_COUNT = { bosses = '%s bosses ready for you', quests = '%s quests to do', teams = '%s looking for a team' }
-- the strip and the gap under it: the window grows by this much, so that
-- what it holds keeps its room
local HUB_ROOM = 44
local HUB_TAB_WIDTH = 150 -- BrevesHubTab's

local function hubPage(current)
    return HUB_ALIAS[current] or current
end

local function hubGroup(current)
    local page = hubPage(current)
    if HUB_SHARED[page] then
        return HUB_SHARED[page]
    end
    for group, ids in pairs(HUBS) do
        if table.contains(ids, page) then
            return group
        end
    end
end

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

-- a page opened from another one's tab: its window takes the
-- place of the one that closed, so the tabs stay under the mouse
local function keepPlace(place)
    addEvent(function()
        for window, hub in pairs(hubs) do
            if hub.shown and window:isVisible() then
                local width, height = rootWidget:getWidth(), rootWidget:getHeight()
                -- one he never dragged stays in the middle: the pages have
                -- different widths
                if place.middle then
                    place.x = math.floor((width - window:getWidth()) / 2)
                end
                window:breakAnchors()
                window:setPosition({
                    x = math.max(0, math.min(width - window:getWidth(), place.x)),
                    y = math.max(0, math.min(height - window:getHeight(), place.y)),
                })
                return
            end
        end
    end)
end

-- the tabs of the window's group, made again when it changes
local function buildTabs(window, hub, group)
    if hub.group == group then
        return
    end
    hub.group = group
    for _, tab in pairs(hub.tabs) do
        tab:destroy()
    end
    hub.tabs = {}
    local previous
    for _, id in ipairs(HUBS[group] or {}) do
        local tab = g_ui.createWidget('BrevesHubTab', hub.strip)
        tab:setId('hubTab_' .. id)
        local feature = featureOf(id)
        tab.icon:setImageSource(iconPath(feature and feature.icon or id))
        tab:addAnchor(AnchorVerticalCenter, 'parent', AnchorVerticalCenter)
        if previous then
            tab:addAnchor(AnchorLeft, previous:getId(), AnchorRight)
            tab:setMarginLeft(2)
        else
            tab:addAnchor(AnchorLeft, 'parent', AnchorLeft)
            tab:setMarginLeft(4)
        end
        tab.onClick = function()
            local current = hubs[window]
            if current and id ~= hubPage(current.current) and callbacks[id] then
                local place = window:getPosition()
                place.middle = math.abs(place.x - (rootWidget:getWidth() - window:getWidth()) / 2) <= 2
                hub.hideWindow()
                if HUB_SHARED[id] then
                    HUB_SHARED[id] = hub.group
                end
                -- the Tasks page opens on the free task, as its menu row does
                local target = ENTRY_OPENS[id]
                open((target and callbacks[target]) and target or id)
                keepPlace(place)
            end
        end
        hub.tabs[id] = tab
        previous = tab
    end
end

refreshHubs = function()
    for window, hub in pairs(hubs) do
        local page = hubPage(hub.current)
        if hub.shown then
            window:setText(tr(HUB_LABEL[page] or ''))
        end
        for id, tab in pairs(hub.tabs) do
            local state = states[id]
            local tooltip = tr(HUB_TIP[id])
            tab:setText(tr(HUB_LABEL[id]))
            tab:setChecked(id == page)
            tab:setVisible(callbacks[id] ~= nil or id == page)
            local count = state and state.text
            tab.count:setVisible(count ~= nil and (HUB_COUNT[id] ~= nil or id == 'warroom'))
            if count and HUB_COUNT[id] then
                tab.count:setText(count)
                tab.count:setColor('#60f860')
                tooltip = tooltip .. '\n' .. tr(HUB_COUNT[id], count)
            elseif count and id == 'warroom' then
                -- ABERTO, AO VIVO: the event's word in its colour
                tab.count:setText(count)
                tab.count:setColor(state.color or '#c0c0c0')
            end
            -- the name is centred and the count on the right: a long count
            -- ("AO VIVO" beside "Eventos") widens the tab so they do not meet
            local width = HUB_TAB_WIDTH
            -- (explicitly: the window may be hidden while it is refreshed)
            if tab.count:isExplicitlyVisible() then
                width = math.max(width, 44 + tab:getTextSize().width + 2 * tab.count:getWidth())
            end
            tab:setWidth(width)
            tab:setTooltip(tooltip)
        end
    end
end

-- window: a window of a group; current: its feature id; hideWindow closes it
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
    local hub = { current = current, tabs = {}, strip = strip, shown = false, hideWindow = hideWindow }
    hubs[window] = hub
    connect(window, { onDestroy = function() hubs[window] = nil end })
    local group = hubGroup(current)
    if group then
        buildTabs(window, hub, group)
    end
    setHubShown(window, hub, group ~= nil)
    refreshHubs()
end

-- which page a window is showing now. A page that is in no group (the Tasks
-- window's shop) takes the strip off: the window
-- is on its own then, and its module names it.
function setHubCurrent(window, current)
    local hub = hubs[window]
    if hub then
        hub.current = current
        local group = hubGroup(current)
        if group then
            buildTabs(window, hub, group)
        end
        setHubShown(window, hub, group ~= nil)
        refreshHubs()
    end
end

-- how much taller the strip makes the window now (a module that sets its
-- window's height adds it)
function getHubRoom(window)
    local hub = hubs[window]
    return (hub and hub.shown) and HUB_ROOM or 0
end

-- ---------------------------------------------------------------- what the modules say

-- a short state of a feature: ON / OFF for a switch, the points to spend, how
-- many things wait. `tip` (optional, already in the player's language): what
-- the number counts
function setFeatureState(id, text, color, tip)
    color = color or '#dfdfdf'
    local old = states[id]
    if (old and old.text) == text and (not text or (old.color == color and old.tip == tip)) then
        return
    end
    states[id] = text and { text = text, color = color, tip = tip } or nil
    refreshSoon()
    -- (the hub's tabs show only these features' counts: a Rarity XP gain, once
    -- a rare kill, walked every hub window for nothing)
    if HUB_LABEL[id] then
        refreshHubs()
    end
end

-- what a feature says now, { text, color, tip }, or nil
function getFeatureState(id)
    return states[id]
end

-- the live line of a row, e.g. the Tasks row's monster and kills (nil: none);
-- `short` is used when the row has no room for the whole
function setFeatureLabel(id, text, color, short)
    if labels[id] == text and labelColors[id] == color and shortLabels[id] == short then
        return
    end
    labels[id] = text
    labelColors[id] = color
    shortLabels[id] = text and short or nil
    if id == 'vip' and menu then
        menu.vip.title:setText(text or tr('Mythos VIP'))
    end
    refreshSoon()
end

-- a small button on the right of a row (nil text removes it), e.g. the Tasks
-- row's hunt teleport; `enabled` false greys it, for a cooldown
-- icon: a picture of the atlas, 11 px, drawn before the text ('portal11': the
-- action takes the player somewhere)
function setFeatureAction(id, text, tooltip, callback, enabled, short, icon)
    local old = actions[id]
    if not (text and callback) then
        if not old then
            return
        end
        actions[id] = nil
    elseif old and old.text == text and old.tooltip == tooltip and old.enabled == enabled and old.icon == icon then
        -- the same button: its click runs the newest callback
        old.callback = callback
        return
    else
        actions[id] = { text = text, tooltip = tooltip, callback = callback, enabled = enabled, icon = icon }
    end
    -- (the teleport's countdown ticks every second: a menu that is closed is
    -- drawn when it opens)
    if menuShows() then
        refreshSoon()
    end
end

-- a switch on a row: a click runs `callback`; it is on while the feature's
-- state is ON (the bot, its auto cast)
function setFeatureToggle(id, callback)
    toggles[id] = callback
    refreshSoon()
end

-- a small pill for an entry (nil removes it), e.g. the spins the Roulette has;
-- `short` is its text in a few characters
function setFeatureFlag(id, text, color, short)
    flags[id] = text and { text = text, short = short } or nil
    refreshSoon()
end

-- The lights. A feature that wants a click (an introduction's): it breathes on
-- its tile, or on the button when it has none, and on its entry while the
-- menu is open, until it is turned off. And a new player's, slow and soft on
-- the block of the tiles, until he used the menu once (`used`)
local HIGHLIGHT_MS, HIGHLIGHT_BREATH, NEW_BREATH = 50, 1600, 4200
local USED_KEY = 'mythos_menu_opened'
local highlightEvent, highlightStart
local newcomer = false

local function highlightTick()
    highlightEvent = nil
    local lit = {}
    for id in pairs(highlights) do
        local row = rowOf(id)
        if menuShows() and not (featureOf(row).main and not hasRows()) then
            lit[entries[row] or row] = true
        elseif holder and holder.picture and tiles[row] then
            lit[tiles[row]] = true
        elseif holder then
            lit[holder.button] = true
        end
    end
    local time = g_clock.millis() - highlightStart
    local opacity = 0.06 + 0.24 * (0.5 + 0.5 * math.sin(time / HIGHLIGHT_BREATH * math.pi * 2))
    local slow = 0.5 - 0.5 * math.cos(time / NEW_BREATH * math.pi * 2)
    local function light(widget)
        widget.glow:setVisible(lit[widget] ~= nil)
        widget.glow:setOpacity(opacity)
    end
    if holder then
        light(holder.button)
        holder.light:setVisible(newcomer)
        holder.light:setOpacity(0.08 + 0.72 * slow)
        -- (no tiles: the button alone)
        if newcomer and not holder.picture and not lit[holder.button] then
            holder.button.glow:setVisible(true)
            holder.button.glow:setOpacity(0.22 * slow)
        end
    end
    for _, tile in pairs(tiles) do
        light(tile)
    end
    for _, entry in pairs(entries) do
        light(entry)
    end
    if newcomer or next(highlights) then
        highlightEvent = scheduleEvent(highlightTick, HIGHLIGHT_MS)
    end
end

local function startLights()
    if not highlightEvent then
        highlightStart = highlightStart or g_clock.millis()
        highlightTick()
    end
end

used = function()
    if g_settings.getBoolean(USED_KEY) then
        return
    end
    g_settings.set(USED_KEY, true)
    -- written now: a client that crashes never saves its settings on exit
    g_settings.save()
    newcomer = false
end

function setFeatureHighlight(id, on)
    on = on and true or nil
    if highlights[id] == on then
        return
    end
    highlights[id] = on
    -- (turned off: one more tick puts its light out)
    startLights()
end

-- true when the feature has no entry of its own
function isInside(id)
    local feature = featureOf(id)
    return feature ~= nil and feature.inside ~= nil
end

-- the entry of a feature (nil: none)
function getMenuRow(id)
    return entries[rowOf(id)]
end

-- ---------------------------------------------------------------- the button

-- the size of the tiles' pictures in this window (nil: no room for the tiles)
local function tilePicture()
    return rootWidget:getHeight() >= TILES_FROM and not g_settings.getBoolean(FOLD_KEY) and TILE_ICON or nil
end

-- "Achou um bug?" has its button under the tiles only where the column has room
-- to spare: on a lower window its 32 px folded the Battle list (game_feedback: a tab there)
local TALL_COLUMN, REPORT_ROOM = 1000, 32

local function hasReport()
    return rootWidget:getHeight() >= TALL_COLUMN
end

-- its strip stands over the Store's, also after the other views of the game
-- screen (Ctrl+.) moved the panel's blocks (gameinterface.lua calls it)
function placeButton()
    local main = modules.game_interface and modules.game_interface.getMainRightPanel()
    if not main then
        return
    end
    if not holder then
        holder = g_ui.createWidget('MythosMenuPanel', main)
        makeTiles()
    end
    -- (a phone: on top of the column, which goes on below the screen)
    local store = main:getChildById('mainoptionspanel')
    local top = rootWidget:getHeight() < SHORT_COLUMN
    local picture = tilePicture()
    if top then
        main:moveChildToIndex(holder, 1)
    elseif store then
        local at, mine = main:getChildIndex(store), main:getChildIndex(holder)
        if mine ~= at - 1 then
            main:moveChildToIndex(holder, mine < at and at - 1 or at)
        end
    end
    holder.top, holder.picture = top, picture
    holder.block:setVisible(picture ~= nil)
    if not picture then
        holder.button:setMarginTop(top and 4 or 5)
        holder.panelHeight = top and 30 or 32
    else
        holder.button:setMarginTop(3)
        holder.panelHeight = 3 + 24 + 84 + 3
    end
    -- (a window with no room for the tiles has nothing to fold)
    holder.button.fold:setVisible(rootWidget:getHeight() >= TILES_FROM)
    holder.button.fold.arrow:setImageSource('/images/mythos/fold_' .. (picture and 'open' or 'closed'))
    local report = hasReport()
    holder.reports = report
    holder.report:setVisible(report)
    holder.block:setMarginBottom(1 + (report and REPORT_ROOM or 0))
    holder.panelHeight = holder.panelHeight + (report and REPORT_ROOM or 0)
    if modules.game_feedback and modules.game_feedback.placeEntry then
        modules.game_feedback.placeEntry()
    end
    if modules.game_mainpanel and modules.game_mainpanel.reloadMainPanelSizes then
        modules.game_mainpanel.reloadMainPanelSizes()
    end
    styleButton()
end

-- the arrow on the button: the tiles fold away, and the menu then has them in
-- its big rows (hasRows)
function toggleFold()
    closeMenu()
    g_settings.set(FOLD_KEY, not g_settings.getBoolean(FOLD_KEY))
    placeButton()
end

-- the window grew or shrank: the button's place and the menu's shape follow
local function onResize()
    if not holder or not menu then
        return
    end
    if menuShows() then
        closeMenu()
    end
    if tilePicture() ~= holder.picture or (rootWidget:getHeight() < SHORT_COLUMN) ~= holder.top or hasReport() ~= holder.reports then
        placeButton()
    end
end

local quiet = false -- a game is played over the map: nothing of ours on it

-- ---------------------------------------------------------------- notices

local notice, noticeEvent
local NOTICE_SECONDS = 20
local wrapTo -- the news window's word wrap (below), the notice's too
-- the notices waiting for the "TASK COMPLETA" banner (game_hunttasks
-- TaskCall), which takes the top of the map: { id, text, buttonText, onOpen }
local heldNotices, heldEvent = {}, nil
local shownArgs -- the notice on screen, to hold it again

local function bannerUp()
    local tasks = modules.game_hunttasks
    local call = tasks and tasks.TaskCall
    if call and call.isShown and call.isShown() then
        return true
    end
    -- the boss's room from the door on (his bar comes seconds later)
    if tasks and tasks.TaskBuild and tasks.TaskBuild.inRoom and tasks.TaskBuild.inRoom() then
        return true
    end
    -- a fight's boss bar too (2026-12-07, phases 2 and 4: never a notice in
    -- a fight): a notice held behind the boss's call banner was released a
    -- second after "Enfrentar" hid it, at the start of the fight
    local bosses = modules.game_bosses
    local bar = bosses and bosses.BossBar
    return bar and bar.isShown and bar.isShown() or false
end

local MAX_HELD = 4

local function hold(args)
    -- (the same feature's newer notice takes the older one's place)
    for i = #heldNotices, 1, -1 do
        if heldNotices[i][1] == args[1] then
            table.remove(heldNotices, i)
        end
    end
    heldNotices[#heldNotices + 1] = args
    -- (at most MAX_HELD wait: the oldest goes)
    while #heldNotices > MAX_HELD do
        table.remove(heldNotices, 1)
    end
end

local scheduleRelease

-- the next held notice, once the banner is gone and the corner is free
local function releaseNotices()
    heldEvent = nil
    if #heldNotices == 0 or not g_game.isOnline() then
        return
    end
    if bannerUp() or notice then
        heldEvent = scheduleEvent(releaseNotices, 1000)
        return
    end
    local args = table.remove(heldNotices, 1)
    -- (what it tells of may be over by now: the boss was beaten meanwhile)
    if args[6] and not args[6]() then
        scheduleRelease(100)
        return
    end
    notify(unpack(args, 1, 10))
end

scheduleRelease = function(ms)
    if not heldEvent and #heldNotices > 0 then
        heldEvent = scheduleEvent(releaseNotices, ms or 1000)
    end
end

function hideNotice()
    if noticeEvent then
        removeEvent(noticeEvent)
        noticeEvent = nil
    end
    if notice then
        notice:destroy()
        notice = nil
    end
    shownArgs = nil
    scheduleRelease(1500)
end

local function dropHeldNotices()
    heldNotices = {}
    if heldEvent then
        removeEvent(heldEvent)
        heldEvent = nil
    end
end

-- the map's bottom right (the HUD kit, 2026-12-07: the owner's "pode seguir
-- com a A"; it was under the boss's chip, top right, and stacked with it)
function placeNotice()
    if not notice or notice:isDestroyed() then
        return
    end
    -- (over a rare find's cards, game_raritybonus, which take that corner)
    local loot = modules.game_raritybonus
    notice:setMarginBottom((loot and loot.cardsHeight and loot.cardsHeight() or 0) + 8)
end

-- the banner came: the notice on screen waits with the others (it would
-- sit on the banner's right end)
function holdNotices()
    if notice and shownArgs then
        local args = shownArgs
        hideNotice()
        hold(args)
    end
    scheduleRelease(1000)
end

-- a small notice in the corner of the game screen with a button that opens
-- the feature `id` (onOpen replaces the entry's own action) and, optionally,
-- a picture (`picture`: an item's id or an outfit); it closes by itself and never takes
-- the focus from the game. While the "TASK COMPLETA"
-- banner is up it waits, and shows when the banner has gone. `still`: a
-- function that says it is still true, asked before a wait ends and every
-- second on screen. `laterText`, `onLater`: a second choice in the place of
-- "Later" (false: none, a notice only to read). `seconds`: something happens
-- when its line ends (the team finder's teleport), so it lasts that long and
-- never waits for the one on screen, which comes back after it. `accent`: a
-- colour for its title and its edge, which blinks as it comes (an event that
-- opened, over in a minute or two)
function notify(id, text, buttonText, onOpen, picture, still, laterText, onLater, seconds, accent)
    local root = modules.game_interface and modules.game_interface.getRootPanel()
    if not root or not g_game.isOnline() then
        return
    end
    if bannerUp() then
        hold({ id, text, buttonText, onOpen, picture, still, laterText, onLater, seconds, accent })
        scheduleRelease(1000)
        return
    end
    -- one at a time (2026-12-07, phase 4 of the interface: the server's
    -- introductions and phase 2's deadline warnings share this corner): a
    -- notice of another feature waits for the one on screen to close; the
    -- same feature's newer one still takes its place
    if notice and shownArgs and shownArgs[1] ~= id then
        if not seconds then
            hold({ id, text, buttonText, onOpen, picture, still, laterText, onLater, nil, accent })
            return
        end
        holdNotices()
    end
    if notice then
        if noticeEvent then
            removeEvent(noticeEvent)
            noticeEvent = nil
        end
        notice:destroy()
        notice = nil
    end
    shownArgs = { id, text, buttonText, onOpen, picture, still, laterText, onLater, seconds, accent }
    -- a HudNotice of the HUD kit (data/styles/60-hud.otui; the owner,
    -- 2026-12-07: "um pouco mais sofisticado", "pode seguir com a A"): a
    -- picture when the caller has one, the title (the text's first line when
    -- it has two), the sentence, the action, the quiet "Depois", the timer
    notice = g_ui.createWidget('HudNotice', root)
    notice:addAnchor(AnchorBottom, 'gameMapPanel', AnchorBottom)
    notice:addAnchor(AnchorRight, 'gameMapPanel', AnchorRight)
    notice:setMarginRight(8)
    placeNotice()
    local outfit = type(picture) == 'table' and picture or nil
    local item = not outfit and tonumber(picture) or nil
    local art = item and PrizeReel and PrizeReel.picture(item)
    if outfit then
        -- (the item's empty cell keeps the place)
        notice.creature:setOutfit(outfit)
        notice.creature:setVisible(true)
    elseif art then
        notice.picture:setImageSource(art)
    elseif item and item > 0 then
        notice.picture:setItemId(item)
    else
        notice.picture:setVisible(false)
        notice.picture:setWidth(0)
        notice.title:setMarginLeft(0)
    end
    local title, body = tostring(text):match('^(.-)\n(.*)$')
    if not title then
        -- one paragraph: the sentence alone, in the title's place
        title, body = '', tostring(text)
        notice.title:setHeight(0)
        notice.text:setMarginTop(0)
        notice.text:setColor('#dfdfdf')
    end
    -- (lines from wrapTo, 2026-12-07: the engine's own wrap lost a word at
    -- some breaks, "Rarity XP e mais." came out "Rarity XP / mais.")
    local width = notice:getWidth() - notice:getPaddingLeft() - notice:getPaddingRight() - notice.picture:getWidth() - notice.title:getMarginLeft() - 2
    local function wrapped(label, words)
        local lines = {}
        for paragraph in (words .. '\n'):gmatch('(.-)\n') do
            lines[#lines + 1] = wrapTo(label, paragraph, width)
        end
        return table.concat(lines, '\n')
    end
    if title ~= '' then
        notice.title:setText(wrapped(notice.title, title))
        notice.title:setHeight(notice.title:getTextSize().height)
    end
    notice.text:setText(wrapped(notice.text, body))
    local textHeight = body ~= '' and notice.text:getTextSize().height or 0
    notice.text:setHeight(textHeight)
    -- (the box's own paddings, the buttons' row and a 4 px gap: never a line
    -- of a four-line introduction under the buttons; the picture's height at
    -- least)
    local words = notice.title:getHeight() + notice.text:getMarginTop() + textHeight
    notice:setHeight(notice:getPaddingTop() + math.max(words, (outfit or item and item > 0) and 32 or 0) + 4 + notice.go:getHeight() + notice:getPaddingBottom())
    if accent then
        notice.title:setColor(accent)
        notice.timer:setBackgroundColor(accent)
        notice:setBorderWidth(2)
        local card = notice
        for i = 0, 6 do
            scheduleEvent(function()
                if not card:isDestroyed() then
                    card:setBorderColor(i % 2 == 0 and accent or '#ffffff')
                end
            end, i * 300)
        end
    end
    notice.go:setText(buttonText or tr('Open'))
    notice.go.onClick = function()
        hideNotice()
        if onOpen then
            onOpen()
        else
            open(id)
        end
    end
    notice.later:setText(laterText or tr('Later'))
    notice.later:setVisible(laterText ~= false)
    if laterText then
        notice.later:setColor('#c0c0c0') -- a choice, not the quiet way out
    end
    notice.later.onClick = function()
        hideNotice()
        if onLater then
            onLater()
        end
    end
    -- its timer: one update a second, the line shortening to the left
    local inner = notice:getWidth() - 6
    local whole = seconds or NOTICE_SECONDS
    local left = whole
    notice.timer:setWidth(inner)
    noticeEvent = cycleEvent(function()
        left = left - 1
        if left <= 0 or not notice or still and not still() then
            hideNotice()
            return
        end
        notice.timer:setWidth(math.floor(inner * left / whole))
    end, 1000)
end

-- ---------------------------------------------------------------- news window

-- the delayed first showing of the news window (see onGameStart)
local newsEvent
local newsAll = false -- the window lists every row (its "See all")
local firstLogin = false -- the server opened the outfit window at login
local measureLabel -- a hidden label that measures the news rows' lines (wrapTo)

function hideNews()
    if measureLabel and not measureLabel:isDestroyed() then
        measureLabel:destroy()
    end
    measureLabel = nil
    if newsEvent then
        removeEvent(newsEvent)
        newsEvent = nil
    end
    if newsWindow then
        newsWindow:destroy()
        newsWindow = nil
    end
end

-- the rows the window can list: those of this client with news
local function newsRows()
    local rows = {}
    for _, feature in ipairs(FEATURES) do
        if feature.news and (not feature.browserOnly or g_platform.isBrowser()) and not (feature.optional and not callbacks[feature.id]) then
            rows[#rows + 1] = feature
        end
    end
    return rows
end

-- the newest rows first (a higher `since`), at most NEWS_ROWS; with
-- `after`, only rows newer than that version
local function newestRows(after)
    local rows = {}
    for index, feature in ipairs(newsRows()) do
        if (feature.since or 0) > (after or -1) then
            rows[#rows + 1] = { feature = feature, index = index }
        end
    end
    table.sort(rows, function(a, b)
        local x, y = a.feature.since or 0, b.feature.since or 0
        if x ~= y then
            return x > y
        end
        return a.index < b.index
    end)
    local list = {}
    for i = 1, math.min(NEWS_ROWS, #rows) do
        list[i] = rows[i].feature
    end
    return list
end

local fillNews

-- The text broken into lines that fit `width` in `label`'s font, word by
-- word. (The engine's own wrap let a line run past the width after some
-- breaks - "um de cada porta, abrem o" was cut at "abre" - so the news rows
-- get their lines from here; the engine then only follows the newlines.)
wrapTo = function(label, text, width)
    if not measureLabel or measureLabel:isDestroyed() then
        measureLabel = g_ui.createWidget('Label', rootWidget)
        measureLabel:hide()
        measureLabel:setTextAutoResize(true)
    end
    measureLabel:setFont(label:getFont())
    local lines, line = {}, ''
    for word in tostring(text):gmatch('%S+') do
        local candidate = line == '' and word or (line .. ' ' .. word)
        measureLabel:setText(candidate)
        if line ~= '' and measureLabel:getTextSize().width > width then
            lines[#lines + 1] = line
            line = word
        else
            line = candidate
        end
    end
    lines[#lines + 1] = line
    return table.concat(lines, '\n')
end

-- the window fits its rows (a row as tall as its text), up to its size in
-- the otui; the rest scrolls
local NEWS_MAX_HEIGHT = 440
local function fitNews()
    if not newsWindow or newsWindow:isDestroyed() then
        return
    end
    local list = newsWindow.rows
    local total = 0
    for _, row in ipairs(list:getChildren()) do
        -- wrapped at the width the row has now
        row.text:setText(wrapTo(row.text, row.newsText or row.text:getText(), row.text:getWidth() - 2))
        local height = math.max(44, row.text:getY() - row:getY() + row.text:getHeight() + 8)
        row:setHeight(height)
        total = total + height + 4
    end
    local height = newsWindow:getHeight() - list:getHeight() + total + 4
    newsWindow:setHeight(math.max(200, math.min(NEWS_MAX_HEIGHT, height)))
end

-- every row, or the newest (`after`: only those newer than it)
function fillNews(after)
    local list = newsWindow.rows
    list:destroyChildren()
    for _, feature in ipairs(newsAll and newsRows() or newestRows(after)) do
        local row = g_ui.createWidget('BrevesNewsRow', list)
        row.icon:setImageSource(ART .. feature.icon .. '32')
        row.name:setText(tr(feature.label))
        row.newsText = tr(feature.news)
        row.text:setText(row.newsText)
        row.open.onClick = function()
            hideNews()
            open(feature.id)
        end
        row.open:setEnabled(callbacks[feature.id] ~= nil)
    end
    newsWindow.allButton:setText(newsAll and tr('Only the newest') or tr('See all'))
    -- once the texts have wrapped
    scheduleEvent(fitNews, 20)
end

-- `after`: the version the player saw (the rows newer than it); nil: the
-- newest rows
function showNews(after)
    hideNews()
    -- its buttons open game windows: never on the login screen
    if not g_game.isOnline() then
        return
    end
    newsAll = false
    newsWindow = g_ui.createWidget('BrevesNewsWindow', rootWidget)
    newsWindow:setHeight(NEWS_MAX_HEIGHT)
    newsWindow.allButton.onClick = function()
        newsAll = not newsAll
        newsWindow:setHeight(NEWS_MAX_HEIGHT)
        fillNews(after)
    end
    fillNews(after)
    newsWindow:raise()
    newsWindow:focus()
end

-- the server opens the outfit window at a character's first login
-- (lastlogin 0): that login gets no news window
local function onOutfitWindow()
    firstLogin = true
end

-- ---------------------------------------------------------------- the chip

-- a feature's chip (the new rates) over the map's bottom left: it stays until
-- the player closes it (x) or opens the feature (a click on it or in the menu)
local callout, calloutId, calloutClose

placeCallout = function()
    if not callout then
        return
    end
    local map = modules.game_interface and modules.game_interface.getMapPanel()
    if quiet or not map or not entries[calloutId] then
        callout:hide()
        return
    end
    -- (over the action bars, which lie on the map in the wide view)
    local bottom = map:getY() + map:getHeight()
    local bars = modules.game_interface.getBottomActionPanel()
    if bars and bars:isVisible() then
        bottom = math.min(bottom, bars:getY())
    end
    callout:show()
    callout:raise()
    callout:setPosition({ x = map:getX() + 8, y = bottom - callout:getHeight() - 8 })
end

-- the "Achou um bug?" button (nil on a lower window: game_feedback shows its tab)
function getReportButton()
    return holder and holder.reports and holder.report or nil
end

function isMapQuiet()
    return quiet
end

-- a boss, a banner, a card table or a match has the map (game_updatenotes)
function isMapBusy()
    return quiet or bannerUp()
end

-- true while a card table or a match has the map (game_truco, game_poker,
-- game_minigame/football.lua): the chip would lie over the keys they show
function quietMap(on)
    quiet = on and true or false
    placeCallout()
end

-- closes the chip of feature `id` (any when nil) and runs its onClose
closeCallout = function(id)
    if not callout or (id and rowOf(id) ~= calloutId) then
        return
    end
    local onClose = calloutClose
    local map = modules.game_interface and modules.game_interface.getMapPanel()
    if map then
        disconnect(map, { onGeometryChange = placeCallout })
    end
    callout:destroy()
    callout, calloutId, calloutClose = nil, nil, nil
    if onClose then
        onClose()
    end
end

-- gone without having been read (logout): onClose does not run
local function dropCallout()
    calloutClose = nil
    closeCallout()
end

-- the chip of feature `id` (the HUD kit, 2026-12-07): a quiet label and its
-- value; a click opens the feature, its x closes it; onClose runs once it is
-- closed or the feature is opened
function point(id, label, value, onClose)
    -- a character's first login shows the outfit window alone (the owner,
    -- 2026-12-06): no chip either; it comes at the next login, unseen
    if firstLogin then
        return
    end
    id = rowOf(id)
    local root = modules.game_interface and modules.game_interface.getRootPanel()
    local map = modules.game_interface and modules.game_interface.getMapPanel()
    if not root or not map or not entries[id] then
        return
    end
    dropCallout()
    callout = g_ui.createWidget('BrevesCallout', root)
    calloutId, calloutClose = id, onClose
    callout.label:setText(label)
    callout.value:setText(value or '')
    callout:setWidth(callout:getPaddingLeft() + callout.label:getTextSize().width + 6 + callout.value:getTextSize().width + 8 + callout.closeButton:getWidth() + callout:getPaddingRight())
    callout.onClick = function()
        open(id)
    end
    callout.closeButton.onClick = function()
        g_tooltip.hide()
        closeCallout(id)
        return true
    end
    connect(map, { onGeometryChange = placeCallout })
    placeCallout()
end

function hidePoint(id)
    if not id or rowOf(id) == calloutId then
        dropCallout()
    end
end

-- ---------------------------------------------------------------- the module

-- the browser's full screen: the game keys stop being the browser's
local function toggleFullscreen()
    g_window.setFullscreen(not g_window.isFullscreen())
end

local function onGameStart()
    placeButton()
    if g_platform.isBrowser() then
        addFeature('fullscreen', toggleFullscreen)
    end
    newcomer = not g_settings.getBoolean(USED_KEY)
    if newcomer then
        startLights()
    end
    local seenNews = g_settings.getNumber('breves_news_version')
    if seenNews < NEWS_VERSION then
        g_settings.set('breves_news_version', NEWS_VERSION)
        -- written now: a client that crashes never saves its settings on exit
        g_settings.save()
        -- after the feature modules added their entries; kept, so a logout
        -- before it fires cancels it (hideNews). Not for a new character
        -- (the outfit window came) nor a client that never saw any news
        -- (seenNews 0: a new player), and only with a row newer than that
        newsEvent = scheduleEvent(function()
            newsEvent = nil
            if seenNews > 0 and not firstLogin and #newestRows(seenNews) > 0 then
                showNews(seenNews)
            end
        end, 2500)
    end
end

local function onGameEnd()
    closeMenu()
    newcomer = false
    seen = {}
    firstLogin = false
    hideNews()
    hideNotice()
    dropHeldNotices()
    dropCallout()
end

function init()
    g_ui.importStyle('brevespanel')
    makeMenu()
    placeButton()
    connect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd, onOpenOutfitWindow = onOutfitWindow })
    connect(rootWidget, { onGeometryChange = onResize })
    if g_game.isOnline() then
        onGameStart()
    end
end

function terminate()
    disconnect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd, onOpenOutfitWindow = onOutfitWindow })
    disconnect(rootWidget, { onGeometryChange = onResize })
    onGameEnd()
    if refreshEvent then
        removeEvent(refreshEvent)
        refreshEvent = nil
    end
    if highlightEvent then
        removeEvent(highlightEvent)
        highlightEvent = nil
    end
    -- the bot's icon is the right panel's: it goes with this module
    local bot = buttons.healbot
    if bot and not bot:isDestroyed() then
        bot:destroy()
    end
    menu:destroy()
    menu = nil
    if holder then
        holder:destroy()
        holder = nil
    end
    entries, tiles, buttons, callbacks, actions, flags, highlights = {}, {}, {}, {}, {}, {}, {}
    stash = nil
end
