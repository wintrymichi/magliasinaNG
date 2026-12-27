"""Shared pieces of the five railway stations of Ticino modelled by hand (stazioni_ticino.py, michi 2026-12-23:
"modella a mano le stazioni del treno di bellinzona lugano chiasso mendrisio locarno").

What case_kit.py does not have: a facade with real openings (Side.wall: any outline with holes, reveals, the glass
set back), the stone work of the 1880s stations standing out of the wall (surrounds, archivolts with keystones,
mouldings mitred round the corners, modillions, rusticated piers) and the railway pieces (platforms with coping and
tactile lines, steel canopies on columns, track signs, station boards, benches, clocks).

Everything is in a building's frame (breno.Frame, right=False): u along the building, v to its left, z absolute.
A Side is a wall line a -> b of the frame with its outside to the RIGHT of a -> b (the edges of a footprint given
counterclockwise), so a stands to the left for who looks at the facade; s runs along it and o out of it.
"""
import math
import numpy as np
import shapely
from PIL import Image, ImageDraw
import case_kit as ck
from case_kit import tint, PLASTER, PLASTER_MEAN, TEGOLE_MEAN, INTER_B
from stazioni_sotto import Deck

METAL, STONE_M, ATLAS, CUT, RIB = "mp_kit_metal", "mp_kit_stone", "mp_kit_atlas", "mp_kit_cut", "mp_kit_rib"
ASPHALT = "mp_hard_asphalt"          # the level's own (roads), 4 m tile
WHITE = (255, 255, 255)
STONE = (222, 218, 208)
SIGN_BLUE = (24, 44, 122)


def pl(col):
    """A plaster colour as the tint of the level's plaster."""
    return tint(col, PLASTER_MEAN)


# ------------------------------------------------------------------ outlines of openings (s, z)
def rect(s, z0, w, h):
    return shapely.box(s - w / 2, z0, s + w / 2, z0 + h)


def arch(s, z0, w, h, rise=None, n=12):
    """An opening with a round head (rise None) or a segmental one of that rise; h is the height to the crown."""
    r = w / 2
    f = r if rise is None else rise
    R = (r * r + f * f) / (2 * f)
    a0 = math.asin(min(1.0, r / R)) if f < r else math.pi / 2
    zc = z0 + h - R
    t = np.linspace(-a0, a0, n + 1)
    head = [(s + R * math.sin(x), zc + R * math.cos(x)) for x in t]
    return shapely.Polygon([(s - r, z0)] + head + [(s + r, z0)])


def head_ring(s, z0, w, h, width, n=12, foot=0.0):
    """The archivolt round an arch's head: the band of `width` outside it, from its impost (less foot) up."""
    r = w / 2
    zi = z0 + h - r
    t = np.linspace(-math.pi / 2, math.pi / 2, n + 1)
    out = [(s + (r + width) * math.sin(x), zi + (r + width) * math.cos(x)) for x in t]
    inn = [(s + r * math.sin(x), zi + r * math.cos(x)) for x in t]
    if foot:
        out = [(s - r - width, zi - foot)] + out + [(s + r + width, zi - foot)]
        inn = [(s - r, zi - foot)] + inn + [(s + r, zi - foot)]
    return shapely.Polygon(out + inn[::-1])


def _polys(g):
    return [p for p in getattr(g, "geoms", [g]) if p.geom_type == "Polygon" and p.area > 1e-5]


class Side:
    def __init__(self, a, b):
        self.a, self.b = np.asarray(a, float), np.asarray(b, float)
        d = self.b - self.a
        self.L = float(np.hypot(*d))
        self.d = d / self.L
        self.n = np.array([self.d[1], -self.d[0]])

    def uv(self, s, o=0.0):
        return self.a + s * self.d + o * self.n

    def P(self, s, z, o=0.0):
        p = self.uv(s, o)
        return (p[0], p[1], z)

    def _world(self, m, n3):
        F = m.F
        t = n3[0] * self.d + n3[1] * self.n
        xy = t[0] * F.T + t[1] * F.N
        return np.array([xy[0], xy[1], n3[2]])

    def panel(self, m, mat, geom, col, o=0.0, tile=4.0, uvs=None):
        """The flat piece `geom` (s, z) of the facade, facing out, at o."""
        n = self._world(m, (0, 1, 0))
        for poly in _polys(geom):
            for t in shapely.constrained_delaunay_triangles(poly).geoms:
                c = np.array(t.exterior.coords)[:3]
                W = [m.F.W(*self.P(s, z, o)) for s, z in c]
                m.tri(mat, W, n, [uvs(s, z) if uvs else (s / tile, z / tile) for s, z in c], col)

    def rims(self, m, mat, geom, col, o0, o1, tile=4.0, holes_only=False, skip_down=False):
        """The edges of `geom` between o0 and o1, facing away from its material."""
        for poly in _polys(geom):
            poly = shapely.geometry.polygon.orient(poly)          # outside counterclockwise, holes clockwise
            for ring in ([] if holes_only else [poly.exterior]) + list(poly.interiors):
                c = np.array(ring.coords)
                for p, q in zip(c[:-1], c[1:]):
                    e = q - p
                    L = np.hypot(*e)
                    if L < 1e-6:
                        continue
                    ns, nz = e[1] / L, -e[0] / L
                    if skip_down and nz < -0.99:
                        continue
                    W = [m.F.W(*self.P(p[0], p[1], o0)), m.F.W(*self.P(q[0], q[1], o0)),
                         m.F.W(*self.P(q[0], q[1], o1)), m.F.W(*self.P(p[0], p[1], o1))]
                    m.quad(mat, W, self._world(m, (ns, 0, nz)), [(0, o0 / tile), (L / tile, o0 / tile), (L / tile, o1 / tile), (0, o1 / tile)], col)

    def plate(self, m, geom, col, o0=0.0, o1=0.1, mat=PLASTER, tile=4.0):
        """A piece standing out of the wall from o0 to o1."""
        self.panel(m, mat, geom, col, o1, tile)
        self.rims(m, mat, geom, col, o0, o1, tile)

    def box(self, m, s0, s1, z0, z1, col, o1=0.1, o0=0.0, mat=PLASTER):
        self.plate(m, shapely.box(s0, z0, s1, z1), col, o0, o1, mat)

    def fill(self, m, A, cell, geom, o, mat=ATLAS, col=WHITE):
        """The atlas picture `cell` stretched over the box of `geom`, cut to its outline, at o (glass in a reveal)."""
        s0, z0, s1, z1 = geom.bounds
        u0, v0, u1, v1 = A.uv(cell)[0] + A.uv(cell)[2]
        self.panel(m, mat, geom, col, o, uvs=lambda s, z: (u0 + (s - s0) / (s1 - s0) * (u1 - u0), v0 + (z - z0) / (z1 - z0) * (v1 - v0)))

    def wall(self, m, d, A, zones, openings, z_shift=0.0, mat=PLASTER, reveal=0.24, s0=0.0, s1=None, reveal_col=None):
        """The wall from s0 to s1. zones: [(z0, z1, colour)]; openings: [(outline, cell or None)] cut through it, each with
        its reveal and its picture at the bottom of it (into d, without collision, over a solid pane in m)."""
        s1 = self.L if s1 is None else s1
        holes = shapely.unary_union([g for g, _ in openings]) if openings else None
        for z0, z1, col in zones:
            p = shapely.box(s0, z0, s1, z1)
            if holes is not None:
                p = p.difference(holes)
            self.panel(m, mat, p, pl(col))
        for g, cell in openings:
            zc = g.centroid.y
            col = reveal_col or next((c for z0, z1, c in zones if z0 <= zc < z1), zones[-1][2])
            hole = shapely.box(*g.buffer(1.0).bounds).difference(g)
            self.rims(m, mat, hole, pl(col), -reveal, 0.0, holes_only=True)
            if cell:
                self.fill(m, A, cell, g, -reveal)

    def joints(self, m, z0, z1, step, col, holes=None, s0=0.0, s1=None, w=0.045):
        """The horizontal joints of a rusticated plaster: thin dark lines on the wall, open at the `holes`."""
        s1 = self.L if s1 is None else s1
        for z in np.arange(z0 + step, z1 - 0.05, step):
            g = shapely.box(s0, z - w / 2, s1, z + w / 2)
            self.panel(m, PLASTER, g.difference(holes) if holes is not None else g, col, 0.012)

    # -------------------------------------------------------------- stone work
    def frame(self, m, s, z0, w, h, col, b=0.2, o=0.09, sill=True, cornice=False, pediment=None, ears=0.0):
        """The surround of a rectangular window; cornice: a straight hood; pediment 'seg' / 'tri' over it."""
        g = shapely.box(s - w / 2 - b, z0, s + w / 2 + b, z0 + h + b).difference(rect(s, z0 - 1, w, h + 1))
        if ears:
            g = g.union(shapely.box(s - w / 2 - b - ears, z0 + h + b - 0.35, s - w / 2, z0 + h + b)) \
                 .union(shapely.box(s + w / 2, z0 + h + b - 0.35, s + w / 2 + b + ears, z0 + h + b))
        self.plate(m, g, col, 0, o)
        zt = z0 + h + b
        if sill:
            self.box(m, s - w / 2 - b - 0.08, s + w / 2 + b + 0.08, z0 - 0.16, z0, col, o + 0.1)
        if cornice or pediment:
            self.box(m, s - w / 2 - b * 0.6, s + w / 2 + b * 0.6, zt, zt + 0.2, col, o * 0.7)
            self.box(m, s - w / 2 - b - 0.18, s + w / 2 + b + 0.18, zt + 0.2, zt + 0.36, col, o + 0.2)
            zt += 0.36
        if pediment:
            W = w + 2 * b + 0.36
            f = 0.42
            g = arch(s, zt - 0.01, W, f + 0.01, rise=f, n=10) if pediment == "seg" else shapely.Polygon([(s - W / 2, zt), (s + W / 2, zt), (s, zt + f)])
            self.panel(m, PLASTER, g, col, o * 0.6)
            rim = g.difference(shapely.affinity.scale(g, (W - 0.36) / W, 0.62, origin=(s, zt)))
            self.plate(m, rim.difference(shapely.box(s - W, zt - 1, s + W, zt + 0.005)), col, 0, o + 0.2)
        return zt

    def archivolt(self, m, s, z0, w, h, col, width=0.42, o=0.1, key=True, foot=0.0, n=12):
        self.plate(m, head_ring(s, z0, w, h, width, n, foot), col, 0, o)
        r = w / 2 + width - 0.13
        self.plate(m, head_ring(s, z0 + h - r - 1, 2 * r, r + 1, 0.13, n, foot), col, o - 0.02, o + 0.08)
        if key:
            zc = z0 + h
            self.plate(m, shapely.Polygon([(s - 0.17, zc - 0.06), (s + 0.17, zc - 0.06), (s + 0.26, zc + width + 0.12), (s - 0.26, zc + width + 0.12)]),
                       col, 0, o + 0.16)
            self.box(m, s - 0.36, s + 0.36, zc + width + 0.12, zc + width + 0.26, col, o + 0.24)

    def rustic(self, m, s0, s1, z0, z1, col, o=0.12, course=0.52, tooth=0.0, sides=(1, 1)):
        """A pier of stone courses with open joints; tooth: every second course is that much longer to the `sides`."""
        n = max(1, int(round((z1 - z0) / course)))
        c = (z1 - z0) / n
        for i in range(n):
            t = tooth if i % 2 else 0.0
            self.box(m, s0 - t * sides[0], s1 + t * sides[1], z0 + i * c + 0.025, z0 + (i + 1) * c - 0.025, col, o)
        self.box(m, s0, s1, z0, z1, tuple(int(x * 0.82) for x in col), o * 0.55)

    def column(self, m, s, z0, z1, col, r=0.17, o=0.1, k=10):
        """A round column with base and capital, its axis at o."""
        x = lambda z: m.F.W(*self.P(s, z, o))
        m.tube(PLASTER, [x(z0 + 0.3), x(z1 - 0.28)], r, col, k)
        for a, b, w in ((z0, z0 + 0.18, r + 0.1), (z0 + 0.18, z0 + 0.3, r + 0.05), (z1 - 0.28, z1 - 0.16, r + 0.05), (z1 - 0.16, z1, r + 0.12)):
            self.box(m, s - w, s + w, a, b, col, o + w, o - w)


# ------------------------------------------------------------------ mouldings round a footprint
def _offset(P, o, closed=True):
    """The points of the counterclockwise outline P moved out by o (mitred)."""
    P = np.asarray(P, float)
    n = len(P)
    out = []
    for i in range(n):
        ns = []
        for a, b in ((i - 1, i), (i, i + 1)):
            if closed or (a >= 0 and b < n):
                e = P[b % n] - P[a % n]
                e = e / np.hypot(*e)
                ns.append(np.array([e[1], -e[0]]))
        if len(ns) == 2:
            k = 1 + ns[0] @ ns[1]
            v = (ns[0] + ns[1]) / max(k, 0.3)
        else:
            v = ns[0]
        out.append(P[i] + o * v)
    return np.array(out)


def moulding(m, P, profile, col, closed=True, mat=PLASTER, skip=(), tile=4.0):
    """A profile [(out, z)...] from bottom to top swept along the outline P (counterclockwise), mitred at its corners."""
    R = [(_offset(P, o, closed), z) for o, z in profile]
    n = len(P)
    for i in range(n if closed else n - 1):
        if i in skip:
            continue
        j = (i + 1) % n
        e = np.asarray(P[j], float) - np.asarray(P[i], float)
        L = np.hypot(*e)
        nn = np.array([e[1], -e[0]]) / L
        for (A, z0), (B, z1), (o0, _), (o1, _) in zip(R[:-1], R[1:], profile[:-1], profile[1:]):
            dz, do = z1 - z0, o1 - o0
            k = math.hypot(dz, do)
            if k < 1e-6:
                continue
            m.face(mat, (*A[i], z0), (*A[j], z0), (*B[j], z1), (*B[i], z1), (nn[0] * dz / k, nn[1] * dz / k, -do / k), col,
                   uvs=[(0, 0), (L / tile, 0), (L / tile, k / tile), (0, k / tile)])


def band(m, P, z0, z1, o, col, **kw):
    moulding(m, P, [(0, z0), (o, z0), (o, z1), (0, z1)], col, **kw)


def cornice(m, P, z0, z1, o, col, **kw):
    """The eaves cornice / floor cornice: fascia, a sloped cyma and the drip."""
    h = z1 - z0
    moulding(m, P, [(0, z0), (o * 0.25, z0), (o * 0.25, z0 + h * 0.3), (o * 0.45, z0 + h * 0.5), (o * 0.85, z0 + h * 0.62),
                    (o * 0.85, z0 + h * 0.86), (o, z0 + h * 0.9), (o, z1), (0, z1 + 0.02)], col, **kw)


def modillions(m, P, z0, z1, o0, o1, col, pitch=0.62, w=0.2, closed=True, skip=()):
    n = len(P)
    for i in range(n if closed else n - 1):
        if i in skip:
            continue
        sd = Side(P[i], P[(i + 1) % n])
        k = max(1, int(round(sd.L / pitch)))
        for j in range(k):
            s = (j + 0.5) * sd.L / k
            g = shapely.box(s - w / 2, z0, s + w / 2, z1)
            sd.panel(m, PLASTER, g, col, o1)
            c = [(s - w / 2, -1), (s + w / 2, 1)]
            for x, q in c:
                m.quad(PLASTER, [m.F.W(*sd.P(x, z0, o0)), m.F.W(*sd.P(x, z0, o1)), m.F.W(*sd.P(x, z1, o1)), m.F.W(*sd.P(x, z1, o0))],
                       sd._world(m, (q, 0, 0)), [(0, 0)] * 4, col)
            m.quad(PLASTER, [m.F.W(*sd.P(s - w / 2, z0, o0)), m.F.W(*sd.P(s + w / 2, z0, o0)), m.F.W(*sd.P(s + w / 2, z0, o1)), m.F.W(*sd.P(s - w / 2, z0, o1))],
                   (0, 0, -1), [(0, 0)] * 4, col)


def box_outline(u0, u1, v0, v1):
    return [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]


def hip(m, u0, u1, v0, v1, ze, zr, col=(96, 88, 82), over=0.0, trim=(236, 234, 226)):
    """A hipped tile roof (eaves at ze), grown by `over`."""
    m.hip_roof(u0 - over, u1 + over, v0 - over, v1 + over, ze, zr, tint(col, TEGOLE_MEAN), trim, trim)


# ------------------------------------------------------------------ railway pieces
def platform(m, P, z, zb, rng=None, edge=None, coping=0.45, tactile=True, col=WHITE, wells=None):
    """A platform: asphalt top, concrete walls and coping, the white tactile lines. edge: the area of the track edges
    (a shapely polygon; None: all round). wells: the openings of the stairs in it (passaggi.py)."""
    poly = shapely.Polygon(P).buffer(0)
    P = np.array(shapely.geometry.polygon.orient(poly).exterior.coords)[:-1]
    deck(m, poly, z)
    m.ring(STONE_M, P, zb, z, (150, 148, 142))
    rim = poly.difference(poly.buffer(-coping, join_style="mitre"))
    if edge is not None:
        rim = rim.intersection(edge)
    top = poly.difference(rim)
    m_flat(m, ASPHALT, top if wells is None else top.difference(wells), z, col, 4.0)
    m_flat(m, STONE_M, rim, z, (176, 174, 166), 1.0)
    if tactile:
        for a in (0.95, 1.13, 1.31):
            ln = poly.buffer(-a, join_style="mitre").difference(poly.buffer(-a - 0.07, join_style="mitre"))
            m_flat(m, STONE_M, ln if edge is None else ln.intersection(edge), z + 0.012, (226, 226, 220), 1.0)


def deck(m, poly, z):
    """Note a floor of the station: whatever the old level has there goes under it (stazioni_sotto.py). z: a number, or
    z(u, v) for arrays."""
    m.__dict__.setdefault("decks", []).append(Deck(poly, z))


def ramp(m, mat, foot, head, zf, zh, col, tile=4.0, node=1.0, skirt=1.2):
    """A sloped floor from the line foot (a, b) up to the line head (over a, over b) at zh, with skirts at its open sides.
    zf(u, v): the old floor's height along the foot, so the ramp starts flush with it (a number: a level foot).
    Returns the ramp's height(u, v)."""
    a, b, c, d = (np.asarray(p, float) for p in (*foot, *head))
    n = max(1, int(math.ceil(np.hypot(*(b - a)) / node)))
    t = np.linspace(0, 1, n + 1)
    lo, hi = a + t[:, None] * (b - a), c + t[:, None] * (d - c)
    out = (a - c) / np.hypot(*(a - c))
    z = np.array([zf(*(p + 0.15 * out)) for p in lo]) if callable(zf) else np.full(n + 1, float(zf))
    # the inverse of (across, along) -> frame; the ramps are parallelograms
    M = np.linalg.inv(np.stack([b - a, c - a], 1))

    def height(u, v):
        s = (np.asarray(u) - a[0]) * M[0, 0] + (np.asarray(v) - a[1]) * M[0, 1]
        k = np.clip((np.asarray(u) - a[0]) * M[1, 0] + (np.asarray(v) - a[1]) * M[1, 1], 0, 1)
        f = np.interp(s, t, z)
        return f + k * (zh - f)
    deck(m, shapely.Polygon([a, b, d, c]), height)
    P = lambda p, zz: (p[0], p[1], zz)
    for i in range(n):
        m.face(mat, P(lo[i], z[i]), P(lo[i + 1], z[i + 1]), P(hi[i + 1], zh), P(hi[i], zh), (0, 0, 1), col, tile)
        m.face(STONE_M, P(lo[i], z[i] - skirt), P(lo[i + 1], z[i + 1] - skirt), P(lo[i + 1], z[i + 1]), P(lo[i], z[i]), (*out, 0), (150, 148, 142))
    side = (b - a) / np.hypot(*(b - a))
    for p, q, zz, o in ((a, c, z[0], -side), (b, d, z[-1], side)):
        m.face(STONE_M, P(p, zz - skirt), P(q, zh - skirt), P(q, zh), P(p, zz), (*o, 0), (150, 148, 142))
    return height


def m_flat(m, mat, geom, z, col, tile=1.0, up=True):
    for poly in _polys(geom):
        for t in shapely.constrained_delaunay_triangles(poly).geoms:
            c = np.array(t.exterior.coords)[:3]
            m.tri(mat, [m.F.W(p[0], p[1], z) for p in c], (0, 0, 1 if up else -1), [(p[0] / tile, p[1] / tile) for p in c], col)


def canopy(m, d, P, zt, th, columns, zp, col=(92, 84, 78), top=(112, 104, 98), soffit=(196, 192, 184), axis_v=None, arm=3.6,
           lamps=(), steel=(70, 66, 62), purlin=None, beam=0.3):
    """A flat steel canopy: slab P (frame outline) with its top at zt, ribbed soffit, the beam over the columns, an arm at
    each column, light tubes. columns: [(u, v)]; lamps: [v...] lines of tubes along u."""
    poly = shapely.geometry.polygon.orient(shapely.Polygon(P).buffer(0))
    P = np.array(poly.exterior.coords)[:-1]
    zs = zt - th
    m_flat(m, METAL, poly, zt, top)
    m.ring(METAL, P, zs, zt, col)
    m_flat(m, RIB, poly, zs + 0.06, soffit, 1.0, up=False)
    u0, v0, u1, v1 = poly.bounds
    lines = {}
    for u, v in columns:
        lines.setdefault(round(v, 1), []).append(u)
        m.box(METAL, u - 0.1, u + 0.1, v - 0.1, v + 0.1, zp, zs - beam + 0.02, steel, skip=("-z", "+z"))
        m.box(METAL, u - 0.17, u + 0.17, v - 0.17, v + 0.17, zp, zp + 0.12, (120, 118, 112), skip=("-z",))
        # the arm: tapered to its ends
        a0, a1 = max(v0 + 0.25, v - arm), min(v1 - 0.25, v + arm)
        for e in (a0, a1):
            if abs(e - v) < 0.4:
                continue
            for q in (-1, 1):
                m.face(METAL, (u + 0.05 * q, v, zs - beam), (u + 0.05 * q, e, zs - 0.1), (u + 0.05 * q, e, zs + 0.05), (u + 0.05 * q, v, zs + 0.05),
                       (q, 0, 0), steel)
            m.face(METAL, (u - 0.05, v, zs - beam), (u + 0.05, v, zs - beam), (u + 0.05, e, zs - 0.1), (u - 0.05, e, zs - 0.1), (0, 0, -1), steel)
    for v, us in lines.items():
        m.box(METAL, max(u0 + 0.2, min(us) - 3), min(u1 - 0.2, max(us) + 3), v - 0.07, v + 0.07, zs - beam, zs + 0.05, steel, skip=("+z",))
    for v in purlin or ():
        m.box(METAL, u0 + 0.2, u1 - 0.2, v - 0.05, v + 0.05, zs - 0.12, zs + 0.05, steel, skip=("+z",))
    for v in lamps:
        for u in np.arange(u0 + 2.2, u1 - 1.5, 4.5):
            d.box(METAL, u - 0.75, u + 0.75, v - 0.07, v + 0.07, zs - 0.13, zs - 0.03, (250, 250, 240), skip=("+z",))


def profile_roof(m, u0, u1, top, th, col_top, col_edge, soffit, mat_top=METAL):
    """A canopy slab whose cross section is the line `top` [(v, z)...] (v rising), th thick, from u0 to u1."""
    F = m.F
    for (v0, z0), (v1, z1) in zip(top[:-1], top[1:]):
        k = math.hypot(v1 - v0, z1 - z0)
        n = (0, -(z1 - z0) / k, (v1 - v0) / k)
        m.face(mat_top, (u0, v0, z0), (u1, v0, z0), (u1, v1, z1), (u0, v1, z1), n, col_top)
        m.face(RIB, (u0, v0, z0 - th), (u1, v0, z0 - th), (u1, v1, z1 - th), (u0, v1, z1 - th), (0, -n[1], -n[2]), soffit,
               uvs=[(u0, v0), (u1, v0), (u1, v1), (u0, v1)])
        for u, q in ((u0, -1), (u1, 1)):
            m.face(METAL, (u, v0, z0 - th), (u, v1, z1 - th), (u, v1, z1), (u, v0, z0), (q, 0, 0), col_edge)
    for (v, z), q in ((top[0], -1), (top[-1], 1)):
        m.face(METAL, (u0, v, z - th), (u1, v, z - th), (u1, v, z), (u0, v, z), (0, q, 0), col_edge)


def girder(d, A, cell, a, b, z0, z1):
    """A pierced steel girder (a cut-out picture on both faces) from a to b."""
    g = shapely.box(0, z0, float(np.hypot(b[0] - a[0], b[1] - a[1])), z1)
    Side(a, b).fill(d, A, cell, g, 0.02, CUT)
    s = Side(b, a)
    u0, v0, u1, v1 = A.uv(cell)[0] + A.uv(cell)[2]
    s.panel(d, CUT, g, WHITE, 0.02, uvs=lambda x, z: (u1 + (x / s.L) * (u0 - u1), v0 + (z - z0) / (z1 - z0) * (v1 - v0)))


def girder_picture(w, h, kind, col=(58, 74, 84), n=9):
    """'arch': an arched girder, deep at both ends; 'beam': straight; 'arm': a bracket, deep at its left end. Round holes."""
    im = Image.new("RGBA", (w, h), col + (0,))
    d = ImageDraw.Draw(im)
    x = np.linspace(0, w, 40)
    t = x / w
    if kind == "arch":
        lo, hi = h * (0.42 + 0.56 * (2 * t - 1) ** 2), h * (0.02 + 0.16 * (2 * t - 1) ** 2)
    elif kind == "arm":
        lo, hi = h * (0.98 - 0.62 * t ** 0.7), h * (0.55 - 0.52 * t)
    else:
        lo, hi = np.full(40, h * 0.96), np.full(40, h * 0.04)
    d.polygon(list(zip(x, hi)) + list(zip(x[::-1], lo[::-1])), fill=col + (255,))
    for k in range(n):
        q = (k + 0.5) / n
        a, b = np.interp(q, t, hi), np.interp(q, t, lo)
        r = min((b - a) * 0.3, w / n * 0.34)
        d.ellipse([q * w - r, (a + b) / 2 - r, q * w + r, (a + b) / 2 + r], fill=col + (0,))
    li = tuple(min(255, c + 34) for c in col) + (255,)
    d.line(list(zip(x, hi + 3)), fill=li, width=5)
    d.line(list(zip(x, lo - 3)), fill=li, width=5)
    return im


def umbrella(m, u, v, z, r=2.0, col=(92, 92, 96)):
    W = m.F.W
    m.tube(METAL, [W(u, v, z), W(u, v, z + 2.9)], 0.035, (180, 182, 184), 6)
    c = [(u - r, v - r), (u + r, v - r), (u + r, v + r), (u - r, v + r)]
    for i in range(4):
        a, b = W(*c[i], z + 2.35), W(*c[(i + 1) % 4], z + 2.35)
        t = W(u, v, z + 2.95)
        n = np.cross(b - a, t - a)
        n = n if n[2] > 0 else -n
        for q in (1, -1):
            m.tri(METAL, [a, b, t], q * n, [(0, 0)] * 3, col)


def bollard(m, u, v, z, r=0.34, col=(176, 172, 164)):
    """A granite post with a round head."""
    W, k = m.F.W, 10
    prof = [(r, 0), (r, r * 1.0), (r * 0.87, r * 1.5), (r * 0.5, r * 1.87), (0, r * 2)]
    for (r0, z0), (r1, z1) in zip(prof[:-1], prof[1:]):
        for i in range(k):
            a, b = 2 * math.pi * i / k, 2 * math.pi * (i + 1) / k
            P = [W(u + rr * math.cos(t), v + rr * math.sin(t), z + zz) for rr, zz, t in ((r0, z0, a), (r0, z0, b), (r1, z1, b), (r1, z1, a))]
            n = np.mean(P, 0) - W(u, v, z + r * 0.6)
            m.quad(STONE_M, P, n, [(0, 0)] * 4, col)


def two_faced(m, d, A, cell, u, v, z0, w, h, axis="u", th=0.1, col=SIGN_BLUE, back=None, mat=ATLAS):
    """A sign box with its picture on both faces: axis 'u' faces along the track (+u and -u), 'v' across it."""
    if axis == "u":
        m.box(METAL, u - th / 2, u + th / 2, v - w / 2, v + w / 2, z0, z0 + h, col)
        for f, q in (("+u", 1), ("-u", -1)):
            d.picture(mat, u + q * th / 2, v, z0, w, h, f, A, cell if q > 0 or back is None else back, off=0.012)
    else:
        m.box(METAL, u - w / 2, u + w / 2, v - th / 2, v + th / 2, z0, z0 + h, col)
        for f, q in (("+v", 1), ("-v", -1)):
            d.picture(mat, u, v + q * th / 2, z0, w, h, f, A, cell if q > 0 or back is None else back, off=0.012)


def hangers(m, u, v, w, z0, z1, axis="u"):
    for q in (-0.4, 0.4):
        a, b = (u, v + q * w) if axis == "u" else (u + q * w, v)
        m.box(METAL, a - 0.02, a + 0.02, b - 0.02, b + 0.02, z0, z1, (80, 80, 80), skip=("-z", "+z"))


def clock(m, d, A, u, v, z, r=0.42, axis="u"):
    """A round station clock, both faces."""
    W = m.F.W
    e = (0.09, 0) if axis == "u" else (0, 0.09)
    m.tube(METAL, [W(u - e[0], v - e[1], z), W(u + e[0], v + e[1], z)], r, (52, 54, 58), 20)
    for f, q in ((("+u", 1), ("-u", -1)) if axis == "u" else (("+v", 1), ("-v", -1))):
        d.picture(CUT, u + q * e[0], v + q * e[1], z - r, 2 * r, 2 * r, f, A, "clock", off=0.012)


def bench(m, u, v, z, L=1.9, axis="u", col=(150, 60, 44)):
    """A platform bench: back to back slats on two feet."""
    f = (lambda a0, a1, b0, b1: (u + a0, u + a1, v + b0, v + b1)) if axis == "u" else (lambda a0, a1, b0, b1: (u + b0, u + b1, v + a0, v + a1))
    for q in (-L / 2 + 0.25, L / 2 - 0.25):
        m.box(METAL, *f(q - 0.04, q + 0.04, -0.28, 0.28), z, z + 0.42, (90, 92, 94), skip=("-z",))
    for b in (-0.25, -0.08, 0.09):
        m.box(METAL, *f(-L / 2, L / 2, b, b + 0.14), z + 0.42, z + 0.46, col)
    for zz in (0.6, 0.76):
        m.box(METAL, *f(-L / 2, L / 2, 0.24, 0.28), z + zz, z + zz + 0.12, col)


def bins(m, u, v, z):
    for k, c in enumerate(((60, 62, 64), (60, 62, 64), (52, 84, 140))):
        m.box(METAL, u + k * 0.42, u + k * 0.42 + 0.38, v - 0.2, v + 0.2, z + 0.1, z + 1.0, c, skip=("-z",))
        m.box(METAL, u + k * 0.42 + 0.06, u + k * 0.42 + 0.32, v - 0.21, v + 0.21, z + 0.78, z + 0.9, (24, 24, 26), skip=("-z", "+z"))


def machine(m, d, A, u, v, z, facing="+u", cell="ticket"):
    """A ticket machine."""
    m.box(METAL, u - 0.4, u + 0.4, v - 0.4, v + 0.4, z, z + 1.95, (196, 26, 32), skip=("-z",))
    n = {"+u": (0.4, 0), "-u": (-0.4, 0), "+v": (0, 0.4), "-v": (0, -0.4)}[facing]
    d.picture(ATLAS, u + n[0], v + n[1], z + 0.05, 0.76, 1.85, facing, A, cell, off=0.012)


def rail(m, d, pts, z, h=1.05, col=(176, 180, 182), glass=None, A=None, post=1.8):
    """A railing along frame points: posts, a hand rail, two bars; glass: panes (an atlas cell) in place of the bars."""
    for a, b in zip(pts[:-1], pts[1:]):
        sd = Side(a, b)
        n = max(1, int(round(sd.L / post)))
        for i in range(n + 1):
            sd.box(m, i * sd.L / n - 0.025, i * sd.L / n + 0.025, z, z + h, col, 0.025, -0.025, METAL)
        for q in (h,) if glass else (h, h * 0.66, h * 0.34):
            sd.box(m, 0, sd.L, z + q - 0.04, z + q, col, 0.03, -0.03, METAL)
        if glass:
            g = shapely.box(0.05, z + 0.08, sd.L - 0.05, z + h - 0.06)
            sd.fill(d, A, glass, g, 0.012)
            Side(b, a).fill(d, A, glass, g, 0.012)


def stair_well(m, d, A, u0, u1, v0, v1, z, down="+u", glass="railglass"):
    """The head of an underpass stair: the steps going down into the dark, painted on the floor of the well, and a
    glass railing on the three other sides (the level has no underpass to walk through)."""
    W = m.F.W
    c = {"+u": [(u0, v0), (u0, v1), (u1, v1), (u1, v0)], "-u": [(u1, v1), (u1, v0), (u0, v0), (u0, v1)],
         "+v": [(u1, v0), (u0, v0), (u0, v1), (u1, v1)], "-v": [(u0, v1), (u1, v1), (u1, v0), (u0, v0)]}[down]
    d.quad(ATLAS, [W(p[0], p[1], z + 0.02) for p in c], (0, 0, 1), [A.uv("stairs")[k] for k in (0, 1, 2, 3)], WHITE)
    rail(m, d, [c[1], c[2], c[3], c[0]], z, glass=glass, A=A)


def tree(m, u, v, z, rng, h=7.0, r=2.4):
    m.tree(u, v, z, rng, h, r)


# ------------------------------------------------------------------ pictures
def _sign(text, w, h, bg=SIGN_BLUE, fg=WHITE, size=None, font=INTER_B, outline=None):
    return ck.letters(text, w, h, bg + (255,), fg + (255,), font, size or int(h * 0.62), outline=outline)


def glazing(w, h, rng, frame=(48, 54, 60), cols=2, rows=(0.36,), base=(46, 54, 62), sky=46, bar=6, light=0.0):
    """Glass in a dark metal frame: cols panes wide, bars at the fractions `rows` of the height."""
    im = ck.glass(w, h, rng, base=base, sky=sky)
    d = ImageDraw.Draw(im)
    if light:
        for _ in range(int(light * 6)):
            x, y = int(rng.integers(0, w)), int(rng.integers(int(h * 0.3), int(h * 0.6)))
            d.rectangle([x, y, x + 14, y + 5], fill=(232, 210, 160))
    d.rectangle([0, 0, w - 1, h - 1], outline=frame, width=bar + 2)
    for k in range(1, cols):
        d.line([(w * k // cols, 0), (w * k // cols, h)], fill=frame, width=bar)
    for r in rows:
        d.line([(0, int(h * r)), (w, int(h * r))], fill=frame, width=bar)
    return im.convert("RGBA")


def louvre(w, h, col=(226, 224, 216), step=9):
    """Two closed louvred shutters."""
    im = Image.new("RGB", (w, h), col)
    d = ImageDraw.Draw(im)
    dk = tuple(int(c * 0.72) for c in col)
    for x0 in (0, w // 2):
        for y in range(12, h - 10, step):
            d.line([(x0 + 10, y), (x0 + w // 2 - 10, y)], fill=dk, width=3)
        d.rectangle([x0, 0, x0 + w // 2 - 1, h - 1], outline=tuple(int(c * 0.86) for c in col), width=5)
    d.line([(w // 2, 0), (w // 2, h)], fill=(96, 92, 86), width=3)
    return im.convert("RGBA")


def clock_face(n=256):
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = n / 2
    d.ellipse([2, 2, n - 3, n - 3], fill=(250, 250, 248, 255), outline=(60, 62, 66, 255), width=8)
    pt = lambda a, r: (c + r * math.sin(a), c - r * math.cos(a))
    for k in range(60):
        a = 2 * math.pi * k / 60
        d.line([pt(a, c * (0.68 if k % 5 == 0 else 0.82)), pt(a, c * 0.9)], fill=(16, 16, 16, 255), width=10 if k % 5 == 0 else 4)
    for a, r, w, col in ((2 * math.pi * 10.17 / 12, 0.52, 16, (16, 16, 16)), (2 * math.pi * 10 / 60, 0.8, 12, (16, 16, 16)), (2 * math.pi * 37 / 60, 0.55, 5, (214, 26, 32))):
        d.line([pt(a + math.pi, c * 0.16), pt(a, c * r)], fill=col + (255,), width=w)
    x, y = pt(2 * math.pi * 37 / 60, c * 0.55)
    d.ellipse([x - 11, y - 11, x + 11, y + 11], fill=(214, 26, 32, 255))
    return im


def rail_glass():
    """The panes of a glass railing."""
    im = Image.new("RGBA", (128, 96), (150, 178, 176, 255))
    d = ImageDraw.Draw(im)
    for k in range(3):
        d.polygon([(20 + 40 * k, 0), (34 + 40 * k, 0), (4 + 40 * k, 96), (-10 + 40 * k, 96)], fill=(176, 200, 198, 255))
    return im


def rail_pictures(A, rng, name, tracks, sectors="ABCD", operator="SBR CIF FFZ"):
    """The pictures every station has. The railway's name is a parody (michi: all company names), town names stay."""
    f = ck.font
    A.put("name", _sign(name, 900, 150, size=104))
    for t in tracks:
        im = Image.new("RGBA", (300, 150), SIGN_BLUE + (255,))
        d = ImageDraw.Draw(im)
        d.text((80, 75), str(t), font=f(INTER_B, 116), fill=WHITE, anchor="mm")
        d.line([(154, 16), (154, 134)], fill=WHITE, width=5)
        d.text((226, 75), sectors[tracks.index(t) % len(sectors)], font=f(INTER_B, 104), fill=WHITE, anchor="mm")
        A.put(f"track{t}", im)
    im = Image.new("RGBA", (720, 110), (206, 24, 32, 255))
    ck.ctext(ImageDraw.Draw(im), (0, 0, 720, 110), operator, f(INTER_B, 74), WHITE)
    A.put("operator", im)
    A.put("clock", clock_face())
    im = Image.new("RGBA", (420, 236), (20, 24, 70, 255))
    d = ImageDraw.Draw(im)
    y = 10
    for h, to, tr in (("10:12", "Zürich HB", "2"), ("10:18", "Milano Centrale", "3"), ("10:26", "Airolo", "2"), ("10:32", "Chiasso", "1"), ("10:44", "Locarno", "3")):
        d.text((14, y), h, font=f(INTER_B, 28), fill=(255, 236, 120))
        d.text((112, y), to, font=f(INTER_B, 28), fill=WHITE)
        d.text((380, y), tr, font=f(INTER_B, 28), fill=WHITE)
        y += 44
    A.put("departures", im)
    im = Image.new("RGBA", (190, 460), (196, 26, 32, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([22, 60, 168, 190], fill=(36, 60, 120))
    for k in range(4):
        d.rectangle([32, 72 + 28 * k, 158, 92 + 28 * k], fill=(222, 228, 236))
    d.rectangle([22, 210, 90, 280], fill=(40, 42, 46))
    d.rectangle([104, 210, 168, 250], fill=(224, 224, 220))
    d.rectangle([40, 340, 150, 400], fill=(24, 24, 26))
    ck.ctext(d, (0, 8, 190, 52), "Biglietti", f(INTER_B, 30), WHITE)
    A.put("ticket", im)
    im = Image.new("RGBA", (240, 340), (240, 240, 236, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 240, 44], fill=(250, 208, 20))
    ck.ctext(d, (0, 0, 240, 44), "Partenze", f(INTER_B, 28), (20, 20, 20))
    for k in range(34):
        yy = 52 + k * 8
        for x in (10, 68, 126, 184):
            d.line([(x, yy), (x + int(rng.integers(24, 46)), yy)], fill=(90, 90, 96), width=3)
    A.put("timetable", im)
    im = Image.new("RGBA", (128, 256))
    d = ImageDraw.Draw(im)
    for k in range(16):
        g = int(150 * (1 - k / 15) ** 1.4) + 14
        d.rectangle([0, 256 - 16 * (k + 1), 128, 256 - 16 * k], fill=(g, g, int(g * 0.97), 255))
        d.line([(0, 256 - 16 * k - 2), (128, 256 - 16 * k - 2)], fill=(min(255, g + 40),) * 3 + (255,), width=2)
    A.put("stairs", im)
    A.put("railglass", rail_glass())


def rib_tile(n=128):
    """A ribbed sheet, 1 m a tile, ribs along u."""
    y = np.arange(n) / n * 8 % 1
    g = np.where(y < 0.18, 150, np.where(y < 0.3, 205, 235)).astype(np.uint8)
    return Image.fromarray(np.repeat(np.repeat(g[:, None], n, 1)[..., None], 3, -1))


def files_of(A, rng):
    """The texture files of a station: the kit's small ones, the ribs, the opacity of the cut-out pictures (the game's
    materials take the opacity from opacityMap only, never from the colour map's alpha)."""
    files = ck.base_files(rng)
    files["rib"] = rib_tile()
    files["atlas_o.data"] = A.im.getchannel("A")
    return files


def materials(group, rel):
    import bng
    from config import LEVEL_NAME
    t = f"/levels/{LEVEL_NAME}/{rel}/t_{group}_"
    out = ck.materials(group, rel)
    for x in out:
        if x["name"] == f"mp_{group}_cut":
            x["Stages"][0]["opacityMap"] = t + "atlas_o.data.png"
    return out + [bng.material(f"mp_{group}_rib", color_map=t + "rib.png", roughness=0.6, vert_color=True, ground_type="METAL")]
