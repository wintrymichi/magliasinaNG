"""The pieces shared by the parts of Cadenazzo modelled by hand (cadenazzo.py): houses drawn on their surveyed outline,
the portals of the traffic lights of autumn 2026, road signs, lamps, hedges, the pictures of windows and signs.

One frame for everything: u = level x - 5000 (east), v = level y - 17900 (north), z absolute. The main road runs along u.
A house is its outline (counterclockwise) and, for each side of it, the rows of its openings; Side (stazioni_kit) cuts
them into the wall with a reveal. Seen from the street s runs from left to right along a side.
"""
import math

import bng
import case_kit as ck
import numpy as np
import shapely
import stazioni_kit as sk
from case_kit import INTER_B, PLASTER, ROOF, ROOF_TILE, TEGOLE_MEAN, Frame, font, tint
from config import LEVEL_NAME
from PIL import Image, ImageDraw
from shapely.geometry import Polygon, box
from stazioni_kit import CUT, METAL, Side, pl, rect

ORIGIN = (5000.0, 17900.0)
FRAME = Frame(ORIGIN, (ORIGIN[0] + 1.0, ORIGIN[1]))
LEAF, BARK, STONE = "mp_kit_leaf", "mp_kit_bark", "mp_kit_sasso"
GALV = (150, 154, 156)            # galvanised steel
DARK = (52, 55, 60)
ALU = (196, 199, 202)


def ground(root, origin=ORIGIN, area=(40, -85, 1010, 135)):
    """height(u, v): the top of the paved surfaces inside `area` (u0, v0, u1, v1 from the origin), else the terrain."""
    from breno import Ground
    from markings_net import read_items, shape_tris, up_faces
    from road_mesh import TriSurface
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    g = Ground(root, lv)
    T = []
    for grp in ("surfaces", "sidewalks", "islands"):
        f = f"{lv}/main/MissionGroup/roads/{grp}/items.level.json"
        if f in zi.NameToInfo:
            for m, t in shape_tris(zi, lv, read_items(zi, f)).items():
                if not m.startswith(("mp_road_wall", "mp_bridge_parapet", "mp_island_233", "mp_island_pole", "mp_island_bollard")):
                    c = t.mean(1) - np.array([*origin, 0.0])
                    T.append(up_faces(t[(c[:, 0] > area[0]) & (c[:, 0] < area[2]) & (c[:, 1] > area[1]) & (c[:, 1] < area[3])]))
    S = TriSurface(np.concatenate(T)) if T else None

    def height(u, v):
        x, y = origin[0] + float(u), origin[1] + float(v)
        z = float(g(x, y))
        if S is not None:
            h = S.height(x, y, "near", np.array([z + 0.3]))[0]
            if np.isfinite(h) and abs(h - z) < 1.6:
                return float(h)
        return z
    return height


# ------------------------------------------------------------------ houses
def ccw(P):
    return np.array(shapely.geometry.polygon.orient(Polygon(P)).exterior.coords)[:-1]


def sides(P):
    P = ccw(P)
    return [Side(P[i], P[(i + 1) % len(P)]) for i in range(len(P))]


def row(L, n, z, w, h, cell, a=None, b=None):
    """n openings w x h at height z, evenly between a and b (from the left end), as [(outline, cell)]."""
    a = 0.0 if a is None else a
    b = L if b is None else b
    st = (b - a) / n
    return [(rect(a + (i + 0.5) * st, z, w, h), cell[i % len(cell)] if isinstance(cell, (list, tuple)) else cell) for i in range(n)]


def facing(P, d):
    """The index of the longest side of the outline looking to d: 'N', 'S', 'E', 'W'."""
    t = {"N": (0, 1), "S": (0, -1), "E": (1, 0), "W": (-1, 0)}[d]
    S = sides(P)
    k = [(s.L if s.n @ np.array(t) > 0.8 else 0.0) for s in S]
    return int(np.argmax(k))


def house(m, d, A, P, z0, z1, col, openings, plinth=None, base=None, auto=None, reveal=0.16, frame=None, zones=None):
    """The walls of a house on its outline P from z0 (in the ground) to z1. openings: {side index: [(outline, cell)]};
    auto(side, index): the openings of the sides not named; plinth (height, colour); zones: other wall colours
    [(z0, z1, colour)]; frame (colour, width): a flat surround round every opening. Returns the sides."""
    S = sides(P)
    for i, s in enumerate(S):
        op = openings.get(i)
        if op is None:
            op = auto(s, i) if auto and s.L > 3.0 else []
        zn = zones or [(z0, z1, col)]
        s.wall(m, d, A, zn, op, reveal=reveal)
        if plinth:
            h, c = plinth
            g = box(-0.02, z0, s.L + 0.02, h)
            for o, _ in op:
                g = g.difference(o)
            s.plate(d, g, pl(c), 0.0, 0.035)
        if frame:
            c, w = frame
            for o, cell in op:
                if cell:
                    s.plate(d, o.buffer(w, join_style="mitre").difference(o), pl(c), 0.0, 0.03)
    return S


def bx(mesh, s, x0, x1, z0, z1, col, o1=0.1, o0=0.0, mat=METAL):
    """Side.box with its back too: a thing that stands free."""
    s.box(mesh, x0, x1, z0, z1, col, o1, o0, mat)
    Side(s.b, s.a).panel(mesh, mat, box(s.L - x1, z0, s.L - x0, z1), col, -o0)


def balcony(m, d, A, s, a, b, z, out=1.25, h=1.0, slab=(214, 212, 206), panel=(232, 232, 228), cell=None, rail=False, side_walls=False):
    """A balcony on the side s from a to b, its floor at z; panel: the colour of a closed parapet, rail: bars instead."""
    s.box(m, a, b, z - 0.18, z, pl(slab), out, 0.0)
    if rail:
        sk.rail(m, d, [tuple(s.uv(a + 0.04, 0.05)), tuple(s.uv(a + 0.04, out - 0.05)), tuple(s.uv(b - 0.04, out - 0.05)), tuple(s.uv(b - 0.04, 0.05))],
                z, h, panel, post=1.4)
        return
    bx(m, s, a, b, z, z + h, pl(panel), out, out - 0.08, PLASTER)
    for x in (a, b - 0.08):
        bx(m, s, x, x + 0.08, z, z + h, pl(panel), out - 0.08, 0.0, PLASTER)
    s.box(d, a - 0.02, b + 0.02, z + h, z + h + 0.05, ALU, out + 0.03, out - 0.11, METAL)
    if cell:
        s.fill(d, A, cell, box(a, z, b, z + h), out + 0.012)
    if side_walls:
        for x in (a, b - 0.12):
            s.box(m, x, x + 0.12, z, z + 2.7, pl(slab), out, 0.0)


def awning(d, s, a, b, z, out=1.2, drop=0.55, col=(222, 104, 40), valance=0.22):
    """A sun blind on the side s, closed cloth from z down to z - drop."""
    P = lambda x, o, zz: s.P(x, zz, o)
    for q in (1, -1):
        d.face("mp_kit_tenda", P(a, 0.02, z), P(b, 0.02, z), P(b, out, z - drop), P(a, out, z - drop), (0, 0, q), col)
        d.face("mp_kit_tenda", P(a, out, z - drop - valance), P(b, out, z - drop - valance), P(b, out, z - drop), P(a, out, z - drop),
               (*(q * s.n), 0), col)


def flat(m, P, z, parapet=0.35, wall=(226, 226, 222), roof=(150, 148, 142), over=0.0, slab=0.0, edge=(222, 222, 218)):
    """A flat roof; over > 0: a slab standing out of the walls by it, `slab` thick, without a parapet."""
    P = ccw(P)
    if over:
        P = np.array(ccw(Polygon(P).buffer(over, join_style="mitre").exterior.coords[:-1]))
        m.ring(PLASTER, P, z, z + slab, pl(edge))
        m.poly_flat(PLASTER, P, z, False, pl(edge))
        m.flat_roof(P, z + slab, roof, parapet=0.0)
        return
    m.flat_roof(P, z, roof, parapet=parapet, wall_col=wall)


def tile_roof(m, d, P, ze, zr, col, over=0.7, along="u", kind="gable", gable=None, trim=(120, 92, 70), th=0.16):
    """A pitched roof over the box of the outline, turned as its longest side. kind: 'gable', 'hip'."""
    r = Polygon(P).minimum_rotated_rectangle
    c = ccw(r.exterior.coords[:-1])
    e = [np.hypot(*(c[(i + 1) % 4] - c[i])) for i in range(4)]
    i = int(np.argmax(e))
    if (along == "short") != (e[i] == min(e)):
        i = (i + 1) % 4
    a, b = c[i], c[(i + 1) % 4]
    t = (b - a) / np.hypot(*(b - a))
    n = np.array([-t[1], t[0]])
    L, D = float((b - a) @ t), float((c[(i + 2) % 4] - b) @ n)
    W = lambda x, y, z: (*(a + x * t + y * n), z)
    rc = tint(col, TEGOLE_MEAN)
    k = (zr - ze) / (D / 2)
    lo = ze - k * over
    hip = D / 2 if kind == "hip" else 0.0
    if L < D and hip:
        hip = L / 2
    R0, R1 = W(hip if hip else -over, D / 2, zr), W(L - hip if hip else L + over, D / 2, zr)
    E = [W(-over, -over, lo), W(L + over, -over, lo), W(L + over, D + over, lo), W(-over, D + over, lo)]
    up = lambda q, zz: (q[0], q[1], q[2] + zz)

    def slope(Q, along_dir, mat, c, dz, sgn):
        Q = [m.F.W(q[0], q[1], q[2] + dz) for q in Q]
        nn = np.cross(Q[1] - Q[0], Q[2] - Q[0])
        nn = nn * (1 if nn[2] > 0 else -1) * sgn
        T = along_dir[0] * m.F.T + along_dir[1] * m.F.N
        dn = np.array([T[1], -T[0]])
        f = math.hypot(1, k)
        uv = [(float(q[:2] @ T) / ROOF_TILE, float(q[:2] @ dn) * f / ROOF_TILE) for q in Q]
        for j in range(1, len(Q) - 1):
            m.tri(mat, [Q[0], Q[j], Q[j + 1]], nn, [uv[0], uv[j], uv[j + 1]], c)
    faces = [([E[0], E[1], R1, R0], t), ([E[2], E[3], R0, R1], t)]
    if hip:
        faces += [([E[1], E[2], R1], n), ([E[3], E[0], R0], n)]
    for Q, al in faces:
        slope(Q, al, ROOF, rc, 0.0, 1)
        slope(Q, al, PLASTER, pl(trim), -th, -1)
    rim = [(E[0], E[1], -n), (E[2], E[3], n)]
    if hip:
        rim += [(E[1], E[2], t), (E[3], E[0], -t)]
    else:
        rim += [(E[1], R1, t), (R1, E[2], t), (E[3], R0, -t), (R0, E[0], -t)]
        g = pl(gable or (230, 228, 220))
        for x, q in ((0.0, -1), (L, 1)):
            for s0, s1 in ((0, D / 2), (D / 2, D)):
                za, zb = (ze, zr) if s0 == 0 else (zr, ze)
                Q = [W(x, s0, ze - 0.02), W(x, s1, ze - 0.02), W(x, s1, zb - 0.05), W(x, s0, za - 0.05)]
                m.face(PLASTER, *Q, (*(q * t), 0), g, 4.0)
    for p, q, o in rim:
        m.face(PLASTER, up(p, -th), up(q, -th), q, p, (*o, 0), pl(trim))
    # the ridge and the gutters
    if math.dist(R0, R1) > 0.2:                             # a hipped roof over a square has no ridge
        d.tube(ROOF, [m.F.W(*R0), m.F.W(*R1)], 0.11, rc, 6)
    for p, q in ((E[0], E[1]), (E[2], E[3])) + (((E[1], E[2]), (E[3], E[0])) if hip else ()):
        d.tube(METAL, [m.F.W(*up(p, -0.08)), m.F.W(*up(q, -0.08))], 0.07, (128, 108, 92), 6)
    return W, L, D


def chimney(m, u, v, z0, z1, w=0.55, col=(206, 198, 186)):
    m.box(PLASTER, u - w / 2, u + w / 2, v - w / 2, v + w / 2, z0, z1, pl(col), 4.0, skip=("-z",))
    m.box(PLASTER, u - w / 2 - 0.08, u + w / 2 + 0.08, v - w / 2 - 0.08, v + w / 2 + 0.08, z1, z1 + 0.1, pl((160, 150, 140)), 4.0)
    m.box(PLASTER, u - w / 2 + 0.05, u + w / 2 - 0.05, v - w / 2 + 0.05, v + w / 2 - 0.05, z1 + 0.1, z1 + 0.4, pl((120, 84, 66)), 4.0)


def downpipe(d, s, x, z0, z1, col=(150, 140, 130)):
    p = s.uv(x, 0.09)
    d.tube(METAL, [d.F.W(p[0], p[1], z0), d.F.W(p[0], p[1], z1)], 0.05, col, 6)


def letters3d(d, A, s, x, z, w, h, cell, o=0.14):
    """Cut-out letters standing before a facade."""
    s.fill(d, A, cell, box(x - w / 2, z, x + w / 2, z + h), o, CUT)


def flat_sign(m, d, A, s, x, z, w, h, cell, o=0.12, col=(210, 212, 214)):
    bx(m, s, x - w / 2, x + w / 2, z, z + h, col, o, 0.0, METAL)
    s.fill(d, A, cell, box(x - w / 2 + 0.03, z + 0.03, x + w / 2 - 0.03, z + h - 0.03), o + 0.012)


# ------------------------------------------------------------------ the road's furniture
class Way:
    """What a driver sees who drives along t past the point p: r to the right."""

    def __init__(self, p, heading):
        a = math.radians(heading)
        self.p = np.asarray(p, float)
        self.t = np.array([math.sin(a), math.cos(a)])
        self.r = np.array([self.t[1], -self.t[0]])

    def at(self, ahead=0.0, right=0.0):
        return self.p + ahead * self.t + right * self.r

    def side(self, ahead, r0, r1):
        """A Side across the road that faces the driver, from r0 to r1 (left to right)."""
        return Side(self.at(ahead, r0), self.at(ahead, r1))


LAMPS = []          # [(level position of a lens, direction it looks to, 'rosso' | 'giallo' | 'verde', arrow)]: cadenazzo.py


def tube(d, pts, r, col, k=8, mat=METAL):
    d.tube(mat, [d.F.W(*p) for p in pts], r, col, k)


def signal_head(m, d, A, s, x, z, arrow="", board=True, o=0.0, lamps=LAMPS):
    """A head with three 200 mm lenses, its foot at z, on the side s (facing the driver) at x: black housing, backing board
    with the white rim, hoods. The lit lamps are objects of their own (lamps), here the lenses are dark."""
    if board:
        s.plate(m, box(x - 0.3, z - 0.12, x + 0.3, z + 1.12), (236, 236, 234), o - 0.012, o + 0.012, METAL)
        s.panel(d, METAL, box(x - 0.275, z - 0.095, x + 0.275, z + 1.095), (20, 21, 23), o + 0.016)
    bx(m, s, x - 0.15, x + 0.15, z, z + 1.0, (22, 23, 25), o + 0.16, o - 0.12, METAL)
    for k, name in enumerate(("verde", "giallo", "rosso")):
        zc = z + 0.17 + 0.33 * k
        s.fill(d, A, f"lente_{name}{arrow}", box(x - 0.125, zc - 0.125, x + 0.125, zc + 0.125), o + 0.166, CUT)
        # the hood: an upper half tube
        a = np.linspace(-0.25, math.pi + 0.25, 9)
        for a0, a1 in zip(a[:-1], a[1:]):
            q = [(x + 0.135 * math.cos(t), zc + 0.135 * math.sin(t)) for t in (a0, a1)]
            f = [s.P(q[0][0], q[0][1], o + 0.16), s.P(q[1][0], q[1][1], o + 0.16), s.P(q[1][0], q[1][1], o + 0.34), s.P(q[0][0], q[0][1], o + 0.34)]
            am = (a0 + a1) / 2
            nn = math.cos(am) * s.d
            for e in (1, -1):
                d.face(METAL, *f, (e * nn[0], e * nn[1], e * math.sin(am)), (24, 25, 27))
        W = m.F.W(*s.P(x, zc, o + 0.172))
        lamps.append((W, (float(s.n[0]), float(s.n[1])), name, arrow))


def portal(m, d, A, way, z, post_r, end_r, h=5.7, second=False, items=(), post_items=(), second_items=(), back=(), sect=0.2, col=GALV):
    """The square steel portal over the road: its post at post_r (m right of way.p), its beam to end_r, `second`: a post
    there too. items on the beam: [(kind, r, ...)]: ('head', r, arrow), ('sign', r, w, h, cell, zoff); post_items
    the same on the post at heights: ('head', dr, z, arrow), ('sign', dr, z, w, h, cell). z(r): ground heights."""
    q = sect / 2
    lo, hi = min(post_r, end_r), max(post_r, end_r)
    s = way.side(0.0, lo - 1.0, hi + 1.0)
    X = lambda r: r - lo + 1.0
    zt = z(post_r) + h
    bx(m, s, X(lo) - q, X(hi) + q, zt - sect, zt, col, q, -q, METAL)
    for r, it in ((post_r, post_items),) + (((end_r, second_items),) if second else ()):
        zg = z(r)
        bx(m, s, X(r) - q, X(r) + q, zg - 0.3, zt - sect, col, q, -q, METAL)
        bx(m, s, X(r) - 0.24, X(r) + 0.24, zg - 0.1, zg + 0.03, (120, 122, 124), 0.24, -0.24, METAL)
        bx(d, s, X(r) - 0.13, X(r) + 0.13, zg + 0.55, zg + 1.0, (134, 138, 140), 0.13, 0.05, METAL)          # the hatch
        for i in it:
            put(m, d, A, s, X(r) + i[1], zg + i[2], i, o=q + 0.05)
    for i in items:
        r = X(i[1])
        if i[0] == "head":
            signal_head(m, d, A, s, r, zt - 1.3, i[2], o=q + 0.06)
            bx(d, s, r - 0.03, r + 0.03, zt - 1.4, zt + 0.1, (90, 92, 94), q + 0.05, q, METAL)
        else:
            _, _, w, hh, cell, dz = i
            plate_sign(m, d, A, s, r, zt - hh + 0.25 + dz, w, hh, cell, q + 0.06)
    return s, X, zt


def put(m, d, A, s, x, z, i, o):
    if i[0] == "head":
        signal_head(m, d, A, s, x, z, i[3], o=o, board=len(i) < 5)
    else:
        plate_sign(m, d, A, s, x, z, i[3], i[4], i[5], o)


ROUND = ("tondo_", "tri_", "rombo_", "ottagono_")


def plate_sign(m, d, A, s, x, z, w, h, cell, o=0.05):
    """A sign on the side s with a grey back; round and triangular ones as cut-outs."""
    if cell.startswith(ROUND):
        s.fill(d, A, cell, box(x - w / 2, z, x + w / 2, z + h), o + 0.012, CUT)
        sign_back(d, A, Side(s.b, s.a), s.L - x, z, w, h, cell, -o)
        return
    bx(m, s, x - w / 2, x + w / 2, z, z + h, (150, 153, 156), o + 0.01, o - 0.03, METAL)
    s.fill(d, A, cell, box(x - w / 2, z, x + w / 2, z + h), o + 0.022)


def sign_back(d, A, r, x, z, w, h, cell, o):
    """The grey back of a cut-out sign, by its shape."""
    zc = z + h / 2
    if cell.startswith("tri_"):
        g = Polygon([(x - w / 2, z + h * (1 if "giu" in cell else 0)), (x + w / 2, z + h * (1 if "giu" in cell else 0)), (x, z + h * (0 if "giu" in cell else 1))])
        g = g.buffer(-0.05).buffer(0.04)
    elif cell.startswith("rombo_"):
        g = Polygon([(x - w / 2, zc), (x, z), (x + w / 2, zc), (x, z + h)]).buffer(-0.05).buffer(0.04)
    else:
        g = shapely.Point(x, zc).buffer(w / 2 - 0.02, quad_segs=5)
    r.panel(d, METAL, g, (146, 149, 152), o + 0.004)


def pole(m, d, A, way, z, items, h=2.9, right=0.0, ahead=0.0, r=0.038, col=GALV):
    """A round post at way.p with signs [(cell, w, h)] from the top down."""
    s = way.side(ahead, right - 1.0, right + 1.0)
    p = way.at(ahead, right)
    zg = z(*p)
    zz = zg + h
    tube(m, [(p[0], p[1], zg - 0.2), (p[0], p[1], zz)], r, col)
    for cell, w, hh in items:
        zz -= hh + 0.03
        plate_sign(m, d, A, s, 1.0, zz, w, hh, cell, r + 0.02)
    return s


def bollard(m, d, A, u, v, z, h=1.05):
    """The black and yellow post of the splitter islands with the keep-right disc over it."""
    W = m.F.W
    n = 6
    for k in range(n):
        c = (22, 22, 24) if k % 2 == 0 else (246, 200, 24)
        m.tube(METAL, [W(u, v, z + h * k / n), W(u, v, z + h * (k + 1) / n)], 0.14, c, 10)
    m.poly_flat(METAL, [(u + 0.14 * math.cos(t), v + 0.14 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 11)[:-1]], z + h, True, (246, 200, 24))


def lamp(m, d, u, v, z, h=9.0, out=(0.0, 1.0), arm=1.6, col=(132, 137, 140), led=True, two=False):
    """A slender street lamp with a flat head; out: where its arm reaches to."""
    o = np.asarray(out, float) / max(np.hypot(*out), 1e-9)
    W = m.F.W
    m.tube(METAL, [W(u, v, z - 0.2), W(u, v, z + 0.9)], 0.095, col, 8)
    m.tube(METAL, [W(u, v, z + 0.9), W(u, v, z + h)], 0.062, col, 8)
    for q in ((1, -1) if two else (1,)):
        a = np.array([u, v]) + q * o * arm
        m.tube(METAL, [W(u, v, z + h - 0.25), W(u + q * o[0] * arm * 0.35, v + q * o[1] * arm * 0.35, z + h + 0.12), W(*a, z + h + 0.2)], 0.04, col, 6)
        e = np.array([-o[1], o[0]])
        p0, p1 = a - q * o * 0.05, a + q * o * 0.62
        c = [p0 - e * 0.14, p1 - e * 0.14, p1 + e * 0.14, p0 + e * 0.14]
        m.ring(METAL, c, z + h + 0.16, z + h + 0.26, col)
        m.poly_flat(METAL, c, z + h + 0.26, True, col)
        m.poly_flat(METAL, c, z + h + 0.16, False, (236, 236, 226))


def hedge(m, P, z, h, rng, w=0.9, col=(58, 88, 44), step=0.55):
    """A clipped hedge along the points P: a leafy box with an uneven top. z(u, v)."""
    for a, b in zip(P[:-1], P[1:]):
        s = Side(a, b)
        n = max(1, int(s.L / step))
        for i in range(n):
            x0, x1 = i * s.L / n, (i + 1) * s.L / n
            p = s.uv((x0 + x1) / 2)
            zz = z(*p)
            k = 0.88 + 0.24 * rng.random()
            c = tuple(int(q * k) for q in col)
            e, t = rng.uniform(-0.05, 0.05), h + rng.uniform(-0.05, 0.05)
            bx(m, s, x0 - 0.02, x1 + 0.02, zz - 0.2, zz + t, c, w / 2 + e, -w / 2 + e, LEAF)


def shrubs(m, pts, z, rng, r=0.5, col=(66, 96, 50)):
    for u, v in pts:
        k = rng.uniform(0.75, 1.2)
        c = tuple(int(q * rng.uniform(0.8, 1.2)) for q in col)
        m.blob(LEAF, m.F.W(u, v, z(u, v) + r * k * 0.55), (r * k, r * k, r * k * 0.9), c, rng, k=6)


def flag(m, d, u, v, z, h, cols, dr=(1.0, 0.3)):
    """A flag pole with a banner of vertical stripes."""
    W = m.F.W
    m.tube(METAL, [W(u, v, z), W(u, v, z + h)], 0.04, (226, 228, 230), 6)
    e = np.asarray(dr, float) / np.hypot(*dr)
    n = len(cols)
    for i, c in enumerate(cols):
        zz = z + h - 0.15 - 2.6 * i / n
        q = [(u, v, zz - 2.6 / n), (u + e[0] * 0.95, v + e[1] * 0.95, zz - 2.6 / n), (u + e[0] * 0.95, v + e[1] * 0.95, zz), (u, v, zz)]
        for f in (1, -1):
            d.face("mp_kit_tenda", *q, (-f * e[1], f * e[0], 0), c)


def guardrail(m, d, P, z, double=False, col=(164, 168, 170)):
    """The steel barrier: W beam on posts, `double` with a second beam under it. The beam faces the right of P."""
    for a, b in zip(P[:-1], P[1:]):
        s = Side(a, b)
        n = max(1, int(round(s.L / 2.0)))
        for i in range(n):
            x0, x1 = i * s.L / n, (i + 1) * s.L / n
            za, zb = z(*s.uv(x0)), z(*s.uv(x1))
            bx(m, s, x0 - 0.05, x0 + 0.05, za - 0.3, za + (1.05 if double else 0.72), col, 0.0, -0.1, METAL)
            for q in ((0.42, 0.78) if double else (0.44,)):
                prof = ((0.0, 0.0), (0.075, 0.07), (0.01, 0.155), (0.075, 0.24), (0.0, 0.31))
                for (o0, y0), (o1, y1) in zip(prof[:-1], prof[1:]):
                    f = [s.P(x0, za + q + y0, o0 + 0.02), s.P(x1, zb + q + y0, o0 + 0.02), s.P(x1, zb + q + y1, o1 + 0.02), s.P(x0, za + q + y1, o1 + 0.02)]
                    nz = (o0 - o1) / 0.1
                    nn = np.array([*(s.n * 0.8), nz * 0.6])
                    m.face(METAL, *f, tuple(nn), col)
                    d.face(METAL, *f, tuple(-nn), tuple(int(c * 0.8) for c in col))


def car(m, d, A, u, v, z, heading, col, L=4.4, W=1.82, H=1.44, rng=None, low=False):
    """A parked car as a simple body: seen from the road behind the showroom's glass line or in its yard."""
    a = math.radians(heading)
    t, r = np.array([math.sin(a), math.cos(a)]), np.array([math.cos(a), -math.sin(a)])
    H = 1.24 if low else H
    P = lambda x, y, zz: (*(np.array([u, v]) + x * t + y * r), z + zz)
    # stations along the car: x, half width, sill height, belt/bonnet height
    prof = [(-L / 2, 0.80, 0.34, 0.72), (-L / 2 + 0.12, 0.92, 0.24, 0.90 * H / 1.44), (-L * 0.28, 1.0, 0.2, 0.95 * H / 1.44), (L * 0.18, 1.0, 0.2, 0.92 * H / 1.44),
            (L * 0.40, 0.95, 0.22, 0.76 * H / 1.44), (L / 2, 0.78, 0.32, 0.56)]
    h = W / 2
    for (x0, w0, s0, b0), (x1, w1, s1, b1) in zip(prof[:-1], prof[1:]):
        for q in (1, -1):
            m.face(METAL, P(x0, q * w0 * h, s0), P(x1, q * w1 * h, s1), P(x1, q * w1 * h * 0.97, b1), P(x0, q * w0 * h * 0.97, b0), (*(q * r), 0.1), col)
        sl = np.array([*(-(b1 - b0) / (x1 - x0) * t), 1.0])
        m.face(METAL, P(x0, -w0 * h * 0.97, b0), P(x1, -w1 * h * 0.97, b1), P(x1, w1 * h * 0.97, b1), P(x0, w0 * h * 0.97, b0), tuple(sl), col)
    for (x, w, s, b), q in ((prof[0], -1), (prof[-1], 1)):
        m.face(METAL, P(x, -w * h, s), P(x, w * h, s), P(x, w * h * 0.97, b), P(x, -w * h * 0.97, b), (*(q * t), 0), col)
        lc = (236, 238, 240) if q > 0 else (150, 20, 22)
        for y in (-0.62, 0.62):
            d.face(METAL, P(x + q * 0.012, y * h - 0.17, b - 0.18), P(x + q * 0.012, y * h + 0.17, b - 0.18), P(x + q * 0.012, y * h + 0.17, b - 0.06), P(x + q * 0.012, y * h - 0.17, b - 0.06), (*(q * t), 0), lc)
        d.face(METAL, P(x + q * 0.013, -0.26, s + 0.08), P(x + q * 0.013, 0.26, s + 0.08), P(x + q * 0.013, 0.26, s + 0.19), P(x + q * 0.013, -0.26, s + 0.19), (*(q * t), 0), (236, 236, 232))
    # the cabin
    b = prof[2][3]
    c0, c1, t0, t1 = -L * 0.42, L * 0.24, -L * 0.26, L * 0.02
    gl = (26, 30, 36)
    for q in (1, -1):
        m.face(METAL, P(c0, q * 0.93 * h, b - 0.03), P(c1, q * 0.93 * h, b - 0.03), P(t1, q * 0.74 * h, H - 0.05), P(t0, q * 0.74 * h, H - 0.05), (*(q * r), 0.35), gl)
        for x0, x1 in ((c0, t0), (c1, t1), (-L * 0.08, -L * 0.1)):
            d.face(METAL, P(x0 - 0.05, q * 0.94 * h, b - 0.03), P(x0 + 0.05, q * 0.94 * h, b - 0.03), P(x1 + 0.04, q * 0.755 * h, H - 0.05), P(x1 - 0.04, q * 0.755 * h, H - 0.05), (*(q * r), 0.35), col)
    m.face(METAL, P(c0, -0.93 * h, b - 0.03), P(c0, 0.93 * h, b - 0.03), P(t0, 0.74 * h, H - 0.05), P(t0, -0.74 * h, H - 0.05), (*(-t), 0.6), gl)
    m.face(METAL, P(c1, -0.93 * h, b - 0.03), P(c1, 0.93 * h, b - 0.03), P(t1, 0.74 * h, H - 0.05), P(t1, -0.74 * h, H - 0.05), (*t, 0.6), gl)
    m.face(METAL, P(t0 - 0.03, -0.75 * h, H - 0.05), P(t1 + 0.03, -0.75 * h, H - 0.05), P(t1 + 0.03, 0.75 * h, H), P(t0 - 0.03, 0.75 * h, H), (0, 0, 1), col)
    for x in (-L * 0.31, L * 0.31):
        for q in (1, -1):
            a0, a1 = P(x, q * (h - 0.2), 0.32), P(x, q * (h + 0.005), 0.32)
            m.tube(METAL, [m.F.W(*a0), m.F.W(*a1)], 0.32, (22, 22, 24), 12)
            c = m.F.W(*P(x, q * (h + 0.012), 0.32))
            R = q * (r[0] * m.F.T + r[1] * m.F.N)
            Tt = t[0] * m.F.T + t[1] * m.F.N
            ring = [c + 0.21 * (math.cos(k) * np.array([*Tt, 0]) + math.sin(k) * np.array([0, 0, 1])) for k in np.linspace(0, 2 * math.pi, 11)[:-1]]
            for j in range(10):
                d.tri(METAL, [c, ring[j], ring[(j + 1) % 10]], (*R, 0), [(0, 0)] * 3, (168, 172, 176) if j % 2 else (96, 98, 102))


def trailer(m, d, A, u, v, z, heading, cell, col=(238, 238, 234), L=12.6, H=2.75):
    """A parked lorry trailer with its picture on both long sides."""
    a = math.radians(heading)
    t, r = np.array([math.sin(a), math.cos(a)]), np.array([math.cos(a), -math.sin(a)])
    c = np.array([u, v])
    P = [c + x * t + y * r for x, y in ((-L / 2, -1.25), (L / 2, -1.25), (L / 2, 1.25), (-L / 2, 1.25))]
    for s in sides(P):
        s.panel(m, METAL, box(0, z + 1.15, s.L, z + 1.15 + H), col)
        bx(m, s, 0, s.L, z + 1.0, z + 1.15, (60, 62, 66), 0.02, -0.02, METAL)
        if s.L > 5:
            s.fill(d, A, cell, box(0.05, z + 1.2, s.L - 0.05, z + 1.1 + H), 0.012)
    m.poly_flat(METAL, ccw(P), z + 1.15 + H, True, col)
    m.poly_flat(METAL, ccw(P), z + 1.0, False, (60, 62, 66))
    for x in (-L * 0.36, -L * 0.25, -L * 0.14):
        for y in (-1.0, 1.0):
            p0, p1 = c + x * t + (y - 0.17) * r, c + x * t + (y + 0.17) * r
            m.tube(METAL, [m.F.W(*p0, z + 0.5), m.F.W(*p1, z + 0.5)], 0.5, (24, 24, 26), 12)
    for y in (-0.8, 0.8):
        p = c + L * 0.3 * t + y * r
        m.box(METAL, p[0] - 0.06, p[0] + 0.06, p[1] - 0.06, p[1] + 0.06, z, z + 1.0, (70, 72, 76))


def billboard(m, d, A, u, v, z, heading, cell, w=2.75, h=1.35, foot=0.9, col=(206, 208, 210)):
    """A poster board on two posts, the picture towards who drives along `heading`."""
    way = Way((u, v), heading)
    s = way.side(0.0, -w / 2, w / 2)
    for x in (0.25, w - 0.25):
        bx(m, s, x - 0.04, x + 0.04, z - 0.2, z + foot + h, col, -0.02, -0.1, METAL)
    bx(m, s, -0.05, w + 0.05, z + foot - 0.05, z + foot + h + 0.05, col, 0.03, -0.03, METAL)
    s.fill(d, A, cell, box(0, z + foot, w, z + foot + h), 0.042)


def bins(m, u, v, z, along=(1.0, 0.0), n=3, col=(46, 96, 60)):
    """Green wheeled bins in a row."""
    e = np.asarray(along, float) / np.hypot(*along)
    for i in range(n):
        s = Side(np.array([u, v]) + e * (i * 1.45), np.array([u, v]) + e * (i * 1.45 + 1.25))
        bx(m, s, 0, 1.25, z + 0.12, z + 1.12, col, 0.45, -0.45, METAL)
        bx(m, s, -0.03, 1.28, z + 1.12, z + 1.24, tuple(int(c * 0.8) for c in col), 0.48, -0.48, METAL)


# ------------------------------------------------------------------ pictures
def finestra(w, h, rng, frame=(238, 238, 234), leaves=2, blind=0.0, blind_col=(226, 226, 220), curtain=0.0, base=(44, 54, 64), sky=60, bar=5, trans=0.0):
    """A window: glass, frame, leaves; blind: the share of it behind a roller blind."""
    im = Image.new("RGBA", (w, h), frame + (255,))
    g = ck.glass(w - 2 * bar, h - 2 * bar, rng, base=base, sky=sky)
    k = ImageDraw.Draw(g)
    if curtain:
        cw = int(g.size[0] * curtain)
        for x in (0, g.size[0] - cw):
            k.rectangle([x, 0, x + cw, g.size[1]], fill=(168, 170, 168))
            for i in range(x, x + cw, 5):
                k.line([(i, 0), (i, g.size[1])], fill=(142, 146, 146))
    im.paste(g, (bar, bar))
    d = ImageDraw.Draw(im)
    for i in range(1, leaves):
        d.rectangle([w * i // leaves - bar, 0, w * i // leaves + bar, h], fill=frame)
        d.line([(w * i // leaves, 0), (w * i // leaves, h)], fill=tuple(int(c * 0.7) for c in frame), width=1)
    if trans:
        d.rectangle([0, int(h * trans) - 3, w, int(h * trans) + 3], fill=frame)
    if blind:
        y1 = int(h * blind)
        d.rectangle([0, 0, w, y1], fill=blind_col)
        for y in range(4, y1, 5):
            d.line([(0, y), (w, y)], fill=tuple(int(c * 0.86) for c in blind_col), width=1)
        d.line([(0, y1), (w, y1)], fill=tuple(int(c * 0.55) for c in blind_col), width=3)
    return im


def dentro(d, size, rng):
    """What is seen of a shop through its glass by day: a dim room, shelves in muted tones, a row of lights."""
    w, h = size
    for x in range(int(rng.integers(6, 30)), w, 58):
        d.rectangle([x, int(h * 0.1), x + 30, int(h * 0.115)], fill=(206, 208, 200))
    for i in range(3):
        y = int(h * (0.5 + 0.16 * i))
        d.rectangle([0, y, w, y + 2], fill=(92, 94, 94))
        x = int(rng.integers(0, 14))
        while x < w:
            q, t = int(rng.integers(6, 20)), int(rng.integers(8, max(9, int(h * 0.1))))
            c = rng.integers(58, 128)
            if rng.random() < 0.72:
                d.rectangle([x, y - t, x + q, y - 1], fill=tuple(int(np.clip(c + v, 40, 150)) for v in rng.integers(-16, 17, 3)))
            x += q + int(rng.integers(1, 9))


def vetrina(w, h, rng, frame=(40, 42, 46), panes=2, inside=dentro, base=(52, 58, 62), sky=30, trans=0.0, posters=()):
    im = ck.curtain_cell(w, h, rng, frame=frame, mull=panes, trans=trans or None, base=base, sky=sky, inside=inside)
    d = ImageDraw.Draw(im)
    for (x0, y0, x1, y1), c in posters:
        d.rectangle([w * x0, h * y0, w * x1, h * y1], fill=c, outline=(250, 250, 250), width=2)
        d.rectangle([w * (x0 + 0.02), h * (y0 + 0.05), w * (x1 - 0.02), h * (y0 + (y1 - y0) * 0.4)], fill=tuple(min(255, q + 60) for q in c))
    return im


def testo(text, w, h, bg, fg, size, fnt=INTER_B, spacing=0, border=None, align="mm", x=None):
    im = Image.new("RGBA", (w, h), bg)
    d = ImageDraw.Draw(im)
    if border:
        d.rounded_rectangle([3, 3, w - 4, h - 4], 8, outline=border, width=4)
    L = text.split("\n")
    for i, t in enumerate(L):
        y = h * (i + 0.5) / len(L)
        if spacing:
            ck.ctext(d, (0, y - 1, w, y + 1), t, font(fnt, size), fg, spacing=spacing)
        else:
            d.text((x if x is not None else w / 2, y), t, font=font(fnt, size), fill=fg, anchor=align)
    return im


SIGN_BLUE = (0, 80, 158)
RED_H = (208, 22, 32)


def freccia(d, x, y, s, kind, col=(255, 255, 255), w=None):
    """A sign's arrow centred on (x, y), s px high: 'su', 'giu', 'sx', 'dx', 'su_dx', 'su_sx'."""
    w = w or s * 0.16
    if kind in ("su", "giu", "sx", "dx"):
        P = [(-w / 2, s / 2), (-w / 2, -s * 0.1), (-s * 0.3, s * 0.12), (-s * 0.3, -s * 0.14), (0, -s / 2), (s * 0.3, -s * 0.14), (s * 0.3, s * 0.12),
             (w / 2, -s * 0.1), (w / 2, s / 2)]
        a = {"su": 0, "dx": math.pi / 2, "giu": math.pi, "sx": -math.pi / 2}[kind]
        d.polygon([(x + p * math.cos(a) - q * math.sin(a), y + p * math.sin(a) + q * math.cos(a)) for p, q in P], fill=col)
    else:
        k = 1 if kind == "su_dx" else -1
        freccia(d, x - k * s * 0.12, y, s, "su", col, w)
        d.line([(x - k * s * 0.12, y + s * 0.4), (x - k * s * 0.12, y + s * 0.18), (x + k * s * 0.3, y + s * 0.18)], fill=col, width=int(w), joint="curve")
        d.polygon([(x + k * s * 0.24, y), (x + k * s * 0.24, y + s * 0.36), (x + k * s * 0.52, y + s * 0.18)], fill=col)


def pill(d, x, y, t, h, bg, fg=(255, 255, 255), border=(255, 255, 255)):
    f = font(INTER_B, int(h * 0.72))
    w = d.textlength(t, font=f) + h * 0.5
    d.rounded_rectangle([x, y, x + w, y + h], h * 0.16, fill=bg, outline=border, width=max(2, int(h * 0.06)))
    d.text((x + w / 2, y + h / 2), t, font=f, fill=fg, anchor="mm")
    return x + w + h * 0.2


def cartello_corsia(w, h, rows, arrow="giu", ax=None):
    """A blue sign of the main roads: rows [(kind, text)] with 'num' for the road number, and an arrow."""
    im = Image.new("RGBA", (w, h), SIGN_BLUE + (255,))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([4, 4, w - 5, h - 5], 14, outline=(255, 255, 255), width=5)
    y = h * 0.1
    rh = h * (0.6 if arrow == "giu" else 0.8) / max(len(rows), 1)
    x0 = w * 0.08 if arrow in ("giu", None) or (ax or 1) > 0.5 else w * 0.32
    for kind, t in rows:
        if kind == "num":
            x = x0
            for q in t:
                g = q.startswith("E")
                x = pill(d, x, y + rh * 0.12, q, rh * 0.72, (0, 130, 70) if g else SIGN_BLUE)
        else:
            s = int(rh * 0.7)
            while d.textlength(t, font=font(INTER_B, s)) > w - x0 - w * 0.06:
                s -= 2
            d.text((x0, y + rh / 2), t, font=font(INTER_B, s), fill=(255, 255, 255), anchor="lm")
        y += rh
    if arrow == "giu":
        freccia(d, w * (ax or 0.5), h * 0.81, h * 0.27, "giu")
    elif arrow:
        freccia(d, w * (ax or 0.16), h * 0.5, h * 0.55, arrow)
    return im


def _ss(n):
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    return im, ImageDraw.Draw(im)


def segnali(A):
    """The round, triangular and square signs of the crossings."""
    n = 256
    im, d = _ss(n)                                                    # roundabout: blue disc, three white arrows
    d.ellipse([2, 2, n - 3, n - 3], fill=(255, 255, 255, 255))
    d.ellipse([9, 9, n - 10, n - 10], fill=SIGN_BLUE + (255,))
    for k in range(3):
        a0 = 120 * k - 60
        d.arc([62, 62, n - 62, n - 62], a0, a0 + 78, fill=(255, 255, 255), width=22)
        a = math.radians(a0)
        c = (n / 2 + 55 * math.cos(a), n / 2 + 55 * math.sin(a))
        t = (math.sin(a), -math.cos(a))
        r = (math.cos(a), math.sin(a))
        d.polygon([(c[0] + t[0] * 34, c[1] + t[1] * 34), (c[0] + r[0] * 28, c[1] + r[1] * 28), (c[0] - r[0] * 28, c[1] - r[1] * 28)], fill=(255, 255, 255))
    A.put("tondo_rotonda", im)
    im, d = _ss(n)                                                    # give way
    d.polygon([(4, 18), (n - 4, 18), (n / 2, n - 14)], fill=RED_H + (255,))
    d.polygon([(44, 42), (n - 44, 42), (n / 2, n - 62)], fill=(255, 255, 255))
    A.put("tri_giu", im)
    im, d = _ss(n)                                                    # keep right
    d.ellipse([2, 2, n - 3, n - 3], fill=(255, 255, 255, 255))
    d.ellipse([9, 9, n - 10, n - 10], fill=SIGN_BLUE + (255,))
    k = im.rotate(0)
    q = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    freccia(ImageDraw.Draw(q), n / 2, n / 2, 176, "giu", w=34)
    q = q.rotate(45, resample=Image.BICUBIC)
    k.alpha_composite(q)
    A.put("tondo_destra", k)
    im, d = _ss(n)                                                    # main road
    d.polygon([(n / 2, 3), (n - 3, n / 2), (n / 2, n - 3), (3, n / 2)], fill=(250, 250, 248, 255), outline=(60, 60, 60))
    d.polygon([(n / 2, 44), (n - 44, n / 2), (n / 2, n - 44), (44, n / 2)], fill=(250, 196, 20))
    A.put("rombo_principale", im)
    im, d = _ss(n)                                                    # no right turn
    d.ellipse([2, 2, n - 3, n - 3], fill=(252, 252, 250, 255), outline=RED_H, width=28)
    d.line([(108, 190), (108, 112), (160, 112)], fill=(20, 20, 20), width=20, joint="curve")
    d.polygon([(154, 84), (154, 140), (196, 112)], fill=(20, 20, 20))
    d.line([(58, 58), (198, 198)], fill=RED_H, width=20)
    A.put("tondo_no_destra", im)
    im, d = _ss(n)
    d.ellipse([2, 2, n - 3, n - 3], fill=(252, 252, 250, 255), outline=RED_H, width=30)
    d.text((n / 2, n / 2), "50", font=font(INTER_B, 118), fill=(16, 16, 16), anchor="mm")
    A.put("tondo_50", im)
    im = Image.new("RGBA", (n, n), SIGN_BLUE + (255,))
    d = ImageDraw.Draw(im)
    d.rectangle([5, 5, n - 6, n - 6], outline=(255, 255, 255), width=6)
    d.polygon([(n / 2, 26), (n - 34, n - 34), (34, n - 34)], fill=(255, 255, 255))
    d.ellipse([118, 82, 142, 106], fill=(16, 16, 16))
    for a, b in (((130, 104), (124, 150)), ((124, 150), (96, 200)), ((124, 150), (150, 200)), ((128, 116), (100, 140)), ((128, 116), (152, 138))):
        d.line([a, b], fill=(16, 16, 16), width=13)
    A.put("pedoni", im)
    # the lenses of the lights, dark
    for name, c in (("rosso", (92, 14, 12)), ("giallo", (104, 70, 10)), ("verde", (10, 74, 52))):
        for ar in ("", "_sx", "_dx", "_su"):
            im, d = _ss(128)
            d.ellipse([3, 3, 124, 124], fill=(10, 10, 11, 255))
            d.ellipse([10, 10, 117, 117], fill=c + (255,) if not ar else (16, 16, 17, 255))
            if ar:
                freccia(d, 64, 64, 84, {"_sx": "sx", "_dx": "dx", "_su": "su"}[ar], c)
            d.ellipse([30, 22, 60, 44], fill=tuple(min(255, q + 40) for q in c) + (255,))
            A.put(f"lente_{name}{ar}", im)


def files_of(A, rng):
    """The texture files of a group: the station kit's and smooth stone."""
    import facciate
    if A.y + A.row > A.S:
        raise ValueError(f"the pictures need {A.y + A.row} px, the atlas has {A.S}")
    out = sk.files_of(A, rng)
    out["sasso"] = facciate.files(rng)["sasso"]
    return out


def materials(group, rel):
    L = f"/levels/{LEVEL_NAME}/{rel}"
    t = lambda k: f"{L}/t_{group}_{k}.png"
    return sk.materials(group, rel) + [
        bng.material(f"mp_{group}_sasso", color_map=t("sasso"), roughness=0.85, vert_color=True, ground_type="ASPHALT"),
        bng.material(f"mp_{group}_tenda", color_map=t("white"), roughness=0.85, vert_color=True, double_sided=True, ground_type="GRASS"),
    ]
