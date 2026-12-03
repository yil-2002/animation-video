"""Motion Engine v2 (blueprint_2d) assets, deterministic and offline:
- 6 procedural Foley sounds (numpy only, no samples, no melody) -> assets/sfx/ and video/public/blueprint/sfx/
- the v2.5D traveler split into body + right arm, so the same character can raise a hand.

uv run --no-project --with numpy --with pillow python scripts/make_blueprint_assets.py
"""
from __future__ import annotations

import shutil
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
SR = 48000
RNG = np.random.default_rng(7)


def t(sec: float) -> np.ndarray:
    return np.arange(int(sec * SR)) / SR


def band(x: np.ndarray, lo: float, hi: float) -> np.ndarray:
    """Soft-edged FFT band-pass; the top rolls off steeply (24 dB/oct and more) so nothing hisses."""
    f = np.fft.rfftfreq(len(x), 1 / SR)
    gain = 1 / (1 + (lo / np.maximum(f, 1)) ** 4) / (1 + (f / hi) ** 8)
    return np.fft.irfft(np.fft.rfft(x) * gain, len(x))


def unit(x: np.ndarray) -> np.ndarray:
    return x / np.abs(x).max()


def noise(sec: float) -> np.ndarray:
    return RNG.standard_normal(int(sec * SR))


def edges(x: np.ndarray, attack: float = 0.01, release: float = 0.08) -> np.ndarray:
    env = np.ones(len(x))
    a, r = int(attack * SR), int(release * SR)
    env[:a] = np.linspace(0, 1, a)
    env[-r:] *= np.linspace(1, 0, r)
    return x * env


def grains(sec: float, rate: float, lo: float, hi: float) -> np.ndarray:
    """Paper texture: many tiny soft touches instead of a continuous hiss."""
    hits = np.zeros(int(sec * SR))
    where = RNG.integers(0, len(hits), int(sec * rate))
    hits[where] = RNG.standard_normal(len(where))
    return unit(band(np.convolve(hits, np.hanning(40), "same"), lo, hi))


# Every foreground sound has a warm body at 600-1400 Hz so a phone speaker can play it; nothing above ~3 kHz.
def draw_line() -> np.ndarray:  # a soft nib gliding over thick paper
    x = t(1.4)
    body = grains(1.4, 900, 600, 1400) + 0.15 * grains(1.4, 700, 280, 700)
    return edges(body * (0.75 + 0.25 * np.sin(2 * np.pi * 3.1 * x)) * np.sin(np.pi * x / 1.4), 0.15, 0.4)


def soft_thud() -> np.ndarray:  # a block settling on wood: low weight + a rounded wooden knock
    x = t(0.45)
    low = np.sin(2 * np.pi * (120 * x - 70 * x**2)) * np.exp(-x * 12)
    knock = (np.sin(2 * np.pi * 690 * x) + 0.5 * np.sin(2 * np.pi * 1130 * x)) * np.exp(-x * 34)
    pad = unit(band(noise(0.45), 600, 1200)) * np.exp(-x * 40)
    return edges(0.8 * low + 0.7 * knock + 0.25 * pad, 0.006, 0.08)


def materialize_chime() -> np.ndarray:  # one warm glow, slow to bloom, inharmonic: not a tune
    x = t(1.8)
    parts = [(392, 0.5, 2.4), (659, 1.0, 2.7), (941, 0.65, 3.2), (1372, 0.3, 4.2)]
    ring = sum(a * np.sin(2 * np.pi * f * x) * np.exp(-x * d) for f, a, d in parts)
    return edges(ring * (1 - np.exp(-x * 14)), 0.05, 0.6)


def pencil_write() -> np.ndarray:  # graphite on paper: short rounded strokes
    x = t(2.0)
    out = np.zeros(len(x))
    at = 0.03
    while at < 1.82:
        dur = RNG.uniform(0.09, 0.2)
        i, n = int(at * SR), int(dur * SR)
        stroke = grains(dur, 2200, 600, RNG.uniform(1100, 1500)) + 0.12 * grains(dur, 1500, 300, 700)
        out[i:i + n] += stroke * np.hanning(n) ** 1.5 * RNG.uniform(0.5, 0.9)
        at += dur + RNG.uniform(0.03, 0.09)
    return edges(out, 0.01, 0.15)


def whoosh_transition() -> np.ndarray:  # a slow breath of air
    x = t(0.8)
    low, mid = unit(band(noise(0.8), 200, 600)), unit(band(noise(0.8), 600, 1400))
    mix = np.sin(np.pi * x / 0.8)
    return edges((0.55 * low + mid * mix) * mix**2.5, 0.12, 0.2)


def ambient_bed() -> np.ndarray:  # quiet night room tone
    x = t(40.0)
    air = unit(band(np.cumsum(noise(40.0)), 60, 360))
    return edges(air * (0.8 + 0.2 * np.sin(2 * np.pi * x / 7.3)), 0.8, 1.4)


# peaks in dBFS: made to sit under a voice that peaks near -4 dBFS
SOUNDS = {"draw_line": (draw_line, -22), "soft_thud": (soft_thud, -20), "materialize_chime": (materialize_chime, -22),
          "pencil_write": (pencil_write, -22), "whoosh_transition": (whoosh_transition, -22),
          "ambient_bed": (ambient_bed, -38)}


def write_wav(path: Path, x: np.ndarray, peak_db: float) -> None:
    x = band(x, 40, 2800)  # one last roll-off: no hiss above 3.5 kHz
    pcm = (unit(x) * 10 ** (peak_db / 20) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def split_traveler(out: Path) -> None:
    """Cut both arms off assets/traveler_silhouette.png along the gaps between arms and coat."""
    img = Image.open(ROOT / "assets" / "traveler_silhouette.png").convert("RGBA")
    right = [(322, 228), (346, 262), (355, 320), (356, 470), (361, 560), (368, 660), (380, 760), (392, 830),
             (449, 830), (449, 228)]
    clear = Image.new("RGBA", img.size, (0, 0, 0, 0))
    body = img
    for name, poly in (("traveler_arm", right), ("traveler_arm_l", [(img.width - x, y) for x, y in right])):
        mask = Image.new("L", img.size, 0)
        ImageDraw.Draw(mask).polygon(poly, fill=255)
        Image.composite(img, clear, mask).save(out / f"{name}.png")
        body = Image.composite(clear, body, mask)
    body.save(out / "traveler_body.png")


def main() -> None:
    src, pub = ROOT / "assets" / "sfx", ROOT / "video" / "public" / "blueprint"
    src.mkdir(parents=True, exist_ok=True)
    (pub / "sfx").mkdir(parents=True, exist_ok=True)
    for name, (make, peak) in SOUNDS.items():
        write_wav(src / f"{name}.wav", make(), peak)
        shutil.copy(src / f"{name}.wav", pub / "sfx" / f"{name}.wav")
    split_traveler(pub)


if __name__ == "__main__":
    main()
