-- Turns a bonus's sentence and its scheme (schemes.lua) into the lines the card
-- shows. No widget here: tools/trama/schemes_test.lua runs it outside the
-- client too.

TramaScheme = TramaScheme or {}
local M = TramaScheme

-- the numbers of a text, in order, as written: '+10,5%', '-8%', '3'
function M.numbers(text)
    local list = {}
    text = tostring(text or '')
    local at = 1
    while true do
        local from, to = text:find('%d+', at)
        if not from then
            return list
        end
        local _, decimals = text:find('^[%.,]%d+', to + 1)
        to = decimals or to
        if text:sub(to + 1, to + 1) == '%' then
            to = to + 1
        end
        local sign = text:sub(from - 1, from - 1)
        local before = from > 2 and text:sub(from - 2, from - 2) or ' '
        if (sign == '+' or sign == '-') and before:find('[%s%(]') then
            from = from - 1
        end
        table.insert(list, text:sub(from, to))
        at = to + 1
    end
end

-- what is left of a text without its numbers, as a short sum: a balance patch
-- that moves only numbers keeps it, new words change it. Letters with accents
-- are left out: the server's files are UTF-8, what it sends is Latin-1
function M.sum(text, cost)
    local bare = (tostring(text or '') .. '|' .. tostring(cost or '')):gsub('[%+%-]?%d+[%.,]?%d*%%?', '#'):gsub('[\128-\255]', ''):gsub('%s+', ' ')
    local h = 5381
    for i = 1, #bare do
        h = (h * 33 + bare:byte(i)) % 4294967296
    end
    return string.format('%08x', h)
end

-- '+0,4%' three times: '+1,2%'
function M.times(value, by)
    local sign, number, unit = tostring(value):match('^([%+%-]?)([%d%.,]+)(%%?)$')
    if not number then
        return value
    end
    local n = tonumber((number:gsub(',', '.'))) * by
    local text = math.abs(n - math.floor(n + 0.5)) < 0.001 and string.format('%d', math.floor(n + 0.5)) or (string.format('%.2f', n):gsub('0+$', ''))
    if not number:find('%.') then
        text = text:gsub('%.', ',')
    end
    return sign .. text .. unit
end

-- $1 is the text's first number, #1 the cost's, $1*10 ten times it
function M.fill(words, text, cost)
    return (tostring(words):gsub('([%$#])(%d+)(%*?)(%d*)', function(kind, index, star, by)
        local value = (kind == '$' and text or cost)[tonumber(index)]
        if not value then
            return '?'
        end
        if star == '*' and by ~= '' then
            return M.times(value, tonumber(by))
        end
        return value .. star .. by
    end))
end

-- the values that are words, in English
M.VALUES = {
    ['Mata'] = 'Kills', ['Puxa'] = 'Pulls', ['Pronto'] = 'Ready', ['Lento'] = 'Slows', ['Explode'] = 'Bursts',
    ['Maior'] = 'Wider', ['Limpa'] = 'Cures', ['Ataca'] = 'Attack', ['Enche'] = 'Full', ['Zera'] = 'Zero',
    ['Revida'] = 'Hits back', ['Rola'] = 'Rolls', ['Fogo'] = 'Fire', ['Não'] = 'Not', ['Grátis'] = 'Free',
}

-- a scheme's blocks in one language with the numbers in: a list of
-- { bad = the cost's, when = { icon, text, wait }, { icon, value, text }... }
-- (`convert`: this file's UTF-8 to the letters of the texts)
function M.blocks(scheme, textPt, costPt, english, convert)
    local text, cost = M.numbers(textPt), M.numbers(costPt)
    local which = english and 2 or 1
    local function say(words)
        local out = M.fill(convert and convert(words) or words, text, cost)
        if english then
            out = out:gsub('(%d),(%d)', '%1.%2')
        end
        return (out:gsub('%-%-', '-'):gsub('%-%+', '-'):gsub('%+%+', '+'):gsub('%+%-', '-'))
    end
    local list = {}
    local function add(blocks, bad)
        -- what always holds first: after a condition it read as part of it.
        -- (A first strip with no line of its own governs all that follow)
        local order = {}
        local governed = blocks[1] and blocks[1][1] and not blocks[1][2]
        for pass = 1, 2 do
            for _, block in ipairs(blocks) do
                if governed and pass == 1 or not governed and (block[1] == nil and not block.after) == (pass == 1) then
                    table.insert(order, block)
                end
            end
        end
        for _, block in ipairs(order) do
            local out = { bad = bad }
            local when = block[1]
            if when then
                out.when = { icon = when[1], text = say(when[1 + which] or when[2]), wait = when[4] and say(when[4][which]) or nil, kin = when.kin }
            end
            for i = 2, table.maxn(block) do
                local line = block[i]
                if line then
                    local value = line[2] or ''
                    if english then
                        value = line.en or M.VALUES[value] or value
                    end
                    table.insert(out, { icon = line[1], value = say(value), text = say(line[2 + which] or line[3] or ''), bad = line.bad, brief = line.brief and say(line.brief[which]) })
                end
            end
            table.insert(list, out)
        end
    end
    add(scheme, false)
    add(scheme.cost or {}, true)
    if scheme.rule then
        list.rule = { icon = scheme.rule[1], text = say(scheme.rule[1 + which]) }
    end
    -- the same number lost on two or three things: said once
    local first = {}
    for _, block in ipairs(list) do
        for i = #block, 1, -1 do
            local line = block[i]
            if block.bad and not block.when and line.brief then
                local same = first[line.value]
                if same then
                    table.insert(same.of, 1, line.brief)
                    table.remove(same.block, same.at())
                end
                first[line.value] = { of = same and same.of or { line.brief }, block = block, line = line, at = function()
                    for n, each in ipairs(block) do
                        if each == line then
                            return n
                        end
                    end
                end }
            end
        end
    end
    for _, same in pairs(first) do
        if #same.of > 1 then
            local last = table.remove(same.of)
            local glue = last:find(english and ' and ' or ' e ', 1, true) and ', ' or english and ' and ' or ' e '
            same.line.icon = 'dmg'
            same.line.text = (english and 'damage to ' or 'de dano em ') .. table.concat(same.of, ', ') .. glue .. last
        end
    end
    return list
end
