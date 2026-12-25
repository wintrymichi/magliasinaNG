"""The hamburger restaurant beside Locarno's station by hand (2026-12-25, michi: "puoi modellare manualmente il mcdonalds a
locarno?"): Via Stazione 1 in Muralto, zone ti_m1_2. The restaurant is the end of one long single-storey building, so all
of it is made: the arcade of six arches with the restaurant, the tall portal of the old Grand Hotel with its passage to the garden, the
second arcade and the low shop with the awning; the plane trees of the pavement as well.

Sources: street photos of 2017 and 2021 (docs/mcd_locarno_foto.md; none is in the mod, every picture is drawn here), the
survey's heights (swissSURFACE3D) and outlines (OpenStreetMap). All names of businesses are parodies (michi 2026-12-18).

Three pieces, each in a frame of its own: u along the street northwards, -v the street, +v the garden (stazioni_kit.Side).
A finishing step of build_level.py (FINISH "mcd_locarno", after "stazioni_ticino"); a no-op outside its zone.
"""
import glob
import json
import math
import os
import sys
import numpy as np
import shapely
from PIL import Image, ImageDraw, ImageFilter
import bng
import case_kit as ck
import luoghi
import stazioni_kit as sk
import stazioni_sotto as sotto
from breno import Frame
from config import LEVEL_NAME
from negozi_magliaso import YELLOW, _humps
from stazioni_kit import ATLAS, CUT, METAL, PLASTER, STONE_M, WHITE, Deck, Side, arch, cornice, m_flat, pl, rect

GROUP = "mcd_locarno"
CREAM, CREAM_IN = (234, 227, 206), (226, 214, 184)        # the plaster outside, under the vaults
TRIM, GRANITE, BRICK = (150, 143, 130), (168, 167, 162), (176, 164, 146)
DARK, FLOOR = (44, 46, 48), (188, 178, 158)
SPRING, TOP = 205.12, 208.2          # where the arches start, the top of the arcades (level all along, the street climbs 0.4 m)
IN = 3.8                             # m from the front to the shop windows
ZW = 205.75                          # the top of the shop windows


def out_of(p, q, d):
    """The line p -> q moved d to its right (the street)."""
    p, q = np.asarray(p, float), np.asarray(q, float)
    t = (q - p) / np.hypot(*(q - p))
    return p + d * np.array([t[1], -t[0]]), q + d * np.array([t[1], -t[0]])


# the fronts of the OSM outline, moved out to where the survey has the walls
FS = Frame(*out_of((-5707.12, 19874.41), (-5697.02, 19899.46), 0.75))
FG = Frame(*out_of((-5698.10, 19899.89), (-5693.71, 19910.77), 1.35))
FN = Frame(*out_of((-5692.70, 19910.41), (-5685.32, 19933.49), 1.05))
LS, LG, LN = 27.0, 11.7, 24.0


class Piece:
    """What the three have in common. top: the height of the old floor (stazioni_sotto.Top), None in the tests."""
    ZLO, ZHI = 199.0, 214.0
    top = None

    def ground(self, u, v=-1.0):
        return 202.35 if self.top is None else self.top(*self.F.W(u, v, 0)[:2])

    def floor(self, u0, u1, v0, v1, back=None, step=1.5):
        """The paved floor under the arches, flush with the pavement in front of it; back: v of a second old floor it must meet."""
        us = np.linspace(u0, u1, max(2, int((u1 - u0) / step) + 1))
        a = np.array([self.ground(u, v0 - 0.5) for u in us]) + 0.03
        b = a if back is None else np.array([self.ground(u, back) for u in us]) + 0.03

        def z(u, v):
            f, r = np.interp(u, us, a), np.interp(u, us, b)
            return f + (r - f) * np.clip((np.asarray(v, float) - v0) / (v1 - v0), 0, 1)
        self.m.__dict__.setdefault("decks", []).append(Deck(shapely.box(u0, v0, u1, v1), z))
        for p, q in zip(us[:-1], us[1:]):
            P = lambda u, v, d=0.0: (u, v, float(z(u, v)) - d)
            self.m.face(STONE_M, P(p, v0), P(q, v0), P(q, v1), P(p, v1), (0, 0, 1), FLOOR)
            self.m.face(STONE_M, P(p, v0, 0.4), P(q, v0, 0.4), P(q, v0), P(p, v0), (0, -1, 0), GRANITE)
            if back is not None:
                self.m.face(STONE_M, P(p, v1, 0.4), P(q, v1, 0.4), P(q, v1), P(p, v1), (0, 1, 0), GRANITE)
        self.z = z

    def column(self, u, v, z0):
        """A round granite column with its square foot and slab."""
        m, W = self.m, self.F.W
        m.box(STONE_M, u - 0.27, u + 0.27, v - 0.27, v + 0.27, z0 - 0.4, z0 + 0.17, GRANITE)
        m.tube(STONE_M, [W(u, v, z0 + 0.17), W(u, v, SPRING - 0.2)], 0.205, GRANITE, k=12)
        m.tube(STONE_M, [W(u, v, SPRING - 0.27), W(u, v, SPRING - 0.2)], 0.25, GRANITE, k=12)
        m.box(STONE_M, u - 0.29, u + 0.29, v - 0.29, v + 0.29, SPRING - 0.2, SPRING - 0.1, GRANITE)
        m.box(STONE_M, u - 0.34, u + 0.34, v - 0.34, v + 0.34, SPRING - 0.1, SPRING + 0.01, GRANITE)

    def sconce(self, u, z=205.75):
        """The globe on its bent arm, on the wall over a pair of columns."""
        W, d = self.F.W, self.d
        d.tube(METAL, [W(u, 0.0, z - 0.32), W(u, -0.16, z - 0.36), W(u, -0.27, z - 0.27), W(u, -0.27, z - 0.12)], 0.028, DARK, k=6)
        d.blob(STONE_M, W(u, -0.27, z + 0.06), (0.19, 0.19, 0.19), (252, 250, 240), Smooth(), k=9)

    def pendant(self, u, v, z=205.55, top=207.2):
        W, d = self.F.W, self.d
        d.tube(METAL, [W(u, v, z), W(u, v, top)], 0.012, DARK, k=4)
        d.blob(STONE_M, W(u, v, z), (0.2, 0.2, 0.2), (252, 250, 240), Smooth(), k=9)

    def vaults(self, sd, wall):
        """The underside of a wall over its arches, half a metre deep; not its ends and its top, which other walls cover."""
        for p in sk._polys(wall):
            c = np.array(shapely.geometry.polygon.orient(p).exterior.coords)
            for a, b in zip(c[:-1], c[1:]):
                n = np.array([b[1] - a[1], a[0] - b[0]])
                L = np.hypot(*n)
                if L < 1e-6 or n[1] > 0.99 * L or (abs(n[0]) > 0.99 * L and min(a[1], b[1]) < SPRING + 0.01 and max(a[1], b[1]) > TOP - 0.01):
                    continue
                self.m.quad(STONE_M, [self.F.W(*sd.P(*q, o)) for q, o in ((a, -0.5), (b, -0.5), (b, 0.0), (a, 0.0))],
                            sd._world(self.m, (n[0] / L, 0, n[1] / L)), [(0, 0), (1, 0), (1, 1), (0, 1)], BRICK)

    def arcade(self, sd, plan, ztop, floor, sconces=True, skip_columns=0):
        """The front wall over the columns of a Side. plan: [(s of the middle, width)] of the arches in order."""
        m = self.m
        edge = [0.0] + [x for s, w in plan for x in (s - w / 2, s + w / 2)] + [sd.L]
        wall = shapely.box(0, SPRING, sd.L, ztop)
        for s, w in plan:
            wall = wall.difference(arch(s, SPRING - 1.0, w, 1.0 + w / 2, n=20))
        sd.panel(m, PLASTER, wall, pl(CREAM))
        self.vaults(sd, wall)
        for s, w in plan:                                           # the thin raw edge of the arch, 2 cm proud of the plaster
            ring = sk.head_ring(s, SPRING, w, w / 2, 0.085, n=20)
            sd.plate(m, ring, TRIM, 0.0, 0.02, STONE_M)
        inner = Side(sd.uv(sd.L, -0.5), sd.uv(0, -0.5))              # its back, seen from under the vault
        inner.panel(m, PLASTER, shapely.affinity.scale(wall, -1, 1, origin=(sd.L / 2, 0)), pl(CREAM_IN))
        for i, (a, b) in enumerate(zip(edge[0::2], edge[1::2])):
            if i < skip_columns:
                continue
            c = (a + b) / 2
            for s in ((c,) if b - a < 0.7 else (c - 0.3, c + 0.3)):
                u, v = sd.uv(s, -0.25)
                self.column(u, v, floor(u, v))
            if sconces and b - a > 0.7:
                self.sconce(sd.uv(c)[0])

    def shop(self, sd, s0, s1, cell, z0, z1=ZW, trans=None):
        """A shop window of a Side: its picture on a solid wall, in a dark frame that stands out, over a stone step."""
        m, d, A = self.m, self.d, self.A
        sd.box(m, s0, s1, z0 - 0.4, z0 + 0.18, (196, 190, 178), 0.1, mat=STONE_M)
        sd.fill(d, A, cell, shapely.box(s0, z0 + 0.18, s1, z1), 0.02)
        for s in (s0, s1):
            sd.box(m, s - 0.09, s + 0.09, z0 + 0.1, z1, DARK, 0.12, mat=METAL)
        sd.box(m, s0, s1, z1 - 0.07, z1 + 0.07, DARK, 0.12, mat=METAL)

    def sign(self, sd, cell, s, z, w, h, o=0.0, th=0.1):
        """Cut-out letters standing off the wall: the picture twice, the one behind in shadow."""
        A = self.A
        for k, c in ((0.03, (92, 88, 80)), (th, WHITE)):
            sd.fill(self.d, A, cell, shapely.box(s - w / 2, z, s + w / 2, z + h), o + k, CUT, c)

    def brand(self, sd, s, z, w):
        """The name in white between two yellow marks, w wide in all."""
        k = w / 5.0
        self.sign(sd, "mcname", s, z, 3.3 * k, 0.62 * k)
        for q in (-1, 1):
            self.sign(sd, "humps", s + q * 2.4 * k, z + 0.08 * k, 1.35 * k, 0.29 * k)

    def ceiling(self, u0, u1, v0, v1, z=207.2):
        m_flat(self.m, PLASTER, shapely.box(u0, v0, u1, v1), z, pl(CREAM_IN), 4.0, up=False)

    def block(self, u0, u1, v0, v1, z0, zr, parapet=0.12, sides="lrb", col=CREAM):
        """A flat-roofed part: gravel, its low edge and its walls (l: -u, r: +u, b: +v, f: -v)."""
        self.m.flat_roof([(u0, v0), (u1, v0), (u1, v1), (u0, v1)], zr, (168, 164, 156), parapet=parapet, coping=0.22, wall_col=TRIM)
        P = {"l": ((u0, v1), (u0, v0)), "r": ((u1, v0), (u1, v1)), "b": ((u1, v1), (u0, v1)), "f": ((u0, v0), (u1, v0))}
        for k in sides:
            sd = Side(*P[k])
            sd.panel(self.m, PLASTER, shapely.box(0, z0, sd.L, zr), pl(col))

    def back_openings(self, sd, items):
        """[(s, z over the ground, w, h, cell)] on a back wall."""
        for s, z, w, h, cell in items:
            u, v = sd.uv(s, 0.6)
            g = self.ground(u, v)
            sd.box(self.m, s - w / 2 - 0.08, s + w / 2 + 0.08, g + z - 0.08, g + z + h + 0.08, TRIM, 0.05)
            sd.fill(self.d, self.A, cell, rect(s, g + z, w, h), 0.07)

    def unit(self, u, v, z, a, b, h):
        """An air handling unit on the roof."""
        m = self.m
        m.box(METAL, u - a / 2, u + a / 2, v - b / 2, v + b / 2, z + 0.12, z + h, (206, 208, 206))
        m.box(METAL, u - a / 2 + 0.1, u + a / 2 - 0.1, v - b / 2 + 0.1, v + b / 2 - 0.1, z - 0.02, z + 0.12, (120, 120, 118))
        for x in np.arange(u - a / 2 + 0.55, u + a / 2 - 0.4, 1.0):
            m.tube(METAL, [m.F.W(x, v, z + h), m.F.W(x, v, z + h + 0.12)], 0.36, (92, 94, 96), k=12)

    def outline(self):
        return shapely.Polygon(self.CUT)

    @classmethod
    def footprint(cls):
        """The level polygon of the piece (dati/luoghi_ticino.json holds the three: case_auto and catene keep off them)."""
        c = np.array(cls.CUT, float)
        return shapely.Polygon(cls.F.W(c[:, 0], c[:, 1], 0)[:, :2])

    def site(self):
        c = np.array(self.CUT, float)
        P = self.F.W(c[:, 0], c[:, 1], 0)[:, :2]
        return (*P.min(0) - 5, *P.max(0) + 5)


class Smooth:
    """A generator without noise: blob() makes a clean ball."""
    @staticmethod
    def standard_normal(shape):
        return np.zeros(shape)

    @staticmethod
    def random(*_):
        return 0.5


def bays(L, single, double, n=6, singles=(2, 3, 4)):
    """The arches of an arcade: pairs of columns at both ends and beside the outer arches, one column between the others."""
    piers = [single if i in singles else double for i in range(n + 1)]
    w = (L - sum(piers)) / n
    out, s = [], 0.0
    for i in range(n):
        s += piers[i]
        out.append((s + w / 2, w))
        s += w
    return out


class Restaurant(Piece):
    """The south arcade: boutique, hairdresser, the restaurant in the two last arches; the long wall to the river."""
    F, NAME = FS, "ristorante"
    D = 19.8                                                        # how far the wall to the river goes back
    CUT = [(-3.4, -2.2), (LS + 0.2, -2.2), (LS + 0.2, 17.0), (15.0, 17.0), (15.0, 21.0), (-1.0, 21.0), (-3.4, 15.5)]

    def build(self, A, g):
        self.A, m, d, D = A, self.m, self.d, self.D
        self.floor(-0.3, LS, -0.3, IN)
        front, end = Side((0, 0), (LS, 0)), Side((0, D), (0, 0))
        plan = bays(LS, 0.45, 1.1)
        self.arcade(front, plan, TOP, self.z)
        self.ceiling(0.4, LS, 0.4, IN)
        shops = Side((0, IN), (LS, IN))
        shops.panel(m, PLASTER, shapely.box(0.3, 201.6, LS, 207.3), pl((206, 150, 92)))
        cells = ("boutique0", "boutique1", "boutique2", "barber", "mc_seats", "mc_door")
        at = [0.52] + [(a[0] + b[0]) / 2 for a, b in zip(plan[:-1], plan[1:])] + [LS]          # inside the end wall
        for i, c in enumerate(cells):
            self.shop(shops, at[i] + 0.09, at[i + 1] - 0.09, c, float(self.z((at[i] + at[i + 1]) / 2, 1)))
            if i < 4:
                shops.box(m, at[i], at[i + 1], ZW + 0.07, 207.2, DARK if i < 3 else (70, 68, 66), 0.06)
        for i in range(3):
            self.sign(shops, "boutique", plan[i][0], ZW + 0.2, 2.9, 0.42, 0.06, 0.09)
        self.sign(shops, "humps", plan[4][0] + 0.95, ZW + 0.45, 1.4, 0.3)
        self.sign(shops, "mcname", plan[4][0] - 0.75, ZW + 0.4, 1.9, 0.36)
        self.sign(shops, "humps", plan[5][0], ZW + 0.42, 1.9, 0.41)
        s, w = plan[3]                                              # the blue blind of the hairdresser fills its arch
        front.fill(d, A, "blind_barber", arch(s, SPRING - 0.35, w, 0.35 + w / 2, n=20), -0.3)
        inner = Side((LS, 0.3), (0, 0.3))
        inner.panel(d, PLASTER, arch(LS - s, SPRING - 0.35, w, 0.35 + w / 2, n=20), pl((30, 62, 140)), 0.02)
        for s, _ in plan:
            self.pendant(s, 1.9)
        for s in (plan[0][0], plan[1][0]):                          # the glass cases of the boutique between the columns
            zf = float(self.z(s, 1))
            m.box(METAL, s - 1.3, s + 1.3, 2.3, 2.9, zf, zf + 0.5, DARK)
            for f, u, v, L in (("-v", s, 2.3, 2.6), ("+v", s, 2.9, 2.6), ("-u", s - 1.3, 2.6, 0.6), ("+u", s + 1.3, 2.6, 0.6)):
                m.picture(ATLAS, u, v, zf + 0.5, L, 1.1, f, A, "case", off=0.0)
            m.box(METAL, s - 1.3, s + 1.3, 2.3, 2.9, zf + 1.6, zf + 1.65, (180, 182, 184))
        u = plan[5][0] + 1.35                                       # the lit menu stand beside the door
        zf = float(self.z(u, 0.7))
        m.box(METAL, u - 0.36, u + 0.36, 0.75, 1.0, zf, zf + 2.0, (186, 188, 190))
        for f, v in (("-v", 0.75), ("+v", 1.0)):
            m.picture(ATLAS, u, v, zf + 0.12, 0.6, 1.76, f, A, "menu", off=0.012)
        # the end towards the river: one arch, then the shop window under the tiled roof, then plain wall
        a, w = D - 0.55 - 1.55 - 0.05, 2.9
        rest = shapely.box(a - w / 2 - 0.5, SPRING, D, TOP).difference(arch(a, SPRING - 1, w, 1 + w / 2, n=20))
        end.panel(m, PLASTER, rest, pl(CREAM))
        self.vaults(end, rest)
        end.plate(m, sk.head_ring(a, SPRING, w, w / 2, 0.085, n=20), TRIM, 0.0, 0.02, STONE_M)
        inner = Side(end.uv(D, -0.5), end.uv(a - w / 2 - 0.5, -0.5))
        inner.panel(m, PLASTER, shapely.affinity.translate(shapely.affinity.scale(rest, -1, 1, origin=(0, 0)), D, 0), pl(CREAM_IN))
        s0 = a - w / 2 - 0.5
        end.panel(m, PLASTER, shapely.box(0, 199.4, s0, TOP), pl(CREAM))
        end.panel(m, PLASTER, shapely.box(s0, 201.4, s0 + 0.5, SPRING), pl(CREAM))
        end.rims(m, PLASTER, shapely.box(s0, 201.4, s0 + 0.5, SPRING), pl(CREAM), -0.5, 0.0)
        self.brand(end, a - 1.4, 207.05, 5.2)
        zf = self.ground(-0.8, 7.5)
        self.shop(end, s0 - 4.6, s0 - 0.75, "boutique1", zf, zf + 2.75)
        end.fill(d, A, "notice", rect(s0 - 0.2, zf + 0.9, 0.55, 1.1), 0.03)
        self.tiled_canopy(s0)
        # the roof: the front part, the tall kitchen behind it, the store towards the garden
        self.block(0, LS, 0, 10.6, 202, 208.0, sides="")
        self.block(0, LS, 10.6, 15.8, 200, 209.05, sides="lrbf")
        self.block(0, 14.2, 15.8, D, 200, 208.65, sides="lrb")
        cornice(m, [(0, 10.6), (0, 0), (LS, 0), (LS, 10.6)], TOP - 0.24, TOP + 0.02, 0.34, TRIM, closed=False, mat=STONE_M)
        back = Side((LS, 15.8), (14.2, 15.8))
        self.back_openings(back, [(2.4, 0.05, 1.1, 2.2, "door"), (5.6, 1.0, 1.9, 1.1, "brown"), (9.0, 1.0, 1.9, 1.1, "brown")])
        self.unit(18.6, 7.0, 208.0, 2.6, 5.0, 1.5)
        self.unit(21.4, 6.2, 208.0, 1.8, 1.8, 1.3)
        self.unit(7.5, 17.8, 208.65, 1.0, 1.0, 0.8)
        front.a = np.zeros(2)
        self.brand(front, (plan[4][0] + plan[5][0]) / 2 - 0.9, 207.2, 4.7)
        self.pylon(LS - 1.6, 1.3)

    def tiled_canopy(self, s0):
        """The narrow lean-to of tiles over the shop window: v 5 to 15."""
        m, v0, v1, zi, zo, o = self.m, self.D - s0 + 0.1, 15.4, 205.55, 205.0, 1.9
        P = [(0, v0, zi), (0, v1, zi), (-o, v1, zo), (-o, v0, zo)]
        n = (-(zi - zo) / o, 0, 1)
        L = math.hypot(o, zi - zo) / ck.ROOF_TILE
        m.face(ck.ROOF, *P, n, ck.tint((132, 110, 92), ck.TEGOLE_MEAN), uvs=[(v0 / ck.ROOF_TILE, L), (v1 / ck.ROOF_TILE, L), (v1 / ck.ROOF_TILE, 0), (v0 / ck.ROOF_TILE, 0)])
        m.face(METAL, *[(u, v, z - 0.1) for u, v, z in P], (-n[0], 0, -1), (92, 82, 72))
        m.face(METAL, (-o, v0, zo - 0.1), (-o, v1, zo - 0.1), (-o, v1, zo), (-o, v0, zo), (-1, 0, 0), (104, 92, 80))
        for v, q in ((v0, -1), (v1, 1)):
            m.face(METAL, (0, v, zi - 0.1), (-o, v, zo - 0.1), (-o, v, zo), (0, v, zi), (0, q, 0), (104, 92, 80))
        for v in np.arange(v0 + 0.25, v1, 1.24):
            m.tube(METAL, [m.F.W(0, v, zi - 0.95), m.F.W(-o + 0.25, v, zo - 0.12)], 0.045, (92, 82, 72), k=6)

    def pylon(self, u, v):
        """The mark over its red board on the roof, seen from both ends of the street."""
        m, d, A, W, z = self.m, self.d, self.A, self.F.W, 209.55
        for q in (-0.35, 0.35):
            m.tube(METAL, [W(u, v + q, 207.9), W(u, v + q, z)], 0.05, (120, 120, 118), k=8)
        m.box(METAL, u - 0.11, u + 0.11, v - 0.9, v + 0.9, z, z + 0.5, (196, 28, 32))
        for f, q in (("-u", -1), ("+u", 1)):
            d.picture(ATLAS, u + q * 0.11, v, z + 0.03, 1.74, 0.44, f, A, "board", off=0.012)
            d.picture(CUT, u + q * 0.05, v, z + 0.5, 1.8, 0.39, f, A, "humps", off=0.012)


class Portal(Piece):
    """The entrance of the old Grand Hotel: the tall block with its big frame, open right through to the garden."""
    F, NAME = FG, "portale"
    CUT = [(-0.4, -2.0), (LG + 0.4, -2.0), (LG + 0.4, 15.6), (-0.4, 15.6)]      # behind: the posts of the old roof
    D, U0, U1, ZO, ZR = 10.0, 1.65, 10.05, 207.35, 209.95

    def build(self, A, g):
        self.A, m, d = A, self.m, self.d
        U0, U1, D, ZO, ZR = self.U0, self.U1, self.D, self.ZO, self.ZR
        self.floor(U0, U1, -0.25, D + 0.25, back=D + 0.9, step=1.2)
        front, back = Side((0, 0), (LG, 0)), Side((LG, D), (0, D))
        for sd in (front, back):
            a = U0 if sd is front else LG - U1
            hole = shapely.box(a, 200, a + U1 - U0, ZO)
            sd.panel(m, PLASTER, shapely.box(0, 201.2, LG, ZR).difference(hole), pl(CREAM))
            frame = shapely.box(a - 0.55, 201.2, a + U1 - U0 + 0.55, ZO + 0.5).difference(hole)
            sd.plate(m, frame, (178, 174, 164), 0.0, 0.09, STONE_M)
        for k, sd in (("l", Side((0, D), (0, 0))), ("r", Side((LG, 0), (LG, D)))):
            sd.panel(m, PLASTER, shapely.box(0, 202, sd.L, ZR), pl(CREAM))
        # the passage: the restaurant's glass on the left, the shop's on the right
        left, right = Side((U0, 0), (U0, D)), Side((U1, D), (U1, 0))
        for sd, cells, col in ((left, ("mc_seats", "mc_side", "mc_seats"), (206, 150, 92)), (right, ("dark0", "dark1", "dark0"), (52, 54, 56))):
            sd.panel(m, PLASTER, shapely.box(0, 201.2, D, ZO), pl(col))
            n = len(cells)
            for i, c in enumerate(cells):
                s0, s1 = 0.55 + i * (D - 1.1) / n, 0.55 + (i + 1) * (D - 1.1) / n
                p = sd.uv((s0 + s1) / 2)
                self.shop(sd, s0, s1, c, float(self.z(*p)))
            for s0 in (0.0, D - 0.46):
                sd.box(m, s0, s0 + 0.46, 201.2, ZO, (206, 200, 186), 0.02)
        self.sign(left, "humps", 5.0, 206.25, 2.2, 0.47)
        m_flat(m, PLASTER, shapely.box(U0, 0, U1, D), ZO, pl(CREAM_IN), 4.0, up=False)
        front.panel(d, PLASTER, shapely.box(U0, ZO - 0.62, U1, ZO), pl((232, 220, 190)), -0.35)        # the rolled-up blind
        Side((U1, 0.4), (U0, 0.4)).panel(d, PLASTER, shapely.box(0, ZO - 0.62, U1 - U0, ZO), pl((232, 220, 190)))
        for v in (2.4, 5.0, 7.6):
            self.pendant((U0 + U1) / 2, v, 206.0, ZO)
        self.sign(front, "albergo0", LG / 2, 208.82, 7.0, 0.62, th=0.12)
        self.sign(front, "albergo1", LG / 2, 208.06, 3.6, 0.62, th=0.12)
        self.block(0, LG, 0, D, 202, 209.45, parapet=0.42, sides="")
        cornice(m, sk.box_outline(0, LG, 0, D), ZR - 0.24, ZR + 0.02, 0.34, TRIM, mat=STONE_M)


class Shops(Piece):
    """The north arcade with its shops, the low shop with the awning, up to the tall house of Via Stazione 3."""
    F, NAME = FN, "negozi"
    LA = 31.6                                                       # the end of the low shop
    CUT = [(0.1, -2.2), (31.6, -2.2), (31.6, 10.0), (30.9, 10.0), (30.9, 25.0), (7.0, 25.0), (7.0, 17.0), (0.1, 17.0)]

    def build(self, A, g):
        self.A, m, d = A, self.m, self.d
        self.floor(0.0, self.LA, -0.3, IN)
        front = Side((0, 0), (LN, 0))
        plan = bays(LN, 0.45, 1.0)
        self.arcade(front, plan, TOP, self.z)
        self.ceiling(0, LN, 0.4, IN)
        shops = Side((0, IN), (LN, IN))
        shops.panel(m, PLASTER, shapely.box(0, 201.6, LN, 207.3), pl(CREAM_IN))
        at = [0.0] + [(a[0] + b[0]) / 2 for a, b in zip(plan[:-1], plan[1:])] + [LN]
        for i, c in enumerate(("clothes0", "clothes1", "brown", "brown", "browndoor", "brown")):
            z = float(self.z((at[i] + at[i + 1]) / 2, 1))
            marble = i > 1 and c != "browndoor"
            if marble:
                shops.box(m, at[i], at[i + 1], z - 0.3, z + 0.75, (206, 196, 176), 0.08, mat=STONE_M)
            self.shop(shops, at[i] + 0.09, at[i + 1] - 0.09, c, z + (0.6 if marble else 0.0))
        for s, w in plan[:2]:
            g_ = arch(s, SPRING, w, w / 2, n=20)
            front.fill(d, A, "blind", g_, -0.3)
            Side((LN, 0.32), (0, 0.32)).panel(d, PLASTER, arch(LN - s, SPRING, w, w / 2, n=20), pl((34, 70, 158)))
        for s, _ in plan:
            self.pendant(s, 1.9)
        Side((LN, 0), (LN, 0.5)).panel(m, PLASTER, shapely.box(0, SPRING, 0.5, TOP), pl(CREAM))
        # the low shop
        low = Side((LN, IN), (self.LA, IN))
        low.panel(m, PLASTER, shapely.box(0, 201.6, low.L, 207.3), pl((64, 66, 70)))
        zf = float(self.z(27, 1))
        self.shop(low, 0.1, 3.1, "dark0", zf, 205.4)
        self.shop(low, 3.1, low.L - 0.1, "dark1", zf, 205.4)
        self.ceiling(LN, self.LA, 0.0, IN, 206.7)
        m.box(METAL, LN + 0.02, self.LA, -0.12, 0.2, 206.7, 207.3, (86, 76, 70), skip=("+v",))
        for a, b, mesh in ((206.72, 205.75, d),):                   # the grey awning along its edge
            for off, nf in ((0.0, (0, -0.8, 0.6)), (0.02, (0, 0.8, -0.6))):
                P = [(LN + 0.15, -0.95 + off, b), (self.LA - 0.1, -0.95 + off, b), (self.LA - 0.1, -0.13 + off, a), (LN + 0.15, -0.13 + off, a)]
                mesh.face(ATLAS, *P, nf, WHITE, uvs=A.uv("awning"))
        for u in (LN + 2.0, LN + 5.2):
            W, z = self.F.W, float(self.z(u, 0.4))
            m.tube(STONE_M, [W(u, 0.35, z - 0.2), W(u, 0.35, 206.75)], 0.19, (170, 168, 160), k=12)
        # the roofs: front, tall part, the ribbed store towards the garden
        self.block(0, LN, 0, 10.6, 202, 208.0, sides="")
        self.block(0, LN, 10.6, 15.8, 201, 209.05, sides="lrbf")
        self.block(LN, self.LA, 0.0, 24.6, 202, 207.45, sides="br", col=(200, 194, 180))
        cornice(m, [(LN, 10.6), (LN, 0), (0, 0), (0, 10.6)][::-1], TOP - 0.24, TOP + 0.02, 0.34, TRIM, closed=False, mat=STONE_M)
        self.store(7.6, LN, 15.8, 23.7, 208.95, 210.05)
        self.unit(12.5, 12.6, 209.05, 1.3, 1.3, 0.8)
        self.unit(19.0, 13.2, 209.05, 1.6, 1.2, 0.7)
        self.back_openings(Side((LN, 23.7), (7.6, 23.7)), [(3.0, 0.9, 2.4, 1.6, "brown"), (7.5, 0.9, 2.4, 1.6, "brown"), (12.0, 0.05, 1.1, 2.2, "door"), (14.6, 0.9, 2.4, 1.6, "brown")])

    def store(self, u0, u1, v0, v1, ze, zr):
        """The part under the ribbed sheet roof, its ridge along the building."""
        m, vm, o = self.m, (v0 + v1) / 2, 0.3
        for sd in (Side((u0, v1), (u0, v0)), Side((u1, v0), (u1, v1))):
            sd.panel(m, PLASTER, shapely.Polygon([(0, 201), (sd.L, 201), (sd.L, ze), (sd.L / 2, zr), (0, ze)]), pl(CREAM))
        Side((u1, v1), (u0, v1)).panel(m, PLASTER, shapely.box(0, 201, u1 - u0, ze), pl(CREAM))
        for a, q in ((v0, -1), (v1 + o, 1)):
            z = ze - (0.07 if q > 0 else 0)
            P = [(u0 - o, a, z), (u1 + o, a, z), (u1 + o, vm, zr), (u0 - o, vm, zr)]
            for dz, s, col in ((0.05, 1, (214, 208, 190)), (0.0, -1, (150, 146, 134))):
                m.face(sk.RIB, *[(u, v, zz + dz) for u, v, zz in P], (0, s * q * (zr - ze) / 3, s), col,
                       uvs=[(0, 0), (0, u1 - u0), (3, u1 - u0), (3, 0)])
            m.face(METAL, (u0 - o, a, z), (u1 + o, a, z), (u1 + o, a, z + 0.05), (u0 - o, a, z + 0.05), (0, q, 0), (190, 184, 168))


# ------------------------------------------------------------------ the pictures
def _bars(d, w, h, xs, ys, col=DARK, t=7):
    for x in xs:
        d.line([(w * x, 0), (w * x, h)], fill=col, width=t)
    for y in ys:
        d.line([(0, h * y), (w, h * y)], fill=col, width=t)
    d.rectangle([0, 0, w - 1, h - 1], outline=col, width=t)


def _mannequin(d, x, y, h, col, low, skirt, body=(226, 220, 212)):
    """A white shop dummy h px tall standing at x, y: a jacket, then trousers or a skirt."""
    def poly(pts, c):
        d.polygon([(x + a * h, y - b * h) for a, b in pts], fill=c)
    for q in (-1, 1):
        poly([(q * 0.018, 0.5), (q * 0.062, 0.5), (q * 0.045, 0.02), (q * 0.02, 0.02)], body if skirt else low)
        poly([(q * 0.085, 0.8), (q * 0.11, 0.78), (q * 0.125, 0.46), (q * 0.098, 0.46)], col)
        poly([(q * 0.1, 0.46), (q * 0.122, 0.46), (q * 0.115, 0.42), (q * 0.105, 0.42)], body)
    if skirt:
        poly([(-0.062, 0.52), (0.062, 0.52), (0.088, 0.27), (-0.088, 0.27)], low)
    poly([(-0.018, 0.88), (0.018, 0.88), (0.022, 0.81), (-0.022, 0.81)], body)
    poly([(-0.03, 0.83), (0.03, 0.83), (0.098, 0.795), (0.064, 0.62), (0.075, 0.47), (-0.075, 0.47), (-0.064, 0.62), (-0.098, 0.795)], col)
    poly([(-0.02, 0.83), (0.02, 0.83), (0.0, 0.7)], tuple(min(255, c + 60) for c in col))
    d.ellipse([x - 0.036 * h, y - h, x + 0.036 * h, y - 0.875 * h], fill=body)


def boutique_cell(w, h, rng, k):
    """The boutique lit at night and by day: white room, spots, a rail of clothes at the back, dummies at the glass."""
    im = Image.new("RGB", (w * 2, h * 2), (214, 208, 194))
    d = ImageDraw.Draw(im)
    W, H = w * 2, h * 2
    for y in range(int(H * 0.86)):
        c = 1.0 - 0.28 * y / H
        d.line([(0, y), (W, y)], fill=(int(236 * c), int(230 * c), int(214 * c)))
    d.rectangle([0, 0, W, H * 0.07], fill=(120, 116, 108))
    for x in range(40, W, 96):
        d.ellipse([x, H * 0.035, x + 30, H * 0.06], fill=(255, 252, 236))
    x = W * 0.05
    while x < W * 0.94:                                             # the rail at the back
        a = float(rng.uniform(12, 22))
        d.rectangle([x, H * 0.36, x + a, H * rng.uniform(0.62, 0.7)], fill=tuple(int(v * 0.7 + 60) for v in muted(rng)))
        x += a + 2 if rng.random() > 0.07 else 60
    d.line([(W * 0.04, H * 0.355), (W * 0.95, H * 0.355)], fill=(110, 110, 110), width=5)
    im = im.filter(ImageFilter.GaussianBlur(3))
    d = ImageDraw.Draw(im)
    d.rectangle([0, H * 0.86, W, H], fill=(126, 114, 98))
    if k == 0:                                                      # the poster
        d.rectangle([W * 0.41, H * 0.2, W * 0.6, H * 0.7], fill=(84, 116, 150))
        d.ellipse([W * 0.47, H * 0.3, W * 0.54, H * 0.42], fill=(214, 184, 160))
        d.polygon([(W * 0.43, H * 0.7), (W * 0.47, H * 0.44), (W * 0.54, H * 0.44), (W * 0.58, H * 0.7)], fill=(236, 232, 224))
    dark = [(34, 34, 38), (40, 48, 70), (112, 40, 48), (150, 128, 100), (92, 94, 98), (206, 200, 188), (58, 72, 60)]
    for x in {0: (0.12, 0.27, 0.74, 0.89), 1: (0.13, 0.33, 0.6, 0.86), 2: (0.15, 0.45, 0.62, 0.84)}[k]:
        i, j = rng.integers(0, len(dark), 2)
        _mannequin(d, W * (x + rng.uniform(-0.02, 0.02)), H * rng.uniform(0.92, 0.96), H * rng.uniform(0.66, 0.72), dark[i], dark[j], rng.random() < 0.4)
    im = Image.blend(im.resize((w, h), Image.LANCZOS), ck.glass(w, h, rng, base=(60, 66, 70), sky=40).convert("RGB"), 0.14)
    _bars(ImageDraw.Draw(im), w, h, (1 / 3, 2 / 3) if k != 1 else (0.5,), (), t=6)
    return im


def restaurant_cell(w, h, rng, kind):
    """The restaurant behind its black window bars: lamps, the wooden wall, the lit menu boards, stools; or the doors with the
    ordering screens."""
    im = Image.new("RGB", (w, h), (212, 168, 116))
    d = ImageDraw.Draw(im)
    for y in range(0, int(h * 0.62), 9):                            # wood panels
        c = int(rng.integers(-10, 10))
        d.rectangle([0, y, w, y + 8], fill=(196 + c, 146 + c, 92 + c))
    d.rectangle([0, 0, w, h * 0.13], fill=(236, 224, 200))
    d.rectangle([0, h * 0.8, w, h], fill=(122, 108, 92))
    d.rectangle([w * 0.05, h * 0.36, w * 0.95, h * 0.42], fill=(250, 240, 214))
    if kind != "door":
        for i in range(4):                                          # the menu boards over the counter
            x = w * (0.1 + 0.21 * i)
            d.rectangle([x, h * 0.44, x + w * 0.17, h * 0.58], fill=(34, 32, 32))
            for q in range(3):
                a = x + 6 + q * w * 0.055
                d.ellipse([a, h * 0.46, a + w * 0.04, h * 0.5], fill=((226, 160, 60), (196, 62, 40), (238, 214, 130))[q])
                d.line([(a, h * 0.54), (a + w * 0.04, h * 0.54)], fill=(230, 226, 214), width=3)
        d.rectangle([0, h * 0.62, w, h * 0.78], fill=(150, 104, 62))
        for y in np.arange(0.64, 0.78, 0.03):
            d.line([(0, h * y), (w, h * y)], fill=(118, 80, 46), width=3)
        for i in range(5):
            x = w * (0.1 + 0.2 * i)
            d.ellipse([x - 17, h * 0.77, x + 17, h * 0.795], fill=(228, 178, 44))
            d.line([(x, h * 0.79), (x, h * 0.94)], fill=(40, 40, 42), width=6)
    else:
        for i in range(3):                                          # the ordering screens
            x = w * (0.2 + 0.19 * i)
            d.rounded_rectangle([x, h * 0.46, x + w * 0.12, h * 0.9], 14, fill=(238, 238, 236))
            d.rectangle([x + 7, h * 0.49, x + w * 0.12 - 7, h * 0.71], fill=(48, 50, 56))
            d.rectangle([x + 13, h * 0.52, x + w * 0.12 - 13, h * 0.6], fill=(226, 162, 40))
        d.rectangle([w * 0.79, h * 0.42, w * 0.94, h * 0.72], fill=(232, 146, 26))
        ck.ctext(d, (w * 0.79, h * 0.45, w * 0.94, h * 0.55), "BUON", ck.font(ck.INTER_B, int(w * 0.034)), (40, 30, 20))
        ck.ctext(d, (w * 0.79, h * 0.54, w * 0.94, h * 0.64), "APPETITO", ck.font(ck.INTER_B, int(w * 0.024)), (40, 30, 20))
    for i in range(3):
        x = w * (0.2 + 0.3 * i)
        d.line([(x, 0), (x, h * 0.18)], fill=(40, 40, 42), width=3)
        d.ellipse([x - 13, h * 0.17, x + 13, h * 0.17 + 26], fill=(255, 250, 226))
    im = Image.blend(im, ck.glass(w, h, rng, base=(60, 66, 70), sky=40).convert("RGB"), 0.16)
    d = ImageDraw.Draw(im)
    if kind == "door":
        _bars(d, w, h, (0.16, 0.76), (0.3,), t=9)
        for x in (0.31, 0.46, 0.61):
            d.line([(w * x, h * 0.3), (w * x, h)], fill=DARK, width=9 if x == 0.46 else 6)
    else:
        _bars(d, w, h, (0.25, 0.5, 0.75), (0.2, 0.4), t=8)
    return im


def muted(rng):
    """The colour of a piece of clothing or of a box on a shelf, never a loud one."""
    c = rng.integers(40, 225, 3)
    return tuple(int(v) for v in c.mean() + 0.4 * (c - c.mean()))


def clothes_cell(w, h, rng):
    im = Image.new("RGB", (w, h), (84, 72, 60))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, w, h * 0.3], fill=(58, 50, 44))
    for x in range(12, w, 70):
        d.rectangle([x, int(h * 0.05), x + 40, int(h * 0.08)], fill=(250, 240, 210))
    for y0, y1 in ((0.32, 0.56), (0.62, 0.9)):
        d.line([(0, h * y0), (w, h * y0)], fill=(196, 196, 194), width=4)
        x = 6
        while x < w - 14:
            a = int(rng.integers(9, 17))
            c = muted(rng)
            d.polygon([(x + a / 2, h * y0), (x + a, h * (y0 + 0.03)), (x + a, h * (y1 - rng.uniform(0, 0.05))), (x, h * y1), (x, h * (y0 + 0.03))], fill=c)
            x += a + 1
    d.rectangle([0, h * 0.94, w, h], fill=(150, 138, 120))
    _bars(d, w, h, (0.5,), (0.27,), (66, 48, 38), 8)
    return im


def text_cell(text, w, h, fnt, size, fg, spacing=0):
    """Letters on nothing, for the cut-out material."""
    return ck.letters(text, w, h, (*fg, 0), (*fg, 255), fnt, size, spacing=spacing)


def textures():
    rng = np.random.default_rng(60 + 1)
    cells = {}
    for k in range(3):
        cells[f"boutique{k}"] = boutique_cell(400, 340, rng, k)
    cells["mc_seats"] = restaurant_cell(560, 400, rng, "seats")
    im = ck.glass(400, 340, rng, base=(40, 52, 70), sky=30).convert("RGB")      # the hairdresser: a picture behind the glass, waves
    d = ImageDraw.Draw(im)
    for q in range(4):
        P = [(x, 150 + 40 * q + 16 * math.sin(x / 60 + q)) for x in range(0, 401, 10)]
        d.line(P, fill=(120, 158, 196), width=7)
    d.rectangle([120, 90, 200, 300], fill=(28, 34, 44))
    for i in range(9):
        d.rectangle([126, 100 + 22 * i, 194, 112 + 22 * i], fill=muted(rng))
    d.rectangle([330, 90, 372, 150], fill=(206, 190, 80))
    _bars(d, 400, 340, (0.5,), (), t=8)
    cells["barber"] = im
    cells["mc_door"] = restaurant_cell(560, 400, rng, "door")
    cells["mc_side"] = restaurant_cell(560, 400, rng, "side")
    for k in range(2):
        cells[f"clothes{k}"] = clothes_cell(400, 340, rng)
    brown = (64, 48, 40)
    cells["brown"] = sk.glazing(440, 250, rng, frame=brown, cols=2, rows=(0.3,), base=(74, 78, 80), sky=60, bar=10, light=0.5)
    im = sk.glazing(440, 360, rng, frame=brown, cols=3, rows=(0.24,), base=(70, 76, 78), sky=56, bar=10, light=0.5)
    d = ImageDraw.Draw(im)
    d.rectangle([152, 92, 288, 356], outline=(196, 198, 200), width=10)
    cells["browndoor"] = im
    for k in range(2):
        cells[f"dark{k}"] = ck.curtain_cell(400, 300, rng, frame=(40, 42, 44), mull=2 + k, trans=0.2, inside=ck.shop_inside)
    case = ck.glass(400, 170, rng, base=(120, 130, 128), sky=60).convert("RGB")
    d = ImageDraw.Draw(case)
    for y in (60, 118, 166):
        d.line([(0, y), (400, y)], fill=(206, 212, 210), width=4)
        for i in range(12):
            x = int(rng.integers(8, 380))
            d.rectangle([x, y - int(rng.integers(12, 34)), x + int(rng.integers(8, 22)), y - 2], fill=muted(rng))
    cells["case"] = case
    menu = Image.new("RGB", (150, 440), (250, 244, 230))
    d = ImageDraw.Draw(menu)
    for i, c in enumerate(((222, 84, 40), (238, 176, 52), (206, 60, 44))):
        d.rectangle([8, 8 + 144 * i, 142, 144 + 144 * i], fill=c)
        burger(d, 75, 84 + 144 * i, 46)
    cells["menu"] = menu
    cells["notice"] = ck.letters("ORARI", 130, 260, (240, 240, 236, 255), (60, 60, 62, 255), ck.INTER_B, 30, outline=(90, 92, 94, 255))
    blind = Image.new("RGB", (400, 240), (38, 78, 172))
    d = ImageDraw.Draw(blind)
    for x in range(0, 400, 50):
        d.line([(x, 0), (x, 240)], fill=(32, 68, 154), width=3)
    cells["blind"] = blind
    im = Image.new("RGB", (480, 300), (30, 62, 140))
    d = ImageDraw.Draw(im)
    ck.ctext(d, (0, 110, 480, 180), "Parrucchiere", ck.font(ck.INTER_BL, 52), (190, 206, 232))
    ck.ctext(d, (0, 176, 480, 246), "da uomo", ck.font(ck.INTER_BL, 52), (190, 206, 232))
    cells["blind_barber"] = im
    aw = Image.new("RGB", (400, 90), (142, 145, 147))
    d = ImageDraw.Draw(aw)
    d.rectangle([0, 74, 400, 90], fill=(122, 125, 128))
    for x in range(0, 400, 40):
        d.line([(x, 0), (x, 90)], fill=(132, 135, 137), width=2)
    cells["awning"] = aw
    board = Image.new("RGB", (560, 140), (196, 28, 32))
    ck.ctext(ImageDraw.Draw(board), (0, 0, 560, 140), "McDonnell's", ck.font(ck.INTER_B, 84), (255, 255, 255))
    cells["board"] = board
    cells["mcname"] = text_cell("McDonnell's", 760, 144, ck.INTER_B, 122, (248, 248, 244))
    cells["humps"] = clean(_humps(420, 350).crop((0, 260, 420, 350)), YELLOW)       # as cut at Magliaso, without the empty part above
    cells["boutique"] = text_cell("BOUTIQUE RING", 560, 82, ck.INTER_B, 60, (244, 244, 240))
    red = (132, 62, 56)
    cells["albergo0"] = text_cell("GRANDE ALBERGONE", 1240, 112, ck.SERIF, 104, red, spacing=8)
    cells["albergo1"] = text_cell("LOCARNO", 640, 112, ck.SERIF, 104, red, spacing=8)
    cells["door"] = ck.letters("", 130, 260, (112, 116, 116, 255), (0, 0, 0, 255), ck.INTER_B, 10, outline=(84, 88, 88, 255))
    A = ck.dr.Atlas(2048)
    A.im.paste((255, 255, 255, 0), (0, 0, *A.im.size))         # or the edge of a cut-out picture shows a thin line from beside it
    # the solid ones, then the letters among themselves; tall ones first: they fill the rows better
    for k, im in sorted(cells.items(), key=lambda c: (c[1].mode == "RGBA" and c[1].getextrema()[3][0] < 255, -c[1].size[1])):
        A.put(k, im)
    return sk.files_of(A, rng), A


def clean(im, col):
    """The colour also where the picture is see-through, or its edges turn dark in the small copies."""
    out = Image.new("RGBA", im.size, (*col, 0))
    out.paste(im, (0, 0), im)
    out.putalpha(im.getchannel("A"))
    return out


def burger(d, x, y, r):
    d.pieslice([x - r, y - r, x + r, y + r * 0.7], 180, 360, fill=(206, 138, 62))
    d.rectangle([x - r, y - 4, x + r, y + 6], fill=(108, 156, 60))
    d.rectangle([x - r, y + 6, x + r, y + 20], fill=(98, 56, 36))
    d.rounded_rectangle([x - r, y + 20, x + r, y + 36], 8, fill=(206, 138, 62))


# ------------------------------------------------------------------ the pavement
# the trees in their gratings (orthophoto): this side of the street, then the other one
TREES = [(-5695.2, 19898.2), (-5691.0, 19909.0), (-5686.6, 19918.2), (-5684.0, 19927.4), (-5682.0, 19937.0),
         (-5661.0, 19923.5), (-5667.5, 19916.0), (-5675.0, 19907.5), (-5680.0, 19900.0), (-5685.0, 19892.0), (-5689.5, 19883.5)]
TREE, TREE_H = "tree_beech_small_d", 11.71
CLUTTER = "/levels/italy/art/shapes/buildings/italy_clutter_"


def plant(root, pieces):
    """The street trees into the forest; the plants that stand in the new buildings and on their floors out of it."""
    lvl = os.path.join(root, "levels", LEVEL_NAME)
    g = ck.Ground(root, f"levels/{LEVEL_NAME}")
    rng = np.random.default_rng(11)
    out, have = 0, []
    for f in glob.glob(os.path.join(lvl, "forest", "*.forest4.json")):
        rows = [l for l in open(f, encoding="utf-8").read().splitlines() if l.strip()]
        P = np.array([json.loads(l)["pos"][:2] for l in rows]).reshape(-1, 2)
        near = np.flatnonzero(np.hypot(P[:, 0] + 5697, P[:, 1] - 19905) < 60)
        if not len(near):
            continue
        tree = os.path.basename(f).startswith(("tree_", "holm", "cypress_tree", "far_"))
        gone = set()
        for s in pieces:
            u, v = s.F.uv(P[near])
            area = s.outline().intersection(shapely.box(-50, -0.5, 50, 50)).buffer(1.0 if tree else 0.2)
            gone |= set(near[shapely.contains_xy(area, u, v)].tolist())
        if tree:
            have += [P[k] for k in near if k not in gone]
        if gone:
            out += len(gone)
            write(f, "".join(l + "\n" for k, l in enumerate(rows) if k not in gone))
    f = os.path.join(lvl, "forest", f"{TREE}.forest4.json")
    rows = open(f, encoding="utf-8").read().splitlines() if os.path.exists(f) else []
    n = 0
    for x, y in TREES:
        if have and min(math.hypot(x - q[0], y - q[1]) for q in have) < 3.0:
            continue
        rows.append(json.dumps({"ctxid": 1, "pos": [x, y, round(float(g(x, y)) - 0.1, 3)], "rotationMatrix": bng.rot_local_x_to(rng.uniform(0, 2 * math.pi)),
                                "scale": round(rng.uniform(9.0, 11.0) / TREE_H, 4), "type": TREE}, separators=(",", ":")))
        n += 1
    write(f, "".join(l + "\n" for l in rows if l.strip()))
    print(f"{GROUP}: {n} street trees planted, {out} plants taken out of the buildings", flush=True)


def write(path, text):
    """A new file in place of the old one (the level can be a copy made of hard links)."""
    with open(path + ".part", "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    os.replace(path + ".part", path)


def tables(root, portal):
    """The game's own tables and chairs in the passage, as on the photos."""
    f = os.path.join(root, "levels", LEVEL_NAME, "main", "MissionGroup", "props", GROUP, "items.level.json")
    rows = open(f, encoding="utf-8").read()
    rng = np.random.default_rng(4)
    for u, v in ((3.6, 1.7), (3.4, 4.4), (8.3, 3.0), (8.2, 6.2), (3.5, 7.2)):
        for kind, a in (("round_mtable", None), ("metal_chair", 0.0), ("metal_chair", math.pi), ("metal_chair", math.pi / 2)):
            a0 = rng.uniform(-0.3, 0.3)
            p = (u, v) if a is None else (u + 0.75 * math.cos(a + a0), v + 0.75 * math.sin(a + a0))
            o = bng.tsstatic(CLUTTER + kind + ".DAE", portal.F.W(*p, float(portal.z(*p)) + 0.01), collision=True)
            if a is not None:
                o["rotationMatrix"] = bng.rot_local_x_to(a + a0 + math.atan2(portal.F.T[1], portal.F.T[0]) + math.pi / 2)
            o["__parent"] = GROUP
            rows += json.dumps(o, separators=(",", ":")) + "\n"
    write(f, rows)


# ------------------------------------------------------------------ the step
def mcd_locarno_step(root, report=None):
    lv = f"levels/{LEVEL_NAME}"
    if not luoghi.places(GROUP):
        print(f"{GROUP}: not in this build, nothing done", flush=True)
        return 0
    if any(n.startswith(f"{lv}/art/shapes/{GROUP}/") for n in bng.LevelFiles(root).NameToInfo):
        print(f"{GROUP}: the level has it already, nothing done", flush=True)
        return 0
    pieces = [Restaurant(), Portal(), Shops()]
    for s in pieces:
        s.top = sotto.Top(root, lv, s.site())
    ck.run_step(GROUP, [lambda s=s: s for s in pieces], textures, root, report, mats=sk.materials)
    for s in pieces:
        sotto.clear(root, lv, s.F, s.m.decks, f"{GROUP}_{s.NAME}")
    tables(root, pieces[1])
    plant(root, pieces)
    return 0


if __name__ == "__main__":
    sys.exit(mcd_locarno_step(sys.argv[1]))
