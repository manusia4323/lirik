#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
kinetic_lyrics.py
=================
Pembuat video lirik "kinetic text" vertikal 9:16 (default 1080x1920, 30 fps)
yang sepenuhnya dirender dengan Python: MoviePy 2.x + Pillow + NumPy.

Fitur:
  * Latar belakang gradasi gelap dengan "aurora" yang bergerak + partikel debu.
  * Satu baris lirik tampil di tengah, kata menyala satu per satu (karaoke).
  * Gaya otomatis: verse (Inter Light), chorus (Montserrat Bold, kapital),
    bridge (aksen pink).
  * Animasi masuk/keluar, pop kata aktif, garis bawah, highlight, progress bar.
  * Judul pembuka dan teks penutup.
  * Audio opsional (mp3/wav/m4a). Tanpa audio pun tetap bisa render.

Dipakai lewat terminal, contoh:
  python kinetic_lyrics.py --check
  python kinetic_lyrics.py --still 6,20,45
  python kinetic_lyrics.py --preview
  python kinetic_lyrics.py

Lihat PANDUAN.md untuk langkah lengkap dari nol.
"""

from __future__ import annotations

import argparse
import bisect
import json
import math
import os
import random
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

# ---------------------------------------------------------------------------
# Konstanta & utilitas
# ---------------------------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent
FONT_DIR = BASE_DIR / "fonts"
CACHE_DIR = BASE_DIR / "cache"
OUTPUT_DIR = BASE_DIR / "output"

WIDTH, HEIGHT = 1080, 1920
FPS = 30
DURATION = 120.0

WHITE = (242, 246, 255)
COOL = (172, 182, 212)

STYLE_DEFAULTS: dict[str, dict[str, Any]] = {
    "verse": {
        "family": "verse",
        "size": 66,
        "weight": 340,
        "uppercase": False,
        "accent": "#8FB2FF",
        "tracking": 2.0,
        "max_rows": 3,
    },
    "chorus": {
        "family": "chorus",
        "size": 82,
        "weight": 800,
        "uppercase": True,
        "accent": "#FFD166",
        "tracking": 3.0,
        "max_rows": 3,
    },
    "bridge": {
        "family": "verse",
        "size": 72,
        "weight": 500,
        "uppercase": False,
        "accent": "#FFA7C4",
        "tracking": 2.0,
        "max_rows": 3,
    },
}

PALETTES = {
    "verse": [
        ((38, 66, 150), 0.55, 0.0, 0.42),
        ((18, 105, 105), 0.35, 2.1, 0.50),
        ((70, 50, 130), 0.30, 4.2, 0.60),
    ],
    "chorus": [
        ((160, 55, 115), 0.55, 1.0, 0.45),
        ((215, 130, 40), 0.42, 3.2, 0.50),
        ((90, 45, 140), 0.30, 5.1, 0.60),
    ],
    "bridge": [
        ((92, 58, 165), 0.50, 0.7, 0.45),
        ((175, 75, 105), 0.40, 2.6, 0.50),
        ((40, 80, 140), 0.30, 4.9, 0.60),
    ],
}


def hex_rgb(value: str) -> tuple[int, int, int]:
    v = value.strip().lstrip("#")
    if len(v) == 3:
        v = "".join(ch * 2 for ch in v)
    if len(v) != 6:
        raise ValueError(f"Warna tidak valid: {value!r} (pakai format #RRGGBB)")
    return tuple(int(v[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return lo if x < lo else hi if x > hi else x


def smooth(x: float) -> float:
    x = clamp(x)
    return x * x * (3.0 - 2.0 * x)


def ease_out(x: float) -> float:
    x = clamp(x)
    return 1.0 - (1.0 - x) ** 3


def fmt_time(seconds: float) -> str:
    seconds = max(0.0, seconds)
    return f"{int(seconds // 60)}:{int(seconds % 60):02d}"


def resolve_path(value: str | os.PathLike[str]) -> Path:
    p = Path(value)
    if p.is_absolute():
        return p
    # Prioritaskan path relatif terhadap folder proyek (lokasi script),
    # supaya perintah tetap jalan walau terminal berada di folder lain.
    candidate = BASE_DIR / p
    if candidate.exists() or not Path.cwd().joinpath(p).exists():
        return candidate
    return Path.cwd() / p


# ---------------------------------------------------------------------------
# Font
# ---------------------------------------------------------------------------


class FontBook:
    """Mencari font di folder fonts/, lalu jatuh ke font bawaan Windows."""

    CANDIDATES = {
        "verse": [
            "fonts/Inter-Light.ttf",
            "fonts/Inter_18pt-Light.ttf",
            "fonts/Inter-Variable.ttf",
            "C:/Windows/Fonts/segoeuil.ttf",
            "C:/Windows/Fonts/segoeui.ttf",
            "C:/Windows/Fonts/calibril.ttf",
        ],
        "chorus": [
            "fonts/Montserrat-Bold.ttf",
            "fonts/Montserrat-ExtraBold.ttf",
            "fonts/Montserrat-Variable.ttf",
            "C:/Windows/Fonts/segoeuib.ttf",
            "C:/Windows/Fonts/arialbd.ttf",
            "C:/Windows/Fonts/calibrib.ttf",
        ],
    }

    def __init__(self) -> None:
        self.paths: dict[str, Path] = {}
        self.is_fallback: dict[str, bool] = {}
        self._cache: dict[tuple[str, int, int], ImageFont.FreeTypeFont] = {}
        for family, candidates in self.CANDIDATES.items():
            found = None
            fallback = True
            for i, cand in enumerate(candidates):
                p = Path(cand)
                if not p.is_absolute():
                    p = BASE_DIR / p
                if p.exists():
                    found = p
                    fallback = i >= 3  # 3 kandidat pertama = font pilihan
                    break
            if found is None:
                raise FileNotFoundError(
                    "Tidak ada font yang bisa dipakai. Letakkan Montserrat-Bold.ttf "
                    "dan Inter-Light.ttf di folder fonts/."
                )
            self.paths[family] = found
            self.is_fallback[family] = fallback

    def font(self, family: str, size: int, weight: int = 400) -> ImageFont.FreeTypeFont:
        size = max(12, int(round(size)))
        key = (family, size, int(weight))
        cached = self._cache.get(key)
        if cached is not None:
            return cached

        path = self.paths[family]
        font = ImageFont.truetype(str(path), size)
        try:
            axes = font.get_variation_axes()
            values = []
            for axis in axes:
                name = axis.get("name", b"")
                if isinstance(name, bytes):
                    name = name.decode("utf-8", "ignore")
                low = name.lower()
                if "weight" in low:
                    values.append(int(weight))
                elif "optical" in low or "opsz" in low:
                    lo, hi = int(axis["minimum"]), int(axis["maximum"])
                    values.append(max(lo, min(hi, int(size * 0.45))))
                else:
                    values.append(int(axis["default"]))
            if values:
                font.set_variation_by_axes(values)
        except Exception:
            # Font statis (Montserrat-Bold.ttf) tidak punya variation axes.
            pass
        self._cache[key] = font
        return font

    def describe(self) -> str:
        lines = []
        for family, path in self.paths.items():
            note = "  (fallback Windows)" if self.is_fallback[family] else ""
            lines.append(f"  {family:6s}: {path.name}{note}")
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# Model data
# ---------------------------------------------------------------------------


@dataclass
class StyleSpec:
    key: str
    family: str
    size: int
    weight: int
    uppercase: bool
    accent: tuple[int, int, int]
    tracking: float
    max_rows: int

    @property
    def accent_hex(self) -> str:
        return "#%02X%02X%02X" % self.accent


@dataclass
class WordGlyph:
    text: str
    x: float
    y: float
    adv: float
    row: int
    start: float
    end: float
    glow: Optional[Image.Image] = None
    glow_pad: int = 0

    @property
    def mid(self) -> float:
        return self.x + self.adv / 2.0


@dataclass
class LineCue:
    index: int
    start: float
    end: float
    text: str
    style: StyleSpec
    font: ImageFont.FreeTypeFont
    font_size: int
    ascent: int
    descent: int
    words: list[WordGlyph]
    block_w: float
    block_h: float
    row_count: int
    line_h: float

    def active_index(self, t: float) -> int:
        starts = [w.start for w in self.words]
        idx = bisect.bisect_right(starts, t + 1e-6) - 1
        return max(0, min(idx, len(self.words) - 1))


# ---------------------------------------------------------------------------
# Latar belakang
# ---------------------------------------------------------------------------


class Background:
    """Gradasi + aurora. Dihitung di resolusi setengah, lalu di-upscale 2x."""

    def __init__(self, width: int, height: int) -> None:
        self.w = width
        self.h = height
        self.sw = max(2, width // 2)
        self.sh = max(2, height // 2)
        sw, sh = self.sw, self.sh

        yy, xx = np.mgrid[0:sh, 0:sw].astype(np.float32)
        ramp = (yy / max(1, sh - 1))[..., None]
        top = np.array([5, 7, 17], dtype=np.float32)
        bottom = np.array([1, 2, 6], dtype=np.float32)
        base = top * (1.0 - ramp) + bottom * ramp

        # Cahaya lembut di belakang area teks.
        cx, cy = sw * 0.5, sh * 0.46
        dist = np.sqrt(((xx - cx) / (sw * 0.75)) ** 2 + ((yy - cy) / (sh * 0.62)) ** 2)
        base += (np.clip(1.0 - dist, 0.0, 1.0) ** 2)[..., None] * np.array([9, 11, 22], dtype=np.float32)

        # Vignette.
        vdist = np.sqrt(((xx - cx) / (sw * 0.60)) ** 2 + ((yy - cy) / (sh * 0.55)) ** 2)
        self.vignette = np.clip(1.10 - 0.55 * vdist**2, 0.0, 1.0)[..., None].astype(np.float32)
        self.base = base.astype(np.float32)

        # Grid kecil untuk aurora (upscale -> halus & cepat).
        self.gw, self.gh = max(2, sw // 7), max(2, sh // 7)
        gy, gx = np.mgrid[0 : self.gh, 0 : self.gw].astype(np.float32)
        self.gx = gx / max(1, self.gw - 1)
        self.gy = gy / max(1, self.gh - 1)

    def render(self, t: float, style: str, pulse: float) -> Image.Image:
        haze = np.zeros((self.gh, self.gw, 3), dtype=np.float32)
        for color, strength, phase, sigma in PALETTES.get(style, PALETTES["verse"]):
            cx = 0.5 + 0.24 * math.sin(t * 0.13 + phase)
            cy = 0.48 + 0.22 * math.cos(t * 0.11 + phase * 1.7 + 0.6)
            g = np.exp(
                -(((self.gx - cx) ** 2 + (self.gy - cy) ** 2) / (2.0 * sigma * sigma))
            )
            haze += np.array(color, dtype=np.float32) * (g * strength)[..., None]

        small = Image.fromarray(np.clip(haze, 0, 255).astype(np.uint8), "RGB")
        small = small.resize((self.sw, self.sh), Image.BILINEAR)
        haze_full = np.asarray(small, dtype=np.float32)

        glow = 0.26 + 0.16 * pulse
        out = self.base + haze_full * glow
        out *= self.vignette
        arr = np.clip(out, 0, 255).astype(np.uint8)
        return Image.fromarray(arr, "RGB").resize((self.w, self.h), Image.BILINEAR)


# ---------------------------------------------------------------------------
# Renderer
# ---------------------------------------------------------------------------


@dataclass
class Particle:
    x: float
    y: float
    r: float
    speed: float
    sway: float
    phase: float
    alpha: int


class Renderer:
    def __init__(
        self,
        data: dict[str, Any],
        width: int,
        height: int,
        fps: int,
        duration: float,
        shift: float = 0.0,
    ) -> None:
        self.data = data
        self.W = width
        self.H = height
        self.fps = fps
        self.duration = duration
        self.scale = width / float(WIDTH)
        self.glow_pad = max(12, int(round(44 * self.scale)))
        self.fonts = FontBook()
        self._glow_cache: dict[tuple[str, int, int, str], Image.Image] = {}
        self.styles = self._build_styles(data.get("styles") or {})
        self.lines = self._build_lines(data.get("lines") or [], shift)
        self.bg = Background(width, height)
        self.particles = self._build_particles()

        self.title = str(data.get("title", "")).strip()
        self.artist = str(data.get("artist", "")).strip()
        self.intro_end = float(data.get("intro", 3.2))
        self.outro = str(data.get("outro", "Terima kasih sudah menonton")).strip()
        self.intro_rows: list[str] = []
        self.intro_font = self.fonts.font("chorus", 88, 800)
        self._prepare_intro()

        self.word_starts: list[float] = sorted(w.start for line in self.lines for w in line.words)
        self.style_of_time = self._style_lookup()

    # -- persiapan ---------------------------------------------------------

    def _build_styles(self, overrides: dict[str, Any]) -> dict[str, StyleSpec]:
        styles: dict[str, StyleSpec] = {}
        for key, defaults in STYLE_DEFAULTS.items():
            cfg = dict(defaults)
            cfg.update(overrides.get(key) or {})
            styles[key] = StyleSpec(
                key=key,
                family=str(cfg["family"]),
                size=max(12, int(round(float(cfg["size"]) * self.scale))),
                weight=int(cfg["weight"]),
                uppercase=bool(cfg["uppercase"]),
                accent=hex_rgb(str(cfg["accent"])),
                tracking=float(cfg["tracking"]) * self.scale,
                max_rows=int(cfg["max_rows"]),
            )
        return styles

    def _wrap(self, tokens: list[str], font: ImageFont.FreeTypeFont, max_w: float, gap: float) -> list[list[str]]:
        rows: list[list[str]] = []
        cur: list[str] = []
        cur_w = 0.0
        for token in tokens:
            w = float(font.getlength(token))
            add = w if not cur else gap + w
            if cur and cur_w + add > max_w:
                rows.append(cur)
                cur = [token]
                cur_w = w
            else:
                cur.append(token)
                cur_w += add
        if cur:
            rows.append(cur)
        return rows

    def _balanced_wrap(
        self,
        tokens: list[str],
        font: ImageFont.FreeTypeFont,
        max_w: float,
        gap: float,
        max_rows: int,
    ) -> list[list[str]]:
        """Bagi baris serapi mungkin: jumlah baris paling sedikit, lebar seimbang."""
        n = len(tokens)
        if n == 0:
            return []
        widths = [[0.0] * (n + 1) for _ in range(n)]
        for i in range(n):
            for j in range(i + 1, n + 1):
                widths[i][j] = self._row_width(tokens[i:j], font, gap)

        inf = float("inf")
        for k in range(1, max_rows + 1):
            dp = [[inf] * (n + 1) for _ in range(k + 1)]
            prev = [[-1] * (n + 1) for _ in range(k + 1)]
            dp[0][0] = 0.0
            for r in range(1, k + 1):
                for end in range(1, n + 1):
                    for start in range(end):
                        w = widths[start][end]
                        if w > max_w or dp[r - 1][start] == inf:
                            continue
                        cost = dp[r - 1][start] + w * w
                        if cost < dp[r][end]:
                            dp[r][end] = cost
                            prev[r][end] = start
            if dp[k][n] < inf:
                rows: list[list[str]] = []
                end = n
                for r in range(k, 0, -1):
                    start = prev[r][end]
                    rows.append(tokens[start:end])
                    end = start
                return list(reversed(rows))
        return self._wrap(tokens, font, max_w, gap)

    def _glow(self, font: ImageFont.FreeTypeFont, text: str, family: str, size: int, weight: int) -> Image.Image:
        pad = self.glow_pad
        key = (family, size, weight, text)
        cached = self._glow_cache.get(key)
        if cached is not None:
            return cached
        w = int(math.ceil(font.getlength(text))) + pad * 2
        h = sum(font.getmetrics()) + pad * 2
        mask = Image.new("L", (w, h), 0)
        ImageDraw.Draw(mask).text((pad, pad), text, font=font, fill=255, anchor="la")
        mask = mask.filter(ImageFilter.GaussianBlur(pad * 0.27))
        mask = mask.point(lambda v: int(v * 0.42))
        self._glow_cache[key] = mask
        return mask

    @staticmethod
    def _row_width(row: list[str], font: ImageFont.FreeTypeFont, gap: float) -> float:
        return sum(float(font.getlength(tok)) for tok in row) + gap * max(0, len(row) - 1)

    def _build_lines(self, raw_lines: list[dict[str, Any]], shift: float) -> list[LineCue]:
        cleaned: list[dict[str, Any]] = []
        for raw in raw_lines:
            if not isinstance(raw, dict):
                continue
            text = " ".join(str(raw.get("text", "")).split())
            if not text:
                continue
            try:
                start = float(raw.get("start", 0.0)) + shift
                end = float(raw.get("end", start + 5.0)) + shift
            except (TypeError, ValueError):
                raise ValueError(f"Start/end bukan angka pada baris: {text!r}")
            cleaned.append(
                {
                    "text": text,
                    "start": max(0.0, start),
                    "end": max(0.0, end),
                    "style": str(raw.get("style", "verse")).lower(),
                    "accent": raw.get("accent"),
                    "word_times": raw.get("word_times"),
                }
            )

        if not cleaned:
            raise ValueError("Tidak ada lirik di lyrics.json. Isi daftar 'lines'.")

        cleaned.sort(key=lambda x: x["start"])

        lines: list[LineCue] = []
        for i, item in enumerate(cleaned):
            if item["start"] >= self.duration - 0.2:
                continue
            style_key = item["style"] if item["style"] in self.styles else "verse"
            style = self.styles[style_key]
            if item["accent"]:
                style = StyleSpec(
                    key=style.key,
                    family=style.family,
                    size=style.size,
                    weight=style.weight,
                    uppercase=style.uppercase,
                    accent=hex_rgb(str(item["accent"])),
                    tracking=style.tracking,
                    max_rows=style.max_rows,
                )

            display = item["text"].upper() if style.uppercase else item["text"]
            tokens = display.split()
            max_w = self.W * 0.86
            max_rows = max(2, style.max_rows)
            size = style.size
            font = self.fonts.font(style.family, size, style.weight)
            gap = float(font.getlength(" ")) + style.tracking
            rows = self._balanced_wrap(tokens, font, max_w, gap, max_rows)
            widths = [self._row_width(r, font, gap) for r in rows]

            # Kecilkan font sampai muat (maks. 3 baris, tinggi wajar).
            min_size = max(12, int(34 * self.scale))
            while (
                (len(rows) > max_rows or max(widths) > max_w or max(widths) > self.W * 0.9)
                and size > min_size
            ):
                size -= 3
                font = self.fonts.font(style.family, size, style.weight)
                gap = float(font.getlength(" ")) + style.tracking
                rows = self._balanced_wrap(tokens, font, max_w, gap, max_rows)
                widths = [self._row_width(r, font, gap) for r in rows]

            ascent, descent = font.getmetrics()
            line_h = (ascent + descent) * 1.16 + 10
            block_w = max(widths) if widths else 0.0
            block_h = line_h * len(rows)

            # Waktu per kata.
            raw_times = item.get("word_times")
            word_times: list[tuple[float, float]] = []
            n = len(tokens)
            if isinstance(raw_times, list) and len(raw_times) >= n:
                try:
                    word_times = [(item["start"] + float(p[0]), item["start"] + float(p[1])) for p in raw_times[:n]]
                except (TypeError, ValueError, IndexError):
                    word_times = []
            if not word_times:
                word_times = self._distribute_times(tokens, item["start"], item["end"])

            words: list[WordGlyph] = []
            for r, row in enumerate(rows):
                row_w = self._row_width(row, font, gap)
                x = (block_w - row_w) / 2.0
                y = r * line_h + (line_h - (ascent + descent)) / 2.0
                for token in row:
                    adv = float(font.getlength(token))
                    idx = len(words)
                    ws, we = word_times[idx] if idx < len(word_times) else (item["start"], item["end"])
                    glow = self._glow(font, token, style.family, size, style.weight)
                    words.append(
                        WordGlyph(
                            text=token,
                            x=x,
                            y=y,
                            adv=adv,
                            row=r,
                            start=ws,
                            end=we,
                            glow=glow,
                            glow_pad=self.glow_pad,
                        )
                    )
                    x += adv + gap

            end = item["end"]
            if i + 1 < len(cleaned):
                end = min(end, cleaned[i + 1]["start"] - 0.03)
            end = max(end, item["start"] + 0.45)
            end = min(end, self.duration)

            if end <= item["start"]:
                end = item["start"] + 2.0

            lines.append(
                LineCue(
                    index=len(lines),
                    start=item["start"],
                    end=end,
                    text=item["text"],
                    style=style,
                    font=font,
                    font_size=size,
                    ascent=ascent,
                    descent=descent,
                    words=words,
                    block_w=block_w,
                    block_h=block_h,
                    row_count=len(rows),
                    line_h=line_h,
                )
            )
        if not lines:
            raise ValueError(
                "Tidak ada baris lirik yang muat dalam durasi video. "
                "Periksa 'start'/'end' di lyrics.json atau tambah --duration."
            )
        return lines

    @staticmethod
    def _distribute_times(tokens: list[str], start: float, end: float) -> list[tuple[float, float]]:
        """Bagi waktu baris ke kata-kata: kata panjang dapat porsi lebih lama."""
        n = len(tokens)
        if n == 0:
            return []
        span = max(0.35, end - start)
        gap = min(0.085, span * 0.02)
        usable = max(0.2, span - gap * (n - 1))
        weights = [max(2.0, len(tok) ** 0.9) for tok in tokens]
        total = sum(weights)
        out: list[tuple[float, float]] = []
        cursor = start
        for i, weight in enumerate(weights):
            dur = max(0.12, usable * weight / total)
            out.append((cursor, cursor + dur))
            cursor += dur + (gap if i < n - 1 else 0.0)
        return out

    def _build_particles(self) -> list[Particle]:
        rng = random.Random(20240517)
        parts = []
        for _ in range(48):
            parts.append(
                Particle(
                    x=rng.uniform(0.04, 0.96) * self.W,
                    y=rng.uniform(0.05, 0.95) * self.H,
                    r=rng.uniform(1.2, 3.4) * self.scale,
                    speed=rng.uniform(6.0, 20.0) * self.scale,
                    sway=rng.uniform(0.15, 0.45) * self.scale,
                    phase=rng.uniform(0, math.tau),
                    alpha=rng.randint(22, 70),
                )
            )
        return parts

    def _prepare_intro(self) -> None:
        if not self.title:
            return
        max_w = self.W * 0.82
        size = max(12, int(round(84 * self.scale)))
        min_size = max(10, int(round(48 * self.scale)))
        step = max(2, int(round(4 * self.scale)))
        while size > min_size:
            font = self.fonts.font("chorus", size, 800)
            rows = self._balanced_wrap(self.title.upper().split(), font, max_w, 4.0 * self.scale, 3)
            if len(rows) <= 3:
                self.intro_font = font
                self.intro_rows = [" ".join(r) for r in rows]
                break
            size -= step
        if not self.intro_rows:
            self.intro_font = self.fonts.font("chorus", max(12, int(round(64 * self.scale))), 800)
            self.intro_rows = [self.title.upper()]

    def _style_lookup(self) -> list[tuple[float, str]]:
        return [(line.start, line.style.key) for line in self.lines]

    # -- pencarian waktu ---------------------------------------------------

    def line_at(self, t: float) -> Optional[LineCue]:
        starts = [ln.start for ln in self.lines]
        idx = bisect.bisect_right(starts, t) - 1
        if idx < 0:
            return None
        line = self.lines[idx]
        if t < line.end:
            return line
        return None

    def style_at(self, t: float) -> str:
        for start, key in reversed(self.style_of_time):
            if t >= start:
                return key
        return "verse"

    def pulse_at(self, t: float) -> float:
        idx = bisect.bisect_right(self.word_starts, t) - 1
        if idx < 0:
            return 0.0
        dt = t - self.word_starts[idx]
        return math.exp(-dt / 0.42) * 0.9

    # -- gambar ------------------------------------------------------------

    def _particles(self, draw: ImageDraw.ImageDraw, t: float) -> None:
        for p in self.particles:
            y = (p.y - p.speed * t) % (self.H + 120) - 60
            x = p.x + math.sin(t * p.sway + p.phase) * 16
            twinkle = 0.45 + 0.55 * abs(math.sin(t * 1.15 + p.phase))
            alpha = int(p.alpha * twinkle)
            if alpha <= 2:
                continue
            draw.ellipse([x - p.r, y - p.r, x + p.r, y + p.r], fill=(216, 228, 255, alpha))

    def _intro(self, draw: ImageDraw.ImageDraw, t: float, active: Optional[LineCue]) -> None:
        if not self.title or self.intro_end <= 0:
            return
        limit = self.intro_end
        if active is not None:
            limit = min(limit, active.start + 0.1)
        if t >= limit:
            return
        alpha = smooth(t / 0.7) * smooth((limit - t) / 0.55)
        if alpha <= 0.01:
            return

        line_h = (self.intro_font.getmetrics()[0] + self.intro_font.getmetrics()[1]) * 1.06
        total_h = len(self.intro_rows) * line_h
        top = self.H * 0.31 - total_h / 2.0
        if self.artist:
            afont = self.fonts.font("verse", max(10, int(round(28 * self.scale))), 500)
            draw.text(
                (self.W / 2, top - 46 * self.scale),
                self.artist.upper(),
                font=afont,
                fill=(210, 220, 245, int(190 * alpha)),
                anchor="mm",
            )
        for i, row in enumerate(self.intro_rows):
            draw.text(
                (self.W / 2, top + i * line_h),
                row,
                font=self.intro_font,
                fill=(255, 255, 255, int(248 * alpha)),
                anchor="ma",
            )
        bar_w = 120 * self.scale * ease_out(alpha)
        bar_y = top + total_h + 30 * self.scale
        bar_h = max(2, int(round(4 * self.scale)))
        draw.rounded_rectangle(
            [self.W / 2 - bar_w / 2, bar_y, self.W / 2 + bar_w / 2, bar_y + bar_h],
            radius=max(1, bar_h // 2),
            fill=(255, 209, 102, int(220 * alpha)),
        )

    def _word_geometry(
        self, line: LineCue, word: WordGlyph, bx: float, by: float, t: float, index: int
    ) -> tuple[ImageFont.FreeTypeFont, float, float, float, float, float, float]:
        """Kembalikan font, x, y, skala, lebar, ascent, descent untuk satu kata."""
        font = line.font
        scale = 1.0
        if index == line.active_index(t) and t >= word.start:
            dt = max(0.0, t - word.start)
            scale = 1.0 + 0.085 * math.exp(-dt / 0.13)
        if abs(scale - 1.0) > 0.004:
            font = self.fonts.font(line.style.family, int(round(line.font_size * scale)), line.style.weight)
        asc, desc = font.getmetrics()
        adv = float(font.getlength(word.text))
        x = bx + word.x + (word.adv - adv) / 2.0
        y = by + word.y + (line.ascent + line.descent - (asc + desc)) / 2.0
        return font, x, y, scale, adv, asc, desc

    def _draw_line(self, img: Image.Image, draw: ImageDraw.ImageDraw, line: LineCue, t: float) -> None:
        p_in = ease_out(clamp((t - line.start) / 0.48))
        p_out = smooth(clamp((line.end - t) / 0.40))
        alpha = min(p_in, p_out)
        if alpha <= 0.01:
            return

        rise = (1.0 - p_in) * 36.0 - (1.0 - p_out) * 22.0
        bx = (self.W - line.block_w) / 2.0 + math.sin(t * 0.55 + line.index) * 3.0
        by = self.H * 0.50 - line.block_h / 2.0 + rise

        active = line.active_index(t) if t >= line.start else -1
        accent = line.style.accent

        for i, word in enumerate(line.words):
            stagger = ease_out(clamp((t - line.start - i * 0.045) / 0.32))
            if stagger <= 0.01:
                continue
            word_alpha = alpha * stagger
            font, x, y, scale, adv, asc, desc = self._word_geometry(line, word, bx, by, t, i)
            y += (1.0 - stagger) * 18.0

            if i == active:
                dt = max(0.0, t - word.start)
                pop = math.exp(-dt / 0.30)
                # glow lembut di belakang kata aktif
                if word.glow is not None and word_alpha > 0.2:
                    gx = int(round(bx + word.x - word.glow_pad))
                    gy = int(round(by + word.y + (1.0 - stagger) * 18.0 - word.glow_pad))
                    img.paste(accent, (gx, gy), word.glow)
                    if pop > 0.55:
                        img.paste(accent, (gx, gy), word.glow)
                # kata aktif
                draw.text(
                    (x, y),
                    word.text,
                    font=font,
                    fill=accent + (int(255 * word_alpha),),
                    anchor="la",
                )
                # garis bawah progresif
                fill_ratio = clamp(dt / 0.24)
                uy = y + asc + 8 * self.scale
                uw = max(2, int(round(5 * self.scale)))
                draw.rounded_rectangle(
                    [x, uy, x + adv * fill_ratio, uy + uw],
                    radius=max(1, uw // 2),
                    fill=accent + (int(220 * word_alpha),),
                )
            else:
                if t < word.start:
                    color, base_alpha = COOL, 0.68
                else:
                    color, base_alpha = WHITE, 1.0
                draw.text(
                    (x, y),
                    word.text,
                    font=font,
                    fill=color + (int(255 * base_alpha * word_alpha),),
                    anchor="la",
                )

    def _progress(self, draw: ImageDraw.ImageDraw, t: float, line: Optional[LineCue]) -> None:
        accent = line.style.accent if line else hex_rgb(STYLE_DEFAULTS["verse"]["accent"])
        x0, x1 = self.W * 0.09, self.W * 0.91
        y = self.H - 58 * self.scale
        bar_h = max(2, int(round(6 * self.scale)))
        draw.rounded_rectangle([x0, y, x1, y + bar_h], radius=bar_h // 2, fill=(255, 255, 255, 26))
        p = clamp(t / max(0.001, self.duration))
        if p > 0:
            draw.rounded_rectangle([x0, y, x0 + (x1 - x0) * p, y + bar_h], radius=bar_h // 2, fill=accent + (225,))
            cx = x0 + (x1 - x0) * p
            dot = max(2, int(round(5 * self.scale)))
            draw.ellipse([cx - dot, y - 2 * self.scale, cx + dot, y + bar_h + 2 * self.scale], fill=(255, 255, 255, 235))

    def _outro(self, draw: ImageDraw.ImageDraw, t: float) -> None:
        if not self.outro or not self.lines:
            return
        last_end = max(line.end for line in self.lines)
        if t < last_end + 0.4:
            return
        alpha = smooth((t - last_end - 0.4) / 0.8) * smooth((self.duration - t) / 0.6)
        if alpha <= 0.01:
            return
        font = self.fonts.font("verse", max(10, int(round(34 * self.scale))), 500)
        draw.text(
            (self.W / 2, self.H * 0.76),
            self.outro,
            font=font,
            fill=(214, 222, 244, int(200 * alpha)),
            anchor="mm",
        )

    def make_frame(self, t: float) -> np.ndarray:
        t = min(max(0.0, float(t)), self.duration - 1e-3)
        line = self.line_at(t)
        style = line.style.key if line else self.style_at(t)
        pulse = self.pulse_at(t)
        img = self.bg.render(t, style, pulse)
        draw = ImageDraw.Draw(img, "RGBA")

        self._particles(draw, t)
        self._intro(draw, t, line)
        if line is not None:
            self._draw_line(img, draw, line, t)
        self._outro(draw, t)
        self._progress(draw, t, line)
        return np.asarray(img)

    # -- info --------------------------------------------------------------

    def summary(self) -> str:
        styles = ", ".join(f"{k}={sum(1 for l in self.lines if l.style.key == k)}" for k in ("verse", "chorus", "bridge"))
        return (
            f"  Ukuran    : {self.W}x{self.H} @ {self.fps} fps\n"
            f"  Durasi    : {fmt_time(self.duration)} ({self.duration:.1f} detik)\n"
            f"  Baris     : {len(self.lines)} ({styles})\n"
            f"  Kata      : {sum(len(l.words) for l in self.lines)}\n"
            f"  Font      :\n{self.fonts.describe()}"
        )


# ---------------------------------------------------------------------------
# Cek lingkungan
# ---------------------------------------------------------------------------


def check_environment(lyrics_path: Path, audio_path: Optional[Path], renderer: Optional[Renderer], data: Optional[dict]) -> int:
    ok = True
    print("=" * 66)
    print("  CEK LINGKUNGAN - video lirik kinetic text")
    print("=" * 66)
    print(f"  Python    : {sys.version.split()[0]}  ({sys.executable})")
    if sys.version_info[:2] not in ((3, 10), (3, 11), (3, 12), (3, 13)):
        print("  ! Disarankan Python 3.12.x untuk stabilitas wheel MoviePy/Pillow.")

    try:
        import moviepy

        version = getattr(moviepy, "__version__", "?")
        major = int(str(version).split(".")[0])
        print(f"  MoviePy   : {version}  ({'OK' if major >= 2 else 'TERLALU LAMA, butuh 2.x'})")
        ok = ok and major >= 2
    except Exception as exc:
        print(f"  MoviePy   : TIDAK ADA ({exc})")
        ok = False

    try:
        import PIL

        print(f"  Pillow    : {PIL.__version__}")
    except Exception as exc:
        print(f"  Pillow    : TIDAK ADA ({exc})")
        ok = False

    try:
        print(f"  NumPy     : {np.__version__}")
    except Exception as exc:
        print(f"  NumPy     : TIDAK ADA ({exc})")
        ok = False

    ffmpeg_note = ""
    try:
        import imageio_ffmpeg

        exe = imageio_ffmpeg.get_ffmpeg_exe()
        ffmpeg_note = f"bundel MoviePy: {exe}"
    except Exception:
        exe = shutil.which("ffmpeg")
        ffmpeg_note = f"system PATH: {exe}" if exe else "TIDAK ADA"
    print(f"  FFmpeg    : {ffmpeg_note}")
    if not exe:
        print("  ! FFmpeg tidak ditemukan. WSL/Ubuntu: sudo apt install ffmpeg; Windows: winget install Gyan.FFmpeg")
        ok = False

    print(f"  Lirik     : {lyrics_path}")
    if renderer is not None:
        print(renderer.summary())
    else:
        print("  ! Gagal memuat lyrics.json")
        ok = False

    if audio_path and audio_path.exists():
        try:
            import wave

            if audio_path.suffix.lower() == ".wav":
                with wave.open(str(audio_path), "rb") as wf:
                    dur = wf.getnframes() / wf.getframerate()
                print(f"  Audio     : {audio_path.name} ({dur:.1f} detik)")
            else:
                print(f"  Audio     : {audio_path.name} (akan didekode FFmpeg)")
        except Exception as exc:
            print(f"  Audio     : {audio_path.name} (ada, tapi gagal dibaca: {exc})")
    else:
        print("  Audio     : tidak ditemukan - video akan dirender tanpa suara")
        print(f"              letakkan lagu di: {BASE_DIR / 'audio' / 'song.mp3'}")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    try:
        probe = OUTPUT_DIR / ".write_test"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        print(f"  Output    : {OUTPUT_DIR} (bisa ditulis)")
    except Exception as exc:
        print(f"  Output    : TIDAK BISA DITULIS ({exc})")
        ok = False

    print("-" * 66)
    print("  HASIL: " + ("SIAP RENDER (OK)" if ok else "ADA MASALAH - baca pesan di atas"))
    print("=" * 66)
    return 0 if ok else 1


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def load_json(path: Path) -> dict[str, Any]:
    try:
        with path.open("r", encoding="utf-8-sig") as fh:
            data = json.load(fh)
    except FileNotFoundError:
        raise SystemExit(
            f"File lirik tidak ditemukan: {path}\n"
            "Buat dari contoh: copy lyrics.json.example lyrics.json (atau ikuti PANDUAN.md)."
        )
    except json.JSONDecodeError as exc:
        raise SystemExit(
            f"lyrics.json tidak valid di baris {exc.lineno}, kolom {exc.colno}: {exc.msg}\n"
            "Cek koma, tanda kutip, dan tanda kurung. Bisa divalidasi di jsonlint.com."
        )
    if not isinstance(data, dict):
        raise SystemExit("Isi lyrics.json harus objek JSON { ... }.")
    return data


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Buat video lirik kinetic text vertikal 9:16 dengan Python.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Contoh:\n"
            "  python kinetic_lyrics.py --check\n"
            "  python kinetic_lyrics.py --still 6,20,45\n"
            "  python kinetic_lyrics.py --preview\n"
            "  python kinetic_lyrics.py\n"
        ),
    )
    parser.add_argument("--lyrics", default="lyrics.json", help="file JSON lirik (default: lyrics.json)")
    parser.add_argument("--audio", default=None, help="file audio (default: dari JSON, lalu audio/song.mp3)")
    parser.add_argument("--out", default=None, help="file output .mp4")
    parser.add_argument("--duration", type=float, default=None, help="durasi video dalam detik")
    parser.add_argument("--fps", type=int, default=None, help="frame per detik (default 30)")
    parser.add_argument("--width", type=int, default=WIDTH)
    parser.add_argument("--height", type=int, default=HEIGHT)
    parser.add_argument("--shift", type=float, default=0.0, help="geser semua waktu lirik (detik, + = lebih lambat)")
    parser.add_argument("--crf", type=int, default=None, help="kualitas H.264, makin kecil makin bagus (default 18)")
    parser.add_argument("--preset", default=None, help="preset x264: ultrafast..veryslow (default medium)")
    parser.add_argument("--preview", action="store_true", help="render cepat 540x960, 15 fps, 20 detik")
    parser.add_argument("--still", default=None, help="simpan frame PNG pada detik tertentu, contoh: 6,20,45")
    parser.add_argument("--still-dir", default=None, help="folder untuk frame PNG")
    parser.add_argument("--check", action="store_true", help="cek instalasi tanpa render")
    parser.add_argument("--quiet", action="store_true", help="kurangi log MoviePy")
    parser.add_argument("--debug", action="store_true", help="tampilkan traceback lengkap")
    args = parser.parse_args(argv)

    lyrics_path = resolve_path(args.lyrics)
    data = load_json(lyrics_path)

    audio_value = args.audio or data.get("audio") or "audio/song.mp3"
    audio_path = resolve_path(audio_value)
    if not audio_path.exists():
        audio_path = None

    duration = float(args.duration or data.get("duration") or DURATION)
    fps = int(args.fps or data.get("fps") or FPS)
    width = int(args.width)
    height = int(args.height)

    if args.preview:
        width, height = 540, 960
        fps = min(fps, 15)
        duration = min(duration, 20.0)

    if width % 2 or height % 2:
        width += width % 2
        height += height % 2

    if duration <= 0:
        raise SystemExit("Durasi harus lebih dari 0 detik.")

    # Audio bisa menentukan durasi bila user tidak menyebutkannya.
    if audio_path is not None and args.duration is None and not data.get("duration"):
        try:
            from moviepy import AudioFileClip

            probe = AudioFileClip(str(audio_path))
            duration = min(duration, float(probe.duration))
            probe.close()
        except Exception:
            pass

    renderer = None
    try:
        renderer = Renderer(data, width, height, fps, duration, shift=args.shift)
    except Exception as exc:
        if args.debug:
            raise
        print(f"[!] Gagal menyiapkan renderer: {exc}")
        return 1

    if args.check:
        return check_environment(lyrics_path, audio_path, renderer, data)

    if args.still:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        out_dir = Path(args.still_dir) if args.still_dir else CACHE_DIR
        out_dir.mkdir(parents=True, exist_ok=True)
        times = []
        for chunk in args.still.split(","):
            chunk = chunk.strip()
            if chunk:
                try:
                    times.append(float(chunk))
                except ValueError:
                    print(f"[!] Waktu tidak valid: {chunk!r}")
        for t in times:
            t = min(max(0.0, t), duration - 0.05)
            img = Image.fromarray(renderer.make_frame(t), "RGB")
            suffix = "" if (renderer.W, renderer.H) == (WIDTH, HEIGHT) else f"_{renderer.W}x{renderer.H}"
            path = out_dir / f"still_{t:06.2f}{suffix}.png"
            img.save(path)
            print(f"[ok] frame {t:6.2f}s -> {path}")
        return 0

    # Render video.
    try:
        from moviepy import AudioFileClip, VideoClip
        import moviepy
    except Exception as exc:
        print("[!] MoviePy belum terpasang atau rusak.")
        print(f"    Detail: {exc}")
        print("    Jalankan: pip install -r requirements.txt")
        return 1

    major = int(str(getattr(moviepy, "__version__", "0")).split(".")[0])
    if major < 2:
        print(f"[!] MoviePy {moviepy.__version__} terpasang, tetapi script ini butuh MoviePy 2.x.")
        print('    Jalankan: pip install --upgrade "moviepy>=2.1,<3"')
        return 1

    audio = None
    if audio_path is not None:
        try:
            audio = AudioFileClip(str(audio_path))
            if audio.duration > duration + 0.05:
                audio = audio.subclipped(0, duration)
        except Exception as exc:
            print(f"[!] Gagal membaca audio {audio_path.name}: {exc}")
            print("    Video akan dirender tanpa suara.")
            audio = None

    clip = VideoClip(renderer.make_frame, duration=duration)
    if audio is not None:
        clip = clip.with_audio(audio)

    out_path = Path(args.out) if args.out else (OUTPUT_DIR / ("preview.mp4" if args.preview else "video_lirik.mp4"))
    if not out_path.is_absolute():
        out_path = BASE_DIR / out_path
    out_path.parent.mkdir(parents=True, exist_ok=True)

    crf = int(args.crf if args.crf is not None else (26 if args.preview else 18))
    preset = args.preset or ("veryfast" if args.preview else "medium")

    print("=" * 66)
    print("  RENDER VIDEO LIRIK")
    print("=" * 66)
    print(renderer.summary())
    print(f"  Audio     : {audio_path.name if audio_path else '-'}")
    print(f"  Output    : {out_path}")
    print(f"  Encoder   : libx264, CRF {crf}, preset {preset}")
    print("=" * 66)
    print("  Proses ini bisa beberapa menit. Jangan tutup jendela terminal.")
    print("  Tekan Ctrl+C untuk membatalkan.")
    print()

    started = time.time()
    encode_kwargs: dict[str, Any] = {
        "fps": fps,
        "codec": "libx264",
        "preset": preset,
        "bitrate": None,
        "ffmpeg_params": ["-pix_fmt", "yuv420p", "-movflags", "+faststart", "-crf", str(crf)],
        "logger": None if args.quiet else "bar",
    }
    if audio is not None:
        encode_kwargs["audio_codec"] = "aac"
        encode_kwargs["audio_bitrate"] = "192k"

    try:
        clip.write_videofile(str(out_path), **encode_kwargs)
    except KeyboardInterrupt:
        print("\n[!] Dibatalkan oleh pengguna.")
        return 130
    except Exception as exc:
        print(f"\n[!] Render gagal: {exc}")
        if args.debug:
            raise
        print("\nSaran cepat:")
        print("  1. Pastikan FFmpeg ada: ffmpeg -version")
        print("  2. Coba: python kinetic_lyrics.py --preview")
        print("  3. Coba tanpa audio: python kinetic_lyrics.py --audio none")
        print("  4. Lihat bagian TROUBLESHOOTING di PANDUAN.md")
        return 1
    finally:
        try:
            clip.close()
        except Exception:
            pass
        if audio is not None:
            try:
                audio.close()
            except Exception:
                pass

    elapsed = time.time() - started
    size_mb = out_path.stat().st_size / (1024 * 1024) if out_path.exists() else 0
    print()
    print("=" * 66)
    print(f"  SELESAI dalam {elapsed/60:.1f} menit")
    print(f"  File   : {out_path}")
    print(f"  Ukuran : {size_mb:.1f} MB")
    print("=" * 66)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BrokenPipeError:
        sys.exit(0)


