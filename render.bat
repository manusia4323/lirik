@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

if not exist "venv\Scripts\python.exe" (
    echo [!] Virtual environment belum ada.
    echo     Jalankan setup.bat dulu.
    pause
    exit /b 1
)

call venv\Scripts\activate.bat
echo ============================================================
echo   RENDER VIDEO LIRIK
echo ============================================================
echo.
python kinetic_lyrics.py %*

echo.
pause
