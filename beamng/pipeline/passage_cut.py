"""A clear way cut out of the faces of a building (buildings_mesh.passages, tunnel_passages). A module of its own with numpy and
shapely alone: the slices of the Ticino run tunnel_passages without the libraries of the pipeline."""
import numpy as np
import shapely


def _polys(g):
    return [q for q in getattr(g, "geoms", [g]) if q.geom_type == "Polygon" and q.area > 1e-5]


def _triangulate(g, to3):
    """Triangles (k, 3, 3) of the 2D polygons of g, lifted by to3((3, 2) -> (3, 3))."""
    out = [to3(np.asarray(t.exterior.coords)[:3]) for q in _polys(g)
           for t in shapely.constrained_delaunay_triangles(q).geoms]
    return np.array(out).reshape(-1, 3, 3)


def cut_passage(tris, P, zb, zt):
    """The triangles tris (k, 3, 3) without their parts inside the passage: polygon P (plan) between
    heights zb and zt; the pieces keep the facing of the triangle they come from."""
    out = []
    pb = P.bounds
    for tri in tris:
        n = np.cross(tri[1] - tri[0], tri[2] - tri[0])
        nn = np.linalg.norm(n)
        lo, hi = tri[:, :2].min(0), tri[:, :2].max(0)
        if (nn < 1e-9 or hi[0] < pb[0] or lo[0] > pb[2] or hi[1] < pb[1] or lo[1] > pb[3]
                or tri[:, 2].min() >= zt or tri[:, 2].max() <= zb):
            out.append(tri[None])
            continue
        if abs(n[2]) < 0.05 * nn:                  # a wall: cut in its own plane (u along it, z)
            h = np.array([-n[1], n[0]]) / np.hypot(n[0], n[1])
            o = tri[0, :2]
            u = (tri[:, :2] - o) @ h
            inter = shapely.LineString([o + u.min() * h, o + u.max() * h]).intersection(P)
            boxes = [shapely.box(uu.min(), zb, uu.max(), zt)
                     for g in getattr(inter, "geoms", [inter]) if g.geom_type == "LineString" and g.length > 1e-3
                     for uu in [(np.asarray(g.coords) - o) @ h]]
            if not boxes:
                out.append(tri[None])
                continue
            whole = shapely.Polygon(np.column_stack([u, tri[:, 2]]))
            rest = whole.difference(shapely.union_all(boxes))
            to3 = lambda c, o=o, h=h: np.column_stack([o + c[:, :1] * h, c[:, 1]])
        else:                                      # a roof or a floor: seen from above, where under zt
            below = []
            for i in range(3):
                p, q = tri[i], tri[(i + 1) % 3]
                if p[2] < zt:
                    below.append(p[:2])
                if (p[2] < zt) != (q[2] < zt):
                    below.append((p + (zt - p[2]) / (q[2] - p[2]) * (q - p))[:2])
            if len(below) < 3:
                out.append(tri[None])
                continue
            R = shapely.Polygon(below).buffer(0).intersection(P)
            if R.area < 1e-4:
                out.append(tri[None])
                continue
            whole = shapely.Polygon(tri[:, :2])
            rest = whole.difference(R)
            to3 = lambda c, t0=tri[0], n=n: np.column_stack(                 # on the plane of the triangle
                [c, t0[2] - ((c[:, 0] - t0[0]) * n[0] + (c[:, 1] - t0[1]) * n[1]) / n[2]])
        if rest.is_empty:
            continue
        if rest.equals(whole):
            out.append(tri[None])
            continue
        T = _triangulate(rest, to3)
        if len(T):
            flip = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]) @ n < 0
            T[flip] = T[flip][:, ::-1]
            out.append(T)
    return np.concatenate(out) if out else np.zeros((0, 3, 3))
