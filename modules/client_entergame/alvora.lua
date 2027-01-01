-- The login screen of Alvora: the name of the world above the login card, the
-- highest levels inside it and the level race below. Display only: the site
-- tells who leads now (plugins/brevesot/top-level.php), never who crossed a
-- milestone first. No winner, claim or account state is kept here.
AlvoraLogin = {}

local MILESTONES = { 250, 500, 750, 1000, 1500 }
local CARD = 324           -- the height of the login card, always in the middle
local TOP_BAR = 32         -- the client's own bar over the top of the screen
local RACE = 108           -- what the race takes below the card
local KEEP = 60000         -- a fresh answer is not asked for again
local ASK_EVERY = 65000
local GIVE_UP = 5500

local window, root, race, board
local goals = {}
local refresh, timeout, request
local generation = 0
local top, fetched         -- the last good answer, and when it came
local silent = false       -- the site gave no good answer yet: the logo alone
local running = false

local function localized(pt, en)
    local mod = modules.client_locales
    local locale = mod and mod.getCurrentLocale and mod.getCurrentLocale()
    return locale and locale.name and locale.name:sub(1, 2) == 'en' and en or pt
end

local function site()
    local address = Services and Services.website or ''
    return address ~= '' and address:gsub('/+$', '') or nil
end

-- the fonts draw one glyph per byte (Latin-1); the site's JSON is UTF-8
local function latin1(text)
    return (text:gsub('[\194\195][\128-\191]', function(pair)
        local a, b = pair:byte(1, 2)
        return string.char((a - 194) * 64 + b)
    end))
end

-- The site's answer as a list of { name, level }, nil when it is anything
-- else (an error page, a site still without this address).
function AlvoraLogin.read(text)
    if type(text) ~= 'string' or #text > 4096 then return end
    local ok, answer = pcall(json.decode, text)
    if not ok or type(answer) ~= 'table' or type(answer.top) ~= 'table' then return end
    local list = {}
    for i = 1, math.min(3, #answer.top) do
        local one = answer.top[i]
        local name = type(one) == 'table' and type(one.name) == 'string' and latin1(one.name) or ''
        local level = type(one) == 'table' and tonumber(one.level)
        if name == '' or #name > 32 or name:find('%c') or not level or level < 1 or level > 1000000 then return end
        list[i] = { name = name, level = math.floor(level) }
    end
    return list
end

local function raceText(id, text)
    race:getChildById(id .. 'Shadow'):setText(text)
    race:getChildById(id):setText(text)
end

local function drawBoard()
    local first = top and top[1]
    board:setVisible(top ~= nil)
    window.brandPanel.logo:setMarginTop(silent and not top and 98 or 0)
    board.caption:setText(localized('Maior level', 'Highest level'))
    board.ranking:setText(localized('Ver ranking', 'View rankings'))
    board.leader:setVisible(first ~= nil)
    board.level:setVisible(first ~= nil)
    board.nobody:setVisible(not first)
    board.nobody:setText(localized('Ningu\233m passou do level 8 ainda.', 'Nobody is past level 8 yet.'))
    if first then
        -- a long name takes smaller letters to stay in the card
        board.leader:setTTFFont('cinzel-bold', #first.name > 24 and 11 or #first.name > 16 and 14 or 19)
        board.leader:setText(first.name)
        board.level:setText('Level ' .. first.level)
    end
    for i, id in ipairs({ 'second', 'third' }) do
        local one = top and top[i + 1]
        local row = board:getChildById(id)
        row:setVisible(one ~= nil)
        if one then
            row.name:setText(one.name)
            row.level:setText(one.level)
        end
    end
end

local function drawRace()
    raceText('title', localized('Corrida de n\237veis', 'Level race'))
    raceText('prize', localized('O primeiro a chegar em cada level ganha o mesmo n\250mero em Mythos Coins',
                                'The first to reach each level wins that many Mythos Coins'))
    local level = top and top[1] and top[1].level or 0
    local width, last = race.track:getWidth(), MILESTONES[#MILESTONES]
    for i, n in ipairs(MILESTONES) do
        local goal = goals[i]
        goal:setMarginLeft(race.track:getMarginLeft() + math.floor(width * n / last) - math.floor(goal:getWidth() / 2))
        goal.jewel:setImageSource('/images/mythos/gem_' .. (level >= n and 'gold' or 'pearl'))
        goal.tierShadow:setText('Level ' .. n)
        goal.tier:setText('Level ' .. n)
    end
    local done = math.floor(width * math.min(level, last) / last)
    race.progress:setVisible(done >= 1)
    race.progress:setWidth(math.max(1, done))
end

local function draw()
    if not window then return end
    drawBoard()
    drawRace()
end

-- The card stays in the middle of the screen; the title and the race take the
-- room that is left above and below, or leave when there is none.
local function layout()
    if not window then return end
    local room = math.max(0, math.floor((root:getHeight() - CARD) / 2))
    window:setHeight(CARD + 2 * math.min(room, 150))
    local above = room - TOP_BAR
    window.worldTitle:setVisible(above >= 64)
    window.smallTitle:setVisible(above >= 26 and above < 64)
    race:setVisible(room >= RACE)
end

local function cancelPending()
    generation = generation + 1
    if timeout then removeEvent(timeout); timeout = nil end
    if request then HTTP.cancel(request); request = nil end
end

local function update()
    if not running or not window:isVisible() or g_game.isOnline() or not site() or request then return end
    if fetched and g_clock.millis() - fetched < KEEP then return end
    local mine = generation
    local ok, id = pcall(HTTP.get, site() .. '/plugins/brevesot/top-level.php', function(text, err)
        if mine ~= generation then return end
        request = nil
        if timeout then removeEvent(timeout); timeout = nil end
        local list = not err and AlvoraLogin.read(text) or nil
        -- (a site that does not answer leaves the last answer on the screen)
        if list then
            top, fetched = list, g_clock.millis()
        end
        silent = not list
        draw()
    end)
    if not ok or not id then return end
    request = id
    timeout = scheduleEvent(function()
        timeout = nil
        cancelPending()
        silent = true
        draw()
    end, GIVE_UP)
end

function AlvoraLogin.attach(w)
    window, root, goals = w, w:getParent(), {}
    race, board = w.race, w.brandPanel.board
    for i in ipairs(MILESTONES) do goals[i] = g_ui.createWidget('AlvoraGoal', race) end
    board.ranking.onClick = function()
        if site() then g_platform.openUrl(site() .. '/index.php/highscores') end
    end
    connect(root, { onGeometryChange = layout })
    layout()
    draw()
end

function AlvoraLogin.show()
    if running or not window then return end
    running = true
    layout()
    draw()
    refresh = cycleEvent(update, ASK_EVERY)
    update()
end

function AlvoraLogin.hide()
    running = false
    if refresh then removeEvent(refresh); refresh = nil end
    cancelPending()
end

function AlvoraLogin.stop()
    AlvoraLogin.hide()
    if root then disconnect(root, { onGeometryChange = layout }) end
    window, root, race, board, goals = nil, nil, nil, nil, {}
end
