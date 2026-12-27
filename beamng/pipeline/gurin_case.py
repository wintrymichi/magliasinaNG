"""The houses of Bosco Gurin (step "gurin"): the Walser houses of beams on a white or bare foot of stone, the barns of the Ferder in their
two rows, the plastered houses, every one on its measured outline and under its measured roof (dati/gurin_case.json, taken from the
finished zone with airolo_misure.py).
"""
import gottardo_kit as gk
import numpy as np
from airolo_kit import box, rect
from gurin_kit import GURIN
from mogno_case import ASSI, Baita
from mogno_chiesa import beam
from mogno_kit import CALCE, MURO, TRONCHI
from shapely.geometry import Point, Polygon
from stazioni_kit import METAL, PLASTER, arch

N, S, E, W, SW = (0, 1), (0, -1), (1, 0), (-1, 0), (-1, -1)
DARK, BROWN, GREY, PALE, FRESH = (118, 104, 96), (158, 138, 124), (168, 164, 160), (226, 206, 184), (255, 232, 200)      # how the sun has burnt the beams
WHITE, CREAM, STUCCO, ROSE, YELLOW = (236, 234, 226), (228, 216, 190), (206, 200, 188), (226, 196, 184), (236, 218, 168)
ORANGE, BOARD, OLDBOARD = (255, 216, 168), (206, 176, 150), (142, 124, 112)                  # the boards of the gables: new, brown, burnt
BLUE, GREEN, RED = (120, 150, 168), (84, 104, 82), (122, 58, 44)

# number: (kind, its front looks to, the rest). As in mogno_case.py, and: gable (the colour of the boards over the eaves), barn (a stable
# with its hay loft), lived (a barn made into a holiday house), rows (a facade in even rows of windows), sign (picture, width, height)
TABLE = {
    # the Ferder, the rows of barns north-east of the village: from the photos of docs/gurin_foto.md
    0: ("log", W, dict(tone=FRESH, foot=MURO, base=1.9, barn=True, lived=True)), 1: ("log", W, dict(tone=DARK, foot=CALCE, base=1.2, barn=True)),
    2: ("log", E, dict(tone=DARK, base=0.9, barn=True)), 3: ("muro", W, dict(barn=True, small=True)), 4: ("log", W, dict(tone=DARK, foot=MURO, base=1.6, barn=True)),
    6: ("muro", W, dict(barn=True, small=True)), 7: ("muro", W, dict(barn=True, small=True)), 8: ("muro", W, dict(barn=True, small=True)),
    9: ("log", W, dict(tone=DARK, foot=MURO, base=1.1, barn=True)), 11: ("log", S, dict(tone=GREY, foot=MURO, base=0.8, barn=True)),
    12: ("log", S, dict(tone=FRESH, foot=MURO, base=1.9, lived=True, barn=True)), 13: ("log", S, dict(tone=DARK, foot=MURO, base=1.2, barn=True)),
    14: ("muro", S, dict(barn=True, gable=OLDBOARD)), 15: ("log", S, dict(tone=BROWN, foot=MURO, base=1.6, barn=True)),
    16: ("log", S, dict(tone=DARK, foot=MURO, base=1.7, barn=True)), 17: ("muro", N, dict(barn=True, gable=OLDBOARD)),
    18: ("muro", S, dict(barn=True, gable=BOARD)), 19: ("log", N, dict(tone=DARK, foot=MURO, base=1.3, barn=True)),
    20: ("log", S, dict(tone=BROWN, foot=CALCE, base=1.4, barn=True)), 21: ("log", S, dict(tone=DARK, foot=MURO, base=1.5, barn=True)),
    22: ("log", S, dict(tone=DARK, foot=MURO, base=1.3, barn=True)), 23: ("muro", S, dict(barn=True, gable=BOARD)), 24: ("muro", S, dict(flat=True, garage=True)),
    25: ("muro", S, dict(barn=True, gable=OLDBOARD)), 26: ("muro", S, dict(gable=ORANGE, garage=(150, 178, 200))), 27: ("muro", S, dict(gable=ORANGE, glazed=True)),
    28: ("log", N, dict(tone=DARK, foot=MURO, base=1.7, barn=True, lived=True)), 29: ("log", N, dict(tone=DARK, foot=MURO, base=1.6, barn=True)),
    30: ("log", N, dict(tone=DARK, foot=MURO, base=1.3, barn=True)), 31: ("muro", N, dict(gable=ORANGE)), 32: ("muro", N, dict(gable=ORANGE)),
    33: ("muro", N, dict(gable=ORANGE, glazed=True)), 34: ("plaster", N, dict(col=STUCCO, gable=OLDBOARD, base=0.0)), 35: ("log", N, dict(tone=BROWN, foot=MURO, base=1.8, barn=True, lived=True)),
    36: ("muro", N, dict(barn=True, gable=OLDBOARD)), 37: ("log", N, dict(tone=BROWN, foot=MURO, base=1.4, barn=True, lived=True)), 38: ("plaster", N, dict(col=WHITE, small=True, base=0.0)),
    39: ("log", N, dict(tone=FRESH, foot=MURO, base=1.6, lived=True, barn=True)), 40: ("log", N, dict(tone=DARK, foot=MURO, base=1.6, barn=True, lived=True)),
    41: ("muro", S, dict(gable=ORANGE)), 42: ("muro", S, dict(flat=True, small=True)), 43: ("log", S, dict(tone=FRESH, foot=MURO, base=0.4, glazed=True)),
    200: ("log", N, dict(tone=DARK, foot=MURO, base=0.9, barn=True)),
    # the edge of the village to the north-east
    46: ("muro", S, dict(rows=True)), 49: ("plaster", S, dict(col=ROSE, shut=RED)), 50: ("plaster", W, dict(col=YELLOW, shut=GREEN, rows=True)), 51: ("plaster", W, dict(col=YELLOW, shut=GREEN, rows=True)),
    52: ("plaster", S, dict(col=WHITE, shut=(70, 52, 42), rows=True)), 53: ("log", S, dict(tone=BROWN, foot=CALCE, base=1.0, shut=BLUE, balc=0.8)),
    63: ("plaster", S, dict(col=WHITE, shut=RED, rows=True, balc=0.8, gable=BOARD)), 64: ("plaster", E, dict(col=STUCCO, flat=True, garage=True)), 65: ("plaster", E, dict(col=STUCCO, flat=True, garage=True)),
    66: ("plaster", E, dict(col=STUCCO, flat=True, garage=True)), 68: ("plaster", S, dict(col=STUCCO, flat=True, garage=True)),
    69: ("log", S, dict(tone=BROWN, foot=CALCE, base=1.0, shut=BLUE)), 70: ("log", S, dict(tone=BROWN, foot=CALCE, base=2.6, shut=BLUE, balc=0.8)),
    # the houses with a name, and those on the photos of the lane and the square
    73: ("log", S, dict(tone=DARK, foot=MURO, base=1.7, sign=("museo", 1.7, 0.28))), 81: ("plaster", S, dict(col=WHITE, rows=True)), 102: ("log", S, dict(tone=DARK, foot=CALCE, base=1.0, home=True)),
    113: ("plaster", SW, dict(col=WHITE, balc=0.5, sign=("forno", 2.9, 0.48))), 114: ("plaster", SW, dict(col=CREAM)), 127: ("plaster", S, dict(col=WHITE, balc=0.8, base=1.1)),
    128: ("calce", S, dict(gable=BOARD, shut=None)), 129: ("calce", S, dict(shut=RED)), 130: ("calce", S, {}), 133: ("plaster", S, dict(col=STUCCO, shut=(176, 112, 62), base=0.0)),
    149: ("plaster", S, dict(col=CREAM, sign=("spaccio", 2.6, 0.44))), 152: ("plaster", E, dict(col=WHITE)), 153: ("plaster", E, dict(col=WHITE, balc=0.55, gable=BOARD)),
    154: ("muro", S, dict(gable=OLDBOARD)), 157: ("plaster", S, dict(col=(206, 206, 190), rows=True, base=0.0)), 158: ("plaster", W, dict(col=WHITE)), 159: ("plaster", S, dict(col=WHITE, rows=True, base=1.4)),
    160: ("plaster", S, dict(col=CREAM, rows=True, shut=RED)), 165: ("plaster", E, dict(col=CREAM, base=0.0)), 166: ("plaster", E, dict(col=CREAM, base=0.0)),
    175: ("muro", E, dict(garage=True, rows=True)), 176: ("muro", E, dict(garage=True, rows=True)), 178: ("muro", N, dict(rows=True, sign=("osteria", 4.2, 0.48))), 179: ("plaster", N, dict(col=YELLOW, rows=True, shut=GREEN, sign=("albergo", 4.4, 0.62))),
    180: ("plaster", S, dict(col=WHITE, rows=True, shut=RED)), 187: ("muro", N, dict(balc=0.7, garage=True, rows=True)),
    # down at the river
    196: ("plaster", N, dict(col=WHITE, small=True)), 203: ("calce", E, dict(small=True)),
    192: ("muro", E, dict(barn=True)), 193: ("muro", E, dict(barn=True, gable=OLDBOARD)), 194: ("plaster", N, dict(col=CREAM, balc=0.6, sign=("rovina", 4.0, 0.52))), 204: ("muro", N, dict(rows=True)),
}


def _axis(q):
    """The direction the slopes fall in, from their normals q weighted with their area (a slope and the one behind it count as one)."""
    h, t = np.hypot(q[:, 0], q[:, 1]), 2 * np.arctan2(q[:, 1], q[:, 0])
    return (h * np.sin(t)).sum(), (h * np.cos(t)).sum()


def _others():
    """The houses no photo shows from near: as the ISOS describes the village, half of beams on a white or bare foot of stone, the rest of
    whitewashed or bare stone with boards in the gable; the front is the gable that looks down the valley side."""
    for k, c in GURIN.data()["case"].items():
        n = int(k)
        if n in TABLE:
            continue
        rng = np.random.default_rng(9000 + n)
        T = np.reshape(c["roof"], (-1, 3, 3))
        q = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
        q *= np.sign(q[:, 2:])
        a = 0.5 * np.arctan2(*_axis(q))
        f = np.array([-np.sin(a), np.cos(a)])                     # along the ridge
        f = tuple(f if f @ (-0.25, -1) > 0 else -f)
        if np.average(np.hypot(q[:, 0], q[:, 1]) / np.linalg.norm(q, axis=1), weights=np.linalg.norm(q, axis=1)) < 0.12:     # a flat annexe
            TABLE[n] = ("plaster", f, dict(col=STUCCO, flat=True, small=True))
            continue
        area = Polygon(np.reshape(c["poly"], (-1, 2))).area
        x = rng.random()
        if area < 45:
            TABLE[n] = ("log" if x < 0.6 else "muro", f, dict(tone=DARK, base=1.0, barn=True, small=True, gable=OLDBOARD))
        elif x < 0.52:
            TABLE[n] = ("log", f, dict(tone=(DARK, DARK, BROWN)[n % 3], foot=(CALCE, MURO)[int(rng.random() < 0.45)], base=float(rng.uniform(0.9, 2.5)), home=True,
                                       **(dict(balc=0.75) if rng.random() < 0.35 else {})))
        elif x < 0.86:
            TABLE[n] = ("calce", f, dict(shut=(None, RED, (104, 70, 48))[n % 3], **(dict(gable=(BOARD, OLDBOARD)[n % 2]) if rng.random() < 0.6 else {}), **(dict(balc=0.7) if rng.random() < 0.4 else {})))
        else:
            TABLE[n] = ("muro", f, dict(gable=OLDBOARD, rows=True))


_others()


class Casa(Baita):
    V, F = GURIN, GURIN.frame
    TAB, WIDER, SPARED, SEED = TABLE, {}, [], 1300
    ZLO, ZHI = 1462.0, 1556.0

    def __init__(self):
        super().__init__()
        self.plinth = self.kind == "plaster" and self.o.get("base", 0.6) > 0
        if self.plinth:                                           # low along the ground of every wall, not one level for the whole house
            self.o["base"] = 0.0

    def zones(self, s, z0, zb, fc, foot):
        """The grey plinth of a plastered house, and the boards in the gable from the eaves up."""
        return super().zones(s, z0, zb, fc, foot) + self.foot_of(s) + self.boards(s)

    def foot_of(self, s):
        if not self.plinth or s.L < 0.5:
            return []
        g = [self.g(*s.uv(x * s.L, 0.3)) for x in (0.05, 0.5, 0.95)]
        return [(-1e4, min(min(g) + 1.1, max(g) + 0.45), (150, 148, 142), PLASTER)]

    def boards(self, s):
        c = self.o.get("gable")
        z = [self.roof.near(s, x * s.L) for x in (0.08, 0.5, 0.92)]
        if not c or None in z or max(z) < self.eaves + 0.8 or np.ptp(z) < 0.8:
            return []
        return [(self.eaves - 0.15, 1e4, c, ASSI)]

    def rows(self, s, shape, main):
        """A facade in even rows: a window every 2.4 m on every floor, the door in the middle of the front."""
        ops, shut = [], []
        gz = lambda x: max(self.g(*s.uv(x + q, 0.4)) for q in (-0.5, 0, 0.5))
        wall, n = shape.buffer(-0.25), max(1, int((s.L - 0.6) / 2.4))
        top = min(self.roof.near(s, x * s.L) or 9e9 for x in (0.1, 0.9))
        if main:
            x = (n // 2 + 0.5) * s.L / n
            ops.append((rect(x, gz(x) + 0.12, 1.15, 2.1), "p_legno"))
        for z in [top + 1.1, *np.arange(top - 1.75, top - 16, -2.7)]:
            for i in range(n):
                x = (i + 0.5) * s.L / n
                r = rect(x, z, 0.85, 1.2)
                if z > gz(x) + 0.7 and wall.contains(r) and not any(r.buffer(0.3).intersects(q) for q, _ in ops):
                    ops.append((r, "f_casa"))
                    shut.append(r)
        return ops, shut

    def openings(self, s, shape, main, log):
        if self.o.get("garage") and main and s.L > 2.8:
            x = s.L / 2
            z = max(self.g(*s.uv(x + q, 0.5)) for q in (-1, 0, 1)) + 0.04
            r = rect(x, z, min(2.6, s.L - 0.7), 2.1)
            if shape.buffer(-0.08).contains(r):
                ops, shut = ([], []) if self.o.get("flat") else self.rows(s, shape, False) if self.o.get("rows") else super().openings(s, shape, False, log)
                return [(r, "p_garage")] + [q for q in ops if not q[0].buffer(0.25).intersects(r)], shut
        if self.o.get("rows") and s.L > 2.2 and self.free(s):
            return self.rows(s, shape, main)
        if not self.o.get("barn"):
            return super().openings(s, shape, main, log)
        ops = []
        if s.L < 2.2 or not self.free(s):
            return ops, []
        gz = lambda x: max(self.g(*s.uv(x + q, 0.4)) for q in (-0.5, 0, 0.5))
        wall = shape.buffer(-0.15)
        put = lambda r, c: wall.contains(r) and all(not r.buffer(0.2).intersects(q) for q, _ in ops) and ops.append((r, c))
        gable = shape.bounds[3] > min(self.roof.near(s, x * s.L) or 9e9 for x in (0.08, 0.92)) + 0.8
        if main or (gable and self.rng.random() < 0.5):           # the stable's door in the stone, the hay door over it
            x = s.L * self.rng.choice((0.3, 0.5, 0.68))
            put(rect(x, gz(x) + 0.08, 1.0, 1.75), "p_stalla")
            z = max((self.zb if log else 0) + 0.3, gz(s.L / 2) + 2.2)
            put(rect(s.L / 2, z, 1.05, 1.35), "p_fieno")
        for q in (0.2, 0.8):
            x = q * s.L
            if log and self.zb - gz(x) > 1.3 and self.rng.random() < 0.6:
                put(rect(x, self.zb - 0.75, 0.5, 0.42), "inferriata")
        if self.o.get("lived"):                                   # turned into a holiday house: small windows in the logs
            for q in (0.22, 0.5, 0.78):
                put(rect(q * s.L, self.zb + 0.75, 0.7, 0.8), "f_bianca")
        return ops, []

    def corners(self, Sd, zb=None, P=None):
        """The heads of the beams that cross at every outer corner, one of the two walls' in turn."""
        d, zb = self.d, zb or self.zb
        for a, b in zip(Sd, [*Sd[1:], Sd[0]]):
            if a.d[0] * b.d[1] - a.d[1] * b.d[0] < 0.5 or a.L < 1 or b.L < 1:
                continue
            zt = min(self.roof.near(a, a.L - 0.1) or -9e9, self.roof.near(b, 0.1) or -9e9) - 0.2
            for i, z in enumerate(np.arange(zb + 0.15, zt, 0.3)):
                e, o = (a.d, a.n) if i % 2 else (-b.d, b.n)
                c = a.b - o * 0.07
                beam(d, TRONCHI, (*(c - e * 0.04), z), (*(c + e * 0.22), z), 0.15, 0.2, self.tone)


    def more(self, m, d, A):
        super().more(m, d, A)
        if self.o.get("sign"):                                    # over the door, on the wall
            c, w, h = self.o["sign"]
            s = self.main
            z = min(max(self.g(*s.uv(s.L / 2, 0.4)) + 2.75, self.zb + 0.1), self.eaves - h - 0.1)
            r = rect(s.L / 2, z, min(w, s.L - 0.8), h)
            s.box(m, r.bounds[0] - 0.05, r.bounds[2] + 0.05, z - 0.05, z + h + 0.05, (92, 70, 54), 0.06, 0.0, METAL)
            s.fill(d, A, c, r, 0.07)


class Stalle(Casa):
    """The common stables of about 1925 down at the river: one long row under one roof, plastered flush, every farmer with the same door,
    the hay door over it and a small window. The road to the other bank goes through it, under the roof."""
    ROAD, WIDE = ((-29908.0, 35641.2), (-29898.0, 35645.5)), 4.7

    def passage(self, s):
        """The x where the road comes through the long wall s, or None."""
        a, b = np.array(GURIN.uv(*self.ROAD))
        t = np.linalg.solve(np.c_[s.d, a - b], a - s.a)
        return float(t[0]) if s.L > 50 else None

    def openings(self, s, shape, main, log):
        ops = []
        wall = shape.buffer(-0.12)
        n = int(s.L / 5.2)
        way = self.passage(s)
        if way is not None:
            z = self.g(*s.uv(way, 0.3))
            top = min(z + 3.1, min(self.roof.near(s, way + q) for q in (-self.WIDE / 2, self.WIDE / 2)) - 0.12)
            ops.append((box(way - self.WIDE / 2, z - 0.35, way + self.WIDE / 2, top), None))
            self.ways.append((s.uv(way), s.d, z - 0.35, top))
            wall = wall.difference(ops[0][0].buffer(0.3))
        for i in range(n):
            x0 = (i + 0.5) * s.L / n
            for x, w, h, up, c in ((x0 - 1.0, 1.15, 1.95, 0.08, "p_stalla"), (x0 + 1.1, 0.8, 0.6, 1.2, "f_bianca"), (x0, 1.3, 1.5, 2.75, "p_fieno")):
                if not main and c != "f_bianca":
                    continue
                r = rect(x, max(self.g(*s.uv(x + q, 0.4)) for q in (-0.5, 0, 0.5)) + up, w, h)
                if wall.contains(r):
                    ops.append((r, c))
        return ops, []

    def draw(self, m, d, A):
        self.ways = []
        super().draw(m, d, A)
        (a, e, z0, t0), (b, _, z1, t1) = self.ways                # the walls and the ceiling of the passage
        for k in (-1, 1):
            p, q = a + k * e * self.WIDE / 2, b + k * e * self.WIDE / 2
            n = (*(-k * e), 0.0)
            m.face(CALCE, (*p, z0), (*q, z1), (*q, t1), (*p, t0), n, self.tone, 3.0)
        h = e * self.WIDE / 2
        m.face(ASSI, (*(a - h), t0), (*(b - h), t1), (*(b + h), t1), (*(a + h), t0), (0.0, 0.0, -1.0), (150, 130, 112), 2.0)


class Oratorio(Casa):
    """The chapel of the Madonna della Neve (1724) beside the road: white, a round window over its arched door."""

    def openings(self, s, shape, main, log):
        z = max(self.g(*s.uv(x * s.L, 0.4)) for x in (0.4, 0.6))
        ops = [(arch(s.L / 2, z + 0.12, 1.3, 2.4), "portale"), (Point(s.L / 2, z + 4.1).buffer(0.5, 8), "rosone_g")] if main else []
        if not main and s.L > 6:
            ops = [(arch(s.L * q, z + 2.2, 0.75, 1.5), "vetri") for q in (0.3, 0.7)]
        return [q for q in ops if shape.buffer(-0.1).contains(q[0])], []


class Basso:
    """A low building under a flat roof, its rear in the slope: walls, a rim of stone round the gravel."""
    F = GURIN.frame
    ZLO, ZHI = 1460.0, 1512.0
    COL, WALL, DOORS, RIM, EXTRA = STUCCO, PLASTER, 0, 0.12, 1.0

    def outline(self):
        return Polygon(self.P).buffer(self.EXTRA)

    def build(self, A, g):
        m, d, P = self.m, self.d, gk.ccw(np.array(GURIN.uv(*self.LV)))
        G = lambda p: g(p[0] + GURIN.origin[0], p[1] + GURIN.origin[1])
        z0 = min(map(G, P)) - 0.8
        Sd = gk.sides(P)
        low = min(Sd, key=lambda s: s.n[1])                       # its doors look down the valley
        for s in Sd:
            ops = []
            if s is low:
                for i in range(self.DOORS):
                    x = (i + 0.5) * s.L / self.DOORS
                    ops.append((rect(x, G(s.uv(x, 0.5)) + 0.04, 2.5, 2.2), "p_garage"))
            gk.wall(m, d, A, s, box(0, z0, s.L, self.Z), ops, self.COL, self.WALL, reveal=0.15)
        m.poly_flat(PLASTER, P, self.Z - 0.02, True, (150, 148, 144), 3.0)
        for s in Sd:
            s.box(m, -0.1, s.L + 0.1, self.Z - 0.1, self.Z + self.RIM, (140, 138, 134), 0.1, -0.2, METAL)

    @property
    def P(self):
        return np.array(GURIN.uv(*self.LV))


class Annesso(Basso):
    """The room under the lane before the houses 152 and 153, its gravel roof level with the paving."""
    LV = [(-29693.6, 35642.3), (-29686.0, 35640.5), (-29685.3, 35642.7), (-29692.6, 35644.6)]
    Z = 1501.2


class Deposito(Basso):
    """The store dug into the meadow above the road along the river (the build gave it orange walls and a roof the ground came through)."""
    LV = [(-29683.3, 35536.7), (-29681.5, 35549.8), (-29674.4, 35548.8), (-29676.3, 35535.7)]
    Z, COL, WALL, DOORS = 1469.5, (212, 210, 204), MURO, 2


SPECIAL = {203: Stalle, 196: Oratorio}


def _make(n):
    return type(f"Casa{n}", (SPECIAL.get(n, Casa),), {"N": n})


BY_HAND = {79, 80}                         # the church and its tower: gurin_chiesa.py
CASE = [*(_make(int(n)) for n in GURIN.data()["case"] if int(n) not in BY_HAND), Annesso, Deposito]
GURIN.made.update(int(n) for n in GURIN.data()["case"])
