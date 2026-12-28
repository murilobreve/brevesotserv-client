-- Team finder (server: data-otservbr-global/scripts/team_finder.lua, extended
-- opcode 148, whose header tells how it works). What is here:
--   * dress(button, kind, key, option): the button "Procurar time" of a hunt, a
--     boss or a quest, in their windows. It becomes "Entrar no time" when
--     somebody already looks for the same, and "Parar procura" on his own
--   * count(label, kind, key): "Time 1 de 4" on the row of a list
--   * the window "Times" (a tab beside Hunts and beside Bosses): every team
--   * the cards in the corner of the screen (game_brevespanel: notify): the
--     call to who could go, and the teleport that is about to leave
-- The windows' buttons and labels are kept here and painted at each change.

local OPCODE = 148

local window, panelButton
local teams = {} -- the rows of the last "list"
local byTarget = {} -- "kind:key" -> its rows
local painted = {} -- widget -> { paint, kind, key, option }
local trip -- the label of the teleport that is counting or waiting, or nil

local FIT, MISFIT, COUNT = '#60f860', '#f75f5f', '#9fc3ea'

-- the fonts draw one glyph per byte (Latin-1); this file and the server's JSON are UTF-8
local function latin1(text)
    return (tostring(text):gsub('[\194\195][\128-\191]', function(pair)
        local a, b = pair:byte(1, 2)
        return string.char((a - 194) * 64 + b)
    end))
end

local function L(pt, en, ...)
    local locales = modules.client_locales
    local locale = locales and locales.getCurrentLocale and locales.getCurrentLocale()
    local text = (locale == nil or locale.name == 'pt') and pt or en
    if select('#', ...) > 0 then
        text = string.format(text, ...)
    end
    return latin1(text)
end

local function send(data)
    local protocol = g_game.getProtocolGame()
    if protocol then
        protocol:sendExtendedJSONOpcode(OPCODE, data)
    end
end

-- server outfit array: { type, head, body, legs, feet, addons, typeEx }
local function outfitOf(raw)
    raw = raw or {}
    if (raw[1] or 0) == 0 and (raw[7] or 0) == 0 then
        return nil
    end
    return { type = raw[1] or 0, head = raw[2] or 0, body = raw[3] or 0, legs = raw[4] or 0, feet = raw[5] or 0,
        addons = raw[6] or 0, auxType = raw[7] or 0, mount = 0 }
end

-- ---------------------------------------------------------------- the teams

local function mine(team)
    local me = g_game.getLocalPlayer()
    return me ~= nil and team.leader == me:getName()
end

local function fits(team)
    local me = g_game.getLocalPlayer()
    local level = me and me:getLevel() or 0
    return level >= (team.min or 0) and ((team.max or 0) == 0 or level <= team.max)
end

local function inParty()
    local me = g_game.getLocalPlayer()
    return me ~= nil and me:isPartyMember()
end

local function find(id)
    for _, team in ipairs(teams) do
        if team.id == id then
            return team
        end
    end
end

-- the team of that place he would join, or his own
local function teamFor(kind, key)
    local open
    for _, team in ipairs(byTarget[kind .. ':' .. key] or {}) do
        if mine(team) then
            return team
        end
        open = open or fits(team) and team or nil
    end
    return open
end

local function howMany(team)
    return L('%d de %d', '%d of %d', team.n, team.need)
end

-- ---------------------------------------------------------------- what the windows show

local function paintButton(button, spec)
    local team = teamFor(spec.kind, spec.key)
    local me = g_game.getLocalPlayer()
    local text, tip, action
    local free = true
    if team and mine(team) then
        text, action = L('Parar procura', 'Stop looking'), { a = 'stop' }
        tip = howMany(team)
    elseif inParty() and not me:isPartyLeader() then
        text, free = L('Procurar time', 'Find a team'), false
        tip = L('O líder da party procura.', 'The leader of the party looks for it.')
    elseif team and not inParty() then
        text, action = L('Entrar no time', 'Join the team'), { a = 'join', id = team.id }
        tip = L('%s, level %d. %s.', '%s, level %d. %s.', team.leader, team.level, howMany(team))
    else
        text, action = L('Procurar time', 'Find a team'), { a = 'open', kind = spec.kind, key = spec.key, option = spec.option }
        tip = L('Quem pode ir recebe um aviso. Ao entrar no time, a pessoa já vai para lá.', 'Whoever can go gets a notice. Joining the team takes them there.')
    end
    button:setText(text)
    button:setTooltip(tip)
    button:setEnabled(free and spec.allowed ~= false)
    button.onClick = function()
        if action then
            send(action)
        end
    end
end

local function paintCount(label, spec)
    local rows = byTarget[spec.kind .. ':' .. spec.key]
    local team = teamFor(spec.kind, spec.key) or rows and rows[1]
    label:setText(team and L('Time %d de %d', 'Team %d of %d', team.n, team.need) or '')
    label:setColor(team and (mine(team) or fits(team)) and COUNT or '#808080')
end

local function paintAll()
    for widget, spec in pairs(painted) do
        if widget:isDestroyed() then
            painted[widget] = nil
        else
            spec.paint(widget, spec)
        end
    end
end

local kept = 0

local function keep(widget, paint, kind, key, option, allowed)
    -- (the rows of a list are made again at each search: the old ones go)
    kept = kept + 1
    if kept > 300 then
        kept = 0
        for old in pairs(painted) do
            if old:isDestroyed() then
                painted[old] = nil
            end
        end
    end
    local spec = { paint = paint, kind = kind, key = tostring(key), option = option, allowed = allowed }
    painted[widget] = spec
    paint(widget, spec)
end

-- `allowed`: false when the place is closed to his level
function dress(button, kind, key, option, allowed)
    keep(button, paintButton, kind, key, option, allowed)
end

function count(label, kind, key)
    keep(label, paintCount, kind, key)
end

-- ---------------------------------------------------------------- the window

local function renderList()
    if not window or not window:isVisible() then
        return
    end
    local list = window.panel.list
    list:destroyChildren()
    for _, team in ipairs(teams) do
        local row = g_ui.createWidget('TeamRow', list)
        local outfit = outfitOf(team.look)
        row.frame.creature:setVisible(outfit ~= nil)
        row.frame.item:setVisible(outfit == nil)
        if outfit then
            row.frame.creature:setOutfit(outfit)
        else
            row.frame.item:setItemId(tonumber(team.item) or 0)
        end
        row.name:setText(team.label)
        row.leader:setText(string.format('%s, level %d', team.leader, team.level))
        row.count:setText(howMany(team))
        local own, fit = mine(team), fits(team)
        row.range:setText((team.max or 0) > 0 and L('Level %d a %d', 'Level %d to %d', team.min, team.max)
            or (team.min or 0) > 0 and L('Level %d ou mais', 'Level %d or more', team.min) or '')
        row.range:setColor(fit and FIT or MISFIT)
        row.go:setText(own and L('Parar', 'Stop') or L('Entrar', 'Join'))
        row.go:setEnabled(own or fit and not inParty())
        if not own and inParty() then
            row.go:setTooltip(L('Saia da sua party antes.', 'Leave your party first.'))
        end
        row.go.onClick = function()
            send(own and { a = 'stop' } or { a = 'join', id = team.id })
        end
    end
    window.panel.empty:setVisible(#teams == 0)
    window.panel.empty:setText(L('Ninguém procura time agora.\nAbra o seu em Hunts, Bosses ou Quests.', 'Nobody looks for a team now.\nOpen yours in Hunts, Bosses or Quests.'))
end

function show()
    if not window or not g_game.isOnline() then
        return
    end
    local panel = modules.game_brevespanel
    if panel and panel.setHubCurrent then
        panel.setHubCurrent(window, 'teams')
    end
    window:show()
    window:raise()
    window:focus()
    renderList()
end

function hide()
    if window then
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

-- ---------------------------------------------------------------- the cards

local CARD = 'teamfinder'

local function card(...)
    local panel = modules.game_brevespanel
    if panel and panel.notify then
        panel.notify(CARD, ...)
    end
end

local function pictureOf(data)
    return outfitOf(data.look) or data.item
end

local handlers = {}

function handlers.list(data)
    teams, byTarget = data.teams or {}, {}
    for _, team in ipairs(teams) do
        local target = team.kind .. ':' .. team.key
        byTarget[target] = byTarget[target] or {}
        table.insert(byTarget[target], team)
    end
    local panel = modules.game_brevespanel
    if panel and panel.setFeatureState then
        panel.setFeatureState('teams', #teams > 0 and tostring(#teams) or nil)
    end
    paintAll()
    renderList()
end

-- somebody looks for a team, and he could go
function handlers.call(data)
    local team = data.team
    card(L('Time para %s', 'Team for %s', team.label) .. '\n' .. L('%s. Entrar leva você até lá.', '%s. Joining takes you there.', howMany(team)),
        L('Entrar', 'Join'), function() send({ a = 'join', id = team.id }) end, pictureOf(team),
        function() return find(team.id) ~= nil and not inParty() end,
        L('Agora não', 'Not now'), function() send({ a = 'quiet' }) end)
end

-- his own search began: how many were told
function handlers.searching(data)
    local team, told = data.team, tonumber(data.told) or 0
    local body = told == 0 and L('Ninguém livre agora. Quem chegar recebe o aviso.', 'Nobody free now. Whoever comes gets the notice.')
        or told == 1 and L('1 jogador avisado.', '1 player told.') or L('%d jogadores avisados.', '%d players told.', told)
    card(L('Procurando time para %s', 'Looking for a team for %s', team.label) .. '\n' .. body,
        L('Ok', 'Ok'), function() end, pictureOf(team),
        function()
            local now = find(team.id)
            return now ~= nil and now.n == team.n and trip == nil
        end,
        L('Parar', 'Stop'), function() send({ a = 'stop' }) end)
end

local function stay()
    trip = nil
    send({ a = 'stay' })
end

-- the windows a teleport is asked from close as he goes: they cover the corner
-- where the card is
local WINDOWS = { 'game_huntboard', 'game_bosses', 'game_quests', 'game_teamfinder' }

local function closeWindows()
    for _, name in ipairs(WINDOWS) do
        local module = modules[name]
        if module and module.hide then
            module.hide()
        end
    end
end

-- the team leaves in some seconds
function handlers.going(data)
    trip = data.label
    closeWindows()
    local seconds = tonumber(data.seconds) or 8
    local body = data.who and L('%s entrou. Saída em %d s.', '%s joined. Leaving in %d s.', data.who, seconds) or L('Saída em %d s, com o time.', 'Leaving in %d s, with the team.', seconds)
    card(L('Indo para %s', 'Going to %s', data.label) .. '\n' .. body, L('Ir agora', 'Go now'), function() send({ a = 'go' }) end,
        pictureOf(data), function() return trip == data.label end, L('Ficar', 'Stay'), stay, seconds)
end

-- he is out of a protected tile: it leaves when he reaches one
function handlers.waiting(data)
    trip = data.label
    card(L('Time para %s', 'Team for %s', data.label) .. '\n' .. L('Entre numa zona segura para ir.', 'Reach a protection zone to go.'), L('Ok', 'Ok'), function() end,
        pictureOf(data), function() return trip == data.label end, L('Ficar', 'Stay'), stay)
end

function handlers.stopped()
    trip = nil
end

function handlers.message(data)
    if data.went then
        closeWindows()
    end
    local messages = modules.game_textmessage
    if data.text and messages then
        if data.ok then
            messages.displayGameMessage(data.text)
        else
            messages.displayFailureMessage(data.text)
        end
    end
end

local function convert(value)
    if type(value) == 'string' then
        return latin1(value)
    elseif type(value) == 'table' then
        for k, v in pairs(value) do
            value[k] = convert(v)
        end
    end
    return value
end

local function onOpcode(protocol, opcode, data)
    local handler = type(data) == 'table' and handlers[data.action]
    if handler then
        handler(convert(data))
    end
end

-- ---------------------------------------------------------------- lifecycle

local function onGameStart()
    local panel = modules.game_brevespanel
    if panel and not panelButton then
        panelButton = panel.addFeature('teams', toggle)
        panel.attachHub(window, 'teams', hide)
    end
    -- (each client at its own moment: a login rush)
    scheduleEvent(function()
        if g_game.isOnline() then
            send({ a = 'list' })
        end
    end, g_game.spreadDelay and g_game.spreadDelay(2000, 6000) or 3000)
end

local function onGameEnd()
    hide()
    trip = nil
    handlers.list({ teams = {} })
end

local function onShieldChange()
    -- (his party changed: what the buttons do changes too)
    addEvent(function()
        paintAll()
        renderList()
    end)
end

function init()
    window = g_ui.displayUI('teamfinder')
    window:hide()
    ProtocolGame.registerExtendedJSONOpcode(OPCODE, onOpcode)
    connect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
    connect(LocalPlayer, { onShieldChange = onShieldChange, onLevelChange = onShieldChange })
    if g_game.isOnline() then
        onGameStart()
    end
end

function terminate()
    disconnect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
    disconnect(LocalPlayer, { onShieldChange = onShieldChange, onLevelChange = onShieldChange })
    ProtocolGame.unregisterExtendedJSONOpcode(OPCODE)
    if window then
        window:destroy()
        window = nil
    end
    panelButton = nil
    painted = {}
end
