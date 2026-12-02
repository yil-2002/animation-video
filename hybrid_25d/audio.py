"""Soundtrack of HybridBasharDemo, synthesised in code (idea from mg-styles-15 lib/audio: a quiet music bed plus
SFX placed on the visual cue times). 48 kHz stereo WAV, exactly 24 s.

- bed: a soft D-minor(add9) pad + filtered wind, RMS -26 dBFS (very quiet, under the captions' voice-over slot)
- SFX: 3 column thuds (+ a glockenspiel ping from the VCSL samples), root-growth shimmer, clock ticks, 2 airy
  whooshes on the scene fades, a night chime.

    python hybrid_25d/audio.py video/public/hybrid/audio.wav
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np

SR, DUR = 48000, 24.0
N = int(SR * DUR)
RNG = np.random.default_rng(7)
SAMPLES = Path.home() / ".claude/skills/mg-styles-15/lib/audio/samples"
# cue times (s) - the same numbers as video/src/hybrid/timing.ts (column landings measured from the spring)
COLUMNS = [1.467, 2.2, 2.933]
FADES = [8.0, 16.0]
SEED_MORPH, ROOTS = 8.5, 9.03
CLOCK = 16.3
NIGHT = 21.8


def db(x: float) -> float:
    return 10 ** (x / 20)


def rms(x: np.ndarray) -> float:
    return float(np.sqrt(np.mean(x ** 2)) + 1e-12)


def lowpass(x: np.ndarray, hz: float) -> np.ndarray:
    a = np.exp(-2 * np.pi * hz / SR)
    y = np.empty_like(x)
    acc = 0.0
    for i, v in enumerate(x):  # one-pole, fine for a 24 s bed
        acc = (1 - a) * v + a * acc
        y[i] = acc
    return y


def env(n: int, a: float, d: float) -> np.ndarray:
    t = np.arange(n) / SR
    return np.minimum(1, t / max(a, 1e-4)) * np.exp(-t / d)


def put(out: np.ndarray, s: np.ndarray, at: float, gain_db: float, pan: float = 0.0) -> None:
    i = int(at * SR)
    s = s[: max(0, len(out) - i)] * db(gain_db)
    out[i:i + len(s), 0] += s * (1 - pan) ** 0.5
    out[i:i + len(s), 1] += s * (1 + pan) ** 0.5


def sample(name: str) -> np.ndarray:
    """First VCSL sample of an instrument as mono float (decoded with ffmpeg), [] when missing."""
    files = sorted((SAMPLES / name).glob("*.flac")) if (SAMPLES / name).exists() else []
    if not files:
        return np.zeros(1)
    with tempfile.TemporaryDirectory() as d:
        wav = Path(d) / "s.wav"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(files[0]), "-ac", "1", "-ar", str(SR), str(wav)],
                       check=True)
        with wave.open(str(wav)) as w:
            x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float64) / 32768
    return x / (np.max(np.abs(x)) + 1e-9)


def bed() -> np.ndarray:
    t = np.arange(N) / SR
    notes = [146.83, 174.61, 220.0, 329.63]  # D3 F3 A3 E4
    pad = np.zeros(N)
    for k, f in enumerate(notes):
        lfo = 1 + 0.004 * np.sin(2 * np.pi * (0.07 + k * 0.03) * t)
        for det in (-0.8, 0.8):
            ph = 2 * np.pi * np.cumsum(f * lfo + det) / SR
            pad += np.sin(ph) + 0.25 * np.sin(2 * ph) + 0.1 * np.sin(3 * ph)
    pad *= 0.6 + 0.4 * np.sin(2 * np.pi * 0.05 * t) ** 2
    wind = lowpass(RNG.standard_normal(N), 500) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.09 * t + 1) ** 2)
    x = pad / rms(pad) + 0.35 * wind / rms(wind)
    fade = np.minimum(1, np.minimum(t / 1.5, (DUR - t) / 1.5))
    x = x * fade
    return x / rms(x) * db(-26)


def thud() -> np.ndarray:
    n = int(0.7 * SR)
    t = np.arange(n) / SR
    f = 45 + 45 * np.exp(-t / 0.06)
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.002, 0.18)
    dust = lowpass(RNG.standard_normal(n), 900) * env(n, 0.001, 0.05)
    s = body + 0.6 * dust / (np.max(np.abs(dust)) + 1e-9)
    return s / np.max(np.abs(s))


def shimmer(length: float) -> np.ndarray:
    n = int(length * SR)
    t = np.arange(n) / SR
    s = np.zeros(n)
    for k, f in enumerate([587.33, 698.46, 880.0, 1174.66, 1318.5]):
        trem = 0.5 + 0.5 * np.sin(2 * np.pi * (3 + k) * t + k)
        s += np.sin(2 * np.pi * f * t) * trem * (0.6 ** k)
    swell = np.sin(np.pi * np.clip(t / length, 0, 1)) ** 2
    s = s * swell
    return s / np.max(np.abs(s))


def tick() -> np.ndarray:
    n = int(0.05 * SR)
    t = np.arange(n) / SR
    s = np.sin(2 * np.pi * 2400 * t) * env(n, 0.0005, 0.006) + 0.5 * RNG.standard_normal(n) * env(n, 0.0003, 0.002)
    return s / np.max(np.abs(s))


def whoosh() -> np.ndarray:
    n = int(1.2 * SR)
    t = np.arange(n) / SR
    x = RNG.standard_normal(n)
    s = lowpass(x, 1400) * np.sin(np.pi * t / 1.2) ** 3  # pass-by peak in the middle
    return s / np.max(np.abs(s))


def main(out_path: Path) -> None:
    out = np.zeros((N, 2))
    b = bed()
    out[:, 0] += b
    out[:, 1] += b
    glock = sample("glock")
    for k, at in enumerate(COLUMNS):
        put(out, thud(), at, -17, pan=(-0.4, 0.0, 0.4)[k])
        put(out, glock, at + 0.06, -27, pan=(-0.3, 0.0, 0.3)[k])
    for at in FADES:
        put(out, whoosh(), at - 0.6, -28)
    put(out, shimmer(1.2), SEED_MORPH, -30)
    put(out, shimmer(4.2), ROOTS, -27)
    t = CLOCK
    while t < 23.6:
        put(out, tick(), t, -29, pan=0.35)
        t += 0.5
    wg = sample("wineglass")
    put(out, wg if len(wg) > 1 else shimmer(2.0), NIGHT, -28)
    peak = np.max(np.abs(out))
    if peak > db(-1):
        out *= db(-1) / peak
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(out, -1, 1) * 32767).astype(np.int16).tobytes())
    print(out_path, f"bed RMS {20 * np.log10(rms(b)):.1f} dBFS, mix peak {20 * np.log10(np.max(np.abs(out))):.1f} dBFS")


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "video/public/hybrid/audio.wav"))
