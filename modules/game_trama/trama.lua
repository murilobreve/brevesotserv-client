-- A Trama: the window where a player sees, plans and changes his build.
-- The server is data-otservbr-global/scripts/trama/04_window.lua (extended
-- opcode 140, JSON, Latin-1; every message with an example in TABULEIRO's
-- PROTOCOLO.md):
--   client -> open [board = 1], apply { slot, knots, activate }, swap
--             { slot }, rename { slot, name }, preview { code }
--   server -> board (static, in parts, once a session), state (after open
--             and every change), refuse { what, why, text, cooldown },
--             preview, link (somebody near said !trama <code>), show
--             (!trama: open it)
-- The geometry and the two rules are geom.lua, the drawing board.lua, the
-- words of the numbers vocab.lua. The server validates every build.
-- One click turns a bonus on with its whole way, the next one turns it off,
-- and the change goes to the server by itself (2026-12-24, players could not
-- link: they tied dots of 12 px one by one and forgot to press Apply).
-- Our texts are Portuguese and English pairs in UTF-8 here (latin1() at the
-- boundary); the server's come Latin-1 already.

local OPCODE = 140

local window, panelButton
local rawBoard -- the board message being joined: { parts = { [i] = msg }, count }
local board -- TramaGeom board
local boardVersion
local state -- the server's last state
local slot = 1 -- the build shown in the window
local plan -- the set of knots shown: the tab's build with his last clicks
local planned = false -- the server does not have these clicks yet
local waiting = {} -- [slot] = set: the changes on their way to the server
local history = {} -- [slot] = { set, ... }: what Undo goes back to
local changedFrom -- the set before the last clicks: the numbers show what changed, for a moment
local preview -- { name, knots set, code, voc }
local filterTag, searchText
local hoverTag -- the filter's tag under the mouse: shown as if chosen
local openGroup = 'ataque' -- 'ataque' | 'defesa' | 'sustento' | nil (Ataque opens first: the panel had room for its numbers and showed none)
local openEvent, messageEvent, sendEvent, diffEvent
local hover -- { kind, id, pos }: what the mouse is on
local pending -- 'swap' | 'rename' | 'preview' while the server is asked
local sent -- { slot, set, at }: the change the server is asked for
local restUntil = 0 -- a point can be taken out again from then on (in a fight, 10 s apart)
local pendingName -- who showed the code being previewed

-- ---------------------------------------------------------------- text

local function latin1(text)
    return (tostring(text or ''):gsub('[\194\195][\128-\191]', function(pair)
        local a, b = pair:byte(1, 2)
        return string.char((a - 194) * 64 + b)
    end))
end

local function isPortuguese()
    local locales = modules.client_locales
    local locale = locales and locales.getCurrentLocale and locales.getCurrentLocale()
    return locale == nil or locale.name == 'pt'
end

-- our own words: Portuguese, English
-- (the format is converted, not the arguments: those are Latin-1 already)
local function T(pt, en, ...)
    local text = latin1((isPortuguese() or not en) and pt or en)
    if select('#', ...) > 0 then
        text = string.format(text, ...)
    end
    return text
end

-- a { pt, en } pair from the server (already Latin-1), or a plain string
local function pair(value)
    if type(value) ~= 'table' then
        return value and tostring(value) or ''
    end
    if not isPortuguese() and value[2] then
        return value[2]
    end
    return value[1] or ''
end

-- The window has two words only, point and bonus (the owner's blind players
-- got lost among knot, cell, Myth, Great Myth and Deed, 2026-12-23): a point
-- is what a level gives and the place it goes to, a bonus is what six of them
-- close

local function formatValue(value, unit)
    value = tonumber(value) or 0
    local text
    if math.abs(value - math.floor(value + 0.5)) < 0.05 then
        text = string.format('%d', math.floor(value + 0.5))
    else
        text = string.format('%.1f', value)
        if isPortuguese() then
            text = text:gsub('%.', ',')
        end
    end
    return (value >= 0 and '+' or '') .. text .. (unit or '')
end

local SECTOR_NAMES = {
    knight = { 'Knight', 'Knight' }, paladin = { 'Paladin', 'Paladin' }, druid = { 'Druid', 'Druid' },
    sorcerer = { 'Sorcerer', 'Sorcerer' }, fortuna = { 'Fortuna', 'Fortune' }, monk = { 'Monk', 'Monk' },
    coracao = { 'Cora\195\167\195\163o', 'Heart' },
}

local function sectorName(sector)
    sector = tostring(sector or '')
    local names = SECTOR_NAMES[sector]
    if names then
        return T(names[1], names[2])
    end
    local a, b = sector:match('^fronteira:(%a+)%-(%a+)$')
    if a and SECTOR_NAMES[a] and SECTOR_NAMES[b] then
        return T('%s e %s', '%s and %s', T(SECTOR_NAMES[a][1], SECTOR_NAMES[a][2]), T(SECTOR_NAMES[b][1], SECTOR_NAMES[b][2]))
    end
    return ''
end

local function kindName(cell)
    if cell.kind == 'grande' then
        return T('Bônus grande', 'Great bonus')
    elseif cell.jurado or cell.slot == 'J1' then
        return T('Voto', 'Vow')
    elseif cell.kind == 'mito' then
        return T('Bônus médio', 'Medium bonus')
    end
    return cell.inert and T('Só caminho', 'Just a path') or T('Bônus pequeno', 'Small bonus')
end

local function cellName(cell)
    local name = pair(cell.name)
    if name == '' then
        return kindName(cell)
    end
    return name
end

-- the player's vocation as the board names its sectors
local VOCATION_SECTORS = { [1] = 'sorcerer', [2] = 'druid', [3] = 'paladin', [4] = 'knight', [5] = 'sorcerer',
    [6] = 'druid', [7] = 'paladin', [8] = 'knight', [9] = 'monk', [10] = 'monk' }

local function myVocation()
    -- a preview is seen as its owner sees it (its corner's vocation)
    if preview and preview.sector then
        return tostring(preview.sector)
    end
    if state and state.voc and state.voc ~= '' then
        return tostring(state.voc):lower()
    end
    local player = g_game.getLocalPlayer()
    return player and VOCATION_SECTORS[player:getVocation()] or nil
end

local function startKnot()
    if not board then
        return nil
    end
    if preview and preview.start then
        return preview.start
    end
    if state and tonumber(state.start) and tonumber(state.start) > 0 and board.knots[tonumber(state.start)] then
        return tonumber(state.start)
    end
    local voc = myVocation()
    return voc and board.starts[voc] or nil
end

-- ---------------------------------------------------------------- send

local lastSend = 0
local sendHook -- the screenshots' stub server (setSendHook); nil in the game
local function send(data)
    if sendHook then
        lastSend = g_clock.millis()
        return sendHook(data)
    end
    local protocol = g_game.getProtocolGame()
    if protocol then
        protocol:sendExtendedJSONOpcode(OPCODE, data)
        lastSend = g_clock.millis()
    end
end

-- ---------------------------------------------------------------- builds

local function buildOf(index)
    return state and state.builds and state.builds[index] or nil
end

-- the knots of the build shown (a set)
local function shownKnots()
    if preview then
        return preview.knots
    end
    local build = buildOf(slot)
    local set = TramaGeom.toSet(build and build.knots or {})
    if not next(set) and startKnot() ~= nil then
        set[startKnot()] = true
    end
    return set
end

local function sameSet(a, b)
    for id in pairs(a) do
        if not b[id] then
            return false
        end
    end
    for id in pairs(b) do
        if not a[id] then
            return false
        end
    end
    return true
end

local function pointsTotal()
    local points = state and state.points
    if type(points) == 'table' then
        return tonumber(points.total) or 0
    end
    return tonumber(points) or 0
end

local function pointsLeft()
    return pointsTotal() - TramaGeom.cost(plan or {}, startKnot())
end

local hintEvent
local blinkHint -- (below, by the banner it lights)
local firstRing -- (below, by the banner too)

-- why nothing can be tied now: the level of the next point, which is not
-- always the next level
local function noPoints()
    local level = state and type(state.next) == 'table' and state.next.level
    if level and pointsTotal() == 0 then
        local first = tonumber(state.next.points) or 1
        return first == 1 and T('Seu primeiro ponto vem no level %d.', 'Your first point comes at level %d.', level)
            or T('Seus primeiros %d pontos vêm no level %d.', 'Your first %d points come at level %d.', first, level)
    end
    if level then
        return T('Sem pontos livres. O próximo vem no level %d.', 'No points left. The next comes at level %d.', level)
    end
    return T('Sem pontos livres: tire um de outro lugar.', 'No points left: take one from elsewhere.')
end

-- the awake cells of the build shown: the server's for the active build,
-- worked out here for another
local function awakeNow()
    if not board then
        return {}
    end
    if preview and preview.awake then
        return preview.awake
    end
    if not preview and slot == (state and state.active) and type(state.awake) == 'table' then
        return TramaGeom.toSet(state.awake)
    end
    return TramaGeom.awake(board, shownKnots())
end

-- the awake cells of a set that do nothing for this character: the
-- server's `idle` for the active build as it is, worked out for a plan
local function idleOf(set, awake)
    if not planned and not preview and state and slot == state.active and type(state.idle) == 'table' and set == plan then
        local out = TramaGeom.idle(board, awake, myVocation())
        for _, entry in ipairs(state.idle) do
            if type(entry) == 'table' and entry[1] then
                out[TramaGeom.idOf(entry[1])] = entry[2]
            end
        end
        return out
    end
    return TramaGeom.idle(board, awake, myVocation())
end

-- ---------------------------------------------------------------- view

local refresh -- forward

-- cells out of the fog: within two of any cell the plan touches
local function nearCells(set)
    local near = {}
    local touched = {}
    for id in pairs(set) do
        local knot = board.knots[id]
        for _, cellId in ipairs(knot and knot.cells or {}) do
            touched[cellId] = true
        end
    end
    for _, cell in ipairs(board.cellList) do
        if touched[cell.id] then
            near[cell.id] = true
            for _, a in ipairs(cell.nbr) do
                near[a] = true
                for _, b in ipairs(board.cells[a].nbr) do
                    near[b] = true
                end
            end
        end
    end
    return near
end

local function searchMatches()
    if not board then
        return nil
    end
    local text = searchText and searchText:lower():gsub('^%s+', ''):gsub('%s+$', '') or ''
    if text ~= '' then
        local found = {}
        for _, cell in ipairs(board.cellList) do
            if cellName(cell):lower():find(text, 1, true) then
                found[cell.id] = true
            end
        end
        return found
    end
    local filterTag = hoverTag or filterTag
    if filterTag then
        local found = {}
        for _, cell in ipairs(board.cellList) do
            for _, tag in ipairs(cell.tags or {}) do
                if TramaBoard.tagKey(tag) == filterTag then
                    found[cell.id] = true
                end
            end
        end
        return found
    end
end

local lastAwakePlan = {}
local walked = 0 -- the points the last click tied (their lights come first)

-- what a click on a bonus or a point would turn on: the points of the whole
-- way there, in order; nil when it can never turn on
local function wayOf(kind, id)
    if kind == 'knot' then
        return TramaGeom.wayTo(board, plan, id, startKnot())
    end
    local cell = board.cells[id]
    if cell.kind == 'grande' and #cell.nbr < 6 then
        return nil
    end
    return TramaGeom.pathTo(board, plan, id, startKnot())
end

local function isOn(kind, id)
    if kind == 'knot' then
        return plan[id] and true or false
    end
    return TramaGeom.awake(board, plan)[id] and true or false
end

-- the bonuses that the points of a way turn on
local function gainsOf(way)
    local gains = {}
    if way and #way > 0 then
        local with = TramaGeom.copy(plan)
        for _, knotId in ipairs(way) do
            with[knotId] = true
        end
        local now = TramaGeom.awake(board, plan)
        for id in pairs(TramaGeom.awake(board, with)) do
            if not now[id] then
                table.insert(gains, id)
            end
        end
    end
    return gains
end

-- the way to what the mouse is on, lit on the board
local function showWay()
    if hover and not preview and not isOn(hover.kind, hover.id) then
        local way = wayOf(hover.kind, hover.id)
        TramaBoard.showWay(way, pointsLeft(), gainsOf(way), hover and hover.kind == 'cell' and hover.id or nil)
    else
        TramaBoard.hideWay()
    end
end

-- the bonuses out of the fog that his points turn on with one click
local function canTurnOn(near, awake)
    local can, left = {}, pointsLeft()
    if preview or left <= 0 then
        return can
    end
    for id in pairs(near) do
        local cell = board.cells[id]
        if not awake[id] and #cell.knots - TramaGeom.ringCount(board, cell, plan) <= left then
            local way = wayOf('cell', id)
            can[id] = way and #way <= left or nil
        end
    end
    return can
end

local function paintBoard(animate)
    if not board or not plan then
        return
    end
    local tied = shownKnots()
    local awakePlan = TramaGeom.awake(board, plan)
    local near = nearCells(plan)
    local view = {
        plan = plan,
        tied = tied,
        awakeNow = awakeNow(),
        awakePlan = awakePlan,
        idle = idleOf(plan, awakePlan),
        start = startKnot(),
        voc = myVocation(),
        near = near,
        can = canTurnOn(near, awakePlan),
        filter = searchMatches(),
        filterIcon = (hoverTag or filterTag) and not (searchText and searchText:find('%S')) and TramaBoard.tagIcon(hoverTag or filterTag) or nil,
    }
    TramaBoard.paint(view)
    -- the moment a ring closes: what the plan has just awakened
    if animate then
        -- (the big ones last: they are what the points were for)
        local delay, big = 0, {}
        for id in pairs(view.awakePlan) do
            if not lastAwakePlan[id] and view.idle[id] ~= 'voc' then
                if board.cells[id].kind == 'grande' then
                    table.insert(big, id)
                else
                    TramaBoard.awaken(id, delay)
                    delay = delay + 180
                end
            end
        end
        local small = delay / 180
        delay = math.min(1100, math.max(delay, walked * 70))
        for _, id in ipairs(big) do
            TramaBoard.awaken(id, delay, small)
            delay, small = delay + 420, 0
        end
    end
    lastAwakePlan = view.awakePlan
    TramaBoard.setBreathing(planned or preview ~= nil)
    showWay()
end

-- ---------------------------------------------------------------- card

local function hideCard()
    TramaCardView.hide()
end

-- `text` in lines of at most `width` px in `label`'s font, two lines at most
local function wrapText(label, text, width, maxLines)
    local lines, line = {}, ''
    for word in tostring(text):gmatch('%S+') do
        local candidate = line == '' and word or (line .. ' ' .. word)
        label:setText(candidate)
        if line ~= '' and label:getTextSize().width > width then
            table.insert(lines, line)
            line = word
        else
            line = candidate
        end
    end
    if line ~= '' then
        table.insert(lines, line)
    end
    if maxLines and #lines > maxLines then
        local last = table.concat(lines, ' ', maxLines)
        lines = { unpack(lines, 1, maxLines - 1) }
        label:setText(last)
        while #last > 3 and label:getTextSize().width > width do
            last = last:sub(1, -2)
            label:setText(last .. '...')
        end
        table.insert(lines, label:getText())
    end
    return table.concat(lines, '\n'), #lines
end

-- a stat's name, unit and group: the server's words if the board brought
-- them, else vocab.lua's
local function statInfo(stat)
    local info = board and board.stats and board.stats[stat]
    if type(info) == 'table' then
        local name = info.name or { info.pt or info[1], info.en or info[2] }
        return pair(name), info.unit or info[3] or '', info.group or info[4]
    end
    local known = TramaVocab.stats[stat]
    if known then
        return T(known[1], known[2]), known[3], known[4]
    end
    return tostring(stat):gsub('_', ' '), '', nil
end

local function statLabel(stat)
    local name, unit = statInfo(stat)
    return name, unit
end

local function whenLabel(id)
    local base, op, n = tostring(id):match('^([%w_]+)([>=<]+)(%d+)$')
    if base then
        local info = board and board.when and board.when[base]
        local text = type(info) == 'table' and pair(info) or (TramaVocab.when[base] and T(TramaVocab.when[base][1], TramaVocab.when[base][2])) or base
        if text:find('%%s') then
            return (text:gsub('%%s', (op == '>=' and n .. '+' or n)))
        end
        return text .. ' ' .. op .. n
    end
    local info = board and board.when and board.when[id]
    if type(info) == 'table' then
        return pair(info.name or info)
    end
    local known = TramaVocab.when[id]
    if known then
        return T(known[1], known[2])
    end
    return tostring(id):gsub('_', ' ')
end

local SERVER_TAG = { aco = 'a\231o', area = '\225rea' } -- our keys as the server spells them (Latin-1)

local function tagName(tag)
    local key = TramaBoard.tagKey(tag) or tostring(tag)
    local info = board and board.tags and (board.tags[tag] or board.tags[SERVER_TAG[key] or key])
    if type(info) == 'table' then
        return pair(info)
    end
    local known = TramaVocab.tags[key]
    if known then
        return T(known[1], known[2])
    end
    return tostring(tag)
end

-- what a click would do: { icon, text, colour, note } for the card's foot
local function clickState(kind, id)
    if isOn(kind, id) then
        local note = ''
        if not preview then
            local rest = kind == 'cell' and TramaGeom.turnOff(board, plan, id, startKnot())
            if kind ~= 'cell' then
                rest = false
            end
            local back = rest and TramaGeom.count(plan) - TramaGeom.count(rest) or 0
            note = rest == nil and T('Não desliga, outros dependem', 'Stays on, others depend on it') or back == 1 and T('Clique desliga, +1 ponto', 'Click turns off, +1 point') or back > 1 and T('Clique desliga, +%d pontos', 'Click turns off, +%d points', back) or T('Clique para desligar', 'Click to turn it off')
        end
        return { icon = 'on', text = T('Ligado', 'On'), colour = '#7ce07c', note = note }
    end
    if preview then
        return { text = T('Fora desta build', 'Not in this build'), colour = '#cdc9c2' }
    end
    local way = wayOf(kind, id)
    if not way then
        return { icon = 'blocked', text = T('Não liga', 'Never on'), colour = '#ff7a6a', note = T('na borda, faltam vizinhos', 'on the rim, neighbours missing') }
    end
    local price = #way == 1 and T('1 ponto', '1 point') or T('%d pontos', '%d points', #way)
    local left = pointsLeft()
    -- (the board shows the way; a big one's neighbours are in its price)
    local big = kind == 'cell' and board.cells[id].kind == 'grande'
    local sub = big and T('(com eles)', '(with them)') or nil
    if #way > left then
        return { icon = 'point', text = price, sub = sub, colour = '#ffffff', note = #way - left == 1 and T('falta 1 ponto', '1 point short') or T('faltam %d pontos', '%d points short', #way - left), noteColour = '#ffb27c' }
    end
    local gains = kind == 'cell' and #gainsOf(way) or 1
    return { icon = 'point', text = price, sub = sub, colour = '#ffffff', note = gains > 1 and T('Clique liga %d bônus', 'Click turns on %d', gains) or T('Clique para ligar', 'Click to turn on'), noteColour = '#7ce07c' }
end

-- the words of a click, in one sentence (the message under the board)
local function clickWords(kind, id)
    local way = wayOf(kind, id)
    if not way then
        return T('Na borda: faltam vizinhos, este não liga.', 'On the rim: with fewer than six around it, it never turns on.')
    end
    local left = pointsLeft()
    if left <= 0 then
        -- (before the first points the banner says when they come)
        return pointsTotal() == 0 and window.boardBox.hint:isVisible() and T('Sem pontos livres.', 'No points left.') or noPoints()
    end
    return T('Precisa de %d pontos; você tem %d.', 'Needs %d points; you have %d.', #way, left)
end

local function tagList(tags)
    local list = {}
    for _, tag in ipairs(tags or {}) do
        local icon = TramaBoard.tagIcon(tag)
        if icon then
            table.insert(list, { icon = icon, name = tagName(tag) })
        end
    end
    return list
end

-- the bonus among its neighbours, for the stage's small board: [0] itself,
-- [1] to [6] the ones round it from the one on its right, clockwise
local function neighbourhood(cell, awake)
    local list = {}
    local function info(each)
        local icon, clip = TramaBoard.iconOf(each)
        local counts = false
        for _, tag in ipairs(each.tags or {}) do
            counts = counts or (cell.kin ~= nil and TramaBoard.tagKey(tag) == TramaBoard.tagKey(cell.kin))
        end
        return { icon = TramaBoard.faceOf(each, 3) or icon, face = TramaBoard.faceOf(each, 3) ~= nil, clip = clip, counts = counts, on = awake[each.id] and true or false }
    end
    list[0] = info(cell)
    for _, id in ipairs(cell.nbr) do
        local other = board.cells[id]
        local angle = math.deg(math.atan2(other.y - cell.y, other.x - cell.x)) % 360
        list[math.floor(angle / 60) + 1] = info(other)
    end
    return list
end

-- a bonus's scheme with its numbers in, or nil when the server's sentence
-- says other words than the ones it was made from (then the card shows it)
local function schemeOf(cell)
    local key = tostring(cell.sector) .. '/' .. tostring(cell.slot)
    local scheme = TramaSchemes[key]
    local text = type(cell.text) == 'table' and cell.text[1] or cell.text
    local cost = type(cell.cost) == 'table' and cell.cost[1] or cell.cost
    if not scheme or not text or TramaScheme.sum(text, cost) ~= TramaSchemeSums[key] then
        return nil
    end
    local numbers, costs = TramaScheme.numbers(text), TramaScheme.numbers(cost)
    for index, value in pairs(scheme.uses or {}) do
        if numbers[index] ~= value then
            return nil
        end
    end
    for index, value in pairs(scheme.usesCost or {}) do
        if costs[index] ~= value then
            return nil
        end
    end
    return scheme, TramaScheme.blocks(scheme, text, cost, not isPortuguese(), latin1), numbers
end

local function say(words)
    return T(words[1], words[2])
end

local function cellSpec(cell)
    local source, clip = TramaBoard.iconOf(cell)
    local face, w, h = TramaBoard.faceOf(cell, cell.kind == 'grande' and 4 or 3)
    local spec = {
        face = face and { source = face, w = w, h = h } or source and { source = source, clip = clip, w = 32, h = 32, plate = TramaBoard.sectorColor(cell.sector) } or nil,
        small = face and { source = (TramaBoard.faceOf(cell, 2)) } or nil,
        name = cellName(cell), colour = TramaBoard.sectorColor(cell.sector),
        tags = tagList(cell.tags), say = say, latin1 = latin1, costWord = T('Em troca', 'In exchange'), spellWord = T('Magia nova', 'New spell'), always = T('Sempre', 'Always'), onCast = T('Ao usar', 'On casting'), altWord = T('explica', 'explains'), altBack = T('solte para voltar', 'release to go back'),
        state = clickState('cell', cell.id),
    }
    if spec.small then
        local _, sw, sh = TramaBoard.faceOf(cell, 2)
        spec.small.w, spec.small.h = sw, sh
    end
    local sector = sectorName(cell.sector)
    -- (a border's two names in English are as wide as the card)
    spec.kind = sector ~= '' and T('%s, %s', '%s, %s', kindName(cell), (sector:gsub(' and ', ', '))) or kindName(cell)
    local awake = TramaGeom.awake(board, plan)
    if cell.kind == 'grande' and not awake[cell.id] and #cell.nbr == 6 then
        local n = TramaGeom.petals(board, cell, awake)
        spec.needs = { n = n, text = T('Precisa dos 6 vizinhos', 'Needs its 6 neighbours'), count = T('%d de 6', '%d of 6', n), colour = n == 6 and '#7ce07c' or '#ffb27c' }
    end
    local lonely = cell.solitary and awake[cell.id] and TramaGeom.petals(board, cell, awake) > 0
    if cell.voc and myVocation() and cell.voc ~= myVocation() then
        spec.never = T('Não funciona na sua vocação', 'Not for your vocation')
        spec.dim = true
    elseif lonely then
        spec.banner = { T('Parado: tem vizinho ligado', 'Idle: a neighbour is on'), '#ff9a5a' }
    elseif cell.inert then
        spec.text = pair(cell.text) ~= '' and pair(cell.text) or T('Serve de caminho, sem bônus.', 'A way through, with no bonus.')
        return spec
    end
    local scheme, blocks, numbers = schemeOf(cell)
    if not scheme then
        spec.text = pair(cell.text)
        if pair(cell.cost) ~= '' then
            spec.blocks = { { bad = true, { icon = 'hurt', value = '', text = pair(cell.cost) } } }
        end
        return spec
    end
    spec.blocks, spec.play, spec.values = blocks, scheme.play, numbers
    if not isPortuguese() then
        for i, value in ipairs(numbers) do
            numbers[i] = value:gsub(',', '.')
        end
    end
    numbers.near = (cell.kin or cell.solitary) and neighbourhood(cell, awake) or nil
    numbers.kin = cell.kin and TramaBoard.tagIcon(cell.kin) or nil
    -- (one that works alone: whether it would, here and now)
    if cell.solitary then
        local free = TramaGeom.petals(board, cell, awake) == 0
        for _, block in ipairs(blocks) do
            if block.when and block.when.icon == 'alone' then
                block.when.wait, block.when.waitColour = free and (awake[cell.id] and T('ativo', 'active') or T('vale aqui', 'works here')) or T('aqui não', 'not here'), free and '#7ce07c' or '#ff7a6a'
            end
        end
    end
    -- (one that counts its neighbours, with none on: said where he pays)
    if cell.kin then
        local n, most = 0, 0
        for side, each in pairs(numbers.near) do
            most = most + (side > 0 and each.counts and 1 or 0)
            n = n + (side > 0 and each.counts and each.on and 1 or 0)
        end
        -- (what they give together, in the place of the large number: with
        -- none on, what all of them would)
        for _, block in ipairs(blocks) do
            if block.when and block.when.kin then
                -- (its own lines, or the ones of its kind over it)
                local each, own = {}, block[1] and block or {}
                for _, gift in ipairs(block[1] and {} or blocks[1]) do
                    if gift.icon == block.when.icon then
                        table.insert(own, gift)
                    end
                end
                for _, gift in ipairs(own) do
                    if gift.value ~= '' then
                        table.insert(each, gift.value)
                        gift.lit, gift.value = gift.value, TramaScheme.times(gift.value, n > 0 and n or most)
                    end
                end
                block.when.text = each[2] and T('Por vizinho, %s e %s', 'Per neighbour, %s and %s', each[1], each[2]) or T('%s, %s cada', '%s, %s each', block.when.text, each[1])
                block.when.wait, block.when.waitColour = T('%d de %d', '%d of %d', n, most), n > 0 and '#7ce07c' or '#ffb27c'
                if n == 0 and own[1] then
                    -- (who they are, where their line is not the one over it)
                    own[1].text = own[1].text .. (block[1] and T(', com os %d', ', with all %d', most) or T(', com %d vizinhos', ', with %d neighbours', most))
                end
            end
        end
        if n == 0 and not spec.banner and not spec.never then
            spec.banner = { T('Agora não faz nada: ligue um vizinho', 'Does nothing now: turn on a neighbour'), '#ff9a5a', numbers.kin }
            spec.idle = true
            if not TramaGeom.awake(board, plan)[cell.id] then
                spec.state.noteColour = '#cdc9c2'
            end
        end
    end
    -- (a vow says so under its name: its type would say it again)
    if cell.jurado or cell.slot == 'J1' then
        spec.vow = true
        for i = #spec.tags, 1, -1 do
            if spec.tags[i].name == tagName('jurado') or spec.tags[i].name == T('Voto', 'Vow') then
                table.remove(spec.tags, i)
            end
        end
    end
    if scheme.omens then
        spec.omens = scheme.omens
    end
    if scheme.teach then
        local spell = scheme.teach
        spec.teach = { name = say(spell[4]), words = spell[1], text = T(spell[2], spell[3]), short = say(spell.short),
            source = select(1, TramaBoard.spellPicture(spell[1])), clip = select(2, TramaBoard.spellPicture(spell[1])),
            mana = tostring(spell.mana), cool = spell.cool and spell.cool .. ' s' or nil }
    end
    return spec
end

local STAT_ICON = {
    critical_chance = 'risco', critical_damage = 'crit', life_leech = 'life', health_per_kill = 'life', mana_leech = 'mana', mana_per_kill = 'mana',
    max_mana = 'mana', dodge = 'dodge', physical_resist = 'resist', damage_taken = 'armor', max_health = 'life', mending = 'cura', healing_done = 'cura',
    ally_heal = 'allyheal', spell_damage = 'energia', damage = 'dmg', dmg_strike = 'mira', dmg_area = 'area', dmg_ue = 'area', dmg_wave = 'area', dmg_rune = 'rune',
    dmg_basic = 'basic', dmg_vs_slowed = 'slow', dmg_vs_marked = 'marca', dmg_vs_low_health = 'foelow', dmg_vs_full_health = 'foefull', dmg_vs_boss = 'boss',
    speed = 'passo', attack_speed = 'clock', cooldown_reduction = 'clock', skillshot_damage = 'spell',
}

local function knotSpec(knot)
    local first = knot.id == startKnot()
    local spec = {
        face = { source = '/game_trama/images/pic_point', w = 32, h = 32 }, say = say, latin1 = latin1,
        name = first and T('Seu primeiro ponto', 'Your first point') or T('Ponto', 'Point'),
        kind = #knot.cells == 1 and T('Conta para 1 bônus', 'Counts for 1 bonus') or T('Conta para %d bônus', 'Counts for %d bonuses', #knot.cells),
        state = first and { icon = 'on', text = T('Grátis', 'Free'), colour = '#7ce07c', note = T('todo caminho começa aqui', 'every path starts here') } or clickState('knot', knot.id),
        blocks = { {} },
    }
    for _, bonus in ipairs(TramaGeom.knotBonus(board, knot.id)) do
        local label, unit = statLabel(bonus.stat)
        table.insert(spec.blocks[1], { icon = STAT_ICON[bonus.stat] or 'skill', value = formatValue(bonus.value, unit), text = label:lower() })
    end
    if #spec.blocks[1] == 0 then
        spec.blocks, spec.text = {}, T('Um passo do caminho.', 'A step of the way.')
    end
    return spec
end

-- beside the bonus and the ones round it, which it never covers
-- what a card leaves of the side panel under it: the list of types where it
-- ends above them, the bare stone where it would cut the rest (`foot`: where
-- it ends; nil: no card)
local function veil(foot)
    local side = window and window.side
    if not side then
        return
    end
    for _, id in ipairs({ 'summary', 'numbersCaption', 'numbersSep', 'groups', 'groupsScroll' }) do
        side[id]:setVisible(foot == nil)
    end
    local types = foot == nil or foot < side.filterCaption:getY() - 4
    for _, id in ipairs({ 'filterCaption', 'tagRow1', 'tagRow2', 'search' }) do
        side[id]:setVisible(types)
    end
end

local function onHover(kind, id)
    if not board or not plan then
        return
    end
    hover = { kind = kind, id = id }
    showWay()
    local at = TramaBoard.rectOf(kind, id)
    local what = kind == 'cell' and board.cells[id] or kind == 'knot' and board.knots[id]
    if not at or not what then
        return hideCard()
    end
    if kind == 'cell' then
        local middle = at.x + at.width / 2
        at = { x = at.x - at.width * 0.75, y = at.y, width = at.width * 2.5, height = at.height }
        -- where the way to it runs (one that is on: where the build is)
        local sum, n = 0, 0
        for _, knot in ipairs(isOn('cell', id) and {} or wayOf('cell', id) or {}) do
            local spot = TramaBoard.rectOf('knot', knot)
            if spot then
                sum, n = sum + spot.x + spot.width / 2, n + 1
            end
        end
        at.away = n > 0 and (sum / n > middle + 4 and -1 or 1) or nil
        at.spot = TramaBoard.rectOf(kind, id)
    end
    local side = window.side:getRect()
    at.dock = { x = side.x, y = side.y, width = side.width, height = side.height, veil = veil }
    TramaCardView.show(kind == 'cell' and cellSpec(what) or knotSpec(what), at)
end

local function onLeave()
    hover = nil
    TramaBoard.hideWay()
    hideCard()
end

-- ---------------------------------------------------------------- plan

-- how the board works, small, in the bottom row's free place
local LOOKS = {
    { 'knot', '1 ponto, 1 canto', '1 point, 1 corner' },
    { 'on', '6 cantos ligam o bônus', '6 corners turn it on' },
    { 'big', '6 vizinhos ligam o grande', '6 neighbours, a great one' },
}
local function renderLegend()
    local legend = window.legend
    legend:setVisible(window.message:getText() == '' and not preview)
    if legend:getChildCount() > 0 then
        return
    end
    local x = 0
    for _, look in ipairs(LOOKS) do
        local hex = g_ui.createWidget('UIWidget', legend)
        hex:setPhantom(true)
        hex:addAnchor(AnchorLeft, 'parent', AnchorLeft)
        hex:addAnchor(AnchorVerticalCenter, 'parent', AnchorVerticalCenter)
        hex:setMarginLeft(x)
        hex:setSize({ width = 22, height = 20 })
        if look[1] == 'knot' then
            hex:setSize({ width = 28, height = 28 })
            hex:setMarginLeft(x - 2)
            hex:setImageSource('/game_trama/images/z3/knot_tied')
        elseif look[1] == 'big' then
            hex:setSize({ width = 26, height = 24 })
            hex:setMarginLeft(x - 2)
            hex:setImageSource('/game_trama/images/scene_big')
        else
            hex:setImageSource('/game_trama/images/scene_hex_lit')
            hex:setImageColor('#ffd45a')
        end
        local label = g_ui.createWidget('UILabel', legend)
        label:setPhantom(true)
        label:setFont('verdana-11px-antialised')
        label:setColor('#b0aca6')
        label:setText(T(look[2], look[3]))
        label:addAnchor(AnchorLeft, 'parent', AnchorLeft)
        label:addAnchor(AnchorVerticalCenter, 'parent', AnchorVerticalCenter)
        label:setMarginLeft(x + 26)
        label:setSize(label:getTextSize())
        x = x + 26 + label:getWidth() + 12
    end
end

local function setMessage(text, colour, ms)
    if not window then
        return
    end
    removeEvent(messageEvent)
    window.message:setText(text or '')
    renderLegend()
    window.message:setColor(colour or '#cdc9c2')
    if ms then
        messageEvent = scheduleEvent(function()
            messageEvent = nil
            if window then
                window.message:setText('')
                renderLegend()
            end
        end, ms)
    end
end

local function planChanged(animate)
    planned = waiting[slot] ~= nil
    refresh(animate)
end

-- the plan of a tab: the change on its way to the server, or the build saved
local function openSlot(index)
    slot = index
    plan = waiting[index] or shownKnotsFor(index)
    changedFrom = nil
    planned = waiting[index] ~= nil
end

-- ---------------------------------------------------------------- sending

-- A change goes by itself, a moment after the last click, one request at a
-- time. In a fight a change that takes a point out waits for the last one's
-- 10 s (the server's rule: a free point never waits): the line under the
-- board counts them, and it goes with the window closed too.
local SEND_WAIT = 450 -- ms (the server drops a second request within 250)
local ANSWER_WAIT = 4000 -- ms: no answer by then, asked again

local flush
local function sendSoon(ms)
    removeEvent(sendEvent)
    sendEvent = scheduleEvent(flush, ms or SEND_WAIT)
end

local function takesOut(set)
    for id in pairs(shownKnotsFor(state.active)) do
        if not set[id] then
            return true
        end
    end
    return false
end

flush = function()
    sendEvent = nil
    if not state or not board or not next(waiting) then
        return
    end
    local now = g_clock.millis()
    if sent then
        if now - sent.at < ANSWER_WAIT then
            return sendSoon()
        end
        sent = nil
    end
    local wait
    for index = 1, 3 do
        local set = waiting[index]
        -- (the first point is free; a build over his points stays here until
        -- he takes some out)
        if set and TramaGeom.count(set) - 1 <= pointsTotal() then
            local using = index == state.active
            if using and now < restUntil and takesOut(set) then
                wait = math.ceil((restUntil - now) / 1000)
            else
                sent = { slot = index, set = set, at = now }
                send({ action = 'apply', slot = index, knots = TramaGeom.toList(set), activate = using })
                return sendSoon(ANSWER_WAIT)
            end
        end
    end
    if wait then
        setMessage(T('Em combate: vale em %d s.', 'In combat: it counts in %d s.', wait), '#f7a55f', 1200)
        sendSoon(1000)
    end
end

-- whether the build in use may change where he is (a boss room, an event, the
-- War Room: the server's word, asked again in case he left)
local function mayChange()
    local can = state and type(state.can) == 'table' and state.can
    if slot ~= state.active or not can or can.ok ~= false then
        return true
    end
    setMessage(pair(can.text), '#f7a55f', 4000)
    if g_clock.millis() - lastSend > 1000 then
        send({ action = 'open' })
    end
    return false
end

-- his change to the build shown: the board at once, the server in a moment
local function setPlan(set)
    local past = history[slot] or {}
    history[slot] = past
    table.insert(past, plan)
    if #past > 30 then
        table.remove(past, 1)
    end
    changedFrom = changedFrom or plan
    removeEvent(diffEvent)
    diffEvent = scheduleEvent(function()
        diffEvent = nil
        changedFrom = nil
        refresh(false)
    end, 4000)
    plan = set
    waiting[slot] = set
    planChanged(true)
    sendSoon()
end

local lastClick = {}

local function onClick(kind, id, pos)
    if not kind or not board or not plan or preview or not state then
        return
    end
    -- (a double click is one: the second would turn off what the first one
    -- turned on)
    local now = g_clock.millis()
    if lastClick.kind == kind and lastClick.id == id and now - lastClick.at < 350 then
        return
    end
    lastClick = { kind = kind, id = id, at = now }
    local start = startKnot()
    if (kind == 'knot' and id == start) or not mayChange() then
        return
    end
    if isOn(kind, id) then
        local rest
        if kind == 'knot' then
            rest = TramaGeom.untie(board, plan, id, start)
        else
            rest = TramaGeom.turnOff(board, plan, id, start)
        end
        if not rest then
            setMessage(T('Outros bônus usam estes pontos.', 'Other bonuses use these points.'), '#f7a55f', 4000)
            return
        end
        setPlan(rest)
    else
        local way = wayOf(kind, id)
        if not way or #way > pointsLeft() then
            if pointsTotal() == 0 and window.boardBox.hint:isVisible() then
                blinkHint()
            else
                setMessage(clickWords(kind, id), '#f7a55f', 4000)
            end
            return
        end
        local with = TramaGeom.copy(plan)
        for _, knotId in ipairs(way) do
            with[knotId] = true
        end
        walked = #way
        setPlan(with)
        walked = 0
        TramaBoard.flashKnots(way)
    end
    -- the card under the mouse says what the next click does
    if hover then
        onHover(hover.kind, hover.id)
    end
end

-- ---------------------------------------------------------------- panel

-- a bonus in one line of the panel: the first of its lines that fits whole
-- (its number and what it is), else what makes it work
local function shortWords(label, cell, width)
    local scheme, blocks, numbers = schemeOf(cell)
    local function fits(text)
        label:setText(text)
        return label:getTextSize().width <= width and text or nil
    end
    local function bare(text)
        return (text:gsub('[%[%]]', ''))
    end
    for _, block in ipairs(blocks or {}) do
        for _, line in ipairs(block) do
            local text = bare(line.value .. ' ' .. line.text)
            text = not block.bad and line.value ~= '' and (fits(text) or fits((text:gsub('%s*%b()%s*$', ''))))
            if text then
                return text
            end
        end
    end
    for _, block in ipairs(blocks or {}) do
        local text = block.when and fits(bare(block.when.text))
        if text then
            return text
        end
    end
    return (wrapText(label, pair(cell.text), width, 1))
end

-- a bonus of the panel under the mouse: its card beside the panel, itself
-- lit on the board; a click brings the board to it
local function pointsTo(widget, cell)
    connect(widget, { onHoverChange = function(_, on)
        if not on then
            TramaBoard.pointAt(nil)
            return hideCard()
        end
        local side, at = window.side:getRect(), widget:getRect()
        TramaBoard.pointAt(cell.id)
        TramaCardView.show(cellSpec(cell), { x = side.x, y = at.y, width = side.width, height = at.height })
    end })
    widget.onClick = function()
        TramaBoard.centreOn(cell.x, cell.y, TramaBoard.getZoom())
        TramaBoard.pointAt(cell.id)
    end
end

local function cellLine(parent, cell)
    local line = g_ui.createWidget('TramaLine', parent)
    local face, w, h = TramaBoard.faceOf(cell, 2)
    line.icon:setImageSource(face)
    if face then
        line.icon:setSize({ width = math.floor(w * 0.64), height = math.floor(h * 0.64) })
    end
    line.name:setText(cellName(cell))
    line.name:setColor('#ffffff')
    line.text:setText(shortWords(line.text, cell, parent:getWidth() - 42))
    pointsTo(line, cell)
end

local function cellMini(parent, cell)
    local mini = g_ui.createWidget('TramaMini', parent)
    local face, w, h = TramaBoard.faceOf(cell, 2)
    local source, clip = TramaBoard.iconOf(cell)
    if face then
        mini:setImageSource('')
        mini.icon:setImageSource(face)
        mini.icon:setSize({ width = math.floor(w * 0.78), height = math.floor(h * 0.78) })
    else
        mini:setImageColor(TramaBoard.sectorColor(cell.sector))
        mini.icon:setImageSource(source or '')
        if clip then
            mini.icon:setImageClip(torect(clip))
        end
    end
    pointsTo(mini, cell)
end

-- "Sua build": the big ones on in a line each, the others as their pictures
local MINIS = 7 -- in a row
local awakeCount = 0 -- the bonuses that work in the plan
local awakeSizes = {} -- how many of each size (the section's caption)
local function renderSummary()
    local panel = window.side.summary
    panel:destroyChildren()
    local awake = TramaGeom.awake(board, plan)
    local big, small = {}, {}
    local idle = idleOf(plan, awake)
    local fields, rest = 0, {}
    for _, cell in ipairs(board.cellList) do
        if awake[cell.id] and not idle[cell.id] then
            if cell.kind == 'campo' then
                fields = fields + 1
                table.insert(rest, cell)
            else
                table.insert(cell.kind == 'grande' and big or small, cell)
            end
        end
    end
    awakeCount = #big + #small + fields
    awakeSizes = { #big, #small, fields }
    -- (small ones only where the row of pictures has places left)
    while #rest > 0 and (#small == 0 or #small % MINIS ~= 0) do
        table.insert(small, table.remove(rest, 1))
    end
    if awakeCount == 0 then
        local note = g_ui.createWidget('BrevesNote', panel)
        -- (6 around it and one on from the start: the banner's 5 are the rest)
        local first, have = firstRing()
        note:setText((first and T('Primeiro bônus: %d de %d pontos ligados. ', 'First bonus: %d of %d points on. ', have, #first.knots) or '')
            .. T('Cada ponto já dá um pouco.', 'Each point gives a little.'))
        note:setTextWrap(true)
        note:setWidth(panel:getWidth())
        -- (two lines of the note: the numbers come right under it)
        panel:setHeight(30)
        return
    end
    local function byName(a, b)
        return cellName(a) < cellName(b)
    end
    table.sort(big, byName)
    table.sort(small, function(a, b)
        if a.sector ~= b.sector then
            return tostring(a.sector) < tostring(b.sector)
        end
        return byName(a, b)
    end)
    for _, cell in ipairs(big) do
        cellLine(panel, cell)
    end
    local row
    for index, cell in ipairs(small) do
        if (index - 1) % MINIS == 0 then
            row = g_ui.createWidget('TramaMiniRow', panel)
        end
        cellMini(row, cell)
    end
    -- as tall as what it holds, so the numbers follow right under
    panel:setHeight(#big * 36 + math.ceil(#small / MINIS) * 35)
end

-- the numbers of the plan: its knots' share of each tema and the stats of
-- its awake cells, summed by stat
local GROUPS = {
    { id = 'ataque', pt = 'Ataque', en = 'Attack' },
    { id = 'defesa', pt = 'Defesa', en = 'Defence' },
    { id = 'sustento', pt = 'Sustento', en = 'Sustain' },
}

-- the numbers of a set of knots, as the server adds them up (R.totals):
-- each knot's share of its cells' temas, then the stats of every awake cell
-- that works (a kin cell once per awake neighbour carrying its tag, none
-- without; a silenced Solitário none). { [stat or "stat@when"] = value }
local function totalsOf(set)
    local sums = {}
    local function add(key, value)
        value = tonumber(value)
        if key and value then
            sums[key] = (sums[key] or 0) + value
        end
    end
    for id in pairs(set) do
        for _, bonus in ipairs(TramaGeom.knotBonus(board, id)) do
            add(bonus.stat, bonus.value)
        end
    end
    local awake = TramaGeom.awake(board, set)
    local idle = idleOf(set, awake)
    for id in pairs(awake) do
        local cell = board.cells[id]
        if not idle[id] then
            local times = 1
            if cell.kin then
                times = 0
                for _, other in ipairs(cell.nbr) do
                    if awake[other] then
                        for _, tag in ipairs(board.cells[other].tags or {}) do
                            if tag == cell.kin then
                                times = times + 1
                                break
                            end
                        end
                    end
                end
            end
            for _, st in ipairs(cell.stats or {}) do
                local stat, value, when = st.stat or st[1], st.value or st[2], st.when or st[3]
                if stat and tonumber(value) then
                    add(when and (stat .. '@' .. when) or stat, tonumber(value) * times)
                end
            end
        end
    end
    return sums
end

local function fromServer(totals)
    local sums = {}
    for key, value in pairs(totals or {}) do
        if type(value) == 'table' then
            local stat, amount, when = value[1] or value.stat, value[2] or value.value, value[3] or value.when
            if stat and tonumber(amount) then
                local k = when and (stat .. '@' .. when) or stat
                sums[k] = (sums[k] or 0) + tonumber(amount)
            end
        elseif tonumber(value) then
            sums[key] = tonumber(value)
        end
    end
    return sums
end

-- the numbers shown: { [group] = { { stat, when, value, diff } } }, exact.
-- `diff`: what the last clicks changed, for a moment; with an older server
-- (no cell stats in the board) the applied build's numbers stand in, said in
-- the tooltip
local function planTotals()
    local now, before, exact = {}, nil, true
    if board.cellStats then
        now = totalsOf(preview and preview.knots or plan)
        if changedFrom and not preview then
            before = totalsOf(changedFrom)
        end
    elseif preview and type(preview.totals) == 'table' then
        now = fromServer(preview.totals)
    elseif state and type(state.totals) == 'table' then
        now = fromServer(state.totals)
        exact = not planned and slot == state.active
    end
    local keys = {}
    for key in pairs(now) do
        keys[key] = true
    end
    for key in pairs(before or {}) do
        keys[key] = true
    end
    local out = {}
    for key in pairs(keys) do
        local value = now[key] or 0
        local diff = before and (value - (before[key] or 0)) or 0
        if math.abs(value) >= 0.005 or math.abs(diff) >= 0.005 then
            local stat, when = key:match('^(.-)@(.+)$')
            stat = stat or key
            local _, _, group = statInfo(stat)
            group = group or 'sustento'
            out[group] = out[group] or {}
            table.insert(out[group], { stat = stat, when = when, value = value, diff = math.abs(diff) >= 0.005 and diff or nil })
        end
    end
    return out, exact
end

local function renderGroups()
    local panel = window.side.groups
    panel:destroyChildren()
    local totals, exact = planTotals()
    window.side.groupsCaption = exact
    for _, group in ipairs(GROUPS) do
        local stats = totals[group.id] or {}
        local row = g_ui.createWidget('TramaGroup', panel)
        row:setText(T(group.pt, group.en))
        if not exact then
            row:setTooltip(T('Os números da build aplicada: os do plano vêm ao aplicar.', 'The applied build\'s numbers: the plan\'s come when it is applied.'))
        end
        local changed = 0
        for _, st in ipairs(stats) do
            if st.diff then
                changed = changed + 1
            end
        end
        row.count:setText(#stats > 0 and '' or '-')
        row.count:setColor(changed > 0 and '#60f860' or '#cdc9c2')
        if changed > 0 then
            row.count:setText(T('%d mudam', '%d change', changed))
        end
        local open = openGroup == group.id and #stats > 0
        row.arrow:setImageSource(open and '/images/ui/icon-arrow7x7-down' or '/images/ui/icon-arrow7x7-right')
        row.onClick = function()
            openGroup = openGroup ~= group.id and group.id or nil
            renderGroups()
        end
        if open then
            table.sort(stats, function(a, b)
                if (a.diff ~= nil) ~= (b.diff ~= nil) then
                    return a.diff ~= nil
                end
                if (a.when ~= nil) ~= (b.when ~= nil) then
                    return b.when ~= nil
                end
                return math.abs(a.value) > math.abs(b.value)
            end)
            for _, s in ipairs(stats) do
                local label, unit = statLabel(s.stat)
                local line = g_ui.createWidget('TramaStat', panel)
                line.icon:setImageSource(TramaScene.icon(STAT_ICON[s.stat] or s.stat:match('_resist$') and 'resist' or 'skill'))
                line.value:setText(formatValue(s.value, unit))
                -- a cost (any number under zero: less damage, more taken) in
                -- the colour of a cost, before the player pays it
                line.value:setColor(s.value < 0 and '#f7a55f' or '#ffffff')
                -- what the plan changes: a gain in green, a loss in the
                -- colour of a cost
                if s.diff then
                    line.diff:setText(formatValue(s.diff, unit))
                    line.diff:setColor(s.diff > 0 and '#60f860' or '#f7a55f')
                    line.diff:show()
                end
                local room = panel:getWidth() - 23 - line.value:getTextSize().width - 12
                    - (s.diff and (line.diff:getTextSize().width + 6) or 0)
                local text, lines = wrapText(line.name, s.when and (label .. ', ' .. whenLabel(s.when)) or label, room, 3)
                line.name:setText(text)
                line:setHeight(4 + 14 * math.max(1, lines or 1))
            end
        end
    end
    -- the list ends under a whole row (a row cut in half read as broken);
    -- a moment later, when the panel knows its height
    addEvent(function()
        if panel:isDestroyed() then
            return
        end
        local room, used, last = panel:getHeight() + (panel.cut or 0), 0, 0
        for _, row in ipairs(panel:getChildren()) do
            if used + row:getHeight() <= room then
                last = used + row:getHeight()
            end
            used = used + row:getHeight() + 1
        end
        panel.cut = used > room + 1 and room - last or 0
        panel:setMarginBottom(4 + panel.cut)
    end)
end

-- over the filter: the type chosen or under the mouse, else what it is for
local function nameFilter()
    local tag = hoverTag or filterTag
    local text = T('Destacar por tipo', 'Light by type')
    if tag then
        local on, all, awake = 0, 0, TramaGeom.awake(board, plan)
        for _, cell in ipairs(board.cellList) do
            -- (another vocation's do nothing for him: not counted, not lit)
            local mine = not cell.voc or not myVocation() or cell.voc == myVocation()
            for _, each in ipairs(mine and cell.tags or {}) do
                if TramaBoard.tagKey(each) == tag then
                    all, on = all + 1, on + (awake[cell.id] and 1 or 0)
                    break
                end
            end
        end
        text = T('%s: %d ligados, %d por ligar', '%s: %d on, %d to turn on', tagName(tag), on, all - on)
    end
    window.side.filterCaption:setText(text)
    window.side.filterCaption:setColor(tag and '#ffffff' or '#cdc9c2')
end

local function renderTags()
    local side = window.side
    nameFilter()
    side.tagRow1:destroyChildren()
    side.tagRow2:destroyChildren()
    for index, tag in ipairs(TramaBoard.TAG_ORDER) do
        local button = g_ui.createWidget('TramaTagButton', index <= 9 and side.tagRow1 or side.tagRow2)
        button.icon:setImageSource(TramaBoard.tagIcon(tag))
        button:setOn(filterTag == tag)
        -- (the caption over them names the one under the mouse, and the
        -- board shows where they are)
        connect(button, { onHoverChange = function(_, on)
            hoverTag = on and tag or nil
            nameFilter()
            paintBoard(false)
        end })
        button.onClick = function()
            filterTag = filterTag ~= tag and tag or nil
            renderTags()
            paintBoard(false)
        end
    end
end

local function renderDeeds()
    local strip = window.deeds
    strip.list:destroyChildren()
    local list = {}
    for _, deed in ipairs(type(state and state.deeds) == 'table' and state.deeds or {}) do
        if type(deed) == 'table' then
            table.insert(list, { id = deed.key or deed.id, name = deed.name, text = deed.text, done = deed.done == 1 or deed.done == true })
        end
    end
    local done = {}

    local count = 0
    for _, deed in ipairs(list) do
        local widget = g_ui.createWidget('TramaDeed', strip.list)
        local isDone = done[tostring(deed.id)] or deed.done
        if isDone then
            count = count + 1
        end
        widget:setImageSource('/game_trama/images/' .. (isDone and 'trophy_done' or 'trophy_todo'))
        local about = pair(deed.text)
        connect(widget, { onHoverChange = function(_, on)
            if not on then
                return hideCard()
            end
            TramaCardView.show({
                face = { source = '/game_trama/images/' .. (isDone and 'trophy_done' or 'trophy_todo'), w = 22, h = 22, plate = isDone and '#e0b85a' or '#8a857c' }, say = say, latin1 = latin1,
                name = pair(deed.name) ~= '' and pair(deed.name) or T('Ponto extra', 'Extra point'), kind = T('Ponto extra', 'Extra point'),
                text = about ~= '' and about or nil,
                state = isDone and { icon = 'on', text = T('Feito', 'Done'), colour = '#7ce07c', note = T('deu 1 ponto', 'gave 1 point') }
                    or { icon = 'point', text = T('+1 ponto', '+1 point'), colour = '#ffffff', note = T('a fazer', 'to do') },
            }, widget:getRect())
        end })
    end
    strip.caption:setText(#list > 0 and T('Desafios, 1 ponto cada: %d de %d', 'Challenges, 1 point each: %d of %d', count, #list) or '')
    strip:setVisible(#list > 0)
end

local function renderTabs()
    for index = 1, 3 do
        local tab = window['build' .. index]
        local build = buildOf(index)
        local name = build and build.name and build.name ~= '' and build.name or T('Build %d', 'Build %d', index)
        local active = state and state.active == index
        -- a long name (up to 20 letters) is cut to the tab, whole in the tooltip
        tab:setText(name)
        local room = tab:getWidth() - (active and 30 or 16)
        local cut = name
        while #cut > 3 and tab:getTextSize().width > room do
            cut = cut:sub(1, -2):gsub('%s+$', '')
            tab:setText(cut .. '...')
        end
        tab:setChecked(index == slot and not preview)
        tab:setColor(active and '#ffffff' or '#c0c0c0')
        local tip = active and T('A build em uso.', 'The build in use.') or T('Clique para ver; Usar troca para ela.', 'Click to see it; Use switches to it.')
        tab:setTooltip(cut ~= name and (name .. '\n' .. tip) or tip)
        if not tab.mark then
            tab.mark = g_ui.createWidget('UIWidget', tab)
            tab.mark:setSize({ width = 14, height = 14 })
            tab.mark:setImageSource('/game_trama/images/pic_on')
            tab.mark:addAnchor(AnchorLeft, 'parent', AnchorLeft)
            tab.mark:addAnchor(AnchorVerticalCenter, 'parent', AnchorVerticalCenter)
            tab.mark:setMarginLeft(6)
            tab.mark:setPhantom(true)
        end
        tab.mark:setVisible(active and true or false)
        tab:setTextOffset(topoint(active and '7 0' or '0 0'))
        tab.onClick = function()
            if preview then
                closePreview()
            end
            if slot ~= index then
                openSlot(index)
                refresh(false)
            end
        end
    end
end

local function renderFooter()
    local left = pointsLeft()
    local total = pointsTotal()
    if preview then
        local need = TramaGeom.cost(preview.knots, preview.start or startKnot())
        window.pointCount:setText(tostring(need))
        window.points:setText(T('pontos nesta build; você tem %d', 'points in this build; you have %d', total))
        window.points:setColor(need <= total and '#c0c0c0' or '#f7a55f')
    elseif left < 0 then
        window.pointCount:setText(tostring(-left))
        window.points:setText(-left == 1 and T('ponto faltando', 'point short') or T('pontos faltando', 'points short'))
        window.points:setColor('#f75f5f')
    else
        -- (the banner over the board says when the first ones come; the
        -- line beside this one says the next, when a click finds none)
        window.pointCount:setText(tostring(left))
        window.points:setText((left == 1 and T('ponto livre', 'point left') or T('pontos livres', 'points left')) .. (total > 0 and T(', de %d', ', of %d', total) or ''))
        window.points:setColor('#b0aca6')
    end
    window.pointCount:setColor(preview and pointsTotal() < TramaGeom.cost(preview.knots, preview.start or startKnot()) and '#f7a55f'
        or not preview and left < 0 and '#f75f5f' or left > 0 and '#ffffff' or '#a0a0a0')
    window.pointGem:setOpacity((preview or left ~= 0) and 1 or 0.5)
    local nextPoint = state and type(state.next) == 'table' and state.next.level
    window.points:setTooltip(nextPoint and T('O próximo ponto vem no level %d.', 'The next point comes at level %d.', nextPoint) or '')
    local isActive = state and slot == state.active
    local can = state and type(state.can) == 'table' and state.can or { ok = true }
    -- (the build in use has nothing to press: its tab carries the mark)
    window.applyButton:setText(T('Usar esta', 'Use this'))
    local shows = not isActive and not preview
    window.applyButton:setVisible(shows)
    window.applyButton:setWidth(shows and 90 or 0)
    window.applyButton:setMarginRight(shows and 8 or 0)
    window.applyButton:setEnabled(not isActive and left >= 0 and not preview and can.ok ~= false)
    if can.ok == false then
        if window.message:getText() == '' then
            setMessage(pair(can.text), '#f7a55f')
            window.canShown = window.message:getText()
        end
    else
        -- the place that forbade it is behind him: its line goes
        if window.canShown and window.message:getText() == window.canShown then
            setMessage('')
        end
        window.canShown = nil
    end
    -- the build over the points (a level lost): its line, until over is 0
    local over = state and tonumber(state.over) or 0
    if over > 0 and isActive and not planned and window.message:getText() == '' then
        if over == 1 then
            setMessage(T('Sua build usa 1 ponto a mais do que você tem: fica inteira até a próxima mudança.', 'Your build uses 1 point more than you have: it stays whole until your next change.'), '#f7a55f')
        else
            setMessage(T('Sua build usa %d pontos a mais do que você tem: fica inteira até a próxima mudança.', 'Your build uses %d points more than you have: it stays whole until your next change.', over), '#f7a55f')
        end
        window.overShown = window.message:getText()
    elseif over <= 0 and window.overShown then
        if window.message:getText() == window.overShown then
            setMessage('')
        end
        window.overShown = nil
    end
    renderLegend()
    window.undoButton:setEnabled(not preview and history[slot] ~= nil and #history[slot] > 0)
    window.clearButton:setEnabled(not preview and TramaGeom.count(plan) > 1)
end

-- a click that finds no point while the banner says when they come: the
-- banner lights up for a moment
blinkHint = function()
    local text = window.boardBox.hint.text
    text:setColor('#f7a55f')
    if hintEvent then
        removeEvent(hintEvent)
    end
    hintEvent = scheduleEvent(function()
        hintEvent = nil
        if window then
            text:setColor('#ffffff')
        end
    end, 1500)
end

-- the bonus beside the first point with the most of its ring on, and how much
firstRing = function()
    local start = startKnot()
    local knot = start and board.knots[start]
    local best, bestCount
    for _, cellId in ipairs(knot and knot.cells or {}) do
        local count = TramaGeom.ringCount(board, board.cells[cellId], plan)
        if not best or count > bestCount then
            best, bestCount = board.cells[cellId], count
        end
    end
    return best, bestCount
end

-- the first five minutes (study B, 2.8): one sentence until the first Mito
-- awakens
local function hintText()
    local hint = window.boardBox.hint
    local start = startKnot()
    -- (only a character with no Mito awake yet: another tab's plan is not
    -- his "first Mito")
    if preview or not start or (state and type(state.awake) == 'table' and next(state.awake)) then
        hint:hide()
        return
    end
    if next(TramaGeom.awake(board, plan)) then
        hint:hide()
        return
    end
    local best, bestCount = firstRing()
    local missing = #best.knots - bestCount
    -- honest about what he has: short of points, it says how many more the
    -- levels must bring
    local left = pointsLeft()
    if missing > left then
        local short = missing - left
        -- (level 20 brings five at once: enough for the first bonus)
        local nextPoints = state and type(state.next) == 'table' and state.next or {}
        local gain = (tonumber(nextPoints.points) or 0) - pointsTotal()
        if nextPoints.level and gain >= short then
            hint.text:setText(gain == short and gain > 1 and T('No level %d você ganha os %d pontos que faltam para o primeiro bônus.', 'At level %d you get the %d points missing for your first bonus.', nextPoints.level, gain)
                or gain == 1 and T('No level %d você ganha 1 ponto e já pode ligar o primeiro bônus.', 'At level %d you get 1 point, enough for your first bonus.', nextPoints.level)
                or T('No level %d você ganha %d pontos e já pode ligar o primeiro bônus.', 'At level %d you get %d points, enough for your first bonus.', nextPoints.level, gain))
        elseif nextPoints.level then
            hint.text:setText(T('Faltam %d pontos para o primeiro bônus. O próximo vem no level %d.', '%d more points for your first bonus. The next comes at level %d.', short, nextPoints.level))
        else
            hint.text:setText(T('Tire pontos de outro lugar para ligar o primeiro bônus.', 'Take points from elsewhere for your first bonus.'))
        end
        hint:show()
        return
    end
    hint.text:setText(T('Clique num bônus para ligar.', 'Click a bonus to turn it on.'))
    hint:show()
end

-- the sentence and, while it shows, a line of its own: the board starts
-- under it, and no icon is behind the words
local function hintRoom()
    local hint = window.boardBox.hint
    return hint:isVisible() and hint:getHeight() or 0
end

local function renderHint()
    hintText()
    window.boardBox.viewport:setMarginTop(1 + hintRoom())
end

local function renderBanner()
    local banner = window.boardBox.banner
    if not preview then
        banner:hide()
        return
    end
    local who = preview.name and preview.name ~= '' and preview.name or T('um código', 'a code')
    banner.text:setText(T('Prévia: build de %s, %d pontos', 'Preview: %s\'s build, %d points', who, TramaGeom.cost(preview.knots, preview.start)))
    banner:show()
end

refresh = function(animate)
    if not window or not window:isVisible() or not board or not plan then
        return
    end
    renderTabs()
    renderSummary()
    renderGroups()
    renderTags()
    renderDeeds()
    renderFooter()
    renderHint()
    renderBanner()
    -- the caption counts what works, by size
    local sizes = {}
    for i, word in ipairs({ { 'grande', 'great' }, { 'médio', 'medium' }, { 'pequeno', 'small' } }) do
        local n = awakeSizes[i] or 0
        if n > 0 then
            table.insert(sizes, n .. ' ' .. T(word[1], word[2]) .. (n > 1 and isPortuguese() and 's' or ''))
        end
    end
    window.side:setText(#sizes > 0 and T('Sua build: %s', 'Your build: %s', table.concat(sizes, ', ')) or T('Sua build', 'Your build'))
    window.side:setColor('#e0dcd6')
    paintBoard(animate)
end

-- ---------------------------------------------------------------- actions

-- the build of the tab becomes the one in use (with its last clicks)
function useBuild()
    if not state or not plan or preview or slot == state.active then
        return
    end
    pending = 'swap'
    if waiting[slot] then
        sent = { slot = slot, set = waiting[slot], at = g_clock.millis() }
        send({ action = 'apply', slot = slot, knots = TramaGeom.toList(waiting[slot]) })
    else
        send({ action = 'swap', slot = slot })
    end
end

function undo()
    local past = history[slot]
    if not past or preview or not mayChange() then
        return
    end
    -- (a change the server refused left the board as it was before it)
    while #past > 0 and sameSet(past[#past], plan) do
        table.remove(past)
    end
    if #past > 0 then
        plan = table.remove(past)
        waiting[slot] = plan
        changedFrom = nil
        sendSoon()
    end
    setMessage('')
    planChanged(false)
end

function clearAll()
    local start = startKnot()
    if start == nil or preview or not state or not mayChange() then
        return
    end
    setPlan({ [start] = true })
    setMessage(T('Tudo desligado. Desfazer traz de volta.', 'All off. Undo brings it back.'), '#cdc9c2', 5000)
end

function zoomBy(step)
    TramaBoard.setZoom(TramaBoard.getZoom() + step)
    paintBoard(false)
end

-- the middle of what is tied, or the first knot
local function territoryCentre()
    local sx, sy, n = 0, 0, 0
    for id in pairs(plan or {}) do
        local knot = board.knots[id]
        if knot then
            sx, sy, n = sx + knot.x, sy + knot.y, n + 1
        end
    end
    if n == 0 then
        local start = startKnot()
        local knot = start and board.knots[start]
        return knot and knot.x or 0, knot and knot.y or 0
    end
    return sx / n, sy / n
end

function goHome()
    local x, y = territoryCentre()
    TramaBoard.centreOn(x, y)
end

function copyCode()
    local build = buildOf(slot)
    local code = build and build.code
    if not code or code == '' then
        setMessage(T('Esta build está vazia.', 'This build is empty.'), '#cdc9c2', 4000)
        return
    end
    g_window.setClipboardText(code)
    setMessage(T('Código copiado. No chat: !opus %s', 'Code copied. In chat: !opus %s', code), '#60f860', 6000)
end

function askCode()
    local box = UIInputBox.create(T('Colar código', 'Paste a code'), function(code)
        code = tostring(code or ''):gsub('%s+', '')
        if code ~= '' then
            previewCode(code)
        end
    end, function() end)
    local clip = g_window.getClipboardText and g_window.getClipboardText() or ''
    clip = tostring(clip or ''):gsub('%s+', '')
    if #clip > 120 then
        clip = ''
    end
    box:addLineEdit(T('O código de uma build:', 'A build\'s code:'), clip, 120)
    box:display(T('Ver', 'See'), T('Cancelar', 'Cancel'))
end

-- a code from anywhere (the paste box, a chat link): the server answers
-- with its knots and the window shows it over the board
function previewCode(code, name)
    if not code or code == '' then
        return
    end
    pendingName = name
    show()
    pending = 'preview'
    send({ action = 'preview', code = code })
end

function closePreview()
    preview = nil
    if window then
        openSlot(slot)
        refresh(false)
    end
end

function usePreview()
    if not preview then
        return
    end
    local knots = preview.knots
    preview = nil
    openSlot(slot)
    local start = startKnot()
    -- (startKnot is this character's again now that the preview is gone)
    if start ~= nil and not knots[start] then
        setMessage(T('Esta build começa no canto de outra vocação.', 'This build starts at another vocation\'s corner.'), '#f75f5f', 5000)
        refresh(false)
        return
    end
    if not mayChange() then
        refresh(false)
        return
    end
    setPlan(TramaGeom.copy(knots))
    if pointsLeft() >= 0 then
        setMessage(T('Pronto. Desfazer traz a anterior de volta.', 'Done. Undo brings the previous one back.'), '#ffffff', 6000)
    end
end

function askRename()
    if not state then
        return
    end
    local build = buildOf(slot)
    local box = UIInputBox.create(T('Nome da build', 'Build name'), function(name)
        name = tostring(name or ''):gsub('^%s+', ''):gsub('%s+$', '')
        if name ~= '' then
            pending = 'rename'
            send({ action = 'rename', slot = slot, name = name })
        end
    end, function() end)
    box:addLineEdit(T('Nome:', 'Name:'), build and build.name or '', 20)
    box:display(T('Salvar', 'Save'), T('Cancelar', 'Cancel'))
end

function onSearch(text)
    searchText = text
    paintBoard(false)
end

-- how it works, in two lines, once (and from the "?")
-- (before the first points there is nothing to click: he is told when they
-- come, and the two rules wait for the day they do)
local function rulesSeenKey()
    -- (trama_rules_ was of the days of dots tied one by one: whoever read
    -- those lines sees the new ones once)
    return (pointsTotal() == 0 and 'trama_look_' or 'trama_click_') .. tostring(g_game.getCharacterName() or '')
end

function showRules()
    if not window then
        return
    end
    local rules = window.boardBox.rules
    if board and state then
        renderHint()
    end
    local waiting = pointsTotal() == 0
    local level = type(state and state.next) == 'table' and state.next.level
    rules.list:destroyChildren()
    local function rule(source, w, h, text, key)
        local each = g_ui.createWidget('TramaRule', rules.list)
        each.icon:setImageSource('/game_trama/images/' .. source)
        each.icon:setSize({ width = w, height = h })
        each.icon.text:setText(key or '')
        each.text:setText(text)
    end
    -- (the line over the board says the level of the first points)
    if waiting then
        if level and not window.boardBox.hint:isVisible() then
            rule('pic_point', 32, 32, T('1º ponto\nno level %d', '1st point\nat level %d', level))
        end
        rule('z3/knot_start', 20, 20, T('O ponto aceso\né grátis', 'The lit point\nis free'))
        rule('scene_hex', 47, 43, T('Mouse em cima\nmostra o bônus', 'Hover shows\nthe bonus'))
    else
        rule('pic_point', 32, 32, T('Levels dão\npontos', 'Levels give\npoints'))
        rule('scene_hex_lit', 47, 43, T('Clique liga\num bônus', 'Click turns\na bonus on'))
        rule('scene_hex', 47, 43, T('Clique de novo\ndesliga, grátis', 'Again turns it\noff, for free'))
    end
    rule('scene_key', 30, 18, T('explica as\npalavras', 'explains\nthe words'), 'Alt')
    -- never over the first knots, which it tells the player to click: on top
    -- for a vocation that starts at the bottom of the board
    local first = board and startKnot() and board.knots[startKnot()]
    if first then
        local low, high = first.y, first.y
        for _, knot in pairs(board.knots) do
            low, high = math.min(low, knot.y), math.max(high, knot.y)
        end
        local top = first.y > (low + high) / 2
        rules:removeAnchor(top and AnchorBottom or AnchorTop)
        rules:addAnchor(top and AnchorTop or AnchorBottom, 'parent', top and AnchorTop or AnchorBottom)
        rules:setMarginTop(top and hintRoom() + 6 or 6)
        rules:setMarginRight(6)
    end
    rules:show()
    rules:raise()
end

function closeRules()
    if window then
        window.boardBox.rules:hide()
    end
    g_settings.set(rulesSeenKey(), true)
end

-- ---------------------------------------------------------------- window

local function firstOpen()
    return not g_settings.getBoolean(rulesSeenKey())
end

-- where the board opens: the first time, the near zoom on the corner;
-- then the middle of the territory
local function frame(first)
    -- (the line over the board takes its room before the board is centred)
    if state then
        renderHint()
        window.boardBox:updateLayout()
    end
    local x, y = territoryCentre()
    if first then
        local start = startKnot()
        local knot = start and board.knots[start]
        local cell = knot and board.cells[knot.cells[1]]
        if cell then
            x, y = cell.x * 0.82, cell.y * 0.82
        end
        TramaBoard.centreOn(x, y, TramaBoard.NEAR)
    else
        TramaBoard.centreOn(x, y, TramaBoard.getZoom())
    end
end

local function ensureWindow()
    if window then
        return window
    end
    window = g_ui.displayUI('trama')
    window:hide()
    window:setText('Opus')
    window.renameButton:setTooltip(T('Renomear', 'Rename'))
    window.copyButton:setText(T('Copiar código', 'Copy code'))
    window.copyButton:setTooltip(T('O código da build salva nesta aba, para colar no chat ou dar a alguém.', 'The code of the build saved in this tab, to paste in chat or give away.'))
    window.pasteButton:setText(T('Colar código', 'Paste code'))
    window.help:setTooltip(T('Como funciona o Opus.', 'How the Opus works.'))
    window.applyButton:setTooltip(T('Passa a usar a build desta aba.', 'Switches to the build of this tab.'))
    window.undoButton:setText(T('Desfazer', 'Undo'))
    window.undoButton:setTooltip(T('Volta a última mudança.', 'Takes back the last change.'))
    window.clearButton:setText(T('Limpar tudo', 'Clear all'))
    window.clearButton:setTooltip(T('Desliga tudo e devolve os pontos.', 'Turns everything off and gives the points back.'))
    window.homeButton:setTooltip(T('Voltar ao seu território', 'Back to your territory'))
    window.zoomIn:setTooltip(T('Aproximar (roda do mouse)', 'Zoom in (mouse wheel)'))
    window.zoomOut:setTooltip(T('Afastar (roda do mouse)', 'Zoom out (mouse wheel)'))
    window.boardBox.banner.use:setText(T('Usar esta build', 'Use this build'))
    window.boardBox.banner.close:setText(T('Fechar', 'Close'))
    window.boardBox.rules.ok:setText('Ok')
    -- (setPlaceholder is not bound to Lua: the style attribute does it; the
    -- English client kept the otui's Portuguese words)
    window.side.search:mergeStyle({ placeholder = T('Buscar por nome', 'Search by name') })
    window.side.numbersCaption:setText(T('Números da build', 'Build numbers'))
    for _, id in ipairs({ 'hint', 'banner', 'rules' }) do
        window.boardBox[id]:hide()
    end
    TramaBoard.attach(window.boardBox.viewport, {
        onHover = onHover,
        onLeave = onLeave,
        onClick = onClick,
    })
    window.onVisibilityChange = function(widget, visible)
        if not visible then
            onLeave()
            TramaBoard.stopAnimations()
        end
    end
    if modules.game_brevespanel and modules.game_brevespanel.attachHub then
        modules.game_brevespanel.attachHub(window, 'trama', hide)
    end
    if board then
        TramaBoard.setBoard(board)
    end
    return window
end

local function hasContent()
    if not board then
        return false
    end
    for _, cell in ipairs(board.cellList) do
        if pair(cell.name) ~= '' then
            return true
        end
    end
    return false
end

local function updateRow()
    if not modules.game_brevespanel then
        return
    end
    if hasContent() and state then
        if not panelButton then
            panelButton = modules.game_brevespanel.addFeature('trama', toggle)
        end
        local left = pointsTotal() - TramaGeom.cost(shownKnotsFor(state.active), startKnot())
        if left > 0 then
            modules.game_brevespanel.setFeatureState('trama', left == 1 and tr('1 point') or tr('%d points', left), '#f3dcae')
        else
            modules.game_brevespanel.setFeatureState('trama', nil)
        end
    end
end

function shownKnotsFor(index)
    local build = buildOf(index)
    local set = TramaGeom.toSet(build and build.knots or {})
    if not next(set) and startKnot() ~= nil then
        set[startKnot()] = true
    end
    return set
end

function show()
    if not g_game.isOnline() then
        return
    end
    ensureWindow()
    local wasVisible = window:isVisible()
    window:show()
    window:raise()
    window:focus()
    if not board or not state then
        send({ action = 'open', board = not board and 1 or nil })
        setMessage(T('Carregando o Opus...', 'Loading the Opus...'), '#cdc9c2')
        return
    end
    if not wasVisible then
        if not preview then
            openSlot(state.active or 1)
        end
        local first = firstOpen()
        frame(first)
        refresh(false)
        if first then
            showRules()
        end
        -- the state may be old: asked again, the answer redraws
        if g_clock.millis() - lastSend > 2000 then
            send({ action = 'open' })
        end
    end
end

function hide()
    hideCard()
    if window then
        -- (nothing of the board moves while nobody sees it)
        TramaBoard.stopAnimations()
        window:hide()
    end
end

function toggle()
    if window and window:isVisible() then
        hide()
    else
        show()
    end
end

function isVisible()
    return window and window:isVisible() or false
end

-- ---------------------------------------------------------------- server

local function onBoard(data)
    local parts = tonumber(data.parts) or 1
    local part = tonumber(data.part) or 1
    if not rawBoard or rawBoard.parts ~= parts or part == 1 then
        rawBoard = { parts = parts, got = {}, count = 0, fields = {} }
    end
    if not rawBoard.got[part] then
        rawBoard.got[part] = data
        rawBoard.count = rawBoard.count + 1
    end
    for key, value in pairs(data) do
        if key ~= 'cells' and key ~= 'knots' and key ~= 'part' and key ~= 'parts' and key ~= 'action' then
            rawBoard.fields[key] = value
        end
    end
    if rawBoard.count < parts then
        return
    end
    local joined = rawBoard.fields
    joined.cells, joined.knots = {}, {}
    for index = 1, parts do
        local msg = rawBoard.got[index]
        for _, cell in ipairs(msg.cells or {}) do
            table.insert(joined.cells, cell)
        end
        for _, knot in ipairs(msg.knots or {}) do
            table.insert(joined.knots, knot)
        end
    end
    rawBoard = nil
    local ok, built = pcall(function()
        return TramaGeom.build(TramaGeom.fromProtocol(joined))
    end)
    if not ok then
        g_logger.error('[trama] board: ' .. tostring(built))
        return
    end
    board = built
    board.stats = type(joined.stats) == 'table' and joined.stats or nil
    board.tags = type(joined.tags) == 'table' and joined.tags or nil
    board.when = type(joined.when) == 'table' and joined.when or nil
    -- whether the cells bring their own numbers (a plan's totals add up)
    for _, cell in ipairs(board.cellList) do
        if type(cell.stats) == 'table' and #cell.stats > 0 then
            board.cellStats = true
            break
        end
    end
    boardVersion = joined.cv or joined.v
    if window then
        TramaBoard.setBoard(board)
    end
    if state then
        openSlot(slot)
    end
    updateRow()
    if window and window:isVisible() and state then
        frame(firstOpen())
        refresh(false)
    end
end

local boardAsked = false

local function onState(data)
    -- a state with no board here (the server sent it to this login before
    -- this module could keep it, e.g. on another opcode's request): asked
    -- again, once
    -- (after the server's 250 ms floor for a repeated action)
    if not board and not boardAsked then
        boardAsked = true
        scheduleEvent(function()
            if not board and g_game.isOnline() then
                send({ action = 'open', board = 1 })
            end
        end, 400)
    end
    local before = state and state.active == slot and type(state.awake) == 'table' and TramaGeom.toSet(state.awake) or nil
    state = data
    restUntil = g_clock.millis() + (tonumber(data.cooldown) or 0) * 1000
    if not window or not window:isVisible() then
        slot = state.active or 1
    end
    local answered = data.ok and pending or nil
    if data.ok then
        pending = nil
    end
    if board and sent and sameSet(shownKnotsFor(sent.slot), sent.set) then
        -- (a click made since then is another change: it goes next)
        if waiting[sent.slot] == sent.set then
            waiting[sent.slot] = nil
        end
        sent = nil
    end
    if board and not preview then
        plan = waiting[slot] or shownKnots()
        planned = waiting[slot] ~= nil
        if window and window:isVisible() then
            if answered == 'swap' then
                setMessage(T('Build trocada.', 'Build switched.'), '#60f860', 4000)
            elseif answered == 'rename' then
                setMessage('')
            end
        end
    end
    if next(waiting) then
        sendSoon()
    end
    updateRow()
    if data.open then
        if window and window:isVisible() then
            refresh(false)
        else
            show()
        end
    elseif window and window:isVisible() then
        if window.message:getText() == T('Carregando o Opus...', 'Loading the Opus...') then
            setMessage('')
            openSlot(state.active or 1)
            frame(firstOpen())
            if firstOpen() then
                showRules()
            end
        end
        refresh(false)
        -- what the server woke that the plan had not shown
        if before and board then
            for id in pairs(TramaGeom.toSet(state.awake or {})) do
                if not before[id] and not lastAwakePlan[id] then
                    TramaBoard.awaken(id)
                end
            end
        end
    end
end

-- somebody near said !trama <code>: a notice with a button to see it
function onLink(data)
    if not data.code or not modules.game_brevespanel or not modules.game_brevespanel.notify then
        return
    end
    local who = tostring(data.from or '')
    local text = T('%s mostrou uma build do Opus (%d pontos).', '%s showed a build of the Opus (%d points).', who, tonumber(data.used) or 0)
    modules.game_brevespanel.notify('trama', text, T('Ver', 'See'), function()
        previewCode(data.code, who)
    end)
end

local function onOpcode(protocol, opcode, data)
    if type(data) ~= 'table' then
        return
    end
    local action = data.action
    if action == 'board' then
        onBoard(data)
    elseif action == 'state' then
        onState(data)
    elseif action == 'refuse' then
        if data.what == 'apply' and sent then
            local index, set = sent.slot, sent.set
            sent = nil
            if data.why == 'cooldown' and not pending then
                -- (a fight began since the last answer: it goes when it may)
                restUntil = g_clock.millis() + (tonumber(data.cooldown) or 10) * 1000
                sendSoon(50)
                return
            end
            -- not possible: the board goes back to what he has
            if waiting[index] == set and not pending then
                waiting[index] = nil
            end
            if index == slot and board and not preview then
                openSlot(slot)
                refresh(false)
            end
        end
        pending = nil
        local text = pair(data.text)
        if text == '' then
            text = T('O Opus recusou.', 'The Opus refused.')
        end
        if window and window:isVisible() then
            setMessage(text, '#f75f5f', 8000)
        elseif modules.game_textmessage then
            modules.game_textmessage.displayFailureMessage(text)
        end
    elseif action == 'show' then
        show()
    elseif action == 'link' then
        onLink(data)
    elseif action == 'preview' then
        pending = nil
        if not board then
            return
        end
        if data.ok == false then
            setMessage(pair(data.text), '#f75f5f', 8000)
            return
        end
        preview = {
            knots = TramaGeom.toSet(type(data.knots) == 'table' and data.knots or {}),
            awake = type(data.awake) == 'table' and TramaGeom.toSet(data.awake) or nil,
            totals = data.totals, code = data.code, sector = data.sector, name = pendingName,
            start = tonumber(data.start),
        }
        pendingName = nil
        show()
        plan = TramaGeom.copy(preview.knots)
        planned = false
        local x, y = territoryCentre()
        TramaBoard.centreOn(x, y, TramaBoard.FAR)
        refresh(false)
    end
end

local function onGameStart()
    -- each client at its own moment (g_game.spreadDelay): a login rush
    -- brings hundreds of clients in the same minute
    removeEvent(openEvent)
    openEvent = scheduleEvent(function()
        openEvent = nil
        if g_game.isOnline() and not state then
            send({ action = 'open' })
        end
    end, g_game.spreadDelay and g_game.spreadDelay(4000, 10000) or 0)
end

local function onGameEnd()
    removeEvent(openEvent)
    removeEvent(sendEvent)
    removeEvent(diffEvent)
    openEvent, sendEvent, diffEvent = nil, nil, nil
    hide()
    -- a line of this character (over, a refusal) is not the next one's
    if window then
        removeEvent(messageEvent)
        window.message:setText('')
        window.overShown, window.canShown = nil, nil
    end
    state, plan, planned, preview, sent, pending, changedFrom = nil, nil, false, nil, nil, nil, nil
    waiting, history, restUntil = {}, {}, 0
    TramaScene.forgetOutfit()
    -- the board is static: kept for the next login of the session (the
    -- server sends it again only when its version changed)
end

function init()
    TramaScene.say = T
    TramaBoard.sectorName = sectorName
    TramaBoard.cellName = cellName
    -- (what a big one gives, under its name as it turns on)
    TramaBoard.moreOf = function(n)
        return n == 1 and T('+1 bônus ligado', '+1 bonus on') or T('+%d bônus ligados', '+%d bonuses on', n)
    end
    TramaBoard.gainOf = function(cell)
        local _, blocks = schemeOf(cell)
        local line = blocks and blocks[1] and not blocks[1].bad and blocks[1][1]
        return line and ((line.value .. ' ' .. line.text):gsub('[%[%]]', '')) or ''
    end
    ProtocolGame.registerExtendedJSONOpcode(OPCODE, onOpcode)
    connect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
    connect(LocalPlayer, { onOutfitChange = TramaScene.onOutfit })
    -- (its place in the menu is there from the start: coming with the
    -- server's answer, seconds after the login, it moved the others)
    if modules.game_brevespanel then
        panelButton = modules.game_brevespanel.addFeature('trama', toggle)
    end
    if g_game.isOnline() then
        onGameStart()
    end
end

function terminate()
    removeEvent(openEvent)
    removeEvent(messageEvent)
    removeEvent(sendEvent)
    removeEvent(diffEvent)
    disconnect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
    disconnect(LocalPlayer, { onOutfitChange = TramaScene.onOutfit })
    ProtocolGame.unregisterExtendedJSONOpcode(OPCODE)
    TramaBoard.detach()
    hideCard()
    if panelButton then
        panelButton:destroy()
        panelButton = nil
    end
    if window then
        window:destroy()
        window = nil
    end
end

-- for tools and tests: the state of the window
function debugState()
    return { board = board ~= nil, state = state ~= nil, slot = slot, planned = planned, plan = plan and TramaGeom.count(plan) or 0 }
end

-- the card of a bonus ("sector/slot") without the mouse (tools/trama)
function debugCard(key, docked)
    for _, cell in ipairs(board and board.cellList or {}) do
        if tostring(cell.sector) .. '/' .. tostring(cell.slot) == key then
            local side = window.side:getRect()
            TramaCardView.show(cellSpec(cell), { x = 400, y = 380, width = 40, height = 40,
                dock = docked and { x = side.x, y = side.y, width = side.width, height = side.height, veil = veil } or nil })
            return TramaCardView.widget()
        end
    end
end

-- a stub server for the screenshots (never set in the game): what the
-- window sends goes to `fn`, which answers through receive()
function setSendHook(fn)
    sendHook = fn
end

function receive(data)
    onOpcode(nil, OPCODE, data)
end
