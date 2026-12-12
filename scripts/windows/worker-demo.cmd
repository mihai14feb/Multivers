@echo off
rem Worker simulat Multivers: termina job-urile din cozi cu date de test.
rem Pentru interfata inainte de worker-ele reale si ca plan B la demo.
rem Doar unele cozi: worker-demo.cmd --cozi video,radar
cd /d "%~dp0..\.."
title Multivers worker simulat
if not exist ".venv\Scripts\python.exe" (
  echo Ruleaza intai scripts\windows\porneste.cmd
  pause
  exit /b 1
)
".venv\Scripts\python.exe" scripts\worker_demo.py %*
pause
