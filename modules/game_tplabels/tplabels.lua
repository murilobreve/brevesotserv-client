-- Teleport labels: the server sends the list of teleports with their names
-- when the client asks for it (extended opcode 126, JSON). Each one in sight on the
-- player's floor gets its name fixed over the tile, in the same orange as
-- the old floating text, instead of text that blinks every few seconds.
-- A hunt with a monster (the Christmas village) shows it small over the
-- teleport, its level under it, and its name while the player is beside it.
-- The Linked Tasks' portals have their number too: the steps done are faint,
-- the player's own is in gold, and so is the portal that leads to it.
-- The client answers "ok" so the server stops the floating text.

local OPCODE = 126
local RANGE_X, RANGE_Y = 9, 7

local labels = {}   -- { pos = {x,y,z}, text, level = the hunt's or nil, plate = bool,
                    -- outfit = its monster's or nil, step = of the Linked Tasks, mine = bool }
local shown = {}    -- key -> widget
local refreshEvent
local seen = {}     -- keys already faded in once, so a re-attach does not blink

local function key(p)
    return p.x .. ':' .. p.y .. ':' .. p.z
end

local function viewRange()
    local panel = modules.game_interface and modules.game_interface.getMapPanel()
    local dim = panel and panel:getVisibleDimension()
    if not dim or dim.width <= 0 then
        return RANGE_X, RANGE_Y
    end
    -- the plate pokes above its tile, so the top row is left out
    return math.floor((dim.width - 1) / 2), math.floor((dim.height - 1) / 2) - 1
end

local function tileWidth()
    local panel = modules.game_interface and modules.game_interface.getMapPanel()
    if not panel then
        return 32
    end
    local dim = panel:getVisibleDimension()
    if not dim or dim.width <= 0 then
        return 32
    end
    return math.min(panel:getWidth() / dim.width, panel:getHeight() / dim.height)
end

-- the Linked Task the player is at (past the last one when all are done)
local function ownStep()
    local tasks = modules.game_hunttasks
    local state = tasks and tasks.getState and tasks.getState()
    local trail = state and state.trail
    return trail and tonumber(trail.index) or nil
end

-- the monster, level and name of a hunt's portal
local function fillHunt(widget, label, me)
    local own, source = ownStep(), label
    if label.mine then
        source = nil
        for _, other in ipairs(labels) do
            if other.step and other.step == own then
                source = other
            end
        end
    end
    local near = math.abs(label.pos.x - me.x) <= 1 and math.abs(label.pos.y - me.y) <= 2
    local current = label.mine or label.step and label.step == own
    local name = label.text
    if label.step and not near and not current then
        name = tostring(label.step)
    elseif not label.step and not near and not label.mine then
        name = ''
    end
    local drawn = table.concat({ name, own or 0, tileWidth() }, '|')
    if widget.drawn == drawn then
        return
    end
    widget.drawn = drawn
    -- a big monster fills its tile and a bit more, a small one half of it
    -- (the ring of chain of the Linked Tasks stays clean: only words, over and
    -- under its 1.6 tiles)
    local size = math.floor(tileWidth() * (label.mine and 1.6 or 1.2))
    widget.creature:setSize({ width = size, height = size })
    widget.creature:setCreatureSize(size)
    widget.creature:setVisible(source ~= nil and not label.mine)
    if source and not label.mine then
        widget.creature:setOutfit(source.outfit)
    end
    if label.mine then
        widget.level:setText(source and source.text or '')
    else
        widget.level:setText(source and source.level and 'level ' .. source.level or '')
    end
    widget.name:setText(name)
    widget.name:setColor(current and '#ffd75e' or '#fe6500')
    widget.creature:setOpacity(label.step and own and label.step < own and 0.45 or 1)
    widget:setHeight(widget.name:getHeight() + size + widget.level:getHeight())
end

local function makeWidget(label)
    if label.outfit or label.mine then
        local widget = g_ui.createWidget('TeleportHunt')
        widget:setId('tplabel_' .. key(label.pos))
        widget.mine = label.mine
        return widget
    end
    local widget = g_ui.createWidget(label.plate and 'TeleportPlate' or 'TeleportLabel')
    widget:setId('tplabel_' .. key(label.pos))
    if label.level then
        -- the level under the name, paler: "Dragons" / "level 60"
        widget:setColoredText(string.format('{%s, #fe6500}{\nlevel %d, #f0e6d0}', label.text:gsub('[{}]', ''), label.level))
    else
        widget:setText(label.text)
    end
    widget:resizeToText()
    return widget
end

local function place(widget)
    -- centred over the tile, where the old floating text used to appear
    local tw = tileWidth()
    if widget.creature then
        -- the monster stands on the portal, its level at the foot of the tile
        widget:setMarginLeft(math.floor((tw - widget:getWidth()) / 2))
        widget:setMarginTop(math.floor(tw + 6 - widget:getHeight()))
        if widget.mine then
            -- in the ring of chain, that stands up and to the left of its tile
            widget:setMarginLeft(widget:getMarginLeft() - math.floor(tw * 0.47))
            widget:setMarginTop(math.floor(tw * 0.78) + widget.level:getHeight() - widget:getHeight())
        end
        return
    end
    widget:setMarginLeft(math.floor((tw - widget:getWidth()) / 2))
    widget:setMarginTop(-math.floor(widget:getHeight() * 0.5))
end

-- Labels of one row that would overlap (the temple's "Teleportes" and
-- "Trainers" stand on next-door teleports, and both centred read
-- "TelepoTrainers"): from left to right, a label that would run into the
-- last one left on the line goes up one line. Runs after place().
local function separate(wanted)
    local tw = tileWidth()
    local rows = {}
    for k, label in pairs(wanted) do
        local widget = shown[k]
        if widget and not widget:isDestroyed() and not widget.creature then
            local row = label.pos.y .. ':' .. label.pos.z
            rows[row] = rows[row] or {}
            table.insert(rows[row], { x = label.pos.x, widget = widget })
        end
    end
    for _, row in pairs(rows) do
        if #row > 1 then
            table.sort(row, function(a, b) return a.x < b.x end)
            local lastRight
            for _, entry in ipairs(row) do
                local width = entry.widget:getWidth()
                local left = entry.x * tw + (tw - width) / 2
                if lastRight and left < lastRight + 2 then
                    entry.widget:setMarginTop(entry.widget:getMarginTop() - entry.widget:getHeight())
                else
                    lastRight = left + width
                end
            end
        end
    end
end

local function alive(widget)
    -- the map drops attached widgets when it re-reads a tile from the server
    return widget and not widget:isDestroyed() and widget:getParent() ~= nil
end

local function clear()
    for k, widget in pairs(shown) do
        if not widget:isDestroyed() then
            widget:destroy()
        end
        shown[k] = nil
    end
end

local function refresh()
    local player = g_game.getLocalPlayer()
    if not player or #labels == 0 then
        return
    end
    local me = player:getPosition()
    if not me then
        return
    end
    local rx, ry = viewRange()
    local wanted = {}
    local own, before = ownStep(), false
    for _, label in ipairs(labels) do
        local p = label.pos
        if label.step and label.step == own and p.z == me.z and math.abs(p.x - me.x) <= 1 and math.abs(p.y - me.y) <= 2 then
            before = true
        end
        if p.z == me.z and math.abs(p.x - me.x) <= rx and p.y - me.y >= -ry and p.y - me.y <= ry + 1 then
            wanted[key(p)] = label
        end
    end
    for k, widget in pairs(shown) do
        if not wanted[k] or not alive(widget) then
            if not widget:isDestroyed() then
                widget:destroy()
            end
            shown[k] = nil
        end
    end
    for k, label in pairs(wanted) do
        local widget = shown[k]
        if not widget then
            local tile = g_map.getTile(label.pos)
            if tile then
                widget = makeWidget(label)
                widget.onDetached = function()
                    addEvent(refresh)
                end
                tile:attachWidget(widget)
                widget:lower() -- (under the panels over the map)
                shown[k] = widget
                if seen[k] then
                    widget:setOpacity(1)
                else
                    seen[k] = true
                    g_effects.fadeIn(widget, 250)
                end
            end
        end
        if widget then
            if widget.creature then
                fillHunt(widget, label, me)
            end
            place(widget)
        end
    end
    separate(wanted)
    -- the difficulties of his Linked step, at its portal (traildoor.lua)
    local tasks = modules.game_hunttasks
    if tasks and tasks.atOwnStep then
        tasks.atOwnStep(before)
    end
end

local function scheduleRefresh()
    if refreshEvent then
        removeEvent(refreshEvent)
    end
    refreshEvent = scheduleEvent(function()
        refreshEvent = nil
        refresh()
    end, 50)
end

local function onLabels(protocol, opcode, buffer)
    local ok, data = pcall(function() return json.decode(buffer) end)
    if not ok or type(data) ~= 'table' then
        return
    end
    clear()
    labels = {}
    for _, item in ipairs(data) do
        if item.x and item.t then
            local o = type(item.o) == 'table' and item.o or nil
            labels[#labels + 1] = {
                pos = { x = item.x, y = item.y, z = item.z },
                text = item.t,
                level = tonumber(item.l),
                plate = item.b ~= nil,
                outfit = o and { type = o[1], head = o[2], body = o[3], legs = o[4], feet = o[5], addons = o[6], auxType = o[7], mount = 0 } or nil,
                step = tonumber(item.s),
                mine = item.m ~= nil,
            }
        end
    end
    protocol:sendExtendedOpcode(OPCODE, 'ok')
    scheduleRefresh()
end

local function onPositionChange(creature)
    if creature:isLocalPlayer() then
        scheduleRefresh()
    end
end

-- the teleports with a name ({ pos = {x, y, z}, text }): the Hunter's Journey
-- (game_journey) notices the player next to the one of the hunts
function getLabels()
    return labels
end

local tick
local function loop()
    refresh()
    tick = scheduleEvent(loop, 1000)
end

local function requestLabels()
    local protocol = g_game.getProtocolGame()
    if protocol then
        protocol:sendExtendedOpcode(OPCODE, 'get')
    end
end

local function onGameStart()
    scheduleEvent(requestLabels, g_game.spreadDelay(500, 2500))
    if not tick then
        loop()
    end
end

local function onGameEnd()
    if tick then
        removeEvent(tick)
        tick = nil
    end
    clear()
    labels = {}
    seen = {}
end

function init()
    g_ui.importStyle('tplabels')
    ProtocolGame.registerExtendedOpcode(OPCODE, onLabels)
    connect(LocalPlayer, { onPositionChange = onPositionChange })
    connect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
    if g_game.isOnline() then
        onGameStart()
    end
end

function terminate()
    disconnect(LocalPlayer, { onPositionChange = onPositionChange })
    disconnect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
    ProtocolGame.unregisterExtendedOpcode(OPCODE)
    onGameEnd()
end
