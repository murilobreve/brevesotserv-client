-- The sounds of the Mythos windows and events (the owner, 2026-11-29: "se
-- puder botar alguns sons de roleta, som dos bichos míticos, Lord of Death,
-- algum som interessante assim"): a few files of Tibia's own catalog under
-- data/sounds/mythos (its README says which is which), played by name.
--
--   MythosSound.play('tick')            one sound
--   MythosSound.play('bell', 0.8)       at a share of the effects' volume
--   MythosSound.event('deathlord')      what an event sounds like: a sound,
--                                       or two with a pause (the bell, then
--                                       the laugh)
--   MythosSound.later('rare', 700)      the same in a moment, unless a boss's
--                                       own sound comes first (a Mythos boss
--                                       rises as a Lord of Death: its drums
--                                       play, not the bell as well)
-- Nothing plays with the audio off or the sound effects off (Options, Sound).
MythosSound = {}

local DIRECTORY = '/data/sounds/mythos/'

-- event -> { { file, gain, delay in ms }, ... }
local EVENTS = {
    -- a rare tier or grade came out of a roulette
    win = { { 'win', 0.7, 0 } },
    -- the roulette stopped on nothing
    plain = { { 'plain', 0.8, 0 } },
    -- a Lord of Death: out of the roulette, as a boss, or a monster rising
    deathlord = { { 'bell', 0.9, 0 }, { 'laugh', 0.8, 1400 } },
    -- a Mythos boss comes into its arena
    mythic = { { 'drums', 0.9, 0 }, { 'roar', 0.8, 1500 } },
    -- a Heroico boss
    heroic = { { 'lion', 0.8, 0 } },
    -- a Pale, Ashen or Obsidian boss or monster
    rare = { { 'rise', 0.6, 0 } },
}

local preloaded = {}
local lastPlayed = {}
local pending = {} -- event -> its scheduled play (later)

local function option(name, fallback)
    local options = modules.client_options
    if options and options.getOption then
        local ok, value = pcall(options.getOption, name)
        if ok and value ~= nil then
            return value
        end
    end
    return fallback
end

function MythosSound.play(name, gain)
    if not g_sounds or not g_sounds.play then
        return
    end
    if option('enableAudio', true) == false or option('enableSoundEffects', true) == false then
        return
    end
    local volume = (tonumber(option('soundEffectsVolume', 60)) or 60) / 100 * (gain or 1)
    if volume <= 0 then
        return
    end
    local file = DIRECTORY .. name
    if not preloaded[name] then
        preloaded[name] = true
        -- (a short file: decoded once and kept)
        pcall(g_sounds.preload, file)
    end
    pcall(g_sounds.play, file, 0, math.min(1, volume), 1)
end

-- what `event` sounds like; the same event at most once in `quiet` ms (two
-- rare monsters rising together are one sound)
function MythosSound.event(event, quiet)
    local steps = EVENTS[event]
    if not steps then
        return
    end
    local now = g_clock.millis()
    if lastPlayed[event] and now - lastPlayed[event] < (quiet or 1500) then
        return
    end
    lastPlayed[event] = now
    -- a boss's own sound takes the place of its tier's
    if event == 'mythic' or event == 'heroic' then
        for name, scheduled in pairs(pending) do
            removeEvent(scheduled)
            pending[name] = nil
        end
    end
    for _, step in ipairs(steps) do
        if step[3] > 0 then
            scheduleEvent(function()
                MythosSound.play(step[1], step[2])
            end, step[3])
        else
            MythosSound.play(step[1], step[2])
        end
    end
end

function MythosSound.later(event, delay)
    if pending[event] then
        return
    end
    -- (a boss's sound a moment ago: this is its own rise)
    local now = g_clock.millis()
    for _, boss in ipairs({ 'mythic', 'heroic' }) do
        if lastPlayed[boss] and now - lastPlayed[boss] < 2500 then
            return
        end
    end
    pending[event] = scheduleEvent(function()
        pending[event] = nil
        MythosSound.event(event)
    end, delay or 700)
end
