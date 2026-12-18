"""Reader of BeamNG binary shapes (.cdae, TSShape v31), as the v3.2 release ships them.

The msgpack subset and the decoder are copied from beamng/pipeline/cdae.py of the `optimization` branch, itself
from BeamNG.Earth (c) 2026 TecnaGamer, MIT licence (github.com/TecnaGamer/BeamNG.Earth, server/cdae.py). Only the
reading half is kept, so ue_export needs nothing but numpy. See that file for the layout of the format.

Conventions of the compiled shapes: triangles are wound clockwise seen from outside, texture v is flipped
(v_cdae = 1 - v_dae), one primitive per material (start, count, matIndex | 0x20000000).
"""
import struct

import numpy as np


SHAPE_VERSION = 31
PRIM_MATERIAL_MASK = 0x0FFFFFFF
SHAPE_VECTORS = ("nodes", "objects", "subShapeFirstNode", "subShapeFirstObject", "subShapeNumNodes",
                 "subShapeNumObjects", "defaultRotations", "defaultTranslations", "nodeRotations",
                 "nodeTranslations", "nodeUniformScales", "nodeAlignedScales", "nodeArbitraryScaleFactors",
                 "nodeArbitraryScaleRots", "groundTranslations", "groundRotations", "objectStates",
                 "triggers", "details")
# Element sizes of the shape vectors (an empty vector still states its element size).
SHAPE_VECTOR_ELEM = dict(zip(SHAPE_VECTORS, (20, 24, 4, 4, 4, 4, 8, 12, 8, 12, 4, 12, 12, 8, 12, 8, 12, 8, 52)))
MESH_VECTORS = ("verts", "tverts", "tverts2", "colors", "norms", "encodedNorms", "primitives",
                "indices", "tangents")


class CdaeError(ValueError):
    pass


_FIXED = {0xCC: ">B", 0xCD: ">H", 0xCE: ">I", 0xCF: ">Q", 0xD0: ">b", 0xD1: ">h", 0xD2: ">i", 0xD3: ">q",
          0xCA: ">f", 0xCB: ">d"}


def unpack_one(b, i):
    """Decode one msgpack value at b[i]; returns (value, next index)."""
    t = b[i]
    if t <= 0x7F:
        return t, i + 1
    if t >= 0xE0:
        return t - 256, i + 1
    if t in _FIXED:
        fmt = _FIXED[t]
        n = struct.calcsize(fmt)
        return struct.unpack_from(fmt, b, i + 1)[0], i + 1 + n
    if 0xA0 <= t <= 0xBF or t in (0xD9, 0xDA, 0xDB):
        if t <= 0xBF:
            n, s = t & 31, i + 1
        else:
            L = {0xD9: 1, 0xDA: 2, 0xDB: 4}[t]
            n, s = int.from_bytes(b[i + 1:i + 1 + L], "big"), i + 1 + L
        return bytes(b[s:s + n]).decode("utf-8", "replace"), s + n
    if t in (0xC4, 0xC5, 0xC6):
        L = {0xC4: 1, 0xC5: 2, 0xC6: 4}[t]
        n, s = int.from_bytes(b[i + 1:i + 1 + L], "big"), i + 1 + L
        return bytes(b[s:s + n]), s + n
    if 0x90 <= t <= 0x9F or t in (0xDC, 0xDD):
        if t <= 0x9F:
            n, i = t & 15, i + 1
        else:
            L = 2 if t == 0xDC else 4
            n, i = int.from_bytes(b[i + 1:i + 1 + L], "big"), i + 1 + L
        a = []
        for _ in range(n):
            v, i = unpack_one(b, i)
            a.append(v)
        return a, i
    if 0x80 <= t <= 0x8F or t in (0xDE, 0xDF):
        if t <= 0x8F:
            n, i = t & 15, i + 1
        else:
            L = 2 if t == 0xDE else 4
            n, i = int.from_bytes(b[i + 1:i + 1 + L], "big"), i + 1 + L
        d = {}
        for _ in range(n):
            k, i = unpack_one(b, i)
            v, i = unpack_one(b, i)
            d[k] = v
        return d, i
    if t == 0xC0:
        return None, i + 1
    if t in (0xC2, 0xC3):
        return t == 0xC3, i + 1
    raise CdaeError(f"unsupported msgpack type 0x{t:02x} at {i}")



# --- reader ---------------------------------------------------------------------------
class _Stream:
    def __init__(self, b, i):
        self.b, self.i = b, i

    def next(self):
        if self.i >= len(self.b):
            raise CdaeError("truncated body")
        v, self.i = unpack_one(self.b, self.i)
        return v

    def int(self):
        v = self.next()
        if isinstance(v, float) and v == int(v):
            v = int(v)
        if not isinstance(v, int) or isinstance(v, bool):
            raise CdaeError(f"expected int, got {v!r}")
        return v

    def float(self):
        v = self.next()
        if not isinstance(v, (int, float)) or isinstance(v, bool):
            raise CdaeError(f"expected number, got {v!r}")
        return float(v)

    def floats(self, n):
        v = self.next()
        if not isinstance(v, list) or len(v) != n:
            raise CdaeError(f"expected {n} numbers, got {v!r}")
        return [float(x) for x in v]

    def vector(self):
        n, size, data = self.int(), self.int(), self.next()
        if not isinstance(data, bytes) or len(data) != n * size:
            raise CdaeError(f"bad vector ({n} x {size}, {type(data).__name__})")
        return n, size, data


def read(path):
    """Decode a v31 shape into a dict of plain values (vectors as (count, elemSize, bytes))."""
    with open(path, "rb") as f:
        b = f.read()
    return decode(b)


def decode(b):
    if len(b) < 8:
        raise CdaeError("file too short")
    version, hsize = struct.unpack_from("<II", b)
    if version & 0xFF != SHAPE_VERSION:
        raise CdaeError(f"unsupported shape version word 0x{version:08x}")
    header, end = unpack_one(b, 8)
    if end != 8 + hsize or not isinstance(header, dict):
        raise CdaeError("bad header")
    if header.get("compression"):
        raise CdaeError("compressed bodies are not supported")
    if header.get("bodysize") != len(b) - end:
        raise CdaeError(f"body size {len(b) - end} != header bodysize {header.get('bodysize')}")
    s = _Stream(b, end)
    out = {"version": version, "header": header}
    out["smallestVisibleSize"] = s.float()
    out["smallestVisibleDL"] = s.int()
    out["radius"] = s.float()
    out["tubeRadius"] = s.float()
    out["center"] = s.floats(3)
    out["bounds"] = s.floats(6)
    for name in SHAPE_VECTORS:
        out[name] = s.vector()
    out["names"] = [s.next() for _ in range(s.int())]
    meshes = []
    for _ in range(s.int()):
        m = {"type": s.int()}
        if m["type"] == 4:                  # null mesh
            meshes.append(m)
            continue
        if m["type"] != 0:
            raise CdaeError(f"mesh type {m['type']} not supported")
        m["numFrames"], m["numMatFrames"], m["parentMesh"] = s.int(), s.int(), s.int()
        m["bounds"], m["center"], m["radius"] = s.floats(6), s.floats(3), s.float()
        for name in MESH_VECTORS:
            m[name] = s.vector()
        m["vertsPerFrame"], m["flags"] = s.int(), s.int()
        meshes.append(m)
    out["meshes"] = meshes
    out["numSequences"] = s.int()
    if out["numSequences"]:
        raise CdaeError("sequences are not supported")
    mats = []
    for _ in range(s.int()):
        mats.append({"name": s.next(), "flags": s.int(), "reflectanceMap": s.int(), "bumpMap": s.int(),
                     "detailMap": s.int(), "detailScale": s.float(), "reflectionAmount": s.float()})
    out["materials"] = mats
    if s.i != len(b):
        raise CdaeError(f"{len(b) - s.i} trailing bytes")
    return out


def mesh_arrays(m):
    """numpy views of a decoded standard mesh: verts (n,3), tverts (n,2), norms (n,3),
    tangents (n,4), indices (k,), primitives (p,3)."""
    def arr(name, dtype, cols):
        n, size, data = m[name]
        a = np.frombuffer(data, dtype=dtype)
        return a.reshape(n, cols) if cols else a
    return {"verts": arr("verts", "<f4", 3), "tverts": arr("tverts", "<f4", 2),
            "tverts2": arr("tverts2", "<f4", 2), "norms": arr("norms", "<f4", 3),
            "tangents": arr("tangents", "<f4", 4), "indices": arr("indices", "<u4", None),
            "primitives": arr("primitives", "<i4", 3)}
