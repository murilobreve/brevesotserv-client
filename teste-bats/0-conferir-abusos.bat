@echo off
setlocal
set "CHAVE=%USERPROFILE%\.ssh\baiak"
set "VPSFILE=%USERPROFILE%\.ssh\mythos-vps.txt"
set "SAIDA=%~dp0conferencia-mythos.txt"
set "VPS="
if not exist "%CHAVE%" (
    echo ERRO: a chave SSH nao esta em %CHAVE%
    goto :fim
)
if exist "%~dp0vps-endereco.bat" call "%~dp0vps-endereco.bat" usar
if not defined VPS if exist "%VPSFILE%" set /p VPS=<"%VPSFILE%"
if not defined VPS (
    echo O endereco da VPS ainda nao esta guardado neste PC.
    echo Abra uma vez o vps-endereco.bat e rode este de novo.
    goto :fim
)
echo Lendo o banco do servidor, so consulta. Leva menos de um minuto.
ssh -i "%CHAVE%" %VPS% "tr -d '\r' | sed '1,/^#INICIO-SH/d' | bash -s" < "%~f0" > "%SAIDA%"
if errorlevel 1 (
    echo.
    echo Nao deu para ler. Veja a mensagem acima e me mande uma foto.
    goto :fim
)
echo Pronto: %SAIDA%
start "" notepad "%SAIDA%"

:fim
echo.
pause
exit /b

#INICIO-SH
# so um teste
set -uo pipefail
echo "Conferencia de $(date +%Y) (so leitura)"
t() { echo; echo "== $1"; }
t "1. acentos: ação, não, é"
if [ $(printf "a\rb" | wc -c) = 3 ]; then echo "   barra r certa"; fi
r=""; [ -n "$r" ] || echo "   nada aqui"
echo FIM-DO-SCRIPT
