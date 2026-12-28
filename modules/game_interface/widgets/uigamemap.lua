UIGameMap = extends(UIMap, 'UIGameMap')

function UIGameMap.create()
    local gameMap = UIGameMap.internalCreate()
    gameMap:setKeepAspectRatio(true)
    gameMap:setVisibleDimension({
        width = 23, -- matches MAP_VISIBLE_WIDTH / HEIGHT in gameinterface.lua
        height = 13
    })
    -- the zoom is the visible height: the engine's default (11 rows) would
    -- shrink the view back to 19 x 11 on the next resize
    gameMap:setZoom(13)
    gameMap:setDrawLights(true)
    return gameMap
end

-- A click whose hand moved a little (a trackpad, a mouse on its way) becomes a
-- drag for the engine, and was lost. It is over at once, on the square where it
-- began; the floor, that nobody drags, may slip a little into the next one.
UIGameMap.CLICK_SLIP = 400 -- ms from the start of the drag to its end
local SLIP_PIXELS = 24

local function isSlip(map, mousePos)
    local thing, tile = map.currentDragThing, map:getTile(mousePos)
    if not thing or not tile or g_clock.millis() - map.dragStart >= UIGameMap.CLICK_SLIP then
        return false
    end
    if Position.equals(tile:getPosition(), map.dragFrom) then
        return true
    end
    return thing:isItem() and thing:isNotMoveable()
        and math.max(math.abs(mousePos.x - map.dragAt.x), math.abs(mousePos.y - map.dragAt.y)) <= SLIP_PIXELS
end

function UIGameMap:onDragEnter(mousePos)
    local tile = self:getTile(mousePos)
    if not tile then
        return false
    end

    local thing = tile:getTopMoveThing()
    if not thing then
        return false
    end

    if thing:isItem() and not thing:isNotMoveable() then
        UIDragIcon:display(thing)
    end

    self.currentDragThing = thing
    self.dragFrom = tile:getPosition()
    self.dragAt = mousePos
    self.dragStart = g_clock.millis()

    -- Use native cursor when enabled, otherwise use custom cursor
    if modules.client_options and modules.client_options.getOption('nativeCursor') then
        g_window.setSystemCursor('cross')
    else
        g_mouse.pushCursor('target')
    end
    self.allowNextRelease = false
    return true
end

function UIGameMap:onDragLeave(droppedWidget, mousePos)
    -- (both buttons are a look: with the right one let go before, the left one
    -- alone would walk there)
    self.allowNextRelease = not droppedWidget and isSlip(self, mousePos)
        and (not self.rightPressed or g_mouse.isPressed(MouseRightButton))
    self.currentDragThing = nil
    self.hoveredWho = nil
    -- Restore cursor
    if modules.client_options and modules.client_options.getOption('nativeCursor') then
        g_window.restoreMouseCursor()
    else
        g_mouse.popCursor('target')
    end
    UIDragIcon:hide()
    return not self.allowNextRelease
end

function UIGameMap:onDrop(widget, mousePos)
    if not self:canAcceptDrop(widget, mousePos) then
        return false
    end

    local tile = self:getTile(mousePos)
    if not tile then
        return false
    end

    local thing = widget.currentDragThing
    local thingPos = thing:getPosition()
    if not thingPos or widget == self and isSlip(self, mousePos) then
        return false
    end

    local thingTile = thing:getTile()
    if thingPos.x ~= 65535 then
        if not thingTile then
            return false
        end
        if thingTile:getThingStackPos(thing) == -1 then
            return false
        end
    end

    local toPos = tile:getPosition()
    if thingPos.x == toPos.x and thingPos.y == toPos.y and thingPos.z == toPos.z then
        return false
    end

    if thing:isItem() and thing:getCount() > 1 then
        modules.game_interface.moveStackableItem(thing, toPos)
    else
        g_game.move(thing, toPos, 1)
    end

    UIDragIcon:hide()
    return true
end

function UIGameMap:onMousePress(mousePos, mouseButton)
    self.rightPressed = mouseButton == MouseRightButton or g_mouse.isPressed(MouseRightButton)
    if not self:isDragging() then
        self.allowNextRelease = true
    end
end

-- The mark beside the name of a monster of the Exaltation Forge (a blue arrow
-- with 1 to 5, or a fiendish face) says what it is when the mouse rests on it:
-- never while the mouse moves or in a fight, where it would cover the map.
local REST = 500 -- ms the mouse stays still
local STAY = 6000 -- ms the words stay
local MODIFICATION, INFLUENCED, FIENDISH = 1, 4, 5
local movedAt, restEvent, stayEvent = 0, nil, nil

local function markText(creature)
    if not creature or not creature:isMonster() or not creature.getIcons then
        return nil
    end
    for _, icon in ipairs(creature:getIcons()) do
        if icon[2] == MODIFICATION and icon[1] == INFLUENCED then
            return tr('Influenced monster: it has more health and hits harder, but gives more experience and dust for the Exaltation Forge.')
                .. '\n' .. tr('The number, from 1 to 5, is its strength.')
        elseif icon[2] == MODIFICATION and icon[1] == FIENDISH then
            return tr('Fiendish monster: far stronger, it gives a lot of experience and slivers for the Exaltation Forge.')
        end
    end
end

-- the creature on the square under the mouse, or the next one below or to the
-- right: a monster is drawn up and to the left of its square, the mark over it
local function markUnder(map, mousePos)
    local pos = map:getPosition(mousePos)
    if not pos then
        return nil
    end
    for _, step in ipairs({ { 0, 0 }, { 0, 1 }, { 1, 1 }, { 1, 0 } }) do
        local tile = g_map.getTile({ x = pos.x + step[1], y = pos.y + step[2], z = pos.z })
        local creature = tile and tile:getTopCreature()
        if creature then
            return markText(creature)
        end
    end
end

local function hideMark()
    if stayEvent then
        removeEvent(stayEvent)
        stayEvent = nil
        g_tooltip.hide()
    end
end

local function onRest(map)
    restEvent = nil
    if map:isDestroyed() then
        return
    end
    local left = REST - (g_clock.millis() - movedAt)
    if left > 0 then
        restEvent = scheduleEvent(function() onRest(map) end, left)
        return
    end
    if not g_game.isOnline() or g_game.isAttacking() or not map:isHovered() or map:isDragging() then
        return
    end
    local text = markUnder(map, g_window.getMousePosition())
    if text then
        g_tooltip.display(text)
        stayEvent = scheduleEvent(hideMark, STAY)
    end
end

function UIGameMap:onMouseMove()
    movedAt = g_clock.millis()
    hideMark()
    if not restEvent then
        restEvent = scheduleEvent(function() onRest(self) end, REST)
    end
    return false
end

function UIGameMap:onHoverChange(hovered)
    if not hovered then
        hideMark()
    end
end

-- Fire, energy and poison on the floor. Over a quest chest they took the click,
-- and the chest did not open until they burned out.
local FIELDS = {}
for _, range in ipairs({ { 1998, 2000 }, { 2118, 2127 }, { 2131, 2138 }, { 2140, 2140 }, { 7465, 7473 },
    { 10069, 10071 }, { 10181, 10182 }, { 21465, 21465 }, { 23365, 23368 }, { 31380, 31380 } }) do
    for id = range[1], range[2] do
        FIELDS[id] = true
    end
end

local function isField(thing)
    return thing:isItem() and FIELDS[thing:getId()] == true
end

local function getUseThing(tile)
    local top = tile:getTopUseThing()
    if not top or not isField(top) then
        return top
    end
    for _, thing in ipairs(tile:getThings()) do
        if thing:isItem() and not isField(thing) and not thing:isGround() and not thing:isGroundBorder()
            and not thing:isOnBottom() and not thing:isOnTop() then
            return thing
        end
    end
    return top
end

function UIGameMap:onMouseRelease(mousePosition, mouseButton)
    if not self.allowNextRelease then
        return true
    end

    local autoWalkPos = self:getPosition(mousePosition)

    -- happens when clicking outside of map boundaries
    if not autoWalkPos then
        return false
    end

    local localPlayerPos = g_game.getLocalPlayer():getPosition()
    if autoWalkPos.z ~= localPlayerPos.z then
        local dz = autoWalkPos.z - localPlayerPos.z
        autoWalkPos.x = autoWalkPos.x + dz
        autoWalkPos.y = autoWalkPos.y + dz
        autoWalkPos.z = localPlayerPos.z
    end

    local lookThing
    local useThing
    local creatureThing
    local multiUseThing
    local attackCreature

    local tile = self:getTile(mousePosition)
    if tile then
        lookThing = tile:getTopLookThing()
        useThing = getUseThing(tile)
        creatureThing = tile:getTopCreature()
    end

    local autoWalkTile = g_map.getTile(autoWalkPos)
    if autoWalkTile then
        attackCreature = autoWalkTile:getTopCreature()
    end

    local ret = modules.game_interface.processMouseAction(mousePosition, mouseButton, autoWalkPos, lookThing, useThing,
        creatureThing, attackCreature)
    if ret then
        self.allowNextRelease = false
    end

    return ret
end

function UIGameMap:canAcceptDrop(widget, mousePos)
    if not widget or not widget.currentDragThing then
        return false
    end

    local children = rootWidget:recursiveGetChildrenByPos(mousePos)
    for i = 1, #children do
        local child = children[i]
        if child == self then
            return true
        elseif not child:isPhantom() then
            return false
        end
    end

    error('Widget ' .. self:getId() .. ' not in drop list.')
    return false
end
