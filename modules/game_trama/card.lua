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
local TEXT, SOFT, HEAD, TERM, BAD, GOLD = '#dcd8d2', '#c0bbb4', '#f6f2ea', '#ecd59a', '#ff9f62', '#ffd45a'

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

-- text over as many lines as it needs, its [words] in their own colour;
-- returns its height and how wide its longest line is
local function rich(parent, x, y, width, text, colour, font)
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
            made = made .. ((i > 1 and not piece.glue) and ' ' or '') .. (piece[2] and ('{' .. piece[1] .. ', ' .. TERM .. '}') or piece[1])
        end
        table.insert(out, made)
    end
    local final = table.concat(out, '\n')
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

local function showWords()
    if words then
        words:destroy()
        words = nil
    end
    if not shown or #shown.terms == 0 then
        return
    end
    words = g_ui.createWidget('TramaTerms', rootWidget)
    local spec, y = shown.spec, PAD
    local w = W
    for i, entry in ipairs(shown.terms) do
        if i > 1 then
            plate(words, PAD, y + 5, w - 2 * PAD, 1, '#ffffff14')
            y = y + 11
        end
        image(words, TramaScene.icon(entry.icon), PAD, y + 1, 32)
        local spell = entry.spell
        word(words, PAD + 42, y, spell and spell.name or spec.say(entry.name), BOLD, spell and '#d8c0ff' or TERM)
        local height = rich(words, PAD + 42, y + 16, w - 2 * PAD - 42, spell and spell.text or spec.say(entry.text), TEXT)
        if spell then
            word(words, PAD + 42, y + 17 + height, spell.price, BODY, SOFT)
            height = height + 15
        end
        y = y + math.max(34, 16 + height)
    end
    local h = y + PAD
    words:setSize({ width = w, height = h })
    -- under the card, as its next page; over it where there is no room below;
    -- else beside it, away from the bonus
    local at, root = card:getRect(), rootWidget
    local x, top = at.x, at.y + at.height + 4
    if top + h > root:getHeight() - 4 then
        top = at.y - h - 4
    end
    if top < 4 or shown.at.dock and top < at.y then
        x = shown.side < 0 and at.x - w - 4 or at.x + at.width + 4
        if x < 4 or x + w > root:getWidth() - 4 then
            x = shown.side < 0 and at.x + at.width + 4 or at.x - w - 4
        end
        if x < 4 or x + w > root:getWidth() - 4 then
            x = math.max(4, math.min(root:getWidth() - w - 4, at.x)) -- (a narrow window: over the card)
        end
        top = math.max(4, math.min(at.y + at.height - h, root:getHeight() - h - 4))
        local spot = shown.at.spot
        if spot and spot.x + spot.width > x and spot.y + spot.height > top then
            top = at.y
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
    if face and face.plate then
        image(card, '/game_trama/images/scene_plate', x + 1, y + 1, 53, 47):setImageColor(face.plate)
    end
    if face then
        image(card, face.source, x + math.floor((56 - face.w) / 2), y + math.floor((50 - face.h) / 2), face.w, face.h, face.clip)
    end
    x = x + 66
    word(card, x, y, spec.name, BIG, spec.colour or '#ffffff')
    word(card, x, y + 17, spec.kind, BODY, SOFT)
    for _, tag in ipairs(spec.tags or {}) do
        if tag.icon then
            image(card, tag.icon, x, y + 33, 16)
            x = x + 19 + word(card, x + 19, y + 34, tag.name, BODY, TEXT) + 9
        end
    end
    return y + ((spec.tags and #spec.tags > 0 or face and (face.plate or face.h > 40)) and 52 or 36)
end

-- what it is for in one line, its number the largest thing on the card:
-- 'Mata abaixo de *20%* de vida'
local function headline(y, text)
    local function draw(size, font, mute)
        local x = PAD + 1
        for before, mark in (text .. '*'):gmatch('([^%*]*)(%*)') do
            shown.odd = not shown.odd
            local lead, tail = before:match('^%s') and 6 or 0, before:match('%s$') and 6 or 0
            before = before:match('^%s*(.-)%s*$')
            if before ~= '' then
                local w, label
                x = x + lead
                if shown.odd then
                    w, label = word(card, x, y + (size > 16 and 6 or 3), before, font, HEAD)
                else
                    w, label = number(card, x, y, before, GOLD, size)
                end
                x = x + w + tail
                if mute then
                    label:destroy()
                end
            end
        end
        shown.odd = nil
        return x - PAD
    end
    if draw(19, BOLD, true) <= IN then
        draw(19, BOLD)
        return y + 27
    end
    draw(16, BODY)
    return y + 23
end

-- a bonus with no headline of its own: its first part stands there instead,
-- what makes it happen over what it gives, the number as large as a headline's.
-- Returns where it ends and how many blocks it took
local function lead(y, blocks)
    local taken = 0
    for i, info in ipairs(blocks) do
        if info.bad then
            break
        end
        taken = i
        if info.when then
            image(card, TramaScene.icon(info.when.icon), PAD + 1, y, 16)
            local right = IN
            if info.when.wait then
                local w = widthOf(info.when.wait, BODY)
                word(card, PAD + IN - w - 2, y + 1, info.when.wait, BODY, SOFT)
                right = right - w - 8
            end
            y = y + rich(card, PAD + 22, y + 1, right - 22, info.when.text, HEAD) + 4
        end
        for n, line in ipairs(info) do
            local x = PAD + 1
            if n == 1 then
                if line.value ~= '' then
                    x = x + number(card, x, y - 1, line.value, line.bad and BAD or GOLD, 19) + 7
                else
                    image(card, TramaScene.icon(line.icon), x, y + 3, 16)
                    x = x + 22
                end
                y = y + math.max(27, rich(card, x, y + 6, PAD + IN - x, line.text, TEXT) + 11)
            else
                image(card, TramaScene.icon(line.icon), x, y, 16)
                x = x + 22
                if line.value ~= '' then
                    x = x + number(card, x, y - 1, line.value, line.bad and BAD or '#ffffff') + 6
                end
                y = y + math.max(19, rich(card, x, y + 2, PAD + IN - x - 2, line.text, TEXT) + 5)
            end
        end
        -- (a condition alone governs what follows: they come together)
        if #info > 0 then
            break
        end
    end
    return y + 1, taken
end

local function banner(y, text, colour)
    local strip = plate(card, PAD, y, IN, 20, colour .. '30')
    local h = rich(strip, 8, 3, IN - 16, text, colour)
    strip:setHeight(h + 6)
    return y + h + 12
end

local function teach(y, spell, spec)
    local box = plate(card, PAD, y, IN, 20, '#b88cff1c')
    image(box, TramaScene.icon('spell'), 5, 3, 16)
    local x = 27 + word(box, 27, 4, spec.spellWord, BOLD, '#d8c0ff')
    local label = put(g_ui.createWidget('UILabel', box), 0, 4, 1, 14)
    label:setFont(BODY)
    label:setColor('#f0b400')
    label:setText(spell.words)
    local w = label:getTextSize().width
    label:setWidth(w + 1)
    local top = 20
    if x + 8 > IN - w - 7 then -- (both long: the words under the name)
        label:setMarginLeft(27)
        label:setMarginTop(18)
        top = 33
    else
        label:setMarginLeft(IN - w - 7)
    end
    local h = rich(box, 27, top, IN - 34, spell.short, TEXT)
    box:setHeight(top + h + 4)
    return y + top + h + 4 + 6
end

-- what makes it happen and what it gives in one row, where both fit
local function oneRow(y, info)
    local line = info[1]
    local wide = 26 + widthOf(info.when.text, BODY)
    local gives = 20 + (line.value ~= '' and widthOf(line.value) + 7 or 0) + widthOf(line.text, BODY)
    if info.when.wait or line.icon == info.when.icon or wide + gives + 18 > IN then
        return
    end
    local strip = plate(card, PAD, y, IN, 21, '#ffffff0e')
    image(strip, TramaScene.icon(info.when.icon), 4, 2, 16)
    rich(strip, 26, 4, IN - 26, info.when.text, HEAD)
    local x = IN - gives - 6
    image(strip, TramaScene.icon(line.icon), x, 2, 16)
    x = x + 20
    if line.value ~= '' then
        x = x + number(strip, x, 1, line.value, line.bad and BAD or '#ffffff') + 6
    end
    rich(strip, x, 4, IN - x, line.text, TEXT)
    return y + 25
end

local function block(y, info, indent)
    if info.when and #info == 1 then
        local below = oneRow(y, info)
        if below then
            return below
        end
    end
    if info.when then
        local strip = plate(card, PAD, y, IN, 20, info.bad and '#ff9a5a16' or '#ffffff0e')
        image(strip, TramaScene.icon(info.when.icon), 4, 2, 16)
        local right = IN - 6
        if info.when.wait then
            local label = put(g_ui.createWidget('UILabel', strip), 0, 3, 1, 14)
            label:setFont(BODY)
            label:setColor(SOFT)
            label:setText(info.when.wait)
            local w = label:getTextSize().width
            label:setWidth(w + 1)
            label:setMarginLeft(right - w)
            right = right - w - 8
        end
        local h = rich(strip, 26, 3, right - 26, info.when.text, HEAD)
        strip:setHeight(h + 6)
        y = y + h + 9
    end
    -- (two short costs share a row)
    local half = 0
    local function wide(line)
        return 22 + widthOf(line.value) + 7 + widthOf(line.text, BODY)
    end
    indent = info.bad and 4 or indent
    for i, line in ipairs(info) do
        local x = PAD + indent + half
        image(card, TramaScene.icon(line.icon), x, y, 16)
        x = x + 22
        if line.value ~= '' then
            x = x + number(card, x, y - 1, line.value, (info.bad or line.bad) and BAD or '#ffffff') + 6
        end
        local mine, other = wide(line), info[i + 1] and info.bad and wide(info[i + 1])
        if half == 0 and other and indent + mine + 10 + other <= IN then
            rich(card, x, y + 2, IN, line.text, TEXT)
            half = math.floor(math.max(mine + 10, math.min(IN / 2, IN - indent - other)))
        else
            local h = rich(card, x, y + 2, PAD + IN - x - 2, line.text, TEXT)
            y = y + math.max(19, h + 5)
            half = 0
        end
    end
    return y + (info.bad and 1 or 4)
end

local function omens(y, list, say)
    local step, cells = IN / 2, {}
    for i, omen in ipairs(list) do
        local cx, cy = PAD + ((i - 1) % 2) * step, y + math.floor((i - 1) / 2) * 38
        local box = plate(card, cx + ((i - 1) % 2), cy, step - 2, 36, '#ffffff0c')
        box:setBorderWidth(1)
        box:setBorderColor('#00000000')
        image(box, TramaScene.icon(omen[1]), 2, 5, 27, 27, '2 2 27 27')
        local x = 32 + word(box, 32, 4, say({ omen[5], omen[6] }), BODY, HEAD) + 6
        number(box, x, 2, omen[2], omen[1] == 'omen1' and BAD or '#ffffff')
        rich(box, 32, 19, step - 33, say({ omen[3], omen[4] }), TEXT)
        cells[i] = box
    end
    shown.spec.values.omen = function(n)
        for i, box in ipairs(cells) do
            if not box:isDestroyed() then
                box:setBorderColor(i == n and '#ffd45a' or '#00000000')
                box:setBackgroundColor(i == n and '#ffd45a22' or '#ffffff0c')
            end
        end
    end
    return y + 118
end

local function foot(y, spec)
    plate(card, PAD, y, IN, 1, '#ffffff1c')
    y = y + 6
    local state = spec.state
    local x = PAD + 2
    if state.icon then
        image(card, TramaScene.icon(state.icon), x, y, 16)
        x = x + 21
    end
    x = x + word(card, x, y, state.text, BIG, state.colour) + 6
    if state.sub then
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
    y = y + 20
    if #shown.terms > 0 then
        local alt = image(card, '/game_trama/images/scene_key', PAD, y + 2, 30, 18)
        word(alt, 7, 1, 'Alt', BODY, '#ffffff')
        local lead = word(card, PAD + 37, y + 4, spec.altWord, BODY, SOFT) + 4
        local names = {}
        for _, entry in ipairs(shown.terms) do
            table.insert(names, entry.spell and spec.spellWord or spec.say(entry.name))
        end
        local label = put(g_ui.createWidget('UILabel', card), PAD + 37 + lead, y + 4, 1, 14)
        label:setFont(BODY)
        label:setColor(TERM)
        local text
        repeat
            text = table.concat(names, ', ')
            label:setText(text)
            table.remove(names)
        until label:getTextSize().width <= IN - 40 - lead or #names == 0
        label:setSize(label:getTextSize())
        y = y + 22
    end
    return y
end

-- `at` is the rectangle the card stands beside, or `at.dock` the panel it
-- takes the place of: from the board it always opens there, so nothing he
-- points at, nor the way to it, is ever under it
local function place(at)
    local root = rootWidget
    local w, h = card:getWidth(), card:getHeight()
    if at.dock then
        shown.side = -1
        local x = math.min(root:getWidth() - w - 4, at.dock.x + at.dock.width - w)
        local y = math.max(4, math.min(root:getHeight() - h - 4, at.dock.y))
        card:setPosition({ x = math.floor(x), y = math.floor(y) })
        card:raise()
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
    shown = { spec = spec, side = 1, at = at }
    shown.terms = termsOf(spec)
    local y = header(spec)
    if spec.banner then
        y = banner(y, spec.banner[1], spec.banner[2])
    end
    local taken = 0
    if spec.gist then
        y = headline(y + 1, spec.gist)
    elseif spec.blocks then
        y, taken = lead(y + 3, spec.blocks)
    end
    local stage
    if spec.play then
        stage = plate(card, PAD, y, TramaScene.WIDTH, TramaScene.HEIGHT, '#14110f')
        stage:setClipping(true)
        local frame = plate(card, PAD, y, TramaScene.WIDTH, TramaScene.HEIGHT, '#00000000')
        frame:setBorderWidth(1)
        frame:setBorderColor('#00000090')
        y = y + TramaScene.HEIGHT + 7
    end
    if spec.teach then
        y = teach(y, spec.teach, spec)
    end
    local cost = false
    -- (one indent on a card: the rows of a block without a strip too)
    local indent = 4
    for i, each in ipairs(spec.blocks or {}) do
        indent = i > taken and each.when and 14 or indent
    end
    if spec.text then
        y = y + rich(card, PAD, y, IN, spec.text, TEXT) + 6
    end
    for i, each in ipairs(spec.blocks or {}) do
        if each.bad and not cost then
            cost = true
            if spec.omens then
                y = omens(y, spec.omens, spec.say)
            end
            local w = word(card, PAD + 2, y, spec.costWord, BODY, BAD)
            plate(card, PAD + w + 9, y + 7, IN - w - 9, 1, '#ff9a5a40')
            y = y + 18
        end
        if i > taken then
            y = block(y, each, indent)
        end
    end
    if spec.dim then
        for _, child in ipairs(card:getChildren()) do
            child:setOpacity(0.6)
        end
    end
    y = foot(y + 1, spec)
    -- (a low window: the words before the picture)
    if spec.play and y + PAD - 3 > rootWidget:getHeight() - 8 then
        spec.play = nil
        return K.show(spec, at)
    end
    card:setSize({ width = W, height = y + PAD - 3 })
    place(at)
    if stage then
        -- (the mouse crossing the board starts nothing)
        sceneEvent = scheduleEvent(function()
            sceneEvent = nil
            TramaScene.show(stage, spec.play, spec.values)
        end, 90)
    end
    altEvent = cycleEvent(watchAlt, 60)
    watchAlt()
end
