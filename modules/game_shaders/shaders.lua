local MAP_SHADERS = { {
    name = 'Map - Default',
    frag = nil
}, {
    -- the hubs of the hunts and of the events until their own is made (rift.lua)
    name = 'Map - Rift wait',
    frag = 'shaders/fragment/rift_wait.frag'
}, {
    name = 'Map - Fog',
    frag = 'shaders/fragment/fog.frag',
    tex1 = 'images/clouds'
}, {
    name = 'Map - Rain',
    frag = 'shaders/fragment/rain.frag'
}, {
    name = 'Map - Snow',
    frag = 'shaders/fragment/snow.frag',
    tex1 = 'images/snow'
}, {
    name = 'Map - Gray Scale',
    frag = 'shaders/fragment/grayscale.frag'
}, {
    name = 'Map - Bloom',
    frag = 'shaders/fragment/bloom.frag'
}, {
    name = 'Map - Sepia',
    frag = 'shaders/fragment/sepia.frag'
}, {
    name = 'Map - Pulse',
    frag = 'shaders/fragment/pulse.frag',
    drawViewportEdge = true
}, {
    name = 'Map - Old Tv',
    frag = 'shaders/fragment/oldtv.frag'
}, {
    name = 'Map - Party',
    frag = 'shaders/fragment/party.frag'
}, {
    name = 'Map - Radial Blur',
    frag = 'shaders/fragment/radialblur.frag',
    drawViewportEdge = true
}, {
    name = 'Map - Zomg',
    frag = 'shaders/fragment/zomg.frag',
    drawViewportEdge = true
}, {
    name = 'Map - Heat',
    frag = 'shaders/fragment/heat.frag',
    drawViewportEdge = true
}, {
    name = 'Map - Noise',
    frag = 'shaders/fragment/noise.frag'
} }

local OUTFIT_SHADERS = { {
    name = 'Outfit - Default',
    frag = nil
}, {
    name = 'Outfit - Rainbow',
    frag = 'shaders/fragment/party.frag'
}, {
    name = 'Outfit - Ghost',
    frag = 'shaders/fragment/radialblur.frag',
    drawColor = false
}, {
    name = 'Outfit - Jelly',
    frag = 'shaders/fragment/heat.frag'
}, {
    name = 'Outfit - Fragmented',
    frag = 'shaders/fragment/noise.frag'
}, {
    name = 'Outfit - cyclopedia-black',
    frag = 'shaders/fragment/cyclopedia.frag'
}, {
    name = 'Outfit - Outline',
    useFramebuffer = true,
    frag = 'shaders/fragment/outline.frag'
}, {
    name = 'Outfit - ForgeDonor',
    useFramebuffer = true,
    frag = 'shaders/fragment/forge_donor.frag'
}, {
    name = 'Outfit - ForgeSuccess',
    useFramebuffer = true,
    frag = 'shaders/fragment/forge_success.frag'
}, {
    name = 'Outfit - ForgeFailed',
    useFramebuffer = true,
    frag = 'shaders/fragment/forge_failed.frag'
}, {
    -- Baiak Rarity System: fixed hue-rotate tints, one per monster tier.
    -- Assigned server-side (monster:setShader('Rarity - Pale'/etc.) in
    -- Rarity.applyTier), not selectable from this module's own UI - these
    -- three exist in this list purely so ShaderController:onInit() picks
    -- them up and registers them with the engine the same way every other
    -- outfit shader here does.
    name = 'Rarity - Pale',
    frag = 'shaders/fragment/rarity_pale.frag'
}, {
    name = 'Rarity - Ashen',
    frag = 'shaders/fragment/rarity_ashen.frag'
}, {
    name = 'Rarity - Obsidian',
    frag = 'shaders/fragment/rarity_obsidian.frag'
}, {
    name = 'Rarity - Lord of Death',
    frag = 'shaders/fragment/rarity_lord_of_death.frag'
}, {
    -- Hunt Board: a monster with a very high experience rate (tougher).
    -- Set by the client (game_huntboard), not by the server.
    name = 'Hunt - Strong',
    frag = 'shaders/fragment/hunt_strong.frag'
}, {
    -- The revive of a Pale / Ashen / Obsidian / Lord of Death monster
    -- (scripts/rarity/revive.lua): the corpse wakes (Revive), then flickers
    -- and the monster stands up made of light (Rise) before taking its tier
    -- shader. Assigned server-side, like the tier shaders above.
    name = 'Rarity - Revive Pale',
    frag = 'shaders/fragment/rarity_revive_pale.frag'
}, {
    name = 'Rarity - Rise Pale',
    frag = 'shaders/fragment/rarity_rise_pale.frag'
}, {
    name = 'Rarity - Revive Ashen',
    frag = 'shaders/fragment/rarity_revive_ashen.frag'
}, {
    name = 'Rarity - Rise Ashen',
    frag = 'shaders/fragment/rarity_rise_ashen.frag'
}, {
    name = 'Rarity - Revive Obsidian',
    frag = 'shaders/fragment/rarity_revive_obsidian.frag'
}, {
    name = 'Rarity - Rise Obsidian',
    frag = 'shaders/fragment/rarity_rise_obsidian.frag'
}, {
    name = 'Rarity - Revive Lord of Death',
    frag = 'shaders/fragment/rarity_revive_lord_of_death.frag'
}, {
    name = 'Rarity - Rise Lord of Death',
    frag = 'shaders/fragment/rarity_rise_lord_of_death.frag'
}, }

local MOUNT_SHADERS = { {
    name = 'Mount - Default',
    frag = nil
}, {
    name = 'Mount - Rainbow',
    frag = 'shaders/fragment/party.frag'
} }

-- Text shaders for improved readability and visual effects
-- All shaders use multi-sample circular sampling for smooth outlines
local TEXT_SHADERS = { {
    name = 'Text - Default',
    frag = nil -- No shader, standard text rendering
}, {
    name = 'Text - Gold Outline',
    frag = 'shaders/fragment/text_golden_shadow_bold_fragment.frag' -- Smooth gold (#ee8413) outline
}, {
    name = 'Text - Black Outline',
    frag = 'shaders/fragment/text_black_outline.frag' -- Classic black outline, max readability
}, {
    name = 'Text - Glow',
    frag = 'shaders/fragment/text_glow.frag' -- Soft glow effect (higher GPU cost)
} }

local function attachShaders()
    local map = modules.game_interface.getMapPanel()
    map:setShader('Default')

    local player = g_game.getLocalPlayer()
    if player then
        player:setShader('Default')
        player:setMountShader('Default')
    end
end

-- The light mode (the client drawing without the video card) runs no shader. For
-- those that say something (a monster's tier, an item's grade) it recolours the
-- picture instead, by the numbers of softcolors.lua: what it reads as the shader.
-- nil: not in the light mode, or no colours for it.
local LIGHT = g_window.isLightMode and g_window.isLightMode()
local function lightCode(name)
    local colours = LIGHT and SOFT_COLORS[name]
    return colours and '// softColors: ' .. colours .. '\nuniform sampler2D u_Tex0;\nvarying vec2 v_TexCoord;\nvoid main() { gl_FragColor = texture2D(u_Tex0, v_TexCoord); }\n'
end

local registerShader = function(opts, method)
    local fragmentShaderPath = resolvepath(opts.frag)

    if fragmentShaderPath ~= nil then
        --  local shader = g_shaders.createShader()
        local light = lightCode(opts.name)
        if light then
            g_shaders.createFragmentShaderFromCode(opts.name, light, false)
        else
            g_shaders.createFragmentShader(opts.name, opts.frag, opts.useFramebuffer or false)
        end

        if opts.tex1 then
            g_shaders.addMultiTexture(opts.name, opts.tex1)
        end
        if opts.tex2 then
            g_shaders.addMultiTexture(opts.name, opts.tex2)
        end

        -- Setup proper uniforms
        g_shaders[method](opts.name)
    end
end

-- Rarity items (rarity_doll.frag, its picture variants): the names the server
-- gives them (its Rarity.itemShaderName) are
--   "Rarity - <Grade>"              the Wiki, the loot notice
--   "Rarity - <Grade> - <Element>"  items of the lower grades, and of any
--                                   grade from before 2026-12-22
--   "Rarity - <Grade> - <Theme>"    Legendary and Mythic, by their bonuses
-- An element of the last two grades is drawn as the theme nearest to it. The
-- "@0" to "@9" after a name is no part of it: how strong the item's colour is
-- drawn, by its bonuses (Thing::setShader; u_Strength of rarity_doll.frag).
local RARITY_SOURCE = 'shaders/fragment/rarity_doll.frag'
local RARITY_GRADES = { 'Uncommon', 'Rare', 'Epic', 'Legendary', 'Mythic' }
local RARITY_ELEMENTS = { None = 0, Igneus = 3, Terrenus = 8, Fulmineus = 9, Glacialis = 5, Sacer = 4, Mortifer = 7, Corporalis = 4 }
local RARITY_THEMES = { [0] = 'Prism', 'Nebula', 'Galaxy', 'Phoenix', 'Regalia', 'Diamond', 'Aurora', 'Blood', 'Emerald', 'Storm' }
local raritySource -- its text; false when it could not be read

local function readRaritySource()
    if raritySource == nil then
        local path = resolvepath(RARITY_SOURCE)
        raritySource = path and g_resources.fileExists(path) and g_resources.readFileContents(path) or false
        if not raritySource then
            g_logger.error('Rarity shaders: ' .. RARITY_SOURCE .. ' not found')
        end
    end
    return raritySource
end

local function registerRarityItemShaders()
    local source = readRaritySource()
    if not source then
        return
    end
    local made = {} -- the variants asked for: many names are the same drawing
    local function register(name, grade, theme)
        local variant = grade * 10 + (grade >= 4 and theme or 0)
        if made[variant] and g_shaders.aliasShader then
            g_shaders.aliasShader(name, made[variant])
            return
        end
        made[variant] = name
        local defines = string.format('#define ICON 1\n#define GRADE %d\n#define THEME %d\n#define SECOND 0\n', grade, theme)
        g_shaders.createFragmentShaderFromCode(name, lightCode(string.format('Grade %d %d', grade, grade >= 4 and theme or 0)) or defines .. source, false)
        g_shaders.setupOutfitShader(name)
    end
    for grade, gradeName in ipairs(RARITY_GRADES) do
        local name = 'Rarity - ' .. gradeName
        -- without a theme: gold on a Legendary (theme 0 is gold there), a nebula on a Mythic
        local plain = grade == 5 and 1 or 0
        register(name, grade, plain)
        for element, theme in pairs(RARITY_ELEMENTS) do
            register(name .. ' - ' .. element, grade, theme == 0 and plain or theme)
        end
        if grade >= 4 then
            for theme = grade == 4 and 1 or 0, #RARITY_THEMES do
                register(name .. ' - ' .. RARITY_THEMES[theme], grade, theme)
            end
        end
    end
end

-- A rare piece worn on a paper doll figure (rarity_doll.frag): the piece in
-- another material, by its grade, its theme and second theme (0..9) and the
-- kind of layer it is (a row of game_paperdolls' equipment_shades.lua: main
-- colour classes as bits, low, high and gain in hundredths, skin). There are
-- thousands of combinations and a player sees a few: each is made the first
-- time it is asked for, a handful at a time, so that a crowd coming into view
-- does not stop the game. How long one takes is the card's: a few ms, or a
-- tenth of a second and more in a browser. Whoever waits is never forgotten
-- (until 2026-12-24 one not out in 5 s was given up for good: with a slow
-- card, a third of a crowd's pieces).
local DOLL_LOOK = 15 -- ms between two looks at whether the handful is out
local DOLL_QUICK = 60 -- ms: out sooner than this, the next handful is twice as big
local DOLL_SLOW = 100 -- ms: later than this, half as big, after a rest as long as it took
local DOLL_REST = 200 -- ms, that rest at most
local DOLL_HAND = 8 -- in one handful, at most
local DOLL_DONE = 'Figure shader' -- an empty one: "<name> done" is another name for it, given after the engine tried <name>
local dollQueue, dollEvent, dollNow = {}, nil, nil
local dollHand = 1
local dollMade = {} -- name -> 0 while it waits, true once it is there, false when the card could not make it
local dollCount = 0 -- handfuls that came out

local function hundredths(n)
    return string.format('%d.%02d', math.floor(n / 100), n % 100)
end

local function makeDollShaders()
    dollEvent = nil
    if dollNow then
        if not g_shaders.getShader(dollNow.done) then
            dollEvent = scheduleEvent(makeDollShaders, DOLL_LOOK)
            return
        end
        for _, name in ipairs(dollNow.names) do
            dollMade[name] = g_shaders.getShader(name) ~= nil
        end
        dollCount = dollCount + 1
        local took = g_clock.millis() - dollNow.at
        dollNow = nil
        if took > DOLL_SLOW then
            dollHand = math.max(1, math.floor(dollHand / 2))
            dollEvent = #dollQueue > 0 and scheduleEvent(makeDollShaders, math.min(took, DOLL_REST)) or nil
            return
        elseif took < DOLL_QUICK then
            dollHand = math.min(dollHand * 2, DOLL_HAND)
        end
    end
    if #dollQueue == 0 then
        return
    end
    local names = {}
    for i = 1, math.min(dollHand, #dollQueue) do
        local wanted = table.remove(dollQueue, 1)
        g_shaders.createFragmentShaderFromCode(wanted.name, wanted.code, false)
        g_shaders.setupOutfitShader(wanted.name)
        names[i] = wanted.name
    end
    dollNow = { names = names, done = names[#names] .. ' done', at = g_clock.millis() }
    g_shaders.aliasShader(dollNow.done, DOLL_DONE)
    dollEvent = scheduleEvent(makeDollShaders, DOLL_LOOK)
end

-- name, whether it is there; nil: the card could not make it. `code` is
-- asked for once
local function askDollShader(name, code)
    local made = dollMade[name]
    if made == false then
        return nil
    elseif made == nil then
        dollMade[name] = 0
        dollQueue[#dollQueue + 1] = { name = name, code = code() }
        dollEvent = dollEvent or scheduleEvent(makeDollShaders, 1)
    end
    return name, made == true
end

-- moves when figure shaders came out: who waits for one looks again then
function dollShadersMade()
    return dollCount
end

-- The name of that shader and whether it is ready; not ready: ask again in a
-- moment (nil: there is none, and there will not be).
function rarityDollShader(grade, theme, second, shade)
    if not readRaritySource() or not shade or not RARITY_GRADES[grade] then
        return nil
    end
    -- what the grade does not use does not make another variant
    theme = grade >= 4 and theme or 0
    second = grade == 5 and second or 0
    local name = string.format('Rarity Doll - %d%d%d - %s', grade, theme, second, table.concat(shade, ' ', 1, 5))
    return askDollShader(name, function()
        local light = lightCode(string.format('Grade %d %d', grade, theme))
        if light then
            return light
        end
        local defines = { '#define GRADE ' .. grade, '#define THEME ' .. theme, '#define SECOND ' .. second }
        for class = 0, 5 do
            defines[#defines + 1] = '#define MAIN' .. class .. ' ' .. math.floor(shade[1] / 2 ^ class) % 2
        end
        defines[#defines + 1] = '#define LOW ' .. hundredths(shade[2])
        defines[#defines + 1] = '#define HIGH ' .. hundredths(shade[3])
        defines[#defines + 1] = '#define GAIN ' .. hundredths(shade[4])
        defines[#defines + 1] = '#define SKIN ' .. shade[5] .. '\n'
        return table.concat(defines, '\n') .. raritySource
    end)
end

-- Unique items (gamelib/uniqueitems.lua): one source, a shader per item,
-- "Unique - <key>" and "Unique - <key> - Doll" (the piece worn on a paper
-- doll figure, made when one is first seen). The style and the four colours
-- of each go in as #defines.
local UNIQUE_ITEM_SOURCE = 'shaders/fragment/unique_item.frag'
local uniqueDolls = {} -- key -> the source of its figure's shader

local function glslColour(colour)
    -- (never tostring: a locale with a decimal comma would break the shader)
    return string.format('vec3(%d.%03d, %d.%03d, %d.%03d)',
        math.floor(colour[1]), math.floor(colour[1] % 1 * 1000 + 0.5) % 1000,
        math.floor(colour[2]), math.floor(colour[2] % 1 * 1000 + 0.5) % 1000,
        math.floor(colour[3]), math.floor(colour[3] % 1 * 1000 + 0.5) % 1000)
end

local function registerUniqueItemShaders()
    if not UniqueItems or not UniqueItems.list then
        return
    end
    local path = resolvepath(UNIQUE_ITEM_SOURCE)
    if not path or not g_resources.fileExists(path) then
        g_logger.error('Unique item shaders: ' .. tostring(path) .. ' not found')
        return
    end
    local source = g_resources.readFileContents(path)
    for _, look in ipairs(UniqueItems.list) do
        local defines = '#define STYLE ' .. math.floor(look.style) .. '\n' ..
            '#define TONE_LOW ' .. glslColour(look.low) .. '\n' ..
            '#define TONE_MID ' .. glslColour(look.mid) .. '\n' ..
            '#define TONE_HIGH ' .. glslColour(look.high) .. '\n' ..
            '#define ACCENT ' .. glslColour(look.accent) .. '\n'
        local name = UniqueItems.shader(look.key)
        local light = lightCode(name)
        g_shaders.createFragmentShaderFromCode(name, light or defines .. source, false)
        g_shaders.setupOutfitShader(name)
        uniqueDolls[look.key] = light or '#define DOLL 1\n' .. defines .. source
    end
end

-- as rarityDollShader, for a unique item
function uniqueDollShader(key)
    local code = uniqueDolls[key]
    if not code then
        return nil
    end
    return askDollShader(UniqueItems.shader(key, true), function()
        return code
    end)
end

-- The engine makes the shaders on its drawing thread, one after the other: in
-- a browser with a slow card that is many seconds, with nothing drawn and the
-- game going on. A thing takes its shader when it arrives, by name: the rare
-- items already on the floor stayed plain for whoever came in before theirs
-- was made (2026-12-24). The character list waits for this one, the last.
local ALL_MADE = 'All shaders made'

function shadersReady()
    return g_shaders.getShader(ALL_MADE) ~= nil
end

ShaderController = Controller:new()

function ShaderController:onInit()
    for _, opts in pairs(MAP_SHADERS) do
        registerShader(opts, 'setupMapShader')
    end

    for _, opts in pairs(OUTFIT_SHADERS) do
        registerShader(opts, 'setupOutfitShader')
    end
    registerRarityItemShaders()
    registerUniqueItemShaders()

    for _, opts in pairs(MOUNT_SHADERS) do
        registerShader(opts, 'setupMountShader')
    end

    for _, opts in pairs(TEXT_SHADERS) do
        registerShader(opts, 'setupTextShader')
    end
    g_shaders.createShader(DOLL_DONE)
    g_shaders.createShader(ALL_MADE)

    -- (no key of its own: Ctrl+Y is the prey dialog's, as in Tibia)
    Keybind.new('Windows', 'show/hide Shader Windows', '', '')
    Keybind.bind('Windows', 'show/hide Shader Windows', {
        {
            type = KEY_DOWN,
            callback = function()
                if ShaderController.ui then
                    ShaderController:unloadHtml()
                else
                    ShaderController:open()
                end
            end,
        }
    })
end

function ShaderController:onTerminate()
    if dollEvent then
        removeEvent(dollEvent)
        dollEvent = nil
    end
    g_shaders.clear()
    Keybind.delete('Windows', 'show/hide Shader Windows')
end

function ShaderController:onGameStart()
    attachShaders()
end

function ShaderController:onMapComboBoxChange(event)
    local map = modules.game_interface.getMapPanel()
    map:setShader(event.text)

    local data = event.target:getCurrentOption().data
    map:setDrawViewportEdge(data.drawViewportEdge == true)
end

function ShaderController:onOutfitComboBoxChange(event)
    local player = g_game.getLocalPlayer()
    if player then
        player:setShader(event.text)
        local data = event.target:getCurrentOption().data
        player:setDrawOutfitColor(data.drawColor ~= false)
    end
end

function ShaderController:onMountComboBoxChange(event)
    local player = g_game.getLocalPlayer()
    if player then
        player:setMountShader(event.text)
    end
end

function ShaderController:open()
    self:loadHtml('shaders.html', modules.game_interface.getMapPanel())

    for _, opts in pairs(MAP_SHADERS) do
        self.ui.mapComboBox:addOption(opts.name, opts)
    end

    for _, opts in pairs(OUTFIT_SHADERS) do
        self.ui.outfitComboBox:addOption(opts.name, opts)
    end

    for _, opts in pairs(MOUNT_SHADERS) do
        self.ui.mountComboBox:addOption(opts.name, opts)
    end
    for _, opts in pairs(TEXT_SHADERS) do
        self.ui.textComboBox:addOption(opts.name, opts)
    end
end

function ShaderController:onTextComboBoxChange(event)
    -- Apply text shader to local player's name
    -- This affects how the player's name is rendered above their character
    local player = g_game.getLocalPlayer()
    if player then
        -- If using widget-based name rendering
        local infoWidget = player:getWidgetInformation()
        if infoWidget then
            infoWidget:setShader(event.text)
        end
        -- Apply to engine-level name rendering (requires C++ support)
        if player.setNameShader then
            player:setNameShader(event.text)
        end
    end
end
