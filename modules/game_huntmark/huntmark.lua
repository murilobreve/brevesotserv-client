-- Where the hunt (or quest) teleport left the player: the server sends the
-- arrival (extended opcode 143, JSON { x, y, z, name }: hunt_tasks/
-- 05_teleport.lua, HuntTaskTeleport.markArrival) and the minimap shows the
-- teleport icon there, so the way back to the Voltar is easy to find. One
-- mark at a time: the next teleport moves it. It stays while the character
-- is online and goes away at logout (a temporary flag, not saved).

local OPCODE = 143
local ICON = '/game_brevespanel/images/teleport_small'

local mark -- { pos, name } of the mark on the minimap now

local function minimap()
    local module = modules.game_minimap
    local ok, widget = pcall(function()
        return module and module.getMiniMapUi and module.getMiniMapUi()
    end)
    return ok and widget or nil
end

local function clear()
    local widget = minimap()
    if mark and widget then
        local flag = widget:getFlag(mark.pos)
        if flag then
            flag:destroy()
        end
    end
    mark = nil
end

local function onArrival(protocol, opcode, data)
    if type(data) ~= 'table' or not tonumber(data.x) then
        return
    end
    clear()
    local widget = minimap()
    if not widget then
        return
    end
    local pos = { x = tonumber(data.x), y = tonumber(data.y), z = tonumber(data.z) }
    local name = tostring(data.name or '')
    widget:addFlag(pos, ICON, tr('Way back'), true)
    mark = { pos = pos, name = name }
end

-- "Voltar à cidade" out in the hunt: the character walks to the way back and
-- asks again from there. Another step of the player's own ends it.
local HOME_LIMIT = 60000
local homeUntil
local homeEvent

local function stopHome()
    homeUntil = nil
    if homeEvent then
        removeEvent(homeEvent)
        homeEvent = nil
    end
end

local function homeStep()
    homeEvent = nil
    local player = g_game.getLocalPlayer()
    if not homeUntil or not mark or not player or g_clock.millis() > homeUntil then
        stopHome()
        return
    end
    local pos = player:getPosition()
    if pos.z == mark.pos.z and math.max(math.abs(pos.x - mark.pos.x), math.abs(pos.y - mark.pos.y)) <= 2 and player:hasState(PlayerStates.Pz) then
        stopHome()
        player:stopAutoWalk()
        modules.game_hunttasks.goHome()
        return
    end
    if not player:isWalking() and not player:isAutoWalking() then
        -- stopped on the way: by a monster, or by the player
        stopHome()
        return
    end
    homeEvent = scheduleEvent(homeStep, 300)
end

-- true when he is on his way
function walkHome()
    local player = g_game.getLocalPlayer()
    if not mark or not player or player:getPosition().z ~= mark.pos.z then
        return false
    end
    stopHome()
    if g_game.isAttacking() then
        g_game.cancelAttack()
    end
    if not player:autoWalk(mark.pos) then
        return false
    end
    homeUntil = g_clock.millis() + HOME_LIMIT
    homeEvent = scheduleEvent(homeStep, 1200)
    return true
end

function init()
    ProtocolGame.registerExtendedJSONOpcode(OPCODE, onArrival)
    connect(g_game, { onGameEnd = clear })
end

function terminate()
    stopHome()
    ProtocolGame.unregisterExtendedJSONOpcode(OPCODE)
    disconnect(g_game, { onGameEnd = clear })
    clear()
end
