"""What the hand-made places of the Gotthard Pass share (2026-12-26, michi: "modella" the hospice, the lakes and what
stands round them; step "gottardo"): walls that end under a roof of any shape, roofs given by the planes the survey
measured, dormers, the textures of a lead roof and of fibre cement slates.

One frame for everything: u = level x + 24250 (east), v = level y - 62260 (north), z absolute. A house is its outline
(counterclockwise) and its roof; a Side (stazioni_kit) is one wall, seen from outside s runs from left to right.
"""
import math

import bng
import numpy as np
import shapely
import stazioni_kit as sk
from breno import Frame
from case_kit import PLASTER, PLASTER_MEAN, tint
from config import LEVEL_NAME
from PIL import Image, ImageFilter
from shapely.geometry import LineString, Polygon, box
from stazioni_kit import METAL, Side, pl

ORIGIN = (-24250.0, 62260.0)
FRAME = Frame(ORIGIN, (ORIGIN[0] + 1.0, ORIGIN[1]))
RUBBLE, ASHLAR, SHEET = "bld_stone", "bld_ashlar", "bld_roof_metal"     # the level's own
SLATE = "mp_kit_scaglie"                                                # fibre cement slates
SMOOTH = "mp_kit_sasso"
MEAN = {PLASTER: PLASTER_MEAN, RUBBLE: (109.9, 106.7, 96.4), ASHLAR: (156.1, 152.6, 143.4), SHEET: (196.3, 196.3, 198.1),
        SLATE: (200.0, 200.0, 200.0), SMOOTH: (236.0, 236.0, 236.0),
        "bld_roof_piode": (179.7, 172.4, 161.3)}
TILE = {PLASTER: 4.0, RUBBLE: 3.0, ASHLAR: 3.5, SHEET: 4.0, SLATE: 4.0, SMOOTH: 2.0, "bld_roof_piode": 3.0}
GRANITE = (176, 172, 164)
LEAD = (120, 126, 132)
GALV = (150, 154, 156)


def hue(mat, col):
    """The vertex colour that gives the material this mean colour."""
    return tint(col, MEAN[mat]) if mat in MEAN else col


def uv(*pts):
    """Level points as points of the frame."""
    return [(p[0] - ORIGIN[0], p[1] - ORIGIN[1]) for p in pts]


def ccw(P):
    return np.array(shapely.geometry.polygon.orient(Polygon(P)).exterior.coords)[:-1]


def sides(P):
    P = ccw(P)
    return [Side(P[i], P[(i + 1) % len(P)]) for i in range(len(P))]


def looking(P, d):
    """The index of the longest side of ccw(P) that looks to d (a vector of the frame)."""
    d = np.asarray(d, float) / np.hypot(*d)
    return int(np.argmax([s.L if s.n @ d > 0.7 else 0.0 for s in sides(P)]))


# ------------------------------------------------------------------ roofs
class Roof:
    """The roof over the outline P: planes = [(a, b, z, k)], each rising by k from the height z over the line a-b to
    the left of it (the eaves of a counterclockwise outline); the lowest plane is the roof at each point."""

    def __init__(self, P, planes, over=0.4, cut=None):
        self.P = ccw(P)
        self.planes = []
        for a, b, z, k in planes:
            a, b = np.asarray(a, float), np.asarray(b, float)
            e = (b - a) / np.hypot(*(b - a))
            n = np.array([-e[1], e[0]])
            self.planes.append((k * n[0], k * n[1], z - k * float(a @ n), e, k))
        self.plan = Polygon(self.P).buffer(over, join_style="mitre") if over else Polygon(self.P)
        if cut is not None:
            self.plan = self.plan.intersection(cut)

    def z(self, p):
        return min(A * p[0] + B * p[1] + C for A, B, C, *_ in self.planes)

    def faces(self):
        """[(plan polygon, plane)]."""
        out = []
        R = 500.0
        for i, (A, B, C, e, k) in enumerate(self.planes):
            g = self.plan
            for j, (A2, B2, C2, *_) in enumerate(self.planes):
                if i == j or g.is_empty:
                    continue
                n, c = np.array([A2 - A, B2 - B]), C2 - C           # n . p + c >= 0: this plane is the lower one
                L = np.hypot(*n)
                if L < 1e-9:
                    if c < 0 or (c == 0 and j < i):
                        g = Polygon()
                    continue
                n, c = n / L, c / L
                o, t = -c * n, np.array([-n[1], n[0]])
                g = g.intersection(Polygon([o + R * t, o - R * t, o - R * t + 2 * R * n, o + R * t + 2 * R * n]))
            out += [(p, self.planes[i]) for p in sk._polys(g) if p.area > 0.01]
        return out

    def build(self, m, mat, col, th=0.16, trim=(120, 116, 110), soffit=(150, 144, 134), trim_mat=PLASTER):
        c = hue(mat, col)
        T = TILE[mat]
        for g, (A, B, C, e, k) in self.faces():
            f = math.hypot(1, k)
            zz = lambda p: A * p[0] + B * p[1] + C
            dn = np.array([-e[1], e[0]])
            for t in shapely.constrained_delaunay_triangles(g).geoms:
                P = np.array(t.exterior.coords)[:3]
                n = np.array([*(-(A * m.F.T + B * m.F.N)), 1.0])
                m.tri(mat, [m.F.W(p[0], p[1], zz(p)) for p in P], n, [(p @ e / T, p @ dn * f / T) for p in P], c)
                m.tri(PLASTER, [m.F.W(p[0], p[1], zz(p) - th) for p in P], -n, [(p @ e / 4, p @ dn / 4) for p in P], pl(soffit))
        tc = hue(trim_mat, trim)
        for r in sk._polys(self.plan):
            R = np.array(shapely.geometry.polygon.orient(r).exterior.coords)
            for p, q in zip(R[:-1], R[1:]):
                L = np.hypot(*(q - p))
                nn = np.array([q[1] - p[1], p[0] - q[0]]) / L
                x = self._breaks(p, q)
                for a, b in zip(x[:-1], x[1:]):
                    a, b = p + a * (q - p), p + b * (q - p)
                    za, zb = self.z(a), self.z(b)
                    m.face(trim_mat, (*a, za - th), (*b, zb - th), (*b, zb), (*a, za), (*nn, 0), tc, 4.0)

    def _breaks(self, p, q):
        """The shares of p-q where the roof over it changes plane."""
        x = {0.0, 1.0}
        for i, (A, B, C, *_) in enumerate(self.planes):
            for A2, B2, C2, *_ in self.planes[:i]:
                f0, f1 = (A - A2) * p[0] + (B - B2) * p[1] + C - C2, (A - A2) * q[0] + (B - B2) * q[1] + C - C2
                if f0 * f1 < 0:
                    t = f0 / (f0 - f1)
                    w = p + t * (np.asarray(q) - p)
                    if A * w[0] + B * w[1] + C < self.z(w) + 1e-6:
                        x.add(float(t))
        return sorted(x)

    def under(self, s, z0, drop=0.02):
        """The outline (s, z) of the wall on the Side s, from z0 up to the roof."""
        x = self._breaks(s.a, s.b)
        return Polygon([(0, z0), (s.L, z0)] + [(t * s.L, self.z(s.a + t * (s.b - s.a)) - drop) for t in x[::-1]])

    def ridges(self, d, mat, col, r=0.1):
        """Tubes over the lines where two planes meet."""
        F = self.faces()
        for i, (g, _) in enumerate(F):
            for h, _ in F[:i]:
                L = g.exterior.intersection(h.buffer(1e-4))
                for ln in getattr(L, "geoms", [L]):
                    if ln.geom_type == "LineString" and ln.length > 0.4:
                        a, b = np.array(ln.coords[0]), np.array(ln.coords[-1])
                        d.tube(mat, [d.F.W(*a, self.z(a)), d.F.W(*b, self.z(b))], r, hue(mat, col), 6)


def gable(P, along, ze, zr, over=0.4, ze2=None, cut=None):
    """A pitched roof with its ridge in the direction `along` over the middle of P: eaves ze (right), ze2 (left)."""
    t = np.asarray(along, float) / np.hypot(*along)
    n = np.array([-t[1], t[0]])
    x = ccw(P) @ n
    lo, hi = x.min(), x.max()
    z2 = ze if ze2 is None else ze2
    h = (hi - lo) / 2
    a, b = lo * n, hi * n
    return Roof(P, [(a, a + t, ze, (zr - ze) / h), (b, b - t, z2, (zr - z2) / h)], over, cut)


def eaves(P, z, k, over=0.4):
    """A hipped roof: every side of the outline has its own plane; z, k: one value or one for each side of ccw(P)."""
    Q = ccw(P)
    n = len(Q)
    z = [z] * n if np.isscalar(z) else z
    k = [k] * n if np.isscalar(k) else k
    return Roof(P, [(Q[i], Q[(i + 1) % n], z[i], k[i]) for i in range(n) if z[i] is not None], over)


# ------------------------------------------------------------------ walls
def wall(m, d, A, s, shape, openings, col, mat=PLASTER, reveal=0.3, inside=None, zones=(), frame=None, sills=None, o=0.0):
    """The wall `shape` (s, z) of a Side with its openings [(outline, cell)] cut in; zones [(z0, z1, colour, material)]
    over the rest; frame (colour, width, material): a flat surround; sills: their colour."""
    holes = shapely.unary_union([g for g, _ in openings]) if openings else Polygon()
    rest = shape.difference(holes)
    for z0, z1, c, mt in zones:
        q = box(-99, z0, 999, z1)
        s.panel(m, mt, rest.intersection(q), hue(mt, c), o, TILE[mt])
        rest = rest.difference(q)
    s.panel(m, mat, rest, hue(mat, col), o, TILE[mat])
    for g, cell in openings:
        hole = box(*g.buffer(1.0).bounds).difference(g)
        s.rims(m, PLASTER, hole, pl(inside or tuple(int(x * 0.92) for x in col)), o - reveal, o, holes_only=True)
        if cell:
            s.fill(m, A, cell, g, o - reveal)
        if frame:
            c, w, mt = frame
            s.plate(d, g.buffer(w, join_style="mitre").difference(g).intersection(shape), hue(mt, c), o, o + 0.03, mt, TILE[mt])
        if sills:
            x0, z0, x1, _ = g.bounds
            s.box(d, x0 - 0.1, x1 + 0.1, z0 - 0.1, z0, hue(SMOOTH, sills), o + 0.08, o - reveal * 0.6, SMOOTH)


def house(m, d, A, P, z0, roof, col, openings=None, mat=PLASTER, skip=(), **kw):
    """The walls round the outline P under its Roof. openings: {side index of ccw(P): [(outline, cell)]}."""
    S = sides(P)
    for i, s in enumerate(S):
        if i in skip:
            continue
        wall(m, d, A, s, roof.under(s, z0), (openings or {}).get(i, []), col, mat, **kw)
    return S


def grid(xs, zs, w, h, cell):
    """Openings w x h at every x of xs and every height of zs; cell: a name, or a list to take in turn."""
    out = []
    for i, z in enumerate(zs):
        for j, x in enumerate(xs):
            out.append((sk.rect(x, z, w, h), cell[(i * 3 + j) % len(cell)] if isinstance(cell, (list, tuple)) else cell))
    return out


def dormer(m, d, A, roof, p, out, w, h, cell, k, mat=SHEET, col=LEAD, kind="shed", cheek=None, over=0.12, sink=0.15):
    """A dormer on a roof plane of slope k: its window front at the plan point p, looking to `out`, h high."""
    out = np.asarray(out, float) / np.hypot(*out)
    t = np.array([-out[1], out[0]])                               # to the right of who looks at it from outside
    p = np.asarray(p, float)
    z0 = roof.z(p) - sink
    zt = z0 + sink + h
    a, b = p - t * w / 2, p + t * w / 2
    s = Side(a, b)
    ck, cm = cheek or col, mat if cheek is None else PLASTER
    top = h * 0.34 if kind == "gable" else 0.0
    shape = Polygon([(0, z0), (w, z0), (w, zt)] + ([(w / 2, zt + top)] if top else []) + [(0, zt)])
    win = box(0.12, z0 + sink + 0.12, w - 0.12, zt - 0.1)
    wall(m, d, A, s, shape, [(win, cell)], ck, cm, reveal=0.1)
    q = 0.12 if kind == "shed" else 0.0                           # the slope of a shed dormer's own roof
    back = h / max(k - q, 0.2)
    zb = zt + q * back
    for e, sg in ((a, -1), (b, 1)):
        c = e - out * back
        m.face(cm, (*e, z0), (*e, zt), (*c, zb), (*c, roof.z(c) - 0.05), (*(sg * t), 0), hue(cm, ck), TILE[cm])
    if kind == "shed":
        P = [a + (out - t) * over, b + (out + t) * over, b + t * over - out * back, a - t * over - out * back]
        zz = [zt + 0.05 - q * over] * 2 + [zb + 0.05] * 2
        for dz, up in ((0.0, 1), (-0.07, -1)):
            m.face(mat, *[(*x, y + dz) for x, y in zip(P, zz)], (0, 0, up), hue(mat, col), TILE[mat])
        for i in range(4):
            x, y = P[i], P[(i + 1) % 4]
            e = y - x
            m.face(mat, (*x, zz[i] - 0.07), (*y, zz[(i + 1) % 4] - 0.07), (*y, zz[(i + 1) % 4]), (*x, zz[i]),
                   (e[1], -e[0], 0), hue(mat, col), TILE[mat])
        return
    zr, br = zt + top, (h + top) / max(k, 0.2)
    r0, r1 = p + out * over, p - out * br
    sl = top / (w / 2)
    for e, sg in ((a, -1), (b, 1)):
        x, zx = e + sg * t * over, zt - sl * over
        for dz, up in ((0.05, 1), (-0.02, -1)):
            m.face(mat, (*(x + out * over), zx + dz), (*r0, zr + dz), (*r1, zr + dz), (*(x - out * back), zx + dz),
                   (sg * t[0] * up * sl, sg * t[1] * up * sl, up), hue(mat, col), TILE[mat])


def chimney(m, u, v, z0, z1, w=0.6, dp=0.6, col=(196, 190, 180), cap=(110, 112, 114), mat=PLASTER):
    m.box(mat, u - w / 2, u + w / 2, v - dp / 2, v + dp / 2, z0, z1, hue(mat, col), TILE[mat], skip=("-z",))
    m.box(METAL, u - w / 2 - 0.08, u + w / 2 + 0.08, v - dp / 2 - 0.08, v + dp / 2 + 0.08, z1 + 0.18, z1 + 0.24, cap)
    for x in (-1, 1):
        for y in (-1, 1):
            m.box(METAL, u + x * (w / 2 - 0.04) - 0.03, u + x * (w / 2 - 0.04) + 0.03, v + y * (dp / 2 - 0.04) - 0.03,
                  v + y * (dp / 2 - 0.04) + 0.03, z1, z1 + 0.18, cap)


def low_wall(m, pts, g, h=0.9, th=0.5, col=(150, 146, 138), mat=RUBBLE, step=3.0, below=0.8, coping=None):
    """A stone wall along the plan line pts, h over the ground g(u, v) on its centre line."""
    ln = LineString(pts)
    n = max(1, int(math.ceil(ln.length / step)))
    X = [np.array(ln.interpolate(i / n, normalized=True).coords[0]) for i in range(n + 1)]
    corners = [np.array(c) for c in ln.coords[1:-1]]
    for c in corners:                                             # the corners stay sharp
        j = int(np.argmin([np.hypot(*(x - c)) for x in X[1:-1]])) + 1 if n > 1 else None
        if j:
            X[j] = c
    Z = [g(*x) for x in X]
    L = 0.0
    N = []
    for i in range(len(X)):
        e = X[min(i + 1, len(X) - 1)] - X[max(i - 1, 0)]
        N.append(np.array([-e[1], e[0]]) / max(np.hypot(*e), 1e-6))
    c = hue(mat, col)
    T = TILE[mat]
    for i in range(len(X) - 1):
        a, b, za, zb = X[i], X[i + 1], Z[i], Z[i + 1]
        e = float(np.hypot(*(b - a)))
        for q in (1, -1):
            pa, pb = a + q * N[i] * th / 2, b + q * N[i + 1] * th / 2
            m.face(mat, (*pa, za - below), (*pb, zb - below), (*pb, zb + h), (*pa, za + h), (*(q * N[i]), 0), c,
                   uvs=[(L / T, (za - below) / T), ((L + e) / T, (zb - below) / T), ((L + e) / T, (zb + h) / T), (L / T, (za + h) / T)])
        w = th / 2 + (0.06 if coping else 0.0)
        tm, tc = (SMOOTH, hue(SMOOTH, coping)) if coping else (mat, c)
        m.face(tm, (*(a - N[i] * w), za + h), (*(b - N[i + 1] * w), zb + h), (*(b + N[i + 1] * w), zb + h), (*(a + N[i] * w), za + h),
               (0, 0, 1), tc, 2.0)
        L += e
    for i, q in ((0, -1), (len(X) - 1, 1)):
        t = np.array([N[i][1], -N[i][0]]) * q
        a, b = X[i] - N[i] * th / 2, X[i] + N[i] * th / 2
        m.face(mat, (*a, Z[i] - below), (*b, Z[i] - below), (*b, Z[i] + h), (*a, Z[i] + h), (*t, 0), c, T)


# ------------------------------------------------------------------ textures
def slates(rng, n=1024):
    """4 m of fibre cement slates: courses of 0.2 m, plates 0.4 m wide, each with its own shade."""
    im = np.full((n, n), 0.0)
    h, w = n // 20, n // 10
    for i in range(21):
        y0, y1 = i * n // 20, min(n, (i + 1) * n // 20)
        sh = (i % 2) * w // 2
        for j in range(10):
            X = (np.arange(j * n // 10, (j + 1) * n // 10) + sh) % n
            im[y0:y1, X] = 200 + rng.normal(0, 9)
            im[y0:y1, X[:2]] *= 0.72
        im[max(y1 - 3, 0):y1] *= 0.62                              # the shadow of the course above
    lo = np.asarray(Image.fromarray((rng.random((12, 12)) * 255).astype(np.uint8)).resize((n, n), Image.BICUBIC), np.float32)
    im += (lo - 128) * 0.12 + rng.normal(0, 4, (n, n))
    return Image.fromarray(np.clip(np.repeat(im[..., None], 3, -1), 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.5))


def files_of(A, rng):
    import facciate
    if A.y + A.row > A.S:
        raise ValueError(f"the pictures need {A.y + A.row} px, the atlas has {A.S}")
    out = sk.files_of(A, rng)
    out["sasso"] = facciate.files(rng)["sasso"]
    out["scaglie"] = slates(rng)
    return out


def materials(group, rel):
    t = lambda k: f"/levels/{LEVEL_NAME}/{rel}/t_{group}_{k}.png"
    return sk.materials(group, rel) + [
        bng.material(f"mp_{group}_sasso", color_map=t("sasso"), roughness=0.85, vert_color=True, ground_type="ASPHALT"),
        bng.material(f"mp_{group}_scaglie", color_map=t("scaglie"), roughness=0.8, vert_color=True, ground_type="ASPHALT"),
        bng.material(f"mp_{group}_tenda", color_map=t("white"), roughness=0.85, vert_color=True, double_sided=True, ground_type="GRASS"),
    ]
