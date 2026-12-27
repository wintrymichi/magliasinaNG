"""The houses of Giornico round its bridges and the rectory of San Nicolao (step "giornico"): each on its measured outline and
under its measured roof (airolo_misure.py), colours and openings from free photos (docs/giornico_foto.md) or, where no photo
shows a house, the colours of OpenStreetMap. One row of TABLE for each house, as in airolo_paese.py."""
import airolo_kit as ak
import airolo_paese as ap
import cadenazzo_kit as cz
import gottardo_kit as gk
import numpy as np
import shapely
from airolo_kit import PIODE, TILES
from case_kit import SERIF
from giornico_kit import MURO, ORIGIN
from shapely.geometry import box
from PIL import Image, ImageDraw, ImageFilter
from stazioni_kit import CUT, PLASTER, pl, rect

GIORNICO = ak.Paese(ORIGIN, "giornico_case.json")
E, W, S, N = (1, 0), (-1, 0), (0, -1), (0, 1)
BROWN, GREEN, STONE = ap.BROWN, ap.GREEN, ap.STONE
SASSO = (150, 146, 137)                     # bare walls of gneiss
RED, PINK = (134, 34, 36), (206, 130, 114)
DARK = (TILES, (98, 62, 50))                # the newer roofs of dark tiles

# number in giornico_case.json (its order is the one of OpenStreetMap's ids in the docs): as airolo_paese.TABLE
TABLE = {
    1: ((232, 224, 196), None, (0.45, -0.9), "- g - d", dict(cells=("scuro",), base=(2.5, (196, 176, 122)), over=0.55, pitch=2.7, base_on=1)),      # the rectory of San Nicolao
    # the island
    2: ((178, 176, 170), None, (0.81, 0.58), "", dict(over=0.4)),                                   # the grotto: class Grotto
    3: ((200, 186, 166), RED, N, "w d", dict(roof=(PIODE, (128, 108, 96)))),
    4: ((184, 186, 182), GREEN, S, "w d w w", {}),
    5: (SASSO, None, S, "d", dict(mat=MURO)),
    6: ((184, 182, 176), BROWN, S, "w d", dict(balc=[(0, 0.1, 0.9, "legno", E)])),
    7: ((178, 172, 162), None, S, "g", {}),
    8: ((202, 202, 200), GREEN, N, "w d w", {}),
    # the village end of the east bridge
    10: ((228, 222, 208), None, (0.2, 1.0), "w a w", dict(base=(0.8, STONE))),
    11: ((222, 196, 156), RED, (-0.48, -0.88), "d d - G", dict(base=(1.3, (172, 168, 160)))),      # the painted house: class Dipinta
    12: ((166, 160, 150), BROWN, S, "w d", {}),
    13: ((224, 208, 174), GREEN, S, "w d", {}),
    14: ((214, 192, 154), GREEN, S, "w d w w", {}),
    15: ((240, 184, 108), RED, S, "g", dict(balc=[(0, 0.2, 0.62, "fiori")])),
    16: ((164, 163, 159), PINK, (-0.86, -0.5), "w a w w", dict(roof=DARK, over=0.7, balc=[(0, 0.05, 0.95, "rail"), (1, 0.05, 0.95, "rail")])),
    17: (SASSO, None, W, "w a w", dict(mat=MURO, roof=DARK)),
    18: ((214, 198, 168), BROWN, W, "w d w", dict(roof=DARK, over=0.8, balc=[(0, 0.05, 0.95, "legno"), (1, 0.05, 0.95, "legno")])),
    23: ((140, 136, 128), None, (-0.77, 0.64), "", dict(mat=MURO, frame=(190, 186, 176))),
    # the west bank
    25: (SASSO, None, E, "w d", dict(mat=MURO)),
    26: ((164, 160, 151), BROWN, (0.86, 0.5), "a d a", dict(mat=MURO, roof=DARK, over=0.7, balc=[(0, 0.02, 0.98, "legno")])),
}
ROOFS = {}


class House(ap.House):
    V, F = GIORNICO, GIORNICO.frame
    ZLO, ZHI = 370.0, 415.0
    TABLE, BLOCKS, MORE_OLD, ROOFS = TABLE, {}, {}, ROOFS

    def __init__(self):
        super().__init__()
        self.o.setdefault("roof", (PIODE, (116, 109, 100)))

    def base(self, d, s, shape, ops, h, col):
        """A tall base goes down to the lowest ground of a street that falls; base_on: only on the sides that look to the front."""
        f = np.asarray(self.front, float)
        if self.o.get("base_on") and s.n @ f < 0.7 * np.hypot(*f):
            return
        if h <= 2.0:
            super().base(d, s, shape, ops, h, col)
            return
        z = [self.g(*s.uv(t, 0.4)) for t in np.linspace(0, s.L, 6)]
        s.plate(d, box(0, min(z) - 0.8, s.L, max(z) + h).intersection(shape).difference(shapely.unary_union([g for g, _ in ops])), pl(col), 0.0, 0.035)


class Grotto(House):
    """The grotto of the island: a small rough-plastered house, a fresco over its door, on the river side a large iron sign."""
    N = 2

    def side(self, m, d, A, s, shape, main, mat, look):
        g = max(self.g(*s.uv(x, 0.4)) for x in (0.4, s.L / 2, s.L - 0.4))
        x, river = s.L / 2, look(s, (-0.58, 0.81)) > 0.7 and s.L > 4
        ops = []
        if main:
            ops = [(rect(x, g + 0.05, 1.0, 2.1), "porta_n"), (rect(x - 0.7, g + 3.35, 0.28, 0.6), "nero")]
        elif river:
            ops = [(rect(x, g + 0.05, 0.95, 2.0), "porta_l")]
        elif s.L > 3:
            ops = [(rect(x, self.eaves - 1.9, 0.9, 1.2), "fin")]
        ops = [q for q in ops if shape.buffer(0.02).intersection(q[0]).area > 0.95 * q[0].area]
        gk.wall(m, d, A, s, shape, ops, self.wall, mat, reveal=0.22, frame=((236, 234, 228), 0.16, PLASTER) if main else None, sills=(170, 166, 158))
        if main:
            s.fill(d, A, "madonna", box(x - 0.42, g + 2.35, x + 0.42, g + 3.3), 0.03)
            s.fill(d, A, "lavagna", box(s.L - 1.3, g + 1.0, s.L - 0.75, g + 1.85), 0.04)
        elif river:
            s.box(m, x - 1.0, x + 1.0, g + 2.2, g + 2.3, pl((168, 164, 156)), 0.7)
            z = self.eaves - 2.7
            s.fill(d, A, "grotto", box(x - 1.05, z, x + 1.05, z + 1.9), 0.06, CUT)


class Dipinta(House):
    """The old house by the east bridge with the painted medallion beside its corner."""
    N = 11

    def extra(self, m, d, A, s, shape, ops, main):
        if s.n @ (0.0, -1.0) > 0.95 and s.L > 5:
            z = self.gmax + 3.0
            s.fill(d, A, "medaglione", box(s.L / 2 - 0.62, z, s.L / 2 + 0.62, z + 1.7), 0.02, CUT)


class Affresco(House):
    """The stone house at the corner of the street, a worn fresco on its wall."""
    N = 17

    def extra(self, m, d, A, s, shape, ops, main):
        if main:
            z = self.gmax + 2.9
            s.fill(d, A, "madonna", box(0.7, z, 1.9, z + 1.5), 0.05)


SPECIAL = {2: Grotto, 11: Dipinta, 17: Affresco}
PIECES = [SPECIAL.get(n) or type(f"Casa{n}", (House,), {"N": n}) for n in TABLE]


def fresco(w, h, rng, oval=False):
    """A worn wall painting: a robed figure with a child in warm earth colours, in a border."""
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    k = ImageDraw.Draw(im)
    (k.ellipse if oval else k.rectangle)([0, 0, w - 1, h - 1], fill=(168, 112, 86, 255))
    b = w * 0.1
    (k.ellipse if oval else k.rectangle)([b, b, w - b, h - b], fill=(206, 182, 140, 255))
    k.polygon([(w * 0.5, h * 0.26), (w * 0.74, h * 0.84), (w * 0.26, h * 0.84)], fill=(112, 106, 118, 255))
    k.polygon([(w * 0.5, h * 0.36), (w * 0.62, h * 0.8), (w * 0.38, h * 0.8)], fill=(170, 92, 74, 255))
    for x, y, r, c in ((0.5, 0.25, 0.13, (214, 176, 96)), (0.5, 0.26, 0.075, (196, 146, 112)), (0.6, 0.46, 0.08, (214, 176, 96)), (0.6, 0.47, 0.05, (200, 150, 116))):
        k.ellipse([x * w - r * w, y * h - r * w, x * w + r * w, y * h + r * w], fill=(*c, 255))
    a = np.asarray(im.filter(ImageFilter.GaussianBlur(1.2)), np.float32).copy()
    worn = np.asarray(Image.fromarray((rng.random((h // 14 + 2, w // 14 + 2)) * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC), np.float32)[..., None]
    t = np.clip((worn - 150) / 60, 0, 0.75)
    a[..., :3] = a[..., :3] * (1 - t) + np.array([204, 186, 158]) * t + rng.normal(0, 5, (h, w, 1))
    a[..., 3] = np.where(a[..., 3] > 127, 255, 0)
    return Image.fromarray(a.clip(0, 255).astype(np.uint8))


def insegna(w=420, h=380):
    """The sign on the river wall: iron letters in a frame, under them a blue bridge. The name is a parody."""
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    k = ImageDraw.Draw(im)
    iron, blue = (74, 76, 78, 255), (92, 172, 210, 255)
    k.rectangle([40, 4, w - 40, 246], outline=iron, width=5)
    for i, t in enumerate(("GROTTO", "DEI TRE", "PONTI")):
        k.text((w / 2, 46 + 80 * i), t, font=cz.font(SERIF, 66), fill=iron, anchor="mm")
    k.rectangle([10, 272, w - 10, 372], fill=blue)
    for x in (0.2, 0.5, 0.8):
        k.ellipse([x * w - 50, 304, x * w + 50, 440], fill=(0, 0, 0, 0))
    return im


def pictures(A, rng):
    """The windows and doors of the houses."""
    import airolo
    P = airolo.Pictures()
    airolo.finestre(P, rng)
    for k in ("vetrina_l", "garage_b", "bandiera_ch", "bandiera_ti"):
        del P[k]
    for k, im in P.items():
        A.put(k, im)
    A.put("grotto", insegna())
    A.put("madonna", fresco(150, 180, rng))
    A.put("medaglione", fresco(170, 230, rng, True))
    v = Image.new("RGBA", (90, 140), (112, 80, 54, 255))
    ImageDraw.Draw(v).rectangle([7, 7, 82, 132], fill=(40, 42, 42, 255))
    A.put("lavagna", v)
    A.put("scuro", airolo.sk.louvre(130, 200, col=(84, 58, 48)))

