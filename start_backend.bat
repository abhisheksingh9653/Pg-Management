@echo off
echo ===================================================
echo   Starting PG Management System - FastAPI Backend
echo ===================================================
cd /d "%~dp0backend"
if exist "venv\Scripts\python.exe" (
    venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8001 --reload
) else (
    echo Error: Virtual environment not found in backend\venv.
    pause
)
