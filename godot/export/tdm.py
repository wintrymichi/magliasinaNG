"""The mesh file of the exported package (.tdm, godot/FORMAT.md): writer and reader."""
import json
import struct

import numpy as np

ARRAYS = (("pos", "<f4", 3), ("normal", "<f4", 3), ("uv", "<f4", 2), ("uv2", "<f4", 2), ("color", "u1", 4), ("marks", "u1", 4), ("index", "<u4", 0))
# steps the floats are rounded to: their last bits then are zero and the package compresses better. A quarter of a millimetre at most
# (road overlays lie 4 mm apart), a quarter of a pixel in a picture of 4096
STEPS = {"pos": 2048, "normal": 1024, "uv": 16384, "uv2": 16384}


def encode(lods):
    """lods: [{"end_m": m, "surfaces": [{"material", "pos", "index", and "normal", "uv", "uv2", "color", "marks" or None}]}], finest first."""
    data, out = bytearray(), []
    for lod in lods:
        surfaces = []
        for s in lod["surfaces"]:
            head = {"material": s["material"], "verts": len(s["pos"]), "indices": int(np.size(s["index"]))}
            for name, dtype, _ in ARRAYS:
                a = s.get(name)
                head[name] = None if a is None else len(data)
                if a is not None:
                    if name in STEPS:
                        a = np.round(np.asarray(a, "f8") * STEPS[name]) / STEPS[name] + 0.0
                    data += np.ascontiguousarray(a, dtype).tobytes()
            surfaces.append(head)
        out.append({"end_m": round(float(lod["end_m"]), 1), "surfaces": surfaces})
    head = json.dumps({"lods": out}, separators=(",", ":")).encode()
    head += b" " * (-len(head) % 4)
    return b"TDM1" + struct.pack("<I", len(head)) + head + bytes(data)


def decode(b):
    if b[:4] != b"TDM1":
        raise ValueError("not a TDM1 mesh")
    n = struct.unpack_from("<I", b, 4)[0]
    d = json.loads(b[8:8 + n])
    for lod in d["lods"]:
        for s in lod["surfaces"]:
            for name, dtype, cols in ARRAYS:
                if s.setdefault(name, None) is not None:
                    k = s["indices"] if name == "index" else s["verts"] * cols
                    a = np.frombuffer(b, dtype, k, 8 + n + s[name])
                    s[name] = a if name == "index" else a.reshape(-1, cols)
    return d
