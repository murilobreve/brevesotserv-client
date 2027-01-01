-- Display only. The public experience table tells us who leads now, never
-- who crossed a milestone first. No winner, claim or account state is saved.
AlvoraLogin = {}
local levels = { 250, 500, 750, 1000, 1500 }
local window, root, panel, goals
local refresh, timeout, request, generation = nil, nil, nil, 0
local name, level, fetched, compact, band
local running = false

local function localized(pt, en)
    local mod = modules.client_locales
    local locale = mod and mod.getCurrentLocale and mod.getCurrentLocale()
    return locale and locale.name and locale.name:sub(1, 2) == 'en' and en or pt
end

local function endpoint()
    local site = Services and Services.website or ''
    if site ~= '' then return site:gsub('/+$', '') .. '/index.php/highscores' end
end

-- Read only the first experience row of the site's highscores.html.twig.
-- Reject skill tables, redirects to other pages and unexpected markup.
function AlvoraLogin.readLeader(html)
    if type(html) ~= 'string' or #html > 2000000 then return end
    local start = html:find('bk-table sw-rank', 1, true)
    if not start then return end
    local first = html:sub(start, start + 8191)
    local head, row = first:match('^(.-)<tbody[^>]*>%s*<tr[^>]*>(.-)</tr>')
    if not head or not head:find('sw-wide', 1, true) or not row:match('bk%-place[^>]*>%s*1%s*<') then return end
    local who = row:match('<th[^>]*>%s*<b>%s*<a[^>]*>([^<]+)</a>')
    local digits = row:match('</th>%s*<td class="r">%s*<b>([^<]+)</b>')
    if not who or not digits then return end
    local value = tonumber((digits:gsub('[%s%.,\194\160]', '')))
    if not value or value < 1 or value > 1000000 or value ~= math.floor(value) then return end
    who = who:gsub('&#0*39;', "'"):gsub('&apos;', "'"):gsub('&amp;', '&')
    who = who:gsub('[\194\195][\128-\191]', function(pair)
        local a, b = pair:byte(1, 2)
        return string.char((a - 194) * 64 + b)
    end)
    if #who > 32 or not who:match("^[%a%d .'%-\192-\255]+$") then return end
    return who, value
end

local function raceText(parent, id, text)
    parent:getChildById(id .. 'Shadow'):setText(text)
    parent:getChildById(id):setText(text)
end

local function draw()
    local lead = panel.leader
    local caption = localized('Ver ranking', 'View rankings')
    if level then
        local limit = compact and 11 or 28
        local label = #name > limit and name:sub(1, limit - 2) .. '..' or name
        caption = label .. '   Lv. ' .. level
    end
    raceText(panel, 'leader', localized('L\237der', 'Leader') .. '   ' .. caption)
    lead:setTooltip(level and (name .. '   Lv. ' .. level) or localized('Ver ranking', 'View rankings'))
    local start = compact and 240 or 0
    local a, stride = compact and 40 or 60, compact and 72 or 122
    local y = compact and math.max(0, math.floor((band - 56) / 2)) or band - 61
    local tiny = band < 56
    local distance, previous, last = 0, 0, 0
    for i, n in ipairs(levels) do
        local goal, center = goals[i], a + (i - 1) * stride
        goal:setWidth(compact and 72 or 96)
        goal:setMarginLeft(start + center - (compact and 36 or 48))
        goal:setMarginTop(y)
        goal.jewel:setVisible(not tiny)
        goal.prize:setMarginTop(tiny and 16 or 41)
        raceText(goal, 'tier', 'Lv. ' .. n)
        raceText(goal, 'prize', n .. ' MC')
        goal.jewel:setImageSource('/images/mythos/gem_' .. (level and level >= n and 'gold' or 'pearl'))
        if level and level > previous then
            distance = last + (center - last) * math.min(1, (level - previous) / (n - previous))
        end
        last, previous = center, n
    end
    panel.track:setMarginLeft(start)
    panel.track:setVisible(not tiny)
    panel.track:setWidth(last)
    panel.track:setMarginTop(y + 27)
    panel.progress:setWidth(math.floor(distance))
    panel.progress:setVisible(not tiny and distance >= 1)
    panel.pointer:setVisible(not tiny and level ~= nil and level < 1500)
    panel.pointer:setMarginLeft(start + math.max(0, math.floor(distance) - 2))
end

local function layout()
    if not window then return end
    -- The original form remains centered on the viewport. Allocate equal
    -- space above and below so neither decoration changes its position.
    band = math.max(0, math.min(120, math.floor((root:getHeight() - 324) / 2)))
    window:setHeight(324 + 2 * band)
    window.worldTitle:setVisible(band >= 70)
    window.smallTitle:setVisible(band >= 26 and band < 70)
    compact = band < 90
    panel:setVisible(band >= 32)
    panel:setHeight(math.max(1, band))
    panel.title:setMarginTop(compact and math.max(0, math.floor((band - 42) / 2)) or math.max(6, band - 96))
    panel.title:setVisible(band >= 48)
    panel.titleShadow:setVisible(band >= 48)
    panel.leader:setMarginRight(compact and 384 or 0)
    panel.leader:setMarginTop(compact and math.floor(band / 2) + (band >= 48 and 3 or -7) or math.max(9, band - 93))
    raceText(panel, 'title', localized('Corrida de n\237veis', 'Level race'))
    panel:setTooltip(localized('O primeiro a atingir cada n\237vel ganha o valor indicado em Mythos Coins.',
                               'The first to reach each level earns the amount shown in Mythos Coins.'))
    draw()
end

local function cancelPending()
    generation = generation + 1
    if timeout then removeEvent(timeout); timeout = nil end
    if request then HTTP.cancel(request); request = nil end
end

local function update()
    if not running or not window:isVisible() or g_game.isOnline() or not endpoint() or request then return end
    if fetched and g_clock.millis() - fetched < 60000 then return end
    local token = generation
    local ok, id = pcall(HTTP.get, endpoint(), function(html, err)
        if token ~= generation then return end
        request = nil
        if timeout then removeEvent(timeout); timeout = nil end
        name, level = nil, nil
        if not err then name, level = AlvoraLogin.readLeader(html) end
        if level then fetched = g_clock.millis() end
        draw()
    end)
    if not ok or not id then return end
    request = id
    timeout = scheduleEvent(function()
        timeout = nil
        cancelPending()
        name, level = nil, nil
        draw()
    end, 5500)
end

function AlvoraLogin.attach(w)
    window, root, panel, goals = w, w:getParent(), w.race, {}
    for i in ipairs(levels) do goals[i] = g_ui.createWidget('AlvoraGoal', panel) end
    panel.leader.onClick = function()
        if endpoint() then g_platform.openUrl(endpoint()) end
    end
    connect(root, {onGeometryChange = layout})
    layout()
end

function AlvoraLogin.show()
    if running or not window then return end
    running = true
    layout()
    refresh = cycleEvent(update, 65000)
    update()
end

function AlvoraLogin.hide()
    running = false
    if refresh then removeEvent(refresh); refresh = nil end
    cancelPending()
end

function AlvoraLogin.stop()
    AlvoraLogin.hide()
    if root then disconnect(root, {onGeometryChange = layout}) end
    window, root, panel, goals = nil, nil, nil, nil
end
