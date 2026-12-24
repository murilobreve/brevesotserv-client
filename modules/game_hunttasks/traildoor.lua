-- The difficulty of a Linked Task, picked at its own teleport (the owner,
-- 2026-12-24: "colocar as opções ... nos TPs ali quando ele entrar e aí
-- explicar um pouco do conceito, de uma forma bem sutil"). While the player
-- stands before the portal of his step (game_tplabels tells), a small card
-- shows the three; a click takes one (the server's trailDegree), a line says
-- what it asks and another what it pays. Then he walks in. Only while it costs
-- nothing: with a kill made the step goes on as it was taken, with no card.

TrailDoor = {}

local card
local near = false
local mapWidth
local offerFn, pickFn

local function hide()
    if card and not card:isDestroyed() then
        card:hide()
    end
end

local function ensureCard()
    if card and not card:isDestroyed() then
        return card
    end
    local map = modules.game_interface and modules.game_interface.getMapPanel()
    if not map then
        return nil
    end
    card = g_ui.createWidget('TrailDoorCard', map)
    card:addAnchor(AnchorTop, 'parent', AnchorTop)
    card:addAnchor(AnchorHorizontalCenter, 'parent', AnchorHorizontalCenter)
    card:hide()
    return card
end

function TrailDoor.refresh()
    local offer = near and offerFn and offerFn() or nil
    local widget = offer and ensureCard()
    if not widget then
        hide()
        return
    end
    widget.title:setText(offer.title)
    widget.info:setText(offer.text)
    widget.tiers:destroyChildren()
    for _, tier in ipairs(offer.tiers) do
        local button = g_ui.createWidget('TaskSuggestTier', widget.tiers)
        TaskTier.fill(button.chip, tier.key)
        button:setChecked(tier.current)
        button:setEnabled(tier.open)
        button:setTooltip(tier.tip or '')
        button.onClick = function()
            if not tier.current then
                pickFn(tier.key)
            end
        end
    end
    -- (on hold: the reason alone)
    local bare = #offer.tiers == 0
    widget.tiers:setHeight(bare and 0 or 26)
    widget.info:setMarginTop(bare and 0 or 6)
    widget:setHeight(bare and 50 or 94)
    if not widget:isVisible() then
        widget:show()
        widget:raise()
    end
    mapWidth = widget:getParent():getWidth()
    TaskTier.placeCard(widget, 40) -- clear of the portal and its name
end

function TrailDoor.near(value)
    -- (told each second: the window may have changed its size)
    local resized = value and card and not card:isDestroyed() and card:isVisible() and card:getParent():getWidth() ~= mapWidth
    if near ~= value or resized then
        near = value
        TrailDoor.refresh()
    end
end

function TrailDoor.init(offer, pick)
    offerFn, pickFn = offer, pick
    g_ui.importStyle('traildoor')
end

function TrailDoor.reset()
    near = false
    hide()
end

function TrailDoor.terminate()
    TrailDoor.reset()
    if card and not card:isDestroyed() then
        card:destroy()
    end
    card, offerFn, pickFn = nil, nil, nil
end
