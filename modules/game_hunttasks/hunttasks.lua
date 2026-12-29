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
local WINDOW_HEIGHT = 556 -- px, under the strip of the pages
local SECTION_ROWS = { tasks = 'tasks', trail = 'trail', shop = 'taskshop' }
local SECTIONS = {
    tasks = { title = 'Task livre', intro = 'Você escolhe o monstro e a dificuldade' },
    trail = { title = 'Linked Tasks', intro = 'Todas as etapas, da mais fraca à mais forte' },
    shop = { title = 'Loja de Hunt Points', intro = 'Hunt Points vêm das tasks, dos bosses no Difícil ou Insano e da War Room' },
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

-- the level shown for a task's monster: the Hunts window's, the same in every
-- window (a server of before sends only the task's own)
local function levelOf(entry)
    return entry.shown or entry.level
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

-- which monsters count for a task of several: "Valem: A, B e C". The server
-- lists them in Portuguese, its " e " and " e mais 8" too
local function countedText(variants)
    if type(variants) ~= 'string' or variants == '' then
        return ''
    end
    if say('pt', 'en') == 'en' then
        local list, more = variants:gsub(' e mais (%d+)$', ' and %1 more')
        variants = more > 0 and list or variants:gsub(' e ([^,]+)$', ' and %1')
    end
    return say('Valem: ', 'These count: ') .. variants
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
    -- (one line: a long answer keeps its first sentence, without the asides)
    text = text or ''
    window.message:setText(text)
    if window.message:getTextSize().width > window.message:getWidth() then
        window.message:setText((text:gsub(' %b()', ''):gsub('%. .*$', '.')))
        window.message:setTooltip(text)
    else
        window.message:setTooltip('')
    end
    window.message:setPhantom(false)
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

-- what a task pays, an icon and a number each: two lines, the running card
-- has its buttons beside them
local function rewardFacts(xp, experience, points, charms, gold)
    local lv = xp and xp.levels and xp.levels.bronze
    return {
        (lv or experience) and { 'exp', lv and TaskTier.levelsBetween(lv, xp.levels.ouro) .. (xp.cut and ' (' .. cutShare() .. '%)' or '') or '+' .. goldText(experience), tip = xp and expTooltip(xp) or tr('+%s de experiência', formatNumber(experience)) },
        { 'points', '+' .. (points or 0) .. ' Hunt Points', tip = say('Os Hunt Points compram na aba Hunt Points.', 'Hunt Points buy things in the Hunt Points tab.') },
    }, {
        (gold or 0) > 0 and { 'gold', '+' .. goldText(gold) .. ' gold', tip = tr('+%s de gold (no banco)', formatNumber(gold)) },
        (charms or 0) > 0 and { 'charms', '+' .. charms .. ' charm points', tip = tr('+%d charm points', charms) .. '\n' .. say('Liberam charms no Bestiário.', 'They unlock charms in the Bestiary.') },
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
local PICKER_HEIGHT, RUN_HEIGHT = 382, 190
local cardHeight = PICKER_HEIGHT
local function setCardHeight(height)
    if cardHeight == height or not window then
        return
    end
    cardHeight = height
    window.tasksPanel.dailyCard:setHeight(height)
    fitHeight()
end

-- One height for every page, with a task or without one: the tabs and the
-- buttons never move under the mouse. Only what the free task's strip and
-- its bosses ask past the chooser's room makes it taller.
local function pageHeight()
    local hub = modules.game_brevespanel
    return WINDOW_HEIGHT + math.max(0, cardHeight - PICKER_HEIGHT + TaskBuild.extraHeight)
        + (hub and hub.getHubRoom and hub.getHubRoom(window) or 0)
end

function fitHeight()
    if window then
        resizeFromTop(pageHeight())
    end
end

-- "Ir para a hunt": the server's hunt teleport (hunt_tasks/05_teleport.lua),
-- free with a cooldown, out of a fight only. The button shows the time left.
local teleportReadyAt = 0

local function updateTeleportButton(button, which, available)
    -- the task that waits: one click and it is the one that counts
    if state and state.canSwitch and taskPaused(which) then
        local blocked = which == 'daily' and state.freeBlocked
        button:setVisible(true)
        button:setEnabled(not blocked)
        button:setText(which == 'trail' and say('Usar a Linked Task', 'Use the Linked Task') or say('Usar esta task', 'Use this task'))
        button:setTooltip(blocked and say('A Linked Task com relógio não pode esperar.', 'A Linked Task with a clock cannot wait.')
            or say('A outra fica guardada, com as kills.', 'The other one waits, with its kills.'))
        button.onClick = function()
            switchTask(which)
        end
        return
    end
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
local function showSpecies(panel, counted)
    panel:destroyChildren()
    for _, monster in ipairs(type(counted) == 'table' and counted or {}) do
        local cell = g_ui.createWidget('TaskSpeciesCell', panel)
        cell.creature:setOutfit(outfitOf(monster.outfit))
        cell:setTooltip(monster.name or '')
    end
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
local forYou -- the server's monsters killed most in the last hour: first in the list
local choicesAskedAt = 0
local choicesFor -- the free tasks done when the list came: the first of a day pays more
local pickerDrawn -- what the rows on screen were drawn from
local PICKER_ROWS = 100
local CHOICES_WAIT = 4000 -- ms without the list before saying so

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
local pointsDrawn -- the step the rows' Hunt Points were written for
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

-- "Selo level 2: +2% de dano contra ele." (the monster's seal of a step)
local function sealText(key)
    local level = DEGREE_SEALS[key]
    if not level then
        return nil
    end
    if level >= SEAL_LOOT_LEVEL then
        return tr('Selo level %d: +%d%% de dano contra ele e +%d%% do loot.', level, level, level)
    end
    return tr('Selo level %d: +%d%% de dano contra ele.', level, level)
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
        lines[#lines + 1] = tr('Dá o selo level %d do monstro: +%d%% de dano contra ele, para sempre', level, level)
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
-- time left where the player looks: its card (TaskRunHero), the tracker over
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
        return daily and not daily.done and not daily.paused and daily or nil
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

-- whether a task waits for the other one (the server's switchTask)
function taskPaused(kind)
    if kind == 'trail' then
        return trailPaused()
    end
    local daily = state and state.daily
    return daily and not daily.done and daily.paused or nil
end

-- the seconds left of a timed task; nil for one with no clock
local function timeLeft(kind)
    local task = runningTask(kind)
    if not task or not task.limit then
        return nil
    end
    -- (it starts at the first counted kill, the server's `waits`: whole and
    -- still until then; clockFrom is when a progress message told of that kill)
    if task.waits then
        return task.limit - (task.used or 0)
    end
    return task.limit - (task.used or 0) - (g_clock.millis() - (task.clockFrom or stateAt)) / 1000
end

-- whether a timed task's clock waits for the first kill
local function clockWaits(kind)
    local task = runningTask(kind)
    return task ~= nil and task.limit ~= nil and task.waits ~= nil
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

-- A card's difficulty, its clock when timed (large, in the time's colour) and
-- a line of small print: his time and the medal it can still reach, or what
-- keeps the task from counting.
local function renderClock(hero, kind)
    local paused = taskPaused(kind)
    local task = paused and (kind == 'trail' and state.trail or state.daily) or runningTask(kind)
    hero.chip:setVisible(task ~= nil)
    hero.clock:setText('')
    hero.medal:setText('')
    if not task then
        return
    end
    local key = task.degree or 'normal'
    TaskTier.fill(hero.chip, key)
    -- (the Linked page's difficulties are beside it, the step's own lit)
    hero.chip:setVisible(kind == 'daily' or task.limit ~= nil)
    if paused then
        -- (a timed one's clock stands still)
        hero.clock:setText(task.limit and clockText(math.max(0, task.limit - (task.used or 0))) or '')
        hero.clock:setColor('#909090')
        hero.medal:setText(state.canSwitch and say('Em espera, com as kills guardadas.', 'Waiting, its kills kept.')
            or say('Em pausa até a task livre acabar.', 'On hold until the free task ends.'))
        hero.medal:setColor(RISKY)
        return
    end
    local left = timeLeft(kind)
    if left then
        hero.clock:setText(clockText(math.max(0, left)))
        hero.clock:setColor(clockColor(left, key))
        if left <= 0 then
            hero.medal:setText(tr('Tempo esgotado: a task foi perdida.'))
            hero.medal:setColor(LOCKED)
            return
        end
        if clockWaits(kind) then
            hero.medal:setText(say('Começa no primeiro monstro morto.', 'Starts at the first kill.'))
            hero.medal:setColor(READY)
            return
        end
    end
    if not task.par or not state.results then
        return
    end
    local time = runTime(kind)
    local medal, limit, color = nextMedal(kind)
    hero.medal:setColor(resting(kind) and REST_COLOR or color or '#909090')
    if resting(kind) then
        hero.medal:setText(say('Tempo %s, em pausa na cidade.', 'Time %s, on hold in the city.', clockText(time)))
    elseif not time then
        hero.medal:setText(say('%s em até %s.', '%s within %s.', medal, clockText(limit)))
    elseif medal then
        hero.medal:setText(say('Tempo %s, %s até %s.', 'Time %s, %s by %s.', clockText(time), medal, clockText(limit)))
    else
        hero.medal:setText(say('Tempo %s, Medalha de Bronze.', 'Time %s, Bronze medal.', clockText(time)))
    end
end

local updateTracker -- (below)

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

local function onClockTick()
    if window and window:isVisible() then
        local run = window.tasksPanel.dailyCard.run
        if run:isVisible() then
            renderClock(run.hero, 'daily')
        end
        if not trailShown then
            renderClock(window.trailPanel.current.hero, 'trail')
        end
    end
    updateTracker()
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

-- What a difficulty's boss pays in boxes (the server's TaskBoxesConfig.boss.
-- perDegree: one box, two, three of which one a level higher)
local DEGREE_BOXES = {
    normal = { '1 caixa', '1 box' },
    heroic = { '2 caixas', '2 boxes' },
    mythic = { '3 caixas, uma de level maior', '3 boxes, one a level higher' },
}

-- "1 a 2 levels": the experience a difficulty pays, Bronze to Ouro, in
-- levels of the character on a monster of `level` (tasktier.lua, as the
-- server's 10_results.lua: its taper past level 400 included)
local function levelsText(key, level, cut, unmarked, pay)
    return TaskTier.levelsText(state and state.results, key, level, cut, unmarked, pay)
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

-- One difficulty (TaskDegreeRow), the same for the free task and a Linked
-- step: its skulls and name, what changes in one line ("em 45 min, sem
-- morrer" under it), and what it pays. The whole rule is its tooltip. `info`:
-- { seconds, points, level, cut, pay, suggested }.
local function fillDegreeRow(row, degree, info)
    local key = degree.key
    TaskTier.fill(row.chip, key)
    if degree.open == false then
        row.rule:setText(say('Abre no level %d', 'Opens at level %d', degree.minLevel or 0))
        row.rule:setColor('#909090')
        Facts.fill(row.pays, {})
        Facts.fill(row.points, {})
        return
    end
    local rule = ''
    if degree.time then
        rule = info.seconds and say('em %s', 'in %s', limitText(info.seconds)) or say('com prazo', 'timed')
    end
    if degree.noDeath then
        rule = rule .. say('\nsem morrer', '\nno death')
    end
    row.rule:setText(rule)
    row.rule:setColor('#c0c0c0')
    local levels = levelsText(key, info.level, info.cut, true, info.pay)
    -- (two lines at the right, each with its word: the icons alone said
    -- nothing to who had never seen them)
    Facts.fill(row.pays, {
        levels ~= '' and { 'exp', levels, color = READY },
    }, { right = true, phantom = true })
    Facts.fill(row.points, {
        { 'points', (info.points and '+' .. info.points or timesText(degree.points)) .. ' Hunt Points', color = '#ffffff' },
    }, { right = true, phantom = true })
    local boxes = DEGREE_BOXES[key]
    row:setTooltip(degreeTooltip(degree) .. (boxes and '\n' .. say('O boss da task paga %s.', 'The task\'s boss pays %s.', say(boxes[1], boxes[2])) or '')
        .. (levels ~= '' and '\n' .. say('Experiência, de Bronze a Ouro: ', 'Experience, Bronze to Gold: ') .. levelsText(key, info.level, info.cut, false, info.pay) or '')
        .. (info.suggested == key and '\n' .. say('Sugerido para o seu level.', 'Suggested for your level.') or ''))
end

-- The difficulties in `panel`, a row each, `picked` lit. `infoOf(degree)`:
-- what fillDegreeRow needs; `onPick(key)`: another one clicked.
local function renderDegreeRows(panel, picked, infoOf, onPick)
    local list = degreeList() or {}
    while panel:getChildCount() > #list do
        panel:getLastChild():destroy()
    end
    for index, degree in ipairs(list) do
        local row = panel:getChildByIndex(index) or g_ui.createWidget('TaskDegreeRow', panel)
        fillDegreeRow(row, degree, infoOf(degree))
        row:setEnabled(degree.open ~= false)
        row:setChecked(degree.key == picked)
        row.onClick = function()
            if degree.key ~= picked then
                onPick(degree.key)
            end
        end
    end
end

-- the top of a card: the monster large, its name, its level and what to kill
local function fillHero(hero, name, outfit, level, rooms, need, guard)
    hero.creature:setOutfit(outfitOf(outfit))
    fitText(hero.name, name or '')
    -- (a stronger monster of the hunt gives the level: its name, as in Hunts)
    hero.level:setText(say('Level %d', 'Level %d', level or 0) .. (guard and ' (' .. guard .. ')' or ''))
    hero.level:setColor(readiness(level))
    hero.level:setPhantom(false)
    hero.level:setTooltip((guard and tr('Level %d because of %s, who lives in this hunt.', level or 0, guard) .. '\n' or '') .. levelAndRooms(level, rooms))
    hero.kills:setText(need and say('Mate %s', 'Kill %s', formatNumber(need)) or '')
end

-- the Hunt Points of the rows on screen, in the chosen step
local rowsLevel -- his level when the rows were coloured
local function myLevel()
    local player = g_game.getLocalPlayer()
    return player and player:getLevel() or 0
end

local function renderRowPoints(list)
    pointsDrawn = pickedDegree
    rowsLevel = myLevel()
    for _, row in ipairs(list:getChildren()) do
        row.points:setText('+' .. choicePoints(row.choice))
        row.level:setColor(readiness(levelOf(row.choice)))
    end
end

local renderPickerInfo
renderPickerInfo = function(picker)
    local choice = choiceOf(pickedName)
    local daily = state.daily
    local changing = daily and not daily.done
    local trail = state.trail
    picker.hero:setVisible(choice ~= nil)
    picker.degrees:setVisible(choice ~= nil)
    picker.start:setVisible(choice ~= nil)
    picker.warn:setText('')
    if not choice then
        return
    end
    -- the difficulty: the one picked while it is open to him, else the first
    if not pickedDegree then
        pickedDegree = changing and daily.degree or 'normal'
    end
    local picked = degreeOf(pickedDegree)
    if degreeList() and (not picked or picked.open == false) then
        pickedDegree = degreeList()[1].key
    end
    fillHero(picker.hero, choice.label, choice.outfit, levelOf(choice), nil, choice.need, choice.guard)
    Facts.fill(picker.hero.pays, {
        (choice.gold or 0) > 0 and { 'gold', '+' .. goldText(choice.gold) .. ' gold', tip = tr('+%s de gold (no banco)', formatNumber(choice.gold)) },
        (choice.charms or 0) > 0 and { 'charms', '+' .. choice.charms .. ' charm points', tip = tr('+%d charm points', choice.charms) },
    }, { gap = 16 })
    -- which monsters count, for a task of several
    picker.hero.counts:setText(countedText(choice.variants))
    local suggested = suggestedDegree(levelOf(choice))
    renderDegreeRows(picker.degrees, pickedDegree, function(degree)
        local by = type(choice.pointsBy) == 'table' and choice.pointsBy or nil
        return {
            seconds = degreeSeconds(choice, degree),
            points = tonumber(by and by[degree.key]) or choice.points or 0,
            level = choice.level, cut = state.dailyCut, suggested = suggested,
        }
    end, function(key)
        pickedDegree = key
        renderRowPoints(picker.list)
        renderPickerInfo(picker)
    end)

    local same = isOpenTask(choice)
    picker.start:setText(same and say('Task atual', 'Current task') or changing and say('Trocar', 'Change') or say('Começar', 'Start'))
    picker.start:setEnabled(not same and not state.freeBlocked)
    -- one line, the thing that matters most
    local past = state.extraShare ~= nil and (state.dailyCount or 0) >= (state.dailyLimit or 3)
    if state.freeBlocked then
        -- one task at a time: a Linked step with a clock runs (the server's)
        picker.warn:setText(say('A Linked Task %d tem relógio: termine-a primeiro.', 'Linked Task %d has a clock: finish it first.', trail and trail.index or 0))
        picker.warn:setColor(RISKY)
    elseif past then
        picker.warn:setText(say('A partir da %dª do dia: %s.', 'From number %d of the day on: %s.', (state.dailyLimit or 3) + 1, extraShareText()))
        picker.warn:setColor(RISKY)
    elseif not changing and trail and not trail.finished then
        picker.warn:setText(say('A Linked Task %d fica em pausa.', 'Linked Task %d is put on hold.', trail.index or 0))
        picker.warn:setColor('#909090')
    end
end

-- takes the monster and the difficulty picked; what he gives up or risks is
-- asked before
local function startPicked()
    local choice, daily = choiceOf(pickedName), state.daily
    -- (a double click on the row of the task he is on comes here too; none
    -- beside a timed Linked step: the line over the button says why)
    if not choice or isOpenTask(choice) or state.freeBlocked then
        return
    end
    local changing = daily and not daily.done
    local degree = pickedDegree
    local entry = degreeOf(degree or 'normal')
    local seconds = entry and degreeSeconds(choice, entry)
    local lines = {}
    if changing and (daily.kills or 0) > 0 then
        lines[#lines + 1] = daily.key == choice.name and tr('Trocar a dificuldade apaga as %d kills desta task.', daily.kills)
            or tr('Trocar o monstro apaga as %d kills desta task.', daily.kills)
    end
    if seconds then
        lines[#lines + 1] = say('%s: mate %d %s em até %s%s.', '%s: kill %d %s within %s%s.', TaskTier.name(entry.key), choice.need, choice.many or choice.label, limitText(seconds), entry.noDeath and say(', sem morrer', ', without dying') or '')
        lines[#lines + 1] = say('O relógio começa no primeiro monstro morto e corre enquanto você está online. Cada saída do jogo conta no máximo 1 minuto, e as 2 primeiras são livres.', 'The clock starts at the first kill and runs while you are online. Each time you leave the game counts for 1 minute at most, and the first 2 are free.')
        lines[#lines + 1] = riskText(entry)
    end
    if #lines == 0 then
        chooseTask(choice.name, degree)
        return
    end
    closeRerollBox()
    local question = table.concat(lines, '\n') .. '\n\n' .. say('Continuar?', 'Go on?')
    rerollBox = displayGeneralBox(changing and tr('Trocar task') or tr('Task %s', entry and TaskTier.name(entry.key) or ''), question, {
        { text = say('Sim', 'Yes'), callback = function()
            closeRerollBox()
            chooseTask(choice.name, degree)
        end },
        { text = say('Não', 'No'), callback = closeRerollBox },
    }, closeRerollBox, closeRerollBox)
end

local function pickRow(picker, row)
    pickedName = row.choice.name
    row.name:setColor('#ffffff')
    renderPickerInfo(picker)
end

local function renderPicker(card, daily)
    askChoices()
    -- a hundred rows with their creatures: when the window shows (show()), not
    -- in the middle of the game a few seconds after entering
    if not window:isVisible() then
        return
    end
    local picker = card.picker
    card.run:setVisible(false)
    picker:setVisible(true)
    local changing = daily ~= nil and not daily.done
    picker.cancel:setVisible(changing)
    picker.cancel:setText(say('Voltar', 'Back'))
    picker.cancel.onClick = function()
        pickerOpen = false
        modules.game_hunttasks.refresh()
    end
    picker.start.onClick = startPicked

    local all = choiceList()
    local list = picker.list
    local query = picker.search:getText():lower()
    -- the rows are built again only when what they show changed: a state
    -- comes often, and 100 rows with their creatures are not built for each
    local drawn = { all, query, changing and daily.key or false }
    if pickerDrawn and pickerDrawn[1] == drawn[1] and pickerDrawn[2] == drawn[2] and pickerDrawn[3] == drawn[3]
        and list:getChildCount() > 0 then
        if pointsDrawn ~= pickedDegree or rowsLevel ~= myLevel() then
            renderRowPoints(list)
        end
        renderPickerInfo(picker)
        return
    end
    pickerDrawn = drawn
    pointsDrawn = pickedDegree
    rowsLevel = myLevel()
    list:destroyChildren()
    -- the monsters he killed most in the last hour come first, then the
    -- server's order: his level's
    local shown, first = {}, {}
    if query == '' then
        for _, entry in ipairs(forYou or {}) do
            local choice = choiceOf(entry.name)
            if choice and not first[choice.name] then
                first[choice.name] = true
                shown[#shown + 1] = choice
            end
        end
    end
    -- the monster of the task being changed stays in the list where the
    -- server has steps: the same monster in another step is a change too
    local steps = degreeList() ~= nil
    for _, choice in ipairs(all or {}) do
        local current = changing and not steps and daily.key == choice.name
        if not current and not first[choice.name] and (query == '' or ((choice.many or choice.label) .. ' ' .. (choice.variants or '')):lower():find(query, 1, true) or choice.name:lower():find(query, 1, true)) then
            shown[#shown + 1] = choice
        end
    end
    local pickedRow
    for index = 1, math.min(PICKER_ROWS, #shown) do
        local choice = shown[index]
        local row = g_ui.createWidget(index % 2 == 0 and 'TaskChoiceEven' or 'TaskChoice', list)
        row.choice = choice
        row.creature:setOutfit(outfitOf(choice.outfit))
        row.name:setText(choice.label)
        row.level:setText(say('Level %d', 'Level %d', levelOf(choice) or 0))
        row.level:setColor(readiness(levelOf(choice)))
        row.points:setText('+' .. choicePoints(choice))
        row.onFocusChange = function(widget, focused)
            widget.name:setColor(focused and '#ffffff' or '#c0c0c0')
            if focused then
                pickRow(picker, widget)
            end
        end
        row.onDoubleClick = function()
            pickRow(picker, row)
            startPicked()
            return true
        end
        if choice.name == pickedName then
            pickedRow = row
        end
    end
    -- one is always picked: the task's own, else the first of the list (a
    -- monster the picker opened on waits for a list still on its way)
    if all or not revealPicked then
        local row = pickedRow or list:getFirstChild()
        pickedName = row and row.choice.name or nil
        if row then
            row.name:setColor('#ffffff')
            list:focusChild(row, KeyboardFocusReason)
        end
        if pickedRow and revealPicked then
            -- (once the rows are laid out, as scrollToCurrent)
            scheduleEvent(function()
                if not pickedRow:isDestroyed() then
                    list:ensureChildVisible(pickedRow)
                end
            end, 50)
        end
    end
    if all then
        revealPicked = false
    end
    picker.empty:setVisible(#shown == 0)
    if not all then
        -- still on its way, or a server that does not answer
        local waited = g_clock.millis() - choicesAskedAt
        picker.empty:setText(waited >= CHOICES_WAIT and tr('O servidor não mandou a lista. Feche a janela e abra de novo.') or tr('Carregando os monstros...'))
    else
        picker.empty:setText(#all == 0 and tr('Nenhum monstro com teleporte agora.') or tr('Nenhum monstro com esse nome.'))
    end
    renderPickerInfo(picker)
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

-- leaves the free task, its kills lost: asked before
local function dropDaily()
    local daily = state and state.daily
    if not daily or daily.done then
        return
    end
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

-- from one task to the other: the one left waits with its kills. A free task
-- with a clock cannot wait: it is given up, asked before
function switchTask(to)
    local daily = state and state.daily
    local function go()
        closeRerollBox()
        send(to == 'trail' and daily and daily.limit and { action = 'drop' } or { action = 'switch', to = to })
        if window and window:isVisible() then
            selectTab(to == 'trail' and 'trail' or 'tasks')
        end
    end
    if to ~= 'trail' or not daily or not daily.limit then
        go()
        return
    end
    closeRerollBox()
    rerollBox = displayGeneralBox(say('Usar a Linked Task', 'Use the Linked Task'),
        say('Task com relógio não espera: as %d kills de %s são perdidas. Continuar?', 'A task with a clock cannot wait: the %d kills of %s are lost. Go on?', daily.kills or 0, daily.monster), {
            { text = say('Sim', 'Yes'), callback = go },
            { text = say('Não', 'No'), callback = closeRerollBox },
        }, go, closeRerollBox)
end

local function openPicker()
    local daily = state and state.daily
    pickerOpen = true
    -- (where the server has steps the picker opens on this task's monster
    -- and step: another step of it is one click away)
    pickedName = degreeList() and daily and daily.key or nil
    revealPicked = pickedName ~= nil
    pickedDegree = nil
    pickerDrawn = nil
    modules.game_hunttasks.refresh()
end

local function renderDaily()
    local card = window.tasksPanel.dailyCard
    local daily = state.daily
    local limit = state.dailyLimit or 3
    card.title:setText(dailyTitle())
    if state.extraShare ~= nil then
        card.title:setTooltip(tr('Você escolhe o monstro e a dificuldade. As %d primeiras tasks livres do dia pagam inteiro; as seguintes, %s.\nPaga menos que uma Linked Task.', limit, extraShareText()))
    else
        card.title:setTooltip(tr('Você escolhe o monstro, até %d tasks livres por dia. Paga menos que uma Linked Task.', limit))
    end

    -- nothing running, or the player asked to change: the list to pick from
    if not daily or daily.done or pickerOpen then
        setCardHeight(PICKER_HEIGHT)
        renderPicker(card, daily)
        return
    end

    -- the task that runs: the way to its hunt first, then how far it is
    card.picker:setVisible(false)
    setCardHeight(RUN_HEIGHT)
    local run = card.run
    local hero = run.hero
    run:setVisible(true)
    -- (the next picker opens on its default step)
    pickedDegree = nil
    fillHero(hero, daily.monster, daily.outfit, levelOf(daily), daily.rooms, nil, daily.guard)
    hero.name:setPhantom(false)
    hero.name:setTooltip(countedText(daily.variants) ~= '' and countedText(daily.variants)
        or tr('Conta para todos que ajudarem na kill e para a party.'))
    -- past the day's full ones: said beside the level
    hero.kills:setText(daily.extra and say('paga menos', 'pays less') or '')
    hero.kills:setColor(RISKY)
    hero.kills:setPhantom(not daily.extra)
    hero.kills:setTooltip(daily.extra and tr('Task além das do dia: %s.', extraShareText()) or '')
    local xp = type(daily.xp) == 'table' and daily.xp or nil
    local first, second = rewardFacts(xp, daily.experience or state.dailyExp, daily.points, daily.charms, daily.gold)
    Facts.fill(hero.pays, first, { gap = 16 })
    Facts.fill(hero.more, second, { gap = 16 })
    renderClock(hero, 'daily')
    local step = degreeOf(daily.degree)
    hero.chip:setPhantom(step == nil)
    hero.chip:setTooltip(step and degreeTooltip(step) or '')
    setBar(run.bar, daily.kills, daily.need)
    showSpecies(run.species, daily.counted)
    updateTeleportButton(run.go, 'daily', state.teleportDaily)
    run.drop:setVisible(state.canDrop and true or false)
    run.drop:setText(say('Desistir', 'Give up'))
    run.drop:setTooltip(say('Larga esta task: as kills dela são perdidas e a Linked Task volta.', 'Drops this task: its kills are lost and the Linked Task goes on.'))
    run.drop.onClick = dropDaily
    -- (with a Linked step to go to, the way there takes this button's place)
    local trail = state.trail
    if state.canSwitch and not daily.paused and trail and not trail.finished then
        run.drop:setText(say('Usar a Linked', 'Use the Linked'))
        run.drop:setTooltip(daily.limit and say('Troca para a Linked Task. Esta tem relógio: as kills dela são perdidas.', 'Changes to the Linked Task. This one has a clock: its kills are lost.')
            or say('Troca para a Linked Task. Esta fica guardada, com as kills.', 'Changes to the Linked Task. This one waits, with its kills.'))
        run.drop.onClick = function()
            switchTask('trail')
        end
    end
    run.change:setText(say('Trocar', 'Change'))
    run.change:setTooltip(degreeList() and tr('Escolher outro monstro ou outra dificuldade. As kills desta task recomeçam do zero.')
        or tr('Escolher outro monstro. As kills desta task recomeçam do zero.'))
    run.change.onClick = openPicker
end

-- The Linked Tasks page: how far along the chain he is, the steps around the
-- one shown, and that step as the free task's card, with its difficulties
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
        lines[#lines + 1] = say('O relógio começa no primeiro monstro morto e corre enquanto você está online. Cada saída do jogo conta no máximo 1 minuto, e as 2 primeiras são livres.', 'The clock starts at the first kill and runs while you are online. Each time you leave the game counts for 1 minute at most, and the first 2 are free.')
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

-- the current step's difficulties at its own teleport (traildoor.lua), or nil
-- when there is nothing to pick: all done, or a kill already made
function trailOffer()
    local trail = state and state.trail
    local step = trail and not trail.finished and (trail.steps or {})[trail.index]
    if not step or (trail.kills or 0) > 0 then
        return nil
    end
    local offer = { title = string.format('Linked Task %d: %s', trail.index, step.name or '?'), tiers = {} }
    if trail.paused then
        offer.text = say('Em pausa: as kills contam quando a task livre terminar.', 'On hold: kills count once the free task ends.')
        return offer
    end
    local current = degreeOf(trail.degree) and trail.degree or 'normal'
    for _, key in ipairs(TaskTier.KEYS) do
        local degree = degreeOf(key)
        if degree then
            offer.tiers[#offer.tiers + 1] = {
                key = key,
                current = key == current,
                open = degree.open ~= false,
                tip = degree.open == false and say('Abre no level %d', 'Opens at level %d', degree.minLevel or 0) or nil,
            }
        end
    end
    local degree = degreeOf(current)
    local seconds = trailSeconds(trail, degree)
    local need = step.need or 0
    local asks = say('%d kills, no seu tempo.', '%d kills, take your time.', need)
    if seconds and degree.noDeath then
        asks = say('%d kills em até %s, sem morrer. Falhou, volta a zero.', '%d kills within %s, no dying. Fail and it restarts.', need, limitText(seconds))
    elseif seconds then
        asks = say('%d kills em até %s. Passou do tempo, volta a zero.', '%d kills within %s. Out of time, it restarts.', need, limitText(seconds))
    end
    local levels = TaskTier.levelsText(state.results, current, step.level, type(trail.xp) == 'table' and trail.xp.cut ~= nil, false, step.pay)
    offer.text = asks .. '\n' .. string.format('+%d Hunt Points', trailPoints(step, current)) .. (levels ~= '' and say(' e ', ' and ') .. levels or '')
    return offer
end

-- game_tplabels: the player stands before the portal of his Linked step, or not
function atOwnStep(near)
    TrailDoor.near(near)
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

local CHAIN = 9 -- the steps the chain shows
local chainFrom -- its first one; nil: around the step shown
local trailListOpen = false -- "Ver todas": the list in the chain's place

-- the step's one button: the hunt, or, with another difficulty shown, the
-- change to it (what that costs is asked before)
local function renderTrailButton()
    local card = window.trailPanel.current
    local trail = state.trail
    if trail.finished or shownStep() ~= trail.index then
        -- another step shown: the way back to his
        card.go:setVisible(false)
        card.retake:setVisible(not trail.finished)
        card.retake:setEnabled(true)
        card.retake:setTooltip('')
        card.retake:setText(say('Voltar para a etapa %d', 'Back to step %d', trail.index or 1))
        card.retake.onClick = function()
            trailShown, trailPicked, chainFrom = nil, nil, nil
            modules.game_hunttasks.refresh()
        end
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
            text = say('Com %d kills você escolhe 1 de 3 relíquias', 'At %d kills you pick 1 of 3 relics', math.ceil(need * slot / 3))
        end
        mark:setTooltip(text)
        mark:setVisible(need > 0)
    end
    local open = linked and linked.offer
    card.relicPick:setVisible(open ~= nil)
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

-- the steps around the one shown, clicked to see each
local function renderChain(trail)
    local panel = window.trailPanel
    local steps = trail.steps or {}
    local done = trail.finished and #steps or trail.index - 1
    panel.where:setText(trail.finished and say('Todas feitas!', 'All done!')
        or say('Etapa %d de %d', 'Step %d of %d', trail.index or 1, #steps))
    setBar(panel.whole, done, #steps, '#9b7bff')
    panel.whole.value:setText('')
    if trailListOpen then
        return
    end
    local shown = shownStep()
    local last = math.max(1, #steps - CHAIN + 1)
    local from = math.max(1, math.min(last, chainFrom or shown - math.floor(CHAIN / 2)))
    local nodes = panel.chain.nodes
    while nodes:getChildCount() < math.min(CHAIN, #steps) do
        g_ui.createWidget('TrailNode', nodes)
    end
    for at, node in ipairs(nodes:getChildren()) do
        local index = from + at - 1
        local step = steps[index] or {}
        local current = index == trail.index and not trail.finished
        if node.step ~= index then
            node.step = index
            node.creature:setOutfit(outfitOf(step.outfit))
        end
        node.link:setVisible(at > 1)
        node.link:setBackgroundColor(index <= done + 1 and '#60f860' or '#272727')
        node.creature:setOpacity(index <= done + 1 and 1 or 0.4)
        node.star:setVisible(step.milestone and true or false)
        node.frame:setVisible(index == shown)
        node.number:setText(tostring(index))
        node.number:setColor(index <= done and '#60f860' or current and '#ffffff' or '#909090')
        node.cell:setBackgroundColor(current and '#585858' or '#363636')
        node:setTooltip(string.format('%d. %s', index, step.name or '')
            .. (index <= done and say(' (feita)', ' (done)') or current and say(' (agora)', ' (now)') or '')
            .. (step.milestone and '\n' .. say('Marco: bônus de Hunt Points', 'Milestone: bonus Hunt Points') or ''))
        node.onClick = function()
            -- (the chain stays where it is under the mouse)
            chainFrom = from
            trailShown = index ~= trail.index and index or nil
            trailPicked = nil
            modules.game_hunttasks.refresh()
        end
    end
    local function page(by)
        chainFrom = math.max(1, math.min(last, from + by))
        renderChain(state.trail)
    end
    panel.chain.before:setEnabled(from > 1)
    panel.chain.before.onClick = function() page(-(CHAIN - 1)) end
    panel.chain.after:setEnabled(from < last)
    panel.chain.after.onClick = function() page(CHAIN - 1) end
end

local function renderTrailCurrent()
    local card = window.trailPanel.current
    local trail = state.trail
    renderChain(trail)
    local index = shownStep()
    local step = (trail.steps or {})[index] or {}
    local current = index == trail.index and not trail.finished
    local hero = card.hero
    fillHero(hero, step.name, step.outfit, levelOf(step), step.rooms, step.need, step.guard)
    hero.name:setPhantom(false)
    hero.name:setTooltip('')
    -- which monsters count, under its time and medal (the step he is on)
    hero.counts:setText(countedText(step.variants))
    hero.counts:setMarginTop(current and 48 or 9)
    -- what every difficulty of it pays alike
    local wide = Facts.fill(hero.pays, {
        (step.gold or 0) > 0 and { 'gold', '+' .. goldText(step.gold) .. ' gold', tip = tr('+%s de gold (no banco)', formatNumber(step.gold)) },
        (step.charms or 0) > 0 and { 'charms', '+' .. step.charms .. ' charm points', tip = tr('+%d charm points', step.charms) },
        step.milestone and { 'star', '', tip = tr('Etapa de marco: +%d Hunt Points de bônus.', trail.milestonePoints or 0) },
    }, { gap = 14 })
    card.items:setMarginLeft(126 + wide + (wide > 0 and 14 or 0))
    card.items:destroyChildren()
    addRewardItem(card.items, step.bag, step.bagName or '')
    if step.exercise then
        addRewardItem(card.items, trail.exerciseItem, tr('Recompensa de marco: exercise weapon da sua vocação (500 cargas, na Store inbox)'))
    end
    -- its difficulties: a click shows one, the button under them takes it
    local cut = current and type(trail.xp) == 'table' and trail.xp.cut ~= nil
    local suggested = suggestedDegree(levelOf(step))
    renderDegreeRows(card.degrees, current and shownDegree() or nil, function(degree)
        return {
            seconds = current and trailSeconds(trail, degree) or nil,
            points = trailPoints(step, degree.key),
            level = step.level, cut = cut, pay = step.pay, suggested = suggested,
        }
    end, function(key)
        -- (only the step he is on is taken in another one)
        if current then
            trailPicked = key
            modules.game_hunttasks.refresh()
        end
    end)
    renderTrailButton()
    -- the kills, the clock and the relics are the current step's
    card.bar:setVisible(current)
    card.note:setVisible(not current)
    if not current then
        card.mark1:setVisible(false)
        card.mark2:setVisible(false)
        card.relicPick:setVisible(false)
        for _, id in ipairs({ 'chip', 'clock', 'medal' }) do
            hero[id]:setVisible(false)
        end
        local done = trail.finished or index < trail.index
        card.note:setText(done and say('Feita!', 'Done!') or index == trail.index + 1 and say('A próxima da fila.', 'The next in line.')
            or say('Faltam %d etapas até ela.', '%d steps to go before it.', index - trail.index))
        card.note:setColor(done and READY or '#909090')
        return
    end
    hero.clock:setVisible(true)
    hero.medal:setVisible(true)
    setBar(card.bar, trail.kills, step.need, '#9b7bff')
    renderClock(hero, 'trail')
    renderTrailRelics(card, step)
end

-- the bonus of a free task a day, days in a row
local function renderStreak()
    local label = window.tasksPanel.streakTitle
    local streak, max, bonus = state.streak or 0, state.streakMax or 5, state.streakBonus or 1
    local done = (state.dailyCount or 0) > 0
    local day = done and math.max(1, streak) or streak + 1
    local points = math.min(max, day) * bonus
    local pays = '+' .. points .. (points == 1 and ' Hunt Point' or ' Hunt Points')
    if done then
        label:setText(say('Bônus de hoje ganho: %s (%dº dia seguido)', 'Today\'s bonus earned: %s (day %d in a row)', pays, day))
    elseif day > 1 then
        label:setText(say('Primeira task do dia: %s (%dº dia seguido)', 'First task of the day: %s (day %d in a row)', pays, day))
    else
        label:setText(say('Primeira task do dia: %s', 'First task of the day: %s', pays))
    end
    label:setPhantom(false)
    label:setTooltip(tr('A primeira task livre de cada dia dá +%d Hunt Point por dia seguido (até +%d).', bonus, bonus * max))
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
    if not trailListOpen then
        return
    end
    local bonusText = (trail.milestoneShare or 0) > 0 and tr('+%d%% dos pontos da etapa', trail.milestoneShare) or tr('+%d', trail.milestonePoints or 0)
    panel.where:setPhantom(false)
    panel.where:setTooltip(tr('Cada etapa: experiência em levels (pelo level da etapa, a dificuldade e a medalha) e pontos que crescem com as kills; a cada %d etapas, %s de bônus. As Linked Tasks inteiras valem %s pontos.',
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
            row.name:setTooltip(countedText(step.variants))
            row.onClick = function()
                trailShown = i ~= state.trail.index and i or nil
                trailPicked, chainFrom = nil, nil
                addEvent(function()
                    if window and state and state.trail then
                        showTrailList(false)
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
            local tone = readiness(levelOf(steps[i]))
            if row.tone ~= tone then
                row.tone = tone
                Facts.fill(row.facts, {
                    { 'level', levelOf(steps[i]) or 0, color = tone },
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

-- the whole chain as a list with a search, or the chain and its step
function showTrailList(open)
    trailListOpen = open
    local panel = window.trailPanel
    for _, id in ipairs({ 'search', 'list', 'scroll' }) do
        panel[id]:setVisible(open)
    end
    panel.chain:setVisible(not open)
    panel.current:setVisible(not open)
    TaskBuild.showTrailBlocks()
    panel.all:setText(open and say('Voltar', 'Back') or say('Ver todas', 'See all'))
    if state and state.trail then
        renderTrailCurrent()
        renderTrailList()
        if open then
            scheduleEvent(scrollToCurrent, 50)
        end
    end
end

-- ---------------------------------------------------------------- shop tab

-- name, amount and description of each offer of the server's shop (by key);
-- the server's own label is the fallback. Shown through tr(), like every
-- text of this window ("%" written "%%")
local OFFER_INFO = {
    pocao = { name = 'Poção de XP', lines = { '+50%% de experiência por 1 hora.', 'O mesmo do XP Boost da Loja, mas começa quando você beber.', 'Vai para a Store inbox.' } },
    arma = { name = 'Arma do Aprendiz', lines = { 'Uma arma aleatória para o level 45.', 'Já vem Communis ou Rarus.', 'Escolha o tipo da arma na lista acima.' } },
    equipamento = { name = 'Equipamento do Aprendiz', lines = { 'Capacete, armadura, calça, bota ou escudo aleatório de level baixo.', 'Já vem Communis ou Rarus.' } },
    armalendaria = { name = 'Arma do Aprendiz Legendarius', lines = { 'Uma arma aleatória, que pede no máximo level 80.', 'Já vem Legendarius, o segundo grau mais alto.', 'Escolha o tipo da arma na lista acima.' } },
    equiplendario = { name = 'Equipamento do Aprendiz Legendarius', lines = { 'Capacete, armadura, calça, bota ou escudo aleatório de level baixo.', 'Já vem Legendarius, o segundo grau mais alto.' } },
    exercise500 = { name = 'Arma de treino', count = '500x', lines = { '500 cargas de treino.', 'Escolha o tipo na lista acima.', 'Vai para a Store inbox.' } },
    exercise = { name = 'Arma de treino Lasting', count = '14.400x', lines = { '14.400 cargas de treino.', 'Escolha o tipo na lista acima.', 'Vai para a Store inbox.' } },
    pergaminho = { name = 'Pergaminho de Raridade', lines = { 'Transforma um item normal em item raro.', 'Chances: Communis 40%%, Rarus 32%%, Praeclarus 18%%, Legendarius 10%%.', 'Num item que já é raro, sorteia tudo de novo: pode vir melhor ou pior.' } },
    ascensao = { name = 'Pergaminho de Ascensão', lines = { 'Sobe um grau de um item que já é raro, até Legendarius. Não funciona em item normal.', 'O item ganha um bônus novo e mantém os que já tem.' } },
    desire = { name = 'Bag You Desire', lines = { 'Abre um item da Soul War: arma, armadura, calça, bota ou o Soulbastion.' } },
    -- the level and the cap are the server's HuntTaskConfig.coinsOffer
    coins = { name = '25 Mythos Coins', lines = { 'Coins para gastar na Store.', 'A partir do level 100.', 'Até 250 coins por semana por conta.' } },
    pouch = { name = 'Loot Pouch', lines = { 'Uma bolsa sem fim para o loot: o que está nela não pesa nada.', 'Vai para a Store inbox.' } },
    rarityxp50 = { name = '50 Rarity XP', lines = { 'Para girar a Roleta e trocar os bônus de um item raro.', 'Também cai de monstros raros e baús.' } },
    rarityxp = { name = '500 Rarity XP', lines = { 'Para girar a Roleta e trocar os bônus de um item raro.', 'Também cai de monstros raros e baús.' } },
    wildcards = { name = '5 cartas de presa', lines = { 'Para rerrolar e travar as suas presas na janela de Presas.' } },
    blessings = { name = 'Blessings', lines = { 'Todas as 7 blessings regulares que você ainda não tem (não inclui a Twist of Fate).', 'Fora de luta.' } },
    templo = { name = 'Temple Teleport', lines = { 'Leva você de volta ao templo na hora.', 'Fora de luta.' } },
    conversor = { name = 'Magic Gold Converter', lines = { 'Troca as moedas sozinho: 100 gold viram 1 platinum e assim por diante.', 'Vai para a Store inbox.' } },
    charmslot = { name = 'Charm Expansion', lines = { 'Permanente: charms em até 25 criaturas ao mesmo tempo, em vez de 6.', 'Tirar um charm fica 25%% mais barato.' } },
    preyslot = { name = 'Slot de Prey', lines = { 'Permanente: libera o terceiro slot de Prey.' } },
    montaria = { name = 'Montaria', lines = { 'Qualquer montaria que você ainda não tem.', 'Escolha na lista acima; a montaria já sai liberada.' } },
    -- 2026-11-30
    duplex = { name = 'Wealth Duplex', lines = { 'Um sorteio de loot a mais em cada monstro, por 1 hora.', 'O jogo deixa usar uma a cada 24 horas.', 'Vai para a Store inbox.' } },
    bestiario = { name = 'Bestiary Betterment', lines = { 'Cada kill conta em dobro no Bestiário, por 1 hora.', 'O jogo deixa usar uma a cada 24 horas.', 'Vai para a Store inbox.' } },
    charms = { name = '50 Charm Points', lines = { 'Para liberar charms no Bestiário.', 'As tasks também pagam charm points.' } },
    -- the key of the cases (server: scripts/lib/coin_chests.lua)
    chavemythos = { name = 'Chave Mythos', lines = { 'Abre qualquer uma das caixas que caem dos monstros.', 'Use a caixa com a chave na mochila ou na Store inbox.', 'Vai para a Store inbox e não pode ser trocada.' } },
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
    rarityxp = '/images/mythos/currency/rarity_xp64',
    rarityxp50 = '/images/mythos/currency/rarity_xp64',
}

local function setOfferImage(box, offer, mountLook)
    if offer.key == 'montaria' and not (mountLook and mountLook > 0) then
        mountLook = FALLBACK_MOUNT_LOOK
    end
    box.item:setVisible(false)
    box.icon:setVisible(false)
    box.creature:setVisible(false)
    if offer.key == 'montaria' and mountLook and mountLook > 0 then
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
    -- (short of points the button says how many are missing, as in the Store)
    details.buy:setText(not affordable and say('Faltam %s', '%s short', formatNumber(total - (state.points or 0)))
        or quantity > 1 and tr('Comprar %dx', quantity) or tr('Comprar'))
    return affordable
end

-- ---------------------------------------------------------------- chests

-- The shop's chests are bought and opened on the Baús page of the Mythos
-- window (game_mythos, renderChests), beside the ones he earned: the shop
-- has one row that leads there. The prices, the points and the messages are
-- this module's (opcode 122), so the page asks through here.
local chestAnswer, chestAnswerEvent

local function endChestAsk()
    local answer = chestAnswer
    chestAnswer = nil
    if chestAnswerEvent then
        removeEvent(chestAnswerEvent)
        chestAnswerEvent = nil
    end
    return answer
end

---Buys and opens the shop's chest `key` (madeira, prata, ouro). `answer` gets
---the server's "chestResult", or nil and the reason. False: nothing was asked.
function buyChest(key, answer)
    if chestAnswer or not state then
        return false
    end
    chestAnswer = answer
    chestAnswerEvent = scheduleEvent(endChestAsk, 6000)
    send({ action = 'chest', key = key })
    return true
end

---A prize a full backpack left waiting (state.chestPending): takes it.
function takeChestPrize()
    send({ action = 'chestTake' })
end

local function openChests()
    local mythos = modules.game_mythos
    if mythos and mythos.openTarget then
        hide()
        mythos.openTarget('chests')
    end
end

local function showOfferDetails(offer)
    selectedOffer = offer
    local details = window.shopPanel.details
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
    local keepKey = selectedOffer and selectedOffer.key
    buildingShop = true
    panel.listBox.list:destroyChildren()
    -- after a purchase the same offer stays chosen
    local focusRow, focusOffer
    -- cheapest first (a stable sort: equal prices keep the server's order)
    local offers = {}
    local cheapest
    for _, chest in ipairs(state.chests or {}) do
        cheapest = math.min(cheapest or chest.price, chest.price)
    end
    if cheapest then
        local row = g_ui.createWidget('ShopChests', panel.listBox.list)
        row.name:setText(say('Baús', 'Chests'))
        row.from:setText(say('a partir de', 'from'))
        row.price:setText(formatNumber(cheapest))
        row.onClick = openChests
    end
    for i, offer in ipairs(state.shop or {}) do
        offers[#offers + 1] = { offer = offer, index = i }
    end
    table.sort(offers, function(a, b)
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
        row.count:setText(info.count or '')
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
    window.points:setText(formatNumber(state.points or 0))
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
        if state.daily and not state.daily.done then
            updateTeleportButton(window.tasksPanel.dailyCard.run.go, 'daily', state.teleportDaily)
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

-- "Ir" on the Tasks row of the Menu Mythos: the same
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
    local text = left > 0 and string.format('%d:%02d', math.floor(left / 60), left % 60) or say('Ir', 'Go')
    local tooltip = tr('Leva você direto para a hunt deste monstro, de graça. Só fora de combate (em área protegida ou sem battle), a cada 5 segundos.')
    local daily = state and state.daily
    local dailyOn = state and state.teleportDaily and daily and daily.monster and not daily.done
    local trail = state and state.trail
    local trailOn = state and state.teleportTrail and trail and not trail.finished
    -- on a bar short of room
    local short = text
    panel.setFeatureAction('tasks', dailyOn and text or nil, tooltip, function() send({ action = 'teleport', which = 'daily' }) end, left <= 0, short, 'portal11')
    panel.setFeatureAction('trail', trailOn and text or nil, tooltip, function() send({ action = 'teleport', which = 'trail' }) end, left <= 0, short, 'portal11')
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
        monster = step and (step.record or step.name)
    else
        local daily = state and state.daily
        monster = daily and daily.key
    end
    askChoices()
    -- the records are a view of the Ranking page now (Phase 3)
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
    local trailColor = trailPaused() and '#909090' or '#b7a2ff'
    if not split then
        -- one row for everything: the daily task, else the trail step
        if dailyText then
            panel.setFeatureLabel('tasks', dailyText, '#e0c060', dailyShort)
        else
            panel.setFeatureLabel('tasks', trailText, '#7fb2ff', trailShort)
        end
        return
    end
    panel.setFeatureLabel('tasks', dailyText, taskPaused('daily') and '#909090' or '#e0c060', dailyShort)
    panel.setFeatureLabel('trail', trailText, trailColor, trailShort)
    updateBarTeleports()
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
local CARD_MAX, widest = 254, 0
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
        notes[#notes + 1] = { tr('Linked %d: %s %d/%d', held.index or 0, shortName(step.name, 14), held.kills or 0, step.need or 0) .. say(' (em espera)', ' (waiting)'), '#808080' }
    end
    if trackerOn() and taskPaused('daily') then
        local daily = state.daily
        notes[#notes + 1] = { say('Livre: %s %d/%d (em espera)', 'Free: %s %d/%d (waiting)', shortName(daily.monster, 14), daily.kills or 0, daily.need or 0), '#808080' }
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
        -- (one task at a time: with a free one there is no `linked`)
        local at = linked and (linked.steps or {})[linked.index] or {}
        local pays = not free and TaskTier.levelsShort(state and state.results, linked.degree or 'normal', at.level, false, at.pay) or ''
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
            .. (resting(kind) and say('\nO tempo da medalha para na cidade e em área protegida, e volta quando você sair.', '\nThe medal\'s time stops in town and in a protected area, and goes on when you leave.') or '')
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
    TrailDoor.refresh()
    render()
    updateBadge()
    -- the stopwatch: its event while a task is timed, the tracker now
    syncClock()
    updateTracker()
    -- (the points and the chests' prices, on the Baús page)
    local mythos = modules.game_mythos
    if mythos and mythos.onShopState then
        mythos.onShopState()
    end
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
        if task and task.waits and (task.kills or 0) > 0 then
            task.waits, task.clockFrom = nil, g_clock.millis()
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
local homeAskedAt = 0 -- its answer goes to the middle of the map (below)

function goHome()
    homeAskedAt = g_clock.millis()
    send({ action = 'home' })
end

function handlers.message(data)
    -- away from the portal: the character walks there and goes home
    if data.walk and modules.game_huntmark and modules.game_huntmark.walkHome() then
        data.text = say('Indo até o portal; de lá você volta para a cidade.', 'On the way to the portal; from there you go back to town.')
        data.ok = true
    end
    -- the answer to a chest that did not open (no points, a prize waiting)
    local chest = endChestAsk()
    if chest then
        chest(nil, data.text)
        return
    end
    -- (at the hunt already: the window would hide it)
    if data.went and window and window:isVisible() then
        hide()
    end
    -- "Back to town" that takes him nowhere: in the middle of the map, for
    -- the small line at its foot went unseen (report 50: "nada acontece")
    if data.ok == false and g_clock.millis() - homeAskedAt < 5000 and data.text and modules.game_textmessage then
        homeAskedAt = 0
        modules.game_textmessage.displayGameMessage(data.text)
        return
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

-- a chest bought on the Baús page: its strip runs there
function handlers.chestResult(data)
    local chest = endChestAsk()
    if chest then
        chest(data)
    elseif PrizeReel and PrizeReel.ended then
        PrizeReel.ended(data.pid)
    end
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
        first = first .. tr(' · +%s gold', goldText(data.gold))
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

function selectTab(tab)
    local hub = modules.game_brevespanel
    local function stripRoom()
        return hub and hub.getHubRoom and hub.getHubRoom(window) or 0
    end
    local topBefore = window:isVisible() and { x = window:getX(), y = window:getY(), strip = stripRoom() }
    currentTab = tab
    window.tasksTab:setChecked(tab == 'tasks')
    window.trailTab:setChecked(tab == 'trail')
    window.shopTab:setChecked(tab == 'shop')
    window.tasksPanel:setVisible(tab == 'tasks')
    -- the tabs Hunts, Tasks and Ranking under the title bar
    -- (game_brevespanel: attachHub); the shop is one of the Tasks' tabs, and
    -- looks the same from both
    if hub and hub.attachHub and hub.setHubCurrent then
        hub.attachHub(window, tab, hide)
        hub.setHubCurrent(window, tab == 'shop' and 'tasks' or tab)
    end
    local hubRoom = stripRoom()
    local height = pageHeight()
    window:setHeight(height)
    if topBefore then
        window:breakAnchors()
        -- (without the strip the title comes down: the tabs stay under the mouse)
        window:setPosition({ x = topBefore.x, y = math.max(0, math.min(topBefore.y + topBefore.strip - hubRoom, rootWidget:getHeight() - height - 4)) })
    end
    window.trailPanel:setVisible(tab == 'trail')
    window.shopPanel:setVisible(tab == 'shop')
    window.moreButton:setVisible(tab ~= 'shop')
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
    window.tabHint:setText(split and '' or tab == 'tasks' and say('Você escolhe o monstro, todo dia.', 'You pick the monster, every day.')
        or tab == 'trail' and say('Em ordem, uma vez cada. Paga mais gold.', 'In order, once each. Pays more gold.') or '')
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
            chainFrom = nil
            showTrailList(false)
        end
    end
end

-- the best times, the tasks over the map: a menu, so the
-- page keeps to the task
function showMore()
    local menu = g_ui.createWidget('PopupMenu')
    menu:addOption(say('Recordes', 'Records'), function() openRecords() end)
    menu:addSeparator()
    menu:addCheckBox(say('Mostrar a task no mapa', 'Show the task on the map'), trackerOn(), function(_, on) setTrackerOn(on) end)
    -- over the button, once it knows its own height
    local button = window.moreButton
    menu:display({ x = button:getX(), y = button:getY() - menu:getHeight() })
    addEvent(function()
        if not menu:isDestroyed() then
            menu:setY(button:getY() - menu:getHeight())
        end
    end)
end

function show()
    if not window then
        return
    end
    -- (the tip of what was clicked to open it stayed behind the window)
    g_tooltip.hide()
    window:show()
    window:raise()
    window:focus()
    if toolbarButton then
        toolbarButton:setOn(true)
    end
    updateSectionButtons()
    if state then
        renderDaily() -- (left undone while it was closed: renderPicker)
    end
    startTick()
end

function hide()
    closeRerollBox()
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

-- a level up with the window open: the colours of the levels follow it, once
-- on the next frame
local levelEvent
local function onLevelChange()
    if levelEvent or not window or not window:isVisible() then
        return
    end
    levelEvent = scheduleEvent(function()
        levelEvent = nil
        if window and window:isVisible() then
            refresh()
        end
    end, 1)
end

local function onGameEnd()
    hide()
    state = nil
    -- the next character's level and day are its own
    choices, choicesFor, pickerDrawn, choicesAskedAt = nil, nil, nil, 0
    TaskBuild.reset()
    TaskSuggest.reset()
    TrailDoor.reset()
    forYou = nil
    pickedDegree, pointsDrawn, trailPicked, trailShown, chainFrom, pickedName = nil, nil, nil, nil, nil, nil
    warned = {}
    syncClock()
    destroyTracker()
    endChestAsk()
    selectedOffer = nil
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
    TaskBuild.init(window, send)
    TaskRecords.init(send)
    window.tasksTab:setText(say('Task livre', 'Free task'))
    window.shopTab:setText(say('Hunt Points', 'Hunt Points'))
    window.closeButton:setText(say('Fechar', 'Close'))
    window.moreButton:setText(say('Mais', 'More'))
    window.tasksPanel.dailyCard.picker.search:mergeStyle({ placeholder = say('Buscar monstro', 'Search monster') })
    window.trailPanel.all:setText(say('Ver todas', 'See all'))
    window.trailPanel.all.onClick = function() showTrailList(not trailListOpen) end
    TaskSuggest.init(send)
    TrailDoor.init(trailOffer, function(key) send({ action = 'trailDegree', degree = key }) end)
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
    connect(LocalPlayer, { onLevelChange = onLevelChange })
    if g_game.isOnline() then
        onGameStart()
    end
end

function terminate()
    disconnect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
    disconnect(LocalPlayer, { onLevelChange = onLevelChange })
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
    TrailDoor.terminate()
    endChestAsk()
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
