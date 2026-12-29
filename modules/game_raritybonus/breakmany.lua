-- The Roulette's tab "Break down" (breakmany.otui): the rare items of the
-- backpack and of the loot pouch, to tick and break down at once. Nothing is
-- ticked at first; the grade buttons skip what is locked and what the player
-- has worn. The padlock keeps an item out of every break and of Gersao's rare
-- sale; "Undo" brings the last ones back for ten minutes. The list is the
-- server's (scripts/rarity/break_many.lua), which looks at each item again.
-- Also the padlock's right click, on an item of a bag or worn.

local ORDER = { uncommon = 1, rare = 2, epic = 3, legendary = 4, mythic = 5 }
local GRADES = { 'uncommon', 'rare', 'epic', 'legendary', 'mythic' }
local ROOM = 316 - (6 + 16 + 4 + 36 + 7) - (46 + 6 + 18 + 6 + 6) -- of a name

local page
local token, items = 0, {}
local ticked = {} -- ref -> true
local rows = {} -- ref -> row
local place = 'all' -- 'all', 'bag' or 'pouch'
local undoUntil, undoCount, undoEvent
local waiting, retryEvent, tries -- the request with no answer yet
local confirmBox
local changed -- something was broken, brought back or locked here: the other tabs' list is old

Forge.many = {}

local function ask(request)
    waiting, tries = request, 0
    -- (an undo clicked before the list came was lost)
    if page and not page:isDestroyed() then
        page.undoButton:setEnabled(false)
    end
    Forge.send(request)
end

local function closeConfirm()
    if confirmBox then
        confirmBox:destroy()
        confirmBox = nil
    end
end
Forge.many.closeConfirm = closeConfirm

local function inPlace(entry)
    return place == 'all' or (place == 'pouch') == (entry.pouch == true)
end

-- what the grade buttons may tick
local function easy(entry)
    return not entry.keep and not entry.used
end

local function tickedList()
    local list = {}
    for _, entry in ipairs(items) do
        if ticked[entry.ref] and not entry.keep then
            list[#list + 1] = entry
        end
    end
    return list
end

local function fillTotal()
    local list, xp = tickedList(), 0
    for _, entry in ipairs(list) do
        xp = xp + (tonumber(entry.xp) or 0)
    end
    page.total:setText(#list == 0 and tr('Tick the items to break down.') or trNumbers('+%d Rarity XP', xp))
    page.total:setColor(#list == 0 and '#909090' or '#d9b0ff')
    page.go:setEnabled(#list > 0)
    page.go:setText(#list == 0 and tr('Break down') or #list == 1 and tr('Break down 1 item') or tr('Break down %d items', #list))
end

local function fillRow(row, entry)
    row:setOn(ticked[entry.ref] == true and not entry.keep)
    row.pick:setChecked(ticked[entry.ref] == true and not entry.keep)
    row.pick:setVisible(not entry.keep)
    row.lock:setChecked(entry.keep == true)
    row.lock:setTooltip(entry.keep and tr('Locked: it cannot be broken down nor sold to Gersao. Click to unlock.')
        or tr('Lock this item: it cannot be broken down nor sold to Gersao.'))
    row.slot:setOpacity(entry.keep and 0.5 or 1)
    row.name:setOpacity(entry.keep and 0.6 or 1)
    if entry.keep then
        row.info:setText(tr('Locked item'))
        row.info:setColor('#e2a443')
    elseif entry.used then
        row.info:setText(tr('You have worn this item'))
        row.info:setColor('#ff6b6b')
    else
        row.info:setText(row.bonuses)
        row.info:setColor(entry.perfect and '#ffd84a' or '#909090')
    end
end

local function refill()
    for _, entry in ipairs(items) do
        local row = rows[entry.ref]
        if row then
            fillRow(row, entry)
        end
    end
    fillTotal()
end

local function toggle(entry)
    if entry.keep then
        Forge.setStatus(tr('Locked: unlock it first.'), '#e2a443')
        return
    end
    ticked[entry.ref] = not ticked[entry.ref] or nil
    fillRow(rows[entry.ref], entry)
    fillTotal()
end

-- every item of a grade that is neither locked nor worn before, or none if
-- they all are already
local function tickGrade(key)
    local all = true
    for _, entry in ipairs(items) do
        if entry.rarity == key and inPlace(entry) and easy(entry) and not ticked[entry.ref] then
            all = false
        end
    end
    for _, entry in ipairs(items) do
        if entry.rarity == key and inPlace(entry) and easy(entry) then
            ticked[entry.ref] = not all or nil
        end
    end
    refill()
end

local function cut(label, text)
    label:setText(text)
    if label:getTextSize().width <= ROOM then
        return text
    end
    -- the longest that fits, by halves (a full list is hundreds of texts)
    local fits, over = 4, #text
    while over - fits > 1 do
        local middle = math.floor((fits + over) / 2)
        label:setText(text:sub(1, middle) .. '...')
        if label:getTextSize().width <= ROOM then
            fits = middle
        else
            over = middle
        end
    end
    text = text:sub(1, fits):gsub('[%s,]+$', '') .. '...'
    label:setText(text)
    return text
end

local fill

local function placeTab(name, text, count)
    local button = g_ui.createWidget('ForgeTab', page.places)
    button:setText(string.format('%s (%d)', text, count))
    button:setWidth(118)
    button:setOn(place == name)
    button.onClick = function()
        if place ~= name then
            -- (what is ticked and out of sight would go with the rest)
            place, ticked = name, {}
            fill()
        end
    end
end

fill = function()
    local kit = Forge.kit
    local list = page.box.list
    page.places:destroyChildren()
    page.grades:destroyChildren()
    list:destroyChildren()
    rows = {}
    local pouch, counts, shown = 0, {}, 0
    for _, entry in ipairs(items) do
        pouch = pouch + (entry.pouch and 1 or 0)
    end
    placeTab('all', tr('All'), #items)
    placeTab('bag', tr('Backpack'), #items - pouch)
    placeTab('pouch', tr('Loot Pouch'), pouch)
    for index, entry in ipairs(items) do
        if inPlace(entry) then
            shown = shown + 1
            counts[entry.rarity] = (counts[entry.rarity] or 0) + (easy(entry) and 1 or 0)
            local grade = kit.grade(entry.rarity)
            local row = g_ui.createWidget('BreakManyRow', list)
            rows[entry.ref] = row
            kit.setItem(row.slot.item, entry)
            local name = kit.titleCase(entry.name)
            cut(row.name, name)
            row.name:setColor(grade.color)
            row.xp:setText('+' .. formatMoney(entry.xp or 0, '.'))
            local lines, short = { name .. ' (' .. grade.label .. ')' }, {}
            for _, bonus in ipairs(entry.bonuses or {}) do
                lines[#lines + 1] = kit.bonusText(bonus, true)
                short[#short + 1] = lines[#lines]
            end
            lines[#lines + 1] = entry.pouch and tr('(in the loot pouch)') or tr('(in the backpack)')
            row:setTooltip(table.concat(lines, '\n'))
            row.bonuses = cut(row.info, table.concat(short, ', '))
            row.onClick = function() toggle(entry) end
            row.lock.onClick = function()
                row.lock:setEnabled(false)
                scheduleEvent(function()
                    if not row:isDestroyed() then
                        row.lock:setEnabled(true)
                    end
                end, 1000)
                Forge.send({ action = 'keep', token = token, ref = entry.ref, on = not entry.keep })
            end
            fillRow(row, entry)
        end
    end
    for _, key in ipairs(GRADES) do
        if counts[key] then
            local button = g_ui.createWidget('MythosButton', page.grades)
            button:setText(string.format('%s (%d)', kit.grade(key).label, counts[key]))
            button:setSize({ width = 106, height = 20 })
            button:mergeStyle({ color = kit.grade(key).color })
            button:setEnabled(counts[key] > 0)
            button:setTooltip(tr('Ticks the items of this grade, but not the locked ones nor the ones you have worn.'))
            button.onClick = function() tickGrade(key) end
        end
    end
    page.markLabel:setVisible(shown > 0)
    if shown > 0 then
        local clear = g_ui.createWidget('HudQuiet', page.grades)
        clear:setText(tr('Clear'))
        clear.onClick = function()
            ticked = {}
            refill()
        end
    end
    page.box.empty:setVisible(shown == 0)
    page.box.empty:setText(waiting and '' or tr('No rare item here to break down.'))
    fillTotal()
end

-- "Undo (12)", while the server keeps them
local function fillUndo()
    if undoEvent then
        removeEvent(undoEvent)
        undoEvent = nil
    end
    local left = undoUntil and math.ceil((undoUntil - g_clock.millis()) / 1000) or 0
    page.undoButton:setVisible(left > 0)
    if left <= 0 then
        return
    end
    page.undoButton:setText(tr('Undo (%d)', undoCount))
    page.undoButton:setTooltip(tr('Brings back the last items you broke down and takes their Rarity XP. For %d more minutes.', math.ceil(left / 60)))
    undoEvent = scheduleEvent(function()
        undoEvent = nil
        fillUndo()
    end, math.min(left, 30) * 1000)
end

-- the tab was opened: its list, fresh
function Forge.many.open()
    local holder = Forge.window().body.manyPage
    page = holder.content
    if not page then
        page = g_ui.createWidget('BreakManyPage', holder)
        page:setId('content')
        page:fill('parent')
    end
    ask({ action = 'breakList' })
    if #items == 0 then
        fill()
    end
end

---Something is ticked in the list on the screen, or a question about it is open: it stays as it is
function Forge.many.picking()
    return confirmBox ~= nil or next(ticked) ~= nil and page ~= nil and not page:isDestroyed() and page:isVisible()
end

---The other tabs show the items as they were: true once after a change here
function Forge.many.takeChanged()
    local was = changed
    changed = nil
    return was
end

function Forge.many.reset()
    closeConfirm()
    for _, event in ipairs({ retryEvent or false, undoEvent or false }) do
        if event then
            removeEvent(event)
        end
    end
    retryEvent, undoEvent, undoUntil, waiting, changed = nil, nil, nil, nil, nil
    -- (the page outlives the character: not the next one's undo)
    if page and not page:isDestroyed() then
        page.undoButton:hide()
    end
    token, items, ticked, rows, place = 0, {}, {}, {}, 'all'
end

function breakUndo()
    ask({ action = 'breakUndo' })
end

function breakTicked()
    local list = tickedList()
    if #list == 0 then
        return
    end
    local kit = Forge.kit
    local xp, refs, counts, used, perfect = 0, {}, {}, {}, 0
    for _, entry in ipairs(list) do
        xp = xp + (tonumber(entry.xp) or 0)
        refs[#refs + 1] = entry.ref
        counts[entry.rarity] = (counts[entry.rarity] or 0) + 1
        perfect = perfect + (entry.perfect and 1 or 0)
        if entry.used then
            used[#used + 1] = kit.titleCase(entry.name)
        end
    end
    local grades = {}
    for _, key in ipairs(GRADES) do
        if counts[key] then
            grades[#grades + 1] = string.format('%d %s', counts[key], kit.grade(key).label)
        end
    end
    local message = (#list == 1 and trNumbers('Break down 1 item for %d Rarity XP?', xp) or trNumbers('Break down %d items for %d Rarity XP?', #list, xp))
        .. '\n' .. table.concat(grades, ', ') .. '\n\n' .. tr('You can undo it for 10 minutes.')
    local warnings = {}
    if #used > 0 then
        local names = table.concat(used, ', ', 1, math.min(4, #used)) .. (#used > 4 and '...' or '')
        warnings[#warnings + 1] = tr('You have worn: %s', names)
    end
    if perfect > 0 then
        warnings[#warnings + 1] = tr('%d with a perfect roll', perfect)
    end
    closeConfirm()
    local sent = token
    -- (Enter does nothing: it was how items went by mistake)
    confirmBox = displayGeneralBox(tr('Break down'), message .. (#warnings > 0 and '\n\n' .. table.concat(warnings, '\n') or ''), {
        { text = tr('Break down'), callback = function()
            closeConfirm()
            ask({ action = 'breakMany', token = sent, refs = refs, sure = true })
        end },
        { text = tr('Cancel'), callback = closeConfirm },
        anchor = AnchorHorizontalCenter,
    }, nil, closeConfirm)
    if #warnings > 0 then
        confirmBox.content:setColoredText('{' .. message .. '\n\n, #c0c0c0}{' .. table.concat(warnings, '\n') .. ', #ff6b6b}')
    end
end

local function resultText(result)
    local code = result.code
    if code == 'dismantledMany' then
        return result.count == 1 and trNumbers('1 item broken down: +%d Rarity XP', tonumber(result.xp) or 0)
            or trNumbers('%d items broken down: +%d Rarity XP', tonumber(result.count) or 0, tonumber(result.xp) or 0)
    elseif code == 'undone' then
        local text = trNumbers('Undone: %d back, -%d Rarity XP', tonumber(result.count) or 0, tonumber(result.xp) or 0)
        if (tonumber(result.left) or 0) > 0 then
            text = text .. '. ' .. tr('%d did not fit: free some room and undo again.', result.left)
        end
        return text
    elseif code == 'undoXp' then
        return trNumbers('To undo, you give back %d Rarity XP and you have %d.', tonumber(result.cost) or 0, tonumber(result.balance) or 0)
    elseif code == 'undoRoom' then
        return tr('They did not fit: free some room or capacity and try again.')
    elseif code == 'undoNone' then
        return tr('There is nothing to undo any more.')
    elseif code == 'stale' or code == 'kept' or code == 'used' then
        return tr('The list changed: look at it and tick again. Nothing was broken.')
    end
    return nil
end

-- the answers; true when the message was of here
function Forge.many.onAnswer(data)
    if data.action == 'breakBusy' then
        -- (asked too soon after another: once more in a moment)
        if waiting and not retryEvent and tries < 5 then
            tries = tries + 1
            retryEvent = scheduleEvent(function()
                retryEvent = nil
                if waiting and g_game.isOnline() then
                    Forge.send(waiting)
                end
            end, 400)
        end
        return true
    elseif data.action == 'kept' then
        local entry
        for _, candidate in ipairs(data.ref and items or {}) do
            if candidate.ref == data.ref then
                entry = candidate
            end
        end
        local name = Forge.kit.titleCase(data.name)
        local text = not data.ok and tr('That item is no longer equipped or in your backpack.')
            or data.on and tr('%s is locked: it cannot be broken down nor sold to Gersao.', name) or tr('%s is not locked any more.', name)
        if entry then
            if data.ok then
                changed = true
                entry.keep = data.on or nil
                ticked[entry.ref] = nil
                if rows[entry.ref] then
                    rows[entry.ref].lock:setEnabled(true)
                    fillRow(rows[entry.ref], entry)
                end
                fillTotal()
            end
            Forge.setStatus(text, data.ok and '#60f860' or '#f75f5f')
        elseif modules.game_textmessage then
            modules.game_textmessage[data.ok and 'displayGameMessage' or 'displayFailureMessage'](text)
        end
        if data.ok and not entry then
            Forge.reload()
        end
        return true
    elseif data.action ~= 'breakList' then
        return false
    end
    waiting = nil
    if not page or page:isDestroyed() then
        return true
    end
    page.undoButton:setEnabled(true)
    changed = changed or type(data.result) == 'table' and data.ok ~= false
    closeConfirm()
    token, items, ticked = tonumber(data.token) or 0, type(data.items) == 'table' and data.items or {}, {}
    for _, entry in ipairs(items) do
        entry.keep, entry.used = entry.keep == true or nil, entry.used == true or nil
    end
    -- the weakest first: those are the ones usually broken
    table.sort(items, function(a, b)
        local ga, gb = ORDER[a.rarity] or 9, ORDER[b.rarity] or 9
        if ga ~= gb then
            return ga < gb
        elseif (a.name or '') ~= (b.name or '') then
            return (a.name or '') < (b.name or '')
        end
        return a.ref < b.ref
    end)
    local undo = type(data.undo) == 'table' and data.undo or nil
    undoUntil = undo and g_clock.millis() + (tonumber(undo.left) or 0) * 1000 or nil
    undoCount = undo and tonumber(undo.count) or 0
    Forge.onXp(data.rarityXp)
    fill()
    fillUndo()
    local text = type(data.result) == 'table' and resultText(data.result) or data.message and Forge.messageOf({ message = data.message })
    if text then
        Forge.setStatus(text, data.ok == false and '#f75f5f' or '#d9b0ff')
    end
    return true
end

-- ---------------------------------------------------------------------------
-- the right click's lock: a rare item of an open bag, or worn
-- ---------------------------------------------------------------------------

local HOOK = 'raritykeep'

local function mayKeep(item)
    if not item or not item:isItem() then
        return false
    end
    local position = item:getPosition()
    if not position or position.x ~= 0xFFFF then
        return false
    end
    local grade = ItemsDatabase and ItemsDatabase.getItemRarityGrade(item)
    return grade ~= nil and grade ~= 'unique'
end

function Forge.many.addMenu()
    if modules.game_interface and modules.game_interface.addMenuHook then
        modules.game_interface.addMenuHook(HOOK, tr('Lock or unlock (break down)'), function(_, lookThing, useThing)
            local item = mayKeep(useThing) and useThing or lookThing
            local position = item:getPosition()
            if position.y >= 0x40 then
                Forge.send({ action = 'keep', cid = position.y - 0x40, index = position.z, id = item:getId() })
            else
                Forge.send({ action = 'keep', slot = position.y })
            end
        end, function(_, lookThing, useThing)
            return mayKeep(useThing) or mayKeep(lookThing)
        end)
    end
end

function Forge.many.removeMenu()
    if modules.game_interface and modules.game_interface.removeMenuHook then
        modules.game_interface.removeMenuHook(HOOK)
    end
end
