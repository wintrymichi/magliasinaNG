"""The churches of Faido (step "faido"): the parish church of Sant'Andrea (1830, its bell tower of 1530) over its stairs on Via San
Gottardo, the oratory of San Bernardino with its small bell gable, San Francesco, the church of the Capuchins' convent.
Measures from swisstopo's surface model (0.5 m), looks from the photos of docs/faido_foto.md.

Frame of Sant'Andrea: u along the nave from the front (south) to the apse, v to the left of it (west), z absolute.
"""
import math

import gottardo_kit as gk
import numpy as np
import shapely
import stazioni_kit as sk
from airolo_kit import PIODE, SLATE, TILES, box, rect
from biasca_paese import band, grooves
from breno import Frame
from faido_case import Palazzo
from faido_kit import GNEISS, Casa, drape
from gottardo_kit import METAL, PLASTER, RUBBLE, SMOOTH, hue
from shapely.geometry import Point, Polygon
from stazioni_kit import CUT, Side, arch, pl

O = (-6453.46, 54040.2)
E = math.radians(78.65)
G0 = 714.0                                  # the terrace before the front
AX, HW = 1.55, 7.1                          # the nave's axis and half its width
CHOIR, END = 21.4, 31.6                     # where the lower roof of the choir begins, where the apse turns in
YELLOW, WHITE, PLAIN = (242, 210, 146), (238, 236, 228), (232, 230, 222)
ROOF = (104, 98, 92)
STONE = (176, 172, 162)


class SantAndrea(Casa):
    N = None
    F = Frame(O, (O[0] + math.cos(E), O[1] + math.sin(E)))
    P = [(-0.2, -5.7), (END + 6.2, -5.7), (END + 6.2, 12.6), (-0.2, 12.6)]
    OLD = [[(5.0, 8.0), (32.8, 8.0), (32.8, 13.8), (5.0, 13.8)], [(6.5, -9.0), (35.0, -11.6), (35.0, -5.0), (6.5, -5.0)], [(-1.2, 7.4), (5.6, 7.4), (5.6, 13.4), (-1.2, 13.4)]]

    def outline(self):
        return shapely.unary_union([Polygon(self.P).buffer(1.1), *[Polygon(q).buffer(0) for q in self.OLD]])

    def draw(self, m, d, A):
        self.nave(m, d, A)
        self.front(m, d, A)
        self.chapels(m, d, A)
        self.tower(m, d, A)
        self.terrace(m, d, A)

    # ------------------------------------------------------------ nave, choir, apse
    def nave(self, m, d, A):
        z0, ze = G0 - 1.6, 730.3
        v0, v1 = AX - HW, AX + HW
        for s, east in ((Side((0, v0), (END, v0)), True), (Side((END, v1), (0, v1)), False)):
            x = lambda u: u if east else END - u
            ops = [(rect(x(u), 723.6, 1.25, 2.5), "vetrata_s") for u in (7.6, 12.0, 17.2, 25.0, 29.0)]
            gk.wall(m, d, A, s, box(0, z0, s.L, ze), ops, PLAIN, reveal=0.3, frame=(WHITE, 0.16, PLASTER))
            band(d, s, ze - 0.45, 0.4, (222, 218, 206), 0.18)
            s.box(d, 0, s.L, z0, G0 + 0.8, pl((196, 192, 182)), 0.05)
        t = np.linspace(-math.pi / 2, math.pi / 2, 8)
        R = [(END + 6.1 * math.cos(a), AX + HW * math.sin(a)) for a in t]
        for a, b in zip(R[:-1], R[1:]):
            s = Side(a, b)
            gk.wall(m, d, A, s, box(0, z0, s.L, ze), [], PLAIN)
            band(d, s, ze - 0.45, 0.4, (222, 218, 206), 0.18)
        k = 0.56                                                  # the nave's roof, the choir's flatter one behind it
        P = [(0.0, v0), (CHOIR, v0), (CHOIR, v1), (0.0, v1)]
        gk.gable(P, (1, 0), ze, ze + k * HW, 0.75).build(m, SLATE, ROOF, trim=(150, 142, 130), soffit=(206, 200, 188))
        kc = 0.4
        Q = [(CHOIR, v0), *R, (CHOIR, v1)]
        S = gk.sides(Q)
        roof = gk.eaves(Q, [ze if s.n[0] > -0.9 else None for s in S], [kc if abs(s.n[1]) > 0.9 else 0.46 for s in S], 0.7)
        roof.build(m, SLATE, ROOF, trim=(150, 142, 130), soffit=(206, 200, 188))
        back = Side((CHOIR, v0), (CHOIR, v1))
        back.panel(m, PLASTER, Polygon([(0, ze), (2 * HW, ze), (HW, ze + k * HW - 0.03)]), pl(PLAIN))

    # ------------------------------------------------------------ the front in two orders
    def front(self, m, d, A):
        s = Side((-0.25, AX + HW), (-0.25, AX - HW))
        L, x = s.L, HW
        z0, zm, zt = G0 - 1.6, 721.9, 729.4                       # the lower order's entablature, the upper one's
        gab = [(0, z0), (L, z0), (L, zt + 0.9), (x, zt + 5.15), (0, zt + 0.9)]
        X = [1.05, 5.05, L - 5.05, L - 1.05]                      # the pilasters
        ops = [(rect(x, G0 + 0.32, 2.0, 4.1), "portone_s"), (rect(x, 723.9, 2.0, 3.35), "vetrata_v"), (Point(x, zt + 2.55).buffer(0.75, 8), "oculo")]
        niches = [((X[0] + X[1]) / 2, 723.9, 1.35, 2.9), ((X[2] + X[3]) / 2, 723.9, 1.35, 2.9)]
        ops += [(arch(*n), "statua") for n in niches]
        gk.wall(m, d, A, s, Polygon(gab), ops, YELLOW, reveal=0.4)
        w = pl(WHITE)
        c = hue(SMOOTH, STONE)
        for e, q in ((0.0, Side((3.0, AX + HW), (-0.25, AX + HW))), (L, Side((-0.25, AX - HW), (0.3, AX - HW)))):      # it turns round the corners
            q.panel(m, PLASTER, box(0, z0, q.L, zt + 0.9), w)
        for p in X:
            for a, b, o in ((G0 + 0.75, zm - 0.6, 0.16), (zm + 1.45, zt - 0.45, 0.14)):
                s.box(d, p - 0.42, p + 0.42, a, b, w, o)
                s.box(d, p - 0.52, p + 0.52, b - 0.32, b, w, o + 0.1)
                s.box(d, p - 0.5, p + 0.5, a, a + 0.28, w, o + 0.07)
            s.box(d, p - 0.55, p + 0.55, G0 - 0.4, G0 + 0.75, c, 0.24, 0.0, SMOOTH)
            s.box(d, p - 0.5, p + 0.5, zm + 0.55, zm + 1.45, w, 0.2)
        s.box(d, 0, L, G0 - 0.4, G0 + 0.55, c, 0.1, 0.0, SMOOTH)
        for z, h, o in ((zm - 0.6, 0.35, 0.18), (zm - 0.25, 0.4, 0.12), (zm + 0.15, 0.18, 0.4), (zm + 0.33, 0.2, 0.55), (zt - 0.45, 0.3, 0.16), (zt - 0.15, 0.55, 0.1), (zt + 0.4, 0.18, 0.4), (zt + 0.58, 0.24, 0.6)):
            s.box(m if o > 0.3 else d, -o * 0.4, L + o * 0.4, z, z + h, w, o)
        a, b, t = np.array([-0.35, zt + 0.82]), np.array([L + 0.35, zt + 0.82]), np.array([x, zt + 5.2])     # the pediment
        for p in (a, b):
            e = (t - p) / np.hypot(*(t - p))
            n = np.array([0, 1.0]) * 0.36
            s.plate(m, Polygon([p, t, t + n, p + n]), w, 0.0, 0.62)
            s.plate(d, Polygon([p, t, t - n * 0.7, p - n * 0.7 + (e * 0.6)]).buffer(0), w, 0.0, 0.3)
        s.archivolt(d, x, zt + 1.8, 1.5, 1.5, w, 0.2, 0.12, key=False)
        for n in niches:
            s.archivolt(d, *n, w, 0.2, 0.12, foot=0.0)
            s.box(d, n[0] - 0.95, n[0] + 0.95, n[1] - 0.25, n[1], w, 0.3)
        for q, k in ((ops[0][0], G0 + 0.3), (ops[1][0], 723.9)):  # the portal, the big window
            x0, a, x1, b = q.bounds
            mt, cl = (SMOOTH, c) if q is ops[0][0] else (PLASTER, w)
            s.plate(d, box(x0 - 0.36, a, x1 + 0.36, b + 0.36).difference(q), cl, 0.0, 0.16, mt)
            s.box(d, x0 - 0.45, x1 + 0.45, b + 0.5, b + 0.68, cl, 0.42, 0.0, mt)
            s.box(d, x0 - 0.4, x1 + 0.4, b + 0.36, b + 0.5, cl, 0.2, 0.0, mt)
        s.fill(d, A, "affresco", box(x - 1.45, G0 + 5.25, x + 1.45, zm - 0.72), 0.02)
        for i in (0, 2):                                          # the side panels: lined below, a painted field above
            a, b = X[i] + 0.55, X[i + 1] - 0.55
            for z in np.arange(G0 + 1.2, G0 + 4.3, 0.62):
                s.panel(d, PLASTER, box(a, z, b, z + 0.05), pl((206, 178, 96)), 0.012)
            f = box((a + b) / 2 - 0.95, G0 + 4.6, (a + b) / 2 + 0.95, zm - 0.75)
            s.plate(d, f.buffer(0.1, join_style="mitre").difference(f), w, 0.0, 0.05)
            s.fill(d, A, "affresco_l", f, 0.02)
        for a, b in ((X[1] + 0.55, x - 1.5), (x + 1.5, X[2] - 0.55)):
            for z in np.arange(G0 + 1.2, G0 + 4.3, 0.62):
                s.panel(d, PLASTER, box(a, z, b, z + 0.05), pl((206, 178, 96)), 0.012)

    # ------------------------------------------------------------ the low chapels and the sacristy along both sides
    def chapels(self, m, d, A):
        v0, v1 = AX - HW, AX + HW
        for u0, u1, w, ze, zr in ((6.1, 15.2, v1 + 3.4, 720.7, 722.7), (19.4, 31.6, v1 + 3.3, 721.8, 723.0), (7.4, 15.1, v0 - 2.8, 719.5, 721.7), (19.4, 24.4, v0 - 2.9, 721.0, 722.8),
                                  (24.4, 34.4, v0 - 5.2, 721.8, 723.8)):
            west = w > 0
            P = gk.ccw([(u0, v1 - 0.05), (u1, v1 - 0.05), (u1, w), (u0, w)] if west else [(u0, w), (u1, w), (u1, v0 + 0.05), (u0, v0 + 0.05)])
            k = (zr - ze) / abs(w - (v1 if west else v0))
            line = ((u1, w), (u0, w)) if west else ((u0, w), (u1, w))
            roof = gk.Roof(P, [(*line, ze, k)], 0.4)
            for s in gk.sides(P):
                if s.n[1] * (1 if west else -1) < -0.9:
                    continue
                g = max(self.g(*s.uv(q, 0.5)) for q in (0.3, s.L / 2, s.L - 0.3))
                ops = []
                if abs(s.n[1]) > 0.9:
                    n = max(1, round(s.L / 4.4))
                    ops = [(arch((i + 0.5) * s.L / n, ze - 2.6, 1.9, 1.35, rise=0.94), "lunetta") for i in range(n)]
                    if u0 > 19:
                        ops[-1 if west else 0] = (rect((n - 0.5 if west else 0.5) * s.L / n, max(g, ze - 4.6) + 0.1, 1.1, 2.1), "porta_l")
                gk.wall(m, d, A, s, roof.under(s, min(self.g(*q) for q in P) - 1.0), ops, PLAIN, reveal=0.25, frame=((214, 210, 198), 0.14, PLASTER))
                s.box(d, 0, s.L, g - 1.5, g + 0.6, pl((190, 186, 176)), 0.04)
            roof.build(m, PIODE, (120, 114, 106), trim=(140, 132, 120), soffit=(196, 190, 178))

    # ------------------------------------------------------------ the bell tower of 1530
    def tower(self, m, d, A):
        u0, u1, v0, v1 = -0.05, 4.45, 8.2, 12.55
        P = gk.ccw([(u0, v0), (u1, v0), (u1, v1), (u0, v1)])
        z0, ze = min(self.g(*p) for p in P) - 1.0, 740.4
        for s in gk.sides(P):
            x = s.L / 2
            south, west, east = s.n[0] < -0.9, s.n[1] > 0.9, s.n[1] < -0.9
            low = z0 if not east else 720.0
            z = lambda h: G0 + h
            ops = [(arch(x, z(h), 1.15, 1.9), "campana") for h in (20.6, 23.4)]
            if not east or True:
                ops += [(arch(x + q, z(15.7), 0.55, 1.55), "nero") for q in (-0.36, 0.36)]
            if south or west:
                ops += [(arch(x, z(10.4), 0.85, 1.75), "nero"), (rect(x, z(6.0), 0.28, 0.9), "nero")]
            if s.n[0] > 0.9:
                ops.append((rect(x, z(4.4), 0.3, 0.9), "nero"))
            ops = [q for q in ops if q[0].bounds[1] > low + 0.2]
            sh = box(0, low, s.L, ze)
            gk.wall(m, d, A, s, sh, ops, (234, 232, 226), reveal=0.45, frame=((206, 200, 188), 0.1, SMOOTH))
            for h in (15.0, 20.0):
                band(m, s, z(h), 0.16, (214, 208, 196), 0.12, -0.12, s.L + 0.12)
            band(m, s, ze - 0.4, 0.4, (222, 218, 208), 0.22, -0.22, s.L + 0.22)
            for a in (0.0, s.L - 0.5):                            # flat strips up the corners
                s.plate(d, box(a, max(low, z(15.2)), a + 0.5, ze - 0.4), pl((240, 238, 232)), 0.0, 0.06)
            if south or west:
                s.fill(d, A, "orologio", Point(x, z(18.7)).buffer(1.05, 10), 0.03, CUT)
            for zz in (20.6, 23.4):                               # a railing in the arches
                s.box(d, x - 0.57, x + 0.57, z(zz) + 0.55, z(zz) + 0.6, (60, 60, 62), -0.1, -0.14, METAL)
            if low < 730:
                s.box(d, 0, s.L, low, G0 + 0.7, pl((196, 192, 182)), 0.05)
        c = np.array([(u0 + u1) / 2, (v0 + v1) / 2])
        # the eaves: a flat skirt, then the steep eight-sided spire of green copper
        def ring(r, z, k=8):
            t = np.radians(22.5 + np.arange(k) * 45)
            return [(*(c + r / math.cos(math.pi / 8) * np.array([math.cos(a), math.sin(a)])), z) for a in t]
        sq = lambda r, z: [(*(c + r * np.array(q)), z) for q in ((1, .414), (.414, 1), (-.414, 1), (-1, .414), (-1, -.414), (-.414, -1), (.414, -1), (1, -.414))]
        w = (u1 - u0) / 2 + 0.85
        corner = [(*(c + w * np.array(q)), ze + 0.02) for q in ((1, .5), (1, 1), (-1, 1), (-1, .5), (-1, -.5), (-1, -1), (1, -1), (1, -.5))]
        green, dark = (118, 132, 116), (98, 100, 92)
        rings = [corner, sq(1.55, ze + 1.15), ring(1.05, ze + 2.0), ring(0.5, ze + 5.0), ring(0.06, ze + 7.4)]
        for A_, B_, col in zip(rings[:-1], rings[1:], (dark, dark, green, green)):
            for i in range(8):
                p, q, r, t = (np.array(v) for v in (A_[i], A_[(i + 1) % 8], B_[(i + 1) % 8], B_[i]))
                o = (p + q + r + t)[:2] / 4 - c
                m.face(gk.SHEET, p, q, r, t, (*o, 0.8 * np.hypot(*o)), hue(gk.SHEET, col), 4.0)
        q = [np.array(p) for p in ((c + w * np.array(k)) for k in ((-1, -1), (1, -1), (1, 1), (-1, 1)))]
        m.face(PLASTER, *[(*p, ze) for p in q], (0, 0, -1), pl((196, 190, 178)), 4.0)
        for i in range(4):
            a, b = q[i], q[(i + 1) % 4]
            o = (a + b) / 2 - c
            m.face(METAL, (*a, ze - 0.12), (*b, ze - 0.12), (*b, ze + 0.06), (*a, ze + 0.06), (*o, 0), (110, 104, 94))
        top = ze + 7.4
        d.tube(METAL, [d.F.W(*c, top - 0.2), d.F.W(*c, top + 1.5)], 0.045, (70, 70, 72), 6)
        d.tube(METAL, [d.F.W(*c, top + 0.05), d.F.W(*c, top + 0.4)], 0.17, (150, 130, 80), 8)
        d.tube(METAL, [d.F.W(c[0], c[1] - 0.35, top + 1.1), d.F.W(c[0], c[1] + 0.35, top + 1.1)], 0.04, (70, 70, 72), 6)

    # ------------------------------------------------------------ the terrace and its stairs
    STEPS = (-2.7, 7, 0.36)                     # the edge of the terrace, the steps, their depth
    SPAN = (-9.4, 12.2)

    def terrace(self, m, d, A):
        e, n, t = self.STEPS
        v0, v1 = self.SPAN
        col = hue(SMOOTH, (150, 146, 136))
        drape(m, box(e, v0, -0.2, v1), lambda u, v: max(self.g(u, v), G0 - 0.08), (164, 158, 148), gk.SMOOTH, up=0.06)
        zt = G0 + 0.0
        for a, b in zip(np.linspace(v0, v1, 7)[:-1], np.linspace(v0, v1, 7)[1:]):      # the street falls along them: each stretch meets it
            zb = min(self.g(e - n * t, v) for v in (a, (a + b) / 2, b))
            k = max(1, int(math.ceil((zt - zb) / 0.17)))
            for i in range(min(k, n)):
                z = zt - i * 0.17
                m.box(SMOOTH, e - (i + 1) * t + (t if i == 0 else 0) - (0.0 if i else t), e - i * t + 0.02, a, b, zb - 0.6, z, col, 2.0, skip=("-z", "+u"))


# ------------------------------------------------------------------ San Bernardino
class SanBernardino(Palazzo):
    """The oratory of San Bernardino (1608?): rough white walls under a steep roof of stone slabs, the portal with its broken pediment."""
    N, WALL, FRONT = 137, (236, 234, 226), (-0.15, -0.99)
    OPT = dict(roof=(PIODE, (104, 98, 90)), over=0.95)

    def openings(self, s, g, main):
        x = s.L / 2
        if main:
            return [(arch(x, g + 0.55, 1.15, 2.2), "nero"), (rect(x - 2.0, g + 1.5, 0.55, 0.7), "grata"), (rect(x + 2.0, g + 1.5, 0.55, 0.7), "grata")]
        return [(rect(s.L * 0.45, self.eaves - 1.3, 0.6, 0.8), "grata")] if s.L > 5 and self.free(s) else []

    def dress(self, m, d, A, s, shape, ops, g, main):
        if not main:
            return
        c, x, z = hue(SMOOTH, (176, 160, 138)), s.L / 2, g + 0.55
        for q in (-1, 1):
            s.box(d, x + q * 0.86 - 0.2, x + q * 0.86 + 0.2, z, z + 0.5, c, 0.3, 0.0, SMOOTH)
            s.column(d, x + q * 0.86, z + 0.5, z + 2.35, pl((186, 170, 148)), 0.12, 0.14, 8)
        s.archivolt(d, x, z, 1.15, 2.2, c, 0.16, 0.08, foot=1.6)
        s.box(d, x - 1.18, x + 1.18, z + 2.35, z + 2.68, c, 0.3, 0.0, SMOOTH)
        s.box(d, x - 1.32, x + 1.32, z + 2.68, z + 2.82, c, 0.42, 0.0, SMOOTH)
        for q in (-1, 1):                                         # the two halves of the broken pediment
            s.plate(d, Polygon([(x + q * 1.32, z + 2.82), (x + q * 0.42, z + 2.82), (x + q * 0.42, z + 3.35), (x + q * 0.52, z + 3.42)]), c, 0.0, 0.36, SMOOTH)
        s.fill(d, A, "stemma", box(x - 0.3, z + 2.86, x + 0.3, z + 3.75), 0.2)
        s.plate(d, box(x - 0.34, z + 2.82, x + 0.34, z + 3.8), c, 0.0, 0.19, SMOOTH)
        s.archivolt(d, x, z + 2.7, 0.95, 1.6, c, 0.15, 0.14, key=False)
        self.steps(m, s, x, 1.6, z, g, 3)
        s.panel(d, METAL, Polygon([(x + 1.2, g + 5.2), (x + 0.2, g + 5.45), (x + 0.25, g + 4.6), (x + 1.15, g + 4.6)]), (206, 198, 180), 0.012)      # a trace of painting
        r = lambda f: self.roof.near(s, f)
        for f in (0.08, 0.5, 0.92):                               # the purlins
            z = r(f * s.L)
            d.tube("mp_kit_legno", [d.F.W(*s.uv(f * s.L, 0.0), z - 0.3), d.F.W(*s.uv(f * s.L, 0.9), z - 0.28)], 0.11, hue("mp_kit_legno", (76, 58, 46)), 6)
        self.bell_gable(m, d, A, s)
        self.wall_east(m, d, s)

    def bell_gable(self, m, d, A, s):
        """The white bell gable over the right end of the front."""
        a, b, zt = 0.70 * s.L, 0.97 * s.L, 727.0
        f = Side(s.uv(a, -0.35), s.uv(b, -0.35))
        k = Side(s.uv(b, -1.5), s.uv(a, -1.5))
        z0 = min(self.roof.near(s, q * s.L) or 722 for q in (0.72, 0.95)) - 0.9
        w = f.L
        for q in (f, k):
            gk.wall(m, d, A, q, box(0, z0, w, zt), [(arch(w / 2, zt - 1.75, 0.95, 1.45), "campana")], self.wall, reveal=0.25)
        for p, q in ((k.b, f.a), (f.b, k.a)):
            Side(p, q).panel(m, PLASTER, box(0, z0, np.hypot(*(q - p)), zt), pl(self.wall))
        P = [f.a, f.b, k.a, k.b]
        gk.gable(P, f.n, zt, zt + 0.35, 0.28).build(m, PIODE, (112, 106, 98), th=0.1)

    def wall_east(self, m, d, s):
        """The terrace wall of rough stone that goes on to the next house, a railing on it."""
        a, b = s.uv(s.L + 0.1, 0.0), np.array(self.V.uv((-6500.7, 54055.3))[0])
        w = Side(a, b)
        z = [self.g(*w.uv(x, 0.6)) for x in np.linspace(0, w.L, 9)]
        top = z[0] + 2.15
        q = Polygon([(0, z[0] - 0.8)] + [(x, h - 0.8) for x, h in zip(np.linspace(0, w.L, 9), z)] + [(w.L, top), (0, top)]).buffer(0)
        w.plate(m, q, hue(RUBBLE, (132, 126, 114)), -0.45, 0.0, RUBBLE, 3.0)
        Side(w.b - 0.45 * w.n, w.a - 0.45 * w.n).panel(m, RUBBLE, box(0, z[-1] - 0.5, w.L, top), hue(RUBBLE, (132, 126, 114)), 0.0, 3.0)
        w.box(m, 0, w.L, top, top + 0.08, hue(SMOOTH, GNEISS), 0.05, -0.5, SMOOTH)
        sk.rail(m, d, [tuple(w.uv(0.1, -0.25)), tuple(w.uv(w.L - 0.1, -0.25))], top + 0.08, 0.9, (92, 96, 92))


# ------------------------------------------------------------------ the Capuchins
class SanFrancesco(Palazzo):
    """San Francesco, the church of the convent (1607): salmon fields between white strips, the baroque window, a low wing with an arch
    at both sides, the iron cross on the gable."""
    N, WALL, FRONT = 136, (226, 134, 110), (-0.72, -0.69)
    OPT = dict(roof=(PIODE, (112, 106, 98)), over=0.6)

    def openings(self, s, g, main):
        if main:
            x = s.L / 2
            return [(rect(x, g + 0.15, 1.45, 2.4), "porta_n"), (rect(x, g + 5.0, 1.15, 1.75), "fin_v")]
        return [(rect(x, self.eaves - 2.3, 0.8, 1.5), "fin_g") for x in np.arange(2.5, s.L - 1.5, 4.0)] if s.L > 5 and self.free(s) else []

    def draw(self, m, d, A):
        super().draw(m, d, A)

    def dress(self, m, d, A, s, shape, ops, g, main):
        if not main:                                              # the sides are plain white
            holes = shapely.unary_union([q for q, _ in ops]) if ops else Polygon()
            s.plate(d, shape.difference(holes), pl((234, 230, 220)), 0.0, 0.015)
            return
        w, L, x = pl((240, 236, 226)), s.L, s.L / 2
        inner = shape.buffer(-0.75, join_style="round")
        lo = inner.intersection(box(-9, g - 2, 99, g + 4.0)).buffer(-0.35).buffer(0.35)
        hi = inner.intersection(box(-9, g + 4.55, 99, 999)).buffer(-0.35).buffer(0.35)
        frame = shape.difference(lo).difference(hi).difference(shapely.unary_union([q for q, _ in ops])).difference(box(0.8, g - 5, L - 0.8, g + 1.0))
        s.plate(d, frame, w, 0.0, 0.07)
        c = hue(SMOOTH, (140, 134, 124))
        q = ops[0][0]
        s.plate(d, q.buffer(0.32, join_style="mitre").difference(q).difference(box(-9, 0, 99, g + 0.1)), c, 0.0, 0.12, SMOOTH)
        x0, z0, x1, z1 = ops[1][0].bounds
        orn = Polygon([(x0 - 0.3, z0 - 0.25), (x1 + 0.3, z0 - 0.25), (x1 + 0.3, z1), (x1 + 0.5, z1 + 0.25), (x1 + 0.1, z1 + 0.45), (x, z1 + 0.95), (x0 - 0.1, z1 + 0.45), (x0 - 0.5, z1 + 0.25), (x0 - 0.3, z1)])
        s.plate(d, orn.difference(ops[1][0]), w, 0.0, 0.12)
        self.steps(m, s, x, 2.2, g + 0.15, g, 1)
        for a in (0.42, L - 0.42):
            s.box(d, a - 0.42, a + 0.42, g - 0.4, g + 1.1, w, 0.14)
            s.box(d, a - 0.5, a + 0.5, g + 1.1, g + 1.25, w, 0.2)
        top = max(p[1] for p in shape.exterior.coords)
        t = s.uv(max(shape.exterior.coords, key=lambda p: p[1])[0], 0.3)
        d.tube(METAL, [d.F.W(*t, top), d.F.W(*t, top + 0.6)], 0.14, (120, 116, 108), 8)
        d.tube(METAL, [d.F.W(*t, top + 0.4), d.F.W(*t, top + 2.0)], 0.04, (52, 50, 48), 6)
        for h, r in ((1.35, 0.36), (1.7, 0.22)):
            a, b = t - s.d * r, t + s.d * r
            d.tube(METAL, [d.F.W(*a, top + h), d.F.W(*b, top + h)], 0.03, (52, 50, 48), 6)
        for right in (0, 1):                                      # the wings: a thin screen each, its top a hollow curve
            W = 5.0
            k = Side(s.uv(L + 0.02, 0.0), s.uv(L + W, 0.0)) if right else Side(s.uv(-W, 0.0), s.uv(-0.02, 0.0))
            f = lambda q: q if right else k.L - q
            gg = min(self.g(*k.uv(q, 0.6)) for q in (0.3, k.L / 2, k.L - 0.3))
            u = np.linspace(0, k.L, 9)
            crown = [(f(q), g + 5.3 + 1.7 * (1 - q / k.L) ** 2) for q in u]
            sh = Polygon([(f(0), gg - 1.0), *crown, (f(k.L), gg - 1.0)]).buffer(0)
            ops_w = [(arch(k.L / 2, max(g, gg) + 0.1, 2.3, 2.7), None), (arch(k.L / 2, g + 3.6, 0.9, 1.4), "fin_v")]
            gk.wall(m, d, A, k, sh, ops_w, self.wall, reveal=0.35)
            rim = sh.difference(sh.buffer(-0.28, join_style="mitre")).difference(box(-9, 0, 99, g + 0.4)).difference(ops_w[0][0])
            k.plate(d, rim, w, 0.0, 0.06)
            k.plate(d, ops_w[1][0].buffer(0.18).difference(ops_w[1][0]), w, 0.0, 0.08)
            k.archivolt(d, k.L / 2, max(g, gg) + 0.1, 2.3, 2.7, w, 0.2, 0.07, key=False)
            r = Side(k.b - 0.4 * k.n, k.a - 0.4 * k.n)
            r.panel(m, PLASTER, shapely.affinity.scale(sh, -1, 1, origin=(k.L / 2, 0)).difference(shapely.affinity.scale(ops_w[0][0], -1, 1, origin=(k.L / 2, 0))), pl((226, 222, 212)))
            for (a, za), (b, zb) in zip(crown[:-1], crown[1:]):   # its coping of slabs
                m.face(SMOOTH, (*k.uv(a, 0.15), za), (*k.uv(b, 0.15), zb), (*k.uv(b, -0.5), zb + 0.05), (*k.uv(a, -0.5), za + 0.05), (0, 0, 1), hue(SMOOTH, (128, 122, 112)), 2.0)
            e = k.uv(f(k.L), 0.0) + 0.0
            q = Side(e, e - 0.4 * k.n) if right else Side(e - 0.4 * k.n, e)
            q.panel(m, PLASTER, box(0, gg - 1, 0.4, g + 5.3), pl(self.wall))


CASE = [SanBernardino, SanFrancesco]
__all__ = ["CASE", "SantAndrea", "TILES", "grooves"]
