-- PrizeReel: the strip of prizes that slides and slows down until the prize
-- is under the mark (the owner, 2026-11-30: "tipo do CS, os itens que vão
-- vindo"). The server has already rolled and RECORDED the prize: the strip
-- decides nothing, and anything may end it sooner (Pular, closing).
-- The prize is GIVEN when the strip stops (the owner, 2026-12-06: no spoiler,
-- nothing in the backpack before): PrizeReel.ended(pid) tells the server
-- (extended opcode 159, the server's scripts/lib/pending_prize.lua); finish()
-- says it for `data.pid`. Every animation of a prize says it when it stops or
-- is skipped (game_hunttasks, game_mythos, game_raritybonus, game_bosses);
-- the server gives it by itself a little later if nobody says.
--
-- Used by the Mythos window's Baús (game_mythos) and the task boxes' window
-- (game_taskboxes):
--   local reel = PrizeReel.create({ box = details.reel, strip = details.reel.strip,
--       marker = details.reel.marker, cellStyle = 'ChestCell', iconImage = fn,
--       onFinish = function(data) ... end })
--   reel:show(list)          at rest: what it may give (cells { i, c, t, tip })
--                            (fewer than fill the box: in its middle)
--   reel:spin(list)          the click: the strip runs at once, at full speed,
--                            over the prizes of `list`, until start or stop
--   reel:stop()              no prize came (refused): the strip stands still
--   reel:start(data)         data.strip = { { i, c, t } ... }, data.stop: full
--                            speed, slower and slower, the prize in the middle
--                            and two short pulses in its colour
--   reel:finish()            the "Pular": straight to the prize
--                            (a click on the strip is the same)
--   reel:isRolling(), reel:destroy()
-- A cell style has children `item` (UIItem), `icon` (UIWidget) and `bar`
-- (the tier's colour); the strip is a horizontalBox inside a clipping box.
-- The cells are made once and moved as one (the strip's margin): nothing is
-- rebuilt while it slides (the browser build is slow).

PrizeReel = {}
PrizeReel.__index = PrizeReel

-- the tiers of the prizes, in the grades' colours of the rarity windows:
-- Comum, Communis, Rarus, Praeclarus, Legendarius, Mythicus
PrizeReel.TIER_COLORS = { '#c0c0c0', '#63c08a', '#4f8fe8', '#af78ea', '#e2a443', '#e8e4ff' }

PrizeReel.OPCODE = 159

-- full speed, in cells a millisecond; the pulses of a prize that stopped
local CRUISE = 0.028
local GLIDE_MS, PULSE_MS, PULSES = 260, 420, 2
local SKIP_AFTER_MS = 500

local function channels(hex)
    return tonumber(hex:sub(2, 3), 16), tonumber(hex:sub(4, 5), 16), tonumber(hex:sub(6, 7), 16)
end

-- `share` of the way from one #rrggbb to another
local function blend(from, to, share)
    local r, g, b = channels(from)
    local r2, g2, b2 = channels(to)
    return string.format('#%02x%02x%02x', math.floor(r + (r2 - r) * share), math.floor(g + (g2 - g) * share), math.floor(b + (b2 - b) * share))
end

---The animation of the prize `pid` ended or was skipped: the server gives it.
function PrizeReel.ended(pid)
    pid = tonumber(pid)
    local protocol = g_game.getProtocolGame()
    if pid and protocol then
        protocol:sendExtendedOpcode(PrizeReel.OPCODE, tostring(pid))
    end
end

-- Rarity XP and Hunt Points are no items: the server names them by one
-- (exalted core, gold token) or by an icon. They have one picture each, a
-- purple gem and a green token with a gold star (tools/mythos-art/icons), in
-- every window. So have the four chests and the ten cases monsters drop (tools/
-- mythos-art/chests), named by an item too. nil: draw the item.
local CHESTS = { [2469] = 'simple', [2472] = 'wood', [7160] = 'silver', [24875] = 'gold',
    [60230] = 'wand', [60231] = 'weapon', [60232] = 'distance', [60233] = 'armor', [60234] = 'helmet',
    [60235] = 'legs', [60236] = 'boots', [60237] = 'shield', [60238] = 'mount', [60239] = 'utility', [60241] = 'champion', [60242] = 'eventbox', [60243] = 'eventsilver', [60290] = 'blackhole' }
local CURRENCY = { [37110] = 'rarity_xp', [22721] = 'hunt_points', rarity = 'rarity_xp', points = 'hunt_points', taskshop = 'hunt_points' }
function PrizeReel.picture(itemId, icon, size)
    itemId = tonumber(itemId) or 0
    if CHESTS[itemId] then
        return '/images/mythos/atlas/' .. CHESTS[itemId] .. ((size or 32) > 56 and 80 or size or 32)
    end
    local name = CURRENCY[itemId > 0 and itemId or icon]
    return name and ('/images/mythos/currency/' .. name .. (size or 32)) or nil
end

function PrizeReel.tierColor(tier)
    return PrizeReel.TIER_COLORS[tonumber(tier) or 1] or PrizeReel.TIER_COLORS[1]
end

function PrizeReel.create(options)
    local reel = setmetatable({}, PrizeReel)
    reel.box, reel.strip, reel.marker = options.box, options.strip, options.marker
    reel.cellStyle = options.cellStyle
    reel.cell, reel.gap = options.cell or 46, options.gap or 4
    reel.ms, reel.frameMs = options.ms or 5200, options.frameMs or 25
    -- the rare look of an item of a tier (a shader's name, or nil)
    reel.shaderOf = options.shaderOf
    reel.iconImage = options.iconImage
    reel.onFinish = options.onFinish
    reel.cellColor = options.cellColor or '#2a2a2a'
    reel.rolling = false
    reel.box.onClick = function()
        -- (the second click of a double click on "Abrir" is not a skip)
        if reel.rolling and g_clock.millis() - (reel.askedAt or reel.startedAt) >= SKIP_AFTER_MS then
            reel:finish()
        end
    end
    return reel
end

function PrizeReel:fillCell(cell, itemId, icon, tier)
    -- (a large cell with the large picture, never the small one stretched)
    local picture = PrizeReel.picture(itemId, icon, self.cell >= 64 and 64 or nil)
    local hasItem = not picture and (tonumber(itemId) or 0) > 0
    cell.item:setVisible(hasItem)
    cell.icon:setVisible(not hasItem)
    if hasItem then
        cell.item:setItemId(itemId)
        local item = self.shaderOf and cell.item:getItem()
        if item then
            item:setShader(self.shaderOf(tier) or '')
        end
    elseif picture then
        cell.icon:setImageSource(picture)
    elseif self.iconImage then
        cell.icon:setImageSource(self.iconImage(icon))
    end
    cell.bar:setBackgroundColor(PrizeReel.tierColor(tier))
    cell:setBorderColor('#272727')
    cell:setBackgroundColor(self.cellColor)
    cell:setOpacity(1)
end

-- `count` cells showing, the others kept hidden for the next strip
function PrizeReel:cells(count)
    while self.strip:getChildCount() < count do
        g_ui.createWidget(self.cellStyle, self.strip)
    end
    local cells = self.strip:getChildren()
    for index, cell in ipairs(cells) do
        cell:setVisible(index <= count)
    end
    self.strip:setWidth(count * (self.cell + self.gap))
    return cells
end

function PrizeReel:stopEvents()
    if self.event then
        removeEvent(self.event)
        self.event = nil
    end
end

---At rest: the prizes it may give, in a row from the left.
function PrizeReel:show(list)
    if self.rolling then
        return
    end
    self:stopEvents()
    local cells = self:cells(#list)
    for index, entry in ipairs(list) do
        self:fillCell(cells[index], entry.i, entry.c, entry.t)
        cells[index]:setTooltip(entry.tip or '')
    end
    local wide = #list * (self.cell + self.gap) - self.gap
    self.strip:setMarginLeft(math.max(self.gap, math.floor((self.box:getWidth() - wide) / 2)))
    if self.marker then
        self.marker:setVisible(false)
    end
end

function PrizeReel:isRolling()
    return self.rolling
end

---The strip stops on the prize, now (and onFinish is told).
function PrizeReel:finish()
    if not self.rolling then
        return
    end
    self.rolling = false
    self:stopEvents()
    local data = self.data
    PrizeReel.ended(data.pid)
    if not self.strip:isDestroyed() then
        self.strip:setMarginLeft(-math.floor(self.target + 0.5))
        -- the prize lit, the others back in the dark
        for index, cell in ipairs(self.strip:getChildren()) do
            if index ~= data.stop then
                cell:setOpacity(0.3)
            end
        end
        if self.marker then
            self.marker:setVisible(false)
        end
        self:settle()
    end
    if MythosSound and MythosSound.event and data.prize then
        local tier = tonumber(data.prize.tier) or 1
        if tier >= 6 and MythosSound.play then
            MythosSound.play('bell', 0.9)
        end
        MythosSound.event(tier >= 4 and 'win' or 'plain', 0)
    end
    if self.onFinish then
        self.onFinish(data)
    end
end

-- the prize glides from where the strip stopped to the middle of the box,
-- then its cell pulses in its colour and keeps the border
function PrizeReel:settle()
    local from, started = self.target, g_clock.millis()
    local cell = self.strip:getChildren()[self.data.stop]
    local color = PrizeReel.tierColor(self.data.prize and self.data.prize.tier)
    if cell then
        cell:setBorderColor(color)
    end
    self.event = cycleEvent(function()
        if self.rolling or self.strip:isDestroyed() then
            self:stopEvents()
            return
        end
        local passed = g_clock.millis() - started
        local t = math.min(1, passed / GLIDE_MS)
        self.strip:setMarginLeft(-math.floor(from + (self.middle - from) * (1 - (1 - t) ^ 3) + 0.5))
        local beat = math.min(PULSES, passed / PULSE_MS)
        if cell then
            -- (each pulse weaker than the one before)
            local wave = math.sin(math.pi * (beat % 1)) * (1 - math.floor(beat) / PULSES)
            cell:setBackgroundColor(blend(self.cellColor, color, 0.55 * wave))
        end
        if beat >= PULSES then
            self:stopEvents()
        end
    end, self.frameMs)
end

---The click on "Abrir": the strip runs at once, while the server answers.
function PrizeReel:spin(list)
    self:finish()
    self:stopEvents()
    if #list == 0 then
        return
    end
    local size = self.cell + self.gap
    -- enough cells to run in circles: one turn and the box's width
    local shown = math.ceil(self.box:getWidth() / size) + 1
    local cells = self:cells(#list + shown)
    for index, cell in ipairs(cells) do
        if index <= #list + shown then
            local entry = list[(index - 1) % #list + 1]
            self:fillCell(cell, entry.i, entry.c, entry.t)
            cell:setTooltip('')
        end
    end
    if self.marker then
        self.marker:setVisible(true)
    end
    self.askedAt = g_clock.millis()
    self.event = cycleEvent(function()
        if self.strip:isDestroyed() then
            self:stopEvents()
            return
        end
        local offset = (g_clock.millis() - self.askedAt) * CRUISE * size
        self.strip:setMarginLeft(-math.floor(offset % (#list * size) + 0.5))
    end, self.frameMs)
end

---The server refused: the strip that ran for it stands still.
function PrizeReel:stop()
    if not self.rolling then
        self:stopEvents()
        self.askedAt = nil
    end
end

function PrizeReel:step()
    if not self.rolling or self.strip:isDestroyed() then
        self.rolling = false
        self:stopEvents()
        return
    end
    local t = math.min(1, (g_clock.millis() - self.startedAt) / self.ms)
    -- fast at first, then slower and slower
    local offset = math.floor(self.target * (1 - (1 - t) ^ 4) + 0.5)
    self.strip:setMarginLeft(-offset)
    local under = math.floor((offset + self.box:getWidth() / 2) / (self.cell + self.gap))
    if under ~= self.lastCell then
        self.lastCell = under
        local now = g_clock.millis()
        if now - self.lastTick >= 70 and MythosSound and MythosSound.play then
            self.lastTick = now
            MythosSound.play('tick', 0.35)
        end
    end
    if t >= 1 then
        self:finish()
    end
end

---Slides `data.strip` until cell `data.stop` is under the mark.
function PrizeReel:start(data)
    self:stopEvents()
    local cells = self:cells(#data.strip)
    for index, cell in ipairs(data.strip) do
        self:fillCell(cells[index], cell.i, cell.c, cell.t)
        cells[index]:setTooltip('')
    end
    if self.marker then
        self.marker:setVisible(true)
    end
    -- the prize's cell under the mark, a little off its middle
    self.middle = math.max(0, (data.stop - 1) * (self.cell + self.gap) + self.cell / 2 - self.box:getWidth() / 2)
    self.target = math.max(0, self.middle + math.random(-15, 15))
    self.data = data
    self.startedAt, self.lastCell, self.lastTick = g_clock.millis(), 0, 0
    self.rolling = true
    self.strip:setMarginLeft(0)
    self.event = cycleEvent(function()
        self:step()
    end, self.frameMs)
end

function PrizeReel:destroy()
    self.rolling = false
    self:stopEvents()
end
