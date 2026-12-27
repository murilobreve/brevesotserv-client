-- A small sign over the head of an NPC players look for, so he is found at a
-- glance in a crowded temple: Gersao buys the loot, Morvena sells the
-- imbuements, Nimral food and backpacks (the owner, 2026-11-19).
-- A gold bag and two words in the font of the names, right over his name
-- (the owner: small and close to him). It is a widget of the interface that
-- follows the NPC: drawn with the map (as an attached effect) the next wall
-- would cut it. The client puts it on by the NPC's name, the server knows
-- nothing of it.
local BAG = '/game_npcsigns/images/loot_bag'
local SIGNS = {
    ['gersao'] = { text = 'Loot & Potions', icon = BAG },
    ['archery'] = { text = 'Bows & Ammunition', icon = BAG },
    -- the same bag for the two other shops of the temple (the owner, 2026-11-19)
    ['morvena'] = { text = 'Imbuements', icon = BAG },
    ['mehkesh'] = { text = 'Potions', icon = BAG },
    ['mordecai'] = { text = 'Runes & Wands', icon = BAG },
    ['nimral'] = { text = 'Food & Equipment', icon = BAG },
    -- in place of the "Bank System" that hung over the floor beside him
    ['rokyn'] = { text = 'Bank', icon = BAG },
    ['biela'] = { text = 'Car workshop', icon = BAG },
}

local ICON_ROOM = 14 -- the bag and its gap, left of the words
-- from the point the map hands over (the foot of the NPC's name) up to the
-- foot of the sign: the height of the name
local ABOVE_NAME = 11

local shown = {} -- creature id -> widget
local owners = {} -- creature id -> the NPC of the widget
local waiting = {} -- creature id -> true while its sign waits for the map

local RETRIES, RETRY_DELAY = 20, 250

local function unmark(creature)
    local id = creature and creature:getId()
    if id then
        waiting[id] = nil
    end
    local widget = id and shown[id]
    if widget then
        shown[id] = nil
        owners[id] = nil
        if not widget:isDestroyed() then
            widget:destroy()
        end
    end
end

-- only over an NPC one sees: on the player's floor (the one above is under a
-- roof) and inside the view, which is smaller than what the server sends. The
-- sign of one just out of it hung alone on the map's edge (the owner: "q q
-- isso?"). It pokes above his tile, so the top row is left out
local function inSight(creature)
    local player = g_game.getLocalPlayer()
    local mine = player and player:getPosition()
    local his = creature and creature:getPosition()
    if not mine or not his or mine.z ~= his.z then
        return false
    end
    local panel = modules.game_interface and modules.game_interface.getMapPanel()
    local seen = panel and panel:getVisibleDimension()
    if not seen or seen.width <= 0 then
        return true
    end
    local x, y = math.floor((seen.width - 1) / 2), math.floor((seen.height - 1) / 2)
    return math.abs(his.x - mine.x) <= x and his.y - mine.y <= y and mine.y - his.y < y
end

-- somebody walked: an NPC with a sign, out of the view or into it?
local function look(creature)
    local widget = shown[creature:getId()]
    if widget and not widget:isDestroyed() and not widget.speechEvent then
        widget:setVisible(inSight(creature))
    end
end

local mark
mark = function(creature, tries)
    if not creature or not creature.isNpc or not creature:isNpc() then
        return
    end
    local sign = SIGNS[creature:getName():lower()]
    if not sign then
        return
    end
    local id = creature:getId()
    local old = shown[id]
    if old and not old:isDestroyed() and old:getParent() then
        return
    end
    local widget = g_ui.createWidget('NpcSign')
    widget:setId('npcsign_' .. id)
    widget:setText(tr(sign.text))
    widget:setIcon(sign.icon)
    widget:resizeToText()
    widget:setSize({ width = widget:getWidth() + ICON_ROOM, height = 13 })
    -- the map hands the point over the middle of the NPC's head
    widget:setMarginLeft(-math.floor(widget:getWidth() / 2))
    widget:setMarginTop(-(widget:getHeight() + ABOVE_NAME))
    creature:attachWidget(widget)
    if not widget:getParent() then
        -- right after the login the map is not drawn yet and takes no
        -- widget: once more in a moment
        widget:destroy()
        waiting[id] = (tries or 0) < RETRIES or nil
        if waiting[id] then
            scheduleEvent(function()
                -- not when he left the screen meanwhile (unmark)
                if waiting[id] and g_game.isOnline() then
                    mark(creature, (tries or 0) + 1)
                end
            end, RETRY_DELAY)
        end
        return
    end
    -- under the panels over the map: a sign was drawn across the task's
    widget:lower()
    waiting[id] = nil
    shown[id] = widget
    owners[id] = creature
    widget:setVisible(inSight(creature))
end

-- what he says is drawn in the sign's place: the sign waits for it to go
local SPEECH_TIME = 4500
local function onTalk(name, level, mode, text, channelId, position)
    if not position then
        return
    end
    for id, widget in pairs(shown) do
        local npc = owners[id]
        if npc and npc:getName() == name and not widget:isDestroyed() then
            widget:setVisible(false)
            removeEvent(widget.speechEvent)
            widget.speechEvent = scheduleEvent(function()
                widget.speechEvent = nil
                look(npc)
            end, SPEECH_TIME)
        end
    end
end

local function onPlayerMove()
    for _, npc in pairs(owners) do
        look(npc)
    end
end

-- the NPCs already on screen (a module reload, or a login beside one)
local function markAll()
    local player = g_game.getLocalPlayer()
    local position = player and player:getPosition()
    if not position then
        return
    end
    -- at the very start of a game the map may not be there yet
    for _, creature in ipairs(g_map.getSpectators(position, false) or {}) do
        mark(creature)
    end
end

local function clear()
    for id, widget in pairs(shown) do
        if not widget:isDestroyed() then
            widget:destroy()
        end
        shown[id] = nil
    end
    owners = {}
    waiting = {}
end

function init()
    g_ui.importStyle('npcsigns')
    connect(Creature, { onAppear = mark, onDisappear = unmark, onPositionChange = look })
    connect(LocalPlayer, { onPositionChange = onPlayerMove })
    connect(g_game, { onGameStart = markAll, onGameEnd = clear, onTalk = onTalk })
    if g_game.isOnline() then
        markAll()
    end
end

function terminate()
    disconnect(Creature, { onAppear = mark, onDisappear = unmark, onPositionChange = look })
    disconnect(LocalPlayer, { onPositionChange = onPlayerMove })
    disconnect(g_game, { onGameStart = markAll, onGameEnd = clear, onTalk = onTalk })
    clear()
end
