"""The pavements laid as in a town (2027-01-01, michi's two pictures of Viale Cattaneo in Lugano, how it is and how it should be): dark stone slabs in
large regular rows in the centres, a plain dark asphalt elsewhere, and a clean gutter instead of earth along the kerbs.

stone_kerbs gave the pavements granite kerbs, but the asphalt between them was laid in steps of 15 degrees, its patches cut along the triangles, with
a trench right across every 6 m: from the car they read as odd bands that end in points. And the forecourt between a pavement and the houses was another,
older asphalt with an edge of its own. Here, on the finished level, after stone_kerbs:
- every pavement is divided among the straight runs of its own kerb (legs); the picture begins at the kerb and runs along it. Between two legs the faces
  are cut along the line that is as near to one as to the other, so the rows meet in a clean mitre, as a mason lays them;
- in the centre of a town (FLOORS: how much floor the houses round it have for the ground they stand on) a pavement gets slabs, and the narrow yards
  that touch it, and wide flat tops of low walls among them, are paved with it. Elsewhere asphalt, with the narrowest strips between it and the houses;
- the earth and grit that road_wear lays along every edge of the asphalt goes where a kerb holds the edge: there is a dark gutter.
Heights, outlines, kerb stones and collision stay as they are.

Runs on .cdae shapes and as often as one likes: it takes the pavements as they are and lays them anew.
    python walk_slabs.py <folder that holds levels/> [report.json]
"""
import json
import os
import sys
import tempfile
import time

import numpy as np
from scipy import ndimage
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

import bng
import italy_mats
import kerb_textures as kt
from config import LEVEL_NAME
from level_shapes import COLLISION, LevelShapes, mended, on_faces, plain, write_files
from stone_kerbs import GROUP, NEAR, STONE, WALK, area2, chains, rim, weld

SLAB, GUTTER = "mp_walk_slab", "mp_wear_gutter"
YARD, EARTH, WEAR = "mp_yard_asphalt", "mp_wear_edge", "mp_wear_"
ROADS, MARKS = "roads/surfaces", "roads/markings"
GRID = 10.0                       # m, raster of the houses
ROUND = 45.0                      # m (sigma): the houses that make a centre
STOREY = 3.0                      # m
FLOORS = 0.85                     # floor area for ground area, mean over a pavement: from here on it is the centre
YARD_W = {True: 7.0, False: 2.2}  # m, twice its area for its outline: a yard narrower than this goes with the pavement (in the centre, elsewhere)
TOP_W, TOP_UP = 1.6, 0.45         # m: a wall top at least as wide and at most as high over the pavement is paving
LEG, OFF = 4.0, 0.15              # m: the shortest straight run of kerb that leads the rows; how far the kerb may leave its line
STRIP = 400.0                     # m2: a yard of fewer houses up to this size still goes with the slabs beside it, not the paths of a whole park
OWN = 8.0                         # m2 a leg leads at least
TOUCH = 0.06                      # m between a yard and its pavement
SQUARES = "props/piazze"
CLOSE, LIFT = 2.6, 0.012          # m: half the width of a gap of yard between a square and the slabs that is paved; over the yard
KERB_AT = 0.75                    # m from the middle of a face of the earth band to the kerb stone


def triangles(s, zi, names):
    """{(finest, material): [(P (k, 3, 3), N, U (k, 3, 2))]} of a shape, in the world."""
    out = {}

    def look(W, T, M, finest, N, U):
        for m in names:
            t = T[M == m]
            if len(t):
                u = np.asarray(U, np.float64)[t]
                out.setdefault((finest, m), []).append((W[t], np.asarray(N, np.float64)[t], np.stack([u[..., 0], 1 - u[..., 1]], -1)))
    mended(zi, s, look)
    return out


def flat(T):
    """Which of the faces look up."""
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    return n[:, 2] > 0.5 * np.maximum(np.linalg.norm(n, axis=1), 1e-12)


def parts(P, F):
    """(number of its connected piece for every face, how many)."""
    _, c = connected_components(coo_matrix((np.ones(2 * len(F), bool), (F[:, [0, 1]].ravel(), F[:, [1, 2]].ravel())), shape=(len(P),) * 2), directed=False)
    u, c = np.unique(c[F[:, 0]], return_inverse=True)
    return c, len(u)


def size(P, F, c, n):
    """(area, outline) of every piece."""
    E, f = rim(F, len(P))
    return np.bincount(c, area2(P, F) / 2, n), np.bincount(c[f], np.linalg.norm((P[E[:, 0]] - P[E[:, 1]])[:, :2], axis=1), n)


def beyond(P, E, T, up, step=0.5):
    """What lies right behind the edges E, outside: (edge, face of T there or -1) for a point every `step` m, `up` m higher or lower at most."""
    d = P[E[:, 1]] - P[E[:, 0]]
    ln = np.maximum(np.linalg.norm(d[:, :2], axis=1), 1e-9)
    n = np.maximum(np.ceil(ln / step), 1).astype(int)
    r = np.repeat(np.arange(len(E)), n)
    f = (np.arange(len(r)) - np.repeat(np.cumsum(n) - n, n) + 0.5) / n[r]
    q = P[E[r, 0]] + f[:, None] * d[r]
    q[:, :2] += TOUCH * np.c_[d[:, 1], -d[:, 0]][r] / ln[r, None]
    return r, on_faces(q, T, -up, up, tol=TOUCH * 0.7)[0]


class Floors:
    """The floor area of the houses for the ground, as a soft raster."""

    def __init__(self, L, walks):
        B = [np.zeros((0, 4))]
        for s in L.shapes:
            if s.group.startswith("buildings"):
                for _, t in L.tris(s, lambda m: m.startswith("bld_roof")):
                    t = t[flat(t) | (np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])[:, 2] > 0)]
                    B.append(np.c_[t.mean(1), area2(t.reshape(-1, 3), np.arange(3 * len(t)).reshape(-1, 3)) / 2])
        B = np.concatenate(B)
        self.lo = walks[:, :2].min(0) - 4 * ROUND
        n = ((walks[:, :2].max(0) + 4 * ROUND - self.lo) / GRID).astype(int) + 1
        R = np.zeros(n)
        if len(B):
            d, i = cKDTree(walks[:, :2]).query(B[:, :2])
            h = np.where(d < 60, np.clip(B[:, 2] - walks[i, 2], 0, 40), 8.0)
            q = ((B[:, :2] - self.lo) / GRID).astype(int)
            k = ((q >= 0) & (q < n)).all(1)
            np.add.at(R, tuple(q[k].T), (B[:, 3] * h / STOREY)[k])
        self.R = ndimage.gaussian_filter(R / GRID ** 2, ROUND / GRID)

    def at(self, p):
        q = ((p[:, :2] - self.lo) / GRID).astype(int)
        k = ((q >= 0) & (q < self.R.shape)).all(1)
        out = np.zeros(len(p))
        out[k] = self.R[tuple(q[k].T)]
        return out


def straight(Q):
    """The places (from, to) of the straight runs of a polyline Q (n, 2): cut where it leaves the chord by OFF (Douglas-Peucker)."""
    out, todo = [], [(0, len(Q) - 1)]
    while todo:
        a, b = todo.pop()
        d = Q[b] - Q[a]
        ln = np.hypot(*d)
        if b > a + 1:
            q = Q[a + 1:b] - Q[a]
            off = np.abs(d[0] * q[:, 1] - d[1] * q[:, 0]) / ln if ln > 0.01 else np.hypot(*q.T)
            i = int(off.argmax())
            if off[i] > OFF:
                todo += [(a + 1 + i, b), (a, a + 1 + i)]
                continue
        out.append((a, b))
    return out


def legs(P, E, c):
    """The straight runs of the edges E, whose pieces are c: (from (k, 2), to (k, 2), piece). Where a piece has none of LEG m: its longest."""
    A, B, C = [], [], []
    for run, _ in chains(E):
        v = np.r_[E[run, 0], E[run[-1], 1]]
        Q = P[v, :2]
        for a, b in straight(Q):
            A.append(Q[a]), B.append(Q[b]), C.append(c[run[0]])
    A, B, C = np.array(A).reshape(-1, 2), np.array(B).reshape(-1, 2), np.array(C, int)
    ln = np.hypot(*(B - A).T)
    best = np.zeros(C.max(initial=0) + 1)
    np.maximum.at(best, C, ln)
    k = (ln >= LEG) | ((best[C] < LEG) & (ln == best[C]) & (ln > 0.05))
    return A[k], B[k], C[k]


def far(p, A, B):
    """The distance of the points p from the lines from A to B, pair by pair."""
    d = B - A
    f = np.clip(((p - A) * d).sum(-1) / np.maximum((d * d).sum(-1), 1e-12), 0, 1)
    return np.linalg.norm(p - A - f[..., None] * d, axis=-1)


class Nearest:
    """Which leg of its own piece is nearest to a point. The legs are found by points on them (1 m apart), the nearest few are measured."""

    def __init__(self, A, B, C):
        self.A, self.B, self.C = A, B, C
        n = np.maximum(np.ceil(np.hypot(*(B - A).T)), 1).astype(int) + 1
        self.of = np.repeat(np.arange(len(A)), n)
        f = (np.arange(len(self.of)) - np.repeat(np.cumsum(n) - n, n)) / (n[self.of] - 1)
        q = A[self.of] + f[:, None] * (B - A)[self.of]
        self.tree = cKDTree(np.c_[q, 1e5 * C[self.of]]) if len(A) else None         # the pieces lie far apart

    def __call__(self, p, c):
        out = np.full(len(p), -1)
        if self.tree is None or not len(p):
            return out
        k = min(12, len(self.of))
        for i in range(0, len(p), 200000):
            q, e = p[i:i + 200000], c[i:i + 200000]
            d, j = self.tree.query(np.c_[q, 1e5 * e], k=k, distance_upper_bound=5e4)
            d, j = d.reshape(len(q), -1), j.reshape(len(q), -1)
            leg = self.of[np.minimum(j, len(self.of) - 1)]
            d = np.where(np.isfinite(d), far(q[:, None], self.A[leg], self.B[leg]), np.inf)
            m = d.min(1, keepdims=True)
            # as near to two (at a shared end): the smaller number, from every face alike
            best = np.where(d <= m + 1e-9, leg, len(self.A)).min(1)
            out[i:i + 200000] = np.where(np.isfinite(m[:, 0]), best, -1)
        return out


def divide(T, N, c, near):
    """The faces T (k, 3, 3) with normals N of the pieces c, cut so that each belongs to one leg: (T, N, piece, leg, the face each comes from)."""
    lab = near(T.reshape(-1, 3)[:, :2], np.repeat(c, 3)).reshape(-1, 3)
    src = np.arange(len(T))
    done = []
    for _ in range(6):
        mixed = (lab != lab[:, :1]).any(1)
        done.append((T[~mixed], N[~mixed], lab[~mixed, 0], src[~mixed]))
        T, N, lab, src = T[mixed], N[mixed], lab[mixed], src[mixed]
        if not len(T):
            break
        # turned so that the corner that differs is the first; with three kinds any is
        for _ in range(2):
            r = (lab[:, 1] != lab[:, 2]) & ((lab[:, 0] == lab[:, 1]) | (lab[:, 0] == lab[:, 2]))
            T[r], N[r], lab[r] = np.roll(T[r], -1, 1), np.roll(N[r], -1, 1), np.roll(lab[r], -1, 1)
        cut = []
        for j in (1, 2):
            # the same point from both sides of an edge: always reckoned from the leg with the smaller number
            i0, i1 = lab[:, 0], lab[:, j]
            turn = i0 > i1
            a, b = np.where(turn[:, None], T[:, j], T[:, 0]), np.where(turn[:, None], T[:, 0], T[:, j])
            p, q = np.minimum(i0, i1), np.maximum(i0, i1)
            lo, hi = np.zeros(len(T)), np.ones(len(T))
            for _ in range(24):
                m = (lo + hi) / 2
                x = (a + m[:, None] * (b - a))[:, :2]
                mine = far(x, near.A[p], near.B[p]) < far(x, near.A[q], near.B[q])
                lo, hi = np.where(mine, m, lo), np.where(mine, hi, m)
            m = (lo + hi) / 2
            n0, n1 = np.where(turn[:, None], N[:, j], N[:, 0]), np.where(turn[:, None], N[:, 0], N[:, j])
            cut.append((a + m[:, None] * (b - a), n0 + m[:, None] * (n1 - n0)))
        (x, nx), (y, ny) = cut
        done.append((np.stack([T[:, 0], x, y], 1), np.stack([N[:, 0], nx, ny], 1), lab[:, 0], src))
        T, N = (np.concatenate([np.stack([x, T[:, 1], T[:, 2]], 1), np.stack([x, T[:, 2], y], 1)]),
                np.concatenate([np.stack([nx, N[:, 1], N[:, 2]], 1), np.stack([nx, N[:, 2], ny], 1)]))
        lab = np.concatenate([lab[:, [1, 1, 2]], np.stack([lab[:, 1], lab[:, 2], lab[:, 2]], 1)])
        src = np.tile(src, 2)
    else:
        if len(T):
            done.append((T, N, lab[:, 0], src))
    T, N, leg, src = (np.concatenate(v) for v in zip(*done))
    ar = np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1)
    k = ar > 1e-7
    return T[k], N[k], leg[k], src[k]


def lay(T, N, c, A, B, C):
    """The faces divided among the legs; legs that would lead less than OWN m2 give way to their neighbours. (T, N, U, source, legs in use)"""
    near = Nearest(A, B, C)
    for _ in range(8):
        # the area every leg leads, by the middles of the faces
        m = near(T.mean(1)[:, :2], c)
        ar = np.bincount(m[m >= 0], (np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1) / 2)[m >= 0], len(near.A))
        per = np.bincount(near.C, minlength=near.C.max(initial=0) + 1)
        small = (ar < OWN) & (per[near.C] > 1)
        if not small.any():
            break
        # of every piece only the smallest goes, then again
        o = np.lexsort((ar, near.C))
        first = o[np.r_[True, np.diff(near.C[o]) != 0]]
        go = np.zeros(len(near.A), bool)
        go[first] = small[first]
        go |= small & (ar < 0.5) & ~np.isin(np.arange(len(small)), o[np.r_[np.diff(near.C[o]) != 0, True]])
        near = Nearest(near.A[~go], near.B[~go], near.C[~go])
    T, N, leg, src = divide(T.copy(), N.copy(), c, near)
    d = near.B - near.A
    d /= np.maximum(np.hypot(*d.T), 1e-9)[:, None]
    none = leg < 0
    a, d = np.where(none[:, None], 0.0, near.A[leg] if len(d) else 0), np.where(none[:, None], [1.0, 0.0], d[leg] if len(d) else 0)
    q = T[:, :, :2] - a[:, None]
    across = (q * np.c_[-d[:, 1], d[:, 0]][:, None]).sum(-1) / kt.WALK_M
    # along the kerb the picture counts from the map's origin: on both sides of a small bend the slabs go on nearly alike
    along = (T[:, :, :2] * d[:, None]).sum(-1) / kt.WALK_M
    along -= np.floor(along.min(1))[:, None]
    return T, N, np.stack([across, along], -1), src, len(near.A)


def gutters(zi, L, stones, paved, out):
    """The bands of earth along the kerbs become gutters (another material for those faces); what wear lay on the yards that are paved now goes."""
    import cdae
    tree = cKDTree(stones)
    lo, hi = paved[:, :, :2].min(1), paved[:, :, :2].max(1)
    rep = {"gutter_faces": 0, "earth_faces": 0, "wear_gone": 0}
    for s in L.shapes:
        if s.group != MARKS or not any(m.startswith(WEAR) for m in L.materials(s)) or not s.file.endswith(".cdae"):
            continue
        b = L.bounds(s)
        here = paved[((lo < b[1][:2]) & (hi > b[0][:2])).all(1)]
        d = cdae.decode(zi.read(s.file))
        names = [plain(m["name"]) for m in d["materials"]]
        was = names.index(EARTH) if EARTH in names else -1
        fin = {id(m) for m in cdae.finest_meshes(d)}
        hit = new = False
        for k_, m in enumerate(d["meshes"]):
            if m["type"] != 0 or not m["verts"][0]:
                continue
            a = cdae.mesh_arrays(m)
            I = a["indices"].astype(np.int64)
            W = s.world(a["verts"].astype(np.float64))
            idx, prims, at = [], [], 0
            for st, cnt, f in a["primitives"].tolist():
                t, mat = I[st:st + cnt].reshape(-1, 3), f & cdae.PRIM_MATERIAL_MASK
                mid = W[t].mean(1)
                gone = on_faces(mid, here, -0.12, 0.12)[0] >= 0 if names[mat].startswith(WEAR) else np.zeros(len(t), bool)
                go = np.zeros(len(t), bool)
                if mat == was:
                    go = ~gone & np.isfinite(tree.query(mid[:, :2], distance_upper_bound=KERB_AT)[0])
                if id(m) in fin:
                    rep["gutter_faces"] += int(go.sum())
                    rep["earth_faces"] += int((~go & ~gone).sum()) if mat == was else 0
                    rep["wear_gone"] += int(gone.sum())
                for k, to in ((~go & ~gone, mat), (go, len(names))):
                    if k.any():
                        idx.append(t[k].ravel())
                        prims.append((at, 3 * int(k.sum()), (f & ~cdae.PRIM_MATERIAL_MASK) | to))
                        at += 3 * int(k.sum())
                hit |= bool(go.any() or gone.any())
                new |= bool(go.any())
            if not prims:
                d["meshes"][k_] = {"type": 4}
                continue
            m["indices"] = (at, 4, np.concatenate(idx).astype("<u4").tobytes())
            m["primitives"] = (len(prims), 12, np.array(prims, "<i4").tobytes())
        if hit:
            if new:
                d["materials"].append({**d["materials"][was], "name": GUTTER})
            out[s.file] = cdae.encode_raw(d)
    return rep


def fills(L, slabs, yards):
    """(faces, normals) of slabs for the yard that is left in small pieces between the paving of a square (piazze.py) and the slabs of a pavement: the
    square keeps off what stands on it by a raster, and its edge towards a pavement is a flight of small steps. They lie LIFT m over the yard."""
    import shapely
    import low_kerbs as lk
    Z = [np.zeros((0, 3, 3))]
    for s in L.shapes:
        if s.group == SQUARES:
            Z += [t[flat(t)] for _, t in L.tris(s, lambda m: m.startswith("mp_piazza_"))]
    Z = np.concatenate(Z)
    none = np.zeros((0, 3, 3))
    if not len(Z) or not len(slabs) or not len(yards):
        return none, none
    near = lambda t, to, r: t[np.isfinite(cKDTree(to.mean(1)[:, :2]).query(t.mean(1)[:, :2], distance_upper_bound=r)[0])]
    slabs = near(slabs, Z, 15.0)
    yards = near(yards, Z, 15.0)
    if not len(slabs) or not len(yards):
        return none, none
    area = lambda t: lk.union(shapely.polygons(np.round(t[:, :, :2], 3)))
    paved = area(np.concatenate([Z, slabs]))
    gap = paved.buffer(CLOSE, join_style="mitre").buffer(-CLOSE, join_style="mitre").difference(paved.buffer(0.01))
    slab = area(slabs).buffer(0.1)
    gap = [p for p in shapely.get_parts(gap) if p.geom_type == "Polygon" and p.area > 0.3 and p.intersects(slab)]
    if not gap:
        return none, none
    gap = shapely.union_all(gap).buffer(0.02)
    shapely.prepare(gap)
    T = []
    for P in yards[shapely.intersects(gap, shapely.polygons(yards[:, :, :2]))]:
        plane = np.linalg.solve(np.c_[P[:, :2], np.ones(3)], P[:, 2])
        for p in shapely.get_parts(gap.intersection(shapely.Polygon(P[:, :2]))):
            if p.geom_type == "Polygon" and p.area > 1e-4:
                q = lk.cut_up(p, 0)
                T.append(np.concatenate([q, (q @ plane[:2] + plane[2] + LIFT)[:, :, None]], 2))
    T = np.concatenate(T) if T else none
    return T, np.broadcast_to([0.0, 0.0, 1.0], T.shape).copy()


def materials(d):
    gut = bng.material(GUTTER, d + "t_wear_gutter_b.color.png", roughness=0.9, extra=italy_mats.OVERLAY)
    gut["Stages"][0]["opacityMap"] = d + "t_wear_gutter_o.data.png"
    return [bng.material(SLAB, d + "t_slab_b.color.png", d + "t_slab_nm.normal.png", d + "t_slab_r.data.png", d + "t_slab_ao.data.png",
                         ground_type="ASPHALT"), gut]


def pictures():
    with tempfile.TemporaryDirectory() as tmp:
        kt.build(tmp)
        kt.slab(tmp)
        kt.gutter(tmp)
        return {n: open(os.path.join(tmp, n), "rb").read() for n in sorted(os.listdir(tmp))}


def walk_slabs_step(root, report=None):
    import cdae
    import optimize_level
    import stone_kerbs
    t0 = time.time()
    lv = f"levels/{LEVEL_NAME}"
    zi = bng.LevelFiles(root)
    L = LevelShapes(zi, lv)
    shapes = [s for s in L.shapes if s.group == GROUP]
    if not any(STONE in L.materials(s) for s in shapes):
        print("walk_slabs: no pavement with kerb stones in the level (stone_kerbs runs before), nothing done", flush=True)
        return 0
    T, N, of, stone = [], [], [], {}
    for i, s in enumerate(shapes):
        for (fine, m), g in triangles(s, zi, (WALK, SLAB, STONE)).items():
            t, n, u = (np.concatenate(v) for v in zip(*g))
            if m == STONE:
                stone[i, fine] = t, n, u
            elif fine:
                T.append(t), N.append(n), of.append(np.full(len(t), i))
    T, N, of = np.concatenate(T), np.concatenate(N), np.concatenate(of)
    walks = T.mean(1)
    # where stones lie: the middle of their tops (v < TOP_M of the picture)
    tops, curbs = [], [np.zeros((0, 3, 3))]                       # curbs: the low walls that became granite, too
    for (i, fine), (t, _, u) in stone.items():
        if fine:
            v = (1 - u[:, :, 1]) % 1.0 * kt.SPAN_M
            k = flat(t) & (v.max(1) < kt.TOP_M + 0.01)
            tops.append(t[k])
            curbs.append(t[flat(t) & (v.max(1) < kt.GUTTER_AT - 0.01)])
    tops = np.concatenate(tops) if tops else np.zeros((0, 3, 3))
    F = Floors(L, walks)

    # yards and wide wall tops beside the pavements
    Y, yN, kind = [np.zeros((0, 3, 3))], [np.zeros((0, 3, 3))], [np.zeros(0, int)]
    sources = [s for s in L.shapes if s.file.endswith(".cdae") and not COLLISION.search(s.file) and (
        s.group == ROADS and YARD in L.materials(s) or s.group.startswith("walls") and any(m.startswith("mp_wall") and m.endswith("_top") for m in L.materials(s)))]
    for s in sources:
        names = [m for m in L.materials(s) if m == YARD or m.startswith("mp_wall") and m.endswith("_top")]
        for (fine, m), g in triangles(s, zi, names).items():
            if fine:
                t, n, _ = (np.concatenate(v) for v in zip(*g))
                k = flat(t)
                Y.append(t[k]), yN.append(n[k]), kind.append(np.full(int(k.sum()), int(m != YARD)))
    Y, yN, kind = np.concatenate(Y), np.concatenate(yN), np.concatenate(kind)
    take = np.zeros(len(Y), bool)
    curbs = np.concatenate(curbs)
    a, b = curbs.reshape(-1, 3)[:, :2], curbs[:, [1, 2, 0]].reshape(-1, 3)[:, :2]
    n = np.maximum(np.ceil(np.hypot(*(b - a).T) / 0.3), 1).astype(int)
    r = np.repeat(np.arange(len(a)), n)
    stones_xy = a[r] + ((np.arange(len(r)) - np.repeat(np.cumsum(n) - n, n)) / n[r])[:, None] * (b - a)[r]
    lw, Pw = weld(T.reshape(-1, 3))
    cw, nw = parts(Pw, lw.reshape(-1, 3))
    aw = area2(Pw, lw.reshape(-1, 3))
    slabby = (np.bincount(cw, F.at(walks) * aw, nw) / np.maximum(np.bincount(cw, aw, nw), 1e-9) >= FLOORS)[cw]
    for kd in (1, 0, 0, 0):                                       # a yard behind a yard, too
        k = np.flatnonzero((kind == kd) & ~take)
        if not len(k):
            continue
        ly, Py = weld(Y[k].reshape(-1, 3))
        Fy = ly.reshape(-1, 3)
        c, n = parts(Py, Fy)
        A, O = size(Py, Fy, c, n)
        w = 2 * A / np.maximum(O, 1e-6)
        town = np.bincount(c, F.at(Y[k].mean(1)) * area2(Py, Fy), n) / np.maximum(2 * A, 1e-9) >= FLOORS
        Ey, fy = rim(Fy, len(Py))
        r, hit = beyond(Py, Ey, np.concatenate([T, Y[take]]), 0.2 if kd == 0 else TOP_UP)
        # the pavement beside it decides, too: a strip at the edge of a park has few houses round it, but the slabs reach it
        town |= (A < STRIP) & (np.bincount(c[fy][r[hit >= 0]], np.r_[slabby, np.ones(int(take.sum()), bool)][hit[hit >= 0]], n) > 0)
        ok = np.where(town, w < YARD_W[True], w < YARD_W[False]) if kd == 0 else town & (w > TOP_W) & (A > OWN)
        at = np.bincount(c[fy][r], hit >= 0, n) > 0
        take[k] = (ok & at)[c]
    m2 = lambda t: round(float(area2(t.reshape(-1, 3), np.arange(3 * len(t)).reshape(-1, 3)).sum() / 2))
    rep = {"yards_m2": m2(Y[take & (kind == 0)]), "wall_tops_m2": m2(Y[take & (kind == 1)])}
    out = {}
    if take.any():
        gone = Y[take]
        box = cKDTree(gone.mean(1)[:, :2])
        for s in sources:
            b = L.bounds(s)
            if b is None or not np.isfinite(box.query((b[0][:2] + b[1][:2]) / 2, distance_upper_bound=float(np.hypot(*(b[1] - b[0])[:2])) / 2 + 30)[0]):
                continue

            def change(W, t, M, finest, _, U):
                k = np.flatnonzero(np.array([m == YARD or m.startswith("mp_wall") and m.endswith("_top") for m in M]))
                if not len(k):
                    return None
                k = k[flat(W[t[k]])]
                drop = np.zeros(len(t), bool)
                if len(k):                                       # a coarser level: by the place of its middle
                    drop[k] = on_faces(W[t[k]].mean(1), gone, *((-0.01, 0.01) if finest else (-0.3, 0.3)))[0] >= 0
                return (np.zeros(len(W)), None, ~drop, None) if drop.any() else None
            data = mended(zi, s, change)
            if data is not None:
                out[s.file] = data
        to = cKDTree(walks[:, :2]).query(gone.mean(1)[:, :2])[1]
        T, N, of = np.concatenate([T, gone]), np.concatenate([N, yN[take]]), np.concatenate([of, of[to]])

    fT, fN = fills(L, np.concatenate([T[:len(walks)][slabby], Y[take]]), Y[(kind == 0) & ~take])
    rep["fills_m2"] = m2(fT)
    if len(fT):
        T, N, of = np.concatenate([T, fT]), np.concatenate([N, fN]), np.concatenate([of, of[cKDTree(walks[:, :2]).query(fT.mean(1)[:, :2])[1]]])

    # the pieces: pavement and what was added to it count as one
    lab, P = weld(T.reshape(-1, 3))
    f = lab.reshape(-1, 3)
    c, n = parts(P, f)
    E, fe = rim(f, len(P))
    r, hit = beyond(P, E, T, TOP_UP)
    k = hit >= 0
    n, join = connected_components(coo_matrix((np.ones(int(k.sum()), bool), (c[fe][r[k]], c[hit[k]])), shape=(n, n)), directed=False)
    c = join[c]
    ar = area2(P, f) / 2
    own = ar * (np.arange(len(T)) < len(walks)) + 1e-9 * ar       # the pavement decides, not what was added to it
    town = np.bincount(c, F.at(T.mean(1)) * own, n) / np.maximum(np.bincount(c, own, n), 1e-30) >= FLOORS
    # the kerb: edges of the pavement with a stone behind them
    mid = (P[E[:, 0]] + P[E[:, 1]]) / 2
    ln = np.linalg.norm((P[E[:, 1]] - P[E[:, 0]])[:, :2], axis=1)
    if len(tops):
        d = P[E[:, 1], :2] - P[E[:, 0], :2]
        probe = mid.copy()
        probe[:, :2] += 0.05 * np.c_[d[:, 1], -d[:, 0]] / np.maximum(ln, 1e-9)[:, None]
        kerb = on_faces(probe, tops, -0.08, 0.08)[0] >= 0
    else:
        kerb = np.zeros(len(E), bool)
    has = np.bincount(c[fe][kerb], ln[kerb], n) > 1.0
    use = kerb | ~has[c[fe]]                                      # no kerb at all: the longest edge leads
    A, B, C = legs(P, E[use], c[fe][use])
    T2, N2, U2, src, nlegs = lay(T, N, c, A, B, C)
    of2, slab = of[src], town[c[src]]

    was = now = 0
    d = f"{lv}/art/shapes/roads/"
    for i, s in enumerate(shapes):
        k = of2 == i
        if not k.any() and not any(j == i for j, _ in stone):
            continue
        det = []
        for fine in (True, False):
            t, n_, u = (np.concatenate(v) for v in zip(*([(T2[k], N2[k], U2[k])] + ([stone[i, fine]] if (i, fine) in stone else []))))
            m = np.r_[np.where(slab[k], 2, 1), np.zeros(len(t) - int(k.sum()), int)]
            V, no, uv = t.reshape(-1, 3) - s.pos, n_.reshape(-1, 3), u.reshape(-1, 2)
            key = np.c_[np.round(V * 1000), np.round(no * 50), np.round(uv * 500)].astype(np.int64)
            _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
            tri = inv.ravel().reshape(-1, 3)
            ok = (tri[:, 0] != tri[:, 1]) & (tri[:, 1] != tri[:, 2]) & (tri[:, 0] != tri[:, 2])
            det.append({"positions": V[first], "normals": no[first], "uvs": uv[first], "tris": tri[ok], "tri_materials": m[ok]})
        r = 0.5 * float(np.linalg.norm(np.ptp(det[0]["positions"], axis=0))) * optimize_level.PIX_K
        out[s.file] = cdae.encode_details([(max(4, round(r / NEAR)), det[0]), (2, det[1])], [STONE, WALK, SLAB], "sidewalks_a")
        now += len(det[0]["tris"])
    was = len(T) + sum(len(v[0]) for (_, fine), v in stone.items() if fine)
    rep.update(gutters(zi, L, stones_xy, T, out) if len(tops) else {})
    for name, data in pictures().items():
        out[d + name] = data
    mf = d + "main.materials.json"
    defs = json.loads(zi.read(mf))
    # the stones and the asphalt too: on a finished level zone_names has given them names of their own, and the shapes say the plain ones again
    defs.update({m["name"]: m for m in stone_kerbs.materials() + materials("/" + d)})
    out[mf] = json.dumps(defs, indent=1).encode("utf-8")
    write_files(zi, out)
    rep.update(pieces=int(n), legs=nlegs, slab_m2=round(float(ar[town[c]].sum())), asphalt_m2=round(float(ar[~town[c]].sum())),
               triangles=[was, now], seconds=round(time.time() - t0))
    print("walk_slabs:", json.dumps(rep), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        with open(report, "w", encoding="utf-8") as f:
            json.dump(rep, f, indent=1)
    return 0


if __name__ == "__main__":
    walk_slabs_step(os.path.abspath(sys.argv[1]), sys.argv[2] if len(sys.argv) > 2 else None)
