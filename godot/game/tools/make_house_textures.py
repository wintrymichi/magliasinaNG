#!/usr/bin/env python3
"""The pictures of the houses that the game lays over what the packs bring (shaders/house.gdshaderinc):

    python make_house_textures.py OPENINGS_DIR        # the folder beamng/blender/openings.py has written

textures/house_colour.jpg, house_relief.jpg   one 2048 layer under the other, in the order of LAYERS: colour with the mean the vertex
                                              colours reckon with; normal x, y (OpenGL) and roughness. From the CC0 photos in
                                              beamng/dati/case_foto (names and authors: godot/CREDITS.md).
textures/openings_colour.png, openings_relief.png   the atlas of windows, shutters and doors: colour and cut-out; normal x, y, roughness,
                                              depth. From Blender.
Needs numpy and pillow."""
import os, sys
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "textures")
PHOTOS = os.path.join(HERE, "..", "..", "..", "beamng", "dati", "case_foto")
LAYERS = ("plaster_trowel", "plaster_old", "stone", "piode", "coppi", "tegole")
SIZE = 2048


def main():
    col, rel = [], []
    for n in LAYERS:
        c, nm, r = (Image.open(os.path.join(PHOTOS, f"t_casa_{n}_{k}.jpg")).convert(m).resize((SIZE, SIZE), Image.LANCZOS)
                    for k, m in (("b", "RGB"), ("nm", "RGB"), ("r", "L")))
        col.append(np.asarray(c))
        rel.append(np.dstack([np.asarray(nm)[..., :2], np.asarray(r)]))
    Image.fromarray(np.concatenate(col)).save(os.path.join(OUT, "house_colour.jpg"), quality=92, subsampling=0)
    Image.fromarray(np.concatenate(rel)).save(os.path.join(OUT, "house_relief.jpg"), quality=92, subsampling=0)
    src = sys.argv[1]
    Image.open(os.path.join(src, "openings_b.png")).save(os.path.join(OUT, "openings_colour.png"), optimize=True)
    n, s = (np.asarray(Image.open(os.path.join(src, f"openings_{k}.png")).convert("RGB")) for k in "ns")
    Image.fromarray(np.dstack([n[..., :2], s[..., 1], s[..., 2]])).save(os.path.join(OUT, "openings_relief.png"), optimize=True)


if __name__ == "__main__":
    main()
