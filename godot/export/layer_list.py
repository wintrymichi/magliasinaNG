#!/usr/bin/env python3
"""The pictures that most zones use, each with its place in the texture arrays all zones share: godot/game/tools/layers.json.

    python godot/export/layer_list.py <names.json> <exported zone folder>...

names.json: {zone: [names of its materials]}, of all zones; a picture counts for as many zones as have a material with it.
The folders give the pictures of the materials (one big zone has nearly all). A picture keeps the place it has: new ones go
to the end, one that is gone leaves its place empty.

The sets: a colour of opaque things, t colour with transparency, n normal, o orm; 1 pictures up to 1024, 2 up to 2048.
A picture is told by its file's name without the hash of its content, so a new version of it takes the same place.
"""
import collections
import json
import os
import re
import sys

from PIL import Image

ZONES = 25                     # as many zones have to use a picture (the arrays lie in the graphics memory in every place)
SETS = ("a1", "a2", "t1", "t2", "n1", "n2", "o1", "o2")
APART = re.compile(r"^(free_|tc_|ter_)|(^|_)water(_|$)")      # drawn with shaders of their own (build_pack.gd: APART)
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "game", "tools", "layers.json")


def stem(picture):
    return re.sub(r"_[0-9a-f]{8}$", "", os.path.splitext(os.path.basename(picture))[0])


def main(names, *folders):
    with open(names) as f:
        zones = json.load(f)
    count = collections.Counter(n for z in zones.values() for n in set(z))
    uses, files = collections.Counter(), collections.defaultdict(set)
    for folder in folders:
        with open(os.path.join(folder, "materials.json")) as f:
            mats = json.load(f)
        for name, m in mats.items():
            for k in ("albedo", "normal", "orm"):
                if APART.search(name) or not m.get(k):
                    continue
                side = max(Image.open(os.path.join(folder, m[k])).size)
                if side > 2048:
                    continue
                s = ("a" if m["alpha"] == "opaque" else "t") if k == "albedo" else k[0]
                key = s + ("1" if side <= 1024 else "2"), stem(m[k])
                uses[key] = max(uses[key], count[name])
                files[key].add(os.path.basename(m[k]))
    have = {s: [] for s in SETS}
    if os.path.exists(OUT):
        with open(OUT) as f:
            have.update(json.load(f))
    # two pictures of one name could not be told apart
    for s, n in sorted((k for k, c in uses.items() if c >= ZONES and len(files[k]) == 1), key=lambda k: (-uses[k], k)):
        if n not in have[s]:
            have[s].append(n)
    with open(OUT, "w", newline="\n") as f:
        json.dump(have, f, indent=1)
        f.write("\n")
    print({s: len(v) for s, v in have.items()})


if __name__ == "__main__":
    main(*sys.argv[1:])
