"""Liceo cantonale di Lugano 1 by hand from free photos (2026-12-25, michi: "puoi modellare manualmente i licei di lugano?").

The Palazzo degli Studi keeps the shell and the tiled roofs of the survey and gets new fronts all round: from the photos,
salmon plaster over a brown base, three high floors (four in the middle) of tall windows in grey stone frames, in threes
between flat strips, half drawn blinds, a deep cornice. The fronts on the court (west) are not in any free photo: they go
on with the same windows; the three arched doors in the middle are an assumption.

In the park behind it the Biblioteca cantonale (Carlo and Rino Tami, 1941) and the Palazzetto delle Scienze (1976) are
replaced whole. From the photos: the library's closed slab of board-marked concrete with a strip of zinc at the top and the
relief of a figure, its north side a lattice of small panes with a round corner, the reading room behind a glass front with
a long balcony and a thin roof on slim posts; the science building's ten bays between ribs, a glazed ground floor, a blind
band, three rows of windows, blind ends, two round stair towers behind. Photos: docs/lugano_foto.md.
"""
import math
import numpy as np
from PIL import Image, ImageDraw
from shapely.geometry import Point, Polygon, box
import case_kit as kit
import facciate as fc
import licei_kit as lk
import lugano_riva as lr
from breno import Frame
from facciate import DEPTH, PLASTER, STONE, arch, rect
from licei_kit import ATLAS, BOARDS, METAL, House

# ---------------------------------------------------------------- Palazzo degli Studi
SALMON, BASE, FRAME, STRIP = (222, 168, 138), (176, 132, 112), (206, 194, 170), (212, 180, 146)
FLOOR0, FLOOR, WINGS, MIDDLE = 276.2, 6.13, 294.6, 300.7
GROUND = 274.2                  # the court in front of the doors


def studi(groups=(), top=WINGS, door=False, ends=False):
    """A front of the palace: window axes in groups (viewed from the left); a strip between two groups."""
    def draw(f):
        L, holes, base, hats = f.L, [], [], []
        z = [FLOOR0 + FLOOR * i for i in range(4 if top > WINGS else 3)]
        n = len(groups)
        share = L / sum(k + 0.55 for k in groups) if groups else 0
        us, cuts, at = [], [], 0.0
        for k in groups:
            us += [at + share * (0.275 + i + 0.5) for i in range(k)]
            at += share * (k + 0.55)
            cuts.append(at)
        us = [L - u for u in us]
        w = min(1.6, share * 0.62)
        for j, zf in enumerate(z):
            for i, u in enumerate(us):
                if door and j == 0 and i in door:
                    h = arch(u, zf + 0.06, 1.9, 4.5)
                    holes.append((h, "portone"))
                    f.surround(h, FRAME, 0.28, 0.12, sill=0)
                    continue
                last = j == 3
                h = (arch if last and top > WINGS and door == () else rect)(u, zf + 1.05, w, 2.7 if last else 3.35)
                holes.append((h, ("tapparella", "tapparella", "tapparella_b")[(i * 7 + j * 5 + len(us)) % 3]))
                hats.append((h, (None if j >= 2 else "flat")))
        for i, u in enumerate(us):
            if not (door and i in door):
                base.append((rect(u, FLOOR0 - 1.25, min(w, 1.15), 0.75), "cantina"))
        f.wall(f.z0, FLOOR0, BASE, PLASTER, base)
        f.wall(FLOOR0, top, SALMON, PLASTER, holes)
        if door:
            stairs(f, [us[i] for i in door])
        for h, hat in hats:
            f.surround(h, FRAME, 0.2, 0.07, sill=0.14, hat=hat)
        f.band(f.z0, 275.0 - f.z0, 0.06, (176, 170, 160))
        f.band(FLOOR0 - 0.12, 0.24, 0.1, FRAME)
        for zf in z[1:]:
            f.band(zf + 0.05, 0.16, 0.07, FRAME)
            f.band(zf + 0.21, 0.13, 0.13, FRAME)
        for c in cuts[:-1]:
            f.relief(rect(L - c, FLOOR0 + 0.12, 0.42, top - FLOOR0 - 0.9), DEPTH, DEPTH + 0.06, STRIP)
        if ends:
            for u in (0.42, L - 0.42):
                f.relief(rect(u, FLOOR0 + 0.12, 0.72, top - FLOOR0 - 0.9), DEPTH, DEPTH + 0.06, STRIP)
        f.band(top - 0.78, 0.34, 0.08, FRAME)
        f.cornice(top - 0.44, 0.44, 0.24, FRAME, dentil=0.9 if L > 3 else 0.0)
        if door and L > 15:
            f.sign("palazzo", L / 2, z[3] - 0.62 + 0.05, 9.0, 0.5, DEPTH + 0.01)
    return draw


def stairs(f, us, step=0.17, tread=0.34):
    """The flight up to the doors, over the height of the base."""
    a, b = min(us) - 1.6, max(us) + 1.6
    n = int(math.ceil((FLOOR0 - GROUND) / step))
    for i in range(n):
        z = FLOOR0 - i * step
        v = DEPTH + 1.3 + i * tread
        f.m.box(STONE, a, b, v - (tread if i else 1.3), v, z - step if i < n - 1 else z - 0.8, z, ((194, 190, 180), (172, 168, 160))[i % 2], 2.0, skip=("-v", "-z"))
        for u in (a - 0.35, b):
            f.m.box(STONE, u, u + 0.35, v - (tread if i else 1.3), v, GROUND - 0.6, z + 0.12, (176, 172, 162), 2.0, skip=("-z",))


def over(f):
    """The side of the middle part over the roof of a wing."""
    f.wall(f.z0, f.z1, SALMON, PLASTER)
    f.cornice(f.z1 - 0.44, 0.44, 0.24, FRAME, dentil=0.9)


S, M = studi, MIDDLE
# the survey's wall line, walked clockwise from the court between the east wing and the north block
SIDES = [
    ((7046.91, 1648.95), S((3, 3, 3))), ((7049.20, 1622.05), S((), M)), ((7049.27, 1621.30), S((1,), M)),
    ((7052.97, 1621.62), S((2,), M)), ((7053.50, 1615.16), S((), M)), ((7054.63, 1615.24), S((1,), M, ())),
    ((7058.28, 1612.36), S((1,), M, (0,))), ((7058.62, 1607.64), S((1,), M, ())), ((7055.43, 1604.03), S((), M)),
    ((7054.49, 1603.95), S((2,), M)), ((7054.98, 1597.57), S((1,), M)), ((7051.27, 1597.29), S((3, 3, 3))),
    ((7053.65, 1569.49), S((1,))), ((7061.07, 1570.09), S((3,), ends=True)), ((7062.12, 1558.55), S((2,))),
    ((7054.65, 1557.90), S(())), ((7054.69, 1557.26), S((2, 3, 3, 2))), ((7026.24, 1554.82), S(())),
    ((7026.19, 1555.44), S((3,), ends=True)), ((7025.22, 1567.04), S((3,))), ((7036.57, 1568.04), S((2,))),
    ((7035.95, 1575.57), S(())), ((7033.14, 1575.35), S((4,), ends=True)), ((7032.09, 1587.78), S(())),
    ((7034.88, 1587.98), S((2,))), ((7034.21, 1595.47), S((2,), M)), ((7026.43, 1594.85), S((2, 3, 2), M, (2, 3, 4), True)),
    ((7024.43, 1619.23), S((2,), M)), ((7032.17, 1619.92), S((), M)), ((7032.10, 1620.63), S((2,))),
    ((7031.47, 1627.58), S(())), ((7028.69, 1627.32), S((4,), ends=True)), ((7027.67, 1639.62), S(())),
    ((7030.43, 1639.82), S((2,))), ((7029.77, 1647.53), S((3,))), ((7018.37, 1646.56), S((3,), ends=True)),
    ((7017.36, 1658.01), S((2,))), ((7024.90, 1658.69), S(())), ((7024.85, 1659.23), S((2, 3, 2))),
    ((7045.89, 1661.04), S(())), ((7045.92, 1660.51), S((2,))), ((7053.39, 1661.11), S((3,), ends=True)),
    ((7054.35, 1649.63), S((2,))), ((7046.91, 1648.95), None),
]
CHIMNEYS = [(7028.6, 1650.4, 297.4), (7028.6, 1647.4, 295.6), (7033.3, 1615.3, 303.9), (7048.6, 1610.0, 303.8), (7027.2, 1608.9, 302.2),
            (7027.6, 1599.0, 302.0), (7034.8, 1592.9, 300.9), (7049.7, 1599.9, 302.3), (7031.5, 1561.0, 297.3), (7031.9, 1558.0, 296.0)]


class Roof(lr.Extra):
    """What the ortho shows on the tiles: the glass strips on the ridges of the wings, chimneys, the room on the middle."""
    F = Frame((7024.43, 1619.23), (7032.17, 1619.92))

    def build(self, A, g):
        m, d = self.m, self.d
        for a, b, z in (((7038.4, 1644.5), (7040.35, 1622.3), 298.75), ((7042.6, 1594.2), (7044.9, 1567.4), 298.45)):
            F = Frame(a, b)
            m.F = d.F = F
            L, w = float(np.hypot(b[0] - a[0], b[1] - a[1])), 1.25
            n = int(round(L / 3.2))
            for s in (-1, 1):
                for i in range(n):
                    u0, u1 = L * i / n, L * (i + 1) / n
                    d.face(ATLAS, (u0, s * w, z - 0.3), (u1, s * w, z - 0.3), (u1, 0, z + 0.25), (u0, 0, z + 0.25), (0, s * 0.55, w),
                           (255, 255, 255), uvs=A.uv("lucernario"))
                m.face(METAL, (0, s * w, z - 0.95), (L, s * w, z - 0.95), (L, s * w, z - 0.3), (0, s * w, z - 0.3), (0, s, 0), (120, 126, 130))
            for u, s in ((0, -1), (L, 1)):
                d.face(METAL, (u, -w, z - 0.95), (u, w, z - 0.95), (u, w, z - 0.3), (u, -w, z - 0.3), (s, 0, 0), (120, 126, 130))
                d.tri(METAL, [F.W(u, -w, z - 0.3), F.W(u, w, z - 0.3), F.W(u, 0, z + 0.25)], (*(s * F.T), 0), [(0, 0), (1, 0), (0, 1)], (120, 126, 130))
        m.F = d.F = Frame((7036.1, 1606.9), (7042.4, 1607.4))
        m.box(PLASTER, 0, 6.2, -4.9, 0, 303.6, 306.9, kit.tint((196, 190, 180), kit.PLASTER_MEAN), 2.0)
        m.box(METAL, -0.15, 6.35, -5.05, 0.15, 306.9, 307.05, (110, 112, 112), 2.0)
        m.F = d.F = self.F
        for x, y, z in CHIMNEYS:
            u, v = np.ravel(self.F.uv(np.array([x, y, 0.0])))
            d.box(PLASTER, u - 0.35, u + 0.35, v - 0.55, v + 0.55, z - 1.2, z + 1.0, kit.tint((206, 178, 150), kit.PLASTER_MEAN), 2.0)
            d.box(STONE, u - 0.45, u + 0.45, v - 0.65, v + 0.65, z + 1.0, z + 1.12, (150, 146, 140), 2.0)


STUDI = lr.wrap("Studi", [p for p, _ in SIDES], 272.6, MIDDLE, [d for _, d in SIDES[:-1]]) + [
    fc.building("StudiSopraSud", (7051.36, 1596.32), (7034.27, 1594.85), 294.9, MIDDLE, over),
    fc.building("StudiSopraNord", (7032.10, 1620.63), (7049.20, 1622.10), 294.9, MIDDLE, over),
    fc.building("StudiSopraEst", (7051.27, 1597.29), (7051.36, 1596.32), 294.9, MIDDLE, over), Roof]


# ---------------------------------------------------------------- Biblioteca cantonale
CLS = (214, 204, 182)          # its concrete, warm in the photo
ZINC, SLAT, EDGE = (188, 194, 192), (64, 74, 74), (150, 168, 158)
STORE = [(6958.3, 1544.5), (6988.1, 1547.0), (6989.0, 1536.8), (6959.3, 1534.5)]
READ = [(6975.9, 1535.9), (6985.1, 1536.6), (6987.45, 1508.8), (6978.3, 1508.0)]
OFFICE = [(6984.9, 1536.5), (6988.6, 1536.9), (6988.3, 1543.0), (6994.1, 1543.4), (6997.0, 1508.6), (6987.4, 1507.8)]


class Biblioteca(House):
    PTS = (STORE, [(6974.6, 1535.9), (6985.1, 1536.7), (6987.6, 1507.8), (6976.9, 1507.8)], OFFICE)
    ZLO, ZHI = 269.0, 292.5

    def draw(self, p):
        p.volume(STORE, 272.2, 287.5, {0: self.lattice, 1: self.plain_east, 2: self.south, 3: self.west}, rim=EDGE)
        p.volume([(6982.8, 1536.6), (6982.3, 1542.6), (6988.3, 1543.1), (6988.8, 1537.1)], 287.0, 289.3, self.turret, rim=EDGE)
        p.slab(np.array(Point(6959.2, 1543.65).buffer(1.35, quad_segs=6).exterior.coords)[:-1], 275.9, 287.75, CLS, BOARDS)
        p.volume(READ, 272.2, 280.35, {0: lk.plain(CLS), 1: lk.plain(CLS), 2: self.read_south, 3: self.read_west}, parapet=0.05)
        p.slab([(6974.35, 1535.7), (6985.0, 1536.5), (6987.5, 1507.2), (6976.8, 1506.3)], 280.35, 280.65, (190, 186, 172))
        p.volume(OFFICE, 272.2, 283.1, {"*": self.office}, parapet=0.05)
        p.slab([(6984.4, 1536.4), (6988.7, 1536.8), (6988.7, 1543.7), (6994.8, 1544.2), (6997.9, 1507.8), (6986.8, 1506.9)], 283.1, 283.4, (190, 186, 172))
        # the dark palings between the library and the science building
        p.at(F := Frame((6998.0, 1510.2), (7013.6, 1505.6)))
        for u in np.arange(0.0, 16.0, 0.34):
            x, y = F.W(u, 0, 0)[:2]
            z = p.g(x, y)
            p.d.box(METAL, u, u + 0.09, -0.16, 0.16, z - 0.2, z + 2.3, SLAT, 2.0, skip=("-z",))
        p.m.face(METAL, (0, 0, 272.5), (16.0, 0, 272.5), (16.0, 0, 275.3), (0, 0, 275.3), (0, 1, 0), (44, 50, 50))
        p.m.face(METAL, (0, -0.02, 272.5), (16.0, -0.02, 272.5), (16.0, -0.02, 275.3), (0, -0.02, 275.3), (0, -1, 0), (44, 50, 50))

    @staticmethod
    def lattice(f):
        """The north side: a dark arcade, four rows of lattice, the open gallery at the top."""
        L, a = f.L, 2.0
        n = 13
        w = (L - a - 0.6) / n
        holes = [(rect(0.4 + (i + 0.5) * w, 273.7, w - 0.55, 1.9), "scuro") for i in range(n)]
        rows = [276.35 + 2.3 * i for i in range(4)]
        holes += [(box(0.4, z, L - a, z + 1.95), None) for z in rows]
        holes += [(rect(0.4 + (i + 0.5) * w, 285.65, w - 0.2, 1.2), "verde") for i in range(n)]
        f.wall(f.z0, f.z1, CLS, BOARDS, holes)
        for z in rows:
            f.m.face(lk.SCREEN, (0.4, 0.14, z), (L - a, 0.14, z), (L - a, 0.14, z + 1.95), (0.4, 0.14, z + 1.95), (0, 1, 0), (255, 255, 255))
            f.band(z - 0.2, 0.12, 0.12, CLS, 0.3, L - a)

    @staticmethod
    def zinc(f):
        f.d.box(METAL, 0.0, f.L - 0.35, DEPTH, DEPTH + 0.05, 284.9, 287.1, ZINC, 2.0, skip=("-v",))
        for u in np.arange(0.5, f.L - 0.5, 0.6):
            f.d.box(METAL, u, u + 0.05, DEPTH, DEPTH + 0.085, 284.9, 287.1, ZINC, 2.0, skip=("-v", "+z"))
        f.band(287.2, 0.32, 0.12, EDGE)

    def west(self, f):
        f.wall(f.z0, f.z1, CLS, BOARDS)
        self.zinc(f)

    def plain_east(self, f):
        f.wall(f.z0, f.z1, CLS, BOARDS, [(rect(u, z, 0.9, 1.5), "scuro") for u in (3.0, 5.0) for z in (277.5, 281.0, 284.4)])
        f.band(287.2, 0.32, 0.12, EDGE)

    def south(self, f):
        """Blind but for a row of small windows at its foot, in threes; the figure at the left end."""
        L = f.L
        us = [L - (1.6 + 4.1 * k + 1.15 * i) for k in range(4) for i in range(3)]
        f.wall(f.z0, f.z1, CLS, BOARDS, [(rect(u, 273.75, 0.95, 1.55), "scuro") for u in us])
        self.zinc(f)
        d, W, rng = f.d, f.d.F.W, np.random.default_rng(1941)
        u, c = L - 3.0, (150, 142, 124)
        d.tube(STONE, [W(u + 0.35, 0.6, 279.9), W(u + 0.1, 0.62, 281.3), W(u, 0.66, 282.6)], 0.34, c, k=7)
        d.blob(STONE, W(u + 0.02, 0.7, 282.3), (0.42, 0.3, 0.75), c, rng, k=6)
        d.blob(STONE, W(u - 0.12, 0.72, 283.5), (0.24, 0.24, 0.3), c, rng, k=6)
        d.tube(STONE, [W(u + 0.1, 0.66, 282.9), W(u + 1.0, 0.7, 282.5), W(u + 1.4, 0.75, 283.1)], 0.12, c, k=5)
        d.tube(STONE, [W(u - 0.1, 0.66, 282.9), W(u - 0.8, 0.7, 283.5)], 0.12, c, k=5)
        d.tube(STONE, [W(u + 0.35, 0.55, 280.1), W(u + 0.95, 0.6, 279.4)], 0.17, c, k=5)

    @staticmethod
    def turret(f):
        n = int(f.L / 1.3)
        f.wall(f.z0, f.z1, CLS, BOARDS, [(rect(f.L * (i + 0.5) / n, 288.2, 0.95, 0.65), "scuro") for i in range(n)])
        f.band(f.z1 - 0.18, 0.2, 0.15, EDGE)

    @staticmethod
    def read_west(f):
        """The reading room: a glass front over a long balcony, slim posts, small windows below."""
        L, n = f.L, 10
        w = L / n
        g0 = [(rect((i + 0.5) * w, 273.9, w - 0.5, 1.25), "basso") for i in range(n)]
        f.wall(f.z0, f.z1, CLS, BOARDS, g0 + [(rect((i + 0.5) * w, 276.25, w - 0.16, 3.75), "sala") for i in range(n)])
        f.d.box(BOARDS, -0.3, L + 0.3, DEPTH, DEPTH + 1.25, 275.85, 276.1, CLS, 2.0, skip=("-v",))
        for i in range(n + 1):
            u = min(max(i * w, 0.1), L - 0.1)
            f.d.box(STONE, u - 0.11, u + 0.11, DEPTH + 0.05, DEPTH + 0.3, 276.1, 280.35, (204, 196, 176), 2.0, skip=("+z", "-z"))
        rail(f, -0.3, L + 0.3, DEPTH + 1.2, 276.1)

    @staticmethod
    def read_south(f):
        L = f.L
        f.wall(f.z0, f.z1, CLS, BOARDS, [(rect(L - 2.2, 276.25, 3.4, 3.75), "sala")])
        f.d.box(BOARDS, L - 4.4, L + 1.25, DEPTH, DEPTH + 1.0, 275.85, 276.1, CLS, 2.0, skip=("-v",))
        rail(f, L - 4.4, L + 1.25, DEPTH + 0.95, 276.1)

    @staticmethod
    def office(f):
        """Windows in rows of four and two portholes on the park side; long rows of windows on the others."""
        L = f.L
        x = f.x
        if abs(L - 9.6) < 0.7:
            holes = [(rect(x(0.16 + 0.12 * i), 273.75, 0.75, 0.95), "scuro") for i in range(4)]
            holes += [(rect(x(0.16 + 0.12 * i), 277.0, 0.8, 1.6), "scuro") for i in range(4)]
            holes += [(rect(x(0.28 + 0.12 * i), 280.75, 0.85, 1.6), "chiaro") for i in range(3)]
            holes += [(Point(x(0.85), z).buffer(0.55, quad_segs=5), "scuro") for z in (277.9, 281.7)]
        elif L > 30:
            n = 14
            us = [L * (i + 0.5) / n for i in range(n)]
            holes = [(rect(u, z, 1.25, 1.6), "scuro") for u in us for z in (277.2, 280.75) if not (z < 278 and 10 < u < 13)]
            holes += [(rect(u, 274.2, 1.25, 0.9), "scuro") for u in us[6:]]
        elif L > 26:                                         # over the roof of the reading room
            n = 14
            holes = [(rect(L * (i + 0.5) / n, 281.25, 1.3, 1.1), "chiaro") for i in range(n)]
        else:
            holes = []
        f.wall(f.z0, f.z1, CLS, BOARDS, holes)


def rail(f, u0, u1, v, z, h=0.95):
    """A plain steel railing: posts, a hand rail, three bars."""
    for zz, t in ((z + h, 0.035), (z + 0.25, 0.012), (z + 0.48, 0.012), (z + 0.71, 0.012)):
        f.d.box(METAL, u0, u1, v - t, v + t, zz - t, zz + t, (96, 98, 92), 2.0)
    for u in np.linspace(u0, u1, max(2, int((u1 - u0) / 1.5) + 1)):
        f.d.box(METAL, u - 0.025, u + 0.025, v - 0.025, v + 0.025, z, z + h, (96, 98, 92), 2.0, skip=("-z", "+z"))


# ---------------------------------------------------------------- Palazzetto delle Scienze
GREY = (206, 200, 186)
MAIN = [(7014.5, 1503.7), (7012.8, 1523.3), (7072.9, 1528.6), (7074.6, 1509.0)]
TERRACE = [(7074.6, 1509.2), (7072.9, 1528.4), (7079.1, 1528.5), (7080.8, 1509.7)]
BACK = [(7031.0, 1524.6), (7030.6, 1530.9), (7053.6, 1532.9), (7054.2, 1526.6)]
TOWERS = ((7027.2, 1530.0), (7057.0, 1532.5))


class Scienze(House):
    PTS = (MAIN, TERRACE, BACK, [(7022.5, 1520.0), (7022.0, 1530.0), (7062.0, 1533.5), (7063.0, 1523.0)], *(np.array(Point(c).buffer(3.6, quad_segs=3).exterior.coords)[:-1].tolist() for c in TOWERS))
    ZLO, ZHI = 268.0, 303.5

    def draw(self, p):
        p.plan([(MAIN, 296.7), (BACK, 285.0), (TERRACE, 277.7)] + [(np.array(Point(c).buffer(3.6).exterior.coords), 300.0) for c in TOWERS])
        P = lk.clockwise(MAIN)
        south = next(i for i in range(4) if P[i][0] > 7070 and P[i][1] < 1512)
        p.volume(MAIN, 271.0, 296.9, {south: self.south, (south + 2) % 4: self.north, (south + 3) % 4: self.east, "*": lk.plain(GREY)}, rim=GREY)
        p.volume(BACK, 272.0, 285.0, lambda f: lk.bays(f, GREY, step=3.0, storey=4.0, h=1.6, cell="scienze"), rim=GREY)
        p.volume(TERRACE, 273.0, 277.7, lk.plain((168, 162, 152), STONE), roof=(120, 122, 96), parapet=0.12)
        p.volume([(7025.0, 1520.1), (7024.7, 1524.3), (7060.8, 1527.4), (7061.1, 1523.2)], 296.4, 299.2, lk.plain(GREY), rim=GREY, parapet=0.2)
        for c in TOWERS:
            q = np.array(c)
            n = np.array([-0.0858, 0.9963])                   # out of the north side
            t = np.array([n[1], -n[0]])
            back = q - n * 5.0
            foot = [q - t * 3.1, q + t * 3.1, back + t * 3.1, back - t * 3.1]
            p.slab([tuple(x) for x in foot], 272.0, 300.0, GREY, BOARDS)
            p.slab(np.array(Point(c).buffer(3.1, quad_segs=6).exterior.coords)[:-1], 272.0, 300.3, GREY, BOARDS)
            F = Frame(tuple(foot[0]), tuple(foot[3]))
            p.at(F if F.uv(np.array([*(q - t * 9), 0.0]))[1] > 0 else Frame(tuple(foot[3]), tuple(foot[0])))
            p.d.picture(ATLAS, 1.2 if F is p.d.F else 3.8, 0.0, 277.0, 0.7, 21.0, "+v", p.A, "fessura", off=0.04)
            p.slab(np.array(Point(c).buffer(1.0, quad_segs=3).exterior.coords)[:-1], 300.3, 301.0, (196, 200, 200), METAL)
        p.at(Frame((7030.0, 1514.0), (7040.0, 1514.9)))
        for u, v, w, l, h in ((2, 0, 1.6, 8, 1.0), (22, -4, 1.4, 1.4, 1.2), (34, 2, 2.0, 1.2, 0.9)):
            p.d.box(METAL, u, u + l, v, v + w, 296.5, 296.5 + h, (170, 172, 172), 2.0)

    @staticmethod
    def rows(f, n, zs, more=()):
        w = f.L / n
        holes = [(rect((i + 0.5) * w, z, w - 0.62, 2.15), "scienze") for i in range(n) for z in zs]
        f.wall(f.z0, f.z1, GREY, BOARDS, holes + list(more))
        for z in zs:                                         # the sills stand out between the ribs
            f.d.box(BOARDS, 0.3, f.L - 0.3, DEPTH, DEPTH + 0.22, z - 1.15, z - 0.12, (222, 216, 202), 2.0, skip=("-v",))
        for i in range(n + 1):
            u = min(max(i * w, 0.31), f.L - 0.31)
            f.m.box(BOARDS, u - 0.31, u + 0.31, DEPTH, DEPTH + 0.6, f.z0, 296.4, GREY, 2.0, skip=("-v", "-z"))
        f.band(296.1, 0.82, 0.62, GREY, 0.0, f.L, mat=BOARDS)

    def south(self, f):
        w = f.L / 10
        self.rows(f, 10, (284.7, 288.65, 292.6), [(rect((i + 0.5) * w, 274.6, w - 0.62, 5.0), "atrio") for i in range(10)])
        f.d.box(BOARDS, 0, f.L, DEPTH, DEPTH + 0.6, 279.8, 280.2, GREY, 2.0, skip=("-v",))

    def north(self, f):
        self.rows(f, 10, (280.7, 284.7, 288.65, 292.6))

    @staticmethod
    def east(f):
        """Blind but for two columns of narrow windows."""
        f.wall(f.z0, f.z1, GREY, BOARDS, [(rect(f.x(0.72), z, 0.8, 2.3), "scuro") for z in (281.0, 284.9, 288.8, 292.6)]
               + [(rect(f.x(0.45), z, 0.5, 1.2), "scuro") for z in (285.4, 293.2)])


PARCO = (Biblioteca, Scienze)


# ---------------------------------------------------------------- pictures
def blind(w, h, rng, drawn, frame=(226, 224, 214)):
    """A tall school window with its roller blind drawn over `drawn` of the height."""
    im = fc.window(w, h, rng, frame=frame, bars=3, sky=84, curtain=False)
    d = ImageDraw.Draw(im)
    b = int(h * drawn)
    for y in range(0, b, 9):
        d.rectangle([4, y, w - 5, y + 7], fill=(206, 202, 178))
        d.line([(4, y + 8), (w - 5, y + 8)], fill=(164, 160, 138), width=2)
    d.rectangle([2, b, w - 3, b + 5], fill=(150, 146, 128))
    return im


def pictures_studi(A, rng):
    A.put("tapparella", blind(160, 335, rng, 0.42))
    A.put("tapparella_b", blind(160, 335, rng, 0.66))
    A.put("cantina", kit.curtain_cell(120, 78, rng, frame=(92, 86, 80), mull=4, base=(40, 44, 48), sky=16))
    A.put("portone", fc.panel_door(220, 460, (84, 60, 44)))
    A.put("lucernario", kit.curtain_cell(320, 140, rng, frame=(176, 184, 188), mull=5, base=(104, 124, 138), sky=60))
    lr.text(A, "palazzo", "PALAZZO DEGLI STUDI", 900, 50, (110, 84, 66), 44, kit.SERIF, 14)


def pictures_parco(A, rng):
    cell = kit.curtain_cell
    A.put("scuro", cell(110, 170, rng, frame=(48, 50, 48), mull=1, base=(44, 52, 56), sky=34))
    A.put("chiaro", cell(110, 170, rng, frame=(190, 188, 176), mull=2, base=(66, 74, 76), sky=44))
    A.put("basso", cell(260, 130, rng, frame=(56, 54, 48), mull=4, base=(50, 54, 52), sky=36))
    A.put("sala", cell(280, 375, rng, frame=(70, 64, 54), mull=3, trans=0.24, base=(74, 70, 58), sky=42, inside=reading))
    A.put("atrio", cell(540, 500, rng, frame=(52, 54, 56), mull=5, trans=0.22, base=(40, 48, 52), sky=30))
    A.put("fessura", cell(70, 700, rng, frame=(70, 74, 76), mull=1, base=(66, 92, 116), sky=40))
    im = cell(540, 215, rng, frame=(70, 66, 60), mull=4, base=(46, 52, 58), sky=34)
    ImageDraw.Draw(im).rectangle([4, 4, 535, 84], fill=(224, 220, 208))
    A.put("scienze", im)
    im = Image.new("RGBA", (220, 120), (46, 50, 44, 255))    # the gallery at the top, full of climbing plants
    d = ImageDraw.Draw(im)
    for _ in range(420):
        x, y, r = int(rng.integers(0, 220)), int(rng.integers(20, 120)), int(rng.integers(3, 8))
        d.ellipse([x - r, y - r, x + r, y + r], fill=tuple(int(c) for c in np.array((62, 84, 44)) + rng.integers(-18, 26)))
    A.put("verde", im)


def reading(d, size, rng):
    """Lamps and book shelves behind the glass of the reading room."""
    w, h = size
    for x in range(20, w, 60):
        d.rectangle([x, int(h * 0.3), x + 26, int(h * 0.32)], fill=(248, 236, 200))
    for x in range(0, w, 7):
        d.rectangle([x, int(h * 0.62), x + 5, int(h * 0.8)], fill=tuple(int(c * rng.uniform(0.6, 1.2)) for c in ((112, 86, 66), (92, 84, 74), (120, 106, 84), (74, 72, 78))[int(rng.integers(0, 4))]))


def textures_studi():
    rng = np.random.default_rng(1904)
    f = lk.files(rng)
    return f, lr.atlas(rng, pictures_studi)


def textures_parco():
    rng = np.random.default_rng(1941)
    return lk.files(rng), lr.atlas(rng, pictures_parco)


def studi_step(root, report=None):
    return kit.run_step("liceo_studi", STUDI, textures_studi, root, report, origin_z=274.0, near=60.0, mats=lk.materials)


def parco_step(root, report=None):
    return kit.run_step("liceo_parco", PARCO, textures_parco, root, report, origin_z=273.0, near=70.0, mats=lk.materials)


def footprints():
    """name -> outline (world), for dati/luoghi_ticino.json and for the trees."""
    return {"palazzo_degli_studi": Polygon([p for p, _ in SIDES[:-1]]), "biblioteca_cantonale": Biblioteca.footprint(),
            "palazzetto_delle_scienze": Scienze.footprint()}
