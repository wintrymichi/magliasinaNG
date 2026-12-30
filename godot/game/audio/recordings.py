#!/usr/bin/env python3
"""Tools that turn a recording into the game's sound files. The lists of what is cut where are in make_sounds.py.

An engine is never recorded at one steady speed for long, so a loop at a fixed rpm is put together like this:
track() follows the engine cycle (two turns of the crank) through the recording, grains() cuts pieces of a few cycles in
which the engine was near the wanted rpm and stretches each to exactly that rpm, even() gives them one tone colour,
and loop() lays them down in random order, each shifted so that its waves fall on those of the piece before. The
loop is some seconds long and never repeats a short pattern, which is what sounds artificial.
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
CYCLES = 6                  # engine cycles in a grain


def load(rec, name, a=0.0, b=None, fs=FS):
    """Seconds a...b of the only recording that has `name` in its file name, mono."""
    f = glob.glob(os.path.join(rec, f"*{glob.escape(name)}*"))
    if len(f) != 1:
        raise SystemExit(f"{name}: {len(f)} recordings in {rec}")
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(a)] + (["-t", str(b - a)] if b else []) +
                       ["-i", f[0], "-ac", "1", "-ar", str(fs), "-f", "f32le", "-"], capture_output=True, check=True)
    return np.frombuffer(r.stdout, "<f4").astype(float)


# ---------------------------------------------------------------- engines
def track(x, cyl, lo, hi, fs=4000, hop=0.02, win=0.14):
    """The engine speed: for every speed the sum of the spectrum at its firing frequency, its multiples and the half
    orders between; then the best path through time (Viterbi). Returns times, rpm and how clear it is (over 2.5: good)."""
    n, h, nf = int(fs * win), int(fs * hop), 8192
    at = np.arange(0, len(x) - n, h)
    s = np.array([np.abs(np.fft.rfft(x[i:i + n] * np.hanning(n), nf)) for i in at])
    s = np.log1p(s / (np.median(s, axis=1, keepdims=True) + 1e-9))
    k = 121
    c = np.cumsum(np.pad(s, ((0, 0), (k // 2, k // 2)), "edge"), 1)
    s = s - np.concatenate([c[:, k - 1:k], c[:, k:] - c[:, :-k]], 1) / k
    rpm = np.exp(np.arange(np.log(lo), np.log(hi), 0.008))
    clear = np.zeros((len(s), len(rpm)))
    for j, r in enumerate(rpm):
        for m in range(1, cyl * 8 + 1):
            f = r / 120 * m
            if f > fs / 2 - 50 or m % cyl and (m > cyl * 4 or f < 30):
                continue
            clear[:, j] += s[:, int(round(f / fs * nf))] * ((m / cyl) ** -0.5 if m % cyl == 0 else 0.35 / 3)
    best, back, step = clear[0].copy(), [], 12
    for i in range(1, len(clear)):
        c = np.full((2 * step + 1, len(rpm)), -1e9)
        for d in range(-step, step + 1):
            a = np.roll(best, d)
            a[:max(d, 0)] = -1e9
            if d < 0:
                a[d:] = -1e9
            c[d + step] = a - 0.047 * d * d
        b = c.argmax(0)
        back.append(b - step)
        best = c.max(0) + clear[i]
    j = int(best.argmax())
    path = [j]
    for b in back[::-1]:
        j -= b[j]
        path.append(j)
    path = np.array(path[::-1])
    w = np.hanning(9) / np.hanning(9).sum()
    r = np.exp(np.convolve(np.pad(np.log(rpm[path]), 4, "edge"), w, "valid"))
    return (at + n / 2) / fs, r, clear[np.arange(len(path)), path]


def takes(rec, name, cyl, parts, lo=650, hi=7900):
    out = []
    for a, b in parts:
        t, r, s = track(load(rec, name, a, b, 4000), cyl, lo, hi)
        out.append({"x": load(rec, name, a, b), "t": t, "rpm": r, "clear": s, "slope": np.gradient(np.log(r), t)})
    return out


def grains(ts, rpm, foot, width):
    """foot: +1 pulling, -1 slowing down, 0 all. Pieces of CYCLES + 1 cycles, stretched to `rpm`."""
    per = FS * 120 / rpm
    n = int(round(per * (CYCLES + 1)))
    out = []
    for p in ts:
        t, r = p["t"], p["rpm"]
        ok = (np.abs(np.log(r / rpm)) < width) & (p["clear"] > 2.3)
        if foot:
            ok &= p["slope"] * foot > 0.04
        turn = np.concatenate([[0], np.cumsum((r[1:] + r[:-1]) / 240 * np.diff(t))])
        last = -9.0
        for i in np.flatnonzero(ok):
            q = turn[i] + np.arange(n) / per
            if turn[i] - last < 1.0 or q[-1] > turn[-1] or ok[i:np.searchsorted(turn, q[-1]) + 1].mean() < 0.8:
                continue
            last = turn[i]
            g = np.interp(np.interp(q, turn, t) * FS, np.arange(len(p["x"])), p["x"])
            out.append(g / (g.std() + 1e-9))
    return out


def colour(x):
    f = np.arange(len(x) // 2 + 1) * FS / len(x)
    p = np.abs(np.fft.rfft(x)) ** 2 / len(x)
    return np.array([10 * np.log10(p[(f >= a) & (f < b)].mean() + 1e-12) if ((f >= a) & (f < b)).any() else np.nan for a, b in zip(EDGE, EDGE[1:])])


def tint(x, db):
    """Adds `db` (one value for each band of EDGE)."""
    f = np.arange(len(x) // 2 + 1) * FS / len(x)
    return np.fft.irfft(np.fft.rfft(x) * 10 ** (np.interp(np.log(f + 1), np.log(MID), np.nan_to_num(db)) / 20), len(x))


def even(gs, limit=14):
    b = np.array([colour(g) for g in gs])
    want = np.nanmedian(b, 0)
    gs = [tint(g, np.clip(want - c, -limit, limit)) for g, c in zip(gs, b)]
    return [g / g.std() for g in gs]


def loop(gs, rpm, secs=3.6, seed=1):
    """Returns the loop, how well the pieces fit (1: the same waves), and its exact rpm."""
    rng = np.random.default_rng(seed)
    per = FS * 120 / rpm
    hop = int(round(per * CYCLES / 2))
    n = max(4, int(round(secs * FS / hop)))
    w = np.sin(np.pi * (np.arange(2 * hop) + 0.5) / (2 * hop)) ** 2
    order = []
    while len(order) < n:
        p = [int(i) for i in rng.permutation(len(gs))]
        order += p[1:] + p[:1] if order and p[0] == order[-1] else p
    if order[n - 1] == order[0] and n < len(order):
        order[n - 1] = order[n]
    out, before, fits = np.zeros(hop * n), None, []
    for k in range(n):
        g, off = gs[order[k]], 0
        if before is not None:
            m = len(g) + hop
            c = np.fft.irfft(np.fft.rfft(g, m) * np.conj(np.fft.rfft(before, m)), m)[:len(g) - 2 * hop]
            off = int(c.argmax())
            fits.append(c[off] / (np.linalg.norm(before) * np.linalg.norm(g[off:off + hop])))
        g = g[off:off + 2 * hop]
        out[(np.arange(2 * hop) + k * hop) % len(out)] += g * w
        before = g[hop:]
    return out, float(np.mean(fits)), FS * 120 * CYCLES / 2 / hop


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
    p = np.convolve(np.pad(x ** 2, n, "reflect"), np.hanning(n) / np.hanning(n).sum(), "same")[n:-n]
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
