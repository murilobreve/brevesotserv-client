--[[
    Whether somebody is at the keyboard. Once a minute the server is told, on
    extended opcode OPCODE, in how many of the last 60 seconds a key or the
    mouse was used: a number from 0 to 60 and nothing else. Never which key,
    what was typed or where the mouse went. scripts/monitor/bot_watch.lua of
    brevesotserv reads it, for the staff alone.
]]

local OPCODE = 164
local LOOK = 500 -- ms: a look at the mouse is two numbers
local MINUTE = 60

local lookEvent
local mouse
local keyAt = 0
local startedAt = 0
local usedSecond = -1
local used = 0

local function inUse()
    local at = g_window.getMousePosition()
    local moved = mouse and (at.x ~= mouse.x or at.y ~= mouse.y)
    mouse = at
    local key = g_keyboard.lastKeyAt or 0
    local pressed = key ~= keyAt
    keyAt = key
    return moved or pressed or g_mouse.isPressed(MouseLeftButton) or g_mouse.isPressed(MouseRightButton)
end

local function restart()
    startedAt = g_clock.seconds()
    usedSecond = -1
    used = 0
end

local function look()
    local second = math.floor(g_clock.seconds() - startedAt)
    if inUse() and second ~= usedSecond then
        usedSecond = second
        used = used + 1
    end
    if second < MINUTE then
        return
    end
    local protocol = g_game.getProtocolGame()
    if protocol then
        protocol:sendExtendedOpcode(OPCODE, tostring(math.min(MINUTE, used)))
    end
    restart()
end

local function stop()
    if lookEvent then
        removeEvent(lookEvent)
        lookEvent = nil
    end
end

local function start()
    stop()
    mouse = nil
    keyAt = g_keyboard.lastKeyAt or 0
    restart()
    lookEvent = cycleEvent(look, LOOK)
end

function init()
    connect(g_game, { onGameStart = start, onGameEnd = stop })
    if g_game.isOnline() then
        start()
    end
end

function terminate()
    disconnect(g_game, { onGameStart = start, onGameEnd = stop })
    stop()
end
