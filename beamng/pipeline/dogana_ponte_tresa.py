"""The Swiss customs post of Ponte Tresa at the end of the border bridge over the Tresa, modelled by hand (v3.4,
2026-12-20, michi: "anche la dogana di ponte tresa falla").

The level had it as the swissBUILDINGS3D record of the survey: one flat-roofed block over the road (a canopy whose
"walls" were cut open by buildings_mesh's passage under it) joined to the office, grey plaster down into the lake.
The photos (61 Mapillary images 2016-2017 of the bridge, under and round the canopy, and Commons "Valico Ponte
Tresa", "Ponte Tresa Ponte" and the 2020s aerial "Brucke mit Zollstation", draft release foto-dogana; SWISSIMAGE 2024
for the roofs) show:

- the canopy over both carriageways at the Swiss end of the bridge: a flat slab with a deep white metal fascia, a
  soffit of white metal slats running along the road with lights between them, a service railing on top at both
  ends, a few round grey steel columns at the kerbs, the slab covered with solar panels today;
- the customs office on the lake side (on the right of the cars coming from Italy), partly on piles over the water:
  a low glazed pavilion, green-tinted glass in white frames, a flat roof whose road edge is a dark grey fascia
  leaning out over the pavement, DOGANA in red letters on the roof edge, air conditioners and solar panels on the
  roof, the Swiss flag on a mast;
- the small turquoise glass booth of the officers by the lanes.

The booth stands on the island between the lanes in the photos; the level's AI road is one two-way road there, so
the booth stands on the pavement on the north-west side under the canopy and the lanes stay free. The columns stand
only on the pavements (beyond the carriageway mesh), the canopy reaches over the end of the bridge from them.

Frame: u along the road axis from (-723.0, -2751.9) north-east (to Switzerland), v to the left of it (north-west, the
river side), z absolute. The carriageway is v -5.9..5.8 on the bridge (u < 17), the pavements v -6.9..-9.2 (lake
side, under the office roof) and v > 7.2 (river side) beyond it.

A finishing step (after pura_arrivo); alone: python build_level.py --finish dogana_ponte_tresa. Not idempotent: it
refuses a level that has the shape already.
"""
import math
import numpy as np
import shapely
from PIL import Image, ImageDraw
import bng
import case_kit as kit
from case_kit import Frame, tint, PLASTER, PLASTER_MEAN
from config import LEVEL_NAME

GROUP = "dogana_ponte_tresa"
ROAD = 272.9                 # the asphalt under the canopy and on the bridge end
WALK = 273.12                # the pavements
# the canopy (survey outline, slab top 278.65)
CU0, CU1, CV0, CV1 = 10.3, 25.0, -9.0, 9.5
SOFFIT, TOP = 277.62, 278.65
FASCIA_LO = 277.5
COLS = ((17.0, 7.8), (23.0, 9.3), (18.4, -8.1), (24.2, -8.1))   # beyond the asphalt (its corner curves out past u 20)
# the office (survey outline, roof 277.0): glass front behind the lake-side pavement
OU0, OU1, OV0, OV1 = 19.2, 44.0, -16.8, -9.45
FLOOR, EAVE, OROOF = 273.12, 276.3, 276.95
WATER = 270.2
# the booth on the river-side pavement
BU0, BU1, BV0, BV1 = 18.6, 20.8, 8.2, 10.0
WHITE = (236, 238, 238)
STEEL = (168, 171, 175)
DARK = (118, 122, 128)
CONCRETE = (158, 156, 150)
RED = (214, 32, 38)


def textures():
    rng = np.random.default_rng(6988)
    A = kit.dr.Atlas(2048)
    # the office glazing: green-tinted glass in white frames, a transom, an opaque band at the foot
    def office_bay(inside=None):
        im = kit.curtain_cell(150, 320, rng, frame=(222, 226, 226), mull=1, trans=0.72, base=(58, 92, 88), sky=40,
                              inside=inside)
        d = ImageDraw.Draw(im)
        d.rectangle([0, 268, 149, 319], fill=(214, 220, 218))
        d.line([(0, 268), (149, 268)], fill=(190, 196, 196), width=4)
        return im
    A.put("office", office_bay(kit.office_inside))
    A.put("office2", office_bay())
    # the glass door with its push bar and the sign of the opening hours
    im = kit.curtain_cell(200, 320, rng, frame=(222, 226, 226), mull=2, trans=0.8, base=(58, 92, 88), sky=40)
    d = ImageDraw.Draw(im)
    d.rectangle([8, 150, 192, 158], fill=(190, 192, 196))
    d.rectangle([62, 90, 138, 130], fill=(246, 246, 242))
    for k in range(4):
        d.line([(68, 98 + 8 * k), (132, 98 + 8 * k)], fill=(90, 90, 90), width=2)
    A.put("door", im)
    # the booth: turquoise glass, light frames
    im = kit.curtain_cell(220, 260, rng, frame=(196, 210, 206), mull=2, trans=0.62, base=(92, 150, 140), sky=46)
    ImageDraw.Draw(im).rectangle([0, 200, 219, 259], fill=(120, 170, 160))
    A.put("booth", im)
    # DOGANA in red letters on the roof edge (cut-out), the white plate with the shield over the door
    A.put("dogana", kit.letters("DOGANA", 900, 150, (0, 0, 0, 0), RED + (255,), kit.INTER_B, 140, spacing=12))
    im = Image.new("RGBA", (600, 120), (246, 246, 244, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([14, 14, 98, 106], fill=(220, 30, 40))
    d.rectangle([48, 30, 64, 90], fill=(255, 255, 255))
    d.rectangle([26, 52, 86, 68], fill=(255, 255, 255))
    kit.ctext(d, (110, 0, 600, 120), "UFFICIO DOGANALE", kit.font(kit.INTER_B, 44), (40, 40, 40))
    A.put("plate", im)
    # the Swiss flag, 2 x 2 m
    im = Image.new("RGBA", (240, 240), (218, 30, 40, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([100, 48, 140, 192], fill=(255, 255, 255, 255))
    d.rectangle([48, 100, 192, 140], fill=(255, 255, 255, 255))
    A.put("flag_ch", im)
    # a light of the soffit
    A.put("lamp", Image.new("RGBA", (64, 32), (255, 252, 240, 255)))
    # the grille of an air conditioner
    im = Image.new("RGBA", (160, 120), (200, 202, 204, 255))
    d = ImageDraw.Draw(im)
    d.ellipse([30, 10, 130, 110], fill=(60, 62, 66))
    for k in range(6):
        a = math.radians(60 * k)
        d.line([(80, 60), (80 + 48 * math.cos(a), 60 + 48 * math.sin(a))], fill=(150, 152, 156), width=4)
    A.put("ac", im)
    files = kit.base_files(rng)
    # the soffit: white metal slats 15 cm wide, along the road (stripes across the texture's v), 1.2 m a tile
    s = np.zeros((256, 256, 3), np.float32) + 238
    y = np.arange(256)
    s[(y % 32) < 3] = 150
    s[(y % 32) == 3] = 200
    s += rng.normal(0, 2, (256, 256, 1))
    files["slats"] = Image.fromarray(np.clip(s, 0, 255).astype(np.uint8))
    return files, A


def materials(group, rel):
    L = f"/levels/{LEVEL_NAME}/{rel}"
    return kit.materials(group, rel) + [
        bng.material(f"mp_{group}_slats", color_map=f"{L}/t_{group}_slats.png", roughness=0.4, metallic=0.3,
                     ground_type="METAL"),
        bng.material(f"mp_{group}_light", color_map=f"{L}/t_{group}_atlas.png", roughness=0.3, ground_type="METAL",
                     detail={"emissiveFactor": [1.0, 0.97, 0.9]}),
    ]


class Dogana:
    F = Frame((-723.0, -2751.9), (-723.0 + 0.7325, -2751.9 + 0.6811))
    ZLO, ZHI = 266.0, 281.0

    def outline(self):
        return shapely.union_all([shapely.box(CU0 - 0.6, CV0 - 0.6, CU1 + 0.6, CV1 + 0.6),
                                  shapely.box(OU0 - 0.6, OV0 - 0.6, OU1 + 0.6, -6.2)])

    def build(self, A, g):
        m, d, F = self.m, self.d, self.F
        W = lambda u, v, z: F.W(u, v, z)
        rng = np.random.default_rng(2740)
        self.canopy(m, d, A, W, rng)
        self.office(m, d, A, W, rng)
        self.booth(m, d, A, W)

    # ------------------------------------------------------------------ the canopy over the road
    def canopy(self, m, d, A, W, rng):
        # the slab: a deep white fascia all round, the top, the slatted soffit just above the fascia's lower edge
        m.box("mp_kit_metal", CU0, CU1, CV0, CV1, FASCIA_LO, TOP, WHITE, skip=("-z",))
        m.face("mp_kit_metal", (CU0, CV1, FASCIA_LO), (CU1, CV1, FASCIA_LO), (CU1, CV1 - 0.06, FASCIA_LO),
               (CU0, CV1 - 0.06, FASCIA_LO), (0, 0, -1), WHITE)
        m.face("mp_kit_metal", (CU0, CV0 + 0.06, FASCIA_LO), (CU1, CV0 + 0.06, FASCIA_LO), (CU1, CV0, FASCIA_LO),
               (CU0, CV0, FASCIA_LO), (0, 0, -1), WHITE)
        a, b = 0.06, 0.06
        m.face(f"mp_kit_slats", (CU0 + a, CV1 - b, SOFFIT), (CU1 - a, CV1 - b, SOFFIT), (CU1 - a, CV0 + b, SOFFIT),
               (CU0 + a, CV0 + b, SOFFIT), (0, 0, -1), (255, 255, 255),
               uvs=[((CU0 + a) / 1.2, (CV1 - b) / 1.2), ((CU1 - a) / 1.2, (CV1 - b) / 1.2),
                    ((CU1 - a) / 1.2, (CV0 + b) / 1.2), ((CU0 + a) / 1.2, (CV0 + b) / 1.2)])
        # the inner faces of the fascia's lip under the soffit
        for (u0, v0, u1, v1, nf) in ((CU0 + a, CV0 + b, CU1 - a, CV0 + b, (0, 1, 0)), (CU1 - a, CV1 - b, CU0 + a, CV1 - b, (0, -1, 0)),
                                     (CU0 + a, CV1 - b, CU0 + a, CV0 + b, (1, 0, 0)), (CU1 - a, CV0 + b, CU1 - a, CV1 - b, (-1, 0, 0))):
            m.face("mp_kit_metal", (u0, v0, FASCIA_LO), (u1, v1, FASCIA_LO), (u1, v1, SOFFIT), (u0, v0, SOFFIT), nf, WHITE)
        # lights in rows between the slats
        for u in np.arange(CU0 + 1.8, CU1 - 1.0, 3.0):
            for v in np.arange(CV0 + 1.6, CV1 - 1.0, 3.2):
                d.face("mp_kit_light", (u - 0.3, v + 0.12, SOFFIT - 0.03), (u + 0.3, v + 0.12, SOFFIT - 0.03),
                       (u + 0.3, v - 0.12, SOFFIT - 0.03), (u - 0.3, v - 0.12, SOFFIT - 0.03), (0, 0, -1),
                       (255, 255, 255), uvs=A.uv("lamp"))
        # the columns: round steel on the pavements, a plinth ring at the foot
        for (u, v) in COLS:
            m.tube("mp_kit_metal", [W(u, v, WALK - 0.05), W(u, v, SOFFIT)], 0.21, STEEL, k=12)
            m.tube("mp_kit_metal", [W(u, v, WALK - 0.05), W(u, v, WALK + 0.35)], 0.26, (130, 132, 136), k=12)
        # the service railing on top at both ends (posts every 2 m) and the solar panels between
        for u in (CU0 + 0.5, CU1 - 0.5):
            vs = np.linspace(CV0 + 0.4, CV1 - 0.4, 10)
            for v in vs:
                m.tube("mp_kit_metal", [W(u, v, TOP), W(u, v, TOP + 1.05)], 0.025, (200, 202, 204), k=6)
            for z in (TOP + 0.55, TOP + 1.05):
                m.tube("mp_kit_metal", [W(u, vs[0], z), W(u, vs[-1], z)], 0.025, (200, 202, 204), k=6)
        m.pv_rows(CU0 + 1.3, CU1 - 1.3, CV0 + 0.8, CV1 - 0.8, TOP, 9, tilt=8.0, depth=1.4)
        # a floodlight on each front corner (photos: under the railing)
        for (u, v) in ((CU0 + 0.15, CV1 - 0.6), (CU0 + 0.15, CV0 + 0.6)):
            m.box("mp_kit_metal", u - 0.35, u, v - 0.3, v + 0.3, TOP - 0.45, TOP - 0.05, (70, 72, 76))

    # ------------------------------------------------------------------ the office on the lake side
    def office(self, m, d, A, W, rng):
        foot = [(OU0, OV1), (OU0, OV0), (OU1, OV0), (OU1, OV1)]
        # the deck on piles over the lake: concrete edge from the water to the floor, round piles under it
        m.ring("mp_kit_stone", [(OU0 - 0.3, OV1), (OU0 - 0.3, OV0 - 0.3), (OU1 + 0.3, OV0 - 0.3), (OU1 + 0.3, OV1)],
               FLOOR - 0.7, FLOOR, CONCRETE, tile=2.0)
        m.poly_flat("mp_kit_stone", [(OU0 - 0.3, OV1), (OU1 + 0.3, OV1), (OU1 + 0.3, OV0 - 0.3), (OU0 - 0.3, OV0 - 0.3)],
                    FLOOR - 0.7, False, CONCRETE, tile=2.0)
        for u in np.arange(OU0 + 1.5, OU1, 4.0):
            for v in (OV0 + 0.6, (OV0 + OV1) / 2, OV1 - 0.6):
                m.tube("mp_kit_stone", [W(u, v, WATER - 1.0), W(u, v, FLOOR - 0.7)], 0.28, (132, 130, 124), k=10)
        # the walls (collision) behind the glass, the glazing in bays of 1.5 m
        m.ring(PLASTER, foot, FLOOR, EAVE, tint((226, 230, 228), PLASTER_MEAN), tile=2.0)
        doors = (27.5, 36.0)
        for (u0, u1, v, facing) in ((OU0, OU1, OV1, "+v"), (OU1, OU0, OV0, "-v")):
            n = int(round(abs(u1 - u0) / 1.5))
            w = abs(u1 - u0) / n
            lo = min(u0, u1)
            for i in range(n):
                cu = lo + (i + 0.5) * w
                if facing == "+v" and any(abs(cu - x) < w / 2 for x in doors):
                    d.picture("mp_kit_atlas", cu, v, FLOOR, w, EAVE - FLOOR - 0.05, facing, A, "door", off=0.03)
                else:
                    d.picture("mp_kit_atlas", cu, v, FLOOR, w, EAVE - FLOOR - 0.05, facing, A,
                              "office" if rng.random() < 0.55 else "office2", off=0.03)
        for (u, facing) in ((OU0, "-u"), (OU1, "+u")):
            n = int(round((OV1 - OV0) / 1.5))
            w = (OV1 - OV0) / n
            for i in range(n):
                d.picture("mp_kit_atlas", u, OV0 + (i + 0.5) * w, FLOOR, w, EAVE - FLOOR - 0.05, facing, A,
                          "office" if rng.random() < 0.5 else "office2", off=0.03)
        # the plate with the shield over the first door
        d.picture("mp_kit_atlas", doors[0], OV1, EAVE - 0.62, 2.5, 0.5, "+v", A, "plate", off=0.06)
        # the roof slab: white soffit over the pavement, a dark grey fascia leaning out on the road side
        RV1 = -6.7
        m.box("mp_kit_metal", OU0 - 0.3, OU1 + 0.3, OV0 - 0.3, RV1, EAVE, OROOF, WHITE, skip=("+v",))
        lean = 0.35
        m.face("mp_kit_metal", (OU0 - 0.3, RV1, EAVE), (OU1 + 0.3, RV1, EAVE), (OU1 + 0.3, RV1 + lean, OROOF + 0.45),
               (OU0 - 0.3, RV1 + lean, OROOF + 0.45), (0, 0.95, -0.3), DARK)
        for u, s in ((OU0 - 0.3, -1), (OU1 + 0.3, 1)):
            P = [(u, RV1, EAVE), (u, RV1 + lean, OROOF + 0.45), (u, RV1, OROOF + 0.45), (u, RV1 - 0.2, OROOF)]
            m.face("mp_kit_metal", P[0], P[3], P[2], P[1], (s, 0, 0), DARK)
        m.face("mp_kit_metal", (OU0 - 0.3, RV1, OROOF + 0.45), (OU1 + 0.3, RV1, OROOF + 0.45),
               (OU1 + 0.3, RV1 + lean, OROOF + 0.45), (OU0 - 0.3, RV1 + lean, OROOF + 0.45), (0, 0, 1), DARK)
        m.face("mp_kit_metal", (OU1 + 0.3, RV1, OROOF), (OU0 - 0.3, RV1, OROOF), (OU0 - 0.3, RV1, OROOF + 0.45),
               (OU1 + 0.3, RV1, OROOF + 0.45), (0, -1, 0), DARK)
        # DOGANA on the roof edge: towards the cars from Italy (the south-west end) and along the road
        d.picture("mp_kit_cut", OU0 - 0.3, -10.4, OROOF + 0.02, 4.8, 0.8, "-u", A, "dogana", off=0.05)
        d.picture("mp_kit_cut", 30.5, RV1 + lean, OROOF + 0.47, 4.8, 0.8, "+v", A, "dogana", off=0.02)
        # on the roof: air conditioners, solar panels, the flag mast
        for u in (23.0, 26.2, 41.0):
            m.box("mp_kit_metal", u - 0.5, u + 0.5, OV0 + 1.2, OV0 + 1.9, OROOF, OROOF + 0.8, (206, 208, 210))
            d.picture("mp_kit_atlas", u, OV0 + 1.2, OROOF + 0.08, 0.7, 0.55, "-v", A, "ac", off=0.01)
        m.pv_rows(OU0 + 1.0, OU1 - 1.0, OV0 + 2.4, RV1 - 0.8, OROOF, 5, tilt=10.0, depth=1.2)
        fu, fv = OU0 + 1.0, OV0 + 0.9
        m.tube("mp_kit_metal", [W(fu, fv, OROOF), W(fu, fv, OROOF + 7.5)], 0.05, (232, 232, 232), k=8)
        m.blob("mp_kit_metal", W(fu, fv, OROOF + 7.55), (0.07, 0.07, 0.07), (210, 180, 60), rng, k=4)
        for f in ("+v", "-v"):
            d.picture("mp_kit_cloth", fu - 1.05, fv, OROOF + 5.4, 2.0, 2.0, f, A, "flag_ch", off=0.004)

    # ------------------------------------------------------------------ the officers' booth
    def booth(self, m, d, A, W):
        z1 = WALK + 2.75
        m.box("mp_kit_stone", BU0 - 0.1, BU1 + 0.1, BV0 - 0.1, BV1 + 0.1, WALK - 0.05, WALK + 0.15, CONCRETE, skip=("-z",))
        m.box(PLASTER, BU0, BU1, BV0, BV1, WALK + 0.15, z1, tint((150, 190, 182), PLASTER_MEAN), skip=("-z",))
        for (u0, u1, v, f) in ((BU0, BU1, BV0, "-v"), (BU0, BU1, BV1, "+v")):
            d.picture("mp_kit_atlas", (u0 + u1) / 2, v, WALK + 0.15, u1 - u0, z1 - WALK - 0.2, f, A, "booth", off=0.02)
        for (u, f) in ((BU0, "-u"), (BU1, "+u")):
            d.picture("mp_kit_atlas", u, (BV0 + BV1) / 2, WALK + 0.15, BV1 - BV0, z1 - WALK - 0.2, f, A, "booth", off=0.02)
        m.box("mp_kit_metal", BU0 - 0.25, BU1 + 0.25, BV0 - 0.25, BV1 + 0.25, z1, z1 + 0.22, WHITE)


BUILDINGS = (Dogana,)


def dogana_step(root, report=None):
    return kit.run_step(GROUP, BUILDINGS, textures, root, report, origin_z=ROAD, mats=materials)
