#!/usr/bin/env python3
"""The ground of the minimap: where the lakes are, and the whole map at 24 m a pixel for what is not read yet and for the jet's height.

    python godot/export/map/ground.py <zip or folder with levels/ticino> [--out godot/game/ui/map/ground.bin]

Near the car the game paints the ground itself from the terrain tiles (ui/map/map_ground.gd). Two things come from here:
- the lakes: the level's WaterBlocks, flat boxes; water is where the terrain lies below the box. ticino_base_1.zip has them;
- the far picture, out of the level's own map (beamng/ticino/worldmap.py, map/2/<i>_<j>.jpg, 12 m a pixel): its roads are taken out and its
  colours turned back into what the minimap paints with: meadow, wood, water, shade.
Needs numpy, scipy, Pillow.

File: "MGRD", int32 version, int32 lakes, for each 5 float32 (west, south, east, north in map metres, altitude); float32 west and north edge of the
far picture, float32 m a pixel, int32 tiles, for each int16 column, int16 row from the NORTH, int32 first byte after the table, int32 bytes;
then the tiles, WebP, PX + 2 wide (one pixel of the neighbours round it) and four planes high: meadow, wood, water, shade (128 is flat).
"""
import argparse, glob, io, json, os, re, struct, zipfile
import numpy as np
from PIL import Image
from scipy.ndimage import binary_dilation, distance_transform_edt, gaussian_filter, median_filter

HERE = os.path.dirname(os.path.abspath(__file__))
ORIGIN = (-7230.0, -4731.0)          # the corner of tile 0_0 in the level
PX, SRC = 256, 512
WATER = "levels/ticino/main/MissionGroup/level_objects/Water/items.level.json"


def step(a, b, v):
    t = np.clip((v - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def planes(rgb):
    """The map's colours -> meadow, wood, water, shade (0..1), half the size."""
    c = rgb.astype(np.float32)
    r, g, b = c[..., 0], c[..., 1], c[..., 2]
    # roads and their edges: orange, or a thin line much lighter than round it
    lum = c.mean(-1)
    road = (r - b > 75) & (r > g + 12) | (lum - median_filter(lum, 9) > 16)
    road = binary_dilation(road, iterations=1)
    i, j = distance_transform_edt(road, return_distances=False, return_indices=True)
    c = gaussian_filter(c[i, j], (1.0, 1.0, 0))
    r, g, b = c[..., 0], c[..., 1], c[..., 2]
    lum = c.mean(-1) + 1e-3
    water = step(0.16, 0.34, (b - r) / lum)
    veg = step(0.03, 0.11, (g - (r + b) / 2) / lum) * (1 - water)
    yellow = step(0.06, 0.24, (r - b) / lum)
    meadow, wood = veg * yellow, veg * (1 - yellow)
    flat = 103 * wood + 168 * meadow + 178 * np.clip(1 - wood - meadow, 0, 1)
    shade = np.clip(0.5 * lum / flat, 0, 1) * (1 - water) + 0.5 * water
    a = np.stack([meadow, wood, water, shade])
    h, w = a.shape[1] // 2, a.shape[2] // 2
    return a[:, :h * 2, :w * 2].reshape(4, h, 2, w, 2).mean((2, 4))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src")
    ap.add_argument("--out", default=os.path.join(HERE, "..", "..", "game", "ui", "map", "ground.bin"))
    a = ap.parse_args()
    if os.path.isdir(a.src):
        names = [os.path.relpath(f, a.src).replace(os.sep, "/") for f in glob.glob(a.src + "/levels/ticino/map/2/*.jpg")]
        get = lambda n: open(os.path.join(a.src, n), "rb").read()                  # noqa: E731
    else:
        z = zipfile.ZipFile(a.src)
        names, get = z.namelist(), z.read
    lakes = []
    for l in get(WATER).decode().splitlines():
        o = json.loads(l) if '"WaterBlock"' in l else None
        if o:
            (x, y, h), (w, d) = o["position"], o["scale"][:2]
            lakes.append((x - w / 2 - ORIGIN[0], y - d / 2 - ORIGIN[1], x + w / 2 - ORIGIN[0], y + d / 2 - ORIGIN[1], h))
    info = json.loads(get("levels/ticino/map/map.json"))
    src = {tuple(map(int, m.groups())): m[0] for n in names for m in [re.match(r"levels/ticino/map/2/(\d+)_(\d+)\.jpg$", n)] if m}
    nx, ny = max(i for i, _ in src) + 1, max(j for _, j in src) + 1
    im = np.empty((ny * SRC, nx * SRC, 3), np.uint8)
    im[:] = info["bg"]
    for (i, j), n in src.items():
        im[j * SRC:(j + 1) * SRC, i * SRC:(i + 1) * SRC] = np.asarray(Image.open(io.BytesIO(get(n))).convert("RGB"))
    p = planes(im)
    p = np.pad(np.rint(p * 255).astype(np.uint8), ((0, 0), (1, 1), (1, 1)), mode="edge")
    table, body, at = [], [], 0
    for i, j in sorted(src):
        t = p[:, j * PX:(j + 1) * PX + 2, i * PX:(i + 1) * PX + 2].reshape(-1, PX + 2)
        f = io.BytesIO()
        Image.fromarray(t).save(f, "WEBP", quality=72, method=6)
        table.append(struct.pack("<hhii", i, j, at, f.tell()))
        body.append(f.getvalue())
        at += f.tell()
    with open(a.out, "wb") as f:
        f.write(b"MGRD" + struct.pack("<ii", 1, len(lakes)) + np.array(lakes, "<f4").tobytes())
        f.write(struct.pack("<fffi", info["x0"] - ORIGIN[0], info["y1"] - ORIGIN[1], info["mpp0"] * 8, len(table)))
        f.write(b"".join(table) + b"".join(body))
    print("%d lakes' boxes, %d tiles, %.1f MB" % (len(lakes), len(table), os.path.getsize(a.out) / 1e6))


if __name__ == "__main__":
    main()
