@echo off
rem Ce placa video vede worker-ul audio, ce treapta de separare alege si cat de repede merge.
cd /d "%~dp0..\.."
title Multivers verificare audio
set "PATH=%CD%\.tools\ffmpeg\bin;%PATH%"
set PYTHONUTF8=1
".venv\Scripts\python.exe" -m multivers_audio verifica %*
pause
