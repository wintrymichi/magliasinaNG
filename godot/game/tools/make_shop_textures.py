#!/usr/bin/env python3
"""Puts the renders of beamng/blender/shop_scenes.py into the two pictures that the shop windows read (shaders/shopwin.gdshaderinc):

    python make_shop_textures.py RENDERS

textures/shop_room.jpg and textures/shop_front.webp, one layer for each scene in the order of godot/export/shopwins.py, and
shaders/shop_scenes.gdshaderinc: how deep behind the glass the things in the window and the back wall of each are."""
import os, re, sys
import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt

GAME = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.dirname(os.path.dirname(GAME))
sys.path.insert(0, os.path.join(REPO, "godot", "export"))
import shopwins                                                                  # noqa: E402

SIZE, ACROSS = (640, 704), 6            # px of a layer, both times four: the card packs blocks of 4


def main():
    src = open(os.path.join(REPO, "beamng", "blender", "shop_scenes.py"), encoding="utf-8").read()
    deep = {n: (float(a), float(b)) for a, b, n in re.findall(r"@scene\(([\d.]+), ([\d.]+)\)\ndef (\w+)", src)}
    names = shopwins.SCENES
    down = -(-len(names) // ACROSS)
    room, front = Image.new("RGB", (SIZE[0] * ACROSS, SIZE[1] * down)), Image.new("RGBA", (SIZE[0] * ACROSS, SIZE[1] * down))
    light = []
    for i, n in enumerate(names):
        at = (i % ACROSS * SIZE[0], i // ACROSS * SIZE[1])
        room.paste(Image.open(os.path.join(sys.argv[1], n + "_room.png")).convert("RGB").resize(SIZE, Image.LANCZOS), at)
        a = np.asarray(Image.open(os.path.join(sys.argv[1], n + "_front.png")), np.float32) / 255
        pre = [np.asarray(Image.fromarray(a[..., k] * (a[..., 3] if k < 3 else 1)).resize(SIZE, Image.LANCZOS)).clip(0, 1) for k in range(4)]
        al = pre[3]
        c = np.stack([q / np.maximum(al, 1e-3) for q in pre[:3]], 2).clip(0, 1)
        if (al > 0.5).any():                                                     # the colour goes on outside, or far away it gets dark rims
            ix = distance_transform_edt(al < 0.5, return_distances=False, return_indices=True)
            c = np.where(al[..., None] > 0.5, c, c[ix[0], ix[1]])
        back = np.asarray(Image.open(os.path.join(sys.argv[1], n + "_room.png")).convert("RGB").resize(SIZE, Image.LANCZOS), np.float32) / 255
        light.append(((back * (1 - al[..., None]) + c * al[..., None]) ** 2.2).mean((0, 1)))
        front.paste(Image.fromarray((np.dstack([c, al]) * 255 + 0.5).astype(np.uint8), "RGBA"), at)
    room.save(os.path.join(GAME, "textures", "shop_room.jpg"), quality=90, subsampling=0)
    front.save(os.path.join(GAME, "textures", "shop_front.webp"), quality=88, alpha_quality=95, method=4, exact=True)
    with open(os.path.join(GAME, "shaders", "shop_scenes.gdshaderinc"), "w", encoding="utf-8", newline="\n") as f:
        f.write("// written by tools/make_shop_textures.py: m from the glass to the things in the window, and to the back wall\n")
        f.write(f"const vec2 SHOP_SCENES[{len(names)}] = {{\n" + ",\n".join(f"\tvec2({deep[n][0]}, {deep[n][1]})" for n in names) + "\n};        // " + ", ".join(names) + "\n")
        f.write("// the light that comes out of each: the mean of its picture\n")
        f.write(f"const vec3 SHOP_GLOW[{len(names)}] = {{\n" + ",\n".join("\tvec3(%.3f, %.3f, %.3f)" % tuple(c) for c in light) + "\n};\n")
    print(len(names), "scenes", *(f"{os.path.getsize(os.path.join(GAME, 'textures', t)) / 1e6:.1f} MB" for t in ("shop_room.jpg", "shop_front.webp")))


if __name__ == "__main__":
    main()
