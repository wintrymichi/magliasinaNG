"""Three places of Lugano by hand with what stands round them (2026-12-25, michi's choice "6"): the arena of Cornaredo
(lugano_stadio.py), the USI campus (lugano_usi.py), the funicular of Monte Brè (lugano_funicolare.py). Photos, survey and
credits: docs/lugano_foto.md.

This module has what the three share and the step itself.

A finishing step of build_level.py (FINISH "lugano_tre", after "lugano_riva"); a no-op outside the zone of Lugano.
"""
import glob
import json
import math
import os
import sys
import numpy as np
import shapely
from shapely.geometry import Polygon
import luoghi
from breno import Frame
from config import LEVEL_NAME
from facciate import STONE
from lugano_lago import _replace
from lugano_riva import Extra, atlas                         # noqa: F401 (the parts take them from here)

METAL = "mp_kit_metal"
RAIL = (186, 190, 194)


def glow(picture, k=0.6):
    """What makes a picture shine by itself (bng.material's detail)."""
    return {"emissiveMap": picture, "emissiveFactor": [k, k, k]}


def packed(rng, fill):
    """riva.atlas with the pictures put in by height, so that more of them fit: fill(A, rng) as there."""
    class Tray:
        def __init__(self):
            self.all = []

        def put(self, name, img):
            self.all.append((name, img))

    t = Tray()
    fill(t, rng)
    t.all.sort(key=lambda x: -x[1].size[1])
    return atlas(rng, lambda A, _: [A.put(*x) for x in t.all])


def slab(mesh, mat, poly, z, col, tile=1.0, up=True):
    """A flat shape of the (u, v) plane, holes allowed, at the height z."""
    for g in getattr(poly, "geoms", [poly]):
        if g.geom_type != "Polygon" or g.area < 1e-3:
            continue
        for t in shapely.constrained_delaunay_triangles(g).geoms:
            P = np.array(t.exterior.coords)[:3]
            mesh.tri(mat, [mesh.F.W(p[0], p[1], z) for p in P], (0, 0, 1 if up else -1), [(p[0] / tile, p[1] / tile) for p in P], col)


def sides(poly):
    """[(frame, length)] of the sides of a closed polygon of level points, the outside on the left of each."""
    P = [np.asarray(p, float) for p in poly]
    if shapely.LinearRing(P).is_ccw:
        P = P[::-1]
    return [(Frame(tuple(a), tuple(b)), float(np.hypot(*(b - a)))) for a, b in zip(P, P[1:] + P[:1])]


def gaps(a, b, cuts):
    """What is left of a..b between the cuts [(from, to)]."""
    out, x = [], a
    for p, q in sorted(cuts):
        if p > x:
            out.append((x, p))
        x = max(x, q)
    return out + ([(x, b)] if b > x else [])


def clear(name, poly, zlo, zhi):
    """Takes the level's pieces inside a polygon of level points away and builds nothing."""
    class Clear:
        F = Frame(tuple(poly[0]), tuple(poly[1]))
        ZLO, ZHI = zlo, zhi

        def outline(self):
            return Polygon([tuple(np.ravel(self.F.uv(np.array([*p, 0.0])))) for p in poly]).buffer(0)

        def build(self, A, g):
            pass
    Clear.__name__ = name
    return Clear


def rail(d, pts, z, h=1.05, col=RAIL, step=1.6, bars=(0.55,), r=0.024):
    """A steel railing along frame points; z: one height or one per point."""
    W = d.F.W
    zs = [z] * len(pts) if np.isscalar(z) else list(z)
    for (a, za), (b, zb) in zip(zip(pts, zs), zip(pts[1:], zs[1:])):
        for k in (*bars, h):
            d.tube(METAL, [W(*a, za + k), W(*b, zb + k)], r if k < h else r * 1.3, col, k=4)
        n = max(1, int(round(math.dist(a, b) / step)))
        for i in range(n + 1):
            t = i / n
            p = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
            zz = za + (zb - za) * t
            d.tube(METAL, [W(*p, zz), W(*p, zz + h)], r, col, k=4)


def stair(m, d, u, w, v, ztop, g, tread=0.32, rise=0.165, col=(190, 187, 180), cheek=0.35, rails=True, landing=1.2):
    """Outside stairs w wide that go down from ztop at the wall line v of the frame, away from it, to the ground.
    Returns how far they reach."""
    G = lambda x, y: g(*m.F.W(x, y, 0)[:2])
    a, b = u - w / 2, u + w / 2
    low = min(G(x, v + landing + (ztop - G(x, v + 1)) / rise * tread) for x in (a, u, b))
    n = max(1, int(math.ceil((ztop - low) / rise)))
    foot = low - 0.5
    m.box(STONE, a, b, v, v + landing, foot, ztop, col, 2.0, skip=("-z", "-v"))
    for i in range(1, n):
        y = v + landing + (i - 1) * tread
        z = ztop - i * rise
        m.face(STONE, (a, y, z), (b, y, z), (b, y + tread, z), (a, y + tread, z), (0, 0, 1), col, 2.0)
        m.face(STONE, (a, y + tread, z - rise), (b, y + tread, z - rise), (b, y + tread, z), (a, y + tread, z), (0, 1, 0),
               tuple(int(c * 0.86) for c in col), 2.0)
    end = v + landing + (n - 1) * tread
    if cheek:
        for x0, x1 in ((a - cheek, a), (b, b + cheek)):
            for x, s in ((x0, -1), (x1, 1)):
                P = [m.F.W(x, y, z) for y, z in ((v, foot), (end, foot), (end, foot + 0.75), (v + landing, ztop + 0.12), (v, ztop + 0.12))]
                nrm = (*(s * m.F.T), 0)
                for t in ((0, 1, 2), (0, 2, 3), (0, 3, 4)):
                    m.tri(STONE, [P[i] for i in t], nrm, [(P[i][0] / 2, P[i][2] / 2) for i in t], col)
            q = [(v, ztop + 0.12), (v + landing, ztop + 0.12), (end, foot + 0.75)]
            for (y0, z0), (y1, z1) in zip(q[:-1], q[1:]):
                m.face(STONE, (x0, y0, z0), (x1, y0, z0), (x1, y1, z1), (x0, y1, z1), (0, 0.3, 1), col, 2.0)
            m.face(STONE, (x0, end, foot), (x1, end, foot), (x1, end, foot + 0.75), (x0, end, foot + 0.75), (0, 1, 0), col, 2.0)
    if rails:
        xs = [a + 0.1, b - 0.1] + ([u] if w > 8 else [])
        for x in xs:
            rail(d, [(x, v), (x, v + landing), (x, end)], [ztop, ztop, ztop - (n - 1) * rise], h=0.95, bars=(), step=1.8)
    return end


def _inside(area, o):
    p = o.get("position")
    return o.get("class") == "TSStatic" and bool(p) and bool(shapely.contains_xy(area, *p[:2]))


def clear_trees(root, areas):
    """Trees and bushes of the level that stand inside the areas (shapely shapes of level points)."""
    U, n = shapely.unary_union(areas), 0
    for f in glob.glob(os.path.join(root, "levels", LEVEL_NAME, "forest", "*.forest4.json")):
        if os.path.basename(f).startswith("prop_"):
            continue
        L = [ln for ln in open(f).read().splitlines() if ln.strip()]
        P = np.array([json.loads(ln)["pos"] for ln in L]).reshape(-1, 3)
        bad = shapely.contains_xy(U, P[:, 0], P[:, 1])
        if bad.any():
            _replace(f, "\n".join(ln for ln, b in zip(L, bad) if not b) + "\n")
            n += int(bad.sum())
    k = 0                                                    # drums and bins too
    for f in glob.glob(os.path.join(root, "levels", LEVEL_NAME, "main", "MissionGroup", "**", "items.level.json"), recursive=True):
        L = [ln for ln in open(f).read().splitlines() if ln.strip()]
        keep = [ln for ln in L if "clutter" not in ln or not _inside(U, json.loads(ln))]
        if len(keep) < len(L):
            _replace(f, "\n".join(keep) + "\n")
            k += len(L) - len(keep)
    print(f"lugano_tre: {k} drums and bins, {n} trees inside the new buildings taken away", flush=True)
    return n


def area_of(b, grow=0.0):
    """The outline of a building of the kit in level points."""
    return Polygon([b.F.W(u, v, 0)[:2] for u, v in b.outline().exterior.coords]).buffer(grow)


def tre_step(root, report=None):
    if not luoghi.places("lugano"):
        print("lugano_tre: not in this build, nothing done", flush=True)
        return 0
    import importlib
    for k in ("stadio", "usi", "funicolare"):
        mod = importlib.import_module("lugano_" + k)
        getattr(mod, k + "_step")(root, report and str(report).replace(".json", f"_{k}.json"))
        areas = getattr(mod, "no_trees", list)()
        if areas:
            clear_trees(root, areas)
    return 0


if __name__ == "__main__":
    sys.exit(tre_step(sys.argv[1]))
