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
--     pays, tries and the 24 h, "Enfrentar chefe"), and the tracker over the
--     map with the same button, shown while a boss waits or a fight is on
-- The server sends `state.build` with the state, `relicOffer` when an offer
-- is made, `taskBoss` when a boss waits, is won or lost, and `bossStatus`
-- (the bosses alone, for the tracker, with the window never opened). The
-- relics' and bosses' texts come in both languages from the server, the
-- relics with their rolled numbers in them (one gain line, one cost line)
-- and a quality (`q` 1 to 3: Comum, Polida, Radiante; none for a relic with
-- fixed numbers) that colours the option's frame. An offer has a `kind`:
-- "free" or "linked" (a Linked Task's, `state.build.linked`); the pick goes
-- back with it.

TaskBuild = {}

local window
local sendFn
local strip
local card
local cardSlot -- the offer the card shows ("free1", "linked2"...)
local dismissed = {} -- kind .. slot -> true: "Depois" for that offer of this task
local lastBuild

local STRIP_GAP = 8
local BLOCK_HEIGHT = 118
local STRIP_HEIGHT = 66 + STRIP_GAP
-- how much taller the Tasks tab is with the strip and the bosses' blocks
-- (hunttasks.lua: selectTab reads it; renderBosses changes it)
TaskBuild.extraHeight = STRIP_HEIGHT

local blocks = {} -- the boss blocks under the strip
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

function TaskBuild.showOffer(slot, choices, monster, kind)
    if type(choices) ~= 'table' or #choices == 0 then
        return
    end
    local widget = ensureCard()
    if not widget then
        return
    end
    kind = kind == 'linked' and 'linked' or 'free'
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
    widget:setVisible(build ~= nil)
    if not build then
        return
    end
    local running = daily and not daily.done and build.relics ~= nil
    if not running then
        for id in pairs(dismissed) do
            if id:find('^free') then
                dismissed[id] = nil
            end
        end
    end
    widget.title:setText(isPortuguese() and tr('Relíquias e chefe') or 'Relics and boss')
    widget.title:setTooltip(tr('Em 1/3 e 2/3 das kills da task livre: três relíquias sorteadas, escolha uma (ou pule). Cada uma dá e cobra, e vale até o fim da task.\nCom a task completa, o chefe dela espera 24 h: clique em Enfrentar chefe quando quiser, vá com seu grupo para uma sala só de vocês e volte para onde estava.\nQuem ignora tudo isso não perde nada.'))

    -- the relics held, or the places still to come
    local held = {}
    for _, relic in ipairs(build.relics or {}) do
        held[relic.slot] = relic
    end
    local names = {}
    for slot = 1, 2 do
        local cell = widget['relic' .. slot]
        local relic = held[slot]
        if relic and relic.key then
            setCell(cell, relic.icon, nil, relicTooltip(relic))
            names[#names + 1] = textOf(relic, 'name')
        elseif relic and relic.skipped == 'lost' then
            setCell(cell, 0, 'x', tr('Perdida (Tudo ou Nada)'))
        elseif relic and relic.skipped then
            setCell(cell, 0, '-', tr('Pulada'))
        else
            setCell(cell, 0, slot == 1 and '1/3' or '2/3', tr('A relíquia de %s das kills', slot == 1 and '1/3' or '2/3'))
        end
    end
    local lines = {}
    if not running then
        lines[1] = ''
    else
        lines[1] = table.concat(names, ', ')
        if build.forfeit then
            lines[#lines + 1] = tr('Tudo ou Nada: você morreu; esta task fica sem chefe.')
        elseif build.offer then
            -- (the button at the right says it)
        elseif build.nextAt then
            lines[#lines + 1] = isPortuguese() and tr('Próxima: %d kills', build.nextAt) or string.format('Next: %d kills', build.nextAt)
        end
    end
    if lines[1] == '' then
        table.remove(lines, 1)
    end
    widget.relicText:setText(table.concat(lines, '\n'))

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
            bossLines[1] = tr('Chefe: %s, acordado (%s)', boss.name or '', clock(boss.left))
        elseif boss.phase == 'waking' then
            bossLines[1] = tr('Chefe: %s, acordando!', boss.name or '')
        else
            bossLines[1] = tr('Chefe: %s, esperando', boss.name or '')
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
        chestTip = tr('Caixas que o chefe desta task paga, com as relíquias de agora: %s.', chestName or '')
        bossLines[1] = build.forfeit and tr('Sem chefe nesta task') or (preview.name or '')
        bossLines[2] = not build.forfeit and (chestName or '') or nil
    elseif type(build.bosses) == 'table' and #build.bosses > 0 then
        bossLines[1] = ''
    else
        -- (one line: the timed bonus may take the second)
        bossLines[1] = isPortuguese() and tr('Chefe no fim') or 'Boss at the end'
        chestTip = tr('Chefe: no fim da task, numa sala só sua.')
    end
    if build.bonus then
        local bonus = tr('Bônus: +%d%% vs %s (%s)', math.floor((tonumber(build.bonus.pct) or 0) * 100 + 0.5), build.bonus.monster or '', clock(build.bonus.left))
        if #bossLines < 2 then
            bossLines[#bossLines + 1] = bonus
        else
            widget.bossText:setTooltip(bonus)
        end
    end
    setCell(widget.chest, chestItem, chestItem > 0 and '' or '?', chestTip)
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
            TaskBuild.showOffer(offer.slot, offer.choices, daily and daily.monster, 'free')
        end
        -- a fresh offer the card does not show yet (one made while the
        -- client was away): shown once, unless put off
        if cardSlot ~= 'free' .. offer.slot and not dismissed['free' .. offer.slot] and (not card or not card:isVisible()) then
            TaskBuild.showOffer(offer.slot, offer.choices, daily and daily.monster, 'free')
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
            TaskBuild.showOffer(linkedOffer.slot, linkedOffer.choices, linked.monster, 'linked')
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
        TaskBuild.showOffer(linked.offer.slot, linked.offer.choices, linked.monster, 'linked')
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
    return say('Enfrentar chefe', 'Face the boss'), { action = 'bossGo', kind = boss.kind }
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
    local kindName = boss.kind == 'linked' and tr('Chefe da Linked Task') or boss.kind == 'help' and tr('Chefe do grupo') or tr('Chefe da task livre')
    block.header:setText(kindName .. tr(': %s', boss.monster or ''))
    block.creature:setOutfit(outfitOf(boss.outfit))
    block.name:setText(boss.name or '')
    -- the task's difficulty beside the name: its skulls and word
    TaskTier.fill(block.chip, boss.degree)
    block.chip:setMarginLeft(block.name:getTextSize().width + 8)
    local title = isPortuguese() and boss.title or boss.titleEn or boss.title
    block.title:setText(title or '')
    -- each mechanic by its name and what to do ("Onda: fique na fresta sem
    -- névoa"), one after the other: a roster boss has up to seven, and its
    -- whole lines are the tooltip
    local does, names, seen = {}, {}, {}
    for _, mechanic in ipairs(boss.mechanics or {}) do
        local line = pair(mechanic)
        local name, rest = line:match('^(.-):%s*(.*)$')
        if name and rest ~= '' then
            line = name .. ': ' .. (rest:match('.*;%s*(.-)$') or rest)
        end
        does[#does + 1] = (line:gsub('%.%s*$', ''))
        -- (the twist's "Insano - Ovos" is the ability Ovos: once; a server
        -- of before says "Mythos - Ovos")
        local short = name or line
        local bare = short:gsub('^Mythos %- ', ''):gsub('^Insano %- ', ''):gsub('^Insane %- ', '')
        if not seen[bare] then
            seen[bare] = true
            names[#names + 1] = short
        end
    end
    local note = ''
    if boss.replacedBy and boss.phase == 'wait' then
        note = '\n' .. tr('Ao completar a task de %s, o chefe dela toma este lugar.', boss.replacedBy)
    elseif boss.ton then
        note = '\n' .. tr('Tudo ou Nada: morrer antes de vencê-lo o perde.')
    end
    block.does:setText(table.concat(does, ' \183 ') .. note)
    -- a kit of five or six abilities and its phases runs past the block:
    -- then only their names (the whole lines stay in the tooltip)
    if block.does:getHeight() > 0 and block.does:getTextSize().height > block.does:getHeight() then
        block.does:setText(table.concat(names, ' \183 ') .. note)
    end
    block.does:setTooltip(tooltipOf(boss))
    -- what it pays
    block.side.paysLabel:setText(boss.kind == 'help' and tr('O prêmio é do dono da task') or tr('Paga ao dono da task:'))
    block.side.pays:destroyChildren()
    for _, prize in ipairs(boss.pays or {}) do
        local cell = g_ui.createWidget('TaskBossPay', block.side.pays)
        local item = tonumber(prize.item) or 0
        cell.item:setItemId(item)
        cell.item:setVisible(item > 0)
        local count = tonumber(prize.count) or 1
        cell.count:setText(count > 1 and tostring(count) or '')
        local name = isPortuguese() and prize.name or prize.nameEn or prize.name
        if item == 0 then
            cell.count:setText('')
            cell:setText(tr('HP'))
        end
        cell:setTooltip(count > 1 and string.format('%dx %s', count, name or '') or (name or ''))
    end
    if boss.bpct then
        block.side.bonus:setText(tr('+%d%% xp e loot, %d min', math.floor(boss.bpct * 100 + 0.5), tonumber(boss.bmin) or 0))
        block.side.bonus:setTooltip(tr('+%d%% de experiência e loot contra %s por %d min, para quem estiver na sala na vitória.', math.floor(boss.bpct * 100 + 0.5), boss.monster or '', tonumber(boss.bmin) or 0))
    else
        block.side.bonus:setText('')
    end
    if boss.kind == 'help' or not boss.tries then
        block.side.tries:setText(boss.kind == 'help' and tr('Dono: %s', boss.owner or '') or tr('Vencido!'))
        block.side.left:setText(stateLine(boss))
    else
        block.side.tries:setText(tr('Tentativas: %d de %d', tonumber(boss.triesLeft) or 0, tonumber(boss.tries) or 0))
        block.side.left:setText(boss.phase == 'wait' and tr('Espera: %s', clock(since(boss.left))) or stateLine(boss))
        block.side.tries:setTooltip(tr('Uma luta é uma tentativa (a morte do dono, o tempo ou sair da sala a gastam). Uma queda do servidor não conta.'))
        block.side.left:setTooltip(tr('O chefe espera 24 h desde o fim da task.'))
    end
    local text, request = action(boss)
    block.side.go:setText(text)
    block.side.go:setEnabled(request ~= nil)
    local seconds = tonumber(boss.seconds) or 0
    block.side.go:setTooltip(boss.phase == 'wait' and (boss.why or tr('Você e o grupo perto de você (quem aceitar) vão para uma sala só de vocês. Luta de %s. No fim, todos voltam para onde estavam.', clock(seconds))) or '')
    block.side.go.onClick = function()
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

-- the blocks under the strip, one per boss; the Tasks tab grows with them
local function renderBlocks()
    if not window or not strip or strip:isDestroyed() then
        return
    end
    local panel = window.tasksPanel
    while #blocks > #bosses do
        table.remove(blocks):destroy()
    end
    local above = strip
    for index, boss in ipairs(bosses) do
        local block = blocks[index]
        if not block or block:isDestroyed() then
            block = g_ui.createWidget('TaskBossBlock', panel)
            block:setId('taskBossBlock' .. index)
            block:addAnchor(AnchorLeft, 'parent', AnchorLeft)
            block:addAnchor(AnchorRight, 'parent', AnchorRight)
            block:setMarginTop(STRIP_GAP)
            blocks[index] = block
        end
        block:removeAnchor(AnchorTop)
        block:addAnchor(AnchorTop, above:getId(), AnchorBottom)
        fillBlock(block, boss)
        above = block
    end
    if panel.streakTitle then
        panel.streakTitle:removeAnchor(AnchorTop)
        panel.streakTitle:addAnchor(AnchorTop, above:getId(), AnchorBottom)
    end
    local extra = STRIP_HEIGHT + #bosses * (BLOCK_HEIGHT + STRIP_GAP)
    if extra ~= TaskBuild.extraHeight then
        local delta = extra - TaskBuild.extraHeight
        TaskBuild.extraHeight = extra
        if window.tasksPanel:isVisible() then
            window:setHeight(window:getHeight() + delta)
        end
    end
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
    TaskBuild.showOffer(tonumber(data.slot) or 1, data.choices, data.monster, kind)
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
            banner(tr('Chefe da task esperando!'), data.name .. tr(' espera 24 h: clique em Enfrentar chefe.'))
        else
            banner(tr('Sala de chefe livre!'), tr('Clique em Entrar em até %d s.', tonumber(data.secs) or 60))
        end
    elseif data.phase == 'won' and TaskCall.showWon(data) then
        -- the big banner with the boss and its skulls (taskcall.lua)
        return
    elseif data.phase == 'won' and banner then
        banner(tr('Chefe da task derrotado!'), tr('O prêmio é seu, e o bônus contra o monstro.'))
    elseif data.phase == 'lost' and banner and data.text then
        banner(tr('Chefe da task'), data.text)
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
