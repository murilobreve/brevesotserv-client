-- The minigame events of the server (scripts/minigames: the Bomb Arena and
-- football), extended opcode 151, JSON.
--
-- While the player is in one, the server sends { game, title, phase, clock,
-- seconds, lines }: this module shows them in a small panel at the top of
-- the map (the clock counts down here) and makes Space the action key (drop
-- a barrel, shoot the ball), sent back as "act". { game = false } ends it.
-- Without this module the same action is the !b command.

local OPCODE = 151

local hud
local clockLabel
local clockText = ''
local deadline = 0
local clockEvent
local bound = false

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
    local input = chatInput()
    local text = input and input:getText() or ''
    -- a sentence being written keeps its spaces
    if text:gsub(' ', '') ~= '' then
        return
    end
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
end

local function bind(on)
    if on == bound then
        return
    end
    bound = on
    if on then
        g_keyboard.bindKeyDown('Space', onSpace)
    else
        g_keyboard.unbindKeyDown('Space', onSpace)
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
    local title = g_ui.createWidget('MinigameHudTitle', hud)
    title:setText(tostring(data.title or ''))
    clockLabel = g_ui.createWidget('MinigameHudLine', hud)
    clockText = tostring(data.clock or '')
    local seconds = tonumber(data.seconds) or 0
    deadline = seconds > 0 and (g_clock.millis() + seconds * 1000) or 0
    for _, line in ipairs(type(data.lines) == 'table' and data.lines or {}) do
        local label = g_ui.createWidget('MinigameHudLine', hud)
        label:setText(tostring(line))
    end
    showClock()
    if not clockEvent then
        clockEvent = cycleEvent(showClock, 500)
    end
    bind(true)
end

local function onOpcode(protocol, opcode, buffer)
    local ok, data = pcall(json.decode, buffer)
    if not ok or type(data) ~= 'table' or not data.game then
        close()
        return
    end
    show(data)
end

function init()
    g_ui.importStyle('minigame')
    ProtocolGame.registerExtendedOpcode(OPCODE, onOpcode)
    connect(g_game, { onGameEnd = close })
end

function terminate()
    disconnect(g_game, { onGameEnd = close })
    ProtocolGame.unregisterExtendedOpcode(OPCODE)
    close()
end
