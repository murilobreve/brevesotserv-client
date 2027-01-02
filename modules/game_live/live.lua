-- Live na Twitch: the player streams the game to his own Twitch channel from
-- the client and, while the live is on the air (Tibia category, "Mythos" in
-- the title), the server gives +10% experience and +10% loot (the owner,
-- 2026-12-13: "streamar pelo proprio client linkando com a twitch e isso dar
-- 10% de xp e 10% de loot bonus", then "otimize e facilite o uso ainda
-- mais"; the server's scripts/live/live.lua and tools/deploy/twitch-sync.php
-- decide the bonus, this window only shows it).
--
-- A live of another program (OBS) counts too (the owner, 2026-12-31: "Liberar
-- o OBS"): the box "Transmito pelo OBS" turns this window into a switch of the
-- bonus. The player links the channel by its name and writes the title and the
-- category on Twitch himself; the switch says { a = "start" }, and what decides
-- is the same: what Twitch says of the channel, with the code in the title the
-- first time. It stays on for that character: every login says "start" again.
-- Kick too (the same day: "faz o do Kick tambem"), when the server has it (`kick`):
-- the site is chosen beside the account, and the server asks that one.
-- It is the only way outside Windows (the browser, Linux); a phone has none.
--
-- Two ways in for the client's own live (Windows client only):
--   - "Conectar com a Twitch": the Device Code flow of the owner's PUBLIC
--     Twitch app (its Client ID comes from the server, `cid`). The page opens
--     with the code filled in; the player clicks Authorize once. From then
--     on "Iniciar live" fetches the stream key, puts the channel in the Tibia
--     category with a title that has "Mythos" (and, until the server has
--     confirmed the channel, its code) and streams: nothing to copy or type.
--     The refresh token stays on this PC, encrypted for the Windows user
--     (DPAPI, ConvertFrom-SecureString); the key is fetched for each live and
--     kept in memory (FFmpeg's own log is cleaned of it).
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
--   - FFmpeg captures this client's window, by its handle, with Windows'
--     own capture (the gfxcapture source: FFmpeg 8.1, Windows 10 2004 or
--     newer), adds a silent audio track and sends it to Twitch over RTMP.
--     Never gdigrab: it cannot read a window drawn with Direct3D 11, which
--     is what the client the players have does (ANGLE), and sends black.
--   - Hidden PowerShell scripts do the work (files of plain ASCII in the live
--     folder, started with -File: an -EncodedCommand is what antiviruses
--     look for; every outside value goes in as base64, never as script
--     text). The stream's supervisor keeps FFmpeg
--     below the game's priority, reconnects up to 5 times, ends with the
--     client, with a stop or with a newer run (live/ffmpeg.run), copies the
--     last 2 KB of the log to live/ffmpeg.tail (the client never reads the
--     growing log) with the stream key taken out, and writes live/ffmpeg.exit.
--   - The stream ends when the character leaves the game (the login screen
--     shows the account's e-mail) and starts again by itself when the player
--     is back within RESUME seconds: a death or a change of character.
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
local RESUME = 5 * 60 -- seconds

local QUALITIES = {
    { label = '720p 30 fps (3.000 kbps)', width = 1280, height = 720, fps = 30, kbps = 3000 },
    { label = '1080p 30 fps (4.500 kbps)', width = 1920, height = 1080, fps = 30, kbps = 4500 },
    { label = '480p 30 fps (1.500 kbps)', width = 854, height = 480, fps = 30, kbps = 1500 },
}

-- FFmpeg's encoders; x264 on two threads at most, so the game keeps its frames
local ENCODER_ARGS = {
    libx264 = '-c:v libx264 -preset veryfast -tune zerolatency -threads 2',
    h264_nvenc = '-c:v h264_nvenc -preset p4 -tune ll -rc cbr',
    h264_amf = '-c:v h264_amf -usage lowlatency -rc cbr',
    h264_qsv = '-c:v h264_qsv -preset veryfast',
}
local ENCODER_NAMES = {
    libx264 = 'pelo processador', h264_nvenc = 'pela placa NVIDIA', h264_amf = 'pela placa AMD', h264_qsv = 'pelo Intel Quick Sync',
}
local ENCODERS = {
    { label = 'Automático', name = 'auto' },
    { label = 'Processador (x264)', name = 'libx264' },
    { label = 'Placa NVIDIA', name = 'h264_nvenc' },
    { label = 'Placa AMD', name = 'h264_amf' },
    { label = 'Intel Quick Sync', name = 'h264_qsv' },
}

local GOOD, BAD, PLAIN, DIM, BRIGHT = '#60f860', '#f75f5f', '#c0c0c0', '#909090', '#ffffff'

local window, button
local server = {} -- the last { live = ... } of the server
local account = { state = 'none' } -- none | waiting | ok | error (+ login, id, code, uri, msg)
local phase = 'idle' -- idle | starting | streaming
local streamRun, authRun -- the ids of the scripts running now
local phaseSince = 0
local install = 'none' -- none | running | done
local installSince = 0
local leftAt -- when the character left the game with the live on
local comingBack = false -- in the game again soon after: start once the server answers
local pendingStart = false -- start once FFmpeg is there and the server has the channel
local pendingSince, linkSentAt = 0, 0
local manualOpen = false
local obsSentAt = 0 -- the last "start" of the OBS way
local pickedPlatform -- 'twitch' or 'kick', chosen in this window
local obsEvent -- the look again, when that was too recent
local ffmpegText, ffmpegColor = '', PLAIN
local ffmpegReady = false -- the text is the "ready" one (written again in the language now)
local pollEvent
-- the frames sent between the last two lines of FFmpeg's stats (its own fps and
-- speed are averages since the start: one pause would mark them for long)
local lastFrames, lastElapsed, rate = 0, 0, nil

-- the fonts draw one glyph per byte (Latin-1); this file and the server's JSON are UTF-8
local function latin1(text)
    return (tostring(text):gsub('[\194\195][\128-\191]', function(pair)
        local a, b = pair:byte(1, 2)
        return string.char((a - 194) * 64 + b)
    end))
end

-- the text in the player's language (english.lua), in Latin-1
local function tr(text, ...)
    local locales = modules.client_locales
    local locale = locales and locales.getCurrentLocale and locales.getCurrentLocale()
    if locale and locale.name ~= 'pt' then
        text = LIVE_ENGLISH[text] or text
    end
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

-- the live comes from another program: chosen in the window, or the only way
local function obsMode()
    return not isWindows() or g_settings.getBoolean('live.obs', false)
end

-- the bonus of the OBS way is on for this character
local function obsOn()
    local name = g_game.getCharacterName and g_game.getCharacterName() or ''
    return obsMode() and name ~= '' and g_settings.getString('live.obsOn', '') == name
end

local function setObsOn(on)
    g_settings.set('live.obsOn', on and (g_game.getCharacterName() or '') or '')
end

-- the Twitch channel the server holds; a Kick one is nothing to the client's own live
local function twitchChannel()
    return server.platform ~= 'kick' and server.channel or ''
end

-- the site chosen in the OBS way: the player's pick, or the linked channel's
local function platform()
    if server.kick ~= 1 then
        return 'twitch'
    end
    return pickedPlatform or server.platform or 'twitch'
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

-- Nothing that comes from outside this file (a path, a name, a title, an id
-- from the server or from Twitch) is ever written into a script as text: a
-- quote, or one of the Unicode quotes PowerShell also takes as one, would end
-- the string there. Every such value goes in as base64 of its UTF-8 bytes
-- (`psv`), which the script decodes. The scripts are files of plain ASCII in
-- the live folder.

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

-- well-formed UTF-8 out of a string that is UTF-8 or Latin-1 (the client's
-- own texts): a shortest-form 2 or 3 byte sequence is kept, any other high
-- byte is read as Latin-1, control characters are dropped
local function utf8clean(text)
    text = tostring(text)
    local out, i, n = {}, 1, #text
    local function cont(k)
        local b = text:byte(k)
        return b and b >= 0x80 and b < 0xC0
    end
    while i <= n do
        local c = text:byte(i)
        if c < 0x20 or c == 0x7F then
            i = i + 1
        elseif c < 0x80 then
            out[#out + 1] = string.char(c)
            i = i + 1
        elseif c >= 0xC2 and c < 0xE0 and cont(i + 1) then
            out[#out + 1] = text:sub(i, i + 1)
            i = i + 2
        elseif c >= 0xE0 and c < 0xF0 and cont(i + 1) and cont(i + 2)
            and (c > 0xE0 or text:byte(i + 1) >= 0xA0) and not (c == 0xED and text:byte(i + 1) >= 0xA0) then
            out[#out + 1] = text:sub(i, i + 2)
            i = i + 3
        else
            out[#out + 1] = string.char(0xC0 + math.floor(c / 64), 0x80 + c % 64)
            i = i + 1
        end
    end
    return table.concat(out)
end

-- a value inside a script: an expression that decodes it
local function psv(value)
    return "([Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('" .. base64(utf8clean(value)) .. "')))"
end

-- a short random name for one run of a script
local function runId()
    local id = {}
    for i = 1, 12 do
        id[i] = string.char(97 + math.random(0, 25))
    end
    return table.concat(id)
end

local function fill(template, values)
    return (template:gsub('@(%u+)@', function(name)
        local value = values[name]
        if value == nil then
            error('game_live: no value for @' .. name .. '@')
        end
        return value
    end))
end

-- write the script to the live folder and start it hidden; `secret` (base64)
-- is given as its argument, for what must not be in a file
local function runScript(name, body, secret)
    pcall(g_resources.makeDir, '/live')
    local ok, written = pcall(g_resources.writeFileContents, '/live/' .. name, body)
    if not ok or written == false then
        return false
    end
    local args = {
        '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-WindowStyle', 'Hidden',
        '-File', liveDir() .. '\\' .. name,
    }
    args[#args + 1] = secret
    return g_platform.spawnProcess('powershell', args)
end

local PS_HEAD = [=[
$ProgressPreference='SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12
$d=@DIR@
New-Item -ItemType Directory -Force -Path $d | Out-Null
]=]

-- the download of FFmpeg: once, never two at a time
local PS_INSTALL = PS_HEAD .. [=[
$s=Join-Path $d 'setup.txt'
if ((Test-Path $s) -and ((Get-Content $s | Select-Object -First 1) -match '^(baixando|extraindo)') -and (((Get-Date)-(Get-Item $s).LastWriteTime).TotalMinutes -lt 20)) { exit }
Set-Content -Path $s -Value 'baixando'
try {
  $ErrorActionPreference='Stop'
  $z=Join-Path $d 'ffmpeg.zip'
  Invoke-WebRequest -UseBasicParsing -Uri '@URL@' -OutFile $z
  $c=(Invoke-WebRequest -UseBasicParsing -Uri '@SHAURL@').Content
  if ($c -is [byte[]]) { $c=[Text.Encoding]::ASCII.GetString($c) }
  $want=($c.Trim() -split '\s+')[0].ToUpper()
  if ((Get-FileHash -Path $z -Algorithm SHA256).Hash -ne $want) { throw 'o arquivo baixado nao confere (SHA-256)' }
  Set-Content -Path $s -Value 'extraindo'
  $x=Join-Path $d 'x'
  Remove-Item -Recurse -Force $x -ErrorAction SilentlyContinue
  Expand-Archive -Force -Path $z -DestinationPath $x
  $f=Get-ChildItem -Recurse -Path $x -Filter ffmpeg.exe | Select-Object -First 1
  Move-Item -Force -Path $f.FullName -Destination (Join-Path $d 'ffmpeg.exe')
  Remove-Item -Recurse -Force $x, $z
  Set-Content -Path $s -Value 'pronto'
} catch { Set-Content -Path $s -Value ('erro: ' + $_.Exception.Message) }
]=]

-- "Conectar com a Twitch": the device code, then the token kept for this
-- Windows user. It ends when another run starts, when the client asks
-- (twitch-auth.run changes) or when the client is gone.
local PS_AUTH = PS_HEAD .. [=[
$run='@RUN@'
$f=Join-Path $d 'twitch-auth.txt'
$rf=Join-Path $d 'twitch-auth.run'
$cp=Get-Process -Id @CLIENT@ -ErrorAction SilentlyContinue
function Mine { try { ((Get-Content $rf -ErrorAction Stop | Select-Object -First 1) -eq $run) } catch { $false } }
function Gone { (-not $cp) -or $cp.HasExited -or -not (Mine) }
$cid=@CID@
$sc='@SCOPES@'
try {
  $ErrorActionPreference='Stop'
  $r=Invoke-RestMethod -Method Post -Uri 'https://id.twitch.tv/oauth2/device' -Body @{client_id=$cid; scopes=$sc}
  Set-Content -Path $f -Value ("state=waiting`ncode=" + $r.user_code + "`nuri=" + $r.verification_uri)
  $until=(Get-Date).AddSeconds($r.expires_in)
  $t=$null
  while ((Get-Date) -lt $until) {
    for ($i=0; $i -lt [Math]::Max(5, $r.interval); $i++) { if (Gone) { exit }; Start-Sleep -Seconds 1 }
    try {
      $t=Invoke-RestMethod -Method Post -Uri 'https://id.twitch.tv/oauth2/token' -Body @{client_id=$cid; scopes=$sc; device_code=$r.device_code; grant_type='urn:ietf:params:oauth:grant-type:device_code'}
      break
    } catch { if ("$($_.ErrorDetails.Message)" -notmatch 'authorization_pending|slow_down') { throw } }
  }
  if (-not $t) { throw 'o codigo expirou, clique em Conectar de novo' }
  $u=(Invoke-RestMethod -Uri 'https://api.twitch.tv/helix/users' -Headers @{Authorization=('Bearer ' + $t.access_token); 'Client-Id'=$cid}).data[0]
  if (Gone) { exit }
  Set-Content -Path (Join-Path $d 'twitch.token') -Value (ConvertTo-SecureString $t.refresh_token -AsPlainText -Force | ConvertFrom-SecureString)
  Set-Content -Path $f -Value ("state=ok`nlogin=" + $u.login + "`nid=" + $u.id)
} catch { if (Mine) { Set-Content -Path $f -Value ("state=error`nmsg=" + $_.Exception.Message) } }
]=]

-- the encoder "Automatico": the first video card that works, once, kept in
-- encoder.txt. The script that uses it has $d, $ff and State.
local PS_PICK = [=[
function Pick-Encoder {
  $ef=Join-Path $d 'encoder.txt'
  $enc=''
  if (Test-Path $ef) { $enc=("" + (Get-Content $ef | Select-Object -First 1)).Trim() }
  if ('libx264','h264_nvenc','h264_amf','h264_qsv' -contains $enc) { return $enc }
  State 'testando'
  $enc='libx264'
  foreach ($n in 'h264_nvenc','h264_amf','h264_qsv') {
    & $ff -hide_banner -loglevel quiet -f lavfi -i testsrc2=size=1280x720:rate=30 -t 1 -c:v $n -f null - 2>$null | Out-Null
    if ($LASTEXITCODE -eq 0) { $enc=$n; break }
  }
  Set-Content -Path $ef -Value $enc
  return $enc
}
]=]

-- the stream and its supervisor. It owns the state files only while
-- ffmpeg.run holds its id: a stop (the client writes "stop" there) or a newer
-- run ends it within 3 s and it writes nothing more. FFmpeg runs below the
-- game's priority; a dropped connection is tried again up to 5 times; the
-- stream key is taken out of everything copied or left on disk.
local PS_STREAM = PS_HEAD .. PS_PICK .. [=[
$run='@RUN@'
$ff=Join-Path $d 'ffmpeg.exe'
$log=Join-Path $d 'ffmpeg.log'
$tail=Join-Path $d 'ffmpeg.tail'
$st=Join-Path $d 'ffmpeg.state'
$rf=Join-Path $d 'ffmpeg.run'
$exit=Join-Path $d 'ffmpeg.exit'
$cp=Get-Process -Id @CLIENT@ -ErrorAction SilentlyContinue
function Mine { try { ((Get-Content $rf -ErrorAction Stop | Select-Object -First 1) -eq $run) } catch { $false } }
function Gone { (-not $cp) -or $cp.HasExited -or -not (Mine) }
function State($t) { if (Mine) { Set-Content -Path $st -Value $t } }
function Clean($t) { $t -replace 'live_[A-Za-z0-9_]+','live_***' }
function Finish { if (Mine) { Set-Content -Path $exit -Value 'fim' }; exit }
function Fail($m) { State ('erro ' + $m); Finish }
$a=@ARGS@
$key=''
if ($args.Count -gt 0) { $key=[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($args[0])) }
if (@TWITCH@) {
  State 'twitch'
  $cid=@CID@
  $bid=@BID@
  $title=@TITLE@
  $tf=Join-Path $d 'twitch.token'
  try {
    $ErrorActionPreference='Stop'
    $rt=[Runtime.InteropServices.Marshal]::PtrToStringBSTR([Runtime.InteropServices.Marshal]::SecureStringToBSTR((Get-Content $tf | ConvertTo-SecureString)))
    $t=Invoke-RestMethod -Method Post -Uri 'https://id.twitch.tv/oauth2/token' -Body @{client_id=$cid; grant_type='refresh_token'; refresh_token=$rt}
    Set-Content -Path $tf -Value (ConvertTo-SecureString $t.refresh_token -AsPlainText -Force | ConvertFrom-SecureString)
    $h=@{Authorization=('Bearer ' + $t.access_token); 'Client-Id'=$cid}
    $key=(Invoke-RestMethod -Uri ('https://api.twitch.tv/helix/streams/key?broadcaster_id=' + [Uri]::EscapeDataString($bid)) -Headers $h).data[0].stream_key
    $g=(Invoke-RestMethod -Uri 'https://api.twitch.tv/helix/games?name=Tibia' -Headers $h).data[0].id
    $body=[Text.Encoding]::UTF8.GetBytes((@{title=$title; game_id=$g} | ConvertTo-Json))
    Invoke-RestMethod -Method Patch -Uri ('https://api.twitch.tv/helix/channels?broadcaster_id=' + [Uri]::EscapeDataString($bid)) -Headers $h -ContentType 'application/json; charset=utf-8' -Body $body | Out-Null
    $ErrorActionPreference='Continue'
  } catch {
    $code=''
    try { $code=[string][int]$_.Exception.Response.StatusCode } catch {}
    Fail ($code + ' ' + $_.Exception.Message)
  }
}
if ($key -notmatch '^[A-Za-z0-9_\-]+$') { Fail 'chave' }
$a=$a.Replace('{KEY}', $key)
if ($a.Contains('{ENC}')) {
  $map=@MAP@
  $a=$a.Replace('{ENC}', $map[(Pick-Encoder)])
}
function Copy-Tail {
  try {
    $fs=[IO.File]::Open($log,[IO.FileMode]::Open,[IO.FileAccess]::Read,[IO.FileShare]::ReadWrite)
    $n=[Math]::Min($fs.Length,2048)
    [void]$fs.Seek(-$n,[IO.SeekOrigin]::End)
    $b=New-Object byte[] $n
    [void]$fs.Read($b,0,$n)
    $fs.Close()
    if (Mine) { [IO.File]::WriteAllText($tail, (Clean ([Text.Encoding]::ASCII.GetString($b)))) }
  } catch {}
}
$tries=0
while ($true) {
  if (Gone) { break }
  # the window of this client, looked up again on every try
  $cp.Refresh()
  $w=$cp.MainWindowHandle.ToInt64()
  if ($w -eq 0) { Fail 'janela' }
  $p=Start-Process -FilePath $ff -ArgumentList ($a.Replace('{HWND}', [string]$w)) -NoNewWindow -PassThru -RedirectStandardError $log -RedirectStandardOutput (Join-Path $d 'ffmpeg.out')
  try { $p.PriorityClass='BelowNormal' } catch {}
  State ('rodando ' + $tries)
  $start=Get-Date
  while (-not $p.HasExited) {
    if (Gone) { Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue; break }
    Copy-Tail
    Start-Sleep -Seconds 3
  }
  Copy-Tail
  try { $t=Get-Content $log -Raw; if ($t) { Set-Content -Path $log -Value (Clean $t) } } catch {}
  if (Gone) { break }
  if (((Get-Date)-$start).TotalSeconds -gt 120) { $tries=0 }
  $tries++
  if ($tries -gt 5) { break }
  State ('reconectando ' + $tries)
  for ($i=0; $i -lt 5*$tries; $i++) { if (Gone) { break }; Start-Sleep -Seconds 1 }
}
Finish
]=]

-- ---------------------------------------------------------------- polling

local poll

local function stopPolling()
    if pollEvent then
        removeEvent(pollEvent)
        pollEvent = nil
    end
end

local function busy()
    return account.state == 'waiting' or install == 'running' or phase ~= 'idle' or pendingStart
end

local function startPolling()
    stopPolling()
    if busy() then
        pollEvent = scheduleEvent(poll, POLL_MS)
    end
end

-- ---------------------------------------------------------------- the window

-- a step's row: its mark (ok, wait: white, no: orange, off) and its words
local MARKS = { ok = '#60f860', wait = '#ffffff', no = '#f7a55f', off = '#585858' }

local function setStep(step, mark, text, color)
    step.mark:setBackgroundColor(MARKS[mark])
    step.value:setText(text)
    step.value:setColor(color or PLAIN)
end

-- the window is as high as what it shows
local function fitHeight()
    local last = window.steps.live.value
    local wrapped = math.max(14, last:getTextSize().height)
    last:setHeight(wrapped)
    window.steps.live:setHeight(wrapped + 14)
    window.steps:setHeight(28 * 2 + wrapped + 14)
    window:setHeight(268 + 24 + wrapped + window.manual:getHeight() + window.authCode:getHeight() + window.obs:getHeight() + window.tools:getHeight())
end

local function setFfmpeg(text, color)
    ffmpegText, ffmpegColor, ffmpegReady = text, color or PLAIN, false
    if window then
        if obsMode() then
            return -- the third step is renderObs's
        end
        setStep(window.steps.live, phase == 'streaming' and 'ok' or phase == 'starting' and 'wait' or color == BAD and 'no' or 'off', ffmpegText, ffmpegColor)
        fitHeight()
    end
end

local function connected()
    return account.state == 'ok' and twitchApp() ~= nil
end

-- why Twitch does not count the live yet
local REASONS = {
    offline = 'Esperando a Twitch mostrar a live (1 a 2 min)',
    category = 'Fora da categoria Tibia',
    title = 'Falta "Mythos" no título',
}
local KICK_OFFLINE = 'Esperando o Kick mostrar a live (1 a 2 min)'

-- the two numbers and the line under them: grey while off, green while on
local function renderBonus()
    local s, hero = server, window.hero
    local bonus = s.bonus or {}
    local on = (s.active or 0) == 1
    local viewers = tonumber(s.viewers) or 0
    hero.xp:setText(string.format('+%d%%', bonus.experience or 10))
    hero.loot:setText(string.format('+%d%%', bonus.loot or 10))
    hero.xp:setColor(on and '#60f860' or '#ffffff')
    hero.loot:setColor(on and '#60f860' or '#ffffff')
    hero.line:setColor(on and '#60f860' or DIM)
    if on then
        hero.line:setText(viewers == 1 and tr('Bônus ligado · 1 espectador') or viewers > 1 and tr('Bônus ligado · %d espectadores', viewers) or tr('Bônus ligado'))
    elseif (s.channel or '') ~= '' and (s.streaming or 0) == 1 then
        hero.line:setText(s.reason == 'code' and tr('Escreva %s no título da sua live', s.code or '') or tr(REASONS[s.reason ~= 'offline' and s.reason or ''] or (s.platform == 'kick' and KICK_OFFLINE or REASONS.offline)))
        hero.line:setColor(MARKS.no)
    elseif obsMode() and obsOn() then
        hero.line:setText(tr((s.channel or '') == '' and 'Falta vincular o seu canal' or 'Falando com o servidor...'))
    else
        hero.line:setText(tr('enquanto você estiver ao vivo'))
    end
end

-- the three steps of the OBS way: the channel, what the title needs, the switch
local function renderObs()
    local s = server
    local channel, on = s.channel or '', obsOn()
    local step = window.steps.account
    window.authCode:setText('')
    window.authCode:setHeight(0)
    window.connectButton:setVisible(false)
    window.manualButton:setVisible(false)
    local kick = s.platform == 'kick'
    window.platform:setVisible(s.kick == 1)
    window.platform:setCurrentOptionByData(platform(), true)
    window.manual.channelCaption:setText(tr(platform() == 'kick' and 'Canal do Kick' or 'Canal da Twitch'))
    if channel ~= '' then
        setStep(step, 'ok', (kick and 'kick.com/' or 'twitch.tv/') .. channel, BRIGHT)
    else
        setStep(step, 'wait', tr('Vincule o seu canal abaixo'))
    end
    step.value:setTooltip(step.value:getText())

    local panel = window.manual
    panel:setVisible(true)
    panel:setHeight(48)
    panel.keyCaption:setVisible(false)
    panel.streamKey:setVisible(false)
    panel.keyButton:setVisible(false)
    panel.linkButton:setText(tr(channel ~= '' and 'Trocar' or 'Vincular'))
    if not panel.channel:isFocused() and panel.channel:getText() == '' then
        panel.channel:setText(channel ~= '' and channel or account.login or '')
    end

    -- the title and the category are the player's to write, on Twitch
    step = window.steps.title
    local verified = (s.verified or 0) == 1
    local code = channel ~= '' and not verified and s.code or ''
    if code ~= '' then
        setStep(step, 'wait', tr('Mythos %s, na categoria Tibia', code), BRIGHT)
        step.value:setTooltip(tr('O servidor confirma o seu canal por este código no título, só na primeira live.'))
        window.note:setText(tr('%s prova que o canal é seu. Depois, pode tirar do título.', code))
    else
        setStep(step, verified and 'ok' or 'off', tr('Mythos, na categoria Tibia'))
        step.value:setTooltip('')
    end

    local text, color, mark = tr('Comece a live no OBS e clique em Ligar bônus.'), DIM, 'off'
    if on and (s.active or 0) == 1 then
        text, color, mark = tr(kick and 'O Kick confirmou a sua live.' or 'A Twitch confirmou a sua live.'), GOOD, 'ok'
    elseif on then
        text, color, mark = tr('O servidor olha a sua live a cada minuto.'), PLAIN, 'wait'
    end
    setStep(window.steps.live, mark, text, color)
    window.startButton:setText(tr(on and 'Desligar' or 'Ligar bônus'))
    window.startButton:setEnabled(on or channel ~= '')
    fitHeight()
    if button then
        button:setOn((s.active or 0) == 1)
    end
end

local function render()
    if not window then
        return
    end
    local s = server
    local channel = twitchChannel()
    local app = twitchApp()
    local streaming = phase == 'starting' or phase == 'streaming'
    renderBonus()
    local obs = obsMode()
    window:setText(tr(s.kick == 1 and 'Live na Twitch ou no Kick' or 'Live na Twitch'))
    if button then
        button:setTooltip(window:getText())
    end
    window.obs:setVisible(isWindows())
    window.obs:setHeight(isWindows() and 16 or 0)
    window.obs:setChecked(obs)
    window.obs:setEnabled(not streaming and not pendingStart)
    window.tools:setVisible(not obs)
    window.tools:setHeight(obs and 0 or 46)
    window.note:setText(tr(obs and 'Fica ligado: ao voltar ao jogo, liga sozinho.' or 'Quem assiste vê a janela toda, até as suas mensagens.'))
    if obs then
        return renderObs()
    end

    -- 1: the account
    window.platform:setVisible(false)
    window.manual.channelCaption:setText(tr('Canal da Twitch'))
    local step = window.steps.account
    local action
    window.authCode:setText('')
    if account.state == 'ok' then
        setStep(step, 'ok', 'twitch.tv/' .. (account.login or '?'), BRIGHT)
        action = tr('Desconectar')
    elseif account.state == 'waiting' then
        setStep(step, 'wait', tr('Autorize na página que abriu'))
        action = tr('Abrir de novo')
        window.authCode:setText(account.code or '...')
    elseif app then
        if account.state == 'error' then
            setStep(step, 'no', tr('Não deu para conectar: %s', account.msg or '?'), BAD)
        else
            setStep(step, 'wait', tr('Conecte a sua Twitch'))
        end
        action = tr('Conectar')
    elseif channel ~= '' then
        setStep(step, 'ok', 'twitch.tv/' .. channel, BRIGHT)
    else
        setStep(step, 'wait', tr('Canal e chave abaixo'))
    end
    window.authCode:setHeight(account.state == 'waiting' and 30 or 0)
    step.value:setTooltip(step.value:getText())
    window.connectButton:setVisible(action ~= nil)
    window.connectButton:setText(action or '')
    window.connectButton:setEnabled(not streaming)

    -- the manual panel: open by choice, or when there is no app to connect with
    local manual = isWindows() and account.state ~= 'ok' and (manualOpen or not app)
    window.manual:setVisible(manual)
    window.manual:setHeight(manual and 104 or 0)
    window.manual.keyCaption:setVisible(true)
    window.manual.streamKey:setVisible(true)
    window.manual.keyButton:setVisible(true)
    window.manualButton:setVisible(isWindows() and app ~= nil and account.state ~= 'ok')
    window.manualButton:setText(tr(manualOpen and 'Voltar' or 'Colar a chave'))
    local panel = window.manual
    panel.linkButton:setText(tr(channel ~= '' and 'Trocar' or 'Vincular'))
    if manual and channel ~= '' and not panel.channel:isFocused() and panel.channel:getText() == '' then
        panel.channel:setText(channel)
    end
    panel.streamKey:setEnabled(not streaming)

    -- 2: the title Twitch has to show; the code until the channel is confirmed
    step = window.steps.title
    local verified = (s.verified or 0) == 1
    local code = channel ~= '' and not verified and s.code or ''
    if connected() then
        setStep(step, 'ok', code ~= '' and tr('Mythos %s (automático)', code) or tr('Mythos (automático)'))
    elseif code ~= '' then
        setStep(step, 'wait', tr('Mythos %s (só na primeira live)', code), BRIGHT)
    else
        setStep(step, verified and 'ok' or 'off', 'Mythos')
    end
    step.value:setTooltip(code ~= '' and tr('O servidor confirma o seu canal por este código no título, só na primeira live.') or '')

    -- 3: the live
    if phase == 'idle' and (ffmpegText == '' or ffmpegReady) then
        setFfmpeg(isWindows() and tr('Pronto para transmitir.') or '', DIM)
        ffmpegReady = true
    else
        setFfmpeg(ffmpegText, ffmpegColor)
    end
    window.startButton:setText(tr(streaming and 'Parar live' or 'Iniciar live'))
    window.startButton:setEnabled(isWindows() and not (pendingStart and not streaming))
    window.tools.quality:setEnabled(not streaming)
    window.tools.encoder:setEnabled(not streaming)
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
        -- the silent track runs by the clock: Windows hands out no picture of a
        -- minimized window, and the connection has to live through that
        '-re -f lavfi -i anullsrc=channel_layout=stereo:sample_rate=44100',
        -- the video card scales it to the stream's size, whatever the window's
        string.format('-filter_complex "gfxcapture=hwnd={HWND}:max_framerate=%d:width=%d:height=%d:resize_mode=scale_aspect:scale_mode=bicubic,'
            .. 'hwdownload,format=bgra,setpts=PTS-STARTPTS,fps=%d,scale=out_color_matrix=bt709:out_range=tv,format=nv12[v]"', q.fps, q.width, q.height, q.fps),
        '-map "[v]" -map 0:a -colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv',
        e.name == 'auto' and '{ENC}' or ENCODER_ARGS[e.name],
        string.format('-b:v %dk -maxrate %dk -bufsize %dk -g %d', q.kbps, q.kbps, q.kbps * 2, q.fps * 2),
        '-c:a aac -b:a 128k -ar 44100',
        '-max_muxing_queue_size 512 -flvflags no_duration_filesize -f flv',
        INGEST .. '{KEY}',
    }, ' ')
end

-- the title the client puts on the channel: "Mythos", the code until the
-- server has confirmed the channel, the character and the site. The code and
-- the name come from the server: only what they may hold is kept
local function liveTitle()
    local name = (g_game.getCharacterName and g_game.getCharacterName() or ''):gsub("[^%a '%-\192-\255]", ''):sub(1, 30)
    local code = tostring(server.code or '')
    code = ((server.verified or 0) ~= 1 and code:match('^[A-Z0-9]+$') and #code <= 8) and (' ' .. code) or ''
    return string.format('Mythos%s | %s | %s', code, name ~= '' and name or 'Mythos', SITE)
end

-- what the last lines of FFmpeg say, in the player's words; `fatal` ones end
-- the retries at once (nothing a reconnect would fix)
local FFMPEG_ERRORS = {
    { 'Unknown encoder', 'Este codificador não existe neste PC. Escolha "Automático".', true },
    { 'nvcuda', 'Não há placa NVIDIA neste PC. Escolha "Automático".', true },
    { 'No NVENC', 'A placa NVIDIA não transmite em H.264. Escolha "Automático".', true },
    { 'amf', 'A placa AMD não respondeu. Escolha "Automático".', true },
    { 'qsv', 'O Intel Quick Sync não respondeu. Escolha "Automático".', true },
    { 'Failed to find capture source', 'O FFmpeg não achou a janela do jogo. Deixe o jogo aberto, sem minimizar.', true },
    { 'Failed to setup graphics capture', 'O Windows não deixou capturar o jogo. A live precisa do Windows 10 (2004) ou mais novo.', true },
    { 'Failed opening "', 'O Windows não deixou capturar o jogo. A live precisa do Windows 10 (2004) ou mais novo.', true },
    { 'Capture window is iconic', 'O jogo está minimizado. Abra a janela do jogo.', false },
    { "No such filter: 'gfxcapture'", 'O FFmpeg deste PC é antigo. Apague a pasta live do client e inicie de novo.', true },
    { 'Input/output error', 'A Twitch recusou a conexão. Confira a chave de transmissão.', false },
    { 'Connection refused', 'A Twitch recusou a conexão. Confira a chave e a internet.', false },
    { 'Error opening output', 'A Twitch recusou a conexão. Confira a chave de transmissão.', false },
}

-- the last stats line and any known error, from the 2 KB tail the
-- PowerShell copies every 5 s (never the whole log, which grows for hours)
local function readTail()
    local tail = readLive('ffmpeg.tail') or ''
    local stats = { frames = nil }
    for frame, rest in tail:gmatch('frame=%s*(%d+)([^\r\n]*)') do
        local h, m, sec = rest:match('elapsed=(%d+):(%d+):([%d%.]+)')
        if h then
            stats.frames, stats.elapsed = tonumber(frame), h * 3600 + m * 60 + tonumber(sec)
        end
    end
    local low = tail:lower()
    for _, rule in ipairs(FFMPEG_ERRORS) do
        if low:find(rule[1]:lower(), 1, true) then
            return stats, rule[2], rule[3]
        end
    end
    return stats
end

-- end the stream's supervisor: it stops FFmpeg when ffmpeg.run is not its id
local function signalStop()
    streamRun = nil
    pcall(g_resources.makeDir, '/live')
    pcall(g_resources.writeFileContents, '/live/ffmpeg.run', 'stop')
end

local function manualKey()
    local key = g_settings.getString('live.key', '')
    if key ~= '' then
        local ok, plain = pcall(g_crypt.decrypt, key)
        key = (ok and type(plain) == 'string' and plain:match('^[%w_%-]+$')) and plain or ''
    end
    return key
end

-- a PowerShell hashtable of this file's own encoder names and arguments
local function encoderMap()
    local parts = {}
    for name, args in pairs(ENCODER_ARGS) do
        parts[#parts + 1] = "'" .. name .. "'='" .. args .. "'"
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
    for _, name in ipairs({ 'ffmpeg.tail', 'ffmpeg.exit', 'ffmpeg.state' }) do
        removeLive(name)
    end
    local run = runId()
    pcall(g_resources.makeDir, '/live')
    pcall(g_resources.writeFileContents, '/live/ffmpeg.run', run)
    local script = fill(PS_STREAM, {
        DIR = psv(liveDir()), RUN = run, CLIENT = tostring(math.floor(g_platform.getProcessId())),
        ARGS = psv(ffmpegArgs()), MAP = encoderMap(), TWITCH = viaTwitch and '$true' or '$false',
        CID = psv(twitchApp() or ''), BID = psv(account.id or ''), TITLE = psv(liveTitle()),
    })
    -- a pasted key goes to the script as its argument, never in the file
    if not runScript('stream.ps1', script, not viaTwitch and base64(key) or nil) then
        signalStop()
        setFfmpeg(tr('O Windows não deixou abrir o PowerShell para iniciar a live.'), BAD)
        return render()
    end
    streamRun = run
    lastFrames, lastElapsed, rate = 0, 0, nil
    setFfmpeg(tr(viaTwitch and 'Preparando o canal na Twitch...' or 'Conectando à Twitch...'), PLAIN)
    setPhase('starting')
    startPolling()
end

-- the download of FFmpeg, in the background
local function startInstall()
    if install == 'running' or liveExists('ffmpeg.exe') then
        return
    end
    -- the end of an earlier try would be read as this one's
    if (readLive('setup.txt') or ''):match('^%a+') ~= 'baixando' and (readLive('setup.txt') or ''):match('^%a+') ~= 'extraindo' then
        removeLive('setup.txt')
    end
    if runScript('install.ps1', fill(PS_INSTALL, { DIR = psv(liveDir()), URL = FFMPEG_URL, SHAURL = FFMPEG_SHA_URL })) then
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
    if login:match('^[%w_]+$') and id:match('^%d+$') and liveExists('twitch.token') then
        account = { state = 'ok', login = login, id = id }
    else
        account = { state = 'none' }
    end
end

local function cancelAuth()
    if authRun then
        authRun = nil
        pcall(g_resources.writeFileContents, '/live/twitch-auth.run', 'stop')
    end
end

local function startAuth()
    local cid = twitchApp()
    if not cid then
        return
    end
    removeLive('twitch-auth.txt')
    local run = runId()
    pcall(g_resources.makeDir, '/live')
    pcall(g_resources.writeFileContents, '/live/twitch-auth.run', run)
    local script = fill(PS_AUTH, {
        DIR = psv(liveDir()), RUN = run, CLIENT = tostring(math.floor(g_platform.getProcessId())),
        CID = psv(cid), SCOPES = TWITCH_SCOPES,
    })
    if not runScript('auth.ps1', script) then
        account = { state = 'error', msg = tr('o Windows não deixou abrir o PowerShell') }
        return render()
    end
    authRun = run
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
        if r.uri and r.uri:match('^https://www%.twitch%.tv/') then
            g_platform.openUrl(r.uri)
        end
    elseif r.state == 'ok' and r.login and r.id and r.login:match('^[%w_]+$') and r.id:match('^%d+$') then
        authRun = nil
        account = { state = 'ok', login = r.login:lower(), id = r.id }
        g_settings.set('live.login', account.login)
        g_settings.set('live.bid', account.id)
        send({ a = 'link', channel = account.login })
        setFfmpeg(tr('Conta conectada. Clique em Iniciar live quando quiser.'), GOOD)
    elseif r.state == 'error' then
        authRun = nil
        account = { state = 'error', msg = latin1(r.msg or '?'):sub(1, 90) }
    end
end

local function pollInstall()
    local setup = (readLive('setup.txt') or ''):gsub('%s+$', '')
    if setup == 'pronto' and liveExists('ffmpeg.exe') then
        install = 'done'
        if pendingStart and (not connected() or twitchChannel() == account.login) then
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
    -- another client on this PC started its own live: this one's is over
    if (readLive('ffmpeg.run') or ''):match('%a+') ~= streamRun then
        streamRun = nil
        send({ a = 'stop' })
        setFfmpeg(tr('A live parou: outro client deste PC começou a dele.'), DIM)
        return setPhase('idle')
    end
    local stats, err, fatal = readTail()
    local state = readLive('ffmpeg.state') or ''
    if liveExists('ffmpeg.exit') then
        send({ a = 'stop' })
        streamRun = nil
        local twitchErr = state:match('^erro ([^\r\n]*)')
        if twitchErr == 'janela' then
            setFfmpeg(tr('Não deu para achar a janela do jogo. Deixe o jogo aberto, sem minimizar.'), BAD)
        elseif twitchErr == 'chave' then
            setFfmpeg(tr('A chave de transmissão não é válida. Cole a chave de novo.'), BAD)
        elseif twitchErr and (twitchErr:match('^40[01] ') or twitchErr:lower():find('token', 1, true)) then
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
        send({ a = 'stop' })
        setFfmpeg(tr(err), BAD)
        return setPhase('idle')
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
        if stats.elapsed < lastElapsed then
            lastFrames, lastElapsed = 0, 0 -- a reconnect counts from zero
        end
        if stats.elapsed - lastElapsed >= 5 then
            -- the first line has the start in it
            rate = lastElapsed > 0 and (stats.frames - lastFrames) / (stats.elapsed - lastElapsed) or nil
            lastFrames, lastElapsed = stats.frames, stats.elapsed
        end
        local q = QUALITIES[g_settings.getNumber('live.quality', 1)] or QUALITIES[1]
        local e = ENCODERS[g_settings.getNumber('live.encoder', 1)] or ENCODERS[1]
        local enc = ENCODER_NAMES[e.name] or ENCODER_NAMES[((readLive('encoder.txt') or ''):match('[%w_]+')) or ''] or ''
        if rate and rate < 1 then
            setFfmpeg(tr('A imagem do jogo parou na live. Deixe o jogo aberto, sem minimizar.'), BAD)
        elseif rate and rate < q.fps * 0.85 then
            setFfmpeg(tr('No ar, mas o PC não está dando conta (%d de %d fps). Baixe a qualidade.', math.floor(rate + 0.5), q.fps), BAD)
        else
            setFfmpeg(tr('Transmitindo: %d fps%s.', math.floor((rate or q.fps) + 0.5), enc ~= '' and (', ' .. tr(enc)) or ''), GOOD)
        end
    elseif err then
        setFfmpeg(tr(err), BAD)
    elseif os.time() - phaseSince > 60 then
        setFfmpeg(tr('O FFmpeg ainda não começou a enviar. Confira a chave e o codificador.'), BAD)
    end
end

-- "Iniciar live" waits for the server to hold the channel: the link is sent
-- again when no answer brought it (the server answers a second request of a
-- kind only after some seconds), and given up after a while
local function pollPending()
    if install == 'running' or phase ~= 'idle' or not connected() then
        return
    end
    if twitchChannel() == account.login then
        if liveExists('ffmpeg.exe') then
            launch()
        end
    elseif os.time() - pendingSince > 45 then
        pendingStart = false
        setFfmpeg(tr('O servidor não respondeu ao vínculo do canal. Tente de novo em instantes.'), BAD)
    elseif os.time() - linkSentAt >= 11 then
        linkSentAt = os.time()
        send({ a = 'link', channel = account.login })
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
        if pendingStart then
            pollPending()
        end
    end)
    if not ok then
        g_logger.error('[game_live] ' .. tostring(fault))
    end
    render()
    startPolling()
end

-- ---------------------------------------------------------------- buttons

-- the switch of the OBS way: on, the server starts looking at the channel
local function switchObs()
    if obsOn() then
        setObsOn(false)
        send({ a = 'stop' })
    elseif (server.channel or '') ~= '' then
        setObsOn(true)
        obsSentAt = os.time()
        send({ a = 'start' })
    end
    render()
end

-- the switch is on and the server does not know it (a login, a restart of the
-- server, another channel linked): said again, not more than once in 5 s
local function keepObs()
    if not obsOn() or (server.channel or '') == '' or (server.streaming or 0) == 1 then
        return
    end
    if os.time() - obsSentAt >= 5 then
        obsSentAt = os.time()
        send({ a = 'start' })
    elseif not obsEvent then
        -- too soon: asked again, and the answer comes back through here
        obsEvent = scheduleEvent(function()
            obsEvent = nil
            send({ a = 'status' })
        end, 6000)
    end
end

function toggleObs()
    if not window or not isWindows() or phase ~= 'idle' or pendingStart then
        return render()
    end
    if obsOn() then
        send({ a = 'stop' })
    end
    setObsOn(false)
    g_settings.set('live.obs', not obsMode())
    render()
end

function toggleStream()
    if not window then
        return
    end
    if obsMode() then
        return switchObs()
    end
    if phase ~= 'idle' then
        return stopStream()
    end
    if connected() then
        if twitchChannel() ~= account.login then
            linkSentAt = os.time()
            send({ a = 'link', channel = account.login })
        end
    else
        local key = window.manual.streamKey:getText():gsub('%s', '')
        if key ~= '' then
            if not key:match('^[%w_%-]+$') then
                setFfmpeg(tr('Essa não parece uma chave de transmissão da Twitch (ela começa com live_).'), BAD)
                return render()
            end
            g_settings.set('live.key', g_crypt.encrypt(key))
            window.manual.streamKey:setText('')
        end
        if twitchChannel() == '' then
            setFfmpeg(tr('Vincule o seu canal da Twitch primeiro.'), BAD)
            return render()
        end
        if manualKey() == '' then
            setFfmpeg(tr('Cole a sua chave de transmissão da Twitch antes de iniciar.'), BAD)
            return render()
        end
    end
    if liveExists('ffmpeg.exe') and (not connected() or twitchChannel() == account.login) then
        return launch()
    end
    -- wait for the download, or for the server to hold the channel
    pendingStart, pendingSince = true, os.time()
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
    elseif account.state == 'waiting' then
        -- the page again; only Twitch's own address is ever opened
        if account.uri and account.uri:match('^https://www%.twitch%.tv/') then
            g_platform.openUrl(account.uri)
        end
        return
    end
    startAuth()
end

function toggleManual()
    manualOpen = not manualOpen
    render()
end

function link()
    if window then
        local site = obsMode() and platform() == 'kick' and 'kick' or nil
        send({ a = 'link', channel = window.manual.channel:getText(), platform = site })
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
    if obsMode() then
        keepObs()
        return render()
    end
    if pendingStart and install ~= 'running' and liveExists('ffmpeg.exe') and phase == 'idle'
        and (not connected() or twitchChannel() == account.login) then
        launch()
    end
    if comingBack then
        comingBack = false
        if phase == 'idle' and not pendingStart then
            toggleStream()
        end
    end
    render()
end

function hide()
    if window then
        window:hide()
    end
    render()
end

-- the fixed words, again at each opening: the language may have changed
local function setLabels()
    window.hero.xpWord:setText(tr('experiência'))
    window.hero.lootWord:setText(tr('loot'))
    window.steps.account.name:setText(tr('Conta'))
    window.steps.title.name:setText(tr('Título'))
    window.steps.live.name:setText(tr('Live'))
    window.obs:setText(tr('Transmito pelo OBS ou outro programa'))
    window.manual.keyCaption:setText(tr('Chave de transmissão (fica só neste PC)'))
    window.manual.keyButton:setText(tr('Pegar a chave'))
    window.tools.qualityCaption:setText(tr('Qualidade'))
    window.tools.encoderCaption:setText(tr('Codificador'))
    window.closeButton:setText(tr('Fechar'))
end

function show()
    if not window then
        return
    end
    setLabels()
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
    setLabels()
    window.steps.live.value:setTextWrap(true)
    window.platform:addOption('Twitch', 'twitch')
    window.platform:addOption('Kick', 'kick')
    window.platform.onOptionChange = function(_, _, data)
        pickedPlatform = data
        render()
    end
    for i, q in ipairs(QUALITIES) do
        window.tools.quality:addOption(tr(q.label), i)
    end
    for i, e in ipairs(ENCODERS) do
        window.tools.encoder:addOption(tr(e.label), i)
    end
    window.tools.quality:setCurrentIndex(math.max(1, math.min(#QUALITIES, g_settings.getNumber('live.quality', 1))))
    window.tools.encoder:setCurrentIndex(math.max(1, math.min(#ENCODERS, g_settings.getNumber('live.encoder', 1))))
    window.tools.quality.onOptionChange = function(_, _, data) g_settings.set('live.quality', data) end
    window.tools.encoder.onOptionChange = function(_, _, data) g_settings.set('live.encoder', data) end
    setFfmpeg('', DIM)
    render()
end

local function onGameStart()
    comingBack = leftAt ~= nil and os.time() - leftAt <= RESUME
    leftAt = nil
    loadAccount()
    send({ a = 'status' })
    -- ffmpeg.run is left alone: a supervisor ends with its own client, and
    -- one still running here is another client's live
end

local function onGameEnd()
    leftAt = (phase ~= 'idle' or comingBack) and os.time() or nil
    comingBack = false
    stopStream(true)
    cancelAuth()
    if account.state == 'waiting' then
        account = { state = 'none' }
    end
    stopPolling()
    removeEvent(obsEvent)
    obsEvent = nil
    pickedPlatform = nil
    server = {}
    hide()
end

-- what the recorder (record.lua) shares with the live
LiveTools = {
    tr = tr, latin1 = latin1, isWindows = isWindows, psv = psv, fill = fill, runId = runId, runScript = runScript,
    liveDir = liveDir, readLive = readLive, liveExists = liveExists, removeLive = removeLive, startInstall = startInstall,
    PS_HEAD = PS_HEAD, PS_PICK = PS_PICK, GOOD = GOOD, BAD = BAD, PLAIN = PLAIN, DIM = DIM,
}

function init()
    -- the client's own live and the recorder need Windows programs: elsewhere
    -- (the browser game, Linux) the window has only the OBS way. No phone
    -- streams another program's picture
    if g_platform.isMobile() then
        return
    end
    g_ui.importStyle('live')
    loadAccount()
    buildWindow()
    button = modules.client_topmenu.addRightGameToggleButton('liveButton', tr('Live na Twitch'), '/game_live/images/live', toggle)
    ProtocolGame.registerExtendedJSONOpcode(OPCODE, onOpcode)
    connect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
    if isWindows() then
        initRecorder()
    end
    if g_game.isOnline() then
        onGameStart()
    end
end

function terminate()
    if not window then
        return
    end
    terminateRecorder()
    disconnect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
    ProtocolGame.unregisterExtendedJSONOpcode(OPCODE)
    if phase ~= 'idle' then
        signalStop()
    end
    cancelAuth()
    stopPolling()
    removeEvent(obsEvent)
    obsEvent = nil
    if button then
        button:destroy()
        button = nil
    end
    if window then
        window:destroy()
        window = nil
    end
end
