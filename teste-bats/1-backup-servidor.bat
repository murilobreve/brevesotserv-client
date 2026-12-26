@echo off
rem Mythos - faz um backup do banco do jogo na VPS, para rodar antes de
rem atualizar. O jogo continua ligado. Dois cliques e pronto.
rem Deixe na mesma pasta do atualizar-servidor.bat.
setlocal
set "CHAVE=%USERPROFILE%\.ssh\baiak"
set "VPSFILE=%USERPROFILE%\.ssh\mythos-vps.txt"
set "VPS="

if exist "%CHAVE%" goto :temchave
echo ERRO: chave SSH nao encontrada em %CHAVE%
goto :fim
:temchave

if not exist "%~dp0vps-endereco.bat" goto :lerarquivo
call "%~dp0vps-endereco.bat" usar
if errorlevel 1 goto :fim
:lerarquivo
if not defined VPS if exist "%VPSFILE%" set /p VPS=<"%VPSFILE%"
if defined VPS goto :temvps
echo ERRO: nao achei o endereco da VPS.
echo Ponha este arquivo na mesma pasta do atualizar-servidor.bat e rode de novo.
goto :fim
:temvps

echo == fazendo o backup do banco na VPS, o jogo continua ligado
ssh -o ConnectTimeout=20 -i "%CHAVE%" %VPS% "cd /opt/brevesot && bash tools/deploy/backup-banco.sh && f=$(ls -t /opt/brevesot-backups/hora/canary-*.sql.gz | head -1) && c=/opt/brevesot-backups/antes-de-atualizar-$(date +%%Y%%m%%d-%%H%%M%%S).sql.gz && cp -p $f $c && ls -lh $c"
if errorlevel 1 goto :falhou
echo.
echo BACKUP PRONTO. Agora pode rodar o 2-atualizar-servidor.bat.
goto :fim

:falhou
echo.
echo O BACKUP FALHOU. Nao atualize ainda: copie as linhas acima e mande.

:fim
echo.
pause
