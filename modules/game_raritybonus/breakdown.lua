-- Breaking a rare item down for Rarity XP (breakdown.otui): the question with
-- the item, the bonuses that go with it and what it gives, and then the item
-- going up in the light of its grade. Two ways in:
--   the Roulette's button: Forge.dismantle gives the item and what to send
--   the right click on an item of the backpack: `breakAsk` with the place of
--     the item, the server answers what it gives and the item's forge id, and
--     the "yes" sends both back (scripts/rarity/bonus_window.lua, askBreak)
-- The item card, the bonus pictures and the lights are the Roulette's
-- (Forge.kit).

local GONE_MS = 1100 -- from the answer until the window leaves

local box
local yes -- what the "yes" does, once
local closeEvent, askedAt

local function close()
    if closeEvent then
        removeEvent(closeEvent)
        closeEvent = nil
    end
    yes = nil
    if box then
        box:destroy()
        box = nil
    end
end
Forge.closeBreak = close

function breakNo()
    close()
end

function breakYes()
    local go = yes
    if not box or not go then
        return
    end
    yes = nil
    box.yes:setEnabled(false)
    box.no:setEnabled(false)
    go()
    -- (no answer: it does not stay there with both buttons off)
    closeEvent = scheduleEvent(function()
        closeEvent = nil
        close()
    end, 5000)
end

---The question about `entry` (an item of the server's summary); `go`: sends it
function Forge.askBreak(entry, go)
    close()
    local kit = Forge.kit
    local grade = kit.grade(entry.rarity)
    box = g_ui.createWidget('BreakWindow', rootWidget)
    local stage = box.stage
    kit.setItem(stage.hero.box.item, entry)
    stage.hero.glow:setImageColor(grade.color)
    stage.aura:setImageColor(grade.color)
    stage.aura:setOpacity(0.45)
    stage.name:setText(Forge.titleCase(entry.name))
    stage.grade:setText(grade.label)
    stage.grade:setColor(grade.color)
    local bonuses = entry.bonuses or {}
    for _, bonus in ipairs(bonuses) do
        local row = g_ui.createWidget('BreakBonus', box.rows)
        row.icon:setImageSource(kit.bonusIcon(bonus.key, 32))
        row.text:setText(kit.bonusText(bonus, true))
        row.text:setColor(kit.quality(kit.qualityOf(bonus), bonus.perfect)[3])
    end
    box.rows:setHeight(#bonuses * 20)
    box.gain.line.xp:setText(tr('+%s Rarity XP', formatMoney(entry.dismantleXp or 0, '.')))
    box:setHeight(box:getPaddingTop() + 128 + 8 + #bonuses * 20 + 8 + 38 + 12 + 24 + box:getPaddingBottom())
    -- worn before: in red, so the wrong one is not broken
    box.warn:setVisible(entry.used == true)
    if entry.used then
        box:setHeight(box:getHeight() + 22)
    end
    yes = go
    box:raise()
    box:focus()
end

---The server destroyed it (or did not)
function Forge.breakDone(ok, text)
    if closeEvent then
        removeEvent(closeEvent)
        closeEvent = nil
    end
    if not box then
        return
    end
    if not ok then
        close()
        return
    end
    local kit = Forge.kit
    local color = box.stage.aura:getImageColor()
    kit.light(box.stage.burst, color, 1, 900, 1)
    kit.light(box.gain.flash, '#e3c4ff', 0.75, 900, 2)
    kit.animate(box.stage.hero, 420, function(w, t)
        w:setOpacity(1 - t)
    end)
    box.yes:hide()
    box.no:hide()
    for _, row in ipairs(box.rows:getChildren()) do
        row:setOpacity(0.35)
    end
    closeEvent = scheduleEvent(function()
        closeEvent = nil
        close()
    end, GONE_MS)
end

-- ---------------------------------------------------------------------------
-- the right click
-- ---------------------------------------------------------------------------

-- in an open container and rare, by the tag the server sends with it. The
-- depot's and a corpse's are told apart by the server alone
local function mayBreak(item)
    if not item or not item:isItem() then
        return false
    end
    local position = item:getPosition()
    if not position or position.x ~= 0xFFFF or position.y < 0x40 then
        return false
    end
    local grade = ItemsDatabase and ItemsDatabase.getItemRarityGrade(item)
    return grade ~= nil and grade ~= 'unique'
end

local function ask(item)
    local now = g_clock.millis()
    if Forge.busy() or askedAt and now - askedAt < 500 then
        return
    end
    askedAt = now
    local position = item:getPosition()
    Forge.send({ action = 'breakAsk', cid = position.y - 0x40, index = position.z, id = item:getId() })
end

local HOOK = 'raritybreak'

function Forge.addBreakMenu()
    if modules.game_interface and modules.game_interface.addMenuHook then
        modules.game_interface.addMenuHook(HOOK, tr('Break down for Rarity XP'), function(_, lookThing, useThing)
            ask(mayBreak(useThing) and useThing or lookThing)
        end, function(_, lookThing, useThing)
            return mayBreak(useThing) or mayBreak(lookThing)
        end)
    end
end

function Forge.removeBreakMenu()
    if modules.game_interface and modules.game_interface.removeMenuHook then
        modules.game_interface.removeMenuHook(HOOK)
    end
end

---The answers of the right click
function Forge.onBreak(data)
    if data.action == 'breakAsk' then
        local entry = data.item
        if type(entry) ~= 'table' then
            return
        end
        Forge.askBreak(entry, function()
            Forge.send({ action = 'break', cid = data.cid, index = data.index, id = data.id, fid = data.fid, sure = entry.used and true or nil })
        end)
        return
    end
    local text = Forge.messageOf(data)
    Forge.breakDone(data.ok)
    local messages = modules.game_textmessage
    if text and messages then
        if data.ok then
            messages.displayGameMessage(text .. '. ' .. tr('Undo: Roulette, tab Break down.'))
        else
            messages.displayFailureMessage(text)
        end
    end
    -- the Roulette open behind: its list is another now
    local window = Forge.window()
    if data.ok and window and window:isVisible() and not Forge.busy() then
        Forge.send({ action = 'open' })
    end
end
