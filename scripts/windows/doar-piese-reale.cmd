@echo off
rem Scoate piesele demo din aplicatie; raman doar piesele reale. Face intai o copie a bazei.
chcp 65001 >nul
cd /d "%~dp0..\.."
set PYTHONUTF8=1
".venv\Scripts\python.exe" scripts\doar_piese_reale.py %*
pause
