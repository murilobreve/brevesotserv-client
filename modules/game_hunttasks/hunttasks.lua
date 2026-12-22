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
    shop = { title = 'Loja de Hunt Points', intro = 'Baús e itens' },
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
    return mine >= level * 0.75 and RISKY or LOCKED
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

-- "Recompensa: +2,2 níveis ou mais pela medalha, +Yk de ouro, +Z Hunt
-- Points e +W charm points." (a server without charm or gold rewards sends
-- none). `experience`: the text of expText (a number: a server of before)
local function rewardText(experience, pointsText, charms, gold)
    local parts = { type(experience) == 'string' and experience or tr('+%s de experiência', formatNumber(experience)) }
    if gold and gold > 0 then
        parts[#parts + 1] = TaskCall.say('+%s de ouro', '+%s gold', goldText(gold))
    end
    parts[#parts + 1] = pointsText
    if charms and charms > 0 then
        parts[#parts + 1] = tr('+%d charm points', charms)
    end
    local last = table.remove(parts)
    return TaskCall.say('Recompensa: ', 'Reward: ') .. table.concat(parts, ', ') .. TaskCall.say(' e ', ' and ') .. last .. '.'
end

-- the share of the experience past the day's full tasks, in percent
local function cutShare()
    return math.floor((tonumber(state and state.results and state.results.cut) or 0.25) * 100 + 0.5)
end

-- A task's experience as the server will pay it (its `xp`: 10_results.lua
-- R.preview, by medal): "+2,2 níveis ou mais pela medalha", with "(25%,
-- além das do dia)" past the day's full tasks. `levels`: Bronze's, in his
-- own levels. nil without them (a server of before).
local function expText(levels, cut)
    if not levels then
        return nil
    end
    local text = TaskCall.say('%s ou mais pela medalha', '%s or more by medal', TaskTier.levelsWord(levels))
    if cut then
        text = text .. TaskCall.say(' (%d%%, além das do dia)', ' (%d%%, past the day\'s full tasks)', cutShare())
    end
    return text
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
            window.message:setText('')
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
        button:setText(tr('Ir para a hunt'))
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
        lines[#lines + 1] = tr('%s: mate a contagem, sem tempo.', TaskTier.name(degree.key))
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
local function trailPaused()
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
    return (task.runBase or 0) + (g_clock.millis() - task.runFrom) / 1000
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
            return tr('Se o tempo zerar ou você morrer, a etapa volta a zero kills.')
        end
        return tr('Se o tempo zerar, a etapa volta a zero kills.')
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
        box.note:setText(frozen and say('Relógio parado: termine a task livre.', 'Clock stopped: finish the free task.')
            or say('Em pausa: termine a task livre.', 'On hold: finish the free task.'))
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
        box.time:setText(time and clockText(time) or tr('Sem relógio'))
        box.time:setColor('#c0c0c0')
        local medal, limit, color = nextMedal(kind)
        if time and medal then
            box.note:setText(say('%s até %s', '%s by %s', medal, clockText(limit)))
            box.note:setColor(color)
        elseif time then
            box.note:setText(say('Medalha de Bronze ao terminar. Sem relógio, sem risco.', 'Bronze medal when done. No clock, no risk.'))
            box.note:setColor('#909090')
        else
            box.note:setText(say('O tempo conta da primeira kill.', 'The time counts from the first kill.'))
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
        if kind == 'trail' then
            box.note:setText(degree and degree.noDeath and tr('Zerou ou morreu: etapa volta a 0.') or tr('Se zerar, a etapa volta a 0.'))
        else
            box.note:setText(riskText(degree, kind))
        end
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
        card.medal:setColor(color or '#c0c0c0')
    else
        local gold = task.par * (tonumber(state.results.gold) or 0.5)
        local silver = task.par * (tonumber(state.results.silver) or 0.75)
        card.medal:setText(say('Medalhas: Ouro até %s  \183  Prata até %s  \183  Bronze ao terminar',
            'Medals: Gold by %s  \183  Silver by %s  \183  Bronze when done', clockText(gold), clockText(silver)))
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
        renderClock(window.trailPanel.current.clock, 'trail')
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
local function askChoices()
    local count = state and state.dailyCount or 0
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
local DEGREE_BOXES_SHORT = {
    normal = { '1 caixa', '1 box' },
    heroic = { '2 caixas', '2 boxes' },
    mythic = { '3 caixas (1 maior)', '3 boxes (1 higher)' },
}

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

-- One difficulty card (the chooser's and the Linked page's): its skulls and
-- name, the "Sugerido" tag, then the same three lines on every card: what it
-- asks (the kills and the clock), what it pays (Hunt Points and the boss's
-- boxes, and the experience in levels), what it risks. `info`: { need,
-- seconds, points, suggested, kind ('daily'|'trail'), wide }.
local function fillDegreeCard(button, key, info)
    local degree = degreeOf(key)
    if not degree then
        return
    end
    TaskTier.fill(button.chip, key)
    button.tag:setText(info.suggested == key and say('Sugerido', 'Suggested') or '')
    if degree.open == false then
        button.ask:setText(say('Abre no level %d', 'Opens at level %d', degree.minLevel or 0))
        button.pay:setText('')
        button.levels:setText('')
        button.risk:setText('')
        return
    end
    local clock
    if info.seconds then
        clock = say('%s no relógio', '%s on the clock', limitText(info.seconds))
    elseif degree.time then
        clock = say('com relógio', 'with a clock')
    else
        clock = say('sem relógio', 'no clock')
    end
    button.ask:setText(info.need and (tostring(info.need) .. ' kills, ' .. clock) or clock)
    local points = info.points and string.format('+%d Hunt Points', info.points) or ('Hunt Points ' .. timesText(degree.points))
    local short = DEGREE_BOXES_SHORT[key]
    local boxes = short and say(short[1], short[2]) or ''
    -- (two lines on the chooser's narrow card, one on the Linked page's)
    button.pay:setText(points .. (boxes ~= '' and ((info.wide and ', ' or '\n') .. boxes) or ''))
    -- (the chooser's narrow card: its header says the day's share)
    button.levels:setText(levelsText(key, info.level, info.cut, not info.wide))
    local risk
    if degree.time and degree.noDeath then
        risk = info.kind == 'trail' and say('relógio ou morte: etapa a zero', 'clock or death: step back to zero') or say('relógio ou morte: perde a task', 'clock or death: task lost')
    elseif degree.time then
        risk = info.kind == 'trail' and say('estourou o relógio: etapa a zero', 'clock runs out: step back to zero') or say('estourou o relógio: perde a task', 'clock runs out: task lost')
    else
        risk = say('sem risco', 'no risk')
    end
    button.risk:setText(risk)
    button.risk:setColor(degree.time and '#f7a55f' or '#909090')
    -- the rest (the seal, the whole rule, the boxes in full) in its tooltip
    local full = DEGREE_BOXES[key]
    button:setTooltip(degreeTooltip(degree) .. '\n' .. (full and say('O chefe da task paga %s.', 'The task\'s boss pays %s.', say(full[1], full[2])) or ''))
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
    picker.start:setText(changing and tr('Trocar para esta') or tr('Começar task %s', degreeName(key)))
    if state.freeBlocked then
        -- one task at a time: a Linked step with a clock runs (the server's)
        picker.start:setText(say('Termine a etapa com relógio', 'Finish the timed step'))
    end
    if not choice then
        picker.sideTitle:setText(tr('Escolha um monstro na lista'))
        picker.start:setEnabled(false)
        fitLines(picker.info, tr('Depois, a dificuldade: Normal não tem relógio; Difícil e Insano têm relógio e pagam mais Hunt Points.'))
        picker.warn:setText(state.freeBlocked and say('Termine a etapa com relógio primeiro: uma task de cada vez, e a Linked Task %d tem relógio, não pode esperar.', 'Finish the timed step first: one task at a time, and Linked Task %d has a clock, it cannot wait.', state.trail and state.trail.index or 0) or '')
        return
    end
    picker.sideTitle:setText(tr('%s: escolha a dificuldade', choice.label))
    local same = isOpenTask(choice)
    picker.start:setEnabled(not same and not state.freeBlocked)
    local seconds = degreeSeconds(choice, degree)
    local task
    if seconds then
        task = tr('Mate %d %s em até %s%s.', choice.need, choice.many or choice.label, limitText(seconds), degree.noDeath and tr(', sem morrer') or '')
    elseif degree and degree.noDeath then
        task = tr('Mate %d %s sem morrer.', choice.need, choice.many or choice.label)
    else
        task = tr('Mate %d %s, sem relógio.', choice.need, choice.many or choice.label)
    end
    -- (the experience of the difficulty picked, at Bronze: the server's)
    local lv = type(choice.lvBy) == 'table' and tonumber(choice.lvBy[key]) or nil
    local xpNow = type(choice.xpBy) == 'table' and tonumber(choice.xpBy[key]) or nil
    local text = task .. ' '
        .. rewardText(expText(lv, state.dailyCut) or choice.experience, string.format('+%d Hunt Points', choicePoints(choice)), choice.charms, choice.gold)
    picker.info:setTooltip(xpNow and TaskCall.say('Na Bronze: +%s de experiência; Prata e Ouro pagam mais (o card: %s).', 'At Bronze: +%s experience; Silver and Gold pay more (the card: %s).',
        formatNumber(xpNow), TaskTier.levelsText(state.results, key, choice.level, state.dailyCut)) or '')
    picker.info:setPhantom(xpNow == nil)
    if same then
        text = text .. ' ' .. tr('É a task que você tem: escolha outro monstro ou outra dificuldade.')
    end
    fitLines(picker.info, text)
    local warn = seconds and (riskText(degree) .. ' ' .. tr('O relógio corre só com você online.')) or ''
    local trail = state.trail
    if state.freeBlocked then
        warn = say('Termine a etapa com relógio primeiro: uma task de cada vez, e a Linked Task %d tem relógio, não pode esperar.', 'Finish the timed step first: one task at a time, and Linked Task %d has a clock, it cannot wait.', trail and trail.index or 0)
    elseif not changing and trail and not trail.finished then
        warn = say('Uma task de cada vez: a Linked Task %d fica em pausa até esta terminar.', 'One task at a time: Linked Task %d waits until this one ends.', trail.index or 0) .. (warn ~= '' and (' ' .. warn) or '')
    end
    picker.warn:setText(warn)
end

-- the Hunt Points of the rows on screen, in the chosen step
local function renderRowPoints(list)
    pointsDrawn = pickedDegree
    for _, row in ipairs(list:getChildren()) do
        if row.choice then
            row.points:setText(string.format('+%d Hunt Points', choicePoints(row.choice)))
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
                button:setTooltip(tr('Abre no level %d', degree.minLevel or 0))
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
            lines[#lines + 1] = tr('%s: mate %d %s em até %s%s.', TaskTier.name(entry.key), choice.need, choice.many or choice.label, limitText(seconds), entry.noDeath and tr(', sem morrer') or '')
            lines[#lines + 1] = tr('O relógio corre enquanto você está online.')
            lines[#lines + 1] = riskText(entry)
        end
        if #lines > 0 then
            closeRerollBox()
            local question = table.concat(lines, '\n') .. '\n\n' .. tr('Continuar?')
            rerollBox = displayGeneralBox(changing and tr('Trocar task') or tr('Task %s', entry and TaskTier.name(entry.key) or ''), question, {
                { text = tr('Sim'), callback = function()
                    closeRerollBox()
                    chooseTask(choice.name, degree)
                end },
                { text = tr('Não'), callback = closeRerollBox },
            }, closeRerollBox, closeRerollBox)
            return
        end
        chooseTask(choice.name, degree)
    end

    -- past the day's count the player goes on picking: those tasks pay a
    -- share of the experience and of the points (the rows come with it)
    local past = state.extraShare ~= nil and (state.dailyCount or 0) >= (state.dailyLimit or 3)
    if past then
        picker.dayNote:setText(tr('Tasks além das %d do dia pagam %s.', state.dailyLimit or 3, extraShareText()))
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
            row.info:setText(tr('Level %d', choice.level or 0) .. tr('  ·  ') .. tr('%d kills', choice.need or 0))
            row.info:setColor(readiness(choice.level))
            row.points:setText(string.format('+%d Hunt Points', choicePoints(choice)))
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
        fitLines(picker.info, picker.info:getText() .. ' ' .. tr('(Mais %d na busca.)', more))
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
    return tr('Task livre (%d de %d hoje)', count, limit)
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
    card.action:setEnabled(true)
    card.take:setVisible(false)
    showSpecies(card, daily and not daily.done and daily.counted)
    local active = daily ~= nil and not daily.done
    card.clock:setVisible(false)

    -- a server of before: the day's free tasks are done, nothing to pick
    -- until tomorrow. (One that sends extraShare has no such refusal: the
    -- picker stays, and says what the next tasks pay.)
    if not active and count >= limit and state.extraShare == nil then
        pickerOpen = false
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
    card.info:setText(levelAndRooms(daily.level, daily.rooms))
    card.info:setColor(readiness(daily.level))
    -- the difficulty and its stopwatch on the right; its rule is the box's
    -- tooltip (a label is phantom until told not to be)
    renderClock(card.clock, 'daily')
    renderMedal(card)
    local step = degreeOf(daily.degree)
    card.clock:setPhantom(step == nil)
    card.clock:setTooltip(step and degreeTooltip(step) or '')
    card.badge:setText(daily.extra and '' or tr('Task %d de %d de hoje', math.min(count + 1, limit), limit))
    card.badge:setColor('#909090')
    setBar(card.bar, daily.kills, daily.need)
    updateTeleportButton(card.action2, 'daily', state.teleportDaily)
    local xp = type(daily.xp) == 'table' and daily.xp or nil
    card.reward:setText(rewardText(expText(xp and xp.levels and xp.levels.bronze, xp and xp.cut) or daily.experience or state.dailyExp, string.format('+%d Hunt Points', daily.points or 0), daily.charms, daily.gold))
    card.reward:setTooltip(expTooltip(xp))
    card.reward:setPhantom(xp == nil)
    -- a task past the day's count says so first (the rewards over it are
    -- already the smaller ones); what does not fit after it is in the name's
    -- tooltip and in the bar
    local note = daily.extra and tr('Task além das do dia: %s.', extraShareText()) or nil
    -- a species task: its name is the species' ("Iks") and these are the
    -- monsters of its hunt that count ("Iks Chuka, Iks Pututu e Iks Aucar")
    if daily.variants and daily.variants ~= '' then
        card.extra:setText(note and (note .. '\n' .. tr('Valem: %s.', daily.variants))
            or tr('Mate %d %s. Valem: %s.', daily.need, daily.many or daily.monster, daily.variants))
        card.name:setTooltip(tr('Valem: %s.', daily.variants))
    else
        card.extra:setText(note and (note .. '\n' .. tr('Mate %d %s', daily.need, daily.many or daily.monster))
            or tr('Mate %d %s', daily.need, daily.many or daily.monster))
        card.name:setTooltip(tr('Conta para todos que ajudarem na kill e para a party.'))
    end
    card.action:setText(degreeList() and tr('Trocar task') or tr('Trocar monstro'))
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
        lines[#lines + 1] = tr('As %d kills desta etapa voltam a zero.', trail.kills)
    end
    if seconds then
        lines[#lines + 1] = tr('%s: mate %d %s em até %s%s.', TaskTier.name(degree.key), step.need or 0, step.many or step.name or '?', limitText(seconds), degree.noDeath and tr(', sem morrer') or '')
        lines[#lines + 1] = tr('O relógio corre enquanto você está online.')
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
    rerollBox = displayGeneralBox(tr('Linked Task %d como %s', trail.index or 0, TaskTier.name(degree.key)),
        table.concat(lines, '\n') .. '\n\n' .. tr('Continuar?'), {
            { text = tr('Sim'), callback = go },
            { text = tr('Não'), callback = closeRerollBox },
        }, go, closeRerollBox)
end

local trailDegreesDrawn

local function renderTrailDegrees(card, trail, step)
    local list = degreeList()
    local current = trail.degree or 'normal'
    for _, id in ipairs({ 'degreeCaption', 'degrees', 'retake', 'desc' }) do
        card[id]:setVisible(list ~= nil)
    end
    if not list then
        return
    end
    local picked = trailPicked or current
    if not degreeOf(picked) or degreeOf(picked).open == false then
        picked = current
        trailPicked = nil
    end
    local row = card.degrees
    local parts = {}
    for i, degree in ipairs(list) do
        parts[i] = table.concat({ tostring(degree.key), tostring(TaskTier.name(degree.key)), tostring(degree.open), tostring(degree.minLevel) }, ':')
    end
    local drawn = table.concat(parts, '|')
    if trailDegreesDrawn ~= drawn or row:getChildCount() ~= #list then
        trailDegreesDrawn = drawn
        row:destroyChildren()
        local width = row:getWidth()
        if width <= 0 then
            width = 600 -- not laid out yet: the page's width
        end
        width = math.floor((width - 4 * (#list - 1)) / #list)
        for _, degree in ipairs(list) do
            local key = degree.key
            -- three cards side by side, never a dropdown (the chooser's)
            local button = g_ui.createWidget('TaskDegreeCardWide', row)
            button.degreeKey = key
            button:setWidth(width)
            if degree.open == false then
                button:setTooltip(tr('Abre no level %d', degree.minLevel or 0))
                button:setEnabled(false)
            else
                button:setTooltip(degreeTooltip(degree))
                button.onClick = function()
                    trailPicked = key
                    modules.game_hunttasks.refresh()
                end
            end
        end
    end
    local suggested = suggestedDegree(step.level)
    -- one task at a time: while the free task runs the step waits, and only
    -- a Normal one (no clock) can wait
    local paused = trailPaused()
    for _, button in ipairs(row:getChildren()) do
        button:setChecked(button.degreeKey == picked)
        local entry = degreeOf(button.degreeKey)
        fillDegreeCard(button, button.degreeKey, {
            need = step.need,
            seconds = trailSeconds(trail, entry),
            points = trailPoints(step, button.degreeKey),
            suggested = suggested,
            kind = 'trail',
            wide = true,
            level = step.level,
            cut = type(trail.xp) == 'table' and trail.xp.cut ~= nil,
        })
        if paused and entry and entry.time and entry.open ~= false then
            -- (the step's own, frozen: from before one task at a time)
            local frozen = button.degreeKey == current
            button.risk:setText(frozen and say('relógio parado até a task livre acabar', 'clock stopped until the free task ends')
                or say('termine a task livre primeiro', 'finish the free task first'))
            button.risk:setColor(frozen and '#f7a55f' or '#f75f5f')
        end
    end
    local degree = degreeOf(picked)
    local seconds = trailSeconds(trail, degree)
    local ask
    if seconds then
        ask = tr('%s: mate %d em até %s%s.', TaskTier.name(degree.key), step.need or 0, limitText(seconds), degree.noDeath and tr(', sem morrer') or '')
    else
        ask = tr('%s: mate %d, sem relógio.', TaskTier.name(degree.key), step.need or 0)
    end
    local pays = tr('Paga +%d Hunt Points', trailPoints(step, picked))
    local seal = DEGREE_SEALS[picked]
    if seal then
        pays = pays .. tr(' e o selo nível %d do monstro', seal)
    end
    local text = ask .. ' ' .. pays .. '.'
    if paused and degree.time and picked == current then
        -- (a timed step that ran beside a free task before the rule)
        text = say('Em pausa com o relógio parado: volta, com o tempo que tinha, quando a task livre terminar.', 'On hold with its clock stopped: it comes back, with the time it had, when the free task ends.')
        card.retake:setText(tr('É a dificuldade atual'))
        card.retake:setEnabled(false)
        card.retake.onClick = nil
    elseif paused and degree.time then
        text = say('Em pausa enquanto a task livre corre: só Normal pode esperar. Termine a task livre para pegar %s.', 'On hold while the free task runs: only Normal can wait. Finish the free task to take %s.', TaskTier.name(degree.key))
        card.retake:setText(say('Termine a task livre', 'Finish the free task'))
        card.retake:setEnabled(false)
        card.retake.onClick = nil
    elseif picked ~= current then
        if seconds then
            text = text .. ' ' .. riskText(degree, 'trail')
        end
        if (trail.kills or 0) > 0 then
            text = text .. ' ' .. tr('As %d kills de agora recomeçam do zero.', trail.kills)
        end
        card.retake:setText(tr('Fazer como %s', TaskTier.name(degree.key)))
        card.retake:setEnabled(true)
        card.retake.onClick = function()
            takeTrailDegree(picked)
        end
    else
        card.retake:setText(tr('É a dificuldade atual'))
        card.retake:setEnabled(false)
        card.retake.onClick = nil
    end
    card.desc:setText(text)
    card.desc:setColor(paused and degree.time and '#f75f5f' or picked ~= current and seconds and '#f7a55f' or '#c0c0c0')
end

-- the step's relics, from the server's build (taskboss.lua: TaskBuild.linked):
-- those held, when the next offer comes, and a button for an offer still open
-- (its card shows over the map; "Depois" leaves it here)
local function renderTrailRelics(card, step)
    local linked = TaskBuild.linked and TaskBuild.linked()
    local names = {}
    for _, relic in ipairs(linked and linked.relics or {}) do
        if relic.name then
            names[#names + 1] = relic.quality and string.format('%s (%s)', relic.name, relic.quality) or relic.name
        end
    end
    local open = linked and linked.offer
    local text
    if #names > 0 then
        text = tr('Relíquias: %s', table.concat(names, ', '))
    else
        text = tr('Relíquias: nenhuma ainda')
    end
    if open then
        text = text .. tr(' · uma oferta espera você')
    elseif linked and linked.nextAt then
        text = text .. tr(' · próxima em %d kills', linked.nextAt)
    elseif not linked then
        text = tr('Relíquias: em 1/3 e 2/3 das kills da etapa (%d e %d)', math.ceil((step.need or 0) / 3), math.ceil((step.need or 0) * 2 / 3))
    end
    if linked and linked.forfeit then
        text = tr('Relíquias perdidas (Tudo ou Nada)')
    end
    card.relics:setText(text)
    card.relicPick:setVisible(open ~= nil)
    card.relicPick:setText(tr('Escolher relíquia'))
    card.relicPick.onClick = function()
        -- (the card is over the map, under this window)
        if TaskBuild.openLinkedOffer then
            hide()
            TaskBuild.openLinkedOffer()
        end
    end
end

local function renderTrailCurrent()
    local card = window.trailPanel.current
    local trail = state.trail
    local steps = trail.steps or {}
    if trail.finished then
        card:setText(tr('Linked Tasks'))
        card.creature:setVisible(false)
        fitText(card.name, tr('Linked Tasks completas!'))
        card.info:setText(tr('Você venceu os %d monstros das Linked Tasks. Respeito, caçador.', #steps))
        card.badge:setText('')
        setBar(card.bar, #steps, #steps, '#f7a55f')
        card.reward:setText('')
        card.clock:setVisible(false)
        card.go:setVisible(false)
        for _, id in ipairs({ 'degreeCaption', 'degrees', 'retake', 'desc' }) do
            card[id]:setVisible(false)
        end
        return
    end
    local step = steps[trail.index] or {}
    local current = trail.degree or 'normal'
    card:setText(tr('Linked Tasks: etapa %d de %d', trail.index, #steps))
    card.creature:setVisible(true)
    card.creature:setOutfit(outfitOf(step.outfit))
    fitText(card.name, step.name or '?')
    card.name:setTooltip(step.variants and step.variants ~= '' and tr('Valem: %s.', step.variants) or '')
    card.info:setText(levelAndRooms(step.level, step.rooms))
    card.info:setColor(readiness(step.level))
    local following = steps[trail.index + 1]
    local after = following and tr('Depois: %s (level %d)', following.name, following.level) or tr('Última etapa!')
    if step.milestone then
        card.badge:setText(tr('Etapa de marco: +%d Hunt Points de bônus.', trail.milestonePoints or 0) .. ' ' .. after)
        card.badge:setColor('#f7a55f')
    else
        card.badge:setText(after)
        card.badge:setColor('#909090')
    end
    renderClock(card.clock, 'trail')
    local stepDegree = degreeOf(current)
    card.clock:setPhantom(stepDegree == nil)
    card.clock:setTooltip(stepDegree and degreeTooltip(stepDegree) or '')
    setBar(card.bar, trail.kills, step.need, '#9b7bff')
    local xp = type(trail.xp) == 'table' and trail.xp or nil
    local rewardLine = rewardText(expText(xp and xp.levels and xp.levels.bronze, xp and xp.cut) or math.floor((trail.exp or 0) * (step.boost or 1)), string.format('+%d Hunt Points', trailPoints(step, current)), step.charms, step.gold)
    card.reward:setTooltip(expTooltip(xp))
    card.reward:setPhantom(xp == nil)
    -- the items on top: a bag, a milestone's exercise weapon
    local extras = {}
    if step.bag then
        extras[#extras + 1] = step.bagName or ''
    end
    if step.exercise then
        extras[#extras + 1] = tr('exercise weapon (500 cargas)')
    end
    if #extras > 0 then
        rewardLine = rewardLine .. ' ' .. tr('E mais: %s.', table.concat(extras, ', '))
    end
    fitLines(card.reward, rewardLine)
    renderTrailDegrees(card, trail, step)
    renderTrailRelics(card, step)
    updateTeleportButton(card.go, 'trail', state.teleportTrail)
end

local function renderStreak()
    local panel = window.tasksPanel
    local streak = state.streak or 0
    local max = state.streakMax or 5
    local bonus = state.streakBonus or 1
    panel.streakTitle:setText(tr('Dias seguidos: %d', streak))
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
    -- no explanation under the cards: each one says what it is
    panel.help:setText('')
end

-- ---------------------------------------------------------------- trail tab

-- "Ir para a hunt" on the current step's row of the trail tab
local function updateTrailRowButton()
    if not window or not state or not state.trail or state.trail.finished then
        return
    end
    local row = window.trailPanel.list:getChildById('step' .. (state.trail.index or 0))
    if row then
        updateTeleportButton(row.go, 'trail', state.teleportTrail)
        -- isVisible() is false while the trail tab is hidden: ask the state
        row.status:setMarginRight(state.teleportTrail and 132 or 6)
    end
end

-- the rewards of a Trail step, each with its icon (TrailReward): the
-- experience, Hunt Points, charm points, gold, and the items on top (a bag,
-- a milestone's exercise weapon)
local REWARD_ICONS = {
    exp = '/images/icons/icon_experience',
    points = '/game_brevespanel/images/tasks',
    charms = '/game_cyclopedia/images/icon_charms',
    gold = '/images/game/cyclopedia/icons/icon-goldcoin',
}

local function addReward(panel, icon, text, tooltip)
    local reward = g_ui.createWidget('TrailReward', panel)
    reward:setIcon(REWARD_ICONS[icon])
    reward:setText(text)
    reward:setTooltip(tooltip)
    reward:setWidth(17 + reward:getTextSize().width)
    return reward
end

local function addRewardItem(panel, itemId, tooltip)
    if not itemId or itemId == 0 then
        return
    end
    local item = g_ui.createWidget('TrailRewardItem', panel)
    item:setItemId(itemId)
    item:setTooltip(tooltip)
end

-- a row's experience: in his levels, Bronze to Ouro, as the cards (the
-- current step at its difficulty and the day's cut, the others Normal, as
-- they start); refreshed on every render (his level moves)
local function fillRowExp(row, index, step, trail)
    local reward = row.rewards:getChildById('exp')
    if not reward then
        return
    end
    local results = state.results
    if not results then
        -- (a server of before: its one number)
        local exp = math.floor((trail.exp or 0) * (step.boost or 1))
        reward:setText('+' .. goldText(exp))
        reward:setTooltip(tr('+%s de experiência', formatNumber(exp)))
    else
        local current = index == trail.index and not trail.finished
        local key = current and (trail.degree or 'normal') or 'normal'
        local cut = current and type(trail.xp) == 'table' and trail.xp.cut ~= nil
        reward:setText(TaskTier.levelsShort(results, key, step.level, cut))
        local lines = { TaskCall.say('Experiência, de Bronze a Ouro:', 'Experience, Bronze to Gold:') }
        for _, k in ipairs(TaskTier.KEYS) do
            lines[#lines + 1] = TaskTier.name(k) .. ': ' .. TaskTier.levelsText(results, k, step.level, cut) .. (k == key and ' <' or '')
        end
        if cut then
            lines[#lines + 1] = TaskCall.say('(%d%%: além das etapas cheias do dia)', '(%d%%: past the day\'s full steps)', cutShare())
        end
        reward:setTooltip(table.concat(lines, '\n'))
        reward:setPhantom(false)
    end
    reward:setWidth(17 + reward:getTextSize().width)
end

local function fillRewards(panel, step, trail)
    panel:destroyChildren()
    addReward(panel, 'exp', '', ''):setId('exp')
    addReward(panel, 'points', '+' .. (step.points or 0), step.milestone and tr('+%d Hunt Points (com o bônus de marco)', step.points or 0) or tr('+%d Hunt Points', step.points or 0))
    if (step.charms or 0) > 0 then
        addReward(panel, 'charms', '+' .. step.charms, tr('+%d charm points', step.charms))
    end
    if (step.gold or 0) > 0 then
        addReward(panel, 'gold', '+' .. goldText(step.gold), tr('+%s de ouro (no banco)', formatNumber(step.gold)))
    end
    if step.bag then
        addRewardItem(panel, step.bag, tr('Recompensa: %s', step.bagName or ''))
    end
    if step.exercise then
        addRewardItem(panel, trail.exerciseItem, tr('Recompensa de marco: exercise weapon da sua vocação (500 cargas, na Store Inbox)'))
    end
end

-- the legend over the list: what each reward icon is
local function fillLegend(panel)
    if panel:getChildCount() > 0 then
        return
    end
    for _, entry in ipairs({ { 'exp', tr('Experiência') }, { 'points', tr('Hunt Points') }, { 'charms', tr('Charm points') }, { 'gold', tr('Ouro (banco)') } }) do
        addReward(panel, entry[1], entry[2], entry[2])
    end
end

local function renderTrailList()
    local panel = window.trailPanel
    local trail = state.trail
    local steps = trail.steps or {}
    local done = trail.finished and #steps or trail.index - 1
    panel.summary:setText(tr('%d de %d etapas completas', done, #steps))
    fillLegend(panel.legend)
    local bonusText = (trail.milestoneShare or 0) > 0 and tr('+%d%% dos pontos da etapa', trail.milestoneShare) or tr('+%d', trail.milestonePoints or 0)
    panel.summary:setTooltip(tr('Cada etapa: experiência em níveis (pelo level da etapa, a dificuldade e a medalha) e pontos que crescem com as kills; a cada %d etapas, %s de bônus. As Linked Tasks inteiras valem %s pontos.',
        trail.milestoneEvery or 5, bonusText, formatNumber(trail.totalPoints or 0))
        .. ((trail.totalCharms or 0) > 0 and tr(' E %s charm points.', formatNumber(trail.totalCharms)) or ''))

    if not trailBuilt then
        panel.list:destroyChildren()
        for i, step in ipairs(steps) do
            local row = g_ui.createWidget('TrailRow', panel.list)
            row:setId('step' .. i)
            row.index:setText(tostring(i))
            row.creature:setOutfit(outfitOf(step.outfit))
            fitText(row.name, step.milestone and (step.name .. '  (marco)') or step.name)
            row.name:setTooltip(step.variants and step.variants ~= '' and tr('Valem: %s.', step.variants) or '')
            row.info:setText(tr('Lv %d  -  %s kills', step.level, formatNumber(step.need)))
            row.info:setTooltip(tr('Level recomendado %d. Mate %s (%s de experiência cada).', step.level, formatNumber(step.need), formatNumber(step.experience)))
            row.info:setColor(readiness(step.level))
            fillRewards(row.rewards, step, trail)
        end
        trailBuilt = true
    end

    for i in ipairs(steps) do
        local row = panel.list:getChildById('step' .. i)
        if row then
            fillRowExp(row, i, steps[i], trail)
            row.go:setVisible(false)
            row.status:setMarginRight(6)
            if i <= done then
                row.status:setText(tr('Completa'))
                row.status:setColor('#60f860')
                row.name:setColor('#60f860')
                row:setBackgroundColor('#60f86014')
            elseif i == trail.index then
                local key = trail.degree or 'normal'
                row.status:setText(trailPaused() and say('Em pausa: %d / %d', 'On hold: %d / %d', trail.kills or 0, steps[i].need)
                    or key ~= 'normal' and tr('%s: %d / %d', degreeName(key), trail.kills or 0, steps[i].need)
                    or tr('Em andamento: %d / %d', trail.kills or 0, steps[i].need))
                row.status:setColor('#ffe066')
                row.name:setColor('#ffe066')
                row:setBackgroundColor('#f7a55f30')
            else
                row.status:setText(tr('Bloqueada'))
                row.status:setColor('#8a8a8a')
                row.name:setColor('#c8c8c8')
                row:setBackgroundColor(i % 2 == 0 and '#ffffff07' or '#00000000')
            end
        end
    end
    updateTrailRowButton()
end

local function scrollToCurrent()
    if not window or not state then
        return
    end
    local panel = window.trailPanel
    local row = panel.list:getChildById('step' .. (state.trail.index or 1))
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
    rarityxp50 = { name = '50 Rarity XP', count = '50x', lines = { 'Para roletar os itens raros que você usa, na Roleta de Raridade: o item inteiro é sorteado de novo.', 'Também se ganha matando monstros Pale, Ashen, Obsidian e Lord of Death.' } },
    rarityxp = { name = '500 Rarity XP', count = '500x', lines = { 'Para roletar os itens raros que você usa, na Roleta de Raridade: o item inteiro é sorteado de novo.', 'Também se ganha matando monstros Pale, Ashen, Obsidian e Lord of Death.' } },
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
    window.shopPanel.earned:setEnabled(false)
    window.shopPanel.earnPoints:setEnabled(false)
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
            or say('Comprar e abrir', 'Buy and open'))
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
            and say('Após a compra: %s Hunt Points', 'After purchase: %s Hunt Points', formatNumber(left))
            or say('Faltam %s Hunt Points', '%s more Hunt Points needed', formatNumber(-left)))
    end
    if pending then
        result:setColor(RISKY)
        result:setText(tr('Prêmio guardado: ') .. tostring(pending))
    end

    details.descBox:destroyChildren()
    for _, tier in ipairs(chest.tiers or {}) do
        local parts = {}
        for _, prize in ipairs(chest.prizes) do
            if prize.tier == tier.tier then
                parts[#parts + 1] = tostring(prize.label) .. ' ' .. chanceText(prize.chance)
            end
        end
        local label = g_ui.createWidget('ShopDescLine', details.descBox)
        label:setColor(TIER_COLORS[tier.tier] or TIER_COLORS[1])
        label:setText(tostring(tier.name) .. ' ' .. chanceText(tier.chance) .. ': ' .. table.concat(parts, ', '))
    end
    local note = g_ui.createWidget('ShopDescLine', details.descBox)
    note:setColor('#909090')
    if pending then
        note:setText(tr('Libere a mochila ou a Store Inbox e clique em Receber.'))
    elseif not affordable then
        note:setText(say('Complete tasks ou derrote bosses para ganhar Hunt Points.',
            'Complete tasks or defeat bosses to earn Hunt Points.'))
    else
        note:setText(tr('Equipamento: do seu level e da sua vocação. O prêmio chega quando a faixa para.'))
    end
end

local function showOfferDetails(offer)
    -- a strip still sliding ends here: its prize is given now
    finishReel(true)
    window.shopPanel.earned:setEnabled(not reel.waiting)
    window.shopPanel.earnPoints:setEnabled(not reel.waiting)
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
    panel.earned:setVisible(mythos ~= nil and mythos.openTarget ~= nil)
    panel.earned:setText(say('Ver baús ganhos', 'View earned chests'))
    panel.earned.onClick = function()
        if not reel.waiting and not reel.rolling and mythos and mythos.openTarget then
            hide()
            mythos.openTarget('chests')
        end
    end
    panel.earned:setEnabled(not reel.waiting and not reel.rolling)
    panel.earnPoints:setText(say('Ver tasks', 'View tasks'))
    panel.earnPoints:setEnabled(not reel.waiting and not reel.rolling)
    panel.earnPoints.onClick = function()
        if not reel.waiting and not reel.rolling then
            showSection('tasks')
        end
    end
    panel.summary:setText(say('%s Hunt Points   |   Ganhe mais com tasks e bosses.',
        '%s Hunt Points   |   Earn more from tasks and bosses.', formatNumber(shownPoints())))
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
        row.count:setText(offer.chest and tr('Baú') or info.count or '1x')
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
    window.points:setText(tr('Hunt Points: %s', formatNumber(shownPoints())))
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
            updateTeleportButton(window.trailPanel.current.go, 'trail', state.teleportTrail)
            updateTrailRowButton()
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
        tracker.which:setText(free and say('Task livre', 'Free task') or tr('Linked %d', linked.index or 0))
        tracker.part = math.min(1, kills / math.max(1, need))
        local left = timeLeft(kind)
        tracker.clock:setText(left and clockText(math.max(0, left)) or '')
        widest = math.max(tracker.title:getTextSize().width + 8 + tracker.count:getTextSize().width,
            TaskTier.fill(tracker.chip, task.degree or 'normal') + 8 + tracker.which:getTextSize().width + 8 + tracker.clock:getTextSize().width)
        tracker.clock:setColor(left and clockColor(left, task.degree) or '#dfdfdf')
        -- (once its time runs: the first kill)
        local medal = state and state.results and task.par and runTime(kind)
        tracker.medal:setVisible(medal ~= nil)
        bottom = 41 + (medal and 2 + fitLine(tracker.medal, medalLine(kind)) or 0)
        tracker:setTooltip((free and say('Task livre: %s', 'Free task: %s', name or '') or say('Linked %d: %s', 'Linked %d: %s', linked.index or 0, name or '')) .. '\n' .. tr('Clique para abrir a task'))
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
    choicesFor = state and state.dailyCount or 0
    TaskRecords.renderList()
    if window and state then
        render()
    end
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
            state.trail.runFrom, state.trail.runBase = nil, nil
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

function handlers.message(data)
    -- the answer to a chest that did not open (no points, a prize waiting)
    if reel.waiting then
        endChestWait()
        if window and state then
            refresh()
        end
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

function selectTab(tab)
    -- a chest's strip still sliding ends with the tab
    finishReel(true)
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
        hub.setHubCurrent(window, tab == 'shop' and 'taskshop' or tab)
    end
    local hubRoom = hub and hub.getHubRoom and hub.getHubRoom(window) or 0
    -- the two cards need less room than the lists of the other tabs
    -- (and the strip of the free task's relics and boss: taskboss.lua)
    -- (the Linked Tasks page: its current step over the list, as tall)
    -- (the Linked page's step has its three difficulty cards: 86 px more;
    -- the free task's relic strip and boss blocks are not on it)
    -- (the Linked page grows up to TRAIL_ROOM more where the screen has it,
    -- so its list shows a few steps, not one and a half)
    local height = (tab == 'shop' and 560 or tab == 'trail' and 588 or 502 + TaskBuild.extraHeight) + hubRoom
    if tab == 'trail' then
        local free = rootWidget:getHeight() - 40 - height
        height = height + math.max(0, math.min(TRAIL_ROOM, free))
    end
    window:setHeight(height)
    window.trailPanel:setVisible(tab == 'trail')
    window.shopPanel:setVisible(tab == 'shop')
    window.recordsButton:setVisible(tab ~= 'shop')
    -- opened from one of the three panel rows: no tabs, the row says where.
    -- With no row for the Daily Task in the bar (2026-11-19) the tabs stay:
    -- they are the way to it
    local bar = modules.game_brevespanel
    local split = next(sectionButtons) ~= nil and not (bar and bar.isInside and bar.isInside('tasks'))
    window.tasksTab:setVisible(not split)
    window.trailTab:setVisible(not split)
    window.shopTab:setVisible(not split)
    window.sectionIntro:setVisible(split)
    if split then
        window:setText(tr(SECTIONS[tab].title))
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
            sectionButtons[tab] = modules.game_brevespanel.addFeature(row, function() openSection(tab) end)
        end
        if not next(sectionButtons) then
            sectionButtons = {}
        end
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
    pickedDegree, pointsDrawn, trailPicked = nil, nil, nil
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
    window.suggestCheck:setText(say('Sugerir task ao caçar', 'Suggest a task while hunting'))
    window.recordsButton:setText(say('Recordes', 'Records'))
    TaskSuggest.init(send)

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
