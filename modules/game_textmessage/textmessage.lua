MessageSettings = {
    none = {},
    consoleYellow = {
        color = TextColors.yellow,
        consoleTab = 'Local Chat'
    },
    consoleRed = {
        color = TextColors.red,
        consoleTab = 'Local Chat'
    },
    consoleOrange = {
        color = TextColors.orange,
        consoleTab = 'Local Chat'
    },
    consoleBlue = {
        color = TextColors.blue,
        consoleTab = 'Local Chat'
    },
    centerRed = {
        color = TextColors.red,
        consoleTab = 'Server Log',
        screenTarget = 'middleCenterLabel'
    },
    centerGreen = {
        color = TextColors.green,
        consoleTab = 'Server Log',
        screenTarget = 'middleCenterLabel',
        consoleOption = 'showInfoMessagesInConsole'
    },
    centerHKGreen = {
        color = TextColors.green,
        consoleTab = 'Server Log',
        screenTarget = 'hotkeyCenterLabel',
        consoleOption = 'showInfoMessagesInConsole'
    },
    centerWhite = {
        color = TextColors.white,
        consoleTab = 'Server Log',
        screenTarget = 'middleCenterLabel',
        consoleOption = 'showEventMessagesInConsole'
    },
    bottomWhite = {
        color = TextColors.white,
        consoleTab = 'Server Log',
        screenTarget = 'statusLabel',
        consoleOption = 'showEventMessagesInConsole'
    },
    status = {
        color = TextColors.white,
        consoleTab = 'Server Log',
        screenTarget = 'statusLabel',
        consoleOption = 'showStatusMessagesInConsole'
    },
    statusOwn = {
        color = TextColors.white,
        consoleTab = 'Server Log',
        consoleOption = 'showStatusMessagesInConsole'
    },
    statusBoosted = {
        color = TextColors.white,
        consoleTab = 'Server Log',
        screenTarget = 'statusLabel',
        consoleOption = 'showBoostedMessagesInConsole'
    },
    othersStatus = {
        color = TextColors.white,
        consoleTab = 'Server Log',
        consoleOption = 'showOthersStatusMessagesInConsole'
    },
    statusSmall = {
        color = TextColors.white,
        screenTarget = 'statusLabel'
    },
    private = {
        color = TextColors.lightblue,
        consoleTab = 'Local Chat',
        screenTarget = 'privateLabel'
    },
    privateRed = {
        color = TextColors.red,
        consoleTab = 'Local Chat',
        private = true
    },
    privatePlayerToPlayer = {
        color = TextColors.blue,
        consoleTab = 'Local Chat',
        private = true
    },
    privatePlayerToNpc = {
        color = TextColors.blue,
        consoleTab = 'Local Chat',
        private = true,
        npcChat = true
    },
    privateNpcToPlayer = {
        color = TextColors.lightblue,
        consoleTab = 'Local Chat',
        private = true,
        npcChat = true
    },
    channelYellow = {
        color = TextColors.yellow
    },
    channelWhite = {
        color = TextColors.white
    },
    channelRed = {
        color = TextColors.red
    },
    channelOrange = {
        color = TextColors.orange
    },
    monsterSay = {
        color = TextColors.orange,
        hideInConsole = true
    },
    monsterYell = {
        color = TextColors.orange,
        hideInConsole = true
    },
    potion = {
        color = TextColors.orange,
        hideInConsole = true
    },
    loot = {
        color = TextColors.white,
        consoleTab = 'Loot',
        screenTarget = 'middleCenterLabel',
        consoleOption = 'showInfoMessagesInConsole',
        colored = true
    },
    valuableLoot = {
        color = TextColors.white,
        consoleTab = 'Loot',
        screenTarget = 'statusLabel',
        consoleOption = 'showInfoMessagesInConsole',
        colored = true
    }
}

MessageTypes = {
    [MessageModes.Say] = MessageSettings.consoleYellow,
    [MessageModes.Whisper] = MessageSettings.consoleYellow,
    [MessageModes.Yell] = MessageSettings.consoleYellow,
    [MessageModes.MonsterSay] = MessageSettings.monsterSay,
    [MessageModes.MonsterYell] = MessageSettings.monsterYell,
    [MessageModes.BarkLow] = MessageSettings.consoleOrange,
    [MessageModes.BarkLoud] = MessageSettings.consoleOrange,
    [MessageModes.Failure] = MessageSettings.statusSmall,
    [MessageModes.Login] = MessageSettings.bottomWhite,
    [MessageModes.Game] = MessageSettings.centerWhite,
    [MessageModes.Status] = MessageSettings.status,
    [MessageModes.Warning] = MessageSettings.centerRed,
    [MessageModes.Look] = MessageSettings.centerGreen,
    [MessageModes.Loot] = MessageSettings.loot,
    [MessageModes.Red] = MessageSettings.consoleRed,
    [MessageModes.Blue] = MessageSettings.consoleBlue,
    [MessageModes.PrivateFrom] = MessageSettings.private,
    [MessageModes.PrivateTo] = MessageSettings.privatePlayerToPlayer,
    [MessageModes.GamemasterPrivateFrom] = MessageSettings.privateRed,
    [MessageModes.NpcTo] = MessageSettings.privatePlayerToNpc,
    [MessageModes.NpcFrom] = MessageSettings.privateNpcToPlayer,
    [MessageModes.NpcFromStartBlock] = MessageSettings.privateNpcToPlayer,
    [MessageModes.Channel] = MessageSettings.channelYellow,
    [MessageModes.ChannelManagement] = MessageSettings.channelWhite,
    [MessageModes.GamemasterChannel] = MessageSettings.channelRed,
    [MessageModes.ChannelHighlight] = MessageSettings.channelOrange,
    [MessageModes.Spell] = MessageSettings.consoleYellow,
    [MessageModes.RVRChannel] = MessageSettings.channelWhite,
    [MessageModes.RVRContinue] = MessageSettings.consoleYellow,

    [MessageModes.GamemasterBroadcast] = MessageSettings.consoleRed,

    [MessageModes.DamageDealed] = MessageSettings.statusOwn,
    [MessageModes.DamageReceived] = MessageSettings.statusOwn,
    [MessageModes.Heal] = MessageSettings.statusOwn,
    [MessageModes.Exp] = MessageSettings.statusOwn,

    [MessageModes.DamageOthers] = MessageSettings.statusOwn,
    [MessageModes.HealOthers] = MessageSettings.statusOwn,
    [MessageModes.ExpOthers] = MessageSettings.statusOwn,
    [MessageModes.Potion] = MessageSettings.potion,

    [MessageModes.TradeNpc] = MessageSettings.centerGreen,
    [MessageModes.Guild] = MessageSettings.statusOwn,
    [MessageModes.Party] = MessageSettings.statusOwn,
    [MessageModes.PartyManagement] = MessageSettings.centerGreen,
    [MessageModes.TutorialHint] = MessageSettings.statusSmall,
    [MessageModes.BeyondLast] = MessageSettings.centerWhite,
    [MessageModes.Report] = MessageSettings.centerWhite,
    [MessageModes.GameHighlight] = MessageSettings.centerRed,
    [MessageModes.HotkeyUse] = MessageSettings.centerHKGreen,
    [MessageModes.Attention] = MessageSettings.bottomWhite,
    [MessageModes.BoostedCreature] = MessageSettings.centerWhite,
    [MessageModes.OfflineTrainning] = MessageSettings.centerWhite,
    [MessageModes.Transaction] = MessageSettings.centerWhite,
    [MessageModes.ValuableLoot] = MessageSettings.valuableLoot,

    [254] = MessageSettings.private
}

messagesPanel = nil

function init()
    for messageMode, _ in pairs(MessageTypes) do
        registerMessageMode(messageMode, displayMessage)
    end

    connect(g_game, 'onGameEnd', clearMessages)
    connect(g_game, { onLootStats = onLootStats })
    ProtocolGame.registerOpcode(GameServerOpcodes.GameServerTextMessage, onTextMessagePacket)
    g_ui.importStyle('positionwindow')
    messagesPanel = g_ui.loadUI('textmessage', modules.game_interface.getRootPanel())
    messagesPanel.onGeometryChange = function()
        applyPosition()
    end
    applyPosition()
    connect(g_game, { onGameStart = addPanelRow })
    if g_game.isOnline() then
        addPanelRow()
    end
end

-- Where the look, warning and event messages show on the game screen: two
-- sliders (0-100) in the "Screen Messages" window of the Mythos panel. They
-- start in the middle near the top, under the boss bar: over the character
-- they covered the fight (the owner, 2026-12-23).
local POSITION_X, POSITION_Y = 'screen_messages_x', 'screen_messages_y'
local DEFAULT_X, DEFAULT_Y = 50, 20
local PANEL_HEIGHT = 60 -- a message of some lines
local positionWindow, panelRow

local function savedPosition()
    local x = g_settings.getNumber(POSITION_X, DEFAULT_X)
    local y = g_settings.getNumber(POSITION_Y, DEFAULT_Y)
    return math.max(0, math.min(100, x)), math.max(0, math.min(100, y))
end

function applyPosition()
    if not messagesPanel then
        return
    end
    local panel = messagesPanel:getChildById('centerTextMessagePanel')
    local private = messagesPanel:getChildById('privateLabel')
    if not panel or not private then
        return
    end
    local x, y = savedPosition()
    local width, height = messagesPanel:getWidth(), messagesPanel:getHeight()
    panel:breakAnchors()
    panel:addAnchor(AnchorLeft, 'parent', AnchorLeft)
    panel:addAnchor(AnchorTop, 'parent', AnchorTop)
    panel:setMarginLeft(math.floor(math.max(0, width - panel:getWidth()) * x / 100))
    panel:setMarginTop(math.floor(math.max(0, height - PANEL_HEIGHT) * y / 100))
    local align = x < 34 and AlignLeft or (x > 66 and AlignRight or AlignCenter)
    for _, label in ipairs(panel:getChildren()) do
        label:setTextAlign(align)
    end
    -- private messages use the top half, or the bottom half when the other
    -- messages sit in the top middle
    private:breakAnchors()
    private:addAnchor(AnchorHorizontalCenter, 'parent', AnchorHorizontalCenter)
    if y < 45 and x >= 25 and x <= 75 then
        private:addAnchor(AnchorTop, 'parent', AnchorVerticalCenter)
        private:addAnchor(AnchorBottom, 'parent', AnchorBottom)
    else
        private:addAnchor(AnchorTop, 'parent', AnchorTop)
        private:addAnchor(AnchorBottom, 'parent', AnchorVerticalCenter)
    end
end

-- A card over the top of the map (a task to take, a relic to choose) has the
-- notices' place while it is open: they go to the foot of the map, over the
-- line of the hotkeys. Asked when a notice or a card shows, never per frame.
local CARDS = { TaskSuggestCard = true, TaskRelicCard = true, TaskCallBanner = true, BossTopBar = true,
    MinigameHud = true, FootScore = true, TrucoScore = true }

local function placeNotice()
    local map = modules.game_interface.getMapPanel()
    local panel = messagesPanel and messagesPanel:getChildById('centerTextMessagePanel')
    if not map or not panel then
        return
    end
    local x, y = savedPosition()
    local top = math.floor(math.max(0, messagesPanel:getHeight() - PANEL_HEIGHT) * y / 100)
    local from, left = messagesPanel:getY() + top, panel:getX()
    for _, child in ipairs(map:getChildren()) do
        if CARDS[child:getStyleName()] and child:isVisible() and child:getY() < from + PANEL_HEIGHT - 16
            and child:getY() + child:getHeight() > from and child:getX() < left + panel:getWidth()
            and child:getX() + child:getWidth() > left then
            top = messagesPanel:recursiveGetChildById('hotkeyCenterLabel'):getY() - messagesPanel:getY() - 48
            local event = messagesPanel:getChildById('eventLabel')
            if event:isVisible() then
                top = top - event:getHeight() - 4
            end
            break
        end
    end
    if panel:getMarginTop() ~= top then
        panel:setMarginTop(top)
    end
end

-- for the module of a card that just showed (its place is known a frame later,
-- or when it is done sliding in)
function makeRoom(delay)
    scheduleEvent(placeNotice, delay or 1)
end

-- The middle of the screen shows one message at a time. A message that says
-- the same with other numbers takes the place of the first ("+15 dust" of
-- each kill); another one waits until the one on screen had time to be read.
-- The answer to a look shows at once; a warning too, or right after the warning
-- on screen. Everything is in the
-- Server Log anyway, so of many only the last ones wait.
local READ_TIME, MOST_WAITING = 1800, 3
local LOOK, WARNING = 2, 1 -- what goes ahead of the others
local noticeShown -- { key, since, rank }
local waiting = {}
local noticeEvent

local nextNotice

local function drawNotice(notice)
    local label = messagesPanel:recursiveGetChildById('middleCenterLabel')
    label:setColor(notice.color)
    if notice.colored then
        label:setColoredText(notice.text)
    else
        label:setText(notice.text)
    end
    label:setVisible(true)
    placeNotice()
    removeEvent(noticeEvent)
    noticeShown = { key = notice.key, since = g_clock.millis(), rank = notice.rank }
    noticeEvent = scheduleEvent(nextNotice, #waiting > 0 and READ_TIME or notice.time)
end

nextNotice = function()
    noticeEvent = nil
    local notice = table.remove(waiting, 1)
    if notice then
        drawNotice(notice)
        return
    end
    noticeShown = nil
    if messagesPanel then
        messagesPanel:recursiveGetChildById('middleCenterLabel'):setVisible(false)
    end
end

---The notice over the map and the ones waiting go away: a match begins there
---(game_minigame).
function dropNotices()
    waiting = {}
    removeEvent(noticeEvent)
    if messagesPanel then
        nextNotice()
    end
end

local function showNotice(text, color, colored, rank)
    local notice = { text = text, color = color, colored = colored, time = calculateVisibleTime(text),
        rank = rank or 0, key = text:gsub('%d[%d%.,]*', '#') }
    if not noticeShown or noticeShown.key == notice.key or notice.rank == LOOK or notice.rank > noticeShown.rank then
        drawNotice(notice)
        return
    end
    for index, other in ipairs(waiting) do
        if other.key == notice.key then
            waiting[index] = notice
            return
        end
    end
    local place = #waiting + 1
    while place > 1 and waiting[place - 1].rank < notice.rank do
        place = place - 1
    end
    table.insert(waiting, place, notice)
    if #waiting > MOST_WAITING then
        -- (the oldest of the least important goes)
        local out = #waiting
        while out > 1 and waiting[out - 1].rank == waiting[out].rank do
            out = out - 1
        end
        table.remove(waiting, out)
    end
    removeEvent(noticeEvent)
    noticeEvent = scheduleEvent(nextNotice, math.max(1, READ_TIME - (g_clock.millis() - noticeShown.since)))
end

-- The experience of a kill: small, beside the character, and the kills of one
-- moment as one number. The engine writes it over the head, in the way of the
-- damage and the name, so this module reads that message itself.
local EXPERIENCE_CODE = 26 -- MessageExp on the wire (protocolcodes.cpp); 25 is a heal
local EXPERIENCE_MERGE, EXPERIENCE_TIME = 1000, 2500
local gained, gainedAt, gainedPending = 0, 0, false

local function drawExperience()
    gainedPending = false
    local label = messagesPanel and messagesPanel:getChildById('experienceLabel')
    if not label then
        return
    end
    label:setText('+' .. comma_value(gained) .. ' XP')
    label:setVisible(true)
    removeEvent(label.hideEvent)
    label.hideEvent = scheduleEvent(function()
        label:setVisible(false)
    end, EXPERIENCE_TIME)
end

local function gainExperience(value)
    local now = g_clock.millis()
    if now - gainedAt > EXPERIENCE_MERGE then
        gained, gainedAt = 0, now
    end
    gained = gained + value
    -- (a spell that kills thirty: one text, on the next frame)
    if not gainedPending then
        gainedPending = true
        scheduleEvent(drawExperience, 1)
    end
end

function onTextMessagePacket(protocol, msg)
    if msg:peekU8() ~= EXPERIENCE_CODE or g_game.getClientVersion() < 1332 then
        return ProtocolGame.NOT_MINE
    end
    msg:getU8()
    msg:skipBytes(5) -- the position: the player's own
    local value = msg:getU64()
    msg:getU8() -- the colour
    local text = msg:getString()
    if g_app.isDrawingTexts() then
        gainExperience(value)
    end
    signalcall(g_game.onTextMessage, MessageModes.Exp, text)
end

local function showSample()
    showNotice(tr('Messages show here.'), TextColors.green, false, LOOK)
end

local function setPosition(x, y)
    g_settings.set(POSITION_X, x)
    g_settings.set(POSITION_Y, y)
    applyPosition()
    showSample()
end

function hidePositionWindow()
    if positionWindow then
        positionWindow:destroy()
        positionWindow = nil
    end
    if panelRow then
        panelRow:setOn(false)
    end
end

function togglePositionWindow()
    if positionWindow then
        hidePositionWindow()
        return
    end
    positionWindow = g_ui.createWidget('ScreenMessagesWindow', rootWidget)
    local x, y = savedPosition()
    local horizontal, vertical = positionWindow:getChildById('horizontal'), positionWindow:getChildById('vertical')
    horizontal:setValue(x)
    vertical:setValue(y)
    horizontal.onValueChange = function(widget, value)
        setPosition(value, vertical:getValue())
    end
    vertical.onValueChange = function(widget, value)
        setPosition(horizontal:getValue(), value)
    end
    positionWindow:getChildById('centerButton').onClick = function()
        horizontal:setValue(DEFAULT_X)
        vertical:setValue(DEFAULT_Y)
    end
    local zoom = positionWindow:getChildById('mapZoom')
    zoom:addOption(tr('Original (15 x 11 tiles)'), 'original')
    zoom:addOption(tr('Medium (19 x 11 tiles)'), 'medium')
    zoom:addOption(tr('Zoomed out (23 x 13 tiles)'), 'wide')
    zoom:setCurrentOptionByData(modules.client_options.getOption('mapZoom') or 'medium', true)
    zoom.onOptionChange = function(widget, text, data)
        modules.client_options.setOption('mapZoom', data)
    end
    local cards = positionWindow:getChildById('itemCards')
    if modules.game_itemcard then
        cards:addOption(tr('On a look and on hover'), 'both')
        cards:addOption(tr('Only on a look'), 'look')
        cards:addOption(tr('Off (green text)'), 'off')
        cards:setCurrentOptionByData(modules.game_itemcard.getMode(), true)
        cards.onOptionChange = function(widget, text, data)
            modules.game_itemcard.setMode(data)
        end
    else
        cards:setEnabled(false)
    end
    positionWindow:getChildById('closeButton').onClick = hidePositionWindow
    positionWindow.onEscape = hidePositionWindow
    positionWindow:raise()
    positionWindow:focus()
    if panelRow then
        panelRow:setOn(true)
    end
    showSample()
end

function addPanelRow()
    if not panelRow and modules.game_brevespanel then
        panelRow = modules.game_brevespanel.addFeature('messages', togglePositionWindow)
    end
end

function terminate()
    for messageMode, _ in pairs(MessageTypes) do
        unregisterMessageMode(messageMode, displayMessage)
    end

    disconnect(g_game, 'onGameEnd', clearMessages)
    disconnect(g_game, { onLootStats = onLootStats })
    ProtocolGame.unregisterOpcode(GameServerOpcodes.GameServerTextMessage)
    disconnect(g_game, { onGameStart = addPanelRow })
    hidePositionWindow()
    -- the bar may have gone first (a reload of every module)
    if panelRow and not panelRow:isDestroyed() then
        panelRow:destroy()
    end
    panelRow = nil
    clearMessages()
    if announcements and not announcements:isDestroyed() then
        announcements:destroy()
    end
    announcements = nil
    messagesPanel:destroy()
    messagesPanel = nil
end

function calculateVisibleTime(text)
    return math.max(#text * 50, 4000)
end

-- What the player really took ("Voce pegou 12 gold e parte dos itens" said
-- nothing: a blind test, 2026-12-23). The server tells each piece just before
-- the sentence of the quick loot (g_game.onLootStats).
local LOOT_TOGETHER = 1500
local LOOT_NAMES = 3
local COINS = { [3031] = true, [3035] = true, [3043] = true }
local taken, takenAt = {}, 0

function onLootStats(item, name)
    if not item or COINS[item:getId()] or type(name) ~= 'string' or name == '' then
        return
    end
    local now = g_clock.millis()
    if now - takenAt > LOOT_TOGETHER then
        taken = {}
    end
    takenAt = now
    local count = math.max(item:getCount(), 1)
    for _, piece in ipairs(taken) do
        if piece.name == name then
            piece.count = piece.count + count
            return
        end
    end
    taken[#taken + 1] = { name = name, count = count }
end

-- "You looted the complete 12 gold and all dropped items." -> "12 gold, 2
-- meat e rope", or nil when the server told no piece
local function lootLine(raw)
    local pieces = taken
    taken = {}
    if #pieces == 0 or g_clock.millis() - takenAt > LOOT_TOGETHER then
        return nil
    end
    local parts = {}
    local gold = raw:match('(%d+) gold') or raw:match('(%d+) of the dropped gold')
    if gold then
        parts[1] = gold .. ' gold'
    end
    for index = 1, math.min(#pieces, LOOT_NAMES) do
        local piece = pieces[index]
        parts[#parts + 1] = piece.count .. ' ' .. piece.name
    end
    if #pieces > LOOT_NAMES then
        parts[#parts + 1] = tr('%d more', #pieces - LOOT_NAMES)
    end
    local last = table.remove(parts)
    return tr('You took %s.', #parts > 0 and table.concat(parts, ', ') .. tr(' and ') .. last or last)
end

-- "You advanced to sword fighting level 69." while the skills window says 75:
-- the message has the level trained, the window what the equipment adds too.
-- The message gives both.
local TRAINED = {
    ['fist fighting'] = Skill.Fist, ['club fighting'] = Skill.Club, ['sword fighting'] = Skill.Sword,
    ['axe fighting'] = Skill.Axe, ['distance fighting'] = Skill.Distance, ['shielding'] = Skill.Shielding,
    ['fishing'] = Skill.Fishing,
}
local function withBonuses(text, raw)
    local name, level = tostring(raw):match('^You advanced to (%l+ ?%l-) level (%d+)%.$')
    local player = g_game.getLocalPlayer()
    if not name or not player then
        return text
    end
    local bonus = 0
    if name == 'magic' then
        bonus = player:getMagicLevel() - player:getBaseMagicLevel()
    elseif TRAINED[name] then
        bonus = player:getSkillLevel(TRAINED[name]) - player:getSkillBaseLevel(TRAINED[name])
    end
    if bonus <= 0 then
        return text
    end
    return (text:gsub('%.$', '')) .. ' ' .. tr('(%d with your bonuses).', level + bonus)
end

-- What the server tells everybody (an event, a record, a guild war), each in
-- the colour of its subject; the name of who did it and where to click in
-- white. `any`: sent as another kind of message than the status line.
local EVENT_TIME = 9000
local EVENT_COLORS = {
    { find = '^War Room: ', color = '#ff8a5c' },
    { find = '^%[Evento%] .*Futebol', color = '#7be37b' },
    { find = '^%[Evento%] .*Bomba', color = '#ffc94d' },
    { find = '^%[Arena de Bombas%] ', color = '#ffc94d', any = true },
    { find = '^%[Evento%] ', color = '#8ecbff' },
    { find = '^%[Recorde%] ', color = '#ffd75e' },
    { find = '^Novo recorde: %d+ jogadores online!', color = '#ffd75e', any = true },
    { find = '^%[Campeonato', color = '#ffd75e' },
    { find = '^%[Hunts%] Ranking ', color = '#ffd75e', any = true },
    { find = '^%[Poker%] .- levou um pote', color = '#d8a6ff' },
    { find = '^Come.ou a guerra entre as guildas ', color = '#ff8a5c', any = true },
    { find = '^A guilda .- venceu a guerra contra ', color = '#ff8a5c', any = true },
    { find = '^A guerra entre .- terminou', color = '#ff8a5c', any = true },
}
local EVENT_WHITE = { '^War Room: ().-() entrou', '^War Room: fim da rodada%. ().-() venceu', '^%[Evento%] ().-() abriu',
    '^%[Recorde%] ().-() fez', '^%[Poker%] ().-() levou', '^Novo recorde: ()%d+ jogadores()',
    '^%[Arena de Bombas%] ().-() foi o melhor', '^%[Campeonato das tasks%] ().-() foi', '^A guilda ().-() venceu', '()janela Eventos()', '()Abra Eventos()',
    '()"!evento"()' }

local function eventLine(mode, text)
    if text:find('[{}]') then
        return
    end
    for _, event in ipairs(EVENT_COLORS) do
        if (event.any or mode == MessageModes.Status) and text:find(event.find) then
            local marks = {}
            for _, pattern in ipairs(EVENT_WHITE) do
                local _, _, from, to = text:find(pattern)
                if from then
                    marks[#marks + 1] = { from, to - 1 }
                end
            end
            table.sort(marks, function(a, b) return a[1] < b[1] end)
            local out, at = {}, 1
            local function add(from, to, color)
                if to >= from then
                    out[#out + 1] = string.format('{%s, %s}', text:sub(from, to), color)
                end
            end
            for _, mark in ipairs(marks) do
                if mark[1] >= at then
                    add(at, mark[1] - 1, event.color)
                    add(mark[1], mark[2], '#ffffff')
                    at = mark[2] + 1
                end
            end
            add(at, #text, event.color)
            return table.concat(out), event.color
        end
    end
end

-- The announcements over the right half of the chat: `slot` 'event' or
-- 'staff' (the staff's /b, the server save), one of each at a time: another
-- waits until the one there had time to be read, a few at most. False when
-- the chat has no room (shrunk, or split in two): the screen's old place then.
local ANNOUNCE_TIME = { event = 12000, staff = 25000 }
local ANNOUNCE_ROOM = 60 -- the least height of the chat to show them
local ANNOUNCE_FLASHES = 6
local ANNOUNCE_READ, ANNOUNCE_WAITING = 5000, 3
local announcements

local function flash(label, color, times)
    local lit = times % 2 == 1
    label:setBorderColor(lit and '#ffffff' or color)
    label:setOpacity(lit and 0.55 or 1)
    removeEvent(label.flashEvent)
    label.flashEvent = times > 0 and scheduleEvent(function()
        flash(label, color, times - 1)
    end, 300) or nil
end

local function hideAnnouncements()
    if announcements and not announcements:isDestroyed() then
        for _, label in ipairs(announcements:getChildren()) do
            removeEvent(label.hideEvent)
            removeEvent(label.flashEvent)
            label.waiting = nil
            label:hide()
        end
    end
end

local drawAnnouncement
drawAnnouncement = function(label, notice)
    label:setColor(notice.color)
    if hasColorMarks(notice.text) then
        label:setColoredText(notice.text)
    else
        label:setText(notice.text)
    end
    label:show()
    -- as wide as the longest text on show asks, not wider than half the chat
    local width = 0
    for _, other in ipairs(announcements:getChildren()) do
        if other:isVisible() then
            other:setTextWrap(false)
            width = math.max(width, other:getTextSize().width + 26)
        end
    end
    width = math.min(announcements.most, width)
    announcements:setWidth(width)
    -- (the width before the wrap: wrapped while still as wide as the whole
    -- text, after a notice of exactly one line, it stayed in one, cut)
    for _, other in ipairs(announcements:getChildren()) do
        if other:isVisible() then
            other:setWidth(width)
            other:setTextWrap(true)
        end
    end
    label.since = g_clock.millis()
    flash(label, label:getId() == 'staff' and '#ff5a5a' or notice.color, ANNOUNCE_FLASHES)
    removeEvent(label.hideEvent)
    local waiting = label.waiting
    label.hideEvent = scheduleEvent(function()
        local following = label.waiting and table.remove(label.waiting, 1)
        if following then
            drawAnnouncement(label, following)
        else
            label:hide()
        end
    end, waiting and #waiting > 0 and ANNOUNCE_READ or notice.time)
end

local function announce(slot, text, color)
    local console = modules.game_console
    local panel = console and console.consolePanel
    local content = panel and console.consoleContentPanel
    local split = panel and panel:getChildById('readOnlyPanel')
    if not content or not panel:isVisible() or content:getHeight() < ANNOUNCE_ROOM or split and split:isVisible() then
        return false
    end
    if not announcements or announcements:isDestroyed() then
        announcements = g_ui.createWidget('ServerNotices', panel)
        -- (the chat shrunk with one on show: it would hang cut at the foot)
        announcements.onGeometryChange = function()
            if content:getHeight() < ANNOUNCE_ROOM then
                addEvent(hideAnnouncements)
            end
        end
    end
    announcements.most = math.min(460, math.floor(content:getWidth() / 2))
    announcements:raise()
    local label = announcements:getChildById(slot)
    local notice = { text = text, color = color, time = math.max(ANNOUNCE_TIME[slot], calculateVisibleTime(text)) }
    local shown = label:isVisible() and g_clock.millis() - label.since or ANNOUNCE_READ
    if shown >= ANNOUNCE_READ then
        drawAnnouncement(label, notice)
        return true
    end
    label.waiting = label.waiting or {}
    table.insert(label.waiting, notice)
    if #label.waiting > ANNOUNCE_WAITING then
        table.remove(label.waiting, 1)
    end
    removeEvent(label.hideEvent)
    label.hideEvent = scheduleEvent(function()
        drawAnnouncement(label, table.remove(label.waiting, 1))
    end, ANNOUNCE_READ - shown)
    return true
end

-- `own`: a warning of the client's for this player alone (a potion that ran
-- out, the anti-bot): in the middle of the screen as ever
function displayMessage(mode, text, own)

    if not g_game.isOnline() then
        return
    end
    -- (the bot ate until full: not news to him)
    local bot = modules.game_healbot
    if text == 'You are full.' and bot and bot.HealEngine and bot.HealEngine.fullIsMine() then
        return
    end
    -- (the skills that follow the trained one, and other players' hits)
    if type(text) == 'string' and (text:find('^.+ also advanced to level %d+%.$')
        or text:find('^.+ loses %d+ hitpoints? due to an attack by .+%.$')) then
        return
    end
    -- (running into somebody on the football pitch is part of the match)
    if mode == MessageModes.Failure and modules.game_minigame and modules.game_minigame.Football
        and modules.game_minigame.Football.active() then
        return
    end
    -- (the quick loot's message says the rule that left the items)
    local loot = modules.game_quickloot and modules.game_quickloot.QuickLoot
    if loot and loot.explain and type(text) == 'string' and text:sub(1, 10) == 'You looted' then
        text = loot.explain(text)
    end
    local trade = type(text) == 'string' and (text:find('^Bought %d') or text:find('^Sold %d'))
    local raw = text
    -- (the action bar knows the level the server's refusal does not say)
    local bar = text == 'You do not have enough level.' and modules.game_actionbar
    local need = bar and bar.levelMissing and bar.levelMissing()
    local loot = type(raw) == 'string' and (raw:find('^You looted') or raw:find('^You only looted'))
    text = need and tr('This asks for level %d.', need) or loot and lootLine(raw) or withBonuses(ServerText.translate(text), raw)
    -- (what a purchase or a sale did, or why not, is said in the shop's window)
    local shop = modules.game_npctrade and modules.game_npctrade.controllerNpcTrader
    if shop and trade then
        shop:addTradeLine(text, raw)
    elseif shop and mode == MessageModes.Transaction then
        shop:onSaleMessage(text, raw)
    elseif shop and mode == MessageModes.Failure then
        shop:onTradeFailure(text, raw)
    end
    if g_game.getClientVersion() >= 1300 then
        MessageTypes[MessageModes.Loot] = MessageSettings.loot
        MessageTypes[MessageModes.ValuableLoot] = MessageSettings.valuableLoot
        MessageTypes[MessageModes.Guild] = MessageSettings.statusOwn
        MessageTypes[MessageModes.Party] = MessageSettings.statusOwn
    else
        MessageTypes[MessageModes.PrivateFrom] = MessageSettings.privateNpcToPlayer
        MessageTypes[MessageModes.Loot] = MessageSettings.centerGreen
        MessageTypes[MessageModes.ValuableLoot] = MessageSettings.centerGreen
        MessageTypes[MessageModes.Guild] = MessageSettings.centerGreen
        MessageTypes[MessageModes.Party] = MessageSettings.centerGreen
        MessageTypes[MessageModes.MonsterSay] = MessageSettings.consoleOrange
        MessageTypes[MessageModes.MonsterYell] = MessageSettings.consoleOrange
    end
    local msgtype = MessageTypes[mode]
    if not msgtype then
        return
    end

    if msgtype == MessageSettings.none then
        return
    end

    local event, eventColor
    if type(text) == 'string' and (mode == MessageModes.Status or mode == MessageModes.Game or mode == MessageModes.Login) then
        event, eventColor = eventLine(mode, text)
    end
    if event then
        if modules.client_options.getOption(msgtype.consoleOption) then
            modules.game_console.addText(event, coloredCopy(msgtype), tr(msgtype.consoleTab))
        end
        if announce('event', event, eventColor) then
            return
        end
        local label = messagesPanel:getChildById('eventLabel')
        label:setColoredText(event)
        label:setVisible(true)
        removeEvent(label.hideEvent)
        label.hideEvent = scheduleEvent(function()
            label:setVisible(false)
        end, math.max(EVENT_TIME, calculateVisibleTime(text)))
        return
    end

    if msgtype.consoleTab ~= nil and
        (msgtype.consoleOption == nil or modules.client_options.getOption(msgtype.consoleOption)) then
        if msgtype == MessageSettings.loot or msgtype == MessageSettings.valuableLoot then
            local lootColoredText = ItemsDatabase.setColorLootMessage(text)
            local lootTabName = tr(msgtype.consoleTab)
            local targetTab = modules.game_console.getTab(lootTabName) and lootTabName or tr("Server Log")
            modules.game_console.addText(lootColoredText, msgtype, targetTab)
        elseif hasColorMarks(text) then
            -- "{+17 Attack, #e2a443}": a rarity bonus near its top (Look)
            modules.game_console.addText(text, coloredCopy(msgtype), tr(msgtype.consoleTab))
        else
            modules.game_console.addText(text, msgtype, tr(msgtype.consoleTab))
        end
    end

    if msgtype.screenTarget then
        -- an item look the item card already shows on screen (game_itemcard)
        if mode == MessageModes.Look and modules.game_itemcard and modules.game_itemcard.takeLookText() then
            return
        end
        -- a task's boss pays by its own window: never "No loot" under it
        if raw == 'No loot.' and modules.game_hunttasks and modules.game_hunttasks.TaskBuild and modules.game_hunttasks.TaskBuild.inRoom() then
            return
        end
        -- the count of the running task: its card over the map has it
        if text:find('^%[.-Task.-%] .+: %d+/%d+$') then
            return
        end
        -- (a restart and the server save, rare and dear to miss, in the middle
        -- of the screen too)
        if msgtype == MessageSettings.centerRed and own ~= true and announce('staff', text, '#ffffff')
            and mode ~= MessageModes.GameHighlight then
            return
        end
        local label = messagesPanel:recursiveGetChildById(msgtype.screenTarget)
        if msgtype == MessageSettings.loot and not modules.client_options.getOption('showLootMessagesOnScreen') then
            return
        elseif (msgtype == MessageSettings.loot or msgtype == MessageSettings.valuableLoot) and text:find('{%d+|[^{}|]+|%a+}') then
            -- a rare find: its card says it (game_raritybonus), the line stays in the console
            return
        elseif msgtype.screenTarget == 'middleCenterLabel' then
            local colored = hasColorMarks(text)
            if msgtype == MessageSettings.loot then
                text, colored = ItemsDatabase.setColorLootMessage(text), true
            end
            -- (in a match of the Bomb Arena the games' own line says it, off the arena)
            if msgtype ~= MessageSettings.centerRed and not colored and modules.game_minigame
                and modules.game_minigame.matchNotice and modules.game_minigame.matchNotice(text) then
                return
            end
            showNotice(text, msgtype.color, colored,
                mode == MessageModes.Look and LOOK or msgtype == MessageSettings.centerRed and WARNING)
            return
        elseif msgtype == MessageSettings.valuableLoot then
            label:setColoredText(ItemsDatabase.setColorLootMessage(text))
        elseif hasColorMarks(text) then
            label:setColor(msgtype.color)
            label:setColoredText(text)
        else
            label:setText(text)
            label:setColor(msgtype.color)
        end

        label:setVisible(true)
        removeEvent(label.hideEvent)
        label.hideEvent = scheduleEvent(function()
            label:setVisible(false)
        end, calculateVisibleTime(text))
    end
end

-- text with "{words, #rrggbb}" parts (the server colours rarity bonuses so)
function hasColorMarks(text)
    return type(text) == 'string' and text:find('{[^{}]-, #%x%x%x%x%x%x}') ~= nil
end

-- the message settings with the console told to read the colour marks
local coloredCopies = {}
function coloredCopy(msgtype)
    local copy = coloredCopies[msgtype]
    if not copy then
        copy = {}
        for key, value in pairs(msgtype) do
            copy[key] = value
        end
        copy.colored = true
        coloredCopies[msgtype] = copy
    end
    return copy
end

function displayPrivateMessage(text)
    if not g_game.isOnline() then
        return
    end
    
    local msgtype = MessageSettings.private
    if not msgtype or not msgtype.screenTarget then
        return
    end
    
    local label = messagesPanel:recursiveGetChildById(msgtype.screenTarget)
    if not label then
        return
    end
    
    label:setText(text)
    label:setColor(msgtype.color)
    label:setVisible(true)
    removeEvent(label.hideEvent)
    label.hideEvent = scheduleEvent(function()
        label:setVisible(false)
    end, calculateVisibleTime(text))
end

function displayStatusMessage(text)
    displayMessage(MessageModes.Status, text)
end

function displayFailureMessage(text)
    displayMessage(MessageModes.Failure, text)
end

function displayGameMessage(text)
    displayMessage(MessageModes.Game, text)
end

function displayBroadcastMessage(text)
    displayMessage(MessageModes.Warning, text, true)
end

function clearMessages()
    removeEvent(noticeEvent)
    noticeEvent, noticeShown, waiting = nil, nil, {}
    gained, gainedAt = 0, 0
    hideAnnouncements()
    for _i, child in pairs(messagesPanel:recursiveGetChildren()) do
        if child:getId():match('Label') then
            child:hide()
            removeEvent(child.hideEvent)
        end
    end
end

function LocalPlayer:onAutoWalkFail(player)
    modules.game_textmessage.displayFailureMessage(tr('There is no way.'))
end
