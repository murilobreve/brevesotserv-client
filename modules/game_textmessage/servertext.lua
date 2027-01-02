-- The server's own sentences (refusals, skill and level gains) in Portuguese.
-- Only what is drawn changes: every other listener reads the server's text.
-- A sentence that is not here is shown as it came. Latin-1.
ServerText = {}

local EXACT = {
    ['The cars left the game for now.'] = 'Os carros saíram do jogo por enquanto.',
    ['This item is already rare. The Rarus Scroll only works on an item with no rarity.'] = 'Este item já é raro. O Pergaminho Rarus só funciona em item sem raridade.',
    ['This item has no rarity yet. Use a Rarity Scroll first.'] = 'Este item é normal, sem raridade. Use antes um Pergaminho de Raridade nele.',
    ['This item cannot have a rarity. Use it on a weapon or armor.'] = 'Este item não pode ter raridade. Use em uma arma ou equipamento.',
    ['Use it on a weapon, armor or shield.'] = 'Use em uma arma, armadura ou escudo.',
    ['The item must be with you (equipped or in your backpack).'] = 'O item precisa estar com você, vestido ou na mochila.',
    ['Sorry, not possible.'] = 'Não dá para fazer isso.',
    ['You cannot use this object.'] = 'Isso não pode ser usado.',
    ['You may use this only inside a house.'] = 'Isso só funciona dentro de uma casa.',
    ['You are full.'] = 'Você está satisfeito.',
    ['There is no way.'] = 'Não há caminho até lá.',
    ['Destination is out of reach.'] = 'Não dá para chegar lá.',
    ['There is not enough room.'] = 'Não há espaço.',
    ['This is impossible.'] = 'Isso é impossível.',
    ['Too far away.'] = 'Longe demais.',
    ['First go downstairs.'] = 'Desça primeiro.',
    ['First go upstairs.'] = 'Suba primeiro.',
    ['You cannot throw there.'] = 'Não dá para jogar ali.',
    ['You cannot take this object.'] = 'Isso não pode ser pego.',
    ['You cannot move this object.'] = 'Isso não pode ser movido.',
    ['This item cannot be moved there.'] = 'O item não pode ir para lá.',
    ['This item is not yours.'] = 'Este item não é seu.',
    ['You are not the owner.'] = 'Você não é o dono.',
    ['You are not invited.'] = 'Você não foi convidado.',
    ['This object is too heavy for you to carry.'] = 'Pesado demais para a sua capacidade.',
    ['You cannot put more objects in this container.'] = 'Não cabe mais nada aqui.',
    ['You cannot put more items in this container.'] = 'Não cabe mais nada aqui.',
    ['You cannot put more items in this depot.'] = 'O seu depot está cheio.',
    ['Both hands need to be free.'] = 'Você precisa das duas mãos livres.',
    ['Drop the double-handed object first.'] = 'Tire antes a arma de duas mãos.',
    ['You cannot dress this object there.'] = 'Isso não se usa aí.',
    ['Put this object in your hand.'] = 'Ponha isto na mão.',
    ['Put this object in both hands.'] = 'Isto precisa das duas mãos.',
    ['You may only use one weapon.'] = 'Só dá para usar uma arma.',
    ['You may use only one shield.'] = 'Só dá para usar um escudo.',
    ['You are exhausted.'] = 'Calma: ainda está recarregando.',
    ['You do not have enough mana.'] = 'Falta mana.',
    ['You do not have enough soul.'] = 'Faltam pontos de alma.',
    ['You do not have enough level.'] = 'Isto pede um level maior que o seu. Passe o mouse em cima para ver qual.',
    ['You do not have enough magic level.'] = 'O seu magic level ainda não chega.',
    ['You do not have the required magic level to use this rune.'] = 'O seu magic level ainda não chega para esta runa.',
    ['You do not have enough money.'] = 'Falta gold.',
    ["You don't have enough gold."] = 'Falta gold.',
    ['The scroll did not fit in your backpack: it is in your inbox.'] = 'O pergaminho não coube na mochila: está no seu inbox.',
    ['You need a premium account.'] = 'É preciso ter conta premium.',
    ['You need to learn this spell first.'] = 'Você ainda não aprendeu esta magia.',
    ['Your vocation cannot use this spell.'] = 'A sua vocação não usa esta magia.',
    ['You need to equip a weapon to use this spell.'] = 'Equipe uma arma para usar esta magia.',
    ['You need a magic item to cast this spell.'] = 'Esta magia precisa de um item mágico.',
    ['You can only use this rune on creatures.'] = 'Esta runa só funciona em criaturas.',
    ['You can only use it on creatures.'] = 'Escolha um alvo primeiro: clique num monstro.',
    ['You have nothing in your bags that this NPC buys.'] = 'Nada para vender. Ferramentas, itens raros e o que você está usando ficam com você.',
    ['You just lost your daily reward streak.'] = 'A sua sequência de prêmios diários recomeçou.',
    ['Creature is not reachable.'] = 'Não dá para alcançar a criatura.',
    ['Player is not reachable.'] = 'Não dá para alcançar o jogador.',
    ['This action is not permitted in a protection zone.'] = 'Aqui é área protegida: saia dela para lutar.',
    ['You may not attack this player.'] = 'Você não pode atacar este jogador.',
    ['You may not attack this creature.'] = 'Esta criatura não pode ser atacada.',
    ['You may not attack a person in a protection zone.'] = 'O alvo está em área protegida.',
    ['You may not attack a person while you are in a protection zone.'] = 'Você está em área protegida: saia para atacar.',
    ['Turn secure mode off if you really want to attack unmarked players.'] = 'Desligue o modo seguro para atacar jogadores sem caveira.',
    ['You may not logout during or immediately after a fight!'] = 'Você está em combate: espere um pouco para sair.',
    ['You can not logout here.'] = 'Não dá para sair do jogo aqui.',
    ['You can not enter a protection zone after attacking another player.'] = 'Você atacou um jogador: a área protegida fica fechada por um tempo.',
    ['A player with this name is not online.'] = 'Esse jogador não está online.',
    ['You already claimed your reward.'] = 'Você já pegou este prêmio.',
    ['No loot.'] = 'Sem loot.',
    ['You have left the party.'] = 'Você saiu da party.',
    ['Your party has been disbanded.'] = 'A party acabou.',
    ['You are now the leader of the party.'] = 'Agora você lidera a party.',
    ['Shared Experience is now active.'] = 'XP dividido na party.',
    ['Shared Experience has been deactivated.'] = 'XP da party desligado: cada um com o seu.',
    ['Shared Experience has been activated, but some members of your party are too far away.'] = 'XP dividido, mas alguém da party está longe demais.',
    ['Shared Experience has been activated, but the level spread of your party is too wide.'] = 'XP dividido, mas os levels da party estão longe demais entre si.',
    ['Shared Experience has been activated, but some members of your party are inactive.'] = 'XP dividido, mas alguém da party está parado.',
    ['Shared Experience has been activated, but you are alone in your party.'] = 'XP dividido, mas você está sozinho na party.',
    ['One minute of stamina has been refilled.'] = 'Voltou 1 minuto de stamina.',
    ['You are no longer refilling stamina, since you left a regeneration zone.'] = 'A stamina parou de encher: ela só enche em área protegida, como o templo.',
    ['You are no longer refilling stamina, because your stamina is already full.'] = 'A sua stamina está cheia.',
    ['You are poisoned.'] = 'Você está envenenado.',
    ['You are drowning.'] = 'Você está se afogando.',
    ['You are paralyzed.'] = 'Você está paralisado: anda bem mais devagar.',
    ['You are drunk.'] = 'Você está bêbado.',
    ['You are hexed.'] = 'Você está sob uma maldição.',
    ['You are rooted.'] = 'Você está preso no lugar.',
    ['You are feared.'] = 'Você está com medo e foge sozinho.',
    ['You are cursed.'] = 'Você está amaldiçoado.',
    ['You are freezing.'] = 'Você está congelando.',
    ['You are dazzled.'] = 'Você está ofuscado.',
    ['You are bleeding.'] = 'Você está sangrando.',
    ['You are in agony.'] = 'Você está em agonia.',
    ['You are dead.'] = 'Você morreu.',
    ['Target lost.'] = 'Alvo perdido.',
    ['Attack: target lost.'] = 'Alvo perdido.',
    ['New mail has arrived.'] = 'Chegou correio novo.',
    ['No lootable corpses nearby.'] = 'Nenhum corpo com loot por perto.',
    ['You could not loot any nearby corpses.'] = 'Nenhum corpo por perto que você possa saquear.',
    ['You looted none of the dropped items.'] = 'Você não pegou nenhum dos itens.',
    ['You looted all items.'] = 'Você pegou tudo.',
    ['The chest is currently empty. You did not take part in any battles in the last seven days or already claimed your reward.'] = 'O baú está vazio: sem batalhas nos últimos sete dias, ou o prêmio já foi pego.',
}

local SKILLS = {
    ['fist fighting'] = 'Luta com punhos', ['club fighting'] = 'Luta com clava', ['sword fighting'] = 'Luta com espada',
    ['axe fighting'] = 'Luta com machado', ['distance fighting'] = 'Luta à distância', ['shielding'] = 'Defesa',
    ['fishing'] = 'Pesca', ['magic level'] = 'magic level',
}

local function skill(name)
    return SKILLS[name] or name
end

local function skills(names)
    names = names:gsub(' and ', ', ')
    local list = {}
    for name in names:gmatch('[^,]+') do
        list[#list + 1] = skill(name:match('^%s*(.-)%s*$'))
    end
    local last = table.remove(list)
    return #list > 0 and table.concat(list, ', ') .. ' e ' .. last or last
end

-- what follows the count in the quick loot's sentence
local LOOT_REST = {
    [' and all dropped items'] = ' e todos os itens.',
    [', but you only looted some of the items'] = ' e parte dos itens.',
    [' but none of the dropped items'] = '. Os itens ficaram no corpo.',
    [' and some of the dropped items'] = ' e parte dos itens.',
    [' but none of the dropped gold'] = '. O gold ficou no corpo.',
}

-- the auto loot's price rule left the cheap items: said as such, or the player
-- thinks he missed something
local function ruleLeft()
    local loots = modules.game_quickloot
    local quick = loots and loots.QuickLoot
    return quick and quick.priceRuleActive and quick.priceRuleActive() and true or false
end

-- 10350 -> "10.350", as the windows write it
local function dotted(number)
    return (tostring(number):reverse():gsub('(%d%d%d)', '%1.'):reverse():gsub('^%.', ''))
end

local function loot(rest)
    if rest == ' but none of the dropped items' and ruleLeft() then
        local loots = modules.game_quickloot.QuickLoot
        local least = loots.priceMin and tonumber(loots.priceMin())
        return least and '. No corpo ficou o que vale menos de ' .. least .. ' gold.' or '. O que vale pouco ficou no corpo.'
    end
    local gold = rest:match('^, but you only looted (%d+) of the dropped gold$')
    return rest == '' and '.' or gold and ' e ' .. gold .. ' gold (sobrou no corpo).' or LOOT_REST[rest] or '.'
end

-- "A troll" -> "Troll"
local function bare(name)
    return (name:gsub('^[Aa]n? ', ''):gsub('^[Tt]he ', ''):gsub('^%l', string.upper))
end

-- the first that matches; each gives the sentence of its captures
local PATTERNS = {
    { '^Your (.+) ran out of charge%. Its bonuses come back when you recharge it%.$', function(name) return 'Acabou a carga: ' .. name .. '. Os bônus voltam quando você recarregar.' end },
    { '^Warning! The murder of (.+) was not justified%.(.*)$', function(who, rest)
        local out = { 'Morte injusta: você matou ' .. who .. '.' }
        local color, days = rest:match('You have a (%a+) skull for (%d+) days?%.')
        if color then
            out[#out + 1] = ('Caveira %s por %s. Se morrer, perde todos os itens.'):format(color == 'black' and 'preta' or 'vermelha', days == '1' and '1 dia' or days .. ' dias')
        end
        local left = rest:match('Red skull after (%d+) more%.')
        if left then
            out[#out + 1] = 'Com mais ' .. left .. ', você pega caveira vermelha.'
        end
        local minutes = rest:match('no logout for (%d+) minutes%.')
        if minutes then
            out[#out + 1] = 'Sem área protegida e sem sair do jogo por ' .. minutes .. ' minutos.'
        end
        return table.concat(out, '\n')
    end },
    { '^New rarity: (.+)!$', function(name) return 'Item raro! Agora é: ' .. name .. '.' end },
    { '^You advanced from Level (%d+) to Level (%d+)%.$', function(from, to) return 'Você subiu do level ' .. from .. ' para o ' .. to .. '.' end },
    { '^You were downgraded from Level (%d+) to Level (%d+)%.$', function(from, to) return 'Você caiu do level ' .. from .. ' para o ' .. to .. '.' end },
    { '^You advanced to magic level (%d+)%.$', function(level) return 'Magic level subiu para ' .. level .. '.' end },
    { '^You advanced to (.+) level (%d+)%.$', function(name, level) return skill(name) .. ' subiu para ' .. level .. '.' end },
    { '^(.+) also advanced to level (%d+)%.$', function(names, level) return 'Também subiu para ' .. level .. ': ' .. skills(names) .. '.' end },
    { "^You unlocked details for the creature '(.+)'$", function(who) return 'Bestiário: você liberou os detalhes de ' .. bare(who) .. '.' end },
    { "^Today's boosted boss: (.+)%.$", function(who) return 'Boss do dia: ' .. who .. '.' end },
    { "^Today's boosted creature: (.+)%.$", function(who) return 'Monstro do dia: ' .. who .. '.' end },
    { '^Welcome to Mythos%. Right%-click your character to change the outfit%.$', function() return 'Bem-vindo ao Mythos. Clique com o botão direito no seu personagem para trocar a roupa.' end },
    { "^You have adventurer's blessings for being level lower than (%d+)!$", function(level) return 'Até o level ' .. level .. ' você tem todas as blessings de graça.' end },
    { '^Your last visit in Mythos: (.+)%.$', function(when) return 'Sua última visita: ' .. when .. '.' end },
    -- (the sentence about a letter with the list went out on 2026-12-25; an older server still ends with it)
    { '^No room or capacity: (.+) went to the inbox of your depot%.$', function(name) return 'Sem espaço ou sem cap: ' .. name .. ' foi para o inbox do seu depot.' end },
    { '^You sold (%d+) items? from your bags for (%d+) (.-)%.', function(count, price, currency)
        return 'Vendido: ' .. count .. (count == '1' and ' item' or ' itens') .. ' por ' .. price .. ' ' .. (currency:find('gold') and 'gold' or currency) .. '.'
    end },
    { '^You sold (%d+) rarity items? %((.+)%) to Gersao for ([%d,%.]+) gold%. The gold went to your bank%.$', function(count, grades, price)
        return 'Você vendeu ' .. count .. (count == '1' and ' item raro (' or ' itens raros (') .. grades .. ') por ' .. price:gsub(',', '.') .. ' gold. O gold foi para o banco.'
    end },
    { '^You heal yourself for (%d+) hitpoints?%.$', function(n) return 'Você se curou: +' .. n .. ' de vida.' end },
    { '^(.+) healed %a+self for (%d+) hitpoints?%.$', function(who, n) return who .. ' recuperou ' .. n .. ' de vida.' end },
    { '^(.+) healed (.+) for (%d+) hitpoints?%.$', function(who, whom, n) return who .. ' curou ' .. whom .. ': +' .. n .. ' de vida.' end },
    { '^You were healed for (%d+) hitpoints?%.$', function(n) return 'Você recuperou ' .. n .. ' de vida.' end },
    { '^You were healed by (.+) for (%d+) hitpoints?%.$', function(who, n) return 'Você foi curado por ' .. who .. ': +' .. n .. ' de vida.' end },
    { '^You heal (.+) for (%d+) hitpoints?%.$', function(who, n) return 'Você curou ' .. who .. ': +' .. n .. ' de vida.' end },
    { '^(.+) loses (%d+) hitpoints? due to your (.*)attack%.', function(who, n, kind)
        return bare(who) .. ' perdeu ' .. n .. ' de vida' .. (kind:find('critical') and ' (crítico).' or '.')
    end },
    { '^You lose (%d+) (%a+) due to an attack by (.+)%.$', function(n, what, who)
        return 'Você perdeu ' .. n .. ' de ' .. (what == 'mana' and 'mana' or 'vida') .. ' para ' .. bare(who):lower() .. '.'
    end },
    { '^(.+) loses (%d+) hitpoints? due to an attack by (.+)%.$', function(who, n, by)
        return bare(who) .. ' perdeu ' .. n .. ' de vida para ' .. bare(by) .. '.'
    end },
    { '^You lose (%d+) hitpoints?%.$', function(n) return 'Você perdeu ' .. n .. ' de vida.' end },
    { '^You lose (%d+) mana%.$', function(n) return 'Você perdeu ' .. n .. ' de mana.' end },
    { '^Loot of (.+)$', function(rest)
        -- (the {id|name|...} marks of the items stay as they came)
        local name, items = rest:match('^(.-): (.*)$')
        if not name then
            return 'Loot de ' .. rest
        end
        name = name:gsub('^an? ', ''):gsub('^the ', '')
        -- (the names stay in English, the little words around them do not)
        items = items:gsub('gold coins?%f[%A]', 'gold'):gsub('^an? ', ''):gsub(', an? ', ', '):gsub('{(%d+)|an? ', '{%1|')
        return 'Loot de ' .. name .. ': ' .. (items == 'nothing.' and 'nada.' or items)
    end },
    { '^You gained (%d+) experience points?%.(.*)$', function(exp, rest)
        return 'Você ganhou ' .. dotted(exp) .. ' de XP.' .. rest:gsub('VIP bonus', 'bônus VIP'):gsub('animus mastery bonus', 'bônus de animus mastery')
    end },
    { '^You lost (%d+) experience points?%.$', function(exp) return 'Você perdeu ' .. exp .. ' de XP.' end },
    { '^(.+) gained (%d+) experience points?%.', function(who, exp) return who .. ' ganhou ' .. dotted(exp) .. ' de XP.' end },
    { '^Using one of (%d+) (.+)%.%.%.$', function(count, name) return 'Usando: ' .. name .. ' (você tinha ' .. count .. ').' end },
    { '^Using one of (.+)%.%.%.$', function(name) return 'Usando: ' .. name .. '.' end },
    { '^Using the last (.+)%.%.%.$', function(name) return 'Usando a última: ' .. name .. '.' end },
    { '^In protection zone%. Recharging (%d+) stamina every (%d+) minutes%.$', function(gain, every)
        return 'Área de descanso: +' .. gain .. ' min de stamina a cada ' .. every .. ' minutos.'
    end },
    { '^The cars left the game for now%. What you paid is back: (%d+) Mythos Coins and (%d+) Hunt Points%.$', function(coins, points)
        return string.format('Os carros saíram do jogo por enquanto. O que você pagou voltou: %s Mythos Coins e %s Hunt Points.', coins, points)
    end },
    { '^Bought (%d+)x (.+) and (%d+) shopping bags? for (%d+) gold coins?%.$', function(count, name, bags, gold)
        return 'Você comprou ' .. count .. ' ' .. name .. ' e ' .. bags .. ' shopping bag por ' .. gold .. ' gold.'
    end },
    { '^Bought (%d+)x (.+) for (%d+) gold[ coins]*%.$', function(count, name, gold)
        return 'Você comprou ' .. count .. ' ' .. name .. ' por ' .. gold .. ' gold.'
    end },
    { '^Sold (%d+)x (.+) for (%d+) gold[ coins]*%.$', function(count, name, gold)
        return 'Você vendeu ' .. count .. ' ' .. name .. ' por ' .. gold .. ' gold.'
    end },
    { '^(%d+) minutes? of stamina has been refilled%.$', function(count) return (tonumber(count) == 1 and 'Voltou ' or 'Voltaram ') .. count .. ' min de stamina.' end },
    { '^(%d+) of stamina has been refilled%.$', function(count) return (tonumber(count) == 1 and 'Voltou ' or 'Voltaram ') .. count .. ' min de stamina.' end },
    { '^No loot from (%d+) corpses%.$', function(corpses) return 'Nada em ' .. corpses .. ' corpos.' end },
    { '^You looted nothing from (%d+) corpses%.$', function(corpses) return 'Nada pego em ' .. corpses .. ' corpos.' end },
    { '^You looted (.+) from (%d+) corpses(.*)%.$', function(what, corpses, rest)
        return 'Você pegou ' .. what:gsub(' and ', ' e '):gsub('items', 'itens') .. ' de ' .. corpses .. ' corpos' .. (rest ~= '' and '; sobrou loot.' or '.')
    end },
    { '^You looted the complete (%d+) gold(.*)%.$', function(gold, rest) return 'Você pegou ' .. gold .. ' gold' .. loot(rest) end },
    { '^You looted (%d+) gold(.*)%.$', function(gold, rest) return 'Você pegou ' .. gold .. ' gold' .. loot(rest) end },
    { '^You looted (%d+) items?(.*)%.$', function(count, rest) return 'Você pegou ' .. count .. (count == '1' and ' item' or ' itens') .. loot(rest) end },
    { '^You looted all of the dropped items(.*)%.$', function(rest) return 'Você pegou todos os itens' .. loot(rest) end },
    { '^You looted all items(.*)%.$', function(rest) return 'Você pegou todos os itens' .. loot(rest) end },
    { '^You looted some of the dropped items(.*)%.$', function(rest) return 'Você pegou parte dos itens' .. loot(rest) end },
    { '^You only looted (%d+) of the dropped gold(.*)%.$', function(gold, rest) return 'Você pegou só ' .. gold .. ' gold' .. loot(rest) end },
    { '^You received (%d+) dust for the Exaltation Forge%. You now have (%d+) out of a maximum of (%d+) dusts?%.$', function(count, have, most)
        return '+' .. count .. ' dust da forja (' .. have .. ' de ' .. most .. ').'
    end },
    { '^(.+) has invited you to %a+ party %(Share range: (%d+)%-(%d+)%)%.(.*)$', function(who, from, to, rest)
        return who .. ' chamou você para a party (level ' .. from .. ' a ' .. to .. ').' .. (rest:find('Individual') and ' Loot individual.' or rest:find('Leader') and ' Loot do líder.' or '')
    end },
    { '^(.+) has been invited to join the party %(Share range: (%d+)%-(%d+)%)%.', function(who, from, to)
        return 'Convite enviado para ' .. who .. ' (level ' .. from .. ' a ' .. to .. ').'
    end },
    { "^You have joined (.+)'s? party%.", function(who) return 'Você entrou na party de ' .. who .. '.' end },
    { '^(.+) has joined the party%.$', function(who) return who .. ' entrou na party.' end },
    { '^(.+) has left the party%.$', function(who) return who .. ' saiu da party.' end },
    { '^(.+) is now the leader of the party%.$', function(who) return who .. ' agora lidera a party.' end },
    { '^You need to wait (%d+) seconds? .*$', function(seconds) return 'Espere ' .. seconds .. ' s.' end },
}

function ServerText.translate(text)
    local locales = modules.client_locales
    local locale = locales and locales.getCurrentLocale and locales.getCurrentLocale()
    if type(text) ~= 'string' or not locale or locale.name ~= 'pt' then
        return text
    end
    local exact = EXACT[text]
    if exact then
        return exact
    end
    for _, entry in ipairs(PATTERNS) do
        local a, b, c, d = text:match(entry[1])
        if a then
            return entry[2](a, b, c, d)
        end
    end
    return text
end
