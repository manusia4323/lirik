#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"

if [[ ! -x venv/bin/python ]]; then
  echo "[!] Virtual environment belum ada. Jalankan ./setup.sh dulu."
  exit 1
fi
exec venv/bin/python kinetic_lyrics.py "$@"
