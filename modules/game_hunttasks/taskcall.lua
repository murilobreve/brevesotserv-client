-- "TASK COMPLETA": the banner of a task just done (round 4, the owner
-- 2026-12-06: "quando terminar aparecer maior e mais chamativo para ele
-- entrar no boss; ele tem 1 minuto mesmo em battle ou 24 em PZ"; "aparecer
-- pra ele de uma forma sofisticada").
-- The server (hunt_tasks/09_boss_arena.lua, TaskArena.call) sends opcode 122
-- `taskBoss` phase `call` with the boss's view (`boss`), the call's `secs`
-- and the task's `result` (10_results.lua: its time, par, medal, rank, best,
-- experience); `taskResult` alone for a task whose boss does not come;
-- `taskBoss` phase `won` with the boss beaten. One composition, about 800 x
-- 236 at the top centre of the map, narrower on a narrow map, never modal:
-- it slides in, its frame pulses once, then one calm animation of about 2 s
-- (the time and the experience counting up, the marker sliding to its place
-- on the line to the par), then still. ENFRENTAR AGORA sends `bossGo`;
-- inside the call the server takes him in even in battle, never PZ-locked
-- (the reason shows under the bar, asked again every 2 s). After the call,
-- or "Depois", it folds into the waiting boss's chip (taskboss.lua).

TaskCall = {}

local banner
local sendFn
local data -- the message shown
local shownAt = 0 -- g_clock.millis() when it came
local cycle
local cycleFast -- the 30 ms steps of the arrival; then one a second
local pollAt = 0
local waitEvent -- the banner waiting for the game's own notice
local SLIDE_MS = 320
local PULSE_MS = 700
local ANIM_MS = 2000
local WIDTH, MIN_WIDTH = 800, 640
local MEDAL_COLORS = { ouro = '#e2a443', prata = '#c0c0c0', bronze = '#f7a55f' }
-- the game's own trophies: the golden, silver and bronze warrior trophy
-- (items 9209 to 9211; the medals 9215-9217 read as a red ribbon at 32 px)
local MEDAL_ITEMS = { ouro = 9209, prata = 9210, bronze = 9211 }
-- the line runs to past the par, so a slow time still has its place
local LINE_END = 1.25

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

-- the text in the player's language, in Latin-1 (the fonts draw one glyph
-- per byte); with arguments, string.format first
local function say(pt, en, ...)
    local text = english() and en or pt
    if select('#', ...) > 0 then
        text = string.format(text, ...)
    end
    return latin1(text)
end
TaskCall.say = say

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
    local sep = english() and ',' or '.'
    while true do
        local replaced, count = text:gsub('^(-?%d+)(%d%d%d)', '%1' .. sep .. '%2')
        text = replaced
        if count == 0 then
            return text
        end
    end
end

-- 6.2 -> "6,2" (PT) or "6.2" (EN)
local function levelsText(value)
    local text = string.format('%.1f', tonumber(value) or 0):gsub('%.0$', '')
    return english() and text or (text:gsub('%.', ','))
end
TaskCall.levelsText = levelsText

function TaskCall.medalName(key)
    if key == 'ouro' then
        return say('Ouro', 'Gold')
    elseif key == 'prata' then
        return say('Prata', 'Silver')
    end
    return say('Bronze', 'Bronze')
end

function TaskCall.medalColor(key)
    return MEDAL_COLORS[key] or MEDAL_COLORS.bronze
end

function TaskCall.medalItem(key)
    return MEDAL_ITEMS[key] or MEDAL_ITEMS.bronze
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

-- the trackers at the map's top left (game_mythos, the tasks' own) would
-- peek out under the banner's left end: faded out while it is up
local SHADED = { TaskTrackerBox = true }
local function shadeTrackers(on)
    local map = modules.game_interface and modules.game_interface.getMapPanel()
    if not map then
        return
    end
    for _, child in ipairs(map:getChildren()) do
        if SHADED[child:getStyleName()] then
            child:setOpacity(on and 0 or 1)
        end
    end
end

function TaskCall.hide()
    shadeTrackers(false)
    stopCycle()
    if waitEvent then
        removeEvent(waitEvent)
        waitEvent = nil
    end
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

local function mapPanel()
    return modules.game_interface and modules.game_interface.getMapPanel()
end

local function ensureBanner()
    if banner and not banner:isDestroyed() then
        return banner
    end
    local map = mapPanel()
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

-- seconds left of the call (from when it came, not when it showed)
local function callLeft()
    if not data or not data.secs then
        return 0
    end
    return math.max(0, data.secs - (g_clock.millis() - (data.cameAt or shownAt)) / 1000)
end

-- the game's own notice at the top of the map (a level up the task's
-- experience brought, game_notifications) is playing: the banner waits
local function noticeBusy()
    local notices = modules.game_notifications
    local controller = notices and notices.notificationsController
    if type(controller) ~= 'table' then
        return false
    end
    return controller.state ~= nil and controller.state ~= 'idle' or (type(controller.queue) == 'table' and #controller.queue > 0)
end

-- the boss's part: the button, the bar, the line under it
local function renderBoss()
    local part = banner.boss
    local boss = data.boss
    if not boss or data.won or data.alone then
        return
    end
    local left = callLeft()
    local inner = part.bar:getWidth() - 2
    part.bar.fill:setWidth(math.max(1, math.floor(inner * left / math.max(1, data.secs or 60))))
    part.bar.fill:setBackgroundColor(left > 30 and '#60f860' or left > 10 and '#f7a55f' or '#f75f5f')
    local phase = boss.phase or 'wait'
    if phase ~= 'wait' then
        -- the click was taken (a room, the queue, the party's invitation):
        -- the chip over the map follows it
        TaskCall.hide()
        return
    end
    if boss.why and boss.why ~= '' then
        part.go:setEnabled(false)
        part.why:setText(boss.why)
        part.why:setColor('#f75f5f')
    else
        part.go:setEnabled(true)
        part.why:setText(say('Você pode entrar mesmo em batalha por %d s.', 'You may go in even in battle for %d s.', math.ceil(left)))
        part.why:setColor('#c0c0c0')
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
    local e = 1 - (1 - t) * (1 - t) * (1 - t)
    local width = part.line:getWidth()
    local share = math.min(LINE_END, secs / par) / LINE_END
    part.line.marker:setMarginLeft(math.max(0, math.floor(share * e * (width - 4))))
    part.time:setText(timeText(secs * e))
    local exp = tonumber(result.exp) or 0
    local levels = tonumber(result.levels) or 0
    if exp > 0 then
        local shown = levelsText(levels * e)
        part.levels:setText(shown == '1' and say('+1 nível', '+1 level') or say('+%s níveis', '+%s levels', shown))
        part.exp:setText(say('+%s de experiência', '+%s experience', numberText(exp * e)))
    else
        part.levels:setText('')
        part.exp:setText('')
    end
    local done = t >= 1
    part.medal:setVisible(done)
    part.medalItem:setVisible(done)
    part.diff:setVisible(done)
end

local function onCycle()
    if not data or not TaskCall.isShown() then
        stopCycle()
        return
    end
    local now = g_clock.millis()
    local since = now - shownAt
    -- slides in from above, then one pulse of its frame
    local slide = math.min(1, since / SLIDE_MS)
    banner:setMarginTop(8 - math.floor((1 - slide) * (1 - slide) * 60))
    banner:setOpacity(slide)
    local pulse = (since - SLIDE_MS) / PULSE_MS
    banner.glow:setOpacity((pulse > 0 and pulse < 1) and (math.sin(pulse * math.pi) * 0.8) or 0)
    local t = math.min(1, math.max(0, (since - SLIDE_MS) / ANIM_MS))
    if data.result then
        renderResult(t)
    end
    -- the slide, the pulse and the count are over: the call's clock and poll
    -- need one update a second, not one a frame (the HUD kit's rule)
    if t >= 1 and cycleFast then
        cycleFast = false
        stopCycle()
        cycle = cycleEvent(onCycle, 1000)
    end
    if data.boss and not data.won and not data.alone then
        renderBoss()
        -- PZ lock comes and goes: the server says again why (bossStatus)
        if data and now >= pollAt then
            pollAt = now + 2000
            send({ action = 'bossStatus' })
        end
    elseif t >= 1 and since > 12000 then
        -- a result alone or a win stays a while, then goes
        TaskCall.hide()
    end
end

-- the ticks under the line: each limit at its place
local function placeTick(tick, share, text, line)
    local width = line:getWidth()
    if width <= 0 then
        width = 340
    end
    tick:setText(text)
    tick:setMarginLeft(math.floor(share / LINE_END * width) - math.floor(tick:getWidth() / 2))
end

local function fillResult(result)
    local part = banner.result
    part:setVisible(result ~= nil)
    if not result then
        return
    end
    part.caption:setText(say('SEU TEMPO', 'YOUR TIME'))
    local par = tonumber(result.par) or 0
    local gold, silver = tonumber(result.gold) or 0.5, tonumber(result.silver) or 0.75
    -- the zones: Ouro, Prata, Bronze up to the par, grey past it
    local width = part.line:getWidth()
    if width <= 0 then
        width = 340
    end
    part.line.zoneGold:setWidth(math.floor(gold / LINE_END * width))
    part.line.zoneSilver:setWidth(math.floor((silver - gold) / LINE_END * width))
    part.line.zoneBronze:setWidth(math.floor((1 - silver) / LINE_END * width))
    placeTick(part.ticks.tickGold, gold, timeText(par * gold), part.line)
    placeTick(part.ticks.tickSilver, silver, timeText(par * silver), part.line)
    placeTick(part.ticks.tickPar, 1, timeText(par), part.line)
    part.ticks.tickGold:setColor(MEDAL_COLORS.ouro)
    part.ticks.tickSilver:setColor(MEDAL_COLORS.prata)
    part.ticks.tickPar:setColor(MEDAL_COLORS.bronze)
    part.medalItem:setItemId(TaskCall.medalItem(result.medal))
    part.medal:setText(TaskCall.medalName(result.medal))
    part.medal:setColor(TaskCall.medalColor(result.medal))
    -- "2º de 7 nesta semana · recorde 12:41 (Fulano)"
    local rank = ''
    if tonumber(result.rank) then
        rank = say('%dº de %d nesta semana', '#%d of %d this week', result.rank, tonumber(result.of) or result.rank)
    end
    if tonumber(result.record) and tonumber(result.rankAll) == 1 and tonumber(result.record) == tonumber(result.secs) then
        -- (his own time is the record: no "recorde 0:09 (himself)")
        rank = rank ~= '' and (rank .. '  \183  ' .. say('o recorde � seu', 'the record is yours')) or say('o recorde � seu', 'the record is yours')
    elseif tonumber(result.record) then
        local record = say('recorde %s', 'record %s', timeText(result.record))
        if result.recordBy and result.recordBy ~= '' then
            record = record .. ' (' .. result.recordBy .. ')'
        end
        rank = rank ~= '' and (rank .. '  \183  ' .. record) or record
    end
    if result.cut then
        rank = rank .. say('  \183  além das do dia: 25%', '  \183  past the day\'s: 25%')
    end
    part.rank:setText(rank)
    -- his best before this one and the difference
    local best = tonumber(result.best)
    local secs = tonumber(result.secs) or 0
    if best and secs < best then
        part.best:setText(say('Novo recorde seu! Era %s.', 'Your new best! It was %s.', timeText(best)))
        part.best:setColor('#60f860')
        part.diff:setText('-' .. timeText(best - secs))
        part.diff:setColor('#60f860')
    elseif best then
        part.best:setText(say('Seu melhor: %s', 'Your best: %s', timeText(best)))
        part.best:setColor('#c0c0c0')
        part.diff:setText('+' .. timeText(secs - best))
        part.diff:setColor('#909090')
    else
        part.best:setText(say('Seu primeiro tempo nesta task.', 'Your first time on this task.'))
        part.best:setColor('#c0c0c0')
        part.diff:setText('')
    end
    if tonumber(result.whole) == 0 then
        part.best:setText(say('Tempo parcial (a task vem de antes): sem ranking.', 'Partial time (an older task): not ranked.'))
    end
end

local function fillPays(panel, pays)
    panel:destroyChildren()
    for _, prize in ipairs(type(pays) == 'table' and pays or {}) do
        local cell = g_ui.createWidget('TaskCallPay', panel)
        local item = tonumber(prize.item) or 0
        cell.item:setItemId(item)
        local count = tonumber(prize.count) or 1
        cell.count:setText(count > 1 and tostring(count) or '')
        local name = english() and prize.nameEn or prize.name
        cell:setTooltip(count > 1 and string.format('%dx %s', count, name or '') or (name or ''))
    end
end

local function fillBoss(boss)
    local part = banner.boss
    part:setVisible(boss ~= nil)
    if not boss then
        return
    end
    local calling = not data.won and not data.alone
    part.creature:setOutfit(outfitOf(boss.outfit))
    part.name:setText(boss.name or '')
    part.title:setText((english() and boss.titleEn or boss.title) or '')
    -- (a win's boxes are on its right, larger: the prize)
    fillPays(part.pays, not data.won and boss.pays or nil)
    part.go:setVisible(calling)
    part.later:setVisible(calling)
    part.bar:setVisible(calling)
    part.why:setVisible(calling)
    part.note:setVisible(not calling)
    if data.won then
        part.caption:setText(say('Derrotado:', 'Defeated:'))
        part.note:setText('')
    elseif data.alone then
        part.caption:setText(say('A task:', 'The task:'))
        part.note:setText(boss.note or '')
    else
        part.caption:setText(boss.kind == 'linked' and say('O chefe da Linked Task espera:', 'The Linked Task\'s boss waits:')
            or say('O chefe da task espera:', 'The task\'s boss waits:'))
        part.go:setText(say('ENFRENTAR AGORA', 'FACE IT NOW'))
        part.go:setTooltip(say('Você e o grupo perto de você vão para uma sala só de vocês. Neste minuto vale mesmo em battle; nunca com PZ travado.',
            'You and your party nearby go to a room of your own. In this minute it works even in battle; never PZ-locked.'))
        part.go.onClick = function()
            send({ action = 'bossGo', kind = boss.kind })
        end
        part.later:setText(say('Depois', 'Later'))
        part.later:setTooltip(say('Fechar. O chefe espera 24 h no canto do mapa (fora de battle ou em PZ).',
            'Close. The boss waits 24 h in the map\'s corner (out of battle or in a protection zone).'))
        part.later.onClick = TaskCall.hide
    end
end

-- a win's right side: the prize
local function fillPrize(boss)
    local part = banner.prize
    part:setVisible(data.won == true)
    if not data.won then
        return
    end
    part.caption:setText(say('O prêmio é seu', 'The prize is yours'))
    fillPays(part.cells, boss.pays)
    local pct = tonumber(boss.bpct)
    if pct then
        part.bonus:setText(say('+%d%% de experiência e loot contra %s por %d min, para quem estava na sala.',
            '+%d%% experience and loot against %s for %d min, for everyone in the room.',
            math.floor(pct * 100 + 0.5), boss.many or boss.monster or '', tonumber(boss.bmin) or 0))
    else
        part.bonus:setText('')
    end
end

-- the banner for a message: `call` (boss and maybe result), a result alone,
-- or a win
function TaskCall.show(message)
    if type(message) ~= 'table' or (not message.boss and not message.result) then
        return
    end
    message.cameAt = message.cameAt or g_clock.millis()
    -- (a level up's notice first: it holds the same place for a few seconds)
    if waitEvent then
        removeEvent(waitEvent)
        waitEvent = nil
    end
    -- (a level up the task's experience brought gives way: it closes now,
    -- game_notifications yieldToTask; another notice still finishes)
    local notices = modules.game_notifications
    if notices and notices.yieldToTask then
        pcall(notices.yieldToTask)
    end
    if noticeBusy() and g_clock.millis() - message.cameAt < 7000 then
        waitEvent = scheduleEvent(function()
            waitEvent = nil
            TaskCall.show(message)
        end, 300)
        return
    end
    local widget = ensureBanner()
    if not widget then
        return
    end
    -- a result with no boss: the left side shows the task's monster
    if not message.boss and message.result then
        local result = message.result
        message.alone = true
        message.boss = { name = result.monster, outfit = result.outfit, kind = result.kind,
            note = say('Nenhum chefe vem desta task.', 'No boss comes from this task.') }
    end
    data = message
    shownAt = g_clock.millis()
    pollAt = shownAt + 2000
    local result, boss = message.result, message.boss
    local kind = (boss and boss.kind) or (result and result.kind)
    if message.won then
        widget.header:setText(say('CHEFE DERROTADO', 'BOSS DEFEATED'))
    else
        widget.header:setText(kind == 'linked' and say('LINKED TASK COMPLETA', 'LINKED TASK COMPLETE') or say('TASK COMPLETA', 'TASK COMPLETE'))
    end
    local degree = (result and result.degree) or (boss and boss.degree) or 'normal'
    -- (the task's name in the plural when the server sends it: "Brimstone Bugs")
    local monster = (result and (result.many or result.monster)) or (boss and (boss.many or boss.monster)) or ''
    widget.taskLine.monster:setText(monster)
    local chipWidth = TaskTier.fill(widget.taskLine.chip, degree)
    widget.taskLine:setWidth(widget.taskLine.monster:getTextSize().width + 6 + chipWidth)
    -- as wide as the map allows, never past 800
    local map = mapPanel()
    local room = map and map:getWidth() or WIDTH
    widget:setWidth(math.max(MIN_WIDTH, math.min(WIDTH, room - 24)))
    -- (narrower than 760 the result's column has no room for the experience
    -- beside the levels: it goes under them; nothing clipped at 1024x700)
    local exp = widget.result.exp
    exp:breakAnchors()
    if widget:getWidth() >= 760 then
        exp:addAnchor(AnchorLeft, 'levels', AnchorRight)
        exp:addAnchor(AnchorBottom, 'levels', AnchorBottom)
        exp:setMarginBottom(6)
    else
        exp:addAnchor(AnchorLeft, 'parent', AnchorLeft)
        exp:addAnchor(AnchorTop, 'levels', AnchorBottom)
        exp:setMarginBottom(0)
    end
    -- (a win has no button nor line to the par: shorter)
    widget:setHeight(message.won and 196 or 236)
    fillBoss(boss)
    fillResult(not message.won and result or nil)
    fillPrize(boss)
    widget.rule:setVisible(true)
    widget:setOpacity(0)
    widget:show()
    widget:raise()
    shadeTrackers(true)
    -- the bar's corner notices (game_brevespanel) wait while it is up
    local panel = modules.game_brevespanel
    if panel and panel.holdNotices then
        panel.holdNotices()
    end
    stopCycle()
    cycleFast = true
    cycle = cycleEvent(onCycle, 30)
    onCycle()
    if MythosSound and MythosSound.event then
        MythosSound.event((message.won or (result and result.medal == 'ouro')) and 'win' or 'plain', 0)
    end
end

-- a task's boss beaten (taskBoss phase `won` with its name, monster,
-- degree, outfit, pays and bonus): the boss and the prize, for a while
function TaskCall.showWon(message)
    if type(message) ~= 'table' or not message.name then
        return false
    end
    TaskCall.show({ won = true, boss = { name = message.name, title = message.title, titleEn = message.titleEn,
        monster = message.monster, many = message.many, degree = message.degree, outfit = message.outfit, pays = message.pays,
        bpct = message.bpct, bmin = message.bmin, kind = 'free' } })
    return true
end

-- the bosses' views came again (bossStatus): the one the banner shows, fresh
-- (its phase, the reason it cannot go now)
function TaskCall.onBosses(list)
    if not data or not data.boss or data.won or data.alone then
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
    shadeTrackers(false)
    stopCycle()
    if banner and not banner:isDestroyed() then
        banner:destroy()
    end
    banner, data, sendFn = nil, nil, nil
end
