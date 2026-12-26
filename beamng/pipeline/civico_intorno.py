"""Round the Ospedale Civico of Lugano and on its roofs (ospedale_civico.py, 2026-12-26): the cooling plant, the skylights,
the garden over the lower floor with its tents, the glazed walk from the car park, the helicopter pad with the rescue
helicopter and its windsock. Places and sizes from SWISSIMAGE and swissSURFACE3D (swisstopo)."""
import math
import numpy as np
from shapely.geometry import LineString, Point, Polygon
import lugano_riva as riva
from breno import Frame
from civico_kit import CUT, METAL, flat
from facciate import STONE

WHITE, GREY, DARK, RED = (240, 240, 238), (150, 154, 158), (58, 60, 64), (206, 34, 30)
GLASS = "mp_kit_vetro"
PAD = [(6473.7, 3021.2), (6479.4, 3015.0), (6465.6, 2999.0), (6459.4, 3004.4), (6460.0, 3008.8), (6466.3, 3014.4)]
WALK = [(6364.2, 2985.5), (6370.6, 3016.2), (6375.8, 3021.3), (6386.6, 3036.2)]      # the middle of the glazed walk


def skylight(d, u, v, z, w=1.3, h=0.55, col=(226, 234, 240)):
    """A square dome of plastic on a kerb."""
    a = w / 2
    d.box(METAL, u - a, u + a, v - a, v + a, z, z + 0.25, (196, 196, 194), skip=("-z", "+z"))
    c = [(u - a, v - a), (u + a, v - a), (u + a, v + a), (u - a, v + a)]
    for p, q in zip(c, c[1:] + c[:1]):
        P = [d.F.W(*p, z + 0.25), d.F.W(*q, z + 0.25), d.F.W(u, v, z + h)]
        n = np.cross(np.subtract(P[1], P[0]), np.subtract(P[2], P[0]))
        d.tri(METAL, P, n if n[2] > 0 else -n, [(0, 0), (1, 0), (0.5, 1)], col)


def disc(d, mat, u, v, z, r, col, n=14):
    p = [(u + r * math.cos(t), v + r * math.sin(t)) for t in np.linspace(0, 2 * math.pi, n + 1)[:-1]]
    d.poly_flat(mat, p, z, True, col)


def chiller(m, d, u0, u1, v0, v1, z, fans, h=2.0):
    """A cooling machine: a grey box on feet with fans on top."""
    m.box(METAL, u0, u1, v0, v1, z + 0.3, z + h, (156, 166, 176))
    for t in np.linspace(0.12, 0.88, 6):
        if u1 - u0 > v1 - v0:
            u = u0 + (u1 - u0) * t
            d.box(METAL, u - 0.04, u + 0.04, v0 - 0.03, v1 + 0.03, z + 0.4, z + h - 0.1, (120, 128, 136), skip=("-z", "+z"))
        else:
            v = v0 + (v1 - v0) * t
            d.box(METAL, u0 - 0.03, u1 + 0.03, v - 0.04, v + 0.04, z + 0.4, z + h - 0.1, (120, 128, 136), skip=("-z", "+z"))
    for u, v in fans:
        d.tube(METAL, [d.F.W(u, v, z + h), d.F.W(u, v, z + h + 0.3)], 0.95, (176, 182, 188), k=14)
        disc(d, METAL, u, v, z + h + 0.12, 0.93, (44, 48, 54))
        disc(d, METAL, u, v, z + h + 0.2, 0.28, (150, 156, 162), 8)
        for a in np.arange(5) * 2 * math.pi / 5:
            c, s = math.cos(a), math.sin(a)
            d.poly_flat(METAL, [(u + 0.2 * c, v + 0.2 * s), (u + 0.85 * c - 0.2 * s, v + 0.85 * s + 0.2 * c), (u + 0.85 * c + 0.12 * s, v + 0.85 * s - 0.12 * c)],
                        z + h + 0.18, True, (108, 114, 120))


def tent(m, d, u0, u1, v0, v1, z, h=2.3, top=2.0):
    """A white garden tent on four posts."""
    W = d.F.W
    c = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
    mid = ((u0 + u1) / 2, (v0 + v1) / 2)
    for u, v in c:
        m.tube(METAL, [W(u, v, z - 0.1), W(u, v, z + h)], 0.05, WHITE, k=6)
    for p, q in zip(c, c[1:] + c[:1]):
        a, b = ([mid[i] + (x[i] - mid[i]) * 0.45 for i in (0, 1)] for x in (p, q))
        for P in ([W(*p, z + h), W(*q, z + h), W(*b, z + h + top * 0.4), W(*a, z + h + top * 0.4)], [W(*a, z + h + top * 0.4), W(*b, z + h + top * 0.4), W(*mid, z + h + top)]):
            n = np.cross(np.subtract(P[1], P[0]), np.subtract(P[2], P[0]))
            n = n if n[2] > 0 else -n
            for t in ([0, 1, 2], [0, 2, 3])[:len(P) - 2]:
                d.tri("mp_kit_tenda", [P[i] for i in t], n, [(0, 0), (1, 0), (1, 1)], (246, 245, 240))
        e = np.subtract(q, p)
        o = np.array([e[1], -e[0]]) / np.hypot(*e)
        d.wall("mp_kit_tenda", p, q, z + h - 0.3, z + h, o, (238, 237, 232))


class Walk(riva.Extra):
    """The glazed walk from the car park to the entrance: white steel hoops under glass, open at the sides."""
    F = Frame(WALK[0], WALK[1])
    W2, H = 1.95, 3.0

    def build(self, A, g):
        m, d = self.m, self.d
        line = LineString(WALK)
        w, h = self.W2, self.H
        n = int(line.length / 2.4)
        S = []
        for i in range(n + 1):
            s = line.length * i / n
            p, q, r = (np.array(line.interpolate(min(max(x, 0), line.length)).coords[0]) for x in (s, s - 0.8, s + 0.8))
            t = (r - q) / np.hypot(*(r - q))
            S.append((p, np.array([-t[1], t[0]]), g(*p)))
        rib = lambda s, k, z: np.array([*(s[0] + s[1] * k * w), s[2] + z])
        for i, s in enumerate(S):
            for k in (-1, 1):
                m.tube(METAL, [rib(s, k, -0.2), rib(s, k, h)], 0.06, WHITE, k=6)
            d.tube(METAL, [rib(s, -1.12, h), rib(s, 0, h + 0.45), rib(s, 1.12, h)], 0.055, WHITE, k=5)
        for a, b in zip(S[:-1], S[1:]):
            for k in (-1.12, 0, 1.12):
                z = h + (0.45 if k == 0 else 0)
                d.tube(METAL, [rib(a, k, z), rib(b, k, z)], 0.045, WHITE, k=5)
            for k0, z0, k1, z1 in ((-1.12, h, 0, h + 0.45), (0, h + 0.45, 1.12, h)):
                P = [rib(a, k0, z0 + 0.06), rib(b, k0, z0 + 0.06), rib(b, k1, z1 + 0.06), rib(a, k1, z1 + 0.06)]
                x = np.cross(P[1] - P[0], P[2] - P[0])
                d.quad(GLASS, P, x if x[2] > 0 else -x, [(0, 0), (1, 0), (1, 1), (0, 1)], (255, 255, 255))


class Pad(riva.Extra):
    """The pad beside the lane: concrete with the white cross, the red H and the lamps of the rim; the helicopter on it."""
    F = Frame((6465.6, 2999.0), (6479.4, 3015.0))

    def build(self, A, g):
        m, d, F = self.m, self.d, self.F
        P = [tuple(float(x) for x in np.ravel(F.uv(np.array([*p, 0.0])))) for p in PAD]
        z = max(g(*p) for p in PAD) + 0.72                   # over the top of the wall along the road (+0.5)
        self.z = z
        m.prism(STONE, P, z - 1.6, z, (196, 195, 190), 2.0)
        for i, t in ((1, 0.1), (1, 0.5), (1, 0.9)):          # the side over the road stands on columns
            a, b = np.array(P[i]), np.array(P[i + 1])
            p = a + (b - a) * t
            n = np.array([-(b - a)[1], (b - a)[0]]) / np.hypot(*(b - a))
            p = p + n * (0.7 if Polygon(P).contains(Point(*(p + n * 0.7))) else -0.7)
            q = F.W(*p, 0)[:2]
            m.tube(STONE, [(*q, g(*q) - 0.6), (*q, z - 1.55)], 0.35, (196, 195, 190), k=10)
        poly = Polygon(P)
        flat(d, STONE, poly.difference(poly.buffer(-0.25)), z + 0.012, True, (226, 192, 40), 2.0)
        u, v = 9.2, 4.6                                      # the middle of the cross
        for a, b in ((1.5, 4.1), (4.1, 1.5)):
            d.poly_flat(STONE, [(u - a, v - b), (u + a, v - b), (u + a, v + b), (u - a, v + b)], z + (0.016 if a < b else 0.02), True, (244, 244, 240))
        for x0, x1, y0, y1 in ((-0.75, -0.45, -1.1, 1.1), (0.45, 0.75, -1.1, 1.1), (-0.45, 0.45, -0.15, 0.15)):
            d.poly_flat(STONE, [(u + x0, v + y0), (u + x1, v + y0), (u + x1, v + y1), (u + x0, v + y1)], z + 0.026, True, RED)
        R = np.array(poly.buffer(-0.35).exterior.coords)
        rim = LineString(R)
        for i in range(12):
            p = rim.interpolate(i / 12, normalized=True).coords[0]
            d.tube(METAL, [F.W(*p, z), F.W(*p, z + 0.14)], 0.09, (90, 220, 120), k=6)
            disc(d, METAL, *p, z + 0.14, 0.09, (90, 220, 120), 6)
        helicopter(m, d, A, F, u, v, z, math.radians(38.0))
        # the windsock at the corner of the pad
        a = F.W(1.0, 10.6, 0)[:2]
        x = g(*a)
        m.tube(METAL, [(*a, x - 0.3), (*a, x + 6.2)], 0.06, WHITE, k=6)
        t = np.array([0.9, 0.35, -0.22])
        for i in range(5):
            r = 0.34 - 0.04 * i
            q = np.array([*a, x + 6.05]) + t * i * 0.5
            d.tube("mp_kit_tenda", [q, q + t * 0.5], r, RED if i % 2 == 0 else WHITE, k=10)


def loft(mesh, rings, mat, col):
    """A closed skin over rings of the same number of points; col(i, j) the colour of a panel."""
    n = len(rings[0])
    mid = [np.mean(r, 0) for r in rings]
    for i in range(len(rings) - 1):
        for j in range(n):
            q = [rings[i][j], rings[i + 1][j], rings[i + 1][(j + 1) % n], rings[i][(j + 1) % n]]
            c = np.mean(q, 0) - (mid[i] + mid[i + 1]) / 2
            mt, cl = col(i, j)
            mesh.quad(mt or mat, q, c, [(0, 0), (1, 0), (1, 1), (0, 1)], cl)


def helicopter(m, d, A, F, u, v, z, yaw):
    """A rescue helicopter, red with a white belly line, about 11.5 m long with the rotor at 10.8 m; the solid part is a box."""
    c, s = math.cos(yaw), math.sin(yaw)

    def W(x, y, h):                                          # x forward, y left
        return F.W(u + x * c - y * s, v + x * s + y * c, z + h)
    # stations: x, half width, floor, roof
    st = [(3.95, 0.06, 1.05, 1.15), (3.6, 0.5, 0.75, 1.45), (2.9, 0.82, 0.58, 1.95), (2.1, 0.95, 0.55, 2.35), (0.6, 0.98, 0.55, 2.5), (-1.0, 0.95, 0.6, 2.5),
          (-2.0, 0.7, 0.95, 2.4), (-2.9, 0.35, 1.45, 2.2), (-5.6, 0.17, 1.75, 2.1), (-6.3, 0.12, 1.85, 2.05)]
    th = np.linspace(0, 2 * math.pi, 15)[:-1] + math.pi / 14
    rings = []
    for x, w, a, b in st:
        r = np.sign(np.cos(th)) * np.abs(np.cos(th)) ** 0.7 * w, (a + b) / 2 + np.sign(np.sin(th)) * np.abs(np.sin(th)) ** 0.7 * (b - a) / 2
        rings.append(np.array([W(x, y, h) for y, h in zip(*r)]))

    def paint(i, j):
        up = math.sin(th[j] + math.pi / 14)
        if i in (1, 2) and up > -0.05 or i in (3, 4) and 0.1 < up < 0.85:
            return None, (34, 42, 52)
        if i >= 3 and -0.55 < up < -0.25:
            return None, WHITE
        return None, RED if up > -0.8 else (170, 26, 24)
    loft(d, rings, METAL, paint)
    for y in (-1, 1):                                        # the skids
        d.tube(METAL, [W(2.6, y * 1.15, 0.35), W(2.2, y * 1.15, 0.07), W(-1.8, y * 1.15, 0.07)], 0.05, DARK, k=6)
        for x in (1.5, -1.0):
            d.tube(METAL, [W(x, y * 0.6, 0.62), W(x, y * 1.15, 0.07)], 0.045, DARK, k=5)
        for h, w in ((2.85, 0.0),):                          # the plates of the tail
            P = [W(-5.0, 0, 2.05), W(-5.0, y * 1.25, 2.0), W(-5.6, y * 1.25, 2.0), W(-5.75, 0, 2.05)]
            d.quad(METAL, P, (0, 0, 1), [(0, 0), (1, 0), (1, 1), (0, 1)], RED)
            d.quad(METAL, P, (0, 0, -1), [(0, 0), (1, 0), (1, 1), (0, 1)], RED)
    for y in (-0.05, 0.05):                                  # the fin
        P = [W(-5.7, y, 1.5), W(-6.5, y, 1.35), W(-7.1, y, 3.3), W(-6.5, y, 3.35)]
        d.quad(METAL, P, W(0, math.copysign(1, y), 0) - W(0, 0, 0), [(0, 0), (1, 0), (1, 1), (0, 1)], RED)
    d.tube(METAL, [W(0.2, 0, 2.45), W(0.2, 0, 3.15)], 0.13, DARK, k=8)
    loft(d, [np.array([W(x, y, h) for y, h in ((-w, 2.4), (w, 2.4), (w * 0.8, 2.4 + e), (-w * 0.8, 2.4 + e))]) for x, w, e in ((1.4, 0.3, 0.1), (0.7, 0.5, 0.4), (-1.2, 0.45, 0.4), (-2.4, 0.2, 0.05))],
         METAL, lambda i, j: (None, RED))
    for k in range(4):                                       # rotor blades, drooping a little
        a = math.radians(25 + 90 * k)
        e, n = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)]) * 0.15
        P = [W(0.2 + e[0] * r + n[0] * t, e[1] * r + n[1] * t, h) for r, h, t in ((0.15, 3.12, 1), (5.4, 2.93, 1), (5.4, 2.93, -1), (0.15, 3.12, -1))]
        for w in (1, -1):
            d.quad(METAL, [p + np.array([0, 0, 0.012 * w]) for p in P], (0, 0, w), [(0, 0), (1, 0), (1, 1), (0, 1)], (52, 54, 58))
    for k in range(2):                                       # the tail rotor
        a = 0.6 + k * math.pi / 2
        q = [W(-6.7 + math.cos(a) * r, -0.22, 2.5 + math.sin(a) * r) for r in (-0.95, 0.95)]
        d.tube(METAL, q, 0.05, (230, 230, 226), k=4)
    for y, f in ((1, 1), (-1, -1)):                          # the name on the doors and the white cross on the boom
        n = W(0, y, 0) - W(0, 0, 0)
        for x, w, h, zz, cell, out in ((-0.35, 1.5, 0.42, 1.1, "regha", 0.985), (-4.2, 1.7, 0.28, 1.76, "hb", 0.29)):
            P = [W(x + f * w / 2 * -1 * -1, y * out, zz), W(x - f * w / 2, y * out, zz), W(x - f * w / 2, y * out, zz + h), W(x + f * w / 2, y * out, zz + h)]
            d.quad(CUT, P, n, A.uv(cell), (255, 255, 255))
    M = [W(x, y, 0)[:2] for x, y in ((3.0, -0.65), (3.0, 0.65), (-2.0, 0.65), (-2.0, -0.65))]
    ring = [tuple(np.ravel(F.uv(np.array([*p, 0.0])))) for p in M]
    m.prism(METAL, ring, z + 0.8, z + 2.0, RED)
