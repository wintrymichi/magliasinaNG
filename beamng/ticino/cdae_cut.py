"""The slicer's cuts (region.clip_dae, region.split_dae, collision.read_top) for shapes that are compiled already.

Since v3.5 the finish chain compiles a zone's shapes (compile_shapes) and works on the .cdae after that (the perf_* steps
of the Malcantone: hidden faces, joints, lighter far levels, own collision shapes), so the zones bring .cdae and hardly
any .dae. The rules are the ones of the .dae: a triangle goes with its centre; every detail level is cut alike and keeps
its pixel size; a level left with nothing keeps one triangle of no area (without it the next coarser level would be
drawn from near). A collision shape (compile_shapes / perf_collision: x_col.cdae, detail "Collision-1") stays one.

Read and written with beamng/pipeline/cdae.py: nothing passes through text, a triangle that stays keeps its corners,
normals, uvs and colours bit for bit (the tangents are worked out again, as cdae.encode_details does).
"""
import os
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "pipeline"))
import cdae  # noqa: E402

# compile_shapes.COL_SUFFIX: the collision shape beside the drawn one, or a square of it (region.split_dae)
_COL_NAME = re.compile(r"_col(_q-?\d+_-?\d+)?\.cdae$", re.I)


def is_col_name(shape):
    return bool(_COL_NAME.search(shape))


def is_collision(d):
    """A collision-only shape: every detail that holds a mesh has a negative size."""
    size = np.frombuffer(d["details"][2], "<f4").reshape(-1, 13)[:, 3]
    return bool(len(size) and size.min() < 0)


class Level(tuple):
    """(size, P, T, TM, N, U, C) of a level, and beside them the second uvs (v up) in .uv2: None where the shape has none.
    house_looks keeps the house of every vertex there."""
    uv2 = None


def _mesh_levels(d, wanted):
    """[(size, positions, tris counter-clockwise, tri materials, normals, uvs (v up), colours)] of the details whose size
    `wanted` takes, finest first, the objects of a level (the 65k split) joined."""
    det = np.frombuffer(d["details"][2], "<i4").reshape(-1, 13)
    sizes = np.frombuffer(d["details"][2], "<f4").reshape(-1, 13)[:, 3]
    objs = np.frombuffer(d["objects"][2], "<i4").reshape(-1, 6)
    out = []
    for k in range(len(det)):
        if not wanted(sizes[k]):
            continue
        lvl = int(det[k, 2])
        cols, seconds, o = [[], [], [], [], [], []], [], 0
        for ob in objs:
            m = d["meshes"][ob[2] + lvl] if lvl < ob[1] else {"type": 4}
            if m["type"] != 0:
                continue
            a = cdae.mesh_arrays(m)
            I = a["indices"].reshape(-1, 3).astype(np.int64)
            tm = np.zeros(len(I), np.int64)
            for s, c, f in a["primitives"]:
                tm[s // 3:(s + c) // 3] = f & cdae.PRIM_MATERIAL_MASK
            n, nc = len(a["verts"]), m["colors"][0]
            uv = a["tverts"] if len(a["tverts"]) else np.zeros((n, 2), np.float32)
            col = np.frombuffer(m["colors"][2], np.uint8).reshape(-1, 4) if nc else None
            for lst, v in zip(cols, (a["verts"], I[:, ::-1] + o, tm, a["norms"],
                                     np.stack([uv[:, 0], np.float32(1.0) - uv[:, 1]], 1), col)):
                lst.append(v)
            seconds.append(np.stack([a["tverts2"][:, 0], np.float32(1.0) - a["tverts2"][:, 1]], 1) if n and len(a["tverts2"]) == n else None)
            o += n
        if cols[0]:
            P, T, TM, N, U = (np.concatenate(c) for c in cols[:5])
            C = None
            if any(c is not None for c in cols[5]):         # a part without colours is white
                C = np.concatenate([c if c is not None else np.full((len(p), 4), 255, np.uint8)
                                    for c, p in zip(cols[5], cols[0])])
            out.append(Level((float(sizes[k]), P, T, TM, N, U, C)))
            if any(c is not None for c in seconds):
                out[-1].uv2 = np.concatenate([c if c is not None else np.zeros((len(p), 2), np.float32) for c, p in zip(seconds, cols[0])])
    return sorted(out, key=lambda L: -L[0])


def read(path):
    """(decoded shape, collision only, levels) of a .cdae."""
    d = cdae.read(path)
    col = is_collision(d)
    return d, col, _mesh_levels(d, (lambda s: s < 0) if col else (lambda s: s >= 0))


def world(P, pos, R, scale):
    P = np.asarray(P, np.float64) * np.asarray(scale if scale is not None else [1, 1, 1], np.float64)
    if R is not None:
        P = P @ R.T
    return P + np.asarray(pos, np.float64)


def centres(levels, pos, R, scale):
    """The centre of every triangle of every level in the world, the object at pos / R / scale."""
    out = []
    for _, P, T, *_ in levels:
        out.append(world(P, pos, R, scale)[T].mean(1))
    return out


def _radius(meshes):
    P = np.concatenate([m["positions"] for m in meshes])
    return float(np.linalg.norm((P.max(0) - P.min(0)) / 2))


def write_kept(d, col, levels, masks, dst, near=None, cs=None, same_distance=False):
    """The triangles of every level whose mask is True, written to dst; near (x, y): where a level with nothing left
    takes its triangle of no area from (cs: the centres). same_distance: the levels' pixel sizes shrink with the piece's
    radius, so each is drawn from and to the distance it was in the whole shape (the engine compares the size of the
    whole piece on screen: half the piece, half the distance)."""
    mats = [m["name"] for m in d["materials"]]
    out = []
    for i, (level, ok) in enumerate(zip(levels, masks)):
        (size, P, T, TM, N, U, C), U2 = level, getattr(level, "uv2", None)
        Tk, Mk = T[ok], TM[ok]
        if not len(Tk):
            if col:
                continue
            k = 0 if near is None else int(np.argmin((cs[i][:, 0] - near[0]) ** 2 + (cs[i][:, 1] - near[1]) ** 2))
            Tk, Mk = np.repeat(T[k:k + 1, :1], 3, 1), TM[k:k + 1]
        used, inv = np.unique(Tk, return_inverse=True)
        out.append((size, dict(positions=P[used], tris=inv.reshape(-1, 3), tri_materials=Mk, normals=N[used],
                               uvs=U[used], uvs2=None if U2 is None else U2[used], colors=None if C is None else C[used])))
    if col:
        m = out[0][1]
        data = cdae.encode(m["positions"], m["tris"], normals=m["normals"], material=mats,
                           tri_materials=m["tri_materials"], collision_only=True)
    else:
        use = np.unique(np.concatenate([m["tri_materials"] for _, m in out]))       # a material a shape lists costs
        for _, m in out:                                                            # an instance, used or not
            m["tri_materials"] = np.searchsorted(use, m["tri_materials"])
        k = min(1.0, _radius([m for _, m in out]) / d["radius"]) if same_distance and d["radius"] > 0 else 1.0
        data = cdae.encode_details([(size * k, m) for size, m in out], [mats[i] for i in use],
                                   object_name=d["names"][0], smallest=d["smallestVisibleSize"] * k)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if os.path.lexists(dst):
        os.remove(dst)                                  # never into a hard-linked original
    with open(dst, "wb") as f:
        f.write(data)


def read_top(path):
    """collision.read_top of a .cdae: positions, triangles (counter-clockwise from outside) and material names of the
    finest drawn level, or of the collision mesh."""
    d, _, levels = read(path)
    if not levels:
        return None, None, None
    _, P, T, TM, *_ = levels[0]
    names = np.array([m["name"] for m in d["materials"]], object)
    return np.asarray(P, np.float64), T, names[TM]


def centre(path):
    """Centre (x, y) of the shape's bounding box, from its head."""
    d = cdae.read(path)
    return [float(d["center"][0]), float(d["center"][1])]
