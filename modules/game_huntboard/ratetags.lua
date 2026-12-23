-- The experience rate of a monster, a few small letters at the right of its
-- health bar: "x3" (the owner chose it among six on 2026-12-23; under the bar it
-- covered the monster). The same day: the icon on the name was not seen, large
-- words over it were ugly, and the chip was "muito grande e chamativo, tira o
-- preto de baixo e deixa x3xp sem o decimal e menor". No box: the font's own
-- outline reads on light and dark floors. One quiet colour, whole numbers only,
-- from the rate that rounds to x2 up, only on the player's floor. The loot and
-- rare monsters badges stay on the name (Creature::setBoostBadges).

RateTags = {}

-- from the point the map hands over (the middle of the bar, its top): past the
-- bar's right end, level with it and above a monster's icon or skull
local RIGHT_OF_BAR, BESIDE_BAR = 17, -2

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

-- `tenths`: 18 is 1.8, shown as x2. True when the monster shows a tag
function RateTags.set(creature, tenths)
    local rate = math.floor((tonumber(tenths) or 10) / 10 + 0.5)
    if rate < 2 then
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
    widget:setText('x' .. rate)
    widget:setMarginLeft(RIGHT_OF_BAR)
    widget:setMarginTop(BESIDE_BAR)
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
