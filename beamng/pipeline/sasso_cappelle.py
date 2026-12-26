"""Round the sanctuary of the Madonna del Sasso, by hand from free photos (2026-12-26): the yellow wayside chapels of the Via Crucis (places from
OpenStreetMap, each looks at its path) and the red Cappella della Resurrezione on the slope to the west with its porch and stone roof.
Photos: docs/madonna_sasso_foto.md.
"""
import math
import numpy as np
from shapely.geometry import Polygon, box
import bellinzona_kit as bk
import sasso_kit as sk
from PIL import Image, ImageDraw
from case_kit import Frame, PLASTER, PLASTER_MEAN, tint
from facciate import DEPTH, STONE, arch
from locarno_castello import RUBBLE, RUBBLE_TILE
from lugano_riva import atlas
from sasso_funicolare import Free
from sasso_kit import ATLAS, CREAM, GNEISS, GRANITE, OCHRE, TILE_RED

# (chapel, the point of the path it looks at), level metres
STATIONS = [((-6096.8, 20198.9), (-6094.8, 20200.9)), ((-6115.1, 20202.0), (-6118.0, 20202.1)), ((-6128.7, 20215.3), (-6126.0, 20215.1)), ((-6145.0, 20238.7), (-6143.7, 20237.5)),
            ((-6144.7, 20247.4), (-6145.0, 20244.2)), ((-6163.9, 20255.1), (-6161.7, 20253.9)), ((-6161.6, 20259.8), (-6159.3, 20258.6)), ((-6157.4, 20267.1), (-6155.5, 20266.0)),
            ((-6153.6, 20273.8), (-6152.0, 20272.8)), ((-6148.9, 20281.2), (-6147.5, 20280.3)), ((-6147.0, 20286.2), (-6146.2, 20283.7)), ((-6155.1, 20281.2), (-6153.5, 20279.6)),
            ((-6158.6, 20277.8), (-6157.0, 20276.1)), ((-6164.3, 20272.3), (-6162.5, 20270.4)), ((-6230.8, 20352.1), (-6228.9, 20350.6)), ((-6239.4, 20333.0), (-6238.6, 20337.3))]
RED = (186, 66, 44)


def cappella(i, at, to):
    at, to = np.array(at), np.array(to)
    n = (to - at) / np.hypot(*(to - at))
    c = to - n * max(float(np.hypot(*(to - at))), 2.35)      # its front stays 1.6 m off the middle of the path

    class Cappella(Free):
        AT = (float(c[0]), float(c[1]))

        def build(self, A, g):
            w, dp, hz = 1.0, 0.75, 2.75
            t = np.array([n[1], -n[0]])
            f0 = c + n * dp                                  # the front, the outside (the path) on the left of p -> q
            z = float(g(*(c + n * (dp + 0.3)))) + 0.12
            z = max(z, float(g(*(c + n * (dp - 0.2)))) - 0.65)       # the slope behind stays under the niche
            low = min(float(g(*(c + a * t * w + b * n * dp))) for a in (-1, 1) for b in (-1, 1)) - 0.8
            gab = lambda L: Polygon([(0, low), (L, low), (L, z + hz), (L / 2, z + hz + 0.62), (0, z + hz)])
            with sk.Side(self, A, f0 + t * w * -1, f0 + t * w, 400) as f:
                if f.m.F.N @ n < 0:
                    raise ValueError("the chapel looks away from its path")
                L = f.L
                h = arch(L / 2, z + 0.75, 1.1, 1.85, 11)
                bk.outline_wall(f, gab(L), [(h, None)], tint(OCHRE, PLASTER_MEAN), PLASTER)
                f.m.face(PLASTER, (0.2, 0.02, z), (L - 0.2, 0.02, z), (L - 0.2, 0.02, z + hz), (0.2, 0.02, z + hz), (0, 1, 0), tint((170, 90, 66), PLASTER_MEAN))
                f.rim(f.m, PLASTER, h.exterior.coords, 0.02, 0.08, tint((206, 160, 96), PLASTER_MEAN), inward=True)
                f.d.picture(ATLAS, L / 2, 0.02, z + 0.75, 1.1, 1.85, "+v", A, f"stazione{i % 3}", off=0.02)
                sk.trim(f, h, 0.12, (196, 92, 60), 0.04, True)
                sk.trim(f, h, 0.05, CREAM, 0.06, True)
                f.d.box(STONE, L / 2 - 0.72, L / 2 + 0.72, DEPTH, DEPTH + 0.16, z + 0.62, z + 0.75, GRANITE, 2.0, skip=("-v",))
                f.relief(box(0, z - 0.3, L, z + 0.35), DEPTH, DEPTH + 0.05, (196, 190, 178))
            B = c - n * dp
            for p, q in ((B + t * w, B - t * w), (f0 + t * w, B + t * w), (B - t * w, f0 - t * w)):
                with sk.Side(self, A, p, q, 400) as f:
                    if abs(f.L - 2 * w) < 0.01:
                        bk.outline_wall(f, gab(f.L), [], tint((206, 168, 100), PLASTER_MEAN), PLASTER)
                    else:
                        f.wall(low, z + hz, (206, 168, 100))
            u = lambda p, z_: (*self.uv(p), z_)
            e, o = w + 0.2, dp + 0.22
            for k in (-1, 1):
                R = [u(c + t * k * e + n * o, z + hz - 0.07), u(c + t * k * e - n * o, z + hz - 0.07), u(c - n * o, z + hz + 0.72), u(c + n * o, z + hz + 0.72)]
                self.roof(R, col=TILE_RED)
            r = self.uv(c + n * (o - 0.1))
            self.d.tube("mp_kit_metal", [self.F.W(*r, z + hz + 0.65), self.F.W(*r, z + hz + 1.15)], 0.02, (60, 60, 60), k=4)
            a, b = np.array(r) - 0.16 * t, np.array(r) + 0.16 * t
            self.d.tube("mp_kit_metal", [self.F.W(*a, z + hz + 0.97), self.F.W(*b, z + hz + 0.97)], 0.02, (60, 60, 60), k=4)
    Cappella.__name__ = f"Cappella{i}"
    return Cappella


class Resurrezione(sk.Pianta, bk.Reskin):
    """Six-sided, red fields between yellow corner strips on a pale foot; the survey keeps the roofs of stone slabs."""
    F = Frame((-6352.4, 20317.9), (-6351.4, 20317.9))
    WHERE = "Orselina, Cappella della Resurrezione"
    HEX = [(-6356.4, 20319.0), (-6352.2, 20322.5), (-6348.85, 20320.35), (-6348.2, 20316.65), (-6352.55, 20313.45), (-6355.95, 20315.4)]       # clockwise: the outside on the left
    PORCH = [(-6348.6, 20316.2), (-6347.3, 20314.35), (-6350.75, 20311.95), (-6352.0, 20313.75)]
    poly = Polygon(HEX).buffer(1.2, join_style="mitre").union(Polygon(PORCH).buffer(0.6))
    MAT, COL, TILE = PLASTER, tint((214, 200, 176), PLASTER_MEAN), 2.0
    DROP = (*bk.Reskin.DROP, "bld_landmark", "bld_landmark_lit", "bld_ashlar")
    ZLO, ZHI = 368.0, 382.0
    EAVE, FL = 382.35, 373.55

    def build(self, A, g):
        self.dress(A)                                        # the six walls are all new: the old ones do not come back

    def dress(self, A):
        self.A = A
        z0 = self.FL
        for i in range(6):
            p, q = np.array(self.HEX[i]), np.array(self.HEX[(i + 1) % 6])
            with sk.Side(self, A, p, q, 400) as f:
                L, c = f.L, f.L / 2
                door = i == 3
                hs = [(arch(c, z0 + 0.05, 1.25, 2.5), "porta_legno")] if door else [(arch(c, 379.3, 0.75, 1.5), "f_piombo")]
                if door:
                    hs.append((arch(c, 379.6, 0.75, 1.3), "f_piombo"))
                f.wall(368.2, self.EAVE, RED, PLASTER, hs)
                f.relief(box(0, 368.2, L, z0 + 1.25).difference(hs[0][0].buffer(0.05)), DEPTH, DEPTH + 0.04, (226, 206, 178))
                f.relief(box(0, z0 + 1.25, L, z0 + 1.4).difference(hs[0][0].buffer(0.05)), DEPTH, DEPTH + 0.1, (236, 220, 190))
                for u in (0.36, L - 0.36):
                    f.d.box(STONE, u - 0.36, u + 0.36, DEPTH, DEPTH + 0.08, z0 + 1.4, self.EAVE - 0.4, (246, 206, 116), 2.0, skip=("-v",))
                    f.d.box(STONE, u - 0.42, u + 0.42, DEPTH, DEPTH + 0.13, z0 + 1.4, z0 + 1.75, (240, 216, 166), 2.0, skip=("-v",))
                f.d.box(STONE, 0, L, DEPTH, DEPTH + 0.2, self.EAVE - 0.4, self.EAVE - 0.05, (246, 214, 140), 2.0, skip=("-v",))
                for h, _ in hs:
                    sk.trim(f, h, 0.13, (246, 214, 140), 0.05, True)
                if not door:
                    a = np.linspace(0, 2 * math.pi, 15)[:-1]
                    f.relief(Polygon([(c + 0.42 * math.cos(t), 377.6 + 0.55 * math.sin(t)) for t in a]), DEPTH, DEPTH + 0.06, (246, 214, 140))
                    f.relief(Polygon([(c + 0.3 * math.cos(t), 377.6 + 0.42 * math.sin(t)) for t in a]), DEPTH, DEPTH + 0.09, (252, 228, 170))
        # the porch: three round arches on two granite columns
        P = self.PORCH
        for i in range(3):
            p, q = np.array(P[i]), np.array(P[i + 1])
            with sk.Side(self, A, p, q, 400) as f:
                L = f.L
                e0, e1 = (0.0 if i == 0 else 0.32), (0.0 if i == 2 else 0.32)
                w = L - e0 - e1 - 0.1
                spring = 375.95
                h = arch((e0 + L - e1) / 2, z0 - 1, w, spring - z0 + 1 + min(w / 2, 1.15), 15) if w < 2.4 else \
                    Polygon([(e0, z0 - 1), (L - e1, z0 - 1), *[(L / 2 + (L - e0 - e1) / 2 * math.cos(t), spring + 1.1 * math.sin(t)) for t in np.linspace(0, math.pi, 15)]])
                body = box(0, spring, L, 377.45).difference(h)
                f.plate(f.m, PLASTER, body, DEPTH, tint(RED, PLASTER_MEAN))
                sk.back_face(f, body, 0.02, tint((226, 196, 150), PLASTER_MEAN))
                f.rim(f.m, PLASTER, h.intersection(box(-1, spring, L + 1, 380)).exterior.coords, 0.02, DEPTH, tint((246, 214, 140), PLASTER_MEAN), inward=True, skip_z=spring + 0.02)
                f.relief(h.buffer(0.12, quad_segs=4).difference(h).intersection(body), DEPTH, DEPTH + 0.04, (246, 214, 140))
                if i == 1:
                    for u in (0.18, L - 0.18):
                        sk.column(f, u, 0.16, z0 - 0.3, spring, 0.15, GRANITE, 12)
        fl = Polygon(P + [tuple(self.HEX[3])]).convex_hull.buffer(1.4, join_style="mitre")
        R = [self.F.uv(np.array([*p, 0.0])) for p in np.array(fl.exterior.coords)[:-1]]
        self.m.prism(RUBBLE, R, 368.5, z0, GNEISS, RUBBLE_TILE, top_mat="mp_kit_ciottoli", top_col=(212, 206, 194))


CAPPELLE = [cappella(i, a, b) for i, (a, b) in enumerate(STATIONS)]


def scene(w, h, rng, k):
    """The painted group in a chapel: blue-grey sky, a cross, figures in long robes."""
    im = Image.new("RGBA", (w, h), (112, 128, 146, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, int(h * 0.62), w, h], fill=(142, 112, 84, 255))
    d.line([(w * 0.5, h * 0.12), (w * (0.5 + 0.12 * (k - 1)), h * 0.86)], fill=(84, 58, 42, 255), width=9)
    d.line([(w * 0.26, h * 0.3), (w * 0.76, h * (0.3 + 0.05 * (k - 1)))], fill=(84, 58, 42, 255), width=8)
    for i in range(4):
        x, s = w * (0.16 + 0.22 * i), rng.uniform(0.32, 0.44)
        c = [(150, 60, 52), (70, 88, 130), (196, 172, 122), (96, 110, 84)][(i + k) % 4]
        d.polygon([(x - 13, h * 0.95), (x - 7, h * (0.95 - s)), (x + 7, h * (0.95 - s)), (x + 14, h * 0.95)], fill=(*c, 255))
        d.ellipse([x - 7, h * (0.95 - s) - 14, x + 7, h * (0.95 - s) + 1], fill=(214, 176, 146, 255))
    return im


def cells(A, rng):
    sk.cells(A, rng)
    for k in range(3):
        A.put(f"stazione{k}", scene(130, 220, rng, k))


BUILDINGS = [*CAPPELLE, Resurrezione]


def textures():
    rng = np.random.default_rng(1621)
    return sk.shared(rng), atlas(rng, cells)


def cappelle_step(root, report=None):
    bk.step("sasso_cappelle", CAPPELLE, textures, root, report, origin_z=330.0, mats=sk.materials)
    return bk.step("sasso_resurrezione", [Resurrezione], textures, root, report and str(report).replace(".json", "_r.json"), origin_z=375.0, mats=sk.materials)


def cleared():
    """No plant in the chapels (world polygons)."""
    return [box(c.AT[0] - 1.7, c.AT[1] - 1.7, c.AT[0] + 1.7, c.AT[1] + 1.7) for c in CAPPELLE] + [Resurrezione.poly.buffer(1.5)]
