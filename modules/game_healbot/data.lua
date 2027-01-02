-- What the heal bot can use: potions (with the vocation and level rules the
-- server checks in data/scripts/actions/items/potions.lua) and spells taken
-- from SpellInfo, filtered by the character's vocation.

HealData = {}

-- who a friend rule heals, besides one character by name (no name starts
-- with @)
HealData.FRIEND_PARTY = '@party'
HealData.FRIEND_ANYONE = '@anyone'

-- base vocation ids, as the server and SpellInfo use them
local SORCERER, DRUID, PALADIN, KNIGHT, MONK = 1, 2, 3, 4, 9

-- strongest first within each kind (health, then mana): power is the
-- average the server gives (potions.lua). The spirit potions heal both: they
-- sit among the health potions by their health, above an equal plain one.
-- `distilled` gives what the plain one gives, to every vocation, for 50% more
-- gold: the player picks it, a new config never starts with it
HealData.potions = {
    { id = 23375, name = 'Supreme Health Potion', stat = 'hp', power = 1000, level = 200, vocations = { KNIGHT } },
    { id = 7643, name = 'Ultimate Health Potion', stat = 'hp', power = 750, level = 130, vocations = { KNIGHT } },
    { id = 23374, name = 'Ultimate Spirit Potion', stat = 'hp', power = 501, level = 130, vocations = { PALADIN, MONK } },
    { id = 239, name = 'Great Health Potion', stat = 'hp', power = 500, level = 80, vocations = { KNIGHT } },
    { id = 7642, name = 'Great Spirit Potion', stat = 'hp', power = 301, level = 80, vocations = { PALADIN, MONK } },
    { id = 236, name = 'Strong Health Potion', stat = 'hp', power = 300, level = 50, vocations = { PALADIN, KNIGHT, MONK } },
    { id = 266, name = 'Health Potion', stat = 'hp', power = 150 },
    { id = 7876, name = 'Small Health Potion', stat = 'hp', power = 75 },
    { id = 23373, name = 'Ultimate Mana Potion', stat = 'mp', power = 500, level = 130, vocations = { SORCERER, DRUID } },
    { id = 53164, name = 'Distilled Ultimate Mana Potion', stat = 'mp', power = 500, level = 200, distilled = true },
    { id = 53162, name = 'Superior Mana Potion', stat = 'mp', power = 300, level = 100, vocations = { SORCERER, DRUID, PALADIN, MONK } },
    { id = 53163, name = 'Distilled Superior Mana Potion', stat = 'mp', power = 300, level = 130, distilled = true },
    { id = 238, name = 'Great Mana Potion', stat = 'mp', power = 200, level = 80 },
    { id = 237, name = 'Strong Mana Potion', stat = 'mp', power = 150, level = 50 },
    { id = 268, name = 'Mana Potion', stat = 'mp', power = 100 },
}

-- what the auto food eats: id = { regeneration seconds, name }. It is the
-- server's list (data/scripts/actions/items/foods.lua, its value x 12 s)
-- without the decorative cakes, the event eggs and the cookie tray, what
-- gives no regeneration, and the special foods of 20 minutes or more: the
-- server only lets those go down an empty stomach
HealData.foods = {
    [3606] = { 72, 'Egg' },
    [3250] = { 60, 'Carrot' },
    [3577] = { 180, 'Meat' },
    [21145] = { 180, 'Bottle of Glooth Wine' },
    [21144] = { 180, 'Bowl of Glooth Soup' },
    [21143] = { 120, 'Bowl of Glooth Soup' },
    [3578] = { 144, 'Fish' },
    [3579] = { 120, 'Salmon' },
    [23535] = { 360, 'Energy Bar' },
    [23545] = { 360, 'Energy Drink' },
    [3580] = { 204, 'Northern Pike' },
    [3581] = { 48, 'Shrimp' },
    [3582] = { 360, 'Ham' },
    [3583] = { 720, 'Dragon Ham' },
    [3584] = { 60, 'Pear' },
    [3585] = { 72, 'Red Apple' },
    [3586] = { 156, 'Orange' },
    [3587] = { 96, 'Banana' },
    [3588] = { 12, 'Blueberry' },
    [3589] = { 216, 'Coconut' },
    [3590] = { 12, 'Cherry' },
    [3591] = { 24, 'Strawberry' },
    [3592] = { 108, 'Grapes' },
    [904] = { 108, 'Cream Cake' },
    [3593] = { 240, 'Melon' },
    [3594] = { 204, 'Pumpkin' },
    [3595] = { 60, 'Carrot' },
    [3596] = { 72, 'Tomato' },
    [3597] = { 108, 'Corncob' },
    [3598] = { 24, 'Cookie' },
    [3599] = { 24, 'Candy Cane' },
    [3600] = { 120, 'Bread' },
    [3601] = { 36, 'Roll' },
    [3602] = { 96, 'Brown Bread' },
    [3607] = { 108, 'Cheese' },
    [3723] = { 108, 'White Mushroom' },
    [3724] = { 48, 'Red Mushroom' },
    [3725] = { 264, 'Brown Mushroom' },
    [3726] = { 360, 'Orange Mushroom' },
    [3727] = { 108, 'Wood Mushroom' },
    [3728] = { 72, 'Dark Mushroom' },
    [3729] = { 144, 'Some Mushrooms' },
    [3730] = { 36, 'Some Mushrooms' },
    [3731] = { 432, 'Fire Mushroom' },
    [3732] = { 60, 'Green Mushroom' },
    [5096] = { 48, 'Mango' },
    [5678] = { 96, 'Tortoise Egg' },
    [6125] = { 96, 'Tortoise Egg from Nargor' },
    [6277] = { 120, 'Cake' },
    [6393] = { 180, 'Cream Cake' },
    [6500] = { 240, 'Gingerbread Man' },
    [6569] = { 12, 'Candy' },
    [6574] = { 60, 'Bar of Chocolate' },
    [7158] = { 180, 'Rainbow Trout' },
    [7159] = { 156, 'Green Perch' },
    [229] = { 24, 'Ice Cream Cone' },
    [7373] = { 24, 'Ice Cream Cone' },
    [7374] = { 24, 'Ice Cream Cone' },
    [7375] = { 24, 'Ice Cream Cone' },
    [7376] = { 24, 'Ice Cream Cone' },
    [7377] = { 24, 'Ice Cream Cone' },
    [836] = { 48, 'Walnut' },
    [841] = { 48, 'Peanut' },
    [901] = { 720, 'Marlin' },
    [169] = { 108, 'Scarab Cheese' },
    [8010] = { 120, 'Potato' },
    [8011] = { 60, 'Plum' },
    [8012] = { 12, 'Raspberry' },
    [8013] = { 12, 'Lemon' },
    [8014] = { 84, 'Cucumber' },
    [8015] = { 60, 'Onion' },
    [8016] = { 12, 'Jalapeno Pepper' },
    [8017] = { 60, 'Beetroot' },
    [8019] = { 132, 'Chocolate Cake' },
    [8177] = { 84, 'Yummy Gummy Worm' },
    [8197] = { 60, 'Bulb of Garlic' },
    [10329] = { 180, 'Rice Ball' },
    [10453] = { 36, 'Terramite Eggs' },
    [10219] = { 120, 'Crocodile Steak' },
    [11459] = { 240, 'Pineapple' },
    [11460] = { 120, 'Aubergine' },
    [11461] = { 96, 'Broccoli' },
    [11462] = { 108, 'Cauliflower' },
    [11681] = { 660, 'Ectoplasmic Sushi' },
    [11682] = { 216, 'Dragonfruit' },
    [11683] = { 24, 'Peas' },
    [12310] = { 240, 'Haunch of Boar' },
    [13992] = { 660, 'Sandfish' },
    [14084] = { 168, 'Larvae' },
    [14085] = { 180, 'Deepling Filet' },
    [16103] = { 396, 'Mushroom Pie' },
    [17457] = { 120, 'Insectoid Eggs' },
    [17820] = { 180, 'Soft Cheese' },
    [17821] = { 144, 'Rat Cheese' },
    [21146] = { 300, 'Glooth Steak' },
    [22187] = { 300, 'Roasted Meat' },
    [22185] = { 96, 'Pickle Pear' },
    [24382] = { 240, 'Bug Meat' },
    [24383] = { 120, 'Cave Turnip' },
    [24948] = { 120, 'Bottle of Tibian Wine' },
    [25692] = { 180, 'Fresh Fruit' },
    [30198] = { 480, 'Meringue Cake' },
    [30202] = { 180, 'Winterberry Liquor' },
    [31560] = { 480, 'Goanna Meat' },
    [32069] = { 180, 'Candy Floss' },
    [37530] = { 120, 'Bottle of Champagne' },
    [37531] = { 60, 'Candy Floss' },
    [37532] = { 180, 'Ice Cream Cone' },
    [48116] = { 420, 'Gummy Rotworms' },
    [48251] = { 300, 'Wafer Paper Flower' },
    [48252] = { 540, 'Brigadeiro' },
    [48253] = { 540, 'Beijinho' },
    [48254] = { 780, 'Churro Heart' },
}

-- condition the player has -> spell that removes it
HealData.cures = {
    { state = 'Poison', words = 'exana pox' },
    { state = 'Burn', words = 'exana flam' },
    { state = 'Energy', words = 'exana vis' },
    { state = 'Cursed', words = 'exana mort' },
    { state = 'Bleeding', words = 'exana kor' },
}

local HEALING_GROUP = 2

-- the client gets Tibia's own vocation ids (1 knight ... 5 monk, +10 when
-- promoted); SpellInfo and the server use their base ids
local CLIENT_VOCATIONS = {
    [1] = KNIGHT, [11] = KNIGHT,
    [2] = PALADIN, [12] = PALADIN,
    [3] = SORCERER, [13] = SORCERER,
    [4] = DRUID, [14] = DRUID,
    [5] = MONK, [15] = MONK,
}

function HealData.vocation(player)
    return CLIENT_VOCATIONS[player:getVocation()] or 0
end

function HealData.potion(id)
    for _, potion in ipairs(HealData.potions) do
        if potion.id == id then
            return potion
        end
    end
end

function HealData.potionsFor(vocation)
    local list = {}
    for _, potion in ipairs(HealData.potions) do
        if not potion.vocations or table.contains(potion.vocations, vocation) then
            list[#list + 1] = potion
        end
    end
    return list
end

local spellCache = {}

-- 0 means "none": SpellInfo has a real spell with id 0. Two spells can share
-- an id (Magic Patch "exura infir" and Mud Attack "exori infir tera" are both
-- 174, on the server too), so the healing one wins: rules only hold spells
-- from the lists below, never an attack
function HealData.spell(id)
    if not id or id == 0 then
        return nil
    end
    if spellCache[id] == nil then
        local found
        for _, spell in pairs(SpellInfo.Default) do
            if spell.id == id and (not found or Spells.getPrimaryGroup(spell) == HEALING_GROUP) then
                found = spell
            end
        end
        spellCache[id] = found or false
    end
    return spellCache[id] or nil
end

-- how strong a spell is for the bot, to list the strongest first: about
-- what one cast heals (the regenerations utura and utura gran below the
-- instant heals of their level), the friend heals and the hastes by their
-- strength too. A spell not listed goes by its level
local POWER = {
    ['exura max vita'] = 1000, ['exura med ico'] = 950, ['exura gran san'] = 900,
    ['exura gran ico'] = 850, ['exura vita'] = 800, ['exura gran tio'] = 750,
    ['exura mas nia'] = 700, ['exura san'] = 600, ['exura gran mas res'] = 550,
    ['exura ico'] = 400, ['exura gran'] = 380, ['utura gran'] = 300, ['utura'] = 250,
    ['exura'] = 150, ['exura infir ico'] = 60, ['exura infir'] = 50, ['exura dis'] = 10,
    ['exura gran sio'] = 1000, ['exura sio'] = 500, ['exura tio sio'] = 450,
    ['utani tempo hur'] = 300, ['utani gran hur'] = 200, ['utani hur'] = 100,
}

function HealData.power(spell)
    return POWER[spell.words] or spell.level or 0
end

-- a spell of the promoted vocation alone (exeta res) counts too; the server
-- refuses it to who has no promotion, and the engine then leaves it aside
local PROMOTED = { [1] = 5, [2] = 6, [3] = 7, [4] = 8, [9] = 10 }
local function vocationSpells(vocation, accept)
    local list = {}
    for _, spell in pairs(SpellInfo.Default) do
        if (table.contains(spell.vocations, vocation) or table.contains(spell.vocations, PROMOTED[vocation]))
            and accept(spell) then
            list[#list + 1] = spell
        end
    end
    table.sort(list, function(a, b)
        local pa, pb = HealData.power(a), HealData.power(b)
        if pa ~= pb then
            return pa > pb
        end
        if a.level ~= b.level then
            return a.level > b.level
        end
        return a.words < b.words
    end)
    return list
end

local function isHealing(spell)
    return Spells.getPrimaryGroup(spell) == HEALING_GROUP and not spell.words:find('^exana')
end

-- spells that heal the caster
function HealData.healSpells(vocation)
    return vocationSpells(vocation, function(spell)
        return isHealing(spell) and not spell.parameter
    end)
end

-- spells cast on another player: exura sio "name"
function HealData.friendSpells(vocation)
    return vocationSpells(vocation, function(spell)
        return isHealing(spell) and spell.parameter
    end)
end

function HealData.hasteSpells(vocation)
    return vocationSpells(vocation, function(spell)
        return spell.words:find('^utani') ~= nil
    end)
end

function HealData.shieldSpells(vocation)
    return vocationSpells(vocation, function(spell)
        return spell.words == 'utamo vita'
    end)
end

-- exana vita, which takes the magic shield off (nil for a vocation
-- without it)
function HealData.unshieldSpell(vocation)
    return vocationSpells(vocation, function(spell)
        return spell.words == 'exana vita'
    end)[1]
end

-- The caster: the attack spells it may cast on its own, never one that asks
-- for a name. The aimed spells of the Ascensão go at the monster being
-- attacked (game_skillshot's castAt) instead of where the mouse points:
--   cooldown : the spell's own, for those the server times in Lua (the
--              cooldown the client hears of is the short one that lets the
--              second cast through)
--   recast   : a two-step spell is said again after this many ms (`sqm` to
--              the target): the Raio Arcano at full strength, never before
--              the server takes the spell again (half a second)
-- Since 2026-11-29 only the Raio Arcano and the Lança Ricochete are timed
-- in Lua; the others are one press with the cooldown the client hears of.
-- The Muralha Glacial is left out: a wall across the way is no attack.
local AIMED = {
    ['exori tera ico'] = {},
    ['exani gran ico'] = {},
    ['exori grip'] = {},
    ['exori gran san vis'] = {},
    ['exevo gran san vis'] = {},
    ['exori con vis'] = { cooldown = 10000 },
    ['exevo gran vis'] = { cooldown = 14000, recast = function() return 1600 end },
    ['exevo meteor'] = {},
    ['exevo vis mort'] = {},
    ['exori frigo vis'] = {},
    ['exori tera vis'] = {},
    ['exori sonic pug'] = {},
    ['exori dra pug'] = {},
    ['exani tera pug'] = {},
}
local NOT_CAST = { ['exevo frigo grav'] = true }

-- the Ascensão's spells by their names in its window: the caster lists them
-- first (they are the strongest a character has) and by name
local ASCENSAO = {
    ['exori tera ico'] = 'Corte Sísmico', ['exani gran ico'] = 'Salto do Titã',
    ['exori grip'] = 'Gancho do Carrasco', ['exori gran san vis'] = 'Flecha do Crepúsculo',
    ['exevo gran san vis'] = 'Chuva de Juízo', ['exori con vis'] = 'Lança Ricochete',
    ['exevo gran vis'] = 'Raio Arcano', ['exevo meteor'] = 'Meteoro',
    ['exevo vis mort'] = 'Esfera do Vazio', ['exori frigo vis'] = 'Estilhaço de Gelo',
    ['exori tera vis'] = 'Raízes Errantes', ['exori sonic pug'] = 'Palma Sônica',
    ['exori dra pug'] = 'Chute do Dragão', ['exani tera pug'] = 'Passo Fantasma',
}

-- the Ascensão name of a spell, nil for the others
function HealData.ascensao(spell)
    return spell and ASCENSAO[spell.words] or nil
end

-- The spells that go the way the character faces (waves, beams, sweeps): the
-- caster turns the character for them. `rows` is how many tiles to each side
-- of the middle a row reaches, from the row in front of the character
-- outwards; `beside` how many tiles to each side of the character itself are
-- hit as well. The server's areas (register_spells.lua), without the larger
-- ones the Wheel gives.
local WAVE = { rows = { 0, 1, 1, 2 } }
local SQUARE_WAVE = { rows = { 0, 0, 1, 1, 1 } }
local FRONT_SWEEP = { rows = { 1 } }
local DIRECTIONAL = {
    ['exevo flam hur'] = WAVE,
    ['exevo frigo hur'] = WAVE,
    ['exevo infir flam hur'] = WAVE,
    ['exevo infir frigo hur'] = WAVE,
    ['exevo dis flam hur'] = WAVE,
    ['exevo gran flam hur'] = { rows = { 0, 1, 1, 2, 2 } },
    ['exevo gran frigo hur'] = { rows = { 0, 1, 1 } },
    ['exevo tera hur'] = SQUARE_WAVE,
    ['exevo vis hur'] = SQUARE_WAVE,
    ['exevo vis lux'] = { rows = { 0, 0, 0, 0, 0 } },
    ['exevo gran vis lux'] = { rows = { 0, 0, 0, 0, 0, 0, 0, 0 } },
    ['exevo max mort'] = { rows = { 0, 0, 0, 0, 0, 0 } },
    ['exori min'] = FRONT_SWEEP,
    ['exori infir min'] = FRONT_SWEEP,
    ['exori mas pug'] = { rows = { 1, 1, 0 }, beside = 1 },
    ['exori gran mas pug'] = { rows = { 2, 1, 1, 0 }, beside = 1 },
    ['exori mas nia'] = { rows = { 2, 2, 2, 1 }, beside = 2 },
}
local ATTACK_GROUP = 1

-- how the caster handles an aimed spell, nil for a plain one
function HealData.aimed(spell)
    return spell and AIMED[spell.words] or nil
end

-- the tiles a spell cast the way the character faces hits, nil for the others
-- the attack spell said with these words, or nil
local attackWords

function HealData.attackByWords(text)
    if not attackWords then
        attackWords = {}
        for _, spell in pairs(SpellInfo.Default) do
            if spell.type == 'Instant' and Spells.getPrimaryGroup(spell) == ATTACK_GROUP then
                attackWords[spell.words:lower()] = spell
            end
        end
    end
    return attackWords[tostring(text):lower():trim()]
end

-- The spells cast on the character itself that hit around it: how far to each
-- side they go in the character's own row, then in the row after it, outwards
-- (the server's areas, register_spells.lua, without the larger ones the Wheel
-- gives). `hole`: the tiles next to the character are left out. They were all
-- counted within 3 sqm, and an exori, which hits 1, went out with nothing
-- beside the knight.
local SQUARE_1 = { 1, 1 }
local CIRCLE_3 = { 3, 3, 2, 1 }
local CIRCLE_5 = { 5, 4, 3, 2, 1, 0 }
local CIRCLE_6 = { 6, 5, 4, 3, 2, 1, 0 }
local BURST = { 4, 4, 3, 2, 1, hole = 1 }
local AROUND = {
    ['exori'] = SQUARE_1,
    ['exori gran'] = SQUARE_1,
    ['exori mas ico scu'] = SQUARE_1,
    ['exori mas'] = CIRCLE_3,
    ['exevo mas san'] = CIRCLE_3,
    ['exevo gran mas flam'] = CIRCLE_5,
    ['exevo gran mas frigo'] = CIRCLE_5,
    ['exevo gran mas vis'] = CIRCLE_6,
    ['exevo gran mas tera'] = CIRCLE_6,
    ['exevo ulus frigo'] = BURST,
    ['exevo ulus tera'] = BURST,
}

-- the area a spell hits around the character, nil for the others
function HealData.around(spell)
    return spell and AROUND[spell.words] or nil
end

function HealData.directional(spell)
    return spell and DIRECTIONAL[spell.words] or nil
end

function HealData.attackSpells(vocation)
    local list = vocationSpells(vocation, function(spell)
        return Spells.getPrimaryGroup(spell) == ATTACK_GROUP and spell.type == 'Instant' and not spell.parameter
            and not NOT_CAST[spell.words]
    end)
    -- the Ascensão's first, in the order of their paths
    local first, rest = {}, {}
    for _, spell in ipairs(list) do
        table.insert(ASCENSAO[spell.words] and first or rest, spell)
    end
    for _, spell in ipairs(rest) do
        first[#first + 1] = spell
    end
    return first
end

-- The caster's utility (engine.lua, pickUtility): the support spells it can
-- keep going, by their words.
--   lasts  : ms until it is cast again (none: as soon as its cooldown is over)
--   set    : one of these at a time, the next takes the last one off
--   always : with no monster too (the others: only while attacking one)
--   near   : the sqm around the character where the monsters are counted
--            (none: the screen)
--   party  : only with someone of the party on screen
--   note   : what the player should know before picking it
-- Not here: Swift Foot (no attack for 10 s), the magic shield and the hastes
-- (Support page) and what needs a name or a place.
local PARTY_LASTS = 115 * 1000
local UTILITY = {
    ['utito tempo'] = { lasts = 10000, set = 'stance' },
    ['utamo tempo'] = { lasts = 13000, set = 'stance' },
    ['exeta res'] = { lasts = 5000, near = 1 },
    ['exeta amp res'] = { lasts = 12000 },
    ['utito tempo san'] = { lasts = 10000, note = 'No healing spell works for 10 seconds after it.' },
    ['exana amp res'] = { lasts = 12000 },
    ['utevo grav san'] = {},
    ['exori moe'] = { target = true },
    ['exori kor'] = { target = true },
    ['utana vid'] = { lasts = 200 * 1000, always = true },
    ['exori mas res'] = { lasts = 16000, near = 3 },
    ['utevo nia'] = {},
    ['utamo tio'] = {},
    ['utori virtu'] = { lasts = math.huge, set = 'virtue', always = true },
    ['utito virtu'] = { lasts = math.huge, set = 'virtue', always = true },
    ['utura tio'] = { lasts = math.huge, set = 'virtue', always = true },
    ['utito mas sio'] = { lasts = PARTY_LASTS, always = true, party = true },
    ['utamo mas sio'] = { lasts = PARTY_LASTS, always = true, party = true },
    ['utori mas sio'] = { lasts = PARTY_LASTS, always = true, party = true },
    ['utura mas sio'] = { lasts = PARTY_LASTS, always = true, party = true },
    ['utevo mas sio'] = { lasts = 295 * 1000, always = true, party = true },
}
for _, words in ipairs({ 'eq', 'sac', 'ven', 'dru', 'tio' }) do
    UTILITY['uteta res ' .. words] = {} -- the avatars
    UTILITY['utevo gran res ' .. words] = { always = true } -- the familiars
end

function HealData.utility(spell)
    return spell and UTILITY[spell.words] or nil
end

function HealData.utilitySpells(vocation)
    return vocationSpells(vocation, function(spell)
        return UTILITY[spell.words] ~= nil
    end)
end

-- the runes the caster throws at the target (client ids)
HealData.runes = {
    { id = 3155, name = 'Sudden death rune', level = 45 },
    { id = 3191, name = 'Great fireball rune', level = 30 },
    { id = 3161, name = 'Avalanche rune', level = 30 },
    { id = 3202, name = 'Thunderstorm rune', level = 28 },
    { id = 3175, name = 'Stone shower rune', level = 28 },
    { id = 3200, name = 'Explosion rune', level = 31 },
    { id = 3158, name = 'Icicle rune', level = 28 },
    { id = 3198, name = 'Heavy magic missile rune', level = 25 },
    { id = 3189, name = 'Fireball rune', level = 27 },
    { id = 3182, name = 'Holy missile rune', level = 27 },
}

function HealData.rune(id)
    for _, rune in ipairs(HealData.runes) do
        if rune.id == id then
            return rune
        end
    end
    return nil
end

-- spells that only spend mana on the caster (utana vid, utevo lux, the
-- heals): what the bot casts to train magic level. Runes are left out:
-- they need a blank rune in the hand
function HealData.trainSpells(vocation)
    return vocationSpells(vocation, function(spell)
        return Spells.getPrimaryGroup(spell) ~= 1 and not spell.parameter and (spell.mana or 0) > 0
            and spell.type ~= 'Conjure' and not spell.words:find('^ad')
    end)
end

local curesCache = {}

function HealData.curesFor(vocation)
    if curesCache[vocation] then
        return curesCache[vocation]
    end
    local list = {}
    for _, cure in ipairs(HealData.cures) do
        local spell = Spells.getSpellByWords(cure.words)
        if spell and table.contains(spell.vocations, vocation) then
            list[#list + 1] = { state = PlayerStates[cure.state], spell = spell }
        end
    end
    curesCache[vocation] = list
    return list
end

-- the lists above are strongest first: the first entry the character can
-- already use
function HealData.best(list, level, accept)
    for _, entry in ipairs(list) do
        if (entry.level or 0) <= level and (not accept or accept(entry)) then
            return entry
        end
    end
end

-- what the character can use now, strongest first (what his level does not
-- reach yet is left out and shows up the moment he gets there)
function HealData.usable(list, level)
    local out = {}
    for _, entry in ipairs(list) do
        if (entry.level or 0) <= level then
            out[#out + 1] = entry
        end
    end
    return out
end
