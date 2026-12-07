-- Ascensão, retired (2026-12-07): A Trama (game_trama, opcode 140) took its
-- place. Its paths, circles and relics are Mitos of the board now, and the
-- window that sold circles is gone. What stays here:
--   - the state icons of the relics, the Mitos Jurados' Fervor and the other
--     effects the engine reports (status.lua; the server still sends them on
--     this module's opcode, action "status");
--   - the old names: anything that opened the Ascensão (`!ascensao`, the
--     action bar's "Open Ascension", the War Room's button, the server's
--     answer "moved" to an old open) opens the Trama;
--   - the art: the Trama's cells use the circles and emblems in images/.
-- The spells' copies (gamelib/spells.lua, the Heal Bot's AIMED) and
-- game_skillshot are untouched: the spells stay.

local OPCODE = 132

local function trama()
    return modules.game_trama
end

function show()
    local module = trama()
    if module and module.show then
        module.show()
    end
end

function hide()
    local module = trama()
    if module and module.hide then
        module.hide()
    end
end

function toggle()
    local module = trama()
    if module and module.toggle then
        module.toggle()
    end
end

local function onOpcode(protocol, opcode, data)
    if type(data) ~= 'table' then
        return
    end
    if data.action == 'status' then
        -- an effect's state: its icon beside hunger and battle (status.lua)
        onStatus(data)
    elseif data.action == 'moved' then
        -- the server's answer to anything asked here: { to = 'trama',
        -- opcode = 140, text, first }; `first` comes once, to a character
        -- who had spent Ascensão points: the Trama opens and its text is
        -- said once, in a box. The client asks here once a login (onGameStart)
        -- only for that notice: without `first` nothing opens
        if data.first then
            show()
        end
        if data.first and data.text then
            local text = data.text
            if type(text) == 'table' then
                local locale = modules.client_locales and modules.client_locales.getCurrentLocale()
                text = (locale and locale.name ~= 'pt' and text[2]) or text[1] or ''
            end
            if text ~= '' then
                -- after the Trama's window (the server opens it right after
                -- this message): the box stays on top of it
                scheduleEvent(function()
                    local box = displayInfoBox('A Trama', text)
                    if box then
                        box:raise()
                        box:focus()
                    end
                end, 800)
            end
        end
    elseif data.action == 'state' and data.open then
        show()
    end
end

local askEvent

-- one question a login, at the client's own moment (g_game.spreadDelay):
-- the server answers "moved", with the one-time notice when it has one
local function onGameStart()
    removeEvent(askEvent)
    askEvent = scheduleEvent(function()
        askEvent = nil
        local protocol = g_game.isOnline() and g_game.getProtocolGame()
        if protocol then
            protocol:sendExtendedJSONOpcode(OPCODE, { action = 'open' })
        end
    end, g_game.spreadDelay and g_game.spreadDelay(6000, 12000) or 0)
end

local function onGameEnd()
    removeEvent(askEvent)
    askEvent = nil
    clearStatus()
end

function init()
    ProtocolGame.registerExtendedJSONOpcode(OPCODE, onOpcode)
    connect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
end

function terminate()
    removeEvent(askEvent)
    disconnect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
    ProtocolGame.unregisterExtendedJSONOpcode(OPCODE)
    clearStatus()
end
