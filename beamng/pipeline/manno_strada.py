"""The small things of Manno (step "manno"): the white globes and the green column on the northern roundabout, the olive tree on the southern one, the
company totems and flags along Via Cantonale, the two fountains of the old core. Places from the 10 cm aerial photo, looks from
the street photos of docs/manno_foto.md. Nothing stands on a lane (tests/test_manno.py keeps the distance to the AI roads of 2026-12-27)."""
import cadenazzo_kit as cz
import numpy as np
from airolo_kit import Casa as _Casa
from airolo_kit import box
from gottardo_kit import METAL, SMOOTH
from manno_kit import MANNO, uv
from riva_kit import turned
from shapely.geometry import Polygon
from stazioni_kit import CUT, PLASTER, Side

# the globes on the island: level x, y, diameter
GLOBES = [(4189.0, 4976.0, 0.9), (4191.6, 4975.4, 0.9), (4192.5, 4975.6, 0.6), (4193.3, 4972.5, 0.6), (4194.9, 4972.3, 0.6), (4194.0, 4971.6, 0.7), (4191.3, 4968.4, 0.6), (4191.5, 4966.7, 0.6),
          (4181.7, 4973.6, 1.0), (4182.9, 4970.7, 1.05), (4180.9, 4970.0, 0.5), (4182.2, 4968.1, 0.8), (4184.5, 4966.6, 1.0)]
COLUMN = (4187.7, 4971.1)
# trees of the level's own kinds: level x, y, height, kind
TREES = [(*COLUMN, 7.0, "cypress_tree"), (4036.0, 4502.0, 4.6, "tree_oak_sml_a")]
FOUNTAINS = [(3758.0, 4764.0), (3813.2, 4832.2)]
# totems: name -> (level x, y, the way its face looks, width, depth, height, foot colour or None, picture)
TOTEMS = {
    "galleria": (3761.5, 4036.5, (-0.36, -0.93), 2.2, 0.45, 7.2, None, "tot_galleria"),
    "edil": (4139.5, 4690.0, (-0.25, -0.97), 1.8, 0.35, 5.6, None, "tot_edil"),
    "pneumo": (4155.0, 4772.0, (-0.2, -0.98), 1.5, 0.3, 4.6, None, "tot_gomme"),
    "violino": (4157.0, 4784.0, (-0.2, -0.98), 1.4, 0.3, 4.2, None, "tot_violino"),
    "trippa": (4127.6, 4714.0, (-0.2, -0.98), 1.1, 0.3, 6.4, None, "tot_trippa"),
    "ambrosia": (4163.0, 4812.0, (-0.1, -0.99), 1.5, 0.35, 5.2, None, "tot_ambrosia"),
    "ditte": (4212.1, 4981.3, (-0.26, -0.97), 4.1, 0.7, 12.0, (112, 156, 84), "tot_ditte"),
}
FLAGS = [(3998.6, 4428.4, ((240, 240, 236),) * 3), (4001.0, 4431.6, ((240, 240, 236),) * 3), (3693.0, 3812.0, ((236, 120, 40), (240, 240, 236), (236, 120, 40))),
         (3695.2, 3819.6, ((236, 120, 40), (240, 240, 236), (236, 120, 40))), (4114.0, 4618.0, ((196, 34, 38),) * 3), (4116.0, 4625.6, ((196, 34, 38),) * 3)]
POST = (3995.4, 4433.2)                      # the round sign of the Suglio centre


class Strada(_Casa):
    """Everything of this file in one shape; it cuts nothing."""
    V, F, N = MANNO, MANNO.frame, None
    P = [(0, 0), (1, 0), (1, 1), (0, 1)]
    ZLO, ZHI = 0.0, 1.0

    def outline(self):
        return Polygon(uv(*[(4180, 4965), (4195, 4965), (4195, 4977), (4180, 4977)]))

    def draw(self, m, d, A):
        for x, y, w in GLOBES:
            self.globe(m, *uv((x, y))[0], w / 2)
        for t in TOTEMS.values():
            self.totem(m, d, A, *t)
        for x, y, cols in FLAGS:
            (u, v), = uv((x, y))
            cz.flag(m, d, u, v, self.g(u, v) - 0.1, 7.5, cols)
        for p in FOUNTAINS:
            self.fountain(m, d, *uv(p)[0])
        self.post(m, d, A, *uv(POST)[0])

    def globe(self, m, u, v, r):
        z = self.g(u, v) - 0.12 * r
        t = np.linspace(0, np.pi, 8)
        turned(m, PLASTER, (u, v), [(r * np.sin(a), z + r - r * np.cos(a)) for a in t], (246, 246, 242), k=14, turn=0)

    def totem(self, m, d, A, x, y, face, w, dp, h, foot, cell):
        (u, v), = uv((x, y))
        n = np.asarray(face, float) / np.hypot(*face)
        e = np.array([-n[1], n[0]]) * w / 2                      # its left end seen from the face
        z = self.g(u, v)
        s = Side(np.array((u, v)) - e, np.array((u, v)) + e)
        up = 0.25
        if foot:                                                  # a mast of glass and steel, the boards hang on it
            up = h * 0.3
            cz.bx(m, s, w * 0.22, w * 0.6, z - 0.3, z + h - 0.4, foot, dp * 0.3, -dp * 0.3, METAL)
            cz.bx(m, s, 0, w, z + up, z + h, (232, 234, 234), dp / 2, -dp / 2, METAL)
        else:
            cz.bx(m, s, 0, w, z - 0.3, z + h, (228, 230, 230), dp / 2, -dp / 2, METAL)
        for q in (s, Side(s.b, s.a)):
            q.fill(d, A, cell, box(0.04, z + up, w - 0.04, z + h - 0.05), dp / 2 + 0.015, CUT)

    def fountain(self, m, d, u, v):
        """An eight-sided granite basin, its pillar and spout in the middle."""
        z = self.g(u, v)
        stone = (168, 164, 156)
        turned(m, SMOOTH, (u, v), [(0.98, z - 0.3), (0.98, z + 0.12), (0.86, z + 0.12), (0.88, z + 0.72), (0.94, z + 0.72), (0.94, z + 0.82), (0.74, z + 0.82), (0.74, z + 0.62)], stone)
        turned(d, METAL, (u, v), [(0.76, z + 0.7), (0.0, z + 0.701)], (62, 84, 88))
        turned(m, SMOOTH, (u, v), [(0.17, z + 0.3), (0.14, z + 1.5), (0.22, z + 1.55), (0.22, z + 1.65), (0.02, z + 1.86)], stone)
        W = lambda a, b, h: d.F.W(u + a, v + b, z + h)
        for q in (1, -1):
            d.tube(METAL, [W(0, 0.12 * q, 1.25), W(0, 0.42 * q, 1.28), W(0, 0.48 * q, 1.18)], 0.02, (74, 72, 68), 6)

    def post(self, m, d, A, u, v):
        z = self.g(u, v)
        m.tube(METAL, [m.F.W(u, v, z - 0.2), m.F.W(u, v, z + 4.6)], 0.09, (70, 74, 78), 8)
        n = np.array([-0.55, -0.84])
        e = np.array([-n[1], n[0]]) * 0.9
        s = Side(np.array((u, v)) - e, np.array((u, v)) + e)
        for q in (s, Side(s.b, s.a)):
            q.fill(d, A, "tot_tondo", box(0, z + 3.0, 1.8, z + 4.8), 0.1, CUT)


CASE = [Strada]
