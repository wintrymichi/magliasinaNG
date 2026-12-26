"""Houses that stand on arcades one can walk and drive through (Via Nassa at Lugano, 2026-12-26). The street walls are taken
out of the level's shell from the pavement to the eaves, the roof stays; the arches, the columns, the vault's flat ceiling, the
paving and the shop windows behind are drawn anew, and the upper floors on top of them.

A house is a class made by house(): LINE, the street walls with the outside on the left; SIDES, for each wall the number of its
arches or None for a wall without; PARTY, the walls shared with the neighbours. They cross the arcade, and a triangle of such
a wall reaches from the street to the courtyard: the whole wall is cut and drawn again, above the ceiling in the arcade and
down to the ground behind it.
"""
import math
from collections import namedtuple
import numpy as np
import shapely
from shapely.geometry import LineString, Polygon, box
import case_kit as kit
import facciate as fc
import piazza_dante as pd
from facciate import DEPTH, PLASTER, STONE

METAL = "mp_kit_metal"
BACK = DEPTH - 0.6                                           # the inner face of the wall over the arches

# The arcade of a house. spring: from the ground to the foot of the arches; rise: the most an arch may rise (a wide one is
# flat); post: "col" round, "pier" square, "leaf" round with carved leaves; r: half their width; wall, mat: the wall over the
# arches; stone: the posts; close: "a", "b" or "ab", the ends of the arcade
# that have a wall; ring: colour of the arch's moulding or None; key: a key stone; band: colour of the course on top.
Arcade = namedtuple("Arcade", "top spring rise post r wall mat stone ring key band end deep shops back ceil cap close",
                    defaults=(277.6, 2.8, 1.45, "col", 0.27, (230, 220, 200), PLASTER, (142, 138, 130), None, False, None, 0.36, 3.2,
                              ("vetrina", "vetrina_b"), (70, 66, 60), (226, 220, 206), None, ""))
Party = namedtuple("Party", "p q top z col", defaults=((214, 206, 192),))      # front and back point; the top, a height or [(share, height)]; the underside in the arcade


def turned(pts):
    """The walls of a line, each longer at an outer corner so that the new fronts, DEPTH thick, meet (as lugano_riva.wrap)."""
    P = [np.asarray(p, float) for p in pts]
    T = [(b - a) / np.hypot(*(b - a)) for a, b in zip(P[:-1], P[1:])]

    def ext(i, j):
        if min(i, j) < 0 or max(i, j) >= len(T):
            return 0.0
        s, t = T[min(i, j)], T[max(i, j)]
        turn = math.asin(max(-1.0, min(1.0, s[0] * t[1] - s[1] * t[0])))
        if turn >= 0:
            return 0.0
        if turn < -1.3:
            return DEPTH if i < j else 0.0
        return DEPTH * math.tan(-turn / 2)
    return [(a - T[i] * ext(i, i - 1), b + T[i] * ext(i, i + 1)) for i, (a, b) in enumerate(zip(P[:-1], P[1:]))]


def meet(a, b, p, q):
    """Where the line a-b crosses the line p-q."""
    a, b, p, q = (np.asarray(x, float) for x in (a, b, p, q))
    M = np.array([b - a, p - q]).T
    if abs(np.linalg.det(M)) < 1e-6:
        return tuple(a)
    return tuple(a + (b - a) * np.linalg.solve(M, p - a)[0])


def curve(u, z, w, rise, k=11):
    """The head of an opening: half an ellipse over the springing line at z."""
    t = np.linspace(0, math.pi, k)
    return Polygon([(u + w / 2 * math.cos(x), z + rise * math.sin(x)) for x in t])


class Portico(pd.Open):
    SIDES, PARTY, ARC, G = (), (), Arcade(), 273.1
    BAY = ()                                                 # pieces of the old walls away from LINE, cut too
    TUNNEL = False                                           # one walks through, in at the first wall and out at the last

    def __init__(self):
        super().__init__()
        self.CUT = [np.array(LineString([w.p, w.q]).buffer(0.3, cap_style="flat").exterior.coords)[:-1] for w in self.PARTY]
        self.CUT += [np.array(LineString(w).buffer(0.45, cap_style="flat").exterior.coords)[:-1] for w in self.BAY]

    def build(self, A, g):
        self.g = g
        super().build(A, g)

    def wall_outline(self):
        """The level's own low walls in the arcade: they stood under the house that filled this ground."""
        return self._strip(self.ARC.deep + 0.4, 1.0)

    def draw(self):
        self.arcade()
        for i, (a, b) in enumerate(turned(self.LINE)):
            with self.on(a, b) as f:
                f.z0 = self.G - 1.4
                if self.SIDES[i]:
                    self.arches(f, self.SIDES[i], i)
                self.upper(f, i)
        for w in self.PARTY:
            self.party(w)
        self.more()

    def upper(self, f, i):
        """The floors over the arcade, or the whole front of a wall without one."""

    def more(self):
        """What stands out of the walls: signs, clocks, balconies round a corner."""

    # -------------------------------------------------------------- the open ground floor
    def arcade(self):
        k = [i for i, n in enumerate(self.SIDES) if n]
        if not k:
            return
        o = self.ARC
        outer = [tuple(p) for p in self.LINE[k[0]:k[-1] + 2]]
        inner = [outer[0], outer[-1]] if self.TUNNEL else pd.shifted(outer, -o.deep)
        for w in self.PARTY:                                 # the back wall ends on the party walls
            for e, n in ((0, 1), (-1, -2)):
                if np.hypot(*np.subtract(w.p, outer[e])) < 0.4:
                    inner[e] = meet(inner[e], inner[n], w.p, w.q)
        self.ceil = self.crown() + 0.12
        self.ceiling(outer, inner, self.ceil, o.ceil)
        if self.TUNNEL:
            self.paving(pd.shifted(outer[1:-1], DEPTH + 0.25), inner)
        else:
            self.paving(pd.shifted(outer, DEPTH + 0.25), inner)
        for a, b in zip(inner[:-1], inner[1:]):
            self.back(a, b)
        for k, p, q in (("a", outer[0], inner[0]), ("b", inner[-1], outer[-1])):
            if k in o.close:
                with self.on(p, q) as f:
                    f.m.face(STONE, (0, 0.03, self.G - 1.2), (f.L, 0.03, self.G - 1.2), (f.L, 0.03, self.ceil), (0, 0.03, self.ceil), (0, 1, 0), o.back, 2.0)

    def crown(self):
        o = self.ARC
        rises = [o.rise]
        for (a, b), n in zip(zip(self.LINE[:-1], self.LINE[1:]), self.SIDES):
            if n:
                rises.append(min(o.rise, (self.bays(np.hypot(*np.subtract(b, a)), n)[1]) / 2))
        return self.G + o.spring + max(rises[1:])

    def bays(self, L, n):
        """(post centres, width of an opening) of a wall L m long with n arches; the end posts are o.end m wide at least."""
        o = self.ARC
        c = np.linspace(o.end, L - o.end, n + 1)
        return c, (c[1] - c[0]) - 2 * o.r

    def paving(self, outer, inner):
        """Slabs of grey granite 4 cm over the ground, bent with it; the wheels stay on the ground (no collision)."""
        near = [(x, y) for x in (-0.6, 0.0, 0.6) for y in (-0.6, 0.0, 0.6)]
        W = lambda p: (p[0], p[1], max(self.g(p[0] + x, p[1] + y) for x, y in near) + 0.035)
        for a, b, c, e in zip(outer[:-1], outer[1:], inner[1:], inner[:-1]):
            a, b, c, e = (np.asarray(x, float) for x in (a, b, c, e))
            n, m = max(1, int(np.hypot(*(b - a)) / 1.0)), 4
            at = lambda s, t: (a + (b - a) * s) * (1 - t) + (e + (c - e) * s) * t
            for i in range(n):
                for j in range(m):
                    q = [at(i / n, j / m), at((i + 1) / n, j / m), at((i + 1) / n, (j + 1) / m), at(i / n, (j + 1) / m)]
                    col = (150, 146, 140) if j else (166, 163, 158)
                    self.d.quad("mp_kit_lastre", [W(p) for p in q], (0, 0, 1), [(p[0] / 2, p[1] / 2) for p in q], col)

    def back(self, a, b):
        """The shop windows behind the arcade."""
        o = self.ARC
        for i, (p, q) in enumerate(pd.facets([a, b], 3.0)):
            with self.on(p, q) as f:
                f.m.face(STONE, (0, 0, self.G - 1.2), (f.L, 0, self.G - 1.2), (f.L, 0, self.ceil), (0, 0, self.ceil), (0, 1, 0), o.back, 2.0)
                c = o.shops[i % len(o.shops)]
                if c:
                    z = max(self.g(*p), self.g(*q)) + 0.1
                    f.d.picture("mp_kit_atlas", f.L / 2, 0, z, f.L - 0.4, min(2.9, self.ceil - z - 0.3), "+v", self.A, c, off=0.03)

    def arches(self, f, n, i):
        o, L = self.ARC, f.L
        zs = self.G + o.spring
        c, w = self.bays(L, n)
        rise = min(o.rise, w / 2)
        H = [curve((a + b) / 2, zs, w, rise) for a, b in zip(c[:-1], c[1:])]
        body = box(0, zs, L, o.top).difference(shapely.unary_union(H))
        tint = kit.tint(o.wall, kit.PLASTER_MEAN) if o.mat == PLASTER else o.wall
        f.plate(f.m, o.mat, body, DEPTH, tint)
        for h in H:
            f.rim(f.m, STONE, h.exterior.coords, BACK, DEPTH, o.stone if o.ring else o.wall, inward=True, skip_z=zs + 0.01)
            if o.ring:
                f.relief(fc.around(h, 0.2).intersection(box(-9, zs, L + 9, 999)), DEPTH - 0.01, DEPTH + 0.06, o.ring)
            if o.key:
                x, t = (h.bounds[0] + h.bounds[2]) / 2, h.bounds[3]
                f.d.box(STONE, x - 0.17, x + 0.17, DEPTH, DEPTH + 0.16, t - 0.12, t + 0.5, o.ring or o.stone, 2.0, skip=("-v",))
        for u, s in ((0.0, -1), (L, 1)):                     # the ends of the wall
            f.m.face(o.mat, (u, BACK, zs), (u, DEPTH, zs), (u, DEPTH, o.top), (u, BACK, o.top), (s, 0, 0), tint, 2.0)
        with self.on(f.m.F.W(L, 0, 0)[:2], f.m.F.W(0, 0, 0)[:2]) as q:          # the side towards the arcade
            q.plate(q.m, o.mat, shapely.affinity.scale(body, -1, 1, origin=(L / 2, 0)), -BACK, tint)
        for k, u in enumerate(c):
            if k in (0, n):                                  # the end posts are square
                a, b = (0.0, o.end + o.r) if k == 0 else (L - o.end - o.r, L)
                self.pier(f, a, b, zs)
            else:
                self.post(f, u, zs)
        if o.band:
            f.band(o.top - 0.12, 0.24, 0.1, o.band, 0.0, L)

    def pier(self, f, a, b, zs):
        o, z0 = self.ARC, self.G - 0.8
        e = 0.05
        f.m.box(STONE, a, b, BACK, DEPTH, z0, zs, o.stone, 2.0, skip=("+z", "-z"))
        f.d.box(STONE, a - e, b + e, BACK - e, DEPTH + e, z0, self.G + 0.4, o.stone, 2.0)
        f.d.box(STONE, a - e, b + e, BACK - e, DEPTH + e, zs - 0.24, zs, o.cap or o.stone, 2.0)

    def post(self, f, u, zs):
        """A column (or pier) with its base and capital, in the middle of the wall's thickness."""
        o, W = self.ARC, f.m.F.W
        v, z0, r, cap = (BACK + DEPTH) / 2, self.G - 0.8, o.r, o.cap or o.stone
        if o.post == "pier":
            return self.pier(f, u - r, u + r, zs)
        f.m.box(STONE, u - r - 0.12, u + r + 0.12, v - r - 0.12, v + r + 0.12, z0, self.G + 0.28, o.stone, 2.0, skip=("-z",))
        f.d.tube(STONE, [W(u, v, self.G + 0.28), W(u, v, self.G + 0.42)], r + 0.07, o.stone, k=12)
        lo = zs - (0.62 if o.post == "leaf" else 0.36)
        f.m.tube(STONE, [W(u, v, self.G + 0.42), W(u, v, lo)], r, o.stone, k=12)
        if o.post == "leaf":                                 # leaves under a square slab
            rng = np.random.default_rng(4)
            f.d.tube(STONE, [W(u, v, lo), W(u, v, zs - 0.1)], r + 0.02, cap, k=10)
            for t in range(8):
                a = t * math.pi / 4
                for z, q, s in ((lo + 0.13, 0.05, 0.11), (lo + 0.36, 0.1, 0.12)):
                    f.d.blob(STONE, W(u + (r + q) * math.cos(a), v + (r + q) * math.sin(a), z), (s, s, 0.15), cap, rng, k=5)
        else:
            f.d.tube(STONE, [W(u, v, lo), W(u, v, lo + 0.1)], r + 0.05, cap, k=12)
            f.d.tube(STONE, [W(u, v, lo + 0.1), W(u, v, zs - 0.14)], r + 0.09, cap, k=12)
        h = (BACK + DEPTH) / 2 - BACK + 0.05
        f.d.box(STONE, u - max(r + 0.12, h), u + max(r + 0.12, h), v - h, v + h, zs - 0.14, zs + 0.005, cap, 2.0)

    def party(self, w):
        """The wall to the neighbour: over the arcade from w.z up, behind it from the ground; w.z None: no arcade there."""
        a, b = np.asarray(w.p, float), np.asarray(w.q, float)
        t = (b - a) / np.hypot(*(b - a))
        n = np.array([-t[1], t[0]])
        m = a if w.z is None else a + t * (self.ARC.deep + 0.12)     # behind the shop windows, whose line it may cross at an angle
        full = float(np.hypot(*(b - a)))
        tops = w.top if isinstance(w.top, (list, tuple)) else [(0.0, w.top), (1.0, w.top)]
        X, Z = zip(*tops)
        for p, q, z in ((a, m, w.z), (m, b, self.G - 1.5)):
            if z is None or np.hypot(*(q - p)) < 0.1:
                continue
            s0, s1 = (float((x - a) @ t) / full for x in (p, q))
            cuts = [s0, *[x for x, _ in tops if s0 < x < s1], s1]
            for c, e in zip(cuts[:-1], cuts[1:]):
                P, Q, zp, zq = a + (b - a) * c, a + (b - a) * e, float(np.interp(c, X, Z)), float(np.interp(e, X, Z))
                for s in (1, -1):
                    k = n * 0.02 * s
                    self.m.quad(PLASTER, [(*(P + k), z), (*(Q + k), z), (*(Q + k), zq), (*(P + k), zp)], (*(n * s), 0),
                                [(c * full / 2, z / 2), (e * full / 2, z / 2), (e * full / 2, zq / 2), (c * full / 2, zp / 2)], kit.tint(w.col, kit.PLASTER_MEAN))

    # -------------------------------------------------------------- pieces
    def clock(self, f, u, z, r=0.42, v=0.95):
        """A round street clock with two faces on an arm, seen along the street."""
        d, W = f.d, f.d.F.W
        d.tube(METAL, [W(u - 0.12, v + DEPTH, z), W(u + 0.12, v + DEPTH, z)], r + 0.04, (74, 76, 80), k=20)
        for s, c in ((1, "+u"), (-1, "-u")):
            d.picture("mp_kit_cut", u + s * 0.12, v + DEPTH, z - r, 2 * r, 2 * r, c, f.A, "orologio_tondo", off=0.02)
        d.box(METAL, u - 0.03, u + 0.03, DEPTH, DEPTH + v, z + r + 0.06, z + r + 0.12, (60, 62, 66))
        d.box(METAL, u - 0.03, u + 0.03, DEPTH, DEPTH + v - r, z - 0.03, z + 0.03, (60, 62, 66))
        d.box(METAL, u - 0.04, u + 0.04, DEPTH, DEPTH + 0.05, z - 0.5, z + r + 0.4, (60, 62, 66))

    def slab(self, f, u, z, w, out, col, bars=(70, 72, 74), cell=None):
        """A modern balcony: a plain slab with a solid or a barred parapet."""
        f.d.box(PLASTER, u - w / 2, u + w / 2, DEPTH, DEPTH + out, z - 0.18, z, kit.tint(col, kit.PLASTER_MEAN), 2.0, skip=("-v",))
        for a, b in (((u - w / 2, DEPTH + out - 0.03), (u + w / 2, DEPTH + out - 0.03)), ((u - w / 2 + 0.02, DEPTH), (u - w / 2 + 0.02, DEPTH + out)),
                     ((u + w / 2 - 0.02, DEPTH), (u + w / 2 - 0.02, DEPTH + out))):
            f.sheet(a, b, z, z + 1.0, f.A.cells[cell or "sbarre"])
        f.d.box(METAL, u - w / 2, u + w / 2, DEPTH + out - 0.06, DEPTH + out, z + 0.98, z + 1.03, bars)


def brackets(f, z, out, h, col, step=0.62, w=0.2, depth=None):
    """The brackets under a wide cornice."""
    n = max(2, int(f.L / step))
    for u in np.linspace(step / 2, f.L - step / 2, n):
        f.d.box(STONE, u - w / 2, u + w / 2, DEPTH, DEPTH + out, z - h * 0.5, z, col, 2.0, skip=("-v", "+z"))
        f.d.box(STONE, u - w / 2, u + w / 2, DEPTH, DEPTH + out * 0.55, z - h, z - h * 0.5, col, 2.0, skip=("-v", "+z"))


def house(name, line, sides, z1, arc, up, party=(), G=273.1, more=None):
    """The class of one house: up(self, f, i) draws the floors of wall i, more(self) the rest."""
    # the line of the level's walls bends by centimetres; a wall of the house is straight between two corners
    return type(name, (Portico,), {"LINE": [tuple(p) for p in line], "SIDES": tuple(sides), "Z1": z1, "ZHI": z1 + 3.0, "ZLO": 268.0,
                                   "ARC": arc, "G": G, "PARTY": tuple(party), "upper": up, **({"more": more} if more else {})})


