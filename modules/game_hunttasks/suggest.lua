-- The suggestion of a free task (round 4, the owner 2026-12-06: "se matar
-- mais de 5 bichos, fazer sugestão, ou fazer ficar mais fácil escolher").
-- The server (hunt_tasks/11_suggest.lua) sends opcode 122 `suggest` when a
-- character with a free task to take and none running kills 5 of one task
-- monster in a few minutes: a card over the top of the map, the relic
-- offer's place and look, never modal and never focused, that waits while
-- another card or the "TASK COMPLETA" banner is on screen, and never covers
-- a fight: it comes once he has no target and took no damage for CALM ms,
-- and steps aside (waiting again) if one starts. Normal is
-- picked, the "Sugerido" tag as on the window's cards; Pegar task starts it
-- with the kills made (`suggestTake`), Agora não silences that monster for
-- the day (`suggestNo`, the third of a day all of them).

TaskSuggest = {}

local card
local sendFn
local waiting -- the offer not shown yet (another card was up)
local current -- the offer shown
local picked = 'normal'
local waitEvent
local lastFight = 0 -- g_clock.millis() of the last target or damage seen
local CALM = 4000

local function latin1(text)
    return (tostring(text):gsub('[\194\195][\128-\191]', function(pair)
        local a, b = pair:byte(1, 2)
        return string.char((a - 194) * 64 + b)
    end))
end

local function say(pt, en, ...)
    return TaskCall.say(pt, en, ...)
end

local function outfitOf(raw)
    raw = raw or {}
    return { type = raw[1] or 0, head = raw[2] or 0, body = raw[3] or 0, legs = raw[4] or 0, feet = raw[5] or 0, addons = raw[6] or 0, auxType = raw[7] or 0, mount = 0 }
end

local function levelsOf(offer, key)
    return TaskTier.levelsText(offer.results, key, offer.choice and offer.choice.level, offer.cut ~= nil)
end

local function degreeOf(offer, key)
    for _, degree in ipairs(offer.degrees or {}) do
        if degree.key == key then
            return degree
        end
    end
end

-- Normal under the monster's level, Difícil at about it, Insano well over
local function suggested(offer)
    local player = g_game.getLocalPlayer()
    local mine = player and player:getLevel() or 0
    local level = tonumber(offer.choice and offer.choice.level) or 0
    local key = level <= 0 and 'normal' or mine < level * 0.9 and 'normal' or mine < level * 1.3 and 'heroic' or 'mythic'
    while key ~= 'normal' do
        local degree = degreeOf(offer, key)
        if degree and degree.open ~= false then
            break
        end
        key = key == 'mythic' and 'heroic' or 'normal'
    end
    return key
end

local function otherCardUp()
    local map = modules.game_interface and modules.game_interface.getMapPanel()
    if TaskCall and TaskCall.isShown() then
        return true
    end
    for _, child in ipairs(map and map:getChildren() or {}) do
        if child:isVisible() and child:getStyleName() == 'TaskRelicCard' then
            return true
        end
    end
    return false
end

local function fighting()
    if g_game.isAttacking() then
        lastFight = g_clock.millis()
    end
    return lastFight > 0 and g_clock.millis() - lastFight < CALM
end

local function ensureCard()
    if card and not card:isDestroyed() then
        return card
    end
    local map = modules.game_interface and modules.game_interface.getMapPanel()
    if not map then
        return nil
    end
    card = g_ui.createWidget('TaskSuggestCard', map)
    card:addAnchor(AnchorTop, 'parent', AnchorTop)
    card:addAnchor(AnchorHorizontalCenter, 'parent', AnchorHorizontalCenter)
    card:setMarginTop(66)
    card:hide()
    return card
end

function TaskSuggest.hide()
    current = nil
    if card and not card:isDestroyed() then
        card:hide()
    end
end

local function renderInfo()
    local offer = current
    local choice = offer.choice or {}
    local degree = degreeOf(offer, picked) or {}
    local by = type(choice.pointsBy) == 'table' and choice.pointsBy or {}
    local seconds
    if degree.time and choice.secs then
        -- (as the server's HuntTask.dailySeconds: never under the least, no most)
        seconds = math.floor(math.max(tonumber(offer.paceMin) or 0, choice.secs * degree.time) / 300 + 0.5) * 300
    end
    local levels = levelsOf(offer, picked)
    card.info:setText(say('%d kills%s: +%d Hunt Points', '%d kills%s: +%d Hunt Points', tonumber(choice.need) or 0,
        seconds and say(' em %d min', ' in %d min', math.floor(seconds / 60)) or '', tonumber(by[picked]) or tonumber(choice.points) or 0)
        .. (levels ~= '' and say(' e ', ' and ') .. levels or ''))
    card.take:setText(say('Pegar task', 'Take the task'))
    for _, button in ipairs(card.tiers:getChildren()) do
        button:setChecked(button.tierKey == picked)
    end
end

local function show(offer)
    local widget = ensureCard()
    if not widget then
        return
    end
    current = offer
    local choice = offer.choice or {}
    widget.creature:setOutfit(outfitOf(choice.outfit))
    widget.title:setText(say('Você já matou %d %s. Pegar a task?', 'You have killed %d %s. Take the task?', tonumber(offer.kills) or 5, choice.many or choice.label or offer.monster or ''))
    local tip = suggested(offer)
    picked = 'normal'
    widget.tiers:destroyChildren()
    widget.tag:setText(say('Sugerido', 'Suggested'))
    for index, key in ipairs(TaskTier.KEYS) do
        local degree = degreeOf(offer, key)
        local button = g_ui.createWidget('TaskSuggestTier', widget.tiers)
        button.tierKey = key
        TaskTier.fill(button.chip, key)
        if tip == key then
            -- (the tag over this one's place in the row)
            widget.tag:setMarginLeft(8 + (index - 1) * 116)
        end
        if degree and degree.open == false then
            button:setEnabled(false)
            button:setTooltip(say('Abre no level %d', 'Opens at level %d', degree.minLevel or 0))
        else
            button.onClick = function()
                picked = key
                renderInfo()
            end
        end
    end
    widget.take.onClick = function()
        if sendFn and current then
            sendFn({ action = 'suggestTake', monster = current.monster, degree = picked })
        end
        TaskSuggest.hide()
    end
    widget.no:setText(say('Agora não', 'Not now'))
    widget.no:setTooltip(say('Não sugerir este monstro hoje.', 'Do not suggest this monster today.'))
    widget.no.onClick = function()
        if sendFn and current then
            sendFn({ action = 'suggestNo', monster = current.monster })
        end
        TaskSuggest.hide()
    end
    widget.note:setText(say('As %d kills já contam.', 'The %d kills count already.', tonumber(offer.kills) or 5))
    renderInfo()
    widget:show()
    widget:raise()
    -- (beside the task's tracker, never over it)
    TaskTier.placeCard(widget)
end

-- once a second while an offer waits or shows: it shows in a quiet moment,
-- and goes back to waiting when a fight starts
local function watch()
    waitEvent = nil
    if current and (g_game.isAttacking() or fighting()) then
        waiting = waiting or current
        TaskSuggest.hide()
    elseif waiting and not otherCardUp() and not fighting() then
        local offer = waiting
        waiting = nil
        show(offer)
    end
    if waiting or current then
        waitEvent = scheduleEvent(watch, 1000)
    end
end

local function onHealthChange(_, health, _, before)
    if (waiting or current) and before and health < before then
        lastFight = g_clock.millis()
    end
end

function TaskSuggest.onOffer(data)
    if type(data) ~= 'table' or type(data.choice) ~= 'table' then
        return
    end
    waiting = data
    if waitEvent then
        removeEvent(waitEvent)
    end
    -- (the kill that brought it is the fight still on)
    lastFight = g_clock.millis()
    watch()
end

-- a free task was taken (any way): the card has no reason to stay
function TaskSuggest.onState(state)
    if (current or waiting) and state and state.daily and not state.daily.done then
        waiting = nil
        TaskSuggest.hide()
    end
end

function TaskSuggest.init(sender)
    sendFn = sender
    g_ui.importStyle('suggest')
    connect(LocalPlayer, { onHealthChange = onHealthChange })
end

function TaskSuggest.reset()
    waiting = nil
    if waitEvent then
        removeEvent(waitEvent)
        waitEvent = nil
    end
    TaskSuggest.hide()
end

function TaskSuggest.terminate()
    TaskSuggest.reset()
    disconnect(LocalPlayer, { onHealthChange = onHealthChange })
    if card and not card:isDestroyed() then
        card:destroy()
    end
    card, sendFn = nil, nil
end
