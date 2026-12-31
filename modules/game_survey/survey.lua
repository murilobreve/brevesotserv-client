-- The players' survey (the owner, 2026-12-31: "uma zona facil de ver de enquete
-- e pesquisa de satisfacao do ot"): a tab on the right edge of the map while
-- the account has not answered, and a notice a few minutes after the login,
-- once a day and REMIND_DAYS at most. Answered, the tab goes away and the
-- answer can be changed from the window of "Achou um bug?" (game_feedback).
--
-- Opcode OPCODE, JSON (the server's scripts/feedback/survey.lua, which also
-- says how many values each question has; the site asks the same on /enquete):
--   client -> server { a = 'status' }
--                    { a = 'send', difficulty, fun, speed, topic, message }
--   server -> client { open, done, answer }
--                    { result = 'sent' | 'missing' | 'wait' }

local OPCODE = 164
local MAX_LENGTH = 500
local GOOD, BAD, DIM = '#60f860', '#f75f5f', '#909090'
local ASK_WAIT, REMIND_WAIT, REMIND_DAYS = 4 * 1000, 3 * 60 * 1000, 3
local DAY_KEY, COUNT_KEY = 'survey_day', 'survey_count'

local QUESTIONS = {
    { key = 'difficulty', text = 'How is the difficulty?', columns = 5,
      options = { 'Very easy', 'Easy', 'Just right', 'Hard', 'Very hard' } },
    { key = 'fun', text = 'How much fun do you have?', columns = 5,
      options = { 'None at all', 'A little', 'Some', 'A lot', 'Loads' } },
    { key = 'speed', columns = 2,
      text = 'Until December 30 most monsters were twice as fast.\nWhich do you prefer?',
      options = { 'Fast, as before', 'As they are now', 'Either is fine', 'I did not play before' } },
    { key = 'topic', text = 'What should improve first? (optional)', columns = 4, optional = true,
      options = { 'Hunts', 'Bosses', 'Quests', 'Events', 'PvP', 'Economy', 'Rare items', 'Crashes' } },
}

local tab, window, askEvent, remindEvent, waitEvent, closeEvent
local open, done = false, false -- what the server says of the survey and of this account
local picked, written = {}, '' -- the answer being given: key -> value, and the text

-- the fonts draw one glyph per byte (Latin-1); the server's JSON is UTF-8
local function latin1(text)
    return (tostring(text):gsub('[\194\195][\128-\191]', function(pair)
        local a, b = pair:byte(1, 2)
        return string.char((a - 194) * 64 + b)
    end))
end

local function send(data)
    local protocol = g_game.getProtocolGame()
    if protocol and g_game.isOnline() then
        protocol:sendExtendedJSONOpcode(OPCODE, data)
        return true
    end
    return false
end

local function setStatus(text, color)
    if window then
        window.status:setText(text or '')
        window.status:setColor(color or DIM)
    end
end

local function placeTab()
    if tab then
        tab:setVisible(open and not done)
        tab:setOn(window ~= nil)
    end
end

local function select(question, value)
    -- (a second click takes an optional one back)
    picked[question.key] = not (question.optional and picked[question.key] == value) and value or nil
    for i, button in ipairs(question.buttons) do
        button:setChecked(picked[question.key] == i)
    end
    setStatus('')
end

-- the four questions and the text, one under the other; returns their height
local function build(body)
    local width = body:getWidth() - body:getPaddingLeft() - body:getPaddingRight()
    local gap, y = 4, 0
    local function put(style, x, w)
        local widget = g_ui.createWidget(style, body)
        widget:addAnchor(AnchorTop, 'parent', AnchorTop)
        widget:addAnchor(AnchorLeft, 'parent', AnchorLeft)
        widget:setMarginTop(y)
        widget:setMarginLeft(x)
        widget:setWidth(w)
        return widget
    end
    local function title(text)
        local label = put('SurveyQuestion', 0, width)
        label:setText(text)
        label:setHeight(label:getTextSize().height)
        y = y + label:getHeight() + 5
    end
    for _, question in ipairs(QUESTIONS) do
        title(tr(question.text))
        question.buttons = {}
        local wide = math.floor((width - gap * (question.columns - 1)) / question.columns)
        for i, option in ipairs(question.options) do
            local column = (i - 1) % question.columns
            local button = put('SurveyOption', column * (wide + gap), wide)
            button:setText(tr(option))
            button.onClick = function()
                select(question, i)
            end
            question.buttons[i] = button
            if column == question.columns - 1 or i == #question.options then
                y = y + button:getHeight() + gap
            end
        end
        y = y + 8
        if picked[question.key] then
            select(question, picked[question.key])
        end
    end
    title(tr('Tell us what you would change (optional)'))
    local message = put('SurveyText', 0, width)
    message:setText(written)
    message.onTextChange = function(_, text)
        written = text
    end
    return y + message:getHeight()
end

function hide()
    removeEvent(waitEvent)
    removeEvent(closeEvent)
    waitEvent, closeEvent = nil, nil
    if window then
        window:destroy()
        window = nil
    end
    placeTab()
end

function show()
    if not g_game.isOnline() then
        return
    end
    if window then
        window:raise()
        return
    end
    window = g_ui.createWidget('SurveyWindow', rootWidget)
    local content = build(window.body)
    -- (a low screen, a phone on its side: the questions scroll)
    local around = window:getPaddingTop() + window:getPaddingBottom() + window.body:getMarginBottom()
    window:setHeight(math.min(content + around, rootWidget:getHeight() - 16))
    window.scroll:setVisible(window:getHeight() < content + around)
    setStatus(done and tr('You already answered. You can change it.') or '')
    window:raise()
    window:focus()
    placeTab()
end

function toggle()
    if window then
        hide()
    else
        show()
    end
end

-- the survey can be answered or changed now (game_feedback's window asks)
function isOpen()
    return open
end

function submit()
    if not window or waitEvent then
        return
    end
    for _, question in ipairs(QUESTIONS) do
        if not picked[question.key] and not question.optional then
            setStatus(tr('Answer the first three questions.'), BAD)
            return
        end
    end
    local data = { a = 'send', message = written }
    for key, value in pairs(picked) do
        data[key] = value
    end
    if not send(data) then
        return
    end
    setStatus(tr('Sending...'))
    window.sendButton:setEnabled(false)
    waitEvent = scheduleEvent(function()
        waitEvent = nil
        if window then
            window.sendButton:setEnabled(true)
            setStatus(tr('The server did not answer. Try again in a moment.'), BAD)
        end
    end, 8000)
end

local function remind()
    remindEvent = nil
    local panel = modules.game_brevespanel
    if not open or done or window or not panel or not g_game.isOnline() then
        return
    end
    local today = os.date('%Y%m%d')
    if g_settings.getNumber(COUNT_KEY) >= REMIND_DAYS or g_settings.getString(DAY_KEY) == today then
        return
    end
    -- a boss, a match or a card table has the map: later
    if panel.isMapBusy() then
        remindEvent = scheduleEvent(remind, 60 * 1000)
        return
    end
    g_settings.set(DAY_KEY, today)
    g_settings.set(COUNT_KEY, g_settings.getNumber(COUNT_KEY) + 1)
    g_settings.save()
    panel.notify('survey', tr('What do you think of Mythos?') .. '\n' .. tr('Four quick questions.\nThe staff reads every answer.'),
        tr('Answer'), show, nil, function()
            return open and not done
        end)
end

local function onOpcode(protocol, opcode, data)
    if type(data) ~= 'table' then
        return
    end
    if data.result then
        removeEvent(waitEvent)
        waitEvent = nil
        if data.result == 'sent' then
            done = true
            setStatus(tr('Answer sent. Thank you!'), GOOD)
            removeEvent(closeEvent)
            closeEvent = scheduleEvent(hide, 1800)
        elseif window then
            window.sendButton:setEnabled(true)
            setStatus(data.result == 'wait' and tr('Wait a few seconds and send it again.') or tr('Answer the first three questions.'), BAD)
        end
        placeTab()
        return
    end
    open, done = data.open == true, data.done == true
    if type(data.answer) == 'table' and not window then
        for _, question in ipairs(QUESTIONS) do
            local value = tonumber(data.answer[question.key])
            picked[question.key] = question.options[value or 0] and value or nil
        end
        written = latin1(data.answer.message or '')
    end
    placeTab()
    if open and not done and not remindEvent then
        remindEvent = scheduleEvent(remind, REMIND_WAIT)
    end
end

local function onGameStart()
    removeEvent(askEvent)
    askEvent = scheduleEvent(function()
        askEvent = nil
        send({ a = 'status' })
    end, ASK_WAIT)
end

local function onGameEnd()
    removeEvent(askEvent)
    removeEvent(remindEvent)
    askEvent, remindEvent = nil, nil
    open, done = false, false
    picked, written = {}, ''
    hide()
end

function init()
    g_ui.importStyle('survey')
    ProtocolGame.registerExtendedJSONOpcode(OPCODE, onOpcode)
    connect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
    tab = g_ui.createWidget('SurveyTab', modules.game_interface.getRootPanel())
    tab.face:setText(tr('Take the survey'))
    tab:addAnchor(AnchorRight, 'gameMapPanel', AnchorRight)
    tab:addAnchor(AnchorVerticalCenter, 'gameMapPanel', AnchorVerticalCenter)
    -- under the tab of "Achou um bug?", which stands a little above the middle
    tab:setMarginTop(92)
    tab:setTooltip(tr('Four quick questions.\nThe staff reads every answer.'))
    tab.onClick = toggle
    placeTab()
    if g_game.isOnline() then
        onGameStart()
    end
end

function terminate()
    onGameEnd()
    ProtocolGame.unregisterExtendedJSONOpcode(OPCODE)
    disconnect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
    if tab then
        tab:destroy()
        tab = nil
    end
end
