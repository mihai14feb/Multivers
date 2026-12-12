@echo off
rem Verifica API-ul, Redis, Claude si un worker pe coada radar.
cd /d "%~dp0..\.."
title Multivers verificare
".venv\Scripts\python.exe" scripts\verifica.py %*
pause
