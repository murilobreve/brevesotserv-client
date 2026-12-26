-- The words of the Opus card that a newcomer does not know, explained while Alt
-- is held (a player, 2026-12-25: "vi que tem algo de Fervor mas não tem como
-- saber o que é"; the owner liked it). In a scheme or here, [word] marks one;
-- `match` are the forms it is written in. One idea a sentence, two at most.
-- `icon` is images/pic_* or tag_*, shown at its own 32 px. UTF-8.

TramaWords = {
    { icon = 'voto', name = { 'Voto', 'Vow' }, match = { 'voto', 'vow' },
        text = { 'Bônus com uma regra. Cumpra e o Fervor enche; quebre e ele zera.', 'A bonus with a rule. Keep it and Fervor fills; break it and it is back to 0.' } },
    { icon = 'fervor', name = { 'Fervor', 'Fervor' }, match = { 'fervor' },
        text = { 'Carga que vai de 0 a 10. Enche enquanto você luta e esvazia quando você para.', 'A charge from 0 to 10. It fills while you fight and empties when you stop.' } },
    { icon = 'marca', name = { 'Marcado', 'Marked' }, match = { 'marcado', 'marcados', 'marked' },
        text = { 'Monstro com a sua marca. Só a que você pôs vale para você.', 'A monster with your mark. Only the one you put counts for you.' } },
    { icon = 'slow', name = { 'Lento', 'Slowed' }, match = { 'lento', 'lentos', 'slowed', 'slower' },
        text = { 'Anda de 30% a 60% mais devagar por uns segundos. Bosses são imunes.', 'Walks 30% to 60% slower for a few seconds. Bosses are immune.' } },
    { icon = 'root', name = { 'Preso', 'Rooted' }, match = { 'preso', 'presos', 'rooted' },
        text = { 'Não sai do lugar. Bosses são imunes.', 'Cannot leave its square. Bosses are immune.' } },
    { icon = 'beside', name = { 'Colado', 'Beside' }, match = { 'colado', 'colados', 'beside you', 'beside' },
        text = { 'No sqm ao lado, contando as diagonais.', 'On the next square, diagonals too.' } },
    { icon = 'mira', name = { 'Alvo único', 'Single target' }, match = { 'alvo único', 'single-target' },
        text = { 'Magia que acerta um alvo só, como exori ico. O ataque básico não conta.', 'A spell that hits one target alone, such as exori ico. The basic attack does not count.' } },
    { icon = 'area', name = { 'UE', 'UE' }, match = { 'ue', 'ues' },
        text = { 'A maior magia de área da vocação, como exevo gran mas flam.', 'The vocation\'s largest area spell, such as exevo gran mas flam.' } },
    { icon = 'again', name = { 'Golpe médio', 'Average hit' }, match = { 'golpe médio', 'average hit' },
        text = { 'A média de dano dos seus últimos golpes.', 'The average damage of your last hits.' } },
    { icon = 'guarda', name = { 'Escudo', 'Shield' }, match = { 'escudo', 'shield' },
        text = { 'Absorve o dano antes da sua vida, até acabar ou passar o tempo.', 'Takes the damage before your health does, until it is spent or its time is up.' } },
    { icon = 'harmonia', name = { 'Harmonia', 'Harmony' }, match = { 'harmonia', 'harmony' },
        text = { 'Recurso do Monk, de 0 a 5. Uns golpes juntam, outros gastam tudo para ferir mais.', 'The Monk\'s resource, 0 to 5. Some hits build it, others spend it all to hit harder.' } },
    { icon = 'harmonia', name = { 'Virtude', 'Virtue' }, match = { 'virtude', 'virtue' },
        text = { 'As três posturas do Monk: utori virtu, utito virtu e utura tio.', 'The Monk\'s three stances: utori virtu, utito virtu and utura tio.' } },
    { icon = 'omen2', name = { 'Presságio', 'Omen' }, match = { 'presságio', 'presságios', 'omen', 'omens' },
        text = { 'Um dado escolhe um dos seis. Vale até o próximo.', 'A die picks one of the six. It lasts until the next.' } },
}
