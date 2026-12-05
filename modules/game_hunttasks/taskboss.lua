-- The free task's hunt build and boss (the server's
-- data-otservbr-global/scripts/hunt_tasks/08_boss.lua, the Tasks opcode 122):
--   - the strip under the free task's card: the two relics held (or the
--     places still to come), the next pick, the boss this task will wake or
--     the one waiting, and the timed bonus a boss paid
--   - the relic offer: a card over the top of the map with three relics,
--     Pular and Depois. It never takes the focus and lets the hunt go on;
--     "Depois" leaves the pick in the strip's "Escolher relíquia" button
-- The server sends `state.build` with the state, `relicOffer` when an offer
-- is made and `taskBoss` when the boss wakes, leaves or falls. The relics'
-- texts come in both languages from the server, with their rolled numbers
-- in them (one gain line, one cost line) and a quality (`q` 1 to 3: Comum,
-- Polida, Radiante; none for a relic with fixed numbers) that colours the
-- option's frame. An offer has a `kind`: "free" or "linked" (a Linked Task's,
-- `state.build.linked`); the pick goes back with it.

TaskBuild = {}

local window
local sendFn
local strip
local card
local cardSlot -- the offer the card shows ("free1", "linked2"...)
local dismissed = {} -- kind .. slot -> true: "Depois" for that offer of this task
local lastBuild

local STRIP_GAP = 8
-- how much taller the Tasks tab is with the strip (hunttasks.lua: selectTab)
TaskBuild.extraHeight = 66 + STRIP_GAP

local CHEST_ITEMS = { 2469, 2472, 7160, 24875 }

-- a relic's quality: its frame and its word (the kit's tier colours,
-- game_mythos: grey, blue, gold)
local QUALITY_COLORS = { '#909090', '#4f8fe8', '#e2a443' }
local QUALITY_FRAMES = { '#585858', '#4f8fe8', '#e2a443' }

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
    local what = kind == 'linked' and 'Linked Task' or 'task'
    widget.title:setText(tr('Relíquia da %s%s (%d/3): escolha uma', what, monster and (' de ' .. monster) or '', slot))
    widget.options:destroyChildren()
    for _, relic in ipairs(choices) do
        local option = g_ui.createWidget('TaskRelicOption', widget.options)
        option.item:setItemId(tonumber(relic.icon) or 0)
        option.name:setText(textOf(relic, 'name'))
        option.gain:setText(signed('+ ', textOf(relic, 'gain')))
        option.cost:setText(signed('- ', textOf(relic, 'cost')))
        local q = tonumber(relic.q)
        option.quality:setText(q and textOf(relic, 'quality') or '')
        option.quality:setColor(QUALITY_COLORS[q or 1] or QUALITY_COLORS[1])
        option:setBorderColor(QUALITY_FRAMES[q or 1] or QUALITY_FRAMES[1])
        option:setTooltip(relicTooltip(relic))
        local key = relic.key
        option.onClick = function()
            pick(slot, key, kind)
        end
    end
    widget.skip:setText(tr('Pular'))
    widget.skip:setTooltip(tr('Ficar sem relíquia desta vez.'))
    widget.skip.onClick = function()
        pick(slot, 'skip', kind)
    end
    widget.later:setText(tr('Depois'))
    widget.later:setTooltip(tr('Fechar e escolher depois, na janela de Tasks (até a task acabar).'))
    widget.later.onClick = function()
        dismissed[kind .. slot] = true
        hideCard()
    end
    widget.note:setText(tr('Vale até o fim da task.'))
    widget:show()
    widget:raise()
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
    widget.title:setText(tr('Relíquias e chefe da task livre'))
    widget.title:setTooltip(tr('Em 1/3 e 2/3 das kills da task livre: três relíquias sorteadas, escolha uma (ou pule). Cada uma dá e cobra, e vale até o fim da task.\nCom a task completa, o chefe dela acorda ao seu lado: derrote-o para ganhar um baú e um bônus contra o monstro.\nQuem ignora tudo isso não perde nada.'))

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
        lines[1] = tr('Relíquias: na próxima task livre, em 1/3 e 2/3 das kills.')
    else
        lines[1] = #names > 0 and tr('Relíquias: %s', table.concat(names, ', ')) or tr('Relíquias: nenhuma ainda')
        if build.forfeit then
            lines[2] = tr('Tudo ou Nada: você morreu; esta task fica sem chefe.')
        elseif build.offer then
            lines[2] = tr('Uma escolha espera por você.')
        elseif build.nextAt then
            lines[2] = tr('Próxima escolha: %d kills (%d/%d).', build.nextAt, daily.kills or 0, daily.need or 0)
        end
    end
    widget.relicText:setText(table.concat(lines, '\n'))

    -- the boss: awake, waiting, or what this task's will be
    local boss = build.boss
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
        chestTip = tr('O baú que o chefe desta task paga, com as relíquias de agora.')
        bossLines[1] = build.forfeit and tr('Sem chefe nesta task') or tr('Chefe ao fim: %s', preview.name or '')
        bossLines[2] = not build.forfeit and tr('Prêmio: %s', chestName or '') or nil
    else
        -- (one line: the timed bonus may take the second)
        bossLines[1] = tr('Chefe: acorda no fim da task.')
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
    if data.phase == 'waking' and banner then
        banner(tr('Chefe da task acordando!'), tr('Em %d s, ao seu lado. Área protegida adia.', tonumber(data.secs) or 0))
    elseif data.phase == 'won' and banner then
        banner(tr('Chefe da task derrotado!'), tr('Baú e bônus contra o monstro.'))
    end
    -- (the state follows from the server)
end

-- ---------------------------------------------------------------- lifecycle

function TaskBuild.init(taskWindow, sender)
    window = taskWindow
    sendFn = sender
    g_ui.importStyle('taskboss')
end

function TaskBuild.reset()
    hideCard()
    dismissed = {}
    lastBuild = nil
end

function TaskBuild.terminate()
    if card and not card:isDestroyed() then
        card:destroy()
    end
    card = nil
    if strip and not strip:isDestroyed() then
        strip:destroy()
    end
    strip = nil
    window, sendFn = nil, nil
end
