-- The unique item's find without the client: modules/game_raritybonus/
-- lootfind.lua (drop, card, banner, demo) and modules/game_itemcard/
-- itemcard.lua (a unique's card) over a mock of the client's API: widgets
-- built as plain tables from the modules' .otui files, a clock and an event
-- queue the test steps by hand, tiles and attached effects that count what
-- is on them, the local player, the Portuguese locale from data/locales/pt.lua.
-- From the client's root:
--
--   luajit tools/unique-find-test/lootfind_unique_test.lua
--
-- Ends with "ok (N checks)"; the first broken check stops it with an error.
-- It proves the Lua runs, cleans up and fills the right texts and shaders;
-- how it looks is only seen in the real client (demoUnique).

local ROOT = (arg and arg[0] or ''):match('^(.*)/tools/unique%-find%-test/') or '.'

local checks = 0
local function check(cond, text)
    checks = checks + 1
    if not cond then
        error(text or 'check failed', 2)
    end
end

-- ------------------------------------------------------------------ clock

local now = 0
local events = {} -- event -> { at, fn }
local eventCount = 0

g_clock = { millis = function() return now end }

function scheduleEvent(fn, delay)
    eventCount = eventCount + 1
    local event = { n = eventCount }
    events[event] = { at = now + math.max(0, delay or 0), fn = fn }
    return event
end

function removeEvent(event)
    if event then
        events[event] = nil
    end
end

local function pendingEvents()
    local n = 0
    for _ in pairs(events) do
        n = n + 1
    end
    return n
end

-- moves the clock by `ms`, firing what falls due in order
local function advance(ms)
    local target = now + ms
    while true do
        local event, due
        for e, info in pairs(events) do
            if info.at <= target and (not due or info.at < due.at or (info.at == due.at and e.n < event.n)) then
                event, due = e, info
            end
        end
        if not event then
            break
        end
        events[event] = nil
        now = math.max(now, due.at)
        due.fn()
    end
    now = target
end

-- ------------------------------------------------------------------ otui

-- every style of a file: { base, props, children = { { type, props, children } } }
local styles = {}

local function parseOtui(path)
    local file = assert(io.open(path, 'rb'))
    local text = file:read('*a')
    file:close()
    local stack = {}
    for line in text:gmatch('[^\n]*') do
        local indent, body = line:match('^( *)(.-)%s*$')
        if body ~= '' and not body:match('^//') then
            local depth = #indent / 2
            local name, base = body:match('^([%w_]+) < ([%w_]+)$')
            if depth == 0 and name then
                local style = { type = name, base = base, props = {}, children = {} }
                styles[name] = style
                stack = { [0] = style }
            elseif depth > 0 and body:match('^[%u][%w_]*$') then
                local node = { type = body, props = {}, children = {} }
                local parent = stack[depth - 1]
                table.insert(parent.children, node)
                stack[depth] = node
                for d = depth + 1, #stack do
                    stack[d] = nil
                end
            elseif depth > 0 then
                local key, value = body:match('^([%w%.%-$:!]+):%s*(.*)$')
                local owner = stack[depth - 1]
                if key and owner and owner.props then
                    owner.props[key] = value
                end
            end
        end
    end
end

-- ------------------------------------------------------------------ widgets

local Widget = {}
Widget.__index = Widget
local allWidgets = {}

local function recorder(name)
    return function(self, ...)
        self.calls[#self.calls + 1] = { name, ... }
    end
end
for _, name in ipairs({ 'setPhantom', 'setFocusable', 'fill', 'setImageClip', 'addAnchor', 'removeAnchor',
    'breakAnchors', 'setImageColor', 'setMargin', 'setFont', 'setBorderColor', 'setId', 'moveChildToIndex',
    'setTooltip', 'setTextAlign', 'show', 'hide', 'focus', 'setOn', 'setTextAutoResize' }) do
    Widget[name] = recorder(name)
end

local function newWidget(typeName, parent)
    local w = setmetatable({ type = typeName, calls = {}, children = {}, text = '', opacity = 1, visible = true,
        width = 0, height = 0, margins = { top = 0, left = 0, right = 0 }, destroyed = false }, Widget)
    allWidgets[#allWidgets + 1] = w
    if parent then
        w.parent = parent
        table.insert(parent.children, w)
    end
    return w
end

local function applyProps(w, props)
    for key, value in pairs(props) do
        if key == 'size' then
            local a, b = value:match('(%d+) (%d+)')
            w.width, w.height = tonumber(a), tonumber(b)
        elseif key == 'width' then
            w.width = tonumber(value) or w.width
        elseif key == 'height' then
            w.height = tonumber(value) or w.height
        elseif key == 'margin-top' then
            w.margins.top = tonumber(value) or 0
        elseif key == 'margin-left' then
            w.margins.left = tonumber(value) or 0
        elseif key == 'margin-right' then
            w.margins.right = tonumber(value) or 0
        elseif key == 'visible' then
            w.visible = value ~= 'false'
        elseif key == 'color' then
            w.color = value
        elseif key == 'image-source' then
            w.image = value
        elseif key == 'phantom' then
            w.phantom = value == 'true'
        elseif key == 'focusable' then
            w.focusable = value ~= 'false'
        end
    end
end

local function build(w, node)
    local base = styles[node.type]
    if base and base ~= node then
        build(w, base)
    elseif node.base and styles[node.base] then
        build(w, styles[node.base])
    end
    applyProps(w, node.props)
    for _, childNode in ipairs(node.children) do
        local child = newWidget(childNode.type, w)
        build(child, childNode)
        if childNode.props.id then
            child.id = childNode.props.id
            rawset(w, child.id, child)
        end
    end
end

function Widget:setText(text) self.text = tostring(text) end
function Widget:getText() return self.text end
function Widget:setColor(color) self.color = color end
function Widget:setOpacity(o) self.opacity = o; self.maxOpacity = math.max(self.maxOpacity or 0, o) end
function Widget:getOpacity() return self.opacity end
function Widget:setImageSource(path) self.image = path end
function Widget:getImageSource() return self.image end
function Widget:setBackgroundColor(c) self.background = c end
function Widget:setItem(item) self.item = item end
function Widget:getItem() return self.item end
function Widget:setItemId(id) self.item = Item.create(id, 1) end
function Widget:setVisible(v) self.visible = v and true or false end
function Widget:isVisible() return self.visible end
function Widget:setMarginTop(m) self.margins.top = m end
function Widget:setMarginLeft(m) self.margins.left = m end
function Widget:setMarginRight(m) self.margins.right = m end
function Widget:getMarginLeft() return self.margins.left end
function Widget:getMarginRight() return self.margins.right end
function Widget:getPaddingLeft() return 10 end
function Widget:getPaddingRight() return 10 end
function Widget:setHeight(h) self.height = h end
function Widget:getHeight() return self.height end
function Widget:setWidth(w) self.width = w end
function Widget:getWidth() return self.width end
function Widget:setSize(size) self.width, self.height = size.width, size.height end
function Widget:setPosition(pos) self.pos = pos end
function Widget:getPosition() return self.pos or { x = 0, y = 0 } end
function Widget:getY() return (self.pos or { y = 0 }).y end
function Widget:getRect() return { x = 0, y = 0, width = 800, height = 600 } end
function Widget:getVisibleDimension() return { width = 15, height = 11 } end
function Widget:isDestroyed() return self.destroyed end
function Widget:isHovered() return false end
function Widget:isVirtual() return true end
function Widget:raise() self.raised = (self.raised or 0) + 1 end
function Widget:getChildCount() return #self.children end
function Widget:getChildById(id) return rawget(self, id) end
function Widget:recursiveGetChildById(id)
    if id == 'backpack' then
        self.backpackSlot = self.backpackSlot or newWidget('UIItem', nil)
        return self.backpackSlot
    end
end
-- the text's size: 6 px a glyph (the longest line), 14 px a line
function Widget:getTextSize()
    local longest, lines = 0, 0
    for line in (self.text .. '\n'):gmatch('([^\n]*)\n') do
        longest = math.max(longest, #line)
        lines = lines + 1
    end
    return { width = longest * 6, height = lines * 14 }
end
function Widget:destroy()
    if self.destroyed then
        error('destroyed twice: ' .. self.type, 2)
    end
    self.destroyed = true
    for _, child in ipairs(self.children) do
        if not child.destroyed then
            child:destroy()
        end
    end
end
function Widget:destroyChildren()
    for _, child in ipairs(self.children) do
        if not child.destroyed then
            child:destroy()
        end
    end
end

g_ui = {
    createWidget = function(style, parent)
        local w = newWidget(style, parent)
        local node = styles[style]
        if node then
            build(w, node)
        elseif style ~= 'UIWidget' and style ~= 'UIItem' and style ~= 'Label' then
            error('no style ' .. style, 2)
        end
        return w
    end,
    importStyle = function() end,
    getDraggingWidget = function() return nil end,
}

rootWidget = newWidget('root', nil)
rootWidget.width, rootWidget.height = 1280, 800
local mapPanel = newWidget('gameMapPanel', rootWidget)

local function widgetsOf(style, alive)
    local out = {}
    for _, w in ipairs(allWidgets) do
        if w.type == style and (not alive or not w.destroyed) then
            out[#out + 1] = w
        end
    end
    return out
end

-- ------------------------------------------------------------------ items

local itemMeta = {}
local function newItem(id)
    local proxy = newproxy(true)
    local data = { id = id, tooltip = '' }
    local mt = getmetatable(proxy)
    mt.__index = {
        getId = function() return data.id end,
        setTooltip = function(_, t) data.tooltip = t end,
        getTooltip = function() return data.tooltip end,
        setShader = function(_, s) data.shader = s end,
        getShader = function() return data.shader end,
        getCountOrSubType = function() return 1 end,
        isItem = function() return true end,
    }
    itemMeta[proxy] = data
    return proxy
end
Item = { create = function(id) return newItem(id) end }

-- ------------------------------------------------------------------ map

local tiles = {}
local Tile = {}
Tile.__index = Tile
function Tile:attachEffect(effect)
    self.attached[effect] = true
end
function Tile:detachEffect(effect)
    self.attached[effect] = nil
end
function Tile:getAttachedEffectById(id)
    for effect in pairs(self.attached) do
        if effect:getId() == id then
            return effect
        end
    end
end
function Tile:getTopUseThing()
    return self.corpse
end
local function attachedCount()
    local n = 0
    for _, tile in pairs(tiles) do
        for _ in pairs(tile.attached) do
            n = n + 1
        end
    end
    return n
end

g_map = {
    getTile = function(pos)
        local key = pos.x .. ':' .. pos.y .. ':' .. pos.z
        tiles[key] = tiles[key] or setmetatable({ attached = {} }, Tile)
        return tiles[key]
    end,
    getCreatureById = function(id)
        if id == 1001 then
            return g_game.getLocalPlayer()
        end
    end,
}
ThingCategoryItem = 0
g_things = {
    getThingType = function(id)
        if id == 4000 then
            return { getWidth = function() return 2 end, getHeight = function() return 2 end }
        end
    end,
}

-- the effects: what was registered and, for each copy, its peak opacity
local registered = {}
local effects = {}
local Effect = {}
Effect.__index = Effect
function Effect:getId() return self.id end
function Effect:setSize(size) self.size = size end
function Effect:setOffset(x, y) self.offset = { x, y } end
function Effect:setOpacity(o) self.opacity = o; self.peak = math.max(self.peak or 0, o) end
for _, name in ipairs({ 'setPermanent', 'setOnTop', 'setDrawOrder', 'setLight' }) do
    Effect[name] = function(self, v) self[name] = v end
end
g_attachedEffects = {
    remove = function(id) registered[id] = nil end,
    registerByImage = function(id, name, path)
        local effect = setmetatable({ id = id, name = name, path = path }, Effect)
        registered[id] = effect
        return effect
    end,
    getById = function(id)
        local base = registered[id]
        if not base then
            return nil
        end
        local effect = setmetatable({ id = id, name = base.name, path = base.path }, Effect)
        effects[#effects + 1] = effect
        return effect
    end,
}

-- the peak opacity of the copies of a layer ("Loot unicus rasgo") made since `from`
local function peakOf(name, from)
    local peak = 0
    for i = from or 1, #effects do
        if effects[i].name == name then
            peak = math.max(peak, effects[i].peak or 0)
        end
    end
    return peak
end

-- ------------------------------------------------------------------ game

local player = {
    getId = function() return 1001 end,
    getPosition = function() return { x = 100, y = 100, z = 7 } end,
    getName = function() return 'Tester' end,
    getLevel = function() return 100 end,
    getMagicLevel = function() return 10 end,
}
g_game = {
    getLocalPlayer = function() return player end,
    getContainers = function() return {} end,
    isOnline = function() return true end,
    getProtocolGame = function() return nil end,
}
g_settings = { getString = function(_, default) return default end, set = function() end,
    getNumber = function(_, default) return default end }
g_logger = { warnings = {} }
function g_logger.warning(text) g_logger.warnings[#g_logger.warnings + 1] = text end
function g_logger.error(text) g_logger.warnings[#g_logger.warnings + 1] = text end
g_effects = { fadeIn = function() end, fadeOut = function() end, cancelFade = function() end }
g_window = { getMousePosition = function() return { x = 300, y = 300 } end }
g_mouse = { isPressed = function() return false end }
function connect() end
function disconnect() end
Container, LocalPlayer = {}, {}
AnchorTop, AnchorLeft, AnchorRight, AnchorBottom, AnchorVerticalCenter = 1, 2, 3, 4, 5
TextColors = {}

local opcodes = {}
ProtocolGame = {
    registerExtendedJSONOpcode = function(op, fn) opcodes[op] = fn end,
    unregisterExtendedJSONOpcode = function(op) opcodes[op] = nil end,
}

-- the locale: Portuguese from data/locales/pt.lua, or English
local ptLocale
local localeName = 'pt'
modules = {
    client_locales = {
        installLocale = function(locale) ptLocale = locale end,
        getCurrentLocale = function() return { name = localeName } end,
    },
    game_interface = {
        getMapPanel = function() return mapPanel end,
        getRootPanel = function() return rootWidget end,
    },
}
dofile(ROOT .. '/data/locales/pt.lua')
check(ptLocale and ptLocale.translation, 'pt.lua installs its locale')

function tr(text, ...)
    local translation = localeName == 'pt' and ptLocale.translation[text] or text
    if select('#', ...) > 0 then
        return string.format(translation, ...)
    end
    return translation
end

local sounds = {}
MythosSound = { event = function(name) sounds[#sounds + 1] = name end }

local reviving = {}
function reviveActiveAt(key) return reviving[key] == true end

-- ------------------------------------------------------------------ load

dofile(ROOT .. '/modules/gamelib/items.lua')
parseOtui(ROOT .. '/modules/game_raritybonus/lootfind.otui')
parseOtui(ROOT .. '/modules/game_itemcard/itemcard.otui')
dofile(ROOT .. '/modules/game_raritybonus/lootfind.lua')

local function latin1(text)
    return (text:gsub('[\194\195][\128-\191]', function(pair)
        local a, b = pair:byte(1, 2)
        return string.char((a - 194) * 64 + b)
    end))
end

-- ------------------------------------------------------------------ the art

registerLootTextures()
local base = 3100
check(registered[base + 61] and registered[base + 61].path:find('loot_unicus_chao$'), 'unicus floor registered')
check(registered[base + 65] and registered[base + 65].path:find('loot_unicus_rasgo$'), 'the tear registered')
check(registered[base + 66] and registered[base + 66].path:find('loot_unicus_onda$'), 'the wave registered')
check(registered[base + 67] and registered[base + 67].path:find('loot_unicus_onda$'), 'the second wave: the same picture')
check(registered[base + 66].setOnTop == false and registered[base + 66].setDrawOrder == 1, 'the wave lies on the floor')
check(registered[base + 65].setOnTop == true, 'the tear over the creatures')
check(registered[base + 55] == nil and registered[base + 15] == nil, 'no grade gets the unique layers')
check(registered[base + 54] and registered[base + 54].path:find('loot_mythicus_coleta$'), 'the grades keep theirs')
for id, effect in pairs(registered) do
    local file = ROOT .. effect.path:gsub('^/game_raritybonus', '/modules/game_raritybonus') .. '.png'
    local f = io.open(file, 'rb')
    check(f ~= nil, 'art missing: ' .. file)
    f:close()
end

-- ------------------------------------------------------------------ the demo: the finder

local effectsFrom = #effects + 1
local dropId = demoUnique('brasa_viva')
check(dropId, 'the demo runs')
check(sounds[1] == 'win', 'the tear has its sound')
local dims = widgetsOf('LootFindDim')
check(#dims == 1 and dims[1].parent == mapPanel, 'the finder\'s map darkens (over the map)')
check(dims[1].phantom == true and dims[1].focusable == false, 'the dark never takes a click or the focus')
local cards = widgetsOf('LootFindUniqueCard')
check(#cards == 1, 'the unique\'s own card')
local card = cards[1]

advance(150)
check(peakOf('Loot unicus rasgo', effectsFrom) > .9, 'the tear flashes')
advance(250)
check(dims[1].maxOpacity > .4, 'the dark falls')
check(#widgetsOf('LootFindBanner', true) == 1, 'the banner comes after a moment')
advance(450)
check(dims[1].destroyed, 'the dark lifts after 0.7 s')
check(peakOf('Loot unicus onda', effectsFrom) > .6, 'the first wave runs')
advance(800)
check(peakOf('Loot unicus onda2', effectsFrom) > .3 and peakOf('Loot unicus onda2', effectsFrom) < .6, 'the second wave, fainter')
check(peakOf('Loot unicus feixe', effectsFrom) > .8, 'the beam stands')
check(peakOf('Loot unicus gema', effectsFrom) > .5, 'the gem waits over the corpse')
check(card.opacity > .9, 'the card is in')

-- the heart: the beam's opacity goes up and down while it stands
local beam
for i = effectsFrom, #effects do
    if effects[i].name == 'Loot unicus feixe' then
        beam = effects[i]
    end
end
local low, high = 1, 0
for _ = 1, 50 do
    advance(30)
    low, high = math.min(low, beam.opacity), math.max(high, beam.opacity)
end
check(high - low > .2, 'the beam beats (' .. low .. ' to ' .. high .. ')')

-- the card's texts (pt)
check(card.icon.item and itemMeta[card.icon.item].shader == 'Unique - brasa_viva', 'the card\'s icon in the unique\'s shader')
check(itemMeta[card.icon.item].tooltip:find('^#rarity:mythic\n#unique:brasa_viva'), 'the icon reads as a unique')
check(card.icon.rarityFrame and card.icon.rarityFrame.visible, 'the unique\'s frame')
local clip
for _, call in ipairs(card.icon.rarityFrame.calls) do
    if call[1] == 'setImageClip' then
        clip = call[2]
    end
end
check(clip and clip.x == 5 * 34, 'the frame is the sixth (' .. tostring(clip and clip.x) .. ')')
check(card.name.text == 'Brasa Viva' and card.name.color == '#ff6a2c', 'the name in the unique\'s colour')
check(card.sub.text == 'Item \250nico  \183  Fire Sword', 'the subtitle: ' .. card.sub.text)
check(card.image:find('skin_unicus$'), 'the unique\'s skin')
check(card.effect.text:find('at\233 4') and card.effect.text:find('\n'), 'the effect in Portuguese, wrapped: ' .. card.effect.text)
check(not card.effect.text:find('[\194\195][\128-\191]'), 'no UTF-8 left in the effect')
check(card.lore.text:sub(1, 8) == '"Forjada' and card.lore.color == '#909090', 'the lore, muted, between quotes')
check(card.destination.text == 'No corpo, dispon\237vel para saque', 'the destination: ' .. card.destination.text)
check(card.height > 156, 'the card grows for its texts (' .. card.height .. ')')
check(card.effect.margins.top >= 86 + 34, 'the effect under the bonuses')
check(card.lore.margins.top >= card.effect.margins.top + card.effect.height, 'the lore under the effect')
check(card.dot.margins.top < card.height and card.dot.margins.top > card.lore.margins.top, 'the destination last')
for _, line in ipairs((function()
    local lines = {}
    for l in card.effect.text:gmatch('[^\n]+') do lines[#lines + 1] = l end
    return lines
end)()) do
    check(#line * 6 <= 320, 'an effect line fits the card: ' .. line)
end

-- the banner
local banner = widgetsOf('LootFindBanner', true)[1]
check(banner.title.text == 'UM ITEM \218NICO FOI ENCONTRADO', 'the banner\'s title: ' .. banner.title.text)
check(banner.line.text == 'Tester encontrou Brasa Viva', 'the banner\'s line: ' .. banner.line.text)
check(banner.image:find('skin_unicus$'), 'the banner\'s skin')
check(not banner.star.visible and banner.icon.visible, 'the item where the star goes')
check(itemMeta[banner.icon.item].shader == 'Unique - brasa_viva', 'the banner\'s item in its shader')

-- the finder loots it at 7 s: the comet, and the card says where it went
local cometFrom = #effects + 1
advance(7000 - now + 100)
check(card.destination.text == 'Recebido na mochila', 'looted: ' .. card.destination.text)
advance(600)
check(peakOf('Loot unicus coleta', cometFrom) > .5, 'the comet flies to the finder')
check(rootWidget.backpackSlot and #rootWidget.backpackSlot.children == 1, 'the backpack slot glows')
advance(1500)
check(card.destroyed, 'the card leaves after about 9 s')
check(#widgetsOf('LootFindBanner', true) == 0, 'the banner left')
check(attachedCount() == 0, 'nothing left on the map: ' .. attachedCount())
check(pendingEvents() == 0, 'no event left after the moment: ' .. pendingEvents())

-- ------------------------------------------------------------------ a spectator, a quiet gem, a 2x2 corpse, a revive

sounds = {}
local dimsBefore = #widgetsOf('LootFindDim')
showLootDrop({ action = 'drop', id = 50, x = 103, y = 100, z = 7, grade = 'unique', marker = true, picked = false, finder = 2002 })
check(#widgetsOf('LootFindDim') == dimsBefore, 'a spectator\'s map does not darken')
check(sounds[1] == 'win', 'a spectator hears it')
-- the gem sent again for someone who came later: nothing restarts
showLootDrop({ action = 'drop', id = 50, x = 103, y = 100, z = 7, grade = 'unique', marker = true, quiet = true, finder = 2002 })
check(#sounds == 1, 'a quiet copy makes no sound')
advance(2000)
-- someone else took it, off screen: the gem goes
removeLootDrop({ action = 'dropgone', id = 50, taken = 2002, takenBy = 'Ayla' })
advance(100)
check(attachedCount() == 0, 'dropgone clears the unique')

-- a quiet unique (came into view later): only the gem
sounds = {}
local quietFrom = #effects + 1
showLootDrop({ action = 'drop', id = 51, x = 104, y = 100, z = 7, grade = 'unique', marker = true, quiet = true, finder = 1001 })
advance(300)
check(#sounds == 0 and #widgetsOf('LootFindDim') == dimsBefore, 'a quiet drop: no sound, no dark')
check(peakOf('Loot unicus rasgo', quietFrom) == 0 and peakOf('Loot unicus feixe', quietFrom) == 0, 'a quiet drop: no tear, no beam')
check(peakOf('Loot unicus gema', quietFrom) > .5, 'a quiet drop: the gem')
-- the corpse dragged to the next tile
moveLootDrop({ action = 'dropmove', id = 51, x = 105, y = 100, z = 7 })
advance(100)
check(next(g_map.getTile({ x = 104, y = 100, z = 7 }).attached) == nil, 'the gem left the old tile')
check(next(g_map.getTile({ x = 105, y = 100, z = 7 }).attached) ~= nil, 'the gem is on the new tile')

-- a 2x2 corpse rising as a rare monster: its floor is the revive's
local tile = g_map.getTile({ x = 110, y = 110, z = 7 })
tile.corpse = { isItem = function() return true end, getId = function() return 4000 end }
reviving['110:110:7'] = true
local reviveFrom = #effects + 1
showLootDrop({ action = 'drop', id = 52, x = 110, y = 110, z = 7, grade = 'unique', marker = true, finder = 2002 })
advance(1500)
check(peakOf('Loot unicus chao', reviveFrom) == 0 and peakOf('Loot unicus onda', reviveFrom) == 0, 'a revive keeps its own floor')
check(peakOf('Loot unicus feixe', reviveFrom) > .5, 'the beam rises over a revive')
local offset
for i = reviveFrom, #effects do
    if effects[i].name == 'Loot unicus gema' then
        offset = effects[i].offset
    end
end
check(offset, 'the gem over the 2x2 corpse')
reviving['110:110:7'] = nil

-- a sound that fails never breaks the drop
MythosSound = { event = function() error('no such file') end }
showLootDrop({ action = 'drop', id = 53, x = 111, y = 110, z = 7, grade = 'unique', marker = false, finder = 1001 })
MythosSound = { event = function(name) sounds[#sounds + 1] = name end }
advance(7000)
check(next(g_map.getTile({ x = 111, y = 110, z = 7 }).attached) == nil, 'an unmarked unique leaves when its moment ends')

-- ------------------------------------------------------------------ a long effect in English

localeName = 'en'
local long = {
    key = 'olho_da_mare', name = 'Olho da Mar\195\169', base = 'crystal ring', shader = 'Unique - olho_da_mare',
    effect = { pt = 'x', en = string.rep('When the tide turns, every spell you cast leaves a pool of cold water under the target. ', 6) },
    lore = { pt = 'y', en = 'The sea gives back what it takes, but never in the same shape it took it, and never to the same hands.' },
}
showLootCard({ action = 'find', grade = 'unique', rank = 6, gradeName = 'Unicus', name = long.name, clientId = 3007,
    bonuses = { { label = 'Magic Level', value = 3 }, { label = 'Ice Damage', value = 12, unit = '%' } },
    state = 'backpack', dropId = 60, unique = long })
local enCard = widgetsOf('LootFindUniqueCard', true)
enCard = enCard[#enCard]
check(enCard.name.text == 'Olho da Mar\233', 'a UTF-8 name in Latin-1, as written: ' .. enCard.name.text)
check(enCard.sub.text == 'Unique item  \183  Crystal Ring', 'the English subtitle: ' .. enCard.sub.text)
local _, effectLines = enCard.effect.text:gsub('\n', '')
check(effectLines + 1 == 6 and enCard.effect.text:sub(-3) == '...', 'a long effect: six lines, cut')
check(enCard.effect.height == 6 * 14, 'the effect\'s height')
check(enCard.lore.text:find('^"The sea') and enCard.lore.text:find('"$'), 'the English lore between quotes')
check(enCard.destination.text == 'In your backpack', 'the English destination')
check(enCard.height >= 86 + 17 + 6 + 6 * 14 + 5 + 2 * 14 + 20, 'the card as tall as its texts (' .. enCard.height .. ')')
for l in (enCard.effect.text .. '\n' .. enCard.lore.text):gmatch('[^\n]+') do
    check(#l * 6 <= 320, 'a line fits: ' .. l)
end

-- a unique outranks every grade: two Mythicus cards after it, it stays
showLootCard({ action = 'find', grade = 'mythic', rank = 5, gradeName = 'Mythicus', name = 'magic sword', clientId = 3288, bonuses = {}, state = 'corpse', dropId = 61 })
showLootCard({ action = 'find', grade = 'mythic', rank = 5, gradeName = 'Mythicus', name = 'magic sword', clientId = 3288, bonuses = {}, state = 'corpse', dropId = 62 })
check(not enCard.destroyed, 'the unique\'s card outranks two Mythicus')

-- ------------------------------------------------------------------ the Mythicus as before

localeName = 'pt'
local mythFrom = #effects + 1
sounds = {}
showLootDrop({ action = 'drop', id = 70, x = 120, y = 100, z = 7, grade = 'mythic', marker = true, picked = false, finder = 1001 })
check(#sounds == 0, 'a Mythicus drop as before: no sound of the unique')
advance(1000)
check(peakOf('Loot mythicus feixe', mythFrom) > .5, 'the Mythicus beam')
check(peakOf('Loot unicus rasgo', mythFrom) == 0, 'no tear for a Mythicus')
showLootCard({ action = 'find', grade = 'mythic', rank = 5, gradeName = 'Mythicus', name = 'warlord sword', clientId = 3296,
    bonuses = { { label = 'Attack', value = 4 } }, elements = { 'Sacer' }, state = 'corpse', dropId = 70 })
local mythCards = widgetsOf('LootFindCard', true)
local mythCard = mythCards[#mythCards]
check(mythCard.grade.text == 'MYTHICUS V', 'the grade label')
check(itemMeta[mythCard.icon.item].shader == 'Rarity - Mythic', 'the grade\'s shader')
check(itemMeta[mythCard.icon.item].tooltip == '#rarity:mythic\n#elements:Sacer', 'the grade\'s tooltip')
check(mythCard.name.text == 'Warlord Sword', 'the name')
showLootBanner({ action = 'banner', finder = 'Ayla', name = 'warlord sword', clientId = 3296 })
-- the banner of the unique above may still be up: wait for the queue
advance(8000)
local mythBanner
for _, w in ipairs(widgetsOf('LootFindBanner')) do
    if w.title.text == 'UM ACHADO MYTHICUS' then
        mythBanner = w
    end
end
check(mythBanner, 'the Mythicus banner as before')
check(mythBanner.star.visible and not mythBanner.icon.visible, 'the Mythicus banner keeps its star')
check(mythBanner.line.text == 'Ayla encontrou Warlord Sword', 'the Mythicus line')
check(mythBanner.image:find('skin_mythicus$'), 'the Mythicus skin')

-- ------------------------------------------------------------------ the item card (game_itemcard)

dofile(ROOT .. '/modules/game_itemcard/itemcard.lua')
init()
check(opcodes[128], 'the item card listens')
local uniqueTable = {
    key = 'brasa_viva', name = 'Brasa Viva', base = 'fire sword', shader = 'Unique - brasa_viva',
    effect = { pt = 'Cada golpe deixa uma brasa no alvo; a terceira explode em fogo ao redor dele e cura voc\195\170.', en = 'Every hit leaves an ember.' },
    lore = { pt = 'Forjada no cora\195\167\195\163o de um vulc\195\163o.', en = 'Forged in a volcano.' },
}
opcodes[128](nil, 128, { action = 'card', mode = 'look', card = {
    id = 3280, name = 'Brasa Viva', stats = { { label = 'Attack', value = '24 fire' } },
    rarity = { grade = 'unique', gradeName = 'Unicus', tags = { 'Igneus' },
        bonuses = { { text = '+18% Fire Damage' }, { text = '+8% Critical Hit Chance' } },
        finder = { name = 'Tester', date = '21/12/2026' }, unique = uniqueTable },
} })
check(#g_logger.warnings == 0, 'the item card fills without error: ' .. tostring(g_logger.warnings[1]))
local itemCards = widgetsOf('ItemCard', true)
check(#itemCards == 1, 'the item card is on screen')
local ic = itemCards[1]
local header = widgetsOf('ItemCardHeader', true)[1]
check(itemMeta[header.slot.item].shader == 'Unique - brasa_viva', 'the item card\'s icon in the unique\'s shader')
check(itemMeta[header.slot.item].tooltip:find('#unique:brasa_viva'), 'its tooltip names the unique')
check(header.name.color == '#ff6a2c', 'the item card\'s name in the unique\'s colour')
local gradeLabel = widgetsOf('ItemCardGrade', true)[1]
check(gradeLabel.text == 'UNICUS' and gradeLabel.color == '#ff6a2c', 'UNICUS where the grade goes')
local accent = widgetsOf('ItemCardAccent', true)[1]
check(accent.background == '#ff6a2c', 'the accent of the unique')
local sectionTitles = {}
for _, s in ipairs(widgetsOf('ItemCardSection', true)) do
    sectionTitles[#sectionTitles + 1] = s.title.text
end
local joined = table.concat(sectionTitles, '|')
check(joined:find('Efeito \250nico', 1, true), 'the "Efeito unico" section: ' .. joined)
local effectLine, loreLine
for _, l in ipairs(widgetsOf('ItemCardLine', true)) do
    if l.text:find('^Cada golpe') then
        effectLine = l
    elseif l.text:find('^"Forjada') then
        loreLine = l
    end
end
check(effectLine and effectLine.text:find('voc\234'), 'the effect in Latin-1')
check(loreLine and loreLine.color == '#909090' and loreLine.text:find('"$'), 'the lore muted, between quotes')
-- the order: bonuses' section, the effect's, then the details
local order = {}
for _, child in ipairs(ic.children) do
    order[#order + 1] = child.type
end
local orderText = table.concat(order, ',')
check(orderText:find('ItemCardSection,ItemCardBonus.-ItemCardSection,ItemCardLine,ItemCardLine'), 'the effect after the bonuses: ' .. orderText)

-- a grade's item card keeps no shader, as before
opcodes[128](nil, 128, { action = 'card', mode = 'look', card = {
    id = 3296, name = 'warlord sword', rarity = { grade = 'mythic', bonuses = { { text = '+4 Attack' } } } } })
header = widgetsOf('ItemCardHeader', true)[1]
check(itemMeta[header.slot.item].shader == nil, 'a grade\'s card sets no shader')
terminate()

-- ------------------------------------------------------------------ logout

clearLootFinds()
check(attachedCount() == 0, 'logout leaves nothing on the map')
check(pendingEvents() == 0, 'logout leaves no event: ' .. pendingEvents())
for _, style in ipairs({ 'LootFindUniqueCard', 'LootFindCard', 'LootFindBanner', 'LootFindDim', 'ItemCard' }) do
    check(#widgetsOf(style, true) == 0, style .. ' left on screen')
end
-- a demo cut short by the logout: its later steps never come
demoUnique('brasa_viva')
advance(100)
clearLootFinds()
advance(10000)
check(pendingEvents() == 0 and attachedCount() == 0, 'a demo cut by the logout stays cut')
check(#widgetsOf('LootFindBanner', true) == 0, 'no banner after the logout')
unregisterLootTextures()
check(next(registered) == nil, 'every texture unregistered')

print(string.format('ok (%d checks)', checks))
