"""v3.5: nothing on or beside the road breaks a tyre (a finishing step on the compiled level, after road_lips and
roofs_two_sided, before the perf steps; alone: python tyre_edges.py LEVELROOT [REPORT.json]).

In BeamNG a puncture is a tyre beam breaking on a sharp impact: a vertical edge of about 3 to 45 cm that a wheel meets
at speed. Counted on cross-sections every 3 m of the 259 km of AI roads, to 1 m beyond their edge (2026-12-22): 43,177
such edges before, 4,291 after; along the lanes 6,942 before, 736 after. What is left is mostly the foot of walls over
STEP_MAX, the outer side of walls on a narrow ledge, and terrain beside the road.

1. WALLS (drawn and collision): the low walls at the asphalt (top up to LOW over it: the edge walls on the valley side)
   go down flush with the road, where they hold no higher ground, nothing stands on them and there is no drop over DROP
   behind them (or a guard rail stands there). A wall is one run of joined tops: all of it goes when SOFT of it at most
   speaks against it, or one part of at least SPLIT m does, or it stays as drawn and only gets a ramp. Nothing shorter
   than STUB is left standing. A straight wall up to HIGH that begins head on in a lane goes up from the asphalt in a
   slope of END_TAN. Only heights of corners change, the same in every detail level: no crack opens.
2. RAMPS (collision only, not drawn): every other vertical edge within REACH of a road gets a slope at its foot, from
   the edge itself down to BURY under the lower surface, TAN steep (at most 45 degrees). Kerbs and islands keep their
   look and their height, a wheel rolls up them. Where a row of ramps ends a fan of slopes closes it; where none fits
   the last piece goes. No ramp is higher than STEP_MAX over the ground or stands on another ramp, posts get none. New
   shapes roads/tyre_ramps_*_col.cdae ("Collision Mesh"), which perf_collision and perf_stream leave alone.
3. PROPS: trees and street objects on the carriageway move over its edge (a lamp with its light) or go.

Not touched: buildings in the road, guard rails, walls over HIGH, corners of walls over LOW, the railway's own track.
Refuses a second run (MARK).
"""
import collections, json, os, re, resource, sys, time, uuid
import numpy as np
from scipy.spatial import cKDTree
import cdae
import lite
from config import LEVEL_NAME

MARK = "art/tyre_edges.json"
STEP_MIN, STEP_MAX = 0.025, 0.45    # m: a lower edge is rolled over, a higher one is a wall or a drop
STEP_END = 0.05         # what the open end of a row of ramps may leave
REACH = 1.3             # m beyond the edge of the AI road (its width is the carriageway's)
LEVEL_DZ = 1.5          # m: an edge this far over or under the road's own height belongs to another level
CELL = 1.0              # m, cells of the face index
CHUNK, BLOCK = 500000, 16
COARSE = 2.0            # m, cells of the band round the roads

LOW = 0.45              # m: a wall top at most this over the asphalt goes down to it
HIGH = 1.4              # m: the end of a wall up to this high becomes a slope
END_TAN = 0.5           # the slope along the wall
FLUSH = 0.01            # m under the asphalt beside it
UNDER = 0.03            # m under the asphalt over it
SIDE = 0.8              # m: the asphalt is looked for this far from a wall corner
BEHIND = 1.0            # m: the ground a wall may hold
HOLDS = 0.06            # m: ground behind a wall this much over the asphalt is held by it
GRADE = 0.12            # and this per m of distance (roads climb and lean)
RUN = 0.6               # m: a wall that is LOW nearly everywhere may be this high at some places and go too
SOFT = 0.1              # share of a run of wall that may be a little too high or hold a little ground
SPLIT = 10.0            # m: a part of a run that goes down while the rest stays
STUB = 3.0              # m: nothing shorter is left standing, or cut out of a wall
JOINT = 0.25            # m between two pieces of one wall
DROP = 1.5              # m: a wall over a deeper drop stays, unless a guard rail stands within RAIL_NEAR of it
RAIL_NEAR = 3.0
TOUCH = 0.05            # m: a wall end this near another wall is no end
SHORT = 1.5             # m: a wall end shorter than this has no slope

TAN = 0.7               # slope of the ramps up to KERB m high (35 degrees), steeper to 45 degrees over it
KERB = 0.2
BURY = 0.012
FAN = 6                 # faces of the slope that closes the end of a row
TURNS = 16
THIN = 0.35             # m: a free-standing top smaller than this is a post, no wheel rolls over it
PIECE = 0.7             # m, longest ramp face along the edge
TILE = 512.0            # m
UP = 0.5                # |normal z| over this: a face a wheel stands on
OUT = 0.35              # m beyond the edge: where a prop in the road goes
SOLID = re.compile(r"prop_|tree_|holm_|italy_palm|cypress_tree|fanpalm")
RAIL = ("railway/",)
WALLS = re.compile(r"walls/r?walls_")
ROADS = re.compile(r"roads/road_(m3_)?[-+]\d")
PAVED = re.compile(r"mp_(road|hard|path)_(?!wall|bank)")
BUILT = re.compile(r"buildings/|landmarks/")


# --- the level -------------------------------------------------------------------------------------------------------
def ai_roads(lv):
    """[(name, nodes (n, 4))] of the drivable AI roads."""
    out = []
    for f in lite.items_files(lv):
        if os.sep + "AIRoads" + os.sep not in f:
            continue
        with open(f, encoding="utf-8") as h:
            for l in h:
                o = json.loads(l) if l.strip() else {}
                if o.get("class") == "DecalRoad" and o.get("drivability", 0) > 0 and len(o.get("nodes", ())) > 1:
                    out.append((o.get("name", ""), np.asarray(o["nodes"], np.float64)))
    return out


class Reach:
    """How far a place is from the edge of the nearest AI road (m, negative inside it), and that road's height."""

    def __init__(self, roads, step=0.5):
        P = []
        for _, n in roads:
            s = np.r_[0, np.cumsum(np.hypot(*np.diff(n[:, :2], axis=0).T))]
            q = np.linspace(0, s[-1], max(int(s[-1] / step), 1) + 1)
            P.append(np.stack([np.interp(q, s, n[:, k]) for k in range(4)], 1))
        self.P = np.concatenate(P)
        self.t = cKDTree(self.P[:, :2])
        self.w = float(self.P[:, 3].max()) / 2

    def __call__(self, xy, z, reach=REACH):
        """(n,) distance to the edge of the nearest road at this level; inf where none is within reach."""
        out = np.full(len(xy), np.inf)
        for a in range(0, len(xy), 200000):
            s = slice(a, a + 200000)
            d, i = self.t.query(xy[s], k=12, distance_upper_bound=self.w + reach + 0.3)
            ok = np.isfinite(d)
            i = np.where(ok, i, 0)
            e = np.where(ok & (np.abs(self.P[i, 2] - z[s][:, None]) < LEVEL_DZ), d - self.P[i, 3] / 2, np.inf)
            out[s] = e.min(1)
        return out

    def cells(self, reach):
        """The set of COARSE cells within reach of a road, as a lookup (origin, bool raster)."""
        r = self.P[:, 3] / 2 + reach
        o = np.floor((self.P[:, :2] - r[:, None]).min(0) / COARSE).astype(np.int64) - 1
        n = np.ceil((self.P[:, :2] + r[:, None]).max(0) / COARSE).astype(np.int64) + 2 - o
        R = np.zeros((n[1], n[0]), bool)
        k = int(np.ceil(r.max() / COARSE)) + 1
        c = np.floor(self.P[:, :2] / COARSE).astype(np.int64) - o
        for dy in range(-k, k + 1):
            for dx in range(-k, k + 1):
                s = np.hypot(max(abs(dx) - 1, 0), max(abs(dy) - 1, 0)) * COARSE <= r
                y, x = c[s, 1] + dy, c[s, 0] + dx
                g = (y >= 0) & (x >= 0) & (y < n[1]) & (x < n[0])
                R[y[g], x[g]] = True
        return o, R


def touches(R, W):
    """(m,) the triangles W whose box touches a cell of R = (origin, raster)."""
    o, r = R
    S = getattr(touches, "sum", None)
    if S is None or S[0] is not r:
        c = np.zeros((r.shape[0] + 1, r.shape[1] + 1), np.int32)
        c[1:, 1:] = r.cumsum(0, dtype=np.int32).cumsum(1, dtype=np.int32)
        touches.sum = S = (r, c)
    c = S[1]
    lim = np.array([r.shape[1], r.shape[0]])
    lo = np.clip(np.floor(W[:, :, :2].min(1) / COARSE).astype(np.int64) - o, 0, lim)
    hi = np.clip(np.floor(W[:, :, :2].max(1) / COARSE).astype(np.int64) - o + 1, 0, lim)
    return c[hi[:, 1], hi[:, 0]] - c[lo[:, 1], hi[:, 0]] - c[hi[:, 1], lo[:, 0]] + c[lo[:, 1], lo[:, 0]] > 0


def normals_z(W):
    n = np.cross(W[:, 1] - W[:, 0], W[:, 2] - W[:, 0])
    return np.abs(n[:, 2]) / np.maximum(np.linalg.norm(n, axis=1), 1e-12)


class Terrain:
    """The terrain on the triangles the game draws: even squares split from 00 to 11, odd ones from 10 to 01."""

    def __init__(self, lv):
        self.H, self.sq = lite.read_terrain(lv)
        for f in lite.items_files(lv):
            with open(f, encoding="utf-8") as h:
                for l in h:
                    if '"TerrainBlock"' in l:
                        self.x0, self.y0 = json.loads(l)["position"][:2]

    def __call__(self, x, y):
        H, n = self.H, self.H.shape[0]
        c, r = (x - self.x0) / self.sq, (y - self.y0) / self.sq
        i, j = (np.clip(np.floor(v).astype(np.int64), 0, n - 2) for v in (c, r))
        u, v = np.clip(c - i, 0, 1), np.clip(r - j, 0, 1)
        a, b, d, e = H[j, i], H[j, i + 1], H[j + 1, i], H[j + 1, i + 1]
        even = np.where(u >= v, a + u * (b - a) + v * (e - b), a + v * (d - a) + u * (e - d))
        odd = np.where(u + v <= 1, a + u * (b - a) + v * (d - a), e + (1 - u) * (d - e) + (1 - v) * (b - e))
        return np.where((i + j) & 1, odd, even).astype(np.float64)


class Faces:
    """The faces a wheel can stand on, seen from above in cells of CELL m, each with a label."""

    def __init__(self, tri, lab, R=None):
        """R: (origin, raster) of the COARSE cells that count."""
        self.more = []
        self.tri, self.lab, self.R = np.asarray(tri, np.float32), np.asarray(lab, np.int32), R
        n = len(self.tri)
        lo, hi = np.zeros((n, 2), np.int32), np.zeros((n, 2), np.int32)
        for k in range(0, n, CHUNK):
            t = self.tri[k:k + CHUNK, :, :2]
            lo[k:k + CHUNK], hi[k:k + CHUNK] = np.floor(t.min(1) / CELL), np.floor(t.max(1) / CELL)
        # blocks of BLOCK x BLOCK cells, only those with faces have a place in the index
        self.o = (lo.min(0) if n else np.zeros(2, np.int32)).astype(np.int64)
        self.n = (hi.max(0) if n else self.o) - self.o + 1
        nb = self.n // BLOCK + 1
        self.block = np.full(nb[1] * nb[0] + 1, -1, np.int32)
        self.nb, keys, rows, used = nb, [], [], 0
        for k in range(0, n, CHUNK):
            a = (lo[k:k + CHUNK] - self.o)
            w = hi[k:k + CHUNK] - lo[k:k + CHUNK] + 1
            cnt = w[:, 0] * w[:, 1]
            row = np.repeat(np.arange(len(cnt)), cnt)
            off = np.arange(len(row)) - np.repeat(np.cumsum(cnt) - cnt, cnt)
            y, x = a[row, 1] + off // w[row, 0], a[row, 0] + off % w[row, 0]
            if R is not None:
                c = np.floor((np.stack([x, y], 1) + self.o) * (CELL / COARSE)).astype(np.int64) - R[0]
                g = ((c >= 0) & (c < [R[1].shape[1], R[1].shape[0]])).all(1)
                g[g] = R[1][c[g, 1], c[g, 0]]
                y, x, row = y[g], x[g], row[g]
            b = y // BLOCK * nb[0] + x // BLOCK
            new = np.unique(b)
            new = new[self.block[new] < 0]
            self.block[new] = np.arange(used, used + len(new))
            used += len(new)
            keys.append((self.block[b].astype(np.int64) * BLOCK ** 2 + y % BLOCK * BLOCK + x % BLOCK).astype(np.int32))
            rows.append((row + k).astype(np.int32))
        k = np.concatenate(keys) if keys else np.zeros(0, np.int32)
        self.ptr = np.r_[0, np.cumsum(np.bincount(k, minlength=used * BLOCK ** 2 + 1))]
        o = np.argsort(k, kind="stable")
        self.face = (np.concatenate(rows) if rows else k)[o]

    def add(self, tri, lab):
        """More faces, in an index of their own."""
        if len(tri):
            self.more.append(Faces(tri, lab, self.R))

    def hits(self, x, y, chunk=60000):
        """(point, label, height) of every face over or under every point, in chunks."""
        for f in [self] + self.more:
            for p, i, z in f._hits(x, y, chunk):
                yield p, f.lab[i], z

    def _hits(self, x, y, chunk):
        """(point, face, height) of every face over or under every point, in chunks."""
        c = np.floor(np.stack([x, y], 1) / CELL).astype(np.int64) - self.o
        ok = ((c >= 0) & (c < self.n)).all(1)
        c[~ok] = 0
        k = self.block[c[:, 1] // BLOCK * self.nb[0] + c[:, 0] // BLOCK].astype(np.int64)
        ok &= k >= 0
        k = np.where(ok, k * BLOCK ** 2 + c[:, 1] % BLOCK * BLOCK + c[:, 0] % BLOCK, 0)
        a, m = self.ptr[k], np.where(ok, self.ptr[k + 1] - self.ptr[k], 0)
        for s in range(0, len(x), chunk):
            mm = m[s:s + chunk]
            row = np.repeat(np.arange(len(mm)), mm)
            if not len(row):
                continue
            f = self.face[a[s:s + chunk][row] + np.arange(len(row)) - np.repeat(np.cumsum(mm) - mm, mm)]
            t = self.tri[f].astype(np.float64)
            px, py = x[s:s + chunk][row] - t[:, 0, 0], y[s:s + chunk][row] - t[:, 0, 1]
            ax, ay, bx, by = (t[:, 1, 0] - t[:, 0, 0], t[:, 1, 1] - t[:, 0, 1],
                              t[:, 2, 0] - t[:, 0, 0], t[:, 2, 1] - t[:, 0, 1])
            d = ax * by - ay * bx
            d = np.where(np.abs(d) < 1e-9, np.inf, d)
            u, v = (px * by - py * bx) / d, (ax * py - ay * px) / d
            h = (u >= -1e-5) & (v >= -1e-5) & (u + v <= 1 + 1e-5)
            z = t[:, 0, 2] + u * (t[:, 1, 2] - t[:, 0, 2]) + v * (t[:, 2, 2] - t[:, 0, 2])
            yield s + row[h], f[h], z[h]


class Ground:
    """What a wheel stands on: the terrain and the faces. own: labels to leave out."""

    def __init__(self, terrain, faces):
        self.terrain, self.faces = terrain, faces

    def below(self, x, y, zmax, skip=None):
        """(height, label) of the highest surface not over zmax (label -1: the terrain; -inf when all is over it)."""
        z = self.terrain(x, y)
        z = np.where(z <= zmax, z, -np.inf)
        lab = np.full(len(x), -1, np.int64)
        for p, f, h in self.faces.hits(x, y):
            k = h <= zmax[p]
            if skip is not None:
                k &= ~skip[f]
            p, f, h = p[k], f[k], h[k]
            o = np.argsort(h, kind="stable")          # the last write of a point is its highest
            p, f, h = p[o], f[o], h[o]
            up = h > z[p]
            z[p[up]], lab[p[up]] = h[up], f[up]
        return z, lab

    def covered(self, x, y, lo, hi, only):
        """(n,) is there a face of the labels `only` between the heights lo and hi."""
        out = np.zeros(len(x), bool)
        for p, f, h in self.faces.hits(x, y):
            out[p[(h > lo[p]) & (h < hi[p]) & only[f]]] = True
        return out


def statics(lv):
    """(file, line number, object, path) of every shape of the level that collides."""
    root = os.path.dirname(os.path.dirname(lv))
    for f in lite.items_files(lv):
        with open(f, encoding="utf-8") as h:
            for k, l in enumerate(h):
                if '"TSStatic"' not in l:
                    continue
                o = json.loads(l)
                p = os.path.join(root, o["shapeName"].lstrip("/"))
                if o.get("collisionType", "Visible Mesh Final") != "None" and p.endswith(".cdae") and os.path.exists(p):
                    yield f, k, o, p


def place(o, P):
    s = o.get("scale", 1)
    P = P * np.asarray(s if isinstance(s, list) else [s] * 3, np.float64)
    if "rotationMatrix" in o:
        P = P @ np.asarray(o["rotationMatrix"], np.float64).reshape(3, 3)
    return P + np.asarray(o.get("position", [0, 0, 0]), np.float64)


def col_mesh(path):
    """(positions, triangles, material per triangle, names) of what a shape collides with: its finest level, or the
    mesh of a collision-only shape."""
    d = cdae.read(path)
    mats = [m["name"] for m in d["materials"]]
    lv = lite.levels(d)
    if lv:
        return lv[0][1], lv[0][2], lv[0][3], mats
    P, T, M, o = [], [], [], 0
    for m in d["meshes"]:
        if m["type"] != 0:
            continue
        a = cdae.mesh_arrays(m)
        I = a["indices"].reshape(-1, 3).astype(np.int64)
        tm = np.zeros(len(I), np.int64)
        for s, c, f in a["primitives"]:
            tm[s // 3:(s + c) // 3] = f & cdae.PRIM_MATERIAL_MASK
        P.append(a["verts"].astype(np.float64)), T.append(I + o), M.append(tm)
        o += len(a["verts"])
    if not P:
        return np.zeros((0, 3)), np.zeros((0, 3), np.int64), np.zeros(0, np.int64), mats
    return np.concatenate(P), np.concatenate(T), np.concatenate(M), mats


def open_edges(W):
    """The edges of the faces W (k, 3, 3) that no other face of W shares: (a, b, outward normal in plan, face)."""
    q = np.round(W.reshape(-1, 3) / 0.001).astype(np.int64)
    _, v = np.unique(q, axis=0, return_inverse=True)
    v = v.reshape(-1, 3)
    e = np.concatenate([v[:, [0, 1]], v[:, [1, 2]], v[:, [2, 0]]])
    n = int(v.max()) + 1 if len(v) else 1
    key = np.minimum(e[:, 0], e[:, 1]) * n + np.maximum(e[:, 0], e[:, 1])
    _, inv, cnt = np.unique(key, return_inverse=True, return_counts=True)
    i = np.flatnonzero(cnt[inv.ravel()] == 1)
    f, c = i % len(v), i // len(v)
    a, b, t = W[f, c], W[f, (c + 1) % 3], W[f, (c + 2) % 3]
    d = b[:, :2] - a[:, :2]
    ln = np.hypot(*d.T)
    ok = ln > 0.004
    a, b, t, d, f = a[ok], b[ok], t[ok], d[ok] / ln[ok, None], f[ok]
    o = np.stack([d[:, 1], -d[:, 0]], 1)
    s = ((t[:, :2] - a[:, :2]) * o).sum(1)
    return a, b, np.where(s[:, None] > 0, -o, o), f


def load(lv, reach):
    """Everything a wheel can stand on round the roads: (faces, labels' names, kinds). A label is shape | material."""
    R = reach.cells(REACH + 1.6)
    T, L, names = [], [], []
    for f, k, o, p in statics(lv):
        P, I, M, mats = col_mesh(p)
        if not len(I):
            continue
        W = place(o, P)[I]
        s = touches(R, W)
        W, M = W[s], M[s]
        s = normals_z(W) > 0.05
        if s.any():
            T.append(W[s].astype(np.float32))
            L.append((M[s] + len(names)).astype(np.int32))
            names += [o["shapeName"].split("/art/shapes/")[-1] + "|" + m for m in mats]
    L = np.concatenate(L)
    tri = np.empty((len(L), 3, 3), np.float32)
    k = 0
    while T:                                # one shape at a time: no second copy of them all
        t = T.pop(0)
        tri[k:k + len(t)] = t
        k += len(t)
    return Faces(tri, L, R), names


# --- 1. walls --------------------------------------------------------------------------------------------------------
def ring(r):
    a = np.arange(0, 2 * np.pi - 1e-6, 2 * np.pi / (8 if r < 0.45 else 14))
    return np.stack([np.cos(a), np.sin(a)], 1) * r


def beside(ground, xy, z, skip, below, rs):
    """(height of the nearest surface not skipped, m to it): rings of points round every place, nearest first; it is
    at most 0.15 m over z and `below` m under it. nan where there is none."""
    A, D = np.full(len(xy), np.nan), np.full(len(xy), np.nan)
    for r in rs:
        i = np.flatnonzero(np.isnan(A))
        if not len(i):
            break
        q = ring(r) if r else np.zeros((1, 2))
        p = (xy[i][:, None] + q[None]).reshape(-1, 2)
        zz = np.repeat(z[i], len(q))
        best = np.full(len(p), -np.inf)
        for a, f, h in ground.faces.hits(*p.T):
            k = ~skip[f] & (h <= zz[a] + 0.15) & (h >= zz[a] - below)
            np.maximum.at(best, a[k], h[k])
        best = best.reshape(len(i), len(q)).max(1)
        k = np.isfinite(best)
        A[i[k]], D[i[k]] = best[k], r
    return A, D


def feet(lv, reach):
    """(n, 3) the lowest point of every column of what may stand on a wall: fences, railings, hand-made sites, houses,
    and the forest items (guard rails stand at the height of the road and pass)."""
    out, R = [np.zeros((0, 3))], reach.cells(REACH + 1.0)
    root = os.path.dirname(os.path.dirname(lv))
    for f in lite.items_files(lv):
        with open(f, encoding="utf-8") as h:
            for l in h:
                o = json.loads(l) if '"TSStatic"' in l else None
                s = o["shapeName"] if o else ""
                p = os.path.join(root, s.lstrip("/"))
                if not s or re.search(r"/walls/|/roads/(road_|sidew|roundab|islands|mark|yard|park|tyre)|terrain_skin"
                                      r"|vine|relief|details|wear|paint", s):
                    continue
                if os.path.exists(p) and p.endswith(".cdae"):
                    P = place(o, col_mesh(p)[0])
                else:
                    P = place(o, np.zeros((1, 3)))
                c = np.floor(P[:, :2] / COARSE).astype(np.int64) - R[0]
                g = ((c >= 0) & (c < [R[1].shape[1], R[1].shape[0]])).all(1)
                g[g] = R[1][c[g, 1], c[g, 0]]
                P = P[g]
                o = np.lexsort((P[:, 2], *np.round(P[:, :2] / 0.05).T))
                P = P[o]
                k = np.round(P[:, :2] / 0.05)
                out.append(P[np.r_[True, (k[1:] != k[:-1]).any(1)]] if len(P) else P)
    fd = os.path.join(lv, "forest")
    for n in sorted(os.listdir(fd)) if os.path.isdir(fd) else []:
        if n.endswith(".forest4.json") and not n.startswith(("edge_", "far_", "italy_rockface", "skin_", "lush_")):
            with open(os.path.join(fd, n), encoding="utf-8") as h:
                out.append(np.array([json.loads(l)["pos"] for l in h if l.strip()], np.float64).reshape(-1, 3))
    return np.concatenate(out)


def wall_columns(lv, reach):
    """The corners of the wall tops near the roads: (xy, z of the top, pairs of corners joined by a top edge)."""
    XY, Z, E, n = [], [], [], 0
    R = reach.cells(REACH + 5.0)
    for f, k, o, p in statics(lv):
        if not WALLS.search(o["shapeName"]):
            continue
        P, I, M, mats = col_mesh(p)
        P = place(o, P)
        I = I[touches(R, P[I])]
        I = I[normals_z(P[I]) > UP] if len(I) else I
        if len(I):
            u, inv = np.unique(I, return_inverse=True)
            inv = inv.reshape(-1, 3) + n
            XY.append(P[u, :2]), Z.append(P[u, 2])
            E.append(np.concatenate([inv[:, [0, 1]], inv[:, [1, 2]], inv[:, [2, 0]]]))
            n += len(u)
    if not n:
        return np.zeros((0, 2)), np.zeros(0), np.zeros((0, 2), np.int64)
    XY, Z, E = np.concatenate(XY), np.concatenate(Z), np.concatenate(E)
    _, first, inv = np.unique(np.round(XY / 0.002).astype(np.int64), axis=0, return_index=True, return_inverse=True)
    inv = inv.ravel()
    top = np.full(len(first), -np.inf)
    np.maximum.at(top, inv, Z)
    E = np.unique(np.sort(inv[E], 1), axis=0)
    return XY[first], top, E[E[:, 0] != E[:, 1]]


def pieces(n, E, ok, xy):
    """(piece number per corner, its length in plan) over the edges whose two corners are ok."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    e = E[ok[E].all(1)]
    m, c = connected_components(coo_matrix((np.ones(len(e), bool), (e[:, 0], e[:, 1])), (n, n)), directed=False)
    lo, hi = np.full((m, 2), np.inf), np.full((m, 2), -np.inf)
    np.minimum.at(lo, c, xy)
    np.maximum.at(hi, c, xy)
    return c, np.hypot(*(hi - lo).T)[c]


def wall_ends(ground, roads, xy, wall, paved):
    """(n, 2) where a wall over LOW begins head on in a lane or within SIDE of it, seen along the road both ways; xy:
    the corners of such walls."""
    t = cKDTree(xy)
    out = [np.zeros((0, 2))]
    for _, n in roads:
        s = np.r_[0, np.cumsum(np.hypot(*np.diff(n[:, :2], axis=0).T))]
        q = np.linspace(0, s[-1], max(int(s[-1] / 0.4), 2) + 1)
        C = np.stack([np.interp(q, s, n[:, k]) for k in range(4)], 1)
        d = np.gradient(C[:, :2], axis=0)
        d /= np.maximum(np.hypot(*d.T), 1e-9)[:, None]
        half = C[:, 3].max() / 2 + 0.4
        o = np.arange(-half, half + 0.01, 0.2)
        P = C[:, None, :2] + np.stack([-d[:, 1], d[:, 0]], 1)[:, None] * o[None, :, None]
        z = np.repeat(C[:, 2], len(o))
        use = np.isfinite(t.query(P.reshape(-1, 2), distance_upper_bound=1.2)[0])
        if not use.any():
            continue
        x, zz = P.reshape(-1, 2)[use], z[use]
        g, l = ground.below(*x.T, zz + 0.6, ~paved)
        top = np.full(len(x), -np.inf)
        for p, f, h in ground.faces.hits(*x.T):
            k = wall[f] & (h > g[p] + 0.05) & (h < g[p] + 6)
            np.maximum.at(top, p[k], (h - g[p])[k])
        T = np.full(len(z), -np.inf)
        T[use] = np.where(l >= 0, top, -np.inf)
        T = T.reshape(len(C), len(o))
        solid = T > 0.05
        wide = solid.copy()                                  # a wall that only leans into the lane does not begin there
        for k in (1, 2):
            wide[:, k:] |= solid[:, :-k]
            wide[:, :-k] |= solid[:, k:]
        side = np.abs(o)[None] <= C[:, 3:4] / 2 + 0.4
        begin = (T > LOW) & (T <= HIGH) & side
        up, down = np.zeros_like(begin), np.zeros_like(begin)
        up[1:] = begin[1:] & ~wide[:-1]
        down[:-1] = begin[:-1] & ~wide[1:]
        out.append(P[up | down])
    return np.concatenate(out)


def rails(lv):
    """(n, 3) the guard rail pieces of the forest."""
    out, fd = [np.zeros((0, 3))], os.path.join(lv, "forest")
    for n in sorted(os.listdir(fd)) if os.path.isdir(fd) else []:
        if "guardrail" in n and n.endswith(".forest4.json"):
            with open(os.path.join(fd, n), encoding="utf-8") as h:
                out.append(np.array([json.loads(l)["pos"] for l in h if l.strip()], np.float64).reshape(-1, 3))
    return np.concatenate(out)


def protects(lv, ground, reach, xy, A, wall):
    """(n,) the wall stands between the road and a drop of more than DROP, and no guard rail does."""
    out = np.zeros(len(xy), bool)
    if not len(xy):
        return out
    q = np.concatenate([ring(r) for r in (1.0, 2.0, 3.0)])
    p = (xy[:, None] + q[None]).reshape(-1, 2)
    z = np.repeat(A, len(q))
    g, _ = ground.below(p[:, 0], p[:, 1], z + 0.3, wall)
    g[~np.isfinite(g)] = np.inf                            # the ground is higher there
    away = reach(p, z, 4.5).reshape(len(xy), -1) > np.minimum(reach(xy, A, 4.5), 99)[:, None] + 0.5 * np.hypot(*q.T)
    out = (away & (g.reshape(len(xy), -1) < (A - DROP)[:, None])).any(1)
    G = rails(lv)
    if len(G):
        d, i = cKDTree(G[:, :2]).query(xy, k=min(4, len(G)))
        d, i = d.reshape(len(xy), -1), i.reshape(len(xy), -1)
        out &= ~((d < RAIL_NEAR) & (np.abs(G[i, 2] - A[:, None]) < 1.5)).any(1)
    return out


def graph(n, E, xy):
    from scipy.sparse import coo_matrix
    w = np.maximum(np.hypot(*(xy[E[:, 0]] - xy[E[:, 1]]).T), 1e-4)
    return coo_matrix((w, (E[:, 0], E[:, 1])), (n, n)).tocsr()


def along(n, E, xy, c):
    """(n,) how far every corner lies along its run c, measured through the run from one of its far ends."""
    from scipy.sparse.csgraph import dijkstra
    g = graph(n, E, xy)
    _, start = np.unique(c, return_index=True)
    for _ in range(2):
        s = dijkstra(g, directed=False, indices=start, min_only=True)
        s[~np.isfinite(s)] = 0
        o = np.lexsort((s, c))
        start = o[np.r_[np.flatnonzero(np.diff(c[o])), n - 1]]
    s = dijkstra(g, directed=False, indices=start, min_only=True)
    return np.where(np.isfinite(s), s, 0)


def parts(n, E, ok):
    """How many separate pieces the corners ok make."""
    from scipy.sparse.csgraph import connected_components
    if not ok.any():
        return 0
    e = E[ok[E].all(1)]
    c = connected_components(graph(n, e, np.zeros((n, 2))), directed=False)[1]
    return len(np.unique(c[ok]))


def runs(xy, E, member, hard, soft, stats):
    """(n,) the corners to lower. A run of low wall goes down as a whole when nothing in it must stay (hard) and at
    most SOFT of it should (soft); else it may be split once, into a part of SPLIT m or more that goes and one that
    stays; else it stays as it is."""
    down = np.zeros(len(xy), bool)
    idx = np.flatnonzero(member)
    if not len(idx):
        return down
    at = np.full(len(xy), -1)
    at[idx] = np.arange(len(idx))
    inner = member[E]
    e = at[E[inner.all(1)]]
    c, _ = pieces(len(idx), e, np.ones(len(idx), bool), xy[idx])
    s = along(len(idx), e, xy[idx], c)
    # corners where the wall goes on beyond the run
    x = E[inner.sum(1) == 1]
    out = np.zeros(len(xy), bool)
    out[x[member[x]]] = True
    order = np.argsort(c, kind="stable")
    ce = c[e[:, 0]]
    eo = np.argsort(ce, kind="stable")
    ptr = np.searchsorted(ce[eo], np.arange(c.max() + 2))
    for g in np.split(order, np.flatnonzero(np.diff(c[order])) + 1):
        i, t = idx[g], s[g]
        k, ln = np.floor(t).astype(np.int64), float(t.max())
        n = int(k.max()) + 1
        H, S, has = np.zeros(n, bool), np.zeros(n, bool), np.zeros(n, bool)
        np.logical_or.at(H, k, hard[i]), np.logical_or.at(S, k, soft[i]), np.logical_or.at(has, k, True)
        ends_ = t[out[i]]
        two = len(ends_) > 0 and np.ptp(ends_) > 0.5 * ln            # held on both sides: a notch when it is short
        stats["runs"] = stats.get("runs", 0) + 1
        if ln < (SPLIT if two else STUB) and len(ends_):
            stats["runs_short"] = stats.get("runs_short", 0) + 1
            continue
        if not H.any() and S.sum() <= SOFT * has.sum():
            down[i] = True
            stats["runs_down"] = stats.get("runs_down", 0) + 1
            continue
        best = None
        sub = e[eo[ptr[c[g[0]]]:ptr[c[g[0]] + 1]]]
        for rev in (False, True):
            h, sf, hs = (v[::-1] if rev else v for v in (H, S, has))
            m = int(h.argmax()) if h.any() else n
            good = np.flatnonzero((np.cumsum(sf) <= SOFT * np.cumsum(hs))[:m])
            m = int(good[-1]) + 1 if len(good) else 0
            if m < SPLIT or n - m < STUB or (best and best[0] >= m):
                continue
            take = (k >= n - m) if rev else (k < m)
            u = np.searchsorted(np.sort(g), sub)
            o = np.argsort(g)
            if parts(len(g), u, take[o]) == 1 and parts(len(g), u, ~take[o]) == 1:
                best = (m, take)
        if best:
            down[i[best[1]]] = True
            stats["runs_split"] = stats.get("runs_split", 0) + 1
        else:
            stats["runs_kept"] = stats.get("runs_kept", 0) + 1
    return down


def plan_walls(lv, ground, names, reach, roads, stats):
    """(xy, old top, new top) of all wall corners near the roads; new = old where the wall stays."""
    xy, z, E = wall_columns(lv, reach)
    if not len(xy):
        return xy, z, z
    # corners of one wall that lie in two shapes or pieces, a little apart
    near = cKDTree(xy).query_pairs(JOINT, output_type="ndarray").reshape(-1, 2)
    E = np.concatenate([E, near[np.abs(z[near[:, 0]] - z[near[:, 1]]) < 0.2]]) if len(near) else E
    wall = np.array([bool(WALLS.search(n)) for n in names])
    paved = np.array([bool(ROADS.search(n)) and bool(PAVED.search(n.split("|")[1])) for n in names])
    near = np.flatnonzero(reach(xy, z) <= REACH)
    A, D = np.full(len(xy), np.nan), np.full(len(xy), np.nan)
    A[near], D[near] = beside(ground, xy[near], z[near], ~paved, HIGH, (0, .1, .2, .3, .45, .6, SIDE))
    # the far side of a thick wall
    have = np.flatnonzero(np.isfinite(A))
    i = np.flatnonzero(np.isnan(A))
    if len(have) and len(i):
        d, j = cKDTree(xy[have]).query(xy[i], distance_upper_bound=1.2)
        k = np.isfinite(d)
        i, j, d = i[k], have[j[k]], d[k]
        k = np.abs(z[i] - z[j]) < 0.15
        A[i[k]], D[i[k]] = A[j[k]], D[j[k]] + d[k]
    h = z - A
    i = np.flatnonzero(np.isfinite(h) & (h > FLUSH) & (h <= HIGH))
    low = np.isfinite(h) & (h > FLUSH) & (h <= LOW)
    # the ground round the corner that is not the wall itself: the wall holds what is higher than the road
    q = np.concatenate([ring(r) for r in (0.35, 0.7, BEHIND)])
    allow = HOLDS + GRADE * (np.hypot(*q.T)[None] + D[i][:, None])          # the road itself climbs
    p = (xy[i][:, None] + q[None]).reshape(-1, 2)
    g, _ = ground.below(p[:, 0], p[:, 1], np.repeat(z[i] + 1.2, len(q)), wall)
    behind = np.full(len(xy), np.inf)
    behind[i] = (g.reshape(len(i), len(q)) - allow).max(1)
    F = feet(lv, reach)
    t = cKDTree(F[:, :2])
    on = np.zeros(len(xy), bool)
    for j, c in zip(i, t.query_ball_point(xy[i], 0.45)):
        c = F[c, 2] if c else np.zeros(0)
        on[j] = ((c > A[j] + 0.05) & (c < z[j] + 0.3)).any()
    member = np.isfinite(h) & (h > -0.1) & (h <= RUN)
    drop = np.zeros(len(xy), bool)
    m = np.flatnonzero(member & (h > FLUSH))
    drop[m] = protects(lv, ground, reach, xy[m], A[m], wall)
    standing = h > FLUSH
    hard = standing & ((behind > A + 0.1) | on | drop)
    soft = standing & ((behind > A) | (h > LOW))
    whole, _ = pieces(len(xy), E, np.ones(len(xy), bool), xy)
    for _ in range(4):
        for x in [x for x in stats if x.startswith("runs")]:
            stats.pop(x)
        ok = runs(xy, E, member, hard, soft, stats) & standing
        new = np.where(ok, A - np.where(D == 0, UNDER, FLUSH), z)
        # what would be left of a wall that went down: a stub shorter than STUB goes too
        c, ln = pieces(len(xy), E, ~ok, xy)
        x = E[ok[E].sum(1) == 1]
        x = np.where(ok[x[:, :1]], x, x[:, ::-1])
        stub = np.zeros(len(xy) + 1, bool)
        stub[c[x[:, 1]]] = True
        i = np.flatnonzero(stub[c] & ~ok & (ln < STUB))
        if not len(i):
            break
        a, _ = beside(ground, xy[i], z[i], wall, HIGH, (.2, .35, .5, .7))
        a = np.where(np.isfinite(A[i]), A[i], a)
        stay = np.zeros(len(xy) + 1, bool)
        stay[c[i[(~(z[i] - a <= RUN) | on[i] | drop[i]) & ~(z[i] - a < 0.05)]]] = True
        k = ~stay[c[i]] & (a - FLUSH < z[i])
        new[i[k]] = a[k] - FLUSH
        ok[i[k]] = True
        stats["stubs"] = int(len(np.unique(c[i[k]])))
        # a stub that must stay holds the wall beside it
        k = stay[c[x[:, 1]]] & (ln[x[:, 1]] < STUB)
        stats["stubs_that_stay"] = int(len(np.unique(c[x[k, 1]])))
        if not k.any() or hard[x[k, 0]].all():
            break
        hard = hard.copy()
        hard[x[k, 0]] = True
    # beside a part that stays the top climbs to it along the wall, in one slope
    x = E[ok[E].sum(1) == 1]
    keep = np.unique(x[~ok[x]])
    if len(keep):
        i = np.flatnonzero(ok)
        for j, k in zip(i, cKDTree(xy[keep]).query_ball_point(xy[i], HIGH / END_TAN)):
            k = keep[k]
            k = k[(whole[k] == whole[j]) & (np.abs(z[k] - z[j]) < HIGH)]
            if len(k):
                up = z[k] - END_TAN * np.hypot(*(xy[k] - xy[j]).T)
                new[j] = min(max(new[j], up.max()), z[j])
    # a higher wall that begins in the lane: a slope up from its end
    high = np.flatnonzero((h > LOW) & (h <= HIGH))
    ends = wall_ends(ground, roads, xy[high], wall, paved) if len(high) else np.zeros((0, 2))
    sloped = np.zeros(len(xy), bool)
    n_ends = skipped = bent = joints = 0
    if len(ends):
        ta, te = cKDTree(xy), cKDTree(ends)
        pairs = te.query_pairs(1.0, output_type="ndarray").reshape(-1, 2)
        c, _ = pieces(len(ends), pairs, np.ones(len(ends), bool), ends)
        order = np.argsort(c, kind="stable")
        for g in np.split(order, np.flatnonzero(np.diff(c[order])) + 1):
            n_ends += 1
            js = [np.asarray(x, np.int64) for x in ta.query_ball_point(ends[g], HIGH / END_TAN)]
            js = np.unique(np.concatenate(js))
            of = whole[ta.query(ends[g])[1]]
            js = js[np.isin(whole[js], of) & (h[js] <= HIGH) & (h[js] > FLUSH)]
            if not len(js):
                continue
            far = np.maximum(cKDTree(ends[g]).query(xy[js])[0] - 0.3, 0)
            v = A[js] - FLUSH + END_TAN * far
            m = v < z[js]
            # only a straight piece of wall that runs away from its end: a corner or a pillar would look broken
            w = xy[js] - xy[js].mean(0)
            ax = np.linalg.svd(w, full_matrices=False)[2] if len(js) > 2 else np.eye(2)
            a, b = (w @ ax.T).T
            e0 = (ends[g].mean(0) - xy[js].mean(0)) @ ax[0]
            if np.ptp(a) < SHORT or np.ptp(b) > 0.7 or min(e0 - a.min(), a.max() - e0) > 0.5:
                bent += 1
                continue
            if on[js[m]].any() or drop[js[m]].any() or (behind[js[m]] > v[m] + 0.1).any():      # a wall, not an end
                skipped += 1
                continue
            by = np.unique(np.concatenate([np.asarray(x, np.int64) for x in ta.query_ball_point(xy[js[m]], TOUCH)]
                                          + [js[:0]]))
            by = by[~np.isin(by, js)]
            if (z[by] > v.min() + 0.1).any():                              # another wall stands against it: a joint
                joints += 1
                continue
            sloped[js] |= v < new[js] - 0.01
            new[js] = np.minimum(new[js], v)
        # what is left standing on its own beyond the end goes too
        stub = (new > A + 0.05) & np.isfinite(h) & ~on & ~drop & np.isin(whole, whole[sloped])
        c, ln = pieces(len(xy), E, stub, xy)
        fixed = np.zeros(len(xy) + 1, bool)
        fixed[c[stub & ((behind > A) | (h > HIGH))]] = True
        x = E[stub[E].sum(1) == 1]
        x = np.where(stub[x[:, :1]], x, x[:, ::-1])
        reached = np.zeros(len(xy) + 1, bool)
        reached[np.r_[c[stub & sloped], c[x[sloped[x[:, 1]], 0]]]] = True
        stub &= (ln < SHORT) & ~fixed[c] & reached[c]
        new[stub] = A[stub] - FLUSH
        sloped |= stub
    k = new < z - 0.002
    assert not k.any() or (z - new)[k].max() <= HIGH + UNDER + 0.01, "a wall corner goes down too far"
    stats.update(corners=len(xy), near=len(near), low=int(low.sum()), holds_ground=int((low & (behind > A)).sum()),
                 carries=int((low & on).sum()), over_a_drop=int((low & drop).sum()), lowered=int(k.sum()),
                 ends=n_ends, ends_that_hold_ground=skipped, ends_not_straight=bent, ends_at_a_joint=joints,
                 end_corners=int(sloped.sum()))
    return xy, z, np.where(k, new, z)


def lower(d, pos, xy, old, new):
    """Lowers the corners of a decoded wall shape, in every level; how many moved. xy: every wall corner near the
    roads, so that a corner of a wall that stays is told from the one beside it that goes down."""
    t, n = cKDTree(xy), 0
    sizes = cdae.finest_meshes(d)
    for m in d["meshes"]:
        if m["type"] != 0 or not m["verts"][0]:
            continue
        fine = any(m is x for x in sizes)
        a = cdae.mesh_arrays(m)
        V = a["verts"].astype(np.float64)
        W = V + pos
        dist, i = t.query(W[:, :2], distance_upper_bound=0.03 if fine else 1.0)
        k = np.isfinite(dist)
        i = np.where(k, i, 0)
        # the top corner goes to the new height, what is between it and the top under it: no face folds over
        k &= (new[i] < old[i] - 0.002) & (W[:, 2] > new[i]) & (W[:, 2] <= old[i] + (0.01 if fine else 0.3))
        is_top = W[:, 2] > old[i] - 0.004
        z = np.where(is_top, new[i], new[i] - 0.03) if fine else new[i]
        if not k.any():
            continue
        n += int(k.sum()) if fine else 0
        V[k, 2] = np.minimum(W[k, 2], z[k]) - pos[2]
        reshape_mesh(m, a, V, k)
    if n:
        rebound(d)
    return n


def reshape_mesh(m, a, V, moved):
    """New corner positions of a mesh; the normals and tangents of the moved corners follow their faces."""
    I = a["indices"].reshape(-1, 3).astype(np.int64)
    t = V[I]
    fn = np.cross(t[:, 2] - t[:, 0], t[:, 1] - t[:, 0])          # stored clockwise
    acc = np.zeros((len(V), 3))
    for c in range(3):
        np.add.at(acc, I[:, c], fn)
    ln = np.linalg.norm(acc, axis=1)
    N = a["norms"].astype(np.float64).copy()
    k = moved & (ln > 1e-9)
    N[k] = acc[k] / ln[k, None]
    v, nn = V.astype("<f4"), N.astype("<f4")
    n = len(v)
    if len(a["tangents"]) == n:
        tg = a["tangents"].copy()
        tg[k] = cdae.tangents(v, a["tverts"], nn, a["indices"])[k]
        m["tangents"] = (n, 16, tg.astype("<f4").tobytes())
    m["verts"] = (n, 12, v.tobytes())
    if m["norms"][0] == n:
        m["norms"] = (n, 12, nn.tobytes())
    lo, hi = v.min(0), v.max(0)
    c = (lo + hi) * np.float32(0.5)
    m["bounds"], m["center"] = [float(x) for x in lo] + [float(x) for x in hi], [float(x) for x in c]
    m["radius"] = float(np.sqrt(((v - c) ** 2).sum(1).max()))


def rebound(d):
    b = np.array([m["bounds"] for m in d["meshes"] if m["type"] == 0], np.float32)
    lo, hi = b[:, :3].min(0), b[:, 3:].max(0)
    d["bounds"], d["center"] = [float(x) for x in lo] + [float(x) for x in hi], [float(x) for x in (lo + hi) / 2]
    d["radius"] = d["tubeRadius"] = float(np.linalg.norm((hi - lo) / 2))


# --- 2. ramps --------------------------------------------------------------------------------------------------------
def cut(a, b, nrm, lab, own, reach):
    """Edges in pieces of at most PIECE m, those within reach of a road."""
    n = np.ceil(np.linalg.norm(b - a, axis=1) / PIECE).astype(np.int64)
    row = np.repeat(np.arange(len(a)), n)
    j = np.arange(len(row)) - np.repeat(np.cumsum(n) - n, n)
    d = (b - a)[row] / n[row][:, None]
    a, b = a[row] + d * j[:, None], a[row] + d * (j + 1)[:, None]
    mid = (a + b) / 2
    s = reach(mid[:, :2], mid[:, 2]) <= REACH
    return a[s], b[s], nrm[row][s], lab[row][s], own[row][s]


def small_tops(W):
    """(k,) number of the connected top a face belongs to when that is smaller than THIN, else -1."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    P = W.reshape(-1, 3)
    _, v = np.unique(np.round(P / 0.001).astype(np.int64), axis=0, return_inverse=True)
    v = v.reshape(-1, 3)
    e = np.concatenate([v[:, [0, 1]], v[:, [1, 2]]])
    n = int(v.max()) + 1
    m, c = connected_components(coo_matrix((np.ones(len(e), bool), (e[:, 0], e[:, 1])), (n, n)), directed=False)
    c = c[v[:, 0]]
    lo, hi = np.full((m, 2), np.inf), np.full((m, 2), -np.inf)
    np.minimum.at(lo, np.repeat(c, 3), P[:, :2]), np.maximum.at(hi, np.repeat(c, 3), P[:, :2])
    return np.where((hi - lo).max(1)[c] < THIN, c, -1)


def join(parts):
    return tuple(np.concatenate(x) for x in zip(*parts))


def edges(lv, names, reach):
    """The open edges of everything a wheel can stand on: (a, b, outward normal in plan, label,
    number of the small top it belongs to or -1)."""
    R, tops = reach.cells(REACH + 0.5), 0
    first = {n: i for i, n in reversed(list(enumerate(names)))}
    out = []
    for f, k, o, p in statics(lv):
        P, I, M, mats = col_mesh(p)
        if not len(I):
            continue
        W = place(o, P)[I]
        s = touches(R, W)
        W, M = W[s], M[s]
        s = normals_z(W) > UP
        if not s.any():
            continue
        a, b, nrm, fc = open_edges(W[s])
        c = small_tops(W[s])[fc]
        own = np.where(c >= 0, c + tops, -1)
        tops = max(tops, int(own.max()) + 1) if len(own) else tops
        out.append(cut(a, b, nrm, M[s][fc] + first[o["shapeName"].split("/art/shapes/")[-1] + "|" + mats[0]], own,
                       reach))
    return join(out)


def posts(ground, a, b, nrm, own):
    """(n,) the edges of the small tops that stand free on all sides."""
    i = np.flatnonzero(own >= 0)
    if not len(i):
        return own >= 0
    m, ln = (a[i] + b[i]) / 2, np.linalg.norm(b[i] - a[i], axis=1)
    g, _ = ground.below(m[:, 0] + nrm[i, 0] * 0.02, m[:, 1] + nrm[i, 1] * 0.02, m[:, 2] + 0.01)
    all_, free = np.bincount(own[i], ln), np.bincount(own[i], ln * (m[:, 2] - g > STEP_MIN))
    out = np.zeros(len(a), bool)
    out[i] = (free > 0.9 * all_)[own[i]]
    return out


def steps(ground, names, least, a, b, nrm, lab):
    """(the edges a wheel can hit, height of the step, label under it)."""
    wall = np.array([bool(WALLS.search(n) or BUILT.search(n)) for n in names])
    rail = np.array([n.startswith(RAIL) for n in names] + [False])
    every = np.ones(len(names), bool)
    # the drop in front of the edge, at three places along it
    g, gl = np.full(len(a), -np.inf), np.full(len(a), -1)
    for u in (0.15, 0.5, 0.85):
        q = a + (b - a) * u
        for off in (0.005, 0.03, 0.06):
            h, l = ground.below(q[:, 0] + nrm[:, 0] * off, q[:, 1] + nrm[:, 1] * off, q[:, 2] + 0.02)
            h = q[:, 2] - h
            m = (h > g) & (h <= STEP_MAX) & (h > least + max(off - 0.015, 0))  # a slope is no step
            g, gl = np.where(m, h, g), np.where(m, l, gl)
    i = np.flatnonzero((g > least) & (g <= STEP_MAX) & ~(rail[lab] & rail[gl]))
    # under another surface, or inside a wall: no wheel gets there
    m = (a[i] + b[i]) / 2
    z = m[:, 2]
    p, q = m[:, :2] + nrm[i] * 0.03, m[:, :2] - nrm[i] * 0.02
    bad = ground.covered(*p.T, z + 0.03, z + 0.35, every) | ground.covered(*q.T, z + 0.03, z + 0.35, every) \
        | ground.covered(*q.T, z + 0.03, z + 3.0, wall)
    return i[~bad], g[i[~bad]], gl[i[~bad]]


def slope(h):
    return np.where(h <= KERB, TAN, np.minimum(TAN + (h - KERB) * 3, 1.0))


def toes(ground, top, d, tan):
    """Where slopes from the points top in the directions d (plan) meet the ground: (n, 3), nan where the ground lies
    more than STEP_MAX under the slope or is not met."""
    toe = np.full((len(top), 3), np.nan)
    todo = np.arange(len(top))
    for r in np.arange(0.02, STEP_MAX + 0.35, 0.02):
        if not len(todo):
            break
        x, y = (top[todo, :2] + d[todo] * r).T
        z = top[todo, 2] - r * tan[todo]
        g, _ = ground.below(x, y, top[todo, 2] + 0.02)
        hit = g >= z
        i = todo[hit]
        toe[i] = np.stack([x[hit], y[hit], z[hit] - BURY], 1)
        todo = todo[~hit & (z - g <= STEP_MAX + 0.01)]
    return toe


class Ramps:
    """The slopes at the foot of the edges a -> b (outward normal nrm, height of the step h)."""

    def __init__(self, ground, a, b, nrm, lab, h):
        n = self.n = len(a)
        self.ground, self.nrm, self.lab = ground, nrm, lab
        # corners shared by neighbouring pieces, in plan and height
        P = np.concatenate([a, b])
        q = np.round(P / [0.004, 0.004, 0.02]).astype(np.int64)
        _, first, v = np.unique(q, axis=0, return_index=True, return_inverse=True)
        self.v = v = v.ravel()
        self.m = m = len(first)
        acc = np.zeros((m, 2))
        np.add.at(acc, v, np.concatenate([nrm, nrm]))
        mean = acc / np.maximum(np.hypot(*acc.T), 1e-9)[:, None]
        # every end of every piece: the mean direction where the edge bends less than 120 degrees, else its own
        own = np.concatenate([nrm, nrm])
        c = (mean[v] * own).sum(1)
        self.shared = c > 0.5
        self.d = np.where(self.shared[:, None], mean[v] / np.maximum(c, 0.5)[:, None], own)
        hh = np.zeros(m)
        np.maximum.at(hh, v, np.r_[h, h])
        self.tan = slope(hh)[v]
        top = P[first]                                     # the same place for both pieces at a corner
        o = mean * 0.03
        g, _ = ground.below(top[:, 0] + o[:, 0], top[:, 1] + o[:, 1], top[:, 2] + 0.02)
        deep = top[:, 2] - g
        top[:, 2] = np.where(deep < STEP_MAX + 0.04, np.minimum(top[:, 2], g + STEP_MAX), top[:, 2])
        self.top = top[v]                                  # a higher one is a wall: no slope, no wheel gets on it
        self.toe = toes(ground, self.top, self.d, self.tan)
        f = np.flatnonzero(np.isnan(self.toe[:, 0]) & (self.tan < 1))       # on a narrow ledge: as steep as allowed
        self.toe[f] = toes(ground, self.top[f], self.d[f], np.ones(len(f)))
        self.tan[f] = 1.0
        t = b - a
        t = t[:, :2] / np.maximum(np.hypot(*t[:, :2].T), 1e-9)[:, None]
        self.along = np.concatenate([-t, t])               # along the edge, out of the piece
        self.fan = {}
        self.use = np.isfinite(self.toe[:n, 0]) & np.isfinite(self.toe[n:, 0])

    def fans(self, i):
        """The slope that closes the open end i of a row, from the piece's own toe round to past the line of the
        edge (a wall may turn away there): points (k, FAN, 3)."""
        new = np.array([j for j in i if j not in self.fan], np.int64)
        if len(new):
            d0 = self.d[new] / np.maximum(np.hypot(*self.d[new].T), 1e-9)[:, None]
            al, nr = self.along[new], self.nrm[new % self.n]
            w0 = np.arctan2((d0 * al).sum(1), (d0 * nr).sum(1))
            w = w0[:, None] + (np.pi / 2 - w0[:, None]) * np.linspace(0, 1, FAN - 1)[None, 1:]
            w = np.concatenate([w, np.tile(np.radians([115, 150]), (len(new), 1))], 1)
            d = al[:, None] * np.sin(w)[..., None] + nr[:, None] * np.cos(w)[..., None]
            T = np.repeat(self.top[new], FAN, 0)
            T[FAN - 3::FAN, :2] += nr * 0.01                # along the edge: clear of the wall it goes on as
            Q = toes(self.ground, T, d.reshape(-1, 2), np.repeat(self.tan[new], FAN)).reshape(-1, FAN, 3)
            self.fan.update(zip(new.tolist(), Q))
        return np.array([self.fan[j] for j in i]).reshape(-1, FAN, 3)

    def build(self):
        """(triangles, label, the piece end or piece each one belongs to, is each corner at the top)."""
        n, u = self.n, self.use
        A, B, ta, tb = self.top[:n][u], self.top[n:][u], self.toe[:n][u], self.toe[n:][u]
        k = np.flatnonzero(u)
        T = [np.stack([A, ta, tb], 1), np.stack([A, tb, B], 1)]
        O, up = [k, k], [np.tile([1, 0, 0], (len(k), 1)), np.tile([1, 0, 1], (len(k), 1))]
        two = np.r_[u, u]
        cnt = np.bincount(self.v[two & self.shared], minlength=self.m)
        i = np.flatnonzero(two & ((cnt[self.v] == 1) | ~self.shared))
        Q = np.concatenate([self.toe[i][:, None], self.fans(i)], 1)
        for j in range(FAN):
            s = np.isfinite(Q[:, j, 0]) & np.isfinite(Q[:, j + 1, 0])
            T.append(np.stack([self.top[i[s]], Q[s, j], Q[s, j + 1]], 1))
            O.append(i[s] % n), up.append(np.tile([1, 0, 0], (int(s.sum()), 1)))
        T, O, up = np.concatenate(T), np.concatenate(O), np.concatenate(up).astype(bool)
        nn = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
        f = nn[:, 2] < 0
        T[f], up[f] = T[f][:, [0, 2, 1]], up[f][:, [0, 2, 1]]
        g = np.linalg.norm(nn, axis=1) > 1e-6
        return T[g], O[g], up[g]

    def faults(self, T, O, up, look):
        """(piece, height) of the edges of the slopes that end in the air: a wheel would meet a step there that it did
        not meet before. look: the pieces to look at."""
        every = np.ones(int(self.ground.faces.lab.max()) + 1, bool)
        q = np.round(T.reshape(-1, 3) / 0.001).astype(np.int64)
        _, v = np.unique(q, axis=0, return_inverse=True)
        v = v.reshape(-1, 3)
        e = np.concatenate([v[:, [0, 1]], v[:, [1, 2]], v[:, [2, 0]]])
        _, inv, cnt = np.unique(np.minimum(*e.T) * (int(v.max()) + 1) + np.maximum(*e.T), return_inverse=True,
                                return_counts=True)
        i = np.flatnonzero(cnt[inv.ravel()] == 1)
        f, c = i % len(v), i // len(v)
        k = ~(up[f, c] & up[f, (c + 1) % 3]) & look[O[f]]  # the line of the edge itself is no end
        f, c = f[k], c[k]
        a, b, t = T[f, c], T[f, (c + 1) % 3], T[f, (c + 2) % 3]
        d = (b - a)[:, :2]
        o = np.stack([d[:, 1], -d[:, 0]], 1) / np.maximum(np.hypot(*d.T), 1e-6)[:, None]
        o *= np.where(((t - a)[:, :2] * o).sum(1) > 0, -1, 1)[:, None]
        F, G = Faces(T, np.zeros(len(T))), self.ground
        worst = np.zeros(len(f))
        for w in (0.12, 0.35, 0.6, 0.88):
            p = a + (b - a) * w
            x, y = (p[:, :2] + o * 0.02).T
            g, _ = G.below(x, y, p[:, 2] + STEP_MAX)            # what is higher there covers it
            for j, _, z in F.hits(x, y):
                s = z <= p[j, 2] + STEP_MAX
                np.maximum.at(g, j[s], z[s])
            k = np.flatnonzero(p[:, 2] - g > np.maximum(worst, STEP_END))
            z = p[k, 2]
            s = ~G.covered(x[k], y[k], z + 0.02, z + 3, every)     # against a wall
            for r in (0.05, 0.12, 0.2):                            # what is as high as that stands right behind it
                s &= ~G.covered(*(p[k, :2] - o[k] * r).T, z - 0.03, z + 3, every)
            worst[k[s]] = z[s] - g[k[s]]
        return O[f], worst


def ramps(ground, names, E, stats):
    """The slopes at the foot of the edges E = (a, b, normal, label, step): (triangles (n, 3, 3), label of each). Where
    a row of them cannot be closed with a slope its last piece goes, and so on along the row."""
    R = Ramps(ground, *E)
    # where only one end of a piece has ground, as beside a wall that rises: in thirds, the slope gets nearer
    n = R.n
    ok = np.isfinite(R.toe[:, 0])
    s = (ok[:n] ^ ok[n:]) & (np.linalg.norm(E[1] - E[0], axis=1) > 0.2)
    a, b, nrm, lab = (np.repeat(x[s], 3, 0) for x in E[:4])
    t = np.tile([0, 1, 2], int(s.sum()))[:, None] / 3
    thirds = a + (b - a) * t, a + (b - a) * (t + 1 / 3), nrm, lab
    i, h, _ = steps(ground, names, STEP_MIN, *thirds)
    R = Ramps(ground, *join([tuple(x[~s] for x in E), tuple(x[i] for x in thirds) + (h,)]))
    stats["no_ground"] = int((~R.use).sum())
    look = np.ones(R.n, bool)
    for turn in range(TURNS):
        T, O, up = R.build()
        o, h = R.faults(T, O, up, look)
        bad = np.unique(o[h > STEP_END])
        stats.setdefault("open_ends", []).append(len(bad))
        if turn == TURNS - 1 or not len(bad):
            break
        R.use[bad] = False
        end = np.zeros(R.m, bool)
        end[R.v[np.r_[bad, bad + R.n]]] = True
        look = end[R.v[:R.n]] | end[R.v[R.n:]]
    stats["ramp_pieces"] = int(R.use.sum())
    return T, R.lab[O]


def write_ramps(lv, T, L, names):
    """The ramps as collision shapes of TILE m with one TSStatic each."""
    group = "tyre_ramps"
    base = f"{lv}/main/MissionGroup/roads"
    rel = f"/levels/{LEVEL_NAME}/art/shapes/roads"
    mat = np.array([n.split("|")[1] for n in names])[L]
    c = np.floor(T[:, :, :2].mean(1) / TILE).astype(np.int64)
    rows = []
    for i, j in np.unique(c, axis=0):
        s = (c[:, 0] == i) & (c[:, 1] == j)
        o = np.array([(i + 0.5) * TILE, (j + 0.5) * TILE, round(float(T[s][:, :, 2].min()))])
        ms, tm = np.unique(mat[s], return_inverse=True)
        P, I = lite.compact((T[s] - o).reshape(-1, 3), np.arange(3 * s.sum()).reshape(-1, 3))
        u, inv = np.unique(np.round(P / 0.001).astype(np.int64), axis=0, return_inverse=True)
        I = inv.ravel()[I]
        g = (I[:, 0] != I[:, 1]) & (I[:, 1] != I[:, 2]) & (I[:, 0] != I[:, 2])
        name = f"tyre_ramps_{i:+03d}_{j:+03d}_col.cdae"
        lite.write(f"{lv}/art/shapes/roads/{name}",
                   cdae.encode(u * 0.001, I[g], material=list(ms), tri_materials=tm.ravel()[g], collision_only=True))
        rows.append({"class": "TSStatic", "persistentId": str(uuid.uuid5(uuid.NAMESPACE_URL, f"{rel}/{name}")),
                     "position": o.tolist(), "shapeName": f"{rel}/{name}", "useInstanceRenderData": True,
                     "collisionType": "Collision Mesh", "decalType": "None", "__parent": group})
    os.makedirs(f"{base}/{group}", exist_ok=True)
    dump(f"{base}/{group}/items.level.json", rows)
    f = f"{base}/items.level.json"
    with open(f, encoding="utf-8") as h:
        old = [json.loads(l) for l in h if l.strip()]
    if not any(o.get("name") == group for o in old):
        old.append({"name": group, "class": "SimGroup", "persistentId":
                    str(uuid.uuid5(uuid.NAMESPACE_URL, f"{LEVEL_NAME}/{group}")), "__parent": "roads"})
        dump(f, old)
    return len(rows)


def kind(name):
    """The group and the material of a label, without the numbers of the tile."""
    s, m = name.split("|")
    return re.sub(r"[-+_]?\d+(_[-+]?\d+)*", "", os.path.splitext(s)[0]).split("/")[-1].replace("_col", "") + " " + m


def count(causes, names, a, ln, lab, low, h):
    """The steps by what stands over what: metres, the highest one and where it is."""
    k, inv = np.unique(np.stack([lab, low], 1), axis=0, return_inverse=True)
    inv = inv.ravel()
    for j, (u, v) in enumerate(k):
        i = np.flatnonzero(inv == j)
        c = causes[kind(names[u]), kind(names[v]) if v >= 0 else "terrain"]
        c[0] += float(ln[i].sum())
        w = i[h[i].argmax()]
        if h[w] > c[1]:
            c[1], c[2] = float(h[w]), a[w].round(1).tolist()


# --- 3. props --------------------------------------------------------------------------------------------------------
def props(lv, ground, names, roads, reach, stats):
    """Trees and street objects of the forest whose foot stands on the carriageway go out over its nearest edge, a lamp
    with its light; where there is no free ground they go away."""
    P = reach.P
    paved = np.array([bool(ROADS.search(n)) and "|mp_road_" in n and "wall" not in n for n in names])
    solid = np.array([bool(WALLS.search(n) or BUILT.search(n)) for n in names])
    moved = {}
    fd = os.path.join(lv, "forest")
    for f in sorted(os.listdir(fd)) if os.path.isdir(fd) else []:
        if not f.endswith(".forest4.json") or not SOLID.match(f):
            continue
        with open(os.path.join(fd, f), encoding="utf-8") as h:
            I = [json.loads(l) for l in h if l.strip()]
        if not I:
            continue
        Q = np.array([o["pos"] for o in I], np.float64)
        d = reach(Q[:, :2], Q[:, 2])
        i = np.flatnonzero(d < 0)
        g, l = ground.below(*Q[i, :2].T, Q[i, 2] + 0.5)
        i = i[(((l >= 0) & paved[l]) | (d[i] < -0.3)) & (np.abs(g - Q[i, 2]) < 0.6)]
        drop = set()
        for k in i:
            d = np.hypot(*(P[:, :2] - Q[k, :2]).T) - P[:, 3] / 2 + 9 * (np.abs(P[:, 2] - Q[k, 2]) > LEVEL_DZ)
            j = int(d.argmin())
            u = Q[k, :2] - P[j, :2]
            u = u / max(np.hypot(*u), 1e-6)
            to = np.r_[P[j, :2] + u * (P[j, 3] / 2 + OUT), Q[k, 2]]
            z, _ = ground.below(to[:1], to[1:2], to[2:] + 0.5)
            free = reach(to[None, :2], to[2:])[0] > OUT - 0.1 and abs(z[0] - Q[k, 2]) < 0.5 \
                and not ground.covered(to[:1], to[1:2], z + 0.2, z + 3, solid)[0]
            name, at = f.split(".")[0], Q[k].round(1).tolist()
            if free:
                to[2] = Q[k, 2] + z[0] - ground.below(*Q[k, :2, None], Q[k, 2:] + 0.5)[0][0]
                I[k]["pos"] = to.round(3).tolist()
                moved[tuple(Q[k])] = to - Q[k]
                stats.setdefault("moved", []).append([name, at, round(float(np.hypot(*(to - Q[k])[:2])), 2)])
            elif "light" in name:
                stats.setdefault("left", []).append([name, at])            # its light would stay in the air
            else:
                drop.add(k)
                stats.setdefault("dropped", []).append([name, at])
        if len(i):
            dump(os.path.join(fd, f), [o for k, o in enumerate(I) if k not in drop])
    if not moved:
        return
    K, V = np.array(list(moved)), np.array(list(moved.values()))
    for f in lite.items_files(lv):
        with open(f, encoding="utf-8") as h:
            rows = h.read().splitlines()
        hit = False
        for n, l in enumerate(rows):
            if "SpotLight" not in l and "PointLight" not in l:
                continue
            o = json.loads(l)
            p = np.asarray(o.get("position", [0, 0, 0]), np.float64)
            d = np.hypot(*(K[:, :2] - p[:2]).T)
            k = int(d.argmin())
            if d[k] < 4 and 3 < p[2] - K[k, 2] < 12:
                o["position"] = (p + V[k]).round(3).tolist()
                rows[n] = json.dumps(o, separators=(",", ":"))
                hit = True
                stats["lights"] = stats.get("lights", 0) + 1
        if hit:
            lite.write(f, ("\n".join(rows) + "\n").encode())


def dump(path, rows):
    lite.write(path, "".join(json.dumps(o, separators=(",", ":")) + "\n" for o in rows).encode())


def tyre_edges_step(root, report=None):
    t0 = time.time()
    lv = os.path.join(root, "levels", LEVEL_NAME)
    if os.path.exists(f"{lv}/{MARK}"):
        print("tyre edges: already done on this level", flush=True)
        return {"skipped": "already run"}
    stats = {}
    roads = ai_roads(lv)
    reach = Reach(roads)
    F, names = load(lv, reach)
    ground = Ground(Terrain(lv), F)
    w = stats["walls"] = {}
    xy, old, new = plan_walls(lv, ground, names, reach, roads, w)
    w["shapes"] = 0
    for f, k, o, p in list(statics(lv)):
        if len(xy) and WALLS.search(o["shapeName"]) and o.get("scale", [1, 1, 1]) == [1, 1, 1] \
                and "rotationMatrix" not in o:
            d = cdae.read(p)
            if lower(d, np.asarray(o["position"], np.float64), xy, old, new):
                lite.write(p, cdae.encode_raw(d))
                w["shapes"] += 1
    print(f"tyre edges: walls {w} ({time.time() - t0:.0f} s)", flush=True)
    del F, ground
    F, names = load(lv, reach)
    ground = Ground(Terrain(lv), F)
    props(lv, ground, names, roads, reach, stats.setdefault("props", {}))
    r = stats["ramps"] = {}
    E = edges(lv, names, reach)
    k = posts(ground, *E[:3], E[4])
    r["post_edges_left"] = int(k.sum())
    E = tuple(x[~k] for x in E[:4])
    i, h, low = steps(ground, names, STEP_MIN, *E)
    a, b, nrm, lab = (x[i] for x in E)
    ln = np.linalg.norm(b - a, axis=1)
    r["km"] = round(float(ln.sum()) / 1000, 1)
    causes = collections.defaultdict(lambda: [0.0, 0.0, None])
    count(causes, names, a, ln, lab, low, h)
    T, L = ramps(ground, names, (a, b, nrm, lab, h), r)
    r["causes"] = [dict(edge=k[0], over=k[1], km=round(v[0] / 1000, 2), highest_cm=round(v[1] * 100), at=v[2])
                   for k, v in sorted(causes.items(), key=lambda x: -x[1][0])[:60]]
    r["triangles"] = len(T)
    r["shapes"] = write_ramps(lv, T, L, names)
    stats["peak_mb"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024
    stats["seconds"] = round(time.time() - t0)
    lite.write(f"{lv}/{MARK}", json.dumps(stats, indent=1).encode())
    if report:
        with open(report, "w", encoding="utf-8") as h:
            json.dump(stats, h, indent=1)
    print("tyre edges:", stats, flush=True)
    return stats


if __name__ == "__main__":
    tyre_edges_step(sys.argv[1], report=sys.argv[2] if len(sys.argv) > 2 else None)
