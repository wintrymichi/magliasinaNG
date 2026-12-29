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
import re
import struct
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np

MIN_PX = 512
DXGI = {"bc4": 80, "bc5": 83, "bc7": 98, "bc7s": 99}      # UNORM; bc7s: BC7_UNORM_SRGB
BLOCK = {"bc4": 8, "bc5": 16, "bc7": 16, "bc7s": 16}
# material field -> format; the other maps of a stage stay PNG. emissiveMap: the signs that shine at night name one file as
# colour and as emissive, and without a format of its own that second use left 44 sign atlases of 2048 px, 5 of up to
# 1024 x 8192 and the lit windows (4096 px) as PNG: a shop front of Mendrisio with 17 of them took 569 ms (2026-12-23)
FORMATS = {"baseColorMap": "bc7s", "opacityMap": "bc4", "roughnessMap": "bc4", "metallicMap": "bc4",
           "ambientOcclusionMap": "bc4", "normalMap": "bc5", "emissiveMap": "bc7s"}
# materials of one zone's or one street's signs: not worth memory in the whole level (keep_materials leaves them out,
# roll_materials lists them: texwarm.lua loads their textures a page at a time shortly before their shape is made)
ROLL_MATERIALS = ("mp_shop_sign", "mp_shop_board", "mp_catene_sign")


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
            if name.startswith(ROLL_MATERIALS):
                continue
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


def roll_materials(level_dir, level_name, min_bytes=1 << 18):
    """{material: bytes of its textures} of the ROLL_MATERIALS with a texture of at least min_bytes."""
    pre = f"/levels/{level_name}/"
    out = {}
    for p in material_files(level_dir):
        for name, m in json.load(open(p, encoding="utf-8")).items():
            if not name.startswith(ROLL_MATERIALS) or not isinstance(m, dict):
                continue
            tex = {v for st in m.get("Stages") or [] for v in st.values() if isinstance(v, str) and v.startswith(pre)}
            files = [os.path.join(level_dir, *v[len(pre):].split("/")) for v in tex]
            sizes = [os.path.getsize(f) for f in files if os.path.isfile(f)]
            if sizes and max(sizes) >= min_bytes:
                out[name] = sum(sizes)
    return dict(sorted(out.items()))


def named_elsewhere(level_dir, level_name):
    """The level paths of the level's own PNGs that a text file other than the material files of art/ names: they stay."""
    ref = re.compile(rf"/?levels/{re.escape(level_name)}/[^\"'\s]+?\.png", re.I)
    mats, out = set(material_files(level_dir)), set()
    for dp, _, fs in os.walk(level_dir):
        for f in fs:
            p = os.path.join(dp, f)
            if f.lower().endswith((".json", ".cs", ".mis", ".lua", ".html")) and p not in mats:
                with open(p, encoding="utf-8", errors="replace") as h:
                    for line in h:
                        if ".png" in line:
                            out.update("/" + v.lstrip("/") for v in ref.findall(line))
    return out


def convert_level(level_dir, level_name, min_px=MIN_PX, workers=None, log=print, emissive=True, keep=()):
    """Converts the textures of a level folder; returns the counts. keep: level paths of PNGs that something beside the
    materials names, so that the file stays next to its DDS. emissive False: as before 2026-12-23, a texture that
    some material names as emissiveMap stays PNG (to compare in the game)."""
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
                        uses[v].add(FORMATS.get(k, "") if emissive or k != "emissiveMap" else "")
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
    for (src, _, _), v in zip(jobs, new):
        if v in keep:
            n["png_kept"] += 1
        else:
            os.remove(src)
    log("textures as dds:", dict(n), "%.0f s" % (time.time() - t0))
    return dict(n)


def missing_files(level_dir, level_name):
    """The textures of the level that a material of art/ names and that are not there."""
    pre, out = f"/levels/{level_name}/", set()
    for p in material_files(level_dir):
        with open(p, encoding="utf-8") as h:
            for m in json.load(h).values():
                for st in (m.get("Stages") or []) if isinstance(m, dict) else []:
                    out |= {v for v in st.values() if isinstance(v, str) and v.startswith(pre)
                            and v.lower().endswith((".png", ".jpg", ".dds"))
                            and not os.path.isfile(os.path.join(level_dir, *v[len(pre):].split("/")))}
    return sorted(out)


def textures_dds_step(root, report=None):
    """FINISH step, Malcantone only and the LAST one: every PNG of the level's own materials, whatever its size, as DDS.
    The game cooks a *.color/.data/.normal.png the first time it is drawn (one file a time, then a reload), and again after
    every new zip, because the launcher empties that cache. A second run finds no PNG and changes nothing."""
    from config import LEVEL_NAME
    lv = os.path.join(root, "levels", LEVEL_NAME)
    before = missing_files(lv, LEVEL_NAME)
    n = convert_level(lv, LEVEL_NAME, min_px=4, keep=named_elsewhere(lv, LEVEL_NAME))
    lost = sorted(set(missing_files(lv, LEVEL_NAME)) - set(before))
    if lost:
        raise RuntimeError(f"textures_dds: {len(lost)} textures are named and not there: {lost[:5]}")
    if report:
        with open(report, "w", encoding="utf-8") as f:
            json.dump(n, f, indent=1)
    return n


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("level", help="levels/<name>")
    ap.add_argument("--min-px", type=int, default=MIN_PX)
    ap.add_argument("--png-emissive", action="store_true", help="leave the textures of emissiveMap as PNG")
    ap.add_argument("--lists", action="store_true", help="write keep_mats.json and roll_mats.json again (Ticino's base)")
    a = ap.parse_args()
    name = os.path.basename(os.path.normpath(a.level))
    convert_level(a.level, name, a.min_px, emissive=not a.png_emissive)
    if a.lists:
        for f, v in (("keep_mats.json", keep_materials(a.level, name)[0]), ("roll_mats.json", roll_materials(a.level, name))):
            p = os.path.join(a.level, f)
            if os.path.lexists(p):
                os.remove(p)
            with open(p, "w", encoding="utf-8") as fo:
                json.dump(v, fo)


if __name__ == "__main__":
    sys.exit(main())
