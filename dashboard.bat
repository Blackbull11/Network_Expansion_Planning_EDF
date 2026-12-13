@echo off
rem Interactive dashboard (double-click). Opens http://127.0.0.1:8050/ in the browser.
rem Stop it with Ctrl+C in this window, or close the window.
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
set "PY="
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
if not defined PY if exist "..\.venv\Scripts\python.exe" set "PY=..\.venv\Scripts\python.exe"
if not defined PY (where py >nul 2>nul && set "PY=py -3")
if not defined PY set "PY=python"
%PY% dashboard\server.py --open %*
if errorlevel 1 pause
