"""The outlines and roofs of the houses of a village as the survey has them, out of a finished zone: dati/<village>_case.json
for airolo_kit.Survey. Run once by hand, not by the build:

    python airolo_misure.py HOUSES.json LEVELROOT [NAME DX DY]

NAME: the village (Airolo); DX, DY: OpenStreetMap against the survey there, in m.

HOUSES.json: {number: outline (level x, y) from OpenStreetMap}. Of every house: `poly`, the ring of the survey's own walls that fill
that outline (the outline itself where they do not close), and `roof`, the triangles of its roof. `poly` is often the edge of the
roof, not the wall: `wall` is the outline of the walls themselves, where they stand more than 0.15 m further in."""
import json
import os
import sys

import cdae
import numpy as np
import shapely
from config import LEVEL_NAME
from shapely.affinity import translate
from shapely.ops import polygonize, unary_union

INSET = 2.3               # m, the widest eaves
DATI = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dati")


def triangles(root, box):
    """(walls, roofs): (n, 3, 3) of the level's houses inside the box, finest detail."""
    lv = os.path.join(root, "levels", LEVEL_NAME)
    W, R = [], []
    for ln in open(f"{lv}/main/MissionGroup/buildings/items.level.json", encoding="utf-8"):
        o = json.loads(ln) if ln.strip() else {}
        p = os.path.join(root, *o.get("shapeName", "").lstrip("/").split("/"))
        if o.get("class") != "TSStatic" or "/buildings/bld_" not in p or p.endswith(("_col.cdae", "far_blur.cdae")) or not os.path.exists(p):
            continue
        d = cdae.read(p)
        for m in cdae.finest_meshes(d):
            a = cdae.mesh_arrays(m)
            V = a["verts"].astype(float) + o["position"]
            if (V[:, 0].max() < box[0]) or (V[:, 0].min() > box[2]) or (V[:, 1].max() < box[1]) or (V[:, 1].min() > box[3]):
                continue
            ix = a["indices"].astype(np.int64)
            for s, c, f in a["primitives"]:
                name = d["materials"][f & cdae.PRIM_MATERIAL_MASK]["name"]
                if name.startswith("bld_openings"):
                    continue
                (R if name.startswith("bld_roof") else W).append(V[ix[s:s + c]].reshape(-1, 3, 3)[:, ::-1])
    return np.concatenate(W), np.concatenate(R)


def cells(W, box):
    """The areas the upright walls close on plan."""
    n = np.cross(W[:, 1] - W[:, 0], W[:, 2] - W[:, 0])
    L = np.linalg.norm(n, axis=1)
    c = W.mean(1)
    k = (abs(n[:, 2]) < 0.05 * L) & (L > 0.02) & (c[:, 0] > box[0]) & (c[:, 0] < box[2]) & (c[:, 1] > box[1]) & (c[:, 1] < box[3])
    lines = []
    for t in W[k]:
        q = np.round(t[:, :2], 2)
        i = max(((0, 1), (1, 2), (0, 2)), key=lambda e: np.hypot(*(q[e[0]] - q[e[1]])))
        a, b = q[i[0]], q[i[1]]
        ln = np.hypot(*(b - a))
        if ln > 0.1:
            d = (b - a) / ln * 0.12
            lines.append(shapely.LineString([a - d, b + d]))
    return [p for p in polygonize(unary_union(lines)) if p.area > 0.05]


def largest(g):
    return max(getattr(g, "geoms", [g]), key=lambda q: q.area)


def footprint(P, C, shift):
    P = translate(shapely.Polygon(P).buffer(0), *shift)
    A = [c for c in C if c.intersection(P).area > 0.5 * c.area]
    if A:
        U = largest(unary_union([c.buffer(0.08, join_style="mitre") for c in A]).buffer(-0.08, join_style="mitre"))
        U = largest(shapely.Polygon(U.exterior).buffer(-0.25, join_style="mitre").buffer(0.25, join_style="mitre")).simplify(0.15)
        if U.area > 0.72 * P.area:
            return U
    return P.simplify(0.15)


def walls(U, W, z):
    """The outline U of a house with every side moved in to the wall that stands behind it at the height z (below the eaves)."""
    near = W[(abs(W[:, :, 0].mean(1) - U.centroid.x) < 40) & (abs(W[:, :, 1].mean(1) - U.centroid.y) < 40)]
    cut = []
    for t in near[(near[..., 2].min(1) < z) & (near[..., 2].max(1) > z)]:
        h = t[:, 2] - z
        q = [t[i, :2] + (t[(i + 1) % 3, :2] - t[i, :2]) * h[i] / (h[i] - h[(i + 1) % 3]) for i in range(3) if h[i] * h[(i + 1) % 3] < 0]
        if len(q) == 2:
            cut.append(shapely.LineString(q))
    lines = unary_union(cut)
    c = np.array(shapely.geometry.polygon.orient(U).exterior.coords)[:-1]
    strips = []
    for i, (a, b) in enumerate(zip(c, np.roll(c, -1, axis=0))):
        L = np.hypot(*(b - a))
        if L < 0.8:
            continue
        e = (b - a) / L
        n = np.array([-e[1], e[0]])                               # inwards
        v = []
        for f in np.linspace(0.12, 0.88, 9):
            m = a + f * (b - a)
            hit = shapely.LineString([m - 0.4 * n, m + INSET * n]).intersection(lines)
            if not hit.is_empty:
                v.append(min(((np.array(g.centroid.coords[0]) - m) @ n for g in getattr(hit, "geoms", [hit])), key=abs))
        if len(v) < 5 or not 0.15 < np.median(v) < INSET:
            continue
        d = float(np.median(v))
        turn = lambda p, q, r: (q - p)[0] * (r - q)[1] - (q - p)[1] * (r - q)[0]
        n0, n1 = len(c), (i + 1) % len(c)
        p = a - e * (d if turn(c[(i - 1) % n0], a, b) < 0 else 0.01)
        q = b + e * (d if turn(a, b, c[(n1 + 1) % n0]) < 0 else 0.01)
        strips.append(shapely.Polygon([p - 0.02 * n, q - 0.02 * n, q + d * n, p + d * n]))
    if not strips:
        return U
    P = largest(U.difference(unary_union(strips)).buffer(-0.35, join_style="mitre").buffer(0.35, join_style="mitre")).simplify(0.08)
    return P if P.area > 0.6 * U.area else U


def main(houses, root, name="Airolo", dx=-0.5, dy=0.5):
    H = {k: np.array(p, float) for k, p in json.load(open(houses)).items()}
    X = np.concatenate(list(H.values()))
    box = (*(X.min(0) - 15), *(X.max(0) + 15))
    W, R = triangles(root, box)
    C = cells(W, box)
    n = np.cross(R[:, 1] - R[:, 0], R[:, 2] - R[:, 0])
    n *= np.sign(n[:, 2:3])
    size = np.linalg.norm(n, axis=1)
    up = n[:, 2] > 0.25 * np.maximum(size, 1e-9)
    R = R[up & (size > 0.02)]
    c = R.mean(1)
    out = {}
    for k, P in H.items():
        U = footprint(P, C, (float(dx), float(dy)))
        q = shapely.contains_xy(U.buffer(0.02), c[:, 0], c[:, 1])
        if not q.any():
            print(k, "no roof")
            continue
        eaves = np.median(R[q].reshape(-1, 9)[:, 2::3].min(1))
        P = walls(U, W, eaves - 2.5)
        ring = lambda g: np.round(np.array(shapely.geometry.polygon.orient(g).exterior.coords)[:-1], 2).tolist()
        out[k] = {"poly": ring(U), **({} if P is U else {"wall": ring(P)}),
                  "roof": np.round(R[q].reshape(-1, 9), 2).tolist()}
    path = os.path.join(DATI, f"{name.lower()}_case.json")
    with open(path, "w", encoding="utf-8") as f:
        f.write(f'{{"_": "{name}: outlines and roofs of the houses, swisstopo swissBUILDINGS3D through the finished zone (airolo_misure.py)",\n"case": {{\n')
        f.write(",\n".join(f'"{k}": {json.dumps(v, separators=(",", ":"))}' for k, v in out.items()) + "\n}}\n")
    print(len(out), "houses,", os.path.getsize(path), "bytes")


if __name__ == "__main__":
    main(*sys.argv[1:])
