-- The promotion card: at level 20 with the base vocation still, a card at the
-- map's top right says that the promotion can be bought and buys it (the
-- owner, 2026-12-26: "Tem muita gente sem saber"). Closed, it comes back at
-- the next login, until the character is promoted.
--
-- The rules and the answers are the server's
-- (data/scripts/talkactions/player/promotion.lua).

local LEVEL = 20
local COMMAND = '!promotion'
local REFUSED = '^You need %d+ gold to be promoted'
local PROMOTED = '^Congratulations! You have been promoted to '
local ALREADY = 'You are already promoted.'

-- after the login: the vocation, the war character's state and the update
-- note's card (4 s) come first
local FIRST_LOOK = 6000
local ANSWER_WAIT = 5000 -- no answer: the button works again
local MARGIN, GAP = 8, 4
local GOLD, GOLD_LOW = '#f8d590', '#7a6236'
local WHITE, ORANGE = '#dfdfdf', '#f7a55f'

local card, lookEvent, tickEvent, answerEvent
local ready = false -- the first look of this login was taken
local closed = false -- for this login

-- the name of the promotion this character can buy now, or nil. The client
-- gets Tibia's vocation ids: 1 to 5 are the base ones, +10 when promoted, 0
-- none (or not here yet)
local function promotion()
    local player = g_game.isOnline() and g_game.getLocalPlayer()
    if not player or player:getLevel() < LEVEL then
        return nil
    end
    local vocation = player:getVocation()
    if vocation < VocationsClient.Knight or vocation > VocationsClient.Monk then
        return nil
    end
    local war = modules.game_warroom
    if war and war.isWarCharacter and war.isWarCharacter() then
        return nil
    end
    return vocationNamesByClientId[vocation + 10]
end

local function hideCard()
    removeEvent(tickEvent)
    removeEvent(answerEvent)
    tickEvent, answerEvent = nil, nil
    if card then
        card:destroy()
        card = nil
    end
end

local function close()
    closed = true
    hideCard()
end

-- the card's line, and whether the button can be pressed
local function say(text, color, enabled)
    removeEvent(answerEvent)
    answerEvent = nil
    card.text:setText(text)
    card.text:setColor(color)
    card.go:setEnabled(enabled)
end

local function showCard(name)
    local root = modules.game_interface.getRootPanel()
    card = g_ui.createWidget('PromotionCard', root)
    card:addAnchor(AnchorTop, 'gameMapPanel', AnchorTop)
    card:addAnchor(AnchorRight, 'gameMapPanel', AnchorRight)
    local offer = tr('Promotion to %s: 20,000 gold.', name)
    say(offer, WHITE, true)
    card.go.onClick = function()
        say(tr('Asking for the promotion...'), WHITE, false)
        answerEvent = scheduleEvent(function() say(offer, WHITE, true) end, ANSWER_WAIT)
        g_game.talk(COMMAND)
    end
    card.close.onClick = close
    -- as the update note's card: the edge shines a few times, and the map is
    -- left to a boss, a match or a card table. Below that card while it is up.
    local panel, beats = modules.game_brevespanel, 0
    local function tick()
        -- (the war character's state can come after the first look)
        if not promotion() then
            return hideCard()
        end
        beats = beats + 1
        card:setBorderColor(beats < 12 and beats % 2 == 1 and GOLD_LOW or GOLD)
        local note = root:getChildById('updateNoteCard')
        local top = note and MARGIN + note:getHeight() + GAP or MARGIN
        if card:getMarginTop() ~= top then
            card:setMarginTop(top)
        end
        card:setVisible(not panel.isMapBusy())
    end
    tick()
    tickEvent = cycleEvent(tick, 600)
end

local function refresh()
    if not ready or closed then
        return
    end
    local name = promotion()
    if not name then
        hideCard()
    elseif not card then
        showCard(name)
    end
end

-- (another base vocation has another promotion: a new card)
local function onVocationChange()
    hideCard()
    refresh()
end

local function onTextMessage(_, text)
    if not card then
        return
    end
    if text:find(REFUSED) then
        say(tr('Not enough gold: 20,000 (backpack or bank).'), ORANGE, true)
    elseif text == ALREADY or text:find(PROMOTED) then
        close()
    end
end

local function onGameStart()
    hideCard()
    ready, closed = false, false
    removeEvent(lookEvent)
    lookEvent = scheduleEvent(function()
        lookEvent = nil
        ready = true
        refresh()
    end, FIRST_LOOK)
end

local function onGameEnd()
    removeEvent(lookEvent)
    lookEvent = nil
    ready = false
    hideCard()
end

local gameEvents = { onGameStart = onGameStart, onGameEnd = onGameEnd, onTextMessage = onTextMessage }
-- (onLevelChange comes with every bit of experience: refresh is a few reads)
local playerEvents = { onLevelChange = refresh, onVocationChange = onVocationChange }

function init()
    g_ui.importStyle('promotion')
    connect(g_game, gameEvents)
    connect(LocalPlayer, playerEvents)
    if g_game.isOnline() then
        onGameStart()
    end
end

function terminate()
    disconnect(g_game, gameEvents)
    disconnect(LocalPlayer, playerEvents)
    onGameEnd()
end
