"""Sasso Corbaro, the highest of the three castles of Bellinzona, by hand from free photos (2026-12-27): the square castle on its rock
with the limewashed front to the terrace, corbels and swallow-tailed merlons, the watch tower, the keep under its stone roof, the way
in through the west wing and the court with the chapel, the outside stairs and the tables of the osteria.

The survey (swissBUILDINGS3D) has the plan, the heights and the roofs of slabs over the keep, the two wings and the chapel: these
stay. Every wall of the castle proper is written again; the low walls of the terrace and the apron come back in the finer stone.
Photos: Mapillary (2018, a walk with a panorama camera, the court included) and Wikimedia Commons, docs/castelli_bellinzona_foto.md.

Heights (m): court 460.9, terrace 460.5, apron on the north side 458.7, wall walk 470.4.
"""
import math
import numpy as np
import shapely
from shapely.geometry import Polygon, box
from PIL import Image, ImageDraw
import bellinzona_kit as bk
import castelli_kit as ck
import case_kit as kit
from castelli_kit import DAMP, FRAME, GREY, LIME, METAL, WALL, WARM, WOOD, Side
from case_kit import Frame, PLASTER
from facciate import DEPTH, STONE, arch, around, rect
from locarno_castello import ogive
from lugano_riva import Extra, atlas, text

GROUP = "sasso_corbaro"
COURT, TERRACE, WALK = 460.9, 460.5, 470.4
PAVED = 460.68                                           # the setts of the terrace: just over the ground of the level
TERRAZZA = [(12009.9, 22060.4), (12002.6, 22063.75), (12008.8, 22078.6), (12009.9, 22078.5), (12011.2, 22083.0), (12016.1, 22081.4), (12020.7, 22087.6), (12021.5, 22088.9),
            (12022.9, 22089.2), (12015.6, 22066.8), (12013.6, 22066.4), (12012.1, 22061.5)]
AREA = Polygon([(11986, 22040), (11986, 22102), (12070, 22102), (12070, 22040)])
# the corners, as the survey has them
T, NW, NE = (12015.6, 22066.4), (12023.2, 22089.5), (12042.55, 22082.45)
K_SW, K_NW, K_NE, K_SE = (12038.7, 22072.3), (12043.4, 22084.9), (12055.9, 22080.2), (12051.0, 22067.5)      # the keep
E_N, SE, S_E, S_W = (12045.75, 22069.55), (12041.9, 22056.6), (12040.8, 22053.3), (12017.6, 22061.2)
V_SW, V_SE, V_NE, V_NW = (12012.3, 22061.3), (12017.3, 22059.5), (12018.6, 22064.0), (12013.9, 22066.3)      # the watch tower
CASTLE = Polygon([V_SW, V_NW, T, NW, NE, K_NW, K_NE, K_SE, E_N, SE, S_E, V_SE]).buffer(0.45)
IN_SW, IN_NW, IN_SE = (12025.1, 22067.8), (12030.6, 22083.8), (12039.1, 22063.25)       # the court under the eaves
CORTE = Polygon([IN_SW, IN_NW, (12041.9, 22080.0), (12038.9, 22072.4), IN_SE])


class Sasso(Extra):
    F = Frame((12020.0, 22075.0), (12021.0, 22075.0))
    PROP_ZLO, PROP_ZHI = 440.0, 500.0
    old = {}

    def prop_outline(self):
        """The automatic shop front with its sunshades that stood on the apron goes: the osteria is in the court."""
        P = np.array(AREA.buffer(12).exterior.coords)
        return Polygon(np.c_[self.F.uv(np.c_[P, np.zeros(len(P))])])

    def build(self, A, g):
        self.A, self.g = A, g
        self.basse()
        self.ovest()
        self.nord()
        self.sud()
        self.est()
        self.mastio()
        self.torre()
        self.corte()
        self.cappella()
        self.osteria()
        self.terrazza()

    def side(self, p, q, z0=456.0, z1=476.0):
        return Side(self, self.A, p, q, z0, z1)

    def at(self, x, y):
        return x - 12020.0, y - 22075.0

    # -------------------------------------------------------------- outside
    def basse(self):
        """What the survey has round the castle: the walls of the terrace, of the apron and on the rock below."""
        T = self.old.get(ck.OLD, np.zeros((0, 3, 3)))
        R = np.concatenate([np.zeros((0, 3, 3)), *(self.old[k] for k in ck.ROOFS if k in self.old)])
        high = R[:, :, 2].mean(1) > 462.5 if len(R) else np.zeros(0, bool)               # lower slopes are the tops of walls
        ck.slopes(self.m, R[high])
        T = np.concatenate([T, R[~high]])
        out = ~shapely.contains_xy(CASTLE, *T.mean(1)[:, :2].T) if len(T) else np.zeros(0, bool)
        ck.again(self.m, T[out], lambda P, N: np.where(np.abs(N[:, 2:]) > 0.7, 196.0, 218.0) * np.array([1.0, 0.985, 0.95]))

    def ovest(self):
        """The front to the terrace: the pointed door of the castle, framed windows, corbels, twelve merlons."""
        with self.side(T, NW) as f:
            door = ogive(6.0, TERRACE - 0.05, 1.5, 3.0)
            cross = ck.framed(f, 5.45, 465.25, 1.35, 1.6, cross=True)
            due = [ck.framed(f, u, 465.35, w, 1.45, cross="due") for u, w in ((10.1, 1.45), (15.0, 1.25), (19.6, 1.05))]
            holes = [(door, None), (cross, "f_pietra"), *[(h, "f_pietra") for h in due]]
            ck.wall(f, 456.5, 469.6, WARM, holes, LIME, bare=463.0)
            f.relief(around(door, 0.32), DEPTH - 0.02, DEPTH + 0.05, FRAME)
            f.relief(around(arch(5.45, 465.9, 1.75, 1.85), 0.28), DEPTH - 0.02, DEPTH + 0.012, (206, 200, 188), LIME)      # the relieving arch
            ck.corbels(f, 0.2, f.L, 468.65, 1.0, 0.42, GREY)
            ck.crenels(f, 0.0, f.L + 0.42, 469.6, 471.85, 473.3, 2.05, 1.32, (222, 217, 206), v=DEPTH + 0.42, thick=0.5)
            f.d.picture("mp_kit_atlas", 8.7, DEPTH, 461.75, 1.5, 0.95, "+v", self.A, "s_castello", off=0.05)
            f.d.box(METAL, 7.9, 9.5, DEPTH, DEPTH + 0.045, 461.7, 462.75, (40, 40, 42), skip=("-v",))
            f.d.tube(METAL, [f.d.F.W(0.45, DEPTH + 0.08, TERRACE), f.d.F.W(0.45, DEPTH + 0.08, 468.8)], 0.055, (92, 70, 56), k=6)
            for s in (-1, 1):                                # the leaves of the door stand open inside
                x = 6.0 + s * 0.7
                f.d.box("mp_kit_legno", x - 0.04, x + 0.04, -0.75, 0.05, TERRACE + 0.05, TERRACE + 2.35, (150, 96, 66))
            ck.putlogs(f, 463.6, 468.0, np.random.default_rng(3), holes=holes)

    def nord(self):
        """To the apron: damp bare stone without a window, the first merlons at the keep a step higher."""
        with self.side(NW, NE) as f:
            ck.wall(f, 455.5, 469.6, DAMP)
            s = f.L - 4.5
            ck.corbels(f, 0.0, s, 468.55, 1.05, 0.42, GREY)
            ck.corbels(f, s, f.L, 469.65, 1.05, 0.42, GREY)
            f.m.box(WALL, s, f.L, 0.0, DEPTH, 469.6, 470.7, DAMP, ck.WALL_TILE, skip=("-v", "-z"))
            ck.crenels(f, -0.42, s, 469.6, 471.85, 473.2, 2.05, 1.32, DAMP, v=DEPTH + 0.42, thick=0.5)
            ck.crenels(f, s, f.L, 470.7, 471.95, 473.3, 2.2, 1.4, DAMP, v=DEPTH + 0.42, thick=0.5)
            ck.putlogs(f, 461.0, 468.0, np.random.default_rng(5))

    def sud(self):
        """Over the rock: pale, high, a few slits; square to the watch tower."""
        with self.side(S_E, S_W) as f:
            up = [ck.framed(f, f.L * s, 465.4, 0.75, 1.1) for s in (0.2, 0.47, 0.7)]
            ck.wall(f, 451.5, 470.6, (234, 231, 224), [(h, "f_pietra") for h in up], LIME, bare=461.0, seed=2)
            for s in (0.33, 0.6, 0.86):
                ck.loop(f, f.L * s, 462.0)
            ck.crenels(f, 0.0, f.L, 470.6, 471.6, 472.95, 1.95, 1.2, (226, 221, 210), thick=0.5)
            ck.putlogs(f, 456.5, 469.0, np.random.default_rng(7), holes=[(h, 0) for h in up])
        with self.side(SE, S_E) as f:                        # the short side of the corner
            ck.wall(f, 453.0, 471.9, DAMP)
            ck.crenels(f, 0.0, f.L, 471.8, 471.95, 472.95, f.L, 1.2, DAMP, thick=0.5)
        ck.floor(self.m, self.F, [(12017.9, 22061.7), (12040.9, 22053.9), (12041.7, 22056.4), (12037.0, 22057.7), (12036.9, 22056.8), (12018.4, 22063.0)], WALK)

    def est(self):
        """The wing between the corner and the keep: its upper half on corbels, one slope of slabs that drains to the outside."""
        with self.side(E_N, SE) as f:
            ck.wall(f, 453.5, 467.6, DAMP)
            ck.corbels(f, 2.4, f.L, 466.55, 1.05, 0.42, DAMP, pitch=0.78)
            f.m.box(WALL, 2.4, f.L, 0.0, DEPTH + 0.42, 467.6, 472.0, (190, 187, 180), ck.WALL_TILE, skip=("-v", "-z"))
            f.m.box(WALL, 0.0, 2.4, 0.0, DEPTH, 467.6, 472.0, (190, 187, 180), ck.WALL_TILE, skip=("-v", "-z"))
            for u in (4.2, 7.1, 9.9):
                ck.loop(f, u, 469.6, 0.3, 0.45, v=DEPTH + 0.42)
            f.d.tube(METAL, [f.d.F.W(2.2, DEPTH + 0.1, 459.2), f.d.F.W(2.2, DEPTH + 0.1, 471.9)], 0.06, (110, 74, 54), k=6)
        W = lambda p, z: (*p, z)
        ck.roof(self, [W((12046.35, 22069.9), 472.0), W((12042.35, 22056.3), 472.0), W((12036.6, 22057.9), 473.45), W((12041.1, 22071.6), 473.45)])
        with self.side((12037.0, 22058.0), (12041.5, 22071.4)) as f:          # its wall to the court, over chapel and wing
            up = [ck.framed(f, u, 469.6, 0.6, 0.8) for u in (8.6, 11.6)]
            ck.wall(f, 459.5, 473.35, GREY, [(h, "f_pietra") for h in up])

    def mastio(self):
        """The keep: bare walls 15 m high, a row of small framed windows close under the eaves."""
        E = 475.28
        with self.side(K_NW, K_NE) as f:                     # u from the north-west corner; the measures run from the other end
            up = [ck.framed(f, f.L - s, 473.05, 0.8, 0.85, "f_luce") for s in (2.0, 5.5, 10.0)]
            big = ck.framed(f, f.L - 7.65, 468.5, 1.55, 1.6, "f_luce", cross=True)
            holes = [*[(h, "f_luce") for h in up], (big, "f_luce")]
            ck.wall(f, 455.5, E, DAMP, holes)
            ck.putlogs(f, 460.5, 472.0, np.random.default_rng(9), holes=holes)
        with self.side(K_NE, K_SE) as f:
            up = [ck.framed(f, u, 473.05, 0.75, 0.85, "f_luce") for u in (2.4, 6.4, 10.2)]
            ck.wall(f, 455.5, E, GREY, [(h, "f_luce") for h in up])
            ck.putlogs(f, 460.5, 472.0, np.random.default_rng(11), holes=[(h, 0) for h in up])
            f.d.tube(METAL, [f.d.F.W(0.3, DEPTH + 0.1, 458.8), f.d.F.W(0.3, DEPTH + 0.1, E - 0.1)], 0.055, (110, 74, 54), k=6)
        with self.side(K_SE, K_SW) as f:
            up = ck.framed(f, 2.2, 473.3, 0.6, 0.7, "f_luce")
            ck.wall(f, 455.5, E, GREY, [(up, "f_luce")])
            ck.loop(f, 2.3, 466.0)
        with self.side(K_SW, K_NW) as f:                     # to the court
            door = rect(1.75, COURT + 1.6, 1.05, 2.05)
            w = [ck.framed(f, 4.5, 463.3, 0.6, 0.8), ck.framed(f, 3.6, 466.6, 0.85, 1.1), ck.framed(f, 8.2, 472.9, 0.7, 0.85, "f_luce"), ck.framed(f, 3.6, 472.9, 0.7, 0.85, "f_luce")]
            ck.wall(f, 459.0, E, (206, 202, 192), [(door, "portone"), *[(h, "f_luce" if h.bounds[1] > 472 else "f_pietra") for h in w]])
            f.relief(around(door, 0.2), DEPTH - 0.02, DEPTH + 0.05, FRAME)

    def torre(self):
        """The watch tower: a shaft with slits, a crown on corbels, four tall merlons to a side."""
        P = [V_SW, V_NW, V_NE, V_SE]
        c = np.mean(P, 0)
        base, zg, top = 474.6, 476.3, 477.95
        for i in range(4):
            a, b = P[i], P[(i + 1) % 4]
            with self.side(a, b) as f:
                pale = (238, 235, 227) if i in (0, 3) else GREY
                ck.wall(f, 451.5 if i in (0, 3) else 458.5, base, pale, (), LIME, bare=458.0 if i in (0, 3) else 461.0, seed=20 + i)
                o = 0.5
                ck.corbels(f, 0.0, f.L, base - 1.15, 1.15, o, GREY, pitch=0.8)
                ck.crenels(f, -o, f.L + o, base, zg, top, (f.L + 2 * o) / 4, 0.95, (204, 199, 189), v=DEPTH + o, thick=0.42, notch=0.55)
                for u, z in ((f.L * 0.3, 465.9), (f.L * 0.62, 469.6), (f.L * 0.45, 472.3)):
                    ck.loop(f, u, z, 0.16, 0.6)
                ck.putlogs(f, 459.5, 472.5, np.random.default_rng(13 + i))
        ck.floor(self.m, self.F, [tuple(c + (np.array(p) - c) * 1.14) for p in P], base + 0.1)

    # -------------------------------------------------------------- the court
    def corte(self):
        W, lo, hi = (240, 236, 226), 461.95, 465.15
        ck.floor(self.m, self.F, [(12023.5, 22088.7), (12042.5, 22081.9), (12041.7, 22079.8), (12025.2, 22085.8), (12017.6, 22063.4), (12016.4, 22065.9)], WALK)
        with self.side(IN_NW, IN_SW, 459.5, 467.75) as f:    # the west wing; seen from the court its south end is on the left
            u = lambda s: f.L - s
            arco = arch(u(2.45), COURT - 0.3, 2.9, 3.3, 13)
            door = arch(u(9.3), COURT - 0.05, 1.05, 2.3)
            low = [ck.framed(f, u(s), lo, 0.85, 1.35) for s in (5.3, 7.1, 11.8, 14.9)]
            up = [ck.framed(f, u(s), hi, 0.8, 1.2) for s in (1.9, 4.4, 9.4, 15.0)]
            acute = [ogive(u(s), 464.95, 0.95, 1.75) for s in (6.8, 12.3)]
            ck.wall(f, 459.0, 467.75, W, [(arco, None), (door, "portone"), *[(h, "f_pietra") for h in (*low, *up)], *[(h, "f_alta") for h in acute]], LIME)
            f.relief(around(door, 0.16), DEPTH - 0.02, DEPTH + 0.03, FRAME)
            for h in acute:
                f.relief(around(h, 0.17, True), DEPTH - 0.02, DEPTH + 0.05, FRAME)
            f.d.picture("mp_kit_atlas", u(4.35), DEPTH, 462.2, 0.62, 0.8, "+v", self.A, "s_osteria", off=0.04)
            self.gronda(f, 0.35)
        for x in range(12024, 12044):                        # the setts of the court, laid on the ground of the level
            for y in range(22062, 22086):
                for c in shapely.get_parts(shapely.box(x, y, x + 1, y + 1).intersection(CORTE.buffer(0.5, join_style=2))):
                    if c.geom_type != "Polygon" or c.area < 1e-3:
                        continue
                    q = [(a, b, float(self.g(a, b)) + 0.035) for a, b, *_ in shapely.geometry.polygon.orient(c).exterior.coords[:-1]]
                    for b, d in zip(q[1:-1], q[2:]):
                        self.m.tri(WALL, [q[0], b, d], (0, 0, 1), [(e[0] / 3.4, e[1] / 3.4) for e in (q[0], b, d)], (182, 178, 168))
        self.androne()
        with self.side(IN_SW, IN_SE, 459.5, 467.75) as f:    # the south wing; the chapel is on the left
            u = lambda s: f.L - s
            glass, small = rect(u(8.7), COURT - 0.05, 1.15, 2.35), rect(u(1.7), COURT - 0.05, 0.85, 2.05)
            low = [ck.framed(f, u(s), lo, 0.8, 1.3) for s in (5.1, 11.6)]
            up = [ck.framed(f, u(s), hi, 0.75, 1.15) for s in (1.6, 4.7, 8.3, 11.6)]
            ck.wall(f, 459.0, 467.75, W, [(glass, "vetrata"), (small, "portone"), *[(h, "f_pietra") for h in (*low, *up)]], LIME)
            for h in (glass, small):
                f.relief(around(h, 0.17), DEPTH - 0.02, DEPTH + 0.04, FRAME)
            for s, w, cell in ((10.35, 0.85, "s_mostra"), (12.9, 0.55, "s_stele")):
                f.d.box(METAL, u(s) - w / 2, u(s) + w / 2, DEPTH + 0.5, DEPTH + 0.56, COURT, COURT + 2.05, (44, 44, 46))
                f.d.picture("mp_kit_atlas", u(s), DEPTH + 0.56, COURT + 0.02, w - 0.04, 2.0, "+v", self.A, cell, off=0.012)
            f.d.tube(METAL, [f.d.F.W(u(6.6), DEPTH + 0.1, COURT), f.d.F.W(u(6.6), DEPTH + 0.1, 467.4)], 0.05, (94, 66, 52), k=6)
            self.gronda(f, 0.35)
        with self.side((12041.75, 22079.85), (12029.9, 22084.1)) as f:       # the bare north wall
            ck.wall(f, 459.0, WALK, (206, 202, 192))
            for z in (471.0, 471.45):
                f.d.tube(METAL, [f.d.F.W(0, 0.1, z), f.d.F.W(f.L, 0.1, z)], 0.02, (60, 60, 62), k=4)
            for x in np.arange(0.1, f.L, 1.9):
                f.d.tube(METAL, [f.d.F.W(x, 0.1, WALK), f.d.F.W(x, 0.1, 471.45)], 0.025, (60, 60, 62), k=4)
        for x, y, z in ((12025.6, 22071.4, 470.9), (12027.3, 22076.4, 470.9), (12034.2, 22061.4, 470.6), (12026.6, 22064.6, 470.6)):
            ck.chimney(self.d, *self.at(x, y), 468.0, z)
        # the outside stairs along the chapel up to the door of the keep
        with self.side(K_SW, K_NW) as f:
            for i in range(8):
                f.m.box(STONE, 0.9, 2.6, DEPTH + 1.05 + 0.31 * i, DEPTH + 1.05 + 0.31 * (i + 1) + 0.03, COURT - 0.5, COURT + 1.6 - 0.2 * (i + 0.5), (150, 148, 142), 2.0)
            f.m.box(STONE, 0.9, 2.6, DEPTH, DEPTH + 1.08, COURT - 0.5, COURT + 1.6, (156, 154, 148), 2.0, skip=("-v",))
            f.m.box(WALL, 2.6, 2.9, DEPTH, DEPTH + 1.1, COURT - 0.5, COURT + 2.4, (206, 202, 192), 4.0, skip=("-v",))
            for i in range(4):
                f.m.box(WALL, 2.6, 2.9, DEPTH + 1.1 + 0.62 * i, DEPTH + 1.1 + 0.62 * (i + 1), COURT - 0.5, COURT + 2.1 - 0.4 * i, (206, 202, 192), 4.0)

    def gronda(self, f, out):
        """The rafters under the eaves and the gutter."""
        for x in np.arange(0.3, f.L, 0.75):
            f.d.box(METAL, x - 0.05, x + 0.05, DEPTH, DEPTH + out + 0.12, 467.38, 467.52, WOOD, skip=("-v",))
        f.d.tube(METAL, [f.d.F.W(0, DEPTH + out + 0.14, 467.52), f.d.F.W(f.L, DEPTH + out + 0.14, 467.52)], 0.07, (104, 72, 56), k=6)

    def androne(self):
        """The passage from the terrace door to the court under a ceiling of beams, with its side doors."""
        t = np.subtract(NW, T) / np.hypot(*np.subtract(NW, T))
        n = np.array([t[1], -t[0]])                          # into the castle
        w0 = np.asarray(T) + t * 6.0                         # the door; the court arch lies 2.45 m from the south end of its wall
        s = np.asarray(IN_SW)
        L = float((s - w0) @ n)
        P = lambda along, deep: tuple(w0 + t * along + n * deep)
        lo, hi, W = -4.1, 1.1, (230, 226, 216)
        off = float((s - w0) @ t)                            # the arch from `off + 1.0` to `off + 3.9` along t
        lo, hi = off + 0.75, max(off + 4.15, 1.05)
        with self.side(P(lo, L - 0.3), P(lo, 0.4), 459.5, 464.6) as f:
            f.z1 = 464.6
            cell = arch(f.L * 0.5, COURT - 0.1, 1.9, 2.5)
            ck.wall(f, 459.5, 464.7, W, [(cell, "portone")], LIME)
        with self.side(P(hi, 0.4), P(hi, L - 0.3), 459.5, 464.6) as f:
            cell = rect(f.L * 0.35, COURT - 0.1, 1.0, 2.1)
            ck.wall(f, 459.5, 464.7, W, [(cell, "portone")], LIME)
            f.relief(around(cell, 0.18), DEPTH - 0.02, DEPTH + 0.04, FRAME)
        with self.side(P(hi, 0.68), P(lo, 0.68), 459.5, 464.6) as f:          # the front's inner side round the door
            hole = rect(f.L * (hi / (hi - lo)), TERRACE - 0.1, 1.95, 3.1)
            ck.wall(f, 459.5, 464.7, W, [(hole, None)], LIME)
        u = lambda a, d: self.at(*P(a, d))
        self.m.poly_flat("mp_kit_legno", [u(lo, 0.0), u(hi, 0.0), u(hi, L), u(lo, L)], 464.35, False, (196, 138, 92), 1.0)
        for d in np.arange(0.7, L - 0.3, 0.85):
            a, b = P(lo, d), P(hi, d)
            m = kit.Mesh(Frame(a, b))
            m.box("mp_kit_legno", 0.0, hi - lo, -0.1, 0.1, 464.13, 464.36, (178, 122, 80))
            bk.merge(self.d, m)
        for d0, d1, z0, z1 in ((-0.35, 1.6, PAVED, 460.98), (1.6, L, 460.98, 460.98)):      # up to the court
            q = [(*P(lo, d0), z0), (*P(hi, d0), z0), (*P(hi, d1), z1), (*P(lo, d1), z1)]
            self.m.quad(WALL, q, (0, 0, 1), [(x / 3.4, y / 3.4) for x, y, _ in q], (176, 172, 162))

    def cappella(self):
        """The chapel of Santa Maria: white, a painted lunette over the door, heavy eaves, a bell gable at the back."""
        A_, B_, C_, D_ = (12035.35, 22067.1), (12037.75, 22073.35), (12041.0, 22071.25), (12039.3, 22065.7)
        WHITE = kit.tint((238, 236, 228), kit.PLASTER_MEAN)
        with self.side(A_, B_) as f:
            door, win = rect(f.L * 0.5, COURT - 0.05, 0.95, 2.0), rect(f.L * 0.18, 462.0, 0.5, 0.6)
            top = Polygon([(0, 459.5), (f.L, 459.5), (f.L, 465.05), (0, 462.95)])
            bk.outline_wall(f, top, [(door, "ferro_porta"), (win, "f_pietra")], WHITE, PLASTER)
            f.relief(around(door, 0.17), DEPTH - 0.02, DEPTH + 0.05, FRAME)
            f.d.picture("mp_kit_cut", f.L * 0.5, DEPTH, COURT + 2.15, 1.7, 0.95, "+v", self.A, "lunetta", off=0.015)
            f.d.picture("mp_kit_atlas", f.L * 0.8, DEPTH, 462.4, 0.42, 0.28, "+v", self.A, "s_targa", off=0.03)
            for x in np.arange(0.4, f.L, 1.15):
                z = 462.95 + 2.1 * x / f.L
                f.d.box("mp_kit_legno", x - 0.07, x + 0.07, DEPTH, DEPTH + 0.5, z - 0.26, z - 0.08, (96, 68, 48), skip=("-v",))
        with self.side(D_, A_) as f:
            f.wall(459.5, 462.95, (238, 236, 228), PLASTER, [(rect(f.L * 0.5, 461.4, 0.6, 0.8), "f_pietra")])
        with self.side(B_, C_) as f:
            bk.outline_wall(f, Polygon([(0, 459.5), (f.L, 459.5), (f.L, 465.6), (0, 465.1)]), [], WHITE, PLASTER)
        x, y = self.at(12038.3, 22072.55)                    # the bell gable
        for s in (-1, 1):
            self.d.box(LIME, x + s * 0.42 - 0.12, x + s * 0.42 + 0.12, y - 0.16, y + 0.16, 465.0, 466.35, GREY, 3.2)
        self.d.box(LIME, x - 0.6, x + 0.6, y - 0.18, y + 0.18, 466.35, 466.6, GREY, 3.2)
        self.d.box(STONE, x - 0.68, x + 0.68, y - 0.28, y + 0.28, 466.6, 466.68, (120, 118, 114), 2.0)
        bk.lathe(self.d, METAL, x, y, [(0.2, 465.75), (0.17, 465.85), (0.11, 466.1), (0.03, 466.2)], (104, 88, 58), 8)

    def osteria(self):
        """The tables of the osteria: black steel pergola with a sail and the vine on it, chairs, white sofas by the chapel."""
        F = Frame((12030.9, 22074.4), (12033.6, 22082.4))    # u along the west wing, v towards it
        d, rng = kit.Mesh(F), np.random.default_rng(31)
        z, B = COURT, (34, 34, 36)
        for u in (0.0, 7.4):
            for v in (-0.6, -4.3):
                d.box(METAL, u - 0.06, u + 0.06, v - 0.06, v + 0.06, z - 0.1, z + 2.75, B)
        for v in (-0.6, -4.3):
            d.box(METAL, -0.5, 7.9, v - 0.06, v + 0.06, z + 2.75, z + 2.9, B)
        for u in np.linspace(0.0, 7.4, 6):
            d.box(METAL, u - 0.03, u + 0.03, -4.6, -0.3, z + 2.9, z + 2.98, B)
        for i in range(5):                                   # the sail sags between the bars
            a, b = 7.4 * i / 5, 7.4 * (i + 1) / 5
            m = (a + b) / 2
            for p, q, zp, zq in ((a, m, 0.0, -0.22), (m, b, -0.22, 0.0)):
                d.face("mp_kit_tenda", (p, -4.2, z + 2.86 + zp), (q, -4.2, z + 2.86 + zq), (q, -0.7, z + 2.86 + zq), (p, -0.7, z + 2.86 + zp), (0, 0, 1), (226, 220, 206))
        for k in range(26):
            u, v = rng.uniform(-0.3, 7.7), rng.choice([-0.55, -4.35]) + rng.uniform(-0.25, 0.25)
            d.blob("mp_kit_leaf", F.W(u, v, z + 3.0 + rng.uniform(-0.12, 0.12)), (0.45, 0.32, 0.16), (92, 124, 58), rng, k=5)
        for u in (0.05, 7.35):
            d.blob("mp_kit_leaf", F.W(u, -4.3, z + 0.5), (0.4, 0.4, 0.55), (84, 116, 56), rng, k=5)
            d.tube("mp_kit_bark", [F.W(u, -4.25, z), F.W(u + 0.1, -4.2, z + 1.5), F.W(u, -4.3, z + 2.9)], 0.035, (92, 76, 60), k=5)
        for u, v in ((1.2, -1.5), (3.7, -1.5), (6.1, -1.5), (1.2, -3.3), (3.7, -3.3), (6.1, -3.3)):
            ck.table(d, u, v, z)
        for u, v in ((-2.0, -1.6), (-2.3, -3.8)):
            ck.table(d, u, v, z, chairs=((0.8, 0.0), (-0.8, 0.0)), col=(214, 210, 200))
        for u, v, w, s in ((-6.0, -6.6, 1.9, 1), (-6.0, -8.7, 1.9, -1)):      # sofas
            d.box(PLASTER, u - w / 2, u + w / 2, v - 0.4, v + 0.4, z, z + 0.42, kit.tint((232, 230, 224), kit.PLASTER_MEAN))
            back = sorted((v - s * 0.4, v - s * 0.22))
            d.box(PLASTER, u - w / 2, u + w / 2, *back, z + 0.42, z + 0.78, kit.tint((232, 230, 224), kit.PLASTER_MEAN))
        d.box(PLASTER, -6.6, -5.4, -7.95, -7.35, z, z + 0.36, kit.tint((236, 234, 228), kit.PLASTER_MEAN))
        bk.merge(self.d, d)

    # -------------------------------------------------------------- the terrace
    def terrazza(self):
        """The parapet of the terrace with its broad merlons, floodlights, the stairwell; the little gate from the apron."""
        P = [V_SW, (12009.75, 22060.2), (12002.35, 22063.6), (12008.6, 22078.75), (12009.7, 22078.65), (12011.1, 22083.15), (12016.05, 22081.55)]
        for i, (a, b) in enumerate(zip(P[:-1], P[1:])):
            with self.side(a, b) as f:
                if f.L > 2.2:
                    ck.crenels(f, 0.0, f.L, 461.2, 461.65, 462.95, 1.95, 1.3, (186, 182, 172), thick=0.55, loops=3 if i in (2, 4) else 0, notch=0.42)
        for a, b in (((12016.05, 22081.55), (12020.6, 22087.75)),):
            with self.side(a, b) as f:
                ck.crenels(f, 0.0, f.L, 461.2, 461.9, 463.1, 1.95, 1.3, (186, 182, 172), thick=0.5, notch=0.42)
        ck.floor(self.m, self.F, TERRAZZA, PAVED, (182, 178, 168))
        F = Frame((12025.3, 22089.75), (12022.3, 22089.75))  # steps from the little gate up to it
        m = kit.Mesh(F)
        for i in range(9):
            m.box(STONE, 0.3 * i, 3.6, -1.25, 0.0, 457.5, 458.8 + 0.209 * (i + 1), (158, 155, 148) if i % 2 else (150, 147, 140), 2.0)
        bk.merge(self.m, m)
        x, y = self.at(12012.4, 22077.4)                     # the stairwell with its low wall
        for q in ((-1.0, 1.0, -2.2, -1.95), (-1.0, 1.0, 1.95, 2.2), (-1.0, -0.75, -1.95, 1.95)):
            self.m.box(WALL, x + q[0], x + q[1], y + q[2], y + q[3], TERRACE - 0.3, TERRACE + 0.75, (190, 186, 176), 4.0)
        for x, y, s in ((12004.2, 22066.0, 1), (12011.0, 22081.7, -1), (12060.8, 22086.4, -1)):
            ck.flood(self.d, *self.at(x, y), self.g(x, y), turn=s)
        with self.side((12026.1, 22087.7), (12025.4, 22091.4), 457.5, 462.6) as f:        # the little gate up from the apron
            gate = arch(f.L * 0.5, 458.9, 1.5, 2.5)
            ck.wall(f, 457.5, 462.3, DAMP, [(gate, None)])
            f.relief(around(gate, 0.22), DEPTH - 0.02, DEPTH + 0.04, FRAME)
        with self.side((12025.15, 22091.4), (12025.85, 22087.7), 457.5, 462.6) as f:
            ck.wall(f, 457.5, 462.3, DAMP, [(arch(f.L * 0.5, 458.9, 1.5, 2.5), None)])


BUILDINGS = [Sasso]


# ------------------------------------------------------------------ pictures
def board(title, lines, w=300, h=190, bg=(38, 40, 44)):
    im = Image.new("RGBA", (w, h), bg + (255,))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, w, 6], fill=(52, 96, 150, 255))
    d.text((16, 20), title, font=kit.font(kit.INTER_B, 23), fill=(236, 236, 232, 255))
    for i, t in enumerate(lines):
        d.text((16, 62 + 26 * i), t, font=kit.font(kit.INTER_B, 16), fill=(190, 192, 194, 255))
    return im


def banner(w, h, top, title, sub):
    """An upright banner of the exhibition: a drawn castle on red."""
    im = Image.new("RGBA", (w, h), top + (255,))
    d = ImageDraw.Draw(im)
    d.rectangle([0, h * 0.42, w, h], fill=(96, 128, 150, 255))
    d.polygon([(0, h * 0.8), (w * 0.4, h * 0.6), (w, h * 0.75), (w, h), (0, h)], fill=(74, 96, 66, 255))
    d.rectangle([w * 0.3, h * 0.5, w * 0.7, h * 0.72], fill=(168, 162, 150, 255))
    for i in range(4):
        d.rectangle([w * (0.3 + 0.115 * i), h * 0.475, w * (0.36 + 0.115 * i), h * 0.5], fill=(168, 162, 150, 255))
    for i, t in enumerate(title):
        d.text((10, 14 + 30 * i), t, font=kit.font(kit.INTER_B, 23), fill=(255, 255, 255, 255))
    d.text((10, h * 0.36), sub, font=kit.font(kit.INTER_B, 13), fill=(255, 240, 230, 255))
    return im


def lunette(w=300, h=170):
    """The painted lunette over the chapel door, worn: a shell between two bands and a line of letters."""
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    ink = (176, 170, 146, 255)
    d.pieslice([30, 8, w - 30, 2 * h - 70], 180, 360, fill=(222, 218, 196, 255), outline=ink, width=5)
    for k in range(1, 9):
        a = math.pi * k / 9
        d.line([(w / 2, h - 36), (w / 2 - 96 * math.cos(a), h - 36 - 96 * math.sin(a))], fill=ink, width=2)
    d.rectangle([14, h - 34, w - 14, h - 8], fill=(226, 222, 204, 255), outline=ink, width=3)
    d.text((40, h - 30), "AVE · MARIA · GRATIA", font=kit.font(kit.SERIF, 17), fill=(150, 144, 124, 255))
    return im


def cells(A, rng):
    ck.base_cells(A, rng)
    A.put("vetrata", kit.curtain_cell(120, 240, rng, frame=(52, 50, 48), mull=2, base=(56, 62, 66), sky=50))
    A.put("ferro_porta", ck.bars_door(100, 210, rng))
    A.put("s_castello", board("Castello di Sasso Corbaro", ["Castle · Schloss · Château", "", "Museo   10 - 18", "Osteria"], 300, 190))
    A.put("s_osteria", board("Osteria", ["Sasso Corvaro", "", "polenta, brasato", "e merlot", "", "chiuso il lunedì"], 190, 245))
    A.put("s_mostra", banner(170, 400, (196, 52, 40), ["Tre castelli", "in un giorno"], "Bellinzona"))
    A.put("s_stele", banner(110, 400, (40, 44, 52), ["Sala", "Emma"], "secolo XV"))
    A.put("s_targa", board("Cappella", [], 120, 80, (196, 190, 178)))
    A.put("lunetta", lunette())


def textures():
    rng = np.random.default_rng(1479)
    return ck.files(rng), atlas(rng, cells)


def sasso_step(root, report=None):
    if not bk.has(root, GROUP):
        Sasso.old = ck.take_stone(root, AREA)
    n = bk.has(root, GROUP)
    out = bk.step(GROUP, BUILDINGS, textures, root, report, origin_z=460.0, mats=ck.materials)
    if not n:
        bk.clear_plants(root, [Polygon(TERRAZZA), CORTE, CASTLE])
    return out
