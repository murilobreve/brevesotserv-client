-- The update notes: a card at the map's top right with the last update of the
-- server, that stays until the player closes or opens it (the owner,
-- 2026-12-25: "meio chamativo e que a pessoa pode fechar"), and the window
-- with its lines and who reported each bug.
--
-- The texts are the site's (plugins/brevesot/data/update-notes.php): they come
-- with the patch notes the character list asks for (client_entergame,
-- PatchNotes.getUpdate), so this module asks nothing over the network. The
-- site's door and home show the same note.

local SEEN_KEY = 'update_notes_seen'
-- after the login: the answer of the site may still be on its way
local FIRST_LOOK, LOOK_AGAIN, LOOKS = 4000, 5000, 6
local DAYS = 7 -- an older note is no news (update-card.php has the same)
local GOLD, GOLD_LOW = '#f8d590', '#7a6236'

local card, window, lookEvent, tickEvent
local newcomer = false -- the server opened the outfit window: a first login

-- the fonts draw one glyph per byte (Latin-1); the site's JSON is UTF-8
local function latin1(text)
    return (tostring(text or ''):gsub('[\194\195][\128-\191]', function(pair)
        local a, b = pair:byte(1, 2)
        return string.char((a - 194) * 64 + b)
    end))
end

local function english()
    local locale = modules.client_locales and modules.client_locales.getCurrentLocale()
    return locale ~= nil and locale.name:sub(1, 2) == 'en'
end

local function say(line)
    line = type(line) == 'table' and line or {}
    return latin1(english() and line.en or line.pt)
end

local function newest()
    local notes = modules.client_entergame and modules.client_entergame.PatchNotes
    local update = notes and notes.getUpdate and notes.getUpdate()
    return type(update) == 'table' and tonumber(update.id) and update or nil
end

local function title(update)
    local _, month, day = tostring(update.date):match('^(%d+)%-(%d+)%-(%d+)$')
    if not day then
        return tr('Last update')
    end
    return tr('Update of %s', english() and month .. '/' .. day or day .. '/' .. month)
end

local function hideCard()
    removeEvent(tickEvent)
    tickEvent = nil
    if card then
        card:destroy()
        card = nil
    end
end

local function markSeen(update)
    g_settings.set(SEEN_KEY, tonumber(update.id))
    -- written now: a client that crashes never saves its settings on exit
    g_settings.save()
end

function hide()
    if window then
        window:destroy()
        window = nil
    end
end

local function addPart(list, name, lines, thanks)
    if type(lines) ~= 'table' or #lines == 0 then
        return
    end
    g_ui.createWidget('UpdateNoteHead', list):setText(name)
    for _, line in ipairs(lines) do
        g_ui.createWidget('UpdateNoteLine', list):setText(say(line))
        if line.by then
            g_ui.createWidget('UpdateNoteBy', list):setText(tr(thanks, latin1(line.by)))
        end
    end
end

function show()
    local update = newest()
    if not update then
        return
    end
    hideCard()
    markSeen(update)
    hide()
    window = g_ui.createWidget('UpdateNotesWindow', rootWidget)
    window:setText(title(update))
    addPart(window.notes, tr('New'), update.new, 'Idea by %s')
    addPart(window.notes, tr('Fixed'), update.fixed, 'Reported by %s')
    window:raise()
    window:focus()
end

local function showCard(update)
    hideCard()
    card = g_ui.createWidget('UpdateNoteCard', modules.game_interface.getRootPanel())
    card:addAnchor(AnchorTop, 'gameMapPanel', AnchorTop)
    card:addAnchor(AnchorRight, 'gameMapPanel', AnchorRight)
    card.picture:setItemId(tonumber(update.item) or 24875)
    card.title:setText(title(update))
    card.text:setText(say(update.short))
    card.go.onClick = show
    card.close.onClick = function()
        markSeen(update)
        hideCard()
    end
    -- the edge shines a few times, and the card leaves the map to a boss, a
    -- match or a card table while they last
    local panel, beats = modules.game_brevespanel, 0
    local function tick()
        beats = beats + 1
        card:setBorderColor(beats < 12 and beats % 2 == 1 and GOLD_LOW or GOLD)
        card:setVisible(not panel.isMapBusy())
    end
    tick()
    tickEvent = cycleEvent(tick, 600)
end

local function look(left)
    lookEvent = nil
    if not g_game.isOnline() then
        return
    end
    local update = newest()
    if not update then
        if left > 1 then
            lookEvent = scheduleEvent(function() look(left - 1) end, LOOK_AGAIN)
        end
        return
    end
    local age = os.time() - (tonumber(update.time) or 0)
    if newcomer or age > (DAYS + 1) * 86400 or g_settings.getNumber(SEEN_KEY) >= tonumber(update.id) then
        return
    end
    showCard(update)
end

local function onOutfitWindow()
    -- (the player may open that window any time: only one before the first look)
    if lookEvent then
        newcomer = true
    end
end

local function onGameStart()
    newcomer = false
    removeEvent(lookEvent)
    lookEvent = scheduleEvent(function() look(LOOKS) end, FIRST_LOOK)
end

local function onGameEnd()
    removeEvent(lookEvent)
    lookEvent = nil
    hideCard()
    hide()
end

function init()
    g_ui.importStyle('updatenotes')
    connect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd, onOpenOutfitWindow = onOutfitWindow })
    if g_game.isOnline() then
        onGameStart()
    end
end

function terminate()
    disconnect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd, onOpenOutfitWindow = onOutfitWindow })
    onGameEnd()
end
