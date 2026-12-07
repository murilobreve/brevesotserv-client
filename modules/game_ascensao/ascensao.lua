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
    elseif data.action == 'moved' or (data.action == 'state' and data.open) then
        show()
    end
end

local function onGameEnd()
    clearStatus()
end

function init()
    ProtocolGame.registerExtendedJSONOpcode(OPCODE, onOpcode)
    connect(g_game, { onGameEnd = onGameEnd })
end

function terminate()
    disconnect(g_game, { onGameEnd = onGameEnd })
    ProtocolGame.unregisterExtendedJSONOpcode(OPCODE)
    clearStatus()
end
