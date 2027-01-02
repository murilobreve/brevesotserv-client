-- Decides what to use each tick. Cooldowns come from the server the same way
-- the action bar gets them (onSpellCooldown, onSpellGroupCooldown,
-- onMultiUseCooldown), so the bot waits exactly as long as the server wants
-- and never spams words that would only answer "You are exhausted".

HealEngine = {}

local TICK = 50
local POTION_FALLBACK = 1000
-- the server kicks after 15 idle minutes (kickIdlePlayerAfterMinutes), and a
-- turn resets that timer, the same as a player tapping ctrl+arrow
local ANTI_IDLE_EVERY = 5 * 60 * 1000
-- the server says "You are full." when the regeneration time and the food's
-- would reach 1200 s (data/scripts/actions/items/foods.lua)
local FULL = 1200
local FULL_MARGIN = 2 -- s: the time counted down here runs a little behind the server's
local MEAL_WAIT = 1500 -- ms: the most it waits for the server's answer to a meal
local MEAL_CHECK = 500 -- ms between looks into the backpacks while not eating
local FULL_PAUSE = 30 * 1000
local FULL_MESSAGE = 'You are full.'

local tickEvent
local running = false
-- why the bot may not run at all (setBlocked: 'war' on a war character of the
-- War Room, where everyone plays by hand), or nil
local blocked = nil
local getConfig, onAction, onAlert
local spellUntil, groupUntil, potionUntil = {}, {}, 0
-- spell id -> until when it is skipped as not learned (the server said so)
local unlearned = {}
-- spells the server has accepted this session (it sent their cooldown):
-- learned for sure, a "learn this spell first" is never about them
local confirmed = {}
local ATTACK_GROUP, SUPPORT_GROUP = 1, 3
local runeUntil = 0
local RUNE = { id = 'rune', group = { [ATTACK_GROUP] = 2000 } } -- a rune in the cast log
-- the bot's own last casts, newest first: { spell, time }
local castLog = {}
-- aimed spells (castAimed): when each may go again
local aimedUntil = {}
local aimedAgain = {} -- refused: the next one is the second try
-- the player's own attack key that waits for its turn (ownKey)
local key -- { send, spell or rune (its id), expires }
local keyHold = 0
-- the last rune his own key used, and until when the turn it took lasts
local handRune, handUntil = nil, 0
local UNLEARNED_RETRY = 2 * 60 * 1000 -- ms: then the spell is tried again
local NOT_LEARNED_WINDOW = 1500 -- ms: how old a cast the server's answer can be about
local lastTurn = 0
-- the regeneration time the server sent (s) and when; it counts down here
local regen, regenAt = 0, 0
local filling, ateAt, fullUntil, mealCheckAt = false, nil, 0, 0
local NOT_LEARNED = 'You need to learn this spell first.'
local EXHAUSTED = 'You are exhausted.'

local function now()
    return g_clock.millis()
end

-- The server starts a cooldown when it hears the words and the answer comes
-- a while later: waiting the whole of it from the answer on lost the ping in
-- every cast (170 ms of ping: a 1.67 s spell went off every 1.9 s). So the
-- next cast leaves the ping earlier, to arrive as the cooldown ends. The
-- ping is the lowest of the last PINGS, less a margin that grows when the
-- server refuses a cast for coming too soon and shrinks with the ones it takes.
local PINGS = 8
local LEAD_MAX = 400
local MARGIN_MIN, MARGIN_MAX, MARGIN_UP = 30, 200, 30
local RETRY = 60 -- ms after a refusal
local KEY_ANSWER = 400 -- ms over the ping: how late the refusal of a key of the player's can come
local KEY_OWN = 200 -- ms of its own cooldown a key of the player's may still wait for
local pings, pingAt, margin = {}, 0, MARGIN_MIN

local function samplePing(t)
    if t - pingAt < 1000 then
        return
    end
    pingAt = t
    local ping = g_game.getPing()
    if ping and ping >= 0 then
        table.insert(pings, 1, ping)
        pings[PINGS + 1] = nil
    end
end

local function lowestPing()
    local lowest
    for _, ping in ipairs(pings) do
        lowest = math.min(lowest or ping, ping)
    end
    return lowest or 0
end

local function lead()
    return math.max(0, math.min(lowestPing() - margin, LEAD_MAX))
end

-- when to act again after an answer that says `delay`
local function over(delay)
    return now() + math.max(0, delay - lead())
end

-- A part of the tick that fails (a creature that left the map between two
-- calls, a field a saved config does not have) must not take the rest with
-- it: each part runs on its own, so a fault in the caster never stops a heal
-- or a potion. The fault goes to the log once every ten seconds, not ten
-- times a second.
local ERROR_EVERY = 10 * 1000
local errorAt = {}

local function guarded(part, fn, ...)
    local ok, result = pcall(fn, ...)
    if ok then
        return result
    end
    local t = now()
    if t - (errorAt[part] or -ERROR_EVERY) >= ERROR_EVERY then
        errorAt[part] = t
        g_logger.error(string.format('[healbot] %s: %s', part, tostring(result)))
    end
    return nil
end

local function percent(value, max)
    if not max or max <= 0 then
        return 100
    end
    return value * 100 / max
end

local function hasState(player, state)
    return state and bit.band(player:getStates(), state) ~= 0
end

-- The utility spells the server took: spell id -> until when it lasts, and
-- for the ones of a set (a stance, a virtue) which one is on: { id, till,
-- hand } (`hand`: the player's own cast). A cast without an answer waits
-- longer each time (no ranged monster for Divine Dazzle, an avatar still in
-- its cooldown, a familiar already out).
local utilityUntil, utilityTries, utilitySet = {}, {}, {}
local UTILITY_RETRY, UTILITY_RETRY_MAX = 3000, 60 * 1000

local function utilityTaken(spellId, mine)
    local spell = HealData.spell(spellId)
    local utility = HealData.utility(spell)
    if not utility then
        return
    end
    utilityTries[spellId] = nil
    utilityUntil[spellId] = utility.lasts and over(utility.lasts) or 0
    if utility.set then
        local last = utilitySet[utility.set]
        if last and last.id ~= spellId then
            utilityUntil[last.id] = nil
        end
        utilitySet[utility.set] = { id = spellId, till = utilityUntil[spellId], hand = not mine }
    end
end

local function onSpellCooldown(spellId, delay)
    -- a cast, not the server making a cooldown that is running shorter
    local cast, mine = delay > 0 and (spellUntil[spellId] or 0) <= now(), false
    spellUntil[spellId] = over(delay)
    confirmed[spellId] = true
    unlearned[spellId] = nil
    -- (it was taken: a refusal that comes later is another cast's. Counted as
    -- this one's, it took the spell's cooldown off here, and the caster asked
    -- for the same spell over and over, none of the others)
    for _, entry in ipairs(castLog) do
        if entry.spell.id == spellId and not entry.answered then
            entry.answered = true
            margin = math.max(MARGIN_MIN, margin - 1)
            mine = not entry.hand and not entry.key
        end
    end
    if cast or mine then
        utilityTaken(spellId, mine)
    end
end

-- the server answers in the order the casts were sent: the oldest one still
-- without an answer (of that group, when one is given)
local function unanswered(t, groupId)
    for i = #castLog, 1, -1 do
        local entry = castLog[i]
        if not entry.answered and t - entry.time <= NOT_LEARNED_WINDOW
            and (not groupId or entry.spell.group[groupId]) then
            return entry
        end
    end
end

local function onSpellGroupCooldown(groupId, delay)
    groupUntil[groupId] = over(delay)
    -- the rune's own wait is a guess, the server's word is this one
    if groupId == ATTACK_GROUP then
        runeUntil = 0
    end
    local entry = unanswered(now(), groupId)
    if entry then
        entry.answered = true
        margin = math.max(MARGIN_MIN, margin - 1)
        if entry.key and entry.key.rune then
            handRune, handUntil = entry.key.rune, groupUntil[groupId]
        end
    end
end

-- how long (ms) the own cooldown of what the player pressed still lasts. Not
-- the attack turn: that one may be the caster's doing, this one never is
local function ownWait(pressed, t)
    local ready = pressed.rune and pressed.rune == handRune and handUntil or 0
    if pressed.spell then
        ready = spellUntil[pressed.spell.id] or 0
        for group in pairs(pressed.spell.group) do
            if group ~= ATTACK_GROUP then
                ready = math.max(ready, groupUntil[group] or 0)
            end
        end
    end
    return ready - t
end

-- "You are exhausted." for a cast of the bot's that nothing has answered
-- yet: it came too soon. It goes again at once, not after a whole cooldown
local function onExhausted(t)
    local entry = unanswered(t)
    if not entry then
        return
    end
    entry.answered = true
    -- (the player's own, pressed in its cooldown: nothing the bot did wrong)
    if entry.hand then
        return
    end
    -- (an answer that took longer is about something else he did since; a
    -- second press of a key that had already gone out does not go again)
    if entry.key and not key and t < entry.key.expires and t - entry.time <= lowestPing() + KEY_ANSWER
        and ownWait(entry.key, t) <= KEY_OWN then
        key = entry.key
    end
    -- an aimed spell did not start: again in a moment, once, not after the
    -- whole of its cooldown; its second step is not said (castAimed)
    if entry.aimed then
        entry.refused = true
        if not entry.again then
            aimedUntil[entry.spell.id] = t + RETRY
            aimedAgain[entry.spell.id] = true
        end
    end
    margin = math.min(MARGIN_MAX, margin + MARGIN_UP)
    spellUntil[entry.spell.id] = t + RETRY
    for group in pairs(entry.spell.group) do
        groupUntil[group] = t + RETRY
    end
    runeUntil = 0
end

-- the client has no list of learned spells, so stop trying a spell the
-- server refused instead of repeating the same error every second. The
-- answer does not say which spell it is about: a spell the player cast by
-- hand (a monk's Spiritual Outburst not learned yet) got the same answer
-- right after the bot healed, and the heal was skipped until its rule was
-- changed. Now only a bot cast of the last moments that the server has not
-- accepted yet can be the one, and only for a while.
local function onTextMessage(_, text)
    local t = now()
    if text == FULL_MESSAGE and ateAt and t - ateAt < MEAL_WAIT then
        filling, ateAt, fullUntil = false, nil, t + FULL_PAUSE
        return
    end
    if text == EXHAUSTED then
        return onExhausted(t)
    end
    if text ~= NOT_LEARNED then
        return
    end
    for _, entry in ipairs(castLog) do
        if t - entry.time > NOT_LEARNED_WINDOW then
            break
        end
        if entry.spell ~= RUNE and not confirmed[entry.spell.id] then
            unlearned[entry.spell.id] = t + UNLEARNED_RETRY
            if onAction then
                onAction(tr('You have not learned %s.', entry.spell.words))
            end
            castLog = {}
            return
        end
    end
end

-- the server sends it again after every meal (the food leaves the backpack)
local function onRegenerationChange(_, seconds)
    regen, regenAt = seconds, now()
    ateAt = nil
end

local function onMultiUseCooldown(delay)
    potionUntil = over(delay or POTION_FALLBACK)
end

local function spellReady(player, spell, t)
    if not spell or (unlearned[spell.id] or 0) > t or player:getLevel() < spell.level or player:getMana() < spell.mana then
        return false
    end
    if (spellUntil[spell.id] or 0) > t then
        return false
    end
    for group in pairs(spell.group) do
        if (groupUntil[group] or 0) > t then
            return false
        end
    end
    return true
end

local function cast(spell, t, target)
    local words = target and string.format('%s "%s"', spell.words, target) or spell.words
    g_game.talk(words)
    -- until the server answers with the real cooldown
    spellUntil[spell.id] = t + (spell.exhaustion or 1000)
    for group, delay in pairs(spell.group) do
        groupUntil[group] = math.max(groupUntil[group] or 0, t + delay)
    end
    table.insert(castLog, 1, { spell = spell, time = t })
    castLog[6] = nil
    if onAction then
        onAction(tr('Used %s', words))
    end
end

local function itemCount(player, id)
    -- the server's list for the action bar, else the equipment and the open
    -- backpacks (LocalPlayer::getInventoryCount looks there itself: the Lua
    -- getItemsCount fallback walked them all again for every food missing,
    -- about 140 times every half second)
    return player:getInventoryCount(id, 0)
end

local function potionReady(player, potion, t)
    return potion and potionUntil <= t and player:getLevel() >= (potion.level or 0) and itemCount(player, potion.id) > 0
end

local function drink(player, potion, t)
    if modules.game_healbot and modules.game_healbot.usingMessage then
        modules.game_healbot.usingMessage(potion.id)
    end
    g_game.useInventoryItemWith(potion.id, player)
    potionUntil = t + POTION_FALLBACK
    if onAction then
        onAction(tr('Used %s', potion.name))
    end
    return true
end

local function isPartyMember(creature)
    local shield = creature:getShield()
    return shield >= ShieldBlue and shield <= ShieldYellowNoSharedExp
end

-- the whole party, anyone, or the one character the rule names
local function isTarget(rule, creature)
    local target = rule.target or HealData.FRIEND_PARTY
    if target == HealData.FRIEND_ANYONE then
        return true
    elseif target == HealData.FRIEND_PARTY then
        return isPartyMember(creature)
    end
    return creature:getName():lower() == target:lower()
end

local function woundedFriend(player, rule)
    local pos = player:getPosition()
    if not pos then
        return nil
    end
    local best
    for _, creature in ipairs(g_map.getSpectators(pos, false) or {}) do
        local cpos = creature:isPlayer() and not creature:isLocalPlayer() and creature:getPosition()
        if cpos then
            local hp = creature:getHealthPercent()
            if math.abs(cpos.x - pos.x) <= 7 and math.abs(cpos.y - pos.y) <= 5 and hp > 0 and hp < rule.below
                and isTarget(rule, creature) and (not best or hp < best:getHealthPercent()) then
                best = creature
            end
        end
    end
    return best
end

-- ---------------------------------------------------------------------------
-- the caster: attack spells and runes on the monster being attacked
-- ---------------------------------------------------------------------------

local RUNE_WAIT = 2000 -- a rune shares the attack spells' 2 s
local AROUND_SELF, AROUND_TARGET, RUNE_RANGE = 3, 2, 7

local function isWildMonster(creature)
    if not creature or not creature:isMonster() or creature:getHealthPercent() <= 0 then
        return false
    end
    -- never a summon: the player's own or another player's (the vocation
    -- familiars too; the name covers a server that sends them as monsters)
    local kind = creature.getType and creature:getType()
    if kind == CreatureTypeSummonOwn or kind == CreatureTypeSummonOther then
        return false
    end
    if creature.getMasterId and (creature:getMasterId() or 0) ~= 0 then
        return false
    end
    return not creature:getName():lower():find("familiar", 1, true)
end

local function monstersAround(centre, radius)
    local count = 0
    for _, creature in ipairs(g_map.getSpectatorsInRange(centre, false, radius, radius) or {}) do
        if isWildMonster(creature) then
            count = count + 1
        end
    end
    return count
end

-- the monsters inside the area of a spell cast on the character (HealData.around)
local function monstersInArea(centre, area)
    local count, reach = 0, math.max(#area - 1, area[1])
    for _, creature in ipairs(g_map.getSpectatorsInRange(centre, false, reach, reach) or {}) do
        local pos = isWildMonster(creature) and creature:getPosition()
        if pos then
            local aside, ahead = math.abs(pos.x - centre.x), math.abs(pos.y - centre.y)
            if aside <= (area[ahead + 1] or -1) and not (area.hole and math.max(aside, ahead) <= area.hole) then
                count = count + 1
            end
        end
    end
    return count
end

-- another player in sight who is not of the party: an area spell could hit
-- him. The caster and the auto attack both ask, ten times a second: the
-- screen is looked at once every STRANGER_EVERY
local STRANGER_EVERY = 200
local strangerAt, strangerSeen = -STRANGER_EVERY, false

local function strangerInSight(player)
    local t = now()
    if t - strangerAt < STRANGER_EVERY then
        return strangerSeen
    end
    strangerAt, strangerSeen = t, false
    local pos = player:getPosition()
    for _, creature in ipairs(pos and g_map.getSpectators(pos, false) or {}) do
        if creature:isPlayer() and not creature:isLocalPlayer() and not isPartyMember(creature) then
            strangerSeen = true
            break
        end
    end
    return strangerSeen
end

-- it stops for a stranger and nothing on the screen said so: a player took
-- it for a broken bot. Said where the potion that ran out is (the status line is
-- taken by "Using one of..." every second), once in WAIT_TOLD_EVERY
local WAIT_TOLD_EVERY = 5 * 60 * 1000
local waitToldAt = -WAIT_TOLD_EVERY

local function waitsForStranger(player, caster, t)
    if not caster.noPlayers or not strangerInSight(player) then
        return false
    end
    if onAlert and t - waitToldAt >= WAIT_TOLD_EVERY and monstersAround(player:getPosition(), 7) > 0 then
        waitToldAt = t
        onAlert(tr('Auto cast waiting: player on screen'))
    end
    return true
end

local function distance(a, b)
    return math.max(math.abs(a.x - b.x), math.abs(a.y - b.y))
end

-- the monsters a rule waits for: `count` or more, and no more than `most`
-- (none: no end), for the strong spells of a single target
local function countFits(rule, count)
    return count >= (tonumber(rule.count) or 1) and count <= (tonumber(rule.most) or math.huge)
end

local function castRunes(player, preset, target, here, there, t)
    if runeUntil > t or (groupUntil[ATTACK_GROUP] or 0) > t or distance(here, there) > RUNE_RANGE then
        return false
    end
    local around
    local targetHp = target:getHealthPercent()
    for _, rule in ipairs(preset.runes) do
        local rune = rule.on and HealData.rune(rule.item)
        if rune and targetHp >= (tonumber(rule.hp) or 0) and player:getLevel() >= rune.level
            and itemCount(player, rune.id) > 0 then
            around = around or monstersAround(there, AROUND_TARGET)
            if countFits(rule, around) then
                g_game.useInventoryItemWith(rune.id, target)
                runeUntil = t + RUNE_WAIT
                groupUntil[ATTACK_GROUP] = math.max(groupUntil[ATTACK_GROUP] or 0, t + RUNE_WAIT)
                table.insert(castLog, 1, { spell = RUNE, time = t })
                castLog[6] = nil
                if onAction then
                    onAction(tr('Used %s', rune.name))
                end
                return true
            end
        end
    end
    return false
end

-- an aimed spell of the Ascensão, at the target: said through
-- game_skillshot, which tells the server where it goes; a two-step spell
-- is said again when its moment comes
local AIMED_MARGIN = 500

local function castAimed(spell, aim, target, here, there, t)
    local skillshot = modules.game_skillshot
    if not skillshot or not skillshot.castAt or not skillshot.castAt(spell.words, there) then
        return false
    end
    spellUntil[spell.id] = t + (spell.exhaustion or 1000)
    -- a little over the spell's cooldown: said the instant it ends here, the
    -- server (which heard the last cast a moment later) still refused it,
    -- and the second cast then started the spell instead of finishing it
    aimedUntil[spell.id] = t + (aim.cooldown or spell.exhaustion or 1000) + AIMED_MARGIN
    for group, delay in pairs(spell.group) do
        groupUntil[group] = math.max(groupUntil[group] or 0, t + delay)
    end
    local entry = { spell = spell, time = t, aimed = true, again = aimedAgain[spell.id] }
    aimedAgain[spell.id] = nil
    table.insert(castLog, 1, entry)
    castLog[6] = nil
    if onAction then
        onAction(tr('Used %s', spell.words))
    end
    if aim.recast then
        local targetId = target:getId()
        scheduleEvent(function()
            if not g_game.isOnline() or not running or blocked or entry.refused then
                return
            end
            local again = g_map.getCreatureById(targetId)
            local pos = again and again:getPosition()
            skillshot.castAt(spell.words, pos and pos.z == there.z and pos or there)
        end, aim.recast(distance(here, there)))
    end
    return true
end

-- ---------------------------------------------------------------------------
-- the player's own keys (caster.keysFirst)
-- ---------------------------------------------------------------------------

-- The caster uses the attack turn the moment it is back, so a spell pressed
-- by hand (Executioner's Throw) was nearly always refused. Now an attack
-- spell or rune that is ready, pressed while the turn is taken, waits here,
-- the caster attacks with nothing meanwhile, and it goes out in the first
-- tick that can take it. Heals, potions and support never wait for it, and
-- neither does what is still in its own cooldown (ownWait).
local KEY_LONGEST = 2500 -- ms: a longer turn is not the caster's doing
local KEY_EXPIRES = 3000
local KEY_HOLD = 500 -- ms the caster leaves for the server to answer the key

-- sent now, and in the cast log as the bot's own are: it leaves the ping
-- early too, so a refusal for coming too soon gives it back (onExhausted)
local function giveKey(pressed, t)
    key, keyHold = nil, t + KEY_HOLD
    table.insert(castLog, 1, { spell = pressed.spell or RUNE, time = t, key = pressed })
    castLog[6] = nil
    pressed.send()
end

local function keyWait(spell, t)
    local ready = groupUntil[ATTACK_GROUP] or 0
    if spell then
        ready = math.max(ready, spellUntil[spell.id] or 0)
        for group in pairs(spell.group) do
            ready = math.max(ready, groupUntil[group] or 0)
        end
    else
        ready = math.max(ready, runeUntil)
    end
    return ready - t
end

local function sendKey(player, t)
    if not key then
        return
    end
    if t > key.expires then
        key = nil
    elseif keyWait(key.spell, t) <= 0 then
        giveKey(key, t)
    end
end

-- For each way the character can face: how far ahead and how far to the
-- side a tile `dx, dy` away from it lies.
local FACINGS = {
    { dir = Directions.North, ahead = function(dx, dy) return -dy, dx end },
    { dir = Directions.East, ahead = function(dx, dy) return dx, dy end },
    { dir = Directions.South, ahead = function(dx, dy) return dy, dx end },
    { dir = Directions.West, ahead = function(dx, dy) return -dx, dy end },
}
local WAVE_SIGHT = 8 -- the longest beam

local function inWave(shape, ahead, side)
    side = math.abs(side)
    if ahead == 0 then
        return side >= 1 and side <= (shape.beside or 0)
    end
    local half = shape.rows[ahead]
    return half ~= nil and side <= half
end

-- The way to face for a wave to hit the target, and how many monsters it
-- hits then; nil when the target is out of it whichever way (in a diagonal,
-- too far). Of two ways that hit the target, the one with more monsters;
-- the same number, the way the character already faces.
local function waveFacing(shape, player, target, here, there)
    local facing = player:getDirection()
    local monsters, best, bestCount
    for _, way in ipairs(FACINGS) do
        if inWave(shape, way.ahead(there.x - here.x, there.y - here.y)) then
            monsters = monsters or g_map.getSpectatorsInRange(here, false, WAVE_SIGHT, WAVE_SIGHT) or {}
            local count = 0
            for _, creature in ipairs(monsters) do
                local pos = isWildMonster(creature) and creature:getPosition()
                if pos and inWave(shape, way.ahead(pos.x - here.x, pos.y - here.y)) then
                    count = count + 1
                end
            end
            if not best or count > bestCount or (count == bestCount and way.dir == facing) then
                best, bestCount = way.dir, count
            end
        end
    end
    return best, bestCount or 0
end

local function castSpells(player, preset, target, here, there, mp, t)
    local aroundSelf, aroundTarget
    local targetHp = target:getHealthPercent()
    for _, rule in ipairs(preset.spells) do
        local spell = rule.on and HealData.spell(rule.spell)
        -- `hp`: not on a monster that is almost dead (a long cooldown or a
        -- costly spell kept for the next one)
        if spell and mp >= (tonumber(rule.below) or 0) and targetHp >= (tonumber(rule.hp) or 0)
            and spellReady(player, spell, t) then
            local aim = HealData.aimed(spell)
            local wave = not aim and HealData.directional(spell)
            if aim then
                aroundTarget = aroundTarget or monstersAround(there, AROUND_TARGET)
                if countFits(rule, aroundTarget) and distance(here, there) <= (spell.range or 1)
                    and (aimedUntil[spell.id] or 0) <= t
                    and castAimed(spell, aim, target, here, there, t) then
                    return true
                end
            elseif wave then
                -- a wave, a beam, a sweep: turned to the target first
                local dir, count = waveFacing(wave, player, target, here, there)
                if dir and countFits(rule, count) then
                    if player:getDirection() ~= dir then
                        g_game.turn(dir)
                    end
                    cast(spell, t)
                    return true
                end
            else
                local area = HealData.around(spell)
                local ranged = not area and (spell.range or -1) > 0
                local count
                if area then
                    count = monstersInArea(here, area)
                elseif ranged then
                    aroundTarget = aroundTarget or monstersAround(there, AROUND_TARGET)
                    count = aroundTarget
                else
                    aroundSelf = aroundSelf or monstersAround(here, AROUND_SELF)
                    count = aroundSelf
                end
                if countFits(rule, count) and (not ranged or distance(here, there) <= spell.range) then
                    cast(spell, t)
                    return true
                end
            end
        end
    end
    return false
end

local SPELLS_IN_ROW = 3 -- with the spells first, a rune that is ready goes after these many
local TURN_FORGOTTEN = 6000 -- ms: another fight, the turns begin again
local turnAt, runeLast, spellRow = 0, false, 0 -- the last attack: when, a rune or not, spells since

-- The first rule that fits, from the top: enough mana, enough monsters (around
-- the character for a spell cast on itself, around the target for a spell
-- with a range and for a rune, inside the wave for one cast the way the
-- character faces) and its cooldown over. Only with a monster
-- being attacked; with another player in sight it waits, if asked to, and
-- with the character's health under `safeHp` too (the mana is the heals').
local function pickAttack(player, cfg, hp, mp, t)
    local caster = cfg.caster
    if not caster or not caster.on or key or keyHold > t or (groupUntil[ATTACK_GROUP] or 0) > t then
        return false
    end
    if caster.safeOn and hp < (tonumber(caster.safeHp) or 0) then
        return false
    end
    local target = g_game.getAttackingCreature()
    if not isWildMonster(target) then
        return false
    end
    local here, there = player:getPosition(), target:getPosition()
    if not here or not there or here.z ~= there.z then
        return false
    end
    if waitsForStranger(player, caster, t) then
        return false
    end
    -- the preset in use: its spells and its runes
    local preset = caster.presets and (caster.presets[tonumber(caster.current) or 1] or caster.presets[1])
    if not preset then
        return false
    end
    -- A rune is ready again as soon as the attack turn is (2 s both): asked
    -- first every time it took them all, and with enough spells it never went.
    -- So the player picks (caster.order): 'runes', a rune every time one fits;
    -- 'turns', a rune, a spell, a rune; 'spells', a rune only after
    -- SPELLS_IN_ROW of them. Whatever goes first, the other fills its place
    if t - turnAt > TURN_FORGOTTEN then
        runeLast, spellRow = false, 0
    end
    local runeTurn = spellRow >= SPELLS_IN_ROW
    if caster.order == 'runes' then
        runeTurn = true
    elseif caster.order == 'turns' then
        runeTurn = not runeLast
    end
    local rune = runeTurn and castRunes(player, preset, target, here, there, t)
    local spell = not rune and castSpells(player, preset, target, here, there, mp, t)
    rune = rune or not spell and not runeTurn and castRunes(player, preset, target, here, there, t)
    if rune or spell then
        turnAt, runeLast, spellRow = t, rune, rune and 0 or spellRow + 1
    end
    return rune or spell
end

-- the caster's auto attack (caster.autoAttack): with no monster being
-- attacked, a wild one on screen that can be reached and seen: the nearest
-- (caster.pick 'near'), the one with the least health ('weak': it dies
-- first) or the one with the most ('strong'); never in a protection zone,
-- never with a stranger on screen if the caster waits for them.
-- A monster it took itself is let go when it has been out of reach for
-- LOST_AFTER and another one is within reach (a player: "fica focando no
-- monstro que ja saiu do alcance"); one the player chose is never changed
local AUTO_ATTACK_EVERY = 400
local LOST_AFTER = 1200
local RANGED_REACH = 4 -- the client does not know the weapon's range
local MELEE = { [4] = true, [9] = true } -- knight and monk (HealData.vocation)

-- a monster can be walked up to: a path to one of the tiles around it (the
-- path finder never takes the monster's own tile as a goal)
local function reachable(here, there)
    for dx = -1, 1 do
        for dy = -1, 1 do
            if dx ~= 0 or dy ~= 0 then
                local goal = { x = there.x + dx, y = there.y + dy, z = there.z }
                if goal.x == here.x and goal.y == here.y then
                    return true
                end
                local _, result = g_map.findPath(here, goal, 60, 0)
                if result == PathFindResults.Ok then
                    return true
                end
            end
        end
    end
    return false
end
local autoAttackAt = 0
local autoTarget, lostSince -- the id it took, and since when that is out of reach

-- the monster died or left: the next one is looked for in the very next
-- tick. Let go right after it was taken, and alive, it was the server's
-- answer to the last one: then the usual pause, or the next would go too
local JUST_TAKEN = 700
local takenAt = 0

local function onAttackingCreatureChange(creature, old)
    if not creature and old and (now() - takenAt > JUST_TAKEN or old:getHealthPercent() <= 0) then
        autoAttackAt = 0
    end
end

local function autoAttack(player, cfg, t)
    local caster = cfg.caster
    if not caster or not caster.on or not caster.autoAttack or t < autoAttackAt then
        return
    end
    autoAttackAt = t + AUTO_ATTACK_EVERY
    local current = g_game.getAttackingCreature()
    if not isWildMonster(current) then
        current = nil
    end
    if (current and current:getId() ~= autoTarget) or hasState(player, PlayerStates.Pz) then
        lostSince = nil
        return
    end
    if waitsForStranger(player, caster, t) then
        return
    end
    local here = player:getPosition()
    if not here then
        return
    end
    local reach = MELEE[HealData.vocation(player)] and 1 or RANGED_REACH
    local function withinReach(there)
        return there and there.z == here.z and distance(here, there) <= reach and g_map.isSightClear(here, there)
    end
    if current then
        if withinReach(current:getPosition()) then
            lostSince = nil
            return
        end
        lostSince = lostSince or t
        if t - lostSince < LOST_AFTER then
            return
        end
    end
    local found = {}
    for _, creature in ipairs(g_map.getSpectators(here, false) or {}) do
        local there = isWildMonster(creature) and creature:getPosition()
        -- in the place of one that got away, only one that can be hit now
        if there and there.z == here.z and (not current or (creature:getId() ~= autoTarget and withinReach(there))) then
            found[#found + 1] = {
                creature = creature,
                pos = there,
                distance = distance(here, there),
                health = creature:getHealthPercent(),
                id = creature:getId(),
            }
        end
    end
    -- the best first; of two as good, the nearer (and always the same one:
    -- the id settles what is left)
    local pick = caster.pick
    table.sort(found, function(a, b)
        if pick == 'weak' and a.health ~= b.health then
            return a.health < b.health
        elseif pick == 'strong' and a.health ~= b.health then
            return a.health > b.health
        end
        if a.distance ~= b.distance then
            return a.distance < b.distance
        end
        return a.id < b.id
    end)
    -- the first that can be seen and walked up to: the path is only looked
    -- for until one is found
    for _, entry in ipairs(found) do
        if g_map.isSightClear(here, entry.pos) and (entry.distance <= 1 or reachable(here, entry.pos)) then
            autoTarget, lostSince, takenAt = entry.id, nil, t
            g_game.attack(entry.creature)
            return
        end
    end
end

local function partyOnScreen(here)
    for _, creature in ipairs(g_map.getSpectators(here, false) or {}) do
        if creature:isPlayer() and not creature:isLocalPlayer() and isPartyMember(creature) then
            return true
        end
    end
    return false
end

-- the place in the list of the rule that is on with this spell
local function utilityRule(rules, spellId)
    for index, rule in ipairs(rules) do
        if rule.on and rule.spell == spellId then
            return index
        end
    end
end

-- Of a stance or a virtue only one is on: the rule on top may take the place
-- of one further down, never the other way around, and what the player cast
-- by hand stays until it ends.
local function setIsTaken(rules, index, spell, utility, t)
    local on = utility.set and utilitySet[utility.set]
    if not on or on.till <= t or on.id == spell.id then
        return false
    end
    return on.hand or (utilityRule(rules, on.id) or 0) < index
end

-- The caster's utility (HealData.utility): the first rule that fits, from the
-- top: enough mana (`below`), the character's own health at `hp` or less
-- (100: always), `count` monsters near, and the last one of it over. They are
-- of the support turn, so no attack is lost for them. Never in a protection
-- zone (pickSpell).
local function pickUtility(player, cfg, hp, mp, t)
    local caster = cfg.caster
    if not caster or not caster.on or (groupUntil[SUPPORT_GROUP] or 0) > t then
        return false
    end
    local preset = caster.presets and (caster.presets[tonumber(caster.current) or 1] or caster.presets[1])
    local here = player:getPosition()
    if not preset or not preset.utility or not here then
        return false
    end
    local target = g_game.getAttackingCreature()
    local there = isWildMonster(target) and target:getPosition()
    local fighting = there and there.z == here.z and distance(here, there) <= RUNE_RANGE
    for index, rule in ipairs(preset.utility) do
        local spell = rule.on and HealData.spell(rule.spell)
        local utility = HealData.utility(spell)
        if utility and (utility.always or fighting) and mp >= (tonumber(rule.below) or 0)
            and hp <= (tonumber(rule.hp) or 100) and (utilityUntil[spell.id] or 0) <= t
            and spellReady(player, spell, t) and not setIsTaken(preset.utility, index, spell, utility, t)
            and (not utility.party or partyOnScreen(here)) then
            local need = tonumber(rule.count) or 1
            local centre = utility.target and there or here
            if need <= 0 or monstersAround(centre, utility.target and AROUND_TARGET or utility.near or RUNE_RANGE) >= need then
                cast(spell, t)
                local tries = (utilityTries[spell.id] or 0) + 1
                utilityTries[spell.id] = tries
                utilityUntil[spell.id] = t + math.min(UTILITY_RETRY_MAX, UTILITY_RETRY * 2 ^ (tries - 1))
                return true
            end
        end
    end
    return false
end

-- in a protection zone the haste goes only while the character walks: a
-- temple full of people standing still would cast it all day
local WALKED = 1500
local walkedAt, walkedFrom = -WALKED, nil

local function noteWalk(player, t)
    local pos = player:getPosition()
    if pos and (not walkedFrom or pos.x ~= walkedFrom.x or pos.y ~= walkedFrom.y or pos.z ~= walkedFrom.z) then
        if walkedFrom then
            walkedAt = t
        end
        walkedFrom = pos
    end
end

-- one spell per tick: own health first, then friends, then support
local function pickSpell(player, cfg, hp, mp, t)
    for _, rule in ipairs(cfg.spells) do
        local spell = rule.on and HealData.spell(rule.spell)
        if spell and (rule.stat == 'mp' and mp or hp) < rule.below and spellReady(player, spell, t) then
            return cast(spell, t)
        end
    end

    for _, rule in ipairs(cfg.friends) do
        local spell = rule.on and HealData.spell(rule.spell)
        if spell and spellReady(player, spell, t) then
            local friend = woundedFriend(player, rule)
            if friend then
                return cast(spell, t, friend:getName())
            end
        end
    end

    local support = cfg.support
    if support.cures then
        for _, cure in ipairs(HealData.curesFor(HealData.vocation(player))) do
            if hasState(player, cure.state) and spellReady(player, cure.spell, t) then
                return cast(cure.spell, t)
            end
        end
    end

    local train = support.train
    local trainSpell = train.on and HealData.spell(train.spell)
    local function training()
        if trainSpell and mp >= train.below and spellReady(player, trainSpell, t) then
            return cast(trainSpell, t)
        end
    end

    local inPz = hasState(player, PlayerStates.Pz)
    local haste = support.haste.on and HealData.spell(support.haste.spell)
    if haste and (not inPz or support.haste.pz and t - walkedAt < WALKED)
        and (not hasState(player, PlayerStates.Haste) or hasState(player, PlayerStates.Paralyze))
        and spellReady(player, haste, t) then
        return cast(haste, t)
    end

    -- training (utana vid in the temple) goes on in a protection zone too
    if inPz then
        return training()
    end

    -- the magic shield at `below` percent of health or less (100: always),
    -- and exana vita once the health is back over the other rule's
    local shield = support.shield.on and HealData.spell(support.shield.spell)
    local shielded = hasState(player, PlayerStates.ManaShield) or hasState(player, PlayerStates.NewManaShield)
    local shieldAt = tonumber(support.shield.below) or 100
    if shield and not shielded and hp <= shieldAt and spellReady(player, shield, t) then
        return cast(shield, t)
    end
    local unshield = support.unshield
    if unshield and unshield.on and shielded then
        local offAt = tonumber(unshield.below) or 90
        -- never where the shield rule would put it right back
        if hp >= offAt and (not shield or offAt > shieldAt) then
            local off = HealData.unshieldSpell(HealData.vocation(player))
            if off and spellReady(player, off, t) then
                return cast(off, t)
            end
        end
    end

    -- the caster, once nobody needs healing or a support spell: its utility
    -- first (the stance is on for the attack that follows)
    if guarded('utility', pickUtility, player, cfg, hp, mp, t) then
        return
    end
    if guarded('caster', pickAttack, player, cfg, hp, mp, t) then
        return
    end

    -- last: only mana nobody else needs goes to training
    return training()
end

-- A rule whose potion is over does nothing, and nothing said so: the player
-- found out dead. Now the first time a rule wants its potion and there is
-- none left, the screen says it (and again every POTION_ALERT_EVERY while it
-- goes on). Off in the Potions page.
local POTION_ALERT_EVERY = 30 * 1000
local potionAlertAt = {}

local function pickPotion(player, cfg, hp, mp, t)
    for _, rule in ipairs(cfg.potions) do
        local potion = rule.on and HealData.potion(rule.item)
        if potion and (rule.stat == 'mp' and mp or hp) < rule.below then
            if potionReady(player, potion, t) then
                return drink(player, potion, t)
            end
            if cfg.support.potionAlert and onAlert and itemCount(player, potion.id) <= 0
                and t - (potionAlertAt[potion.id] or -POTION_ALERT_EVERY) >= POTION_ALERT_EVERY then
                potionAlertAt[potion.id] = t
                onAlert(tr('Heal Bot: you have no %s left!', potion.name))
            end
        end
    end
end

-- the biggest food in the backpacks worth less than `room` seconds
local function pickFood(player, room)
    local best
    for id, food in pairs(HealData.foods) do
        if food[1] < room and (not best or food[1] > best.seconds) and itemCount(player, id) > 0 then
            best = { id = id, seconds = food[1], name = food[2] }
        end
    end
    return best
end

-- eats as soon as its biggest food fits, then whatever still fits until
-- full: one meal at a time, each after the server answered the last
local function feed(player, t)
    if ateAt and t - ateAt < MEAL_WAIT or fullUntil > t or mealCheckAt > t then
        return
    end
    ateAt = nil
    mealCheckAt = filling and 0 or t + MEAL_CHECK
    local room = FULL - FULL_MARGIN - math.max(0, regen - (t - regenAt) / 1000)
    local food = pickFood(player, room)
    if not food then
        filling = false
        return
    end
    if not filling then
        if pickFood(player, FULL).seconds > food.seconds then
            return
        end
        filling = true
    end
    g_game.useInventoryItem(food.id)
    ateAt, mealCheckAt = t, 0
    if onAction then
        onAction(tr('Used %s', food.name))
    end
end

local function antiIdle(player, t)
    if t - lastTurn < ANTI_IDLE_EVERY or player:isWalking() then
        return
    end
    lastTurn = t
    local facing = player:getDirection()
    g_game.turn((facing + 1) % 4)
    scheduleEvent(function()
        if g_game.isOnline() then
            g_game.turn(facing)
        end
    end, 400)
end

local function tick()
    if not g_game.isOnline() then
        return
    end
    local cfg = getConfig()
    local player = g_game.getLocalPlayer()
    if not cfg or not player or player:getHealth() <= 0 then
        return
    end
    -- blocked, nothing at all runs: the anti idle is automation too, and a
    -- war character left standing is kicked like anyone else
    if blocked then
        return
    end
    local t = now()
    samplePing(t)
    -- ticked, it keeps the character online with the bot itself off too
    if cfg.support.antiIdle then
        guarded('anti idle', antiIdle, player, t)
    end
    if not running then
        return
    end
    local hp = percent(player:getHealth(), player:getMaxHealth())
    local mp = percent(player:getMana(), player:getMaxMana())
    guarded('auto attack', autoAttack, player, cfg, t)
    guarded('own key', sendKey, player, t)
    guarded('walk', noteWalk, player, t)
    -- spells and potions are separate exhausts in Tibia, so both can go off
    guarded('spells', pickSpell, player, cfg, hp, mp, t)
    local drank = guarded('potions', pickPotion, player, cfg, hp, mp, t)
    -- a meal waits for a tick with no potion
    if cfg.support.food and not drank then
        guarded('food', feed, player, t)
    end
end

function HealEngine.potionCount(id)
    local player = g_game.getLocalPlayer()
    return player and itemCount(player, id) or 0
end

-- The player pressed the key of an attack spell (its `words`) or of a rune
-- (its id): true when it went out here, or goes by itself in a moment, and
-- the caller sends nothing; false when the caller sends it now, as without the bot.
function HealEngine.ownKey(words, runeId, send)
    local cfg, player = getConfig and getConfig(), g_game.getLocalPlayer()
    if not running or blocked or not player or not cfg or not cfg.caster.on or not cfg.caster.keysFirst then
        return false
    end
    local spell = words and HealData.attackByWords(words)
    if not spell and not (runeId and HealData.rune(runeId)) then
        return false
    end
    -- what it could not cast anyway is refused by the server, with its reason
    if spell and (player:getLevel() < spell.level or player:getMana() < spell.mana) then
        return false
    end
    local t = now()
    local pressed = { send = send, spell = spell or nil, rune = not spell and runeId or nil, expires = t + KEY_EXPIRES }
    -- in its own cooldown the server refuses it, as without the bot. Kept
    -- here it went out by itself a second later, not pressed again (a
    -- player's report); held down, it left the caster without a turn. In
    -- the cast log, so its refusal is not taken for one of the bot's casts
    if ownWait(pressed, t) > KEY_OWN then
        table.insert(castLog, 1, { spell = spell or RUNE, time = t, hand = true })
        castLog[6] = nil
        return false
    end
    local wait = keyWait(spell or nil, t)
    if wait > KEY_LONGEST then
        return false
    end
    if wait <= 0 then
        giveKey(pressed, t)
    else
        key = pressed
    end
    return true
end

function HealEngine.setRunning(value)
    running = value and not blocked and true or false
    if not running then
        key = nil
    end
end

-- While blocked the bot never runs, whatever turns it on (the window, the
-- bar's badge, a key, a preset): setRunning answers off. Lasts the session
-- (healbot.lua unblocks it at the game's end).
function HealEngine.setBlocked(reason)
    blocked = reason
    if reason then
        running, key = false, nil
    end
end

function HealEngine.blockedReason()
    return blocked
end

-- the "You are full." on the way is the answer to a meal of the bot's (either
-- side of its own onTextMessage), nothing the player did
function HealEngine.fullIsMine()
    local t = now()
    return (ateAt ~= nil and t - ateAt < MEAL_WAIT) or fullUntil - t > FULL_PAUSE - 500
end

function HealEngine.isRunning()
    return running
end

function HealEngine.reset()
    spellUntil, groupUntil, potionUntil = {}, {}, 0
    aimedUntil, aimedAgain, runeUntil = {}, {}, 0
    key, keyHold = nil, 0
    handRune, handUntil = nil, 0
    unlearned, confirmed, castLog = {}, {}, {}
    lastTurn = now()
    pings, pingAt, margin = {}, 0, MARGIN_MIN
    local player = g_game.getLocalPlayer()
    regen, regenAt = player and player:getRegenerationTime() or 0, now()
    filling, ateAt, fullUntil, mealCheckAt = false, nil, 0, 0
    potionAlertAt, errorAt = {}, {}
    utilityUntil, utilityTries, utilitySet = {}, {}, {}
    walkedAt, walkedFrom = -WALKED, nil
    strangerAt, waitToldAt = -STRANGER_EVERY, -WAIT_TOLD_EVERY
end

function HealEngine.forget(spellId)
    unlearned[spellId] = nil
end

function HealEngine.init(configGetter, actionCallback, alertCallback)
    getConfig, onAction, onAlert = configGetter, actionCallback, alertCallback
    connect(g_game, {
        onSpellCooldown = onSpellCooldown,
        onSpellGroupCooldown = onSpellGroupCooldown,
        onMultiUseCooldown = onMultiUseCooldown,
        onTextMessage = onTextMessage,
        onAttackingCreatureChange = onAttackingCreatureChange,
    })
    connect(LocalPlayer, { onRegenerationChange = onRegenerationChange })
    tickEvent = cycleEvent(function()
        guarded('tick', tick)
    end, TICK)
end

function HealEngine.terminate()
    disconnect(g_game, {
        onSpellCooldown = onSpellCooldown,
        onSpellGroupCooldown = onSpellGroupCooldown,
        onMultiUseCooldown = onMultiUseCooldown,
        onTextMessage = onTextMessage,
        onAttackingCreatureChange = onAttackingCreatureChange,
    })
    disconnect(LocalPlayer, { onRegenerationChange = onRegenerationChange })
    if tickEvent then
        removeEvent(tickEvent)
        tickEvent = nil
    end
    running = false
end
