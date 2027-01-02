-- Heal bot window and settings. What to cast or drink is decided in
-- engine.lua; the spell and potion lists come from data.lua. Settings are
-- saved per character.

local window, toolbarButton, countEvent
local cfg
local CONFIG_VERSION = 4
-- (6, 5 and 4 since 2026-11-28: a rule saved before keeps its place, the new
-- ones come off and empty)
local SPELL_RULES, POTION_RULES, FRIEND_RULES = 6, 5, 4
local FRIEND_PARTY, FRIEND_ANYONE = HealData.FRIEND_PARTY, HealData.FRIEND_ANYONE
local PAGES = { 'healing', 'potions', 'friends', 'support', 'caster', 'loot' }
local CASTER_SPELLS, CASTER_RUNES, CASTER_COUNT, CASTER_PRESETS = 8, 4, 10, 5
local CASTER_MOST = 5 -- the last "up to N" of the monsters
local CASTER_UTILITY = 6
-- which monster the auto attack takes (engine.lua, autoAttack)
local CASTER_PICKS = { 'near', 'weak', 'strong' }
local CASTER_PICK_NAMES = { near = 'Nearest', weak = 'Least health', strong = 'Most health' }
-- what the caster casts first (engine.lua, pickAttack)
local CASTER_ORDERS = { 'spells', 'turns', 'runes' }
local CASTER_ORDER_NAMES = { spells = 'Spells first', turns = 'Take turns', runes = 'Runes first' }
-- the bot's own keys (Options, Hotkeys): none until the player sets them
local KEY_CATEGORY = 'Heal Bot'
local KEY_BOT, KEY_CASTER, KEY_PRESET = 'Ligar/desligar o bot', 'Ligar/desligar o Caster', 'Trocar o preset do Caster'
local KEY_WINDOW = 'Abrir/fechar a janela do bot'
-- On a war character of the War Room everyone plays by hand (the owner,
-- 2026-11-30: "the players need to play without the bot"): setWarLock
local WAR_TEXT = 'Na War Room todos jogam sem bot: o Heal Bot volta no seu personagem.'
-- the bot of the player's own character as its last session left it, and the
-- one to give back when it comes back from the War Room (load)
local lastOwn, resume
local PAGE_ICONS = {
    healing = '/images/icons/icon-healing',
    potions = '/images/icons/icon_health',
    friends = '/images/icons/icon_players',
    support = '/images/icons/icon_magic',
    caster = '/images/icons/icon-damage',
    loot = '/game_brevespanel/images/loot',
}

-- the auto loot lives in game_quickloot (the server loots on each kill what
-- its list says); the bot's Loot page shows that list's rule and opens it
local function quickLoot()
    return modules.game_quickloot and modules.game_quickloot.QuickLoot
end

local function fillLoot()
    local page = window.content.lootPage.section
    local loot = quickLoot()
    local text
    if not loot or not loot.priceRule then
        text = tr('The auto loot is not available on this client.')
    elseif loot.priceRule().enabled then
        text = tr('Auto loot on: coins, items worth %d gold or more, and your list', loot.priceMin())
    else
        text = tr('Auto loot on: the items on your list')
    end
    page.state:setText(text)
    page.open.onClick = function()
        if loot and loot.toggle then
            loot.toggle()
        end
    end
end

-- ---------------------------------------------------------------------------
-- settings
-- ---------------------------------------------------------------------------

local function characterKey()
    local player = g_game.getLocalPlayer()
    return player and player:getName() or ''
end

-- never preselected: the regeneration buffs and the long-cooldown heals cast
-- once a minute or less, and Charge is a 5 second haste for 100 mana. They
-- stay in the lists, so a player can still pick them by hand
local NOT_DEFAULT = {
    ['utura'] = true,
    ['utura gran'] = true,
    ['exura gran ico'] = true,
    ['exura gran sio'] = true,
    ['utani tempo hur'] = true,
}

-- the cheapest way to spend mana: utana vid, else light, else any
local TRAIN_DEFAULTS = { 'utana vid', 'utevo lux', 'utevo gran lux' }

local function bestTrainSpell(list)
    for _, words in ipairs(TRAIN_DEFAULTS) do
        for _, spell in ipairs(list) do
            if spell.words == words then
                return spell.id
            end
        end
    end
    return list[1] and list[1].id or 0
end

local function defaults(player)
    local vocation, level = HealData.vocation(player), player:getLevel()
    local function bestSpell(list)
        local spell = HealData.best(list, level, function(s)
            return not NOT_DEFAULT[s.words]
        end)
        return spell and spell.id or 0
    end
    local function bestPotion(stat)
        local potion = HealData.best(HealData.potionsFor(vocation), level, function(p)
            return p.stat == stat and not p.distilled
        end)
        return potion and potion.id or 0
    end

    -- `repaired`: a config saved without it was never looked at (repair)
    local config = { version = CONFIG_VERSION, repaired = true, spells = {}, potions = {}, friends = {} }
    for i = 1, SPELL_RULES do
        config.spells[i] = { on = false, spell = 0, stat = 'hp', below = 70 }
    end
    -- mass healing costs much more mana, so the default is the best single heal
    local single = {}
    for _, spell in ipairs(HealData.healSpells(vocation)) do
        if not spell.words:find(' mas ') then
            single[#single + 1] = spell
        end
    end
    config.spells[1].spell = bestSpell(single)
    config.spells[1].on = config.spells[1].spell ~= 0
    for i = 1, POTION_RULES do
        config.potions[i] = { on = false, item = 0, stat = 'hp', below = 50 }
    end
    config.potions[1].item = bestPotion('hp')
    config.potions[2].item, config.potions[2].stat, config.potions[2].below = bestPotion('mp'), 'mp', 40
    config.potions[1].on = config.potions[1].item ~= 0
    config.potions[2].on = config.potions[2].item ~= 0
    -- target: the whole party (FRIEND_PARTY), anyone (FRIEND_ANYONE) or one
    -- character by name
    for i = 1, FRIEND_RULES do
        config.friends[i] = { on = false, spell = 0, below = 60, target = FRIEND_PARTY }
    end
    config.friends[1].spell = bestSpell(HealData.friendSpells(vocation))
    config.support = {
        -- `below`: the health the magic shield comes on at (100: always,
        -- as it was before the slider)
        shield = { on = false, spell = bestSpell(HealData.shieldSpells(vocation)), below = 100 },
        -- exana vita once the health is back at `below` or more (the slider
        -- is shared, the field keeps its name): only over the shield's own
        unshield = { on = false, below = 90 },
        -- `pz`: in protection zones too, while the character walks
        haste = { on = false, spell = bestSpell(HealData.hasteSpells(vocation)), pz = true },
        cures = false,
        -- eats the food in the backpacks until full (engine.lua)
        food = true,
        -- on for everyone: a turn every 5 minutes keeps the character online
        antiIdle = true,
        -- "Using one of 37 great health potions..." when a potion is used
        usingMsg = true,
        -- a red line on the screen when a rule wants a potion and none is left
        potionAlert = true,
        -- `below` is the mana it trains from (the slider is shared)
        train = { on = false, spell = bestTrainSpell(HealData.trainSpells(vocation)), below = 90 },
    }
    -- the caster (engine.lua, pickAttack): a preset is a list of attack
    -- spells tried from the top, each with the mana it needs left (`below`)
    -- and the monsters it waits for, and a list of runes. The player keeps
    -- CASTER_PRESETS of them (one per hunt, say) and picks which is in use.
    -- A rule's `hp` is the health the target must still have (0: any).
    -- `safeOn`/`safeHp`: no attack spell or rune with the character's own
    -- health under it. `pick`: which monster the auto attack takes
    -- (CASTER_PICKS). `keysFirst`: an attack spell or rune of the player's own
    -- keys goes before the caster's. `order`: CASTER_ORDERS; empty, it is
    -- taken from `runesFirst`, the switch it was until 2026-12-29 (kept in
    -- step for the version before). Off until the player turns it on
    config.caster = {
        on = false, noPlayers = true, runesFirst = false, order = '', autoAttack = false, pick = 'near',
        safeOn = false, safeHp = 40, keysFirst = true, current = 1, presets = {},
    }
    for p = 1, CASTER_PRESETS do
        local preset = { name = 'Preset ' .. p, spells = {}, runes = {}, utility = {} }
        for i = 1, CASTER_SPELLS do
            preset.spells[i] = { on = false, spell = 0, below = 10, hp = 0, count = 1 }
        end
        for i = 1, CASTER_RUNES do
            preset.runes[i] = { on = false, item = 0, hp = 0, count = 1 }
        end
        -- (`hp` here is the character's own: that much or less, 100 always)
        for i = 1, CASTER_UTILITY do
            preset.utility[i] = { on = false, spell = 0, below = 10, hp = 100, count = 1 }
        end
        config.caster.presets[p] = preset
    end
    -- the bot starts on with the best heal and potions
    config.running = true
    return config
end

-- g_settings stores everything as text with string keys, so read each field
-- back with the type the default has
local function merge(into, saved)
    if type(saved) ~= 'table' then
        return into
    end
    for key, value in pairs(into) do
        local s = saved[key]
        if s == nil then
            s = saved[tostring(key)]
        end
        if type(value) == 'table' then
            merge(value, s)
        elseif s ~= nil then
            if type(value) == 'boolean' then
                into[key] = s == true or s == 'true'
            elseif type(value) == 'number' then
                into[key] = tonumber(s) or value
            else
                into[key] = tostring(s)
            end
        end
    end
    -- 'only 1', 'up to 2'... of the caster (bindCount): no default has the
    -- field, so the loop above left it behind and the rule came back as 1+
    -- at every login (report 278). sanitize() keeps it in its range
    if into.count ~= nil then
        into.most = tonumber(saved.most)
    end
    return into
end

local function toNode(value)
    if type(value) ~= 'table' then
        return value
    end
    local out = {}
    for key, v in pairs(value) do
        out[tostring(key)] = toNode(v)
    end
    return out
end

-- drop choices this vocation can't use (a config saved before a vocation
-- change, or edited by hand)
local function sanitize(config, vocation)
    local function check(rule, field, list)
        for _, entry in ipairs(list) do
            if entry.id == rule[field] then
                return
            end
        end
        rule[field] = 0
    end
    local heal, friend = HealData.healSpells(vocation), HealData.friendSpells(vocation)
    local potions = HealData.potionsFor(vocation)
    for _, rule in ipairs(config.spells) do
        check(rule, 'spell', heal)
    end
    for _, rule in ipairs(config.potions) do
        check(rule, 'item', potions)
    end
    for _, rule in ipairs(config.friends) do
        check(rule, 'spell', friend)
    end
    check(config.support.shield, 'spell', HealData.shieldSpells(vocation))
    check(config.support.haste, 'spell', HealData.hasteSpells(vocation))
    check(config.support.train, 'spell', HealData.trainSpells(vocation))
    -- a number out of its range (a file edited by hand, or cut short by a
    -- crash) goes back into it: the engine compares with these every tick
    local function clamp(rule, field, low, high, fallback)
        local value = math.floor(tonumber(rule[field]) or fallback)
        rule[field] = math.max(low, math.min(high, value))
    end
    for _, list in ipairs({ config.spells, config.potions, config.friends }) do
        for _, rule in ipairs(list) do
            clamp(rule, 'below', 1, 99, 50)
        end
    end
    for _, list in ipairs({ config.spells, config.potions }) do
        for _, rule in ipairs(list) do
            if rule.stat ~= 'mp' then
                rule.stat = 'hp'
            end
        end
    end
    local function clampMost(rule)
        if rule.most ~= nil then
            clamp(rule, 'most', 1, CASTER_MOST, 1)
            rule.count = 1
        end
    end
    local attack, utility = HealData.attackSpells(vocation), HealData.utilitySpells(vocation)
    for _, preset in ipairs(config.caster.presets) do
        for _, rule in ipairs(preset.spells) do
            check(rule, 'spell', attack)
            clamp(rule, 'below', 0, 99, 10)
            clamp(rule, 'hp', 0, 99, 0)
            clamp(rule, 'count', 1, CASTER_COUNT, 1)
            clampMost(rule)
        end
        for _, rule in ipairs(preset.runes) do
            check(rule, 'item', HealData.runes)
            clamp(rule, 'hp', 0, 99, 0)
            clamp(rule, 'count', 1, CASTER_COUNT, 1)
            clampMost(rule)
        end
        for _, rule in ipairs(preset.utility) do
            check(rule, 'spell', utility)
            clamp(rule, 'below', 0, 99, 10)
            clamp(rule, 'hp', 1, 100, 100)
            clamp(rule, 'count', 0, CASTER_COUNT, 1)
        end
    end
    clamp(config.caster, 'safeHp', 1, 99, 40)
    if not table.contains(CASTER_PICKS, config.caster.pick) then
        config.caster.pick = CASTER_PICKS[1]
    end
    if not table.contains(CASTER_ORDERS, config.caster.order) then
        config.caster.order = config.caster.runesFirst and 'runes' or 'spells'
    end
    config.caster.current = math.max(1, math.min(#config.caster.presets, math.floor(tonumber(config.caster.current) or 1)))
end

-- Until 2026-12-26 a game left before the vocation was known had every spell
-- and potion of the vocation written over with none, the boxes as they were
-- (save() now waits for it). What tells it is the haste and the training at
-- none, which always have one: the healing, the potions, the haste and the
-- others get the ones a new character starts with. The caster's spells were
-- the player's own choice and cannot be known: he is told, once.
local toldLost = {}
local function repair(config, fresh)
    local support, own = config.support, fresh.support
    if support.haste.spell ~= 0 or support.train.spell ~= 0 or own.haste.spell == 0 and own.train.spell == 0 then
        return
    end
    for _, name in ipairs({ 'haste', 'shield', 'train' }) do
        if support[name].spell == 0 then
            support[name].spell = own[name].spell
        end
    end
    -- the first of each kind that is on with nothing in it
    local function fill(rules, field, defaults)
        for _, default in ipairs(defaults) do
            local has, empty
            for _, rule in ipairs(rules) do
                if rule.stat == default.stat then
                    has = has or rule[field] ~= 0
                    empty = empty or rule.on and rule[field] == 0 and rule
                end
            end
            if not has and empty and default[field] ~= 0 then
                empty[field] = default[field]
            end
        end
    end
    -- (a new character's first game, left as early: nothing was ever on)
    local touched = false
    for list, field in pairs({ spells = 'spell', potions = 'item' }) do
        for _, rule in ipairs(config[list]) do
            touched = touched or rule.on or rule[field] ~= 0
        end
    end
    if not touched then
        config.spells[1] = fresh.spells[1]
        config.potions[1], config.potions[2] = fresh.potions[1], fresh.potions[2]
    end
    fill(config.spells, 'spell', { fresh.spells[1] })
    fill(config.potions, 'item', { fresh.potions[1], fresh.potions[2] })
    fill(config.friends, 'spell', { fresh.friends[1] })
    for _, preset in ipairs(config.caster.presets) do
        for _, rule in ipairs(preset.spells) do
            if rule.on and rule.spell == 0 then
                return true
            end
        end
    end
end

local function load()
    local player = g_game.getLocalPlayer()
    if not player then
        return
    end
    local saved = (g_settings.getNode('healbot') or {})[characterKey()]
    cfg = defaults(player)
    -- back from the War Room: the bot on or off as it was before going in
    if resume and resume.key == characterKey() then
        cfg.running = resume.running
    end
    if type(saved) ~= 'table' then
        return
    end
    -- every login starts with the bot on; turning it off lasts the session
    saved.running = nil
    local version = tonumber(saved.version)
    -- a rule saved before the target: its old "party only" box decides
    for i, rule in ipairs(cfg.friends) do
        local old = type(saved.friends) == 'table' and (saved.friends[i] or saved.friends[tostring(i)])
        if type(old) == 'table' and old.target == nil and (old.party == false or old.party == 'false') then
            old.target = FRIEND_ANYONE
        end
    end
    -- the caster's first days kept one list of spells and runes: it becomes
    -- the first preset
    local function oldCaster()
        local old = saved.caster
        if type(old) == 'table' and old.presets == nil and (old.spells or old.runes) then
            merge(cfg.caster.presets[1].spells, old.spells)
            merge(cfg.caster.presets[1].runes, old.runes)
        end
    end
    if version == CONFIG_VERSION then
        merge(cfg, saved)
        oldCaster()
        sanitize(cfg, HealData.vocation(player))
        if saved.repaired == nil and HealData.vocation(player) ~= 0 and repair(cfg, defaults(player)) and not toldLost[characterKey()] then
            toldLost[characterKey()] = true
            scheduleEvent(function()
                if g_game.isOnline() and modules.game_textmessage then
                    modules.game_textmessage.displayGameMessage(tr('The attack spells of your auto cast were lost in an update: open the Heal Bot, Auto cast page, and choose them again.'))
                end
            end, 5000)
        end
    elseif version == 3 then
        -- version 3 saved the anti idle off for everyone (its old default):
        -- it comes on once, and a player who turns it off keeps it off
        merge(cfg, saved)
        cfg.support.antiIdle = true
        cfg.version = CONFIG_VERSION
        sanitize(cfg, HealData.vocation(player))
    elseif version == 2 then
        -- version 2 started with every rule off: keep what the player turned
        -- on, and give the defaults to who never turned anything on
        local fresh = defaults(player)
        merge(cfg, saved)
        local any = false
        for _, list in ipairs({ cfg.spells, cfg.potions }) do
            for _, rule in ipairs(list) do
                any = any or rule.on
            end
        end
        if not any then
            cfg.spells[1].on = fresh.spells[1].on
            cfg.potions[1].on, cfg.potions[2].on = fresh.potions[1].on, fresh.potions[2].on
        end
        cfg.support.antiIdle = true
        cfg.version = CONFIG_VERSION
        sanitize(cfg, HealData.vocation(player))
    end
end

-- the choices go to disk a moment after each change, not only when the
-- client closes: closed any other way (or by the restart of an update), the
-- bot still comes back exactly as it was, every box as it was left
local diskEvent
-- the counts on the pages' buttons (set further down)
local refreshNav

local function save()
    if not cfg or characterKey() == '' then
        return
    end
    -- the vocation is not known yet (the game was entered and closed again at
    -- once, as when the server restarts): no spell passed sanitize, and this
    -- would write empty rules over the player's own (2026-12-26)
    if HealData.vocation(g_game.getLocalPlayer()) == 0 then
        return
    end
    local all = g_settings.getNode('healbot') or {}
    all[characterKey()] = toNode(cfg)
    g_settings.setNode('healbot', all)
    if refreshNav and window and window:isVisible() then
        refreshNav()
    end
    if not diskEvent then
        diskEvent = scheduleEvent(function()
            diskEvent = nil
            g_settings.save()
        end, 1000)
    end
end

-- ---------------------------------------------------------------------------
-- rule rows
-- ---------------------------------------------------------------------------

-- every other row of a list a shade lighter (the kit's BrevesRowEven)
local ROW_EVEN = '#ffffff0a'
local GREEN, RED, GREY = '#60f860', '#f75f5f', '#909090'

local function setSpellIcon(icon, spell)
    if spell then
        icon:setImageSource(SpelllistSettings.Default.iconFile)
        icon:setImageClip(Spells.getImageClip(tonumber(spell.clientId) or 0, 'Default'))
        icon:setTooltip(string.format('%s\n%s: %d   %s: %d', spell.name, tr('Level'), spell.level, tr('Mana'), spell.mana))
    else
        icon:setImageSource('')
        icon:removeTooltip()
    end
end

-- a combo box of names reads from the left (UIComboBox centres its text
-- again on each pick); a name too long for it ends in "..." (only what it
-- shows: its options keep their whole names)
local function leftAlign(combo)
    combo:setTextAlign(AlignLeftCenter)
    local room = combo:getWidth() - 24
    local text = combo:getText()
    if room > 0 and combo:getTextSize().width > room then
        repeat
            text = text:sub(1, -2)
            combo:setText(text .. '...')
        until #text <= 1 or combo:getTextSize().width <= room
    end
end

-- only what the character can use now, strongest first (the lists of
-- data.lua): a spell or potion his level does not reach yet is not offered
-- and shows up when he gets there (onLevelChange fills the window again).
-- A choice saved before (a level lost on death) stays, marked with its level
local function fillCombo(combo, entries, selected, label, onChange)
    local player = g_game.getLocalPlayer()
    local level = player and player:getLevel() or 0
    combo.onOptionChange = nil
    combo:clearOptions()
    combo:addOption(tr('None'), 0)
    local listed = false
    for _, entry in ipairs(HealData.usable(entries, level)) do
        combo:addOption(label(entry), entry.id)
        listed = listed or entry.id == selected
    end
    if selected and selected ~= 0 and not listed then
        for _, entry in ipairs(entries) do
            if entry.id == selected then
                combo:addOption(string.format('%s (lv %d)', label(entry), entry.level or 0), entry.id)
            end
        end
    end
    combo:setCurrentOptionByData(selected, true)
    leftAlign(combo)
    combo.onOptionChange = function(_, _, data)
        leftAlign(combo)
        onChange(data)
        save()
    end
end

local function spellLabel(spell)
    local name = HealData.ascensao(spell)
    if name then
        return string.format('%s - %s', name, spell.words)
    end
    return spell.words
end

local function bindCheck(check, rule, field)
    check.onCheckChange = nil
    check:setChecked(rule[field])
    check.onCheckChange = function(_, checked)
        rule[field] = checked
        save()
    end
end

-- a choice made from "None" turns its rule on, and "None" turns it off: a
-- rule just added works without a second click on its box
local function followChoice(widget, rule, field, id)
    if ((tonumber(rule[field]) or 0) == 0) ~= (id == 0) then
        rule.on = id ~= 0
        widget.enabled:setChecked(rule.on)
    end
end

-- the slider and the box next to it set the same percentage: drag one or type
-- in the other
local function bindSlider(widget, rule)
    local edit = widget.belowEdit
    local syncing = false
    local function show(value)
        syncing = true
        edit:setText(tostring(value))
        syncing = false
    end
    widget.below:setValue(rule.below)
    show(rule.below)
    widget.below.onValueChange = function(_, value)
        rule.below = value
        if not syncing then
            show(value)
        end
        save()
    end
    edit:setTooltip(tr('Type the percentage, from %d to %d.', widget.below:getMinimum(), widget.below:getMaximum()))
    edit.onTextChange = function(_, text)
        if syncing then
            return
        end
        local digits = text:gsub('[^%d]', '')
        if digits ~= text then
            show(digits)
        end
        local value = tonumber(digits)
        if value and value >= widget.below:getMinimum() and value <= widget.below:getMaximum() then
            syncing = true
            widget.below:setValue(value)
            syncing = false
        end
    end
    -- an empty box or a number out of range goes back to the rule's value
    edit.onFocusChange = function(_, focused)
        if not focused then
            show(rule.below)
        end
    end
end

local function bindStat(combo, rule)
    combo.onOptionChange = nil
    combo:clearOptions()
    combo:addOption(tr('Health'), 'hp')
    combo:addOption(tr('Mana'), 'mp')
    combo:setCurrentOptionByData(rule.stat, true)
    combo.onOptionChange = function(_, _, data)
        rule.stat = data
        save()
    end
end

-- the potion and how many are left; none left dims it and says so
local function showPotion(widget, id)
    widget.item:setItemId(id)
    if id > 0 then
        local count = HealEngine.potionCount(id)
        widget.item:setItemCount(math.max(count, 1))
        widget.item:setShowCount(true)
        widget.item:setTooltip(string.format('%s\n%s', HealData.potion(id).name,
            count > 0 and tr('You have %d.', count) or tr('You have none: the rule waits until you have one.')))
        widget.item:setOpacity(count > 0 and 1 or 0.4)
    else
        widget.item:removeTooltip()
        widget.item:setOpacity(1)
    end
end

-- "[Health] below [slider] [70] %": the words say what the numbers are
local function bindThreshold(widget, rule)
    widget.word:setTooltip(tr('The rule is used while this is under the percentage.'))
    bindSlider(widget, rule)
end

local function addSpellRule(list, rule, spells)
    local widget = g_ui.createWidget('SpellRule', list)
    bindCheck(widget.enabled, rule, 'on')
    setSpellIcon(widget.icon, HealData.spell(rule.spell))
    fillCombo(widget.choice, spells, rule.spell, spellLabel, function(id)
        followChoice(widget, rule, 'spell', id)
        rule.spell = id
        HealEngine.forget(id)
        setSpellIcon(widget.icon, HealData.spell(id))
        refreshNav()
    end)
    bindStat(widget.stat, rule)
    bindThreshold(widget, rule)
    return widget
end

local function addPotionRule(list, rule, potions)
    local widget = g_ui.createWidget('PotionRule', list)
    widget.icon:hide()
    bindCheck(widget.enabled, rule, 'on')
    showPotion(widget, rule.item)
    fillCombo(widget.choice, potions, rule.item, function(p)
        -- (the whole name of a distilled one is wider than the box)
        return p.distilled and p.name:gsub(' Potion$', '') or p.name
    end, function(id)
        followChoice(widget, rule, 'item', id)
        rule.item = id
        local potion = HealData.potion(id)
        if potion then
            rule.stat = potion.stat
            widget.stat:setCurrentOptionByData(rule.stat, true)
        end
        showPotion(widget, id)
        refreshNav()
    end)
    bindStat(widget.stat, rule)
    bindThreshold(widget, rule)
    widget.potionRule = rule
    return widget
end

-- who a friend rule heals: the whole party, anyone, or one of the party
-- members on screen (the chosen one stays listed while away). A plain table
-- (never weak keys of widgets): destroyed combos leave it in refreshTargets
local friendTargets = {}

local function partyMembersInView()
    local names = {}
    local player = g_game.getLocalPlayer()
    if not player then
        return names
    end
    for _, creature in ipairs(g_map.getSpectators(player:getPosition(), false)) do
        local shield = creature:getShield()
        if creature:isPlayer() and not creature:isLocalPlayer() and shield >= ShieldBlue and shield <= ShieldYellowNoSharedExp then
            names[#names + 1] = creature:getName()
        end
    end
    table.sort(names)
    return names
end

local function fillTargets(combo, rule)
    combo.onOptionChange = nil
    combo:clearOptions()
    combo:addOption(tr('Whole party'), FRIEND_PARTY)
    combo:addOption(tr('Anyone'), FRIEND_ANYONE)
    local listed = rule.target == FRIEND_PARTY or rule.target == FRIEND_ANYONE
    for _, name in ipairs(partyMembersInView()) do
        combo:addOption(name, name)
        listed = listed or name:lower() == rule.target:lower()
    end
    if not listed then
        combo:addOption(rule.target, rule.target)
    end
    -- the box may be too narrow for a long name: the tooltip has it whole
    local function showTarget()
        combo:setTooltip(tr('Who to heal') .. ': ' .. combo:getText())
        leftAlign(combo)
    end
    combo:setCurrentOptionByData(rule.target, true)
    showTarget()
    combo.onOptionChange = function(_, _, data)
        showTarget()
        rule.target = data
        save()
    end
end

local function refreshTargets()
    for combo, rule in pairs(friendTargets) do
        if combo:isDestroyed() then
            friendTargets[combo] = nil
        else
            fillTargets(combo, rule)
        end
    end
end

local function addFriendRule(list, rule, spells)
    local widget = g_ui.createWidget('FriendRule', list)
    -- room for the target list in the row
    widget.choice:setWidth(136)
    bindCheck(widget.enabled, rule, 'on')
    friendTargets[widget.target] = rule
    fillTargets(widget.target, rule)
    setSpellIcon(widget.icon, HealData.spell(rule.spell))
    fillCombo(widget.choice, spells, rule.spell, spellLabel, function(id)
        followChoice(widget, rule, 'spell', id)
        rule.spell = id
        HealEngine.forget(id)
        setSpellIcon(widget.icon, HealData.spell(id))
        refreshNav()
    end)
    widget.word:setTooltip(tr('Heals a friend whose health is under this percentage.'))
    bindSlider(widget, rule)
    return widget
end

local function bindSpellChoice(widget, rule, spells)
    bindCheck(widget.enabled, rule, 'on')
    setSpellIcon(widget.icon, HealData.spell(rule.spell))
    fillCombo(widget.choice, spells, rule.spell, spellLabel, function(id)
        rule.spell = id
        HealEngine.forget(id)
        setSpellIcon(widget.icon, HealData.spell(id))
        refreshNav()
    end)
end

local function addSupportRule(list, rule, spells, note)
    local widget = g_ui.createWidget('SupportRule', list)
    bindSpellChoice(widget, rule, spells)
    widget.note:setText(note)
    return widget
end

-- the magic shield: its spell and the health it is cast at (10 to 100)
local function addShieldRule(list, rule, spells)
    local widget = g_ui.createWidget('LevelRule', list)
    widget.label:setText(tr('Health up to'))
    widget.below:setMinimum(10)
    widget.below:setMaximum(100)
    widget.belowEdit:setWidth(40)
    widget.belowEdit:setMaxLength(3)
    bindSpellChoice(widget, rule, spells)
    bindSlider(widget, rule)
    widget.label:setTooltip(tr('The magic shield is cast when your health is at this percentage or less. 100 keeps it always on.'))
    return widget
end

-- exana vita: only for the vocations that have it
local function addUnshieldRule(list, rule, spell)
    local widget = g_ui.createWidget('UnshieldRule', list)
    bindCheck(widget.enabled, rule, 'on')
    setSpellIcon(widget.icon, spell)
    bindSlider(widget, rule)
    widget.label:setTooltip(tr('Takes the magic shield off when your health is back at this percentage or more. It must be above the health the shield comes on at.'))
    return widget
end

local function addTrainRule(list, rule, spells)
    local widget = g_ui.createWidget('LevelRule', list)
    widget.label:setText(tr('Mana from'))
    widget.below:setMinimum(10)
    bindSpellChoice(widget, rule, spells)
    bindSlider(widget, rule)
    widget.label:setTooltip(tr('Casts the spell while your mana is at this percentage or more.'))
    return widget
end

local function addCureRule(list, vocation)
    local widget = g_ui.createWidget('CureRule', list)
    local words = {}
    for _, cure in ipairs(HealData.curesFor(vocation)) do
        words[#words + 1] = cure.spell.words
        local icon = g_ui.createWidget('HealBotIcon', widget.icons)
        setSpellIcon(icon, cure.spell)
    end
    bindCheck(widget.enabled, cfg.support, 'cures')
    if #words == 0 then
        widget.enabled:setEnabled(false)
        widget.note:setText(tr('Your vocation has no spell that cures conditions.'))
    else
        widget.note:setText(tr('Cure conditions'))
        widget.note:setTooltip(tr('Cure conditions with %s', table.concat(words, ', ')))
    end
    return widget
end

-- a switch of the bot's own (auto food, anti idle, the potion messages)
local function addSwitch(list, field, text, tooltip, rule)
    local widget = g_ui.createWidget('SwitchRule', list)
    bindCheck(widget.enabled, rule or cfg.support, field)
    widget.enabled:setText(text)
    if tooltip then
        widget.enabled:setTooltip(tooltip)
    end
    return widget
end

-- the rows of a list a shade apart
local function stripe(list)
    for index, row in ipairs(list:getChildren()) do
        row:setBackgroundColor(index % 2 == 0 and ROW_EVEN or '#00000000')
    end
end

-- a part of the Support page: its list of rows, an optional line under it,
-- and the panel as tall as they are (the page stacks its parts)
local function newGroup(page, title)
    local group = g_ui.createWidget('HealBotGroup', page)
    group:setText(title)
    return group
end

local function finishGroup(group, hint)
    stripe(group.list)
    local rows = 0
    for _, row in ipairs(group.list:getChildren()) do
        rows = rows + row:getHeight()
    end
    group.list:setHeight(rows + 2)
    local height = group:getPaddingTop() + group:getPaddingBottom() + rows + 2
    if hint then
        group.hint:setTooltip(hint)
        group.hint:show()
    else
        group.hint:hide()
    end
    group:setHeight(height)
end

-- ---------------------------------------------------------------------------
-- lists of rules in order (heal spells, potions, friends, the caster)
-- ---------------------------------------------------------------------------

-- rules opened with "Add" this session and still empty: they stay in sight
-- (keyed by the rule's table, never by a widget)
local shown = setmetatable({}, { __mode = 'k' })

local function inUse(rule, field)
    return (tonumber(rule[field]) or 0) ~= 0 or shown[rule] == true
end

-- the rules in use first, in their order: the list has no holes (an empty
-- rule does nothing in the engine, so where it sits changes nothing)
local function compact(rules, field)
    local used, empty = {}, {}
    for _, rule in ipairs(rules) do
        table.insert(inUse(rule, field) and used or empty, rule)
    end
    for index = 1, #rules do
        rules[index] = used[index] or empty[index - #used]
    end
    return #used
end

-- the three buttons of a rule in order: earlier, later, and out (back to
-- `blank`, which hides it); `refill` draws the list again
local function bindOrder(widget, rules, index, used, blank, refill)
    local rule = rules[index]
    widget.up.glyph:setImageSource('/game_healbot/images/arrow_up')
    widget.down.glyph:setImageSource('/game_healbot/images/arrow_down')
    widget.remove.glyph:setImageSource('/game_healbot/images/remove')
    widget.up:setEnabled(index > 1)
    widget.down:setEnabled(index < used)
    widget.up.glyph:setOpacity(index > 1 and 1 or 0.3)
    widget.down.glyph:setOpacity(index < used and 1 or 0.3)
    widget.up:setTooltip(tr('Try it earlier'))
    widget.down:setTooltip(tr('Try it later'))
    widget.remove:setTooltip(tr('Remove this rule'))
    widget.up.onClick = function()
        rules[index], rules[index - 1] = rules[index - 1], rules[index]
        save()
        refill()
    end
    widget.down.onClick = function()
        rules[index], rules[index + 1] = rules[index + 1], rules[index]
        save()
        refill()
    end
    widget.remove.onClick = function()
        shown[rule] = nil
        for key, value in pairs(blank) do
            rule[key] = value
        end
        rule.most = nil
        save()
        refill()
    end
end

-- A page of one list: the rules in use in their order, a line when there is
-- none, the add button that opens the next empty rule, and how many there
-- are of how many the bot keeps. `texts`: hint, empty, add, none (the
-- vocation has nothing for this list: no add button)
local function fillRuleList(section, rules, field, choices, blank, texts, refill, add)
    local list = section.list
    list:destroyChildren()
    section.info:setTooltip(texts.hint)
    local used = compact(rules, field)
    for index = 1, used do
        local widget = add(list, rules[index])
        bindOrder(widget, rules, index, used, blank, refill)
    end
    local nothing = #choices == 0 and used == 0
    if used == 0 then
        local empty = g_ui.createWidget('HealBotEmpty', list)
        empty:setText(nothing and texts.none or texts.empty)
    end
    stripe(list)
    section.add:setVisible(not nothing)
    section.counter:setVisible(not nothing)
    section.add:setText(texts.add)
    section.add:setEnabled(used < #rules)
    section.add:setTooltip(used < #rules and '' or tr('The list is full: remove a rule to add another.'))
    section.add.onClick = function()
        if rules[used + 1] then
            shown[rules[used + 1]] = true
            refill()
        end
    end
    section.counter:setText(string.format('%d / %d', used, #rules))
end

local fill, fillHealing, fillPotions, fillFriends, fillSupport

fillHealing = function()
    local player = g_game.getLocalPlayer()
    if not window or not cfg or not player then
        return
    end
    local spells = HealData.healSpells(HealData.vocation(player))
    fillRuleList(window.content.healingPage.section, cfg.spells, 'spell', spells,
        { on = false, spell = 0, stat = 'hp', below = 70 }, {
            hint = tr('Rules higher on the list go first. A spell is only cast when you have the level and the mana for it.'),
            empty = tr('No healing spell yet: add one below.'),
            none = tr('Your vocation has no healing spell.'),
            add = tr('+ Add spell'),
        }, fillHealing, function(list, rule)
            return addSpellRule(list, rule, spells)
        end)
end

fillPotions = function()
    local player = g_game.getLocalPlayer()
    if not window or not cfg or not player then
        return
    end
    local page = window.content.potionsPage
    local potions = HealData.potionsFor(HealData.vocation(player))
    fillRuleList(page.section, cfg.potions, 'item', potions,
        { on = false, item = 0, stat = 'hp', below = 50 }, {
            hint = tr('Potions and spells have separate exhausts, so the bot can drink and cast in the same second.'),
            empty = tr('No potion yet: add one below.'),
            none = tr('No potion for your vocation.'),
            add = tr('+ Add potion'),
        }, fillPotions, function(list, rule)
            return addPotionRule(list, rule, potions)
        end)
    local alerts = page.alerts
    alerts.list:destroyChildren()
    addSwitch(alerts.list, 'usingMsg', tr('Show the "Using one of ... potions" message'),
        tr('Show "Using one of ... potions" when a potion is used (bot, hotkeys and action bar).'))
    addSwitch(alerts.list, 'potionAlert', tr('Warn me when a potion of a rule runs out'))
    finishGroup(alerts)
end

fillFriends = function()
    local player = g_game.getLocalPlayer()
    if not window or not cfg or not player then
        return
    end
    local spells = HealData.friendSpells(HealData.vocation(player))
    fillRuleList(window.content.friendsPage.section, cfg.friends, 'spell', spells,
        { on = false, spell = 0, below = 60, target = FRIEND_PARTY }, {
            hint = tr('Heals the player on screen with the lowest health. Your own healing always comes first.'),
            empty = tr('No friend heal yet: add one below.'),
            none = tr('Your vocation has no spell that heals others.'),
            add = tr('+ Add spell'),
        }, fillFriends, function(list, rule)
            return addFriendRule(list, rule, spells)
        end)
end

fillSupport = function()
    local player = g_game.getLocalPlayer()
    if not window or not cfg or not player then
        return
    end
    local vocation = HealData.vocation(player)
    local page, support = window.content.supportPage, cfg.support
    page:destroyChildren()

    -- the magic shield, only for who has it (or kept it on from before)
    local shields = HealData.shieldSpells(vocation)
    local unshield = HealData.unshieldSpell(vocation)
    if #shields > 0 or (support.shield.on and support.shield.spell ~= 0) then
        local group = newGroup(page, tr('Magic shield'))
        addShieldRule(group.list, support.shield, shields)
        if unshield then
            addUnshieldRule(group.list, support.unshield, unshield)
        end
        finishGroup(group)
    end

    local group = newGroup(page, tr('Haste and conditions'))
    addSupportRule(group.list, support.haste, HealData.hasteSpells(vocation), tr('Haste (also when paralyzed)'))
    addSwitch(group.list, 'pz', tr('Haste in protection zones too, while walking'),
        tr('Standing still in a protection zone the haste is not cast, so no mana is wasted.'), support.haste)
    addCureRule(group.list, vocation)
    finishGroup(group, tr('The magic shield is not cast in protection zones.'))

    group = newGroup(page, tr('Magic level training'))
    addTrainRule(group.list, support.train, HealData.trainSpells(vocation))
    finishGroup(group, tr('Only mana no other rule needs goes to training, in protection zones too.'))

    group = newGroup(page, tr('Routine'))
    addSwitch(group.list, 'food', tr('Auto food'), tr('Auto food: eats the food in your backpacks until you are full.'))
    addSwitch(group.list, 'antiIdle', tr('Anti idle'), tr('Anti idle: turns your character every 5 minutes so the server does not log you out.'))
    finishGroup(group, tr('The anti idle works with the bot off too.'))
end

-- ---------------------------------------------------------------------------
-- the Caster page: presets of attack spells and runes, in the order tried
-- ---------------------------------------------------------------------------

local fillCaster

local function casterPreset()
    local caster = cfg.caster
    return caster.presets[caster.current] or caster.presets[1]
end

-- a switch whose state must be seen at once: pressed with a green light
-- while on, raised with a red one while off
local function showPower(widget, on, text)
    widget:setOn(on)
    widget.led:setBackgroundColor(on and GREEN or RED)
    widget:setText(text)
end

local function showCasterPower()
    if window and cfg then
        showPower(window.content.casterPage.head.on, cfg.caster.on, cfg.caster.on and tr('Auto cast on') or tr('Auto cast off'))
    end
end

local updateButton -- the bot's icon and its rows in the Menu Mythos (below)

-- the auto cast on or off: its page's button, its key, its row in the menu
local function setCaster(on)
    cfg.caster.on = on
    save()
    showCasterPower()
    updateButton()
end

-- a percentage typed in a box: the mana a rule needs left, the health its
-- target must still have, the health the caster stops at
local function bindPercent(edit, rule, field, low, high, tooltip)
    local function show()
        edit:setText(tostring(rule[field]))
    end
    edit.onTextChange = nil
    show()
    edit:setTooltip(tooltip)
    edit.onTextChange = function(_, text)
        local digits = text:gsub('[^%d]', '')
        if digits ~= text then
            edit:setText(digits)
            return
        end
        local value = tonumber(digits)
        if value and value >= low and value <= high then
            rule[field] = value
            save()
        end
    end
    edit.onFocusChange = function(_, focused)
        if not focused then
            show()
        end
    end
end

-- how many monsters a rule waits for: "1+" ... "10+", and for the caster's
-- attacks also "only 1", "up to 2" ... (`rule.most`): the strong spell of a
-- single target goes with one monster, the area ones with more
local function bindCount(combo, rule, from, tooltip)
    combo.onOptionChange = nil
    combo:clearOptions()
    for count = from or 1, CASTER_COUNT do
        combo:addOption(count .. '+', count)
    end
    if not from then
        combo:addOption(tr('only 1'), -1)
        for most = 2, CASTER_MOST do
            combo:addOption(tr('up to %d', most), -most)
        end
    end
    combo:setCurrentOptionByData(rule.most and -rule.most or tonumber(rule.count) or 1, true)
    combo.onOptionChange = function(_, _, data)
        rule.count = math.max(data, from or 1)
        rule.most = data < 0 and -data or nil
        save()
    end
    combo:setTooltip(tooltip or tr('Monsters it waits for: the ones the spell reaches for a spell cast on yourself, within 2 sqm of the target for a spell with a range or a rune, the ones the wave hits for a wave or a beam. only 1: not with more than one around.'))
end

local function addCasterSpell(list, rules, index, used, spells)
    local rule = rules[index]
    local widget = g_ui.createWidget('CasterSpellRow', list)
    widget.order:setText(tostring(index))
    bindCheck(widget.enabled, rule, 'on')
    bindOrder(widget, rules, index, used, { on = false, spell = 0, below = 10, hp = 0, count = 1 }, fillCaster)
    -- a wave or a beam says so: the character is turned for it
    local function showSpell(id)
        local spell = HealData.spell(id)
        setSpellIcon(widget.icon, spell)
        if HealData.directional(spell) then
            widget.icon:setTooltip(widget.icon:getTooltip() .. '\n' ..
                tr('The character turns to the target by itself. Not cast with the target in a diagonal or out of reach.'))
        end
    end
    showSpell(rule.spell)
    fillCombo(widget.choice, spells, rule.spell, spellLabel, function(id)
        rule.spell = id
        -- picked: it works at once, no second click on its box
        rule.on = id ~= 0
        widget.enabled:setChecked(rule.on)
        HealEngine.forget(id)
        showSpell(id)
    end)
    bindPercent(widget.below, rule, 'below', 0, 99, tr('Cast only with this much mana or more.'))
    bindPercent(widget.hp, rule, 'hp', 0, 99, tr('Used only on a target with this much health or more. 0: on any.'))
    bindCount(widget.count, rule)
    return widget
end

local function addCasterRune(list, rules, index, used)
    local rule = rules[index]
    local widget = g_ui.createWidget('CasterRuneRow', list)
    widget.order:setText(tostring(index))
    bindCheck(widget.enabled, rule, 'on')
    bindOrder(widget, rules, index, used, { on = false, item = 0, hp = 0, count = 1 }, fillCaster)
    widget.item:setItemId(rule.item)
    fillCombo(widget.choice, HealData.runes, rule.item, function(rune)
        return rune.name
    end, function(id)
        rule.item = id
        rule.on = id ~= 0
        widget.enabled:setChecked(rule.on)
        widget.item:setItemId(id)
    end)
    bindPercent(widget.hp, rule, 'hp', 0, 99, tr('Used only on a target with this much health or more. 0: on any.'))
    bindCount(widget.count, rule)
    return widget
end

-- a utility spell (HealData.utility): the same boxes, but the health is the
-- character's own and the monsters may be none
local function addCasterUtility(list, rules, index, used, spells)
    local rule = rules[index]
    local widget = g_ui.createWidget('CasterSpellRow', list)
    widget.order:setText(tostring(index))
    bindCheck(widget.enabled, rule, 'on')
    bindOrder(widget, rules, index, used, { on = false, spell = 0, below = 10, hp = 100, count = 1 }, fillCaster)
    local function showSpell(id)
        local spell = HealData.spell(id)
        local utility = HealData.utility(spell)
        setSpellIcon(widget.icon, spell)
        if utility and utility.note then
            widget.icon:setTooltip(widget.icon:getTooltip() .. '\n' .. tr(utility.note))
        end
        widget.choice:setTooltip(utility and utility.note and tr(utility.note) or '')
    end
    showSpell(rule.spell)
    widget.hp:setMaxLength(3)
    bindPercent(widget.below, rule, 'below', 0, 99, tr('Cast only with this much mana or more.'))
    bindPercent(widget.hp, rule, 'hp', 1, 100, tr('Cast only with your own health at this percentage or less. 100: always.'))
    local function showCount()
        bindCount(widget.count, rule, 0, tr('Monsters near you it waits for. 0+: with none too, for the spells that do not need a fight (familiar, virtue, party).'))
    end
    showCount()
    fillCombo(widget.choice, spells, rule.spell, spellLabel, function(id)
        local utility = HealData.utility(HealData.spell(id))
        rule.spell = id
        rule.on = id ~= 0
        rule.count = utility and utility.always and 0 or 1
        widget.enabled:setChecked(rule.on)
        HealEngine.forget(id)
        showSpell(id)
        showCount()
    end)
    return widget
end

-- one part of the list: its heading, the rules in use (a sunken list), a
-- line while there is none, and the button that opens the next one
local function addCasterPart(list, title, rules, field, texts, add)
    local used = compact(rules, field)
    local heading = g_ui.createWidget('CasterHeading', list)
    heading.title:setText(title)
    -- the names of the columns, over the boxes of the rules (none to name
    -- while the part is empty; runes have no mana box)
    heading.mana:setVisible(used > 0 and field == 'spell')
    heading.hp:setVisible(used > 0)
    heading.count:setVisible(used > 0)
    if texts.hp then
        heading.hp:setText(texts.hp)
        heading.hp:setTooltip(texts.hpTooltip)
    end
    local rows = g_ui.createWidget('HealBotList', list)
    for index = 1, used do
        add(rows, index, used)
    end
    if used == 0 then
        local empty = g_ui.createWidget('HealBotEmpty', rows)
        empty:setText(texts.empty)
    end
    stripe(rows)
    local bar = g_ui.createWidget('UIWidget', list)
    bar:setHeight(32)
    local button = g_ui.createWidget('HealBotAdd', bar)
    button:addAnchor(AnchorLeft, 'parent', AnchorLeft)
    button:addAnchor(AnchorVerticalCenter, 'parent', AnchorVerticalCenter)
    button:setText(texts.add)
    button:setEnabled(used < #rules)
    button:setTooltip(used < #rules and '' or tr('The list is full: remove a rule to add another.'))
    button.onClick = function()
        if rules[used + 1] then
            shown[rules[used + 1]] = true
            fillCaster()
        end
    end
    local counter = g_ui.createWidget('HealBotCounter', bar)
    counter:addAnchor(AnchorRight, 'parent', AnchorRight)
    counter:addAnchor(AnchorVerticalCenter, 'parent', AnchorVerticalCenter)
    counter:setText(string.format('%d / %d', used, #rules))
end

fillCaster = function()
    local player = g_game.getLocalPlayer()
    if not window or not cfg or not player then
        return
    end
    local page, caster = window.content.casterPage, cfg.caster
    local head = page.head
    local preset = casterPreset()
    showCasterPower()
    head.on:setTooltip(tr('The caster attacks with the spells and runes below, once nobody needs healing. A key for it: Options, Hotkeys, Heal Bot.'))
    head.on.onClick = function()
        setCaster(not caster.on)
    end
    bindCheck(head.noPlayers, caster, 'noPlayers')
    bindCheck(head.autoAttack, caster, 'autoAttack')
    bindCheck(head.keysFirst, caster, 'keysFirst')
    head.keysFirst:setTooltip(tr('Press the key of an attack spell or rune that is ready: the auto cast waits and yours takes the next turn.'))
    head.autoAttack:setTooltip(tr('With no monster being attacked, attack one on screen that can be reached'))
    head.pick.onOptionChange = nil
    head.pick:clearOptions()
    for _, pick in ipairs(CASTER_PICKS) do
        head.pick:addOption(tr(CASTER_PICK_NAMES[pick]), pick)
    end
    head.pick:setCurrentOptionByData(caster.pick, true)
    leftAlign(head.pick)
    head.pick.onOptionChange = function(_, _, data)
        leftAlign(head.pick)
        caster.pick = data
        save()
    end
    head.pick:setTooltip(tr('Which monster the auto attack takes. Of two as good, the nearer.'))
    -- the boxes after a switch stand right after its words
    for _, check in ipairs({ head.autoAttack, head.safe }) do
        check:setWidth(check:getTextSize().width + 24)
    end
    bindCheck(head.safe, caster, 'safeOn')
    head.safe:setTooltip(tr('With your health under this, no attack spell and no rune: the mana stays for the heals.'))
    bindPercent(head.safeHp, caster, 'safeHp', 1, 99, tr('Type the percentage, from %d to %d.', 1, 99))
    head.noPlayers:setTooltip(tr('Wait while a player who is not of my party is on screen'))
    head.order.onOptionChange = nil
    head.order:clearOptions()
    for _, order in ipairs(CASTER_ORDERS) do
        head.order:addOption(tr(CASTER_ORDER_NAMES[order]), order)
    end
    head.order:setCurrentOptionByData(caster.order, true)
    leftAlign(head.order)
    head.order.onOptionChange = function(_, _, data)
        leftAlign(head.order)
        caster.order = data
        caster.runesFirst = data ~= 'spells'
        save()
    end
    head.order:setTooltip(tr('Spells first: a rune after three spells. Take turns: a rune, a spell, a rune. Runes first: always the rune, a spell only when no rune fits.'))

    -- the presets by number and name; the box beside it renames the one in use
    local function listPresets()
        head.preset.onOptionChange = nil
        head.preset:clearOptions()
        for index, entry in ipairs(caster.presets) do
            head.preset:addOption(index .. '. ' .. entry.name, index)
        end
        head.preset:setCurrentOptionByData(caster.current, true)
        leftAlign(head.preset)
        head.preset.onOptionChange = function(_, _, data)
            caster.current = data
            save()
            fillCaster()
        end
    end
    listPresets()
    head.preset:setTooltip(tr('A preset is a list of spells and runes: keep one for each hunt and pick the one in use. A key changes it: Options, Hotkeys, Heal Bot.'))
    head.presetName.onTextChange = nil
    head.presetName:setText(preset.name)
    head.presetName:setTooltip(tr('The name of this preset'))
    head.presetName.onTextChange = function(_, text)
        text = text:gsub('^%s+', ''):sub(1, 16)
        preset.name = text ~= '' and text or ('Preset ' .. caster.current)
        save()
    end
    head.presetName.onFocusChange = function(_, focused)
        if not focused then
            listPresets()
        end
    end

    local list = page.rules.list
    list:destroyChildren()
    local spells = HealData.attackSpells(HealData.vocation(player))
    -- an empty list read as "no spell shows up here": its first row is already
    -- open to pick from, and who has no attack spell yet is told the level
    local empty = tr('No attack spell yet: add one below.')
    local reach
    for _, spell in ipairs(spells) do
        reach = math.min(reach or math.huge, spell.level or 0)
    end
    if reach and reach > player:getLevel() then
        empty = tr('The first attack spell of your vocation comes at level %d.', reach)
    elseif reach and #preset.spells > 0 and compact(preset.spells, 'spell') == 0 then
        shown[preset.spells[1]] = true
    end
    addCasterPart(list, tr('Spells, tried from the top'), preset.spells, 'spell', {
        empty = empty,
        add = tr('+ Add spell'),
    }, function(rows, index, used)
        addCasterSpell(rows, preset.spells, index, used, spells)
    end)
    addCasterPart(list, tr('Runes on the target'), preset.runes, 'item', {
        empty = tr('No rune yet: add one below.'),
        add = tr('+ Add rune'),
    }, function(rows, index, used)
        addCasterRune(rows, preset.runes, index, used)
    end)
    local utility = HealData.utilitySpells(HealData.vocation(player))
    addCasterPart(list, tr('Utility, kept going'), preset.utility, 'spell', {
        empty = tr('No utility spell yet: add one below. Haste and magic shield are in Support.'),
        add = tr('+ Add utility'),
        hp = tr('my health %'),
        hpTooltip = tr('Cast only with your own health at this percentage or less. 100: always.'),
    }, function(rows, index, used)
        addCasterUtility(rows, preset.utility, index, used, utility)
    end)
end

-- ---------------------------------------------------------------------------
-- the pages' buttons: how many rules of each are on
-- ---------------------------------------------------------------------------

local function countOn(rules, field)
    local count = 0
    for _, rule in ipairs(rules) do
        if rule.on and (tonumber(rule[field]) or 0) ~= 0 then
            count = count + 1
        end
    end
    return count
end

refreshNav = function()
    if not window or not cfg then
        return
    end
    local function set(name, text, color)
        local label = window.categories[name].count
        label:setText(text)
        label:setColor(color)
    end
    local function number(name, count)
        set(name, count > 0 and tostring(count) or '-', count > 0 and GREEN or GREY)
    end
    number('healing', countOn(cfg.spells, 'spell'))
    number('potions', countOn(cfg.potions, 'item'))
    number('friends', countOn(cfg.friends, 'spell'))
    local support = cfg.support
    local on = 0
    for _, rule in ipairs({ support.shield, support.haste, support.train }) do
        if rule.on and (tonumber(rule.spell) or 0) ~= 0 then
            on = on + 1
        end
    end
    for _, value in ipairs({ support.unshield.on, support.cures, support.food, support.antiIdle }) do
        if value then
            on = on + 1
        end
    end
    number('support', on)
    set('caster', cfg.caster.on and 'ON' or 'OFF', cfg.caster.on and GREEN or GREY)
    set('loot', '', GREY)
end

fill = function()
    local player = g_game.getLocalPlayer()
    if not window or not player or not cfg then
        return
    end
    fillHealing()
    fillPotions()
    fillFriends()
    fillSupport()
    fillCaster()
    fillLoot()
    refreshNav()
end

-- Tibia's "Using one of 37 great health potions..." / "Using the last ...",
-- when the bot, a hotkey or the action bar uses a potion (count before the
-- use, as Tibia shows it), so a hunt does not run out of potions unseen.
-- Off in the Potions page
function usingMessage(id)
    if not cfg or not cfg.support or cfg.support.usingMsg == false then
        return
    end
    local potion = HealData.potion(id)
    local count = potion and HealEngine.potionCount(id) or 0
    if count <= 0 or not modules.game_textmessage then
        return
    end
    local name = potion.name:lower()
    local text
    if count == 1 then
        text = string.format('Using the last %s...', name)
    else
        text = string.format('Using one of %d %ss...', count, name)
    end
    modules.game_textmessage.displayStatusMessage(text)
end

local function refreshCounts()
    if not window or not window:isVisible() then
        return
    end
    for _, widget in ipairs(window.content.potionsPage.section.list:getChildren()) do
        if widget.potionRule then
            showPotion(widget, widget.potionRule.item)
        end
    end
end

local function selectPage(id)
    for _, name in ipairs(PAGES) do
        window.categories[name]:setChecked(name == id)
        window.content[name .. 'Page']:setVisible(name == id)
    end
end

-- ---------------------------------------------------------------------------
-- module
-- ---------------------------------------------------------------------------

updateButton = function()
    if toolbarButton then
        toolbarButton:setOn(HealEngine.isRunning())
        if HealEngine.blockedReason() then
            toolbarButton:setTooltip(tr('Heal Bot (desligado na War Room)'))
        else
            toolbarButton:setTooltip(HealEngine.isRunning() and tr('Heal Bot (on)') or tr('Heal Bot (off)'))
        end
    end
    if modules.game_brevespanel then
        -- (the auto cast works only while the bot runs)
        local casting = HealEngine.isRunning() and cfg ~= nil and cfg.caster.on
        modules.game_brevespanel.setFeatureState('healbot', HealEngine.isRunning() and 'ON' or 'OFF')
        modules.game_brevespanel.setFeatureState('autocast', casting and 'ON' or 'OFF')
    end
end

local function onAction(message)
    if window then
        window.status:setText(message)
    end
end

-- what must not go unseen (a potion that ran out): the red line in the
-- middle of the screen, and the window's own line
local function onAlert(message)
    onAction(message)
    if modules.game_textmessage then
        modules.game_textmessage.displayBroadcastMessage(message)
    end
end

-- a key changed something with the window closed: the status line says what
local function say(message)
    onAction(message)
    if modules.game_textmessage then
        modules.game_textmessage.displayStatusMessage(message)
    end
end

-- the action bar and the hotkeys ask here before an attack spell or a rune:
-- true when the bot keeps it to send as soon as it can (HealEngine.ownKey)
function ownKey(words, runeId, send)
    return cfg ~= nil and HealEngine.ownKey(words, runeId, send)
end

function setRunning(value, keep)
    -- blocked (a war character), every switch answers off; the player is told
    -- when it was his click or key, and nothing is saved
    if value and HealEngine.blockedReason() then
        if not keep then
            say(tr(WAR_TEXT))
        end
        value, keep = false, true
    end
    HealEngine.setRunning(value)
    if cfg and not keep and cfg.running ~= HealEngine.isRunning() then
        cfg.running = HealEngine.isRunning()
        save()
    end
    if window then
        local on = HealEngine.isRunning()
        showPower(window.master, on, on and tr('Heal Bot on') or tr('Heal Bot off'))
    end
    updateButton()
end

-- the keys (Options, Hotkeys, "Heal Bot"): the bot on and off, the caster on
-- and off, the next caster preset that has a rule
function toggleBot()
    if not cfg or not g_game.isOnline() then
        return
    end
    if HealEngine.blockedReason() then
        return say(tr(WAR_TEXT))
    end
    setRunning(not HealEngine.isRunning())
    say(HealEngine.isRunning() and tr('Heal Bot on') or tr('Heal Bot off'))
end

function toggleCaster()
    if not cfg or not g_game.isOnline() then
        return
    end
    if HealEngine.blockedReason() then
        return say(tr(WAR_TEXT))
    end
    setCaster(not cfg.caster.on)
    say(cfg.caster.on and tr('Auto cast on') or tr('Auto cast off'))
end

local function presetInUse(preset)
    for _, rule in ipairs(preset.spells) do
        if (tonumber(rule.spell) or 0) ~= 0 then
            return true
        end
    end
    for _, rule in ipairs(preset.runes) do
        if (tonumber(rule.item) or 0) ~= 0 then
            return true
        end
    end
    return false
end

function nextPreset()
    if not cfg or not g_game.isOnline() then
        return
    end
    if HealEngine.blockedReason() then
        return say(tr(WAR_TEXT))
    end
    local caster = cfg.caster
    local count = #caster.presets
    for step = 1, count do
        local index = (caster.current - 1 + step) % count + 1
        if index == caster.current or presetInUse(caster.presets[index]) then
            caster.current = index
            break
        end
    end
    save()
    if window and window:isVisible() then
        fillCaster()
    end
    say(tr('Auto cast preset: %s', caster.presets[caster.current].name))
end

-- the switch of the auto cast in the Menu Mythos. It casts only while the bot
-- runs, so on turns both on; with no spell or rune chosen yet his page opens
-- for him to choose
local function switchCaster()
    if not cfg or not g_game.isOnline() then
        return
    end
    if HealEngine.blockedReason() then
        return say(tr(WAR_TEXT))
    end
    if HealEngine.isRunning() and cfg.caster.on then
        return setCaster(false)
    end
    setCaster(true)
    setRunning(true)
    if not presetInUse(casterPreset()) then
        modules.game_brevespanel.open('autocast')
    end
end

local keysOn = false

local function registerKeys()
    if keysOn or not Keybind then
        return
    end
    keysOn = true
    -- a failure here never stops the bot
    pcall(function()
        local keys = { [KEY_BOT] = toggleBot, [KEY_CASTER] = toggleCaster, [KEY_PRESET] = nextPreset, [KEY_WINDOW] = toggle }
        for action, callback in pairs(keys) do
            Keybind.new(KEY_CATEGORY, action, '', '')
            Keybind.bind(KEY_CATEGORY, action, { { type = KEY_DOWN, callback = callback } })
        end
    end)
end

local function unregisterKeys()
    if not keysOn then
        return
    end
    keysOn = false
    pcall(function()
        for _, action in ipairs({ KEY_BOT, KEY_CASTER, KEY_PRESET, KEY_WINDOW }) do
            Keybind.delete(KEY_CATEGORY, action)
        end
    end)
end

-- a new level can open a spell or a potion: the lists follow (only when the
-- set of what he can use changes, so an open list is not closed for nothing)
local usableKey
local levelEvent
local function usableNow()
    local player = g_game.getLocalPlayer()
    if not player then
        return ''
    end
    local level = player:getLevel()
    local key = {}
    for _, list in ipairs({ HealData.potions }) do
        for _, entry in ipairs(list) do
            if (entry.level or 0) <= level then
                key[#key + 1] = entry.id
            end
        end
    end
    for _, spell in pairs(SpellInfo.Default) do
        if (spell.level or 0) <= level then
            key[#key + 1] = spell.id
        end
    end
    table.sort(key)
    return table.concat(key, ',')
end

function show()
    if not window or not g_game.isOnline() then
        return
    end
    -- on a war character the window does not open: there is nothing to set
    if HealEngine.blockedReason() then
        say(tr(WAR_TEXT))
        return
    end
    usableKey = usableNow()
    fill()
    window:show()
    window:raise()
    window:focus()
end

function hide()
    if window then
        window:hide()
    end
    save()
end

function toggle()
    if window and window:isVisible() then
        hide()
    else
        show()
    end
end

-- The War Room (modules/game_warroom asks it as the server's state comes,
-- and onGameStart when the client is switching into a war character): the
-- bot off on a war character, for its session, and nothing turns it on.
function setWarLock(on)
    on = on and true or false
    if (HealEngine.blockedReason() ~= nil) == on then
        return
    end
    if on then
        resume = resume or lastOwn
        HealEngine.setBlocked('war')
        setRunning(false, true)
        hide()
    else
        -- (only a wrong guess of onGameStart: the server said it is not one)
        HealEngine.setBlocked(nil)
        setRunning(cfg and cfg.running, true)
    end
end

-- set once the vocation of this session is known: a later change is a
-- promotion in the middle of the game
local vocationKnown = false

local function onGameStart()
    local player = g_game.getLocalPlayer()
    vocationKnown = player ~= nil and (player:getVocation() or 0) ~= 0
    load()
    HealEngine.reset()
    -- switching into a war character: blocked from its first tick, before
    -- the server's state says so
    local war = modules.game_warroom
    if war and war.isWarCharacter and war.isWarCharacter() then
        setWarLock(true)
    end
    setRunning(cfg and cfg.running, true)
    window.status:setText('')
    if not toolbarButton and modules.game_brevespanel then
        toolbarButton = modules.game_brevespanel.addFeature('healbot', toggle)
        if toolbarButton and modules.game_brevespanel.setFeatureToggle then
            modules.game_brevespanel.setFeatureToggle('healbot', function()
                setRunning(not HealEngine.isRunning())
            end)
            modules.game_brevespanel.addFeature('autocast', function()
                show()
                selectPage('caster')
            end)
            modules.game_brevespanel.setFeatureToggle('autocast', switchCaster)
        end
    end
    if not toolbarButton and modules.game_mainpanel then
        toolbarButton = modules.game_mainpanel.addToggleButton('healBotButton', tr('Heal Bot (off)'),
            '/game_healbot/images/button', toggle, false, 22)
    end
    updateButton()
end

-- the vocation arrives after onGameStart, so defaults and the saved rules
-- are checked again once it is known. A promotion later on keeps the bot
-- on or off as the player left it (load() starts it on, as on every login)
local function onVocationChange()
    local promotion = vocationKnown
    local running = HealEngine.isRunning()
    vocationKnown = true
    load()
    if cfg and promotion then
        cfg.running = running
    end
    setRunning(cfg and cfg.running, true)
    if window and window:isVisible() then
        fill()
    end
end

local function onLevelChange()
    if levelEvent then
        return
    end
    levelEvent = scheduleEvent(function()
        levelEvent = nil
        local key = usableNow()
        if key == usableKey then
            return
        end
        usableKey = key
        if window and window:isVisible() then
            fill()
        end
    end, 300)
end

-- someone joins or leaves the party: the target lists follow
local targetsEvent
local function onShieldChange(creature)
    if not window or not window:isVisible() or targetsEvent or not creature:isPlayer() then
        return
    end
    targetsEvent = scheduleEvent(function()
        targetsEvent = nil
        refreshTargets()
    end, 200)
end

local function onGameEnd()
    save()
    if cfg and not HealEngine.blockedReason() then
        lastOwn, resume = { key = characterKey(), running = HealEngine.isRunning() }, nil
    end
    setRunning(false, true)
    -- the block is of the war character's session only
    HealEngine.setBlocked(nil)
    hide()
    cfg = nil
    vocationKnown = false
end

function init()
    window = g_ui.displayUI('healbot')
    window:hide()
    for _, name in ipairs(PAGES) do
        window.categories[name].icon:setImageSource(PAGE_ICONS[name])
        window.categories[name].onClick = function()
            selectPage(name)
        end
    end
    selectPage('healing')

    HealEngine.init(function()
        return cfg
    end, onAction, onAlert)
    registerKeys()
    countEvent = cycleEvent(refreshCounts, 1000)
    connect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
    connect(LocalPlayer, { onVocationChange = onVocationChange, onLevelChange = onLevelChange })
    connect(Creature, { onShieldChange = onShieldChange })
    if g_game.isOnline() then
        onGameStart()
    end
end

function terminate()
    disconnect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
    disconnect(LocalPlayer, { onVocationChange = onVocationChange, onLevelChange = onLevelChange })
    if levelEvent then
        removeEvent(levelEvent)
        levelEvent = nil
    end
    disconnect(Creature, { onShieldChange = onShieldChange })
    save()
    -- the client writes the settings itself as it closes
    if diskEvent then
        removeEvent(diskEvent)
        diskEvent = nil
    end
    HealEngine.terminate()
    unregisterKeys()
    if countEvent then
        removeEvent(countEvent)
        countEvent = nil
    end
    if toolbarButton then
        toolbarButton:destroy()
        toolbarButton = nil
    end
    if window then
        window:destroy()
        window = nil
    end
end
