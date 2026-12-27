"""The houses of Giornico round its bridges and the rectory of San Nicolao (step "giornico"): each on its measured outline and
under its measured roof (airolo_misure.py), colours and openings from free photos (docs/giornico_foto.md) or, where no photo
shows a house, the colours of OpenStreetMap. One row of TABLE for each house, as in airolo_paese.py."""
import airolo_kit as ak
import airolo_paese as ap
import cadenazzo_kit as cz
import numpy as np
import shapely
from airolo_kit import PIODE
from case_kit import SERIF
from giornico_kit import MURO, ORIGIN
from shapely.geometry import box
from stazioni_kit import pl

GIORNICO = ak.Paese(ORIGIN, "giornico_case.json")
E, W, S, N = (1, 0), (-1, 0), (0, -1), (0, 1)
BROWN, GREEN, STONE = ap.BROWN, ap.GREEN, ap.STONE
SASSO = (150, 146, 137)                     # bare walls of gneiss

# number in giornico_case.json (its order is the one of OpenStreetMap's ids in the docs): as airolo_paese.TABLE
TABLE = {
    1: ((232, 224, 196), None, (0.45, -0.9), "- g - d", dict(cells=("scuro",), base=(2.5, (196, 176, 122)), over=0.55, pitch=2.7, base_on=1)),      # the rectory of San Nicolao
    # the island
    2: (SASSO, None, (-0.5, 0.85), "w d w", dict(mat=MURO, over=0.4, sign=[("grotto", 2.6, 0.5, 0.5, 2.5)])),
    3: ((178, 172, 162), BROWN, N, "w d", {}),
    4: ((172, 176, 174), GREEN, S, "w d w w", {}),
    5: (SASSO, None, S, "d", dict(mat=MURO)),
    6: ((184, 182, 178), BROWN, S, "w d", {}),
    7: ((178, 172, 162), None, S, "g", {}),
    8: ((202, 202, 200), GREEN, N, "w d w", {}),
    # the village end of the east bridge
    10: ((222, 212, 188), None, (0.2, 1.0), "w a w", dict(base=(0.8, STONE))),
    11: ((206, 194, 174), GREEN, S, "w d w w", dict(base=(0.7, STONE))),
    12: ((158, 152, 142), BROWN, S, "w d", {}),
    13: ((224, 208, 174), GREEN, S, "w d", {}),
    14: ((214, 192, 154), GREEN, S, "w d w w", {}),
    15: ((216, 186, 136), BROWN, S, "d w", {}),
    16: (SASSO, BROWN, W, "w a w", dict(mat=MURO)),
    17: (SASSO, None, W, "w a w", dict(mat=MURO)),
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


PIECES = [type(f"Casa{n}", (House,), {"N": n}) for n in TABLE]


def pictures(A, rng):
    """The windows and doors of the houses."""
    import airolo
    P = airolo.Pictures()
    airolo.finestre(P, rng)
    for k in ("vetrina_l", "garage_b", "bandiera_ch", "bandiera_ti"):
        del P[k]
    for k, im in P.items():
        A.put(k, im)
    A.put("grotto", cz.testo("GROTTO DEI TRE PONTI", 520, 100, (96, 66, 46, 255), (238, 226, 196, 255), 40, SERIF))
    A.put("scuro", airolo.sk.louvre(130, 200, col=(84, 58, 48)))

