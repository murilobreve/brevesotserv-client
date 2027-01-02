-- The login screen of Alvora: the level race under the login form, with the
-- highest level of the server. Display only: the site
-- tells who leads now (plugins/brevesot/top-level.php), never who crossed a
-- milestone first. No winner, claim or account state is kept here.
AlvoraLogin = {}

local MILESTONES = { 250, 500, 750, 1000, 1500 }
-- heights of the card: the form, and what goes under it where there is room
local FORM, RACE, LEADER, STATUS = 380, 130, 54, 28
local DIM = '#767ea5'      -- the prizes that are not the next one
local KEEP = 60000         -- a fresh answer is not asked for again
local ASK_EVERY = 65000
local GIVE_UP = 5500

local window, root, race, status
local goals = {}
local refresh, timeout, request
local generation = 0
local top, fetched         -- the last good answer, and when it came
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

-- { type, head, body, legs, feet, addons, layer... }, nil when it is not that
local function readLook(look)
    if type(look) ~= 'table' or #look < 6 or #look > 14 then return end
    for i = 1, #look do
        local n = look[i]
        if type(n) ~= 'number' or n < 0 or n > 65535 or n % 1 ~= 0 then return end
    end
    return look
end

-- The site's answer as a list of { name, level, look }, nil when it is
-- anything else (an error page, a site still without this address).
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
        list[i] = { name = name, level = math.floor(level), look = readLook(one.look) }
    end
    return list
end

-- The leader's figure: his outfit and, in the paper doll's body, what he wears.
local function dress(doll, look)
    local things = modules.game_things
    if not look or look[1] == 0 or not things or not things.isLoaded() then return false end
    local kind = g_things.getThingType(look[1], ThingCategoryCreature)
    if not kind or kind:getId() ~= look[1] then return false end
    local creature = Creature.create()
    creature:setOutfit({ type = look[1], head = math.min(look[2], 132), body = math.min(look[3], 132),
        legs = math.min(look[4], 132), feet = math.min(look[5], 132), addons = look[6] % 4 })
    creature:setDirection(South)
    for i = 7, #look do
        local layer = g_paperdolls.getById(look[i])
        if layer then creature:attachPaperdoll(layer:clone()) end
    end
    doll:setCreature(creature)
    return true
end

-- The card stays in the middle of the screen. On a low one the leader goes
-- first, then the race; the form always shows. (62: the bar on the top, twice)
local function layout()
    if not window then return end
    local height = FORM + (status:isVisible() and STATUS or 0)
    local room = root:getHeight() - 62 - height
    local hasRace = room >= RACE
    local hasLeader = hasRace and top ~= nil and top[1] ~= nil and room >= RACE + LEADER
    race:setVisible(hasRace)
    race.leader:setVisible(hasLeader)
    window:setHeight(height + (hasRace and RACE or 0) + (hasLeader and LEADER or 0))
end

local function draw()
    if not window then return end
    local first = top and top[1]
    local level = first and first.level or 0
    if first then
        race.leader.word:setText(localized('Maior level do servidor', 'Highest level of the server'))
        race.leader.name:setText(first.name)
        race.leader.level:setText('Level ' .. first.level)
        race.leader:setTooltip(localized('Clique para ver o ranking.', 'Click to see the rankings.'))
        local ok, dressed = pcall(dress, race.leader.doll, first.look)
        race.leader.doll:setVisible(ok and dressed)
        race.leader.word:setMarginLeft(ok and dressed and 60 or 0)
    end

    -- only the next prize is lit: the ones after it wait, dim, and the ones
    -- already won say so
    local nextOne
    for i, n in ipairs(MILESTONES) do
        local goal, done = goals[i], level >= n
        local lit = not done and not nextOne
        if lit then nextOne = n end
        goal.tier:setText(n)
        goal.tier:setColor(lit and '#ffebbc' or DIM)
        goal.prize:setVisible(not done)
        goal.prize:setText(n)
        goal.prize:setColor(lit and '#fff2da' or DIM)
        goal.coin:setVisible(not done)
        goal.coin:setOpacity(lit and 1 or 0.4)
        goal.claimed:setVisible(done)
        goal.claimed:setColor(DIM)
        goal.claimed:setText(localized('Ganho', 'Claimed'))
        goal.line:setBackgroundColor(lit and '#f8d590' or '#323a58')
    end
    race.title:setText(nextOne
        and localized('O primeiro a chegar no level %d ganha %d Mythos Coins', 'The first to reach level %d wins %d Mythos Coins'):format(nextOne, nextOne)
        or localized('Todos os levels da corrida j\225 foram ganhos', 'Every level of the race has been won'))
    layout()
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
            draw()
        end
    end)
    if not ok or not id then return end
    request = id
    timeout = scheduleEvent(function()
        timeout = nil
        cancelPending()
    end, GIVE_UP)
end

function AlvoraLogin.attach(w)
    window, root, goals = w, w:getParent(), {}
    race, status = w.race, w.updateStatus
    for i in ipairs(MILESTONES) do
        goals[i] = g_ui.createWidget('AlvoraGoal', race)
        goals[i]:setMarginLeft((i - 1) * 80)
    end
    race.leader.onClick = function()
        if site() then g_platform.openUrl(site() .. '/index.php/highscores') end
    end
    connect(root, { onGeometryChange = layout })
    connect(status, { onVisibilityChange = layout })
    draw()
end

function AlvoraLogin.show()
    if running or not window then return end
    running = true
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
    window, root, race, status, goals = nil, nil, nil, nil, {}
end
