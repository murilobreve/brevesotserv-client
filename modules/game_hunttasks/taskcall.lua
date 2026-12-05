-- "TASK COMPLETA": the banner of a task just done (round 4, the owner
-- 2026-12-06: "quando terminar aparecer maior e mais chamativo para ele
-- entrar no boss; ele tem 1 minuto mesmo em battle ou 24 em PZ").
-- The server (hunt_tasks/09_boss_arena.lua, TaskArena.call) sends opcode 122
-- `taskBoss` phase `call` with the boss's view (`boss`, as the window's block
-- reads it), the call's `secs` and the task's `result` (01_core.lua: its time,
-- par, medal, rank, best and experience); or `taskResult` alone for a task
-- whose boss does not come. The banner slides in at the top centre of the
-- map, never modal, and plays one calm animation of about 2 s (the marker on
-- the line to the par, the experience counting up). ENFRENTAR AGORA sends
-- `bossGo`; inside the call the server takes him in even in battle, never
-- PZ-locked (the reason shows beside the button, asked again every 2 s).
-- After the call, or "Depois", it folds into the waiting boss's chip over
-- the map (taskboss.lua's tracker), from where the 24 h rule is today's.

TaskCall = {}

local banner
local sendFn
local data -- the message shown
local shownAt = 0 -- g_clock.millis() when it came
local cycle
local pollAt = 0
local ANIM_MS = 2000
local SLIDE_MS = 250
local MEDAL_COLORS = { ouro = '#e2a443', prata = '#c0c0c0', bronze = '#f7a55f' }

local function latin1(text)
    return (tostring(text):gsub('[\194\195][\128-\191]', function(pair)
        local a, b = pair:byte(1, 2)
        return string.char((a - 194) * 64 + b)
    end))
end

local function tr(text, ...)
    if select('#', ...) > 0 then
        text = string.format(text, ...)
    end
    return latin1(text)
end

local function english()
    local locales = modules.client_locales
    local locale = locales and locales.getCurrentLocale and locales.getCurrentLocale()
    return locale ~= nil and locale.name ~= 'pt'
end

-- (Latin-1: the fonts draw one glyph per byte)
local function pick(pt, en)
    return latin1(english() and en or pt)
end

local function outfitOf(raw)
    raw = raw or {}
    return { type = raw[1] or 0, head = raw[2] or 0, body = raw[3] or 0, legs = raw[4] or 0, feet = raw[5] or 0, addons = raw[6] or 0, auxType = raw[7] or 0, mount = 0 }
end

-- 761 -> "12:41", 3725 -> "1:02:05"
local function timeText(seconds)
    seconds = math.max(0, math.floor((tonumber(seconds) or 0) + 0.5))
    if seconds >= 3600 then
        return string.format('%d:%02d:%02d', math.floor(seconds / 3600), math.floor(seconds % 3600 / 60), seconds % 60)
    end
    return string.format('%d:%02d', math.floor(seconds / 60), seconds % 60)
end
TaskCall.timeText = timeText

local function numberText(value)
    local text = tostring(math.floor(tonumber(value) or 0))
    while true do
        local replaced, count = text:gsub('^(-?%d+)(%d%d%d)', '%1.%2')
        text = replaced
        if count == 0 then
            return text
        end
    end
end

-- 6.2 -> "6,2"
local function levelsText(value)
    local text = string.format('%.1f', tonumber(value) or 0):gsub('%.0$', '')
    return (text:gsub('%.', ','))
end
TaskCall.levelsText = levelsText

function TaskCall.medalName(key)
    if key == 'ouro' then
        return pick('Ouro', 'Gold')
    elseif key == 'prata' then
        return pick('Prata', 'Silver')
    end
    return pick('Bronze', 'Bronze')
end

function TaskCall.medalColor(key)
    return MEDAL_COLORS[key] or MEDAL_COLORS.bronze
end

local function send(request)
    if sendFn then
        sendFn(request)
    end
end

local function stopCycle()
    if cycle then
        removeEvent(cycle)
        cycle = nil
    end
end

function TaskCall.hide()
    stopCycle()
    data = nil
    if banner and not banner:isDestroyed() then
        banner:hide()
    end
    -- the waiting chip over the map takes over (taskboss.lua)
    if TaskBuild and TaskBuild.refreshBosses then
        TaskBuild.refreshBosses()
    end
end

function TaskCall.isShown()
    return banner ~= nil and not banner:isDestroyed() and banner:isVisible()
end

local function ensureBanner()
    if banner and not banner:isDestroyed() then
        return banner
    end
    local map = modules.game_interface and modules.game_interface.getMapPanel()
    if not map then
        return nil
    end
    banner = g_ui.createWidget('TaskCallBanner', map)
    banner:addAnchor(AnchorTop, 'parent', AnchorTop)
    banner:addAnchor(AnchorHorizontalCenter, 'parent', AnchorHorizontalCenter)
    banner:setMarginTop(8)
    banner:hide()
    return banner
end

-- seconds left of the call
local function callLeft()
    if not data or not data.secs then
        return 0
    end
    return math.max(0, data.secs - (g_clock.millis() - shownAt) / 1000)
end

-- the boss's part: the button, the bar, the reason it cannot go now
local function renderBoss(now)
    local part = banner.boss
    local boss = data.boss
    if not boss then
        return
    end
    local left = callLeft()
    local inner = part.bar:getWidth() - 2
    part.bar.fill:setWidth(math.max(1, math.floor(inner * left / math.max(1, data.secs or 60))))
    part.bar.fill:setBackgroundColor(left > 15 and '#60f860' or '#f7a55f')
    if data.won then
        if now - shownAt > 9000 then
            TaskCall.hide()
        end
        return
    end
    local phase = boss.phase or 'wait'
    if phase ~= 'wait' then
        -- the click was taken (a room, the queue, the party's invitation):
        -- the chip over the map follows it
        TaskCall.hide()
        return
    end
    part.go:setText(tr('ENFRENTAR AGORA (%d)', math.ceil(left)))
    if boss.why and boss.why ~= '' then
        part.go:setEnabled(false)
        part.why:setText(boss.why)
        part.why:setColor('#f75f5f')
    else
        part.go:setEnabled(true)
        part.why:setText(pick('Vale mesmo em battle.', 'Even in battle.'))
        part.why:setColor('#909090')
    end
    if left <= 0 then
        TaskCall.hide()
    end
end

-- the result's part at `t` (0 to 1) of its animation
local function renderResult(t)
    local result = data.result
    if not result then
        return
    end
    local part = banner.result
    local par = math.max(1, tonumber(result.par) or 1)
    local secs = tonumber(result.secs) or 0
    -- ease out: fast then settling
    local e = 1 - (1 - t) * (1 - t)
    local width = part.line:getWidth()
    local function x(share)
        return math.floor(math.max(0, math.min(1, share)) * (width - 1))
    end
    part.line.gold:setMarginLeft(x(tonumber(result.gold) or 0.5))
    part.line.silver:setMarginLeft(x(tonumber(result.silver) or 0.75))
    part.line.marker:setMarginLeft(math.max(0, x(secs / par * e) - 2))
    part.line.marker:setBackgroundColor(TaskCall.medalColor(result.medal))
    part.time:setText(timeText(secs * e))
    local exp = tonumber(result.exp) or 0
    local levels = tonumber(result.levels) or 0
    if exp > 0 then
        part.exp:setText(tr('+%s exp  \183  +%s níveis', numberText(exp * e), levelsText(levels * e)))
    else
        part.exp:setText('')
    end
    if t >= 1 then
        part.medal:setText(TaskCall.medalName(result.medal))
        part.medal:setColor(TaskCall.medalColor(result.medal))
    else
        part.medal:setText('')
    end
end

local function onCycle()
    if not data or not TaskCall.isShown() then
        stopCycle()
        return
    end
    local now = g_clock.millis()
    local t = math.min(1, math.max(0, (now - shownAt - SLIDE_MS) / ANIM_MS))
    -- slides in from above
    local slide = math.min(1, (now - shownAt) / SLIDE_MS)
    banner:setMarginTop(8 - math.floor((1 - slide) * 40))
    banner:setOpacity(slide)
    if data.result then
        renderResult(t)
    end
    if data.boss then
        renderBoss(now)
        -- PZ lock comes and goes: the server says again why (bossStatus)
        if data and not data.won and now >= pollAt then
            pollAt = now + 2000
            send({ action = 'bossStatus' })
        end
    elseif t >= 1 and now - shownAt > 12000 then
        -- a result with no boss stays a while, then goes
        TaskCall.hide()
    end
end

local function fillResult(result)
    local part = banner.result
    part:setVisible(result ~= nil)
    banner.rule:setVisible(result ~= nil and data.boss ~= nil)
    if not result then
        return
    end
    part.caption:setText(pick('Seu tempo', 'Your time'))
    local par = tonumber(result.par) or 0
    part.marks:setText(tr('%s até %s  \183  %s até %s  \183  par %s',
        TaskCall.medalName('ouro'), timeText(par * (tonumber(result.gold) or 0.5)),
        TaskCall.medalName('prata'), timeText(par * (tonumber(result.silver) or 0.75)), timeText(par)))
    -- "2º de 7 nesta semana · recorde: 12:41 (Fulano)"
    local rank = ''
    if tonumber(result.rank) then
        rank = english() and tr('#%d of %d this week', result.rank, tonumber(result.of) or result.rank)
            or tr('%dº de %d nesta semana', result.rank, tonumber(result.of) or result.rank)
    end
    if tonumber(result.record) then
        local record = tr('recorde: %s', timeText(result.record))
        if english() then
            record = tr('record: %s', timeText(result.record))
        end
        if result.recordBy and result.recordBy ~= '' then
            record = record .. ' (' .. result.recordBy .. ')'
        end
        rank = rank ~= '' and (rank .. '  \183  ' .. record) or record
    end
    part.rank:setText(rank)
    -- his best before this one, and the difference
    local best = tonumber(result.best)
    local secs = tonumber(result.secs) or 0
    if best then
        local delta = secs - best
        local sign = delta < 0 and '-' or '+'
        part.best:setText(tr('%s %s', pick('Seu melhor:', 'Your best:'), timeText(best)))
        part.diff:setText(sign .. timeText(math.abs(delta)))
        part.diff:setColor(delta < 0 and '#60f860' or '#909090')
        if delta < 0 then
            part.best:setText(tr('%s %s  \183  %s', pick('Seu melhor era', 'Your best was'), timeText(best), pick('novo recorde seu!', 'a new best!')))
        end
    else
        part.best:setText(pick('Seu primeiro tempo nesta task.', 'Your first time on this task.'))
        part.diff:setText('')
    end
    if result.cut then
        -- past the day's full tasks: the card says so
        part.best:setText(part.best:getText() .. tr('  \183  %s', pick('além das do dia: 25%', 'past the day\'s: 25%')))
    end
end

local function fillBoss(boss)
    local part = banner.boss
    part:setVisible(boss ~= nil)
    if not boss then
        return
    end
    part.creature:setOutfit(outfitOf(boss.outfit))
    part.caption:setText(boss.kind == 'linked' and pick('O chefe da Linked Task espera:', 'The Linked Task\'s boss waits:')
        or pick('O chefe da task espera:', 'The task\'s boss waits:'))
    part.name:setText(boss.name or '')
    part.title:setText((english() and boss.titleEn or boss.title) or '')
    part.pays:destroyChildren()
    for _, prize in ipairs(type(boss.pays) == 'table' and boss.pays or {}) do
        local cell = g_ui.createWidget('TaskCallPay', part.pays)
        local item = tonumber(prize.item) or 0
        cell.item:setItemId(item)
        local count = tonumber(prize.count) or 1
        cell.count:setText(count > 1 and tostring(count) or '')
        local name = english() and prize.nameEn or prize.name
        cell:setTooltip(count > 1 and string.format('%dx %s', count, name or '') or (name or ''))
    end
    -- a boss beaten: the same picture, no call
    part.go:setVisible(not data.won)
    part.bar:setVisible(not data.won)
    part.why:setVisible(not data.won)
    if data.won then
        part.caption:setText(pick('Chefe derrotado! O prêmio é seu:', 'Boss defeated! The prize is yours:'))
        part.later:setText(pick('Fechar', 'Close'))
        part.later.onClick = TaskCall.hide
        part.later:setTooltip('')
        return
    end
    part.go.onClick = function()
        send({ action = 'bossGo', kind = boss.kind })
    end
    part.later:setText(pick('Depois', 'Later'))
    part.later:setTooltip(pick('Fechar. O chefe espera 24 h no canto do mapa (fora de battle ou em PZ).',
        'Close. The boss waits 24 h in the map\'s corner (out of battle or in a protection zone).'))
    part.later.onClick = TaskCall.hide
    part.go:setTooltip(pick('Você e o grupo perto de você vão para uma sala só de vocês. Neste minuto vale mesmo em battle; nunca com PZ travado.',
        'You and your party nearby go to a room of your own. In this minute it works even in battle; never PZ-locked.'))
end

-- the banner for a message: `call` (boss and maybe result) or a result alone
function TaskCall.show(message)
    if type(message) ~= 'table' or (not message.boss and not message.result) then
        return
    end
    local widget = ensureBanner()
    if not widget then
        return
    end
    data = message
    shownAt = g_clock.millis()
    pollAt = shownAt + 2000
    local result, boss = message.result, message.boss
    local kind = (boss and boss.kind) or (result and result.kind)
    widget.header:setText(kind == 'linked' and pick('LINKED TASK COMPLETA', 'LINKED TASK COMPLETE') or pick('TASK COMPLETA', 'TASK COMPLETE'))
    if message.won then
        widget.header:setText(pick('CHEFE DA TASK DERROTADO', 'TASK BOSS DEFEATED'))
    end
    local degree = (boss and boss.degree) or (result and result.degree) or 'normal'
    local monster = (result and result.monster) or (boss and boss.monster) or ''
    widget.taskLine.monster:setText(monster)
    local chipWidth = TaskTier.fill(widget.taskLine.chip, degree)
    widget.taskLine:setWidth(widget.taskLine.monster:getTextSize().width + 6 + chipWidth)
    fillBoss(boss)
    fillResult(result)
    -- one part alone: the banner as wide as it
    -- (a win has no button nor bar: a shorter banner)
    widget:setHeight(message.won and 150 or 182)
    if boss and result then
        widget:setWidth(640)
    else
        widget:setWidth(boss and 340 or 320)
    end
    if not boss and result then
        banner.result:removeAnchor(AnchorLeft)
        banner.result:addAnchor(AnchorLeft, 'parent', AnchorLeft)
    else
        banner.result:removeAnchor(AnchorLeft)
        banner.result:addAnchor(AnchorLeft, 'rule', AnchorRight)
    end
    widget:setOpacity(0)
    widget:show()
    widget:raise()
    stopCycle()
    cycle = cycleEvent(onCycle, 30)
    onCycle()
    if MythosSound and MythosSound.event then
        MythosSound.event(result and result.medal == 'ouro' and 'win' or 'plain', 0)
    end
end

-- a task's boss beaten (taskBoss phase `won` with its name, monster,
-- degree, outfit and pays): the banner's left side, no call, for a while
function TaskCall.showWon(message)
    if type(message) ~= 'table' or not message.name then
        return false
    end
    TaskCall.show({ won = true, boss = { name = message.name, monster = message.monster, degree = message.degree, outfit = message.outfit, pays = message.pays, kind = 'free' } })
    return true
end

-- the bosses' views came again (bossStatus): the one the banner shows, fresh
-- (its phase, the reason it cannot go now)
function TaskCall.onBosses(list)
    if not data or not data.boss or data.won then
        return
    end
    for _, view in ipairs(type(list) == 'table' and list or {}) do
        if view.kind == data.boss.kind then
            data.boss = view
            return
        end
    end
    -- the boss is gone (fought from elsewhere, replaced)
    TaskCall.hide()
end

function TaskCall.init(sender)
    sendFn = sender
    g_ui.importStyle('taskcall')
end

function TaskCall.reset()
    TaskCall.hide()
end

function TaskCall.terminate()
    stopCycle()
    if banner and not banner:isDestroyed() then
        banner:destroy()
    end
    banner, data, sendFn = nil, nil, nil
end
