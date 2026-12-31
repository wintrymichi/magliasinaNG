"""What Via Zurigo at Lugano shares (2026-12-30, michi: "Puoi modellare manualmente la via zurigo? fino al tunnel compreso"; steps "via_zurigo" and
"via_zurigo_tunnel"): the frame, the survey data, the road's line, pieces that follow the ground.

The place: u = level x - 6200 (east), v = level y - 2000 (north), z absolute.
"""
import json
import os
import re

import airolo_kit as ak
import bng
import cadenazzo_kit as cz
import cdae
import numpy as np
import optimize_level
import shapely
import swap_buildings
from gottardo_kit import METAL
from stazioni_kit import Side

ZURIGO = ak.Paese((6200.0, 2000.0), "via_zurigo_case.json")
uv = ZURIGO.uv
IRON, GREY = (50, 52, 54), (112, 116, 118)


def along(pts, step):
    """The points of a line every `step` metres or a little less, its corners kept."""
    out = []
    for a, b in zip(pts[:-1], pts[1:]):
        n = max(1, int(np.ceil(np.hypot(b[0] - a[0], b[1] - a[1]) / step)))
        out += [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(n)]
    return [*out, tuple(pts[-1])]


def railing(m, d, pts, z, h=1.0, col=GREY, bay=2.0, bars=0.14):
    """The city's railing: posts, a top and a foot rail that follow the ground, thin upright bars. z(u, v): the ground; solid as one thin plate per bay."""
    P = along(pts, bay)
    Z = [z(*p) for p in P]
    for (a, za), (b, zb) in zip(zip(P[:-1], Z[:-1]), zip(P[1:], Z[1:])):
        s = Side(a, b)
        at = lambda x, za=za, zb=zb, s=s: za + (zb - za) * x / s.L
        band = lambda x0, x1, lo, hi: shapely.Polygon([(x0, at(x0) + lo), (x1, at(x1) + lo), (x1, at(x1) + hi), (x0, at(x0) + hi)])
        s.plate(m, band(-0.03, 0.03, -0.2, h), col, -0.03, 0.03, METAL)
        s.plate(m, band(0, s.L, h - 0.05, h), col, -0.03, 0.03, METAL)
        s.plate(d, band(0, s.L, 0.1, 0.14), col, -0.015, 0.015, METAL)
        n = max(1, round(s.L / bars))
        for q, r in ((1, s), (-1, Side(s.b, s.a))):
            r.panel(d, METAL, shapely.unary_union([band(i * s.L / n - 0.009, i * s.L / n + 0.009, 0.14, h - 0.05) if q > 0 else
                                                   shapely.affinity.scale(band(i * s.L / n - 0.009, i * s.L / n + 0.009, 0.14, h - 0.05), -1, 1, origin=(s.L / 2, 0)) for i in range(1, n)]), col, 0.004)


class Floors:
    """The paved surfaces of the level (carriageway, pavements, yards) as height under a point. Its terrain is no use beside this road: it lies up to 4 m lower."""
    MATS = ("mp_sidewalk", "mp_road_asphalt", "mp_hard_asphalt")

    def __init__(self, root, box):
        zi, T = bng.LevelFiles(root), []
        for f in zi.namelist():
            if "/MissionGroup/roads/" not in f or not f.endswith("items.level.json"):
                continue
            for ln in zi.read(f).decode("utf-8").splitlines():
                o = json.loads(ln) if ln.strip() else {}
                sn = o.get("shapeName", "").lstrip("/")
                if o.get("class") != "TSStatic" or not re.search(r"/(road_m3|sidewalks)_[^/]*\.c?dae$", sn) or "_col" in sn:
                    continue
                if sn in zi.NameToInfo and sn.endswith(".dae"):
                    V, _, _, _, parts, _ = optimize_level.parse(zi.read(sn).decode("utf-8"))
                else:                                                 # a finished level: compiled shapes
                    c = os.path.join(root, *sn.removesuffix(".cdae").removesuffix(".dae").split("/")) + ".cdae"
                    if not os.path.exists(c):
                        continue
                    sh = cdae.read(c)
                    V, _, F, M, _ = swap_buildings.corners(sh, swap_buildings.level_meshes(sh)[0])
                    parts = [(q["name"], F[M == k].reshape(-1, 1)) for k, q in enumerate(sh["materials"])]
                V = V + np.asarray(o.get("position", (0, 0, 0)), float)
                if (V[:, 0].max() < box[0]) or (V[:, 0].min() > box[2]) or (V[:, 1].max() < box[1]) or (V[:, 1].min() > box[3]):
                    continue
                T += [V[i[:, 0]].reshape(-1, 3, 3) for m, i in parts if m.split("__")[0] in self.MATS]
        W = np.concatenate(T) if T else np.zeros((0, 3, 3))
        k = (W[..., 0].max(1) > box[0]) & (W[..., 0].min(1) < box[2]) & (W[..., 1].max(1) > box[1]) & (W[..., 1].min(1) < box[3])
        self.W = W[k]

    def near(self, x, y, z, within=1.0):
        """The highest surface at (x, y) or 0.4 m round it whose height is near z (up to `within` over it); z itself where there is none. (The things stand on the
        edge of a pavement, up to 1.3 m over the lane: a point alone fell now on one, now on the other.)"""
        H = [h for dx, dy in ((0, 0), (0.4, 0), (-0.4, 0), (0, 0.4), (0, -0.4)) for h in self.heights(x + dx, y + dy) if -0.6 * within < h - z < within]
        return float(max(H, default=z))

    def heights(self, x, y):
        a, b, c = (self.W[:, i, :2] for i in range(3))
        cr = lambda u, v: u[..., 0] * v[..., 1] - u[..., 1] * v[..., 0]
        D = cr(b - a, c - a)
        ok = abs(D) > 1e-6
        D = np.where(ok, D, 1.0)
        p = np.array([x, y])
        q, r = cr(p - a, c - a) / D, cr(b - a, p - a) / D
        i = ok & (q > -1e-3) & (r > -1e-3) & (q + r < 1.001)
        Z = self.W[i]
        return Z[:, 0, 2] + q[i] * (Z[:, 1, 2] - Z[:, 0, 2]) + r[i] * (Z[:, 2, 2] - Z[:, 0, 2])


__all__ = ["Floors", "GREY", "IRON", "ZURIGO", "along", "cz", "railing", "uv"]
