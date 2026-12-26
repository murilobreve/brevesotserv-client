-- Writes modules/game_trama/icons.lua: the picture of every bonus, by sector
-- and slot, so that no cells file is touched
-- (the server's own `icon`, when a cell has one, still wins in the window).
-- Reads the server's cells and effect keys, never changes them:
--   lua5.1 tools/trama/make_icons.lua <server working copy>
-- The rules, in order:
--   0. PICKED below: a picture chosen by hand (the owner, 2026-12-26: each its
--      own): the Ascensão's old art, or one of build_pictures.py ('art:')
--   1. an effect key that teaches a skillshot: its art (game_ascensao/images/magias)
--   2. an effect key that was an Ascensão circle or relic: that circle's or
--      relic's art, when the vocation has art (the knight has none)
--   3. a spell the cell changes (the key's `touches`, else its text): the
--      game's spell icon (spell:<words>)
--   4. a Grande Mito or an oath with none of those: its own sigil (sigil:<sector>_<slot>,
--      drawn by build_art.py in the sector's colour)
--   5. else nothing: the cell keeps its tag's icon

local server = arg[1] or '/home/user/wt/trama-cliente-server'
local DP = server .. '/data-otservbr-global/scripts/trama/'
local CLIENT = 'modules/'

-- the cells and keys, in a sandbox of their own
TramaCells, TramaKeys, TramaMotor = {}, {}, { named = {} }
for _, f in ipairs({ 'knight', 'paladin', 'druid', 'sorcerer', 'fortuna', 'monk', 'coracao', 'fronteiras' }) do
    dofile(DP .. 'cells/' .. f .. '.lua')
end
dofile(DP .. 'motor/01_keys.lua')
local KEYS = {}
for _, k in ipairs(TramaKeys.list or {}) do
    KEYS[k.key] = k
end

local function exists(path)
    local f = io.open(path, 'rb')
    if f then
        f:close()
        return true
    end
end

-- skillshot art by the spell's words
local SKILL_ART = {
    ['exori tera ico'] = 'corte', ['exani gran ico'] = 'salto', ['exori grip'] = 'gancho',
    ['exori gran san vis'] = 'flecha', ['exevo gran san vis'] = 'juizo', ['exori con vis'] = 'lanca',
    ['exevo gran vis'] = 'raio', ['exevo meteor'] = 'meteoro', ['exevo vis mort'] = 'esfera',
    ['exori frigo vis'] = 'estilhaco', ['exevo frigo grav'] = 'muralha', ['exori tera vis'] = 'raizes',
    ['exori sonic pug'] = 'palma', ['exori dra pug'] = 'chute', ['exani tera pug'] = 'passo',
}

-- the client's spell words (gamelib/spells.lua), longest first
local WORDS = {}
do
    local f = io.open(CLIENT .. 'gamelib/spells.lua', 'rb')
    local text = f:read('*a')
    f:close()
    local seen = {}
    for words in text:gmatch("words = '([^']+)'") do
        if not seen[words] and words:find(' ') then
            seen[words] = true
            table.insert(WORDS, words)
        end
    end
    table.sort(WORDS, function(a, b)
        return #a > #b
    end)
end

local function spellIn(text)
    text = tostring(text or ''):lower()
    for _, words in ipairs(WORDS) do
        local s = text:find(words, 1, true)
        if s then
            local after = text:sub(s + #words, s + #words)
            if after == '' or not after:match('[%a]') then
                return words
            end
        end
    end
end

local function keysOf(def)
    local out = {}
    local function add(e)
        if type(e) == 'string' then
            table.insert(out, e)
        end
    end
    add(def.effect)
    for _, e in ipairs(type(def.effects) == 'table' and def.effects or {}) do
        add(e)
    end
    -- the Ascensão keys that became declared numbers (`powers`, balance
    -- round 2) name the same circles and relics: their art stays
    local powers = {}
    for key in pairs(type(def.powers) == 'table' and def.powers or {}) do
        table.insert(powers, key)
    end
    table.sort(powers)
    for _, key in ipairs(powers) do
        add(key)
    end
    return out
end

-- cells that were an Ascensão circle or relic and became declared data with
-- no key left (balance rounds 1 and 2): their old art by sector and slot
local KEPT_ART = {
    ['sorcerer/M3'] = 'asc:sorcerer/reliquia_sorcerer_supernova',
    ['monk/M4'] = 'asc:monk/circulo_monk_tigerclaw_2',
    ['paladin/M4'] = 'asc:paladin/reliquia_paladin_arco',
}

-- chosen by hand: what the bonus is about, no picture twice
local PICKED = {
    druid = {
        C1 = 'asc:druid/circulo_druid_frostfang_3', C2 = 'asc:druid/circulo_druid_frostfang_2', C3 = 'art',
        C4 = 'asc:druid/circulo_druid_tempest_3', C5 = 'asc:druid/circulo_druid_tempest_5', C6 = 'asc:druid/circulo_druid_verdant_2',
        C7 = 'asc:druid/circulo_druid_frostfang_4', C8 = 'asc:druid/circulo_druid_verdant_3', C9 = 'asc:druid/reliquia_druid_glaciar',
        J1 = 'asc:druid/emblema_druid_verdant', M1 = 'asc:druid/circulo_druid_tempest_4', M2 = 'art', M3 = 'art', M4 = 'asc:druid/circulo_druid_tempest_2',
    },
    paladin = {
        C1 = 'asc:paladin/circulo_paladin_hawkeye_4', C2 = 'asc:paladin/circulo_paladin_hawkeye_2', C3 = 'asc:paladin/reliquia_paladin_olho',
        C4 = 'asc:paladin/circulo_paladin_radiant_4', C5 = 'asc:paladin/circulo_paladin_radiant_2', C6 = 'asc:paladin/circulo_paladin_warden_2',
        C7 = 'asc:paladin/circulo_paladin_hawkeye_3', C8 = 'asc:paladin/circulo_paladin_warden_4', C9 = 'asc:paladin/circulo_paladin_warden_3',
        J1 = 'asc:paladin/emblema_paladin_radiant', M2 = 'art', M3 = 'asc:paladin/circulo_paladin_radiant_1',
    },
    sorcerer = {
        C1 = 'asc:sorcerer/circulo_sorcerer_dread_1', C2 = 'asc:sorcerer/reliquia_sorcerer_abismo', C3 = 'asc:sorcerer/circulo_sorcerer_dread_4',
        C4 = 'asc:sorcerer/circulo_sorcerer_inferno_3', C5 = 'asc:sorcerer/circulo_sorcerer_inferno_2', C6 = 'asc:sorcerer/circulo_sorcerer_arcanist_1',
        C7 = 'asc:sorcerer/circulo_sorcerer_dread_2', C8 = 'asc:sorcerer/circulo_sorcerer_arcanist_4', C9 = 'asc:sorcerer/circulo_sorcerer_arcanist_3',
        J1 = 'asc:sorcerer/emblema_sorcerer_arcanist', M1 = 'asc:sorcerer/circulo_sorcerer_arcanist_2', M2 = 'art', M4 = 'art',
    },
    monk = {
        C1 = 'asc:monk/circulo_monk_tigerclaw_3', C2 = 'asc:monk/circulo_monk_tigerclaw_1', C3 = 'asc:monk/reliquia_monk_vento',
        C4 = 'asc:monk/circulo_monk_whirlwind_3', C5 = 'asc:monk/circulo_monk_tigerclaw_5', C6 = 'asc:monk/circulo_monk_serene_1',
        C7 = 'art', C8 = 'asc:monk/circulo_monk_serene_4', C9 = 'asc:monk/circulo_monk_serene_2',
        J1 = 'asc:monk/emblema_monk_serene', M1 = 'asc:monk/circulo_monk_tigerclaw_4', M2 = 'asc:monk/reliquia_monk_tatuagem',
    },
    knight = { C1 = 'art', C2 = 'art', C3 = 'art', C4 = 'art', C5 = 'art', C6 = 'spell:exeta res', C7 = 'art', C8 = 'art', C9 = 'art', J1 = 'art', M2 = 'art', M4 = 'art' },
    fortuna = {
        C1 = 'art', C2 = 'art', C3 = 'art', C4 = 'art', C5 = 'art', C6 = 'art', C7 = 'art', C8 = 'art', C9 = 'art',
        G1 = 'art', G2 = 'art', G3 = 'art', J1 = 'art', M1 = 'art', M2 = 'art', M3 = 'art', M4 = 'art',
    },
    coracao = { H0 = 'art', H1 = 'art', H2 = 'art', H3 = 'art', H4 = 'art', H5 = 'art', H6 = 'art' },
    ['fronteira:druid-sorcerer'] = { F1 = 'art', F2 = 'art', F3 = 'art' },
    ['fronteira:fortuna-monk'] = { F1 = 'asc:monk/circulo_monk_serene_3', F2 = 'asc:monk/circulo_monk_serene_5', F3 = 'art' },
    ['fronteira:knight-paladin'] = { F1 = 'art', F2 = 'art', F3 = 'art' },
    ['fronteira:monk-knight'] = { F1 = 'art', F2 = 'art', F3 = 'art' },
    ['fronteira:paladin-druid'] = { F1 = 'art', F2 = 'asc:paladin/circulo_paladin_radiant_5', F3 = 'art' },
    ['fronteira:sorcerer-fortuna'] = { F1 = 'art', F2 = 'asc:sorcerer/reliquia_sorcerer_grimorio', F3 = 'art' },
}

local function iconOf(sector, slot, def)
    local picked = (PICKED[sector] or {})[slot]
    if picked then
        return picked == 'art' and 'art:' .. sector:gsub('[^%w]', '_') .. '_' .. slot or picked, 'picked'
    end
    local kept = KEPT_ART[sector .. '/' .. slot]
    if kept and exists(CLIENT .. 'game_ascensao/images/' .. kept:sub(5) .. '.png') then
        return kept, 'kept'
    end
    local keys = keysOf(def)
    -- 1. a skillshot
    for _, key in ipairs(keys) do
        local k = KEYS[key]
        if k and k.kind == 'skillshot' and SKILL_ART[k.words or ''] then
            return 'asc:magias/' .. SKILL_ART[k.words], key
        end
    end
    -- 2. a circle or a relic with art
    for _, key in ipairs(keys) do
        local k = KEYS[key]
        if k and k.kind == 'circle' and k.path and k.n then
            local file = string.format('%s/circulo_%s_%s_%d', k.voc, k.voc, k.path, k.n)
            if exists(CLIENT .. 'game_ascensao/images/' .. file .. '.png') then
                return 'asc:' .. file, key
            end
        elseif k and k.kind == 'relic' and k.relic then
            local file = string.format('%s/reliquia_%s_%s', k.voc, k.voc, k.relic)
            if exists(CLIENT .. 'game_ascensao/images/' .. file .. '.png') then
                return 'asc:' .. file, key
            end
        end
    end
    -- 3. a spell it changes
    for _, key in ipairs(keys) do
        local k = KEYS[key]
        local words = k and spellIn(k.touches)
        if words then
            return 'spell:' .. words, key
        end
    end
    local words = spellIn(def.text and def.text[1])
    if words then
        return 'spell:' .. words, 'text'
    end
    -- 4. a sigil of its own
    if slot:match('^G') or slot == 'H0' or slot == 'J1' then
        return 'sigil:' .. sector:gsub('[^%w]', '_') .. '_' .. slot, 'sigil'
    end
end

local lines, sigils, counts = {}, {}, { asc = 0, spell = 0, sigil = 0, art = 0, none = 0 }
local sectors = {}
for sector in pairs(TramaCells) do
    table.insert(sectors, sector)
end
table.sort(sectors)
for _, sector in ipairs(sectors) do
    local slots = {}
    for slot in pairs(TramaCells[sector]) do
        table.insert(slots, slot)
    end
    table.sort(slots)
    for _, slot in ipairs(slots) do
        local def = TramaCells[sector][slot]
        if type(def) == 'table' then
            local icon, why = iconOf(sector, slot, def)
            if icon then
                counts[icon:match('^(%a+):')] = counts[icon:match('^(%a+):')] + 1
                table.insert(lines, string.format("    ['%s/%s'] = '%s', -- %s", sector, slot, icon, why))
                if icon:match('^sigil:') then
                    table.insert(sigils, icon:sub(7))
                end
            else
                counts.none = counts.none + 1
            end
        end
    end
end

local out = io.open(CLIENT .. 'game_trama/icons.lua', 'wb')
out:write([[
-- A Trama: the picture of each bonus, by "<sector>/<slot>" (the fronteiras' sector is "fronteira:<a>-<b>"). Made
-- by tools/trama/make_icons.lua from the server's cells and effect keys;
-- run it again when the cells change. The server's own `icon` key, when a
-- cell has one, wins; a cell missing here keeps its tag's icon.
--   asc:<file>   the Ascensão's art (game_ascensao/images)
--   spell:<words> the game's spell icon
--   sigil:<name> a generated sigil (game_trama/images/sigil_<name>)
--   art:<name>   the game's sprites put together (tools/trama/pictures); the
--                window has it framed only (images/z<n>/face_<name>)

TramaIcons = {
]])
out:write(table.concat(lines, '\n') .. '\n}\n')
out:close()

local s = io.open('tools/trama/sigils.txt', 'wb')
s:write(table.concat(sigils, '\n') .. '\n')
s:close()
print(string.format('icons.lua: %d entries (asc %d, spell %d, sigil %d, art %d), %d left to their tag', #lines, counts.asc, counts.spell, counts.sigil, counts.art, counts.none))
