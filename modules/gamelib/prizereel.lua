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
-- The Tasks shop (game_hunttasks) and the Mythos window's Baús (game_mythos)
-- each carry a copy of this (startReel/stepReel/finishReel, fillCell,
-- stripCells); the task boxes' window (game_taskboxes) is the first to use
-- this shared piece. Either of the two can adopt it by handing over its own
-- widgets and cell style:
--   local reel = PrizeReel.create({ box = details.reel, strip = details.reel.strip,
--       marker = details.reel.marker, cellStyle = 'ChestCell', iconImage = fn,
--       onFinish = function(data) ... end })
--   reel:show(list)          at rest: what it may give (cells { i, c, t, tip })
--                            (fewer than fill the box: in its middle)
--   reel:start(data)         data.strip = { { i, c, t } ... }, data.stop
--   reel:finish()            the "Pular": straight to the prize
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

---The animation of the prize `pid` ended or was skipped: the server gives it.
function PrizeReel.ended(pid)
    pid = tonumber(pid)
    local protocol = g_game.getProtocolGame()
    if pid and protocol then
        protocol:sendExtendedOpcode(PrizeReel.OPCODE, tostring(pid))
    end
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
    reel.rolling = false
    return reel
end

function PrizeReel:fillCell(cell, itemId, icon, tier)
    local hasItem = (tonumber(itemId) or 0) > 0
    cell.item:setVisible(hasItem)
    cell.icon:setVisible(not hasItem)
    if hasItem then
        cell.item:setItemId(itemId)
        local item = self.shaderOf and cell.item:getItem()
        if item then
            item:setShader(self.shaderOf(tier) or '')
        end
    elseif self.iconImage then
        cell.icon:setImageSource(self.iconImage(icon))
    end
    cell.bar:setBackgroundColor(PrizeReel.tierColor(tier))
    cell:setBorderColor('#272727')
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
            if index == data.stop then
                cell:setBorderColor(PrizeReel.tierColor(data.prize and data.prize.tier))
            else
                cell:setOpacity(0.3)
            end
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

-- the prize glides from where the strip stopped to the middle of the box
function PrizeReel:settle()
    local from, started = self.target, g_clock.millis()
    self.event = cycleEvent(function()
        if self.rolling or self.strip:isDestroyed() then
            return
        end
        local t = math.min(1, (g_clock.millis() - started) / 260)
        self.strip:setMarginLeft(-math.floor(from + (self.middle - from) * (1 - (1 - t) ^ 3) + 0.5))
        if t >= 1 then
            self:stopEvents()
        end
    end, self.frameMs)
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
