# Panduan End-to-End: Video Lirik Kinetic Text 9:16 dengan Python

**Target:** video vertikal **1080 x 1920, 30 fps, durasi 2 menit**, teks bergerak
mengikuti lagu, **100% dibuat dengan Python** (MoviePy 2.x + Pillow + NumPy),
tanpa aplikasi editing eksternal.

**Lingkungan yang diasumsikan:** Windows 11 atau WSL Ubuntu. Bagian Windows
memakai CMD/PowerShell; bagian WSL memakai Bash. Proyek sudah menyediakan
`setup.sh` dan `render.sh` untuk Linux/WSL, sementara file `.bat` tetap tersedia
untuk Windows.

---

## 0. Ringkasan cepat (untuk yang sudah punya Python 3.12)

Kalau nanti semua sudah terpasang, inti alurnya hanya lima perintah:

```bat
cd /d C:\video-lirik
venv\Scripts\activate.bat
python kinetic_lyrics.py --check
python kinetic_lyrics.py --still 5,20,45
python kinetic_lyrics.py
```

Hasil akhir: `output\video_lirik.mp4`.

> **Catatan penting soal lirik:** file `lyrics.json` yang disertakan berisi
> **teks contoh (placeholder)**, bukan lirik asli "Say You Won't Let Go".
> Lirik lagu dilindungi hak cipta, jadi isi `lyrics.txt` dengan lirik dari
> salinan lagu Anda sendiri, lalu jalankan alat timing. Mesin video, animasi,
> timing, dan rendering-nya sudah lengkap dan siap dipakai.

---

## 1. Persiapan lingkungan (dari nol)

### 1.0 WSL Ubuntu (jalur cepat)

Jalankan dari terminal WSL:

```bash
cd /root/hack/kinetic-lyric-video
sudo apt update
sudo apt install -y python3 python3-venv python3-dev ffmpeg
./setup.sh
source venv/bin/activate
```

`setup.sh` membuat `venv`, memasang `requirements.txt`, memverifikasi font, dan
menjalankan `kinetic_lyrics.py --check`. Untuk render setelah setup:

```bash
./render.sh --check
./render.sh --still 5,20,45
./render.sh --preview
./render.sh
```

WSL tidak memiliki `winsound`/`msvcrt` Windows. `make_timing.py` sekarang
mendukung input keyboard Linux/WSL dan mencoba `ffplay`, `paplay`, atau `aplay`
untuk memutar audio. Jika WSL tidak punya perangkat suara, gunakan
`--simulate` atau jalankan timing dari terminal Windows.

### 1.1 Cek apakah Python sudah terpasang

Buka **CMD** (tombol Windows → ketik `cmd` → Enter), lalu jalankan:

```bat
python --version
py --version
```

Arti hasilnya:

| Output | Arti |
|---|---|
| `Python 3.12.10` | Sudah terpasang dan PATH benar. |
| `Python was not found; run without arguments to install from the Microsoft Store...` | **Belum terpasang.** Ini "alias" Microsoft Store, bukan Python sungguhan. Lanjut ke 1.2. |
| `'python' is not recognized as an internal or external command` | Belum terpasang, atau PATH belum diatur. |
| `'py' is not recognized...` | Launcher Python belum ada → install ulang dan centang *Install launcher for all users*. |
| `Python 3.14.x` | Ada, **tapi jangan dipakai untuk proyek ini**. Lihat 1.2. |

Cek juga lokasi Python yang benar-benar dipanggil:

```bat
where python
where py
```

Kalau hasil pertama menunjuk ke `...\WindowsApps\python.exe`, itu alias Store —
bukan instalasi Python. Kita akan memasang Python 3.12 yang asli.

---

### 1.2 Install Python 3.12 (versi yang stabil untuk MoviePy)

**Gunakan Python 3.12.10 (64-bit).** Ini versi terakhir seri 3.12 yang punya
installer Windows resmi.

- Halaman rilis: <https://www.python.org/downloads/release/python-31210/>
- Unduh langsung (64-bit): <https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe>

Langkah instalasi:

1. Jalankan `python-3.12.10-amd64.exe`.
2. Di layar pertama, **centang dua kotak ini**:
   - ☑ **Install launcher for all users (recommended)**
   - ☑ **Add python.exe to PATH** ← paling penting, jangan sampai terlewat
3. Klik **Install Now**, tunggu sampai selesai.
4. Kalau muncul peringatan SmartScreen: **More info → Run anyway**.
5. **Tutup CMD dan buka lagi** (PATH baru terbaca di jendela baru).

Verifikasi:

```bat
py -3.12 --version
python --version
pip --version
```

Yang diharapkan:

```
Python 3.12.10
Python 3.12.10
pip 24+ from ... (python 3.12)
```

Kalau `python --version` masih membuka Microsoft Store atau bilang *not found*,
matikan alias Store:

> **Settings → Apps → Advanced app settings → App execution aliases**
> → matikan `python.exe` dan `python3.exe`.

Setelah itu buka CMD baru dan cek lagi. Kalau tetap bermasalah, selalu pakai
`py -3.12` untuk memanggil Python (hasilnya sama).

**Kenapa 3.12, bukan 3.13/3.14?**

- MoviePy 2.2.x mensyaratkan `Pillow < 12.0`. Untuk Python 3.14, Pillow 11.x
  belum menyediakan wheel sehingga `pip` mencoba mengompilasi dari source dan
  sering gagal di Windows bersih.
- Python 3.12 punya wheel lengkap untuk NumPy, Pillow, dan MoviePy → instalasi
  mulus tanpa compiler C++.

---

### 1.3 Install FFmpeg

FFmpeg dipakai untuk mengekspor MP4 (dan mengubah MP3 → WAV saat timing).
Windows 11 punya `winget`, jadi ini cara termudah:

```bat
winget install --id Gyan.FFmpeg -e --accept-source-agreements --accept-package-agreements
```

Tutup CMD, buka lagi, lalu verifikasi:

```bat
ffmpeg -version
```

Output yang diharapkan diawali:

```
ffmpeg version 7.x/8.x ... Copyright (c) 2000-2025 the FFmpeg developers
```

**Kalau `winget` gagal / tidak tersedia**, install manual:

1. Unduh `ffmpeg-release-essentials.zip` dari <https://www.gyan.dev/ffmpeg/builds/>
2. Ekstrak ke `C:\ffmpeg` sehingga ada file `C:\ffmpeg\bin\ffmpeg.exe`.
3. Tambahkan ke PATH (pilih salah satu):

   **GUI (disarankan):** Start → ketik *environment variables* →
   *Edit the system environment variables* → **Environment Variables** →
   di *User variables* pilih `Path` → **Edit** → **New** →
   `C:\ffmpeg\bin` → OK semua.

   **PowerShell (tanpa admin):**

   ```powershell
   [Environment]::SetEnvironmentVariable("Path", [Environment]::GetEnvironmentVariable("Path","User") + ";C:\ffmpeg\bin", "User")
   ```

4. Tutup semua terminal, buka baru, jalankan `ffmpeg -version`.

> MoviePy sebenarnya membawa FFmpeg sendiri lewat paket `imageio-ffmpeg`,
> jadi render MP4 bisa jalan walau `ffmpeg` sistem belum ada. Namun instalasi
> sistem tetap disarankan agar `make_timing.py` dan pengecekan tidak bingung.

---

### 1.4 Buat folder proyek

**Jangan bekerja di folder yang disinkronkan OneDrive** (Desktop/Documents
OneDrive) untuk proyek render. OneDrive sering mengunci file sementara dan
membuat `pip`/FFmpeg gagal dengan *Permission denied*. Gejala paling khas:
render berjalan, tetapi **ukuran file output berhenti bertambah** dan proses
seolah menggantung. Pakai `C:\video-lirik` yang ada di disk lokal.

```bat
mkdir C:\video-lirik
cd /d C:\video-lirik
```

Salin semua file proyek ini ke `C:\video-lirik` (atau ekstrak dari folder yang
Anda terima). Struktur akhirnya:

```
C:\video-lirik\
├─ kinetic_lyrics.py     <- mesin render utama
├─ make_timing.py        <- alat ketuk waktu lirik
├─ download_fonts.py     <- pengunduh font
├─ lyrics.json           <- data lirik + timing (contoh siap render)
├─ lyrics.txt            <- naskah lirik untuk di-tap
├─ requirements.txt
├─ setup.bat             <- instalasi otomatis (opsional)
├─ render.bat            <- render sekali klik (opsional)
├─ PANDUAN.md
├─ fonts\
│  ├─ Montserrat-Bold.ttf
│  └─ Inter-Variable.ttf
├─ audio\
│  └─ song.mp3           <- lagu Anda
├─ output\
│  └─ video_lirik.mp4    <- hasil
└─ cache\
   └─ still_*.png        <- pratinjau frame
```

Kalau file proyek masih di folder lain, salin dengan Explorer. Jangan jalankan
script dari dalam file ZIP.

---

### 1.5 Buat virtual environment

Virtual environment membuat library proyek terisolasi dari sistem.

```bat
cd /d C:\video-lirik
py -3.12 -m venv venv
venv\Scripts\activate.bat
```

Prompt akan berubah menjadi:

```
(venv) C:\video-lirik>
```

**PowerShell** memakai:

```powershell
py -3.12 -m venv venv
.\venv\Scripts\Activate.ps1
```

Kalau muncul error:

```
... Activate.ps1 cannot be loaded because running scripts is disabled on this system.
```

jalankan sekali:

```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```

lalu ulangi aktivasi. (Jangan pakai `Unrestricted`; `RemoteSigned` sudah cukup.)

Untuk keluar dari venv: `deactivate`.

---

### 1.6 Install dependensi

Pastikan prompt masih `(venv)`, lalu:

```bat
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Atau tanpa file requirements:

```bat
pip install "moviepy>=2.1,<3" "Pillow>=10,<12" "numpy>=1.26,<3"
```

Versi yang diharapkan (2025/2026):

| Paket | Versi | Catatan |
|---|---|---|
| MoviePy | **2.2.x** | API baru: `with_duration`, `with_start`, `with_position`, `subclipped`, `with_audio` |
| Pillow | **11.3.x** | Dipaksa `<12` oleh MoviePy 2.2 |
| NumPy | **2.x** | 1.26+ juga jalan |
| imageio-ffmpeg | otomatis | Membawa binary FFmpeg |

Cek:

```bat
pip list | findstr /I "moviepy pillow numpy"
```

> **Penting:** MoviePy 1.x dan 2.x tidak kompatibel. Script ini memakai API 2.x
> dan memanggil `VideoClip` secara posisional agar cocok dengan 2.1 maupun 2.2.
> Kalau Anda menemukan tutorial lama yang memakai `moviepy.editor`,
> `TextClip(...).set_duration(...)`, atau `subclip(...)`, itu API 1.x — jangan
> dicampur.

Verifikasi cepat tanpa render:

```bat
python kinetic_lyrics.py --check
```

Akan tampil status Python, MoviePy, Pillow, NumPy, FFmpeg, font, audio, dan
folder output.

---

### 1.7 Siapkan font

Dua font yang dipakai:

| Keperluan | Font | Nama file di `fonts\` |
|---|---|---|
| Verse (tipis, elegan) | Inter Light / Inter Variable | `Inter-Variable.ttf` atau `Inter-Light.ttf` |
| Chorus/judul (tebal, kapital) | Montserrat Bold | `Montserrat-Bold.ttf` |

**Cara otomatis:**

```bat
python download_fonts.py
```

**Cara manual (Google Fonts):**

1. Buka <https://fonts.google.com/specimen/Montserrat> → **Download family**.
2. Ekstrak ZIP → ambil `static/Montserrat-Bold.ttf`.
3. Buka <https://fonts.google.com/specimen/Inter> → **Download family**.
4. Ekstrak → ambil `Inter-Variable.ttf` (atau `Inter_18pt-Light.ttf`).
5. Simpan keduanya ke `C:\video-lirik\fonts\` dengan nama **persis** seperti
   tabel di atas.

Script mencari font dengan urutan: `fonts\` → font bawaan Windows
(Segoe UI Light / Arial Bold). Kalau font tidak ditemukan, video tetap jadi,
tetapi `--check` akan menandai **(fallback Windows)**. Untuk hasil terbaik,
pakai font aslinya.

---

## 2. Siapkan lagu

Letakkan lagu di:

```
C:\video-lirik\audio\song.mp3
```

Format yang didukung: `.mp3`, `.wav`, `.m4a`, `.aac`, `.ogg` (apa pun yang bisa
didekode FFmpeg). Kalau nama file berbeda, ubah `"audio"` di `lyrics.json`.

### Memotong lagu menjadi 2 menit

Kalau ingin mulai dari reff/chorus, potong dengan FFmpeg. Contoh mulai menit
00:45 selama 120 detik:

```bat
ffmpeg -ss 00:00:45 -i "lagu_asli.mp3" -t 120 -c:a libmp3lame -q:a 2 audio\song.mp3
```

- `-ss` **sebelum** `-i` = seek cepat.
- `-t 120` = ambil 120 detik.
- Ganti `00:00:45` sesuai titik mulai yang Anda mau.

Dengarkan hasilnya (`audio\song.mp3`) dan pastikan awalnya pas.

> Lagu dan lirik milik pemegang hak cipta. Untuk unggahan publik, pastikan Anda
> punya izin/lisensi yang sesuai. Panduan ini hanya menyediakan alat teknis.

---

## 3. Lirik dan timing

### 3.1 Format `lyrics.txt`

Satu baris = satu cue (satu baris yang muncul di layar). Tanda `# chorus`,
`# verse`, `# bridge` mengatur gaya untuk baris-baris berikutnya.

```text
# verse
Baris pertama lirikmu di sini
Baris kedua yang masih verse

# chorus
BARIS REFF YANG KAPITAL DAN TEBAL
BARIS REFF KEDUA

# verse
Kembali ke verse
```

Aturan:

- Baris kosong diabaikan.
- Baris berawalan `#` dianggap penanda gaya (atau komentar).
- Baris berawalan `//` dianggap komentar.
- Jangan menaruh lebih dari ±12 kata per baris; script akan mengecilkan font
  otomatis, tetapi baris pendek lebih enak dibaca di layar 9:16.

### 3.2 Ketuk waktu dengan `make_timing.py`

Ini bagian paling penting: menyamakan kemunculan kata dengan nyanyian.

```bat
cd /d C:\video-lirik
venv\Scripts\activate.bat
python make_timing.py --audio audio/song.mp3 --lyrics lyrics.txt --out lyrics.json --title "Say You Won't Let Go" --artist "James Arthur"
```

Alurnya:

1. Muncul hitungan **3-2-1**.
2. Lagu mulai diputar.
3. Tekan **SPASI** tepat saat setiap baris mulai dinyanyikan.
4. Salah ketuk? **BACKSPACE** = batalkan ketukan terakhir.
5. Selesai? **ENTER**. Batal total? **ESC**.

`--duration 120` membatasi timing ke 2 menit pertama (default). Kalau lagu Anda
lebih panjang dan ingin dipakai penuh, tambahkan `--duration 220` (sesuai detik).

Tips:

- Lakukan sekali percobaan tanpa menyimpan (ESC) untuk membiasakan tempo.
- Tekan saat **suku kata pertama** baris itu terdengar, bukan saat Anda siap.
- Kalau ketukan rata-rata terlalu lambat 0,2 detik, jangan ulang semua —
  gunakan `--shift -0.2` saat render (lihat 5.2).

Hasilnya `lyrics.json` berisi `start`, `end`, `style`, dan `text` per baris.
File lama otomatis dicadangkan ke `lyrics.json.bak`.

### 3.3 Struktur `lyrics.json`

```json
{
  "title": "Say You Won't Let Go",
  "artist": "James Arthur",
  "duration": 120,
  "fps": 30,
  "audio": "audio/song.mp3",
  "intro": 3.2,
  "outro": "Terima kasih sudah menonton",
  "styles": {
    "verse":  { "size": 66, "accent": "#8FB2FF" },
    "chorus": { "size": 82, "accent": "#FFD166" }
  },
  "lines": [
    { "start": 4.20,  "end": 8.60,  "style": "verse",  "text": "Baris pertama lirikmu" },
    { "start": 8.60,  "end": 13.00, "style": "verse",  "text": "Baris kedua lirikmu" },
    { "start": 13.00, "end": 17.40, "style": "chorus", "text": "BARIS REFF" }
  ]
}
```

Keterangan:

| Kunci | Fungsi |
|---|---|
| `duration` | Panjang video (detik). Default 120. |
| `fps` | Frame per detik. 30 untuk hasil akhir. |
| `audio` | Path lagu relatif terhadap folder proyek. |
| `intro` | Lama kartu judul (detik). `0` = tanpa intro. |
| `outro` | Teks penutup; `""` = tanpa outro. |
| `styles` | Ubah ukuran/warna font per gaya (opsional). |
| `lines[].start/end` | Waktu muncul/hilang (detik, desimal pakai titik). |
| `lines[].style` | `verse`, `chorus`, atau `bridge`. |
| `lines[].accent` | Warna khusus baris itu, mis. `"#FF8FA3"` (opsional). |
| `lines[].word_times` | Presisi per kata (opsional), lihat 3.4. |

**Edit manual:** buka `lyrics.json` dengan Notepad. Jika mengubah waktu,
pastikan urut dan `end` > `start`. Validasi:

```bat
python -c "import json; json.load(open('lyrics.json', encoding='utf-8')); print('JSON valid')"
```

Simpan selalu sebagai **UTF-8** (Notepad: *Save As* → Encoding: UTF-8).

### 3.4 Timing per kata (opsional, untuk hasil paling presisi)

Default: durasi baris dibagi ke kata-kata menurut panjang kata. Kalau ingin
menyinkronkan setiap kata (mis. satu kata dinyanyikan panjang), tambahkan
`word_times` — pasangan `[mulai, selesai]` **relatif terhadap awal baris**,
berurutan sesuai kata:

```json
{
  "start": 13.0,
  "end": 17.4,
  "style": "chorus",
  "text": "SETIAP KATA MENYALA",
  "word_times": [[0.0, 0.9], [0.9, 1.6], [1.6, 2.8]]
}
```

Jumlah entri harus sama dengan jumlah kata. Kalau tidak cocok, script
mengabaikannya dan kembali ke pembagian otomatis.

---

## 4. Render video

### 4.1 Cek dulu (tanpa render)

```bat
python kinetic_lyrics.py --check
```

Pastikan baris terakhir berbunyi **SIAP RENDER (OK)**. Kalau ada tanda `!`,
baca bagian Troubleshooting.

### 4.2 Pratinjau frame (cepat, untuk cek desain)

```bat
python kinetic_lyrics.py --still 1.5,5,20,45,64
```

Menghasilkan PNG 1080x1920 di `cache\still_*.png` (untuk ukuran lain, nama
file diberi akhiran `_540x960`, dst.). Buka dengan Photos. Cara tercepat
memeriksa posisi teks, warna, dan font sebelum render panjang.

### 4.3 Pratinjau video (540x960, 15 fps, 20 detik)

```bat
python kinetic_lyrics.py --preview
```

Hasil: `output\preview.mp4` (±10 detik proses). Cocok untuk melihat animasi
masuk/keluar, highlight kata, dan sinkronisasi kasar.

### 4.4 Render final 1080x1920 30 fps

```bat
python kinetic_lyrics.py
```

Hasil: `output\video_lirik.mp4` (H.264 + AAC, `yuv420p`, `+faststart`, siap
diunggah ke TikTok/Reels/Shorts).

Perkiraan waktu: **5-10 menit** untuk 2 menit video pada laptop modern
(tergantung CPU). Script menampilkan progress bar; jangan tutup terminal.

Kalau ingin nama file lain:

```bat
python kinetic_lyrics.py --out output\say_you_wont_let_go.mp4
```

### 4.5 Render cepat untuk iterasi

```bat
python kinetic_lyrics.py --width 720 --height 1280 --fps 24 --preset veryfast --crf 24
```

Gunakan hanya untuk mengecek timing/animasi; hasil final tetap 1080x1920 30 fps.

---

## 5. Kustomisasi

### 5.1 Mengubah warna dan ukuran

Semua di `lyrics.json`, bagian `styles`:

```json
"styles": {
  "verse":  { "size": 66, "weight": 340, "accent": "#8FB2FF", "tracking": 2.0 },
  "chorus": { "size": 82, "uppercase": true, "accent": "#FFD166", "tracking": 3.0 },
  "bridge": { "size": 72, "accent": "#FFA7C4" }
}
```

- `size`: ukuran font dasar (px). Baris panjang otomatis mengecil.
- `weight`: hanya berpengaruh pada Inter Variable (300 tipis, 400 normal,
  700 tebal). Montserrat Bold statis mengabaikan nilai ini.
- `uppercase`: `true` = semua huruf kapital (khas reff).
- `tracking`: jarak antar-kata tambahan (px).
- `accent`: warna kata aktif, garis bawah, progress bar, dan glow.
- `max_rows`: maksimal baris per cue (default 3).

Warna per baris:

```json
{ "start": 30, "end": 34, "style": "chorus", "accent": "#FF6B9D", "text": "..." }
```

### 5.2 Menggeser semua timing

Kalau lirik muncul terlalu cepat/lambat secara konsisten:

```bat
python kinetic_lyrics.py --shift 0.25
```

- `+0.25` = semua lirik muncul 0,25 detik **lebih lambat**.
- `-0.25` = lebih cepat.

### 5.3 Palet latar belakang

Buka `kinetic_lyrics.py`, cari `PALETTES` (sekitar baris 90). Setiap gaya punya
tiga "blob" warna:

```python
PALETTES = {
    "verse": [
        ((38, 66, 150), 0.55, 0.0, 0.42),   # (R,G,B), kekuatan, fase, ukuran
        ...
    ],
}
```

- Naikkan angka kekuatan (0.55) untuk warna latar lebih terang.
- Ubah `(R,G,B)` untuk nuansa lain (mis. ungu, teal, oranye).
- Jangan mengubah struktur kurungnya.

### 5.4 Kecepatan dan kualitas encode

| Opsi | Efek |
|---|---|
| `--crf 16` | Kualitas lebih tinggi, file lebih besar (default 18). |
| `--crf 23` | File lebih kecil, sedikit artefak. |
| `--preset veryfast` | Render lebih cepat, file lebih besar. |
| `--preset slow` | Lebih kecil/rapi, lebih lambat. |
| `--fps 24` | Lebih cepat, gerakan sedikit kurang halus. |
| `--quiet` | Sembunyikan progress bar. |

---

## 6. Troubleshooting

### 6.1 Python & pip

**`'python' is not recognized...` atau membuka Microsoft Store**

- Python belum terpasang, atau "App execution alias" menangkap perintah.
- Install Python 3.12.10 dengan **Add python.exe to PATH** dicentang.
- Matikan alias: Settings → Apps → Advanced app settings → App execution
  aliases → `python.exe` dan `python3.exe` → Off.
- Alternatif: selalu pakai `py -3.12`.

**`'pip' is not recognized...`**

```bat
python -m pip --version
py -3.12 -m pip --version
```

Selalu bisa dipakai `python -m pip install ...` sebagai pengganti `pip install`.

**`Activate.ps1 cannot be loaded because running scripts is disabled`**

```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```

Atau gunakan CMD: `venv\Scripts\activate.bat`.

**`ModuleNotFoundError: No module named 'moviepy'`**

- Venv belum aktif. Prompt harus `(venv)`.
- Cek: `where python` → harus menunjuk `C:\video-lirik\venv\Scripts\python.exe`.
- Install ulang: `pip install -r requirements.txt`.

**`ERROR: Could not build wheels for pillow` / `numpy`**

- Anda memakai Python 3.14 (atau versi yang terlalu baru). Hapus venv, install Python 3.12.10, buat venv
  baru:

```bat
rmdir /s /q venv
py -3.12 -m venv venv
venv\Scripts\activate.bat
pip install -r requirements.txt
```

**`ImportError: DLL load failed while importing _imaging`**

```bat
pip install --force-reinstall --no-cache-dir pillow
```

Kalau tetap gagal, install **Microsoft Visual C++ Redistributable 2015-2022
(x64)** dari situs Microsoft.

### 6.2 FFmpeg & MoviePy

**`ffmpeg: command not found`**

- Install: `winget install --id Gyan.FFmpeg -e`.
- Tutup **semua** terminal, buka baru, cek `ffmpeg -version`.
- Manual: `C:\ffmpeg\bin` harus ada di PATH.

**`imageio_ffmpeg` / `FFMPEG_BINARY` error saat render**

```bat
pip install --force-reinstall imageio-ffmpeg
python -c "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())"
```

Perintah kedua harus mencetak path file `.exe` yang ada.

**Render gagal: `Invalid argument`, `Error opening output file`**

- Pastikan folder `output\` ada dan tidak sedang dibuka di pemutar video.
- Jangan render ke folder OneDrive yang sedang sinkron.
- Coba `--preview` dulu; kalau preview berhasil, masalahnya di beban/ukuran.

**`AttributeError: 'VideoFileClip' object has no attribute 'subclipped'`**

MoviePy 1.x terpasang. Upgrade:

```bat
pip install --upgrade "moviepy>=2.1,<3"
python -c "import moviepy; print(moviepy.__version__)"
```

**`TypeError: VideoClip.__init__() got an unexpected keyword argument 'frame_function'`**

Anda memakai MoviePy 2.2+ yang mengganti nama parameter. Script ini memanggil
`VideoClip(...)` secara posisional sehingga kompatibel dengan 2.1 dan 2.2.
Jangan mengubahnya menjadi `VideoClip(frame_function=...)`.

**Video tidak ada suara**

- Cek `lyrics.json` → `"audio": "audio/song.mp3"` dan file benar-benar ada.
- Jalankan `python kinetic_lyrics.py --check`; baris Audio harus terisi.
- Coba `--audio audio\song.mp3` eksplisit.
- Kalau audio rusak, script tetap merender video tanpa suara (ada peringatan).

**Video dan audio tidak sinkron**

- Gunakan `--shift` (mis. `--shift -0.15`).
- Ulangi tap timing dengan lebih teliti; ingat SPASI ditekan di **awal** baris.
- Pastikan lagu yang dipakai sama persis dengan yang dipakai saat timing.

### 6.3 Lirik, font, dan teks

**`File lirik tidak ditemukan: ...lyrics.json`**

Salin contoh:

```bat
copy lyrics.json.example lyrics.json
```

atau jalankan `make_timing.py` untuk membuatnya.

**`lyrics.json tidak valid di baris X`**

- Koma berlebih di akhir daftar/objek.
- Tanda kutip tidak berpasangan.
- Desimal memakai koma (harus titik: `4.2`, bukan `4,2`).
- Validasi: <https://jsonlint.com/>.

**Teks tidak muncul / kosong**

- `start` dan `end` dalam detik, `end` > `start`.
- `duration` minimal sebesar `end` terakhir.
- Baris dengan `start` melebihi durasi akan dilewati.

**Font terlihat berbeda (fallback)**

`--check` menampilkan `(fallback Windows)`. Pastikan nama file persis:
`fonts\Montserrat-Bold.ttf`, `fonts\Inter-Variable.ttf` atau
`fonts\Inter-Light.ttf`.

**Huruf aneh / kotak-kotak (□)**

Font tidak punya glif tersebut (mis. emoji). Hapus emoji dari lirik, atau
gunakan font lain. Untuk karakter non-ASCII di JSON, simpan sebagai UTF-8.

**`UnicodeEncodeError: 'charmap' codec can't encode...`**

Script sudah memakai output ASCII. Kalau masih muncul dari lyric beremoji:

```bat
set PYTHONUTF8=1
python kinetic_lyrics.py
```

**Baris terlalu panjang / keluar layar**

Script otomatis mengecilkan font sampai muat (maks. 3 baris). Kalau masih
terasa sesak, pecah baris di `lyrics.txt` menjadi dua cue, atau turunkan
`styles.verse.size`.

### 6.4 Performa & file

**Render sangat lambat / terasa macet**

- Frame pertama memang lambat (menyiapkan font/background). Tunggu 10-20 detik.
- Tutup aplikasi berat (browser banyak tab, game).
- Pakai `--preview` untuk uji cepat, atau `--preset veryfast`.
- 1080p 30 fps 2 menit wajar 5-10 menit.

**File output berhenti membesar dan render seperti menggantung**

- Hampir pasti folder proyek berada di **OneDrive** (Desktop/Documents yang
  tersinkron). Hentikan render (Ctrl+C), pindahkan seluruh folder ke
  `C:\video-lirik`, lalu render ulang.
- Pastikan juga file output tidak sedang dibuka di pemutar video.

**`MemoryError`**

- Tutup aplikasi lain.
- Render `--preview` dulu.
- Turunkan resolusi (`--width 720 --height 1280`).

**`PermissionError: [WinError 32]`**

File output sedang dipakai (dibuka di player) atau dikunci OneDrive. Tutup
player, pindahkan proyek ke `C:\video-lirik` (bukan Desktop OneDrive).

**Hasil MP4 tidak bisa diputar di HP**

Script sudah memakai H.264 + AAC + `yuv420p` + `faststart` yang kompatibel.
Kalau tetap gagal, coba encode ulang:

```bat
ffmpeg -i output\video_lirik.mp4 -c:v libx264 -pix_fmt yuv420p -crf 20 -c:a aac -b:a 192k output\video_fix.mp4
```

**Hasil terlihat gelap / teks kurang kontras**

- Naikkan kekuatan palet di `PALETTES` (0.55 → 0.75).
- Atau ubah `accent` jadi warna yang lebih terang.
- Cek di layar HP, bukan hanya monitor laptop.

---

## 7. Checklist sebelum unggah

- [ ] `python kinetic_lyrics.py --check` → **SIAP RENDER (OK)**
- [ ] `--still` menunjukkan teks tidak terpotong dan warna terbaca
- [ ] `--preview` menunjukkan kata menyala tepat saat dinyanyikan
- [ ] Durasi video sama dengan durasi audio (2:00)
- [ ] Tidak ada baris yang tumpang tindih atau muncul terlalu cepat
- [ ] File akhir: 1080x1920, 30 fps, H.264 + AAC
- [ ] Putar di HP sekali sebelum upload
- [ ] Hak cipta lagu/lirik sudah jelas untuk penggunaan Anda

---

## 8. Perintah lengkap dari nol (ringkas)

```bat
:: 1. Install Python 3.12.10 dari python.org (centang Add to PATH)
:: 2. Install FFmpeg
winget install --id Gyan.FFmpeg -e --accept-source-agreements --accept-package-agreements

:: 3. Proyek
mkdir C:\video-lirik
cd /d C:\video-lirik
:: (salin file proyek ke folder ini)

:: 4. Venv + dependensi
py -3.12 -m venv venv
venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt

:: 5. Font
python download_fonts.py

:: 6. Lagu
:: (letakkan audio\song.mp3; potong bila perlu)
ffmpeg -ss 00:00:45 -i "lagu_asli.mp3" -t 120 -c:a libmp3lame -q:a 2 audio\song.mp3

:: 7. Lirik + timing
:: (edit lyrics.txt dengan lirik Anda)
python make_timing.py --audio audio/song.mp3 --lyrics lyrics.txt --out lyrics.json --title "Say You Won't Let Go" --artist "James Arthur"

:: 8. Render
python kinetic_lyrics.py --check
python kinetic_lyrics.py --still 5,20,45
python kinetic_lyrics.py --preview
python kinetic_lyrics.py
```

Selesai. File akhir ada di `C:\video-lirik\output\video_lirik.mp4`.
