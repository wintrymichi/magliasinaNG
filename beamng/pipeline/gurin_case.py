"""The houses of Bosco Gurin (step "gurin"): the Walser houses of beams on a white or bare foot of stone, the barns of the Ferder in their
two rows, the plastered houses, every one on its measured outline and under its measured roof (dati/gurin_case.json, taken from the
finished zone with airolo_misure.py).
"""
import gottardo_kit as gk
import numpy as np
from airolo_kit import box, rect
from gurin_kit import GURIN
from mogno_case import ASSI, Baita, Torba
from mogno_chiesa import beam
from mogno_kit import CALCE, FULL, MURO, TRONCHI
from stazioni_kit import METAL

N, S, E, W = (0, 1), (0, -1), (1, 0), (-1, 0)
DARK, BROWN, GREY, PALE = (118, 104, 96), (158, 138, 124), (168, 164, 160), (226, 206, 184)      # how the sun has burnt the beams
TABLE = {}


class Casa(Baita):
    V, F = GURIN, GURIN.frame
    TAB, WIDER, SPARED, SEED = TABLE, {}, [], 1300
    ZLO, ZHI = 1462.0, 1556.0

    def openings(self, s, shape, main, log):
        if not self.o.get("barn"):
            return super().openings(s, shape, main, log)
        ops = []
        if s.L < 2.2 or not self.free(s):
            return ops, []
        gz = lambda x: max(self.g(*s.uv(x + q, 0.4)) for q in (-0.5, 0, 0.5))
        wall = shape.buffer(-0.15)
        put = lambda r, c: wall.contains(r) and all(not r.buffer(0.2).intersects(q) for q, _ in ops) and ops.append((r, c))
        gable = shape.bounds[3] > min(self.roof.near(s, x * s.L) or 9e9 for x in (0.08, 0.92)) + 0.8
        if main or (gable and self.rng.random() < 0.5):           # the stable's door in the stone, the hay door over it
            x = s.L * self.rng.choice((0.3, 0.5, 0.68))
            put(rect(x, gz(x) + 0.08, 1.0, 1.75), "p_stalla")
            z = max(self.zb + 0.3, gz(s.L / 2) + 2.2)
            put(rect(s.L / 2, z, 1.05, 1.35), "p_fieno")
        for q in (0.2, 0.8):
            x = q * s.L
            if self.zb - gz(x) > 1.3 and self.rng.random() < 0.6:
                put(rect(x, self.zb - 0.75, 0.5, 0.42), "inferriata")
        if self.o.get("lived"):                                   # turned into a holiday house: small windows in the logs
            for q in (0.22, 0.5, 0.78):
                put(rect(q * s.L, self.zb + 0.75, 0.7, 0.8), "f_bianca")
        return ops, []

    def corners(self, Sd, zb=None, P=None):
        """The heads of the beams that cross at every outer corner, one of the two walls' in turn."""
        d, zb = self.d, zb or self.zb
        for a, b in zip(Sd, [*Sd[1:], Sd[0]]):
            if a.d[0] * b.d[1] - a.d[1] * b.d[0] < 0.5 or a.L < 1 or b.L < 1:
                continue
            zt = min(self.roof.near(a, a.L - 0.1) or -9e9, self.roof.near(b, 0.1) or -9e9) - 0.2
            for i, z in enumerate(np.arange(zb + 0.12, zt, 0.24)):
                e, o = (a.d, a.n) if i % 2 else (-b.d, b.n)
                c = a.b - o * 0.07
                beam(d, TRONCHI, (*(c - e * 0.04), z), (*(c + e * 0.22), z), 0.15, 0.2, self.tone)


class Granaio(Torba):
    V, F = GURIN, GURIN.frame
    TAB, WIDER, SPARED, SEED = TABLE, {}, [], 1300
    ZLO, ZHI = 1462.0, 1556.0


def _make(n):
    return type(f"Casa{n}", (Casa,), {"N": n})


BY_HAND = {79, 80}                         # the church and its tower: gurin_chiesa.py
CASE = [_make(int(n)) for n in GURIN.data()["case"] if int(n) not in BY_HAND]
GURIN.made.update(int(n) for n in GURIN.data()["case"])
