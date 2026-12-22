-- Gravar video: records the game's window to an MP4 on this PC (the owner,
-- 2026-12-22: "faz um facil de so gravar o jogo num video, e poe numa pasta,
-- 1080 mas bem leve com boa qualidade e deixe escolher"). Windows client only.
--
-- The same FFmpeg, capture and encoder pick as the live (live.lua, LiveTools);
-- it needs no Twitch account and can run together with a live, and two
-- clients can record at once: every file of a run has its id in the name.
--   - Quality is constant (CRF), not a bitrate: a still scene costs almost
--     nothing. Measured on a 1080p hunt with x264: at 23 the ground keeps its
--     texture, at 26 it is gone. The sizes shown are the worst case (every
--     frame different, walking all the time).
--   - H.264 in an MP4, which every player, Discord and WhatsApp open. It is
--     written in pieces and turned into a plain MP4 at the end
--     (hybrid_fragmented): after a crash the file still plays.
--   - The supervisor (record.ps1) keeps FFmpeg below the game's priority, ends
--     it with a "q" (a kill, after 20 s, would leave the pieces) when the
--     client asks (rec_<id>.stop), closes or the disk is almost full, and goes
--     on by the processor when the video card fails at the start.
--   - No sound: FFmpeg has no source for a program's sound on Windows.
--   - The recording ends when the character leaves the game: the login screen
--     shows the account's e-mail.

local T = LiveTools
local tr = T.tr

local QUALITIES = {
    { label = '1080p leve, 30 fps (recomendado)', width = 1920, height = 1080, fps = 30, crf = 23, size = '1 a 2,5 GB' },
    { label = '1080p fluido, 60 fps', width = 1920, height = 1080, fps = 60, crf = 23, size = '1,5 a 4 GB' },
    { label = '1080p mais nítido, 30 fps', width = 1920, height = 1080, fps = 30, crf = 19, size = '1,5 a 4,5 GB' },
    { label = '720p bem leve, 30 fps', width = 1280, height = 720, fps = 30, crf = 24, size = '0,3 a 1 GB' },
}

local window, button
local phase = 'idle' -- idle | download | starting | recording | saving
local phaseSince = 0
local run -- the id of the recording
local pollEvent
local statusText, statusColor = '', T.DIM
local stalled, lastSeconds = 0, 0

-- one folder script, three uses: "open" shows the folder, "choose" asks for
-- another one. The folder comes back in record.folder
local PS_FOLDER = T.PS_HEAD .. [=[
$dir=@FOLDER@
if (-not $dir) {
  $v=[Environment]::GetFolderPath('MyVideos')
  if (-not $v) { $v=$env:USERPROFILE }
  $dir=Join-Path $v 'Mythos'
}
$back=Join-Path $d 'record.folder'
if ('@MODE@' -eq 'open') {
  New-Item -ItemType Directory -Force -Path $dir | Out-Null
  Invoke-Item -LiteralPath $dir
  exit
}
Add-Type -AssemblyName System.Windows.Forms
$o=New-Object System.Windows.Forms.Form
$o.TopMost=$true
$b=New-Object System.Windows.Forms.FolderBrowserDialog
$b.Description='Pasta dos videos do Mythos'
if (Test-Path -LiteralPath $dir) { $b.SelectedPath=$dir }
if ($b.ShowDialog($o) -ne [System.Windows.Forms.DialogResult]::OK) { exit }
try {
  $t=Join-Path $b.SelectedPath ('mythos-' + [Guid]::NewGuid().ToString('N') + '.tmp')
  [IO.File]::WriteAllText($t, '')
  [IO.File]::Delete($t)
  [IO.File]::WriteAllText($back, 'ok ' + $b.SelectedPath)
} catch { [IO.File]::WriteAllText($back, 'erro') }
]=]

local PS_RECORD = T.PS_HEAD .. T.PS_PICK .. [=[
$ff=Join-Path $d 'ffmpeg.exe'
$st=Join-Path $d 'rec_@RUN@.state'
$stop=Join-Path $d 'rec_@RUN@.stop'
$pg=Join-Path $d 'rec_@RUN@.progress'
$cp=Get-Process -Id @CLIENT@ -ErrorAction SilentlyContinue
$out=''
$size=0
$sec=0
function State($t) { try { [IO.File]::WriteAllText($st, ($t + "`nfile=" + $out + "`nsize=" + $size + "`nsec=" + $sec)) } catch {} }
# nobody reads the files of a client that is gone
function Leave { if ($cp.HasExited) { Remove-Item $st, $stop, $pg -ErrorAction SilentlyContinue }; exit }
function Fail($m) { State ('erro ' + $m); Leave }
function Free { try { (New-Object IO.DriveInfo ([IO.Path]::GetPathRoot($dir))).AvailableFreeSpace } catch { [long]::MaxValue } }
function Progress {
  try {
    $fs=[IO.File]::Open($pg,[IO.FileMode]::Open,[IO.FileAccess]::Read,[IO.FileShare]::ReadWrite)
    $n=[Math]::Min($fs.Length,1024)
    [void]$fs.Seek(-$n,[IO.SeekOrigin]::End)
    $b=New-Object byte[] $n
    [void]$fs.Read($b,0,$n)
    $fs.Close()
    $t=[Text.Encoding]::ASCII.GetString($b)
    $m=[regex]::Matches($t,'total_size=(\d+)')
    if ($m.Count) { $script:size=$m[$m.Count-1].Groups[1].Value }
    $m=[regex]::Matches($t,'out_time_us=(\d+)')
    if ($m.Count) { $script:sec=[Math]::Floor([double]$m[$m.Count-1].Groups[1].Value/1000000) }
  } catch {}
}
if (-not $cp) { exit }
$dir=@FOLDER@
if (-not $dir) {
  $v=[Environment]::GetFolderPath('MyVideos')
  if (-not $v) { $v=$env:USERPROFILE }
  $dir=Join-Path $v 'Mythos'
}
try {
  New-Item -ItemType Directory -Force -Path $dir -ErrorAction Stop | Out-Null
  $t=Join-Path $dir 'mythos-@RUN@.tmp'
  [IO.File]::WriteAllText($t, '')
  [IO.File]::Delete($t)
} catch { Fail 'pasta' }
if ((Free) -lt 1GB) { Fail 'cheio' }
$map=@MAP@
$enc=Pick-Encoder
$out=Join-Path $dir ('Mythos ' + (Get-Date -Format 'yyyy-MM-dd HH-mm-ss') + '@NAME@.mp4')
$why='pronto'
while ($true) {
  $cp.Refresh()
  if ($cp.HasExited) { exit }
  $w=$cp.MainWindowHandle.ToInt64()
  if ($w -eq 0) { Fail 'janela' }
  $a=@ARGS@
  $i=New-Object Diagnostics.ProcessStartInfo
  $i.FileName=$ff
  $i.Arguments=$a.Replace('{HWND}', [string]$w).Replace('{ENC}', $map[$enc]).Replace('{OUT}', $out)
  $i.WorkingDirectory=$d
  $i.UseShellExecute=$false
  $i.CreateNoWindow=$true
  $i.RedirectStandardInput=$true
  $i.RedirectStandardError=$true
  $p=[Diagnostics.Process]::Start($i)
  $err=$p.StandardError.ReadToEndAsync()
  try { $p.PriorityClass='BelowNormal' } catch {}
  $asked=$false
  while (-not $p.HasExited) {
    Progress
    if ($sec -gt 0) { State 'gravando' } else { State 'abrindo' }
    if ((Free) -lt 500MB) { $why='cheio'; $asked=$true }
    if ($cp.HasExited -or (Test-Path $stop)) { $asked=$true }
    if ($asked) {
      try { $p.StandardInput.Write('q'); $p.StandardInput.Flush() } catch {}
      # (the pieces already written play even after a kill)
      if (-not $p.WaitForExit(20000)) { $p.Kill(); $p.WaitForExit() }
      break
    }
    Start-Sleep -Seconds 1
  }
  Progress
  $text=("" + $err.Result)
  if ($asked -or $sec -gt 0 -or $enc -eq 'libx264') { break }
  # the video card did not start: the processor does it
  Remove-Item -LiteralPath $out -ErrorAction SilentlyContinue
  $enc='libx264'
}
if (Test-Path -LiteralPath $out) { $size=(Get-Item -LiteralPath $out).Length } else { $size=0 }
if ($sec -gt 0 -and $size -gt 0) {
  if (-not $asked) { $why='parou' }
  State $why
  Leave
} else {
  Remove-Item -LiteralPath $out -ErrorAction SilentlyContinue
  $kind='ffmpeg'
  if ($asked) { $kind='curto' }
  elseif ($text -match 'Failed to find capture source') { $kind='janela' }
  elseif ($text -match 'Failed to setup graphics capture|Failed opening "|No such filter') { $kind='windows' }
  elseif ($text -match 'No space left') { $kind='cheio' }
  Fail $kind
}
]=]

local ERRORS = {
    pasta = 'Não deu para gravar nessa pasta. Escolha outra.',
    cheio = 'O disco está quase cheio. Libere espaço ou escolha outra pasta.',
    janela = 'Não deu para achar a janela do jogo. Deixe o jogo aberto, sem minimizar.',
    windows = 'O Windows não deixou capturar o jogo. A gravação precisa do Windows 10 (2004) ou mais novo.',
    curto = 'A gravação parou antes de começar.',
    ffmpeg = 'O FFmpeg não conseguiu gravar. Tente outra qualidade.',
}

local function quality()
    return QUALITIES[g_settings.getNumber('record.quality', 1)] or QUALITIES[1]
end

-- each encoder's own way to a constant quality; a cap keeps a wild scene small
local function encoderMap(q)
    local cap = q.fps > 30 and '-maxrate 20M -bufsize 40M' or '-maxrate 14M -bufsize 28M'
    local args = {
        libx264 = string.format('-c:v libx264 -preset veryfast -threads 3 -crf %d %s', q.crf, cap),
        h264_nvenc = string.format('-c:v h264_nvenc -preset p4 -rc vbr -cq %d -b:v 0 %s', q.crf + 3, cap),
        h264_amf = string.format('-c:v h264_amf -usage transcoding -quality balanced -rc cqp -qp_i %d -qp_p %d', q.crf, q.crf + 2),
        h264_qsv = string.format('-c:v h264_qsv -preset veryfast -global_quality %d', q.crf + 2),
    }
    local parts = {}
    for name, text in pairs(args) do
        parts[#parts + 1] = "'" .. name .. "'='" .. text .. "'"
    end
    return '@{' .. table.concat(parts, '; ') .. '}'
end

local function ffmpegArgs(q)
    return table.concat({
        '-hide_banner -loglevel warning -nostats -stats_period 2 -progress rec_' .. run .. '.progress',
        string.format('-filter_complex "gfxcapture=hwnd={HWND}:max_framerate=%d:width=%d:height=%d:resize_mode=scale_aspect:scale_mode=bicubic,'
            .. 'hwdownload,format=bgra,setpts=PTS-STARTPTS,fps=%d,scale=out_color_matrix=bt709:out_range=tv,format=nv12[v]"', q.fps, q.width, q.height, q.fps),
        '-map "[v]" -colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv',
        '{ENC}',
        string.format('-g %d -movflags +hybrid_fragmented -y "{OUT}"', q.fps * 2),
    }, ' ')
end

local function folderText()
    local folder = g_settings.getString('record.folder', '')
    return folder ~= '' and T.latin1(folder) or tr('Vídeos\\Mythos')
end

local function clock(seconds)
    seconds = math.floor(seconds)
    local h, m, s = math.floor(seconds / 3600), math.floor(seconds / 60) % 60, seconds % 60
    return h > 0 and string.format('%d:%02d:%02d', h, m, s) or string.format('%02d:%02d', m, s)
end

local function megabytes(size)
    local mb = size / 1048576
    return mb >= 1024 and (string.format('%.1f GB', mb / 1024):gsub('%.', ',')) or string.format('%d MB', math.ceil(mb))
end

local function render()
    if not window then
        return
    end
    local busy = phase ~= 'idle'
    window.quality:setEnabled(not busy)
    window.chooseButton:setEnabled(not busy)
    window.sizeLine:setText(tr('%s por hora, sem som', tr(quality().size)))
    window.folderLine:setText(folderText())
    window.folderLine:setTooltip(folderText())
    window.statusLine:setText(statusText)
    window.statusLine:setColor(statusColor)
    window.recordButton:setText(tr(busy and 'Parar' or 'Gravar'))
    window.recordButton:setEnabled(phase ~= 'saving')
    if button then
        button:setOn(phase == 'recording')
    end
end

local function status(text, color)
    statusText, statusColor = text, color or T.PLAIN
end

local function setPhase(name)
    phase, phaseSince = name, os.time()
end

-- a line over the game too: the window is usually closed by then
local function tell(text)
    modules.game_textmessage.displayStatusMessage(text)
end

local function cleanRun()
    for _, kind in ipairs({ 'state', 'stop', 'progress' }) do
        T.removeLive('rec_' .. run .. '.' .. kind)
    end
    run = nil
end

local function launch()
    run = T.runId()
    local q = quality()
    local name = (g_game.getCharacterName and g_game.getCharacterName() or ''):gsub('[^%a%d %-]', ''):sub(1, 30)
    local script = T.fill(PS_RECORD, {
        DIR = T.psv(T.liveDir()), RUN = run, CLIENT = tostring(math.floor(g_platform.getProcessId())),
        FOLDER = T.psv(g_settings.getString('record.folder', '')), NAME = name ~= '' and (' ' .. name) or '',
        MAP = encoderMap(q), ARGS = T.psv(ffmpegArgs(q)),
    })
    if not T.runScript('record.ps1', script) then
        run = nil
        setPhase('idle')
        return status(tr('O Windows não deixou abrir o PowerShell para gravar.'), T.BAD)
    end
    stalled, lastSeconds = 0, 0
    setPhase('starting')
    status(tr('Começando a gravar...'))
end

local function readState()
    local text = T.readLive('rec_' .. run .. '.state') or ''
    local out = { what = text:match('^([^\r\n]*)') or '' }
    out.file = text:match('\nfile=([^\r\n]*)') or ''
    out.size = tonumber(text:match('\nsize=(%d+)')) or 0
    out.sec = tonumber(text:match('\nsec=(%d+)')) or 0
    return out
end

local function pollRecording()
    local s = readState()
    local file = T.latin1(s.file:match('([^\\/]+)$') or '')
    local kind = s.what:match('^erro (%a+)')
    if kind then
        cleanRun()
        setPhase('idle')
        status(tr(ERRORS[kind] or ERRORS.ffmpeg), T.BAD)
        return tell(statusText)
    elseif s.what == 'pronto' or s.what == 'cheio' or s.what == 'parou' then
        cleanRun()
        setPhase('idle')
        status(tr(s.what == 'pronto' and 'Vídeo salvo: %s (%s, %s).' or s.what == 'cheio' and 'O disco encheu; vídeo salvo até aqui: %s (%s, %s).'
            or 'A gravação parou; vídeo salvo até aqui: %s (%s, %s).', file, clock(s.sec), megabytes(s.size)), s.what == 'pronto' and T.GOOD or T.BAD)
        return tell(statusText)
    elseif phase == 'saving' then
        if os.time() - phaseSince > 60 then
            cleanRun()
            setPhase('idle')
            status(tr('O gravador não respondeu. Confira a pasta dos vídeos.'), T.BAD)
        end
    elseif s.what == 'gravando' then
        if phase ~= 'recording' then
            setPhase('recording')
            tell(tr('Gravando o jogo. Para parar, clique de novo no botão de gravar.'))
            window:hide()
        end
        stalled = s.sec == lastSeconds and stalled + 1 or 0
        lastSeconds = s.sec
        if stalled >= 8 then
            status(tr('A imagem do jogo parou. Deixe o jogo aberto, sem minimizar.'), T.BAD)
        elseif stalled == 0 and os.time() - phaseSince - s.sec > 15 then
            status(tr('Gravando: %s, %s. O PC não está dando conta: escolha 720p.', clock(s.sec), megabytes(s.size)), T.BAD)
        else
            status(tr('Gravando: %s, %s.', clock(s.sec), megabytes(s.size)), T.GOOD)
        end
    elseif s.what == 'testando' then
        status(tr('Testando a placa de vídeo (só na primeira vez)...'))
    elseif os.time() - phaseSince > 60 then
        g_resources.writeFileContents('/live/rec_' .. run .. '.stop', 'stop')
        run = nil
        setPhase('idle')
        status(tr('O gravador não começou. Tente de novo.'), T.BAD)
    end
end

local function pollDownload()
    local setup = (T.readLive('setup.txt') or ''):gsub('%s+$', '')
    if T.liveExists('ffmpeg.exe') then
        launch()
    elseif setup:sub(1, 4) == 'erro' then
        setPhase('idle')
        status(tr('Não deu para baixar o FFmpeg: %s', setup:sub(7)), T.BAD)
    elseif os.time() - phaseSince > 15 * 60 then
        setPhase('idle')
        status(tr('O download do FFmpeg demorou demais. Tente de novo.'), T.BAD)
    else
        status(tr(setup == 'extraindo' and 'Extraindo o FFmpeg...' or 'Baixando o FFmpeg (114 MB, só na primeira vez)...'))
    end
end

local choosing = 0 -- until when the answer of "Trocar pasta" is looked for

local function pollFolder()
    local back = T.readLive('record.folder')
    if not back then
        return
    end
    choosing = 0
    T.removeLive('record.folder')
    local folder = back:match('^ok ([^\r\n]+)$')
    if folder then
        g_settings.set('record.folder', folder)
        status(tr('Pasta trocada.'), T.GOOD)
    else
        status(tr(ERRORS.pasta), T.BAD)
    end
end

local poll
local function startPolling()
    removeEvent(pollEvent)
    pollEvent = nil
    if phase ~= 'idle' or os.time() < choosing then
        pollEvent = scheduleEvent(poll, 1000)
    end
end

-- every look runs guarded: a fault here must never stop the game
poll = function()
    pollEvent = nil
    local ok, fault = pcall(function()
        if phase == 'download' then
            pollDownload()
        elseif phase ~= 'idle' then
            pollRecording()
        end
        if choosing > 0 then
            pollFolder()
        end
    end)
    if not ok then
        g_logger.error('[game_live] ' .. tostring(fault))
    end
    render()
    startPolling()
end

local function stopRecording()
    if phase == 'download' then
        setPhase('idle')
        status(tr('Gravação cancelada.'), T.DIM)
    elseif phase == 'starting' or phase == 'recording' then
        g_resources.writeFileContents('/live/rec_' .. run .. '.stop', 'stop')
        setPhase('saving')
        status(tr('Salvando o vídeo...'))
    end
end

function toggleRecording()
    if not window then
        return
    end
    if phase ~= 'idle' then
        stopRecording()
    elseif not g_game.isOnline() then
        status(tr('Entre com um personagem para gravar.'), T.BAD)
    elseif T.liveExists('ffmpeg.exe') then
        launch()
    else
        setPhase('download')
        status(tr('Baixando o FFmpeg (114 MB, só na primeira vez)...'))
        T.startInstall()
    end
    render()
    startPolling()
end

local function runFolder(mode)
    return T.runScript('folder.ps1', T.fill(PS_FOLDER, {
        DIR = T.psv(T.liveDir()), FOLDER = T.psv(g_settings.getString('record.folder', '')), MODE = mode,
    }))
end

function openRecordFolder()
    runFolder('open')
end

function chooseRecordFolder()
    T.removeLive('record.folder')
    if runFolder('choose') then
        choosing = os.time() + 300
        status(tr('Escolha a pasta na janela do Windows que abriu.'))
        render()
        startPolling()
    end
end

function hideRecorder()
    if window then
        window:hide()
    end
end

-- the fixed words, again at each opening: the language may have changed
local function setLabels()
    window:setText(tr('Gravar vídeo'))
    window.note:setText(tr('O vídeo mostra a janela toda, até as suas mensagens.'))
    window.folderCaption:setText(tr('Pasta'))
    window.qualityCaption:setText(tr('Qualidade'))
    window.chooseButton:setText(tr('Trocar pasta'))
    window.openButton:setText(tr('Abrir pasta'))
    window.closeButton:setText(tr('Fechar'))
end

function toggleRecorder()
    if not window then
        return
    end
    if window:isVisible() then
        return window:hide()
    end
    setLabels()
    window:show()
    window:raise()
    window:focus()
    render()
end

local function onRecorderGameEnd()
    stopRecording()
    hideRecorder()
end

function initRecorder()
    g_ui.importStyle('record')
    window = g_ui.createWidget('RecordWindow', rootWidget)
    window:hide()
    setLabels()
    for i, q in ipairs(QUALITIES) do
        window.quality:addOption(tr(q.label), i)
    end
    window.quality:setCurrentIndex(math.max(1, math.min(#QUALITIES, g_settings.getNumber('record.quality', 1))))
    window.quality.onOptionChange = function(_, _, data)
        g_settings.set('record.quality', data)
        render()
    end
    status(tr('Pronto para gravar.'), T.DIM)
    render()
    button = modules.client_topmenu.addRightGameToggleButton('recordButton', tr('Gravar vídeo'), '/game_live/images/record', toggleRecorder)
    connect(g_game, { onGameEnd = onRecorderGameEnd })
end

function terminateRecorder()
    if not window then
        return
    end
    disconnect(g_game, { onGameEnd = onRecorderGameEnd })
    stopRecording()
    removeEvent(pollEvent)
    pollEvent = nil
    if button then
        button:destroy()
        button = nil
    end
    window:destroy()
    window = nil
end
