-- Live na Twitch: the player streams the game to his own Twitch channel from
-- the client and, while the live is on the air (Tibia category, "Mythos" in
-- the title), the server gives +10% experience and +10% loot (the owner,
-- 2026-12-13: "streamar pelo proprio client linkando com a twitch e isso dar
-- 10% de xp e 10% de loot bonus", then "otimize e facilite o uso ainda
-- mais"; the server's scripts/live/live.lua and tools/deploy/twitch-sync.php
-- decide the bonus, this window only shows it).
--
-- Two ways in (Windows client only):
--   - "Conectar com a Twitch": the Device Code flow of the owner's PUBLIC
--     Twitch app (its Client ID comes from the server, `cid`). The page opens
--     with the code filled in; the player clicks Authorize once. From then
--     on "Iniciar live" fetches the stream key, puts the channel in the Tibia
--     category with a title that has "Mythos" (and, until the server has
--     confirmed the channel, its code) and streams: nothing to copy or type.
--     The refresh token stays on this PC, encrypted for the Windows user
--     (DPAPI, ConvertFrom-SecureString); the key is never written to disk.
--   - By hand (the server has no `cid`, or the player prefers): channel and
--     stream key typed here, the key kept in g_settings encrypted by g_crypt.
--
-- The stream:
--   - FFmpeg is not shipped: it is downloaded once from gyan.dev ("release
--     essentials", about 114 MB), its SHA-256 checked against gyan.dev's, and
--     kept as <write dir>/live/ffmpeg.exe. The download starts as soon as the
--     player starts connecting, so it is usually done by the first live.
--   - The encoder "Automático" tries the video card once (NVIDIA, AMD, Intel,
--     a 1 s test each) and falls back to x264 on two threads; the pick is kept
--     in live/encoder.txt. A video card encodes without taking the game's CPU.
--   - FFmpeg captures the game's window (gdigrab, by the title this module
--     sets) with a silent audio track and sends it to Twitch over RTMP.
--   - A hidden PowerShell (-EncodedCommand: no quoting reaches a shell)
--     supervises it: below the game's priority, reconnects up to 5 times,
--     stops with the client or live/ffmpeg.stop, copies the last 2 KB of the
--     log to live/ffmpeg.tail every 5 s (the client never reads the growing
--     log) and writes live/ffmpeg.exit at the end.
--
-- The server talks on extended opcode OPCODE (JSON): this module sends
-- { a = "status" | "link" (channel) | "unlink" | "start" | "stop" } and gets
-- { live = { channel, code, verified, streaming, twitch, reason, title,
-- viewers, active, bonus, cid } }.

local OPCODE = 160
local FFMPEG_URL = 'https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip'
local FFMPEG_SHA_URL = FFMPEG_URL .. '.sha256'
local INGEST = 'rtmp://live.twitch.tv/app/'
local DASHBOARD_URL = 'https://dashboard.twitch.tv/settings/stream'
local TWITCH_SCOPES = 'channel:read:stream_key channel:manage:broadcast'
local SITE = 'mythosot.com.br'
local POLL_MS = 3000
local INSTALL_TIMEOUT = 15 * 60 -- seconds

local QUALITIES = {
    { label = '720p 30 fps (3.000 kbps)', height = 720, fps = 30, kbps = 3000 },
    { label = '1080p 30 fps (4.500 kbps)', height = 1080, fps = 30, kbps = 4500 },
    { label = '480p 30 fps (1.500 kbps)', height = 480, fps = 30, kbps = 1500 },
}

-- FFmpeg's encoders; x264 on two threads at most, so the game keeps its frames
local ENCODER_ARGS = {
    libx264 = '-c:v libx264 -preset veryfast -tune zerolatency -threads 2',
    h264_nvenc = '-c:v h264_nvenc -preset p4 -tune ll -rc cbr',
    h264_amf = '-c:v h264_amf -usage lowlatency -rc cbr',
    h264_qsv = '-c:v h264_qsv -preset veryfast',
}
local ENCODER_NAMES = {
    libx264 = 'processador', h264_nvenc = 'placa NVIDIA', h264_amf = 'placa AMD', h264_qsv = 'Intel Quick Sync',
}
local ENCODERS = {
    { label = 'Automático', name = 'auto' },
    { label = 'Processador (x264)', name = 'libx264' },
    { label = 'Placa NVIDIA', name = 'h264_nvenc' },
    { label = 'Placa AMD', name = 'h264_amf' },
    { label = 'Intel Quick Sync', name = 'h264_qsv' },
}

local GOOD, BAD, PLAIN, DIM, BRIGHT = '#44ad25', '#d33c3c', '#c0c0c0', '#909090', '#ffffff'

local window, button
local server = {} -- the last { live = ... } of the server
local account = { state = 'none' } -- none | waiting | ok | error (+ login, id, code, uri, msg)
local phase = 'idle' -- idle | starting | streaming
local phaseSince = 0
local install = 'none' -- none | running | done
local installSince = 0
local pendingStart = false -- start once FFmpeg is there and the server has the channel
local manualOpen = false
local ffmpegText, ffmpegColor = '', PLAIN
local pollEvent
local lastFrames, lastDrop = 0, 0

-- the fonts draw one glyph per byte (Latin-1); this file and the server's JSON are UTF-8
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

local function isWindows()
    return g_app.getOs() == 'windows'
end

local function send(data)
    local protocol = g_game.getProtocolGame()
    if protocol and g_game.isOnline() then
        protocol:sendExtendedJSONOpcode(OPCODE, data)
    end
end

local function twitchApp()
    local cid = tostring(server.cid or '')
    return cid:match('^%w+$') and cid or nil
end

-- ---------------------------------------------------------------- files

-- the physical folder (Windows path) and the same files seen by g_resources
local function liveDir()
    return g_resources.getWriteDir():gsub('/', '\\'):gsub('\\+$', '') .. '\\live'
end

local function readLive(name)
    local ok, text = pcall(g_resources.readFileContents, '/live/' .. name)
    return ok and text or nil
end

local function liveExists(name)
    local ok, exists = pcall(g_resources.fileExists, '/live/' .. name)
    return ok and exists
end

local function removeLive(name)
    pcall(g_resources.deleteFile, '/live/' .. name)
end

-- "key=value" lines
local function readPairs(name)
    local out = {}
    for line in (readLive(name) or ''):gmatch('[^\r\n]+') do
        local k, v = line:match('^([%w_]+)=(.*)$')
        if k then
            out[k] = v
        end
    end
    return out
end

-- ---------------------------------------------------------------- PowerShell

-- UTF-8 (or a Latin-1 byte, as the client's own texts) to UTF-16LE, for -EncodedCommand
local function utf16le(text)
    local out, i, n = {}, 1, #text
    local function cont(k)
        local b = text:byte(k)
        return b and b >= 0x80 and b < 0xC0
    end
    while i <= n do
        local c = text:byte(i)
        local code, size = c, 1
        if c >= 0xE0 and c < 0xF0 and cont(i + 1) and cont(i + 2) then
            code, size = (c % 16) * 4096 + (text:byte(i + 1) % 64) * 64 + text:byte(i + 2) % 64, 3
        elseif c >= 0xC2 and c < 0xE0 and cont(i + 1) then
            code, size = (c % 32) * 64 + text:byte(i + 1) % 64, 2
        end
        out[#out + 1] = string.char(code % 256, math.floor(code / 256) % 256)
        i = i + size
    end
    return table.concat(out)
end

local B64 = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/'
local function base64(data)
    local out = {}
    for i = 1, #data, 3 do
        local a, b, c = data:byte(i, i + 2)
        local n = a * 65536 + (b or 0) * 256 + (c or 0)
        local s = ''
        for k = 3, 0, -1 do
            local v = math.floor(n / 64 ^ k) % 64 + 1
            s = s .. B64:sub(v, v)
        end
        if not b then
            s = s:sub(1, 2) .. '=='
        elseif not c then
            s = s:sub(1, 3) .. '='
        end
        out[#out + 1] = s
    end
    return table.concat(out)
end

-- a PowerShell single-quoted literal
local function psq(text)
    return "'" .. tostring(text):gsub("'", "''") .. "'"
end

local function powershell(lines)
    local script = type(lines) == 'table' and table.concat(lines, ' ') or lines
    return g_platform.spawnProcess('powershell', {
        '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-WindowStyle', 'Hidden',
        '-EncodedCommand', base64(utf16le(script)),
    })
end

local function psHead()
    return "$ProgressPreference='SilentlyContinue'; [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12;"
        .. ' $d=' .. psq(liveDir()) .. '; New-Item -ItemType Directory -Force -Path $d | Out-Null;'
end

-- ---------------------------------------------------------------- polling

local poll

local function stopPolling()
    if pollEvent then
        removeEvent(pollEvent)
        pollEvent = nil
    end
end

local function busy()
    return account.state == 'waiting' or install == 'running' or phase ~= 'idle'
end

local function startPolling()
    stopPolling()
    if busy() then
        pollEvent = scheduleEvent(poll, POLL_MS)
    end
end

-- ---------------------------------------------------------------- the window

local function setFfmpeg(text, color)
    ffmpegText, ffmpegColor = text, color or PLAIN
    if window then
        window.ffmpegLine:setText(ffmpegText)
        window.ffmpegLine:setColor(ffmpegColor)
    end
end

local function connected()
    return account.state == 'ok' and twitchApp() ~= nil
end

local REASONS = {
    offline = 'Twitch: a live ainda não aparece no ar (a Twitch leva 1 ou 2 minutos para mostrar).',
    category = 'Twitch: no ar, mas fora da categoria Tibia.',
    title = 'Twitch: no ar, mas sem "Mythos" no título.',
}

local function render()
    if not window then
        return
    end
    local s = server
    local channel = s.channel or ''
    local app = twitchApp()
    local streaming = phase == 'starting' or phase == 'streaming'

    -- the account
    window.authCode:setText('')
    if not isWindows() then
        window.accountLine:setText(tr('A transmissão pelo client só funciona no client do Windows.'))
        window.accountLine:setColor(DIM)
        window.connectButton:setVisible(false)
    elseif account.state == 'ok' then
        window.accountLine:setText(tr('Conectado como twitch.tv/%s.', account.login or '?'))
        window.accountLine:setColor(GOOD)
        window.connectButton:setVisible(true)
        window.connectButton:setText(tr('Desconectar'))
    elseif account.state == 'waiting' then
        window.accountLine:setText(tr('Confirme na página da Twitch que abriu (clique em Autorizar).'))
        window.accountLine:setColor(PLAIN)
        window.connectButton:setVisible(true)
        window.connectButton:setText(tr('Abrir de novo'))
        window.authCode:setText(tr('Código: %s', account.code or '...'))
    elseif app then
        window.accountLine:setText(account.state == 'error' and tr('Não deu para conectar: %s', account.msg or '?')
            or tr('Conecte a sua conta da Twitch: a chave, o título e a categoria ficam automáticos.'))
        window.accountLine:setColor(account.state == 'error' and BAD or PLAIN)
        window.connectButton:setVisible(true)
        window.connectButton:setText(tr('Conectar com a Twitch'))
    else
        window.accountLine:setText(tr('Cole o seu canal e a chave de transmissão abaixo.'))
        window.accountLine:setColor(PLAIN)
        window.connectButton:setVisible(false)
    end
    window.connectButton:setEnabled(not streaming)

    -- the manual panel: open by choice, or when there is no app to connect with
    local manual = isWindows() and account.state ~= 'ok' and (manualOpen or not app)
    window.manual:setVisible(manual)
    window.manual:setHeight(manual and 104 or 0)
    window.manualButton:setVisible(isWindows() and app ~= nil and account.state ~= 'ok')
    window.manualButton:setText(tr(manualOpen and 'Voltar' or 'Colar a chave'))
    window.linkButton:setText(tr(channel ~= '' and 'Trocar' or 'Vincular'))
    if manual and channel ~= '' and not window.channel:isFocused() and window.channel:getText() == '' then
        window.channel:setText(channel)
    end
    window.streamKey:setEnabled(not streaming)

    -- the channel's confirmation
    if channel == '' then
        window.codeLine:setText('')
    elseif (s.verified or 0) == 1 then
        window.codeLine:setText(tr('Canal confirmado: twitch.tv/%s.', channel))
        window.codeLine:setColor(GOOD)
    elseif connected() then
        window.codeLine:setText(tr('Na primeira live o título leva o código %s: é assim que o servidor confirma o canal.', s.code or ''))
        window.codeLine:setColor(DIM)
    else
        window.codeLine:setText(tr('Na primeira live, coloque no título da Twitch: Mythos %s. Depois basta "Mythos".', s.code or ''))
        window.codeLine:setColor(PLAIN)
    end

    -- Twitch and the bonus
    local twitch = ''
    if channel ~= '' and (s.streaming or 0) == 1 then
        if (s.twitch or 0) == 1 then
            twitch = string.format('Twitch: no ar, %d espectador%s.', tonumber(s.viewers) or 0, (tonumber(s.viewers) or 0) == 1 and '' or 'es')
        elseif s.reason == 'code' then
            twitch = string.format('Twitch: no ar, mas falta o código %s no título.', s.code or '')
        else
            twitch = REASONS[s.reason or ''] or REASONS.offline
        end
    end
    window.twitchLine:setText(tr(twitch))
    window.twitchLine:setColor((s.twitch or 0) == 1 and GOOD or PLAIN)
    local bonus = s.bonus or { experience = 10, loot = 10 }
    if (s.active or 0) == 1 then
        window.bonusLine:setText(tr('Bônus ativo: +%d%% de experiência e +%d%% de loot.', bonus.experience or 10, bonus.loot or 10))
        window.bonusLine:setColor(GOOD)
    else
        window.bonusLine:setText(tr('O bônus liga sozinho quando a Twitch mostrar a live.'))
        window.bonusLine:setColor(DIM)
    end

    window.ffmpegLine:setText(ffmpegText)
    window.ffmpegLine:setColor(ffmpegColor)
    window.startButton:setText(tr(streaming and 'Parar live' or 'Iniciar live'))
    window.startButton:setEnabled(isWindows() and not (pendingStart and not streaming))
    window.quality:setEnabled(not streaming)
    window.encoder:setEnabled(not streaming)
    if button then
        button:setOn((s.active or 0) == 1 or phase == 'streaming')
    end
end

local function setPhase(name)
    phase = name
    phaseSince = os.time()
    render()
end

-- ---------------------------------------------------------------- FFmpeg

local function ffmpegArgs()
    local q = QUALITIES[g_settings.getNumber('live.quality', 1)] or QUALITIES[1]
    local e = ENCODERS[g_settings.getNumber('live.encoder', 1)] or ENCODERS[1]
    return table.concat({
        -- one stats line every 10 s: the log stays small over hours
        '-hide_banner -loglevel warning -stats -stats_period 10',
        -- short input queues: a slow moment drops frames instead of piling memory
        string.format('-f gdigrab -thread_queue_size 64 -framerate %d -draw_mouse 1 -i "title=%s"', q.fps, (g_app.getName():gsub('"', ''))),
        '-f lavfi -thread_queue_size 64 -i anullsrc=channel_layout=stereo:sample_rate=44100 -map 0:v -map 1:a',
        string.format('-vf "scale=-2:%d:flags=bilinear,format=nv12"', q.height),
        e.name == 'auto' and '{ENC}' or ENCODER_ARGS[e.name],
        string.format('-b:v %dk -maxrate %dk -bufsize %dk -g %d', q.kbps, q.kbps, q.kbps * 2, q.fps * 2),
        '-c:a aac -b:a 128k -ar 44100',
        '-max_muxing_queue_size 512 -flvflags no_duration_filesize -f flv',
        INGEST .. '{KEY}',
    }, ' ')
end

-- the title the client puts on the channel: "Mythos", the code until the
-- server has confirmed the channel, the character and the site
local function liveTitle()
    local name = g_game.getCharacterName and g_game.getCharacterName() or ''
    local code = (server.verified or 0) == 1 and '' or (' ' .. (server.code or ''))
    return string.format('Mythos%s | %s | %s', code, name ~= '' and name or 'Mythos', SITE):sub(1, 140)
end

-- what the last lines of FFmpeg say, in the player's words; `fatal` ones end
-- the retries at once (nothing a reconnect would fix)
local FFMPEG_ERRORS = {
    { 'Unknown encoder', 'Este codificador não existe neste PC. Escolha "Automático".', true },
    { 'nvcuda', 'Não há placa NVIDIA neste PC. Escolha "Automático".', true },
    { 'No NVENC', 'A placa NVIDIA não transmite em H.264. Escolha "Automático".', true },
    { 'amf', 'A placa AMD não respondeu. Escolha "Automático".', true },
    { 'qsv', 'O Intel Quick Sync não respondeu. Escolha "Automático".', true },
    { "Can't find window", 'O FFmpeg não achou a janela do jogo. Deixe o jogo aberto, sem minimizar.', true },
    { 'Input/output error', 'A Twitch recusou a conexão. Confira a chave de transmissão.', false },
    { 'Connection refused', 'A Twitch recusou a conexão. Confira a chave e a internet.', false },
    { 'Error opening output', 'A Twitch recusou a conexão. Confira a chave de transmissão.', false },
}

-- the last stats line and any known error, from the 2 KB tail the
-- PowerShell copies every 5 s (never the whole log, which grows for hours)
local function readTail()
    local tail = readLive('ffmpeg.tail') or ''
    local stats = { frames = nil }
    for frame, fps, rest in tail:gmatch('frame=%s*(%d+)%s+fps=%s*([%d%.]+)([^\r\n]*)') do
        stats.frames, stats.fps = tonumber(frame), tonumber(fps)
        stats.drop = tonumber(rest:match('drop=%s*(%d+)')) or 0
        stats.speed = tonumber(rest:match('speed=%s*([%d%.]+)x'))
    end
    local low = tail:lower()
    for _, rule in ipairs(FFMPEG_ERRORS) do
        if low:find(rule[1]:lower(), 1, true) then
            return stats, rule[2], rule[3]
        end
    end
    return stats
end

-- ask the PowerShell to end FFmpeg and not start it again
local function signalStop()
    if not pcall(g_resources.writeFileContents, '/live/ffmpeg.stop', 'stop') then
        powershell(psHead() .. " Set-Content -Path (Join-Path $d 'ffmpeg.stop') -Value 'stop'")
    end
end

local function manualKey()
    local key = g_settings.getString('live.key', '')
    if key ~= '' then
        local ok, plain = pcall(g_crypt.decrypt, key)
        key = ok and plain or ''
    end
    return key
end

local function encoderMap()
    local parts = {}
    for name, args in pairs(ENCODER_ARGS) do
        parts[#parts + 1] = psq(name) .. '=' .. psq(args)
    end
    return '@{' .. table.concat(parts, '; ') .. '}'
end

local function launch()
    pendingStart = false
    local viaTwitch = connected()
    local key = viaTwitch and '' or manualKey()
    if not viaTwitch and key == '' then
        setFfmpeg(tr('Cole a sua chave de transmissão da Twitch antes de iniciar.'), BAD)
        return render()
    end
    g_window.setTitle(g_app.getName())
    for _, name in ipairs({ 'ffmpeg.tail', 'ffmpeg.exit', 'ffmpeg.stop', 'ffmpeg.state' }) do
        removeLive(name)
    end
    local lines = {
        psHead(),
        "$ff=Join-Path $d 'ffmpeg.exe'; $log=Join-Path $d 'ffmpeg.log'; $tail=Join-Path $d 'ffmpeg.tail';",
        "$st=Join-Path $d 'ffmpeg.state'; $stop=Join-Path $d 'ffmpeg.stop'; $exit=Join-Path $d 'ffmpeg.exit';",
        '$a=' .. psq(ffmpegArgs()) .. '; $client=' .. g_platform.getProcessId() .. '; $tries=0;',
        'function Fail($m) { Set-Content -Path $st -Value (' .. "'erro ' + $m); Set-Content -Path $exit -Value 'fim'; exit };",
    }
    if viaTwitch then
        -- a fresh token from the saved one, then the key, the category and the title
        lines[#lines + 1] = table.concat({
            "Set-Content -Path $st -Value 'twitch';",
            '$cid=' .. psq(twitchApp()) .. '; $bid=' .. psq(account.id or '') .. '; $title=' .. psq(liveTitle()) .. ";",
            "$tf=Join-Path $d 'twitch.token';",
            "try { $ErrorActionPreference='Stop';",
            '  $rt=[Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR((Get-Content $tf | ConvertTo-SecureString)));',
            "  $t=Invoke-RestMethod -Method Post -Uri 'https://id.twitch.tv/oauth2/token' -Body @{client_id=$cid; grant_type='refresh_token'; refresh_token=$rt};",
            '  Set-Content -Path $tf -Value (ConvertTo-SecureString $t.refresh_token -AsPlainText -Force | ConvertFrom-SecureString);',
            "  $h=@{Authorization=('Bearer ' + $t.access_token); 'Client-Id'=$cid};",
            "  $key=(Invoke-RestMethod -Uri ('https://api.twitch.tv/helix/streams/key?broadcaster_id=' + $bid) -Headers $h).data[0].stream_key;",
            "  $g=(Invoke-RestMethod -Uri 'https://api.twitch.tv/helix/games?name=Tibia' -Headers $h).data[0].id;",
            '  $body=[Text.Encoding]::UTF8.GetBytes((@{title=$title; game_id=$g} | ConvertTo-Json));',
            "  Invoke-RestMethod -Method Patch -Uri ('https://api.twitch.tv/helix/channels?broadcaster_id=' + $bid) -Headers $h -ContentType 'application/json; charset=utf-8' -Body $body | Out-Null;",
            "  $ErrorActionPreference='Continue'",
            '} catch { Fail ($_.Exception.Message) };',
            "if (-not $key) { Fail 'a Twitch nao devolveu a chave' };",
        }, ' ')
    else
        lines[#lines + 1] = '$key=' .. psq(key) .. ';'
    end
    lines[#lines + 1] = table.concat({
        "$a=$a.Replace('{KEY}', $key);",
        -- the automatic encoder: the video card if it encodes, else x264; tested once
        "if ($a.Contains('{ENC}')) { $map=" .. encoderMap() .. "; $ef=Join-Path $d 'encoder.txt';",
        "  $enc=''; if (Test-Path $ef) { $enc=(Get-Content $ef | Select-Object -First 1).Trim() };",
        "  if (-not $map.ContainsKey($enc)) { Set-Content -Path $st -Value 'testando'; $enc='libx264';",
        "    foreach ($n in 'h264_nvenc','h264_amf','h264_qsv') { & $ff -hide_banner -loglevel quiet -f lavfi -i testsrc2=size=1280x720:rate=30 -t 1 -c:v $n -f null -; if ($LASTEXITCODE -eq 0) { $enc=$n; break } };",
        '    Set-Content -Path $ef -Value $enc };',
        "  $a=$a.Replace('{ENC}', $map[$enc]) };",
    }, ' ')
    -- the supervisor
    lines[#lines + 1] = table.concat({
        'function Copy-Tail { try { $fs=[IO.File]::Open($log,[IO.FileMode]::Open,[IO.FileAccess]::Read,[IO.FileShare]::ReadWrite);',
        '  $n=[Math]::Min($fs.Length,2048); [void]$fs.Seek(-$n,[IO.SeekOrigin]::End); $b=New-Object byte[] $n; [void]$fs.Read($b,0,$n); $fs.Close();',
        '  [IO.File]::WriteAllBytes($tail,$b) } catch {} };',
        'function Must-Stop { (Test-Path $stop) -or -not (Get-Process -Id $client -ErrorAction SilentlyContinue) };',
        'while ($true) {',
        "  $p=Start-Process -FilePath $ff -ArgumentList $a -NoNewWindow -PassThru -RedirectStandardError $log -RedirectStandardOutput (Join-Path $d 'ffmpeg.out');",
        "  try { $p.PriorityClass='BelowNormal' } catch {};",
        "  Set-Content -Path (Join-Path $d 'ffmpeg.pid') -Value $p.Id; Set-Content -Path $st -Value ('rodando ' + $tries); $start=Get-Date;",
        '  while (-not $p.HasExited) { if (Must-Stop) { Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue; break }; Copy-Tail; Start-Sleep -Seconds 5 };',
        '  Copy-Tail; if (Must-Stop) { break };',
        '  if (((Get-Date)-$start).TotalSeconds -gt 120) { $tries=0 }; $tries++; if ($tries -gt 5) { break };',
        "  Set-Content -Path $st -Value ('reconectando ' + $tries); Start-Sleep -Seconds (5*$tries)",
        '};',
        "Remove-Item $stop -ErrorAction SilentlyContinue; Set-Content -Path $exit -Value 'fim'",
    }, ' ')
    if not powershell(lines) then
        setFfmpeg(tr('O Windows não deixou abrir o PowerShell para iniciar a live.'), BAD)
        return render()
    end
    lastFrames, lastDrop = 0, 0
    setFfmpeg(tr(viaTwitch and 'Preparando o canal na Twitch...' or 'Conectando à Twitch...'), PLAIN)
    setPhase('starting')
    startPolling()
end

-- the download of FFmpeg, in the background
local function startInstall()
    if install == 'running' or liveExists('ffmpeg.exe') then
        return
    end
    local ok = powershell({
        psHead(), "$ErrorActionPreference='Stop'; $s=Join-Path $d 'setup.txt'; Set-Content -Path $s -Value 'baixando';",
        "try { $z=Join-Path $d 'ffmpeg.zip';",
        '  Invoke-WebRequest -UseBasicParsing -Uri ' .. psq(FFMPEG_URL) .. ' -OutFile $z;',
        '  $c=(Invoke-WebRequest -UseBasicParsing -Uri ' .. psq(FFMPEG_SHA_URL) .. ').Content;',
        '  if ($c -is [byte[]]) { $c=[Text.Encoding]::ASCII.GetString($c) };',
        "  $want=($c.Trim() -split '\\s+')[0].ToUpper();",
        "  if ((Get-FileHash -Path $z -Algorithm SHA256).Hash -ne $want) { throw 'o arquivo baixado nao confere (SHA-256)' };",
        "  Set-Content -Path $s -Value 'extraindo';",
        "  $x=Join-Path $d 'x'; Remove-Item -Recurse -Force $x -ErrorAction SilentlyContinue;",
        '  Expand-Archive -Force -Path $z -DestinationPath $x;',
        '  $f=Get-ChildItem -Recurse -Path $x -Filter ffmpeg.exe | Select-Object -First 1;',
        "  Move-Item -Force -Path $f.FullName -Destination (Join-Path $d 'ffmpeg.exe');",
        '  Remove-Item -Recurse -Force $x, $z;',
        "  Set-Content -Path $s -Value 'pronto'",
        "} catch { Set-Content -Path $s -Value ('erro: ' + $_.Exception.Message) }",
    })
    if ok then
        install, installSince = 'running', os.time()
        startPolling()
    end
end

local function stopStream(quiet)
    if phase ~= 'idle' then
        signalStop()
        send({ a = 'stop' })
    end
    pendingStart = false
    if not quiet then
        setFfmpeg(tr('Live parada.'), DIM)
    end
    setPhase('idle')
end

-- ---------------------------------------------------------------- the Twitch account

local function loadAccount()
    local login, id = g_settings.getString('live.login', ''), g_settings.getString('live.bid', '')
    if login ~= '' and id ~= '' and liveExists('twitch.token') then
        account = { state = 'ok', login = login, id = id }
    else
        account = { state = 'none' }
    end
end

local function startAuth()
    local cid = twitchApp()
    if not cid then
        return
    end
    removeLive('twitch-auth.cancel')
    removeLive('twitch-auth.txt')
    local ok = powershell({
        psHead(), "$ErrorActionPreference='Stop'; $f=Join-Path $d 'twitch-auth.txt';",
        '$cid=' .. psq(cid) .. '; $sc=' .. psq(TWITCH_SCOPES) .. ';',
        "try { $r=Invoke-RestMethod -Method Post -Uri 'https://id.twitch.tv/oauth2/device' -Body @{client_id=$cid; scopes=$sc};",
        '  Set-Content -Path $f -Value ("state=waiting`ncode=" + $r.user_code + "`nuri=" + $r.verification_uri);',
        '  $until=(Get-Date).AddSeconds($r.expires_in); $t=$null;',
        '  while ((Get-Date) -lt $until) { Start-Sleep -Seconds ([Math]::Max(5, $r.interval));',
        "    if (Test-Path (Join-Path $d 'twitch-auth.cancel')) { Set-Content -Path $f -Value 'state=none'; exit };",
        "    try { $t=Invoke-RestMethod -Method Post -Uri 'https://id.twitch.tv/oauth2/token' -Body @{client_id=$cid; scopes=$sc; device_code=$r.device_code; grant_type='urn:ietf:params:oauth:grant-type:device_code'}; break }",
        "    catch { if (\"$($_.ErrorDetails.Message)\" -notmatch 'authorization_pending|slow_down') { throw } } };",
        "  if (-not $t) { throw 'o codigo expirou, clique em Conectar de novo' };",
        "  $u=(Invoke-RestMethod -Uri 'https://api.twitch.tv/helix/users' -Headers @{Authorization=('Bearer ' + $t.access_token); 'Client-Id'=$cid}).data[0];",
        "  Set-Content -Path (Join-Path $d 'twitch.token') -Value (ConvertTo-SecureString $t.refresh_token -AsPlainText -Force | ConvertFrom-SecureString);",
        '  Set-Content -Path $f -Value ("state=ok`nlogin=" + $u.login + "`nid=" + $u.id)',
        '} catch { Set-Content -Path $f -Value ("state=error`nmsg=" + $_.Exception.Message) }',
    })
    if not ok then
        account = { state = 'error', msg = tr('o Windows não deixou abrir o PowerShell') }
        return render()
    end
    account = { state = 'waiting' }
    -- FFmpeg comes down while the player authorizes
    startInstall()
    startPolling()
    render()
end

local function pollAuth()
    local r = readPairs('twitch-auth.txt')
    if r.state == 'waiting' and r.code and account.code ~= r.code then
        account.code, account.uri = r.code, r.uri
        if r.uri and r.uri:match('^https://') then
            g_platform.openUrl(r.uri)
        end
    elseif r.state == 'ok' and r.login and r.id then
        account = { state = 'ok', login = r.login:lower(), id = r.id }
        g_settings.set('live.login', account.login)
        g_settings.set('live.bid', account.id)
        send({ a = 'link', channel = account.login })
        setFfmpeg(tr('Conta conectada. Clique em Iniciar live quando quiser.'), GOOD)
    elseif r.state == 'error' then
        account = { state = 'error', msg = latin1(r.msg or '?'):sub(1, 90) }
    elseif r.state == 'none' then
        account = { state = 'none' }
    end
end

local function pollInstall()
    local setup = (readLive('setup.txt') or ''):gsub('%s+$', '')
    if setup == 'pronto' and liveExists('ffmpeg.exe') then
        install = 'done'
        if pendingStart and (not connected() or server.channel == account.login) then
            return launch()
        end
    elseif setup:sub(1, 4) == 'erro' then
        install = 'none'
        pendingStart = false
        setFfmpeg(tr('Não deu para baixar o FFmpeg: %s', setup:sub(7)), BAD)
    elseif os.time() - installSince > INSTALL_TIMEOUT then
        install = 'none'
        pendingStart = false
        setFfmpeg(tr('O download do FFmpeg demorou demais. Tente de novo.'), BAD)
    elseif pendingStart or phase == 'idle' then
        setFfmpeg(tr(setup == 'extraindo' and 'Extraindo o FFmpeg...' or 'Baixando o FFmpeg (114 MB, só na primeira vez)...'), PLAIN)
    end
end

local function pollStream()
    local stats, err, fatal = readTail()
    local state = readLive('ffmpeg.state') or ''
    if liveExists('ffmpeg.exit') then
        send({ a = 'stop' })
        local twitchErr = state:match('^erro (.*)')
        if twitchErr and (twitchErr:find('401', 1, true) or twitchErr:find('400', 1, true) or twitchErr:lower():find('token', 1, true)) then
            -- the saved authorization expired (30 days unused) or was revoked
            g_settings.set('live.login', '')
            g_settings.set('live.bid', '')
            removeLive('twitch.token')
            account = { state = 'none' }
            setFfmpeg(tr('A conexão com a Twitch expirou. Clique em Conectar com a Twitch de novo.'), BAD)
        elseif twitchErr then
            setFfmpeg(tr('A Twitch não aceitou: %s', latin1(twitchErr):sub(1, 90)), BAD)
        else
            setFfmpeg(err and tr(err) or tr('A live parou.'), err and BAD or DIM)
        end
        return setPhase('idle')
    end
    if fatal then
        -- nothing a reconnect fixes: end the retries now (and forget a bad automatic pick)
        signalStop()
        removeLive('encoder.txt')
        return setFfmpeg(tr(err), BAD)
    end
    local retry = tonumber(state:match('reconectando (%d+)'))
    if state:match('^twitch') then
        setFfmpeg(tr('Preparando o canal na Twitch (chave, título e categoria)...'), PLAIN)
    elseif state:match('^testando') then
        setFfmpeg(tr('Testando a placa de vídeo (só na primeira vez)...'), PLAIN)
    elseif retry then
        setFfmpeg(tr('A conexão com a Twitch caiu; reconectando (%d de 5)...', retry), BAD)
    elseif stats.frames and stats.frames > 0 then
        if phase ~= 'streaming' then
            phase = 'streaming'
            send({ a = 'start' })
        end
        -- the share of frames lost since the last look, and FFmpeg's speed
        local sent, lost = stats.frames - lastFrames, (stats.drop or 0) - lastDrop
        lastFrames, lastDrop = stats.frames, stats.drop or 0
        local enc = ENCODER_NAMES[((readLive('encoder.txt') or ''):match('[%w_]+')) or ''] or ''
        if (stats.speed and stats.speed < 0.9) or (sent > 0 and lost > sent * 0.05) then
            setFfmpeg(tr('No ar, mas o PC não está dando conta (%d quadros perdidos). Baixe a qualidade.', stats.drop or 0), BAD)
        else
            setFfmpeg(tr('Transmitindo: %d fps%s.', math.floor((stats.fps or 0) + 0.5), enc ~= '' and (', pela ' .. enc) or ''), GOOD)
        end
    elseif err then
        setFfmpeg(tr(err), BAD)
    elseif os.time() - phaseSince > 60 then
        setFfmpeg(tr('O FFmpeg ainda não começou a enviar. Confira a chave e o codificador.'), BAD)
    end
end

-- every look runs guarded: a fault here must never stop the game
poll = function()
    pollEvent = nil
    local ok, fault = pcall(function()
        if account.state == 'waiting' then
            pollAuth()
        end
        if install == 'running' then
            pollInstall()
        end
        if phase ~= 'idle' then
            pollStream()
        end
    end)
    if not ok then
        g_logger.error('[game_live] ' .. tostring(fault))
    end
    render()
    startPolling()
end

-- ---------------------------------------------------------------- buttons

function toggleStream()
    if not window or not isWindows() then
        return
    end
    if phase ~= 'idle' then
        return stopStream()
    end
    if connected() then
        if server.channel ~= account.login then
            send({ a = 'link', channel = account.login })
        end
    else
        local key = window.streamKey:getText():gsub('%s', '')
        if key ~= '' then
            g_settings.set('live.key', g_crypt.encrypt(key))
            window.streamKey:setText('')
        end
        if (server.channel or '') == '' then
            setFfmpeg(tr('Vincule o seu canal da Twitch primeiro.'), BAD)
            return render()
        end
        if manualKey() == '' then
            setFfmpeg(tr('Cole a sua chave de transmissão da Twitch antes de iniciar.'), BAD)
            return render()
        end
    end
    if liveExists('ffmpeg.exe') and (not connected() or server.channel == account.login) then
        return launch()
    end
    -- wait for the download, or for the server to hold the channel
    pendingStart = true
    startInstall()
    if install ~= 'running' and liveExists('ffmpeg.exe') then
        setFfmpeg(tr('Vinculando o canal no servidor...'), PLAIN)
    end
    render()
    startPolling()
end

function connectOrDisconnect()
    if account.state == 'ok' then
        g_settings.set('live.login', '')
        g_settings.set('live.bid', '')
        removeLive('twitch.token')
        account = { state = 'none' }
        send({ a = 'unlink' })
        setFfmpeg(tr('Conta da Twitch desconectada deste PC.'), DIM)
        return render()
    elseif account.state == 'waiting' and account.uri then
        return g_platform.openUrl(account.uri)
    end
    startAuth()
end

function toggleManual()
    manualOpen = not manualOpen
    render()
end

function link()
    if window then
        send({ a = 'link', channel = window.channel:getText() })
    end
end

function openDashboard()
    g_platform.openUrl(DASHBOARD_URL)
end

local function onOpcode(protocol, opcode, data)
    if type(data) ~= 'table' or type(data.live) ~= 'table' then
        return
    end
    server = data.live
    if pendingStart and install ~= 'running' and liveExists('ffmpeg.exe') and phase == 'idle'
        and (not connected() or server.channel == account.login) then
        launch()
    end
    render()
end

function hide()
    if window then
        window:hide()
    end
    render()
end

function show()
    if not window then
        return
    end
    window:show()
    window:raise()
    window:focus()
    send({ a = 'status' })
    render()
end

function toggle()
    if window and window:isVisible() then
        hide()
    else
        show()
    end
end

local function buildWindow()
    window = g_ui.createWidget('LiveWindow', rootWidget)
    window:hide()
    window:setText(tr('Live na Twitch'))
    window.intro:setText(tr('Transmita o jogo na sua Twitch direto do client e ganhe +10% de experiência e +10% de loot enquanto a live estiver no ar.'))
    window.channelCaption:setText(tr('Canal da Twitch'))
    window.keyCaption:setText(tr('Chave de transmissão (fica só neste PC)'))
    window.keyButton:setText(tr('Pegar a chave'))
    window.qualityCaption:setText(tr('Qualidade e codificador'))
    window.closeButton:setText(tr('Fechar'))
    for i, q in ipairs(QUALITIES) do
        window.quality:addOption(tr(q.label), i)
    end
    for i, e in ipairs(ENCODERS) do
        window.encoder:addOption(tr(e.label), i)
    end
    window.quality:setCurrentIndex(math.max(1, math.min(#QUALITIES, g_settings.getNumber('live.quality', 1))))
    window.encoder:setCurrentIndex(math.max(1, math.min(#ENCODERS, g_settings.getNumber('live.encoder', 1))))
    window.quality.onOptionChange = function(_, _, data) g_settings.set('live.quality', data) end
    window.encoder.onOptionChange = function(_, _, data) g_settings.set('live.encoder', data) end
    setFfmpeg(isWindows() and tr('Pronto para transmitir.') or '', DIM)
    render()
end

local function onGameStart()
    loadAccount()
    send({ a = 'status' })
    -- a stream still running from before this login (the client did not close)
    if isWindows() and liveExists('ffmpeg.pid') and not liveExists('ffmpeg.exit') then
        phase, phaseSince = 'starting', os.time()
        startPolling()
    end
end

local function onGameEnd()
    stopStream(true)
    server = {}
    hide()
end

function init()
    g_ui.importStyle('live')
    loadAccount()
    buildWindow()
    button = modules.client_topmenu.addRightGameToggleButton('liveButton', tr('Live na Twitch'), '/game_live/images/live', toggle)
    ProtocolGame.registerExtendedJSONOpcode(OPCODE, onOpcode)
    connect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
    if g_game.isOnline() then
        onGameStart()
    end
end

function terminate()
    disconnect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
    ProtocolGame.unregisterExtendedJSONOpcode(OPCODE)
    stopPolling()
    if button then
        button:destroy()
        button = nil
    end
    if window then
        window:destroy()
        window = nil
    end
end
