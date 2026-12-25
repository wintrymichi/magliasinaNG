"""The Collegiata dei Santi Pietro e Stefano at Bellinzona by hand from free photos (2026-12-26).

Photos (draft release foto-bellinzona-centro, never in git; docs/bellinzona_foto.md): above all "Collegiata Bellinzona"
146115190 (frontal, the sizes come from it), 181921770 and 134581426 on Wikimedia Commons. Nothing of them is a texture.

From the photos: a front of pale Castione stone in two orders and an attic, cornices with lead on top that break forward
over four broad pilasters, the rose window with twelve spokes, the main door between columns under a broken pediment with
two angels and a saint, side doors and windows with little pediments, two saints in niches, scrolls beside the attic, a gable
with a festoon and five statues against the sky; before it a flight of granite steps that widens towards the square between
two terraces with turned balusters. The body of the church is grey stone: the survey's walls, written again (bellinzona_kit.Reskin).
"""
import math
import numpy as np
import shapely
from shapely.affinity import rotate
from shapely.geometry import Polygon, box
from PIL import Image, ImageDraw
import case_kit as kit
import facciate as fc
import bellinzona_kit as bk
from bellinzona_kit import ASHLAR, ASHLAR_TILE
from case_kit import Frame
from facciate import DEPTH, STONE, arch, rect
from lugano_riva import Extra

A0, B0 = (11518.8, 22450.5), (11531.75, 22473.4)
CHURCH = Polygon([(11518.2, 22450.4), (11531.7, 22473.8), (11558.7, 22458.6), (11567.3, 22454.1), (11574.4, 22449.7), (11571.0, 22442.9),
                  (11573.2, 22442.4), (11577.3, 22436.4), (11573.0, 22429.3), (11562.8, 22425.0), (11555.0, 22429.2), (11545.0, 22435.1)])
FLOOR = 232.28           # m: the terrace before the doors, over the level's own terrace walls (232.2)
FOOT = 227.4             # m: under the ground on every side
PALE, OCHRE, TRIM = (236, 230, 214), (238, 218, 184), (226, 216, 196)
LEAD, SAINT, GRANITE = (110, 108, 106), (218, 214, 204), (170, 168, 162)
WHITE = (228, 226, 220)


def facade(f):
    d, c = f.d, f.L / 2
    U = lambda s: c - s                                      # s: metres to the viewer's right of the middle
    tile = ASHLAR_TILE
    # ---- the wall: up to the first cornice, and what stands on it, in one outline each
    door = rect(c, 233.05, 2.65, 4.75)
    sdoors = [rect(U(s), 233.1, 1.2, 2.1) for s in (-8.5, 8.5)]
    wins = [rect(U(s), 237.8, 1.25, 2.5) for s in (-8.55, 8.55)]
    low = [(door, "portale"), *[(h, "porticina") for h in sdoors], *[(h, "grata") for h in wins]]
    bk.outline_wall(f, box(0, FOOT, f.L, 244.2), low, PALE, ASHLAR, tile=tile)
    rose = shapely.Point(c, 247.45).buffer(1.9, quad_segs=10)
    niches = [arch(U(s), 245.75, 1.15, 2.75) for s in (-8.55, 8.55)]
    k = np.linspace(0, math.pi / 2, 9)
    scroll = [(6.15 + 5.2 * (1 - math.sin(t)), 250.6 + 5.4 * (1 - math.cos(t))) for t in k]
    right = [(f.L / 2, 244.2), (f.L / 2, 250.6), (11.35, 250.6), *scroll[1:], (6.15, 256.1)]
    top = Polygon([(c + s, z) for s, z in right] + [(c, 259.55)] + [(c - s, z) for s, z in right[::-1]])
    bk.outline_wall(f, top, [(rose, "rosone"), *[(n, None) for n in niches]], OCHRE, ASHLAR, back=-0.75, tile=tile, top=249.5)
    # ---- pilasters through both orders, their feet and the attic's
    P_IN, P_OUT, dv = 5.2, 12.1, 0.28
    pil = [(U(s), w) for s, w in ((-P_OUT, 1.9), (-P_IN, 1.75), (P_IN, 1.75), (P_OUT, 1.9))]
    for u, w in pil:
        a, b = max(u - w / 2, -0.02), min(u + w / 2, f.L + 0.02)
        for z0, z1, col in ((FLOOR - 1, 243.0, PALE), (244.9, 250.0, OCHRE)):
            f.relief(box(a, z0, b, z1), DEPTH, DEPTH + dv, col, ASHLAR, f.m, tile)
        d.box(STONE, a - 0.12, b + 0.12, DEPTH, DEPTH + dv + 0.12, FLOOR - 1, 233.3, TRIM, 2.0, skip=("-v",))
        d.box(STONE, a - 0.06, b + 0.06, DEPTH, DEPTH + dv + 0.06, 233.3, 233.75, TRIM, 2.0, skip=("-v", "-z"))
    f.band(FLOOR - 1, 233.15 - FLOOR + 1, 0.1, TRIM, 0, c - 1.9)
    f.band(FLOOR - 1, 233.15 - FLOOR + 1, 0.1, TRIM, c + 1.9, f.L)
    for u, w in pil[1:3]:
        f.relief(box(u - w / 2, 250.6, u + w / 2, 255.4), DEPTH, DEPTH + dv, OCHRE, ASHLAR, f.m, tile)
    # ---- the cornices
    for z, h, out in ((242.65, 0.35, 0.12), (243.8, 1.05, 0.62), (249.75, 0.85, 0.52)):
        bk.breaking_cornice(f, z, h, out, TRIM, 0, f.L, pil, dv, lead=LEAD if out > 0.2 else None)
    bk.breaking_cornice(f, 255.35, 0.85, 0.5, TRIM, c - 6.15, c + 6.15, pil[1:3], dv, lead=LEAD)
    for s in (-1, 1):                                        # the raking cornice of the gable, a lead sheet on it
        p0, p1 = np.array([c + s * 6.55, 256.2]), np.array([c, 259.75])
        n = np.array([-(p1 - p0)[1], (p1 - p0)[0]]) / np.hypot(*(p1 - p0))
        n = n if n[1] > 0 else -n
        for lo, hi, out, col, mat in ((-0.55, -0.2, 0.22, TRIM, STONE), (-0.2, 0.06, 0.5, TRIM, STONE), (0.06, 0.12, 0.54, LEAD, "mp_kit_metal")):
            q = Polygon([p0 + n * lo, p1 + n * lo, p1 + n * hi, p0 + n * hi])
            q = q.intersection(box(c, 250, c + s * 9, 262) if s > 0 else box(c - 9, 250, c, 262))
            f.relief(q, 0.0, DEPTH + out, col, mat)
        # the edge of the scroll and its rosette
        line = shapely.LineString([(c + s * a, z) for a, z in scroll])
        f.relief(line.buffer(0.13, cap_style="flat"), -0.6, DEPTH + 0.2, TRIM)
        o = shapely.Point(c + s * 7.35, 251.5).buffer(0.36, quad_segs=3)
        f.relief(o, DEPTH, DEPTH + 0.1, TRIM)
        f.relief(shapely.Point(c + s * 7.35, 251.5).buffer(0.14, quad_segs=2), DEPTH, DEPTH + 0.2, TRIM)
    # ---- the rose window
    C = shapely.Point(c, 247.45)
    f.relief(C.buffer(2.5, quad_segs=12).difference(C.buffer(2.3, quad_segs=12)), DEPTH, DEPTH + 0.16, TRIM)
    f.relief(C.buffer(2.3, quad_segs=12).difference(C.buffer(1.88, quad_segs=10)), DEPTH - 0.02, DEPTH + 0.08, (206, 196, 176))
    d2 = [C.buffer(0.42, quad_segs=4).difference(C.buffer(0.2, quad_segs=3))]
    for i in range(12):
        a = i * 30.0
        d2.append(rotate(box(c + 0.38, 247.45 - 0.055, c + 1.45, 247.45 + 0.055), a, origin=(c, 247.45)))
        t = shapely.Point(c + 1.5, 247.45).buffer(0.19, quad_segs=2)
        d2.append(rotate(t, a, origin=(c, 247.45)))
        e = shapely.Point(c + 1.62, 247.45).buffer(0.42, quad_segs=3).difference(shapely.Point(c + 1.5, 247.45).buffer(0.33, quad_segs=3))
        d2.append(rotate(e, a + 15, origin=(c, 247.45)))
    tracery = shapely.unary_union(d2).intersection(C.buffer(1.92, quad_segs=10)).simplify(0.01)
    f.relief(tracery, fc.GLASS + 0.03, DEPTH - 0.06, (214, 204, 184))
    # ---- the saints in their niches
    for n in niches:
        u = n.centroid.x
        f.plate(d, STONE, n, fc.GLASS, (150, 138, 118))
        bk.statue(d, u, 0.34, 245.75, 2.05, WHITE)
        f.relief(box(u - 0.95, 245.5, u + 0.95, 249.0).difference(n), DEPTH, DEPTH + 0.1, TRIM)
        for s in (-1, 1):
            f.relief(box(u + s * 0.78 - 0.13, 245.7, u + s * 0.78 + 0.13, 248.7), DEPTH + 0.1, DEPTH + 0.2, TRIM)
            d.box(STONE, u + s * 0.72 - 0.14, u + s * 0.72 + 0.14, DEPTH, DEPTH + 0.34, 245.02, 245.4, TRIM, 2.0, skip=("-v",))
        d.box(STONE, u - 1.12, u + 1.12, DEPTH, DEPTH + 0.42, 245.4, 245.62, TRIM, 2.0, skip=("-v",))
        d.box(STONE, u - 1.1, u + 1.1, DEPTH, DEPTH + 0.36, 249.0, 249.16, TRIM, 2.0, skip=("-v",))
        x = np.linspace(-1, 1, 9)
        f.relief(Polygon([(u + 1.1 * t, 249.16 + 0.42 * (1 - t * t)) for t in x]), DEPTH, DEPTH + 0.3, TRIM)
    # ---- windows and side doors
    for h in wins:
        u = h.centroid.x
        bk.door_case(f, u, 237.8, 1.25, 2.5, None, TRIM, frame=0.24)
        d.box(STONE, u - 0.95, u + 0.95, DEPTH, DEPTH + 0.2, 237.55, 237.72, TRIM, 2.0, skip=("-v",))
        for i in range(4):
            d.box("mp_kit_metal", u - 0.46 + i * 0.307 - 0.02, u - 0.46 + i * 0.307 + 0.02, 0.2, 0.24, 237.8, 240.3, (60, 44, 34), 2.0, skip=("-z", "+z"))
        for i in range(5):
            d.box("mp_kit_metal", u - 0.625, u + 0.625, 0.2, 0.235, 238.2 + i * 0.42, 238.24 + i * 0.42, (60, 44, 34), 2.0, skip=("-u", "+u"))
    for h in sdoors:
        u = h.centroid.x
        bk.door_case(f, u, 233.1, 1.2, 2.1, None, WHITE, hat="steep", frame=0.26, out=0.2)
        for s in (-1, 1):
            f.relief(box(u + s * 0.92 - 0.14, 233.1, u + s * 0.92 + 0.14, 235.4), DEPTH, DEPTH + 0.24, WHITE)
    portal(f, c)
    # ---- the attic: tablet and festoon
    z = 253.0
    f.relief(rect(c, z - 0.8, 2.3, 1.7).difference(rect(c, z - 0.5, 1.7, 1.1)), DEPTH, DEPTH + 0.12, WHITE)
    for s in (-1, 1):
        for dz in (-0.85, 0.75):
            f.relief(rect(c + s * 1.2, z + dz, 0.45, 0.3), DEPTH, DEPTH + 0.18, WHITE)
        f.relief(shapely.Point(c + s * 1.15, z + 1.22).buffer(0.13, quad_segs=2), DEPTH, DEPTH + 0.16, WHITE)
        t = np.linspace(0, 1, 8)
        fest = shapely.LineString([(c + s * (0.35 + 1.55 * x), 257.55 - 0.62 * 4 * x * (1 - x) * 0.7 - 0.12 * x) for x in t]).buffer(0.085)
        f.relief(fest, DEPTH, DEPTH + 0.13, WHITE)
        f.relief(rect(c + s * 1.95, 256.75, 0.22, 0.65), DEPTH, DEPTH + 0.13, WHITE)
        f.relief(Polygon([(c + s * 0.2, 257.75), (c + s * 0.95, 258.05), (c + s * 0.75, 257.6), (c + s * 0.25, 257.45)][::s]), DEPTH, DEPTH + 0.12, WHITE)
    d.blob(STONE, d.F.W(c, DEPTH + 0.05, 257.75), (0.24, 0.14, 0.32), WHITE, np.random.default_rng(4), k=7)
    # ---- the five statues against the sky
    for s, zb, zt, h, arm in ((-P_OUT, 250.6, 251.95, 2.15, 1), (P_OUT, 250.6, 251.95, 2.15, 0), (-P_IN, 256.2, 257.85, 2.0, 1),
                              (P_IN, 256.2, 257.85, 2.0, -1), (0.0, 259.2, 260.7, 2.2, 0)):
        u = U(s)
        d.box(STONE, u - 0.55, u + 0.55, -0.5, 0.6, zb, zt - 0.2, TRIM, 2.0, skip=("-z",))
        d.box(STONE, u - 0.68, u + 0.68, -0.63, 0.73, zt - 0.2, zt, TRIM, 2.0)
        bk.statue(d, u, 0.05, zt, h, SAINT, arm, halo=s == 0, wings=abs(s) == P_IN)


def portal(f, c):
    """The main door: two columns on white pedestals, frieze with the arms, broken pediment, two angels, a saint."""
    d = f.d
    f.relief(fc.around(rect(c, 233.05, 2.65, 4.75), 0.22), DEPTH - 0.01, DEPTH + 0.14, TRIM)
    for s in (-1, 1):
        u = c + s * 1.98
        d.box(STONE, u - 0.42, u + 0.42, DEPTH, DEPTH + 0.86, FLOOR - 0.1, 234.1, WHITE, 2.0, skip=("-v", "-z"))
        for z0, z1, o in ((FLOOR - 0.1, 232.95, 0.09), (234.1, 234.25, 0.09)):
            d.box(STONE, u - 0.42 - o, u + 0.42 + o, DEPTH, DEPTH + 0.86 + o, z0, z1, WHITE, 2.0, skip=("-v",))
        v = DEPTH + 0.46
        bk.lathe(d, STONE, u, v, [(0.34, 234.25), (0.34, 234.34), (0.29, 234.4), (0.265, 235.4), (0.225, 237.35), (0.26, 237.4)], (232, 222, 204), 14)
        bk.lathe(d, STONE, u, v, [(0.23, 237.38), (0.27, 237.6), (0.38, 237.78), (0.3, 237.82), (0.42, 238.02)], TRIM, 8, fold=0.08)
        d.box(STONE, u - 0.4, u + 0.4, DEPTH, v + 0.4, 238.02, 238.15, TRIM, 2.0, skip=("-v",))
        f.relief(rect(u, 234.25, 0.6, 3.8), DEPTH, DEPTH + 0.1, TRIM)
        d.box(STONE, u - 0.38, u + 0.38, DEPTH, v + 0.36, 238.15, 238.9, TRIM, 2.0, skip=("-v",))
        d.box(STONE, u - 0.62, u + 0.62, DEPTH, v + 0.6, 238.9, 239.15, TRIM, 2.0, skip=("-v",))
        # one half of the broken pediment, curling up towards the middle, and the angel that sits on it
        x = [(0.62, 0.0), (0.62, 0.16), (-0.1, 0.62), (-0.55, 1.0), (-0.75, 0.92), (-0.62, 0.72), (-0.45, 0.45), (-0.5, 0.0)]
        f.relief(Polygon([(u + s * a, 239.15 + b) for a, b in x]), DEPTH, v + 0.42, TRIM)
        bk.statue(d, u - s * 0.12, v, 239.72, 1.25, (120, 112, 100), wings=True)
    f.relief(box(c - 1.6, 238.02, c + 1.6, 238.9), DEPTH, DEPTH + 0.3, TRIM)
    f.relief(box(c - 1.6, 238.9, c + 1.6, 239.15), DEPTH, DEPTH + 0.5, TRIM)
    f.relief(Polygon([(c - 0.42, 238.95), (c + 0.42, 238.95), (c + 0.4, 238.2), (c, 237.7), (c - 0.4, 238.2)]), DEPTH + 0.3, DEPTH + 0.48, WHITE)
    for s in (-1, 1):                                        # festoons on the frieze
        t = np.linspace(0, 1, 6)
        f.relief(shapely.LineString([(c + s * (0.55 + 0.9 * x), 238.75 - 0.9 * x * (1 - x)) for x in t]).buffer(0.06), DEPTH + 0.3, DEPTH + 0.38, WHITE)
    n = arch(c, 239.55, 0.95, 2.1)
    f.relief(box(c - 0.85, 239.15, c + 0.85, 241.75).difference(n), DEPTH, DEPTH + 0.42, TRIM)
    f.plate(d, STONE, n, DEPTH + 0.03, (142, 132, 114))
    bk.statue(d, c, DEPTH + 0.32, 239.55, 1.8, WHITE)
    d.box(STONE, c - 1.0, c + 1.0, DEPTH, DEPTH + 0.6, 241.75, 241.9, TRIM, 2.0, skip=("-v",))
    x = np.linspace(-1, 1, 9)
    f.relief(Polygon([(c + 1.0 * t, 241.9 + 0.4 * (1 - t * t)) for t in x]), DEPTH, DEPTH + 0.52, TRIM)
    for s in (-1, 1):
        f.relief(shapely.Point(c + s * 1.15, 239.5).buffer(0.32, quad_segs=3).difference(shapely.Point(c + s * 1.15, 239.5).buffer(0.13, quad_segs=2)),
                 DEPTH, DEPTH + 0.3, TRIM)


Facade = fc.building("Facade", A0, B0, FOOT, 260.0, facade, keep_above=0.0)
Facade.push_back = lambda self, V, wall: None               # the walls behind are written again (Church), nothing to move


# ------------------------------------------------------------------ steps and terraces
class Stairs(Extra):
    """Granite steps and the two terraces: over the bare terrace walls of the level (walls_m3), which stay under them."""
    GAP = (8.9, 17.55)                                       # m along the front: where the steps go up between the terraces
    FRONT, RUN, N = 5.75, 0.41, 17
    F = Frame(A0, B0)

    def plan(self, i):
        v = 2.75 + self.RUN * i
        a, b = self.GAP
        up = box(a, 0.0, b, v)
        if v <= self.FRONT:
            return up
        x = (v - self.FRONT) * 0.8 + 2.4                     # below the terraces the steps go round their corners
        low = box(a - x, 0.0, b + x, v).buffer(-0.9).buffer(0.9, quad_segs=3)
        return shapely.unary_union([up, low.intersection(box(-9, self.FRONT - 0.4, 40, 20))]).simplify(0.01)

    def build(self, A, g):
        m, d, c = self.m, self.d, 13.15
        bk.steps(m, STONE, self.plan, self.N, FLOOR, 0.182, GRANITE, foot=0.8)
        # the extra steps to the doors
        bk.steps(m, STONE, lambda i: box(c - 1.5 - 0.3 * i, 0.3, c + 1.5 + 0.3 * i, 1.1 + 0.32 * i), 4, 233.05, 0.19, GRANITE, foot=0.1)
        for s in (-8.5, 8.5):
            bk.steps(m, STONE, lambda i: shapely.Point(c + s, 0.5).buffer(1.15 + 0.32 * i, quad_segs=5).intersection(box(0, 0.3, 26.3, 9)), 4,
                     233.08, 0.2, GRANITE, foot=0.1)
        for a, b, s in ((-0.35, self.GAP[0], -1), (self.GAP[1], 26.65, 1)):
            P = [(a, 0.05), (b, 0.05), (b, self.FRONT - 0.25), (a, self.FRONT - 0.25)]
            m.prism(ASHLAR, P, FOOT, FLOOR, (214, 208, 196), ASHLAR_TILE, top_mat=STONE, top_col=GRANITE)
            d.box(STONE, a - 0.08, b + 0.08, 0.05, self.FRONT - 0.17, FLOOR - 0.12, FLOOR + 0.06, GRANITE, 2.0, skip=("-v",))
            v = self.FRONT - 0.42
            bk.baluster_row(d, a, b, FLOOR + 0.06, 0.95, v, (168, 166, 158), piers=2.9)
            e = a + 0.17 if s < 0 else b - 0.17                # the short side towards the street
            fr = Frame(tuple(self.F.W(e, 0.35, 0)[:2]), tuple(self.F.W(e, v, 0)[:2]))
            side = kit.Mesh(fr)
            bk.baluster_row(side, 0.0, v - 0.5, FLOOR + 0.06, 0.95, 0.0, (168, 166, 158), piers=2.5)
            for mat, L in side.parts.items():
                D = d.parts.setdefault(mat, ([], [], [], []))
                for k in range(4):
                    D[k].extend(L[k])
            h = b - 0.35 if s < 0 else a + 0.35                # the handrails beside the steps
            for z0, z1, v0, v1 in ((FLOOR, FLOOR - 1.3, 2.6, 5.6),):
                pts = [d.F.W(h + (0.45 if s < 0 else -0.45), v0, z0 + 0.95), d.F.W(h + (0.45 if s < 0 else -0.45), v1, z1 + 0.95)]
                d.tube("mp_kit_metal", pts, 0.022, fc.IRON, k=5)
                for q, zz in zip(pts, (z0, z1)):
                    d.tube("mp_kit_metal", [(*q[:2], zz - 0.1), tuple(q)], 0.02, fc.IRON, k=5)


# ------------------------------------------------------------------ the body of the church
class Church(bk.Reskin):
    """Nave, choir and bell tower: the survey's walls in grey stone, the tower a little warmer, as its masonry is."""
    poly, F = CHURCH, Frame(A0, B0)
    COL = (206, 200, 186)

    def colour(self, c):
        out = np.tile(np.array(self.COL, float), (len(c), 1))
        out[c[:, 2] > 257.0] = (222, 208, 180)
        return out

    @classmethod
    def takes(cls, c, mat):
        """Also the drawn doors, windows and the plaster frames of the old front."""
        _, v = cls.F.uv(c)
        return super().takes(c, mat) | ((v > -0.9) & (("landmark" in mat) | ("iron" in mat)) & shapely.contains_xy(cls.poly, c[:, 0], c[:, 1]))


FACADES = [Facade, Stairs, Church]


# ------------------------------------------------------------------ pictures
def rose_glass(n=400):
    im = Image.new("RGBA", (n, n), (70, 66, 58, 255))
    d = ImageDraw.Draw(im)
    c = n / 2
    rng = np.random.default_rng(12)
    for i in range(24):
        a = 2 * math.pi * i / 24
        b = a + math.pi / 12
        s = int(rng.integers(-8, 9))
        d.polygon([(c, c), (c + n * math.cos(a), c + n * math.sin(a)), (c + n * math.cos(b), c + n * math.sin(b))], fill=(58 + s, 78 + s, 104 + s))
    for r in range(20, n // 2, 26):
        d.ellipse([c - r, c - r, c + r, c + r], outline=(30, 34, 42), width=2)
    return im


def carved_door(w=265, h=475, col=(98, 48, 28)):
    im = fc.panel_door(w, h, col)
    d = ImageDraw.Draw(im)
    dark, light = tuple(int(c * 0.55) for c in col), tuple(min(255, int(c * 1.35)) for c in col)
    for i in range(2):
        x0 = i * w // 2
        d.rectangle([x0 + 4, 4, x0 + w // 2 - 5, h - 5], fill=col, outline=dark, width=3)
        for j in range(4):
            y0, y1 = 14 + j * (h - 24) // 4, 14 + (j + 1) * (h - 24) // 4 - 12
            a, b, q = x0 + 18, x0 + w // 2 - 18, 16
            d.polygon([(a + q, y0), (b - q, y0), (b, y0 + q), (b, y1 - q), (b - q, y1), (a + q, y1), (a, y1 - q), (a, y0 + q)], outline=dark, width=5)
            d.ellipse([(a + b) / 2 - 20, (y0 + y1) / 2 - 28, (a + b) / 2 + 20, (y0 + y1) / 2 + 28], outline=light, width=4)
            d.ellipse([(a + b) / 2 - 9, (y0 + y1) / 2 - 13, (a + b) / 2 + 9, (y0 + y1) / 2 + 13], fill=dark)
    d.line([(w // 2, 0), (w // 2, h)], fill=(30, 16, 10), width=4)
    return im


def textures():
    rng = np.random.default_rng(1518)
    A = kit.dr.Atlas(1024)
    A.put("rosone", rose_glass())
    A.put("portale", carved_door())
    A.put("porticina", fc.panel_door(130, 230, (92, 46, 30)))
    A.put("grata", kit.glass(125, 250, rng, base=(40, 44, 50), sky=40))
    return bk.files(rng), A


def collegiata_step(root, report=None):
    F = Frame(A0, B0)
    bk.clear_plants(root, [Polygon([F.W(u, v, 0)[:2] for u, v in ((-1.5, -1.0), (27.8, -1.0), (27.8, 10.5), (-1.5, 10.5))])])
    return bk.step("bellinzona_collegiata", FACADES, textures, root, report)
