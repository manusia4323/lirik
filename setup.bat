@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo ============================================================
echo   SETUP VIDEO LIRIK - Python 3.12 + MoviePy 2.x
echo ============================================================
echo.

where py >nul 2>nul
if errorlevel 1 (
    echo [!] Python launcher "py" tidak ditemukan.
    echo     Install Python 3.12.10 dari python.org dan centang "Add python.exe to PATH".
    pause
    exit /b 1
)

py -3.12 -c "import sys" >nul 2>nul
if errorlevel 1 (
    echo [!] Python 3.12 tidak ditemukan.
    echo     Install Python 3.12.10 ^(64-bit^) dari:
    echo     https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe
    echo     Centang "Add python.exe to PATH" saat instalasi.
    pause
    exit /b 1
)

if not exist "venv\Scripts\python.exe" (
    echo [1/4] Membuat virtual environment...
    py -3.12 -m venv venv
    if errorlevel 1 (
        echo [!] Gagal membuat venv.
        pause
        exit /b 1
    )
) else (
    echo [1/4] Virtual environment sudah ada.
)

call venv\Scripts\activate.bat

echo [2/4] Memperbarui pip...
python -m pip install --upgrade pip

echo [3/4] Menginstall dependensi...
pip install -r requirements.txt
if errorlevel 1 (
    echo [!] Instalasi dependensi gagal. Baca PANDUAN.md bagian Troubleshooting.
    pause
    exit /b 1
)

echo [4/4] Mengunduh font...
python download_fonts.py

echo.
echo ============================================================
echo   CEK LINGKUNGAN
echo ============================================================
python kinetic_lyrics.py --check

echo.
echo Selesai. Langkah berikutnya:
echo   1. Letakkan lagu di audio\song.mp3
echo   2. Edit lyrics.txt dengan lirik Anda
echo   3. Jalankan: python make_timing.py --audio audio\song.mp3 --lyrics lyrics.txt --out lyrics.json
echo   4. Jalankan: python kinetic_lyrics.py
echo.
pause
