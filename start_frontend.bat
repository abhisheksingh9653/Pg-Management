@echo off
echo ===================================================
echo   Serving PG Management System - Frontend (Port 5500)
echo ===================================================
cd /d "%~dp0frontend"
echo Opening browser at http://127.0.0.1:5500/login.html...
start http://127.0.0.1:5500/login.html
"%~dp0backend\venv\Scripts\python.exe" -m http.server 5500 --bind 127.0.0.1
pause
