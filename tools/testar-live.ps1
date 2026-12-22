# Mythos - testar-live.bat: films the game's window for 10 seconds with the
# same FFmpeg and the same capture as modules/game_live/live.lua (keep the
# filter line equal to its ffmpegArgs), says whether the picture is black and
# which video cards can encode. Plain ASCII. Nothing is sent anywhere.
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$d = Join-Path (Split-Path -Parent $PSScriptRoot) 'testar-live'
New-Item -ItemType Directory -Force -Path $d | Out-Null
$ff = Join-Path $d 'ffmpeg.exe'
$txt = Join-Path $d 'testar-live.txt'
$video = Join-Path $d 'live-teste.mp4'
Set-Content -Path $txt -Value ('testar-live ' + (Get-Date))
function Say($t) { Write-Host $t; Add-Content -Path $txt -Value $t }

Say ('Windows ' + [Environment]::OSVersion.Version)
if (-not (Test-Path $ff)) {
    $url = 'https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip'
    $z = Join-Path $d 'ffmpeg.zip'
    $x = Join-Path $d 'x'
    try {
        $ErrorActionPreference = 'Stop'
        Write-Host '== baixando o FFmpeg (114 MB, so na primeira vez)'
        Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile $z
        $c = (Invoke-WebRequest -UseBasicParsing -Uri ($url + '.sha256')).Content
        if ($c -is [byte[]]) { $c = [Text.Encoding]::ASCII.GetString($c) }
        if ((Get-FileHash -Path $z -Algorithm SHA256).Hash -ne ($c.Trim() -split '\s+')[0]) { throw 'o arquivo baixado nao confere (SHA-256)' }
        Expand-Archive -Force -Path $z -DestinationPath $x
        Move-Item -Force -Path (Get-ChildItem -Recurse -Path $x -Filter ffmpeg.exe | Select-Object -First 1).FullName -Destination $ff
        Remove-Item -Recurse -Force $x, $z
    } catch {
        Say ('ERRO ao baixar o FFmpeg: ' + $_.Exception.Message)
        exit 1
    }
    $ErrorActionPreference = 'Continue'
}

$game = Get-Process | Where-Object { $_.MainWindowTitle -eq 'Mythos' } | Select-Object -First 1
if (-not $game) {
    Say 'ERRO: nao achei a janela do jogo. Abra o Mythos, entre com um personagem e rode de novo.'
    exit 1
}
Say ('jogo: ' + $game.ProcessName)
$w = $game.MainWindowHandle.ToInt64()

function Run($log, $a) {
    $p = Start-Process -FilePath $ff -ArgumentList $a -NoNewWindow -PassThru -Wait -RedirectStandardError $log -RedirectStandardOutput (Join-Path $d 'ffmpeg.out')
    return $p.ExitCode
}
$log = Join-Path $d 'ffmpeg.log'

Write-Host '== filmando o jogo por 10 segundos (nao minimize; pode passar outra janela por cima)'
Remove-Item $video -ErrorAction SilentlyContinue
$f = 'gfxcapture=hwnd=' + $w + ':max_framerate=30:width=1280:height=720:resize_mode=scale_aspect:scale_mode=bicubic,hwdownload,format=bgra,setpts=PTS-STARTPTS,fps=30,scale=out_color_matrix=bt709:out_range=tv,format=nv12[v]'
$r = Run $log ('-hide_banner -loglevel warning -filter_complex "' + $f + '" -map "[v]" -t 10 -c:v libx264 -preset veryfast -threads 2 -pix_fmt yuv420p -y "' + $video + '"')
if ($r -ne 0 -or -not (Test-Path $video)) {
    Say 'CAPTURA: FALHOU'
    Get-Content $log | Select-Object -Last 12 | ForEach-Object { Say ('  ' + $_) }
} else {
    [void](Run $log ('-hide_banner -i "' + $video + '" -vf blackdetect=d=1:pix_th=0.05 -an -f null -'))
    if (Select-String -Path $log -Pattern 'black_start' -Quiet) { Say 'CAPTURA: IMAGEM PRETA' } else { Say 'CAPTURA: OK' }
    Get-Content $log | Select-String 'black_start|frame=|Duration' | Select-Object -Last 4 | ForEach-Object { Say ('  ' + $_.Line.Trim()) }
}

foreach ($n in 'h264_nvenc', 'h264_amf', 'h264_qsv') {
    $r = Run $log ('-hide_banner -loglevel error -f lavfi -i testsrc2=size=1280x720:rate=30 -t 1 -c:v ' + $n + ' -f null -')
    if ($r -eq 0) { Say ($n + ': funciona') } else { Say ($n + ': nao tem neste PC') }
}
Write-Host ''
Write-Host ('Resultado salvo em ' + $txt)
if (Test-Path $video) { Invoke-Item $video }
