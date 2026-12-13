-- Live na Twitch: the player streams the game to his Twitch channel from the
-- client and, while the live is on the air (Tibia category, "Mythos" in the
-- title), the server gives +10% experience and +10% loot (the owner,
-- 2026-12-13: "streamar pelo proprio client linkando com a twitch e isso dar
-- 10% de xp e 10% de loot bonus"; the server's scripts/live/live.lua and
-- tools/deploy/twitch-sync.php decide the bonus, this window only shows it).
--
-- How the stream runs (Windows client only):
--   - FFmpeg is not shipped with the client: the first live downloads the
--     gyan.dev "release essentials" build (about 114 MB, once), checks its
--     SHA-256 against the one gyan.dev publishes and keeps ffmpeg.exe in
--     <write dir>/live/.
--   - FFmpeg captures the game's window (gdigrab, by the window's title, which
--     this module sets to the client's name) with a silent audio track and
--     sends it to rtmp://live.twitch.tv/app/<stream key>.
--   - Everything runs through a hidden PowerShell (-EncodedCommand, so no
--     quoting reaches the shell): it starts FFmpeg, writes its pid, watches
--     the client and stops FFmpeg when the client closes, and writes
--     ffmpeg.exit when FFmpeg ends. This module reads ffmpeg.log and those
--     files to show the state.
--   - The stream key stays on this PC only (g_settings, encrypted with the
--     machine's key by g_crypt); the server never sees it.
--
-- The server talks on extended opcode OPCODE (JSON): this module sends
-- { a = "status" | "link" (channel) | "unlink" | "start" | "stop" } and gets
-- { live = { channel, code, verified, streaming, twitch, reason, title,
-- viewers, active, bonus } }.

local OPCODE = 160
local FFMPEG_URL = 'https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip'
local FFMPEG_SHA_URL = FFMPEG_URL .. '.sha256'
local INGEST = 'rtmp://live.twitch.tv/app/'
local DASHBOARD_URL = 'https://dashboard.twitch.tv/settings/stream'
local POLL_MS = 5000
local INSTALL_TIMEOUT = 15 * 60 -- seconds

local QUALITIES = {
    { label = '720p 30 fps (3.000 kbps)', height = 720, fps = 30, kbps = 3000 },
    { label = '1080p 30 fps (4.500 kbps)', height = 1080, fps = 30, kbps = 4500 },
    { label = '480p 30 fps (1.500 kbps)', height = 480, fps = 30, kbps = 1500 },
}

local ENCODERS = {
    -- x264 on two threads at most, so the game keeps its frames
    { label = 'Processador (x264)', args = '-c:v libx264 -preset veryfast -tune zerolatency -threads 2' },
    { label = 'Placa NVIDIA', args = '-c:v h264_nvenc -preset p4 -tune ll -rc cbr' },
    { label = 'Placa AMD', args = '-c:v h264_amf -usage lowlatency -rc cbr' },
    { label = 'Intel Quick Sync', args = '-c:v h264_qsv -preset veryfast' },
}

local GOOD, BAD, PLAIN, DIM = '#44ad25', '#d33c3c', '#c0c0c0', '#909090'

local window, button
local server = {} -- the last { live = ... } of the server
local phase = 'idle' -- idle | installing | starting | streaming
local phaseSince = 0
local ffmpegText, ffmpegColor = '', PLAIN
local pollEvent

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

-- ---------------------------------------------------------------- files

-- the physical folder (Windows path) and the same files seen by g_resources
local function liveDir()
    local dir = g_resources.getWriteDir():gsub('/', '\\'):gsub('\\+$', '')
    return dir .. '\\live'
end

local function readLive(name)
    local ok, text = pcall(g_resources.readFileContents, '/live/' .. name)
    return ok and text or nil
end

local function liveExists(name)
    local ok, exists = pcall(g_resources.fileExists, '/live/' .. name)
    return ok and exists
end

-- ---------------------------------------------------------------- PowerShell

-- UTF-8 (or a stray Latin-1 byte) to UTF-16LE, for -EncodedCommand
local function utf16le(text)
    local out, i, n = {}, 1, #text
    while i <= n do
        local c = text:byte(i)
        local code, size = c, 1
        if c >= 0xE0 and c < 0xF0 and i + 2 <= n then
            code, size = (c % 16) * 4096 + (text:byte(i + 1) % 64) * 64 + text:byte(i + 2) % 64, 3
        elseif c >= 0xC2 and c < 0xE0 and i + 1 <= n and text:byte(i + 1) >= 0x80 and text:byte(i + 1) < 0xC0 then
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

local function powershell(script)
    return g_platform.spawnProcess('powershell', {
        '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-WindowStyle', 'Hidden',
        '-EncodedCommand', base64(utf16le(script)),
    })
end

-- ---------------------------------------------------------------- state lines

local function setFfmpeg(text, color)
    ffmpegText, ffmpegColor = text, color or PLAIN
    if window then
        window.ffmpegLine:setText(ffmpegText)
        window.ffmpegLine:setColor(ffmpegColor)
    end
end

local function setPhase(name)
    phase = name
    phaseSince = os.time()
    if window then
        local busy = name == 'installing' or name == 'starting'
        window.startButton:setText(tr((name == 'streaming' or name == 'starting') and 'Parar live' or 'Iniciar live'))
        window.startButton:setEnabled(isWindows() and name ~= 'installing')
        window.quality:setEnabled(not busy and name ~= 'streaming')
        window.encoder:setEnabled(not busy and name ~= 'streaming')
        window.streamKey:setEnabled(not busy and name ~= 'streaming')
    end
end

local REASONS = {
    offline = 'Twitch: a live ainda não aparece no ar (a Twitch leva 1 ou 2 minutos para mostrar).',
    category = 'Twitch: no ar, mas fora da categoria Tibia. Troque a categoria no painel da Twitch.',
    title = 'Twitch: no ar, mas sem "Mythos" no título.',
}

local function render()
    if not window then
        return
    end
    local s = server
    local channel = s.channel or ''
    if channel ~= '' and not window.channel:isFocused() and window.channel:getText() == '' then
        window.channel:setText(channel)
    end
    window.linkButton:setText(tr(channel ~= '' and 'Trocar' or 'Vincular'))
    if channel == '' then
        window.codeLine:setText(tr('Vincule o canal da Twitch em que você vai transmitir.'))
        window.codeLine:setColor(DIM)
    elseif (s.verified or 0) == 1 then
        window.codeLine:setText(tr('Canal confirmado: twitch.tv/%s. Basta ter "Mythos" no título da live.', channel))
        window.codeLine:setColor(GOOD)
    else
        window.codeLine:setText(tr('Na primeira live, coloque no título: Mythos %s. Esse código prova que o canal é seu; depois basta "Mythos".', s.code or ''))
        window.codeLine:setColor(PLAIN)
    end

    local twitch
    if channel == '' then
        twitch = ''
    elseif (s.streaming or 0) ~= 1 then
        twitch = 'Twitch: inicie a live para o servidor conferir o canal.'
    elseif (s.twitch or 0) == 1 then
        twitch = string.format('Twitch: no ar, %d espectador%s.', tonumber(s.viewers) or 0, (tonumber(s.viewers) or 0) == 1 and '' or 'es')
    elseif s.reason == 'code' then
        twitch = string.format('Twitch: no ar, mas falta o código %s no título.', s.code or '')
    else
        twitch = REASONS[s.reason or ''] or REASONS.offline
    end
    window.twitchLine:setText(tr(twitch or ''))
    window.twitchLine:setColor((s.twitch or 0) == 1 and GOOD or PLAIN)

    local bonus = s.bonus or { experience = 10, loot = 10 }
    if (s.active or 0) == 1 then
        window.bonusLine:setText(tr('Bônus ativo: +%d%% de experiência e +%d%% de loot.', bonus.experience or 10, bonus.loot or 10))
        window.bonusLine:setColor(GOOD)
    else
        window.bonusLine:setText(tr('Bônus desligado. Ele liga sozinho quando a Twitch mostrar a live.'))
        window.bonusLine:setColor(DIM)
    end
    window.ffmpegLine:setText(ffmpegText)
    window.ffmpegLine:setColor(ffmpegColor)
    if button then
        button:setOn((s.active or 0) == 1 or phase == 'streaming')
    end
end

local function onOpcode(protocol, opcode, data)
    if type(data) ~= 'table' or type(data.live) ~= 'table' then
        return
    end
    server = data.live
    render()
end

-- ---------------------------------------------------------------- FFmpeg

local function ffmpegArgs(key)
    local q = QUALITIES[g_settings.getNumber('live.quality', 1)] or QUALITIES[1]
    local e = ENCODERS[g_settings.getNumber('live.encoder', 1)] or ENCODERS[1]
    local title = g_app.getName()
    return table.concat({
        -- one stats line every 10 s: the log stays small over hours
        '-hide_banner -loglevel warning -stats -stats_period 10',
        -- short input queues: a slow moment drops frames instead of piling memory
        string.format('-f gdigrab -thread_queue_size 64 -framerate %d -draw_mouse 1 -i "title=%s"', q.fps, (title:gsub('"', ''))),
        '-f lavfi -thread_queue_size 64 -i anullsrc=channel_layout=stereo:sample_rate=44100 -map 0:v -map 1:a',
        string.format('-vf "scale=-2:%d:flags=bilinear,format=nv12"', q.height),
        e.args,
        string.format('-b:v %dk -maxrate %dk -bufsize %dk -g %d', q.kbps, q.kbps, q.kbps * 2, q.fps * 2),
        '-c:a aac -b:a 128k -ar 44100',
        '-max_muxing_queue_size 512 -flvflags no_duration_filesize -f flv',
        INGEST .. key,
    }, ' ')
end

-- what the last lines of FFmpeg say, in the player's words; `fatal` ones end
-- the retries at once (nothing a reconnect would fix)
local FFMPEG_ERRORS = {
    { 'Unknown encoder', 'Este codificador não existe neste PC. Escolha "Processador (x264)".', true },
    { 'nvcuda', 'Não há placa NVIDIA neste PC. Escolha outro codificador.', true },
    { 'No NVENC', 'A placa NVIDIA não transmite em H.264. Escolha outro codificador.', true },
    { 'amf', 'A placa AMD não respondeu. Escolha outro codificador.', true },
    { 'qsv', 'O Intel Quick Sync não respondeu. Escolha outro codificador.', true },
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

local function stopPolling()
    if pollEvent then
        removeEvent(pollEvent)
        pollEvent = nil
    end
end

local poll

local function startPolling()
    stopPolling()
    pollEvent = scheduleEvent(poll, POLL_MS)
end

-- ask the PowerShell to end FFmpeg and not start it again
local function signalStop()
    local ok = pcall(g_resources.writeFileContents, '/live/ffmpeg.stop', 'stop')
    if not ok then
        powershell('$d=' .. psq(liveDir()) .. "; Set-Content -Path (Join-Path $d 'ffmpeg.stop') -Value 'stop'")
    end
end

local function launch()
    local key = g_settings.getString('live.key', '')
    if key ~= '' then
        local ok, plain = pcall(g_crypt.decrypt, key)
        key = ok and plain or ''
    end
    if key == '' then
        setFfmpeg(tr('Cole a sua chave de transmissão da Twitch antes de iniciar.'), BAD)
        return setPhase('idle')
    end
    g_window.setTitle(g_app.getName())
    pcall(g_resources.deleteFile, '/live/ffmpeg.tail')
    pcall(g_resources.deleteFile, '/live/ffmpeg.exit')
    pcall(g_resources.deleteFile, '/live/ffmpeg.stop')
    -- the supervisor: FFmpeg below the game's priority; its tail copied every
    -- 5 s; a dropped connection started again up to 5 times (5, 10, 15... s
    -- apart, the count reset after 2 minutes on the air); stopped by
    -- ffmpeg.stop or by the client closing
    local script = table.concat({
        '$d=' .. psq(liveDir()) .. ";",
        "$ff=Join-Path $d 'ffmpeg.exe'; $log=Join-Path $d 'ffmpeg.log'; $tail=Join-Path $d 'ffmpeg.tail';",
        "$st=Join-Path $d 'ffmpeg.state'; $stop=Join-Path $d 'ffmpeg.stop'; $exit=Join-Path $d 'ffmpeg.exit';",
        'Remove-Item $exit,$stop,$tail -ErrorAction SilentlyContinue;',
        '$a=' .. psq(ffmpegArgs(key)) .. '; $client=' .. g_platform.getProcessId() .. '; $tries=0;',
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
    if not powershell(script) then
        setFfmpeg(tr('O Windows não deixou abrir o PowerShell para iniciar a live.'), BAD)
        return setPhase('idle')
    end
    setFfmpeg(tr('Conectando à Twitch...'), PLAIN)
    setPhase('starting')
    startPolling()
end

local function install()
    local dir = liveDir()
    local script = table.concat({
        "$ErrorActionPreference='Stop'; $ProgressPreference='SilentlyContinue';",
        '$d=' .. psq(dir) .. "; New-Item -ItemType Directory -Force -Path $d | Out-Null;",
        "$s=Join-Path $d 'setup.txt'; Set-Content -Path $s -Value 'baixando';",
        'try {',
        '  [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12;',
        "  $z=Join-Path $d 'ffmpeg.zip';",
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
    }, ' ')
    if not powershell(script) then
        setFfmpeg(tr('O Windows não deixou abrir o PowerShell para baixar o FFmpeg.'), BAD)
        return setPhase('idle')
    end
    setFfmpeg(tr('Baixando o FFmpeg (114 MB, só na primeira vez)...'), PLAIN)
    setPhase('installing')
    startPolling()
end

local function stopStream()
    stopPolling()
    if phase == 'starting' or phase == 'streaming' then
        signalStop()
        send({ a = 'stop' })
    end
    setFfmpeg(tr('Live parada.'), DIM)
    setPhase('idle')
    render()
end

local function pollInstall()
    local setup = (readLive('setup.txt') or ''):gsub('%s+$', '')
    if setup == 'pronto' and liveExists('ffmpeg.exe') then
        return launch()
    elseif setup:sub(1, 4) == 'erro' then
        setFfmpeg(tr('Não deu para baixar o FFmpeg: %s', setup:sub(7)), BAD)
        return setPhase('idle')
    elseif os.time() - phaseSince > INSTALL_TIMEOUT then
        setFfmpeg(tr('O download do FFmpeg demorou demais. Tente de novo.'), BAD)
        return setPhase('idle')
    end
    setFfmpeg(tr(setup == 'extraindo' and 'Extraindo o FFmpeg...' or 'Baixando o FFmpeg (114 MB, só na primeira vez)...'), PLAIN)
    startPolling()
end

local lastFrames, lastDrop = 0, 0

local function pollStream()
    local stats, err, fatal = readTail()
    if liveExists('ffmpeg.exit') then
        send({ a = 'stop' })
        setFfmpeg(err and tr(err) or tr('A live parou.'), err and BAD or DIM)
        setPhase('idle')
        return render()
    end
    if fatal then
        -- nothing a reconnect fixes: end the retries now
        signalStop()
        setFfmpeg(tr(err), BAD)
        return startPolling()
    end
    local state = readLive('ffmpeg.state') or ''
    local retry = tonumber(state:match('reconectando (%d+)'))
    if retry then
        setFfmpeg(tr('A conexão com a Twitch caiu; reconectando (%d de 5)...', retry), BAD)
    elseif stats.frames and stats.frames > 0 then
        if phase ~= 'streaming' then
            setPhase('streaming')
            send({ a = 'start' })
            lastFrames, lastDrop = 0, 0
        end
        -- the share of frames lost since the last look, and FFmpeg's speed
        local sent, lost = stats.frames - lastFrames, (stats.drop or 0) - lastDrop
        lastFrames, lastDrop = stats.frames, stats.drop or 0
        if (stats.speed and stats.speed < 0.9) or (sent > 0 and lost > sent * 0.05) then
            setFfmpeg(tr('No ar, mas o PC não está dando conta (%d quadros perdidos). Baixe a qualidade ou use a placa de vídeo.', stats.drop or 0), BAD)
        else
            setFfmpeg(tr('Transmitindo para a Twitch: %d fps, %d quadros enviados.', math.floor((stats.fps or 0) + 0.5), stats.frames), GOOD)
        end
    elseif err then
        setFfmpeg(tr(err), BAD)
    elseif os.time() - phaseSince > 45 then
        setFfmpeg(tr('O FFmpeg ainda não começou a enviar. Confira a chave e o codificador.'), BAD)
    end
    startPolling()
end

-- every look runs guarded: a fault here must never stop the game
poll = function()
    pollEvent = nil
    local ok, fault = pcall(function()
        if phase == 'installing' then
            return pollInstall()
        elseif phase == 'starting' or phase == 'streaming' then
            return pollStream()
        end
    end)
    if not ok then
        g_logger.error('[game_live] ' .. tostring(fault))
        if phase ~= 'idle' then
            startPolling()
        end
    end
end

-- ---------------------------------------------------------------- window

function toggleStream()
    if not window then
        return
    end
    if phase == 'starting' or phase == 'streaming' then
        return stopStream()
    end
    if not isWindows() then
        return
    end
    local key = window.streamKey:getText():gsub('%s', '')
    if key ~= '' then
        g_settings.set('live.key', g_crypt.encrypt(key))
        window.streamKey:setText('')
        window.keyNote:setText(tr('Chave guardada só neste computador. Nunca mostre a chave na live.'))
    end
    if (server.channel or '') == '' then
        setFfmpeg(tr('Vincule o seu canal da Twitch primeiro.'), BAD)
        return
    end
    if liveExists('ffmpeg.exe') then
        launch()
    else
        install()
    end
end

function link()
    if not window then
        return
    end
    send({ a = 'link', channel = window.channel:getText() })
end

function openDashboard()
    g_platform.openUrl(DASHBOARD_URL)
end

function hide()
    if window then
        window:hide()
    end
    if button then
        button:setOn((server.active or 0) == 1 or phase == 'streaming')
    end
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
    window.intro:setText(tr('Transmita o jogo na sua Twitch direto do client e ganhe +10% de experiência e +10% de loot enquanto a live estiver no ar (categoria Tibia, "Mythos" no título).'))
    window.channelCaption:setText(tr('Canal da Twitch'))
    window.keyCaption:setText(tr('Chave de transmissão'))
    window.keyButton:setText(tr('Pegar a chave'))
    window.keyNote:setText(tr(g_settings.getString('live.key', '') ~= '' and 'Chave guardada só neste computador. Nunca mostre a chave na live.'
        or 'Fica só neste computador. Nunca mostre a chave na live.'))
    window.qualityCaption:setText(tr('Qualidade e codificador'))
    window.closeButton:setText(tr('Fechar'))
    for i, q in ipairs(QUALITIES) do
        window.quality:addOption(tr(q.label), i)
    end
    for i, e in ipairs(ENCODERS) do
        window.encoder:addOption(tr(e.label), i)
    end
    window.quality:setCurrentIndex(math.max(1, math.min(#QUALITIES, g_settings.getNumber('live.quality', 1))), true)
    window.encoder:setCurrentIndex(math.max(1, math.min(#ENCODERS, g_settings.getNumber('live.encoder', 1))), true)
    window.quality.onOptionChange = function(_, _, data) g_settings.set('live.quality', data) end
    window.encoder.onOptionChange = function(_, _, data) g_settings.set('live.encoder', data) end
    if not isWindows() then
        setFfmpeg(tr('A transmissão pelo client só funciona no client do Windows.'), DIM)
    else
        setFfmpeg(tr('Pronto para transmitir.'), DIM)
    end
    setPhase(phase)
    render()
end

local function onGameStart()
    send({ a = 'status' })
    -- a stream still running from before this login (the client did not close)
    if isWindows() and liveExists('ffmpeg.pid') and not liveExists('ffmpeg.exit') then
        setPhase('starting')
        startPolling()
    end
end

local function onGameEnd()
    if phase == 'starting' or phase == 'streaming' then
        stopStream()
    end
    server = {}
    hide()
end

function init()
    g_ui.importStyle('live')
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
