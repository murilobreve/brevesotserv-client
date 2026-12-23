-- A Trama: the words of the numbers. The server's board message may carry
-- `stats` = { [key] = { pt, en, unit, group } } and `when` = { [id] = { pt,
-- en } }: then the window reads those. Until it does, this copy of the
-- motor's vocabulary (scripts/trama/motor/00_vocab.lua and its GUIA_EFEITOS,
-- 2026-12-07: the same words as the server's "Meus bônus") names
-- them; a key missing here shows as itself, never an error.
-- `group`: the three heaps "Sua build" folds the totals into.

TramaVocab = TramaVocab or {}
local V = TramaVocab

local A, D, S = 'ataque', 'defesa', 'sustento'

-- key = { pt, en, unit, group } (Portuguese in UTF-8: the window converts)
V.stats = {
    critical_chance = { 'Chance de crítico', 'Critical hit chance', '%', A },
    critical_damage = { 'Dano crítico', 'Critical hit damage', '%', A },
    life_leech = { 'Roubo de vida', 'Life leech', '%', S },
    mana_leech = { 'Roubo de mana', 'Mana leech', '%', S },
    attack_speed = { 'Velocidade de ataque', 'Attack speed', '%', A },
    cooldown_reduction = { 'Redução de recarga', 'Cooldown reduction', '%', A },
    dodge = { 'Esquiva', 'Dodge', '%', D },
    physical_resist = { 'Resistência física', 'Physical resist', '%', D },
    max_health = { 'Vida máxima', 'Max health', '%', D },
    max_mana = { 'Mana máxima', 'Max mana', '%', S },
    mending = { 'Cura recebida', 'Healing received', '%', S },
    spell_damage = { 'Dano de magias de ataque', 'Attack spell damage', '%', A },
    ally_heal = { 'Cura em aliados', 'Ally healing', '%', S },
    ml_flat = { 'Magic level', 'Magic level', '', A },
    skill_melee = { 'Skills corpo a corpo', 'Melee skills', '', A },
    skill_distance = { 'Skill de distância', 'Distance skill', '', A },
    skill_fist = { 'Skill de punhos', 'Fist skill', '', A },
    speed = { 'Velocidade', 'Speed', '', S },
    damage = { 'Dano em monstros', 'Damage to monsters', '%', A },
    dmg_strike = { 'Dano de golpes de alvo único', 'Single-target spell damage', '%', A },
    dmg_area = { 'Dano de magias de área', 'Area spell damage', '%', A },
    dmg_ue = { 'Dano dos UEs', 'Ultimate explosion damage', '%', A },
    dmg_wave = { 'Dano de waves, beams e bursts', 'Wave, beam and burst damage', '%', A },
    dmg_rune = { 'Dano de runas', 'Rune damage', '%', A },
    dmg_basic = { 'Dano do ataque básico', 'Basic attack damage', '%', A },
    dmg_vs_slowed = { 'Dano em alvos lentos', 'Damage to slowed targets', '%', A },
    dmg_vs_marked = { 'Dano em alvos marcados', 'Damage to marked targets', '%', A },
    dmg_vs_low_health = { 'Dano em alvos abaixo de 30% de vida', 'Damage to targets under 30% health', '%', A },
    dmg_vs_full_health = { 'Dano em alvos com a vida cheia', 'Damage to targets at full health', '%', A },
    dmg_vs_boss = { 'Dano em chefes', 'Damage to bosses', '%', A },
    healing_done = { 'Cura das suas magias', 'Healing done', '%', S },
    damage_taken = { 'Menos dano recebido de monstros', 'Less damage taken from monsters', '%', D },
    mana_per_kill = { 'Mana por morte (% da máxima)', 'Mana per kill (% of max)', '%', S },
    health_per_kill = { 'Vida por morte (% da máxima)', 'Health per kill (% of max)', '%', S },
    skillshot_damage = { 'Força dos skillshots', 'Skillshot strength', '%', A },
}
local ELEMENTS = { fire = { 'fogo', 'Fire' }, earth = { 'terra', 'Earth' }, energy = { 'energia', 'Energy' },
    ice = { 'gelo', 'Ice' }, holy = { 'sagrado', 'Holy' }, death = { 'morte', 'Death' } }
for key, names in pairs(ELEMENTS) do
    V.stats[key .. '_resist'] = { 'Resistência a ' .. names[1], names[2] .. ' resist', '%', D }
    V.stats[key .. '_spell_damage'] = { 'Dano de magias de ' .. names[1], names[2] .. ' spell damage', '%', A }
end

V.when = {
    full_health = { 'com a vida cheia', 'at full health' },
    low_health = { 'abaixo de 30% de vida', 'under 30% health' },
    standing_still_2s = { 'parado há 2 s', 'standing still for 2 s' },
    moving = { 'andando (nos últimos 2 s)', 'moving (in the last 2 s)' },
    mana_shield = { 'com magic shield', 'under magic shield' },
    full_harmony = { 'com a harmonia cheia', 'at full harmony' },
    night = { 'à noite no jogo', 'at night in the game' },
    in_party = { 'em party', 'in a party' },
    vs_marked = { 'em alvo marcado por você', 'on a target you marked' },
    vs_slowed = { 'em alvo lento', 'on a slowed target' },
    vs_low_health = { 'em alvo abaixo de 30% de vida', 'on a target under 30% health' },
    vs_full_health = { 'em alvo com a vida cheia', 'on a target at full health' },
    vs_boss = { 'em chefe', 'on a boss' },
    vs_not_boss = { 'em monstro que não é chefe', 'on a monster that is no boss' },
}

-- the tags' names (the icons are board.lua's), by the ASCII key
V.tags = {
    aco = { 'Aço', 'Steel' }, sangue = { 'Sangue', 'Blood' }, guarda = { 'Guarda', 'Guard' }, mira = { 'Mira', 'Aim' },
    sagrado = { 'Sagrado', 'Holy' }, fogo = { 'Fogo', 'Fire' }, gelo = { 'Gelo', 'Ice' }, terra = { 'Terra', 'Earth' },
    energia = { 'Energia', 'Energy' }, morte = { 'Morte', 'Death' }, cura = { 'Cura', 'Healing' },
    harmonia = { 'Harmonia', 'Harmony' }, passo = { 'Passo', 'Step' }, area = { 'Área', 'Area' },
    marca = { 'Marca', 'Mark' }, sorte = { 'Sorte', 'Luck' }, risco = { 'Risco', 'Risk' }, voto = { 'Voto', 'Vow' },
}
