"""Faces nobody can ever see are taken out of the house dressing and the rails (optimisation round of 2026-12-21).

michi: "optimise the whole map ... make it less heavy", without a visible loss. The dressing of the houses (case_auto,
541 MB of shapes) is made of thousands of small boxes, each written with all its sides, and the rails are chains of 1 m
boxes. Four rules, all on the compiled shapes (.cdae) of a built level:

- BURIED, in every level of case_auto, the facade and roof relief, the details and the extras: triangles whose highest
  corner is BURIED m or more under the lowest terrain height round them (the corner stones and downpipes of case_auto
  start at the foot of the wall, metres under the ground on a slope). "Round them" is every terrain square the triangle
  touches, all four corners of each, so the way the game splits a square does not matter; the margin is for the
  coarser terrain far away. Squares with a hole in the terrain and places outside it bury nothing.
- CLOSED IN, in case_auto: a flat face that lies whole on or inside ANOTHER opaque box of the same level of the same
  shape (the ends of a lintel between its jambs, the foot of a jamb in the sill, a post in its slab). The boxes are found
  again from the faces. A box counts as solid with all six sides, or with one upright side left out when the hidden face
  belongs to a box open on that same side: both stand against the same wall. A handrail without its underside hides
  nothing. Two faces in one plane that look the same way (the foot of the jamb and the underside of the sill): the
  larger stays, of two equal ones the first.
- STONES, in the levels of case_auto after the first: the painted corner stones stand 2.5 cm proud of the wall; their four
  thin sides go where the stone's depth is under THIN_PX pixels at the nearest place this level is drawn from. The switch
  is measured to the middle of the tile, so a stone at its edge may be seen from much nearer than the 140 m of the
  switch: the distance is worked out for each stone, and only the ones near the middle become flat.
- RAILS: the end caps between two segments of a rail (two faces of mp_rail_steel with the same corners within CAP_EPS,
  back to back). The ends of a rail, level crossings (the height steps there) and the caps at a tile border keep theirs.
- flower boxes hung twice at one window: the copy turned inside out goes (same corners, same material). Both copies of the
  plants stay: their pictures are mirrored, so each fills gaps of the other.

Never touched: the walls of the houses (a face against a wall of another shape is not looked at), glass, cut-out and lit
faces, the second downpipe on a corner (it stands beside the first one: taking it away can be seen), the size and
the centre of a shape and its detail sizes, so no switch moves. The vertices left are the old ones, bit for bit, in the old order,
without the unused ones.

Runs after perf_clean (exact copies are gone, fewer boxes to look at) and before perf_models (which makes the far level of
the rails). It needs the .ter and case_auto as separate small shapes; it reads one shape at a time.
Idempotent: art/perf_trim.json marks a level that had it. Alone: python perf_trim.py LEVELROOT [REPORT.json]
"""
import glob, json, os, re, sys, time
import numpy as np
import shapely
import cdae
from config import LEVEL_NAME

PIX_K = 1000.0               # px of 1 m at 1 m (optimize_level.PIX_K)
MARK = "art/perf_trim.json"
AUTO = r"buildings/case_auto/"
DRESS = AUTO + r"|buildings/(relief|details|extras)/"          # no walls: nothing a car can hit under the ground
RAIL = r"railway/rail_[^/]*$"
BURIED = 0.30                # m under the lowest terrain round the triangle
EPS = 0.0015                 # m: the corners of the boxes are rounded to 1 mm
CAP_EPS = 0.0005             # m between the corners of two caps: a wider joint is a crack one can look into
CAP_MAX = 0.20               # m, the longest side of a rail's end cap (0.07 x 0.15 m)
THIN_PX = 0.25               # px: the depth of a corner stone that may be left out
THIN_M = 0.03                # m, the depth of a corner stone (0.025)
SOLID = ("mp_auto_metal", "mp_auto_plaster", "mp_auto_stone", "mp_auto_atlas")          # opaque, one-sided
STONE = "mp_auto_plaster"
STEEL = "mp_rail_steel"
FBOX = "mp_fbox_"


class Ground:
    """The lowest terrain height over rectangles; the file is mapped, not read."""

    def __init__(self, lv):
        blk = None
        for f in glob.glob(f"{lv}/main/**/items.level.json", recursive=True):
            with open(f, encoding="utf-8") as fh:
                for line in fh:
                    if '"TerrainBlock"' in line:
                        blk = json.loads(line)
        self.ok = blk is not None and os.path.exists(f"{lv}/theTerrain.ter")
        if not self.ok:
            return
        self.x0, self.y0, self.z0 = (float(v) for v in blk["position"])
        self.sq, self.k = float(blk["squareSize"]), float(blk["maxHeight"]) / 65535.0
        p = f"{lv}/theTerrain.ter"
        with open(p, "rb") as f:
            self.n = n = int(np.frombuffer(f.read(5)[1:], "<u4")[0])
        self.q = np.memmap(p, "<u2", "r", 5, (n, n))
        self.lay = np.memmap(p, np.uint8, "r", 5 + 2 * n * n, (n, n))

    def low(self, a, b):
        """(m,) the lowest height in the squares the rectangles a..b (m, 2) touch; -inf over a hole, outside, or for a
        rectangle over 64 squares wide."""
        out = np.full(len(a), -np.inf)
        o = np.array([self.x0, self.y0])
        i0 = np.floor((a - o) / self.sq - 1e-6).astype(np.int64)
        i1 = np.floor((b - o) / self.sq + 1e-6).astype(np.int64) + 1
        s = i1 - i0 + 1
        ok = (i0 >= 0).all(1) & (i1 < self.n).all(1) & (s <= 64).all(1)
        for w, h in np.unique(s[ok], axis=0) if ok.any() else ():
            k = np.flatnonzero(ok & (s[:, 0] == w) & (s[:, 1] == h))
            lo, hole = np.full(len(k), 65535, np.int64), np.zeros(len(k), bool)
            for r in range(h):
                for c in range(w):
                    lo = np.minimum(lo, self.q[i0[k, 1] + r, i0[k, 0] + c])
                    hole |= self.lay[i0[k, 1] + r, i0[k, 0] + c] == 255
            out[k] = np.where(hole, -np.inf, self.z0 + lo * self.k)
        return out


# --- the faces of a mesh ----------------------------------------------------------------------------------------------
class Faces:
    """The triangles of one mesh and its flat quads: two triangles in a row that share an edge and make a
    parallelogram."""

    def __init__(self, d, m):
        a = cdae.mesh_arrays(m)
        self.m, self.a = m, a
        names = [x["name"] for x in d["materials"]]
        self.prims = [(int(s), int(c), int(k)) for s, c, k in a["primitives"]]
        self.T = np.concatenate([a["indices"][s:s + c].reshape(-1, 3) for s, c, _ in self.prims]).astype(np.int64)
        self.mat = np.repeat([k & cdae.PRIM_MATERIAL_MASK for _, _, k in self.prims], [c // 3 for _, c, _ in self.prims])
        self.names = np.array(names)[self.mat]
        self.V = a["verts"].astype(np.float64)
        self.drop = np.zeros(len(self.T), bool)

    def quads(self):
        V, T = self.V, self.T
        _, vid = np.unique(np.round(V * 1e4).astype(np.int64), axis=0, return_inverse=True)
        I = vid.ravel()[T]
        A, B = I[:-1], I[1:]
        same = A[:, :, None] == B[:, None, :]
        ok = (same.sum((1, 2)) == 2) & (self.mat[:-1] == self.mat[1:])
        ia = np.argmin(same.any(2), 1)                          # the corner of the first that the second has not
        ib = np.argmin(same.any(1), 1)
        r = np.arange(len(A))
        p0, p1, p2 = V[T[:-1][r, ia]], V[T[:-1][r, (ia + 1) % 3]], V[T[:-1][r, (ia + 2) % 3]]
        p3 = V[T[1:][r, ib]]
        ok &= np.abs(p1 + p2 - p0 - p3).max(1) < 2 * EPS        # p1, p2: the shared edge, the diagonal
        n = -np.cross(p1 - p0, p2 - p0)                         # the engine stores clockwise triangles
        area = np.linalg.norm(n, axis=1)
        ok &= area > 1e-7
        take, i, okl = [], 0, ok.tolist()
        while i < len(okl):
            if okl[i]:
                take.append(i)
                i += 1
            i += 1
        t = np.array(take, np.int64)
        self.tri = t                                            # the quad is triangles t and t + 1
        self.P = np.stack([p0[t], p1[t], p3[t], p2[t]], 1)      # round the edge
        self.N = n[t] / area[t][:, None]
        self.area = area[t]
        self.C = self.P.mean(1)
        self.ids = np.stack([I[t, ia[t]], I[t, (ia[t] + 1) % 3], I[t + 1, ib[t]], I[t, (ia[t] + 2) % 3]], 1)
        self.qmat = self.mat[t]
        return self

    def boxes(self):
        """The runs of 4-6 quads that are the sides of one box: centre, axes, half sizes, the sides there are."""
        n = len(self.tri)
        best = np.zeros(n, np.int64)
        for L in (6, 5, 4):
            if n < L:
                continue
            w = np.arange(n - L + 1)[:, None] + np.arange(L)
            s = np.sort(self.ids[w].reshape(-1, 4 * L), 1)
            ok = (np.diff(s, axis=1) != 0).sum(1) == 7
            ok &= (self.qmat[w] == self.qmat[w[:, :1]]).all(1) & (best[:len(w)] == 0)
            k = np.flatnonzero(ok)
            if not len(k):
                continue
            N = self.N[w[k]]
            G = np.abs(np.einsum("nij,nkj->nik", N, N))         # sides are parallel or at right angles
            good = ((G < 0.02) | (G > 0.98)).all((1, 2))
            C = self.C[w[k]]                                    # no side twice
            D = np.linalg.norm(C[:, :, None] - C[:, None], axis=3) + np.eye(L) * 9
            best[k[good & (D.min((1, 2)) > EPS)]] = L
        start, i, bl = [], 0, best.tolist()
        while i < n:
            if bl[i]:
                start.append(i)
                i += bl[i]
            else:
                i += 1
        self.owner = np.full(n, -1, np.int64)
        nb = len(start)
        self.cen, self.ax, self.half = np.zeros((nb, 3)), np.zeros((nb, 3, 3)), np.zeros((nb, 3))
        self.side = np.full((nb, 6), -1, np.int64)              # +x -x +y -y +z -z of its axes: the quad, or -1
        self.out = np.zeros(nb, bool)                           # every side looks outwards
        keep = np.ones(nb, bool)
        for b, i in enumerate(start):
            q = np.arange(i, i + bl[i])
            _, f = np.unique(self.ids[q], return_index=True)
            P = self.P[q].reshape(-1, 3)[f]
            N = self.N[q]
            x = N[0]
            y = N[np.argmax(np.abs(N @ x) < 0.02)]
            y = y - x * (x @ y)
            y /= np.linalg.norm(y)
            A = np.array([x, y, np.cross(x, y)])
            c = P.mean(0)
            s = (P - c) @ A.T
            h = np.abs(s).max(0)
            if (np.abs(np.abs(s) - h) > 2 * EPS).any():
                keep[b] = False
                continue
            r = (self.C[q] - c) @ A.T
            j = np.abs(np.abs(r) - h).argmin(1)                 # the side a quad lies on
            t = np.abs(N @ A.T).argmax(1)
            if (j != t).any():                                  # a very thin box: by its normal
                j = t
            v = r[np.arange(len(q)), j]
            self.side[b, 2 * j + (v < 0)] = q
            self.cen[b], self.ax[b], self.half[b] = c, A, h
            self.out[b] = ((N @ A.T)[np.arange(len(q)), j] * v > 0).all() and (self.side[b] >= 0).sum() == len(q)
            self.owner[q] = b
        self.boxed = keep
        return self


def buried(f, pos, ground):
    W = f.V[f.T] + pos
    return W[:, :, 2].max(1) < ground.low(W[:, :, :2].min(1), W[:, :, :2].max(1)) - BURIED


def closed_in(f):
    """The quads that lie whole on or in another solid box: bool per quad."""
    hid = np.zeros(len(f.tri), bool)
    if not len(f.cen):
        return hid
    mats = f.names[f.tri]
    solid = np.isin(mats, SOLID)
    first = f.side.max(1)                                       # any quad of the box, for its material
    miss = f.side < 0
    side_n = np.concatenate([f.ax, -f.ax], 1)[:, [0, 3, 1, 4, 2, 5]]                    # (nb, 6, 3)
    mdir = (side_n * miss[:, :, None]).sum(1)                   # the way the open side looks (one at most)
    nm = miss.sum(1)
    cover = np.flatnonzero(f.boxed & f.out & solid[first] & ((nm == 0) | ((nm == 1) & (np.abs(mdir[:, 2]) < 0.02))))
    cand = np.flatnonzero(solid)
    if not len(cover) or not len(cand):
        return hid
    e = np.abs(f.ax[cover] * f.half[cover][:, :, None]).sum(1) + EPS
    tree = shapely.STRtree(shapely.box(f.cen[cover, 0] - e[:, 0], f.cen[cover, 1] - e[:, 1],
                                       f.cen[cover, 0] + e[:, 0], f.cen[cover, 1] + e[:, 1]))
    qi, bi = tree.query(shapely.points(f.C[cand][:, :2]))
    q, b = cand[qi], cover[bi]
    ok = (f.owner[q] != b) & (np.abs(f.C[q, 2] - f.cen[b, 2]) <= e[bi][:, 2])
    q, b = q[ok], b[ok]
    s = np.einsum("nij,nkj->nik", f.P[q] - f.cen[b][:, None], f.ax[b])                  # corners in the box
    ok = (np.abs(s) <= f.half[b][:, None] + EPS).all((1, 2))
    q, b, s = q[ok], b[ok], s[ok]
    # a box open towards the wall hides only the faces of boxes open on the same side
    o = f.owner[q]
    same = (o >= 0) & f.boxed[o] & (np.einsum("nij,nj->ni", np.where(miss[o][:, :, None], side_n[o], 0), mdir[b]) > 0.99).any(1)
    ok = (nm[b] == 0) | same
    q, b, s = q[ok], b[ok], s[ok]
    # a face in the plane of a side of the box, looking the same way: that side must be there, and be the one that stays
    d = np.einsum("nij,nj->ni", side_n[b], f.N[q])
    j = d.argmax(1)
    r = np.arange(len(q))
    sg = np.where(j % 2 == 0, 1.0, -1.0)
    flush = (d[r, j] > 0.98) & (s[r, :, j // 2] * sg[:, None] > f.half[b, j // 2][:, None] - 2 * EPS).all(1)
    g = f.side[b, j]
    lower = (f.area[g] > f.area[q]) | ((f.area[g] == f.area[q]) & (g < q))              # one order: no two hide each other
    ok = ~flush | ((g >= 0) & lower)
    hid[q[ok]] = True
    return hid


def flat_stones(f, near):
    """The thin sides of the corner stones, seen from `near` m from the shape's centre or further: bool per quad."""
    out = np.zeros(len(f.tri), bool)
    miss = f.side < 0
    for b in np.flatnonzero(f.boxed & f.out & (miss.sum(1) == 1)):
        front = int(miss[b].argmax()) ^ 1                       # the side across from the open one
        j = front // 2
        depth = 2 * f.half[b, j]
        q = f.side[b]
        if f.names[f.tri[q[front]]] != STONE or depth > THIN_M or abs(f.ax[b, j, 2]) > 0.02 or \
                depth * 4 > 2 * np.delete(f.half[b], j).min():
            continue
        if depth * PIX_K <= THIN_PX * (near - np.linalg.norm(f.cen[b] - f.centre) - np.linalg.norm(f.half[b])):
            out[[int(k) for k in q if k >= 0 and k != q[front]]] = True
    return out


def inside_out(f):
    """The faces of the flower boxes turned inwards whose twin looks outwards: bool per quad."""
    out = np.zeros(len(f.tri), bool)
    k = np.flatnonzero(np.char.startswith(f.names[f.tri].astype(str), FBOX) & (f.owner >= 0))
    by = {}
    for q, key in zip(k.tolist(), map(tuple, np.sort(f.ids[k], 1).tolist())):
        by.setdefault((int(f.qmat[q]),) + key, []).append(q)
    for g in by.values():
        if len(g) < 2:
            continue
        o = f.owner[g]
        good = f.boxed[o] & (np.abs(f.cen[o] - f.cen[o[0]]).max(1) < 2 * EPS)
        face = np.einsum("ni,ni->n", f.N[g], f.C[g] - f.cen[o]) > 0
        if good.all() and face.any():
            out[[q for q, w in zip(g, face) if not w]] = True
    return out


def joint_caps(fs):
    """The back-to-back end caps in the meshes of one level of a rail tile: [bool per quad] for each."""
    out = [np.zeros(len(f.tri), bool) for f in fs]
    P, N, at = [], [], []
    for i, f in enumerate(fs):
        e = np.linalg.norm(f.P - np.roll(f.P, 1, 1), axis=2).max(1)
        k = np.flatnonzero((f.names[f.tri] == STEEL) & (e < CAP_MAX) & (np.abs(f.N[:, 2]) < 0.1))
        P.append(f.P[k]), N.append(f.N[k]), at.append(np.stack([np.full(len(k), i), k], 1))
    P, N, at = np.concatenate(P), np.concatenate(N), np.concatenate(at)
    if len(P) < 2:
        return out
    C = P.mean(1)
    a, b = shapely.STRtree(shapely.points(C[:, :2])).query(shapely.box(*(C[:, :2] - CAP_EPS).T, *(C[:, :2] + CAP_EPS).T))
    ok = (a < b) & (np.einsum("ni,ni->n", N[a], N[b]) < -0.95)
    a, b = a[ok], b[ok]
    ok = np.linalg.norm(P[a][:, :, None] - P[b][:, None], axis=3).min(2).max(1) <= CAP_EPS
    for i, k in at[np.unique(np.concatenate([a[ok], b[ok]]))]:
        out[i][k] = True
    return out


def compact(f):
    """The mesh without the dropped triangles and the vertices only they used."""
    m, keep = f.m, ~f.drop
    nv = m["verts"][0]
    used = np.zeros(nv, bool)
    used[f.T[keep]] = True
    new = np.cumsum(used) - 1
    prims, idx, o, t = [], [], 0, 0
    for s, c, k in f.prims:
        T = f.T[t:t + c // 3][keep[t:t + c // 3]]
        t += c // 3
        if len(T):
            idx.append(new[T].ravel())
            prims.append((o, 3 * len(T), k))
            o += 3 * len(T)
    for name in cdae.MESH_VECTORS:
        n, size, data = m[name]
        if name not in ("primitives", "indices", "encodedNorms") and n == nv:
            b = np.frombuffer(data, np.uint8).reshape(n, size)[used]
            m[name] = (len(b), size, b.tobytes())
    if m["encodedNorms"][0] == nv:
        m["encodedNorms"] = (int(used.sum()), 1, np.frombuffer(m["encodedNorms"][2], np.uint8)[used].tobytes())
    m["indices"] = (o, 4, np.concatenate(idx).astype("<u4").tobytes())
    m["primitives"] = (len(prims), 12, np.array(prims, "<i4").tobytes())
    m["vertsPerFrame"] = int(used.sum())


def levels(d):
    """[(nearest distance to the shape's centre it is drawn from, [mesh])], the finest first."""
    det = np.frombuffer(d["details"][2], "<i4").reshape(-1, 13)
    size = np.frombuffer(d["details"][2], "<f4").reshape(-1, 13)[:, 3]
    objs = np.frombuffer(d["objects"][2], "<i4").reshape(-1, 6)
    out, near = [], 0.0
    for r in np.argsort(-size):
        if size[r] <= 0:
            continue
        k = int(det[r, 2])
        out.append((near, [d["meshes"][ob[2] + k] for ob in objs if 0 <= k < ob[1] and d["meshes"][ob[2] + k]["type"] == 0]))
        near = d["radius"] * PIX_K / float(size[r])
    return out


def trim_shape(d, rel, pos, ground, st):
    """The shape d without its hidden faces; pos: where its one TSStatic stands, or None. Returns True if it changed."""
    auto, rail, ch = re.search(AUTO, rel), re.search(RAIL, rel), False
    fbox = any(m["name"].startswith(FBOX) for m in d["materials"])
    done = set()
    for near, ms in levels(d):
        ms = [m for m in ms if id(m) not in done]
        done |= {id(m) for m in ms}
        fs = [Faces(d, m) for m in ms if m["primitives"][0]]

        def drop(f, q, what):
            t = np.zeros(len(f.T), bool)
            t[f.tri[q]] = t[f.tri[q] + 1] = True
            count(f, t, what)

        def count(f, t, what):
            st["triangles"][what] = st["triangles"].get(what, 0) + int((t & ~f.drop).sum())
            f.drop |= t
        for f in fs:
            st["triangles_before"] += len(f.T)
            st["vertices_before"] += len(f.V)
            if pos is not None and ground.ok and not rail:
                count(f, buried(f, pos, ground), "buried")
            if auto or fbox:
                f.quads().boxes()
                f.centre = np.array(d["center"])
            if auto:
                drop(f, closed_in(f), "closed_in")
                if near > 0:
                    drop(f, flat_stones(f, near), "stone_sides")
            elif fbox:
                drop(f, inside_out(f), "flower_boxes")
        if rail and fs:
            for f, q in zip(fs, joint_caps([f.quads() for f in fs])):
                drop(f, q, "rail_caps")
        for f in fs:
            if f.drop.all():                                    # a level needs something to draw: left as it is
                st["whole_meshes_kept"] += 1
                f.drop[:] = False
            if f.drop.any():
                compact(f)
                ch = True
            st["triangles_after"] += int((~f.drop).sum())
            st["vertices_after"] += f.m["verts"][0]
    return ch


def places(lv):
    """{shape path under the level: position}; None for one that is turned, scaled, placed twice or not a TSStatic."""
    out = {}
    pre = "/levels/" + LEVEL_NAME + "/"
    for p in glob.glob(f"{lv}/main/**/items.level.json", recursive=True):
        with open(p, encoding="utf-8") as f:
            for line in f:
                if pre + "art/shapes/" not in line:
                    continue
                o = json.loads(line)
                s = "/" + str(o.get("shapeName", "")).lstrip("/")
                if not s.startswith(pre):
                    continue
                s = s[len(pre):]
                plain = o.get("class") == "TSStatic" and s not in out and not o.get("rotationMatrix") and \
                    (o.get("scale") or [1, 1, 1]) == [1, 1, 1]
                out[s] = np.array(o.get("position", [0, 0, 0]), np.float64) if plain else None
    return out


def trim_step(root, report=None, workers=1):
    """workers is not used: one shape at a time is fast enough and keeps the memory small."""
    t0 = time.time()
    lv = root if os.path.isdir(os.path.join(root, "main")) else os.path.join(root, "levels", LEVEL_NAME)
    if os.path.exists(os.path.join(lv, MARK)):
        print("perf_trim: already run on this level (%s): nothing done" % MARK, flush=True)
        return {"skipped": "already run"}
    paths = [p for p in sorted(glob.glob(f"{lv}/art/shapes/**/*.cdae", recursive=True))
             if re.search(DRESS + "|" + RAIL, p.replace(os.sep, "/")) and not p.endswith("_col.cdae")]
    if not paths:
        print("perf_trim: no compiled house dressing or rails (.cdae) in this level: nothing done", flush=True)
        return {"skipped": "no .cdae"}
    ground, at = Ground(lv), places(lv)
    fams = {}
    for i, p in enumerate(paths):
        rel = os.path.relpath(p, lv).replace(os.sep, "/")
        st = fams.setdefault(rel.split("/")[-2], dict(
            shapes=0, shapes_written=0, triangles_before=0, triangles_after=0, vertices_before=0, vertices_after=0,
            bytes_before=0, bytes_after=0, whole_meshes_kept=0, triangles={}))
        size = os.path.getsize(p)
        st["shapes"] += 1
        st["bytes_before"] += size
        d = cdae.read(p)
        if trim_shape(d, rel, at.get(rel), ground, st):
            data = cdae.encode_raw(d)
            _write(p, data)
            size = len(data)
            st["shapes_written"] += 1
        st["bytes_after"] += size
        if i % 400 == 399:
            print("perf_trim: %d of %d shapes, %.0f s" % (i + 1, len(paths), time.time() - t0), flush=True)
    if not any(s["shapes_written"] for s in fams.values()):
        print("perf_trim: no hidden faces found: nothing done", flush=True)
        return {"skipped": "nothing hidden"}
    out = dict(families=fams, seconds=round(time.time() - t0))
    for k in ("shapes_written", "triangles_before", "triangles_after", "vertices_before", "vertices_after", "bytes_before",
              "bytes_after"):
        out[k] = sum(s[k] for s in fams.values())
    _write(os.path.join(lv, MARK), json.dumps(out, indent=1).encode())
    print("perf_trim:", json.dumps(out), flush=True)
    if report:
        _write(report, json.dumps(out, indent=1).encode())
    return out


def _write(path, data):
    """A new file in the place of the old one: the level may be a hard-linked copy (cp -al)."""
    with open(path + ".tmp", "wb") as f:
        f.write(data)
    os.replace(path + ".tmp", path)


if __name__ == "__main__":
    trim_step(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
