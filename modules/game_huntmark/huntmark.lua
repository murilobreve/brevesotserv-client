-- Where the hunt (or quest) teleport left the player: the server sends the
-- arrival (extended opcode 143, JSON { x, y, z, name }: hunt_tasks/
-- 05_teleport.lua, HuntTaskTeleport.markArrival) and the minimap shows the
-- teleport icon there, so the way back to the Voltar is easy to find. One
-- mark at a time: the next teleport moves it. It is put away while the
-- character is out of that hunt, and forgotten at logout (a temporary flag,
-- not saved).

local OPCODE = 143
local ICON = '/game_brevespanel/images/teleport_small'

local mark -- { pos, name, away } of the mark now (`away`: put away)
local path -- (below) the changes of floor since then
local leftAt -- (below) where a teleport took him from, until he is back
local lastPos
local homeUntil -- (below) set while he walks back

local function minimap()
    local module = modules.game_minimap
    local ok, widget = pcall(function()
        return module and module.getMiniMapUi and module.getMiniMapUi()
    end)
    return ok and widget or nil
end

-- (a flag of the player's own on that tile stays)
local function show(on)
    local widget = minimap()
    local flag = widget and widget:getFlag(mark.pos)
    if on and widget then
        widget:addFlag(mark.pos, ICON, tr('Way back'), true)
    elseif flag and flag.icon == ICON then
        flag:destroy()
    end
    mark.away = not on
end

local function clear()
    if mark then
        show(false)
    end
    mark = nil
    path = {}
    leftAt, lastPos = nil, nil
end

local function onArrival(protocol, opcode, data)
    if type(data) ~= 'table' or not tonumber(data.x) then
        return
    end
    clear()
    if homeUntil then -- he chose another hunt on the way home: there he stays
        stopHome()
        g_game.getLocalPlayer():stopAutoWalk()
    end
    if not minimap() then
        return
    end
    mark = { pos = { x = tonumber(data.x), y = tonumber(data.y), z = tonumber(data.z) }, name = tostring(data.name or '') }
    show(true)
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

-- a teleport, not a step nor a stair
local function isJump(a, b)
    return math.abs(a.x - b.x) > 2 or math.abs(a.y - b.y) > 2
end

-- Out of the hunt (its way back, "Voltar à cidade", a temple scroll) a
-- teleport ends at another protected place: the mark is put away there, so the
-- walk never looks for the portal of an older hunt. Taken back to where he was
-- (an event is over) he has it again. A hunt's own teleports leave it alone.
local ARRIVAL_ROOM = 10 -- sqm: the protected tiles round an arrival end before

local function onPosition(player, newPos, oldPos)
    if not mark or not newPos or not oldPos then
        return
    end
    -- (a teleport that comes while the next step is already being shown gives
    -- no event: hence lastPos)
    local from = lastPos or oldPos
    lastPos = newPos
    if isJump(newPos, from) then
        if leftAt and near(newPos, leftAt, 3) then
            leftAt = nil
            show(true)
        else
            leftAt = leftAt or from
        end
    end
    if isJump(newPos, oldPos) then
        return
    end
    if leftAt and player:hasState(PlayerStates.Pz) then
        if near(newPos, mark.pos, ARRIVAL_ROOM) then
            leftAt = nil
        end
        show(not leftAt)
    end
    if mark.away or newPos.z == oldPos.z then
        return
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
    -- (or past it: the last step may fall into the way back itself, and from
    -- the other side the server takes him home as well)
    if (leftAt or isJump(pos, lastPos or pos) or near(pos, mark.pos, 2)) and player:hasState(PlayerStates.Pz) then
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
    if not mark or mark.away or not player then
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

local function onGameEnd()
    stopHome()
    clear()
end

function init()
    ProtocolGame.registerExtendedJSONOpcode(OPCODE, onArrival)
    connect(g_game, { onGameEnd = onGameEnd })
    connect(LocalPlayer, { onPositionChange = onPosition })
end

function terminate()
    stopHome()
    ProtocolGame.unregisterExtendedJSONOpcode(OPCODE)
    disconnect(g_game, { onGameEnd = onGameEnd })
    disconnect(LocalPlayer, { onPositionChange = onPosition })
    clear()
end
