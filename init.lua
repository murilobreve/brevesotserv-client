-- this is the first file executed when the application starts
-- we have to load the first modules form here

-- =====================================================================
-- CONFIGURACAO DO SERVIDOR
-- O IP fica no arquivo servidor.ini, ao lado do executavel: e so editar
-- esse arquivo para apontar o client para outro servidor. Os valores
-- abaixo so valem se o servidor.ini nao existir ou estiver incompleto.
-- =====================================================================
local SERVER_NAME     = "Mythos"   -- nome exibido na janela e no client
local CLIENT_VERSION  = 1525             -- versao do client (15.25)
local SERVER_IP       = "mythosot.com.br"   -- IP ou dominio do site/login
local SERVER_PORT     = 443              -- porta do login.php (443 = https)
local SITE_URL        = ""               -- vazio = https://<ip> (ou http://)
local SERVER_SCHEME   = "https"          -- "http" quando o ip do servidor.ini comeca com http:// ou sem prefixo
local PORT_FROM_INI   = false

local function readServerIni()
    local ok, contents = pcall(g_resources.readFileContents, '/servidor.ini')
    if not ok or type(contents) ~= 'string' then
        return
    end
    for line in contents:gmatch('[^\r\n]+') do
        local key, value = line:match('^%s*([%w_]+)%s*=%s*(.-)%s*$')
        if key and value and value ~= '' and not line:match('^%s*[;#]') then
            key = key:lower()
            if key == 'ip' then
                -- tolerate "http://1.2.3.4/login.php" pasted into the ip line;
                -- "https://" is kept, so a site with a certificate gets an
                -- encrypted login
                SERVER_SCHEME = value:lower():match('^https://') and 'https' or 'http'
                SERVER_IP = value:gsub('^%a+://', ''):gsub('/.*$', ''):gsub(':%d+$', '')
            elseif key == 'porta_login' and tonumber(value) then
                SERVER_PORT = tonumber(value)
                PORT_FROM_INI = true
            elseif key == 'site' then
                SITE_URL = value
            end
        end
    end
end
readServerIni()

-- the browser client logs in on the site that serves it (same origin, so
-- login.php needs no CORS headers)
local BROWSER_ORIGIN = g_platform.getBrowserOrigin and g_platform.getBrowserOrigin() or ''
if BROWSER_ORIGIN ~= '' then
    local scheme, host, port = BROWSER_ORIGIN:match('^(%a+)://([^:/]+):?(%d*)')
    if scheme then
        SERVER_SCHEME = scheme:lower()
        SERVER_IP = host
        SERVER_PORT = tonumber(port) or (SERVER_SCHEME == 'https' and 443 or 80)
        PORT_FROM_INI = true
        SITE_URL = BROWSER_ORIGIN
    end
end

-- the shipped servidor.ini says "porta_login = 80": with https:// that would
-- try TLS on the HTTP port and every login would fail
if SERVER_SCHEME == 'https' and (not PORT_FROM_INI or SERVER_PORT == 80) then
    SERVER_PORT = 443
end
-- and an "ip" line without https:// goes back to plain HTTP on port 80
if SERVER_SCHEME == 'http' and not PORT_FROM_INI then
    SERVER_PORT = 80
end
if SITE_URL == '' then
    SITE_URL = SERVER_SCHEME .. '://' .. SERVER_IP
end
-- the login port goes in Servers_init below, not in this URL
local SERVER_HOST = ('%s://%s/login.php'):format(SERVER_SCHEME, SERVER_IP)
-- =====================================================================

Services = {
    status = SERVER_HOST, --./client_entergame | ./client_topmenu
    -- the browser client reaches the game through a WebSocket bridge on the
    -- site (tools/deploy/ponte-navegador.py in the server repository, one
    -- asyncio process: wss://<site>:7180 -> the game port 7172; the server
    -- itself takes 7173 and 7174 for the older protocols)
    browserGameHost = BROWSER_ORIGIN ~= '' and SERVER_IP or nil, --./client_entergame
    browserGamePort = 7180, --./client_entergame
    website = SITE_URL, --./client_entergame "Create a free account"
    -- Mythos has no shop: the store "Get" button and the market "Get coins"
    -- button open the site's donation page (R$ 1 = 10 Mythos Coins)
    getCoinsUrl = SITE_URL:gsub('/+$', '') .. '/index.php/apoie', --./game_store | ./game_market
    premiumUrl = '', --./client_entergame "Get Premium" (none: the server gives free premium)
    clientAssets = {
        enabled = true,
        repository = "dudantas/tibia-client",
        installSounds = true,
        strictManifestSha256 = true,
        allowRawFallbackHashMismatch = false,
        allowMissingPackedRawFallback = true,
        preferArchive = true,
        fallbackToArchiveOnManifestFailure = false,
        -- the archive's bin/ is the official client's programs: OTClient
        -- never reads them, and a third-party archive must not put programs
        -- into the player's client folder
        installArchiveExtras = false,
        archiveExtraPrefixes = { "bin" },
        -- the repository's loose archives (.zip/.rar) are unpacked into the
        -- client folder with no filter: in 15.25 the only one is
        -- bin/Qt6WebEngineCore.rar (the official client's, unused here), and
        -- a new one could put programs or Lua into the player's client
        installPackagedFiles = false
    }, -- ./client_assets
}

-- Um unico servidor: a tela de login ja abre apontando para ele
-- (campos de IP/porta/versao ficam ocultos).
Servers_init = {
    [SERVER_HOST] = {
        port = SERVER_PORT,
        protocol = CLIENT_VERSION,
        -- false = HTTPS (LoginHttp::loginHttpsJson)
        httpLogin = SERVER_SCHEME ~= 'https',
        useAuthenticator = false
    }
}

g_app.setName(SERVER_NAME)
-- also names the settings folder (%APPDATA%/baiakreborn) and the log file
-- (keep it short: at most 15 characters)
g_app.setCompactName("baiakreborn")
g_app.setOrganizationName("baiakreborn")

g_app.hasUpdater = function()
    return false
end

-- setup logger
g_logger.setLogFile(g_resources.getWorkDir() .. g_app.getCompactName() .. '.log')
g_logger.info("Operating system: " .. g_platform.getOSName())

-- print first terminal message
g_logger.info(g_app.getName() .. ' ' .. g_app.getVersion() .. ' rev ' .. g_app.getBuildRevision() .. ' (' ..
    g_app.getBuildCommit() .. ') built on ' .. g_app.getBuildDate() .. ' for arch ' ..
    g_app.getBuildArch())

-- setup lua debugger
if os.getenv("LOCAL_LUA_DEBUGGER_VSCODE") == "1" then
    require("lldebugger").start()
    g_logger.debug("Started LUA debugger.")
else
    g_logger.debug("LUA debugger not started (not launched with VSCode local-lua).")
end

-- add data directory to the search path
if not g_resources.addSearchPath(g_resources.getWorkDir() .. 'data', true) then
    g_logger.fatal('Unable to add data directory to the search path.')
end

-- add modules directory to the search path
if not g_resources.addSearchPath(g_resources.getWorkDir() .. 'modules', true) then
    g_logger.fatal('Unable to add modules directory to the search path.')
end

g_html.addGlobalStyle('/data/styles/html.css')
g_html.addGlobalStyle('/data/styles/custom.css')

-- try to add mods path too
g_resources.addSearchPath(g_resources.getWorkDir() .. 'mods', true)

-- setup directory for saving configurations
g_resources.setupUserWriteDir(('%s/'):format(g_app.getCompactName()))

-- search all packages
g_resources.searchAndAddPackages('/', '.otpkg', true)

-- Weapon sheets share the normal /things/custom paths. In a split browser
-- build pack.py already placed the individual sheets in the streaming index.
for part = 1, 11 do
    local file = ('things/custom/weapons-%02d.otpkg'):format(part)
    if g_resources.fileExists('/' .. file) then
        if not g_resources.addSearchPath(g_resources.getWorkDir() .. 'data/' .. file, false) then
            g_logger.error('Could not mount weapon sheets ' .. file)
        end
    end
end

-- load settings
g_configs.loadSettings('/config.otml')

g_modules.discoverModules()

-- libraries modules 0-99
g_modules.autoLoadModules(99)
g_modules.ensureModuleLoaded('corelib')
g_modules.ensureModuleLoaded('gamelib')
g_modules.ensureModuleLoaded('modulelib')
g_modules.ensureModuleLoaded("startup")

g_modules.autoLoadModules(999)
g_modules.ensureModuleLoaded('game_shaders') -- pre load

local function loadModules()
    -- client modules 100-499
    g_modules.autoLoadModules(499)
    g_modules.ensureModuleLoaded('client')

    -- game modules 500-999
    g_modules.autoLoadModules(999)
    g_modules.ensureModuleLoaded('game_interface')

    -- mods 1000-9999
    g_modules.autoLoadModules(9999)

    local script = '/' .. g_app.getCompactName() .. 'rc.lua'

    if g_resources.fileExists(script) then
        dofile(script)
    end

    -- uncomment the line below so that modules are reloaded when modified. (Note: Use only mod dev)
    -- g_modules.enableAutoReload()
end

-- A start that crashes while the modules load (a broken window, say) would
-- crash on every start, and the updater, which loads last, could never fetch
-- the fixed version. So a mark is written before the load and erased after
-- it: if the mark is still there, the last start died loading, and this one
-- loads only the client modules and the updater, which installs the next
-- version (or offers to try the full start again).
-- Not in the browser: there the mark is saved while the modules load, so a
-- tab closed or reloaded meanwhile looked like a crash, and the web build has
-- no updater to fetch a fix with.
local BOOT_MARK = '/mythos_boot_incomplete.txt'
local inBrowser = false
pcall(function() inBrowser = g_platform.isBrowser and g_platform.isBrowser() or false end)
local lastStartDied = false
pcall(function() lastStartDied = g_resources.fileExists(BOOT_MARK) end)
if inBrowser then
    if lastStartDied then
        pcall(g_resources.deleteFile, BOOT_MARK)
    end
    loadModules()
elseif lastStartDied then
    pcall(g_resources.deleteFile, BOOT_MARK)
    g_logger.warning('the last start crashed while loading the modules: safe start (client modules and updater only)')
    MYTHOS_SAFE_START = true
    g_modules.autoLoadModules(499)
    g_modules.ensureModuleLoaded('client')
    g_modules.ensureModuleLoaded('client_updater')
else
    pcall(g_resources.writeFileContents, BOOT_MARK, os.date('%Y-%m-%d %H:%M:%S'))
    loadModules()
    pcall(g_resources.deleteFile, BOOT_MARK)
end
