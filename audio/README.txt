LETAKKAN LAGU DI SINI
=====================

Nama file yang dibaca script secara default:

    audio\song.mp3

Langkah:
1. Salin lagu Anda ke folder ini.
2. Ganti nama menjadi song.mp3, ATAU ubah nilai "audio" di lyrics.json.
3. Kalau ingin memotong 2 menit dari bagian tertentu, jalankan dari CMD:

   ffmpeg -ss 00:00:45 -i "lagu_asli.mp3" -t 120 -c:a libmp3lame -q:a 2 audio/song.mp3

Format lain (wav, m4a, aac, ogg) juga bisa, selama FFmpeg terpasang.

Video tetap bisa dirender tanpa audio: script akan memberi peringatan dan
menghasilkan MP4 tanpa suara.
