"""The church of Santi Cosma e Damiano at Mendrisio, its hill and the medieval tower by hand from free photos (2026-12-26).

Photos (docs/mendrisio_centro_foto.md): "Mendrisio Chiesa2" (frontal, the sizes come from it), "KircheMendrisio", "Chiesa
dei SS. Cosma e Damiano" on Wikimedia Commons, the Mapillary walk of 2017 for the porch, the stairs and the houses beside.
Nothing of them is a texture.

From the photos: a porch of three tall arches behind giant columns, one arch on each flank, wooden crosses hung in the
arches, a wide dentilled entablature, an attic with the clock between two reliefs and four figures, the open belfry with its
bell and a grey dome; chapels in pale yellow plaster at the sides, the body in rough stone full of putlog holes; before it a wide
flight of granite steps between low piers, paths of river cobbles, the stations of the cross, palms and white lamps.
"""
import math
import numpy as np
import shapely
from shapely.geometry import Polygon, box
from PIL import Image, ImageDraw
import bellinzona_kit as bk
import case_kit as kit
import facciate as fc
from case_kit import Frame, PLASTER
from facciate import DEPTH, STONE, arch, rect
from locarno_case import materials, shared_textures, corners, house
from lugano_riva import METAL, Extra, Row, atlas, eaves, even, floors, stone_balcony
from mendrisio_case import HILL_TREES, ORIGIN_Z, away, casa, cells as street_cells, clear_kinds, globe_lamp, posa, shops, take_props, tinta

A0, B0 = (9568.8, -13283.8), (9553.7, -13269.24)             # the foot of the porch, u from the viewer's right to the left
F0 = Frame(A0, B0)
L0 = 21.0
C = 10.45                                                 # the middle
FLOOR, CAP, TOP, ATTIC, TOWER = 368.85, 379.4, 381.8, 389.1, 398.2
ROSE, PALE, TRIM, GRANITE = (226, 196, 168), (232, 220, 202), (214, 202, 184), (196, 194, 186)
YELLOW, LEAD, CROSS, IRON = (250, 232, 188), (112, 120, 116), (140, 62, 44), (60, 54, 50)
PIETRAME = "mp_kit_pietrame"


def world(poly):
    return Polygon([F0.W(u, v, 0)[:2] for u, v in poly.exterior.coords])


def side(m, d, A, p, q):
    """A Front of its own along the frame points p->q of the church (the outside on the left), to be merged after drawing."""
    fr = Frame(tuple(F0.W(*p, 0)[:2]), tuple(F0.W(*q, 0)[:2]))
    a, b = kit.Mesh(fr), kit.Mesh(fr)
    return fc.Front(a, b, A, float(np.hypot(q[0] - p[0], q[1] - p[1])), 0, 0)


Vecchia = away("Vecchia", F0, box(-0.7, -7.35, 21.7, 1.35))


class Facciata(Extra):
    """Porch, attic, belfry."""
    F = F0

    def build(self, A, g):
        m, d = self.m, self.d
        f = fc.Front(m, d, A, L0, 364.0, TOWER)
        # ---- the podium with its floor, the steps at both flanks
        m.box(STONE, -0.35, L0 + 0.35, -6.6, 0.95, 363.2, FLOOR, GRANITE, 2.0)
        d.box(STONE, -0.45, L0 + 0.45, -6.6, 1.05, FLOOR - 0.22, FLOOR + 0.02, PALE, 2.0, skip=("-z",))
        d.box(STONE, -0.45, L0 + 0.45, -6.6, 1.08, 363.2, 366.6, (178, 176, 168), 2.0, skip=("-z",))
        for u, s in ((-0.35, -1), (L0 + 0.35, 1)):
            bk.steps(m, STONE, lambda i, u=u, s=s: box(*sorted((u, u + s * 0.3 * (i + 1)))[:1], -5.5, sorted((u, u + s * 0.3 * (i + 1)))[1], -1.6), 13, FLOOR - 0.16, 0.165, GRANITE, foot=1.6)
        # ---- the front wall with three arches, the flanks with one
        vo, vi = -0.75, -1.35
        arcs = [arch(C + s * 4.9, FLOOR, 3.5, 8.3, 15) for s in (-1, 0, 1)]
        self._arcade(f, box(0.6, FLOOR - 0.5, L0 - 0.6, CAP + 0.1), arcs, vo, vi, ROSE)
        for h in arcs:
            self._moulding(f, h, vo)
        flanks = [side(m, d, A, (0.0, -6.2), (0.0, vo)), side(m, d, A, (L0, vo), (L0, -6.2))]
        for q in flanks:
            h = arch(q.L / 2 + (0.1 if q is flanks[0] else -0.1), FLOOR, 3.1, 8.1, 15)
            self._arcade(q, box(0, FLOOR - 0.5, q.L, CAP + 0.1), [h], 0.0, -0.6, ROSE)
            self._moulding(q, h, 0.0)
            for u in (0.32, q.L - 0.32):                     # the pilasters at the corners of the flanks
                self._pilaster(q, u, 0.95, 0.0, 0.14)
        # ---- inside: back wall with its doors, ceiling
        f.plate(m, PLASTER, box(0.5, FLOOR - 0.5, L0 - 0.5, CAP), -6.0, kit.tint((158, 138, 114), kit.PLASTER_MEAN))
        m.face(PLASTER, (0.5, -6.0, 378.9), (L0 - 0.5, -6.0, 378.9), (L0 - 0.5, vi, 378.9), (0.5, vi, 378.9), (0, 0, -1), kit.tint((138, 116, 94), kit.PLASTER_MEAN))
        for u, w, h in ((C, 2.5, 4.6), (C - 5.6, 1.5, 3.0), (C + 5.6, 1.5, 3.0)):
            f.relief(fc.around(rect(u, FLOOR, w, h), 0.28), -6.0, -5.86, TRIM)
            d.box(STONE, u - w / 2 - 0.5, u + w / 2 + 0.5, -6.0, -5.6, FLOOR + h + 0.32, FLOOR + h + 0.55, TRIM, 2.0, skip=("-v",))
            d.picture("mp_kit_atlas", u, -6.0, FLOOR, w, h, "+v", A, "portone_ch", off=0.03)
        for k in (0, 1, 2, 3):
            f.relief(rect(C + (k - 1.5) * 4.9, FLOOR, 0.9, CAP - FLOOR), -6.0, -5.8, (172, 146, 122))
        # ---- columns, corner pilasters
        for k in (0, 1, 2, 3):
            self._column(C + (k - 1.5) * 4.9, -0.05)
        for u in (0.72, L0 - 0.72):
            self._pilaster(f, u, 1.3, vo - 0.2, 0.55)
        # ---- wooden crosses, railings
        for s, H, w in ((-1, 4.0, 2.3), (0, 5.4, 2.6), (1, 4.0, 2.3)):
            u, z = C + s * 4.9, FLOOR + (0.15 if s == 0 else 0.4)
            d.box(STONE, u - 0.17, u + 0.17, -1.12, -0.95, z, z + H, CROSS, 2.0)
            d.box(STONE, u - w / 2, u + w / 2, -1.14, -0.93, z + H * 0.72, z + H * 0.72 + 0.34, CROSS, 2.0)
            for zz in (0.5, 0.95):
                d.box(METAL, u - 1.75, u + 1.75, -0.72, -0.68, FLOOR + zz, FLOOR + zz + 0.035, IRON)
            for x in np.linspace(-1.7, 1.7, 5):
                d.box(METAL, u + x - 0.015, u + x + 0.015, -0.72, -0.68, FLOOR, FLOOR + 0.95, IRON)
        # ---- the entablature round three sides
        lay = [(CAP, 0.62, 0.0), (CAP + 0.62, 0.12, 0.1), (CAP + 0.74, 0.62, 0.03), (CAP + 1.36, 0.16, 0.22), (CAP + 1.72, 0.32, 0.85), (CAP + 2.04, 0.36, 1.05)]
        for z, h, o in lay:
            (m if o == 0.0 else d).box(STONE, -o, L0 + o, -6.6, 0.42 + o, z, z + h, PALE if o < 0.2 else TRIM, 2.0)
        m.box(STONE, 0.05, L0 - 0.05, -6.6, 0.4, CAP + 0.6, TOP, PALE, 2.0)
        for u in np.arange(0.2, L0, 0.62):
            d.box(STONE, u - 0.14, u + 0.14, 0.42, 1.12, CAP + 1.5, CAP + 1.74, TRIM, 2.0, skip=("-v",))
        for q in (side(m, d, A, (0.0, -6.2), (0.0, 0.42)), side(m, d, A, (L0, 0.42), (L0, -6.2))):
            for u in np.arange(0.3, q.L, 0.62):
                q.d.box(STONE, u - 0.14, u + 0.14, 0.0, 0.7, CAP + 1.5, CAP + 1.74, TRIM, 2.0, skip=("-v",))
            flanks.append(q)
        self._attic(f, A)
        flanks += self._tower(A)
        for q in flanks:
            bk.merge(m, q.m)
            bk.merge(d, q.d)

    def _arcade(self, f, body, arcs, vo, vi, col):
        """A thick wall with open arches, plastered on both sides."""
        c = kit.tint(col, kit.PLASTER_MEAN)
        w = body.difference(shapely.unary_union(arcs))
        f.plate(f.m, PLASTER, w, vo, c)
        for g in getattr(w, "geoms", [w]):
            for t in shapely.constrained_delaunay_triangles(g).geoms:
                P = np.array(t.exterior.coords)[:3]
                f.m.tri(PLASTER, [f.m.F.W(p[0], vi, p[1]) for p in P], (*(-f.m.F.N), 0), [(p[0] / 2, p[1] / 2) for p in P], c)
        for h in arcs:
            f.rim(f.m, PLASTER, h.exterior.coords, vi, vo, c, inward=True, skip_z=FLOOR + 0.05)

    def _moulding(self, f, h, v):
        a, b, c, t = h.bounds
        r = (c - a) / 2
        f.relief(fc.around(h, 0.24).intersection(box(a - 1, t - r, c + 1, t + 1)), v, v + 0.09, PALE)
        u = (a + c) / 2
        f.relief(Polygon([(u - 0.18, t - 0.05), (u + 0.18, t - 0.05), (u + 0.26, t + 0.5), (u - 0.26, t + 0.5)]), v, v + 0.2, PALE)
        for x in (a - 0.24, c + 0.24):
            f.relief(box(x - 0.24, b, x + 0.24, t - r - 0.35), v, v + 0.07, PALE)
            f.d.box(STONE, x - 0.3, x + 0.3, v, v + 0.16, t - r - 0.35, t - r, PALE, 2.0, skip=("-v",))

    def _pilaster(self, f, u, w, v, out):
        d, a, b = f.d, u - w / 2, u + w / 2
        d.box(STONE, a - 0.1, b + 0.1, v, v + out + 0.1, FLOOR, FLOOR + 1.0, PALE, 2.0, skip=("-v",))
        d.box(STONE, a, b, v, v + out, FLOOR + 1.0, CAP - 1.25, PALE, 2.0, skip=("-v",))
        for k in range(3):
            e = 0.02 + 0.09 * k
            d.box(STONE, a - e, b + e, v, v + out + e, CAP - 1.25 + 0.38 * k, CAP - 0.87 + 0.38 * k, PALE, 2.0, skip=("-v",))

    def _column(self, u, v):
        d, m = self.d, self.m
        m.box(STONE, u - 0.72, u + 0.72, v - 0.72, v + 0.72, FLOOR, FLOOR + 0.85, PALE, 2.0)
        bk.lathe(m, STONE, u, v, [(0.7, FLOOR + 0.85), (0.7, FLOOR + 1.0), (0.6, FLOOR + 1.12), (0.57, FLOOR + 4.2), (0.49, CAP - 1.25)], ROSE, 18)
        bk.lathe(d, STONE, u, v, [(0.54, CAP - 1.27), (0.54, CAP - 1.18), (0.5, CAP - 1.14)], PALE, 14)
        z = CAP - 1.15                                       # the Corinthian capital: two rings of leaves, volutes, a slab
        bk.lathe(d, STONE, u, v, [(0.5, z), (0.6, z + 0.3), (0.72, z + 0.42), (0.55, z + 0.44), (0.62, z + 0.72), (0.84, z + 0.88), (0.62, z + 0.9), (0.72, z + 1.02)], PALE, 16, fold=0.09)
        for su in (-1, 1):
            for sv in (-1, 1):
                d.blob(STONE, d.F.W(u + su * 0.58, v + sv * 0.58, z + 0.86), (0.17, 0.17, 0.17), PALE, np.random.default_rng(3), k=6)
        d.box(STONE, u - 0.78, u + 0.78, v - 0.78, v + 0.78, CAP - 0.14, CAP + 0.02, PALE, 2.0)

    def _attic(self, f, A):
        m, d = self.m, self.d
        a, b, v = C - 8.3, C + 8.3, -0.75
        m.box(STONE, a - 1.0, b + 1.0, -6.6, v + 0.45, TOP, TOP + 0.55, PALE, 2.0)
        m.box(STONE, a - 0.45, b + 0.45, -6.4, v + 0.25, TOP + 0.55, TOP + 1.25, PALE, 2.0)
        m.box(STONE, a, b, -6.3, v, TOP + 1.25, ATTIC, (226, 208, 184), 2.0)
        z0, z1 = TOP + 1.25, ATTIC - 1.15
        us = [C + s * k for s in (-1, 1) for k in (2.45, 7.55)]
        for u in us:                                         # pedestals, the figures that carry the cornice
            d.box(STONE, u - 0.62, u + 0.62, v, v + 0.55, TOP + 0.55, z0 + 0.95, PALE, 2.0, skip=("-v",))
            d.box(STONE, u - 0.5, u + 0.5, v, v + 0.12, z0 + 0.95, z1, PALE, 2.0, skip=("-v",))
            bk.lathe(d, STONE, u, v + 0.3, [(0.2, z0 + 0.95), (0.27, z0 + 2.2), (0.3, z0 + 2.6)], PALE, 8, 0.8)
            d.blob(STONE, d.F.W(u, v + 0.32, z0 + 3.0), (0.42, 0.3, 0.5), PALE, np.random.default_rng(5), k=7)
            d.blob(STONE, d.F.W(u, v + 0.42, z0 + 3.62), (0.2, 0.2, 0.25), PALE, np.random.default_rng(6), k=6)
            for s in (-1, 1):
                d.tube(STONE, [d.F.W(u + s * 0.3, v + 0.34, z0 + 3.2), d.F.W(u + s * 0.52, v + 0.4, z0 + 3.6), d.F.W(u + s * 0.2, v + 0.4, z0 + 4.0)], 0.1, PALE, k=5)
        for z, h, o in ((z1, 0.3, 0.12), (z1 + 0.3, 0.35, 0.05), (z1 + 0.65, 0.2, 0.4), (z1 + 0.85, 0.3, 0.6)):
            d.box(STONE, a - o, b + o, -6.3 - o, v + o, z, z + h, TRIM, 2.0)
            for u in us:
                d.box(STONE, u - 0.62 - o, u + 0.62 + o, v, v + 0.5 + o, z, z + h, TRIM, 2.0, skip=("-v",))
        d.box(METAL, a - 0.62, b + 0.62, -6.95, v + 0.62, ATTIC, ATTIC + 0.05, LEAD, 2.0)
        for s in (-1, 1):                                    # the two reliefs
            q = rect(C + s * 5.0, z0 + 1.15, 2.9, 2.75)
            f.relief(fc.around(q, 0.2, foot=True), v, v + 0.12, TRIM)
            f.plate(d, STONE, q, v + 0.02, (190, 172, 150))
            rng = np.random.default_rng(20 + s)
            for k in range(7):
                x, h = C + s * 5.0 - 1.15 + 0.38 * k, rng.uniform(0.9, 1.5)
                bk.lathe(d, STONE, x, v + 0.03, [(0.2, z0 + 1.2), (0.13, z0 + 1.2 + h * 0.75), (0.05, z0 + 1.2 + h * 0.8), (0.11, z0 + 1.2 + h * 0.9), (0.0, z0 + 1.2 + h)], PALE, 6, 0.6)
        q = rect(C, z0 + 1.0, 3.1, 3.1)
        f.relief(fc.around(q, 0.2, foot=True), v, v + 0.14, TRIM)
        d.picture("mp_kit_atlas", C, v, z0 + 1.0, 3.1, 3.1, "+v", A, "orologio", off=0.06)

    def _tower(self, A):
        """The belfry: four faces with an open arch, the bell, urns, a many-sided lantern with a grey dome and the cross."""
        m, d = self.m, self.d
        h, v0 = 3.1, -0.9
        P = [(C - h, v0 - 2 * h), (C - h, v0), (C + h, v0), (C + h, v0 - 2 * h)]
        z0, za, zt = ATTIC, ATTIC + 1.9, TOWER - 0.95
        out = []
        for i in range(4):
            q = side(m, d, A, P[i], P[(i + 1) % 4])
            hole = arch(h, za, 2.35, 5.1, 11)
            self_c = kit.tint((228, 212, 190), kit.PLASTER_MEAN)
            w = box(0, z0, 2 * h, TOWER).difference(hole)
            for v, s in ((0.0, 1), (-0.7, -1)):
                for t in shapely.constrained_delaunay_triangles(w).geoms:
                    T = np.array(t.exterior.coords)[:3]
                    q.m.tri(PLASTER, [q.m.F.W(p[0], v, p[1]) for p in T], (*(q.m.F.N * s), 0), [(p[0] / 2, p[1] / 2) for p in T], self_c)
            q.rim(q.m, PLASTER, hole.exterior.coords, -0.7, 0.0, self_c, inward=True)
            q.relief(fc.around(hole, 0.22), 0.0, 0.1, TRIM)
            for u in (0.55, 2 * h - 0.55):
                q.relief(rect(u, za + 0.1, 0.85, zt - za - 0.1), 0.0, 0.16, PALE)
                q.d.box(STONE, u - 0.62, u + 0.62, 0.0, 0.42, z0, za - 0.35, PALE, 2.0, skip=("-v",))
                q.d.box(STONE, u - 0.72, u + 0.72, 0.0, 0.52, za - 0.35, za - 0.12, TRIM, 2.0, skip=("-v",))
            q.band(za - 0.12, 0.22, 0.2, TRIM, 0, 2 * h, 0.0)
            bk.baluster_row(q.d, h - 1.15, h + 1.15, za + 0.02, 1.0, -0.16, PALE, step=0.32)
            out.append(q)
        m.poly_flat(STONE, [(C - h, v0), (C + h, v0), (C + h, v0 - 2 * h), (C - h, v0 - 2 * h)], za, True, GRANITE, 2.0)
        for z, t, o in ((zt, 0.25, 0.15), (zt + 0.25, 0.3, 0.05), (zt + 0.55, 0.18, 0.4), (zt + 0.73, 0.22, 0.62)):
            d.box(STONE, C - h - o, C + h + o, v0 - 2 * h - o, v0 + o, z, z + t, TRIM, 2.0)
        cv = v0 - h
        bk.lathe(d, METAL, C, cv, [(0.88, za + 1.35), (0.82, za + 1.6), (0.55, za + 2.3), (0.45, za + 2.75), (0.2, za + 2.95), (0.0, za + 3.0)], (92, 84, 66), 14)
        d.box(METAL, C - 1.6, C + 1.6, cv - 0.1, cv + 0.1, za + 3.0, za + 3.25, IRON)
        for su in (-1, 1):
            for sv in (-1, 1):
                bk.lathe(d, STONE, C + su * (h - 0.1), cv + sv * (h - 0.1), [(0.24, TOWER), (0.16, TOWER + 0.35), (0.3, TOWER + 0.75), (0.1, TOWER + 1.15), (0.06, TOWER + 1.9), (0.0, TOWER + 2.0)], (150, 146, 136), 7)
        n, r = 8, 2.35
        a = np.arange(n) * 2 * math.pi / n + math.pi / n
        ring = np.c_[C + r * np.cos(a), cv + r * np.sin(a)]
        m.prism(PLASTER, ring, TOWER, 401.6, kit.tint((228, 212, 190), kit.PLASTER_MEAN), 2.0)
        for z, t, k in ((TOWER, 0.35, 1.08), (401.2, 0.25, 1.06), (401.45, 0.2, 1.16)):
            d.prism(STONE, np.c_[C, cv] + (ring - np.c_[C, cv]) * k, z, z + t, TRIM, 2.0, bottom=True)
        for i in range(4):                                   # round windows on the four sides that look out squarely
            t = i * math.pi / 2
            e = np.array([math.cos(t), math.sin(t)])
            c = np.array([C, cv]) + e * r * math.cos(math.pi / n)
            q = side(m, d, A, c + np.array([e[1], -e[0]]) * -0.8, c + np.array([e[1], -e[0]]) * 0.8)
            if (q.d.F.N @ (e[0] * F0.T + e[1] * F0.N)) < 0:
                q = side(m, d, A, c + np.array([e[1], -e[0]]) * 0.8, c - np.array([e[1], -e[0]]) * 0.8)
            o = shapely.Point(0.8, 399.85).buffer(0.48, quad_segs=4)
            q.plate(q.d, STONE, o, 0.04, (40, 38, 36))
            q.relief(shapely.Point(0.8, 399.85).buffer(0.66, quad_segs=4).difference(o), 0.0, 0.1, TRIM)
            out.append(q)
        bk.lathe(d, METAL, C, cv, [(2.5, 401.65), (2.35, 402.3), (1.95, 403.1), (1.3, 403.8), (0.5, 404.2), (0.0, 404.3)], LEAD, 8)
        d.blob(METAL, d.F.W(C, cv, 404.5), (0.22, 0.22, 0.24), (150, 140, 100), np.random.default_rng(2), k=6)
        d.box(METAL, C - 0.05, C + 0.05, cv - 0.05, cv + 0.05, 404.4, 407.0, IRON)
        d.box(METAL, C - 0.6, C + 0.6, cv - 0.04, cv + 0.04, 406.1, 406.2, IRON)
        return out


# ------------------------------------------------------------------ the body
class Cappelle(bk.Reskin):
    """The two side chapels: pale yellow plaster."""
    F, poly = F0, world(box(-8.4, -16.05, 29.4, -6.6))
    MAT, TILE = PLASTER, 2.0
    DROP = bk.Reskin.DROP + ("bld_landmark", "bld_landmark_lit", "mp_house_copper")

    @classmethod
    def takes(cls, c, mat):
        return super().takes(c, mat) & (c[:, 2] < 379.9)

    def colour(self, c):
        out = np.tile(np.array(kit.tint(YELLOW, kit.PLASTER_MEAN), float), (len(c), 1))
        return out

    def dress(self, A):
        """A door under a cornice and a lunette in the front, pilasters, the stone foot and the cornice; round the outer corner too."""
        for p, q, door in (((-6.35, -7.0), (0.0, -7.0), True), ((21.0, -7.0), (27.35, -7.0), True), ((-6.4, -16.0), (-6.35, -7.0), False), ((27.35, -7.0), (27.4, -16.0), False)):
            f = side(self.m, self.d, A, p, q)
            d, L, c = f.d, f.L, f.L / 2
            G = 366.2
            if not door:                                     # the survey's wall of the nave runs on along the foot of the flank
                f.plate(f.m, PLASTER, box(0, 363.5, L, 379.0).difference(fc.lunette(c, 373.8, 1.9)), 0.1, kit.tint(YELLOW, kit.PLASTER_MEAN))
            for u in (0.5, L - 0.5):
                f.relief(rect(u, G - 2, 0.8, 379.0 - G + 2), 0.0, 0.14, (246, 230, 172))
            d.box(STONE, 0, L, 0.0, 0.18, 363.5, G + 1.15, GRANITE, 2.0, skip=("-v",))
            for z, h, o in ((375.0, 0.18, 0.1), (378.6, 0.3, 0.2), (378.9, 0.3, 0.45), (379.2, 0.2, 0.62)):
                d.box(STONE, -o if door else 0, L + o if door else L, 0.0, o, z, z + h, (240, 226, 172), 2.0, skip=("-v",))
            lun = fc.lunette(c, 376.0 - 2.2, 1.75) if door else fc.lunette(c, 373.8, 1.9)
            f.relief(lun.buffer(0.22, join_style="mitre").difference(lun), 0.0, 0.1, (240, 226, 172))
            f.plate(d, STONE, lun, 0.03, (58, 70, 80))
            for k in range(1, 6):
                t = math.pi * k / 6
                a, b, cc, _ = lun.bounds
                r, o = (cc - a) / 2, np.array([(a + cc) / 2, b])
                e = np.array([math.cos(t), math.sin(t)])
                f.relief(shapely.LineString([o, o + e * r * 0.97]).buffer(0.035), 0.03, 0.06, (120, 116, 104))
            if door:
                z = G + 0.5
                f.relief(fc.around(rect(c, z, 1.5, 3.1), 0.26), 0.0, 0.2, TRIM)
                d.box(STONE, c - 1.25, c + 1.25, 0.0, 0.5, z + 3.62, z + 3.85, TRIM, 2.0, skip=("-v",))
                d.picture("mp_kit_atlas", c, 0.0, z, 1.5, 3.1, "+v", A, "portone_ch", off=0.12)
                bk.steps(f.m, STONE, lambda i, c=c: box(c - 1.3 - 0.3 * i, 0.0, c + 1.3 + 0.3 * i, 0.5 + 0.3 * i), 4, z, 0.17, GRANITE, foot=1.4)
            bk.merge(self.m, f.m)
            bk.merge(self.d, f.d)


class Corpo(bk.Reskin):
    """Nave, arms, drum and apse in rough stone with the holes of the old scaffolding."""
    F, poly = F0, world(box(-8.6, -53.5, 29.6, -6.6))
    MAT, TILE, COL = PIETRAME, 4.0, (232, 208, 176)
    DROP = Cappelle.DROP

    @classmethod
    def takes(cls, c, mat):
        return super().takes(c, mat) & ~Cappelle.takes(c, mat)

    def dress(self, A):
        rng = np.random.default_rng(1863)
        for tri in self.parts:
            for t in tri:
                n = np.cross(t[1] - t[0], t[2] - t[0])
                s = float(np.linalg.norm(n))
                if s < 8.0 or abs(n[2]) > 0.2 * s:
                    continue
                n = n / s
                h = np.array([-n[1], n[0], 0.0])
                for _ in range(int(s / 2 / 9.0)):
                    a, b = rng.uniform(0.06, 0.94, 2)
                    if a + b > 0.96:
                        continue
                    p = t[0] + (t[1] - t[0]) * a + (t[2] - t[0]) * b
                    p[2] = math.floor(p[2] / 1.7) * 1.7 + 0.3
                    p = p + n * 0.025
                    q = [p - h * 0.09, p + h * 0.09, p + h * 0.09 + (0, 0, 0.2), p - h * 0.09 + (0, 0, 0.2)]
                    self.d.quad(STONE, [tuple(x) for x in q], tuple(n), [(0, 0), (0.1, 0), (0.1, 0.1), (0, 0.1)], (44, 38, 32))


# ------------------------------------------------------------------ the hill
STAIR = box(C - 4.0, 6.6, C + 4.0, 21.0)
HILL = Polygon([(-14.0, 1.0), (31.0, 1.0), (31.0, 10.0), (27.5, 18.5), (24.5, 27.3), (-6.0, 27.3), (-10.0, 20.0), (-14.0, 13.0)])
Sentieri = posa("Sentieri")


class Scalinata(Extra):
    """Two flights of granite steps with a landing where the path crosses, low piers beside them."""
    F = F0

    def build(self, A, g):
        m, d = self.m, self.d
        W, n, rise, run = 3.75, 16, 0.165, 0.3
        for v0, z0 in ((8.0, 364.95), (17.0, 362.2)):
            bk.steps(m, STONE, lambda i, v0=v0: box(C - W, 7.0 if v0 < 9 else 12.6, C + W, v0 + run * i), n + 1, z0, rise, (206, 204, 196), foot=2.6)
            for s in (-1, 1):                                # four blocks a side, each lower than the one above
                for k in range(4):
                    a, b = v0 - 0.5 + 1.45 * k, v0 - 0.5 + 1.45 * (k + 1)
                    z = z0 - rise * (a - v0 + 0.5) / run + 0.55
                    u = C + s * (W + 0.22)
                    m.box(STONE, u - 0.24, u + 0.24, a, b, z - 3.4, z, GRANITE, 2.0)
                    d.box(STONE, u - 0.3, u + 0.3, a - 0.05, b + 0.05, z, z + 0.12, PALE, 2.0)


STATIONS = [(1.5, 11.6, 0), (-3.5, 8.6, 1), (-7.5, 4.4, 2), (19.4, 11.8, 2), (23.6, 8.4, 0), (4.0, 18.8, 1), (17.5, 18.9, 0)]
LAMPS = [(5.6, 7.2), (15.3, 7.2), (5.2, 16.2), (15.7, 16.2), (-5.0, 13.2), (24.5, 13.0)]
PALMS = [(20.6, 13.2), (17.0, 10.4), (3.6, 10.2), (0.2, 9.0), (-2.8, 18.0), (0.4, 19.0), (22.4, 18.6), (-1.6, 16.8)]


class Colle(Extra):
    """The stations of the cross, the white lamps and the flower garden under the porch."""
    F = F0

    def build(self, A, g):
        m, d, rng = self.m, self.d, np.random.default_rng(14)
        G = lambda u, v: g(*F0.W(u, v, 0)[:2])
        white = (238, 232, 218)
        for u, v, k in STATIONS:
            z = G(u, v)
            m.box(STONE, u - 0.95, u + 0.95, v - 0.4, v + 0.4, z - 0.6, z + 0.35, white, 2.0)
            m.box(STONE, u - 0.8, u + 0.8, v - 0.32, v + 0.32, z + 0.35, z + 3.0, white, 2.0)
            d.box(STONE, u - 0.95, u + 0.95, v - 0.45, v + 0.45, z + 2.9, z + 3.06, white, 2.0)
            d.box(STONE, u - 0.88, u + 0.88, v - 0.38, v + 0.38, z + 1.05, z + 1.17, white, 2.0)
            f = fc.Front(m, d, A, 1, 0, 0)
            f.relief(Polygon([(u - 0.8, z + 3.06), (u + 0.8, z + 3.06), (u + 0.35, z + 3.42), (u, z + 3.52), (u - 0.35, z + 3.42)]), v - 0.3, v + 0.36, white)
            q = arch(u, z + 1.28, 1.02, 1.5, 9)
            f.relief(fc.around(q, 0.1, foot=True), v + 0.32, v + 0.38, (214, 204, 186))
            for w in (v + 0.33,):
                P = np.array(q.exterior.coords)[:-1]
                x0, y0, x1, y1 = A.cells[f"stazione{k}"]
                a, b, c, t = q.bounds
                for tr in shapely.constrained_delaunay_triangles(Polygon(P)).geoms:
                    T = np.array(tr.exterior.coords)[:3]
                    d.tri("mp_kit_atlas", [d.F.W(p[0], w + 0.01, p[1]) for p in T], (*d.F.N, 0), [(x1 - (p[0] - a) / (c - a) * (x1 - x0), y0 + (p[1] - b) / (t - b) * (y1 - y0)) for p in T], (255, 255, 255))
            for e in ((0.035, 0.35), (0.16, 0.035)):
                d.box(METAL, u - e[0], u + e[0], v - 0.03, v + 0.03, z + 3.72 - e[1] / 2, z + 3.72 + e[1] / 2, IRON)
        for u, v in LAMPS:
            globe_lamp(d, m, u, v, G(u, v))
        for _ in range(120):                                 # broom and lavender between the stones below the porch
            u, v = rng.uniform(-0.5, 21.5), rng.uniform(1.5, 4.0)
            z = G(u, v)
            c = ((196, 176, 40), (92, 116, 56), (74, 100, 50), (112, 92, 138), (106, 126, 74))[int(rng.choice(5, p=(0.24, 0.26, 0.2, 0.1, 0.2)))]
            d.blob(STONE, F0.W(u, v, z + 0.12), (rng.uniform(0.25, 0.5), rng.uniform(0.25, 0.45), rng.uniform(0.2, 0.4)), c, rng, k=6)


# ------------------------------------------------------------------ the medieval tower
TA = [(9532.47, -13278.94), (9537.93, -13280.97), (9535.9, -13286.32), (9530.44, -13284.29)]


class Torre(bk.Reskin):
    """The stump of the medieval tower: field stone from the foot to the broken top; the bells and the clock the level gave it go."""
    F = Frame(TA[2], TA[3])                                  # the side towards the square
    poly = Polygon(TA).buffer(0.6, join_style="mitre")
    MAT, TILE, COL = PIETRAME, 4.0, (176, 174, 166)
    DROP = Cappelle.DROP + ("mp_coping", "bld_roof_metal", "bld_roof_flat", "bld_ashlar")

    def dress(self, A):
        L, rng = 5.83, np.random.default_rng(1200)
        P = np.array([(0, 0), (L, 0), (L, -5.73), (0, -5.73)])
        top = 371.6
        self.m.poly_flat(PIETRAME, P, top, True, (150, 148, 138), 4.0)
        for a, b in zip(P, np.roll(P, -1, 0)):               # the uneven last courses
            k = 9
            for i in range(k):
                p, q = a + (b - a) * i / k, a + (b - a) * (i + 1) / k
                c = (p + q) / 2
                inn = (np.array([L / 2, -5.73 / 2]) - c)
                inn = inn / np.hypot(*inn) * 0.9
                h = rng.uniform(0.05, 0.75)
                self.d.prism(PIETRAME, Polygon([p, q, q + inn, p + inn]).convex_hull.exterior.coords[:-1], top - 0.05, top + h, self.COL, 4.0)
        for u, z, w, h in ((3.7, 365.6, 0.5, 0.9), (2.0, 360.6, 0.95, 1.9)):
            f = fc.Front(self.m, self.d, A, L, 0, 0)
            f.relief(fc.around(rect(u, z, w, h), 0.16, foot=True), 0.0, 0.06, (150, 148, 140))
            f.plate(self.d, STONE, rect(u, z, w, h), 0.03, (34, 32, 30))


# ------------------------------------------------------------------ the houses beside the hill
GREY, ORANGE_H, VILLA = (226, 222, 206), (238, 160, 92), (244, 208, 128)
W2 = Row(1.0, 1.05, 0.58, 0.2, frame=0.1, cell="f_media")


def _grigia(axes, door=None):
    def low(f, z):
        holes = [(rect(f.x(s), f.G + 1.1, 1.0, 1.35), "f_scura") for s in axes if s != door]
        if door is not None:
            holes.append((arch(f.x(door), f.G, 1.25, 2.6), "porta"))
        f.wall(f.z0, z, (176, 184, 184), PLASTER, holes)
        for h, _ in holes:
            f.relief(fc.around(h, 0.13), DEPTH - 0.01, DEPTH + 0.04, (200, 204, 200))
    return casa([W2, W2._replace(up=0.24, k=0.52), Row(0.55, 0.9, 0.42, 0.25, frame=0.08, cell="f_scura")], axes, GREY, (236, 234, 224), low, high=3.6, shut="g_grigio", edge=(104, 82, 70), base=None)


def _arancione(f):
    n = max(2, int(round(f.L / 3.6)))
    ax = even(n)
    casa([W2, W2, Row(0.7, 1.0, 0.5, 0.22, frame=0.08, cell="f_media")], ax, ORANGE_H, (246, 214, 170),
         shops(ORANGE_H, [(s, 1.05, 1.5, "f_media", "rect", 1.0) for s in ax if s != ax[n // 2]] + [(ax[n // 2], 1.2, 2.4, "porta")], ring=(236, 200, 150)), high=3.7, shut="g_verdino", edge=(110, 76, 58))(f)


def _villa(axes, porch=False):
    def draw(f):
        G, T, d = f.G, f.z1, f.d
        z = G + 4.3
        c = f.L / 2
        if porch:
            f.wall(f.z0, z, VILLA, PLASTER, [(rect(c, G, 1.5, 2.9), "portone"), (rect(c - 1.9, G + 0.9, 0.9, 1.9), "f_media"), (rect(c + 1.9, G + 0.9, 0.9, 1.9), "f_media")])
        else:
            f.wall(f.z0, z, VILLA, PLASTER, [(rect(f.x(s), G + 0.9, 1.1, 2.0), "f_media") for s in axes])
        floors(f, z, T - 0.4, axes, [Row(1.0, 1.05, 0.6, 0.14, cell="f_rolle", frame=0.16, hat="flat"), Row(0.85, 1.05, 0.56, 0.2, cell="f_rolle", frame=0.16)], VILLA, (250, 232, 184))
        f.wall(T - 0.4, T, VILLA)
        f.d.box(STONE, 0, f.L, DEPTH, DEPTH + 0.07, f.z0, G + 0.75, GRANITE, 2.0, skip=("-v",))
        f.band(z - 0.1, 0.28, 0.14, (250, 232, 184))
        f.cornice(T - 0.4, 0.4, 0.45, (250, 232, 184), dentil=0.5)
        eaves(f, T, 0.7, 0.1, (124, 84, 64))
        if porch:                                            # the terrace on its four columns
            f.m.box(STONE, 0, f.L, DEPTH, DEPTH + 2.2, z - 0.45, z, (246, 226, 172), 2.0)
            f.m.box(STONE, 0, f.L, DEPTH, DEPTH + 2.4, G - 1.6, G, GRANITE, 2.0)
            for i in range(4):
                bk.lathe(f.m, STONE, 0.35 + (f.L - 0.7) * i / 3, DEPTH + 1.9, [(0.26, G), (0.24, G + 0.15), (0.2, G + 0.25), (0.17, z - 0.8), (0.26, z - 0.5), (0.26, z - 0.44)], PALE, 10)
            bk.baluster_row(d, 0.0, f.L, z, 0.95, DEPTH + 2.05, PALE, step=0.3, piers=1.8)
    return draw


G_RING = [(9568.83, -13311.4), (9563.15, -13305.98), (9572.5, -13296.87), (9583.1, -13306.82), (9578.75, -13311.4), (9573.19, -13306.08)]
GRIGIA = corners("Grigia", G_RING[:3], 357.0, 373.2, [_grigia([0.2, 0.5, 0.8]), _grigia([0.12, 0.34, 0.66, 0.88], 0.34)], back=0.9)
ARANCIONE = corners("Arancione", [(9571.45, -13324.36), (9556.4, -13315.55), (9564.46, -13309.27)], 352.6, 367.6, [_arancione, _arancione], back=0.9)
VILLE = [*corners("Villa", [(9540.45, -13265.25), (9533.7, -13272.75), (9529.62, -13268.88)], 357.6, 372.7, [_villa([0.2, 0.5, 0.8]), _villa([0.3, 0.7])], back=0.9),
         house("VillaPortico", (9530.94, -13267.51), (9526.99, -13263.74), 357.6, 372.6, _villa([0.2, 0.5, 0.8], True), back=0.8),
         house("VillaSinistra", (9525.7, -13265.12), (9521.57, -13261.17), 357.6, 372.7, _villa([0.3, 0.7]), back=0.8),
         house("VillaOvest", (9521.54, -13261.31), (9523.14, -13249.8), 357.6, 372.8, _villa(even(4)), back=0.8)]
V_RING = [(9540.45, -13265.25), (9533.7, -13272.75), (9521.5, -13261.2), (9523.1, -13249.8), (9533.2, -13250.2), (9532.4, -13257.4)]
A_RING = [(9571.45, -13324.36), (9556.4, -13315.55), (9564.46, -13309.27), (9578.6, -13319.2), (9573.2, -13326.6)]
TINTE = [tinta("GrigiaDietro", G_RING, GREY, GRIGIA), tinta("ArancioneDietro", A_RING, ORANGE_H, ARANCIONE), tinta("VillaDietro", V_RING, VILLA, VILLE)]
FACADES = [*GRIGIA, *ARANCIONE, *VILLE]
BUILDINGS = [Vecchia, Facciata, Cappelle, Corpo, Torre, Sentieri, Scalinata, Colle, *FACADES, *TINTE]


# ------------------------------------------------------------------ pictures
def clock(n=330):
    im = Image.new("RGBA", (n, n), (242, 240, 232, 255))
    d = ImageDraw.Draw(im)
    c, ink = n / 2, (36, 40, 62, 255)
    d.ellipse([10, 10, n - 11, n - 11], outline=ink, width=4)
    for i, s in enumerate(("XII", "I", "II", "III", "IIII", "V", "VI", "VII", "VIII", "IX", "X", "XI")):
        a = math.radians(30 * i - 90)
        t = kit.letters(s, 60, 34, (0, 0, 0, 0), ink, kit.SERIF, 30)
        t = t.rotate(-30 * i, expand=True, resample=Image.BICUBIC)
        im.alpha_composite(t, (int(c + 126 * math.cos(a) - t.width / 2), int(c + 126 * math.sin(a) - t.height / 2)))
    for i in range(60):
        a = math.radians(6 * i)
        d.line([(c + 100 * math.cos(a), c + 100 * math.sin(a)), (c + (92 if i % 5 else 86) * math.cos(a), c + (92 if i % 5 else 86) * math.sin(a))], fill=ink, width=3)
    for a, r, w in ((math.radians(-28), 116, 9), (math.radians(62), 74, 13)):
        d.line([(c - 24 * math.cos(a), c - 24 * math.sin(a)), (c + r * math.cos(a), c + r * math.sin(a))], fill=(20, 20, 22, 255), width=w)
    d.ellipse([c - 11, c - 11, c + 11, c + 11], fill=(20, 20, 22, 255))
    return im


def station(rng, k, w=150, h=220):
    from mendrisio_case import painted_cloth
    im = painted_cloth(w * 2, h * 2, rng, k).resize((w, h), Image.LANCZOS).convert("RGB")
    a = np.asarray(im, float) * np.array([0.62, 0.52, 0.62])
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA")


def cells(A, rng):
    street_cells(A, rng)
    A.put("orologio", clock())
    A.put("portone_ch", fc.panel_door(200, 340, (74, 46, 36)))
    for k in range(3):
        A.put(f"stazione{k}", station(rng, k))


def textures():
    rng = np.random.default_rng(1875)
    return shared_textures(rng), atlas(rng, cells)


def chiesa_step(root, report=None):
    group = "mendrisio_chiesa"
    fresh = not bk.has(root, group)
    if fresh:
        bk.take_ground(root, world(STAIR), (), wear=("mp_road_wall", "mp_hard_asphalt"))
        Sentieri.parts = bk.take_ground(root, world(HILL), ("mp_hard_asphalt",), wear=("mp_wear_",))
        front = [world(box(-5.0, -7.0, 26.0, 1.2)), world(STAIR.buffer(0.4)), *[world(shapely.Point(u, v).buffer(1.2)) for u, v, _ in STATIONS]]
        take_props(root, world(box(-4.0, 0.0, 25.0, 26.0)))
        bk.clear_plants(root, front)
        clear_kinds(root, world(HILL.buffer(2.0)), HILL_TREES)
    r = bk.step(group, BUILDINGS, textures, root, report, origin_z=ORIGIN_Z, near=60.0, mats=materials)
    if fresh:
        spots = [(*map(float, F0.W(u, v, 0)[:2]), -0.1) for u, v in PALMS]
        bk.plant(root, spots, "italy_palm_1_short", 0.6)
    return r
