"""The places where dirt roads meet each other and the asphalt (2026-12-28; michi's picture of the nightly v3.7 at (-884, 1141), above
Pura). Part of the step dirt_roads, before the bands are laid. Three faults of the road meshes themselves, older than the bands:

1. ridges: where a path leaves a road, the outline between the two took the height of the higher one and stands up to 1 m and more
   over the terrain, on a wall of its own, while the road beside it lies on the ground. Such a vertex comes down (`lowered`), never
   lower than UNDER over the terrain; the skirts, the far copies and the collision go with it (road_humps.Lift);
2. holes of a few square metres between two dirt roads that join, where the terrain shows: filled (`holes_and_points`);
3. points of earth that run into the asphalt: covered with asphalt (`holes_and_points`), without collision, as a band is;
4. the wear of the asphalt where it lies on earth: sunk (`sink_wear`);
5. the carriageway of a paved road that a dirt road beside it had eaten: asphalt again over its full width (`carriageways`).
Paved surfaces, bridges and steep paths that lie on the ground stay as they are."""
import json
import cv2
import numpy as np
import shapely
from scipy import ndimage
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
import road_humps
from level_shapes import FaceIndex, moved, plain
from road_mesh import TriSurface, triangulate

STEEP = 0.5            # gradient of a face from which it may be the side of a ridge
OVER = (0.30, 2.5)     # m over the terrain: a ridge's vertex (higher up is a bridge or a wall)
UNDER = 0.10           # m over the terrain it may come down to
BANK = 0.78            # gradient of the terrain (38 degrees, steep_skin.STEEP): a steep bank with a skin ...
ROUND = 3.0            # ... within so many m
SLOPE = 0.25           # gradient left between a lowered vertex and its neighbours
ROUNDS = 40
RES = 0.25             # m, the raster that finds the holes and the points
BLOCK, MARGIN = 256.0, 16.0
HOLE = (0.3, 14.0)     # m2
REACH = 2.4            # m: a bay of the asphalt up to twice as wide is a point of earth in it ...
POINT = (0.5, 40.0)    # ... if it has this area (m2)
LONG = 11.0            # ... and is no longer (m): else it is a verge between two paved surfaces
PAVED = 0.6            # a road whose middle lies on asphalt for so much of its length is a paved one ...
EARTH_RUN = 30         # ... and so many m of earth on it at most are a fault (longer: it is a dirt road there)
WIDER = 1.5            # m the asphalt may be wider than the road's own width / 2
WEAR, SINK = 0.06, 0.25  # m: wear this near a surface lies on it; so far down it goes
LEVEL = 0.4            # m between the two surfaces, at most


def lowered(M, z, ground, unpaved, steep=None):
    """dz (n,) <= 0 of the vertices of the mesh M (heights z; ground (n,): the terrain) that stand on ridges; unpaved: its faces;
    steep (n,): the ground there is a steep bank. A path on one stays: the skin of the bank (steep_skin) would come through it."""
    fixed = np.zeros(len(z), bool)
    fixed[M.F[~unpaved].ravel()] = True
    over = z - ground
    free = ~fixed & np.isfinite(over) & (over > OVER[0]) & (over < OVER[1])
    if steep is not None:
        free &= ~steep
    f = np.flatnonzero(unpaved & (np.linalg.norm(M.gradients(z), axis=1) > STEEP))
    top = M.F[f, z[M.F[f]].argmax(1)]
    E = np.concatenate([M.E, M.rim_edges])
    both = free[E].all(1)
    n, lab = connected_components(coo_matrix((np.ones(both.sum(), bool), E[both].T), shape=(len(z),) * 2), directed=False)
    ridge = np.zeros(n, bool)
    ridge[lab[top[free[top]]]] = True
    mv = free & ridge[lab]
    new, low = z.copy(), ground + UNDER
    e = np.concatenate([E, E[:, ::-1]])
    e = e[mv[e[:, 0]]]
    d = SLOPE * np.linalg.norm(M.V[e[:, 0], :2] - M.V[e[:, 1], :2], axis=1)
    for _ in range(ROUNDS):
        t = new.copy()
        np.minimum.at(t, e[:, 0], new[e[:, 1]] + d)
        t[mv] = np.maximum(t[mv], np.minimum(low[mv], z[mv]))
        if np.abs(t - new).max(initial=0) < 0.002:
            break
        new = t
    # each ridge by itself: it goes only if fewer steep square metres are left round it
    s0, s1 = (np.minimum(np.linalg.norm(M.gradients(h), axis=1), 2.0) ** 2 * M.A for h in (z, new))
    was, now = np.zeros(n), np.zeros(n)
    for c in range(3):
        v = M.F[:, c]
        was += np.bincount(lab[v], np.where(mv[v], s0, 0), n)
        now += np.bincount(lab[v], np.where(mv[v], s1, 0), n)
    ok = mv & (now < 0.7 * was)[lab]
    dz = np.where(ok, new - z, 0.0)
    dz[np.abs(dz) < 0.03] = 0
    return dz, {"ridges": int((now < 0.7 * was)[ridge].sum()), "ridges_left": int((now >= 0.7 * was)[ridge].sum()),
                "vertices": int((dz != 0).sum()), "max": round(float(-dz.min(initial=0)), 2)}


def banks(ter, P):
    """Is there a steep bank of the terrain within ROUND m of the points P?"""
    out = np.zeros(len(P), bool)
    for r in (0.0, ROUND / 2, ROUND):
        for a in np.arange(8) * np.pi / 4 if r else (0.0,):
            x, y = P[:, 0] + r * np.cos(a), P[:, 1] + r * np.sin(a)
            gx = ter.at(x + ter.sq / 2, y) - ter.at(x - ter.sq / 2, y)
            gy = ter.at(x, y + ter.sq / 2) - ter.at(x, y - ter.sq / 2)
            out |= np.hypot(gx, gy) > BANK * ter.sq
    return out


def _raster(T, x0, y1, n):
    R = np.zeros((n, n), np.uint8)
    for t in np.round((T[:, :, :2] - [x0, y1]) * [1 / RES, -1 / RES] * 16 - 8).astype(np.int32):
        cv2.fillConvexPoly(R, t, 1, lineType=8, shift=4)
    return R


def _polygon(T, grow=0.02):
    """The plan of the faces T as one shape."""
    if not len(T):
        return shapely.Polygon()
    q = T[:, [0, 1, 2, 0], :2]
    return shapely.union_all(shapely.buffer(shapely.polygons(q), grow, join_style="mitre"))


def _parts(g):
    return [p for p in getattr(g, "geoms", [g]) if p.geom_type == "Polygon" and not p.is_empty]


def _faces(poly, S):
    """The polygon as faces (k, 3, 3), turned up, at the heights of S (nan where it has none)."""
    t = triangulate(shapely.segmentize(poly, 1.0))
    if not len(t):
        return np.zeros((0, 3, 3))
    a, b = t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]
    t = np.where((a[:, 0] * b[:, 1] < a[:, 1] * b[:, 0])[:, None, None], t[:, ::-1], t)
    p = t.reshape(-1, 2)
    return np.column_stack([p, S.height(p[:, 0], p[:, 1], "high")]).reshape(-1, 3, 3)


def _clipped(T, poly):
    """The part of the faces T (k, 3, 3) inside the polygon, in their own planes."""
    out = []
    shapely.prepare(poly)
    P = shapely.polygons(T[:, :, :2])
    for t, p in zip(T[shapely.intersects(P, poly)], P[shapely.intersects(P, poly)]):
        q = triangulate(shapely.intersection(p, poly))
        if not len(q):
            continue
        a, b = t[1] - t[0], t[2] - t[0]
        n = np.cross(a, b)
        z = t[0, 2] - ((q - t[0, :2]) @ n[:2]) / n[2]
        q = np.concatenate([q, z[..., None]], 2)
        c = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])[:, 2]
        q[c < 0] = q[c < 0][:, ::-1]
        out.append(q[np.abs(c) > 2e-4])
    return np.concatenate(out) if out else np.zeros((0, 3, 3))


def holes_and_points(T, kind, S, ground, opened, lanes=()):
    """(faces that fill holes, faces of asphalt over points of earth, their polygons, figures). T (k, 3, 3): all top faces, kind: kinds() of each;
    ground(x, y): the terrain; opened(x, y): is it open there; lanes: carriageways() that are to be asphalt."""
    cv2.setNumThreads(1)                                       # its threads would hang the processes that dirt_roads forks next
    unpaved = kind == 1
    index = FaceIndex(T)
    disk = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * int(round(REACH / RES)) + 1,) * 2)
    fill, cover, polys, found, m = [], [], [], set(), int(round(MARGIN / RES))
    n = int(round((BLOCK + 2 * MARGIN) / RES))
    for bx, by in np.unique(np.floor(T[unpaved][:, :, :2].mean(1) / BLOCK).astype(int), axis=0).tolist():
        x0, y0, y1 = bx * BLOCK - MARGIN, by * BLOCK - MARGIN, (by + 1) * BLOCK + MARGIN
        i = index.near(np.array([x0, y0, -1e9]), np.array([x0 + n * RES, y1, 1e9]))
        i = i[((T[i][:, :, :2].max(1) > [x0, y0]) & (T[i][:, :, :2].min(1) < [x0 + n * RES, y1])).all(1)]
        t, un, ta = T[i], unpaved[i], kind[i] == 0
        U, A, O = (_raster(t[k], x0, y1, n) for k in (un, ta, ~un & ~ta))
        lo, hi = t[:, :, :2].min(1), t[:, :, :2].max(1)

        def places(mask, area):
            lab, k = ndimage.label(mask)                       # (a narrow hole is several pieces here, its outline is one)
            size = np.bincount(lab.ravel(), minlength=k + 1) * RES ** 2
            for j, box in enumerate(ndimage.find_objects(lab), 1):
                r, c = ((s.start + s.stop) / 2 for s in box)
                if area[0] <= size[j] <= area[1] and m <= r < n - m and m <= c < n - m:       # (its middle in this block)
                    a = np.array([x0 + box[1].start * RES, y1 - box[0].stop * RES])
                    b = np.array([x0 + box[1].stop * RES, y1 - box[0].start * RES])
                    yield a, b, lab[box] == j, box
        for a, b, own, box in places((U | A | O) == 0, (RES ** 2, HOLE[1])):
            rim = tuple(slice(s.start - 2, s.stop + 2) for s in box)                   # (never at the border: its middle is in the block)
            ring = ndimage.binary_dilation(np.pad(own, 2), iterations=2)
            if U[rim][ring].sum() < 3 * (A | O)[rim][ring].sum():
                continue
            k = ((hi > a - 2) & (lo < b + 2)).all(1)
            for p in _parts(_polygon(t[k])):
                for r in p.interiors:
                    h = shapely.Polygon(r)
                    c = np.array(h.representative_point().coords[0])
                    at = tuple(np.round(c, 1).tolist())
                    if at in found or not (HOLE[0] < h.area < HOLE[1] and h.intersects(shapely.box(*a, *b))):
                        continue
                    found.add(at)
                    q = _faces(shapely.buffer(h, 0.06, join_style="mitre"), S)
                    if not len(q) or np.isnan(q).mean() > 0.1 or opened(*c[:, None])[0]:
                        continue
                    v = q.reshape(-1, 3)
                    v[np.isnan(v[:, 2]), 2] = np.nanmedian(v[:, 2])
                    if np.ptp(v[:, 2]) < 1.5 and np.abs(ground(v[:, 0], v[:, 1]) - v[:, 2]).max() < 1.0:
                        fill.append(q)
        for a, b, own, box in places((cv2.morphologyEx(A, cv2.MORPH_CLOSE, disk) > 0) & (U > 0) & (A == 0) & (O == 0), POINT):
            if np.hypot(*(b - a)) > LONG:
                continue
            k = ((hi > a - 2 * REACH) & (lo < b + 2 * REACH)).all(1)
            za, zu = t[k & ta].reshape(-1, 3), t[k & un].reshape(-1, 3)
            near = np.hypot(*(za[:, :2] - (a + b) / 2).T) < np.hypot(*(b - a)) / 2 + 1
            near_u = ((zu[:, :2] > a) & (zu[:, :2] < b)).all(1)
            if not near.any() or not near_u.any() or abs(np.median(za[near, 2]) - np.median(zu[near_u, 2])) > LEVEL:
                continue
            P = _polygon(t[k & ta])
            g = shapely.buffer(shapely.buffer(P, REACH, quad_segs=6), -REACH, quad_segs=6)
            g = shapely.buffer(shapely.buffer(shapely.difference(g, P), -0.12), 0.15)
            for p in _parts(shapely.intersection(g, shapely.box(*(a - 0.5), *(b + 0.5)))):
                q = _clipped(t[k & un], p) if p.area > POINT[0] / 2 else np.zeros((0, 3, 3))
                if len(q):
                    cover.append(q), polys.append(p)
    lo, hi = T[:, :, :2].min(1), T[:, :, :2].max(1)
    done, laid = len(cover), shapely.union_all(polys) if polys else shapely.Polygon()
    for p, z in lanes_joined(lanes):
        a, b = np.array(p.bounds[:2]) - 2 * REACH, np.array(p.bounds[2:]) + 2 * REACH
        i = index.near(np.r_[a, -1e9], np.r_[b, 1e9])
        i = i[(hi[i] > a).all(1) & (lo[i] < b).all(1) & (np.abs(T[i][:, :, 2].mean(1) - z) < 4 * LEVEL)]
        P = _polygon(T[i[kind[i] == 0]])
        # one clean edge with the asphalt before and after it
        g = shapely.buffer(shapely.buffer(shapely.union(P, p), REACH, quad_segs=6), -REACH, quad_segs=6)
        g = shapely.intersection(shapely.difference(g, P), shapely.buffer(p, 1.5))
        g = shapely.difference(shapely.buffer(shapely.buffer(g, -0.05), 0.08), laid)          # (a point is not laid twice)
        for g in _parts(g):
            q = _clipped(T[i[unpaved[i]]], g) if g.area > 0.2 else np.zeros((0, 3, 3))
            if len(q):
                cover.append(q), polys.append(g)
    none = np.zeros((0, 3, 3))
    return (np.concatenate(fill or [none]), np.concatenate(cover or [none]), polys, {"holes": len(fill), "points": done, "lanes": len(cover) - done})


def sink_wear(L, S, unpaved, out):
    """The wear of the asphalt (road_wear) goes under the ground where it lies on earth: it showed there as dark see-through
    pieces with sharp edges. S: the surface of all top faces, unpaved: which of them are earth. Files into out; how many corners."""
    E, A = (TriSurface(S.t[k]) if k.any() else None for k in (unpaved, ~unpaved))
    n = 0
    if E is None:
        return n
    for s in L.shapes + L.others:
        if "/road_wear_" not in s.file:
            continue

        def change(W, finest, N, U):
            nonlocal n
            z = E.height(W[:, 0], W[:, 1], "near", W[:, 2])
            on = np.abs(W[:, 2] - z) < WEAR
            if A is not None and on.any():
                i = np.flatnonzero(on)
                a = A.height(W[i, 0], W[i, 1], "near", W[i, 2])                    # (not at the seam)
                on[i[np.abs(W[i, 2] - a) < WEAR]] = False
            n += int(on.sum())
            return np.where(on, -SINK, 0.0), None, None
        data = moved(L.zi, s, change)
        if data is not None:
            out[s.file] = data
    return n


def road_lines(zi, lv):
    """[(n, 4)] the lines of the level's roads for the AI: x, y, z, width of the carriageway in m."""
    out = []
    for n in zi.NameToInfo:
        if n.startswith(f"{lv}/main/") and "/AIRoads/" in n and n.endswith("items.level.json"):
            for ln in zi.read(n).decode("utf-8").splitlines():
                q = json.loads(ln) if '"nodes"' in ln else {}
                if len(q.get("nodes", ())) > 1 and len(q["nodes"][0]) >= 4:
                    out.append(np.array([v[:4] for v in q["nodes"]], np.float64))
    return out


def kinds(material):
    """1: gravel or earth, yards too (mp_hard_gravel); 0: asphalt; 2: other paved ground (setts, cobbles)."""
    m = plain(material)
    return 1 if m.endswith(("_gravel", "_dirt")) else 0 if "asphalt" in m or m == "mp_path_paved" else 2


def carriageways(lines, S, kind):
    """The carriageway of every paved road that has earth on it, as polygons [(polygon, z)]; and how many roads. S: the surface of all top
    faces, kind (k,): kinds() of each. The line of a road (road_lines) says where its middle is; the width is the one the road has
    along most of its length, not the one beside the earth."""
    unpaved, asphalt = kind == 1, kind == 0
    if not unpaved.any() or not asphalt.any():
        return [], 0
    U, A = TriSurface(S.t[unpaved]), TriSurface(S.t[asphalt])

    def on(F, P):
        return np.abs(F.height(P[:, 0], P[:, 1], "near", P[:, 2]) - P[:, 2]) < 2 * LEVEL
    out, roads = [], 0
    for N in lines:
        s = np.r_[0, np.cumsum(np.hypot(*np.diff(N[:, :2], axis=0).T))]
        if s[-1] < 6:
            continue
        q = np.linspace(0, s[-1], int(np.ceil(s[-1])) + 1)
        P = np.column_stack([np.interp(q, s, N[:, k]) for k in range(4)])
        if on(A, P).mean() < PAVED:
            continue
        t = np.gradient(P[:, :2], axis=0)
        t /= np.maximum(np.linalg.norm(t, axis=1), 1e-9)[:, None]
        nrm = np.column_stack([-t[:, 1], t[:, 0]])
        d = np.arange(0.25, 6.1, 0.25)
        side = []
        for sg in (1, -1):
            Q = np.concatenate([np.column_stack([P[:, :2] + sg * k * nrm, P[:, 2]]) for k in d])
            a = on(A, Q).reshape(len(d), -1)
            reach = np.where(a.all(0), d[-1], d[a.argmin(0)] - 0.25)                 # how far the asphalt goes without a gap
            side.append(np.clip(np.median(reach), P[:, 3] / 2 - 0.3, P[:, 3] / 2 + WIDER))
        # where earth lies between the middle and the edge
        hit = on(U, P) & ~on(A, P)
        for sg, h in zip((1, -1), side):
            for f in (0.3, 0.6, 0.9):
                Q = np.column_stack([P[:, :2] + sg * (f * h)[:, None] * nrm, P[:, 2]])
                hit |= on(U, Q) & ~on(A, Q)
        # a yard of gravel that the road runs into: earth goes on beyond both its edges
        both = np.ones(len(P), bool)
        for sg, h in zip((1, -1), side):
            both &= on(U, np.column_stack([P[:, :2] + sg * (h + 1.0)[:, None] * nrm, P[:, 2]]))
        hit &= ~ndimage.binary_dilation(both, iterations=3)
        if not hit.any():
            continue
        lab, k = ndimage.label(ndimage.binary_dilation(hit, iterations=2))
        n = len(out)
        for i in range(1, k + 1):
            j = np.flatnonzero(lab == i)
            if len(j) > EARTH_RUN or len(j) < 2:                                   # so long a piece is a dirt road
                continue
            ring = np.concatenate([P[j, :2] + side[0][j, None] * nrm[j], (P[j, :2] - side[1][j, None] * nrm[j])[::-1]])
            g = shapely.make_valid(shapely.Polygon(ring))
            out += [(p, float(np.median(P[j, 2]))) for p in _parts(g) if p.area > 1]
        roads += len(out) > n
    return out, roads


def lanes_joined(lanes):
    """The carriageways [(polygon, z)] that touch at one height as one."""
    if not lanes:
        return []
    G, z = np.array([p for p, _ in lanes], object), np.array([v for _, v in lanes])
    i, j = shapely.STRtree(G).query(G, predicate="dwithin", distance=1.0)
    k = np.abs(z[i] - z[j]) < 2 * LEVEL
    n, lab = connected_components(coo_matrix((np.ones(k.sum(), bool), (i[k], j[k])), shape=(len(G),) * 2), directed=False)
    return [(shapely.union_all(G[lab == c]), float(np.median(z[lab == c]))) for c in range(n)]


def flat_uv(T, tile=2.0):
    """The texture coordinates the road surfaces have: the picture lies on the map."""
    return T[:, :, :2] / tile


def lower_ridges(L, ter, out):
    """Files of the level with the ridges down, into out; figures."""
    T, un = [], []
    for s in L.shapes:
        if s.group != road_humps.GROUP:
            continue
        for mat, V, F, U in road_humps._faces_uv(L.zi.read(s.file), s.file):
            if len(F) and not mat.startswith(road_humps.NOT_TOP):
                p = s.world(V)[F]
                n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
                p = p[(n[:, 2] > 0.1 * np.maximum(np.linalg.norm(n, axis=1), 1e-12)) & road_humps._planar(p, U)]
                T.append(p), un.append(np.full(len(p), plain(mat).endswith(("_gravel", "_dirt"))))
    T, un = np.concatenate(T), np.concatenate(un)
    M = road_humps.Mesh(T, un, un)
    z = M.V[:, 2]
    dz, rep = lowered(M, z, ter.at(M.V[:, 0], M.V[:, 1]), M.road, banks(ter, M.V))
    if rep["vertices"]:
        lift = road_humps.Lift(M, dz)
        rep.update(road_humps.write_shapes(L, lift, out))
        q = ter.q.copy()
        rep.update(road_humps.cap_terrain(ter, q, lift.T, lift.T2))
        out[ter.name] = ter.file(q)
    return rep
