"""The asphalt of the airport of Agno and its paint (aeroporto.py): runway 01/19 with its turn pads, the taxiways, the apron and
the helicopter stands, from dati/aeroporto.json and .npz (aeroporto_dati.py).

The slab is one mesh of 3 m cells along the runway, cut at the outline, 25 cm of bevel round it so that no wheel meets an edge.
Its height is the survey's, smoothed; how light it is comes from the orthophoto, as vertex colours. The paint is cut along the same
triangles, so it lies on them everywhere. All plane coordinates are the level's; (u, v) is the runway's axis, south to north,
v to its left (west).
"""
import json
import math
import os

import numpy as np
import shapely
import shapely.ops
from scipy import ndimage as nd
from shapely.geometry import LineString, Point, Polygon

import bng

HERE = os.path.dirname(os.path.abspath(__file__))
DATI = os.path.join(HERE, "..", "dati", "aeroporto")
O = np.array([2986.8, 816.5])
T = np.array([430.6, 1345.4]) / math.hypot(430.6, 1345.4)
N = np.array([-T[1], T[0]])
PISTA, VERNICE, GOMMA, TOPPA = "mp_aeroporto_pista", "mp_aeroporto_vernice", "mp_aeroporto_gomma", "mp_aeroporto_toppa"
BEVEL, DROP = 0.25, 0.07
LIFT = 0.02
CELL_U, CELL_V = 3.0, 2.5
CHUNK = 240.0
BIANCO, GIALLO, ROSSO, NERO = (226, 226, 220), (226, 202, 84), (206, 84, 76), (44, 44, 46)


def W(u, v):
    """Points of the runway's axis as level points."""
    return O + np.asarray(u, float)[..., None] * T + np.asarray(v, float)[..., None] * N


def UV(P):
    d = np.asarray(P, float)[..., :2] - O
    return d @ T, d @ N


class Slab:
    def __init__(self):
        R = json.load(open(DATI + ".json"))["asfalto"]
        self.poly = Polygon(R[0], R[1:])
        self.full = self.poly.buffer(BEVEL, join_style="mitre", mitre_limit=2)
        D = np.load(DATI + ".npz")
        self.Z, self.zo = D["z"] / 1000.0 + 270.0, D["zx"]
        self.L, self.lo = D["luce"].astype(float), D["lx"]
        shapely.prepare(self.poly)

    @staticmethod
    def _at(G, o, x, y):
        x, y = np.asarray(x, float), np.asarray(y, float)
        return nd.map_coordinates(G, [((y - o[1]) / o[2]).ravel(), ((x - o[0]) / o[2]).ravel()], order=1, mode="nearest").reshape(x.shape)

    def z(self, x, y):
        """The slab's height, bevel left out."""
        return self._at(self.Z, self.zo, x, y)

    def luce(self, x, y):
        return self._at(self.L, self.lo, x, y)

    def mesh(self):
        """(k, 3, 2) the triangles in the plane and which of them are bevel."""
        u, v = UV(shapely.get_coordinates(self.full))
        us = np.arange(math.floor(u.min() / CELL_U), math.ceil(u.max() / CELL_U) + 1) * CELL_U
        vs = np.arange(math.floor((v.min() + 0.25) / CELL_V), math.ceil((v.max() + 0.25) / CELL_V) + 1) * CELL_V - 0.25     # a line on the crown
        U, V = np.meshgrid(us, vs, indexing="ij")
        P = W(U, V)
        q = np.stack([P[:-1, :-1], P[1:, :-1], P[1:, 1:], P[:-1, 1:]], 2).reshape(-1, 4, 2)
        cells = shapely.polygons(q)
        whole = shapely.contains(self.poly, cells)
        part = ~whole & shapely.intersects(self.full, cells)
        tris = [q[whole][:, [0, 1, 2]], q[whole][:, [0, 2, 3]]]
        skirt = self.full.difference(self.poly)
        cut = []
        for g in (self.poly, skirt):
            for p in shapely.get_parts(shapely.intersection(g, cells[part])):
                for r in shapely.get_parts(p):
                    if r.geom_type == "Polygon" and r.area > 1e-4:
                        cut += [np.asarray(t.exterior.coords)[:3] for t in shapely.constrained_delaunay_triangles(r).geoms if t.area > 1e-5]
        X = np.concatenate(tris + [np.array(cut)])
        e, f = X[:, 1] - X[:, 0], X[:, 2] - X[:, 0]
        back = e[:, 0] * f[:, 1] - e[:, 1] * f[:, 0] < 0
        X[back] = X[back][:, [0, 2, 1]]
        return X

    def lift(self, X):
        """The plane points with their height: on the bevel down to DROP under the slab."""
        z = self.z(X[..., 0], X[..., 1])
        rim = ~shapely.intersects_xy(self.poly.buffer(0.01), X[..., 0], X[..., 1])
        return np.concatenate([X, (z - DROP * rim)[..., None]], -1)

    def normal(self, X):
        h = 1.5
        x, y = X[..., 0], X[..., 1]
        n = np.stack([(self.z(x - h, y) - self.z(x + h, y)) / (2 * h), (self.z(x, y - h) - self.z(x, y + h)) / (2 * h), np.ones(x.shape)], -1)
        return n / np.linalg.norm(n, axis=-1, keepdims=True)

    def colour(self, X):
        g = np.clip(self.luce(X[..., 0], X[..., 1]), 128, 192) / 171.0
        c = np.clip(0.70 * g ** 1.5, 0, 1)
        return np.stack([c, c * 0.997, c * 0.985, np.ones_like(c)], -1)


# ------------------------------------------------------------------ letters and figures of strokes, in a field 1 wide and 2 high
S_ = {"0": [[(0, .3), (.25, 0), (.75, 0), (1, .3), (1, 1.7), (.75, 2), (.25, 2), (0, 1.7), (0, .3)]], "1": [[(.2, 1.6), (.55, 2), (.55, 0)]],
      "2": [[(0, 1.6), (.25, 2), (.75, 2), (1, 1.7), (1, 1.3), (0, 0), (1, 0)]],
      "3": [[(0, 1.75), (.25, 2), (.75, 2), (1, 1.7), (1, 1.3), (.7, 1.05), (.4, 1.05)], [(.7, 1.05), (1, .8), (1, .3), (.75, 0), (.25, 0), (0, .25)]],
      "4": [[(.75, 0), (.75, 2), (0, .6), (1, .6)]], "5": [[(1, 2), (.1, 2), (0, 1.1), (.7, 1.2), (1, .9), (1, .3), (.75, 0), (.25, 0), (0, .2)]],
      "6": [[(.9, 2), (.4, 1.7), (0, .9), (0, .3), (.25, 0), (.75, 0), (1, .3), (1, .8), (.75, 1.1), (.2, 1.1)]], "7": [[(0, 2), (1, 2), (.35, 0)]],
      "9": [[(.1, 0), (.6, .3), (1, 1.1), (1, 1.7), (.75, 2), (.25, 2), (0, 1.7), (0, 1.2), (.25, .9), (.8, .9)]],
      "S": [[(1, 1.75), (.75, 2), (.25, 2), (0, 1.75), (0, 1.35), (1, .75), (1, .25), (.75, 0), (.25, 0), (0, .25)]], "T": [[(0, 2), (1, 2)], [(.5, 2), (.5, 0)]],
      "P": [[(0, 0), (0, 2), (.75, 2), (1, 1.75), (1, 1.25), (.75, 1), (0, 1)]], "A": [[(0, 0), (.5, 2), (1, 0)], [(.2, .7), (.8, .7)]],
      "B": [[(0, 0), (0, 2), (.7, 2), (.95, 1.75), (.95, 1.3), (.7, 1.05), (0, 1.05)], [(.7, 1.05), (1, .8), (1, .25), (.75, 0), (0, 0)]],
      "C": [[(1, 1.7), (.75, 2), (.25, 2), (0, 1.7), (0, .3), (.25, 0), (.75, 0), (1, .3)]], "D": [[(0, 0), (0, 2), (.6, 2), (1, 1.6), (1, .4), (.6, 0), (0, 0)]],
      "E": [[(1, 2), (0, 2), (0, 0), (1, 0)], [(0, 1), (.8, 1)]], "H": [[(0, 0), (0, 2)], [(1, 0), (1, 2)], [(0, 1), (1, 1)]], "-": [[(.1, 1), (.9, 1)]]}
S_["O"] = S_["0"]


def testo(s, at, up, h, w=None, pen=None, gap=0.45):
    """The text s painted round the point `at`, its letters h high along `up` and w wide."""
    up = np.asarray(up, float) / np.hypot(*up)
    rt = np.array([up[1], -up[0]])
    w = h * 0.4 if w is None else w
    pen = h * 0.12 if pen is None else pen
    adv = w * (1 + gap)
    x0 = -(adv * (len(s) - 1) + w) / 2
    G = []
    for i, c in enumerate(s):
        for l in S_[c]:
            G.append(LineString([np.asarray(at) + rt * (x0 + i * adv + x * w) + up * (y / 2 - 0.5) * h for x, y in l]).buffer(pen / 2, cap_style="square", join_style="mitre"))
    return shapely.union_all(G)


def curva(pts, n=6):
    P = np.asarray(pts, float)
    Q = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    out = []
    for i in range(1, len(Q) - 2):
        t = np.linspace(0, 1, n, endpoint=False)[:, None]
        a, b, c, e = Q[i - 1:i + 3]
        out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - e) * t * t + (3 * b - a - 3 * c + e) * t ** 3))
    return np.concatenate(out + [P[-1:]])


class Vernice:
    """The paint: polygons by colour. new=True: painted lately, no wear."""

    def __init__(self):
        self.G = {}

    def add(self, g, col):
        self.G.setdefault(col, []).append(g)

    def linea(self, pts, w=0.15, col=GIALLO, dash=None):
        l = LineString(pts)
        if dash is None:
            return self.add(l.buffer(w / 2, cap_style="flat", join_style="mitre"), col)
        a, b = dash
        for s in np.arange(0, l.length - a * 0.4, a + b):
            self.add(shapely.ops.substring(l, s, min(s + a, l.length)).buffer(w / 2, cap_style="flat"), col)

    def rett(self, u0, u1, v0, v1, col=BIANCO):
        self.add(Polygon(W(np.array([u0, u1, u1, u0]), np.array([v0, v0, v1, v1]))), col)


def pista(p):
    """Runway 01/19."""
    for a, b, v in ((110, 1134, 14.45), (110, 1134, -14.75)):                             # the edges between the thresholds
        p.rett(a, b, v - 0.25, v + 0.25)
    dash = [(0.2, 5)] + [(15 + 19.9 * i, 24.9 + 19.9 * i) for i in range(5)] + [(1140 + 20.72 * i, 1150.2 + 20.72 * i) for i in range(13)]
    for a, b in dash:
        for v in (14.45, -14.75):
            p.rett(a, b, v - 0.25, v + 0.25)
    for u, s in ((1413.0, -1), (0.3, 1)):
        for a, b in ((9.8, 14.7), (-5.2, 4.8), (-15.0, -10.1)):
            p.rett(min(u, u + s * 0.45), max(u, u + s * 0.45), a, b)
    for v in (14.7, -15.0):
        p.rett(1408.6, 1413, min(v, v - math.copysign(0.45, v)), max(v, v - math.copysign(0.45, v)))
    p.rett(109.3, 111.0, -15.0, 14.7)
    p.rett(1133.0, 1134.7, -15.1, 14.6)
    for u in (115.2, 1098.7):
        for v in (13.35, 9.8, 6.2, 2.6, -3.0, -6.6, -10.1, -13.8):
            p.rett(u, u + 30, v - 0.9, v + 0.9)
    p.add(testo("01", W(161.8, -0.2), T, 9.0, 2.6, 0.75, 0.35), BIANCO)
    p.add(testo("19", W(1081.8, -0.2), -T, 9.0, 2.6, 0.75, 0.35), BIANCO)
    for u in (187.7, 1008.2):
        p.rett(u, u + 30, 4.25, 10.4)
        p.rett(u, u + 30, -10.8, -4.75)
    for u in range(182, 1070, 50):                                                       # the centre line
        p.rett(u, min(u + 30, 1068), -0.38, 0.08)
    for u in (1149.5, 1249.0, 1351.0):                                                    # displaced threshold: arrows and their line
        for s in (1, -1):
            a, b = W(u, -0.15), W(u + 9.8, -0.15 + s * 1.35)
            n = np.array([-(b - a)[1], (b - a)[0]]) / np.hypot(*(b - a)) * s
            p.add(Polygon([a, b, b - n * 0.85, a + T * 3.2]), BIANCO)
    for a, b in ((1159, 1178), (1200, 1228), (1259, 1276), (1295, 1322), (1361, 1381)):
        p.rett(a, b, -0.25, -0.02)
    g = lambda q: curva([W(u, v) for u, v in q])
    p.linea(np.vstack([W(np.array([101.0, 50]), np.array([-1.1, -1.1])), g([(42, -1.2), (36, -4), (30, -8.2), (25, -9)]), g([(8, -9), (5.8, -7), (4.6, -1), (6, 5), (10, 10), (17, 12.3), (24, 11.6), (29, 8), (34, 2)])]))
    p.linea(np.vstack([W(np.array([1275.0, 1335]), np.array([0.6, 0.6])), g([(1341, 0.8), (1346, 2.3), (1352, 6)]), g([(1372, 18), (1376, 20.3), (1381, 21.2)]),
                       g([(1400, 21.2), (1405, 19.6), (1408.8, 13), (1409.6, 6), (1407.5, -1), (1402, -7), (1395, -10.1), (1388, -10), (1381, -7.3), (1372, -2.6), (1366, -0.9), (1361, -0.8)])]))




# the rows of stands: the line across, then (number, foot of its tag on that line); "s": the stands south of the line
ROWS = [
    {"line": [(2930, 1157.6), (2950, 1152), (2962, 1148.5), (2975, 1146), (2985, 1144.6), (2995, 1143.2), (3008, 1141.8), (3020.5, 1141.7)],
     "up": {25: (2930.6, 1160.9), 24: (2937, 1159), 23: (2950, 1154.6), 22: (2968.4, 1149.9), 21: (2972.5, 1149.2)},
     "dn": {14: (2928.5, 1154.4), 13: (2937.7, 1151.4), 12: (2942.6, 1149.8), 11: (2959.6, 1144.4)}},
    {"line": [(2949, 1227.6), (3011, 1207.7)], "up": {35: (2950.3, 1231), 34: (2959, 1228.1), 33: (2972.1, 1224.1), 32: (2990, 1218.3), 31: (2994, 1217.1)},
     "dn": {25: (2950.5, 1223.5), 24: (2956.9, 1221.6), 23: (2970, 1217.3), 22: (2988, 1211.5), 21: (2992, 1210.2)}},
    {"line": [(2970, 1291.4), (3031, 1271.6)], "up": {45: (2970.5, 1294.6), 44: (2976.8, 1292.7), 43: (2992.5, 1287.7), 42: (3010.5, 1282), 41: (3014.4, 1280.8)},
     "dn": {35: (2968.6, 1288), 34: (2977.3, 1285.2), 33: (2990.4, 1281), 32: (3008.4, 1275.4), 31: (3012.4, 1274.1)}},
    {"line": [(2990, 1355.2), (3053.5, 1335.3)], "up": {51: (3030.7, 1346.1)},
     "dn": {45: (2989.2, 1352), 44: (2995, 1350), 43: (3011, 1345), 42: (3029, 1339.1), 41: (3032.8, 1337.8)}},
]
LETTERS = {1: "B", 2: "C", 3: "D"}
S = np.array([0.3048, 0.9524])                    # along the stands
E_ = np.array([0.9524, -0.3048])                  # across them, east


def cartellino(p, n, at, up, d=S):
    """The yellow tag of a stand, a house with its roof towards it."""
    at, d = np.asarray(at, float), np.asarray(d, float) * (1 if up else -1)
    r = np.array([d[1], -d[0]])
    g = Polygon([at + r * a + d * b for a, b in ((-1.55, -1.75), (1.55, -1.75), (1.75, 1.0), (0, 2.1), (-1.75, 1.0))])
    p.add(g.difference(t := testo(str(n), at - d * 0.2, d, 2.3, 0.75, 0.2)), GIALLO)
    p.add(t, NERO)


def riquadro(p, s, at, up, w=1.75, h=1.75, size=1.05):
    at, up = np.asarray(at, float), np.asarray(up, float) / np.hypot(*up)
    r = np.array([up[1], -up[0]])
    q = lambda k: Polygon([at + r * a * (w / 2 - k) + up * b * (h / 2 - k) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    p.add(q(0).difference(q(0.16)), GIALLO)
    p.add(testo(s, at, up, size, size * 0.4, size * 0.13), GIALLO)


def posto(p, n, a, b, solid, sides=(1, -1)):
    """A stand: its line from a to b with the number in a box near both ends and the two places to stop."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    L = np.hypot(*(b - a))
    d = (b - a) / L
    r = np.array([d[1], -d[0]])
    k0, k1 = 4.6, L - 4.6
    for s0, s1 in ((0, k0 - 1), (k0 + 1, k1 - 1), (k1 + 1, L)):
        p.linea([a + d * s0, a + d * s1], 0.17 if solid else 0.2, GIALLO, None if solid else (1.0, 0.75))
    riquadro(p, str(n), a + d * k0, -d)
    riquadro(p, str(n), a + d * k1, d)
    for s, up, side in ((0.28 * L, -d, sides[0]), (0.72 * L, d, sides[1])):
        q = a + d * s
        for o in (0.0, 0.75) if solid else (0.0,):
            p.linea([q + d * o * np.sign(d @ up), q + d * o * np.sign(d @ up) + r * side * 4.8], 0.17)
        p.add(testo("STOP", q + r * side * 3.0 - up * 1.15, up, 1.45, 0.5, 0.15, 0.55), GIALLO)


def attesa(p, a, b, d):
    """A runway holding position from a to b; d: towards the runway."""
    a, b, d = (np.asarray(q, float) for q in (a, b, d))
    for o in (0.0, 0.3):
        p.linea([a + d * o, b + d * o], 0.15)
    for o in (0.6, 0.9):
        p.linea([a + d * o, b + d * o], 0.15, GIALLO, (0.9, 0.9))


def piazzale(p):
    """Taxiways, apron and helicopter stands."""
    down, up = {}, {}
    for i, R in enumerate(ROWS):
        p.linea(R["line"])
        for k, sg in (("up", 1), ("dn", -1)):
            for n, at in R[k].items():
                cartellino(p, n, at, sg > 0)
                foot = np.asarray(at) - S * sg * 1.75
                l = LineString(R["line"])
                hit = l.intersection(LineString([foot, foot - S * sg * 6]))
                if not hit.is_empty:
                    p.linea([foot, np.array(shapely.get_coordinates(hit)[0])])
                (up if sg > 0 else down).setdefault(n, []).append(np.asarray(at) + S * sg * 4.2)
    for n in sorted(set(up) & set(down)):
        posto(p, n, up[n][0], down[n][0], n % 10 in (2, 4), (1, -1))
    p.linea(curva([(2927, 1150.2), (2925.8, 1147), (2922.6, 1143.6), (2920.6, 1140)]))
    for n, a, b, solid in ((14, (2920.4, 1139.4), (2913.5, 1118.2), False), (13, (2936.4, 1147.3), (2926, 1114.3), True), (12, (2941.2, 1145.7), (2930.8, 1112.8), False),
                           (11, (2958.3, 1140.3), (2948, 1107.3), True), (51, (3032, 1350), (3045.4, 1391), True)):
        a, b = np.array(a), np.array(b)
        d = (b - a) / np.hypot(*(b - a))
        p.linea([a, a + d * 3], 0.17, GIALLO, None if solid else (1.0, 0.75))
        p.linea([a + d * 5, b], 0.17, GIALLO, None if solid else (1.0, 0.75))
        riquadro(p, str(n), a + d * 4, -d)
        r = E_
        q = b - d * (6.0 if n != 51 else 3.5)
        p.linea([q, q + r * (4.8 if n != 51 else -4.8)], 0.17)
        p.add(testo("STOP", q + r * (3 if n != 51 else -3) + d * 1.2, -d, 1.45, 0.5, 0.15, 0.55), GIALLO)
        if n != 51:
            riquadro(p, str(n), b + d * 4.2 + r * (-0.5 if n != 14 else -1), -d, 2.1, 2.1, 1.3)
    # the taxiway that runs beside the runway
    A, B = np.array((3020.0, 1190.0)), np.array((3108.0, 1475.0))
    p.linea(np.vstack([curva([(3019.8, 1144.6), (3015.6, 1149.8), (3012.7, 1156), (3012, 1163), (3014.6, 1172.4)]), [A, B, A + (B - A) * (1503.5 - 1190) / 285.0]]))
    p.linea(curva([(3011.5, 1163.5), (3008.4, 1153), (3004, 1146.8), (2998, 1144), (2993, 1143.4)]))
    p.linea(np.vstack([[(3027.6, 1141.2), (3055, 1137.8)], curva([(3064, 1136.8), (3074, 1136.1), (3081, 1137.5), (3088.5, 1142.6)])]))
    p.linea(curva([(3063.5, 1136.9), (3070, 1134.4), (3075.5, 1130), (3079, 1124.5), (3081.5, 1118)]))
    for i, c in LETTERS.items():
        q = np.array(ROWS[i]["line"][-1], float)
        p.linea(curva([q, q + (4, 0.0), q + (8.0, 0.5)]))
        p.linea(curva([q, q + (4, -2.4), q + (7.2, -5.6)]))
        riquadro(p, c, q + (11.0, 1.7), (-0.45, 0.89), 3.2, 3.0, 1.7)
        riquadro(p, c, q + (8.5, -8.0), (-0.89, -0.45), 3.2, 3.0, 1.7)
        p.linea(curva([q + (13.6, 3.6), q + (16.6, 7.2), q + (18.6, 12.6)]))
        p.linea(curva([q + (9.7, -10.8), q + (10.3, -15), q + (9.6, -20.6)]))
    q = np.array((3074.0, 1400.6))
    p.linea(curva([q, q + (5, 0.1), q + (8.2, 0.8)]))
    p.linea(curva([q, q + (3.4, -2.6), q + (5.6, -5)]))
    riquadro(p, "E", (3084.8, 1402.6), (-0.45, 0.89), 3.2, 3.0, 1.7)
    riquadro(p, "E", (3080.8, 1393.2), (-0.89, -0.45), 3.2, 3.0, 1.7)
    cartellino(p, 61, (3070.6, 1401.6), False, E_)
    p.linea([(3066.4, 1403), (3042.8, 1410.4)])
    p.linea(np.vstack([curva([(3038.6, 1411.6), (3033.5, 1412.5), (3028.4, 1410.4), (3024, 1405)]), curva([(3005.5, 1378), (2998.4, 1367.6), (2996, 1361.5), (2997.6, 1355.6), (3002.6, 1351.3)])]))
    riquadro(p, "61", (3040.5, 1411.1), E_)
    p.linea([(3047.5, 1408.8), (3046.1, 1404.4)], 0.17)
    p.linea([(2969.5, 1349.6), (2994, 1384.4), (3033, 1440.3)])
    # the runway holding positions
    d = np.array((0.9914, 0.1305))
    attesa(p, (3027.6, 1155.2), (3024.9, 1132.6), d)
    at = np.array((3022.9, 1141.7))
    g = Polygon([at + d * a + np.array((-d[1], d[0])) * b for a, b in ((-1.9, -2.6), (1.9, -2.6), (1.9, 2.6), (-1.9, 2.6))])
    t = testo("19-01", at, -d, 1.9, 0.72, 0.24, 0.4)
    p.add(g.difference(t), ROSSO)
    p.add(t, BIANCO)
    attesa(p, (3140.4, 1497.2), (3133.4, 1475.4), E_)
    at = np.array((3135.0, 1488.2))
    g = Polygon([at + E_ * a + S * b for a, b in ((-1.9, -2.6), (1.9, -2.6), (1.9, 2.6), (-1.9, 2.6))])
    t = testo("19-01", at, -E_, 1.9, 0.72, 0.24, 0.4)
    p.add(g.difference(t), ROSSO)
    p.add(t, BIANCO)
    for a, b in (((3009, 1180.4), (3023.4, 1175.6)), ((2985.3, 1152.4), (2983.2, 1136.4))):
        p.linea([a, b], 0.3, GIALLO, (1.0, 0.75))
        p.linea([np.array(a) + (np.array(b) - a) / np.hypot(*(np.array(b) - a)), b], 0.3, NERO, (0.75, 1.0))
    # taxiway to the north stands
    p.linea(np.vstack([[(3139, 1486.3), (3172, 1476)], curva([(3179, 1473.8), (3184.6, 1470), (3188, 1463.4), (3189, 1455)])]))
    p.linea(curva([(3174, 1475.4), (3181, 1473.8), (3188, 1474.4), (3194.5, 1477.6), (3199, 1482)]))
    p.linea(np.vstack([[(3131.8, 1488.4), (3118, 1492.8)]]))
    p.linea(curva([(3131.8, 1488.3), (3124, 1487.8), (3117.6, 1484.4), (3113.2, 1480), (3110.6, 1476)]))
    p.linea(curva([(3131.8, 1488.6), (3125, 1491.6), (3121, 1496), (3120, 1502)]))
    p.linea(np.vstack([curva([(3110.6, 1495.6), (3104, 1497.2), (3097, 1499.4), (3090, 1503.6)]), [(3067.3, 1519.6)]]))
    p.linea(curva([(3090, 1503.6), (3098, 1499), (3104, 1494.4), (3108.6, 1488.6)]))
    p.linea(curva([(3111, 1483), (3111.6, 1479.6), (3111.4, 1476.6)]))
    p.linea([(3065.6, 1517.4), (3069, 1522.6)], 0.17)
    cartellino(p, 71, (3113.6, 1494.4), False, E_)
    cartellino(p, 71, (3110.4, 1485.4), True, (-0.62, 0.785))
    # helicopters
    for n, c, r in ((1, (3056, 1407), 4.6), (2, (3063, 1433), 4.7), (3, (3072, 1454.4), 4.1), (4, (3078.8, 1475.2), 4.1)):
        c = np.array(c)
        p.add(Point(c).buffer(r, 12).difference(Point(c).buffer(r - 0.5, 12)), GIALLO)
        if n > 1:
            p.add(testo("H", c, S, 2.5, 1.5, 0.4), GIALLO)
        riquadro(p, str(n), c + E_ * (r + 1.3), -S, 2.6, 2.4, 1.4)
    # what must stay free round the planes: red lines
    rosso = [[(2908, 1143.8), (2964.4, 1126), (2957.4, 1104.2)], [(2927, 1179.8), (2961, 1168), (2989, 1163.6), (2996.6, 1192.1), (2936, 1211.4)],
             [(2945.4, 1249), (3008.4, 1229.2), (3017, 1256), (2952.4, 1276.6)], [(2963.6, 1313.6), (3029, 1293), (3037.4, 1320), (3014.8, 1326.8), (3008, 1337), (2975, 1347.4)],
             [(3033, 1395.2), (3058.8, 1386.6), (3049.2, 1357), (3018, 1366.6), (3021.6, 1380), (3033, 1395.2)],
             [(3061.8, 1414.8), (3067.4, 1413.2), (3066, 1408.6)], [(3044, 1405), (3041.6, 1400.6), (3046.4, 1399)], [(3056.6, 1395.8), (3061.4, 1394.2), (3062.8, 1399)]]
    for l in rosso:
        p.linea(l, 0.11, ROSSO)
    bordo = [(2950.6, 1093), (2951, 1098.4), (2949.4, 1103.6), (2945.6, 1107.4), (2925, 1113.8), (2907, 1119.4), (2903.6, 1121.8), (2902.6, 1126), (2908, 1143),
             (2910.4, 1146.4), (2916.4, 1151), (2919.4, 1156.6), (2925, 1175), (2937.4, 1217.6), (2942, 1243.6), (2945, 1251), (2958, 1296.8), (2966, 1322), (2975, 1348.4),
             (2981, 1362), (2986, 1370.6), (3016, 1415), (3033, 1439)]
    p.linea(bordo, 0.2, BIANCO)
    p.linea(LineString(bordo).offset_curve(-0.24).coords, 0.11, ROSSO)
    # cars by the terminal, the lines at the gates of the service roads
    for k in range(4):
        a = np.array((2927.4, 1218.2)) + np.array((1.2, 3.9)) * k
        p.linea([a, a + (4.4, -1.35)], 0.12, BIANCO)
    p.linea([(2931.8, 1216.9), (2935.4, 1228.6)], 0.12, BIANCO)
    for a, b in (((3296.9, 1652.3), (3298.7, 1659.2)), ((3363.4, 2129.2), (3366.3, 2132.8)), ((3432.4, 2080.4), (3435.4, 2083.8))):
        p.linea([a, b], 0.45, BIANCO)
    for a in ((2935.3, 1241.4), (2934.3, 1237.8), (2933.3, 1234.3), (2927.6, 1211.4)):
        a = np.array(a)
        p.linea([a, a + E_ * 2.2], 0.14)
        p.add(Polygon([a + E_ * 4.4, a + E_ * 2.0 + S * 0.42, a + E_ * 2.0 - S * 0.42]), GIALLO)


# ------------------------------------------------------------------ laying it down
def posa(X, polys):
    """The polygons cut along the plane triangles X (k, 3, 2): (m, 3, 2) and the triangle each lies in."""
    P = [g for p in polys for g in shapely.get_parts(p) if g.geom_type == "Polygon" and g.area > 1e-4]
    if not P:
        return np.zeros((0, 3, 2)), np.zeros(0, int)
    F = shapely.polygons(X)
    a, b = shapely.STRtree(F).query(P, predicate="intersects")
    out, src = [], []
    for g, k in zip(shapely.intersection(np.array(P, object)[a], F[b]), b):
        for r in shapely.get_parts(g):
            if r.geom_type == "Polygon" and r.area > 2e-5:
                for t in shapely.constrained_delaunay_triangles(r).geoms:
                    if t.area > 1e-5:
                        out.append(np.asarray(t.exterior.coords)[:3])
                        src.append(k)
    q = np.array(out)
    e, f = q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]
    back = e[:, 0] * f[:, 1] - e[:, 1] * f[:, 0] < 0
    q[back] = q[back][:, [0, 2, 1]]
    return q, np.array(src, int)


def sopra(X3, q, src, lift):
    """The pieces q on their triangles X3 (k, 3, 3), `lift` over them."""
    t = X3[src]
    e, f = t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]
    cr = (e[:, 0] * f[:, 1] - e[:, 1] * f[:, 0])[:, None]
    d = q - t[:, None, 0, :2]
    a = (d[..., 0] * f[:, None, 1] - d[..., 1] * f[:, None, 0]) / cr
    b = (e[:, None, 0] * d[..., 1] - e[:, None, 1] * d[..., 0]) / cr
    return np.concatenate([q, (t[:, None, 0, 2] + a * e[:, None, 2] + b * f[:, None, 2] + lift)[..., None]], -1)


def pezzi(slab=None):
    """[(kind, chunk, material, V, N, UV, C)] of everything that lies on the ground."""
    s = slab or Slab()
    X = s.mesh()
    X3 = s.lift(X)
    N3 = s.normal(X)
    out = []
    ku = np.floor(UV(X.mean(1))[0] / CHUNK).astype(int)
    for k in np.unique(ku):
        m = ku == k
        out.append(("slab", k, PISTA, X3[m], N3[m], np.stack(UV(X[m]), -1) / 4.0, s.colour(X[m])))
    inner = shapely.contains_xy(s.poly.buffer(0.01), X[..., 0], X[..., 1]).all(1)
    X, X3 = X[inner], X3[inner]
    shapely.prepare(s.poly)
    p = Vernice()
    pista(p)
    piazzale(p)
    done = []

    def lay(mat, polys, lift, col, uv):
        q, src = posa(X, polys)
        V = sopra(X3, q, src, lift)
        ku = np.floor(UV(q.mean(1))[0] / CHUNK).astype(int)
        for k in np.unique(ku):
            m = ku == k
            C = np.ones((int(m.sum()), 3, 4))
            C[..., :3] = np.asarray(col, float) / 255
            out.append(("paint", k, mat, V[m], s.normal(q[m]), uv(q[m]), C))
    over = shapely.union_all([shapely.union_all(g) for c, g in p.G.items() if c == NERO])
    for col, G in p.G.items():
        lay(VERNICE, [shapely.union_all(G) if col == NERO else shapely.union_all(G).difference(over)], LIFT, col,
            lambda q: np.stack(UV(q), -1) / 5.0)
    done.append(over)
    # tyre rubber where the planes touch down, dark patches round the lights of the centre line
    for u0, u1 in ((150.0, 420.0), (1100.0, 830.0)):
        r = Polygon(W(np.array([u0, u1, u1, u0]), np.array([-5.2, -5.2, 4.8, 4.8])))
        lay(GOMMA, [r], LIFT * 0.5, (255, 255, 255), lambda q, a=u0, b=u1: np.stack([(UV(q)[1] + 5.2) / 10.0, (UV(q)[0] - a) / (b - a)], -1))
    lay(TOPPA, [Polygon(W(np.array([u - 3, u + 3, u + 3, u - 3]), np.array([-2.1, -2.1, -0.4, -0.4]))) for u in range(19, 1400, 30)], LIFT * 0.5,
        (255, 255, 255), lambda q: np.stack(UV(q), -1) / 4.0)
    return out


def strisciate(rng, w=256, h=2048):
    """The opacity of the tyre marks, 10 m across and 270 m along (row 0 is the far end of the picture's v axis)."""
    a = np.zeros((h, w), np.float32)
    for _ in range(420):
        x = rng.normal(0.5 + rng.choice((-0.17, 0.17)), 0.085) * w
        y = np.clip(rng.gamma(4.0, 0.085), 0.03, 0.97) * h
        L, d = rng.uniform(40, 330), rng.uniform(1.0, 3.2)
        k = np.arange(max(0, int(y - L / 2)), min(h, int(y + L / 2)))
        t = np.clip(np.sin(np.pi * (k - (y - L / 2)) / L), 0, 1) ** 0.6
        for j in range(max(0, int(x - 5)), min(w, int(x + 6))):
            a[k, j] += np.clip(1.4 - abs(j - x) / d, 0, 1) * t * rng.uniform(0.10, 0.34)
    y = np.linspace(0, 1, h)[:, None]
    x = np.linspace(-1, 1, w)[None]
    a = np.minimum(a + 0.22 * np.exp(-((y - 0.32) / 0.2) ** 2) * np.exp(-(x / 0.55) ** 4), 0.86)
    return a * np.clip(y / 0.04, 0, 1) * np.clip((1 - y) / 0.2, 0, 1) * np.clip((1 - np.abs(x)) / 0.12, 0, 1)


def immagini(rng):
    """The pictures: the runway's asphalt (4 m), the worn paint's opacity (5 m), the tyre marks."""
    from PIL import Image
    n = 1024
    f = lambda k, amp: nd.zoom(rng.normal(0, 1, (k, k)), n / k, order=1, mode="grid-wrap", grid_mode=True)[:n, :n] * amp
    g = 205 + f(512, 13) + f(256, 9) + f(64, 4) + f(8, 2.5) + rng.normal(0, 7, (n, n))
    g[rng.random((n, n)) < 0.012] -= 60                                            # dark stones
    g[rng.random((n, n)) < 0.010] += 30
    y = np.arange(n)
    g -= 9 * (np.sin(2 * np.pi * y / n * 100) > 0.75)[None, :]                     # the grooves across the runway, every 4 cm (u is the picture's x)
    out = {"pista": Image.fromarray(np.clip(np.stack([g, g * 0.997, g * 0.985], -1), 0, 255).astype(np.uint8))}
    m = 512
    h = lambda k, amp: nd.zoom(rng.normal(0, 1, (k, k)), m / k, order=1, mode="grid-wrap", grid_mode=True)[:m, :m] * amp
    o = 0.80 + h(16, 0.10) + h(64, 0.10) + h(256, 0.13) - 0.45 * (h(128, 1.0) > 2.1)
    out["vernice_o"] = Image.fromarray((np.clip(o, 0.12, 0.97) * 255).astype(np.uint8))
    s = strisciate(rng)
    out["gomma_o"] = Image.fromarray((s[::-1] * 255).astype(np.uint8))
    out["bianco"] = Image.new("RGB", (8, 8), (255, 255, 255))
    return out


def materiali(url):
    """url: where the step puts the pictures. The relief of the asphalt is the game's own."""
    A = "/assets/materials/tileable/concrete/italy_asphalt/"
    det = {"detailNormalMap": A + "t_macro_asphalt_nm.normal.png", "detailScale": [0.1, 0.1]}
    tr = {"translucent": True, "translucentZWrite": True, "castShadows": False}

    def film(name, col, op, rough, vert=False):
        return bng.material(name, color_map=url + "bianco.color.png", base_color=col, roughness=rough, detail={"opacityMap": url + op}, vert_color=vert, extra=tr)
    return [bng.material(PISTA, color_map=url + "pista.color.png", normal_map=A + "t_asphalt_nm.normal.png", roughness_map=A + "t_asphalt_r.data.png",
                         ao_map=A + "t_asphalt_ao.data.png", vert_color=True, detail=det, ground_type="ASPHALT"),
            film(VERNICE, (1, 1, 1, 1), "vernice_o.data.png", 0.7, True),
            film(GOMMA, (0.018, 0.018, 0.02, 1), "gomma_o.data.png", 0.75),
            bng.material(TOPPA, color_map=url + "pista.color.png", base_color=(0.27, 0.27, 0.28, 1), normal_map=A + "t_asphalt_nm.normal.png", roughness=0.85,
                         extra={"castShadows": False})]
