-- Mythos bar: the server's own systems in a bar under the game screen, just
-- above the spell bar. It cannot be closed; it lies over the bottom of the
-- map, so it covers as little as it can.
--
-- The bar holds the doors of the game's loop (the owner, 2026-12-03: "muita,
-- muita, muita informação" on the old bar): Mythos, Caçar, Desafiar and
-- Evoluir, and the VIP box after them. Mythos opens its window; each of the
-- other three opens a small menu over the bar with its windows (icon, name,
-- the row's badge and quick action), and a click on one opens it. The tools
-- (Heal Bot, Interface, Wiki, Fullscreen) are icons of the right-side panel
-- (game_mainpanel), where the client's own tools are.
--
-- The feature modules register their row with addFeature() and get back the
-- button, which they use like the old toolbar button (setOn, setTooltip).
-- Badges (setFeatureState), names (setFeatureLabel), quick actions
-- (setFeatureAction), pills (setFeatureFlag) and highlights reach the row in
-- its menu and the door it is behind. point() puts a row's chip over the
-- map's bottom left (the new rates).
--
-- Not every feature has a row of its own (inside): the Auto Loot opens from
-- the Heal Bot's Loot page, and the free task is shown by the Tasks row,
-- whose window has it as a tab. Their modules still call addFeature and
-- setFeatureState as before.

-- The news window (Novidades). The owner, 2026-12-06 (Phase 1, "silenciar e
-- limpar"): a new character never gets it (its first login is the outfit
-- window alone); a returning player gets it only when a row is newer than
-- what he saw, at most NEWS_ROWS rows, newest first. A row is new while its
-- `since` (the NEWS_VERSION that added or rewrote it) is above the version
-- the player saw; rows with no `since` are old. The "?" of the bar opens it
-- any time, with "See all" for every row.
local NEWS_VERSION = 19
local NEWS_ROWS = 3

-- rows are shown in this order in their menu, whatever order the modules
-- load in
local FEATURES = {
    { id = 'vip', group = 'vip', label = 'Mythos VIP', icon = 'vip',
      news = 'Mythos VIP: +10%% experience, loot and training, the Fusca, Uno and Gol mounts and more. The row shows your days left and opens the Store.' },
    -- MYTHOS: the day's contract (game_mythos), a door with no menu
    -- (named Today since 2026-12-06, D1 of Phase 1: the door reads HOJE and
    -- opens the page called Hoje; "Mythos" stays the server's, the VIP's and
    -- the coins' name)
    { id = 'mythos', group = 'today', label = 'Today', short = 'Today', icon = 'trail', primary = true,
      -- (2026-12-07, Phase 2: the list of what waits; the contract is off,
      -- the owner: "o contrato só complica")
      tip = 'What expires and what waits for you, your chests, the season and your achievements.',
      -- what the door's badge counts (C5 of 2026-12-06: each badge says
      -- what its number is): the contract, or the chests waiting
      badgeTip = 'Goals of the contract of the day done, of 3; or the chests waiting to be opened.',
      -- (2026-12-07: rewritten for the list of what waits, so new again)
      since = 19,
      news = 'The first door of the bar: what of yours expires or waits for you, the most urgent first, each with a button that takes you there. And your chests, the season and your achievements.' },
    -- HUNT
    { id = 'rates', group = 'hunt', label = 'Hunts', icon = 'teleport', primary = true,
      tip = 'Every hunt, with a free TP.',
      news = 'Every hunt in one list: the XP and loot rate of each monster, which change every hour, and a TP to its hunt every 5 seconds.' },
    -- (ids of the names they had: the daily task and the Hunter's Trail. The
    -- row shows the free task while one runs, else the Linked Tasks' step)
    { id = 'trail', group = 'hunt', label = 'Tasks', icon = 'tasks',
      tip = 'The free task and the Linked Tasks, with a free teleport to the monster.',
      badgeTip = 'Kills of your task', clockTip = 'Time left on your task',
      news = 'Linked Tasks: the hunt monsters in order, from the weakest to the strongest, with a bonus every 5 steps.' },
    { id = 'tasks', group = 'hunt', label = 'Free Task', short = 'Task', icon = 'tasks', inside = 'trail',
      tip = 'Go hunt: free teleport to the monster.',
      badgeTip = 'Kills of your task', clockTip = 'Time left on your task',
      since = 16,
      news = 'You pick the monster and the difficulty: Normal, Hard or Insane. On the way you choose bonuses, and a boss with prizes waits at the end.' },
    -- (`optional`: the server can switch it off, game_huntboard's setBoardOn;
    -- with no row the news window leaves it out)
    -- the task ranking (game_taskranking; the owner, 2026-12-06: "um
    -- leaderboard das tasks, onde você chegou"): the Hunt door's third page
    -- since the Hunt Board's coin race was paused
    { id = 'ranking', group = 'hunt', label = 'Ranking', icon = 'board',
      tip = 'The week\'s task championship, every task\'s records and your own.',
      since = 19,
      news = 'Ranking: the week\'s championship of the tasks. Each task scores its medal (Gold 3, Silver 2, Bronze 1) and each server record you hold +2. Also the records of every monster and your own.' },
    -- (from the hunt's portal straight to the temple: game_hunttasks)
    { id = 'home', group = 'hunt', label = 'Back to town', short = 'Town', icon = 'home',
      tip = 'From a protected area to the temple, free.' },
    -- (no news row since 2026-12-06: its coin race is paused on the server)
    { id = 'board', group = 'hunt', label = 'Leaderboard', short = 'Ranking de caça', icon = 'board', optional = true },
    -- CHALLENGE
    { id = 'bosses', group = 'dare', label = 'Bosses', icon = 'bosses',
      tip = 'The bosses and their lever rooms.',
      badgeTip = 'Bosses you can fight now.',
      news = 'The bosses of the official quests, each in its own lever room: pick one, go there with your team and pull the lever. A win tells your time, your record and the record of the week.' },
    { id = 'quests', group = 'dare', label = 'Quests', icon = 'quests',
      tip = 'The quests of the map and their harder versions.',
      badgeTip = 'Quests you can do now.',
      news = 'The quests of the teleport room, each with what it gives and a teleport to its start, and the harder versions of the Pits of Inferno and the Inquisition (Infernal and Abissal).' },
    -- (the id is still the War Room's, which this row first was. It opens
    -- game_minigame's Eventos window.)
    { id = 'warroom', group = 'dare', label = 'Eventos', short = 'Eventos', icon = 'war',
      tip = 'One event opens every hour: the War Room, the Bomb Arena and football.',
      badgeTip = 'An event is open now.',
      since = 16,
      news = 'One opens every hour, in turn: the War Room (everyone with the same level and items), the Bomb Arena and football, each with a prize in gold. And Truco, at the tavern tables.' },
    -- EVOLVE: where what was earned is spent
    -- (the Roulette's row has "My bonuses" and the Upgrade as pages of its
    -- window)
    { id = 'bonus', group = 'grow', label = 'Roulette', icon = 'bonus',
      tip = 'New bonuses for your rare items.',
      badgeTip = 'It pays the Roulette; it comes from rare monsters and chests.',
      news = 'New bonuses for your rare items, paid with Rarity XP, and the Upgrade to a better grade.' },
    -- (a page of the Roulette's window: nobody looked for it there)
    { id = 'mybonuses', group = 'grow', label = 'My bonuses', icon = 'mybonuses',
      tip = 'Everything your rare items give you, added up.' },
    { id = 'chests', group = 'grow', label = 'Chests', icon = 'chests',
      tip = 'Your chests, what each one can give and what brings the next.' },
    { id = 'rarity', group = 'grow', label = 'Market', short = 'Market', icon = 'market',
      badgeTip = 'Rare items put on sale since you last looked.',
      news = 'Buy and sell the rarity items that drop from monsters, paid with the gold in your bank.' },
    -- the board of the build (game_trama); it took the Ascens\227o's row
    -- (2026-12-07): the row comes only when the server answers opcode 140
    { id = 'trama', group = 'grow', label = 'Opus', short = 'Opus', icon = 'trama',
      tip = 'Your build: spend points on bonuses.',
      badgeTip = 'Points to spend.',
      since = 18,
      news = 'The Opus: one board for every vocation. Spend points on the lines around a bonus and it turns on. Free to change, three saved builds.' },
    -- (a page of the Mythos window. Out on 2026-12-23, back the next day: the
    -- owner, "Volta ela")
    { id = 'maestria', group = 'grow', label = 'Maestria', short = 'Maestria', icon = 'maestria',
      tip = 'Permanent bonuses bought with gold.',
      news = 'Maestria: four tracks of ten ranks bought with gold. Each rank is a small bonus for good: loot, experience, rare monsters or a cheaper Roulette.' },
    -- (the game's own window: nobody found it behind a right click)
    { id = 'outfit', group = 'grow', label = 'Outfit and mount', short = 'Outfit', icon = 'outfit',
      tip = 'Your clothes, their colours, the addons and the mount.' },
    { id = 'taskshop', group = 'grow', label = 'Shop', icon = 'taskshop',
      badgeTip = 'The currency of the Shop; it comes from tasks, bosses on Hard or Insane and the War Room.',
      news = 'Hunt Points buy XP potions, rarity scrolls, Rarity XP, Mythos Coins and more. Bosses and the War Room pay Hunt Points too.' },
    -- TOOLS: settings, not places to go: icons of the right-side panel
    { id = 'healbot', group = 'tools', label = 'Heal Bot', short = 'Bot', icon = 'healbot',
      tip = 'Right click: turn it on or off.',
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

-- the doors, left to right. `row`: the door opens that row's window itself;
-- else it opens the menu of its group. `badges`: the rows whose badge the
-- door shows, the first that has one (what needs the player first)
local DOORS = {
    { id = 'today', label = 'Today', icon = 'trail', row = 'mythos', badges = { 'mythos' } },
    { id = 'hunt', label = 'Hunt', icon = 'rates', badges = { 'trail', 'rates', 'board' } },
    { id = 'dare', label = 'Dare', icon = 'bosses', badges = { 'warroom', 'bosses', 'quests' } },
    { id = 'grow', label = 'Evolve', icon = 'rarity', badges = { 'trama', 'rarity', 'bonus', 'taskshop', 'maestria' } },
}

-- the right-side panel's icons of the tools (20x20, normal and pressed side
-- by side) and their place among the panel's buttons
local TOOL_ICON = {
    healbot = '/game_healbot/images/button',
    messages = '/game_brevespanel/images/panel_messages',
    wiki = '/game_wiki/images/button',
    fullscreen = '/game_brevespanel/images/panel_fullscreen',
}
local TOOL_INDEX = { healbot = 25, messages = 26, wiki = 27, fullscreen = 28 }

-- a menu row that opens another of its group's windows than its own: the
-- Tasks row opens the free task's page (its window has the Linked Tasks as
-- a tab); open('trail') from elsewhere still opens the Linked Tasks
local ENTRY_OPENS = { trail = 'tasks' }

local panel, newsWindow
local buttons = {} -- row id -> its button: a menu row, a hidden one (inside) or a right panel icon (tools)
local callbacks = {}
local states = {}
local toggles = {}
local labels = {} -- per-row text that replaces the feature name
local labelColors = {} -- row id -> the color of its text (labels)
local actions = {} -- row id -> { text, tooltip, enabled, callback }: a small button on the row
local flags = {} -- row id -> { text, color, short }: a pill on the row's door
local highlights = {} -- row id -> true: the door's gold light breathes
local shortLabels = {} -- row id -> its label in short (setFeatureLabel)
local tools = {} -- row id -> true: its button is in the right panel
local doors = {} -- door id -> its button in the bar
local menus = {} -- door id -> its menu (a child of the root widget)
local openMenu -- the door id whose menu shows
local vipHolder -- the VIP button's box in the bar
local stash -- holds, out of sight, the buttons of the features with no row (inside, mythos)
local hubs = {} -- window -> { current, group, tabs, strip, shown }: the pages of a door (attachHub)
local refreshHubs
local refreshDoorsSoon
local placeCallout, closeCallout -- the callout over a door (point)

local DOOR_SPACING = 6 -- between the doors (otui)
local VIP_MIN_WIDTH = 64 -- the gold VIP button with a short text
local VIP_ICON_ONLY = 52 -- the gold VIP button with its crown alone
local MENU_PADDING = 6 -- the menu's frame and the room inside it (otui)
local ENTRY_HEIGHT = 38 -- a row of a menu (otui)
local ENTRY_SPACING = 1
local MENU_MIN_WIDTH = 168
-- short of room, the doors give up their names in this order (the name in
-- the tooltip; icon and badge stay), the contract's first (AGENTS.md)
local COLLAPSE_ORDER = { 'today', 'grow', 'dare', 'hunt' }
local named = {} -- door id -> false when it shows no name (resize)
local vipHidden = false -- the VIP button left out: the last step (resize)

-- the rows that work on a war character (addFeature); the Heal Bot and its
-- loot are not among them: everyone plays there without the bot
local WAR_ROWS = { warroom = true, trama = true, messages = true, fullscreen = true }

local function featureOf(id)
    for index, feature in ipairs(FEATURES) do
        if feature.id == id then
            return feature, index
        end
    end
end

local function doorInfo(id)
    for _, door in ipairs(DOORS) do
        if door.id == id then
            return door
        end
    end
end

-- the row that stands for a feature: its own, or the one it opens from
local function rowOf(id)
    local feature = featureOf(id)
    return feature and feature.inside or id
end

-- the door a feature is behind (nil: a tool or the VIP)
local function doorOf(id)
    local feature = featureOf(rowOf(id))
    return feature and doorInfo(feature.group) and feature.group or nil
end

local function onWarCharacter()
    local war = modules.game_warroom
    return war and war.isWarCharacter and war.isWarCharacter() or false
end

-- the row whose name, badge and action a menu row shows: the Tasks row shows
-- the free task while one runs (its label or teleport), else the Linked Tasks
local function sourceOf(id)
    if id == 'trail' and (labels.tasks or actions.tasks) then
        return 'tasks'
    end
    return id
end

-- the text color of a row: its label's (setFeatureLabel), else the plain one
local function labelColor(id)
    if labels[id] and labelColors[id] then
        return labelColors[id]
    end
    local feature = featureOf(id)
    return id == 'vip' and '#fff4d8' or (feature and feature.primary and '#ffe7b0') or '#e6e0f2'
end

-- Names in server messages are still the protocol's original icon names.
local ATLAS_ICONS = {
    trail = 'compass', rates = 'dragon', teleport = 'portal', tasks = 'scroll',
    board = 'trophy', bosses = 'demon', quests = 'scroll', war = 'banner',
    bonus = 'wheel', mybonuses = 'crystal', market = 'forge', trama = 'book', taskshop = 'purse', chests = 'gold', home = 'compass', outfit = 'banner',
    rarity = 'crystal', vip = 'laurel', maestria = 'laurel',
}

local function iconPath(name)
    if ATLAS_ICONS[name] then
        return '/images/mythos/atlas/' .. ATLAS_ICONS[name] .. '16'
    end
    return '/game_brevespanel/images/' .. name
end

-- "Roulette: Roulette" read as a mistake: the label only when it says more
-- "0/50: kills of your task"; a badge that is a clock says what time it is
local function badgeWords(feature, text)
    text = tostring(text)
    local tip = feature.clockTip and text:find('%d:%d') and feature.clockTip or feature.badgeTip
    return text .. ': ' .. tr(tip)
end

local function rowTooltip(id)
    local feature = featureOf(id)
    local src = sourceOf(id)
    local name = tr(feature.label)
    local tooltip = (labels[src] and labels[src] ~= name) and (name .. ': ' .. labels[src]) or name
    local state = states[src]
    if state and state.text and tools[id] then
        tooltip = tooltip .. ' (' .. state.text .. ')'
    end
    if feature.tip then
        tooltip = tooltip .. '\n' .. tr(feature.tip)
    end
    -- what its badge's number is (2026-12-06: a bare "0/3" or "22" said
    -- nothing to a new player)
    -- a module's own words for what its badge counts now replace the fixed
    -- badgeTip (the Hoje door: the things that wait, 2026-12-07, Phase 2)
    if state and state.tip and not tools[id] then
        tooltip = tooltip .. '\n' .. state.tip
    elseif state and state.text and feature.badgeTip and not tools[id] then
        tooltip = tooltip .. '\n' .. badgeWords(feature, state.text)
    end
    if onWarCharacter() and not WAR_ROWS[id] then
        tooltip = tooltip .. '\n' .. tr('In the War Room only its own window works. Go back to your character to use this one.')
    end
    return tooltip
end

local function refreshBadge(id)
    local button = buttons[id]
    if not button then
        return
    end
    button:setTooltip(rowTooltip(id))
    if tools[id] or not button.badge then
        return
    end
    local badge = button.badge
    local src = sourceOf(id)
    local state = states[src]
    if state then
        badge:setText(state.text)
        badge:setColor(state.color)
        badge:setBackgroundColor('#00000080')
        badge:setPhantom(toggles[src] == nil)
        badge:setBorderWidth(toggles[src] and 1 or 0)
        badge:setTooltip(toggles[src] and tr('Click to turn it on or off') or '')
        badge.onClick = function()
            if toggles[src] then
                toggles[src]()
            end
            return true
        end
        badge:show()
    else
        badge:hide()
    end
end

-- a menu row: its name, then what its module wrote over it (the task's
-- monster and kills) in its colour, its badge and its quick action on the
-- right; returns how wide it wants to be
local iconRoom -- the spaces that leave an action's icon its room
local decors = {} -- feature id -> fn(button, right): setFeatureDecor
-- The second line names the action; the right edge stays available for
-- live badges, timers and actions. These strings go straight to the bitmap font.
local MENU_HELP = {
    rates = { 'Compare XP e loot e vá direto', 'Compare XP and loot, then teleport' },
    trail = { 'Ganhe levels, gold e Hunt Points', 'Earn levels, gold and Hunt Points' },
    ranking = { 'Veja os recordes de cada task', 'See records for each task' },
    board = { 'Veja a classifica\231\227o das hunts', 'View the hunt leaderboard' },
    bosses = { 'Confira o level e quem j\225 pode entrar', 'Check levels and available fights' },
    quests = { 'Veja onde ir e o que ganhar', 'Find objectives and rewards' },
    warroom = { 'Confira o hor\225rio e entre no evento', 'Check the time and join an event' },
    rarity = { 'Compre ou venda itens raros por gold', 'Trade rare items for gold' },
    chests = { 'Abra seus baús e veja os prêmios', 'Open your chests and see the prizes' },
    home = { 'Do portal da hunt direto para o templo', 'From the hunt\'s portal straight to the temple' },
    outfit = { 'Mude a roupa, as cores e a montaria', 'Change your clothes, colours and mount' },
    bonus = { 'Troque os b\244nus de um item raro', 'New bonuses for a rare item' },
    mybonuses = { 'Veja quanto seus itens raros somam', 'See what your rare items add up to' },
    trama = { 'Use pontos para montar sua build', 'Spend points on your build' },
    maestria = { 'Use gold para ganhar b\244nus permanentes', 'Spend gold on permanent bonuses' },
    taskshop = { 'Compre ba\250s e itens com Hunt Points', 'Buy chests and items with Hunt Points' },
}

local function styleButton(id)
    local button = buttons[id]
    local feature = featureOf(id)
    if not button or not feature then
        return 0
    end
    if tools[id] then
        refreshBadge(id)
        return 0
    end
    local src = sourceOf(id)
    local name = tr(feature.label)
    if id == 'vip' then
        button:setText(labels.vip or name)
        refreshBadge(id)
        return 0
    end
    button:setText(name)
    refreshBadge(id)
    local right = 3
    local action = actions[src]
    button.action:setVisible(action ~= nil)
    button.actionIcon:setVisible(action ~= nil and action.icon ~= nil)
    if action then
        local text = action.text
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
            closeMenu()
            action.callback()
            return true
        end
        right = right + button.action:getWidth() + 6
    end
    button.badge:setMarginRight(right)
    if button.badge:isVisible() then
        right = right + button.badge:getWidth() + 4
    end
    local note = button.note
    local text = labels[src]
    if text and text ~= name and note then
        note:setText(text)
        note:setColor(labelColor(src))
        note:setMarginRight(right + 2)
        note:show()
        right = right + note:getWidth() + 10
    elseif note then
        note:hide()
    end
    -- a module's own small widget left of the note (the Tasks rows' skulls:
    -- setFeatureDecor)
    local decor = decors[src]
    if decor then
        local ok, width = pcall(decor, button, right)
        if ok and tonumber(width) and width > 0 then
            right = right + width + 6
        end
    end
    local width = button:getTextSize().width
    local help = MENU_HELP[id]
    if help and button.purpose then
        local locales = modules.client_locales
        local locale = locales and locales.getCurrentLocale and locales.getCurrentLocale()
        local hint = help[locale and locale.name ~= 'pt' and 2 or 1]
        if button.purpose:getText() ~= hint then
            button.purpose:setText(hint)
        end
        width = math.max(width, button.purpose:getTextSize().width)
    end
    return 36 + width + 8 + right
end

local function sortRows(parent)
    local children = parent:getChildren()
    table.sort(children, function(a, b)
        return select(2, featureOf(a:getId())) < select(2, featureOf(b:getId()))
    end)
    parent:reorderChildren(children)
end

-- ---------------------------------------------------------------- menus

-- the rows of a door that are in its menu now
local function menuRows(doorId)
    local menu = menus[doorId]
    return menu and menu.list:getChildren() or {}
end

local function sizeMenu(doorId)
    local menu = menus[doorId]
    if not menu then
        return
    end
    local rows = menu.list:getChildren()
    local width = MENU_MIN_WIDTH
    for _, row in ipairs(rows) do
        width = math.max(width, styleButton(row:getId()))
    end
    local war = onWarCharacter()
    for _, row in ipairs(rows) do
        -- on a war character the rows that would open empty are dimmed; a
        -- click says why (addFeature)
        row:setOpacity((war and not WAR_ROWS[row:getId()]) and 0.45 or 1)
    end
    menu:setWidth(width + MENU_PADDING * 2)
    menu:setHeight(#rows * ENTRY_HEIGHT + math.max(0, #rows - 1) * ENTRY_SPACING + MENU_PADDING * 2)
end

-- over the door, its left edge on the door's, inside the screen
local function placeMenu(doorId)
    local menu, door = menus[doorId], doors[doorId]
    if not menu or not door then
        return
    end
    local root = menu:getParent()
    local x = door:getX()
    x = math.max(root:getX() + 4, math.min(x, root:getX() + root:getWidth() - menu:getWidth() - 4))
    local top = panel and panel.strip:getY() or door:getY()
    menu:setPosition({ x = x, y = math.max(4, top - menu:getHeight() - 2) })
end

function closeMenu()
    if not openMenu then
        return
    end
    local menu, door = menus[openMenu], doors[openMenu]
    openMenu = nil
    if menu then
        menu:ungrabMouse()
        menu:hide()
    end
    g_keyboard.unbindKeyDown('Escape', closeMenu)
    if door then
        refreshDoorsSoon()
    end
    placeCallout()
end

local function showMenu(doorId)
    closeMenu()
    local menu = menus[doorId]
    if not menu or #menuRows(doorId) == 0 then
        return
    end
    openMenu = doorId
    sizeMenu(doorId)
    menu:show()
    menu:raise()
    placeMenu(doorId)
    -- a click anywhere else closes it (onMousePress)
    menu:grabMouse()
    g_keyboard.bindKeyDown('Escape', closeMenu)
    refreshDoorsSoon()
    placeCallout()
end

function toggleMenu(doorId)
    if openMenu == doorId then
        closeMenu()
    else
        showMenu(doorId)
    end
end

-- the menu of a door, once, hidden until its door is clicked
local function makeMenu(doorId)
    local root = rootWidget
    local menu = g_ui.createWidget('BrevesMenu', root)
    menu:setId('brevesMenu_' .. doorId)
    menu:hide()
    -- the mouse is the menu's while it shows: a press outside it closes it,
    -- and one on another door opens that door's menu
    menu.onMousePress = function(widget, mousePos, mouseButton)
        if widget:containsPoint(mousePos) then
            return false
        end
        closeMenu()
        for id, door in pairs(doors) do
            if id ~= doorId and door:isVisible() and door:containsPoint(mousePos) then
                local info = doorInfo(id)
                if info and not info.row then
                    showMenu(id)
                end
                break
            end
        end
        return true
    end
    menus[doorId] = menu
    return menu
end

-- ---------------------------------------------------------------- doors

-- what a row says on its door: its badge, or the count its name ends with
-- (the task row's "Lost Thrower 12/65")
local function summaryOf(id)
    local src = sourceOf(id)
    local state = states[src]
    if state and state.text then
        return state.text, state.color
    end
    if labels[src] then
        local count = labels[src]:match('(%d+/%d+)%s*$')
        if count then
            return count, labelColor(src)
        end
    end
end

-- the text a door's badge shows now and the row it comes from
local function doorBadge(info)
    -- on a war character only the rows that work there speak on the door
    local war = onWarCharacter()
    for _, id in ipairs(info.badges) do
        if buttons[id] and (not war or WAR_ROWS[id]) then
            local text, color = summaryOf(id)
            if text then
                return text, color, id
            end
        end
    end
end

local function doorHasRows(info)
    if info.row then
        return buttons[info.row] ~= nil
    end
    return #menuRows(info.id) > 0
end

local function doorTooltip(info, badge, source)
    if info.row then
        return buttons[info.row] and rowTooltip(info.row) or tr(info.label)
    end
    local lines = { tr(info.label) }
    -- what is inside, in a line, then what the door's number counts
    local inside = {}
    for _, row in ipairs(menuRows(info.id)) do
        inside[#inside + 1] = tr(featureOf(row:getId()).label)
    end
    lines[2] = table.concat(inside, ', ')
    local feature = badge and source and featureOf(source)
    if feature and feature.badgeTip then
        lines[#lines + 1] = badgeWords(feature, badge)
    end
    return table.concat(lines, '\n')
end

local gainEvents = {} -- door id -> the running count up of its badge

-- the door's name, badge, pill and light, from its rows
local function styleDoor(info)
    local door = doors[info.id]
    if not door then
        return 0
    end
    local shown = doorHasRows(info)
    door:setVisible(shown)
    if not shown then
        return 0
    end
    local title = named[info.id] == false and '' or tr(info.label)
    door.title:setText(title)
    door.title:setVisible(title ~= '')
    door.title:setMarginLeft(title ~= '' and 6 or 0)
    local text, color, source = doorBadge(info)
    door.source = source
    if not gainEvents[info.id] then
        door.badge:setVisible(text ~= nil)
        if text then
            door.badge:setText(text)
            door.badge:setColor(color or '#dfdfdf')
        end
    end
    door.caret:setVisible(info.row == nil)
    -- (with no caret the badge takes its place, clear of the art's end)
    door.badge:setMarginRight(info.row == nil and 5 or -8)
    -- a pill of one of its rows (the Roulette's spins), after the name
    local flag
    for _, feature in ipairs(FEATURES) do
        if (feature.group == info.id) and flags[feature.id] and buttons[feature.id] and (not onWarCharacter() or WAR_ROWS[feature.id]) then
            flag = flags[feature.id]
            break
        end
    end
    door.flag:setVisible(flag ~= nil)
    if flag then
        door.flag:setBackgroundColor(flag.color)
        door.flag:setText(title ~= '' and flag.text or (flag.short or flag.text))
    end
    -- (its open menu says the same, and the tooltip lay over the action bar)
    if openMenu == info.id then
        door:removeTooltip()
        g_tooltip.hide()
    else
        door:setTooltip(doorTooltip(info, text, source))
    end
    -- pressed while its menu shows or one of its windows is open
    local on = openMenu == info.id
    if info.row then
        on = buttons[info.row] and buttons[info.row]:isOn()
    else
        for _, row in ipairs(menuRows(info.id)) do
            on = on or row:isOn()
        end
    end
    door:setOn(on and true or false)
    door.title:setColor((on or door:isHovered()) and '#ffffff' or '#f1d399')
    local war = onWarCharacter()
    local usable = not war
    if war then
        for _, row in ipairs(info.row and { buttons[info.row] } or menuRows(info.id)) do
            usable = usable or WAR_ROWS[row:getId()]
        end
    end
    door:setOpacity(usable and 1 or 0.55)
    -- its width: the art's ends, the icon, the name, the pill, the badge, the caret
    local width = 18 + 16 + 18
    if title ~= '' then
        width = width + 6 + door.title:getWidth()
    end
    if door.flag:isVisible() then
        width = width + 6 + door.flag:getWidth()
    end
    if door.badge:isVisible() then
        width = width + 6 + door.badge:getWidth()
    end
    if door.caret:isVisible() then
        width = width + 5 + door.caret:getWidth()
    end
    door:setWidth(width)
    return width
end

-- ---------------------------------------------------------------- layout

-- The bar keeps to one line. Short of room, step by step until everything
-- fits, the VIP button first trying its full text, its days ("16d") and its
-- crown alone at each step: the doors' names one at a time (COLLAPSE_ORDER),
-- down to icon and badge, and last the VIP button. Only a map too narrow even
-- for that gives it a second line.
local lines = 1
local barHeight
local collapsed = false
local function resize()
    if not panel then
        return
    end
    -- the fold and tutorial buttons on the left: the doors stay centred clear of them
    local room = panel:getWidth() - 2 * 40
    local vip = buttons.vip
    local function vipWidth(text)
        vip:setText(text)
        vip:setWidth(text == '' and VIP_ICON_ONLY or math.max(VIP_MIN_WIDTH, vip:getTextSize().width + 58))
        vipHolder:setWidth(vip:getWidth())
        return vip:getWidth()
    end
    local blocks, width
    local function measure()
        blocks, width = {}, 0
        for _, info in ipairs(DOORS) do
            local w = styleDoor(info)
            if doors[info.id] and doors[info.id]:isVisible() then
                blocks[#blocks + 1] = doors[info.id]
                width = width + w + (width > 0 and DOOR_SPACING or 0)
            end
        end
    end
    local function fits()
        measure()
        if room <= 0 then
            if vip then
                vipWidth(vip:getText())
            end
            return true
        end
        if not vip or vipHidden then
            return width <= room
        end
        local full = labels.vip or tr(featureOf('vip').label)
        local days = full:match('(%d+)')
        local texts = { full }
        if days then
            texts[#texts + 1] = days .. 'd'
        end
        texts[#texts + 1] = ''
        for _, text in ipairs(texts) do
            if width + DOOR_SPACING + vipWidth(text) <= room then
                return true
            end
        end
        return false
    end
    local function layout()
        named, vipHidden = {}, false
        if fits() then
            return true
        end
        for _, id in ipairs(COLLAPSE_ORDER) do
            named[id] = false
            if fits() then
                return true
            end
        end
        -- (it is in the Store too)
        vipHidden = vip ~= nil
        return fits()
    end
    if not layout() then
        vipHidden = false
        measure()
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
        local w = block:getWidth() + (used > 0 and DOOR_SPACING or 0)
        if line == 1 and used > 0 and room > 0 and used + w > room then
            line, used = 2, 0
            w = block:getWidth()
        end
        table.insert(wanted[line], block)
        used = used + w
    end
    for index, strip in ipairs(strips) do
        for _, block in ipairs(wanted[index]) do
            if block:getParent() ~= strip then
                block:getParent():removeChild(block)
                strip:addChild(block)
            end
        end
        -- the hidden doors stay on the first line, out of the way
        if index == 1 then
            for _, door in pairs(doors) do
                if not door:isVisible() and door:getParent() ~= strip then
                    door:getParent():removeChild(door)
                    strip:addChild(door)
                end
            end
        end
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
    if openMenu then
        sizeMenu(openMenu)
        placeMenu(openMenu)
    end
    placeCallout()
end

-- the rows' changes lay the bar out once, on the next frame: an area spell
-- that kills a few monsters changes the task row several times at once
local resizeEvent
local function resizeSoon()
    if not resizeEvent then
        resizeEvent = scheduleEvent(function()
            resizeEvent = nil
            resize()
        end, 1)
    end
end
refreshDoorsSoon = resizeSoon

-- The directory uses the same registration, optional features and
-- War Room restrictions as the toolbar. It never executes a quick action.
function atlasAvailable(id)
    return callbacks[id] ~= nil and (not onWarCharacter() or WAR_ROWS[id] == true)
end

function open(id)
    -- the row's callout has been read
    closeCallout(id)
    closeMenu()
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
        if not WAR_ROWS[id] and onWarCharacter() then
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
            -- last in the bar, after the doors
            vipHolder = vipHolder or g_ui.createWidget('BrevesVipHolder', panel.strip)
            local line = vipHolder:getParent()
            line:moveChildToIndex(vipHolder, line:getChildCount())
            button = g_ui.createWidget('BrevesVipButton', vipHolder)
            -- the crown clear of the pointed end
            button.icon:setMarginLeft(18)
            button.onClick = function() open(id) end
        elseif feature.group == 'tools' and not feature.inside then
            -- an icon of the right-side panel, beside the client's own tools
            local main = modules.game_mainpanel
            if not main or not main.addToggleButton then
                callbacks[id] = nil
                return nil
            end
            button = main.addToggleButton('breves_' .. id, tr(feature.label), TOOL_ICON[id] or iconPath(feature.icon),
                function() open(id) end, false, TOOL_INDEX[id])
            tools[id] = true
            if id == 'healbot' then
                -- a right click turns the bot on or off, as the old row's badge did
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
        elseif feature.inside or feature.group == 'today' then
            -- no row in a menu: the button its module works on stays out of
            -- sight (the Mythos door opens the contract's row itself)
            if not stash then
                stash = g_ui.createWidget('UIWidget', panel)
                stash:setSize({ width = 0, height = 0 })
                stash:setPhantom(true)
                stash:hide()
            end
            button = g_ui.createWidget('BrevesMenuEntry', stash)
        else
            button = g_ui.createWidget('BrevesMenuEntry', menus[feature.group].list)
            button.onClick = function()
                local target = ENTRY_OPENS[id]
                open((target and callbacks[target]) and target or id)
            end
        end
        button:setId(id)
        if not tools[id] then
            button:setText(tr(feature.label))
            if MENU_HELP[id] and ATLAS_ICONS[feature.icon] then
                button.icon:setSize({ width = 24, height = 24 })
                button.icon:setImageSource('/images/mythos/atlas/' .. ATLAS_ICONS[feature.icon] .. '24')
            else
                button.icon:setImageSource(iconPath(feature.icon))
            end
            -- the end of a hover puts the style's color back
            connect(button, { onStyleApply = function(widget)
                if not widget:isOn() and not widget:isHovered() then
                    widget:setColor(labelColor(id))
                end
                -- its window opened or closed: the door shows it pressed
                resizeSoon()
            end })
            button:setColor(labelColor(id))
        end
        buttons[id] = button
        -- the feature module destroys its button on unload
        button.onDestroy = function()
            if buttons[id] == button then
                buttons[id] = nil
                callbacks[id] = nil
                tools[id] = nil
                scheduleEvent(resize, 1)
                scheduleEvent(refreshHubs, 1)
            end
        end
        if feature.group ~= 'vip' and not feature.inside and menus[feature.group] then
            sortRows(menus[feature.group].list)
        end
    end
    styleButton(id)
    resize()
    refreshHubs()
    return button
end

-- ---------------------------------------------------------------- hub

-- The windows behind a door carry the door's pages under their title bar, as
-- Tibia's Cyclopedia does (the pressed page says which window this is, and the
-- title bar names it): a Caçar window shows Hunts | Tasks | Ranking, a
-- Desafiar window Bosses | Quests | Eventos, with how many bosses are ready,
-- how many quests are open and whether an event is open (their rows' states).
local HUBS = {
    -- (the board, the Hunt Board's paused leaderboard, shows only when its
    -- server turns it on again)
    hunt = { 'rates', 'trail', 'ranking', 'board' },
    dare = { 'bosses', 'quests', 'warroom' },
}
-- a page shown by another's tab (the free task is a tab of the Tasks window)
local HUB_ALIAS = { tasks = 'trail' }
local HUB_LABEL = { rates = 'Hunts', trail = 'Tasks', ranking = 'Ranking', board = 'Ranking de caça', bosses = 'Bosses', quests = 'Quests', warroom = 'Eventos' }
local HUB_TIP = {
    rates = 'Every hunt, with a free TP.',
    trail = 'The free task and the Linked Tasks, with a free teleport to the monster.',
    ranking = 'The week\'s task championship, every task\'s records and your own.',
    board = 'Who kills the most monsters and who makes the most XP in the hour, the day and the month.',
    bosses = 'The bosses and their lever rooms.',
    quests = 'The quests of the map and their harder versions.',
    warroom = 'One event opens every hour: the War Room, the Bomb Arena and football.',
}
local HUB_COUNT = { bosses = '%s bosses ready for you', quests = '%s quests to do' }
-- the strip and the gap under it: the window grows by this much, so that
-- what it holds keeps its room
local HUB_ROOM = 44
local HUB_TAB_WIDTH = 150 -- BrevesHubTab's

local function hubPage(current)
    return HUB_ALIAS[current] or current
end

local function hubGroup(current)
    local page = hubPage(current)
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

-- a page of the door opened from another one's tab: its window takes the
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

-- the tabs of the window's door, made again when it changes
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

-- window: a window behind a door; current: its feature id; hideWindow closes it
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

-- which page a window is showing now. A page that is not behind a door with
-- pages (the Tasks window's shop, of Evoluir) takes the strip off: the window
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

-- ---------------------------------------------------------------- gains

local GAIN_STEPS, GAIN_STEP_MS = 40, 40 -- the count up takes about 1.6 seconds
local FLOAT_STEPS, FLOAT_STEP_MS = 70, 40 -- the "+N" pill rises for about 2.8 seconds
local FLOAT_RISE = 46 -- pixels the pill climbs
-- door id -> the "+N" pill in the air: { label, id, sum, at }. A gain of the
-- same row while the pill is still young is added to it; another row's gets a
-- pill of its own, over it (Opus points and Rarity XP come in the same kill)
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

-- a gold pill with "+500 pts" over the door: it pops in, climbs, holds and
-- fades; it never takes a click
local function floatGain(button, text, lift)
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
    local y = pos.y - label:getHeight() - 8 - (lift or 0)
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
            local rise = math.floor(FLOAT_RISE * (1 - (1 - t) ^ 3))
            local pop = step <= 4 and (4 - step) * 2 or 0
            label:setPosition({ x = x, y = y - rise - pop })
            label:setOpacity(t < 0.6 and 1 or math.max(0, 1 - (t - 0.6) / 0.4))
        end, step * FLOAT_STEP_MS)
    end
    return label
end

local function sizePill(label)
    local size = label:getTextSize()
    label:setSize({ width = size.width + 24, height = size.height + 10 })
end

-- the number of row `id` went up: a "+N" rises from its door, the door
-- pulses gold, and its badge counts up when it shows that row's number
local function animateGain(id, from, to, text)
    local doorId = doorOf(id)
    local door = doorId and doors[doorId]
    if not door or not door:isVisible() or collapsed then
        return
    end
    local pill = floats[doorId]
    local young = pill and not pill.label:isDestroyed() and g_clock.millis() - pill.at < FLOAT_MERGE_MS
    if young and pill.id == id then
        pill.sum = pill.sum + (to - from)
        pill.label:setText('+' .. withNumber(text, pill.sum))
        sizePill(pill.label)
    else
        local lift = young and pill.lift + pill.label:getHeight() + 4 or 0
        local label = floatGain(door, '+' .. withNumber(text, to - from), lift)
        floats[doorId] = label and { label = label, id = id, sum = to - from, at = g_clock.millis(), lift = lift } or nil
    end
    if gainEvents[doorId] then
        removeEvent(gainEvents[doorId])
        gainEvents[doorId] = nil
    end
    local counting = door.source == id and door.badge:isVisible()
    local badge = door.badge
    door.glow:show()
    local step = 0
    local blinks = 6 -- after the count: three gold flashes
    local function finish()
        badge:setBackgroundColor('#00000080')
        door.glow:hide()
        gainEvents[doorId] = nil
        resizeSoon()
    end
    local function tick()
        step = step + 1
        if doors[doorId] ~= door or not states[id] or states[id].text ~= text then
            finish()
            return
        end
        if step <= GAIN_STEPS then
            local t = 1 - (1 - step / GAIN_STEPS) ^ 3
            if counting then
                badge:setText(step == GAIN_STEPS and text or withNumber(text, from + (to - from) * t))
                badge:setBackgroundColor('#f1d39955')
            end
            door.glow:setOpacity(0.12 + 0.22 * (0.5 + 0.5 * math.cos(step / GAIN_STEPS * math.pi * 4)))
        else
            local blink = step - GAIN_STEPS
            local on = blink % 2 == 1
            if counting then
                badge:setBackgroundColor(on and '#f1d399aa' or '#f1d39933')
            end
            door.glow:setOpacity(on and 0.35 or 0.08)
            if blink >= blinks then
                finish()
                return
            end
            gainEvents[doorId] = scheduleEvent(tick, 140)
            return
        end
        gainEvents[doorId] = scheduleEvent(tick, GAIN_STEP_MS)
    end
    gainEvents[doorId] = scheduleEvent(tick, 1)
end

-- a short state on the right of a row, e.g. ON / OFF; when the number in it
-- goes up (Hunt Points, Rarity XP) its door's badge counts up to the new value.
-- `tip` (optional, already in the player's language): what the number counts
-- now, in place of the row's badgeTip
function setFeatureState(id, text, color, tip)
    color = color or '#dfdfdf'
    local old = states[id]
    if (old and old.text) == text and (not text or (old.color == color and old.tip == tip)) then
        return
    end
    local before = numberIn(old and old.text)
    states[id] = text and { text = text, color = color, tip = tip } or nil
    local row = rowOf(id)
    styleButton(id)
    if row ~= id then
        styleButton(row)
    end
    resizeSoon()
    -- (the hub's tabs show only these rows' counts: a Rarity XP gain, once a
    -- rare kill, walked every hub window for nothing)
    if HUB_LABEL[id] then
        refreshHubs()
    end
    local after = numberIn(text)
    if before and after and after > before then
        animateGain(id, before, after, text)
    end
end

-- what a row's badge says now, { text, color, tip }, or nil
function getFeatureState(id)
    return states[id]
end

-- replaces the name shown on a row (nil puts the feature name back), e.g.
-- the Tasks row shows the current monster and kills; `short` is kept for
-- the modules that send it
function setFeatureLabel(id, text, color, short)
    local same = labels[id] == text and labelColors[id] == color and shortLabels[id] == short
    labels[id] = text
    labelColors[id] = color
    shortLabels[id] = text and short or nil
    if same then
        return
    end
    if buttons[id] and not tools[id] then
        buttons[id]:setColor(labelColor(id))
    end
    styleButton(id)
    local row = rowOf(id)
    if row ~= id then
        styleButton(row)
    end
    resizeSoon()
end

-- a module's own widget on a row, placed by `fn(button, right)` left of the
-- row's note (`right`: the room the note, badge and action take from the
-- row's right edge); it returns the width it took, 0 for none. The Tasks
-- rows' skulls (game_hunttasks). Called again whenever the row is restyled.
function setFeatureDecor(id, fn)
    decors[id] = fn
    styleButton(id)
    local row = rowOf(id)
    if row ~= id then
        styleButton(row)
    end
    resizeSoon()
end

-- a small button on the right of a row (nil text removes it), e.g. the Tasks
-- row's hunt teleport; `enabled` false greys it, for a cooldown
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
    -- (the teleport's countdown ticks every second: only a menu that shows
    -- is redrawn, the others when they open)
    if openMenu then
        sizeMenu(openMenu)
        placeMenu(openMenu)
    end
end

-- makes the state badge of a row a switch: a click runs `callback` (the Heal
-- Bot's icon in the right panel: a right click)
function setFeatureToggle(id, callback)
    toggles[id] = callback
    refreshBadge(id)
end

-- a small pill for a row (nil removes it), e.g. the spins the Roulette has:
-- it shows on the row's door, after its name; `short` is its text where the
-- door shows no name
function setFeatureFlag(id, text, color, short)
    flags[id] = text and { text = text, color = color or '#d8483e', short = short } or nil
    if panel then
        resizeSoon()
    end
end

-- a row that wants a click (the Hunter's Journey's next step): the gold light
-- of its door, and of the row in the menu, breathes until it is turned off
local HIGHLIGHT_MS = 50
local highlightEvent, highlightStart

local function highlightTick()
    highlightEvent = nil
    if not next(highlights) then
        return
    end
    local t = (g_clock.millis() - highlightStart) / 1600
    local opacity = 0.06 + 0.24 * (0.5 + 0.5 * math.sin(t * math.pi * 2))
    local lit = {}
    for id in pairs(highlights) do
        local button = buttons[rowOf(id)]
        local doorId = doorOf(id)
        if doorId and button then
            lit[doorId] = true
        end
        if button and button.glow then
            button.glow:show()
            button.glow:setOpacity(opacity)
        end
    end
    for doorId, door in pairs(doors) do
        if lit[doorId] and not gainEvents[doorId] then
            door.glow:show()
            door.glow:setOpacity(opacity)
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
    if not on then
        local button = buttons[rowOf(id)]
        local still = {}
        for other in pairs(highlights) do
            still[rowOf(other)] = true
            if doorOf(other) then
                still[doorOf(other)] = true
            end
        end
        if button and button.glow and not still[rowOf(id)] then
            button.glow:hide()
        end
        local doorId = doorOf(id)
        if doorId and doors[doorId] and not still[doorId] and not gainEvents[doorId] then
            doors[doorId].glow:hide()
        end
    end
    if on and not highlightEvent then
        highlightStart = highlightStart or g_clock.millis()
        highlightTick()
    end
end

-- true when the feature has no row of its own
function isInside(id)
    local feature = featureOf(id)
    return feature ~= nil and feature.inside ~= nil
end

-- the button that stands for a feature on the screen (the tour points at
-- it): its door in the bar, or its icon in the right panel; nil if none
function getFeatureButton(id)
    local row = rowOf(id)
    if tools[row] then
        return buttons[row]
    end
    local doorId = doorOf(row)
    if doorId and doors[doorId] and buttons[row] then
        return doors[doorId]
    end
    return buttons[row]
end

-- the row of a feature in its door's menu (nil: none)
function getMenuRow(id)
    local row = rowOf(id)
    local feature = featureOf(row)
    if feature and menus[feature.group] and buttons[row] and buttons[row]:getParent() == menus[feature.group].list then
        return buttons[row]
    end
end

-- opens the menu of the door a feature is behind (what leads to a door
-- rather than to one of its windows)
function showDoor(id)
    local doorId = doorOf(id)
    local info = doorId and doorInfo(doorId)
    if not info then
        return
    end
    if collapsed then
        setCollapsed(false)
    end
    if info.row then
        open(info.row)
    else
        showMenu(doorId)
    end
end

-- the bar itself (the tour points at it), or nil
function getPanel()
    return panel
end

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
    notify(unpack(args, 1, 6))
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

-- how much of the map's bottom the bar covers (the Truco hand stands on it)
function barRoom()
    return (panel and panel:isVisible()) and panel:getHeight() or 0
end

-- the map's bottom right, just over the bar (the HUD kit, 2026-12-07: the
-- owner's "pode seguir com a A"; it was under the boss's chip, top right,
-- and stacked with it). Called when the bar's height changes too.
function placeNotice()
    if not notice or notice:isDestroyed() then
        return
    end
    local room = barRoom()
    -- (over a rare find's cards, game_raritybonus, which take that corner)
    local loot = modules.game_raritybonus
    room = room + (loot and loot.cardsHeight and loot.cardsHeight() or 0)
    notice:setMarginBottom(room + 8)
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
-- the feature `id` (onOpen replaces the row's own action) and, optionally,
-- an item's picture (`picture`, its id); it closes by itself and never takes
-- the focus from the game. While the "TASK COMPLETA"
-- banner is up it waits, and shows when the banner has gone. `still`: a
-- function that says it is still true, asked before a wait ends and every
-- second on screen
function notify(id, text, buttonText, onOpen, picture, still)
    local root = modules.game_interface and modules.game_interface.getRootPanel()
    if not root or not g_game.isOnline() then
        return
    end
    if bannerUp() then
        hold({ id, text, buttonText, onOpen, picture, still })
        scheduleRelease(1000)
        return
    end
    -- one at a time (2026-12-07, phase 4 of the interface: the server's
    -- introductions and phase 2's deadline warnings share this corner): a
    -- notice of another feature waits for the one on screen to close; the
    -- same feature's newer one still takes its place
    if notice and shownArgs and shownArgs[1] ~= id then
        hold({ id, text, buttonText, onOpen, picture, still })
        return
    end
    if notice then
        if noticeEvent then
            removeEvent(noticeEvent)
            noticeEvent = nil
        end
        notice:destroy()
        notice = nil
    end
    shownArgs = { id, text, buttonText, onOpen, picture, still }
    -- a HudNotice of the HUD kit (data/styles/60-hud.otui; the owner,
    -- 2026-12-07: "um pouco mais sofisticado", "pode seguir com a A"): a
    -- picture when the caller has one, the title (the text's first line when
    -- it has two), the sentence, the action, the quiet "Depois", the timer
    notice = g_ui.createWidget('HudNotice', root)
    notice:addAnchor(AnchorBottom, 'gameMapPanel', AnchorBottom)
    notice:addAnchor(AnchorRight, 'gameMapPanel', AnchorRight)
    notice:setMarginRight(8)
    placeNotice()
    local item = tonumber(picture)
    local art = item and PrizeReel and PrizeReel.picture(item)
    if art then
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
    notice:setHeight(notice:getPaddingTop() + math.max(words, item and item > 0 and 32 or 0) + 4 + notice.go:getHeight() + notice:getPaddingBottom())
    notice.go:setText(buttonText or tr('Open'))
    notice.go.onClick = function()
        hideNotice()
        if onOpen then
            onOpen()
        else
            open(id)
        end
    end
    notice.later:setText(tr('Later'))
    notice.later.onClick = hideNotice
    -- its timer: one update a second, the line shortening to the left
    local inner = notice:getWidth() - 6
    local left = NOTICE_SECONDS
    notice.timer:setWidth(inner)
    noticeEvent = cycleEvent(function()
        left = left - 1
        if left <= 0 or not notice or still and not still() then
            hideNotice()
            return
        end
        notice.timer:setWidth(math.floor(inner * left / NOTICE_SECONDS))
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
        row.icon:setImageSource(iconPath(feature.icon))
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
-- newest rows (the "?" of the bar)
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

-- the bar's "?": the wiki's page for who has just arrived (three players who
-- never saw the game expected help there, 2026-12-23, and found patch notes;
-- the news still open by themselves when there are new rows)
function toggleNews()
    if newsWindow then
        hideNews()
    elseif modules.game_wiki and modules.game_wiki.show then
        modules.game_wiki.show('start')
    else
        showNews()
    end
end

-- the server opens the outfit window at a character's first login
-- (lastlogin 0): that login gets no news window
local function onOutfitWindow()
    firstLogin = true
end

local BAR_HEIGHT, LINE_HEIGHT, FOLDED_HEIGHT = 30, 26, 22

-- open: one line of doors, or two when the map is narrow
barHeight = function()
    return BAR_HEIGHT + (lines == 2 and LINE_HEIGHT or 0)
end

-- folds the bar to one line or opens it
function setCollapsed(fold)
    collapsed = fold
    if not panel then
        return
    end
    closeMenu()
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

-- a row's chip (the new rates) over the map's bottom left: it stays until
-- the player closes it (x) or opens the row (a click on it or on the row);
-- folded, or under an open menu, the bar hides it
local callout, calloutId, calloutClose, calloutButton
local quiet = false -- a game is played over the map: nothing of ours on it

placeCallout = function()
    if not callout then
        return
    end
    local doorId = doorOf(calloutId)
    local door = doorId and doors[doorId]
    -- (a menu that shows covers it: it comes back when the menu closes)
    if quiet or collapsed or openMenu or not door or not door:isVisible() or not panel:isVisible() then
        callout:hide()
        return
    end
    callout:show()
    callout:raise()
    -- the map's bottom left, 8 px over the bar (the HUD kit's rates chip)
    local map = modules.game_interface and modules.game_interface.getMapPanel()
    if map then
        callout:setPosition({ x = map:getX() + 8, y = panel:getY() - callout:getHeight() - 8 })
    end
end

-- true while a card table or a match has the map (game_truco, game_poker,
-- game_minigame/football.lua): the chip would lie over the keys they show
function quietMap(on)
    quiet = on and true or false
    placeCallout()
end

-- closes the callout of row `id` (any row when nil) and runs its onClose
closeCallout = function(id)
    if not callout or (id and rowOf(id) ~= calloutId) then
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

-- the chip of row `id` over the map's bottom left (the HUD kit, 2026-12-07):
-- a quiet label and its value; a click opens the row, its x closes it;
-- onClose runs once it is closed or the row is opened
function point(id, label, value, onClose)
    -- a character's first login shows the outfit window alone (the owner,
    -- 2026-12-06): no callout either; it comes at the next login, unseen
    if firstLogin then
        return
    end
    id = rowOf(id)
    local doorId = doorOf(id)
    local door = doorId and doors[doorId]
    if not panel or not buttons[id] or not door then
        return
    end
    dropCallout()
    callout = g_ui.createWidget('BrevesCallout', panel:getParent())
    calloutId, calloutClose, calloutButton = id, onClose, door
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
    connect(door, { onGeometryChange = placeCallout })
    placeCallout()
    -- once the bar has laid itself out
    scheduleEvent(placeCallout, 50)
end

function hidePoint(id)
    if not id or rowOf(id) == calloutId then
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
    end    -- the corner notice and the rates chip stand just over it
    placeNotice()
    placeCallout()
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
    for _, info in ipairs(DOORS) do
        local door = g_ui.createWidget('BrevesDoor', panel.strip)
        door:setId('door_' .. info.id)
        door.icon:setImageSource(iconPath(info.icon))
        door.title:setText(tr(info.label))
        door:hide()
        door.onClick = function()
            if info.row then
                open(info.row)
            else
                toggleMenu(info.id)
            end
        end
        -- (connect: an assignment takes the place of the tooltip's handler)
        connect(door, { onHoverChange = function(widget, hovered)
            widget.title:setColor((hovered or widget:isOn()) and '#ffffff' or '#f1d399')
        end })
        doors[info.id] = door
        if not info.row then
            makeMenu(info.id)
        end
    end
    -- names or icons follow the width of the map; the map follows the
    -- bar's height (open or folded)
    panel.onGeometryChange = function(widget, oldRect, newRect)
        if oldRect.width ~= newRect.width then
            closeMenu()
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
    placeBar()
    if g_platform.isBrowser() then
        addFeature('fullscreen', toggleFullscreen)
    end
    -- open on every login, whatever it was when the player left
    setCollapsed(false)
    resize()
    fitMap()
    local seen = g_settings.getNumber('breves_news_version')
    if seen < NEWS_VERSION then
        g_settings.set('breves_news_version', NEWS_VERSION)
        -- written now: a client that crashes never saves its settings on exit
        g_settings.save()
        -- after the feature modules added their rows; kept, so a logout
        -- before it fires cancels it (hideNews). Not for a new character
        -- (the outfit window came) nor a client that never saw any news
        -- (seen 0: a new player), and only with a row newer than `seen`
        newsEvent = scheduleEvent(function()
            newsEvent = nil
            if seen > 0 and not firstLogin and #newestRows(seen) > 0 then
                showNews(seen)
            end
        end, 2500)
    end
end

local function onGameEnd()
    closeMenu()
    firstLogin = false
    hideNews()
    hideNotice()
    dropHeldNotices()
    dropCallout()
end

function init()
    g_ui.importStyle('brevespanel')
    placeBar()
    connect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd, onOpenOutfitWindow = onOutfitWindow })
    if g_game.isOnline() then
        onGameStart()
    end
end

function terminate()
    disconnect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd, onOpenOutfitWindow = onOutfitWindow })
    closeMenu()
    if resizeEvent then
        removeEvent(resizeEvent)
        resizeEvent = nil
    end
    hideNews()
    hideNotice()
    dropHeldNotices()
    dropCallout()
    -- the tools' icons are the right panel's: they go with this module
    for id in pairs(tools) do
        local button = buttons[id]
        if button and not button:isDestroyed() then
            button:destroy()
        end
    end
    for _, menu in pairs(menus) do
        menu:destroy()
    end
    menus = {}
    if panel then
        panel:destroy()
        panel = nil
    end
    -- the map whole again
    fitMap()
    for _, event in pairs(gainEvents) do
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
    tools = {}
    doors = {}
    vipHolder = nil
    stash = nil
end
