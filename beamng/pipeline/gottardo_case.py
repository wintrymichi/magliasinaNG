"""The buildings of the Gotthard Pass (step "gottardo"): the old hospice with the chapel under one lead roof, the
eight-sided stable, the Vecchia Sosta (the museum), the hotel, the restaurant on the lake side, the former stable, the
long low building and the huts to the east, the washhouse, the barracks of the fort. Outlines and roof planes from
swisstopo's survey (0.5 m), looks from free photos (docs/gottardo_foto.md). Heights in m above sea; b is the ground."""
import math

import gottardo_kit as gk
import numpy as np
import shapely
import stazioni_kit as sk
from gottardo_kit import ASHLAR, FRAME, GRANITE, LEAD, METAL, PLASTER, RUBBLE, SHEET, SLATE, SMOOTH, Roof, hue, uv
from shapely.geometry import LineString, Polygon, box
from stazioni_kit import Side, arch, pl, rect

STONE = (162, 160, 154)                   # the granite of frames, bands and columns
RUST = (142, 84, 68)
ROOF = (112, 108, 104)                    # weathered fibre cement
BROWN = (108, 58, 38)                     # shutters
WOOD = (112, 92, 74)


class Casa:
    """One building of the step: P its outline; what stands in the survey's place goes."""
    F = FRAME
    P = ()
    MORE = ()                             # further outlines to cut
    OLD = ()                              # areas of the survey's own walls that this building replaces
    ZLO, ZHI = 2060.0, 2130.0

    def outline(self):
        return shapely.unary_union([Polygon(p).buffer(1.1) for p in (self.P, *self.MORE)] + [Polygon(p) for p in self.OLD])

    def prop_outline(self):
        return self.outline().buffer(2.4)

    def build(self, A, g):
        self.g = lambda u, v: g(u + gk.ORIGIN[0], v + gk.ORIGIN[1])
        self.A = A
        self.draw(self.m, self.d, A)

    def foot(self, P, down=0.8):
        """The lowest ground round the outline, less down."""
        q = Polygon(P).exterior
        return min(self.g(*q.interpolate(t, normalized=True).coords[0]) for t in np.linspace(0, 1, 25)) - down

    def low(self, s, k=0.8):
        return max(self.g(*s.uv(x, k)) for x in (0.5, s.L / 2, s.L - 0.5))

    def facade(self, s, shape, ops, col, mat=PLASTER, shut=BROWN, shuts=(), frame=None, reveal=0.2, **kw):
        """A wall whose windows named in `shuts` have open shutters; frame (colour, width): granite round them."""
        ops = [o for o in ops if shape.buffer(-0.12).contains(o[0]) or o[1].startswith(("porta", "portone", "garage", "arco"))]
        gk.wall(self.m, self.d, self.A, s, shape, ops, col, mat, reveal=reveal,
                frame=(frame[0], frame[1], SMOOTH) if frame else None, **kw)
        for g, c in ops:
            if c not in shuts:
                continue
            x0, z0, x1, z1 = g.bounds
            w = (x1 - x0) / 2
            f = frame[1] if frame else 0.0
            for a in (x0 - f - w, x1 + f):
                if a > 0.05 and a + w < s.L - 0.05:
                    s.box(self.d, a, a + w, z0 - 0.03, z1 + 0.03, shut, 0.075, 0.03, METAL)
                    for z in np.linspace(z0 + 0.1, z1 - 0.1, 3)[:-1]:   # the two panels of a leaf
                        s.box(self.d, a + 0.07, a + w - 0.07, z, z + (z1 - z0) / 2 - 0.18, tuple(int(c * 0.78) for c in shut), 0.083, 0.07, METAL)
        return ops

    def slab(self, s, a, b, z, out, col=GRANITE, n=1, rise=0.17, tread=0.32):
        """A doorstep of n steps before the Side s, its top at z."""
        for i in range(n):
            zt = z - i * rise
            s.box(self.m, a - i * tread * 0.6, b + i * tread * 0.6, zt - rise - 0.5, zt, hue(SMOOTH, col), out + i * tread, 0.0, SMOOTH)

    def rafters(self, s, z, out, col=(120, 116, 110), step=1.25):
        """The ends of the beams under the eaves of the Side s."""
        n = int(s.L / step)
        for i in range(n + 1):
            x = i * s.L / n
            s.box(self.d, x - 0.09, x + 0.09, z - 0.2, z, pl(col), out, 0.0)


# ------------------------------------------------------------------ the hospice
class Ospizio(Casa):
    P = uv((-24235.7, 62258.4), (-24219.6, 62256.6), (-24217.3, 62260.7), (-24217.1, 62268.9), (-24220.0, 62271.5),
           (-24234.1, 62275.0), (-24235.6, 62267.6))
    COL = (206, 190, 166)

    def draw(self, m, d, A):
        P = self.P                                               # south, south-east, east, north-east, north, chapel, west
        n = len(P)
        side = lambda i: (P[i], P[(i + 1) % n])
        E = (np.array(uv((-24217.2, 62256.0))[0]), np.array(uv((-24217.2, 62270.0))[0]))
        roof = self.roof = Roof(P, [(*E, 2100.6, 1.25), (*side(4), 2099.9, 1.25), (*side(5), 2101.2, 1.2), (*side(6), 2103.4, 1.15)], over=0.12)
        z0 = self.foot(P)
        S = [Side(*side(i)) for i in range(n)]
        w = {"frame": ((214, 208, 198), 0.07, PLASTER), "reveal": 0.16}
        # the tall south front of 2010: five rows of small windows, arches on the first floor
        s, L, b = S[0], S[0].L, 2092.2
        ops = [(arch(x * L, 2093.75, 0.92, 1.55), "osp_arco") for x in (0.13, 0.30, 0.385, 0.575, 0.66, 0.86)]
        for z, xs in ((2097.6, (0.13, 0.32, 0.505, 0.69, 0.87)), (2101.1, (0.135, 0.32, 0.505, 0.69, 0.87)), (2104.5, (0.33, 0.505, 0.68))):
            ops += [(rect(x * L, z, 0.92, 1.42), "osp_a") for x in xs]
        ops += [(rect(0.505 * L, 2108.0, 0.95, 1.3), "osp_vuota"), (rect(0.075 * L, b, 1.05, 2.1), "porta_osp")]
        ops += [(rect(x * L, 2092.65, 0.75, 0.5), "buio") for x in (0.27, 0.36, 0.56, 0.66, 0.86)]
        gk.wall(m, d, A, s, roof.under(s, z0), ops, self.COL, **w)
        for x in (0.27, 0.36, 0.56, 0.66, 0.86):                  # the green flaps of the cellar windows
            s.box(d, x * L + 0.42, x * L + 1.1, 2092.62, 2093.18, (62, 100, 72), 0.06, 0.0, METAL)
        self.slab(s, 0.4, 2.2, b, 0.7)
        # the west side towards the hotel
        s, L = S[6], S[6].L
        gz = self.low(s)
        gk.wall(m, d, A, s, roof.under(s, z0), [(rect(1.0, 2099.3, 0.92, 1.42), "osp_a"), (rect(1.1, gz + 2.3, 0.95, 1.25), "osp_b"),
                                                (rect(2.6, gz + 0.7, 0.4, 0.35), "buio")], self.COL, **w)
        # the chapel: a door between dark leaves, one tall barred window over it, its name in small letters
        s, L = S[5], S[5].L
        gz = self.low(s)
        x = L * 0.55
        gk.wall(m, d, A, s, roof.under(s, z0), [(rect(x, gz + 0.25, 1.35, 2.35), "porta_capp"), (rect(x, gz + 3.7, 1.05, 1.95), "osp_v")], self.COL, reveal=0.3)
        for a in (x - 1.42, x + 0.74):
            s.box(d, a, a + 0.68, gz + 0.25, gz + 2.6, (38, 38, 40), 0.08, 0.02, METAL)
        self.slab(s, x - 1.3, x + 1.3, gz + 0.25, 0.9)
        s.fill(d, A, "ins_cappella", box(x - 3.2, gz + 2.0, x - 1.7, gz + 2.42), 0.02, sk.CUT)
        for i, k in ((4, 4), (2, 3)):                            # north and east
            s = S[i]
            ops = []
            for z in (2094.6, 2097.7):
                ops += [(rect((j + 0.5) * s.L / k, z, 0.85, 1.25), "osp_a") for j in range(k)]
            shape = roof.under(s, z0)
            gk.wall(m, d, A, s, shape, [o for o in ops if shape.buffer(-0.3).contains(o[0]) and self.low(s) < o[0].bounds[1] - 0.6], self.COL, **w)
        for i in (1, 3):
            gk.wall(m, d, A, S[i], roof.under(S[i], z0), [], self.COL)
        roof.build(m, SHEET, LEAD, th=0.12, trim=(104, 110, 116), soffit=(150, 110, 88), trim_mat=SHEET)
        roof.ridges(d, SHEET, (104, 110, 116), 0.07)
        for s, x in ((S[6], 0.25), (S[0], S[0].L - 0.3)):
            q = s.uv(x, 0.09)
            d.tube(METAL, [d.F.W(*q, self.low(s) - 0.3), d.F.W(*q, roof.z(q) - 0.1)], 0.055, (128, 132, 134), 6)
        we, ea, no = (-1, -0.02), (1, 0), (0.24, 0.97)
        for x, y, out, k in ((-33.6, 61.2, we, 1.15), (-33.6, 63.2, we, 1.15), (-31.0, 61.6, we, 1.15), (-31.0, 63.6, we, 1.15),
                             (-19.3, 61.2, ea, 1.25), (-19.3, 63.6, ea, 1.25), (-19.3, 66.0, ea, 1.25), (-21.6, 60.2, ea, 1.25), (-21.6, 62.6, ea, 1.25),
                             (-21.6, 65.0, ea, 1.25), (-23.9, 61.4, ea, 1.25), (-23.9, 63.6, ea, 1.25), (-30.3, 72.4, no, 1.25), (-27.0, 71.6, no, 1.25),
                             (-23.4, 70.8, no, 1.25), (-28.4, 69.6, no, 1.25), (-25.0, 68.7, no, 1.25), (-26.8, 67.1, no, 1.25)):
            gk.dormer(m, d, A, roof, uv((x - 24200, y + 62200))[0], out, 1.0, 1.05, "abbaino", k, sink=0.1)
        self.campanile(m, d)
        # the wall of the terrace before the front
        t = LineString(uv((-24231.6, 62255.0), (-24221.6, 62253.7)))
        gk.low_wall(m, t.coords, self.g, 0.95, 0.5, (166, 160, 148), coping=(170, 168, 160))

    def campanile(self, m, d):
        """The bell gable of the chapel, on the wall where the two halves of the west side meet."""
        u, v = uv((-24234.95, 62267.5))[0]
        zb = 2099.0
        shape = Polygon([(0, zb), (1.9, zb), (1.9, 2106.0), (0.95, 2106.7), (0, 2106.0)])
        hole = rect(0.95, 2103.4, 0.8, 2.1)
        for s in (Side((u - 0.95, v), (u + 0.95, v)), Side((u + 0.95, v), (u - 0.95, v))):
            s.panel(m, PLASTER, shape.difference(hole), pl(self.COL), 0.5)
            s.rims(m, PLASTER, shape.difference(hole), pl(self.COL), 0.0, 0.5)
        for sg in (-1, 1):
            for dz, up in ((0.1, 1), (0.02, -1)):
                m.face(SHEET, (u, v - 0.72, 2106.7 + dz), (u, v + 0.72, 2106.7 + dz), (u + sg * 1.25, v + 0.72, 2105.8 + dz), (u + sg * 1.25, v - 0.72, 2105.8 + dz),
                       (sg * 0.6 * up, 0, 0.8 * up), hue(SHEET, LEAD), 4.0)
        w = lambda z: d.F.W(u, v, z)
        for z0, z1, r in ((2104.95, 2104.75, 0.12), (2104.75, 2104.45, 0.19), (2104.45, 2104.25, 0.25), (2104.25, 2104.17, 0.31)):
            d.tube(METAL, [w(z1), w(z0)], r, (104, 86, 52), 10)
        d.tube(METAL, [d.F.W(u - 0.42, v, 2105.05), d.F.W(u + 0.42, v, 2105.05)], 0.05, (70, 62, 54), 6)


class Scuderia(Casa):
    """The eight-sided stable of 1777: rubble walls sunk in the slope, a rusty sheet roof with a round cap."""
    C = np.array(uv((-24212.6, 62254.8))[0])
    P = [tuple(q) for q in C + 8.5 * np.array([(math.cos(math.radians(22.5 + 45 * i)), math.sin(math.radians(22.5 + 45 * i))) for i in range(8)])]

    def draw(self, m, d, A):
        P = gk.ccw(self.P)
        roof = gk.eaves(P, 2093.7, 0.6, over=0.35)
        z0 = self.foot(P)
        for s in gk.sides(P):
            shape = roof.under(s, z0)
            gz = self.low(s)
            ops = []
            if s.n[1] < -0.9 and gz < 2091.6:                    # the south side: the wide door
                ops = [(rect(s.L / 2, gz, 1.9, min(2.2, 2093.4 - gz)), "portone")]
            elif gz < 2092.0:
                ops = [(rect(s.L / 2, gz + 0.8, 0.8, 0.5), "buio")]
            gk.wall(m, d, A, s, shape, ops, (150, 144, 132), RUBBLE, reveal=0.4, inside=(140, 134, 122))
        roof.build(m, SHEET, (150, 104, 90), th=0.12, trim=(120, 74, 60), soffit=(120, 96, 78), trim_mat=SHEET)
        roof.ridges(d, SHEET, (136, 84, 68), 0.07)
        c = self.C
        d.tube(METAL, [d.F.W(*c, 2098.2), d.F.W(*c, 2099.0)], 0.55, (150, 152, 150), 12)
        d.tube(METAL, [d.F.W(*c, 2099.0), d.F.W(*c, 2099.12)], 0.75, (164, 166, 164), 12)


# ------------------------------------------------------------------ the Vecchia Sosta
class Sosta(Casa):
    """1834-37, today museum and restaurant: ochre plaster, a granite ground floor with five arches to the square, a
    pyramid roof; to the south-east a lower front a floor deeper."""
    P = uv((-24335.9, 62252.6), (-24324.7, 62230.4), (-24300.9, 62242.3), (-24311.7, 62264.6))
    Q = uv((-24324.7, 62230.4), (-24322.6, 62226.3), (-24298.9, 62238.1), (-24300.9, 62242.3))
    MORE = (Q,)
    COL = (226, 204, 164)
    ZE = 2098.9

    def draw(self, m, d, A):
        P, Q = self.P, self.Q
        roof = gk.eaves(P, self.ZE, 0.53, over=0.85)
        z0 = self.foot(np.concatenate([P, Q]), 0.6)
        b, band = 2091.1, 2095.05
        fr = (STONE, 0.24)
        kw = {"frame": fr, "shuts": ("sosta",), "sills": STONE, "reveal": 0.22}
        up = lambda s, n, a, c: [(rect(a + (i + 0.5) * (c - a) / n, 2096.35, 0.95, 1.45), "sosta") for i in range(n)]
        sw, se, ne, nw = [Side(P[i], P[(i + 1) % 4]) for i in range(4)]
        # the square: five arches on round columns between two piers of granite
        L = ne.L
        a, c = 3.5, L - 3.5
        w = (c - a) / 5
        sp = b + 2.4                                              # the springing: below it only the columns stand
        bays = [arch(a + (i + 0.5) * w, b - 0.3, w - 0.5, 3.75, rise=1.05) for i in range(5)]
        gap = shapely.unary_union([*bays, box(a + 0.25, b - 0.3, c - 0.25, sp)])
        front = roof.under(ne, z0)
        wins = up(ne, 5, a, c)
        gk.wall(m, d, A, ne, front, [(gap, None), *wins], self.COL, reveal=0.8, inside=(176, 172, 164), sills=STONE, zones=[(z0, band, STONE, ASHLAR)])
        for i, g in enumerate(bays):
            x0, zz, x1, z1 = g.bounds
            ne.fill(m, A, "arco_p" if i == 2 else "arco_v", box(x0 - 0.25, b, x1 + 0.25, z1), -0.8)
        ne.panel(m, SMOOTH, box(a, z0, c, b), hue(SMOOTH, STONE), -0.8, 2.0)
        fl = [ne.uv(a, 0), ne.uv(c, 0), ne.uv(c, -0.8), ne.uv(a, -0.8)]
        m.poly_flat(SMOOTH, fl, b + 0.02, True, hue(SMOOTH, STONE), 2.0)
        for g, _ in wins:
            x0, zz, x1, z1 = g.bounds
            ne.plate(d, g.buffer(0.24, join_style="mitre").difference(g), hue(SMOOTH, STONE), 0.0, 0.04, SMOOTH)
            for q in (x0 - 0.24 - 0.48, x1 + 0.24):
                ne.box(d, q, q + 0.48, zz, z1, BROWN, 0.075, 0.03, METAL)
        for i in range(1, 5):
            x = a + i * w
            p = ne.uv(x, -0.32)
            m.tube(SMOOTH, [m.F.W(*p, b - 0.4), m.F.W(*p, sp - 0.22)], 0.29, hue(SMOOTH, STONE), 12)
            m.tube(SMOOTH, [m.F.W(*p, b - 0.4), m.F.W(*p, b + 0.2)], 0.37, hue(SMOOTH, STONE), 12)
            for sg in (0, 1):
                q = Side(ne.uv(x - 0.42, 0), ne.uv(x + 0.42, 0)) if not sg else Side(ne.uv(x + 0.42, -0.64), ne.uv(x - 0.42, -0.64))
                q.box(m, 0, 0.84, sp - 0.24, sp + 0.02, hue(SMOOTH, STONE), 0.06, -0.32, SMOOTH)
        ne.fill(d, A, "ins_museo", box(a + 2 * w + 0.6, b + 2.62, a + 3 * w - 0.6, b + 3.2), -0.76, sk.CUT)
        ne.fill(d, A, "ins_sosta", box(L - 3.0, b + 1.9, L - 0.7, b + 3.1), 0.02, sk.CUT)
        # the road to the pass: a glazed arch at the left end, then windows in both floors
        s, L = nw, nw.L
        ops = [(arch(1.9, b + 0.8, 1.9, 2.6), "arco_v")]
        ops += [(rect(4.6 + (i + 0.5) * (L - 5.2) / 7, b + 1.25, 0.95, 1.5), "sosta") for i in range(7)] + up(s, 8, 0.6, L - 0.4)
        self.facade(s, roof.under(s, z0), ops, self.COL, zones=[(z0, b + 0.7, STONE, ASHLAR)], **kw)
        s.plate(m, box(-0.03, b + 0.7, 3.4, band).difference(arch(1.9, b + 0.8, 1.9, 2.6)), hue(ASHLAR, STONE), 0.0, 0.03, ASHLAR, 3.5)
        # the car park: windows, and the stair tower that stands out under its own roof
        s, L = sw, sw.L
        xt = float((np.array(uv((-24333.2, 62241.0))[0]) - s.a) @ s.d)
        T0, T1 = xt - 2.1, xt + 2.1
        ops = [(rect(x, z, 0.95, 1.5), "sosta") for x in (2.0, 5.2, T1 + 3.0, T1 + 6.6) for z in (b + 1.25, 2096.35)]
        ops += [(rect(T0 - 1.6, b + 0.1, 1.3, 2.3), "porta_sosta")]
        ops = [o for o in ops if o[0].bounds[2] < T0 - 0.2 or o[0].bounds[0] > T1 + 0.2]
        self.facade(s, roof.under(s, z0), ops, self.COL, zones=[(z0, b + 0.7, STONE, ASHLAR)], **kw)
        out, top = 1.6, 2101.0
        for q in (Side(s.uv(T0, 0), s.uv(T0, out)), Side(s.uv(T0, out), s.uv(T1, out)), Side(s.uv(T1, out), s.uv(T1, 0))):
            o = [(rect(q.L / 2, 2099.4, 0.9, 0.7), "osp_b")] if q.L > 3 else []
            gk.wall(m, d, A, q, box(0, z0, q.L, top), o, self.COL, reveal=0.15)
        for q in (Side(s.uv(T0, -4.5), s.uv(T0, 0)), Side(s.uv(T1, 0), s.uv(T1, -4.5))):
            q.panel(m, PLASTER, box(0, self.ZE - 0.5, q.L, top), pl(self.COL))
        cap = [s.uv(T0 - 0.45, out + 0.6), s.uv(T1 + 0.45, out + 0.6), s.uv(T1 + 0.45, -5.2), s.uv(T0 - 0.45, -5.2)]
        Roof(cap, [(cap[0], cap[1], top - 0.05, 0.12)], over=0.0).build(m, SLATE, ROOF, th=0.2, trim=(92, 82, 72), soffit=(130, 110, 90))
        for s in (sw, nw, ne):                                    # the band between the floors, the beams under the eaves
            s.box(d, -0.05, s.L + 0.05, band, band + 0.2, hue(SMOOTH, STONE), 0.09, 0.0, SMOOTH)
            self.rafters(s, self.ZE - 0.26, 0.75)
        self.facade(se, roof.under(se, z0), [(rect((i + 0.5) * se.L / 7, 2096.55, 0.9, 1.2), "sosta") for i in range(7)], self.COL, **{**kw, "shuts": ()})
        self.rafters(se, self.ZE - 0.26, 0.75)
        roof.build(m, SLATE, ROOF, th=0.2, trim=(84, 76, 68), soffit=(136, 116, 94))
        roof.ridges(d, SHEET, (96, 94, 92), 0.1)
        # the lower front to the south-east, three floors to the car park below
        low = Roof(Q, [(Q[1], Q[2], 2094.0, 0.4)], over=0.3, cut=Polygon(Q).buffer(0.35, join_style="mitre").difference(Polygon(P).buffer(-0.05)))
        for i in (0, 1, 2):
            s = Side(Q[i], Q[i + 1])
            shape = low.under(s, z0)
            ops = []
            if s.L > 10:
                ops = [(rect((i + 0.5) * s.L / 8, 2091.5, 1.0, 1.7), "sosta") for i in range(8)]
                gz = self.low(s)
                ops += [(rect((i + 0.5) * s.L / 8, gz + 1.0, 1.0, 1.3), "sosta") if i not in (2, 5) else (rect((i + 0.5) * s.L / 8, gz + 0.05, 1.5, 2.3), "porta_legno")
                        for i in range(8) if gz < 2088.3]
            self.facade(s, shape, ops, self.COL, zones=[(z0, max(z0 + 0.1, self.low(s) + 0.3), STONE, ASHLAR)], **kw)
        low.build(m, SLATE, ROOF, th=0.18, trim=(84, 76, 68), soffit=(136, 116, 94))
        for (x, y), s in (((-24308.6, 62252.6), ne), ((-24309.8, 62243.4), se), ((-24320.6, 62236.6), se), ((-24330.6, 62248.6), sw)):
            gk.dormer(m, d, A, roof, uv((x, y))[0], s.n, 1.5, 1.1, "abbaino_l", 0.53, SLATE, ROOF, "gable", (96, 86, 78), 0.35)
        for x, y in ((-24322.0, 62253.4), (-24324.6, 62252.0)):
            u, v = uv((x, y))[0]
            z = roof.z((u, v))
            gk.chimney(m, u, v, z - 0.5, z + 1.1, 0.6, 0.6, (120, 112, 104))


# ------------------------------------------------------------------ the hotel
class Albergo(Casa):
    """1866, pink, four storeys and a half, a gable on three sides, the lower wing clad in stone behind its terrace."""
    P = uv((-24292.3, 62274.4), (-24287.0, 62264.4), (-24269.6, 62273.5), (-24274.9, 62283.6))
    T = uv((-24274.9, 62283.6), (-24269.6, 62273.5), (-24267.3, 62274.7), (-24272.6, 62284.6))
    V = uv((-24281.9, 62267.1), (-24277.5, 62258.7), (-24263.1, 62266.2), (-24267.4, 62274.6))
    N = uv((-24248.9, 62261.2), (-24241.8, 62262.1), (-24242.5, 62267.1), (-24249.6, 62266.1))
    BAY = uv((-24290.0, 62276.2), (-24280.5, 62281.2), (-24281.6, 62283.4), (-24291.1, 62278.4))
    TERRACE = uv((-24288.6, 62264.8), (-24285.6, 62255.7), (-24277.0, 62255.2), (-24264.0, 62259.0), (-24262.6, 62262.4), (-24262.6, 62266.2), (-24272.0, 62272.0))
    COURT = uv((-24262.6, 62262.4), (-24249.8, 62262.0), (-24249.4, 62274.6), (-24258.0, 62277.4), (-24267.4, 62276.8), (-24268.0, 62271.0))
    MORE = (T, V, N, BAY, TERRACE, COURT)
    OLD = (uv((-24272.0, 62253.0), (-24245.5, 62253.0), (-24245.5, 62264.0), (-24272.0, 62264.0)),)
    COL = (222, 172, 158)
    SHUT = (88, 56, 42)
    ZE = 2103.7

    def cross(self, s, x, w, zt, back, cells, balcony=None, out=0.35):
        """A gable wall over the eaves of the Side s round x, with its roof running back into the main one."""
        m, d = self.m, self.d
        f = Side(s.uv(x - w / 2, 0.03), s.uv(x + w / 2, 0.03))
        ze = self.ZE - 0.7
        k = (zt - self.ZE - 0.25) / (w / 2)
        shape = Polygon([(0, ze), (w, ze), (w, self.ZE + 0.25), (w / 2, zt), (0, self.ZE + 0.25)])
        self.facade(f, shape, cells, self.COL, shut=self.SHUT, shuts=("alb", "alb_b"), frame=(STONE, 0.12), reveal=0.12)
        r = f.uv(w / 2, out + 0.3)
        for e, sg in ((f.a, -1), (f.b, 1)):
            x0 = e + sg * s.d * 0.55 + s.n * (out + 0.3)
            zx = self.ZE + 0.25 - 0.55 * k
            for dz, up in ((0.16, 1), (-0.04, -1)):
                m.face(SLATE if up > 0 else PLASTER, (*x0, zx + dz), (*r, zt + dz), (*(r - s.n * back), zt + dz), (*(x0 - s.n * back), zx + dz),
                       (sg * s.d[0] * k * up, sg * s.d[1] * k * up, up), hue(SLATE, ROOF) if up > 0 else pl((104, 76, 60)), 4.0)
            m.face(PLASTER, (*x0, zx - 0.22), (*r, zt - 0.22), (*r, zt + 0.18), (*x0, zx + 0.18), (*s.n, 0), pl((78, 72, 68)), 4.0)
            b0 = e - s.n * back
            m.face(PLASTER, (*e, ze), (*e, self.ZE + 0.25), (*b0, self.ZE + 0.25), (*b0, ze), (*(sg * s.d), 0), pl(self.COL), 4.0)
        if balcony:
            self.balcony(s, x, *balcony)

    def balcony(self, s, x, z, w):
        s.box(self.m, x - w / 2, x + w / 2, z - 0.14, z, hue(SMOOTH, STONE), 1.05, 0.0, SMOOTH)
        pts = [tuple(s.uv(x + q * w / 2 * 0.97, o)) for q, o in ((-1, 0.05), (-1, 1.0), (1, 1.0), (1, 0.05))]
        sk.rail(self.m, self.d, pts, z, 0.95, (72, 44, 38), post=0.35)

    def draw(self, m, d, A):
        P = self.P
        ze = self.ZE
        roof = gk.eaves(P, ze, 0.72, over=0.85)
        z0 = self.foot(P)
        b = 2091.2
        sw, se, ne, nw = [Side(P[i], P[(i + 1) % 4]) for i in range(4)]
        rows = (0.95, 3.95, 6.85, 9.6)
        win = lambda x, z: (rect(x, b + z, 1.0, 1.55), "alb")
        kw = {"shut": self.SHUT, "shuts": ("alb", "alb_b"), "frame": (STONE, 0.12), "reveal": 0.16, "sills": STONE,
              "zones": [(z0, b + 0.55, STONE, ASHLAR)]}
        # the front to the square: three axes, the door in the middle, a balcony over it and one in the gable
        L = sw.L
        ops = [win(x * L, z) for x in (0.18, 0.82) for z in rows] + [win(0.5 * L, z) for z in rows[2:]]
        ops += [(rect(0.5 * L, b + 0.15, 1.2, 2.35), "porta_alb"), (rect(0.5 * L, b + 3.35, 1.05, 2.1), "alb_b")]
        self.facade(sw, roof.under(sw, z0), ops, self.COL, **kw)
        self.slab(sw, 0.5 * L - 1.1, 0.5 * L + 1.1, b + 0.15, 1.1, n=2)
        self.balcony(sw, 0.5 * L, b + 3.3, 2.6)
        self.cross(sw, 0.5 * L, 4.6, 2106.6, 5.0, [(rect(2.3, ze - 0.05, 1.0, 1.75), "alb_b")], (ze - 0.12, 2.4))
        sw.fill(d, A, "ins_albergo", box(0.5 * L - 3.3, b + 6.0, 0.5 * L + 3.3, b + 6.52), 0.05, sk.CUT)
        # the lake side: a bay of the full height standing out a little, and windows on both sides of it
        L = nw.L
        xb, wb = 9.75, 5.3
        ops = [win(x * L, z) for x in (0.09, 0.25, 0.8) for z in rows]
        self.facade(nw, roof.under(nw, z0), ops, self.COL, **kw)
        o = 1.4
        for q in (Side(nw.uv(xb - wb / 2, 0), nw.uv(xb - wb / 2, o)), Side(nw.uv(xb + wb / 2, o), nw.uv(xb + wb / 2, 0))):
            q.panel(m, PLASTER, box(0, z0, q.L, ze), pl(self.COL))
        f = Side(nw.uv(xb - wb / 2, o), nw.uv(xb + wb / 2, o))
        self.facade(f, box(0, z0, wb, ze), [win(wb * 0.5, z) for z in rows], self.COL, **kw)
        g = Side(f.uv(-50.0), f.uv(50.0))
        self.cross(g, 50.0 + wb / 2, wb, 2106.9, 6.0, [(rect(wb / 2, ze + 0.1, 1.0, 1.35), "alb")])
        # the back over the lower wing: the wide gable with its balcony
        L = se.L
        ops = [win(x * L, z) for x in (0.1, 0.29, 0.5, 0.88) for z in rows] + [(rect(0.7 * L, b + z, 0.95, 1.4), "alb_c") for z in rows[1:]]
        ops = [q for q in ops if q[0].centroid.x < 5.0 or q[0].bounds[1] > 2098.4]
        self.facade(se, roof.under(se, z0), ops, self.COL, **kw)
        w = 11.0
        self.cross(se, 0.5 * L, w, 2107.9, 5.6, [(rect(w / 2, ze - 0.2, 1.05, 2.0), "alb_b"), (rect(w * 0.24, ze - 0.35, 0.9, 1.0), "osp_b"),
                                                 (rect(w * 0.76, ze - 0.35, 0.9, 1.0), "osp_b")], (ze - 0.28, 2.8))
        s = ne
        self.facade(s, roof.under(s, z0), [win(x * s.L, z) for x in (0.18, 0.5, 0.82) for z in rows[2:]] + [win(x * s.L, 0.95) for x in (0.3, 0.7)], self.COL, **kw)
        roof.build(m, SLATE, ROOF, th=0.24, trim=(70, 66, 64), soffit=(104, 76, 60))
        roof.ridges(d, SHEET, (92, 90, 90), 0.09)
        for (x, y), s in (((-24288.6, 62274.0), nw), ((-24284.8, 62266.4), se), ((-24273.4, 62272.6), se), ((-24273.4, 62278.4), ne), ((-24290.0, 62271.0), sw)):
            gk.dormer(m, d, A, roof, uv((x, y))[0], s.n, 1.9, 0.75, "buio", 0.72, SLATE, ROOF, "gable", (74, 70, 68), 0.3)
        c = Polygon(P).centroid
        m.box(METAL, c.x - 1.6, c.x + 1.6, c.y - 0.8, c.y + 0.8, 2106.5, 2108.4, (72, 72, 74), skip=("-z",))
        # the lower wings: pink to the north-east, grey stone with wide windows to the south-east
        for Q, zt, mat, col in ((self.T, 2100.4, PLASTER, self.COL), (self.V, 2098.2, ASHLAR, (150, 150, 148))):
            zq = self.foot(Q)
            for s in gk.sides(Q):
                if any(Polygon(o).buffer(0.2).contains(shapely.Point(*s.uv(s.L / 2, 0.15))) for o in (P, self.T, self.V) if o is not Q):
                    continue
                gz = self.low(s)
                if mat == PLASTER:
                    ops = [(rect((i + 0.5) * s.L / 3, z, 1.0, 1.4), "alb") for i in range(3) for z in (zt - 2.5, zt - 5.4, zt - 8.6)] if s.L > 6 else []
                    ops = [q for q in ops if q[0].bounds[1] > gz + 0.4]
                    self.facade(s, box(0, zq, s.L, zt), ops, col, **{**kw, "zones": ()})
                else:
                    n = max(1, int(s.L // 3.6))
                    ops = [(rect((i + 0.5) * s.L / n, max(gz + 0.9, zt - 2.3), 2.5, 1.35), "alb_g") for i in range(n)]
                    self.facade(s, box(0, zq, s.L, zt), ops, col, mat, reveal=0.2, frame=((206, 202, 196), 0.08))
            m.flat_roof(Q, zt, (146, 144, 140), parapet=0.0)
            m.ring(PLASTER, gk.ccw(Polygon(Q).buffer(0.3, join_style="mitre").exterior.coords[:-1]), zt - 0.3, zt + 0.12, pl((92, 90, 90)), 4.0)
            m.poly_flat(PLASTER, Polygon(Q).buffer(0.3, join_style="mitre").exterior.coords[:-1], zt + 0.12, True, pl((132, 130, 128)), 4.0)
        # the small house to the east: rubble, one slope of rusty sheet
        Q = gk.ccw(self.N)
        zq = self.foot(Q)
        r = Roof(Q, [(Q[gk.looking(Q, (0, 1))], Q[(gk.looking(Q, (0, 1)) + 1) % 4], 2097.8, 0.17)], over=0.3)
        for s in gk.sides(Q):
            gz = self.low(s)
            ops = [(rect(s.L / 2, gz + 2.6, 1.0, 1.25), "osp_c"), (rect(s.L / 2 - 0.4, gz + 0.1, 0.95, 1.8), "porta_legno")] if s.n[1] < -0.8 or s.n[0] > 0.8 else []
            self.facade(s, r.under(s, zq), ops, (142, 134, 122), RUBBLE, reveal=0.25)
        r.build(m, SHEET, RUST, th=0.12, trim=(96, 70, 58), soffit=(110, 90, 74))
        # the terrace and the walled lawn behind it: raised ground inside rubble walls, a parapet on the open sides
        houses = shapely.unary_union([Polygon(q) for q in (P, self.T, self.V, self.N)])
        for Q, zt, mat, col in ((self.TERRACE, 2094.6, SMOOTH, (176, 172, 164)), (self.COURT, 2095.75, "mp_kit_gravel", (92, 108, 58))):
            Q = gk.ccw(Q)
            m.poly_flat(mat, Q, zt, True, hue(mat, col), 2.0)
            zq = self.foot(Q)
            for s in gk.sides(Q):
                mid = shapely.Point(*s.uv(s.L / 2, 0.4))
                if houses.contains(mid) or (zt < 2095 and Polygon(self.COURT).contains(mid)):
                    continue
                low = Q is not None and zt > 2095 and Polygon(self.TERRACE).contains(mid)
                gk.low_wall(m, [tuple(s.uv(0.0, -0.27)), tuple(s.uv(s.L, -0.27))], lambda u, v, z=zt: z, 0.12 if low else 0.62, 0.54, (166, 158, 144),
                            below=zt - zq, coping=(170, 168, 162))


# ------------------------------------------------------------------ the restaurant on the lake side
class CasaLago(Casa):
    P = uv((-24281.8, 62289.6), (-24273.4, 62289.4), (-24273.0, 62309.8), (-24281.4, 62310.0))
    T = uv((-24273.4, 62289.4), (-24269.2, 62289.3), (-24269.0, 62309.7), (-24273.0, 62309.8))
    W = uv((-24284.6, 62289.8), (-24281.8, 62289.6), (-24281.5, 62303.0), (-24284.3, 62303.0))
    MORE = (T, W)
    COL = (186, 178, 158)

    def draw(self, m, d, A):
        P = gk.ccw(self.P)
        roof = gk.gable(P, (0, 1), 2097.9, 2100.75, over=0.6)
        z0 = self.foot(P)
        grey = (92, 88, 80)
        kw = {"shut": grey, "shuts": ("osp_c",), "reveal": 0.18}
        for s in gk.sides(P):
            b = self.low(s)
            shape = roof.under(s, z0)
            L = s.L
            if s.n[0] > 0.8:
                ops = []
            elif s.n[0] < -0.8:                                   # north end to the left
                ops = [(rect(x * L, b + 4.4, 0.85, 1.1), "osp_c") for x in (0.12, 0.38, 0.64, 0.85)]
                ops += [(rect(0.12 * L, b + 2.1, 0.7, 0.35), "buio"), (rect(0.26 * L, b + 0.05, 2.6, 2.6), "porta_rossa")]
                ops += [(rect(x * L, b + 0.75, 2.6, 1.9), "serranda") for x in (0.46, 0.62)] + [(rect(0.76 * L, b + 0.05, 1.6, 2.5), "porta_v"),
                        (rect(0.9 * L, b + 0.05, 2.2, 2.5), "vetrata")]
            else:
                ops = [(rect(L / 2, b + 6.2, 2.0, 1.7), "portone"), (rect(0.25 * L, b + 3.8, 0.9, 1.2), "osp_c"), (rect(0.75 * L, b + 3.8, 0.9, 1.2), "osp_c"),
                       (rect(0.5 * L, b + 0.05, 1.2, 2.2), "porta_legno")]
            self.facade(s, shape, ops, self.COL, zones=[(z0, b + 0.35, (150, 147, 140), ASHLAR)], **kw)
        roof.build(m, SLATE, (100, 98, 98), th=0.18, trim=(74, 66, 60), soffit=(112, 90, 72))
        for y in (293.4, 297.2, 301.0, 304.8):
            for x, o in ((-24280.4, -1), (-24274.6, 1)):
                gk.dormer(m, d, A, roof, uv((x, 62000 + y))[0], (o, 0), 1.35, 0.95, "abbaino_l", 0.67, SLATE, (100, 98, 98), "gable", (88, 78, 70), 0.25)
        u, v = uv((-24277.4, 62299.0))[0]
        gk.chimney(m, u + 0.9, v, 2099.5, 2101.9, 0.7, 0.7, (150, 144, 134))
        Q = gk.ccw(self.T)
        zq = self.foot(Q)
        for s in gk.sides(Q):
            if s.n[0] < -0.8:
                continue
            b = self.low(s)
            ops = [(rect((i + 0.5) * s.L / 5, b + 1.6, 0.9, 1.1), "osp_b") for i in (0, 1, 3, 4)] + [(rect(s.L / 2, b + 0.05, 1.0, 2.1), "porta_legno")] if s.L > 6 else []
            self.facade(s, box(0, zq, s.L, 2095.7), ops, self.COL, reveal=0.18)
        m.flat_roof(Q, 2095.7, (124, 120, 114), parapet=0.0)
        m.ring(SHEET, gk.ccw(Polygon(Q).buffer(0.25, join_style="mitre").exterior.coords[:-1]), 2095.5, 2095.82, hue(SHEET, (96, 90, 84)), 4.0)
        m.poly_flat(SHEET, Polygon(Q).buffer(0.25, join_style="mitre").exterior.coords[:-1], 2095.82, True, hue(SHEET, (124, 118, 110)), 4.0)
        # the lean-to roof over the tables, on brackets
        W = self.W
        c = Roof(W, [(W[3], W[0], 2093.75, 0.36)], over=0.25)
        c.build(m, SLATE, (100, 98, 98), th=0.14, trim=(74, 66, 60), soffit=(112, 90, 72))
        s = Side(W[3], W[0])
        for i in range(5):
            p = s.uv(0.3 + i * (s.L - 0.6) / 4, -0.2)
            q = p - s.n * 2.45
            d.tube(PLASTER, [d.F.W(*p, 2093.6), d.F.W(*q, 2092.75)], 0.09, pl((92, 68, 50)), 4)


# ------------------------------------------------------------------ to the east
class Rimessa(Casa):
    """The former stable, today rooms: two pitched roofs in an L, three floors, red-brown shutters."""
    Q0 = np.array(uv((-24193.5, 62235.0))[0])
    E1, E2 = np.array([0.722, -0.692]), np.array([-0.692, -0.722])
    COL = (188, 176, 154)
    SHUT = (124, 62, 50)
    MATTE = (118, 112, 106)

    @classmethod
    def at(cls, a, b):
        return tuple(cls.Q0 + a * cls.E1 + b * cls.E2)

    def outline(self):
        return Polygon([self.at(a, b) for a, b in ((-1, -1), (24.6, -1), (24.6, 11.2), (13.6, 11.2), (13.6, 20.2), (-1, 20.2))])

    def draw(self, m, d, A):
        at = self.at
        P1 = gk.ccw([at(0, 0), at(16.2, 0), at(16.2, 10.2), at(0, 10.2)])
        P2 = gk.ccw([at(0.2, 5.1), at(10.9, 5.1), at(10.9, 18.9), at(0.2, 18.9)])
        P3 = gk.ccw([at(16.2, 0.4), at(23.4, 0.4), at(23.4, 9.8), at(16.2, 9.8)])
        z0 = min(self.foot(P) for P in (P1, P2, P3))
        R = (gk.gable(P1, self.E1, 2097.4, 2101.7, over=0.6), gk.gable(P2, self.E2, 2097.6, 2100.5, over=0.6), gk.gable(P3, self.E1, 2093.8, 2096.0, over=0.4))
        for j, (P, r) in enumerate(zip((P1, P2, P3), R)):
            other = Polygon((P2, P1, P1)[j])
            for s in gk.sides(P):
                if j and other.buffer(0.05).contains(shapely.Point(*s.uv(s.L / 2, 0.3))):
                    continue
                shape = r.under(s, z0)
                b = self.low(s)
                n = max(2, int(round(s.L / 3.3)))
                ops = []
                for i in range(n):
                    x = (i + 0.5) * s.L / n
                    if other.buffer(0.7).contains(shapely.Point(*s.uv(x, 0.3))):
                        continue
                    zs = (1.0,) if j == 2 else (1.0, 3.75, 6.4)
                    ops += [(rect(x, b + z, 1.0, 1.25 if z < 6 else 1.05), "rim") for z in zs]
                if j == 1 and s.L < 10:                           # the door in the gable to the south-west
                    ops = [o for o in ops if o[0].bounds[1] > b + 1.5 or o[0].centroid.x > s.L / 2] + [(rect(s.L * 0.28, b + 0.05, 1.3, 2.2), "porta_legno")]
                self.facade(s, shape, ops, self.COL, shut=self.SHUT, shuts=("rim",), zones=[(z0, b + 0.35, (150, 145, 134), RUBBLE)], reveal=0.22)
            r.build(m, SLATE, self.MATTE, th=0.16, trim=(84, 72, 62), soffit=(126, 104, 82))
        gk.chimney(m, *at(5.0, 5.6), 2100.2, 2102.6, 0.7, 0.7, (150, 140, 126))
        gk.chimney(m, *at(3.4, 14.6), 2099.2, 2101.6, 0.6, 0.6, (150, 140, 126))


class Bassa(Casa):
    """The long low building along the track."""
    P = uv((-24165.3, 62214.2), (-24133.6, 62207.1), (-24132.0, 62214.6), (-24163.5, 62222.2))
    OLD = (uv((-24167.5, 62212.0), (-24133.0, 62204.5), (-24131.0, 62215.0), (-24165.0, 62223.5)),)

    def draw(self, m, d, A):
        P = gk.ccw(self.P)
        roof = gk.gable(P, (31.6, -7.3), 2093.4, 2095.3, over=0.5)
        z0 = self.foot(P)
        for s in gk.sides(P):
            shape = roof.under(s, z0)
            b = self.low(s)
            n = max(1, int(round(s.L / 4.0)))
            ops = [(rect((i + 0.5) * s.L / n, b + 0.05, 2.4, 2.4), "portone") if s.n[1] > 0.8 and i % 3 != 2 else (rect((i + 0.5) * s.L / n, b + 1.5, 1.0, 0.8), "osp_b")
                   for i in range(n)]
            self.facade(s, shape, ops, (188, 178, 158), reveal=0.2, zones=[(z0, b + 0.5, (150, 145, 134), RUBBLE)])
        roof.build(m, SLATE, (112, 100, 92), th=0.14, trim=(84, 70, 58), soffit=(126, 104, 82))


class Caserma(Casa):
    """The barracks of the fort above the lake."""
    P = uv((-24247.5, 62402.9), (-24242.0, 62395.0), (-24223.5, 62408.0), (-24229.1, 62415.8))
    OLD = (uv((-24250.5, 62403.0), (-24242.5, 62391.5), (-24219.5, 62407.5), (-24228.0, 62419.5)),)

    def draw(self, m, d, A):
        P = gk.ccw(self.P)
        roof = gk.gable(P, (18.5, 13.0), 2100.0, 2102.2, over=0.45)
        z0 = self.foot(P)
        for s in gk.sides(P):
            shape = roof.under(s, z0)
            b = self.low(s)
            n = max(2, int(round(s.L / 3.2)))
            ops = [(rect((i + 0.5) * s.L / n, 2097.9, 1.0, 1.1), "osp_c") for i in range(n)] if b < 2097.4 else []
            self.facade(s, shape, ops, (172, 164, 148), reveal=0.2, shut=(98, 84, 66), shuts=("osp_c",), zones=[(z0, min(b, 2097.0) + 0.6, (150, 145, 134), RUBBLE)])
        roof.build(m, SLATE, (108, 98, 92), th=0.15, trim=(84, 72, 62), soffit=(126, 104, 82))


class Baite(Casa):
    """The washhouse behind the hotel and the huts to the east: rubble, a door, a rusty or grey pitched sheet roof."""
    HUTS = (((-24256.4, 62287.4), 7.0, 5.0, 82, 2.5, RUST), ((-24129.0, 62221.0), 9.6, 9.0, -14, 3.4, (112, 110, 108)))

    @staticmethod
    def corners(c, L, W, deg):
        t = np.array([math.cos(math.radians(deg)), math.sin(math.radians(deg))])
        n = np.array([-t[1], t[0]])
        c = np.array(uv(c)[0])
        return [tuple(c + a * t * L / 2 + b * n * W / 2) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], t

    def outline(self):
        return shapely.unary_union([Polygon(self.corners(*h[:4])[0]).buffer(1.6) for h in self.HUTS]
                                    + [Polygon(uv((-24136.5, 62214.0), (-24118.8, 62214.0), (-24118.8, 62228.5), (-24136.5, 62228.5)))])

    def draw(self, m, d, A):
        for c, L, W, deg, h, col in self.HUTS:
            P, t = self.corners(c, L, W, deg)
            zg = max(self.g(*p) for p in P)
            roof = gk.gable(P, t, zg + h, zg + h + W * 0.3, over=0.4)
            z0 = self.foot(P)
            for s in gk.sides(P):
                b = self.low(s)
                ops = [(rect(s.L / 2, b + 0.05, 1.0, 1.95), "porta_legno")] if s.L < L * 0.95 or L == W else [(rect(s.L / 2, b + 1.1, 0.8, 0.7), "osp_b")]
                self.facade(s, roof.under(s, z0), ops, (152, 146, 134), RUBBLE, reveal=0.35, inside=(140, 134, 122))
            roof.build(m, SHEET, col, th=0.1, trim=(92, 74, 62), soffit=(118, 98, 80))
            e = np.array(P[1]) * 0.35 + np.array(P[3]) * 0.65
            gk.chimney(m, *e, roof.z(e) - 0.3, zg + h + W * 0.3 + 0.7, 0.45, 0.45, (128, 96, 84))


class Servizio(Casa):
    """The flat concrete building below the old road."""
    P = uv((-24253.5, 62155.4), (-24236.5, 62154.8), (-24236.2, 62162.0), (-24253.2, 62162.6))

    def draw(self, m, d, A):
        P = gk.ccw(self.P)
        z0 = self.foot(P)
        for s in gk.sides(P):
            b = self.low(s)
            ops = [(rect(s.L / 2, b + 0.05, 2.6, 2.2), "garage")] if s.n[0] < -0.8 and b < 2077.6 else []
            self.facade(s, box(0, z0, s.L, 2080.0), ops, (170, 168, 162), SMOOTH, reveal=0.25)
        m.flat_roof(P, 2080.0, (150, 148, 142), parapet=0.2, wall_col=(168, 166, 160))


CASE = [Ospizio, Scuderia, Sosta, Albergo, CasaLago, Rimessa, Bassa, Caserma, Baite, Servizio]
