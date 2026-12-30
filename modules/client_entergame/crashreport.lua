-- Sends what went wrong in the last session to the site, once, the next time
-- the game opens: the crash report the crash handler appends to
-- crashreport.log, and the log of a session that ended with a fatal error.
-- Players do not have to find and send any file.
CrashReport = {}

local REPORT_FILE = '/crashreport.log'
local SENT_KEY = 'crashreport-sent-bytes'
local MAX_SEND = 200000

local function endpoint()
    local site = Services and Services.website or ''
    if site == '' then
        return nil
    end
    return site:gsub('/+$', '') .. '/plugins/brevesot/crash.php'
end

local function readFile(path)
    if not g_resources.fileExists(path) then
        return nil
    end
    local ok, text = pcall(g_resources.readFileContents, path)
    if ok and type(text) == 'string' and text ~= '' then
        return text
    end
    return nil
end

-- the player's name on the computer is in every path of the log
-- (C:\Users\<name>\AppData\...): it stays on the computer
local function withoutUserNames(text)
    text = text:gsub('([A-Za-z]:[\\/][Uu][Ss][Ee][Rr][Ss][\\/])[^\\/\r\n]+', '%1~')
    text = text:gsub('([A-Za-z]:[\\/]Documents and Settings[\\/])[^\\/\r\n]+', '%1~')
    text = text:gsub('(/home/)[^/\r\n]+', '%1~')
    text = text:gsub('(/Users/)[^/\r\n]+', '%1~')
    return text
end

local function post(kind, text, onSent)
    local url = endpoint()
    if not url or not g_http or not g_http.post then
        return
    end
    text = withoutUserNames(text)
    if #text > MAX_SEND then
        -- from the start of a line: a cut in the middle of a character is not
        -- valid UTF-8
        text = text:sub(-MAX_SEND)
        local newline = text:find('\n', 1, true)
        if newline then
            text = text:sub(newline + 1)
        end
    end
    local payload = {
        kind = kind,
        version = g_app.getVersion(),
        build = g_app.getBuildCommit and g_app.getBuildCommit() or '',
        os = g_app.getOs and g_app.getOs() or '',
        gpu = g_graphics.getVendor() .. ' | ' .. g_graphics.getRenderer() .. ' | ' .. g_graphics.getVersion(),
        report = text
    }
    HTTP.post(url, json.encode(payload), function(message, err)
        if err or type(message) ~= 'string' or not message:find('"ok"%s*:%s*true') then
            g_logger.warning('[crash report] not sent: ' .. tostring(err or message))
            -- the site refused this report (4xx): sending it again would fail
            -- the same way on every start and hold back the newer ones. Too
            -- many reports today (429) is worth another try later.
            local status = tonumber(tostring(err or ''):match('^http_status::(%d+)'))
            if status and status >= 400 and status < 500 and status ~= 429 and onSent then
                onSent()
            end
            return
        end
        g_logger.info('[crash report] sent (' .. kind .. ')')
        if onSent then
            onSent()
        end
    end, false)
end

function CrashReport.send()
    -- crash reports: only the part appended since the last one sent
    local report = readFile(REPORT_FILE)
    if report then
        local sent = g_settings.getNumber(SENT_KEY, 0)
        if sent > #report then
            sent = 0 -- the file was deleted or replaced
        end
        if #report > sent then
            local total = #report
            post('crash', report:sub(sent + 1), function()
                g_settings.set(SENT_KEY, total)
                g_settings.save()
            end)
        end
    end

    -- a fatal error ("The game cannot start: ...") ends the session without a
    -- crash: its log, kept as <name>-previous.log, says why. So does the log of
    -- one closed because the video card stopped (win32videoloss.cpp)
    local previous = readFile('/' .. g_app.getCompactName() .. '-previous.log')
    if previous and (previous:find('[critical]', 1, true) or previous:find('[video card lost]', 1, true)) then
        post('fatal', previous)
    end
end

-- the game that lost the video card opened this one, moments ago
function CrashReport.tellVideoLoss()
    local last = tonumber((os.getenv and os.getenv('MYTHOS_VIDEO_LOST') or ''):match('^%d+:(%d+)$') or '')
    if not last or os.time() - last > 120 then
        return
    end
    -- counted from when the game runs: while it loads, the login window has
    -- not come to the front yet, and it covered this box
    connect(g_app, { onRun = function()
        scheduleEvent(function()
            displayInfoBox(tr('Video card'), tr('Your video card stopped answering for a moment, so the game opened again. If it happens often, update the video card driver.'))
        end, 1000)
    end })
end

-- (browser) the memory is nearly full (spriteappearances.cpp): said while the
-- player can still go somewhere safe, at most every four minutes
function CrashReport.tellMemoryFull()
    local told
    connect(g_app, { onMemoryFull = function()
        if told and os.time() - told < 240 or not g_game.isOnline() then
            return
        end
        told = os.time()
        modules.game_textmessage.displayBroadcastMessage(tr('The game has been open for long and its memory is nearly full. When you can, go to a safe place and reload the page (F5).'))
    end })
end

function CrashReport.init()
    CrashReport.tellMemoryFull()
    CrashReport.tellVideoLoss()
    -- on the next frame: a crash that happens in the first seconds of every
    -- start must still be reported (the post itself does not block)
    addEvent(CrashReport.send)
end
