@echo off
rem Mythos - liga a live na Twitch: o botao "Live na Twitch" do client do
rem Windows e o bonus de 10%% de experiencia e loot. Entra na VPS por SSH,
rem atualiza o servidor e roda o tools/deploy/ativar-twitch.sh, que pede:
rem   - Client ID e Client Secret do app "Mythos Servidor" (Confidencial)
rem   - Client ID do app "Mythos Client" (Publico)
rem Os dois apps sao criados em https://dev.twitch.tv/console/apps
rem O segredo e digitado direto na VPS: nao fica neste PC.
rem Basta rodar uma vez. Rodar de novo troca as chaves.
setlocal
set "CHAVE=%USERPROFILE%\.ssh\baiak"

if not exist "%CHAVE%" (
    echo ERRO: chave SSH nao encontrada em %CHAVE%
    goto :fim
)
rem o endereco da VPS fica neste PC, fora do git (vps-endereco.bat)
call "%~dp0vps-endereco.bat" usar || goto :fim

echo == ligando a live na Twitch
echo    para colar aqui: botao direito do mouse
ssh -t -i "%CHAVE%" %VPS% "cd /opt/brevesot && NO_RESTART=1 bash tools/deploy/update-server.sh && bash tools/deploy/ativar-twitch.sh"
if errorlevel 1 (
    echo.
    echo Parou com erro. Copie as linhas acima e mande, sem a chave secreta.
)

:fim
echo.
pause
