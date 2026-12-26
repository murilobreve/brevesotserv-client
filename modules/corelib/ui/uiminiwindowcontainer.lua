-- @docclass
UIMiniWindowContainer = extends(UIWidget, 'UIMiniWindowContainer')

function UIMiniWindowContainer.create()
    local container = UIMiniWindowContainer.internalCreate()
    container.scheduledWidgets = {}
    container:setFocusable(false)
    container:setPhantom(true)
    return container
end

-- a window open in the column, with all that UIMiniWindow:minimize touches
local function canFold(child)
    if not child:isVisible() or child:isOn() or not child.minimize or not child.minimizedHeight or child:getHeight() <= child.minimizedHeight then
        return false
    end
    for _, id in ipairs({ 'contentsPanel', 'miniwindowScrollBar', 'bottomResizeBorder', 'minimizeButton' }) do
        if not child:getChildById(id) then
            return false
        end
    end
    return child:getChildById('minimizeButton'):isExplicitlyVisible()
end

local function isBag(child)
    return child:getStyleName() == 'ContainerWindow'
end

-- the windows in the order they fold when room is short: first the one the
-- player asked for the longest ago, then the bags, and last the ones that are
-- not there to stay (a trade)
local function foldOrder(children)
    local order = {}
    for index, child in ipairs(children) do
        local bag = isBag(child)
        order[index] = {
            window = child,
            bag = bag,
            rank = bag and 2 or child.save and 1 or 3,
            openedAt = child.openedAt or 0,
            index = index
        }
    end
    table.sort(order, function(a, b)
        if a.rank ~= b.rank then
            return a.rank < b.rank
        elseif a.openedAt ~= b.openedAt then
            return a.openedAt < b.openedAt
        end
        return a.index > b.index
    end)
    return order
end

-- the height a folded window needs at least to open again
local function heightToOpen(child)
    local height = child:getSettings('height') or child.maximizedHeight or child:getMinimumHeight()
    if child:getChildById('bottomResizeBorder'):isEnabled() then
        return math.min(height, child:getMinimumHeight())
    end
    return height
end

-- TODO: connect to window onResize event
-- TODO: try to resize another widget?
-- TODO: try to find another panel?
-- opened: the player just opened noRemoveChild. Only that may close others when
-- not even the title bars fit; for a page that shrank, or a window that changed
-- its height, they fold, and what is below the screen is back when it grows.
function UIMiniWindowContainer:fitAll(noRemoveChild, opened)
    if not self:isVisible() then
        return
    end

    -- folding a window changes its height, and that asks for this again
    if self.ignoreFillAll or self.fitting then
        return
    end

    if opened then
        self.asked, self.askedHeight = noRemoveChild, self:getHeight()
    end

    -- for no window in particular the backpack stays open
    if not noRemoveChild then
        for _, child in ipairs(self:getChildren()) do
            if child:isVisible() and not (noRemoveChild and isBag(noRemoveChild)) then
                noRemoveChild = child
            end
        end
        if not noRemoveChild then
            return
        end
    end

    local sumHeight = 0
    local children = self:getChildren()
    for i = 1, #children do
        if children[i]:isVisible() then
            sumHeight = sumHeight + children[i]:getHeight()
        end
    end

    local selfHeight = self:getHeight() - (self:getPaddingTop() + self:getPaddingBottom())
    if sumHeight <= selfHeight then
        return
    end

    -- try to resize noRemoveChild: now, and again with the others out of its way
    local function resize()
        local maximumHeight = selfHeight - (sumHeight - noRemoveChild:getHeight())
        if sumHeight > selfHeight and noRemoveChild:isResizeable()
            and noRemoveChild:getMinimumHeight() <= maximumHeight then
            sumHeight = selfHeight
            addEvent(function()
                if not noRemoveChild:isDestroyed() then
                    noRemoveChild:setHeight(maximumHeight)
                end
            end)
        end
    end
    resize()

    -- the other windows fold to their title bars instead of disappearing (one
    -- click opens them again): Skills, Battle... first, then the open bags
    for _, entry in ipairs(foldOrder(children)) do
        if sumHeight <= selfHeight then
            break
        end

        local child = entry.window
        if child ~= noRemoveChild and canFold(child) then
            sumHeight = sumHeight - child:getHeight() + child.minimizedHeight
            self.fitting = true
            pcall(child.minimize, child, true)
            self.fitting = nil
            child.foldedToFit = true
        end
    end
    resize()

    if not opened then
        return
    end

    -- Not even the title bars fit. Skills, Battle... leave first: it is not the
    -- player who closes them, and settle brings them back when there is room (a
    -- bag has to be opened again). One whose closing does more than hide it
    -- (closeIsFinal: a trade is refused, an extra battle list deleted) stays.
    local leaving = {}
    for _, entry in ipairs(foldOrder(children)) do
        if sumHeight <= selfHeight then
            break
        end

        -- (a hidden one takes no room: counted here, the column looked as if it
        -- fit and the last windows stayed below the screen)
        local child = entry.window
        if child ~= noRemoveChild and child:isVisible() and not child.closeIsFinal then
            sumHeight = sumHeight - child:getHeight()
            table.insert(leaving, entry)
            resize()
        end
    end

    for _, entry in ipairs(leaving) do
        entry.window:close(not entry.bag)
        entry.window.closedToFit = not entry.bag
    end
end

-- After any change in the column (a window closed, folded, filled; the
-- browser's window made taller or shorter): what no longer fits folds, and
-- what had folded for lack of room opens again if there is some now, the last
-- to fold first. Without this they all stayed title bars from the login on.
local function settle(self)
    if self.ignoreFillAll or not g_game.isOnline() or not self:isVisible() then
        return
    end

    local children = self:getChildren()
    local room = self:getHeight() - (self:getPaddingTop() + self:getPaddingBottom())
    for _, child in ipairs(children) do
        if child:isVisible() then
            room = room - child:getHeight()
        end
    end
    if room < 0 then
        -- too short even for the one the player just asked for (Battle on a
        -- small laptop): it stays, cut at the bottom, until the page changes
        local asked = self.asked
        if asked and (asked:isDestroyed() or asked:getParent() ~= self or not asked:isVisible()
            or asked.minimized or self.askedHeight ~= self:getHeight()) then
            asked = nil
        end
        self:fitAll(asked)
        return
    end

    local order = foldOrder(children)
    for i = #order, 1, -1 do
        local child = order[i].window
        if child.closedToFit and child:getHeight() <= room then
            child:open(true)
            return
        end
    end
    for i = #order, 1, -1 do
        local child = order[i].window
        if child.foldedToFit and child:isVisible() and heightToOpen(child) <= room + child:getHeight() then
            -- (it takes what there is, up to its own height: fitAll)
            child:maximize(true)
            return
        end
    end
end

function UIMiniWindowContainer:onLayoutUpdate()
    if self.settling then
        return
    end
    self.settling = true
    scheduleEvent(function()
        self.settling = nil
        if not self:isDestroyed() then
            settle(self)
        end
    end, 1)
end

function UIMiniWindowContainer:fits(child, minContentHeight, maxContentHeight)
    if self.ignoreFillAll then
        return 0
    end

    local containerPanel = child:getChildById('contentsPanel')
    local indispensableHeight = containerPanel:getMarginTop() + containerPanel:getMarginBottom() +
        containerPanel:getPaddingTop() + containerPanel:getPaddingBottom()

    local totalHeight = 0
    local children = self:getChildren()
    for i = 1, #children do
        if children[i]:isVisible() then
            totalHeight = totalHeight + children[i]:getHeight()
        end
    end

    local available = self:getHeight() - (self:getPaddingTop() + self:getPaddingBottom()) - totalHeight

    if maxContentHeight > 0 and available >= (maxContentHeight + indispensableHeight) then
        return maxContentHeight + indispensableHeight
    elseif available >= (minContentHeight + indispensableHeight) then
        return available
    else
        return -1
    end
end

function UIMiniWindowContainer:onDrop(widget, mousePos)
    if (self.onlyPhantomDrop and not (widget.moveOnlyToMain)) or (widget.moveOnlyToMain and not (self.onlyPhantomDrop)) then
        return true
    end

    if widget.UIMiniWindowContainer then
        local oldParent = widget:getParent()
        if oldParent == self then
            return true
        end

        if oldParent then
            oldParent:removeChild(widget)
        end

        if widget.movedWidget then
            local index = self:getChildIndex(widget.movedWidget)
            self:insertChild(index + widget.movedIndex, widget)
        else
            self:addChild(widget)
        end

        if widget:getId() == "botWindow" and
            (widget:getParent():getId() == "gameLeftPanel" or widget:getParent():getId() == "gameLeftExtraPanel" or
                widget:getParent():getId() == "gameRightExtraPanel") then
            widget:getParent():setWidth(190)
        end
        self:fitAll(widget, true)
        return true
    end
end

function UIMiniWindowContainer:swapInsert(widget, index)
    local oldParent = widget:getParent()
    local oldIndex = self:getChildIndex(widget)

    if oldParent == self and oldIndex ~= index then
        local oldWidget = self:getChildByIndex(index)
        if oldWidget then
            self:removeChild(oldWidget)
            self:insertChild(oldIndex, oldWidget)
        end
        self:removeChild(widget)
        self:insertChild(index, widget)
    end
end

function UIMiniWindowContainer:scheduleInsert(widget, index)
    if index - 1 > self:getChildCount() then
        if self.scheduledWidgets[index] then
            pdebug('replacing scheduled widget id ' .. widget:getId())
        end
        self.scheduledWidgets[index] = widget
    else
        local oldParent = widget:getParent()
        if oldParent ~= self then
            if oldParent then
                oldParent:removeChild(widget)
            end
            self:insertChild(index, widget)
        end

        while true do
            local placed = false
            for nIndex, nWidget in pairs(self.scheduledWidgets) do
                if nIndex - 1 <= self:getChildCount() then
                    local nOldParent = nWidget:getParent()
                    if nOldParent ~= self then
                        if nOldParent then
                            nOldParent:removeChild(nWidget)
                        end
                        self:insertChild(nIndex, nWidget)
                    end
                    self.scheduledWidgets[nIndex] = nil
                    placed = true
                    break
                end
            end
            if not placed then
                break
            end
        end
    end
end

function UIMiniWindowContainer:order()
    local children = self:getChildren()
    for i = 1, #children do
        if not children[i].miniLoaded then
            return
        end
    end

    for i = 1, #children do
        if children[i].miniIndex then
            self:swapInsert(children[i], children[i].miniIndex)
        end
    end
end

function UIMiniWindowContainer:saveChildren()
    local children = self:getChildren()
    local ignoreIndex = 0
    for i = 1, #children do
        if children[i].save then
            children[i]:saveParentIndex(self:getId(), i - ignoreIndex)
        else
            ignoreIndex = ignoreIndex + 1
        end
    end
end
