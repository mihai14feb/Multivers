@echo off
rem Testul mare: tot drumul demo cu toate worker-ele reale instalate (video, radar, audio), pe o copie izolata.
cd /d "%~dp0..\.."
title Multivers verificare cu worker-e reale
set "PATH=%CD%\.tools\ffmpeg\bin;%PATH%"
set PYTHONUTF8=1
".venv\Scripts\python.exe" scripts\verifica_complet.py --reale toate %*
pause
