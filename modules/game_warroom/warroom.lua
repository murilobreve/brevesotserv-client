-- War Room: a town where everyone fights as the same character (the server's
-- scripts/war_room and scripts/lib/war_room.lua). The window shows the round
-- of the hour, what the War Room is, the vocations and the ranking, and takes
-- the player to the account's war character and back: the server answers
-- "switch" with the character's name and the client logs into it
-- (CharacterList.loginAs).
local OPCODE = 145
local REFRESH_SECONDS = 5 -- the open window asks for the ranking again

local window
local panelButton
local toolbarButton
local state -- the server's last "state"
local receivedAt = 0 -- os.time() when it came: the clock counts from there
local picked -- the vocation picked for going in (the player's own character)
local tickEvent
local messageEvent
local ticks = 0
-- the character the client is changing to (handlers.switch) and whether it
-- is a war character: kept across the login, so the Heal Bot is off from the
-- war character's first moment, before the server's state comes
local switchingTo
-- the box over the map of a war character: the round's clock and the way out
-- (the owner, 2026-12-27: with the window closed nobody found how to leave)
local hud
local hudEvent
local leaving = false -- asked to leave in a fight: the server takes him out when it ends
local HUD_WIDTH = 300
local HUD_ASK_SECONDS = 10 -- the round's clock at zero: how often it asks for the next

-- the fonts draw one glyph per byte (Latin-1); this file and the server's JSON are UTF-8
local function latin1(text)
    return (tostring(text):gsub('[\194\195][\128-\191]', function(pair)
        local a, b = pair:byte(1, 2)
        return string.char((a - 194) * 64 + b)
    end))
end

local function tr(text, ...)
    text = latin1(text)
    if select('#', ...) > 0 then
        return string.format(text, ...)
    end
    return text
end

local function formatNumber(value)
    local text = tostring(math.floor(tonumber(value) or 0))
    while true do
        local replaced, count = text:gsub('^(-?%d+)(%d%d%d)', '%1.%2')
        text = replaced
        if count == 0 then
            return text
        end
    end
end

-- 150000 -> "150k"
local function shortGold(value)
    value = tonumber(value) or 0
    if value >= 1000 and value % 1000 == 0 then
        return (value / 1000) .. 'k'
    end
    return formatNumber(value)
end

local function clock(seconds)
    seconds = math.max(0, math.floor(seconds))
    -- (the round is in the War Room's hours of the events' turn: up to hours away)
    if seconds >= 3600 then
        return string.format('%d:%02d:%02d', math.floor(seconds / 3600), math.floor(seconds / 60) % 60, seconds % 60)
    end
    return string.format('%02d:%02d', math.floor(seconds / 60), seconds % 60)
end

local function send(data)
    local protocol = g_game.getProtocolGame()
    if protocol then
        -- this build turns the Heal Bot off on a war character: the server
        -- lets in no client that does not say so (scripts/war_room)
        data.nb = 1
        protocol:sendExtendedJSONOpcode(OPCODE, data)
    end
end

local function showMessage(text, ok)
    if not window then
        return
    end
    if messageEvent then
        removeEvent(messageEvent)
    end
    window.message:setText(latin1(text or ''))
    window.message:setColor(ok and '#60f860' or '#f75f5f')
    messageEvent = scheduleEvent(function()
        messageEvent = nil
        if window then
            window.message:setText('')
        end
    end, 6000)
end

local function vocationName(key)
    for _, entry in ipairs(state and state.vocations or {}) do
        if entry[1] == key then
            return entry[2]
        end
    end
    return key or ''
end

-- seconds left of the round, or to the next one, counted down here
local function roundLeft()
    local round = state and state.round
    if not round then
        return 0
    end
    return math.max(0, (round.left or 0) - (os.time() - receivedAt))
end

local function renderRound()
    if not window or not state then
        return
    end
    local round = state.round or {}
    local box = window.round
    local inside = tonumber(state.inside) or 0
    local people = inside == 1 and tr('1 na arena') or tr('%d na arena', inside)
    if round.running then
        box.title:setText(tr('Rodada valendo prêmio'))
        box.title:setColor('#e8c77a')
        box.text:setText(people)
        box.clock:setText(tr('termina em %s', clock(roundLeft())))
        box.clock:setColor('#e8c77a')
    else
        box.title:setText(tr('Treino livre'))
        box.title:setColor('#dfdfdf')
        -- (short: the clock on the right shows hours, and the longer line ran under it)
        box.text:setText(people)
        box.clock:setText(tr('rodada em %s', clock(roundLeft())))
        box.clock:setColor('#dfdfdf')
    end
    -- (the bar's row is the Eventos window's: game_minigame/events.lua sets its badge)
end

local function fact(name, text, color, tip)
    local widget = g_ui.createWidget('WarFact', window.about.facts)
    widget.name:setText(tr(name))
    widget.text:setText(text)
    if color then
        widget.text:setColor(color)
    end
    if tip then
        widget:setTooltip(tip)
        widget:setPhantom(false)
    end
end

local function render()
    if not window then
        return
    end
    if not state then
        -- nothing from the server yet: say so, an empty window looked broken
        window.round.title:setText(tr('Carregando a War Room...'))
        window.close:setText(tr('Fechar'))
        window.go:setText('')
        window.go:setEnabled(false)
        return
    end
    renderRound()
    local war = state.war
    local rewards = state.rewards or {}
    local top = rewards.top or {}
    window.about:setText(tr('Todos iguais'))
    window.about.facts:destroyChildren()
    -- the vocation: picked before going in; changed at the temple once inside
    local current = war and state.vocation or picked or state.vocation or (state.vocations and state.vocations[1] and state.vocations[1][1])
    picked = current
    local chosen
    for _, entry in ipairs(state.vocations or {}) do
        if entry[1] == current then
            chosen = entry
        end
    end
    fact(tr('Level %d', state.level or 0), chosen and tr('%s vida · %s mana', formatNumber(chosen[3]), formatNumber(chosen[4])) or '')
    -- PvP Enforced: a kill gives levels, a death takes half of them
    local perKill = state.enforced and state.enforced.perKill or 10
    local mine = tonumber(state.myLevel) or 0
    fact('Kill', mine > (state.level or 0) and tr('+%d levels · você: %d', perKill, mine) or tr('+%d levels', perKill), '#60f860', tr('Mais vida, mana e pontos do Opus'))
    fact('Morte', tr('-50% dos levels ganhos'), nil, tr('Você não perde itens'))
    -- everyone plays by hand in there (the owner, 2026-11-30); the server
    -- sends bot = 1 only if it lets the bot run
    if state.bot ~= 1 then
        fact('Bot', tr('desligado'), '#f75f5f', tr('Todos jogam na mão'))
    end
    fact('Prêmio', tr('%s / %s / %s gold', shortGold(top[1]), shortGold(top[2]), shortGold(top[3])), '#c0c0c0', tr('1°, 2° e 3° lugar da rodada, e %s por kill', shortGold(rewards.perKill)))
    fact('Rodada', tr('%d min · %d+ jogadores', (state.round or {}).minutes or 15, rewards.minPlayers or 0), nil, tr('Paga com %d jogadores ou mais', rewards.minPlayers or 0))

    -- (out of the square it is barred until death: the server's `barred`)
    local where = state.barred and tr('depois de morrer') or tr('troque na zona segura')
    window.about.pickTitle:setText(war and tr('Vocação (%s)', where) or tr('Entrar como'))
    local box = window.about.vocations
    box:destroyChildren()
    for _, entry in ipairs(state.vocations or {}) do
        local key = entry[1]
        local tab = g_ui.createWidget('WarVocation', box)
        tab:setText(entry[2])
        tab:setChecked(key == current)
        -- (five names in 270 px: each as wide as its word)
        tab:setWidth(tab:getTextSize().width + 14)
        tab.onClick = function()
            if war then
                if key ~= state.vocation then
                    send({ action = 'vocation', vocation = key })
                end
            else
                picked = key
                addEvent(render)
            end
        end
    end
    -- alone or in a team: picked in the square, once inside
    local TEAM_COLORS = { red = '#ff7b7b', blue = '#7ba7ff' }
    window.about.modeTitle:setText(war and tr('Lutar (%s)', state.barred and tr('depois de morrer') or tr('troque na zona segura')) or tr('Lutar (você escolhe lá dentro)'))
    local modes = window.about.modes
    modes:destroyChildren()
    for _, mode in ipairs({ { 'solo', 'Sozinho' }, { 'team', 'Em time' } }) do
        local tab = g_ui.createWidget('WarVocation', modes)
        tab:setText(tr(mode[2]))
        tab:setWidth(tab:getTextSize().width + 14)
        tab:setChecked(war and ((mode[1] == 'team') == (state.team ~= nil)) or false)
        tab:setEnabled(war and true or false)
        tab.onClick = function()
            if war and ((mode[1] == 'team') ~= (state.team ~= nil)) then
                send({ action = 'mode', mode = mode[1] })
            end
        end
    end
    -- who is in each team now; the player's own team in its colour
    local parts, own = {}, nil
    for _, team in ipairs(state.teams or {}) do
        parts[#parts + 1] = string.format('%s %d', team[2], team[3] or 0)
        if team[1] == state.team then
            own = team
        end
    end
    -- (the tab says "Em time"; the colour says which: the full sentence was cut at the panel's edge)
    window.about.teams:setText(latin1(table.concat(parts, ' x ')))
    window.about.teams:setColor(own and TEAM_COLORS[own[1]] or '#c0c0c0')
    window.about.teams:setTooltip(tr('Quem é do seu time não leva o seu dano. O time com mais kills na rodada dá %s gold a cada membro que matou.', shortGold(rewards.teamBonus)))

    -- its kit, the same for everyone of that vocation
    local kit = window.about.kit
    kit:destroyChildren()
    local function piece(id, name, count)
        id = tonumber(id) or 0
        local cell = g_ui.createWidget('WarKitItem', kit)
        cell.item:setItemId(id)
        local title = tostring(name or ''):gsub('^%l', string.upper)
        local extra
        if count and count > 1 then
            cell.item:setItemCount(math.min(100, count))
            extra = tr('%d no kit', count)
        end
        -- the item's stats under the mouse (the Wiki's tooltip), as in a boss's loot
        local wiki = modules.game_wiki
        if wiki and wiki.WikiItems and wiki.WikiItems.hover then
            wiki.WikiItems.hover(cell, id, title, extra)
        else
            cell:setTooltip(extra and (title .. '\n' .. extra) or title)
        end
    end
    for _, entry in ipairs(chosen and chosen[5] or {}) do
        piece(entry[1], entry[2])
    end
    for _, entry in ipairs(chosen and chosen[6] or {}) do
        piece(entry[1], entry[3], entry[2])
    end
    window.about.refill:setText(tr('Repor kit e vida'))
    window.about.refill:setVisible(war and true or false)
    window.about.refill:setEnabled(state.safe and true or false)
    window.about.refill:setTooltip(state.safe and '' or (state.barred and tr('Você saiu da pracinha: só depois de morrer') or tr('Só na zona segura, fora de combate')))
    window.about.ascend:setText(tr('Opus'))
    window.about.ascend:setVisible(war and true or false)
    window.about.ascend:setTooltip(tr('As magias miradas e os pontos do seu personagem de guerra. O reset é grátis aqui.'))

    -- the ranking: this round's or the practice's; with none, the last round's
    local board = window.board
    local rows, last = state.ranking or {}, false
    if #rows == 0 and state.last and state.last.rows and #state.last.rows > 0 and not (state.round and state.round.running) then
        rows, last = state.last.rows, true
    end
    board:setText(last and tr('Última rodada') or (state.round and state.round.running) and tr('Placar da rodada') or tr('Placar do treino'))
    board.header:setText(tr('Jogador'))
    board.header.kills:setText(tr('Kills'))
    board.header.deaths:setText(tr('Mortes'))
    board.header.gold:setText(last and 'Gold' or '')
    board.header.gold:setWidth(last and 62 or 0)
    board.list:destroyChildren()
    for index, row in ipairs(rows) do
        local widget = g_ui.createWidget(index % 2 == 0 and 'WarRow' or 'WarRow', board.list)
        widget:setBackgroundColor(index % 2 == 0 and '#ffffff0a' or '#00000000')
        widget.place:setText(index)
        -- the wanted one: the best streak, worth double levels to who kills it
        local isWanted = not last and state.wanted ~= nil and row[1] == state.wanted
        widget.name:setText(isWanted and tr('%s (Procurado)', row[1] or '') or (row[1] or ''))
        widget.name:setTooltip(isWanted and tr('Quem matar o Procurado leva levels em dobro.') or '')
        -- its team's colour (the last round's rows have the team after the gold)
        widget.name:setColor(TEAM_COLORS[row[6] or ''] or '#dfdfdf')
        -- (with the gold's column the vocation gives its room to the name);
        -- the level its kills took it to, when over the War Room's
        local level = not last and tonumber(row[5]) or 0
        widget.vocation:setText(last and '' or (level > (state.level or 0) and string.format('%s %d', vocationName(row[2]), level) or vocationName(row[2])))
        widget.vocation:setWidth(last and 0 or (level > (state.level or 0) and 86 or 62))
        widget.kills:setText(row[3] or 0)
        widget.deaths:setText(row[4] or 0)
        widget.gold:setWidth(last and 62 or 0)
        widget.gold:setText(last and (row[5] or 0) > 0 and formatNumber(row[5]) or '')
    end
    board.empty:setVisible(#rows == 0)
    board.empty:setText(tr('Ninguém lutou ainda.'))
    if last and not state.last.paid then
        board.own:setText(tr('Sem prêmio: a rodada teve %d jogador(es).', state.last.players or 0))
    elseif state.me then
        local place = (state.me[3] or 0) > 0 and tr('%d° lugar · ', state.me[3]) or ''
        board.own:setText(tr('Você: %s%d kills, %d mortes', place, state.me[1] or 0, state.me[2] or 0))
    else
        board.own:setText('')
    end

    -- the gold of the rounds and the one button
    local pending = tonumber(state.pending) or 0
    window.prize:setText(pending > 0 and tr('Prêmio a receber: %s gold', formatNumber(pending)) or state.why and latin1(state.why) or '')
    window.prize:setColor(pending <= 0 and state.why and '#f7a55f' or '#60f860')
    window.claim:setText(tr('Receber'))
    window.claim:setVisible(pending > 0 and not war)
    window.close:setText(tr('Fechar'))
    if war then
        window.go:setText(state.main and tr('Sair: voltar para %s', state.main) or tr('Sair: voltar ao meu personagem'))
        window.go:setWidth(math.max(210, window.go:getTextSize().width + 24))
        window.go:setEnabled(true)
        window.go:setTooltip(tr('Sai da War Room e entra no seu personagem'))
    else
        window.go:setText(tr('Entrar'))
        window.go:setWidth(210)
        window.go:setEnabled(not state.why)
        window.go:setTooltip(state.why and latin1(state.why) or tr('Troca para o seu personagem de guerra. O seu personagem fica como está.'))
    end
end

local function closeHud()
    if hudEvent then
        removeEvent(hudEvent)
        hudEvent = nil
    end
    if hud then
        hud:destroy()
        hud = nil
    end
    leaving = false
end

local function hudClock()
    if not hud or not state then
        return
    end
    local left = roundLeft()
    local running = state.round and state.round.running
    hud.clock:setText(tr(running and 'termina em %s' or 'rodada em %s', clock(left)))
    hud.clock:setColor(running and '#e8c77a' or '#dfdfdf')
    if left == 0 and os.time() - receivedAt >= HUD_ASK_SECONDS and not (window and window:isVisible()) then
        send({ action = 'state' })
    end
end

-- the same place and pieces as the other events' box (game_minigame)
local function drawHud()
    if not state or not state.war then
        closeHud()
        return
    end
    local parent = modules.game_interface and modules.game_interface.getMapPanel()
    if not parent then
        return
    end
    if not hud then
        hud = g_ui.createWidget('WarHud', parent)
        hud:addAnchor(AnchorTop, 'parent', AnchorTop)
        hud:addAnchor(AnchorHorizontalCenter, 'parent', AnchorHorizontalCenter)
        hud:setMarginTop(8)
        hud.title:setText('War Room')
        hud.options:setText(tr('Vocação e time'))
        hud.options:setTooltip(tr('Abre a janela da War Room: vocação, time, kit e placar'))
        hud.options.onClick = function() show() end
        hud.leave.onClick = function()
            send({ action = leaving and 'stay' or 'leave' })
        end
        hudEvent = cycleEvent(hudClock, 1000)
    end
    if leaving then
        hud.text:setText(tr('Saindo: 1 minuto sem lutar e você volta sozinho'))
        hud.text:setColor('#f7a55f')
    else
        hud.text:setText(state.main and tr('Sair volta para %s', state.main) or tr('Sair volta para o seu personagem'))
        hud.text:setColor('#a0a0a0')
    end
    hud.leave:setText(tr(leaving and 'Ficar' or 'Sair'))
    hud.leave:setTooltip(leaving and tr('Desiste de sair') or tr('Sai da War Room (o mesmo que !sair)'))
    hud:setWidth(math.max(HUD_WIDTH, hud.text:getTextSize().width + 18))
    hudClock()
end

-- is the character in the game the account's war character? (the Mythos
-- bar asks: its other rows do nothing there; and the Heal Bot, which is off
-- there). Before the server's state, the character the client switched to.
function isWarCharacter()
    if state then
        return state.war ~= nil
    end
    return switchingTo ~= nil and switchingTo.war and switchingTo.name == g_game.getCharacterName()
end

-- the Heal Bot off on a war character, unless the server lets it run
local function lockBot()
    local healbot = modules.game_healbot
    if healbot and healbot.setWarLock then
        healbot.setWarLock(state ~= nil and state.war ~= nil and state.bot ~= 1)
    end
end

-- the one button: into the War Room, or back to the player's own character
function go()
    if not state then
        return
    end
    if state.war then
        send({ action = 'leave' })
    else
        send({ action = 'enter', vocation = picked })
    end
end

function refill()
    send({ action = 'refill' })
end

-- the Ascensão window of the war character
function ascend()
    local ascensao = modules.game_ascensao
    if ascensao and ascensao.show then
        hide()
        ascensao.show()
    end
end

function claim()
    send({ action = 'claim' })
end

local handlers = {}

function handlers.state(data)
    local first = state == nil
    state = data
    receivedAt = os.time()
    lockBot()
    drawHud()
    -- a war character has just come into the game: its window opens by
    -- itself, with the vocations and the way back
    if first and data.war and window and not window:isVisible() then
        show()
        return
    end
    render()
end

function handlers.message(data)
    showMessage(data.text, data.ok)
end

-- a war character's wait for the end of its fight to leave: on, or off
function handlers.leaving(data)
    leaving = data.on == 1
    drawHud()
end

-- the server found (or made) the character to change to
function handlers.switch(data)
    if type(data.name) ~= 'string' or data.name == '' then
        return
    end
    switchingTo = { name = data.name, war = not (state and state.war) }
    local list = modules.client_entergame and modules.client_entergame.CharacterList
    if not list or not list.loginAs or not list.loginAs(data.name) then
        local text = tr('Saia do jogo e escolha %s na lista de personagens.', data.name)
        showMessage(text, true)
        if not window or not window:isVisible() then
            modules.game_textmessage.displayGameMessage(text)
        end
        return
    end
    hide()
end

local function onOpcode(protocol, opcode, data)
    local handler = type(data) == 'table' and handlers[data.action]
    if handler then
        handler(data)
    end
end

local function tick()
    ticks = ticks + 1
    renderRound()
    if window and window:isVisible() and (ticks % REFRESH_SECONDS == 0 or roundLeft() == 0) then
        send({ action = 'state' })
    end
end

local function setOn(value)
    if panelButton then
        panelButton:setOn(value)
    end
    if toolbarButton then
        toolbarButton:setOn(value)
    end
end

function show()
    if not window then
        return
    end
    window:show()
    window:raise()
    window:focus()
    setOn(true)
    if not tickEvent then
        tickEvent = cycleEvent(tick, 1000)
    end
    render()
    send({ action = 'state' })
end

function hide()
    if not window then
        return
    end
    window:hide()
    setOn(false)
    if tickEvent then
        removeEvent(tickEvent)
        tickEvent = nil
    end
end

function toggle()
    if window and window:isVisible() then
        hide()
    else
        show()
    end
end

local function onGameStart()
    state, picked = nil, nil
    -- (no button of its own: the bar's row opens the Eventos window,
    -- game_minigame/events.lua, and its War Room row opens this one)
    -- once, quietly, for the bar's row (a round running, players in the
    -- town) and for a war character's window; each client at its own moment.
    -- On a war character once more after the state the server pushed: the
    -- server takes this request as the word that the bot is off here (nb)
    scheduleEvent(function()
        if g_game.isOnline() and (not state or state.war) then
            send({ action = 'state' })
        end
    end, g_game.spreadDelay and g_game.spreadDelay(2500, 6000) or 2500)
end

local function onGameEnd()
    hide()
    closeHud()
    state = nil
end

function init()
    window = g_ui.displayUI('warroom')
    window:hide()
    window:setText(tr('War Room'))
    ProtocolGame.registerExtendedJSONOpcode(OPCODE, onOpcode)
    connect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
    if g_game.isOnline() then
        onGameStart()
    end
end

function terminate()
    disconnect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
    ProtocolGame.unregisterExtendedJSONOpcode(OPCODE)
    for _, event in ipairs({ tickEvent, messageEvent }) do
        removeEvent(event)
    end
    tickEvent, messageEvent = nil, nil
    closeHud()
    if panelButton then
        panelButton:destroy()
        panelButton = nil
    end
    if toolbarButton then
        toolbarButton:destroy()
        toolbarButton = nil
    end
    if window then
        window:destroy()
        window = nil
    end
end
