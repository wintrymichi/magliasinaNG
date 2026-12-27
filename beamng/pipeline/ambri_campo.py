"""The old military aerodrome before the arena of Ambrì (step "ambri"): the runway with its paint, the taxiways, the
concrete yard of the driving courses beside it. The survey's level has a meadow there. Read from swisstopo's orthophoto and
OpenStreetMap; ambri.py has the arena.

Frame (s, t): s metres along the runway from the west crossing to the east, t across it to the north. The paving is a mesh
3 cm over the ground, like the streets of the level: `ground` smooths the terrain's steps out for it, puts the terrain 6 cm
under it and paints it, so nothing grows through. Streets that cross it stay as they are: their area (dati/ambri_campo.json)
is left out. In pieces of 384 m like the street shapes: the streamed level loads by the place of a shape.
"""
import json
import math
import os
import tempfile

import numpy as np
import shapely
from breno import Frame
from case_kit import Mesh, _rename
from config import LEVEL_NAME
from PIL import Image
from shapely.geometry import LineString, Polygon, box

DATA = os.path.join(os.path.dirname(__file__), "..", "dati", "ambri_campo.json")
F = Frame((-15230.0, 57789.4), (-13832.5, 57470.8))
HALF = 19.8
WEST, EAST = -535.0, 1435.4
DS, DT = 6.0, 5.0                                       # the cells of the paving
LIFT, UNDER = 0.03, 0.06                                # the paving over the smoothed ground, the ground under the paving
PISTA, PAINT, METAL, STONE = "mp_kit_pista", "mp_kit_segni", "mp_kit_metal", "mp_kit_stone"
TILE = 8.0
OLD, PALE, PATCH, YARD, WAY = (126, 121, 118), (186, 186, 181), (150, 150, 147), (190, 184, 168), (164, 162, 158)
WHITE, YELLOW, JOINT = (226, 226, 220), (222, 196, 60), (120, 120, 116)
TILES = 384.0


def _xy(x0, y0, h, pts, k=0.24):
    """Picture points of a rectified map (k m a pixel, h pixels high, x0 y0 its lower left corner) in the frame."""
    P = np.array([(x0 + a * k, y0 + (h - b) * k, 0.0) for a, b in pts])
    u, v = F.uv(P)
    return Polygon(np.stack([u, v], 1)).buffer(0)


def _south(*pts):
    return _xy(-14400, 57360, 1750, pts)


def _east(*pts):
    return _xy(-14060, 57440, 1084, pts)


def paving():
    """[(area, colour)] of the paved ground, without overlaps, the streets of the level left out."""
    strip = box(WEST, -HALF, EAST, HALF)
    pale = shapely.unary_union([box(WEST, -HALF, -432, HALF), box(-187, -HALF, -89, HALF), box(792, -HALF, EAST, HALF)])
    patches = shapely.unary_union([box(797.5, 7.4, 835.5, 11.2), box(850, -2.8, 870.5, -0.4), box(847, -13.6, 862, -10), box(924, -14.6, 964, -10), box(1110, -14.4, 1140, -9.6)])
    old = box(893, -HALF, 896.4, HALF)
    ways = [
        _south((903, 868), (945, 858), (968, 830), (985, 780), (1000, 720), (1003, 660), (985, 636), (1090, 660), (1062, 690), (1040, 740), (1015, 800), (1003, 840), (1010, 880), (1035, 900), (960, 900)),
        _south((800, 1015), (845, 1034), (865, 1060), (868, 1100), (862, 1130), (800, 1290), (745, 1440), (725, 1500), (703, 1575), (716, 1592), (840, 1606), (855, 1552), (800, 1525), (782, 1480), (787, 1430),
               (830, 1310), (885, 1150), (905, 1100), (925, 1072), (975, 1052), (900, 1010)),
        _south((150, 866), (172, 885), (172, 930), (125, 1055), (105, 1070), (80, 1075), (0, 1050), (0, 1175), (28, 1165), (135, 1200), (190, 1108), (155, 1090), (149, 1060), (207, 905), (225, 890), (245, 884)),
        Polygon([(-206, 19), (-197, 24), (-193, 34), (-191, 90), (-180, 90), (-179, 40), (-176, 28), (-167, 19)]),
        Polygon([(-535, 19), (-537, 35), (-534, 52), (-527, 66), (-515, 78), (-505, 83), (-480, 86), (-480, 79), (-495, 76), (-508, 67), (-517, 54), (-520, 40), (-517, 28), (-508, 19)])]
    yard = _east((0, 362), (390, 488), (640, 598), (1003, 768), (1062, 690), (1058, 655), (985, 610), (960, 560), (965, 520), (868, 500), (620, 392), (130, 187), (0, 212))
    yard = shapely.unary_union([yard, _south((1348, 505), (1290, 645), (1325, 660), (1500, 705), (1500, 505))]).buffer(0.4, join_style="mitre").buffer(-0.4, join_style="mitre")
    roads = streets()
    out = [(strip.difference(shapely.unary_union([pale, old])), OLD), (old, OLD), (pale.difference(shapely.unary_union([patches, old])), PALE),
           (patches.difference(old), PATCH), (yard, YARD), *[(w.difference(strip), WAY) for w in ways]]
    out = [(a.difference(roads).buffer(-0.02).buffer(0.02, join_style="mitre"), c) for a, c in out]
    return [(shapely.unary_union([p for p in shapely.get_parts(a) if p.area > 6.0]), c) for a, c in out]


def streets():
    if not os.path.exists(DATA):
        return Polygon()
    return shapely.unary_union([Polygon(p) for p in json.load(open(DATA))["streets"]])


def area():
    """Everything paved, in level points."""
    a = shapely.unary_union([p for p, _ in paving()])
    return shapely.transform(a, _level)


def _level(P):
    return np.array([F.W(u, v, 0)[:2] for u, v in P]).reshape(-1, 2)


# ------------------------------------------------------------------ the ground
_SURF = {}


def ground(root):
    """The surface of the paving worked out from the terrain (kept for the pieces), the terrain put under it and painted."""
    import bng
    import stazione_ponte_tresa as spt
    from scipy import ndimage as ndi
    from stazioni_sotto import _replace as put_bytes
    lv = f"levels/{LEVEL_NAME}"
    zi = bng.LevelFiles(root)
    ter = spt.Terrain(zi, lv)
    A = area()
    b = A.bounds
    r, c, X, Y, H = ter.window((b[0] - 30, b[1] - 30, b[2] + 30, b[3] + 30))
    M = shapely.contains_xy(A.buffer(ter.sq * 0.6), X, Y)

    def smooth(sig):
        w = ndi.gaussian_filter(M.astype(float), sig)
        return ndi.gaussian_filter(np.where(M, H - H.mean(), 0.0), sig) / np.maximum(w, 1e-9) + H.mean(), w
    S, w = smooth(2.0)
    S2, w2 = smooth(7.0)
    S = np.where(w > 0.05, S, np.where(w2 > 1e-4, S2, H))
    _SURF.update(x0=X[0, 0], y0=Y[0, 0], sq=ter.sq, S=S + LIFT)
    inside = shapely.contains_xy(A.buffer(-0.15), X, Y)
    moved = np.abs(S - H)[inside]
    ter.set(r, c, np.minimum(H, S + LIFT - UNDER), inside)
    lay = ter.lay[r, c]
    lay[inside & np.isin(lay, [ter.names.index(n) for n in ter.names if "Grass" in n or n in ("Gravel", "Mud", "Concrete")])] = ter.names.index("Asphalt")
    put_bytes(zi.path(ter.name), bytes(ter.data))
    return {"vertices": int(inside.sum()), "smoothing_max_m": round(float(moved.max()), 3), "smoothing_mean_m": round(float(moved.mean()), 3)}


def height(u, v):
    x, y = F.W(u, v, 0)[:2]
    fx, fy = (x - _SURF["x0"]) / _SURF["sq"], (y - _SURF["y0"]) / _SURF["sq"]
    c, r = int(fx), int(fy)
    a, b = fx - c, fy - r
    h = _SURF["S"][r:r + 2, c:c + 2]
    return float((h[0, 0] * (1 - a) + h[0, 1] * a) * (1 - b) + (h[1, 0] * (1 - a) + h[1, 1] * a) * b)


# ------------------------------------------------------------------ the shapes
def drape(m, mat, areas, col, lift=0.0, tile=TILE, skirt=0.0, H=height, memo=None):
    """The area laid on the cells of the paving: every triangle of a cell is one plane, the paint lies exactly on it."""
    memo = {} if memo is None else memo

    def z(i, j):
        if (i, j) not in memo:
            memo[i, j] = H(i * DS, j * DT)
        return memo[i, j]
    for poly in shapely.get_parts(areas):
        if poly.geom_type != "Polygon" or poly.area < 1e-3:
            continue
        u0, v0, u1, v1 = poly.bounds
        shapely.prepare(poly)
        for i in range(math.floor(u0 / DS), math.ceil(u1 / DS)):
            for j in range(math.floor(v0 / DT), math.ceil(v1 / DT)):
                q = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
                if not poly.intersects(box(i * DS, j * DT, i * DS + DS, j * DT + DT)):
                    continue
                for k in ((0, 1, 2), (0, 2, 3)):
                    P = np.array([(q[n][0] * DS, q[n][1] * DT) for n in k])
                    Z = [z(*q[n]) for n in k]
                    G = np.linalg.solve(np.c_[P, np.ones(3)], Z)
                    n3 = np.array([*(-(G[0] * F.T + G[1] * F.N)), 1.0])
                    T = Polygon(P)
                    piece = T if poly.contains(T) else poly.intersection(T)
                    for g in shapely.get_parts(piece):
                        if g.geom_type != "Polygon" or g.area < 1e-4:
                            continue
                        for t in ([T] if piece is T else shapely.constrained_delaunay_triangles(g).geoms):
                            C = np.array(t.exterior.coords)[:3]
                            m.tri(mat, [F.W(a, b, G[0] * a + G[1] * b + G[2] + lift) for a, b in C], n3, [(a / tile, b / tile) for a, b in C], col)
        if skirt:                                                        # its edge goes into the ground
            R = shapely.geometry.polygon.orient(poly.segmentize(DS))
            for ring in (R.exterior, *R.interiors):
                c = np.array(ring.coords)
                h = [H(*p) for p in c]
                for p, q, a, b in zip(c[:-1], c[1:], h[:-1], h[1:]):
                    e = q - p
                    if np.hypot(*e) > 1e-3:
                        m.face(mat, (*p, a - skirt), (*q, b - skirt), (*q, b), (*p, a), (e[1], -e[0], 0), col, tile)
    return memo


def stroke(P, w):
    return LineString(P).buffer(w / 2, cap_style="flat", join_style="mitre")


def paint():
    """[(area, colour)] of the marks."""
    W, Y, J = [], [], []
    for s in (105.0, 230.0, 1221.5, 1346.7):
        W.append(box(s - 0.9, -HALF + 0.3, s + 0.9, HALF - 0.3))
    for s in (235.0, 1186.4):
        W += [box(s, t - 0.9, s + 30, t + 0.9) for t in (-16.4, -13.0, -9.6, -6.1, -2.6, 2.6, 6.1, 9.6, 13.0, 16.4)]
    W += [box(298 + 51.56 * k, -0.35, 328 + 51.56 * k, 0.35) for k in range(17)]
    for tip, q in ((165.0, 1), (215.0, 1), (1287.0, -1), (1237.0, -1)):
        W += [box(min(tip - q * 30, tip - q * 9), -0.45, max(tip - q * 30, tip - q * 9), 0.45),
              Polygon([(tip, 0), (tip - q * 10, 1.7), (tip - q * 9, 0.45), (tip - q * 9, -0.45), (tip - q * 10, -1.7)])]
    # the numbers 10 and 28, 9 m high, read from the ends of the runway
    n = lambda s, t, q, L: [stroke([(s + q * a * 9, t - q * b * 3) for a, b in P], 0.95) for P in L]
    one, zero = [[(0, .5), (1, .5)]], [[(.05, .16), (.95, .16), (.95, .84), (.05, .84), (.05, .11)]]
    two = [[(.95, 0), (.95, .84), (.52, .84), (.52, .16), (.05, .16), (.05, 1)]]
    eight = [[(.05, .16), (.95, .16), (.95, .84), (.05, .84), (.05, .11)], [(.5, .16), (.5, .84)]]
    W += n(277.0, 4.2, 1, one) + n(277.0, 0.2, 1, zero)
    W += n(1174.4, -4.2, -1, two) + n(1174.4, 0.3, -1, eight)
    W += [stroke([(-201, 7.5), (-165, -7.5)], 1.7), stroke([(-201, -7.5), (-165, 7.5)], 1.7)]
    W += [stroke([(-388, 7.5), (-357, -7.5)], 1.7), stroke([(-388, -7.5), (-357, 7.5)], 1.7)]
    for tip, a, b in ((16, 7, 7), (51, 14, 14), (81, 14, 14), (1370, 14, -14), (1400.5, 14, -14)):
        Y += [stroke([(tip - b, q * a), (tip, 0)], 0.75) for q in (1, -1)]
    for q in (1, -1):
        Y += [stroke([(97, q * 14.5), (104, q * 6.8)], 0.75), stroke([(1347.8, q * 7), (1355, q * 14.4)], 0.75)]
    c = F.uv(np.array([(-14400 + 998 * .24, 57360 + 970 * .24, 0.0)]))
    x, y = float(c[0][0]), float(c[1][0])
    Y += [stroke([(x - 3.6, y - q * 3.2), (x + 3.6, y + q * 3.2)], 1.3) for q in (1, -1)]
    # the slabs of the old concrete ends
    for a, b in ((WEST, -432), (-187, -89), (1312, 1432)):
        J += [box(s - 0.05, -HALF, s + 0.05, HALF) for s in np.arange(a + 6, b, 6.0)]
        J += [box(a, t - 0.05, b, t + 0.05) for t in np.arange(-15.0, 16.0, 5.0)]
    # the courses of the driving yard: two rings, the bays for reversing, the wet strip
    at = lambda px, py: [float(k[0]) for k in F.uv(np.array([(-14060 + px * .24, 57440 + (1084 - py) * .24, 0.0)]))]
    from shapely.geometry import Point
    thin = []
    for (px, py), R in (((100, 287), (12.5, 18.0)), ((735, 550), (4.0, 13.5, 20.0))):
        p = Point(*at(px, py))
        thin += [p.buffer(r + 0.07, 48).difference(p.buffer(r - 0.07, 48)) for r in R]
    for a, b, k in (((270, 312), (380, 370), 11), ((480, 402), (605, 465), 12)):
        P, Q = np.array(at(*a)), np.array(at(*b))
        e = (Q - P) / np.hypot(*(Q - P))
        nn = np.array([-e[1], e[0]])
        thin.append(stroke([P, Q], 0.14))
        thin += [stroke([P + (Q - P) * i / k, P + (Q - P) * i / k - nn * 5.0], 0.14) for i in range(k + 1)]
    wet = Polygon([at(390, 420), at(618, 517), at(610, 537), at(384, 440)])
    paved = shapely.unary_union([a for a, _ in paving()])
    cut = lambda L: shapely.unary_union(L).intersection(paved)
    white = cut(W)
    return [(white, WHITE), (cut(Y).difference(white), YELLOW), (cut(J).difference(white).difference(cut(Y)), JOINT), (cut(thin).difference(wet), WHITE), (cut([wet]), (92, 92, 94))]


def picture(n=512):
    """Worn paving, 8 m a tile, pale: the colour comes from the vertices."""
    rng = np.random.default_rng(1028)

    def cloud(k, a, ky=None):
        q = rng.uniform(-1, 1, (ky or k, k))
        q = np.concatenate([q, q[:1]], 0)
        q = np.concatenate([q, q[:, :1]], 1).astype(np.float32)
        return a * np.asarray(Image.fromarray(q).resize((n, n), Image.BILINEAR))
    g = 206 + cloud(4, 9) + cloud(16, 7) + cloud(6, 7, 48) + rng.normal(0, 9, (n, n))
    g[rng.random((n, n)) < 0.012] -= 46
    return Image.fromarray(np.repeat(np.clip(g, 0, 255)[..., None], 3, -1).astype(np.uint8))


def furniture(m, d):
    """The concrete barrier between the yard and the motorway, the office box of the yard, the white barrier at the east end."""
    at = lambda px, py: [float(k[0]) for k in F.uv(np.array([(-14060 + px * .24, 57440 + (1084 - py) * .24, 0.0)]))]
    L = LineString([at(134, 194), at(620, 399), at(862, 503)])
    k = int(L.length // 6.0)
    for i in range(k):
        a, b = (np.array(L.interpolate((i + q) / k, normalized=True).coords[0]) for q in (0.004, 0.996))
        e = (b - a) / np.hypot(*(b - a))
        nn = np.array([-e[1], e[0]])
        za, zb = height(*a) - 0.1, height(*b) - 0.1
        prof = [(0.3, 0.0), (0.12, 0.35), (0.09, 0.92), (-0.09, 0.92), (-0.12, 0.35), (-0.3, 0.0)]
        for (o0, y0), (o1, y1) in zip(prof[:-1], prof[1:]):
            q = [(*(a + nn * o0), za + y0), (*(b + nn * o0), zb + y0), (*(b + nn * o1), zb + y1), (*(a + nn * o1), za + y1)]
            nf = (*(nn * (y1 - y0)), o0 - o1)
            m.face(STONE, *q, nf, (176, 174, 168), 2.0)
        for p, z, s in ((a, za, -1), (b, zb, 1)):
            m.face(STONE, (*(p + nn * 0.3), z), (*(p - nn * 0.3), z), (*(p - nn * 0.09), z + 0.92), (*(p + nn * 0.09), z + 0.92), (*(e * s), 0), (176, 174, 168), 2.0)
    u, v = at(433, 392)
    z = height(u, v)
    m.box(METAL, u - 3.0, u + 3.0, v - 1.25, v + 1.25, z - 0.1, z + 2.7, (212, 214, 214), skip=("-z",))
    d.box(METAL, u - 2.2, u - 0.4, v - 1.28, v - 1.25, z + 1.0, z + 2.1, (44, 52, 60), skip=("-z", "+z", "+v"))
    d.box(METAL, u + 0.8, u + 1.7, v - 1.28, v - 1.25, z + 0.05, z + 2.1, (96, 100, 106), skip=("-z", "+z", "+v"))
    for t in np.arange(-HALF + 1, HALF - 2, 2.0):                       # red and white barriers across the east end
        z = height(1433.6, t)
        m.box(METAL, 1433.3, 1433.8, t, t + 1.9, z, z + 0.75, (214, 214, 210) if int(t) % 4 else (188, 44, 40), skip=("-z",))


def place(root, group):
    """The pieces written beside the arena's shape, with its materials."""
    import bng
    lv = f"levels/{LEVEL_NAME}"
    memo, P, M = {}, paving(), paint()
    m, d = Mesh(F), Mesh(F)
    for a, c in P:
        drape(m, PISTA, a, c, 0.0, TILE, 0.22, memo=memo)
    for a, c in M:
        drape(d, PAINT, a, c, 0.012, memo=memo)
    furniture(m, d)
    parts = {}
    for mesh, kind in ((m, ""), (d, "_segni")):
        for mat, L in _rename(mesh, group).parts.items():
            T = np.array(L[0])
            cell = np.floor(T.mean(1)[:, :2] / TILES).astype(int)
            for key in {tuple(k) for k in cell}:
                out = parts.setdefault((key, kind), Mesh(F)).parts.setdefault(mat, ([], [], [], []))
                for i in np.nonzero((cell == key).all(1))[0]:
                    for q in range(4):
                        out[q].append(L[q][i])
    items, n = [], 0
    folder = os.path.join(root, lv, "art", "shapes", group)
    for (key, kind), mesh in sorted(parts.items()):
        name = f"{group}_campo_{key[0]}_{key[1]}{kind}".replace("-", "m")
        V = np.concatenate([np.array(L[0]).reshape(-1, 3) for L in mesh.parts.values()])
        o = np.round((V.min(0) + V.max(0)) / 2, 2)
        b = mesh.builder(o)
        n += b.triangle_count()
        with tempfile.TemporaryDirectory() as t:
            p = os.path.join(t, name + ".dae")
            b.write_dae(p, name=name, origin=o, detail=2, orient=False)
            open(os.path.join(folder, name + ".dae"), "wb").write(open(p, "rb").read())
        it = bng.tsstatic(f"/{lv}/art/shapes/{group}/{name}.dae", o, collision=not kind)
        it["__parent"] = group
        items.append(it)
    f = os.path.join(root, lv, "main", "MissionGroup", "props", group, "items.level.json")
    old = open(f, encoding="utf-8").read()
    with open(f + ".tmp", "w", encoding="utf-8") as h:
        h.write(old + "".join(json.dumps(o, separators=(",", ":")) + "\n" for o in items))
    os.replace(f + ".tmp", f)
    print(f"{group}: runway, taxiways and yard, {n} triangles in {len(items)} pieces", flush=True)
    return n
