"""Castello Visconteo at Locarno by hand from free photos (2026-12-26): the round tower with its corbels and swallow-tailed
merlons under the slate roof, the battlements beside it, the long front to the park with its buttresses, the ruined curtain,
the tower house and the stone wing towards the roundabout, the gate house of brick, the courtyard with portico and loggia.

The survey (swissBUILDINGS3D) has the right plan and roofs and house walls with rows of windows under them: the roofs stay, every
wall under them is taken out and written again here. Photos: Wikimedia Commons (docs/locarno_foto.md); nothing of them is a texture.

Heights: the park is at 201-204 m, the court at 206.2 m, the eaves of the round tower at 221.2 m.
"""
import math
import numpy as np
import shapely
from shapely.geometry import Polygon, box
from PIL import Image, ImageDraw
import bng
import bellinzona_kit as bk
import case_kit as kit
import facciate as fc
from buildings_mesh import WALL_TWO_SIDED
from case_kit import Frame, PLASTER
from config import LEVEL_NAME
from facciate import DEPTH, STONE, arch, rect
from lugano_riva import atlas

RUBBLE, RUBBLE_TILE = "mp_kit_pietrame", 3.2             # field stones in much mortar
METAL, BRICK = "mp_kit_metal", (190, 140, 118)
PALE, GREY, DARK = (240, 235, 222), (228, 223, 211), (184, 180, 170)       # the masonry: whitewash left on it, plain, damp
OCHRE, WARM = (222, 206, 178), (228, 214, 192)
WOOD, SLATE = (74, 56, 44), (112, 110, 108)
RED = (184, 74, 52)                                       # the terracotta frames of the court
FOOT = 198.5
COURT = 206.15


# ------------------------------------------------------------------ pieces
class Side:
    """One wall of the castle: a Front whose outer face lies on a->b (outside on the left), its pieces go into mesh m / d."""

    def __init__(self, b, A, p, q, z1):
        p, q = np.asarray(p, float), np.asarray(q, float)
        L = float(np.hypot(*(q - p)))
        T = (q - p) / L
        back = np.array([-T[1], T[0]]) * DEPTH
        F = Frame(tuple(p - back), tuple(q - back))
        self.b, self.f = b, fc.Front(kit.Mesh(F), kit.Mesh(F), A, L, FOOT, z1)

    def __enter__(self):
        return self.f

    def __exit__(self, *e):
        bk.merge(self.b.m, self.f.m)
        bk.merge(self.b.d, self.f.d)


def swallow(u, w, z0, z1, notch=0.42):
    """A Ghibelline merlon: two horns."""
    return Polygon([(u - w / 2, z0), (u + w / 2, z0), (u + w / 2, z1), (u + w * 0.3, z1 + 0.0), (u, z1 - notch), (u - w * 0.3, z1), (u - w / 2, z1)])


def crenels(f, u0, u1, z0, zg, z1, pitch, w, col, v=DEPTH, thick=0.5, mat=RUBBLE, start=0.5):
    """A parapet from z0 to zg and swallow-tailed merlons w wide every `pitch` m up to z1, a wall `thick` m deep whose
    outer face is at v. The gaps are open."""
    n = max(1, int(round((u1 - u0) / pitch)))
    p = (u1 - u0) / n
    M = [swallow(u0 + (i + start) * p, w, zg - 0.05, z1) for i in range(n + (start == 0))]
    body = shapely.unary_union([box(u0, z0, u1, zg), *M]).intersection(box(u0, z0, u1, z1 + 1))
    for g in getattr(body, "geoms", [body]):
        f.plate(f.m, mat, g, v, col, RUBBLE_TILE)
        f.rim(f.m, mat, g.exterior.coords, v - thick, v, col, inward=False, tile=RUBBLE_TILE)
        for t in shapely.constrained_delaunay_triangles(g).geoms:
            P = np.array(t.exterior.coords)[:3]
            f.m.tri(mat, [f.m.F.W(q[0], v - thick, q[1]) for q in P], (*(-f.m.F.N), 0), [(q[0] / RUBBLE_TILE, q[1] / RUBBLE_TILE) for q in P], col)
    for m in M:                                              # an arrow slit in each merlon
        u = m.centroid.x
        if u0 + 0.3 < u < u1 - 0.3:
            f.d.picture("mp_kit_atlas", u, v, zg + 0.3, 0.1, 0.55, "+v", f.A, "buio", off=0.012)


def corbels(f, u0, u1, z, out, col, pitch=0.76, h=1.0, v=DEPTH, stone=PALE):
    """The machicolation: stepped brackets, small round arches between them, the parapet that rests on it begins at z + h."""
    n = max(1, int(round((u1 - u0) / pitch)))
    p = (u1 - u0) / n
    r = p * 0.36
    holes = [arch(u0 + (i + 0.5) * p, z + h - 0.18 - r - 0.5, 2 * r, r + 0.5, 7) for i in range(n)]
    band = box(u0, z + h - 0.18 - r, u1, z + h).difference(shapely.unary_union(holes))
    f.plate(f.d, RUBBLE, band, v + out, col, RUBBLE_TILE)
    for i in range(n + 1):
        u = u0 + i * p
        a, b = max(u0, u - p * 0.15), min(u1, u + p * 0.15)
        for k, (za, zb) in enumerate(((0.0, 0.33), (0.33, 0.62), (0.62, h - 0.18))):
            f.d.box(STONE, a, b, v - 0.02, v + out * (0.36, 0.7, 1.0)[k], z + za * h, z + zb * h, stone, 2.0, skip=("-v",))
    f.d.face(METAL, (u0, v, z + h - 0.16), (u1, v, z + h - 0.16), (u1, v + out, z + h - 0.16), (u0, v + out, z + h - 0.16), (0, 0, -1), (40, 38, 36))


def slot(f, u, z, w=0.85, h=0.28):
    """A gun slit: broad and low, a stone lintel."""
    f.d.picture("mp_kit_atlas", u, DEPTH, z, w, h, "+v", f.A, "buio", off=0.02)
    f.d.box(STONE, u - w / 2 - 0.15, u + w / 2 + 0.15, DEPTH, DEPTH + 0.05, z + h, z + h + 0.16, GREY, 2.0, skip=("-v",))


def trim(f, h, w, col, out=0.05, foot=True):
    f.relief(fc.around(h, w, foot), DEPTH - 0.01, DEPTH + out, col)


def bifora(f, u, z, w=1.35, h=2.1, col=PALE):
    """A window of two small arches with a column under one round head."""
    f.relief(fc.around(arch(u, z, w, h, 11), 0.16, True), DEPTH - 0.01, DEPTH + 0.05, col)
    f.d.box(STONE, u - 0.055, u + 0.055, 0.1, DEPTH - 0.03, z, z + h - w * 0.62, PALE, 2.0)
    f.d.box(STONE, u - 0.14, u + 0.14, 0.08, DEPTH, z + h - w * 0.62, z + h - w * 0.5, PALE, 2.0)
    head = arch(u, z, w, h, 11).intersection(box(-99, z + h - w * 0.75, 999, 999))
    q = w * 0.225
    f.relief(head.difference(shapely.unary_union([arch(u + s * w * 0.25, z - 1, 2 * q, h + 1 - w * 0.29, 7) for s in (-1, 1)])), 0.1, DEPTH - 0.06, col)


def ogive(u, z, w, h, k=6):
    """A pointed arch."""
    r, s = w * 0.92, z + h
    c = w / 2 - r                                             # the two circles' middles from the axis
    top = math.sqrt(max(r * r - c * c, 0.01))
    t = np.linspace(0, math.acos(-c / r), k)
    R = [(u + c + r * math.cos(a), s - top + r * math.sin(a)) for a in t]
    return Polygon([(u - w / 2, z), (u + w / 2, z), *R, *[(2 * u - x, y) for x, y in R[::-1][1:]]])


def canopy(f, u, z, w, out, drop=0.35):
    """A small slate roof on wooden struts."""
    a, b = u - w / 2, u + w / 2
    P = [(a, DEPTH, z), (b, DEPTH, z), (b, DEPTH + out, z - drop), (a, DEPTH + out, z - drop)]
    f.d.face("mp_kit_tenda", *P, (0, drop, out), SLATE)
    f.d.box(METAL, a, b, DEPTH + out - 0.06, DEPTH + out, z - drop - 0.14, z - drop, WOOD)
    for x in (a + 0.12, b - 0.12):
        f.d.tube(METAL, [f.d.F.W(x, DEPTH, z - drop - 1.0), f.d.F.W(x, DEPTH + out - 0.1, z - drop - 0.1)], 0.05, WOOD, k=4)


def chimney(d, u, v, z0, z1, w=0.75, spire=False):
    """A plastered chimney with a slate cap; spire: the round one of the court with its stone cone."""
    if spire:
        bk.lathe(d, STONE, u, v, [(0.42, z0), (0.42, z1 - 2.0), (0.55, z1 - 1.9), (0.55, z1 - 1.75)], (196, 190, 176), 10)
        bk.lathe(d, STONE, u, v, [(0.42, z1 - 1.75), (0.42, z1 - 1.35)], (70, 60, 54), 10)
        bk.lathe(d, STONE, u, v, [(0.6, z1 - 1.35), (0.45, z1 - 1.1), (0.0, z1 + 0.6)], (150, 146, 140), 10)
        return
    h = w / 2
    d.box(STONE, u - h, u + h, v - h, v + h, z0, z1, (198, 184, 164), 2.0)
    d.box(STONE, u - h - 0.08, u + h + 0.08, v - h - 0.08, v + h + 0.08, z1, z1 + 0.12, (150, 120, 100), 2.0)
    d.box(STONE, u - h * 0.7, u + h * 0.7, v - h * 0.7, v + h * 0.7, z1 + 0.12, z1 + 0.45, (54, 48, 44), 2.0)
    d.box(STONE, u - h - 0.12, u + h + 0.12, v - h - 0.12, v + h + 0.12, z1 + 0.45, z1 + 0.56, SLATE, 2.0)


# ------------------------------------------------------------------ the castle
TOWER, R_SHAFT, R_TOP = (-6225.2, 19478.0), 5.08, 5.62


class Castello(bk.Reskin):
    F = Frame((-6215.0, 19475.0), (-6214.0, 19475.0))
    poly = Polygon([(-6233, 19478), (-6231.5, 19472.5), (-6225, 19470.6), (-6219.5, 19469.6), (-6206.2, 19455.6), (-6201.2, 19458.2), (-6194.2, 19469.9),
                    (-6200.3, 19473.4), (-6194.6, 19481.9), (-6190.2, 19478.8), (-6185.3, 19489.8), (-6188.8, 19491.4), (-6196.7, 19497.2), (-6200.2, 19491.0),
                    (-6203.8, 19493.6), (-6212, 19481.8), (-6220.4, 19486.6), (-6220.2, 19491.2), (-6224.4, 19492.6), (-6229.2, 19483.9)])
    DROP = (*bk.Reskin.DROP, "bld_roof_metal", "bld_landmark", "bld_landmark_lit")

    RUIN = Polygon([(-6229.2, 19483.9), (-6224.4, 19492.6), (-6220.2, 19491.2), (-6220.6, 19485.0), (-6224.6, 19481.6)])

    @classmethod
    def takes(cls, c, mat):
        """The survey closed the broken curtain with a flat roof: that one goes too."""
        return super().takes(c, mat) | (mat == "bld_roof_flat") & shapely.contains_xy(cls.RUIN, c[:, 0], c[:, 1])

    def build(self, A, g):
        self.A, self.g = A, g
        self.torre()
        self.merlatura()
        self.fronte()
        self.rovina()
        self.palazzo()
        self.ala_est()
        self.rivellino()
        self.corte()
        self.cortina()

    def side(self, p, q, z1=230.0):
        return Side(self, self.A, p, q, z1)

    def uv(self, x, y):
        return x + 6215.0, y - 19475.0

    def torre(self):
        """Battered foot up to a ring of stone, shaft with gun slits, corbels, merlons all round."""
        m, d, (u, v) = self.m, self.d, self.uv(*TOWER)
        bk.lathe(m, RUBBLE, u, v, [(6.15, 199.0), (6.0, 202.0), (5.28, 207.7)], DARK, 32, tile=RUBBLE_TILE)
        bk.lathe(d, STONE, u, v, [(5.28, 207.7), (5.4, 207.78), (5.4, 207.95), (5.2, 208.05)], GREY, 32)
        bk.lathe(m, RUBBLE, u, v, [(5.2, 207.9), (R_SHAFT, 217.6)], GREY, 32, tile=RUBBLE_TILE)
        k = 16
        a = np.arange(k + 1) * 2 * math.pi / k + 0.1
        P = [(TOWER[0] + R_TOP * math.cos(t), TOWER[1] + R_TOP * math.sin(t)) for t in a]
        for i in range(k):                                   # the outside on the left: clockwise
            with self.side(P[i + 1], P[i]) as f:
                corbels(f, 0, f.L, 216.4, R_TOP - R_SHAFT, GREY, v=DEPTH - (R_TOP - R_SHAFT))
                crenels(f, 0, f.L, 217.4, 219.25, 221.15, f.L, f.L * 0.58, PALE)
        ring = [(u + (R_TOP - 0.3) * math.cos(t), v + (R_TOP - 0.3) * math.sin(t)) for t in a[:-1]]
        m.prism(STONE, ring, 217.3, 218.0, (120, 112, 104), 2.0)            # the floor behind the merlons
        for t in (3.45, 4.2, 4.95, 5.6, 2.7, 2.0):           # gun slits and square holes on the free side
            r = R_SHAFT + 0.1
            c = (TOWER[0] + r * math.cos(t), TOWER[1] + r * math.sin(t))
            e = (-math.sin(t), math.cos(t))
            with self.side((c[0] + e[0] * 2, c[1] + e[1] * 2), (c[0] - e[0] * 2, c[1] - e[1] * 2)) as f:
                slot(f, 2.0, 210.3)
                if int(t * 10) % 2:
                    f.d.picture("mp_kit_atlas", 2.6, DEPTH, 213.1, 0.3, 0.3, "+v", self.A, "buio", off=0.03)

    def merlatura(self):
        """The covered battlements between the round tower and the long front."""
        A = [(-6216.35, 19467.95), (-6219.4, 19470.63), (-6223.6, 19472.9)]
        for p, q in zip(A[:-1], A[1:]):
            with self.side(p, q) as f:
                w = [(rect(f.x(0.75), 212.0, 0.95, 1.5), "f_scura")] if f.L > 4.5 else []
                f.wall(FOOT, 215.7, PALE if w else GREY, RUBBLE, w, tile=RUBBLE_TILE)
                for h, _ in w:
                    trim(f, h, 0.16, PALE)
                if not w:
                    slot(f, f.L * 0.5, 210.2)
                corbels(f, 0, f.L, 214.6, 0.34, GREY)
                crenels(f, -0.1, f.L + 0.1, 215.5, 216.75, 218.25, 2.1, 1.25, PALE, v=DEPTH + 0.34)
        with self.side((-6211.5, 19473.3), (-6216.35, 19467.95)) as f:
            f.wall(210.0, 215.6, GREY, RUBBLE, tile=RUBBLE_TILE)
            crenels(f, 0.0, f.L, 215.5, 216.75, 218.25, 2.1, 1.25, PALE)

    def fronte(self):
        """The long wall to the park: a loggia under the eaves, the window in its white frame, two buttresses."""
        with self.side((-6206.05, 19456.9), (-6216.3, 19468.55)) as f:       # viewer's left = the battlements
            log = [(rect(f.x(s), 211.95, 1.85, 1.25), "buio") for s in (0.09, 0.235)]
            win = rect(f.x(0.31), 206.7, 1.0, 1.25)
            f.wall(FOOT, 213.2, PALE, RUBBLE, [*log, (rect(f.x(0.5), 212.0, 0.8, 0.75), "buio"), (win, "inferriata")], tile=RUBBLE_TILE)
            f.wall(213.2, 214.9, GREY, RUBBLE, tile=RUBBLE_TILE)
            trim(f, win, 0.32, (236, 230, 216), 0.05)
            trim(f, rect(f.x(0.5), 212.0, 0.8, 0.75), 0.2, (228, 222, 208), 0.04)
            for h, _ in log:
                a, _, b, _ = h.bounds
                for u in (a, b):
                    f.d.box(STONE, u - 0.14, u + 0.14, 0.1, DEPTH + 0.05, 211.8, 213.25, (238, 232, 218), 2.0)
            f.d.box(METAL, f.x(0.31), f.L, DEPTH, DEPTH + 0.25, 213.2, 213.35, WOOD)
            for s, top in ((0.16, 207.6), (0.46, 209.0), (0.78, 208.6)):
                u = f.x(s)                                   # buttress: a wedge leaning on the wall
                q = lambda x, v, z: self_W(f, x, v, z)
                for x, n in ((u - 0.42, (-1, 0, 0)), (u + 0.42, (1, 0, 0))):
                    f.m.tri(RUBBLE, [q(x, DEPTH, FOOT), q(x, DEPTH + 1.7, FOOT), q(x, DEPTH + 0.35, top)], (*(n[0] * f.m.F.T), 0), [(0, 0), (0.5, 0), (0.1, 3)], DARK)
                    f.m.tri(RUBBLE, [q(x, DEPTH, FOOT), q(x, DEPTH + 0.35, top), q(x, DEPTH, top + 0.4)], (*(n[0] * f.m.F.T), 0), [(0, 0), (0.1, 3), (0, 3.1)], DARK)
                f.m.face(RUBBLE, (u - 0.42, DEPTH + 1.7, FOOT), (u + 0.42, DEPTH + 1.7, FOOT), (u + 0.42, DEPTH + 0.35, top), (u - 0.42, DEPTH + 0.35, top), (0, 1, 0.15), GREY, RUBBLE_TILE)
                f.m.face(STONE, (u - 0.42, DEPTH + 0.35, top), (u + 0.42, DEPTH + 0.35, top), (u + 0.42, DEPTH, top + 0.4), (u - 0.42, DEPTH, top + 0.4), (0, 0.6, 0.8), GREY, 2.0)
            slot(f, f.x(0.66), 210.6, 0.5, 0.4)
        with self.side((-6202.0, 19460.8), (-6206.05, 19456.9)) as f:
            f.wall(FOOT, 215.2, GREY, RUBBLE, tile=RUBBLE_TILE)

    def rovina(self):
        """The curtain that goes on past the houses towards the roundabout: merlons, then a broken top."""
        f0, F1 = np.array([-6206.05, 19456.9]), np.array([-6194.9, 19444.2])
        with self.side(tuple(F1), tuple(f0)) as f:
            L, t = f.L, 1.5
            top = [(L, 213.6), (L - 0.6, 213.6)]
            for i in range(3):                               # three merlons stand
                a = L - 1.4 - 1.9 * i
                z = 213.3 - 0.35 * i
                top += [(a, z), (a, z + 1.25), (a - 0.38, z + 1.2), (a - 0.5, z + 0.75), (a - 0.65, z + 1.15), (a - 1.05, z + 1.2), (a - 1.05, z - 0.05)]
            top += [(L - 7.3, 211.6), (L - 8.1, 210.2), (L - 9.0, 209.5), (L - 9.6, 207.6), (L - 11.0, 206.1), (L - 12.2, 205.3), (L - 14.0, 204.2), (0, 203.2)]
            body = Polygon([(0, FOOT), (L, FOOT), *top])
            bk.outline_wall(f, body, [], GREY, RUBBLE, v=DEPTH, back=DEPTH - t, tile=RUBBLE_TILE, top=FOOT)
            for u, z in ((L - 3.0, 208.2), (L - 5.2, 208.0)):
                slot(f, u, z)

    def palazzo(self):
        """The plastered tower house: small windows under the wide eaves, a double window, stairs and porch at its foot."""
        G = 201.9
        with self.side((-6195.4, 19469.85), (-6201.95, 19459.0)) as f:
            up = [arch(f.x(s), 214.55, 0.58, 1.05) for s in (0.25, 0.47, 0.69)]
            bi, one = arch(f.x(0.51), 210.9, 1.35, 2.15, 11), arch(f.x(0.5), 205.5, 1.05, 2.0)
            sq, door = rect(f.x(0.73), 208.1, 0.75, 0.75), rect(f.x(0.46), G, 1.05, 2.1)
            low = rect(f.x(0.17), 205.0, 0.8, 0.7)
            f.wall(FOOT, 217.0, OCHRE, PLASTER, [*[(h, "f_scura") for h in up], (bi, "f_scura"), (one, "inferriata"), (sq, "f_scura"), (door, "porta"), (low, "buio"),
                                                 (rect(f.x(0.3), 208.4, 0.45, 0.45), "buio")])
            bifora(f, f.x(0.51), 210.9, 1.35, 2.15, (238, 228, 206))
            trim(f, one, 0.18, (238, 228, 206))
            trim(f, sq, 0.12, (206, 196, 178))
            trim(f, door, 0.16, (190, 182, 168))
            f.relief(box(0, FOOT, f.L, G - 0.2 + 1.1).difference(door.buffer(0.2)), DEPTH, DEPTH + 0.02, (178, 168, 150))
            canopy(f, f.x(0.46), G + 3.0, 2.2, 0.9)
            canopy(f, f.x(0.15), 207.4, 3.6, 1.6, 0.4)
            u0, u1 = f.x(0.02), f.x(0.3)                     # the outside stairs to the first floor, up to the left
            for i in range(9):
                a = u1 + (u0 - u1) * 0.62 * i / 9
                f.m.box(RUBBLE, a, u0, DEPTH, DEPTH + 1.5, G - 1.2, G + 0.27 * (i + 1), WARM, RUBBLE_TILE, skip=("-v",))
            for u in (f.x(0.02), f.x(0.27)):
                f.d.box(METAL, u - 0.08, u + 0.08, DEPTH + 1.36, DEPTH + 1.5, G + 2.4, 207.0, WOOD)
        with self.side((-6201.7, 19472.9), (-6196.0, 19469.6)) as f:
            f.wall(FOOT, 217.1, OCHRE, PLASTER, [(arch(f.x(0.5), 211.0, 0.6, 1.1), "f_scura")])
        with self.side((-6201.95, 19459.0), (-6211.35, 19469.3)) as f:      # over the roofs of the front
            f.wall(212.6, 216.9, OCHRE, PLASTER, [(arch(f.x(s), 215.35, 0.5, 0.85), "f_scura") for s in (0.3, 0.62)])
        with self.side((-6211.35, 19469.3), (-6206.0, 19473.6)) as f:
            f.wall(213.0, 217.2, OCHRE, PLASTER)
        for x, y, z in ((-6199.6, 19469.4, 221.2), (-6206.2, 19463.4, 220.6), (-6208.6, 19467.4, 220.2)):
            chimney(self.d, *self.uv(x, y), 215.5, z)

    def ala_est(self):
        """The stone wing with its double windows and the white house beside it."""
        with self.side((-6194.5, 19483.7), (-6201.65, 19472.75)) as f:
            up = [arch(f.x(s), 215.2, 0.55, 1.0) for s in (0.32, 0.62)]
            bi = [arch(f.x(s), 211.95, 1.25, 1.95, 11) for s in (0.21, 0.74)]
            lo = [arch(f.x(s), 207.4, 0.75, 1.8) for s in (0.23, 0.76)]
            f.wall(FOOT, 217.6, WARM, RUBBLE, [(h, "f_scura") for h in (*up, *bi, *lo)], tile=RUBBLE_TILE)
            for s in (0.21, 0.74):
                bifora(f, f.x(s), 211.95, 1.25, 1.95, (226, 214, 190))
            for h in lo:
                trim(f, h, 0.15, (206, 196, 176), 0.03)
            f.band(211.5, 0.16, 0.06, GREY, 0, f.L)
        W, WIN = (236, 230, 216), "f_persiana"
        with self.side((-6189.35, 19491.12), (-6193.85, 19483.35)) as f:
            f.wall(205.0, 218.0, W, PLASTER, [(rect(f.x(0.4), 215.3, 1.0, 1.35), WIN)])
        with self.side((-6196.7, 19496.3), (-6189.33, 19491.14)) as f:       # the gable to the north-east
            L = f.L
            gab = Polygon([(0, FOOT), (L, FOOT), (L, 217.9), (L * 0.5, 220.7), (0, 217.9)])
            up = [rect(f.x(s), 213.9, 0.95, 1.6) for s in (0.42, 0.72)]
            bi = arch(f.x(0.42), 209.6, 1.2, 2.3, 11)
            bk.outline_wall(f, gab, [(h, WIN) for h in up] + [(bi, "f_scura"), (rect(f.x(0.55), 218.1, 0.5, 0.75), "buio")], kit.tint(W, kit.PLASTER_MEAN), PLASTER)
            trim(f, bi, 0.2, RED, 0.05)
            bifora(f, f.x(0.42), 209.6, 1.2, 2.3, (230, 214, 190))
        with self.side((-6201.6, 19487.85), (-6196.7, 19496.3)) as f:
            f.wall(204.5, 218.0, W, PLASTER, [(rect(f.x(s), z, 0.95, 1.5), WIN) for s in (0.3, 0.68) for z in (208.4, 211.4, 214.6)])
        with self.side((-6193.85, 19483.35), (-6201.6, 19487.85)) as f:
            L = f.L
            bk.outline_wall(f, Polygon([(0, 212.8), (L, 212.8), (L, 217.9), (L / 2, 220.6), (0, 217.9)]), [], kit.tint(W, kit.PLASTER_MEAN), PLASTER)

    def rivellino(self):
        """The gate house: stone below, brick over it, the arch of the passage and a wooden loggia at the corner."""
        with self.side((-6190.0, 19480.05), (-6194.55, 19482.8)) as f:
            gate = arch(f.x(0.36), 202.6, 1.7, 3.0)
            f.wall(FOOT, 208.4, WARM, RUBBLE, [(gate, "buio")], tile=RUBBLE_TILE)
            f.wall(208.4, 212.4, BRICK, "mp_kit_mattoni")
            trim(f, gate, 0.28, (190, 128, 100), 0.06)
        with self.side((-6186.2, 19489.45), (-6190.0, 19480.05)) as f:
            f.wall(FOOT, 208.4, WARM, RUBBLE, tile=RUBBLE_TILE)
            log = rect(f.x(0.17), 208.6, 2.5, 2.3)
            f.wall(208.4, 212.2, BRICK, "mp_kit_mattoni", [(log, "buio"), (rect(f.x(0.62), 209.3, 0.8, 1.1), "f_scura")])
            a, _, b, _ = log.bounds
            f.d.box(METAL, a - 0.2, b + 0.2, DEPTH, DEPTH + 0.9, 208.45, 208.62, WOOD)
            for u in np.linspace(a - 0.1, b + 0.1, 11):
                f.d.box(METAL, u - 0.03, u + 0.03, DEPTH + 0.8, DEPTH + 0.86, 208.6, 209.55, WOOD, skip=("-z", "+z"))
            f.d.box(METAL, a - 0.2, b + 0.2, DEPTH + 0.78, DEPTH + 0.88, 209.55, 209.65, WOOD)
            for u in (a - 0.1, b + 0.1):
                f.d.box(METAL, u - 0.07, u + 0.07, DEPTH + 0.75, DEPTH + 0.89, 208.6, 211.4, WOOD)
            canopy(f, (a + b) / 2, 211.7, 3.2, 1.2, 0.3)
        with self.side((-6188.8, 19491.0), (-6186.2, 19489.45)) as f:
            f.wall(FOOT, 211.0, WARM, RUBBLE, tile=RUBBLE_TILE)

    def corte(self):
        """The court: the loggia wing in front, the wing with the portico on the left, terracotta frames, a painted net."""
        G, W = COURT, (234, 222, 196)
        with self.side((-6221.2, 19485.2), (-6211.4, 19479.3)) as f:         # viewer's left = the inner corner
            door, small = ogive(f.x(0.2), G, 1.15, 2.7), arch(f.x(0.34), G, 0.8, 1.75)
            low = [arch(f.x(s), 207.55, 1.0, 2.1) for s in (0.56, 0.9)]
            up = arch(f.x(0.69), 211.35, 1.05, 2.2)
            log = [rect(f.x(0.08 + 0.105 * i), 211.3, 0.98, 2.45) for i in range(4)]
            f.wall(FOOT, 214.6, W, PLASTER, [(door, "buio"), (small, "buio"), *[(h, "inferriata") for h in (*low, up)], *[(h, "buio") for h in log]])
            for h in (*low, up):
                trim(f, h, 0.24, RED, 0.07)
                trim(f, h, 0.1, (226, 206, 178), 0.09)
            trim(f, door, 0.26, (212, 194, 146), 0.08)
            f.band(210.75, 0.22, 0.1, (204, 186, 146), 0, f.L)
            for i in range(5):
                u = f.x(0.08 + 0.105 * (i - 0.5))
                bk.lathe(f.d, STONE, u, DEPTH - 0.05, [(0.15, 211.2), (0.15, 211.35), (0.095, 211.45), (0.085, 213.2), (0.15, 213.45), (0.17, 213.75)], (222, 196, 130), 8)
        with self.side((-6211.4, 19479.3), (-6203.6, 19491.4)) as f:         # viewer's left = the outer end
            n, p = 7, f.L / 7
            holes = [ogive(p * (i + 0.5), G, p - 0.42, 3.15) for i in range(n)]
            up = [ogive(f.x(s), 210.9, 1.15, 2.6) for s in (0.1, 0.47, 0.85)]
            f.wall(FOOT, 214.5, W, PLASTER, [*[(h, "portico") for h in holes], *[(h, "inferriata") for h in up]])
            for h in up:
                trim(f, h, 0.26, RED, 0.07)
                a, b, c, _ = h.bounds
                f.relief(box(a - 0.25, b - 0.5, c + 0.25, b), DEPTH, DEPTH + 0.09, (206, 100, 74))
            for i in range(n + 1):
                u = min(max(p * i, 0.2), f.L - 0.2)
                bk.lathe(f.d, STONE, u, DEPTH - 0.02, [(0.27, G - 0.4), (0.27, G + 0.15), (0.2, G + 0.25), (0.18, G + 1.6), (0.2, G + 1.65), (0.29, G + 1.95)], (186, 184, 178), 8)
            for s in (0.2, 0.62):                            # what is left of the painted net
                f.d.picture("mp_kit_cut", f.x(s), DEPTH, 210.6, 2.6, 3.2, "+v", self.A, "graticcio", off=0.012)
        with self.side((-6203.6, 19491.4), (-6199.45, 19488.6)) as f:
            slope = Polygon([(0, 204.5), (f.L, 204.5), (f.L, 218.7), (0, 214.5)])        # under the one-sided roof
            bk.outline_wall(f, slope, [(arch(f.x(0.5), 211.0, 0.8, 1.5), "f_scura")], kit.tint(OCHRE, kit.PLASTER_MEAN), PLASTER)
        chimney(self.d, *self.uv(-6208.4, 19482.6), 214.0, 218.4, spire=True)

    def cortina(self):
        """The west curtain, 3 m thick: corbels and old merlons to the garden, broken masonry to the court."""
        P = [(-6227.3, 19482.9), (-6223.85, 19491.7), (-6220.8, 19490.6), (-6221.3, 19485.3)]
        with self.side(P[1], P[0]) as f:
            f.wall(FOOT, 213.4, GREY, RUBBLE, tile=RUBBLE_TILE)
            for s in (0.3, 0.7):
                slot(f, f.L * s, 208.4)
            corbels(f, 0, f.L, 212.2, 0.45, GREY, pitch=0.85)
            crenels(f, 0, f.L, 213.2, 214.0, 215.7, 1.85, 1.05, GREY, v=DEPTH + 0.45, thick=0.75)
        with self.side(P[2], P[1]) as f:
            f.wall(FOOT, 213.6, DARK, RUBBLE, tile=RUBBLE_TILE)
        with self.side(P[3], P[2]) as f:
            L = f.L
            top = [(L, 213.5), (L * 0.8, 214.3), (L * 0.62, 213.8), (L * 0.5, 212.6), (L * 0.3, 213.2), (0, 214.4)]
            bk.outline_wall(f, Polygon([(0, FOOT), (L, FOOT), *top]), [], WARM, RUBBLE, tile=RUBBLE_TILE)
        self.m.prism(RUBBLE, [self.uv(*p) for p in P], 212.9, 213.4, DARK, RUBBLE_TILE)


def self_W(f, x, v, z):
    return f.m.F.W(x, v, z)


BUILDINGS = [Castello]


# ------------------------------------------------------------------ pictures
def rubble(rng, n=1024, rows=20):
    """RUBBLE_TILE m of field stones laid in rough courses with wide pale joints, tiling."""
    cell = n / rows
    G = np.arange(rows)
    jx, jy = rng.uniform(-0.36, 0.36, (2, rows, rows))
    sx = rng.uniform(0.85, 1.45, (rows, rows))
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    ci, ri = (xx / cell).astype(int), (yy / cell).astype(int)
    d1 = np.full((n, n), 1e9, np.float32)
    d2, key = d1.copy(), np.zeros((n, n), np.int32)
    for dy in (-1, 0, 1):
        for dx in (-2, -1, 0, 1, 2):
            r, c = (ri + dy) % rows, (ci + dx) % rows
            px, py = (ci + dx + 0.5 + jx[r, c] + 0.5 * (r % 2)) * cell, (ri + dy + 0.5 + jy[r, c] * 0.8) * cell
            q = np.hypot((xx - px) / sx[r, c], (yy - py) * 1.35)
            new = q < d1
            d2 = np.where(new, d1, np.minimum(d2, q))
            key = np.where(new, r * rows + c, key)
            d1 = np.minimum(d1, q)
    edge = d2 - d1                                           # 0 on a joint
    up = lambda k, a: np.asarray(Image.fromarray((rng.random((k, k)) * 255).astype(np.uint8)).resize((n, n), Image.BICUBIC), np.float32) * a / 255 - a / 2
    tone = rng.normal(0, 1, rows * rows).astype(np.float32)[key]
    warm = rng.normal(0, 1, rows * rows).astype(np.float32)[key]
    stone = np.stack([196 + 20 * tone + 6 * warm, 191 + 19 * tone + 2 * warm, 181 + 18 * tone - 5 * warm], -1)
    stone += (up(128, 34) + up(40, 18))[..., None]
    mortar = np.stack([224 + up(64, 26)] * 3, -1) + np.array([2, -2, -13], np.float32)
    lost = up(9, 1.0) + up(30, 0.7)                          # where the render still covers the stones
    t = np.clip((edge - 5 - 14 * np.clip(lost + 0.05, 0, 1)) / 6, 0, 1)
    t = (t * np.clip(1.0 - (lost - 0.38) * 8, 0, 1))[..., None]
    shade = 1 - 0.3 * np.exp(-((edge - 6) / 4) ** 2)         # the shadow round a stone
    im = (stone * t + mortar * (1 - t)) * shade[..., None] + rng.normal(0, 6, (n, n, 1))
    return Image.fromarray(np.clip(im, 0, 255).astype(np.uint8))


def bricks(rng, n=512):
    """2 m of old brick, patches of plaster on it; vertex coloured."""
    yy, xx = np.mgrid[0:n, 0:n]
    h, w = n // 32, n // 8
    r = yy // h
    x = (xx + (r % 2) * (w // 2)) % n
    s = 214 + (rng.random((32, 8))[r, x // w] - 0.5) * 62
    edge = np.minimum(np.minimum(x % w, w - 1 - x % w), np.minimum(yy % h, h - 1 - yy % h))
    s = np.where(edge < 2, 246, s) + rng.normal(0, 7, (n, n))
    return Image.fromarray(np.clip(np.repeat(s[..., None], 3, -1), 0, 255).astype(np.uint8))


def lattice(w=260, h=320):
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for k in range(-h, w + h, 26):
        d.line([(k, 0), (k + h, h)], fill=(196, 176, 148, 255), width=3)
        d.line([(k, h), (k + h, 0)], fill=(196, 176, 148, 255), width=3)
    return im


def porch(w, h, rng):
    """The vaulted portico in the shade: painted wall, brick floor."""
    im = Image.new("RGBA", (w, h))
    d = ImageDraw.Draw(im)
    for y in range(h):
        t = y / h
        d.line([(0, y), (w, y)], fill=(int(62 + 74 * t), int(52 + 60 * t), int(44 + 48 * t), 255))
    d.rectangle([0, int(h * 0.9), w, h], fill=(112, 62, 48, 255))
    d.rectangle([int(w * 0.35), int(h * 0.45), int(w * 0.6), int(h * 0.9)], fill=(44, 34, 28, 255))
    return im


def grille(w, h, rng):
    im = fc.window(w, h, rng, frame=(70, 58, 50), bars=2, curtain=False, sky=60)
    d = ImageDraw.Draw(im)
    for x in range(12, w, 20):
        d.line([(x, 0), (x, h)], fill=(34, 32, 32, 255), width=3)
    for y in range(14, h, 26):
        d.line([(0, y), (w, y)], fill=(34, 32, 32, 255), width=3)
    return im


def cells(A, rng):
    A.put("f_scura", fc.window(110, 190, rng, frame=(82, 66, 52), bars=3, curtain=False, sky=64))
    A.put("f_persiana", fc.window(100, 150, rng, frame=(96, 72, 54), bars=3))
    A.put("inferriata", grille(110, 210, rng))
    A.put("portico", porch(180, 320, rng))
    A.put("porta", fc.panel_door(110, 220, (74, 54, 40)))
    A.put("buio", Image.new("RGBA", (64, 64), (30, 28, 27, 255)))
    A.put("graticcio", lattice())
    A.put("ferro", fc.ironwork())


def textures():
    rng = np.random.default_rng(1342)
    return {**fc.files(rng), "pietrame": rubble(rng), "mattoni": bricks(rng)}, atlas(rng, cells)


def materials(group, rel):
    t = lambda k: f"/levels/{LEVEL_NAME}/{rel}/t_{group}_{k}.png"
    return fc.materials(group, rel) + [
        bng.material(f"mp_{group}_pietrame", color_map=t("pietrame"), roughness=0.95, vert_color=True, ground_type="ASPHALT", extra=WALL_TWO_SIDED),
        bng.material(f"mp_{group}_mattoni", color_map=t("mattoni"), roughness=0.95, vert_color=True, ground_type="ASPHALT", extra=WALL_TWO_SIDED)]


def castello_step(root, report=None):
    return bk.step("locarno_castello", BUILDINGS, textures, root, report, origin_z=205.0, mats=materials)
