"""Generate an original, royalty-free music bed for Daily Shrug Reels.

A deadpan lounge loop: soft electric-piano chords (Am7 - Dm7 - G7 - Cmaj7),
walking bass, brushed hats and a soft kick at 96 bpm. Fully synthesised here,
so there is nothing to license.
"""

from pathlib import Path

import numpy as np
from scipy.io import wavfile

SR = 44100
BPM = 96
BEAT = 60 / BPM

CHORDS = [  # MIDI notes
    [57, 60, 64, 67],  # Am7
    [50, 57, 60, 65],  # Dm7
    [55, 59, 62, 65],  # G7
    [48, 55, 59, 64],  # Cmaj7
]
BASS = [  # one bar each, 4 beats
    [45, 45, 52, 47],
    [38, 38, 45, 41],
    [43, 43, 50, 47],
    [36, 36, 43, 40],
]


def hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def env(n, attack=0.005, decay=1.2):
    t = np.arange(n) / SR
    a = np.minimum(1, t / attack)
    return a * np.exp(-t / decay)


def epiano(m, dur, vel=0.12):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = hz(m)
    tone = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * 2 * f * t) * np.exp(
        -t / 0.3
    )
    tone += 0.08 * np.sin(2 * np.pi * 3.01 * f * t) * np.exp(-t / 0.15)
    trem = 1 + 0.12 * np.sin(2 * np.pi * 5 * t)
    return vel * tone * trem * env(n, decay=0.9)


def bass(m, dur, vel=0.22):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = hz(m)
    tone = np.sin(2 * np.pi * f * t) + 0.25 * np.sin(2 * np.pi * 2 * f * t)
    return vel * tone * env(n, attack=0.01, decay=0.5)


def hat(dur=0.06, vel=0.025, rng=np.random.default_rng(7)):
    n = int(dur * SR)
    x = rng.standard_normal(n)
    x = np.diff(x, prepend=0)  # crude high-pass
    return vel * x * env(n, attack=0.001, decay=0.02)


def kick(vel=0.35):
    n = int(0.25 * SR)
    t = np.arange(n) / SR
    f = 110 * np.exp(-t / 0.05) + 45
    return (
        vel * np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, attack=0.002, decay=0.12)
    )


def add(buf, sig, start):
    i = int(start * SR)
    j = min(len(buf), i + len(sig))
    if i < len(buf):
        buf[i:j] += sig[: j - i]


def write(path: Path, seconds: float = 35.0) -> Path:
    n = int(seconds * SR) + SR
    left, right = np.zeros(n), np.zeros(n)
    bar = 4 * BEAT
    bars = int(np.ceil(seconds / bar)) + 1
    for b in range(bars):
        t0 = b * bar
        ch, bs = CHORDS[b % 4], BASS[b % 4]
        for hit in (0, 1.5):  # stab on 1 and the "and" of 2
            for k, m in enumerate(ch):
                s = epiano(m, 1.8, vel=0.10 if hit else 0.12)
                pan = 0.35 + 0.1 * k
                add(left, s * (1 - pan), t0 + hit * BEAT)
                add(right, s * pan, t0 + hit * BEAT)
        for beat, m in enumerate(bs):
            s = bass(m, BEAT * 0.95)
            add(left, s, t0 + beat * BEAT)
            add(right, s, t0 + beat * BEAT)
        for beat in (0, 2):
            k = kick()
            add(left, k, t0 + beat * BEAT)
            add(right, k, t0 + beat * BEAT)
        for e8 in range(8):
            h = hat(vel=0.03 if e8 % 2 else 0.018)
            add(left, h * 0.6, t0 + e8 * BEAT / 2)
            add(right, h, t0 + e8 * BEAT / 2)
    st = np.stack([left, right], axis=1)[: int(seconds * SR)]
    st = st / np.max(np.abs(st)) * 0.8
    wavfile.write(str(path), SR, (st * 32767).astype(np.int16))
    return path


if __name__ == "__main__":
    import sys

    write(Path(sys.argv[1] if len(sys.argv) > 1 else "bed.wav"))
