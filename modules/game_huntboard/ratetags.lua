-- The experience rate of a monster, a small dark chip under its health bar: "XP x1,8"
-- (the owner, 2026-12-23: the icon on the name was not seen, and large words
-- over it were "meio feio... mais discreto, menorzinho, embaixo da barra").
-- One soft colour, warmer only near the top rate; from SHOW_FROM up, only on
-- the player's floor. The loot and rare monsters badges stay on the name
-- (Creature::setBoostBadges).

RateTags = {}

local SHOW_FROM = 13 -- tenths: x1.3
local UNDER_BAR = 6
local COLOR, HOT_FROM, HOT_COLOR = '#e6cf8a', 25, '#f7b267'

local shown = {} -- creature id -> widget
local owners = {}

-- the map draws names only inside its own picture, but a widget over a
-- creature at the edge went on over the bar and the side panels: there it is
-- clear, never hidden (a hidden one is not moved, so it would not come back)
local mapRect, mapRectAt = nil, 0

-- the picture inside the map's panel, as UIMap::updateMapSize and
-- updateFillView lay it (Lua cannot read it); read again 5 times a second
local function pictureRect()
    local now = g_clock.millis()
    if mapRect and now - mapRectAt < 200 then
        return mapRect
    end
    local map = modules.game_interface and modules.game_interface.getMapPanel()
    if not map then
        return nil
    end
    local area = map:getPaddingRect()
    local width, height = area.width - 2, area.height - 2
    local seen = map:getVisibleDimension()
    local columns, rows = seen.width, seen.height
    if map.isFillViewEnabled and map:isFillViewEnabled() then
        local odd = function(n) return n % 2 == 0 and n + 1 or n end
        rows = odd(math.max(map:getZoom(), 3))
        columns = odd(math.max(math.floor(map:getZoom() * 15 / 11 + 0.5), 3))
    end
    local tile = math.min(width / columns, height / rows)
    local w, h = math.min(width, seen.width * tile), math.min(height, seen.height * tile)
    if not map:isKeepAspectRatioEnabled() and not (map.isFillViewEnabled and map:isFillViewEnabled()) then
        w, h = width, height
    end
    mapRect = { x = area.x + (area.width - w) / 2, y = area.y + (area.height - h) / 2, width = w, height = h }
    mapRectAt = now
    return mapRect
end

-- the monster under the tag shows too: at the bottom edge the tag stood alone
local FEET = 24

local function clipToMap(widget)
    local rect = pictureRect()
    if not rect then
        return
    end
    local pos = widget:getPosition()
    local inside = pos.x >= rect.x and pos.y >= rect.y
        and pos.x + widget:getWidth() <= rect.x + rect.width and pos.y + widget:getHeight() + FEET <= rect.y + rect.height
    if widget.inside ~= inside then
        widget.inside = inside
        widget:setOpacity(inside and 1 or 0)
    end
end

local function sameFloor(creature)
    local player = g_game.getLocalPlayer()
    local mine, his = player and player:getPosition(), creature and creature:getPosition()
    return mine ~= nil and his ~= nil and mine.z == his.z
end

function RateTags.remove(creature)
    local id = creature:getId()
    local widget = shown[id]
    shown[id], owners[id] = nil, nil
    if widget and not widget:isDestroyed() then
        widget:destroy()
    end
end

-- `tenths`: 18 is x1.8. True when the monster shows a tag
function RateTags.set(creature, tenths)
    tenths = tonumber(tenths) or 10
    if tenths < SHOW_FROM then
        RateTags.remove(creature)
        return false
    end
    local id = creature:getId()
    local widget = shown[id]
    if not widget or widget:isDestroyed() or not widget:getParent() then
        widget = g_ui.createWidget('HuntRateTag')
        creature:attachWidget(widget)
        if not widget:getParent() then
            widget:destroy()
            return false
        end
        shown[id], owners[id] = widget, creature
        -- under the boxes of the HUD, which are children of the same panel
        widget:lower()
        widget.onGeometryChange = clipToMap
    end
    widget:setText('XP x' .. oneDecimal(tenths / 10))
    widget:setColor(tenths >= HOT_FROM and HOT_COLOR or COLOR)
    local text = widget:getTextSize()
    widget:setSize({ width = text.width + 8, height = text.height + 2 })
    -- the map hands the point over the middle of the head
    widget:setMarginLeft(-math.floor(widget:getWidth() / 2))
    widget:setMarginTop(UNDER_BAR)
    widget:setVisible(sameFloor(creature))
    return true
end

function RateTags.onPlayerMove(_, newPos, oldPos)
    if newPos and oldPos and newPos.z == oldPos.z then
        return
    end
    for id, widget in pairs(shown) do
        if not widget:isDestroyed() then
            widget:setVisible(sameFloor(owners[id]))
        end
    end
end

function RateTags.clear()
    for _, widget in pairs(shown) do
        if not widget:isDestroyed() then
            widget:destroy()
        end
    end
    shown, owners = {}, {}
end
