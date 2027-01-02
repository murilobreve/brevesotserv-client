-- The bonuses of rarity items by one name in Portuguese everywhere: the drop's
-- card, the item's card, Meus bônus, Gersao's list and the rare market read
-- it from here (the server sends the English label). The words are the Opus's
-- (game_trama/vocab.lua). A name that is not here is a power's own (Frenzy,
-- Onslaught...) and stays.

local PT = {
    ['ally healing'] = 'Cura em aliados',
    ['ammo saver'] = 'Economia de munição',
    ['armor'] = 'Armadura',
    ['attack'] = 'Ataque',
    ['attack speed'] = 'Velocidade de ataque',
    ['attack spell damage'] = 'Dano de magias de ataque',
    ['axe skill'] = 'Skill de machado',
    ['cleave damage'] = 'Dano nos vizinhos do alvo',
    ['club skill'] = 'Skill de clava',
    ['cooldown reduction'] = 'Redução de recarga',
    ['critical hit chance'] = 'Chance de crítico',
    ['critical hit damage'] = 'Dano crítico',
    ['damage taken per hit'] = 'Dano recebido por golpe',
    ['damage per hit'] = 'Dano por golpe',
    ['death resist'] = 'Resistência a morte',
    ['death resist pierce'] = 'Fura resistência a morte',
    ['death spell damage'] = 'Dano de magias de morte',
    ['defense'] = 'Defesa',
    ['distance skill'] = 'Skill de distância',
    ['dodge chance'] = 'Esquiva',
    ['earth resist'] = 'Resistência a terra',
    ['earth resist pierce'] = 'Fura resistência a terra',
    ['earth spell damage'] = 'Dano de magias de terra',
    ['emergency heal'] = 'Cura de emergência',
    ['energy resist'] = 'Resistência a energia',
    ['energy resist pierce'] = 'Fura resistência a energia',
    ['energy spell damage'] = 'Dano de magias de energia',
    ['experience'] = 'Experiência',
    ['fire resist'] = 'Resistência a fogo',
    ['fire resist pierce'] = 'Fura resistência a fogo',
    ['fire spell damage'] = 'Dano de magias de fogo',
    ['fist skill'] = 'Skill de punhos',
    ['healing received'] = 'Cura recebida',
    ['health per regen tick'] = 'Vida a cada regeneração',
    ['hit chance'] = 'Chance de acerto',
    ['holy resist'] = 'Resistência a sagrado',
    ['holy resist pierce'] = 'Fura resistência a sagrado',
    ['holy spell damage'] = 'Dano de magias sagradas',
    ['ice resist'] = 'Resistência a gelo',
    ['ice resist pierce'] = 'Fura resistência a gelo',
    ['ice spell damage'] = 'Dano de magias de gelo',
    ['life leech'] = 'Roubo de vida',
    ['long shot damage'] = 'Dano de tiro longo',
    ['loot chance'] = 'Chance de loot',
    ['mana leech'] = 'Roubo de mana',
    ['mana per regen tick'] = 'Mana a cada regeneração',
    ['max health'] = 'Vida máxima',
    ['max mana'] = 'Mana máxima',
    ['melee skills'] = 'Skills corpo a corpo',
    ['perfect shot damage'] = 'Dano de tiro perfeito',
    ['physical reflect'] = 'Reflexo de dano físico',
    ['physical resist'] = 'Resistência física',
    ['quiver slots'] = 'Espaços na aljava',
    ['range'] = 'Alcance',
    ['rarity find chance'] = 'Chance de item raro',
    ['speed'] = 'Velocidade',
    ['sword skill'] = 'Skill de espada',
    ['wand/rod damage'] = 'Dano de wand e rod',
}

local function portuguese()
    local locale = modules.client_locales and modules.client_locales.getCurrentLocale and modules.client_locales.getCurrentLocale()
    return not locale or locale.name == 'pt'
end

---"Life Leech" or "+3% Life Leech" in the player's language (Latin-1)
function bonusInLanguage(text)
    if type(text) ~= 'string' or not portuguese() then
        return text
    end
    local value, label = text:match('^([%+%-]?[%d%.,]+%%?%s+)(.+)$')
    local known = PT[(label or text):lower()]
    -- a spell's own damage: "Exori Gran Ico Damage"
    local spell = not known and (label or text):match('^(Ex%l+.-) Damage$')
    if spell then
        return (value or '') .. 'Dano de ' .. spell
    end
    if not known then
        return text
    end
    return (value or '') .. known:gsub('\195(.)', function(c) return string.char(c:byte() + 64) end)
end
