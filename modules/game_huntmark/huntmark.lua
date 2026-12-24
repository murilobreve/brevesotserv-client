-- Where the hunt (or quest) teleport left the player: the server sends the
-- arrival (extended opcode 143, JSON { x, y, z, name }: hunt_tasks/
-- 05_teleport.lua, HuntTaskTeleport.markArrival) and the minimap shows the
-- teleport icon there, so the way back to the Voltar is easy to find. One
-- mark at a time: the next teleport moves it. It stays while the character
-- is online and goes away at logout (a temporary flag, not saved).

local OPCODE = 143
local ICON = '/game_brevespanel/images/teleport_small'

local mark -- { pos, name } of the mark on the minimap now
local path -- (below) the changes of floor since then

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
    path = {}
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
-- asks again from there. It goes back through the stairs it came by (`path`:
-- every change of floor since the arrival, { from, to }). A step of the
-- player's own ends it.
local HOME_LIMIT = 90000
local HOME_TRIES = 3 -- seconds he may stand still: then the walk ends there
local HOME_STILL = 1000 -- ms in one place: the walk ended, whatever isAutoWalking says
local STAIRS_COLOR = 210 -- the minimap's yellow: stairs, ladders and holes
path = {}
local homeUntil
local homeEvent
local homeTries = 0
local homeAt, homeAtSince -- where he is, and since when

local function near(a, b, range)
    return a.z == b.z and math.max(math.abs(a.x - b.x), math.abs(a.y - b.y)) <= range
end

function stopHome()
    homeUntil = nil
    if homeEvent then
        removeEvent(homeEvent)
        homeEvent = nil
    end
end

local function onPosition(player, newPos, oldPos)
    if not mark or not newPos or not oldPos or newPos.z == oldPos.z then
        return
    end
    if math.abs(newPos.x - oldPos.x) > 2 or math.abs(newPos.y - oldPos.y) > 2 then
        return -- a teleport, not a stair
    end
    homeTries = 0
    local last = path[#path]
    if last and near(newPos, last.from, 3) then
        path[#path] = nil
    else
        path[#path + 1] = { from = oldPos, to = newPos }
    end
end

-- from the foot (or the top) of the stair of `step`, through it
local function takeStair(player, step)
    local pos = player:getPosition()
    local best, bestFar, ladder
    for dx = -1, 1 do
        for dy = -1, 1 do
            local at = { x = step.to.x + dx, y = step.to.y + dy, z = step.to.z }
            local tile = g_map.getTile(at)
            if tile then
                local use
                for _, item in ipairs(tile:getItems()) do
                    if item:isForceUse() then
                        use = item
                    end
                end
                if use or g_map.getMinimapColor(at) == STAIRS_COLOR or tile:hasFloorChange() then
                    local far = math.abs(at.x - step.from.x) + math.abs(at.y - step.from.y)
                    if not best or far < bestFar then
                        best, bestFar, ladder = at, far, use
                    end
                end
            end
        end
    end
    if not best then
        return false
    end
    if ladder and near(pos, best, 1) then
        g_game.use(ladder)
    else
        player:autoWalk(best)
    end
    return true
end

local function lost(text)
    stopHome()
    modules.game_textmessage.displayFailureMessage(text)
end

local function homeStep()
    homeEvent = nil
    local player = g_game.getLocalPlayer()
    if not homeUntil or not mark or not player or g_clock.millis() > homeUntil then
        stopHome()
        return
    end
    local pos = player:getPosition()
    if near(pos, mark.pos, 2) and player:hasState(PlayerStates.Pz) then
        stopHome()
        player:stopAutoWalk()
        modules.game_hunttasks.goHome()
        return
    end
    -- (a step the server refuses leaves isAutoWalking true with nobody
    -- walking)
    local now = g_clock.millis()
    if player:isWalking() or not homeAt or homeAt.x ~= pos.x or homeAt.y ~= pos.y or homeAt.z ~= pos.z then
        if homeAt then
            homeTries = 0
        end
        homeAt, homeAtSince = pos, now
    end
    if homeTries == 0 and not player:isWalking() and not player:isAutoWalking() or now - homeAtSince >= HOME_STILL then
        homeTries, homeAtSince = homeTries + 1, now
        -- (twice as long while the server has not answered the last walk)
        if homeTries > (player:isAutoWalking() and 2 * HOME_TRIES or HOME_TRIES) then
            stopHome()
            player:stopAutoWalk()
            return
        end
        local step = path[#path]
        if step and step.to.z == pos.z then
            if not near(pos, step.to, 1) then
                player:autoWalk(step.to)
            elseif not takeStair(player, step) then
                lost(tr('The portal is on another floor: go back the way you came, with the stairs or the rope.'))
                return
            end
        elseif pos.z == mark.pos.z then
            player:autoWalk(mark.pos)
        else
            lost(tr('The portal is on another floor: go back the way you came, with the stairs or the rope.'))
            return
        end
    end
    homeEvent = scheduleEvent(homeStep, 500)
end

-- true when he is on his way
function walkHome()
    local player = g_game.getLocalPlayer()
    if not mark or not player then
        return false
    end
    local step = path[#path]
    local z = player:getPosition().z
    if not (step and step.to.z == z) and z ~= mark.pos.z then
        return false
    end
    stopHome()
    if g_game.isAttacking() then
        g_game.cancelAttack()
    end
    homeTries, homeAt = 0, nil
    homeUntil = g_clock.millis() + HOME_LIMIT
    homeStep()
    return true
end

function init()
    ProtocolGame.registerExtendedJSONOpcode(OPCODE, onArrival)
    connect(g_game, { onGameEnd = clear })
    connect(LocalPlayer, { onPositionChange = onPosition })
end

function terminate()
    stopHome()
    ProtocolGame.unregisterExtendedJSONOpcode(OPCODE)
    disconnect(g_game, { onGameEnd = clear })
    disconnect(LocalPlayer, { onPositionChange = onPosition })
    clear()
end
