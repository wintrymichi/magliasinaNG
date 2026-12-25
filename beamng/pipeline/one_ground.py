"""v3.6 finish step one_ground (michi 2026-12-24, six screenshots of v3.5: "puoi fixxare le scarpate una volta per
tutte per favore"): one ground only. The cut slopes are the terrain again, no mesh of their own over it.

Up to v3.5 the banks along the roads were drawn twice: the terrain, and over it the "terrain skin" (steep_skin), a mesh
with a texture and colours of its own. Every fault michi saw on the slopes came from having two grounds:
- wherever the skin ended there was a hard line between two textures (pale and green patches on the bank);
- the skin stopped 0.7 m short of every border of its 192 m tiles, on both sides: a strip of bare terrain 1.4 m wide
  across every bank of the map, 25 cm lower;
- on the meadows skin_grass had taken the skin's earth away again and left its rock: sheets of rock hanging over the
  ground that had been lowered under the skin, black holes under them;
- the skin was three quarters of a gigabyte to download, most of the collision to load and 18 million triangles.
Ten steps (steep_yards, skin_grass, skin_blend, skin_rock, skin_feet, ...) had each repaired one of these.

This step makes the terrain itself take the place of the ground one saw. The visible ground (the higher of terrain and
skin) is sampled every TER_SQUARE / SUB m, and the heights of the terrain vertices under and beside the skin are the
least squares fit of the game's own triangles to those samples:
- samples under a road, a yard, a pavement or a wall are not seen: they do not count. So the vertices hidden under the
  asphalt are free, and the fit takes them where the bank's own plane goes on down under the road: the ground meets the
  road along its edge, not in the steps of the terrain grid;
- no sample may come out over a surface it lay under before (roads, yards, pavements, wall tops, floors: caps);
- the gaps between two tiles of the skin do not count either: the fit goes on across them;
- the skin's rock stood up to 55 cm out of the bank as ribs and knobs: ROCK_IN is taken off and the rest smoothed.
Then the skin, its collision and its far versions go, with every reference to them (the scene, the tiles of
perf_stream, the shapes of the races). What stood on the skin (bushes, rocks, trees) moves with the ground.
The paved layers of the terrain (Asphalt, Concrete, Gravel) lie under the roads, the yards and the houses, but the game
blends the layers from vertex to vertex: along every edge a pale smear came out, up to 1.5 m wide. A paved vertex that
shows beside what covers it, or that the skin had covered, becomes the nearest natural layer, without plants (QUIET);
paved ground of its own (MARGIN_M and wider) stays.
The steep faces of the yards (steep_yards: mp_hard_bank, 17 ha painted like the skin's earth) were a second ground of the
same kind, with the same hard edges: the terrain takes their place too. They go out of the near, the far and the collision
shapes of the roads (the last two do not name them: there the place tells), with the sides that hung from their outer edge,
and the yards get a side of their own where the banks were. (The first version only put their vertices 0.6 m under the ground:
the ones on the yard's edge stayed, and a fifth of the bank faces still showed as pale wedges in the gardens.)
A square of the terrain is 1.5 m wide: beside a path or a ledge that is narrower, and at a wall, the ground cannot do what the
skin did. There it comes out over what one saw by TOOTH m at most (mounds at the foot of walls, saw teeth along paths) and
rather goes down; so in the end the sides of the roads and the feet of the walls that hang over the new ground go down into it.

It runs on a build (after everything that is placed on the ground, before lod) and on a released level (after
perf_race). On a level without a skin it does nothing, so it is safe to run again. Local and without randomness: two
zones of the Ticino that share a border get the same ground there.
"""
import json, os, re, sys, tempfile, time
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from scipy import ndimage as ndi
import bng, cdae
from config import LEVEL_NAME, ZONE
from level_shapes import (COLLISION, LevelShapes, New, Terrain, mended, normals_of, open_edges, pairs, places, read_rows,
                          texture_goes_on, write_files)

SUB = 6                # samples per side of a terrain square (0.25 m)
BLOCK = 192            # terrain squares per side of a block of the fit ...
MARGIN = 14            # ... and round it (the influence of a sample is gone after a few squares)
SKIN_GROUP = "level_objects/terrain_skin"
SKIN_DIR = "art/shapes/terrain_skin"
ROCK = "mp_steep_rock"
FRINGE = "mp_steep_fringe"
FRINGE_LIFT = 0.035    # m, steep_skin.FRINGE_LIFT: the fringe over the rock
ROCK_IN = 0.25         # m: the mean of the rock's relief (ribs and knobs up to 0.55 m out of the bank)
ROCK_SMOOTH = 1.0      # m (sigma) of the smoothing of what is left of it
GAP_M = 1.7            # m: a gap in the skin this narrow is a joint between two tiles
OVER = 0.02            # m over the visible ground from which a face counts as over it
EPS = 0.04             # m the ground stays under a face that lay over it
HIDE = ("roads", "walls")                      # their faces hide the ground under them
CAP = ("roads", "walls", "buildings", "railway", "landmarks", "props")   # ... and nothing comes out over these
CAP_UP = 3.0           # m: a face this far over the ground is a bridge, a roof, a canopy: no cap needed
ROOFS = ("buildings", "landmarks")             # the ground under them is not seen either
SOLID = ("walls", "buildings", "landmarks")    # the ground can have a step there
MARGIN_M = 2.5         # m: a paved strip narrower than this beside a road or a house is its edge that comes out
UP_NZ = 0.3
W_HOLD = 0.03          # weight of a free vertex's old height (against 36 samples a square): only where nothing is seen
W_TWIST = 0.6          # weight against a twisted square (its two splits would show as a saw)
W_CAP = 60.0           # weight of a sample over its cap
W_OVER = 3.0           # weight of a sample that comes out more than OVER_M over the visible ground
OVER_M = 0.10
TOOTH = 0.2            # m: ... and none comes out farther than this (mounds at a wall, teeth along a narrow path)
SAW, W_SAW = 0.4, 40.0 # m: a square one sees is not twisted more than this (weight of what is over it): see _fit
ROUGH, NEAR_M = 1.0, 12.0  # m: teeth of the old ground go, too: twisted more than ROUGH, this near to a road or a wall
STEP_M = 0.5           # m round a wall or a house: the ground can have a step there
OUTER, SWEEPS = 14, 24
PAVED = ("Asphalt", "Concrete", "Gravel")
QUIET = {"Grass": "GrassVerge", "GardenGrass": "GardenGrassVerge", "ForestFloor": "ForestFloorVerge",     # the same
         "ForestFloorLight": "ForestFloorVerge", "ForestFloorLitter": "ForestFloorVerge",                 # ground
         "ForestFloor2": "ForestFloor2Verge", "ForestFloor2Light": "ForestFloor2Verge",                   # without
         "ForestFloor2Litter": "ForestFloor2Verge", "BankWood": "Bank", "ForestRock": "Rock"}             # plants
BANK = "mp_hard_bank"  # steep_yards: the steep faces of the yards
SIDE = (0.5, 3.0)      # m: the sides the yards get where their banks were: how deep they are at least, at most
FOOT = 0.10            # m the sides of the roads and the feet of the walls go into the new ground ...
HANG = 0.6             # ... where they hung this far over it or less (farther: a bridge, a step, a terrace)
SIDE_NZ = 0.85         # a face steeper than this (32 degrees) is a side, nothing one drives on
ITEM_ON = 1.0          # m: a forest item no higher than this over the ground one saw stood on it (or in it)


# ---------------------------------------------------------------- the game's triangles as weights
def split_weights(sub=SUB):
    """(even, odd): (sub * sub, 4) weights of the corners 00, 01 (+x), 10 (+y), 11 at the samples of a square, for the two
    ways the game splits it (even squares, row ^ column even, along 00-11; odd ones along 01-10)."""
    f = (np.arange(sub) + 0.5) / sub
    fy, fx = (a.ravel() for a in np.meshgrid(f, f, indexing="ij"))
    even = np.zeros((sub * sub, 4))
    m = fx >= fy
    even[m] = np.c_[1 - fx, fx - fy, 0 * fx, fy][m]
    even[~m] = np.c_[1 - fy, 0 * fx, fy - fx, fx][~m]
    odd = np.zeros((sub * sub, 4))
    m = fx + fy <= 1
    odd[m] = np.c_[1 - fx - fy, fx, fy, 0 * fx][m]
    odd[~m] = np.c_[0 * fx, 1 - fy, 1 - fx, fx + fy - 1][~m]
    return even, odd


def parity(r0, c0, nr, nc):
    """(nr, nc) True for the even squares of a block whose first square is (r0, c0)."""
    return (((np.arange(r0, r0 + nr)[:, None] ^ np.arange(c0, c0 + nc)[None, :]) & 1) == 0)


def corners_of(H):
    """(squares, 4): the heights of the corners 00, 01, 10, 11 of every square of H, row by row."""
    return np.stack([H[:-1, :-1], H[:-1, 1:], H[1:, :-1], H[1:, 1:]], -1).reshape(-1, 4)


def ground(H, even, sub=SUB, W=None):
    """(rows * sub, columns * sub): the game's ground at the samples of the squares of H."""
    We, Wo = W or split_weights(sub)
    nr, nc = H.shape[0] - 1, H.shape[1] - 1
    C = corners_of(H)
    ev = even.ravel()
    Z = np.empty((nr * nc, sub * sub))
    Z[ev] = C[ev] @ We.T
    Z[~ev] = C[~ev] @ Wo.T
    return to_grid(Z, nr, nc, sub)


def to_grid(Z, nr, nc, sub=SUB):
    return Z.reshape(nr, nc, sub, sub).transpose(0, 2, 1, 3).reshape(nr * sub, nc * sub)


def to_squares(G, sub=SUB):
    nr, nc = G.shape[0] // sub, G.shape[1] // sub
    return G.reshape(nr, sub, nc, sub).transpose(0, 2, 1, 3).reshape(nr * nc, sub * sub)


# ---------------------------------------------------------------- triangles onto the samples
def raster(T, x0, y0, step, ny, nx):
    """(sample index, height) of every sample point under the triangles T (k, 3, 3): sample (i, j) lies at
    x0 + (j + 0.5) * step, y0 + (i + 0.5) * step."""
    if not len(T):
        return np.zeros(0, np.int64), np.zeros(0)
    X = (T[:, :, 0] - x0) / step - 0.5
    Y = (T[:, :, 1] - y0) / step - 0.5
    j0 = np.maximum(np.ceil(X.min(1)), 0).astype(np.int64)
    j1 = np.minimum(np.floor(X.max(1)), nx - 1).astype(np.int64)
    i0 = np.maximum(np.ceil(Y.min(1)), 0).astype(np.int64)
    i1 = np.minimum(np.floor(Y.max(1)), ny - 1).astype(np.int64)
    w, h = j1 - j0 + 1, i1 - i0 + 1
    ok = (w > 0) & (h > 0)
    X, Y, Z = X[ok], Y[ok], T[ok, :, 2]
    j0, i0, w, h = j0[ok], i0[ok], w[ok], h[ok]
    det = (X[:, 1] - X[:, 0]) * (Y[:, 2] - Y[:, 0]) - (X[:, 2] - X[:, 0]) * (Y[:, 1] - Y[:, 0])
    ok = np.abs(det) > 1e-9
    X, Y, Z, j0, i0, w, h, det = (a[ok] for a in (X, Y, Z, j0, i0, w, h, det))
    size = np.maximum(w, h)
    cls = np.ceil(np.log2(np.maximum(size, 1))).astype(np.int64)
    out_k, out_z = [], []
    for c in np.unique(cls):
        m = 1 << int(c)
        sel = np.nonzero(cls == c)[0]
        for a in range(0, len(sel), max(1, 4_000_000 // (m * m))):
            s = sel[a:a + max(1, 4_000_000 // (m * m))]
            jj = j0[s, None, None] + np.arange(m)[None, None, :]
            ii = i0[s, None, None] + np.arange(m)[None, :, None]
            px, py = jj - X[s, 0][:, None, None], ii - Y[s, 0][:, None, None]
            ax, ay = (X[s, 1] - X[s, 0])[:, None, None], (Y[s, 1] - Y[s, 0])[:, None, None]
            bx, by = (X[s, 2] - X[s, 0])[:, None, None], (Y[s, 2] - Y[s, 0])[:, None, None]
            d = det[s][:, None, None]
            u = (px * by - bx * py) / d
            v = (ax * py - px * ay) / d
            hit = (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6) & (jj < nx) & (ii < ny)
            if not hit.any():
                continue
            z = (Z[s, 0][:, None, None] + u * (Z[s, 1] - Z[s, 0])[:, None, None]
                 + v * (Z[s, 2] - Z[s, 0])[:, None, None])
            key = np.broadcast_to(ii, hit.shape) * nx + np.broadcast_to(jj, hit.shape)
            out_k.append(key[hit])
            out_z.append(z[hit])
    if not out_k:
        return np.zeros(0, np.int64), np.zeros(0)
    return np.concatenate(out_k), np.concatenate(out_z)


def up_faces(t, nz=UP_NZ):
    a = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    return t[a[:, 2] > nz * np.maximum(np.linalg.norm(a, axis=1), 1e-12)]


# ---------------------------------------------------------------- the fit
def fit(H, free, even, V, wt, cap, saw=None):
    """New heights of the vertices of a block (free: the ones that may move): the least squares fit of the game's ground
    to V at the samples (weights wt), under cap. V, wt, cap: (rows * SUB, columns * SUB); saw: (rows, columns) the squares
    that are not to be twisted."""
    r, c = np.nonzero(free)
    if not len(r):
        return H.astype(np.float64).copy()
    r0, r1 = max(r.min() - 2, 0), min(r.max() + 2, H.shape[0] - 1)       # only the squares round the free ones
    c0, c1 = max(c.min() - 2, 0), min(c.max() + 2, H.shape[1] - 1)
    v, s = (slice(r0, r1 + 1), slice(c0, c1 + 1)), (slice(r0 * SUB, r1 * SUB), slice(c0 * SUB, c1 * SUB))
    Z = H.astype(np.float64).copy()
    saw = np.zeros(even.shape, bool) if saw is None else saw
    Z[v] = _fit(H[v], free[v], even[r0:r1, c0:c1], V[s], wt[s], cap[s], saw[r0:r1, c0:c1])
    return Z


def _fit(H, free, even, V, wt, cap, saw):
    """The game splits the squares of the terrain along one diagonal and the other by turns. Where the ground has an edge
    (the top of a bank, a ledge, a path across a slope) that runs athwart the grid, every second square cuts it: a saw,
    half as high as the twist of the squares. So the ground one sees may be twisted by SAW at most: the edge gets round."""
    We, Wo = split_weights()
    nr, nc = H.shape[0] - 1, H.shape[1] - 1
    ev = even.ravel()
    Pe = (We[:, :, None] * We[:, None, :]).reshape(-1, 16)
    Po = (Wo[:, :, None] * Wo[:, None, :]).reshape(-1, 16)
    v, w, cp = to_squares(V), to_squares(wt), to_squares(cap)
    v = np.where(np.isfinite(v), v, 0.0)
    tw = np.array([1.0, -1.0, -1.0, 1.0])
    twist = W_TWIST * np.outer(tw, tw).ravel()
    # only the squares a free vertex touches matter
    fs = corners_of(free).any(1)
    Zn = H.astype(np.float64).copy()
    H0 = Zn.copy()
    old = to_squares(ground(H0, even))
    has_cap = np.isfinite(cp)
    for it in range(OUTER):
        t = to_squares(ground(Zn, even))
        we = w.copy()
        ve = v
        # teeth: a sample coming out over the ground one saw weighs more
        up = (w > 0) & (t > v + OVER_M)
        we[up] *= W_OVER
        act = has_cap & (t > cp - 0.004)
        if act.any():
            # the cap as a second sample at the same place
            wc = np.where(act, W_CAP, 0.0)
            ws = we + wc
            ve = np.where(act, (we * v + wc * (np.where(act, cp, 0.0) - 0.004)) / np.maximum(ws, 1e-12), v)
            we = ws
        A = np.zeros((nr * nc, 16))
        b = np.zeros((nr * nc, 4))
        for m, P, W in ((ev & fs, Pe, We), (~ev & fs, Po, Wo)):
            A[m] = we[m] @ P
            b[m] = (we[m] * ve[m]) @ W
        A[fs] += twist
        e = corners_of(Zn) @ tw
        m = fs & saw.ravel() & (np.abs(e) > SAW)
        A[m] += twist * (W_SAW / W_TWIST)
        b[m] += W_SAW * SAW * np.sign(e[m])[:, None] * tw
        A = A.reshape(nr, nc, 4, 4)
        b = b.reshape(nr, nc, 4)
        D = np.full((nr + 1, nc + 1), W_HOLD)
        B = W_HOLD * H0
        D[:-1, :-1] += A[:, :, 0, 0]; D[:-1, 1:] += A[:, :, 1, 1]; D[1:, :-1] += A[:, :, 2, 2]; D[1:, 1:] += A[:, :, 3, 3]
        B = B.copy()
        B[:-1, :-1] += b[:, :, 0]; B[:-1, 1:] += b[:, :, 1]; B[1:, :-1] += b[:, :, 2]; B[1:, 1:] += b[:, :, 3]
        E = np.zeros((nr + 1, nc)); E[:-1] += A[:, :, 0, 1]; E[1:] += A[:, :, 2, 3]           # to the vertex at +x
        N = np.zeros((nr, nc + 1)); N[:, :-1] += A[:, :, 0, 2]; N[:, 1:] += A[:, :, 1, 3]     # ... at +y
        X, Y = A[:, :, 0, 3], A[:, :, 1, 2]                                                 # the two diagonals
        for _ in range(SWEEPS):
            for cr in (0, 1):
                for cc in (0, 1):
                    S = B.copy()
                    S[:, :-1] -= E * Zn[:, 1:]; S[:, 1:] -= E * Zn[:, :-1]
                    S[:-1] -= N * Zn[1:]; S[1:] -= N * Zn[:-1]
                    S[:-1, :-1] -= X * Zn[1:, 1:]; S[1:, 1:] -= X * Zn[:-1, :-1]
                    S[:-1, 1:] -= Y * Zn[1:, :-1]; S[1:, :-1] -= Y * Zn[:-1, 1:]
                    sl = (slice(cr, None, 2), slice(cc, None, 2))
                    f = free[sl]
                    Zn[sl] = np.where(f, S[sl] / D[sl], Zn[sl])
    # what is still over a cap goes under it (the higher corners more, as terrain_spikes.poke_caps)
    for it in range(6):
        t = to_squares(ground(Zn, even))
        bad = has_cap & (t > cp + 0.002) & (t > old + 0.002)
        if not bad.any():
            break
        sq, sm = np.nonzero(bad)
        Wt = np.where(ev[sq][:, None], We[sm], Wo[sm])
        r, c = sq // nc, sq % nc
        R = np.stack([r, r, r + 1, r + 1], 1)
        C = np.stack([c, c + 1, c, c + 1], 1)
        z = Zn[R, C]
        fr = free[R, C]
        L = cp[sq, sm][:, None]
        e = (z - L) * (Wt > 1e-9)
        can = fr & (e > 0)
        up = np.where(can, Wt * e, 0.0).sum(1)
        rest = np.where(can, 0.0, Wt * e).sum(1)
        s = np.clip(-rest / np.maximum(up, 1e-9), 0.0, 1.0)
        new = L + s[:, None] * e
        ub = np.full(Zn.shape, np.inf)
        np.minimum.at(ub, (R[can], C[can]), new[can])
        Zn = np.minimum(Zn, ub)
    return Zn


# ---------------------------------------------------------------- one block
class Ground(Terrain):
    """The level as the fit needs it (fell: a file with how far the fit let the ground go down, for its second half)."""

    def __init__(self, root, fell=None):
        self.zi = bng.LevelFiles(root)
        self.lv = lv = f"levels/{LEVEL_NAME}"
        super().__init__(self.zi, lv)
        self.shapes = LevelShapes(self.zi, lv)
        self.skin = self.shapes.select(lambda s: s.group == SKIN_GROUP)
        self.banks = [s for s in self.shapes.shapes if s.group == "roads/surfaces" and BANK in self.shapes.materials(s)]
        self.faces = self.shapes.select(lambda s: s.group.split("/")[0] in CAP and s.group != "roads/markings")
        self.roads = [s for s in self.faces if s.group.split("/")[0] == "roads"]
        self.fell = np.load(fell, "r") if fell else None

    def fell_at(self, x, y):
        """How far the visible ground went down round the points x, y (m; 0 where it did not)."""
        r, c = (np.clip(np.rint(v / self.sq), 0, self.n - 1).astype(np.int64) for v in (y - self.y0, x - self.x0))
        return self.fell[r, c].astype(np.float64)


def near_box(G, shapes, lo, hi):
    out = []
    for s in shapes:
        b = G.shapes.bounds(s)
        if b is not None and (b[1][:2] > lo).all() and (b[0][:2] < hi).all():
            out.append(s)
    return out


def clip_box(t, lo, hi):
    return t[(t[:, :, 0].max(1) > lo[0]) & (t[:, :, 0].min(1) < hi[0]) & (t[:, :, 1].max(1) > lo[1])
             & (t[:, :, 1].min(1) < hi[1])]


def block_samples(G, r0, r1, c0, c1):
    """The samples of the squares r0..r1-1, c0..c1-1 (vertices r0..r1): dict of (rows * SUB, columns * SUB) arrays:
    old: the terrain's ground; seen: the ground one saw; top: the same with the rock's relief; skin: was it covered;
    rock; hide: under a road or a wall; roof: under a house; solid: under a wall or a house; cap: how high the ground may
    come."""
    step = G.sq / SUB
    ny, nx = (r1 - r0) * SUB, (c1 - c0) * SUB
    ox, oy = G.x0 + c0 * G.sq, G.y0 + r0 * G.sq
    lo, hi = np.array([ox, oy]), np.array([ox + nx * step, oy + ny * step])
    H = G.heights(r0, r1 + 1, c0, c1 + 1)
    even = parity(r0, c0, r1 - r0, c1 - c0)
    old = ground(H, even)
    N = ny * nx
    earth, rock, fringe = (np.full(N, -np.inf) for _ in range(3))
    for s in near_box(G, G.skin, lo, hi):
        for mat, t in G.shapes.tris(s):
            k, z = raster(clip_box(t, lo, hi), ox, oy, step, ny, nx)
            np.maximum.at(rock if mat == ROCK else fringe if mat.startswith(FRINGE) else earth, k, z)
    for s in near_box(G, G.banks, lo, hi):
        for _, t in G.shapes.tris(s, lambda m: m == BANK):
            np.maximum.at(earth, *raster(up_faces(clip_box(t, lo, hi)), ox, oy, step, ny, nx))
    fringe -= FRINGE_LIFT
    # the rock without its relief: ROCK_IN lower, then smoothed with the ground round it
    is_rock = np.isfinite(rock) & (rock > earth)
    base = np.maximum(np.where(is_rock, np.maximum(rock - ROCK_IN, earth), earth), fringe).reshape(ny, nx)
    is_rock = is_rock.reshape(ny, nx)
    has = np.isfinite(base) & (base > old - 0.3)                   # (a skin under the ground covers nothing)
    seen = np.where(has, np.maximum(base, old), old)
    top = np.where(has, np.maximum(np.maximum(rock, earth), fringe).reshape(ny, nx), -np.inf)
    top = np.maximum(top, old)                                     # what one saw, with the rock's relief
    if is_rock.any():
        # the rock where it hangs over ground that was lowered: no higher than ROCK_IN over the middle of both
        sm = ndi.gaussian_filter(seen, ROCK_SMOOTH / step, mode="nearest", truncate=2.5)
        seen = np.where(is_rock, sm, seen)
    # the faces over the ground
    hide, roof, solid = (np.zeros(N, bool) for _ in range(3))
    cap = np.full(N, np.inf)
    flat = seen.ravel()
    topf = top.ravel()
    for s in near_box(G, G.faces, lo, hi):
        g = s.group.split("/")[0]
        for mat, t in G.shapes.tris(s, lambda m: m != BANK):
            t = up_faces(clip_box(t, lo, hi))
            k, z = raster(t, ox, oy, step, ny, nx)
            if not len(k):
                continue
            over = z > np.minimum(topf[k], flat[k] + 0.3) - OVER   # it was seen (or lay flush), so it stays seen
            if g in SOLID:
                solid[k[over]] = True
            if g in HIDE:
                hide[k[over]] = True
            elif g in ROOFS:
                roof[k[over]] = True
            ok = over & (z < flat[k] + CAP_UP)
            np.minimum.at(cap, k[ok], z[ok] - EPS)
    return dict(H=H, even=even, old=old, seen=seen, top=top, skin=has, rock=is_rock, hide=hide.reshape(ny, nx),
                roof=roof.reshape(ny, nx), solid=solid.reshape(ny, nx), cap=cap.reshape(ny, nx), box=(ox, oy, step))


def weights(S):
    """(weight of every sample, free vertices) from block_samples: 0 where nothing is seen, or a joint of the skin."""
    step = S["box"][2]
    skin, hide = S["skin"], S["hide"]
    k = int(round(GAP_M / 2 / step))
    # closing by a square (the joints run along the grid): grown and shrunk by GAP_M / 2
    size = 2 * k + 1
    grown = ndi.maximum_filter(skin | hide, size=size)
    closed = ndi.minimum_filter(grown, size=size)
    gap = closed & ~skin & ~hide & ndi.maximum_filter(skin, size=size)
    wt = np.where(hide | gap, 0.0, 1.0)
    wt[S["rock"]] = np.minimum(wt[S["rock"]], 0.5)
    sq = to_squares((skin & ~hide) | gap).any(1).reshape(S["even"].shape)
    free = np.zeros(S["H"].shape, bool)
    for a in (0, 1):
        for b in (0, 1):
            free[a:free.shape[0] - 1 + a, b:free.shape[1] - 1 + b] |= sq
    return wt, free, gap


def teeth(S):
    """((rows, columns) bool: the squares that are not to be twisted, (rows + 1, columns + 1) bool: the vertices of the old
    ground's teeth near the roads). They are ground that one sees, without the squares in which a wall or a house stands."""
    shape, step = S["even"].shape, S["box"][2]
    some = lambda m: to_squares(m).any(1).reshape(shape)
    saw = to_squares(~S["hide"] & ~S["roof"]).mean(1).reshape(shape) > 0.5
    if S["solid"].any():
        saw &= ~some(ndi.maximum_filter(S["solid"], size=2 * int(round(STEP_M / step)) + 1))
    H = S["H"]
    rough = saw & (np.abs(H[:-1, :-1] - H[:-1, 1:] - H[1:, :-1] + H[1:, 1:]) > ROUGH)
    if rough.any() and S["hide"].any():
        rough &= some(ndi.distance_transform_edt(~S["hide"]) * step < NEAR_M)
        rough = saw & ndi.binary_dilation(rough, np.ones((3, 3), bool))
    else:
        rough[:] = False
    v = np.zeros(H.shape, bool)
    for a in (0, 1):
        for b in (0, 1):
            v[a:v.shape[0] - 1 + a, b:v.shape[1] - 1 + b] |= rough
    return saw, v


def solve(G, r0, r1, c0, c1):
    """The block with the vertices r0..r1-1, c0..c1-1 and its margin: the samples, and new: the heights of its vertices
    (at: the first one). None: nothing over the ground there."""
    a0, a1 = max(r0 - MARGIN, 0), min(r1 + MARGIN, G.n - 1)
    b0, b1 = max(c0 - MARGIN, 0), min(c1 + MARGIN, G.n - 1)
    S = block_samples(G, a0, a1, b0, b1)
    if not S["skin"].any() and not S["hide"].any() and not S["roof"].any():
        return None
    saw, rough = teeth(S)
    if S["skin"].any() or rough.any():
        wt, free, gap = weights(S)
        free |= rough
    else:
        wt, free, gap = np.ones(S["old"].shape), np.zeros(S["H"].shape, bool), np.zeros(S["old"].shape, bool)
    cap = np.where(S["hide"] | gap, S["cap"], np.minimum(S["cap"], S["seen"] + TOOTH))
    S.update(wt=wt, free=free, gap=gap, at=(a0, b0), new=fit(S["H"], free, S["even"], S["seen"], wt, cap, saw))
    return S


# ---------------------------------------------------------------- what goes with the ground
def round_vertices(m):
    """(rows + 1, columns + 1) bool: the vertices with a sample of the mask m (rows * SUB, columns * SUB) in a square of
    theirs."""
    sq = m.reshape(m.shape[0] // SUB, SUB, m.shape[1] // SUB, SUB).any((1, 3))
    out = np.zeros((sq.shape[0] + 1, sq.shape[1] + 1), bool)
    for a in (0, 1):
        for b in (0, 1):
            out[a:out.shape[0] - 1 + a, b:out.shape[1] - 1 + b] |= sq
    return out


def new_layers(G, S):
    """The layer map of a solved block: a paved vertex of a square that the skin covered, or at the edge of a road, a yard or
    a house, takes the nearest natural layer, without its plants."""
    a0, b0 = S["at"]
    nr, nc = S["H"].shape
    lay = G.lay[a0:a0 + nr, b0:b0 + nc].copy()
    paved = np.isin(lay, [G.names.index(m) for m in PAVED if m in G.names])
    other = paved | (lay >= len(G.names))                          # (255: a hole, over a tunnel)
    if not paved.any() or other.all():
        return lay
    todo = paved & round_vertices(S["skin"] & ~S["hide"])
    seen = ~S["hide"] & ~S["roof"]
    i, j = (np.round((np.arange(n * SUB) + 0.5) / SUB).astype(int) for n in (nr - 1, nc - 1))
    own = seen & paved[np.ix_(i, j)]                               # the paved ground one sees ...
    r = MARGIN_M / 2 / S["box"][2]
    core = ndi.distance_transform_edt(np.pad(own, 1, mode="edge"))[1:-1, 1:-1] > r
    if core.any():                                                 # ... and what of it is no margin
        own &= ndi.distance_transform_edt(~core) <= r + 1.5
    else:
        own[:] = False
    todo |= paved & round_vertices(seen) & ~round_vertices(own)
    if todo.any():
        i, j = ndi.distance_transform_edt(other, return_distances=False, return_indices=True)
        quiet = np.array([G.names.index(QUIET[m]) if QUIET.get(m) in G.names else k for k, m in enumerate(G.names)],
                         np.uint8)
        lay[todo] = quiet[lay[i[todo], j[todo]]]
    return lay


def at_samples(A, S, x, y):
    """The array of samples A at the points x, y (bilinear)."""
    ox, oy, step = S["box"]
    u = np.clip((x - ox) / step - 0.5, 0, A.shape[1] - 1.001)
    v = np.clip((y - oy) / step - 0.5, 0, A.shape[0] - 1.001)
    j, i = np.floor(u).astype(np.int64), np.floor(v).astype(np.int64)
    fu, fv = u - j, v - i
    return ((A[i, j] * (1 - fu) + A[i, j + 1] * fu) * (1 - fv) + (A[i + 1, j] * (1 - fu) + A[i + 1, j + 1] * fu) * fv)


def shift(S, P):
    """How far the forest items at P (k, 3) move with the ground (0: stood elsewhere), and their old height over it."""
    a, b = at_samples(S["top"], S, P[:, 0], P[:, 1]), at_samples(S["ground"], S, P[:, 0], P[:, 1])
    over = P[:, 2] - a
    return np.where((over < ITEM_ON) & (np.abs(b - a) > 0.01), b - a, 0.0), over


class Items:
    """The positions of the forest's items, and their files again with new heights."""

    POS = re.compile(rb'"pos"\s*:\s*\[([^\]]*)\]')

    def __init__(self, zi, lv):
        self.zi = zi
        self.files = [n for n in zi.namelist() if re.fullmatch(re.escape(lv) + r"/forest/[^/]+\.forest4\.json", n)]
        P, self.first = [], [0]
        for n in self.files:
            p = [m.group(1) for m in map(self.POS.search, zi.read(n).splitlines()) if m]
            P.append(np.array(b",".join(p).split(b","), np.float64).reshape(-1, 3) if p else np.zeros((0, 3)))
            self.first.append(self.first[-1] + len(p))
        self.P = np.concatenate(P) if P else np.zeros((0, 3))

    def moved(self, dz):
        """{file: bytes} of the files with an item that moves by dz (len(P),)."""
        out = {}
        for n, a, b in zip(self.files, self.first, self.first[1:]):
            d = dz[a:b]
            if not np.any(d):
                continue
            rows, k = [], 0
            for ln in self.zi.read(n).splitlines():
                if self.POS.search(ln):
                    if d[k]:
                        o = json.loads(ln)
                        o["pos"][2] = round(o["pos"][2] + float(d[k]), 3)
                        ln = json.dumps(o, separators=(",", ":")).encode("utf-8")
                    k += 1
                rows.append(ln)
            out[n] = b"\n".join(rows) + b"\n"
        return out


# ---------------------------------------------------------------- the road shapes and the walls over the new ground
def gap_to(P, T, tol=0.03):
    """(n,): how far the nearest face of T is over or under each point of P (inf: none within tol m, seen from above)."""
    out = np.full(len(P), np.inf)
    if len(P) and len(T):
        p, t = pairs(P, T, tol)
        q = T[t]
        n = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
        z = q[:, 0, 2] - ((P[p, :2] - q[:, 0, :2]) * n[:, :2]).sum(1) / np.where(np.abs(n[:, 2]) > 1e-12, n[:, 2], 1e-12)
        np.minimum.at(out, p, np.abs(P[p, 2] - z))
    return out


def near_cells(T, B, cell=4.0):
    """(k,) bool: the triangles (or points, (k, 1, 3)) of T in a cell that a triangle of B touches."""
    def keys(X):
        return X[..., 0] * 4_000_003 + X[..., 1]
    lo, hi = np.floor(B[:, :, :2].min(1) / cell).astype(np.int64), np.floor(B[:, :, :2].max(1) / cell).astype(np.int64)
    w = int(max((hi - lo).max() + 1, 1))
    have = np.unique(np.concatenate([keys(np.minimum(lo + (i, j), hi)) for i in range(w) for j in range(w)]))
    a, b = np.floor(T[:, :, :2].min(1) / cell).astype(np.int64), np.floor(T[:, :, :2].max(1) / cell).astype(np.int64)
    hit = np.zeros(len(T), bool)
    w = int(max((b - a).max(initial=0) + 1, 1))
    for i in range(min(w, 64)):
        for j in range(min(w, 64)):
            hit |= np.isin(keys(np.minimum(a + (i, j), b)), have)
    return hit


def upper_edges(q):
    """The middle (k, 3) of the upper edge of the side that each of the upright triangles q (k, 3, 3) is part of: a side
    hangs from the edge of a surface in bands, one under the other."""
    p = q.reshape(-1, 3)
    k = places(p[:, :2], 200)
    top = np.full(k.max(initial=-1) + 1, -np.inf)
    np.maximum.at(top, k, p[:, 2])
    k = k.reshape(-1, 3)
    two = k[:, 1] != k[:, 0]
    b, kb = np.where(two[:, None], q[:, 1], q[:, 2]), np.where(two, k[:, 1], k[:, 2])
    return np.c_[(q[:, 0, :2] + b[:, :2]) / 2, (top[k[:, 0]] + top[kb]) / 2]


def bank_faces(q, nz, M, B, flat, named):
    """(k,) bool: the triangles q of a mesh that are a bank face of a yard (B: all of them round there), or a side that hangs
    from the outer edge of one and from no other surface (flat: all of these). M: the materials; named: the file names the
    bank's. In the far and collision shapes, joined and thinned, the place tells."""
    out = M == BANK
    at = np.flatnonzero(near_cells(q, B) & ~out)
    if not named:
        i = at[nz[at] > UP_NZ]
        c = q[i].mean(1)
        p = np.concatenate([c] + [c + 0.7 * (q[i, k] - c) for k in range(3)])
        b = gap_to(p, B)
        b[np.isfinite(b)] -= np.minimum(gap_to(p[np.isfinite(b)], flat), 9.0)      # nearer to a bank than to a surface
        out[i[(b.reshape(4, -1) < 0).sum(0) >= 3]] = True
    v = at[np.abs(nz[at]) <= UP_NZ]
    mid = upper_edges(q[v])
    b, tol = gap_to(mid, B), 0.06 if named else 0.3
    k = np.flatnonzero(b < tol)
    out[v[k[gap_to(mid[k], flat) > np.minimum(b[k], tol / 2)]]] = True
    return out


def new_sides(W, T, nz, keep, U, B, ground, tol=0.06):
    """The sides of the yards along the edges that the banks leave open (level_shapes.New; None: none)."""
    t, c = open_edges(places(W), T, keep)
    k = nz[t] > UP_NZ
    t, c = t[k], c[k]
    i, j = T[t, c], T[t, (c + 1) % 3]
    d = W[j, :2] - W[i, :2]
    k = (np.hypot(*d.T) > 0.002) & (gap_to((W[i] + W[j]) / 2, B) < tol)
    if not k.any():
        return None
    t, i, j, d = t[k], i[k], j[k], d[k]
    n = np.c_[d[:, 1], -d[:, 0]] / np.hypot(*d.T)[:, None]         # away from the yard
    deep = [np.clip(W[v, 2] - ground(W[v, 0], W[v, 1]) + FOOT, *SIDE) for v in (i, j)]
    # the picture folds down over the edge
    q, u = W[T[t]][:, :, :2], U[T[t]].astype(np.float64)
    e, f, g, h = q[:, 1] - q[:, 0], q[:, 2] - q[:, 0], u[:, 1] - u[:, 0], u[:, 2] - u[:, 0]
    det = e[:, 0] * f[:, 1] - e[:, 1] * f[:, 0]
    det = np.where(np.abs(det) > 1e-7, det, np.inf)[:, None]
    du = ((g * f[:, 1:] - h * e[:, 1:]) * n[:, :1] + (h * e[:, :1] - g * f[:, :1]) * n[:, 1:]) / det
    P, V = W[[i, j, j, i]].transpose(1, 0, 2).copy(), U[[i, j, j, i]].transpose(1, 0, 2).astype(np.float64)
    for k, z in ((2, deep[1]), (3, deep[0])):
        P[:, k, 2] -= z
        V[:, k] += du * z[:, None]
    m = len(t)
    tri = (np.array([[3, 2, 1], [3, 1, 0]])[None] + 4 * np.arange(m)[:, None, None]).reshape(-1, 3)
    return New(np.stack([i, j, j, i], 1).ravel(), P.reshape(-1, 3), np.repeat(np.c_[n, np.zeros(m)], 4, 0),
               V.reshape(-1, 2), tri, np.repeat(t, 2))


def to_the_ground(W, T, nz, keep, ground, fell):
    """(n,): how far the vertices of a mesh go up (down): the lower corners of the sides that hang over the ground go FOOT m
    into it: HANG m, or as far as the ground went down there (fell(x, y))."""
    ids = places(W)
    t, c = open_edges(ids, T, keep)
    k = np.abs(nz[t]) < SIDE_NZ
    t, c = t[k], c[k]
    i, j = T[t, c], T[t, (c + 1) % 3]
    k = W[T[t, (c + 2) % 3], 2] > np.maximum(W[i, 2], W[j, 2]) + 0.03
    low = np.zeros(ids.max(initial=-1) + 1, bool)
    low[ids[i[k]]] = low[ids[j[k]]] = True
    low[ids[T[keep & (np.abs(nz) >= SIDE_NZ)]]] = False            # a corner of something one drives on as well
    v = np.flatnonzero(low[ids])
    dz = np.zeros(len(W))
    if len(v):
        x, y, z = W[v].T
        g = np.min([ground(x + a, y + b) for a, b in ((0, 0), (0.1, 0), (-0.1, 0), (0, 0.1), (0, -0.1))], 0)
        dz[v] = np.where((z - g > -0.03) & (z - g <= HANG + fell(x, y)), g - FOOT - z, 0.0)
    return dz


class Around:
    """The bank faces of the yards and the other surfaces of the roads round a shape."""

    def __init__(self, G):
        self.G, self.kept = G, {}

    def faces(self, s):
        if s.file not in self.kept:
            if len(self.kept) > 60:
                self.kept.clear()
            t = self.G.shapes.tris(s)
            self.kept[s.file] = [np.concatenate([up_faces(q) for m, q in t if (m == BANK) == k] or [np.zeros((0, 3, 3))])
                                 for k in (True, False)]
        return self.kept[s.file]

    def of(self, s):
        """(B, flat) in the box of a placed shape."""
        b = self.G.shapes.bounds(s)
        lo, hi = b[0][:2] - 1.0, b[1][:2] + 1.0
        B = [clip_box(self.faces(o)[0], lo, hi) for o in near_box(self.G, self.G.banks, lo, hi)]
        B = np.concatenate(B) if B else np.zeros((0, 3, 3))
        if not len(B):
            return B, B
        flat = [clip_box(self.faces(o)[1], lo, hi) for o in near_box(self.G, self.G.roads, lo, hi)]
        flat = np.concatenate(flat) if flat else np.zeros((0, 3, 3))
        return B, flat[near_cells(flat, B)]


def shape_mended(G, around, s):
    """(the new bytes of the file of a road shape or a wall, or None; its figures)."""
    st = dict(bank_faces=0, sides_m=0.0, feet=0)
    if G.shapes.bounds(s) is None:
        return None, st
    far = s.file.endswith("_far.cdae")
    B, flat = around.of(s) if s.group == "roads/surfaces" else (np.zeros((0, 3, 3)),) * 2
    if far and not len(B):
        return None, st
    named, solid = BANK in G.shapes.materials(s), COLLISION.search(s.file)

    def change(W, T, M, finest, N, U):
        q = W[T]
        nz = normals_of(q)[:, 2]
        gone = bank_faces(q, nz, M, B, flat, named) if len(B) else np.zeros(len(T), bool)
        dz, new, U2 = np.zeros(len(W)), None, None
        if not far:
            if gone.any():
                new = new_sides(W, T, nz, ~gone, U, B, G.at, 0.06 if finest and named else 0.3)
            dz = to_the_ground(W, T, nz, ~gone, G.at, G.fell_at)
            U2 = texture_goes_on(W, N, U, dz)
        if not gone.any() and new is None and not dz.any():
            return None
        if finest or solid:
            st["bank_faces"] += int(gone.sum())
            st["feet"] += int((dz != 0).sum())
            st["sides_m"] += float(np.linalg.norm(new.P[1::4] - new.P[0::4], axis=1).sum()) if new else 0.0
        return dz, U2, ~gone, new
    return mended(G.zi, s, change, drop=(BANK,)), st


# ---------------------------------------------------------------- the skin goes
def drop_skin(G, out):
    """out: the scene, the tiles and the races without the skin, and its files (None: remove)."""
    zi, lv = G.zi, G.lv
    grp = f"{lv}/main/MissionGroup/{SKIN_GROUP}/items.level.json"
    gone = set()
    if grp in zi.NameToInfo:
        gone = {o["name"] for o in read_rows(zi, grp) if o.get("name")}
        out[grp] = None
    parent = f"{lv}/main/MissionGroup/{os.path.dirname(SKIN_GROUP)}/items.level.json"
    if parent in zi.NameToInfo:
        rows = zi.read(parent).decode("utf-8").splitlines()
        keep = [r for r in rows if not (r.strip() and json.loads(r).get("name") == os.path.basename(SKIN_GROUP)
                                        and json.loads(r).get("class") == "SimGroup")]
        if len(keep) < len(rows):
            out[parent] = ("\n".join(keep) + "\n").encode("utf-8")
    pre = f"/{lv}/{SKIN_DIR}/"
    idx, tiles = f"{lv}/stream/index.json", {}
    for t in G.shapes.tiles:
        ent = json.loads(zi.read(t))
        keep = [e for e in ent if not (e["s"] if isinstance(e["s"], str) else e["s"][0]).startswith(pre)]
        gone |= {e["n"] for e in ent if e.get("n") and e not in keep}
        key = re.search(r"/t_(-?\d+_-?\d+)\.json$", t).group(1)
        if keep:
            tiles[key] = len(keep)
        if len(keep) < len(ent):
            out[t] = json.dumps(keep, separators=(",", ":")).encode("utf-8") if keep else None
    if idx in zi.NameToInfo:
        o = json.loads(zi.read(idx))
        o["tiles"] = {k: tiles[k] for k in o["tiles"] if k in tiles}
        o["objects"] = sum(tiles.values())
        out[idx] = json.dumps(o, separators=(",", ":")).encode("utf-8")
    races = f"{lv}/stream/races.json"
    if races in zi.NameToInfo:
        o = json.loads(zi.read(races))
        for r in o["races"].values():
            r["near"] = [n for n in r["near"] if n not in gone]
        out[races] = json.dumps(o, separators=(",", ":")).encode("utf-8")
    used = b"".join(zi.read(n) for n in zi.NameToInfo if n.endswith("materials.json") and SKIN_DIR not in n)
    for n in [n for n in zi.NameToInfo if n.startswith(pre[1:]) and n.endswith("materials.json")]:
        mats = json.loads(zi.read(n))
        left = mats.keys() & materials_of(zi, {k for k in mats if k.encode() not in used}, pre[1:]) if mats else ()
        if ZONE:                                                  # the tunnels are built after this step: their caps have it
            left = set(left) | mats.keys() & {"mp_steep_bank"}
        if left:                                                  # (a Ticino zone's tunnels: the banks at the portals)
            out[n] = json.dumps({k: v for k, v in mats.items() if k in left}, indent=1).encode("utf-8")
            used += out[n]
    for n in zi.NameToInfo:
        if n.startswith(pre[1:]) and n not in out and f"/{n}".encode() not in used:      # (mp_hard_bank uses two of its pictures)
            out[n] = None


def drop_emptied(G, out):
    """out: the shapes of a build that were nothing but banks (b"") go, with their objects in the scene: an empty file stopped
    the step props_off_road of the zone ti_m3_5."""
    gone = {f"/{n}" for n, v in out.items() if v == b"" and n.endswith((".dae", ".cdae"))}
    if not gone:
        return
    out.update({n[1:]: None for n in gone})
    zi = G.zi
    for n in zi.NameToInfo:
        if not (n.startswith(f"{G.lv}/main/MissionGroup/") and n.endswith("items.level.json")):
            continue
        data = out[n] if n in out else zi.read(n)
        if data and any(g.encode() in data for g in gone):
            keep = [r for r in data.decode("utf-8").splitlines() if r.strip() and json.loads(r).get("shapeName") not in gone]
            out[n] = "".join(r + "\n" for r in keep).encode("utf-8")
    print("one_ground: %d shapes with nothing left taken out" % len(gone), flush=True)


def materials_of(zi, names, but):
    """The names (of materials) that a compiled or .dae shape outside the folder `but` uses."""
    found = set()
    for n in zi.NameToInfo:
        if n.startswith(but) or len(found) == len(names):
            continue
        if n.endswith(".cdae"):
            found |= names & {m["name"] for m in cdae.read(zi.path(n))["materials"]}
        elif n.endswith(".dae"):
            b = zi.read(n)
            found |= {k for k in names if re.search(rb'material="%s(-mat)?"' % re.escape(k.encode()), b)}
    return found


# ---------------------------------------------------------------- the step
_G = _A = None


def _init(root, bounds, fell=None):
    global _G, _A
    _G = Ground(root, fell)
    _A = Around(_G)
    _G.shapes._bounds.update(bounds)


def _shape(k):
    s = (_G.shapes.shapes + _G.shapes.others)[k]
    return s.file, *shape_mended(_G, _A, s)


def slope_of(S):
    """Degrees of the new ground at the samples."""
    gy, gx = np.gradient(S["ground"], S["box"][2])
    return np.degrees(np.arctan(np.hypot(gx, gy)))


def _block(job):
    """One block solved: its core's new heights (steps of the .ter) and layers, the shift of its items, its figures."""
    r0, r1, c0, c1, P = job
    G = _G
    S = solve(G, r0, r1, c0, c1)
    if S is None:
        return None
    a0, b0 = S["at"]
    S["ground"] = ground(S["new"], S["even"])
    core = (slice(r0 - a0, r1 - a0), slice(c0 - b0, c1 - b0))
    q = np.clip(np.rint((S["new"][core] - G.z0) / (G.maxh / 65535.0)), 0, 65535).astype(np.uint16)
    old = G.q[r0:r1, c0:c1]
    q = np.where(S["free"][core], q, old)
    lay = new_layers(G, S)[core]
    dz, over = shift(S, P) if len(P) else (np.zeros(0), np.zeros(0))
    # figures, over the samples of the core
    sm = tuple(slice(k.start * SUB, min(k.stop, n - 1) * SUB) for k, n in zip(core, S["H"].shape))
    vis = (~S["hide"] & np.isfinite(S["seen"]))[sm]
    moved = np.repeat(np.repeat(corners_of(S["free"]).any(1).reshape(S["even"].shape), SUB, 0), SUB, 1)[sm]
    cov = (S["skin"] & ~S["hide"])[sm]
    err = (S["ground"] - S["seen"])[sm]
    m = vis & moved & ~S["gap"][sm]
    e = np.abs(err[m])
    cap = S["cap"][sm]
    st = dict(vertices=int(S["free"][core].sum()), samples=int(m.sum()), sum2=float((e ** 2).sum()),
              over10=int((e > 0.1).sum()), over30=int((e > 0.3).sum()), over60=int((e > 0.6).sum()),
              capped_before=int(((S["old"][sm] > cap + 0.02) & moved).sum()),
              capped2=int(((S["ground"][sm] > cap + 0.02 + EPS) & moved).sum()),
              capped5=int(((S["ground"][sm] > cap + 0.05 + EPS) & moved).sum()), covered=int(cov.sum()),
              slope=np.histogram(slope_of(S)[sm][cov], [0, 20, 30, 40, 50, 60, 70, 80, 90])[0].tolist(),
              layers=int((lay != G.lay[r0:r1, c0:c1]).sum()))
    # how far the ground one saw went down round every vertex
    down = np.where(~S["hide"] & ~S["gap"], np.maximum(S["seen"] - S["ground"], 0.0), 0.0)
    down = to_squares(down).max(1).reshape(S["even"].shape)
    fell = np.zeros(S["H"].shape)
    for a in (0, 1):
        for b in (0, 1):
            part = fell[a:fell.shape[0] - 1 + a, b:fell.shape[1] - 1 + b]
            np.maximum(part, down, out=part)
    # the worst places: where the ground one sees is more than 0.3 m from the one one saw
    lab, n = ndi.label((np.abs(err) > 0.3) & m)
    if n:
        ids = np.arange(1, n + 1)
        area = ndi.sum_labels(np.ones_like(err), lab, ids) * S["box"][2] ** 2
        worst = ndi.maximum(np.abs(err), lab, ids)
        for k in np.argsort(-area)[:6]:
            i, j = (int(np.median(v)) for v in np.nonzero(lab == k + 1))
            st.setdefault("places", []).append([
                round(S["box"][0] + (j + sm[1].start + 0.5) * S["box"][2], 1),
                round(S["box"][1] + (i + sm[0].start + 0.5) * S["box"][2], 1),
                round(float(area[k]), 1), round(float(worst[k]), 2), round(float(np.median(err[lab == k + 1])), 2)])
    return r0, c0, q, lay, dz, over, st, fell[core].astype(np.float16)


def mend_shapes(G, root, workers, rep, fell):
    """{file: new bytes} of the shapes of the roads and the walls over the ground that lies in the level's folder now; fell
    (n, n): how far it went down at every vertex."""
    todo, seen = [], set()
    for k, s in enumerate(G.shapes.shapes + G.shapes.others):
        g = s.group.split("/")
        if g[0] in HIDE and g[-1] not in ("markings", "fences", "guardrails") and s.file not in seen:
            seen.add(s.file)
            G.shapes.bounds(s)
            todo.append(k)
    out = {}
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "fell.npy")
        np.save(path, fell)
        with ProcessPoolExecutor(workers, initializer=_init, initargs=(root, G.shapes._bounds, path)) as ex:
            done = list(ex.map(_shape, todo, chunksize=8))
    for name, data, st in done:
        if data is not None:
            out[name] = data
        kind = "far" if name.endswith("_far.cdae") else "collision" if COLLISION.search(name) else "near"
        sums = rep.setdefault("shapes", {}).setdefault(kind, dict(looked_at=0, changed=0))
        sums["looked_at"] += 1
        sums["changed"] += data is not None
        for a, v in st.items():
            sums[a] = round(sums.get(a, 0) + v, 1)
    return out


def one_ground_step(root, report=None, workers=None):
    t0 = time.time()
    G = Ground(root)
    if not G.skin and not G.banks:
        print("one_ground: no terrain skin and no bank faces here, nothing to do", flush=True)
        return {}
    over = [s for s in G.faces if s.group.split("/")[0] in HIDE + ROOFS]
    boxes = [b for b in (G.shapes.bounds(s) for s in G.skin + G.banks + over) if b is not None]
    for s in G.faces:
        G.shapes.bounds(s)
    # the blocks lie on a grid of the world, not of this terrain: the zones of the Ticino that share a border solve the same
    # blocks there
    ar, ac = (int(-round(v / G.sq)) % BLOCK for v in (G.y0, G.x0))
    want = set()
    for lo, hi in boxes:
        r = [int((v - G.y0) / G.sq) for v in (lo[1], hi[1])]
        c = [int((v - G.x0) / G.sq) for v in (lo[0], hi[0])]
        want |= {(i, j) for i in range((r[0] - 1 - ar) // BLOCK, (r[1] + 2 - ar) // BLOCK + 1)
                 for j in range((c[0] - 1 - ac) // BLOCK, (c[1] + 2 - ac) // BLOCK + 1)}
    items = Items(G.zi, G.lv)
    ir = np.floor((items.P[:, 1] - G.y0) / G.sq).astype(np.int64)
    ic = np.floor((items.P[:, 0] - G.x0) / G.sq).astype(np.int64)
    bid = ((ir - ar) // BLOCK) * 100_000 + (ic - ac) // BLOCK
    order = np.argsort(bid, kind="stable")
    jobs, own = [], []
    for i, j in sorted(want):
        r0, c0 = ar + i * BLOCK, ac + j * BLOCK
        r1, c1 = min(r0 + BLOCK, G.n), min(c0 + BLOCK, G.n)
        r0, c0 = max(r0, 0), max(c0, 0)
        if r1 - r0 < 2 or c1 - c0 < 2:
            continue
        a, b = np.searchsorted(bid[order], [i * 100_000 + j, i * 100_000 + j + 1])
        own.append(order[a:b])
        jobs.append((r0, r1, c0, c1, items.P[own[-1]]))
    workers = max(1, workers or int(os.environ.get("OPT_WORKERS", max(1, min(4, os.cpu_count() or 1)))))
    print("one_ground: %d skin shapes, %d yards with banks, %d blocks, %d forest items (%.0f s)" % (
        len(G.skin), len(G.banks), len(jobs), len(items.P), time.time() - t0), flush=True)
    q, lay, dz = G.q.copy(), G.lay.copy(), np.zeros(len(items.P))
    fell = np.zeros(q.shape, np.float16)
    tot, places, stood = {}, [], []
    with ProcessPoolExecutor(workers, initializer=_init, initargs=(root, G.shapes._bounds)) as ex:
        for k, (res, own_k) in enumerate(zip(ex.map(_block, jobs), own)):
            if res is None:
                continue
            r0, c0, qb, lb, d, over, st, fb = res
            q[r0:r0 + qb.shape[0], c0:c0 + qb.shape[1]] = qb
            lay[r0:r0 + lb.shape[0], c0:c0 + lb.shape[1]] = lb
            fell[r0:r0 + fb.shape[0], c0:c0 + fb.shape[1]] = fb
            dz[own_k] = d
            stood.append(over[d != 0])
            places += st.pop("places", [])
            for a, v in st.items():
                tot[a] = [x + y for x, y in zip(tot[a], v)] if isinstance(v, list) and a in tot else (
                    v if isinstance(v, list) else tot.get(a, 0) + v)
            if k % 60 == 0:
                print("one_ground: block %d of %d (%.0f s)" % (k, len(jobs), time.time() - t0), flush=True)
    m2 = (G.sq / SUB) ** 2
    rep = dict(blocks=len(jobs), vertices=tot.get("vertices", 0), covered_m2=round(tot.get("covered", 0) * m2),
               rms_m=round(float(np.sqrt(tot.get("sum2", 0) / max(tot.get("samples", 0), 1))), 3),
               over_10cm=round(tot.get("over10", 0) / max(tot.get("samples", 0), 1), 4),
               over_30cm=round(tot.get("over30", 0) / max(tot.get("samples", 0), 1), 4),
               over_60cm=round(tot.get("over60", 0) / max(tot.get("samples", 0), 1), 5),
               over_faces_m2=dict(before=round(tot.get("capped_before", 0) * m2), more_than_2cm=round(
                   tot.get("capped2", 0) * m2, 1), more_than_5cm=round(tot.get("capped5", 0) * m2, 1)),
               slope_m2=dict(zip(("0-20", "20-30", "30-40", "40-50", "50-60", "60-70", "70-80", "80-90"),
                                 [round(v * m2) for v in tot.get("slope", [])])),
               layers=tot.get("layers", 0), items=int((dz != 0).sum()))
    write_files(G.zi, {G.name: G.file(q, lay), **items.moved(dz)})
    print("one_ground: ground written (%.0f s)" % (time.time() - t0), flush=True)
    out = mend_shapes(G, root, workers, rep, fell)
    print("one_ground: shapes of the roads and the walls done (%.0f s)" % (time.time() - t0), flush=True)
    drop_skin(G, out)
    drop_emptied(G, out)
    freed = sum(G.zi.NameToInfo[a].file_size for a, v in out.items() if v is None)
    rep.update(removed_files=sum(v is None for v in out.values()), removed_mb=round(freed / 1e6))
    write_files(G.zi, out)
    rep["seconds"] = round(time.time() - t0)
    print("one_ground: %s" % json.dumps(rep), flush=True)
    if report:
        places.sort(key=lambda p: -p[2])
        with open(report, "w") as f:
            json.dump(dict(rep, places=places[:400]), f, indent=1)
    return rep


if __name__ == "__main__":
    one_ground_step(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
