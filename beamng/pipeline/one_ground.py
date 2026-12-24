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
The paved layers of the terrain (Asphalt, Concrete, Gravel) that had been hidden under the skin become the nearest
natural layer.

It runs on a build (after everything that is placed on the ground, before lod) and on a released level (after
perf_race). On a level without a skin it does nothing, so it is safe to run again. Local and without randomness: two
zones of the Ticino that share a border get the same ground there.
"""
import json, os, struct, sys, time
import numpy as np
from scipy import ndimage as ndi
import bng
from config import LEVEL_NAME, TER_SQUARE
from level_shapes import LevelShapes, read_rows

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
UP_NZ = 0.3
W_HOLD = 0.03          # weight of a free vertex's old height (against 36 samples a square): only where nothing is seen
W_TWIST = 0.6          # weight against a twisted square (its two splits would show as a saw)
W_CAP = 60.0           # weight of a sample over its cap
W_OVER = 3.0           # weight of a sample that comes out more than OVER_M over the visible ground (teeth)
OVER_M = 0.10
OUTER, SWEEPS = 14, 24
PAVED = ("Asphalt", "Concrete", "Gravel")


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


def top_of(k, z, n):
    out = np.full(n, -np.inf)
    np.maximum.at(out, k, z)
    return out


def up_faces(t, nz=UP_NZ):
    a = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    return t[a[:, 2] > nz * np.maximum(np.linalg.norm(a, axis=1), 1e-12)]


# ---------------------------------------------------------------- the fit
def fit(H, free, even, V, wt, cap, stats=None, seen=None):
    """New heights of the vertices of a block (free: the ones that may move): the least squares fit of the game's ground
    to V at the samples (weights wt), under cap. V, wt, cap: (rows * SUB, columns * SUB)."""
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
class Ground:
    """The level as the fit needs it."""

    def __init__(self, root):
        self.zi = bng.LevelFiles(root)
        self.lv = lv = f"levels/{LEVEL_NAME}"
        self.items = f"{lv}/main/MissionGroup/level_objects/terrain/items.level.json"
        blk = next(o for o in read_rows(self.zi, self.items) if o.get("class") == "TerrainBlock")
        self.x0, self.y0, self.z0 = (float(v) for v in blk["position"])
        self.maxh, self.sq = float(blk["maxHeight"]), float(blk.get("squareSize", TER_SQUARE))
        self.ter = f"{lv}/theTerrain.ter"
        d = self.zi.read(self.ter)
        self.n = n = struct.unpack("<I", d[1:5])[0]
        self.q = np.frombuffer(d, "<u2", n * n, 5).reshape(n, n)
        self.lay = np.frombuffer(d, np.uint8, n * n, 5 + 2 * n * n).reshape(n, n)
        self.names = json.loads(self.zi.read(f"{lv}/theTerrain.terrain.json"))["materials"]
        self.shapes = LevelShapes(self.zi, lv)

    def heights(self, r0, r1, c0, c1):
        return self.z0 + self.q[r0:r1, c0:c1].astype(np.float64) * (self.maxh / 65535.0)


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


def block_samples(G, r0, r1, c0, c1, skin=None, others=None):
    """The samples of the squares r0..r1-1, c0..c1-1 (vertices r0..r1): dict of (rows * SUB, columns * SUB) arrays:
    old: the terrain's ground; seen: the ground one saw; skin: is it the skin's; rock; hide: under a road or a wall;
    cap: how high the ground may come."""
    step = G.sq / SUB
    ny, nx = (r1 - r0) * SUB, (c1 - c0) * SUB
    ox, oy = G.x0 + c0 * G.sq, G.y0 + r0 * G.sq
    lo, hi = np.array([ox, oy]), np.array([ox + nx * step, oy + ny * step])
    H = G.heights(r0, r1 + 1, c0, c1 + 1)
    even = parity(r0, c0, r1 - r0, c1 - c0)
    old = ground(H, even)
    N = ny * nx
    earth, rock, fringe = (np.full(N, -np.inf) for _ in range(3))
    sk = skin if skin is not None else near_box(G, G.shapes.select(lambda s: s.group == SKIN_GROUP), lo, hi)
    for s in sk:
        for mat, t in G.shapes.tris(s):
            k, z = raster(clip_box(t, lo, hi), ox, oy, step, ny, nx)
            np.maximum.at(rock if mat == ROCK else fringe if mat.startswith(FRINGE) else earth, k, z)
    fringe -= FRINGE_LIFT
    # the rock without its relief: ROCK_IN lower, then smoothed with the ground round it
    is_rock = np.isfinite(rock) & (rock > earth)
    base = np.maximum(np.where(is_rock, np.maximum(rock - ROCK_IN, earth), earth), fringe).reshape(ny, nx)
    is_rock = is_rock.reshape(ny, nx)
    has = np.isfinite(base)
    seen = np.where(has, np.maximum(base, old), old)
    top = np.where(has, np.maximum(np.maximum(rock, earth), fringe).reshape(ny, nx), -np.inf)
    top = np.maximum(top, old)                                     # what one saw, with the rock's relief
    if is_rock.any():
        # the rock where it hangs over ground that was lowered: no higher than ROCK_IN over the middle of both
        sm = ndi.gaussian_filter(seen, ROCK_SMOOTH / step, mode="nearest", truncate=2.5)
        seen = np.where(is_rock, sm, seen)
    # the faces over the ground
    hide = np.zeros(N, bool)
    cap = np.full(N, np.inf)
    flat = seen.ravel()
    topf = top.ravel()
    oth = others if others is not None else near_box(
        G, G.shapes.select(lambda s: s.group.split("/")[0] in CAP), lo, hi)
    for s in oth:
        g = s.group.split("/")[0]
        if s.group == "roads/markings":
            continue
        for mat, t in G.shapes.tris(s):
            t = up_faces(clip_box(t, lo, hi))
            k, z = raster(t, ox, oy, step, ny, nx)
            if not len(k):
                continue
            over = z > np.minimum(topf[k], flat[k] + 0.3) - OVER   # it was seen (or lay flush), so it stays seen
            if g in HIDE:
                hide[k[over]] = True
            ok = over & (z < flat[k] + CAP_UP)
            np.minimum.at(cap, k[ok], z[ok] - EPS)
    return dict(H=H, even=even, old=old, seen=seen, top=top, skin=has, rock=is_rock, hide=hide.reshape(ny, nx),
                cap=cap.reshape(ny, nx), box=(ox, oy, step))


def disc(r):
    y, x = np.mgrid[-r:r + 1, -r:r + 1]
    return x * x + y * y <= r * r + 0.5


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


def do_block(G, r0, r1, c0, c1):
    """The new heights of the vertices r0..r1-1, c0..c1-1 (None: nothing there), with the samples used."""
    a0, a1 = max(r0 - MARGIN, 0), min(r1 + MARGIN, G.n - 1)
    b0, b1 = max(c0 - MARGIN, 0), min(c1 + MARGIN, G.n - 1)
    S = block_samples(G, a0, a1, b0, b1)
    if not S["skin"].any():
        return None
    wt, free, gap = weights(S)
    Z = fit(S["H"], free, S["even"], S["seen"], wt, S["cap"])
    S.update(wt=wt, free=free, gap=gap, new=Z, at=(a0, b0))
    return S
