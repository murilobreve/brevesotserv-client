@echo off
rem Mythos - atualiza SO O SITE na VPS. O jogo nao reinicia e ninguem cai.
rem Deixe este arquivo na mesma pasta do vps-endereco.bat.
setlocal
set "CHAVE=%USERPROFILE%\.ssh\baiak"
if not exist "%CHAVE%" (
    echo Este PC nao tem a chave que entra na VPS: %CHAVE%
    goto :fim
)
if not exist "%~dp0vps-endereco.bat" (
    echo Falta o vps-endereco.bat nesta pasta. Extraia o zip inteiro antes de abrir.
    goto :fim
)
call "%~dp0vps-endereco.bat" usar || goto :fim

echo == atualizando so o site, o jogo continua no ar
ssh -t -i "%CHAVE%" %VPS% "cd /opt/brevesot && SITE_ONLY=1 bash tools/deploy/update-server.sh && git log -1 --oneline"
if errorlevel 1 (
    echo.
    echo Parou com erro. Copie as linhas acima e mande.
) else (
    echo.
    echo Pronto. No site, aperte Ctrl+F5 para ver.
)

:fim
echo.
pause
