"""Plain meshes of our own that stand where the game's trees stand, until shared/asset_map.json names a free one: the same
height and crown width (beamng/dati/asset_bounds.json holds only numbers, nothing of the game's shapes)."""
import json
import os
import re

import numpy as np

import axes

BOUNDS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "beamng", "dati", "asset_bounds.json")
SKIP = re.compile(r"guardrail|rockface|^prop_|edge_|clump|tuft|skin_|bush|hedge")
CONIFER = re.compile(r"fir|cypress|spruce|larch|pine")
GREENS = {"gen_broadleaf": (0.27, 0.36, 0.15), "gen_conifer": (0.14, 0.24, 0.13), "gen_trunk": (0.30, 0.24, 0.18)}


def bounds():
    return {os.path.basename(k).rsplit(".", 1)[0]: v for k, v in json.load(open(BOUNDS)).items()}


def lathe(profile, material, sides=8):
    """A closed solid of revolution about z from its (radius, height) points, bottom to top; clockwise from outside."""
    ang = np.arange(sides) * 2 * np.pi / sides
    P = np.array([[r * np.cos(a), r * np.sin(a), h] for r, h in profile for a in ang])
    T = []
    for i in range(len(profile) - 1):
        for k in range(sides):
            a, b = i * sides + k, i * sides + (k + 1) % sides
            T += [[a, b + sides, b], [a, a + sides, b + sides]]
    T = np.array(T)
    n = np.cross(P[T[:, 2]] - P[T[:, 0]], P[T[:, 1]] - P[T[:, 0]])          # clockwise: the other way round
    keep = np.linalg.norm(n, axis=1) > 1e-9
    T, n = T[keep], n[keep]
    N = np.zeros_like(P)
    for c in range(3):
        np.add.at(N, T[:, c], n)
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
    return {"material": material, "pos": axes.vec(P), "normal": axes.vec(N), "index": T}


def tree(name, box):
    """Levels (tdm.encode) of the tree called name, or None when it is no tree or its size is not known."""
    b = box.get(name) or box.get(re.sub(r"^far_", "", name))
    if b is None or SKIP.search(name) or b[1][2] < 3:
        return None
    h, r = b[1][2], 0.8 * max(abs(v) for c in b for v in c[:2])
    if CONIFER.search(name):
        crown = lathe([(0, .1 * h), (r, .12 * h), (.45 * r, .6 * h), (0, h)], "gen_conifer")
    else:
        crown = lathe([(0, .22 * h), (.75 * r, .32 * h), (r, .55 * h), (.7 * r, .85 * h), (0, h)], "gen_broadleaf")
    trunk = lathe([(.02 * h, 0), (.012 * h, .4 * h)], "gen_trunk", 5)
    return [{"end_m": 0, "surfaces": [crown, trunk]}]
