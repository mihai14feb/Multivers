@echo off
rem Toate testele din repo, cu o singura comanda.
cd /d "%~dp0..\.."
title Multivers teste
set "PATH=%CD%\.tools\ffmpeg\bin;%PATH%"
".venv\Scripts\python.exe" scripts\teste.py %*
pause
