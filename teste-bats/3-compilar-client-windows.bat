@echo off
rem Mythos - compila e publica o client de Windows, de qualquer pasta.
rem So chama o compilar-cliente-directx.bat que ja esta na pasta do client:
rem ele baixa a versao nova sozinho e no fim pergunta se publica (S).
setlocal
set "PASTA="
for %%P in ("C:\dev\brevesotserv-client" "%~dp0..\brevesotserv-client" "%USERPROFILE%\brevesotserv-client") do if not defined PASTA if exist "%%~P\compilar-cliente-directx.bat" set "PASTA=%%~fP"
if defined PASTA goto :achou
echo Nao achei a pasta do client neste PC.
echo Abra a pasta brevesotserv-client e de dois cliques no compilar-cliente-directx.bat.
echo.
pause
exit /b 1

:achou
echo Pasta do client: "%PASTA%"
call "%PASTA%\compilar-cliente-directx.bat"
exit /b
