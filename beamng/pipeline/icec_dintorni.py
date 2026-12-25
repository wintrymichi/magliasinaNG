"""Round the school of commerce of Bellinzona by hand (icec.py): Palazzo Franscini (the library), the green workshop of the
post buses and the row of houses along Viale Franscini. Every business name is a parody."""
import cadenazzo_kit as cad
import icec_kit as k
import numpy as np
import shapely
import stazioni_kit as sk
from cadenazzo_kit import awning, bx, chimney, finestra, rect, row, testo, tile_roof
from icec_kit import CONC, CONCRETE, SLABS, Bar
from icec_scuola import outline
from PIL import Image, ImageDraw
from shapely.geometry import Polygon, box
from stazioni_kit import CUT, METAL, PLASTER, Side, pl

F_ = Bar((10606.5, 22598.1), (10638.8, 22583.8))            # Palazzo Franscini: s along the avenue, w away from it
STEPS = (-2.2, 15.4)                                       # the passage of the Franscini building, along w of F_
W_ = Bar((10694.0, 22560.6), (10759.8, 22531.6))            # the workshop, the same way
WHITE, STONE, COPPER = (236, 238, 234), (150, 152, 152), (96, 156, 138)
GREEN, GREEN_D = (92, 114, 94), (70, 90, 74)


def sills(d, s, ops, col=STONE, frame=0.07):
    """The grey stone frame and the sill of the small windows."""
    for o, c in ops:
        if c is None or c.startswith("porta"):
            continue
        s.plate(d, o.buffer(frame, join_style="mitre").difference(o), pl(col), 0, 0.03)
        x0, z0, x1, _ = o.bounds
        s.box(d, x0 - 0.14, x1 + 0.14, z0 - 0.14, z0, pl(col), 0.12)


def eaves(m, P, z, over=0.9, th=0.16, col=(206, 206, 200)):
    """A thin flat slab standing out all round."""
    Q = k.cad.ccw(Polygon(P).buffer(over, join_style="mitre").exterior.coords[:-1])
    m.ring(PLASTER, Q, z, z + th, pl(col))
    m.poly_flat(PLASTER, Q, z, False, pl((226, 226, 220)))
    m.flat_roof(Q, z + th, (140, 136, 130), parapet=0.0)


def franscini(m, d, A, z):
    a, g = F_, 224.0
    # the big western block: concrete foot with its copper edge, three rows of windows, the raised hall on the roof
    P = a.quad(0, 35.35, 0, 42.6)
    zt = 237.95
    S = a.sides(0, 35.35, 0, 42.6)
    for i, s in enumerate(S):
        n = {0: 9, 2: 9}.get(i, 11)
        lo = [q for q in row(s.L, n, g + 3.5, 1.05, 2.3, ["fr_c", "fr_a", "fr_c", "fr_b"])]
        mid = row(s.L, n, g + 6.9, 1.05, 2.3, ["fr_a", "fr_c", "fr_b"])
        up = row(s.L, n, g + 10.3, 1.05, 2.3, ["fr_b", "fr_a", "fr_a", "fr_c"])
        base = row(s.L, max(3, n // 2), g + 1.5, 0.7, 0.45, "fr_s")
        if i == 1:                                          # to the courtyard: free only behind the wings
            keep = [q for q in (*lo, *mid) if q[0].centroid.x > 37.8 or 14.8 < q[0].centroid.x < 26.6]
            lo, mid, base = keep, [], []
        s.wall(m, d, A, [(220.0, g + 2.6, (214, 214, 206)), (g + 2.6, zt, WHITE)], [*base, *lo, *mid, *up], reveal=0.18)
        sills(d, s, [*lo, *mid, *up])
        s.box(m, -0.12, s.L + 0.12, g + 2.6, g + 2.78, COPPER, 0.14, 0, METAL)
    eaves(m, P, zt)
    Q = a.quad(13.4, 28.6, 13.4, 28.8)
    for s in k.cad.sides(Q):
        s.wall(m, d, A, [(zt, 242.1, WHITE)], [(rect((i + 0.5) * s.L / 9, zt + 1.0, 1.25, 2.5), "fr_alta") for i in range(9)], reveal=0.25)
    c = k.cad.ccw(Polygon(Q).buffer(0.7, join_style="mitre").exterior.coords[:-1])
    m.ring(PLASTER, c, 242.1, 242.3, pl((206, 206, 200)))
    m.poly_flat(PLASTER, c, 242.1, False, pl((226, 226, 220)))
    top = np.mean(c, 0)
    for i in range(4):                                      # the low pyramid of slate
        W = [m.F.W(*c[i], 242.3), m.F.W(*c[(i + 1) % 4], 242.3), m.F.W(*top, 243.0)]
        nn = np.cross(W[1] - W[0], W[2] - W[0])
        m.tri(METAL, W, nn if nn[2] > 0 else -nn, [(0, 0)] * 3, (74, 80, 86))
    a.box(m, 20.0, 24.0, 6.0, 8.5, zt, zt + 1.7, (190, 192, 190), PLASTER)
    # the wings: 1 on this side of the passage, 2 beyond it, the two arms round the court
    zw = 234.45
    small = lambda L, n, ze=0.0: [*row(L, n, g + 4.6 + ze, 1.95, 1.35, ["fr_d", "fr_e", "fr_d"]), *row(L, n, g + 7.9, 1.95, 1.35, ["fr_e", "fr_d", "fr_e", "fr_d"])]
    low = lambda L, n: row(L, n, g + 1.75, 1.35, 1.0, "fr_lam")

    def wing(s0, s1, w0, w1, faces, edge=(92, 92, 90), base=1.35):
        """faces: {side: number of windows a row, 0: blank}; the other sides are not drawn."""
        for i, s in enumerate(a.sides(s0, s1, w0, w1)):
            if i not in faces:
                continue
            n = faces[i]
            op = [*low(s.L, n), *small(s.L, n)] if n else []
            s.wall(m, d, A, [(220.0, g + base, (208, 208, 200)), (g + base, zw, WHITE)], op, reveal=0.16)
            sills(d, s, op)
            s.box(m, -0.06, s.L + 0.06, 220.0, g + base, (208, 208, 200), 0.16, 0, CONCRETE)
            s.box(d, -0.08, s.L + 0.08, g + base, g + base + 0.09, edge, 0.2, 0, METAL)
    wing(35.4, 55.8, 3.4, 13.8, {0: 5, 2: 6})
    wing(35.4, 53.6, 27.0, 37.6, {0: 5, 2: 5})
    wing(55.8, 63.7, -0.7, 60.3, {0: 0, 1: 14, 2: 0, 3: 14})
    wing(70.4, 78.7, 1.2, 61.2, {0: 0, 1: 17, 2: 0, 3: 14})
    U = shapely.union_all([Polygon(a.quad(*q)) for q in ((35.2, 56, 3.4, 13.8), (35.2, 56, 27.0, 37.6), (55.8, 63.7, -0.7, 60.3), (70.4, 78.7, 1.2, 61.2), (63.5, 70.6, 11.0, 15.2))]).buffer(0.01, join_style="mitre")
    big = U.buffer(0.7, join_style="mitre").difference(Polygon(P))
    for q in sk._polys(big):
        for ring, inward in ((q.exterior, False), *[(h, True) for h in q.interiors]):
            m.ring(PLASTER, k.cad.ccw(ring.coords[:-1]), zw, zw + 0.14, pl((206, 206, 200)), inward=inward)
        for t in shapely.constrained_delaunay_triangles(q).geoms:
            c = np.array(t.exterior.coords)[:3]
            m.tri(k.ck.FLAT_MAT, [m.F.W(x, y, zw + 0.14) for x, y in c], (0, 0, 1), [(x / 4, y / 4) for x, y in c], k.tint((148, 144, 138), k.ck.FLAT_MEAN))
            m.tri(PLASTER, [m.F.W(x, y, zw) for x, y in c], (0, 0, -1), [(x / 4, y / 4) for x, y in c], pl((226, 226, 220)))
    # the passage: ten long steps up to the arch between the wings, on the ground of the survey; the court behind is asphalt
    for i in range(10):
        a.box(m, 63.7, 70.4, STEPS[0] + 1.32 * i, 15.4, 222.0, 225.28 + 0.145 * i, (196, 194, 186), CONCRETE)
    zp = 226.6
    k.drape(d, a.quad(64.0, 70.1, -5.4, STEPS[0] + 0.05), z, CONCRETE, (196, 194, 186), up=0.05, node=2.0)
    for q in (63.7, 70.1):                                  # the low walls beside them
        a.box(m, q, q + 0.3, -2.6, 0.2 if q < 67 else 1.2, 222.0, 226.2, (208, 208, 200), CONCRETE)
    for w, sg in ((11.0, -1), (15.2, 1)):
        s = Side(a.p(63.7, w), a.p(70.4, w)) if sg < 0 else Side(a.p(70.4, w), a.p(63.7, w))
        o = sk.arch(s.L / 2, zp - 0.02, 5.6, 3.7)
        s.wall(m, d, A, [(zp - 0.5, zw, WHITE)], [(o, None), *row(s.L, 2, g + 7.6, 1.9, 1.7, "fr_d")], reveal=0.3)
        s.archivolt(d, s.L / 2, zp, 5.6, 3.7, pl((176, 176, 170)), width=0.16, o=0.03, key=False)
    t = np.linspace(-np.pi / 2, np.pi / 2, 13)
    for t0, t1 in zip(t[:-1], t[1:]):                       # the vault
        q = [(67.05 + 2.8 * np.sin(x), zp + 0.9 + 2.8 * np.cos(x)) for x in (t0, t1)]
        tm = (t0 + t1) / 2
        m.face(PLASTER, a.P(q[0][0], 11.0, q[0][1]), a.P(q[1][0], 11.0, q[1][1]), a.P(q[1][0], 15.2, q[1][1]), a.P(q[0][0], 15.2, q[0][1]),
               (*(-np.sin(tm) * a.t), -np.cos(tm)), pl((222, 222, 214)), 4.0)
    for q in (64.25, 69.85):
        sg = 1 if q < 67 else -1
        m.face(PLASTER, a.P(q, 11.0, zp), a.P(q, 15.2, zp), a.P(q, 15.2, zp + 0.9), a.P(q, 11.0, zp + 0.9), (*(sg * a.t), 0), pl(WHITE), 4.0)
    sk.rail(m, d, [a.p(70.2, -1.8), a.p(78.5, -0.6)], g + 0.35, 1.0, (120, 124, 126))
    # the back wing's door under its steel canopy, the bike shelter with round hoops at its north end
    s = a.sides(70.4, 78.7, 1.2, 61.2)[1]
    x = 30.4
    s.fill(d, A, "fr_porta", box(x - 1.3, g + 0.1, x + 1.3, g + 2.6), 0.2)
    bx(m, s, x - 2.1, x + 2.1, g + 3.0, g + 3.14, (92, 84, 78), 2.0, 0.1)
    for q in (x - 1.9, x + 1.9):
        m.tube(METAL, [m.F.W(*s.P(q, g + 3.06, 1.9)), m.F.W(*s.P(q, g + 4.1, 0.1))], 0.03, (92, 84, 78), 5)
    hoops(m, d, A, Side(a.p(82.4, 46.0), a.p(82.4, 60.0)), g + 0.05)
    # the ramp and the big paving by the entrance to the west
    P = [a.p(-9.5, 6), a.p(-0.2, 6), a.p(-0.2, 40), a.p(-9.5, 40)]
    k.drape(d, P, z, SLABS, (246, 246, 242))
    sk.rail(m, d, [a.p(-9.4, 6.2), a.p(-9.4, 39.6)], z(*a.p(-9.4, 20)), 1.0, (150, 153, 156))


def hoops(m, d, A, s, g):
    n = 6
    for i in range(n + 1):
        x = i * s.L / n
        t = np.linspace(0, np.pi, 9)
        m.tube(METAL, [m.F.W(*s.P(x, g, -1.0))] + [m.F.W(*s.P(x, g + 1.3 + 0.95 * np.sin(q), -1.0 * np.cos(q))) for q in t] + [m.F.W(*s.P(x, g, 1.0))], 0.035, (66, 70, 74), 6)
    t = np.linspace(0.5, np.pi - 0.5, 7)
    for q0, q1 in zip(t[:-1], t[1:]):
        p = [s.P(0, g + 1.33 + 0.95 * np.sin(q0), -np.cos(q0)), s.P(s.L, g + 1.33 + 0.95 * np.sin(q0), -np.cos(q0)),
             s.P(s.L, g + 1.33 + 0.95 * np.sin(q1), -np.cos(q1)), s.P(0, g + 1.33 + 0.95 * np.sin(q1), -np.cos(q1))]
        for e in (1, -1):
            d.face(METAL, *p, (0, 0, e), (186, 200, 204))


# ------------------------------------------------------------------ the workshop
def panels(m, d, s, z0, z1, ops, A, col=GREEN, foot=None):
    """Green metal: big panels with their joints, a concrete foot."""
    s.wall(m, d, A, [(z0, z1, col)], ops, mat=METAL, reveal=0.1)
    holes = shapely.union_all([o for o, _ in ops]) if ops else None
    n = max(1, round(s.L / 1.2))
    for i in range(n + 1):
        g = box(i * s.L / n - 0.02, z0, i * s.L / n + 0.02, z1)
        s.panel(d, METAL, g.difference(holes) if holes is not None else g, GREEN_D, 0.012)
    for z in np.arange(z0 + 5.0, z1 - 0.5, 2.6):
        g = box(0, z - 0.02, s.L, z + 0.02)
        s.panel(d, METAL, g.difference(holes) if holes is not None else g, GREEN_D, 0.012)
    s.box(d, -0.05, s.L + 0.05, z1 - 0.12, z1 + 0.05, (92, 150, 122), 0.05, 0, METAL)
    if foot:
        s.box(m, -0.05, s.L + 0.05, z0, foot, (204, 204, 196), 0.12, 0, CONCRETE)


def ridges(m, d, at, w0, w1, zr, h=1.7, half=1.35):
    """The skylights standing in rows on a flat roof: white caps like little gables."""
    a = W_
    for q in at:
        P = [(q - half, zr), (q + half, zr), (q, zr + h)]
        for (s0, z0), (s1, z1) in ((P[0], P[2]), (P[1], P[2])):
            nn = np.array([*((1 if s0 > q else -1) * a.t * h), half])
            m.face(METAL, a.P(s0, w0, z0), a.P(s0, w1, z0), a.P(s1, w1, z1), a.P(s1, w0, z1), tuple(nn), (222, 226, 226))
        for w, sg in ((w0, -1), (w1, 1)):
            m.tri(METAL, [m.F.W(*a.P(q - half, w, zr)), m.F.W(*a.P(q + half, w, zr)), m.F.W(*a.P(q, w, zr + h))], (*(sg * a.n), 0), [(0, 0)] * 3, GREEN)
        for w in np.arange(w0 + 1.5, w1, 1.9):
            for sg in (1, -1):
                d.face(METAL, a.P(q + sg * half, w - 0.03, zr + 0.02), a.P(q + sg * half, w + 0.03, zr + 0.02), a.P(q, w + 0.03, zr + h + 0.02), a.P(q, w - 0.03, zr + h + 0.02),
                       (*(sg * a.t * h), half), (150, 156, 156))


def officina(m, d, A, z):
    a, g = W_, 224.8
    foot = g + 0.6
    gravel = (150, 146, 138)
    lam = lambda s, z0, n=None, h=1.9, a_=0.8, b=None: [(box(q + 0.1, z0, q + (s.L - 2 * a_) / n - 0.1, z0 + h), ("of_lam", "of_lam", "of_win")[i % 3])
                                                        for i in range(n) for q in [a_ + i * (s.L - 2 * a_) / n]]
    # the southern hall with four rows of skylights
    for i, s in enumerate(a.sides(0.1, 30.1, 0, 20.6)):
        panels(m, d, s, 221.5, 230.4, lam(s, g + 1.3, 9 if i in (0, 2) else 6, 2.0), A, foot=foot)
    m.flat_roof(a.quad(0.1, 30.1, 0, 20.6), 230.4, gravel, parapet=0.3, wall_col=GREEN)
    ridges(m, d, (4.6, 11.4, 18.2, 25.0), 1.6, 19.2, 230.5)
    # the tall block in the middle: four rows of windows, solar panels, the plant on the roof
    for i, s in enumerate(a.sides(3.2, 28.1, 20.6, 39.0)):
        op = [q for f in range(4) for q in lam(s, g + 1.1 + 3.25 * f, 8 if i in (0, 2) else 6, 1.6)]
        if i in (0, 2):
            op = [q for q in op if q[0].centroid.y > (231.2 if i == 0 else 233.4)]
        panels(m, d, s, 221.5, 237.8, op, A, foot=foot)
        s.box(m, -0.25, s.L + 0.25, 237.1, 237.95, GREEN, 0.3, 0, METAL)
    m.flat_roof(a.quad(3.1, 28.2, 20.5, 39.1), 237.95, gravel, parapet=0.2, wall_col=GREEN)
    a.box(m, 14.0, 21.0, 29.0, 34.0, 237.95, 240.6, (196, 200, 200))
    pv(d, a, 5.0, 12.5, 22.5, 37.0, 238.0)
    pv(d, a, 22.0, 27.0, 22.5, 37.0, 238.0)
    # the northern hall, nine rows
    for i, s in enumerate(a.sides(0.3, 55.1, 38.6, 66.0)):
        op = lam(s, g + 4.4, 16 if i in (0, 2) else 8, 1.8)
        if i == 2:
            op = [q for j, q in enumerate(op) if j not in (3, 4, 7, 8, 11, 12)] + [(rect(s.L * f, g + 0.05, 4.2, 4.3), "of_porta") for f in (0.22, 0.47, 0.72)]
        if i == 3:
            op += lam(s, g + 1.2, 8, 1.8)
        panels(m, d, s, 221.5, 232.4, op, A, foot=foot if i != 2 else None)
    m.flat_roof(a.quad(0.3, 55.1, 38.6, 66.0), 232.4, gravel, parapet=0.3, wall_col=GREEN)
    ridges(m, d, np.linspace(6.0, 50.0, 8), 41.0, 63.6, 232.5, 1.9, 1.5)
    # the strip to the east
    for i, s in enumerate(a.sides(55.1, 71.9, 39.9, 71.0)):
        op = [(rect((j + 0.5) * s.L / 6, g + 0.05, 4.0, 4.0), "of_porta") for j in range(6)] if i == 1 else []
        panels(m, d, s, 221.5, 230.0, op, A, foot=None if op else foot)
    m.flat_roof(a.quad(55.1, 71.9, 39.9, 71.0), 230.0, gravel, parapet=0.3, wall_col=GREEN)
    pv(d, a, 57.0, 70.5, 41.5, 69.5, 230.05)
    # the white low house along the avenue with its portal
    P = a.quad(31.6, 58.0, -0.4, 6.8)
    for i, s in enumerate(a.sides(31.6, 58.0, -0.4, 6.8)):
        s.wall(m, d, A, [(221.5, 228.1, (234, 236, 234))], [(rect((j + 0.5) * s.L / 6, g + 0.05, 3.7, 3.0), "of_porta") for j in range(6)] if i == 2 else [], reveal=0.14)
    m.flat_roof(P, 228.1, gravel, parapet=0.25, wall_col=(234, 236, 234))
    pv(d, a, 32.6, 57.0, 0.6, 6.0, 228.15)
    s = Side(a.p(58.6, -0.4), a.p(64.6, -0.4))
    for x in (0.0, 5.6):
        bx(m, s, x, x + 0.4, 221.5, g + 4.2, (234, 236, 234), 0.0, -1.2, PLASTER)
    bx(m, s, 0, 6.0, g + 3.8, g + 4.3, (234, 236, 234), 0.0, -1.2, PLASTER)
    # the grass strip's low wall along the pavement
    for (s0, w0), (s1, w1) in (((-4.4, -5.2), (57.6, -5.2)), ((-4.4, 38.0), (-4.4, -5.2))):
        s = Side(a.p(s0, w0), a.p(s1, w1))
        n = max(1, int(s.L / 6))
        for i in range(n):
            x0, x1 = i * s.L / n, (i + 1) * s.L / n
            zz = z(*s.uv((x0 + x1) / 2, 0.7))
            bx(m, s, x0, x1, zz - 0.8, zz + 0.55, (170, 168, 158), 0.12, -0.12, CONCRETE)


def pv(d, a, s0, s1, w0, w1, z):
    n = max(1, int((w1 - w0) / 1.35))
    for i in range(n):
        w = w0 + i * (w1 - w0) / n
        a.plane(d, "mp_kit_pv", [(s0, w, z + 0.1), (s1, w, z + 0.1), (s1, w + 1.05, z + 0.32), (s0, w + 1.05, z + 0.32)], (255, 255, 255), 1.0)


# ------------------------------------------------------------------ the row along the avenue
def rel(P):
    return cad.ccw(P)


def scugnizzi(m, d, A, z):
    """No 55: the white house with its gable to the river and the restaurant's red porch."""
    a = Bar((10554.3, 22585.3), (10569.7, 22578.8))         # s along the avenue, w towards it
    g = z(*a.p(8, 13.6))
    g = min(g, 225.4)
    ze, zr, col = 235.4, 238.9, (238, 238, 232)
    for i, s in enumerate(a.sides(0, 16.7, 0, 11.8)):
        if i in (0, 2):
            op = [q for f in range(4) for q in row(s.L, 5, g + 0.95 + 2.75 * f, 1.1, 1.35, ["ca_a", "ca_b", "ca_a", "ca_c"])]
            s.wall(m, d, A, [(220.0, ze, col)], op, reveal=0.16)
            sills(d, s, op, (176, 172, 164), 0.05)
        else:
            k_ = 1 if i == 1 else -1
            sd, G = a.gable(m, 16.7 if i == 1 else 0.0, k_, 0, 11.8, 220.0, [(0, ze), (5.9, zr - 0.25), (11.8, ze)], col)
            op = [rect(5.9, g + 1.0 + 2.75 * f, 1.15, 1.3) for f in range(1, 4)]
            sd.panel(m, PLASTER, G.difference(shapely.union_all(op)), pl(col))
            for o in op:
                sd.rims(m, PLASTER, box(*o.buffer(1).bounds).difference(o), pl(col), -0.15, 0, holes_only=True)
                sd.fill(m, A, "ca_b", o, -0.15)
            sills(d, sd, [(o, "ca_b") for o in op], (176, 172, 164), 0.05)
    for w0, w1 in ((-0.9, 5.9), (12.7, 5.9)):
        a.slope(m, -0.9, 17.6, w0, ze - 0.35, w1, zr, (98, 88, 82), trim=(92, 70, 54))
        a.gutter(d, -0.9, 17.6, w0, ze - 0.42)
    for s_, w in ((-0.25, 8.2), (12.0, 4.6)):
        u, v = a.p(s_, w)
        if s_ < 0:
            m.tube(METAL, [m.F.W(u, v, g), m.F.W(u, v, zr + 0.7)], 0.16, (186, 190, 192), 8)
        else:
            chimney(m, u, v, zr - 1.5, zr + 0.9, 0.7, (190, 184, 174))
    # the porch: red and orange, glass all round under a low tiled roof
    for i, s in enumerate(a.sides(-6.6, -0.05, 0.6, 12.4)):
        if i == 1:
            continue
        n = max(3, int(s.L / 1.7))
        s.wall(m, d, A, [(220.0, g + 2.75, (208, 84, 58))], [(rect((j + 0.5) * s.L / n, g + 0.8, s.L / n - 0.25, 1.75), "sc_vetro") for j in range(n)], reveal=0.08)
        s.box(m, 0, s.L, g + 2.6, g + 2.85, (232, 128, 52), 0.05, 0, METAL)
    a.slope(m, -7.2, 0, 0.0, g + 2.75, 6.5, g + 4.5, (124, 96, 80), trim=(92, 70, 54))
    a.slope(m, -7.2, 0, 13.0, g + 2.75, 6.5, g + 4.5, (124, 96, 80), trim=(92, 70, 54))
    sd, G = a.gable(m, -6.6, -1, 0.6, 12.4, g + 2.8, [(0.6, g + 2.9), (6.5, g + 4.35), (12.4, g + 2.9)], (216, 96, 64))
    sd.panel(m, PLASTER, G, pl((216, 96, 64)))
    sd.fill(d, A, "scugnizzi", box(sd.L / 2 - 2.6, g + 2.95, sd.L / 2 + 2.6, g + 3.75), 0.03, CUT)
    s = a.sides(0, 16.7, 0, 11.8)[2]
    awning(d, s, 1.0, 9.0, g + 2.75, 2.2, 0.5, (196, 48, 38))
    cad.flat_sign(m, d, A, s, 12.6, g + 2.85, 5.2, 0.8, "scugnizzi2", 0.08, (208, 84, 58))
    rng = np.random.default_rng(55)
    cad.hedge(m, [a.p(-13.0, 13.6), a.p(-13.0, 3.0), a.p(-13.0, -4.0)], z, 1.9, rng, 1.0)


def bruno(m, d, A, z):
    """No 53: the stepped block in brown-beige stone with its recessed corners."""
    P = [(-18.0, -114.7), (-13.9, -116.4), (-13.3, -115.0), (-9.6, -116.5), (-11.2, -120.2), (-7.3, -121.9), (-8.0, -123.4), (-6.9, -123.9), (-5.6, -120.9), (-2.2, -122.4), (-2.9, -124.1), (0.8, -125.7),
         (-1.5, -131.1), (-2.8, -130.6), (-4.2, -134.0), (-7.1, -132.7), (-8.2, -135.3), (-19.9, -130.2), (-19.2, -128.8), (-21.9, -127.7), (-18.8, -120.5), (-20.3, -119.9)]
    g, col, zt = 225.0, (178, 156, 136), 237.9
    dark = (96, 82, 72)
    f0 = [g + 0.35 + 3.05 * f for f in range(4)]
    for s in cad.sides(P):
        n = max(1, int(s.L / 2.9)) if s.L > 2.6 else 0
        op = [(rect((i + 0.5) * s.L / n, f + 0.85, min(1.9, s.L / n - 0.6), 1.45), ("br_a", "br_b", "br_a")[(i + j) % 3]) for j, f in enumerate(f0) for i in range(n)]
        s.wall(m, d, A, [(220.0, zt, col)], op, reveal=0.2)
        for f in f0[1:]:
            s.box(d, 0, s.L, f - 0.22, f, pl((196, 180, 162)), 0.03)
    m.flat_roof(P, zt, (142, 138, 132), parapet=0.45, wall_col=(150, 130, 114))
    m.box(PLASTER, -13.4, -8.6, -127.4, -122.6, zt, 240.5, pl(col), 4.0, skip=("-z",))
    m.box(METAL, -13.6, -8.4, -127.6, -122.4, 240.5, 240.7, (120, 112, 104))
    # balconies in the recesses to the avenue
    s = Side((-3.0, -118.9), (-7.4, -117.0))
    s = Side((-2.2, -122.4), (-11.2, -118.4))
    for f in f0[1:]:
        cad.balcony(m, d, A, s, 1.4, s.L - 1.6, f, 1.5, 1.0, (196, 180, 162), dark)
    q = Side((-13.3, -115.0), (-18.0, -114.7 + 0.0))
    bx(m, q, 0.4, 3.4, g + 2.6, g + 2.8, dark, 1.6, 0.0)
    q.fill(d, A, "br_porta", box(1.0, g + 0.2, 2.9, g + 2.5), 0.02)


def bianca(m, d, A, z):
    """No 51: the whitish house with the hipped brown roof and the glazed strip of its stairs."""
    a = Bar((10612.7, 22561.9), (10632.0, 22553.4))
    g, ze, col = 224.0, 233.9, (232, 226, 210)
    for i, s in enumerate(a.sides(0, 21.1, 0, 10.6)):
        n = 7 if i in (0, 2) else 3
        op = [(rect((j + 0.5) * s.L / n, g + 0.9 + 0.75 + 2.95 * f, 1.35, 1.35), ("ca_a", "ca_c", "ca_b")[(j + f) % 3]) for f in range(3) for j in range(n) if not (i == 2 and j == 3)]
        if i == 2:
            op.append((rect(s.L / 2, g + 3.6, 1.1, 5.4), "vetrocemento"))
            op.append((rect(s.L / 2, g + 0.75, 1.5, 2.1), "br_porta"))
        s.wall(m, d, A, [(220.0, g + 0.7, (168, 164, 154)), (g + 0.7, ze, col)], op, reveal=0.16)
        sills(d, s, op, (186, 182, 172), 0.05)
        if i == 2:
            bx(m, s, s.L / 2 - 1.5, s.L / 2 + 1.5, g + 2.95, g + 3.15, pl((206, 202, 190)), 1.5, 0.0, PLASTER)
            for x in (3.2, s.L - 5.6):
                cad.balcony(m, d, A, s, x, x + 2.4, g + 0.75 + 2.95, 1.1, 1.0, rail=True, panel=(110, 114, 116))
                cad.balcony(m, d, A, s, x, x + 2.4, g + 0.75 + 5.9, 1.1, 1.0, rail=True, panel=(110, 114, 116))
    tile_roof(m, d, a.quad(0, 21.1, 0, 10.6), ze, 236.7, (108, 84, 72), over=0.9, kind="hip", trim=(120, 96, 78))
    chimney(m, *a.p(8.0, 5.0), 235.8, 237.6, 0.7, (186, 178, 166))
    rng = np.random.default_rng(51)
    cad.hedge(m, [a.p(0.5, 14.0), a.p(8.4, 14.0)], z, 1.6, rng, 1.0)
    cad.hedge(m, [a.p(12.4, 14.0), a.p(20.6, 14.0)], z, 1.6, rng, 1.0)


def gialla(m, d, A, z):
    """No 49: the yellow block of six floors, its balconies behind grey sun screens, the red shop at the foot."""
    a = Bar((10633.5, 22541.2), (10653.4, 22532.5))
    g, col, zt = 224.1, (226, 204, 122), 242.1
    fl = [g + 0.5 + 2.95 * f for f in range(6)]
    grey = (118, 124, 130)
    L, D = 21.7, 20.0
    for i, s in enumerate(a.sides(0, L, 0, D)):
        if i in (1, 3):                                     # the long blank sides with their small windows
            xs = (3.6, 6.8, 10.0, 13.2) if i == 1 else (6.6, 10.0, 13.2, 16.4)
            op = [(rect(x, f + 0.95, 1.45, 1.35), ("ca_c", "ca_b", "ca_c", "ca_a")[(j + q) % 4]) for j, f in enumerate(fl) for q, x in enumerate(xs)]
            s.wall(m, d, A, [(220.0, g + 0.5, (120, 116, 110)), (g + 0.5, zt, col)], op, reveal=0.15)
            sills(d, s, op, (206, 200, 186), 0.04)
            continue
        street = i == 2
        n = 6
        op = [(rect((j + 0.5) * s.L / n, f + 0.05, 2.1, 2.3), ("ba_a", "ba_b", "ba_c")[(j * 2 + q) % 3]) for q, f in enumerate(fl) if q or not street for j in range(n)]
        if street:
            op += [(box(0.8 + j * 3.4, g + 0.15, 0.8 + j * 3.4 + 3.1, g + 2.75), "st_vetrina") for j in range(6)]
        s.wall(m, d, A, [(220.0, g + 0.4, (120, 116, 110)), (g + 0.4, zt, col)], op, reveal=0.15)
        for q, f in enumerate(fl[1:]):
            s.box(m, 0.5, s.L - 0.5, f - 0.2, f, pl((214, 210, 200)), 1.55)
            for x in np.arange(0.5, s.L - 0.4, (s.L - 1.0) / 6):
                m.tube(METAL, [m.F.W(*s.P(x, f, 1.5)), m.F.W(*s.P(x, f + 2.75, 1.5))], 0.03, grey, 5)
            for h in (0.35, 0.7, 1.02):
                s.box(d, 0.5, s.L - 0.5, f + h - 0.03, f + h, grey, 1.53, 1.48, METAL)
            w = (s.L - 1.0) / 6
            for j in range(6):                              # the screens: down, half, up
                k_ = (j * 5 + q * 3 + i) % 7
                if k_ < 5:
                    zb = f + (0.1 if k_ < 3 else 1.2)
                    bx(d, s, 0.55 + j * w, 0.45 + (j + 1) * w, zb, f + 2.7, (122, 128, 134), 1.6, 1.57)
        s.box(m, 0.4, s.L - 0.4, zt - 0.2, zt + 0.05, pl((214, 210, 200)), 1.6)
        if street:
            cad.flat_sign(m, d, A, s, s.L / 2, g + 2.8, 12.0, 0.75, "stuzzichino", 0.1, (190, 30, 36))
            awning(d, s, 1.0, s.L - 1.0, g + 2.75, 1.9, 0.5, (190, 30, 36))
    m.flat_roof(a.quad(0, L, 0, D), zt, (150, 146, 138), parapet=0.4, wall_col=col)
    m.box(PLASTER, *_bb(a, 8.0, 14.0, 7.5, 13.0), zt, 244.3, pl(col), 4.0, skip=("-z",))
    pv(d, a, 2.0, 7.0, 3.0, 17.0, zt + 0.05)
    rng = np.random.default_rng(49)
    cad.hedge(m, [a.p(26.2, -2.0), a.p(26.2, 6.0), a.p(26.2, 12.0)], z, 1.2, rng, 0.9)


def _bb(a, s0, s1, w0, w1):
    c = np.array(a.p((s0 + s1) / 2, (w0 + w1) / 2))
    return c[0] - (s1 - s0) / 2, c[0] + (s1 - s0) / 2, c[1] - (w1 - w0) / 2, c[1] + (w1 - w0) / 2


def nuova(m, d, A, z):
    """No 1 of Via Chicherio, finished after the survey: four floors in pale plaster, flat roof with solar panels. Its height
    is a guess from the scaffolding of 2020."""
    a = Bar((10670.5, 22530.8), (10685.8, 22522.3))
    g, zt, col = 224.4, 237.3, (226, 222, 212)
    for i, s in enumerate(a.sides(0, 17.5, 0, 18.0)):
        op = [(rect((j + 0.5) * s.L / 5, g + 0.45 + 3.1 * f + (0.05 if i in (0, 2) else 0.9), 1.9, 2.3 if i in (0, 2) else 1.45), ("br_a", "br_b")[(j + f) % 2]) for f in range(4) for j in range(5)]
        s.wall(m, d, A, [(220.0, zt, col)], op, reveal=0.22)
        for f in range(1, 4):
            s.box(d, 0, s.L, g + 0.2 + 3.1 * f, g + 0.42 + 3.1 * f, pl((202, 198, 188)), 0.04)
            if i in (0, 2):
                cad.balcony(m, d, A, s, 1.0, 7.6, g + 0.45 + 3.1 * f, 1.7, 1.0, rail=True, panel=(86, 90, 94))
                cad.balcony(m, d, A, s, 9.8, 16.4, g + 0.45 + 3.1 * f, 1.7, 1.0, rail=True, panel=(86, 90, 94))
    m.flat_roof(a.quad(0, 17.5, 0, 18.0), zt, (176, 170, 160), parapet=0.4, wall_col=col)
    pv(d, a, 6.0, 12.0, 6.0, 12.5, zt + 0.05)


def ocra(m, d, A, z):
    """No 45: the ochre block of four floors behind the wall."""
    a = Bar((10695.6, 22518.5), (10715.3, 22509.7))
    g, zt, col = 224.6, 237.0, (222, 168, 84)
    for i, s in enumerate(a.sides(0, 21.6, 0, 14.2)):
        n = 7 if i in (0, 2) else 4
        op = [(rect((j + 0.5) * s.L / n, g + 0.6 + 2.95 * f + 0.9, 1.6, 1.35), ("ca_a", "ca_b", "ca_c")[(j + 2 * f) % 3]) for f in range(4) for j in range(n)]
        s.wall(m, d, A, [(220.0, g + 0.6, (186, 140, 74)), (g + 0.6, zt, col)], op, reveal=0.15)
        sills(d, s, op, (226, 214, 190), 0.06)
    m.flat_roof(a.quad(0, 21.6, 0, 14.2), zt, (150, 146, 138), parapet=0.4, wall_col=col)
    m.box(PLASTER, *_bb(a, 8.4, 12.4, 5.0, 9.0), zt, 239.7, pl(col), 4.0, skip=("-z",))


def arancio(m, d, A, z):
    """No 43: orange clinker with pale floor bands, the glass bricks of the stairs, white balconies to the avenue."""
    a = Bar((10726.9, 22502.9), (10742.8, 22495.9))
    g, zt, col, pale = 224.5, 237.7, (204, 134, 98), (222, 206, 182)
    L, D = 17.4, 19.8
    fl = [g + 0.5 + 3.05 * f for f in range(4)]
    for i, s in enumerate(a.sides(0, L, 0, D)):
        n = 5
        op = [(rect((j + 0.5) * s.L / n, f + 0.9, 1.7, 1.4), ("ca_a", "ca_c", "ca_b")[(j + q) % 3]) for q, f in enumerate(fl) for j in range(n) if not (i in (1, 3) and j == 2)]
        if i in (1, 3):
            op.append((rect(s.L / 2, g + 3.0, 2.3, 9.6), "vetrocemento"))
        s.wall(m, d, A, [(220.0, g + 0.4, (150, 144, 134)), (g + 0.4, zt, col)], op, reveal=0.16)
        for f in (*fl[1:], zt - 0.1):
            s.box(d, 0, s.L, f - 0.24, f, pl(pale), 0.05)
        sills(d, s, op[:-1] if i in (1, 3) else op, pale, 0.05)
        if i == 2:
            for f in fl[1:]:
                cad.balcony(m, d, A, s, 1.0, 6.4, f, 1.5, 1.0, pale, (232, 226, 214))
                cad.balcony(m, d, A, s, L - 6.4, L - 1.0, f, 1.5, 1.0, pale, (232, 226, 214))
    m.flat_roof(a.quad(0, L, 0, D), zt, (150, 146, 138), parapet=0.45, wall_col=pale)
    m.box(PLASTER, *_bb(a, 6.0, 11.5, 7.0, 12.0), zt, 240.2, pl(col), 4.0, skip=("-z",))


BUILDINGS = [
    ("Franscini", outline(F_.quad(0, 35.4, 0, 42.6), F_.quad(35.2, 56, 3.2, 13.8), F_.quad(35.2, 56, 27, 37.7), F_.quad(35.2, 56, 13, 28), F_.quad(55.6, 78.8, 0.6, 61.3)), 219.0, 247.0, franscini),
    # the outline goes out to w -3: the automatic model stood 2 m nearer to the avenue than the photos show
    ("Officina", outline(W_.quad(-0.4, 31.4, -3.2, 21), W_.quad(0.2, 56.0, 20, 70.9), W_.quad(55, 72, 39.8, 71.3), W_.quad(28, 72, -3.0, 40)), 219.0, 245.0, officina),
    ("Scugnizzi", [(-46.3, -114.9), (-30.0, -121.8), (-25.0, -110.0), (-41.3, -103.2), (-46.9, -100.9), (-51.9, -112.6)], 219.0, 243.0, scugnizzi),
    ("Bruno", [(-22.4, -128.0), (-7.8, -136.0), (2.2, -126.6), (-1.6, -118.4), (-18.2, -113.8)], 219.0, 244.0, bruno),
    ("Bianca", [(12.2, -138.4), (32.2, -147.2), (36.9, -136.6), (16.8, -127.7)], 219.0, 241.0, bianca),
    ("Gialla", [(33.0, -159.0), (53.6, -168.2), (62.2, -149.0), (41.4, -139.8)], 219.0, 248.0, gialla),
    ("Nuova", [(70.0, -169.4), (86.0, -178.4), (95.0, -162.0), (79.0, -153.0)], 219.0, 241.0, nuova),
    ("Ocra", [(95.2, -181.8), (115.6, -190.8), (121.6, -177.4), (101.2, -168.4)], 219.0, 242.0, ocra),
    ("Arancio", [(126.4, -197.0), (143.2, -204.6), (151.4, -186.0), (134.6, -178.4)], 219.0, 243.0, arancio),
]


def textures():
    rng = np.random.default_rng(1874)
    A = k.atlas()
    gr = (128, 132, 134)
    A.put("fr_a", finestra(130, 280, rng, gr, 2, blind=0.0, trans=0.3))
    A.put("fr_b", finestra(130, 280, rng, gr, 2, blind=0.35, blind_col=(196, 198, 196), trans=0.3))
    A.put("fr_c", finestra(130, 280, rng, gr, 2, blind=0.98, blind_col=(186, 190, 192)))
    A.put("fr_d", finestra(250, 175, rng, gr, 2, blind=0.0, bar=9, base=(56, 72, 88), sky=80))
    A.put("fr_e", finestra(250, 175, rng, gr, 2, blind=0.55, blind_col=(172, 186, 198), bar=9))
    A.put("fr_s", finestra(90, 60, rng, gr, 1, base=(28, 30, 32), sky=10))
    A.put("fr_lam", k.louvre(170, 126, gr, (168, 176, 182), step=8))
    A.put("fr_alta", finestra(150, 300, rng, (188, 192, 192), 2, base=(56, 68, 78), sky=80))
    A.put("fr_porta", finestra(260, 250, rng, gr, 2, base=(40, 46, 50), sky=50, trans=0.2))
    A.put("of_lam", k.louvre(330, 190, (206, 210, 210), (214, 218, 218), step=9))
    A.put("of_win", finestra(330, 190, rng, (206, 210, 210), 3, blind=0.4, blind_col=(214, 218, 218), base=(40, 50, 54)))
    im = Image.new("RGBA", (400, 400), (196, 200, 198, 255))
    q = ImageDraw.Draw(im)
    for y in range(0, 400, 50):
        q.line([(0, y), (400, y)], fill=(150, 154, 152), width=4)
    q.rectangle([24, 108, 376, 192], fill=(50, 60, 64), outline=(120, 124, 124), width=6)
    A.put("of_porta", im)
    A.put("ca_a", finestra(170, 170, rng, (236, 236, 230), 2, blind=0.0, curtain=0.14))
    A.put("ca_b", finestra(170, 170, rng, (236, 236, 230), 2, blind=0.45, blind_col=(202, 200, 190), curtain=0.14))
    A.put("ca_c", finestra(170, 170, rng, (236, 236, 230), 2, blind=0.97, blind_col=(120, 124, 120)))
    A.put("br_a", finestra(230, 180, rng, (74, 66, 60), 2, blind=0.0, curtain=0.12))
    A.put("br_b", finestra(230, 180, rng, (74, 66, 60), 2, blind=0.5, blind_col=(176, 170, 158)))
    A.put("br_porta", finestra(200, 260, rng, (84, 76, 70), 2, base=(40, 44, 46), sky=40))
    for n, b in (("ba_a", 0.0), ("ba_b", 0.3), ("ba_c", 0.0)):
        A.put(n, finestra(230, 250, rng, (238, 238, 232), 3 if n == "ba_c" else 2, blind=b, curtain=0.2))
    A.put("sc_vetro", finestra(200, 230, rng, (232, 128, 52), 2, base=(66, 52, 40), sky=40))
    A.put("st_vetrina", cad.vetrina(310, 260, rng, (170, 28, 34), 2, posters=(((0.06, 0.34, 0.4, 0.86), (214, 160, 40)),)))
    im = Image.new("RGBA", (120, 500), (150, 168, 170, 255))
    q = ImageDraw.Draw(im)
    for y in range(0, 500, 20):
        for x in range(0, 120, 20):
            c = int(rng.integers(-22, 22))
            q.rectangle([x + 1, y + 1, x + 18, y + 18], fill=(150 + c, 172 + c, 176 + c), outline=(206, 210, 208))
    A.put("vetrocemento", im)
    A.put("scugnizzi", testo("Lo Scugnazzo", 620, 96, (0, 0, 0, 0), (255, 236, 200, 255), 84))
    A.put("scugnizzi2", testo("Pizzeria Lo Scugnazzo", 640, 98, (206, 62, 40, 255), (255, 240, 214), 58))
    A.put("stuzzichino", testo("LO STUZZICONE  bar  tabacchi  giornali", 1400, 86, (190, 30, 36, 255), (255, 250, 240), 62))
    return k.files_of(A, rng), A
