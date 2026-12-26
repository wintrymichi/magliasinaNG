"""The Ospedale Civico of Lugano (Via Tesserete 46) and the heart centre beside it, by hand (2026-12-26, michi's list of
Ticino places, "vai tutti 5 alla volta"). Free photos and survey: docs/ospedale_civico_foto.md.

The plan is the survey's (swissBUILDINGS3D, every corner), written in the frame of the hospital: u to the north-east along
the front of the tower, v to the north-west into the hill. The build had made plastered blocks of flats of it. Now: the
tower of raw concrete with its rows of windows, the setbacks and the plant on the roofs, the low blocks, the terrace with
the garden, the heart centre with the three storeys added in 2022-2026, the glazed walk, the helicopter pad.

civico_kit.py has the blocks, civico_intorno.py what stands round them and on the roofs.
A finishing step of build_level.py (FINISH "ospedale_civico", after "lugano_tre"); a no-op outside the zone of Lugano.
"""
import sys
import numpy as np
import shapely
from PIL import Image, ImageDraw
from shapely.geometry import Polygon, box
import bng
import case_kit as kit
import civico_intorno as ci
import civico_kit as ck
import facciate as fc
import lugano_tre as tre
import luoghi
from breno import Frame
from civico_kit import ATLAS, CUT, METAL, Block
from config import LEVEL_NAME

GROUP = "ospedale_civico"
FRAME = ((6436.0, 3029.5), (6459.6, 3057.2))
BETON = "mp_kit_beton"                                       # raw concrete with the joints of its panels
CONCRETE, PALE, FRAMES = (206, 204, 196), (222, 220, 213), (70, 66, 60)
ROOF, GREEN, GRAVEL = (138, 122, 98), (104, 106, 66), (164, 160, 150)

# heights of the floors: the low blocks, then the tower from the roof of the low ones up
LOW = [349.7, 353.4, 358.1, 363.0, 367.4]
STOREY = 3.44
ROWS = [(f + 1.05, 2.1) for f in LOW[:4]] + [(368.25, 1.75)]
TOP_ROW = 407.1                                              # the head of the highest windows of the west wing (roof 408.7)
TOWER_ROWS = [(TOP_ROW - 2.0 + STOREY * k, 2.0) for k in range(1, -15, -1)]
OPEN = 361.35                                                # the edge of the overhanging floor on the entrance side


def bays(s, spec, rows, cell="nastro", back=0.5, mull=4, fins=(FRAMES, 0.07, 0.12), edge=0.17, col=CONCRETE, z0=None):
    """A wall of raw concrete with bands of windows. spec: [(u0, u1)] the bays with windows; rows: [(sill, height)]; a groove
    and a slim pier stand between the bays. mull upright pieces a window, fins = their colour, half width and depth."""
    z0 = s.z0 if z0 is None else z0
    rows = [(z, h) for z, h in rows if z > z0 + 0.25 and z + h < s.z1 - 0.45]
    holes = [(box(a + (edge if a > 0.01 else 0.0), z, b - (edge if b < s.L - 0.01 else 0.0), z + h), cell, back) for a, b in spec for z, h in rows]
    s.wall(holes, col, BETON, z0=z0)
    fc_, hw, dep = fins
    for h, _, _ in holes:
        a, z, b, e = h.bounds
        for i in range(1, mull + 1):
            u = a + (b - a) * i / (mull + 1)
            s.d.box(BETON if hw > 0.1 else METAL, u - hw, u + hw, -back, -back + dep, z, e, fc_, 3.0, skip=("-v", "-z", "+z"))
    if rows:
        lo, hi = max(z0, min(z for z, _ in rows) - 1.4), min(s.z1, max(z + h for z, h in rows) + 0.35)
        for u in sorted({round(x, 2) for a, b in spec for x in (a, b) if 0.4 < x < s.L - 0.4}):
            s.bar(BETON, u - 0.12, u + 0.1, lo, hi, 0.1, PALE)
            s.bar(METAL, u + 0.1, u + 0.17, lo, hi, 0.012, (72, 68, 62))


def even(L, w=5.8, a=0.0, b=0.0):
    """Bays of about w m between a and L - b."""
    n = max(1, int(round((L - a - b) / w)))
    x = np.linspace(a, L - b, n + 1)
    return list(zip(x[:-1], x[1:]))


def at(s):
    """The middle of a side in the frame of the hospital and what way it looks: ('+u', u, v)."""
    a, b = np.asarray(s.a, float), np.asarray(s.b, float)
    n = np.array([-(b - a)[1], (b - a)[0]])
    way = ("+u" if n[0] > 0 else "-u") if abs(n[0]) > abs(n[1]) else ("+v" if n[1] > 0 else "-v")
    return way, *((a + b) / 2)


def tower(s):
    way, u, v = at(s)
    L = s.L
    if L < 2.0 or s.z0 > TOWER_ROWS[0][0]:
        spec = []
    elif way == "+v" and u < 0.7:                            # the blank wall beside the stairs, the window goes round its corner
        spec = [(0.0, 1.15)]
    elif way == "+v" and v > 24 and u > 24:                  # beside the shaft
        spec = [(L - 2.75, L), (L - 9.1, L - 2.75)] if L > 9 else []
    elif way == "-v" and u < 0 and v > 5:
        spec = [(L - 1.15, L)]
    elif way == "-u" and v < 9.3:
        spec = [(3.4, L)] if L > 8 else []
    elif way == "-v" and u > 36 or way == "+u" and u < 13 or way == "-u" and u > 20:
        spec = []
    else:
        spec = even(L)
    bays(s, spec, TOWER_ROWS)


def shaft(s):
    bays(s, [], [])


def low(s):
    """The low blocks: slots between fins of concrete, on the entrance side over an open ground floor."""
    way, u, v = at(s)
    if s.L < 2.6:
        return shaft(s)
    spec = even(s.L, 5.7, 0.5, 0.5)
    fins = (CONCRETE, 0.16, 0.42)
    over = s.ground and s.z0 > 355.0 and s.z0 < 358.5 and s.z1 > 366 and (way == "+v" and v > 50 or way == "-u" and u < -20)
    bays(s, spec, ROWS, "feritoia", 0.42, 4, fins, 0.35, z0=OPEN if over else None)
    if not over:
        return
    m, d, L, z = s.m, s.d, s.L, s.ground_z
    d.face(BETON, (0, -2.6, OPEN), (L, -2.6, OPEN), (L, 0, OPEN), (0, 0, OPEN), (0, 0, -1), CONCRETE, 3.0)
    e = L - 0.3 if way == "+v" else 0.0                      # where the open floor ends at a neighbour: a cross wall
    m.box(BETON, e, e + 0.3, -2.7, -0.05, z - 1.0, OPEN, CONCRETE, 3.0, skip=("+z", "-z"))
    n = max(1, int(round(L / 2.4)))
    for i in range(n):
        m.picture(ATLAS, (i + 0.5) * L / n, -2.6, z - 0.3, L / n, OPEN - z + 0.3, "+v", s.A, "atrio", off=0.0)
    for a, b in [*spec, (spec[-1][1], 0)]:
        m.box(BETON, a - 0.25, a + 0.25, -0.75, -0.1, z - 1.0, OPEN, CONCRETE, 3.0, skip=("+z", "-z"))


def heart(s):
    """The heart centre: pale metal panels and long bands of glass; the three storeys of 2022-2026 all glass and fins."""
    z0, e, L = s.z0, s.z1, s.L
    old = 366.2
    rows = [(z, 1.75) for z in np.arange(351.0, old - 2.0, 3.55) if z > z0 + 0.5]
    n = max(1, round(L / 5.6))
    holes = [(box(i * L / n + 0.12, z, (i + 1) * L / n - 0.12, z + h), "cuore", 0.18) for i in range(n) for z, h in rows]
    if z0 < old:
        s.wall(holes, (222, 226, 228), METAL, z1=old)
    top = [(z, 2.55) for z in np.arange(old + 0.6, e - 2.6, 3.42)]
    s.wall([(box(i * L / n + 0.05, z, (i + 1) * L / n - 0.05, z + h), "cuore_alto", 0.35) for i in range(n) for z, h in top], (236, 238, 238), METAL, z0=max(z0, old))
    s.bar(METAL, 0, L, old - 0.1, old + 0.12, 0.12, (150, 156, 162))
    k = max(2, int(round(L / 1.4)))
    for z, h in top:
        for i in range(k + 1):
            u = min(max(i * L / k, 0.05), L - 0.05)
            s.bar(METAL, u - 0.04, u + 0.04, z - 0.1, z + h + 0.1, 0.28, (232, 234, 234), v=-0.02)
    way, u, v = at(s)
    if way == "-u" and L > 20 or way == "-v":
        s.d.picture(CUT, L * 0.5, 0.0, 363.95, 16.8, 1.65, "+v", s.A, "cuorecentro", off=0.06)


def sheds(s):
    """The plant sheds on the roof: ribbed metal."""
    s.wall([], (150, 146, 140), METAL)


def terrace(s):
    shaft(s)
    d = s.d
    n = max(1, int(round(s.L / 1.5)))
    z = s.z1
    d.tube(METAL, [d.F.W(0, -0.15, z + 0.95), d.F.W(s.L, -0.15, z + 0.95)], 0.025, (120, 122, 122), k=4)
    d.tube(METAL, [d.F.W(0, -0.15, z + 0.5), d.F.W(s.L, -0.15, z + 0.5)], 0.015, (120, 122, 122), k=4)
    for i in range(n + 1):
        d.tube(METAL, [d.F.W(i * s.L / n, -0.15, z), d.F.W(i * s.L / n, -0.15, z + 0.95)], 0.02, (120, 122, 122), k=4)


# the plan: frame points of the survey's corners; the roofs lie half a metre under the survey's top, that is the parapet's
P = 0.5
T = lambda z: z - P
WEST = [(-8.2, 9.3), (0.3, 9.3), (0.3, 31.6), (-8.2, 31.6)]
MAIN = [(0, 0), (36.4, 0), (36.4, 13), (24.1, 13), (24.1, 20.5), (12.7, 20.5), (12.7, 31.6), (0.3, 31.6), (0.3, 9.3), (0, 9.3)]
HEAD = [(6.1, 6.4), (34.3, 6.4), (34.3, 13), (39.8, 13), (39.8, 24.6), (24.1, 24.6), (24.1, 20.5), (10.6, 20.5), (10.6, 27.8), (1.8, 27.8),
        (1.8, 26.4), (-4.4, 26.4), (-4.4, 13.1), (6.1, 13.1)]
PLATE = Polygon([(-24, -5.8), (3.3, -5.8), (3.3, 0), (41.6, 0), (41.6, -25), (56.8, -25), (56.8, 13.8), (48.8, 13.8), (48.8, 44), (29.7, 44), (29.7, 40.6),
                 (19, 40.6), (19, 52.8), (-24, 52.8)], [[(15, 20.5), (30, 20.5), (30, 30.6), (15, 30.6)]])
BLOCKS = [
    Block("ala", WEST, T(408.7), tower, (120, 124, 96), P),
    Block("torre", MAIN, T(412.2), tower, ROOF, P),
    Block("attico", HEAD, T(416.0), tower, ROOF, P),
    Block("vano", box(24.1, 10.9, 30.7, 24.6), T(420.1), shaft, (138, 138, 124), P),
    Block("piastra", PLATE, T(367.45), low, ROOF, P),
    Block("cortile", box(14, 20, 31, 31.6), 364.0, shaft, GRAVEL, 0.0),
    Block("sopralzo_ovest", [(-15.8, 34.2), (-6.4, 34.2), (-6.4, 31.6), (12.7, 31.6), (12.7, 46.9), (-12.1, 46.9), (-12.1, 44.6), (-15.8, 44.6)], T(371.1), low, GREEN, P),
    Block("sopralzo_nord", [(30, 33.5), (33.6, 33.5), (33.6, 27.2), (45.3, 27.2), (45.3, 40.4), (33.3, 40.4), (33.3, 38.5), (30, 38.5)], T(371.0), low, GREEN, P),
    Block("ingresso", box(-24, 47.2, -14.7, 52.8), T(371.0), low, ROOF, P),
    Block("ala_sud", [(-38.3, 0.2), (-31.1, 0.2), (-31.1, -11.8), (-19.8, -11.8), (-19.8, -5.8), (-23.9, -5.8), (-23.9, 34.8), (-38.3, 34.8)], T(363.0), low, ROOF, P),
    Block("impianti", box(-30.6, 13.5, -26.2, 30.9), 365.7, sheds, (118, 84, 76), 0.0, mat=METAL),
    Block("impianti2", box(-34.0, 16.5, -31.4, 27.5), 365.0, sheds, (226, 228, 226), 0.0, mat=METAL),
    Block("terrazza", [(-19.8, -11.8), (-0.4, -11.8), (-0.4, -24.2), (15.9, -24.2), (15.9, -11.6), (14.9, -11.6), (14.9, 0), (3.3, 0), (3.3, -5.8), (-19.8, -5.8)],
          357.9, terrace, (196, 190, 174), 0.2),
    Block("giardino", [(15.9, -18.2), (41.6, -18.2), (41.6, -11.6), (15.9, -11.6)], 358.9, low, (92, 112, 58), 0.3),
    Block("patio", box(14.9, -11.6, 41.6, 0), 353.3, shaft, (168, 112, 92), 0.0),
    Block("scala_est", box(48.8, 13.8, 56.9, 18.6), T(358.4), low, GREEN, P),
    Block("soccorso", [(19.2, 43.4), (29.5, 43.4), (29.5, 44.0), (42.4, 44.0), (42.4, 56.2), (19.2, 56.2)], T(365.9), low, GRAVEL, P),
    Block("passaggio", box(56.9, 5.5, 78.7, 13.2), T(362.7), low, GRAVEL, P),
    Block("cuore", box(78.6, -14.0, 122.4, 24.8), T(376.8), heart, (216, 214, 206), P),
    Block("deposito", box(61.1, -23.2, 74.9, -20.0), 352.0, shaft, GREEN, 0.3),
]


def equipment(m, d, A):
    """What stands on the roofs."""
    z = T(416.0)
    for x in ((-2.6, 14.6, 2.4, 17.6, [(-1.4, 16.1), (1.2, 16.1)]), (12.4, 14.4, 15.4, 19.4, [(13.9, 16.9)]), (17.2, 11.6, 20.0, 18.0, [(18.6, 13.4), (18.6, 16.2)])):
        ci.chiller(m, d, x[0], x[2], x[1], x[3], z, x[4])
    for u, v in ((-3.2, 19.5), (-0.9, 19.9), (1.4, 19.2), (3.6, 18.9), (5.0, 17.2)):
        d.tube(METAL, [d.F.W(u, v, z), d.F.W(u, v, z + 0.9)], 0.42, (214, 216, 214), k=10)
        ci.disc(d, METAL, u, v, z + 0.9, 0.55, (228, 230, 228), 10)
    for i in range(6):                                       # the row of flues on the shaft
        p = d.F.W(24.9 + i * 0.85, 23.7, 0)[:2]
        d.tube(METAL, [(*p, 419.4), (*p, 421.6)], 0.3, (204, 206, 204), k=8)
    a = d.F.W(29.4, 12.2, 0)[:2]
    m.tube(METAL, [(*a, 419.4), (*a, 427.0)], 0.06, (200, 200, 198), k=6)
    lights = [(z, ((-1.5, 23.5), (4.5, 22.6), (8.3, 9.0), (22, 8.4), (32.5, 9.6), (33.5, 16.2), (36.8, 21.6), (33.0, 21.4))),
              (T(420.1), ((26.0, 13.2), (28.9, 15.0), (26.2, 18.2))),
              (T(367.45), ((-20.5, 6.0), (-20.8, 14.5), (-14.0, 9.5), (-15.6, 0.5), (-12.2, 2.4), (-5.0, 1.6), (-9.0, -2.8), (-20.5, 25.0), (-13.5, 24.0), (-3.5, 40 - 7.0),
                            (44.5, 6.5), (52.0, -8.0), (52.0, 4.0), (45.2, 20.0))),
              (T(371.1), ((-10.5, 40.0), (-2.0, 42.0), (6.5, 39.5), (6.0, 35.0))), (T(371.0), ((37.5, 33.5), (41.5, 31.0)))]
    for zz, pts in lights:
        for u, v in pts:
            ci.skylight(d, u, v, zz)
    for i in range(7):                                       # the garden over the lower floor: skylights in three rows
        for j in range(3):
            ci.skylight(d, 19.0 + i * 3.2, -16.8 + j * 2.1, 358.9, 1.25, 0.5)
    rng = np.random.default_rng(46)
    d.shrub_row([(17.2 + i * 2.05, -12.0 + 0.3 * (i % 2)) for i in range(12)], rng, z=358.8)
    d.shrub_row([(-7.6, 11.0 + i * 1.7) for i in range(12)], rng, r=(0.4, 0.8, 0.4), z=T(408.7))
    d.shrub_row([(-7.0 + i * 1.6, 31.0) for i in range(5)], rng, r=(0.7, 0.4, 0.4), z=T(408.7))
    d.shrub_row([(12.6, -14.5), (13.6, -17.0), (12.9, -19.4), (9.0, -22.6), (6.4, -22.8)], rng, r=(1.3, 1.3, 1.3), z=357.9)
    ci.tent(m, d, 6.6, 11.8, -10.4, -5.2, 357.9)
    ci.tent(m, d, -17.4, -13.4, -11.0, -7.0, 357.9)
    for u, v in ((-8.0, -8.8), (-4.6, -9.4), (3.0, -15.0), (4.8, -18.6), (8.5, -16.4)):    # tables of the café
        d.tube(METAL, [d.F.W(u, v, 357.9), d.F.W(u, v, 358.62)], 0.04, (90, 92, 94), k=5)
        ci.disc(d, METAL, u, v, 358.63, 0.45, (214, 212, 204), 10)
        for a in (0.4, 2.5, 4.6):
            x, y = u + 0.85 * np.cos(a), v + 0.85 * np.sin(a)
            d.box(METAL, x - 0.2, x + 0.2, y - 0.2, y + 0.2, 358.3, 358.35, (120, 60, 50))


class Ospedale:
    F = Frame(*FRAME)
    ZLO, ZHI = 340.0, 432.0

    def outline(self):
        return shapely.union_all([b.poly for b in BLOCKS]).buffer(1.5, join_style="mitre").buffer(0)

    def build(self, A, g):
        ck.build(BLOCKS, self.m, self.d, A, self.F, g, cope=(176, 172, 162), wall_col=CONCRETE, stone=BETON)
        equipment(self.m, self.d, A)
        d, F = self.d, self.F
        # the names, on walls given with their outside on the left: from, to, metres along, height, size, picture
        for a, b, u, z, w, h, cell in (((-8.2, 31.6), (0.3, 31.6), 6.0, 405.3, 4.8, 2.0, "acca"),
                                       ((-24.0, 52.8), (-14.7, 52.8), 4.65, 370.14, 7.6, 0.72, "nome"),
                                       ((-24.0, 34.8), (-24.0, 52.8), 15.2, 370.14, 7.6, 0.72, "nome"),
                                       ((19.2, 56.2), (42.4, 56.2), 11.6, 364.4, 9.0, 0.8, "soccorso")):
            d.F = Frame(tuple(F.W(*a, 0)[:2]), tuple(F.W(*b, 0)[:2]))
            d.picture(CUT, u, 0.0, z, w, h, "+v", A, cell, off=0.06)
        self.emergency(A, F, g)
        self.m.F = d.F = F

    def emergency(self, A, F, g):
        """The door of the emergency ward under its sign: a glazed porch and the roof the ambulances drive under."""
        m, d = self.m, self.d
        m.F = d.F = Frame(tuple(F.W(19.2, 56.2, 0)[:2]), tuple(F.W(42.4, 56.2, 0)[:2]))
        z = g(*m.F.W(11.6, 1.5, 0)[:2])
        m.box(BETON, 7.6, 15.6, 0.0, 0.45, z - 0.8, z + 3.7, CONCRETE, 3.0, skip=("-v", "-z"))
        for i in range(3):
            m.picture(ATLAS, 9.35 + 2.25 * i, 0.45, z + 0.05, 2.2, 3.2, "+v", A, "atrio", off=0.03)
        m.box(BETON, 6.6, 16.6, 0.1, 5.6, z + 4.0, z + 4.35, PALE, 3.0, skip=("-v",))
        for u in (7.2, 16.0):
            m.box(BETON, u - 0.2, u + 0.2, 4.9, 5.3, g(*m.F.W(u, 5.1, 0)[:2]) - 0.8, z + 4.0, CONCRETE, 3.0, skip=("+z", "-z"))


PARTS = [Ospedale, ci.Walk, ci.Pad]


# ------------------------------------------------------------------ pictures
def beton(rng):
    """3 m of raw concrete: the joints of the boards every metre, the holes of the ties, rain marks."""
    n = 512
    small = lambda a, b: np.asarray(Image.fromarray((rng.random((a, b)) * 255).astype(np.uint8)).resize((n, n), Image.BICUBIC), float) - 128
    s = 232 + small(8, 8) * 0.05 + small(4, 40) * 0.06 + rng.normal(0, 4.5, (n, n))
    yy, xx = np.mgrid[0:n, 0:n]
    t = n / 3
    panel = (yy // t).astype(int) * 2 + (xx // (n / 2)).astype(int)
    s += rng.normal(0, 4.0, 8)[panel]
    s = np.where((yy % t < 2.2) | (xx % (n / 2) < 2), s * 0.8, s)
    for i in range(3):
        for j in range(4):
            r = np.hypot(yy - (i + 0.5) * t, xx - (j + 0.5) * n / 4)
            s = np.where(r < 3.2, s * 0.62, s)
    s = np.clip(s, 0, 255)
    return Image.fromarray(np.stack([s, s * 0.992, s * 0.975], -1).astype(np.uint8))


def band(w, h, rng, frame, n, rail=0.0, base=(46, 54, 60), sky=52, curtain=0.35):
    """A window band of n panes; some with a pale curtain; rail: a hand rail at that share of the height."""
    im = kit.glass(w, h, rng, base=base, sky=sky).convert("RGBA")
    d = ImageDraw.Draw(im)
    p = w / n
    for i in range(n):
        if rng.random() < curtain:
            c = int(rng.integers(150, 205))
            d.rectangle([i * p, 0, (i + rng.uniform(0.5, 1)) * p, h * 0.97], fill=(c, c - 4, c - 14))
    if rail:
        d.line([(0, h * (1 - rail)), (w, h * (1 - rail))], fill=(150, 146, 136), width=4)
    for i in range(n + 1):
        d.line([(i * p, 0), (i * p, h)], fill=frame, width=6)
    d.rectangle([0, 0, w - 1, h - 1], outline=frame, width=6)
    return im


def pictures(A, rng):
    A.put("nastro", band(560, 200, rng, FRAMES, 5, 0.3))
    A.put("feritoia", band(520, 215, rng, FRAMES, 5, base=(40, 46, 52), sky=40, curtain=0.2))
    A.put("cuore", band(560, 180, rng, (120, 126, 132), 4, base=(44, 66, 84), sky=66, curtain=0.15))
    A.put("cuore_alto", band(560, 260, rng, (190, 194, 196), 4, base=(56, 78, 92), sky=70, curtain=0.2))
    A.put("atrio", kit.curtain_cell(240, 350, rng, frame=(84, 78, 70), mull=2, trans=0.26, base=(46, 54, 58), sky=34, inside=kit.office_inside))
    no = (0, 0, 0, 0)
    A.put("nome", kit.letters("OSPEDALE CINICO", 1000, 96, no, (52, 54, 58, 255), kit.INTER_BL, 82, spacing=8))
    A.put("soccorso", kit.letters("PRONTO SOCCORSO", 1000, 92, (190, 28, 30, 255), (255, 255, 255, 255), kit.INTER_BL, 66, spacing=6))
    A.put("cuorecentro", kit.letters("CUORECENTRO TICINO", 1300, 128, no, (178, 30, 40, 255), kit.INTER_B, 72, spacing=10))
    im = Image.new("RGBA", (480, 200), no)                   # a blue H beside the name of the owner
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([4, 4, 195, 195], 22, fill=(20, 82, 156, 255))
    kit.ctext(d, (4, 4, 196, 196), "H", kit.font(kit.INTER_BL, 150), (255, 255, 255, 255))
    kit.ctext(d, (206, 40, 480, 160), "EOH", kit.font(kit.INTER_BL, 110), (20, 82, 156, 255))
    A.put("acca", im)
    A.put("regha", kit.letters("REGHA", 360, 100, no, (255, 255, 255, 255), kit.INTER_BL, 88, spacing=6))
    A.put("hb", kit.letters("HB-ZZZ", 360, 64, no, (255, 255, 255, 255), kit.INTER_B, 54, spacing=6))


def textures():
    rng = np.random.default_rng(1980)
    A = tre.packed(rng, pictures)
    f = fc.files(rng)
    f.pop("fiori")
    v = Image.new("RGB", (16, 16), (196, 214, 220))
    return {**f, "beton": beton(rng), "vetro": v}, A


def materials(group, rel):
    t = f"/levels/{LEVEL_NAME}/{rel}/t_{group}_"
    return [m for m in fc.materials(group, rel) if not m["name"].endswith("_fiori")] + [
        bng.material(f"mp_{group}_beton", color_map=t + "beton.png", roughness=0.9, vert_color=True, ground_type="ASPHALT"),
        bng.material(f"mp_{group}_vetro", color_map=t + "vetro.png", base_color=[1.0, 1.0, 1.0, 0.25], roughness=0.05, double_sided=True,
                     detail={"opacityFactor": 0.25}, ground_type="METAL",
                     extra={"translucent": True, "translucentBlendOp": "LerpAlpha", "translucentZWrite": False, "castShadows": False})]


def ospedale_civico_step(root, report=None):
    if not luoghi.places("lugano"):
        print("ospedale_civico: not in this build, nothing done", flush=True)
        return 0
    kit.run_step(GROUP, PARTS, textures, root, report, origin_z=350.0, near=140.0, mats=materials)
    tre.clear_trees(root, no_trees())
    return 0


def no_trees():
    pad = Polygon(ci.PAD).buffer(3.0)
    F = Ospedale.F
    walls = [Polygon([F.W(u, v, 0)[:2] for u, v in p.exterior.coords]).buffer(-0.9) for p in shapely.get_parts(Ospedale().outline())]
    return [*walls, pad, shapely.LineString(ci.WALK).buffer(2.6)]


if __name__ == "__main__":
    sys.exit(ospedale_civico_step(sys.argv[1]))
