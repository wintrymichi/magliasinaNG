#!/usr/bin/env python3
"""Cuts every sound of the game out of the free recordings named in source/sources.json.

    python3 godot/game/audio/make_sounds.py RECORDINGS [OUT] [--only engine|car|world|menu]

RECORDINGS: the folder with the files of the draft release godot-recordings (source/fetch.py). Needs numpy and ffmpeg. What a
recording is called there may name a car; the files made here never do. The tools are in recordings.py.
"""
import argparse
import json
import multiprocessing
import os

import numpy as np

import recordings as R

HERE = os.path.dirname(os.path.abspath(__file__))

# Engines. `pull`: the engine under load. `slow`: foot off, the revs fall. `idle`: standing. Each is a list of (recording, cylinders,
# parts in seconds). The rpm of the loops are close where the tone changes most.
ENGINES = {
    "i4": {"cyl": 4, "idle_rpm": 880, "rpm": [1150, 1500, 1850, 2300, 2900, 3600, 4400, 5300, 6300],
           "idle": [("lO7T95MOiVI", [(52.6, 54.5)])],
           "pull": [("RX2MS23ui1A", [(20.2, 21.4), (35.0, 36.4), (40.0, 41.4), (45.3, 46.7), (50.2, 51.5), (79.3, 84.3), (87.5, 96), (100, 108.5), (110.2, 126)])],
           "slow": [("RX2MS23ui1A", [(21.2, 24.7), (26.4, 29.6), (31.3, 34.4), (36.3, 39.6), (41.3, 44.4), (46.6, 49.1), (51.4, 53.9), (96, 101), (127, 134.6)])]},
    "i6": {"cyl": 6, "idle_rpm": 850, "rpm": [1250, 1700, 2200, 2800, 3500, 4300, 5200, 6300],
           "idle": [("TCIx71tVSlo", [(9.6, 12.6), (20.0, 25.2)])],
           "pull": [("jDmU48PvOlg", [(71.8, 85.2), (88.4, 95.4), (99.6, 104.8)]), ("TCIx71tVSlo", [(12.6, 13.8), (35.0, 38.4)])],
           "slow": [("TCIx71tVSlo", [(13.6, 15.2), (16.8, 18.3), (18.7, 19.9), (25.9, 27.0), (27.4, 28.8), (29.0, 33.0)]), ("jDmU48PvOlg", [(85.4, 88.3), (95.6, 99.4)])]},
    "i5": {"cyl": 5, "idle_rpm": 1100, "rpm": [1600, 2050, 2600, 3200, 3900, 4700, 5600, 6500],
           "idle": [("Yl62vgh8DKM", [(102, 109)])],
           "pull": [("Yl62vgh8DKM", [(13, 18), (134.6, 141), (163.4, 169.3), (39, 46), (66.5, 73)])],
           "slow": [("Yl62vgh8DKM", [(134.6, 141), (163.4, 169.3), (39, 46), (66.5, 73)])]},
}

LOUD = 0.065                # level of every engine loop as the ear weighs it; car_sound.gd does the rest


def engine(rec, out, name):
    e = ENGINES[name]
    cut = {k: [t for f, parts in e[k] for t in R.takes(rec, f, e["cyl"], parts)] for k in ("idle", "pull", "slow")}
    speeds, layers, tones, notes = [], [], [], []

    def pick(kind, rpm, foot):
        for width in (0.10, 0.14, 0.19, 0.25):
            g = R.grains(cut[kind], rpm, foot, width)
            if len(g) >= 10:
                break
        if len(g) < 5 and foot:                     # held at a steady speed is better than nothing
            g = R.grains(cut[kind], rpm, 0, 0.10)
        return g, width

    idle = pick("idle", e["idle_rpm"], 0)
    for rpm in [e["idle_rpm"]] + e["rpm"]:
        row = {}
        for foot, kind, sign in (("on", "pull", 1), ("off", "slow", -1)):
            g, width = idle if rpm == e["idle_rpm"] else pick(kind, rpm, sign)
            row[foot] = [R.even(g), width, len(g)] if len(g) >= 4 else None
        if row["on"] is None:                       # the first turns above idle: any piece will do
            row["on"] = row["off"]
        if row["on"]:
            layers.append(row)
            speeds.append(rpm)
        else:
            notes.append(f"{rpm}: not recorded, left out")
    for foot in ("on", "off"):
        tones.append([np.nanmean([R.colour(g) for g in r[foot][0]], 0) if r[foot] else None for r in layers])
    # where nobody recorded the engine slowing down: the pulling one, darker by as much as at the last speed that has both
    last = max(i for i, r in enumerate(layers) if r["off"])
    dark = np.clip(tones[1][last] - tones[0][last], -14, 3)
    index = []
    for i, (rpm, row) in enumerate(zip(speeds, layers)):
        file = f"{name}_{rpm}"
        for j, foot in enumerate(("on", "off")):
            tone = tones[j]
            gs = row[foot][0] if row[foot] else [R.tint(g, dark) for g in row["on"][0]]
            own = tone[i] if row[foot] else tones[0][i] + dark
            near = [t for t in (tone[i - 1] if i else None, tone[i + 1] if i + 1 < len(tone) else None) if t is not None]
            if near:                                # neighbours of other recordings must not jump in colour
                gs = [R.tint(g, np.clip(0.5 * (np.mean(near, 0) - own), -7, 7)) for g in gs]
            x, fit, exact = R.loop(gs, rpm, seed=i * 2 + j)
            x = R.high(x, 32)
            x *= min(LOUD / R.heard(x), 0.95 / np.abs(x).max())
            R.save(out, "engine", f"{file}_{foot}", x, looped=True)
            notes.append(f"{rpm} {foot}: {row[foot][2] if row[foot] else 'made darker'} pieces, fit {fit:.2f}, peak {np.abs(x).max():.2f}")
        index.append({"file": file, "rpm": round(exact, 3)})
    return name, index, notes


def engines(rec, out):
    with multiprocessing.Pool(3) as p:
        done = p.starmap(engine, [(rec, out, n) for n in ENGINES])
    for n, _, notes in done:
        print(n, *notes, sep="\n   ")
    with open(os.path.join(out, "engine", "loops.json"), "w") as fh:
        json.dump({n: i for n, i, _ in done}, fh, indent=1)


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
    ("car", "pop", [("bmz77UUEUqc", 1.4, 6.6, 6), ("Yl62vgh8DKM", 77.5, 80.9, 5)], 0.13, 0.85, {"apart": 0.12, "high": 90, "sharp": 1}),
    ("car", "shift", [("cars-interior-off-s0557", 0, 2.2, 3)], 0.16, 0.7, {"dark": (900, 5)}),
    ("world", "bird_robin", [("robin-1-s1667", 0, 30, 1), ("robin-3-s1669", 0, 30, 1)], 4.0, 0.7, {"whole": 4.0}),
    ("world", "bird_blackcap", [("eurasian-blackcap-1-s3466", 0, 30, 1), ("eurasian-blackcap-4-s3469", 0, 30, 1)], 5.0, 0.7, {"whole": 5.0}),
    ("world", "bird_blackbird", [("common-blackbird-12-s3485", 0, 9, 1), ("common-blackbird-2-s3475", 0, 9, 1), ("common-blackbird-20-s3493", 0, 9, 1),
                                 ("common-blackbird-5-s3478", 0, 9, 1)], 4.0, 0.7, {"whole": 4.0}),
    ("world", "bird_crow", [("carrion-crow-1-s3461", 0, 2, 1), ("carrion-crow-3-s3463", 0, 3, 1)], 3.0, 0.7, {"whole": 3.0}),
    ("world", "bird_owl", [("tawny-owl-1-s1763", 0, 8.5, 1), ("tawny-owl-3-s3459", 0, 2, 1)], 8.5, 0.6, {"whole": 8.5}),
    ("world", "bell_cows", [("flock-sheep-and-cows-s3220", 36, 45, 1), ("flock-sheep-and-cows-s3220", 48.5, 57.5, 1)], 9.0, 0.7, {"whole": 9.0, "high": 300}),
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
    x = R.high(R.load(rec, "cars-interior-off-s0557", 3.15, 4.75), 40)
    R.save(out, "car", "starter", R.fade(x * 0.8 / np.abs(x).max(), 0.01, 0.5))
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


def main():
    a = argparse.ArgumentParser()
    a.add_argument("recordings")
    a.add_argument("out", nargs="?", default=HERE)
    a.add_argument("--only", choices=["engine", "car", "world", "menu"])
    a = a.parse_args()
    for k, f in (("engine", engines), ("car", car), ("world", world), ("menu", menu)):
        if a.only in (None, k):
            print(k)
            f(a.recordings, a.out)


if __name__ == "__main__":
    main()
