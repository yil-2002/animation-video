"""One-off: the sound assets of HybridBasharReel (committed under video/public/bashar/sound/, so CI needs no
audio synthesis). Uses the synth helpers of audio.py (mg-styles-15 idea).

    python hybrid_25d/make_sound_assets.py video/public/bashar/sound

- ambient.mp3: 64 s seamless-ish D-minor(add9) pad + soft wind, RMS -26 dBFS (played at volume 1, looped)
- sfx_*.mp3: one-shots normalised to -6 dBFS peak (the reel sets their volume)
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np

import audio as A

SR = A.SR


def write_mp3(x: np.ndarray, path: Path, stereo: bool = True) -> None:
    x = np.clip(x, -1, 1)
    if x.ndim == 1 and stereo:
        x = np.stack([x, x], axis=1)
    with tempfile.TemporaryDirectory() as d:
        wav = Path(d) / "a.wav"
        with wave.open(str(wav), "wb") as w:
            w.setnchannels(2 if x.ndim == 2 else 1)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes((x * 32767).astype(np.int16).tobytes())
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav), "-c:a", "libmp3lame", "-q:a", "3",
                        str(path)], check=True)


def peak(x: np.ndarray, db: float = -6) -> np.ndarray:
    return x / (np.max(np.abs(x)) + 1e-9) * A.db(db)


def ambient(seconds: float = 64.0) -> np.ndarray:
    n = int(SR * seconds)
    old_n, old_dur = A.N, A.DUR
    A.N, A.DUR = n, seconds
    try:
        x = A.bed()  # RMS -26 dBFS with 1.5 s fades
    finally:
        A.N, A.DUR = old_n, old_dur
    return x


def step() -> np.ndarray:
    m = int(0.25 * SR)
    t = np.arange(m) / SR
    s = A.lowpass(A.RNG.standard_normal(m), 400) * A.env(m, 0.004, 0.05)
    s += 0.5 * np.sin(2 * np.pi * 70 * t) * A.env(m, 0.002, 0.06)
    return s


def swell(length: float = 3.0) -> np.ndarray:
    m = int(length * SR)
    t = np.arange(m) / SR
    s = sum(np.sin(2 * np.pi * f * t) * 0.6 ** k for k, f in enumerate([293.66, 440.0, 587.33, 880.0]))
    return s * np.sin(np.pi * t / length) ** 2


def main(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    write_mp3(ambient(), out / "ambient.mp3")
    glock = A.sample("glock")
    one_shots = {
        "sfx_thud": A.thud(),
        "sfx_chime": glock if len(glock) > 1 else A.shimmer(1.5),
        "sfx_shimmer": A.shimmer(4.0),
        "sfx_tick": A.tick(),
        "sfx_whoosh": A.whoosh(),
        "sfx_step": step(),
        "sfx_swell": swell(),
    }
    for name, x in one_shots.items():
        write_mp3(peak(x), out / f"{name}.mp3")
    print(sorted(p.name for p in out.iterdir()))


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "video/public/bashar/sound"))
