
$ErrorActionPreference = 'Continue'
New-Item -ItemType Directory -Force C:\fake, "$env:USERPROFILE\.ssh", C:\dev\brevesotserv-client | Out-Null
Add-Type -OutputAssembly C:\fake\ssh.exe -OutputType ConsoleApplication -TypeDefinition @'
using System; using System.Diagnostics; using System.IO;
class P { static int Main(string[] a) {
  File.AppendAllText(@"C:\fake\chamadas.txt", string.Join(" | ", a) + "\r\n");
  File.WriteAllText(@"C:\fake\cmd.sh", a[a.Length-1] + "\n");
  var q = Process.Start(new ProcessStartInfo(@"C:\Program Files\Git\bin\bash.exe", "C:/fake/cmd.sh") { UseShellExecute = false });
  q.WaitForExit(); return q.ExitCode; } }
'@
$env:PATH = "C:\fake;$env:PATH"
Set-Content "$env:USERPROFILE\.ssh\baiak" 'x'
@'
mkdir -p /opt/brevesot/tools/deploy /opt/brevesot-backups/hora && cd /opt/brevesot
printf 'echo x | gzip > /opt/brevesot-backups/hora/canary-20261226.sql.gz\necho "backup de mentira feito"\n' > tools/deploy/backup-banco.sh
printf 'echo "update de mentira: RESTART_MINUTES=[${RESTART_MINUTES:-}] NO_RESTART=[${NO_RESTART:-}] SITE_ONLY=[${SITE_ONLY:-}]"\n' > tools/deploy/update-server.sh
git init -q . && git config user.email a@b.c && git config user.name t && git add -A && git commit -q -m "versao de mentira"
'@ | Set-Content C:\fake\prepara.sh
(Get-Content C:\fake\prepara.sh -Raw).Replace("`r","") | Set-Content -NoNewline C:\fake\prepara.sh
& 'C:\Program Files\Git\bin\bash.exe' C:/fake/prepara.sh
Set-Content C:\dev\brevesotserv-client\compilar-cliente-directx.bat "@echo off`r`necho compilador chamado, pasta %~dp0, argumentos [%*]`r`npause"
$pasta = "$env:USERPROFILE\Downloads\mythos-atualizar (1)"
New-Item -ItemType Directory -Force $pasta | Out-Null
Copy-Item teste-bats\*.bat $pasta
# the open Notepad would hold this script's pipe: noted and closed
$vigia = Start-Job { while ($true) { Get-Process notepad -ErrorAction SilentlyContinue | ForEach-Object { Add-Content C:\fake\notepad.txt ('aberto: ' + $_.MainWindowTitle); Stop-Process -Id $_.Id -Force }; Start-Sleep -Milliseconds 1500 } }
function Roda($bat, $entrada) {
  "######## $bat"
  if ($entrada) { cmd /c "echo $entrada| ""$pasta\$bat""" 2>&1 } else { cmd /c """$pasta\$bat"" < NUL" 2>&1 }
  "-------- saiu com $LASTEXITCODE"
}
"===== sem o endereco guardado"
Roda '0-conferir-abusos.bat'
"===== endereco digitado errado, depois certo"
Roda 'vps-endereco.bat' 'root@1.2.3.4;x'
Roda 'vps-endereco.bat' 'root@1.2.3.4'
Get-Content "$env:USERPROFILE\.ssh\mythos-vps.txt"
"===== com o endereco guardado"
'0-conferir-abusos.bat','1-backup-servidor.bat','2-atualizar-servidor.bat','3-compilar-client-windows.bat','extra-atualizar-so-o-site.bat' | ForEach-Object { Roda $_ }
"===== o texto que o Bloco de Notas abriu"
Get-Content "$pasta\conferencia-mythos.txt" -Encoding UTF8
Get-Content C:\fake\notepad.txt
"===== sem a pasta do client"
Remove-Item -Recurse -Force C:\dev\brevesotserv-client
Roda '3-compilar-client-windows.bat'
"===== chamadas ao ssh"
Get-Content C:\fake\chamadas.txt
Stop-Job $vigia
exit 0
