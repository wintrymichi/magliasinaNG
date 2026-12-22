"""Building atlases packed anew: the used islands move together into smaller sheets, the uvs follow (v3.5).

perf_textures cuts the blank end of an atlas; where the used islands lie scattered over the whole square (a dozen
buildings with 2 x 4096x4096 px, 20-40 % used) nothing could be cut. This step moves the islands. Lossless: no picture
is resized, every texel is a copy, only uvs, picture sizes and picture names change.

For every family of pictures (perf_textures.families: pictures with all the materials that read them):
- ISLANDS: the uv boxes of all triangles of all detail levels, whole tiles taken out; boxes that touch are one island.
- PAGES: a family may become several sheets, one for a group of its materials. This is most of the gain: the opaque
  materials need no opacity map, so only the few cut-out ones keep one, on a small sheet. The materials stay as many as
  they were; each page holds only the maps its materials name. Where the islands of one page do not fill a power of two
  they may go to two smaller sheets; a material with islands on both becomes two materials, <name> and <name>_p2 (one
  more draw call for that shape), only when that saves SPLIT_MB, never for a translucent one or one in more than
  SPLIT_SHAPES shapes (the house models). The first page with a map keeps the old file name, the others are called
  <stem>_p2, _p3...
- PADDING: an island is copied with its ORIGINAL surroundings, at least PAD px on each side and grown to a grid of PAD
  px (over the edge of the sheet as the game repeats it), and moved by whole multiples of PAD px. With PAD = 64 = 2^6
  the mipmaps 0 to 6 read exactly the texels they read before (BORDER of perf_textures: the same 64 px, 0 to 6), and
  the 4x4 blocks of the compressed picture hold the same texels. Mipmap 7 (1 texel = 128 px) mixes an island with other
  neighbours than before. It comes in where a pixel of the screen covers more than 64 texels, 64 * 1000 / (px per m)
  metres away at 1000 px for 1 m at 1 m: 320 m for 200 px/m, 160 m for 400 px/m, where 1 m is 3 to 6 px wide. The rest
  of a sheet, never read nearer than that, has the mean colour of the old picture.
- SHEETS have power-of-two sides (POW2). Multiples of 64 would be smaller still, but how the game converts such large
  pictures to DDS was never tried.
- A vertex whose triangles go to different places is doubled (same position, normal, tangent, colour). Positions,
  normals, tangents, colours and triangles are the same (their order changes only in a material that became two); the
  uvs are moved and scaled by positive factors only, so the stored tangents stay right.
- An opacity map saved as RGB(A) with three equal channels and no alpha becomes single channel.

Hands off (reason in the report): all that perf_textures leaves alone (named in decals, ground cover, .dae...; maps of
different sizes; detail maps; pictures of the game), a triangle that spans more than a whole tile, a second uv set, and
a family that would gain less than GAIN_MPX or GAIN of its pixels. Pictures under MIN_SIDE of perf_textures (the 512 px
one of perf_far too) are not looked at.

Order: right after perf_textures, so after every step that makes shapes or reads colours by uv (perf_edges, perf_models,
perf_far), and before perf_settings, perf_forest and perf_stream (which cuts the shapes up). New files are all written
beside the old ones first and then renamed together. Idempotent: art/perf_atlas.json marks a level that had it.
Alone: python perf_atlas.py LEVELROOT [REPORT.json]
"""
import collections, copy, glob, io, itertools, json, os, sys, time, uuid
import numpy as np
from PIL import Image
from scipy import ndimage
import cdae
import perf_textures as pt
from config import LEVEL_NAME

Image.MAX_IMAGE_PIXELS = None
MARK = "art/perf_atlas.json"
PAD = 64                     # px: padding, grid and step of the moves, a power of two
POW2 = True                  # sheet sides are powers of two (False: multiples of PAD)
MAX_SIDE = 4096              # px
MAX_PAGES = 4                # sheets of one family
SPLIT_MB = 1.0               # MB (estimated) that one more material must save
SPLIT_SHAPES = 20            # a material in more shapes stays one: each would cost a draw call
GAIN, GAIN_MPX = 0.2, 0.5    # smaller gains are not worth a change
UV_ERR = 0.01                # px: what the rounding of the new uvs to float32 may move them
VERT_VECTORS = ("verts", "tverts", "colors", "norms", "encodedNorms", "tangents")


# --- uv boxes -------------------------------------------------------------------------
def boxes(t, wh):
    """Triangles of uvs (n, 3, 2) -> (corners in px without whole tiles, the tiles taken out, integer px boxes)."""
    wh = np.asarray(wh, np.float64)
    t = t.astype(np.float64)
    tile = np.floor(t.min(1) + pt.EPS / wh)
    p = (t - tile[:, None]) * wh
    return p, tile, np.concatenate([np.floor(p.min(1) + 0.01), np.ceil(p.max(1) - 0.01)], 1).astype(np.int64)


def keys(b):
    """One number per box (x0, y0, x1, y1), each from -1 to 16382."""
    b = b + 1
    return ((b[:, 0] << 14 | b[:, 1]) << 14 | b[:, 2]) << 14 | b[:, 3]


def unkeys(k):
    k = np.asarray(k, np.int64)
    return np.stack([k >> 42, k >> 28 & 16383, k >> 14 & 16383, k & 16383], 1) - 1


def scan(d, by):
    """Adds the uv boxes of a shape to its families. Returns True when it draws one of them."""
    hit = set()
    for m in d["meshes"]:
        if m["type"] != 0:
            continue
        P = [(by.get(name), name, ix, tv) for name, ix, tv in pt.prims(d, m) if len(ix)]
        if not any(P_[0] for P_ in P):
            continue
        nv = m["verts"][0]
        hit |= {name for f, name, _, _ in P if f}
        first, places = {}, 0
        for f, name, ix, tv in P:
            places += len(np.unique(ix))
            if not f or f["why"]:
                continue
            if m["tverts"][0] != nv or m["tverts2"][0] or len(ix) % 3 or m["numFrames"] != 1:
                f["why"] = "a second uv set, no uv or an animated mesh"
                continue
            t = tv[ix].reshape(-1, 3, 2)
            if not np.isfinite(t).all():
                f["why"] = "a uv that is not a number"
                continue
            p, tile, b = boxes(t, f["size"])
            if ((p.max(1) - p.min(1)) > np.asarray(f["size"]) + 0.5).any():
                f["why"] = "tiles: " + name
                continue
            f["triangles"] += len(t)
            f["boxes"][name].update(np.unique(keys(b)).tolist())
            places += len(np.unique(np.c_[ix, np.repeat(tile, 3, 0)], axis=0)) - len(np.unique(ix))
            for v in np.unique(ix).tolist() if len(f["materials"]) > 1 else ():
                if first.setdefault(v, name) != name:
                    f["joined"].add((first[v], name))
        if places > cdae.MAX_MESH_VERTS:                        # could not double the vertices that must part
            for f, *_ in P:
                if f:
                    f["why"] = f["why"] or "a mesh with too many vertices"
    for name in hit:
        by[name]["used"][name] += 1
    return bool(hit)


# --- packing --------------------------------------------------------------------------
def islands(K, size):
    """The box keys K -> (rectangles in cells of PAD px [x, y, w, h], number of the rectangle of each key)."""
    b = unkeys(K) + 1                                           # -1 (a uv just under the edge) becomes 0
    W, H = b[:, 2].max() + 2, b[:, 3].max() + 2
    m = np.zeros((H, W), np.int32)
    for y, x, s in ((1, 0, 1), (1, 2, -1), (3, 0, -1), (3, 2, 1)):
        np.add.at(m, (b[:, y] + (y == 3), b[:, x] + (x == 2)), s)
    np.cumsum(m, 0, out=m)
    np.cumsum(m, 1, out=m)
    lab, n = ndimage.label(m > 0, np.ones((3, 3)))
    of = lab[b[:, 1], b[:, 0]] - 1
    R = [(s[1].start - 1, s[0].start - 1, s[1].stop - 2, s[0].stop - 2) for s in ndimage.find_objects(lab)]
    R = [((x0 - PAD) // PAD, (y0 - PAD) // PAD, -(-(x1 + PAD) // PAD), -(-(y1 + PAD) // PAD)) for x0, y0, x1, y1 in R]
    group = {i: [i] for i in range(n)}
    R = dict(enumerate(R))
    area = lambda r: (r[2] - r[0]) * (r[3] - r[1])
    join = lambda a, b: (min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]))
    while len(R) > 1:                                           # neighbours that share their padding stay together
        g, i, j = max((area(R[i]) + area(R[j]) - area(join(R[i], R[j])), -i, -j)
                      for i, j in itertools.combinations(R, 2))
        if g < 0:
            break
        R[-i] = join(R[-i], R.pop(-j))
        group[-i] += group.pop(-j)
    num = np.zeros(n, np.int64)
    out = []
    for i, r in R.items():
        num[group[i]] = len(out)
        out.append((r[0], r[1], r[2] - r[0], r[3] - r[1]))
    return out, num[of]


def place(R, bins, order):
    """Places [(bin, x, y)] of the rectangles [(w, h)] in the sheets bins [(W, H)] (maximal free rectangles, the first
    sheet with room, lowest first), or None."""
    free, out = [[(0, 0, W, H)] for W, H in bins], [None] * len(R)
    for k in order:
        w, h = R[k]
        for n, fr in enumerate(free):
            c = [(y + h, x, y) for x, y, a, b in fr if w <= a and h <= b]
            if c:
                break
        else:
            return None
        _, x, y = min(c)
        out[k] = (n, x, y)
        new = set()
        for fx, fy, a, b in fr:
            if x >= fx + a or x + w <= fx or y >= fy + b or y + h <= fy:
                new.add((fx, fy, a, b))
                continue
            if x > fx:
                new.add((fx, fy, x - fx, b))
            if x + w < fx + a:
                new.add((x + w, fy, fx + a - x - w, b))
            if y > fy:
                new.add((fx, fy, a, y - fy))
            if y + h < fy + b:
                new.add((fx, y + h, a, fy + b - y - h))
        fr = []
        for r in sorted(new, key=lambda r: (-r[2] * r[3], r)):
            if not any(q[0] <= r[0] and q[1] <= r[1] and q[0] + q[2] >= r[0] + r[2] and q[1] + q[3] >= r[1] + r[3]
                       for q in fr):
                fr.append(r)
        free[n] = fr
    return out


def sheets():
    """The allowed sheets (W, H) in cells, smallest first."""
    side = [s for s in range(1, MAX_SIDE // PAD + 1) if not POW2 or not s & (s - 1)]
    return sorted(((a, b) for a in side for b in side), key=lambda q: (q[0] * q[1], abs(q[0] - q[1]), q))


def orders(R):
    return list(dict.fromkeys(tuple(sorted(range(len(R)), key=key)) for key in (
        lambda k: (-R[k][1], -R[k][0], k), lambda k: (-R[k][0], -R[k][1], k), lambda k: (-R[k][0] * R[k][1], k),
        lambda k: (-max(R[k]), -min(R[k]), k))))


def pack(R):
    """The smallest sheet for the rectangles [(w, h)] in cells -> (W, H, places), or None."""
    mw, mh, need = max(r[0] for r in R), max(r[1] for r in R), sum(w * h for w, h in R)
    for W, H in sheets():
        for o in orders(R) if W >= mw and H >= mh and W * H >= need else ():
            P = place(R, [(W, H)], o)
            if P:
                return W, H, [q[1:] for q in P]
    return None


def pack2(R, limit):
    """Two sheets of less than limit cells together -> (sheets, places), or None."""
    S, need = sheets(), sum(w * h for w, h in R)
    fits = lambda q, r: q[0] >= r[0] and q[1] >= r[1]
    pairs = [(a, b) for a in S for b in S
             if a[0] * a[1] >= b[0] * b[1] and need <= a[0] * a[1] + b[0] * b[1] < limit]
    for A, B in sorted(pairs, key=lambda q: (sum(w * h for w, h in q), q[1][0] * q[1][1], q)):
        for o in orders(R) if all(fits(A, r) or fits(B, r) for r in R) else ():
            P = place(R, [A, B], o)
            if P and len({q[0] for q in P}) == 2:
                return (A, B), P
    return None


def plan(f, refs, weight, whole=()):
    """The best split of a family into pages: [{materials, keys, rects, of, W, H, places}], or None. refs: {material:
    its pictures}, weight: {picture: bytes per px}. whole: the materials that must not become two."""
    root = {k: k for k in f["materials"]}

    def top(k):
        while root[k] != k:
            k = root[k]
        return k
    for a, b in f["joined"]:                                    # materials with common vertices stay on one page
        root[top(a)] = top(b)
    C = collections.defaultdict(list)
    for k in f["materials"]:
        C[top(k)].append(k)
    C = [tuple(c) for c in C.values()]
    memo = {}

    def page(cs):
        cs = frozenset(cs)
        if cs not in memo:
            mats = sorted(k for c in cs for k in c)
            K = np.array(sorted(set().union(*(f["boxes"].get(k, ()) for k in mats))), np.int64)
            pics = {r for k in mats for r in refs[k]}
            memo[cs] = (float("inf"), None)
            if not len(K):                                      # no triangle reads them: the smallest sheet
                memo[cs] = (4e-3 * len(pics), dict(materials=mats, keys=K, rects=[], of=K, W=2, H=2, places=[]))
            else:
                R, of = islands(K, f["size"])
                p = pack([r[2:] for r in R])
                if p:
                    memo[cs] = (p[0] * p[1] * PAD * PAD * sum(weight[r] for r in pics) / 1e6,
                                dict(materials=mats, keys=K, rects=R, of=of, W=p[0], H=p[1], places=p[2]))
        return memo[cs][0]
    cost = lambda S: sum(page(p) for p in S)
    by_maps = collections.defaultdict(list)
    for c in C:
        by_maps[frozenset(r for k in c for r in refs[k])].append(c)
    starts = [[frozenset(C)], [frozenset(p) for p in by_maps.values()]]
    best = min(starts, key=cost)
    S, best = best, cost(best)
    while True:                                                 # move one group of materials, or join two pages
        T = [[p for p in S if p not in (a, b)] + [a | b] for a, b in itertools.combinations(S, 2)]
        for a in S:
            for c in a if len(a) > 1 else ():
                rest = [p for p in S if p != a]
                T.append(rest + [a - {c}, frozenset([c])])
                T += [[p for p in rest if p != b] + [a - {c}, b | {c}] for b in rest]
        T = [t for t in T if len(t) <= max(MAX_PAGES, len(S) - 1)]
        c, i = min(((cost(t), i) for i, t in enumerate(T)), default=(float("inf"), 0))
        if c >= best * 0.99:
            break
        S, best = T[i], c
    out = []
    for S in starts + [S]:
        if cost(S) < float("inf"):
            P = [memo[p][1] for p in sorted(S, key=lambda p: min(p))]
            while len(P) < MAX_PAGES:                           # a page as two smaller sheets
                T = [(i, q) for i, p in enumerate(P) for q in [halves(f, p, refs, weight, whole)] if q]
                if not T:
                    break
                i, q = max(T, key=lambda t: t[1][0])
                P[i:i + 1] = q[1]
            more = sum(len(p["materials"]) for p in P)
            out.append((sum(size(p, refs, weight) for p in P) + SPLIT_MB * 0.75 * more, P))
    return min(out, key=lambda o: o[0])[1] if out else None


def size(pg, refs, weight):
    """Bytes (without mipmaps, in millions) of the maps of a page."""
    return pg["W"] * pg["H"] * PAD * PAD * sum(weight[r] for r in {r for k in pg["materials"] for r in refs[k]}) / 1e6


def halves(f, pg, refs, weight, whole):
    """(gain, [page, page]) of a page laid out on two smaller sheets, or None."""
    if len(pg["rects"]) < 2 or not POW2:
        return None
    r = pack2([q[2:] for q in pg["rects"]], pg["W"] * pg["H"])
    if not r:
        return None
    out = []
    for n, (W, H) in enumerate(r[0]):
        mine = [i for i, q in enumerate(r[1]) if q[0] == n]
        num = np.full(len(pg["rects"]), -1)
        num[mine] = np.arange(len(mine))
        ok = num[pg["of"]] >= 0
        K = set(pg["keys"][ok].tolist())
        out.append(dict(materials=[k for k in pg["materials"] if f["boxes"].get(k, set()) & K or
                                   n == 0 and not f["boxes"].get(k)],
                        keys=pg["keys"][ok], of=num[pg["of"]][ok], rects=[pg["rects"][i] for i in mine], W=W, H=H,
                        places=[r[1][i][1:] for i in mine]))
    both = set(out[0]["materials"]) & set(out[1]["materials"])
    gain = size(pg, refs, weight) - sum(size(p, refs, weight) for p in out) - SPLIT_MB * 0.75 * len(both)
    return (gain, out) if gain > 0 and not both & set(whole) else None


# --- writing --------------------------------------------------------------------------
def sheet(A, pg):
    """The page of the picture A (array): the rectangles copied, the rest in the mean colour of the old picture."""
    mean = np.round(A.reshape(A.shape[0] * A.shape[1], -1).mean(0)).astype(A.dtype)
    out = np.empty((pg["H"] * PAD, pg["W"] * PAD) + A.shape[2:], A.dtype)
    out[:] = mean if A.ndim == 3 else mean[0]
    for (x, y, w, h), (px, py) in zip(pg["rects"], pg["places"]):
        s = A[np.arange(y * PAD, (y + h) * PAD) % A.shape[0]][:, np.arange(x * PAD, (x + w) * PAD) % A.shape[1]]
        out[py * PAD:(py + h) * PAD, px * PAD:(px + w) * PAD] = s
    return out


def single(im):
    """An opacity map with three equal channels and no alpha as a single channel one."""
    if im.mode == "RGBA" and im.getextrema()[3] == (255, 255) or im.mode == "RGB":
        A = np.asarray(im)
        if (A[..., 0] == A[..., 1]).all() and (A[..., 0] == A[..., 2]).all():
            return Image.fromarray(A[..., 0].copy())
    return im


def table(f, name, pgs, names):
    """What move() needs of a material: every box key with its page, its shift in px, the pages' sizes and names."""
    K, page, shift = [], [], []
    for n, pg in enumerate(pgs):
        # another material may read the same box on a page of its own
        ok = np.isin(pg["keys"], np.array(sorted(f["boxes"].get(name, ())) if n in names else [], np.int64))
        K.append(pg["keys"][ok])
        page.append(np.full(ok.sum(), n))
        shift.append(((np.array(pg["places"]) - np.array(pg["rects"])[:, :2]) * PAD)[pg["of"][ok]]
                     if ok.any() else np.zeros((0, 2), np.int64))
    K, page, shift = np.concatenate(K), np.concatenate(page), np.concatenate(shift)
    o = np.argsort(K)
    return dict(old=f["size"], keys=K[o], page=page[o], shift=shift[o], names=names,
                size=np.array([[pg["W"], pg["H"]] for pg in pgs]) * float(PAD))


def move(d, T):
    """Moves the uvs of the materials in T {name: table()}. Returns (vertices doubled, largest error in px, primitives
    more) or None when nothing changed."""
    done, more, err, prims = False, 0, 0.0, 0
    mats = [m["name"] for m in d["materials"]]
    for m in d["meshes"]:
        if m["type"] != 0:
            continue
        a = cdae.mesh_arrays(m)
        P = [(int(s), int(c), int(k), name) for (s, c, k), (name, _, _) in zip(a["primitives"], pt.prims(d, m))]
        if not any(name in T and c for _, c, _, name in P):
            continue
        I, val, rows = a["indices"].copy(), a["tverts"][a["indices"]].copy(), []
        for s, c, k, name in P:
            t = T.get(name)
            if t is None or not c:
                rows.append((s, c, k))
                continue
            p, _, b = boxes(a["tverts"][I[s:s + c]].reshape(-1, 3, 2), t["old"])
            b = keys(b)
            j = np.searchsorted(t["keys"], b)
            assert (t["keys"][np.minimum(j, len(t["keys"]) - 1)] == b).all(), "perf_atlas: a triangle not scanned"
            page = t["page"][j]
            q, wh = p + t["shift"][j][:, None], t["size"][page][:, None]
            u = (q / wh).astype("<f4")
            err = max(err, float(np.abs(u.astype(np.float64) * wh - q).max()))
            o = np.argsort(page, kind="stable")                 # the triangles of one page stay in their order
            val[s:s + c] = u[o].reshape(-1, 2)
            I[s:s + c] = I[s:s + c].reshape(-1, 3)[o].ravel()
            for n in np.unique(page):
                new = t["names"][n]
                if new not in mats:
                    x = d["materials"][mats.index(name)]
                    d["materials"].append(dict(x, name=new, reflectanceMap=len(mats) if x["reflectanceMap"] ==
                                               mats.index(name) else x["reflectanceMap"]))
                    mats.append(new)
                w = int((page == n).sum()) * 3
                rows.append((s, w, k & ~cdae.PRIM_MATERIAL_MASK | mats.index(new)))
                s += w
        prims += len(rows) - len(P)
        if rows != [r[:3] for r in P]:
            m["primitives"] = (len(rows), m["primitives"][1], np.array(rows, "<i4").tobytes())
        nv, uv = m["verts"][0], a["tverts"].copy()
        uv[I] = val
        bad = np.flatnonzero((uv[I] != val).any(1))             # these triangles need the vertex at another uv
        if len(bad):
            key = np.empty(len(bad), [("i", "<u4"), ("u", "<u4"), ("v", "<u4")])
            key["i"], key["u"], key["v"] = I[bad], *val[bad].copy().view("<u4").T
            _, one, inv = np.unique(key, return_index=True, return_inverse=True)
            extra = I[bad][one].astype(np.int64)
            uv = np.concatenate([uv, val[bad][one]])
            I[bad] = nv + inv.ravel()
            more += len(extra)
            assert len(uv) <= cdae.MAX_MESH_VERTS, "perf_atlas: too many vertices"
            for v in VERT_VECTORS:
                n, e, data = m[v]
                if n == nv and v != "tverts":
                    x = np.frombuffer(data, np.uint8).reshape(nv, e)
                    m[v] = (nv + len(extra), e, np.concatenate([x, x[extra]]).tobytes())
            m["vertsPerFrame"] = nv + len(extra)
        assert (uv[I] == val).all()
        if (I != a["indices"]).any():
            m["indices"] = (m["indices"][0], m["indices"][1], I.astype("<u4").tobytes())
        m["tverts"] = (len(uv), m["tverts"][1], uv.astype("<f4").tobytes())
        done = True
    return (more, err, prims) if done else None


def atlas_step(root, report=None, workers=1):
    t0 = time.time()
    lv = root if os.path.isdir(os.path.join(root, "main")) else os.path.join(root, "levels", LEVEL_NAME)
    if os.path.exists(os.path.join(lv, MARK)):
        print("perf_atlas: already run on this level (%s): nothing done" % MARK, flush=True)
        return {"skipped": "already run"}
    paths = sorted(glob.glob(f"{lv}/**/*.cdae", recursive=True))
    if not paths:
        print("perf_atlas: no compiled shapes (.cdae) in this level: nothing done", flush=True)
        return {"skipped": "no .cdae"}
    M = pt.read_materials(lv)
    F = pt.families(lv, M)
    pt.named_elsewhere(lv, F)
    for f in F:
        f.update(boxes=collections.defaultdict(set), joined=set(), used=collections.Counter())
    by = {k: f for f in F for k in f["materials"]}
    shapes = []
    for p in paths:
        d = cdae.read(p)
        if any(by.get(m["name"]) and not by[m["name"]]["why"] for m in d["materials"]) and scan(d, by):
            shapes.append(p)
    st = dict(shapes_read=len(paths), families=0, pictures_before=0, pictures_after=0, mpx_before=0.0, mpx_after=0.0,
              est_mb_before=0.0, est_mb_after=0.0, shapes=0, materials_added=0, primitives_added=0,
              vertices_doubled=0, uv_error_px=0.0, packed=[], left={})
    new, moves, changed = {}, {}, set()

    def put(path, data):
        with open(path + ".tmp", "wb") as h:
            h.write(data)
        new[path] = path + ".tmp"
    try:
        for f in F:
            r0, (W, H) = f["pictures"][0], f["size"]
            if not f["why"] and not f["triangles"]:
                f["why"] = "no triangle reads it"
            if f["why"]:
                st["left"][r0] = f["why"]
                continue
            refs = {k: sorted({pt.local(v) for v in pt.pictures(M[k][0][2]).values()}) for k in f["materials"]}
            keys_ = collections.defaultdict(set)
            for k in f["materials"]:
                for (_, a), v in pt.pictures(M[k][0][2]).items():
                    keys_[pt.local(v)].add(a)
            ims = {}
            for r in f["pictures"]:
                ims[r] = pt.load(lv, r)
                if keys_[r] == {"opacityMap"}:
                    ims[r] = single(ims[r])
            if any(im.mode not in ("L", "RGB", "RGBA") for im in ims.values()):
                st["left"][r0] = "a picture of mode " + ", ".join(sorted({im.mode for im in ims.values()}))
                continue
            weight = {r: 0.5 if im.mode == "L" else 1.0 for r, im in ims.items()}
            old = W * H * len(ims) / 1e6
            whole = [k for k in f["materials"] if M[k][0][2].get("translucent") or f["used"][k] > SPLIT_SHAPES]
            pgs = plan(f, refs, weight, whole)
            now = pgs and sum(p["W"] * p["H"] * PAD * PAD * len({r for k in p["materials"] for r in refs[k]}) / 1e6
                              for p in pgs)
            if not pgs or old - now < max(GAIN_MPX, GAIN * old):
                st["left"][r0] = "gain too small (%.1f of %.1f Mpx)" % (old - (now or old), old)
                continue
            old_mats = {k: M[k][0] for k in f["materials"]}
            taken, out, names = set(), [], collections.defaultdict(dict)
            for n, pg in enumerate(pgs):
                name = {}
                for r in sorted({r for k in pg["materials"] for r in refs[k]}):
                    stem, dot, ext = os.path.basename(r).partition(".")
                    k = 1
                    name[r] = r
                    while name[r] in taken or k > 1 and os.path.exists(os.path.join(lv, name[r])):
                        k += 1
                        name[r] = os.path.dirname(r) + "/%s_p%d" % (stem, max(k, n + 1)) + dot + ext
                    taken.add(name[r])
                    im = Image.fromarray(sheet(np.asarray(ims[r]), pg))
                    buf = io.BytesIO()
                    im.save(buf, "PNG", optimize=False)
                    put(os.path.join(lv, name[r]), buf.getvalue())
                    st["est_mb_after"] += im.size[0] * im.size[1] * weight[r] * 4 / 3e6
                for k in pg["materials"]:
                    q, key, m = old_mats[k]
                    m = copy.deepcopy(m)
                    for s in m.get("Stages") or []:
                        for a, v in s.items():
                            if a.endswith("Map") and isinstance(v, str) and pt.local(v) in name:
                                s[a] = v.replace(pt.local(v), name[pt.local(v)])
                    if not names[k]:
                        names[k][n] = k
                    else:                                       # its second page: a second material
                        i = len(names[k]) + 1
                        while "%s_p%d" % (k, i) in M:
                            i += 1
                        key = names[k][n] = "%s_p%d" % (k, i)
                        m.update({a: key for a in ("name", "mapTo") if a in m})
                        m["persistentId"] = str(uuid.uuid5(uuid.NAMESPACE_URL, LEVEL_NAME + "/" + key))
                        st["materials_added"] += 1
                    if m != old_mats[k][2]:
                        changed.add(q)
                        M[names[k][n]] = [(q, key, m)]
                out.append(dict(size=[pg["W"] * PAD, pg["H"] * PAD], pictures=sorted(name.values()),
                                materials=[names[k][n] for k in pg["materials"]], islands=len(pg["rects"])))
            for k in f["materials"]:
                moves[k] = table(f, k, pgs, names[k])
            assert set(f["pictures"]) <= taken                  # every old name lives on: nothing to delete
            st["families"] += 1
            st["pictures_before"] += len(ims)
            st["pictures_after"] += len(taken)
            st["mpx_before"] += old
            st["mpx_after"] += now
            st["est_mb_before"] += W * H * sum(weight.values()) * 4 / 3e6
            st["packed"].append(dict(pictures=f["pictures"], old=[W, H], mpx=[round(old, 2), round(now, 2)], pages=out,
                                     triangles=f["triangles"]))
            f["boxes"] = ims = None
        if not new:
            print("perf_atlas: nothing to pack: nothing done", flush=True)
            return dict(st, skipped="nothing to do")
        for p in shapes:
            d = cdae.read(p)
            r = move(d, moves)
            if r:
                put(p, cdae.encode_raw(d))
                st["shapes"] += 1
                st["vertices_doubled"] += r[0]
                st["uv_error_px"] = max(st["uv_error_px"], r[1])
                st["primitives_added"] += r[2]
        assert st["uv_error_px"] < UV_ERR, "perf_atlas: the uvs moved by %g px" % st["uv_error_px"]
        for p in sorted(changed):
            with open(p, encoding="utf-8") as h:
                j = json.load(h)
            j.update({key: m for defs in M.values() for q, key, m in defs if q == p})
            put(p, json.dumps(j, indent=1).encode())
        for p, q in new.items():                                # everything is ready: rename (never into the old file)
            os.replace(q, p)
    finally:
        for q in new.values():
            if os.path.exists(q):
                os.remove(q)
    st.update({k: round(v, 5 if k == "uv_error_px" else 2) for k, v in st.items() if isinstance(v, float)})
    st["seconds"] = round(time.time() - t0)
    for path in [os.path.join(lv, MARK)] + ([report] if report else []):
        with open(path + ".tmp", "wb") as h:
            h.write(json.dumps(st, indent=1).encode())
        os.replace(path + ".tmp", path)
    print("perf_atlas:", json.dumps(dict(st, packed=len(st["packed"]), left=len(st["left"]))), flush=True)
    return st


if __name__ == "__main__":
    atlas_step(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
