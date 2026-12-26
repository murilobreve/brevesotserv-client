@echo off
setlocal
rem ======================================================================
rem  Mythos - libera o presente de Natal de novo: todas as contas podem
rem  abrir o bau do Papai Noel mais uma vez. O jogo continua ligado.
rem  Antes de liberar, guarda na VPS uma copia de quem ja tinha aberto.
rem  Quem ja ganhou um premio fica com ele.
rem ======================================================================
set "CHAVE=%USERPROFILE%\.ssh\baiak"
set "VPSFILE=%USERPROFILE%\.ssh\mythos-vps.txt"
set "VPS="
if not exist "%CHAVE%" (
    echo ERRO: a chave SSH nao esta em %CHAVE%
    goto :fim
)
if exist "%~dp0vps-endereco.bat" call "%~dp0vps-endereco.bat" usar
if not defined VPS if exist "%VPSFILE%" set /p VPS=<"%VPSFILE%"
if not defined VPS (
    echo O endereco da VPS ainda nao esta guardado neste PC.
    echo Ponha este arquivo na mesma pasta do vps-endereco.bat e rode de novo.
    goto :fim
)
echo Isto deixa TODO MUNDO abrir o presente de Natal mais uma vez.
set "R="
set /p "R=Liberar agora? (S/N) "
if /i not "%R:~0,1%"=="S" (
    echo Nada foi mudado.
    goto :fim
)
ssh -o ConnectTimeout=20 -i "%CHAVE%" %VPS% "tr -d '\r' | sed '1,/^#INICIO-SH/d' | bash -s" < "%~f0"
if errorlevel 1 (
    echo.
    echo NAO DEU CERTO. Copie as linhas acima e me mande.
)

:fim
echo.
pause
exit /b

rem Daqui para baixo e o que roda no servidor.
#INICIO-SH
set -uo pipefail
cd "${RAIZ:-/opt/brevesot}" || { echo "ERRO: a pasta do servidor nao foi encontrada."; exit 1; }
. tools/deploy/lib.sh
db_init
[ -n "${DB_TESTE:-}" ] && db_args[-1]=$DB_TESTE
ano=$(date +%Y)
conta() { mysql "${db_args[@]}" -N -e "SELECT COUNT(*) FROM mythos_christmas_gift WHERE year = $ano"; }
antes=$(conta) || { echo "ERRO: nao consegui ler quem abriu o presente. Nada foi mudado."; exit 1; }
if [ "$antes" = 0 ]; then
	echo "Ninguem abriu o presente ainda: todo mundo ja pode abrir."
	exit 0
fi
umask 077
pasta="${BACKUPS:-/opt/brevesot-backups}"
copia="$pasta/presente-de-natal-$(date +%Y%m%d-%H%M%S).sql"
mkdir -p "$pasta" && mysqldump "${db_args[@]}" --no-create-info --insert-ignore --where="year = $ano" mythos_christmas_gift > "$copia" && tail -1 "$copia" | grep -q "Dump completed" || {
	echo "ERRO: nao consegui guardar a copia. Nada foi mudado."
	exit 1
}
mysql "${db_args[@]}" -e "DELETE FROM mythos_christmas_gift WHERE year = $ano" || { echo "ERRO: o banco nao deixou liberar. Nada foi mudado."; exit 1; }
echo
echo "PRONTO. $antes contas ja tinham aberto o presente e agora podem abrir de novo."
echo "Vale na hora, sem reiniciar o jogo."
echo "Copia de quem tinha aberto: $copia"
