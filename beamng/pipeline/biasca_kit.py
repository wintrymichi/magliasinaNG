"""What the hand-made places of Biasca share (2026-12-26, michi: "vai tutti", number 7 of the list; step "biasca"): the
village's frame and survey data for airolo_kit, pictures and small pieces.

The village: u = level x - 7100 (east), v = level y - 41200 (north), z absolute. The two churches have frames of their own
along their axes (biasca_pietro.py, biasca_carlo.py).
"""
import airolo_kit as ak
import airolo_portale as ap
import bng
import gottardo_kit as gk
import numpy as np
import shapely
import stazioni_kit as sk
from airolo_kit import Casa as _Casa
from airolo_kit import Side
from config import LEVEL_NAME
from PIL import Image, ImageFilter

BIASCA = ak.Paese((7100.0, 41200.0), "biasca_case.json")
uv = BIASCA.uv
GRANITE = (176, 172, 164)
CORSI = "mp_kit_corsi"                      # gneiss in low courses, the walls of both churches
gk.MEAN[CORSI] = (212.0, 206.0, 194.0)
gk.TILE[CORSI] = 3.0


def corsi(rng, n=1024):
    """3 m of gneiss walling: courses 7 to 17 cm high, long flat stones of grey, buff and a few rusty ones, pale mortar."""
    im = np.empty((n, n, 3), np.float32)
    px = n / 3.0
    y, rows = 0, []
    while y < n:
        h = int(rng.uniform(0.07, 0.17) * px)
        rows.append((y, n if n - y - h < 0.07 * px else y + h))
        y = rows[-1][1]
    tones = np.array([(196, 192, 182), (184, 180, 172), (204, 196, 178), (170, 168, 162), (190, 178, 156), (176, 152, 128)], np.float32)
    share = (0.28, 0.25, 0.2, 0.14, 0.1, 0.03)
    fine = rng.normal(0, 5, (n, n))
    grain = np.asarray(Image.fromarray((rng.random((n // 6, n // 40)) * 255).astype(np.uint8)).resize((n, n), Image.BICUBIC), np.float32) - 128
    for y0, y1 in rows:
        x, off = 0, int(rng.integers(0, n))
        while x < n:
            w = int((y1 - y0) * rng.uniform(1.4, 4.6))
            e = n if n - x - w < 0.12 * px else x + w
            X = (np.arange(x, e) + off) % n
            c = tones[rng.choice(len(tones), p=share)] + rng.normal(0, 9)
            im[y0:y1, X] = c
            im[y0:y0 + 3, X] += 14                                # light on the upper edge, shade under the stone
            im[y1 - 5:y1, X] = (112, 107, 98)
            im[y0:y1, X[:3]] = (138, 132, 122)
            x = e
    im += (fine + grain * 0.16)[..., None]
    im += np.array([212.0, 206.0, 194.0]) - im.reshape(-1, 3).mean(0)
    return Image.fromarray(np.clip(im, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.7))


def materials(group, rel):
    return ap.materials(group, rel) + [bng.material(f"mp_{group}_corsi", color_map=f"/levels/{LEVEL_NAME}/{rel}/t_{group}_corsi.png",
                                                    roughness=0.9, vert_color=True, ground_type="ASPHALT")]


class Casa(_Casa):
    """A building of Biasca. With a Frame of its own F the ground is asked there."""
    V = BIASCA
    F = BIASCA.frame
    ZLO, ZHI = 270.0, 400.0

    def build(self, A, g):
        self.g = lambda u, v: g(*self.F.W(u, v, 0.0)[:2])
        self.A = A
        self.draw(self.m, self.d, A)


def recesses(m, s, shape, bays, col, mat, out=0.12, holes=None):
    """Flat pilaster strips joined by blind arches: all of the wall `shape` but the round-headed fields
    bays = [(x, z0, w, h)] stands `out` from it."""
    g = shape.difference(shapely.unary_union([sk.arch(*b) for b in bays]))
    if holes is not None:
        g = g.difference(holes)
    s.plate(m, g, gk.hue(mat, col), 0.0, out, mat, gk.TILE[mat])


def frieze(m, s, z, x0, x1, col, mat, w=0.62, h=0.75, out=0.12):
    """A row of small hanging arches under a string course at z."""
    n = max(1, round((x1 - x0) / w))
    k = (x1 - x0) / n
    g = shapely.box(x0, z - h, x1, z).difference(shapely.unary_union([sk.arch(x0 + (i + 0.5) * k, z - h - 0.01, k * 0.72, h * 0.72) for i in range(n)]))
    s.plate(m, g, gk.hue(mat, col), 0.0, out, mat, gk.TILE[mat])


__all__ = ["BIASCA", "CORSI", "Casa", "GRANITE", "Side", "corsi", "frieze", "materials", "recesses", "uv"]
