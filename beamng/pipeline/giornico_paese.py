"""The houses of Giornico round its bridges and the rectory of San Nicolao (step "giornico"): each on its measured outline and
under its measured roof (airolo_misure.py), colours and openings from free photos (docs/giornico_foto.md) or, where no photo
shows a house, the colours of OpenStreetMap. One row of TABLE for each house, as in airolo_paese.py."""
import airolo_kit as ak
import airolo_paese as ap
import numpy as np
import shapely
from airolo_kit import PIODE
from giornico_kit import ORIGIN
from shapely.geometry import box
from stazioni_kit import pl

GIORNICO = ak.Paese(ORIGIN, "giornico_case.json")
E, W, S, N = (1, 0), (-1, 0), (0, -1), (0, 1)

# number in giornico_case.json (its order is the one of OpenStreetMap's ids in the docs): as airolo_paese.TABLE
TABLE = {
    1: ((232, 224, 196), None, (0.45, -0.9), "- g - d", dict(cells=("scuro",), base=(2.5, (196, 176, 122)), over=0.55, pitch=2.7, base_on=1)),      # the rectory of San Nicolao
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
    A.put("scuro", airolo.sk.louvre(130, 200, col=(84, 58, 48)))

