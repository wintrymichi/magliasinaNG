"""Three broken places of Lugano that a player sent in (michi 2026-12-27: "fai tutto pls", "Parcheggio sotterraneo Palazzo congressi",
"non si entra"):

- Riva Caccia in front of the LAC: the ramps of its car park, which the survey shows as far as they are open to the sky, were pits
  between bits of wall beside the lane, and the wall round the square ended in steps over its edge. The ramps lead nowhere in
  the level: closed, a pavement at the height of the kerb on both sides of the road.
- The crossing of Paradiso (Via Geretta): the ramp of the footway under the road, a pit with two walls that came out of the
  pavement beside the lane. Closed in the same way, with a railing towards the lower yard. Up to the edge of the carriageway (until
  2026-12-29 a pit up to 2.5 m wide and 1.4 m deep stayed open between the two: a player's picture, supervince07).
- The car park under Piazza Castello, at the Palazzo dei Congressi: one drives in on the straight ramp beside the foyer, through a
  storey with its bays, and out on the spiral round the last canopy, or the other way round. Where the two ramps are comes
  from the survey; the storey itself (its floor, bays and pillars) is made up, no free plan or picture shows it.

A finishing step (FINISH "rampe_lugano", after passaggi: both open holes in the terrain), zone ti_1_0 only. Cells, floors and the
cuts are those of passaggi.py; the frame is the level itself (u = x, v = y).
"""
import math
import os
import sys
import numpy as np
import shapely
from scipy.interpolate import LinearNDInterpolator, NearestNDInterpolator
import case_kit as ck
import passaggi as pa
import stazioni_kit as sk
import stazioni_sotto as sotto
from breno import Frame
from config import LEVEL_NAME
from passaggi import Cell, slope
from stazioni_kit import ASPHALT, STONE_M, WHITE

GROUP = "rampe_lugano"
WALK = "mp_sidewalk"                                     # the level's own pavement
KERB = 0.12                                              # m of a pavement over the edge of the road
DRIVE = (ASPHALT, WHITE, 4.0)                            # the floors of the ramps and of the storey (until 2026-12-31 one flat grey, an empty box from the square)
PAINT = (226, 224, 214)

# the middle of the road at the LAC, x, y, z (its AI line, zone build of 2026-12-26)
RIVA = np.array([(6178.06, 914.46, 273.62), (6182.69, 917.65, 273.52), (6185.98, 919.96, 273.45), (6189.21, 922.36, 273.39), (6192.4, 924.8, 273.33), (6195.56, 927.28, 273.28),
                 (6198.73, 929.76, 273.24)])
# the edge of the carriageway at the lights of Paradiso, x, y, z of the asphalt (the zone of 2026-12-29), and the other side of the
# paving there: the pavement of the crossing, the railing, the lower yard
LIGHTS = np.array([(5746.93, 102.95, 283.10), (5747.74, 104.97, 283.19), (5748.75, 106.89, 283.14), (5749.74, 108.44, 283.08), (5750.82, 110.18, 282.99),
                  (5751.98, 111.79, 282.90), (5753.24, 113.30, 282.81), (5754.59, 114.90, 282.71), (5755.84, 116.40, 282.63), (5756.96, 118.09, 282.54),
                  (5758.13, 119.56, 282.46), (5759.23, 121.26, 282.36), (5760.19, 123.11, 282.25), (5761.30, 124.75, 282.16), (5762.50, 126.10, 282.07),
                  (5763.90, 127.00, 282.02), (5765.20, 127.70, 281.95), (5766.42, 128.27, 281.89)])
YARD = np.array([(5767.6, 129.0, 282.0), (5770.4, 124.0, 282.03), (5767.6, 120.2, 282.3), (5762.9, 113.0, 282.55), (5763.2, 110.4, 282.6),
                 (5761.2, 107.0, 282.72), (5758.0, 103.0, 282.84), (5756.2, 100.0, 282.92), (5751.6, 100.0, 283.02)])
HALF = 3.85                                              # half its carriageway


def along(line, over):
    """z(u, v) of a pavement beside a line (x, y, z): the line's height at the nearest point, and `over`."""
    L = shapely.LineString(line[:, :2])
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(line[:, :2], axis=0).T))]

    def z(u, v):
        d = shapely.line_locate_point(L, shapely.points(np.asarray(u, float), np.asarray(v, float)))
        return np.interp(d, s, line[:, 2]) + over
    return z


def beside(line, side, a, b):
    """The strip from a to b metres to the left (side 1) or right (-1) of a line."""
    L = shapely.LineString(line[:, :2])
    p, q = (np.array(L.offset_curve(side * d).coords) for d in (a, b))
    return shapely.Polygon(np.concatenate([p, q[::-1]]))


def between(*lines):
    """(outline, z(u, v)) of a paving whose edge runs along the lines (x, y, z), one after the other."""
    P = np.concatenate(lines)
    inside, edge = LinearNDInterpolator(P[:, :2], P[:, 2]), NearestNDInterpolator(P[:, :2], P[:, 2])

    def z(u, v):
        u, v = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float))
        h = inside(u, v)
        return np.where(np.isnan(h), edge(u, v), h)
    return shapely.Polygon(P[:, :2]), z


class Rampe:
    NAME = "lugano"
    F = Frame((0.0, 0.0), (1.0, 0.0))
    # the storey under the square
    FLOOR, CLEAR = 271.15, 2.55
    HALL = (6711.0, 1629.0, 6768.0, 1660.0)
    C, R0, R1, MID = (6781.0, 1658.6), 5.2, 9.8, 7.5         # the spiral, round the last canopy
    TOP_W, TOP_E = 274.3, 274.58                             # the square at the head of the two ramps

    def __init__(self):
        box = shapely.box
        # ---- closed ramps: [(outline, height, m of skirt, floor)]
        lac = shapely.Polygon([(6153.0, 916.6), (6174.0, 921.4), (6174.4, 919.7), (6177.4, 917.5), (6181.8, 920.2), (6187.4, 924.5), (6189.6, 928.4),
                               (6179.0, 926.6), (6174.0, 926.8), (6151.6, 921.6)])
        self.closed = [
            (beside(RIVA, -1, HALF, 9.6).difference(box(6170.0, 890.0, 6184.6, 940.0)), along(RIVA, KERB), 2.0),
            (lac.difference(beside(RIVA, 1, 0.0, 3.2)), slope((6153.0, 919.0), (6186.0, 924.0), 274.28, 273.62), 2.6),
            (shapely.Polygon([(6178.6, 926.6), (6189.7, 928.5), (6193.6, 931.6), (6193.2, 938.3), (6182.0, 936.0), (6178.2, 934.8)]),    # the pit behind it
             lambda u, v: 273.5 - 0.0477 * (np.asarray(u, float) - 6193.0) + 0.054 * (np.asarray(v, float) - 932.0), 2.0),
            (*between(LIGHTS + (0, 0, KERB), YARD), 2.6)]
        self.rails = [((5758.0, 103.0), (5761.2, 107.0)), ((5761.2, 107.0), (5763.2, 110.4))]
        # ---- the car park
        F, top = self.FLOOR, self.FLOOR + self.CLEAR
        x0, y0, x1, y1 = self.HALL
        C = [Cell(box(*self.HALL), pa.flat(F), pa.flat(top))]
        W = slope((6680.0, 0.0), (x0, 0.0), self.TOP_W, F)
        side = lambda x: (1627.0 + (x - 6680.0) * 3.4 / 31.0, 1631.6 + (x - 6680.0) * 3.4 / 31.0)
        part = lambda a, b: shapely.Polygon([(a, side(a)[0]), (b, side(b)[0]), (b, side(b)[1]), (a, side(a)[1])])
        m = 6708.5
        C += [Cell(part(6680.0, m), W, None, self.TOP_W + 0.02, head=(np.array([6680.0, 1629.3]),)), Cell(part(m, x0), W, pa.flat(top))]
        cx, cy = self.C
        run, arc = cx - x1, math.pi * self.MID
        zc = F + (self.TOP_E - F) * run / (run + arc)                      # one slope on the straight and on the arc
        E = slope((x1, 0.0), (cx, 0.0), F, zc)
        n = 6770.6
        C += [Cell(box(x1, cy - self.R1, n, cy - self.R0), E, pa.flat(top)), Cell(box(n, cy - self.R1, cx, cy - self.R0), E, None, self.square)]

        def spiral(u, v):
            return zc + (np.degrees(np.arctan2(np.asarray(v) - cy, np.asarray(u) - cx)) + 90.0) / 180.0 * (self.TOP_E - zc)
        P = lambda r, a: (cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a)))
        A = np.linspace(-90, 90, 13)
        for a, b in zip(A[:-1], A[1:]):
            C.append(Cell(shapely.Polygon([P(self.R0, a), P(self.R1, a), P(self.R1, b), P(self.R0, b)]), spiral, None, self.square,
                          head=(np.array([cx, cy + (self.R0 + self.R1) / 2]),)))
        for c in C:
            c.floor = DRIVE
            if not c.open:                               # the feet of the walls on the square hang into the storey
                c.clear = self.CLEAR
        self.cells = C
        wells = shapely.unary_union([c.poly for c in C if c.open])
        y = cy + self.R1
        self.paved = [(box(6766.0, 1646.0, 6793.0, y).difference(wells), self.square, 1.4),
                      (shapely.Polygon([(6755.0, y), (6778.0, y), (6776.6, 1671.8), (6755.0, 1670.0)]), slope((0.0, y), (0.0, 1671.6), self.TOP_E, 274.42), 1.0),
                      (shapely.Polygon([(6674.7, 1626.7), (6680.0, 1627.0), (6680.0, 1631.6), (6674.7, 1631.4)]), pa.flat(self.TOP_W), 0.8)]
        self.floors = [(p, z) for p, z, _ in self.closed + self.paved]
        self.old = [(c.poly, c.z, 4.6) for c in C if c.open]      # walls and slabs of the survey in the ramps

    @staticmethod
    def floor_deck(poly, z):
        """The pits, slabs and walls that go under a floor: up to 1.2 m over it, 2.6 m under it, and not beside it (the
        paving round it is the top of a wall in the survey: cut back 0.5 m as elsewhere it would leave a ditch)."""
        k = sotto.Deck(poly, z)
        k.hi, k.lo, k.round = 1.2, 2.6, 0.0
        return k

    def square(self, u, v):
        """The paving round the spiral, a little lower to the south as in the survey."""
        return 274.44 + (self.TOP_E - 274.44) * np.clip((np.asarray(v, float) - 1646.0) / 17.0, 0, 1)

    def bays(self):
        """[(x0, x1, y0, y1)] of the parking bays: a double row in the middle, one along the north wall."""
        x = np.arange(6719.0, 6759.1, 2.5)
        return [(a, a + 2.5, *y) for y in ((1636.0, 1641.0), (1641.0, 1646.0), (1655.0, 1660.0)) for a in x]

    def pillars(self):
        return [(x, y) for y in (1641.0, 1654.6) for x in np.arange(6719.0, 6762.0, 7.5)]


class Drawing(pa.Drawing):
    def build(self, A, g):
        m, d, p = self.m, self.d, self.place
        pa.draw(m, d, A, p, self.ground)
        for i, (poly, z, deep) in enumerate(p.closed + p.paved):
            mat = (WALK, WHITE, 6.0) if i < len(p.closed) else (ASPHALT, WHITE, 4.0)
            for q in sk._polys(poly):
                q = shapely.segmentize(shapely.geometry.polygon.orient(q), 3.0)
                pa.surface(m, mat[0], q, z, mat[1], tile=mat[2])
                for ring in (q.exterior, *q.interiors):
                    P = np.array(ring.coords)
                    for a, b in zip(P[:-1], P[1:]):
                        n = np.array([b[1] - a[1], a[0] - b[0]]) / np.hypot(*(b - a))
                        za, zb = (float(z(*k)) for k in (a, b))
                        m.face(STONE_M, (*a, za - deep), (*b, zb - deep), (*b, zb), (*a, za), (*n, 0), pa.PLINTH)
        z = p.closed[-1][1]
        for a, b in p.rails:
            pa.handrail(m, d, A, np.array(a), np.array(b), [float(z(*a)), float(z(*b))])
        self.storey(m, p)
        for u, v, z, t, _ in pa.lamps(p, step=8.0):
            sd = sk.Side((u - 0.75 * t[0], v - 0.75 * t[1]), (u + 0.75 * t[0], v + 0.75 * t[1]))
            sd.box(d, 0, 1.5, z - 0.07, z + 0.02, (255, 252, 240), 0.09, -0.09, pa.LAMP)
        for u, v, z in ((6677.6, 1632.6, p.TOP_W), (6762.0, 1665.6, p.TOP_E)):          # the blue P at both ramps
            m.box(sk.METAL, u - 0.04, u + 0.04, v - 0.04, v + 0.04, z - 0.3, z + 2.2, (120, 124, 126), skip=("-z",))
            sk.two_faced(m, d, A, "park", u, v, z + 2.2, 0.8, 0.8, axis="u")

    def storey(self, m, p):
        """The lines of the bays, the pillars with their yellow and black foot."""
        z = p.FLOOR + 0.012
        line = lambda x0, x1, y0, y1: m.face(STONE_M, (x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z), (0, 0, 1), PAINT)
        for x0, x1, y0, y1 in p.bays():
            line(x0 - 0.05, x0 + 0.05, y0, y1)
        for y0, y1 in ((1636.0, 1646.0), (1655.0, 1660.0)):
            x = max(b[1] for b in p.bays())
            line(x - 0.05, x + 0.05, y0, y1)
        line(6719.0, x, 1640.95, 1641.05)
        for x, y in p.pillars():
            for a, b, c in ((-0.1, 0.35, (34, 34, 34)), (0.35, 0.7, (226, 186, 40)), (0.7, 1.05, (34, 34, 34)), (1.05, p.CLEAR, (206, 204, 198))):
                m.box(STONE_M, x - 0.2, x + 0.2, y - 0.2, y + 0.2, p.FLOOR + a, p.FLOOR + b, c, skip=("-z", "+z"))


def textures():
    rng = np.random.default_rng(1227)
    A = ck.dr.Atlas(512)
    A.put("park", sk._sign("P", 128, 128))
    A.put("railglass", sk.rail_glass())
    files = sk.files_of(A, rng)
    files["panels"], files["slabs"] = pa.panel_pictures(np.random.default_rng(2025))
    return files, A


def asphalt_floors(root, p):
    """The grey floors of a level that has the car park already, in asphalt; the painted lines lie 12 mm over them. Gives back how many faces."""
    import bng
    from level_shapes import LevelShapes, New, mended, write_files
    zi = bng.LevelFiles(root)
    L = LevelShapes(zi, f"levels/{LEVEL_NAME}")
    n, out = 0, {}

    def change(W, T, mats, finest, N, U):
        nonlocal n
        q = W[T]
        m = q.mean(1)
        up = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
        up = up[:, 2] > 0.8 * np.maximum(np.linalg.norm(up, axis=1), 1e-9)
        own, like = np.zeros(len(T), bool), np.flatnonzero(mats == ASPHALT)
        for c in p.cells:
            i = np.flatnonzero(up & (mats == plain_stone) & ~own)
            i = i[shapely.contains_xy(c.poly.buffer(0.01), m[i, 0], m[i, 1])]
            own[i] = np.abs(q[i][:, :, 2] - c.z(q[i][:, :, 0], q[i][:, :, 1])).max(1) < 0.006
        if not own.any() or not len(like):
            return None
        P, k = q[own].reshape(-1, 3), int(own.sum())
        n += k if finest else 0
        new = New(np.full(3 * k, T[like[0], 0]), P, N[T[own]].reshape(-1, 3), P[:, :2] / DRIVE[2], np.arange(3 * k).reshape(-1, 3), np.full(k, like[0]), 3)
        return np.zeros(len(W)), None, ~own, new
    plain_stone = f"mp_{GROUP}_stone"
    for s in L.shapes:
        if f"/{GROUP}/" in s.file and s.file.endswith(".cdae"):
            data = mended(zi, s, change)
            if data is not None:
                out[s.file] = data
    if out:
        write_files(zi, out)
    return n


def rampe_step(root, report=None):
    import area
    p = Rampe()
    if not area.ZONE or not area.here(6660.0, 1625.0, 6800.0, 1675.0):
        print("rampe_lugano: not in this level, nothing done", flush=True)
        return 0
    if os.path.isdir(os.path.join(root, "levels", LEVEL_NAME, "art", "shapes", GROUP)):
        n = asphalt_floors(root, p)
        print("rampe_lugano: the level has it already,", f"{n} faces of its floors in asphalt" if n else "nothing done", flush=True)
        return 0
    pa.put_down(root, p, GROUP, Drawing, textures, report)
    return 0


if __name__ == "__main__":
    sys.exit(rampe_step(sys.argv[1]))
