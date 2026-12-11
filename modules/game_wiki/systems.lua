-- Pages of the Mythos systems built from the server's config, so they never
-- go out of date (data-otservbr-global/scripts/website/wiki_catalog.lua):
-- the rates and experience stages, the Ascensão paths of each vocation, the
-- Hunt Tasks and the VIP. Each comes once per session, when its page opens.

local ASK_AGAIN = 2500
local answers = {} -- action -> the server's answer
local askedAt = {}

local WARM, DIM, PURPLE, GOLD = '#f3dcae', '#909090', '#a679e6', '#e2c35a'

local function T(text, ...)
    return WIKI_TEXT.T(text, ...)
end

local function L(text)
    return WIKI_TEXT.latin1(tostring(text or ''))
end

local function num(n)
    return WIKI_TEXT.num(n)
end

-- 1.2 -> "1,2"
local function decimal(n)
    local text = string.format('%.2f', tonumber(n) or 0):gsub('0+$', ''):gsub('%.$', '')
    return (text:gsub('%.', ','))
end

-- the server's answer to `action`, asked for once (nil while it comes)
local function ask(action)
    if not answers[action] and (not askedAt[action] or g_clock.millis() - askedAt[action] > ASK_AGAIN) then
        askedAt[action] = g_clock.millis()
        WIKI_REQUEST({ action = action })
    end
    return answers[action]
end

local function loading(parent)
    g_ui.createWidget('WikiText', parent):setText(T('Carregando...'))
end

local function heading(parent, text)
    g_ui.createWidget('WikiHeading', parent):setText(text)
end

local function paragraph(parent, text)
    g_ui.createWidget('WikiText', parent):setText(text)
end

local function tableOf(parent, widths, head, rows)
    WIKI_BUILDERS.table(parent, { 'table', widths = widths, head = head, rows = rows })
end

-- { min, max, multiplier } -> "1 a 8", "1401 ou mais"
local function stageRange(stage)
    local min, max = tonumber(stage[1]) or 0, tonumber(stage[2]) or 0
    if max <= 0 then
        return T('%s ou mais', num(min))
    end
    return T('%s a %s', num(min), num(max))
end

-- ---------------------------------------------------------------- rates

function WIKI_BUILDERS.ratesinfo(parent)
    local d = ask('rates')
    if not d then
        return loading(parent)
    end
    if d.useStages then
        heading(parent, T('Experiência por level'))
        local rows = {}
        for _, stage in ipairs(d.experience or {}) do
            table.insert(rows, { stageRange(stage), { T('%sx', decimal(stage[3])), GOLD } })
        end
        tableOf(parent, { 200, 346 }, { T('Level'), T('Rate de XP') }, rows)
        paragraph(parent, T('A rate vale para a experiência base de cada monstro, antes dos outros bônus (veja Bônus de experiência).'))

        heading(parent, T('Skills e magic level'))
        local skills, magic = d.skills or {}, d.magic or {}
        local rows2 = {}
        for i = 1, math.max(#skills, #magic) do
            local skill, mlevel = skills[i], magic[i]
            table.insert(rows2, {
                skill and stageRange(skill) or '-', skill and { T('%sx', decimal(skill[3])), GOLD } or '-',
                mlevel and stageRange(mlevel) or '-', mlevel and { T('%sx', decimal(mlevel[3])), GOLD } or '-',
            })
        end
        tableOf(parent, { 140, 133, 140, 133 }, { T('Skill'), T('Rate'), T('Magic level'), T('Rate') }, rows2)
        paragraph(parent, T('A rate de skill depende do nível da skill que está subindo, e a de magic level do seu magic level.'))
    else
        heading(parent, T('Rates'))
        tableOf(parent, { 200, 346 }, nil, {
            { T('Experiência'), T('%sx', num(d.rateExp)) },
            { T('Skills'), T('%sx', num(d.rateSkill)) },
            { T('Magic level'), T('%sx', num(d.rateMagic)) },
        })
    end

    heading(parent, T('Outras rates'))
    local speedup = function(rate)
        local value = tonumber(rate) or 1
        if math.abs(value - 1) < 0.001 then
            return T('normal')
        end
        return value > 1 and T('%sx mais rápido', decimal(value)) or T('%sx mais lento', decimal(1 / value))
    end
    tableOf(parent, { 200, 346 }, nil, {
        { T('Loot'), T('%sx: a chance de cada item é multiplicada por %s', num(d.loot), num(d.loot)) },
        { T('Respawn'), T('%sx', num(d.spawn)) },
        { T('Cooldown das magias'), T('dividido por %s', decimal(d.spellCooldown)) },
        { T('Velocidade de ataque'), speedup(d.attackSpeed) },
        { T('Treino com armas de exercício'), speedup(d.exercise) },
    })
end

-- ---------------------------------------------------------------- Ascensão

-- the page "A Trama" (its id stays "ascensao": links and the menu): the
-- board's two rules, the points, respec and codes, and every cell of each
-- sector, from trama_data.lua (made by tools/trama/make_wiki.lua from the
-- server's cells: run it again after a balance patch)
local tramaSector, tramaFilter = 1, ''
local COST = '#f7a55f'

local function english()
    local locale = modules.client_locales and modules.client_locales.getCurrentLocale()
    return locale ~= nil and locale.name ~= 'pt'
end

-- a { pt, en } pair in the client's language, Latin-1
local function P(pair)
    if type(pair) ~= 'table' then
        return ''
    end
    return L(english() and (pair[2] or pair[1]) or pair[1])
end

local KIND = {
    grande = { 'Grande Mito', 'Great Myth' }, jurado = { 'Mito Jurado', 'Sworn Myth' },
    mito = { 'Mito', 'Myth' }, campo = { 'Campo', 'Field' },
}

local function cellRows(cells, filter)
    local rows = {}
    for _, cell in ipairs(cells) do
        local name = P(cell.name)
        if filter == '' or WIKI_TEXT.plain(name):find(filter, 1, true) then
            local color = (cell.kind == 'grande' and GOLD) or (cell.kind == 'jurado' and PURPLE) or (cell.kind == 'mito' and WARM) or DIM
            table.insert(rows, { { name .. '\n' .. P(KIND[cell.kind]), color }, P(cell.text) })
            if cell.cost then
                table.insert(rows, { { english() and 'Cost' or L('Custo'), COST }, { P(cell.cost), COST } })
            end
        end
    end
    return rows
end

local function tramaCells(holder)
    holder:destroyChildren()
    local data = WIKI_TRAMA
    local filter = WIKI_TEXT.plain(tramaFilter or '')
    local rows = {}
    if filter ~= '' then
        -- a name looked for: every sector
        for _, sector in ipairs(data.sectors) do
            for _, row in ipairs(cellRows(sector.cells, filter)) do
                table.insert(rows, row)
            end
        end
    else
        local wanted = tramaSector
        for i, sector in ipairs(data.sectors) do
            -- the 7th tab: the Coração and the six fronteiras
            local tab = math.min(i, 7)
            if tab == wanted then
                if tab == 7 then
                    table.insert(rows, { { P(sector.label), GOLD }, '' })
                end
                for _, row in ipairs(cellRows(sector.cells, '')) do
                    table.insert(rows, row)
                end
            end
        end
    end
    if #rows == 0 then
        paragraph(holder, T('Nenhuma célula com esse nome.'))
        return
    end
    tableOf(holder, { 128, 380 }, nil, rows)
end

-- the page's first lines, in the client's language
function WIKI_BUILDERS.opuslead(parent)
    g_ui.createWidget('WikiLead', parent):setText(english()
        and L('The Opus is your Great Work, your Magnum Opus: the talent board of every vocation, a honeycomb of 127 cells. You tie knots with points that come from the level and the Deeds; closing a cell\'s ring awakens it. Each vocation starts in its own corner, but may walk the whole board. Open it with !opus or from the Mythos bar. The Opus replaced the Ascensão.')
        or L('O Opus é a sua Grande Obra, o Magnum Opus: o tabuleiro de talentos de todas as vocações, um favo de 127 células. Você amarra nós com pontos que vêm do level e dos Feitos; fechar o anel de uma célula a desperta. Cada vocação começa no seu canto, mas pode andar pelo tabuleiro todo. Abra com !opus ou pela barra Mythos. O Opus substituiu a Ascensão.'))
end

function WIKI_BUILDERS.ascensaoinfo(parent)
    local data = WIKI_TRAMA
    if not data then
        return loading(parent)
    end
    local en = english()
    heading(parent, en and 'The two rules' or T('As duas regras'))
    tableOf(parent, { 128, 380 }, nil, {
        { { en and 'Rule 1' or T('Regra 1'), GOLD }, en and 'Close the mesh, awaken the myth: tie the six knots around a cell and it awakens. A knot costs a point and must touch a knot already tied.' or T('Feche a malha, desperte o mito: amarre os seis nós em volta de uma célula e ela desperta. Cada nó custa um ponto e precisa tocar um nó já amarrado.') },
        { { en and 'Rule 2' or T('Regra 2'), GOLD }, en and 'Awaken the six petals, awaken the Great Myth: a Great Myth also needs the six cells around it awake.' or T('Desperte as seis pétalas, desperte o Grande Mito: um Grande Mito precisa também das seis células em volta despertas.') },
    })
    heading(parent, en and 'Points' or T('Pontos'))
    local marks = {}
    for _, p in ipairs(data.points) do
        table.insert(marks, en and string.format('level %d: %d', p[1], p[2]) or T('level %d: %d', p[1], p[2]))
    end
    local deeds = {}
    for _, d in ipairs(data.deeds) do
        table.insert(deeds, L(en and d[2] or d[1]))
    end
    tableOf(parent, { 128, 380 }, nil, {
        { { en and 'By level' or T('Pelo level'), WARM }, table.concat(marks, ', ') .. (en and ' (in between, a point every few levels)' or T(' (entre eles, um ponto a cada poucos levels)')) },
        { { en and 'Deeds' or T('Feitos'), WARM }, (en and '+1 point each, once: ' or T('+1 ponto cada, uma vez: ')) .. table.concat(deeds, ', ') .. '.' },
        { { en and 'Respec' or T('Refazer'), WARM }, en and 'Free, at any time out of combat and outside boss rooms and events. Three saved builds, 10 s between two swaps.' or T('Grátis, a qualquer hora fora de combate, de salas de boss e de eventos. Três builds salvas, 10 s entre duas trocas.') },
        { { en and 'Codes' or T('Códigos'), WARM }, en and 'Every build has a code: Copy code and Paste code in the window; !opus <code> in chat shows it to whoever is near.' or T('Toda build tem um código: Copiar código e Colar código na janela; !opus <código> no chat mostra a build para quem está perto.') },
        { { en and 'Open' or T('Abrir'), WARM }, en and '!opus, or the Opus on the Mythos bar.' or T('!opus, ou o Opus na barra Mythos.') },
    })
    heading(parent, en and 'The cells' or T('As células'))
    local tabs = g_ui.createWidget('WikiLinks', parent)
    local names = {}
    for i = 1, 6 do
        names[i] = P(data.sectors[i].label)
    end
    names[7] = en and 'Center' or T('Centro')
    for i, name in ipairs(names) do
        local tab = g_ui.createWidget('BrevesTab', tabs)
        tab:setWidth(74)
        tab:setText(name)
        tab:setChecked(i == tramaSector and (tramaFilter or '') == '')
        tab.onClick = function()
            tramaSector = i
            tramaFilter = ''
            refresh('ascensao')
        end
    end
    paragraph(parent, en and 'Find a cell by name:' or T('Buscar uma célula pelo nome:'))
    local search = g_ui.createWidget('MythosTextEdit', parent)
    search:setHeight(22)
    if search.setPlaceholder then search:setPlaceholder(en and 'Find a cell by name' or T('Buscar uma célula pelo nome')) end
    search:setText(tramaFilter or '')
    local holder = g_ui.createWidget('UIWidget', parent)
    holder:setLayout(UIVerticalLayout.create(holder))
    holder:getLayout():setFitChildren(true)
    search.onTextChange = function(_, text)
        tramaFilter = text or ''
        tramaCells(holder)
    end
    tramaCells(holder)
end

-- ---------------------------------------------------------------- Hunt Tasks

function WIKI_BUILDERS.tasksinfo(parent)
    local d = ask('systems')
    if not d then
        return loading(parent)
    end
    local t = d.tasks
    if type(t) ~= 'table' then
        return paragraph(parent, T('As Hunt Tasks estão desligadas.'))
    end
    -- the free task (the daily task's place since 2026-11-28): the player
    -- picks the monster, up to perDay a day, for about half a linked task's
    heading(parent, T('Task livre'))
    local window = t.window or { 0, 0 }
    local perKill, least = t.pointsPerKill or 0, t.pointsMin or 0
    local low = math.max(least, math.floor((t.kills[1] or 0) * perKill + 0.5))
    local high = math.max(least, math.floor((t.kills[2] or 0) * perKill + 0.5))
    tableOf(parent, { 200, 346 }, nil, {
        { T('Monstro'), T('Você escolhe entre todos os que têm teleporte de hunt, e pode trocar quando quiser. Abaixo de %d%% do seu level o monstro paga menos Hunt Points', math.floor((window[1] or 0) * 100 + 0.5)) },
        { T('Por dia'), T('%d tasks livres com o prêmio cheio; as seguintes pagam menos', t.perDay or 0) },
        { T('Kills'), T('%d a %d (mais spawns, mais kills)', t.kills[1] or 0, t.kills[2] or 0) },
        { T('Experiência'), T('Até %d%% de um level, no máximo o que as kills da task valem', math.floor((t.experience or 0) * 100 + 0.5)) },
        { T('Hunt Points'), T('%d a %d pelas kills; a primeira do dia dá +%d por dia seguido (até +%d)', low, high, t.streakBonus or 0, (t.streakBonus or 0) * (t.streakMax or 0)) },
        { T('Gold'), T('%d%% do gold de uma Linked Task do mesmo monstro', math.floor((t.goldShare or 1) * 100 + 0.5)) },
    })
    heading(parent, T('Linked Tasks'))
    if (t.milestoneShare or 0) > 0 then
        paragraph(parent, T('Uma corrente fixa de %d monstros, do %s até o %s. Cada passo pede de %s a %s kills, dá %d%% de um level, Hunt Points e charm points; a cada %d passos vem um bônus de %d%% dos pontos do passo e %d charm points.',
            t.trailSteps or 0, L(t.trailFirst), L(t.trailLast), num(t.trailKills[1]), num(t.trailKills[2]), math.floor((t.trailExperience or 0) * 100 + 0.5),
            t.milestoneEvery or 0, t.milestoneShare, t.milestoneCharms or 0))
    else
    paragraph(parent, T('Uma corrente fixa de %d monstros, do %s até o %s. Cada passo pede de %s a %s kills, dá %d%% de um level, Hunt Points e charm points; a cada %d passos vem um bônus de %d pontos e %d charm points.',
        t.trailSteps or 0, L(t.trailFirst), L(t.trailLast), num(t.trailKills[1]), num(t.trailKills[2]), math.floor((t.trailExperience or 0) * 100 + 0.5),
        t.milestoneEvery or 0, t.milestonePoints or 0, t.milestoneCharms or 0))
    end
    paragraph(parent, T('A janela de Tasks leva até o monstro da task livre e da Linked Task pelo mesmo teleport do Hunts TP (%d segundos de espera, só fora de luta).', t.cooldown or 0))
    heading(parent, T('Loja do Szuszkin'))
    local rows = {}
    for _, offer in ipairs(t.shop or {}) do
        table.insert(rows, { { T('%s Hunt Points', num(offer[2])), GOLD }, L(offer[3]) })
    end
    tableOf(parent, { 110, 436 }, nil, rows)
    paragraph(parent, T('Diga shop para o Szuszkin ou abra a janela de Hunt Tasks para comprar.'))
end

-- ---------------------------------------------------------------- VIP

local VIP_BONUS = {
    { 'experience', 'Experiência', '+%d%%' },
    { 'loot', 'Loot', '+%d%%' },
    { 'skill', 'Skills', '+%d%% de treino' },
    { 'huntPoints', 'Hunt Points', '+%d%%' },
    { 'rarityXp', 'Rarity XP', '+%d%% dos monstros raros' },
    { 'rareMonster', 'Monstros raros', '+%d%% de chance (relativa)' },
    { 'blessDiscount', 'Blessings', '%d%% mais baratas' },
}

function WIKI_BUILDERS.vipinfo(parent)
    local d = ask('systems')
    if not d then
        return loading(parent)
    end
    local v = d.vip
    if type(v) ~= 'table' then
        return paragraph(parent, T('O VIP está desligado.'))
    end
    heading(parent, T('O que o VIP dá'))
    local rows = {}
    for _, entry in ipairs(VIP_BONUS) do
        local value = tonumber((v.bonus or {})[entry[1]])
        if value and value > 0 then
            table.insert(rows, { T(entry[2]), { T(entry[3], value), GOLD } })
        end
    end
    if (tonumber(v.extraFreeRerolls) or 0) > 0 then
        table.insert(rows, { T('Hunt Tasks'), { T('+%d task livre com prêmio cheio por dia', v.extraFreeRerolls), GOLD } })
    end
    if #(v.mounts or {}) > 0 then
        local mounts = {}
        for _, name in ipairs(v.mounts) do
            table.insert(mounts, L(name))
        end
        table.insert(rows, { T('Montarias'), { table.concat(mounts, ', '), GOLD } })
    end
    tableOf(parent, { 160, 386 }, nil, rows)
    paragraph(parent, T('As montarias do VIP ficam com você enquanto o VIP durar.'))
    heading(parent, T('Planos'))
    local plans = {}
    for _, plan in ipairs(v.plans or {}) do
        local days = tonumber(plan[1]) or 0
        table.insert(plans, { days >= 365 and T('12 meses') or (days >= 30 and T('%d %s', math.floor(days / 30), days >= 60 and T('meses') or T('mês')) or T('%d dias', days)), { T('%s Mythos Coins', num(plan[2])), GOLD } })
    end
    tableOf(parent, { 160, 386 }, nil, plans)
    paragraph(parent, T('Compre na Store do jogo ou na página VIP do site. O VIP vale para a conta toda.'))
end

-- ---------------------------------------------------------------- server

local PAGES = { rates = { 'rates' }, ascensao = { 'ascensao' }, systems = { 'hunttasks', 'vip' } }

for action, pageIds in pairs(PAGES) do
    WIKI_HANDLERS[action] = function(data)
        answers[action] = data
        for _, id in ipairs(pageIds) do
            refresh(id)
        end
    end
end

WikiSystems = {}

function WikiSystems.reset()
    answers, askedAt = {}, {}
end
