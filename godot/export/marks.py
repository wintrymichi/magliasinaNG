#!/usr/bin/env python3
"""Tells every wall of an exported zone where its foot and its top are: the array `marks` of the wall materials (FORMAT.md), two bytes
that the pack puts where a vertex had room, so they cost no memory. The game draws damp and splashes at the foot and dirt under the eaves
with it (shaders/house.gdshaderinc).

    python marks.py ZONE_FOLDER

Reads the finished triangles: a wall is what lies in one plane."""
import glob, hashlib, json, os, sys
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tdm                                                                       # noqa: E402

WALLS = ("bld_plaster", "bld_plaster_fine", "bld_plaster_trowel", "bld_plaster_old", "bld_stone", "bld_stone_dry", "bld_ashlar", "bld_brick", "bld_panel", "bld_plinth", "mp_auto_plaster")
OUT = 0.4               # m in front of the wall where the ground is asked
NEAR = 0.3              # m along the wall: the corner at the foot is not always right below the one at the top


class Ground:
    def __init__(self, folder, man):
        self.f, self.m, self.t = folder, man, {}

    def height(self, tx, ty, x, z):
        """x east, z south from the corner of tile tx, ty (z goes from 0 to -384 in it)"""
        n = -z
        i, j = np.floor(x / 384).astype(int), np.floor(n / 384).astype(int)
        out = np.full(len(x), np.nan)
        for a, b in set(zip(i.tolist(), j.tolist())):
            k = (i == a) & (j == b)
            key = f"{tx + a}_{ty + b}"
            if key not in self.t:
                p = os.path.join(self.f, "terrain", key + ".bin")
                self.t[key] = np.frombuffer(open(p, "rb").read()[:257 * 257 * 2], "<u2").reshape(257, 257) if os.path.exists(p) else None
            if self.t[key] is None:
                continue
            h = self.m["z0"] + self.t[key] / 65535 * self.m["max_height"]
            u, v = (x[k] - a * 384) / 1.5, (n[k] - b * 384) / 1.5
            p, q = np.clip(u.astype(int), 0, 255), np.clip(v.astype(int), 0, 255)
            f, g = u - p, v - q
            out[k] = (h[q, p] * (1 - f) + h[q, p + 1] * f) * (1 - g) + (h[q + 1, p] * (1 - f) + h[q + 1, p + 1] * f) * g
        return out


def tops(P, F, N):
    """for each vertex the height of the top of its wall straight above it; walls are what lies in one plane, joined or not"""
    n, t = len(P), len(F)
    nm = N[F[:, 0]]
    turn = np.round(np.degrees(np.arctan2(nm[:, 2], nm[:, 0])) / 2) % 180
    off = np.einsum("ij,ij->i", nm, P[F[:, 0]])
    ids = [np.unique(np.c_[turn, np.floor(off / 0.2 + k)], axis=0, return_inverse=True)[1].ravel() for k in (0, 0.5)]
    a, b = ids[0] + t, ids[1] + t + ids[0].max() + 1              # two rows of drawers, so that none cuts a plane in two
    m = b.max() + 1
    lab = connected_components(coo_matrix((np.ones(2 * t), (np.r_[np.arange(t), np.arange(t)], np.r_[a, b])), shape=(m, m)), directed=False)[1]
    top = P[:, 1].copy()
    lf = lab[:t]
    order = np.argsort(lf, kind="stable")
    cut = np.r_[0, np.flatnonzero(np.diff(lf[order])) + 1, len(order)]
    for a, b in zip(cut[:-1], cut[1:]):
        t = F[order[a:b]]
        v = np.unique(t)
        nm = N[t[0, 0]]
        along = np.array([-nm[2], 0, nm[0]])
        u = P @ along if n < 4000 else None
        U = lambda ix: u[ix] if u is not None else P[ix] @ along                 # noqa: E731
        ed = np.unique(np.sort(np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), 1), axis=0)
        ua, ub, ya, yb = U(ed[:, 0]), U(ed[:, 1]), P[ed[:, 0], 1], P[ed[:, 1], 1]
        for x, i in zip(U(v), v):
            k = (np.minimum(ua, ub) <= x + NEAR) & (np.maximum(ua, ub) >= x - NEAR)
            d = ub[k] - ua[k]
            f = np.where(np.abs(d) > 0.02, np.clip((x - ua[k]) / np.where(np.abs(d) > 0.02, d, 1), 0, 1), 0.0)
            y = np.where(np.abs(d) > 0.02, ya[k] + (yb[k] - ya[k]) * f, np.maximum(ya[k], yb[k]))
            top[i] = max(top[i], y.max())
    return top


def main():
    folder = sys.argv[1]
    man = json.load(open(os.path.join(folder, "manifest.json")))
    mats = json.load(open(os.path.join(folder, "materials.json")))
    names = {m for m in mats if m.split("__")[0] in WALLS or m.startswith(("bld_brick_", "bld_panel_"))
             or m.startswith(("mp_wall_stone", "mp_wall_concrete")) and not m.split("__")[0].endswith("_top")}         # the walls along the roads too
    ground, at = Ground(folder, man), {}
    for f in glob.glob(os.path.join(folder, "tiles", "*.json")):
        t = tuple(map(int, os.path.basename(f)[:-5].split("_")))
        for o in json.load(open(f)).get("objects", []):
            if "mesh" in o and "q" not in o:
                at.setdefault(o["mesh"], (t, np.array(o["p"])))
    done = walls = 0
    for mesh, ((tx, ty), at_p) in at.items():
        path = os.path.join(folder, "mesh", mesh + ".tdm")
        if "build" not in mesh and "walls" not in mesh or not os.path.exists(path):
            continue
        lods = tdm.decode(open(path, "rb").read())
        lods = lods["lods"] if isinstance(lods, dict) else lods
        hit = False
        for lod in lods:
            for s in lod["surfaces"]:
                if s["material"] not in names:
                    continue
                P, N = np.asarray(s["pos"], float), np.asarray(s["normal"], float)
                F = np.asarray(s["index"]).reshape(-1, 3)
                g = ground.height(tx, ty, P[:, 0] + at_p[0] + N[:, 0] * OUT, P[:, 2] + at_p[2] + N[:, 2] * OUT)
                foot = P[:, 1] + at_p[1] - np.nan_to_num(g)
                top = tops(P, F, N)
                high = np.full(len(P), -1e9)
                np.maximum.at(high, F.ravel(), np.repeat(P[:, 1][F].max(1), 3))
                lost = (top - P[:, 1] < 0.2) & (foot < 1.5) & (high - P[:, 1] > 2)      # a corner on the ground is never a top
                top[lost] = high[lost]
                m = np.zeros((len(P), 4), np.uint8)
                m[:, 2] = np.clip(np.round((foot + 4) * 8), 1, 255) * np.isfinite(g)
                m[:, 3] = np.clip(np.round((top - P[:, 1]) * 8), 0, 255)
                s["marks"] = m
                hit = True
                walls += len(F)
        if hit:
            b = tdm.encode(lods)
            os.remove(path)
            open(path, "wb").write(b)
            man["meshes"][mesh] = hashlib.sha256(b).hexdigest()
            done += 1
    json.dump(man, open(os.path.join(folder, "manifest.json"), "w"), separators=(",", ":"))
    print(done, "meshes,", walls, "triangles of wall marked")


if __name__ == "__main__":
    main()
