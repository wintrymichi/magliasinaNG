"""The technical school (Centro professionale tecnico, Via alla Morettina 3, built 1999-2001) by hand, with its square.

From the survey and the aerial photo: the L of five storeys (one below the street, in a dug court round the north and
east sides) on a grid of 10.4 m, the triangular hall between the wings with its glazed front at 45 degrees to them, the
footbridge from the square to its door in the middle of that front, the terrace with the tables under it, two glazed
bays in the corners of the wings, the white coping one metre wide, the quarter-round roof light over the stair, and the
low workshop wing with its light membrane roof. NOT from a source, for want of a free photo of the facades: how the
windows are divided and the colour of the walls below the coping (docs/cpt_locarno_foto.md).
"""
import math

import cadenazzo_kit as k
import case_kit as ck
import cpt_kit as c
import da_renato as dr
import numpy as np
import stazioni_kit as sk
from case_kit import INTER_B, PLASTER
from PIL import Image, ImageDraw
from shapely.geometry import Polygon, box
from stazioni_kit import METAL, Side, pl

F = c.frame((262.6, 155.0), (262.6 + 0.91397, 155.0 - 0.40577))
WHITE_W, GREY_W = (240, 239, 234), (204, 206, 206)
ALU = (190, 194, 198)
FLOORS = (197.4, 200.95, 204.65, 208.35, 212.05)
ROOF = 215.7
SILL, WIN = 0.95, 1.95
# the L, counterclockwise from its south-east corner
MAIN = [(0, 0), (0, 51), (-10.5, 51), (-10.5, 41), (-17.8, 41), (-17.8, 23.5), (-19.3, 22), (-36.4, 22), (-36.4, 15), (-46.5, 15), (-46.5, 4.6), (-10.5, 4.6), (-10.5, 0)]
# the hall between the wings
HALL = [(-17.8, 41), (-21.3, 41), (-21.3, 40.2), (-35.6, 25.7), (-36.4, 25.7), (-36.4, 22), (-19.3, 22), (-17.8, 23.5)]
LOW = [(-46.5, 4.6), (-46.4, -34.7), (-37.7, -34.7), (-37.7, -37), (-27.8, -37), (-27.8, -35.3), (-20.3, -35.3), (-20.3, 4.6)]
FRONT = Side((-21.3, 40.2), (-35.6, 25.7))
# the square before the hall, from the photo (counted from cpt_kit.BASE)
SQUARE = [(240.6, 200.7), (254.3, 205.7), (250.6, 216.3), (235.4, 211.4)]
STRIP = ["n0", "n1", "n2", "n0", "n3", "n1", "n4"]


def uv(p):
    q = F.uv(np.array([[c.BASE[0] + p[0], c.BASE[1] + p[1], 0.0]]))
    return float(q[0][0]), float(q[1][0])


def ribbon(m, d, A, s, floors, groups, z0, z1, col=WHITE_W, extra=(), h=WIN, sill=SILL, s0=0.0):
    """A white wall with a strip window a floor: groups [(from, number of panes of 2.6 m)]; extra: [(hole, cell, n, rows)]."""
    H = [(box(a, f + sill, a + n * 2.6, f + sill + h), n) for f in floors for a, n in groups]
    H = [(g, n) for g, n in H if not any(g.intersects(e[0]) for e in extra)]
    c.wall(m, s, z0, z1, col, [g for g, _ in H] + [e[0] for e in extra], s0=s0, reveal_col=(214, 214, 210))
    for i, (g, n) in enumerate(H):
        c.panes(m, A, s, g, lambda x, y, i=i: STRIP[(x * 2 + i * 3 + int(s.L)) % len(STRIP)], n)
        c.bars(d, s, g, n, col=ALU)
        s.box(d, g.bounds[0] - 0.04, g.bounds[2] + 0.04, g.bounds[1] - 0.06, g.bounds[1], ALU, 0.07, -0.2, METAL)
    for g, cell, n, rows in extra:
        c.panes(m, A, s, g, [cell], n, rows=rows)
        c.bars(d, s, g, n, rows, col=ALU)
    for f in FLOORS[1:]:
        if z0 + 0.5 < f < z1 - 0.5:                      # the joint between the rows of slabs
            g = box(s0, f - 0.22, s.L, f - 0.19)
            for e in extra:
                g = g.difference(e[0])
            s.panel(d, PLASTER, g, pl((176, 176, 172)), 0.008)


def bay(m, d, A, u0, u1, v0, v1, z0, z1, sides_):
    """A glazed stair bay before a wall: glass from the ground to a glass roof."""
    P = k.ccw([(u0, v0), (u1, v0), (u1, v1), (u0, v1)])
    for i, s in enumerate(c.sides(P)):
        if tuple(np.round(s.n).astype(int)) not in sides_:
            continue
        g = box(0, z0, s.L, z1)
        n, rows = max(1, round(s.L / 1.4)), 10
        c.panes(m, A, s, g, ["scala0", "scala1"], n, o=0.0, rows=rows)
        c.bars(d, s, g, n, rows, col=(168, 176, 180), o0=0.0, o1=0.06, w=0.06)
    m.poly_flat(METAL, P, z1, True, (142, 166, 170))
    for x in np.linspace(0, 1, 5):
        if u1 - u0 > v1 - v0:
            d.box(METAL, u0 + (u1 - u0 - 0.06) * x, u0 + (u1 - u0 - 0.06) * x + 0.06, v0, v1, z1, z1 + 0.05, (196, 206, 208), skip=("-z",))
        else:
            d.box(METAL, u0, u1, v0 + (v1 - v0 - 0.06) * x, v0 + (v1 - v0 - 0.06) * x + 0.06, z1, z1 + 0.05, (196, 206, 208), skip=("-z",))


def scuola(m, d, A, z):
    S = c.sides(MAIN)
    lo = 195.6
    up = FLOORS[1:]
    # the east side over the service court: the storey below the street is open to it
    g4 = [(1.88 + i * 12.28, 4) for i in range(4)]
    doors = [(box(a, 197.4, a + 3.4, 200.2), "portone", 1, 1) for a in (3.0, 9.0, 27.0)]
    wins = [(box(a, 198.4, a + 5.2, 200.1), "n0", 2, 1) for a in (15.0, 34.0, 42.5)]
    ribbon(m, d, A, S[0], up, g4, lo, ROOF, extra=doors + wins)
    # the narrow ends: a slot of glass the height of the house at the end of the corridor
    slot = lambda L, a=None, z0=201.0: (box((a or L / 2) - 0.9, z0, (a or L / 2) + 0.9, 215.0), "scala0", 1, 8)
    ribbon(m, d, A, S[1], FLOORS, [(6.4, 1)], lo, ROOF, extra=[slot(10.5, 3.2, 197.6)])
    ribbon(m, d, A, S[2], FLOORS, [(1.1, 3)], lo, ROOF)
    ribbon(m, d, A, S[3], (), (), lo, ROOF)
    ribbon(m, d, A, S[4], FLOORS[4:], [(0.95, 6)], 211.0, ROOF, h=1.7)
    ribbon(m, d, A, S[5], (), (), 211.0, ROOF)
    ribbon(m, d, A, S[6], FLOORS[4:], [(0.75, 6)], 211.0, ROOF, h=1.7)
    ribbon(m, d, A, S[7], (), (), lo, ROOF)
    ribbon(m, d, A, S[8], up, [(1.15, 3)], lo, ROOF)
    ribbon(m, d, A, S[9], (), (), lo, ROOF, extra=[slot(10.4)])
    # the south wall: over the roof of the workshops, and down to the ground in the court
    s = S[10]
    a = 26.3
    H = [(1.2, 4), (12.9, 4)]
    g = [(box(x, f + SILL, x + n * 2.6, f + SILL + WIN), n) for f in FLOORS[3:] for x, n in H + [(25.2, 4)]] + \
        [(box(27.4, f + SILL, 35.2, f + SILL + WIN), 3) for f in FLOORS[1:3]]
    c.wall(m, s, 208.0, ROOF, WHITE_W, [x for x, _ in g if x.bounds[1] > 208], reveal_col=(214, 214, 210))
    c.wall(m, s, lo, 208.0, WHITE_W, [x for x, _ in g if x.bounds[1] < 208], s0=a, reveal_col=(214, 214, 210))
    for i, (x, n) in enumerate(g):
        c.panes(m, A, s, x, lambda q, _, i=i: STRIP[(q * 2 + i * 3) % len(STRIP)], n)
        c.bars(d, s, x, n, col=ALU)
    ribbon(m, d, A, S[11], (), (), lo, ROOF)
    ribbon(m, d, A, S[12], up, [(6.6, 1)], lo, ROOF, extra=[slot(10.5, 3.4)])
    # the roof: gravel, the white coping, what stands on it
    m.poly_flat("mp_kit_gravel", MAIN, ROOF, True, (232, 226, 214), 3.0)
    c.coping(m, MAIN, ROOF, 0.55, 1.0, 0.06, (248, 248, 246))
    m.box(PLASTER, -34.2, -30.6, 13.6, 18.4, ROOF, 217.8, pl((196, 194, 188)), 4.0, skip=("-z",))
    for (u, v, w, L) in ((-25.6, 18.2, 0.9, 5.0), (-14.1, 29.8, 5.0, 0.9)):
        c.skylight(m, d, u, v, ROOF, w, L, 0.5)
    for u, v in ((-38.4, 9.6), (-28.2, 9.0), (-22.0, 11.5), (-7.6, 14.6), (-9.0, 33.0)):
        m.box(METAL, u - 0.5, u + 0.5, v - 0.4, v + 0.4, ROOF, ROOF + 0.45, (206, 204, 196), skip=("-z",))
    for i in range(3):
        m.tube(METAL, [m.F.W(-18.4 + i * 0.9, 12.6, ROOF + 0.45), m.F.W(-18.4 + i * 0.9, 14.6, ROOF + 0.45)], 0.32, (186, 190, 194), 8)
    m.box(METAL, -9.3, -8.2, 3.5, 13.5, ROOF, ROOF + 0.9, (190, 194, 198), skip=("-z",))
    lucernario(m, d, -11.7, 16.4)
    bay(m, d, A, -38.0, -36.4, 15.0, 21.4, 196.5, 215.75, {(-1, 0), (0, 1)})
    bay(m, d, A, -17.2, -11.5, 41.0, 42.6, 196.5, 215.75, {(-1, 0), (0, 1), (1, 0)})
    hall(m, d, A)
    officine(m, d, A)
    piazza(m, d, A, z)


def lucernario(m, d, u, v, r=4.7, n=6):
    """The quarter-round roof light over the stair: a low glass cone, its point at (u, v), from west to north."""
    t = np.linspace(math.pi / 2, math.pi, n + 1)
    p = [(u + r * math.cos(x), v + r * math.sin(x)) for x in t]
    m.ring(METAL, [(u, v), *p], ROOF, ROOF + 0.55, (222, 224, 224))
    top = (u, v, ROOF + 2.0)
    for a, b in zip(p[:-1], p[1:]):
        c.slant(m, METAL, [(*a, ROOF + 0.55), (*b, ROOF + 0.55), top], (74, 92, 104))
    for q in (p[0], p[-1]):
        w = [m.F.W(u, v, ROOF + 0.55), m.F.W(*q, ROOF + 0.55), m.F.W(*top)]
        nn = np.cross(w[1] - w[0], w[2] - w[0])
        for sg in (1, -1):
            m.tri(METAL, w, sg * nn, [(0, 0)] * 3, (74, 92, 104))
    for q in p:
        d.tube(METAL, [m.F.W(*q, ROOF + 0.58), m.F.W(u, v, ROOF + 2.04)], 0.05, (232, 234, 234), 5)
    for f in (0.36, 0.7, 1.0):
        e = [m.F.W(u + (x - u) * f, v + (y - v) * f, ROOF + 2.04 - 1.45 * f) for x, y in p]
        d.tube(METAL, e, 0.045, (232, 234, 234), 5)


def hall(m, d, A):
    """The triangular hall: its glazed front, the door in the middle of it, the curved canopy, the flat roof."""
    S = c.sides(HALL)
    top = 212.05
    for i in (0, 1, 3, 4):
        c.wall(m, S[i], 195.6, top, WHITE_W, [])
    s = FRONT
    zs = (197.45, 200.95, 204.65, 208.35, 211.75)
    n = 7
    w = s.L / n
    c.wall(m, s, 195.6, top, WHITE_W, [box(0.02, zs[0], s.L - 0.02, zs[-1])], reveal=0.1)
    for j, (a, b) in enumerate(zip(zs[:-1], zs[1:])):
        for i in range(n):
            cell = "ingresso" if (i, j) == (3, 1) else ("mensa" if j == 0 else f"hall{(i * 2 + j) % 3}")
            s.fill(m, A, cell, box(i * w, a, (i + 1) * w, b), -0.1)
    # the white steel frame that stands before the glass
    for i in range(n + 1):
        x = min(max(i * w, 0.08), s.L - 0.08)
        s.box(m, x - 0.08, x + 0.08, 197.4, 212.3, (228, 230, 230), 0.5, 0.36, METAL)
        for q in zs[1:]:
            s.box(d, x - 0.03, x + 0.03, q - 0.1, q, (206, 208, 208), 0.36, -0.1, METAL)
    for q in zs[1:]:
        s.box(d, 0, s.L, q - 0.16, q + 0.02, (228, 230, 230), 0.5, 0.38, METAL)
        s.box(d, 0, s.L, q - 0.2, q + 0.06, (196, 200, 202), -0.02, -0.1, METAL)
    # the canopy over the door, bent in plan as the photo shows it
    t = np.linspace(-1, 1, 13)
    e = [(s.L / 2 + 5.0 * x, 0.5 + 1.9 * (0.5 + 0.5 * math.cos(math.pi * x)) ** 0.8) for x in t]
    for (x0, o0), (x1, o1) in zip(e[:-1], e[1:]):
        for zz, up in ((204.02, 1), (203.9, -1)):
            c.slant(m, METAL, [s.P(x0, zz, 0.45), s.P(x1, zz, 0.45), s.P(x1, zz, o1), s.P(x0, zz, o0)], (186, 202, 206) if up > 0 else (206, 212, 212), up=up)
        Side(s.uv(x0, o0), s.uv(x1, o1)).box(m, 0, math.hypot(x1 - x0, o1 - o0), 203.86, 204.08, (232, 234, 234), 0.03, 0.0, METAL)
    for x in (-3.4, 3.4):
        d.tube(METAL, [m.F.W(*s.P(s.L / 2 + x, 204.0, 1.1)), m.F.W(*s.P(s.L / 2 + x, 206.6, 0.45))], 0.03, (206, 208, 208), 5)
    k.letters3d(d, A, s, s.L / 2, 211.98, 9.6, 0.72, "cpt", 0.56)
    # the roof with its two walkways and roof lights
    m.poly_flat("mp_kit_gravel", HALL, top, True, (222, 212, 194), 3.0)
    P = HALL[:6]
    q = Polygon(HALL)
    rim = q.difference(q.buffer(-0.55, join_style="mitre")).difference(Polygon(MAIN).buffer(0.6))
    for g in getattr(rim, "geoms", [rim]):
        if g.geom_type == "Polygon" and g.area > 0.3:
            m.prism(PLASTER, np.array(g.exterior.coords)[:-1], top, top + 0.75, pl((246, 246, 244)), 4.0)
    for a in (8.4, 11.9):
        p0, p1 = s.uv(a, -0.6), s.uv(a, -11.4 if a < 10 else -10.8)
        r = Side(p0, p1)
        r.box(m, 0, r.L, top, top + 0.75, pl((230, 230, 226)), 0.5, -0.5)
        m.poly_flat(PLASTER, k.ccw([r.uv(0, 0.5), r.uv(r.L, 0.5), r.uv(r.L, -0.5), r.uv(0, -0.5)]), top + 0.75, True, pl((236, 236, 232)), 4.0)
        Side(p1, p0).panel(m, PLASTER, box(0, top, r.L, top + 0.75), pl((226, 226, 222)), 0.5)
    for x, o in ((4.0, -3.0), (6.4, -3.6), (13.6, -3.6), (16.6, -3.0), (14.0, -7.2), (6.6, -7.0)):
        p = s.uv(x, o)
        if q.contains(box(p[0] - 1, p[1] - 1, p[0] + 1, p[1] + 1)):
            c.skylight(m, d, *p, top, 1.0, 1.0, 0.45)
    return P


def officine(m, d, A):
    """The low wing of the workshops: a grey sheet over a concrete foot, a strip of glass under the roof."""
    S = c.sides(LOW)
    top = 207.9
    for i, s in enumerate(S[:7]):
        H, D = [], []
        if s.L > 20:
            n = 14
            a = (s.L - n * 2.6) / 2
            H = [(box(a, 205.3, a + n * 2.6, 206.9), n, "officina")]
            if s.n[0] < 0:                              # the west side, on the gravel track
                D = [(box(x, 200.75, x + 3.6, 204.2), "portone") for x in (4.2, 21.0)] + [(box(x, 201.7, x + 5.2, 203.7), "n0") for x in (10.4, 27.6)]
            else:
                D = [(box(x, 201.7, x + 5.2, 203.7), "n0") for x in (3.0, 10.4, 17.8, 25.2)]
        elif s.L > 6:
            H = [(box(1.0, 205.3, s.L - 1.0, 206.9), max(1, round((s.L - 2) / 2.6)), "officina")]
            if i == 3:
                D = [(box(s.L / 2 - 1.8, 200.75, s.L / 2 + 1.8, 204.2), "portone")]
        holes = [h[0] for h in H] + [q[0] for q in D]
        c.wall(m, s, 198.8, 201.5, (190, 188, 182), [h for h in holes if h.bounds[1] < 201.5])
        c.wall(m, s, 201.5, top, GREY_W, [h.intersection(box(-1, 201.5, 99, 300)) for h in holes])
        for h, n, cell in H:
            c.panes(m, A, s, h, [cell], n)
            c.bars(d, s, h, n, col=ALU)
        for h, cell in D:
            n = 1 if cell == "portone" else 2
            c.panes(m, A, s, h, [cell], n)
            c.bars(d, s, h, n, col=ALU)
        for x in np.arange(1.3, s.L - 0.3, 1.3):        # the joints of the sheets
            g = box(x - 0.015, 201.5, x + 0.015, top)
            for h in holes:
                g = g.difference(h)
            s.panel(d, PLASTER, g, pl((164, 166, 168)), 0.008)
    m.poly_flat(PLASTER, LOW, top, True, pl((206, 210, 212)), 4.0)
    c.coping(m, LOW, top, 0.2, 0.45, 0.08, (244, 244, 242))
    for u, v in ((-31.0, -6.0), (-30.6, -10.0), (-31.8, -14.5), (-31.5, -19.0), (-37.0, -9.0), (-26.0, -24.0)):
        c.skylight(m, d, u, v, top, 1.3, 1.3, 0.45)
    m.box(METAL, -33.6, -33.0, 0.2, 0.8, top, top + 0.8, (214, 216, 216), skip=("-z",))


def piazza(m, d, A, z):
    """The square of cement slabs, its wall over the dug court, the footbridge, the terrace of the canteen."""
    s = FRONT
    P = k.ccw([uv(p) for p in SQUARE])
    zq = 200.74
    m.poly_flat("mp_kit_lastre", P, zq, True, (255, 255, 255), 5.0)
    m.ring("mp_kit_stone", P, 199.2, zq, (178, 176, 170))
    # the wall of the court along the south edge of the square, and the footbridge through it
    a, b = uv(SQUARE[1]), uv(SQUARE[0])
    w = Side(b, a) if Side(b, a).n @ -s.n > 0 else Side(a, b)
    w.box(m, 0, w.L, 196.6, zq + 0.02, pl((206, 204, 198)), 0.3, 0.0)
    x0 = s.L / 2 - 2.3
    o1 = float((w.uv(w.L / 2) - s.a) @ s.n)
    bridge = [s.uv(x0, -0.05), s.uv(x0 + 4.6, -0.05), s.uv(x0 + 4.6, o1 + 0.35), s.uv(x0, o1 + 0.35)]
    m.prism("mp_kit_lastre", k.ccw(bridge), 200.6, 200.97, (190, 190, 188), 5.0, bottom=True)
    c.slant(m, "mp_kit_stone", [(*s.uv(x0, o1 + 0.35), 200.97), (*s.uv(x0 + 4.6, o1 + 0.35), 200.97), (*s.uv(x0 + 4.6, o1 + 3.0), zq + 0.004), (*s.uv(x0, o1 + 3.0), zq + 0.004)], (176, 174, 168))
    for x in (x0 + 0.08, x0 + 4.52):
        sk.rail(m, d, [tuple(s.uv(x, 0.6)), tuple(s.uv(x, o1 + 0.3))], 200.97, 1.05, (176, 180, 182), glass="ringhiera", A=A)
    # (the railing on the court wall, both sides of the bridge)
    e0, e1 = [float((s.uv(x) - w.a) @ w.d) for x in (x0, x0 + 4.6)]
    lo, hi = min(e0, e1), max(e0, e1)
    for p, q in ((0.05, lo - 0.1), (hi + 0.1, w.L - 0.05)):
        if q - p > 1:
            sk.rail(m, d, [tuple(w.uv(p, 0.12)), tuple(w.uv(q, 0.12))], zq + 0.02, 1.05, (176, 180, 182))
    T = [s.uv(-0.5, 0.0), s.uv(s.L + 0.5, 0.0), s.uv(s.L + 0.5, 4.1), s.uv(-0.5, 4.1)]
    c.slab(m, T, 197.62, 0.8, "mp_kit_lastre", (226, 224, 218), 5.0)
    for i, (x, o) in enumerate(((1.6, 2.4), (4.2, 1.9), (6.4, 2.6), (13.9, 2.4), (16.2, 1.9), (18.6, 2.5))):
        c.tables(m, *s.uv(x, o), 197.62, 0.5 * i)
    # benches, bollards towards the street, the lamps
    t = np.subtract(uv(SQUARE[2]), uv(SQUARE[3]))
    for p in ((239.0, 209.2), (240.7, 204.4), (248.3, 212.6), (250.0, 207.6)):
        c.bench(m, *uv(p), zq, t)
    for i in range(9):
        p = np.array(uv(SQUARE[3])) + t * (0.06 + 0.11 * i)
        m.tube("mp_kit_stone", [m.F.W(*p, zq - 0.1), m.F.W(*p, zq + 0.42)], 0.2, (188, 186, 180), 10)
        m.poly_flat("mp_kit_stone", [(p[0] + 0.2 * math.cos(q), p[1] + 0.2 * math.sin(q)) for q in np.linspace(0, 2 * math.pi, 11)[:-1]], zq + 0.42, True, (196, 194, 188))
    # the board with the name of the school at the street
    p, q = uv((236.6, 210.6)), uv((238.7, 211.3))
    r = Side(p, q)
    k.bx(m, r, 0, r.L, zq + 0.35, zq + 1.75, (238, 238, 236), 0.05, -0.05, METAL)
    for x in (0.15, r.L - 0.15):
        k.bx(m, r, x - 0.04, x + 0.04, zq - 0.2, zq + 0.35, (120, 124, 128), 0.04, -0.04, METAL)
    for w2 in (r, Side(q, p)):
        w2.fill(d, A, "tavola", box(0.03, zq + 0.38, r.L - 0.03, zq + 1.72), 0.062)
    # two vans in the service court
    for (u, v), col in (((3.4, 14.0), (232, 234, 234)), ((3.6, 27.5), (196, 200, 206))):
        k.car(m, d, A, u, v, z(u, v), 0.0, col, L=4.6, H=1.6)


def textures():
    rng = np.random.default_rng(2612)
    A = dr.Atlas(2048)
    for i, b in enumerate((0.0, 0.22, 0.0, 0.55, 1.0)):
        A.put(f"n{i}", c.nastro(312, 234, rng, blind=b))
    for i in range(3):
        A.put(f"hall{i}", c.vetro(300, 380, rng, frame=(204, 208, 210), base=(58, 72, 80), sky=58, mull=2, trans=0.24, inside=c.interno))
    A.put("mensa", c.vetro(300, 360, rng, frame=(204, 208, 210), base=(52, 60, 64), sky=24, mull=3, inside=c.interno))
    im = c.vetro(300, 380, rng, frame=(204, 208, 210), base=(58, 72, 80), sky=44, mull=4, trans=0.34, inside=c.interno)
    q = ImageDraw.Draw(im)
    for x in (140, 160):
        q.rectangle([x - 4, 210, x + 4, 300], fill=(226, 228, 228))
    A.put("ingresso", im)
    for i in range(2):
        A.put(f"scala{i}", c.vetro(150, 210, rng, frame=(176, 186, 190), base=(94, 118, 122), sky=44, mull=1))
    A.put("officina", c.vetro(260, 170, rng, frame=(188, 192, 196), base=(66, 78, 84), sky=50, mull=3))
    A.put("portone", c.portone(340, 300, (186, 190, 192), rng=rng))
    A.put("cpt", k.testo("CENTRO PROFESSIONALE TECNICO", 1200, 90, (0, 0, 0, 0), (58, 62, 68), 58, spacing=5))
    im = Image.new("RGBA", (420, 270), (240, 240, 238, 255))
    q = ImageDraw.Draw(im)
    q.rectangle([0, 0, 70, 270], fill=(196, 30, 40))
    q.rectangle([0, 135, 70, 270], fill=(28, 66, 150))
    f = ck.font(INTER_B, 92)
    q.text((96, 70), "CPT", font=f, fill=(24, 26, 30), anchor="lm")
    q.text((96, 150), "Locarno", font=ck.font(INTER_B, 50), fill=(24, 26, 30), anchor="lm")
    q.text((98, 214), "Via alla Morettina 3", font=ck.font(INTER_B, 27), fill=(90, 94, 98), anchor="lm")
    A.put("tavola", im)
    g = Image.new("RGBA", (200, 110), (176, 196, 200, 255))
    ImageDraw.Draw(g).rectangle([0, 0, 199, 6], fill=(214, 224, 226, 255))
    A.put("ringhiera", g)
    out = k.files_of(A, rng)
    out["lastre"] = lastre(rng)
    return out, A


def lastre(rng, n=512):
    """The cement slabs of the square, 5 m a tile, laid in a pattern of three sizes."""
    im = np.asarray(c.grain(n, n, rng, (176, 174, 166), 6, 1.0))[..., :3].astype(np.float32).copy()
    u = n // 8
    for (x, y, w, h) in ((0, 0, 3, 2), (3, 0, 2, 2), (5, 0, 3, 3), (0, 2, 2, 3), (2, 2, 3, 3), (5, 3, 3, 2), (0, 5, 3, 3), (3, 5, 2, 3), (5, 5, 3, 3)):
        a = im[y * u:(y + h) * u, x * u:(x + w) * u]
        a += rng.normal(0, 7)
        a[:3], a[:, :3] = a[:3] * 0.72, a[:, :3] * 0.72
    return Image.fromarray(np.clip(im, 0, 255).astype(np.uint8))


def materials(group, rel):
    import bng
    from config import LEVEL_NAME
    return k.materials(group, rel) + [bng.material(f"mp_{group}_lastre", color_map=f"/levels/{LEVEL_NAME}/{rel}/t_{group}_lastre.png", roughness=0.9,
                                                   vert_color=True, ground_type="ASPHALT")]


ALL = [(0, 0), (0, 51), (-10.5, 51), (-10.5, 41), (-21.3, 41), (-36.4, 25.7), (-36.4, 15), (-46.5, 15), (-46.4, -34.7), (-37.7, -37), (-27.8, -37),
       (-20.3, -35.3), (-20.3, 4.6), (-10.5, 4.6), (-10.5, 0)]
BUILDINGS = [c.edificio("Scuola", F, ALL, 194.0, 222.0, scuola, cut=3.4)]
