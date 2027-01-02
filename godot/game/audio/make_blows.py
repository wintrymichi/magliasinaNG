#!/usr/bin/env python3
"""Cuts and lays together the sounds of crashes and of things that break (audio/blow_sound.gd) out of real recordings.

    python3 godot/game/audio/make_blows.py RECORDINGS OUT [--only kind...]

RECORDINGS: the files of the draft release godot-recordings-blows (source/fetch_blows.py). Needs numpy and ffmpeg. Nothing is
synthesised: each file is one recording or several, one over the other, as film sound is made. The old film effects (USC) have body but no
treble and some hiss, the new ones (Sonniss) have both, so they carry each sound.

A layer: recording, second where it starts, seconds, volume, and what is done to it: "at" s later than the first, "speed",
"high" / "low" Hz below / above which it gets quieter, "gate" for hiss,
"dies" s after which a long recording fades like a single blow. All files of a kind get the same loudness.
"""
import argparse
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import recordings as R

H, G = "high", "gate"
PEU10, PEU5, MERC, CHAS = "peugeot_106_dropped_10m", "peugeot_106_dropped_5m", "mercedes_benz_dropped", "Chassis_Impact_t36"
FOUR, NOENG, END, NOMOT = "Car_Crashes_four", "no_engine_noise_could", "sound_until_end", "no_motor_sound"
HOOD, CRUNCH, CABIN, WALL = "falling_on_car_hood_foley", "much_crunching", "Designed_t44", "Massive_Wall"

# kind: [folder, loudness, longest, [[layers of file 0], [layers of file 1]...]]
KINDS = {
    # ---- the car
    "car_crash": ["blows", 0.26, 3.0, [
        [(PEU10, 0.0, 2.2, 1, {}), (FOUR, 1.74, 2.6, .45, {}), ("Glass_Break_Pane", 0, 1.6, .22, {"at": .04})],
        [(PEU5, 0.02, 2.4, 1, {}), (NOENG, 4.52, 2.0, .4, {G: 1}), ("Large_Amount_of_Clinking", 0, 1.4, .2, {"at": .06})],
        [(CHAS, 3.12, 1.55, 1, {}), (FOUR, 12.81, 2.8, .55, {}), ("metal_debris_097", 0, 3, .3, {"at": .02})],
        [(MERC, 0.44, 1.9, 1, {}), (END, 9.39, 2.8, .5, {G: 1}), ("Lots_of_Large_Shards", 0, .9, .2, {"at": .05})],
        [(CHAS, 11.61, 2.1, 1, {}), (PEU10, 0.94, .8, .45, {"at": .33}), (NOMOT, 3.0, 2.6, .4, {G: 1})],
        [(CHAS, 23.72, 1.6, 1, {}), (PEU5, 0.73, 1.1, .5, {"at": .2}), ("Two_cars_crash_foley", 0.16, 2.6, .5, {G: 1})]]],
    "car_dent": ["blows", 0.19, 1.1, [
        [(HOOD, 20.23, .6, 1, {}), (CRUNCH, 1.34, .7, .35, {G: 1})],
        [(HOOD, 31.93, 1, 1, {}), (CRUNCH, 3.83, .8, .3, {G: 1})],
        [(FOUR, 15.68, .8, 1, {}), (CRUNCH, 6.88, .8, .3, {G: 1, "at": .01})],
        [("sideswiping_fender", 0.02, .8, 1, {}), (HOOD, 15.52, .8, .6, {})],
        [("sideswiping_fender", 1.16, .8, 1, {}), (PEU5, 1.83, .9, .3, {})],
        [(PEU10, 0.94, .8, 1, {}), ("Metal_Jolt_Rattle", 0.17, .9, .3, {})]]],
    "car_tap": ["blows", 0.13, 0.5, [
        [(HOOD, 22.25, .5, 1, {})], [(HOOD, 24.38, .4, 1, {})], [(HOOD, 34.54, .4, 1, {})], [(HOOD, 26.26, .5, 1, {})],
        [("EXT_Metal_Impact_Drop_01", 7.44, .5, 1, {})], [(HOOD, 36.09, .5, 1, {})]]],
    "car_weight": ["blows", 0.038, 0.9, [
        [("Woodshed", 3.2, .7, 1, {"low": 180})], [("Collapsed_Stone_House", 8.63, .4, 1, {"low": 180})],
        [("Eradicated_Tree", 11.05, .9, 1, {"low": 180})], [("Metal_Hit_Crash_199", 0, .8, 1, {"low": 200})]]],
    "car_bits": ["blows", 0.09, 2.6, [
        [("Pile_of_Scrap_Metal", 0.9, 2.2, 1, {H: 120})], [("objects_hitting_and_fall", 0.69, 2.4, 1, {G: 1, H: 120}), ("Glass_Crush_Debris", 10.17, 1.6, .2, {})],
        [("Hub_Cap_Rattle", 2.11, 1.7, 1, {H: 120})], [("Small_metal_and_glass", 0.63, 2.3, 1, {H: 120}), ("metal_clutter_10", 0.1, .7, .4, {"at": .5})],
        [("metal_debris_055", 1.3, 2.5, 1, {H: 120}), ("Large_Amount_of_Clinking", .2, 1.2, .2, {"at": .3})]]],
    "cabin_hit": ["blows", 0.13, 1.6, [[(CABIN, t, 1.6, 1, {})] for t in (0.97, 8.29, 16.87, 28.16, 36.68, 49.73)]],
    # ---- what was hit
    "hit_metal": ["car", 0.16, 1.1, [
        [("demolisher_metal_impact_002", 0.05, 1.1, 1, {})], [("Metal_Sheets_Sledgehammer", 0, 1.1, 1, {})], [("3maze_metal_hit_004", 0.16, 1, 1, {})],
        [("IMPACT_METAL_Short_Slam", 0.15, 1, 1, {})], [("Collins_Axe_Chains", 10.15, .5, 1, {}), ("pipe_drop_2", 0, 1, .4, {})]]],
    "hit_wood": ["car", 0.16, 0.9, [
        [("WoodenFence_Thud", 0.95, .4, 1, {}), ("Impacts_Hard_Short_Wobbly", 0, .6, .5, {})], [("impact_wood_debris_fall", 0.05, .9, 1, {})],
        [("Small_Wood_Pile_Smash", 0, .9, 1, {}), ("WoodenFence_Thud", 0.04, .4, .5, {})], [("hammers_debris_impact", 0.04, .8, 1, {})]]],
    "hit_stone": ["car", 0.16, 0.9, [
        [("SB_SOURCE_16", 0, .9, 1, {})], [("SB_SOURCE_61", 0, .9, 1, {})], [("RI_Source_53", 0, .8, 1, {})],
        [("RI_Source_92", 0, .8, 1, {}), ("bullet_impact_concrete", 0.02, .3, .25, {})], [("rock_impact_medium_26", 0.05, .8, 1, {})]]],
    "hit_glass": ["car", 0.12, 1.5, [
        [("Window_Small_Crack", 0, 1.1, 1, {})], [("glass_impact_break_002", 0, 1, 1, {})], [("glass_impact_break_small", 0, .6, 1, {}), ("Glass_Crush_Debris", 2.45, 1.2, .3, {"at": .05})],
        [("glass_impact_break_falling", 0, 1.4, 1, {})], [("Glass_Shards_Smash", 0, .9, 1, {})]]],
    "hit_leaves": ["car", 0.09, 0.8, [
        [("wood_crushing_branches", 0.22, .6, 1, {})], [("rummaging_through_compact", 0.35, .8, 1, {})], [("rummaging_through_compact", 1.1, .8, 1, {})],
        [("wood_crushing_branches", 0.22, .7, 1, {"speed": .8})]]],
    # ---- what breaks
    "metal_break": ["blows", 0.19, 2.2, [
        [("Metal_Shelf_Hit_02", 0.1, 2, 1, {}), ("Metal_Jolt_Rattle", 0.17, 1.4, .5, {})], [("steel_barrel_01", 0.1, 1.6, 1, {}), ("Sheets_Sledgehammer", 0, 1.5, .8, {})],
        [("factory_door_vibrating", 0, 2, .8, {}), ("demolisher_metal_impact", 0.05, 1, 1, {})], [("large_tank_01", 0, 1.8, 1, {}), ("pipe_drop_2", 0, 1, .5, {"at": .03})]]],
    "metal_bits": ["blows", 0.11, 2.4, [
        [("Metal_Rebar_Drop", 0.1, 2.3, 1, {})], [("pipe_drop_2", 0, 1, 1, {}), ("metal_clutter_10", 0.1, .7, .5, {"at": .35})],
        [("Iron_Steel_Drop_Concrete", 0.15, 2.3, 1, {})], [("Metal_Crash_Concrete_Sheet", 1.2, 1.7, 1, {})]]],
    "rail_break": ["blows", 0.24, 2.8, [
        [("Metal_Crash_Concrete_Sheet", 0, 2.8, 1, {}), ("Metal_Shelf_Hit_02", 0.1, 2, .6, {}), (CHAS, 3.12, 1.2, .5, {})],
        [("metal_debris_097", 0, 2.8, 1, {}), ("Sheets_Sledgehammer", 0, 1.5, .8, {}), ("Metal_Rebar_Drop", 0.1, 2.4, .4, {"at": .15})],
        [("large_tank_01", 0, 2.5, .8, {}), ("Large_hard_metal_crash", 0.1, 1.2, .6, {G: 1}), ("Iron_Steel_Drop_Concrete", 0.15, 2.5, .6, {"at": .1})]]],
    "wood_break": ["blows", 0.2, 1.8, [
        [("Destruction_Wooden_2", 0.46, 1.2, 1, {}), ("WoodenFence_Thud", 0.95, .4, .7, {})],
        [("wood_breaking_cracking", 0.28, 1, 1, {}), ("wood_falling_log", 0, .3, .8, {}), ("impact_wood_debris_fall", .05, 1, .5, {"at": .15})],
        [("Small_Wood_Pile_Smash", 0, 1.3, 1, {}), ("wood_breaking_cracking", 0.28, 1, .7, {"speed": .85})],
        [("hammers_debris_impact", 0.04, 1.8, .8, {H: 150}), ("Destruction_Wooden_2", 0.45, 1.2, .8, {"at": .02, "speed": .9})],
        [("scrap_wood_falling", 1.5, 1.1, 1, {"at": .06}), ("wood_breaking_cracking", 0.28, .8, .9, {"speed": .75}), ("WoodenFence_Thud", 0.04, .4, .8, {})]]],
    "tree_fall": ["blows", 0.2, 3.2, [
        [("Eradicated_Tree", 11.05, 1, 1, {}), ("rummaging_through_compact", 0.3, 3, .6, {}), ("Christmas_Tree_Crash", 0.91, 2.6, .5, {G: 1})],
        [("Woodshed", 3.2, .7, 1, {}), ("rummaging_through_compact", 0.3, 3, .6, {"speed": .85}), ("Tree_Crashes", 1.09, 2.8, .5, {G: 1}), ("wood_breaking_cracking", 0.28, 1, .5, {"speed": .8})],
        [("Eradicated_Tree", 5.35, 1.4, 1, {}), ("wood_crushing_branches", 0.1, .7, .6, {"speed": .7}), ("rummaging_through_compact", 1, 2.4, .5, {"at": .2}), ("Christmas_Tree_Crash", 5.04, 2.6, .5, {G: 1})]]],
    "hedge_break": ["blows", 0.11, 1.8, [
        [("rummaging_through_compact", 0.3, 1.8, 1, {})], [("wood_crushing_branches", 0.1, .7, .8, {"speed": .8}), ("rummaging_through_compact", 1.1, 1.6, .8, {"at": .1})],
        [("rummaging_through_compact", 0.5, 1.8, 1, {"speed": .85}), ("wood_crushing_branches", 0.1, .7, .6, {"at": .05})]]],
    "wall_break": ["blows", 0.24, 4.0, [
        [(WALL, 3.57, 4, 1, {H: 45, "dies": 0.9}), ("SB_DESIGNED_IMPACT_48", 0, 2.2, .7, {})], [(WALL, 15.07, 4, 1, {H: 45, "dies": 0.9}), ("RI_Designed_19", 0, 2.2, .7, {})],
        [(WALL, 29.0, 4, 1, {H: 45, "dies": 0.9}), ("SB_DESIGNED_IMPACT_116", 0, 3, .6, {})], [(WALL, 43.81, 4, 1, {H: 45, "dies": 0.9}), ("rubble_glass_010", 0.05, 2.5, .7, {})],
        [(WALL, 51.53, 4, 1, {H: 45, "dies": 0.9}), ("RI_Designed_7", 0, 1.5, .8, {}), ("building_collapse_debris_falling_rock_rubble_008", 0, 3.5, .4, {"dies": 1.0})]]],
    "rubble": ["blows", 0.11, 3.2, [
        [("debris_falling_rock_dust", 0.1, 2.4, 1, {H: 80})], [("building_collapse_debris_falling_rock_008", 1.6, 3.2, 1, {H: 80})], [("ROCKS_Falling_Heavy_Dusty", 2.07, 3.2, 1, {H: 80})],
        [("rock_tumble_down", 2.2, 3, 1, {H: 80})], [("Roof_Tile_Cracking", 16.73, 2.5, 1, {H: 80}), ("Crushed_Rock_DROP_Thick_Mono", 1.53, 2.6, .6, {"at": .1})]]],
    "plaster_break": ["blows", 0.17, 1.5, [
        [("debris_impact_glass_short", 0, .8, .6, {}), ("SB_SOURCE_16", 0, 1.4, 1, {})], [("Smashing_a_ceramics_tile", 0, 1.4, .7, {}), ("Hit_Rock_into_Gravel", 0.1, .9, 1, {})],
        [("Brick_bricks_shuffle", 0.6, 1, 1, {}), ("RI_Source_92", 0, 1, .7, {})], [("Roof_Tile_DROP", 7.73, .6, .6, {}), ("Hit_Rock_Debris_RBD", 0.1, 1.4, 1, {})]]],
    "pane_break": ["blows", 0.17, 2.6, [
        [("Glass_Break_Pane", 0, 2.1, 1, {}), ("glass_impact_break_002", 0, 1, .6, {})], [("Plate_Glass_Thick", 0.47, 2.2, 1, {}), ("Glass_Shards_Smash", 0, .9, .5, {"at": .02})],
        [("Window_Small_Break", 0, 1.4, 1, {}), ("glass_breaking_many", 34.8, 2.2, .5, {"at": .03})], [("glass_impact_break_falling", 0, 1.4, 1, {}), ("Glass_Break_Pane", 0, 2.1, .6, {"speed": .88})]]],
    "glass_bits": ["blows", 0.07, 2.2, [
        [("Glass_Crush_Debris", 2.45, 2, 1, {})], [("Glass_Crush_Debris", 12.12, 2.2, 1, {})], [("BeerBottle", 0.5, 2, 1, {H: 300})],
        [("ChampagneBottle", 0.45, 1.8, 1, {})]]],
}
# loops: kind: [folder, loudness, mix, [(recording, from, to)], what is done]
LOOPS = {
    # the car along a rail or another car: sheet metal on sheet metal, and the low groan of a frame that is dragged
    "scrape": ["car", 0.11, 0.35, [("Metal_Scrape_Medium", 0.98, 3.4), ("metal_grinding_013", 0.6, 2.9), ("Metal_Scrape_Medium", 12.5, 15.5)], ("steel_frame_dragged", 15.5, 22.5, .5)],
    # along a wall
    "scrape_stone": ["car", 0.09, 0.35, [("Scree_Rock", 1.0, 6.2)], ("steel_frame_dragged", 32.0, 38.0, .5)],
}


def gate(x):
    """Hiss of the old recordings: what is far below the loudest part gets quieter still."""
    n = int(0.03 * R.FS)
    e = np.sqrt(np.convolve(x ** 2, np.ones(n) / n, "same"))
    top = np.sort(e)[-len(e) // 50:].mean()
    g = np.clip(e / (top * 0.12), 0, 1) ** 1.5
    return x * np.convolve(g, np.hanning(n) / np.hanning(n).sum(), "same")


def piece(rec, name, at, secs, how):
    k = how.get("speed", 1.0)
    x = R.load(rec, name, max(0.0, at - 0.004), at + secs * k + 0.05)
    x = R.high(x, how.get("high", 30))
    if "low" in how:
        x = R.tint(x, -9.0 * np.maximum(np.log2(R.MID / how["low"]), 0))
    if k != 1.0:
        x = R.speed(x, k)
    if "gate" in how:
        x = gate(x)
    x = x[:int(secs * R.FS)]
    if "dies" in how:
        x = x * np.exp(-np.maximum(np.arange(len(x)) / R.FS - how["dies"], 0) / 0.9)
    x = R.fade(x, 0.0015, min(0.35 * secs, 0.6))
    return x / np.abs(x).max()


def loudest(x, secs=0.3):
    """The loudness of the loudest stretch, as the ear weighs it."""
    n = int(secs * R.FS)
    x = np.pad(x, (0, max(0, n - len(x))))
    return max(R.heard(x[i:i + n]) for i in range(0, max(1, len(x) - n + 1), n // 3))


def lay(rec, layers, longest):
    parts = [(int(how.get("at", 0) * R.FS), g * piece(rec, n, at, s, how)) for n, at, s, g, how in layers]
    x = np.zeros(max(i + len(p) for i, p in parts))
    for i, p in parts:
        x[i:i + len(p)] += p
    return R.one(x, longest, 0.004)


def loop(rec, parts, over, mix):
    x = R.chain([R.steady(R.high(R.load(rec, n, a, b), 60), 0.25, 4) for n, a, b in parts], mix)
    n, a, b, g = over
    y = R.chain([R.steady(R.high(R.load(rec, n, a, b), 60), 0.25, 4)], mix)
    return x / x.std() + g * np.resize(y / y.std(), len(x)) if len(y) >= len(x) else x / x.std()


def main():
    a = argparse.ArgumentParser()
    a.add_argument("recordings")
    a.add_argument("out")
    a.add_argument("--only", nargs="*")
    a = a.parse_args()
    for kind, (folder, level, longest, files) in KINDS.items():
        if a.only and kind not in a.only:
            continue
        says = []
        for i, layers in enumerate(files):
            x = lay(a.recordings, layers, longest)
            x = x * level / loudest(x)
            # a blow's first peak is many times its body: rounded, as a film mixer does, or the body could not be loud
            top = np.abs(x).max()
            x = np.tanh(x * 1.0) if top > 0.6 else x
            R.save(a.out, folder, f"{kind}_{i}", x, q=5)
            says.append(f"{len(x) / R.FS:.1f}s/{top:.1f}")
        print(f"{kind:14}", *says)
    for kind, (folder, level, mix, parts, over) in LOOPS.items():
        if a.only and kind not in a.only:
            continue
        x = loop(a.recordings, parts, over, mix)
        x = x * level / R.heard(x)
        R.save(a.out, folder, kind, x, looped=True, q=5)
        print(f"{kind:14} {len(x) / R.FS:.1f}s/{np.abs(x).max():.1f}")


if __name__ == "__main__":
    main()
