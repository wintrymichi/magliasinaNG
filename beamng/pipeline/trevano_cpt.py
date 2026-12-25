"""Trevano by hand, the professional school (CPT): the long bar of five storeys, the bar on columns before it, their
concrete stair towers, the three halls of the gyms, the forecourt with the letters, the bus stop "Centro Studi" (trevano.py).

Frame F: u along the long bar (14 degrees south of east), v to the north, its origin the south-west corner of that bar.
Heights of the survey: ground 344.0 round the bars, roofs 362.3, towers 365.2, halls 352.9 and 351.5.
"""
import math

import da_renato as dr
import numpy as np
import trevano_kit as t
from trevano_kit import CEM, FLAT_MAT, GREY, METAL, PORFIDO, Image, ImageDraw, Polygon, Side, box, cem, font, lati, pl, posa, rect, rett
from stazioni_kit import ATLAS, PLASTER, RIB, m_flat

F = t.frame(142.8, 412.3, -13.96)
G0, STOREY, BAY = 344.05, 3.55, 2.1
FRAME_W = (214, 218, 216)                  # painted steel of the facade
BLUE = (98, 154, 172)                      # the panels under the windows
STEEL = (142, 166, 182)                    # the halls' columns and eaves
LIGHT = (212, 211, 204)                    # the concrete of the towers

BAR = rett(0, 113.9, 0, 23.1)
MID = rett(43.3, 70.8, -43.8, -8.1)
TOWERS = {"W": rett(-6.8, -1.3, 2.1, 21.4), "E": rett(115.5, 121.1, 1.8, 21.1), "N": rett(47.4, 66.8, -6.9, -1.2), "S": rett(47.6, 67.0, -50.7, -45.0)}
JOINS = {"W": rett(-1.3, 0, 4.5, 19.0), "E": rett(113.9, 115.5, 4.5, 19.0), "N": rett(50.5, 63.7, -8.1, -6.9), "NN": rett(50.5, 63.7, -1.2, 0), "S": rett(50.5, 63.7, -45.0, -43.8)}
HALLS = ((rett(16.7, 44.4, -84.1, -52.0), 352.9), (rett(44.4, 68.8, -84.1, -52.0), 351.5), (rett(68.8, 97.3, -84.1, -52.0), 352.9))
COURT = rett(53.0, 59.6, -75.2, -60.6)


def glazed(m, d, A, s, x0, x1, n, z0, storeys, rng, blinds, top, joints=()):
    """The facade of the classrooms: in every storey blue panels, two rows of panes, the white band of the floor; a slender
    post at every bay. top: the height of the eaves."""
    T = t.tende(rng, n, storeys, blinds)
    band = 0.55
    rows = [(z0 + j * STOREY, z0 + (j + 1) * STOREY - band) for j in range(storeys)]
    names = lambda i, j: f"giu{int(rng.integers(3))}" if T[j][i] else f"su{int(rng.integers(5))}"
    t.campate(m, A, s, x0, x1, n, rows, names)
    for j in range(storeys):
        z = rows[j][1]
        s.box(m, x0, x1, z, top if j == storeys - 1 else z + band, pl(FRAME_W), 0.13, 0.0, PLASTER)
    w = (x1 - x0) / n
    t.montanti(d, s, [x0 + i * w for i in range(1, n)], z0, rows[-1][1], 0.07, 0.13, FRAME_W)
    for x in (x0 + 0.12, x1 - 0.12, *joints):
        s.box(m, x - 0.16, x + 0.16, z0 - 0.3, top, pl(FRAME_W), 0.17, 0.0, PLASTER)


def long_bar(m, d, A, z):
    rng = np.random.default_rng(11)
    S = lati(BAR)
    top = 362.3
    for n, b in (("S", 0.45), ("N", 0.12)):
        t.corpo(m, BAR, 341.0, G0, skip="".join(set("SENW") - {n}))
        glazed(m, d, A, S[n], 0.0, S[n].L, 54, G0, 5, rng, b, top, joints=[S[n].L / 54 * i for i in (18, 36)])
    for n in "EW":                                                      # the ends: light panels, a glass strip behind the tower
        S[n].panel(m, PLASTER, box(0, 341.0, S[n].L, top), pl(FRAME_W))
    # the way through under the bar, on the north side
    s = S["N"]
    s.box(m, 44.0, 52.4, G0, G0 + 2.95, (70, 76, 80), 0.05, 0.0, METAL)
    s.fill(d, A, "ingresso", box(44.2, G0 + 0.05, 52.2, G0 + 2.8), 0.062)
    t.tetto(m, BAR, top - 0.1, (84, 86, 88), 0.22, FRAME_W, PLASTER)
    # machines at both ends, a few solar panels
    m.box(METAL, 4.5, 14.5, 3.6, 12.5, top, top + 1.6, (178, 182, 184), skip=("-z",))
    m.box(METAL, 15.5, 20.5, 2.4, 13.0, top, top + 2.1, (204, 204, 198), skip=("-z",))
    for i in range(3):
        m.box(METAL, 2.0, 22.0, 1.6 + 4.6 * i, 2.1 + 4.6 * i, top + 0.3, top + 0.7, (190, 194, 196))
    m.pv_rows(56.0, 65.0, 6.5, 15.5, top, 4)
    for u in (104.0, 109.0):
        for v in (6.0, 13.0):
            t.cassone(m, u, v, top, 2.0, 3.2, 1.9, (228, 230, 230))
    for u in (30, 45, 78, 92):
        t.sfiato(m, u, 11.5, top)


def middle_bar(m, d, A, z):
    """Four storeys on columns: the open hall under them is the way from the forecourt to the park."""
    rng = np.random.default_rng(12)
    z1, top = G0 + STOREY, 362.3
    for n, s in lati(MID).items():
        if n in "EW":
            glazed(m, d, A, s, 0.0, s.L, 17, z1, 4, rng, 0.4 if n == "E" else 0.15, top)
        else:
            s.panel(m, CEM, box(0, z1, s.L, top), cem(LIGHT))
        s.box(m, 0, s.L, z1 - 0.42, z1, pl((168, 172, 172)), 0.0, -0.4, PLASTER)
    m.poly_flat(PLASTER, MID, z1 - 0.42, False, pl((206, 206, 200)), 4.0)
    for v in np.linspace(-41.0, -11.0, 6):
        for u in (43.9, 52.4, 61.7, 70.2):
            m.tube(METAL, [F.W(u, v, 343.6), F.W(u, v, z1 - 0.4)], 0.2, (110, 132, 146), 10)
    hall = rett(46.6, 67.5, -40.5, -11.4)                                # the glass hall set back under the bar
    for n, s in lati(hall).items():
        k = int(round(s.L / 3.0))
        t.campate(m, A, s, 0, s.L, k, [(G0 - 0.05, z1 - 0.42)], lambda i, j: "atrio" if i % 3 else "atrio_porta")
    posa(m, CEM, Polygon(MID), lambda u, v: max(z(u, v), 344.05), cem((170, 168, 160)), 0.045, 4.0, 6.0)
    for v in (-20.0, -30.0):
        for u, w in ((41.6, "E"), (72.4, "W")):
            t.panca(m, u, v, z(u, v), 0.45, 2.2)
    t.tetto(m, MID, top - 0.1, (206, 200, 186), 0.3, FRAME_W, PLASTER)
    # the solar roof: six double rows along the bar, tilted to both sides
    for i in range(6):
        u = 46.4 + 4.05 * i
        for v0, v1 in ((-39.0, -26.6), (-25.6, -10.2)):
            for q in (-1, 1):
                a, b = u, u + q * 1.6
                P = [F.W(a, v0, top + 0.42), F.W(b, v0, top + 0.14), F.W(b, v1, top + 0.14), F.W(a, v1, top + 0.42)]
                n = np.cross(P[1] - P[0], P[3] - P[0])
                L = (v1 - v0) / 1.7
                m.quad("mp_kit_pv", P, n if n[2] > 0 else -n, [(0, 0), (0, 1), (L, 1), (L, 0)], (255, 255, 255))
    t.cassone(m, 53.0, -41.3, top, 9.0, 2.6, 0.7, (150, 150, 146))
    for u in (62.0, 65.0):
        t.cassone(m, u, -41.6, top, 1.6, 1.0, 1.1)


def tower(P, slits):
    def draw(m, d, A, z):
        top = 365.0
        t.corpo(m, P, 340.0, top, LIGHT)
        for n, s in lati(P).items():
            for x in slits.get(n, ()):                                    # the tall dark slits of the stairs
                s.box(m, x - 0.22, x + 0.22, G0 + 0.3, top - 0.9, (52, 56, 60), 0.02, 0.0, METAL)
        t.tetto(m, P, top - 0.35, (128, 124, 116), 0.36, LIGHT)
        c = P.mean(0)
        e = (P[1] - P[0]) if P[1][0] - P[0][0] > P[2][1] - P[1][1] else (P[2] - P[1])
        for q in (-0.33, 0.05, 0.3):
            t.cassone(m, *(c + q * e), top - 0.35, 1.2, 1.2, 0.8)
        if "grata" in slits:
            s = lati(P)[slits["grata"]]
            s.box(m, s.L / 2 - 1.6, s.L / 2 + 1.6, G0 + 0.5, G0 + 2.3, (74, 78, 82), 0.03, 0.0, METAL)
            for q in range(6):
                s.box(d, s.L / 2 - 1.6, s.L / 2 + 1.6, G0 + 0.6 + 0.28 * q, G0 + 0.72 + 0.28 * q, (150, 154, 156), 0.06, 0.03, METAL)
    return draw


def joins(m, d, A, z):
    """The glass joints between the bars and their towers: a dark strip in every storey."""
    for n, P in JOINS.items():
        for s in lati(P).values():
            if s.L < 3.0:
                t.campate(m, A, s, 0, s.L, 1, [(G0 - 0.6 + STOREY * j, G0 - 0.6 + STOREY * (j + 1)) for j in range(5)], lambda i, j: "giunto")
        m.poly_flat(FLAT_MAT, P, 361.75, True, (150, 148, 142))


# ------------------------------------------------------------------ the halls: two gyms and the indoor pool between them
def halls(m, d, A, z):
    for i, (P, top) in enumerate(HALLS):
        S = lati(P)
        for n, s in S.items():
            inner = (n == "E" and i < 2) or (n == "W" and i > 0)
            if inner:                                                    # only what stands out over the lower hall
                if i != 1:
                    s.panel(m, METAL, box(0, 351.0, s.L, top + 0.3), STEEL)
                continue
            low = min(z(*s.uv(x, 1.0)) for x in np.linspace(1.0, s.L - 1.0, 7))
            k = 4 if s.L > 26 else 3
            w = s.L / k
            f = top - 0.95                                               # under the eaves
            s.panel(m, CEM, box(0, low - 2.5, s.L, 344.6), cem((168, 166, 158)))
            s.panel(m, PLASTER, box(0, 344.6, s.L, f - 2.3), pl((222, 224, 222)))
            for j in range(k):
                s.fill(m, A, "palestra" if (i + j) % 3 else "palestra_t", box(j * w, f - 2.3, (j + 1) * w, f), 0)
                if low < 342.6:                                          # the changing rooms, where the ground falls away
                    s.fill(d, A, "palestra", box(j * w + 0.6, max(low + 0.4, 341.3), (j + 1) * w - 0.6, 344.0), 0.03)
            t.montanti(m, s, [0.2, *[j * w for j in range(1, k)], s.L - 0.2], low - 1.0, f, 0.34, 0.26, STEEL)
            for x in np.arange(w / 3, s.L, w / 3):                         # joints of the panels
                s.box(d, x - 0.02, x + 0.02, 344.6, f - 2.3, (160, 166, 168), 0.012, 0.0, METAL)
            s.box(m, 0, s.L, f, top + 0.3, STEEL, 0.32, 0.0, METAL)
            s.box(d, 0, s.L, f - 0.06, f, (96, 112, 124), 0.33, 0.0, METAL)
        hole = Polygon(COURT) if i == 1 else None
        t.tetto(m, P, top, (158, 156, 148) if i != 1 else (128, 126, 120), 0.3, STEEL, METAL, coping=(176, 190, 200), hole=hole)
        c = P.mean(0)
        for a in (-0.36, 0.36):
            for b in (-0.4, 0.0, 0.4):
                t.lucernario(m, c[0] + a * (P[1][0] - P[0][0]), c[1] + b * 32, top, 0.9, 0.9)
    m.ring(METAL, COURT, 347.85, 351.9, (150, 160, 166), 2.0, inward=True)
    m.ring(METAL, np.array(Polygon(COURT).buffer(0.25, join_style="mitre").exterior.coords)[:-1], 351.45, 351.9, (150, 160, 166), 2.0)
    m_flat(m, METAL, Polygon(COURT).buffer(0.25, join_style="mitre").difference(Polygon(COURT)), 351.9, (176, 186, 192))
    m.poly_flat(FLAT_MAT, COURT, 347.85, True, (206, 202, 190), 4.0)
    for v in np.linspace(COURT[0][1] + 1.8, COURT[2][1] - 1.8, 7):          # the rafters over it
        m.box(METAL, COURT[0][0], COURT[1][0], v - 0.05, v + 0.05, 351.75, 351.9, (196, 200, 202))


# ------------------------------------------------------------------ the forecourt, drawn off the orthophoto
def px(P):
    """Pixels of the plan the forecourt was drawn on (5 cm) to the frame F."""
    P = np.asarray(P, float)
    u, v = F.uv(np.column_stack([7119.4 + 0.05 * P[:, 0], 4416.7 - 0.05 * P[:, 1]]))
    return np.column_stack([u, v])


PAVED = px([(245, 60), (480, 90), (960, 230), (1330, 330), (1230, 500), (1090, 1080), (760, 965), (615, 950), (540, 965), (635, 905), (672, 740), (245, 625),
            (200, 655), (105, 630), (150, 580), (165, 490), (240, 500), (270, 545), (697, 660), (738, 505), (590, 237), (240, 140)])
LAWN = px([(650, 252), (1155, 385), (1115, 568), (870, 505), (775, 480)])
HOOPS = ((400, 673), (525, 710), (650, 743), (262, 637), (800, 477), (668, 950), (900, 300), (1000, 330))
SCULPTURE = px([(550, 510)])[0]
GATE = px([(240, 500), (200, 655)])
PARK_SIDE = Polygon(rett(66.8, 112.0, -4.6, 0.0)).union(Polygon(rett(66.8, 76.0, -46.0, -4.6)))
RED = (168, 34, 48)


def forecourt(m, d, A, z):
    paved = Polygon(PAVED).buffer(0).difference(Polygon(LAWN)).difference(Polygon(MID)).difference(Polygon(TOWERS["N"])).difference(Polygon(BAR))
    posa(m, PORFIDO, paved.union(PARK_SIDE).difference(Polygon(MID)), z, (232, 176, 158), 0.04, 2.5, 1.6)
    letters(d, A, z)
    for h in HOOPS:
        hoop(m, *px([h])[0], z)
    sculpture(m, *SCULPTURE, z)
    gate(m, z)
    for u, v in ((20.0, -4.9), (38.0, -9.0)):
        hydrant(m, u, v, z)
    for u, v in ((-3.0, -6.0), (30.0, -31.0), (75.5, -20.0)):
        lampione(m, u, v, z)


def letters(d, A, z):
    """CPT, painted 11 m tall on the setts, to be read from the windows of the school."""
    from road_mesh import triangles_2d
    c = px([(896, 744)])[0]
    e = lambda x, y: np.array(F.uv(np.array([[x, y]]) + F.O)).ravel()      # a direction of the level in the frame
    up, right = e(0.48, -0.877), e(-0.877, -0.48)
    W, H = 18.6, 11.4
    u0, v0, u1, v1 = A.uv("cpt")[0] + A.uv("cpt")[2]
    for tri in triangles_2d(box(0, 0, W, H), 1.5):
        P = [c + (x - W / 2) * right + (y - H / 2) * up for x, y in tri]
        d.tri("mp_kit_cut", [F.W(p[0], p[1], z(*p) + 0.065) for p in P], (0, 0, 1), [(u0 + x / W * (u1 - u0), v0 + y / H * (v1 - v0)) for x, y in tri], (255, 255, 255))


def hoop(m, u, v, z, w=1.5, h=0.75, col=RED):
    """A red steel frame for leaning a bicycle."""
    g = z(u, v)
    for a, b, c, e in ((-w / 2, -w / 2 + 0.09, -0.1, h), (w / 2 - 0.09, w / 2, -0.1, h), (-w / 2, w / 2, h - 0.09, h)):
        m.box(METAL, u + a, u + b, v - 0.04, v + 0.04, g + c, g + e, col)


def sculpture(m, u, v, z):
    """The faceted steel body on the lawn, standing on a tip."""
    g = z(u, v)
    n = 6
    a = np.linspace(0, 2 * math.pi, n + 1)[:-1]
    low = [F.W(u + 1.5 * math.cos(q), v + 1.3 * math.sin(q), g + 1.35 + 0.35 * math.cos(q)) for q in a]
    high = [F.W(u + 0.3 + 1.7 * math.cos(q + 0.5), v + 1.45 * math.sin(q + 0.5), g + 3.2 + 0.5 * math.sin(q)) for q in a]
    foot, head = F.W(u - 0.15, v, g - 0.05), F.W(u + 0.7, v - 0.2, g + 4.7)
    c = F.W(u, v, g + 2.3)
    T = []
    for i in range(n):
        j = (i + 1) % n
        T += [(foot, low[i], low[j]), (low[i], low[j], high[i]), (low[j], high[j], high[i]), (high[i], high[j], head)]
    for i, q in enumerate(T):
        nn = np.cross(q[1] - q[0], q[2] - q[0])
        m.tri(METAL, list(q), nn if nn @ (np.mean(q, 0) - c) > 0 else -nn, [(0, 0)] * 3, ((150, 148, 146), (122, 120, 120), (172, 170, 166))[i % 3])


def gate(m, z):
    """The yellow barrier at the way in from the car park."""
    a, b = GATE
    s = Side(b, a)
    for x in (0.1, s.L / 2, s.L - 0.1):
        g = z(*s.uv(x))
        t.k.bx(m, s, x - 0.06, x + 0.06, g - 0.1, g + 1.0, (236, 190, 24), 0.06, -0.06, METAL)
    g = max(z(*s.uv(0.1)), z(*s.uv(s.L - 0.1)))
    for q in (0.55, 0.92):
        t.k.bx(m, s, 0, s.L, g + q, g + q + 0.09, (236, 190, 24), 0.035, -0.035, METAL)


def hydrant(m, u, v, z):
    g = z(u, v)
    m.tube(METAL, [F.W(u, v, g - 0.1), F.W(u, v, g + 0.75)], 0.13, (206, 34, 36), 8)
    m.tube(METAL, [F.W(u, v, g + 0.75), F.W(u, v, g + 0.9)], 0.17, (206, 34, 36), 8)
    m.tube(METAL, [F.W(u - 0.24, v, g + 0.55), F.W(u + 0.24, v, g + 0.55)], 0.07, (206, 34, 36), 6)


def lampione(m, u, v, z, h=4.0):
    """The park lamps of the campus: a thin post with a flat round head."""
    W, g = m.F.W, z(u, v)
    m.tube(METAL, [W(u, v, g - 0.2), W(u, v, g + h)], 0.05, (150, 154, 154), 8)
    m.tube(METAL, [W(u, v, g + h - 0.1), W(u, v, g + h + 0.06)], 0.36, (206, 208, 206), 12)
    c = [(u + 0.36 * math.cos(a), v + 0.36 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 13)[:-1]]
    m.poly_flat(METAL, c, g + h + 0.06, True, (206, 208, 206))
    m.poly_flat(METAL, c, g + h - 0.1, False, (244, 242, 226))


# ------------------------------------------------------------------ the bus stop
B = t.frame(114.0, 439.0, 72.95)            # u along the shelter to the north, v to the west (the road)
STOP = [(-1.0, -0.6), (0.2, -1.9), (2.4, -2.2), (52.0, -2.2), (67.0, -3.6), (69.0, -2.6), (69.2, -0.9), (67.8, 0.7), (66.0, 1.0), (52.0, 1.9), (2.0, 1.9), (0.0, 1.0)]


def bus_stop(m, d, A, z):
    """The shelter of the stop "Centro Studi": 70 m long and 4 m wide, both ends round, a white rim, solar panels on top, thin
    posts in the middle line. It rises with the road."""
    line = LineOf(z)
    roof = lambda u, h: line(u) + 3.25 + h
    P = np.array(Polygon(STOP).buffer(-1.0).buffer(1.0, quad_segs=6).exterior.coords)[:-1]
    for a, b in zip(P, np.roll(P, -1, 0)):
        s = Side(a, b)
        m.face(METAL, (*a, roof(a[0], 0)), (*b, roof(b[0], 0)), (*b, roof(b[0], 0.42)), (*a, roof(a[0], 0.42)), (*s.n, 0), (236, 238, 238))
    g = Polygon(P)
    inner = g.buffer(-0.22, join_style="mitre")
    plane(m, METAL, g.difference(inner), lambda u: roof(u, 0.42), (236, 238, 238))
    plane(m, "mp_kit_pv", inner, lambda u: roof(u, 0.38), (255, 255, 255), 1.7)
    plane(m, RIB, g, lambda u: roof(u, 0.0), (226, 228, 226), 1.0, up=False)
    for i, u in enumerate(np.arange(3.0, 67.0, 5.3)):
        v = -0.2 if u < 55 else -1.2
        g0 = z(u, v)
        m.tube(METAL, [B.W(u, v, g0 - 0.1), B.W(u, v, roof(u, 0.02))], 0.09, (92, 98, 102), 8)
        for q in (-1, 1):
            m.face(METAL, (u, v, roof(u, -0.55)), (u, v + q * 1.7, roof(u, 0.0)), (u, v + q * 1.7, roof(u, 0.02)), (u, v, roof(u, 0.02)), (1, 0, 0), (92, 98, 102))
            m.face(METAL, (u, v, roof(u, -0.55)), (u, v + q * 1.7, roof(u, 0.0)), (u, v + q * 1.7, roof(u, 0.02)), (u, v, roof(u, 0.02)), (-1, 0, 0), (92, 98, 102))
        if i % 2 and u < 62:                                               # glass screens with a wooden bench on both sides
            a, b = u + 0.4, u + 4.2
            for s in (Side((a, v), (b, v)), Side((b, v), (a, v))):
                s.fill(d, A, "vetro", box(0, line(u) + 0.35, s.L, line(u) + 2.25), 0.02, "mp_kit_cut")
            m.box(METAL, a, b, v - 0.03, v + 0.03, line(u) + 2.25, line(u) + 2.32, (92, 98, 102))
            for q in (-1, 1):
                w = sorted((v + q * 0.12, v + q * 0.56))
                m.box(METAL, a + 0.3, b - 0.3, *w, line(u) + 0.42, line(u) + 0.49, (170, 104, 50))
                for x in (a + 0.6, b - 0.6):
                    m.box(METAL, x - 0.04, x + 0.04, *w, line(u) - 0.1, line(u) + 0.42, (92, 98, 102), skip=("+z", "-z"))
    for u, v in ((5.6, -1.2), (60.0, -0.4)):                               # the name and the timetable, on both faces
        h = line(u)
        m.box(METAL, u - 0.05, u + 0.05, v - 0.04, v + 0.04, h - 0.1, h + 2.2, (92, 98, 102))
        for q in (-1, 1):
            s = Side((u + q * 0.55, v + q * 0.05), (u - q * 0.55, v + q * 0.05))
            s.fill(d, A, "fermata", box(0, h + 1.85, 1.1, h + 2.4), 0.012)
            s.fill(d, A, "orario", box(0.25, h + 0.95, 0.85, h + 1.75), 0.012)
        m.box(METAL, u - 0.55, u + 0.55, v - 0.05, v + 0.05, h + 1.85, h + 2.4, (24, 44, 122))
        m.box(METAL, u - 0.3, u + 0.3, v - 0.05, v + 0.05, h + 0.95, h + 1.75, (206, 208, 208))


def LineOf(z):
    """The shelter's height along u: a straight line through the ground under it."""
    u = np.linspace(2, 66, 15)
    f = np.polyfit(u, [z(q, -0.2 if q < 55 else -1.2) for q in u], 1)
    return lambda q: float(np.polyval(f, q))


def plane(m, mat, g, h, col, tile=1.0, up=True):
    from road_mesh import triangles_2d
    for p in t.k.sk._polys(g):
        for tri in triangles_2d(p, 40.0):
            m.tri(mat, [m.F.W(q[0], q[1], h(q[0])) for q in tri], (0, 0, 1 if up else -1), [(q[0] / tile, q[1] / tile) for q in tri], col)


# ------------------------------------------------------------------ pictures
def interni(d, size, rng):
    """What is seen of a classroom: the ceiling lights, a yellowish curtain, dark."""
    w, h = size
    d.rectangle([0, 0, w, int(h * 0.1)], fill=(120, 122, 116))
    for x in range(0, w, 62):
        d.rectangle([x + 8, int(h * 0.05), x + 44, int(h * 0.07)], fill=(238, 232, 200))


def aula(rng, i, w=210, h=300):
    im = t.telaio(w, h, rng, 3, (0.32, 0.66), FRAME_W, 7, base=(50, 58, 62), sky=52, inside=interni if i % 2 else None)
    d = ImageDraw.Draw(im)
    if i in (1, 3):                                                      # curtains, the yellow ones of the school
        for p in ((0,) if i == 1 else (0, 2)):
            x = w * p // 3 + 6
            for q in range(0, w // 3 - 16, 6):
                c = 172 + int(rng.integers(-14, 14))
                d.rectangle([x + q, 6, x + q + 5, int(h * 0.66) - 5], fill=(c, int(c * 0.93), int(c * 0.72)))
        d.rectangle([0, int(h * 0.32) - 3, w, int(h * 0.32) + 3], fill=FRAME_W)
    for p in range(3):
        c = tuple(int(q + rng.integers(-5, 6)) for q in BLUE)
        x0, x1, y0, y1 = w * p // 3 + 6, w * (p + 1) // 3 - 6, int(h * 0.66) + 8, h - 8
        d.rectangle([x0, y0, x1, y1], fill=c)
        d.line([(x0, y0), (x1, y0)], fill=tuple(int(q * 0.72) for q in c), width=4)
    return im


def scritta():
    """The three letters as they are painted: thick strokes with round corners, no serif."""
    s = 38
    W, H = int(18.6 * s), int(11.4 * s)
    im = Image.new("RGBA", (W, H), (196, 212, 224, 0))
    d = ImageDraw.Draw(im)
    c, b = (196, 212, 224, 255), int(1.35 * s)

    def curve(x0, x1, y0, y1, r, opening):
        d.rounded_rectangle([x0, y0, x1, y1], r, outline=c, width=b)
        if opening:
            d.rectangle([x1 - b - 2, y0 + int(3.2 * s), x1 + 2, y1 - int(3.2 * s)], fill=(196, 212, 224, 0))
    curve(0, int(6.2 * s), 0, H - 1, int(2.6 * s), True)
    x = int(7.2 * s)
    curve(x, x + int(5.8 * s), 0, int(6.9 * s), int(2.4 * s), False)
    d.rectangle([x, int(2.0 * s), x + b, H], fill=c)
    d.rectangle([x, 0, x + int(2.6 * s), b], fill=c)
    d.rectangle([x, int(6.9 * s) - b, x + int(2.6 * s), int(6.9 * s)], fill=c)
    x = int(13.0 * s)
    d.rectangle([x, 0, W, b], fill=c)
    m = (x + W) // 2
    d.rectangle([m - b // 2, 0, m + b // 2, H], fill=c)
    return im


def textures():
    rng = np.random.default_rng(20)
    A = dr.Atlas()
    for i in range(5):
        A.put(f"su{i}", aula(rng, i))
    for i in range(3):
        A.put(f"giu{i}", t.tenda_giu(aula(rng, 2 * i), (150, 172, 160)[i]))
    im = t.telaio(300, 310, rng, 3, (0.24,), (78, 84, 88), 7, base=(34, 40, 44), sky=36)
    A.put("atrio", im)
    im = t.telaio(300, 310, rng, 3, (0.24,), (78, 84, 88), 7, base=(40, 46, 50), sky=30)
    d = ImageDraw.Draw(im)
    d.rectangle([98, 78, 202, 310], outline=(206, 208, 206), width=6)
    d.rectangle([150, 78, 153, 310], fill=(206, 208, 206))
    d.rectangle([100, 30, 200, 58], fill=(24, 96, 150))
    d.text((150, 44), "ENTRATA", font=font(t.INTER_B, 20), fill=(255, 255, 255), anchor="mm")
    A.put("atrio_porta", im)
    A.put("ingresso", t.telaio(520, 180, rng, 8, (0.2,), (78, 84, 88), 6, base=(34, 40, 44), sky=30))
    A.put("giunto", t.telaio(150, 300, rng, 2, (0.45, 0.8), (70, 76, 80), 6, base=(30, 36, 40), sky=30))
    A.put("palestra", t.telaio(420, 145, rng, 8, (0.5,), (54, 62, 68), 5, base=(28, 34, 40), sky=34))
    A.put("palestra_t", t.tenda_giu(t.telaio(420, 145, rng, 8, (0.5,), (54, 62, 68), 5, base=(28, 34, 40), sky=34), 120, (178, 172, 156), 14))
    A.put("cpt", scritta())
    A.put("fermata", fermata())
    A.put("orario", orario(rng))
    im = Image.new("RGBA", (128, 64), (0, 0, 0, 0))                      # clear glass: only its edges and streaks are seen
    d = ImageDraw.Draw(im)
    for q in range(3):
        d.polygon([(20 + 40 * q, 0), (26 + 40 * q, 0), (6 + 40 * q, 64), (0 + 40 * q, 64)], fill=(196, 212, 214, 255))
    d.rectangle([0, 0, 127, 63], outline=(150, 166, 170, 255), width=2)
    A.put("vetro", im)
    return t.files_of(A, rng), A


def fermata():
    im = Image.new("RGBA", (330, 165), (24, 44, 122, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 330, 60], fill=(250, 208, 20))
    d.text((165, 30), "Trevano", font=font(t.INTER_B, 40), fill=(20, 20, 24), anchor="mm")
    d.text((165, 112), "Centro Studi", font=font(t.INTER_B, 48), fill=(255, 255, 255), anchor="mm")
    return im


def orario(rng):
    im = Image.new("RGBA", (120, 160), (242, 242, 238, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 120, 20], fill=(250, 208, 20))
    for y in range(28, 156, 6):
        for x in (6, 44, 82):
            d.line([(x, y), (x + int(rng.integers(14, 30)), y)], fill=(90, 90, 96), width=2)
    return im


BUILDINGS = [
    t.edificio("Stecca", F, [BAR], 341.0, 368.0, long_bar),
    t.edificio("Ala", F, [MID], 341.0, 368.0, middle_bar),
    t.edificio("TorreO", F, [TOWERS["W"]], 341.0, 368.0, tower(TOWERS["W"], {"N": (2.7,), "S": (2.7,)})),
    t.edificio("TorreE", F, [TOWERS["E"]], 341.0, 368.0, tower(TOWERS["E"], {"N": (2.7,), "S": (2.7,), "grata": "E"})),
    t.edificio("TorreN", F, [TOWERS["N"]], 341.0, 368.0, tower(TOWERS["N"], {"E": (1.4, 4.4), "W": (1.4, 4.4)})),
    t.edificio("TorreS", F, [TOWERS["S"]], 341.0, 368.0, tower(TOWERS["S"], {"E": (1.4, 4.4), "W": (1.4, 4.4)})),
    t.edificio("Giunti", F, list(JOINS.values()), 341.0, 368.0, joins),
    t.edificio("Palestre", F, [P for P, _ in HALLS], 336.0, 356.0, halls),
    t.edificio("Fermata", B, [STOP], 345.0, 354.0, bus_stop, cut=2.5),
]
GROUND_PARTS = [t.edificio("Piazzale", F, [rett(8, 9, -20, -19)], 0.0, 0.1, forecourt)]
