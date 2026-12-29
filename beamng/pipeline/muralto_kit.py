"""What the houses round the station of Locarno share (2026-12-28, michi: "puoi modellare manualmente anche locarno vicino alla stazione"; step
"muralto"; the station stands in Muralto): the frame, the survey data, arcades on granite columns, posts with a fascia, pediments.

The place: u = level x + 5600 (east), v = level y - 19950 (north), z absolute.
"""
import airolo_kit as ak
import cadenazzo_kit as cz
import numpy as np
import shapely
from gottardo_kit import METAL, SMOOTH, hue
from shapely.geometry import Polygon, box
from stazioni_kit import CUT, PLASTER, Side, arch, head_ring, m_flat, pl

MURALTO = ak.Paese((-5600.0, 19950.0), "muralto_case.json")
uv = MURALTO.uv
GRANITE, IRON = (172, 170, 164), (52, 52, 54)


def floor(m, poly, z, col=(168, 164, 156), below=0.9):
    """A paved floor with its edges down into the ground."""
    m_flat(m, SMOOTH, poly, z, hue(SMOOTH, col), 2.0)
    c = np.array(shapely.geometry.polygon.orient(poly).exterior.coords)
    for a, b in zip(c[:-1], c[1:]):
        s = Side(a, b)
        s.panel(m, SMOOTH, box(0, z - below, s.L, z), hue(SMOOTH, tuple(int(x * 0.86) for x in col)), 0.0, 2.0)


def column(m, p, z0, z1, r=0.19):
    """A round granite column with its foot and its slab."""
    u, v = p
    g = hue(SMOOTH, GRANITE)
    m.box(SMOOTH, u - r - 0.07, u + r + 0.07, v - r - 0.07, v + r + 0.07, z0 - 0.3, z0 + 0.2, g, skip=("-z",))
    m.tube(SMOOTH, [m.F.W(u, v, z0 + 0.2), m.F.W(u, v, z1 - 0.2)], r, g, 10)
    m.box(SMOOTH, u - r - 0.1, u + r + 0.1, v - r - 0.1, v + r + 0.1, z1 - 0.2, z1, g)


def bays(L, n, pier=0.45, end=0.6):
    """[(middle, width)] of n equal arches in a wall L long."""
    w = (L - 2 * end - (n - 1) * pier) / n
    return [(end + w / 2 + i * (w + pier), w) for i in range(n)]


def arcade(m, d, A, s, plan, z0, spring, top, col, depth, inside=(228, 210, 184), rosette=None, trim=GRANITE, ends=(True, True), blind=None):
    """The front of an arcade on the Side s: round arches on columns, the wall over them up to top, its back, the ceiling `depth` deep."""
    holes = shapely.unary_union([arch(x, spring - 0.6, w, 0.6 + w / 2, n=12) for x, w in plan])
    wall = box(0, spring, s.L, top).difference(holes)
    s.panel(m, PLASTER, wall, pl(col))
    s.rims(m, PLASTER, wall.intersection(box(0.01, spring - 1, s.L - 0.01, top - 0.02)), pl(inside), -0.45, 0.0)
    r = Side(s.uv(s.L, -0.45), s.uv(0, -0.45))
    r.panel(m, PLASTER, shapely.affinity.scale(wall, -1, 1, origin=(s.L / 2, 0)), pl(inside))
    for x, w in plan:
        s.plate(d, head_ring(x, spring, w, w / 2, 0.16, n=12), hue(SMOOTH, trim), 0.0, 0.03, SMOOTH)
    edge = [0.0] + [v for x, w in plan for v in (x - w / 2, x + w / 2)] + [s.L]
    for i, (a, b) in enumerate(zip(edge[0::2], edge[1::2])):
        if i == 0 and not ends[0] or i == len(plan) and not ends[1]:
            continue
        if b - a > 0.9:                                           # a pier
            s.box(m, a, b, z0 - 0.3, spring, pl(col), 0.0, -0.45)
            Side(s.uv(b, -0.45), s.uv(a, -0.45)).panel(m, PLASTER, box(0, z0 - 0.3, b - a, spring), pl(inside))
            s.box(d, a - 0.05, b + 0.05, spring - 0.22, spring, hue(SMOOTH, trim), 0.06, -0.5, SMOOTH)
        else:
            column(m, s.uv((a + b) / 2, -0.23), z0, spring)
        if rosette and 0 < i < len(plan):
            s.fill(d, A, rosette, shapely.Point((a + b) / 2, top - 0.72).buffer(0.4, 6), 0.012, CUT)
    if blind:
        for i, (x, w) in enumerate(plan):
            c = blind[i % len(blind)]
            if isinstance(c, str):
                s.fill(d, A, c, arch(x, spring - 0.25, w, 0.25 + w / 2, n=12), -0.2)
            elif c:
                s.panel(d, "mp_kit_tenda", arch(x, spring - 0.25, w, 0.25 + w / 2, n=12), c, -0.2)
    q = Polygon([s.uv(0), s.uv(s.L), s.uv(s.L, -depth), s.uv(0, -depth)])
    m_flat(m, PLASTER, q, spring + max(w for _, w in plan) / 2 + 0.05, pl(inside), 4.0, up=False)


def pediment(d, s, x, z, w, col, kind="tri", h=0.38):
    """A window's hood: a moulding and a triangle or an arc over it."""
    g = Polygon([(x - w / 2, z + 0.14), (x + w / 2, z + 0.14), (x, z + 0.14 + h)]) if kind == "tri" else arch(x, z + 0.13, w, h, rise=h - 0.02, n=6)
    s.plate(d, g, pl(col), 0.0, 0.1)
    s.box(d, x - w / 2 - 0.06, x + w / 2 + 0.06, z, z + 0.15, pl(col), 0.17)


def stripes(d, s, a, b, z, out, drop, cols, n):
    """An awning in stripes."""
    for i in range(n):
        cz.awning(d, s, a + i * (b - a) / n, a + (i + 1) * (b - a) / n, z, out, drop, cols[i % len(cols)])


__all__ = ["GRANITE", "IRON", "METAL", "MURALTO", "arcade", "bays", "column", "floor", "pediment", "stripes", "uv"]
