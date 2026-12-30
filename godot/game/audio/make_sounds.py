#!/usr/bin/env python3
"""Makes every sound of the game: no recording, only sums made here (our own work, no licence of others).

    python3 godot/game/audio/make_sounds.py [OUT] [--only engine|car|world|menu] [--wav DIR]

Needs numpy, and ffmpeg with libvorbis. Writes <OUT>/<group>/<name>.ogg (OUT: this folder) and engine/loops.json, the revs of
the engine loops. A loop is periodic by construction: it is made of whole engine cycles or whole waves and filtered in
the frequency domain, where the end runs into the beginning. The Ogg has PRE seconds of the loop's end before its start,
so that the codec is settled at both sides of the jump: the game loops from PRE (Sound.PRE).
"""
import argparse
import json
import os
import subprocess
import tempfile
import wave
import zlib

import numpy as np

FS = 44100
PRE = 0.1
HERE = os.path.dirname(os.path.abspath(__file__))
TAU = 2 * np.pi


def rng(name):
    return np.random.default_rng(zlib.crc32(name.encode()))


# ---------------------------------------------------------------- tools; all of them treat the signal as a circle
def freqs(n):
    return np.fft.rfftfreq(n, 1 / FS)


def shape(x, h):
    """Filters x with h(f), real or complex."""
    f = freqs(len(x))
    return np.fft.irfft(np.fft.rfft(x) * h(f), len(x))


def low(fc, order=2):
    return lambda f: 1 / np.sqrt(1 + (f / fc) ** (2 * order))


def high(fc, order=2):
    return lambda f: 1 / np.sqrt(1 + (fc / np.maximum(f, 1e-3)) ** (2 * order))


def band(fc, width):
    """A bell round fc, `width` in octaves."""
    return lambda f: np.exp(-0.5 * (np.log2(np.maximum(f, 1.0) / fc) / (width / 2)) ** 2)


def noise(r, n, *filters):
    x = r.standard_normal(n)
    return norm(shape(x, lambda f: np.prod([h(f) for h in filters], axis=0) if filters else 1.0))


def slow(r, n, hz):
    """A smooth random curve, about N(0, 1), that changes about hz times a second."""
    return norm(shape(r.standard_normal(n), low(hz, 3)))


def norm(x, rms=1.0):
    s = np.sqrt(np.mean(x ** 2))
    return x * (rms / s) if s > 0 else x


def ring(n, modes, t0=0.0):
    """Struck body: modes [(Hz, seconds to fall by 60 dB, loudness)]."""
    t = np.arange(n) / FS - t0
    on = t >= 0
    out = np.zeros(n)
    for hz, t60, a in modes:
        out += a * np.sin(TAU * hz * t) * np.exp(-6.9 * np.maximum(t, 0) / t60) * on
    return out


def fade(x, a=0.003, b=0.05):
    n = len(x)
    e = np.ones(n)
    i, j = max(int(a * FS), 1), max(int(b * FS), 1)
    e[:i] = np.linspace(0, 1, i)
    e[-j:] *= 0.5 + 0.5 * np.cos(np.linspace(0, np.pi, j))
    return x * e


# ---------------------------------------------------------------- engines
ENGINES = {
    # rpm of the loops; order: the pipes (m) each cylinder's gas goes through before they meet, in firing order;
    # box: where the silencer closes, for a closed and an open throttle; drone: hum of the exhaust (Hz)
    "i4": dict(rpm=[850, 1250, 1750, 2400, 3200, 4200, 5400, 6700], pipes=[0.46, 0.62, 0.50, 0.66], tail=[1.9, 0.9],
               box=(400, 2300), drone=92, rasp=0.35, uneven=0.05, mech=1.0),
    "i6": dict(rpm=[900, 1350, 1950, 2700, 3700, 4900, 6200, 7500], pipes=[0.55, 0.60, 0.52, 0.63, 0.57, 0.50], tail=[1.5, 0.75],
               box=(520, 3800), drone=118, rasp=0.45, uneven=0.03, mech=0.7),
    "i5": dict(rpm=[950, 1400, 2000, 2700, 3600, 4700, 5900, 6950], pipes=[0.42, 0.80, 0.55, 0.88, 0.48], tail=[1.3, 0.6],
               box=(560, 4000), drone=105, rasp=0.7, uneven=0.10, mech=1.1),
}


def pipe(length, back, damp):
    """Gas in a pipe open at its end: part of each pulse comes back, turned over, and again."""
    c = 520.0                                       # m/s in hot gas
    return lambda f: 1 / (1 + back * np.exp(-f / damp) * np.exp(-1j * TAU * f * 2 * length / c))


def engine_loop(name, rpm, on, part):
    e = ENGINES[name]
    r = rng(f"{name}{rpm}{on}{part}")
    cyl = len(e["pipes"])
    cycles = max(int(round(1.9 * rpm / 120)), 12)
    n = int(round(cycles * 120 / rpm * FS))
    real = cycles * 120 * FS / n
    f = freqs(n)
    cycle = 120 / real
    # one firing: the valve opens on the hot gas (fast rise, slower fall), then the piston pushes the rest out
    up = 0.00007 if on else 0.00020
    grain = 1 / (1 + 1j * TAU * f * up) / (1 + 1j * TAU * f * cycle * 0.012)
    spec = np.zeros(len(f), complex)
    puff = np.zeros(n)
    wobble = 0.035 if on else 0.13                  # no two firings are alike, least of all with a closed throttle
    if rpm < 1100:
        wobble += 0.06
    size = 1 + e["uneven"] * r.standard_normal(cyl)
    for c in range(cycles):
        for j in range(cyl):
            t = (c + j / cyl) * cycle + 0.0006 * cycle * r.standard_normal()
            a = size[j] * (1 + wobble * r.standard_normal())
            if part == "exhaust":
                t += e["pipes"][j] / 520.0
            spec += a * np.exp(-1j * TAU * f * t)
            puff[int(t * FS) % n] += a
    # the rush of the gas follows the firings
    rush = np.fft.irfft(np.fft.rfft(puff) * grain / (1 + 1j * TAU * f * cycle / cyl * 0.35), n)
    rush = np.maximum(rush / rush.std(), 0)
    turn = rpm / e["rpm"][-1]
    if part == "exhaust":
        x = np.fft.irfft(spec * grain, n)
        x = norm(x) + norm(rush * noise(r, n, band(900, 3.0))) * (0.16 + 0.25 * turn) * (1.0 if on else 0.6)
        for L, back, damp in [(np.mean(e["pipes"]), 0.55, 2600), (e["tail"][0], 0.62, 1500), (e["tail"][1], 0.45, 2200)]:
            x = shape(x, pipe(L, back, damp))
        x = norm(x)
        # loud sound in a pipe grows steep: rasp
        hard = e["rasp"] * (0.35 + 1.6 * turn) * (1.0 if on else 0.35)
        x = np.tanh(x * (0.5 + hard) + 0.18 * hard) if hard > 0 else x
        close, wide = e["box"]
        fc = (close + (wide - close) * (0.25 + 0.75 * turn)) if on else close * (1 + 0.6 * turn)
        leak = 0.05 * (1 + 2 * e["rasp"]) * (1 if on else 0.5)
        x = shape(x, lambda f: (low(fc, 1.0)(f) + leak * low(6500)(f)) * high(45)(f) * (1 + 1.1 * high(500, 1)(f))
                  * (1 + 0.6 * band(e["drone"], 0.8)(f) + 0.35 * band(e["drone"] * 4.3, 0.7)(f)))
        if not on and turn > 0.35:                  # unburnt fuel bubbles in the pipe
            for k in range(int(5 * e["rasp"] * turn * n / FS * 4)):
                at = r.integers(0, n)
                m = min(int(0.03 * FS), n)
                pop = ring(m, [(r.uniform(90, 260), 0.025, 1.0)]) + 0.5 * r.standard_normal(m) * np.exp(-np.arange(m) / FS / 0.004)
                x[(at + np.arange(m)) % n] += norm(x).std() * x.std() * pop * r.uniform(0.6, 2.2)
            x = shape(x, low(3200))
    else:
        # under the bonnet: the intake, the valves, the belts
        intake = np.fft.irfft(spec * grain, n)
        x = norm(shape(intake, lambda f: (band(230, 1.2)(f) + 0.7 * band(520, 1.0)(f) + 0.25 * band(1300, 1.4)(f)))) * (1.0 if on else 0.35)
        x += norm(rush * noise(r, n, band(1500, 2.2))) * (0.30 if on else 0.10) * (0.4 + turn)
        tick = np.zeros(n)
        for c in range(cycles):
            for j in range(cyl * 4):                # valves closing; the gaps differ a little
                t = (c + j / (cyl * 4) + 0.004 * np.sin(j * 2.4)) * cycle
                tick[int(t * FS + r.normal(0, 3)) % n] += 1 + 0.5 * r.standard_normal() + 0.5 * (j % 4 == 0)
        click = shape(tick, lambda f: band(2700, 0.9)(f) + 0.7 * band(5200, 0.7)(f) + 0.5 * band(1200, 0.6)(f))
        x += norm(click) * e["mech"] * (0.55 - 0.32 * turn)
        t = np.arange(n) / FS
        whine = sum(a * np.sin(TAU * round(o * cycles / 2) * t * FS / n + p) for o, a, p in
                    [(cyl * 7, 1.0, 0.0), (cyl * 14, 0.3, 1.0), (2.4 * 12, 0.5, 2.0)])
        x += norm(whine) * 0.10 * e["mech"] * (0.4 + turn)
        x = shape(norm(x), lambda f: high(60)(f) * low(9000)(f))
    return norm(x, 0.16), real


def engines(out):
    table = {}
    for name, e in ENGINES.items():
        table[name] = []
        for rpm in e["rpm"]:
            row = {}
            for part in ("exhaust", "bay"):
                for on in (True, False):
                    x, real = engine_loop(name, rpm, on, part)
                    file = f"{name}_{rpm}_{part}_{'on' if on else 'off'}"
                    save(out, "engine", file, x, loop=True, q=4)
                    row["rpm"] = round(real, 3)
            table[name].append({"file": f"{name}_{rpm}", **row})
    with open(os.path.join(out, "engine", "loops.json"), "w") as fh:
        json.dump(table, fh, indent=1)


# ---------------------------------------------------------------- the rest of the car
def tyre_roll(kind):
    r = rng("roll" + kind)
    n = int(3.0 * FS)
    if kind == "asphalt":
        # tread hum round 800 Hz and the low boom of the body
        x = noise(r, n, band(780, 1.7)) + 0.9 * noise(r, n, band(150, 1.6)) + 0.22 * noise(r, n, band(3000, 2.0))
        x *= 1 + 0.10 * slow(r, n, 3)
    elif kind == "cobble":
        x = 0.6 * noise(r, n, band(300, 2.5))
        knock = np.zeros(n)
        k = 72                                      # stones a loop, evenly laid but for a little
        for i in range(k):
            knock[int((i + 0.12 * r.standard_normal()) / k * n) % n] += r.uniform(0.5, 1.3)
        x += 2.0 * norm(shape(knock, lambda f: band(130, 1.2)(f) + 0.6 * band(420, 1.0)(f) + 0.15 * band(1500, 1.0)(f)))
    elif kind == "gravel":
        x = 0.8 * noise(r, n, band(240, 2.0))
        grit = np.zeros(n)
        at = r.integers(0, n, 5200)
        np.add.at(grit, at, r.lognormal(0, 0.9, len(at)) * r.choice([-1, 1], len(at)))
        x += 1.3 * norm(shape(grit, lambda f: band(2300, 1.8)(f) + 0.5 * band(800, 1.2)(f)))
    else:                                           # grass, earth, leaves
        x = noise(r, n, band(170, 2.0)) + 0.35 * noise(r, n, band(3500, 2.4)) * (1 + 0.5 * slow(r, n, 9))
    return norm(shape(x, high(45)), 0.16)


def skid(kind):
    r = rng("skid" + kind)
    n = int(2.4 * FS)
    if kind == "gravel":
        grit = np.zeros(n)
        at = r.integers(0, n, 16000)
        np.add.at(grit, at, r.lognormal(0, 1.0, len(at)) * r.choice([-1, 1], len(at)))
        x = norm(shape(grit, band(1900, 2.4))) + 0.8 * noise(r, n, band(330, 2.2)) * (1 + 0.4 * slow(r, n, 7))
        return norm(x, 0.16)
    # stick and slip of the tread blocks: a few unsteady tones with their overtones, in a rough hiss
    x = np.zeros(n)
    for hz, a in [(640, 1.0), (733, 0.8), (905, 0.45), (1010, 0.3)]:
        k = round(hz * n / FS)
        wander = np.cumsum(slow(r, n, 14))
        wander -= np.linspace(0, wander[-1], n)     # back where it began
        ph = TAU * k * np.arange(n) / n + wander * TAU * 14 / FS
        amp = np.maximum(1 + 0.55 * slow(r, n, 11), 0.05)
        x += a * amp * (np.sin(ph) + 0.45 * np.sin(2 * ph + 0.6) + 0.22 * np.sin(3 * ph + 1.7) + 0.1 * np.sin(4 * ph))
    x = norm(x) + 0.40 * noise(r, n, band(1300, 2.0)) + 0.25 * noise(r, n, band(260, 1.5))
    return norm(x, 0.16)


def wind_loop():
    r = rng("wind")
    n = int(4.0 * FS)
    x = noise(r, n, lambda f: 1 / (1 + (f / 260.0) ** 1.35), high(50)) * (1 + 0.16 * slow(r, n, 1.5))
    x += 0.16 * noise(r, n, band(2600, 1.8)) * (1 + 0.3 * slow(r, n, 4))
    return norm(x, 0.16)


def scrape():
    r = rng("scrape")
    n = int(2.0 * FS)
    rub = np.maximum(1 + 0.8 * slow(r, n, 25), 0)
    x = noise(r, n, band(1500, 2.4)) * rub
    modes = [(410, 0.9), (873, 1.0), (1460, 0.8), (2210, 0.6), (3390, 0.4)]
    for hz, a in modes:
        x += a * noise(r, n, band(hz, 0.06)) * rub
    return norm(x, 0.16)


def hit(kind, i):
    r = rng(f"hit{kind}{i}")
    d = {"metal": 1.1, "wood": 0.6, "stone": 0.6, "plastic": 0.5, "leaves": 0.8, "thump": 0.35, "glass": 0.9}[kind]
    n = int(d * FS)
    t = np.arange(n) / FS
    white = r.standard_normal(n)

    def burst(tau, h):
        return norm(shape(white * np.exp(-t / tau), h))
    u = r.uniform(0.9, 1.12)
    boom = ring(n, [(62 * u, 0.28, 1.0), (97 * u, 0.2, 0.6)])
    if kind == "metal":                             # sheet metal gives way: many short modes, crumpling
        x = 1.6 * boom + ring(n, [(r.uniform(180, 2600), r.uniform(0.08, 0.5), r.uniform(0.1, 0.45)) for _ in range(26)])
        x += 0.8 * burst(0.05, band(900, 3))
        for _ in range(9):
            at = r.exponential(0.09)
            x += r.uniform(0.1, 0.5) * ring(n, [(r.uniform(300, 1800), 0.06, 1.0), (r.uniform(1500, 4200), 0.04, 0.6)], min(at, d * 0.6))
    elif kind == "wood":
        x = 1.5 * boom + ring(n, [(210 * u, 0.12, 1.0), (430 * u, 0.09, 0.6), (820 * u, 0.05, 0.4)]) + 0.8 * burst(0.03, band(1200, 2.5))
    elif kind == "stone":
        x = 1.8 * boom + ring(n, [(330 * u, 0.06, 0.8), (1100 * u, 0.04, 0.5)]) + 1.1 * burst(0.035, band(1500, 3))
    elif kind == "plastic":
        x = 0.4 * boom + ring(n, [(260 * u, 0.13, 1.0), (590 * u, 0.09, 0.8), (1040 * u, 0.06, 0.4)]) + 0.5 * burst(0.02, band(1900, 2.5))
    elif kind == "leaves":
        x = 0.3 * boom + 1.2 * burst(0.16, band(3600, 2.2)) + 0.3 * burst(0.1, band(700, 2))
    elif kind == "glass":
        x = 0.6 * burst(0.02, band(3000, 2)) + sum(r.uniform(0.1, 0.5) * ring(n, [(r.uniform(2500, 9000), 0.12, 1.0)], r.uniform(0, 0.4)) for _ in range(40))
    else:                                           # the suspension on a kerb or a hole
        x = ring(n, [(54 * u, 0.2, 1.0), (88 * u, 0.13, 0.7), (190 * u, 0.06, 0.35)]) + 0.16 * burst(0.02, band(500, 2))
    x = fade(shape(np.concatenate([x, np.zeros(FS // 5)]), high(35))[:n], 0.0008, d * 0.3)
    return 0.85 * x / np.abs(x).max()


def turbo_loop():
    r = rng("turbo")
    n = int(1.6 * FS)
    t = np.arange(n) / n
    k = round(5200 * n / FS)
    x = np.sin(TAU * k * t + 0.8 * slow(r, n, 6)) + 0.9 * noise(r, n, band(5200, 0.35)) + 0.5 * noise(r, n, band(2600, 1.5))
    return norm(x, 0.16)


def blow_off(kind):
    r = rng("bov" + kind)
    n = int((0.55 if kind == "soft" else 0.75) * FS)
    t = np.arange(n) / FS
    e = np.exp(-t / 0.13) * np.minimum(t / 0.012, 1)
    if kind == "flutter":                           # the gas goes back through the compressor in puffs
        ph = TAU * np.cumsum(np.linspace(34, 19, n)) / FS
        e = np.exp(-t / 0.24) * np.minimum(t / 0.01, 1) * np.maximum(np.sin(ph), 0) ** 1.5
    x = r.standard_normal(n) * e
    x = shape(x, lambda f: band(3000 if kind == "soft" else 1700, 1.8)(f) + 0.3 * band(700, 1.2)(f))
    x = fade(x, 0.001, 0.1)
    return 0.7 * x / np.abs(x).max()


def whine():
    """Gears of the box: tooth frequencies, a little uneven."""
    n = int(1.5 * FS)
    r = rng("whine")
    t = np.arange(n) / n
    x = sum(a * np.sin(TAU * round(hz * n / FS) * t + p + 0.25 * slow(r, n, 5)) for hz, a, p in
            [(620, 1.0, 0), (1240, 0.45, 1), (905, 0.35, 2), (1860, 0.12, 0.5)])
    return norm(x, 0.16)


def shift_click(i):
    r = rng(f"shift{i}")
    n = int(0.22 * FS)
    t = np.arange(n) / FS
    x = ring(n, [(140, 0.07, 1.0), (330, 0.05, 0.6)]) + ring(n, [(210, 0.05, 0.7), (1250, 0.02, 0.35)], 0.045 + 0.01 * i)
    x += 0.35 * shape(r.standard_normal(n) * np.exp(-t / 0.008), band(1800, 1.5))
    x = fade(x, 0.001, 0.05)
    return 0.6 * x / np.abs(x).max()


def pop(i):
    r = rng(f"pop{i}")
    n = int(0.28 * FS)
    t = np.arange(n) / FS
    x = np.zeros(n)
    for k in range(1 + i % 3):
        at = 0.05 * k + r.uniform(0, 0.015)
        b = r.standard_normal(n) * np.exp(-np.maximum(t - at, 0) / 0.007) * (t >= at)
        x += r.uniform(0.6, 1.0) * (norm(shape(b, band(700, 2.6))) + 1.2 * ring(n, [(r.uniform(110, 170), 0.07, 1.0), (r.uniform(250, 420), 0.04, 0.6)], at))
    x = fade(x, 0.0005, 0.08)
    return 0.85 * x / np.abs(x).max()


def horn():
    n = FS
    t = np.arange(n) / FS
    x = np.zeros(n)
    for hz in (415, 523):
        for k in range(1, 14):
            x += np.sin(TAU * hz * k * t + 0.7 * k * k) / k ** 0.75 * band(1900, 3.4)(np.array([hz * k * 1.0]))[0]
    return norm(np.tanh(0.8 * norm(x)), 0.2)


def ratchet():
    r = rng("ratchet")
    n = int(0.36 * FS)
    x = sum(ring(n, [(1800 * r.uniform(0.95, 1.05), 0.018, 1.0), (3300, 0.012, 0.6), (600, 0.02, 0.5)], 0.02 + 0.045 * k) for k in range(6))
    return 0.6 * fade(x, 0.001, 0.05) / np.abs(x).max()


def starter():
    """Cranking with the pumping of the cylinders, until the engine catches."""
    r = rng("starter")
    n = int(0.85 * FS)
    t = np.arange(n) / FS
    pump = 1 + 0.55 * np.sin(TAU * 9.5 * t - 1.2)
    ph = TAU * np.cumsum(178 + 16 * np.sin(TAU * 9.5 * t)) / FS
    x = pump * (np.sin(ph) + 0.6 * np.sin(2 * ph) + 0.5 * np.sin(5 * ph) + 0.3 * np.sin(8.02 * ph)) + 0.5 * pump * noise(r, n, band(1700, 2))
    x = fade(x, 0.02, 0.12)
    x[:int(0.03 * FS)] += 1.5 * ring(int(0.03 * FS), [(900, 0.02, 1.0), (250, 0.03, 1.0)])
    return 0.55 * x / np.abs(x).max()


def car(out):
    for k in ("asphalt", "cobble", "gravel", "grass"):
        save(out, "car", "roll_" + k, tyre_roll(k), loop=True)
    for k in ("asphalt", "gravel"):
        save(out, "car", "skid_" + k, skid(k), loop=True)
    save(out, "car", "wind", wind_loop(), loop=True)
    save(out, "car", "scrape", scrape(), loop=True)
    save(out, "car", "turbo", turbo_loop(), loop=True)
    save(out, "car", "whine", whine(), loop=True)
    save(out, "car", "horn", horn(), loop=True)
    for k, c in (("metal", 4), ("wood", 3), ("stone", 3), ("plastic", 3), ("leaves", 2), ("thump", 4), ("glass", 1)):
        for i in range(c):
            save(out, "car", f"hit_{k}_{i}", hit(k, i))
    save(out, "car", "blowoff_soft", blow_off("soft"))
    save(out, "car", "blowoff_flutter", blow_off("flutter"))
    for i in range(2):
        save(out, "car", f"shift_{i}", shift_click(i))
    for i in range(5):
        save(out, "car", f"pop_{i}", pop(i))
    save(out, "car", "ratchet", ratchet())
    save(out, "car", "starter", starter())


# ---------------------------------------------------------------- the world
def leaves():
    r = rng("leaves")
    n = int(9.0 * FS)
    gust = np.maximum(1 + 0.5 * slow(r, n, 0.35) + 0.12 * slow(r, n, 3), 0.15)
    x = noise(r, n, band(4200, 2.2)) * gust ** 1.4 + 0.5 * noise(r, n, band(1100, 2.4)) * gust + 0.4 * noise(r, n, band(230, 2.0)) * gust
    return norm(x, 0.12)


def mountain_wind():
    r = rng("mountain")
    n = int(10.0 * FS)
    g = slow(r, n, 0.3)
    x = noise(r, n, band(180, 2.4)) * np.maximum(1 + 0.45 * g, 0.1)
    for hz in (310, 440, 590):                      # it whistles at the edges when it grows
        x += 0.35 * noise(r, n, band(hz, 0.22)) * np.maximum(g + 0.3 * slow(r, n, 0.8), 0) ** 1.5
    return norm(x, 0.12)


def lake():
    r = rng("lake")
    n = int(11.0 * FS)
    x = 0.12 * noise(r, n, band(420, 2.4))
    t = np.arange(n) / FS
    for k in range(9):                              # small waves on the stones of the shore
        at = (k + r.uniform(-0.25, 0.25)) * n / FS / 9
        d = (t - at) % (n / FS)
        e = np.minimum(d / 0.28, 1) * np.exp(-np.maximum(d - 0.28, 0) / r.uniform(0.35, 0.6))
        x += r.uniform(0.5, 1.0) * e * noise(r, n, band(r.uniform(600, 1100), 2.2))
    for k in range(120):                            # drops: bubbles that ring upwards
        m = int(0.05 * FS)
        u = np.arange(m) / FS
        hz = r.uniform(500, 1700)
        b = np.sin(TAU * (hz * u + hz * 4 * u * u)) * np.exp(-u / 0.012)
        x[(r.integers(0, n) + np.arange(m)) % n] += r.uniform(0.05, 0.35) * b
    return norm(x, 0.12)


def stream():
    r = rng("stream")
    n = int(8.0 * FS)
    x = 0.7 * noise(r, n, band(700, 3.2)) + 0.35 * noise(r, n, band(2600, 2.0))
    m = int(0.04 * FS)
    u = np.arange(m) / FS
    for k in range(1500):
        hz = r.uniform(350, 2400)
        b = np.sin(TAU * (hz * u + hz * r.uniform(1, 5) * u * u)) * np.exp(-u / r.uniform(0.004, 0.012))
        x[(r.integers(0, n) + np.arange(m)) % n] += r.uniform(0.1, 0.8) * b
    return norm(x, 0.12)


def crickets():
    r = rng("crickets")
    n = int(8.0 * FS)
    x = np.zeros(n)
    t = np.arange(n) / FS
    for k in range(9):
        hz, rate, amp = r.uniform(3900, 5100), round(r.uniform(1.6, 3.1) * 8) / 8, r.uniform(0.2, 1.0) ** 1.5
        d = ((t + r.uniform(0, 1)) * rate) % 1.0 / rate
        chirp = sum(np.exp(-0.5 * ((d - 0.02 - 0.034 * q) / 0.007) ** 2) for q in range(3))
        x += amp * chirp * np.sin(TAU * round(hz * 8) / 8 * t + k)
    return norm(x + 0.05 * noise(r, n, band(2500, 3)), 0.10)


def town():
    """A place a few hundred metres away: traffic without shape."""
    r = rng("town")
    n = int(10.0 * FS)
    x = noise(r, n, band(110, 2.0)) * (1 + 0.25 * slow(r, n, 0.4)) + 0.35 * noise(r, n, band(600, 2.0)) * np.maximum(1 + 0.6 * slow(r, n, 0.3), 0)
    return norm(x, 0.12)


def tunnel():
    r = rng("tunnel")
    n = int(7.0 * FS)
    x = noise(r, n, band(75, 1.6)) + 0.4 * noise(r, n, band(240, 0.8)) * (1 + 0.3 * slow(r, n, 0.5)) + 0.1 * noise(r, n, band(1400, 2))
    return norm(x, 0.12)


def bird(kind, i):
    """Songs drawn as (start s, length s, Hz at the start, middle and end, loudness, flutter Hz)."""
    r = rng(f"bird{kind}{i}")
    p = 2 ** r.uniform(-0.08, 0.08)
    if kind == "blackbird":                         # slow, round, low for a bird, a squeaky end
        s, t = [], 0.0
        for k in range(r.integers(4, 7)):
            d = r.uniform(0.11, 0.28)
            a = r.uniform(1750, 2700)
            s.append((t, d, a, a * r.uniform(0.85, 1.25), a * r.uniform(0.8, 1.2), 1.0, 0))
            t += d + r.uniform(0.02, 0.08)
        s += [(t + 0.05 * k, 0.045, 5200 + 700 * r.uniform(-1, 1), 6300, 5000, 0.22, 0) for k in range(4)]
    elif kind == "tit":                             # tea-cher, tea-cher
        s = [(0.32 * k + 0.13 * j, 0.10, hz, hz * 1.03, hz * 0.98, 0.8, 0) for k in range(4) for j, hz in enumerate((5600, 4200))]
    elif kind == "finch":                           # falls faster and faster, then a flourish
        s, t = [], 0.0
        for k in range(13):
            hz = 5200 - 170 * k
            s.append((t, 0.055, hz * 1.12, hz, hz * 0.8, 0.5 + 0.03 * k, 0))
            t += 0.115 - 0.004 * k
        s += [(t, 0.09, 2600, 3600, 2900, 1.0, 0), (t + 0.11, 0.13, 3900, 4700, 3300, 1.0, 0)]
    elif kind == "sparrow":
        s = [(0.27 * k + r.uniform(0, 0.08), 0.07, 3300, 4300 * r.uniform(0.9, 1.1), 3100, r.uniform(0.5, 1), 0) for k in range(5)]
    elif kind == "crow":
        s = [(0.42 * k, 0.26, 720, 880, 640, 1.0, 74) for k in range(3)]
    elif kind == "owl":
        s = [(0, 0.55, 360, 400, 350, 1.0, 0), (1.25, 0.12, 370, 380, 370, 0.5, 0), (1.55, 0.95, 390, 400, 330, 1.0, 13)]
    else:                                           # gull at the lake
        s = [(0.36 * k, 0.28, 1500, 2050 - 60 * k, 1150, 1.0, 38) for k in range(4)]
    n = int((max(a[0] + a[1] for a in s) + 0.9) * FS)
    x = np.zeros(n)
    over = {"crow": [1, 0.9, 0.8, 0.7, 0.5, 0.35, 0.2], "gull": [1, 0.6, 0.4, 0.25, 0.1], "sparrow": [1, 0.35, 0.1]}.get(kind, [1, 0.10])
    for t0, d, a, b, c, amp, fl in s:
        m = int(d * FS)
        u = np.linspace(0, 1, m)
        hz = p * (a * (1 - u) * (1 - 2 * u) + 4 * b * u * (1 - u) + c * u * (2 * u - 1))
        ph = TAU * np.cumsum(hz) / FS
        e = np.sin(np.pi * u ** 0.75) ** 1.2
        if fl:
            e = e * (1 - 0.6 * (0.5 + 0.5 * np.sin(TAU * fl * u * d)) ** 2)
        y = sum(g * np.sin((k + 1) * ph) for k, g in enumerate(over))
        i0 = int(t0 * FS)
        x[i0:i0 + m] += amp * e * y
    # it sings among trees and houses: a short tail
    echo = r.standard_normal(n) * np.exp(-np.arange(n) / FS / 0.17)
    echo[:200] = 0
    wet = np.fft.irfft(np.fft.rfft(x, 2 * n) * np.fft.rfft(echo, 2 * n), 2 * n)[:n]
    x = norm(x) + 0.22 * norm(shape(wet, low(5000)))
    return 0.7 * fade(x, 0.002, 0.2) / np.abs(x).max()


def bell(kind):
    if kind == "church":
        # the partials of a church bell: hum, prime, tierce (a minor third), quint, nominal...
        hz, n = 392.0, int(6.5 * FS)
        m = [(0.5, 9, 0.55), (1, 5.5, 0.6), (1.19, 4.2, 0.7), (1.5, 2.6, 0.3), (2.0, 3.2, 0.9), (2.51, 1.6, 0.35), (2.66, 1.4, 0.3),
             (3.01, 1.2, 0.35), (4.02, 0.8, 0.25), (5.4, 0.4, 0.15)]
        x = ring(n, [(hz * k * w, t, a / 2) for k, t, a in m for w in (0.9992, 1.0008)])
        x += 0.25 * ring(n, [(2900, 0.03, 1), (4300, 0.02, 0.6)])
    else:                                           # cows grazing: dull strokes, uneven
        r = rng("cow")
        n = int(6.0 * FS)
        x = np.zeros(n)
        t = 0.05
        while t < 4.9:
            for hz, q in ((610, 1.0), (505, 0.7)):
                if r.uniform() < 0.62:
                    x += q * r.uniform(0.3, 1.0) * ring(n, [(hz, 0.5, 1.0), (hz * 1.63, 0.35, 0.6), (hz * 2.41, 0.22, 0.45), (hz * 3.7, 0.12, 0.25)], t + r.uniform(0, 0.08))
            t += r.uniform(0.28, 0.75)
    return 0.7 * fade(x, 0.001, 0.8) / np.abs(x).max()


BIRDS = {"blackbird": 4, "tit": 2, "finch": 2, "sparrow": 3, "crow": 2, "owl": 1, "gull": 2}


def world(out):
    for f in (leaves, mountain_wind, lake, stream, crickets, town, tunnel):
        save(out, "world", f.__name__, f(), loop=True, q=3)
    for k, c in BIRDS.items():
        for i in range(c):
            save(out, "world", f"bird_{k}_{i}", bird(k, i), q=3)
    save(out, "world", "bell_church", bell("church"), q=3)
    save(out, "world", "bell_cows", bell("cows"), q=3)


def menu(out):
    n = int(0.16 * FS)
    a = {"hover": [(1320, 0.05, 0.25)], "click": [(660, 0.09, 0.7), (990, 0.07, 0.4)], "back": [(494, 0.10, 0.7), (370, 0.10, 0.4)]}
    for k, m in a.items():
        save(out, "menu", k, fade(0.5 * ring(n, m), 0.002, 0.05))


# ---------------------------------------------------------------- files
WAV = None


def save(out, group, name, x, loop=False, q=4):
    if loop:
        x = np.concatenate([x[-int(PRE * FS):], x])
    top = np.abs(x).max()
    if top > 0.97:                                  # never clipped: the few highest peaks are rounded
        x = np.where(np.abs(x) > 0.7, np.sign(x) * (0.7 + 0.27 * np.tanh((np.abs(x) - 0.7) / 0.27)), x)
    os.makedirs(os.path.join(out, group), exist_ok=True)
    with tempfile.TemporaryDirectory() as d:
        w = os.path.join(d, "x.wav")
        with wave.open(w, "wb") as fh:
            fh.setnchannels(1)
            fh.setsampwidth(2)
            fh.setframerate(FS)
            fh.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", w, "-c:a", "libvorbis", "-q:a", str(q), "-map_metadata", "-1", "-fflags", "+bitexact",
                        "-flags:a", "+bitexact", "-serial_offset", str(zlib.crc32(name.encode()) % 100000), os.path.join(out, group, name + ".ogg")], check=True)
        if WAV:
            os.makedirs(WAV, exist_ok=True)
            os.replace(w, os.path.join(WAV, name + ".wav"))


def main():
    global WAV
    a = argparse.ArgumentParser()
    a.add_argument("out", nargs="?", default=HERE)
    a.add_argument("--only", choices=["engine", "car", "world", "menu"])
    a.add_argument("--wav")
    a = a.parse_args()
    WAV = a.wav
    for k, f in (("engine", engines), ("car", car), ("world", world), ("menu", menu)):
        if a.only in (None, k):
            f(a.out)


if __name__ == "__main__":
    main()
