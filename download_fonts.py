#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
download_fonts.py
=================
Mengunduh font yang dipakai video ke folder fonts/.

  Montserrat Bold  -> judul & reff (kapital, tebal)
  Inter Variable   -> verse (tipis, bersih)

Jalankan:
  python download_fonts.py

Butuh internet. Kalau gagal, unduh manual dari Google Fonts (lihat PANDUAN.md).
"""

from __future__ import annotations

import sys
import urllib.request
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
FONT_DIR = BASE_DIR / "fonts"

FONTS = [
    (
        "Montserrat-Bold.ttf",
        "https://raw.githubusercontent.com/JulietaUla/Montserrat/master/fonts/ttf/Montserrat-Bold.ttf",
        "Montserrat Bold",
    ),
    (
        "Inter-Variable.ttf",
        "https://raw.githubusercontent.com/google/fonts/main/ofl/inter/Inter%5Bopsz,wght%5D.ttf",
        "Inter (variable, untuk verse)",
    ),
]


def download(url: str, dest: Path) -> None:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (lyric-video-setup)"})
    with urllib.request.urlopen(req, timeout=60) as response:
        data = response.read()
    if len(data) < 20_000:
        raise ValueError(f"File terlalu kecil ({len(data)} byte), mungkin bukan font.")
    dest.write_bytes(data)


def verify(path: Path) -> None:
    from PIL import ImageFont

    font = ImageFont.truetype(str(path), 32)
    font.getlength("Test 123")


def main() -> int:
    FONT_DIR.mkdir(parents=True, exist_ok=True)
    ok = True
    for filename, url, label in FONTS:
        dest = FONT_DIR / filename
        if dest.exists() and dest.stat().st_size > 20_000:
            print(f"[skip] {filename} sudah ada")
        else:
            print(f"[unduh] {label} -> fonts/{filename}")
            try:
                download(url, dest)
            except Exception as exc:
                ok = False
                print(f"  [!] Gagal: {exc}")
                continue
        try:
            verify(dest)
            print(f"  [ok] {filename} ({dest.stat().st_size // 1024} KB)")
        except Exception as exc:
            ok = False
            print(f"  [!] File tidak bisa dibaca sebagai font: {exc}")

    if ok:
        print("\nSemua font siap. Lanjut: python kinetic_lyrics.py --check")
        return 0
    print("\nAda font yang gagal diunduh.")
    print("Unduh manual dari https://fonts.google.com (Montserrat & Inter),")
    print("ekstrak, lalu simpan sebagai fonts/Montserrat-Bold.ttf dan fonts/Inter-Variable.ttf")
    return 1


if __name__ == "__main__":
    sys.exit(main())
