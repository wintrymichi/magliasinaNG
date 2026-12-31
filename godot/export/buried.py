"""How much of the drawn roads, tracks and roofs lies under the ground, in m2: to compare a zone before and after a step.

    python godot/export/buried.py --src ZONE [--src BASE] --zone ti_1_0

The middle of every triangle that looks up, of the finest level, against the ground of the streaming level's blocks. Tunnels are left out."""
import argparse
import collections
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "..", "beamng", "ticino")]
import cdae_cut  # noqa: E402
import collision  # noqa: E402
import export_zone  # noqa: E402

KINDS = (("tunnel", None), ("rail", "tracks"), ("road", "roads"), ("sidewalk", "roads"), ("building", "roofs"))
DEEP = {"roads": 0.03, "tracks": 0.05, "roofs": 0.3}


def kind(group, shape):
    s = (group + "/" + os.path.basename(shape)).lower()
    return next((v for k, v in KINDS if k in s), None)


def measure(src, zone, places=0):
    """places: that many squares of 20 m with the most of it, as [m2, x, y, height] in the level's axes."""
    spots = {}
    S = src.stream
    sq, step = S["square"], S["maxHeight"] / 65535
    under, whole, worst = collections.Counter(), collections.Counter(), collections.Counter()
    cache = {}
    for cx, cy in export_zone.zone_tiles(S, zone):
        for o in src.json(export_zone.LEVEL + f"tiles/o_{cx}_{cy}.json", []):
            shape = o.get("shapeName") or ""
            k = kind(o.get("g", ""), shape)
            if k is None or not shape.endswith(".cdae") or cdae_cut.is_col_name(shape):
                continue
            if shape not in cache:
                cache[shape] = cdae_cut.read_top(src.need(shape.lstrip("/")))[:2]
            P, T = cache[shape]
            if P is None or not len(T):
                continue
            q = o.get("rotationMatrix") or o.get("q")
            R = None if not q else (np.array(q, float).reshape(3, 3).T if len(q) == 9 else collision.quat_matrix(q))
            W = cdae_cut.world(P, o.get("position") or o.get("p") or [0, 0, 0], R, o.get("scale"))[T]
            n = np.cross(W[:, 1] - W[:, 0], W[:, 2] - W[:, 0])
            a = np.linalg.norm(n, axis=1) / 2
            up = (n[:, 2] > (0.3 if k == "roofs" else 0.7) * 2 * a) & (a > 0)
            c, a = W[up].mean(1), a[up]
            gx, gy = (c[:, 0] - S["origin"][0]) / sq, (c[:, 1] - S["origin"][1]) / sq
            B = S["block"]
            bx, by = np.floor(gx / B).astype(int), np.floor(gy / B).astype(int)
            for b in set(zip(bx.tolist(), by.tolist())):
                block = src.block(*b)
                if block is None:
                    continue
                m = (bx == b[0]) & (by == b[1])
                x, y = np.minimum(gx[m] - b[0] * B, B - 1.001), np.minimum(gy[m] - b[1] * B, B - 1.001)
                i, j = x.astype(int), y.astype(int)
                fx, fy, H = x - i, y - j, block[0]
                h = S["z0"] + step * ((H[j, i] * (1 - fx) + H[j, i + 1] * fx) * (1 - fy) + (H[j + 1, i] * (1 - fx) + H[j + 1, i + 1] * fx) * fy)
                hole = block[1][j, i] == 255
                d = np.where(hole, -1, h - c[m][:, 2])
                under[k] += float(a[m][d > DEEP[k]].sum())
                whole[k] += float(a[m].sum())
                if places and k != "roofs":
                    for (px, py, pz), w in zip(c[m][d > DEEP[k]], (a[m] * np.minimum(d, 1))[d > DEEP[k]]):
                        q = spots.setdefault((k, int(px // 20), int(py // 20)), [0, px, py, pz])
                        q[0] += w
                if k != "roofs":
                    worst[k + " over 30 cm"] += float(a[m][d > 0.3].sum())
    worse = sorted(([k, *(round(float(x), 1) for x in v)] for (k, _, _), v in spots.items()), key=lambda r: -r[1])[:places]
    return {**({"places": worse} if places else {}), **{k: round(v) for k, v in under.items()}, **{k: round(v) for k, v in worst.items()}, "of": {k: round(v) for k, v in whole.items()}}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--src", action="append", required=True)
    ap.add_argument("--zone", required=True)
    ap.add_argument("--places", type=int, default=0, help="the worst places too, this many")
    a = ap.parse_args()
    print(json.dumps({a.zone: measure(export_zone.Source(a.src), a.zone, a.places)}))
