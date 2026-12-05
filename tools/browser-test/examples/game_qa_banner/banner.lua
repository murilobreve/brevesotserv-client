-- QA test environment demo: a brand-new module, loaded from the overlay
local label

local function show()
    if label then return end
    local map = modules.game_interface.getMapPanel()
    if not map then return end
    label = g_ui.createWidget('Label', map)
    label:setText('game_qa_banner: modulo novo carregado do overlay')
    label:setColor('#ffff40')
    label:setBackgroundColor('#000000c0')
    label:setTextAutoResize(true)
    label:setPadding(4)
    label:addAnchor(AnchorTop, 'parent', AnchorTop)
    label:addAnchor(AnchorHorizontalCenter, 'parent', AnchorHorizontalCenter)
    label:setMarginTop(90)
end

local function hide()
    if label then label:destroy() label = nil end
end

function init()
    connect(g_game, { onGameStart = show, onGameEnd = hide })
    if g_game.isOnline() then show() end
end

function terminate()
    disconnect(g_game, { onGameStart = show, onGameEnd = hide })
    hide()
end
