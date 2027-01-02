-- The name search of the Mythos Wiki (modules/game_wiki/search.lua, words.lua):
--   luajit tools/wiki/search_test.lua      (from the root of the client)
local function plain(text)
    return text:lower()
end
WIKI_TEXT = { plain = plain }
dofile('modules/game_wiki/words.lua')
dofile('modules/game_wiki/search.lua')

local function listOf(names, more)
    local rows = {}
    for name in names:gmatch('[^|]+') do
        table.insert(rows, { name = name, words = plain(name), more = more and more[name] })
    end
    return rows
end
local items = listOf('Sword|Giant Sword|Old Giant Sword|Fire Sword|Fire Axe|Demon Shield|Demon Helmet|Magic Plate Armor|Plate Armor|Boots Of Haste|'
    .. 'Sudden Death Rune|Mana Potion|Great Mana Potion|Ring Of Healing|Rope|Hemp Rope|Bag You Desire|Bag|Egg|Carrot|Dragon Scale Mail|Pair Of Soft Boots', { Egg = 'food comidas' })
local monsters = listOf('Dragon|Dragon Lord|Dragonling|Frost Dragon|Demon|Hydra|Giant Spider|Wandering Pillar')
local spells = { { name = 'Salvation', words = 'salvation exura gran san', title = 'salvation', w = 'exura gran san' },
    { name = 'Light Healing', words = 'light healing exura', title = 'light healing', w = 'exura' } }

local failed = 0
local function check(what, got, expected)
    if got ~= expected then
        failed = failed + 1
        print(('FAILED %s: %s, not %s'):format(what, tostring(got), tostring(expected)))
    end
end
-- text, list, the first name
for _, case in ipairs({
    { 'giant sword', items, 'Giant Sword' }, { 'espada gigante', items, 'Giant Sword' }, { 'gs', items, 'Giant Sword' }, { 'giant swrod', items, 'Giant Sword' },
    { 'quem dropa giant sword', items, 'Giant Sword' }, { 'espada de fogo', items, 'Fire Sword' }, { 'machado de fogo', items, 'Fire Axe' },
    { 'mpa', items, 'Magic Plate Armor' }, { 'boh', items, 'Boots Of Haste' }, { 'runa de morte subita', items, 'Sudden Death Rune' }, { 'sd', items, 'Sudden Death Rune' },
    { 'pot de mana', items, 'Mana Potion' }, { 'anel de cura', items, 'Ring Of Healing' }, { 'onde vende rope', items, 'Rope' }, { 'bag you desire', items, 'Bag You Desire' },
    { 'elmo demoniaco', items, 'Demon Helmet' }, { 'soft boots', items, 'Pair Of Soft Boots' }, { 'comida', items, 'Egg' }, { 'ring', monsters, nil },
    { 'gs', monsters, 'Giant Spider' }, { 'dragon', monsters, 'Dragon' }, { 'fraqueza do dragon lord', monsters, 'Dragon Lord' }, { 'dragon lord com 200', monsters, 'Dragon Lord' },
    { 'dragao gelo', monsters, 'Frost Dragon' }, { 'demom', monsters, 'Demon' }, { 'hidra', monsters, 'Hydra' }, { 'exura gran san', spells, 'Salvation' }, { 'exura', spells, 'Light Healing' },
}) do
    local found = WikiSearch.names(case[2], case[1], 3)
    check('"' .. case[1] .. '"', found[1] and found[1].name, case[3])
end
-- what is asked about the thing
for text, topic in pairs({ ['quem dropa giant sword'] = 'drop', ['onde vende rope'] = 'buy', ['onde vendo demon shield'] = 'sell', ['quem compra demon shield'] = 'sell',
    ['fraqueza do dragon lord'] = 'weak', ['atributos giant sword'] = 'stats', ['onde caco hydra'] = 'hunt', ['loot do demon'] = 'drop', ['onde fica gersao'] = 'get',
    ['who buys rope'] = 'sell', ['quanto custa rope'] = 'buy' }) do
    check('"' .. text .. '" asks', WikiSearch.wants(text), topic)
end
check('"demon" asks', WikiSearch.wants('demon'), nil)
print(failed == 0 and 'wiki search: ok' or failed .. ' failed')
os.exit(failed == 0 and 0 or 1)
