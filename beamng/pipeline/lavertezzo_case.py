"""The houses of Lavertezzo round the Ponte dei Salti and the church (step "lavertezzo"): gneiss and lime plaster under
roofs of stone slabs. Outlines, ridges and eaves from swisstopo's survey, looks from free photos
(docs/lavertezzo_foto.md); where no photo shows a side it has the plain look of the houses beside it."""
import gottardo_kit as gk
import numpy as np
import shapely
from gottardo_kit import hue
from lavertezzo_kit import GNEISS, LASTRA, MURO, PIODE, PLASTER, ROOF, WOOD, Casa, heading, turned
from shapely.geometry import Polygon, box
from stazioni_kit import CUT, METAL, rect

WHITE, GREY, BEIGE, PINK, OCHRE = (232, 228, 218), (196, 192, 184), (206, 194, 174), (222, 200, 186), (214, 160, 96)
DARK, PALE = (132, 128, 120), (176, 170, 158)
BROWN, BLUE, GREEN = (104, 62, 42), (44, 104, 176), (60, 86, 64)
# windows and doors: cell, width, height, shutters
KIND = {"f": ("fin", 0.85, 1.2, True), "n": ("fin", 0.8, 1.05, False), "s": ("fin_s", 0.5, 0.6, False), "w": ("fin_b", 0.85, 1.25, True),
        "v": ("fin_b", 0.85, 1.15, False), "p": ("porta", 1.0, 2.1, False), "g": ("vetrata", 1.3, 2.2, False), "a": ("porta_l", 1.5, 2.2, False)}


class Casetta(Casa):
    """A house given by numbers. BLOCKS: [(centre in the frame, length, width, compass direction of the ridge, eaves, ridge, "gable" / "hip")];
    WIN: {(block, side): [(z of the sill, "kinds from left to right")]}, side: f / b the ends (towards the ridge's direction, the other
    way), r / l the long sides right and left of it."""
    BLOCKS, WIN, OLD = (), {}, ()
    MAT, COL, SHUT, SURROUND = PLASTER, WHITE, BROWN, None
    FEET = None                           # (height, colour): rubble up to there under a plaster wall
    OVER, FLUES, PLANTS = 0.55, (), ()

    def outline(self):
        rings = [turned(self.level(b[0]), *b[1:4]) for b in self.BLOCKS]
        return shapely.unary_union([Polygon(p).buffer(self.GROW) for p in (*rings, *self.OLD)])

    @staticmethod
    def level(c):
        return c[0] - 2846.0, c[1] + 29588.0

    def draw(self, m, d, A):
        self.sides, self.roofs = {}, []
        for i, (c, L, W, az, ze, zr, kind) in enumerate(self.BLOCKS):
            P = turned(self.level(c), L, W, az)
            h = heading(az)
            if kind == "flat":                                # a terrace of stone slabs
                self.terrace(m, d, A, i, P, h, ze)
                continue
            if kind == "gable":
                roof = gk.gable(P, h, ze, zr, over=self.OVER)
            else:
                roof = gk.eaves(P, ze, (zr - ze) / (W / 2), over=self.OVER)
            self.roofs.append(roof)
            z0 = self.foot(P)
            for s in gk.sides(P):
                name = self.named(i, s, h)
                self.wall(m, d, A, s, roof.under(s, z0), self.WIN.get((i, name), ()))
                if kind == "hip" or name in "rl":
                    self.rafters(s, ze - 0.17 - self.OVER * (zr - ze) / (W / 2), self.OVER - 0.08)
            self.slabs(m, d, roof)
        for x, y, z0, z1 in self.FLUES:
            self.flue(x, y, z0, z1)
        self.more(m, d, A)

    def named(self, i, s, h):
        right = np.array([h[1], -h[0]])
        name = max(("f", h), ("b", -h), ("r", right), ("l", -right), key=lambda x: x[1] @ s.n)[0]
        self.sides[i, name] = s
        return name

    def terrace(self, m, d, A, i, P, h, z):
        z0 = self.foot(P)
        for s in gk.sides(P):
            self.wall(m, d, A, s, box(0, z0, s.L, z), self.WIN.get((i, self.named(i, s, h)), ()))
        rim = [tuple(x) for x in np.array(Polygon(P).buffer(0.12, join_style="mitre").exterior.coords)[:-1]]
        m.prism(LASTRA, rim, z, z + 0.12, hue(LASTRA, (164, 160, 152)), 2.0, bottom=True)

    def slabs(self, m, d, roof):
        roof.build(m, PIODE, tuple(np.array(ROOF) * self.rng.uniform(0.9, 1.08)), th=0.17, trim=(108, 104, 98), soffit=(112, 88, 66), trim_mat=MURO)
        roof.ridges(d, LASTRA, (118, 114, 108), 0.09)

    def wall(self, m, d, A, s, shape, rows):
        ops, shut = [], []
        for z, kinds in rows:
            n = len(kinds)
            for j, k in enumerate(kinds):
                if k == ".":
                    continue
                cell, w, h, leaves = KIND[k]
                x = s.L * (j + 0.5) / n
                if k in "pga" and z == 0:                     # a door stands on the ground
                    z1 = self.low(s, 0.5, x) + 0.12
                else:
                    z1 = z
                g = rect(x, z1, w, h)
                if (z == 0 or self.low(s, 0.5, x) < z1 - 0.3) and shape.buffer(-0.12).contains(g):
                    ops.append((g, cell))
                    if leaves:
                        shut.append(g)
        zones = [(-9e3, self.FEET[0], self.FEET[1], MURO)] if self.FEET else ()
        fr = (self.SURROUND, 0.12, PLASTER) if self.SURROUND else None
        gk.wall(m, d, A, s, shape, ops, self.COL, self.MAT, reveal=0.24, inside=tuple(int(c * 0.95) for c in self.COL), zones=zones, frame=fr,
                sills=(150, 146, 138))
        if self.MAT == MURO:                                  # a lintel of one stone
            for g, _ in ops:
                x0, _, x1, z1 = g.bounds
                s.box(d, x0 - 0.16, x1 + 0.16, z1, z1 + 0.17, hue(LASTRA, (164, 160, 152)), 0.03, 0.0, LASTRA)
        for g in shut:
            self.shutters(s, g, self.SHUT, 0.12 if fr else 0.0)

    def flowers(self, s, x0, x1, z, out=0.24):
        for x in np.arange(x0 + 0.25, x1, 0.42):
            self.d.blob("mp_kit_leaf", self.d.F.W(*s.uv(x, out), z), (0.26, 0.26, 0.15), (190, 44, 50), self.rng, 5)

    def more(self, m, d, A):
        pass


def house(name, blocks, win, more=None, **kw):
    return type(name, (Casetta,), {"BLOCKS": blocks, "WIN": win, **({"more": more} if more else {}), **kw})


# ------------------------------------------------------------------ the row by the church
def _strada(self, m, d, A):
    """The tall narrow house at the bend: blue shutters, two small balconies to the south-east."""
    s = self.sides[0, "f"]
    for z in (539.0, 541.7):
        self.balcony(s, 1.3, s.L - 1.3, z, 0.95, (196, 196, 192), 0.95, slab=(176, 172, 164))


ALTA = house("CasaAlta", [((6.6, -23.6), 12.0, 6.0, 136, 544.7, 546.2, "hip")],
             {(0, "f"): [(536.3, "bb"), (539.1, "bg"), (541.8, "bg")], (0, "r"): [(537.9, "wvw"), (540.4, "www"), (542.8, "www")],
              (0, "l"): [(540.4, "w.w"), (542.8, "w.w")], (0, "b"): [(540.4, "ww"), (542.8, "ww")]},
             more=_strada, COL=(214, 214, 208), SHUT=BLUE, SURROUND=(236, 234, 228), FLUES=((5.4, -21.0, 545.2, 547.2),),
             OLD=([(-0.1, -20.3), (5.2, -17.5), (11.8, -24.1), (12.4, -25.8), (8.3, -29.2)],))
KIND["b"] = ("fin_b", 0.85, 1.25, True)


def _fienile(self, m, d, A):
    """The barn: a wooden gallery with the drying poles under the gable that looks to the stream."""
    s = self.sides[0, "f"]
    for z in (538.1, 541.0):
        s.box(d, 0.2, s.L - 0.2, z - 0.06, z + 0.06, WOOD, 0.12, 0.0, METAL)
    s = self.sides[0, "l"]
    self.balcony(s, 1.0, 6.0, 537.2, 1.1, WOOD, 0.95, posts=539.9)


FIENILE = house("Fienile", [((14.2, -23.2), 10.0, 6.8, 161, 540.3, 543.2, "gable")],
                {(0, "f"): [(534.3, "n.p"), (536.4, "n.n"), (538.6, "nn"), (541.2, "s")], (0, "l"): [(535.4, "s.s"), (537.9, "nn")], (0, "r"): [(537.6, "s.s")]},
                more=_fienile, MAT=MURO, COL=DARK,
                OLD=([(17.0, -17.3), (10.2, -19.4), (13.5, -29.1), (20.3, -26.9)],))


def _bassa(self, m, d, A):
    """The Casa della Lana, a parody of the wool shop's board."""
    s = self.sides[0, "r"]
    self.balcony(s, 9.5, 15.5, 538.6, 1.2, WOOD, 0.95, posts=540.5, flowers=True)
    s = self.sides[0, "b"]
    s.fill(d, A, "ins_lana", box(s.L - 1.0, 536.9, s.L - 0.5, 539.5), 0.03, CUT)


BASSA = house("CasaBassa", [((12.6, -12.2), 19.0, 5.8, 73, 540.8, 543.0, "gable")],
              {(0, "r"): [(537.0, "n.p.n"), (539.0, "n.n.n.n")], (0, "l"): [(539.2, "n..n..n")], (0, "b"): [(537.6, "..n."), (0, "p..")], (0, "f"): [(538.8, "n")]},
              more=_bassa, MAT=MURO, COL=GNEISS, FLUES=((16.0, -10.6, 542.0, 544.0),),
              OLD=([(8.4, -9.4), (7.0, -12.0), (3.2, -13.5), (4.0, -17.7), (22.6, -12.0), (21.4, -6.2)],))
BEIGE_ = house("CasaBeige", [((15.9, 0.6), 13.4, 6.4, 168, 549.0, 551.6, "hip")],
               {(0, "f"): [(541.4, "vv"), (543.6, "ff"), (546.4, "ff")], (0, "r"): [(543.6, "f.f"), (546.4, "fff")], (0, "l"): [(543.6, "f.f.f"), (546.4, "f.f.f")]},
               COL=BEIGE, FEET=(541.0, GNEISS), FLUES=((14.6, 3.6, 550.0, 552.9), (17.6, 1.6, 549.8, 552.7)),
               OLD=([(11.0, 5.8), (17.1, 7.5), (19.9, -6.0), (13.6, -7.4)],))
DIETRO = house("CasaDietro", [((12.6, 15.5), 16.2, 6.2, 165, 548.0, 551.0, "gable"), ((19.2, 10.9), 6.0, 5.4, 165, 547.0, 549.2, "gable")],
               {(0, "r"): [(544.6, "p.n.n"), (546.4, "n.f.f.n")], (0, "l"): [(545.6, "f.f")], (0, "b"): [(547.0, "s.s")], (1, "l"): [(544.4, "f.f")], (1, "f"): [(544.6, "f")]},
               MAT=MURO, COL=PALE, OLD=([(7.7, 22.0), (11.9, 6.1), (22.6, 8.7), (20.0, 15.2), (16.6, 14.1), (13.3, 23.9)],), FLUES=((13.6, 14.0, 550.0, 552.4),))


def _affresco(self, m, d, A):
    s = self.sides[1, "f"]
    s.fill(d, A, "madonna", box(0.6, 539.7, 1.9, 541.7), 0.03, CUT)
    s.box(d, 0.5, 2.0, 541.7, 541.82, hue(LASTRA, (150, 146, 138)), 0.2, 0.0, LASTRA)
    s = self.sides[0, "r"]
    self.balcony(s, 0.6, s.L - 0.4, 541.2, 1.1, WOOD, 0.95, posts=544.0, flowers=True)


GRIGIA = house("CasaGrigia", [((24.4, 1.8), 9.0, 5.0, 80, 544.3, 545.9, "gable"), ((31.0, 0.8), 9.0, 5.4, 170, 544.1, 546.2, "gable")],
               {(0, "r"): [(539.0, "p.n"), (541.4, "f.g.f")], (0, "l"): [(542.6, "f.f")], (1, "f"): [(538.0, ".p"), (540.2, ".v"), (542.4, "v.v")],
                (1, "r"): [(540.4, "n"), (542.6, "f.f")], (1, "l"): [(540.4, "n.n"), (542.6, "f.f")]},
               more=_affresco, COL=GREY, FEET=(539.4, GNEISS), FLUES=((27.0, 2.6, 545.4, 547.2),),
               OLD=([(17.9, 3.9), (19.5, -4.6), (28.6, -4.5), (34.5, -1.8), (33.3, 3.2), (32.4, 6.5)],))
SASSI = house("CasaSassi", [((28.0, -14.1), 8.2, 6.0, 158, 539.4, 541.4, "gable")],
              {(0, "f"): [(535.6, "np"), (538.6, "n")], (0, "r"): [(537.0, "s.n")], (0, "l"): [(537.0, "n.s")], (0, "b"): [(537.4, "p")]},
              MAT=MURO, COL=DARK, OLD=([(26.6, -19.2), (23.5, -11.4), (29.3, -9.0), (32.5, -16.8)], [(33.9, -11.0), (29.3, -12.5), (28.1, -8.6), (32.7, -7.2)]))


def _loggia(self, m, d, A):
    """The gallery round the south end, the flag, the geraniums."""
    s = self.sides[0, "f"]
    self.balcony(s, -0.1, s.L + 0.1, 539.6, 1.05, WOOD, 0.95, posts=541.3, flowers=True)
    s.fill(d, A, "bandiera_ch", box(0.7, 540.6, 1.5, 541.4), 1.07, CUT)


LOGGIA = house("CasaLoggia", [((38.2, -1.1), 10.6, 6.0, 161, 541.4, 544.0, "hip")],
               {(0, "f"): [(537.3, "v"), (539.7, ".g.")], (0, "r"): [(537.6, "v.v"), (539.8, "f.f")], (0, "l"): [(539.8, "f.f")]},
               more=_loggia, COL=WHITE, FLUES=((38.6, 1.6, 542.8, 544.9),), OLD=([(33.3, 3.2), (36.6, -8.1), (43.0, -5.9), (39.3, 5.1)],))


def _portico(self, m, d, A):
    s = self.sides[0, "f"]
    self.balcony(s, 0.0, s.L, 538.4, 1.5, (74, 54, 42), 0.95, posts=540.4)
    for x in (0.1, s.L / 2, s.L - 0.1):
        s.box(m, x - 0.09, x + 0.09, 534.5, 538.4, (74, 54, 42), 1.45, 1.27, METAL)


PORTICO = house("CasaPortico", [((45.7, -0.8), 6.6, 5.4, 158, 539.5, 542.0, "gable")],
                {(0, "f"): [(536.0, "n.p"), (538.5, ".g."), (540.4, "s")], (0, "r"): [(537.2, "ff")], (0, "l"): [(537.2, "f")]},
                more=_portico, COL=WHITE, FEET=(536.9, GNEISS), OLD=([(42.2, 0.7), (44.3, -5.3), (49.3, -2.1), (47.1, 3.5)],))
LEGNAIA = house("Legnaia", [((42.2, 5.1), 5.6, 3.0, 58, 540.4, 541.6, "gable")], {(0, "r"): [(0, "a")]}, MAT=MURO, COL=GNEISS, OVER=0.35,
                OLD=([(39.3, 5.1), (43.6, 7.9), (45.4, 5.2), (40.4, 2.1)],))


def _balconata(self, m, d, A):
    s = self.sides[0, "f"]
    self.balcony(s, 0.0, s.L, 546.2, 1.1, WOOD, 0.95, flowers=True)


BALCONATA = house("CasaBalconata", [((35.4, 12.7), 8.6, 6.8, 154, 548.5, 551.4, "hip")],
                  {(0, "f"): [(543.7, "ff"), (546.4, "fgf")], (0, "r"): [(546.4, "f.f")], (0, "l"): [(546.4, "f.f")]},
                  more=_balconata, COL=WHITE, FEET=(543.0, GNEISS), FLUES=((34.6, 14.8, 549.8, 552.4),), OLD=([(30.1, 15.3), (34.2, 7.0), (40.7, 10.2), (36.7, 18.5)],))


# ------------------------------------------------------------------ the restaurant over the road, its neighbours
def _posta(self, m, d, A):
    s = self.sides[0, "l"]                                    # to the road and the church
    s.fill(d, A, "ins_posta", box(s.L / 2 - 2.6, 540.05, s.L / 2 + 2.6, 540.65), 0.03, CUT)
    a = self.sides[1, "l"]
    for i, x in enumerate(np.arange(0.0, a.L - 0.02, 0.5)):   # the red awning of the terrace
        c = (196, 40, 40)
        w = min(0.5, a.L - x)
        z0, z1 = 539.9, 539.2
        P = [a.P(x, z0, -4.0), a.P(x + w, z0, -4.0), a.P(x + w, z1, 0.3), a.P(x, z1, 0.3)]
        m.face("mp_kit_tenda", *P, (0, 0, 1), tuple(int(v * (1.0 if i % 2 else 0.93)) for v in c))
    a.box(d, 0.0, a.L, 538.95, 539.2, (180, 34, 36), 0.31, 0.29, METAL)
    for x in (0.1, a.L / 2, a.L - 0.1):
        a.box(m, x - 0.04, x + 0.04, 536.0, 539.2, (214, 214, 210), 0.2, 0.12, METAL)


POSTA = house("RistorantePosta", [((-24.5, -8.6), 12.6, 10.3, 147, 543.3, 546.7, "hip"), ((-17.4, -16.5), 7.4, 4.0, 62, 537.1, 537.1, "flat"),
                                 ((-27.7, -16.0), 7.6, 6.6, 147, 540.4, 540.4, "flat")],
              {(0, "l"): [(0, "g.p.g"), (540.9, "wwwww")], (0, "f"): [(537.8, "w..w"), (540.9, "wwww")], (0, "b"): [(537.8, "ww"), (540.9, "www")],
               (0, "r"): [(533.6, "v.v.v"), (537.8, "wwwww"), (541.1, "wwwww")], (2, "f"): [(534.4, "v.v"), (537.7, "w.w")],
               (2, "r"): [(531.6, "v.v"), (534.4, "v.v"), (537.7, "ww")]},
              more=_posta, COL=(228, 216, 200), SURROUND=(238, 234, 226), SHUT=(118, 72, 50), FLUES=((-26.0, -5.0, 545.0, 547.4), (-22.6, -11.4, 544.9, 547.3)),
              OLD=([(-32.5, -6.2), (-25.4, -17.0), (-16.5, -11.2), (-23.5, -0.2)], [(-21.9, -16.4), (-14.8, -12.7), (-12.8, -16.6), (-19.8, -20.3)]))
VICINA = house("CasaVicina", [((-34.2, -0.5), 7.6, 5.7, 66, 542.4, 544.5, "gable")],
               {(0, "f"): [(0, "a"), (540.0, "ff")], (0, "r"): [(537.6, "vv"), (540.0, "ff")], (0, "l"): [(537.6, "ff"), (540.0, "ff")], (0, "b"): [(537.4, "ff"), (540.0, "ff")]},
               COL=(224, 220, 210), OLD=([(-31.8, 3.9), (-29.3, -1.7), (-36.6, -5.0), (-39.2, 0.6)],))
RUSTICO = house("RusticoFiume", [((-18.5, -42.5), 8.8, 5.6, 174, 534.0, 536.0, "gable")], {(0, "l"): [(531.6, "f.f")], (0, "f"): [(531.4, "ff")], (0, "b"): [(531.6, "f")]},
                COL=PINK)


# ------------------------------------------------------------------ along the road towards the bridge
def _lunga(self, m, d, A):
    s = self.sides[0, "r"]
    self.balcony(s, 1.0, s.L - 1.0, 541.7, 1.1, WOOD, 0.95)


LUNGA = house("CasaLunga", [((-29.5, 48.9), 25.6, 6.8, 63, 545.2, 547.9, "gable")],
              {(0, "r"): [(0, "p.f.p.f"), (542.2, "f.g.f.f.g.f")], (0, "l"): [(542.6, "f.f.f.f")], (0, "b"): [(539.6, "ff"), (542.4, "ff")], (0, "f"): [(542.4, "f.f")]},
              more=_lunga, COL=OCHRE, FEET=(539.0, GNEISS), SURROUND=(230, 222, 206), FLUES=((-34.0, 47.6, 546.9, 549.0), (-24.0, 52.6, 546.9, 549.0)))
NEGOZIO = house("CasaNegozio", [((-39.6, 69.6), 8.2, 6.4, 124, 543.7, 545.7, "gable"), ((-33.3, 66.0), 13.4, 5.4, 34, 543.9, 545.7, "gable")],
                {(0, "b"): [(0, "g.p"), (541.6, "ff")], (0, "l"): [(541.0, "f.f")], (0, "r"): [(541.0, "f")], (1, "r"): [(541.8, "f.f.f")], (1, "b"): [(0, "g"), (541.6, "ff")]},
                COL=(226, 212, 186), FEET=(538.9, GNEISS),
                OLD=([(-32.1, 73.1), (-34.7, 69.2), (-39.5, 72.5), (-43.1, 67.2), (-38.2, 63.9), (-40.0, 61.3), (-35.5, 58.3), (-27.6, 70.1)],))
FERMATA = house("Fermata", [((-47.6, 67.2), 5.4, 4.0, 57, 542.4, 544.1, "gable")], {(0, "r"): [(0, "aa")], (0, "f"): [(539.6, "s")]}, MAT=MURO, COL=GNEISS,
                OLD=([(-51.6, 67.8), (-46.0, 71.1), (-43.5, 66.8), (-49.0, 63.5)],))
POSTEGGIO = house("CasaPosteggio", [((-46.6, 83.0), 8.8, 11.6, 44, 544.3, 548.0, "gable")],
                  {(0, "b"): [(0, "a.p.a"), (541.7, "f.g.f"), (545.0, "f")], (0, "l"): [(541.7, "ff")], (0, "r"): [(541.7, "ff")], (0, "f"): [(544.8, "f")]},
                  COL=WHITE, FEET=(541.0, GNEISS))


def _ponte(self, m, d, A):
    """The stone house over the bridge: a board about the river swell that comes with no warning."""
    s = self.sides[0, "b"]
    s.fill(d, A, "cartello", box(0.35, 544.9, 1.75, 546.3), 0.04, CUT)


PONTE = house("CasaPonte", [((-216.2, 190.1), 6.4, 6.0, 31, 547.2, 548.9, "gable")],
              {(0, "b"): [(0, ".p")], (0, "l"): [(545.2, "n.n")], (0, "r"): [(545.2, "n.n")], (0, "f"): [(545.8, "n")]}, more=_ponte, MAT=MURO, COL=GNEISS)


# ------------------------------------------------------------------ over the road bridge: the osteria
def _osteria(self, m, d, A):
    s = self.sides[0, "r"]
    self.balcony(s, 0.0, s.L, 543.2, 1.2, (96, 66, 46), 0.95, flowers=True)
    s.fill(d, A, "ins_osteria", box(s.L / 2 - 2.8, 542.1, s.L / 2 + 2.8, 542.75), 0.03, CUT)


OSTERIA = house("OsteriaSconfitta", [((86.1, -67.1), 14.4, 7.8, 164, 549.4, 551.3, "hip"), ((91.8, -63.2), 11.0, 4.6, 164, 546.6, 548.2, "gable")],
                {(0, "r"): [(0, "g.p.g"), (540.4, "fffff"), (543.4, "fgfgf"), (546.6, "fffff")], (0, "f"): [(540.4, "f.f"), (543.4, "f.f"), (546.6, "f.f")],
                 (0, "b"): [(543.4, "f.f"), (546.6, "f.f")], (1, "l"): [(544.6, "f.f.f")]},
                more=_osteria, COL=(230, 220, 200), FEET=(538.0, GNEISS), FLUES=((85.0, -63.0, 550.4, 552.6),),
                OLD=([(91.1, -57.5), (93.4, -65.6), (95.9, -64.8), (98.1, -72.2), (92.7, -73.8), (92.4, -72.7), (84.7, -74.9), (80.6, -60.4)],))


# ------------------------------------------------------------------ Oviga, over the south end of the bridge
def _grotto(self, m, d, A):
    s = self.sides[0, "r"]
    s.fill(d, A, "ins_grotto", box(s.L / 2 - 1.7, 550.3, s.L / 2 + 1.7, 550.95), 0.03, CUT)
    for i in range(3):                                        # tables of stone under the pergola
        q = s.uv(2.2 + i * 3.4, 3.2)
        z = self.g(*q)
        for a, b, h, w in ((-0.9, 0.9, 0.76, 0.42), (-0.9, 0.9, 0.44, 0.16)):
            for off in ((0.0,) if w > 0.3 else (-0.75, 0.75)):
                p0, p1 = q + s.d * a, q + s.d * b
                P = [p0 + s.n * (off - w), p1 + s.n * (off - w), p1 + s.n * (off + w), p0 + s.n * (off + w)]
                m.prism(LASTRA, [tuple(x) for x in P], z + h - 0.09, z + h, hue(LASTRA, (160, 156, 148)), 2.0, bottom=True)
        m.box(MURO, q[0] - 0.22, q[0] + 0.22, q[1] - 0.22, q[1] + 0.22, z - 0.3, z + 0.68, hue(MURO, GNEISS), 2.6)


GROTTO = house("GrottoPonte", [((-287.4, 161.6), 14.0, 8.0, 122, 553.9, 555.9, "gable")],
               {(0, "r"): [(0, "g.p.g"), (551.8, "f.f.f.f")], (0, "l"): [(552.0, "f.f.f")], (0, "f"): [(551.6, "ff")], (0, "b"): [(551.6, "ff")]},
               more=_grotto, MAT=MURO, COL=PALE, FLUES=((-290.0, 163.6, 555.0, 557.2),),
               OLD=([(-277.8, 164.8), (-284.6, 154.0), (-290.9, 157.9), (-296.2, 163.1), (-292.8, 168.5), (-286.9, 164.9), (-284.4, 168.9)],
                    [(-298.4, 162.6), (-294.4, 170.0), (-291.0, 168.4), (-295.4, 161.0)], [(-284.8, 151.0), (-297.4, 158.8), (-295.0, 162.0), (-283.0, 154.6)]))
OVIGA = [
    house("Oviga1", [((-334.3, 166.7), 11.6, 7.2, 111, 560.8, 562.4, "gable")], {(0, "r"): [(558.6, "f.f.f")], (0, "f"): [(558.6, "ff")], (0, "b"): [(558.6, "f")]}, MAT=MURO, COL=PALE),
    house("Oviga2", [((-316.3, 151.2), 11.0, 7.4, 132, 565.4, 567.5, "gable")],
          {(0, "r"): [(560.6, "f.p.f"), (563.2, "f.f.f")], (0, "f"): [(560.8, "ff"), (563.2, "ff")], (0, "b"): [(563.2, "f")]}, COL=WHITE, FEET=(560.4, GNEISS),
          OLD=([(-318.7, 158.1), (-309.8, 150.3), (-316.0, 143.3), (-319.6, 146.4), (-317.7, 148.6), (-323.0, 153.2)], [(-322.2, 148.8), (-317.6, 144.6), (-316.8, 145.6), (-321.4, 149.6)])),
    house("Oviga3", [((-331.0, 144.9), 15.4, 7.8, 30, 566.7, 569.8, "gable")],
          {(0, "r"): [(562.0, "f.f.f"), (564.6, "f.f.f.f")], (0, "f"): [(564.6, "ff"), (567.2, "n")], (0, "b"): [(564.6, "ff")]}, MAT=MURO, COL=GNEISS,
          OLD=([(-331.0, 155.6), (-322.8, 150.8), (-323.4, 149.6), (-331.6, 154.4)],)),
    house("Oviga4", [((-302.7, 152.3), 6.2, 5.2, 139, 562.4, 564.6, "gable")], {(0, "r"): [(557.8, "p"), (560.4, "f.f")], (0, "f"): [(557.6, "n"), (560.4, "n")]}, MAT=MURO, COL=DARK),
    house("Oviga5", [((-320.2, 165.0), 8.2, 5.8, 27, 560.7, 562.1, "gable")], {(0, "r"): [(558.4, "f.f")], (0, "f"): [(558.6, "n")]}, MAT=MURO, COL=GNEISS),
    house("Oviga6", [((-325.3, 156.8), 5.8, 5.6, 28, 565.8, 568.5, "gable")], {(0, "r"): [(560.8, "p"), (563.4, "ff")], (0, "f"): [(563.4, "f")], (0, "b"): [(563.4, "f")]}, COL=(224, 214, 196)),
    house("Oviga7", [((-333.9, 176.8), 10.6, 8.2, 111, 560.6, 563.9, "gable")], {(0, "r"): [(556.8, "f.p.f"), (559.0, "f.f")], (0, "f"): [(557.0, "ff"), (559.6, "ff")], (0, "b"): [(559.6, "ff")]},
          MAT=MURO, COL=PALE, OLD=([(-328.5, 178.6), (-331.3, 171.3), (-341.6, 175.3), (-338.3, 183.2)],)),
    house("Oviga8", [((-326.1, 178.6), 8.2, 5.0, 20, 558.3, 560.3, "gable")], {(0, "r"): [(556.0, "f.p")], (0, "f"): [(556.4, "n")]}, MAT=MURO, COL=GNEISS)]

OSTERIA.prop_outline = lambda self: self.outline().buffer(7.0)
PIECES = (ALTA, FIENILE, BASSA, BEIGE_, DIETRO, GRIGIA, SASSI, LOGGIA, PORTICO, LEGNAIA, BALCONATA, POSTA, VICINA, RUSTICO, LUNGA, NEGOZIO, FERMATA, POSTEGGIO, PONTE,
          OSTERIA, GROTTO, *OVIGA)
