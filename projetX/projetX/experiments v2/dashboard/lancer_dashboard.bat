@echo off
rem Lance le tableau de bord (double-clic possible). Options transmises au script PowerShell :
rem   lancer_dashboard.bat -Rapide      données sans relancer l'analyse
rem   lancer_dashboard.bat -SansMaj     serveur seul
rem   lancer_dashboard.bat -Port 8060   autre port
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0lancer_dashboard.ps1" %*
pause
