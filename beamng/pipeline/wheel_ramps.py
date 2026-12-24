"""No edge that cuts a tyre (issue #15; michi 2026-12-24: "risolvi per una volta per tutte anche le gomme bucate").

NOT PART OF THE BUILD: in the game as many tyres go flat with the ramps as without, at 24 degrees and at 12 (tests of 2026-12-24,
docs/lezioni/strade_e_cordoli.md: what was measured and where to start again).

In BeamNG a tyre goes flat when one of its beams breaks (vehicle/beamstate.lua, beamBroken -> deflateTire): a node of
the tread meets a vertical face at speed. The map is full of low vertical faces beside and on the asphalt, each from
another step: the skirt under the edge of a road or yard, the step between two pieces, pavements, traffic islands, low
wall caps, the bridges. road_seams, road_lips and perf_joints each took one kind away and left the others.

This step looks at the finished level only, at what the PHYSICS collides with, whoever made it: every border of a face
one can stand on where the ground just beyond is LIP_MIN..LIP_MAX lower gets a RAMP: an invisible collision-only strip
from that border down to the ground (or to the wall, or the next surface) at a slope of TAN. A wheel then rolls or
slides over the kerb instead of hitting its side. Nothing that is drawn changes, no other shape is touched.
- A ramp is a flat strip that goes on until it is SINK under the ground at every place looked at (three per CELL of the
  border). Where the bank falls away steeper than TAN it takes the gentlest slope that reaches the bank (at most STEEP).
  A cell without such a foot, or whose border is a wall somewhere, gets no ramp: never one borrowed from its neighbour.
- A thing beside or on the asphalt (kerb, island, wall) higher than KERB_MAX is left where its ramp would lie on the asphalt: it is
  a wall and looks like one, and a ramp would throw the car. Between two pieces of carriageway the limit is LIP_MAX.
- Convex corners get a fan, an open end of a row a cone: no side of a ramp is an edge itself.
- Only near paved ground (NEAR m).

Shapes: art/shapes/roads/ramps/ramps_<i>_<j>_col.cdae (TILE m tiles, "Collision Mesh"), scene group roads/ramps. Runs after
everything that moves ground, roads, walls or collision shapes (one_ground, perf_collision, perf_joints). Idempotent:
the ramps of an earlier run are taken out first. scan() alone (python wheel_ramps.py <level root>) measures a level."""
import collections, json, os, shutil, sys, time, uuid
from concurrent.futures import ProcessPoolExecutor
import multiprocessing as mp
import numpy as np
import cdae
import level_shapes
import lite
import perf_collision as pc
from config import LEVEL_NAME, TER_X0, TER_Y0

LIP_MIN = 0.025        # m: a smaller step is no edge for a tyre (in the game 2 cm never flattened one, 3 cm did)
LIP_MAX = 0.45         # m: a higher one is a wall, a road on a wall, a step between two levels
KERB_MAX = 0.20        # m: the same for what stands on paved ground and is no carriageway itself
TAN = 0.21             # slope of a ramp: 12 degrees never flattened a tyre in the game, 24 degrees did (third test, 2026-12-24)
SLOPE = 0.1            # the slopes go up in steps of this
STEEP = 0.9            # the steepest one, on a bank that falls away
DROP_MAX = 0.6         # m from the border to the foot
BURY = 0.03            # m: the foot goes this far under the ground
OFF = 0.03             # m beyond the border where the step is measured
RUNS = np.array([0.06, 0.12, 0.2, 0.3, 0.4, 0.5, 0.65, 0.8, 1.0, 1.2])   # m from the border: where a foot can be
UP_NZ = 0.5            # a face one can stand on (flatter than 60 degrees)
COVER = 1.5            # m over the border: a face up to this high beyond it is a wall the ramp ends at
CELL = 0.5             # m, longest cell of a ramp along the border
FINE = 0.13            # m: the cells at the end of a ramp
SINK = 0.02            # m: a foot is at least this far under the ground
BEND = 0.8             # cosine: a border that bends less has one strip
CHUNK = 60000          # cells at a time
NEAR = 1.0             # m from paved ground
THIN = 0.012           # m: the strips are thinned within this
RIM = 0.003            # m: their upper line within this: more is a crack along the kerb
FOOT = 0.015           # m: their lower line, which lies SINK under the ground
TILE = 512.0           # m
GROUP = "roads/ramps"
DIR = "art/shapes/roads/ramps"
FILE = "ramps_"

UP = PAVED = ZLO = ZHI = None      # shared with the workers by fork


# --- reading ---------------------------------------------------------------------------------------------------------
def rows(lv):
    """[(scene group, row)] of every TSStatic that collides, the ramps left out."""
    out = []
    top = os.path.join(lv, "main", "MissionGroup")
    for d, dirs, files in os.walk(top):
        dirs.sort()
        if "items.level.json" not in files:
            continue
        g = os.path.relpath(d, top).replace(os.sep, "/")
        with open(os.path.join(d, "items.level.json"), encoding="utf-8") as f:
            for ln in f:
                if ln.strip():
                    o = json.loads(ln)
                    if o.get("class") == "TSStatic" and o.get("collisionType", "Collision Mesh") != "None":
                        out.append((g, o))
    return [r for r in out if r[0] != GROUP]


def mesh(root, o):
    """(world vertices, triangles clockwise from above as the engine stores them, material per triangle, names)."""
    f = os.path.join(root, o["shapeName"].lstrip("/"))
    if not os.path.exists(f):
        return None                          # one of the game's own shapes
    if f.endswith(".cdae"):
        P, T, TM, mats = pc.tile_mesh(f)
    else:
        with open(f, "rb") as h:
            parts = level_shapes.parts_of(h.read(), f)
        if not parts:
            return None
        P, T, TM, mats, n = [], [], [], [], 0
        for k, (m, V, t) in enumerate(parts):
            P.append(V), T.append(t[:, ::-1] + n), TM.append(np.full(len(t), k)), mats.append(m)
            n += len(V)
        P, T, TM = np.concatenate(P), np.concatenate(T), np.concatenate(TM)
    if not len(T):
        return None
    s = level_shapes.Shape(f, o.get("position"), o.get("rotationMatrix"), o.get("scale"), "", "", False)
    P, T, ok = pc.weld(s.world(P), T, 1e-3)
    return P, T, TM[ok], mats


def borders(P, T, TM):
    """The border lines of the faces one can stand on: (a, b, outward normal (2), material index)."""
    up = lite.face_normals(P, T)[:, 2] < -UP_NZ
    T, TM = T[up], TM[up]
    if not len(T):
        return None
    e = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
    c = np.concatenate([T[:, 2], T[:, 0], T[:, 1]])
    k = np.minimum(e[:, 0], e[:, 1]) * len(P) + np.maximum(e[:, 0], e[:, 1])
    _, first, cnt = np.unique(k, return_index=True, return_counts=True)
    i = first[cnt == 1]
    a, b, c, m = P[e[i, 0]], P[e[i, 1]], P[c[i]], np.tile(TM, 3)[i]
    d = b[:, :2] - a[:, :2]
    L = np.hypot(*d.T)
    ok = L > 0.02
    a, b, c, m, d, L = a[ok], b[ok], c[ok], m[ok], d[ok], L[ok]
    n = np.stack([d[:, 1], -d[:, 0]], 1) / L[:, None]
    n[((c - a)[:, :2] * n).sum(1) > 0] *= -1
    return a, b, n, m


def ground(x, y, z):
    """The highest surface at (x, y) not more than COVER over z (terrain higher than that counts as well)."""
    return np.maximum(lite.terrain_at(x, y), UP.below(x, y, z + COVER))


def near_paved(p):
    """Within NEAR of paved ground, sideways and in height (not the roof over a car park)."""
    i, j = pc_cell(p[:, 1] - TER_Y0), pc_cell(p[:, 0] - TER_X0)
    return (pc.dist_paved(p) <= NEAR) & (p[:, 2] >= ZLO[i, j] - 1) & (p[:, 2] <= ZHI[i, j] + 1)


def pc_cell(v):
    return np.clip((v / pc.GRID).astype(np.int64), 0, len(ZLO) - 1)


def look(p, n, kerb):
    """What a ramp finds at the border points p (k, 3) with outward normals n: (step, slope, depths). step (m): <= 0 flush
    or covered. slope: the gentlest a ramp can have there, nan where there is no ramp: the step is a wall, or the bank
    falls away for good. depths (k, runs): how far the ground lies under the border at RUNS. kerb: things that are no
    carriageway themselves."""
    q = p[:, :2] + n * OFF
    step = p[:, 2] - ground(q[:, 0], q[:, 1], p[:, 2])
    slope = np.full(len(p), np.nan)
    D = np.full((len(p), len(RUNS)), np.nan)
    i = np.flatnonzero(step <= LIP_MAX)
    x = p[i, None, :2] + n[i, None] * RUNS[None, :, None]
    z = np.repeat(p[i, 2], len(RUNS))
    x = x.reshape(-1, 2)
    d = (z - ground(x[:, 0], x[:, 1], z)).reshape(-1, len(RUNS))
    t = (d + SINK) / RUNS
    # as soon as one reaches the ground at TAN; else where the bank comes closest
    first = np.argmax(t <= TAN, 1)
    any_ = (t <= TAN).any(1)
    at = np.where(any_, first, np.argmin(t, 1))
    best = np.maximum(t[np.arange(len(i)), at], TAN)
    drop = d[np.arange(len(i)), at]
    paved = np.zeros(len(i), bool)                                  # the ramp would lie on a lane
    k = np.flatnonzero(kerb[i] & (step[i] > KERB_MAX))              # (only there it matters)
    if len(k):
        w = (k[:, None] * len(RUNS) + np.arange(len(RUNS))).ravel()
        on = PAVED.below(x[w, 0], x[w, 1], z[w] + COVER) > z[w] - d.ravel()[w] - 0.02
        paved[k] = (on.reshape(-1, len(RUNS)) & (np.arange(len(RUNS)) <= at[k, None])).any(1)
    limit = np.where(paved, KERB_MAX, LIP_MAX)
    ok = (best <= STEEP) & (step[i] <= limit) & (drop <= np.where(paved, limit + 0.1, DROP_MAX))
    slope[i[ok]] = TAN + np.ceil((best[ok] - TAN) / SLOPE - 1e-9) * SLOPE           # (few slopes: long flat strips)
    D[i] = d
    return step, slope, D


def reach(D, slope):
    """(first, last) index of RUNS between which a ramp of this slope stays under the ground."""
    under = slope[:, None] * RUNS >= D + SINK - 1e-9
    hit = np.argmax(under, 1)
    out = ~under & (np.arange(len(RUNS)) > hit[:, None])
    last = np.where(out.any(1), np.argmax(out, 1) - 1, len(RUNS) - 1)
    return np.where(under.any(1), hit, len(RUNS)), last


def job(args):
    """One shape: the cells of its ramps, material names per cell, and the lengths (m) of its steps by height."""
    root, g, o = args
    d = mesh(root, o)
    if d is None:
        return g, None, [], np.zeros((2, len(BINS) - 1))
    P, T, TM, mats = d
    C, hist = cells(P, T, TM, g)
    if C is None:
        return g, None, [], hist
    return g, C[:-1], [mats[i] for i in C[-1]], hist


def cut(a, b, n, m, size):
    """The borders in cells of at most size m: (a, b, n, m, the end of the border at a, the same at b)."""
    L = np.linalg.norm(b - a, axis=1)
    cnt = np.maximum(np.ceil(L / size - 1e-6).astype(np.int64), 1)
    j = np.repeat(np.arange(len(a)), cnt)
    u = np.arange(len(j)) - np.repeat(np.cumsum(cnt) - cnt, cnt)
    d = b - a
    p = a[j] + d[j] * (u / cnt[j])[:, None]
    q = np.where((u + 1 == cnt[j])[:, None], b[j], a[j] + d[j] * ((u + 1) / cnt[j])[:, None])
    return p, q, n[j], m[j], u == 0, u + 1 == cnt[j]


def survey(a, b, n, ea, eb, kerb):
    """look() at both ends and the middle of every cell; at the end of a border just inside it (a corner belongs to
    two borders). -> (steps (k, 3), slopes (k, 3), depths (k, 3, runs))."""
    L = np.maximum(np.linalg.norm(b - a, axis=1), 1e-6)
    f = np.minimum(0.03, 0.01 / L)
    U = np.stack([np.where(ea, f, 0), np.full(len(a), 0.5), np.where(eb, 1 - f, 1)], 1)
    p = a[:, None] + (b - a)[:, None] * U[..., None]
    st, sl, D = look(p.reshape(-1, 3), np.repeat(n, 3, 0), np.repeat(kerb, 3))
    st, sl, D = st.reshape(-1, 3), sl.reshape(-1, 3), D.reshape(-1, 3, len(RUNS))
    far = ~near_paved(p.reshape(-1, 3)).reshape(-1, 3)
    sl[far] = np.nan
    return st, sl, D


def cells(P, T, TM, g):
    """The cells of ramp of one mesh (world, stored clockwise) of scene group g, all or nothing: every one of its three
    places has its foot. -> ((a, b, normal, slope, first run, last run, material index), lengths by height)."""
    none = np.zeros((2, len(BINS) - 1))
    B = borders(P, T, TM)
    if B is None:
        return None, none
    a, b, n, m = B
    L = np.linalg.norm(b - a, axis=1)
    k = pc.dist_paved((a + b) / 2) <= NEAR + L / 2 + pc.GRID
    a, b, n, m, ea, eb = cut(a[k], b[k], n[k], m[k], CELL)
    # the middles first: most borders are flush
    kerb = np.full(len(a), not g.startswith("roads/surfaces"))
    if not len(a):
        return None, none
    st, sl, D = [], [], []
    for i in range(0, len(a), CHUNK):
        c = slice(i, i + CHUNK)
        s = survey(a[c], b[c], n[c], ea[c], eb[c], kerb[c])
        for l, v in zip((st, sl, D), s):
            l.append(v)
    st, sl, D = np.concatenate(st), np.concatenate(sl), np.concatenate(D)
    L = np.linalg.norm(b - a, axis=1)
    near = near_paved((a + b) / 2)
    need = (st >= LIP_MIN) & np.isfinite(sl)
    good = np.isfinite(sl).all(1)
    hist = np.stack([np.histogram(st[near, 1], BINS, weights=L[near])[0],
                     np.histogram(st[near & good, 1], BINS, weights=L[near & good])[0]])
    # a cell with a ramp at one place and none at another: in short pieces, so the ramp ends near the wall
    half = np.flatnonzero(need.any(1) & ~good & (L > FINE))
    keep = np.flatnonzero(need.any(1) & good)
    out = [(a[keep], b[keep], n[keep], m[keep], sl[keep], D[keep])]
    if len(half):
        ps, qs, ns, ms, es, fs = cut(a[half], b[half], n[half], m[half], FINE)
        # (which of the short ones is at an end of the border: only where the cell was)
        r = np.repeat(half, np.maximum(np.ceil(L[half] / FINE - 1e-6).astype(np.int64), 1))
        s2, l2, D2 = survey(ps, qs, ns, es & ea[r], fs & eb[r], kerb[r])
        k = np.flatnonzero(((s2 >= LIP_MIN) & np.isfinite(l2)).any(1) & np.isfinite(l2).all(1))
        out.append((ps[k], qs[k], ns[k], ms[k], l2[k], D2[k]))
    a, b, n, m, sl, D = (np.concatenate(x) for x in zip(*out))
    if not len(a):
        return None, hist
    t = sl.max(1)
    first, last = reach(D.reshape(-1, len(RUNS)), np.repeat(t, 3))
    first, last = first.reshape(-1, 3).max(1), last.reshape(-1, 3).min(1)
    k = first <= last                                               # one length of ramp that ends in the ground all along
    return (a[k], b[k], n[k], t[k], first[k], last[k], m[k]), hist


# --- the strips ------------------------------------------------------------------------------------------------------
def strips(a, b, n, t, first, last):
    """The ramps of the cells as pieces (m, 4, 3) [a, b, foot b, foot a]. Where two cells go on (or bend a little) they
    share the foot, so a row of cells is one strip without open sides. A foot lies on its slope, under the ground."""
    m = len(a)
    p = np.concatenate([a, b])
    N = np.concatenate([n, n])
    al = np.concatenate([b - a, a - b])[:, :2]
    al /= np.maximum(np.hypot(*al.T), 1e-9)[:, None]
    S, F, E = np.r_[t, t].copy(), np.r_[first, first].copy(), np.r_[last, last]
    W = N.copy()
    _, v, cnt = np.unique(np.round(p / 0.005).astype(np.int64), axis=0, return_inverse=True, return_counts=True)
    o = np.argsort(v.ravel(), kind="stable")
    s = (np.cumsum(cnt) - cnt)[cnt == 2]
    A, B = o[s], o[s + 1]
    c = (N[A] * N[B]).sum(1)
    k = (c > BEND) & ((al[A] * al[B]).sum(1) < 0) & (np.maximum(F[A], F[B]) <= np.minimum(E[A], E[B]))
    A, B, c = A[k], B[k], c[k]
    w = (N[A] + N[B]) / (1 + c)[:, None]                            # the same distance from both borders
    W[A] = W[B] = w
    S[A] = S[B] = np.maximum(S[A], S[B])
    F[A] = F[B] = np.maximum(F[A], F[B])
    r = RUNS[F]
    foot = np.c_[p[:, :2] + W * r[:, None], p[:, 2] - S * r]
    return np.stack([a, b, foot[m:], foot[:m]], 1), len(A)


def corners(Q, mat):
    """The fans that close the gap where two pieces of ramp (m, 4, 3) meet at a convex corner: (triangles (k, 3, 3), material
    index per triangle)."""
    p, foot, along = ends(Q)
    M = np.r_[mat, mat]
    _, v, cnt = np.unique(np.round(p / 0.005).astype(np.int64), axis=0, return_inverse=True, return_counts=True)
    o = np.argsort(v.ravel(), kind="stable")
    start = np.cumsum(cnt) - cnt
    tri, tm = [np.zeros((0, 3, 3))], [np.zeros(0, np.int64)]
    out = foot - p
    for i in range(3):
        for j in range(i + 1, 3):
            s = np.flatnonzero(cnt > j)
            A, B = o[start[s] + i], o[start[s] + j]
            # B's border runs back from A's ramp: a gap between the two (none between the two sides of one border)
            k = ((out[A, :2] * along[B]).sum(1) < -1e-3) & ((along[A] * along[B]).sum(1) < 0.98)
            A, B = A[k], B[k]
            tri.append(np.stack([p[A], foot[A], foot[B]], 1)), tm.append(M[A])       # empty where they share a foot
    return np.concatenate(tri), np.concatenate(tm)


def ends(Q):
    """Both ends of every piece: (the point on the border, the foot, the direction into the piece (2))."""
    along = np.concatenate([Q[:, 1] - Q[:, 0], Q[:, 0] - Q[:, 1]])[:, :2]
    along /= np.maximum(np.hypot(*along.T), 1e-9)[:, None]
    return np.concatenate([Q[:, 0], Q[:, 1]]), np.concatenate([Q[:, 3], Q[:, 2]]), along


def cones(Q, mat, T):
    """A cone round every end of a piece whose side stands open (the ground and the other ramps T are lower just beside
    it): turned from the side of the ramp, 30 degrees at a time, until its own side is covered."""
    p, foot, along = ends(Q)
    M = np.r_[mat, mat]
    R = pc.UpFaces(T[:, ::-1].astype(np.float32))

    def bare(p, foot, away):
        """The side p - foot stands over what lies beside it, away from the ramp."""
        out = np.zeros(len(p), bool)
        for f in (0.2, 0.5, 0.8):
            q = p + (foot - p) * f
            x, y = (q[:, :2] + away * 0.03).T
            out |= q[:, 2] - np.maximum(ground(x, y, q[:, 2]), R.below(x, y, q[:, 2] + 0.3)) > LIP_MIN
        return out

    i = np.flatnonzero(bare(p, foot, -along))
    p, foot, along, M = p[i], foot[i], along[i], M[i]
    w = foot[:, :2] - p[:, :2]
    length = np.maximum(np.hypot(*w.T), 1e-9)
    w, t0 = w / length[:, None], (p[:, 2] - foot[:, 2]) / length
    e = np.where((w[:, :1] * along[:, 1:] - w[:, 1:] * along[:, :1]) > 0, 1.0, -1.0)      # turned away from the piece
    away = np.c_[w[:, 1] * e[:, 0], -w[:, 0] * e[:, 0]]
    q = p[:, :2] + along * 0.02 - w * 0.02
    kerb = np.abs(PAVED.below(*q.T, p[:, 2] + 0.05) - p[:, 2]) > 0.03                     # (no carriageway itself)
    tri, tm, n = [np.zeros((0, 3, 3))], [np.zeros(0, np.int64)], len(p)
    for an in range(30, 301, 30):
        if not len(p):
            break
        c, s = np.cos(np.radians(an)), np.sin(np.radians(an))
        d, side = w * c + away * s, away * c - w * s
        x = p[:, None, :2] + d[:, None] * RUNS[None, :, None] + w[:, None] * (0.03 if an == 90 else 0)    # (off the wall)
        D = p[:, None, 2] - ground(*x.reshape(-1, 2).T, np.repeat(p[:, 2], len(RUNS))).reshape(-1, len(RUNS))
        # as long as the ground anywhere out to the end of the ramp's side needs it: a step up beside the end of a row does
        # not close what lies lower behind it
        need = (D + SINK) / RUNS
        over = (need > t0[:, None] + 1e-9) & (RUNS <= np.hypot(*(foot - p)[:, :2].T)[:, None] + 1e-6)
        k = np.where(over.any(1), len(RUNS) - np.argmax(over[:, ::-1], 1), 0)
        k = np.minimum(k, len(RUNS) - 1)
        t = np.maximum(t0, need[np.arange(len(p)), k])
        ok = (t <= STEEP * 1.5) & (t * RUNS[k] <= DROP_MAX + 0.1)
        i = np.flatnonzero(ok & kerb & (D[np.arange(len(p)), k] > KERB_MAX + 0.1))               # not onto a lane, as in look()
        g = p[i, 2] - D[i, k[i]]
        ok[i] = PAVED.below(*x[i, k[i]].T, g + 0.02) < g - 0.02
        new = np.c_[x[np.arange(len(p)), k], p[:, 2] - t * RUNS[k]]
        tri.append(np.stack([p, foot, new], 1)[ok]), tm.append(M[ok])
        go = ok & bare(p, new, side)
        p, foot, w, away, t0, M, kerb = p[go], new[go], w[go], away[go], t0[go], M[go], kerb[go]
    return np.concatenate(tri), np.concatenate(tm), n


def upward(T, M, H):
    """The triangles normal up, without the empty ones (H: which corners lie on the border, not at the foot)."""
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    f = n[:, 2] < 0
    T, H = np.where(f[:, None, None], T[:, ::-1], T), np.where(f[:, None], H[:, ::-1], H)
    ok = np.abs(n[:, 2]) > 1e-5
    return T[ok], M[ok], H[ok]


def triangles(Q, mat):
    """All the triangles of the ramps, their material index, their corners on the border, and the number of open ends."""
    c, cm = corners(Q, mat)
    tip = np.array([[True, False, False]])
    T, M, H = upward(np.concatenate([Q[:, [0, 1, 2]], Q[:, [0, 2, 3]], c]), np.concatenate([mat, mat, cm]),
                     np.concatenate([np.repeat([[True, True, False]], len(Q), 0), np.repeat(tip, len(Q) + len(c), 0)]))
    c, cm, n = cones(Q, mat, T)
    c, cm, h = upward(c, cm, np.repeat(tip, len(c), 0))
    return np.concatenate([T, c]), np.concatenate([M, cm]), np.concatenate([H, h]), n


# --- the step --------------------------------------------------------------------------------------------------------
BINS = np.array([0.02, 0.05, 0.1, 0.2, 0.45, 1e9])


def driven(lv, size):
    """The cells of the ground grid on the roads the AI (and the traffic) drives, True."""
    R = np.zeros((size, size), bool)
    for d, dirs, files in os.walk(os.path.join(lv, "main", "MissionGroup")):
        if "items.level.json" not in files:
            continue
        with open(os.path.join(d, "items.level.json"), encoding="utf-8") as f:
            nodes = [o["nodes"] for o in (json.loads(ln) for ln in f if '"nodes"' in ln)
                     if o.get("class") == "DecalRoad" and float(o.get("drivability", 0)) > 0]
        for a in nodes:
            a = np.array(a, float)
            for p, q in zip(a[:-1], a[1:]):
                k = max(int(np.hypot(*(q - p)[:2]) / pc.GRID * 1.5), 1)
                c = p + (q - p) * (np.arange(k + 1)[:, None] / k)
                e = np.array([p[1] - q[1], q[0] - p[0]]) / max(np.hypot(*(q - p)[:2]), 1e-6)
                w = np.arange(-0.5, 0.501, pc.GRID * 0.7 / max(p[3], q[3], pc.GRID))
                x = c[:, None, :2] + e * (w[None, :] * c[:, 3:4])[..., None]
                i, j = (((x[..., v] - o) / pc.GRID).astype(np.int64).ravel() for v, o in ((1, TER_Y0), (0, TER_X0)))
                ok = (i >= 0) & (j >= 0) & (i < size) & (j < size)
                R[i[ok], j[ok]] = True
    return R


def prepare(root, objs, road=None):
    """The shared tables: terrain, the faces one can stand on, the distance to paved ground and its height. False:
    nothing is paved. road: only within this many metres of a driven road (yards and paths farther off stay as they are)."""
    global UP, PAVED, ZLO, ZHI
    from scipy import ndimage as ndi
    lv = os.path.join(root, "levels", LEVEL_NAME)
    lite.H, _ = lite.read_terrain(lv)
    tri, lanes, size = [], [], int(np.ceil(lite.H.shape[0] * pc.TER_SQUARE / pc.GRID)) + 1
    R = np.zeros((size, size), bool)
    ZLO, ZHI = np.full((size, size), np.inf, np.float32), np.full((size, size), -np.inf, np.float32)
    for g, o in objs:
        d = mesh(root, o)
        if d is None:
            continue
        P, T, _, _ = d
        W = P[T[lite.face_normals(P, T)[:, 2] < -UP_NZ]]
        if not len(W):
            continue
        tri.append(W.astype(np.float32))
        if g.startswith("roads/surfaces"):
            lanes.append(tri[-1])
            q, _ = pc._samples(W)
            i, j = pc_cell(q[:, 1] - TER_Y0), pc_cell(q[:, 0] - TER_X0)
            R[i, j] = True
            np.minimum.at(ZLO, (i, j), q[:, 2].astype(np.float32))
            np.maximum.at(ZHI, (i, j), q[:, 2].astype(np.float32))
    if not R.any():
        return False
    w = 2 * int(np.ceil(NEAR / pc.GRID)) + 1
    ZLO, ZHI = ndi.minimum_filter(ZLO, w), ndi.maximum_filter(ZHI, w)
    UP, PAVED = pc.UpFaces(np.concatenate(tri)), pc.UpFaces(np.concatenate(lanes))
    pc.DIST = (ndi.distance_transform_edt(~R) * pc.GRID).astype(np.float32)
    if road is not None:
        far = (ndi.distance_transform_edt(~driven(lv, size)) * pc.GRID).astype(np.float32)
        pc.DIST = np.maximum(pc.DIST, far - road + NEAR)
    return True


def scan(root, objs, workers=1):
    """(cells of ramp, see cells(), without the material; material names; {group: (2, bins) km of steps: all, those a ramp
    takes away})."""
    jobs = [(root, g, o) for g, o in objs]
    ex = ProcessPoolExecutor(workers, mp_context=mp.get_context("fork")) if workers > 1 else None
    C, names, hist = [], [], collections.defaultdict(lambda: np.zeros((2, len(BINS) - 1)))
    for g, c, m, h in (ex.map(job, jobs, chunksize=4) if ex else map(job, jobs)):
        hist["/".join(g.split("/")[:2])] += h / 1000
        if c is not None and len(c[0]):
            C.append(c)
            names += m
    if ex:
        ex.shutdown()
    return ([np.concatenate(x) for x in zip(*C)] if C else None), names, dict(hist)


def thin(args):
    """The ramps of a tile with as few triangles as they need: (tile, triangles, material index)."""
    tile, T, M, H = args
    P, F, ok = pc.weld(T.reshape(-1, 3), np.arange(len(T) * 3).reshape(-1, 3), 1e-3)
    rim = np.full(len(P), FOOT)
    rim[F[H[ok]]] = RIM
    F, M = pc.decimate(P, F, M[ok], np.full(len(P), THIN), rim, 0.95)
    T = P[F]
    k = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])[:, 2] > 1e-6
    return tile, T[k], M[k]


def table(hist):
    out = {g: {"km": [round(float(x), 2) for x in h[0]], "ramped_km": [round(float(x), 2) for x in h[1]]}
           for g, h in sorted(hist.items(), key=lambda x: -x[1][0].sum()) if h[0].sum() > 0.005}
    t = sum(hist.values(), np.zeros((2, len(BINS) - 1)))
    out["total"] = {"km": [round(float(x), 2) for x in t[0]], "ramped_km": [round(float(x), 2) for x in t[1]]}
    return out


def wheel_ramps_step(root, report=None, workers=None, road=None, tile=TILE):
    """road, tile: see prepare() and TILE. The Ticino, whose collision is made again while one drives, takes fewer and
    smaller shapes: road=3, tile=256."""
    t0 = time.time()
    workers = workers or int(os.environ.get("OPT_WORKERS", "3"))
    lv = os.path.join(root, "levels", LEVEL_NAME)
    shutil.rmtree(os.path.join(lv, DIR), ignore_errors=True)        # the ramps of an earlier run
    shutil.rmtree(os.path.join(lv, "main", "MissionGroup", GROUP), ignore_errors=True)
    objs = rows(lv)
    if not prepare(root, objs, road):
        print("wheel ramps: no paved ground", flush=True)
        return {"shapes": 0, "triangles": 0}
    print(f"wheel ramps: {len(objs)} shapes, {len(UP.tri)} faces ({time.time() - t0:.0f} s)", flush=True)
    C, names, hist = scan(root, objs, workers)
    stats = {"steps_2_5_10_20_45_cm": table(hist), "cells": len(names), "triangles": 0, "shapes": 0}
    if len(names):
        mats = sorted(set(names))
        Q, stats["joints"] = strips(*C)
        T, M, H, stats["open_ends"] = triangles(Q, np.array([mats.index(n) for n in names], np.int64))
        stats["triangles_first"] = len(T)
        tiles = finish(T, M, H, workers, tile)
        stats["triangles"] = sum(len(t) for _, t, _ in tiles)
        stats["shapes"] = write(lv, tiles, mats, tile)
    stats["seconds"] = round(time.time() - t0)
    short = {k: v for k, v in stats.items() if k != "steps_2_5_10_20_45_cm"}
    print("wheel ramps:", json.dumps(short), json.dumps(stats["steps_2_5_10_20_45_cm"]["total"]), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        with open(report, "w") as f:
            json.dump(stats, f, indent=1)
    return stats


def finish(T, M, H, workers, tile=TILE):
    """The ramps by tile, thinned: [(tile, triangles, material index)]."""
    tiles, inv = np.unique(np.floor(T[:, :, :2].mean(1) / tile).astype(np.int64), axis=0, return_inverse=True)
    o = np.argsort(inv.ravel(), kind="stable")
    at = np.flatnonzero(np.diff(inv.ravel()[o])) + 1
    jobs = [(tuple(t), T[i], M[i], H[i]) for t, i in zip(tiles, np.split(o, at))]
    if workers > 1:
        with ProcessPoolExecutor(workers, mp_context=mp.get_context("fork")) as ex:
            return list(ex.map(thin, jobs))
    return [thin(j) for j in jobs]


def write(lv, tiles, mats, tile=TILE):
    """One collision shape per tile and their rows in the scene."""
    out = []
    for d in (DIR, "main/MissionGroup/" + GROUP):
        os.makedirs(os.path.join(lv, *d.split("/")), exist_ok=True)
    for (i, j), T, M in tiles:
        pos = np.array([(i + 0.5) * tile, (j + 0.5) * tile, 0.0])
        P = np.round((T - pos).reshape(-1, 3) * 1024) / 1024         # whole 1/1024 m: exact in a float, small in the zip
        P, F = np.unique(P, axis=0, return_inverse=True)
        F = F.reshape(-1, 3)
        ok = (F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])
        F, M = F[ok], M[ok]
        name = f"{FILE}{i:+03d}_{j:+03d}_col.cdae"
        lite.write(os.path.join(lv, DIR, name),
                   cdae.encode(P, F, material=mats, tri_materials=M, collision_only=True))
        sn = f"/levels/{LEVEL_NAME}/{DIR}/{name}"
        out.append({"class": "TSStatic", "persistentId": str(uuid.uuid5(uuid.NAMESPACE_URL, sn)),
                    "position": pos.tolist(), "shapeName": sn, "useInstanceRenderData": True,
                    "collisionType": "Collision Mesh", "decalType": "None", "__parent": "ramps"})
    lite.write(os.path.join(lv, "main", "MissionGroup", GROUP, "items.level.json"),
               "".join(json.dumps(o, separators=(",", ":")) + "\n" for o in out).encode())
    parent = os.path.join(lv, "main", "MissionGroup", *GROUP.split("/")[:-1], "items.level.json")
    have = ""
    if os.path.exists(parent):
        with open(parent, encoding="utf-8") as f:
            have = f.read()
    if not any(json.loads(ln).get("name") == "ramps" for ln in have.splitlines() if ln.strip()):
        row = {"class": "SimGroup", "name": "ramps", "__parent": GROUP.split("/")[0],
               "persistentId": str(uuid.uuid5(uuid.NAMESPACE_URL, GROUP))}
        lite.write(parent, ((have.rstrip("\n") + "\n" if have.strip() else "") + json.dumps(row, separators=(",", ":")) + "\n").encode())
    return len(out)


if __name__ == "__main__":
    _objs = rows(os.path.join(sys.argv[1], "levels", LEVEL_NAME))
    if not prepare(sys.argv[1], _objs):
        sys.exit("no paved ground")
    _Q, _n, _h = scan(sys.argv[1], _objs, int(os.environ.get("OPT_WORKERS", "3")))
    print(json.dumps(table(_h), indent=1))
