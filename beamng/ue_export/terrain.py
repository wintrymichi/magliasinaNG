"""Terrain -> Unreal Landscape: a 16-bit heightmap PNG, one 8-bit weightmap PNG per terrain layer, landscape.json.

The level's terrain is 8192 x 8192 vertices 1.5 m apart. Unreal's landscape sizes come from its component layout
(Epic's table of recommended sizes); the nearest one, 8129, is 63 vertices smaller. Rather than resample (which
blurs every road cut by a third of a square), a window of 8129 x 8129 vertices of the original grid is cut out,
placed so that the level's content (AI roads, shapes) lies as far as possible from its edges: the terrain has
0.6-2 km to spare around the playable area (config.py), so the 94 m left out are bare hills.

Unreal landscape height: world z = location.z + (v - 32768) / 128 * scale.z (cm), v the 16-bit value. With
scale.z = MAXH * 100 / 512 the 16 bits span the terrain's MAXH exactly as the .ter does (2.2 cm steps).
"""
import json
import os

import numpy as np
from PIL import Image

from . import coords

# Epic's recommended landscape sizes (vertices per side: quads per section x sections x components + 1)
UE_SIZES = (127, 253, 505, 1009, 2017, 4033, 8129)


def pick_size(n_needed):
    for s in UE_SIZES:
        if s >= n_needed:
            return s
    return UE_SIZES[-1]


def window(n, x0, y0, sq, size, centre):
    """(col0, row0) of a size x size window of the n x n grid whose middle is as near `centre` (x, y) as fits."""
    cx = int(round((centre[0] - x0) / sq)) - size // 2
    cy = int(round((centre[1] - y0) / sq)) - size // 2
    return int(np.clip(cx, 0, n - size)), int(np.clip(cy, 0, n - size))


def save_png16(path, a):
    Image.fromarray(np.ascontiguousarray(a, np.uint16)).save(path)   # PIL writes uint16 arrays as 16-bit grey


def export_terrain(level, out_dir, centre, size=None, log=print):
    """Writes out_dir/terrain/{heightmap.png, heightmap.r16, weights/<layer>.png, landscape.json}.
    centre: (x, y) in level metres the window is placed around; size: vertices per side (an Epic size) or None
    for the largest that fits."""
    h, layers, names, x0, y0, sq = level.terrain()
    n = h.shape[0]
    size = size or max(s for s in UE_SIZES if s <= n)
    c0, r0 = window(n, x0, y0, sq, size, centre)
    H = h[r0:r0 + size, c0:c0 + size][::-1]                 # row 0 = north (the top of the image)
    L = layers[r0:r0 + size, c0:c0 + size][::-1]
    tb = level.terrain_block()
    z0, maxh = float(tb["position"][2]), float(tb["maxHeight"])
    scale_z = maxh * 100.0 / 512.0
    zc = z0 + maxh / 2.0
    v = np.clip(np.round((H.astype(np.float64) - zc) * 100.0 / scale_z * 128.0 + 32768.0), 0, 65535).astype(np.uint16)
    d = os.path.join(out_dir, "terrain")
    os.makedirs(os.path.join(d, "weights"), exist_ok=True)
    save_png16(os.path.join(d, "heightmap.png"), v)
    v.astype("<u2").tofile(os.path.join(d, "heightmap.r16"))
    # west and north edges of the window in level metres
    x_west = x0 + c0 * sq
    y_north = y0 + (r0 + size - 1) * sq
    used = []
    for i, name in enumerate(names):
        m = (L == i)
        if not m.any():
            continue
        Image.fromarray((m * 255).astype(np.uint8)).save(os.path.join(d, "weights", f"{name}.png"))
        used.append({"name": name, "index": i, "share": round(float(m.mean()), 5),
                     "file": f"weights/{name}.png"})
    meta = {
        "size": size,
        "source": {"n": n, "col0": c0, "row0": r0, "x0": x0, "y0": y0, "square_m": sq, "z0": z0, "max_height_m": maxh},
        "level_bounds_m": {"x_west": x_west, "x_east": x_west + (size - 1) * sq,
                           "y_south": y_north - (size - 1) * sq, "y_north": y_north},
        "ue": {"location_cm": [x_west * coords.CM, -y_north * coords.CM, zc * coords.CM],
               "scale": [sq * coords.CM, sq * coords.CM, scale_z],
               "heightmap": "heightmap.png", "heightmap_r16": "heightmap.r16"},
        "layers": used,
        "height_range_m": [float(H.min()), float(H.max())],
    }
    json.dump(meta, open(os.path.join(d, "landscape.json"), "w"), indent=1)
    log(f"terrain: {size} x {size} from col {c0} row {r0}, {len(used)} layers, "
        f"heights {H.min():.1f}..{H.max():.1f} m")
    return meta
