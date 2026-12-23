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
                m.wtri(sk.ROOF, tri, t, [(0, 0), (1.5, 0), (0.75, 1.2)])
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
        m_flat(m, STONE_M, shapely.Polygon([(68.4, -0.7), (150.9, -1.1), (150.8, 13.1), (68.4, 13.8)]), zf, (206, 202, 194))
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


STATIONS = [(Lugano, lugano_textures), (Bellinzona, bellinzona_textures)]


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
