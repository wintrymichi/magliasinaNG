"""The little chapel at the west bridge of Giornico (step "giornico"): the path from the bridge to the island passes under its
portico. Roof, height and place from swisstopo's survey, looks from free photos (docs/giornico_foto.md).

Frame: u along the ridge (about north), v to the left of it (west, towards the bridge), z absolute.
"""
import math

import gottardo_kit as gk
from breno import Frame
from giornico_kit import LASTRA, PIODE, ROOF, Casa, hue
from gottardo_kit import METAL, PLASTER
from shapely.geometry import Polygon, box
from stazioni_kit import Side, arch, pl

AT, AZ = (-420.67, 45645.72), math.radians(103.3)
FLOOR = 385.05
HL, HW = 2.95, 1.75                         # half length and half width of the roof
EAVES, RIDGE = 387.78, 389.15
WALL = (226, 214, 188)
CELL = -0.95                                # the chapel's own room ends here (u), the portico begins


class Cappella(Casa):
    F = Frame(AT, (AT[0] + math.cos(AZ), AT[1] + math.sin(AZ)))
    P = [(-HL + 0.3, -HW + 0.3), (HL - 0.3, -HW + 0.3), (HL - 0.3, HW - 0.3), (-HL + 0.3, HW - 0.3)]
    MORE = ([(-3.6, -2.4), (3.6, -2.4), (3.6, 2.4), (-3.6, 2.4)],)     # the level's open roof and its posts
    ZLO, ZHI = 381.0, 392.0

    def draw(self, m, d, A):
        a, b, w = -HL + 0.3, HL - 0.3, HW - 0.3
        k = (RIDGE - EAVES) / HW
        roof = gk.gable([(-HL, -HW), (HL, -HW), (HL, HW), (-HL, HW)], (1.0, 0.0), EAVES, RIDGE, 0.0)
        top = RIDGE - k * w - 0.03
        z0 = 382.6
        peak = lambda s: Polygon([(0, z0), (s.L, z0), (s.L, top), (s.L / 2, RIDGE - 0.03), (0, top)])
        s = Side((CELL, -w), (CELL, w))                           # the front of the room, looks under the portico
        g = arch(s.L / 2, FLOOR + 1.05, 1.5, 1.75)
        gk.wall(m, d, A, s, peak(s), [(g, "nicchia")], WALL, PLASTER, reveal=0.12)
        s.box(m, s.L / 2 - 0.95, s.L / 2 + 0.95, FLOOR + 0.93, FLOOR + 1.05, hue(LASTRA, (170, 166, 156)), 0.12, 0.0, LASTRA)
        for i in range(7):                                       # the grate
            x = s.L / 2 - 0.66 + i * 0.22
            p = s.uv(x, 0.02)
            d.tube(METAL, [d.F.W(*p, FLOOR + 1.05), d.F.W(*p, FLOOR + 2.72 - abs(i - 3) ** 2 * 0.06)], 0.013, (44, 42, 42), 4)
        for z in (1.45, 1.95):
            d.tube(METAL, [d.F.W(*s.uv(s.L / 2 + q * 0.74, 0.02), FLOOR + z) for q in (-1, 1)], 0.013, (44, 42, 42), 4)
        for s in (Side((a, -w), (CELL, -w)), Side((CELL, w), (a, w))):
            s.panel(m, PLASTER, box(0, z0, s.L, top), pl(WALL))
        s = Side((a, w), (a, -w))
        s.panel(m, PLASTER, peak(s), pl(WALL))
        # the portico: the gable wall at its far end with an arch, open sides over the path
        s = Side((b, -w), (b, w))
        hole = arch(s.L / 2, FLOOR + 0.9, 1.5, 1.7)
        for t, o in ((s, 0.0), (Side((b - 0.34, w), (b - 0.34, -w)), 0.0)):
            t.panel(m, PLASTER, peak(t).difference(hole), pl(WALL), o)
        s.rims(m, PLASTER, peak(s).difference(hole), pl(WALL), -0.34, 0.0)
        for v in (-w + 0.15, w - 0.15):                          # the beam from the room to the far wall
            m.prism(PLASTER, [(CELL - 0.1, v - 0.12), (b - 0.1, v - 0.12), (b - 0.1, v + 0.12), (CELL - 0.1, v + 0.12)], top - 0.3, top - 0.04, pl((104, 78, 60)), bottom=True)
        for u in (CELL + 0.6, (CELL + b) / 2, b - 0.9):
            d.tube(PLASTER, [d.F.W(u, -w, top - 0.1), d.F.W(u, w, top - 0.1)], 0.07, pl((104, 78, 60)), 4)
        roof.build(m, PIODE, ROOF, th=0.1, trim=(96, 78, 64), soffit=(116, 90, 70))


PIECES = (Cappella,)
