local musicFilename = 'sounds/startup'
local musicChannel = nil

-- settings are only flushed on a clean exit by default; keep them on disk
-- periodically and on logout so a crash or forced close loses nothing
local AUTOSAVE_INTERVAL = 60 * 1000
local BROWSER_AUTOSAVE_INTERVAL = 15 * 1000
local autosaveEvent = nil

local function hasStartupMusic()
    for _, ext in ipairs({ '.ogg', '.wav' }) do
        if g_resources.fileExists('/' .. musicFilename .. ext) then
            return true
        end
    end
    return false
end

if g_sounds and hasStartupMusic() then
    musicChannel = g_sounds.getChannel(SoundChannels.Music)
end

function saveClientData()
    if Keybind and Keybind.save then
        Keybind.save()
    else
        g_settings.save()
    end
end

-- What a module keeps only in its own variables while the character plays (the
-- fight mode, the open channels, the analysers' options) is asked for with
-- g_game.onSaveState, with the autosave and when the program closes in the
-- middle of the game: a crash, a power cut or a closed tab never reach
-- onGameEnd. closing: the last chance, for what is too heavy for every minute.
-- (not in the first seconds: the channels and the windows are still coming back)
local SAVE_STATE_AFTER = 10000
local gameStartedAt = 0

local function onGameStartSaves()
    gameStartedAt = g_clock.millis()
end

local function saveState(closing)
    if g_game.isOnline() and g_clock.millis() - gameStartedAt > SAVE_STATE_AFTER then
        signalcall(g_game.onSaveState, closing)
    end
end

local function saveOnExit()
    saveState(true)
end

-- (after all the modules had their onGameEnd)
local function saveOnGameEnd()
    addEvent(saveClientData)
end

local function onGameStartMusic()
    musicChannel:stop(3)
end

local function onGameEndMusic()
    g_sounds.stopAll()
    musicChannel:enqueue(musicFilename, 3)
end

function setMusic(filename)
    musicFilename = filename

    if musicChannel and not g_game.isOnline() then
        musicChannel:stop()
        musicChannel:enqueue(musicFilename, 3)
    end
end

function startup()
    if musicChannel then
        musicChannel:enqueue(musicFilename, 3)
        connect(g_game, {
            onGameStart = onGameStartMusic,
            onGameEnd = onGameEndMusic
        })
    end

    -- Check for startup errors
    local errtitle = nil
    local errmsg = nil

    if g_graphics.getRenderer():lower():match('gdi generic') then
        errtitle = tr('Graphics card driver not detected')
        errmsg = tr(
            'No graphics card detected, everything will be drawn using the CPU,\nthus the performance will be really bad.\nPlease update your graphics driver to have a better performance.')
    end

    -- Show entergame
    if errmsg or errtitle then
        local msgbox = displayErrorBox(errtitle, errmsg)
        msgbox.onOk = function()
            EnterGame.firstShow()
        end
    else
        EnterGame.firstShow()
    end
end

function init()
    connect(g_app, {
        onRun = startup,
        onExit = saveOnExit
    })
    connect(g_game, {
        onGameStart = onGameStartSaves,
        onGameEnd = saveOnGameEnd
    })

    if musicChannel then
        g_sounds.preload(musicFilename)
    end

    -- every minute only config.otml: keybind and hotkey presets already write
    -- their own file the moment they change, and rewriting all of them (two
    -- per preset) every minute was disk work on the main thread for nothing.
    -- The logout and the close still save everything (saveClientData).
    -- In the browser closing the tab or F5 never runs the exit: save more
    -- often there (the file is small; IDBFS stores only what changed).
    local interval = AUTOSAVE_INTERVAL
    if g_platform.isBrowser and g_platform.isBrowser() then
        interval = BROWSER_AUTOSAVE_INTERVAL
    end
    autosaveEvent = cycleEvent(function()
        saveState()
        g_settings.save()
    end, interval)
end

function terminate()
    disconnect(g_app, {
        onRun = startup,
        onExit = saveOnExit
    })
    disconnect(g_game, {
        onGameStart = onGameStartSaves,
        onGameEnd = saveOnGameEnd
    })

    if musicChannel then
        disconnect(g_game, {
            onGameStart = onGameStartMusic,
            onGameEnd = onGameEndMusic
        })
    end

    if autosaveEvent then
        removeEvent(autosaveEvent)
        autosaveEvent = nil
    end
end
