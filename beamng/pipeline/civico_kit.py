"""A building of many flat-roofed blocks from one plan (Ospedale Civico of Lugano, 2026-12-26): blocks(...) gives every
block's outline in the frame of the building and the height of its roof; walls are drawn only where nothing higher stands
before them, roofs only where nothing higher stands on them. What a wall looks like is a function draw(Side)."""
import numpy as np
import shapely
from shapely.geometry import Polygon, box
import case_kit as kit
import facciate as fc
from breno import Frame

METAL, ATLAS, CUT = "mp_kit_metal", "mp_kit_atlas", "mp_kit_cut"
STEP = 0.5                                                   # m: how finely the height before a wall is read


class Block:
    """poly: frame points; top: the roof (the parapet stands over it); draw(side): its walls; roof: colour or None;
    under: the block starts at this height over the open air (a bridge, a canopy), None = from the ground."""

    def __init__(self, name, poly, top, draw, roof=(150, 126, 108), parapet=0.45, under=None, mat=kit.FLAT_MAT):
        self.name, self.top, self.draw, self.roof, self.parapet, self.under, self.mat = name, top, draw, roof, parapet, under, mat
        self.poly = poly if hasattr(poly, "area") else Polygon(poly)


class Side:
    """One run of a wall that can be seen: u from 0 to L seen along the block's outline, the outside at +v; z0 the height
    before it, z1 the top of the parapet. first/last: it ends at a corner of the block (not at a higher neighbour)."""

    def __init__(self, m, d, A, block, a, b, z0, z1, k, ground, first, last):
        self.m, self.d, self.A, self.block, self.a, self.b, self.z0, self.z1, self.k = m, d, A, block, a, b, z0, z1, k
        self.L, self.ground, self.ground_z, self.first, self.last = float(np.hypot(*np.subtract(b, a))), ground[0], ground[1], first, last

    def wall(self, holes, col, mat, z0=None, z1=None, u0=0.0, u1=None, v=0.0, tile=3.0, rim=None):
        """The wall with its openings [(shape, cell or None, depth)]; the glass stands `depth` m back."""
        z0, z1, u1 = self.z0 if z0 is None else z0, self.z1 if z1 is None else z1, self.L if u1 is None else u1
        body = box(u0, z0, u1, z1)
        f = fc.Front(self.m, self.d, self.A, self.L, z0, z1)
        cuts = [h[0] for h in holes]
        f.plate(self.m, mat, body.difference(shapely.union_all(cuts)) if cuts else body, v, col, tile)
        for h, cell, dep in holes:
            f.rim(self.m, mat, h.intersection(body).exterior.coords, v - dep, v, rim or col, inward=True, tile=tile)
            if cell:
                self.pane(h, cell, v - dep)

    def pane(self, h, cell, v):
        a, b, c, e = h.bounds
        self.m.picture(ATLAS, (a + c) / 2, v, b, c - a, e - b, "+v", self.A, cell, off=0.0)

    def bar(self, mat, u0, u1, z0, z1, out, col, tile=3.0, v=0.0, mesh=None):
        (mesh or self.d).box(mat, u0, u1, v, v + out, z0, z1, col, tile, skip=("-v",))


def height(blocks, u, v, but=None):
    """The highest roof over the points of the plan (nan where only the ground is)."""
    out = np.full(np.shape(u), np.nan)
    for b in blocks:
        if b is not but and b.under is None:
            k = shapely.contains_xy(b.poly, u, v)
            out[k] = np.fmax(out[k], b.top)
    return out


def runs(blocks, b, F, g):
    """[(a, b, height before the wall, is it ground, at a corner, at a corner, number)] of the walls of b that show."""
    P = np.array(b.poly.exterior.coords)[:-1]
    rings = [P if not b.poly.exterior.is_ccw else P[::-1]]   # clockwise: the outside on the left
    rings += [np.array(r.coords)[:-1] if r.is_ccw else np.array(r.coords)[:-1][::-1] for r in b.poly.interiors]
    out, k = [], 0
    for R in rings:
        for p, q in zip(R, np.roll(R, -1, 0)):
            L = float(np.hypot(*(q - p)))
            t, n = (q - p) / L, np.array([-(q - p)[1], (q - p)[0]]) / L
            m = max(1, int(np.ceil(L / STEP)))
            s = (np.arange(m) + 0.5) * L / m
            C = p + s[:, None] * t + 0.3 * n
            h = height(blocks, C[:, 0], C[:, 1], b)
            I = C - 0.35 * n                                 # a higher block up to this very edge has its own wall here
            h = np.where(np.nan_to_num(height(blocks, I[:, 0], I[:, 1], b), nan=-1e3) > b.top + 0.05, 1e4, h)
            i = 0
            while i < m:
                j = i
                while j < m and (h[j] == h[i] or np.isnan(h[j]) and np.isnan(h[i])):
                    j += 1
                a, e = p + t * (i * L / m), p + t * (j * L / m)
                earth = bool(np.isnan(h[i]))
                z = h[i]
                if earth:
                    W = F.W(C[i:j, 0], C[i:j, 1], 0.0)
                    z = min(g(x, y) for x, y in W[:, :2])
                if b.under is not None:
                    z, earth = max(z, b.under), False
                if z < b.top - 0.05:
                    out.append((a, e, float(z), earth, i == 0, j == m, k))
                i, k = j, k + 1
    return out


def build(blocks, m, d, A, F, g, cope=(168, 166, 160), wall_col=(214, 208, 192), stone=fc.PLASTER):
    """All the blocks into the meshes m (solid) and d (decor)."""
    for b in blocks:
        for a, e, z, earth, first, last, k in runs(blocks, b, F, g):
            fr = Frame(tuple(F.W(*a, 0)[:2]), tuple(F.W(*e, 0)[:2]))
            m.F = d.F = fr
            z0 = z - (1.2 if earth else 0.0 if b.under is not None else 0.05)
            b.draw(Side(m, d, A, b, a, e, z0, b.top + b.parapet, k, (earth, z), first, last))
        m.F = d.F = F
        higher = shapely.union_all([o.poly for o in blocks if o is not b and o.top > b.top and o.under is None] or [Polygon()])
        rest = b.poly.difference(higher.buffer(0.02))
        if b.under is not None:
            for q in getattr(b.poly, "geoms", [b.poly]):
                flat(m, stone, q, b.under, False, wall_col, 3.0)
        if b.roof is None:
            continue
        for q in getattr(rest, "geoms", [rest]):
            if q.geom_type != "Polygon" or q.area < 0.05:
                continue
            flat(m, b.mat, q, b.top, True, kit.tint(b.roof, kit.FLAT_MEAN) if b.mat == kit.FLAT_MAT else b.roof, 4.0)
        if b.parapet > 0.1:                                  # the parapet: its inner face and the coping on the free edges
            edge = b.poly.boundary.difference(higher.buffer(0.3)).buffer(0.3, cap_style="flat", join_style="mitre").intersection(rest)
            for q in getattr(edge, "geoms", [edge]):
                if q.geom_type == "Polygon" and q.area > 0.1:
                    flat(m, METAL, q, b.top + b.parapet, True, cope, 1.0)
                    for r in (q.exterior, *q.interiors):
                        C = np.array(r.coords)
                        for p, s in zip(C[:-1], C[1:]):
                            mid = (p + s) / 2
                            L = np.hypot(*(s - p))
                            if L < 0.05 or b.poly.boundary.distance(shapely.Point(mid)) < 0.1:
                                continue
                            n = np.array([-(s - p)[1], (s - p)[0]]) / L
                            if shapely.contains_xy(q, *(mid + n * 0.05)):
                                n = -n
                            m.wall(stone, p, s, b.top, b.top + b.parapet, n, wall_col, 3.0)


def flat(m, mat, poly, z, up, col, tile):
    """A flat shape of the plan with holes."""
    for t in shapely.constrained_delaunay_triangles(poly).geoms:
        P = np.array(t.exterior.coords)[:3]
        m.tri(mat, [m.F.W(p[0], p[1], z) for p in P], (0, 0, 1 if up else -1), [(p[0] / tile, p[1] / tile) for p in P], col)
