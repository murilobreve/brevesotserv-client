-- The window of a task boss's box (the server's scripts/task_boxes, extended
-- opcode OPCODE, JSON). Using a box in the game opens it: the server rolls
-- and records the prize, then sends "result" (the box's list, the strip of
-- prizes, where it stops and the record's `pid`) and this window slides the
-- strip (gamelib PrizeReel) until the prize is under the mark; the prize is
-- given when it stops (PrizeReel.ended). The strip decides nothing: closing
-- the window or logging out loses nothing.
--   "view": the same window without opening (what a box may give), asked by
--   modules.game_taskboxes.show(key), e.g. from the Tasks window's line
--   "este boss paga: Rod II, Joias II".
-- UTF-8 here and from the server: latin1() at the boundary.

local OPCODE = 156
local DIM, TEXT, RISKY = '#a0a0a0', '#c0c0c0', '#f7a55f'
-- a grade's look on the item, by its tier (the inventory's own shaders)
local SHADERS = { [2] = 'Rarity - Uncommon', [3] = 'Rarity - Rare', [4] = 'Rarity - Epic', [5] = 'Rarity - Legendary', [6] = 'Rarity - Mythic' }
-- the prizes in rows of 9 (a box of equipment has 7 to 9; the Misteriosa a
-- row a level); the window's height without them nor the grades
local PER_ROW, CELL_WIDTH, ROW_HEIGHT = 9, 49, 62
local BASE_HEIGHT, GRADES_HEIGHT = 236, 60
-- "Pular" and "Abrir outra" are one button: a press this close to the end of
-- the strip was meant for "Pular" and opens nothing
local DOUBLE_MS = 500

local window
local reel
local current -- the last view or result: the box shown
local waiting = false
local endedAt = 0 -- when the last strip stopped, by itself or skipped

local function latin1(text)
    return (tostring(text):gsub('[\194\195][\128-\191]', function(pair)
        local a, b = pair:byte(1, 2)
        return string.char((a - 194) * 64 + b)
    end))
end

local function english()
    local locales = modules.client_locales
    local locale = locales and locales.getCurrentLocale and locales.getCurrentLocale()
    return locale ~= nil and locale.name ~= 'pt'
end

-- the text in the player's language; the arguments too are UTF-8
local function say(pt, en, ...)
    local text = english() and en or pt
    if select('#', ...) > 0 then
        text = string.format(text, ...)
    end
    return latin1(text)
end

-- a text of the server: `field` and, for the English, `fieldEn`
local function field(data, name)
    return latin1(english() and data[name .. 'En'] or data[name] or '')
end

-- "wand of vortex" -> "Wand of Vortex", as the item card writes it
local function title(name)
    return (name:gsub("(%a)([%w']*)", function(first, rest)
        local word = first .. rest
        return (word == 'of' or word == 'the') and word or first:upper() .. rest
    end):gsub('^%l', string.upper))
end

-- 46 -> "46%", 3.5 -> "3,5%" (EN "3.5%"), 0.04 -> "0,04%"
local function chanceText(value)
    value = tonumber(value) or 0
    local text = value < 0.1 and string.format('%.2f', value) or string.format('%.1f', value)
    text = text:gsub('0+$', ''):gsub('%.$', '')
    return (english() and text or text:gsub('%.', ',')) .. '%'
end

local function send(data)
    local protocol = g_game.getProtocolGame()
    if protocol then
        protocol:sendExtendedJSONOpcode(OPCODE, data)
    end
end

local function iconImage(icon)
    return PrizeReel.picture(0, icon) or '/images/game/prey/prey_select'
end

local function setPicture(widget, itemId, icon)
    local picture = PrizeReel.picture(itemId, icon, 64)
    local hasItem = not picture and (tonumber(itemId) or 0) > 0
    widget.item:setVisible(hasItem)
    if widget.icon then
        widget.icon:setVisible(not hasItem)
        if not hasItem then
            widget.icon:setImageSource(picture or iconImage(icon))
        end
    end
    if hasItem then
        widget.item:setItemId(itemId)
    end
end

-- the button: open one more of this box while the character has some
local function updateButton()
    if not window or not current then
        return
    end
    local have = tonumber(current.have) or 0
    local button = window.openButton
    if reel and reel:isRolling() then
        button:setText(say('Pular', 'Skip'))
    elseif waiting then
        button:setText(say('Abrindo...', 'Opening...'))
    else
        button:setText(say('Abrir outra (%d)', 'Open another (%d)', have))
    end
    button:setEnabled(not waiting)
    button:setVisible(have > 0 or waiting or (reel ~= nil and reel:isRolling()))
end

-- the line under the strip: a large word or two, a quiet line
local function setResult(headline, color, line, lineColor)
    window.result:setText(headline or '')
    window.result:setColor(color or '#ffffff')
    window.line:setText(line or '')
    -- (the line alone sits in the middle of the room of the two)
    window.line:setMarginTop((headline or '') == '' and -14 or 0)
    window.prizes:setMarginTop((headline or '') == '' and 18 or 4)
    window.line:setColor(lineColor or DIM)
end

-- the box: its prizes, its grades, its worth
local function drawBox(view)
    current = view
    window:setText(field(view, 'name'))
    window.worth:setText(say('Vale em média %d Hunt Points', 'Worth %d Hunt Points on average', tonumber(view.value) or 0))

    window.prizes:destroyChildren()
    -- the likeliest first
    local prizes = {}
    for index, prize in ipairs(view.prizes or {}) do
        prizes[index] = prize
        prize.at = index
    end
    table.sort(prizes, function(a, b)
        if a.chance ~= b.chance then
            return a.chance > b.chance
        end
        return a.at < b.at
    end)
    for _, prize in ipairs(prizes) do
        local cell = g_ui.createWidget('TaskBoxPrize', window.prizes)
        local name = field(prize, 'label')
        setPicture(cell.frame, prize.i, prize.c)
        cell.chance:setText(chanceText(prize.chance))
        cell.chance:setColor(prize.t and PrizeReel.tierColor(prize.t) or TEXT)
        cell.frame:setTooltip(title(name))
        -- what the item is, under the mouse (game_wiki)
        local wiki = modules.game_wiki
        if view.grades and wiki and wiki.WikiItems and wiki.WikiItems.hover and (tonumber(prize.i) or 0) > 0 then
            wiki.WikiItems.hover(cell.frame, prize.i, name)
        end
    end
    local rows = math.max(1, math.ceil(#prizes / PER_ROW))
    local high = rows * ROW_HEIGHT
    window.prizes:setSize({ width = math.min(PER_ROW, math.max(1, #prizes)) * CELL_WIDTH, height = high })

    window.shares:destroyChildren()
    window.grades:destroyChildren()
    local grades = view.grades or {}
    local room = window.shares:getWidth() - math.max(0, #grades - 1)
    local left = room
    for index = #grades, 1, -1 do
        -- (the rarest first, so that a sliver keeps its 2 px)
        local grade = grades[index]
        local share = g_ui.createWidget('TaskBoxShare', window.shares)
        window.shares:moveChildToIndex(share, 1)
        local width = index == 1 and left or math.max(2, math.floor(room * (tonumber(grade.chance) or 0) / 100))
        left = left - width
        share:setWidth(width)
        share:setBackgroundColor(PrizeReel.tierColor(grade.t))
    end
    for _, grade in ipairs(grades) do
        local label = g_ui.createWidget('TaskBoxGrade', window.grades)
        local name = grade.name == 'Comum' and say('Sem raridade', 'No rarity') or latin1(grade.name or '')
        label:setText(name .. ' ' .. chanceText(grade.chance))
        label:setColor(PrizeReel.tierColor(grade.t))
    end
    window:setHeight(BASE_HEIGHT + high + (#grades > 0 and GRADES_HEIGHT or 0))
end

local function showWindow()
    window.closeButton:setText(say('Fechar', 'Close'))
    window:show()
    window:raise()
end

local handlers = {}

function handlers.view(data)
    if reel:isRolling() then
        return
    end
    drawBox(data)
    -- at rest: the box itself, and what is in it
    reel:show({ { i = data.id, t = 1 } })
    setResult(nil, nil, field(data, 'what'))
    updateButton()
    showWindow()
end

function handlers.result(data)
    waiting = false
    reel:finish()
    drawBox(data)
    setResult()
    showWindow()
    reel:start(data)
    updateButton()
end

function handlers.message(data)
    waiting = false
    if window:isVisible() then
        setResult(nil, nil, field(data, 'text'), RISKY)
        updateButton()
    end
end

local function onOpcode(protocol, opcode, data)
    local handler = type(data) == 'table' and handlers[data.action]
    if handler then
        handler(data)
    end
end

local function onFinish(data)
    if not window then
        return
    end
    endedAt = g_clock.millis()
    local prize = data.prize or {}
    local color = PrizeReel.tierColor(prize.tier)
    local name = field(prize, 'label')
    if data.grades then
        -- (the server writes the grade after the name: "battle hammer (Rarus)")
        local grade = prize.tierName == 'Comum' and say('Sem raridade', 'No rarity') or latin1(prize.tierName or '')
        setResult(title((name:gsub(' %(%a+%)$', ''))), color, grade, color)
    else
        setResult(name, color)
    end
    updateButton()
end

-- ------------------------------------------------------------------ public

---The window for box `key` (what it may give), without opening one.
function show(key)
    if type(key) == 'string' then
        send({ action = 'view', key = key })
    elseif window then
        showWindow()
    end
end

function hide()
    if reel then
        reel:finish()
    end
    if window then
        window:hide()
    end
end

function openAnother()
    if not current then
        return
    end
    if reel:isRolling() then
        reel:finish()
        return
    end
    if waiting or (tonumber(current.have) or 0) <= 0 or g_clock.millis() - endedAt < DOUBLE_MS then
        return
    end
    waiting = true
    updateButton()
    send({ action = 'open', key = current.key })
    scheduleEvent(function()
        if waiting then
            waiting = false
            updateButton()
        end
    end, 4000)
end

local function onGameEnd()
    hide()
    current, waiting = nil, false
end

function init()
    window = g_ui.displayUI('taskboxes')
    window:hide()
    window.closeButton:setText(say('Fechar', 'Close'))
    reel = PrizeReel.create({
        box = window.reel,
        strip = window.reel.strip,
        marker = window.reel.marker,
        cellStyle = 'TaskBoxCell',
        cell = 76,
        frameMs = 16,
        shaderOf = function(tier)
            return current and current.grades and SHADERS[tonumber(tier) or 1]
        end,
        iconImage = iconImage,
        onFinish = onFinish,
    })
    ProtocolGame.registerExtendedJSONOpcode(OPCODE, onOpcode)
    connect(g_game, { onGameEnd = onGameEnd })
end

function terminate()
    disconnect(g_game, { onGameEnd = onGameEnd })
    ProtocolGame.unregisterExtendedJSONOpcode(OPCODE)
    if reel then
        reel:destroy()
    end
    if window then
        window:destroy()
    end
    window, reel, current = nil, nil, nil
end
