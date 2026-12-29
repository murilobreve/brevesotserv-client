-- The Ranking page: "where you got to" (Phase 3 of the
-- interface work). The owner, 2026-12-06: "eu queria um leaderboard das
-- tasks, onde você chegou"; the Hunt Board's coin ranking went ("esse pode
-- tirar"), the task rankings stay ("mas os das tasks mantém"); the proposal
-- approved the same day ("pode fazer segundo sua recomendação").
--
-- Three views, as the Tasks window's tabs:
--   * Campeonato da semana: one table across every task (the server's
--     task_ranking/championship.lua): #, player, tasks, the three medals,
--     the records he holds, points; his own row lit, and pinned under the
--     top when he is outside it; last week's champion over it, the rule
--     under it. Tibia's Highscores idiom: a header, plain rows.
--   * Recordes por monstro: the Recordes window that was three clicks deep
--     behind the Tasks window's footer (its button opens this view now): a
--     monster of the tasks, its three difficulties' top 10, this week or all
--     time, and the medals' times for him ("Medalha de Ouro: até 15:00").
--   * Os meus: his best time and medal of each task, and his line of this
--     week and of last week ("semana passada: 7º, 13 pontos").
--
-- It talks through the Tasks window's opcode (122): requests `{ action =
-- "ranking", view = "week"|"records"|"mine" }`, answers of the same action
-- come through game_hunttasks (onTaskOpcode hands every message to
-- onTaskMessage here). The state's `ranking` says the server keeps the
-- championship; a server without it (older) has no championship view: the
-- page opens on the records, asked with the old `records` action.
-- Nothing here runs per frame: the closing countdown is redrawn once a
-- minute while the page shows.
--
-- Local QA: modules.game_taskranking.demo(case) feeds made-up answers
-- through the same handler (cases: full, inside, empty, nomedal, long,
-- records, norecords, mine, old); demo() alone lists them.

local OPCODE = 122
local MEDAL_KEYS = { 'ouro', 'prata', 'bronze' }
local MEDAL_COLORS = { ouro = '#f2c84b', prata = '#c0c0c0', bronze = '#b5713a' } -- gold and bronze told apart at 7 px (the Recordes window's were alike)
local DIM = '#909090'
local TEXT = '#c0c0c0'
local CHOSEN = '#ffffff'
local CHOSEN_ROW = '#50565e'
local TOP = 10

local window
local featureButton
local view = 'week' -- 'week' | 'records' | 'mine'
local period = 'week' -- the records' 'week' | 'all'
local answers = {} -- view -> the server's last answer
local timeOffset = 0 -- the server's clock minus ours
local picked -- the records' monster: { key, label, needs = { free, linked } }
local askEvent, tickEvent
local demoMode = false
local legacy = false -- a server with no championship (no `ranking` in its state)

-- ---------------------------------------------------------------- words

local function english()
    local locales = modules.client_locales
    local locale = locales and locales.getCurrentLocale and locales.getCurrentLocale()
    return locale ~= nil and locale.name ~= 'pt'
end

-- this file is UTF-8; the fonts draw one glyph per byte (Latin-1)
local function latin1(text)
    return (tostring(text):gsub('[\194\195][\128-\191]', function(pair)
        local a, b = pair:byte(1, 2)
        return string.char((a - 194) * 64 + b)
    end))
end

local function latin1Table(value)
    if type(value) == 'string' then
        return latin1(value)
    elseif type(value) == 'table' then
        for k, v in pairs(value) do
            value[k] = latin1Table(v)
        end
    end
    return value
end

-- the text in the player's language (Portuguese first), in Latin-1
local function say(pt, en, ...)
    local text = english() and en or pt
    if select('#', ...) > 0 then
        text = string.format(text, ...)
    end
    return latin1(text)
end

local function numberText(value)
    local text = tostring(math.floor(tonumber(value) or 0))
    local sep = english() and ',' or '.'
    while true do
        local replaced, count = text:gsub('^(-?%d+)(%d%d%d)', '%1' .. sep .. '%2')
        text = replaced
        if count == 0 then
            return text
        end
    end
end

-- 761 -> "12:41", 3725 -> "1:02:05"
local function timeText(seconds)
    seconds = math.max(0, math.floor((tonumber(seconds) or 0) + 0.5))
    if seconds >= 3600 then
        return string.format('%d:%02d:%02d', math.floor(seconds / 3600), math.floor(seconds % 3600 / 60), seconds % 60)
    end
    return string.format('%d:%02d', math.floor(seconds / 60), seconds % 60)
end

-- 7 -> "7º" / "7th"
local function ordinal(n)
    n = tonumber(n) or 0
    if not english() then
        return n .. '\186'
    end
    local tens = n % 100
    local suffix = (tens >= 11 and tens <= 13) and 'th' or ({ 'st', 'nd', 'rd' })[n % 10] or 'th'
    return n .. suffix
end

local function pointsWord(n)
    if english() then
        return n == 1 and 'point' or 'points'
    end
    return n == 1 and 'ponto' or 'pontos'
end

local function medalName(key)
    if key == 'ouro' then
        return say('Ouro', 'Gold')
    elseif key == 'prata' then
        return say('Prata', 'Silver')
    end
    return 'Bronze'
end

-- "Medalha de Ouro" (D5 of Phase 1: a medal always with its noun)
local function medalFull(key)
    if key == 'ouro' then
        return say('Medalha de Ouro', 'Gold Medal')
    elseif key == 'prata' then
        return say('Medalha de Prata', 'Silver Medal')
    end
    return say('Medalha de Bronze', 'Bronze Medal')
end

-- the difficulty's skulls and word (game_hunttasks' TaskTier), or its word
local function tierChip(parent, key)
    local tasks = modules.game_hunttasks
    local tier = tasks and tasks.TaskTier
    if tier and tier.chip then
        return tier.chip(parent, key)
    end
    local label = g_ui.createWidget('Label', parent)
    label:setText(({ normal = 'Normal', heroic = say('Difícil', 'Hard'), mythic = say('Insano', 'Insane') })[key] or key)
    return label
end

-- ---------------------------------------------------------------- talk

local function send(data)
    if demoMode then
        return
    end
    local protocol = g_game.getProtocolGame()
    if protocol then
        data.v = 2
        protocol:sendExtendedJSONOpcode(OPCODE, data)
    end
end

local function taskState()
    local tasks = modules.game_hunttasks
    return tasks and tasks.getState and tasks.getState() or nil
end

-- whether the server keeps the championship: its state says `ranking`; a
-- state without it is an older server; no state yet: assume it does
local function hasChampionship()
    if demoMode then
        return not legacy
    end
    local state = taskState()
    if state then
        legacy = not state.ranking
    end
    return not legacy
end

-- the request of the view shown (a moment later and once more: the server
-- drops a request within 400 ms of the player's last one)
local function requestOf(which)
    if which == 'records' then
        if not picked then
            return nil
        end
        if legacy then
            return { action = 'records', monster = picked.key }
        end
        -- (no holes: a free task's need first, then a Linked step's)
        local needs = {}
        needs[#needs + 1] = picked.needs.free
        needs[#needs + 1] = picked.needs.linked
        return { action = 'ranking', view = 'records', monster = picked.key, needs = needs }
    elseif which == 'mine' then
        if legacy then
            -- (an older server answers his bests only with a monster's records)
            local any = picked and picked.key
            if not any then
                local state = taskState()
                local step = state and state.trail and state.trail.steps and state.trail.steps[1]
                any = step and step.name or 'Troll'
            end
            return { action = 'records', monster = any }
        end
        return { action = 'ranking', view = 'mine' }
    end
    return { action = 'ranking', view = 'week' }
end

local function ask()
    if askEvent then
        removeEvent(askEvent)
    end
    local which = view
    askEvent = scheduleEvent(function()
        askEvent = nil
        local request = requestOf(which)
        if not request or not window or not window:isVisible() then
            return
        end
        local before = answers[which]
        send(request)
        askEvent = scheduleEvent(function()
            askEvent = nil
            if answers[which] == before and view == which and window and window:isVisible() then
                send(requestOf(which) or request)
            end
        end, 2500)
    end, 450)
end

-- ---------------------------------------------------------------- the week

local function setMedal(widget, key, count)
    widget.square:setBackgroundColor(MEDAL_COLORS[key])
    widget.count:setText(tostring(count or 0))
    widget.count:setColor((count or 0) > 0 and TEXT or DIM)
end

local function fillRow(row, data, rules, chests)
    row.pos:setText(data.pos and (tostring(data.pos) .. '.') or '-')
    row.name:setText(data.name or '')
    row.tasks:setText(numberText(data.tasks))
    for _, key in ipairs(MEDAL_KEYS) do
        setMedal(row.medals[key], key, data[key])
        row.medals[key]:setTooltip(say('%s: %d (%d %s cada)', '%s: %d (%d %s each)', medalFull(key), data[key] or 0, rules[key] or 0, pointsWord(rules[key] or 0)))
    end
    row.records:setText(numberText(data.records))
    row.records:setColor((data.records or 0) > 0 and TEXT or DIM)
    row.points:setText(numberText(data.points))
    if (chests or 0) > 0 then
        row.prize:setText('x' .. chests)
        row.prize:setTooltip(say('Se a semana fechasse agora: %d %s.', 'If the week closed now: %d %s.', chests, chests == 1 and say('Baú da Semana', 'Weekly Chest') or say('Baús da Semana', 'Weekly Chests')))
        row.prize:setVisible(true)
    end
    if data.me then
        -- his own row: the chosen row's look (the kit's #50565e, white text)
        row:setBackgroundColor(CHOSEN_ROW)
        row.name:setColor(CHOSEN)
        row.pos:setColor(CHOSEN)
        row.tasks:setColor(CHOSEN)
        row.points:setColor(CHOSEN)
        if (data.records or 0) > 0 then
            row.records:setColor(CHOSEN)
        end
        row:setTooltip(say('Você', 'You'))
    end
end

local function closesText(data)
    local left = math.max(0, (tonumber(data.endsAt) or 0) - (os.time() + timeOffset))
    local days, hours, minutes = math.floor(left / 86400), math.floor(left % 86400 / 3600), math.floor(left % 3600 / 60)
    local rest
    if days > 0 then
        rest = say('%dd %dh', '%dd %dh', days, hours)
    elseif hours > 0 then
        rest = say('%dh %02dmin', '%dh %02dmin', hours, minutes)
    else
        rest = say('%d min', '%d min', math.max(1, minutes))
    end
    return say('Fecha em %s', 'Closes in %s', rest)
end

local function renderWeek()
    local panel = window.weekPanel
    local data = answers.week
    local rules = (data and data.rules) or { ouro = 3, prata = 2, bronze = 1, record = 2 }
    panel.headPos:setText('#')
    panel.headName:setText(say('Jogador', 'Player'))
    panel.headTasks:setText('Tasks')
    panel.headMedals:setText(say('Medalhas', 'Medals'))
    panel.headRecords:setText(say('Recordes', 'Records'))
    panel.headPoints:setText(say('Pontos', 'Points'))
    panel.headTasks:setTooltip(say('Tasks terminadas nesta semana (livres e Linked Tasks).', 'Tasks finished this week (free and Linked Tasks).'))
    panel.headMedals:setTooltip(say('Medalha de Ouro, de Prata e de Bronze das tasks da semana.', 'Gold, Silver and Bronze Medals of the week\'s tasks.'))
    panel.headRecords:setTooltip(say('Recordes do servidor desta semana que ele segura agora: +%d cada, até alguém bater.', 'Server records of this week he holds now: +%d each, until someone beats them.', rules.record or 2))
    panel.headPoints:setTooltip(say('Ouro %d, Prata %d, Bronze %d; recorde do servidor +%d.',
        'Gold %d, Silver %d, Bronze %d; server record +%d.',
        rules.ouro or 3, rules.prata or 2, rules.bronze or 1, rules.record or 2))
    local list = panel.rows
    list:destroyChildren()
    if not data then
        panel.last:setText('')
        window.closes:setText('')
        local wait = g_ui.createWidget('RankNote', list)
        wait:setText(say('Carregando o campeonato...', 'Loading the championship...'))
        return
    end
    window.closes:setText(closesText(data))
    if data.last and data.last.name then
        panel.last:setText(say('Semana passada: %s, %s %s', 'Last week: %s, %s %s', data.last.name, numberText(data.last.points), pointsWord(data.last.points)))
    else
        panel.last:setText('')
    end
    -- (an older server has no prizes)
    local prizes, least = data.prizes or {}, tonumber(data.prizeMin) or 0
    panel.note:setText(#prizes > 0 and say('Os %d primeiros ganham o Baú da Semana na segunda, 0h (mínimo de %d pontos).',
        'The first %d win the Weekly Chest on Monday, 0:00 (at least %d points).', #prizes, least) or '')
    local top = data.top or {}
    local shownMe = false
    for i, entry in ipairs(top) do
        if i > TOP then
            break
        end
        local row = g_ui.createWidget('RankRow', list)
        if i % 2 == 0 then
            row:setBackgroundColor('#ffffff0a')
        end
        fillRow(row, entry, rules, (tonumber(entry.points) or 0) >= least and prizes[tonumber(entry.pos) or i] or 0)
        shownMe = shownMe or entry.me ~= nil
    end
    if #top == 0 then
        local empty = g_ui.createWidget('RankNote', list)
        empty:setText(say('Ninguém ainda: a primeira task já põe você aqui.', 'Nobody yet: the first task puts you here.'))
    end
    local me = data.me
    if me and not shownMe then
        g_ui.createWidget('RankGap', list)
        local row = g_ui.createWidget('RankRow', list)
        if me.pos then
            fillRow(row, me, rules)
        else
            -- no task this week: his name and what puts him on the table
            fillRow(row, me, rules)
            row.pos:setText('-')
            row.name:setText(me.name or '')
            for _, widget in ipairs({ row.tasks, row.medals, row.records, row.points }) do
                widget:setVisible(false)
            end
            row.name:addAnchor(AnchorRight, 'parent', AnchorRight)
        end
    end
end

-- ---------------------------------------------------------------- records

-- the monsters of the tasks: the free task's list and the Linked Tasks'
-- steps. A step's name is its label ("Humans", the server's taskLabel), a
-- free task's its monster ("Vile Grandmaster", label "Humans"): two lists
-- of records with one label tell which is the Linked Tasks' one (the
-- Recordes window listed "Humans" twice, 2026-12-06 audit)
local function monsters()
    local tasks = modules.game_hunttasks
    local state = taskState()
    local byKey, list = {}, {}
    local function add(key, label, need, kind)
        if not key or key == '' then
            return
        end
        local entry = byKey[key:lower()]
        if not entry then
            entry = { key = key, label = label or key, needs = {} }
            byKey[key:lower()] = entry
            list[#list + 1] = entry
        end
        entry.needs[kind] = entry.needs[kind] or tonumber(need)
        entry.linked = entry.linked or kind == 'linked'
        entry.free = entry.free or kind == 'free'
    end
    for _, choice in ipairs(tasks and tasks.getChoices and tasks.getChoices() or {}) do
        add(choice.name, choice.label, choice.need, 'free')
    end
    for _, step in ipairs(state and state.trail and state.trail.steps or {}) do
        -- (`record`: the monster its times are kept under, when it shows another)
        add(step.record or step.name, step.record or step.name, step.need, 'linked')
    end
    local labels = {}
    for _, entry in ipairs(list) do
        labels[entry.label:lower()] = (labels[entry.label:lower()] or 0) + 1
    end
    for _, entry in ipairs(list) do
        entry.shown = entry.label
        if labels[entry.label:lower()] > 1 and entry.linked and not entry.free then
            entry.shown = entry.label .. ' (Linked)'
        end
    end
    table.sort(list, function(a, b)
        if a.shown:lower() ~= b.shown:lower() then
            return a.shown:lower() < b.shown:lower()
        end
        return a.key < b.key
    end)
    return list
end

function renderMonsters()
    if not window then
        return
    end
    local section = window.recordsPanel.monsters
    local list = section.list
    list:destroyChildren()
    local query = section.search:getText():lower()
    for _, entry in ipairs(monsters()) do
        if query == '' or entry.shown:lower():find(query, 1, true) then
            local row = g_ui.createWidget('RankMonster', list)
            row.name:setText(entry.shown)
            local function pick()
                if not picked or picked.key ~= entry.key then
                    picked = entry
                    answers.records = nil
                    renderRecords()
                    ask()
                end
            end
            row.onFocusChange = function(widget, focused)
                widget.name:setColor(focused and CHOSEN or TEXT)
                if focused then
                    pick()
                end
            end
            row.onClick = pick
            if picked and entry.key == picked.key then
                -- (the entry may be a new table: keep its needs)
                picked = entry
                list:focusChild(row, KeyboardFocusReason)
                -- (after the list's layout, or it stops a row short)
                scheduleEvent(function()
                    if not row:isDestroyed() then
                        list:ensureChildVisible(row)
                    end
                end, 50)
            end
        end
    end
end

-- a name cut to `width` pixels with "..." (a column is about 80 px)
local function fitText(label, text, width)
    label:setText(text)
    if not width or width <= 0 or label:getTextSize().width <= width then
        return text
    end
    local cut = text
    while #cut > 1 do
        cut = cut:sub(1, -2):gsub('%s+$', '')
        label:setText(cut .. '...')
        if label:getTextSize().width <= width then
            break
        end
    end
    return cut .. '...'
end

local function timeLine(parent, row, nameWidth)
    local widget = g_ui.createWidget('RankTimeLine', parent)
    widget.pos:setText(row.pos and (tostring(row.pos) .. '.') or '')
    fitText(widget.name, row.name or '', nameWidth)
    widget.time:setText(timeText(row.secs or 0))
    widget.medal:setBackgroundColor(MEDAL_COLORS[row.medal] or MEDAL_COLORS.bronze)
    if row.at then
        widget:setTooltip(string.format('%s \183 %s \183 %s \183 %s', row.name or '', timeText(row.secs or 0), medalFull(row.medal), os.date('%d/%m/%Y', tonumber(row.at))))
    end
    if row.me then
        widget:setBackgroundColor(CHOSEN_ROW)
        widget.name:setColor(CHOSEN)
        widget.time:setColor(CHOSEN)
        widget.pos:setColor(CHOSEN)
    end
    return widget
end

-- the medals' times for him: one line a task size (a free task of 390
-- kills and the Linked Tasks' step of 50 share a monster's records)
local function medalNote(data)
    local lines = {}
    local at = data and data.medalAt
    if type(at) == 'table' and at.ouro then
        at = { at }
    end
    for _, m in ipairs(type(at) == 'table' and at or {}) do
        local kind = say('Para você: ', 'For you: ')
        if picked and picked.needs.free and picked.needs.linked then
            kind = (tonumber(m.need) == tonumber(picked.needs.linked)) and say('Começando agora, Linked Task de %d: ', 'Linked Task of %d: ', m.need) or say('Começando agora, task livre de %d: ', 'Free task of %d: ', m.need)
        end
        -- (the owner's words, the audit 2.4: the caption says the time)
        lines[#lines + 1] = kind .. say('Ouro até %s, Prata até %s.', 'Gold Medal up to %s, Silver up to %s, Bronze for finishing.', timeText(m.ouro), timeText(m.prata))
    end
    if #lines == 0 then
        return say('Medalha de Ouro na metade do tempo esperado da task, Prata em 3/4, Bronze por terminar. O tempo conta da primeira kill e para na cidade.',
            'Gold Medal in half the task\'s expected time, Silver in 3/4, Bronze for finishing. The time counts from the first kill and stops in the city.')
    end
    return table.concat(lines, '\n')
end

function renderRecords()
    if not window then
        return
    end
    local panel = window.recordsPanel
    panel.weekRecTab:setChecked(period == 'week')
    panel.allRecTab:setChecked(period == 'all')
    local data = answers.records
    if data and picked and data.monster and data.monster:lower() ~= picked.key:lower() then
        data = nil
    end
    panel.caption:setText(picked and (picked.shown or picked.label) or say('Escolha um monstro', 'Pick a monster'))
    panel.medalNote:setText(medalNote(data))
    local columns = panel.columns
    columns:destroyChildren()
    local width = math.floor(((columns:getWidth() > 0 and columns:getWidth() or 512) - 12) / 3)
    for _, key in ipairs({ 'normal', 'heroic', 'mythic' }) do
        local column = g_ui.createWidget('RankTimeColumn', columns)
        column:setWidth(width)
        local tasks = modules.game_hunttasks
        if tasks and tasks.TaskTier then
            tasks.TaskTier.fill(column.chip, key)
        end
        local entry
        for _, degree in ipairs(data and data.degrees or {}) do
            if degree.key == key then
                entry = degree
            end
        end
        local rows = entry and entry[period] or {}
        local me = entry and entry[period .. 'Me']
        if #rows == 0 then
            local empty = g_ui.createWidget('RankTimeLine', column.lines)
            empty.name:setText(not picked and '' or data and say('Ninguém', 'Nobody') or '...')
            empty.name:setColor(DIM)
            empty.medal:setVisible(false)
        end
        local shownMe = false
        -- (the column's padding 8, place 18, time 46, medal 7, margins 13)
        local nameWidth = width - 92
        for _, row in ipairs(rows) do
            timeLine(column.lines, row, nameWidth)
            shownMe = shownMe or row.me ~= nil
        end
        -- his own line under the top when he is not in it
        if me and not shownMe then
            local dots = g_ui.createWidget('RankTimeLine', column.lines)
            dots.name:setText('...')
            dots.medal:setVisible(false)
            timeLine(column.lines, me, nameWidth)
        end
    end
end

-- ---------------------------------------------------------------- mine

-- "brimstone bug" -> "Brimstone Bug" (an older server's names)
local function titleCase(text)
    return (tostring(text or ''):gsub("(%a)([%w']*)", function(first, rest)
        return first:upper() .. rest
    end))
end

local function renderMine()
    local panel = window.minePanel
    local data = answers.mine
    panel.headTask:setText('Task')
    panel.headTier:setText(say('Dificuldade', 'Difficulty'))
    panel.headTime:setText(say('Seu melhor tempo', 'Your best time'))
    panel.headMedal:setText(say('Medalha', 'Medal'))
    local me = data and data.me
    if not data then
        panel.weekLine:setText(say('Carregando...', 'Loading...'))
        panel.lastLine:setText('')
    elseif legacy then
        panel.weekLine:setText('')
        panel.lastLine:setText('')
    else
        if me and me.pos then
            panel.weekLine:setText(say('Esta semana: %s de %d, %s %s (tasks: %d; Ouro %d, Prata %d, Bronze %d; recordes que segura: %d)',
                'This week: %s of %d, %s %s (tasks: %d; Gold %d, Silver %d, Bronze %d; records held: %d)',
                ordinal(me.pos), data.players or 0, numberText(me.points), pointsWord(me.points), me.tasks or 0, me.ouro or 0, me.prata or 0, me.bronze or 0, me.records or 0))
        else
            panel.weekLine:setText('')
        end
        local last = data.lastMe
        if last and last.pos then
            panel.lastLine:setText(say('Semana passada: %s de %d, %s %s', 'Last week: %s of %d, %s %s', ordinal(last.pos), last.of or 0, numberText(last.points), pointsWord(last.points)))
        else
            panel.lastLine:setText('')
        end
    end
    local list = panel.mineList
    list:destroyChildren()
    local entries = data and data.mine or {}
    if data and #entries == 0 then
        local empty = g_ui.createWidget('RankNote', list)
        empty:setText(say('Nenhuma task terminada com tempo ainda.', 'No task finished with a time yet.'))
    end
    for i, entry in ipairs(entries) do
        local row = g_ui.createWidget('RankMineRow', list)
        if i % 2 == 0 then
            row:setBackgroundColor('#ffffff0a')
        end
        row.name:setText(entry.label or titleCase(entry.monster))
        local chip = tierChip(row.tier, entry.degree)
        chip:addAnchor(AnchorLeft, 'parent', AnchorLeft)
        chip:addAnchor(AnchorVerticalCenter, 'parent', AnchorVerticalCenter)
        row.time:setText(timeText(entry.secs))
        if entry.medal then
            row.medal.square:setBackgroundColor(MEDAL_COLORS[entry.medal])
            row.medal.count:setText(medalName(entry.medal))
        else
            -- (past the 200 times a list keeps: the medal is not known)
            row.medal.square:setVisible(false)
            row.medal.count:setText('')
        end
    end
end

-- ---------------------------------------------------------------- the page

local function render()
    if not window then
        return
    end
    local champ = hasChampionship()
    if not champ and view == 'week' then
        view = 'records'
    end
    window.weekTab:setVisible(champ)
    window.recordsTab:setMarginLeft(champ and 4 or 0)
    if not champ then
        window.recordsTab:removeAnchor(AnchorLeft)
        window.recordsTab:addAnchor(AnchorLeft, 'parent', AnchorLeft)
    else
        window.recordsTab:removeAnchor(AnchorLeft)
        window.recordsTab:addAnchor(AnchorLeft, 'weekTab', AnchorRight)
    end
    window.weekTab:setChecked(view == 'week')
    window.recordsTab:setChecked(view == 'records')
    window.mineTab:setChecked(view == 'mine')
    window.weekPanel:setVisible(view == 'week')
    window.recordsPanel:setVisible(view == 'records')
    window.minePanel:setVisible(view == 'mine')
    window.closes:setVisible(view == 'week')
    if view == 'week' then
        renderWeek()
    elseif view == 'records' then
        renderMonsters()
        renderRecords()
    else
        renderMine()
    end
end

local function stopTick()
    if tickEvent then
        removeEvent(tickEvent)
        tickEvent = nil
    end
end

-- the closing countdown, once a minute while the week shows
local function startTick()
    stopTick()
    tickEvent = cycleEvent(function()
        if window and window:isVisible() and view == 'week' and answers.week then
            window.closes:setText(closesText(answers.week))
        end
    end, 60000)
end

local function setTexts()
    window.weekTab:setText(say('Semana', 'Week'))
    window.recordsTab:setText(say('Recordes', 'Records'))
    window.mineTab:setText(say('Os meus', 'Mine'))
    window.closeButton:setText(say('Fechar', 'Close'))
    local panel = window.recordsPanel
    panel.monsters:setText(say('Monstros', 'Monsters'))
    panel.weekRecTab:setText(say('Esta semana', 'This week'))
    panel.allRecTab:setText(say('Sempre', 'All time'))
end

function setView(which)
    view = which
    if which == 'records' then
        -- the free task's monsters: the Tasks window's list, asked once
        local tasks = modules.game_hunttasks
        if not demoMode and tasks and tasks.getChoices and not tasks.getChoices() then
            send({ action = 'choices' })
        end
    end
    render()
    ask()
end

function setPeriod(which)
    period = which
    renderRecords()
end

-- the page on a view; `monster` picks the records of that one (the Tasks
-- window's Recordes button gives its task's monster)
function show(which, monster)
    if not window then
        return
    end
    if monster and monster ~= '' then
        for _, entry in ipairs(monsters()) do
            if entry.key:lower() == monster:lower() or entry.label:lower() == monster:lower() then
                picked = entry
                break
            end
        end
        picked = picked or { key = monster, label = monster, shown = monster, needs = {} }
    end
    setTexts()
    local hub = modules.game_brevespanel
    if hub and hub.attachHub then
        hub.attachHub(window, 'ranking', hide)
        hub.setHubCurrent(window, 'ranking')
    end
    window:show()
    window:raise()
    window:focus()
    if featureButton then
        featureButton:setOn(true)
    end
    startTick()
    setView(which or view)
end

function hide()
    if not window then
        return
    end
    window:hide()
    stopTick()
    if featureButton then
        featureButton:setOn(false)
    end
end

function toggle()
    if window and window:isVisible() then
        hide()
    else
        show()
    end
end

function isVisible()
    return window ~= nil and window:isVisible()
end

-- every message of the Tasks opcode (game_hunttasks' onTaskOpcode hands
-- them here, already in Latin-1): the page's answers, the state's
-- `ranking`, the free task's list for the records' monsters
-- Reuse only a recent personal result. Opening Hoje must not send a
-- ranking request or consume the task opcode's cooldown.
function recentStanding()
    local week = answers.week
    if not week or week.demo or demoMode or legacy or not week.me then return end
    local now = os.time() + timeOffset
    local at, ends = tonumber(week.now), tonumber(week.endsAt)
    if not at or not ends or now < at or now - at >= 60 or now >= ends then return end
    local pos, points = tonumber(week.me.pos), tonumber(week.me.points)
    if pos and pos > 0 and points then return { pos = pos, points = points } end
end

function onTaskMessage(data)
    if type(data) ~= 'table' or (demoMode and not data.demo) then
        return
    end
    if data.action == 'state' then
        local was = legacy
        legacy = not data.ranking
        if window and window:isVisible() and was ~= legacy then
            render()
        end
        return
    elseif data.action == 'choices' then
        if window and window:isVisible() and view == 'records' then
            renderMonsters()
        end
        return
    elseif data.action == 'records' then
        -- an older server's answer (records and his bests)
        if not legacy then
            return
        end
        answers.records = data
        answers.mine = { mine = data.mine or {} }
    elseif data.action == 'ranking' then
        if data.now then
            timeOffset = (tonumber(data.now) or os.time()) - os.time()
        end
        answers[data.view or 'week'] = data
    else
        return
    end
    if window and window:isVisible() then
        render()
    end
end

-- ---------------------------------------------------------------- lifecycle

local function onGameStart()
    local panel = modules.game_brevespanel
    if not featureButton and panel and panel.addFeature then
        featureButton = panel.addFeature('ranking', toggle)
    end
end

local function onGameEnd()
    hide()
    answers = {}
    picked = nil
    legacy = false
    view = 'week'
end

function init()
    window = g_ui.displayUI('taskranking')
    window:hide()
    connect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
    if g_game.isOnline() then
        onGameStart()
    end
end

function terminate()
    disconnect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
    stopTick()
    if askEvent then
        removeEvent(askEvent)
        askEvent = nil
    end
    if featureButton then
        featureButton:destroy()
        featureButton = nil
    end
    if window then
        window:destroy()
        window = nil
    end
end

-- ---------------------------------------------------------------- local QA

local DEMO_NAMES = { 'Bot 45a', 'Sir Aldebaran of the Northern Reach', 'Kaya', 'Lord Vexx', 'Mira Sol', 'Tobias Ferreira da Silva', 'Ana', 'Zed the Unbroken', 'Bruma', 'Kael' }

local function demoRow(i, name, me)
    local o, p, b, r = math.max(0, 9 - i), (i * 3) % 5, (i * 7) % 4, math.max(0, 4 - i)
    return { pos = i, name = name, tasks = o + p + b, ouro = o, prata = p, bronze = b, records = r, points = o * 3 + p * 2 + b + r * 2, me = me and 1 or nil }
end

local function demoWeek(case)
    local now = os.time()
    local data = { demo = 1, action = 'ranking', view = 'week', now = now, endsAt = now + 6 * 86400 + 5 * 3600 + 120, players = 23,
        rules = { ouro = 3, prata = 2, bronze = 1, record = 2 }, top = {},
        last = { name = 'Sir Aldebaran of the Northern Reach', points = 37, tasks = 14 } }
    local names = DEMO_NAMES
    if case == 'long' then
        names = { 'Aaaaaaaaaaaaaaaaaaaaaaaaaaaaa', 'Sir Aldebaran of the Northern Reach', 'Wwwwwwwwwwwwwwwwwwwwwwwwwwwww', 'MMMMMMMMMMMMMMMMMMMMMMMMMMMMM', 'Mira Sol', 'Tobias Ferreira da Silva', 'Ana', 'Zed the Unbroken', 'Bruma', 'Kael' }
    end
    if case ~= 'empty' then
        for i = 1, TOP do
            data.top[i] = demoRow(i, names[i])
        end
        -- in the server's order (rows 2 and 3 tie: the earlier one above)
        table.sort(data.top, function(x, y)
            if x.points ~= y.points then
                return x.points > y.points
            end
            return x.pos < y.pos
        end)
        for i, row in ipairs(data.top) do
            row.pos = i
        end
    end
    local me = g_game.getLocalPlayer()
    local myName = me and me:getName() or 'Bot 43a'
    if case == 'inside' then
        data.top[4].name, data.top[4].me = myName, 1
        data.me = data.top[4]
    elseif case == 'empty' or case == 'nomedal' then
        data.players = case == 'empty' and 0 or 23
        data.me = { name = myName, tasks = 0, ouro = 0, prata = 0, bronze = 0, records = 0, points = 0, me = 1 }
        if case == 'empty' then
            data.last = nil
        end
    else
        data.me = { pos = 17, name = myName, tasks = 3, ouro = 0, prata = 1, bronze = 2, records = 1, points = 6, me = 1 }
    end
    data.lastMe = { pos = 7, points = 13, of = 31 }
    return data
end

local function demoRecords(empty)
    local data = { demo = 1, action = 'ranking', view = 'records', monster = picked and picked.key or 'Troll',
        medalAt = { { need = 390, ouro = 900, prata = 1350 }, { need = 50, ouro = 120, prata = 180 } }, degrees = {} }
    for _, key in ipairs({ 'normal', 'heroic', 'mythic' }) do
        local entry = { key = key, week = {}, all = {} }
        if not empty and key ~= 'mythic' then
            local count = key == 'normal' and 10 or 3
            for i = 1, count do
                local row = { pos = i, name = DEMO_NAMES[i], secs = 200 + i * 37 + (key == 'heroic' and 300 or 0), medal = i <= 3 and 'ouro' or i <= 7 and 'prata' or 'bronze', at = os.time() - i * 3600 }
                entry.week[i] = row
                entry.all[i] = { pos = i, name = DEMO_NAMES[i], secs = row.secs - 60, medal = row.medal, at = row.at - 86400 * 9 }
            end
            if key == 'normal' then
                entry.weekMe = { pos = 14, name = 'Bot 43a', secs = 1288, medal = 'bronze', me = 1, at = os.time() - 600 }
                entry.allMe = entry.weekMe
            end
        end
        data.degrees[#data.degrees + 1] = entry
    end
    return data
end

local function demoMine()
    return { demo = 1, action = 'ranking', view = 'mine', players = 23, rules = { ouro = 3, prata = 2, bronze = 1, record = 2 },
        me = { pos = 17, name = 'Bot 43a', tasks = 3, ouro = 0, prata = 1, bronze = 2, records = 1, points = 6, me = 1 },
        lastMe = { pos = 7, points = 13, of = 31 },
        mine = {
            { monster = 'Troll', label = 'Troll', degree = 'normal', secs = 200, medal = 'ouro' },
            { monster = 'Vile Grandmaster', label = 'Humans', degree = 'heroic', secs = 4870, medal = 'prata' },
            { monster = 'Hydra', label = 'Hydra', degree = 'mythic', secs = 8400, medal = 'bronze' },
            { monster = 'Rotworm', label = 'Rotworm', degree = 'normal', secs = 2100 },
            { monster = 'Twisted Pooka', label = 'Twisted Pooka / Dark Faun', degree = 'normal', secs = 3725, medal = 'prata' },
        } }
end

-- Shows the page with made-up answers, through onTaskMessage (no request
-- leaves while it runs; demo('off') goes back to the server's):
--   full     the top 10 and his row pinned under it (17th)
--   inside   his row inside the top (4th)
--   empty    a week with no finished task
--   nomedal  a week with rows, he has no task
--   long     long names
--   records  the records of a monster (both task sizes' medal times)
--   norecords a monster nobody did
--   mine     "Os meus"
--   old      an older server: no championship view
function demo(case)
    if not case then
        return 'full inside empty nomedal long records norecords mine old off'
    end
    if case == 'off' then
        demoMode, legacy, answers = false, false, {}
        return 'off'
    end
    demoMode = true
    legacy = case == 'old'
    answers = {}
    if case == 'records' or case == 'norecords' or case == 'old' then
        picked = { key = 'Troll', label = 'Troll', shown = 'Troll', needs = { free = 390, linked = 50 }, free = true, linked = true }
        show('records')
        local data = demoRecords(case == 'norecords')
        if case == 'old' then
            data.action, data.view, data.medalAt = 'records', nil, nil
        end
        onTaskMessage(latin1Table(data))
    elseif case == 'mine' then
        show('mine')
        onTaskMessage(latin1Table(demoMine()))
    else
        show('week')
        onTaskMessage(latin1Table(demoWeek(case)))
    end
    return case
end
