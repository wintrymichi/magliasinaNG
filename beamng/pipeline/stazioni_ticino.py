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
import stazioni_kit as sk
from breno import Frame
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

    def osm(self, key):
        P = np.array(json.load(open(DATA, encoding="utf-8"))[self.NAME][key])
        return np.stack(self.F.uv(P), -1)

    def outline(self):
        g = [shapely.box(*c) if not isinstance(c, str) else shapely.Polygon(self.osm(c)).buffer(1.0, join_style="mitre") for c in self.CUTS]
        return shapely.unary_union(g)

    def track_furniture(self, m, d, A, us, v, z, zs, tracks, w=1.3, keep=()):
        """Track signs, station boards, clocks, benches and bins along an island platform's axis (columns at `us`)."""
        for i, u in enumerate(us):
            k = i % 4
            if k == 0:
                for q, t in ((-1, tracks[0]), (1, tracks[-1])):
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
            m.wtri(sk.ROOF, [W(u0, a[0], G + a[1]), W(u1, a[0], G + a[1]), W(u1, b[0], G + b[1])], sk.tint((96, 88, 82), sk.TEGOLE_MEAN), [(0, 0), (L / 4, 0), (L / 4, 1.4)])
            m.wtri(sk.ROOF, [W(u0, a[0], G + a[1]), W(u1, b[0], G + b[1]), W(u0, b[0], G + b[1])], sk.tint((96, 88, 82), sk.TEGOLE_MEAN), [(0, 0), (L / 4, 1.4), (0, 1.4)])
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
        P2 = [(-31.6, 5.0), (3.0, 5.0), (3.0, 14.7), (-31.6, 14.7)]
        m_flat(m, STONE_M, shapely.Polygon(P2), zp, (168, 166, 162))
        lo = g + 0.05
        m.face(STONE_M, (-31.6, -8.0, lo), (3.0, -8.0, lo), (3.0, 5.0, zp), (-31.6, 5.0, zp), (0, 0, 1), (168, 166, 162))
        stair_well(m, d, A, -23.0, -10.0, 6.6, 11.4, zp, "+u")
        machine(m, d, A, -2.2, 9.0, zp, "-u")
        machine(m, d, A, -2.2, 10.2, zp, "-u")
        two_faced(m, d, A, "departures", -7.0, 9.0, zp + 2.6, 2.6, 1.46)
        hangers(m, -7.0, 9.0, 2.6, zp + 4.06, zs)
        for u in (-29.0, -24.0):
            two_faced(m, d, A, "timetable", u, 3.5, zp + 0.5, 1.1, 1.56, axis="v")
        for u in (-21.0, -17.5, -14.0):
            bench(m, u, 4.6, zp - 0.02)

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
        platform(m, np.array(p1.exterior.coords)[:-1], zp, zb, edge=far(18.0, 25))
        platform(m, self.osm("r8590259"), zp, zb)
        platform(m, self.osm("w368958158"), zp, zb, edge=far(40, 47.5))
        zt = 340.1
        cu = lambda a, b, n: np.linspace(a, b, n)
        # platforms 2/3 and 4: flat canopies on one line of columns
        us = cu(-79, 115, 21)
        canopy(m, d, self.osm("w177231023"), zt, 0.32, [(u, 32.8) for u in us], zp, arm=4.4, lamps=(30.6, 35.0), purlin=(29.2, 36.4))
        self.track_furniture(m, d, A, us, 32.8, zp, zt - 0.32, (2, 3), w=2.6, keep=((-46, -38.5), (-14.3, -4.2), (40, 47.5)))
        us4 = cu(-79, 67.5, 16)
        canopy(m, d, self.osm("w306262153"), 339.75, 0.32, [(u, 49.4) for u in us4], zp, arm=3.8, lamps=(47.2,), purlin=(46.4,))
        self.track_furniture(m, d, A, us4, 48.3, zp, 339.43, (4, 4), w=0.6)
        # platform 1: along the buildings
        for k, a, b, n in (("w1393640509", -79, -34, 6), ("w1393640511", 6, 118, 13)):
            u1 = cu(a, b, n)
            canopy(m, d, self.osm(k), 340.0, 0.32, [(u, 17.6) for u in u1], zp, arm=2.7, lamps=(16.2,), purlin=(18.9,))
            self.track_furniture(m, d, A, u1, 17.6, zp, 339.68, (1, 1), w=0.5)
        # stairs of the underpasses, the glass waiting room of platforms 2/3
        for u in (-46.0, 40.0):
            stair_well(m, d, A, u, u + 7.5, 31.4, 34.2, zp, "+u")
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
    files = ck.base_files(rng)
    files["rib"] = sk.rib_tile()
    return files, A


STATIONS = [(Lugano, lugano_textures)]


def here(zone_area=None):
    """The stations inside this level (all of them are outside the Malcantone)."""
    if zone_area is None:
        import area as zone_area
    if not zone_area.ZONE:
        return []
    return [(C, t) for C, t in STATIONS if zone_area.here(*C.CENTRE)]


def areas():
    """The level polygons of the stations of this level (case_auto.py leaves the buildings there alone)."""
    out = []
    for C, _ in here():
        s = C()
        for p in sk._polys(s.outline()):
            out.append(shapely.Polygon([s.F.W(u, v, 0)[:2] for u, v in p.exterior.coords]))
    return out


def stazioni_step(root, report=None):
    todo = here()
    if not todo:
        print("stazioni_ticino: no station here, nothing done", flush=True)
        return 0
    for C, tex in todo:
        ck.run_step(f"stazione_{C.NAME}", [C], tex, root, report and report.replace(".json", f"_{C.NAME}.json"), near=C.RADIUS, mats=sk.materials)
        clear_props(root, C)
    return 0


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
                zo.writestr(inf, new[inf.filename] if inf.filename in new else zi.read(inf))
    print(f"stazione_{C.NAME}: {n} old props inside it dropped", flush=True)


if __name__ == "__main__":
    import sys
    sys.exit(stazioni_step(sys.argv[1]))
