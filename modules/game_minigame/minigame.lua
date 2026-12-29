-- The minigame events of the server (scripts/minigames: the Bomb Arena and
-- football), extended opcode 151, JSON.
--
-- While the player is in one, the server sends what the panel at the top of
-- the map shows, and { game = false } when it is over:
--   title, clock, seconds   the game and a countdown (counted down here)
--   score = { a, b, sa, sb }            football: the two teams and their goals
--   icons = { { item, text, tip }, ... }  the Bomb Arena: barrels, range, speed...
--   names = { { text, state }, ... }    who is in ("me", "in"), ready to start
--                                       ("ready", a room's wait) and out ("out")
--   lines = { text, ... }, hint         plain lines, and how to play
--   kick                                the Bomb Arena: he has the kick
-- Space is the action key meanwhile (drop a barrel, shoot the ball), sent
-- back as "act". Without this module the same action is the !b command.
-- In the Bomb Arena a step against a barrel is the kick ("kick:<dir>", from
-- game_walk's onBlockedStep), and the walk keeps to the grid's four ways
-- (blocksDiagonal), as in the classic game.

local OPCODE = 151

-- a name's pip and text by its state: in the game, ready (a room's wait),
-- out; the player's own name is white and brighter
local PIP_COLORS = { me = '#60f860', ['in'] = '#60f860', out = '#505050', ready = '#e8c77a' }
local NAME_COLORS = { me = '#ffffff', ['in'] = '#c0c0c0', out = '#707070', ready = '#e8c77a' }
local TEAM_COLORS = { '#f75f5f', '#6fa8ff' }
local HUD_WIDTH = 300
local CHIP_SPACING = 10
local NAME_CELL = 94 -- three names a row; two when a name is longer
local BARREL = 60151 -- the Bomb Arena's barrel (the server's 10_bombs.lua)

local hud
local clockLabel -- the clock's number (the head's right)
local clockCaption -- its words before it ("Lava em")
local clockText = ''
local leaveBox
local shownPhase
local shownIcons = 0
local deadline = 0
local clockEvent
local bound = false
local boundChat -- the chat's input the key is also bound on
local lastAct = 0
local holder -- who else holds Space now: { name, down, up } (game_truco, football.lua)
local shownGame -- the game of the HUD shown
local canKick = false
local lastKick = 0

-- the fonts draw one glyph per byte (Latin-1); this file is UTF-8
local function latin(text)
    return (tostring(text):gsub('[\194\195][\128-\191]', function(pair)
        local a, b = pair:byte(1, 2)
        return string.char((a - 194) * 64 + b)
    end))
end

local function mapPanel()
    return modules.game_interface and modules.game_interface.getMapPanel()
end

-- the chat's input, when the chat is on
local function chatInput()
    local console = modules.game_console
    if not console or not console.isChatEnabled or not console.isChatEnabled() then
        return nil
    end
    return console.consoleTextEdit
end

local function onSpace()
    if not g_game.isOnline() then
        return
    end
    -- a name being typed in a window's field (the room's invitation) keeps
    -- its spaces: the action key is for the game screen (the chat's own field
    -- keeps the focus after the chat is turned off, hidden: not a field then)
    local focused = g_keyboard.getFocusedField()
    if focused and focused ~= chatInput() then
        return
    end
    local input = chatInput()
    local text = input and input:getText() or ''
    -- a sentence being written keeps its spaces
    if text:gsub(' ', '') ~= '' then
        return
    end
    -- (bound on the chat's input and on the root: one press, one action)
    local now = g_clock.millis()
    if now - lastAct < 80 then
        return true
    end
    lastAct = now
    if holder then
        holder.down()
    else
        local protocol = g_game.getProtocolGame()
        if protocol then
            protocol:sendExtendedOpcode(OPCODE, 'act')
        end
    end
    -- the space this key also typed into an empty chat line goes away
    if input then
        scheduleEvent(function()
            local now = chatInput()
            if now and now:getText():gsub(' ', '') == '' then
                now:clearText()
            end
        end, 1)
    end
    return true
end

local function onSpaceUp()
    if holder and holder.up then
        holder.up()
    end
end

local function bind(on)
    if on == bound then
        return
    end
    bound = on
    -- the chat's input too: with the chat on (the owner, 2026-11-30: "o space
    -- tbm n funciona" with the chat on) the key must not depend on the input
    -- passing it on to the root
    local console = modules.game_console
    local input = console and console.consoleTextEdit
    if on then
        g_keyboard.bindKeyDown('Space', onSpace)
        g_keyboard.bindKeyUp('Space', onSpaceUp)
        if input then
            g_keyboard.bindKeyDown('Space', onSpace, input)
            g_keyboard.bindKeyUp('Space', onSpaceUp, input)
            boundChat = input
        end
    else
        g_keyboard.unbindKeyDown('Space', onSpace)
        g_keyboard.unbindKeyUp('Space', onSpaceUp)
        if boundChat then
            g_keyboard.unbindKeyDown('Space', onSpace, boundChat)
            g_keyboard.unbindKeyUp('Space', onSpaceUp, boundChat)
            boundChat = nil
        end
    end
end

-- Space is the game's own key while one runs (a bomb, a kick)
function usesSpace()
    return bound == true
end

-- Space for another module's game (the Truco table): the same rules, a
-- sentence in the chat keeps its spaces. `down` nil lets it go; `up` is the
-- key let go
function holdSpace(name, down, up)
    if down then
        holder = { name = name, down = down, up = up }
        bind(true)
    elseif holder and holder.name == name then
        holder = nil
        bind(hud ~= nil)
    end
end

-- While a match is on, the chat lets go of the keyboard (game_console)
local function matchKeys(on)
    local console = modules.game_console
    if console and console.holdForMatch and console.holdForMatch(on) then
        modules.game_textmessage.displayGameMessage(tr('You are writing in the chat: Enter sends it, Esc drops it, and the keys are for the match.'))
    end
end

local function showClock()
    if not clockLabel then
        return
    end
    local left = math.max(0, math.ceil((deadline - g_clock.millis()) / 1000))
    local shown = deadline > 0 and left > 0
    clockLabel:setVisible(shown)
    if clockCaption then
        clockCaption:setVisible(shown and clockText ~= '')
    end
    if not shown then
        return
    end
    -- the last seconds in orange
    clockLabel:setColor(left <= 10 and '#f7a55f' or '#ffffff')
    clockLabel:setText(string.format('%d:%02d', math.floor(left / 60), left % 60))
end

-- the corners' boxes (game_hunttasks: the task's card, the boss's chip)
-- step under the HUD when they would meet, and back up when it goes
local function placeCorners()
    local tasks = modules.game_hunttasks
    if tasks and tasks.TaskTier and tasks.TaskTier.placeCorners then
        addEvent(tasks.TaskTier.placeCorners)
    end
end

local function close()
    matchKeys(false)
    Football.close()
    bind(holder ~= nil)
    if clockEvent then
        removeEvent(clockEvent)
        clockEvent = nil
    end
    if hud then
        hud:destroy()
        hud = nil
    end
    clockLabel, clockCaption = nil, nil
    deadline = 0
    shownGame, shownPhase, shownIcons = nil, nil, 0
    canKick = false
    if leaveBox then
        leaveBox:destroy()
        leaveBox = nil
    end
    placeCorners()
end

-- An arrow before it is a step (game_walk): football's choice takes it
function onWalkKey(dir)
    return Football.walkKey(dir)
end

-- The Bomb Arena walks the grid's four ways (game_walk asks before a step):
-- a diagonal step cut between two barrels, or out of a blast in one step.
function blocksDiagonal()
    return hud ~= nil and shownGame == 'bomb'
end

-- A step against a tile nobody walks into (game_walk): with the kick, a
-- barrel there goes sliding, as in the classic game. The server checks it.
function onBlockedStep(dir, tile)
    if not hud or shownGame ~= 'bomb' or not canKick or not tile or dir > West then
        return
    end
    local barrel = false
    for _, item in ipairs(tile:getItems() or {}) do
        if item:getId() == BARREL then
            barrel = true
            break
        end
    end
    local now = g_clock.millis()
    if not barrel or now - lastKick < 200 then
        return
    end
    lastKick = now
    local protocol = g_game.getProtocolGame()
    if protocol then
        protocol:sendExtendedOpcode(OPCODE, 'kick:' .. dir)
    end
end

local function addLine(style, text, color)
    local label = g_ui.createWidget(style, hud)
    label:setText(tostring(text))
    if color then
        label:setColor(color)
    end
    return label
end

local function closeLeaveBox()
    if leaveBox then
        leaveBox:destroy()
        leaveBox = nil
    end
end

-- Sair: the same as !sair. Out of a match under way he is paid nothing,
-- so that one is asked first; a wait, a room's ledge or the end are not
local function leaveGame()
    closeLeaveBox()
    local function send()
        closeLeaveBox()
        local protocol = g_game.getProtocolGame()
        if protocol then
            protocol:sendExtendedOpcode(OPCODE, json.encode({ action = 'leave' }))
        end
    end
    if shownPhase ~= 'play' or shownIcons == 0 then
        send()
        return
    end
    leaveBox = displayGeneralBox(latin('Sair da partida'), latin('Quem sai no meio da partida não ganha nada. Sair mesmo assim?'), {
        { text = latin('Sair'), callback = send },
        { text = latin('Ficar'), callback = closeLeaveBox },
        anchor = AnchorHorizontalCenter,
    }, send, closeLeaveBox)
end

-- the room's "call someone": the Eventos window on the rooms, the name's field
local function callSomeone()
    if showEvents then
        showEvents()
        roomsPage('rooms', true)
        focusInvite()
    end
end

-- The server's hint ("Espaço (ou !b): soltar barril", "Você está pronto ·
-- !sair: sair") as the key cap and what it does; the !sair part is the Sair
-- button's (its tooltip); a hint with no key is a quiet line
local function splitHint(hint)
    local key, alt, action, status, plain
    for part in (tostring(hint or '') .. ' \183 '):gmatch('(.-)%s+\183%s+') do
        part = part:gsub('^%s+', ''):gsub('%s+$', '')
        if part:find('^!sair') then
            -- (the Sair button says it)
        elseif not key and part:find('^Espa') then
            local head, rest = part:match('^([^:]+):%s*(.+)$')
            if head then
                key = head:match('^(%S+)')
                alt = head:match('%((.-)%)')
                action = rest
            else
                plain = part
            end
        elseif part:find('^Voc') then
            status = part
        elseif part ~= '' then
            plain = plain and (plain .. ' \183 ' .. part) or part
        end
    end
    if action == 'pronto' then
        action = 'ficar pronto'
    end
    return key, alt, action, status, plain
end

local function textWidth(widget)
    return widget:getTextSize().width
end

local function show(data)
    local parent = mapPanel()
    if not parent then
        return
    end
    if data.foot then
        -- football has boxes of its own (football.lua)
        shownPhase, shownIcons = data.phase, 1
        Football.show(data)
        matchKeys(data.foot.phase == 'play')
        return
    end
    closeLeaveBox()
    if hud then
        hud:destroyChildren()
    else
        hud = g_ui.createWidget('MinigameHud', parent)
        hud:addAnchor(AnchorTop, 'parent', AnchorTop)
        hud:addAnchor(AnchorHorizontalCenter, 'parent', AnchorHorizontalCenter)
        hud:setMarginTop(8)
    end
    hud:setWidth(HUD_WIDTH)
    shownGame = data.game
    shownPhase = data.phase
    canKick = data.kick ~= nil and data.kick ~= false
    local need = 0 -- the widest line, to widen the box past 300 px

    -- the head: the game, and its clock on the right
    local head = g_ui.createWidget('MinigameHudHead', hud)
    head.title:setText(tostring(data.title or ''))
    clockLabel, clockCaption = head.clock, head.clockLabel
    clockText = tostring(data.clock or ''):gsub(':%s*$', '')
    clockCaption:setText(clockText)
    local seconds = tonumber(data.seconds) or 0
    deadline = seconds > 0 and (g_clock.millis() + seconds * 1000) or 0
    clockLabel:setText('0:00')
    need = math.max(need, textWidth(head.title) + 16 + textWidth(clockCaption) + 5 + textWidth(clockLabel))

    local score = type(data.score) == 'table' and data.score or nil
    if score then
        local row = g_ui.createWidget('MinigameHudScore', hud)
        row.goals:setText(string.format('%d  x  %d', tonumber(score.sa) or 0, tonumber(score.sb) or 0))
        row.teamA:setText(tostring(score.a or ''))
        row.teamA:setColor(TEAM_COLORS[1])
        row.teamB:setText(tostring(score.b or ''))
        row.teamB:setColor(TEAM_COLORS[2])
        local side = math.max(textWidth(row.teamA), textWidth(row.teamB)) + 10
        need = math.max(need, textWidth(row.goals) + 2 * side)
    end

    local icons = type(data.icons) == 'table' and data.icons or {}
    shownIcons = #icons
    if #icons > 0 then
        local row = g_ui.createWidget('MinigameHudRow', hud)
        local chips = g_ui.createWidget('MinigameHudChips', row)
        -- each chip as wide as its text (an icon alone for a power with no
        -- number)
        local total = 0
        for _, icon in ipairs(icons) do
            local chip = g_ui.createWidget('MinigameHudChip', chips)
            local item = g_ui.createWidget('MinigameHudIcon', chip)
            item:setItemId(tonumber(icon.item) or 0)
            local value = g_ui.createWidget('MinigameHudValue', chip)
            local text = tostring(icon.text or '')
            value:setText(text)
            local width = item:getWidth() + (text ~= '' and (value:getMarginLeft() + value:getTextSize().width + 2) or 0)
            chip:setWidth(width)
            total = total + width
            if icon.tip and icon.tip ~= '' then
                -- (under the mouse: what the picture means)
                chip:setPhantom(false)
                chip:setTooltip(tostring(icon.tip))
            end
        end
        chips:setWidth(total + (#icons - 1) * CHIP_SPACING)
        need = math.max(need, chips:getWidth())
    end

    -- the server's lines; at the end of a match the first is the result
    local key, alt, action, status, plain = splitHint(data.hint)
    local lines = type(data.lines) == 'table' and data.lines or {}
    for index, line in ipairs(lines) do
        local label
        if index == 1 and data.phase == 'over' then
            label = addLine('MinigameHudResult', line)
        else
            -- (an alarm of the game: "A lava está fechando a arena!", "Gol de ouro...!")
            label = addLine('MinigameHudLine', line, tostring(line):find('!') and '#f7a55f' or nil)
        end
        need = math.max(need, textWidth(label))
    end
    if status then
        need = math.max(need, textWidth(addLine('MinigameHudLine', status, '#60f860')))
    end

    -- who is in: three names a row (two when one is long; laid out below,
    -- once the box's width is known)
    local names = type(data.names) == 'table' and data.names or {}
    local grid, widest
    if #names > 0 then
        grid = g_ui.createWidget('MinigameHudNames', hud)
        local me = g_game.getCharacterName and g_game.getCharacterName() or ''
        widest = 0
        for _, entry in ipairs(names) do
            local cell = g_ui.createWidget('MinigameHudName', grid)
            local state = entry.state
            if state == 'in' and entry.text == me then
                state = 'me'
            end
            cell.name:setText(tostring(entry.text or ''))
            cell.name:setColor(NAME_COLORS[state] or NAME_COLORS['in'])
            cell.pip:setBackgroundColor(PIP_COLORS[state] or PIP_COLORS['in'])
            if state == 'me' or entry.text == me then
                cell.name:setFont('verdana-11px-antialised')
            end
            widest = math.max(widest, textWidth(cell.name))
            -- (under the mouse: the whole name, and its state in words)
            local tip = state == 'out' and latin(' (fora)') or (state == 'ready' and latin(' (pronto)') or '')
            cell:setPhantom(false)
            cell:setTooltip(tostring(entry.text or '') .. tip)
        end
    end

    local calling = tostring(data.hint or ''):find('!chamar') ~= nil
    if calling then
        -- (the button below says it: "Chamar alguém")
        plain = nil
    end
    if plain and plain ~= '' then
        need = math.max(need, textWidth(addLine('MinigameHudLine', plain, '#909090')))
    end

    -- the action key, the room's call and the way out
    local over = data.phase == 'over'
    local keys = g_ui.createWidget('MinigameHudKeys', hud)
    keys.key:setVisible(key ~= nil)
    keys.action:setVisible(key ~= nil)
    if key then
        keys.key:setText(key)
        keys.key:setTooltip(alt and string.format('%s %s', key, alt) or '')
        keys.action:setText(action or '')
    end
    keys.leave:setText(latin('Sair'))
    keys.leave:setVisible(not over)
    keys.leave:setTooltip(latin('Sair do jogo (o mesmo que !sair)'))
    keys.leave.onClick = leaveGame
    keys.call:setVisible(calling)
    keys.call:setText(latin('Chamar alguém'))
    keys.call:setTooltip(latin('Abre as Salas de Bombas para chamar um jogador pelo nome (ou digite !chamar Nome)'))
    keys.call.onClick = callSomeone
    if key == nil and over then
        keys:destroy()
    else
        local width = (key and (keys.key:getWidth() + 6 + textWidth(keys.action)) or 0)
            + (not over and (keys.leave:getWidth() + 8) or 0) + (calling and (keys.call:getWidth() + 4) or 0)
        need = math.max(need, width)
    end

    hud:setWidth(math.max(HUD_WIDTH, need + hud:getPaddingLeft() + hud:getPaddingRight() + 2))
    if grid then
        -- as many columns as fit the widest name (three in 300 px), at least
        -- two: a longer name is cut, whole under the mouse
        local room = hud:getWidth() - hud:getPaddingLeft() - hud:getPaddingRight()
        local columns = math.max(2, math.floor(room / math.max(NAME_CELL, widest + 14)))
        grid:getLayout():setCellSize({ width = math.floor(room / columns), height = 14 })
    end

    showClock()
    placeCorners()
    if not clockEvent then
        clockEvent = cycleEvent(showClock, 500)
    end
    bind(true)
    matchKeys(data.phase == 'play')
end

local function onOpcode(protocol, opcode, buffer)
    if buffer:sub(1, 1) == '~' then
        Football.line(buffer:sub(2))
        return
    end
    local ok, data = pcall(json.decode, buffer)
    if ok and type(data) == 'table' and data.hub then
        -- the Eventos window's list (events.lua)
        onHub(data)
        return
    end
    if ok and type(data) == 'table' and data.go == 'war' then
        -- through its portal in the events' room (game_shaders/horizon.lua)
        if modules.game_warroom then
            modules.game_warroom.show()
        end
        return
    end
    if ok and type(data) == 'table' and data.invite then
        -- called to a room of the Bomb Arena (events.lua)
        onInvite(data.invite)
        return
    end
    if not ok or type(data) ~= 'table' or not data.game then
        close()
        return
    end
    show(data)
end

local function onGameEnd()
    close()
    eventsGameEnd()
end

function init()
    g_ui.importStyle('minigame')
    g_ui.importStyle('football')
    Football.askLeave = leaveGame
    initEvents()
    ProtocolGame.registerExtendedOpcode(OPCODE, onOpcode)
    connect(g_game, { onGameStart = eventsGameStart, onGameEnd = onGameEnd })
end

function terminate()
    disconnect(g_game, { onGameStart = eventsGameStart, onGameEnd = onGameEnd })
    ProtocolGame.unregisterExtendedOpcode(OPCODE)
    close()
    terminateEvents()
end
