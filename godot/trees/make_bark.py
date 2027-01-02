"""Bark pictures of the trees, 1024 px: CC0 photographs brought to the species' colour.

  python godot/trees/make_bark.py <CC0 textures folder> <twigs folder> <game folder> [name ...]

Also writes the leaf pictures of make_twigs.py as WebP into <game folder>/trees/textures.
"""
import os
import sys

import numpy as np
from PIL import Image

SRC, TWIGS, GAME = sys.argv[1:4]
ONLY = sys.argv[4:]
OUT = os.path.join(GAME, "trees", "textures")
# folder, mean colour (sRGB), contrast, saturation
BARK = {
    "chestnut": ("bark_willow_02", (0.40, 0.365, 0.32), 0.95, 0.6),
    "beech": ("japanese_sycamore", (0.50, 0.49, 0.455), 0.55, 0.5),
    "birch": ("Bark009", (0.78, 0.765, 0.73), 0.45, 0.25),
    "oak": ("Bark001", (0.385, 0.36, 0.32), 0.9, 0.8),
    "robinia": ("Bark007", (0.43, 0.385, 0.32), 1.0, 0.9),
    "spruce": ("Bark014", (0.36, 0.295, 0.24), 0.95, 0.9),
    "larch": ("pine_bark", (0.42, 0.325, 0.265), 0.95, 0.9),
    "palm": ("palm_bark", (0.34, 0.27, 0.20), 0.9, 1.0),
    "cypress": ("Bark007", (0.27, 0.235, 0.20), 0.75, 0.6),
}
LEAVES = ["laurel", "box", "camellia", "oleander", "geranium"]          # have no bark of their own


def find(folder, parts):
    d = os.path.join(SRC, folder)
    for f in sorted(os.listdir(d)):
        if f.lower().endswith(".jpg") and any(p in f.lower() for p in parts):
            return Image.open(os.path.join(d, f)).convert("RGB")
    raise SystemExit(f"{folder}: no {parts}")


def save(a, name, q=90):
    im = a if isinstance(a, Image.Image) else Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8))
    im.save(os.path.join(OUT, name + ".webp"), quality=q, method=6, exact=True)


os.makedirs(OUT, exist_ok=True)
for name, (folder, tone, contrast, sat) in BARK.items():
    if ONLY and name not in ONLY:
        continue
    c = np.asarray(find(folder, ("_color", "_diff")).resize((1024, 1024), Image.LANCZOS), np.float32) / 255
    n = find(folder, ("normalgl", "nor_gl")).resize((1024, 1024), Image.LANCZOS)
    m = c.reshape(-1, 3).mean(0)
    grey = (c - m).mean(2, keepdims=True)
    d = grey + ((c - m) - grey) * sat
    c = np.asarray(tone) + d * contrast
    if name == "birch":
        # the dark lenticels and scars of birch bark, seamless both ways
        rng = np.random.default_rng(3)
        dark = np.zeros((1024, 1024), np.float32)
        x, y = np.meshgrid(np.arange(1024), np.arange(1024))
        for i in range(330):
            big = i < 16
            cx, cy = rng.uniform(0, 1024, 2)
            w, h = (rng.uniform(60, 150), rng.uniform(12, 34)) if big else (rng.uniform(12, 62), rng.uniform(1.5, 4.0))
            dx = (x - cx + 512) % 1024 - 512
            dy = (y - cy + 512) % 1024 - 512 + 6 * np.sin(dx / w * 3 + i)
            dark = np.maximum(dark, np.clip(1.6 * (1 - (dx / w) ** 2 - (dy / h) ** 2), 0, 1) * rng.uniform(0.5, 1))
        c = c * (1 - dark[..., None] * 0.80) + np.array([0.035, 0.03, 0.03]) * dark[..., None]
    save(c, f"bark_{name}")
    save(n, f"bark_{name}_n")
for name in [*BARK, *LEAVES]:
    if ONLY and name not in ONLY:
        continue
    a = Image.open(os.path.join(TWIGS, name + "_albedo.png")).convert("RGBA")
    n = Image.open(os.path.join(TWIGS, name + "_normal.png")).convert("RGB").resize((1024, 1024), Image.LANCZOS)
    save(a, f"leaf_{name}", 88)
    save(n, f"leaf_{name}_n", 85)
