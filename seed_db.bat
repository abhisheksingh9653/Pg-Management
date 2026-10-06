@echo off
echo ===================================================
echo   Seeding Database (Admin Account)
echo ===================================================
cd /d "%~dp0backend"
if exist "venv\Scripts\python.exe" (
    venv\Scripts\python.exe -m app.seed
    pause
) else (
    echo Error: Virtual environment not found in backend\venv.
    pause
)
