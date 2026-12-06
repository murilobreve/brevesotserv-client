-- The window of a task boss's box (the server's scripts/task_boxes, extended
-- opcode OPCODE, JSON). Using a box in the game opens it: the server rolls
-- and records the prize, then sends "result" (the box's list, the strip of
-- prizes, where it stops and the record's `pid`) and this window slides the
-- strip (gamelib PrizeReel) until the prize is under the mark; the prize is
-- given when it stops (PrizeReel.ended). The strip decides nothing: closing
-- the window or logging out loses nothing.
--   "view": the same window without opening (what a box may give), asked by
--   modules.game_taskboxes.show(key), e.g. from the Tasks window's line
--   "este chefe paga: Rod II, Joias II".
-- UTF-8 here and from the server: latin1() at the boundary.

local OPCODE = 156
local DIM, TEXT, RISKY = '#909090', '#c0c0c0', '#f7a55f'

local window
local reel
local current -- the last view or result: the box shown
local waiting = false

local function latin1(text)
    return (tostring(text):gsub('[\194\195][\128-\191]', function(pair)
        local a, b = pair:byte(1, 2)
        return string.char((a - 194) * 64 + b)
    end))
end

-- (the arguments too: a box's `what` from the server is UTF-8)
local function tr(text, ...)
    if select('#', ...) > 0 then
        text = string.format(text, ...)
    end
    return latin1(text)
end

-- 46 -> "46%", 3.5 -> "3,5%", 0.04 -> "0,04%"
local function chanceText(value)
    value = tonumber(value) or 0
    local text = value < 0.1 and string.format('%.2f', value) or string.format('%.1f', value)
    text = text:gsub('0+$', ''):gsub('%.$', '')
    return text:gsub('%.', ',') .. '%'
end

local function send(data)
    local protocol = g_game.getProtocolGame()
    if protocol then
        protocol:sendExtendedJSONOpcode(OPCODE, data)
    end
end

local function iconImage(icon)
    return '/images/game/prey/prey_select'
end

local function setPicture(widget, itemId, icon)
    local hasItem = (tonumber(itemId) or 0) > 0
    widget.item:setVisible(hasItem)
    if widget.icon then
        widget.icon:setVisible(not hasItem)
        if not hasItem then
            widget.icon:setImageSource(iconImage(icon))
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
        button:setText(tr('Pular'))
        button:setEnabled(true)
    elseif waiting then
        button:setText(tr('Abrindo...'))
        button:setEnabled(false)
    else
        button:setText(have > 0 and tr('Abrir outra (%d)', have) or tr('Abrir outra'))
        button:setEnabled(have > 0)
    end
end

-- the box on top, its list and its grade table
local function drawBox(view)
    current = view
    window:setText(tr(view.name or 'Caixa'))
    window.picture.item:setItemId(view.id or 0)
    window.name:setText(tr(view.name or ''))
    local facts = tr('Vale em média %d Hunt Points', tonumber(view.value) or 0)
    if view.have then
        facts = facts .. tr(' · Você tem %d', tonumber(view.have) or 0)
    end
    window.facts:setText(facts)
    window.listPanel:setText(tr('O que pode vir: %s', view.what or ''))

    local list = window.listPanel.list
    list:destroyChildren()
    local cells = {}
    for index, prize in ipairs(view.prizes or {}) do
        local row = g_ui.createWidget('TaskBoxRow', list)
        if index % 2 == 0 then
            row:setBackgroundColor('#ffffff0a')
        end
        setPicture(row.frame, prize.i, prize.c)
        row.name:setText(tr(prize.label or ''))
        row.name:setColor(prize.t and PrizeReel.tierColor(prize.t) or TEXT)
        row.chance:setText(chanceText(prize.chance))
        -- what the item is, under the mouse (game_wiki)
        local wiki = modules.game_wiki
        if view.grades and wiki and wiki.WikiItems and wiki.WikiItems.hover and (tonumber(prize.i) or 0) > 0 then
            wiki.WikiItems.hover(row.frame, prize.i, tr(prize.label or ''))
        end
        cells[#cells + 1] = { i = prize.i, c = prize.c, t = prize.t or 1, tip = tr(prize.label or '') .. ' (' .. chanceText(prize.chance) .. ')' }
    end

    window.grades:destroyChildren()
    for _, grade in ipairs(view.grades or {}) do
        local label = g_ui.createWidget('TaskBoxGrade', window.grades)
        label:setText(tr(grade.name or '') .. ' ' .. chanceText(grade.chance))
        label:setColor(PrizeReel.tierColor(grade.t))
    end
    if not view.grades then
        local label = g_ui.createWidget('TaskBoxGrade', window.grades)
        label:setColor(DIM)
        -- (a grid cell of 140 px: a longer line is cut)
        label:setText(tr('Entregue ao parar.'))
    end
    return cells
end

local function show()
    window:show()
    window:raise()
end

local handlers = {}

function handlers.view(data)
    if reel:isRolling() then
        return
    end
    local cells = drawBox(data)
    reel:show(cells)
    window.result:setColor(DIM)
    window.result:setText(data.grades and tr('Um item da lista, com a raridade sorteada embaixo.') or '')
    updateButton()
    show()
end

function handlers.result(data)
    waiting = false
    reel:finish()
    drawBox(data)
    window.result:setText('')
    show()
    reel:start(data)
    updateButton()
end

function handlers.message(data)
    waiting = false
    if window:isVisible() then
        window.result:setColor(RISKY)
        window.result:setText(tr(data.text or ''))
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
    local prize = data.prize or {}
    window.result:setColor(PrizeReel.tierColor(prize.tier))
    window.result:setText(tr(prize.label or ''))
    if prize.kept then
        window.result:setColor(RISKY)
        window.result:setText(tr(data.text or ''))
    end
    updateButton()
end

-- ------------------------------------------------------------------ public

---The window for box `key` (what it may give), without opening one.
function show(key)
    if type(key) == 'string' then
        send({ action = 'view', key = key })
    elseif window then
        window:show()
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
    if waiting or (tonumber(current.have) or 0) <= 0 then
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
    window.closeButton:setText(tr('Fechar'))
    reel = PrizeReel.create({
        box = window.reel,
        strip = window.reel.strip,
        marker = window.reel.marker,
        cellStyle = 'TaskBoxCell',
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
