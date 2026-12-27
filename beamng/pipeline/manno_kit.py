"""What the hand-made places of Manno share (2026-12-27, michi: "puoi modellare manno ?"; step "manno"): the village's frame and survey data for
airolo_kit, the pictures of its walls.

The village: u = level x - 3950 (east), v = level y - 4500 (north), z absolute.
"""
import airolo_kit as ak
import airolo_portale as ap
import bng
import gottardo_kit as gk
import numpy as np
from config import LEVEL_NAME
from PIL import Image, ImageFilter

MANNO = ak.Paese((3950.0, 4500.0), "manno_case.json")
uv = MANNO.uv
BRICK = "mp_kit_mattoni"                    # bricks laid flat, coloured by the vertex colour
gk.MEAN[BRICK] = (204.0, 200.0, 196.0)
gk.TILE[BRICK] = 2.0
WOODEN = "mp_kit_doghe"                     # weathered upright boards
gk.MEAN[WOODEN] = (196.0, 194.0, 190.0)
gk.TILE[WOODEN] = 2.4


def tiles(col):
    """The colour to ask of the level's roof tiles for tiles that look like col (as riva_kit.tegole)."""
    return tuple(min(255.0, c * a / b) for c, a, b in zip(col, gk.MEAN[ak.TILES], (187.0, 176.0, 167.0)))


def mattoni(rng, n=1024):
    """2 m of brickwork: 26 courses, eight bricks of 25 cm a course, pale joints."""
    im = np.full((n, n), 214.0)
    for i in range(26):
        y0, y1 = i * n // 26, (i + 1) * n // 26
        for j in range(8):
            X = (np.arange(j * n // 8 + 2, (j + 1) * n // 8 - 2) + (i % 2) * n // 16) % n
            im[y0 + 2:y1 - 2, X] = 204 + rng.normal(0, 13)
    im += rng.normal(0, 5, (n, n))
    im += 200 - im.mean()
    q = np.clip(np.stack([im + 4, im, im - 4], -1), 0, 255).astype(np.uint8)
    return Image.fromarray(q).filter(ImageFilter.GaussianBlur(0.6))


def doghe(rng, n=768):
    """2.4 m of upright boards, 12 cm wide, grey from the weather."""
    im = np.zeros((n, n))
    for j in range(20):
        x0, x1 = j * n // 20, (j + 1) * n // 20
        im[:, x0:x1] = 196 + rng.normal(0, 14)
        im[:, x0:x0 + 3] = 96
    grain = np.asarray(Image.fromarray((rng.random((n // 48, n)) * 255).astype(np.uint8)).resize((n, n), Image.BICUBIC), np.float32) - 128
    im += grain * 0.12
    im += 194 - im.mean()
    return Image.fromarray(np.clip(np.stack([im + 2, im, im - 4], -1), 0, 255).astype(np.uint8))


def materials(group, rel):
    t = lambda k: f"/levels/{LEVEL_NAME}/{rel}/t_{group}_{k}.png"
    return ap.materials(group, rel) + [
        bng.material(f"mp_{group}_{k}", color_map=t(k), roughness=0.9, vert_color=True, ground_type="ASPHALT") for k in ("mattoni", "doghe")]


__all__ = ["BRICK", "MANNO", "WOODEN", "doghe", "materials", "mattoni", "tiles", "uv"]
