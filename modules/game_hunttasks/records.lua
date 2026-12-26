-- The Recordes window (round 4, the owner 2026-12-06: "um ranking de cada
-- task e quanto tempo o cara terminou"): a monster of the tasks on the left,
-- its three difficulties' top 10 on the right, this week or all time, his
-- own line lit (and shown under the top when he is not in it), and "Seus
-- recordes", his best time of every task he finished. Asks the server's
-- hunt_tasks/10_results.lua with opcode 122 action `records`; the answer
-- comes as action `records` (TaskBuild's handlers pass it here).

TaskRecords = {}

local window
local sendFn
local mode = 'week'
local picked -- the monster's name (the server's key)
local answer -- the server's last `records`
local MEDAL_COLORS = { ouro = '#e2a443', prata = '#c0c0c0', bronze = '#f7a55f' }

local function latin1(text)
    return (tostring(text):gsub('[\194\195][\128-\191]', function(pair)
        local a, b = pair:byte(1, 2)
        return string.char((a - 194) * 64 + b)
    end))
end

local function say(pt, en, ...)
    return TaskCall.say(pt, en, ...)
end

local function timeText(seconds)
    return TaskCall and TaskCall.timeText(seconds) or tostring(seconds)
end

-- the monsters of the tasks: the free task's list and the Linked steps
local function monsters()
    local tasks = modules.game_hunttasks
    local state = tasks and tasks.getState and tasks.getState()
    local seen, list = {}, {}
    local function add(name, label)
        if name and name ~= '' and not seen[name:lower()] then
            seen[name:lower()] = true
            list[#list + 1] = { name = name, label = label or name }
        end
    end
    for _, step in ipairs(state and state.trail and state.trail.steps or {}) do
        add(step.record or step.name, step.record or step.name)
    end
    for _, choice in ipairs(tasks and tasks.getChoices and tasks.getChoices() or {}) do
        add(choice.name, choice.label)
    end
    table.sort(list, function(a, b) return a.label:lower() < b.label:lower() end)
    return list
end

-- (a moment later: the server drops a request within 400 ms of the last,
-- and opening the window also asks for the free task's list)
local askEvent
local function ask()
    if askEvent then
        removeEvent(askEvent)
    end
    askEvent = scheduleEvent(function()
        askEvent = nil
        if picked and sendFn then
            sendFn({ action = 'records', monster = picked })
            -- (a request dropped by the server's 400 ms rule: once more)
            local asked = picked
            askEvent = scheduleEvent(function()
                askEvent = nil
                if not answer and picked == asked and window and window:isVisible() and sendFn then
                    sendFn({ action = 'records', monster = picked })
                end
            end, 2500)
        end
    end, 500)
end

function TaskRecords.renderList()
    if not window or not window:isVisible() then
        return
    end
    local list = window.monsters.list
    list:destroyChildren()
    local query = window.monsters.search:getText():lower()
    for _, entry in ipairs(monsters()) do
        if query == '' or entry.label:lower():find(query, 1, true) then
            local row = g_ui.createWidget('TaskRecordMonster', list)
            row.name:setText(entry.label)
            local function pick()
                if picked ~= entry.name then
                    picked = entry.name
                    answer = nil
                    TaskRecords.render()
                    ask()
                end
            end
            row.onFocusChange = function(widget, focused)
                widget.name:setColor(focused and '#ffffff' or '#c0c0c0')
                if focused then
                    pick()
                end
            end
            -- (a search that leaves one row focuses it as it is made, before
            -- this handler: the click must pick it too)
            row.onClick = pick
            if entry.name == picked then
                list:focusChild(row, KeyboardFocusReason)
            end
        end
    end
end

local function line(parent, row)
    local widget = g_ui.createWidget('TaskRecordLine', parent)
    widget.pos:setText(row.pos and (tostring(row.pos) .. '.') or '')
    widget.name:setText(row.name or '')
    widget.time:setText(timeText(row.secs or 0))
    widget.medal:setBackgroundColor(MEDAL_COLORS[row.medal] or MEDAL_COLORS.bronze)
    local medal = TaskCall and TaskCall.medalName(row.medal) or ''
    widget:setTooltip(row.at and string.format('%s \183 %s \183 %s', timeText(row.secs or 0), medal, os.date('%d/%m/%Y', tonumber(row.at))) or '')
    if row.me then
        widget:setBackgroundColor('#585858')
        widget.name:setColor('#ffffff')
    end
    return widget
end

function TaskRecords.render()
    if not window then
        return
    end
    window.weekTab:setChecked(mode == 'week')
    window.allTab:setChecked(mode == 'all')
    window.mineTab:setChecked(mode == 'mine')
    local columns, mine = window.columns, window.mine
    columns:setVisible(mode ~= 'mine')
    mine:setVisible(mode == 'mine')
    window.note:setText(say('Ouro: em metade do tempo esperado da task (o relógio do Difícil, sem o mínimo de 15 min); Prata: em 3/4; Bronze: terminar. O tempo conta da primeira kill e para na cidade.',
        'Gold: in half the task\'s expected time (the Hard clock, without its 15-min least); Silver: in 3/4 of it; Bronze: finishing. The time counts from the first kill and stops in the city.'))
    if mode == 'mine' then
        window.caption:setText(say('Seu melhor tempo em cada task', 'Your best time on each task'))
        mine:destroyChildren()
        local list = answer and answer.mine or {}
        if #list == 0 then
            local empty = g_ui.createWidget('TaskRecordLine', mine)
            empty.name:setText(answer and say('Nenhuma task terminada com tempo ainda.', 'No task finished with a time yet.') or say('Escolha um monstro para carregar.', 'Pick a monster to load.'))
        end
        for _, entry in ipairs(list) do
            -- (the server keeps the names in lower case: "brimstone bug")
            local name = tostring(entry.monster or ''):gsub("(%a)([%w']*)", function(first, rest)
                return first:upper() .. rest
            end)
            local widget = line(mine, { name = name, secs = entry.secs })
            widget.medal:setVisible(false)
            -- the skulls before the time, never over it
            local chip = TaskTier.chip(widget, entry.degree, true)
            chip:addAnchor(AnchorRight, 'time', AnchorLeft)
            chip:addAnchor(AnchorVerticalCenter, 'parent', AnchorVerticalCenter)
            chip:setMarginRight(6)
        end
        return
    end
    window.caption:setText(picked and (picked .. ': ' .. (mode == 'week' and say('esta semana', 'this week') or say('todos os tempos', 'all time'))) or say('Escolha um monstro na lista', 'Pick a monster in the list'))
    columns:destroyChildren()
    local width = math.floor(((columns:getWidth() > 0 and columns:getWidth() or 540) - 12) / 3)
    for _, key in ipairs(TaskTier.KEYS) do
        local column = g_ui.createWidget('TaskRecordColumn', columns)
        column:setWidth(width)
        TaskTier.fill(column.chip, key)
        local entry
        for _, degree in ipairs(answer and answer.degrees or {}) do
            if degree.key == key then
                entry = degree
            end
        end
        local rows = entry and entry[mode] or {}
        local me = entry and entry[mode .. 'Me']
        if #rows == 0 then
            local empty = g_ui.createWidget('TaskRecordLine', column.lines)
            empty.name:setText(answer and say('Ninguém', 'Nobody') or '...')
            empty.medal:setVisible(false)
        end
        local shownMe = false
        for _, row in ipairs(rows) do
            line(column.lines, row)
            shownMe = shownMe or row.me ~= nil
        end
        -- his own line under the top when he is not in it
        if me and not shownMe then
            local dots = g_ui.createWidget('TaskRecordLine', column.lines)
            dots.name:setText('...')
            dots.medal:setVisible(false)
            line(column.lines, me)
        end
    end
end

function TaskRecords.setMode(which)
    mode = which
    TaskRecords.render()
end

function TaskRecords.show(monster)
    if not window then
        window = g_ui.displayUI('records')
        window:setText(say('Recordes das tasks', 'Task records'))
        window.weekTab:setText(say('Esta semana', 'This week'))
        window.allTab:setText(say('Sempre', 'All time'))
        window.mineTab:setText(say('Seus recordes', 'Your records'))
        window.monsters:setText(say('Monstros', 'Monsters'))
        window.closeButton:setText(say('Fechar', 'Close'))
    end
    picked = monster or picked
    answer = nil
    window:show()
    window:raise()
    window:focus()
    TaskRecords.renderList()
    TaskRecords.render()
    ask()
end

function TaskRecords.hide()
    if window then
        window:hide()
    end
end

function TaskRecords.onAnswer(data)
    if not window or not window:isVisible() then
        return
    end
    if data.monster and picked and data.monster:lower() ~= picked:lower() then
        return
    end
    answer = data
    TaskRecords.render()
end

function TaskRecords.init(sender)
    sendFn = sender
end

function TaskRecords.terminate()
    if window then
        window:destroy()
        window = nil
    end
    answer, picked, sendFn = nil, nil, nil
end
