#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
make_timing.py
==============
Alat bantu mengetuk waktu lirik (tap timing) di Windows dan Linux/WSL.

Cara pakai:
  1. Tulis lirik di lyrics.txt (satu baris = satu cue, tanda # chorus / # verse
     mengatur gaya untuk baris-baris berikutnya).
  2. Jalankan:
       python make_timing.py --audio audio\\song.mp3 --lyrics lyrics.txt --out lyrics.json
  3. Setelah hitungan 3-2-1, lagu diputar. Tekan SPASI tepat saat setiap baris
     lirik mulai dinyanyikan. Tekan BACKSPACE untuk membatalkan ketukan terakhir.
     Tekan ENTER kalau sudah selesai, ESC untuk batal.
  4. File lyrics.json siap dipakai oleh kinetic_lyrics.py.

Tanpa audio (untuk uji coba):
  python make_timing.py --simulate --lyrics lyrics.txt --out cache/lyrics_test.json
"""

from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import time
import wave
from pathlib import Path

if os.name != "nt":
    import termios
    import tty

BASE_DIR = Path(__file__).resolve().parent
CACHE_DIR = BASE_DIR / "cache"
STYLES = {"verse", "chorus", "bridge"}


# ---------------------------------------------------------------------------
# Membaca naskah lirik
# ---------------------------------------------------------------------------


def parse_lyrics(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        raise SystemExit(f"File lirik tidak ditemukan: {path}")
    items: list[dict[str, str]] = []
    style = "verse"
    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("#"):
            tag = line.lstrip("#").strip().lower()
            if tag in STYLES:
                style = tag
            continue
        if line.startswith("//"):
            continue
        items.append({"text": line, "style": style})
    if not items:
        raise SystemExit("lyrics.txt kosong. Isi satu baris lirik per cue.")
    return items


# ---------------------------------------------------------------------------
# Audio
# ---------------------------------------------------------------------------


def find_ffmpeg() -> str:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        pass
    for candidate in (
        r"C:\ffmpeg\bin\ffmpeg.exe",
        r"C:\Program Files\ffmpeg\bin\ffmpeg.exe",
    ):
        if Path(candidate).exists():
            return candidate
    raise SystemExit(
        "FFmpeg tidak ditemukan.\n"
        "WSL/Ubuntu: sudo apt install ffmpeg\n"
        "Windows: winget install --id Gyan.FFmpeg -e\n"
        "lalu tutup dan buka lagi terminal."
    )


def to_wav(src: Path) -> Path:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    if src.suffix.lower() == ".wav":
        return src
    dst = CACHE_DIR / (src.stem + "_timing.wav")
    if dst.exists() and dst.stat().st_mtime >= src.stat().st_mtime:
        return dst
    ffmpeg = find_ffmpeg()
    print("Menyiapkan audio (sekali saja, perlu beberapa detik)...")
    cmd = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(src), "-vn", "-ac", "2", "-ar", "44100", str(dst)]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0 or not dst.exists():
        raise SystemExit(f"Gagal mengonversi audio:\n{result.stderr[-800:]}")
    return dst


def wav_duration(path: Path) -> float:
    with wave.open(str(path), "rb") as wf:
        return wf.getnframes() / float(wf.getframerate())


# ---------------------------------------------------------------------------
# Tap timing
# ---------------------------------------------------------------------------


def beep(freq: int = 880, ms: int = 90) -> None:
    if os.name == "nt":
        try:
            import winsound
            winsound.Beep(freq, ms)
            return
        except Exception:
            pass
    # Terminal bell is harmless when WSL has no audio device.
    print("\\a", end="", flush=True)


def _play_audio(wav_path: Path) -> subprocess.Popen | None:
    if os.name == "nt":
        import winsound
        winsound.PlaySound(str(wav_path), winsound.SND_FILENAME | winsound.SND_ASYNC)
        return None
    for player in ("ffplay", "paplay", "aplay"):
        exe = shutil.which(player)
        if not exe:
            continue
        if player == "ffplay":
            cmd = [exe, "-nodisp", "-autoexit", "-loglevel", "quiet", str(wav_path)]
        else:
            cmd = [exe, str(wav_path)]
        return subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print("  [!] Pemutar audio tidak ditemukan; timing tetap berjalan tanpa suara.")
    return None


def tap_timing(items: list[dict[str, str]], wav_path: Path, duration: float) -> list[float]:
    print()
    print("=" * 64)
    print("  MODE TAP TIMING")
    print("=" * 64)
    print("  SPASI    = tandai awal baris berikutnya")
    print("  BACKSPACE= batalkan ketukan terakhir")
    print("  ENTER    = selesai lebih awal")
    print("  ESC      = batal tanpa menyimpan")
    print()
    print(f"  Jumlah baris: {len(items)}")
    print("  Bersiaplah. Hitungan 3-2-1...")
    for n in (3, 2, 1):
        print(f"    {n}...", flush=True)
        beep(660, 110)
        time.sleep(0.75)

    player = _play_audio(wav_path)
    started = time.perf_counter()
    marks: list[float] = []
    index = 0
    aborted = False
    old_settings = None
    if os.name != "nt":
        old_settings = termios.tcgetattr(sys.stdin.fileno())
        tty.setcbreak(sys.stdin.fileno())

    print("  GO! Tekan SPASI di awal setiap baris.\\n", flush=True)
    try:
        while index < len(items):
            elapsed = time.perf_counter() - started
            if elapsed > duration + 3.0:
                print("\\n  [i] Audio selesai; sisa baris tidak sempat ditandai.")
                break
            if os.name == "nt":
                import msvcrt
                if not msvcrt.kbhit():
                    time.sleep(0.008)
                    continue
                ch = msvcrt.getwch()
            else:
                import select
                ready, _, _ = select.select([sys.stdin], [], [], 0.008)
                if not ready:
                    continue
                ch = sys.stdin.read(1)
            if ch in ("\\xe0", "\\x00"):
                if os.name == "nt":
                    msvcrt.getwch()
                continue
            if ch == " ":
                marks.append(elapsed)
                index += 1
                print(f"  {index:3d}/{len(items)}  [{elapsed:7.2f}s]  {items[index-1]['text']}", flush=True)
                beep(1040, 45)
            elif ch in ("\\b", "\\x7f"):
                if index > 0:
                    index -= 1
                    removed = marks.pop()
                    print(f"  [undo] hapus ketukan {removed:.2f}s -> {items[index]['text']}", flush=True)
                    beep(440, 70)
            elif ch in ("\\r", "\\n"):
                print("\\n  [i] Dihentikan lebih awal oleh pengguna.")
                break
            elif ch == "\\x1b":
                aborted = True
                break
    except (KeyboardInterrupt, EOFError):
        aborted = True
    finally:
        if old_settings is not None:
            termios.tcsetattr(sys.stdin.fileno(), termios.TCSADRAIN, old_settings)
        if os.name == "nt":
            try:
                import winsound
                winsound.PlaySound(None, winsound.SND_PURGE)
            except Exception:
                pass
        elif player is not None:
            player.terminate()

    if aborted:
        raise SystemExit("Dibatalkan. File tidak ditulis.")

    if not marks:
        raise SystemExit("Belum ada baris yang ditandai. Tidak ada file yang ditulis.")
    marks = [m for m in marks if m <= duration + 1e-6]
    if len(marks) < len(items):
        print(f"\\n  [i] {len(items) - len(marks)} baris terakhir tidak ditandai dan dilewati.")
    return marks


# ---------------------------------------------------------------------------
# Menyusun JSON
# ---------------------------------------------------------------------------


def build_json(
    items: list[dict[str, str]],
    marks: list[float],
    duration: float,
    title: str,
    artist: str,
    audio: str = "audio/song.mp3",
) -> dict:
    lines = []
    for i, mark in enumerate(marks):
        start = max(0.0, float(mark))
        if i + 1 < len(marks):
            end = max(start + 0.45, marks[i + 1] - 0.12)
        else:
            end = min(duration, start + 5.8)
        end = min(end, duration)
        lines.append(
            {
                "start": round(start, 2),
                "end": round(max(start + 0.3, end), 2),
                "style": items[i]["style"],
                "text": items[i]["text"],
            }
        )
    return {
        "title": title,
        "artist": artist,
        "duration": round(float(duration), 2),
        "fps": 30,
        "audio": audio,
        "intro": 3.2,
        "outro": "Terima kasih sudah menonton",
        "lines": lines,
    }


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        backup = path.with_suffix(path.suffix + ".bak")
        shutil.copy2(path, backup)
        print(f"  [i] File lama dicadangkan ke {backup.name}")
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Ketuk waktu lirik mengikuti lagu (Windows/Linux/WSL).")
    parser.add_argument("--audio", default="audio/song.mp3", help="file lagu (mp3/wav/m4a)")
    parser.add_argument("--lyrics", default="lyrics.txt", help="naskah lirik per baris")
    parser.add_argument("--out", default="lyrics.json", help="file JSON hasil")
    parser.add_argument("--title", default="Say You Won't Let Go")
    parser.add_argument("--artist", default="James Arthur")
    parser.add_argument("--simulate", action="store_true", help="uji coba tanpa audio: bagi rata 4 detik/baris")
    parser.add_argument("--duration", type=float, default=120.0, help="durasi untuk mode --simulate")
    args = parser.parse_args(argv)

    if os.name != "nt" and not args.simulate and not sys.stdin.isatty():
        raise SystemExit("Mode tap timing Linux membutuhkan terminal interaktif (TTY), atau gunakan --simulate.")

    lyrics_path = Path(args.lyrics)
    if not lyrics_path.is_absolute():
        lyrics_path = BASE_DIR / lyrics_path
    items = parse_lyrics(lyrics_path)

    out_path = Path(args.out)
    if not out_path.is_absolute():
        out_path = BASE_DIR / out_path

    print(f"  Lirik : {lyrics_path} ({len(items)} baris)")
    print(f"  Output: {out_path}")

    if args.simulate:
        duration = float(args.duration)
        marks = [4.0 + i * 4.0 for i in range(len(items))]
        marks = [m for m in marks if m < duration]
        data = build_json(items, marks, duration, args.title, args.artist, args.audio.replace("\\", "/"))
        write_json(out_path, data)
        print(f"[ok] Mode simulasi: {len(data['lines'])} baris ditulis ke {out_path}")
        return 0

    audio_path = Path(args.audio)
    if not audio_path.is_absolute():
        audio_path = BASE_DIR / audio_path
    if not audio_path.exists():
        raise SystemExit(
            f"Audio tidak ditemukan: {audio_path}\n"
            "Letakkan lagu di audio/song.mp3 atau pakai --audio path\\lagu.mp3"
        )

    wav_path = to_wav(audio_path)
    full_duration = wav_duration(wav_path)
    duration = min(full_duration, float(args.duration))
    print(f"  Audio : {audio_path.name} ({full_duration:.1f} detik)")
    if full_duration > duration + 0.5:
        print(f"  [i] Timing dibatasi {duration:.0f} detik. Untuk lagu penuh, pakai --duration {full_duration:.0f}.")
        print("      Potong lagu ke 2 menit (lihat PANDUAN.md) agar hasilnya pas.")

    marks = tap_timing(items, wav_path, duration)
    try:
        audio_label = audio_path.resolve().relative_to(BASE_DIR).as_posix()
    except ValueError:
        audio_label = str(audio_path)
    data = build_json(items, marks, duration, args.title, args.artist, audio_label)
    write_json(out_path, data)

    print()
    print("=" * 64)
    print(f"  SELESAI: {len(data['lines'])} baris tersimpan di {out_path}")
    print("=" * 64)
    print("  Langkah berikutnya:")
    print(f"    python kinetic_lyrics.py --lyrics {out_path.name} --check")
    print(f"    python kinetic_lyrics.py --lyrics {out_path.name}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\nDibatalkan.")
        sys.exit(130)
