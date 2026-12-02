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

-- capitals of a UTF-8 text, accents included: string.upper alone leaves
-- "CAçAR" and "MARçO"
local function upper(text)
    return (tostring(text):upper():gsub('\195([\160-\182\184-\190])', function(low)
        return '\195' .. string.char(low:byte() - 32)
    end))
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

-- ------------------------------------------------------------------ Hoje

local ICONS = '/game_brevespanel/images/'
-- a goal's picture and where a click on its card goes (a row of the bar)
local GOAL_ICON = { task = 'tasks', hardtask = 'tasks', kills = 'teleport', rare = 'rarity', boss = 'bosses', hardboss = 'bosses', grow = 'bonus' }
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

local function pips(parent, lit, total)
    for index = 1, total do
        g_ui.createWidget('MythosPip', parent):setOn(index <= lit)
    end
end

local function openRow(id)
    local panel = modules.game_brevespanel
    if panel and panel.open then
        hide()
        panel.open(id)
    end
end

-- the first week of an account: seven days played, a prize each, what
-- tomorrow brings in sight (scripts/mythos/welcome.lua)
local function renderWelcome(w)
    local days = w.days or {}
    local total = #days
    local nextDay = days[(w.taken or 0) + 1]
    local status, statusColor
    if (w.taken or 0) >= total then
        status, statusColor = 'semana completa!', READY
    elseif w.today then
        status, statusColor = 'amanhã: ' .. (nextDay and nextDay.text or ''), BRIGHT
    elseif (w.level or 0) < (w.minLevel or 0) then
        status, statusColor = string.format('conta a partir do level %d', w.minLevel), DIM
    else
        status, statusColor = string.format('jogue 30 min hoje para pegar o dia %d', (w.taken or 0) + 1), RISKY
    end
    local cap = caption(string.format('PRIMEIRA SEMANA: %d DE %d DIAS', w.taken or 0, total), status)
    cap.value:setColor(statusColor)
    cap:setTooltip(tr(string.format('Cada dia que você joga 30 minutos (com um personagem level %d ou mais) paga um prêmio, um dia por vez.\nNão precisa ser seguido. Uma vez por conta; os itens vêm presos ao personagem.', w.minLevel or 20)))
    local row = cardRow(44)
    for index, day in ipairs(days) do
        local box = g_ui.createWidget('MythosDayBox', row)
        if day.item then
            box.cell.item:setItemId(day.item)
            if day.count then
                box.cell.item:setItemCount(day.count)
            end
        else
            box.cell.item:setVisible(false)
            box.cell.icon:setVisible(true)
            box.cell.icon:setImageSource(ICONS .. (day.icon or 'taskshop'))
        end
        box.title:setText(tr(string.format('Dia %d', index)))
        local picture = day.item and box.cell.item or box.cell.icon
        local label
        if day.done then
            picture:setOpacity(0.45)
            box.title:setColor(READY)
            label = 'pego'
            box.value:setColor(READY)
            if w.today and index == w.taken then
                box:setOn(true)
            end
        elseif index == (w.taken or 0) + 1 then
            label = w.today and 'amanhã' or 'hoje'
            box.value:setColor(w.today and BRIGHT or RISKY)
            box.title:setColor(BRIGHT)
        else
            picture:setOpacity(0.7)
            box.title:setColor(DIM)
            label = ''
        end
        box.value:setText(tr(label))
        box:setTooltip(tr(string.format('Dia %d: %s', index, day.text or '')))
    end
end

-- the window's height: the first week's row is extra, while it shows
local BASE_HEIGHT, WELCOME_HEIGHT = 616, 68

local function renderToday()
    if state.welcome then
        renderWelcome(state.welcome)
    end
    local c = state.contract
    if c then
        caption('CONTRATO DO DIA', c.done and 'fechado' or ('fecha em ' .. duration(left(c.dayEnds))))
        local row = cardRow(130)
        for _, goal in ipairs(c.goals or {}) do
            local card = g_ui.createWidget('MythosGoalCard', row)
            card.cell.icon:setImageSource(ICONS .. (GOAL_ICON[goal.kind] or 'tasks'))
            card.door:setText(tr(upper(DOOR_NAMES[goal.door] or goal.door)))
            card.text:setText(tr(goal.short or goal.text))
            card:setTooltip(tr(goal.text .. '\nClique para ir.'))
            setMeter(card.meter, 116, goal.have, goal.need, goal.done and tr('feito') or string.format('%s / %s', formatNumber(goal.have), formatNumber(goal.need)))
            if goal.done then
                card.door:setColor(READY)
            end
            card.onClick = function() openRow(GOAL_ROW[goal.kind] or 'rates') end
        end
        local chest = g_ui.createWidget('MythosChestCard', row)
        chest.chest:setItemId(CHEST_ITEM)
        chest.title:setText(tr('BAÚ DO DIA'))
        chest.points:setText(string.format('+%d Hunt Points', c.chest.points))
        chest.rarity:setText(string.format('+%d Rarity XP', c.chest.rarityXp))
        pips(chest.streak, c.streak or 0, c.streakMax or 5)
        chest.streakText:setText(tr('dias seguidos'))
        chest:setTooltip(tr('Feche os três objetivos para abrir o baú.\nCada dia seguido soma 1 Hunt Point, até 5. Um dia sem jogar não zera a sequência.'))
        if c.done and (c.kept or 0) > 0 then
            chest.state:setVisible(false)
            chest.next:setVisible(true)
            chest.next:setText(tr(string.format('Abrir guardado (%d)', c.kept)))
            chest.next.onClick = function() send({ action = 'contract_next' }) end
        elseif c.done then
            chest.state:setText(tr('Aberto. Volte amanhã.'))
            chest.state:setColor(READY)
        else
            chest.state:setText(tr(string.format('Contratos guardados: %d de %d', c.kept or 0, c.keep or 2)))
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
                if option.item then
                    slot.cell.item:setItemId(option.item)
                    if option.item == 3043 then
                        slot.cell.item:setItemCount(100)
                        if slot.cell.item.setShowCount then
                            slot.cell.item:setShowCount(false)
                        end
                    end
                else
                    slot.cell.item:setVisible(false)
                    slot.cell.icon:setVisible(true)
                    slot.cell.icon:setImageSource(ICONS .. (option.icon or 'taskshop'))
                end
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

    caption('AGORA')
    local row = cardRow(58)
    local agora, p, alpha = state.agora, state.presence, state.alpha
    local event = agora and agora.events and agora.events[1]
    local tile = g_ui.createWidget('MythosTile', row)
    tile.cell.icon:setImageSource(ICONS .. 'war')
    tile.meter:setVisible(false)
    if event then
        local wait = left(event.inSeconds)
        local nextEvent = agora.events[2]
        tile.title:setText(tr(event.name))
        tile.value:setText(tr(wait <= 0 and 'acontecendo agora' or ('em ' .. duration(wait))))
        tile.value:setColor(wait <= 0 and READY or TEXT)
        tile:setTooltip(tr('Um evento abre a cada hora.' .. (nextEvent and string.format('\nDepois: %s.', nextEvent.name) or '') .. '\nClique para ver os eventos.'))
    else
        tile.title:setText(tr('Eventos'))
        tile.value:setText('')
    end
    tile.onClick = function() openRow('warroom') end

    tile = g_ui.createWidget('MythosTile', row)
    tile.cell.icon:setImageSource(ICONS .. 'board')
    if p then
        local bonus = (p.serverExperience or 0) > 0 and string.format('+%d%% XP', p.serverExperience) .. ((p.serverLoot or 0) > 0 and string.format(', +%d%% loot', p.serverLoot) or '') or nil
        tile.title:setText(tr(string.format('%d online', p.online or 0)))
        tile.value:setText(tr(bonus or (p.nextOnline and string.format('+%d%% XP com %d', p.nextExperience or 0, p.nextOnline) or 'bônus máximo')))
        tile.value:setColor(bonus and READY or TEXT)
        setMeter(tile.meter, 136, p.online or 0, p.nextOnline or (p.online or 1), '', READY)
        tile:setTooltip(tr('Quanto mais gente online, mais experiência e loot para todos.'))
    end

    tile = g_ui.createWidget('MythosTile', row)
    local here = alpha and alpha.here
    if here then
        if here.outfit and (here.outfit.type or 0) > 0 then
            tile.cell.icon:setVisible(false)
            tile.cell.creature:setVisible(true)
            tile.cell.creature:setOutfit(here.outfit)
        else
            tile.cell.icon:setImageSource(ICONS .. 'rarity')
        end
        tile.title:setText(tr('Alfa: ' .. here.name))
        tile.value:setText(tr(string.format('faltam %s kills', formatNumber(here.left))))
        tile.value:setColor(here.mine >= here.least and READY or TEXT)
        setMeter(tile.meter, 136, here.need - here.left, here.need, '', '#b9a3ff')
        tile:setTooltip(tr(string.format('As kills de todos chamam o Alfa desta hunt.\nSuas kills: %d (com %d você recebe o prêmio).', here.mine, here.least)))
    else
        tile.cell.icon:setImageSource(ICONS .. 'rarity')
        tile.title:setText(tr('Alfa da hunt'))
        tile.value:setText(tr('cace para chamar um'))
        tile.meter:setVisible(false)
        tile:setTooltip(tr('As kills de todos os jogadores numa hunt chamam o Alfa dela.\nQuem ajudou recebe o prêmio quando ele cai.'))
    end
    tile.onClick = function() openRow('rates') end

    -- the server's goal of the week: one bar for everyone, three marks
    local g = state.goal
    if g then
        local cap = caption('META DO SERVIDOR', 'a semana vira em ' .. duration(left(g.ends)))
        cap:setTooltip(tr('As kills de monstros do seu level, de todos os jogadores, somam para a meta da semana.\nCada marca paga quem fez a sua parte de kills, online ou não.'))
        local card = g_ui.createWidget('MythosGoalBar', cardRow(40))
        setMeter(card.meter, 300, g.kills or 0, math.max(1, g.goal or 1), tr(string.format('%s / %s kills', formatNumber(g.kills or 0), formatNumber(g.goal or 0))), '#6e7f96')
        card.mine:setText(tr(string.format('suas kills: %s', formatNumber(g.mine or 0))))
        for index, mark in ipairs(g.marks or {}) do
            local box = g_ui.createWidget('MythosGoalMark', card.marks)
            local done = (g.mine or 0) >= (mark.kills or 0)
            box.text:setText(tr(string.format('+%d pts', mark.points or 0)))
            local status
            if mark.taken then
                box.text:setColor(READY)
                box:setOn(true)
                status = 'recebido'
            elseif mark.reached then
                box.text:setColor(RISKY)
                status = string.format('o servidor chegou; faltam %s kills suas', formatNumber(math.max(0, (mark.kills or 0) - (g.mine or 0))))
            else
                box.text:setColor(done and TEXT or DIM)
                status = string.format('o servidor precisa de %s kills%s', formatNumber(mark.at or 0), done and '; a sua parte está feita' or string.format('; a sua parte são %s kills', formatNumber(mark.kills or 0)))
            end
            box:setTooltip(tr(string.format('Marca %d: %s\n%s', index, mark.text or '', status)))
        end
    end

    if p then
        local folego = (p.folego or 0) > 0 and string.format('Fôlego: %s de +%d%% XP', duration(p.folego), p.folegoBonus or 0) or 'Fôlego vazio'
        local cap = caption('PRESENÇA: ' .. duration((p.minutes or 0) * 60) .. ' online hoje', folego)
        cap.value:setColor((p.folego or 0) > 0 and READY or DIM)
        cap:setTooltip(tr('Fôlego: cada hora online sem caçar guarda 10 minutos de experiência a mais para a próxima caça.'))
        row = cardRow(44)
        for _, step in ipairs(p.steps or {}) do
            local box = g_ui.createWidget('MythosStepBox', row)
            if p.exerciseItem then
                box.item:setItemId(p.exerciseItem)
                box.item:setItemCount(step.exercise or 1)
            end
            box.title:setText(tr(string.format('%d h', math.floor(step.minutes / 60))))
            if step.done then
                box.value:setText(tr('recebido'))
                box.value:setColor(READY)
                box.title:setColor(READY)
            else
                box.value:setText(tr('faltam ' .. duration((step.minutes - (p.minutes or 0)) * 60)))
                box.item:setOpacity(0.7)
            end
            box:setTooltip(tr(step.text))
        end
    end
end

-- a picture in a cell that holds an item and an icon: the item, else one of
-- the bar's icons
local function setPicture(cell, view)
    if view and view.item then
        cell.item:setVisible(true)
        cell.icon:setVisible(false)
        cell.item:setItemId(view.item)
        if view.item == 3043 then
            -- a pile of coins, without the pile's number on it
            cell.item:setItemCount(100)
            if cell.item.setShowCount then
                cell.item:setShowCount(false)
            end
        end
    else
        cell.item:setVisible(false)
        cell.icon:setVisible(true)
        cell.icon:setImageSource(ICONS .. ((view and view.icon) or 'taskshop'))
    end
end

local function renderCareer()
    local path = state.path
    if path then
        caption('CAMINHO DO LEVEL', 'level ' .. tostring(path.level))
        local row = cardRow(62)
        for _, mark in ipairs(path.list or {}) do
            local box = g_ui.createWidget('MythosMarkBox', row)
            box.level:setText(tostring(mark.level))
            box.item:setItemId(CHEST_ITEM)
            if mark.done then
                box.state:setText(tr('recebido'))
                box.state:setColor(READY)
                box.item:setOpacity(0.35)
            else
                box.state:setText(tr(string.format('+%d pts', mark.points)))
                if path.next == mark.level then
                    box.level:setColor(BRIGHT)
                    box.state:setColor(TEXT)
                else
                    box.item:setOpacity(0.6)
                end
            end
            box:setTooltip(tr(string.format('Marco do level %d%s\n+%d Hunt Points, +%d Rarity XP, +%s gold%s', mark.level, mark.opens and ('\nAbre: ' .. mark.opens) or '', mark.points, mark.rarityXp or 0, shortNumber(mark.gold), mark.exercise and '\ne uma exercise weapon' or '')))
        end
    end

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
            card.next:setText(tr((nextPiece.piece.text:gsub('^%l', string.upper))))
            setMeter(card.meter, 200, nextPiece.piece.have, nextPiece.piece.need, string.format('%d / %d', nextPiece.piece.have, nextPiece.piece.need))
        else
            card.next:setText(tr('Troféu completo'))
            card.next:setColor(READY)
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
        cap:setTooltip(tr('Cada task feita dá o selo do monstro: +1% de dano contra ele por degrau (Normal, Heroico, Mythos), para sempre. No nível 3, +3% de loot.'))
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
    faro = { icon = 'rarity' },
    forja = { icon = 'bonus' },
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
        setPicture(cell, view)
        local picture = cell.item:isVisible() and cell.item or cell.icon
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

local DIVISION_COLORS = { mythos = '#ff7b7b', ouro = '#e8c77a', prata = '#c0c0c0', bronze = '#c08a5a' }

local function renderDivision()
    local d = state.division
    if not d then
        return
    end
    local cap = caption(string.format('DIVISÕES: LEVEL %d%s', d.from or 0, d.to and (' A ' .. d.to) or '+'), 'a semana vira em ' .. duration(left(d.ends)))
    cap:setTooltip(tr('Sua nota é a melhor hora de caça da semana: a experiência base dos monstros\nque você matou numa hora cheia. Vale a melhor hora, não o total de horas.'))
    local row = cardRow(52)
    local card = g_ui.createWidget('MythosSummaryCard', row)
    if d.position then
        card.big:setText(tr(DIVISION_NAMES[d.division] or '?'))
        card.big:setColor(DIVISION_COLORS[d.division] or BRIGHT)
        card.text:setText(tr(string.format('%d° de %d na sua faixa    melhor hora: %s XP', d.position, d.players or 0, formatNumber(d.best))))
    else
        card.big:setText(tr('Sem divisão'))
        card.text:setText(tr('cace uma hora para entrar'))
    end
    setMeter(card.meter, 250, d.hour or 0, math.max(1, d.best or 1), tr(string.format('hora atual: %s XP', shortNumber(d.hour or 0))), '#6e7f96')
    caption('TOPO DA FAIXA')
    if #(d.top or {}) == 0 then
        note('Ninguém da sua faixa caçou esta semana ainda.', 1)
    end
    for index, entry in ipairs(d.top or {}) do
        local rowLine = line(string.format('%d°  %s (level %d)', index, entry.name, entry.level), string.format('%s   %s', formatNumber(entry.best), DIVISION_NAMES[entry.division] or ''), DIVISION_COLORS[entry.division])
        if entry.me then
            rowLine.name:setColor(BRIGHT)
        end
    end
    caption('PRÊMIOS NA VIRADA DA SEMANA')
    local shown = 0
    for _, division in ipairs(d.divisions or {}) do
        local who = division.share >= 100 and 'os outros que caçaram' or string.format('os %d%% seguintes', division.share)
        if shown == 0 then
            who = string.format('os %d%% do topo', division.share)
        end
        shown = shown + 1
        local rowLine = line(string.format('%s: %s', division.name, who), string.format('%d Hunt Points%s', division.points, division.rarityXp > 0 and string.format(', %d Rarity XP', division.rarityXp) or ''))
        rowLine.name:setColor(DIVISION_COLORS[division.key] or TEXT)
    end
    local coins = d.coins or {}
    if #coins > 0 then
        line(string.format('1°, 2° e 3° (faixa com %d contas ou mais)', d.coinsMinPlayers or 0), string.format('%s Mythos Coins', table.concat(coins, ', ')))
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
    window.today:destroyChildren()
    -- Hoje is a panel of cards; the other pages are a list
    local cards = page == 'today' and state ~= nil
    window:setHeight(BASE_HEIGHT + (cards and state.welcome and WELCOME_HEIGHT or 0))
    window.today:setVisible(cards)
    window.list:setVisible(not cards)
    window.listScroll:setVisible(not cards)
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
        MythosSound.event((data.kind == 'trophy' or data.kind == 'vault' or data.kind == 'alpha' or data.kind == 'welcome') and 'win' or 'plain')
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
