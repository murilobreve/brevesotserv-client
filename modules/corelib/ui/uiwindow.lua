-- @docclass
UIWindow = extends(UIWidget, 'UIWindow')

function UIWindow.create()
    local window = UIWindow.internalCreate()
    window:setTextAlign(AlignTopCenter)
    window:setDraggable(true)
    window:setAutoFocusPolicy(AutoFocusFirst)
    window.hotkeyBlock = false
    return window
end

function UIWindow:onKeyPress(keyCode, keyboardModifiers)
    if keyboardModifiers == KeyboardNoModifier then
        if keyCode == KeyEnter then
            signalcall(self.onEnter, self)
        elseif keyCode == KeyEscape then
            -- an open list (a combo box's) first: it stayed alone on the map
            if UIPopupMenu.closeOpen() or UIPopupScrollMenu.closeOpen() then
                return
            end
            signalcall(self.onEscape, self)
        end
    end
end

function UIWindow:onFocusChange(focused)
    if focused then
        self:raise()
    end
end

function UIWindow:onDragEnter(mousePos)
    self:breakAnchors()
    self.movingReference = {
        x = mousePos.x - self:getX(),
        y = mousePos.y - self:getY()
    }
    return true
end

function UIWindow:onDragLeave(droppedWidget, mousePos)
    -- TODO: auto detect and reconnect anchors
end

function UIWindow:onDragMove(mousePos, mouseMoved)
    local pos = {
        x = mousePos.x - self.movingReference.x,
        y = mousePos.y - self.movingReference.y
    }
    self:setPosition(pos)
    self:bindRectToParent()
end

-- A window taller than the game's screen (a browser with zoom, a small
-- notebook) lost its top, with its tabs, and its foot: it takes the screen's
-- height, down to `least`, the lowest its content reads well in. Lower than
-- that its top stays in sight.
function UIWindow:fitToScreen(least)
    local full = self:getHeight()
    local function fit()
        local room = rootWidget:getHeight()
        local height = math.min(full, math.max(least, room))
        self:setHeight(height)
        self:setMarginTop(math.max(0, math.ceil((height - room) / 2)))
    end
    connect(rootWidget, { onGeometryChange = fit })
    connect(self, { onDestroy = function() disconnect(rootWidget, { onGeometryChange = fit }) end })
    fit()
end

function UIWindow:onDestroy()
    if self.hotkeyBlock then
        self.hotkeyBlock.release()
        self.hotkeyBlock = false
    end
end
