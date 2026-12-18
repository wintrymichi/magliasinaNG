"""A minimal glTF 2.0 binary (.glb) writer for level shapes.

One mesh, one primitive per material: POSITION, NORMAL, TEXCOORD_0 and, where the shape has them, COLOR_0
(normalised unsigned bytes: the raw vertex colour bytes of the level, which Unreal reads back as the same 0..1
values in the material's VertexColor node). Materials carry only their name: the editor script assigns the
project's material instances by slot name (ue/Content/Python, see README.md).
"""
import json
import struct

import numpy as np

from . import coords

ARRAY_BUFFER, ELEMENT_ARRAY_BUFFER = 34962, 34963
FLOAT, UNSIGNED_BYTE, UNSIGNED_INT = 5126, 5121, 5125


def recentre_uvs(part):
    """Move the texture coordinates of each connected piece by whole tiles towards 0.

    The pipeline's tiling uvs run to +-3000 (world metres / tile size); Unreal stores uvs as 16-bit floats
    unless 'full precision uvs' is set, which at 2048 means steps of 2 tiles. Shifting each welded piece by
    an integer keeps every texture where it was."""
    n = len(part.V)
    if n == 0 or np.abs(part.UV).max() < 8:
        return part.UV
    lab = components(n, part.T)
    k = int(lab.max()) + 1
    lo = np.full((k, 2), np.inf)
    np.minimum.at(lo, lab, part.UV)
    return (part.UV - np.floor(lo)[lab]).astype(np.float32)


def components(n, T):
    """Connected-component label (0..k-1) of every vertex of a triangle list (numpy only: hooking + pointer
    jumping, about log n rounds)."""
    T = np.asarray(T, np.int64)
    a = np.concatenate([T[:, 0], T[:, 1]])
    b = np.concatenate([T[:, 1], T[:, 2]])
    p = np.arange(n, dtype=np.int64)
    while True:
        pa, pb = p[a], p[b]
        lo, hi = np.minimum(pa, pb), np.maximum(pa, pb)
        d = lo != hi
        if not d.any():
            break
        np.minimum.at(p, hi[d], lo[d])
        while True:                                   # pointer jumping until every vertex points at a root
            q = p[p]
            if np.array_equal(q, p):
                break
            p = q
    _, lab = np.unique(p, return_inverse=True)
    return lab


class _Buf:
    def __init__(self):
        self.data = bytearray()
        self.views = []
        self.accessors = []

    def add(self, arr, ctype, atype, target, normalized=False, minmax=False):
        arr = np.ascontiguousarray(arr)
        while len(self.data) % 4:
            self.data.append(0)
        off = len(self.data)
        self.data += arr.tobytes()
        self.views.append({"buffer": 0, "byteOffset": off, "byteLength": arr.nbytes, "target": target})
        acc = {"bufferView": len(self.views) - 1, "componentType": ctype, "count": int(arr.shape[0]), "type": atype}
        if normalized:
            acc["normalized"] = True
        if minmax:
            acc["min"] = [float(v) for v in arr.min(0)]
            acc["max"] = [float(v) for v in arr.max(0)]
        self.accessors.append(acc)
        return len(self.accessors) - 1


def write_glb(path, shape, name="mesh", origin=(0.0, 0.0, 0.0)):
    """shape: {material: shapes.Part} in BeamNG metres; origin (BeamNG metres) is subtracted from the positions.
    Returns the number of triangles written."""
    buf = _Buf()
    prims, mats = [], []
    tris = 0
    o = np.asarray(origin, np.float64)
    flip = coords.gltf_mirrors()
    for mat in sorted(shape):
        p = shape[mat]
        if len(p.T) == 0:
            continue
        V = coords.to_gltf(p.V.astype(np.float64) - o).astype(np.float32)
        N = coords.to_gltf(p.N).astype(np.float32)
        nn = np.linalg.norm(N, axis=1, keepdims=True)
        N = np.where(nn > 1e-8, N / np.maximum(nn, 1e-8), np.array([0, 1, 0], np.float32)).astype(np.float32)
        UV = recentre_uvs(p).copy()
        UV[:, 1] = 1.0 - UV[:, 1]                           # Collada v up -> glTF v down
        T = p.T[:, ::-1] if flip else p.T
        attrs = {"POSITION": buf.add(V, FLOAT, "VEC3", ARRAY_BUFFER, minmax=True),
                 "NORMAL": buf.add(N, FLOAT, "VEC3", ARRAY_BUFFER),
                 "TEXCOORD_0": buf.add(UV.astype(np.float32), FLOAT, "VEC2", ARRAY_BUFFER)}
        if p.C is not None:
            attrs["COLOR_0"] = buf.add(p.C.astype(np.uint8), UNSIGNED_BYTE, "VEC4", ARRAY_BUFFER, normalized=True)
        idx = buf.add(np.ascontiguousarray(T, np.uint32).ravel(), UNSIGNED_INT, "SCALAR", ELEMENT_ARRAY_BUFFER)
        mats.append({"name": mat, "pbrMetallicRoughness": {"baseColorFactor": [1, 1, 1, 1], "metallicFactor": 0,
                                                           "roughnessFactor": 1}})
        prims.append({"attributes": attrs, "indices": idx, "material": len(mats) - 1, "mode": 4})
        tris += len(T)
    if not prims:
        return 0
    doc = {"asset": {"version": "2.0", "generator": "magliasinaNG ue_export"},
           "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"name": name, "mesh": 0}],
           "meshes": [{"name": name, "primitives": prims}], "materials": mats,
           "buffers": [{"byteLength": len(buf.data)}], "bufferViews": buf.views, "accessors": buf.accessors}
    js = json.dumps(doc, separators=(",", ":")).encode("utf-8")
    js += b" " * (-len(js) % 4)
    bin_ = bytes(buf.data) + b"\0" * (-len(buf.data) % 4)
    with open(path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(bin_)))
        f.write(struct.pack("<II", len(js), 0x4E4F534A))
        f.write(js)
        f.write(struct.pack("<II", len(bin_), 0x004E4942))
        f.write(bin_)
    return tris
