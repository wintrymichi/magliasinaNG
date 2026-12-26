"""The Verzasca dam (Contra) by hand, zone ti_0_3 (2026-12-26, michi's list, number 3).

The automatic build has the dam only as a step of the terrain: a 1.5 m grid with a 200 m drop, rock pieces stuck to it, the
lake's surface coming out of the front. Here it is the double curved arch: body, crest road, the two spillways with their
six openings and chutes, the lift tower on the lake side, the platform of the bungee jumpers.

Frame: polar round the centre of the crest's circle, fitted to the survey's crest (radius R). a: angle in degrees from
east, counter-clockwise (small = left bank, the Contra side with the Cantonale; large = right bank); d: metres out of the
circle, positive towards the lake; z absolute. The edges of the carriageway, the side walks, the spillways (GATES), the tower
and the platform are read off the survey's polygons; height, crest and foot thickness off the published data (220 m, 380 m,
7 m, 25 m); the curve between crest and lake off the terrain model (docs/verzasca_foto.md).

The terrain keeps a core inside the body: seen from far away, before the shape is there, the valley stays shut.

A no-op outside its zone (kind "diga" in dati/luoghi_ticino.json) and on a level that has it (DONE).
A finishing step of build_level.py (FINISH "diga_verzasca", after rock_faces, whose rocks
it clears off the dam).
"""
import json
import math
import os
import sys

import numpy as np
import shapely

import bng
import case_kit as kit
import diga_dintorni as side
import luoghi
from breno import Frame
from config import LEVEL_NAME

DONE = "diga_verzasca.json"
GROUP = "diga_verzasca"
C, R = (-2022.73, 22535.015), 214.32
CREST = 473.5                          # m: the carriageway
FOOT = 258.0                           # m: the bed of the river under the dam
MID = 83.7                             # deg: the axis, the middle between the spillways
ENDS = (40.0, 127.7)                   # deg: the shape; beyond it the road is the level's
GATES = ((40.4, 53.4), (113.9, 127.0))  # deg: the spillways
OPENINGS = 6
SILL = 470.0                           # m: the full lake flows over from here
SLAB = 0.7                             # m: the bridge over the openings
DECK_LIFT = 0.02                       # m over the old road, which ends under the first metre of the new one
OLD = (40.6, 127.1)                    # deg: the level's own road goes between these
LOW_VIEW = 404.0                       # m: the lake side is drawn down to here (the lake is at 416.9)

# edges of the carriageway and of the walks beside it (d over a)
A_ = (40.0, 44.0, 48.0, 53.3, 54.7, 64.0, 84.0, 100.0, 112.7, 114.0, 119.0, 124.0, 127.7)
LO = (-1.3, -0.4, -0.8, -1.6, -2.2, -2.8, -3.5, -3.2, -2.4, -2.0, -1.0, -0.4, -1.2)
HI = (5.0, 4.0, 3.2, 2.2, 3.8, 3.2, 2.6, 2.9, 3.6, 2.2, 3.0, 4.2, 4.9)
OUT_LO = (-2.7, -1.4, -1.7, -2.5, -3.2, -3.7, -4.3, -4.0, -3.4, -3.0, -2.0, -1.4, -2.6)
OUT_HI = (5.6, 4.6, 3.8, 2.8, 5.3, 4.6, 4.2, 4.5, 5.2, 2.8, 3.6, 4.8, 5.5)
KERB = 0.13                            # m: the walks over the carriageway
# the level's road leans towards the valley where it meets the dam: (z at d = 0, rise a metre of d) at the two ends
LEAN = ((473.33, 0.0755), (473.25, 0.070))
BLEND = 5.0                            # deg: from there to the level carriageway of the crest
# beside the approach roads: the outer edge of the level's walk with its height (the railing goes on there) ...
WALKS = (((28.0, -22.2, 474.50), (30.0, -19.5, 474.10), (32.0, -16.4, 473.80), (34.0, -12.7, 473.53), (35.0, -11.0, 473.46), (36.0, -9.1, 473.38),
          (37.0, -6.9, 473.32), (38.0, -5.2, 473.28), (39.0, -3.9, 473.28), (40.0, -2.85, 473.31)),
         ((127.7, -2.75, 473.28), (128.0, -2.95, 473.28), (129.0, -4.05, 473.27), (130.0, -5.05, 473.28), (131.0, -5.95, 473.30),
          (132.0, -6.8, 473.31), (133.0, -7.55, 473.39), (134.0, -8.4, 473.41), (135.0, -8.95, 473.60)))
# ... and the lay-bys on the lake side: a, road's edge, outer edge, z at the road, z outside
YARDS = (((35.2, -0.6, 4.6, 473.50, 473.68), (36.0, 0.3, 6.0, 473.55, 473.68), (37.0, 1.6, 6.3, 473.62, 473.68), (38.0, 2.9, 6.2, 473.64, 473.67),
          (39.0, 4.0, 5.7, 473.64, 473.66), (39.6, 4.7, 5.3, 473.65, 473.66)),
         ((128.4, 4.6, 5.1, 473.56, 473.58), (129.0, 4.2, 5.3, 473.61, 473.63), (130.0, 3.5, 6.0, 473.64, 473.68), (131.0, 2.5, 6.8, 473.69, 473.80),
          (132.0, 1.7, 7.8, 473.73, 473.98), (133.0, 1.2, 8.6, 473.77, 474.05), (133.8, 0.6, 8.6, 473.83, 474.10)))
SILL_HI = 6.0                          # m (d): the lake side of the piers and of the sill
CHUTE = ((-2.0, 470.0), (-3.0, 468.6), (-4.2, 464.0), (-6.0, 455.5), (-8.0, 447.5), (-10.0, 440.0), (-13.0, 428.5), (-16.0, 419.0),
         (-19.0, 412.5), (-22.0, 408.6), (-25.0, 407.0), (-27.0, 407.4))   # d, z of the slide's middle, with its lip
CONCRETE, DARK, PALE = (188, 186, 178), (150, 149, 142), (204, 202, 195)
STEEL = (150, 155, 158)
BODY, CEMENT, METAL = "mp_kit_muro", "mp_kit_cemento", "mp_kit_metal"
ROAD = "mp_road_asphalt"


def edge(T, a):
    return np.interp(a, A_, T)


def xy(a, d):
    t = np.radians(a)
    return C[0] + (R + d) * np.cos(t), C[1] + (R + d) * np.sin(t)


def P(a, d, z):
    x, y = xy(np.asarray(a, float), np.asarray(d, float))
    return np.stack(np.broadcast_arrays(x, y, np.asarray(z, float)), -1)


def polar(x, y):
    x, y = np.asarray(x, float) - C[0], np.asarray(y, float) - C[1]
    return np.degrees(np.arctan2(y, x)), np.hypot(x, y) - R


def deg(m, d=0.0):
    """Degrees of m metres along the crest."""
    return math.degrees(m / (R + d))


def in_gate(a, grow=0.0):
    a = np.asarray(a, float)
    return np.any([(a > g[0] - grow) & (a < g[1] + grow) for g in GATES], 0)


def smooth_edge(T, a):
    """The edge of the body: the walks' edges without the jogs beside the spillways."""
    return np.interp(a, (40, 53, 64, 84, 100, 114, 127.7), T)


def deck(a, d):
    """The height of the carriageway: level on the crest, towards the ends it turns into the lean of the roads that arrive."""
    a, d = np.broadcast_arrays(np.asarray(a, float), np.asarray(d, float))
    z = np.full(a.shape, CREST + DECK_LIFT)
    for (z0, k), end, s in zip(LEAN, ENDS, (1, -1)):
        t = np.clip(1.0 - (a - end) * s / BLEND, 0.0, 1.0)
        z = z + t * t * (3 - 2 * t) * (z0 + k * d - CREST - DECK_LIFT)
    return z


def lake_side(a, z):
    """d of the lake side of the body: it leans out over the lake, most in the middle."""
    D = np.maximum(CREST - np.asarray(z, float), 0.0)
    lean = np.exp(-((np.asarray(a, float) - MID) / 25.0) ** 2)
    return smooth_edge((5.6, 5.4, 4.6, 4.2, 4.5, 5.2, 5.6), a) + (0.235 * D - 0.00075 * D * D) * lean


def valley_side(a, z):
    """d of the front: the lake side less the thickness, 8.5 m at the crest and 25.5 m at the foot."""
    D = np.maximum(CREST - np.asarray(z, float), 0.0)
    top = smooth_edge((5.6, 5.4, 4.6, 4.2, 4.5, 5.2, 5.6), a) - smooth_edge((-3.2, -3.2, -3.7, -4.3, -4.0, -3.4, -3.2), a)
    return lake_side(a, z) - top - 17.0 * (D / 215.0) ** 0.85


def chute_z(d):
    dd, zz = np.array(CHUTE).T
    return np.interp(d, dd[::-1], zz[::-1])


# ------------------------------------------------------------------ the mesh
class Diga:
    KEEP_WALLS = True
    ZLO, ZHI = 1e6, 1e6
    F = Frame((0.0, 0.0), (1.0, 0.0))

    def outline(self):
        x, y = xy(MID, 0.0)
        return shapely.Point(x, y).buffer(1.0)

    # -- helpers
    def grid(self, mesh, mat, G, uv, col, toward):
        """A curved face from a grid of points (n, m, 3) with soft normals on the side of `toward` (n, m, 3 or 3)."""
        G = np.asarray(G, float)
        n = np.cross(np.gradient(G, axis=0), np.gradient(G, axis=1))
        n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-9)
        flip = (n * np.broadcast_to(toward, n.shape)).sum(-1).mean() < 0
        n = -n if flip else n
        i, j = np.meshgrid(np.arange(G.shape[0] - 1), np.arange(G.shape[1] - 1), indexing="ij")
        i, j = i.ravel(), j.ravel()
        a, b, c, d = (i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)
        t = [(a, d, c), (a, c, b)] if flip else [(a, b, c), (a, c, d)]
        I = np.concatenate([np.stack([q[0] for q in k], 1) for k in t]).ravel()
        J = np.concatenate([np.stack([q[1] for q in k], 1) for k in t]).ravel()
        c4 = np.broadcast_to(np.append(np.asarray(col, float), 255.0) / 255.0, (len(I), 4))
        D = mesh.parts.setdefault(mat, ([], [], [], []))
        for lst, v in zip(D, (G[I, J], n[I, J], np.asarray(uv, float)[I, J], c4)):
            lst.append(np.array(v))

    def strip(self, mesh, mat, aa, d0, d1, z0, z1, col, tile=4.0, toward=(0, 0, 1)):
        """A band along the crest between (d0, z0) and (d1, z1), each a number or one a point of aa."""
        aa = np.asarray(aa, float)
        d0, d1, z0, z1 = (np.broadcast_to(np.asarray(v, float), aa.shape) for v in (d0, d1, z0, z1))
        G = np.stack([P(aa, d0, z0), P(aa, d1, z1)], 1)
        s = np.radians(aa) * R / tile
        w = np.hypot(d1 - d0, z1 - z0) / tile
        self.grid(mesh, mat, G, np.stack([np.c_[s, 0 * s], np.c_[s, w]], 1), col, toward)

    def bar(self, mesh, mat, aa, d0, d1, z0, z1, col, tile=4.0, faces="tblr"):
        """A curved bar along the crest: t top, b bottom, l lake side (d1), r valley side (d0)."""
        aa = np.asarray(aa, float)
        out = P(aa, 1.0, 0.0) - P(aa, 0.0, 0.0)
        out = np.stack([out, out], 1)
        if "t" in faces:
            self.strip(mesh, mat, aa, d0, d1, z1, z1, col, tile)
        if "b" in faces:
            self.strip(mesh, mat, aa, d0, d1, z0, z0, col, tile, (0, 0, -1))
        if "l" in faces:
            self.strip(mesh, mat, aa, d1, d1, z0, z1, col, tile, out)
        if "r" in faces:
            self.strip(mesh, mat, aa, d0, d0, z0, z1, col, tile, -out)

    def block(self, mesh, mat, a, w, d0, d1, z0, z1, col, tile=4.0, skip=()):
        """An upright block w metres wide at the angle a. skip: 'top', 'bottom', 'lake', 'valley', 'left', 'right'."""
        c0 = P(a, 0.0, 0.0)[:2]
        n = P(a, 1.0, 0.0)[:2] - c0
        t = np.array([-n[1], n[0]])
        q = lambda s, d, z: np.array([*(c0 + t * s + n * d), z])
        h = w / 2
        N, T = np.array([*n, 0]), np.array([*t, 0])
        F = {"top": ([(-h, d0, z1), (h, d0, z1), (h, d1, z1), (-h, d1, z1)], (0, 0, 1), w, d1 - d0),
             "bottom": ([(-h, d0, z0), (h, d0, z0), (h, d1, z0), (-h, d1, z0)], (0, 0, -1), w, d1 - d0),
             "lake": ([(-h, d1, z0), (h, d1, z0), (h, d1, z1), (-h, d1, z1)], N, w, z1 - z0),
             "valley": ([(-h, d0, z0), (h, d0, z0), (h, d0, z1), (-h, d0, z1)], -N, w, z1 - z0),
             "left": ([(h, d0, z0), (h, d1, z0), (h, d1, z1), (h, d0, z1)], T, d1 - d0, z1 - z0),
             "right": ([(-h, d0, z0), (-h, d1, z0), (-h, d1, z1), (-h, d0, z1)], -T, d1 - d0, z1 - z0)}
        for k, (pts, nn, lu, lv) in F.items():
            if k not in skip:
                mesh.quad(mat, [q(*p) for p in pts], nn, [(0, 0), (lu / tile, 0), (lu / tile, lv / tile), (0, lv / tile)], col)

    # -- the parts
    def build(self, A, g):
        self.body()
        self.crest()
        self.yards()
        for gate in GATES:
            self.spillway(gate)
        self.tower(A)
        self.platform(A)

    def body(self):
        s = lambda a: (a - GATES[0][1]) / (GATES[1][0] - GATES[0][1])
        aa = np.linspace(GATES[0][1], GATES[1][0], 74)
        zz = np.concatenate([np.linspace(FOOT - 6, 440, 27), np.linspace(446, CREST - 0.9, 6)])
        a, z = np.meshgrid(aa, zz, indexing="ij")
        out = P(a, 1.0, 0.0) - P(a, 0.0, 0.0)
        self.grid(self.m, BODY, P(a, valley_side(a, z), z), np.stack([s(a), (z - 252.0) / (CREST - 252.0)], -1), (255, 255, 255), -out)
        aa = np.linspace(*ENDS, 100)
        zz = np.linspace(LOW_VIEW, SILL - 1.0, 14)
        a, z = np.meshgrid(aa, zz, indexing="ij")
        out = P(a, 1.0, 0.0) - P(a, 0.0, 0.0)
        self.grid(self.m, CEMENT, P(a, lake_side(a, z), z), np.stack([np.radians(a) * R / 12, z / 12], -1), CONCRETE, out)
        aa = np.linspace(GATES[0][1], GATES[1][0], 74)
        out = P(aa, 1.0, 0.0) - P(aa, 0.0, 0.0)
        self.strip(self.m, CEMENT, aa, lake_side(aa, SILL - 1), edge(OUT_HI, aa), SILL - 1, CREST - 0.9, CONCRETE, 12.0, np.stack([out, out], 1))

    def crest(self):
        aa = np.unique(np.r_[np.linspace(*ENDS, 110), A_[1:-1]])
        lo, hi, olo, ohi = (edge(T, aa) for T in (LO, HI, OUT_LO, OUT_HI))
        out = P(aa, 1.0, 0.0) - P(aa, 0.0, 0.0)
        out = np.stack([out, out], 1)
        k = np.linspace(0, 1, 5)
        d = lo[:, None] * (1 - k) + hi[:, None] * k
        a = np.repeat(aa[:, None], 5, 1)
        self.grid(self.m, ROAD, P(a, d, deck(a, d)), np.stack([np.radians(a) * R / 5, d / 5], -1), (255, 255, 255), (0, 0, 1))
        away = np.clip(np.minimum(aa - ENDS[0], ENDS[1] - aa) / deg(1.8), 0, 1)     # the lake side's walk begins on the dam
        for i, o, s, up in ((lo, olo, 1, KERB), (hi, ohi, -1, KERB * away)):        # the raised edges with their kerbs
            zi = deck(aa, i)
            self.strip(self.m, CEMENT, aa, o, i, zi + up, zi + up, PALE)
            self.strip(self.m, CEMENT, aa, i, i, zi - 0.1, zi + up, PALE, 4.0, s * out)
        # the edge of the crest over the front and over the lake
        zl, zh = deck(aa, lo) + KERB, deck(aa, hi) + KERB * away
        self.bar(self.m, CEMENT, aa, olo - 0.35, olo, CREST - 0.9, zl, PALE, faces="tbr")
        self.bar(self.m, CEMENT, aa, ohi, ohi + 0.35, CREST - 0.9, zh, PALE, faces="tbl")
        for e in (0, -1):                                                           # closed towards the banks
            for u, v, zz in ((olo[e] - 0.35, lo[e], zl[e]), (hi[e], ohi[e] + 0.35, zh[e])):
                n = P(aa[e], 0, 0) - P(aa[e] + (0.1 if e == 0 else -0.1), 0, 0)
                self.m.quad(CEMENT, [P(aa[e], u, CREST - 0.9), P(aa[e], v, CREST - 0.9), P(aa[e], v, zz), P(aa[e], u, zz)], n / np.linalg.norm(n),
                            [(0, 0), (0.4, 0), (0.4, 0.3), (0, 0.3)], PALE)
        self.railing(aa, ohi + 0.15, zh)
        (e, w) = (np.array(v).T for v in WALKS)                                     # one railing on the valley side, road to road
        ea, wa = np.linspace(28.6, 39.7, 24), np.linspace(128.0, 135.0, 15)
        k = (aa > 40.3) & (aa < 127.4)
        self.railing(np.r_[ea, aa[k], wa], np.r_[np.interp(ea, e[0], e[1] + 0.12), olo[k] - 0.15, np.interp(wa, w[0], w[1] + 0.12)],
                     np.r_[np.interp(ea, e[0], e[2]), zl[k], np.interp(wa, w[0], w[2])])

    def yards(self):
        """The two lay-bys beside the approach roads, each with a low wall towards the lake."""
        for Y in YARDS:
            t = np.array(Y).T
            aa = np.linspace(t[0][0], t[0][-1], 22)
            i, o, z0, z1 = (np.interp(aa, t[0], v) for v in t[1:])
            k = np.linspace(0, 1, 5)
            a = np.repeat(aa[:, None], 5, 1)
            mix = lambda u, v: u[:, None] * (1 - k) + v[:, None] * k
            d = mix(i - 0.25, o)
            self.grid(self.m, ROAD, P(a, d, mix(z0 + 0.01, z1)), np.stack([np.radians(a) * R / 5, d / 5], -1), (255, 255, 255), (0, 0, 1))
            self.bar(self.m, CEMENT, aa, o - 0.02, o + 0.33, z1 - 2.5, z1 + 0.8, CONCRETE, 6.0, faces="tlr")
            for e, q in ((0, -1), (-1, 1)):
                n = P(aa[e] + 0.1 * q, 0, 0) - P(aa[e], 0, 0)
                self.m.quad(CEMENT, [P(aa[e], o[e] - 0.02, z1[e] - 2.5), P(aa[e], o[e] + 0.33, z1[e] - 2.5), P(aa[e], o[e] + 0.33, z1[e] + 0.8),
                                     P(aa[e], o[e] - 0.02, z1[e] + 0.8)], n / np.linalg.norm(n), [(0, 0), (0.06, 0), (0.06, 0.55), (0, 0.55)], CONCRETE)

    def railing(self, aa, dd, z, step=2.0, h=1.1):
        """Steel posts with three rails; the rails are solid."""
        z = np.broadcast_to(np.asarray(z, float), np.shape(aa))
        n = int((aa[-1] - aa[0]) / deg(step))
        for a in np.linspace(aa[0] + 0.1, aa[-1] - 0.1, n):
            d, z0 = float(np.interp(a, aa, dd)), float(np.interp(a, aa, z))
            self.block(self.d, METAL, a, 0.06, d - 0.03, d + 0.03, z0, z0 + h, STEEL, skip=("bottom", "top"))
        for zz, r in ((z + h - 0.03, 0.03), (z + h * 0.62, 0.018), (z + h * 0.3, 0.018)):
            self.bar(self.m, METAL, aa, dd - r, dd + r, zz - r, zz + r, STEEL)

    def spillway(self, gate):
        inner = gate[1] if gate[0] < MID else gate[0]
        outer = gate[0] if gate[0] < MID else gate[1]
        aa = np.linspace(*gate, 28)
        # the slide, from the sill to the lip
        dd = np.array([c[0] for c in CHUTE])
        a, d = np.meshgrid(aa, dd, indexing="ij")
        z = chute_z(d)
        s = np.r_[0, np.cumsum(np.hypot(np.diff(dd), np.diff(chute_z(dd))))]
        uv = np.stack([np.radians(a) * R / 12, np.broadcast_to(-s / 12, a.shape)], -1)
        self.grid(self.m, CEMENT, P(a, d, z), uv, CONCRETE, (0, 0, 1))
        out = P(aa, 1.0, 0.0) - P(aa, 0.0, 0.0)
        out = np.stack([out, out], 1)
        self.strip(self.m, CEMENT, aa, dd[-1], dd[-1] + 1.0, chute_z(dd[-1]), chute_z(dd[-1]) - 9.0, DARK, 12.0, -out)
        # the sill: a rounded crest, then the wall down to the body's lake side
        prof = [(-2.0, SILL), (0.5, SILL + 0.25), (3.0, SILL), (4.6, SILL - 0.8), (5.4, SILL - 1.0)]
        for (d0, z0), (d1, z1) in zip(prof[:-1], prof[1:]):
            self.strip(self.m, CEMENT, aa, d0, d1, z0, z1, CONCRETE, 6.0)
        self.strip(self.m, CEMENT, aa, 5.4, lake_side(aa, SILL - 1), SILL - 1.0, SILL - 1.0, CONCRETE, 6.0)
        # the bridge and the piers
        lo, hi = edge(OUT_LO, aa), edge(OUT_HI, aa)
        self.strip(self.m, CEMENT, aa, lo - 0.35, hi + 0.35, CREST - 0.9, CREST - 0.9, DARK, 6.0, (0, 0, -1))
        for k in range(OPENINGS + 1):
            a = gate[0] + (gate[1] - gate[0]) * k / OPENINGS
            self.block(self.m, CEMENT, a, 1.1, -4.6, SILL_HI + 0.8, SILL - 5.0, CREST - 0.85, CONCRETE, skip=("bottom",))
            self.block(self.m, CEMENT, a, 0.5, SILL_HI + 0.8, SILL_HI + 1.5, SILL - 5.0, CREST - 0.85, CONCRETE, skip=("bottom", "valley"))
        # the guide walls: a tall one towards the arch, a low one on the rock
        for a, w, up, down in ((inner, 1.4, 3.6, 48.0), (outer, 0.9, 2.2, 14.0)):
            self.guide(a, w, up, down)

    def guide(self, a, w, up, down):
        c0 = P(a, 0.0, 0.0)[:2]
        n = P(a, 1.0, 0.0)[:2] - c0
        t = np.array([-n[1], n[0]])
        dd = np.array([c[0] for c in CHUTE if c[0] < -2.5])
        top = np.minimum(chute_z(dd) + up, CREST - 0.9)
        low = np.maximum(chute_z(dd) - down, 380.0)
        for s in (-1, 1):
            G = np.stack([np.stack([np.array([*(c0 + t * s * w / 2 + n * d), z]) for d, z in zip(dd, zz)]) for zz in (low, top)], 1)
            uv = np.stack([np.c_[dd / 12, low / 12], np.c_[dd / 12, top / 12]], 1)
            self.grid(self.m, CEMENT, G, uv, CONCRETE, np.array([*(t * s), 0.0]))
        q = lambda s, d, z: np.array([*(c0 + t * s * w / 2 + n * d), z])
        for i in range(len(dd) - 1):
            self.m.quad(CEMENT, [q(-1, dd[i], top[i]), q(1, dd[i], top[i]), q(1, dd[i + 1], top[i + 1]), q(-1, dd[i + 1], top[i + 1])],
                        np.array([*(n * -0.8), 0.6]), [(0, 0), (w / 4, 0), (w / 4, 1), (0, 1)], PALE)
        self.m.quad(CEMENT, [q(-1, dd[-1], low[-1]), q(1, dd[-1], low[-1]), q(1, dd[-1], top[-1]), q(-1, dd[-1], top[-1])],
                    np.array([*(-n), 0.0]), [(0, 0), (w / 12, 0), (w / 12, 4), (0, 4)], CONCRETE)

    def tower(self, A):
        """The intake's lift tower on the lake side."""
        a, w = 75.25, 5.6
        self.block(self.m, CEMENT, a, w, 3.6, 8.6, LOW_VIEW, CREST + 0.15, CONCRETE, 12.0, skip=("bottom", "valley"))
        self.block(self.m, CEMENT, a, w - 1.2, 5.0, 8.2, CREST + 0.15, CREST + 2.9, PALE, 12.0, skip=("bottom",))
        self.block(self.m, CEMENT, a, w - 0.8, 4.8, 8.4, CREST + 2.9, CREST + 3.12, DARK, 12.0)

    def platform(self, A):
        """The steel platform over the front from which people jump."""
        a, w, z = 83.2, 5.2, CREST + 0.15
        d1, d0 = float(edge(OUT_LO, a)) - 0.3, -7.2
        self.block(self.m, METAL, a, w, d0, d1, z - 0.18, z, (112, 116, 118))
        h = w / 2
        for s in (-1, 1):
            b = a + s * deg(h - 0.1)
            self.block(self.m, METAL, b, 0.16, d0, d1, z - 0.5, z - 0.18, (92, 96, 98))
            for zz in (z + 0.55, z + 1.1):
                self.block(self.m, METAL, b, 0.05, d0, d1, zz - 0.025, zz + 0.025, STEEL)
            for d in np.linspace(d0 + 0.05, d1, 4):
                self.block(self.d, METAL, b, 0.06, d - 0.03, d + 0.03, z, z + 1.1, STEEL, skip=("bottom",))
            for d in (d0 + 0.6, d1 - 0.4):                                # struts back to the wall
                p, q = P(b, d, z - 0.4), P(b, float(valley_side(a, z - 3.2)) + 0.05, z - 3.2)
                self.d.tube(METAL, [p, q], 0.06, (92, 96, 98), k=6)
        for zz in (z + 0.55, z + 1.1):
            for s in (-1, 1):
                self.block(self.m, METAL, a + s * deg(h / 2 + 0.45), h - 0.9, d0, d0 + 0.05, zz - 0.025, zz + 0.025, STEEL)


# ------------------------------------------------------------------ pictures
def noise(rng, h, w, cells):
    """Soft noise, mean 0, with `cells` (rows, columns) of detail."""
    from PIL import Image
    a = rng.standard_normal(cells).astype(np.float32)
    return np.asarray(Image.fromarray(a).resize((w, h), Image.BICUBIC))


def wall_picture(rng, w=4096, h=2048):
    """The front as one picture (225 m x 221 m): the pours 3 m high, the blocks 16 m wide, water marks, the damp foot."""
    from PIL import Image
    k = np.zeros((h, w), np.float32)
    mx, my = w / 225.0, h / (CREST - 252.0)
    row, col = (np.arange(h) / (3.0 * my)).astype(int), (np.arange(w) / (16.07 * mx)).astype(int)
    k += rng.normal(0, 3.2, (row.max() + 1, col.max() + 1)).astype(np.float32)[row][:, col]
    k += noise(rng, h, w, (24, 26)) * 3.0 + noise(rng, h, w, (160, 180)) * 1.8 + noise(rng, h, w, (700, 1400)) * 1.6
    # water marks: from the crest and from the joints of the pours downwards
    y = np.arange(h, dtype=np.float32)[:, None]
    marks = noise(rng, 1, w, (1, 520))[0] * 0.6 + noise(rng, 1, w, (1, 1500))[0] * 0.5
    k -= np.clip(marks, 0, 3)[None] * 8.0 * np.exp(-y / (26 * my))
    for _ in range(260):
        x, y0, ln, ww = rng.integers(0, w), rng.integers(0, h * 0.8), rng.uniform(6, 40) * my, int(rng.uniform(0.2, 1.4) * mx) + 1
        s = rng.choice([-1, -1, 1]) * rng.uniform(3, 11)
        n = int(min(ln, h - y0))
        k[y0:y0 + n, x:x + ww] += (s * (1 - np.arange(n) / ln)[:, None] ** 1.5).astype(np.float32)
    k[(np.arange(h) % (3.0 * my)) < 1.0] -= 7
    k[:, (np.arange(w) % (16.07 * mx)) < 1.3] -= 15
    damp = np.clip((y / h - 0.72) / 0.28, 0, 1) ** 1.5
    im = np.stack([184 + k - 34 * damp, 182 + k - 26 * damp, 173 + k - 34 * damp], -1)
    return Image.fromarray(np.clip(im, 0, 255).astype(np.uint8))


def cement_picture(rng, n=1024):
    """Shuttered concrete, 12 m a side, repeats: light, for the vertex colours."""
    from PIL import Image
    f = lambda c: sum(np.roll(noise(rng, n, n, (c, c)), s, x) for s, x in ((0, 0), (n // 2, 0), (n // 2, 1))) / 1.7
    k = f(6) * 3 + f(48) * 2.5 + f(300) * 3
    e = np.minimum(np.arange(n), np.arange(n)[::-1])
    k *= np.clip(e / 40.0, 0, 1)[:, None] * np.clip(e / 40.0, 0, 1)[None]
    k[np.arange(n) % (n // 4) < 2] -= 16
    k[np.arange(n) % (n // 24) < 1] -= 3
    return Image.fromarray(np.clip(np.stack([238 + k, 238 + k, 236 + k], -1), 0, 255).astype(np.uint8))


def textures():
    rng = np.random.default_rng(1965)
    files = kit.base_files(rng)
    files["muro"], files["cemento"] = wall_picture(rng), cement_picture(rng)
    A = kit.dr.Atlas(1024)
    side.cells(A, rng)
    return files, A


def materials(group, rel):
    t = lambda k: f"/levels/{LEVEL_NAME}/{rel}/t_{group}_{k}.png"
    return kit.materials(group, rel) + [
        bng.material(f"mp_{group}_muro", color_map=t("muro"), roughness=0.92, ground_type="ASPHALT"),
        bng.material(f"mp_{group}_cemento", color_map=t("cemento"), roughness=0.92, vert_color=True, ground_type="ASPHALT")]


# ------------------------------------------------------------------ the level round it
def footprint():
    """The polygon of dati/luoghi_ticino.json: the dam with its chutes."""
    aa = np.linspace(*ENDS, 45)
    lo = np.where(in_gate(aa), -28.0, -7.0)
    return shapely.Polygon(np.round(np.r_[np.c_[xy(aa, np.full(45, 20.0))], np.c_[xy(aa, lo)][::-1]], 1))


def yard_area():
    return shapely.union_all([shapely.MultiPoint(np.c_[xy(*np.array([(v[0], v[k]) for v in Y for k in (1, 2)]).T)]).convex_hull for Y in YARDS])


def old_pieces(P3):
    """Which points of the level's road, wall and paint shapes are the old dam's."""
    a, d = polar(P3[..., 0], P3[..., 1])
    dam = (a > OLD[0]) & (a < OLD[1]) & (d < 10.5) & (d > np.where(in_gate(a, 0.6), -28.0, -13.5)) & (P3[..., 2] > FOOT - 30)
    # the torn plates of the lay-bys beside the ends, and what hung on the banks under the walks
    hi, lo = (np.array([v[:2] for t in T for v in t]).T for T in (YARDS, WALKS))
    bank = ((a > 34.9) & (a <= OLD[0])) | ((a >= OLD[1]) & ((a < 134.6) | ((a < 136.0) & (d > 6.0))))
    side = ((d > np.interp(a, *hi) + 0.12) & (d < 12.0)) | ((d < np.interp(a, *lo) - 0.6) & (d > -16.0) & (a > 39.0) & (a < 128.6))
    return dam | (bank & side)


CLEAN = ("roads/surfaces", "roads/markings", "roads/sidewalks", "roads/fences", "roads/guardrails", "walls")


def clean(zi, lv):
    """{file: new bytes} of the shapes the old dam goes out of, and the number of triangles taken."""
    from optimize_level import parse
    new, gone, pre = {}, 0, f"{lv}/main/MissionGroup/"
    for f in zi.namelist():
        if not (f.startswith(pre) and f.endswith("/items.level.json") and f[len(pre):-len("/items.level.json")] in CLEAN):
            continue
        rows, keep = [json.loads(l) for l in zi.read(f).decode("utf-8").splitlines() if l.strip()], []
        for o in rows:
            sn, pos = o.get("shapeName", "").lstrip("/"), np.asarray(o.get("position", [0, 0, 0]), float)
            keep.append(o)
            if o.get("class") != "TSStatic" or not sn.endswith(".dae") or sn not in zi.NameToInfo or np.hypot(*(pos[:2] - xy(MID, 0))) > 800:
                continue
            s = zi.read(sn).decode("utf-8")
            got = parse(s)
            V = got[0] + pos
            if "surfaces" in f:
                for _, T in got[4]:
                    side.keep_surface(V[T[:, 0].reshape(-1, 3)])
            if not (old_pieces(V) | side.old_paint(V)).any():
                continue
            s2, n, _ = kit.dr.rewrite_dae(s, pos, (lambda P3: old_pieces(P3) | side.old_paint(P3)) if "markings" in f else old_pieces)
            if n:
                gone += n
                if "<triangles" in s2:
                    new[sn] = s2.encode("utf-8")
                else:
                    new[sn] = None
                    keep.pop()
        if len(keep) < len(rows):
            new[f] = ("\n".join(json.dumps(o, separators=(",", ":")) for o in keep) + "\n").encode("utf-8")
    return new, gone


def core(a, d, H):
    """The terrain at (a, d) with the heights H: the old step goes, a core stays inside the body."""
    out = H.copy()
    gate = in_gate(a)
    near = (a > ENDS[0] - 0.3) & (a < ENDS[1] + 0.3)
    zz = np.linspace(LOW_VIEW, CREST, 50)
    reach = 2.4                                                      # m: more than the diagonal of a square of the terrain
    front = np.max([valley_side(a, z) for z in np.linspace(300, CREST, 25)], 0)
    lake = np.stack([lake_side(a, z) for z in zz])                   # falls with z: the top of the body at d
    top = np.where(lake > d + reach, zz.reshape(-1, *[1] * np.ndim(a)), 0).max(0)
    inside = near & (d < np.max(lake, 0) + reach)
    # the body: a ridge under the lake side, nothing in front of it
    out = np.where(inside & ~gate & (d > front + reach), np.minimum(H, np.maximum(top - 1.0, 405.0)), out)
    out = np.where(inside & gate & (d > 0.0), np.minimum(H, np.maximum(np.minimum(top, SILL) - 2.0, 405.0)), out)
    out = np.where(inside & gate & (d <= 0.0) & (d > -28.5), np.minimum(H, chute_z(np.clip(d - 1.0, -27, -2)) - 1.6), out)
    return out, inside & ~gate & (d <= front + reach) & (d > -10.0)


def lower(zi, lv):
    """The terrain without the old dam; returns (its file's name, its bytes, vertices changed)."""
    import stazione_ponte_tresa as spt
    from scipy.ndimage import gaussian_filter1d, map_coordinates
    ter = spt.Terrain(zi, lv)
    r, c, X, Y, H = ter.window(footprint().union(yard_area()).buffer(6).bounds)
    a, d = polar(X, Y)
    N, foot = core(a, d, H)
    # in front of the arch the ground goes on as it comes from the valley
    aa = np.linspace(*ENDS, 400)
    line = [map_coordinates(H, [(y - Y[0, 0]) / ter.sq, (x - X[0, 0]) / ter.sq], order=1) for x, y in (xy(aa, np.full(400, q)) for q in (-11.0, -17.0))]
    z0, z1 = (gaussian_filter1d(v, 4) for v in line)
    rise = np.clip((z0 - z1) / 6.0, 0, 1.2)
    N = np.where(foot, np.minimum(H, np.interp(a, aa, z0) + np.interp(a, aa, rise) * np.clip(d + 11.0, 0, 6)), N)
    for yard in YARDS:                                                   # under the plates of the lay-bys
        t = np.array(yard).T
        i, o, z0, z1 = (np.interp(a, t[0], v) for v in t[1:])
        k = (a > t[0][0] - 0.3) & (a < t[0][-1] + 0.1) & (d > i - 2.6) & (d < o + 0.4)
        N = np.where(k, np.minimum(N, np.minimum(z0, z1) - 0.25), N)
    q = np.round((N - ter.z0) / ter.maxh * 65535).clip(0, 65535).astype("<u2")
    ch = np.abs(N - H) > 0.05
    ter.q[r, c] = np.where(ch, q, ter.q[r, c])
    # the wall's paint goes with it: the ground at the foot is that of the slope before it
    x, y = xy(a, -19.0)
    near = ter.lay[np.rint((y - ter.y0) / ter.sq).astype(int), np.rint((x - ter.x0) / ter.sq).astype(int)]
    k = (a > ENDS[0]) & (a < ENDS[1]) & ~in_gate(a, 1.0) & (d > -18.5) & (d < 0) & (N < CREST - 25)
    ter.lay[r, c] = np.where(k, near, ter.lay[r, c])
    return ter.name, bytes(ter.data), int(ch.sum()), (X, Y, N, ter.sq)


def on_ground(T, x, y):
    from scipy.ndimage import map_coordinates
    X, Y, N, sq = T
    return map_coordinates(N, [(np.asarray(y) - Y[0, 0]) / sq, (np.asarray(x) - X[0, 0]) / sq], order=1, mode="nearest")


def plants(zi, lv, T):
    """Rocks, trees and bushes that stood on the old dam go: those in the body or the chutes and those left in the air."""
    new, gone = {}, 0
    for f in zi.namelist():
        if not (f.startswith(f"{lv}/forest/") and f.endswith(".forest4.json")):
            continue
        L = [l for l in zi.read(f).decode("utf-8").splitlines() if l.strip()]
        if not L:
            continue
        p = np.array([json.loads(l)["pos"] for l in L], float).reshape(-1, 3)
        a, d = polar(p[:, 0], p[:, 1])
        k = (a > ENDS[0] - 0.5) & (a < ENDS[1] + 0.5) & (d > -30) & (d < 22)
        if not k.any():
            continue
        body = (d > np.where(in_gate(a, 0.7), -28.5, -8.5)) & (d < 19)
        z = on_ground(T, p[:, 0], p[:, 1])
        bad = k & (body | (p[:, 2] > z + 1.5))
        if bad.any():
            gone += int(bad.sum())
            new[f] = "".join(l + "\n" for l, b in zip(L, bad) if not b).encode("utf-8")
    return new, gone


def water(zi, lv):
    """The lake ends inside the body: its last block came out of the front in a straight edge."""
    f = f"{lv}/main/MissionGroup/level_objects/Water/items.level.json"
    if f not in zi.NameToInfo:
        return {}, 0
    out, n = [], 0
    for o in [json.loads(l) for l in zi.read(f).decode("utf-8").splitlines() if l.strip()]:
        if o.get("class") == "WaterBlock":
            (x, y, z), (sx, sy, _) = o["position"], o["scale"]
            box = shapely.box(x - sx / 2, y - sy / 2, x + sx / 2, y + sy / 2)
            if box.intersects(front_area()):
                parts = [box] if box.area > 1e6 else pieces(x - sx / 2, x + sx / 2, y + sy / 2)
                if len(parts) > 1 or parts[0] is not box:
                    n += len(parts)
                    for i, (x0, x1, y0, y1) in enumerate(parts):
                        out.append(dict(o, name=f"{o['name']}_{i}", persistentId=bng.pid(), position=[(x0 + x1) / 2, (y0 + y1) / 2, z],
                                        scale=[x1 - x0, y1 - y0, o["scale"][2]]))
                    continue
        out.append(o)
    return ({f: ("\n".join(json.dumps(o, separators=(",", ":")) for o in out) + "\n").encode("utf-8")} if n else {}), n


def front_area():
    """In front of the arch: no water of the lake here."""
    aa = np.linspace(*ENDS, 45)
    return shapely.Polygon(np.r_[np.c_[xy(aa, np.full(45, -8.0))], np.c_[xy(aa, np.full(45, -60.0))][::-1]])


def pieces(x0, x1, top, z=417.0):
    """The strips (x0, x1, y0, y1) between x0 and x1 up to y = top, their low edge inside the body all along."""
    xs = np.arange(x0, x1 + 0.01, 1.0)
    lo, hi = [], []
    for x in xs:
        a = np.linspace(*ENDS, 1500)
        px, py = xy(a, valley_side(a, z) + 1.5)
        lo.append(np.interp(x, px[::-1], py[::-1]))
        px, py = xy(a, lake_side(a, z) - 1.0)
        hi.append(np.interp(x, px[::-1], py[::-1]))
    out, i = [], 0
    while i < len(xs) - 1:
        j = i + 1
        while j + 1 < len(xs) and max(lo[i:j + 2]) < min(hi[i:j + 2]):
            j += 1
        out.append((float(xs[i]), float(xs[j]), round((max(lo[i:j + 1]) + min(hi[i:j + 1])) / 2, 2), float(top)))
        i = j
    return out


def diga_step(root, report=None):
    if not luoghi.places("diga"):
        print("diga_verzasca: not in this build, nothing done", flush=True)
        return 0
    from cadenazzo_strada import write
    lv = f"levels/{LEVEL_NAME}"
    zi = bng.LevelFiles(root)
    if f"{lv}/{DONE}" in zi.NameToInfo:
        print("diga_verzasca: the level has it already, nothing done", flush=True)
        return 0
    new, cut = clean(zi, lv)
    ter, data, nv, T = lower(zi, lv)
    new[ter] = data
    more, np_ = plants(zi, lv, T)
    new.update(more)
    more, nw = water(zi, lv)
    new.update(more)
    new[f"{lv}/{DONE}"] = json.dumps({"terrain_vertices": nv, "old_triangles": cut, "plants": np_, "water_blocks": nw}).encode("utf-8")
    write(zi, new)
    print(f"diga_verzasca: {cut} triangles of the old dam, {np_} rocks and plants away, {nv} terrain vertices, {nw} water blocks", flush=True)
    kit.run_step(GROUP, [Diga, side.ContraSide], textures, root, report, 400, near=60, mats=materials)
    return 0


if __name__ == "__main__":
    sys.exit(diga_step(sys.argv[1]))
