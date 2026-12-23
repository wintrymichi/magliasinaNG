"""The level's own PNG textures as block-compressed DDS with their mipmaps.

A PNG map is decoded, and its mipmaps made, in the frame in which the first object that uses it is made, and again when
all the objects that used it had gone: ~250 ms for the 4096 px atlases of the houses made by hand (colour + opacity),
~90 ms for the 2048 px ones (in the game, 2026-12-23, ti_0_m1). A DDS is read as it is and takes a quarter (BC7) of
the video memory or less.

    python textures_dds.py <level folder> [--min-px 512]

Every PNG that a material of art/ (not art/terrains/) names is converted when both sides are powers of two and the longer
one is at least MIN_PX; the materials then name the .dds and the PNG goes, unless something else still names it.
"""
import argparse
import collections
import json
import os
import struct
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np

MIN_PX = 512
DXGI = {"bc4": 80, "bc5": 83, "bc7": 98, "bc7s": 99}      # UNORM; bc7s: BC7_UNORM_SRGB
BLOCK = {"bc4": 8, "bc5": 16, "bc7": 16, "bc7s": 16}
# material field -> format; the other maps of a stage stay PNG
FORMATS = {"baseColorMap": "bc7s", "opacityMap": "bc4", "roughnessMap": "bc4", "metallicMap": "bc4",
           "ambientOcclusionMap": "bc4", "normalMap": "bc5"}


def power_of_two(n):
    return n >= 4 and n & (n - 1) == 0


def halve(a):
    """The next mipmap of an uint8 image (h, w, c): the mean of 2 x 2 (or 2 x 1) pixels."""
    h, w = a.shape[:2]
    fy, fx = (2 if h > 1 else 1), (2 if w > 1 else 1)
    s = a.reshape(h // fy, fy, w // fx, fx, -1).sum((1, 3), dtype=np.uint16)
    return ((s + fy * fx // 2) // (fy * fx)).astype(np.uint8)


def compress(a, fmt):
    """The blocks of one RGBA uint8 image; sides under 4 px are filled up to a block."""
    import etcpak
    h, w = a.shape[:2]
    if h < 4 or w < 4:
        a = np.pad(a, ((0, max(0, 4 - h)), (0, max(0, 4 - w)), (0, 0)), mode="edge")
        h, w = a.shape[:2]
    buf = np.ascontiguousarray(a).tobytes()
    if fmt.startswith("bc7"):
        return etcpak.compress_bc7(buf, w, h)
    return (etcpak.compress_bc4 if fmt == "bc4" else etcpak.compress_bc5)(buf, w, h)


def dds(a, fmt):
    """The bytes of a DDS (DX10 header) of an RGBA uint8 image, with all its mipmaps."""
    h, w = a.shape[:2]
    mips = []
    while True:
        mips.append(compress(a, fmt))
        if a.shape[0] == 1 and a.shape[1] == 1:
            break
        a = halve(a)
    assert len(mips[0]) == ((w + 3) // 4) * ((h + 3) // 4) * BLOCK[fmt], (fmt, w, h, len(mips[0]))
    head = struct.pack("<4sIIIIIII44x", b"DDS ", 124, 0x1 | 0x2 | 0x4 | 0x1000 | 0x20000 | 0x80000, h, w, len(mips[0]), 0,
                       len(mips))
    head += struct.pack("<II4sIIIII", 32, 0x4, b"DX10", 0, 0, 0, 0, 0)
    head += struct.pack("<IIII4x", 0x1000 | 0x8 | 0x400000, 0, 0, 0)
    head += struct.pack("<IIIII", DXGI[fmt], 3, 0, 1, 0)
    return head + b"".join(mips)


def convert_file(job):
    src, dst, fmt = job
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    a = np.asarray(Image.open(src).convert("RGBA"))
    data = dds(a, fmt)
    tmp = dst + ".tmp"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, dst)
    return len(data)


def material_files(level_dir):
    for dp, _, fs in os.walk(os.path.join(level_dir, "art")):
        if os.path.relpath(dp, level_dir).replace(os.sep, "/").startswith("art/terrains"):
            continue
        for f in fs:
            if f.endswith("materials.json"):
                yield os.path.join(dp, f)


def keep_materials(level_dir, level_name, min_bytes=2 << 20, max_bytes=1000 << 20):
    """The materials that together name every DDS of at least min_bytes of the level's art, the fewest files each again
    (a texture is shared by its path), the largest textures first up to max_bytes: Ticino's streamer keeps them loaded
    (texwarm.lua), reading a 22 MB atlas cost 50-75 ms in the frame of its first house. Returns (names, bytes)."""
    pre = f"/levels/{level_name}/"
    size, by_mat = {}, {}
    for p in material_files(level_dir):
        for name, m in json.load(open(p, encoding="utf-8")).items():
            for st in (m.get("Stages") or []) if isinstance(m, dict) else []:
                for v in st.values():
                    if isinstance(v, str) and v.startswith(pre) and v.lower().endswith(".dds"):
                        if v not in size:
                            f = os.path.join(level_dir, *v[len(pre):].split("/"))
                            size[v] = os.path.getsize(f) if os.path.isfile(f) else 0
                        if size[v] >= min_bytes:
                            by_mat.setdefault(name, set()).add(v)
    names, have, total = [], set(), 0
    for name, tex in sorted(by_mat.items(), key=lambda t: (-sum(size[v] for v in t[1]), t[0])):
        new = tex - have
        add = sum(size[v] for v in new)
        if new and total + add <= max_bytes:
            names.append(name)
            have |= new
            total += add
    return names, total


def convert_level(level_dir, level_name, min_px=MIN_PX, workers=None, log=print):
    """Converts the textures of a level folder; returns the counts."""
    from PIL import Image
    t0 = time.time()
    pre = f"/levels/{level_name}/"
    files = {}
    uses = collections.defaultdict(set)          # level path of a PNG -> formats asked for ("" = a use left as it is)
    for p in material_files(level_dir):
        files[p] = json.load(open(p, encoding="utf-8"))
        for m in files[p].values():
            stages = m.get("Stages") if isinstance(m, dict) else None
            for st in stages or []:
                for k, v in st.items():
                    if isinstance(v, str) and v.startswith(pre) and v.lower().endswith(".png"):
                        uses[v].add(FORMATS.get(k, ""))
    jobs, new = [], {}
    n = collections.Counter()
    for v, fmts in sorted(uses.items()):
        src = os.path.join(level_dir, *v[len(pre):].split("/"))
        fmt = next(iter(fmts))
        if len(fmts) != 1 or not fmt or not os.path.isfile(src):
            n["left"] += 1
            continue
        with Image.open(src) as im:
            w, h = im.size
        if not (power_of_two(w) and power_of_two(h) and max(w, h) >= min_px):
            n["small_or_odd"] += 1
            continue
        jobs.append((src, src[:-4] + ".dds", fmt))
        new[v] = v[:-4] + ".dds"
        n["png_bytes"] += os.path.getsize(src)
    with ProcessPoolExecutor(workers or min(4, os.cpu_count() or 1)) as ex:
        n["dds_bytes"] = sum(ex.map(convert_file, jobs))
    n["textures"] = len(jobs)
    for p, d in files.items():
        hit = False
        for m in d.values():
            for st in (m.get("Stages") or []) if isinstance(m, dict) else []:
                for k, v in st.items():
                    if isinstance(v, str) and v in new:
                        st[k], hit = new[v], True
        if hit:
            os.remove(p)                         # a hard link to a cached copy is not written through
            with open(p, "w", encoding="utf-8") as f:
                json.dump(d, f, indent=1)
            n["material_files"] += 1
    for src, _, _ in jobs:
        os.remove(src)
    log("textures as dds:", dict(n), "%.0f s" % (time.time() - t0))
    return dict(n)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("level", help="levels/<name>")
    ap.add_argument("--min-px", type=int, default=MIN_PX)
    a = ap.parse_args()
    convert_level(a.level, os.path.basename(os.path.normpath(a.level)), a.min_px)


if __name__ == "__main__":
    sys.exit(main())
