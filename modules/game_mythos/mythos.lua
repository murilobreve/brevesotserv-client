-- Mythos: the day's contract and what is open now (Hoje), the character's
-- career (level path, trophies, seals, boss records), the Maestria, the
-- season and the week's divisions. The server's scripts/mythos, extended
-- opcode 147 with JSON:
--   client -> { action = 'state' }
--   server -> { action = 'state', contract, agora, alpha, presence, path,
--               trophies, seals, records, maestria, season, division, tracker }
--   client -> { action = 'maestria', track } | { action = 'vault', pick }
--             | { action = 'contract_next' } | { action = 'season_claim' }
--   server -> { action = 'message', ok, text }, then the state again
--   server -> { action = 'toast', kind, title, text }
--   server -> { action = 'tracker', contract, alpha }
-- Every page is one list of rows (mythos.otui). Texts are Portuguese, in
-- UTF-8 here and from the server: latin1() at the boundary.

local OPCODE = 147

local window, panelButton, maestriaButton, trackerBox
local state, receivedAt
local page = 'today'
local tickEvent, messageEvent
local trackerData

local PAGES = {
    { id = 'today', text = 'Hoje' },
    { id = 'career', text = 'Carreira' },
    { id = 'maestria', text = 'Maestria' },
    { id = 'season', text = 'Temporada' },
    { id = 'division', text = 'Divisões' },
}

-- state colours of the kit (AGENTS.md): done, close, missing
local READY, RISKY, LOCKED = '#60f860', '#f7a55f', '#f75f5f'
local TEXT, DIM, BRIGHT = '#c0c0c0', '#909090', '#ffffff'
local DOOR_NAMES = { hunt = 'Caçar', dare = 'Desafiar', grow = 'Evoluir' }
local DIFF_NAMES = { normal = 'Roleta', heroic = 'Heroico', mythic = 'Mythos' }
local DIVISION_NAMES = { mythos = 'Mythos', ouro = 'Ouro', prata = 'Prata', bronze = 'Bronze' }
local MONTHS = { 'janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro' }

-- the fonts draw one glyph per byte: this file and the server's JSON are UTF-8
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

local function send(data)
    local protocol = g_game.getProtocolGame()
    if protocol then
        protocol:sendExtendedJSONOpcode(OPCODE, data)
    end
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

-- 3250000 -> "3,25 mi", 480000 -> "480 mil"
local function shortNumber(value)
    value = tonumber(value) or 0
    if value >= 1000000 then
        local text = string.format('%.2f', value / 1000000):gsub('0+$', ''):gsub('%.$', ''):gsub('%.', ',')
        return text .. ' mi'
    elseif value >= 10000 then
        return formatNumber(math.floor(value / 1000)) .. ' mil'
    end
    return formatNumber(value)
end

local function duration(seconds)
    seconds = math.max(0, math.floor(tonumber(seconds) or 0))
    if seconds >= 86400 then
        return string.format('%dd %dh', math.floor(seconds / 86400), math.floor(seconds % 86400 / 3600))
    elseif seconds >= 3600 then
        return string.format('%dh %02dmin', math.floor(seconds / 3600), math.floor(seconds % 3600 / 60))
    elseif seconds >= 60 then
        return string.format('%d min', math.floor(seconds / 60))
    end
    return string.format('%d s', seconds)
end

local function clock(seconds)
    seconds = math.max(0, math.floor(tonumber(seconds) or 0))
    return string.format('%d:%02d', math.floor(seconds / 60), seconds % 60)
end

-- the seconds a countdown of the state has left now
local function left(seconds)
    return (tonumber(seconds) or 0) - (receivedAt and (os.time() - receivedAt) or 0)
end

-- ------------------------------------------------------------------ rows

local rowCount = 0

local function list()
    return window.list
end

local function head(name, value)
    local row = g_ui.createWidget('MythosHeadRow', list())
    row.name:setText(tr(name))
    row.value:setText(value and tr(value) or '')
    rowCount = 0
    return row
end

local function line(name, value, color)
    rowCount = rowCount + 1
    local row = g_ui.createWidget(rowCount % 2 == 0 and 'MythosLineRowEven' or 'MythosLineRow', list())
    row.name:setText(tr(name))
    row.value:setText(value and tr(value) or '')
    if color then
        row.value:setColor(color)
    end
    return row
end

local function bar(name, value, have, need, color)
    local row = g_ui.createWidget('MythosBarRow', list())
    row.name:setText(tr(name))
    row.value:setText(value and tr(value) or '')
    need = math.max(1, tonumber(need) or 1)
    local percent = math.max(0, math.min(100, (tonumber(have) or 0) * 100 / need))
    row.bar:setPercent(percent)
    row.bar:setBackgroundColor(color or (percent >= 100 and READY or '#c0c0c0'))
    if color then
        row.value:setColor(color)
    elseif percent >= 100 then
        row.value:setColor(READY)
    end
    rowCount = 0
    return row
end

local function action(name, buttonText, onClick, enabled, tooltip)
    local row = g_ui.createWidget('MythosActionRow', list())
    row.name:setText(tr(name))
    row.button:setText(tr(buttonText))
    row.button:setEnabled(enabled ~= false)
    if tooltip then
        row.button:setTooltip(tr(tooltip))
    end
    row.button.onClick = onClick
    rowCount = 0
    return row
end

local function note(text, lines)
    local row = g_ui.createWidget('MythosNoteRow', list())
    row.name:setText(tr(text))
    row:setHeight(6 + 14 * (lines or 2))
    rowCount = 0
    return row
end

-- ------------------------------------------------------------------ pages

local function renderToday()
    local c = state.contract
    if c then
        head('Contrato do dia', c.done and 'fechado' or ('fecha em ' .. duration(left(c.dayEnds))))
        for _, goal in ipairs(c.goals or {}) do
            bar(string.format('%s: %s', DOOR_NAMES[goal.door] or goal.door, goal.text), string.format('%d de %d', goal.have, goal.need), goal.have, goal.need)
        end
        local chest = string.format('+%d Hunt Points, +%d Rarity XP', c.chest.points, c.chest.rarityXp)
        line('Baú do dia', c.done and 'aberto' or chest, c.done and READY or nil)
        line('Dias seguidos', tostring(c.streak or 0) .. ((c.streak or 0) > 0 and ' (cada um soma 1 ponto ao baú, até 5)' or ''))
        if c.done and (c.kept or 0) > 0 then
            action(string.format('Contratos guardados: %d. Abra mais um agora.', c.kept), 'Abrir contrato', function() send({ action = 'contract_next' }) end)
        else
            line('Contratos guardados', string.format('%d de %d', c.kept or 0, c.keep or 2))
        end

        head('Cofre da semana', 'a semana vira em ' .. duration(left(c.weekEnds)))
        local steps = {}
        for _, step in ipairs(c.vaultSteps or {}) do
            steps[#steps + 1] = string.format('%d: %d', step.contracts, step.options)
        end
        line('Contratos desta semana', string.format('%d (opções no cofre: %s)', c.weekCount or 0, table.concat(steps, ', ')))
        if c.vaultTaken then
            line('Cofre desta semana', 'já aberto', DIM)
        elseif #(c.vault or {}) == 0 then
            note('O cofre abre na segunda com as opções que os contratos desta semana derem. Você escolhe uma.', 2)
        else
            for index, option in ipairs(c.vault) do
                action(string.format('Opção %d: %s', index, option.text), 'Escolher', function() send({ action = 'vault', pick = index }) end)
            end
            note('Escolha uma só: as outras somem. O cofre fecha quando a semana virar.', 1)
        end
    end

    head('Agora')
    local agora = state.agora
    for _, event in ipairs(agora and agora.events or {}) do
        local wait = left(event.inSeconds)
        line('Evento: ' .. event.name, wait <= 0 and 'aberto agora' or ('em ' .. duration(wait)), wait <= 0 and READY or nil)
    end
    local p = state.presence
    if p then
        local bonus = (p.serverExperience or 0) > 0 and string.format('+%d%% de XP%s', p.serverExperience, (p.serverLoot or 0) > 0 and string.format(' e +%d%% de loot', p.serverLoot) or '') or 'sem bônus'
        line('Servidor', string.format('%d online: %s', p.online or 0, bonus), (p.serverExperience or 0) > 0 and READY or nil)
        if p.nextOnline then
            line('Próximo bônus do servidor', string.format('com %d online: +%d%% de XP%s', p.nextOnline, p.nextExperience or 0, (p.nextLoot or 0) > 0 and string.format(' e +%d%% de loot', p.nextLoot) or ''))
        end
    end
    local alpha = state.alpha
    if alpha and alpha.here then
        local here = alpha.here
        line('Alfa de ' .. here.name, string.format('faltam %s kills (suas: %d de %d)', formatNumber(here.left), here.mine, here.least), here.mine >= here.least and READY or nil)
    end
    for _, hunt in ipairs(alpha and alpha.near or {}) do
        if not (alpha.here and alpha.here.name == hunt.name) then
            line(string.format('Alfa de %s (level %d)', hunt.name, hunt.level), string.format('faltam %s kills', formatNumber(hunt.left)))
        end
    end

    if p then
        head('Presença', p.counts == false and 'este cliente não conta (limite por endereço)' or nil)
        local nextStep
        for _, step in ipairs(p.steps or {}) do
            if not step.done and not nextStep then
                nextStep = step
            end
        end
        bar('Online hoje', duration((p.minutes or 0) * 60), p.minutes or 0, nextStep and nextStep.minutes or (p.minutes or 1))
        for _, step in ipairs(p.steps or {}) do
            line(string.format('%d h online: %s', math.floor(step.minutes / 60), step.text), step.done and 'recebido' or ('faltam ' .. duration((step.minutes - (p.minutes or 0)) * 60)), step.done and READY or nil)
        end
        line(string.format('Fôlego (+%d%% de XP na caça)', p.folegoBonus or 0), (p.folego or 0) > 0 and (duration(p.folego) .. ' guardados') or 'vazio: fique online sem caçar para encher', (p.folego or 0) > 0 and READY or nil)
    end
end

local function renderCareer()
    local path = state.path
    if path then
        head('Caminho do level', 'level ' .. tostring(path.level))
        for _, mark in ipairs(path.list or {}) do
            local gift = string.format('%d pontos, %s gold%s', mark.points, shortNumber(mark.gold), mark.exercise and ', exercise' or '')
            local row = line(string.format('Level %d%s', mark.level, mark.opens and (': ' .. mark.opens) or ''), mark.done and 'recebido' or gift, mark.done and READY or nil)
            if not mark.done and path.next == mark.level then
                row.name:setColor(BRIGHT)
            end
        end
    end

    head('Troféus')
    for _, trophy in ipairs(state.trophies or {}) do
        line(string.format('%s: outfit %s%s', trophy.name, trophy.outfit, trophy.owned >= 3 and ' (completo)' or ''), trophy.bonus, trophy.owned >= 3 and READY or nil)
        local parts = { 'Outfit', 'Primeiro add-on', 'Segundo add-on' }
        for index, piece in ipairs(trophy.pieces or {}) do
            bar(string.format('%s: %s', parts[index] or '?', piece.text), piece.done and 'conquistado' or string.format('%d de %d', piece.have, piece.need), piece.done and 1 or piece.have, piece.done and 1 or piece.need)
        end
    end

    local seals = state.seals
    if seals then
        local by = seals.byLevel or {}
        head('Selos de monstro', string.format('%d (nível 3: %d, nível 2: %d, nível 1: %d)', seals.total or 0, by[3] or 0, by[2] or 0, by[1] or 0))
        if (seals.total or 0) == 0 then
            note('Complete a task de um monstro para ganhar o selo dele: +1% de dano contra ele por degrau da task (Normal, Heroico, Mythos), para sempre. No nível 3, +3% de loot.', 2)
        end
        for _, seal in ipairs(seals.list or {}) do
            line(seal.name, string.format('nível %d: +%d%% de dano%s', seal.level, seal.level, seal.level >= 3 and ' e +3% de loot' or ''), seal.level >= 3 and READY or nil)
        end
    end

    local records = state.records
    if records then
        head('Recordes de boss', tostring(records.total or 0))
        if (records.total or 0) == 0 then
            note('Cada vitória num boss de alavanca guarda o seu tempo. Aqui ficam o seu recorde e o recorde da semana no servidor.', 2)
        end
        for _, record in ipairs(records.list or {}) do
            local week = record.weekSeconds and string.format(' (semana: %s, %s)', clock(record.weekSeconds), record.weekName or '?') or ''
            line(string.format('%s (%s)', record.boss:gsub('^%l', string.upper), DIFF_NAMES[record.difficulty] or record.difficulty), clock(record.seconds) .. week, record.weekSeconds and record.seconds <= record.weekSeconds and READY or nil)
        end
    end
end

local function renderMaestria()
    local m = state.maestria
    if not m then
        return
    end
    head('Maestria', string.format('seu gold: %s    já investido: %s', shortNumber(m.gold), shortNumber(m.spent)))
    note('Quatro trilhas de dez graus. Cada grau é um bônus pequeno para sempre, pago com gold. Nenhum deles é dano: o que dá força é caçar.', 2)
    for _, track in ipairs(m.tracks or {}) do
        head(track.name, string.format('grau %d de %d', track.rank, track.max))
        line('Bônus atual', track.rank > 0 and track.bonus or 'nenhum', track.rank > 0 and READY or nil)
        local nextRank = track.next
        if not nextRank then
            line('Trilha completa', 'grau máximo', READY)
        else
            local hasLevel = (m.level or 0) >= nextRank.level
            local hasDeed = nextRank.deedHave >= nextRank.deedNeed
            local hasGold = (m.gold or 0) >= nextRank.price
            line(string.format('Grau %d', track.rank + 1), nextRank.bonus)
            line('Level pedido', tostring(nextRank.level), hasLevel and READY or LOCKED)
            bar('Feito: ' .. nextRank.deedText, string.format('%s de %s', formatNumber(nextRank.deedHave), formatNumber(nextRank.deedNeed)), nextRank.deedHave, nextRank.deedNeed)
            local why = not hasLevel and 'Falta level.' or (not hasDeed and 'Falta o feito.' or (not hasGold and 'Falta gold.' or nil))
            action(string.format('Preço: %s gold', formatNumber(nextRank.price)), string.format('Comprar grau %d', track.rank + 1), function()
                send({ action = 'maestria', track = track.key })
            end, hasLevel and hasDeed and hasGold, why)
        end
    end
end

local function renderSeason()
    local s = state.season
    if not s then
        return
    end
    local month = MONTHS[(tonumber(s.month) or 0) % 100] or ''
    head('Temporada de ' .. month, 'termina em ' .. duration(left(s.ends)))
    local level = s.level or 0
    if level >= (s.levels or 30) then
        bar(string.format('Nível %d de %d', level, s.levels or 30), 'temporada completa', 1, 1)
    else
        local into = (s.xp or 0) - level * (s.perLevel or 1)
        bar(string.format('Nível %d de %d', level, s.levels or 30), string.format('%s de %s XP', formatNumber(into), formatNumber(s.perLevel)), into, s.perLevel)
    end
    if s.canClaim then
        action('Você tem prêmios da temporada para pegar.', 'Pegar prêmios', function() send({ action = 'season_claim' }) end)
    end
    note('Tudo dá XP de temporada, e caçar dá mais: kills do seu level, Hunt Points ganhos, contrato do dia, bosses, War Room e horas online. A segunda trilha é do Mythos VIP.' .. (s.isVip and '' or ' Você não é VIP: a trilha VIP fica guardada até o fim do mês.'), 3)
    head('Nível', 'trilha livre  |  trilha VIP')
    for _, entry in ipairs(s.list or {}) do
        local reached = entry.level <= level
        local free = entry.free .. (entry.freeTaken and ' (pego)' or '')
        local vip = entry.vip .. (entry.vipTaken and ' (pego)' or '')
        local row = line(string.format('%d   %s', entry.level, free), 'VIP: ' .. vip, entry.vipTaken and DIM or (reached and s.isVip and READY or nil))
        if reached and not entry.freeTaken then
            row.name:setColor(READY)
        elseif entry.freeTaken then
            row.name:setColor(DIM)
        end
    end
end

local function renderDivision()
    local d = state.division
    if not d then
        return
    end
    head(string.format('Divisões: faixa de level %d%s', d.from or 0, d.to and (' a ' .. d.to) or '+'), 'a semana vira em ' .. duration(left(d.ends)))
    note('Sua nota é a melhor hora de caça da semana: a experiência base dos monstros que você matou numa hora cheia. Vale a melhor hora, não o total de horas.', 2)
    line('Sua melhor hora', formatNumber(d.best) .. ' de experiência', (d.best or 0) > 0 and BRIGHT or nil)
    line('Hora atual', formatNumber(d.hour) .. ' de experiência')
    if d.position then
        line('Sua posição', string.format('%d° de %d: divisão %s', d.position, d.players or 0, DIVISION_NAMES[d.division] or '?'), READY)
    else
        line('Sua posição', 'cace uma hora para entrar')
    end
    head('Topo da faixa')
    if #(d.top or {}) == 0 then
        note('Ninguém da sua faixa caçou esta semana ainda.', 1)
    end
    for index, row in ipairs(d.top or {}) do
        local entry = line(string.format('%d°  %s (level %d)', index, row.name, row.level), string.format('%s  %s', formatNumber(row.best), DIVISION_NAMES[row.division] or ''))
        if row.me then
            entry.name:setColor(BRIGHT)
            entry.value:setColor(BRIGHT)
        end
    end
    head('Prêmios na virada da semana')
    local shown = 0
    for _, division in ipairs(d.divisions or {}) do
        local who = division.share >= 100 and 'todos os outros que caçaram' or string.format('os %d%% seguintes', division.share)
        if shown == 0 then
            who = string.format('os %d%% do topo', division.share)
        end
        shown = shown + 1
        line(string.format('%s: %s', division.name, who), string.format('%d Hunt Points%s', division.points, division.rarityXp > 0 and string.format(', %d Rarity XP', division.rarityXp) or ''))
    end
    local coins = d.coins or {}
    if #coins > 0 then
        line(string.format('1°, 2° e 3° da faixa (com %d ou mais contas)', d.coinsMinPlayers or 0), string.format('%s Mythos Coins', table.concat(coins, ', ')))
    end
end

local RENDER = { today = renderToday, career = renderCareer, maestria = renderMaestria, season = renderSeason, division = renderDivision }

local function render()
    if not window or not window:isVisible() then
        return
    end
    for _, entry in ipairs(PAGES) do
        local tab = window.pages:getChildById('page_' .. entry.id)
        if tab then
            tab:setChecked(entry.id == page)
        end
    end
    local scroll = window.listScroll:getValue()
    window.list:destroyChildren()
    rowCount = 0
    if not state then
        note('Carregando...', 1)
        return
    end
    RENDER[page]()
    -- (the list was rebuilt: back to where the player was reading)
    scheduleEvent(function()
        if window and window:isVisible() then
            window.listScroll:setValue(math.min(scroll, window.listScroll:getMaximum()))
        end
    end, 1)
end

function openPage(id)
    if RENDER[id] then
        page = id
        if window and window:isVisible() then
            window.listScroll:setValue(0)
            render()
            -- (what the page shows may have changed since the last answer)
            send({ action = 'state' })
        end
    end
end

-- ------------------------------------------------------------------ the bar's rows and the tracker

local function updateRows()
    local panel = modules.game_brevespanel
    if not panel or not panel.setFeatureState then
        return
    end
    local contract = (state and state.tracker and state.tracker.contract) or (trackerData and trackerData.contract)
    if trackerData and trackerData.contract then
        contract = trackerData.contract
    end
    if contract and (contract.total or 0) > 0 then
        if contract.closed then
            panel.setFeatureState('mythos', 'OK', READY)
        else
            panel.setFeatureState('mythos', string.format('%d/%d', contract.done or 0, contract.total), (contract.done or 0) > 0 and RISKY or nil)
        end
    end
end

local function trackerOn()
    return g_settings.getBoolean('mythos_tracker', true)
end

local function hideTracker()
    if trackerBox then
        trackerBox:destroy()
        trackerBox = nil
    end
end

local function renderTracker()
    local data = trackerData
    if not trackerOn() or not data or not g_game.isOnline() then
        hideTracker()
        return
    end
    local contract = data.contract
    local lines = {}
    if contract and (contract.total or 0) > 0 and not contract.closed then
        lines[#lines + 1] = { string.format('Contrato do dia: %d de %d', contract.done or 0, contract.total), '#e8c77a' }
        for _, goal in ipairs(contract.goals or {}) do
            local done = goal.have >= goal.need
            lines[#lines + 1] = { string.format('%s: %s de %s', DOOR_NAMES[goal.door] or goal.door, formatNumber(goal.have), formatNumber(goal.need)), done and READY or '#dfdfdf' }
        end
    end
    if data.alpha then
        lines[#lines + 1] = { string.format('Alfa de %s: faltam %s', data.alpha.name, formatNumber(data.alpha.left)), data.alpha.mine >= data.alpha.least and READY or '#dfdfdf' }
    end
    if #lines == 0 then
        hideTracker()
        return
    end
    local map = modules.game_interface and modules.game_interface.getMapPanel()
    if not map then
        return
    end
    if not trackerBox or trackerBox:isDestroyed() then
        trackerBox = g_ui.createWidget('MythosTrackerBox', map)
        trackerBox:addAnchor(AnchorTop, 'parent', AnchorTop)
        trackerBox:addAnchor(AnchorLeft, 'parent', AnchorLeft)
        trackerBox:setMarginTop(8)
        trackerBox:setMarginLeft(8)
    end
    trackerBox:destroyChildren()
    for _, entry in ipairs(lines) do
        local label = g_ui.createWidget('MythosTrackerLine', trackerBox)
        label:setText(tr(entry[1]))
        label:setColor(entry[2])
    end
end

function toggleTracker()
    g_settings.set('mythos_tracker', not trackerOn())
    if window then
        window.tracker:setText(tr(trackerOn() and 'Rastreador na tela: ligado' or 'Rastreador na tela: desligado'))
    end
    renderTracker()
end

-- ------------------------------------------------------------------ the server

local function showMessage(text, ok)
    if not window then
        return
    end
    window.message:setText(text and tr(text) or '')
    window.message:setColor(ok == false and LOCKED or READY)
    if messageEvent then
        removeEvent(messageEvent)
    end
    messageEvent = scheduleEvent(function()
        messageEvent = nil
        if window then
            window.message:setText('')
        end
    end, 9000)
end

local handlers = {}

function handlers.state(data)
    state = data
    receivedAt = os.time()
    if data.tracker then
        trackerData = data.tracker
        renderTracker()
    end
    updateRows()
    render()
end

function handlers.message(data)
    showMessage(data.text, data.ok)
    if data.ok and MythosSound and MythosSound.play then
        MythosSound.play('plain', 0.6)
    end
end

function handlers.tracker(data)
    trackerData = data
    renderTracker()
    updateRows()
end

function handlers.toast(data)
    local panel = modules.game_brevespanel
    local text = data.title or ''
    if data.text and data.text ~= '' then
        text = text .. '\n' .. data.text
    end
    if panel and panel.notify then
        panel.notify('mythos', tr(text), tr('Abrir'), function()
            show()
            if data.kind == 'maestria' then
                openPage('maestria')
            elseif data.kind == 'season' then
                openPage('season')
            elseif data.kind == 'level' or data.kind == 'seal' or data.kind == 'trophy' then
                openPage('career')
            else
                openPage('today')
            end
        end)
    end
    if MythosSound and MythosSound.event then
        MythosSound.event((data.kind == 'trophy' or data.kind == 'vault' or data.kind == 'alpha') and 'win' or 'plain')
    end
    -- what was earned changed what the window shows
    if window and window:isVisible() then
        send({ action = 'state' })
    end
end

local function onOpcode(protocol, opcode, data)
    local handler = type(data) == 'table' and handlers[data.action]
    if handler then
        handler(data)
    end
end

-- the countdowns of the page and the minutes online: once a second would
-- rebuild the list for nothing, every 30 s is what they need
local function tick()
    if window and window:isVisible() and state then
        send({ action = 'state' })
    end
end

-- ------------------------------------------------------------------ window

local function setOn(on)
    if panelButton then
        panelButton:setOn(on and page ~= 'maestria')
    end
    if maestriaButton then
        maestriaButton:setOn(on and page == 'maestria')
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
        tickEvent = cycleEvent(tick, 30000)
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
    if window and window:isVisible() and page ~= 'maestria' then
        hide()
    else
        if page == 'maestria' then
            page = 'today'
        end
        show()
    end
end

function toggleMaestria()
    if window and window:isVisible() and page == 'maestria' then
        hide()
    else
        page = 'maestria'
        show()
    end
end

local function onGameStart()
    state, trackerData = nil, nil
    if modules.game_brevespanel then
        if not panelButton then
            panelButton = modules.game_brevespanel.addFeature('mythos', toggle)
        end
        if not maestriaButton then
            maestriaButton = modules.game_brevespanel.addFeature('maestria', toggleMaestria)
        end
    end
    -- the contract's lines and the row's badge, without the window: a
    -- moment after the login, spread among the players of a server start
    scheduleEvent(function()
        if g_game.isOnline() and not state then
            send({ action = 'state' })
        end
    end, g_game.spreadDelay and g_game.spreadDelay(3000, 7000) or 3000)
end

local function onGameEnd()
    hide()
    hideTracker()
    state, trackerData = nil, nil
end

function init()
    window = g_ui.displayUI('mythos')
    window:hide()
    window:setText(tr('Mythos'))
    for _, entry in ipairs(PAGES) do
        local tab = g_ui.createWidget('MythosPage', window.pages)
        tab:setId('page_' .. entry.id)
        tab:setText(tr(entry.text))
        tab.onClick = function()
            openPage(entry.id)
            setOn(true)
        end
    end
    window.tracker:setText(tr(trackerOn() and 'Rastreador na tela: ligado' or 'Rastreador na tela: desligado'))
    ProtocolGame.registerExtendedJSONOpcode(OPCODE, onOpcode)
    connect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
    if g_game.isOnline() then
        onGameStart()
    end
end

function terminate()
    disconnect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
    ProtocolGame.unregisterExtendedJSONOpcode(OPCODE)
    if tickEvent then
        removeEvent(tickEvent)
    end
    if messageEvent then
        removeEvent(messageEvent)
    end
    tickEvent, messageEvent = nil, nil
    hideTracker()
    if panelButton then
        panelButton:destroy()
    end
    if maestriaButton then
        maestriaButton:destroy()
    end
    panelButton, maestriaButton = nil, nil
    if window then
        window:destroy()
        window = nil
    end
end
