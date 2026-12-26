"""Read a level shape (.cdae as the release ships it, or the pipeline's .dae) into plain arrays.

Every reader returns a Shape: {material: Part}, in the pipeline's own convention, whatever the file was:
  V  (n, 3) float32  positions in metres, shape space (x east, y north, z up, as the DAE)
  N  (n, 3) float32  normals
  UV (n, 2) float32  texture coordinates as in the DAE (v not flipped)
  C  (n, 4) uint8    vertex colours (RGBA), or None when every vertex is white
  T  (k, 3) int32    triangles wound counter-clockwise seen from outside (the DAE winding)
Only the most detailed level of a shape is read: Unreal makes its own levels (Nanite or auto LODs).
"""
import re
from dataclasses import dataclass

import numpy as np

from . import cdae_read


@dataclass
class Part:
    V: np.ndarray
    N: np.ndarray
    UV: np.ndarray
    C: object
    T: np.ndarray


def merge_parts(parts):
    """One Part from several (their vertex arrays end to end)."""
    if len(parts) == 1:
        return parts[0]
    off = np.cumsum([0] + [len(p.V) for p in parts[:-1]])
    C = None
    if any(p.C is not None for p in parts):
        C = np.concatenate([p.C if p.C is not None else np.full((len(p.V), 4), 255, np.uint8) for p in parts])
    return Part(np.concatenate([p.V for p in parts]), np.concatenate([p.N for p in parts]),
                np.concatenate([p.UV for p in parts]), C,
                np.concatenate([p.T + o for p, o in zip(parts, off)]).astype(np.int32))


# ------------------------------------------------------------------ .cdae
def _quat16(q):
    x, y, z, w = (np.asarray(q, np.float64) / 32767.0)
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def _node_transforms(d):
    """(rotation 3x3, translation) of every node in shape space (the parent chain applied)."""
    n, _, b = d["nodes"]
    nodes = np.frombuffer(b, "<i4").reshape(n, 5) if n else np.zeros((0, 5), np.int32)
    rots = np.frombuffer(d["defaultRotations"][2], "<i2").reshape(-1, 4)
    trans = np.frombuffer(d["defaultTranslations"][2], "<f4").reshape(-1, 3)
    out = {}

    def get(i):
        if i in out:
            return out[i]
        R, t = _quat16(rots[i]), trans[i].astype(np.float64)
        parent = int(nodes[i, 1])
        if parent >= 0:
            Rp, tp = get(parent)
            R, t = Rp @ R, Rp @ t + tp
        out[i] = (R, t)
        return out[i]

    for i in range(n):
        get(i)
    return out


def read_cdae(path):
    d = cdae_read.read(path)
    names = d["names"]
    mats = [m["name"] for m in d["materials"]]
    nd, _, b = d["details"]
    details = np.frombuffer(b, "<i4").reshape(nd, 13) if nd else np.zeros((0, 13), np.int32)
    sizes = details[:, 3].copy().view("<f4") if nd else np.zeros(0, np.float32)
    # the drawn detail levels: a sub-shape of their own (>= 0) and a size >= 0 (collision levels are -1)
    drawn = [i for i in range(nd) if details[i, 1] >= 0 and sizes[i] >= 0
             and not names[details[i, 0]].lower().startswith(("collision", "colmesh", "los"))]
    if not drawn:
        return {}
    best = max(drawn, key=lambda i: sizes[i])
    level = int(details[best, 2])
    no, _, b = d["objects"]
    objects = np.frombuffer(b, "<i4").reshape(no, 6) if no else np.zeros((0, 6), np.int32)
    xf = _node_transforms(d)
    found = {}
    for nameIndex, numMeshes, start, node, _sib, _dec in objects:
        oname = names[nameIndex].lower()
        if oname.startswith(("colmesh", "collision", "los")) or level >= numMeshes:
            continue
        m = d["meshes"][start + level]
        if m.get("type") != 0:
            continue
        a = cdae_read.mesh_arrays(m)
        V = a["verts"].astype(np.float64)
        N = a["norms"].astype(np.float64)
        if node >= 0 and node in xf:
            R, t = xf[node]
            if not np.allclose(R, np.eye(3)) or np.any(t != 0):
                V = V @ R.T + t
                N = N @ R.T
        UV = a["tverts"].copy()
        UV[:, 1] = 1.0 - UV[:, 1]
        cn, _, cb = m["colors"]
        C = np.frombuffer(cb, np.uint8).reshape(cn, 4) if cn == len(V) else None
        I = a["indices"]
        for start_i, count, mat in a["primitives"]:
            mi = int(mat) & cdae_read.PRIM_MATERIAL_MASK
            T = I[start_i:start_i + count].reshape(-1, 3)[:, ::-1]           # clockwise -> counter-clockwise
            used = np.unique(T)
            remap = np.full(len(V), -1, np.int64)
            remap[used] = np.arange(len(used))
            p = Part(V[used].astype(np.float32), N[used].astype(np.float32), UV[used].astype(np.float32),
                     None if C is None else C[used].copy(), remap[T].astype(np.int32))
            found.setdefault(mats[mi] if mi < len(mats) else f"mat{mi}", []).append(p)
    return _finish(found)


# ------------------------------------------------------------------ .dae (pipeline output, bng.MeshBuilder)
_NODE = re.compile(r'<node id="([^"]*)" name="([^"]*)" type="NODE"><instance_geometry url="#([^"]+)"')
_GEOM = re.compile(r'<geometry id="([^"]+)"[^>]*>(.*?)</geometry>', re.S)
_SRC = re.compile(r'<source id="([^"]+)"><float_array id="[^"]+" count="\d+">([^<]*)</float_array>')
_TRI = re.compile(r'<triangles material="([^"]+)" count="\d+">(.*?)<p>([^<]*)</p></triangles>', re.S)
_INP = re.compile(r'<input semantic="(\w+)" source="#([^"]+)" offset="(\d+)"')
_MAT = re.compile(r'<material id="([^"]+)" name="([^"]+)"')


def read_dae(path):
    """The DAE files the pipeline writes (bng.MeshBuilder.write_dae): one geometry per detail level, nodes
    '<name>_a<size>'; the largest size is read. Other Collada files are not supported (use Blender)."""
    text = open(path, encoding="utf-8").read()
    mat_name = {m.group(1): m.group(2) for m in _MAT.finditer(text)}
    nodes = [(int(re.search(r"(\d+)$", nm).group(1)) if re.search(r"(\d+)$", nm) else 0, gid)
             for _, nm, gid in _NODE.findall(text) if not nm.lower().startswith(("colmesh", "collision"))]
    if not nodes:
        return {}
    gid = max(nodes)[1]
    geoms = {g.group(1): g.group(2) for g in _GEOM.finditer(text)}
    g = geoms[gid]
    src = {k: np.array(v.split(), np.float64) for k, v in _SRC.findall(g)}
    V = src[f"{gid}-p"].reshape(-1, 3)
    N = src[f"{gid}-n"].reshape(-1, 3) if f"{gid}-n" in src else np.zeros_like(V)
    UVa = src[f"{gid}-t"].reshape(-1, 2) if f"{gid}-t" in src else np.zeros((len(V), 2))
    Ca = src[f"{gid}-c"].reshape(-1, 4) if f"{gid}-c" in src else None
    found = {}
    for mat, inputs, p in _TRI.findall(g):
        inp = {sem: int(off) for sem, _, off in _INP.findall(inputs)}
        stride = max(inp.values()) + 1
        idx = np.array(p.split(), np.int64).reshape(-1, stride)
        vi = idx[:, inp["VERTEX"]]
        ni = idx[:, inp.get("NORMAL", inp["VERTEX"])]
        ti = idx[:, inp.get("TEXCOORD", inp["VERTEX"])]
        ci = idx[:, inp["COLOR"]] if "COLOR" in inp and Ca is not None else None
        # one output vertex per distinct corner (position, normal, uv, colour) combination
        key = np.stack([vi, ni, ti, ci if ci is not None else vi], 1)
        uniq, inv = np.unique(key, axis=0, return_inverse=True)
        C = None
        if ci is not None:
            C = np.clip(np.round(Ca[uniq[:, 3]] * 255), 0, 255).astype(np.uint8)
        part = Part(V[uniq[:, 0]].astype(np.float32), N[uniq[:, 1]].astype(np.float32),
                    UVa[uniq[:, 2]].astype(np.float32), C, inv.reshape(-1, 3).astype(np.int32))
        found.setdefault(mat_name.get(mat, mat.removesuffix("-mat")), []).append(part)
    return _finish(found)


def _finish(found):
    out = {}
    for mat, parts in found.items():
        p = merge_parts(parts)
        if p.C is not None and (p.C == 255).all():
            p.C = None
        out[mat] = p
    return out


def read_shape(path):
    if path.lower().endswith(".cdae"):
        return read_cdae(path)
    if path.lower().endswith(".dae"):
        return read_dae(path)
    raise ValueError(f"unsupported shape file {path}")


def read_shapes(paths):
    """One Shape from the files of a shape that the pipeline cut into pieces (perf_stream.py), or from its only file."""
    if len(paths) == 1:
        return read_shape(paths[0])
    found = {}
    for p in paths:
        for mat, part in read_shape(p).items():
            found.setdefault(mat, []).append(part)
    return _finish(found)


def bounds(shape):
    """(min xyz, max xyz) of a shape in shape space, or None when it is empty."""
    vs = [p.V for p in shape.values() if len(p.V)]
    if not vs:
        return None
    return (np.min([v.min(0) for v in vs], 0), np.max([v.max(0) for v in vs], 0))
