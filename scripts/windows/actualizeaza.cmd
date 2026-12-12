@echo off
rem Ia ultimele modificari din GitHub, fara sa reporneasca nimic. API-ul se reincarca singur.
cd /d "%~dp0..\.."
title Multivers actualizare
git pull --ff-only
if errorlevel 1 git -c http.version=HTTP/1.1 pull --ff-only
git log --oneline -1
pause
