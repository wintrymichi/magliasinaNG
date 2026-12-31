"""A .glb of shared/models as triangles in BeamNG's axes, and as a compiled shape of the level (.cdae)."""
import json
import os
import struct
import sys

import numpy as np

from .grid import ROOT

_TYPES = {5120: "i1", 5121: "u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}
_NUM = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}
HEAVY = 20000                       # triangles: the shape collides with its own mesh, about 3 us each at every rebuild (collision.py)


class GlbError(ValueError):
    pass


def _accessor(g, blob, i):
    a = g["accessors"][i]
    if "sparse" in a or "bufferView" not in a:
        raise GlbError("sparse accessors are not read")
    v = g["bufferViews"][a["bufferView"]]
    dt, n = np.dtype(_TYPES[a["componentType"]]), _NUM[a["type"]]
    start, stride = v.get("byteOffset", 0) + a.get("byteOffset", 0), v.get("byteStride") or dt.itemsize * n
    raw = np.lib.stride_tricks.as_strided(np.frombuffer(blob, "u1")[start:], (a["count"], dt.itemsize * n), (stride, 1)) \
        if start + stride * (a["count"] - 1) + dt.itemsize * n <= len(blob) and a["count"] else None
    if raw is None:
        raise GlbError("an accessor beyond the end of the file")
    out = np.ascontiguousarray(raw).view(dt).reshape(a["count"], n)
    if a.get("normalized") and dt.kind in "iu":
        out = np.maximum(out / float(np.iinfo(dt).max), -1.0)
    return out


def _matrix(n):
    if "matrix" in n:
        return np.array(n["matrix"], float).reshape(4, 4).T
    from .turn import quat_mat
    m = np.eye(4)
    m[:3, :3] = quat_mat(n.get("rotation", [0, 0, 0, 1])) * np.array(n.get("scale", [1, 1, 1]), float)
    m[:3, 3] = n.get("translation", [0, 0, 0])
    return m


def read(path):
    """[(material name, positions, normals or None, uvs (v up) or None, triangles counter-clockwise)] in BeamNG's axes:
    (x, y, z) of glTF, y up, is (x, -z, y) there, the inverse of godot = (x, z, -y)."""
    with open(path, "rb") as f:
        data = f.read()
    if data[:4] != b"glTF" or len(data) < 20 or struct.unpack_from("<I", data, 4)[0] != 2:
        raise GlbError(f"{os.path.basename(path)} is not a glTF 2 binary")
    pos, g, blob = 12, None, b""
    while pos + 8 <= len(data):
        n, kind = struct.unpack_from("<I4s", data, pos)
        if kind == b"JSON":
            g = json.loads(data[pos + 8:pos + 8 + n])
        elif kind == b"BIN\0":
            blob = data[pos + 8:pos + 8 + n]
        pos += 8 + n
    if g is None:
        raise GlbError("no JSON chunk")
    if set(g.get("extensionsRequired", [])) - {"KHR_materials_unlit", "KHR_texture_transform"}:
        raise GlbError(f"needs {g['extensionsRequired']}: export it without compression")
    out = []
    names = [m.get("name", "") for m in g.get("materials", [])]

    def walk(i, M):
        n = g["nodes"][i]
        M = M @ _matrix(n)
        if "mesh" in n:
            R = M[:3, :3]
            for p in g["meshes"][n["mesh"]]["primitives"]:
                if p.get("mode", 4) != 4:
                    raise GlbError("only triangles are read")
                at = p["attributes"]
                P = _accessor(g, blob, at["POSITION"]) @ R.T + M[:3, 3]
                N = _accessor(g, blob, at["NORMAL"]) @ np.linalg.inv(R) if "NORMAL" in at else None
                T = (_accessor(g, blob, p["indices"]).astype(np.int64) if "indices" in p else np.arange(len(P))).reshape(-1, 3)
                if len(T) and T.max() >= len(P):
                    raise GlbError("an index beyond the vertices")
                if np.linalg.det(R) < 0:
                    T = T[:, ::-1]
                UV = _accessor(g, blob, at["TEXCOORD_0"]).astype(float) if "TEXCOORD_0" in at else None
                if UV is not None:
                    UV = np.column_stack([UV[:, 0], 1 - UV[:, 1]])
                if N is not None:
                    N = _axes(N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12))
                out.append((names[p["material"]] if "material" in p else "", _axes(P), N, UV, T))
        for c in n.get("children", []):
            walk(c, M)
    for i in g["scenes"][g.get("scene", 0)]["nodes"]:
        walk(i, np.eye(4))
    if not sum(len(o[4]) for o in out):
        raise GlbError("no triangles")
    return out


def _axes(v):
    return np.column_stack([v[:, 0], -v[:, 2], v[:, 1]])


def to_cdae(path, materials=None):
    """The bytes of the compiled shape. materials: {name in the .glb: material of the level}; the others keep their name."""
    pipeline = os.path.join(ROOT, "beamng", "pipeline")
    if pipeline not in sys.path:
        sys.path.append(pipeline)
    import cdae
    parts = read(path)
    names = sorted({(materials or {}).get(m, m) for m, *_ in parts})
    if "" in names:
        raise GlbError("a surface without a material: give it one of the catalogue")
    P, N, UV, T, M, at = [], [], [], [], [], 0
    for m, p, n, uv, t in parts:
        if n is None:                                       # flat faces: every triangle its own corners
            uv = uv[t].reshape(-1, 2) if uv is not None else None
            p, t = p[t].reshape(-1, 3), np.arange(3 * len(t)).reshape(-1, 3)
            f = np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]])
            n = np.repeat(f / np.maximum(np.linalg.norm(f, axis=1, keepdims=True), 1e-12), 3, 0)
        P.append(p), N.append(n), T.append(t + at), M.append(np.full(len(t), names.index((materials or {}).get(m, m))))
        UV.append(uv if uv is not None else np.zeros((len(p), 2)))
        at += len(p)
    if sum(map(len, T)) > HEAVY:
        raise GlbError(f"{sum(map(len, T))} triangles, at most {HEAVY}: the shape collides with its own mesh")
    return cdae.encode(np.concatenate(P), np.concatenate(T), normals=np.concatenate(N), uvs=np.concatenate(UV), material=names,
                       tri_materials=np.concatenate(M), object_name="shared")
