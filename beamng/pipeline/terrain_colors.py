"""Measured base colours of the terrain materials.

Open ground (grass, gardens, gravel, paved, rock): median SWISSIMAGE colour over
the cadastral classes mapped to the material, excluding canopy (nDSM > 0.5 m) and
shadows. The forest floor is hidden from the air: a chosen brown, the median of a free photo of
a forest ground (Poly Haven forest_ground_04, CC0); understory.FLOOR darkens it in the built level.
Writes work/terrain_colors.json {material: [r, g, b]}.
"""
import json, os
import numpy as np
import rasterio
from config import WORK
from geo import Grid
from landcover import CLASSES, CODE
from terrain import LC_TO_MAT, TERRAIN_MATS


# v3.1 review: Concrete (the classes edificio and bacino_idrico) measured on the open ground of its cells was the water
# of the pools and basins and the edges of the roofs, 151,165,165: the bare Concrete of the level was a grey-blue sheet.
# A plain concrete grey, a little warmer and darker than the yards' asphalt (166,166,163).
FIXED = {"Concrete": (156, 154, 148), "ForestFloor": (105, 88, 66), "ForestFloor2": (105, 88, 66)}


def main():
    with rasterio.open(os.path.join(WORK, "ortho05.tif")) as s:
        o = s.read().transpose(1, 2, 0)
    lc = np.load(os.path.join(WORK, "landcover05.npz"))["a"]
    dtm = Grid.load(os.path.join(WORK, "dtm05.npz"))
    dsm = Grid.load(os.path.join(WORK, "dsm05.npz"))
    open_ground = (dsm.a - dtm.a) < 0.5
    v = o.max(-1)
    lit = (v > 70) & (v < 250)
    colors = {}
    for mat in TERRAIN_MATS:
        if mat in FIXED:
            colors[mat] = list(FIXED[mat])
            continue
        cls = [CODE[c] for c, m in LC_TO_MAT.items() if m == mat]
        m = np.isin(lc, cls) & open_ground & lit
        if m.sum() > 2000:
            colors[mat] = np.median(o[m], 0).astype(int).tolist()
    for mat in TERRAIN_MATS:
        colors.setdefault(mat, [110, 110, 100])
    json.dump(colors, open(os.path.join(WORK, "terrain_colors.json"), "w"), indent=1)
    print(colors)


if __name__ == "__main__":
    main()
