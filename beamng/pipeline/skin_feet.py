"""The open edges of the terrain skin that hang over the terrain come down onto it (michi, 2026-12-22: black holes under
the rock cuts, "il bosco sotto taglia tutto").

Seen on the climb to Pura (x 490-525, y -972) in the v3.5 nightly and, with the same data, in v3.4: a black slit 1.3-2.7
m high between the road and the foot of a rock cut. The cause is skin_grass (v3.1.2): it takes the skin's EARTH off the
meadow banks and leaves the ROCK above it. The terrain under the skin had been lowered (steep_skin.lower_under), so the
rock's lower edge hangs in the air and the terrain behind it, in the rock's shade, reads black. meadow_cut moved the
kept EARTH corners down onto the terrain, but the rock's corners at the same places are other vertices (the skin DAE
gives every corner its own index): they stayed where they were.

Whole map, v3.5 nightly (finest level, open edges of earth and rock, not on a tile border): 89,890 corners 0.3 m or more
over the terrain, 4,181 over 1 m (97 % of these rock, on meadow layers next to a road).

This step, on the compiled skin (.cdae) of a built level: in every detail level of every skin tile (the whole shape, its
pieces *_<k>_near.cdae of perf_stream and its far copy *_far.cdae) the corners on an OPEN edge of the earth and rock
(an edge of one triangle only, the corners welded by position, not on the border of the 192 m tile) that stand more
than TOL over the terrain as the game draws it (rivers.terrain_at's split) go down to DIVE under the lower of the two
ways a square can be split, so they end under the ground whichever the game takes. The
cut-out fringe bands lie a few cm over the rock and their own edges run across the middle of the face: only their
corners within FRINGE_NEAR of a moved rock corner follow it (DIVE_FRINGE under the terrain). Nothing else moves: the face above keeps its corners, so the lowest row of triangles gets longer. The
collision shapes (*_col) are left alone.

Idempotent: art/skin_feet.json marks a level that had it (a second run would find nothing to move anyway).
Alone: python skin_feet.py LEVELROOT [REPORT.json]
"""
import glob, json, os, re, sys, time
import numpy as np
import cdae
import perf_hidden as ph
import perf_trim as pt
from config import LEVEL_NAME

MARK = "art/skin_feet.json"
TOL = 0.12                    # m over the terrain: a slit thinner than this is left alone
DIVE = 0.10                   # m under the terrain the edge goes to (fringe bands: DIVE_FRINGE)
DIVE_FRINGE = 0.06
FRINGE_NEAR = 0.15           # m: a fringe corner this near a moved corner of the rock moves with it
TILE = 128                    # terrain squares on a side of a skin tile (skin_<row>_<col>)
WELD = 100                    # corners within 1 cm are one
FRINGE = "mp_steep_fringe"


def open_corners(V, T, groups):
    """Indices of the vertices on an open edge, the edges taken per group of triangles."""
    key = np.round(V * WELD).astype(np.int64)
    _, wid = np.unique(key, axis=0, return_inverse=True)
    wid = wid.ravel()
    out = np.zeros(len(V), bool)
    for g in np.unique(groups):
        W = wid[T[groups == g]]
        E = np.sort(np.concatenate([W[:, [0, 1]], W[:, [1, 2]], W[:, [2, 0]]]), 1)
        eu, ec = np.unique(E, axis=0, return_counts=True)
        ids = np.zeros(wid.max() + 1, bool)
        ids[eu[ec == 1].ravel()] = True
        inT = np.zeros(len(V), bool)
        inT[T[groups == g].ravel()] = True
        out |= ids[wid] & inT
    return out, wid


def on_border(P, x0, y0, sq, tol=0.02):
    """Corners on the lines of the skin tile grid."""
    s = TILE * sq
    fx = np.abs(((P[:, 0] - x0) / s + 0.5) % 1.0 - 0.5) * s
    fy = np.abs(((P[:, 1] - y0) / s + 0.5) % 1.0 - 0.5) * s
    return (fx < tol) | (fy < tol)


def game_split(ground, x, y):
    """The terrain height on the game's triangles (rivers.terrain_at: even squares split 00-11, odd 10-01)."""
    u, v = (np.asarray(x) - ground.x0) / ground.sq, (np.asarray(y) - ground.y0) / ground.sq
    i = np.clip(np.floor(u).astype(np.int64), 0, ground.n - 2)
    j = np.clip(np.floor(v).astype(np.int64), 0, ground.n - 2)
    fx, fy = np.clip(u - i, 0, 1), np.clip(v - j, 0, 1)
    h00, h10, h01, h11 = (ground.q[j + r, i + c].astype(np.float64) for r, c in ((0, 0), (0, 1), (1, 0), (1, 1)))
    a = np.where(fx >= fy, h00 + fx * (h10 - h00) + fy * (h11 - h10), h00 + fy * (h01 - h00) + fx * (h11 - h01))
    b = np.where(fx + fy <= 1, h00 + fx * (h10 - h00) + fy * (h01 - h00),
                 h11 + (1 - fx) * (h01 - h11) + (1 - fy) * (h10 - h11))
    return ground.z0 + np.where(((i ^ j) & 1) == 0, a, b) * ground.k


def tile_files(sk):
    """{base name: [files that draw it]}: the shape (or its near pieces) and its far copy, never *_col."""
    out = {}
    for p in sorted(glob.glob(f"{sk}/skin_*.cdae")):
        b = os.path.basename(p)[:-5]
        if b.endswith("_col"):
            continue
        base = re.sub(r"(_\d+_near|_far)$", "", b)
        out.setdefault(base, []).append(p)
    return out


def positions(lv):
    out = {}
    for p in glob.glob(f"{lv}/main/**/terrain_skin/items.level.json", recursive=True):
        with open(p, encoding="utf-8") as f:
            for line in f:
                o = json.loads(line)
                b = re.sub(r"(_col|_far)$", "", os.path.basename(o.get("shapeName", ""))[:-5])
                if b.startswith("skin_") and not o.get("rotationMatrix"):
                    out[b] = np.array(o["position"], np.float64)
    return out


def fix_tile(files, pos, ground, st):
    """All files of one tile, level by level (the pieces of a level together: their cuts are no edges)."""
    shapes = {f: cdae.read(f) for f in files}
    lv_of = {f: pt.levels(d) for f, d in shapes.items()}
    changed = set()
    # the near shape and its pieces share their levels; the far copy is its coarsest level alone
    groups = {}
    for f, L in lv_of.items():
        far = f.endswith("_far.cdae")
        for i, (_, ms) in enumerate(L):
            k = ("far", 0) if far else ("lv", i)
            groups.setdefault(k, []).extend((f, m) for m in ms)
    for key, items in groups.items():
        parts = []
        for f, m in items:
            a = cdae.mesh_arrays(m)
            names = [x["name"] for x in shapes[f]["materials"]]
            T = np.concatenate([a["indices"][s:s + c].reshape(-1, 3) for s, c, _ in a["primitives"]]).astype(np.int64)
            mat = np.repeat([names[k & cdae.PRIM_MATERIAL_MASK] for _, _, k in a["primitives"]],
                            [c // 3 for _, c, _ in a["primitives"]])
            parts.append((f, m, a["verts"].astype(np.float64) + pos, T, mat))
        offs = np.cumsum([0] + [len(p[2]) for p in parts])
        V = np.concatenate([p[2] for p in parts])
        T = np.concatenate([p[3] + o for p, o in zip(parts, offs)])
        mat = np.concatenate([p[4] for p in parts])
        if not len(T):
            continue
        fr = np.char.startswith(mat.astype(str), FRINGE)
        edge, _ = open_corners(V[:, :], T[~fr], np.zeros((~fr).sum(), int))
        edge &= ~on_border(V, ground.x0, ground.y0, ground.sq)
        k = np.flatnonzero(edge)
        if not len(k):
            continue
        g = ground.at(V[k, 0], V[k, 1])                         # the lower split: under it is under the terrain
        lift = V[k, 2] - game_split(ground, V[k, 0], V[k, 1])   # the slit as the game draws it
        mv = np.isfinite(g) & (lift > TOL)
        if not mv.any():
            continue
        k, newz, lift = k[mv], (g - DIVE)[mv], lift[mv]
        # the fringe bands over the rock: their corners within FRINGE_NEAR of a moved corner follow it
        fv = np.unique(T[fr].ravel())
        if len(fv):
            from scipy.spatial import cKDTree
            d, j = cKDTree(V[k]).query(V[fv], distance_upper_bound=FRINGE_NEAR)
            ok = np.isfinite(d)
            if ok.any():
                k = np.concatenate([k, fv[ok]])
                newz = np.concatenate([newz, newz[j[ok]] + (DIVE - DIVE_FRINGE)])
                lift = np.concatenate([lift, lift[j[ok]]])
        st["corners_moved"] += int(mv.sum()) if key == ("lv", 0) else 0
        st["corners_moved_all_levels"] += int(len(k))
        st["over_1m"] += int((lift > 1.0).sum()) if key == ("lv", 0) else 0
        st["max_lift"] = max(st["max_lift"], float(lift.max()))
        V[k, 2] = newz
        for (f, m, _, _, _), o0, o1 in zip(parts, offs[:-1], offs[1:]):
            sel = (k >= o0) & (k < o1)
            if not sel.any():
                continue
            loc = cdae.mesh_arrays(m)["verts"].copy()
            loc[k[sel] - o0, 2] = (V[k[sel], 2] - pos[2]).astype(np.float32)
            n, size, _ = m["verts"]
            m["verts"] = (n, size, loc.astype("<f4").tobytes())
            changed.add(f)
    for f in changed:
        ph.rebound(shapes[f])
        pt._write(f, cdae.encode_raw(shapes[f]))
    st["files_written"] += len(changed)
    return changed


def feet_step(root, report=None):
    t0 = time.time()
    lv = root if os.path.isdir(os.path.join(root, "main")) else os.path.join(root, "levels", LEVEL_NAME)
    if os.path.exists(os.path.join(lv, MARK)):
        print("skin_feet: already run on this level (%s): nothing done" % MARK, flush=True)
        return {"skipped": "already run"}
    ground = ph.Ground(lv)
    sk = f"{lv}/art/shapes/terrain_skin"
    tiles, at = tile_files(sk), positions(lv)
    if not ground.ok or not tiles:
        print("skin_feet: no terrain or no compiled skin (.cdae): nothing done", flush=True)
        return {"skipped": "nothing to work on"}
    st = dict(tiles=0, tiles_changed=0, files_written=0, corners_moved=0, corners_moved_all_levels=0, over_1m=0,
              max_lift=0.0, no_position=0)
    for i, (base, files) in enumerate(sorted(tiles.items())):
        if base not in at:
            st["no_position"] += 1
            continue
        st["tiles"] += 1
        if fix_tile(files, at[base], ground, st):
            st["tiles_changed"] += 1
        if i % 200 == 199:
            print("skin_feet: %d of %d tiles, %.0f s" % (i + 1, len(tiles), time.time() - t0), flush=True)
    st["max_lift"] = round(st["max_lift"], 2)
    st["seconds"] = round(time.time() - t0)
    pt._write(os.path.join(lv, MARK), json.dumps(st, indent=1).encode())
    print("skin_feet:", json.dumps(st), flush=True)
    if report:
        pt._write(report, json.dumps(st, indent=1).encode())
    return st


if __name__ == "__main__":
    feet_step(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
