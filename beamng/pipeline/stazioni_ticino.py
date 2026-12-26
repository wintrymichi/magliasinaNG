"""The five railway stations of Ticino, each modelled by hand from free photos and the survey (michi 2026-12-23:
"modella a mano le stazioni del treno di bellinzona lugano chiasso mendrisio locarno").

Sources: Wikimedia Commons and Mapillary photos (draft release foto-stazioni-ticino / foto-lugano, authors and licences
in dati/stazioni_ticino_foto.json), swisstopo orthophoto and height models, OpenStreetMap outlines of the platforms and
the roofs (dati/stazioni_ticino.json, level coordinates). The railway's name on the signs is a parody.

A finishing step of build_level.py (FINISH "stazioni_ticino"): one shape pair per station, written by
case_kit.run_step, only in the zone that holds the station.
"""
import json
import os
import numpy as np
import shapely
from PIL import Image, ImageDraw
import bng
import case_kit as ck
import passaggi
import stazioni_kit as sk
import stazioni_sotto as sotto
from breno import Frame, ROOF_TILE
from config import LEVEL_NAME
from stazioni_kit import (Side, arch, rect, pl, band, cornice, modillions, moulding, box_outline, hip, platform, canopy,
                          two_faced, hangers, clock, bench, bins, machine, rail, stair_well, m_flat, METAL, STONE_M, ATLAS,
                          CUT, ASPHALT, WHITE)

DATI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "dati")
DATA = os.path.join(DATI, "stazioni_ticino.json")


class Station:
    """What the stations share: the OSM outlines in the station's frame and the area the old pieces leave."""
    NAME = ""                 # key of DATA
    CENTRE = (0.0, 0.0)       # level coordinates, chooses the zone
    CUTS = ()                 # frame boxes (u0, v0, u1, v1) or OSM ids whose old pieces go
    RADIUS = 500.0

    top = None                # top(x, y): the old floor's height in the level (stazioni_sotto.Top), None in the tests

    def foot(self, z, down=0.65, up=0.5):
        """The height of a ramp's foot at (u, v): the old floor there plus 1 cm, near the drawn height z."""
        def at(u, v):
            return z if self.top is None else min(max(self.top(*self.F.W(u, v, 0)[:2]) + 0.01, z - down), z + up)
        return at

    def osm(self, key):
        P = np.array(json.load(open(DATA, encoding="utf-8"))[self.NAME][key])
        return np.stack(self.F.uv(P), -1)

    def bounds(self):
        """(x0, y0, x1, y1) of the outline in level coordinates."""
        P = np.array([self.F.W(u, v, 0)[:2] for g in sk._polys(self.outline()) for u, v in g.exterior.coords])
        return (*P.min(0), *P.max(0))

    def site(self, grow=30.0):
        """bounds() with the squares round the outline: where the ramps start."""
        x0, y0, x1, y1 = self.bounds()
        return x0 - grow, y0 - grow, x1 + grow, y1 + grow

    def outline(self):
        g = [shapely.box(*c) if not isinstance(c, str) else shapely.Polygon(self.osm(c)).buffer(1.0, join_style="mitre") for c in self.CUTS]
        return shapely.unary_union(g)

    def track_furniture(self, m, d, A, us, v, z, zs, tracks, w=1.3, keep=()):
        """Track signs, station boards, clocks, benches and bins along an island platform's axis (columns at `us`)."""
        for i, u in enumerate(us):
            k = i % 4
            if k == 0:
                for q, t in (((-1, tracks[0]), (1, tracks[-1])) if tracks[0] != tracks[-1] else ((0, tracks[0]),)):
                    vv = v + q * w
                    two_faced(m, d, A, f"track{t}", u + 2.2, vv, zs - 0.75, 1.0, 0.5)
                    hangers(m, u + 2.2, vv, 1.0, zs - 0.25, zs + 0.05)
            elif k == 1:
                two_faced(m, d, A, "name", u + 3.0, v, zs - 0.85, 2.7, 0.45, axis="v")
                hangers(m, u + 3.0, v, 2.7, zs - 0.4, zs + 0.05, axis="v")
            elif k == 2:
                two_faced(m, d, A, "departures", u + 2.4, v, zs - 1.0, 1.25, 0.7)
                hangers(m, u + 2.4, v, 1.25, zs - 0.3, zs + 0.05)
                clock(m, d, A, u - 2.4, v, zs - 0.75)
                hangers(m, u - 2.4, v, 0.05, zs - 0.35, zs + 0.05)
            if any(a - 1.2 < u + q < b + 1.2 for a, b in keep for q in (1.2, 2.5, 4.4)):      # the wells of the stairs
                continue
            if k in (0, 2):
                bench(m, u + 4.4, v, z)
            elif k == 3:
                bins(m, u + 1.2, v, z)
                two_faced(m, d, A, "timetable", u + 4.0, v, z + 0.7, 1.0, 1.42, axis="v")


# ================================================================== Lugano
RED = (190, 70, 50)
MAROON = (130, 46, 42)
WH = (232, 228, 218)


class Lugano(Station):
    """The red station of 1874-1910 on the hill: the tall block with its portico of three arches, the arcades and the
    two pavilions, the big square canopy of 2016, the platforms with their flat canopies, the kiosk building."""
    NAME = "lugano"
    CENTRE = (6000.0, 1610.0)
    F = Frame((6013.0, 1609.0), (5990.321, 1706.394))
    ZLO, ZHI = 334.9, 356.0
    G = 335.1                                                    # the square at the foot of the walls
    CUTS = ((-68.0, -6.5, 2.8, 24.0), (2.0, -5.0, 86.5, 15.5), (-85.0, 13.0, 122.0, 21.0), "w177231023", "w306262153")

    def build(self, A, g):
        m, d, self.g = self.m, self.d, g
        self.wells = passaggi.wells(self.NAME)               # the stairs down to the passages under the tracks
        w = pl(WH)
        self.main(m, d, A, w)
        self.big_canopy(m, d, A)
        self.kiosk(m, d, A)
        self.tracks(m, d, A)

    # ---------------------------------------------------------- the red building
    def zones(self, z1):
        G = self.G
        return [(G - 0.8, G + 4.15, MAROON), (G + 4.15, G + z1, RED)]

    def pavilion(self, m, d, A, w, P, sides, top=12.8):
        """The two-storey pavilions; sides: [(edge index, kind)], kinds 'big', 'arches3', 'back', None."""
        G = self.G
        for i in range(4):
            sd = Side(P[i], P[(i + 1) % 4])
            kind = sides.get(i)
            ops = []
            c = sd.L / 2
            if kind == "big":
                ops = [(arch(c, G + 0.95, 2.9, 4.75), "arch_big"), (rect(c, G + 8.45, 1.3, 2.35), "louvre")]
            elif kind == "arches3":
                ops = [(arch(s, G + 0.05 if s == c else G + 0.95, 2.0, 5.2 if s == c else 4.3), "arch_door" if s == c else "arch") for s in (2.7, c, sd.L - 2.7)]
                ops += [(rect(s, G + 8.45, 1.15, 2.2), "louvre") for s in (2.7, c, sd.L - 2.7)]
            elif kind == "back":
                ops = [(rect(s, G + 0.05, 1.5, 3.0), "door") for s in (2.2, sd.L - 2.2)]
                ops += [(rect(s, G + 8.45, 1.15, 2.2), "louvre") for s in (2.2, sd.L - 2.2)]
            elif kind == "plain":
                ops = [(rect(s, G + 8.45, 1.1, 2.1), "louvre") for s in (3.0, sd.L - 3.0)]
            sd.wall(m, d, A, self.zones(top), ops)
            if kind == "big":
                sd.archivolt(m, c, G + 0.95, 2.9, 4.75, w, 0.5)
                sd.box(m, c - 1.7, c + 1.7, G + 0.3, G + 0.95, w, 0.14)
                sd.box(m, c - 1.45, c + 1.45, G + 4.2, G + 4.36, w, -0.05, -0.22)
                sd.frame(m, c, G + 8.45, 1.3, 2.35, w, b=0.26, cornice=True)
            if kind == "arches3":
                for s in (2.7, c, sd.L - 2.7):
                    sd.archivolt(m, s, G + 0.95, 2.0, 4.3, w, 0.42)
                    sd.frame(m, s, G + 8.45, 1.15, 2.2, w, cornice=True)
            if kind in ("back", "plain"):
                for s in ((2.2, sd.L - 2.2) if kind == "back" else (3.0, sd.L - 3.0)):
                    sd.frame(m, s, G + 8.45, 1.15 if kind == "back" else 1.1, 2.2 if kind == "back" else 2.1, w, cornice=True)
                    if kind == "back":
                        sd.frame(m, s, G + 0.05, 1.5, 3.0, w, sill=False)
        self.stripes(m, P, w, top)

    def stripes(self, m, P, w, top, openings=()):
        """Plinth, impost band, floor cornice, sill band and the eaves of a block."""
        G = self.G
        moulding(m, P, [(0.1, G - 0.8), (0.1, G + 0.72), (0.04, G + 0.8), (0, G + 0.8)], pl((206, 200, 188)))
        cornice(m, P, G + 6.6, G + 7.3, 0.36, w)
        band(m, P, G + 7.95, G + 8.15, 0.07, w)
        if top > 8:
            band(m, P, G + top - 1.45, G + top - 1.3, 0.06, w)
            cornice(m, P, G + top - 0.75, G + top, 0.62, w)

    def impost(self, m, sd, w, gaps):
        """The impost band of the ground floor, open at the arches `gaps` [(s0, s1)]."""
        G = self.G
        s = 0.0
        for a, b in sorted(gaps) + [(sd.L, sd.L)]:
            if a - s > 0.05:
                sd.box(m, s, a, G + 4.1, G + 4.34, w, 0.09)
            s = b

    def main(self, m, d, A, w):
        G = self.G
        C = box_outline(24.6, 46.2, -3.95, 15.2)
        S = box_outline(3.0, 12.3, -0.7, 14.4)
        N = box_outline(58.2, 66.0, -1.05, 14.1)
        # ---- the two pavilions (edges: 0 the square, 1 +u, 2 the tracks, 3 -u)
        self.pavilion(m, d, A, w, S, {0: "big", 1: None, 2: "back", 3: "arches3"})
        self.pavilion(m, d, A, w, N, {0: "big", 1: "plain", 2: "back", 3: None})
        for P, i, r in ((S, 0, 1.95), (N, 0, 1.95), (S, 3, None), (N, 1, 0), (S, 2, 0), (N, 2, 0)):
            sd = Side(P[i], P[(i + 1) % 4])
            gaps = [(sd.L / 2 - r, sd.L / 2 + r)] if r else [(s - 1.42, s + 1.42) for s in (2.7, sd.L / 2, sd.L - 2.7)] if r is None else \
                [(s - 0.95, s + 0.95) for s in (2.2, sd.L - 2.2)] if i == 2 else []
            self.impost(m, sd, w, gaps)
        hip(m, 3.0, 12.3, -0.7, 14.4, G + 12.8, G + 13.9, over=0.62)
        hip(m, 58.2, 66.0, -1.05, 14.1, G + 12.8, G + 13.9, over=0.62)
        self.tower(m, d, A, w, C)
        for u0, u1 in ((12.3, 24.6), (46.2, 58.2)):
            self.link(m, d, A, w, u0, u1)
        self.low_wing(m, d, A, w)
        st = pl((206, 200, 188))
        for P in (S, C, N, [(12.3, 0.1), (24.6, 0.1), (24.6, 14.35), (12.3, 14.35)], [(46.2, 0.1), (58.2, 0.1), (58.2, 14.35), (46.2, 14.35)],
                  box_outline(66.0, 85.35, -0.05, 14.0)):
            moulding(m, P, [(0.13, G - 0.9), (0.13, G + 0.06), (-0.5, G + 0.06)], st)
        self.bus_shelter(m, d, A)
        # the marquee of the entrance under the big canopy, the lettering and the clock beside it
        sd = Side(S[3], S[0])
        c = sd.L / 2
        a, b = sd.uv(c - 1.9, 1.9), sd.uv(c + 1.9, 0)
        m.box(METAL, min(a[0], b[0]), max(a[0], b[0]), min(a[1], b[1]), max(a[1], b[1]), G + 3.35, G + 3.5, (40, 42, 46))
        g = shapely.box(c - 1.7, G + 3.5, c + 1.7, G + 3.95)
        sd.box(m, c - 1.7, c + 1.7, G + 3.5, G + 3.95, (190, 26, 32), 1.2, 1.1, METAL)
        sd.fill(d, A, "operator", g, 1.215)
        x = sd.uv(c + 2.55, 0.35)
        clock(m, d, A, x[0], x[1], G + 5.1, 0.42)

    def tower(self, m, d, A, w, C):
        G, top = self.G, 15.5
        xs = [2.0, 6.95, 10.8, 14.65, 19.6]                          # the five axes of the front
        for i in range(4):
            sd = Side(C[i], C[(i + 1) % 4])
            ops, frames = [], []
            if i in (0, 2):
                x = xs
                port = [6.95, 10.8, 14.65] if i == 0 else []
                for s in port:
                    ops.append((arch(s, G + 0.05, 2.3, 5.45), None))
                for s in ([2.0, 19.6] if i == 0 else xs):
                    ops.append((rect(s, G + 0.05, 1.35, 3.1), "door"))
            else:
                x = [2.0, 6.3, 12.8, 17.1] if i == 1 else [2.05, 6.35, 12.85, 17.15]
                port = []
            for s in x:
                near = i == 0 and s in (6.95, 10.8, 14.65)
                blind = "win" if near or i == 2 else "louvre"
                ops.append((rect(s, G + 8.45, 1.15, 2.45), blind))
                ops.append((rect(s, G + 12.35, 0.95, 1.1), "win_small"))
                frames.append((s, near))
            sd.wall(m, d, A, self.zones(top), ops)
            for s, near in frames:
                sd.frame(m, s, G + 8.45, 1.15, 2.45, w, b=0.24, cornice=not near, pediment="seg" if near else None)
                sd.frame(m, s, G + 12.35, 0.95, 1.1, w, b=0.2, ears=0.12)
            gaps = [(s - 1.15, s + 1.15) for s in port]
            for s in ([2.0, 19.6] if i == 0 else xs if i == 2 else []):
                sd.rustic(m, s - 1.0, s - 0.675, G + 0.8, G + 3.15, w, 0.11, 0.4, 0.14, (1, 0))
                sd.rustic(m, s + 0.675, s + 1.0, G + 0.8, G + 3.15, w, 0.11, 0.4, 0.14, (0, 1))
                sd.box(m, s - 1.0, s + 1.0, G + 3.15, G + 3.45, w, 0.12)
                sd.box(m, s - 1.15, s + 1.15, G + 3.45, G + 3.62, w, 0.26)
            for s in port:
                sd.archivolt(m, s, G + 0.05, 2.3, 5.45, w, 0.4, 0.12)
            if i == 0:
                # the four piers of the portico, in stone courses, and the dark hall behind the arches
                for a, b in ((5.05, 5.8), (8.1, 9.65), (11.95, 13.5), (15.8, 16.55)):
                    sd.rustic(m, a, b, G + 0.05, G + 4.1, w, 0.2, 0.5)
                    sd.box(m, a - 0.06, b + 0.06, G + 4.1, G + 4.36, w, 0.28)
                back = 2.6
                for s in port:
                    sd.fill(d, A, "arch_door", arch(s, G + 0.05, 2.7, 5.2), -back)
                sd.panel(m, sk.PLASTER, shapely.box(5.4, G, 16.2, G + 6.1), pl((150, 60, 48)), -back - 0.02)
                p, q = sd.uv(5.4, 0), sd.uv(16.2, -back)
                b0 = (min(p[0], q[0]), max(p[0], q[0]), min(p[1], q[1]), max(p[1], q[1]))
                m_flat(m, sk.PLASTER, shapely.box(b0[0], b0[2], b0[1], b0[3]), G + 6.05, pl((214, 206, 192)), up=False)
                m_flat(m, STONE_M, shapely.box(b0[0], b0[2], b0[1], b0[3]), G + 0.06, (150, 146, 138))
                Side(sd.uv(5.4, 0), sd.uv(5.4, -back)).panel(m, sk.PLASTER, shapely.box(0, G, back, G + 6.1), pl((150, 60, 48)))
                Side(sd.uv(16.2, -back), sd.uv(16.2, 0)).panel(m, sk.PLASTER, shapely.box(0, G, back, G + 6.1), pl((150, 60, 48)))
                # the flags over the middle arch
                for q, c in ((-0.55, (186, 30, 40)), (0.0, (206, 34, 40)), (0.55, (44, 62, 130))):
                    a, b = sd.uv(10.8 + q, 0.1), sd.uv(10.8 + q * 1.7, 1.5)
                    W = m.F.W
                    m.tube(METAL, [W(a[0], a[1], G + 7.5), W(b[0], b[1], G + 9.1)], 0.03, (210, 210, 206), 5)
                    e = sd.uv(10.8 + q * 1.7 + 0.5, 1.15)
                    for nn in (1, -1):
                        n = sd._world(m, (0.3 * nn, 0.9 * nn, 0))
                        d.quad(METAL, [W(b[0], b[1], G + 9.05), W(*sd.uv(10.8 + q * 1.45, 1.05), G + 8.55), W(*sd.uv(10.8 + q * 1.45 + 0.35, 1.0), G + 7.4), W(e[0], e[1], G + 7.75)], n, [(0, 0)] * 4, c)
            self.impost(m, sd, w, [(5.0, 16.6)] if i == 0 else [(-0.1, 9.0)] if i == 3 else [(-0.1, 0.0)])
            _ = gaps
        moulding(m, C, [(0.1, G - 0.8), (0.1, G + 0.72), (0.04, G + 0.8), (0, G + 0.8)], pl((206, 200, 188)), skip=(0,))
        sd = Side(C[0], C[1])
        for a, b in ((0, 1.3), (2.7, 5.8), (15.8, 18.9), (20.3, sd.L)):
            sd.box(m, a, b, G - 0.8, G + 0.8, pl((206, 200, 188)), 0.1)
        cornice(m, C, G + 6.75, G + 7.45, 0.36, w)
        band(m, C, G + 7.95, G + 8.17, 0.08, w)
        band(m, C, G + top - 1.75, G + top - 1.55, 0.07, w)
        moulding(m, C, [(0, G + top - 1.2), (0.14, G + top - 1.2), (0.14, G + top - 1.05), (0.06, G + top - 1.0)], w)
        modillions(m, C, G + top - 0.86, G + top - 0.5, 0.0, 0.66, w)
        moulding(m, C, [(0, G + top - 0.5), (0.8, G + top - 0.5), (0.8, G + top - 0.3), (0.92, G + top - 0.22), (0.95, G + top), (0, G + top + 0.02)], w)
        hip(m, 24.6, 46.2, -3.95, 15.2, G + top, G + 18.1, over=0.95)
        for u, v, h in ((29.5, 2.5, 0.9), (41.0, 9.5, 0.9), (30.5, 9.0, 0.7)):
            z = m.roof_z(23.65, 47.15, -4.9, 16.15, G + top, G + 18.1, u, v)
            m.box(METAL, u - 0.35, u + 0.35, v - 0.3, v + 0.3, z - 0.2, z + h, (92, 92, 94), skip=("-z",))
        m.box(METAL, 34.2, 36.8, 4.6, 6.8, G + 17.6, G + 18.45, (150, 168, 176), skip=("-z",))   # the skylight

    def link(self, m, d, A, w, u0, u1):
        """The arcade between a pavilion and the tower: four glazed arches on fluted columns under a terrace, the
        first floor set back behind it."""
        G = self.G
        sd = Side((u0, 0.1), (u1, 0.1))
        L = sd.L
        p = (L - 0.5) / 4
        cs = [0.25 + p * (i + 0.5) for i in range(4)]
        aw = p - 0.78
        ops = [(arch(s, G + 0.08, aw, 5.6), "arch_hall") for s in cs]
        sd.wall(m, d, A, [(G - 0.8, G + 0.05, MAROON), (G + 0.05, G + 6.9, RED)], ops, reveal=0.42)
        for s in cs:
            sd.archivolt(m, s, G + 0.08, aw, 5.6, w, 0.36, 0.1)
        for i in range(5):
            s = 0.25 + p * i
            zi = G + 0.08 + 5.6 - aw / 2
            sd.box(m, max(0, s - 0.34), min(L, s + 0.34), G + 0.05, G + 0.62, w, 0.24)
            if 0 < i < 4:
                for q in (-0.15, 0.15):
                    sd.column(m, s + q, G + 0.62, zi - 0.02, w, 0.12, 0.08, 8)
            else:
                sd.box(m, max(0, s - 0.3), min(L, s + 0.3), G + 0.62, zi, w, 0.1)
            sd.box(m, max(0, s - 0.4), min(L, s + 0.4), zi - 0.02, zi + 0.2, w, 0.26)
        P = [(u0, 0.1), (u1, 0.1)]
        cornice(m, P, G + 6.3, G + 6.95, 0.42, w, closed=False)
        # the terrace and its parapet
        m_flat(m, STONE_M, shapely.box(u0, 0.1, u1, 4.7), G + 6.92, (150, 146, 140))
        sd.box(m, 0, L, G + 6.95, G + 7.3, pl((206, 200, 190)), 0.0, -0.22)
        for i in range(9):
            sd.box(m, i * L / 8 - 0.02, i * L / 8 + 0.02, G + 7.3, G + 7.95, (188, 188, 184), -0.09, -0.13, METAL)
        sd.box(m, 0, L, G + 7.91, G + 7.96, (188, 188, 184), -0.08, -0.14, METAL)
        # the first floor, set back
        sb = Side((u0, 4.6), (u1, 4.6))
        ops = [(rect(s, G + 8.15, 1.1, 1.75), "win") for s in cs]
        hi = [(rect(L * (k + 0.5) / 6, G + 11.75, L / 6 - 0.25, 0.75), "clere") for k in range(6)]
        sb.wall(m, d, A, [(G + 6.9, G + 11.5, RED), (G + 11.5, G + 12.8, (92, 66, 58))], ops + hi, reveal=0.16)
        for s in cs:
            sb.frame(m, s, G + 8.15, 1.1, 1.75, w, b=0.2, cornice=True)
        band(m, [(u0, 4.6), (u1, 4.6)], G + 10.55, G + 10.72, 0.06, w, closed=False)
        cornice(m, [(u0, 4.6), (u1, 4.6)], G + 11.0, G + 11.5, 0.4, w, closed=False)
        # towards the tracks
        bk = Side((u1, 14.35), (u0, 14.35))
        ops = [(arch(s, G + 0.05, aw, 4.6), "arch_door") for s in cs] + [(rect(s, G + 8.3, 1.1, 1.95), "win") for s in cs]
        bk.wall(m, d, A, self.zones(12.8), ops)
        for s in cs:
            bk.archivolt(m, s, G + 0.05, aw, 4.6, w, 0.3, key=False)
            bk.frame(m, s, G + 8.3, 1.1, 1.95, w, cornice=True)
        cornice(m, [(u1, 14.35), (u0, 14.35)], G + 6.6, G + 7.2, 0.3, w, closed=False)
        cornice(m, [(u1, 14.35), (u0, 14.35)], G + 12.2, G + 12.8, 0.5, w, closed=False)
        # the roof: two slopes between the blocks
        for a, b in (((4.1, 12.8), (9.4, 13.8)), ((14.9, 12.8), (9.4, 13.8))):
            W = m.F.W
            m.wtri(ck.ROOF, [W(u0, a[0], G + a[1]), W(u1, a[0], G + a[1]), W(u1, b[0], G + b[1])], sk.tint((96, 88, 82), sk.TEGOLE_MEAN), [(0, 0), (L / 4, 0), (L / 4, 1.4)])
            m.wtri(ck.ROOF, [W(u0, a[0], G + a[1]), W(u1, b[0], G + b[1]), W(u0, b[0], G + b[1])], sk.tint((96, 88, 82), sk.TEGOLE_MEAN), [(0, 0), (L / 4, 1.4), (0, 1.4)])
        m_flat(m, sk.PLASTER, shapely.box(u0, 4.1, u1, 4.6), G + 12.78, w, up=False)

    def low_wing(self, m, d, A, w):
        """The one-storey north wing: three arches to the square, a flat roof behind the parapet."""
        G = self.G
        P = [(66.0, -0.05), (79.2, -0.05), (79.2, 3.65), (85.35, 3.65), (85.35, 14.0), (66.0, 14.0)]
        for i, (a, b) in enumerate(zip(P, P[1:] + P[:1])):
            if i == 5:
                continue
            sd = Side(a, b)
            cs = {0: (2.3, 6.6, 10.9), 2: (3.05,), 3: (2.8, 7.2), 4: (3.0, 7.4, 11.8, 16.2)}.get(i, ())
            ops = [(arch(s, G + 0.4 if i != 4 else G + 0.05, 2.2, 4.75 if i != 4 else 4.6), "arch" if i != 4 else "arch_door") for s in cs]
            sd.wall(m, d, A, self.zones(7.3), ops)
            for s in cs:
                sd.archivolt(m, s, G + 0.4, 2.2, 4.75 if i != 4 else 4.25, w, 0.4)
            self.impost(m, sd, w, [(s - 1.5, s + 1.5) for s in cs])
        moulding(m, P, [(0.1, G - 0.8), (0.1, G + 0.36), (0, G + 0.4)], pl((206, 200, 188)), skip=(5,))
        cornice(m, P, G + 6.6, G + 7.3, 0.4, w, skip=(5,))
        m_flat(m, ck.FLAT_MAT, shapely.Polygon(P), G + 7.2, sk.tint((150, 146, 140), ck.FLAT_MEAN), 4.0)
        m.box(METAL, 79.6, 84.6, 8.6, 12.6, G + 7.2, G + 8.5, (150, 152, 154), skip=("-z",))

    # ---------------------------------------------------------- the canopy of 2016
    def big_canopy(self, m, d, A):
        G = self.G
        P = [(-31.6, -11.35), (2.75, -11.35), (2.75, 23.1), (-31.6, 23.1)]
        cu, cv = -14.4, 5.9
        zs, ze, zt = G + 6.25, G + 7.05, G + 7.75
        soff, top, edge = (222, 206, 194), (168, 128, 122), (190, 176, 168)
        m_flat(m, METAL, shapely.Polygon(P), zs, soff, up=False)
        # the edge leans in below, the shallow hipped roof above it
        I = [(cu + (p[0] - cu) * 0.955, cv + (p[1] - cv) * 0.955) for p in P]
        m_flat(m, METAL, shapely.Polygon(I), zs - 0.02, soff, up=False)
        m.ring(METAL, P, zs, ze, edge)
        W = m.F.W
        R = [(cu - 3, cv - 3), (cu + 3, cv - 3), (cu + 3, cv + 3), (cu - 3, cv + 3)]
        for i in range(4):
            j = (i + 1) % 4
            q = [W(*P[i], ze), W(*P[j], ze), W(*R[j], zt), W(*R[i], zt)]
            n = np.cross(q[1] - q[0], q[2] - q[0])
            m.quad(METAL, q, n if n[2] > 0 else -n, [(0, 0), (1, 0), (1, 1), (0, 1)], top)
            for f in np.linspace(0, 1, 9)[1:-1]:                      # the standing seams
                a, b = [np.array([*(np.array(X[i]) * (1 - f) + np.array(X[j]) * f), z]) for X, z in ((P, ze), (R, zt))]
                e = np.array([P[j][0] - P[i][0], P[j][1] - P[i][1]]) / 34.4 * 0.04
                m.face(METAL, (a[0] - e[0], a[1] - e[1], a[2] + 0.04), (a[0] + e[0], a[1] + e[1], a[2] + 0.04), (b[0] + e[0], b[1] + e[1], b[2] + 0.04),
                       (b[0] - e[0], b[1] - e[1], b[2] + 0.04), (0, 0, 1), (146, 108, 104))
        m_flat(m, METAL, shapely.Polygon(R), zt, (120, 116, 114))
        for u in np.arange(-28.5, 1.5, 4.3):                          # the joints and the downlights of the soffit
            m.box(METAL, u - 0.012, u + 0.012, -10.6, 22.3, zs - 0.03, zs, (190, 174, 162), skip=("+z",))
            for v in np.arange(-9.0, 22.0, 4.3):
                d.poly_flat(METAL, [(u + 2.1 + 0.15 * np.cos(t), v + 0.15 * np.sin(t)) for t in np.linspace(0, 2 * np.pi, 9)[:-1]], zs - 0.035, False, (252, 248, 236))
        for u, v in ((-26.0, -4.5), (-26.0, 12.6), (-5.0, -4.5), (-5.0, 12.6)):
            m.tube(STONE_M, [W(u, v, G - 0.9), W(u, v, zs)], 0.42, (214, 198, 186), 18)
        # the floor under it, down to the square, and the well of the underpass with its glass railing
        zp = self.zp
        g = self.ground
        P2 = shapely.box(-31.6, -0.8, 3.0, 14.7)
        m_flat(m, STONE_M, P2.difference(self.wells), zp, (168, 166, 162))
        sk.deck(m, P2, zp)
        lo = g + 0.05
        sk.ramp(m, STONE_M, ((-31.6, -8.0), (3.0, -8.0)), ((-31.6, -0.8), (3.0, -0.8)), self.foot(lo), zp, (168, 166, 162), 1.0)
        machine(m, d, A, -2.2, 9.0, zp, "-u")
        machine(m, d, A, -2.2, 10.2, zp, "-u")
        two_faced(m, d, A, "departures", -7.0, 9.0, zp + 2.6, 2.6, 1.46)
        hangers(m, -7.0, 9.0, 2.6, zp + 4.06, zs)
        for u in (-29.0, -24.0):
            two_faced(m, d, A, "timetable", u, 3.5, zp + 0.5, 1.1, 1.56, axis="v")
        for u in (-28.5, -25.0, -21.5):
            bench(m, u, 4.6, zp)

    def bus_shelter(self, m, d, A):
        """The green glass roof of the bus stop at the edge of the square (OSM 1074910261)."""
        u0, u1, v, W = 43.0, 65.0, -17.2, m.F.W
        zs = [self.g(*W(u, v, 0)[:2]) for u in np.linspace(u0, u1, 6)]
        z = max(zs) + 0.12
        m.prism(STONE_M, box_outline(u0 - 1, u1 + 1, v - 1.6, v + 1.8), min(zs) - 0.6, z, (150, 148, 144))
        for u in np.linspace(u0 + 1.2, u1 - 1.2, 5):
            m.box(METAL, u - 0.07, u + 0.07, v - 0.9, v - 0.76, z, z + 2.75, (178, 182, 184), skip=("-z",))
            m.face(METAL, (u - 0.04, v - 1.2, z + 2.62), (u + 0.04, v - 1.2, z + 2.62), (u + 0.04, v + 1.6, z + 2.98), (u - 0.04, v + 1.6, z + 2.98), (0, 0, -1), (178, 182, 184))
        for q in (1, -1):
            m.face(METAL, (u0, v - 1.4, z + 2.68), (u1, v - 1.4, z + 2.68), (u1, v + 1.9, z + 3.1), (u0, v + 1.9, z + 3.1), (0, -0.1 * q, q), (108, 190, 178))
        rail(m, d, [(u0 + 0.5, v - 1.3), (u1 - 0.5, v - 1.3)], z, h=2.2, glass="railglass", A=A, post=2.4)
        for u in (u0 + 5, u0 + 12, u0 + 18):
            bench(m, u, v - 0.4, z)
        two_faced(m, d, A, "timetable", u1 - 0.4, v + 0.4, z + 0.6, 0.9, 1.3)

    # ---------------------------------------------------------- kiosk and ticket building
    def kiosk(self, m, d, A):
        G = self.G
        red, grey = (138, 36, 40), (196, 194, 188)
        for u0, u1, v0, v1, h, n in ((-65.0, -48.8, -4.5, 12.2, 5.65, 5), (-48.8, -31.8, -2.8, 12.2, 3.95, 6)):
            P = box_outline(u0, u1, v0, v1)
            for i, (a, b) in enumerate(zip(P, P[1:] + P[:1])):
                if h < 5 and i == 3:
                    continue
                sd = Side(a, b)
                k = max(2, int(sd.L / 3.0))
                p = sd.L / k
                shop = i == 0 or (i == 2 and h < 5)
                ops = [(rect((j + 0.5) * p, G + 0.12, p - 0.35, 2.75), "shop%d" % ((j + i) % 3)) for j in range(k)] if shop else \
                    [(rect((j + 0.5) * p, G + 1.0, p - 1.3, 1.6), "win_wide") for j in range(k)]
                sd.wall(m, d, A, [(G - 1.0, G + h - 0.4, red)], ops, reveal=0.2)
            Q = box_outline(u0 - (1.6 if h > 5 else 0), u1 + (0 if h > 5 else 0), v0 - 1.8, v1 + 0.4)
            m.ring(METAL, Q, G + h - 0.4, G + h, grey)
            m_flat(m, METAL, shapely.Polygon(Q), G + h - 0.4, (214, 212, 204), up=False)
            m_flat(m, ck.FLAT_MAT, shapely.Polygon(Q), G + h, sk.tint((132, 130, 124), ck.FLAT_MEAN), 4.0)
            d.box(ATLAS, 0, 0.001, 0, 0.001, G, G + 0.001, WHITE)
        for u, v, w, h in ((-60.5, 5.0, 1.6, 0.9), (-55.0, 8.0, 2.2, 0.8), (-53.0, 1.0, 1.0, 0.6)):
            m.box(METAL, u - w / 2, u + w / 2, v - 0.8, v + 0.8, G + 5.65, G + 5.65 + h, (176, 178, 180), skip=("-z",))
        d.picture(ATLAS, -57.0, -6.3, G + 5.3, 2.3, 0.34, "-v", A, "operator", off=0.02)

    # ---------------------------------------------------------- tracks
    zp = 335.42                                                   # rails at 335.07
    ground = 334.85

    def tracks(self, m, d, A):
        zp, zb = self.zp, 334.3
        far = lambda lo, hi: shapely.box(-200, lo, 300, hi)
        p1 = shapely.Polygon(self.osm("w619424793")).intersection(shapely.box(-144, 0, 147, 30))
        platform(m, np.array(p1.exterior.coords)[:-1], zp, zb, edge=far(18.0, 25), wells=self.wells)
        platform(m, self.osm("r8590259"), zp, zb, wells=self.wells)
        # platform 4: its outline leaves out two pieces (the stairs) where the canopy's columns and benches stand
        q = shapely.unary_union([shapely.Polygon(self.osm("w368958158")).buffer(0), shapely.box(-29.0, 47.0, -19.0, 51.1), shapely.box(-1.0, 47.0, 25.0, 51.1)])
        platform(m, np.array(q.exterior.coords)[:-1], zp, zb, edge=far(40, 47.5), wells=self.wells)
        zt = 340.1
        cu = lambda a, b, n: np.linspace(a, b, n)
        # platforms 2/3 and 4: flat canopies on one line of columns
        us = cu(-79, 115, 21)
        # where a well lies on the line of the columns, one stands on each side of it
        beside = lambda us, v: [(u, w) for u in us for w in ((v - 1.6, v + 1.6) if self.wells.intersects(shapely.box(u - 0.4, v - 0.4, u + 0.4, v + 0.4)) else (v,))]
        open_u = lambda v: tuple(tuple(np.array(g.bounds)[[0, 2]]) for g in sk._polys(self.wells.intersection(shapely.box(-90, v - 1, 130, v + 1))))
        canopy(m, d, self.osm("w177231023"), zt, 0.32, beside(us, 32.8), zp, arm=4.4, lamps=(30.6, 35.0), purlin=(29.2, 36.4))
        self.track_furniture(m, d, A, us, 32.8, zp, zt - 0.32, (2, 3), w=2.6, keep=((-14.3, -4.2), *open_u(32.8)))
        us4 = cu(-79, 67.5, 16)
        canopy(m, d, self.osm("w306262153"), 339.75, 0.32, beside(us4, 49.2), zp, arm=3.8, lamps=(47.2,), purlin=(46.4,))
        self.track_furniture(m, d, A, us4, 47.6, zp, 339.43, (4, 4), w=0.6)
        # platform 1: along the buildings
        for k, a, b, n in (("w1393640509", -79, -34, 6), ("w1393640511", 6, 118, 13)):
            u1 = cu(a, b, n)
            canopy(m, d, self.osm(k), 340.0, 0.32, [(u, 17.6) for u in u1], zp, arm=2.7, lamps=(16.2,), purlin=(18.9,))
            self.track_furniture(m, d, A, u1, 17.6, zp, 339.68, (1, 1), w=0.5)
        # the glass waiting room of platforms 2/3
        P = box_outline(-14.0, -4.5, 31.0, 34.6)
        for a, b in zip(P, P[1:] + P[:1]):
            sd = Side(a, b)
            k = max(2, int(sd.L / 1.6))
            for j in range(k):
                g = shapely.box(j * sd.L / k + 0.05, zp + 0.1, (j + 1) * sd.L / k - 0.05, zp + 2.6)
                sd.panel(m, METAL, shapely.box(j * sd.L / k, zp, (j + 1) * sd.L / k, zp + 2.75).difference(g), (72, 76, 80), 0.03)
                sd.fill(m, A, "shop%d" % (j % 3), g, 0.0)
        m.box(METAL, -14.3, -4.2, 30.7, 34.9, zp + 2.75, zp + 2.95, (72, 76, 80))


def lugano_textures():
    rng = np.random.default_rng(1874)
    A = ck.dr.Atlas(2048)
    gl = sk.glazing
    A.put("arch_big", gl(256, 420, rng, cols=3, rows=(0.3, 0.42, 0.66, 0.84)))
    A.put("arch_hall", gl(200, 500, rng, cols=2, rows=(0.2, 0.42, 0.62, 0.82), light=0.8))
    A.put("arch", gl(200, 400, rng, cols=2, rows=(0.26, 0.5, 0.75)))
    A.put("arch_door", gl(220, 480, rng, cols=2, rows=(0.24, 0.3), base=(34, 38, 42), light=0.5))
    A.put("win", gl(150, 300, rng, cols=2, rows=(0.3, 0.65), base=(48, 52, 58)))
    A.put("win_small", gl(120, 140, rng, cols=2, rows=(0.5,), base=(40, 44, 50)))
    A.put("win_wide", gl(300, 180, rng, cols=3, rows=(), base=(52, 58, 64)))
    A.put("clere", gl(220, 80, rng, cols=4, rows=(), base=(44, 46, 48)))
    A.put("louvre", sk.louvre(150, 300))
    A.put("door", gl(170, 380, rng, frame=(84, 100, 104), cols=2, rows=(0.22, 0.6), base=(60, 72, 76), bar=12))
    for k in range(3):
        A.put(f"shop{k}", ck.curtain_cell(300, 290, rng, frame=(56, 58, 62), mull=2, trans=0.2, inside=ck.shop_inside if k != 1 else ck.office_inside))
    sk.rail_pictures(A, rng, "Lugano", (1, 2, 3, 4), "BBFD")
    return sk.files_of(A, rng), A


# ================================================================== Bellinzona
CREAM = (244, 224, 184)
GRANITE = (170, 164, 152)


class Bellinzona(Station):
    """The yellow station of the 1880s: the tower block between two risalits with its loggia of three arches, the two
    lower wings with rusticated arcades, the long plain hall of 2016, the iron canopy with round holes on platform 1."""
    NAME = "bellinzona"
    CENTRE = (11950.0, 22865.0)
    F = Frame((11979.88, 22913.17), (11918.98, 22833.87))
    ZLO, ZHI = 239.0, 262.0
    G = 240.35
    CUTS = ((-1.5, -4.6, 151.6, 23.0), "w453264892", "w1195556210", "w1195556211", "w1195556212")

    def build(self, A, g):
        m, d, self.g = self.m, self.d, g
        self.st, self.cr = pl(GRANITE), pl((250, 236, 208))
        self.tower(m, d, A)
        self.wing(m, d, A, 0.0, 20.15, 0.0, 14.6, (0, 2, 3), 6)
        self.wing(m, d, A, 49.2, 68.35, -0.35, 14.6, (0, 2), 6)
        self.hall(m, d, A)
        self.tracks(m, d, A)
        self.square(m)

    def bands(self, m, P, skip=()):
        """Plinth, string course, the mezzanine's sill and head, of the wings and the tower alike."""
        G, st = self.G, self.st
        moulding(m, P, [(0.12, G - 1.6), (0.12, G + 0.75), (0.05, G + 0.85), (0, G + 0.85)], st, skip=skip)
        moulding(m, P, [(0, G + 5.45), (0.12, G + 5.45), (0.2, G + 5.62), (0.2, G + 5.75), (0, G + 5.8)], st, skip=skip)
        band(m, P, G + 7.5, G + 7.68, 0.07, self.cr, skip=skip)

    def bay(self, m, d, sd, s, ops):
        """A mezzanine bay: two windows with a granite post between them."""
        G = self.G
        ops.append((rect(s, G + 6.05, 1.65, 1.4), "pair"))

    def bay_stone(self, m, sd, s, w=1.65):
        G = self.G
        sd.box(m, s - 0.14, s + 0.14, G + 6.05, G + 7.45, self.st, 0.05, -0.2)
        for q in (-1, 1):
            sd.box(m, s + q * (w / 2 + 0.11) - 0.11, s + q * (w / 2 + 0.11) + 0.11, G + 6.05, G + 7.45, self.st, 0.06)

    def ground_arches(self, m, sd, cs, w, h, z0=0.75, col=None, key=True):
        for s in cs:
            sd.archivolt(m, s, self.G + z0, w, h, self.cr, 0.34, 0.09, key=False)
            zc = self.G + z0 + h
            if key:
                sd.plate(m, shapely.Polygon([(s - 0.15, zc - 0.04), (s + 0.15, zc - 0.04), (s + 0.25, zc + 0.5), (s - 0.25, zc + 0.5)]), self.cr, 0, 0.24)
                sd.box(m, s - 0.33, s + 0.33, zc + 0.5, zc + 0.64, self.st, 0.32)

    def zones(self, z1):
        return [(self.G - 1.6, self.G + z1, CREAM)]

    def wing(self, m, d, A, u0, u1, v0, v1, edges, n):
        G, top = self.G, 9.0
        P = box_outline(u0, u1, v0, v1)
        for i in edges:
            sd = Side(P[i], P[(i + 1) % 4])
            k = n if i != 3 else 4
            p = sd.L / k
            cs = [p * (j + 0.5) for j in range(k)]
            w, h = 1.5, 3.7
            ops = [(arch(s, G + 0.75, w, h), "arch") for s in cs]
            holes = shapely.unary_union([g.buffer(0.34) for g, _ in ops])
            for s in cs:
                self.bay(m, d, sd, s, ops)
            sd.wall(m, d, A, self.zones(top), ops)
            sd.joints(m, G + 0.8, G + 5.4, 0.5, pl((168, 138, 92)), holes)
            self.ground_arches(m, sd, cs, w, h)
            for s in cs:
                self.bay_stone(m, sd, s)
            for j in range(k - 1):                                    # the framed panels between the bays
                a = cs[j] + 1.35
                b = cs[j + 1] - 1.35
                if b - a > 0.35:
                    f = shapely.box(a, G + 6.15, b, G + 7.35)
                    sd.plate(m, f.difference(f.buffer(-0.09, join_style="mitre")), self.cr, 0, 0.05)
        skip = tuple(i for i in range(4) if i not in edges)
        self.bands(m, P, skip)
        cornice(m, P, G + 8.2, G + top, 0.5, self.st, skip=skip)
        hip(m, u0, u1, v0, v1, G + top, G + top + 0.65, (104, 92, 86), 0.5, trim=GRANITE)

    def tower(self, m, d, A):
        G, st, cr, top = self.G, self.st, self.cr, 15.9
        # front with the two risalits; the parts of the sides over the wings
        P = [(20.15, -3.15), (28.0, -3.15), (28.0, -2.05), (41.0, -2.05), (41.0, -3.45), (49.2, -3.45), (49.2, 14.75), (20.15, 14.75)]
        for i in range(8):
            sd = Side(P[i], P[(i + 1) % 8])
            L, ops, holes = sd.L, [], None
            if i in (0, 4):                                          # a risalit
                c = L / 2
                ops = [(arch(c, G + 0.2, 1.75, 4.2), "arch_door")]
                holes = ops[0][0].buffer(0.36)
                ops += [(rect(c + q, G + 6.05, 0.62, 1.4), "win") for q in (-0.95, 0, 0.95)]
                ops += [(rect(c, G + 10.2, 1.45, 2.45), "pair")]
            elif i == 2:                                             # the loggia
                cs = [2.35, 6.5, 10.65]
                ops = [(arch(s, G + 0.6, 2.9, 6.2), None) for s in cs]
                ops += [(rect(s, G + 10.2, 1.45, 2.45), "pair") for s in cs]
            elif i in (5, 7):
                cs = [6.6, 10.7, 14.8] if i == 5 else [3.4, 7.5, 11.6]
                ops = [(rect(s, G + 10.2, 1.25, 2.45), "win") for s in cs]
            elif i == 6:
                p = L / 8
                cs = [p * (j + 0.5) for j in range(8)]
                ops = [(arch(s, G + 0.75, 1.7, 3.9), "arch_door") for s in cs]
                holes = shapely.unary_union([g.buffer(0.34) for g, _ in ops])
                for s in cs:
                    self.bay(m, d, sd, s, ops)
                ops += [(rect(s, G + 10.2, 1.2, 2.45), "win") for s in cs]
            sd.wall(m, d, A, self.zones(top), ops)
            if i in (0, 4, 6):
                sd.joints(m, G + 0.8, G + 5.4, 0.5, pl((168, 138, 92)), holes)
            elif i in (5, 7):
                a, b = (0, 3.1) if i == 5 else (L - 3.15, L)
                sd.joints(m, G + 0.8, G + 5.4, 0.5, pl((168, 138, 92)), None, a, b)
            if i in (0, 4):
                self.ground_arches(m, sd, [L / 2], 1.75, 4.2, 0.2)
                for q in (-1.42, -0.475, 0.475, 1.42):
                    sd.box(m, L / 2 + q - 0.13, L / 2 + q + 0.13, G + 6.05, G + 7.45, st, 0.07, -0.18)
                self.big_window(m, sd, L / 2, 1.45)
                for a, b in ((0.35, L / 2 - 1.9), (L / 2 + 1.9, L - 0.35)):
                    f = shapely.box(a, G + 6.15, b, G + 7.35)
                    sd.plate(m, f.difference(f.buffer(-0.09, join_style="mitre")), cr, 0, 0.05)
            elif i == 2:
                self.loggia(m, d, A, sd, cs)
                for s in cs:
                    self.big_window(m, sd, s, 1.45)
            elif i in (5, 7):
                for s in cs:
                    sd.frame(m, s, G + 10.2, 1.25, 2.45, cr, b=0.22, cornice=True)
                q = 1.55 if i == 5 else L - 1.55                      # the skeleton clock beside the front
                x = sd.uv(q, 0.1)
                self.skeleton(d, A, sd, q, G + 11.8)
            elif i == 6:
                self.ground_arches(m, sd, cs, 1.7, 3.9)
                for s in cs:
                    self.bay_stone(m, sd, s)
                    sd.frame(m, s, G + 10.2, 1.2, 2.45, cr, b=0.2, cornice=True)
        self.bands(m, P, skip=(2,))
        sd = Side(P[2], P[3])
        cornice(m, P, G + 8.35, G + 9.05, 0.42, st)
        band(m, P, G + 9.6, G + 9.8, 0.1, cr)
        band(m, P, G + 9.98, G + 10.08, 0.14, st)
        band(m, P, G + top - 1.75, G + top - 1.58, 0.07, cr)
        modillions(m, P, G + top - 1.05, G + top - 0.6, 0.0, 0.6, cr, 0.6, 0.22, skip=(1, 3))
        moulding(m, P, [(0, G + top - 0.6), (0.78, G + top - 0.6), (0.78, G + top - 0.35), (0.95, G + top - 0.05), (0.95, G + top), (0, G + top + 0.03)], st)
        hip(m, 20.15, 49.2, -2.4, 14.75, G + top, G + 19.2, (112, 88, 78), 0.95, trim=GRANITE)
        for u0, u1 in ((20.15, 28.0), (41.0, 49.2)):                  # the roofs of the risalits run into the main one
            W, uc = m.F.W, (u0 + u1) / 2
            a, b, c = W(u0 - 0.95, -4.25, G + top), W(u1 + 0.95, -4.25, G + top), W(uc, 1.2, G + top + 1.45)
            e, f = W(u0 - 0.95, -0.5, G + top + 0.06), W(u1 + 0.95, -0.5, G + top + 0.06)
            t = sk.tint((112, 88, 78), sk.TEGOLE_MEAN)
            for tri in ((a, b, c), (a, c, e), (b, f, c)):
                m.wtri(ck.ROOF, tri, t, [(0, 0), (1.5, 0), (0.75, 1.2)])
        for u, v in ((30.0, 9.0), (43.0, 5.0)):
            z = m.roof_z(19.2, 50.15, -3.35, 15.7, G + top, G + 19.2, u, v)
            m.box(ck.PLASTER, u - 0.6, u + 0.6, v - 0.45, v + 0.45, z - 0.4, z + 1.7, pl((150, 92, 74)), skip=("-z",))
            m.box(STONE_M, u - 0.75, u + 0.75, v - 0.6, v + 0.6, z + 1.7, z + 1.85, (120, 112, 106))

    def big_window(self, m, sd, s, w):
        """A first-floor window with its granite post, the framed breast and the segmental hood on brackets."""
        G = self.G
        sd.box(m, s - 0.13, s + 0.13, G + 10.2, G + 12.65, self.st, 0.05, -0.2)
        sd.frame(m, s, G + 10.2, w, 2.45, self.cr, b=0.26, o=0.1, pediment="seg")
        for q in (-1, 1):
            x = s + q * (w / 2 + 0.2)
            sd.box(m, x - 0.1, x + 0.1, G + 12.5, G + 13.05, self.cr, 0.26)

    def skeleton(self, d, A, sd, s, z, r=0.75):
        sd.fill(d, A, "skeleton", shapely.box(s - r, z - r, s + r, z + r), 0.08, CUT)

    def loggia(self, m, d, A, sd, cs):
        G, st, cr = self.G, self.st, self.cr
        w, h, back = 2.9, 6.2, 3.4
        for s in cs:
            sd.archivolt(m, s, G + 0.6, w, h, cr, 0.4, 0.1, key=False)
            zc = G + 0.6 + h
            sd.plate(m, shapely.Polygon([(s - 0.17, zc - 0.05), (s + 0.17, zc - 0.05), (s + 0.3, zc + 0.75), (s - 0.3, zc + 0.75)]), cr, 0, 0.3)
            sd.box(m, s - 0.4, s + 0.4, zc + 0.75, zc + 0.95, st, 0.4)
        zi = G + 0.6 + h - w / 2
        edges = [0.0] + [x for s in cs for x in (s - w / 2, s + w / 2)] + [sd.L]
        for a, b in zip(edges[0::2], edges[1::2]):                    # the granite piers with their capitals
            sd.box(m, a - (0.04 if a else 0), b + (0.04 if b < sd.L else 0), G - 1.6, zi - 0.5, st, 0.1, -0.35)
            sd.box(m, a - (0.12 if a else 0), b + (0.12 if b < sd.L else 0), zi - 0.5, zi - 0.32, st, 0.17, -0.4)
            sd.box(m, a - (0.22 if a else 0), b + (0.22 if b < sd.L else 0), zi - 0.32, zi, st, 0.27, -0.45)
        z1 = G + 7.6
        q0, q1 = sd.uv(0.3, -0.25), sd.uv(sd.L - 0.3, -back)
        b0 = shapely.box(min(q0[0], q1[0]), min(q0[1], q1[1]), max(q0[0], q1[0]), max(q0[1], q1[1]))
        m_flat(m, STONE_M, b0, G + 0.6, (164, 160, 152))
        m_flat(m, ck.PLASTER, b0, z1, pl((236, 226, 200)), up=False)
        bk = Side(sd.uv(0.3, -back), sd.uv(sd.L - 0.3, -back))
        bk.wall(m, d, A, [(G, z1, (236, 214, 172))], [(arch(s - 0.3, G + 0.62, 2.3, 5.2), "arch_door") for s in cs])
        for s, t in ((0.3, 1), (sd.L - 0.3, -1)):
            a, b = sd.uv(s, -0.25), sd.uv(s, -back)
            (Side(a, b) if t > 0 else Side(b, a)).panel(m, ck.PLASTER, shapely.box(0, G, back - 0.25, z1), pl((236, 214, 172)))
        for k in range(4):                                            # the steps
            a, b = sd.uv(0.1, 1.5 - 0.36 * k), sd.uv(sd.L - 0.1, 0)
            m.box(STONE_M, min(a[0], b[0]), max(a[0], b[0]), min(a[1], b[1]), max(a[1], b[1]), G - 0.8, G + 0.15 * (k + 1), (172, 168, 160), skip=("-z",))

    def hall(self, m, d, A):
        """The hall of 2016: a plain cream front pierced by tall openings, open from the square to platform 1."""
        G, st, top = self.G, pl((150, 146, 138)), 9.15
        P = [(68.35, -0.85), (150.95, -1.25), (150.8, 13.2), (68.35, 13.95)]
        zf, zc = 240.98, G + 5.0
        for i in (0, 1, 2):
            sd = Side(P[i], P[i + 1])
            L = sd.L
            if i == 1:
                sd.wall(m, d, A, self.zones(top), [(rect(s, G + 6.05, 2.5, 1.9), "pair") for s in (3.4, 10.6)], reveal=0.3)
                continue
            n = 15
            p = L / n
            ops = []
            for j in range(n):
                s = p * (j + 0.5)
                shop = j in (0, 1, 13, 14) if i == 0 else j in (0, 1, 13, 14)
                ops.append((rect(s, zf + 0.02, 2.7, 3.6), "shop%d" % (j % 3) if shop else None))
                ops.append((rect(s, G + 6.05, 2.5, 1.9), "pair"))
            sd.wall(m, d, A, self.zones(top), ops, reveal=0.45)
            for j in range(n):
                s = p * (j + 0.5)
                sd.box(m, s - 0.17, s + 0.17, G + 6.05, G + 7.95, st, 0.0, -0.28)
            for a, b in [(p * (j + 0.5) + 1.4, p * (j + 1.5) - 1.4) for j in range(-1, n)]:
                sd.box(m, max(a, 0), min(b, L), G - 1.6, zf + 0.35, st, 0.06)
            sd.box(m, 0, L, G - 1.6, zf + 0.02, (160, 156, 148), 0.05)
            # the inner face of the wall, seen through the openings
            if True:
                a, b = sd.uv(p * 2, -0.45), sd.uv(p * 13, -0.45)
                inn = Side(b, a)
                g = shapely.box(0, zf, inn.L, zc).difference(shapely.unary_union([rect(p * (k + 0.5), zf - 0.5, 2.7, 4.12) for k in range(11)]))
                inn.panel(m, ck.PLASTER, g, pl((238, 216, 174)))
            for q in (-1, 1):
                pass
        moulding(m, P, [(0, G + 5.72), (0.1, G + 5.72), (0.1, G + 6.0), (0, G + 6.0)], st, skip=(3,))
        moulding(m, P, [(0, G + top - 0.55), (0.12, G + top - 0.55), (0.12, G + top - 0.36), (0.26, G + top - 0.36), (0.26, G + top - 0.16), (0.42, G + top - 0.16), (0.42, G + top), (0, G + top + 0.02)], st, skip=(3,))
        # inside: floor, ceiling with its lights, the two end walls, the wells of the escalators
        p = 82.6 / 15
        I = box_outline(68.35 + 2 * p, 68.35 + 13 * p, -0.6, 13.1)
        floor = shapely.Polygon([(68.4, -0.7), (150.9, -1.1), (150.8, 13.1), (68.4, 13.8)])
        m_flat(m, STONE_M, floor, zf, (206, 202, 194))
        sk.deck(m, floor, zf)
        m_flat(m, ck.PLASTER, shapely.Polygon(I), zc, pl((244, 232, 200)), up=False)
        for a, b in (((I[0][0], 13.1), (I[0][0], -0.6)), ((I[1][0], -0.6), (I[1][0], 13.1))):
            sd = Side(b, a)
            sd.wall(m, d, A, [(zf, zc, (238, 216, 174))], [(rect(4.0, zf + 0.02, 2.6, 2.8), "shop0"), (rect(9.6, zf + 0.02, 2.6, 2.8), "shop2")], reveal=0.1)
        for u in np.arange(I[0][0] + 2, I[1][0] - 1, 3.6):
            for v in (2.0, 5.5, 9.0, 12.0):
                d.box(METAL, u - 0.5, u + 0.5, v - 0.06, v + 0.06, zc - 0.04, zc - 0.01, (252, 252, 244), skip=("+z",))
        stair_well(m, d, A, 92.0, 101.0, 4.2, 8.6, zf, "+u")
        stair_well(m, d, A, 118.0, 127.0, 4.2, 8.6, zf, "-u")
        two_faced(m, d, A, "departures", 108.0, 6.5, zf + 2.6, 2.6, 1.46)
        hangers(m, 108.0, 6.5, 2.6, zf + 4.06, zc)
        for v in (3.4, 4.6):
            machine(m, d, A, 106.0, v, zf, "+u")
        # the roof
        W = m.F.W
        ze, zr = G + top, G + top + 0.45
        t = (112, 114, 118)
        for a, b in (((-0.9, ze), (6.5, zr)), ((13.7, ze), (6.5, zr))):
            m.wtri(METAL, [W(68.35, a[0], a[1]), W(150.9, a[0] - 0.35 * (a[0] < 0) - 0.4 * (a[0] > 0), a[1]), W(150.9, b[0], b[1])], t, [(0, 0)] * 3)
            m.wtri(METAL, [W(68.35, a[0], a[1]), W(150.9, b[0], b[1]), W(68.35, b[0], b[1])], t, [(0, 0)] * 3)
        # the big clock, the flags, the red sign on the front
        sd = Side(P[0], P[1])
        s = 9.5 * p + 0.0
        sd.fill(d, A, "clock", shapely.box(9 * p - 0.72, G + 4.28, 9 * p + 0.72, G + 5.72), 0.14, CUT)
        for k, c in ((3, "flag_ti"), (4, "flag_ch"), (5, "flag_be")):
            x = k * p
            a, b = sd.uv(x, 0.05), sd.uv(x, 1.9)
            m.tube(METAL, [W(a[0], a[1], G + 4.6), W(b[0], b[1], G + 6.0)], 0.03, (214, 214, 210), 5)
            for t0, t1 in ((sd.uv(x, 0.5), b), (b, sd.uv(x, 0.5))):
                f = Side(t0, t1)
                f.fill(d, A, c, shapely.box(0, G + 3.95, f.L, G + 5.75), 0.01)
        sd.box(m, 6.2 * p, 6.2 * p + 4.2, G + 4.72, G + 5.36, (196, 26, 32), 0.14, 0.02, METAL)
        sd.fill(d, A, "operator", shapely.box(6.2 * p, G + 4.72, 6.2 * p + 4.2, G + 5.36), 0.155)
        _ = s

    zp1, zp2, zp4 = 240.98, 241.42, 241.45

    def tracks(self, m, d, A):
        far = lambda lo, hi: shapely.box(-400, lo, 400, hi)
        steel = (58, 74, 84)
        p1 = shapely.Polygon(self.osm("w217518077")).buffer(0).intersection(shapely.box(-82, 0, 200, 30))
        p1 = max(sk._polys(p1), key=lambda x: x.area)
        platform(m, np.array(p1.exterior.coords)[:-1], self.zp1, 239.6, edge=far(17.5, 30))
        for k, z in (("r10286411", self.zp2), ("r10286412", self.zp4)):
            q = shapely.Polygon(self.osm(k)).buffer(0).intersection(shapely.box(-200, 0, 235, 60))
            platform(m, np.array(max(sk._polys(q), key=lambda x: x.area).exterior.coords)[:-1], z, 239.9)
        # platform 1: the iron canopy of the 1900s, a gull wing with its valley over the columns
        zp, u0, u1 = self.zp1, -40.2, 150.6
        top = [(13.9, 246.1), (17.0, 246.5), (20.0, 245.85), (22.7, 246.35)]
        for a, b in ((u0, 49.2), (49.2, u1)):
            profile = [(v + (1.0 if a < 0 and v < 14 else 0) - (0 if a < 0 else 0.55 * (v - 13.9) / 8.8 + (0 if v > 14 else 0)), z) for v, z in top]
            sk.profile_roof(m, a, b, profile, 0.14, (120, 84, 70), (92, 96, 98), (206, 204, 198))
        us = np.arange(-37.0, 150.0, 6.68)
        for i, u in enumerate(us):
            v = 20.0 if u < 49.2 else 19.6
            m.tube(METAL, [m.F.W(u, v, zp), m.F.W(u, v, 244.75)], 0.1, (128, 140, 146), 10)
            m.box(METAL, u - 0.14, u + 0.14, v - 0.14, v + 0.14, zp, zp + 0.25, steel, skip=("-z",))
            m.box(METAL, u - 0.09, u + 0.09, v - 0.09, v + 0.09, 244.75, 245.75, steel, skip=("-z", "+z"))
            wall_v = 14.85 if u < 49.2 else 13.9
            sk.girder(d, A, "g_arch", (u, wall_v), (u, v), 244.95, 246.2)
            sk.girder(d, A, "g_arm", (u, v), (u, v + 2.5), 244.95, 246.12)
            if i + 1 < len(us):
                sk.girder(d, A, "g_beam", (u, v), (us[i + 1], v), 245.12, 245.68)
                d.box(METAL, u + 2.4, u + 4.2, v - 1.2, v - 1.06, 244.95, 245.06, (252, 252, 244))
        self.track_furniture(m, d, A, us, 18.4, zp, 245.25, (1, 1), w=0.4)
        for u in np.arange(72.0, 146.0, 11.0):
            two_faced(m, d, A, "poster%d" % (int(u) % 2), u, 14.15, zp + 0.5, 1.2, 1.7, axis="v")
        machine(m, d, A, 88.0, 14.4, zp, "+v")
        # platforms 2/3 and 4/6: flat canopies on two lines of columns
        white, dark = (214, 206, 196), (70, 66, 66)
        for key, zt, vs, a, b, zp, tr in (("w1195556210", 245.35, (31.9, 34.7), 3.5, 149, self.zp2, (2, 3)), ("w1195556212", 245.65, (33.4, 36.6), -81, -15.5, self.zp2, (2, 3)),
                                          ("w1195556211", 245.55, (48.0,), 2.5, 101, self.zp4, (4, 6))):
            us = np.arange(a, b, 7.2)
            canopy(m, d, self.osm(key), zt, 0.3, [(u, v - 0.013 * (u - 75) * (tr[0] == 2)) for u in us for v in vs], zp, col=(150, 146, 140), top=white if "10" == key[-2:] else (128, 132, 136),
                   soffit=(214, 212, 204), arm=2.9, lamps=(sum(vs) / len(vs),), steel=dark)
            self.track_furniture(m, d, A, us, sum(vs) / len(vs), zp, zt - 0.3, tr, w=1.9 if len(vs) > 1 else 1.4, keep=((60, 67.5),))
        stair_well(m, d, A, 60.0, 67.5, 32.1, 34.4, self.zp2, "+u")

    def square(self, m):
        G = self.G
        for k in range(7):                                            # the granite balls along the pavement of the hall
            u, v = 74.0 + 3.6 * k, -7.5 - 5.5 * np.sin(k / 6 * np.pi / 2)
            sk.bollard(m, u, v, self.g(*m.F.W(u, v, 0)[:2]) + 0.05)
        for k in range(4):
            u, v = 52.0 + 4.4 * k, -4.2
            sk.umbrella(m, u, v, self.g(*m.F.W(u, v, 0)[:2]))
        _ = G


def flag(kind, w=150, h=170):
    im = Image.new("RGBA", (w, h), (206, 32, 40, 255))
    d = ImageDraw.Draw(im)
    if kind == "ti":
        d.rectangle([w // 2, 0, w, h], fill=(36, 60, 140))
    elif kind == "ch":
        c, a, b = (w // 2, h // 2), 46, 15
        d.rectangle([c[0] - a, c[1] - b, c[0] + a, c[1] + b], fill=(250, 250, 250))
        d.rectangle([c[0] - b, c[1] - a, c[0] + b, c[1] + a], fill=(250, 250, 250))
    else:                                                             # the white snake of the town
        x = [w / 2 + 26 * np.sin(t) for t in np.linspace(0, 4 * np.pi, 60)]
        d.line(list(zip(x, np.linspace(24, h - 24, 60))), fill=(250, 250, 250), width=13)
    return im


def skeleton_clock(n=256, col=(70, 66, 62)):
    """The clock on the wall of Bellinzona: a ring, twelve pins, two hands."""
    im = Image.new("RGBA", (n, n), col + (0,))
    d = ImageDraw.Draw(im)
    c = n / 2
    d.ellipse([22, 22, n - 22, n - 22], outline=col + (255,), width=12)
    for k in range(12):
        a = np.pi * k / 6
        d.line([(c + c * 0.72 * np.sin(a), c - c * 0.72 * np.cos(a)), (c + c * 0.98 * np.sin(a), c - c * 0.98 * np.cos(a))], fill=col + (255,), width=16)
    for a, r in ((2 * np.pi * 9.25 / 12, 0.45), (2 * np.pi * 15 / 60, 0.64)):
        d.line([(c, c), (c + c * r * np.sin(a), c - c * r * np.cos(a))], fill=col + (255,), width=13)
    return im


def poster(rng, k):
    """A made-up advertisement (no real company)."""
    a, b = ((40, 96, 170), (250, 214, 60)) if k == 0 else ((214, 74, 48), (250, 244, 232))
    im = Image.new("RGBA", (240, 340), a + (255,))
    d = ImageDraw.Draw(im)
    d.ellipse([40, 60, 200, 220], fill=b)
    ck.ctext(d, (0, 236, 240, 280), "Ticino" if k == 0 else "Gazosa", ck.font(sk.INTER_B, 40), WHITE)
    ck.ctext(d, (0, 284, 240, 316), "in treno" if k == 0 else "al limone", ck.font(sk.INTER_B, 24), WHITE)
    return im


def bellinzona_textures():
    rng = np.random.default_rng(1882)
    A = ck.dr.Atlas(2048)
    gl = sk.glazing
    fr = (120, 116, 108)
    A.put("arch", gl(180, 440, rng, frame=(84, 88, 92), cols=2, rows=(0.22, 0.6)))
    A.put("arch_door", gl(220, 480, rng, frame=(112, 120, 128), cols=2, rows=(0.24, 0.62), base=(52, 58, 66), bar=12))
    A.put("pair", gl(220, 300, rng, frame=fr, cols=4, rows=(0.34,), base=(56, 66, 78), sky=60))
    A.put("win", gl(150, 300, rng, frame=(214, 210, 200), cols=2, rows=(0.3,), base=(48, 54, 62), bar=9))
    for k in range(3):
        A.put(f"shop{k}", ck.curtain_cell(300, 290, rng, frame=(56, 58, 62), mull=2, trans=0.2, inside=ck.shop_inside if k != 1 else ck.office_inside))
    for k in ("ti", "ch", "be"):
        A.put(f"flag_{k}", flag(k))
    A.put("skeleton", skeleton_clock())
    A.put("g_arch", sk.girder_picture(640, 160, "arch", n=11))
    A.put("g_arm", sk.girder_picture(300, 140, "arm", n=5))
    A.put("g_beam", sk.girder_picture(720, 64, "beam", n=12))
    for k in (0, 1):
        A.put(f"poster{k}", poster(rng, k))
    sk.rail_pictures(A, rng, "Bellinzona", (1, 2, 3, 4, 6), "DBGBC")
    return sk.files_of(A, rng), A


# ================================================================== Locarno
PALE = (222, 217, 207)            # the walls since the repainting of about 2020 (pink before)
PALE_LOW = (206, 200, 189)


class Locarno(Station):
    """The terminus in Muralto: two risalits with their open top floor, the arcade between them, the low wings with
    balustrades, the pavilion and the tall canopy towards the street, platform 1 and the island of tracks 2 and 3."""
    NAME = "locarno"
    CENTRE = (-5593.0, 19977.0)
    F = Frame((-5609.86, 19968.86), (-5576.73, 19967.27))
    ZLO, ZHI = 201.0, 223.0
    G = 204.6
    CUTS = ((-35.0, -12.2, -15.0, 21.5), (-18.0, -4.2, 43.5, 21.0), (3.0, -16.0, 42.0, -1.0), "w1076526699", "w1076526700", "w1076526701", "w1076526702")

    def build(self, A, g):
        m, d, self.g = self.m, self.d, g
        self.w, self.st = pl((244, 241, 234)), pl((186, 180, 170))
        self.risalit(m, d, A, 0.0, 8.65)
        self.risalit(m, d, A, 24.45, 33.25)
        self.centre(m, d, A)
        self.wing(m, d, A, 33.25, 42.8, 1.9, 13.9, (0, 1, 2), 3)
        self.wing(m, d, A, -16.1, 0.0, 2.3, 13.6, (0, 2, 3), 5)
        self.veranda(m, d, A)
        self.pavilion(m, d, A)
        self.tracks(m, d, A)

    def zones(self, z1):
        G = self.G
        return [(G - 1.4, G + min(5.7, z1), PALE_LOW)] + ([(G + 5.7, G + z1, PALE)] if z1 > 5.7 else [])

    def base(self, m, P, skip=()):
        G = self.G
        moulding(m, P, [(0.1, G - 1.4), (0.1, G + 0.7), (0.03, G + 0.78), (0, G + 0.78)], self.st, skip=skip)
        band(m, P, G + 4.0, G + 4.17, 0.07, self.w, skip=skip)
        cornice(m, P, G + 5.3, G + 5.95, 0.42, self.w, skip=skip)
        band(m, P, G + 6.75, G + 6.92, 0.08, self.w, skip=skip)

    def hood(self, m, sd, s, w, h, z0, seg=False):
        """A first-floor window: broad flat surround, breast on brackets, hood on consoles."""
        sd.frame(m, s, z0, w, h, self.w, b=0.27, o=0.07, cornice=not seg, pediment="seg" if seg else None)
        for q in (-1, 1):
            x = s + q * (w / 2 + 0.16)
            sd.box(m, x - 0.11, x + 0.11, z0 + h + 0.02, z0 + h + 0.46, self.w, 0.24)
            sd.box(m, x - 0.1, x + 0.1, z0 - 0.62, z0 - 0.16, self.w, 0.12)

    def risalit(self, m, d, A, u0, u1):
        G, w, top = self.G, self.w, 15.2
        v0, v1 = -1.2, 15.2
        P = box_outline(u0, u1, v0, v1)
        inner = 1 if u0 < 5 else 3                                    # the side towards the centre
        for i in range(4):
            sd = Side(P[i], P[(i + 1) % 4])
            L, ops, hoods, tops = sd.L, [], [], []
            if i in (0, 2):
                c = L / 2
                ops.append((rect(c + (1.6 if u0 > 5 else -1.6) * (i == 0), G + 0.62, 1.2, 2.9), "door"))
                ops.append((rect(c, G + 7.3, 1.75, 2.35), "pair"))
                hoods, tops = [(c, 1.75, True)], [c]
            else:
                cs = [3.4, 8.2, 13.0]
                if i != inner:
                    tops = cs
                    for s in cs:
                        ops.append((rect(s, G + 7.3, 1.1, 2.3), "win" if s == cs[1] else "louvre"))
                        hoods.append((s, 1.1, False))
                else:
                    tops = []
            for s in tops:
                ops.append((rect(s, G + 11.35, 1.9, 1.95), "pair"))
            sd.wall(m, d, A, self.zones(top), ops, reveal=0.26)
            for s, ww, seg in hoods:
                self.hood(m, sd, s, ww, 2.35 if seg else 2.3, G + 7.3, seg)
                if seg:
                    sd.box(m, s - 0.13, s + 0.13, G + 7.3, G + 9.65, w, 0.03, -0.2)
            for s in tops:                                             # the open top floor: posts with small capitals
                for q in (-1.07, 0, 1.07):
                    sd.box(m, s + q - 0.13, s + q + 0.13, G + 11.35, G + 13.3, w, 0.07, -0.2)
                    sd.box(m, s + q - 0.18, s + q + 0.18, G + 13.08, G + 13.3, w, 0.12, -0.2)
            if i == 0:                                                 # the clock on the east risalit, a sconce on the other
                x = sd.uv(1.9 if u0 > 5 else L - 1.9, 0.1)
                if u0 > 5:
                    clock(m, d, A, x[0], x[1], G + 4.75, 0.55, axis="v")
        self.base(m, P)
        band(m, P, G + 11.05, G + 11.25, 0.08, w)
        band(m, P, G + 13.35, G + 13.6, 0.1, w)
        moulding(m, P, [(0, G + 13.9), (0.12, G + 13.9), (0.12, G + 14.05), (0.05, G + 14.1)], w)
        modillions(m, P, G + 14.12, G + 14.75, 0.0, 0.5, w, 0.66, 0.2)
        moulding(m, P, [(0, G + 14.75), (0.62, G + 14.75), (0.62, G + 14.9), (0.85, G + 15.05), (0.85, G + top), (0, G + top + 0.02)], w)
        hip(m, u0, u1, v0, v1, G + top, G + top + 1.15, (98, 84, 76), 1.05, trim=(226, 222, 212))
        u, v = u0 + 2.0, 11.0
        m.box(ck.PLASTER, u - 0.4, u + 0.4, v - 0.4, v + 0.4, G + top + 0.2, G + top + 1.9, pl((170, 150, 134)), skip=("-z",))
        m.box(STONE_M, u - 0.52, u + 0.52, v - 0.52, v + 0.52, G + top + 1.9, G + top + 2.0, (120, 110, 104))

    def centre(self, m, d, A):
        G, w, top = self.G, self.w, 11.0
        u0, u1 = 8.65, 24.45
        for a, b, front in (((u0, 0.8), (u1, 0.8), True), ((u1, 15.0), (u0, 15.0), False)):
            sd = Side(a, b)
            p = sd.L / 5
            cs = [p * (j + 0.5) for j in range(5)]
            aw, ah = 2.2, 4.55
            ops = [(arch(s, G + 0.62, aw, ah), "arch_door") for s in cs]
            ops += [(rect(s, G + 7.3, 1.05, 2.2), "louvre" if j % 2 == 0 else "win") for j, s in enumerate(cs)]
            sd.wall(m, d, A, self.zones(top), ops, reveal=0.5)
            for s in cs:
                sd.archivolt(m, s, G + 0.62, aw, ah, w, 0.3, 0.1, key=False)
                zc = G + 0.62 + ah
                sd.plate(m, shapely.Polygon([(s - 0.16, zc - 0.05), (s + 0.16, zc - 0.05), (s + 0.24, zc + 0.36), (s - 0.24, zc + 0.36)]), w, 0, 0.26)
                self.hood(m, sd, s, 1.05, 2.2, G + 7.3)
            for a0, b0 in zip([0] + [s + aw / 2 for s in cs], [s - aw / 2 for s in cs] + [sd.L]):       # the stone piers
                sd.rustic(m, a0, b0, G + 0.62, G + 3.85, w, 0.1, 0.46)
                sd.box(m, max(0, a0 - 0.05), min(sd.L, b0 + 0.05), G + 3.85, G + 4.1, w, 0.18)
            Q = [a, b]
            cornice(m, Q, G + 5.5, G + 5.98, 0.42, w, closed=False)
            band(m, Q, G + 6.75, G + 6.92, 0.08, w, closed=False)
            moulding(m, Q, [(0, G + 10.1), (0.08, G + 10.1), (0.08, G + 10.35), (0.5, G + 10.6), (0.62, G + 10.85), (0.62, G + top), (0, G + top + 0.02)], w, closed=False)
        # the attic behind the cornice and its flat roof
        m_flat(m, ck.FLAT_MAT, shapely.box(u0, 0.8, u1, 15.0), G + top, sk.tint((150, 146, 140), ck.FLAT_MEAN), 4.0)
        for a, b in (((u0, 3.2), (u1, 3.2)), ((u1, 13.4), (u0, 13.4))):
            sd = Side(a, b)
            sd.wall(m, d, A, [(G + top, G + 13.6, PALE)], [(rect(sd.L * (k + 0.5) / 5, G + 11.7, 1.4, 1.0), "pair") for k in range(5)], reveal=0.15)
            band(m, [a, b], G + 13.35, G + 13.65, 0.18, w, closed=False)
        m_flat(m, ck.FLAT_MAT, shapely.box(u0, 3.2, u1, 13.4), G + 13.62, sk.tint((150, 146, 140), ck.FLAT_MEAN), 4.0)
        # the flight of steps along the front
        for k in range(4):
            m.box(STONE_M, u0 + 0.1, u1 - 0.1, -0.9 + 0.36 * k, 0.8, G - 1.0, G + 0.155 * (k + 1), (176, 172, 164), skip=("-z",))
        m.box(METAL, 13.6, 19.5, 0.5, 0.62, G + 6.08, G + 6.62, (196, 26, 32))
        d.picture(ATLAS, 16.55, 0.5, G + 6.08, 5.9, 0.54, "-v", A, "operator", off=0.015)

    def wing(self, m, d, A, u0, u1, v0, v1, edges, n):
        """A low wing: tall windows between flat pilasters, a stone balustrade on the roof."""
        G, w, top = self.G, self.w, 5.95
        P = box_outline(u0, u1, v0, v1)
        skip = tuple(i for i in range(4) if i not in edges)
        for i in edges:
            sd = Side(P[i], P[(i + 1) % 4])
            k = n if i in (0, 2) else 3
            p = sd.L / k
            ops = [(rect(p * (j + 0.5), G + 0.62, 1.7, 3.95), "win_tall") for j in range(k)]
            sd.wall(m, d, A, self.zones(top), ops)
            for j in range(k):
                s = p * (j + 0.5)
                f = shapely.box(s - 1.0, G + 0.5, s + 1.0, G + 4.72).difference(rect(s, G + 0.4, 1.7, 4.17))
                sd.plate(m, f, w, 0, 0.06)
            r = max(2, int(round(sd.L / 3.2)))
            for j in range(r + 1):                                     # posts, rail and the pierced panels between them
                s = min(max(j * sd.L / r, 0.2), sd.L - 0.2)
                sd.box(m, s - 0.2, s + 0.2, G + 5.95, G + 6.95, self.st, 0.05, -0.32)
                if j < r:
                    a, b = s + 0.2, min((j + 1) * sd.L / r, sd.L - 0.2) - 0.2
                    for nn in (0, 1):
                        q = Side(sd.uv(a, -0.1), sd.uv(b, -0.1)) if nn == 0 else Side(sd.uv(b, -0.16), sd.uv(a, -0.16))
                        q.fill(d, A, "balus", shapely.box(0, G + 6.05, q.L, G + 6.76), 0.0, CUT)
            sd.box(m, 0, sd.L, G + 6.76, G + 6.92, self.st, 0.03, -0.3)
        moulding(m, P, [(0.1, G - 1.4), (0.1, G + 0.5), (0, G + 0.55)], self.st, skip=skip)
        cornice(m, P, G + 5.3, G + top, 0.45, w, skip=skip)
        m_flat(m, ck.FLAT_MAT, shapely.box(u0, v0, u1, v1), G + top, sk.tint((158, 152, 144), ck.FLAT_MEAN), 4.0)

    def veranda(self, m, d, A):
        """The glazed veranda of the restaurant in front of the west wing."""
        G = self.G
        P = box_outline(-15.6, -1.0, -3.2, 2.2)
        for i in (0, 1, 3):
            sd = Side(P[i], P[(i + 1) % 4])
            k = max(2, int(round(sd.L / 1.5)))
            for j in range(k):
                a, b = j * sd.L / k, (j + 1) * sd.L / k
                g = shapely.box(a + 0.05, G + 0.5, b - 0.05, G + 3.1)
                sd.panel(m, METAL, shapely.box(a, G - 0.8, b, G + 3.3).difference(g), (54, 58, 62), 0.03)
                sd.fill(m, A, "shop1", g, 0.0)
        m.box(METAL, -15.9, -0.8, -3.6, 2.3, G + 3.3, G + 3.5, (86, 90, 92))

    def pavilion(self, m, d, A):
        """The flat pavilion of kiosks and the tall steel canopy towards Viale Cattori."""
        G = 204.0
        steel = (72, 78, 84)
        P = [(-34.2, -11.45), (-26.45, -11.5), (-26.4, 0.6), (-19.95, 0.6), (-19.9, 12.3), (-34.1, 12.4)]
        for i in range(6):
            sd = Side(P[i], P[(i + 1) % 6])
            k = max(2, int(round(sd.L / 2.9)))
            p = sd.L / k
            ops = [(rect((j + 0.5) * p, G + 0.95, p - 0.3, 2.2), "shop%d" % ((i + j) % 3)) for j in range(k)]
            sd.wall(m, d, A, [(G - 1.5, G + 4.2, (176, 172, 164))], ops, reveal=0.15)
            sd.box(m, 0, sd.L, G + 3.3, G + 3.52, (80, 160, 72), 0.05, 0.0, METAL)
        band(m, P, G + 3.75, G + 4.25, 0.25, pl((150, 148, 144)))
        m_flat(m, ck.FLAT_MAT, shapely.Polygon(P), G + 4.22, sk.tint((150, 148, 142), ck.FLAT_MEAN), 4.0)
        sd = Side(P[5], P[0])
        sd.fill(d, A, "operator", shapely.box(9.0, G + 4.55, 13.5, G + 5.15), 0.3)
        sd.box(m, 9.0, 13.5, G + 4.55, G + 5.15, (196, 26, 32), 0.28, 0.2, METAL)
        roof = [(-41.35, -19.3), (-34.1, -19.3), (-34.1, 22.6), (-41.3, 22.6)]
        zt = 210.4
        m_flat(m, METAL, shapely.Polygon(roof), zt, (196, 190, 182))
        m.ring(METAL, roof, zt - 0.32, zt, (92, 96, 100))
        m_flat(m, sk.RIB, shapely.Polygon(roof), zt - 0.3, (176, 178, 178), up=False)
        W = m.F.W
        for v in np.arange(-17.5, 22.0, 4.35):
            for u in (-39.9, -35.4):
                b = self.g(*W(u, v, 0)[:2])
                m.tube(METAL, [W(u, v, b - 0.1), W(u, v, zt - 0.6)], 0.09, steel, 8)
            m.box(METAL, -41.0, -34.4, v - 0.07, v + 0.07, zt - 0.62, zt - 0.3, steel, skip=("+z",))
        for u in (-39.9, -35.4):
            m.box(METAL, u - 0.06, u + 0.06, -18.9, 22.2, zt - 0.5, zt - 0.3, steel, skip=("+z",))

    zp1, zp2 = 205.62, 205.88

    def tracks(self, m, d, A):
        far = lambda lo, hi: shapely.box(-400, lo, 400, hi)
        zp = self.zp1
        q = shapely.Polygon(self.osm("r14330581")).buffer(0).intersection(shapely.box(-40, 12, 172, 30)).difference(shapely.box(95, 19.0, 200, 22))
        q = max(sk._polys(q), key=lambda x: x.area)
        platform(m, np.array(q.exterior.coords)[:-1], zp, 203.6, edge=far(16.8, 25))
        q = shapely.Polygon(self.osm("w238368698")).buffer(0).intersection(shapely.box(-40, 12, 230, 40))
        platform(m, np.array(q.exterior.coords)[:-1], self.zp2, 204.2)
        # the plaza behind the buffers, up to platform 1
        m.face(STONE_M, (-34.0, 12.4, zp), (-17.9, 12.4, zp), (-17.9, 20.8, zp), (-34.0, 20.8, zp), (0, 0, 1), (164, 160, 154))
        sk.deck(m, shapely.box(-34.0, 12.4, -17.9, 20.8), zp)
        lo = self.foot(204.72)
        sk.ramp(m, STONE_M, ((-42.0, 20.8), (-42.0, 12.4)), ((-34.0, 20.8), (-34.0, 12.4)), lo, zp, (164, 160, 154), 1.0)
        sk.ramp(m, STONE_M, ((-17.9, 25.4), (-34.0, 25.4)), ((-17.9, 20.8), (-34.0, 20.8)), lo, zp, (164, 160, 154), 1.0)
        zt = 209.85
        us = np.arange(-31.0, 138.0, 6.76)
        canopy(m, d, [(-34.0, 12.45), (-18.0, 13.2), (-10.7, 15.2), (43.0, 15.1), (43.0, 13.9), (119.7, 14.0), (119.7, 16.2), (139.4, 16.2), (139.4, 19.3), (123.7, 20.2), (-34.0, 21.0)],
               zt, 0.24, [(u, 19.0 if u < 95 else 18.4) for u in us], zp, col=(120, 118, 112), top=(74, 76, 80), soffit=(206, 198, 182), arm=3.9, lamps=(17.4,), purlin=(16.4,))
        self.track_furniture(m, d, A, us, 17.9, zp, zt - 0.24, (1, 1))
        us = np.arange(-6.0, 152.0, 9.2)
        canopy(m, d, self.osm("w1076526699"), 209.9, 0.34, [(u, 30.75 - 0.0055 * u) for u in us], self.zp2, col=(140, 138, 132), top=(176, 174, 166), soffit=(208, 206, 198), arm=2.7, lamps=(29.3, 32.0), purlin=(28.6, 32.9))
        self.track_furniture(m, d, A, us, 30.6, self.zp2, 209.56, (2, 3), w=1.5)
        # the bus stops' canopy, in a wide bend beside the buffers
        P = self.osm("w1076526702")
        q = shapely.Polygon(P).buffer(0)
        zb = 208.75
        steel = (72, 78, 84)
        m_flat(m, METAL, q, zb, (92, 96, 100))
        m.ring(METAL, np.array(shapely.geometry.polygon.orient(q).exterior.coords)[:-1], zb - 0.24, zb, (92, 96, 100))
        m_flat(m, sk.RIB, q, zb - 0.22, (190, 190, 186), up=False)
        L = shapely.LineString([(-30.0, 21.8), (8.0, 43.0), (13.0, 45.0), (31.0, 45.1)])
        for t in np.arange(1.0, L.length, 5.2):
            c = np.array(L.interpolate(t).coords[0])
            z = self.g(*m.F.W(*c, 0)[:2])
            m.tube(METAL, [m.F.W(*c, z - 0.1), m.F.W(*c, zb - 0.2)], 0.1, steel, 8)
            e = np.array(L.interpolate(t + 0.5).coords[0]) - c
            e /= np.hypot(*e)
            n = np.array([-e[1], e[0]]) * 1.9
            Side(c - n, c + n).box(m, 0, 3.8, zb - 0.42, zb - 0.22, steel, 0.05, -0.05, METAL)


def locarno_textures():
    rng = np.random.default_rng(1874 + 7)
    A = ck.dr.Atlas(2048)
    gl = sk.glazing
    A.put("arch_door", gl(240, 480, rng, frame=(58, 62, 66), cols=2, rows=(0.27, 0.34), base=(44, 50, 56), bar=9, light=0.6))
    A.put("win_tall", gl(200, 440, rng, frame=(70, 74, 78), cols=1, rows=(0.27, 0.4), base=(50, 56, 62), bar=9))
    A.put("pair", gl(260, 280, rng, frame=(66, 62, 58), cols=4, rows=(0.3,), base=(46, 52, 58)))
    A.put("win", gl(150, 300, rng, frame=(78, 72, 66), cols=2, rows=(0.3, 0.65), base=(48, 52, 58)))
    A.put("louvre", sk.louvre(150, 300, (190, 184, 172)))
    A.put("door", gl(170, 380, rng, frame=(62, 66, 70), cols=1, rows=(0.22,), base=(58, 62, 66), bar=12))
    for k in range(3):
        A.put(f"shop{k}", ck.curtain_cell(300, 290, rng, frame=(56, 58, 62), mull=2, trans=0.2, inside=ck.shop_inside if k != 1 else ck.office_inside))
    im = Image.new("RGBA", (700, 170), (188, 182, 172, 0))              # a pierced panel: rings and crosses in stone
    dd = ImageDraw.Draw(im)
    c = (188, 182, 172, 255)
    for k in range(5):
        x = 70 + 140 * k
        if k % 2 == 0:
            dd.ellipse([x - 66, 19, x + 66, 151], outline=c, width=26)
            dd.ellipse([x - 20, 65, x + 20, 105], fill=c)
        else:
            dd.line([(x - 66, 12), (x + 66, 158)], fill=c, width=24)
            dd.line([(x - 66, 158), (x + 66, 12)], fill=c, width=24)
    dd.rectangle([0, 0, 700, 14], fill=c)
    dd.rectangle([0, 156, 700, 170], fill=c)
    A.put("balus", im)
    sk.rail_pictures(A, rng, "Locarno", (1, 2, 3), "ABC")
    return sk.files_of(A, rng), A


# ================================================================== Chiasso
PINK_CH = (222, 184, 164)
GREENISH = (222, 222, 184)        # the platform side and the head towards Italy
GREY_CH = (182, 179, 172)
ROOF_CH = (104, 88, 78)


def roof_faces(m, planes, col=ROOF_CH):
    """Tile planes [[(u, v, z) x 3 or 4], ...], uvs along the eaves and down the fall line as Frame hips."""
    for P in planes:
        Q = [np.asarray(m.F.W(*p), float) for p in P]
        n = np.cross(Q[1] - Q[0], Q[2] - Q[0])
        n = n if n[2] > 0 else -n
        down = n[:2] / max(np.linalg.norm(n[:2]), 1e-9)
        c = max(n[2] / np.linalg.norm(n), 0.3)
        uv = lambda q: (float(q[:2] @ (-down[1], down[0])) / ROOF_TILE, float(q[:2] @ down) / c / ROOF_TILE)
        for t in [[Q[0], Q[k], Q[k + 1]] for k in range(1, len(Q) - 1)]:
            m.tri(ck.ROOF, t, n, [uv(q) for q in t], sk.tint(col, ck.TEGOLE_MEAN))


class Chiasso(Station):
    """The border station of 1932: the granite portico with three tall windows and its deep canopy, the two-storey body
    beside it, the long low wings, the canopies of platform 1 and of the wide island platform."""
    NAME = "chiasso"
    CENTRE = (12965.0, -17492.0)
    F = Frame((13034.89, -17516.68), (12905.89, -17444.08))
    ZLO, ZHI = 233.0, 256.0
    G = 235.85
    CUTS = ((-1.5, -7.6, 153.0, 30.0), "w1006121109", "w1088349916")
    V1 = 22.6                                                     # the platform wall

    def build(self, A, g):
        m, d, self.g = self.m, self.d, g
        self.st = pl(GREY_CH)
        self.lt = pl((198, 195, 188))
        self.wing(m, d, A, 0.0, 76.3, 1)
        self.wing(m, d, A, 120.0, 148.3, -1)
        self.body(m, d, A)
        self.portico(m, d, A)
        self.tracks(m, d, A)
        # the low link to the next building
        m.box(ck.PLASTER, 148.3, 152.8, 7.0, 22.6, 234.5, 243.0, pl(GREENISH), skip=("-z", "-u"))
        band(m, box_outline(148.3, 152.8, 7.0, 22.6), 242.8, 243.15, 0.2, self.st)

    def bay_front(self, m, sd, s, ops, up=False):
        """One bay of the street side: a granite frame from the plinth to the frieze, the tall window, the spandrel."""
        G = self.G
        ops.append((rect(s, G + 1.75, 1.7, 3.0), "tall"))
        top = G + (9.25 if up else 6.45)
        holes = [rect(s, G + 1.75, 1.7, 3.0)]
        z2 = G + (6.95 if up else 5.2)
        h2 = 1.75 if up else 1.0
        ops.append((rect(s, z2, 1.7, h2), "pair" if up else "transom"))
        holes.append(rect(s, z2, 1.7, h2))
        f = shapely.box(s - 1.28, G + 1.2, s + 1.28, top).difference(shapely.unary_union(holes))
        sd.plate(m, f, self.st, 0, 0.1)
        sd.box(m, s - 1.1, s + 1.1, G + 1.55, G + 1.75, self.lt, 0.2)
        if up:
            sd.box(m, s - 1.45, s + 1.45, G + 5.35, G + 5.55, self.lt, 0.3)
            sd.box(m, s - 1.3, s + 1.3, G + 5.15, G + 5.35, self.lt, 0.18)
            sd.box(m, s - 1.1, s + 1.1, G + 6.78, G + 6.95, self.lt, 0.18)
            sd.panel(m, sk.PLASTER, shapely.box(s - 0.75, G + 5.8, s + 0.75, G + 6.6), pl((162, 160, 154)), 0.115)

    def wing(self, m, d, A, u0, u1, end):
        """A low wing. end +1: its hipped head is at u0 (towards Italy), -1: at u1; the other end meets the body."""
        G, top, v0, v1, st = self.G, 7.4, -0.2, self.V1, self.st
        P = box_outline(u0, u1, v0, v1)
        n = int(round((u1 - u0) / 3.95))
        p = (u1 - u0) / n
        cs = [p * (j + 0.5) for j in range(n)]
        sd = Side(P[0], P[1])
        ops = []
        shop = n - 1 if end == 1 else -1
        for j, s in enumerate(cs):
            if j != shop:
                self.bay_front(m, sd, s, ops)
        if shop >= 0:
            ops.append((rect(cs[shop], G + 0.85, 3.0, 3.3), "shop"))
        sd.wall(m, d, A, [(G - 1.4, G + top, PINK_CH)], ops, reveal=0.3, reveal_col=GREY_CH)
        for j in range(3, n - 1, 5):                                       # the downpipes
            u, v = sd.uv(j * p, 0.16)
            m.tube(METAL, [m.F.W(u, v, G + 0.2), m.F.W(u, v, G + 6.9)], 0.055, (96, 66, 50), 6)
        if shop >= 0:                                                  # the shop at the end: black canopy, steps, sign
            s = cs[shop]
            m.box(METAL, u0 + s - 2.6, u0 + s + 1.9, -3.4, v0, G + 4.35, G + 4.75, (34, 36, 40))
            for k in range(5):
                m.box(STONE_M, u0 + s - 1.9, u0 + s + 1.9, -2.6 + 0.4 * k, v0 + 0.02, G - 0.6, G + 0.17 * (k + 1), (164, 162, 156), skip=("-z",))
            d.picture(CUT, u0 + s - 0.35, -3.42, G + 4.55, 3.3, 0.8, "-v", A, "shopsign", off=0.02)
        # the platform side: pilastered frames with arched windows and doors, from the platform up
        z = self.zp1
        sd = Side(P[2], P[3])
        ops = [(arch(s, z + (0.05 if j % 3 == 0 else 0.95), 1.55, 3.75 if j % 3 == 0 else 2.85), "archdoor" if j % 3 == 0 else "archwin") for j, s in enumerate(cs)]
        sd.wall(m, d, A, [(z - 1.0, G + top, GREENISH)], ops, reveal=0.3, reveal_col=(172, 176, 156))
        pil = pl((172, 176, 156))
        for s, (g, _) in zip(cs, ops):
            f = shapely.box(s - 1.3, z + 0.02, s + 1.3, z + 4.75).difference(g)
            sd.plate(m, f, pil, 0, 0.09)
        # the head
        i = 3 if end == 1 else 1
        sd = Side(P[i], P[(i + 1) % 4])
        L = sd.L
        z = G + (0.55 if end == 1 else 0.2)
        cc = [2.4, 7.0, 13.2, 17.4]
        ops = [(rect(s, z + (1.5 if j in (0, 3) else 0.05), 1.45, 1.9 if j in (0, 3) else 3.35), "pair" if j in (0, 3) else "portal") for j, s in enumerate(cc)]
        sd.wall(m, d, A, [(G - 1.4, G + top, GREENISH if end == 1 else PINK_CH)], ops, reveal=0.45, reveal_col=GREY_CH)
        for s, (g, _) in zip(cc, ops):
            b = g.bounds
            sd.plate(m, shapely.box(b[0] - 0.42, b[1] - (0.9 if b[1] > z + 1 else 0), b[2] + 0.42, z + 4.1).difference(g), st, 0, 0.1)
        for a, b in ((0, 0.9), (L - 0.9, L), (10.0, 10.9)):
            sd.box(m, a, b, G + 0.4, G + 6.4, self.lt, 0.08)
        skip = (1,) if end == 1 else (3,)
        moulding(m, P, [(0.12, G - 1.4), (0.12, G + 1.1), (0.04, G + 1.2), (0, G + 1.2)], st, skip=skip + (2,))
        moulding(m, P, [(0, G + 6.45), (0.1, G + 6.45), (0.1, G + 7.0), (0.32, G + 7.12), (0.32, G + 7.2), (0.55, G + 7.32), (0.55, G + top + 0.04), (0, G + top + 0.06)], st, skip=skip)
        o, e, r = 0.75, G + top + 0.05, 247.85
        vm, h = (v0 + v1) / 2, (v1 - v0) / 2 + o
        a, b = (u0 - o, u1) if end == 1 else (u1 + o, u0)
        k = a + h * end
        roof_faces(m, [[(a, v0 - o, e), (b, v0 - o, e), (b, vm, r), (k, vm, r)], [(a, v1 + o, e), (b, v1 + o, e), (b, vm, r), (k, vm, r)],
                       [(a, v0 - o, e), (a, v1 + o, e), (k, vm, r)]])
        lo, hi = min(a, b), max(a, b)
        for q in ([(lo, v0 - o), (hi, v0 - o)], [(hi, v1 + o), (lo, v1 + o)], [(a, v1 + o), (a, v0 - o)] if end == 1 else [(a, v0 - o), (a, v1 + o)]):
            x = Side(*q)
            x.panel(m, METAL, shapely.box(0, e - 0.16, x.L, e), (104, 74, 58))
        m_flat(m, ck.PLASTER, shapely.box(lo, v0 - o, hi, v1 + o).difference(shapely.box(lo + (o if end == 1 else 0), v0, hi - (o if end == -1 else 0), v1)), e - 0.15, self.st, up=False)
        for u in ((18.0, 44.0) if end == 1 else (134.0,)):              # chimneys and skylights
            m.box(ck.PLASTER, u - 0.45, u + 0.45, vm - 2.4, vm - 1.5, r - 1.8, r + 0.9, pl((176, 150, 130)), skip=("-z",))
            m.box(STONE_M, u - 0.58, u + 0.58, vm - 2.53, vm - 1.37, r + 0.9, r + 1.02, (120, 112, 106))
            t = (r - e) / h
            z = e + t * (h - 4.0)
            m.face(ck.FLAT_MAT, (u + 6, vm - 5.2, z - 1.2 * t + 0.12), (u + 9, vm - 5.2, z - 1.2 * t + 0.12), (u + 9, vm - 2.8, z + 1.2 * t + 0.12), (u + 6, vm - 2.8, z + 1.2 * t + 0.12),
                   (0, -t, 1), (120, 140, 166))

    def body(self, m, d, A):
        G, st, u0, u1, v0, v1 = self.G, self.st, 76.3, 120.0, -0.25, 21.9
        top = 11.3
        for a, b, n in ((u0, 85.5, 2), (105.7, u1, 3)):
            sd = Side((a, v0), (b, v0))
            p = sd.L / n
            ops = []
            for j in range(n):
                self.bay_front(m, sd, p * (j + 0.5), ops, up=True)
            sd.wall(m, d, A, [(G - 1.4, G + top, PINK_CH)], ops, reveal=0.3, reveal_col=GREY_CH)
            for j in range(n + 1):
                s = min(max(j * p, 0.42), sd.L - 0.42)
                sd.box(m, s - 0.42, s + 0.42, G + 1.2, G + 8.95, st, 0.14)
                sd.box(m, s - 0.52, s + 0.52, G + 8.95, G + 9.3, self.lt, 0.22)
            Q = [(a, v0), (b, v0)]
            moulding(m, Q, [(0.16, G - 1.4), (0.16, G + 1.1), (0.04, G + 1.2), (0, G + 1.2)], st, closed=False)
        P = box_outline(u0, u1, v0, v1)
        prof = [(v0 - 0.75, G + top + 0.08), (5.3, 250.05), (9.6, 248.3), (v1 + 0.9, 246.15)]
        gable = [(v0, G + 6.0), (v1, G + 6.0), (v1, 246.0), (9.6, 248.2), (5.3, 249.95), (v0, G + top)]
        for i, u in ((3, u0), (1, u1)):                                # the gable walls over the wings' roofs
            sd = Side(P[i], P[(i + 1) % 4])
            sd.panel(m, sk.PLASTER, shapely.Polygon([((v1 - v) if i == 3 else (v - v0), z) for v, z in gable]), pl(PINK_CH))
        for Q in ([(u0, v0 + 7), (u0, v0), (85.5, v0)], [(105.7, v0), (u1, v0), (u1, v0 + 7)]):
            moulding(m, Q, [(0, G + 9.3), (0.12, G + 9.3), (0.12, G + 9.6), (0.06, G + 9.65), (0.06, G + 10.5), (0.3, G + 10.65), (0.3, G + 10.8), (0.62, G + 10.95), (0.62, G + top + 0.05), (0, G + top + 0.1)], st, closed=False)
            modillions(m, Q, G + 10.65, G + 10.93, 0.06, 0.56, st, 0.75, 0.22, closed=False)
        roof_faces(m, [[(u0 - 0.6, a[0], a[1]), (u1 + 0.6, a[0], a[1]), (u1 + 0.6, b[0], b[1]), (u0 - 0.6, b[0], b[1])] for a, b in zip(prof[:-1], prof[1:])])
        # the upper storey over the platform canopy
        sd = Side((u1, v1), (u0, v1))
        cs = [sd.L * (j + 0.5) / 14 + q for j in range(14) for q in (-0.62, 0.62)]
        sd.wall(m, d, A, [(242.0, 246.1, (232, 222, 196))], [(rect(s, 243.75, 0.95, 1.35), "win" if k % 5 else "louvre") for k, s in enumerate(cs)], reveal=0.18)
        band(m, [(u1, v1), (u0, v1)], 243.5, 243.72, 0.08, self.lt, closed=False)
        x = Side((u1 + 0.6, v1 + 0.9), (u0 - 0.6, v1 + 0.9))
        x.panel(m, METAL, shapely.box(0, 245.95, x.L, 246.16), (150, 150, 146))
        m.face(ck.PLASTER, (u0 - 0.6, v1, 246.05), (u1 + 0.6, v1, 246.05), (u1 + 0.6, v1 + 0.9, 246.0), (u0 - 0.6, v1 + 0.9, 246.0), (0, 0, -1), pl((226, 222, 212)))
        # its ground floor on platform 1
        z = self.zp1
        sd = Side((u1, self.V1), (u0, self.V1))
        n = 11
        cs = [sd.L * (j + 0.5) / n for j in range(n)]
        ops = [(arch(s, z + 0.05, 1.9, 3.9), "archdoor") for s in cs]
        sd.wall(m, d, A, [(z - 1.0, 242.6, GREENISH)], ops, reveal=0.35, reveal_col=(172, 176, 156))
        for s, (g, _) in zip(cs, ops):
            sd.plate(m, shapely.box(s - 1.5, z + 0.02, s + 1.5, z + 4.8).difference(g), pl((172, 176, 156)), 0, 0.09)
        m_flat(m, ck.FLAT_MAT, shapely.box(u0, v1, u1, self.V1), 242.58, (140, 138, 134))

    def portico(self, m, d, A):
        G, st, lt, u0, u1, v0 = self.G, self.st, self.lt, 85.5, 105.7, -2.5
        sd = Side((u0, v0), (u1, v0))
        fl = G + 0.9
        big, side = [6.3, 10.1, 13.9], [2.35, 17.85]
        ops = [(rect(s, G + 4.75, 2.55, 4.45), "big") for s in big] + [(rect(s, fl, 2.5, 3.0), "door") for s in big]
        for s in side:
            ops += [(rect(s, G + 1.75, 1.75, 3.0), "tall"), (rect(s, G + 6.95, 1.75, 1.8), "pair")]
        sd.wall(m, d, A, [(G - 1.4, G + 13.0, GREY_CH)], ops, reveal=0.38)
        sd.joints(m, G + 1.4, G + 9.2, 0.78, pl((136, 134, 130)), shapely.unary_union([g.buffer(0.3) for g, _ in ops]))
        for s in big:
            sd.frame(m, s, G + 4.75, 2.55, 4.45, lt, b=0.3, o=0.1, sill=False)
        for s in side:
            sd.frame(m, s, G + 1.75, 1.75, 3.0, lt, b=0.24, o=0.09)
            sd.frame(m, s, G + 6.95, 1.75, 1.8, lt, b=0.24, o=0.09)
            sd.box(m, s - 1.45, s + 1.45, G + 5.4, G + 5.62, lt, 0.34)
            sd.box(m, s - 1.25, s + 1.25, G + 5.18, G + 5.4, lt, 0.2)
        for s in (0.55, 4.25, 15.95, 19.65):                            # the pilasters
            sd.box(m, s - 0.55, s + 0.55, G + 1.2, G + 8.95, lt, 0.17)
            sd.box(m, s - 0.66, s + 0.66, G + 8.95, G + 9.4, lt, 0.27)
            sd.box(m, s - 0.64, s + 0.64, G + 1.2, G + 1.5, lt, 0.24)
        for e in ((u0, 0.0), (u1, v0)):                                 # the returns
            q = Side(e, (e[0], v0 if e[1] == 0 else 0.0))
            q.wall(m, d, A, [(G - 1.4, G + 13.0, GREY_CH)], [])
        Q = [(u0, 0.4), (u0, v0), (u1, v0), (u1, 0.4)]
        moulding(m, Q, [(0.16, G - 1.4), (0.16, G + 1.1), (0.04, G + 1.2), (0, G + 1.2)], st, closed=False)
        moulding(m, Q, [(0, G + 9.4), (0.14, G + 9.4), (0.14, G + 9.62), (0.2, G + 9.66), (0.2, G + 9.9), (0.06, G + 9.95), (0.06, G + 10.75), (0.35, G + 10.9), (0.35, G + 11.05),
                        (0.95, G + 11.25), (0.95, G + 11.55), (0, G + 11.6)], lt, closed=False)
        modillions(m, Q, G + 10.95, G + 11.22, 0.06, 0.86, lt, 0.72, 0.26, closed=False)
        # the attic with its little arched tablet
        sd.box(m, 0.0, sd.L, G + 12.85, G + 13.05, lt, 0.12, -0.5)
        sd.box(m, 7.5, 12.7, G + 11.6, G + 13.25, lt, 0.1, -0.5)
        g = arch(10.1, G + 11.6, 3.2, 2.35, rise=1.0)
        sd.plate(m, g, lt, -0.5, 0.18)
        sd.plate(m, g.difference(shapely.affinity.scale(g, 0.72, 0.8, origin=(10.1, G + 11.6))), st, 0.18, 0.27)
        m_flat(m, ck.FLAT_MAT, shapely.box(u0, v0, u1, 0.8), G + 13.0, (150, 148, 142))
        m.face(ck.PLASTER, (u1, 0.8, G + 11), (u0, 0.8, G + 11), (u0, 0.8, G + 13.05), (u1, 0.8, G + 13.05), (0, 1, 0), st)
        # the canopy on its two big consoles, the steps
        a, b, w0 = u0 + 3.7, u1 - 3.7, v0 - 4.6
        m.box(STONE_M, a, b, w0, v0, G + 4.2, G + 4.5, (128, 126, 120))
        m.box(STONE_M, a - 0.15, b + 0.15, w0 - 0.15, v0, G + 4.5, G + 4.68, (142, 140, 134))
        for u in np.linspace(a + 0.4, b - 0.4, 7):
            m.box(STONE_M, u - 0.13, u + 0.13, w0 + 0.3, v0, G + 3.95, G + 4.2, (118, 116, 112), skip=("+z",))
        for u in (a + 0.45, b - 0.45):
            for q in (-1, 1):
                m.face(STONE_M, (u + 0.25 * q, v0, G + 3.0), (u + 0.25 * q, v0 - 2.6, G + 4.0), (u + 0.25 * q, v0 - 2.6, G + 4.2), (u + 0.25 * q, v0, G + 4.2), (q, 0, 0), (132, 130, 124))
            m.face(STONE_M, (u - 0.25, v0, G + 3.0), (u + 0.25, v0, G + 3.0), (u + 0.25, v0 - 2.6, G + 4.0), (u - 0.25, v0 - 2.6, G + 4.0), (0, -0.4, -1), (120, 118, 112))
            d.box(METAL, u - 0.17, u + 0.17, v0 - 0.75, v0 - 0.41, G + 2.75, G + 3.1, (250, 248, 238))
        for k in range(5):
            m.box(STONE_M, a - 0.6 + 0.12 * k, b + 0.6 - 0.12 * k, v0 - 2.6 + 0.36 * k, v0 + 0.03, G - 0.7, G + 0.18 * (k + 1), (160, 158, 152), skip=("-z",))
        m.box(METAL, 91.8, 99.4, w0 - 0.1, w0 + 0.1, G + 4.72, G + 5.52, (250, 250, 248))
        d.picture(ATLAS, 95.6, w0 - 0.1, G + 4.72, 5.25, 0.8, "-v", A, "operator", off=0.02)
        for u, q in ((u0 + 1.0, -1), (u1 - 1.0, 1)):
            m.box(METAL, u - 0.05, u + 0.05, v0 - 0.5, v0 - 0.1, G + 5.95, G + 6.05, (70, 72, 76))
            clock(m, d, A, u, v0 - 1.0, G + 6.0, 0.55, axis="u")
        for u in (92.0, 99.2):                                          # the two flag poles on the attic
            m.tube(METAL, [m.F.W(u, 0.3, G + 13.0), m.F.W(u, 0.3, G + 18.5)], 0.05, (214, 214, 210), 6)

    zp1, zp2 = 237.3, 237.32

    def tracks(self, m, d, A):
        q = shapely.Polygon(self.osm("w77800014")).buffer(0).union(shapely.box(-0.5, 22.4, 152.0, 25.0)).intersection(shapely.box(-122, 20, 200, 40))
        platform(m, np.array(max(sk._polys(q), key=lambda x: x.area).exterior.coords)[:-1], self.zp1, 235.6, edge=shapely.box(-400, 27.0, 400, 60))
        q = shapely.Polygon(self.osm("r8475058")).buffer(0).intersection(shapely.box(-122, 40, 194.8, 70))
        platform(m, np.array(max(sk._polys(q), key=lambda x: x.area).exterior.coords)[:-1], self.zp2, 235.9)
        white, dark = (222, 222, 218), (74, 78, 82)
        zt = 242.5
        us = np.arange(-4.0, 196.0, 9.8)
        P = [(-8.5, 22.4), (196.8, 22.4), (196.8, 29.4), (-8.5, 29.4)]
        canopy(m, d, P, zt, 0.3, [(u, 26.9) for u in us], self.zp1, col=(120, 122, 122), top=(150, 150, 148), soffit=white, arm=3.4, lamps=(25.6,), steel=dark, purlin=(24.2, 28.6))
        self.track_furniture(m, d, A, us, 26.9, self.zp1, zt - 0.3, (1, 1))
        us = np.arange(-31.0, 192.0, 10.4)
        canopy(m, d, self.osm("w1006121109"), zt, 0.3, [(u, 52.4) for u in us], self.zp2, col=(120, 122, 122), top=(150, 150, 148), soffit=white, arm=5.2, lamps=(49.2, 56.4), steel=dark, purlin=(48.2, 57.2))
        self.track_furniture(m, d, A, us, 52.4, self.zp2, zt - 0.3, (4, 5), w=2.8, keep=((-36.0, 23.0), (104.0, 113.0)))
        for k in ("w1088356322", "w1088356324"):                         # the timber waiting rooms and the stair heads
            P = self.osm(k)
            P = np.array(shapely.geometry.polygon.orient(shapely.Polygon(P)).exterior.coords)[:-1]
            for i in range(len(P)):
                sd = Side(P[i], P[(i + 1) % len(P)])
                n = max(1, int(sd.L // 4.4))
                p = sd.L / n
                sd.wall(m, d, A, [(self.zp2 - 0.2, zt - 0.34, (150, 92, 58))], [(rect(p * (j + 0.5), self.zp2 + 0.75, min(p - 1.0, 2.8), 1.9), "wait") for j in range(n)] if sd.L > 3 else [], reveal=0.1)


def chiasso_textures():
    rng = np.random.default_rng(1932)
    A = ck.dr.Atlas(2048)
    gl = sk.glazing
    dk = (48, 44, 42)
    A.put("big", gl(260, 460, rng, frame=dk, cols=4, rows=(0.14, 0.32, 0.5, 0.68, 0.86), base=(66, 64, 62), bar=6))
    A.put("tall", gl(190, 330, rng, frame=dk, cols=3, rows=(0.25, 0.62), base=(54, 58, 62), bar=6, light=0.3))
    A.put("transom", gl(190, 110, rng, frame=dk, cols=2, rows=(), base=(58, 62, 66), bar=6))
    A.put("pair", gl(200, 200, rng, frame=(76, 82, 88), cols=2, rows=(0.55, 0.65, 0.75), base=(62, 76, 92), bar=4))
    A.put("door", gl(280, 330, rng, frame=dk, cols=4, rows=(0.24,), base=(46, 46, 48), bar=8, light=1.0))
    A.put("portal", gl(150, 340, rng, frame=(62, 60, 56), cols=1, rows=(0.2,), base=(66, 66, 58), bar=12))
    A.put("archdoor", gl(180, 440, rng, frame=(92, 82, 72), cols=2, rows=(0.27, 0.34, 0.7), base=(70, 82, 90), bar=8, light=0.4))
    A.put("archwin", gl(180, 340, rng, frame=(92, 82, 72), cols=2, rows=(0.34, 0.44), base=(74, 86, 94), bar=8))
    A.put("win", gl(120, 180, rng, frame=(104, 84, 66), cols=2, rows=(), base=(58, 62, 66)))
    A.put("louvre", sk.louvre(120, 180, (198, 192, 178)))
    A.put("wait", gl(300, 200, rng, frame=(70, 66, 62), cols=3, rows=(), base=(72, 84, 88), bar=6, light=0.6))
    A.put("shop", ck.curtain_cell(300, 330, rng, frame=(36, 38, 42), mull=2, trans=0.2, inside=ck.shop_inside))
    A.put("shopsign", ck.letters("migrusino", 640, 156, (244, 130, 30, 255), WHITE + (255,), sk.INTER_B, 104))
    sk.rail_pictures(A, rng, "Chiasso", (1, 4, 5), "EBC")
    return sk.files_of(A, rng), A


# ================================================================== Mendrisio
YELLOW = (240, 206, 122)
ASHLAR = (208, 204, 194)
CONCRETE = (206, 203, 194)


class Mendrisio(Station):
    """The yellow station with its two hipped towers and the glazed top floor between them, the lean annexes under the
    long platform canopy, the two island platforms and the concrete canopy of the bus station (2021)."""
    NAME = "mendrisio"
    CENTRE = (8772.0, -13468.0)
    F = Frame((8757.1, -13487.89), (8763.74, -13479.96))
    ZLO, ZHI = 326.5, 345.0
    G = 328.5
    CUTS = ((-15.6, -1.0, 31.8, 15.4), "w315225832", "w611764006", "w611764008", "w1216054934")

    def build(self, A, g):
        m, d, self.g = self.m, self.d, g
        self.w = pl((196, 192, 182))
        self.tower(m, d, A, 0.0, 10.3, 0.0)
        self.tower(m, d, A, 21.8, 30.6, 0.5)
        self.middle(m, d, A)
        self.annex(m, d, A)
        self.tracks(m, d, A)
        self.buses(m, d, A)

    def zones(self, z0, z1):
        G = self.G
        return [(z0, G + 3.0, ASHLAR), (G + 3.0, G + z1, YELLOW)]

    def ground(self, m, sd, ops, z0):
        """Ashlar blocks with their joints, grooves in the plaster above, the string course."""
        G = self.G
        holes = shapely.unary_union([g.buffer(0.22) for g, _ in ops]) if ops else None
        sd.joints(m, z0 + 0.55, G + 2.95, 0.55, pl((150, 146, 138)), holes)
        sd.joints(m, G + 3.35, G + 4.85, 0.36, pl((206, 172, 98)), holes)
        for k, z in enumerate(np.arange(z0 + 0.55, G + 2.9, 0.55)):    # the upright joints
            for x in np.arange(0.5 + 0.55 * (k % 2), sd.L - 0.2, 1.1):
                p = shapely.box(x - 0.02, z, x + 0.02, z + 0.55)
                if holes is None or not p.intersects(holes):
                    sd.panel(m, sk.PLASTER, p, pl((158, 154, 146)), 0.012)

    def string(self, m, P, skip=(), closed=True):
        G = self.G
        moulding(m, P, [(0, G + 4.88), (0.1, G + 4.88), (0.16, G + 5.0), (0.16, G + 5.18), (0.08, G + 5.24), (0.08, G + 5.42), (0, G + 5.46)], self.w, skip=skip, closed=closed)

    def tower(self, m, d, A, u0, u1, v0):
        G, top, v1 = self.G, 12.75, 15.2
        P = box_outline(u0, u1, v0, v1)
        south = u0 < 5
        inner = 1 if south else 3
        for i in range(4):
            sd = Side(P[i], P[(i + 1) % 4])
            z0 = G - 1.3
            if i == 0:
                cs, gr = [sd.L / 2], [(rect(sd.L / 2, G + 0.02, 1.5, 2.75), "door")]
            elif i == inner:
                cs, gr = [], []
            elif i == 2:
                z0 = self.zp1 - 0.6
                cs = [sd.L * 0.28, sd.L * 0.72]
                gr = [(rect(cs[0], z0 + 0.62, 1.2, 2.5), "door"), (rect(cs[1], z0 + 1.5, 1.3, 1.6), "win")]
            else:
                cs = [sd.L * (j + 0.5) / 4 for j in range(4)]
                gr = [(rect(s, G + 0.05, 1.35, 2.7), "door" if j % 2 else "shop") for j, s in enumerate(cs)]
                if south:                                              # the annex stands before the rear half
                    gr = [gr[k] for k in range(4) if cs[k] > sd.L - 4.0] if i == 3 else gr
            ops = list(gr)
            for s in cs:
                ops += [(rect(s, G + 6.1, 1.05, 1.95), "win"), (rect(s, G + 9.45, 1.05, 1.75), "win")]
            sd.wall(m, d, A, self.zones(z0, top), ops, reveal=0.24, reveal_col=ASHLAR)
            self.ground(m, sd, gr, z0)
            for s in cs:
                sd.frame(m, s, G + 6.1, 1.05, 1.95, self.w, b=0.24, o=0.05)
                sd.frame(m, s, G + 9.45, 1.05, 1.75, self.w, b=0.24, o=0.05)
            for g, _ in gr:
                b = g.bounds
                sd.frame(m, (b[0] + b[2]) / 2, b[1], b[2] - b[0], b[3] - b[1], self.w, b=0.2, o=0.05, sill=False)
        self.string(m, P)
        o = 1.15                                                       # the white coved eaves
        moulding(m, P, [(0, G + top - 0.55), (0.12, G + top - 0.5), (0.5, G + top - 0.2), (o - 0.03, G + top - 0.02), (0, G + top)], pl((240, 238, 230)))
        hip(m, u0, u1, v0, v1, G + top + 0.12, G + top + 1.55, (104, 84, 74), o, trim=(104, 78, 64))

    def middle(self, m, d, A):
        G, u0, u1, v0, v1 = self.G, 10.3, 21.8, 3.2, 15.2
        sd = Side((u0, v0), (u1, v0))
        cs = [sd.L / 2 + k * 3.3 for k in (-1, 0, 1)]
        gr = [(rect(s, G + 0.03, 2.2, 2.85), "entry" if k == 1 else "shop") for k, s in enumerate(cs)]
        ops = gr + [(rect(s, G + 6.05, 1.5, 1.9), "pair") for s in cs] + [(shapely.box(0.25, G + 9.25, sd.L - 0.25, G + 10.3), "band")]
        sd.wall(m, d, A, self.zones(G - 1.3, 10.35), ops, reveal=0.24, reveal_col=ASHLAR)
        self.ground(m, sd, gr, G - 1.3)
        for g, _ in gr:
            sd.frame(m, g.centroid.x, G + 0.03, 2.2, 2.85, self.w, b=0.16, o=0.05, sill=False)
        for s in cs:
            sd.frame(m, s, G + 6.05, 1.5, 1.9, self.w, b=0.2, o=0.05)
        self.string(m, [(u0, v0), (u1, v0)], closed=False)
        clock(m, d, A, (u0 + u1) / 2, v0 - 0.12, G + 8.72, 0.4, axis="v")
        m.box(METAL, 14.0, 18.1, v0 - 0.16, v0, G + 3.45, G + 4.05, (196, 26, 32))
        d.picture(ATLAS, 16.05, v0 - 0.16, G + 3.47, 3.8, 0.56, "-v", A, "operator", off=0.015)
        z0 = self.zp1 - 0.6
        sd = Side((u1, v1), (u0, v1))
        cs = [sd.L * (j + 0.5) / 4 for j in range(4)]
        gr = [(rect(s, z0 + 0.62, 1.6, 2.6), "entry" if j == 2 else "shop") for j, s in enumerate(cs)]
        sd.wall(m, d, A, self.zones(z0, 9.0), gr + [(rect(s, G + 6.1, 1.05, 1.9), "win") for s in cs], reveal=0.24, reveal_col=ASHLAR)
        self.ground(m, sd, gr, z0)
        for s in cs:
            sd.frame(m, s, G + 6.1, 1.05, 1.9, self.w, b=0.24, o=0.05)
        self.string(m, [(u1, v1), (u0, v1)], closed=False)
        roof_faces(m, [[(u0, v0 - 0.9, G + 10.5), (u1, v0 - 0.9, G + 10.5), (u1, 9.8, 340.3), (u0, 9.8, 340.3)],
                       [(u0, v1 + 0.8, G + 9.05), (u1, v1 + 0.8, G + 9.05), (u1, 9.8, 340.3), (u0, 9.8, 340.3)]], (104, 84, 74))
        m.box(METAL, u0, u1, v0 - 0.95, v0 - 0.85, G + 10.33, G + 10.53, (104, 78, 64))
        m.box(METAL, u0, u1, v1 + 0.75, v1 + 0.85, G + 8.88, G + 9.08, (104, 78, 64))
        m.box(ck.PLASTER, u0, u1, v0 - 0.9, v0 + 0.05, G + 10.34, G + 10.4, pl((240, 238, 230)))
        m.box(ck.PLASTER, u0, u1, v1 - 0.05, v1 + 0.8, G + 8.9, G + 8.96, pl((240, 238, 230)))
        for u in (13.2, 19.0):
            m.box(ck.PLASTER, u - 0.4, u + 0.4, 10.8, 11.6, 339.0, 341.4, pl((190, 130, 100)), skip=("-z",))
            m.box(STONE_M, u - 0.5, u + 0.5, 10.7, 11.7, 341.4, 341.5, (120, 112, 106))

    def annex(self, m, d, A):
        """The low house against the south tower and the white cube with the automatic door."""
        G = self.G
        P = box_outline(-8.2, 0.0, 4.0, 15.2)
        for i in (0, 2, 3):
            sd = Side(P[i], P[(i + 1) % 4])
            z0 = G - 1.0 if i != 2 else self.zp1 - 0.6
            ops = [(rect(sd.L * f, G + 1.0, 1.1, 1.6), "win") for f in (0.32, 0.72)] if i != 3 else []
            sd.wall(m, d, A, [(z0, G + 2.5, ASHLAR), (G + 2.5, 333.2, (226, 226, 218))], ops, reveal=0.26)
            holes = shapely.unary_union([g.buffer(0.1) for g, _ in ops]) if ops else None
            sd.joints(m, z0 + 0.55, G + 2.45, 0.5, pl((150, 146, 138)), holes)
        m.box(ck.PLASTER, -14.6, -8.2, 6.2, 14.4, G - 1.0, G + 3.3, pl((238, 238, 236)), skip=("-z", "+u"))
        d.picture(ATLAS, -11.3, 6.2, G + 0.12, 2.0, 2.5, "-v", A, "entry", off=0.02)
        d.picture(ATLAS, -11.3, 6.2, G + 2.72, 2.4, 0.37, "-v", A, "operator", off=0.02)
        machine(m, d, A, -13.5, 5.8, G + 0.05, "-v")
        # the timber store on the other side
        P = box_outline(33.0, 40.5, 13.4, 16.4)
        for i in range(4):
            sd = Side(P[i], P[(i + 1) % 4])
            sd.panel(m, METAL, shapely.box(0, G - 0.4, sd.L, G + 3.1), (190, 134, 82))
            for z in np.arange(G + 0.2, G + 3.0, 0.3):
                sd.panel(m, METAL, shapely.box(0, z, sd.L, z + 0.03), (120, 80, 46), 0.01)
        m_flat(m, METAL, shapely.box(33.0, 13.4, 40.5, 16.4), G + 3.1, (150, 104, 62))

    zp1, zp2, zp4 = 329.0, 329.12, 329.05

    def tracks(self, m, d, A):
        G = self.G
        steel, light = (92, 108, 116), (214, 214, 208)
        far = lambda lo, hi: shapely.box(-400, lo, 400, hi)
        ramps = ((-58.0, -21.3, 15.3), (-21.3, -14.7, 14.7), (30.6, 47.8, 15.4), (47.8, 67.5, 17.7))
        # the outline has a notch of 15 x 2 m (u 47.8 to 62.8) and leaves wedges behind the ramps: columns and benches stood
        # over a hole there
        q = shapely.unary_union([shapely.Polygon(self.osm("w173912815")).buffer(0)] + [shapely.box(a, v, b, v + 2.6) for a, b, v in ramps])
        platform(m, np.array(q.exterior.coords)[:-1], self.zp1, 327.6, edge=far(20.6, 30))
        # from the squares beside the station up to the platform
        # between the bus island and the platform the yard fell 0.7 m to the street in one steep bank, a pit beside the ramp
        yard = self.foot(G + 0.1)
        lane = sk.ramp(m, ASPHALT, ((68.0, 10.0), (68.0, 13.6)), ((55.0, 10.0), (55.0, 13.6)), self.foot(G - 0.5), yard(54.7, 12.0), WHITE)
        for a, b, v in ramps:
            sk.ramp(m, ASPHALT, ((a, v - 4.2), (b, v - 4.2)), ((a, v + 0.2), (b, v + 0.2)),
                    lambda x, y: lane(x, y) if x > 55 else yard(x, y), self.zp1, WHITE)
        zt = 333.75
        cols = [(u, 18.6) for u in np.arange(-56.0, 62.0, 7.9)] + [(u, 14.6) for u in (47.0, 54.9, 61.0)] + [(-19.6, 3.0), (-19.6, 10.0)]
        cols = [(u, v) for u, v in cols if v > 18 or not 32 < u < 41]
        canopy(m, d, self.osm("w315225832"), zt, 0.32, cols, G, col=(150, 154, 154), top=(150, 146, 140), soffit=light, arm=3.2, lamps=(17.2, 20.2), steel=steel, purlin=(16.1, 21.2))
        us = np.arange(-56.0, 62.0, 7.9)
        self.track_furniture(m, d, A, us, 18.6, self.zp1, zt - 0.32, (1, 1))
        for u in (5.2, 8.0, 24.0):
            machine(m, d, A, u, 15.75, self.zp1, "+v")
        two_faced(m, d, A, "name", -57.9, 19.0, zt - 1.2, 3.0, 0.5, axis="v")
        two_faced(m, d, A, "name", 62.6, 17.6, zt - 1.2, 3.0, 0.5, axis="v")
        us = np.arange(-43.0, 73.0, 8.4)
        for key, pk, vm, z, tr, base in (("w611764008", "r8482450", 32.9, self.zp2, (2, 3), 327.6), ("w611764006", "r8482451", 46.8, self.zp4, (4, 5), 327.6)):
            q = shapely.Polygon(self.osm(pk)).buffer(0)
            q = max(sk._polys(q), key=lambda x: x.area)
            platform(m, np.array(q.exterior.coords)[:-1], z, base)
            canopy(m, d, self.osm(key), 333.55, 0.34, [(u, vm) for u in us], z, col=(196, 190, 172), top=(168, 164, 156), soffit=(226, 220, 200), arm=2.9, lamps=(vm - 1.5, vm + 1.5), steel=(104, 108, 110), purlin=(vm - 2.2, vm + 2.2))
            self.track_furniture(m, d, A, us, vm, z, 333.2, tr, keep=((-2.0, 9.0), (30.0, 40.0)))
            for a, b in ((-1.0, 8.0),):                                  # the stairs to the underpass
                stair_well(m, d, A, a, b, vm - 1.25, vm + 1.25, z)

    def buses(self, m, d, A):
        """The bus station: a concrete slab with ribs under its edges on pairs of columns made of thin fins."""
        u0, u1, v0, v1, zt = 55.6, 166.7, 3.0, 11.3, 333.6
        P = box_outline(u0, u1, v0, v1)
        c, c2 = CONCRETE, (192, 189, 180)
        m.ring(STONE_M, P, zt - 0.85, zt, c)
        m_flat(m, STONE_M, shapely.box(u0, v0, u1, v1), zt, (188, 186, 180), 2.0)
        m_flat(m, STONE_M, shapely.box(u0, v0, u1, v1).difference(shapely.box(u0 + 0.2, 5.35, u1 - 0.2, 8.95)), zt - 0.6, c2, 2.0, up=False)
        m.box(STONE_M, u0 + 0.3, u1 - 0.3, 5.35, 8.95, zt - 0.87, zt - 0.5, c2, skip=("+z",))
        m.face(STONE_M, (u0, v0, zt - 0.85), (u0, v0 + 0.25, zt - 0.85), (u1, v0 + 0.25, zt - 0.85), (u1, v0, zt - 0.85), (0, 0, -1), c2)
        m.face(STONE_M, (u0, v1, zt - 0.85), (u0, v1 - 0.25, zt - 0.85), (u1, v1 - 0.25, zt - 0.85), (u1, v1, zt - 0.85), (0, 0, -1), c2)
        n = int((u1 - u0) / 1.12)
        for k in range(n + 1):
            u = u0 + 0.1 + (u1 - u0 - 0.2) * k / n
            for a, b in ((v0 + 0.05, 5.35), (v1 - 0.05, 8.95)):
                for q in (-1, 1):
                    m.face(STONE_M, (u + 0.08 * q, a, zt - 0.8), (u + 0.08 * q, b, zt - 0.87), (u + 0.08 * q, b, zt - 0.6), (u + 0.08 * q, a, zt - 0.6), (q, 0, 0), c)
                m.face(STONE_M, (u - 0.08, a, zt - 0.8), (u + 0.08, a, zt - 0.8), (u + 0.08, b, zt - 0.87), (u - 0.08, b, zt - 0.87), (0, 0, -1), c)
        g = 328.32
        isl = shapely.box(u0 + 1.0, 4.3, u1 - 1.0, 10.1).buffer(-1.4).buffer(1.4)
        m.ring(STONE_M, np.array(shapely.geometry.polygon.orient(isl).exterior.coords)[:-1], 327.3, g, (150, 150, 146))
        m_flat(m, STONE_M, isl, g, (186, 184, 178), 2.0)
        sk.deck(m, isl, g)
        for i, u in enumerate(np.arange(u0 + 4.2, u1 - 2, 9.35)):
            for v in (5.75, 8.55):
                for k in range(4):
                    a = u - 0.85 + 0.46 * k
                    m.box(STONE_M, a, a + 0.24, v - 0.55, v + 0.55, g, zt - 0.86, c, skip=("-z", "+z"))
                m.box(STONE_M, u - 0.8, u + 0.7, v - 0.3, v + 0.3, g, zt - 0.86, c2, skip=("-z", "+z"))
            if i % 2 == 0:
                bench(m, u + 4.6, 7.2, g, col=(176, 172, 164))
            else:
                two_faced(m, d, A, "timetable", u + 3.0, 7.2, g + 0.7, 1.0, 1.42, axis="v")
            for v in (6.4, 7.9):
                d.box(METAL, u + 2.0, u + 2.3, v - 0.15, v + 0.15, zt - 0.91, zt - 0.87, (252, 250, 238), skip=("+z",))


def mendrisio_textures():
    rng = np.random.default_rng(1874 + 21)
    A = ck.dr.Atlas(2048)
    gl = sk.glazing
    A.put("door", gl(170, 320, rng, frame=(64, 84, 92), cols=2, rows=(0.2,), base=(52, 72, 80), bar=9))
    A.put("win", gl(150, 270, rng, frame=(70, 78, 82), cols=2, rows=(), base=(48, 58, 64), bar=6))
    A.put("pair", gl(200, 250, rng, frame=(70, 78, 82), cols=2, rows=(), base=(48, 58, 64), bar=6))
    A.put("band", gl(1000, 100, rng, frame=(60, 66, 70), cols=11, rows=(), base=(52, 72, 80), bar=6))
    A.put("entry", gl(260, 330, rng, frame=(196, 200, 202), cols=2, rows=(0.18,), base=(78, 92, 96), bar=9, light=0.8))
    A.put("shop", ck.curtain_cell(280, 330, rng, frame=(196, 200, 202), mull=1, trans=0.18, inside=ck.shop_inside))
    sk.rail_pictures(A, rng, "Mendrisio", (1, 2, 3, 4, 5), "CBCBA")
    return sk.files_of(A, rng), A


STATIONS = [(Lugano, lugano_textures), (Bellinzona, bellinzona_textures), (Locarno, locarno_textures), (Chiasso, chiasso_textures),
            (Mendrisio, mendrisio_textures)]


def here(zone_area=None):
    """The stations inside this level (all of them are outside the Malcantone)."""
    if zone_area is None:
        import area as zone_area
    if not zone_area.ZONE:
        return []
    return [(C, t) for C, t in STATIONS if zone_area.here(*C().bounds())]


def areas():
    """The level polygons of the stations of this level (case_auto.py leaves the buildings there alone)."""
    out = []
    for C, _ in here():
        s = C()
        for p in sk._polys(s.outline()):
            out.append(shapely.Polygon([s.F.W(u, v, 0)[:2] for u, v in p.exterior.coords]))
    return out


def stazioni_step(root, report=None):
    lv = f"levels/{LEVEL_NAME}"
    names = bng.LevelFiles(root).NameToInfo
    have = {n.split("/")[4] for n in names if n.startswith(f"{lv}/art/shapes/stazione_") and n.endswith((".dae", ".cdae"))}
    todo = [(C, t) for C, t in here() if f"stazione_{C.NAME}" not in have]
    if not todo:
        print("stazioni_ticino: no station to build here, nothing done", flush=True)
        return 0
    for C, tex in todo:
        s = C()
        s.top = sotto.Top(root, lv, s.site())
        ck.run_step(f"stazione_{C.NAME}", [lambda s=s: s], tex, root, report and report.replace(".json", f"_{C.NAME}.json"), near=C.RADIUS, mats=sk.materials)
        clear_props(root, C)
        sotto.clear(root, lv, s.F, s.m.decks, f"stazione_{C.NAME}")
    return 0


def refit(root, report=None):
    """The stations of a FINISHED zone made again, with what lies under them (stazioni_sotto.py): for a zone finished before
    2026-12-23, without building it again. Their shapes and items go, the step runs and its shapes are compiled."""
    import shutil
    import compile_shapes
    lv = f"levels/{LEVEL_NAME}"
    for C, _ in here():
        shutil.rmtree(os.path.join(root, lv, "art", "shapes", f"stazione_{C.NAME}"), ignore_errors=True)
        shutil.rmtree(os.path.join(root, lv, "main", "MissionGroup", "props", f"stazione_{C.NAME}"), ignore_errors=True)
    stazioni_step(root, report)
    os.environ["MAGLIASO_CDAE"] = "1"
    return compile_shapes.compile_shapes_step(root)


def clear_props(root, C):
    """The small props and trees of the old level that stand inside the new buildings, canopies and platforms."""
    s = C()
    area = s.outline()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}/main/MissionGroup/props/"
    new, n = {}, 0
    for f in zi.namelist():
        if not (f.startswith(lv) and f.endswith("items.level.json")) or f"/stazione_{C.NAME}/" in f:
            continue
        rows, cut = [], 0
        for l in zi.read(f).decode("utf-8").splitlines():
            if not l.strip():
                continue
            o = json.loads(l)
            p = o.get("position")
            if o.get("class") == "TSStatic" and p and max(abs(p[0]), abs(p[1])) > 0 and "stazione_" not in o.get("shapeName", ""):
                u, v = s.F.uv(np.array(p[:2]))
                if shapely.contains_xy(area, u, v) and not l.count("shop_"):
                    cut += 1
                    continue
            rows.append(l)
        if cut:
            new[f] = ("\n".join(rows) + "\n").encode("utf-8")
            n += cut
    if new:
        with zi.writer() as zo:
            for inf in zi.infolist():
                if inf.filename in new:
                    zo.writestr(inf, new[inf.filename])
                else:
                    zo.keep(inf)
    print(f"stazione_{C.NAME}: {n} old props inside it dropped", flush=True)


if __name__ == "__main__":
    import sys
    sys.exit(refit(sys.argv[1]) if "--refit" in sys.argv else stazioni_step(sys.argv[1]))
