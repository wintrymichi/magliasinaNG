"""v3.4: no terrain spikes and no ground through the asphalt. A finishing step of build_level.py (FINISH, after
skin_rock, the last step that shapes the terrain skin), on the built level; it patches a released or nightly zip as it
is (the shapes may be .dae or the compiled .cdae).

Two faults of the v3.3 terrain, both seen by michi in the game (2026-12-19):
- "piramidi" on the road up to Curio: single terrain vertices 1-3 m over all eight round them, most of them at the edge
  of a road or a track, a sharp pyramid of four or eight triangles (a 3 m base). Where the bank is steep the terrain
  skin (steep_skin) lies on them and copies them, and on a meadow skin_grass keeps only the skin's rock faces: a grey
  rock pyramid standing in the grass beside the guard rail. On v3.3: 1,005 vertices over 0.5 m above all eight
  neighbours, 261 over 1 m, 42 over 2 m; 238 of the 261 were already there in v3.1.1 and 173 in v3.0.40 (they come
  from the build's terrain stage: the road carve override, the wall and rail carves; not traced to one of them).
- green "teeth" round the setts of the roundabouts: roundabouts.py lays the setts and the green middle over the terrain
  (never under it, so the survey's mounds stay mounds) and removes the road faces under the middle; the terrain
  triangles from a vertex under the setts to one under the asphalt beside them rise through the asphalt as a ring of
  green triangles. The same happens wherever a later step changed the road faces over a carved terrain.

What the step does, on the game's split of the terrain squares (wall_teeth.corners):
1. poke: the up faces of the roads, pavements, islands and roundabouts are sampled every ~0.25 m; where the terrain
   stands over a sample by more than POKE_MIN (and less than POKE_MAX: a road in a gallery under the hill is left alone),
   the corners of its terrain triangle are lowered, the higher ones more, until the terrain is EPS under the face.
2. spikes: a vertex more than SPIKE m over the grey opening of the terrain (3x3: what is left of the terrain once
   every peak narrower than three vertices is cut) and over the second highest of its eight neighbours (a peak of one
   or two vertices, not a ridge) is lowered to the opening. A square with a mesh of the roads, buildings,
   walls or railway in it that its up faces do not cover whole holds its corners at the lowest point of those meshes
   (- 0.02 m): one never sees under a road's skirt, a house's plinth or a wall's foot (wall_teeth.floors).
3. roundabouts: an asphalt ring FILL_DOWN under the road from the setts out over the notches roundabouts.py cut into
   the carriageway beyond them (it removed every road face whose MIDDLE lay inside the ring; the part of such a face
   outside the setts left a triangular hole, the terrain's grass seen through it: the green teeth). The build no
   longer cuts them (roundabouts.py removes a face only when all its corners lie inside); on a built level the fill
   covers them, hidden under the road wherever the road is whole.
4. the terrain skin goes down with the terrain under it (every vertex by the change of the terrain at its x, y, its
   normals computed again round the moved vertices), the trees and plants that stood on lowered ground too.
Not idempotent in a harmful way: a second run finds nothing new to lower (the spikes are gone); it is safe to rerun.
"""
import json, os, re, time, zipfile
import numpy as np
import bng
import tilepool
from config import LEVEL_NAME, TER_X0, TER_Y0, TER_SQUARE
from wall_teeth import corners, height, forest_changes, read_items

EPS = 0.03             # m the terrain stays under an up face of a road
POKE_MIN = 0.01        # m: terrain this much over a road face is seen through it (paved_edges leaves the ground
                       # a few cm under the edges: those are not touched)
POKE_MAX = 2.5         # m: terrain higher than this over a road is a hill over a gallery, not a poke
SPIKE = 0.5            # m over the 3x3 grey opening: a spike
PASSES = 4
SUB_M = 0.25           # m between the samples on a road face
UP_NZ = 0.5
ROAD_GROUPS = ("roads/surfaces", "roads/sidewalks", "roads/islands", "roads/roundabouts")
HOLD_GROUPS = ("roads/surfaces", "roads/sidewalks", "roads/islands", "roads/roundabouts", "buildings", "walls",
               "railway", "landmarks")
SKIN = "level_objects/terrain_skin"
SKIN_MOVE = 0.005      # m: skin vertices moved less than this stay as they are
SKIN_CAP_DROP = 0.2    # m: where the terrain went down more than this ...
SKIN_CAP = 0.15        # m: ... the skin stands at most this much over the higher split of the new terrain


# ------------------------------------------------------------------ shapes, .dae or .cdae
def shape_parts(data, name):
    """[(material, world-frame corners (k, 3, 3))] of the first detail level of a shape file (positions in the
    shape's frame: add the item's position)."""
    if name.endswith(".cdae"):
        import cdae
        d = cdae.decode(data)
        mats = [m["name"] for m in d["materials"]]
        m = next((m for m in d["meshes"] if m.get("type") == 0), None)
        if m is None:
            return []
        a = cdae.mesh_arrays(m)
        V = a["verts"].astype(np.float64)
        out = []
        for st, cnt, mi in a["primitives"]:
            k = int(mi) & cdae.PRIM_MATERIAL_MASK
            I = a["indices"][st:st + cnt].reshape(-1, 3)[:, ::-1]          # the engine winds them clockwise
            out.append((mats[k] if k < len(mats) else "?", V[I]))
        return out
    import lod
    return [(mat, P) for mat, P, _, _, _ in lod.parse_geom(data.decode("utf-8"))]


def group_items(zi, lv, g):
    """TSStatics of a group and its sub groups."""
    pre = f"{lv}/main/MissionGroup/{g}/"
    out = []
    for name in zi.namelist():
        if name.startswith(pre) and name.endswith("items.level.json"):
            for o in read_items(zi, name):
                sn = o.get("shapeName", "").lstrip("/")
                if o.get("class") == "TSStatic" and sn in zi.NameToInfo and not o.get("rotationMatrix"):
                    out.append((o, sn))
    return out


def tri_samples(t, step):
    """Points every ~step m over the triangles t (k, 3, 3): (m, 3)."""
    e = np.stack([np.linalg.norm(t[:, a, :2] - t[:, b, :2], axis=1) for a, b in ((0, 1), (1, 2), (2, 0))], 1)
    k = np.clip(np.ceil(e.max(1) / step).astype(np.int64), 1, 64)
    out = []
    for kk in np.unique(k):
        i, j = np.meshgrid(np.arange(kk + 1), np.arange(kk + 1))
        m = i + j <= kk
        u, v = i[m] / kk, j[m] / kk
        tt = t[k == kk]
        out.append((tt[:, None, 0] * (1 - u - v)[None, :, None] + tt[:, None, 1] * u[None, :, None]
                    + tt[:, None, 2] * v[None, :, None]).reshape(-1, 3))
    return np.concatenate(out) if out else np.zeros((0, 3))


def up(t):
    nz = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    return nz[:, 2] / np.maximum(np.linalg.norm(nz, axis=1), 1e-12) > UP_NZ


# ------------------------------------------------------------------ 1. the ground through the asphalt
def _road_tris(zi, item, extra):
    """[(triangles, EPS, POKE_MIN)] of a road shape (its name and position); item None: the roundabout fill."""
    if item is None:
        return [(extra, FILL_EPS, -FILL_EPS)]          # under the fill: always FILL_EPS under it
    sn, pos = item
    return [(P + pos, EPS, POKE_MIN) for mat, P in shape_parts(zi.read(sn), sn)]


def placed(zi, lv, groups):
    """[(shape file, position)] of the TSStatics of the groups."""
    return [(sn, np.asarray(o.get("position", [0, 0, 0]), np.float64)) for g in groups for o, sn in group_items(zi, lv, g)]


def _part_caps(H, t, eps, pmin, worst, low):
    """poke_caps of the triangles t: the heights of the terrain over them (worst) and the caps (low); the samples."""
    n = H.shape[0]
    t = t[up(t)]
    if not len(t):
        return 0
    Q = tri_samples(t, SUB_M)
    ok = (Q[:, 0] > TER_X0) & (Q[:, 0] < TER_X0 + (n - 1) * TER_SQUARE) \
        & (Q[:, 1] > TER_Y0) & (Q[:, 1] < TER_Y0 + (n - 1) * TER_SQUARE)
    Q = Q[ok]
    seen = len(Q)
    R, C, Wt = corners(Q[:, 0], Q[:, 1], n)
    z = H[R, C]
    L = (Q[:, 2] - eps)[:, None]
    e = z - L
    hv = (Wt * e).sum(1)
    bad = (hv > eps + pmin) & (hv < POKE_MAX + eps)
    if not bad.any():
        return seen
    worst.append(hv[bad])
    R, C, Wt, e, L = R[bad], C[bad], Wt[bad], e[bad], L[bad]
    pos_ = np.where(e > 0, Wt * e, 0.0).sum(1)
    neg = np.where(e <= 0, Wt * e, 0.0).sum(1)
    s = np.clip(-neg / np.maximum(pos_, 1e-9), 0.0, 1.0)
    prop = L + s[:, None] * e
    m = e > 0
    low.append((R[m], C[m], np.broadcast_to(prop, e.shape)[m]))
    return seen


def poke_caps(zi, lv, H, stats, extra=None):
    """(n, n) caps: how high every vertex may stand so that no terrain triangle rises through a road's up face
    (extra: the triangles of the roundabout fill)."""
    ub = np.full(H.shape, np.inf)
    items = [it for it in placed(zi, lv, ROAD_GROUPS) if not it[0].endswith(FILL)]
    if extra is not None and len(extra):
        items.append(None)

    def caps(item):
        """(samples, [heights over the road], [(rows, columns, caps)]) of one shape."""
        seen, worst, low = 0, [], []
        for part in _road_tris(zi, item, extra):
            seen += _part_caps(H, *part, worst, low)
        return seen, worst, low
    seen = viol_n = 0
    worst = []
    for k, w, low in tilepool.pmap(caps, items, tilepool.level_workers(zi), chunksize=2, label="terrain over the roads"):
        seen += k
        viol_n += sum(len(v) for v in w)
        worst += w
        for r, c, z in low:
            np.minimum.at(ub, (r, c), z)
    w = np.concatenate(worst) if worst else np.zeros(0)
    stats["road_samples"] = seen
    stats["terrain_over_road_samples"] = viol_n
    for th in (0.05, 0.2, 0.5):
        stats[f"terrain_over_road_over_{th}m"] = int((w > th).sum())
    return ub


# ------------------------------------------------------------------ 2. spikes
def second_highest(H):
    """(n, n): the second highest of the eight neighbours of every vertex (edges padded)."""
    P = np.pad(H.astype(np.float32), 1, mode="edge")
    n0, n1 = H.shape
    a = np.full(H.shape, -np.inf, np.float32)          # highest
    b = np.full(H.shape, -np.inf, np.float32)          # second highest
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            if dy or dx:
                v = P[1 + dy:1 + dy + n0, 1 + dx:1 + dx + n1]
                b = np.maximum(b, np.minimum(a, v))
                a = np.maximum(a, v)
    return b


def spike_targets(H):
    """(n, n): the height a spike vertex goes down to (inf where there is no spike). A spike stands more than SPIKE
    over the 3x3 grey opening AND over the second highest of its eight neighbours: a peak of one or two vertices. A
    ridge (a wall's crown, a terrace edge, an embankment) has two neighbours along it as high as itself and stays."""
    from scipy.ndimage import grey_opening
    op = grey_opening(H.astype(np.float32), size=(3, 3)).astype(np.float64)
    tgt = np.full(H.shape, np.inf)
    m = (H - op > SPIKE) & (H - second_highest(H) > SPIKE)
    tgt[m] = op[m]
    return tgt


def floors(zi, lv, n, cand):
    """(n, n) how low every candidate vertex may go (-inf: no limit): a square with a HOLD_GROUPS face in it that their
    up faces do not cover whole holds its four corners at the lowest point of those meshes in it - 0.02 m."""
    from scipy.ndimage import binary_dilation
    SUB = 6
    near = binary_dilation(cand, np.ones((5, 5), bool))
    low = np.full(n * n, np.inf, np.float32)
    cov = np.zeros(n * n, np.uint64)

    def of_shape(item):
        """[(squares, lowest height in them, their covered SUB x SUB cells)] of one shape."""
        sn, pos = item
        out = []
        # a merged shape's position is a corner of its chunk: test its triangles, not its position
        for mat, P in shape_parts(zi.read(sn), sn):
            t = P + pos
            cc = np.floor((t.mean(1)[:, 0] - TER_X0) / TER_SQUARE).astype(np.int64)
            rr = np.floor((t.mean(1)[:, 1] - TER_Y0) / TER_SQUARE).astype(np.int64)
            ok = (rr >= 0) & (rr < n) & (cc >= 0) & (cc < n)
            ok[ok] = near[rr[ok], cc[ok]]
            t = t[ok]
            if not len(t):
                continue
            isup = up(t)
            for flag in (True, False):
                tt = t[isup == flag]
                if not len(tt):
                    continue
                Q = tri_samples(tt, TER_SQUARE / SUB / 2)
                fc = (Q[:, 0] - TER_X0) / TER_SQUARE
                fr = (Q[:, 1] - TER_Y0) / TER_SQUARE
                c0, r0 = np.floor(fc).astype(np.int64), np.floor(fr).astype(np.int64)
                ok = (r0 >= 0) & (r0 < n - 1) & (c0 >= 0) & (c0 < n - 1)
                cell = r0 * n + c0
                got = cell[ok]
                k, i = np.unique(got, return_inverse=True)
                zl = np.full(len(k), np.inf, np.float32)
                np.minimum.at(zl, i, Q[ok, 2].astype(np.float32))
                bits = np.zeros(len(k), np.uint64)
                if flag:
                    sub = (np.clip(((fr - r0) * SUB).astype(np.int64), 0, SUB - 1) * SUB
                           + np.clip(((fc - c0) * SUB).astype(np.int64), 0, SUB - 1))
                    np.bitwise_or.at(bits, i, np.left_shift(np.uint64(1), sub[ok].astype(np.uint64)))
                out.append((k, zl, bits))
        return out
    for got in tilepool.pmap(of_shape, placed(zi, lv, HOLD_GROUPS), tilepool.level_workers(zi), chunksize=2,
                             label="meshes over the spikes"):
        for k, zl, bits in got:
            low[k] = np.minimum(low[k], zl)
            cov[k] |= bits
    fl = np.full((n, n), -np.inf)
    whole = cov == np.uint64((1 << (SUB * SUB)) - 1)
    sq = np.where(np.isfinite(low) & ~whole, low.astype(np.float64) - 0.02, -np.inf)
    S = sq.reshape(n, n)[:n - 1, :n - 1]
    for a in (0, 1):
        for b in (0, 1):
            fl[a:n - 1 + a, b:n - 1 + b] = np.maximum(fl[a:n - 1 + a, b:n - 1 + b], S)
    return fl


# ------------------------------------------------------------------ 3. the skin with it
def split_max(Hn, R, C):
    """Height of the higher of the two splits of the squares of Hn at fractional vertex coordinates (steep_skin)."""
    n0, n1 = Hn.shape
    r0 = np.clip(np.floor(R).astype(np.int64), 0, n0 - 2)
    c0 = np.clip(np.floor(C).astype(np.int64), 0, n1 - 2)
    fr, fc = R - r0, C - c0
    h00, h01, h10, h11 = Hn[r0, c0], Hn[r0, c0 + 1], Hn[r0 + 1, c0], Hn[r0 + 1, c0 + 1]
    za = np.where(fc >= fr, h00 + fc * (h01 - h00) + fr * (h11 - h01), h00 + fr * (h10 - h00) + fc * (h11 - h10))
    zb = np.where(fr + fc <= 1, h00 + fc * (h01 - h00) + fr * (h10 - h00),
                  h11 + (1 - fc) * (h10 - h11) + (1 - fr) * (h01 - h11))
    return np.maximum(za, zb)


def _normals(V, T, sign):
    """Area-weighted vertex normals of positions V over triangles T, welded by position (mm)."""
    fn = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]) * sign
    key = np.round(V * 1000).astype(np.int64)
    _, vid = np.unique(key, axis=0, return_inverse=True)
    vid = vid.ravel()
    acc = np.zeros((vid.max() + 1, 3))
    for j in range(3):
        np.add.at(acc, vid[T[:, j]], fn)
    N = acc[vid]
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)


def skin_cdae(data, pos, move):
    """The .cdae bytes with every mesh's vertices moved (move(x, y, z) -> new z; None: nothing moved); count."""
    import cdae
    d = cdae.decode(data)
    out = bytearray(data)
    moved = 0
    for m in d["meshes"]:
        if m.get("type") != 0:
            continue
        a = cdae.mesh_arrays(m)
        V = a["verts"].astype(np.float64)
        if not len(V):
            continue
        dz = move(V[:, 0] + pos[0], V[:, 1] + pos[1], V[:, 2] + pos[2]) - pos[2] - V[:, 2]
        mv = np.abs(dz) > SKIN_MOVE
        if not mv.any():
            continue
        moved += int(mv.sum())
        V2 = V.copy()
        V2[mv, 2] += dz[mv]
        old = m["verts"][2]
        new = V2.astype("<f4").tobytes()
        i = data.find(old)
        assert i >= 0 and data.find(old, i + 1) < 0, "vertex block not unique"
        out[i:i + len(old)] = new
        n_, size, nb = m["norms"]
        if n_ == len(V):
            T = a["indices"].reshape(-1, 3)
            touch = mv[T].any(1)
            vv = np.zeros(len(V), bool)
            vv[T[touch].ravel()] = True
            N = a["norms"].astype(np.float64).copy()
            Nn = _normals(V2, T, -1.0)                       # clockwise triangles
            N[vv] = Nn[vv]
            j = data.find(nb)
            assert j >= 0 and data.find(nb, j + 1) < 0, "normal block not unique"
            out[j:j + len(nb)] = N.astype("<f4").tobytes()
    return (bytes(out) if moved else None), moved


_FA = re.compile(r'(<float_array id="([\w.-]+)-pa" count="\d+">)([^<]*)(</float_array>)')


def skin_dae(data, pos, move):
    """The .dae bytes with every geometry's positions moved by dz_at (normals computed again round them)."""
    import lod
    s = data.decode("utf-8")
    moved = 0
    moved_at = []
    pieces, last = [], 0
    for m in _FA.finditer(s):
        V = np.fromstring(m.group(3), np.float64, sep=" ").reshape(-1, 3)
        dz = move(V[:, 0] + pos[0], V[:, 1] + pos[1], V[:, 2] + pos[2]) - pos[2] - V[:, 2]
        mv = np.abs(dz) > SKIN_MOVE
        if not mv.any():
            continue
        moved += int(mv.sum())
        V[mv, 2] += dz[mv]
        moved_at.append(V[mv, :2] + pos[:2])
        pieces.append(s[last:m.start(3)])
        pieces.append(bng.fmt(V, 3))
        last = m.end(3)
    if not moved:
        return None, 0
    pieces.append(s[last:])
    s = "".join(pieces)
    # the normals round the moved corners again, per geometry
    for m in re.finditer(r'<geometry id="([\w.-]+)"', s):
        gid = m.group(1)
        try:
            b = lod._geom_block(s, gid)
        except Exception:
            continue
        V = lod._arr(b, f"{gid}-pa").reshape(-1, 3)
        N = lod._arr(b, f"{gid}-na").reshape(-1, 3).copy()
        idx_all = []
        for t in re.finditer(r'<triangles material="[^"]*" count="\d+">(.*?)<p>([^<]*)</p></triangles>', b, re.S):
            nin = t.group(1).count("<input")
            idx_all.append(np.fromstring(t.group(2), np.int64, sep=" ").reshape(-1, nin)[:, :2])
        if not idx_all:
            continue
        idx = np.concatenate(idx_all)
        T = idx[:, 0].reshape(-1, 3)
        from scipy.spatial import cKDTree
        mxy = np.concatenate(moved_at)
        dd, _ = cKDTree(mxy).query(V[:, :2] + pos[:2], distance_upper_bound=0.002)
        mv = np.isfinite(dd)
        if not mv.any():
            continue
        touch = mv[T].any(1)
        Nn = _normals(V, T, 1.0)
        ni = idx[:, 1].reshape(-1, 3)[touch].ravel()
        vi = T[touch].ravel()
        N[ni] = Nn[vi]
        old = re.search(r'<float_array id="%s-na" count="\d+">[^<]*</float_array>' % re.escape(gid), s)
        txt = bng.fmt(N, 3)
        s = s[:old.start()] + f'<float_array id="{gid}-na" count="{N.size}">{txt}</float_array>' + s[old.end():]
    return s.encode("utf-8"), moved


def skin_changes(zi, lv, H0, H1, stats):
    D = H1 - H0
    rows, cols = np.nonzero(D < -SKIN_MOVE)
    out = {}
    stats["skin_vertices_moved"] = 0
    if not len(rows):
        return out
    box = (TER_X0 + (cols.min() - 1) * TER_SQUARE, TER_Y0 + (rows.min() - 1) * TER_SQUARE,
           TER_X0 + (cols.max() + 1) * TER_SQUARE, TER_Y0 + (rows.max() + 1) * TER_SQUARE)
    ch = np.zeros(D.shape, bool)
    ch[rows, cols] = True
    from scipy.ndimage import binary_dilation
    ch = binary_dilation(ch, np.ones((3, 3), bool))

    big = binary_dilation(D < -SKIN_CAP_DROP, np.ones((3, 3), bool))

    def move(x, y, z):
        """New z: down with the terrain under it, and where the terrain went down a lot, no more than SKIN_CAP over
        its new higher split (the skin's bump was rounder and wider than the terrain's spike)."""
        out_ = z.copy()
        c = np.round((x - TER_X0) / TER_SQUARE).astype(np.int64)
        r = np.round((y - TER_Y0) / TER_SQUARE).astype(np.int64)
        ok = (r >= 0) & (r < D.shape[0]) & (c >= 0) & (c < D.shape[1])
        ok[ok] = ch[r[ok], c[ok]]
        if ok.any():
            out_[ok] = z[ok] + height(D, x[ok], y[ok])
            b = ok.copy()
            b[ok] = big[r[ok], c[ok]]
            if b.any():
                cap = split_max(H1, (y[b] - TER_Y0) / TER_SQUARE, (x[b] - TER_X0) / TER_SQUARE) + SKIN_CAP
                out_[b] = np.minimum(out_[b], cap)
        return out_
    items = list(dict(reversed(placed(zi, lv, (SKIN,)))).items())[::-1]          # every file once

    def moved_file(item):
        sn, pos = item
        return (skin_cdae if sn.endswith(".cdae") else skin_dae)(zi.read(sn), pos, move)
    for (sn, _), (new, k) in zip(items, tilepool.pmap(moved_file, items, tilepool.level_workers(zi), chunksize=2,
                                                      label="skin with the terrain")):
        if new is not None:
            out[sn] = new
            stats["skin_vertices_moved"] += k
    stats["skin_files"] = len(out)
    return out


# ------------------------------------------------------------------ 4. the notches round the roundabouts
FILL = "art/shapes/roads/roundabout_fill.dae"
FILL_RES = 0.1         # m, raster of the road tops round a ring
FILL_OUT = 2.0         # m beyond the setts where a notch is looked for
FILL_DOWN = 0.015      # m the fill lies under the asphalt round it
FILL_EPS = 0.06        # m the terrain is kept under the fill


def rings(zi, lv):
    """[(middle xy, outer radius R)] of the roundabouts of roundabouts.py (its setts and kerb vertices)."""
    from scipy.sparse.csgraph import connected_components
    from scipy.sparse import coo_matrix
    from scipy.spatial import cKDTree
    V = []
    for o, sn in group_items(zi, lv, "roads/roundabouts"):
        if os.path.basename(sn).startswith("roundabouts."):
            pos = np.asarray(o.get("position", [0, 0, 0]), np.float64)
            V += [P.reshape(-1, 3) + pos for mat, P in shape_parts(zi.read(sn), sn)
                  if mat in ("mp_island_top", "mp_island_kerb")]
    if not V:
        return []
    V = np.concatenate(V)
    pr = cKDTree(V[:, :2]).query_pairs(2.0, output_type="ndarray")
    k, lab = connected_components(coo_matrix((np.ones(len(pr)), (pr[:, 0], pr[:, 1])), shape=(len(V), len(V))),
                                  directed=False)
    out = []
    for i in range(k):
        P = V[lab == i, :2]
        mid = (P.min(0) + P.max(0)) / 2
        out.append((mid, float(np.hypot(*(P - mid).T).max())))
    return out


def raster_top(tris, x0, y0, nx, ny, res):
    """Highest up face over every cell (-inf where none)."""
    top = np.full((ny, nx), -np.inf)
    for tr in tris:
        a, b, c = tr
        i0, i1 = max(int((min(a[0], b[0], c[0]) - x0) / res), 0), min(int((max(a[0], b[0], c[0]) - x0) / res) + 2, nx)
        j0, j1 = max(int((min(a[1], b[1], c[1]) - y0) / res), 0), min(int((max(a[1], b[1], c[1]) - y0) / res) + 2, ny)
        if i0 >= i1 or j0 >= j1:
            continue
        px, py = np.meshgrid(x0 + (np.arange(i0, i1) + 0.5) * res, y0 + (np.arange(j0, j1) + 0.5) * res)
        v0, v1 = b - a, c - a
        d = v0[0] * v1[1] - v0[1] * v1[0]
        if abs(d) < 1e-12:
            continue
        u = ((px - a[0]) * v1[1] - (py - a[1]) * v1[0]) / d
        v = (v0[0] * (py - a[1]) - v0[1] * (px - a[0])) / d
        ins = (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6)
        z = a[2] + u * v0[2] + v * v1[2]
        sub = top[j0:j1, i0:i1]
        m = ins & (z > sub)
        sub[m] = z[m]
    return top


def ring_fill(zi, lv, stats):
    """(DAE bytes or None, notched rings): an asphalt ring just under the road round every roundabout whose
    carriageway has notches beyond the setts (the road faces roundabouts.py removed for their middle reached past
    them: the terrain showed through as green teeth). Where the road is whole the fill lies hidden under it."""
    from scipy.spatial import cKDTree
    rs = rings(zi, lv)
    stats["roundabouts"] = len(rs)
    stats["roundabouts_notched"] = 0
    if not rs:
        return None, None
    tree = cKDTree(np.array([m for m, _ in rs]))
    near = [[] for _ in rs]
    for g in ROAD_GROUPS:
        for o, sn in group_items(zi, lv, g):
            if sn.endswith(FILL):
                continue
            pos = np.asarray(o.get("position", [0, 0, 0]), np.float64)
            for mat, P in shape_parts(zi.read(sn), sn):
                t = P + pos
                t = t[up(t)]
                if not len(t):
                    continue
                d, i = tree.query(t.mean(1)[:, :2])
                for k in np.unique(i[d < 25.0]):
                    sel = (i == k) & (d < rs[k][1] + FILL_OUT + 4.0)
                    if sel.any():
                        near[k].append(t[sel])
    mb = bng.MeshBuilder()
    fill_tris = []
    A = np.linspace(0, 2 * np.pi, 73)[:-1]
    for (mid, R), tl in zip(rs, near):
        if not tl:
            continue
        ext = R + FILL_OUT + 2.0
        x0, y0 = mid[0] - ext, mid[1] - ext
        nx = ny = int(2 * ext / FILL_RES)
        top = raster_top(np.concatenate(tl), x0, y0, nx, ny, FILL_RES)
        X, Y = np.meshgrid(x0 + (np.arange(nx) + 0.5) * FILL_RES, y0 + (np.arange(ny) + 0.5) * FILL_RES)
        r = np.hypot(X - mid[0], Y - mid[1])
        band = (r > R - 0.1) & (r < R + FILL_OUT)
        hole = band & ~np.isfinite(top)
        outer = (r > R + 0.5) & (r < R + 1.5)
        if not hole.any() or (~np.isfinite(top[outer])).mean() > 0.5:      # whole, or no carriageway round it
            continue
        rf = min(float(np.percentile(r[hole], 99)) + 0.15, R + FILL_OUT)
        ang = np.arctan2(Y - mid[1], X - mid[0])
        sec = np.floor((ang + np.pi) / (2 * np.pi) * 72).astype(np.int64) % 72
        ring_ = (r > rf) & (r < rf + 1.0) & np.isfinite(top)
        zs = np.full(72, np.nan)
        for k in range(72):
            m = ring_ & (sec == k)
            if m.any():
                zs[k] = top[m].min()
        if np.isnan(zs).all():
            continue
        good = ~np.isnan(zs)
        idx = np.arange(72)
        zs = np.interp(idx, np.r_[idx[good] - 72, idx[good], idx[good] + 72], np.r_[zs[good], zs[good], zs[good]])
        a = A
        cen = -np.pi + (np.arange(72) + 0.5) / 72 * 2 * np.pi        # middles of the sectors
        z = np.interp(np.angle(np.exp(1j * a)), cen, zs, period=2 * np.pi) - FILL_DOWN
        ri = max(R - 0.3, 0.5)
        inn = np.c_[mid[0] + ri * np.cos(a), mid[1] + ri * np.sin(a), z]
        out = np.c_[mid[0] + rf * np.cos(a), mid[1] + rf * np.sin(a), z]
        i2, o2 = np.roll(inn, -1, 0), np.roll(out, -1, 0)
        T = np.concatenate([np.stack([inn, out, o2], 1), np.stack([inn, o2, i2], 1)])
        V = T.reshape(-1, 3)
        mb.add("mp_road_asphalt", V, uvs=V[:, :2] / 4.0, normals=np.tile([0.0, 0.0, 1.0], (len(V), 1)))
        fill_tris.append(T)
        stats["roundabouts_notched"] += 1
        stats.setdefault("notched", []).append({"x": round(float(mid[0]), 1), "y": round(float(mid[1]), 1),
                                                 "R": round(R, 2), "fill_to": round(rf, 2),
                                                 "hole_m2": round(float(hole.sum()) * FILL_RES ** 2, 2)})
    if mb.empty():
        return None, None
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        p = os.path.join(tmp, "f.dae")
        mb.write_dae(p, name="roundabout_fill", origin=(0, 0, 0))
        return open(p, "rb").read(), np.concatenate(fill_tris)


# ------------------------------------------------------------------ the step
def terrain_spikes_step(root, report=None):
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    blk = next(o for o in read_items(zi, f"{lv}/main/MissionGroup/level_objects/terrain/items.level.json")
               if o.get("class") == "TerrainBlock")
    Z0, MAXH = float(blk["position"][2]), float(blk["maxHeight"])
    ter_name = f"{lv}/theTerrain.ter"
    data = zi.read(ter_name)
    n = int(np.frombuffer(data[1:5], "<u4")[0])
    q = np.frombuffer(data, "<u2", n * n, 5).reshape(n, n)
    H = Z0 + q.astype(np.float64) / 65535.0 * MAXH
    stats = {}
    from scipy.ndimage import grey_opening
    peak = np.minimum(H - grey_opening(H.astype(np.float32), size=(3, 3)), H - second_highest(H))
    for th in (0.5, 1.0, 2.0):
        stats[f"spikes_over_{th}m_before"] = int((peak > th).sum())
    del peak
    fill, fill_tris = ring_fill(zi, lv, stats)
    print("terrain_spikes: %d of %d roundabouts with notches filled" % (stats["roundabouts_notched"],
                                                                       stats["roundabouts"]), flush=True)
    ub = poke_caps(zi, lv, H, stats, fill_tris)
    print("terrain_spikes: road faces read (%.0f s) %s" % (time.time() - t0, stats), flush=True)
    tgt = spike_targets(H)
    cand = np.isfinite(tgt)
    from scipy.ndimage import binary_dilation
    fl = floors(zi, lv, n, binary_dilation(cand, np.ones((5, 5), bool)))
    print("terrain_spikes: meshes over the spikes read (%.0f s)" % (time.time() - t0), flush=True)
    stats["spike_vertices_held"] = int((cand & (fl >= H)).sum())
    new = H.copy()
    # a spire of three or more vertices shows its next vertex once the top is cut: again, PASSES times at most
    for k in range(PASSES):
        lowered = cand & (np.maximum(tgt, fl) < new)
        if not lowered.any():
            break
        new = np.where(lowered, np.maximum(tgt, fl), new)
        stats[f"spike_vertices_pass{k + 1}"] = int(lowered.sum())
        tgt = spike_targets(new)
        cand = np.isfinite(tgt)
    del tgt, fl
    new = np.minimum(new, np.maximum(ub, H - POKE_MAX))
    del ub
    nq = q.copy()
    ch = new < H - 1e-4
    nq[ch] = np.clip(np.floor((new[ch] - Z0) / MAXH * 65535.0), 0, 65535).astype("<u2")
    Hq = Z0 + nq.astype(np.float64) / 65535.0 * MAXH
    dz = (H - Hq)[ch]
    stats["vertices_lowered"] = int(ch.sum())
    stats["drop_m_p50_p90_max"] = [round(float(np.percentile(dz, 50)), 3), round(float(np.percentile(dz, 90)), 3),
                                   round(float(dz.max()), 2)] if len(dz) else [0, 0, 0]
    peak = np.minimum(Hq - grey_opening(Hq.astype(np.float32), size=(3, 3)), Hq - second_highest(Hq))
    for th in (0.5, 1.0, 2.0):
        stats[f"spikes_over_{th}m_after"] = int((peak > th).sum())
    del peak
    print("terrain_spikes: %s (%.0f s)" % (stats, time.time() - t0), flush=True)
    new_ter = data[:5] + nq.astype("<u2").tobytes() + data[5 + 2 * n * n:]
    assert len(new_ter) == len(data)
    skin = skin_changes(zi, lv, H, Hq, stats)
    files = {}
    if fill is not None:
        files[f"{lv}/{FILL}"] = fill
        it = f"{lv}/main/MissionGroup/roads/roundabouts/items.level.json"
        rows = [r for r in read_items(zi, it) if not r.get("shapeName", "").endswith(FILL)]
        ob = bng.tsstatic(f"/{lv}/{FILL}", (0, 0, 0), collision=False)
        ob["__parent"] = "roundabouts"
        rows.append(ob)
        files[it] = ("\n".join(json.dumps(r, separators=(",", ":")) for r in rows) + "\n").encode()
    forest, moved = forest_changes(zi, lv, H, Hq)
    stats["forest_items_lowered"] = moved
    print("terrain_spikes: skin %d vertices in %d files, %d forest items (%.0f s)"
          % (stats["skin_vertices_moved"], stats["skin_files"], moved, time.time() - t0), flush=True)
    with zi.writer() as zo:
        now = time.localtime()[:6]
        for i in zi.infolist():
            nm = i.filename
            if nm == ter_name or nm in skin:
                ni = zipfile.ZipInfo(nm, now)        # a new date: the game converts them again
                ni.compress_type, ni.external_attr = i.compress_type, i.external_attr
                zo.writestr(ni, new_ter if nm == ter_name else skin[nm])
            elif nm in forest:
                zo.writestr(i, forest[nm], compress_type=i.compress_type)
            elif nm in files:
                continue
            else:
                zo.keep(i)
        for nm, b in sorted(files.items()):
            zo.writestr(nm, b)
    stats["seconds"] = round(time.time() - t0)
    print("terrain_spikes: written in %.0f s" % (time.time() - t0), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(stats, open(report, "w"), indent=1)
    return stats


if __name__ == "__main__":
    import sys
    terrain_spikes_step(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
