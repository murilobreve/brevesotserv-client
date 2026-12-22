@echo off
rem Mythos - testa neste PC se a live na Twitch consegue filmar o jogo. Nada
rem e enviado para a internet: grava 10 segundos da janela do jogo em
rem testar-live\live-teste.mp4 e abre o video. Deixe o jogo aberto, com o
rem personagem dentro, antes de rodar.
rem A primeira vez baixa o FFmpeg (114 MB), o mesmo que os jogadores usam.
rem O resultado fica em testar-live\testar-live.txt: mande para o Claude.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\testar-live.ps1"
echo.
pause
