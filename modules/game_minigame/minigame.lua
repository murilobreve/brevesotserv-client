-- The minigame events of the server (scripts/minigames: the Bomb Arena and
-- football), extended opcode 151, JSON.
--
-- While the player is in one, the server sends what the panel at the top of
-- the map shows, and { game = false } when it is over:
--   title, clock, seconds   the game and a countdown (counted down here)
--   score = { a, b, sa, sb }            football: the two teams and their goals
--   icons = { { item, text }, ... }     the Bomb Arena: barrels, range, speed
--   names = { { text, state }, ... }    who is in ("me", "in") and out ("out")
--   lines = { text, ... }, hint         plain lines, and how to play
-- Space is the action key meanwhile (drop a barrel, shoot the ball), sent
-- back as "act". Without this module the same action is the !b command.

local OPCODE = 151

local NAME_COLORS = { me = '#60f860', ['in'] = '#ffffff', out = '#707070' }
local TEAM_COLORS = { '#f75f5f', '#6fa8ff' }
local NAMES_PER_ROW = 3

local hud
local clockLabel
local clockText = ''
local deadline = 0
local clockEvent
local bound = false
local boundChat -- the chat's input the key is also bound on
local lastAct = 0

local function mapPanel()
    return modules.game_interface and modules.game_interface.getMapPanel()
end

-- the chat's input, when the chat is on
local function chatInput()
    local console = modules.game_console
    if not console or not console.isChatEnabled or not console.isChatEnabled() then
        return nil
    end
    return console.consoleTextEdit
end

local function onSpace()
    if not g_game.isOnline() then
        return
    end
    -- a name being typed in a window's field (the room's invitation) keeps
    -- its spaces: the action key is for the game screen
    local focused = rootWidget:getFocusedChild()
    while focused and focused.getFocusedChild and focused:getFocusedChild() do
        focused = focused:getFocusedChild()
    end
    if focused and focused:getClassName() == 'UITextEdit' and focused ~= chatInput() then
        return
    end
    local input = chatInput()
    local text = input and input:getText() or ''
    -- a sentence being written keeps its spaces
    if text:gsub(' ', '') ~= '' then
        return
    end
    -- (bound on the chat's input and on the root: one press, one action)
    local now = g_clock.millis()
    if now - lastAct < 80 then
        return true
    end
    lastAct = now
    local protocol = g_game.getProtocolGame()
    if protocol then
        protocol:sendExtendedOpcode(OPCODE, 'act')
    end
    -- the space this key also typed into an empty chat line goes away
    if input then
        scheduleEvent(function()
            local now = chatInput()
            if now and now:getText():gsub(' ', '') == '' then
                now:clearText()
            end
        end, 1)
    end
    return true
end

local function bind(on)
    if on == bound then
        return
    end
    bound = on
    -- the chat's input too: with the chat on (the owner, 2026-11-30: "o space
    -- tbm n funciona" with the chat on) the key must not depend on the input
    -- passing it on to the root
    local console = modules.game_console
    local input = console and console.consoleTextEdit
    if on then
        g_keyboard.bindKeyDown('Space', onSpace)
        if input then
            g_keyboard.bindKeyDown('Space', onSpace, input)
            boundChat = input
        end
    else
        g_keyboard.unbindKeyDown('Space', onSpace)
        if boundChat then
            g_keyboard.unbindKeyDown('Space', onSpace, boundChat)
            boundChat = nil
        end
    end
end

local function showClock()
    if not clockLabel then
        return
    end
    local left = math.max(0, math.ceil((deadline - g_clock.millis()) / 1000))
    if deadline <= 0 or left <= 0 then
        clockLabel:setVisible(false)
        return
    end
    clockLabel:setVisible(true)
    -- the last seconds in orange
    clockLabel:setColor(left <= 10 and '#f7a55f' or '#c0c0c0')
    clockLabel:setText(string.format('%s %d:%02d', clockText, math.floor(left / 60), left % 60))
end

local function close()
    bind(false)
    if clockEvent then
        removeEvent(clockEvent)
        clockEvent = nil
    end
    if hud then
        hud:destroy()
        hud = nil
    end
    clockLabel = nil
    deadline = 0
end

-- a piece of coloured text for setColoredText: no braces or commas inside
local function coloured(text, color)
    return string.format('{%s, %s}', tostring(text):gsub('[{},]', ''), color)
end

local function addLine(style, text)
    local label = g_ui.createWidget(style, hud)
    label:setText(tostring(text))
    return label
end

local function show(data)
    local parent = mapPanel()
    if not parent then
        return
    end
    if hud then
        hud:destroyChildren()
    else
        hud = g_ui.createWidget('MinigameHud', parent)
        hud:addAnchor(AnchorTop, 'parent', AnchorTop)
        hud:addAnchor(AnchorHorizontalCenter, 'parent', AnchorHorizontalCenter)
        hud:setMarginTop(8)
    end
    addLine('MinigameHudTitle', data.title or '')
    clockLabel = g_ui.createWidget('MinigameHudLine', hud)
    clockText = tostring(data.clock or '')
    local seconds = tonumber(data.seconds) or 0
    deadline = seconds > 0 and (g_clock.millis() + seconds * 1000) or 0

    local score = type(data.score) == 'table' and data.score or nil
    if score then
        local label = g_ui.createWidget('MinigameHudTitle', hud)
        label:setColoredText(string.format('%s  %d x %d  %s', coloured(score.a or '', TEAM_COLORS[1]),
            tonumber(score.sa) or 0, tonumber(score.sb) or 0, coloured(score.b or '', TEAM_COLORS[2])))
    end

    local icons = type(data.icons) == 'table' and data.icons or {}
    if #icons > 0 then
        local row = g_ui.createWidget('MinigameHudRow', hud)
        local chips = g_ui.createWidget('MinigameHudChips', row)
        chips:setWidth(#icons * 64 + (#icons - 1) * 10)
        for _, icon in ipairs(icons) do
            local chip = g_ui.createWidget('MinigameHudChip', chips)
            local item = g_ui.createWidget('MinigameHudIcon', chip)
            item:setItemId(tonumber(icon.item) or 0)
            local value = g_ui.createWidget('MinigameHudValue', chip)
            value:setText(tostring(icon.text or ''))
        end
    end

    local names = type(data.names) == 'table' and data.names or {}
    for first = 1, #names, NAMES_PER_ROW do
        local parts = {}
        for i = first, math.min(#names, first + NAMES_PER_ROW - 1) do
            local entry = names[i]
            parts[#parts + 1] = coloured(entry.text or '', NAME_COLORS[entry.state] or NAME_COLORS['in'])
        end
        local label = g_ui.createWidget('MinigameHudLine', hud)
        label:setColoredText(table.concat(parts, '   '))
    end

    for _, line in ipairs(type(data.lines) == 'table' and data.lines or {}) do
        addLine('MinigameHudLine', line)
    end
    if data.hint and data.hint ~= '' then
        addLine('MinigameHudHint', data.hint)
    end

    showClock()
    if not clockEvent then
        clockEvent = cycleEvent(showClock, 500)
    end
    bind(true)
end

local function onOpcode(protocol, opcode, buffer)
    local ok, data = pcall(json.decode, buffer)
    if ok and type(data) == 'table' and data.hub then
        -- the Eventos window's list (events.lua)
        onHub(data)
        return
    end
    if ok and type(data) == 'table' and data.invite then
        -- called to a room of the Bomb Arena (events.lua)
        onInvite(data.invite)
        return
    end
    if not ok or type(data) ~= 'table' or not data.game then
        close()
        return
    end
    show(data)
end

local function onGameEnd()
    close()
    eventsGameEnd()
end

function init()
    g_ui.importStyle('minigame')
    initEvents()
    ProtocolGame.registerExtendedOpcode(OPCODE, onOpcode)
    connect(g_game, { onGameStart = eventsGameStart, onGameEnd = onGameEnd })
end

function terminate()
    disconnect(g_game, { onGameStart = eventsGameStart, onGameEnd = onGameEnd })
    ProtocolGame.unregisterExtendedOpcode(OPCODE)
    close()
    terminateEvents()
end
