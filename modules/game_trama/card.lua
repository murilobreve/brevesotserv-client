-- The card beside the bonus under the mouse: who it is, the stage where it is
-- acted out (scene.lua), what it does in short lines (scheme.lua), its price.
-- With Alt held a second card explains its words (words.lua). It never takes
-- the mouse and never hides the bonus or its neighbours. trama.lua says what
-- goes in (`spec`); nothing here knows the board or the server.

TramaCardView = TramaCardView or {}
local K = TramaCardView

local W, PAD = 300, 10
local IN = W - 2 * PAD -- the stage's width too
local BODY, BOLD, BIG = 'verdana-11px-antialised', 'Verdana Bold-11px', 'Verdana Bold-13px'
local QUIET = '#d9d4cb'
local TEXT, SOFT, HEAD, TERM, BAD, GOLD = '#e0dcd6', '#d4cfc7', '#f6f2ea', '#a6d4ff', '#ff9f62', '#ffd45a'

local SPELL = '#f0b400' -- the words of a spell, as the game shows them

local card, words -- the two boxes
local shown -- what is on the card
local altEvent, sceneEvent

-- ---------------------------------------------------------------- pieces

local function put(widget, x, y, w, h)
    widget:setPhantom(true)
    widget:setFocusable(false)
    widget:addAnchor(AnchorLeft, 'parent', AnchorLeft)
    widget:addAnchor(AnchorTop, 'parent', AnchorTop)
    widget:setMarginLeft(math.floor(x))
    widget:setMarginTop(math.floor(y))
    widget:setSize({ width = math.max(1, math.floor(w)), height = math.max(1, math.floor(h)) })
    return widget
end

local function image(parent, source, x, y, w, h, clip)
    local widget = put(g_ui.createWidget('UIWidget', parent), x, y, w, h or w)
    widget:setImageSource(source)
    if clip then
        widget:setImageClip(torect(clip))
    end
    return widget
end

local function plate(parent, x, y, w, h, colour)
    local widget = put(g_ui.createWidget('UIWidget', parent), x, y, w, h)
    widget:setBackgroundColor(colour)
    return widget
end

-- one line of text; returns its width
local function word(parent, x, y, text, font, colour)
    local label = put(g_ui.createWidget('UILabel', parent), x, y, 1, 1)
    label:setFont(font)
    label:setColor(colour)
    label:setText(text)
    local size = label:getTextSize()
    label:setSize({ width = size.width + 1, height = size.height })
    return size.width, label
end

-- a number: what the eye looks for first, so the strongest thing on its line
local function number(parent, x, y, text, colour, size)
    local label = put(g_ui.createWidget('UILabel', parent), x, y, 1, 1)
    label:setText(text)
    label:setTTFFont('verdana-bold', size or 13, 1, '#000000')
    label:setColor(colour)
    local w = label:getTextSize()
    label:setSize({ width = w.width + 2, height = w.height })
    return w.width, label
end

-- the lines of the card the stage can point at: the one it is playing is lit
-- ({ what = its value, or its condition's picture, box })
local rows
local function row(what, x, y, w, h, base, icon)
    local box = plate(card, x, y, w, h, base or '#00000000')
    box:setBorderWidth(1)
    box:setBorderColor('#00000000')
    table.insert(rows, { what = (tostring(what or ''):gsub('[%[%]]', '')), icon = icon, box = box, base = base or '#00000000' })
    return box
end

-- (`icon`: which of them, where two say the same number)
-- (a row lit, in its own colour)
local LIT = { ['#b88cff26'] = '#b88cff58', ['#8a2a1a38'] = '#c0402a58' }
local function lightRow(what, icon)
    if shown and shown.spec.idle then
        return -- (what gives nothing now is not lit)
    end
    if words and shown and shown.stage then
        what = '' -- (the words cover the picture)
    end
    if not shown or not what then
        return
    end
    local found
    for _, each in ipairs(rows) do
        if each.what == what and (not found or found.icon ~= icon and each.icon == icon) then
            found = each
        end
    end
    if not found and what ~= '' then
        return -- (the stage says something the card has no line for)
    end
    for _, each in ipairs(rows) do
        if not each.box:isDestroyed() then
            each.box:setBackgroundColor(each == found and (LIT[each.base] or '#ffffff26') or each.base)
        end
    end
end

-- how wide a line would be (no font: a number)
local function widthOf(text, font)
    if text == '' then
        return 0
    end
    local label = g_ui.createWidget('UILabel', card)
    label:setText((text:gsub('[%[%]]', '')))
    if font then
        label:setFont(font)
    else
        label:setTTFFont('verdana-bold', 13, 1, '#000000')
    end
    local w = label:getTextSize().width
    label:destroy()
    return w
end

local UNITS = { s = true, sqm = true, min = true }

-- a spell's words are gold wherever they are read
local CAST = { exori = true, exura = true, exani = true, exana = true, exeta = true, exevo = true, utito = true, utamo = true, uteta = true, utevo = true, utani = true, utura = true, utana = true, adori = true, adura = true }
local CASTS = {}
for each in ('gran ico mas san con vis flam frigo tera mort max hur amp pug nia med tio sio vita infir res kor tempo dis moe lux min grip ue'):gmatch('%a+') do
    CASTS[each] = true
end

-- text over as many lines as it needs, its [words] in their own colour;
-- returns its height and how wide its longest line is (`first`: how it starts,
-- in a new spell's colour)
local function rich(parent, x, y, width, text, colour, font, first)
    local label = put(g_ui.createWidget('UILabel', parent), x, y, width, 14)
    label:setFont(font or BODY)
    label:setColor(colour)
    local pieces, term = {}, false
    for part, mark in (text .. '\0'):gmatch('([^%[%]%z]*)([%[%]%z])') do
        local before = #pieces
        for each in part:gmatch('%S+') do
            -- (a unit never leaves its number: "8 s", "3 sqm")
            local last = pieces[#pieces]
            if last and not last[2] and last[1]:match('^%(?[%d,%.]+$') and UNITS[each:match('^%a+') or ''] and part:find(last[1] .. ' ' .. each, 1, true) then
                last[1] = last[1] .. ' ' .. each
            else
                table.insert(pieces, { each, term, glue = false })
            end
        end
        -- (a comma or a bracket right after a word stays with it)
        if before > 0 and #pieces > before and not part:match('^%s') then
            pieces[before + 1].glue = true
        end
        if part:match('%s$') and #pieces > 0 then
            pieces[#pieces].space = true
        end
        term = mark == '['
    end
    for i, piece in ipairs(pieces) do
        if piece.glue and pieces[i - 1].space then
            piece.glue = false
        end
        piece.cast = CAST[piece[1]] or CASTS[piece[1]] and i > 1 and pieces[i - 1].cast
    end
    local lines, line, plain, widest = {}, {}, '', 0
    local function close()
        label:setText(plain)
        widest = math.max(widest, label:getTextSize().width)
        table.insert(lines, line)
        line, plain = {}, ''
    end
    for _, piece in ipairs(pieces) do
        local candidate = plain == '' and piece[1] or (plain .. (piece.glue and '' or ' ') .. piece[1])
        label:setText(candidate)
        if plain ~= '' and not piece.glue and label:getTextSize().width > width then
            close()
            candidate = piece[1]
        end
        table.insert(line, piece)
        plain = candidate
    end
    close()
    local out = {}
    for _, each in ipairs(lines) do
        local made = ''
        for i, piece in ipairs(each) do
            made = made .. ((i > 1 and not piece.glue) and ' ' or '') .. ((piece[2] or piece.cast) and ('{' .. piece[1] .. ', ' .. (piece.cast and SPELL or TERM) .. '}') or piece[1])
        end
        table.insert(out, made)
    end
    local final = table.concat(out, '\n')
    if first and final:sub(1, #first) == first then
        final = '{' .. first .. ', #d8c0ff}' .. final:sub(#first + 1)
    end
    if final:find('{', 1, true) then
        label:setColoredText(final)
    else
        label:setText(final)
    end
    local height = #lines * 14
    label:setHeight(height)
    return height, widest
end

-- ---------------------------------------------------------------- the words

local LOWER = { ['\193'] = '\225', ['\195'] = '\227', ['\201'] = '\233', ['\205'] = '\237', ['\211'] = '\243', ['\218'] = '\250' }
local function key(text)
    return (text:lower():gsub('[\193-\218]', LOWER))
end

local index
local function entryOf(text, latin1)
    if not index then
        index = {}
        for _, entry in ipairs(TramaWords) do
            for _, form in ipairs(entry.match) do
                index[key(latin1(form))] = entry
            end
        end
    end
    return index[key(text)]
end

-- the entries of a spec's [words], in the order they are read
local function termsOf(spec)
    local list, seen = {}, {}
    if spec.teach then
        table.insert(list, { icon = 'spell', spell = spec.teach })
    end
    local function look(text)
        for found in tostring(text or ''):gmatch('%[([^%]]+)%]') do
            local entry = entryOf(found, spec.latin1)
            if entry and not seen[entry] then
                seen[entry] = true
                table.insert(list, entry)
            end
        end
    end
    if spec.vow then
        look('[voto]')
    end
    look(spec.teach and (spec.teach.short .. spec.teach.text))
    for _, omen in ipairs(spec.omens or {}) do
        look(spec.latin1(omen[3]) .. omen[4])
    end
    for _, block in ipairs(spec.blocks or {}) do
        look(block.when and block.when.text)
        for _, line in ipairs(block) do
            look(line.text)
        end
    end
    look(spec.text)
    return list
end

-- the line of the Alt key: which words it explains, or how to go back
local function hintSays(back)
    local hint = shown and shown.hint
    if not hint or hint:isDestroyed() then
        return
    end
    for i, child in ipairs(hint:getChildren()) do
        child:setVisible(i == 1 or (child == hint.back) == back)
    end
end

local function showWords()
    if words then
        words:destroy()
        words = nil
    end
    if not shown or #shown.terms == 0 then
        return
    end
    local spec, w = shown.spec, card:getWidth()
    if shown.stage then
        w = IN
    end
    words = g_ui.createWidget('TramaTerms', rootWidget)
    local function fill(spare)
        -- (`spare`: the room left, shared above and under each)
        spare = math.floor((spare or 0) / #shown.terms / 2)
        words:destroyChildren()
        local y = PAD
        for i, entry in ipairs(shown.terms) do
            if i > 1 then
                plate(words, PAD, y + 4, w - 2 * PAD, 1, '#ffffff14')
                y = y + 10
            end
            y = y + spare
            image(words, TramaScene.icon(entry.icon), PAD, y + 1, 32)
            local spell = entry.spell
            word(words, PAD + 42, y, spell and spec.spellWord or spec.say(entry.name), BOLD, spell and '#d8c0ff' or TERM)
            -- (what the spell costs, at the right: its mana and its wait)
            local right = w - PAD - 4
            for _, each in ipairs(spell and { { 'clock', spell.cool }, { 'mana', spell.mana } } or {}) do
                if each[2] then
                    local wide = widthOf(each[2], BODY)
                    word(words, right - wide, y, each[2], BODY, '#e0dcd6')
                    image(words, TramaScene.icon(each[1]), right - wide - 18, y - 1, 15)
                    right = right - wide - 27
                end
            end
            local height = rich(words, PAD + 42, y + 16, w - 2 * PAD - 42, spell and spell.text or spec.say(entry.text), TEXT)
            y = y + math.max(34, 16 + height) + spare
        end
        return y + PAD
    end
    local h = fill()
    if shown.stage then
        lightRow('')
    end
    hintSays(true)
    local at, root = card:getRect(), rootWidget
    if shown.stage and h <= shown.stage.h + 40 then
        -- (over the picture, whole: half of it under them was in the way)
        local high = math.max(h, shown.stage.h)
        if high - h > 8 then
            fill(high - h)
        end
        words:setSize({ width = w, height = high })
        words:setPosition({ x = at.x + PAD, y = at.y + shown.stage.y + shown.stage.h - high })
        words:raise()
        return
    end
    if w ~= at.width then
        w = at.width
        h = fill()
    end
    words:setSize({ width = w, height = h })
    -- beside it with no gap, away from the bonus
    local x = shown.side < 0 and at.x - w + 1 or at.x + at.width - 1
    if x < 4 or x + w > root:getWidth() - 4 then
        x = shown.side < 0 and at.x + at.width - 1 or at.x - w + 1
    end
    if x < 4 or x + w > root:getWidth() - 4 then
        x = math.max(4, math.min(root:getWidth() - w - 4, at.x)) -- (a narrow window: over the card)
    end
    local top = math.max(4, math.min(at.y, root:getHeight() - h - 4))
    local spot = shown.at.spot
    local function covers(from)
        return spot and spot.x + spot.width > x and spot.x < x + w and spot.y + spot.height > from and spot.y < from + h
    end
    if covers(top) then
        local low = math.min(at.y + at.height, root:getHeight() - 4) - h
        if not covers(low) then
            top = low
        elseif spot.x - w - 8 >= 4 then
            x = spot.x - w - 8
        end
    end
    words:setPosition({ x = x, y = top })
    words:raise()
end

local function hideWords()
    if words then
        words:destroy()
        words = nil
    end
    hintSays(false)
end

local function watchAlt()
    local held = g_keyboard.isAltPressed()
    if held and not words then
        showWords()
    elseif not held and words then
        hideWords()
    end
end

-- ---------------------------------------------------------------- the card

local function header(spec)
    local x, y = PAD, PAD
    local face = spec.face
    -- (the same column and the same height for the three sizes of picture, but
    -- where the room is short)
    local whole = spec.small and face and not face.plate
    local wide, high = whole and 69 or face and face.w or 0, whole and 61 or face and face.h or 0
    if whole and math.max(widthOf(spec.name, BIG), widthOf(spec.kind, BODY)) > IN - 79 then
        wide = face.w
    end
    if face and face.plate then
        image(card, '/game_trama/images/scene_plate', x + 1, y + 1, 53, 47):setImageColor(face.plate)
    end
    if face then
        image(card, face.source, x + (face.plate and 12 or math.floor((wide - face.w) / 2)), y + (face.plate and 9 or math.floor((high - face.h) / 2)), face.w, face.h, face.clip)
    end
    -- (the words beside the picture's middle)
    local foot = y + (face and not face.plate and high + 6 or 0)
    x = x + (face and not face.plate and wide + 10 or 66)
    y = y + math.max(0, math.floor((foot - y - 56) / 2))
    -- (white: a vocation's colour is on its frame, and orange on the card is a cost)
    local w, name = number(card, x, y - 3, spec.name, '#ffffff', 15)
    if w > PAD + IN - x then
        name:destroy()
        word(card, x, y, spec.name, BIG, '#ffffff')
    end
    word(card, x, y + 17, spec.kind, BODY, SOFT)
    -- (not for him: that is what he has to know, not of what type it is)
    if spec.never then
        word(card, x, y + 34, spec.never, BODY, '#ff7a6a')
    end
    for _, tag in ipairs(not spec.never and spec.tags or {}) do
        if tag.icon then
            image(card, tag.icon, x, y + 33, 16)
            x = x + 19 + word(card, x + 19, y + 34, tag.name, BODY, TEXT) + 9
        end
    end
    return math.max(foot, y + ((spec.tags and #spec.tags > 0 or face and face.plate) and 52 or 36))
end

local BIGGEST = 21 -- the one large number of a card

-- the strip of what makes something happen, how often at its right; returns
-- where it ends
-- (`quiet`: not the first thing the card says)
local function strip(y, when, bad, quiet)
    local box = row(when.icon, PAD, y, IN, 20, bad and '#8a2a1a38' or not quiet and '#ffffff0e' or nil)
    image(box, TramaScene.icon(when.icon), 4, 2, 16)
    local right = IN - 6
    if when.wait then
        local label = put(g_ui.createWidget('UILabel', box), 0, 3, 1, 14)
        label:setFont(BODY)
        label:setColor(when.waitColour or HEAD)
        -- (a wait is told as a spell's: the clock, and how long)
        local long = when.wait:match('^1?x? ?a cada (%d.+)') or when.wait:match('^1?x? ?every (%d.+)')
        label:setText(long or when.wait)
        local w = label:getTextSize().width
        label:setWidth(w + 1)
        label:setMarginLeft(right - w)
        right = right - w - 8
        -- (and a chance has its die)
        local chance = when.wait:match('^%d+%%$')
        if long or chance then
            image(box, TramaScene.icon(long and 'clock' or 'risco'), right - 9, 3, 15)
            right = right - 17
        end
    end
    local text = CAST[when.text:match('^%a+') or ''] and not when.text:find('%u') and #when.text < 18 and shown.spec.onCast .. ' ' .. when.text or when.text
    local h = rich(box, 26, 3, right - 26, text, quiet and QUIET or HEAD)
    box:setHeight(h + 6)
    return y + h + 6
end

-- one line of what it gives: its picture, its number, a few words
-- (`col`: how wide the numbers over and under it are)
local function line(x, y, width, info, bad, col)
    local box = row(info.lit or info.value ~= '' and info.value or info.icon, x - 4, y - 2, width + 4, 20, nil, info.icon)
    image(card, TramaScene.icon(info.icon), x, y, 16)
    local at = x + 22
    if info.value ~= '' then
        at = at + math.max(col or 0, (number(card, at, y - 1, info.value, (bad or info.bad) and BAD or info.value:match('^[eu][xt]%a%a') and SPELL or '#ffffff'))) + 6
    end
    local h = rich(card, at, y + 2, x + width - at - 2, info.text, TEXT)
    box:setHeight(math.max(20, h + 6))
    return y + math.max(20, h + 6)
end

-- the first thing it does, in the same place on every card: what makes it
-- happen, and what it gives with the number as the largest thing there is.
-- Returns where it ends and how many blocks it took
local function lead(y, blocks, always, idle)
    local taken = 0
    for i, info in ipairs(blocks) do
        if info.bad then
            break
        end
        taken = i
        if info.when then
            y = strip(y, info.when) + 3
        elseif i == 1 then
            y = strip(y, { icon = 'always', text = always }) + 3
        end
        local column = 0
        local function large(x, top, each, whole)
            local start = x
            local box = row(each.lit or each.value ~= '' and each.value or each.icon, whole and PAD or x - 5, top, 10, 28, nil, each.icon)
            if each.value ~= '' then
                x = x + math.max(column, (number(card, x, top + 1, each.value, idle and '#9a958c' or each.bad and BAD or GOLD, BIGGEST))) + 7
            else
                image(card, TramaScene.icon(each.icon), x, top + 10, 16)
                x = x + 22
            end
            local h, w = rich(card, x, top + 12, PAD + IN - x - 2, each.text, HEAD)
            box:setSize({ width = whole and IN or x + w + 11 - start, height = math.max(29, h + 15) })
            return x + w, math.max(30, h + 16)
        end
        local from = 2
        if info[1] then
            local function wide(each)
                return each.value ~= '' and widthOf(each.value) * BIGGEST / 13 + 9 + widthOf(each.text, BODY) or IN
            end
            local two = info[2] and wide(info[1]) + 18 + wide(info[2]) <= IN - 8
            local vow = not two and info[2] and info[2].icon ~= info[1].icon and #info == 2 and info.when and info.when.icon == 'fervor'
            if vow then
                column = math.floor(math.max(widthOf(info[1].value), widthOf(info[2].value)) * BIGGEST / 13 + 1)
            end
            local x, h = large(PAD + 5, y, info[1], not two)
            if two then
                large(x + 18, y, info[2])
                from = 3
            elseif vow then
                -- (a vow gives two things alike: both large)
                y = y + h - 2
                x, h = large(PAD + 5, y, info[2], true)
                from = 3
            end
            y = y + h
        end
        for n = from, #info do
            y = line(PAD + 4, y, IN - 4, info[n])
        end
        -- (a condition alone governs what follows: they come together)
        if #info > 0 then
            break
        end
    end
    return y + 4, taken
end

local function banner(y, text, colour, icon)
    local strip = plate(card, PAD, y, IN, 20, colour .. '30')
    local h, w = rich(strip, 8, 3, IN - 16 - (icon and 20 or 0), text, colour)
    if icon then
        image(strip, icon, 8 + w + 6, 2, 16)
    end
    strip:setHeight(h + 6)
    return y + h + 12
end

-- the spell it teaches: its words and its wait, and what it does in one line
-- (the whole of it, and its mana, are in the words Alt brings)
local function teach(y, spell, spec)
    local box = row(spell.words, PAD, y, IN, 38, '#b88cff26')
    if spell.source then
        image(box, spell.source, 4, 4, 30, 30, spell.clip)
    else
        image(box, TramaScene.icon('spell'), 7, 7, 24)
    end
    local x = 41 + word(box, 41, 4, spell.words, BODY, SPELL) + 8
    word(box, x, 4, spec.spellWord:lower(), BODY, '#cbb8f0')
    if spell.cool then
        local wide = widthOf(spell.cool, BODY)
        word(box, IN - 6 - wide, 4, spell.cool, BODY, HEAD)
        image(box, TramaScene.icon('clock'), IN - 6 - wide - 18, 3, 15)
    end
    local h = rich(box, 41, 20, IN - 44, spell.short, TEXT)
    box:setHeight(h + 24)
    return y + h + 24 + 5
end

-- what makes it happen and what it gives in one row, where both fit
local function oneRow(y, info)
    local gift = info[1]
    local wide = 26 + widthOf(info.when.text, BODY)
    local gives = 20 + (gift.value ~= '' and widthOf(gift.value) + 7 or 0) + widthOf(gift.text, BODY)
    if info.when.wait or gift.icon == info.when.icon or wide + gives + 18 > IN then
        return
    end
    local box = row(gift.lit or gift.value ~= '' and gift.value or gift.icon, PAD, y, IN, 21, nil, gift.icon)
    image(box, TramaScene.icon(info.when.icon), 4, 2, 16)
    rich(box, 26, 4, IN - 26, info.when.text, QUIET)
    local x = IN - gives - 6
    image(box, TramaScene.icon(gift.icon), x, 2, 16)
    x = x + 20
    if gift.value ~= '' then
        x = x + number(box, x, 1, gift.value, gift.bad and BAD or '#ffffff') + 6
    end
    rich(box, x, 4, IN - x, gift.text, TEXT)
    return y + 25
end

local function block(y, info)
    if info.when and #info == 1 then
        local below = oneRow(y, info)
        if below then
            return below
        end
    end
    if info.when then
        y = strip(y, info.when, info.bad, not info.bad) + (info.bad and 4 or 1)
    end
    -- (two short ones share a row, a half each)
    local function wide(each)
        return 22 + (each.value ~= '' and widthOf(each.value) + 6 or 0) + widthOf(each.text, BODY) + 5
    end
    local x, width, i = PAD + 4, IN - 4, 1
    while i <= #info do
        local a, b = info[i], info[i + 1]
        local first = wide(a)
        local second = math.floor(width / 2)
        if b and first + 6 <= second and wide(b) <= second then
            line(x, y, first, a, info.bad)
            y = line(x + second, y, width - second, b, info.bad)
            i = i + 2
        else
            y = line(x, y, width, a, info.bad, shown.col)
            i = i + 1
        end
    end
    return y + (info.bad and 0 or 4)
end

local function omens(y, list, say)
    local step, cells = IN / 2, {}
    for i, omen in ipairs(list) do
        local cx, cy = PAD + ((i - 1) % 2) * step, y + math.floor((i - 1) / 2) * 38
        -- (the bad one on the cost's red)
        local box = plate(card, cx + ((i - 1) % 2), cy, step - 2, 36, omen[1] == 'omen1' and '#8a2a1a48' or '#ffffff0c')
        image(box, TramaScene.icon(omen[1]), 1, 2, 26)
        local x = 32 + word(box, 32, 4, say({ omen[5], omen[6] }), BODY, HEAD) + 6
        x = x + number(box, x, 2, omen[2], omen[1] == 'omen1' and BAD or '#ffffff') + 4
        if omen.tail then
            word(box, x, 4, say(omen.tail), BODY, TEXT)
        end
        rich(box, 32, 19, step - 33, say({ omen[3], omen[4] }), TEXT)
        -- (the die's face that gives it: the server's)
        image(box, TramaScene.icon('die' .. omen[1]:match('%d')), 15, 20, 13)
        cells[i] = box
    end
    shown.values.omen = function(n)
        for i, box in ipairs(cells) do
            if not box:isDestroyed() then
                local bad = list[i][1] == 'omen1'
                box:setBackgroundColor(i == n and (bad and '#c0402a70' or '#ffffff30') or bad and '#8a2a1a48' or '#ffffff0c')
            end
        end
    end
    return y + 118
end

local function footHeight()
    return (#shown.terms > 0 and 50 or 28) + (shown.spec.needs and 23 or 0)
end

local function foot(y, spec)
    if #shown.terms > 0 then
        local hint = plate(card, PAD, y, IN, 20, '#00000000')
        shown.hint = hint
        local alt = image(hint, '/game_trama/images/scene_key', 0, 0, 30, 18)
        word(alt, 7, 1, 'Alt', BODY, '#ffffff')
        local lead = word(hint, 37, 2, spec.altWord, BODY, SOFT) + 4
        local names = {}
        for _, entry in ipairs(shown.terms) do
            table.insert(names, entry.spell and spec.spellWord or spec.say(entry.name))
        end
        local label = put(g_ui.createWidget('UILabel', hint), 37 + lead, 2, 1, 14)
        label:setFont(BODY)
        label:setColor(TERM)
        local text
        repeat
            text = table.concat(names, ', ')
            label:setText(text)
            table.remove(names)
        until label:getTextSize().width <= IN - 40 - lead or #names == 0
        label:setSize(label:getTextSize())
        -- (while Alt is held: the way back, in their place)
        hint.back = put(g_ui.createWidget('UILabel', hint), 37, 2, 1, 14)
        hint.back:setFont(BODY)
        hint.back:setColor(SOFT)
        hint.back:setText(spec.altBack or '')
        hint.back:setSize(hint.back:getTextSize())
        hint.back:hide()
        y = y + 22
    end
    plate(card, PAD, y, IN, 1, '#ffffff1c')
    y = y + 6
    -- (a big one turns on with the six round it: how many are)
    local needs = spec.needs
    if needs then
        image(card, TramaScene.icon('kin'), PAD + 2, y - 1, 16)
        word(card, PAD + 23, y, needs.text, BODY, HEAD)
        local label = put(g_ui.createWidget('UILabel', card), 0, y, 1, 14)
        label:setFont(BODY)
        label:setColor(needs.colour)
        label:setText(needs.count)
        local w = label:getTextSize().width
        label:setWidth(w + 1)
        label:setMarginLeft(PAD + IN - w - 3)
        for i = 1, 6 do
            local pip = image(card, '/game_trama/images/scene_pip', PAD + IN - w - 8 - (7 - i) * 12, y + 1, 11, 11)
            pip:setImageColor(i <= needs.n and '#ffd45a' or '#5e5a56')
        end
        y = y + 23
    end
    local state = spec.state
    local x = PAD + 2
    if state.icon then
        image(card, TramaScene.icon(state.icon), x, y, 16)
        x = x + 21
    end
    x = x + number(card, x, y, state.text, state.colour, 13) + 6
    -- (the way there is said where there is room for it)
    if state.sub and x + widthOf(state.sub, BODY) + 10 + widthOf(state.note or '', BODY) <= PAD + IN then
        word(card, x, y + 2, state.sub, BODY, SOFT)
    end
    if state.note and state.note ~= '' then
        local label = put(g_ui.createWidget('UILabel', card), 0, y + 2, 1, 14)
        label:setFont(BODY)
        label:setColor(state.noteColour or SOFT)
        label:setText(state.note)
        local w = label:getTextSize().width
        label:setWidth(w + 1)
        label:setMarginLeft(PAD + IN - w - 3)
    end
    return y + 20
end

-- `at` is the rectangle the card stands beside, or `at.dock` the panel it
-- takes the place of, whole: from the board it always opens there, so nothing
-- he points at, nor the way to it, is ever under it, and the price is always
-- on the same line
local function place(at)
    local root = rootWidget
    local w, h = card:getWidth(), card:getHeight()
    if at.dock then
        shown.side = -1
        card:setPosition({ x = at.dock.x, y = math.max(4, math.min(root:getHeight() - h - 4, at.dock.y)) })
        card:raise()
        at.dock.veil(at.dock.y + h)
        return
    end
    local right, left = at.x + at.width + 8, at.x - w - 8
    local fits = right + w <= root:getWidth() - 4
    -- (away from the way that lights up, which it would hide)
    shown.side = (not fits or at.away == -1 and left >= 4) and -1 or 1
    right = shown.side < 0 and left or right
    if right < 4 then
        shown.side = 1
        right = math.max(4, root:getWidth() - w - 4)
    end
    local y = at.y + at.height / 2 - h / 2
    y = math.max(4, math.min(root:getHeight() - h - 4, y))
    card:setPosition({ x = math.floor(right), y = math.floor(y) })
    card:raise()
end

function K.hide()
    removeEvent(altEvent)
    removeEvent(sceneEvent)
    altEvent, sceneEvent = nil, nil
    TramaScene.stop()
    hideWords()
    if card then
        card:destroy()
        card = nil
    end
    if shown and shown.at.dock then
        shown.at.dock.veil(nil)
    end
    shown = nil
end

function K.widget()
    return card, words
end

-- the same card said again (the plan changed under the mouse): the play goes
-- on where it is, so only a new subject starts the stage
function K.show(spec, at)
    K.hide()
    card = g_ui.createWidget('TramaCard', rootWidget)
    rows = {}
    shown = { spec = spec, side = 1, at = at, values = spec.values or {} }
    shown.terms = termsOf(spec)
    local width = at.dock and at.dock.width or W
    card:setSize({ width = width, height = 100 })
    local y = header(spec)
    shown.head = #card:getChildren()
    -- (the room left over is shared between its parts)
    local parts = 0
    local function gap()
        parts = parts + 1
        y = y + (spec.gap or 0)
    end
    if spec.banner then
        y = banner(y, spec.banner[1], spec.banner[2], spec.banner[3])
    end
    -- (a vow: what he has to do comes before what it pays)
    if spec.blocks and spec.blocks.rule then
        y = strip(y, spec.blocks.rule, true) + 3
        gap()
    end
    local taken = 0
    if spec.blocks and spec.blocks[1] and spec.always then
        y, taken = lead(y + 1, spec.blocks, spec.always, spec.idle)
    end
    local stage
    TramaScene.setHeight(spec.stage)
    if spec.play then
        stage = plate(card, PAD, y, TramaScene.WIDTH, TramaScene.HEIGHT, '#14110f')
        stage:setClipping(true)
        shown.stage = { y = y, h = TramaScene.HEIGHT }
        local frame = plate(card, PAD, y, TramaScene.WIDTH, TramaScene.HEIGHT, '#00000000')
        frame:setBorderWidth(1)
        frame:setBorderColor('#00000090')
        y = y + TramaScene.HEIGHT + 6
        gap()
    end
    if spec.omens then
        y = omens(y, spec.omens, spec.say)
        gap()
    end
    if spec.teach then
        y = teach(y, spec.teach, spec)
        gap()
    end
    if spec.text then
        y = y + rich(card, PAD, y, IN, spec.text, TEXT) + 6
    end
    -- (what it costs stands on its own ground)
    local cost, from
    shown.col = 0
    for i, each in ipairs(spec.blocks or {}) do
        for _, info in ipairs(i > taken and each or {}) do
            local w = widthOf(info.value)
            shown.col = w <= 56 and math.max(shown.col, w) or shown.col
        end
    end
    for i, each in ipairs(spec.blocks or {}) do
        if each.bad and not cost then
            cost, from = plate(card, PAD, y, IN, 10, '#8a2a1a30'), y
            word(card, PAD + 4, y + 2, spec.costWord, BODY, BAD)
            y = y + 19
        end
        if i > taken then
            y = block(y, each)
            if not each.bad then
                gap()
            end
        end
    end
    if cost then
        y = y + 1
        cost:setHeight(y - from)
        y = y + 3
    end
    if spec.dim then
        for i, child in ipairs(card:getChildren()) do
            child:setOpacity(i <= shown.head and 1 or 0.6)
        end
    end
    -- (the picture is as tall as its play asks for, and as the room lets it)
    if spec.play and not spec.stage then
        local room = (at.dock and at.dock.height or rootWidget:getHeight() - 8) - footHeight() - PAD + 2 - y
        -- (more to say than there is room for: its picture gives way first)
        if room < 0 and spec.small and TramaScene.HEIGHT + room < 104 then
            spec.face, spec.small = spec.small, nil
            return K.show(spec, at)
        end
        local low = TramaScene.HEIGHT
        if room < 0 and at.dock then
            spec.stage = low + room
            return K.show(spec, at)
        end
        spec.stage = math.min(TramaScene.need(spec.play, shown.values), low + math.max(0, room))
        -- (what would be left under it is a strip of nothing: the picture takes it)
        local left = low + room - spec.stage
        if at.dock and left > 0 and left < 100 then
            spec.gap = math.min(6, math.floor(left * 0.7 / parts))
            spec.stage = spec.stage + math.min(56, left - spec.gap * parts)
        end
        TramaScene.setHeight(low)
        if spec.stage > low or spec.gap then
            return K.show(spec, at)
        end
    end
    -- (a few pixels left under it: its foot stands on the panel's end)
    local spare = at.dock and at.dock.height - (y + footHeight() + PAD) or 0
    y = foot(y + 3 + (spare > 0 and spare < 46 and spare - 1 or 0), spec)
    -- (a low window: the words before the picture)
    if spec.play and y + PAD - 3 > rootWidget:getHeight() - 8 then
        spec.play = nil
        return K.show(spec, at)
    end
    card:setSize({ width = width, height = y + PAD - 3 })
    place(at)
    if stage then
        shown.values.light = lightRow
        -- (the mouse crossing the board starts nothing)
        sceneEvent = scheduleEvent(function()
            sceneEvent = nil
            TramaScene.show(stage, spec.play, shown.values)
        end, 90)
    end
    altEvent = cycleEvent(watchAlt, 60)
    watchAlt()
end
