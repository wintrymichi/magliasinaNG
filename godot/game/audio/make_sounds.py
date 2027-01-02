#!/usr/bin/env python3
"""Cuts every sound of the game except the engine (godot/engine_sim) out of the free recordings named in source/sources.json.

    python3 godot/game/audio/make_sounds.py RECORDINGS [OUT] [--only car|world|menu|jet|rain|exhaust|tank]

RECORDINGS: the folder with the files of the draft release godot-recordings (source/fetch.py). Needs numpy and ffmpeg. The tools are in recordings.py.
"""
import argparse
import os

import numpy as np

import recordings as R

HERE = os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------- the car, the world, the menu
# Single sounds: group, name, recording, second where to look, seconds to look at, how many, longest, level (peak), what is done to it.
# The strongest sounds in that stretch are taken and called name_0, name_1...; a list of recordings goes on counting.
# "dark": (from this frequency up, dB quieter for each octave)
SINGLE = [
    ("car", "hit_body", [("metal-trash-can-s1266", 0, 20, 2), ("car-door-1-s0971", 0, 20, 1), ("car-door-4-s1526", 0, 20, 1), ("car-door-2-s1276", 0, 20, 1),
                         ("car-door-s0655", 0, 20, 1)], 0.9, 0.9, {}),
    ("car", "hit_metal", [("falling-sheet-steel-bar-1-s1771", 0, 9, 1), ("falling-sheet-steel-bar-2-s1772", 0, 9, 1), ("falling-sheet-steel-bar-4-s1774", 0, 9, 1),
                          ("metal-filing-cabinet-s0773", 0, 20, 1)], 0.9, 0.9, {}),
    ("car", "hit_wood", [("ax-on-log-s0705", 0, 30, 2), ("ax-on-wood-s0536", 0, 30, 2)], 0.7, 0.9, {}),
    ("car", "hit_stone", [("fall-of-stone-s1022", 0, 20, 2), ("hammer-fall-on-concrete-s1108", 0, 20, 1)], 0.7, 0.9, {}),
    ("car", "hit_plastic", [("plastic-suitcase-s0801", 0, 30, 2), ("plastic-tube-s0628", 0, 20, 1), ("plastic-bottle-crushed-1-s0775", 0, 20, 1)], 0.6, 0.9, {}),
    ("car", "hit_leaves", [("broken-twigs-1-s1299", 0, 30, 2), ("steps-on-the-twigs-s1301", 0, 30, 2)], 0.6, 0.8, {}),
    ("car", "hit_thump", [("body-fall-1-s2452", 0, 20, 1), ("body-fall-2-s2453", 0, 20, 1), ("body-fall-3-s2454", 0, 20, 1), ("jumping-on-grass-1-s1839", 0, 20, 1)], 0.5, 0.9,
     {"dark": (250, 5)}),
    ("car", "hit_glass", [("broken-glass-s0771", 0, 8.2, 3), ("glass-burst-s0148", 0, 1.9, 1)], 1.6, 0.8, {}),
    ("world", "bird_robin", [("robin-1-s1667", 0, 30, 1), ("robin-3-s1669", 0, 30, 1)], 4.0, 0.7, {"whole": 4.0}),
    ("world", "bird_blackcap", [("eurasian-blackcap-1-s3466", 0, 30, 1), ("eurasian-blackcap-4-s3469", 0, 30, 1)], 5.0, 0.7, {"whole": 5.0}),
    ("world", "bird_blackbird", [("common-blackbird-12-s3485", 0, 9, 1), ("common-blackbird-2-s3475", 0, 9, 1), ("common-blackbird-20-s3493", 0, 9, 1),
                                 ("common-blackbird-5-s3478", 0, 9, 1)], 4.0, 0.7, {"whole": 4.0}),
    ("world", "bird_crow", [("carrion-crow-1-s3461", 0, 2, 1), ("carrion-crow-3-s3463", 0, 3, 1)], 3.0, 0.7, {"whole": 3.0}),
    ("world", "bird_owl", [("tawny-owl-1-s1763", 0, 8.5, 1), ("tawny-owl-3-s3459", 0, 2, 1)], 8.5, 0.6, {"whole": 8.5}),
    ("world", "bell_cows", [("flock-sheep-and-cows-s3220", 36, 45, 1), ("flock-sheep-and-cows-s3220", 48.5, 57.5, 1)], 9.0, 0.7, {"whole": 9.0, "high": 300}),
    ("rain", "thunder_near", [("thunder-4-s3115", 0, 17, 1), ("thunder-3-s3114", 0, 11, 1), ("thunder-5-s3116", 0, 18, 1), ("thunder-s2718", 0, 20, 1)], 16.0, 0.95,
     {"whole": 16.0}),
    ("rain", "thunder_far", [("thunder-10-s3183", 0, 30, 1), ("thunder-11-s3184", 1, 30, 1), ("thunder-6-s3179", 0, 13, 1), ("thunder-9-s3182", 0, 24, 1)], 22.0, 0.8,
     {"whole": 22.0, "dark": (300, 4)}),
    ("rain", "wiper", [("windshield-wipers-slow-s1509", 0, 12, 2), ("windshield-wipers-slow-2-s3111", 0, 16, 1)], 0.9, 0.5, {"high": 120, "apart": 1.5}),
]
# Loops of a noise: group, name, [(recording, from, to)], fade between pieces, level (as the ear weighs it), what is done to it.
NOISE = [
    ("car", "roll_asphalt", [("car-on-a-road-s1286", 30, 38)], 0.8, 0.10, {}),
    ("car", "roll_cabin", [("car-interior-80km-h-s0505", 11, 20)], 0.8, 0.035, {"steady": 1}),
    ("car", "roll_gravel", [("bike-on-gravel-mtb-2-s1285", 3, 9), ("bike-on-gravel-mtb-1-s1284", 12, 18)], 0.5, 0.055, {"steady": 1, "over": 3}),
    ("car", "roll_grass", [("bike-on-gravel-mtb-2-s1285", 8.5, 15)], 0.5, 0.04, {"steady": 1, "over": 2, "dark": (500, 5)}),
    ("car", "roll_cobble", [("trash-can-rolling-on-a-road-1-s1287", 2, 8)], 0.5, 0.06, {"steady": 1, "dark": (700, 5)}),
    ("car", "skid_asphalt", [("screeching-tires-1-s2368", 0.2, 1.6), ("screeching-tires-2-s2369", 0.7, 1.7), ("screeching-tires-3-s2370", 0.4, 1.4),
                             ("screeching-tires-4-s2371", 4.8, 6.1)], 0.25, 0.10, {}),
    ("car", "skid_gravel", [("bike-on-gravel-mtb-1-s1284", 12, 18)], 0.5, 0.075, {"steady": 1, "over": 5, "speed": 0.8}),
    ("car", "wind", [("strong-wind-2-s0152", 4, 14)], 1.0, 0.10, {"steady": 1}),
    ("car", "scrape", [("defrost-6-s2224", 0.5, 5.5)], 0.3, 0.10, {"steady": 1, "speed": 0.55}),
    ("world", "leaves", [("forest-wind-in-the-trees-s0904", 13.8, 28)], 1.5, 0.05, {}),
    ("world", "mountain_wind", [("strong-wind-1-s0146", 38, 58)], 2.0, 0.03, {}),
    ("world", "lake", [("small-waves-rocks-and-beach-s1445", 20, 40)], 1.5, 0.06, {}),
    ("world", "stream", [("mountain-stream-4-s3217", 10, 22)], 1.0, 0.07, {}),
    ("world", "crickets", [("field-cricket-s1020", 6, 20)], 1.0, 0.05, {"high": 1500}),
    ("world", "town", [("village-city-center-1-s1346", 4, 30)], 2.0, 0.05, {}),
    ("world", "tunnel", [("parisian-ring-road-tunnel-s1078", 5, 25)], 2.0, 0.05, {}),
    ("world", "day_birds", [("forest-3-s2715", 5, 35)], 2.0, 0.03, {}),
    ("rain", "rain", [("rain-on-puddle-s1290", 15, 45)], 1.5, 0.06, {"steady": 1, "high": 150, "soft": 0.45}),
    ("rain", "rain_hard", [("summer-rain-on-terrace-s1019", 2, 30)], 1.5, 0.08, {"steady": 1, "high": 60, "soft": 0.6}),
    ("rain", "rain_roof", [("big-rain-on-car-roof-s1294", 36, 62)], 1.5, 0.07, {"steady": 1}),
    ("rain", "roll_wet", [("truck-passage-on-a-wet-floor-s0574", 5.6, 8.4)], 0.4, 0.09, {"steady": 1, "over": 3, "high": 500}),
]


def treat(x, how):
    if "speed" in how:
        x = R.speed(x, how["speed"])
    x = R.high(x, how.get("high", 35))
    if "dark" in how:
        f0, db = how["dark"]
        x = R.tint(x, -db * np.maximum(np.log2(R.MID / f0), 0))
    if "steady" in how:
        x = R.steady(x)
    return x


def singles(rec, out, group):
    for g, name, where, longest, level, how in SINGLE:
        if g != group:
            continue
        k = 0
        for f, at, secs, n in where:
            x = treat(R.load(rec, f, at, at + secs), how)
            if "whole" in how:
                loud = np.flatnonzero(np.abs(x) > 0.02 * np.abs(x).max())
                cuts = [R.fade(x[max(0, loud[0] - 400):][:int(longest * R.FS)], 0.01 if longest < 9 else 1.5, 0.2 if longest < 9 else 2.5)]
            else:
                cuts = [R.one(x[i:i + int(how.get("apart", 9) * R.FS)], longest) for i in R.onsets(x, n, how.get("apart", 0.35), "sharp" in how)]
            for c in cuts:
                R.save(out, group, f"{name}_{k}", c * level / np.abs(c).max(), q=4)
                k += 1
        print(f"   {name}: {k}")


def noises(rec, out, group):
    for g, name, where, mix, level, how in NOISE:
        if g != group:
            continue
        x = R.chain([treat(R.load(rec, f, a, b), how) for f, a, b in where], mix)
        for i in range(1, how.get("over", 1)):      # denser: the same stretch laid over itself, shifted
            x = x + np.roll(x, len(x) * i // how["over"] + 997 * i)
        x = x * level / R.heard(x)
        if "soft" in how:                           # single drops close to the microphone
            x = how["soft"] * np.tanh(x / how["soft"])
        R.save(out, group, name, x, looped=True, q=4)
        print(f"   {name}: {len(x) / R.FS:.1f} s, peak {np.abs(x).max():.2f}")


def car(rec, out):
    noises(rec, out, "car")
    singles(rec, out, "car")
    # a horn is one steady chord: the loop is the length after which its wave comes back best
    x = R.load(rec, "recent-car-horn-1-s0257", 0.13, 0.36)
    n = int(0.09 * R.FS)
    lags = range(int(0.08 * R.FS), len(x) - n)
    k = max(lags, key=lambda i: np.dot(x[:n], x[i:i + n]) / np.linalg.norm(x[i:i + n]))
    y = x[:k].copy()
    m = min(int(0.02 * R.FS), len(x) - k)
    w = np.linspace(0, 1, m)
    y[:m] = x[k:k + m] * (1 - w) + x[:m] * w
    y = np.tile(y, 4)
    R.save(out, "car", "horn", y * 0.14 / R.heard(y), looped=True)
    x = R.load(rec, "handbrake-activated-1-s3100")
    i = R.onsets(x, 1)[0]
    R.save(out, "car", "ratchet", R.one(x[i:], 0.4) * 0.7)


def world(rec, out):
    noises(rec, out, "world")
    singles(rec, out, "world")
    x = R.load(rec, "bell-1-o-clock-s3446")
    R.save(out, "world", "bell_church", R.fade(x[R.onsets(x, 1)[0]:] * 0.8 / np.abs(x).max(), 0.002, 1.5), q=4)


def menu(rec, out):
    x = R.load(rec, "computer-mouse-s0029")
    y = R.load(rec, "switch-5-s0321")
    for name, z, i, level in (("hover", x, 0, 0.12), ("click", x, 1, 0.5), ("back", y, 0, 0.45)):
        c = R.one(R.high(z[R.onsets(z, 2, 0.15)[i]:], 150), 0.14)
        R.save(out, "menu", name, c * level / np.abs(c).max(), q=4)


def jet(rec, out):
    """The fighter (air/jet_sound.gd). Its recordings are in the draft release godot-recordings-jet."""
    # a Draken that stands with its engine turning over: the whine of the compressor
    x = R.bed(R.steady(R.high(R.load(rec, "Drakenstartengine", 58, 92), 60)), 2.0)
    R.save(out, "jet", "jet_whine", x * 0.09 / R.heard(x), looped=True, q=5)
    # two low passes of the Draken at full power: the seconds when it is overhead, evened out and laid over each other. (The F-35B in the
    # same release was recorded far too loud, nine samples of ten are cut off.)
    passes = [R.steady(R.steady(R.high(R.load(rec, "passingtwotimes", a, b), 30), 0.25, 6), 0.5, 3) for a, b in ((12.9, 15.7), (32.7, 35.5))]
    def roar(k, mix):
        x = R.chain([R.speed(p, k) for p in passes], mix)
        return x + np.roll(x, len(x) * 3 // 10) + np.roll(x, len(x) * 7 // 11)
    y = roar(1.0, 0.7)
    R.save(out, "jet", "jet_roar", y * 0.11 / R.heard(y), looped=True, q=5)
    # deeper, for the afterburner
    y = R.tint(roar(0.58, 1.0), -4.0 * np.maximum(np.log2(R.MID / 500), 0))
    R.save(out, "jet", "jet_burner", y * 0.10 / R.heard(y), looped=True, q=5)
    # the crash: a bang near by and one that rolls away
    a = R.load(rec, "explosion-far-away-s1023")
    b = R.load(rec, "explosion-2-s1808")
    x = R.speed(a, 0.55)
    y = R.speed(b, 0.5)
    i, j = R.onsets(x, 1)[0], R.onsets(y, 1)[0]
    x, y = x[i:] / np.abs(x).max(), y[j:] / np.abs(y).max()
    x[:len(y)] += 0.8 * y[:len(x)]
    x = np.tanh(x * 6 / np.abs(x).max())             # the bang is short and high: the thunder after it must be heard too
    R.save(out, "jet", "jet_blast", R.fade(x * 0.95 / np.abs(x).max(), 0.002, 0.8), q=5)
    cannon(rec, out)


ROUNDS = 14                                          # a second: air/jet_gun.gd, RATE


def cannon(rec, out):
    """The jet's cannon (air/jet_sound.gd) and what its rounds do (world/explosions.gd)."""
    # the roar of the first burst of an F-35A's cannon, some 60 rounds a second, and over it a shot for each round of the game
    real = R.steady(R.high(R.load(rec, "first_GAU_22", 17.9, 19.15), 40), 0.2, 6)
    roar = R.bed(real, 0.25)[:R.FS]
    shot = R.high(R.load(rec, "shot-of-winchester"), 45)
    shot = R.speed(shot[R.onsets(shot, 1)[0]:], 0.62)
    shot = R.fade(shot[:int(0.3 * R.FS)], 0.001, 0.2)
    beat = np.zeros(R.FS)
    for i in range(ROUNDS):
        y = R.speed(shot, (1.0, 1.06, 0.95, 1.02, 0.98)[i % 5])
        beat[(i * R.FS // ROUNDS + np.arange(len(y))) % R.FS] += y * (1.0, 0.86, 0.95, 0.9)[i % 4]
    x = np.tanh(1.5 * beat / np.abs(beat).max()) + 0.9 * roar / np.abs(roar).max()
    R.save(out, "jet", "jet_gun", x * 0.20 / R.heard(x), looped=True, q=5)
    end = R.speed(R.load(rec, "shot-of-winchester"), 0.55)
    end = end[R.onsets(end, 1)[0]:]
    R.save(out, "jet", "jet_gun_end", R.fade(end[:int(1.4 * R.FS)] * 0.55 / np.abs(end).max(), 0.002, 0.7), q=5)
    # a round that goes off: a bang, and the thunder of a far one under it
    far = R.load(rec, "explosion-far-away-s1023")
    far = far[R.onsets(far, 1)[0]:]
    for i, (name, k, low) in enumerate((("explosion-1-s1807", 0.45, 0.75), ("explosion-2-s1808", 0.52, 0.68), ("explosion-far-away-2-s1806", 0.5, 0.82))):
        bang, under = R.speed(R.load(rec, name), k), R.speed(far, low)[:int(1.5 * R.FS)]
        bang = bang[R.onsets(bang, 1)[0]:]
        x = under / np.abs(under).max() * 0.9
        x[:len(bang)] += bang[:len(x)] / np.abs(bang).max()
        x = np.tanh(x * 3.5 / np.abs(x).max())
        R.save(out, "jet", f"blast_round_{i}", R.fade(x * 0.85 / np.abs(x).max(), 0.001, 0.9), q=5)
    # a car that goes up: deeper and longer
    for i, (name, k, low) in enumerate((("explosion-1-s1807", 0.32, 0.5), ("explosion-2-s1808", 0.36, 0.43))):
        bang, under = R.speed(R.load(rec, name), k), R.speed(far, low)[:int(3.2 * R.FS)]
        bang = bang[R.onsets(bang, 1)[0]:]
        x = under / np.abs(under).max()
        x[:len(bang)] += 0.9 * bang[:len(x)] / np.abs(bang).max()
        x = np.tanh(x * 6.0 / np.abs(x).max())
        R.save(out, "jet", f"blast_car_{i}", R.fade(x * 0.95 / np.abs(x).max(), 0.001, 1.6), q=5)


def rain(rec, out):
    noises(rec, out, "rain")
    singles(rec, out, "rain")


def exhaust(rec, out):
    """Pops of the tail pipe (car/exhaust.gd). The sports exhaust of a Golf on the overrun, one pop after the other with the engine far below
    them, from the draft release godot-recordings; the body of the big bangs is an explosion of godot-recordings-jet."""
    cuts = []
    for a, b, n in ((3.6, 4.4, 5), (5.95, 6.6, 3), (9.2, 9.7, 2), (11.1, 11.5, 2), (13.1, 13.7, 4), (17.95, 18.45, 3)):
        x = R.high(R.load(rec, "Golf_Mk7_with_Armytrix", a, b), 70)
        for i in R.onsets(x, n, 0.07, True, lead=0.001):
            # the next pop must not be in it
            y = x[i:i + int(0.085 * R.FS)]
            if len(y) > 0.08 * R.FS:
                cuts.append(R.fade(y / np.abs(y).max(), 0.0005, 0.045))
    # the sharpest first: most of their strength in the first hundredth of a second
    cuts.sort(key=lambda y: -(y[:R.FS // 50] ** 2).sum() / (y ** 2).sum())
    for k, y in enumerate(cuts[:8]):
        R.save(out, "car", f"pop_{k}", y * 0.85, q=5)
    low = R.load(rec, "explosion-1-s1807")
    low = R.tint(R.speed(low[R.onsets(low, 1)[0]:], 0.62), -5.0 * np.maximum(np.log2(R.MID / 400), 0))
    low = low / np.abs(low).max()
    for k, y in enumerate(cuts[:5]):
        y = R.speed(np.pad(y, (0, int(0.01 * R.FS))), 0.62)
        x = np.zeros(max(len(y), len(low)))
        x[:len(y)] += y
        x[:len(low)] += 0.75 * low
        x = np.tanh(1.6 * x / np.abs(x).max())
        R.save(out, "car", f"bang_{k}", R.fade(x * 0.95 / np.abs(x).max(), 0.0005, 0.08), q=5)
    print(f"   {len(cuts)} pops found")


def tank(rec, out):
    """The tank (tank/tank_sound.gd): its gun, the next shell, the links of its tracks, their squeal, the motors of the turret."""
    def first(name, k, **w):
        y = R.load(rec, name, **w)
        return R.speed(y[R.onsets(y, 1)[0]:], k)

    def over(n, *parts):
        x = np.zeros(int(n * R.FS))
        for y, at, level in parts:
            i = int(at * R.FS)
            y = y[:len(x) - i] / np.abs(y).max()
            x[i:i + len(y)] += level * y
        return x

    far = first("explosion-far-away-s1023", 0.62)
    far_2 = first("explosion-far-away-2-s1806", 0.45)
    for i, (crack, bang, k) in enumerate((("shot-of-winchester", "explosion-1-s1807", 0.36), ("rifle-shot", "explosion-2-s1808", 0.40), ("shot-of-winchester", "explosion-2-s1808", 0.33))):
        # the crack of a rifle far too slow, the bang, and the valley that answers
        x = over(4.5, (first(crack, 0.42 + 0.03 * i), 0.0, 1.0), (first(bang, k), 0.004, 1.0), (far_2, 0.01, 0.55), (far, 0.12 + 0.05 * i, 0.30))
        x = np.tanh(x * 3.2 / np.abs(x).max()) * (1 + np.exp(-np.arange(len(x)) / (0.12 * R.FS)))
        R.save(out, "tank", f"tank_gun_{i}", R.fade(x * 0.97 / np.abs(x).max(), 0.0005, 2.4), q=5)
    # the shell on the tray, home, and the breech block behind it
    lid, box = R.load(rec, "metal-box-lid"), R.load(rec, "metal-filing-cabinet")
    a, b = R.onsets(lid, 2, 0.3), R.onsets(box, 1)
    lid_1, lid_2 = (R.one(R.speed(lid[i:], 0.7), 0.5) for i in (a[0], a[-1]))
    x = over(1.5, (lid_1, 0.0, 0.5), (R.one(R.speed(box[b[0]:], 0.8), 0.6), 0.34, 0.6), (lid_2, 0.72, 1.0))
    R.save(out, "tank", "tank_load", R.fade(x * 0.6 / np.abs(x).max(), 0.002, 0.4), q=4)
    # 26 links in two seconds go over the sprocket, none like the one before; below them they roll on the road
    rng = np.random.default_rng(7)
    n = 2 * R.FS
    clanks = []
    for name in ("falling-sheet-steel-bar-1-s1771", "falling-sheet-steel-bar-2-s1772", "metal-box-lid", "metal-trash-can-s1266"):
        y = R.high(R.load(rec, name), 90)
        clanks += [R.one(y[i:], 0.20) for i in R.onsets(y, 3, 0.25)]
    beat = np.zeros(n)
    for i in range(26):
        y = R.speed(clanks[rng.integers(len(clanks))], rng.uniform(0.5, 0.72))
        y = y / np.abs(y).max() * rng.uniform(0.55, 1.0)
        beat[(int((i + rng.uniform(-0.12, 0.12)) * n / 26) + np.arange(len(y))) % n] += y
    beat = R.tint(beat, -3.0 * np.maximum(np.log2(R.MID / 900), 0))
    low = R.steady(R.load(rec, "trash-can-rolling-on-a-road-1-s1287", 2, 8))
    low = R.bed(R.tint(R.speed(low, 0.5), -6.0 * np.maximum(np.log2(R.MID / 160), 0)), 0.5)[:n + R.FS // 2]
    low = R.bed(low, 0.5)[:n]
    x = np.tanh(0.9 * beat / R.heard(beat) * 0.12 + low / R.heard(low) * 0.09)
    R.save(out, "tank", "tank_tracks", x * 0.13 / R.heard(x), looped=True, q=4)
    # dry pins in a turn
    x = R.steady(R.high(R.load(rec, "grinding-metal-gate", 0, 8), 250), 0.3, 4)
    x = R.bed(R.speed(x, 0.72), 0.4)[:5 * R.FS]
    R.save(out, "tank", "tank_squeal", x * 0.09 / R.heard(x), looped=True, q=4)
    # an electric motor and its gear: one tooth after the other, from the sheet of steel, much too fast to tell them apart
    t = np.arange(n) / R.FS
    tooth = R.one(R.speed(clanks[0], 2.2), 0.03)
    x = np.zeros(n)
    for i in range(2 * 118):
        x[(i * n // 236 + np.arange(len(tooth))) % n] += tooth * (1 + 0.25 * (i % 4 == 0))
    x = R.tint(x / np.abs(x).max(), -4.0 * np.maximum(np.log2(R.MID / 1400), 0)) * (1 + 0.12 * np.sin(2 * np.pi * 3 * t))
    R.save(out, "tank", "tank_turret", x * 0.07 / R.heard(x), looped=True, q=4)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("recordings")
    a.add_argument("out", nargs="?", default=HERE)
    a.add_argument("--only", choices=["car", "world", "menu", "jet", "exhaust", "rain", "tank"])
    a = a.parse_args()
    for k, f in (("car", car), ("world", world), ("menu", menu), ("jet", jet), ("exhaust", exhaust), ("rain", rain), ("tank", tank)):
        if a.only == k or a.only is None and k not in ("jet", "exhaust", "rain", "tank"):
            print(k)
            f(a.recordings, a.out)


if __name__ == "__main__":
    main()
