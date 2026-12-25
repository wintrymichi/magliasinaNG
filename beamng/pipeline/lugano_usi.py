"""The campus of the university in Lugano (Via Buffi) by hand from free photos (2026-12-25, michi's choice "6").

Photos (draft release foto-lugano-tre, never in git): Wikimedia Commons of the main building, the library, the faculty of
theology; the volumes are the survey's. From the photos: the main building with its basement of small barred windows, the
rusticated ground floor of cream stone with arched windows, the white first floor with a hat over every window and stone
balconies, the row of small windows under the big cornice, the middle bay with the portal, the inscription and two balls,
the stairs; the library, a school of rubble stone with brick arches and the concrete frame with black panels that was put
beside it; theology with its slanted fins of grey stone between strings of concrete. The two buildings of classrooms behind
(one black and all metal, one red) and the laboratories with a glass front follow the published descriptions, no
free photo shows them: their windows are an assumption. The low hall on the west side has its skylights from the ortho.
"""
import numpy as np
from PIL import Image, ImageDraw
from shapely.geometry import Polygon, box
import bng
import case_kit as kit
import facciate as fc
import lugano_riva as riva
import lugano_tre as tre
from breno import Frame
from config import LEVEL_NAME
from facciate import DEPTH, Front, PLASTER, RUST, STONE, arch, rect

METAL, RUBBLE, ATLAS = "mp_kit_metal", "mp_kit_pietrame", "mp_kit_atlas"
CREAM, WHITE, TRIM = (226, 210, 172), (240, 238, 230), (222, 214, 196)
CONCRETE, BRICK, BLACK, RED = (190, 186, 176), (172, 98, 72), (44, 46, 50), (166, 52, 44)
G = 280.8                                                    # the ground before the main building

# the main building, clockwise (the outside on the left)
SOUTH = [((6927.4, 2218.7), (6894.3, 2224.1)), ((6893.4, 2229.2), (6883.8, 2230.8)), ((6881.2, 2227.4), (6839.0, 2234.2)),
         ((6838.2, 2238.3), (6827.8, 2240.0)), ((6825.4, 2235.9), (6792.6, 2241.2))]
NERO = [(6852.7, 2262.0), (6797.7, 2271.5), (6800.1, 2284.7), (6855.0, 2275.2)]
ROSSO = [(6876.6, 2257.9), (6878.9, 2271.3), (6934.0, 2261.8), (6931.7, 2248.5)]
LAB = [(6955.2, 2263.7), (6944.8, 2265.5), (6949.4, 2292.1), (6959.8, 2290.3)]
TEOLOGIA = [(6943.1, 2223.7), (6946.2, 2243.5), (6965.6, 2240.3), (6962.4, 2220.6)]
AULA = [(6761.8, 2244.6), (6750.6, 2246.5), (6755.4, 2273.7), (6766.5, 2271.7)]
ANNEX = ((6799.4, 2331.1), (6792.9, 2293.8))


# ------------------------------------------------------------------ the main building
def main_floors(f, spans, axes, top, balconies=()):
    """The parts `spans` (u0, u1) of a front of the main building, its window axes at the u `axes`."""
    base, first = G + 1.1, G + 6.0
    second = first + (top - 0.9 - first) * 0.58
    cells = "f_uni"
    for u0, u1 in spans:
        us = [u for u in axes if u0 < u < u1]
        f.wall(f.z0, base, tuple(int(c * 0.96) for c in CREAM), STONE, [(rect(u, G + 0.35, 0.9, 0.5), "grata") for u in us], u0=u0, u1=u1)
        lows = [arch(u, base + 0.85, 1.25, 2.75) for u in us]
        f.wall(base, first, CREAM, RUST, [(h, cells) for h in lows], u0=u0, u1=u1)
        highs = [rect(u, first + 1.0, 1.15, 2.1) for u in us]
        small = [rect(u, second + 0.45, 1.0, top - 0.9 - second - 0.85) for u in us]
        f.wall(first, top, WHITE, PLASTER, [(h, cells) for h in highs] + [(h, "f_uni_p") for h in small], u0=u0, u1=u1)
        for h in lows:
            f.surround(h, TRIM, 0.3, 0.06, sill=0.12)
            a, b, c, e = h.bounds
            f.relief(Polygon([((a + c) / 2 - 0.14, e - 0.05), ((a + c) / 2 + 0.14, e - 0.05), ((a + c) / 2 + 0.24, e + 0.5),
                              ((a + c) / 2 - 0.24, e + 0.5)]), DEPTH, DEPTH + 0.14, TRIM)
        for h in small:
            f.surround(h, TRIM, 0.12, 0.05, sill=0.1)
        for i, (u, h) in enumerate(zip(us, highs)):
            own = any(abs(u - x) < 0.1 for x in balconies)
            f.surround(h, TRIM, 0.18, 0.09, sill=0 if own else 0.14, hat="curve")
            if own:
                riva.stone_balcony(f, u, first + 0.95, 2.5, TRIM, out=0.95)
        f.band(base - 0.12, 0.2, 0.09, TRIM, u0, u1)
        f.band(first - 0.16, 0.32, 0.14, TRIM, u0, u1)
        f.band(second - 0.05, 0.12, 0.05, TRIM, u0, u1)
        f.cornice(top - 0.9, 0.9, 0.62, TRIM, u0, u1, dentil=0.85)


def middle(f, A, g, top):
    """The bay of the entrance."""
    m, d, u = f.m, f.d, f.L / 2
    a, b, v = u - 3.9, u + 3.9, 0.85
    door, first = G + 2.1, G + 6.4
    f.wall(f.z0, first, CREAM, RUST, [(arch(u, door, 2.5, 3.55), "portale")], u0=a, u1=b, v=v)
    mid = [(arch(u, first + 0.7, 1.35, 2.7), "f_uni"), (rect(u, first + 5.4, 1.35, 1.9), "f_uni")]
    f.wall(first, top, WHITE, PLASTER, mid, u0=a, u1=b, v=v)
    box_ = lambda mat, u0, u1, v0, v1, z0, z1, col: d.box(mat, u0, u1, v0, v1, z0, z1, col, 2.0, skip=("-v",))
    for s in (-1, 1):                                        # corner stones, the two columns of the portal, the lamps
        for i in range(int((top - 1.0 - first) / 0.45)):
            w = 0.95 if i % 2 else 0.6
            p, q = sorted((u + s * 3.95, u + s * (3.95 - w)))
            box_(STONE, p, q, v, v + 0.07, first + 0.1 + i * 0.45, first + 0.5 + i * 0.45, TRIM)
        x = u + s * 1.95
        box_(STONE, x - 0.4, x + 0.4, v, v + 0.85, G, door + 0.5, TRIM)
        d.tube(STONE, [d.F.W(x, v + 0.42, door + 0.5), d.F.W(x, v + 0.42, first - 0.75)], 0.27, TRIM, k=12)
        box_(STONE, x - 0.36, x + 0.36, v, v + 0.8, first - 0.75, first - 0.5, TRIM)
        f.relief(fc.around(mid[1][0], 0.18), v - 0.01, v + 0.08, TRIM) if s > 0 else None
        f.relief(fc.around(mid[0][0], 0.24), v - 0.01, v + 0.1, TRIM) if s > 0 else None
    f.relief(fc.around(arch(u, door, 2.5, 3.55), 0.32), v - 0.01, v + 0.12, TRIM)
    box_(STONE, u - 2.6, u + 2.6, v, v + 1.15, first - 0.5, first - 0.05, TRIM)
    f.balustrade(u - 2.5, u + 2.5, first - 0.05, 0.95, v + 1.0, TRIM, step=0.3)
    for x in (u - 2.45, u + 2.45):
        d.box(STONE, x - 0.1, x + 0.1, v, v + 1.0, first + 0.78, first + 0.9, TRIM, 2.0)
    for z, h, o in ((top - 0.9, 0.3, 0.16), (top - 0.6, 0.3, 0.32), (top - 0.3, 0.36, 0.72)):
        box_(STONE, a - o, b + o, 0, v + o, z, z + h, TRIM)
    for x in np.linspace(a + 0.4, b - 0.4, 9):
        box_(STONE, x - 0.14, x + 0.14, v, v + 0.6, top - 0.75, top - 0.3, TRIM)
    m.box(STONE, a + 0.35, b - 0.35, -0.9, v - 0.05, top, top + 1.75, TRIM, 2.0, skip=("-z",))
    d.box(STONE, a + 0.2, b - 0.2, -1.0, v + 0.1, top + 1.75, top + 1.95, TRIM, 2.0)
    f.sign("universita", u, top + 0.55, 5.2, 0.75, v=v - 0.05)
    for x in (a + 0.85, b - 0.85):
        box_(STONE, x - 0.45, x + 0.45, -0.7, v + 0.02, top + 1.95, top + 2.35, TRIM)
        d.blob(STONE, d.F.W(x, 0.05, top + 2.8), (0.5, 0.5, 0.52), TRIM, np.random.default_rng(3), k=8)
    tre.stair(m, d, u, 5.4, v + 0.1, door, g, tread=0.36, rise=0.16, col=(184, 182, 176), cheek=0.5, landing=1.8)


def main_front(top, n, centre=False):
    def draw(f, g=lambda x, y: G):
        L = f.L
        if centre:
            side = [L * (i + 0.5) / 11 for i in range(11)]
            axes = [u for u in side if abs(u - L / 2) > 3.9]
            main_floors(f, [(0.0, L / 2 - 3.9), (L / 2 + 3.9, L)], axes, top, balconies=[side[i] for i in (1, 3, 7, 9)])
            middle(f, f.A, g, top)
        else:
            main_floors(f, [(0.0, L)], [L * (i + 0.5) / n for i in range(n)], top)
    return draw


def link(f):
    """The lower pieces between the three blocks."""
    n = 4
    us = [f.L * (i + 0.5) / n for i in range(n)]
    f.wall(f.z0, G + 6.0, CREAM, RUST, [(arch(u, G + 1.6, 1.3, 3.0), "f_uni") for u in us])
    f.wall(G + 6.0, f.z1, WHITE, PLASTER, [])
    for u in us:
        f.surround(arch(u, G + 1.6, 1.3, 3.0), TRIM, 0.24, 0.06)
    f.cornice(G + 5.8, 0.45, 0.25, TRIM)


def upper(f):
    """The floor that looks over the roof of a link."""
    us = [f.L * (i + 0.5) / 4 for i in range(4)]
    h = [rect(u, f.z0 + 1.3, 1.1, 1.9) for u in us]
    f.wall(f.z0, f.z1, WHITE, PLASTER, [(x, "f_uni") for x in h])
    for x in h:
        f.surround(x, TRIM, 0.14, 0.05)
    f.cornice(f.z1 - 0.5, 0.5, 0.3, TRIM)


def main_house():
    P, z = fc.building, G - 1.6
    W = 293.6
    out = [P("AlaEst", *SOUTH[0], z, W, main_front(W, 9)), P("GiuntoEst", *SOUTH[1], z, 288.4, link),
           P("Centro", *SOUTH[2], z, 296.2, main_front(296.2, 11, True)), P("GiuntoOvest", *SOUTH[3], z, 288.0, link),
           P("AlaOvest", *SOUTH[4], z, W, main_front(W, 9)),
           P("TestaOvest", (6792.6, 2241.2), (6795.3, 2258.5), z, W, main_front(W, 5)),
           P("TestaEst", (6930.4, 2236.4), (6927.4, 2218.7), z, W, main_front(W, 5)),
           P("RetroOvest", (6795.3, 2258.5), (6812.2, 2255.7), z, W, main_front(W, 5)),
           P("RetroEst", (6913.4, 2239.2), (6930.4, 2236.4), z, W, main_front(W, 5)),
           P("RetroOvest2", (6817.0, 2254.2), (6827.6, 2252.4), z, 293.3, main_front(293.3, 3)),
           P("RetroGiuntoO", (6827.6, 2252.1), (6841.4, 2249.9), z, 292.3, main_front(292.3, 4)),
           P("RetroCentroO", (6842.0, 2250.9), (6853.2, 2249.1), z, 296.2, main_front(296.2, 3)),
           P("RetroCentroE", (6871.0, 2246.4), (6883.5, 2244.3), z, 296.2, main_front(296.2, 3)),
           P("RetroGiuntoE", (6883.7, 2242.6), (6896.8, 2240.4), z, 293.0, main_front(293.0, 4)),
           P("RetroEst2", (6897.7, 2241.2), (6908.0, 2239.5), z, 293.3, main_front(293.3, 3)),
           P("FiancoE", (6882.0, 2231.9), (6881.2, 2227.4), z, 296.2, main_front(296.2, 1)),
           P("SopraOvest", (6839.9, 2240.8), (6826.7, 2242.9), 288.5, 293.5, upper),
           P("SopraEst", (6895.4, 2231.7), (6882.3, 2233.8), 288.9, 293.5, upper),
           P("InternoOvest", (6825.8, 2241.7), (6825.0, 2236.5), z, W, main_front(W, 1)),
           P("InternoEst", (6895.0, 2224.8), (6895.9, 2230.1), z, W, main_front(W, 1)),
           P("FiancoO", (6839.0, 2234.2), (6839.7, 2239.0), z, 296.2, main_front(296.2, 1))]
    return out


# ------------------------------------------------------------------ the modern buildings
def modern(name, poly, top, side, roof=(150, 150, 146), extra=None, ground=280.2):
    """A flat building made anew: side(f, k, L) draws the front k (clockwise from the first side of poly), its face on the
    line of the survey; the walls meet at the corners when they run from -DEPTH to L + DEPTH."""
    P = [np.asarray(p, float) for p in poly]
    inner = np.array(Polygon(P).buffer(-DEPTH, join_style="mitre").exterior.coords)[:-1]
    P = [min(inner, key=lambda q: np.hypot(*(q - p))) for p in P]      # the same order as the drawing's

    class Modern:
        F = tre.sides(P)[0][0]
        ZLO, ZHI = 270.0, 312.0

        def outline(self):
            return Polygon([tuple(np.ravel(self.F.uv(np.array([*p, 0.0])))) for p in poly]).buffer(1.4, join_style="mitre")

        def build(self, A, g):
            m, d, keep = self.m, self.d, self.F
            for k, (F, L) in enumerate(tre.sides(P)):
                m.F = d.F = F
                side(Front(m, d, A, L, ground - 1.6, top), k, L)
            m.F = d.F = keep
            ring = [tuple(np.ravel(keep.uv(np.array([*p, 0.0])))) for p in poly]
            m.flat_roof(ring, top - 0.4, roof, parapet=0.42, wall_col=(120, 120, 118))
            if extra:
                extra(self, A, g)
    Modern.__name__ = name
    return Modern


def nero_side(f, k, L):
    """Three floors of black sheet and glass, black fins before them."""
    g0, e = 280.2, DEPTH
    H = (f.z1 - 0.5 - g0) / 3
    n = max(2, round((L + 2 * e) / 3.05))
    w = (L + 2 * e) / n
    us = [-e + (i + 0.5) * w for i in range(n)]
    holes = [(rect(u, g0 + H * j + (0.25 if j == 0 and k in (0, 2) else 0.95), w - 0.34, H - (0.7 if j == 0 and k in (0, 2) else 1.4)), "vetro_nero")
             for j in range(3) for u in us]
    f.wall(f.z0, f.z1, BLACK, METAL, holes, u0=-e, u1=L + e)
    for j in range(4):
        z = g0 + H * j - 0.1 if j else g0
        f.d.box(METAL, -e, L + e, 0, e + 0.14, z, z + 0.2, (30, 32, 36), skip=("-v",))
    for i in range(3 * n + 1):
        u = -e + i * w / 3
        f.d.box(METAL, u - 0.025, u + 0.025, e, e + 0.22, g0 + H, f.z1 - 0.4, (58, 60, 66), skip=("-v", "-z", "+z"))


def rosso_side(f, k, L):
    """Three floors of classrooms, four a floor on the long sides: a red wall with wide windows."""
    g0, e = 280.2, DEPTH
    H = (f.z1 - 0.8 - g0) / 3
    long = L > 30
    n = 12 if long else 2
    w = (L + 2 * e) / n
    us = [-e + (i + 0.5) * w for i in range(n)]
    holes = [(rect(u, g0 + H * j + 0.9, w - (0.5 if long else 2.6), H - 1.55), "vetro_rosso") for j in range(3) for u in us]
    f.wall(f.z0, f.z1, RED, STONE, holes, u0=-e, u1=L + e)
    for j in range(1, 4):
        f.d.box(METAL, -e, L + e, 0, e + 0.1, g0 + H * j - 0.12, g0 + H * j + 0.06, (92, 90, 90), skip=("-v",))
    for i in range(5) if long else ():                       # the walls between the classrooms
        u = -e + i * (L + 2 * e) / 4
        u = min(max(u, -e + 0.15), L + e - 0.15)
        f.d.box(STONE, u - 0.15, u + 0.15, e, e + 0.35, g0, f.z1, tuple(int(c * 0.9) for c in RED), 2.0, skip=("-v",))


def lab_side(f, k, L):
    g0, e = 281.8, DEPTH
    H = (f.z1 - 0.6 - g0) / 6
    if L > 20:                                               # the glass fronts
        n = 14
        w = (L + 2 * e) / n
        holes = [(rect(-e + (i + 0.5) * w, g0 + H * j + 0.32, w - 0.08, H - 0.4), "vetro_lab") for j in range(6) for i in range(n)]
        f.wall(f.z0, f.z1, (196, 200, 202), METAL, holes, u0=-e, u1=L + e)
        for j in range(1, 7):
            f.d.box(METAL, -e, L + e, 0, e + 0.16, g0 + H * j - 0.02, g0 + H * j + 0.1, (176, 182, 186), skip=("-v",))
    else:
        holes = [(rect(L / 2, g0 + H * j + 0.8, 2.4, H - 1.2), "vetro_lab") for j in range(6)]
        f.wall(f.z0, f.z1, CONCRETE, STONE, holes, u0=-e, u1=L + e)


def teologia_side(f, k, L):
    """Ground floor of glass on a foot of concrete, three floors of slanted stone fins."""
    m, d, A, e = f.m, f.d, f.A, DEPTH
    g0 = 280.7
    a, b = -e, L + e
    m.box(STONE, a, b, -0.4, e, f.z0, g0 + 0.95, CONCRETE, 2.0, skip=("-v", "-z"))
    n = 9
    m.curtain(A, "vetro_teo_t", 0, L, g0 + 0.95, g0 + 3.55, 0.0, "+v", bay=(b - a) / n)
    H = (f.z1 - 0.2 - g0 - 3.95) / 3
    for j in range(4):
        z = g0 + 3.55 + H * j
        m.box(STONE, a - 0.12, b + 0.12, -0.5, e + 0.12, z, z + 0.4, CONCRETE, 2.0, skip=("-v",))
    n = 16
    for j in range(3):
        z0, z1 = g0 + 3.95 + H * j, g0 + 3.55 + H * (j + 1)
        m.curtain(A, "vetro_teo", 0, L, z0, z1, 0.0, "+v", bay=L / n)
        for i in range(n + 1):
            u = a + 0.15 + i * (b - a - 0.3) / n
            s = 0.17 if (i + j) % 2 else -0.17
            P = [(u - 0.12, 0.0), (u + 0.12, 0.0), (u + 0.12 + s, e), (u - 0.12 + s, e)] if 0 < i < n else \
                [(u - 0.14, 0.0), (u + 0.14, 0.0), (u + 0.14, e), (u - 0.14, e)]
            m.prism(STONE, P, z0, z1, (166, 174, 180), 2.0, top=False)
    if k == 0:                                               # towards the campus: the door, the name, the statue
        d.box(STONE, L * 0.31 - 1.4, L * 0.31 + 1.4, e, e + 2.6, g0 - 0.6, g0 + 0.12, (176, 174, 168), 2.0)
        m.picture(ATLAS, L * 0.31, e, g0 + 0.12, 2.3, 2.9, "+v", A, "porta_teo", off=0.03)
        f.sign("teologia", L * 0.31 + 3.2, g0 + 0.35, 2.6, 0.42, v=e - 0.03)
        f.figure(L * 0.68, e + 2.8, g0 - 0.2, 2.9)


def aula_side(f, k, L):
    e, g0 = DEPTH, 280.2
    holes = [(rect(L / 2, g0 + 1.9, L - 1.6, 1.0), "vetro_basso")] if L > 20 else [(rect(L / 2, g0 + 0.1, 5.4, 2.7), "vetro_teo_t")]
    f.wall(f.z0, f.z1, CONCRETE, STONE, holes, u0=-e, u1=L + e)


def aula_roof(b, A, g):
    u, v = b.F.uv(np.array([[*p, 0.0] for p in AULA]))
    (u0, u1), (v0, v1) = (u.min(), u.max()), (v.min(), v.max())
    long_u = u1 - u0 > v1 - v0
    for i in range(6):
        t = (i + 0.5) / 6
        c = (u0 + (u1 - u0) * t, (v0 + v1) / 2) if long_u else ((u0 + u1) / 2, v0 + (v1 - v0) * t)
        w, h = (1.1, 3.0) if long_u else (3.0, 1.1)
        b.m.box(METAL, c[0] - w, c[0] + w, c[1] - h, c[1] + h, 283.6, 284.6, (150, 154, 156), skip=("-z",))
        b.d.box("mp_kit_pv", c[0] - w + 0.2, c[0] + w - 0.2, c[1] - h + 0.2, c[1] + h - 0.2, 284.55, 284.66, (255, 255, 255), 3.0)


# ------------------------------------------------------------------ the library
def school(axes, blind):
    """The old school: rubble stone, brick round the arches; blind: axes walled up with brick."""
    def draw(f):
        g0, e = 280.5, DEPTH
        us = [f.L * (i + 0.5) / axes for i in range(axes)]
        half = (293.7 - g0) * 0.5
        shapes, holes = [], []
        for j, (z, h) in enumerate(((g0 + 1.4, 3.3), (g0 + half + 1.35, 3.0))):
            for i, u in enumerate(us):
                a = arch(u, z, 1.25, h)
                shapes.append(a)
                if i not in blind:
                    holes.append((a, "f_scuola"))
                else:
                    f.plate(f.d, "mp_kit_mattoni", a, e + 0.02, (255, 255, 255), 1.6)
        slots = [(rect(u, 292.7, 1.1, 0.28), "grata") for u in us]
        f.wall(f.z0, f.z1, (255, 255, 255), RUBBLE, holes + slots, tile=3.0)
        for a in shapes:
            f.relief(fc.around(a, 0.3), e - 0.01, e + 0.05, BRICK, mat="mp_kit_mattoni", tile=1.6)
            u0, z0, u1, _ = a.bounds
            f.d.box(STONE, u0 - 0.2, u1 + 0.2, e, e + 0.14, z0 - 0.14, z0, (196, 184, 164), 2.0, skip=("-v",))
        for z in (g0 + 0.8, g0 + half, g0 + half + 0.9):
            f.d.box("mp_kit_mattoni", 0, f.L, 0, e + 0.08, z, z + 0.22, (255, 255, 255), 1.6, skip=("-v",))
        for u, s in ((0.0, 1), (f.L, -1)):
            for i in range(int((f.z1 - 0.5 - g0) / 0.42)):
                p, q = sorted((u, u + s * (0.75 if i % 2 else 0.45)))
                f.d.box("mp_kit_mattoni", p, q, 0, e + 0.05, g0 + i * 0.42, g0 + (i + 1) * 0.42 - 0.02, (255, 255, 255), 1.6, skip=("-v",))
        f.cornice(f.z1 - 0.45, 0.45, 0.4, (150, 128, 104))
    return draw


class Annex:
    """The concrete frame with black panels along the old school."""
    F = Frame(*ANNEX)
    ZLO, ZHI = 270.0, 300.0
    L, D, BAYS = 37.86, 4.6, 14

    def outline(self):
        return box(-0.6, -self.D - 0.35, self.L + 1.2, 1.5)

    def build(self, A, g):
        m, d, L, D = self.m, self.d, self.L, self.D
        g0, top = 280.4, 292.6
        lo, H = g0 + 3.1, (top - g0 - 3.1) / 3
        m.box(STONE, 0, L, -D, 0, g0 - 1.8, g0 + 0.12, CONCRETE, 2.0, skip=("-z",))
        m.box(METAL, 0.05, L - 0.05, -D + 0.12, -0.3, lo, top - 0.1, BLACK)
        m.box(METAL, 0.05, L - 0.05, -D + 0.12, -D + 0.3, g0 + 0.12, lo, (52, 60, 66), skip=("-z", "+z"))
        w = L / self.BAYS
        for i in range(self.BAYS + 1):
            u = min(max(i * w, 0.13), L - 0.13)
            m.box(STONE, u - 0.13, u + 0.13, -D, 0.1, g0, top + 0.75, CONCRETE, 2.0, skip=("-z",))
        for i in range(self.BAYS):
            for j in range(3):
                for v, face in ((-0.3, "+v"), (-D + 0.12, "-v")):
                    d.picture(ATLAS, (i + 0.5) * w, v, lo + H * j + 0.08, w - 0.34, H - 0.16, face, A, "pannello", off=0.03)
                d.box(STONE, i * w + 0.13, (i + 1) * w - 0.13, -0.3, -0.02, lo + H * j - 0.12, lo + H * j + 0.06, CONCRETE, 2.0, skip=("-v",))
        for u, s, face in ((0.0, -1, "-u"), (L, 1, "+u")):   # the two ends: a frame with three louvres
            for v0, v1 in ((-D, -D + 0.75), (-0.75, 0.1)):
                m.box(STONE, *sorted((u, u + s * 0.35)), v0, v1, g0 - 1, top + (0.75 if v1 > 0 else 0.1), CONCRETE, 2.0, skip=("-z",))
            for j in range(4):
                z = lo + H * j
                m.box(STONE, *sorted((u, u + s * 0.3)), -D + 0.75, -0.75, z - 0.3, z, CONCRETE, 2.0)
                if j < 3:
                    d.picture(ATLAS, u + s * 0.05, -D / 2, z, D - 1.5, H - 0.3, face, A, "lamelle", off=0.02)
        d.picture("mp_kit_cut", L + 0.35, -D + 0.37, g0 + 0.4, 0.5, 4.6, "+u", A, "biblioteca", off=0.03)
        for k in range(6):                                   # the slabs of the path up to the door
            d.box(STONE, L + 0.9 + k * 1.15, L + 1.8 + k * 1.15, -3.6 - k * 0.5, -1.0 - k * 0.5, g0 - 0.6, g0 + 0.1 - k * 0.04, (196, 194, 188), 2.0)


class Totem(riva.Extra):
    """The dark pillar with the name before the stairs."""
    F = Frame((6853.0, 2222.0), (6843.0, 2223.6))

    def build(self, A, g):
        z = g(*self.F.W(0, 0, 0)[:2])
        self.m.box(METAL, -0.5, 0.5, -0.12, 0.12, z - 0.2, z + 2.9, (36, 38, 44), skip=("-z",))
        for face in ("+v", "-v"):
            self.d.picture(ATLAS, 0, 0.12 if face == "+v" else -0.12, z + 0.1, 0.96, 2.75, face, A, "totem", off=0.01)


MAIN = main_house()
SCHOOL = [fc.building("ScuolaOvest", (6759.3, 2299.0), (6765.8, 2337.5), 279.0, 293.8, school(13, (1, 6, 11))),
          fc.building("ScuolaNord", (6765.8, 2337.5), (6793.8, 2332.7), 279.0, 293.8, school(9, (0, 8))),
          fc.building("ScuolaSud", (6787.1, 2294.2), (6759.3, 2299.0), 279.0, 293.8, school(9, (0, 2, 7))),
          fc.building("ScuolaLatoS", (6789.1, 2305.0), (6787.1, 2294.2), 279.0, 293.8, school(3, ())),
          fc.building("ScuolaLatoN", (6793.8, 2332.7), (6792.0, 2321.8), 279.0, 293.8, school(3, ()))]
MODERN = [modern("Nero", NERO, 294.6, nero_side, (70, 72, 74)), modern("Rosso", ROSSO, 294.4, rosso_side),
          modern("Laboratori", LAB, 304.5, lab_side, ground=281.0), modern("Teologia", TEOLOGIA, 294.4, teologia_side),
          modern("AulaBassa", AULA, 284.0, aula_side, extra=aula_roof)]
PARTS = MAIN + SCHOOL + MODERN + [Annex, Totem]


# ------------------------------------------------------------------ pictures
def rubble(rng):
    """3 m of rubble stone: flat stones of brown, grey and ochre in light mortar."""
    n = 512
    im = Image.new("RGB", (n, n), (182, 170, 148))
    d = ImageDraw.Draw(im)
    tones = ((128, 104, 78), (148, 124, 94), (112, 104, 94), (164, 146, 118), (138, 116, 100), (98, 88, 76), (176, 164, 142))
    y = 0
    while y < n:
        h = int(rng.integers(16, 30))
        x = -int(rng.integers(0, 40))
        while x < n:
            w = int(rng.integers(22, 74))
            c = np.array(tones[int(rng.integers(0, len(tones)))]) + rng.normal(0, 7, 3)
            c = tuple(int(q) for q in np.clip(c, 0, 255))
            j = lambda k=3: int(rng.integers(0, k + 1))
            for ox in (0, n) if x < 0 else (0, -n) if x + w > n else (0,):
                for oy in (0, -n) if y + h > n else (0,):
                    a, b, e, f = x + ox + 2, y + oy + 2, x + ox + w - 2, y + oy + h - 2
                    s = j(4)
                    d.polygon([(a + s, b), (e - s, b + s // 2), (e, b + h // 2), (e - s, f), (a + s // 2, f), (a, b + h // 2)], fill=c)
            x += w
        y += h
    a = np.asarray(im, float) + rng.normal(0, 7, (n, n, 1))
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def bricks(rng):
    """1.6 m of red brick."""
    n = 256
    yy, xx = np.mgrid[0:n, 0:n]
    row = yy // 11
    x = (xx + (row % 2) * 20) % 40
    tone = rng.normal(0, 13, (24, 8))[row, ((xx + (row % 2) * 20) // 40) % 8]
    im = np.array((168, 92, 68), float) + tone[..., None] + rng.normal(0, 5, (n, n, 1))
    im = np.where(((yy % 11 < 2) | (x < 2))[..., None], (176, 160, 140), im)
    return Image.fromarray(np.clip(im, 0, 255).astype(np.uint8))


def pictures(A, rng):
    A.put("f_uni", fc.window(125, 270, rng, frame=(232, 232, 226), bars=3, sky=80))
    A.put("f_uni_p", fc.window(115, 160, rng, frame=(232, 232, 226), bars=2, sky=80))
    A.put("f_scuola", fc.window(125, 330, rng, frame=(44, 44, 46), bars=2, sky=74, curtain=False))
    im = kit.glass(100, 60, rng, base=(34, 38, 42), sky=14).convert("RGBA")
    d = ImageDraw.Draw(im)
    for x in range(4, 100, 12):
        d.line([(x, 0), (x, 60)], fill=(150, 150, 146), width=3)
    A.put("grata", im)
    im = Image.new("RGBA", (250, 355), (34, 36, 40, 255))    # the portal: a fanlight, a dark door with squares
    d = ImageDraw.Draw(im)
    d.pieslice([12, 10, 238, 236], 180, 360, fill=(96, 112, 124))
    d.ellipse([85, 34, 165, 114], outline=(34, 36, 40), width=8)
    d.rectangle([0, 124, 250, 136], fill=(74, 76, 80))
    for i in range(4):
        for j in range(4):
            d.rectangle([22 + i * 54, 150 + j * 50, 60 + i * 54, 186 + j * 50], outline=(92, 94, 98), width=4)
    d.line([(125, 136), (125, 355)], fill=(12, 12, 14), width=4)
    A.put("portale", im)
    A.put("vetro_nero", kit.curtain_cell(270, 300, rng, frame=(30, 32, 36), mull=2, base=(40, 48, 56), sky=40, inside=kit.office_inside))
    A.put("vetro_rosso", kit.curtain_cell(420, 280, rng, frame=(70, 70, 72), mull=3, trans=0.22, base=(56, 70, 82), sky=54, inside=kit.office_inside))
    A.put("vetro_lab", kit.curtain_cell(190, 300, rng, frame=(170, 176, 180), mull=1, trans=0.3, base=(60, 86, 98), sky=60))
    A.put("vetro_teo", kit.curtain_cell(125, 300, rng, frame=(56, 58, 62), mull=1, trans=0.78, base=(52, 66, 82), sky=66))
    A.put("vetro_teo_t", kit.curtain_cell(230, 260, rng, frame=(196, 198, 198), mull=2, base=(58, 72, 74), sky=40, inside=kit.office_inside))
    A.put("porta_teo", kit.curtain_cell(230, 290, rng, frame=(190, 194, 196), mull=2, trans=0.18, base=(60, 74, 78), sky=44))
    A.put("vetro_basso", kit.curtain_cell(1000, 40, rng, frame=(70, 74, 78), mull=14, base=(54, 66, 76), sky=46))
    im = kit.glass(236, 290, rng, base=(26, 30, 36), sky=34).convert("RGBA")
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 235, 289], outline=(20, 20, 22), width=8)
    d.rectangle([20, 22, 215, 267], outline=(96, 124, 148), width=5)
    for x in (96, 128):
        d.rectangle([x, 122, x + 12, 164], fill=(206, 214, 218))
    A.put("pannello", im)
    im = Image.new("RGBA", (310, 280), (30, 31, 34, 255))
    d = ImageDraw.Draw(im)
    for y in range(0, 280, 9):
        d.line([(0, y), (310, y)], fill=(62, 64, 68), width=3)
    A.put("lamelle", im)
    no = (0, 0, 0, 0)
    A.put("universita", kit.letters("UNIVERSITÀ", 720, 104, no, (120, 112, 98, 255), kit.SERIF, 92, spacing=14))
    A.put("teologia", kit.letters("TEOLOGIA", 440, 72, no, (84, 88, 92, 255), kit.INTER_B, 62, spacing=8))
    A.put("biblioteca", kit.letters("BIBLIOTECA", 640, 70, no, (44, 46, 50, 255), kit.INTER_BL, 66, spacing=12).rotate(90, expand=True))
    im = Image.new("RGBA", (200, 570), (30, 32, 38, 255))
    d = ImageDraw.Draw(im)
    for i, s in enumerate(("Università", "della Lugana", "", "Biblioteca", "Aule rosse", "Aule nere", "Teologia", "Laboratori")):
        d.text((16, 30 + i * 46), s, font=kit.font(kit.INTER_B, 26), fill=(240, 240, 240) if i < 2 else (206, 190, 120))
    A.put("totem", im)


def textures():
    rng = np.random.default_rng(1996)
    A = tre.atlas(rng, pictures)
    f = fc.files(rng)
    f.pop("fiori")
    return {**f, "pietrame": rubble(rng), "mattoni": bricks(rng)}, A


def materials(group, rel):
    t = f"/levels/{LEVEL_NAME}/{rel}/t_{group}_"
    return [m for m in fc.materials(group, rel) if not m["name"].endswith("_fiori")] + [
        bng.material(f"mp_{group}_{k}", color_map=t + k + ".png", roughness=0.92, vert_color=True, ground_type="ASPHALT")
        for k in ("pietrame", "mattoni")]


def no_trees():
    F, L = MAIN[2].F, 42.7
    walk = Polygon([F.W(*p, 0)[:2] for p in ((L / 2 - 4, 0), (L / 2 + 4, 0), (L / 2 + 4, 11), (L / 2 - 4, 11))])
    fronts = [Polygon([b.F.W(*p, 0)[:2] for p in ((0, -3), (b.outline().bounds[2], -3), (b.outline().bounds[2], 1.8), (0, 1.8))]) for b in (B() for B in MAIN + SCHOOL)]
    return [walk, *fronts, *[tre.area_of(B(), -0.6) for B in MODERN], tre.area_of(Annex())]


def usi_step(root, report=None):
    return kit.run_step("lugano_usi", PARTS, textures, root, report, origin_z=280.0, near=90.0, mats=materials)
