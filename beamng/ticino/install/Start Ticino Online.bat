@echo off
rem Starts BeamNG.drive for a BeamMP server with the Ticino, with the Ticino server beside it (start_ticino.ps1 -Online).
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start_ticino.ps1" -Online %*
if errorlevel 1 pause
