"""The sanctuary of the Madonna del Sasso over Locarno by hand from free photos (2026-12-26): the church with its portico, bell
tower, galleries and high stone foot, the terrace before it with the arcaded walk below, the garden, the convent round its court.

The survey's church had one plain yellow box with a made-up spire: it goes, walls and roofs. The convent keeps its roofs and gets its walls
again. Plan and heights: survey (swissBUILDINGS3D, surface and terrain model); looks: docs/madonna_sasso_foto.md; nothing of a photo is a texture.

Plan of the church: u from the front (0) to the apse (43), v to the north. The terrace is at 359.9 m.
"""
import math
import numpy as np
import shapely
from shapely.geometry import Polygon, box
import bellinzona_kit as bk
import facciate as fc
import sasso_kit as sk
from case_kit import Frame, PLASTER, PLASTER_MEAN, tint
from facciate import DEPTH, STONE, arch, lunette, rect
from locarno_castello import RUBBLE, RUBBLE_TILE
from lugano_riva import atlas
from sasso_kit import (ATLAS, COBBLES, COPPER, CREAM, CUT, GNEISS, GRANITE, IRON, METAL, OCHRE, PALE_OCHRE, ROSSO, TILE_BROWN, TILE_RED, WHITE,
                       column, cross, gallery, red_window, stone_arches, trim, twin, vault)

C = Frame((-6189.8, 20287.4), (-6189.8 + 9.835, 20287.4 + 1.81))
G = 359.9                                                 # the terrace
S0, N0 = -11.2, 8.5                                        # the front, south and north end
FOOT = 338.0
P_ = lambda c: tint(c, PLASTER_MEAN)


class Chiesa(sk.Pianta):
    F = C
    ZLO, ZHI = 330.0, 400.0
    CUTS = Polygon([(-1.6, -14.2), (-1.6, 6.9), (1.7, 6.9), (1.7, 9.9), (15.2, 11.6), (34, 7), (44.5, 3.5), (44.5, -8), (38.5, -14), (24.6, -14.2)])

    def outline(self):
        return self.CUTS

    def build(self, A, g):
        self.A = A
        self.fronte()
        self.portico()
        self.sud()
        self.abside()
        self.nord()
        self.tetti()
        self.campanile()

    # ---------------------------------------------------------------- the front
    def fronte(self):
        z1, zc = 366.95, 9.85
        with self.side((0, S0), (0, N0)) as f:
            L, m, d = f.L, f.m, f.d
            pier, p = 0.9, (L - 0.9) / 5
            us = [pier / 2 + p * (i + 0.5) for i in range(5)]
            w, spring = p - 0.44, 364.0
            holes = [arch(u, G - 0.6, w, spring - G + 0.6 + w / 2, 15) for u in us]
            body = box(0, G - 0.6, L, z1).difference(shapely.unary_union(holes))
            f.plate(m, PLASTER, body, DEPTH, P_(OCHRE))
            sk.back_face(f, body, -0.12, P_((214, 184, 120)))
            for h in holes:
                f.rim(m, PLASTER, h.exterior.coords, -0.12, DEPTH, P_(CREAM), inward=True, skip_z=G - 0.5)
                f.relief(h.buffer(0.2, quad_segs=5).difference(h).intersection(box(0, spring, L, z1)), DEPTH - 0.01, DEPTH + 0.07, GRANITE)
                a, _, b, t = h.bounds
                d.box(STONE, (a + b) / 2 - 0.12, (a + b) / 2 + 0.12, DEPTH, DEPTH + 0.16, t - 0.02, t + 0.34, GRANITE, 2.0, skip=("-v",))
            for i in range(6):
                u = pier / 2 + p * i
                if 0 < i < 5:
                    column(f, u, 0.1, G + 0.1, spring, 0.23, GRANITE, 14, plinth=0.85)
                    tri = Polygon([(u - 0.95, 365.75), (u + 0.95, 365.75), (u + 0.12, 364.35), (u - 0.12, 364.35)]).difference(shapely.unary_union([h.buffer(0.26) for h in holes]))
                    f.relief(tri, DEPTH, DEPTH + 0.025, CREAM)
                    f.relief(lunette(u, 365.2, 0.3).union(Polygon([(2 * u - x, 730.4 - z) for x, z in lunette(u, 365.2, 0.3).exterior.coords])), DEPTH, DEPTH + 0.05, OCHRE)
                else:
                    s = 0 if i == 0 else L
                    a, b = sorted((s, s + (1 if i == 0 else -1) * 0.68))
                    d.box(STONE, a, b, -0.14, DEPTH + 0.1, G - 0.2, G + 0.95, GRANITE, 2.0, skip=("-z",))
                    d.box(STONE, a, b, -0.14, DEPTH + 0.07, spring - 0.24, spring, CREAM, 2.0)
                    d.box(STONE, a, b - 0.12, DEPTH, DEPTH + 0.05, G + 0.95, spring - 0.24, CREAM, 2.0, skip=("-v",))
            # architrave, painted frieze with its medallions, cornice
            f.band(365.86, 0.2, 0.08, GRANITE, 0, L)
            for i in range(5):
                d.picture(ATLAS, us[i], DEPTH, 366.08, p - 0.5, 0.62, "+v", f.A, "fregio", off=0.012)
            for i in range(6):
                u = min(max(pier / 2 + p * i, 0.3), L - 0.3)
                a = np.linspace(0, 2 * math.pi, 13)[:-1]
                f.relief(Polygon([(u + 0.25 * math.cos(t), 366.4 + 0.25 * math.sin(t)) for t in a]), DEPTH, DEPTH + 0.07, (240, 238, 230))
            f.cornice(366.72, 0.55, 0.5, CREAM, 0, L)
            # the upper storey
            a, b = zc - 6.4, zc + 6.4
            rose = Polygon([(zc + 1.02 * math.cos(t), 369.25 + 1.02 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 25)[:-1]])
            wins = []
            for u in (zc - 4.15, zc + 4.15):
                wins += twin(f, u, 368.05, 1.25, 1.85, "f_piombo")
                t = arch(u, 368.05, 1.62, 2.45, 13)
                f.relief(t.buffer(0.1, quad_segs=4).difference(t).intersection(box(0, 369.4, L, 372)), DEPTH, DEPTH + 0.08, CREAM)
                f.relief(Polygon([(u + 0.18 * math.cos(q), 370.06 + 0.18 * math.sin(q)) for q in np.linspace(0, 2 * math.pi, 11)[:-1]]), DEPTH, DEPTH + 0.06, OCHRE)
                for s in (-1, 1):
                    f.relief(rect(u + s * 1.0, 367.35, 0.24, 3.1), DEPTH, DEPTH + 0.09, CREAM)
                d.box(STONE, u - 1.3, u + 1.3, DEPTH, DEPTH + 0.22, 370.5, 370.62, CREAM, 2.0, skip=("-v",))
                hat = Polygon([(u - 1.32, 370.62), (u + 1.32, 370.62), (u, 371.02)])
                f.relief(hat, DEPTH, DEPTH + 0.06, OCHRE)
                f.relief(hat.difference(Polygon([(u - 0.8, 370.68), (u + 0.8, 370.68), (u, 370.9)])), DEPTH, DEPTH + 0.2, CREAM)
            f.wall(367.2, 371.15, OCHRE, PLASTER, [(rose, "f_piombo"), *wins], a, b)
            for r0, r1, o in ((1.02, 1.2, 0.1), (1.38, 1.46, 0.06)):
                ring = lambda r: Polygon([(zc + r * math.cos(t), 369.25 + r * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 25)[:-1]])
                f.relief(ring(r1).difference(ring(r0)), DEPTH - 0.02, DEPTH + o, CREAM)
            W = d.F.W                                        # eight petals round a hub
            for t in np.arange(8) * math.pi / 4 + math.pi / 8:
                d.tube(STONE, [W(zc + r * math.cos(t), 0.2, 369.25 + r * math.sin(t)) for r in (0.2, 0.74)], 0.045, CREAM, k=4)
                q = [W(zc + 0.86 * math.cos(t + e) * k, 0.2, 369.25 + 0.86 * math.sin(t + e) * k) for e, k in ((0, 0.86), (0.14, 1.05), (math.pi / 8, 1.16), (math.pi / 4 - 0.14, 1.05), (math.pi / 4, 0.86))]
                d.tube(STONE, q, 0.05, CREAM, k=4)
            d.tube(STONE, [W(zc + 0.2 * math.cos(t), 0.2, 369.25 + 0.2 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 9)], 0.05, CREAM, k=4)
            for u in (a + 0.3, zc - 2.2, zc + 2.2, b - 0.3):
                d.box(STONE, u - 0.3, u + 0.3, DEPTH, DEPTH + 0.2, 367.2, 367.75, CREAM, 2.0, skip=("-v",))
                d.box(STONE, u - 0.23, u + 0.23, DEPTH, DEPTH + 0.13, 367.75, 370.75, CREAM, 2.0, skip=("-v",))
                bk.lathe(d, STONE, u, DEPTH + 0.06, [(0.2, 370.72), (0.23, 370.82), (0.2, 370.9), (0.32, 371.08)], CREAM, 8)
                d.box(STONE, u - 0.33, u + 0.33, DEPTH, DEPTH + 0.26, 371.08, 371.18, CREAM, 2.0, skip=("-v",))
            for z in (369.55, 368.0):
                for s0, s1 in ((a + 0.55, a + 1.15), (zc - 2.0, zc - 1.5), (zc + 1.5, zc + 2.0), (b - 1.15, b - 0.55)):
                    d.box(STONE, s0, s1, DEPTH, DEPTH + 0.05, z, z + 0.09, CREAM, 2.0, skip=("-v",))
            f.cornice(371.15, 0.62, 0.75, CREAM, a - 0.75, b + 0.75, dentil=0.46)
            d.box(METAL, a - 0.82, b + 0.82, 0, DEPTH + 0.82, 371.77, 371.83, COPPER, skip=("-v",))
            # the attic with its picture and the half dome
            a2, b2 = zc - 2.45, zc + 2.45
            m.box(PLASTER, a2, b2, -0.55, DEPTH + 0.05, 371.7, 373.3, P_(OCHRE), 2.0, skip=("-z",))
            d.picture(ATLAS, zc, DEPTH + 0.05, 371.98, 4.0, 1.22, "+v", f.A, "quadro", off=0.012)
            for u in (a2 + 0.2, b2 - 0.2):
                d.box(STONE, u - 0.2, u + 0.2, DEPTH, DEPTH + 0.14, 371.83, 373.2, CREAM, 2.0, skip=("-v",))
            for z0, h, o in ((373.2, 0.18, 0.16), (373.38, 0.18, 0.34), (373.56, 0.2, 0.62)):
                d.box(STONE, a2 - o, b2 + o, -0.6 - o * 0.6, DEPTH + 0.05 + o, z0, z0 + h, CREAM, 2.0)
            for u in np.linspace(a2 + 0.1, b2 - 0.1, 12):
                d.box(STONE, u - 0.08, u + 0.08, DEPTH, DEPTH + 0.5, 373.38, 373.56, CREAM, 2.0, skip=("-v",))
            d.box(METAL, a2 - 0.68, b2 + 0.68, -1.0, DEPTH + 0.72, 373.76, 373.81, COPPER)
            R, zb = 1.5, 373.8
            disc = lunette(zc, zb, R, 17)
            f.plate(m, PLASTER, disc, DEPTH + 0.1, P_((230, 196, 124)))
            f.relief(disc.difference(lunette(zc, zb, R - 0.2, 17)), DEPTH, DEPTH + 0.22, CREAM)
            k = 10
            q = lambda i, j: d.F.W(zc + R * math.cos(math.pi * i / k), DEPTH + 0.1 - 1.5 * math.sin(math.pi * i / k) * math.sin(math.pi / 2 * j / 5) * 1.0,
                                   zb + R * math.sin(math.pi * i / k) * math.cos(math.pi / 2 * j / 5))
            for i in range(k):
                for j in range(5):
                    X = [q(i, j), q(i + 1, j), q(i + 1, j + 1), q(i, j + 1)]
                    mid = np.mean(X, 0) - d.F.W(zc, DEPTH, zb)
                    d.quad(METAL, X, mid, [(0, 0), (1, 0), (1, 1), (0, 1)], COPPER)
            cross(d, zc, DEPTH + 0.05, zb + R - 0.05, 1.15, 0.035, IRON, ball=0.16)
            # the low side bays
            for u0, u1 in ((0.0, a), (b, L)):
                f.wall(367.2, 368.7, OCHRE, PLASTER, u0=u0, u1=u1)
                u = (u0 + u1) / 2
                h = lunette(u, 367.38, 1.15, 13)
                f.relief(h.difference(lunette(u, 367.38, 0.95, 13)), DEPTH, DEPTH + 0.07, WHITE)
                e = np.linspace(0, 2 * math.pi, 13)[:-1]
                f.relief(Polygon([(u + 0.33 * math.cos(t), 367.85 + 0.33 * math.sin(t)) for t in e]).difference(Polygon([(u + 0.23 * math.cos(t), 367.85 + 0.23 * math.sin(t)) for t in e])),
                         DEPTH, DEPTH + 0.06, CREAM)
                d.box(STONE, u0, u1, -0.1, DEPTH + 0.18, 368.55, 368.75, CREAM, 2.0)
                d.box(METAL, u0, u1, -0.1, DEPTH + 0.22, 368.75, 368.8, COPPER)
                s = 0.25 if u0 == 0 else L - 0.25
                d.box(STONE, s - 0.22, s + 0.22, DEPTH, DEPTH + 0.12, 367.2, 368.55, CREAM, 2.0, skip=("-v",))
            d.box(STONE, 0.0, 0.55, -0.2, DEPTH + 0.1, 368.75, 369.25, GRANITE, 2.0)
        # the sides and the back of the upper storey, over the roofs
        va, vb = S0 + zc - 6.4, S0 + zc + 6.4
        for p0, p1 in (((4.0, va), (0.3, va)), ((0.3, vb), (4.0, vb))):
            with self.side(p0, p1) as f:
                f.wall(366.8, 371.15, (222, 184, 116))
                f.band(367.3, 0.2, 0.05, CREAM, 0, f.L)
                for u in (0.25, f.L - 0.25):
                    f.d.box(STONE, u - 0.23, u + 0.23, DEPTH, DEPTH + 0.1, 367.5, 370.9, CREAM, 2.0, skip=("-v",))
                f.cornice(371.15, 0.62, 0.7, CREAM, 0, f.L, dentil=0.46)
                f.d.box(METAL, 0, f.L, 0, DEPTH + 0.78, 371.77, 371.83, COPPER, skip=("-v",))
        with self.side((4.0, vb), (4.0, va)) as f:
            bk.outline_wall(f, Polygon([(0, 366.5), (f.L, 366.5), (f.L, 371.6), (f.L / 2, 373.0), (0, 371.6)]), [], P_((222, 184, 116)), PLASTER)
        c = (va + vb) / 2
        self.roof([(0.4, va, 371.7), (4.3, va, 371.7), (4.3, c, 373.1), (0.4, c, 373.1)], [(0.4, vb, 371.7), (4.3, vb, 371.7), (4.3, c, 373.1), (0.4, c, 373.1)], col=TILE_RED)
        # the small bell gable on the north bay
        with self.side((0.9, 6.2), (0.9, 7.8)) as f:
            bk.outline_wall(f, Polygon([(0, 368), (1.6, 368), (1.6, 370.3), (0.8, 370.9), (0, 370.3)]).difference(arch(0.8, 368.9, 0.7, 1.35)), [], P_(CREAM), PLASTER, back=-0.3, top=368)
            for s in (-1, 1):
                X = [(0.8 - s * 0.05, z, 371.1) for z in (-0.5, 0.5)] + [(0.8 + s * 1.05, z, 370.35) for z in (0.5, -0.5)]
                f.d.face(METAL, *X, (s * 0.6, 0, 0.8), (150, 88, 68))
            bk.lathe(f.d, METAL, 0.8, 0.0, [(0.26, 369.2), (0.2, 369.35), (0.13, 369.6), (0.05, 369.7)], (92, 84, 62), 8)

    def portico(self):
        """Floor, vaults, the painted back wall with its doors and barred windows, the white end house to the south."""
        with self.side((4.0, S0), (4.0, N0)) as f:           # the wall of the nave behind the portico
            L, A, d = f.L, f.A, f.d
            p = (L - 0.9) / 5
            fl = G + 0.12
            f.wall(G - 1, 367.2, (190, 152, 96))
            for i in range(5):
                u = 0.45 + p * (i + 0.5)
                win = i in (1, 3)
                d.picture(ATLAS, u, DEPTH, fl, p - 0.45, 5.3, "+v", A, "aff_finestra" if win else "aff_porta", off=0.012)
                if win:
                    h = rect(u, fl + 2.25, 1.05, 2.1)
                    d.picture(ATLAS, u, DEPTH, fl + 2.25, 1.05, 2.1, "+v", A, "grata", off=0.025)
                    f.relief(h.buffer(0.07, join_style="mitre").difference(h), DEPTH, DEPTH + 0.05, (120, 110, 100))
                else:
                    w, hh = (1.5, 2.75) if i == 2 else (1.35, 2.45)
                    d.picture(ATLAS, u, DEPTH, fl, w, hh, "+v", A, "porta", off=0.03)
                    h = rect(u, fl, w, hh)
                    f.relief(fc.around(h, 0.26), DEPTH, DEPTH + 0.14, GRANITE)
                    d.box(STONE, u - w / 2 - 0.34, u + w / 2 + 0.34, DEPTH, DEPTH + 0.2, fl + hh + 0.26, fl + hh + 0.62, GRANITE, 2.0, skip=("-v",))
                    d.box(STONE, u - w / 2 - 0.46, u + w / 2 + 0.46, DEPTH, DEPTH + 0.32, fl + hh + 0.62, fl + hh + 0.76, GRANITE, 2.0, skip=("-v",))
            for i in range(6):                               # pilasters of grey stone under the vaults
                u = min(max(0.45 + p * i, 0.2), L - 0.2)
                d.box(STONE, u - 0.2, u + 0.2, DEPTH, DEPTH + 0.16, fl, 363.75, (150, 152, 150), 2.0, skip=("-v",))
                d.box(STONE, u - 0.28, u + 0.28, DEPTH, DEPTH + 0.24, 363.75, 364.0, GRANITE, 2.0, skip=("-v",))
            v1 = 4.0 + DEPTH - 0.34                          # the inner face of the arcade, in this wall's frame
            for i in range(5):
                a, b = 0.45 + p * i, 0.45 + p * (i + 1)
                if i == 2:
                    vault(f, a, b, DEPTH, v1, 364.0, 365.95, (255, 255, 255), 8, ATLAS, "volta")
                else:
                    vault(f, a, b, DEPTH, v1, 364.0, 365.95, P_((222, 196, 140)))
            for u, n in ((0.02, 1), (L - 0.02, -1)):
                f.m.face(PLASTER, (u, DEPTH, G - 1), (u, v1, G - 1), (u, v1, 367), (u, DEPTH, 367), (n, 0, 0), P_((200, 160, 104)), 2.0)
            f.m.box(STONE, 0, L, 0, 4.3, G - 0.6, fl, (176, 172, 164), 2.0, skip=("-z",))
        with self.side((0, -13.1), (0, S0)) as f:
            f.wall(352, 366.2, WHITE, PLASTER, [(rect(f.x(0.6), G + 0.95, 0.75, 1.5), "buio")])
            f.d.box(STONE, 0, f.L, 0, DEPTH + 0.1, 366.2, 366.32, CREAM, 2.0)
        with self.side((4.1, -13.1), (0, -13.1)) as f:
            h = [(rect(f.x(0.5), 361.0, 0.8, 1.6), "grata"), (rect(f.x(0.5), 364.2, 0.55, 0.85), "f_scura")]
            f.wall(352, 366.1, OCHRE, PLASTER, h)
            for q, _ in h:
                red_window(f, q)
            f.quoins(355.5, 365.9, ROSSO, [(0, 1), (f.L, -1)], w=0.42, h=0.36, out=0.03)
        self.roof([(-0.1, -13.5, 365.95), (4.2, -13.5, 365.95), (4.2, S0 + 0.2, 366.8), (-0.1, S0 + 0.2, 366.8)])
        for a, b in ((S0, -7.75), (5.05, N0)):               # the roofs behind the low bays
            self.roof([(0.2, a, 368.5), (4.3, a, 368.5), (4.3, b, 368.75), (0.2, b, 368.75)])
        with self.side((4.0, S0), (0.3, S0)) as f:
            f.wall(365.8, 368.5, OCHRE)

    # ---------------------------------------------------------------- the flanks
    def sud(self):
        with self.side((19.4, -13.0), (4.0, -13.0)) as f:    # viewer's left = the front
            L = f.L
            f.wall(352, 360.4, OCHRE, PLASTER, [(arch(f.x(s), 356.0, 1.5, 2.6), "atrio") for s in (0.1, 0.24, 0.38)] + [(arch(f.x(0.87), 356.6, 0.75, 1.9), "f_scura")])
            gallery(f, f.x(0.76), L, 360.4, 363.95, 7, 360.0, 360.95, 362.45, OCHRE, deep=2.0, inner=(238, 234, 222), ring=ROSSO, r=0.12,
                    cells={1: ("porta_legno", 1.0, 2.1, 0.0), 4: ("porta_legno", 1.0, 2.1, 0.0)})
            q = arch(f.x(0.87), 360.9, 0.75, 1.9)
            f.wall(360.4, 363.95, OCHRE, PLASTER, [(q, "f_piombo")], 0.0, f.x(0.76))
            red_window(f, q)
            f.quoins(356.2, 363.8, ROSSO, [(f.x(0.76), -1)], w=0.42, h=0.36, out=0.03)
            f.band(363.85, 0.14, 0.12, CREAM, 0, L)
        with self.side((19.4, -11.0), (4.0, -11.0)) as f:    # over the loggia's roof: half-round windows
            lu = [lunette(f.x(s), 364.65, 0.62) for s in (0.12, 0.38, 0.64, 0.9)]
            f.wall(363, 365.95, OCHRE, PLASTER, [(h, "f_luna") for h in lu])
            for h in lu:
                trim(f, h, 0.14, ROSSO, 0.04)
        for p, q in (((24.0, -13.0), (19.4, -13.0)), ((24.0, -10.6), (24.0, -13.0)), ((19.4, -13.0), (19.4, -10.8))):
            with self.side(p, q) as f:                       # the plain block at the foot of the tower
                f.wall(355.6, 365.2, (222, 176, 96))
                f.wall(FOOT, 355.6, GNEISS, RUBBLE, tile=RUBBLE_TILE)
                f.band(355.45, 0.3, 0.05, ROSSO, 0, f.L)
        with self.side((28.6, -10.6), (24.0, -10.6)) as f:
            up, mid = lunette(f.x(0.3), 363.55, 0.6), rect(f.x(0.3), 359.2, 1.0, 2.4)
            w = twin(f, f.x(0.74), 361.2, 1.0, 2.2, "f_bianca", red=ROSSO) + twin(f, f.x(0.74), 355.8, 1.0, 2.0, "f_bianca", red=ROSSO)
            f.wall(353.6, 366.0, OCHRE, PLASTER, [(up, "f_luna"), (mid, "f_bianca"), *w])
            for h in (up, mid):
                red_window(f, h)
            f.quoins(353.9, 365.9, ROSSO, [(0, 1), (f.x(0.52), -1)], w=0.42, h=0.36, out=0.03)
            stone_arches(f, 0, f.L, FOOT, 353.6, [arch(f.x(0.7), 346.5, 1.3, 4.6)], deep=0.9)
            f.band(353.45, 0.3, 0.05, ROSSO, 0, f.L)
        T = [(37.6, -10.2), (35.4, -11.4), (28.6, -11.4), (28.6, -10.4)]
        for i, (p, q) in enumerate(zip(T[:-1], T[1:])):
            with self.side(p, q) as f:
                hs = []
                if i == 0:
                    hs = [(rect(f.L / 2, 361.2, 0.8, 1.7), "f_bianca"), (rect(f.L / 2, 356.2, 0.8, 2.0), "f_bianca"), (arch(f.L / 2, 364.1, 0.75, 1.0), "f_bianca")]
                elif i == 1:
                    hs = [(rect(f.x(s), z, 0.85, h), "f_bianca") for s in (0.3, 0.7) for z, h in ((361.0, 1.9), (356.0, 1.9))] + [(arch(f.x(0.5), 364.2, 0.8, 1.05), "f_bianca")]
                f.wall(352.6, 366.0, OCHRE, PLASTER, hs)
                for h, _ in hs:
                    red_window(f, h)
                f.quoins(352.9, 365.9, ROSSO, [(0, 1), (f.L, -1)], w=0.42, h=0.36, out=0.03)
                f.wall(FOOT, 352.6, GNEISS, RUBBLE, tile=RUBBLE_TILE)
                f.band(352.45, 0.3, 0.05, ROSSO, 0, f.L)
        with self.side((37.6, -6.3), (37.6, -10.2)) as f:
            f.wall(352.6, 366.6, OCHRE)
            f.wall(FOOT, 352.6, GNEISS, RUBBLE, tile=RUBBLE_TILE)
            f.band(352.45, 0.3, 0.05, ROSSO, 0, f.L)

    def abside(self):
        """The tall choir over the valley: five sides, red corner stones, three rows of windows, arches in its stone foot."""
        P = [(35.5, 2.9), (40.1, 2.5), (42.9, -0.3), (42.6, -4.2), (39.9, -6.3), (37.6, -6.4)]
        for i, (p, q) in enumerate(zip(P[:-1], P[1:])):
            with self.side(p, q) as f:
                c, wide = f.L / 2, f.L > 2.6
                hs = []
                if wide:
                    hs = [(rect(c, 366.3, 0.62, 1.05), "f_scura"), (arch(c, 359.7, 1.15, 4.3, 11), "f_alta"), (lunette(c, 354.6, 0.92, 13), "f_luna")]
                f.wall(351.6, 368.6, OCHRE, PLASTER, hs)
                for k, (h, _) in enumerate(hs):
                    red_window(f, h, sill=k < 2)
                f.quoins(351.9, 368.3, ROSSO, [(0, 1), (f.L, -1)], w=0.45, h=0.36, out=0.03)
                f.band(358.2, 0.26, 0.04, ROSSO, 0, f.L)
                f.band(351.45, 0.34, 0.06, ROSSO, 0, f.L)
                stone_arches(f, 0, f.L, 332.0, 351.6, [arch(c, 345.6, 1.6, 4.6)] if wide else [], deep=1.2)
        # the walls of the nave over the aisles
        for p, q in (((37.6, -6.4), (4.0, -6.4)), ((4.0, 2.7), (35.5, 2.7))):
            with self.side(p, q) as f:
                f.wall(366.0, 368.6, PALE_OCHRE)

    def nord(self):
        """Towards the funicular: two galleries of small arches over high arches of rough stone, the rounded end house."""
        with self.side((1.6, 8.8), (4.6, 8.8)) as f:
            hs = [(rect(f.L / 2, 361.2, 0.85, 1.6), "f_scura"), (rect(f.L / 2, 364.4, 0.7, 0.9), "f_scura")]
            f.wall(357.5, 366.4, PALE_OCHRE, PLASTER, hs)
            stone_arches(f, 0, f.L, 342.0, 357.5, [arch(f.L / 2, 350, 1.7, 5.6)])
        with self.side((4.6, 8.6), (14.5, 8.6)) as f:
            f.wall(358.7, 360.5, PALE_OCHRE)
            gallery(f, 0, f.L, 360.5, 365.1, 6, 359.9, 360.85, 363.35, PALE_OCHRE, inner=(220, 200, 146), ring=CREAM, r=0.12,
                    cells={2: ("f_scura", 0.9, 1.7, 1.2), 5: ("f_scura", 0.9, 1.7, 1.2)})
            f.band(358.75, 0.16, 0.08, CREAM, 0, f.L)
            stone_arches(f, 0, f.L, 340.0, 358.7, [arch(f.L * s, 349.5, 2.35, 8.2, 11) for s in (0.18, 0.5, 0.82)], (188, 183, 172))
        with self.side((14.5, 8.6), (14.5, 6.9)) as f:
            f.wall(358.7, 365.4, PALE_OCHRE)
            f.wall(340, 358.7, (188, 183, 172), RUBBLE, tile=RUBBLE_TILE)
        E = (29.5, 4.8)
        with self.side((14.5, 6.9), E) as f:
            f.wall(359.5, 361.0, PALE_OCHRE)
            gallery(f, 0, f.L, 361.0, 365.5, 9, 360.4, 361.3, 363.75, PALE_OCHRE, inner=(224, 204, 150), ring=CREAM, r=0.12, cells={0: ("f_alta", 1.1, 3.0, 0.5), 4: ("f_scura", 0.8, 1.5, 1.4)})
            f.band(359.55, 0.16, 0.08, CREAM, 0, f.L)
            stone_arches(f, 0, f.L, 338.0, 359.5, [arch(f.L * (0.12 + 0.19 * i), 349.0, 2.1, 9.5, 11) for i in range(5)], (188, 183, 172))
        P = [E, (33.0, 4.3), (35.2, 3.7), (36.6, 2.6)]
        for i, (p, q) in enumerate(zip(P[:-1], P[1:])):
            with self.side(p, q) as f:
                hs = []
                if i == 0:
                    hs = twin(f, f.L / 2, 360.9, 1.15, 2.4, "f_scura") + [(arch(f.L / 2, 355.4, 1.05, 1.9), "f_scura")]
                    trim(f, hs[-1][0], 0.16, CREAM, 0.05, True)
                f.wall(353.6, 365.9, (226, 196, 122), PLASTER, hs)
                f.band(359.55, 0.16, 0.06, CREAM, 0, f.L)
                f.wall(336, 353.6, (188, 183, 172), RUBBLE, tile=RUBBLE_TILE)

    # ---------------------------------------------------------------- roofs, tower
    def tetti(self):
        b, r = TILE_BROWN, TILE_RED
        R0, R1 = (3.9, -2.0, 371.0), (37.6, -2.0, 371.0)
        n0, n1, a1, a2, a3, s1, s0 = (3.9, 3.2, 368.4), (36.0, 3.2, 368.4), (40.5, 3.1, 368.4), (43.5, -0.1, 368.4), (43.2, -4.5, 368.4), (40.1, -6.9, 368.4), (3.9, -6.9, 368.4)
        self.roof([n0, n1, R1, R0], [n1, a1, R1], col=b)
        self.roof([a1, a2, R1], [a2, a3, R1], [a3, s1, R1], [s1, s0, R0, R1], col=r)
        for p, q in ((n0, n1), (n1, a1), (a1, a2), (a2, a3), (a3, s1), (s1, s0)):
            self.eave(p, q)
        # north aisle
        top = lambda u: (u, 2.7, 367.75)
        K = [(1.2, 9.3, 366.3), (4.5, 9.3, 366.3), (4.5, 9.2, 365.0), (14.9, 9.2, 365.0), (14.9, 7.4, 365.45), (29.7, 5.3, 365.8), (33.2, 4.8, 365.85), (35.5, 4.2, 365.85), (37.1, 2.8, 365.85)]
        self.roof([K[0], K[1], (4.5, 2.7, 368.3), (1.2, 2.7, 368.3)], [K[2], K[3], top(14.9), top(4.5)], [K[4], K[5], top(29.7), top(14.9)], [K[5], K[6], top(33.2), top(29.7)],
                  [K[6], K[7], top(33.2)], [K[7], K[8], top(33.2)], col=b)
        for i in (0, 2, 4, 5, 6, 7):
            self.eave(K[i], K[i + 1])
        # south aisle with the hipped end, the block of the tower, the loggia's metal roof
        self.roof([(3.9, -11.5, 365.85), (28.4, -11.1, 365.85), (28.4, -6.4, 367.4), (3.9, -6.4, 367.4)],
                  [(28.4, -11.9, 365.75), (35.6, -11.9, 365.75), (35.0, -6.4, 367.4), (28.4, -6.4, 367.4)], [(35.6, -11.9, 365.75), (38.1, -10.5, 365.75), (38.1, -6.2, 365.75), (35.0, -6.4, 367.4)],
                  [(19.0, -13.5, 364.9), (24.4, -13.5, 364.9), (24.4, -8.0, 367.0), (19.0, -8.0, 367.0)])
        self.roof([(3.9, -13.5, 363.95), (19.3, -13.5, 363.95), (19.3, -10.9, 364.5), (3.9, -10.9, 364.5)], col=(150, 148, 144), mat=METAL)
        for p, q in (((28.4, -11.9, 365.75), (28.4, -11.1, 365.85)), ((35.6, -11.9, 365.75), (28.4, -11.9, 365.75)), ((38.1, -10.5, 365.75), (35.6, -11.9, 365.75)), ((24.4, -13.5, 364.9), (19.0, -13.5, 364.9)),
                     ((19.3, -13.5, 363.95), (3.9, -13.5, 363.95)), ((28.4, -11.1, 365.85), (24.4, -11.2, 365.85))):
            self.eave(p, q)
        for p0, p1 in (((24.3, -10.6), (24.3, -13.1)), ((19.1, -13.1), (19.1, -10.6))):     # the cheeks of that block
            with self.side(p0, p1) as f:
                s = [(0, 366.0), (f.L, 365.0)] if p0[1] > p1[1] else [(0, 365.0), (f.L, 366.0)]
                bk.outline_wall(f, Polygon([(0, 363.5), (f.L, 363.5), s[1], s[0]]), [], P_(OCHRE), PLASTER)

    def campanile(self):
        """Open belfry with two bells to a side, small arches over it, four gables and the copper needle."""
        u0, u1, v0, v1 = 19.7, 24.0, -8.7, -4.4
        Q = [(u0, v0), (u0, v1), (u1, v1), (u1, v0)]
        for p, q in zip(Q, Q[1:] + Q[:1]):
            with self.side(p, q) as f:
                L, c = f.L, f.L / 2
                big = arch(c, 371.25, 1.75, 3.05, 13)
                f.wall(364.5, 370.7, OCHRE)
                f.wall(370.7, 377.0, OCHRE, PLASTER, [(big, None), *[(arch(c + k * 0.46, 375.35, 0.34, 1.05, 7), None) for k in range(-2, 3)]])
                W = [box(0, 370.7, L, 377.0).difference(big.union(shapely.unary_union([arch(c + k * 0.46, 375.35, 0.34, 1.05, 7) for k in range(-2, 3)])))]
                sk.back_face(f, W[0], fc.GLASS, P_((190, 160, 104)))
                for s in (0.33, L - 0.33):                   # corner pilasters of pale blocks
                    for i in range(17):
                        f.d.box(STONE, s - 0.33, s + 0.33, DEPTH, DEPTH + 0.09, 370.7 + 0.37 * i + 0.02, 370.7 + 0.37 * (i + 1) - 0.02, CREAM, 2.0, skip=("-v",))
                    f.d.box(STONE, s - 0.4, s + 0.4, DEPTH, DEPTH + 0.05, 365.5, 370.4, CREAM, 2.0, skip=("-v",))
                for z, h, o in ((370.4, 0.32, 0.16), (374.62, 0.16, 0.12), (375.15, 0.16, 0.16)):
                    f.band(z, h, o, CREAM)
                trim(f, big, 0.2, CREAM, 0.08)
                f.d.box(STONE, c - 1.2, c + 1.2, DEPTH, DEPTH + 0.14, 373.2, 373.36, CREAM, 2.0, skip=("-v",))
                for k in range(-1, 3):
                    column(f, c + (k - 0.5) * 0.46, DEPTH - 0.02, 375.35, 376.2, 0.05, CREAM, 6)
                f.cornice(376.85, 0.6, 0.62, CREAM, dentil=0.4)
                gab = Polygon([(0.15, 377.4), (L - 0.15, 377.4), (L - 0.15, 378.9), (c, 380.75), (0.15, 378.9)])
                f.plate(f.m, PLASTER, gab, DEPTH - 0.15, P_(CREAM))
                f.rim(f.m, PLASTER, gab.exterior.coords, -0.2, DEPTH - 0.15, P_(CREAM), inward=False)
                lu = lunette(c, 377.95, 1.4, 13)
                f.relief(lu, DEPTH - 0.15, DEPTH - 0.13, OCHRE)
                f.relief(lu.buffer(0.14, quad_segs=3).difference(lu).intersection(box(0, 377.95, L, 381)), DEPTH - 0.15, DEPTH - 0.05, CREAM)
                for s in (-1, 1):                            # the two copper slopes of the gable, back to the middle
                    a, b = f.m.F.W(c, DEPTH + 0.25, 380.95), f.m.F.W(c + s * (c + 0.2), DEPTH + 0.25, 378.8)
                    top, val = f.m.F.W(c, DEPTH - L / 2, 380.95), f.m.F.W(c + s * (c + 0.2), DEPTH - 0.0, 378.8)
                    n = np.cross(b - a, top - a)
                    n = n if n[2] > 0 else -n
                    for t in ([a, b, val], [a, val, top]):
                        f.d.tri(METAL, t, n, [(0, 0), (1, 0), (1, 1)], COPPER)
                        f.d.tri(METAL, [x - [0, 0, 0.06] for x in t], -n, [(0, 0), (1, 0), (1, 1)], (92, 96, 88))
                bk.lathe(f.d, METAL, c, -0.75, [(0.62, 371.7), (0.52, 371.85), (0.4, 372.3), (0.3, 372.75), (0.1, 372.9)], (104, 98, 78), 12)
                f.d.tube(METAL, [f.d.F.W(c - 1.0, -0.75, 373.0), f.d.F.W(c + 1.0, -0.75, 373.0)], 0.07, IRON, k=4)
        m, d, u, v = self.m, self.d, (u0 + u1) / 2, (v0 + v1) / 2
        R = 3.0 * 0.5 ** 0.5
        ring = lambda r, z: [self.F.W(u + r * math.cos(t), v + r * math.sin(t), z) for t in np.arange(4) * math.pi / 2 + math.pi / 4]
        prev = ring(R * 1.0, 379.6)
        for r, z in ((1.35, 380.9), (0.72, 383.1), (0.16, 385.8)):
            cur = ring(r, z)
            for i in range(4):
                X = [prev[i], prev[(i + 1) % 4], cur[(i + 1) % 4], cur[i]]
                d.quad(METAL, X, np.mean(X, 0) - self.F.W(u, v, 376.0), [(0, 0), (1, 0), (1, 1), (0, 1)], COPPER)
            prev = cur
        m.box(PLASTER, u0 + 0.1, u1 - 0.1, v0 + 0.1, v1 - 0.1, 370.55, 370.8, P_(CREAM), 2.0)
        m.box(PLASTER, u0 + 0.1, u1 - 0.1, v0 + 0.1, v1 - 0.1, 374.75, 374.95, P_((190, 160, 104)), 2.0)
        with self.side((u, v - 1), (u, v + 1)) as f:
            cross(f.d, 1.0, DEPTH, 385.7, 1.35, 0.04, (84, 112, 100), ball=0.26)


# ------------------------------------------------------------------ the terrace
CORNER, NORTH = (-5.0, -18.0), (-15.0, -1.0)               # the terrace's edge over the valley
WALK = [((0.6, -20.7), 351.35), ((-3.2, -16.6), 352.6), ((-5.7, -13.4), 353.45), ((-12.1, -2.6), 356.0), ((-14.3, -2.0), 356.35), ((-16.4, -1.7), 356.6), ((-19.4, 0.9), 357.05),
        ((-22.6, 3.8), 357.32)]


class Terrazza(sk.Pianta):
    """The square before the church, 10 m over the rock: paving, parapet with benches, the arcaded walk of the Via Crucis inside the
    wall, the broad steps down to the path and the garden with its two levels south of the church."""
    F = C
    ZLO, ZHI = 335.0, 364.5
    TOP = Polygon([(0.0, -13.1), (0.0, 6.9), (-7.7, 6.9), (-11.0, 7.7), (-11.0, 1.4), NORTH, CORNER, (-0.3, -13.5)])
    GARDEN = Polygon([(4.0, -13.0), (24.4, -13.0), (24.4, -16.6), (21.5, -18.4), (17.2, -18.6), (4.4, -18.2)])
    LAWN = Polygon([(4.4, -18.2), (17.2, -18.6), (19.6, -18.7), (18.6, -20.4), (16.2, -22.6), (12, -23.2), (6.8, -22.6), (4.0, -20.8)])

    def outline(self):
        return shapely.unary_union([self.TOP.buffer(2.6), self.GARDEN.buffer(1.2), self.LAWN.buffer(1.6), Polygon([(-24, 9), (-24, 2.5), (-15, -3.5), (-11, -2), (-11, 7.5), (-20.5, 9.7)]),
                                    Polygon([(-5.5, -19), (4.5, -23.4), (4.5, -13), (0, -13)]), Polygon([(24, -17), (27, -17), (30, -9), (24, -9)])]).difference(Chiesa.CUTS)

    def build(self, A, g):
        self.A = A
        m, d = self.m, self.d
        top = G
        m.poly_flat(STONE, np.array(self.TOP.exterior.coords)[:-1], top, True, (186, 182, 172), 2.0)
        m.poly_flat(STONE, np.array(self.TOP.exterior.coords)[:-1], top - 0.45, False, (140, 136, 128), 2.0)
        for u in (-3.2, -7.2, -11.0):                        # panels of river cobbles between the slabs
            for v in np.arange(-12.0, 5.0, 4.0):
                q = box(u - 1.45, v - 1.45, u + 1.45, v + 1.45).intersection(self.TOP.buffer(-0.7))
                if q.geom_type == "Polygon" and q.area > 2:
                    d.poly_flat(COBBLES, np.array(q.exterior.coords)[:-1], top + 0.012, True, (214, 210, 200), 4.0)
        # the wall over the valley: five windows and the gate of the walk; in it the walk itself
        with self.side(CORNER, NORTH) as f:                  # u from the corner to the north, the viewer's left = north
            L = f.L
            gate = arch(L - 2.1, 356.2, 2.0, 2.55, 11)
            wins = [arch(u, 352.85 + 0.17 * u, 1.75, 358.45 - 352.85 - 0.17 * u, 11) for u in np.linspace(2.6, L - 5.4, 5)]
            self.open_wall(f, 0, L, 338.0, top, [gate, *wins])
            for h in wins:
                a, b, c, _ = h.bounds
                f.d.box(STONE, a - 0.1, c + 0.1, -0.5, DEPTH + 0.12, b - 0.14, b, GRANITE, 2.0)
            for u in (4.4, 9.5):                             # blind arches in the masonry below
                h = arch(u, 343.6 + 0.25 * u, 2.2, 5.4, 11)
                f.relief(h.buffer(0.3, quad_segs=3).difference(h), DEPTH, DEPTH + 0.03, (232, 228, 218), RUBBLE, tile=1.1)
            self.parapet(f, 0, L)
        with self.side((-0.3, -13.5), CORNER) as f:
            gate = arch(f.L - 2.5, 351.9, 2.5, 4.2, 11)
            self.open_wall(f, 0, f.L, 344.0, top, [gate])
            self.parapet(f, 0, f.L)
        # floor, inner wall and roof of the walk
        pts, zs = np.array([p for p, _ in WALK]), [z for _, z in WALK]
        self.walk(pts, zs, 1.35, g)
        q = np.array([(-1.6, -15.2), (-4.6, -12.5), (-10.9, -1.9), (-12.6, -0.6), (-14.8, -0.5)])      # 1.4 m from the middle of the path
        inner = [tuple(p) for p in q]
        for p, q in zip(inner[:-1], inner[1:]):
            with self.side(q, p) as f:                       # looks to the valley
                f.wall(349.0, top - 0.4, (214, 208, 194), PLASTER, v=0.0 + DEPTH)
        # the broad steps from the terrace down to the west, beside the convent
        E0, E1 = [(-11.0, 1.4), (-11.0, 7.7)], [(-20.8, 5.0), (-20.4, 9.9)]
        n = 15
        at = lambda s, k: tuple(np.array(E0[k]) + s * (np.array(E1[k]) - E0[k]))
        for i in range(n):
            s0, s1 = i / n, (i + 1) / n
            q = [at(s0, 0), at(s1, 0), at(s1, 1), at(s0, 1)]
            z = top - (top - 357.3) * (i + 1) / n
            m.poly_flat(STONE, q, z, True, (180, 176, 166), 2.0)
            a, b = self.F.W(*at(s0, 0), z), self.F.W(*at(s0, 1), z)
            up = [0, 0, (top - 357.3) / n]
            m.quad(STONE, [a, b, b + up, a + up], np.array([*(-self.F.T), 0]), [(0, 0), (3, 0), (3, 0.1), (0, 0.1)], (156, 152, 144))
        with self.side(NORTH, (-20.8, 5.0)) as f:            # the wall that carries them, a parapet on it
            self.parapet(f, 0, f.L, slope=(top, 357.4))
            bk.outline_wall(f, Polygon([(0, 350.0), (f.L, 350.0), (f.L, 357.5), (0, top + 0.1)]), [], GNEISS, RUBBLE, tile=RUBBLE_TILE)
        m.poly_flat(STONE, [(-11.0, 1.4), NORTH, (-20.8, 5.0)], 357.3, True, (150, 146, 136), 2.0)
        for (u, v), h in (((-13.2, 0.0), 2.6), ((-11.6, 1.1), 2.2)):       # cypress and bushes in the corner
            d.blob("mp_kit_leaf", self.F.W(u, v, top + h * 0.5), (0.7, 0.7, h * 0.5), (58, 84, 48), np.random.default_rng(3))
        with self.side((-15.4, -1.2), (-14.6, -0.4)) as f:   # the obelisk on the corner
            bk.lathe(f.d, STONE, f.L / 2, 0.0, [(0.3, top), (0.3, top + 1.0), (0.36, top + 1.05), (0.2, top + 1.15), (0.05, top + 2.6)], GRANITE, 4)
        self.garden(g)

    def open_wall(self, f, u0, u1, z0, z1, holes, col=(206, 202, 192)):
        body = box(u0, z0, u1, z1 - 0.02).difference(shapely.unary_union(holes))
        f.plate(f.m, RUBBLE, body, DEPTH, col, RUBBLE_TILE)
        sk.back_face(f, body, -0.45, (190, 184, 172), RUBBLE, RUBBLE_TILE)
        for h in holes:
            f.rim(f.m, RUBBLE, h.exterior.coords, -0.45, DEPTH, col, inward=True, tile=RUBBLE_TILE)
        for u, s in ((u0, -1), (u1, 1)):
            f.m.face(RUBBLE, (u, -0.45, z0), (u, DEPTH, z0), (u, DEPTH, z1), (u, -0.45, z1), (s, 0, 0), col, RUBBLE_TILE)

    def parapet(self, f, u0, u1, slope=None, h=0.95):
        """A wall of rough stone with a granite top; slope: its height at u0 and u1."""
        a, b = slope or (G, G)
        for v, s in ((DEPTH, 1), (-0.1, -1)):
            q = Polygon([(u0, a - 0.05), (u1, b - 0.05), (u1, b + h), (u0, a + h)])
            f.plate(f.m, RUBBLE, q, v, (210, 206, 196), RUBBLE_TILE) if s > 0 else sk.back_face(f, q, v, (176, 172, 160), RUBBLE, RUBBLE_TILE)
        z = lambda u, k: a + (b - a) * (u - u0) / (u1 - u0) + k
        C4 = [(u0 - 0.05, -0.16), (u1 + 0.05, -0.16), (u1 + 0.05, DEPTH + 0.06), (u0 - 0.05, DEPTH + 0.06)]
        f.m.face(STONE, *[(u, v, z(u, h + 0.1)) for u, v in C4], (0, 0, 1), GRANITE, 2.0)
        for v, n in ((-0.16, -1), (DEPTH + 0.06, 1)):
            f.m.face(STONE, (u0, v, z(u0, h)), (u1, v, z(u1, h)), (u1, v, z(u1, h + 0.1)), (u0, v, z(u0, h + 0.1)), (0, n, 0), GRANITE, 2.0)
        if not slope:                                        # stone benches on the terrace's side
            f.m.box(STONE, u0 + 1.2, u1 - 1.2, -0.62, -0.1, G, G + 0.44, (172, 168, 158), 2.0, skip=("-z", "+v"))

    def walk(self, pts, zs, half, g):
        """The cobbled path of the Via Crucis along pts, its flanks walled down to the ground."""
        T = np.gradient(pts, axis=0)
        T /= np.hypot(*T.T)[:, None]
        N = np.c_[-T[:, 1], T[:, 0]]
        A, B = pts + N * half, pts - N * half
        for i in range(len(pts) - 1):
            P = [self.F.W(*A[i], zs[i]), self.F.W(*A[i + 1], zs[i + 1]), self.F.W(*B[i + 1], zs[i + 1]), self.F.W(*B[i], zs[i])]
            l0, l1 = (float(np.hypot(*(pts[:k + 1][1:] - pts[:k + 1][:-1]).T).sum()) if k else 0.0 for k in (i, i + 1))
            self.m.quad(COBBLES, P, (0, 0, 1), [(l0 / 4, 0.7), (l1 / 4, 0.7), (l1 / 4, 0), (l0 / 4, 0)], (212, 206, 194))
            for S, s in ((A, 1), (B, -1)):
                a, b = self.F.W(*S[i], zs[i]), self.F.W(*S[i + 1], zs[i + 1])
                lo = [min(float(g(*p[:2])) - 0.8, p[2] - 0.3) for p in (a, b)]
                n = s * np.array([*(N[i][0] * self.F.T + N[i][1] * self.F.N), 0])
                self.m.quad(RUBBLE, [np.array([*a[:2], lo[0]]), np.array([*b[:2], lo[1]]), b, a], n, [(l0 / 3.2, lo[0] / 3.2), (l1 / 3.2, lo[1] / 3.2), (l1 / 3.2, b[2] / 3.2), (l0 / 3.2, a[2] / 3.2)], GNEISS)
        for S in (A[-4:], B[-4:]):                           # railing where it leaves the terrace
            sk.rail(self.d, [tuple(p) for p in S], zs[-4:], h=1.0, col=(120, 124, 122), step=1.6, r=0.022)

    def garden(self, g):
        m, d = self.m, self.d
        for poly, z, col in ((self.GARDEN, 356.0, (150, 136, 108)), (self.LAWN, 354.1, (96, 122, 62))):
            R = np.array(poly.exterior.coords)[:-1]
            m.poly_flat("mp_kit_leaf" if col[1] > 121 and col[2] < 80 else "mp_kit_gravel", R, z, True, col, 2.0)
            low = min(float(g(*self.F.W(*p, 0)[:2])) for p in R) - 0.8
            m.ring(RUBBLE, R, low, z + 0.02, (206, 201, 190), RUBBLE_TILE)
        E = [(24.4, -13.3), (24.4, -16.6), (21.5, -18.4), (17.2, -18.6), (4.4, -18.2)]
        L_ = [(19.6, -18.7), (18.6, -20.4), (16.2, -22.6), (12, -23.2), (6.8, -22.6), (4.0, -20.8)]
        sk.rail(d, E, [356.0] * len(E), h=1.0, col=(150, 154, 152), step=1.8, r=0.02)
        sk.rail(d, L_, [354.1] * len(L_), h=1.0, col=(150, 154, 152), step=1.8, r=0.02)
        rng = np.random.default_rng(12)
        for u, v, r, h, c in ((5.6, -16.2, 1.9, 4.6, (104, 118, 88)), (9.0, -16.6, 1.2, 2.6, (72, 100, 46)), (12.4, -16.4, 1.3, 2.9, (78, 104, 44)), (15.4, -16.8, 1.2, 2.6, (70, 98, 46)),
                              (18.4, -16.4, 1.1, 2.3, (76, 104, 50))):
            x, y = self.F.W(u, v, 0)[:2]                     # olive tree and citrus bushes
            d.tube("mp_kit_bark", [(x, y, 355.8), (x, y, 356.0 + h * 0.5)], 0.1, (104, 90, 74), k=5)
            d.blob("mp_kit_leaf", (x, y, 356.0 + h * 0.66), (r, r, h * 0.36), c, rng)


# ------------------------------------------------------------------ the convent
class Convento(sk.Pianta, bk.Reskin):
    """The friars' house round its court: the survey's walls in plain plaster, and before them the fronts with their windows."""
    F = C
    MAT, COL, TILE = PLASTER, P_(WHITE), 2.0
    poly = Polygon([tuple(C.W(u, v, 0)[:2]) for u, v in ((-52, -3), (-24, 1.5), (-20.9, 9.4), (-11.2, 7.75), (-7.7, 6.95), (1.65, 6.95), (1.65, 16), (-2, 36), (-12, 46), (-52, 46))])
    DROP = (*bk.Reskin.DROP, "bld_landmark", "bld_landmark_lit", "bld_iron")
    WALLS = ("bld_plaster", "bld_stone", "bld_ashlar", "bld_landmark", "bld_landmark_lit")

    def outline(self):
        return Polygon([self.F.uv(np.array([*p, 0.0])) for p in self.poly.exterior.coords[:-1]])

    @classmethod
    def takes(cls, c, mat):
        return shapely.contains_xy(cls.poly, c[:, 0], c[:, 1]) if mat in cls.WALLS or mat in cls.DROP else np.zeros(len(c), bool)

    def lato(self, p, q):
        """A wall between two points of the level, on the survey's own line."""
        p, q = np.asarray(p, float), np.asarray(q, float)
        t = (q - p) / np.hypot(*(q - p))
        o = np.array([-t[1], t[0]]) * DEPTH
        return sk.Side(self, self.A, p + o, q + o, 400.0)

    def dress(self, A):
        self.A = A
        OC = (232, 200, 132)
        # the wing beside the terrace, towards the steps
        with self.lato((-6198.4, 20292.8), (-6212.4, 20293.8)) as f:        # viewer's left = the steps' foot
            L = f.L
            hs = [(rect(f.x(s), 361.2, 0.85, 2.0), "grata") for s in (0.2, 0.52, 0.8)]
            f.wall(352, 363.9, WHITE, PLASTER, hs)
            for h, _ in hs:
                trim(f, h, 0.14, CREAM, 0.04, True)
            f.d.picture(CUT, f.x(0.36), DEPTH, 361.6, 1.9, 1.9, "+v", A, "meridiana", off=0.02)
        with self.lato((-6191.9, 20294.3), (-6198.4, 20292.8)) as f:
            f.wall(359, 366.2, OCHRE)
            for u in (0.25, f.L - 0.25):
                f.d.box(STONE, u - 0.25, u + 0.25, DEPTH, DEPTH + 0.1, G, 366.0, CREAM, 2.0, skip=("-v",))
            nic = arch(f.L * 0.5, 361.3, 1.0, 2.3)
            f.relief(nic, DEPTH, DEPTH + 0.02, (196, 158, 108))
            trim(f, nic, 0.16, GRANITE, 0.12, True)
            bk.statue(f.d, f.L * 0.5, DEPTH + 0.2, 361.35, 1.6, (208, 204, 194))
        # the four sides of the court
        with self.lato((-6217.9, 20298.2), (-6204.7, 20297.5)) as f:        # the yellow wing with its upper loggia
            L = f.L
            lo = [arch(f.x(s), 353.6, 2.2, 3.1, 13) for s in (0.2, 0.46)]
            hi = [rect(f.x(s), 360.6, 0.95, 2.0) for s in (0.2, 0.46, 0.8)]
            f.wall(346, 352.4, (150, 150, 146))
            f.wall(352.4, 363.9, WHITE, PLASTER, [*[(h, "atrio") for h in lo], *[(h, "f_scura") for h in hi]])
            for s0, s1 in ((0.63, 0.96),):
                f.relief(box(f.x(s1), 353.0, f.x(s0), 359.2), DEPTH, DEPTH + 0.02, OC)
            for h in hi:
                a, b, c, e = h.bounds
                f.relief(box(a - 0.75, 360.0, c + 0.75, 363.2).difference(h.buffer(0.06, join_style="mitre")), DEPTH, DEPTH + 0.02, OC)
            f.band(359.5, 0.22, 0.08, CREAM, 0, L)
        SH = "persiana"

        def rows(f, zs, us, w=0.9, h=1.35, col=WHITE, z0=345.0, z1=360.4, more=()):
            hs = [(rect(f.x(s), z, w, h), "f_bianca") for z in zs for s in us]
            f.wall(z0, z1, col, PLASTER, [*hs, *more])
            for q, _ in hs:
                f.shutters(q, SH)
                a, b, c, _e = q.bounds
                f.d.box(STONE, a - 0.08, c + 0.08, DEPTH, DEPTH + 0.1, b - 0.09, b, GRANITE, 2.0, skip=("-v",))
        with self.lato((-6204.5, 20311.0), (-6217.7, 20310.5)) as f:        # north side: the arch and the painted panels
            q = arch(f.x(0.13), 348.8, 2.2, 3.7, 13)
            rows(f, (357.9, 354.9), (0.12, 0.38, 0.62, 0.86), more=[(q, "atrio")])
            trim(f, q, 0.2, GRANITE, 0.06)
            f.relief(box(f.x(0.96), 349.4, f.x(0.32), 353.4), DEPTH, DEPTH + 0.02, OC)
            for s in (0.32, 0.48, 0.8, 0.96):
                f.d.box(STONE, f.x(s) - 0.22, f.x(s) + 0.22, DEPTH, DEPTH + 0.05, 349.4, 353.4, CREAM, 2.0, skip=("-v",))
            f.d.picture(ATLAS, f.x(0.64), DEPTH, 350.4, 1.5, 1.8, "+v", A, "grata", off=0.04)
        with self.lato((-6218.4, 20310.6), (-6218.6, 20298.2)) as f:        # west side: the old house with two arches
            ar = [arch(f.x(s), 348.7, 2.5, 3.7, 13) for s in (0.18, 0.42)]
            win = [(rect(f.x(s), 354.6, 0.85, 1.6), "f_scura") for s in (0.2, 0.44, 0.53, 0.8)] + [(rect(f.x(0.8), 351.0, 0.8, 1.7), "f_scura")]
            f.wall(345, 358.0, (226, 218, 196), PLASTER, [*[(h, "atrio") for h in ar], *win])
            for h, _ in win:
                trim(f, h, 0.1, GRANITE, 0.04, True)
            for h in ar:
                trim(f, h, 0.18, GRANITE, 0.05)
            column(f, f.x(0.30), DEPTH, 348.7, 351.2, 0.17, GRANITE, 8)
            f.relief(box(f.x(0.665) - 0.05, 354.4, f.x(0.665) + 0.05, 356.6).union(box(f.x(0.665) - 0.5, 355.9, f.x(0.665) + 0.5, 356.0)), DEPTH, DEPTH + 0.08, (92, 62, 46))
        with self.lato((-6204.6, 20297.6), (-6204.2, 20311.0)) as f:
            rows(f, (357.9, 354.9), (0.2, 0.42, 0.64, 0.86), more=[(arch(f.x(0.5), 348.7, 1.5, 2.6), "porta_legno")])
        # outside
        with self.lato((-6197.3, 20318.2), (-6198.0, 20300.4)) as f:        # to the path and the funicular
            por = rect(f.x(0.42), 347.6, 1.2, 2.5)
            rows(f, (357.0, 353.2), (0.1, 0.3, 0.55, 0.78), 0.75, 1.3, (226, 224, 214), 341, 360.2, [(por, "porta_legno")])
            trim(f, por, 0.3, (206, 196, 170), 0.12)
            f.relief(Polygon([(f.x(0.42) - 1.1, 350.5), (f.x(0.42) + 1.1, 350.5), (f.x(0.42), 351.3)]), DEPTH, DEPTH + 0.2, (206, 196, 170))
        BE, BAND = (216, 210, 192), (190, 184, 166)
        for p, q, n in (((-6216.3, 20326.1), (-6207.6, 20326.4), 3), ((-6204.6, 20324.5), (-6204.4, 20318.3), 1), ((-6207.6, 20324.6), (-6204.6, 20324.5), 1), ((-6220.0, 20324.1), (-6216.3, 20324.2), 1),
                        ((-6207.6, 20326.4), (-6207.6, 20324.6), 0), ((-6216.3, 20324.2), (-6216.3, 20326.1), 0)):
            with self.lato(p, q) as f:                       # the choir of the winter church: tall blind panels with half-round windows
                L = f.L
                lu = [lunette(L * (i + 0.5) / n, 358.6, min(0.8, L / n * 0.3), 11) for i in range(n)]
                f.wall(349.5, 360.2, BE, PLASTER, [(h, "buio") for h in lu] if n == 3 else [])
                for i in range(n):
                    c, w = L * (i + 0.5) / n, L / n * 0.72
                    pan = arch(c, 351.0, w, 9.0 if n == 3 else 8.4, 11).intersection(box(0, 351, L, 359.8))
                    f.relief(pan.difference(lu[i].buffer(0.05)) if n == 3 else rect(c, 351.0, w, 7.8), DEPTH, DEPTH + 0.015, BAND)
                dr = [(arch(L * 0.36, 345.9, 1.35, 2.6), "porta_legno"), (rect(L * 0.72, 347.0, 0.8, 1.0), "grata"), (rect(L * 0.12, 347.0, 0.7, 1.0), "grata")] if n == 3 else []
                f.wall(341, 349.5, GNEISS, RUBBLE, dr, tile=RUBBLE_TILE)
        with self.lato((-6240.0, 20318.4), (-6223.8, 20317.9)) as f:
            rows(f, (357.6, 354.4), (0.15, 0.4, 0.65, 0.88), 0.9, 1.4, (222, 218, 204), 342, 360.4)
        with self.lato((-6240.1, 20306.9), (-6239.9, 20318.4)) as f:
            rows(f, (357.6, 354.2, 350.6), (0.16, 0.4, 0.62, 0.86), 0.95, 1.4, (204, 196, 172), 336, 360.4)
        with self.lato((-6235.5, 20306.8), (-6240.1, 20306.9)) as f:
            rows(f, (357.4, 353.6), (0.5,), 0.95, 1.4, (204, 196, 172), 334, 360.4)
        with self.lato((-6235.4, 20297.3), (-6235.4, 20306.4)) as f:
            rows(f, (355.2, 351.6), (0.25, 0.7), 1.0, 1.6, (226, 220, 200), 330, 358.0)
            f.iron_balcony(f.x(0.25), 351.5, 2.2, 0.8)
        with self.lato((-6219.3, 20292.5), (-6235.4, 20297.3)) as f:
            rows(f, (355.2, 351.6), (0.12, 0.34, 0.6, 0.84), 1.0, 1.6, (226, 220, 200), 330, 358.0)
            f.iron_balcony(f.x(0.6), 351.5, 4.6, 0.8)
        with self.lato((-6213.3, 20288.3), (-6219.0, 20290.6)) as f:        # the low chapel by the steps
            f.wall(340, 359.4, GNEISS, RUBBLE, [(rect(f.L / 2, 356.4, 0.8, 1.0), "grata")], tile=RUBBLE_TILE)
        with self.lato((-6212.5, 20293.5), (-6213.3, 20288.3)) as f:
            f.wall(340, 359.4, (226, 220, 200), PLASTER, [(rect(f.L / 2, 357.2, 0.9, 1.2), "f_scura")])
        with self.lato((-6219.0, 20290.6), (-6219.0, 20293.4)) as f:
            f.wall(340, 359.4, GNEISS, RUBBLE, tile=RUBBLE_TILE)
        self.colomba()

    def colomba(self):
        """The white house at the church's flank, to the north."""
        with self.side((-7.0, 12.4), (1.6, 11.9)) as f:
            hs = [(rect(f.x(s), z, 0.75, 1.0), "f_scura") for s, z in ((0.12, 364.6), (0.55, 364.6), (0.2, 360.8))]
            f.wall(344, 366.3, WHITE, PLASTER, hs)


BUILDINGS = [Chiesa, Terrazza, Convento]


def textures():
    rng = np.random.default_rng(1480)
    return sk.shared(rng), atlas(rng, sk.cells)


def santuario_step(root, report=None):
    return bk.step("sasso_santuario", BUILDINGS, textures, root, report, origin_z=355.0, mats=sk.materials)


TUNNEL = [(-24.5, 6.5), (-13.0, 6.0), (-1.0, -12.0), (3.5, -19.0), (1.5, -24.5), (-6.0, -21.5), (-18.0, -6.0), (-25.0, 1.0)]


def cleared():
    """Where no plant of the level may stand (world polygons)."""
    P = [Chiesa.CUTS.buffer(0.8), Terrazza().outline().buffer(0.8), shapely.LineString([p for p, _ in WALK]).buffer(1.9)]
    return [Polygon(C.W(*np.array(g.exterior.coords).T, 0)[:, :2]) for q in P for g in getattr(q, "geoms", [q])] + [Convento.poly]
