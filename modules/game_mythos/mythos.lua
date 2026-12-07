-- Mythos: the day's contract and the week's vault (Hoje), the Maestria, the
-- season and what the character has done (Conquistas: trophies, seals,
-- boss records). The server's
-- scripts/mythos, extended opcode 147 with JSON:
--   client -> { action = 'state' }
--   server -> { action = 'state', contract, presence, path, trophies, seals,
--               records, maestria, season, welcome, tracker }
--   client -> { action = 'maestria', track } | { action = 'vault', pick }
--             | { action = 'contract_next' } | { action = 'season_claim' }
--   server -> { action = 'message', ok, text }, then the state again
--   server -> { action = 'toast', kind, title, text }
--   server -> { action = 'tracker', contract }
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
    { id = 'chests', text = 'Baús' },
    { id = 'maestria', text = 'Maestria' },
    { id = 'season', text = 'Temporada' },
    { id = 'feats', text = 'Conquistas' },
}

-- state colours of the kit (AGENTS.md): done, close, missing
local READY, RISKY, LOCKED = '#60f860', '#f7a55f', '#f75f5f'
local TEXT, DIM, BRIGHT = '#c0c0c0', '#909090', '#ffffff'
local DOOR_NAMES = { hunt = 'Caçar', dare = 'Desafiar', grow = 'Evoluir' }
-- a lever boss's difficulty: Normal / Difícil / Insano (the owner,
-- 2026-12-06, D2 of Phase 1; they were Roleta / Heroico / Mythos)
local DIFF_NAMES = { normal = 'Normal', heroic = 'Difícil', mythic = 'Insano' }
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

-- capitals of a UTF-8 text, accents included: string.upper alone leaves
-- "CAçAR" and "MARçO"
local function upper(text)
    return (tostring(text):upper():gsub('\195([\160-\182\184-\190])', function(low)
        return '\195' .. string.char(low:byte() - 32)
    end))
end

-- The server drops a request that comes within 300 ms of the one before
-- (scripts/mythos/hub.lua): a button pressed right after the page's poll
-- was lost. A poll that close is skipped, a button's request waits its turn.
local GAP_MS = 350
local lastSent = 0

local function send(data)
    local protocol = g_game.getProtocolGame()
    if not protocol then
        return
    end
    local wait = lastSent + GAP_MS - g_clock.millis()
    if wait > 0 then
        if data.action == 'state' then
            return
        end
        lastSent = lastSent + GAP_MS
        scheduleEvent(function()
            local again = g_game.getProtocolGame()
            if again then
                again:sendExtendedJSONOpcode(OPCODE, data)
            end
        end, wait)
        return
    end
    lastSent = g_clock.millis()
    protocol:sendExtendedJSONOpcode(OPCODE, data)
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

-- ------------------------------------------------------------------ Hoje

local ICONS = '/game_brevespanel/images/'
-- a goal's picture and where a click on its card goes (a row of the bar)
-- a goal's picture is an item at its own size (the bar's 16 px icons doubled
-- looked pixelated): a task's parchment, a skull for the kills, the exalted
-- core of the rares, a demon trophy for a boss, the Hunt Points' gold token
local GOAL_ITEM = { task = 19132, hardtask = 19132, kills = 3114, rare = 37110, boss = 7393, hardboss = 7393, grow = 22721 }
local GOAL_ROW = { task = 'trail', hardtask = 'trail', kills = 'rates', rare = 'rates', boss = 'bosses', hardboss = 'bosses', grow = 'bonus' }
local CHEST_ITEM = 2478

-- a meter of a card of fixed size: `width` is the meter's own
local function setMeter(meter, width, have, need, text, color)
    need = math.max(1, tonumber(need) or 1)
    local share = math.max(0, math.min(1, (tonumber(have) or 0) / need))
    meter.fill:setWidth(math.floor((width - 2) * share))
    meter.fill:setBackgroundColor(color or (share >= 1 and '#4f9e36' or '#6e7f96'))
    meter.value:setText(text or '')
end

-- where the page being drawn puts its rows: Hoje's panel, else the list
local function holder()
    return page == 'today' and window.today or window.list
end

local function caption(name, value)
    local row = g_ui.createWidget('MythosCaption', holder())
    row.name:setText(tr(name))
    row.value:setText(value and tr(value) or '')
    return row
end

local function cardRow(height)
    local row = g_ui.createWidget('MythosCardRow', holder())
    row:setHeight(height)
    rowCount = 0
    return row
end

local function pips(parent, lit, total, style)
    for index = 1, total do
        g_ui.createWidget(style or 'MythosPip', parent):setOn(index <= lit)
    end
end

local function openRow(id)
    local panel = modules.game_brevespanel
    if panel and panel.open then
        hide()
        panel.open(id)
    end
end

-- A prize's picture: an item of the game. What is no item (Rarity XP, Hunt
-- Points, Prey Wildcards) gets one that stands for it, drawn at its own
-- size; the bar's 16 px icons doubled looked pixelated (the owner,
-- 2026-12-03, of the Temporada: "os ícones pixelados são feios").
local ICON_ART = {
    rarity = { item = 37110 }, -- exalted core: the chests' Rarity XP already
    taskshop = { item = 22721 }, -- gold token: Hunt Points
    rates = { image = '/images/game/prey/prey_select' }, -- Prey Wildcards
}

-- a picture in a cell that holds an item and an icon (`cell.item`,
-- `cell.icon`): `view` = { item } or { icon = one of ICON_ART's keys }
local function setPicture(cell, view)
    view = view or {}
    local art = (view.item or view.image) and view or ICON_ART[view.icon or 'taskshop'] or ICON_ART.taskshop
    if art.item then
        cell.item:setVisible(true)
        cell.icon:setVisible(false)
        cell.item:setItemId(art.item)
        local count = tonumber(view.count) or 1
        if art.item == 3043 then
            -- a pile of coins, without the pile's number on it
            count = 100
        end
        cell.item:setItemCount(count)
        if cell.item.setShowCount then
            cell.item:setShowCount(art.item ~= 3043 and count > 1)
        end
    else
        cell.item:setVisible(false)
        cell.icon:setVisible(true)
        cell.icon:setImageSource(art.image)
    end
    return art.item and cell.item or cell.icon
end

-- the first week in one line: the day, and what today or tomorrow brings
-- (its seven days are on the Baús page)
local function renderWelcomeLine(w)
    local days = w.days or {}
    local total = #days
    local taken = w.taken or 0
    local nextDay = days[taken + 1]
    local status, color
    if taken >= total then
        status, color = 'semana completa!', READY
    elseif w.today then
        status, color = 'amanhã: ' .. (nextDay and nextDay.text or ''), TEXT
    elseif (w.level or 0) < (w.minLevel or 0) then
        status, color = string.format('conta a partir do level %d', w.minLevel), DIM
    else
        status, color = 'jogue 30 min hoje: ' .. (nextDay and nextDay.text or ''), RISKY
    end
    local row = g_ui.createWidget('MythosLinkRow', holder())
    row.name:setText(tr(string.format('Primeira semana: dia %d de %d', math.min(total, taken + (w.today and 0 or 1)), total)))
    row.value:setText(tr(status))
    row.value:setColor(color)
    row:setTooltip(tr(string.format('Cada dia que você joga 30 minutos (level %d ou mais) paga um prêmio, um dia por vez.\nNão precisa ser seguido. Uma vez por personagem.\nClique para ver os sete dias.', w.minLevel or 20)))
    row.onClick = function() openPage('chests') end
end

-- the height of Hoje: the window is shorter there than on the pages that
-- scroll, and the first week's line adds its own
local BASE_HEIGHT, TODAY_HEIGHT, WELCOME_HEIGHT = 600, 316, 26

local function renderToday()
    local c = state.contract
    if c then
        caption('CONTRATO DO DIA', c.done and 'fechado' or ('fecha em ' .. duration(left(c.dayEnds))))
        local row = cardRow(64)
        for _, goal in ipairs(c.goals or {}) do
            local card = g_ui.createWidget('MythosGoalChip', row)
            setPicture(card.cell, { item = GOAL_ITEM[goal.kind] or 19132 })
            card.door:setText(tr(upper(DOOR_NAMES[goal.door] or goal.door)))
            card.text:setText(tr(goal.short or goal.text))
            card:setTooltip(tr(goal.text .. '\nClique para ir.'))
            setMeter(card.meter, 140, goal.have, goal.need, goal.done and tr('feito') or string.format('%s / %s', formatNumber(goal.have), formatNumber(goal.need)))
            if goal.done then
                card.door:setColor(READY)
            end
            card.onClick = function() openRow(GOAL_ROW[goal.kind] or 'rates') end
        end
        -- the day's chest at the end of the row
        local chest = g_ui.createWidget('MythosDayChest', row)
        local reward = c.chest or {}
        chest.chest:setItemId(reward.item or CHEST_ITEM)
        chest.title:setText(tr('BAÚ DO DIA'))
        pips(chest.streak, c.streak or 0, c.streakMax or 5, 'MythosSmallPip')
        local lines = { 'Feche os três objetivos e o baú é seu.' }
        if reward.text then
            lines[#lines + 1] = reward.text
        end
        lines[#lines + 1] = 'Cada dia seguido soma 1 Hunt Point, até 5. Um dia sem jogar não zera a sequência.'
        if (c.kept or 0) > 0 then
            lines[#lines + 1] = string.format('Contratos guardados: %d de %d (os dias que terminaram abertos).', c.kept, c.keep or 2)
        end
        chest:setTooltip(tr(table.concat(lines, '\n')))
        if c.done and (c.kept or 0) > 0 then
            chest.state:setVisible(false)
            chest.next:setVisible(true)
            chest.next:setText(tr(string.format('Abrir guardado (%d)', c.kept)))
            chest.next.onClick = function() send({ action = 'contract_next' }) end
        elseif c.done then
            chest.state:setText(tr('recebido'))
            chest.state:setColor(READY)
        else
            chest.state:setText(tr(reward.short or 'feche os 3'))
        end

        -- the vault: what is there to pick, else what the week is opening
        local picking = not c.vaultTaken and #(c.vault or {}) > 0
        caption('COFRE DA SEMANA', picking and 'escolha um prêmio' or ('a semana vira em ' .. duration(left(c.weekEnds))))
        row = cardRow(84)
        local week = g_ui.createWidget('MythosWeekCard', row)
        local most = 5
        for _, step in ipairs(c.vaultSteps or {}) do
            most = math.max(most, step.contracts)
        end
        week.count:setText(tostring(c.weekCount or 0))
        week.title:setText(tr((c.weekCount or 0) == 1 and 'contrato na semana' or 'contratos na semana'))
        pips(week.pips, c.weekCount or 0, most)
        week.hint:setText(tr(picking and 'O cofre fecha na virada.' or 'Mais contratos, mais opções.'))
        for index = 1, 3 do
            local slot = g_ui.createWidget('MythosVaultSlot', row)
            local option = picking and c.vault[index]
            local step = (c.vaultSteps or {})[index]
            if option then
                setPicture(slot.cell, option)
                slot.text:setText(tr(option.text))
                slot.lock:setVisible(false)
                slot.pick:setVisible(true)
                slot.pick:setText(tr('Escolher'))
                slot.pick.onClick = function() send({ action = 'vault', pick = index }) end
            else
                local open = step and (c.weekCount or 0) >= step.contracts
                slot.cell.item:setItemId(CHEST_ITEM)
                slot.cell.item:setOpacity(open and 1 or 0.3)
                slot.text:setText(tr(string.format('Opção %d', index)))
                slot.text:setColor(open and TEXT or DIM)
                if picking then
                    slot.lock:setText(tr('vazia desta vez'))
                elseif step then
                    slot.lock:setText(tr(open and 'garantida' or string.format('com %d contrato%s', step.contracts, step.contracts > 1 and 's' or '')))
                    slot.lock:setColor(open and READY or DIM)
                end
            end
        end
    end
    if state.welcome then
        renderWelcomeLine(state.welcome)
    end
end

-- Conquistas: what the character has done for good (the owner, 2026-12-03,
-- found the Carreira "estranho"; its level path went to Baús, the next
-- milestone being the next chest)
local function renderFeats()
    caption('TROFÉUS')
    local row = cardRow(112)
    local parts = { 'Outfit', '1° add-on', '2° add-on' }
    for _, trophy in ipairs(state.trophies or {}) do
        local card = g_ui.createWidget('MythosTrophyCard', row)
        local player = g_game.getLocalPlayer()
        local mine = player and player:getOutfit() or {}
        -- the outfit in the character's own colours, with the addons earned
        card.cell.creature:setOutfit({ type = trophy.lookType, head = mine.head or 0, body = mine.body or 0, legs = mine.legs or 0, feet = mine.feet or 0, addons = trophy.owned >= 3 and 3 or (trophy.owned == 2 and 1 or 0) })
        if trophy.owned == 0 then
            card.cell.creature:setOpacity(0.45)
        end
        card.name:setText(tr(string.format('%s: %s', trophy.name, trophy.outfit)))
        pips(card.pips, trophy.owned, 3)
        card.pieces:setText(tr(string.format('%d de 3 peças', trophy.owned)))
        card.bonus:setText(tr(trophy.bonus))
        card.bonus:setColor(trophy.owned >= 3 and READY or DIM)
        local nextPiece
        for index, piece in ipairs(trophy.pieces or {}) do
            if not piece.done and not nextPiece then
                nextPiece = { index = index, piece = piece }
            end
        end
        if nextPiece then
            card.gain:setText(tr((nextPiece.piece.text:gsub('^%l', string.upper))))
            setMeter(card.meter, 200, nextPiece.piece.have, nextPiece.piece.need, string.format('%d / %d', nextPiece.piece.have, nextPiece.piece.need))
        else
            card.gain:setText(tr('Troféu completo'))
            card.gain:setColor(READY)
            setMeter(card.meter, 200, 1, 1, tr('completo'))
        end
        local lines = { string.format('%s (outfit %s)', trophy.name, trophy.outfit) }
        for index, piece in ipairs(trophy.pieces or {}) do
            lines[#lines + 1] = string.format('%s: %s%s', parts[index] or '?', piece.text, piece.done and ' (conquistado)' or '')
        end
        lines[#lines + 1] = string.format('Completo: %s, com qualquer outfit vestido.', trophy.bonus)
        card:setTooltip(tr(table.concat(lines, '\n')))
    end

    local seals = state.seals
    if seals then
        local by = seals.byLevel or {}
        local cap = caption('SELOS DE MONSTRO', string.format('%d selos', seals.total or 0))
        cap:setTooltip(tr('Cada task feita dá o selo do monstro: +1% de dano contra ele por dificuldade (Normal, Difícil, Insano), para sempre. No nível 3, +3% de loot.'))
        if (seals.total or 0) == 0 then
            note('Complete a task de um monstro para ganhar o selo dele.', 1)
        end
        local sealRow
        for index, seal in ipairs(seals.list or {}) do
            if index > 30 then
                break
            end
            if (index - 1) % 10 == 0 then
                sealRow = cardRow(62)
                sealRow:getLayout():setSpacing(3)
            end
            local cell = g_ui.createWidget('MythosSealCell', sealRow)
            if seal.outfit and (seal.outfit.type or 0) > 0 then
                cell.creature:setOutfit(seal.outfit)
            end
            for level = 1, 3 do
                g_ui.createWidget('MythosSmallPip', cell.pips):setOn(level <= seal.level)
            end
            cell:setTooltip(tr(string.format('%s\nSelo nível %d: +%d%% de dano%s', seal.name, seal.level, seal.level, seal.level >= 3 and ' e +3% de loot' or '')))
        end
    end

    local records = state.records
    if records and (records.total or 0) > 0 then
        caption('RECORDES DE BOSS', string.format('%d', records.total or 0))
        for _, record in ipairs(records.list or {}) do
            local week = record.weekSeconds and string.format('   semana: %s (%s)', clock(record.weekSeconds), record.weekName or '?') or ''
            line(string.format('%s (%s)', (record.boss:gsub('(%a)([%w\']*)', function(first, rest) return first:upper() .. rest end)), DIFF_NAMES[record.difficulty] or record.difficulty), clock(record.seconds) .. week, record.weekSeconds and record.seconds <= record.weekSeconds and READY or nil)
        end
    end
end

local TRACK_PICTURE = {
    fortuna = { item = 3043 },
    sabedoria = { item = 9173 },
    faro = { image = ICONS .. 'rarity' },
    forja = { image = ICONS .. 'bonus' },
}

local function renderMaestria()
    local m = state.maestria
    if not m then
        return
    end
    local cap = caption('MAESTRIA', string.format('seu gold: %s    investido: %s', shortNumber(m.gold), shortNumber(m.spent)))
    cap:setTooltip(tr('Quatro trilhas de dez graus. Cada grau é um bônus pequeno para sempre, pago com gold.\nNenhum deles é dano: o que dá força é caçar.'))
    local row
    for index, track in ipairs(m.tracks or {}) do
        if (index - 1) % 2 == 0 then
            row = cardRow(150)
        end
        local card = g_ui.createWidget('MythosTrackCard', row)
        setPicture(card.cell, TRACK_PICTURE[track.key])
        card.name:setText(tr(track.name))
        card.rank:setText(tr(string.format('grau %d de %d', track.rank, track.max)))
        pips(card.pips, track.rank, track.max)
        card.bonus:setText(tr(track.rank > 0 and ('Agora: ' .. track.bonus) or 'Sem bônus ainda'))
        card.bonus:setColor(track.rank > 0 and READY or DIM)
        local nextRank = track.next
        if not nextRank then
            card.gain:setText('')
            card.level:setText(tr('Trilha completa'))
            card.level:setColor(READY)
            card.buy:setVisible(false)
        else
            -- what the next rank gives, so a track with no rank says what it is
            card.gain:setText(tr(string.format('Grau %d: %s', track.rank + 1, nextRank.bonus)))
            local hasLevel = (m.level or 0) >= nextRank.level
            local hasDeed = nextRank.deedHave >= nextRank.deedNeed
            local hasGold = (m.gold or 0) >= nextRank.price
            card.level:setText(tr(string.format('level %d', nextRank.level)))
            card.level:setColor(hasLevel and READY or LOCKED)
            card.deed:setText(tr(string.format('%s de %s %s', formatNumber(nextRank.deedHave), formatNumber(nextRank.deedNeed), nextRank.deedShort or nextRank.deedText or '')))
            card.deed:setColor(hasDeed and READY or LOCKED)
            card.buy:setText(tr(string.format('Grau %d por %s', track.rank + 1, shortNumber(nextRank.price))))
            card.buy:setEnabled(hasLevel and hasDeed and hasGold)
            card.buy.onClick = function() send({ action = 'maestria', track = track.key }) end
            card:setTooltip(tr(string.format('%s, grau %d: %s\nPede level %d e %s de %s.\nPreço: %s gold.', track.name, track.rank + 1, nextRank.bonus, nextRank.level, formatNumber(nextRank.deedNeed), nextRank.deedText, formatNumber(nextRank.price))))
        end
    end
end

local function renderSeason()
    local s = state.season
    if not s then
        return
    end
    local month = MONTHS[(tonumber(s.month) or 0) % 100] or ''
    local cap = caption('TEMPORADA DE ' .. upper(month), 'termina em ' .. duration(left(s.ends)))
    cap:setTooltip(tr('Tudo dá XP de temporada, e caçar dá mais: kills do seu level, Hunt Points ganhos,\ncontrato do dia, bosses, War Room e horas online.'))
    local level = s.level or 0
    local row = cardRow(52)
    local card = g_ui.createWidget('MythosSummaryCard', row)
    card.big:setText(tr(string.format('Nível %d', level)))
    if level >= (s.levels or 30) then
        card.text:setText(tr('temporada completa'))
        setMeter(card.meter, 250, 1, 1, '')
    else
        local into = (s.xp or 0) - level * (s.perLevel or 1)
        card.text:setText(tr(string.format('próximo nível: %s de %s XP', formatNumber(into), formatNumber(s.perLevel))))
        setMeter(card.meter, 250, into, s.perLevel, '')
    end
    -- behind the pace of the month: the season XP is multiplied
    if s.catchUp then
        local catch = caption(string.format('RECUPERAÇÃO: XP DE TEMPORADA x%d', s.catchUp), string.format('até alcançar o nível %d', s.pace or 0))
        catch.name:setColor(READY)
        catch:setTooltip(tr(string.format('Quem está atrás do ritmo do mês ganha %d vezes a XP de temporada até alcançá-lo.\nDá para completar a temporada mesmo começando no meio do mês.', s.catchUp)))
    end
    -- what waits to be taken, what was taken, and what the VIP's line holds
    local list = s.list or {}
    local freeTaken, vipTaken, waiting, vipReached = 0, 0, 0, 0
    for _, entry in ipairs(list) do
        local reached = entry.level <= level
        freeTaken = freeTaken + (entry.freeTaken and 1 or 0)
        vipTaken = vipTaken + (entry.vipTaken and 1 or 0)
        if reached and not entry.freeTaken then
            waiting = waiting + 1
        end
        if reached and not entry.vipTaken then
            vipReached = vipReached + 1
            if s.isVip then
                waiting = waiting + 1
            end
        end
    end
    if waiting > 0 then
        card.button:setVisible(true)
        card.button:setText(tr(waiting == 1 and 'Pegar 1 prêmio' or string.format('Pegar %d prêmios', waiting)))
        card.button.onClick = function() send({ action = 'season_claim' }) end
    end
    local vipText
    if s.isVip then
        vipText = string.format('VIP: %d de %d pegos', vipTaken, #list)
    elseif vipReached > 0 then
        vipText = string.format('com Mythos VIP: mais %d %s agora', vipReached, vipReached == 1 and 'prêmio' or 'prêmios')
    else
        vipText = 'com Mythos VIP: um prêmio a mais por nível'
    end
    local legend = caption(string.format('PRÊMIOS: %d DE %d PEGOS', freeTaken, #list), vipText)
    legend.value:setColor(s.isVip and TEXT or '#e8c77a')
    legend:setTooltip(tr('Marcado: prêmio já pego.\nBorda verde: nível alcançado, pronto para pegar.\nCadeado: prêmio da linha VIP, só para quem tem Mythos VIP.'))

    local function prize(parent, entry, view, text, taken, reached, locked)
        local cell = g_ui.createWidget('MythosSeasonPrize', parent)
        local picture = setPicture(cell, view)
        local status
        if locked then
            -- (seen well enough to want it: it is what the VIP gives more)
            cell.lock:setVisible(true)
            picture:setOpacity(0.65)
            status = 'só com Mythos VIP'
        elseif taken then
            cell.tick:setVisible(true)
            picture:setOpacity(0.45)
            status = 'já pego'
        elseif reached then
            cell:setOn(true)
            status = 'pronto para pegar'
        else
            picture:setOpacity(0.8)
            status = string.format('no nível %d', entry.level)
        end
        cell:setTooltip(tr(string.format('%s\n%s', text or '', status)))
    end

    local block
    for index, entry in ipairs(list) do
        if (index - 1) % 10 == 0 then
            block = g_ui.createWidget('MythosSeasonBlock', cardRow(94))
            block.vipName:setColor(s.isVip and '#e8c77a' or DIM)
            block.vipIcon:setOpacity(s.isVip and 1 or 0.5)
        end
        local reached = entry.level <= level
        prize(block.free, entry, entry.freeView, entry.free, entry.freeTaken, reached, false)
        local step = g_ui.createWidget('MythosSeasonStep', block.steps)
        step.number:setText(tostring(entry.level))
        step.rail:setOn(reached)
        step.number:setColor(reached and READY or (entry.level == level + 1 and BRIGHT or DIM))
        prize(block.vip, entry, entry.vipView, entry.vip, entry.vipTaken, reached, not s.isVip)
    end
end

-- ------------------------------------------------------------------ Baús

-- The chests the character earned (the server's scripts/mythos/chests.lua):
-- the server rolls and records the prize, then sends the strip of prizes
-- and where it stops ("chestResult"); the strip slides here and slows down
-- until the prize is under the mark, as the Tasks shop's chests do (the
-- owner, 2026-11-30: "tipo do CS"), and the server gives the prize when it
-- stops (PrizeReel.ended(pid); the owner, 2026-12-06: no spoiler). The slide decides nothing: another page,
-- the window closing or "Pular" only end it sooner. The cells are made once
-- and moved as one (the strip's margin); the page is not redrawn while it
-- slides (`reel.rolling`).

-- the tiers of the prizes, in the grades' colours of the rarity windows
local TIER_COLORS = { '#c0c0c0', '#63c08a', '#4f8fe8', '#af78ea', '#e2a443', '#e8e4ff' }
local CELL, CELL_GAP = 46, 4
local REEL_MS, REEL_FRAME_MS = 5200, 25
local reel = { rolling = false, waiting = false }
local chosenTier
-- the odds by grade show only when asked (the owner, 2026-12-03: "muita
-- informação"); the luck line says the risk all the time
local showOdds = false

local function chanceText(value)
    local text = string.format('%.1f', tonumber(value) or 0)
    text = text:gsub('%.0$', '')
    text = text:gsub('%.', ',')
    return text .. '%'
end

local function reelParts()
    local p = window.chestsPage
    return p.reel, p.reel.strip, p.reel.marker, p.openRow.result
end

-- a cell of the strip: the prize's picture and its tier's colour
local function fillCell(cell, itemId, icon, tier)
    local hasItem = (tonumber(itemId) or 0) > 0
    cell.item:setVisible(hasItem)
    cell.icon:setVisible(not hasItem)
    if not hasItem and icon ~= 'wildcards' then
        -- Hunt Points: the gold token, as on the other pages (ICON_ART)
        itemId, hasItem = ICON_ART.taskshop.item, true
        cell.item:setVisible(true)
        cell.icon:setVisible(false)
    end
    if hasItem then
        cell.item:setItemId(itemId)
    else
        cell.icon:setImageSource(ICON_ART.rates.image)
    end
    cell.bar:setBackgroundColor(TIER_COLORS[tonumber(tier) or 1] or TIER_COLORS[1])
    cell:setBorderColor('#272727')
end

local function stripCells(count)
    local _, strip = reelParts()
    while strip:getChildCount() < count do
        g_ui.createWidget('MythosReelCell', strip)
    end
    local cells = strip:getChildren()
    for index, cell in ipairs(cells) do
        cell:setVisible(index <= count)
    end
    strip:setWidth(count * (CELL + CELL_GAP))
    return cells
end

local function stopReelEvents()
    if reel.event then
        removeEvent(reel.event)
        reel.event = nil
    end
    if reel.waitEvent then
        removeEvent(reel.waitEvent)
        reel.waitEvent = nil
    end
end

local renderChests

-- the strip stops on the prize, now
local function finishReel()
    if not reel.rolling then
        return
    end
    reel.rolling = false
    stopReelEvents()
    local data = reel.data
    reel.result = data
    -- the server gives the prize now (gamelib prizereel.lua)
    if data and PrizeReel and PrizeReel.ended then
        PrizeReel.ended(data.pid)
    end
    if window and data then
        local _, strip, _, result = reelParts()
        strip:setMarginLeft(-math.floor(reel.target + 0.5))
        local color = TIER_COLORS[tonumber(data.prize.tier) or 1] or TIER_COLORS[1]
        local cell = strip:getChildren()[data.stop]
        if cell then
            cell:setBorderColor(color)
        end
        result:setColor(data.prize.dud and RISKY or color)
        result:setText(tr(data.text or data.prize.label or ''))
        if MythosSound and MythosSound.event then
            local tier = tonumber(data.prize.tier) or 1
            if tier >= 6 and MythosSound.play then
                MythosSound.play('bell', 0.9)
            end
            MythosSound.event(tier >= 4 and 'win' or 'plain', 0)
        end
    end
    -- the state that came while it slid
    if window and window:isVisible() and page == 'chests' then
        renderChests()
    end
end

local function stepReel()
    if not reel.rolling or not window then
        return
    end
    local box, strip = reelParts()
    local t = math.min(1, (g_clock.millis() - reel.startedAt) / REEL_MS)
    -- fast at first, then slower and slower
    local offset = math.floor(reel.target * (1 - (1 - t) ^ 4) + 0.5)
    strip:setMarginLeft(-offset)
    local under = math.floor((offset + box:getWidth() / 2) / (CELL + CELL_GAP))
    if under ~= reel.lastCell then
        reel.lastCell = under
        local now = g_clock.millis()
        if now - reel.lastTick >= 70 and MythosSound and MythosSound.play then
            reel.lastTick = now
            MythosSound.play('tick', 0.35)
        end
    end
    if t >= 1 then
        finishReel()
    end
end

local function startReel(data)
    local box, strip, marker, result = reelParts()
    local cells = stripCells(#data.strip)
    for index, cell in ipairs(data.strip) do
        fillCell(cells[index], cell.i, cell.c, cell.t)
        cells[index]:setTooltip('')
    end
    marker:setVisible(true)
    result:setText('')
    -- the prize's cell under the mark, a little off its middle
    local middle = (data.stop - 1) * (CELL + CELL_GAP) + CELL / 2 + math.random(-15, 15)
    reel.target = math.max(0, middle - box:getWidth() / 2)
    reel.data, reel.result = data, nil
    reel.startedAt, reel.lastCell, reel.lastTick = g_clock.millis(), 0, 0
    reel.rolling = true
    reel.waiting = false
    strip:setMarginLeft(0)
    stopReelEvents()
    reel.event = cycleEvent(stepReel, REEL_FRAME_MS)
    local button = window.chestsPage.openRow.open
    button:setText(tr('Pular'))
    button:setEnabled(true)
end

local function openChest(tier, safe)
    if reel.rolling then
        -- the button reads "Pular"; the second click of a double click on
        -- "Abrir" is not a skip
        if g_clock.millis() - (reel.sentAt or 0) >= 700 then
            finishReel()
        end
        return
    end
    if reel.waiting then
        return
    end
    reel.waiting, reel.result = true, nil
    reel.sentAt = g_clock.millis()
    local button = window.chestsPage.openRow.open
    button:setEnabled(false)
    button:setText(tr('Abrindo...'))
    -- `safe`: the page said here is safe; the server refuses if it is not
    -- any more (the player walked out of the protection zone since)
    send({ action = 'chest_open', tier = tier, safe = safe and 1 or nil })
    reel.waitEvent = scheduleEvent(function()
        reel.waitEvent = nil
        if reel.waiting then
            reel.waiting = false
            if window and window:isVisible() and page == 'chests' then
                renderChests()
            end
        end
    end, 6000)
end

local SHELTER_TEXT = {
    pz = 'Zona de proteção: abrir aqui é seguro.',
    boss = 'Na arena de um boss não há Mímico.',
    event = 'Num evento não há Mímico.',
    war = 'Na War Room não há Mímico.',
}

-- one tier as the strip draws it at rest: what it holds, the best first
local function restStrip(view)
    local _, strip, marker, result = reelParts()
    local prizes = view and view.prizes or {}
    local cells = stripCells(#prizes)
    for index = 1, #prizes do
        local prize = prizes[#prizes + 1 - index]
        fillCell(cells[index], prize.item, prize.icon, prize.tier)
        cells[index]:setTooltip(tr(tostring(prize.label) .. ' (' .. chanceText(prize.chance) .. ')'))
    end
    strip:setMarginLeft(4)
    marker:setVisible(false)
    if not reel.result then
        result:setText('')
    end
end

local function aheadRow(parent, line, tiers)
    local row = g_ui.createWidget('MythosAheadRow', parent)
    local tierView = line.tier and tiers[line.tier]
    if tierView then
        row.chest:setItemId(tierView.item)
    else
        row.chest:setItemId(CHEST_ITEM)
        row.chest:setOpacity(0.35)
    end
    row.title:setText(tr(line.title or ''))
    row.text:setText(tr(line.text or ''))
    row.text:setColor(line.done and READY or TEXT)
    local tip = line.tip or ''
    if tierView then
        tip = (tip ~= '' and (tip .. '\n') or '') .. 'Dá: ' .. tierView.name
    end
    row:setTooltip(tr(tip))
    local steps = line.steps or {}
    if line.need and #steps <= 4 then
        setMeter(row.meter, 140, line.have, line.need, '', line.done and '#4f9e36' or nil)
    else
        row.meter:setVisible(false)
    end
    if line.days then
        -- the first week's seven days take the room of the meter too
        row.steps:setWidth(7 * 47)
        row.title:setWidth(190)
        row.text:setWidth(190)
    end
    for _, step in ipairs(steps) do
        local box = g_ui.createWidget('MythosAheadStep', row.steps)
        local stepTier = step.tier and tiers[step.tier]
        if stepTier then
            box.item:setItemId(stepTier.item)
        elseif step.item or step.icon then
            setPicture(box, step)
        elseif step.kind then
            -- a goal of the day's contract: its picture on Hoje, and room
            -- for the door's name ("Desafiar")
            setPicture(box, { item = GOAL_ITEM[step.kind] or 19132 })
            box:setWidth(50)
        else
            box.item:setVisible(false)
        end
        box.label:setText(tr(step.now or step.label or ''))
        if step.done then
            box:setOn(true)
            box.label:setColor(READY)
            box.item:setOpacity(0.5)
        elseif step.now then
            box.label:setColor(step.now == 'hoje' and RISKY or BRIGHT)
        end
        box:setTooltip(tr((step.tip or step.label or '') .. (step.done and '\n(feito)' or '')))
    end
    return row
end

renderChests = function()
    local p = window.chestsPage
    local c = state.chests
    if not c then
        return
    end
    if reel.rolling then
        -- (drawn again when the strip stops)
        return
    end
    local tiers, byKey = c.tiers or {}, {}
    for _, view in ipairs(tiers) do
        byKey[view.key] = view
    end
    local counts = c.counts or {}
    local total = 0
    for _, view in ipairs(tiers) do
        total = total + (counts[view.key] or 0)
    end
    -- the last chest of a tier just opened: its tier stays chosen, so its
    -- prize stays on the line under the strip
    local justOpened = reel.result and reel.result.tier == chosenTier
    if not chosenTier or not byKey[chosenTier] or ((counts[chosenTier] or 0) == 0 and total > 0 and not justOpened) then
        chosenTier = nil
        for _, view in ipairs(tiers) do
            if not chosenTier and (counts[view.key] or 0) > 0 then
                chosenTier = view.key
            end
        end
        chosenTier = chosenTier or 'wood'
    end
    local chosen = byKey[chosenTier]

    p.mineCaption.name:setText(tr('SEUS BAÚS'))
    p.mineCaption.value:setText(tr(total == 0 and 'nenhum para abrir' or (total == 1 and '1 para abrir' or string.format('%d para abrir', total))))

    -- one card a tier, the chosen one lit
    p.tierRow:destroyChildren()
    for _, view in ipairs(tiers) do
        local card = g_ui.createWidget('MythosTierCard', p.tierRow)
        local count = counts[view.key] or 0
        card.cell.item:setItemId(view.item)
        card.cell.item:setOpacity(count > 0 and 1 or 0.4)
        -- (the caption says they are chests: "Madeira", not "Baú de Madeira")
        card.name:setText(tr((view.name:gsub('^Baú de ', ''):gsub('^Baú ', ''))))
        card.name:setColor(count > 0 and BRIGHT or DIM)
        -- the source of the one that opens next
        local source
        for _, chest in ipairs(c.list or {}) do
            if chest.tier == view.key and not source then
                source = chest.source
            end
        end
        card.count:setText(tr(count == 0 and 'nenhum' or (count == 1 and '1 para abrir' or string.format('%d para abrir', count))))
        card.count:setColor(count > 0 and READY or DIM)
        card:setOn(view.key == chosenTier)
        card:setTooltip(tr(string.format('%s: vale em média %d Hunt Points.%s', view.name, view.value or 0, source and ('\nO próximo veio de: ' .. source) or '')))
        card.onClick = function()
            if reel.rolling then
                return
            end
            chosenTier = view.key
            reel.result = nil
            renderChests()
        end
    end

    if not reel.result or reel.result.tier ~= chosenTier then
        reel.result = nil
        restStrip(chosen)
        -- where the one that opens next came from
        for _, chest in ipairs(c.list or {}) do
            if chest.tier == chosenTier then
                p.openRow.result:setColor(DIM)
                p.openRow.result:setText(tr(string.format('%s: %s%s', chosen and chosen.name or '', chest.source or '', chest.safe and ' (seguro)' or '')))
                break
            end
        end
    end

    -- the luck, said before the button
    local luck
    if c.fight then
        luck = { string.format('Um Mímico está acordado: vença-o em %s e o baú sobe um nível.', clock(left(c.fight.left))), LOCKED }
    elseif c.shelter then
        luck = { string.format('%s Chance de Poeira (um pouco de gold): %d%%.', SHELTER_TEXT[c.shelter] or SHELTER_TEXT.pz, c.dud or 0), READY }
    else
        luck = { string.format('Fora da proteção: %d%% de Mímico (vença: o baú sobe um nível; morra: ele se perde). Poeira: %d%%.', c.mimic or 0, c.dud or 0), RISKY }
    end
    local luckLabel = p.luck
    luckLabel:setText(tr(luck[1]))
    luckLabel:setColor(luck[2])
    luckLabel:setTooltip(tr('Abrir numa zona de proteção é sempre seguro.\nFora dela, o baú pode ser um Mímico: um monstro raro do seu level acorda ao seu lado.\nVença-o (alguém pode ajudar) e o baú volta um nível melhor; se você morrer, ele se perde;\nse o Mímico for embora, o baú volta fechado.'))

    local count = counts[chosenTier] or 0
    local button = p.openRow.open
    if reel.waiting then
        button:setText(tr('Abrindo...'))
        button:setEnabled(false)
    else
        button:setText(tr(count > 0 and ('Abrir ' .. (chosen and chosen.name or '')) or 'Nenhum para abrir'))
        button:setEnabled(count > 0 and not c.fight)
    end
    local safe = c.shelter ~= nil
    button.onClick = function()
        openChest(chosenTier, safe)
    end

    -- the odds of the chosen tier, one line a grade (the shop's)
    p.odds:destroyChildren()
    for _, tier in ipairs(chosen and chosen.tiers or {}) do
        local parts = {}
        for _, prize in ipairs(chosen.prizes) do
            if prize.tier == tier.tier then
                parts[#parts + 1] = tostring(prize.label) .. ' ' .. chanceText(prize.chance)
            end
        end
        local label = g_ui.createWidget('MythosOddsLine', p.odds)
        label:setColor(TIER_COLORS[tier.tier] or TIER_COLORS[1])
        label:setText(tr(tostring(tier.name) .. ' ' .. chanceText(tier.chance) .. ': ' .. table.concat(parts, ', ')))
        label:setTooltip(label:getText())
    end
    p.odds:setHeight(8 + 14 * math.max(1, #(chosen and chosen.tiers or {})))
    p.odds:setVisible(showOdds)
    local toggle = p.openRow.oddsToggle
    toggle:setText(tr(showOdds and 'esconder chances' or 'ver chances'))
    toggle:setTooltip(tr(string.format('O que pode sair de um %s e a chance de cada prêmio.', chosen and chosen.name or 'baú')))
    toggle.onClick = function()
        showOdds = not showOdds
        if not reel.rolling then
            renderChests()
        else
            p.odds:setVisible(showOdds)
            toggle:setText(tr(showOdds and 'esconder chances' or 'ver chances'))
        end
    end

    -- what gives the next chests
    p.aheadCaption.name:setText(tr('PRÓXIMOS BAÚS'))
    p.aheadCaption.value:setText('')
    p.ahead:destroyChildren()
    local rows = 0
    for _, line in ipairs(c.ahead or {}) do
        aheadRow(p.ahead, line, byKey)
        rows = rows + 1
    end
    p.ahead:setHeight(math.max(0, rows * 44 - 4))
end

-- the server's answer to "Abrir": the strip
local function onChestResult(data)
    if not window or not data.strip or not data.stop then
        -- no strip to show: the server gives it now
        if PrizeReel and PrizeReel.ended then
            PrizeReel.ended(data.pid)
        end
        return
    end
    if page ~= 'chests' then
        openPage('chests')
    end
    chosenTier = data.tier or chosenTier
    startReel(data)
end

local RENDER = { today = renderToday, chests = function() renderChests() end, feats = renderFeats, maestria = renderMaestria, season = renderSeason }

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
    window.today:destroyChildren()
    -- Hoje and Baús are panels of their own; the other pages are a list
    local cards = page == 'today' and state ~= nil
    local chests = page == 'chests' and state ~= nil
    window:setHeight(cards and (TODAY_HEIGHT + (state.welcome and WELCOME_HEIGHT or 0)) or BASE_HEIGHT)
    window.today:setVisible(cards)
    window.chestsPage:setVisible(chests)
    window.list:setVisible(not cards and not chests)
    window.listScroll:setVisible(not cards and not chests)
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
    local chests = (trackerData and trackerData.chests) or (state and state.tracker and state.tracker.chests) or 0
    if contract and (contract.total or 0) > 0 then
        if contract.closed and chests > 0 then
            -- the day is done and chests wait on the Baús page
            panel.setFeatureState('mythos', chests == 1 and tr('1 baú') or tr(string.format('%d baús', chests)), READY)
        elseif contract.closed then
            panel.setFeatureState('mythos', 'OK', READY)
        else
            panel.setFeatureState('mythos', string.format('%d/%d', contract.done or 0, contract.total), (contract.done or 0) > 0 and RISKY or nil)
        end
    end
end

---For the bar (game_brevespanel): the day's contract and the chests that
---wait, { done, total, closed, chests }, or nil before the server said.
function summary()
    local data = trackerData or (state and state.tracker)
    if not data then
        return nil
    end
    local contract = data.contract or {}
    return { done = contract.done or 0, total = contract.total or 0, closed = contract.closed or false, chests = data.chests or 0 }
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
    -- the task's tracker goes under this box: it may have been drawn first,
    -- at the top, and this box over it
    -- (a moment later: the box takes its height from its lines)
    addEvent(function()
        local tasks = modules.game_hunttasks
        if tasks and tasks.refreshTracker then
            tasks.refreshTracker()
        end
    end)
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
    if reel.waiting and not data.ok then
        -- the chest did not open (a Mímico, a refusal): the button again
        reel.waiting = false
        if reel.waitEvent then
            removeEvent(reel.waitEvent)
            reel.waitEvent = nil
        end
    end
    if data.ok and MythosSound and MythosSound.play then
        MythosSound.play('plain', 0.6)
    end
end

handlers.chestResult = onChestResult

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
            elseif data.kind == 'chest' or data.kind == 'mimic' or data.kind == 'level' or data.kind == 'presence' or data.kind == 'welcome' then
                openPage('chests')
            elseif data.kind == 'season' then
                openPage('season')
            elseif data.kind == 'seal' or data.kind == 'trophy' then
                openPage('feats')
            else
                openPage('today')
            end
        end)
    end
    if MythosSound and MythosSound.event then
        MythosSound.event((data.kind == 'trophy' or data.kind == 'vault' or data.kind == 'welcome' or data.kind == 'mimic') and 'win' or 'plain')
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
-- rebuild the list for nothing, every 30 s is what they need; the Baús page
-- every 5 s (whether the character stands in a protection zone is said
-- before its button)
local ticks = 0

local function tick()
    ticks = ticks + 1
    if window and window:isVisible() and state and not reel.rolling and (page == 'chests' or ticks % 6 == 0) then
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
        tickEvent = cycleEvent(tick, 5000)
    end
    render()
    send({ action = 'state' })
end

function hide()
    if not window then
        return
    end
    -- (a strip that slides stops: its prize is given now)
    finishReel()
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
    reel.waiting, reel.result, chosenTier = false, nil, nil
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
