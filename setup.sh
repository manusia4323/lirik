#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"

PYTHON="${PYTHON:-python3}"
VENV="${VENV:-venv}"

if ! command -v "$PYTHON" >/dev/null 2>&1; then
  echo "[!] Python 3 tidak ditemukan. Ubuntu/WSL: sudo apt install python3 python3-venv python3-dev"
  exit 1
fi
if ! command -v ffmpeg >/dev/null 2>&1; then
  echo "[!] FFmpeg tidak ditemukan. Ubuntu/WSL: sudo apt install ffmpeg"
  exit 1
fi

if [[ ! -x "$VENV/bin/python" ]]; then
  echo "[1/4] Membuat virtual environment..."
  "$PYTHON" -m venv "$VENV"
else
  echo "[1/4] Virtual environment sudah ada."
fi

PY="$VENV/bin/python"
echo "[2/4] Memperbarui pip..."
"$PY" -m pip install --upgrade pip

echo "[3/4] Menginstall dependensi..."
"$PY" -m pip install -r requirements.txt

echo "[4/4] Memverifikasi font..."
"$PY" download_fonts.py

echo
echo "============================================================"
echo "  CEK LINGKUNGAN"
echo "============================================================"
"$PY" kinetic_lyrics.py --check

echo
echo "Selesai. Aktifkan dengan: source $VENV/bin/activate"
echo "Lagu: audio/song.mp3 | Timing simulasi: $PY make_timing.py --simulate"
