#!/usr/bin/env python3
"""Tools that turn a recording into the game's sound files. The lists of what is cut where are in make_sounds.py.
"""
import glob
import os
import subprocess
import tempfile
import wave
import zlib

import numpy as np

FS = 44100
PRE = 0.1                   # seconds of the loop's end that are put before its start: the codec is settled at the jump (Sound.PRE)
EDGE = np.geomspace(35, 14000, 20)
MID = np.sqrt(EDGE[1:] * EDGE[:-1])


def load(rec, name, a=0.0, b=None, fs=FS):
    """Seconds a...b of the only recording that has `name` in its file name, mono."""
    f = glob.glob(os.path.join(rec, f"*{glob.escape(name)}*"))
    if len(f) != 1:
        raise SystemExit(f"{name}: {len(f)} recordings in {rec}")
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(a)] + (["-t", str(b - a)] if b else []) +
                       ["-i", f[0], "-ac", "1", "-ar", str(fs), "-f", "f32le", "-"], capture_output=True, check=True)
    return np.frombuffer(r.stdout, "<f4").astype(float)


def colour(x):
    f = np.arange(len(x) // 2 + 1) * FS / len(x)
    p = np.abs(np.fft.rfft(x)) ** 2 / len(x)
    return np.array([10 * np.log10(p[(f >= a) & (f < b)].mean() + 1e-12) if ((f >= a) & (f < b)).any() else np.nan for a, b in zip(EDGE, EDGE[1:])])


def tint(x, db):
    """Adds `db` (one value for each band of EDGE)."""
    f = np.arange(len(x) // 2 + 1) * FS / len(x)
    return np.fft.irfft(np.fft.rfft(x) * 10 ** (np.interp(np.log(f + 1), np.log(MID), np.nan_to_num(db)) / 20), len(x))


# ---------------------------------------------------------------- beds and single sounds
def high(x, f0):
    """Takes away what is below f0 (rumble of the microphone)."""
    f = np.arange(len(x) // 2 + 1) * FS / len(x)
    return np.fft.irfft(np.fft.rfft(x) / np.sqrt(1 + (f0 / np.maximum(f, 1e-3)) ** 6), len(x))


def bed(x, mix=0.8):
    """A loop of a noise without a beat: the end is faded into what came before the start."""
    n = int(mix * FS)
    t = (np.arange(n) + 0.5) / n * np.pi / 2
    out = x[n:].copy()
    out[-n:] = out[-n:] * np.cos(t) + x[:n] * np.sin(t)
    return out


def steady(x, win=0.6, most=2.5):
    """Evens out slow changes of the level, for beds."""
    n = int(win * FS)
    y = np.pad(x ** 2, n, "reflect")
    m = 1 << int(np.ceil(np.log2(len(y) + n)))      # by the spectrum: np.convolve takes minutes for a few seconds of sound
    p = np.fft.irfft(np.fft.rfft(y, m) * np.fft.rfft(np.hanning(n) / np.hanning(n).sum(), m), m)
    p = np.maximum(p[(n - 1) // 2:][:len(y)], 0)[n:-n]
    e = np.sqrt(p) + 1e-9
    return x * np.clip(np.median(e) / e, 1 / most, most)


def fade(x, a, b):
    x = x.copy()
    n, m = max(int(a * FS), 1), max(int(b * FS), 1)
    x[:n] *= np.linspace(0, 1, n)
    x[-m:] *= np.linspace(1, 0, m) ** 2
    return x


def heard(x):
    """Level as the ear weighs it (A curve)."""
    f = np.arange(len(x) // 2 + 1) * FS / len(x) + 1e-6
    a = 12194 ** 2 * f ** 4 / ((f ** 2 + 20.6 ** 2) * np.sqrt((f ** 2 + 107.7 ** 2) * (f ** 2 + 737.9 ** 2)) * (f ** 2 + 12194 ** 2)) * 1.2589
    return np.sqrt((np.abs(np.fft.rfft(x) * a) ** 2).sum() * 2) / len(x)


def save(out, group, name, x, looped=False, q=5):
    if looped:
        x = np.concatenate([x[-int(PRE * FS):], x])
    if np.abs(x).max() > 0.97:                      # never clipped: the few highest peaks are rounded
        x = np.where(np.abs(x) > 0.7, np.sign(x) * (0.7 + 0.27 * np.tanh((np.abs(x) - 0.7) / 0.27)), x)
    os.makedirs(os.path.join(out, group), exist_ok=True)
    with tempfile.TemporaryDirectory() as d:
        w = os.path.join(d, "x.wav")
        with wave.open(w, "wb") as fh:
            fh.setparams((1, 2, FS, 0, "NONE", ""))
            fh.writeframes((x * 32767).astype("<i2").tobytes())
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", w, "-c:a", "libvorbis", "-q:a", str(q), "-map_metadata", "-1", "-fflags", "+bitexact",
                        "-flags:a", "+bitexact", "-serial_offset", str(zlib.crc32(name.encode()) % 100000), os.path.join(out, group, name + ".ogg")], check=True)


def onsets(x, n, apart=0.35, sharp=False, lead=0.004):
    """Samples where the `n` strongest single sounds begin, in the order of time. `sharp`: at the blow itself, whatever is heard
    before it (a pop over a running engine)."""
    h = int(0.004 * FS)
    e = np.sqrt((high(x, 60)[:len(x) // h * h].reshape(-1, h) ** 2).mean(1))
    out, left = [], e.copy()
    k = int(apart * FS / h)
    while len(out) < n and left.max() > 0.04 * e.max():
        p = int(left.argmax())
        a = p
        while not sharp and a > 0 and p - a < 12 and e[a - 1] > 0.12 * e[p]:
            a -= 1
        out.append(max(0, int(a * h - lead * FS)))
        left[max(0, p - k):p + k] = 0
    return sorted(out)


def one(x, secs, floor=0.01):
    """One sound from its start: cut where it has died away, `secs` at the most."""
    x = x[:int(secs * FS)]
    h = int(0.01 * FS)
    e = np.sqrt((x[:len(x) // h * h].reshape(-1, h) ** 2).mean(1))
    loud = np.flatnonzero(e > floor * e.max())
    x = x[:min(len(x), (loud[-1] + 2) * h)]
    return fade(x, 0.002, min(0.3 * len(x) / FS, 0.25))


def chain(parts, mix=0.12):
    """Pieces of the same kind of noise faded into each other, then into a loop."""
    n = int(mix * FS)
    t = (np.arange(n) + 0.5) / n * np.pi / 2
    out = parts[0] / parts[0].std()
    for p in parts[1:]:
        p = p / p.std()
        out = np.concatenate([out[:-n], out[-n:] * np.cos(t) + p[:n] * np.sin(t), p[n:]])
    return bed(out, mix)


def speed(x, k):
    """Played k times as fast (and as high)."""
    return np.interp(np.arange(0, len(x) - 1, k), np.arange(len(x)), x)
