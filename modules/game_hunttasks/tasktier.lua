-- The three difficulties of a task, as the player reads them everywhere
-- (the owner, 2026-12-06: "dificuldade low, medium, high"): Normal, Difícil,
-- Insano (Normal, Hard, Insane), each with its skulls (one, two, three: the
-- game's own skull icons) and its colour (the kit's green, orange, red). The
-- keys stay the server's `normal`, `heroic`, `mythic`. "Mythos" is the
-- server's name, never a difficulty's.
-- Used by the Tasks window, the relic and boss parts (taskboss.lua), the map
-- tracker, the bar and the boss bar (game_bosses, through TaskTier.chip).

TaskTier = {}

TaskTier.KEYS = { 'normal', 'heroic', 'mythic' }
TaskTier.SKULLS = { normal = 1, heroic = 2, mythic = 3 }
TaskTier.COLORS = { normal = '#60f860', heroic = '#f7a55f', mythic = '#f75f5f' }
TaskTier.ICONS = {
    normal = '/images/game/skulls/skull_green',
    heroic = '/images/game/skulls/skull_orange',
    mythic = '/images/game/skulls/skull_red',
}
-- (Latin-1: the fonts draw one glyph per byte)
local NAMES = { normal = 'Normal', heroic = 'Dif\237cil', mythic = 'Insano' }
local NAMES_EN = { normal = 'Normal', heroic = 'Hard', mythic = 'Insane' }

local function english()
    local locales = modules.client_locales
    local locale = locales and locales.getCurrentLocale and locales.getCurrentLocale()
    return locale ~= nil and locale.name ~= 'pt'
end

function TaskTier.valid(key)
    return TaskTier.SKULLS[key] ~= nil
end

function TaskTier.name(key)
    key = TaskTier.valid(key) and key or 'normal'
    return english() and NAMES_EN[key] or NAMES[key]
end

function TaskTier.color(key)
    return TaskTier.COLORS[key] or TaskTier.COLORS.normal
end

-- Fills a TaskTierChip (tasktier.otui: three skull images and a word) for
-- `key`; `bare` leaves the word out (skulls only). Returns its width.
function TaskTier.fill(chip, key, bare)
    if not chip or chip:isDestroyed() then
        return 0
    end
    key = TaskTier.valid(key) and key or 'normal'
    local count = TaskTier.SKULLS[key]
    for i = 1, 3 do
        local skull = chip['s' .. i]
        skull:setImageSource(TaskTier.ICONS[key])
        skull:setVisible(i <= count)
    end
    local word = chip.word
    word:setVisible(not bare)
    word:setText(bare and '' or TaskTier.name(key))
    word:setColor(TaskTier.color(key))
    word:setMarginLeft(count * 12 + 3)
    local width = count * 12 + (bare and 0 or (3 + word:getTextSize().width))
    chip:setWidth(width)
    chip.tierKey = key
    return width
end

-- Tibia's experience to reach `level`
local function expFor(level)
    local l = math.max(1, math.floor(level)) - 1
    return math.floor((50 * l * l * l - 150 * l * l + 400 * l) / 3)
end

local function gap(level)
    return expFor(level + 1) - expFor(level)
end

local function along(points, x)
    if type(points) ~= 'table' or #points == 0 then
        return 1
    end
    if x <= points[1][1] then
        return points[1][2]
    end
    for i = 2, #points do
        local a, b = points[i - 1], points[i]
        if x <= b[1] then
            return a[2] + (b[2] - a[2]) * (x - a[1]) / (b[1] - a[1])
        end
    end
    return points[#points][2]
end

-- The levels of his own a difficulty pays on a monster of `monsterLevel`,
-- Bronze and Ouro, as the server's 10_results.lua: N x the taper at L x the
-- experience of a level at L, L = min(his level, the monster's + margin),
-- in his own levels. `results`: the state's (levels, taper, margin, cut);
-- `cut`: past the day's full tasks, results.cut of it (the server's
-- R.preview; its exact numbers come in the state's `xp`, xpBy, lvBy); `pay`:
-- the share a shorter Linked step pays (the step's own `pay`), nil for all.
function TaskTier.levelsRange(results, key, monsterLevel, cut, pay)
    local row = type(results) == 'table' and type(results.levels) == 'table' and results.levels[key]
    if type(row) ~= 'table' then
        return nil
    end
    local player = g_game.getLocalPlayer()
    local mine = math.max(1, player and player:getLevel() or 1)
    local at = math.max(1, math.min(mine, math.floor((tonumber(monsterLevel) or mine) + (tonumber(results.margin) or 50))))
    local factor = along(results.taper, at) * gap(at) / gap(mine) * (cut and (tonumber(results.cut) or 0.25) or 1) * (tonumber(pay) or 1)
    return (tonumber(row.bronze) or 0) * factor, (tonumber(row.ouro) or 0) * factor
end

-- 2.2 -> "2,2" (PT) / "2.2" (EN); "0,05" under a tenth
local function n(v)
    v = tonumber(v) or 0
    local text = string.format(v < 0.095 and '%.2f' or v < 10 and '%.1f' or '%.0f', v):gsub('%.0+$', '')
    return english() and text or (text:gsub('%.', ','))
end
TaskTier.levelsNumber = n

-- " (25%)" past the day's full tasks, else ''
local function cutMark(results, cut)
    return cut and string.format(' (%d%%)', math.floor((tonumber(results and results.cut) or 0.25) * 100 + 0.5)) or ''
end

-- "1 a 2 levels" / "1 to 2 levels" (Latin-1), or ''; " (25%)" when `cut`
-- (`unmarked`: a narrow card, where a line above says it)
function TaskTier.levelsText(results, key, monsterLevel, cut, unmarked, pay)
    local low, high = TaskTier.levelsRange(results, key, monsterLevel, cut, pay)
    if not low then
        return ''
    end
    local mark = unmarked and '' or cutMark(results, cut)
    if english() then
        return string.format('%s to %s levels', n(low), n(high)) .. mark
    end
    return string.format('%s a %s levels', n(low), n(high)) .. mark
end

-- the same, short (the Linked step list's column): "1-2 nív." / "1-2 lv"
function TaskTier.levelsShort(results, key, monsterLevel, cut, pay)
    local low, high = TaskTier.levelsRange(results, key, monsterLevel, cut, pay)
    if not low then
        return ''
    end
    return string.format(english() and '%s-%s lv' or '%s a %s levels', n(low), n(high))
end

-- "+2,2 levels" / "+2.2 levels": a number of his levels (PT: singular
-- under 2, "+1,5 level")
function TaskTier.levelsBetween(low, high)
    low, high = tonumber(low) or 0, tonumber(high) or 0
    if n(low) == n(high) or high <= low then
        return TaskTier.levelsWord(low)
    end
    return string.format(english() and '+%s to %s levels' or '+%s a %s levels', n(low), n(high))
end

function TaskTier.levelsWord(v)
    v = tonumber(v) or 0
    if english() then
        return '+' .. n(v) .. (v == 1 and ' level' or ' levels')
    end
    return '+' .. n(v) .. (v < 2 and ' level' or ' levels')
end

-- A new chip in `parent` for `key` (the style lives in tasktier.otui).
function TaskTier.chip(parent, key, bare)
    local chip = g_ui.createWidget('TaskTierChip', parent)
    TaskTier.fill(chip, key, bare)
    return chip
end

-- A card over the map's top (the relic offer, the suggestion): centred under
-- the boss bar, but never over the trackers of the map's top left (the
-- task's, the Mythos contract's): right of them when it fits, else under
-- them. Called when it shows and when a tracker changes (placeCards).
local placed = {}
local TOP_LEFT = { TaskTrackerBox = true }
function TaskTier.placeCard(widget, at)
    if not widget or widget:isDestroyed() then
        return
    end
    placed[widget] = at or placed[widget] or 98
    local map = widget:getParent()
    if not map then
        return
    end
    -- (under the level up's banner, which hid the card's title)
    -- (`at`: a card of its own height on the map, traildoor.lua's)
    local top = placed[widget]
    local left = math.floor((map:getWidth() - widget:getWidth()) / 2)
    local right, bottom = 0, 0
    for _, child in ipairs(map:getChildren()) do
        if child ~= widget and child:isVisible() and TOP_LEFT[child:getStyleName()] then
            -- (both hang from the map's top left by their margins)
            right = math.max(right, child:getMarginLeft() + child:getWidth())
            bottom = math.max(bottom, child:getMarginTop() + child:getHeight())
        end
    end
    if right > 0 and left < right + 8 and bottom > top then
        if right + 8 + widget:getWidth() <= map:getWidth() - 8 then
            left = right + 8
        else
            top = bottom + 8
        end
    end
    widget:breakAnchors()
    widget:addAnchor(AnchorTop, 'parent', AnchorTop)
    widget:addAnchor(AnchorLeft, 'parent', AnchorLeft)
    widget:setMarginTop(top)
    widget:setMarginLeft(math.max(8, left))
    if modules.game_textmessage then
        modules.game_textmessage.makeRoom()
    end
end

-- The corners' boxes ("what I'm doing" top left, the boss's chip top right)
-- and the boxes at the top centre (the boss bar, a minigame's HUD): a corner
-- box that would meet a centre one drops under it (at 1024x700 they met).
-- Called when a corner box draws and when a centre one shows or goes.
local CENTRE = { BossTopBar = true, MinigameHud = true, TrucoScore = true, WarHud = true }
local corners = {} -- widget -> true for the top right's
local cornersHidden = false -- while a match of an event runs (game_minigame)
function TaskTier.corner(widget, fromRight)
    if not widget or widget:isDestroyed() then
        return
    end
    corners[widget] = fromRight and true or false
    widget:setOpacity(cornersHidden and 0 or 1)
    local map = widget:getParent()
    if not map then
        return
    end
    local width = map:getWidth()
    local left = fromRight and (width - widget:getMarginRight() - widget:getWidth()) or widget:getMarginLeft()
    local right = left + widget:getWidth()
    local top = 8
    for _, child in ipairs(map:getChildren()) do
        if CENTRE[child:getStyleName()] and child:isVisible() then
            -- (they hang from the top centre by their margin)
            local from = math.floor((width - child:getWidth()) / 2)
            if left < from + child:getWidth() + 8 and right + 8 > from then
                top = math.max(top, child:getMarginTop() + child:getHeight() + 8)
            end
        end
    end
    if widget:getMarginTop() ~= top then
        widget:setMarginTop(top)
    end
end

function TaskTier.hideCorners(on)
    cornersHidden = on
    TaskTier.placeCorners()
end

function TaskTier.placeCorners()
    for widget, fromRight in pairs(corners) do
        if widget:isDestroyed() then
            corners[widget] = nil
        else
            TaskTier.corner(widget, fromRight)
        end
    end
end

function TaskTier.placeCards()
    for widget in pairs(placed) do
        if widget:isDestroyed() then
            placed[widget] = nil
        elseif widget:isVisible() then
            TaskTier.placeCard(widget)
        end
    end
end
