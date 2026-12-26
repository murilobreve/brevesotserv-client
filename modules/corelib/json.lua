--
-- json.lua
--
-- Copyright (c) 2020 rxi
--
-- Permission is hereby granted, free of charge, to any person obtaining a copy of
-- this software and associated documentation files (the "Software"), to deal in
-- the Software without restriction, including without limitation the rights to
-- use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies
-- of the Software, and to permit persons to whom the Software is furnished to do
-- so, subject to the following conditions:
--
-- The above copyright notice and this permission notice shall be included in all
-- copies or substantial portions of the Software.
--
-- THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
-- IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
-- FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
-- AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
-- LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
-- OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
-- SOFTWARE.
--
json = {
    _version = '0.1.2'
}

-------------------------------------------------------------------------------
-- Encode
-------------------------------------------------------------------------------

local encode

local escape_char_map = {
    ['\\'] = '\\',
    ['"'] = '"',
    ['\b'] = 'b',
    ['\f'] = 'f',
    ['\n'] = 'n',
    ['\r'] = 'r',
    ['\t'] = 't'
}

local escape_char_map_inv = {
    ['/'] = '/'
}
for k, v in pairs(escape_char_map) do
    escape_char_map_inv[v] = k
end

local function escape_char(c)
    return '\\' .. (escape_char_map[c] or string.format('u%04x', c:byte()))
end

local function encode_nil(val)
    return 'null'
end

local function encode_table(val, stack)
    local res = {}
    stack = stack or {}

    -- Circular reference?
    if stack[val] then
        error('circular reference')
    end

    stack[val] = true

    if rawget(val, 1) ~= nil or next(val) == nil then
        -- Treat as array -- check keys are valid and it is not sparse
        local n = 0
        for k in pairs(val) do
            if type(k) ~= 'number' then
                error('invalid table: mixed or invalid key types')
            end
            n = n + 1
        end
        if n ~= #val then
            error('invalid table: sparse array')
        end
        -- Encode
        for i, v in ipairs(val) do
            table.insert(res, encode(v, stack))
        end
        stack[val] = nil
        return '[' .. table.concat(res, ',') .. ']'

    else
        -- Treat as an object
        for k, v in pairs(val) do
            if type(k) ~= 'string' then
                error('invalid table: mixed or invalid key types')
            end
            table.insert(res, encode(k, stack) .. ':' .. encode(v, stack))
        end
        stack[val] = nil
        return '{' .. table.concat(res, ',') .. '}'
    end
end

local function encode_string(val)
    return '"' .. val:gsub('[%z\1-\31\\"]', escape_char) .. '"'
end

local function encode_number(val)
    -- Check for NaN, -inf and inf
    if val ~= val or val <= -math.huge or val >= math.huge then
        error('unexpected number value \'' .. tostring(val) .. '\'')
    end
    return string.format('%.14g', val)
end

local type_func_map = {
    ['nil'] = encode_nil,
    ['table'] = encode_table,
    ['string'] = encode_string,
    ['number'] = encode_number,
    ['boolean'] = tostring
}

encode = function(val, stack)
    local t = type(val)
    local f = type_func_map[t]
    if f then
        return f(val, stack)
    end
    error('unexpected type \'' .. t .. '\'')
end

function json.encode(val)
    return (encode(val))
end

-------------------------------------------------------------------------------
-- Decode
-------------------------------------------------------------------------------

local parse

local function create_set(...)
    local res = {}
    for i = 1, select('#', ...) do
        res[select(i, ...)] = true
    end
    return res
end

local byte, find, sub, match = string.byte, string.find, string.sub, string.match
local escape_chars = create_set('\\', '/', '"', 'b', 'f', 'n', 'r', 't', 'u')
local literals = create_set('true', 'false', 'null')

local literal_map = {
    ['true'] = true,
    ['false'] = false,
    ['null'] = nil
}

-- (The searches are the string library's, not a letter at a time: the lists the
-- server sends at the login are tens of KB each, and reading them stopped the
-- game for a moment right after entering.)

-- the first position from idx on that is not a space
local function next_token(str, idx)
    local b = byte(str, idx)
    if b ~= 32 and b ~= 10 and b ~= 13 and b ~= 9 then
        return b and idx or #str + 1
    end
    return find(str, '[^ \t\r\n]', idx) or #str + 1
end

-- the end of a number or a word: the first position after it
local function next_delim(str, idx)
    return find(str, '[ \t\r\n%]},]', idx) or #str + 1
end

local function decode_error(str, idx, msg)
    local line_count = 1
    local col_count = 1
    for i = 1, idx - 1 do
        col_count = col_count + 1
        if str:sub(i, i) == '\n' then
            line_count = line_count + 1
            col_count = 1
        end
    end
    error(string.format('%s at line %d col %d', msg, line_count, col_count))
end

local function codepoint_to_utf8(n)
    -- http://scripts.sil.org/cms/scripts/page.php?site_id=nrsi&id=iws-appendixa
    local f = math.floor
    if n <= 0x7f then
        return string.char(n)
    elseif n <= 0x7ff then
        return string.char(f(n / 64) + 192, n % 64 + 128)
    elseif n <= 0xffff then
        return string.char(f(n / 4096) + 224, f(n % 4096 / 64) + 128, n % 64 + 128)
    elseif n <= 0x10ffff then
        return string.char(f(n / 262144) + 240, f(n % 262144 / 4096) + 128, f(n % 4096 / 64) + 128, n % 64 + 128)
    end
    error(string.format('invalid unicode codepoint \'%x\'', n))
end

local function parse_unicode_escape(s)
    local n1 = tonumber(s:sub(1, 4), 16)
    local n2 = tonumber(s:sub(7, 10), 16)
    -- Surrogate pair?
    if n2 then
        return codepoint_to_utf8((n1 - 0xd800) * 0x400 + (n2 - 0xdc00) + 0x10000)
    else
        return codepoint_to_utf8(n1)
    end
end

local function parse_string(str, i)
    local k = i + 1
    local j = find(str, '[%z\1-\31"\\]', k)
    -- most have nothing to escape
    if j and byte(str, j) == 34 then
        return sub(str, k, j - 1), j + 1
    end

    local parts, n = {}, 0
    while j do
        local x = byte(str, j)
        if x < 32 then
            decode_error(str, j, 'control character in string')
        end
        n = n + 1
        parts[n] = sub(str, k, j - 1)
        if x == 34 then -- `"`: End of string
            return table.concat(parts), j + 1
        end

        -- `\`: Escape
        j = j + 1
        local c = sub(str, j, j)
        n = n + 1
        if c == 'u' then
            local hex = match(str, '^[dD][89aAbB]%x%x\\u%x%x%x%x', j + 1) or match(str, '^%x%x%x%x', j + 1) or
                            decode_error(str, j - 1, 'invalid unicode escape in string')
            parts[n] = parse_unicode_escape(hex)
            j = j + #hex
        else
            if not escape_chars[c] then
                decode_error(str, j - 1, 'invalid escape char \'' .. c .. '\' in string')
            end
            parts[n] = escape_char_map_inv[c]
        end
        k = j + 1
        j = find(str, '[%z\1-\31"\\]', k)
    end

    decode_error(str, i, 'expected closing quote for string')
end

local function parse_number(str, i)
    local x = next_delim(str, i)
    local s = str:sub(i, x - 1)
    local n = tonumber(s)
    if not n then
        decode_error(str, i, 'invalid number \'' .. s .. '\'')
    end
    return n, x
end

local function parse_literal(str, i)
    local x = next_delim(str, i)
    local word = str:sub(i, x - 1)
    if not literals[word] then
        decode_error(str, i, 'invalid literal \'' .. word .. '\'')
    end
    return literal_map[word], x
end

local function parse_array(str, i)
    local res = {}
    local n = 1
    i = i + 1
    while 1 do
        local x
        i = next_token(str, i)
        -- Empty / end of array?
        if byte(str, i) == 93 then
            i = i + 1
            break
        end
        -- Read token
        x, i = parse(str, i)
        res[n] = x
        n = n + 1
        -- Next token
        i = next_token(str, i)
        local chr = byte(str, i)
        i = i + 1
        if chr == 93 then
            break
        end
        if chr ~= 44 then
            decode_error(str, i, 'expected \']\' or \',\'')
        end
    end
    return res, i
end

local function parse_object(str, i)
    local res = {}
    i = i + 1
    while 1 do
        local key, val
        i = next_token(str, i)
        -- Empty / end of object?
        if byte(str, i) == 125 then
            i = i + 1
            break
        end
        -- Read key
        if byte(str, i) ~= 34 then
            decode_error(str, i, 'expected string for key')
        end
        key, i = parse(str, i)
        -- Read ':' delimiter
        i = next_token(str, i)
        if byte(str, i) ~= 58 then
            decode_error(str, i, 'expected \':\' after key')
        end
        i = next_token(str, i + 1)
        -- Read value
        val, i = parse(str, i)
        -- Set
        res[key] = val
        -- Next token
        i = next_token(str, i)
        local chr = byte(str, i)
        i = i + 1
        if chr == 125 then
            break
        end
        if chr ~= 44 then
            decode_error(str, i, 'expected \'}\' or \',\'')
        end
    end
    return res, i
end

local char_func_map = {
    [34] = parse_string,
    [48] = parse_number,
    [49] = parse_number,
    [50] = parse_number,
    [51] = parse_number,
    [52] = parse_number,
    [53] = parse_number,
    [54] = parse_number,
    [55] = parse_number,
    [56] = parse_number,
    [57] = parse_number,
    [45] = parse_number,
    [116] = parse_literal,
    [102] = parse_literal,
    [110] = parse_literal,
    [91] = parse_array,
    [123] = parse_object
}

parse = function(str, idx)
    local f = char_func_map[byte(str, idx)]
    if f then
        return f(str, idx)
    end
    decode_error(str, idx, 'unexpected character \'' .. sub(str, idx, idx) .. '\'')
end

function json.decode(str)
    if type(str) ~= 'string' then
        error('expected argument of type string, got ' .. type(str))
    end
    -- the engine's reader, many times faster; what it does not take, and a
    -- client without it, goes on below
    if readjson then
        local read, value = readjson(str)
        if read then
            return value
        end
    end
    local res, idx = parse(str, next_token(str, 1))
    idx = next_token(str, idx)
    if idx <= #str then
        decode_error(str, idx, 'trailing garbage')
    end
    return res
end

return json
