-- The free task's hunt build and boss (the server's
-- data-otservbr-global/scripts/hunt_tasks/08_boss.lua, the Tasks opcode 122):
--   - the strip under the free task's card: the two relics held (or the
--     places still to come), the next pick, the boss this task will wake or
--     the one waiting, and the timed bonus a boss paid
--   - the relic offer: a card over the top of the map with three relics,
--     Pular and Depois. It never takes the focus and lets the hunt go on;
--     "Depois" leaves the pick in the strip's "Escolher relíquia" button
--   - the bosses that wait (round 2, the server's 09_boss_arena.lua): a
--     block under the strip for each (name and title, what it does, what it
--     pays, tries and the 24 h, "Enfrentar boss"), and the tracker over the
--     map with the same button, shown while a boss waits or a fight is on
-- The server sends `state.build` with the state, `relicOffer` when an offer
-- is made, `taskBoss` when a boss waits, is won or lost, and `bossStatus`
-- (the bosses alone, for the tracker, with the window never opened). The
-- relics' and bosses' texts come in both languages from the server, the
-- relics with their rolled numbers in them (one gain line, one cost line)
-- and a quality (`q` 1 to 3: Comum, Polida, Radiante; none for a relic with
-- fixed numbers) that colours the option's frame. An offer has a `kind`:
-- "free" or "linked" (a Linked Task's, `state.build.linked`); the pick goes
-- back with it. It has a `reroll` { have, used, max } too (none from an older
-- server): the card's button that swaps the three for one reroll.

TaskBuild = {}

local window
local sendFn
local strip
local card
local cardSlot -- the offer the card shows ("free1", "linked2"...)
local dismissed = {} -- kind .. slot -> true: "Depois" for that offer of this task
local lastBuild

local STRIP_GAP = 8
local BLOCK_HEIGHT = 84
local STRIP_HEIGHT = 66 + STRIP_GAP
-- how much taller the Tasks tab is with the strip and the bosses' blocks
-- (hunttasks.lua: selectTab reads it; renderBosses changes it)
TaskBuild.extraHeight = 0
local stripShown = false

local blocks = {} -- the boss blocks under the strip
local trailBlocks = {} -- a Linked Task's, on the Linked Tasks tab too
local tracker -- the boss over the map
local bosses = {} -- the server's views (bossStatus, state.build.bosses)
local bossesAt = 0 -- g_clock.seconds() when they came
local bossCycle
local confirmLeaveUntil = 0

local CHEST_ITEMS = { 2469, 2472, 7160, 24875 }

-- a relic's quality: its frame and its word (the kit's tier colours,
-- game_mythos: grey, blue, gold)
local QUALITY_COLORS = { '#909090', '#4f8fe8', '#e2a443' }
local QUALITY_FRAMES = { '#585858', '#4f8fe8', '#e2a443' }
local OPTION_HEIGHT = 106

-- the fonts draw one glyph per byte (Latin-1); this file is UTF-8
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

local function isPortuguese()
    local locales = modules.client_locales
    local locale = locales and locales.getCurrentLocale and locales.getCurrentLocale()
    return locale == nil or locale.name == 'pt'
end

-- a text in the player's language (the chip's and the room's: 2026-12-07)
local function say(pt, en, ...)
    return tr(isPortuguese() and pt or en, ...)
end

-- a relic's text in the player's language (already Latin-1: the opcode's
-- strings are converted as they come)
local function textOf(relic, field)
    if not relic then
        return ''
    end
    if not isPortuguese() and relic[field .. 'En'] then
        return relic[field .. 'En']
    end
    return relic[field] or ''
end

local function clock(seconds)
    seconds = math.max(0, math.floor(tonumber(seconds) or 0))
    if seconds >= 3600 then
        return string.format('%dh%02d', math.floor(seconds / 3600), math.floor(seconds % 3600 / 60))
    end
    return string.format('%d:%02d', math.floor(seconds / 60), seconds % 60)
end

-- "+ " or "- " before a text that does not start with a sign of its own
-- ("+15%" beside "+10%": no space before a number)
local function signed(sign, text)
    if text:find('^[%+%-]') then
        return text
    end
    return (text:find('^%d') and sign:gsub(' ', '') or sign) .. text
end

local function relicTooltip(relic)
    local name = textOf(relic, 'name')
    local quality = textOf(relic, 'quality')
    if quality ~= '' then
        name = string.format('%s (%s)', name, quality)
    end
    return string.format('%s\n%s\n%s', name, signed('+ ', textOf(relic, 'gain')), signed('- ', textOf(relic, 'cost')))
end

local function send(data)
    if sendFn then
        sendFn(data)
    end
end

-- ---------------------------------------------------------------- the card

local function hideCard()
    if card and not card:isDestroyed() then
        card:hide()
    end
    cardSlot = nil
end

local function ensureCard()
    if card and not card:isDestroyed() then
        return card
    end
    local map = modules.game_interface and modules.game_interface.getMapPanel()
    if not map then
        return nil
    end
    card = g_ui.createWidget('TaskRelicCard', map)
    card:addAnchor(AnchorTop, 'parent', AnchorTop)
    card:addAnchor(AnchorHorizontalCenter, 'parent', AnchorHorizontalCenter)
    -- under the boss bar (game_bosses/bossbar.lua: 52 px at 8)
    card:setMarginTop(66)
    card:hide()
    return card
end

local function pick(slot, key, kind)
    send({ action = 'relic', slot = slot, key = key, kind = kind })
    hideCard()
end

-- the button that swaps the three relics, with how many rerolls he has;
-- without one it opens the Store where they are
local function setReroll(widget, slot, kind, reroll)
    local button = widget.reroll
    button:setVisible(type(reroll) == 'table')
    if type(reroll) ~= 'table' then
        return
    end
    local have, used, max = tonumber(reroll.have) or 0, tonumber(reroll.used) or 0, tonumber(reroll.max) or 0
    local free = used < max
    button:setText(have > 0 and say('Trocar (%d)', 'Reroll (%d)', have) or free and say('Comprar reroll', 'Buy rerolls') or say('Trocar', 'Reroll'))
    button:setEnabled(free)
    if free then
        button:setTooltip(say('Troca as três relíquias por outras três. Gasta 1 reroll.\nVocê tem %d. Trocas nesta escolha: %d de %d.\nVem da Temporada, do tempo online e da Loja.', 'Swaps the three relics for three others. Takes 1 reroll.\nYou have %d. Swaps on this offer: %d of %d.\nFrom the Season, the time online and the Store.', have, used, max))
    else
        button:setTooltip(say('Esta escolha já foi trocada %d vezes.', 'This offer was already swapped %d times.', used))
    end
    button.onClick = function()
        if have > 0 then
            -- (until the answer comes: a double click takes one)
            button:setEnabled(false)
            send({ action = 'relicReroll', slot = slot, kind = kind, used = used })
        elseif modules.game_store and modules.game_store.openCategory then
            modules.game_store.openCategory('Useful Things', 'Relic Reroll')
        end
    end
end

-- one side of a relic (`gain`, `cost`) as the card writes it: its number and
-- its few words, both from the server (`gainShort`). From an older server the
-- number is taken off the sentence when it starts with one.
local function sideOf(relic, field)
    local short = relic[field .. 'Short']
    if type(short) == 'table' then
        return short.n and tostring(short.n) or '', tostring((isPortuguese() and short.pt or short.en) or '')
    end
    local text = textOf(relic, field)
    local number, words = text:match('^([%+%-]?%d+%%?) (.+)$')
    if not number then
        return '', text
    end
    for _, tail in ipairs({ ' deste monstro', ' neste monstro', ' from this monster', ' to this monster', ' on this monster' }) do
        words = words:gsub(tail .. '$', '')
    end
    return number, (words:gsub('^de ', ''))
end

-- the words of a label that wraps, and how many lines past the first they take
local function setWords(label, text, room)
    label:setText(text)
    label:setWidth(room)
    local height = math.max(14, label:getTextSize().height)
    label:setHeight(height)
    return height - 14
end

function TaskBuild.showOffer(slot, choices, monster, kind, reroll)
    if type(choices) ~= 'table' or #choices == 0 then
        return
    end
    local widget = ensureCard()
    if not widget then
        return
    end
    kind = kind == 'linked' and 'linked' or 'free'
    -- three others in the card he has open: they come in with a short fade
    local swapped = widget:isVisible() and cardSlot == kind .. slot and type(reroll) == 'table' and (tonumber(reroll.used) or 0) > (widget.rerolled or 0)
    widget.rerolled = type(reroll) == 'table' and tonumber(reroll.used) or 0
    cardSlot = kind .. slot
    widget.title:setText(say('Escolha uma relíquia', 'Choose a relic'))
    local what = kind == 'linked' and 'Linked Task' or 'Task'
    widget.task:setText(monster and (what .. ' - ' .. monster) or what)
    widget.options:destroyChildren()
    local made, extra = {}, 0
    for _, relic in ipairs(choices) do
        local option = g_ui.createWidget('TaskRelicOption', widget.options)
        local room = option:getWidth() - 16
        option.item:setItemId(tonumber(relic.icon) or 0)
        option.name:setText(textOf(relic, 'name'))
        local q = tonumber(relic.q) or 1
        option.grade:setBackgroundColor(QUALITY_FRAMES[q] or QUALITY_FRAMES[1])
        option.quality:setVisible(q > 1)
        if q > 1 then
            option.quality:setText(textOf(relic, 'quality'))
            option.quality:setColor(QUALITY_COLORS[q] or QUALITY_COLORS[1])
            option.name:setMarginTop(2)
        end
        local number, words = sideOf(relic, 'gain')
        option.gain:setText(number)
        local more = setWords(option.gainWords, words, room)
        if number == '' then
            -- (no number: the words take its place too)
            option.gainWords:setColor('#60f860')
            option.gainWords:setMarginTop(-18)
            more = more - 18
        end
        number, words = sideOf(relic, 'cost')
        more = more + setWords(option.cost, number == '' and words or number .. ' ' .. words, room)
        extra = math.max(extra, more)
        made[#made + 1] = option
        option:setTooltip(relicTooltip(relic))
        local key = relic.key
        option.onClick = function()
            pick(slot, key, kind)
        end
    end
    for _, option in ipairs(made) do
        option:setHeight(OPTION_HEIGHT + extra)
        if swapped then
            g_effects.fadeIn(option, 250)
        end
    end
    widget.options:setHeight(OPTION_HEIGHT + extra)
    widget:setHeight(OPTION_HEIGHT + extra + 62)
    widget.skip:setText(say('Pular', 'Skip'))
    widget.skip:setTooltip(say('Ficar sem relíquia desta vez.', 'Go without a relic this time.'))
    widget.skip.onClick = function()
        pick(slot, 'skip', kind)
    end
    widget.later:setText(say('Depois', 'Later'))
    widget.later:setTooltip(say('Fechar e escolher depois, na janela de Tasks (até a task acabar).', 'Close and choose later in the Tasks window (until the task ends).'))
    widget.later.onClick = function()
        dismissed[kind .. slot] = true
        hideCard()
    end
    widget.note:setText(say('Vale até o fim da task', 'Lasts until the task ends'))
    setReroll(widget, slot, kind, reroll)
    widget:show()
    widget:raise()
    -- (beside the task's tracker, never over it)
    TaskTier.placeCard(widget)
end

-- ---------------------------------------------------------------- the strip

local function ensureStrip()
    if strip and not strip:isDestroyed() then
        return strip
    end
    if not window then
        return nil
    end
    local panel = window.tasksPanel
    strip = g_ui.createWidget('TaskBuildStrip', panel)
    strip:addAnchor(AnchorTop, 'dailyCard', AnchorBottom)
    strip:addAnchor(AnchorLeft, 'parent', AnchorLeft)
    strip:addAnchor(AnchorRight, 'parent', AnchorRight)
    strip:setMarginTop(STRIP_GAP)
    -- the streak's line moves under it
    panel.streakTitle:removeAnchor(AnchorTop)
    panel.streakTitle:addAnchor(AnchorTop, strip:getId(), AnchorBottom)
    return strip
end

-- the window as tall as the strip and the bosses' blocks ask
function TaskBuild.fitWindow()
    local extra = (stripShown and STRIP_HEIGHT or 0) + #bosses * (BLOCK_HEIGHT + STRIP_GAP)
    if extra ~= TaskBuild.extraHeight then
        TaskBuild.extraHeight = extra
        fitHeight() -- (hunttasks.lua)
    end
end

-- the strip shows with a task that runs; without one it takes no room
local function showStrip(on)
    stripShown = on
    strip:setVisible(on)
    strip:setHeight(on and STRIP_HEIGHT - STRIP_GAP or 0)
    strip:setMarginTop(on and STRIP_GAP or 0)
    TaskBuild.fitWindow()
end

local function setCell(cell, itemId, mark, tooltip)
    cell.item:setItemId(tonumber(itemId) or 0)
    cell.item:setVisible((tonumber(itemId) or 0) > 0)
    cell.mark:setText(mark or '')
    cell:setTooltip(tooltip or '')
end

function TaskBuild.render(state)
    local widget = ensureStrip()
    if not widget then
        return
    end
    local build = state and state.build
    lastBuild = build
    local daily = state and state.daily
    local running = build ~= nil and daily and not daily.done and build.relics ~= nil
    -- (with no free task there is nothing to say about its relics, and while
    -- another is picked the list has the page)
    showStrip(running and not window.tasksPanel.dailyCard.picker:isVisible() or false)
    if not build then
        return
    end
    if not running then
        for id in pairs(dismissed) do
            if id:find('^free') then
                dismissed[id] = nil
            end
        end
    end
    local rerolls = tonumber(build.rerolls) or 0
    widget.title:setText(rerolls > 0 and say('No caminho da task (rerolls de relíquia: %d)', 'On the way (relic rerolls: %d)', rerolls) or say('No caminho da task', 'On the way'))
    widget.title:setTooltip('')

    -- the relics: each in its place, with its name and what it gives, or what
    -- it is and when it comes
    local held = {}
    for _, relic in ipairs(build.relics or {}) do
        held[relic.slot] = relic
    end
    local need = tonumber(daily and daily.need) or 0
    local offered = running and not build.forfeit and build.offer and tonumber(build.offer.slot)
    for slot = 1, 2 do
        local cell, label = widget['relic' .. slot], widget['text' .. slot]
        local relic = held[slot]
        local first, second = say('Relíquia', 'Relic'), ''
        local color = '#909090'
        if relic and relic.key then
            setCell(cell, relic.icon, nil, relicTooltip(relic))
            local number, words = sideOf(relic, 'gain')
            first, second, color = textOf(relic, 'name'), number .. ' ' .. words, '#60f860'
        elseif relic and relic.skipped then
            local lost = relic.skipped == 'lost'
            second = lost and say('perdida', 'lost') or say('pulada', 'skipped')
            setCell(cell, 0, '-', lost and say('Tudo ou Nada: você morreu.', 'All or Nothing: you died.') or '')
        else
            local at = math.ceil(need * slot / 3)
            local now = offered == slot
            second = now and say('escolha agora', 'pick it now') or build.forfeit and '' or say('com %d kills', 'at %d kills', at)
            color = now and '#60f860' or '#909090'
            setCell(cell, 0, now and '!' or '?', say('Com %d kills você escolhe 1 de 3 relíquias.\nUma relíquia é um bônus que vale até o fim da task.', 'At %d kills you pick 1 of 3 relics.\nA relic is a bonus that lasts until the task ends.', at))
        end
        label.first:setText(first)
        label.second:setText(second)
        label.second:setColor(color)
        label:setTooltip(cell:getTooltip())
    end

    -- the boss: awake, waiting, or what this task's will be
    local boss = build.boss
    if type(build.bosses) == 'table' then
        -- round 2: the blocks under the strip say it all
        boss = nil
    end
    local bossLines = {}
    local chestItem, chestTip = 0, ''
    if boss then
        chestItem = tonumber(boss.item) or 0
        local chestName = isPortuguese() and boss.chestName or boss.chestNameEn or boss.chestName
        chestTip = tr('Prêmio: %s', chestName or '')
        if boss.phase == 'awake' then
            bossLines[1] = tr('Boss: %s, acordado (%s)', boss.name or '', clock(boss.left))
        elseif boss.phase == 'waking' then
            bossLines[1] = tr('Boss: %s, acordando!', boss.name or '')
        else
            bossLines[1] = tr('Boss: %s, esperando', boss.name or '')
        end
        bossLines[2] = boss.where and tr('Fora de %s, na próxima kill.', boss.where) or tr('Prêmio: %s', chestName or '')
    elseif running and build.preview then
        local preview = build.preview
        chestItem = tonumber(preview.item) or 0
        local chestName = isPortuguese() and preview.chestName or preview.chestNameEn or preview.chestName
        -- every box it pays (preview.pays: the server's TaskArena.pays), not the first alone
        local names = {}
        for _, prize in ipairs(type(preview.pays) == 'table' and preview.pays or {}) do
            local name = isPortuguese() and prize.name or prize.nameEn or prize.name
            local count = tonumber(prize.count) or 1
            -- ("Caixa de Joias II" -> "Joias II": the line has room for two)
            names[#names + 1] = (count > 1 and (count .. 'x ') or '') .. (tostring(name or ''):gsub('^Caixa de ', ''):gsub(' Box', ''))
        end
        if #names > 0 then
            chestName = table.concat(names, ', ')
        end
        chestTip = say('Acabou a task, o boss espera você por 24 h.\nVença e ganhe a caixa: ela dá um item sorteado.', 'With the task done, the boss waits for you for 24 h.\nBeat it for the box: it gives an item at random.')
        if build.forfeit then
            bossLines[1] = say('Sem boss nesta task', 'No boss on this task')
            chestTip = say('Tudo ou Nada: você morreu.', 'All or Nothing: you died.')
        else
            bossLines[1] = say('Boss no fim: %s', 'Boss at the end: %s', preview.name or '')
            local many = #names > 1
            bossLines[2] = not isPortuguese() and 'Pays: ' .. chestName or many and tr('Paga caixas: ') .. chestName or tr('Paga: Caixa de ') .. (chestName:gsub('^Caixa de ', ''):gsub('^Caixa ', ''))
        end
    elseif type(build.bosses) == 'table' and #build.bosses > 0 then
        bossLines[1] = ''
    else
        -- (one line: the timed bonus may take the second)
        bossLines[1] = isPortuguese() and tr('Boss no fim') or 'Boss at the end'
        chestTip = tr('Boss: no fim da task, numa sala só sua.')
    end
    if build.bonus then
        local bonus = tr('Bônus: +%d%% vs %s (%s)', math.floor((tonumber(build.bonus.pct) or 0) * 100 + 0.5), build.bonus.monster or '', clock(build.bonus.left))
        if #bossLines < 2 then
            bossLines[#bossLines + 1] = bonus
        else
            chestTip = bonus .. '\n' .. chestTip
        end
    end
    setCell(widget.chest, chestItem, chestItem > 0 and '' or '?', chestTip)
    widget.bossText:setTooltip(chestTip)
    widget.bossText:setText(table.concat(bossLines, '\n'))

    if type(build.bosses) == 'table' then
        TaskBuild.setBosses(build.bosses)
    end

    -- the pick that waits
    if running and build.offer then
        widget.pick:setVisible(true)
        widget.pick:setText(tr('Escolher relíquia'))
        local offer = build.offer
        widget.pick.onClick = function()
            dismissed['free' .. offer.slot] = nil
            TaskBuild.showOffer(offer.slot, offer.choices, daily and daily.monster, 'free', offer.reroll)
        end
        if cardSlot == 'free' .. offer.slot and card and card:isVisible() then
            -- (bought or won with the card open, or a swap refused)
            setReroll(card, offer.slot, 'free', offer.reroll)
        end
        -- a fresh offer the card does not show yet (one made while the
        -- client was away): shown once, unless put off
        if cardSlot ~= 'free' .. offer.slot and not dismissed['free' .. offer.slot] and (not card or not card:isVisible()) then
            TaskBuild.showOffer(offer.slot, offer.choices, daily and daily.monster, 'free', offer.reroll)
        end
    else
        widget.pick:setVisible(false)
        if cardSlot and cardSlot:find('^free') then
            hideCard()
        end
    end

    -- a Linked Task's offer (its page draws the rest): the card, once
    local linked = build.linked
    local linkedOffer = linked and linked.offer
    if linkedOffer then
        local id = 'linked' .. linkedOffer.slot
        if cardSlot ~= id and not dismissed[id] and (not card or not card:isVisible()) then
            TaskBuild.showOffer(linkedOffer.slot, linkedOffer.choices, linked.monster, 'linked', linkedOffer.reroll)
        elseif cardSlot == id and card and card:isVisible() then
            setReroll(card, linkedOffer.slot, 'linked', linkedOffer.reroll)
        end
    elseif cardSlot and cardSlot:find('^linked') then
        hideCard()
    end
end

---What the Tasks window's Linked page may draw: the running Linked Task's
---relics, offer and next pick (nil without one), and a way to open its card.
function TaskBuild.linked()
    return lastBuild and lastBuild.linked
end

function TaskBuild.openLinkedOffer()
    local linked = lastBuild and lastBuild.linked
    if linked and linked.offer then
        dismissed['linked' .. linked.offer.slot] = nil
        TaskBuild.showOffer(linked.offer.slot, linked.offer.choices, linked.monster, 'linked', linked.offer.reroll)
    end
end

-- ---------------------------------------------------------------- the bosses


local function outfitOf(raw)
    raw = raw or {}
    return { type = raw[1] or 0, head = raw[2] or 0, body = raw[3] or 0, legs = raw[4] or 0, feet = raw[5] or 0, addons = raw[6] or 0, auxType = raw[7] or 0, mount = 0 }
end

-- a { pt, en } pair from the server (already Latin-1)
local function pair(value)
    if type(value) ~= 'table' then
        return tostring(value or '')
    end
    if not isPortuguese() and value[2] then
        return value[2]
    end
    return value[1] or ''
end

-- seconds gone since the bosses came
local function elapsed()
    return math.max(0, math.floor(g_clock.seconds() - bossesAt))
end

local function since(value)
    if value == nil then
        return nil
    end
    return math.max(0, (tonumber(value) or 0) - elapsed())
end

-- the most pressing boss for the tracker: a fight on, a room held, the line,
-- then the free task's
local ORDER = { fight = 1, prep = 1, won = 1, invite = 2, ready = 2, helping = 1, queue = 3, wait = 4 }
local function pressing()
    local best
    for _, boss in ipairs(bosses) do
        if not best or (ORDER[boss.phase] or 5) < (ORDER[best.phase] or 5) then
            best = boss
        end
    end
    return best
end

-- the button's text and what it sends, by the boss's state
local function action(boss)
    local phase = boss.phase
    if phase == 'queue' then
        return say('Sair da fila', 'Leave the queue'), { action = 'bossQueueLeave' }
    elseif phase == 'ready' then
        return say('Entrar (%s)', 'Go in (%s)', clock(since(boss.hold))), { action = 'bossGo', kind = boss.kind }
    elseif phase == 'invite' then
        return say('Chamando grupo', 'Calling the group'), nil
    elseif phase == 'won' then
        return say('Voltar agora', 'Back now'), { action = 'bossLeave' }
    elseif phase == 'prep' or phase == 'fight' or phase == 'helping' or boss.kind == 'help' then
        if g_clock.seconds() < confirmLeaveUntil then
            return say('Confirmar saída', 'Confirm leaving'), { action = 'bossLeave' }
        end
        return say('Sair da sala', 'Leave the room'), 'confirm'
    end
    return say('Enfrentar boss', 'Face the boss'), { action = 'bossGo', kind = boss.kind }
end

local function press(boss)
    local _, request = action(boss)
    if request == 'confirm' then
        confirmLeaveUntil = g_clock.seconds() + 3
        TaskBuild.refreshBosses()
        return
    end
    if request then
        confirmLeaveUntil = 0
        send(request)
    end
end

-- one line of state: the clock that matters now
local function stateLine(boss)
    local phase = boss.phase
    if phase == 'fight' then
        return say('Luta: %s', 'Fight: %s', clock(since(boss.fightLeft))) .. (boss.hp and tr(' · %d%%', boss.hp) or '')
    elseif phase == 'prep' then
        return say('Chega em %d s', 'Comes in %d s', since(boss.comes) or 0)
    elseif phase == 'won' then
        return say('Vencido! Volta em %d s', 'Beaten! Back in %d s', since(boss.back) or 0)
    elseif phase == 'invite' then
        return say('Chamando o grupo...', 'Calling the group...')
    elseif phase == 'ready' then
        return say('Sala reservada para você!', 'Your room is ready!')
    elseif phase == 'queue' then
        return say('Na fila: %dº', 'In the queue: #%d', tonumber(boss.place) or 1)
    elseif boss.kind == 'help' then
        return say('No grupo de %s', 'In %s\'s group', boss.owner or '')
    end
    return say('Espera %s · %d/%d tentativas', 'Waits %s · %d/%d tries', clock(since(boss.left)), tonumber(boss.triesLeft) or 0, tonumber(boss.tries) or 0)
end

local function tooltipOf(boss)
    local lines = { boss.name or '' }
    local title = isPortuguese() and boss.title or boss.titleEn or boss.title
    if title and title ~= '' then
        lines[1] = lines[1] .. ', ' .. title
    end
    for _, mechanic in ipairs(boss.mechanics or {}) do
        lines[#lines + 1] = '- ' .. pair(mechanic)
    end
    if boss.why and boss.phase == 'wait' then
        lines[#lines + 1] = boss.why
    end
    return table.concat(lines, '\n')
end

local function fillBlock(block, boss)
    local help = boss.kind == 'help'
    block.creature:setOutfit(outfitOf(boss.outfit))
    block.name:setText(boss.name or '')
    -- the task's difficulty beside the name: its skulls and word
    TaskTier.fill(block.chip, boss.degree)
    block.whose:setText(boss.kind == 'linked' and say('Boss da Linked Task', 'Boss of the Linked Task')
        or help and say('Boss do grupo de %s', 'Boss of %s\'s group', boss.owner or '') or say('Boss da task livre', 'Boss of the free task'))
    -- one line: what would lose him comes before the clock and the tries
    local line, color = stateLine(boss), '#c0c0c0'
    if boss.phase == 'wait' and not help then
        line = say('Espera %s, %d de %d tentativas', 'Waits %s, %d of %d tries', clock(since(boss.left)), tonumber(boss.triesLeft) or 0, tonumber(boss.tries) or 0)
        if boss.replacedBy then
            line, color = say('Some quando você acabar a task de %s', 'Gone when you end the %s task', boss.replacedBy), '#f7a55f'
        elseif boss.ton then
            line, color = say('Tudo ou Nada: se morrer, perde o boss', 'All or Nothing: die and he is gone'), '#f7a55f'
        end
    elseif boss.phase == 'ready' or boss.phase == 'won' then
        color = '#60f860'
    end
    block.line:setText(line)
    block.line:setColor(color)
    -- what he does, the bonus and the rules of the tries: the tooltip
    local tip = tooltipOf(boss)
    if boss.bpct then
        tip = tip .. '\n' .. tr('+%d%% de experiência e loot contra %s por %d min, para quem estiver na sala na vitória.', math.floor(boss.bpct * 100 + 0.5), boss.monster or '', tonumber(boss.bmin) or 0)
    end
    if not help then
        tip = tip .. '\n' .. tr('O boss espera 24 h desde o fim da task.')
            .. '\n' .. tr('Uma luta é uma tentativa (a morte do dono, o tempo ou sair da sala a gastam). Uma queda do servidor não conta.')
    end
    block:setTooltip(tip)
    -- what it pays
    block.pays:destroyChildren()
    for _, prize in ipairs(boss.pays or {}) do
        local cell = g_ui.createWidget('TaskBossPay', block.pays)
        local item = tonumber(prize.item) or 0
        cell.item:setItemId(item)
        cell.item:setVisible(item > 0)
        local count = tonumber(prize.count) or 1
        cell.count:setText(count > 1 and tostring(count) or '')
        local name = isPortuguese() and prize.name or prize.nameEn or prize.name
        if item == 0 then
            cell.count:setText('')
            -- (Hunt Points: how many)
            cell:setText(tostring(name or ''):match('%d+') or '')
        end
        cell:setTooltip((count > 1 and string.format('%dx %s', count, name or '') or (name or ''))
            .. (help and '\n' .. tr('O prêmio é do dono da task') or ''))
    end
    local text, request = action(boss)
    block.go:setText(text)
    block.go:setEnabled(request ~= nil)
    local seconds = tonumber(boss.seconds) or 0
    block.go:setTooltip(boss.phase == 'wait' and (boss.why or tr('Você e o grupo perto de você (quem aceitar) vão para uma sala só de vocês. Luta de %s. No fim, todos voltam para onde estavam.', clock(seconds))) or '')
    block.go.onClick = function()
        press(boss)
    end
end

local function ensureTracker()
    if tracker and not tracker:isDestroyed() then
        return tracker
    end
    local mapPanel = modules.game_interface and modules.game_interface.getMapPanel()
    if not mapPanel then
        return nil
    end
    tracker = g_ui.createWidget('TaskBossTracker', mapPanel)
    tracker:addAnchor(AnchorTop, 'parent', AnchorTop)
    tracker:addAnchor(AnchorRight, 'parent', AnchorRight)
    tracker:setMargin(8, 8, 0, 0)
    tracker:hide()
    return tracker
end

-- a boss's phases in its room: the boss bar carries its clock and exit
local ROOM = { fight = true, prep = true, won = true, helping = true }

-- the player is in a boss's room / a boss of his waits outside it
function TaskBuild.inRoom()
    return ROOM[(pressing() or {}).phase] == true
end

function TaskBuild.bossWaits()
    return #bosses > 0 and not TaskBuild.inRoom()
end

-- the pixels the boss's chip takes at the map's top right (0 when hidden):
-- the bar's corner notices sit under it (game_brevespanel)
function TaskBuild.cornerTaken()
    if tracker and not tracker:isDestroyed() and tracker:isVisible() then
        return tracker:getHeight() + tracker:getMarginTop()
    end
    -- in the room the chip is on the boss bar (onBossBar): under its line
    local bossBar = modules.game_bosses and modules.game_bosses.BossBar
    if bossBar and bossBar.isShown and bossBar.isShown() and ROOM[(pressing() or {}).phase] then
        return 60
    end
    return 0
end

local function placeNotices()
    local panel = modules.game_brevespanel
    if panel and panel.placeNotice then
        panel.placeNotice()
    end
end

local renderTrackerNow
local function renderTracker()
    renderTrackerNow()
    placeNotices()
end

-- In the boss's room the boss bar (game_bosses/bossbar.lua) already names it
-- and shows its health: the room's clock and its exit go on the bar's line
-- and the chip steps aside. True when the bar took them.
local function onBossBar(boss)
    local bossBar = modules.game_bosses and modules.game_bosses.BossBar
    if not bossBar or not bossBar.isShown or not bossBar.setRoom then
        return false
    end
    if not boss or not ROOM[boss.phase] or not bossBar.isShown() then
        bossBar.setRoom(nil)
        return false
    end
    local line = boss.phase == 'fight' and say('Luta: %s', 'Fight: %s', clock(since(boss.fightLeft))) or stateLine(boss)
    local text, request = action(boss)
    bossBar.setRoom(line, text, function()
        press(boss)
    end, request ~= nil)
    return true
end

renderTrackerNow = function()
    local boss = pressing()
    if onBossBar(boss) then
        if tracker and not tracker:isDestroyed() then
            tracker:hide()
        end
        return
    end
    local widget = (boss or tracker) and ensureTracker()
    if not widget then
        return
    end
    -- (while the "TASK COMPLETA" banner calls, it is the boss's place; the
    -- chip comes when it folds: taskcall.lua)
    if not boss or (TaskCall and TaskCall.isShown()) then
        widget:hide()
        return
    end
    widget.creature:setOutfit(outfitOf(boss.outfit))
    local more = #bosses > 1 and string.format(' (+%d)', #bosses - 1) or ''
    widget.name:setText((boss.name or '') .. more)
    TaskTier.fill(widget.chip, boss.degree, true)
    widget.chip:setMarginLeft(widget.name:getTextSize().width + 5)
    widget.chip:setVisible(boss.degree ~= nil)
    widget.line:setText(stateLine(boss))
    widget:setTooltip(tooltipOf(boss) .. '\n' .. say('Clique para abrir a janela de Tasks.', 'Click to open the Tasks window.'))
    local text, request = action(boss)
    widget.go:setText(boss.phase == 'wait' and say('Enfrentar', 'Face it') or text)
    widget.go:setEnabled(request ~= nil)
    -- as wide as its words (HUD kit: 8 padding, 32 creature, 8, text, 12, button, 8)
    local words = math.max(widget.name:getTextSize().width + (boss.degree and 5 + widget.chip:getWidth() or 0), widget.line:getTextSize().width)
    widget:setWidth(48 + words + 12 + widget.go:getWidth() + 8)
    -- under the boss bar or a minigame's HUD when they would meet
    TaskTier.corner(widget, true)
    widget.go.onClick = function()
        press(boss)
    end
    widget.onClick = function()
        local tasks = modules.game_hunttasks
        if tasks and tasks.openSection then
            tasks.openSection('tasks')
        elseif tasks and tasks.show then
            tasks.show()
        end
    end
    widget:show()
end

-- one block per boss of `list` in `panel`, under the widget `above`; `made`
-- keeps them between two calls. Returns the last one
local function stackBlocks(made, list, panel, above)
    while #made > #list do
        table.remove(made):destroy()
    end
    for index, boss in ipairs(list) do
        local block = made[index]
        if not block or block:isDestroyed() then
            block = g_ui.createWidget('TaskBossBlock', panel)
            block:setId('taskBossBlock' .. index)
            block:addAnchor(AnchorLeft, 'parent', AnchorLeft)
            block:addAnchor(AnchorRight, 'parent', AnchorRight)
            block:setMarginTop(STRIP_GAP)
            made[index] = block
        end
        block:removeAnchor(AnchorTop)
        block:addAnchor(AnchorTop, above:getId(), AnchorBottom)
        fillBlock(block, boss)
        above = block
    end
    return above
end

-- the bosses the Linked Tasks tab shows: the Linked Task's own
local function linkedBosses()
    local list = {}
    for _, boss in ipairs(bosses) do
        if boss.kind == 'linked' then
            list[#list + 1] = boss
        end
    end
    return list
end

---The Linked Tasks tab shows its step (with the boss under it) or the whole
---list of steps (hunttasks.lua: showTrailList).
function TaskBuild.showTrailBlocks()
    local current = window and window.trailPanel and window.trailPanel.current
    for _, block in ipairs(trailBlocks) do
        if current and not block:isDestroyed() then
            block:setVisible(current:isExplicitlyVisible())
        end
    end
end

-- the blocks under the strip, one per boss; the window grows with them
local function renderBlocks()
    if not window or not strip or strip:isDestroyed() then
        return
    end
    local panel = window.tasksPanel
    local above = stackBlocks(blocks, bosses, panel, strip)
    stackBlocks(trailBlocks, linkedBosses(), window.trailPanel, window.trailPanel.current)
    TaskBuild.showTrailBlocks()
    if panel.streakTitle then
        panel.streakTitle:removeAnchor(AnchorTop)
        panel.streakTitle:addAnchor(AnchorTop, above:getId(), AnchorBottom)
    end
    TaskBuild.fitWindow()
end

-- the clocks count down here between the server's messages
local function startCycle()
    if bossCycle then
        return
    end
    bossCycle = cycleEvent(function()
        if #bosses == 0 then
            removeEvent(bossCycle)
            bossCycle = nil
            return
        end
        TaskBuild.refreshBosses()
    end, 1000)
end

function TaskBuild.refreshBosses()
    renderTracker()
    if window and window:isVisible() then
        for index, boss in ipairs(bosses) do
            if blocks[index] and not blocks[index]:isDestroyed() then
                fillBlock(blocks[index], boss)
            end
        end
        for index, boss in ipairs(linkedBosses()) do
            if trailBlocks[index] and not trailBlocks[index]:isDestroyed() then
                fillBlock(trailBlocks[index], boss)
            end
        end
    end
end

function TaskBuild.setBosses(list)
    bosses = type(list) == 'table' and list or {}
    bossesAt = g_clock.seconds()
    if TaskCall then
        TaskCall.onBosses(bosses)
    end
    renderBlocks()
    renderTracker()
    if #bosses > 0 then
        startCycle()
    end
end

---For another tracker over the map (the Tasks' own): one line per boss.
function TaskBuild.trackerLines()
    local lines = {}
    for _, boss in ipairs(bosses) do
        lines[#lines + 1] = string.format('%s: %s', boss.name or '', stateLine(boss))
    end
    return lines
end

-- ---------------------------------------------------------------- messages

TaskBuild.handlers = {}

function TaskBuild.handlers.relicOffer(data)
    local kind = data.kind == 'linked' and 'linked' or 'free'
    dismissed[kind .. (tonumber(data.slot) or 0)] = nil
    TaskBuild.showOffer(tonumber(data.slot) or 1, data.choices, data.monster, kind, data.reroll)
end

function TaskBuild.handlers.taskBoss(data)
    local notifications = modules.game_notifications
    local banner = notifications and notifications.showTaskBanner
    if data.phase == 'call' then
        -- the big banner (taskcall.lua), with the task's result
        TaskCall.show(data)
        return
    end
    if data.phase == 'ready' and data.call and data.name then
        -- (a server that calls: its banner follows in a moment)
        return
    end
    if data.phase == 'ready' and banner then
        if data.name then
            -- (two lines at most: a third went up under the title)
            banner(tr('Boss da task esperando!'), data.name .. tr(' espera 24 h: clique em Enfrentar boss.'))
        else
            banner(tr('Sala de boss livre!'), tr('Clique em Entrar em até %d s.', tonumber(data.secs) or 60))
        end
    elseif data.phase == 'won' and TaskCall.showWon(data) then
        -- the big banner with the boss and its skulls (taskcall.lua)
        return
    elseif data.phase == 'won' and banner then
        banner(tr('Boss da task derrotado!'), tr('O prêmio é seu, e o bônus contra o monstro.'))
    elseif data.phase == 'lost' and banner and data.waits and data.name then
        -- (a fight lost, or a death: he is still there)
        banner(say('O boss ainda espera você!', 'The boss still waits for you!'),
            say('%s: %d de %d tentativas. Clique em Enfrentar boss.', '%s: %d of %d tries. Click Face the boss.',
                data.name, tonumber(data.triesLeft) or 0, tonumber(data.tries) or 0))
    elseif data.phase == 'lost' and banner and data.text then
        banner(tr('Boss da task'), data.text)
    end
    -- (the state follows from the server)
end

-- a task's result with no boss to call (Tudo ou Nada, no boss for it): the
-- banner's right side alone
function TaskBuild.handlers.taskResult(data)
    TaskCall.show({ result = data.result })
end

-- the bosses alone: the tracker over the map, the window closed or open
function TaskBuild.handlers.bossStatus(data)
    TaskBuild.setBosses(data.bosses)
end

-- ---------------------------------------------------------------- lifecycle

function TaskBuild.init(taskWindow, sender)
    window = taskWindow
    sendFn = sender
    g_ui.importStyle('taskboss')
    TaskCall.init(sender)
end

function TaskBuild.reset()
    TaskCall.reset()
    hideCard()
    dismissed = {}
    lastBuild = nil
    bosses = {}
    confirmLeaveUntil = 0
    if bossCycle then
        removeEvent(bossCycle)
        bossCycle = nil
    end
    if tracker and not tracker:isDestroyed() then
        tracker:hide()
    end
end

function TaskBuild.terminate()
    TaskCall.terminate()
    if card and not card:isDestroyed() then
        card:destroy()
    end
    card = nil
    if bossCycle then
        removeEvent(bossCycle)
        bossCycle = nil
    end
    for _, block in ipairs(blocks) do
        if not block:isDestroyed() then
            block:destroy()
        end
    end
    blocks = {}
    for _, block in ipairs(trailBlocks) do
        if not block:isDestroyed() then
            block:destroy()
        end
    end
    trailBlocks = {}
    if tracker and not tracker:isDestroyed() then
        tracker:destroy()
    end
    tracker = nil
    if strip and not strip:isDestroyed() then
        strip:destroy()
    end
    strip = nil
    window, sendFn = nil, nil
end
