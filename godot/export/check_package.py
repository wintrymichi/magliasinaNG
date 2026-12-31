"""Checks a package against the level it was made from. Exit 1 when something does not agree.

    python check_package.py <package> --src <folder> [--src ...]

- terrain: every sample of every tile is the source block's; the edge of a tile is its neighbour's first row or column;
- objects: each one of the source is in the package, or counted among the things left out; no name twice;
- places: the corners of the source's collision cells (written by other code, in world centimetres) lie on what is drawn.
  Only the ground types the wheels drive on: collision.py keeps those exact, the others are simplified."""
import argparse
import collections
import json
import os
import sys

import numpy as np
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "..", "beamng", "ticino")]
import axes  # noqa: E402
import collision  # noqa: E402
import export_zone  # noqa: E402
import tdm  # noqa: E402

EXACT = ("ASPHALT", "COBBLESTONE", "GRAVEL")
SIDE_M = 0.5        # the sides of a road go this far down under its edge in the collision; they are not drawn
NEAR_M = 0.02       # the cells are in cm, their corners welded to 1 mm


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("package")
    ap.add_argument("--src", action="append", required=True)
    a = ap.parse_args()
    src, bad = export_zone.Source(a.src), []

    def load(name):
        with open(os.path.join(a.package, name), "rb") as f:
            return f.read()

    man = json.loads(load("manifest.json"))
    tiles = [tuple(int(v) for v in k.split("_")) for k in man["tiles"]]
    n, step = man["tile_samples"], man["max_height"] / 65535
    H, ids, points, meshes = {}, collections.Counter(), [], {}
    n_src = n_out = 0
    for cx, cy in tiles:
        b = load(f"terrain/{cx}_{cy}.bin")
        H[(cx, cy)] = np.frombuffer(b, "<u2", (n + 1) ** 2).reshape(n + 1, n + 1).astype(int)
        lay = np.frombuffer(b, "u1", n * n, 2 * (n + 1) ** 2).reshape(n, n)
        B = src.stream["block"]
        h0, l0 = src.block(cx * n // B, cy * n // B)
        s = np.s_[cy * n % B:cy * n % B + n, cx * n % B:cx * n % B + n]
        if (H[(cx, cy)][:n, :n] != h0[s]).any() or (lay != l0[s]).any():
            bad.append(f"terrain of {cx}_{cy} is not the source's")
        t = json.loads(load(f"tiles/{cx}_{cy}.json"))
        n_src += len(src.json(export_zone.LEVEL + f"tiles/o_{cx}_{cy}.json", [])) + len(src.json(export_zone.LEVEL + f"tiles/t_{cx}_{cy}.trees.json", []))
        gen = sum(o["group"] == "water" for o in t["objects"])
        n_out += len(t["objects"]) - gen + len(t["lights"]) + sum(len(i["xf"]) for i in t["instances"])
        ids.update([o["id"] for o in t["objects"] + t["lights"]] + [i for g in t["instances"] for i in g.get("ids", [])])
        anchor = np.array([man["origin"][0] + cx * man["tile_m"], 0, -(man["origin"][1] + cy * man["tile_m"])])
        for o in t["objects"]:
            if o["mesh"] not in meshes:
                m = tdm.decode(load(f"mesh/{o['mesh']}.tdm"))
                meshes[o["mesh"]] = np.concatenate([s["pos"] for s in m["lods"][0]["surfaces"]] or [np.zeros((0, 3))]).astype(float)
            points.append(meshes[o["mesh"]] * o.get("s", [1, 1, 1]) @ axes.quat_mat(o.get("q", [0, 0, 0, 1])).T + o["p"] + anchor)
    for (cx, cy), h in H.items():
        e, nn = H.get((cx + 1, cy)), H.get((cx, cy + 1))
        if e is not None and (h[:, n] != e[:, 0]).any() or nn is not None and (h[n] != nn[0]).any():
            bad.append(f"seam beside {cx}_{cy}")
    away = []
    for key in man["far"]["ground"].get("0", []):           # the far ground stands on the ground: its corners inside the skirt
        cx, cy = (int(v) for v in key.split("_"))
        P = tdm.decode(load(f"mesh/far.ground.0.{key}.tdm"))["lods"][0]["surfaces"][0]["pos"].astype(float)
        c, r = np.round(P[:, 0] / man["square"]).astype(int), np.round(-P[:, 2] / man["square"]).astype(int)
        inside = (c > 0) & (c < n) & (r > 0) & (r < n)
        away.append(np.abs(man["z0"] + H[(cx, cy)][r[inside], c[inside]] * step - P[inside, 1]))
    if away:
        away = np.concatenate(away)
        print(f"far ground: {len(away)} corners, {np.median(away) * 100:.0f} cm (median) and {np.percentile(away, 99):.2f} m (99 %) from the ground")
        if np.median(away) > 0.5:
            bad.append("the far ground does not stand on the ground")
    left = sum(man["skipped"].values())
    if n_src != n_out + left:
        bad.append(f"{n_src} things in the source, {n_out} in the package and {left} left out")
    twice = [k for k, c in ids.items() if c > 1]
    if twice:
        bad.append(f"{len(twice)} names twice, e.g. {twice[:3]}")
    far, tree, exact = [np.zeros((0, 4))], cKDTree(np.concatenate(points or [np.zeros((0, 3))])), {man["ground_types"].index(g) for g in EXACT if g in man["ground_types"]}
    sides = 0
    for k in man["col"]:
        i, j = (int(v) for v in k[2:].split("_"))
        x0, y0 = man["origin"][0] + i * man["col_cell_m"], man["origin"][1] + j * man["col_cell_m"]
        P = [p for g, p, _ in collision.read_cell(load(f"col/{k}.bin"), x0, y0) if g in exact]
        if P:
            P = axes.vec(np.concatenate(P))
            d = tree.query(P)[0]
            away = d > NEAR_M
            side = np.flatnonzero(away)[tree.query(P[away] + [0, SIDE_M, 0])[0] <= NEAR_M]
            sides += len(side)
            d[side] = 0
            far.append(np.column_stack([d, P]))
    far = np.concatenate(far)
    off = far[far[:, 0] > NEAR_M]
    print(f"{len(tiles)} tiles: {n_src} things in the source = {n_out} in the package + {left} left out; {len(ids)} names; height step {step * 100:.1f} cm")
    print(f"collision corners on what is drawn: {len(far) - len(off)} of {len(far)} within {NEAR_M * 100:.0f} cm ({100 - 100 * len(off) / max(len(far), 1):.2f} %), "
          f"median {np.median(far[:, 0]) * 1000 if len(far) else 0:.1f} mm; {sides} of them at the foot of a road's side")
    if len(off) > 0.02 * len(far):
        bad.append("collision and drawing do not agree; e.g. (distance, x, y, z) %s" % np.round(off[:: max(1, len(off) // 5)][:5], 2).tolist())
    for b in bad:
        print("WRONG:", b)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
