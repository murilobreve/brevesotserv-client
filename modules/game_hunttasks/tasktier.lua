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

-- A new chip in `parent` for `key` (the style lives in tasktier.otui).
function TaskTier.chip(parent, key, bare)
    local chip = g_ui.createWidget('TaskTierChip', parent)
    TaskTier.fill(chip, key, bare)
    return chip
end
