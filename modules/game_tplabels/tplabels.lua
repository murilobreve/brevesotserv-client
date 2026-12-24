-- Teleport labels: the server sends the list of teleports with their names
-- when the client asks for it (extended opcode 126, JSON). Each one in sight on the
-- player's floor gets its name fixed over the tile, in the same orange as
-- the old floating text, instead of text that blinks every few seconds.
-- The client answers "ok" so the server stops the floating text.

local OPCODE = 126
local RANGE_X, RANGE_Y = 9, 7

local labels = {}   -- { pos = {x,y,z}, text, level = the hunt's or nil, plate = bool }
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

local function makeWidget(label)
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
        if widget and not widget:isDestroyed() then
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
    for _, label in ipairs(labels) do
        local p = label.pos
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
            place(widget)
        end
    end
    separate(wanted)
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
            labels[#labels + 1] = { pos = { x = item.x, y = item.y, z = item.z }, text = item.t, level = tonumber(item.l), plate = item.b ~= nil }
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
