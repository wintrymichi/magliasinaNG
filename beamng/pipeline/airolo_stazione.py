"""The station square of Airolo (step "airolo"): the yellow station of 1882 with its raised middle, the canopies, the light
blue dairy beside it, the goods shed, the gneiss building across the ramp, the monument to the men who died building the
railway tunnel (Vincenzo Vela's relief), the sign pillars of the shops."""
import airolo_paese as pa
import gottardo_kit as gk
import numpy as np
import shapely
import stazioni_kit as sk
from airolo_kit import METAL, SLATE, SMOOTH, Casa, Side, box, data, uv
from airolo_paese import GREY, House, N, W
from airolo_portale import BETON
from gottardo_kit import RUBBLE, hue
from shapely.geometry import Point, Polygon
from stazioni_kit import CUT, PLASTER, pl

GRANITE = (166, 164, 158)
SBR = (206, 30, 40)
BLUE = (146, 184, 208)

pa.TABLE.update({
    371: ((238, 224, 150), GREY, N, "w w p w w w p w w", dict(base=(0.7, (150, 148, 142)), frame=(168, 166, 160), pitch=2.9)),
    70: (BLUE, None, N, "w w w - p w w", dict(win=(1.0, 0.9))),
    26: ((206, 196, 172), None, N, "v v v", dict(pitch=3.0)),
    7: ((206, 198, 180), None, N, "G w G w G w G", dict(pitch=4.5, base=(0.8, (150, 148, 142)), over=1.3)),
    92: ((128, 130, 124), None, W, "w -", dict(mat=RUBBLE, pitch=3.4, over=0.8)),
})
pa.ROOFS.update({k: (SLATE, (112, 108, 104)) for k in (371, 26, 7, 92)})
pa.ROOFS[70] = (PLASTER, (150, 156, 160))
pa.BLOCKS.update({
    371: [(*pa.ridge([(-39.6, -82.8), (-23.2, -83.2), (-23.2, -73.5), (-39.8, -73.0)], 1150.3, 1152.1), {}),
          (*pa.hipped([(-23.2, -83.3), (-14.4, -83.6), (-14.4, -71.7), (-23.2, -71.4)], 1153.5, 0.16), dict(ground="- d -", over=0.7)),
          (*pa.ridge([(-14.4, -83.5), (0.0, -84.1), (0.2, -73.6), (-14.4, -73.2)], 1150.0, 1152.1), dict(ground="w d w w"))],
    70: [(*pa.flat([(0.6, -83.6), (37.6, -84.8), (37.8, -76.0), (0.8, -74.6)], 1146.2), {})],
    26: [(*pa.ridge([(38.0, -85.2), (54.8, -85.6), (54.8, -76.3), (38.0, -75.8)], 1150.0, 1152.1), {})],
})


class Stazione(House):
    """The western block has the name on its gable, the middle one the clock."""

    def draw(self, m, d, A):
        super().draw(m, d, A)
        if self.BLOCK == 2:
            return
        Sd = gk.sides(self.P)
        w = max(Sd, key=lambda s: s.L * (s.n[0] < -0.8))
        n = max(Sd, key=lambda s: s.L * (s.n[1] > 0.8))
        # the station's name on the gable, on its own bracket, and the round clock on the street side
        if self.BLOCK == 0:
            self.name(m, d, A, w, w.L * 0.45, self.gmax + 5.9)
            s = max(Sd, key=lambda s: s.L * (s.n[1] < -0.8))
            self.name(m, d, A, s, s.L * 0.4, self.gmax + 2.35)
            return
        p = n.uv(n.L * 0.62, 0.55)
        sk.clock(m, d, A, *p, self.gmax + 4.9, 0.5)
        d.tube(METAL, [d.F.W(*n.uv(n.L * 0.62, 0.0), self.gmax + 4.9), d.F.W(*p, self.gmax + 4.9)], 0.05, (52, 54, 58), 6)

    @staticmethod
    def name(m, d, A, s, x, z, w=2.9):
        s.box(m, x - w / 2, x + w / 2, z, z + 0.52, (30, 40, 96), 0.2, 0.0, METAL)
        s.fill(d, A, "airolo", box(x - w / 2, z, x + w / 2, z + 0.52), 0.21)


class Caseificio(House):
    """The dairy: a long light blue box, a taller end with the name, three flags."""

    def draw(self, m, d, A):
        super().draw(m, d, A)
        n = max(gk.sides(self.P), key=lambda s: s.L * (s.n[1] > 0.8))
        z = self.roof.T[..., 2].max()
        L = min(7.5, n.L * 0.35)
        s = Side(n.uv(0.0), n.uv(L))
        for q in (s, Side(s.b - s.n * 0.35, s.a - s.n * 0.35)):
            q.panel(m, PLASTER, box(0, z - 0.4, L, z + 2.1), pl(self.wall))
        for q in (Side(s.a - s.n * 0.35, s.a), Side(s.b, s.b - s.n * 0.35)):
            q.panel(m, PLASTER, box(0, z - 0.4, 0.35, z + 2.1), pl(self.wall))
        s.box(m, -0.05, L + 0.05, z + 2.1, z + 2.18, (196, 200, 202), 0.05, -0.4, METAL)
        s.fill(d, A, "beeeh", box(0.6, z - 0.1, L - 0.6, z + 1.7), 0.12, CUT)
        n.fill(d, A, "yogurt", box(L + 0.6, z - 0.75, min(L + 8.6, n.L - 0.3), z - 0.2), 0.05, CUT)
        for i in range(3):
            p = n.uv(L + 1.0 + 1.6 * i, -0.5)
            d.tube(METAL, [d.F.W(*p, z), d.F.W(*p, z + 3.6)], 0.035, (226, 228, 230), 6)
            t = Side(p, p + n.d * 0.9)
            for q in (t, Side(t.b, t.a)):
                q.fill(d, A, ("bandiera_ch", "bandiera_ti", "bandiera_ch")[i], box(0.02, z + 2.0, 0.92, z + 3.5), 0.004)


class Merci(House):
    """The goods shed: gates under a deep roof, a loading platform on the street side."""
    N = 7

    def draw(self, m, d, A):
        super().draw(m, d, A)
        for s in gk.sides(self.P):
            if s.L > 15:
                g = min(self.g(*s.uv(x, 0.8)) for x in (1, s.L / 2, s.L - 1))
                for x in np.arange(2.5, s.L - 1, 4.6):            # the struts under the eaves
                    d.tube(METAL, [d.F.W(*s.uv(x, 0.0), self.eaves - 1.5), d.F.W(*s.uv(x, 1.2), self.eaves - 0.35)], 0.07, (104, 84, 66), 6)
                    s.box(d, x - 0.22, x + 0.22, g, self.eaves - 0.5, pl((190, 182, 166)), 0.1)


class Gneiss(House):
    """Grey gneiss blocks, a white barred bay, a band of pierced blocks, a mast."""
    N = 92

    def draw(self, m, d, A):
        super().draw(m, d, A)
        s = max(gk.sides(self.P), key=lambda s: s.L * (s.n[0] < -0.8))
        g = self.gmax
        s.box(m, s.L * 0.2, s.L * 0.2 + 2.6, g + 1.5, g + 3.2, pl((224, 222, 214)), 0.45, 0.0)
        s.fill(d, A, "vetrina_l", box(s.L * 0.2 + 0.12, g + 1.65, s.L * 0.2 + 2.48, g + 3.05), 0.46)
        for i in range(5):
            s.box(d, s.L * 0.2 + 3.1 + 0.8 * i, s.L * 0.2 + 3.75 + 0.8 * i, g + 2.2, g + 2.9, (70, 72, 70), 0.02, 0.0, METAL)


class Tettoia(Casa):
    """The canopies of the station (survey roof, flat): dark steel posts, a boarded ceiling."""
    N = 422
    OVER = 0.0
    HOUSES = (371, 70, 26, 7)
    COL, POST = (104, 98, 92), (74, 66, 60)

    def outline(self):
        return Polygon(self.P).buffer(0.8)

    def draw(self, m, d, A):
        solid = shapely.unary_union([Polygon(uvk(k)) for k in self.HOUSES]).buffer(0.15)
        free = Polygon(self.P).buffer(0).difference(solid)
        z = float(np.median(self.roof.T[..., 2][self.roof.T[..., 2] < 1149.0]))
        for g in sk._polys(free):
            if g.area < 4:
                continue
            P = np.array(shapely.geometry.polygon.orient(g).exterior.coords)[:-1]
            sk.m_flat(m, METAL, g, z, self.COL)
            sk.m_flat(m, PLASTER, g, z - 0.32, pl((176, 160, 138)), 4.0, up=False)
            m.ring(METAL, P, z - 0.32, z, self.POST)
        self.posts(m, d, A, free, z - 0.32)

    def posts(self, m, d, A, free, z):
        u0, v0, u1, v1 = free.bounds
        for u in np.arange(u0 + 1.2, u1, 6.5):
            c = free.intersection(shapely.LineString([(u, v0 - 1), (u, v1 + 1)]))
            for ln in getattr(c, "geoms", [c]):
                if ln.geom_type != "LineString" or ln.length < 1.8:
                    continue
                a, b = sorted(q[1] for q in ln.coords)
                for v in {a + 1.1} if b - a < 7 else {a + 1.1, b - 1.1}:
                    self.post(m, d, u, v, z, a, b)

    def post(self, m, d, u, v, z, a, b):
        g = self.g(u, v)
        m.box(METAL, u - 0.09, u + 0.09, v - 0.09, v + 0.09, g - 0.2, z, self.POST, skip=("-z", "+z"))
        m.box(METAL, u - 0.17, u + 0.17, v - 0.17, v + 0.17, g - 0.2, g + 0.3, (120, 118, 112), skip=("-z",))
        m.box(METAL, u - 0.06, u + 0.06, a + 0.1, b - 0.1, z - 0.24, z, self.POST, skip=("+z",))


class Marciapiede(Tettoia):
    """The long roof over the middle platform on one row of T posts."""
    N = 372
    HOUSES = (371,)
    COL, POST = (116, 104, 94), (92, 66, 54)

    def posts(self, m, d, A, free, z):
        r = np.array(free.minimum_rotated_rectangle.exterior.coords)[:4]
        e = [np.hypot(*(r[(i + 1) % 4] - r[i])) for i in range(4)]
        i = int(np.argmax(e))
        a, b = (r[i] + r[i - 1]) / 2, (r[(i + 1) % 4] + r[(i + 2) % 4]) / 2
        L, w = e[i], min(e)
        t = (b - a) / L
        for x in np.arange(3.0, L - 1, 8.4):
            p = a + t * x
            g = self.g(*p)
            m.box(METAL, p[0] - 0.13, p[0] + 0.13, p[1] - 0.13, p[1] + 0.13, g - 0.3, z, self.POST, skip=("-z", "+z"))
            m.box(METAL, p[0] - 0.24, p[0] + 0.24, p[1] - 0.24, p[1] + 0.24, g - 0.3, g + 0.35, (150, 146, 138), skip=("-z",))
            for q in (1, -1):                                     # the arms, thin at their ends
                c = p + q * np.array([-t[1], t[0]]) * (w / 2 - 0.3)
                for k in (1, -1):
                    m.face(METAL, (*(p + k * t * 0.06), z - 0.6), (*(c + k * t * 0.06), z - 0.12), (*(c + k * t * 0.06), z), (*(p + k * t * 0.06), z),
                           (*(k * t), 0), self.POST)
        s = Side(a, b)
        s.box(m, 0.4, L - 0.4, z - 0.22, z, self.POST, 0.07, -0.07, METAL)
        Side(b, a).box(m, 0.4, L - 0.4, z - 0.22, z, self.POST, 0.07, -0.07, METAL)
        for x in (L * 0.25, L * 0.7):
            q = a + t * x
            sk.two_faced(m, d, A, "airolo", q[0], q[1], z - 0.9, 2.6, 0.46, axis="v")


def uvk(k):
    return uv(*data()["case"][str(k)]["poly"])


class Pezzo(Casa):
    """What stands free on the square: it cuts nothing but the props in its place."""
    C = (0.0, 0.0)
    R = 1.0

    def outline(self):
        return Point(self.C).buffer(0.05)

    def prop_outline(self):
        return Point(self.C).buffer(self.R)


class Monumento(Pezzo):
    """The monument to the victims of the tunnel (1882, set up here in 1932): a granite block on two steps, the bronze
    relief to the south, the inscription to the street."""
    C = (-62.85, -67.1)                                           # from the orthophoto, on the island of the bus loop
    R = 7.0

    def draw(self, m, d, A):
        t = np.array([1.0, -0.015])
        n = np.array([0.015, 1.0])
        c = np.array(self.C)
        corners = [c + a * t * 6.45 + b * n for a in (-1, 0, 1) for b in (-3.6, 2.2)]
        g, gt = min(self.g(*p) for p in corners), max(self.g(*p) for p in corners)
        stone = hue(SMOOTH, GRANITE)

        def block(hl, v0, v1, z0, z1, under=False):
            P = [c + a * t * hl + b * n for a, b in ((-1, v0), (1, v0), (1, v1), (-1, v1))]
            for i in range(4):
                s = Side(P[i], P[(i + 1) % 4])
                s.panel(m, SMOOTH, box(0, z0, s.L, z1), stone, 0.0, 2.0)
            sk.m_flat(m, SMOOTH, Polygon(P), z1, stone, 2.0)
            if under:
                sk.m_flat(m, SMOOTH, Polygon(P), z0, stone, 2.0, up=False)
            return P
        block(6.45, -3.6, 2.2, g - 0.4, gt + 0.16)                # the terrace of granite slabs
        block(4.7, -2.2, 1.65, gt, gt + 0.5)
        block(3.9, -1.55, 1.35, gt + 0.5, gt + 0.95)
        P = block(3.4, -1.05, 0.95, gt + 0.95, gt + 5.0)
        block(3.6, -1.25, 1.15, gt + 5.0, gt + 5.45, under=True)
        front, back = Side(P[0], P[1]), Side(P[2], P[3])
        r = box(1.7, gt + 1.9, 5.1, gt + 4.6)
        front.plate(m, r.buffer(0.14, join_style="mitre").difference(r), hue(SMOOTH, (190, 188, 180)), 0.0, 0.1, SMOOTH)
        front.fill(m, A, "vela", r, 0.03)
        front.fill(d, A, "vela_scritta", box(1.2, gt + 1.15, 5.6, gt + 1.7), 0.012, CUT)
        back.fill(d, A, "vela_retro", box(0.7, gt + 1.6, 6.1, gt + 4.7), 0.012, CUT)
        for s in (front, back):                                   # the joints of the granite courses
            for z in np.arange(gt + 1.75, gt + 4.9, 0.8):
                s.panel(d, SMOOTH, box(0, z, s.L, z + 0.025).difference(r if s is front else Polygon()), hue(SMOOTH, (120, 118, 112)), 0.006)
        for a, cell in ((-1, "bandiera_ti"), (1, "bandiera_ch")):
            p = c + a * t * 6.0
            z = self.g(*p)
            m.tube(METAL, [m.F.W(*p, z - 0.2), m.F.W(*p, z + 8.0)], 0.06, (214, 216, 218), 8)
            s = Side(p, p + np.array([0.9, 0.35]) / 0.966 * 1.7)
            for q in (s, Side(s.b, s.a)):
                q.fill(d, A, cell, box(0.05, z + 6.2, 1.7, z + 7.85), 0.004)


class Fantasma(Casa):
    """Nothing: the survey has a roof of 47 x 21 m hanging in the air, 25 m over the meadow south of the tracks, without
    walls under it and without anything in the height model. It goes."""
    ZLO = 1160.0

    def outline(self):
        return box(61.0, -146.0, 112.0, -120.0)

    def draw(self, m, d, A):
        pass


class Totem(Pezzo):
    """A tall lit pillar with the names of the shops, on a concrete foot."""
    R = 1.6

    def draw(self, m, d, A):
        u, v = self.C
        z = min(self.g(u + a, v + b) for a in (-0.6, 0.6) for b in (-0.4, 0.4))
        m.box(BETON, u - 0.75, u + 0.75, v - 0.4, v + 0.4, z - 0.3, z + 0.95, hue(BETON, (150, 148, 142)), 4.0, skip=("-z",))
        t = np.array([0.5, -0.87])                                # it looks along the street
        c = np.array([u, v])
        a, b = c - t * 0.6, c + t * 0.6
        for s in (Side(a, b), Side(b, a)):
            s.panel(m, METAL, box(0, z + 0.95, 1.2, z + 5.4), (200, 202, 204), 0.12)
            s.fill(d, A, "totem", box(0.04, z + 1.0, 1.16, z + 5.35), 0.13)
            m.face(METAL, (*s.uv(1.2, 0.12), z + 0.95), (*s.uv(1.2, -0.12), z + 0.95), (*s.uv(1.2, -0.12), z + 5.4), (*s.uv(1.2, 0.12), z + 5.4), (*s.d, 0), (170, 172, 174))
        m.face(METAL, (*Side(a, b).uv(0, 0.12), z + 5.4), (*Side(a, b).uv(1.2, 0.12), z + 5.4), (*Side(a, b).uv(1.2, -0.12), z + 5.4),
               (*Side(a, b).uv(0, -0.12), z + 5.4), (0, 0, 1), (170, 172, 174))


class TotemA(Totem):
    C = (117.0, -26.5)


class TotemB(Totem):
    C = (145.0, -1.0)


STAZIONE = [*pa.blocks(Stazione, 371), *pa.blocks(Caseificio, 70), *pa.blocks(House, 26), Merci, Gneiss, Tettoia, Marciapiede, Monumento, Fantasma, TotemA, TotemB]
