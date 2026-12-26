$ErrorActionPreference = 'Continue'
New-Item -ItemType Directory -Force C:\fake, "$env:USERPROFILE\.ssh" | Out-Null
Add-Type -OutputAssembly C:\fake\ssh.exe -OutputType ConsoleApplication -TypeDefinition @'
using System; using System.Diagnostics; using System.IO;
class P { static int Main(string[] a) {
  File.AppendAllText(@"C:\fake\chamadas.txt", string.Join(" | ", a) + "\r\n");
  File.WriteAllText(@"C:\fake\cmd.sh", a[a.Length-1] + "\n");
  var q = Process.Start(new ProcessStartInfo(@"C:\Program Files\Git\bin\bash.exe", "C:/fake/cmd.sh") { UseShellExecute = false });
  q.WaitForExit(); return q.ExitCode; } }
'@
$env:PATH = "C:\fake;$env:PATH"
@'
mkdir -p /opt/brevesot/tools/deploy
printf 'db_init() { db_args=(-h x -u y banco); }\n' > /opt/brevesot/tools/deploy/lib.sh
echo 7 > /tmp/abertos
printf '#!/bin/bash\ncase "$*" in *COUNT*) cat /tmp/abertos;; *DELETE*) echo 0 > /tmp/abertos;; esac\n' > /usr/bin/mysql
printf '#!/bin/bash\necho "INSERT de mentira"\necho "-- Dump completed on hoje"\n' > /usr/bin/mysqldump
chmod +x /usr/bin/mysql /usr/bin/mysqldump
'@ | Set-Content C:\fake\prepara.sh
(Get-Content C:\fake\prepara.sh -Raw).Replace("`r","") | Set-Content -NoNewline C:\fake\prepara.sh
& 'C:\Program Files\Git\bin\bash.exe' C:/fake/prepara.sh
$pasta = "$env:USERPROFILE\Downloads\Meus arquivos (1)"
New-Item -ItemType Directory -Force $pasta | Out-Null
Copy-Item teste-bats\liberar-presente-de-natal.bat $pasta
function Roda($entrada) {
  "######## resposta: $entrada"
  cmd /c "echo $entrada| ""$pasta\liberar-presente-de-natal.bat""" 2>&1
  "-------- saiu com $LASTEXITCODE"
}
"===== sem a chave"
Roda 'S'
Set-Content "$env:USERPROFILE\.ssh\baiak" 'x'
"===== com a chave e sem o endereco"
Roda 'S'
"===== com o endereco guardado e o arquivo sozinho na pasta de downloads"
Set-Content "$env:USERPROFILE\.ssh\mythos-vps.txt" 'root@1.2.3.4'
Roda 'n'
"chamadas ao ssh ate aqui: $((Get-Content C:\fake\chamadas.txt -ErrorAction SilentlyContinue | Measure-Object).Count)"
Roda 'S'
"===== outra vez, ao lado do vps-endereco.bat"
Copy-Item teste-bats\vps-endereco.bat $pasta
Roda 'sim'
"===== servidor com problema"
& 'C:\Program Files\Git\bin\bash.exe' -c 'mv /opt/brevesot /opt/outro'
Roda 'S'
"===== chamadas ao ssh"
Get-Content C:\fake\chamadas.txt
exit 0
