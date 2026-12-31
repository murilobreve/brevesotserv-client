@echo off
rem Mythos - liga a live no Kick: quem transmite no Kick pelo OBS ganha o bonus
rem de 10%% de experiencia e loot. Entra na VPS por SSH, atualiza o servidor e
rem roda o tools/deploy/ativar-kick.sh, que pede o Client ID e o Client Secret
rem do aplicativo criado em https://kick.com/settings/developer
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

echo == ligando a live no Kick
echo    para colar aqui: botao direito do mouse
ssh -t -i "%CHAVE%" %VPS% "cd /opt/brevesot && NO_RESTART=1 bash tools/deploy/update-server.sh && bash tools/deploy/ativar-kick.sh"
if errorlevel 1 (
    echo.
    echo Parou com erro. Copie as linhas acima e mande, sem a chave secreta.
)

:fim
echo.
pause
