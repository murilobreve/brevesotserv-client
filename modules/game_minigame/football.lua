-- Football in the client (the server's scripts/minigames/20_football.lua).
-- minigame.lua hands over what the server sends about it: the HUD's data
-- (Football.show) and the short lines that begin with "~" (Football.line).
--
-- The ball is drawn here, always moving, from what the server says happened
-- to it: at somebody's feet it runs a little ahead and comes back with each
-- step; kicked, it follows its whole path at once (the same sum the server
-- makes: `keep` of its speed is left after each tenth of a second), rises,
-- bounces and rolls on until somebody has it. So it is smooth on any
-- connection.
--
-- Keys: Space (holdSpace in minigame.lua, down and up). With the ball, held
-- it loads the bar over his head: yellow is the perfect shot, and a mark in
-- the goal shows the corner it goes to. A ring lies round whoever gets the
-- ball: the mate a tap would find, or the one a pass is on its way to. Before the
-- match the arrows choose a kit and a legend, up confirms (Football.walkKey).

Football = {}

local OPCODE = 151
local BALL = '/game_minigame/images/ball'
local CELL, TURNS = 24, 12
local TICK = 100 -- ms: the server's tick, the unit of the ball's speed
local STATS = { { 'r', 'Ritmo' }, { 'p', 'Passe' }, { 'c', 'Chute' } }
local COLUMNS = 6

local data -- the last HUD of the server
local deadline = 0
local boxes = {} -- choice, score, me, radar, line
local ball -- { mode = 'held' | 'path' | 'rest', ... }
local ballWidget, shadowWidget, ballOn
local ghosts = {}
local spin = 0 -- how far it has rolled, in turns
local heading = 0
local frameEvent, lastFrame
local downAt -- Space went down
local pressedAt -- Space went down with the ball at his feet
local carried -- it was down before the ball came
local charge
local downBar, downSince, downFor -- on the ground: the bar that empties
local marked -- the creature's id that gets the ball (`~m`)
local markWidget, markOn
local aimWidget, aimOn
local dots = {}
local cursor = 1
local cursorPhase
local lastWalk = {}

local function L(text, ...)
    text = (tostring(text):gsub('[\194\195][\128-\191]', function(pair)
        local a, b = pair:byte(1, 2)
        return string.char((a - 194) * 64 + b)
    end))
    if select('#', ...) > 0 then
        return string.format(text, ...)
    end
    return text
end

local function mapPanel()
    return modules.game_interface and modules.game_interface.getMapPanel()
end

local function alive(widget)
    return widget and not widget:isDestroyed()
end

local function kill(widget)
    if alive(widget) then
        widget:destroy()
    end
end

local function send(text)
    local protocol = g_game.getProtocolGame()
    if protocol then
        protocol:sendExtendedOpcode(OPCODE, text)
    end
end

local function tileSize()
    return modules.game_interface and modules.game_interface.getMapTileSize() or 32
end

-- ------------------------------------------------------------ the ball

local function dropBall()
    kill(ballWidget)
    kill(shadowWidget)
    for _, ghost in ipairs(ghosts) do
        kill(ghost)
    end
    ballWidget, shadowWidget, ballOn, ghosts = nil, nil, nil, {}
end

-- the ball's widgets on `thing` (a creature or a tile); made again when the
-- map let go of them
local FLAME = { '#ffe25a', '#ffb52e', '#ff8a1e', '#ff5a14', '#d8380c' } -- the trail, from the ball back
local function hang(thing, name)
    if ballOn == name and alive(ballWidget) and ballWidget:getParent() and alive(shadowWidget) then
        return true
    end
    dropBall()
    local function make(style, image)
        local widget = g_ui.createWidget(style)
        widget:setImageSource(image)
        thing:attachWidget(widget)
        if not widget:getParent() then
            widget:destroy()
            return nil
        end
        return widget
    end
    shadowWidget = make('FootBall', '/game_minigame/images/shadow')
    if ball.fire then
        for index, color in ipairs(FLAME) do
            local ghost = make('FootBall', '/game_minigame/images/glow')
            if ghost then
                ghost:setImageColor(color)
                ghost:setOpacity(1 - index * 0.13)
                ghosts[index] = ghost
            end
        end
    end
    ballWidget = make('FootBall', BALL)
    if not ballWidget or not shadowWidget then
        dropBall()
        return false
    end
    ballOn = name
    -- (the boxes stay over the ball that has just come)
    for _, box in pairs(boxes) do
        if alive(box) then
            box:raise()
        end
    end
    return true
end

local function drawAt(widget, x, y, size)
    widget:setSize({ width = size, height = size })
    modules.game_interface.moveOnMap(widget, x - size / 2, y - size / 2)
end

local function picture(widget)
    local row = math.floor(heading / (math.pi / 4) + 0.5) % 8
    local column = math.floor(spin * TURNS) % TURNS
    widget:setImageClip({ x = column * CELL, y = row * CELL, width = CELL, height = CELL })
end

-- (x, y): the ball on the ground, from the point the map gives its widget;
-- up: how high over it, in tiles
local trail = {}
local function drawBall(x, y, up)
    local tile = tileSize()
    local size = math.max(16, math.floor(tile * CELL / 32 * (1 + up * 0.22)))
    drawAt(shadowWidget, x + up * tile * 0.12, y + tile * 0.09 + up * tile * 0.10, math.floor(size * (1 - up * 0.12)))
    shadowWidget:setOpacity(1 - up * 0.35)
    drawAt(ballWidget, x, y - up * tile * 0.8, size)
    picture(ballWidget)
    if #ghosts > 0 then
        table.insert(trail, 1, { x, y - up * tile * 0.8 })
        trail[12] = nil
        for index, ghost in ipairs(ghosts) do
            local at = trail[index * 2] or trail[#trail]
            drawAt(ghost, at[1], at[2], math.floor(size * (1.35 - index * 0.17)))
        end
    end
end

-- (measured on the painted players, whose feet are lower than a doll's)
local FEET = { [North] = { 12, 13 }, [East] = { 25, 25 }, [South] = { 9, 32 }, [West] = { -3, 27 } }
local RUN = { [North] = { 0, -1 }, [East] = { 1, 0 }, [South] = { 0, 1 }, [West] = { -1, 0 } }

local function dropMark()
    kill(markWidget)
    markWidget, markOn = nil, nil
end

local function dropAim()
    kill(aimWidget)
    aimWidget, aimOn = nil, nil
end

-- the ring round the feet of who gets the ball: green when it is this player
local function drawMark(now)
    local creature = marked and g_map.getCreatureById(marked)
    if not creature or not creature:getPosition() then
        dropMark()
        return
    end
    if markOn ~= marked or not alive(markWidget) or not markWidget:getParent() then
        dropMark()
        markWidget = g_ui.createWidget('FootBall')
        markWidget:setImageSource('/game_minigame/images/mark')
        local player = g_game.getLocalPlayer()
        markWidget:setImageColor(player and player:getId() == marked and '#60f860' or '#ffd93b')
        creature:attachWidget(markWidget)
        if not markWidget:getParent() then
            dropMark()
            return
        end
        markOn = marked
    end
    local unit = tileSize() / 32
    local wide = (44 + 3 * math.sin(now / 130)) * unit
    markWidget:setSize({ width = math.floor(wide), height = math.floor(wide * 34 / 52) })
    modules.game_interface.moveOnMap(markWidget, 6 * unit - wide / 2, 25 * unit - wide * 17 / 52)
end

-- with this load the ball dies before the line (the aim and the bar are grey)
local function tooFar(foot, player, part)
    local reach, me = foot.reach, player and player:getPosition()
    if not reach or not me then
        return false
    end
    local goes = reach[1] + reach[2] * math.min(1, part) + ((foot.fire or part >= foot.perfect and part <= foot.wide) and reach[3] or 0)
    return math.abs(foot.x + foot.goal[1] - me.x) > goes
end

-- where the shot goes while Space loads it: up, down or the middle of the
-- goal, by where he looks (20_football.lua, shoot)
local function drawAim(now)
    local foot = data and data.foot
    local player = g_game.getLocalPlayer()
    if not foot or not foot.goal or not player or not pressedAt or now - pressedAt <= foot.tap then
        dropAim()
        return
    end
    local dir = player:getDirection()
    local low, high = foot.goal[2], foot.goal[3]
    local row = dir == North and low or (dir == South and high or (low + high) / 2)
    local pos = { x = foot.x + foot.goal[1], y = foot.y + math.floor(row + 0.5), z = 7 }
    local name = pos.x .. ':' .. pos.y
    if aimOn ~= name or not alive(aimWidget) or not aimWidget:getParent() then
        dropAim()
        local ground = g_map.getTile(pos)
        if not ground then
            return
        end
        aimWidget = g_ui.createWidget('FootBall')
        aimWidget:setImageSource('/game_minigame/images/aim')
        ground:attachWidget(aimWidget)
        if not aimWidget:getParent() then
            dropAim()
            return
        end
        aimOn = name
    end
    local tile = tileSize()
    local part = (now - pressedAt) / foot.full
    aimWidget:setImageColor(tooFar(foot, player, part) and '#808080' or part > foot.wide and '#f75f5f' or (part >= foot.perfect and '#ffffff' or '#ffd93b'))
    drawAt(aimWidget, tile * 0.5, (foot.y + row - pos.y + 0.5) * tile, math.floor(tile * 0.9))
end

local onSpaceUp

local function frame()
    local now = g_clock.millis()
    local passed = math.min(100, now - (lastFrame or now))
    lastFrame = now
    drawMark(now)
    drawAim(now)
    if charge and alive(charge) and pressedAt and data and data.foot then
        local foot = data.foot
        local part = math.min(1.05, (now - pressedAt) / foot.full)
        charge:setVisible(now - pressedAt > foot.tap)
        charge.fill:setWidth(math.floor(math.min(1, part) * 72))
        charge.fill:setBackgroundColor(tooFar(foot, g_game.getLocalPlayer(), part) and '#a0a0a0' or (part > foot.wide and '#f75f5f' or (part >= foot.perfect and '#ffffff' or '#60f860')))
    end
    -- held to the end: it goes by itself (the server counts the same)
    if downAt and pressedAt and data and data.foot and now - pressedAt >= (data.foot.longest or 1300) then
        onSpaceUp()
    end
    if downBar then
        local left = 1 - (now - downSince) / downFor
        if left <= 0 or not alive(downBar) then
            kill(downBar)
            downBar = nil
        else
            downBar.fill:setWidth(math.floor(left * 72))
        end
    end
    if not ball then
        return
    end
    local tile = tileSize()
    local unit = tile / 32
    if ball.mode == 'held' then
        local creature = g_map.getCreatureById(ball.id)
        if not creature or not creature:getPosition() then
            dropBall()
            return
        end
        if not hang(creature, 'c' .. ball.id) then
            return
        end
        local dir = creature:getDirection()
        dir = dir > West and (dir == NorthWest and North or (dir == NorthEast and East or (dir == SouthEast and East or West))) or dir
        local feet, run = FEET[dir] or FEET[South], RUN[dir] or RUN[South]
        heading = math.atan2(run[2], run[1])
        local touch
        if creature:isWalking() then
            -- each step a touch: it runs ahead and he catches up
            touch = math.abs(math.sin(now / 105)) * 6
            spin = spin + passed / 330
        else
            -- never quite still: under the sole, back and forth
            touch = math.sin(now / 260) * 1.6
            spin = spin + math.cos(now / 260) * passed / 2600
        end
        -- kicked and the server has not answered yet: it is on its way already
        if ball.kicked then
            local gone = now - ball.kicked
            if gone < 450 then
                touch = 6 + 10 * math.min(1, gone / 70)
                spin = spin + passed / 120
            else
                ball.kicked = nil
            end
        end
        local x, y = (feet[1] + run[1] * touch) * unit, (feet[2] + run[2] * touch * 0.8) * unit
        -- it has just come: it slides to his foot from where it was
        local from = ball.glide
        if from then
            local part = (now - ball.since) / 120
            if part >= 1 then
                ball.glide = nil
            else
                local at = creature:getPosition()
                x = x * part + (from[1] - at.x + 0.5) * tile * (1 - part)
                y = y * part + (from[2] - at.y + 0.62) * tile * (1 - part)
            end
        end
        drawBall(x, y, 0)
        return
    end
    -- on the ground or in the air: from the tile it started at
    local x, y, up = ball.x, ball.y, 0
    if ball.mode == 'path' then
        local t = (now - ball.since) / TICK
        local gone = (1 - ball.keep ^ t) / (1 - ball.keep)
        local part = 1 - ball.keep ^ t -- of its whole way
        local nx, ny = ball.x + ball.vx * gone, ball.y + ball.vy * gone
        local moved = math.sqrt((nx - (ball.px or ball.x)) ^ 2 + (ny - (ball.py or ball.y)) ^ 2)
        spin = spin + moved * 0.55
        ball.px, ball.py = nx, ny
        x, y = nx, ny
        heading = math.atan2(ball.vy, ball.vx)
        -- it rises and comes down, then bounces twice, lower each time
        if part < 0.6 then
            up = ball.up * math.sin(math.pi * part / 0.6)
        elseif part < 0.8 then
            up = ball.up * 0.32 * math.sin(math.pi * (part - 0.6) / 0.2)
        elseif part < 0.9 then
            up = ball.up * 0.12 * math.sin(math.pi * (part - 0.8) / 0.1)
        end
    elseif ball.mode == 'net' then
        -- past the line: the net takes it, it drops and is gone
        local gone = now - ball.since
        if gone > 1200 then
            ball = nil
            dropBall()
            return
        end
        local part = math.min(1, gone / 160)
        x = ball.x + ball.vx * (1 - (1 - part) ^ 2)
        y = ball.y + ball.vy * (1 - (1 - part) ^ 2)
        up = ball.up * (1 - math.min(1, gone / 260) ^ 2)
        spin = spin + passed / 330 * (1 - part)
        ball.px, ball.py = x, y
    else
        spin = spin + math.cos(now / 420) * passed / 4000
        x = x + math.sin(now / 420) * 0.02
    end
    local pos = ball.from
    if not pos then
        -- a tile this client has: the one under it, else his own
        pos = { x = math.floor(ball.x + 0.5), y = math.floor(ball.y + 0.5), z = 7 }
        if not g_map.getTile(pos) then
            local player = g_game.getLocalPlayer()
            pos = player and player:getPosition()
        end
        ball.from = pos
    end
    local ground = pos and g_map.getTile(pos)
    if not ground or not hang(ground, pos.x .. ':' .. pos.y .. ':' .. (ball.serial or 0)) then
        ball.from = nil
        return
    end
    drawBall((x - pos.x + 0.5) * tile, (y - pos.y + 0.62) * tile, up)
end

local function startFrames()
    if not frameEvent then
        lastFrame = nil
        frameEvent = cycleEvent(frame, 16)
    end
end

local serial = 0
local function setBall(new)
    serial = serial + 1
    if new and new.mode == 'held' and ball and ball.mode ~= 'held' and ball.mode ~= 'net' then
        new.glide, new.since = { ball.px or ball.x, ball.py or ball.y }, g_clock.millis()
    end
    if new then
        new.serial = serial
        trail = {}
    end
    ball = new
    if not new then
        dropBall()
    end
    startFrames()
end

local function mine()
    local player = g_game.getLocalPlayer()
    return ball ~= nil and ball.mode == 'held' and player ~= nil and ball.id == player:getId()
end

-- ------------------------------------------------------------ Space

local function endCharge()
    kill(charge)
    charge, pressedAt = nil, nil
end

-- the bar over his head, from now on
local function startCharge()
    if not pressedAt and mine() then
        pressedAt = g_clock.millis()
        local player = g_game.getLocalPlayer()
        charge = g_ui.createWidget('FootCharge')
        charge:setVisible(false)
        modules.game_interface.moveOnMap(charge, -38, -34)
        player:attachWidget(charge)
        if not charge:getParent() then
            charge:destroy()
            charge = nil
        elseif data.foot.perfect then
            charge.sweet:setMarginLeft(math.floor(data.foot.perfect * 74))
            charge.sweet:setWidth(math.floor((data.foot.wide - data.foot.perfect) * 74))
        end
        startFrames()
    end
end

local function onSpaceDown()
    if downAt or not data or not data.foot then
        return
    end
    -- (kicked a moment ago: the ball at his feet has gone already)
    if mine() and ball.kicked then
        return
    end
    downAt, carried = g_clock.millis(), nil
    send('ball')
    startCharge()
end

-- (always told: the server may have seen the ball at his feet when this
-- client did not yet)
onSpaceUp = function()
    if downAt then
        local held = g_clock.millis() - (pressedAt or downAt)
        local foot = data and data.foot
        -- heard and seen at once, not when the server answers (":1": heard).
        -- Not the short press of a slide that won the ball, which kicks
        -- nothing, nor the sound of one that goes by itself: the server's
        local long = foot and held >= foot.tap
        local kicks = pressedAt and foot and mine() and (long or not carried and (marked or foot.pens))
        local heard = kicks and held < (foot.longest or 1300)
        send('ball:' .. held .. (heard and foot.longest and ':1' or ''))  -- (`longest`: a server that knows ":1")
        downAt = nil
        if heard then
            MythosSound.play((long or foot.pens) and 'shot' or 'pass', 0.9)
        end
        if kicks then
            ball.kicked = g_clock.millis()
        end
    end
    endCharge()
end

-- down for so long: he sees when he can run and press again
local function lieDown(ms)
    endCharge()
    kill(downBar)
    downBar = nil
    local player = g_game.getLocalPlayer()
    if not player or not ms or ms < 100 then
        return
    end
    downBar = g_ui.createWidget('FootCharge')
    downBar.sweet:setVisible(false)
    downBar.fill:setBackgroundColor('#c0c0c0')
    modules.game_interface.moveOnMap(downBar, -38, -34)
    player:attachWidget(downBar)
    if not downBar:getParent() then
        kill(downBar)
        downBar = nil
        return
    end
    downSince, downFor = g_clock.millis(), ms
    startFrames()
end

-- a slide with no breath left: the three bars blink, the key is not dead
local function noBreath()
    local me = boxes.me
    if not alive(me) then
        return
    end
    MythosSound.play('drop', 0.5)
    for index = 1, 3 do
        me.breath:getChildById('pip' .. index):setBackgroundColor('#f75f5f')
    end
    scheduleEvent(function()
        if alive(me) and data and data.foot then
            for index = 1, 3 do
                me.breath:getChildById('pip' .. index):setBackgroundColor(index <= (data.foot.stamina or 0) and '#60f860' or '#303030')
            end
        end
    end, 300)
end

-- ------------------------------------------------------------ the choice

local function choose(what, index)
    send(string.format('foot:%s:%d', what, index))
end

local function setLook(widget, look, size, dir)
    widget:setOutfit({ type = look })
    widget:setCreatureSize(size)
    local creature = widget:getCreature()
    if creature then
        creature:setDirection(dir or South)
    end
end

local function markCursor()
    local list = boxes.choice and boxes.choice.list
    if not list then
        return
    end
    for index, cell in ipairs(list:getChildren()) do
        cell:setOn(index == cursor)
    end
end

local function drawChoice()
    local foot = data.foot
    local panel = mapPanel()
    local box = boxes.choice
    if not alive(box) then
        box = g_ui.createWidget('FootChoice', panel)
        boxes.choice = box
        box.leave:setText(L('Sair'))
        box.leave.onClick = function()
            send(json.encode({ action = 'leave' }))
        end
        box.back:setText(L('Trocar'))
        box.back.onClick = function()
            choose('back', 0)
        end
    end
    if cursorPhase ~= foot.phase then
        cursorPhase = foot.phase
        cursor = foot.phase == 'kit' and (foot.kit or foot.last or 1) or (foot.lastPick or 1)
    end
    box:setMarginBottom(8)
    box.back:setVisible(foot.phase ~= 'kit')
    local list = box.list
    -- (drawn again only when what it shows changes: votes come in)
    if box.phase ~= foot.phase or box.kit ~= foot.kit then
        list:destroyChildren()
        box.phase, box.kit = foot.phase, foot.kit
        local count = foot.phase == 'kit' and #foot.kits or (foot.phase == 'legend' and #foot.legends or 0)
        for index = 1, count do
            local cell = g_ui.createWidget(foot.phase == 'kit' and 'FootKit' or 'FootLegend', list)
            local columns = foot.phase == 'kit' and COLUMNS or 3
            local step = cell:getWidth() + 6
            cell:addAnchor(AnchorTop, 'parent', AnchorTop)
            cell:addAnchor(AnchorLeft, 'parent', AnchorLeft)
            cell:setMarginLeft((index - 1) % columns * step)
            cell:setMarginTop(math.floor((index - 1) / columns) * (cell:getHeight() + 6))
            if foot.phase == 'kit' then
                local kit = foot.kits[index]
                setLook(cell.look, kit.l, 92)
                cell.name:setText(kit.n)
            else
                local legend = foot.legends[index]
                setLook(cell.look, legend.l, 124)
                cell.name:setText(legend.n)
                cell.name:setColor('#ffffff')
                cell.about:setText(legend.a or '')
                for line, stat in ipairs(STATS) do
                    local row = g_ui.createWidget('FootStat', cell)
                    row:addAnchor(AnchorTop, 'parent', AnchorTop)
                    row:addAnchor(AnchorRight, 'parent', AnchorRight)
                    row:setMarginTop(6 + (line - 1) * 24)
                    row:setMarginRight(6)
                    local value = legend[stat[1]] or 60
                    row.what:setText(L(stat[2]))
                    row.value:setText(value)
                    row.fill:setWidth(math.floor(88 * math.max(0.05, (value - 55) / 45)))
                    row.fill:setBackgroundColor(value >= 90 and '#60f860' or (value >= 80 and '#ffd93b' or '#f7a55f'))
                end
            end
            cell.onClick = function()
                cursor = index
                choose(foot.phase == 'kit' and 'kit' or 'legend', index)
            end
            cell.onHoverChange = function(_, hovered)
                if hovered then
                    cursor = index
                    markCursor()
                end
            end
        end
        markCursor()
    end
    if foot.phase == 'kit' then
        for index, cell in ipairs(list:getChildren()) do
            local votes = foot.kits[index].v
            cell.votes:setText(votes and ('+' .. votes) or '')
        end
        box.title:setText(L('Vote na camisa: as duas mais votadas entram em campo'))
        box.hint:setText(L('Setas escolhem, para cima vota'))
        box:setSize({ width = COLUMNS * 98 - 6 + 16, height = 16 + 20 + 2 * 80 + 22 })
    elseif foot.phase == 'legend' then
        box.title:setText(L('Quem você vai ser no %s?', foot.kits[foot.kit].n))
        box.hint:setText(L('Setas escolhem, para cima confirma'))
        box:setSize({ width = 3 * 190 - 6 + 16, height = 16 + 20 + 118 + 28 })
    else
        local legend = foot.legends[foot.pick]
        box.title:setText(L('Pronto: %s, %s', legend.n, foot.kits[foot.kit].n))
        box.hint:setText(L('Aqueça com a bola! Espaço passa, dribla e chuta (segure)'))
        box:setSize({ width = 470, height = 58 })
    end
    list:setHeight(math.max(0, box:getHeight() - 58))
end

-- ------------------------------------------------------------ the match

local function drawRadar(text)
    local foot = data and data.foot
    if not foot or foot.phase ~= 'play' then
        return
    end
    local radar = boxes.radar
    -- (a small window has a smaller one)
    local cell = mapPanel():getHeight() < 400 and 4 or 6
    if not alive(radar) then
        radar = g_ui.createWidget('FootRadar', mapPanel())
        radar:setMarginRight(8)
        boxes.radar = radar
        dots = {}
    end
    radar:setSize({ width = foot.w * cell, height = foot.h * cell })
    -- (over the box of his breath where both do not fit side by side)
    local narrow = mapPanel():getWidth() < 340 + 2 * (foot.w * cell + 16)
    radar:setMarginBottom(narrow and 56 or 8)
    local count = 0
    local function dot(x, y, color, size)
        count = count + 1
        local widget = dots[count]
        if not alive(widget) then
            widget = g_ui.createWidget('FootDot', radar)
            widget:addAnchor(AnchorTop, 'parent', AnchorTop)
            widget:addAnchor(AnchorLeft, 'parent', AnchorLeft)
            dots[count] = widget
        end
        widget:setSize({ width = size, height = size })
        widget:setBackgroundColor(color)
        widget:setMarginLeft(math.floor((x + 0.5) * cell - size / 2))
        widget:setMarginTop(math.floor((y + 0.5) * cell - size / 2))
    end
    local player = g_game.getLocalPlayer()
    local me = player and player:getPosition()
    local held
    for x, y, team in text:gmatch('(%d+),(%d+),(%d)') do
        x, y = tonumber(x), tonumber(y)
        local score = data.score or {}
        dot(x, y, team == '1' and score.ca or score.cb or '#ffffff', 6)
    end
    if me then
        dot(me.x - foot.x, me.y - foot.y, '#60f860', 8)
    end
    if ball then
        local x, y = ball.px or ball.x, ball.py or ball.y
        if ball.mode == 'held' then
            local creature = g_map.getCreatureById(ball.id)
            held = creature and creature:getPosition()
            x, y = held and held.x, held and held.y
        end
        if x then
            dot(x - foot.x, y - foot.y, '#ffffff', 6)
        end
    end
    for index = count + 1, #dots do
        kill(dots[index])
        dots[index] = nil
    end
end

local function drawMatch()
    local foot, score = data.foot, data.score or {}
    local panel = mapPanel()
    local box = boxes.score
    if not alive(box) then
        box = g_ui.createWidget('FootScore', panel)
        boxes.score = box
        box.leave:setText(L('Sair'))
        box.leave.onClick = Football.askLeave
    end
    box.goals:setText(string.format('%d  x  %d', score.sa or 0, score.sb or 0))
    box.teamA:setText(score.a or '')
    box.teamA:setColor(score.ca or '#ffffff')
    box.teamB:setText(score.b or '')
    box.teamB:setColor(score.cb or '#ffffff')
    box.leave:setVisible(data.phase ~= 'over')
    local line = data.lines and data.lines[1]
    if line and not alive(boxes.line) then
        boxes.line = g_ui.createWidget('FootLine', panel)
    end
    if alive(boxes.line) then
        boxes.line:setVisible(line ~= nil and not alive(boxes.goal))
        boxes.line:setText(line and (data.lines[2] and line .. '  ' .. data.lines[2] or line) or '')
    end
    local me = boxes.me
    if not alive(me) then
        me = g_ui.createWidget('FootMe', panel)
        boxes.me = me
        for index = 1, 3 do
            local pip = g_ui.createWidget('FootBreath', me.breath)
            pip:setId('pip' .. index)
            pip:addAnchor(AnchorLeft, 'parent', AnchorLeft)
            pip:addAnchor(AnchorTop, 'parent', AnchorTop)
            pip:setMarginLeft((index - 1) * 24)
        end
        me.hint:setText(L('Espaço: toca para o marcado ou dribla. Segure: chuta. Sem a bola: carrinho'))
        me:setWidth(math.max(330, me.hint:getTextSize().width + 18))
    end
    -- (penalties have their own line, on top, and nobody runs)
    me:setVisible(not foot.pens)
    if alive(boxes.radar) then
        boxes.radar:setVisible(not foot.pens)
    end
    me:setMarginBottom(8)
    me.name:setText((foot.name or '') .. (foot.fire and L('  (chuteira de fogo!)') or ''))
    for index = 1, 3 do
        me.breath:getChildById('pip' .. index):setBackgroundColor(index <= (foot.stamina or 0) and '#60f860' or '#303030')
    end
end

local function shout(text, color, stay)
    local panel = mapPanel()
    if not panel then
        return
    end
    kill(boxes.shout)
    local label = g_ui.createWidget('FootShout', panel)
    boxes.shout = label
    label:setText(text)
    if color then
        label:setColor(color)
    end
    scheduleEvent(function()
        if boxes.shout == label then
            kill(label)
            boxes.shout = nil
        end
    end, stay or 1100)
end

local function goalBanner(tint, who)
    local panel = mapPanel()
    if not panel or not data then
        return
    end
    shout(who, tint, 2300)
    boxes.shout:setMarginTop(122)
    boxes.shout:setBackgroundColor('#000000a0')
    if alive(boxes.line) then
        boxes.line:setVisible(false)
    end
    kill(boxes.goal)
    local picture_ = g_ui.createWidget('FootGoal', panel)
    boxes.goal = picture_
    local start = g_clock.millis()
    local event
    event = cycleEvent(function()
        local at = g_clock.millis() - start
        if not alive(picture_) or at > 2300 then
            removeEvent(event)
            kill(picture_)
            if boxes.goal == picture_ then
                boxes.goal = nil
            end
            if alive(boxes.line) and boxes.line:getText() ~= '' then
                boxes.line:setVisible(true)
            end
            return
        end
        local scale = at < 160 and 0.3 + 0.95 * at / 160 or (at < 260 and 1.25 - 0.25 * (at - 160) / 100 or 1 + 0.04 * math.sin(at / 60))
        picture_:setSize({ width = math.floor(292 * scale), height = math.floor(80 * scale) })
    end, 16)
end

-- ------------------------------------------------------------ in and out

local function clockTick()
    local left = math.max(0, math.ceil((deadline - g_clock.millis()) / 1000))
    local text = string.format('%d:%02d', math.floor(left / 60), left % 60)
    if alive(boxes.choice) then
        boxes.choice.clock:setText(L('Começa em ') .. text)
    end
    if alive(boxes.score) then
        boxes.score.clock:setText(deadline > 0 and text or '')
        boxes.score.clock:setColor(left <= 10 and '#f7a55f' or '#ffffff')
    end
end

local clockEvent

function Football.active()
    return data ~= nil
end

function Football.show(new)
    data = new
    deadline = (tonumber(new.seconds) or 0) > 0 and g_clock.millis() + new.seconds * 1000 or 0
    if new.foot.phase == 'play' then
        kill(boxes.choice)
        boxes.choice, cursorPhase = nil, nil
        drawMatch()
    else
        drawChoice()
    end
    clearMap(true)
    if not clockEvent then
        clockEvent = cycleEvent(clockTick, 250)
    end
    clockTick()
    startFrames()
    holdSpace('football', onSpaceDown, onSpaceUp)
end

function Football.close()
    if not data and not ball then
        return
    end
    data, downAt, marked = nil, nil, nil
    endCharge()
    kill(downBar)
    downBar = nil
    dropMark()
    dropAim()
    setBall(nil)
    if frameEvent then
        removeEvent(frameEvent)
        frameEvent = nil
    end
    if clockEvent then
        removeEvent(clockEvent)
        clockEvent = nil
    end
    for name, box in pairs(boxes) do
        kill(box)
        boxes[name] = nil
    end
    cursorPhase = nil
    clearMap(false)
    holdSpace('football', nil)
end

-- the ball is out of play: in the goal's mouth the net takes it
local function ballGone(scored)
    local foot = data and data.foot
    if not scored and ball and ball.mode == 'net' then
        return -- (it goes by itself)
    end
    if scored and ball and ball.mode == 'path' and foot and foot.goal and ball.px then
        local row = ball.py - foot.y
        local right = ball.vx > 0
        local line = foot.x + (right and foot.w - 1 or 0)
        if row > foot.goal[2] - 1 and row < foot.goal[3] + 1 and math.abs(ball.px - line) < 2.5 then
            local depth = line + (right and 1.3 or -1.3)
            local low, high = foot.y + foot.goal[2] - 0.2, foot.y + foot.goal[3] + 0.2
            local y = math.max(low, math.min(high, ball.py))
            setBall({ mode = 'net', x = ball.px, y = y, vx = depth - ball.px, vy = 0, up = 0.35, from = ball.from, since = g_clock.millis() })
            return
        end
    end
    setBall(nil)
end

---A line of the server's that begins with "~" (20_football.lua, say()).
function Football.line(text)
    local kind, rest = text:sub(1, 1), text:sub(2)
    if kind == 'h' then
        setBall({ mode = 'held', id = tonumber(rest) })
        if pressedAt and not mine() then
            endCharge()
        elseif downAt then
            -- (Space was down before the ball came: it loads from here)
            startCharge()
            carried = true
        end
    elseif kind == 's' then
        local x, y = rest:match('^([%d%.%-]+),([%d%.%-]+)$')
        if x then
            setBall({ mode = 'rest', x = tonumber(x), y = tonumber(y) })
        end
    elseif kind == 'f' then
        local n = {}
        for value in rest:gmatch('[%d%.%-]+') do
            n[#n + 1] = tonumber(value)
        end
        if #n == 7 then
            -- (it left his foot as he let go: the flight is that much ahead)
            local now = g_clock.millis()
            local gone = mine() and ball.kicked and math.min(100, now - ball.kicked) or 0
            setBall({ mode = 'path', x = n[1], y = n[2], vx = n[3], vy = n[4], keep = n[5], up = n[6], fire = n[7] == 1, since = now - gone })
        end
    elseif kind == 'n' then
        ballGone(rest == '1')
    elseif kind == 'k' then
        lieDown(tonumber(rest))
    elseif kind == 'e' then
        noBreath()
    elseif kind == 'g' then
        local tint, who = rest:match('^%d,(#%x+),(.*)$')
        -- (after the net: first the ball goes in, then the word)
        scheduleEvent(function()
            goalBanner(tint, who or '')
        end, 350)
    elseif kind == 't' then
        shout(rest)
    elseif kind == 'r' then
        drawRadar(rest)
    elseif kind == 'm' then
        marked = tonumber(rest)
        marked = marked ~= 0 and marked or nil
    end
end

---An arrow (game_walk): the choice takes it; true when it did.
function Football.walkKey(dir)
    local foot = data and data.foot
    if not foot or (foot.phase ~= 'kit' and foot.phase ~= 'legend') then
        return false
    end
    local now = g_clock.millis()
    local held = now - (lastWalk[dir] or 0) < 260
    lastWalk[dir] = now
    if held then
        return true
    end
    local count = foot.phase == 'kit' and #foot.kits or #foot.legends
    if dir == West or dir == East then
        cursor = (cursor - 1 + (dir == East and 1 or -1)) % count + 1
        markCursor()
    elseif dir == South and foot.phase == 'kit' then
        cursor = (cursor - 1 + COLUMNS) % count + 1
        markCursor()
    elseif dir == South then
        choose('back', 0)
    elseif dir == North then
        choose(foot.phase, cursor)
    end
    return true
end
