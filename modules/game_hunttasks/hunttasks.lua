-- The Tasks window: the Linked Tasks (a chain of monsters; "trail" in the
-- code, the Hunter's Trail until 2026-11-28), the free task (a monster the
-- player picks, up to a few a day; "daily" in the code, the daily task until
-- then) and the Hunt
-- Points shop. Everything the NPC does can be done from here.
-- Talks to data-otservbr-global/scripts/hunt_tasks/03_window.lua through
-- extended opcode TASK_OPCODE with JSON payloads.

local TASK_OPCODE = 122

local window
local toolbarButton
local sectionButtons = {} -- tasks / trail / shop rows in the Mythos panel
local TRAIL_ROOM = 84 -- px the Linked page may grow: two more rows of its list
local SECTION_ROWS = { tasks = 'tasks', trail = 'trail', shop = 'taskshop' }
local SECTIONS = {
    tasks = { title = 'Task livre', intro = 'Você escolhe o monstro e a dificuldade' },
    trail = { title = 'Linked Tasks', intro = 'Todas as etapas, da mais fraca à mais forte' },
    shop = { title = 'Loja de Hunt Points', intro = 'Hunt Points vêm das tasks, dos bosses e da War Room' },
}
local tickEvent
local messageEvent
-- the "Trocar task" confirmation: closed with the window and on logout, so a
-- "Sim" can never reroll (and charge) the next character
local rerollBox

-- The same colours in every Mythos window for "can I hunt this?": green at
-- or above the recommended level, orange not far below it, red well below.
local READY, RISKY, LOCKED = '#60f860', '#f7a55f', '#f75f5f'

local function readiness(level)
    local player = g_game.getLocalPlayer()
    local mine = player and player:getLevel() or 0
    level = tonumber(level) or 0
    if mine >= level then
        return READY
    end
    return (mine >= level * 0.75 or level - mine <= 5) and RISKY or LOCKED
end

local function closeRerollBox()
    if rerollBox then
        rerollBox:destroy()
        rerollBox = nil
    end
end

local currentTab = 'tasks'
local state -- last "state" from the server
local timeOffset = 0 -- server time - local time
local trailBuilt = false

-- ---------------------------------------------------------------- helpers

-- the fonts draw one glyph per byte (Latin-1); this file and the server's JSON are UTF-8
local function latin1(text)
    return (tostring(text):gsub('[\194\195][\128-\191]', function(pair)
        local a, b = pair:byte(1, 2)
        return string.char((a - 194) * 64 + b)
    end))
end

local function tr(text, ...)
    if select('#', ...) > 0 then
        text = string.format(text, ...)
    else
        text = text:gsub('%%%%', '%%') -- texts are written with "%%" for a %
    end
    return latin1(text)
end

-- a text in the player's language (taskcall.lua's: Latin-1, formatted);
-- the parts of round 4 speak both, the rest of this window Portuguese
local function say(pt, en, ...)
    return TaskCall.say(pt, en, ...)
end

local function convertStrings(value)
    if type(value) == 'string' then
        return latin1(value)
    elseif type(value) == 'table' then
        for k, v in pairs(value) do
            value[k] = convertStrings(v)
        end
    end
    return value
end

local function formatNumber(value)
    local text = tostring(math.floor(tonumber(value) or 0))
    while true do
        local replaced, count = text:gsub('^(-?%d+)(%d%d%d)', '%1.%2')
        text = replaced
        if count == 0 then
            return text
        end
    end
end

local function formatDuration(seconds)
    seconds = math.max(0, math.floor(seconds))
    return string.format('%02d:%02d:%02d', math.floor(seconds / 3600), math.floor(seconds % 3600 / 60), seconds % 60)
end

-- (v = 2: this client asks for the free task's list by itself, action
-- "choices", so the server leaves it out of the state)
-- (tracker: whether the tracker over the map shows the task; with it off the
-- server sends the progress line of every kill, as before 2026-12-06: S1 of
-- Phase 1. A server of before ignores the field)
local function send(data)
    local protocol = g_game.getProtocolGame()
    if protocol then
        data.v = 2
        data.tracker = g_settings.getBoolean('hunttask_tracker', true) and 1 or 0
        protocol:sendExtendedJSONOpcode(TASK_OPCODE, data)
    end
end

-- server outfit array: { type, head, body, legs, feet, addons, typeEx }
local function outfitOf(raw)
    raw = raw or {}
    return {
        type = raw[1] or 0,
        head = raw[2] or 0,
        body = raw[3] or 0,
        legs = raw[4] or 0,
        feet = raw[5] or 0,
        addons = raw[6] or 0,
        auxType = raw[7] or 0,
        mount = 0,
    }
end

-- 8000 -> "8k", 21500 -> "21,5k", 1200000 -> "1,2kk"
local function goldText(value)
    value = tonumber(value) or 0
    local function short(v, unit)
        local text = (math.floor(v * 10 + 0.5) % 10 == 0) and string.format('%d', math.floor(v + 0.5)) or string.format('%.1f', v):gsub('%.', ',')
        return text .. unit
    end
    if value >= 1000000 then
        return short(value / 1000000, 'kk')
    elseif value >= 1000 then
        return short(value / 1000, 'k')
    end
    return tostring(math.floor(value))
end

-- the share of the experience past the day's full tasks, in percent
local function cutShare()
    return math.floor((tonumber(state and state.results and state.results.cut) or 0.25) * 100 + 0.5)
end

-- the reward line's tooltip: the experience of each medal, exact
local function expTooltip(xp)
    if type(xp) ~= 'table' or not xp.bronze then
        return ''
    end
    local lv = type(xp.levels) == 'table' and xp.levels or {}
    local function line(name, medal)
        return string.format('%s: +%s (%s)', name, formatNumber(xp[medal]), TaskTier.levelsWord(lv[medal]))
    end
    return TaskCall.say('Experiência pela medalha', 'Experience by medal') .. '\n'
        .. line('Bronze', 'bronze') .. '\n' .. line(TaskCall.say('Prata', 'Silver'), 'prata') .. '\n' .. line(TaskCall.say('Ouro', 'Gold'), 'ouro')
        .. (xp.cut and TaskCall.say('\n(%d%%: além das tasks cheias do dia)', '\n(%d%%: past the day\'s full tasks)', cutShare()) or '')
end

-- a name too long for its label (a task of three monsters, "Many Faces /
-- Mirror Image / Distorted Phantom") in a smaller font, so it shows whole
local SMALLER_FONTS = { 'Verdana-10px-antialiased', 'Verdana-9px-antialiased' }

local function fitText(label, text)
    label.fullFont = label.fullFont or label:getFont()
    label:setFont(label.fullFont)
    label:setText(text)
    local width = label:getWidth()
    if width <= 0 then
        -- not laid out yet (the window just opened): once it is
        scheduleEvent(function()
            if not label:isDestroyed() and label:getText() == text and label:getWidth() > 0 then
                fitText(label, text)
            end
        end, 50)
        return
    end
    for _, font in ipairs(SMALLER_FONTS) do
        if label:getTextSize().width <= width then
            break
        end
        label:setFont(font)
    end
end

local function setBar(bar, value, total, color)
    total = math.max(1, total or 1)
    value = math.max(0, math.min(value or 0, total))
    local inner = bar:getWidth() - 2
    bar.fill:setWidth(math.max(1, math.floor(inner * value / total)))
    bar.fill:setBackgroundColor(color or '#4f9e36')
    bar.value:setText(string.format('%s / %s', formatNumber(value), formatNumber(total)))
end

-- the line at the foot when nothing was answered: in the shop, where the
-- points come from
local function idleMessage()
    local shop = currentTab == 'shop'
    window.message:setText(shop and tr(SECTIONS.shop.intro) .. '.' or '')
    window.message:setColor('#909090')
end

local function showMessage(text, ok)
    if not window then
        return
    end
    if messageEvent then
        removeEvent(messageEvent)
    end
    window.message:setText(text or '')
    window.message:setColor(ok and '#60f860' or '#f75f5f')
    messageEvent = scheduleEvent(function()
        messageEvent = nil
        if window then
            idleMessage()
        end
    end, 8000)
end

-- ---------------------------------------------------------------- tasks tab

-- "Level recomendado: 120" plus the teleport rooms that lead to the hunt
local function levelAndRooms(level, rooms)
    local text = tr('Level recomendado: %d', level or 0)
    if type(rooms) == 'table' and #rooms > 0 then
        local names = rooms[1]
        if #rooms > 1 then
            names = table.concat(rooms, ', ', 1, #rooms - 1) .. tr(' ou ') .. rooms[#rooms]
        end
        text = text .. '\n' .. tr('Teleporte: %s', names)
    end
    return text
end

-- a task's facts: its level (and its teleports), and what it pays
local function rewardFacts(level, rooms, xp, experience, points, charms, gold)
    local lv = xp and xp.levels and xp.levels.bronze
    return {
        { 'level', level or 0, color = readiness(level), tip = levelAndRooms(level, rooms) },
        (lv or experience) and { 'exp', lv and TaskTier.levelsBetween(lv, xp.levels.ouro) .. (xp.cut and ' (' .. cutShare() .. '%)' or '') or '+' .. goldText(experience), tip = xp and expTooltip(xp) or tr('+%s de experiência', formatNumber(experience)) },
        { 'points', '+' .. (points or 0), tip = tr('+%d Hunt Points', points or 0) },
        (charms or 0) > 0 and { 'charms', '+' .. charms, tip = tr('+%d charm points', charms) },
        (gold or 0) > 0 and { 'gold', '+' .. goldText(gold), tip = tr('+%s de ouro (no banco)', formatNumber(gold)) },
    }
end

-- a new height with the top where it was: the window is centred, and its tabs
-- ran from under the mouse at every change of page
local function resizeFromTop(height)
    if window:getHeight() == height then
        return
    end
    local top = window:isVisible() and window:getHeight() > 100 and window:getY()
    local left = window:getX()
    window:setHeight(height)
    if top then
        window:breakAnchors()
        window:setPosition({ x = left, y = math.max(0, math.min(top, rootWidget:getHeight() - height - 4)) })
    end
end

-- the free task's card: tall while it holds the chooser, short with a task;
-- the window follows it
local PICKER_HEIGHT = 300
local cardHeight = PICKER_HEIGHT
local function setCardHeight(height)
    if cardHeight == height or not window then
        return
    end
    local delta = height - cardHeight
    cardHeight = height
    window.tasksPanel.dailyCard:setHeight(height)
    if currentTab == 'tasks' then
        resizeFromTop(window:getHeight() + delta)
    end
end

-- "Ir para a hunt": the server's hunt teleport (hunt_tasks/05_teleport.lua),
-- free with a cooldown, out of a fight only. The button shows the time left.
local teleportReadyAt = 0

local function updateTeleportButton(button, which, available)
    button:setVisible(available and true or false)
    if not available then
        return
    end
    local left = teleportReadyAt - os.time()
    if left > 0 then
        button:setText(tr('Hunt em %d:%02d', math.floor(left / 60), left % 60))
        button:setEnabled(false)
    else
        -- (a Linked Task on hold does not count: said on the button)
        button:setText(which == 'trail' and trailPaused() and say('Ir para a hunt (em pausa)', 'Go to the hunt (on hold)') or say('Ir para a hunt', 'Go to the hunt'))
        button:setEnabled(true)
    end
    button:setTooltip(tr('Leva você direto para a hunt deste monstro, de graça. Só fora de combate (em área protegida ou sem battle), a cada 5 segundos.'))
    button.onClick = function()
        send({ action = 'teleport', which = which })
    end
end

-- the monsters of a species task side by side under its text (its own
-- first), each with its name on hover; nothing for a task of one monster
local function showSpecies(card, counted)
    local panel = card.species
    if not panel then
        return
    end
    panel:destroyChildren()
    if type(counted) ~= 'table' or #counted == 0 then
        panel:setVisible(false)
        return
    end
    for _, monster in ipairs(counted) do
        local cell = g_ui.createWidget('TaskSpeciesCell', panel)
        cell.creature:setOutfit(outfitOf(monster.outfit))
        cell:setTooltip(monster.name or '')
    end
    panel:setVisible(true)
end

-- The free task's picker (the left card): every monster with a hunt
-- teleport to pick from, a search, what the chosen one pays and the button
-- that takes it. It shows when the player has no free task, when the last
-- one is done and the day has more, and when he asks to change.
-- The list (about 300 monsters) comes when the picker opens (action
-- "choices"), not with every state; a server of before sends it in the
-- state (state.choices). The picker draws PICKER_ROWS of them at most: the
-- hunts of the player's level come first, the search finds the others.
local pickerOpen = false -- asked to change the monster of a task still open
local pickedName -- the row chosen in the picker
local choices -- the server's list, nil until it comes
local forYou -- "Para você": the server's monsters killed most in the last hour
local choicesAskedAt = 0
local choicesFor -- the free tasks done when the list came: the first of a day pays more
local pickerDrawn -- what the rows on screen were drawn from
local PICKER_ROWS = 100
local CHOICES_WAIT = 4000 -- ms without the list before saying so

local CARD_PARTS = { 'portrait', 'creature', 'name', 'info', 'badge', 'bar', 'reward', 'extra', 'species', 'action', 'action2', 'take', 'clock' }

local function choiceList()
    return choices or (state and state.choices) or nil
end

local function choiceOf(name)
    for _, choice in ipairs(choiceList() or {}) do
        if choice.name == name then
            return choice
        end
    end
end

-- The steps of a free task ("degraus", the bosses' ladder), picked with the
-- monster: Normal (kill the count), Difícil (within the task's time, more
-- Hunt Points) and Insano (a shorter time and no death, more still). A step
-- that fails leaves the task open as a Normal one with every kill made. The
-- server sends them in the state (state.degrees: key, name, points, time,
-- noDeath, minLevel, open); one of before sends none, and then there is only
-- the Normal one and no row of steps in the picker.
-- (names, skulls and colours: tasktier.lua, the same in every part of the game)
local DEGREE_COLORS = TaskTier.COLORS
-- the level of the monster's seal each step gives (the server's
-- cfg.daily.degrees `seal`, which the state does not bring): +1% of damage
-- against that monster a level, and its loot too from SEAL_LOOT_LEVEL
local DEGREE_SEALS = { normal = 1, heroic = 2, mythic = 3 }
local SEAL_LOOT_LEVEL = 3
local pickedDegree -- the step chosen in the picker (its key); nil: the default
local trailShown -- the Linked step picked in the list; nil: the current one
local degreesDrawn -- what the step buttons on screen were drawn from
local pointsDrawn -- the step the rows' Hunt Points were written for
-- how the picker is laid out now (a margin is set only when it changes: each
-- one set asks for the panel's layout again): with the row of steps, with
-- the day's note
local stepsShown, noteShown
local revealPicked = false -- the picker just opened on a monster: scroll to its row
local stateAt = 0 -- g_clock.millis() when the last state came

local function degreeList()
    local list = state and state.degrees
    return type(list) == 'table' and #list > 0 and list or nil
end

local function degreeOf(key)
    for _, degree in ipairs(degreeList() or {}) do
        if degree.key == key then
            return degree
        end
    end
end

local function degreeName(key)
    -- (the client's own word: a server of before still says Heroico / Mythos)
    return TaskTier.name(key)
end

-- 1.5 -> "x1,5", 2 -> "x2"
local function timesText(value)
    local text = string.format('%.2f', tonumber(value) or 1):gsub('0+$', '')
    text = text:gsub('%.$', '')
    return 'x' .. text:gsub('%.', ',')
end

-- 6000 -> "1h 40min", 2700 -> "45 min"
local function limitText(seconds)
    local minutes = math.floor(seconds / 60 + 0.5)
    if minutes < 60 then
        return tr('%d min', minutes)
    end
    local hours, rest = math.floor(minutes / 60), minutes % 60
    return rest > 0 and tr('%dh %dmin', hours, rest) or tr('%dh', hours)
end

-- 1930 -> "32:10", 5530 -> "1:32:10"
local function clockText(seconds)
    seconds = math.max(0, math.floor(seconds))
    if seconds >= 3600 then
        return string.format('%d:%02d:%02d', math.floor(seconds / 3600), math.floor(seconds % 3600 / 60), seconds % 60)
    end
    return string.format('%02d:%02d', math.floor(seconds / 60), seconds % 60)
end

-- The seconds a step gives for a monster of the list, as the server's
-- HuntTask.dailySeconds: the expected time of the task (`secs`) times the
-- step's share, inside the state's bounds, to the nearest 5 minutes. nil for
-- a step with no clock.
local function degreeSeconds(choice, degree)
    if not degree or not degree.time or not choice.secs then
        return nil
    end
    local seconds = choice.secs * degree.time
    seconds = math.max(state.paceMin or 0, seconds)
    if state.paceMax then
        seconds = math.min(state.paceMax, seconds)
    end
    return math.floor(seconds / 300 + 0.5) * 300
end

-- "Selo nível 2: +2% de dano contra ele." (the monster's seal of a step)
local function sealText(key)
    local level = DEGREE_SEALS[key]
    if not level then
        return nil
    end
    if level >= SEAL_LOOT_LEVEL then
        return tr('Selo nível %d: +%d%% de dano contra ele e +%d%% do loot.', level, level, level)
    end
    return tr('Selo nível %d: +%d%% de dano contra ele.', level, level)
end

-- what a task past the day's count pays: "metade" (the server's 0.5)
local function shareWord(share)
    if share == 0.5 then
        return 'metade'
    elseif share == 0.25 then
        return 'um quarto'
    end
    return string.format('%d%%%%', math.floor(share * 100 + 0.5))
end

-- "metade dos pontos e um quarto da experiência" (the server's extraShare
-- and extraExperience)
local function extraShareText()
    local points = tonumber(state and state.extraShare) or 0.5
    local experience = tonumber(state and state.extraExperience) or points
    if experience == points then
        return tr(shareWord(points) .. ' da experiência e dos Hunt Points')
    end
    return tr(shareWord(points) .. ' dos Hunt Points e ' .. shareWord(experience) .. ' da experiência')
end

-- the whole rule of a step, on its button
local function degreeTooltip(degree)
    local lines = {}
    if degree.time and degree.noDeath then
        lines[#lines + 1] = tr('%s: termine a task dentro de um tempo mais curto e sem morrer.', TaskTier.name(degree.key))
    elseif degree.time then
        lines[#lines + 1] = tr('%s: termine a task dentro do tempo dela.', TaskTier.name(degree.key))
    elseif degree.noDeath then
        lines[#lines + 1] = tr('%s: termine a task sem morrer.', TaskTier.name(degree.key))
    else
        lines[#lines + 1] = say('%s: sem prazo. Quanto mais rápido, melhor a medalha.', '%s: no deadline. The faster, the better the medal.', TaskTier.name(degree.key))
    end
    if (tonumber(degree.points) or 1) ~= 1 then
        lines[#lines + 1] = tr('Paga os Hunt Points %s.', timesText(degree.points))
    end
    local level = DEGREE_SEALS[degree.key]
    if level then
        lines[#lines + 1] = tr('Dá o selo nível %d do monstro: +%d%% de dano contra ele, para sempre', level, level)
            .. (level >= SEAL_LOOT_LEVEL and tr(',\ne +%d%% do loot dele.', level) or '.')
    end
    if degree.time or degree.noDeath then
        lines[#lines + 1] = tr('Se falhar (%s), a task é perdida com todas as kills.',
            degree.time and degree.noDeath and tr('o tempo acabou ou você morreu') or degree.time and tr('o tempo acabou') or tr('você morreu'))
    end
    return table.concat(lines, '\n')
end

-- ---------------------------------------------------------------- the stopwatch

-- A timed task (Difícil, Insano; the free task or the Linked step) shows its
-- time left where the player looks: its card (TaskClockBox), the tracker over
-- the map, the bar's Tasks row and its door. One event a second runs while a
-- task is timed, the window open or not. The time left is the step's seconds
-- less the ones used when the state came and the ones that passed here
-- since. At 5 minutes and at 1 a banner warns, and the figures turn orange,
-- then red. At zero the server ends the task (it is lost with its kills) and
-- sends the state.
local CLOCK_WARN, CLOCK_LAST = 300, 60
local clockEvent
local warned = {} -- kind -> { id, band }: the last warning of that task
local clockAsked = 0 -- g_clock.millis() of the last state asked for at zero

-- the state's free task ('daily') or Linked step ('trail') while it runs
local function runningTask(kind)
    if not state then
        return nil
    end
    if kind == 'daily' then
        local daily = state.daily
        return daily and not daily.done and daily or nil
    end
    local trail = state.trail
    -- (on hold while the free task runs: one task at a time, the server's
    -- trail.paused; its clock and time stand still)
    return trail and not trail.finished and not trail.paused and trail or nil
end

-- the Linked step on hold (1; 2: a timed one's clock frozen), or nil
function trailPaused()
    local trail = state and state.trail
    return trail and not trail.finished and trail.paused or nil
end

-- the seconds left of a timed task; nil for one with no clock
local function timeLeft(kind)
    local task = runningTask(kind)
    if not task or not task.limit then
        return nil
    end
    return task.limit - (task.used or 0) - (g_clock.millis() - stateAt) / 1000
end

-- The task's time (round 4, the server's 10_results.lua): from its first
-- counted kill, online only. The state brings `run` (the seconds so far) and
-- `par`; here it goes on from when the state came, or from the first kill a
-- progress message told (runFrom). nil before the first kill.
local function runTime(kind)
    local task = runningTask(kind)
    if not task or not task.runFrom then
        return nil
    end
    -- (in a protection zone it stands still: the server's `rest`)
    if task.rest then
        return task.runBase or 0
    end
    return (task.runBase or 0) + (g_clock.millis() - task.runFrom) / 1000
end

local REST_COLOR = '#909090'

-- whether that time stands still now: he is in a protection zone
local function resting(kind)
    local task = runningTask(kind)
    return task ~= nil and task.rest and task.runFrom ~= nil or false
end

-- the next medal his time can still reach: its name, its limit, its colour;
-- nil past Prata (Bronze is finishing)
local MEDAL_COLORS = { ouro = '#e2a443', prata = '#c0c0c0' }
local function nextMedal(kind)
    local task = runningTask(kind)
    local results = state and state.results
    if not task or not task.par or not results then
        return nil
    end
    local time = runTime(kind) or 0
    local gold = task.par * (tonumber(results.gold) or 0.5)
    local silver = task.par * (tonumber(results.silver) or 0.75)
    if time <= gold then
        return say('Medalha de Ouro', 'Gold medal'), gold, MEDAL_COLORS.ouro
    elseif time <= silver then
        return say('Medalha de Prata', 'Silver medal'), silver, MEDAL_COLORS.prata
    end
    return nil
end

-- "12:41 · Ouro até 14:30" (the tracker's and the card's thin line)
local function medalLine(kind)
    local time = runTime(kind)
    local medal, limit = nextMedal(kind)
    local now = time and clockText(time) or tr('00:00')
    if resting(kind) then
        return say('%s   medalha em pausa', '%s   medal on hold', now)
    end
    if medal then
        return say('%s  \183  %s até %s', '%s  \183  %s by %s', now, medal, clockText(limit))
    end
    return say('%s  \183  Medalha de Bronze ao terminar', '%s  \183  Bronze medal when done', now)
end

local function clockColor(left, key)
    if left <= CLOCK_LAST then
        return '#f75f5f'
    elseif left <= CLOCK_WARN then
        return '#f7a55f'
    end
    return DEGREE_COLORS[key] or '#ffffff'
end

-- (the bar: whole minutes and seconds, "65:10", so the number never rises
-- and the door's count up does not play)
local function barClockText(left)
    left = math.max(0, math.floor(left))
    return string.format('%d:%02d', math.floor(left / 60), left % 60)
end

-- what a timed task risks, in one line: a free task is lost with its kills,
-- a Linked step goes back to zero kills
local function riskText(degree, kind)
    if kind == 'trail' then
        if degree and degree.noDeath then
            return say('Se o tempo zerar ou você morrer, a etapa volta a zero kills.', 'If the time runs out or you die, the step goes back to zero kills.')
        end
        return say('Se o tempo zerar, a etapa volta a zero kills.', 'If the time runs out, the step goes back to zero kills.')
    end
    if degree and degree.noDeath then
        return tr('Se o tempo zerar ou você morrer, perde a task e as kills.')
    end
    return tr('Se o tempo zerar, perde a task e as kills.')
end

-- The stopwatch of a card: the step's name in its colour and the time left
-- in large figures, or "Sem relógio" for a Normal task.
local function renderClock(box, kind)
    local task = runningTask(kind)
    if not box then
        return
    end
    -- the Linked step on hold: said plainly, its frozen clock if it has one
    if kind == 'trail' and trailPaused() then
        local trail = state.trail
        box:setVisible(true)
        TaskTier.fill(box.chip, trail.degree or 'normal')
        local frozen = trail.limit and math.max(0, trail.limit - (trail.used or 0))
        box.time:setText(frozen and clockText(frozen) or say('Em pausa', 'On hold'))
        box.time:setColor('#909090')
        box.note:setText(say('até a task livre acabar', 'until the free task ends'))
        box.note:setColor('#f7a55f')
        box.fill:setVisible(false)
        return
    end
    if not task then
        box:setVisible(false)
        return
    end
    box:setVisible(true)
    local key = task.degree or 'normal'
    local degree = degreeOf(key)
    TaskTier.fill(box.chip, key)
    local left = timeLeft(kind)
    if not left then
        -- no clock: the task's own time, and the next medal's limit
        local time = runTime(kind)
        box.time:setText(time and clockText(time) or tr('Sem limite de tempo'))
        box.time:setColor(resting(kind) and REST_COLOR or '#a0a0a0')
        local medal, limit, color = nextMedal(kind)
        if resting(kind) then
            box.note:setText(say('medalha em pausa', 'medal on hold'))
            box.note:setColor(REST_COLOR)
        elseif time and medal then
            box.note:setText(say('%s até %s', '%s by %s', medal, clockText(limit)))
            box.note:setColor(color)
        elseif time then
            box.note:setText('Bronze')
            box.note:setColor('#909090')
        else
            box.note:setText(say('Rápido: medalha melhor', 'Faster: better medal'))
            box.note:setColor('#909090')
        end
        box.fill:setVisible(false)
        return
    end
    local color = clockColor(left, key)
    box.time:setText(clockText(math.max(0, left)))
    box.time:setColor(color)
    if left <= 0 then
        box.note:setText(tr('Tempo esgotado: a task foi perdida.'))
        box.note:setColor('#f75f5f')
    else
        -- (one line: the Linked page's box is shorter)
        box.note:setText(degree and degree.noDeath and say('sem morrer', 'no death') or '')
        box.note:setColor(left <= CLOCK_WARN and color or '#909090')
    end
    box.fill:setVisible(left > 0)
    box.fill:setWidth(math.max(1, math.floor((box:getWidth() - 2) * math.max(0, left) / math.max(1, task.limit))))
    box.fill:setBackgroundColor(color)
end

local updateTracker, updateBarClocks -- (below, with the bar)

-- the banner at 5 minutes and at 1 (once each for a task)
local function warnClocks()
    local notifications = modules.game_notifications
    for _, kind in ipairs({ 'daily', 'trail' }) do
        local left = timeLeft(kind)
        local task = runningTask(kind)
        if left and task then
            local id = table.concat({ kind, tostring(task.key or task.index), tostring(task.limit), tostring(task.degree) }, ':')
            local entry = warned[kind]
            if not entry or entry.id ~= id then
                entry = { id = id }
                warned[kind] = entry
            end
            local band = left <= CLOCK_LAST and CLOCK_LAST or (left <= CLOCK_WARN and CLOCK_WARN or nil)
            if band and left > 0 and entry.band ~= band then
                entry.band = band
                if notifications and notifications.showTaskBanner then
                    local name, outfit, kills, need
                    if kind == 'daily' then
                        name, outfit, kills, need = task.monster, task.outfit, task.kills, task.need
                    else
                        local step = (task.steps or {})[task.index] or {}
                        name, outfit, kills, need = step.name, step.outfit, task.kills, step.need
                    end
                    local title = band == CLOCK_LAST and tr('Último minuto!') or tr('Faltam %d minutos!', math.ceil(left / 60))
                    local what = kind == 'daily' and tr('Task livre') or tr('Linked Task %d', task.index or 0)
                    notifications.showTaskBanner(title, tr('%s: %s %d/%d', what, name or '?', kills or 0, need or 0), outfitOf(outfit))
                end
            end
        end
    end
end

-- the free card's line over its buttons, for a timed task (a Normal one has
-- it in its clock box): the time so far and the medal it can still reach;
-- before the first kill, the medals' limits
local function renderMedal(card)
    local task = runningTask('daily')
    local show = task ~= nil and timeLeft('daily') ~= nil and task.par ~= nil and state.results ~= nil
        and not card.picker:isVisible()
    card.medal:setVisible(show)
    if not show then
        return
    end
    if runTime('daily') then
        local medal, _, color = nextMedal('daily')
        card.medal:setText(say('Seu tempo: ', 'Your time: ') .. medalLine('daily'))
        card.medal:setColor(resting('daily') and REST_COLOR or color or '#c0c0c0')
    else
        local gold = task.par * (tonumber(state.results.gold) or 0.5)
        local silver = task.par * (tonumber(state.results.silver) or 0.75)
        card.medal:setText(say('Ouro %s     Prata %s     Bronze', 'Gold %s     Silver %s     Bronze', clockText(gold), clockText(silver)))
        card.medal:setColor('#909090')
    end
end

local function onClockTick()
    if window and window:isVisible() then
        local card = window.tasksPanel.dailyCard
        if not card.picker:isVisible() then
            renderClock(card.clock, 'daily')
            renderMedal(card)
        end
        if not trailShown then
            renderClock(window.trailPanel.current.clock, 'trail')
        end
    end
    updateTracker()
    updateBarClocks()
    warnClocks()
    -- at zero the server ends the task: its state, should it not come
    local daily, trail = timeLeft('daily'), timeLeft('trail')
    local now = g_clock.millis()
    if ((daily and daily < -4) or (trail and trail < -4)) and now - clockAsked > 10000 then
        clockAsked = now
        send({ action = 'open' })
    end
end

-- the event a second runs while a task is timed
local function syncClock()
    -- (a timed task's clock, or any task's own time once it runs)
    if timeLeft('daily') or timeLeft('trail') or runTime('daily') or runTime('trail') then
        if not clockEvent then
            clockEvent = cycleEvent(onClockTick, 1000)
        end
    elseif clockEvent then
        removeEvent(clockEvent)
        clockEvent = nil
    end
end

local function stopClock()
    if clockEvent then
        removeEvent(clockEvent)
        clockEvent = nil
    end
end

-- asks for the list when there is none, or when the day's count changed
-- since it came (the rewards shown are of the next task)
-- (and with his level: a weak monster pays less as he grows)
local function choicesKey()
    local player = g_game.getLocalPlayer()
    return (state and state.dailyCount or 0) .. ':' .. (player and player:getLevel() or 0)
end

local function askChoices()
    local count = choicesKey()
    if choices and choicesFor == count then
        return
    end
    local now = g_clock.millis()
    if now - choicesAskedAt < 1500 then
        return
    end
    choicesAskedAt = now
    send({ action = 'choices' })
    -- no list after a while: the picker says so instead of staying empty
    scheduleEvent(function()
        if window and state and not choiceList() then
            modules.game_hunttasks.refresh()
        end
    end, CHOICES_WAIT + 100)
end

-- (`degree`: the step's key, the one chosen in the picker when not given)
local function chooseTask(name, degree)
    degree = degree or pickedDegree or 'normal'
    pickerOpen = false
    pickerDrawn = nil
    -- (no step for a server that has none)
    send({ action = 'choose', monster = name, degree = degreeList() and degree or nil })
end

-- the Hunt Points a monster of the list pays in the chosen step
local function choicePoints(choice)
    local by = type(choice.pointsBy) == 'table' and choice.pointsBy or nil
    return tonumber(by and by[pickedDegree or 'normal']) or choice.points or 0
end

-- the monster and the step chosen are the task the player is on
local function isOpenTask(choice)
    local daily = state and state.daily
    return daily ~= nil and not daily.done and daily.key == choice.name
        and (daily.degree or 'normal') == (pickedDegree or 'normal')
end

-- a text of some lines in a label of fixed height: in a smaller font when
-- it does not fit (a task of three monsters in the Insano step)
local function fitLines(label, text)
    label.fullFont = label.fullFont or label:getFont()
    label:setFont(label.fullFont)
    label:setText(text)
    local height = label:getHeight()
    for _, font in ipairs(SMALLER_FONTS) do
        if height <= 0 or label:getTextSize().height <= height then
            break
        end
        label:setFont(font)
    end
end

-- What a difficulty's boss pays in boxes (the server's TaskBoxesConfig.boss.
-- perDegree: one box, two, three of which one a level higher)
local DEGREE_BOXES = {
    normal = { '1 caixa', '1 box' },
    heroic = { '2 caixas', '2 boxes' },
    mythic = { '3 caixas, uma de nível maior', '3 boxes, one a level higher' },
}
local DEGREE_BOX_COUNT = { normal = '1', heroic = '2', mythic = '3' }

-- "1 a 2 níveis": the experience a difficulty pays, Bronze to Ouro, in
-- levels of the character on a monster of `level` (tasktier.lua, as the
-- server's 10_results.lua: its taper past level 400 included)
local function levelsText(key, level, cut, unmarked)
    return TaskTier.levelsText(state and state.results, key, level, cut, unmarked)
end

-- the difficulty a character of his level is advised to take against a
-- monster of `level`: Normal under it, Difícil at about it, Insano well over
-- it (only among those open to him). Advice only, never a lock.
local function suggestedDegree(level)
    local player = g_game.getLocalPlayer()
    local mine = player and player:getLevel() or 0
    level = tonumber(level) or 0
    if level <= 0 then
        return nil
    end
    local key = mine < level * 0.9 and 'normal' or mine < level * 1.3 and 'heroic' or 'mythic'
    while key ~= 'normal' do
        local entry = degreeOf(key)
        if entry and entry.open ~= false then
            break
        end
        key = key == 'mythic' and 'heroic' or 'normal'
    end
    return key
end

-- One difficulty card of the chooser: its skulls and
-- name, a star when it suits the character, then facts (gamelib/facts.lua):
-- kills and clock, Hunt Points and boxes, levels, and what ends it. No clock,
-- no risk: nothing to say. The words are the tooltip's. `info`: { need,
-- seconds, points, suggested, kind ('daily'|'trail') }.
local function fillDegreeCard(button, key, info)
    local degree = degreeOf(key)
    if not degree then
        return
    end
    TaskTier.fill(button.chip, key)
    button.star:setVisible(info.suggested == key)
    local center = { center = true, phantom = true, gap = 10 }
    if degree.open == false then
        Facts.fill(button.row1, { { 'lock', 'level ' .. (degree.minLevel or 0) } }, center)
        for i = 2, 4 do
            Facts.fill(button['row' .. i], {}, center)
        end
        return
    end
    local need = info.need and { 'kills', info.need }
    -- (the clock is the risk: orange, with "morte" beside it when dying ends it)
    local clock = info.seconds and limitText(info.seconds):gsub('^(%d+h) (%d+)min$', '%1%2') or ''
    local time = degree.time and { 'time', clock, color = '#f7a55f' }
    local points = { 'points', info.points and '+' .. info.points or timesText(degree.points), color = '#ffffff' }
    local box = { 'box', DEGREE_BOX_COUNT[key] or '1' }
    local levels = TaskTier.levelsShort(state and state.results, key, info.level, info.cut)
    local exp = levels ~= '' and { 'exp', levels, color = '#60f860' }
    local risk = degree.noDeath and { 'risk', say('morte', 'death'), color = '#f7a55f' }
    local rows = { { need }, { points, box }, { exp }, { time, risk } }
    for i, row in ipairs(rows) do
        Facts.fill(button['row' .. i], row, center)
    end
    -- the rest (the seal, the whole rule, the boxes in full) in its tooltip
    local full = DEGREE_BOXES[key]
    button:setTooltip(degreeTooltip(degree) .. (full and '\n' .. say('O chefe da task paga %s.', 'The task\'s boss pays %s.', say(full[1], full[2])) or '')
        .. (levels ~= '' and '\n' .. say('Experiência, de Bronze a Ouro: ', 'Experience, Bronze to Gold: ') .. levelsText(key, info.level, info.cut) or '')
        .. (info.suggested == key and '\n' .. say('Sugerido para o seu level.', 'Suggested for your level.') or ''))
end

-- The difficulty cards of the chooser, for the monster picked (or, before
-- one is, what each one asks and multiplies).
local function renderDegreeCards(picker, choice)
    local suggested = choice and suggestedDegree(choice.level)
    for _, button in ipairs(picker.degrees:getChildren()) do
        local key = button.degreeKey
        local degree = degreeOf(key)
        if degree and button.chip then
            local by = choice and type(choice.pointsBy) == 'table' and choice.pointsBy or nil
            fillDegreeCard(button, key, {
                need = choice and choice.need,
                seconds = choice and degreeSeconds(choice, degree),
                points = choice and (tonumber(by and by[key]) or choice.points or 0) or nil,
                suggested = suggested,
                kind = 'daily',
                level = choice and choice.level,
                cut = state.dailyCut,
            })
        end
    end
end

local function renderPickerInfo(picker)
    local choice = choiceOf(pickedName)
    renderDegreeCards(picker, choice)
    local key = pickedDegree or 'normal'
    local degree = degreeOf(key)
    local changing = state and state.daily and not state.daily.done
    local trail = state.trail
    picker.info:setText('')
    picker.start:setText(changing and say('Trocar', 'Change') or say('Começar', 'Start'))
    picker.warn:setText('')
    if state.freeBlocked then
        -- one task at a time: a Linked step with a clock runs (the server's)
        picker.warn:setText(say('A Linked Task %d tem relógio: termine-a primeiro.', 'Linked Task %d has a clock: finish it first.', trail and trail.index or 0))
    end
    if not choice then
        picker.sideTitle:setText(say('Escolha um monstro', 'Pick a monster'))
        picker.start:setEnabled(false)
        Facts.fill(picker.facts, {})
        return
    end
    picker.sideTitle:setText(choice.label)
    local same = isOpenTask(choice)
    picker.start:setEnabled(not same and not state.freeBlocked)
    if same then
        picker.start:setText(say('Task atual', 'Current task'))
    end
    -- what every difficulty of it pays alike, and the level it asks
    local xpNow = type(choice.xpBy) == 'table' and tonumber(choice.xpBy[key]) or nil
    Facts.fill(picker.facts, {
        { 'level', choice.level or 0, color = readiness(choice.level), tip = tr('Level recomendado: %d', choice.level or 0) },
        -- (where the boxes over it say the levels, one number is enough)
        xpNow and TaskTier.levelsShort(state.results, key, choice.level, false) == '' and { 'exp', '+' .. goldText(xpNow), tip = say('Na Bronze: +%s de experiência; Prata e Ouro pagam mais.', 'At Bronze: +%s experience; Silver and Gold pay more.', formatNumber(xpNow)) },
        (choice.gold or 0) > 0 and { 'gold', '+' .. goldText(choice.gold), tip = tr('+%s de ouro (no banco)', formatNumber(choice.gold)) },
        (choice.charms or 0) > 0 and { 'charms', '+' .. choice.charms, tip = tr('+%d charm points', choice.charms) },
    }, { center = true, gap = 18 })
    if not state.freeBlocked and not changing and trail and not trail.finished then
        picker.warn:setText(say('A Linked Task %d fica em pausa.', 'Linked Task %d is put on hold.', trail.index or 0))
    end
end

-- the Hunt Points of the rows on screen, in the chosen step
local function renderRowPoints(list)
    pointsDrawn = pickedDegree
    for _, row in ipairs(list:getChildren()) do
        if row.choice then
            row.points:setText('+' .. choicePoints(row.choice))
        end
    end
end

-- The row of steps of the picker, a button each: the chosen one checked, one
-- the player's level does not reach disabled, with the level in its text (a
-- disabled widget shows no tooltip).
local function renderDegrees(picker, daily, changing)
    local row = picker.degrees
    local list = degreeList()
    if stepsShown ~= (list ~= nil) then
        stepsShown = list ~= nil
        row:setVisible(stepsShown)
    end
    if not list then
        pickedDegree = 'normal'
        return
    end
    if not pickedDegree then
        pickedDegree = changing and daily.degree or 'normal'
    end
    local picked = degreeOf(pickedDegree)
    if not picked or picked.open == false then
        pickedDegree = list[1].key
    end
    local parts = {}
    for i, degree in ipairs(list) do
        parts[i] = table.concat({ tostring(degree.key), tostring(TaskTier.name(degree.key)), tostring(degree.open), tostring(degree.minLevel),
            tostring(degree.points), tostring(degree.time), tostring(degree.noDeath) }, ':')
    end
    local drawn = table.concat(parts, '|')
    if degreesDrawn ~= drawn or row:getChildCount() ~= #list then
        degreesDrawn = drawn
        row:destroyChildren()
        local width = row:getWidth()
        if width <= 0 then
            width = 354 -- not laid out yet: the chooser's right column
        end
        width = math.floor((width - 4 * (#list - 1)) / #list)
        for _, degree in ipairs(list) do
            local key = degree.key
            local button = g_ui.createWidget('TaskDegreeCard', row)
            button.degreeKey = key
            button:setWidth(width)
            if degree.open == false then
                button:setTooltip(tr('Abre no level %d', degree.minLevel or 0) .. '\n' .. degreeTooltip(degree))
                button:setEnabled(false)
            else
                button:setTooltip(degreeTooltip(degree))
                button.onClick = function()
                    if pickedDegree == key then
                        return
                    end
                    pickedDegree = key
                    for _, other in ipairs(row:getChildren()) do
                        other:setChecked(other.degreeKey == key)
                    end
                    renderRowPoints(picker.list)
                    renderPickerInfo(picker)
                end
            end
        end
    end
    for _, button in ipairs(row:getChildren()) do
        button:setChecked(button.degreeKey == pickedDegree)
    end
end

local function renderPicker(card, daily)
    local picker = card.picker
    for _, id in ipairs(CARD_PARTS) do
        card[id]:setVisible(false)
    end
    picker:setVisible(true)
    local changing = daily ~= nil and not daily.done
    picker.cancel:setVisible(changing)
    picker.cancel.onClick = function()
        pickerOpen = false
        modules.game_hunttasks.refresh()
    end
    picker.start.onClick = function()
        local choice = choiceOf(pickedName)
        -- (a double click on the row of the task he is on comes here too;
        -- none beside a timed Linked step: the button says why)
        if not choice or isOpenTask(choice) or state.freeBlocked then
            return
        end
        local degree = pickedDegree
        local entry = degreeOf(degree or 'normal')
        local seconds = entry and degreeSeconds(choice, entry)
        -- what the player gives up or risks, said before: the kills of a
        -- task he changes (the server starts the count again), and a timed
        -- task's clock and what its end costs
        local lines = {}
        if changing and (daily.kills or 0) > 0 then
            lines[#lines + 1] = daily.key == choice.name and tr('Trocar a dificuldade apaga as %d kills desta task.', daily.kills)
                or tr('Trocar o monstro apaga as %d kills desta task.', daily.kills)
        end
        if seconds then
            lines[#lines + 1] = say('%s: mate %d %s em até %s%s.', '%s: kill %d %s within %s%s.', TaskTier.name(entry.key), choice.need, choice.many or choice.label, limitText(seconds), entry.noDeath and say(', sem morrer', ', without dying') or '')
            lines[#lines + 1] = say('O relógio corre enquanto você está online.', 'The clock runs while you are online.')
            lines[#lines + 1] = riskText(entry)
        end
        if #lines > 0 then
            closeRerollBox()
            local question = table.concat(lines, '\n') .. '\n\n' .. say('Continuar?', 'Go on?')
            rerollBox = displayGeneralBox(changing and tr('Trocar task') or tr('Task %s', entry and TaskTier.name(entry.key) or ''), question, {
                { text = say('Sim', 'Yes'), callback = function()
                    closeRerollBox()
                    chooseTask(choice.name, degree)
                end },
                { text = say('Não', 'No'), callback = closeRerollBox },
            }, closeRerollBox, closeRerollBox)
            return
        end
        chooseTask(choice.name, degree)
    end

    -- past the day's count the player goes on picking: those tasks pay a
    -- share of the experience and of the points (the rows come with it)
    local past = state.extraShare ~= nil and (state.dailyCount or 0) >= (state.dailyLimit or 3)
    if past then
        picker.dayNote:setText(say('A partir da %dª: %s', 'From number %d on: %s', (state.dailyLimit or 3) + 1, extraShareText()))
    end
    if noteShown ~= past then
        noteShown = past
        picker.dayNote:setVisible(past)
        -- (the note lies over the top of the list's place: hunttasks.otui)
        picker.list:setMarginTop(past and 35 or 4)
        picker.scroll:setMarginTop(past and 35 or 4)
    end

    renderDegrees(picker, daily, changing)
    askChoices()
    local all = choiceList()
    local list = picker.list
    local query = picker.search:getText():lower()
    -- the rows are built again only when what they show changed: a state
    -- comes often, and 100 rows with their creatures are not built for each
    local drawn = { all, query, changing and daily.key or false }
    if pickerDrawn and pickerDrawn[1] == drawn[1] and pickerDrawn[2] == drawn[2] and pickerDrawn[3] == drawn[3]
        and list:getChildCount() > 0 then
        if pointsDrawn ~= pickedDegree then
            renderRowPoints(list)
        end
        renderPickerInfo(picker)
        return
    end
    pickerDrawn = drawn
    pointsDrawn = pickedDegree
    list:destroyChildren()
    -- "Para você": the monsters he killed most in the last hour (one click
    -- picks, a double click takes), then monsters of his level
    if query == '' and all and not changing then
        local cells, seen = {}, {}
        for _, entry in ipairs(forYou or {}) do
            local choice = choiceOf(entry.name)
            if choice and not seen[choice.name] then
                seen[choice.name] = true
                cells[#cells + 1] = { choice = choice, why = say('%d mortos na última hora', '%d killed in the last hour', entry.kills or 0) }
            end
        end
        local player = g_game.getLocalPlayer()
        local mine = player and player:getLevel() or 0
        for _, choice in ipairs(all) do
            if #cells >= 6 then
                break
            end
            if not seen[choice.name] and (choice.level or 0) <= mine and (choice.level or 0) >= mine * 0.8 then
                seen[choice.name] = true
                cells[#cells + 1] = { choice = choice, why = say('do seu level', 'of your level') }
            end
        end
        if #cells > 0 then
            local row = g_ui.createWidget('TaskForYouRow', list)
            row.caption:setText(say('Para você', 'For you'))
            for _, cell in ipairs(cells) do
                local button = g_ui.createWidget('TaskForYouCell', row.cells)
                local choice = cell.choice
                button.creature:setOutfit(outfitOf(choice.outfit))
                button:setTooltip(tr('%s (level %d, %d kills): %s', choice.label, choice.level or 0, choice.need or 0, cell.why))
                button:setChecked(choice.name == pickedName)
                button.onClick = function()
                    pickedName = choice.name
                    for _, other in ipairs(row.cells:getChildren()) do
                        other:setChecked(other == button)
                    end
                    renderPickerInfo(picker)
                end
                button.onDoubleClick = function()
                    pickedName = choice.name
                    picker.start.onClick()
                    return true
                end
            end
        end
    end
    local shownPicked = false
    local count, more = 0, 0
    -- the monster of the task being changed stays in the list where the
    -- server has steps: the same monster in another step is a change too
    local steps = degreeList() ~= nil
    for _, choice in ipairs(all or {}) do
        local current = changing and not steps and daily.key == choice.name
        if not current and (query == '' or choice.label:lower():find(query, 1, true) or choice.name:lower():find(query, 1, true)) then
          if count >= PICKER_ROWS then
            more = more + 1
          else
            count = count + 1
            local row = g_ui.createWidget(count % 2 == 0 and 'TaskChoiceEven' or 'TaskChoice', list)
            row.choice = choice
            row.creature:setOutfit(outfitOf(choice.outfit))
            row.name:setText(choice.label)
            Facts.put(row.level, 'level', choice.level or 0, readiness(choice.level))
            Facts.put(row.kills, 'kills', choice.need or 0)
            row.points:setText('+' .. choicePoints(choice))
            row.onFocusChange = function(widget, focused)
                widget.name:setColor(focused and '#ffffff' or '#c0c0c0')
                if focused then
                    pickedName = choice.name
                    renderPickerInfo(picker)
                end
            end
            row.onDoubleClick = function()
                pickedName = choice.name
                picker.start.onClick()
                return true
            end
            -- the list focuses its first row as it is made, before the row
            -- has its onFocusChange: a click on it (the only row a search
            -- left) must still pick it
            row.onClick = function()
                if pickedName ~= choice.name then
                    pickedName = choice.name
                    row.name:setColor('#ffffff')
                    renderPickerInfo(picker)
                end
            end
            if choice.name == pickedName then
                shownPicked = true
                list:focusChild(row, KeyboardFocusReason)
                if revealPicked then
                    -- (once the rows are laid out, as scrollToCurrent)
                    scheduleEvent(function()
                        if not row:isDestroyed() then
                            list:ensureChildVisible(row)
                        end
                    end, 50)
                end
            end
          end
        end
    end
    -- (a monster the picker opened on waits for a list still on its way)
    if not shownPicked and (all or not revealPicked) then
        pickedName = nil
    end
    if all then
        revealPicked = false
    end
    picker.empty:setVisible(count == 0)
    if not all then
        -- still on its way, or a server that does not answer
        local waited = g_clock.millis() - choicesAskedAt
        picker.empty:setText(waited >= CHOICES_WAIT and tr('O servidor não mandou a lista. Feche a janela e abra de novo.') or tr('Carregando os monstros...'))
    else
        picker.empty:setText(#all == 0 and tr('Nenhum monstro com teleporte agora.') or tr('Nenhum monstro com esse nome.'))
    end
    renderPickerInfo(picker)
    if more > 0 then
        picker.info:setText(say('Mais %d: use a busca.', '%d more: use the search.', more))
    end
end

-- the search of the picker (hunttasks.otui)
function onPickerSearch()
    if window and state then
        local card = window.tasksPanel.dailyCard
        if card.picker:isVisible() then
            renderPicker(card, state.daily)
        end
    end
end

-- The card's title: the free tasks done today. Past the day's count the
-- player goes on picking tasks that pay less (state.extraShare), so the
-- title counts down to the new day; a server of before has nothing to pick
-- until then.
local function dailyTitle()
    local count, limit = state.dailyCount or 0, state.dailyLimit or 3
    if count >= limit and state.resetAt then
        local left = state.resetAt - (os.time() + timeOffset)
        if state.extraShare == nil then
            return tr('Task livre: novas em %s', formatDuration(left))
        end
        return tr('Task livre (%d hoje): dia novo em %s', count, formatDuration(left))
    end
    return say('Task livre: %d de %d feitas hoje', 'Free task: %d of %d done today', count, limit)
end

local function renderDaily()
    local card = window.tasksPanel.dailyCard
    local daily = state.daily
    local count, limit = state.dailyCount or 0, state.dailyLimit or 3
    card.title:setText(dailyTitle())
    if state.extraShare ~= nil then
        card.title:setTooltip(tr('Você escolhe o monstro e a dificuldade. As %d primeiras tasks livres do dia pagam inteiro; as seguintes, %s.\nPaga menos que uma Linked Task.', limit, extraShareText()))
    else
        card.title:setTooltip(tr('Você escolhe o monstro, até %d tasks livres por dia. Paga menos que uma Linked Task.', limit))
    end
    card.picker:setVisible(false)
    card.medal:setVisible(false)
    card.action2:setVisible(false)
    card.drop:setVisible(false)
    card.action:setEnabled(true)
    card.take:setVisible(false)
    showSpecies(card, daily and not daily.done and daily.counted)
    Facts.fill(card.facts, {})
    local active = daily ~= nil and not daily.done
    card.clock:setVisible(false)

    -- a server of before: the day's free tasks are done, nothing to pick
    -- until tomorrow. (One that sends extraShare has no such refusal: the
    -- picker stays, and says what the next tasks pay.)
    if not active and count >= limit and state.extraShare == nil then
        pickerOpen = false
        setCardHeight(PICKER_HEIGHT)
        card.portrait:setVisible(daily ~= nil)
        card.creature:setVisible(daily ~= nil)
        if daily then
            card.creature:setOutfit(outfitOf(daily.outfit))
        end
        fitText(card.name, daily and daily.monster or '')
        card.name:setVisible(true)
        card.info:setVisible(true)
        card.info:setText(tr('Você fez as %d tasks livres de hoje.', limit))
        card.info:setColor('#c0c0c0')
        card.badge:setVisible(true)
        card.badge:setText('')
        card.bar:setVisible(daily ~= nil)
        if daily then
            setBar(card.bar, daily.need, daily.need, '#f7a55f')
            card.bar.value:setText(tr('Completa!'))
        end
        card.reward:setVisible(true)
        card.reward:setText(tr('As Linked Tasks continuam valendo: veja a etapa ao lado.'))
        card.extra:setVisible(true)
        card.extra:setText('')
        card.action:setVisible(true)
        card.action:setText(tr('Volte amanhã'))
        card.action:setEnabled(false)
        card.action.onClick = nil
        return
    end

    -- nothing running, or the player asked to change: the list to pick from
    if not active or pickerOpen then
        setCardHeight(PICKER_HEIGHT)
        renderPicker(card, daily)
        return
    end

    for _, id in ipairs({ 'portrait', 'creature', 'name', 'info', 'badge', 'bar', 'reward', 'extra', 'action' }) do
        card[id]:setVisible(true)
    end
    -- (the next picker opens on its default step)
    pickedDegree = nil
    card.creature:setOutfit(outfitOf(daily.outfit))
    fitText(card.name, daily.monster)
    setCardHeight(type(daily.counted) == 'table' and #daily.counted > 0 and 236 or 204)
    card.info:setText('')
    -- the difficulty and its stopwatch on the right; its rule is the box's
    -- tooltip (a label is phantom until told not to be)
    renderClock(card.clock, 'daily')
    renderMedal(card)
    local step = degreeOf(daily.degree)
    card.clock:setPhantom(step == nil)
    card.clock:setTooltip(step and degreeTooltip(step) or '')
    card.badge:setText(daily.extra and tr('Task além das do dia: %s.', extraShareText()) or '')
    card.badge:setColor('#f7a55f')
    setBar(card.bar, daily.kills, daily.need)
    updateTeleportButton(card.action2, 'daily', state.teleportDaily)
    local xp = type(daily.xp) == 'table' and daily.xp or nil
    card.reward:setText('')
    card.extra:setText('')
    Facts.fill(card.facts, rewardFacts(daily.level, daily.rooms, xp, daily.experience or state.dailyExp, daily.points, daily.charms, daily.gold), { gap = 16 })
    card.drop:setVisible(state.canDrop and true or false)
    card.drop:setText(say('Desistir', 'Give up'))
    card.drop:setTooltip(say('Larga esta task: as kills dela são perdidas e a Linked Task volta.', 'Drops this task: its kills are lost and the Linked Task goes on.'))
    card.drop.onClick = function()
        local function go()
            closeRerollBox()
            send({ action = 'drop' })
        end
        if (daily.kills or 0) == 0 then
            go()
            return
        end
        closeRerollBox()
        rerollBox = displayGeneralBox(say('Desistir da task', 'Give up the task'),
            say('As %d kills de %s são perdidas. Desistir?', 'The %d kills of %s are lost. Give up?', daily.kills, daily.monster), {
                { text = say('Sim', 'Yes'), callback = go },
                { text = say('Não', 'No'), callback = closeRerollBox },
            }, go, closeRerollBox)
    end
    card.name:setTooltip(daily.variants and daily.variants ~= '' and tr('Valem: %s.', daily.variants)
        or tr('Conta para todos que ajudarem na kill e para a party.'))
    card.action:setText(say('Trocar', 'Change'))
    card.action:setTooltip(degreeList() and tr('Escolher outro monstro ou outra dificuldade. As kills desta task recomeçam do zero.')
        or tr('Escolher outro monstro. As kills desta task recomeçam do zero.'))
    card.action.onClick = function()
        pickerOpen = true
        -- (where the server has steps the picker opens on this task's
        -- monster and step: another step of it is one click away)
        pickedName = degreeList() and daily.key or nil
        revealPicked = pickedName ~= nil
        pickedDegree = nil
        pickerDrawn = nil
        modules.game_hunttasks.refresh()
    end
end

-- The current Linked step, on top of the Linked Tasks page: the step as the
-- free task's card, and the row that takes it at Normal, Difícil or Insano
-- (the server's trailDegree: the same level gates, clock and Hunt Points as
-- the free task; the step's kills start again from zero).
local trailPicked -- the step chosen in the row (its key); nil: the step's own

-- what a Linked step pays in Hunt Points at a step (the server multiplies
-- the step's points by the step's `points`)
local function trailPoints(step, key)
    local degree = degreeOf(key)
    return math.floor((step.points or 0) * (tonumber(degree and degree.points) or 1) + 0.5)
end

-- the clock a step gives the current Linked step (the server's pace: secs)
local function trailSeconds(trail, degree)
    if not degree or not degree.time or not trail.secs then
        return nil
    end
    return degreeSeconds({ secs = trail.secs }, degree)
end

local function takeTrailDegree(key)
    local trail = state and state.trail
    local degree = degreeOf(key)
    if not trail or trail.finished or not degree then
        return
    end
    local step = (trail.steps or {})[trail.index] or {}
    local seconds = trailSeconds(trail, degree)
    local lines = {}
    if (trail.kills or 0) > 0 then
        lines[#lines + 1] = say('As %d kills desta etapa voltam a zero.', 'The %d kills of this step go back to zero.', trail.kills)
    end
    if seconds then
        lines[#lines + 1] = say('%s: mate %d %s em até %s%s.', '%s: kill %d %s within %s%s.', TaskTier.name(degree.key), step.need or 0, step.many or step.name or '?', limitText(seconds), degree.noDeath and say(', sem morrer', ', without dying') or '')
        lines[#lines + 1] = say('O relógio corre enquanto você está online.', 'The clock runs while you are online.')
        lines[#lines + 1] = riskText(degree, 'trail')
    end
    local function go()
        closeRerollBox()
        trailPicked = nil
        send({ action = 'trailDegree', degree = key })
    end
    if #lines == 0 then
        go()
        return
    end
    closeRerollBox()
    rerollBox = displayGeneralBox(say('Linked Task %d: %s', 'Linked Task %d: %s', trail.index or 0, TaskTier.name(degree.key)),
        table.concat(lines, '\n') .. '\n\n' .. say('Continuar?', 'Go on?'), {
            { text = say('Sim', 'Yes'), callback = go },
            { text = say('Não', 'No'), callback = closeRerollBox },
        }, go, closeRerollBox)
end

-- the step the page shows: the one picked in the list, else the current one
local function shownStep()
    local trail = state.trail
    local steps = trail.steps or {}
    return trailShown and steps[trailShown] and trailShown or math.min(trail.index or 1, math.max(1, #steps))
end

-- the difficulty the page shows: the one picked, else the step's own
local function shownDegree()
    local trail = state and state.trail
    local current = trail and trail.degree or 'normal'
    local picked = trailPicked and degreeOf(trailPicked)
    return picked and picked.open ~= false and trailPicked or current
end

local trailDegreesDrawn

-- the buttons on top: Normal, Difícil, Insano. One shows the step and the
-- whole list as that difficulty pays them; only the step's button takes it.
local function renderTrailDegrees(trail, step)
    local panel = window.trailPanel
    local list = not trail.finished and degreeList() or nil
    panel.ask:setText(list and say('Termine uma para abrir a próxima. Escolha a dificuldade:', 'Finish one to open the next. Choose the difficulty:') or '')
    panel.degrees:setVisible(list ~= nil)
    if not list then
        return
    end
    local row = panel.degrees
    local parts = {}
    for i, degree in ipairs(list) do
        parts[i] = table.concat({ tostring(degree.key), tostring(TaskTier.name(degree.key)), tostring(degree.open), tostring(degree.minLevel) }, ':')
    end
    local drawn = table.concat(parts, '|')
    if trailDegreesDrawn ~= drawn or row:getChildCount() ~= #list then
        trailDegreesDrawn = drawn
        row:destroyChildren()
        local width = math.floor(((row:getWidth() > 0 and row:getWidth() or 728) - 4 * (#list - 1)) / #list)
        for _, degree in ipairs(list) do
            local key = degree.key
            local button = g_ui.createWidget('TrailDegreeTab', row)
            button:setWidth(width)
            button.degreeKey = key
            TaskTier.fill(button.chip, key)
            if degree.open == false then
                button:setTooltip(tr('Abre no level %d', degree.minLevel or 0) .. '\n' .. degreeTooltip(degree))
                Facts.put(button.opens, 'level', degree.minLevel or 0)
                button.opens:setVisible(true)
                button:setEnabled(false)
            else
                button.onClick = function()
                    trailPicked = key
                    modules.game_hunttasks.refresh()
                end
            end
        end
    end
    local suggested = suggestedDegree(step.level)
    local shown = shownDegree()
    for _, button in ipairs(row:getChildren()) do
        local key = button.degreeKey
        local degree = degreeOf(key)
        button:setChecked(key == shown)
        button.star:setVisible(key == suggested)
        button.running:setVisible(key == (trail.degree or 'normal'))
        if degree and degree.open ~= false then
            local full = DEGREE_BOXES[key]
            button:setTooltip(degreeTooltip(degree)
                .. (full and '\n' .. say('O chefe da task paga %s.', 'The task\'s boss pays %s.', say(full[1], full[2])) or '')
                .. (key == suggested and '\n' .. say('Sugerido para o seu level.', 'Suggested for your level.') or '')
                .. (key == (trail.degree or 'normal') and '\n' .. say('É a dificuldade da etapa agora.', 'The step runs at it now.') or ''))
        end
    end
end

-- the step's one button: the hunt, or, with another difficulty shown, the
-- change to it (what that costs is asked before)
local function renderTrailButton()
    local card = window.trailPanel.current
    local trail = state.trail
    if trail.finished or shownStep() ~= trail.index then
        card.go:setVisible(false)
        card.retake:setVisible(false)
        return
    end
    local shown = shownDegree()
    local other = shown ~= (trail.degree or 'normal')
    updateTeleportButton(card.go, 'trail', state.teleportTrail and not other)
    card.retake:setVisible(other)
    if other then
        -- (one task at a time: only a Normal step, without a clock, can wait)
        local wait = trailPaused() and degreeOf(shown).time
        card.retake:setText(say('Trocar para %s', 'Change to %s', TaskTier.name(shown)))
        card.retake:setEnabled(not wait)
        card.retake:setTooltip(wait and say('Termine a task livre primeiro.', 'Finish the free task first.')
            or (trail.kills or 0) > 0 and say('%d kills voltam a zero.', '%d kills go back to zero.', trail.kills) or '')
        card.retake.onClick = function()
            takeTrailDegree(shown)
        end
    end
end

-- the step's relics (taskboss.lua: TaskBuild.linked): a mark on the bar at
-- 1/3 and 2/3 of the kills, lit once one is held there; the button takes an
-- offer still open (its card shows over the map; "Depois" leaves it here)
local function renderTrailRelics(card, step)
    local linked = TaskBuild.linked and TaskBuild.linked()
    local held = {}
    for i, relic in ipairs(linked and linked.relics or {}) do
        held[tonumber(relic.slot) or i] = relic
    end
    local need = step.need or 0
    for slot = 1, 2 do
        local mark = card['mark' .. slot]
        local relic = held[slot]
        mark:setMarginLeft(math.floor(card.bar:getWidth() * slot / 3) - 6)
        mark:setOpacity(relic and relic.name and 1 or 0.55)
        local text
        if linked and linked.forfeit then
            text = tr('Relíquias perdidas (Tudo ou Nada)')
        elseif relic and relic.name then
            text = relic.quality and string.format('%s (%s)', relic.name, relic.quality) or relic.name
        elseif relic then
            text = tr('Pulada')
        else
            text = say('Relíquia aos %d kills', 'Relic at %d kills', math.ceil(need * slot / 3))
        end
        mark:setTooltip(text)
        mark:setVisible(need > 0)
    end
    local open = linked and linked.offer
    card.relicPick:setVisible(open ~= nil)
    card.clock:setMarginBottom(open and 38 or 8)
    card.relicPick:setText(say('Escolher relíquia', 'Pick a relic'))
    card.relicPick.onClick = function()
        -- (the card is over the map, under this window)
        if TaskBuild.openLinkedOffer then
            hide()
            TaskBuild.openLinkedOffer()
        end
    end
end

local function addRewardItem(panel, itemId, tooltip)
    if not itemId or itemId == 0 then
        return
    end
    local item = g_ui.createWidget('TrailRewardItem', panel)
    item:setItemId(itemId)
    item:setTooltip(tooltip)
end

local function addPay(panel, icon, name, value, tip, color)
    local line = g_ui.createWidget('TrailPay', panel)
    local size = Facts.size(icon)
    line.icon:setImageSource(Facts.icon(icon))
    line.icon:setSize({ width = size, height = size })
    line.name:setText(name)
    line.value:setText(value)
    if color then
        line.value:setColor(color)
    end
    line:setTooltip(tip or '')
    if panel:getChildCount() % 2 == 1 then
        line:setBackgroundColor('#00000026')
    end
end

-- what a step pays at the difficulty shown, a line each
local function renderTrailPays(card, trail, step, current)
    local shown = shownDegree()
    local panel = card.pays
    panel:destroyChildren()
    -- (the day's cut is the current step's)
    local xp = current and type(trail.xp) == 'table' and trail.xp or nil
    local cut = xp ~= nil and xp.cut ~= nil
    local levels = TaskTier.levelsShort(state.results, shown, step.level, cut)
    if levels ~= '' then
        addPay(panel, 'exp', say('Experiência', 'Experience'), '+' .. levels .. (cut and ' (' .. cutShare() .. '%)' or ''),
            say('De Bronze a Ouro: ', 'Bronze to Gold: ') .. TaskTier.levelsText(state.results, shown, step.level, cut))
    else
        -- (a server of before: its one number)
        addPay(panel, 'exp', say('Experiência', 'Experience'), '+' .. goldText(math.floor((trail.exp or 0) * (step.boost or 1))))
    end
    addPay(panel, 'points', 'Hunt Points', '+' .. trailPoints(step, shown),
        step.milestone and tr('Etapa de marco: +%d Hunt Points de bônus.', trail.milestonePoints or 0) or nil, step.milestone and '#f7a55f' or nil)
    if (step.charms or 0) > 0 then
        addPay(panel, 'charms', 'Charm points', '+' .. step.charms)
    end
    if (step.gold or 0) > 0 then
        addPay(panel, 'gold', 'Gold', '+' .. goldText(step.gold), tr('+%s de ouro (no banco)', formatNumber(step.gold)))
    end
    local box = DEGREE_BOXES[shown]
    if box and degreeOf(shown) then
        addPay(panel, 'box', say('Caixas do chefe', 'Boss boxes'), DEGREE_BOX_COUNT[shown], say('O chefe da task paga %s.', 'The task\'s boss pays %s.', say(box[1], box[2])))
    end
    -- the items on top: a bag, a milestone's exercise weapon
    card.items:destroyChildren()
    if step.bag then
        addRewardItem(card.items, step.bag, step.bagName or '')
    end
    if step.exercise then
        addRewardItem(card.items, trail.exerciseItem, tr('Recompensa de marco: exercise weapon da sua vocação (500 cargas, na Store Inbox)'))
    end
end

local function renderTrailCurrent()
    local card = window.trailPanel.current
    local trail = state.trail
    local steps = trail.steps or {}
    local index = shownStep()
    local step = steps[index] or {}
    local current = index == trail.index and not trail.finished
    card:setText(say('Etapa %d / %d', 'Step %d / %d', index, #steps))
    card.creature:setOutfit(outfitOf(step.outfit))
    fitText(card.name, step.name or '?')
    card.name:setTooltip(step.variants and step.variants ~= '' and tr('Valem: %s.', step.variants) or '')
    local degree = degreeOf(shownDegree())
    local seconds = current and trailSeconds(trail, degree)
    Facts.fill(card.asks, {
        { 'level', step.level or 0, color = readiness(step.level), tip = levelAndRooms(step.level, step.rooms) },
        { 'kills', formatNumber(step.need or 0), tip = tr('Mate %s (%s de experiência cada).', formatNumber(step.need or 0), formatNumber(step.experience or 0)) },
        degree and degree.time and { 'time', seconds and limitText(seconds) or say('tempo', 'timed'), color = '#f7a55f', tip = riskText(degree, 'trail') },
        degree and degree.noDeath and { 'risk', say('morte', 'death'), color = '#f7a55f', tip = riskText(degree, 'trail') },
    }, { gap = 12 })
    renderTrailPays(card, trail, step, current)
    renderTrailDegrees(trail, step)
    renderTrailButton()
    -- the kills, the clock and the relics are the current step's
    card.bar:setVisible(current)
    if not current then
        card.clock:setVisible(false)
        card.mark1:setVisible(false)
        card.mark2:setVisible(false)
        card.relicPick:setVisible(false)
        return
    end
    setBar(card.bar, trail.kills, step.need, '#9b7bff')
    renderClock(card.clock, 'trail')
    if not trailPaused() and not timeLeft('trail') and not runTime('trail') then
        -- (no clock and not one kill yet: nothing to show)
        card.clock:setVisible(false)
    end
    renderTrailRelics(card, step)
end

local function renderStreak()
    local panel = window.tasksPanel
    local streak = state.streak or 0
    local max = state.streakMax or 5
    local bonus = state.streakBonus or 1
    panel.streakTitle:setText(say('Hunt Points por dia seguido', 'Hunt Points per day in a row'))
    panel.streakTitle:setTooltip(tr('A primeira task livre de cada dia dá +%d Hunt Point por dia seguido (até +%d).', bonus, bonus * max))
    panel.streakDots:destroyChildren()
    local doneToday = (state.dailyCount or 0) > 0
    local today = math.min(max, doneToday and math.max(1, streak) or streak + 1)
    for day = 1, max do
        local dot = g_ui.createWidget('StreakDot', panel.streakDots)
        dot:setText(string.format('+%d', day * bonus))
        dot:setTooltip(tr('Dia %d seguido: +%d Hunt Points', day, day * bonus))
        -- (a day kept: green, the kit's colour of a state; no coloured box)
        if day <= streak then
            dot:setBackgroundColor('#585858')
            dot:setBorderColor('#60f86080')
            dot:setColor('#60f860')
        end
        -- today's box: the one a task done today lights, or just lit
        if day == today then
            dot:setBorderColor('#ffffff')
            dot:setColor(day <= streak and '#60f860' or '#ffffff')
            dot:setTooltip(tr('Hoje: +%d Hunt Points', day * bonus))
        end
    end
end

-- ---------------------------------------------------------------- trail tab

-- the search over the list: a step's name or the monsters that count for it
local trailSearch = ''
local function trailMatches(step)
    return trailSearch == '' or ((step.name or '') .. ' ' .. (step.variants or '')):lower():find(trailSearch, 1, true) ~= nil
end

local renderTrailList
renderTrailList = function()
    local panel = window.trailPanel
    local trail = state.trail
    local steps = trail.steps or {}
    local done = trail.finished and #steps or trail.index - 1
    local bonusText = (trail.milestoneShare or 0) > 0 and tr('+%d%% dos pontos da etapa', trail.milestoneShare) or tr('+%d', trail.milestonePoints or 0)
    panel.current:setTooltip(tr('Cada etapa: experiência em níveis (pelo level da etapa, a dificuldade e a medalha) e pontos que crescem com as kills; a cada %d etapas, %s de bônus. As Linked Tasks inteiras valem %s pontos.',
        trail.milestoneEvery or 5, bonusText, formatNumber(trail.totalPoints or 0))
        .. ((trail.totalCharms or 0) > 0 and tr(' E %s charm points.', formatNumber(trail.totalCharms)) or ''))

    if not trailBuilt then
        panel.list:destroyChildren()
        for i, step in ipairs(steps) do
            local row = g_ui.createWidget('TrailRow', panel.list)
            row:setId('step' .. i)
            row.index:setText(tostring(i))
            row.creature:setOutfit(outfitOf(step.outfit))
            fitText(row.name, step.name)
            row.star:setVisible(step.milestone and true or false)
            row.star:setMarginLeft(row.name:getTextSize().width + 8)
            row.star:setTooltip(say('Marco: bônus de Hunt Points', 'Milestone: bonus Hunt Points'))
            row.name:setTooltip(step.variants and step.variants ~= '' and tr('Valem: %s.', step.variants) or '')
            row.onClick = function()
                trailShown = i ~= trail.index and i or nil
                addEvent(function()
                    if window and state and state.trail then
                        renderTrailCurrent()
                        renderTrailList()
                    end
                end)
            end
        end
        trailBuilt = true
    end

    for i in ipairs(steps) do
        local row = panel.list:getChildById('step' .. i)
        if row then
            row:setVisible(trailMatches(steps[i]))
            -- (the level's colour follows the player's own level)
            local tone = readiness(steps[i].level)
            if row.tone ~= tone then
                row.tone = tone
                Facts.fill(row.facts, {
                    { 'level', steps[i].level or 0, color = tone },
                    { 'kills', formatNumber(steps[i].need or 0) },
                }, { gap = 14, phantom = true })
            end
            row.mark:setVisible(i ~= trail.index or trail.finished)
            row.mark:setImageSource(Facts.icon(i <= done and 'done' or 'lock'))
            row.mark:setOpacity(i <= done and 1 or 0.45)
            local shown = i == shownStep()
            row.status:setText(i == trail.index and i > done and string.format('%d / %d', trail.kills or 0, steps[i].need) or '')
            row.status:setColor('#ffffff')
            row.name:setColor(i <= done and '#60f860' or (shown or i == trail.index) and '#ffffff' or '#c0c0c0')
            row:setBackgroundColor(shown and '#585858' or i % 2 == 0 and '#ffffff07' or '#00000000')
        end
    end
end

local function scrollToCurrent()
    if not window or not state then
        return
    end
    local panel = window.trailPanel
    local row = panel.list:getChildById('step' .. shownStep())
    if row then
        panel.list:ensureChildVisible(row)
    end
end

-- ---------------------------------------------------------------- shop tab

-- name, amount and description of each offer of the server's shop (by key);
-- the server's own label is the fallback. Shown through tr(), like every
-- text of this window ("%" written "%%")
local OFFER_INFO = {
    pocao = { name = 'Poção de XP', lines = { '+50%% de experiência por 1 hora.', 'Vai para a Store Inbox.' } },
    arma = { name = 'Arma do Aprendiz', lines = { 'Uma arma aleatória de level baixo, até 28 de ataque.', 'Já vem Communis ou Rarus.', 'Escolha o tipo da arma na lista acima.' } },
    equipamento = { name = 'Equipamento do Aprendiz', lines = { 'Capacete, armadura, calça, bota ou escudo aleatório de level baixo.', 'Já vem Communis ou Rarus.' } },
    armalendaria = { name = 'Arma do Aprendiz Legendarius', lines = { 'Uma arma aleatória de level baixo, até 28 de ataque.', 'Já vem Legendarius, o segundo grau mais alto.', 'Escolha o tipo da arma na lista acima.' } },
    armamitica = { name = 'Arma do Aprendiz Mythicus', lines = { 'Uma arma aleatória de level baixo, até 28 de ataque.', 'Já vem Mythicus, o grau mais alto.', 'Escolha o tipo da arma na lista acima.' } },
    equiplendario = { name = 'Equipamento do Aprendiz Legendarius', lines = { 'Capacete, armadura, calça, bota ou escudo aleatório de level baixo.', 'Já vem Legendarius, o segundo grau mais alto.' } },
    equipmitico = { name = 'Equipamento do Aprendiz Mythicus', lines = { 'Capacete, armadura, calça, bota ou escudo aleatório de level baixo.', 'Já vem Mythicus, o grau mais alto.' } },
    exercise500 = { name = 'Exercise Weapon', count = '500x', lines = { '500 cargas de treino.', 'Escolha o tipo na lista acima.', 'Vai para a Store Inbox.' } },
    exercise = { name = 'Lasting Exercise Weapon', count = '14400x', lines = { '14.400 cargas de treino.', 'Escolha o tipo na lista acima.', 'Vai para a Store Inbox.' } },
    pergaminho = { name = 'Pergaminho de Raridade', lines = { 'Use em uma arma ou armadura para sortear uma raridade nova.', 'Chances: Communis 40%%, Rarus 32%%, Praeclarus 18%%, Legendarius 8%%, Mythicus 2%%.' } },
    ascensao = { name = 'Pergaminho de Ascensão', lines = { 'Use em um item com raridade: ele sobe um grau e ganha um bônus novo.', 'Os bônus que o item já tem ficam iguais.' } },
    mitica = { name = 'Bag of Mythical', lines = { 'Abre um item aleatório que já vem Mythicus, o grau mais alto.' } },
    desire = { name = 'Bag You Desire', lines = { 'Abre um item da Soul War: arma, armadura, calça, bota ou o Soulbastion.' } },
    -- the level and the cap are the server's HuntTaskConfig.coinsOffer
    coins = { name = '25 Mythos Coins', count = '25x', lines = { 'Coins para gastar na Store.', 'A partir do level 100.', 'Até 250 coins por semana por conta.' } },
    pouch = { name = 'Loot Pouch', lines = { 'Vai para a Store Inbox.' } },
    wildcards = { name = '5 Prey Wildcards', count = '5x', lines = { 'Para rerrolar e travar as suas presas na janela de Prey.' } },
    blessings = { name = 'Blessings', lines = { 'Todas as 7 blessings regulares que você ainda não tem (não inclui a Twist of Fate).', 'Fora de luta.' } },
    templo = { name = 'Temple Teleport', lines = { 'Leva você de volta ao templo na hora.', 'Fora de luta.' } },
    conversor = { name = 'Magic Gold Converter', lines = { 'Troca as moedas sozinho: 100 gold viram 1 platinum e assim por diante.', 'Vai para a Store Inbox.' } },
    charmslot = { name = 'Charm Expansion', lines = { 'Permanente: um charm a mais por criatura.' } },
    preyslot = { name = 'Slot de Prey', lines = { 'Permanente: libera o terceiro slot de Prey.' } },
    montaria = { name = 'Montaria', lines = { 'Qualquer montaria que você ainda não tem.', 'Escolha na lista acima; a montaria já sai liberada.' } },
    -- 2026-11-30
    duplex = { name = 'Wealth Duplex', lines = { 'Um sorteio de loot a mais em cada monstro, por 1 hora.', 'O jogo deixa usar uma a cada 24 horas.', 'Vai para a Store Inbox.' } },
    bestiario = { name = 'Bestiary Betterment', lines = { 'Cada kill conta em dobro no Bestiário, por 1 hora.', 'O jogo deixa usar uma a cada 24 horas.', 'Vai para a Store Inbox.' } },
    charms = { name = '50 Charm Points', count = '50x', lines = { 'Para liberar charms no Bestiário.', 'As tasks também pagam charm points.' } },
    bossreset = { name = 'Recarga de boss', lines = { 'Zera a recarga de um boss: você pode lutar de novo na hora.', 'Escolha o boss na lista acima.' } },
}

local selectedOffer

-- how many of the chosen offer the Buy button buys (the server buys at most
-- SHOP_MAX_COUNT in one go, hunt_tasks shopMaxCount); a mount and the Loot
-- Pouch go one at a time
local SHOP_MAX_COUNT = 100
local SINGLE_OFFERS = { montaria = true, pouch = true, bossreset = true }
local quantity = 1
local quantityKey

-- mount picture when the player has every mount (nothing left to preview)
local FALLBACK_MOUNT_LOOK = 370

-- offers with no item of their own: a picture of the client
local OFFER_IMAGES = {
    wildcards = '/images/game/prey/prey_select',
    preyslot = '/images/game/prey/prey_select',
}

local SHOP_ART = { madeira = 'wood', prata = 'silver', ouro = 'gold' }
local function setOfferImage(box, offer, mountLook, large)
    if offer.key == 'montaria' and not (mountLook and mountLook > 0) then
        mountLook = FALLBACK_MOUNT_LOOK
    end
    box.item:setVisible(false)
    box.icon:setVisible(false)
    box.creature:setVisible(false)
    local sprite = offer.chest and SHOP_ART[offer.chest.key]
    local size = sprite and (large and 80 or 56) or 32
    box.icon:setSize({ width = size, height = size })
    if sprite then
        box.icon:setVisible(true)
        box.icon:setImageSource('/images/mythos/atlas/' .. sprite .. size)
    elseif offer.key == 'montaria' and mountLook and mountLook > 0 then
        box.creature:setVisible(true)
        box.creature:setOutfit({ type = mountLook })
    elseif offer.key == 'coins' then
        box.icon:setVisible(true)
        box.icon:setImageSource('/images/store/icon-tibiacoin')
    elseif OFFER_IMAGES[offer.key] then
        box.icon:setVisible(true)
        box.icon:setImageSource(OFFER_IMAGES[offer.key])
    elseif offer.item and offer.item > 0 then
        box.item:setVisible(true)
        box.item:setItemId(offer.item)
    end
end

-- the most of `offer` the points pay for (at least 1, to show its price)
local function maxQuantity(offer)
    if SINGLE_OFFERS[offer.key] then
        return 1
    end
    local can = math.floor((state.points or 0) / math.max(1, offer.price))
    return math.max(1, math.min(SHOP_MAX_COUNT, can))
end

-- the total price and the Buy button for the quantity
local function refreshQuantity(offer, keepText)
    local details = window.shopPanel.details
    local row = details.quantity
    local top = maxQuantity(offer)
    quantity = math.max(1, math.min(top, quantity))
    row:setVisible(not SINGLE_OFFERS[offer.key])
    if not keepText then
        row.amount.updating = true
        row.amount:setText(tostring(quantity))
        row.amount.updating = false
    end
    row.minus:setEnabled(quantity > 1)
    row.plus:setEnabled(quantity < top)
    row.max:setEnabled(quantity < top)
    local total = offer.price * quantity
    local affordable = (state.points or 0) >= total
    details.price:setText(formatNumber(total))
    details.price:setColor(affordable and '#dfdfdf' or '#f75f5f')
    details.buy:setText(quantity > 1 and tr('Comprar %dx', quantity) or tr('Comprar'))
    return affordable
end

-- ---------------------------------------------------------------- chests

-- A chest of the shop (the owner, 2026-11-30: "tipo do CS, os itens que vão
-- vindo"): the server rolls and records the prize, then sends a strip of
-- prizes and where it stops ("chestResult"); the strip slides here and slows
-- down until the prize is under the mark, and the server gives the prize when
-- it stops (PrizeReel.ended(pid); the owner, 2026-12-06: no spoiler). The
-- slide decides nothing: closing the window, another tab or "Pular" only end
-- it sooner.
-- The cells are made once and moved as one (the strip's margin): the
-- browser build is slow, nothing is rebuilt while it slides.

-- the tiers of the prizes, in the grades' colours of the rarity windows
local TIER_COLORS = { '#c0c0c0', '#63c08a', '#4f8fe8', '#af78ea', '#e2a443', '#e8e4ff' }
local CELL, CELL_GAP = 46, 4
local REEL_MS, REEL_FRAME_MS = 5200, 25
local DESC_TOP, DESC_TOP_CHEST = 40, 92
-- rolling: the strip is sliding; waiting: the server was asked; result: the
-- last "chestResult", shown until another offer is picked
local reel = { rolling = false, waiting = false }

-- the Hunt Points to show: while the strip slides, the ones of before with
-- the chest paid, so a prize in points is not told by the balance first
local function shownPoints()
    if reel.rolling and reel.shownPoints then
        return reel.shownPoints
    end
    return state and state.points or 0
end

-- 46 -> "46%", 3.5 -> "3,5%"
local function chanceText(value)
    local text = string.format('%.1f', tonumber(value) or 0)
    text = text:gsub('%.0$', '')
    text = text:gsub('%.', ',')
    return text .. '%'
end

local function reelWidgets()
    local details = window.shopPanel.details
    return details.reel, details.reel.strip, details.reel.marker, details.reelResult
end

-- a cell of the strip: the prize's picture and its tier's colour
local function fillCell(cell, itemId, icon, tier)
    local hasItem = (tonumber(itemId) or 0) > 0
    cell.item:setVisible(hasItem)
    cell.icon:setVisible(not hasItem)
    if hasItem then
        cell.item:setItemId(itemId)
    else
        cell.icon:setImageSource(icon == 'wildcards' and '/images/game/prey/prey_select' or '/game_brevespanel/images/taskshop')
    end
    cell.bar:setBackgroundColor(TIER_COLORS[tonumber(tier) or 1] or TIER_COLORS[1])
    cell:setBorderColor('#272727')
end

-- `count` cells showing, the others kept hidden for the next strip
local function stripCells(count)
    local _, strip = reelWidgets()
    while strip:getChildCount() < count do
        g_ui.createWidget('ChestCell', strip)
    end
    local cells = strip:getChildren()
    for index, cell in ipairs(cells) do
        cell:setVisible(index <= count)
    end
    strip:setWidth(count * (CELL + CELL_GAP))
    return cells
end

local function stopReelEvents()
    if reel.event then
        removeEvent(reel.event)
        reel.event = nil
    end
    if reel.waitEvent then
        removeEvent(reel.waitEvent)
        reel.waitEvent = nil
    end
end

-- the strip stops on the prize, now. `quiet`: the caller draws the window
-- itself (another offer, another tab, the window closing)
-- the bar's points badge, drawn again when the reel ends (set further down,
-- where updateBadge is: a points prize left the badge at the balance of
-- before until the next kill)
local reelBadge

local function finishReel(quiet)
    if not reel.rolling then
        return
    end
    reel.rolling = false
    stopReelEvents()
    local data = reel.data
    reel.result = data
    -- the server gives the prize now (gamelib prizereel.lua)
    if data and PrizeReel and PrizeReel.ended then
        PrizeReel.ended(data.pid)
    end
    if window and data then
        local _, strip, _, result = reelWidgets()
        strip:setMarginLeft(-math.floor(reel.target + 0.5))
        local color = TIER_COLORS[tonumber(data.prize.tier) or 1] or TIER_COLORS[1]
        local cell = strip:getChildren()[data.stop]
        if cell then
            cell:setBorderColor(color)
        end
        result:setColor(color)
        -- (an item's own name already ends with its grade: "glacial rod (Communis)")
        local tierName, prizeLabel = tostring(data.prize.tierName or ''), tostring(data.prize.label or '')
        result:setText(prizeLabel:find(tierName, 1, true) and prizeLabel or (tierName .. ': ' .. prizeLabel))
        showMessage(data.text, true)
        if MythosSound and MythosSound.event then
            local tier = tonumber(data.prize.tier) or 1
            if tier >= 6 and MythosSound.play then
                MythosSound.play('bell', 0.9)
            end
            MythosSound.event(tier >= 4 and 'win' or 'plain', 0)
        end
    end
    if not quiet then
        -- the state that came while it slid
        refresh()
    end
    if reelBadge then
        reelBadge()
    end
end

local function stepReel()
    if not reel.rolling or not window then
        return
    end
    local reelBox, strip = reelWidgets()
    local t = math.min(1, (g_clock.millis() - reel.startedAt) / REEL_MS)
    -- fast at first, then slower and slower
    local offset = math.floor(reel.target * (1 - (1 - t) ^ 4) + 0.5)
    strip:setMarginLeft(-offset)
    local under = math.floor((offset + reelBox:getWidth() / 2) / (CELL + CELL_GAP))
    if under ~= reel.lastCell then
        reel.lastCell = under
        local now = g_clock.millis()
        if now - reel.lastTick >= 70 and MythosSound and MythosSound.play then
            reel.lastTick = now
            MythosSound.play('tick', 0.35)
        end
    end
    if t >= 1 then
        finishReel()
    end
end

local function startReel(data)
    local reelBox, strip, marker, result = reelWidgets()
    local cells = stripCells(#data.strip)
    for index, cell in ipairs(data.strip) do
        fillCell(cells[index], cell.i, cell.c, cell.t)
        cells[index]:setTooltip('')
    end
    marker:setVisible(true)
    result:setText('')
    -- the prize's cell under the mark, a little off its middle
    local middle = (data.stop - 1) * (CELL + CELL_GAP) + CELL / 2 + math.random(-15, 15)
    reel.target = math.max(0, middle - reelBox:getWidth() / 2)
    reel.data, reel.result = data, nil
    reel.startedAt, reel.lastCell, reel.lastTick = g_clock.millis(), 0, 0
    reel.rolling = true
    strip:setMarginLeft(0)
    stopReelEvents()
    reel.event = cycleEvent(stepReel, REEL_FRAME_MS)
end

-- the server answered, or will not: the wait is over
local function endChestWait()
    reel.waiting = false
    if reel.waitEvent then
        removeEvent(reel.waitEvent)
        reel.waitEvent = nil
    end
end

local function openChest(chest)
    if reel.rolling then
        -- the button reads "Pular"; the second click of a double click on
        -- "Abrir" is not a skip
        if g_clock.millis() - (reel.sentAt or 0) >= 700 then
            finishReel()
        end
        return
    end
    if reel.waiting or not state then
        return
    end
    reel.waiting, reel.result = true, nil
    reel.sentAt = g_clock.millis()
    reel.pointsBefore = state.points or 0
    local details = window.shopPanel.details
    details.buy:setEnabled(false)
    window.earned:setEnabled(false)
    details.buy:setText(tr('Abrindo...'))
    send({ action = 'chest', key = chest.key })
    reel.waitEvent = scheduleEvent(function()
        reel.waitEvent = nil
        if reel.waiting then
            reel.waiting = false
            showMessage(tr('O servidor não respondeu. Se o baú abriu, o prêmio já está com você.'), false)
            refresh()
        end
    end, 6000)
end

-- the chosen chest: its picture and price, the strip, and every prize with
-- its chance
local function showChestDetails(offer)
    local chest = offer.chest
    selectedOffer = offer
    quantityKey = offer.key
    local details = window.shopPanel.details
    local reelBox, strip, marker, result = reelWidgets()
    details.name:setText(chest.name)
    details.quantity:setVisible(false)
    details.options.onOptionChange = nil
    details.options:clearOptions()
    details.options:setVisible(false)
    setOfferImage(details.image, offer, nil, true)
    reelBox:setVisible(true)
    result:setVisible(true)
    details.descBox:setMarginTop(DESC_TOP_CHEST)

    local affordable = shownPoints() >= chest.price
    details.price:setText(formatNumber(chest.price))
    details.price:setColor(affordable and '#dfdfdf' or '#f75f5f')
    local pending = state.chestPending
    local shown = reel.result and reel.result.key == chest.key
    if pending then
        -- a prize a full backpack left waiting: it comes before another chest
        details.buy:setText(tr('Receber'))
        details.buy:setEnabled(true)
        details.buy.onClick = function()
            send({ action = 'chestTake' })
        end
    else
        details.buy:setText(reel.waiting and say('Abrindo...', 'Opening...')
            or say('Comprar', 'Buy'))
        details.buy:setEnabled(affordable and not reel.waiting)
        details.buy.onClick = function()
            openChest(chest)
        end
    end

    if not shown then
        -- at rest: what the chest holds, the best first
        local cells = stripCells(#chest.prizes)
        for index = 1, #chest.prizes do
            local prize = chest.prizes[#chest.prizes + 1 - index]
            fillCell(cells[index], prize.item, prize.icon, prize.tier)
            cells[index]:setTooltip(tostring(prize.label) .. ' (' .. chanceText(prize.chance) .. ')')
        end
        strip:setMarginLeft(4)
        marker:setVisible(false)
        local left = shownPoints() - chest.price
        result:setColor(affordable and '#c0c0c0' or '#f7a55f')
        result:setText(affordable
            and ''
            or say('Faltam %s', '%s more', formatNumber(-left)))
    end
    if pending then
        result:setColor(RISKY)
        result:setText(tr('Prêmio guardado: ') .. tostring(pending))
    end

    details.descBox:destroyChildren()
    -- a grade a line: its chance, then its prizes, each with its own
    for _, tier in ipairs(chest.tiers or {}) do
        local parts = {}
        for _, prize in ipairs(chest.prizes) do
            if prize.tier == tier.tier then
                parts[#parts + 1] = tostring(prize.label) .. ' ' .. chanceText(prize.chance)
            end
        end
        local line = g_ui.createWidget('ShopChanceLine', details.descBox)
        line.bar:setBackgroundColor(TIER_COLORS[tier.tier] or TIER_COLORS[1])
        line.chance:setText(chanceText(tier.chance))
        line.name:setText(tier.name == 'Comum' and say('Sem raridade', 'No rarity') or tostring(tier.name))
        line.name:setColor(TIER_COLORS[tier.tier] or TIER_COLORS[1])
        line:setTooltip(table.concat(parts, '\n'))
    end
    if pending then
        local note = g_ui.createWidget('ShopDescLine', details.descBox)
        note:setColor(RISKY)
        note:setText(tr('Libere a mochila ou a Store Inbox e clique em Receber.'))
    end
end

local function showOfferDetails(offer)
    -- a strip still sliding ends here: its prize is given now
    finishReel(true)
    window.earned:setEnabled(not reel.waiting)
    if not selectedOffer or selectedOffer.key ~= offer.key then
        reel.result = nil
    end
    if offer.chest then
        showChestDetails(offer)
        return
    end
    selectedOffer = offer
    local details = window.shopPanel.details
    details.reel:setVisible(false)
    details.reelResult:setVisible(false)
    details.descBox:setMarginTop(DESC_TOP)
    local info = OFFER_INFO[offer.key] or {}
    details.name:setText(info.name and tr(info.name) or offer.label)
    -- a new offer starts at 1; after a purchase the same one keeps its count
    if quantityKey ~= offer.key then
        quantity = 1
        quantityKey = offer.key
    end
    local affordable = refreshQuantity(offer)
    details.buy:setEnabled(affordable)
    local row = details.quantity
    local function change(value, keepText)
        quantity = value
        details.buy:setEnabled(refreshQuantity(offer, keepText))
    end
    row.minus.onClick = function()
        change(quantity - 1)
    end
    row.plus.onClick = function()
        change(quantity + 1)
    end
    row.max.onClick = function()
        change(maxQuantity(offer))
    end
    row.amount.onTextChange = function(widget, text)
        if widget.updating then
            return
        end
        local value = tonumber((text or ''):match('%d+'))
        if value then
            -- keep what is being typed unless it goes past the maximum
            local top = maxQuantity(offer)
            change(value, value >= 1 and value <= top)
        end
    end
    setOfferImage(details.image, offer)

    details.descBox:destroyChildren()
    for _, line in ipairs(info.lines or { offer.label }) do
        local label = g_ui.createWidget('ShopDescLine', details.descBox)
        label:setText(info.lines and tr(line) or line)
    end
    if not affordable then
        local label = g_ui.createWidget('ShopDescLine', details.descBox)
        label:setColor('#f75f5f')
        label:setText(tr('Faltam %s Hunt Points.', formatNumber(offer.price - (state.points or 0))))
    end

    -- a list to choose from: mounts, or the kind of weapon
    local combo = details.options
    combo.onOptionChange = nil
    combo:clearOptions()
    combo:setVisible(false)
    if offer.key == 'montaria' then
        local mounts = state.mounts or {}
        for _, mount in ipairs(mounts) do
            combo:addOption(mount[1], mount)
        end
        combo.onOptionChange = function()
            local option = combo:getCurrentOption()
            if option and option.data then
                setOfferImage(details.image, offer, option.data[2])
            end
        end
        if #mounts > 0 then
            combo:setVisible(true)
            combo:setCurrentIndex(1, true)
            combo.onOptionChange()
        else
            details.buy:setEnabled(false)
            local label = g_ui.createWidget('ShopDescLine', details.descBox)
            label:setText(tr('Você já tem todas as montarias!'))
        end
    elseif offer.key == 'bossreset' then
        -- the bosses the character has on cooldown: { lever, name, seconds }
        local bosses = state.bossCooldowns or {}
        for _, boss in ipairs(bosses) do
            combo:addOption(tostring(boss[2]) .. ' (' .. formatDuration(tonumber(boss[3]) or 0) .. ')', boss)
        end
        if #bosses > 0 then
            combo:setVisible(true)
            combo:setCurrentIndex(1, true)
        else
            details.buy:setEnabled(false)
            local label = g_ui.createWidget('ShopDescLine', details.descBox)
            label:setText(tr('Nenhum boss seu está em recarga agora.'))
        end
    elseif offer.options and #offer.options > 0 then
        for _, option in ipairs(offer.options) do
            combo:addOption(option[2], option)
        end
        combo.onOptionChange = function()
            local option = combo:getCurrentOption()
            if option and option.data and option.data[3] then
                details.image.item:setItemId(option.data[3])
            end
        end
        combo:setVisible(true)
        combo:setCurrentIndex(1, true)
    end

    details.buy.onClick = function()
        local option = combo:isVisible() and combo:getCurrentOption()
        if offer.key == 'montaria' then
            if option and option.data then
                send({ action = 'buy', key = offer.key, mount = option.data[1] })
            end
        elseif option and option.data then
            send({ action = 'buy', key = offer.key, option = option.data[1], count = quantity })
        else
            send({ action = 'buy', key = offer.key, count = quantity })
        end
    end
end

-- true while the list's rows are being made (renderShop)
local buildingShop = false

local function renderShop()
    local panel = window.shopPanel
    local mythos = modules.game_mythos
    window.earned:setVisible(currentTab == 'shop' and mythos ~= nil and mythos.openTarget ~= nil)
    window.earned:setText(say('Meus baús', 'My chests'))
    window.earned.onClick = function()
        if not reel.waiting and not reel.rolling and mythos and mythos.openTarget then
            hide()
            mythos.openTarget('chests')
        end
    end
    window.earned:setEnabled(not reel.waiting and not reel.rolling)
    if reel.rolling then
        -- the strip is sliding: the list is drawn when it stops (finishReel)
        return
    end
    local keepKey = selectedOffer and selectedOffer.key
    buildingShop = true
    panel.listBox.list:destroyChildren()
    -- after a purchase the same offer stays chosen
    local focusRow, focusOffer
    -- cheapest first (a stable sort: equal prices keep the server's order)
    local offers = {}
    -- the chests come first, whatever their price
    for i, chest in ipairs(state.chests or {}) do
        offers[#offers + 1] = { offer = { key = 'chest:' .. tostring(chest.key), chest = chest, price = chest.price, item = chest.item, label = chest.name }, index = i, first = true }
    end
    for i, offer in ipairs(state.shop or {}) do
        offers[#offers + 1] = { offer = offer, index = i }
    end
    table.sort(offers, function(a, b)
        if (a.first or false) ~= (b.first or false) then
            return a.first == true
        end
        if a.offer.price ~= b.offer.price then
            return a.offer.price < b.offer.price
        end
        return a.index < b.index
    end)
    for _, sorted in ipairs(offers) do
        local offer = sorted.offer
        local info = OFFER_INFO[offer.key] or {}
        local row = g_ui.createWidget('ShopOffer', panel.listBox.list)
        row.name:setText(info.name and tr(info.name) or offer.label)
        row.count:setText(not offer.chest and info.count or '')
        row.price:setText(formatNumber(offer.price))
        row.price:setColor((state.points or 0) >= offer.price and '#dfdfdf' or '#f75f5f')
        setOfferImage(row.image, offer, offer.key == 'montaria' and state.mounts and state.mounts[1] and state.mounts[1][2])
        row.onFocusChange = function(widget, focused)
            -- (a list gives its first row the focus as it is made: only the
            -- player's own pick, or the one kept below, shows its details)
            if focused and not buildingShop then
                showOfferDetails(offer)
            end
        end
        if not focusRow or offer.key == keepKey then
            focusRow, focusOffer = row, offer
        end
    end
    buildingShop = false
    if focusRow then
        panel.listBox.list:focusChild(focusRow, KeyboardFocusReason)
        showOfferDetails(focusOffer)
    end
end

-- ---------------------------------------------------------------- render

local function render()
    if not window or not state then
        return
    end
    window.points:setText(formatNumber(shownPoints()))
    renderDaily()
    -- the free task's relics and boss (taskboss.lua)
    TaskBuild.render(state)
    renderTrailCurrent()
    renderStreak()
    renderTrailList()
    if currentTab == 'shop' then
        renderShop()
    end
end

function refresh()
    render()
end

local function tick()
    tickEvent = nil
    if not window or not window:isVisible() then
        return
    end
    if state and state.resetAt then
        local left = state.resetAt - (os.time() + timeOffset)
        if (state.dailyCount or 0) >= (state.dailyLimit or 3) then
            window.tasksPanel.dailyCard.title:setText(dailyTitle())
        end
        if left < -3 and left > -15 then
            state.resetAt = nil
            send({ action = 'open' })
        end
    end
    -- the hunt teleport countdown on the two cards
    if state and teleportReadyAt >= os.time() - 1 then
        local cards = window.tasksPanel
        if state.daily and not state.daily.done then
            updateTeleportButton(cards.dailyCard.action2, 'daily', state.teleportDaily)
        end
        if state.trail and not state.trail.finished then
            renderTrailButton()
        end
    end
    tickEvent = scheduleEvent(tick, 1000)
end

local function startTick()
    if tickEvent then
        removeEvent(tickEvent)
    end
    tickEvent = scheduleEvent(tick, 10)
end

-- ---------------------------------------------------------------- panel badge

-- the monster and the kills left show on the Hunt Tasks row of the Mythos
-- panel (like the Heal Bot's ON): the daily task while it runs, otherwise the
-- current Hunter's Trail step
local function shortName(name, max)
    name = tostring(name or '?')
    max = max or 16
    if #name <= max then
        return name
    end
    return (name:sub(1, max - 1):gsub('%s+$', '')) .. '.'
end

-- "Lost Thrower 0/65", and "Lost Th. 0/65" for a bar short of room
local function rowText(name, kills, need)
    local count = string.format(' %d/%d', kills or 0, need or 0)
    return shortName(name) .. count, shortName(name, 8) .. count
end

-- "Teleport" on the daily task and Trail rows of the Mythos bar: the same
-- hunt teleport as "Ir para a hunt", with its cooldown counting down
local barTeleportEvent

function updateBarTeleports()
    local panel = modules.game_brevespanel
    if not panel or not panel.setFeatureAction then
        return
    end
    if barTeleportEvent then
        removeEvent(barTeleportEvent)
        barTeleportEvent = nil
    end
    local left = teleportReadyAt - os.time()
    local text = left > 0 and string.format('%d:%02d', math.floor(left / 60), left % 60) or tr('Ir caçar')
    local tooltip = tr('Leva você direto para a hunt deste monstro, de graça. Só fora de combate (em área protegida ou sem battle), a cada 5 segundos.')
    local daily = state and state.daily
    local dailyOn = state and state.teleportDaily and daily and daily.monster and not daily.done
    local trail = state and state.trail
    local trailOn = state and state.teleportTrail and trail and not trail.finished
    -- on a bar short of room
    local short = left > 0 and text or tr('Hunt')
    panel.setFeatureAction('tasks', dailyOn and text or nil, tooltip, function() send({ action = 'teleport', which = 'daily' }) end, left <= 0, short, 'teleport_small')
    panel.setFeatureAction('trail', trailOn and text or nil, tooltip, function() send({ action = 'teleport', which = 'trail' }) end, left <= 0, short, 'teleport_small')
    if left > 0 and (dailyOn or trailOn) then
        barTeleportEvent = scheduleEvent(updateBarTeleports, 1000)
    end
end

-- the task the Hunter's Journey shows (game_journey), and its teleport
-- Read-only snapshot for Hoje. Use the tracker's own clock and medal limits.
function taskPace(kind)
    local task = runningTask(kind)
    if not task then return '' end
    if state.results and task.par and runTime(kind) then
        return medalLine(kind)
    end
    local remaining = timeLeft(kind)
    if remaining then
        return say('Tempo restante  %s', 'Time left  %s', clockText(remaining))
    end
    return ''
end

function getState()
    return state
end

-- the free task's monsters, when the picker asked for them (records.lua)
function getChoices()
    return choiceList()
end

-- the Recordes window, on the monster of the page's task (records.lua)
function openRecords()
    local monster
    if currentTab == 'trail' then
        local trail = state and state.trail
        local step = trail and trail.steps and trail.steps[trail.index or 0]
        monster = step and step.name
    else
        local daily = state and state.daily
        monster = daily and daily.key
    end
    askChoices()
    -- the records are a view of the Caçar door's Ranking page now (Phase 3)
    local ranking = modules.game_taskranking
    if ranking and ranking.show then
        hide()
        return ranking.show('records', monster)
    end
    TaskRecords.show(monster)
end

function teleport(which)
    send({ action = 'teleport', which = which })
end

-- when the task teleport is ready again (the tour sees it used)
function getTeleportReadyAt()
    return teleportReadyAt
end

-- The skulls of the task a bar row shows (brevespanel's setFeatureDecor):
-- left of its "Hydra 120/400", skulls only (the colour says the rest)
local rowTier = {} -- bar row id -> the difficulty's key, or nil
local decorSet = {}

local function rowDecor(id)
    return function(button, right)
        local key = rowTier[id]
        local chip = button.tierChip
        if not key then
            if chip and not chip:isDestroyed() then
                chip:hide()
            end
            return 0
        end
        if not chip or chip:isDestroyed() then
            chip = g_ui.createWidget('TaskTierChip', button)
            chip:addAnchor(AnchorRight, 'parent', AnchorRight)
            chip:addAnchor(AnchorVerticalCenter, 'parent', AnchorVerticalCenter)
            button.tierChip = chip
        end
        local width = TaskTier.fill(chip, key, true)
        chip:setMarginRight(right)
        chip:setTooltip(TaskTier.name(key))
        chip:show()
        return width
    end
end

local function setRowTier(panel, id, key)
    if not panel.setFeatureDecor then
        return
    end
    if decorSet[id] and rowTier[id] == key then
        return
    end
    rowTier[id] = key
    decorSet[id] = true
    panel.setFeatureDecor(id, rowDecor(id))
end

local function updateBadge()
    if modules.game_journey and modules.game_journey.onTaskState then
        modules.game_journey.onTaskState(state)
    end
    local panel = modules.game_brevespanel
    if not panel or not panel.setFeatureLabel then
        return
    end
    local split = next(sectionButtons) ~= nil
    local daily = state and state.daily
    local dailyText, dailyShort
    if daily and daily.monster and not daily.done and (daily.need or 0) > 0 then
        dailyText, dailyShort = rowText(daily.monster, daily.kills, daily.need)
    end
    local trail = state and state.trail
    local step = trail and not trail.finished and trail.steps and trail.steps[trail.index]
    local trailText, trailShort
    if step then
        trailText, trailShort = rowText(step.name, trail.kills, step.need)
    end
    local dailyTier = dailyText and (daily.degree or 'normal') or nil
    local trailTier = trailText and (trail.degree or 'normal') or nil
    local trailColor = trailPaused() and '#909090' or '#b7a2ff'
    if not split then
        -- one row for everything: the daily task, else the trail step
        if dailyText then
            panel.setFeatureLabel('tasks', dailyText, '#e0c060', dailyShort)
            setRowTier(panel, 'tasks', dailyTier)
        else
            panel.setFeatureLabel('tasks', trailText, '#7fb2ff', trailShort)
            setRowTier(panel, 'tasks', trailTier)
        end
        return
    end
    panel.setFeatureLabel('tasks', dailyText, '#e0c060', dailyShort)
    panel.setFeatureLabel('trail', trailText, trailColor, trailShort)
    setRowTier(panel, 'tasks', dailyTier)
    setRowTier(panel, 'trail', trailTier)
    -- "feita", or a timed task's clock (the door shows it)
    updateBarClocks()
    panel.setFeatureState('taskshop', state and (formatNumber(shownPoints()) .. ' Hunt Points') or nil, '#e2a443')
    updateBarTeleports()
end

reelBadge = updateBadge

-- The row's badge: a timed task's time left ("65:10", whole minutes so the
-- number never rises), in the step's colour, orange and red near the end; a
-- free task done says "feita". The door shows the free task's, else the
-- Linked step's.
updateBarClocks = function()
    local panel = modules.game_brevespanel
    if not panel or not panel.setFeatureState or not next(sectionButtons) then
        return
    end
    local daily = state and state.daily
    local left = timeLeft('daily')
    if left then
        panel.setFeatureState('tasks', barClockText(left), clockColor(left, daily.degree))
    else
        panel.setFeatureState('tasks', (daily and daily.done) and tr('feita') or nil, '#7fd35a')
    end
    local trailLeft = timeLeft('trail')
    if trailPaused() then
        panel.setFeatureState('trail', say('pausa', 'hold'), '#909090')
        return
    end
    panel.setFeatureState('trail', trailLeft and barClockText(trailLeft) or nil, trailLeft and clockColor(trailLeft, state.trail.degree) or nil)
end

-- ---------------------------------------------------------------- the tracker

-- "What I'm doing", over the map's top left (TaskTrackerBox; the task
-- boss's chip has the top right): the task that runs (its monster and count,
-- its meter, its difficulty with a timed one's clock, orange then red near
-- the end, the next medal) and a line per other thing: the Linked step on
-- hold, the Mythos contract (game_mythos: setTrackerLine). One card since
-- 2026-12-07 (the HUD kit, the owner: "pode seguir com a A"): the task's box
-- and the contract's box were two. A click opens the task's page. Switched in
-- the window (`hunttask_tracker`); the contract's line by its own switch.
local tracker
local trackerLines = {} -- key -> { text, color } from other modules
-- The card grows to its longest line up to CARD_MAX, and a line longer than
-- that breaks at its words (2026-12-07: a real "Medalha de Bronze ao
-- terminar" was clipped at 200 px). `widest`: this update's longest line.
-- (Measured on an update, as the old tracker did; nothing per frame.)
local CARD_MAX, widest = 240, 0
local function fitLine(label, text)
    label:setText(text)
    widest = math.max(widest, label:getTextSize().width)
    label:setHeight(14)
    if label:getTextSize().width <= CARD_MAX - 16 then
        return 14
    end
    local lines, line = {}, ''
    for word in text:gmatch('%S+') do
        label:setText(line == '' and word or (line .. ' ' .. word))
        if line ~= '' and label:getTextSize().width > CARD_MAX - 16 then
            lines[#lines + 1], line = line, word
        else
            line = label:getText()
        end
    end
    lines[#lines + 1] = line
    label:setText(table.concat(lines, '\n'))
    label:setHeight(14 * #lines)
    return 14 * #lines
end

local function trackerOn()
    return g_settings.getBoolean('hunttask_tracker', true)
end

local function destroyTracker()
    if tracker and not tracker:isDestroyed() then
        tracker:destroy()
    end
    tracker = nil
end

updateTracker = function()
    local free, linked = runningTask('daily'), runningTask('trail')
    local held = trailPaused() and state.trail
    local kind = free and 'daily' or 'trail'
    local task = trackerOn() and (free or linked) or nil
    local notes = {}
    if trackerOn() and held then
        -- (one task at a time: the step waits for the free task, greyed)
        local step = (held.steps or {})[held.index] or {}
        notes[#notes + 1] = { tr('Linked %d: %s %d/%d', held.index or 0, shortName(step.name, 14), held.kills or 0, step.need or 0) .. say(' (em pausa)', ' (on hold)'), '#808080' }
    end
    for _, key in ipairs({ 'mythos' }) do
        if trackerLines[key] then
            notes[#notes + 1] = trackerLines[key]
        end
    end
    local map = modules.game_interface and modules.game_interface.getMapPanel()
    if not g_game.isOnline() or not map or (not task and #notes == 0) then
        destroyTracker()
        return
    end
    if not tracker or tracker:isDestroyed() then
        tracker = g_ui.createWidget('TaskTrackerBox', map)
        tracker:addAnchor(AnchorTop, 'parent', AnchorTop)
        tracker:addAnchor(AnchorLeft, 'parent', AnchorLeft)
        tracker:setMargin(8, 0, 0, 8)
        tracker.onMouseRelease = function(widget, pos, button)
            if button ~= MouseLeftButton then
                return false
            end
            openSection(widget.kind == 'trail' and 'trail' or 'tasks')
            return true
        end
    end
    tracker.kind = task and kind or (held and 'trail') or 'tasks'
    for _, id in ipairs({ 'title', 'count', 'meter', 'chip', 'which', 'clock', 'medal' }) do
        tracker[id]:setVisible(task ~= nil)
    end
    local bottom = 0
    widest = 0
    if task then
        local name, kills, need = free and free.monster, task.kills or 0, 0
        if free then
            need = free.need or 0
        else
            local step = (linked.steps or {})[linked.index] or {}
            name, need = step.name, step.need or 0
        end
        tracker.count:setColoredText(string.format('{%d, #dfdfdf}{ / %d, #a0a0a0}', kills, need))
        -- (a name too long for the widest card loses letters, never clips)
        for size = 18, 4, -1 do
            tracker.title:setText(shortName(name, size))
            if tracker.title:getTextSize().width + 8 + tracker.count:getTextSize().width <= CARD_MAX - 16 then
                break
            end
        end
        -- which task it is, quiet beside the difficulty: a free task holds
        -- the Linked step, and the player must see where a kill counts (the
        -- coloured "Linked N:" prefix went with the kit, 2026-12-07)
        local pays = not free and TaskTier.levelsShort(state and state.results, linked.degree or 'normal', ((linked.steps or {})[linked.index] or {}).level, false) or ''
        tracker.which:setText(free and say('Task livre', 'Free task')
            or pays ~= '' and say('Paga +%s', 'Pays +%s', pays)
            or say('Etapa %d de %d', 'Step %d of %d', linked.index or 0, #(linked.steps or {})))
        tracker.part = math.min(1, kills / math.max(1, need))
        local left = timeLeft(kind)
        tracker.clock:setText(left and clockText(math.max(0, left)) or '')
        widest = math.max(tracker.title:getTextSize().width + 8 + tracker.count:getTextSize().width,
            TaskTier.fill(tracker.chip, task.degree or 'normal') + 8 + tracker.which:getTextSize().width + 8 + tracker.clock:getTextSize().width)
        tracker.clock:setColor(left and clockColor(left, task.degree) or '#dfdfdf')
        -- (once its time runs: the first kill)
        local medal = state and state.results and task.par and runTime(kind)
        tracker.medal:setVisible(medal ~= nil)
        tracker.medal:setColor(resting(kind) and REST_COLOR or '#a0a0a0')
        bottom = 41 + (medal and 2 + fitLine(tracker.medal, medalLine(kind)) or 0)
        tracker:setTooltip((free and say('Task livre: %s', 'Free task: %s', name or '') or say('Etapa %d das Linked Tasks: %s.\nMate a contagem e ganhe experiência, gold e Hunt Points; depois vem o próximo monstro.', 'Step %d of the Linked Tasks: %s.\nKill the count for experience, gold and Hunt Points; the next monster follows.', linked.index or 0, name or ''))
            .. (resting(kind) and say('\nO tempo da medalha para na área protegida e volta quando você sair dela.', '\nThe medal\'s time stops in a protected area and goes on when you leave it.') or '')
            .. '\n' .. tr('Clique para abrir a task'))
    else
        tracker:setTooltip(nil)
    end
    -- the lines under it, made again only when their number changes
    local shown = {}
    for _, child in ipairs(tracker:getChildren()) do
        if child:getStyleName() == 'TaskTrackerNote' then
            shown[#shown + 1] = child
        end
    end
    for i = #shown, #notes + 1, -1 do
        shown[i]:destroy()
        shown[i] = nil
    end
    for i, note in ipairs(notes) do
        local label = shown[i] or g_ui.createWidget('TaskTrackerNote', tracker)
        label:addAnchor(AnchorTop, 'parent', AnchorTop)
        label:setMarginTop(bottom + (bottom > 0 and 2 or 0))
        label:setColor(note[2] or '#a0a0a0')
        bottom = label:getMarginTop() + fitLine(label, note[1])
    end
    tracker:setHeight(bottom + 16)
    tracker:setWidth(math.max(200, math.min(CARD_MAX, widest + 16)))
    tracker.meter.meterFill:setWidth(math.floor((tracker:getWidth() - 18) * (tracker.part or 0)))
    -- under the boss bar or a minigame's HUD when they would meet
    TaskTier.corner(tracker)
    -- a card over the map's top steps beside it (its size settles first)
    addEvent(TaskTier.placeCards)
end

-- a line of another module under the task (game_mythos: the contract), or
-- nil to take it away
function setTrackerLine(key, text, color)
    trackerLines[key] = text and { text, color } or nil
    updateTracker()
end

-- the window's check box of the suggestion (11_suggest.lua: per character)
function setSuggestOn(on)
    -- (the box is set from the state; before one came it is not his click)
    if not state or (not state.suggestOff) == on then
        return
    end
    send({ action = 'suggestOff', off = not on })
end

-- the task's tracker placed again under the Mythos contract's box: that box
-- may come after the task's (game_mythos calls this when it draws its own)
function refreshTracker()
    if state and updateTracker then
        updateTracker()
    end
end

-- the window's check box (hunttasks.otui)
function setTrackerOn(on)
    local was = g_settings.getBoolean('hunttask_tracker', true)
    g_settings.set('hunttask_tracker', on and true or false)
    updateTracker()
    -- the server learns it with any request (send's `tracker`)
    if was ~= (on and true or false) and g_game.isOnline() then
        send({ action = 'open' })
    end
end

-- ---------------------------------------------------------------- server messages

local handlers = {}

function handlers.state(data)
    timeOffset = (data.now or os.time()) - os.time()
    teleportReadyAt = os.time() + (tonumber(data.teleportWait) or 0)
    -- (the clock of the open task's step counts from here: daily.used)
    stateAt = g_clock.millis()
    -- the tasks' own time goes on from here once their first kill came
    for _, task in ipairs({ data.daily or false, data.trail or false }) do
        if task and tonumber(task.run) and (task.kills or 0) > 0 then
            task.runBase, task.runFrom = tonumber(task.run), stateAt
        end
    end
    state = data
    TaskSuggest.onState(data)
    if window then
        window.suggestCheck:setChecked(not data.suggestOff)
    end
    render()
    updateBadge()
    -- the stopwatch: its event while a task is timed, the tracker now
    syncClock()
    updateTracker()
end

-- a free task suggested while he hunts without one (suggest.lua)
function handlers.suggest(data)
    TaskSuggest.onOffer(data)
end

-- the Recordes window's answer (records.lua)
function handlers.records(data)
    TaskRecords.onAnswer(data)
end

-- the free task's list, asked by the picker (askChoices)
function handlers.choices(data)
    if type(data.list) ~= 'table' then
        return
    end
    choices = data.list
    forYou = type(data.forYou) == 'table' and data.forYou or nil
    choicesFor = choicesKey()
    TaskRecords.renderList()
    if window and state then
        render()
    end
end

-- the medals' time stopped (he entered a protection zone) or goes on
function handlers.rest(data)
    if not state then
        return
    end
    for _, kind in ipairs({ 'daily', 'trail' }) do
        local task, now = state[kind], data[kind]
        if task and now then
            task.rest = tonumber(now.rest) == 1 or nil
            if task.runFrom then
                task.runBase, task.runFrom = tonumber(now.run) or 0, g_clock.millis()
            end
        end
    end
    onClockTick()
    syncClock()
end

function handlers.progress(data)
    if not state then
        return
    end
    if data.daily and state.daily then
        state.daily.kills = data.daily.kills
        state.daily.need = data.daily.need
    end
    if data.trail and state.trail then
        if data.trail.index and data.trail.index ~= state.trail.index then
            -- a new step: its own time
            state.trail.runFrom, state.trail.runBase, state.trail.rest = nil, nil, nil
        end
        state.trail.index = data.trail.index or state.trail.index
        state.trail.kills = data.trail.kills or state.trail.kills
    end
    -- a task's first kill: its time starts now
    for _, task in ipairs({ state.daily or false, state.trail or false }) do
        if task and not task.runFrom and (task.kills or 0) > 0 then
            task.runBase, task.runFrom = 0, g_clock.millis()
        end
    end
    if data.daily and state.daily and (data.daily.kills or 0) >= (data.daily.need or 0) then
        state.daily.done = true
    end
    updateBadge()
    updateTracker()
    syncClock()
    if window and window:isVisible() then
        renderDaily()
        TaskBuild.render(state)
        renderTrailCurrent()
        renderTrailList()
    end
end

-- the balance passed a multiple of 50: offer the shop without opening it.
-- Off since 2026-12-06 (the owner's Phase 1, S5: Hunt Points show where they
-- are won, the result banner and the chest's; no notice per 50): a server
-- that still sends it is ignored. true brings the notice back.
local POINTS_NOTICE = false
function handlers.pointsReady(data)
    if not POINTS_NOTICE or window and window:isVisible() or not modules.game_brevespanel then
        return
    end
    modules.game_brevespanel.notify('tasks',
        tr('Você tem %d Hunt Points! Gaste na loja das tasks.', tonumber(data.points) or 0),
        tr('Abrir loja'), function()
            -- the notice stays up a while: the window may be open by now,
            -- and toggle() would close it
            if window and window:isVisible() then
                selectTab('shop')
                window:raise()
                return
            end
            currentTab = 'shop'
            toggle()
        end)
end

-- Szuszkin was asked for his shop: the window opens on it (the offers are
-- too many for his speech bubble)
function handlers.openShop(data)
    if not window then
        return
    end
    if window:isVisible() then
        selectTab('shop')
        window:raise()
        window:focus()
        return
    end
    currentTab = 'shop'
    toggle()
end

-- "Voltar à cidade" (the bar, and game_huntmark once at the portal)
function goHome()
    send({ action = 'home' })
end

function handlers.message(data)
    -- away from the portal: the character walks there and goes home
    if data.walk and modules.game_huntmark and modules.game_huntmark.walkHome() then
        data.text = say('Indo até o portal; de lá você volta para a cidade.', 'On the way to the portal; from there you go back to town.')
        data.ok = true
    end
    -- the answer to a chest that did not open (no points, a prize waiting)
    if reel.waiting then
        endChestWait()
        if window and state then
            refresh()
        end
    end
    -- (at the hunt already: the window would hide it)
    if data.went and window and window:isVisible() then
        hide()
    end
    -- (asked from the bar or a card, with the window closed: over the map)
    if not window or not window:isVisible() then
        local messages = modules.game_textmessage
        if messages and data.text and data.text ~= '' then
            messages[data.ok and 'displayStatusMessage' or 'displayFailureMessage'](data.text)
        end
        return
    end
    showMessage(data.text, data.ok)
end

-- a chest opened: the prize is with the character already, the strip shows
-- which one it was
function handlers.chestResult(data)
    endChestWait()
    if type(data.strip) ~= 'table' or type(data.prize) ~= 'table' or not data.strip[tonumber(data.stop) or 0] then
        return
    end
    local showing = window and window:isVisible() and currentTab == 'shop' and selectedOffer and selectedOffer.chest
        and selectedOffer.chest.key == data.key
    if not showing then
        -- the window moved on: say what came, with no strip (and the server
        -- gives it now)
        if PrizeReel and PrizeReel.ended then
            PrizeReel.ended(data.pid)
        end
        if window then
            showMessage(data.text, true)
        end
        return
    end
    reel.shownPoints = (reel.pointsBefore or (state and state.points) or 0) - (tonumber(selectedOffer.chest.price) or 0)
    startReel(data)
    local details = window.shopPanel.details
    details.buy:setText(tr('Pular'))
    details.buy:setEnabled(true)
end

-- a daily task or a Trail step just done: a banner at the top of the map,
-- the task's monster in its frame, gone by itself in a few seconds and
-- letting clicks through (the whole reward text was in the middle of the
-- screen, over the hunt; it now goes to the status line and the Server Log)
function handlers.done(data)
    -- (a server of round 4 follows with the TASK COMPLETA banner: taskcall.lua)
    if data.big then
        return
    end
    local notifications = modules.game_notifications
    if not notifications or not notifications.showTaskBanner then
        return
    end
    local title, second
    local points = tr('+%d Hunt Points', tonumber(data.points) or 0)
    if data.kind == 'daily' then
        title = tr('Task livre completa!')
        -- done in a step: "Task Difícil completa!" (the banner's title has
        -- room for 25 letters)
        if type(data.degree) == 'string' and data.degree ~= 'normal' then
            local inStep = tr('Task %s completa!', degreeName(data.degree))
            if #inStep <= 25 then
                title = inStep
            end
        end
        local streak = tonumber(data.streak) or 0
        second = streak > 1 and (points .. tr(' · %d dias', streak)) or points
    else
        title = data.last and tr('Linked Tasks completas!') or tr('Linked Task %d completa!', tonumber(data.step) or 0)
        second = data.milestone and (points .. tr(' · marco!')) or points
    end
    local first = tr('+%s exp', goldText(data.experience))
    if (tonumber(data.gold) or 0) > 0 then
        first = first .. tr(' · +%s ouro', goldText(data.gold))
    end
    local outfit = outfitOf(data.outfit)
    if outfit.type == 0 and outfit.auxType == 0 then
        outfit = nil
    end
    notifications.showTaskBanner(title, first .. '\n' .. second, outfit)
end

-- a timed task lost (the time ran out, an Insano death): a banner at the top
-- of the map, whether the window is open or not; the state follows
function handlers.failed(data)
    local notifications = modules.game_notifications
    if not notifications or not notifications.showTaskBanner then
        return
    end
    local title = data.kind == 'daily' and tr('Task livre perdida!') or tr('Linked Task %d perdida!', tonumber(data.step) or 0)
    local why = data.why == 'death' and tr('Você morreu') or tr('O tempo acabou')
    local second = data.kind == 'daily' and tr('%s: %d kills de %s perdidas.', why, tonumber(data.kills) or 0, data.monster or '?')
        or tr('%s: a etapa voltou a zero kills.', why)
    local outfit = outfitOf(data.outfit)
    if outfit.type == 0 and outfit.auxType == 0 then
        outfit = nil
    end
    notifications.showTaskBanner(title, second, outfit)
end

local function onTaskOpcode(protocol, opcode, data)
    if type(data) ~= 'table' then
        return
    end
    local handler = handlers[data.action] or TaskBuild.handlers[data.action]
    data = convertStrings(data)
    if handler then
        handler(data)
    end
    -- the Ranking page (game_taskranking) reads its answers and the state here
    local ranking = modules.game_taskranking
    if ranking and ranking.onTaskMessage then
        ranking.onTaskMessage(data)
    end
end

-- ---------------------------------------------------------------- public (otui)

local function updateSectionButtons()
    local visible = window and window:isVisible()
    for tab, button in pairs(sectionButtons) do
        button:setOn(visible and currentTab == tab)
    end
end

local shopInside = false -- the shop is open from its tab, not from Evoluir
function selectTab(tab)
    -- a chest's strip still sliding ends with the tab
    finishReel(true)
    -- the shop opened by its tab here keeps the strip (from Evoluir it has none)
    local inside = window:isVisible() and (currentTab ~= 'shop' or shopInside)
    shopInside = tab == 'shop' and inside
    local topBefore = window:isVisible() and { x = window:getX(), y = window:getY() }
    currentTab = tab
    window.tasksTab:setChecked(tab == 'tasks')
    window.trailTab:setChecked(tab == 'trail')
    window.shopTab:setChecked(tab == 'shop')
    window.tasksPanel:setVisible(tab == 'tasks')
    -- the pages of Caçar (Hunts, Tasks, Ranking) under the title bar; the
    -- shop is Evoluir's, with no strip (game_brevespanel: attachHub)
    local hub = modules.game_brevespanel
    if hub and hub.attachHub and hub.setHubCurrent then
        hub.attachHub(window, tab, hide)
        hub.setHubCurrent(window, tab == 'shop' and (shopInside and 'tasks' or 'taskshop') or tab)
    end
    local hubRoom = hub and hub.getHubRoom and hub.getHubRoom(window) or 0
    -- the two cards need less room than the lists of the other tabs
    -- (and the strip of the free task's relics and boss: taskboss.lua)
    -- (the Linked Tasks page: its current step over the list, as tall)
    -- (the Linked page's step has its three difficulty cards: 86 px more;
    -- the free task's relic strip and boss blocks are not on it)
    -- (the Linked page grows up to TRAIL_ROOM more where the screen has it,
    -- so its list shows a few steps, not one and a half)
    local height = (tab == 'shop' and 560 or tab == 'trail' and 588 or 482 + cardHeight - PICKER_HEIGHT + TaskBuild.extraHeight) + hubRoom
    if tab == 'trail' then
        local free = rootWidget:getHeight() - 40 - height
        height = height + math.max(0, math.min(TRAIL_ROOM, free))
    end
    window:setHeight(height)
    if topBefore then
        window:breakAnchors()
        window:setPosition({ x = topBefore.x, y = math.max(0, math.min(topBefore.y, rootWidget:getHeight() - height - 4)) })
    end
    window.trailPanel:setVisible(tab == 'trail')
    window.shopPanel:setVisible(tab == 'shop')
    window.recordsButton:setVisible(tab ~= 'shop')
    window.trackerCheck:setVisible(tab ~= 'shop')
    window.suggestCheck:setVisible(tab ~= 'shop')
    window.earned:setVisible(false)
    -- opened from one of the three panel rows: no tabs, the row says where.
    -- With no row for the Daily Task in the bar (2026-11-19) the tabs stay:
    -- they are the way to it
    local bar = modules.game_brevespanel
    local split = next(sectionButtons) ~= nil and not (bar and bar.isInside and bar.isInside('tasks'))
    window.tasksTab:setVisible(not split)
    window.trailTab:setVisible(not split)
    window.shopTab:setVisible(not split)
    window.sectionIntro:setVisible(split)
    window:setText(tr(split and SECTIONS[tab].title or tab == 'shop' and SECTIONS.shop.title or 'Tasks'))
    if not messageEvent then
        idleMessage()
    end
    if split then
        window.sectionIntro:setText(tr(SECTIONS[tab].intro))
    end
    updateSectionButtons()
    if state then
        if tab == 'shop' then
            renderShop()
        elseif tab == 'trail' then
            scheduleEvent(scrollToCurrent, 50)
        end
    end
end

function show()
    if not window then
        return
    end
    window:show()
    window:raise()
    window:focus()
    if toolbarButton then
        toolbarButton:setOn(true)
    end
    updateSectionButtons()
    startTick()
end

function hide()
    closeRerollBox()
    -- (a chest's strip still sliding ends: its prize is given now)
    finishReel(true)
    endChestWait()
    if not window then
        return
    end
    window:hide()
    if toolbarButton then
        toolbarButton:setOn(false)
    end
    updateSectionButtons()
end

function toggle()
    if not window then
        return
    end
    if window:isVisible() then
        hide()
        return
    end
    show()
    selectTab(currentTab)
    send({ action = 'open' })
end

-- open the window on one section, or close it when that section is showing
function openSection(tab)
    if not window then
        return
    end
    if window:isVisible() then
        if currentTab == tab then
            hide()
        else
            selectTab(tab)
            window:raise()
            window:focus()
        end
        return
    end
    currentTab = tab
    toggle()
end

-- open the window on one section, never closing it (the Hoje list's buttons, game_mythos)
function showSection(tab)
    if window and window:isVisible() and currentTab == tab then
        window:raise()
        window:focus()
    else
        openSection(tab)
    end
end

-- ---------------------------------------------------------------- lifecycle

local function onGameStart()
    if not next(sectionButtons) and modules.game_brevespanel then
        for tab, row in pairs(SECTION_ROWS) do
            sectionButtons[tab] = modules.game_brevespanel.addFeature(row, function()
                -- (the row of the tasks opens on the one that runs)
                openSection(tab == 'tasks' and runningTask('trail') and 'trail' or tab)
            end)
        end
        if not next(sectionButtons) then
            sectionButtons = {}
        end
        modules.game_brevespanel.addFeature('home', goHome)
        modules.game_brevespanel.addFeature('outfit', function() g_game.requestOutfit() end)
        updateBadge()
    end
    -- ask for the tasks once, quietly, so the panel row can show them
    scheduleEvent(function()
        if g_game.isOnline() and not state then
            send({ action = 'open' })
        end
    end, 3000)
    if not next(sectionButtons) and not toolbarButton and modules.game_mainpanel then
        toolbarButton = modules.game_mainpanel.addToggleButton('huntTasksButton', tr('Tasks (Linked Tasks, task livre e loja)'),
            '/game_hunttasks/images/button', toggle, false, 22)
    end
end

local function onGameEnd()
    hide()
    state = nil
    -- the next character's level and day are its own
    choices, choicesFor, pickerDrawn, choicesAskedAt = nil, nil, nil, 0
    TaskBuild.reset()
    TaskSuggest.reset()
    forYou = nil
    pickedDegree, pointsDrawn, trailPicked, trailShown = nil, nil, nil, nil
    warned = {}
    syncClock()
    destroyTracker()
    reel.result, reel.data, reel.shownPoints, selectedOffer = nil, nil, nil, nil
    updateBadge()
    trailBuilt = false
    if window then
        window.trailPanel.list:destroyChildren()
    end
end

function init()
    g_ui.importStyle('tasktier')
    window = g_ui.displayUI('hunttasks')
    window:hide()
    window:setText(tr('Tasks'))
    window.footer:setText('')
    window.trackerCheck:setChecked(trackerOn())
    TaskBuild.init(window, send)
    TaskRecords.init(send)
    window.tasksTab:setText(say('Task livre', 'Free task'))
    window.shopTab:setText(say('Hunt Points', 'Hunt Points'))
    window.trackerCheck:setText(say('Mostrar no mapa', 'Show on the map'))
    window.closeButton:setText(say('Fechar', 'Close'))
    window.suggestCheck:setText(say('Sugerir task', 'Suggest a task'))
    window.suggestCheck:setTooltip(say('Sugerir task ao caçar', 'Suggest a task while hunting'))
    window.recordsButton:setText(say('Recordes', 'Records'))
    TaskSuggest.init(send)
    local search = window.trailPanel.search
    search:mergeStyle({ placeholder = say('Buscar monstro', 'Search monster') })
    search.onTextChange = function(_, text)
        trailSearch = text:lower():trim()
        if state and state.trail then
            renderTrailList()
        end
    end

    ProtocolGame.registerExtendedJSONOpcode(TASK_OPCODE, onTaskOpcode)
    connect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
    if g_game.isOnline() then
        onGameStart()
    end
end

function terminate()
    disconnect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
    ProtocolGame.unregisterExtendedJSONOpcode(TASK_OPCODE)
    if tickEvent then
        removeEvent(tickEvent)
        tickEvent = nil
    end
    if messageEvent then
        removeEvent(messageEvent)
        messageEvent = nil
    end
    if barTeleportEvent then
        removeEvent(barTeleportEvent)
        barTeleportEvent = nil
    end
    stopClock()
    destroyTracker()
    closeRerollBox()
    TaskBuild.terminate()
    TaskRecords.terminate()
    TaskSuggest.terminate()
    reel.rolling, reel.waiting = false, false
    stopReelEvents()
    if toolbarButton then
        toolbarButton:destroy()
        toolbarButton = nil
    end
    for _, button in pairs(sectionButtons) do
        button:destroy()
    end
    sectionButtons = {}
    if window then
        window:destroy()
        window = nil
    end
end
