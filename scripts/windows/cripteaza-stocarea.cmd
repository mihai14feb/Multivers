@echo off
rem Cripteaza fisierele din stocare ramase in clar (de pilda scrise de un API pornit inainte de instalarea criptarii).
chcp 65001 >nul
cd /d "%~dp0..\.."
set PYTHONUTF8=1
".venv\Scripts\python.exe" scripts\cripteaza_stocarea.py %*
pause
