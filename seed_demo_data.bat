@echo off
echo =========================================================
echo   Seeding Full Demo Data (Properties, Tenants, Payments)
echo =========================================================
cd /d "%~dp0backend"
if exist "venv\Scripts\python.exe" (
    venv\Scripts\python.exe -m app.seed --demo
    pause
) else (
    echo Error: Virtual environment not found in backend\venv.
    pause
)
