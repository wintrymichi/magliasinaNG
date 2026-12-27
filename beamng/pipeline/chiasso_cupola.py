"""The sports hall under the large dome at the motorway in Chiasso (12944, -16810). swissBUILDINGS3D gives its wall only as a band of
3 m at the eaves: the hall hung 8 m over the ground like a disc (seen in the game, 2026-12-27). The wall goes on down to the ground,
with a plinth, piers and the doors. The piers and the doors are made up: there was no free photo of the place.

A part of the step "chiasso" (chiasso.py)."""
import numpy as np
import case_kit as kit
import facciate as fc
from facciate import STONE
from lugano_riva import METAL, Extra, atlas

GROUP = "chiasso_cupola"
# the foot of the survey's band, clockwise: x, y, height
FOOT = [(12905.78, -16813.44, 241.34), (12903.82, -16810.38, 241.31), (12903.14, -16809.07, 241.24), (12902.15, -16807.15, 241.32), (12900.79, -16803.78, 241.33),
        (12900.63, -16803.23, 241.31), (12900.39, -16802.42, 241.36), (12900.12, -16801.03, 241.40), (12899.96, -16799.63, 241.40), (12899.93, -16798.22, 241.36),
        (12899.97, -16797.63, 241.32), (12900.02, -16796.80, 241.36), (12900.24, -16795.41, 241.38), (12900.59, -16794.04, 241.36), (12901.12, -16792.53, 241.29),
        (12901.62, -16791.41, 241.35), (12902.31, -16790.17, 241.37), (12903.10, -16789.00, 241.34), (12904.00, -16787.91, 241.30), (12904.98, -16786.90, 241.35),
        (12906.06, -16785.97, 241.36), (12907.21, -16785.15, 241.32), (12908.27, -16784.54, 241.24), (12909.72, -16783.71, 241.30), (12912.35, -16782.49, 241.29),
        (12913.97, -16781.92, 241.23), (12915.08, -16781.53, 241.29), (12917.89, -16780.81, 241.32), (12920.80, -16780.35, 241.22), (12925.97, -16780.00, 241.26),
        (12928.62, -16780.05, 241.15), (12931.20, -16780.10, 241.25), (12936.40, -16780.64, 241.19), (12936.93, -16780.74, 241.16), (12941.54, -16781.64, 241.20),
        (12945.52, -16782.78, 241.04), (12946.57, -16783.08, 241.06), (12953.49, -16785.44, 241.04), (12954.00, -16785.66, 241.01), (12960.19, -16788.39, 241.08),
        (12962.10, -16789.44, 240.99), (12966.60, -16791.92, 241.13), (12969.61, -16793.92, 241.05), (12971.14, -16794.93, 241.14), (12975.39, -16798.35, 241.13),
        (12976.14, -16799.07, 241.07), (12979.30, -16802.14, 241.17), (12981.45, -16804.65, 241.09), (12982.85, -16806.27, 241.21), (12984.43, -16808.50, 241.24),
        (12985.54, -16810.43, 241.18), (12985.79, -16810.86, 241.21), (12986.94, -16813.34, 241.27), (12987.86, -16815.90, 241.23), (12987.96, -16816.24, 241.22),
        (12988.27, -16817.25, 241.29), (12988.55, -16818.63, 241.33), (12988.71, -16820.03, 241.33), (12988.74, -16821.44, 241.29), (12988.71, -16821.83, 241.26),
        (12988.64, -16822.85, 241.31), (12988.42, -16824.24, 241.33), (12988.07, -16825.61, 241.31), (12987.61, -16826.93, 241.25), (12987.02, -16828.22, 241.31),
        (12986.33, -16829.44, 241.32), (12985.52, -16830.60, 241.30), (12984.88, -16831.37, 241.25), (12984.62, -16831.68, 241.27), (12983.62, -16832.68, 241.32),
        (12981.41, -16834.27, 241.24), (12980.42, -16834.86, 241.18), (12979.07, -16835.67, 241.24), (12976.62, -16836.86, 241.26), (12974.84, -16837.55, 241.21),
        (12974.08, -16837.84, 241.26), (12971.46, -16838.60, 241.33), (12968.79, -16839.13, 241.29), (12968.08, -16839.20, 241.25), (12966.08, -16839.43, 241.30),
        (12963.35, -16839.49, 241.26), (12960.18, -16839.37, 241.11), (12956.84, -16839.25, 241.20), (12951.88, -16838.65, 241.10), (12950.36, -16838.46, 241.17),
        (12943.98, -16837.11, 241.17), (12943.31, -16836.91, 241.14), (12937.74, -16835.22, 241.23), (12934.77, -16834.03, 241.12), (12931.69, -16832.79, 241.23),
        (12926.58, -16830.26, 241.14), (12925.19, -16829.57, 241.22), (12919.01, -16825.72, 241.18), (12913.27, -16821.32, 241.26), (12912.38, -16820.54, 241.23),
        (12910.53, -16818.93, 241.35), (12908.02, -16816.29, 241.35), (12906.95, -16814.92, 241.27)]
C = np.array([12944.0, -16810.0])                       # the middle of the hall
GROUND = 230.8                                           # under the lowest ground at the wall (231.5)
WALL, CONCRETE, DOOR = (232, 230, 224), (168, 166, 160), (58, 62, 66)


def sides():
    """[(from, to, outward normal, length)] of the wall, the outside on the left."""
    P = np.array(FOOT)
    out = []
    for p, q in zip(P, np.roll(P, -1, 0)):
        e = q[:2] - p[:2]
        ln = float(np.hypot(*e))
        out.append((p, q, np.array([-e[1], e[0]]) / ln, ln))
    return out


class Wall(Extra):
    """Drawn along the axes of the level from the middle of the dome: the shape's place in the level is this point."""
    F = kit.Frame(tuple(C), tuple(C + (1.0, 0.0)))

    def build(self, A, g):
        m, d = self.m, self.d
        run = 0.0
        for p, q, n, ln in sides():
            at = lambda s, z, v=0.0: (*(p[:2] - C + (q[:2] - p[:2]) * s + n * v), z)
            m.face(kit.PLASTER, at(0, GROUND), at(1, GROUND), at(1, q[2]), at(0, p[2]), (*n, 0), WALL, 4.0)
            low = max(g(*p[:2]), g(*q[:2])) + 0.7
            band = lambda mesh, mat, a, b, z0, z1, v, col, top=True: (
                mesh.face(mat, at(a, z0, v), at(b, z0, v), at(b, z1, v), at(a, z1, v), (*n, 0), col, 2.0),
                top and mesh.face(mat, at(a, z1, v), at(b, z1, v), at(b, z1), at(a, z1), (0, 0, 1), col, 2.0))
            band(d, STONE, 0, 1, GROUND, low, 0.08, CONCRETE)
            for k in np.arange(np.ceil((run - 0.2) / 5.0) * 5.0, run + ln - 0.6, 5.0):       # the piers, one every 5 m
                a, b = (k - run + 0.2) / ln, (k - run + 0.6) / ln
                band(d, STONE, a, b, GROUND, min(p[2], q[2]), 0.28, CONCRETE, top=False)
                for s, w in ((a, -1.0), (b, 1.0)):
                    t = (q[:2] - p[:2]) / ln * w
                    d.face(STONE, at(s, GROUND), at(s, GROUND, 0.28), at(s, min(p[2], q[2]), 0.28), at(s, min(p[2], q[2])), (*t, 0), CONCRETE, 2.0)
            # a pair of doors, 2.2 m wide, where a long side has room for it between its piers
            room = [x for x in np.arange(0.3, ln - 2.5, 0.2) if ln > 5.0 and 0.8 < (run + x) % 5.0 < 2.6]
            if room:
                foot = max(g(*p[:2]), g(*q[:2]))
                band(d, METAL, room[0] / ln, (room[0] + 2.2) / ln, foot, foot + 2.4, 0.12, DOOR)
            run += ln


def textures():
    rng = np.random.default_rng(1227)
    return fc.files(rng), atlas(rng)


BUILDINGS, FACADES = [Wall], []


def cupola_step(root, report=None):
    return kit.run_step(GROUP, BUILDINGS, textures, root, report, origin_z=236.0, near=0, mats=fc.materials)
