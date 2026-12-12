@echo off
rem Testul mare: tot drumul demo cu worker-ele reale pe video si radar, pe o copie izolata.
cd /d "%~dp0..\.."
title Multivers verificare cu worker-e reale
set "PATH=%CD%\.tools\ffmpeg\bin;%PATH%"
".venv\Scripts\python.exe" scripts\verifica_complet.py --reale video,radar %*
pause
