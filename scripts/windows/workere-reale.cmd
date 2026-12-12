@echo off
rem Instaleaza si porneste worker-ele reale (video, radar). Ruleaza intai porneste.cmd.
powershell -NoExit -ExecutionPolicy Bypass -File "%~dp0workere-reale.ps1"
