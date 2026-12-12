@echo off
rem Verificare cap-coada pe o copie izolata: nu atinge catalogul si nici API-ul pornit.
cd /d "%~dp0..\.."
title Multivers verificare completa
set "PATH=%CD%\.tools\ffmpeg\bin;%PATH%"
".venv\Scripts\python.exe" scripts\verifica_complet.py %*
pause
