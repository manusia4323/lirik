# Video Lirik Kinetic Text 9:16 — Python

Generator video lirik vertikal **1080x1920, 30 fps** dengan MoviePy 2.x + Pillow
+ NumPy. Teks muncul per baris, kata menyala satu per satu, latar aurora gelap,
animasi masuk/keluar, progress bar, dan audio lagu.

## Mulai cepat

### WSL / Ubuntu (direkomendasikan)

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-dev ffmpeg
./setup.sh
source venv/bin/activate
```

### Windows

1. Install **Python 3.12.10** (centang *Add python.exe to PATH*) dan **FFmpeg**:
   ```bat
   winget install --id Gyan.FFmpeg -e
   ```
2. Buka CMD di folder ini:
   ```bat
   py -3.12 -m venv venv
   venv\Scripts\activate.bat
   pip install -r requirements.txt
   python download_fonts.py
   ```

3. Letakkan lagu di `audio/song.mp3` (atau `audio\\song.mp3` di CMD).
4. Isi `lyrics.txt` dengan lirik Anda, lalu jalankan timing interaktif di terminal:
   ```bash
   python make_timing.py --audio audio/song.mp3 --lyrics lyrics.txt --out lyrics.json
   ```
   Untuk WSL tanpa audio/perangkat suara, buat timing contoh:
   ```bash
   python make_timing.py --simulate --lyrics lyrics.txt --out lyrics.json
   ```
5. Render:
   ```bash
   python kinetic_lyrics.py --check
   python kinetic_lyrics.py --still 5,20,45
   python kinetic_lyrics.py --preview
   python kinetic_lyrics.py
   ```

Hasil: `output/video_lirik.mp4`.

**Panduan lengkap + troubleshooting: [PANDUAN.md](PANDUAN.md)**

## Catatan

- `lyrics.json` bawaan berisi teks contoh, bukan lirik lagu asli. Lirik lagu
  dilindungi hak cipta; isi sendiri liriknya.
- Butuh Python 3.12 (bukan 3.13/3.14) karena kecocokan wheel Pillow/MoviePy.
- Jika `python` membuka Microsoft Store, pakai `py -3.12` atau matikan
  *App execution aliases* untuk `python.exe`.
