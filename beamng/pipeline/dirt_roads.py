"""Dirt roads that look like dirt roads (2026-12-28; michi: "sono tutte uguali, anche a livello di texture, e non sono per niente
naturali"). A finishing step of build_level.py (FINISH); alone: python dirt_roads.py ROOT [REPORT]. It works on a build (.dae) and
on a finished level (.cdae), the Malcantone and the Ticino zones alike.

Up to now a gravel road was one picture of gravel from edge to edge, cut off sharp at the meadow. The surfaces the wheels stand
on, their shapes, heights and ground types (GRAVEL, DIRT) stay as they are, to the byte. New are:
1. the pictures of their materials (dirt_textures.py): crushed stone and earth, with the game's slow change of tone over them (TONE);
2. one band along the middle line of each road and path, as wide as it and FRINGE m more on either side, on its own thin mesh
   without collision, LIFT m over it: wheel tracks, loose stones, the strip of grass between the wheels, the grass or the leaves
   that come in from the sides and hide the edge. Which band (KINDS) follows from the surface and from the ground beside the
   road: gravel, earth in the meadow, either in the wood, a path in the meadow or in the wood. Along a gravel road and a path
   some varieties take turns (MIX: grown over, stones washed out, slabs, roots); a path as wide as a road (TRACK) looks like one. The strip in the middle and the
   sides grow wider, thinner and vanish along the way (the texture coordinates move, WANDER), so that a texture BAND_LEN m
   long does not repeat to the eye; before a junction both thin out (TAPER);
3. some real grass standing in the middle strip: the clumps of the road verges (verge_grass.py), smaller.

The middle line comes from the surfaces themselves (the skeleton of their outline), not from the maps: the bands always lie where
the road of the level is. Yards and places wider than WIDE m get only the new ground.
Not idempotent: it does nothing on a level that has its shapes already."""
import json, math, os, re, sys, tempfile, time
from collections import defaultdict
import numpy as np
from scipy.ndimage import distance_transform_edt, gaussian_filter, gaussian_filter1d, median_filter
from scipy.spatial import cKDTree
import bng
import dirt_textures as dt
import tilepool
from config import LEVEL_NAME
from level_shapes import LevelShapes, Terrain, plain, write_files
from road_humps import cap_terrain
from road_mesh import TriSurface

UNPAVED = {"mp_road_gravel": 1, "mp_road_dirt": 2, "mp_path_gravel": 3, "mp_path_dirt": 4}      # the code of each in the raster
GROUND = {"gravel": "ghiaia", "dirt": "terra"}
OTHER = 9                    # paved ground, bridges
RES = 0.25                   # m, the raster the middle lines come from
BLOCK = 256.0                # m of it at a time; also the size of the new shapes
MARGIN = 20.0                # m round a block
WIDE = 3.6                   # m from the middle to the edge: a wider place is a yard
THIN = 0.3                   # m: a narrower one a leftover
SPUR = 5.0                   # m: a shorter side branch of a skeleton is only a corner of the outline
JOIN = 1.3                   # m between two ends that go on as one line ...
JOIN_COS = 0.6               # ... within about 50 degrees
MIN_LEN = 6.0                # m: a shorter line gets no band
STEP = 2.0                   # m between the rows of vertices
UNEVEN = 0.035               # m the road may leave the straight line between two rows before one more goes between them
EVEN = 0.012                 # m it may leave it when a row goes, and
EVEN_XY = 0.04               # m the line and the edge may move by that
FLOAT = 0.15                 # m over the road somewhere: such a face is left out
THICK = 0.15                 # m the raster makes a half width too large
SMOOTH = 1.5                 # m, of the middle line
LIFT = 0.016                 # m over the road (the wear of the asphalt lies 3 to 17 mm over it, the paint 20)
LIFT_OUT = 0.03              # m over the terrain outside the road
STEP_OUT = 0.30              # m: beside a road that lies more than this over or under the ground the band ends at its edge
FRINGE = dt.FRINGE
IN = 0.55                    # m inside the edge up to where the picture of the side reaches
TAPER = 4.0                  # m before the end of a band where its grass thins out
WANDER = 0.16                # m the pictures of the sides and the strip move across the road ...
WANDER_L = 9.0               # ... over about this many metres of it
WOOD = re.compile(r"^(Forest|BankWood)")
SEEN = 450.0                 # m from the middle of a shape up to which it is drawn
# the slow changes of tone over the ground: the game's own picture, as on the asphalt (roads.py). A picture drawn here, with a contrast that
# looked mild in numbers, came out as white and black stains in the game (michi's picture, 2026-12-28)
TONE = {"detailMap": "/assets/materials/tileable/concrete/italy_asphalt/t_macro_asphalt_detail.data.png", "detailScale": [0.1, 0.1]}
OLD_TONE = "t_sterrata_macro.data.png"
KINDS = ("ghiaia", "prato", "bosco", "sentiero_prato", "sentiero_bosco", "ghiaia_erba", "ghiaia_sassi", "sentiero_sassi",
         "sentiero_bosco_sassi")
TRACK = 1.15                 # m of half width from which a path looks like a road: two tracks, not one
MIX = {0: (0, 5, 5, 6, 6), 3: (3, 7), 4: (4, 8)}    # what takes turns along a gravel road and along the paths (numbers of KINDS)
MIX_M = (24.0, 55.0)         # m of each
TUFT_EVERY = {"prato": 3.2, "ghiaia": 4.5, "ghiaia_erba": 3.0}
TUFT = "edge_clump_r0_"      # (verge_grass.py: four tufts in a row of 2.6 m)
TUFT_SCALE = (0.5, 0.8)
SHAPE = "sterrata"


# ------------------------------------------------------------------ the middle lines
def _fill(R, T, x0, y1, value):
    import cv2
    if len(T):
        P = np.round((T[:, :, :2] - [x0, y1]) * [1 / RES, -1 / RES] * 16 - 8).astype(np.int32)
        for t in P:
            cv2.fillConvexPoly(R, t, value, lineType=8, shift=4)


def _block(state, item):
    """The skeleton of the unpaved ground in one block: (pixels (n, 2) column and row from the map's origin, half width in m,
    surface code)."""
    from skimage.morphology import skeletonize
    T, code = state
    (bx, by), idx = item
    x0, y0, y1 = bx * BLOCK - MARGIN, by * BLOCK - MARGIN, (by + 1) * BLOCK + MARGIN
    n = int(round((BLOCK + 2 * MARGIN) / RES))
    R = np.zeros((n, n), np.uint8)
    for c in (OTHER, 4, 3, 2, 1):                              # a road is drawn over a path that runs into it
        _fill(R, T[idx[code[idx] == c]], x0, y1, c)
    on = gaussian_filter((R > 0).astype(np.float32), 1.6) > 0.5
    D = distance_transform_edt(on) * RES
    K = skeletonize(on) & (R > 0) & (R < OTHER) & (D < WIDE) & (D > THIN)
    m = int(round(MARGIN / RES))
    r, c = np.nonzero(K[m:-m, m:-m])
    side = int(round(BLOCK / RES))
    px = np.column_stack([bx * side + c, (by + 1) * side - 1 - r])
    return px, D[m:-m, m:-m][r, c].astype(np.float32), R[m:-m, m:-m][r, c]


def trace(px):
    """The pixels of a skeleton as lines: [index arrays], cut where three or more meet."""
    at = {(a, b): i for i, (a, b) in enumerate(px.tolist())}
    kd = cKDTree(px)
    P = kd.query_pairs(1.5, output_type="ndarray")
    deg = np.bincount(P.ravel(), minlength=len(px))
    keep = deg <= 2
    P = P[keep[P].all(1)]
    nb = defaultdict(list)
    for a, b in P.tolist():
        nb[a].append(b), nb[b].append(a)
    del at
    seen, out = np.zeros(len(px), bool), []
    ends = [i for i in np.flatnonzero(keep).tolist() if len(nb[i]) < 2]
    for i in ends + np.flatnonzero(keep).tolist():
        if seen[i]:
            continue
        line = []
        while i is not None:
            seen[i] = True
            line.append(i)
            i = next((j for j in nb[i] if not seen[j]), None)
        out.append(np.array(line))
    return out


def _length(P):
    return float(np.hypot(*np.diff(P, axis=0).T).sum()) if len(P) > 1 else 0.0


def join(lines, X):
    """Lines whose ends face each other put together, the straightest pairs first."""
    ends, way = [], []
    for ln in lines:
        P = X[ln]
        k = min(len(P) - 1, int(3 / RES))
        for a, b in ((0, k), (len(P) - 1, len(P) - 1 - k)):
            v = P[a] - P[b]                                    # out of the line
            ends.append(P[a]), way.append(v / max(np.hypot(*v), 1e-9))
    if not ends:
        return []
    ends, way = np.array(ends), np.array(way)
    Q = cKDTree(ends).query_pairs(JOIN, output_type="ndarray")
    Q = Q[Q[:, 0] // 2 != Q[:, 1] // 2]
    cos = -(way[Q[:, 0]] * way[Q[:, 1]]).sum(1)
    to = {}
    for k in np.argsort(-cos):
        a, b = Q[k].tolist()
        if cos[k] < JOIN_COS:
            break
        if a not in to and b not in to:
            to[a], to[b] = b, a
    done, out = set(), []
    for start in [e for e in range(len(ends)) if e not in to] + list(range(len(ends))):
        e, run = start, []
        while e // 2 not in done:
            done.add(e // 2)
            ln = lines[e // 2]
            run.append(ln if e % 2 == 0 else ln[::-1])
            e = to.get(e ^ 1)
            if e is None:
                break
        if run:
            out.append(np.concatenate(run))
    return out


def middle_lines(T, code):
    """[(points (n, 2) every STEP m, half width (n,), surface code (n,), at its two ends does it stop at something?)]."""
    lo, hi = np.floor((T[:, :, :2].min(1) - MARGIN) / BLOCK).astype(int), np.floor((T[:, :, :2].max(1) + MARGIN) / BLOCK).astype(int)
    mine = defaultdict(list)
    for dx in range(int((hi - lo)[:, 0].max()) + 1):
        for dy in range(int((hi - lo)[:, 1].max()) + 1):
            k = np.flatnonzero((lo[:, 0] + dx <= hi[:, 0]) & (lo[:, 1] + dy <= hi[:, 1]))
            if not len(k):
                continue
            key = lo[k] + [dx, dy]
            o = np.lexsort(key.T)
            k, key = k[o], key[o]
            cut = np.flatnonzero(np.r_[True, (key[1:] != key[:-1]).any(1)])
            for a, b in zip(cut, np.r_[cut[1:], len(k)]):
                mine[tuple(key[a].tolist())].append(k[a:b])
    todo = [(b, np.concatenate(v)) for b, v in sorted(mine.items())]
    todo = [(b, i) for b, i in todo if (code[i] < OTHER).any()]
    got = list(tilepool.imap(_block, todo, (T, code)))
    if not got:
        return []
    px, half, surf = (np.concatenate(v) for v in zip(*got))
    if not len(px):
        return []
    X = (px + 0.5) * RES
    lines = trace(px)
    lines = [ln for ln in lines if _length(X[ln]) >= max(SPUR, 1.6 * float(half[ln].max()))]
    lines = join(lines, X)
    out = []
    for ln in lines:
        P = X[ln]
        s = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
        if s[-1] < MIN_LEN:
            continue
        at = np.linspace(0, s[-1], int(round(s[-1] / 0.5)) + 1)
        near = np.clip(np.searchsorted(s, at), 0, len(s) - 1)
        Q = np.column_stack([gaussian_filter1d(np.interp(at, s, P[:, k]), SMOOTH / 0.5, mode="nearest") for k in (0, 1)])
        h = gaussian_filter1d(np.maximum(half[ln][near] - THICK, 0.25), 2.0 / 0.5, mode="nearest")
        c = surf[ln][near]
        k = np.linspace(0, len(at) - 1, max(int(round(s[-1] / STEP)), 2) + 1).round().astype(int)
        out.append((Q[k], h[k], c[k]))
    return out


# ------------------------------------------------------------------ the bands
def _runs(kind, least):
    """[(from, to)] of the stretches of one kind; one shorter than `least` rows goes to the one before it."""
    cut = np.flatnonzero(np.r_[True, kind[1:] != kind[:-1]])
    out = []
    for a, b in zip(cut, np.r_[cut[1:], len(kind)]):
        if out and b - a < least:
            out[-1][1] = b
        elif out and kind[out[-1][0]] == kind[a]:
            out[-1][1] = b
        else:
            out.append([a, b])
    return out


def wander(s, rng):
    """(n,) a slow random movement of about 1, along the rows of a band at s (n,) m."""
    n = int(s[-1] / STEP) + 2
    k = WANDER_L / STEP / 2
    v = gaussian_filter1d(rng.standard_normal(n + 60), k)[30:n + 30]
    return np.interp(s, np.arange(n) * STEP, np.clip(v * math.sqrt(2 * math.sqrt(math.pi) * k), -2, 2))


def across(half, path, taper, w):
    """The columns of a band from left to right: (offset from the middle (n, k) m, u (n, k)). half: (n,) m; taper: 0..1, 1 at
    an end where the grass is gone; w: three slow movements (left side, middle, right side)."""
    wide = dt.PATH_W if path else dt.ROAD_W
    out = FRINGE * (1 - taper)
    left, right = (WANDER * (v if not path else 0.5 * v) for v in (w[0], w[2]))

    def side(move):
        """(m into the picture at the outer end, at the edge of the road, IN m inside it): taper pulls it towards the bare track."""
        bare = (0.40 if not path else 0.22) * taper
        return np.clip(FRINGE - out, 0, None), FRINGE + np.clip(move, -0.02, 0.2) + bare, FRINGE + IN + 0.5 * move
    lo, le, li = side(left)
    ro, re_, ri = side(right)
    if path:
        off = [-half - out, -half, 0 * half, half, half + out]
        u = [lo, le, 0 * lo + wide / 2, wide - re_, wide - ro]
    else:
        inner = np.maximum(half - IN, 0.35 * half)
        gap = np.clip(0.5 * WANDER * w[1], -0.05, 0.16) + 0.42 * taper                  # beside the middle of the picture
        off = [-half - out, -half, -inner, 0 * half, 0 * half, inner, half, half + out]
        u = [lo, le, li, wide / 2 - gap, wide / 2 + gap, wide - ri, wide - re_, wide - ro]
    return np.stack(off, 1), np.stack(u, 1) / wide


def lay(P, half, kind, S, ter, phase, rng, whole=False):
    """One band along the points P (n, 2): (triangles (k, 3, 3), uv (k, 3, 2)); S: the roads, ter: the ground."""
    n = len(P)
    path = kind.startswith("sentiero")
    t = np.gradient(P, axis=0)
    t /= np.maximum(np.linalg.norm(t, axis=1), 1e-9)[:, None]
    left = np.column_stack([-t[:, 1], t[:, 0]])
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    taper = np.clip(1 - np.minimum(s, s[-1] - s) / min(TAPER, s[-1] / 3), 0, 1)
    off, u = across(half, path, taper, [wander(s, rng) for _ in range(3)])
    k = off.shape[1]
    zm = S.height(P[:, 0], P[:, 1], "high")
    Q = P[:, None] - left[:, None] * off[:, :, None]
    zh = np.repeat(zm[:, None], k, 1).ravel()
    z = S.height(Q[..., 0].ravel(), Q[..., 1].ravel(), "near", np.nan_to_num(zh, nan=-1e6)).reshape(n, k)
    # where the outline of the road is a little further in than the raster says: the last height inside it
    for j, i in ((1, 2), (k - 2, k - 3)):
        for f in (0.92, 0.82, 0.7):
            bad = ~np.isfinite(z[:, j]) | (np.abs(z[:, j] - zm) > 0.5)
            q = P - left * (off[:, j] * f)[:, None]
            z[bad, j] = S.height(q[bad, 0], q[bad, 1], "near", zm[bad]) if bad.any() else z[bad, j]
    for j, i in ((0, 1), (k - 1, k - 2)):
        g = np.nan_to_num(ter.at(Q[:, j, 0], Q[:, j, 1]), nan=-1e6)
        on = np.isfinite(z[:, j]) & (np.abs(z[:, j] - z[:, i]) < 0.12)
        z[:, j] = np.where(on, z[:, j], g + LIFT_OUT - LIFT)
        far = ~(np.abs(z[:, j] - z[:, i]) < STEP_OUT)
        Q[far, j], z[far, j] = Q[far, i], z[far, i]            # a wall, a bank: the band ends at the edge of the road
    z += LIFT
    X = np.concatenate([Q, z[..., None]], 2)
    U = np.stack([u, np.repeat(((s + phase) / dt.BAND_LEN)[:, None], k, 1)], 2)
    ok = np.isfinite(z).all(1) & (np.ptp(z[:, 1:-1], axis=1) < 0.35 * half * 2 + 0.05)
    if not whole and not ok.all():                             # a gap: each side of it ends as softly as the ends of a road
        cut = np.flatnonzero(np.diff(np.r_[0, ok.astype(int), 0]))
        got = [lay(P[a:b], half[a:b], kind, S, ter, phase + s[a], rng, True) for a, b in zip(cut[::2], cut[1::2]) if b - a >= 4]
        return tuple(np.concatenate(v) for v in zip(*got)) if got else (np.zeros((0, 3, 3)), np.zeros((0, 3, 2)))
    r = np.flatnonzero(ok[1:] & ok[:-1] & (np.abs(np.diff(z[:, k // 2])) < 1.0))
    T, W = [], []
    for j in range(k - 1):
        if not path and j == k // 2 - 1:                       # two columns in one place
            continue
        a, b, c, d = (r, j), (r + 1, j), (r + 1, j + 1), (r, j + 1)
        for q in ((a, c, b), (a, d, c)):
            T.append(np.stack([X[i] for i in q], 1)), W.append(np.stack([U[i] for i in q], 1))
    T, W = np.concatenate(T), np.concatenate(W)
    N = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    good = np.abs(N[:, 2]) > 1e-4
    T, W, N = T[good], W[good], N[good]
    turned = N[:, 2] < 0                                       # inside a sharp bend the rows cross: such faces would lie upside down
    return T[~turned], W[~turned]


def refine(P, half, code, S):
    """The line with a row more in the middle of each step over which the road is not even, and without every second row where
    it is even and straight (thin)."""
    m, h = (P[1:] + P[:-1]) / 2, (half[1:] + half[:-1]) / 2
    d = np.diff(P, axis=0)
    L = np.column_stack([-d[:, 1], d[:, 0]]) / np.maximum(np.hypot(*d.T), 1e-9)[:, None]
    zm = S.height(P[:, 0], P[:, 1], "high")
    more = np.zeros(len(m), bool)
    for f in (-0.7, 0.0, 0.7):
        w = L * (f * h)[:, None]
        a, b, c = (S.height(q[:, 0], q[:, 1], "near", np.nan_to_num(z, nan=-1e6)) for q, z in
                   ((P[:-1] + w, zm[:-1]), (P[1:] + w, zm[1:]), (m + w, (zm[1:] + zm[:-1]) / 2)))
        more |= np.abs((a + b) / 2 - c) > UNEVEN
    k = np.flatnonzero(more) + 1
    P, half, code = np.insert(P, k, m[k - 1], 0), np.insert(half, k, h[k - 1]), np.insert(code, k, code[k - 1])
    k = thin(P, half, code, S)
    return P[k], half[k], code[k]


def thin(P, half, code, S):
    """(n,) the rows to keep: a row between two others goes where the road, the line and the edge pass within EVEN and EVEN_XY of
    it without it; never two side by side, none near the ends, where the band grows thin."""
    keep = np.ones(len(P), bool)
    if len(P) < 9:
        return keep
    a, b, c = slice(0, -2), slice(1, -1), slice(2, None)
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    f = (s[b] - s[a]) / np.maximum(s[c] - s[a], 1e-9)

    def off(v):
        return np.abs(v[a] + f * (v[c] - v[a]) - v[b])
    ok = (off(P[:, 0]) < EVEN_XY) & (off(P[:, 1]) < EVEN_XY) & (off(half) < EVEN_XY)
    ok &= (code[a] == code[b]) & (code[c] == code[b]) & (s[c] - s[a] < 2.1 * STEP) & (s[b] > TAPER) & (s[b] < s[-1] - TAPER)
    t = np.gradient(P, axis=0)
    L = np.column_stack([-t[:, 1], t[:, 0]]) / np.maximum(np.hypot(*t.T), 1e-9)[:, None]
    zm = S.height(P[:, 0], P[:, 1], "high")
    for g in (-0.7, -0.35, 0.0, 0.35, 0.7):
        q = P + L * (g * half)[:, None]
        ok &= off(S.height(q[:, 0], q[:, 1], "near", np.nan_to_num(zm, nan=-1e6))) < EVEN
    for i in (np.flatnonzero(ok) + 1).tolist():
        keep[i] = not keep[i - 1]
    return keep


def mixed(kind, s, rng):
    """The kinds along a line at s (n,) m with their varieties (MIX) taking turns, each for MIX_M m, never the same twice."""
    out, at, last = kind.copy(), 0.0, {}
    while at <= s[-1]:
        to = at + rng.uniform(*MIX_M)
        here = (s >= at) & (s < to)
        for k, ways in MIX.items():
            pick = int(rng.choice([w for w in ways if w != last.get(k)] or ways))
            last[k] = pick
            out[here & (kind == k)] = pick
        at = to
    return out


def in_wood(ter):
    """(rows, columns) True where the ground is a wood's. An opened terrain (layer 255: tunnels, car parks) is not in ter.names."""
    named = np.zeros(256, bool)
    named[:len(ter.names)] = [bool(WOOD.match(n)) for n in ter.names]
    return named[ter.lay]


def bands(lines, S, ter):
    """({kind: (triangles, uv)}, [(kind, points, half, first m of the picture)], metres of each kind)."""
    rng = np.random.default_rng(1228)
    wood = in_wood(ter)
    faces, laid, metres = defaultdict(list), [], defaultdict(float)
    for P, half, code in lines:
        P, half, code = refine(P, half, code, S)
        n = len(P)
        code = median_filter(code, min(9, n), mode="nearest")
        t = np.gradient(P, axis=0)
        t /= np.maximum(np.linalg.norm(t, axis=1), 1e-9)[:, None]
        w = np.zeros(n)
        for side in (-1, 1):
            for d in (2.0, 3.5):
                q = P + side * (half + d)[:, None] * np.column_stack([-t[:, 1], t[:, 0]])
                c, r = (np.clip(np.round((q[:, i] - o) / ter.sq).astype(int), 0, ter.n - 1) for i, o in ((0, ter.x0), (1, ter.y0)))
                w += wood[r, c]
        w = gaussian_filter1d(w / 4, 4, mode="nearest") > 0.5
        path = (code >= 3) & (gaussian_filter1d(half, 4, mode="nearest") < TRACK)
        kind = np.where(path, np.where(w, 4, 3), np.where(w, 2, np.where(code % 2 == 1, 0, 1)))
        phase = float(rng.uniform(0, dt.BAND_LEN))
        s = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
        kind = mixed(kind, s, rng)
        for a, b in _runs(kind, 10):
            b = min(b + 1, n)
            if b - a < 4:
                continue
            k = KINDS[int(np.bincount(kind[a:b]).argmax())]
            T, U = lay(P[a:b], half[a:b], k, S, ter, phase + s[a], rng)
            if len(T):
                faces[k].append((T, U))
                laid.append((k, P[a:b], half[a:b], phase + s[a]))
                metres[k] += float(s[b - 1] - s[a])
    return {k: tuple(np.concatenate(v) for v in zip(*f)) for k, f in faces.items()}, laid, dict(metres)


def opened(ter, x, y):
    """Is the terrain open (a tunnel, a car park) at the points?"""
    c, r = (np.clip(np.round((np.asarray(a) - o) / ter.sq).astype(int), 0, ter.n - 1) for a, o in ((x, ter.x0), (y, ter.y0)))
    return ter.lay[r, c] == 255


def outside(T, U, polys):
    """The faces whose middle lies in none of the polygons (the points of earth that got asphalt)."""
    if not polys or not len(T):
        return T, U
    import shapely
    c = T[:, :, :2].mean(1)
    hit = shapely.STRtree(polys).query(shapely.points(c), predicate="within")[0]
    keep = np.ones(len(T), bool)
    keep[hit] = False
    return T[keep], U[keep]


def clear(T, U, S):
    """The faces lifted where the road comes through them between their corners (road_wear.clear_of), a part at a time."""
    import road_wear
    out, keep = [], []
    key = np.floor(T[:, :, :2].mean(1) / 512.0).astype(int)
    for k in np.unique(key, axis=0):
        i = np.flatnonzero((key == k).all(1))
        t, ok = road_wear.clear_of(T[i], S, 0.6 * LIFT, FLOAT)
        out.append(t[ok]), keep.append(i[ok])
    return np.concatenate(out), U[np.concatenate(keep)]


# ------------------------------------------------------------------ the grass in the middle
def strip_there(tex):
    """{kind: (n,) share of grass in the middle strip along its picture}."""
    from PIL import Image
    out = {}
    for k in TUFT_EVERY:
        a = np.asarray(Image.open(os.path.join(tex, f"t_sterrata_{k}_o.data.png")).convert("L"), np.float32) / 255
        w = a.shape[1]
        out[k] = a[::-1, int(0.46 * w):int(0.54 * w)].mean(1)                              # v goes up the picture
    return out


def tufts(laid, there, S):
    """{forest item: [row]} of the clumps standing in the middle strips."""
    rng = np.random.default_rng(77)
    rows = defaultdict(list)
    for kind, P, half, phase in laid:
        if kind not in TUFT_EVERY:
            continue
        s = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
        at = np.arange(TAPER + rng.uniform(0, 2), s[-1] - TAPER, TUFT_EVERY[kind])
        at = at + rng.uniform(-0.5, 0.5, len(at))
        if not len(at):
            continue
        a, b = (np.column_stack([np.interp(at + d, s, P[:, k]) for k in (0, 1)]) for d in (-0.8, 0.8))
        m, w = (a + b) / 2, there[kind]
        full = np.mean([w[((at + phase + d) / dt.BAND_LEN % 1 * len(w)).astype(int) % len(w)] for d in (-0.6, 0, 0.6)], 0)
        z = S.height(m[:, 0], m[:, 1], "high")
        za, zb = (S.height(q[:, 0], q[:, 1], "near", np.nan_to_num(z)) for q in (a, b))
        d = b - a
        L = np.maximum(np.hypot(*d.T), 1e-9)
        ok = np.isfinite(z + za + zb) & (np.abs(za + zb - 2 * z) < 0.12) & (np.interp(at, s, half) > 1.0) & (full > 0.55) & (L > 1.2)
        x = np.column_stack([d / L[:, None], (zb - za) / L])
        for i in np.flatnonzero(ok):
            ux = x[i] / np.linalg.norm(x[i])
            uy = np.array([-ux[1], ux[0], 0.0]) / np.hypot(ux[0], ux[1])
            uz = np.cross(ux, uy)
            nm = f"{TUFT}{rng.integers(0, 8)}"
            rows[nm].append({"ctxid": 1, "pos": [round(float(v), 3) for v in (*m[i], z[i])],
                             "rotationMatrix": [round(float(v), 6) for v in (*ux, *uy, *uz)],
                             "scale": round(float(rng.uniform(*TUFT_SCALE)), 3), "type": nm})
    return rows


# ------------------------------------------------------------------ materials and files
def materials(old, lv):
    """The new materials: of the ground (the names and ground types stay) and of the bands."""
    from italy_mats import OVERLAY
    t = f"/{lv}/art/shapes/roads/t_sterrata"
    out = {}
    for name, m in old.items():
        g = re.fullmatch(r"mp_(road|path|hard)_(gravel|dirt)", plain(name))
        if not g:
            continue
        k = GROUND[g.group(2)]
        st = {"baseColorMap": f"{t}_base_{k}_b.color.png", "normalMap": f"{t}_base_{k}_nm.normal.png", "roughnessFactor": 0.95, **TONE}
        out[name] = {**m, "Stages": [st, {}, {}, {}]}
    for k in KINDS:
        m = bng.material(f"mp_{SHAPE}_{k}", f"{t}_{k}_b.color.png", f"{t}_{k}_nm.normal.png", f"{t}_{k}_r.data.png", extra=OVERLAY)
        m["Stages"][0]["opacityMap"] = f"{t}_{k}_o.data.png"
        out[m["name"]] = m
    return out


def mend_tone(mats):
    """How many materials of {name: material} still had the picture of the first version (OLD_TONE) and now have TONE: for a
    level, or a Ticino base, that was made before 2026-12-28 evening."""
    n = 0
    for m in mats.values():
        for st in m.get("Stages") or [] if isinstance(m, dict) else []:
            if str(st.get("detailMap", "")).endswith(OLD_TONE):
                st.pop("detailBaseColorMapStrength", None)
                st.update(TONE)
                n += 1
    return n


def welded(T, U):
    """(V, uv, normals, faces) with the corners that neighbours share kept once: a fifth of the memory."""
    X = np.concatenate([T.reshape(-1, 3), U.reshape(-1, 2)], 1)
    _, first, to = np.unique(np.round(X * [1e3, 1e3, 1e3, 1e4, 1e4]).astype(np.int64), axis=0, return_index=True, return_inverse=True)
    F = to.reshape(-1, 3)
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    N = np.column_stack([np.bincount(F.ravel(), np.repeat(n[:, k], 3), minlength=len(first)) for k in range(3)])
    N /= np.maximum(np.linalg.norm(N, axis=1), 1e-12)[:, None]
    return X[first, :3], X[first, 3:], N, F


def rounded(d):
    """A decoded shape with its places in steps of 1 mm and its texture coordinates in steps of 1/4096 (1 to 4 mm of road):
    round numbers make a smaller zip."""
    for m in d["meshes"]:
        for name, grid in (("verts", 1024), ("tverts", 4096)):
            if name in m and m[name][0]:
                n, size, raw = m[name]
                m[name] = (n, size, (np.round(np.frombuffer(raw, "<f4").astype(np.float64) * grid) / grid).astype("<f4").tobytes())
    return d


def shapes(faces, lv, compiled):
    """({file: bytes}, rows of the scene) of the bands, one shape a block."""
    import cdae
    import dae2cdae
    import perf_distance
    by = defaultdict(list)
    for k, (T, U) in sorted(faces.items()):
        key = np.floor(T[:, :, :2].mean(1) / BLOCK).astype(int)
        o = np.lexsort(key.T)
        key = key[o]
        cut = np.flatnonzero(np.r_[True, (key[1:] != key[:-1]).any(1)])
        for a, b in zip(cut, np.r_[cut[1:], len(o)]):
            by[tuple(key[a].tolist())].append((k, T[o[a:b]], U[o[a:b]]))
    files, rows = {}, []
    with tempfile.TemporaryDirectory(prefix="dirt_roads_") as tmp:
        for (bx, by_), parts in sorted(by.items()):
            mb = bng.MeshBuilder()
            origin = np.array([(bx + 0.5) * BLOCK, (by_ + 0.5) * BLOCK, 0.0])
            V = np.concatenate([T.reshape(-1, 3) for _, T, _ in parts])
            r = float(np.linalg.norm(np.ptp(V, axis=0))) / 2
            size = max(int(round(r * perf_distance.PIX_K / SEEN)), 2)
            for k, T, U in parts:
                mb.add(k if k.startswith("mp_") else f"mp_{SHAPE}_{k}", *welded(T, U))
            name = f"{SHAPE}_{bx:+03d}_{by_:+03d}"
            f = os.path.join(tmp, "s.dae")
            mb.write_dae(f, name=name, origin=origin, detail=size)
            with open(f, "rb") as h:
                data = h.read()
            if compiled:
                data = dae2cdae.compile_bytes(data)
                data = cdae.round_directions(cdae.encode_raw(rounded(cdae.split_oversize(cdae.decode(data)))), 8)
            rel = f"{lv}/art/shapes/roads/{name}.{'cdae' if compiled else 'dae'}"
            files[rel] = data
            rows.append(bng.tsstatic(f"/{rel}", origin, collision=False, decal=False))
    return files, rows


def dirt_roads_step(root, report=None):
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    rep, dug = {}, {}
    mats = f"{lv}/art/shapes/roads/main.materials.json"
    if any(f"/roads/{SHAPE}_" in n for n in zi.NameToInfo):
        print("dirt_roads: the level has its bands already", flush=True)
        return None
    import dirt_joints
    L, ter = LevelShapes(zi, lv), Terrain(zi, lv)
    first = {}
    if any(plain(m) in UNPAVED for s in L.shapes if s.group == "roads/surfaces" for m in L.materials(s)):
        rep["joints"] = dirt_joints.lower_ridges(L, ter, first)
    if first:
        write_files(zi, first)
        zi = bng.LevelFiles(root)
        L, ter = LevelShapes(zi, lv), Terrain(zi, lv)
    T, code, drawn, names = [], [], [], defaultdict(int)
    for s in L.shapes:
        if s.group != "roads/surfaces":
            continue
        drawn.append(s.file)
        for m, t in L.tris(s, keep=lambda m: not m.startswith("mp_wear") and m != "mp_road_wall"):
            n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
            t = t[n[:, 2] > 0.5 * np.maximum(np.linalg.norm(n, axis=1), 1e-9)]
            T.append(t), code.append(np.full(len(t), UNPAVED.get(m, OTHER), np.uint8))
            names[m] += len(t)
    old = json.loads(zi.read(mats)) if mats in zi.NameToInfo else {}
    if not T or not any((c < OTHER).any() for c in code):
        print("dirt_roads: no dirt roads here", flush=True)
        faces, laid, metres, S = {}, [], {}, None
    else:
        T, code = np.concatenate(T), np.concatenate(code)
        S = TriSurface(T)
        fill, cover, points, more = dirt_joints.holes_and_points(T, code < OTHER, S, ter.at, lambda x, y: opened(ter, x, y))
        rep["joints"].update(more)
        rep["t_joints"] = round(time.time() - t0)
        T, code = np.concatenate([T, fill]), np.r_[code, np.full(len(fill), 4, np.uint8)]
        lines = middle_lines(T, code)
        rep["lines"], rep["t_lines"] = len(lines), round(time.time() - t0)
        near = np.zeros(len(T), bool)                          # the paved faces far from any dirt road are not needed
        c = np.floor(T[:, :, :2].mean(1) / 16).astype(np.int64)
        c = c[:, 0] * 1_000_003 + c[:, 1]
        cells = np.unique(c[code < OTHER])
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                near |= np.isin(c, cells + dx * 1_000_003 + dy)
        S = TriSurface(T[near])
        faces, laid, metres = bands(lines, S, ter)
        faces = {k: outside(*clear(*f, S), points) for k, f in faces.items()}
        full = {plain(k): k for k in old}
        earth = max((m for m in names if m in UNPAVED), key=names.get)
        for q, m, up in ((fill, earth, 0.0), (cover, "mp_road_asphalt", LIFT)):
            if len(q) and m in full:
                faces[full[m]] = (q + [0, 0, up], dirt_joints.flat_uv(q))
        if len(fill):
            q = ter.q.copy()
            rep["joints"].update(holes_terrain=cap_terrain(ter, q, fill + [0, 0, 1.0], fill)["terrain_lowered"])
            dug = {ter.name: ter.file(q)}
    out = dict(dug)
    with tempfile.TemporaryDirectory(prefix="dirt_tex_") as tex:
        dt.build(tex, tilepool.workers())
        out.update({f"{lv}/art/shapes/roads/{f}": open(os.path.join(tex, f), "rb").read() for f in sorted(os.listdir(tex))})
        there = strip_there(tex)
    new = materials(old, lv)
    out[mats] = json.dumps({**old, **new}, indent=1).encode("utf-8")
    data = f"{lv}/art/forest/managedItemData.json"
    items = json.loads(zi.read(data)) if data in zi.NameToInfo else {}
    n_tufts = 0
    if laid and f"{TUFT}7" in items:
        for nm, R in sorted(tufts(laid, there, S).items()):
            f = f"{lv}/forest/{nm}.forest4.json"
            was = zi.read(f) if f in zi.NameToInfo else b""
            out[f] = was + b"".join(json.dumps(r, separators=(",", ":")).encode("utf-8") + b"\n" for r in R)
            n_tufts += len(R)
    files, rows = shapes(faces, lv, all(f.endswith(".cdae") for f in drawn))
    out.update(files)
    if rows:
        items_f = f"{lv}/main/MissionGroup/roads/markings/items.level.json"
        was = zi.read(items_f).decode("utf-8").splitlines()
        parent = next((json.loads(ln)["__parent"] for ln in was if '"__parent"' in ln), "markings")
        out[items_f] = ("\n".join([ln for ln in was if ln.strip()] + [json.dumps({**o, "__parent": parent}, separators=(",", ":"))
                                                                     for o in rows]) + "\n").encode("utf-8")
    # the old pictures, unless something else shows them (the ballast of the railway)
    rest = b"".join(zi.read(n) for n in zi.NameToInfo if n.endswith("materials.json") and n != mats) + out[mats]
    for n in list(zi.NameToInfo):
        if re.search(r"/roads/t_road_(gravel|dirt)_[a-z]+\.", n) and os.path.basename(n).encode() not in rest:
            out[n] = None
    write_files(zi, out)
    rep.update(metres={k: round(v) for k, v in metres.items()}, triangles={k: len(f[0]) for k, f in faces.items()}, shapes=len(rows),
               clumps=n_tufts, new_bytes=sum(len(b) for n, b in out.items() if b and (n in files or "/t_sterrata" in n)),
               seconds=round(time.time() - t0))
    print("dirt_roads:", json.dumps(rep), flush=True)
    if report:
        json.dump(rep, open(report, "w"), indent=1)
    return rep


if __name__ == "__main__":
    dirt_roads_step(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
