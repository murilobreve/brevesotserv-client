-- Feedback and bug reports: "Achou um bug?", under the Menu Mythos button
-- (game_brevespanel; on a window under 900 px high a tab on the right edge of the map), opens a
-- window where the player picks Bug, Idea, Feedback or Report (a player)
-- and writes it. The server saves it with the character and the position,
-- and the staff read it on the website's monitoring page
-- (scripts/feedback/feedback.lua).
--
-- Opcode OPCODE, JSON both ways:
--   client -> server { action = 'send', kind, message, client }
--                    { action = 'send', kind = 'report', target, message, client }
--   server -> client { action = 'result', ok, code, seconds, message }
--   code: sent, short, wait, limit, and for a report target (no player with
--   that name) or self

local OPCODE = 129
local MAX_LENGTH = 1000

local GOOD = '#60f860'
local BAD = '#f75f5f'
local DIM = '#909090'

-- what to write, in the empty message box of each kind
local HINTS = {
    bug = 'What happened, where and how to repeat it',
    idea = 'What you would add or change, and why',
    feedback = 'What you liked or did not like',
    report = 'What the player did, when and where',
}
-- the line over the buttons while nothing else is said there
local NOTE = 'Sent along: character, position, client version.'

-- until the official world opens, a bug the staff confirm pays coins (the
-- site's data/launch.php, `opens` and `bug`): 2027-01-02 13:00 in Brasilia
local OPENS = 1798905600
local BUG_NOTE = 'A confirmed bug is worth 100 Mythos Coins, paid after the opening.'

local tab, window, closeEvent, waitEvent
local kind = 'bug'
local KINDS = { 'bug', 'idea', 'feedback', 'report' }
local waiting = false

-- the fonts draw one glyph per byte (Latin-1); the server's JSON is UTF-8
local function latin1(text)
    return (tostring(text):gsub('[\194\195][\128-\191]', function(pair)
        local a, b = pair:byte(1, 2)
        return string.char((a - 194) * 64 + b)
    end))
end

-- the build and how it draws, for the staff when a bug shows only on one
local function clientInfo()
    local parts = {}
    local version = g_app.getVersion and g_app.getVersion() or ''
    if version ~= '' then
        parts[#parts + 1] = 'v' .. version
    end
    local commit = g_app.getBuildCommit and g_app.getBuildCommit() or ''
    if commit ~= '' then
        parts[#parts + 1] = commit:sub(1, 7)
    end
    local renderer = g_graphics.getRenderer and g_graphics.getRenderer() or ''
    if renderer:find('Direct3D') then
        parts[#parts + 1] = 'DirectX'
    elseif renderer ~= '' then
        parts[#parts + 1] = 'OpenGL'
    end
    return table.concat(parts, ' ')
end

local function setStatus(text, color)
    if window then
        if not text or text == '' then
            if kind == 'bug' and os.time() < OPENS then
                text, color = tr(BUG_NOTE), '#f1d399'
            else
                text, color = tr(NOTE), '#707070'
            end
        end
        window.status:setText(text)
        window.status:setColor(color or DIM)
    end
end

local function refreshCounter()
    if window then
        local length = #window.message:getText()
        window.counter:setText(string.format('%d / %d', length, MAX_LENGTH))
        window.counter:setColor(length >= MAX_LENGTH and BAD or '#707070')
    end
end

local function selectKind(id)
    kind = id
    if window then
        for _, other in ipairs(KINDS) do
            window[other]:setChecked(other == id)
        end
        -- a report names the player: the message goes under the name
        local report = id == 'report'
        -- (setPlaceholder is not bound to Lua: the style attribute does it)
        window.message:mergeStyle({ placeholder = tr(HINTS[id] or HINTS.bug) })
        window.target:setVisible(report)
        window.message:removeAnchor(AnchorTop)
        window.message:addAnchor(AnchorTop, report and 'target' or 'bug', AnchorBottom)
        if not waiting then
            setStatus('')
        end
    end
end

local function panel()
    return modules.game_brevespanel
end

-- the button (or the tab) looks pressed while the window is open
local function setEntryOn(on)
    local button = panel() and panel().getReportButton()
    if button then
        button:setOn(on)
    end
    if tab then
        tab:setOn(on)
    end
end

-- the one of the two that shows
local function entry()
    return panel() and panel().getReportButton() or tab
end

-- A few words beside the button for who never opened the window: after
-- HINT_WAIT of play, HINT_SHOWN long, once a day and HINT_DAYS at most (the
-- owner, 2026-12-25: "mais chamativo, mas sem deixar enchendo o saco").
local HINT_WAIT, HINT_SHOWN, HINT_DAYS = 5 * 60 * 1000, 15 * 1000, 3
local OPENED_KEY, HINT_DAY_KEY, HINT_COUNT_KEY = 'feedback_opened', 'feedback_hint_day', 'feedback_hint_count'
local hint, hintEvent

local function hideHint()
    removeEvent(hintEvent)
    hintEvent = nil
    if hint then
        hint:destroy()
        hint = nil
    end
end

local function showHint()
    hideHint()
    if g_settings.getBoolean(OPENED_KEY) or not g_game.isOnline() then
        return
    end
    local button = entry()
    local count = g_settings.getNumber(HINT_COUNT_KEY)
    local today = os.date('%Y%m%d')
    if not button or count >= HINT_DAYS or g_settings.getString(HINT_DAY_KEY) == today then
        return
    end
    -- a match or a card table has the map: later
    if panel().isMapQuiet() or not button:isVisible() then
        hintEvent = scheduleEvent(showHint, 60 * 1000)
        return
    end
    g_settings.set(HINT_DAY_KEY, today)
    g_settings.set(HINT_COUNT_KEY, count + 1)
    -- written now: a client that crashes never saves its settings on exit
    g_settings.save()
    hint = g_ui.createWidget('MythosMenuHint', modules.game_interface.getRootPanel())
    hint:setText(os.time() < OPENS and tr('Worth 100 Mythos Coins') or tr('Tell us'))
    hint:setWidth(hint:getTextSize().width + 32)
    hint:setPosition({
        x = button:getX() - hint:getWidth() - 7,
        y = button:getY() + math.floor((button:getHeight() - hint:getHeight()) / 2),
    })
    hintEvent = scheduleEvent(hideHint, HINT_SHOWN)
end

local function rememberOpened()
    hideHint()
    if not g_settings.getBoolean(OPENED_KEY) then
        g_settings.set(OPENED_KEY, true)
        g_settings.save()
    end
end

function hide()
    removeEvent(closeEvent)
    closeEvent = nil
    removeEvent(waitEvent)
    waitEvent = nil
    waiting = false
    if window then
        window:destroy()
        window = nil
    end
    setEntryOn(false)
end

function show()
    if not g_game.isOnline() then
        return
    end
    if window then
        window:raise()
        window.message:focus()
        return
    end
    window = g_ui.createWidget('FeedbackWindow', rootWidget)
    for _, id in ipairs(KINDS) do
        window[id].onClick = function()
            selectKind(id)
        end
    end
    window.surveyButton:setVisible(modules.game_survey ~= nil and modules.game_survey.isOpen())
    selectKind(kind)
    window.message.onTextChange = refreshCounter
    refreshCounter()
    setStatus('')
    window:raise()
    window:focus()
    window.message:focus()
    setEntryOn(true)
    rememberOpened()
end

function openSurvey()
    hide()
    modules.game_survey.show()
end

function toggle()
    if window then
        hide()
    else
        show()
    end
end

function send()
    if not window or waiting then
        return
    end
    local text = window.message:getText():gsub('^%s+', ''):gsub('%s+$', '')
    if #text < 5 then
        setStatus(tr('Write a few words about it first.'), BAD)
        return
    end
    local target
    if kind == 'report' then
        target = window.target:getText():gsub('^%s+', ''):gsub('%s+$', '')
        if #target < 2 then
            setStatus(tr('Write the name of the player.'), BAD)
            window.target:focus()
            return
        end
    end
    local protocol = g_game.getProtocolGame()
    if not protocol then
        setStatus(tr('You are not in the game.'), BAD)
        return
    end
    protocol:sendExtendedJSONOpcode(OPCODE, {
        action = 'send',
        kind = kind,
        target = target,
        message = text:sub(1, MAX_LENGTH),
        client = clientInfo(),
    })
    waiting = true
    window.sendButton:setEnabled(false)
    setStatus(tr('Sending...'))
    -- no answer (an old server): let the player try again
    waitEvent = scheduleEvent(function()
        waitEvent = nil
        if waiting and window then
            waiting = false
            window.sendButton:setEnabled(true)
            setStatus(tr('The server did not answer. Try again in a moment.'), BAD)
        end
    end, 8000)
end

-- the server's answer in the player's language (message: its English)
local function answerText(data)
    if data.code == 'sent' then
        return tr('Sent to the staff. Thank you!')
    elseif data.code == 'short' then
        return tr('Write a few words about it first.')
    elseif data.code == 'wait' then
        return string.format(tr('Wait %d seconds before sending another report.'), tonumber(data.seconds) or 30)
    elseif data.code == 'limit' then
        return tr('You sent many reports today. Thank you! Try again tomorrow.')
    elseif data.code == 'target' then
        return tr('There is no player with that name.')
    elseif data.code == 'self' then
        return tr('You cannot report yourself.')
    end
    return latin1(data.message or '')
end

local function onOpcode(protocol, opcode, data)
    if type(data) ~= 'table' or data.action ~= 'result' then
        return
    end
    removeEvent(waitEvent)
    waitEvent = nil
    waiting = false
    local message = answerText(data)
    if not window then
        modules.game_textmessage.displayGameMessage(message)
        return
    end
    window.sendButton:setEnabled(true)
    if data.ok then
        window.message:setText('')
        window.target:setText('')
        setStatus(message, GOOD)
        closeEvent = scheduleEvent(hide, 1800)
    else
        setStatus(message, BAD)
    end
end

local function createTab()
    if tab then
        return
    end
    local root = modules.game_interface.getRootPanel()
    tab = g_ui.createWidget('FeedbackTab', root)
    tab.face:setText(tr('Found a bug?'))
    tab:addAnchor(AnchorRight, 'gameMapPanel', AnchorRight)
    tab:addAnchor(AnchorVerticalCenter, 'gameMapPanel', AnchorVerticalCenter)
    -- a little above the middle: the Menu Mythos opens below it
    tab:setMarginTop(-60)
    tab:setTooltip(tr('Report a bug or send an idea to the staff'))
    tab.onClick = toggle
    placeEntry()
end

-- the tab only where the right panel has no button (game_brevespanel calls it)
function placeEntry()
    if tab then
        tab:setVisible(not (panel() and panel().getReportButton()))
    end
    hideHint()
    if g_game.isOnline() then
        hintEvent = scheduleEvent(showHint, HINT_WAIT)
    end
end

local function onGameEnd()
    hideHint()
    hide()
end

function init()
    g_ui.importStyle('feedback')
    ProtocolGame.registerExtendedJSONOpcode(OPCODE, onOpcode)
    connect(g_game, { onGameEnd = onGameEnd })
    createTab()
end

function terminate()
    ProtocolGame.unregisterExtendedJSONOpcode(OPCODE)
    disconnect(g_game, { onGameEnd = onGameEnd })
    hideHint()
    hide()
    if tab then
        tab:destroy()
        tab = nil
    end
end
