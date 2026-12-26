"""The water park of Rivera (step "rivera"): three white membrane domes with their oval skylights, the round gravel roof
and the pool on the roof between them, the sun terrace, the technical block, the annexes and the garden with its pool.
Shapes from swisstopo's survey (0.5 m; ellipses and height curves fitted to it), looks from the orthophoto and from free
photos (docs/rivera_foto.md). The slides are in rivera_scivoli.py."""
import itertools
import math

import gottardo_kit as gk
import numpy as np
import shapely
import stazioni_kit as sk
from gottardo_kit import METAL, PLASTER, hue
from rivera_kit import (
    ACQUA,
    LAMIERA,
    LEGNO,
    STEEL,
    TELA,
    VETRO,
    WHITE,
    Casa,
    pipe,
    soft,
    strut,
    uv,
)
from scipy.interpolate import PchipInterpolator
from shapely.geometry import LineString, Point, Polygon, box
from stazioni_kit import Side, rect

G0 = 471.0                                # the heights of the domes are above this
WALL, DARK, STONE, WOOD = (214, 214, 208), (70, 76, 80), (168, 166, 160), (116, 88, 70)
GLASS, POOL = (74, 104, 132), (52, 150, 172)
BLOCK = (104, 112, 114)                   # the technical block
SUN, LOUNGE = (214, 204, 184), (62, 56, 54)


class Dome:
    """A membrane over an oval: centre, half axes, the long axis' angle, the height over G0 at each share of the axes,
    the number of panels."""

    def __init__(self, c, semi, deg, h, panels):
        self.c = np.array(uv(c)[0])
        self.semi, self.n = semi, panels
        t = math.radians(deg)
        self.e = np.array([[math.cos(t), math.sin(t)], [-math.sin(t), math.cos(t)]])
        self.f = PchipInterpolator(sorted(h), [h[k] for k in sorted(h)])

    def xy(self, a, r):
        return self.c + (r * self.semi[0] * np.cos(a))[..., None] * self.e[0] + (r * self.semi[1] * np.sin(a))[..., None] * self.e[1]

    def z(self, r):
        return G0 + self.f(np.clip(r, 0, self.f.x[-1]))

    def at(self, a, r):
        return np.concatenate([self.xy(a, r), self.z(r)[..., None]], -1)

    def oval(self, r, n=66):
        return Polygon(self.xy(np.linspace(0, 2 * math.pi, n, endpoint=False), np.full(n, float(r))))

    def share(self, p):
        """How far out the point is: 1 on the oval of the half axes."""
        q = self.e @ (np.asarray(p, float)[:2] - self.c)
        return math.hypot(q[0] / self.semi[0], q[1] / self.semi[1])

    def cloth(self, m, r, bulge=0.34, skip=None, k=4, edge=0.0):
        """The panels over the shares r (outwards), blown up between their seams; edge: how far the free edge draws in
        half way between two seams (a share); skip(point): panels left out."""
        r = np.asarray(r, float)
        x = np.linspace(0, 1, k + 1)
        for i in range(self.n):
            a = (i + x) / self.n * 2 * math.pi
            if skip and skip(self.xy(np.array(a[k // 2]), np.array(r.max()))):
                continue
            full = 4 * x * (1 - x)
            R = r[:, None] - edge * full[None] * ((r - r[0]) / (r[-1] - r[0]))[:, None] ** 2
            Aa = np.broadcast_to(a, R.shape)
            q = self.at(Aa, R)
            ta = self.at(Aa + 1e-3, R) - self.at(Aa - 1e-3, R)
            tr = self.at(Aa, np.minimum(R + 0.05, r[-1])) - self.at(Aa, np.maximum(R - 0.05, r[0]))
            n = np.cross(tr, ta)
            n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-9)
            s = np.clip((r - r[0]) / 0.5 + 0.25, 0, 1)[:, None] * bulge
            p = q + (n * (s * full[None])[..., None])
            # the slope of the bulge across the panel turns the normal towards the seams
            w = np.linalg.norm(q[:, -1] - q[:, 0], axis=-1)[:, None]
            e = ta / np.maximum(np.linalg.norm(ta, axis=-1, keepdims=True), 1e-9)
            slope = s * 4 * (1 - 2 * x)[None] / np.maximum(w, 0.3)
            nn = n - e * slope[..., None]
            L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q[:, k // 2], axis=0), axis=-1))]
            soft(m, TELA, p, nn, np.stack(np.broadcast_arrays(x[None], (L / 5.0)[:, None]), -1), WHITE)

    def skylight(self, m, r0, r1):
        """The oval glass on the top in its grey ring."""
        a = np.linspace(0, 2 * math.pi, 33)
        zt = float(self.z(np.array(r0))) + 0.25
        ring = np.stack([np.concatenate([self.xy(a, np.full(33, q)), np.full((33, 1), z)], 1)
                         for q, z in ((r1 + 0.02, zt - 0.7), (r1, zt + 0.1), (r0, zt + 0.16), (r0, zt - 0.1))])
        up = np.zeros_like(ring)
        up[..., :2] = ring[..., :2] - self.c
        up[..., :2] /= np.linalg.norm(up[..., :2], axis=-1, keepdims=True)
        up[1:3, :, 2] = 1.6
        up[3, :, :2] *= -1
        soft(m, METAL, ring, up, np.zeros(ring.shape[:2] + (2,)), (124, 116, 106))
        rr = np.linspace(0, r0, 4)
        dome = np.stack([np.concatenate([self.xy(a, np.full(33, q)), np.full((33, 1), zt + 0.55 * (1 - (q / r0) ** 2) - 0.02)], 1) for q in rr])
        n = np.zeros_like(dome)
        n[..., :2], n[..., 2] = (dome[..., :2] - self.c) * 0.12, 1.0
        soft(m, VETRO, dome, n, np.zeros(dome.shape[:2] + (2,)), GLASS)
        for i in range(-3, 4):                                    # its white bars
            for lo, w in ((True, 0.05), (False, 0.05)):
                if not lo and abs(i) > 1:
                    continue
                s = i / 3.6 * r0 if lo else i / 2.2 * r0
                q = math.sqrt(max(r0 * r0 - s * s, 0))
                t = np.linspace(-q, q, 7)
                f = [(self.c + (s if lo else x) * self.semi[0] * self.e[0] + (x if lo else s) * self.semi[1] * self.e[1]) for x in t]
                P = [(*p, zt + 0.02 + 0.55 * (1 - (x * x + s * s) / r0 ** 2)) for p, x in zip(f, t)]
                pipe(m, P, w, (232, 234, 234), k=4, mat=METAL)


GRANDE = Dome((3790.82, 15031.12), (32.67, 20.83), 87.8,
              {0: 21.1, .2: 20.45, .3: 20.28, .4: 19.9, .5: 19.4, .6: 18.75, .7: 17.9, .8: 16.9, .9: 15.6, 1: 14.0, 1.1: 11.6, 1.2: 8.7,
               1.23: 8.6, 1.26: 7.4, 1.29: 4.6, 1.315: -0.6}, 22)
SCIVOLI = Dome((3741.1, 15050.4), (17.82, 13.0), 29.0,
               {0: 22.4, .1: 22.3, .2: 21.95, .3: 21.57, .4: 21.05, .5: 20.25, .6: 19.35, .7: 18.15, .8: 16.75, .9: 15.05, 1: 13.0,
                1.1: 10.0, 1.2: 5.5, 1.27: 0.4, 1.285: -0.6}, 14)
SPA = Dome((3746.0, 15007.2), (12.27, 9.51), 148.6,
           {0: 16.2, .1: 16.1, .2: 15.8, .3: 15.65, .4: 15.44, .5: 15.13, .6: 14.74, .7: 14.25, .8: 13.65, .9: 12.92, 1: 12.05,
            1.1: 10.95, 1.2: 9.55, 1.3: 7.45, 1.4: 1.5, 1.42: -0.6}, 18)

ROOF_C, ROOF_R = uv((3764.6, 15027.6))[0], 14.0
DECK_C, DECK_R = uv((3766.5, 14996.0))[0], 17.2
ZD, ZW = 479.0, 479.62                    # the deck, the water of the roof pool
POOL_P = Polygon(uv((3742.7, 15034.2), (3752.5, 15043.2), (3757.6, 15048.2), (3770.0, 15047.6), (3769.0, 15030.0), (3767.0, 15014.0),
                    (3765.6, 15007.6), (3763.5, 15006.4), (3757.0, 15013.8), (3750.0, 15018.0), (3742.1, 15020.6)))
ROUND = Point(*ROOF_C).buffer(ROOF_R, 24)
DECK = shapely.unary_union([Point(*DECK_C).buffer(DECK_R, 24).intersection(box(-40, -60, 30, -30)),
                            Polygon(uv((3749.3, 14996.0), (3754.0, 15016.0), (3768.0, 15016.0), (3783.7, 14996.0)))]).buffer(0.01)
PODIUM = shapely.unary_union([POOL_P.buffer(0.45, join_style="mitre"), ROUND, DECK]).buffer(0.02)
LINK = Polygon(uv((3761.0, 15047.0), (3772.0, 15047.0), (3772.0, 15054.5), (3761.0, 15054.5)))
TECH = Polygon(uv((3784.6, 15063.0), (3800.8, 15063.0), (3800.8, 15082.9), (3784.6, 15082.9)))
ANNEX = Polygon(uv((3717.3, 15043.6), (3722.9, 15033.5), (3727.6, 15036.0), (3722.0, 15046.2)))
HOUSE_O = Polygon(uv((3716.0, 15007.4), (3721.2, 15007.6), (3722.9, 15004.6), (3722.3, 14999.2), (3718.0, 14997.6), (3714.6, 14999.4), (3714.4, 15004.4)))
HOUSE_L = Polygon(uv((3715.0, 14998.6), (3718.0, 14997.0), (3724.0, 14990.6), (3721.4, 14988.0), (3717.4, 14992.0), (3714.8, 14996.0)))


def coords(P):
    return [tuple(p) for p in np.array(shapely.geometry.polygon.orient(P).exterior.coords)[:-1]]


def flat(m, mat, geom, z, col, tile=2.0):
    for g in getattr(geom, "geoms", [geom]):
        if g.geom_type == "Polygon" and g.area > 0.01:
            sk.m_flat(m, mat, g, z, col, tile)


class Parco(Casa):
    """The whole park: one piece, as its parts lean on each other."""
    FOOT = shapely.unary_union([GRANDE.oval(1.32), SCIVOLI.oval(1.29), SPA.oval(1.43), PODIUM, LINK, TECH, ANNEX, HOUSE_O, HOUSE_L])

    def outline(self):
        return self.FOOT.buffer(1.4).union(TECH.buffer(3.0))

    def prop_outline(self):                                       # the ground under the slides too
        return self.FOOT.buffer(2.0).union(Polygon(uv((3706, 15060), (3709, 15088), (3730, 15091), (3745, 15089), (3767, 15078), (3767, 15058))))

    def draw(self, m, d, A):
        self.domes(m, d, A)
        self.middle(m, d, A)
        self.terrace(m, d, A)
        self.block(m, d, A)
        self.garden(m, d, A)

    # -------------------------------------------------------------- the domes
    def domes(self, m, d, A):
        fine = [.19, .3, .4, .5, .6, .7, .8, .88, .95, 1.02, 1.08]
        GRANDE.cloth(m, fine + [1.12], edge=0.012)
        busy = shapely.unary_union([PODIUM, LINK, TECH]).buffer(0.5)
        hid = lambda p: busy.contains(Point(*p))
        door = uv((3821.5, 15022.0))[0]                            # the arch over the escape door on the east
        mid = [GRANDE.xy(np.array((i + 0.5) / GRANDE.n * 2 * math.pi), np.array(1.3)) for i in range(GRANDE.n)]
        near = min(mid, key=lambda p: np.hypot(*(p - door)))
        gate = lambda p: np.hypot(*(np.asarray(p) - near)) < 2.5
        skirt = [1.232, 1.26, 1.29, 1.302, 1.315]
        GRANDE.cloth(m, skirt, bulge=0.5, skip=lambda p: hid(p) or gate(p))
        GRANDE.cloth(m, [1.232, 1.25, 1.27, 1.29, 1.305], bulge=0.5, k=8, edge=0.045, skip=lambda p: not gate(p))
        n = 88                                                    # the drum under it: dark glass over a pale wall
        a = np.linspace(0, 2 * math.pi, n + 1)
        c = GRANDE.xy(a, np.full(n + 1, 1.1))
        for p, q in itertools.pairwise(c):
            s = Side(p, q)
            s.panel(m, VETRO, box(0, G0 + 8.2, s.L, G0 + 11.5), (84, 112, 128))
            s.panel(m, PLASTER, box(0, G0 - 1, s.L, G0 + 8.2), hue(PLASTER, (96, 98, 98)), tile=4.0)
            s.box(d, -0.04, 0.04, G0 + 8.2, G0 + 11.3, (206, 208, 208), 0.05, 0.0, METAL)
            s.box(m, 0, s.L, G0 + 8.3, G0 + 8.75, (62, 70, 76), 0.12, 0.0, METAL)
        ring = shapely.difference(GRANDE.oval(1.25, 88), GRANDE.oval(1.09, 88))
        flat(m, METAL, ring.difference(PODIUM.buffer(-0.4)), G0 + 8.35, (128, 132, 134))
        SCIVOLI.cloth(m, fine + [1.13, 1.17, 1.21, 1.245, 1.272, 1.285], bulge=0.38)
        SPA.cloth(m, fine + [1.15, 1.21, 1.26, 1.31, 1.35, 1.4, 1.42], bulge=0.28)
        for D, r in ((GRANDE, 0.15), (SCIVOLI, 0.15), (SPA, 0.16)):
            D.skylight(m, r, r + 0.055)

    # -------------------------------------------------------------- the building between the domes
    def ring(self, m, d, A, P, z0, z1, col, glass=(), skip=None, parapet=0.0):
        for s in gk.sides(coords(P)):
            mid = s.uv(s.L / 2, 0.1)
            if s.L < 0.05 or (skip and skip(mid)):
                continue
            ops = []
            for zb, h in glass:
                if s.L > 1.0:
                    k = max(1, round(s.L / 3.0))
                    ops += [(rect((i + 0.5) * s.L / k, zb, s.L / k - 0.22, h), "vetrata") for i in range(k)]
            gk.wall(m, d, A, s, box(0, z0, s.L, z1 + parapet), ops, col, reveal=0.18)

    def middle(self, m, d, A):
        inside = shapely.unary_union([GRANDE.oval(1.08), SCIVOLI.oval(1.12), SPA.oval(1.3)])
        lost = lambda p: inside.contains(Point(*p))
        W = POOL_P.union(ROUND).buffer(0.45, join_style="mitre")
        self.ring(m, d, A, W, 469.5, ZW + 0.25, WALL, glass=((471.7, 3.0), (475.6, 2.6)), skip=lambda p: lost(p) or DECK.contains(Point(*p)))
        flat(m, PLASTER, POOL_P.buffer(0.45, join_style="mitre").difference(POOL_P), ZW + 0.25, hue(PLASTER, (222, 220, 212)))
        flat(m, ACQUA, POOL_P.difference(ROUND), ZW, POOL)
        for s in gk.sides(coords(POOL_P)):                        # the wall over the water, inside
            Side(s.b, s.a).panel(m, PLASTER, box(0, ZW - 0.1, s.L, ZW + 0.25), hue(PLASTER, (196, 216, 214)))
        # the bar of seats in the pool, the white water at the jets
        a, b = uv((3747.6, 15034.0), (3747.8, 15022.4))
        flat(m, PLASTER, LineString([a, b]).buffer(0.75), ZW + 0.22, hue(PLASTER, (206, 214, 208)))
        self.ring(m, d, A, LineString([a, b]).buffer(0.75, 4), ZW - 0.1, ZW + 0.22, (206, 214, 208))
        for p, r in ((uv((3761.8, 15045.4))[0], 2.3), (uv((3760.9, 15013.2))[0], 1.0)):
            flat(d, ACQUA, Point(*p).buffer(r), ZW + 0.02, (148, 206, 216))
        # the round room: glass over the water, gravel on the roof
        z1 = 482.3
        k = 44
        c = np.array(Point(*ROOF_C).buffer(ROOF_R - 0.7, k // 4).exterior.coords)[::-1]
        for p, q in itertools.pairwise(c):
            s = Side(p, q)
            if lost(s.uv(s.L / 2)):
                continue
            s.panel(m, PLASTER, box(0, ZD - 0.3, s.L, ZD + 0.75), hue(PLASTER, WALL))
            s.fill(m, A, "vetrata", box(0, ZD + 0.75, s.L, z1), 0.0)
            s.box(d, -0.05, 0.05, ZD + 0.75, z1, (200, 202, 202), 0.05, 0.0, METAL)
        m.flat_roof(coords(ROUND.simplify(0.05)), z1, WHITE, parapet=0.35, wall_col=(206, 204, 198))
        for x, y, w in ((-0.6, 3.6, 0.7), (0.9, 3.9, 0.7), (4.4, -2.2, 0.5), (-3.0, -7.5, 0.5)):
            m.box(METAL, ROOF_C[0] + x - w / 2, ROOF_C[0] + x + w / 2, ROOF_C[1] + y - w / 2, ROOF_C[1] + y + w / 2, z1, z1 + 0.8, (206, 206, 202))
        # the link between the two big domes and the stairs behind it
        self.ring(m, d, A, LINK, 470.0, 478.25, WALL, glass=((473.0, 3.4),), skip=lost)
        flat(m, METAL, LINK, 478.25, (176, 176, 172))
        q = Polygon(uv((3764.6, 15054.4), (3770.4, 15054.4), (3770.4, 15059.4), (3764.6, 15059.4)))
        self.ring(m, d, A, q, 470.0, 476.4, (150, 154, 156))
        flat(m, METAL, q, 476.4, (150, 152, 152))
        # the entrance: a canopy of dark steel on the west front, its doors, the name of the house
        a, b = uv((3742.25, 15033.0), (3741.65, 15021.8))
        s = Side(b, a) if Side(b, a).n[0] < 0 else Side(a, b)
        zg = max(self.g(*s.uv(x, 1.5)) for x in (1, s.L / 2, s.L - 1))
        s.fill(m, A, "ingresso", box(1.2, zg, s.L - 1.2, zg + 3.0), 0.06)
        s.plate(m, box(0.4, zg + 3.1, s.L - 0.4, zg + 3.35), (72, 76, 80), 0.0, 2.6, METAL)
        for x in (0.8, s.L - 0.8):
            s.box(m, x - 0.07, x + 0.07, zg - 0.4, zg + 3.1, (72, 76, 80), 2.5, 2.36, METAL)
        s.box(m, s.L / 2 - 4.6, s.L / 2 + 4.6, zg + 3.45, zg + 5.35, (236, 240, 242), 0.32, 0.2, METAL)
        s.fill(d, A, "splosh", box(s.L / 2 - 4.5, zg + 3.5, s.L / 2 + 4.5, zg + 5.3), 0.34)

    # -------------------------------------------------------------- the sun terrace
    def terrace(self, m, d, A):
        inside = shapely.unary_union([GRANDE.oval(1.16), SPA.oval(1.33), POOL_P.buffer(0.45), ROUND.buffer(-0.6)])
        top = DECK.difference(POOL_P.buffer(0.44, join_style="mitre"))
        flat(m, LEGNO, top, ZD, WHITE, 2.4)
        lost = lambda p: inside.contains(Point(*p))
        for s in gk.sides(coords(DECK)):
            if s.L < 0.05 or lost(s.uv(s.L / 2)):
                continue
            g0 = self.low(s)
            band = box(0, g0 + 1.0, s.L, g0 + 3.6)                # the glass of the spa under the terrace
            s.panel(m, PLASTER, box(0, 469.0, s.L, ZD + 0.25).difference(band), hue(PLASTER, WALL))
            s.fill(m, A, "vetrata", band, 0.0)
            Side(s.b, s.a).panel(m, PLASTER, box(0, ZD, s.L, ZD + 0.25), hue(PLASTER, WALL))
            s.box(m, 0, s.L, ZD + 0.2, ZD + 0.26, hue(PLASTER, WALL), 0.05, -0.2)
            s.box(m, 0, s.L, ZD + 1.05, ZD + 1.1, STEEL, 0.0, -0.05, METAL)
            s.box(m, 0, 0.04, ZD + 0.2, ZD + 1.05, STEEL, 0.0, -0.04, METAL)
            for t in (s, Side(s.b, s.a)):
                t.panel(d, VETRO, box(0.05, ZD + 0.32, t.L, ZD + 1.0), (170, 188, 190), 0.0 if t is s else 0.02)
        free = top.difference(inside.buffer(0.6)).buffer(-0.9)
        put = [(3751.6, 14991.6), (3755.2, 14991.0), (3754.3, 14987.4), (3758.4, 14988.8), (3757.6, 14984.8), (3763.3, 14996.8), (3767.2, 14997.4),
               (3761.2, 14994.0), (3764.9, 14993.6), (3769.8, 14993.6), (3763.4, 14985.8), (3767.8, 14986.2), (3771.4, 14989.2), (3761.6, 14983.0),
               (3766.0, 14982.6), (3770.4, 14985.0), (3774.6, 14991.6), (3758.6, 14992.6)]
        spots = [p for p in uv(*put) if free.contains(Point(*p))]
        for i, (u, v) in enumerate(spots):
            t = i * 0.37 % 0.5 + 0.2
            self.sunshade(m, d, u, v, t)
        rows = [((3772.0, 15013.4), (3783.4, 14994.8), 12), ((3755.2, 14996.4), (3764.0, 15002.0), 6), ((3764.5, 14990.6), (3769.0, 14990.6), 5), ((3759.0, 14981.6), (3772.0, 14982.2), 11)]
        shade = shapely.unary_union([Point(*p).buffer(0.3) for p in spots])
        for p, q, n in rows:
            (u0, v0), (u1, v1) = uv(p, q)
            for t in np.linspace(0, 1, n):
                p = (u0 + t * (u1 - u0), v0 + t * (v1 - v0))
                if free.buffer(0.3).contains(Point(*p)) and shade.distance(Point(*p)) > 0.8:
                    self.lounger(d, *p, math.atan2(v1 - v0, u1 - u0))
        for p in uv((3757.0, 14995.6), (3768.9, 14995.6), (3761.6, 14988.0), (3764.4, 15000.8)):
            if free.contains(Point(*p)):
                a = np.linspace(0, 2 * math.pi, 13)
                P = np.stack([np.c_[p[0] + r * np.cos(a), p[1] + r * np.sin(a), np.full(13, ZD + z)] for r, z in ((0.4, 0), (0.62, 0.55), (0.5, 0.55))])
                soft(m, METAL, P, np.stack([np.c_[np.cos(a), np.sin(a), 0 * a]] * 3), np.zeros((3, 13, 2)), (238, 238, 234))
                m.blob("mp_kit_leaf", m.F.W(*p, ZD + 0.85), (0.6, 0.6, 0.6), (74, 104, 54), np.random.default_rng(3))

    def sunshade(self, m, d, u, v, t, r=1.3):
        W, z = m.F.W, ZD
        m.tube(METAL, [W(u, v, z), W(u, v, z + 2.75)], 0.035, (200, 200, 198), 5)
        c = [(u + r * 1.414 * math.cos(t + i * math.pi / 2), v + r * 1.414 * math.sin(t + i * math.pi / 2)) for i in range(4)]
        for i in range(4):
            a, b, e = W(*c[i], z + 2.2), W(*c[(i + 1) % 4], z + 2.2), W(u, v, z + 2.85)
            n = np.cross(b - a, e - a)
            n = n if n[2] > 0 else -n
            for q in (1, -1):
                d.tri(METAL, [a, b, e], q * n, [(0, 0)] * 3, tuple(int(x * (0.93 + 0.05 * (i % 2))) for x in SUN))

    def lounger(self, d, u, v, t):
        """A dark lounger across the line t, its back raised."""
        W = d.F.W
        e, f = np.array([math.cos(t), math.sin(t)]), np.array([-math.sin(t), math.cos(t)])
        P = lambda a, b, z: W(u + a * e[0] + b * f[0], v + a * e[1] + b * f[1], ZD + z)
        for b0, z0, b1, z1 in ((-0.95, 0.34, 0.35, 0.34), (0.35, 0.34, 0.95, 0.72)):
            for s, k in ((1, 0.0), (-1, -0.05)):
                n = np.cross(P(1, 0, 0) - P(0, 0, 0), P(0, b1, z1) - P(0, b0, z0))
                d.quad(METAL, [P(-0.32, b0, z0 + k), P(0.32, b0, z0 + k), P(0.32, b1, z1 + k), P(-0.32, b1, z1 + k)], s * n, [(0, 0)] * 4, LOUNGE)
        for a in (-0.28, 0.28):
            for b in (-0.8, 0.3):
                d.tube(METAL, [P(a, b, 0), P(a, b, 0.33)], 0.02, (52, 48, 46), 3)

    # -------------------------------------------------------------- the technical block
    def block(self, m, d, A):
        S = gk.sides(coords(TECH))
        lost = GRANDE.oval(1.16)
        for s in S:
            if lost.contains(Point(*s.uv(s.L / 2, 0.1))):
                continue
            lo = self.low(s)
            ops = []
            if s.n[1] > 0.7:                                      # to the road: gates and grilles
                ops = [(rect(3.4, lo, 3.6, 3.6), "cancello"), (rect(8.0, lo, 1.1, 2.2), "porta_t"), (rect(12.2, lo + 2.4, 4.2, 2.0), "griglia")]
            elif s.L > 12:
                x = s.L - 9.5 if s.n[0] > 0 else 9.5
                ops = [(rect(x, lo + 4.2, 4.6, 1.9), "griglia")]
                if s.n[0] < 0:
                    ops.append((rect(x - 5.6, lo, 3.2, 3.4), "cancello"))
            gk.wall(m, d, A, s, box(0, 469.5, s.L, 480.4), ops, BLOCK, reveal=0.2)
            s.box(d, -0.05, s.L + 0.05, 480.22, 480.46, (150, 152, 152), 0.06, 0.0, METAL)
        m.flat_roof(coords(TECH), 480.1, WHITE, parapet=0.3, wall_col=BLOCK)
        u0, v0 = uv((3788.2, 15075.4))[0]
        for u, v in ((u0, v0), (u0 + 7.4, v0)):                   # two coolers of six fans each
            m.box(METAL, u - 1.15, u + 1.15, v - 1.7, v + 1.7, 480.6, 482.0, (226, 228, 226))
            for i in range(6):
                p = (u - 0.55 + 1.1 * (i % 2), v - 1.1 + 1.1 * (i // 2))
                flat(d, METAL, Point(*p).buffer(0.42, 5), 482.02, (48, 52, 54))
        for i in range(4):                                        # the pipes of the heating
            m.tube(METAL, [m.F.W(u0 + 9.4 + 0.5 * i, v0 - 1.6, 480.8), m.F.W(u0 + 9.4 + 0.5 * i, v0 + 4.4, 480.8)], 0.14, (176, 178, 176), 6)
        m.box(METAL, u0 + 2.4, u0 + 4.6, v0 - 1.4, v0 - 0.2, 480.1, 481.6, (188, 188, 184))
        u, v = uv((3789.4, 15081.6))[0]                           # the chimney
        P = np.array([(u, v, 480.0), (u, v, 488.0), (u, v, 496.4)])
        pipe(m, P, 0.42, (206, 208, 206), k=12, mat=METAL)
        flat(m, METAL, Point(u, v).buffer(0.4, 3), 496.3, (40, 40, 42))
        y = TECH.bounds[1]
        x = TECH.bounds[2]                                        # the name on the roof and the poster, to the railway
        s = Side((x - 0.3, y + 8.6), (x - 0.3, y + 17.6))
        for q in (s, Side(s.b, s.a)):
            q.fill(d, A, "splosh_t", box(0, 480.7, s.L, 482.9), 0.03, "mp_kit_cut")
        for t in np.linspace(0.6, s.L - 0.6, 5):
            strut(d, (*s.uv(t), 480.1), (*s.uv(t), 482.0), 0.03, STEEL, 4)
        s = Side((x, y + 9.6), (x, y + 15.6))
        s.fill(d, A, "poster", box(0, 474.6, s.L, 478.9), 0.08)
        # the annex on the west, behind tall louvres
        for s in gk.sides(coords(ANNEX)):
            z0 = self.low(s) - 0.8
            s.panel(m, LAMIERA, box(0, z0, s.L, 477.8), (226, 228, 226), tile=2.0)
            for x in np.arange(0.4, s.L, 0.8):
                s.box(d, x - 0.03, x + 0.03, z0 + 0.8, 477.8, (236, 238, 238), 0.34, 0.0, METAL)
            s.box(m, 0, s.L, 477.6, 478.0, (212, 214, 212), 0.38, 0.0, METAL)
        flat(m, METAL, ANNEX, 477.8, (150, 150, 146))
        # the escape stairs on the east
        u, v = uv((3820.6, 15022.0))[0]
        z = self.g(u, v)
        for i in range(12):
            m.box(METAL, u - 1.6, u + 1.6, v + 1.6 - 0.3 * i - 0.3, v + 1.6 - 0.3 * i, z + 0.22 * i, z + 0.22 * (i + 1), (132, 136, 138), skip=("-z",))
        m.box(METAL, u - 5.4, u + 1.6, v - 3.6, v - 2.0, z + 2.45, z + 2.64, (132, 136, 138))
        for x in (-5.0, -1.6, 1.6):
            m.tube(METAL, [m.F.W(u + x, v - 3.55, z - 0.4), m.F.W(u + x, v - 3.55, z + 3.7)], 0.05, STEEL, 5)
        sk.rail(m, d, [(u - 5.4, v - 3.6), (u + 1.6, v - 3.6), (u + 1.6, v - 2.0)], z + 2.64, post=1.7)

    # -------------------------------------------------------------- the spa garden
    def garden(self, m, d, A):
        rng = np.random.default_rng(12)
        for P, zt, ops in ((HOUSE_O, 475.1, True), (HOUSE_L, 474.4, False)):
            for s in gk.sides(coords(P)):
                z0 = self.low(s) - 0.8
                o = [(rect(s.L / 2, z0 + 1.1, s.L - 1.2, 2.1), "vetrata")] if ops and s.L > 2.6 and s.n[0] > 0.2 else []
                gk.wall(m, d, A, s, box(0, z0, s.L, zt), o, (188, 128, 74), reveal=0.12)
            m.flat_roof(coords(P), zt - 0.1, WHITE, parapet=0.2, wall_col=(160, 156, 148))
        for c, w, h, t, col in ((uv((3728.0, 14988.0))[0], 5.6, 7.0, 0.62, (128, 186, 92)), (uv((3737.4, 14987.4))[0], 2.3, 2.3, 0.0, (110, 176, 186))):
            q = shapely.affinity.rotate(box(c[0] - w / 2, c[1] - h / 2, c[0] + w / 2, c[1] + h / 2), -math.degrees(t), origin=c)
            z = max(self.g(*p) for p in coords(q)) + 0.12
            rim = q.buffer(0.7, join_style="mitre")
            self.ring(m, d, A, rim, z - 1.2, z, STONE)
            flat(m, PLASTER, rim.difference(q), z, hue(PLASTER, (196, 194, 186)))
            flat(m, ACQUA, q, z - 0.06, col)
        # the bank with its hedge round the lawn
        pts = np.array(uv((3712.5, 14994.0), (3711.8, 15002.0), (3713.0, 15009.5), (3717.0, 15016.4), (3723.0, 15020.4), (3730.0, 15021.6)))
        line = LineString(np.c_[pts])
        for t in np.arange(0.4, line.length, 1.15):
            p = line.interpolate(t).coords[0]
            m.blob("mp_kit_leaf", m.F.W(p[0], p[1], self.g(*p) + 0.75), (0.95, 0.95, 1.15), (70, 98, 52), rng, 5)
        for p in ((3717.5, 14983.5), (3744.0, 14985.0), (3733.4, 14982.0)):
            u, v = uv(p)[0]
            m.tree(u, v, self.g(u, v) - 0.1, rng, 5.5, 2.0)
