-- The experience rate of a monster, small under its health bar: "xp x1.8"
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
    end
    widget:setText(string.format('xp x%.1f', tenths / 10))
    widget:setColor(tenths >= HOT_FROM and HOT_COLOR or COLOR)
    widget:resizeToText()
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
