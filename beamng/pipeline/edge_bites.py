"""v3.6: no bites, slits and steps in the edge of the asphalt (a finishing step of build_level.py, FINISH; alone:
python edge_bites.py ROOT [REPORT]). It works on a build (.dae) and on a released level (.cdae, with its details and its
collision shapes).

The road meshes are joined from polygons of the survey, lines and crossings: at the joints the outline jumps sideways, and
triangles and boxes 0.2-1.5 m deep are missing in it. Up to v3.5 the terrain skin lay in many of them. With one ground the
terrain itself shows there, and it cannot fill a hole smaller than its squares of 1.5 m: of the bites over 0.25 m2 one in
seven was deeper than 15 cm in v3.5, one in four with one ground (247 blocks of 144 m, 2026-12-24).

1. In blocks the carriageways (ROAD, seen from above) are united and closed by a disc of R m: a step in the outline becomes a
   gentle bend, the inner corner of a junction is rounded, a slit or a hole is filled. A piece of more than MOST m2 is no fault of
   the outline (the green between two roads that meet): there a smaller disc is tried.
2. A bite (one mouth, and the edge goes on beyond it on both sides in its direction) is filled to the straight line.
3. The rim must lie in one plane; what else is paved, a wall or a building there keeps its place; nothing is filled behind a wall
   or over a drop of more than DROP m.
4. The new faces have the material and the picture of the road beside them, the height of the rim, and a skirt under their outer
   edge (edge_lips lays a slope before it where the ground is lower).
Before the steps that measure the edge (straight_lines, rails_fix) or lay the ground along it (one_ground)."""
import json, multiprocessing, os, re, sys, time
from concurrent.futures import ProcessPoolExecutor
import numpy as np
import shapely
import bng
from config import LEVEL_NAME
from level_shapes import COLLISION, FaceIndex, LevelShapes, New, Terrain, mended, normals_of, pairs, write_files
from road_humps import _faces_uv, _planar

GROUP = "roads/surfaces"
ROAD = re.compile(r"mp_road_(asphalt|cobble|sett)")
NOT_THERE = ("mp_wear", "mp_road_paint", "mp_road_wall", "mp_far_")    # lies on a surface, or hangs under it
SOLID = ("walls", "buildings", "landmarks", "railway")
CELL, PAD = 96.0, 9.0  # m: the blocks, and what is looked at round one
R = (2.5, 1.0, 0.4)    # m: the discs, one after the other
MOST = 2.5             # m2: a larger piece is no fault of the outline
GRID = 0.001           # m: corners this near are one
LEAST = 0.02           # m2
MOUTH = 4.0            # m
DEEP = 1.5             # m
TURN = 35.0            # degrees between the mouth and the edge beyond it
BEYOND = (0.5, 1.2)    # m: the edge is looked at so far beyond the mouth (the better of the two counts)
CORNER = 0.3           # m: the corners of a bite lie so near to the ends of its mouth
LEVEL = 0.12           # m: the rim lies this near to one plane, and its faces at one height
STEEP = 0.35           # the plane rises at most so much
UNDER, OVER = -4.0, 0.6            # m over the rim: another surface there is in the way
S_UNDER, S_OVER = -1.5, 2.5        # ... and a wall or a building
DROP = 1.2             # m: the ground beside a piece lies at most so much lower
SKIRT = 0.5            # m: the skirt under an outer edge, as deep as the road's own


def up(T, nz=0.5):
    """The triangles of T that are seen from above."""
    return T[normals_of(T)[:, 2] > nz]


class Roads:
    """The faces of the level seen from above: the tops of the roads, their sloping lips (the same material: only the texture
    mapping tells them apart), the other surfaces, walls and buildings; each findable by place. ground: the terrain."""

    def __init__(self, L):
        self.ground = Terrain(L.zi, L.lv)
        parts = {"road": [], "lips": [], "other": [], "solid": []}
        for s in L.shapes:
            g = s.group.split("/")[0]
            if s.group == GROUP:
                for m, V, T, U in _faces_uv(L.zi.read(s.file), s.file):
                    if len(T) and not m.startswith(NOT_THERE):
                        t = s.world(V)[T]
                        k = normals_of(t)[:, 2] > 0.5
                        if ROAD.match(m):
                            top = _planar(t, U)
                            parts["lips"].append(t[k & ~top].astype(np.float32))
                            k &= top
                        parts["road" if ROAD.match(m) else "other"].append(t[k].astype(np.float32))
            elif g == "roads":
                parts["other"] += [up(t).astype(np.float32) for _, t in L.tris(s, lambda m: not m.startswith(NOT_THERE))]
            elif g in SOLID:
                parts["solid"] += [up(t, 0.2).astype(np.float32) for _, t in L.tris(s)]
        for k, v in parts.items():
            T = np.concatenate(v) if v else np.zeros((0, 3, 3), np.float32)
            setattr(self, k, T)
            setattr(self, k + "_at", FaceIndex(T, 32.0) if len(T) else None)

    def near(self, kind, lo, hi):
        """The faces of a kind that touch the box lo..hi (x, y)."""
        at = getattr(self, kind + "_at")
        if at is None:
            return np.zeros((0, 3, 3))
        T = getattr(self, kind)[at.near(lo, hi)].astype(np.float64)
        return T[(T[:, :, :2].min(1) <= hi).all(1) & (T[:, :, :2].max(1) >= lo).all(1)]


# ---------------------------------------------------------------- the bites, seen from above
def rim_of(q, U):
    """The rim of a piece q of the closing of U: the way along U's outline from one end of its mouth to the other, (n, 2), the
    points of the outline BEYOND m further on at both ends [(before, after), ...], and the way that is CORNER m longer at both
    ends. None: it has not one mouth."""
    c = np.asarray(q.exterior.coords)[:-1]
    mid = (c + np.roll(c, -1, 0)) / 2
    free = shapely.distance(shapely.points(mid), U) > 0.004
    first = np.flatnonzero(free & ~np.roll(free, 1))
    if len(first) != 1:
        return None
    a = c[first[0]]
    b = c[(first[0] + int(free.sum())) % len(c)]
    for ring in shapely.get_rings(shapely.get_parts(U)):
        A, B = shapely.Point(a), shapely.Point(b)
        if ring.distance(A) < 0.01 and ring.distance(B) < 0.01:
            break
    else:
        return None
    P = np.asarray(ring.coords)
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    n, sa, sb = s[-1], ring.project(A), ring.project(B)

    def way(u, v):                                                 # forwards along the ring
        v = v if v > u else v + n
        t = np.r_[s[:-1], s[:-1] + n]
        t = np.r_[u, t[(t > u + 0.002) & (t < v - 0.002)], v] % n
        return np.c_[np.interp(t, s, P[:, 0]), np.interp(t, s, P[:, 1])], (v - u)
    W, k = way(sa, sb)
    # the way that lies on the piece's own outline is the rim
    if shapely.Point(at_len(W, k / 2)).distance(q.exterior) > 0.02:
        W, k = way(sb, sa)
        sa, sb = sb, sa
    if shapely.Point(at_len(W, k / 2)).distance(q.exterior) > 0.02:
        return None

    def on(t):
        t = np.mod(t, n)
        return np.array([np.interp(t, s, P[:, 0]), np.interp(t, s, P[:, 1])])
    return W, [(on(sa - d), on(sb + d)) for d in BEYOND], way((sa - CORNER) % n, (sb + CORNER) % n)[0] if k + 2 * CORNER < n else W


def at_len(W, d):
    """The point d m along the line W."""
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(W, axis=0).T))]
    return np.interp(d, s, W[:, 0]), np.interp(d, s, W[:, 1])


def angle(a, b):
    return np.degrees(np.arccos(np.clip(a @ b / max(np.hypot(*a) * np.hypot(*b), 1e-9), -1, 1)))


def bite(q, U):
    """The polygon that fills the piece q of the closing up to the line between its two ends (None: it is no bite)."""
    r = rim_of(q, U)
    if r is None:
        return None
    W, beyond, longer = r
    e = W[-1] - W[0]
    m = np.hypot(*e)
    if not 0.05 < m <= MOUTH or min(max(angle(W[0] - a, e), angle(e, b - W[-1])) for a, b in beyond) > TURN:
        return None
    if len(W) < 3 or np.abs((W - W[0]) @ np.array([-e[1], e[0]]) / m).max() > DEEP:
        return None
    # (the disc of the closing has corners: it touches the outline a little inside of the bite's own corners)
    p = shapely.MultiPoint(longer).convex_hull.difference(U)
    p = max((g for g in shapely.get_parts(p) if g.geom_type == "Polygon"), key=lambda g: g.area, default=None)
    return p if p is not None and LEAST < p.area < MOST else None


def heights(P, T):
    """The height of the road at the points P (n, 2) of its outline: (z, how far its faces lie apart there; nan: no face)."""
    lo, hi = np.full(len(P), np.inf), np.full(len(P), -np.inf)
    i, t = pairs(np.c_[P, np.zeros(len(P))], T, 0.004)
    if len(i):
        n = normals_of(T[t])
        z = T[t, 0, 2] - ((P[i] - T[t, 0, :2]) * n[:, :2]).sum(1) / n[:, 2]
        np.minimum.at(lo, i, z)
        np.maximum.at(hi, i, z)
    return np.where(np.isfinite(hi), hi, np.nan), hi - lo


def in_the_way(F, box, z):
    """The outlines of what else is paved, of walls and buildings near the height z in a box (None: nothing)."""
    way = []
    for kind, a, b in (("other", UNDER, OVER), ("solid", S_UNDER, S_OVER)):
        t = F.near(kind, box[:2] - 0.1, box[2:] + 0.1)
        t = t[(t[:, :, 2].max(1) > z + a) & (t[:, :, 2].min(1) < z + b)]
        way += list(shapely.polygons(t[:, :, :2]))
    return shapely.union_all(way, grid_size=GRID).buffer(0.01, quad_segs=1) if way else None


def rim_heights(p, T):
    """The corners of the piece p that lie on the outline of the road faces T: (their places (n, 2), their heights), None: they do
    not lie in one plane, or the road has two levels there."""
    c = shapely.get_coordinates(p)
    m = shapely.get_coordinates(shapely.segmentize(p, 0.4))        # (a long edge of the road has none in its middle)
    c = np.unique(np.round(np.concatenate([c, m]), 4), axis=0)
    z, apart = heights(c, T)
    k = np.isfinite(z)
    if k.sum() < 3 or apart[k].max() > LEVEL:
        return None
    c, z = c[k], z[k]
    m = c.mean(0)
    plane = np.linalg.lstsq(np.c_[c - m, np.ones(len(c))], z, rcond=1e-3)[0]
    off = z - np.c_[c - m, np.ones(len(c))] @ plane
    if np.abs(off).max() > LEVEL or np.hypot(*plane[:2]) > STEEP:
        return None
    return c, z, off, m, plane


def height(v, rim):
    """The height of the filling at the points v (n, 2): the plane of the rim, bent to meet it where it is."""
    c, z, off, m, plane = rim
    d = np.hypot(*(v[:, None] - c[None]).transpose(2, 0, 1))
    w = 1 / np.maximum(d, 1e-4) ** 2
    h = np.c_[v - m, np.ones(len(v))] @ plane + (w * off).sum(1) / w.sum(1)
    return np.where(d.min(1) < 0.002, z[d.argmin(1)], h)


def faces_of(p, U, rim):
    """(the triangles (k, 3, 3) of the piece p, its edges [(p, q)] that lie not at the road U, the road on their left)."""
    t = shapely.get_coordinates(shapely.constrained_delaunay_triangles(p)).reshape(-1, 4, 2)[:, :3]
    a, b = t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]
    t = t[np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]) > 1e-5]
    t = np.dstack([t, height(t.reshape(-1, 2), rim).reshape(-1, 3)])
    k = normals_of(t)[:, 2] < 0
    t[k] = t[k][:, ::-1]
    c = np.asarray(shapely.geometry.polygon.orient(p).exterior.coords)
    k = shapely.distance(shapely.points((c[:-1] + c[1:]) / 2), U) > 0.004
    z = height(c, rim)
    return t, np.stack([np.c_[c[:-1], z[:-1]], np.c_[c[1:], z[1:]]], 1)[k]


def beside(p, U, way, rim):
    """A point (x, y, z) of the road 4 cm inside it, at the middle of the longest edge it shares with the piece p and that no
    wall covers (None: there is none, the piece lies behind the wall)."""
    c = np.asarray(p.exterior.coords)
    m = (c[:-1] + c[1:]) / 2
    d = np.diff(c, axis=0)
    ln = np.hypot(*d.T)
    n = np.c_[d[:, 1], -d[:, 0]] / np.maximum(ln, 1e-9)[:, None]
    n[~shapely.contains_xy(U, *(m + n * 0.04).T)] *= -1
    ok = (shapely.distance(shapely.points(m), U) < 0.004) & shapely.contains_xy(U, *(m + n * 0.04).T)
    if way is not None:
        ok &= ~shapely.contains_xy(way, *(m + n * 0.04).T) & ~shapely.contains_xy(way, *(m + n * 0.2).T)
    if not ok.any():
        return None
    i = (ln * ok).argmax()
    h = m[i] + n[i] * 0.04
    return np.r_[h, height(h[None], rim)]


def skirt(e):
    """(faces (k, 3, 3), the places (k, 3, 2) their picture is taken from) of the skirt under the edges e (n, 2, 3), the road on
    their left."""
    out = outward(e)
    a, b = e[:, 0], e[:, 1]
    ga, gb = a - [0, 0, SKIRT], b - [0, 0, SKIRT]
    fa, fb = (np.c_[p[:, :2] + out * SKIRT, p[:, 2]] for p in (a, b))
    T, flat = (np.concatenate([np.stack(t, 1) for t in ((a, g, h), (a, h, b))]) for g, h in ((ga, gb), (fa, fb)))
    return T, flat[:, :, :2]


def outward(e):
    """The unit normals (n, 2) of the edges e (n, 2, 3) to their right."""
    d = e[:, 1, :2] - e[:, 0, :2]
    return np.c_[d[:, 1], -d[:, 0]] / np.maximum(np.hypot(*d.T), 1e-9)[:, None]


def fills(F, x0, y0):
    """The filled pieces of the block at x0, y0: [(faces (k, 3, 3), the places (k, 3, 2) their picture is taken from, a point of
    the road beside, m2)]."""
    lo, hi = np.array([x0, y0]) - PAD, np.array([x0, y0]) + CELL + PAD
    A = F.near("road", lo, hi)
    if not len(A):
        return []
    U = road = shapely.union_all(shapely.polygons(A[:, :, :2]), grid_size=GRID)
    out = []
    for r in R:
        new = []
        for q in shapely.get_parts(shapely.difference(U.buffer(r, quad_segs=6).buffer(-r, quad_segs=6), U)):
            if q.geom_type != "Polygon" or not LEAST < q.area < MOST or q.buffer(-0.02).is_empty:
                continue
            p = bite(q, U) or q
            box = np.array(p.bounds)
            T = A[(A[:, :, :2].min(1) <= box[2:] + 0.5).all(1) & (A[:, :, :2].max(1) >= box[:2] - 0.5).all(1)]
            rim = rim_heights(p, T)
            if rim is None:
                continue
            way = in_the_way(F, box, float(rim[1].mean()))
            for g in shapely.get_parts(p.difference(way) if way is not None else p):
                if g.geom_type != "Polygon" or g.area < LEAST or g.buffer(-0.02).is_empty:
                    continue
                at = beside(g, road, way, rim)
                if at is None:
                    continue
                top, e = faces_of(g, U, rim)
                q = e.mean(1)
                q[:, :2] += outward(e) * 0.25
                if len(e) and (q[:, 2] - F.ground.at(q[:, 0], q[:, 1])).max() > DROP:
                    continue
                new.append(g)
                if x0 <= g.centroid.x < x0 + CELL and y0 <= g.centroid.y < y0 + CELL:
                    side, flat = skirt(e)
                    out.append((np.concatenate([top, side]), np.concatenate([top[:, :, :2], flat]), at, g.area))
        if new:
            U = shapely.union_all([U, *new], grid_size=GRID)
    return out


# ---------------------------------------------------------------- into the shapes
def with_faces(L, s, B, everywhere=True):
    """The file of the road shape s with those of the pieces B that lie at its own faces (None: none does), and how many.
    everywhere: in its coarser details too."""
    n = [0]
    solid = COLLISION.search(s.file)

    def change(W, T, M, finest, N, U):
        q = W[T]
        k = normals_of(q)[:, 2] > 0.5
        if not solid:
            if not finest and not everywhere:
                return None
            k &= np.isin(M, [m for m in np.unique(M) if ROAD.match(m)]) & _planar(q, U[T].astype(np.float64))
        k = np.flatnonzero(k)
        at = np.array([b[2] for b in B])
        i, t = pairs(at, q[k], 0.02 if finest else 0.3)
        if not len(i):
            return None
        c = q[k[t]]
        nn = normals_of(c)
        dz = np.abs(c[:, 0, 2] - ((at[i, :2] - c[:, 0, :2]) * nn[:, :2]).sum(1) / nn[:, 2] - at[i, 2])
        o = np.lexsort((dz, i))
        o = o[dz[o] < (0.05 if finest else 0.4)]
        o = o[np.r_[True, i[o][1:] != i[o][:-1]]] if len(o) else o
        if not len(o):
            return None
        P, UU, tri = [], [], []
        for j, f in zip(i[o], k[t[o]]):
            faces, flat = B[j][:2]
            # the picture of the road goes on: u, v as a linear map of the place, from the face beside
            c, u = W[T[f]], U[T[f]].astype(np.float64)
            m = np.linalg.solve(np.c_[c[:, :2] - c[0, :2], np.ones(3)], u) if not solid else np.zeros((3, 2))
            P.append(faces)
            UU.append(np.c_[flat.reshape(-1, 2) - c[0, :2], np.ones(3 * len(flat))] @ m)
            tri.append(np.full(len(faces), f))
        if finest or solid:
            n[0] += len(P)
        P, UU, tri = (np.concatenate(v) for v in (P, UU, tri))
        new = New(T[tri].ravel(), P.reshape(-1, 3), np.repeat(normals_of(P), 3, 0), UU, np.arange(3 * len(P)).reshape(-1, 3), tri, 3)
        return np.zeros(len(W)), None, np.ones(len(T), bool), new
    return mended(L.zi, s, change), n[0]


_F = _L = None


def _init(root, faces):
    global _F, _L
    _F = faces
    _L = LevelShapes(bng.LevelFiles(root), f"levels/{LEVEL_NAME}")


def _job(job):
    pieces, x, y = job
    return pieces(_F, x, y)


def _shape(job):
    k, B, everywhere = job
    s = (_L.shapes + _L.others)[k]
    return s.file, *with_faces(_L, s, B, everywhere)


def step(name, root, pieces, count, everywhere, report, workers):
    """A step that adds faces to the roads of a level's folder: pieces(F, x0, y0) gives those of a block (as fills), count(B) what
    the report says of them."""
    t0 = time.time()
    zi = bng.LevelFiles(root)
    L = LevelShapes(zi, f"levels/{LEVEL_NAME}")
    F = Roads(L)
    rep = {"pieces": 0}
    workers = max(1, workers or int(os.environ.get("OPT_WORKERS", max(1, min(4, os.cpu_count() or 1)))))
    if len(F.road):
        c = np.unique(np.floor(F.road[:, :, :2].mean(1) / CELL).astype(np.int64), axis=0)
        jobs = [(pieces, float(x * CELL), float(y * CELL)) for x, y in c]
        print(f"{name}: {len(F.road)} road faces, {len(jobs)} blocks ({time.time() - t0:.0f} s)", flush=True)
        with ProcessPoolExecutor(workers, multiprocessing.get_context("fork"), _init, (root, F)) as ex:
            B = [b for r in ex.map(_job, jobs, chunksize=8) for b in r]
            rep.update(pieces=len(B), **count(B))
            print(f"{name}: {rep} ({time.time() - t0:.0f} s)", flush=True)
            todo = []
            at = np.array([b[2] for b in B]).reshape(-1, 3)
            for k, s in enumerate(L.shapes + L.others):
                if s.group != GROUP or s.file.endswith(("_far.cdae", "_far.dae")) or L.bounds(s) is None:
                    continue
                lo, hi = L.bounds(s)
                i = np.flatnonzero(((at > lo - 0.5) & (at < hi + 0.5)).all(1))
                if len(i):
                    todo.append((k, [B[j] for j in i], everywhere))
            out, n = {}, {"drawn": 0, "collision": 0}
            for file, data, k in ex.map(_shape, todo, chunksize=1):
                if data is not None:
                    out[file] = data
                    n["collision" if COLLISION.search(file) else "drawn"] += k
        write_files(zi, out)
        rep.update(shapes=len(out), **n)
    rep["seconds"] = round(time.time() - t0)
    print(f"{name}:", rep, flush=True)
    if report:
        with open(report, "w", encoding="utf-8") as f:
            json.dump(rep, f, indent=1)
    return rep


def edge_bites_step(root, report=None, workers=None):
    """The step on a level's folder."""
    return step("edge_bites", root, fills, lambda B: {"square_metres": round(float(sum(b[3] for b in B)), 1)}, True, report, workers)


if __name__ == "__main__":
    edge_bites_step(*sys.argv[1:3])
