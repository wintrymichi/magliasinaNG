@echo off
rem Avvia la dashboard dello swarm (porta 8787, visibile anche in rete locale).
rem Alla prima partenza Windows chiede il permesso del firewall: spunta "Reti private" e conferma.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0server.ps1"
pause
