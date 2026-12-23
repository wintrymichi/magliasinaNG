"""No walls inside the joints of the road tiles (v3.5).

michi, 2026-12-21, on the side walls pressed against each other where two paved pieces meet: "do that". Every piece of
road, yard, pavement or path hangs a skirt about 0.5 m deep under its whole outline (road_mesh.skirt_bands), so also
where the next piece begins. There nobody can see it, but it is loaded and drawn: over half of the triangles of the
road tiles are skirts, and eight of the swarm's region audits found the ones in the joints.

A vertical face goes only when, all along it (every STEP m, and at both ends):
- on its one side the piece it hangs from, on its other side another paved face, both present TOUCH m from the edge
  (a joint open by more than that keeps its wall: it closes the hairline crack);
- that other face goes on for WIDE m: past a sliver one could look at the wall;
- the wall itself is at most DEEP m high (a bridge pier ends under the deck and stays);
- that other face is at most DOWN m lower than the piece and the wall's own top (a lower one shows the wall as a step)
  and at most UP m higher.
Only the finest level is cleaned: in the coarser one these walls are 2-4 % of the triangles and rays found some in view.
Only opaque faces of the same tile count, as they are always drawn together. The terrain never counts: the game draws it
coarser far away and the wall could show. Parapets stay. No face that looks up or down is touched, no corner moves; the
vertices nobody uses any more go.

Runs after road_lips (which slopes the outer walls) and compile_shapes, before perf_models. The faces have no use for
the collision either: a wheel cannot reach them (perf_collision leaves them out of its meshes too).
Idempotent: art/perf_joints.json marks a level that had it. Alone: python perf_joints.py LEVELROOT [REPORT.json]
"""
import glob, json, os, re, struct, sys, time
import numpy as np
import cdae
import tilepool
from config import LEVEL_NAME
from perf_far import _write, read_materials
from road_seams import Faces

SHAPES = r"roads/road_(m3_)?[+-][^/]*[0-9]\.cdae$"
NZ = 0.2                     # |normal z| of a wall (road_lips' slopes are at 0.91)
UPWARD = 0.5                 # normal z of a paved face
STEP = 0.1                   # m between the places looked at along a wall
TOUCH = 0.001                # m: both pieces reach this near to the edge
BESIDE = 0.01                # m: and are still there a little farther out
WIDE = (0.05, 0.3)           # m: the neighbour goes on this far, so it is no sliver one can look past
DOWN, UP = 0.002, 0.10       # m: the neighbour against the piece the wall hangs from
DEEP = 0.8                   # m: a wall reaches at most this far under its piece, and is no taller: the side of a bridge
#                              pier has its upper edge under the deck too, and half of it went (found 2026-12-22)
KEEP = ("mp_bridge_parapet",)
MIN_GAIN = 50                # triangles: fewer in a tile are not worth a new file
MARK = "art/perf_joints.json"


def triangles(m):
    """(k, 3) corners, counter-clockwise from outside, and the material index of every triangle."""
    a = cdae.mesh_arrays(m)
    tm = np.full(m["indices"][0] // 3, -1, np.int64)
    for s, c, f in a["primitives"]:
        tm[s // 3:(s + c) // 3] = f & cdae.PRIM_MATERIAL_MASK
    return a["indices"].reshape(-1, 3)[:, ::-1].astype(np.int64), tm


def top_at(w, al, s0):
    """The height of the upper edge of the vertical triangles w (k, 3, 3) at the place s0 along al."""
    s = np.einsum("kij,kj->ki", w[:, :, :2], al)
    best = np.full(len(w), -np.inf)
    for i, j in ((0, 1), (1, 2), (2, 0)):
        d = s[:, j] - s[:, i]
        t = (s0 - s[:, i]) / np.where(np.abs(d) < 1e-9, 1e-9, d)
        z = w[:, i, 2] + t * (w[:, j, 2] - w[:, i, 2])
        best = np.where((t >= -1e-6) & (t <= 1 + 1e-6) & (np.abs(d) >= 1e-9), np.maximum(best, z), best)
    return best


def in_joint(P, T, keep, cover):
    """(k,) the walls among the triangles T that stand inside a joint. keep: never; cover: faces that may hide one."""
    W = P[T]
    n = np.cross(W[:, 1] - W[:, 0], W[:, 2] - W[:, 0])
    ln = np.linalg.norm(n, axis=1)
    n = n / np.maximum(ln, 1e-12)[:, None]
    paved = Faces(W[cover & (n[:, 2] > UPWARD)], cell=1.0)
    out = np.zeros(len(T), bool)
    v = np.flatnonzero((np.abs(n[:, 2]) < NZ) & (ln > 1e-9) & ~keep)
    if not len(v) or not len(paved.t):
        return out
    w = W[v]
    nh = n[v, :2] / np.linalg.norm(n[v, :2], axis=1)[:, None]
    al = np.stack([-nh[:, 1], nh[:, 0]], 1)
    s = np.einsum("kij,kj->ki", w[:, :, :2], al)
    lo, wid = s.min(1), np.ptp(s, axis=1)
    c = w[:, :, :2].mean(1)
    # a wall leans a little at most: its plan line through the middle of its corners
    base = c - al * (c * al).sum(1)[:, None]
    lean = np.abs(np.einsum("kij,kj->ki", w[:, :, :2] - c[:, None], nh)).max(1)
    tall = ln[v] / np.maximum(wid, 1e-9)                                 # its upright height, whatever its slope
    ok = (wid > 1e-3) & (lean < TOUCH / 2) & (tall <= DEEP)
    k = np.clip(np.ceil(wid / STEP).astype(np.int64), 4, 400) + 1
    row = np.repeat(np.arange(len(v)), np.where(ok, k, 0))
    first = np.cumsum(np.where(ok, k, 0)) - np.where(ok, k, 0)
    f = (np.arange(len(row)) - first[row]) / np.maximum(k[row] - 1, 1)
    e = np.minimum(0.002, wid / 10)                                      # not on the corner itself
    q = lo[row] + e[row] + f * (wid - 2 * e)[row]
    xy = base[row] + al[row] * q[:, None]
    z = top_at(w[row], al[row], q)

    # one bad place and the wall stays: its other places are not looked at any more (most walls are outer ones, with
    # nothing on their other side)
    at = np.arange(len(row))

    def height(side, off):
        p = xy[at] + side * off * nh[row[at]]
        # the paved face over the wall's top there: an upright triangle standing on its long side is lower than its piece
        j, _ = paved.face(p[:, 0], p[:, 1], z[at], -0.02, DEEP)
        h = paved.a[j] + paved.b[j] * p[:, 0] + paved.c[j] * p[:, 1]
        return np.where(j >= 0, h, np.nan)

    def only(good):
        nonlocal at
        ok[row[at[~good]]] = False
        k = ok[row[at]]
        at = at[k]
        return k
    for off in (TOUCH, BESIDE):
        other = height(1, off)
        other = other[only(other >= z[at] - DOWN)]
        own = height(-1, off)
        only((other >= own - DOWN) & (other <= own + UP))
    for off in WIDE:                                                     # it may slope: anything within a step's height
        only(np.isfinite(height(1, off)))
    out[v] = ok
    return out


def drop(m, gone):
    """Mesh m without the triangles gone; the order of the rest, and every vertex they use, stay."""
    a = cdae.mesh_arrays(m)
    idx = a["indices"].reshape(-1, 3)
    prims, new = [], 0
    for s, c, f in a["primitives"]:
        k = int((~gone[s // 3:(s + c) // 3]).sum())
        if k:
            prims.append(struct.pack("<3i", new * 3, k * 3, int(f)))
            new += k
    idx = idx[~gone]
    nv = m["verts"][0]
    used = np.zeros(nv, bool)
    used[idx] = True
    at = np.cumsum(used) - 1
    for name in ("verts", "tverts", "tverts2", "colors", "norms", "encodedNorms", "tangents"):
        n, size, data = m[name]
        if n == nv:
            m[name] = (int(used.sum()), size, np.frombuffer(data, np.uint8).reshape(n, size)[used].tobytes())
        elif n:
            raise cdae.CdaeError(f"{name}: {n} for {nv} vertices")
    m["indices"] = (len(idx) * 3, 4, at[idx].astype("<u4").tobytes())
    m["primitives"] = (len(prims), 12, b"".join(prims))
    m["vertsPerFrame"] = int(used.sum())


def clean(d, M):
    """The walls in the joints of the finest level of a decoded shape taken out: [[triangles before, after]]."""
    names = [x["name"] for x in d["materials"]]
    keep = np.array([n in KEEP for n in names] + [True])
    solid = np.array([n in M and not M[n].get("translucent") and not M[n].get("alphaTest") for n in names] + [False])
    twice = np.array([bool(M.get(n, {}).get("doubleSided")) and not n.startswith("mp_far_") for n in names] + [False])
    det = np.frombuffer(d["details"][2], "<i4").reshape(-1, 13).copy()
    objs = np.frombuffer(d["objects"][2], "<i4").reshape(-1, 6)
    out = []
    for r in np.argsort(-det[:, 3].copy().view("<f4"), kind="stable")[:1]:
        ms = [d["meshes"][o[2] + det[r, 2]] for o in objs if det[r, 2] < o[1]]
        ms = [m for m in ms if m["type"] == 0]
        if not ms:
            continue
        P, T, TM, n = [], [], [], 0
        for m in ms:
            t, tm = triangles(m)
            P.append(cdae.mesh_arrays(m)["verts"].astype(np.float64))
            T.append(t + n), TM.append(tm)
            n += len(P[-1])
        T, TM = np.concatenate(T), np.concatenate(TM)
        g = in_joint(np.concatenate(P), T, (keep | twice | ~solid)[TM], solid[TM])
        out.append([len(g), int(len(g) - g.sum())])
        at = 0
        for m in ms:
            k = m["indices"][0] // 3
            if g[at:at + k].any() and not g[at:at + k].all():
                drop(m, g[at:at + k])
            at += k
        det[r, 6] = sum(m["indices"][0] // 3 for m in ms)
    d["details"] = (len(det), 52, det.tobytes())
    return out


def _tile(p, M):
    d = cdae.read(p)
    nv = sum(m["verts"][0] for m in d["meshes"] if m["type"] == 0)
    lev = clean(d, M)
    if sum(a - b for a, b in lev) < MIN_GAIN:
        return nv, nv, [[a, a] for a, _ in lev], None
    data, old = cdae.encode_raw(d), os.path.getsize(p)
    _write(p, data)
    return nv, sum(m["verts"][0] for m in d["meshes"] if m["type"] == 0), lev, (old, len(data))


def joints_step(root, report=None, workers=None):
    workers = workers or tilepool.workers()
    t0 = time.time()
    lv = root if os.path.isdir(os.path.join(root, "main")) else os.path.join(root, "levels", LEVEL_NAME)
    if os.path.exists(os.path.join(lv, MARK)):
        print("perf_joints: already run on this level (%s): nothing done" % MARK, flush=True)
        return {"skipped": "already run"}
    paths = [p for p in sorted(glob.glob(f"{lv}/art/shapes/roads/*.cdae")) if re.search(SHAPES, p.replace(os.sep, "/"))]
    if not paths:
        print("perf_joints: no compiled road tiles (.cdae) in this level: nothing done", flush=True)
        return {"skipped": "no .cdae"}
    M = read_materials(lv)
    st = dict(shapes_read=len(paths), shapes=0, triangles_before=0, triangles_after=0,
              vertices_before=0, vertices_after=0, bytes_before=0, bytes_after=0)
    for nv, nv2, lev, size in tilepool.pmap(lambda p: _tile(p, M), paths, workers, ordered=False, label="road tiles"):
        if size:
            st["shapes"] += 1
            st["bytes_before"] += size[0]
            st["bytes_after"] += size[1]
        st["vertices_before"] += nv
        st["vertices_after"] += nv2
        st["triangles_before"] += sum(a for a, _ in lev)
        st["triangles_after"] += sum(b for _, b in lev)
    st["seconds"] = round(time.time() - t0)
    _write(os.path.join(lv, MARK), json.dumps(st, indent=1).encode())
    print("perf_joints:", json.dumps(st), flush=True)
    if report:
        _write(report, json.dumps(st, indent=1).encode())
    return st


if __name__ == "__main__":
    joints_step(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None, workers=2)
