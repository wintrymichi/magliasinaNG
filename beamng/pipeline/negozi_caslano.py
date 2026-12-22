"""The shops of Caslano that still had shopfronts' generic signs, dressed by hand (v3.4, 2026-12-20, michi: "anche
tutti i negozi"; thread "Modellare a mano tutti i negozi", group B of /mnt/project-files/negozi_tutti/lista.md).

Sources: OSM (dati/osm_pois.json.gz) for what is where; the level's swissBUILDINGS3D shapes for the walls and roofs;
Mapillary 2016 / 2021 photos (CC BY-SA 4.0, draft release foto-negozi-caslano, never in git) where there are any:
only the Farmacia San Luca at the Via Golf roundabout is photographed (a sand-coloured 7-storey block, a flat white
canopy over the shop windows with the name in green letters, green crosses). The others have only the SWISSIMAGE crop:
their fronts are a reconstruction. Every name is a parody (michi 2026-12-18).

- sanluca: Farmacia San Luco, the shop windows, the canopy and its letters, the crosses (photo);
- farm_caslano: Farmacia di Caslana on the street front of the tall block of Via Cantonale (the café in its low wing
  belongs to the restaurants thread and is not touched);
- stazione_hair / stazione_fiori: the hair salon (Acconciature Stello) in the tall block of Via Stazione and the
  florist "Ci vuole un fiora" in its low wing, beside the Migros of caslano_flp;
- visione: Punto Bia (organic grocery) and the optician Studio Visiono in the ground floor of the flat-roofed block;
- alexia / crai: the hair salon Alexio Hair Style and the KRAI grocery in the old village lanes;
- mmd: MDM Adventures, a motorbike rental in a house with a workshop door;
- nautica: the boathouse of the Nautica Caslana boat yard on the lake (the survey had only its roof, floating with
  a 1.4 m skirt): steel posts into the lake, the roof with its solar rows and fascia, two timber catwalks.

The houses go through pura_cantonale's engine (dati/negozi_caslano.json, scuole_paladina_agno's House: windows laid
on the walls the spec does not dress), one shape per house; the boathouse through case_kit. shopfronts.HANDMADE
leaves the OSM places out of a build. A finishing step (after pura_arrivo, before vanilla_plants); alone:
    python build_level.py --finish negozi_caslano
Not idempotent: it refuses a level that has the shapes already.
"""
import math, os
import numpy as np
import shapely
from PIL import Image, ImageDraw
import da_renato as dr
import pura_cantonale as pc
import scuole_paladina_agno as spa
import case_kit as kit
from case_kit import Frame
from config import PROJECT

GROUP = "negozi_caslano"
SPEC = os.path.join(PROJECT, "dati", "negozi_caslano.json")
OSM_IDS = ("n3928701139", "n3928701140", "n5686246611", "n12732429860", "n9105813595", "n9105813594", "n3541516309",
           "n3541516311", "n6023619685", "w299653069")
SITES = (("nca_sanluca", ("sanluca",)), ("nca_farmacia", ("farm_caslano",)),
         ("nca_stazione", ("stazione_hair", "stazione_fiori")), ("nca_visione", ("visione",)),
         ("nca_alexia", ("alexia",)), ("nca_crai", ("crai",)), ("nca_mdm", ("mmd",)))
LAKE = 270.48


def _interior(w, h, rng, base, shelves=0, items=None, floor=(150, 146, 140)):
    """A lit shop seen through its window: a pale ceiling with lights, a floor, shelves or displays."""
    im = Image.new("RGB", (w, h), base)
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, w, int(h * 0.14)], fill=(226, 226, 220))
    for x in range(14, w, 64):
        d.rectangle([x, int(h * 0.05), x + 34, int(h * 0.08)], fill=(252, 250, 236))
    d.rectangle([0, int(h * 0.86), w, h], fill=floor)
    for r in range(shelves):
        y = int(h * (0.36 + 0.15 * r))
        d.rectangle([0, y, w, y + 5], fill=(186, 186, 182))
        for _ in range(w // 10):
            x = int(rng.integers(0, w - 10))
            c = tuple(int(v) for v in rng.integers(60, 240, 3)) if items is None else items(rng)
            d.rectangle([x, y - int(rng.integers(12, 30)), x + int(rng.integers(6, 16)), y], fill=c)
    return im


def _glassy(im, rng):
    """Window glass over an interior: darker, a sky reflection band, a little blur."""
    a = np.asarray(im, np.float32)
    h = a.shape[0]
    a = a * 0.62 + np.linspace(70, 12, h)[:, None, None] * 0.7
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def _pictures(A, rng):
    spa._pictures(A, rng)            # green_cross, brick, flags, ...
    # flower shop: buckets of flowers on steps behind the glass
    im = _interior(512, 400, rng, (96, 110, 84), floor=(120, 112, 100))
    d = ImageDraw.Draw(im)
    for row, y in enumerate((250, 300, 350)):
        for x in range(10 + 20 * row, 512, 46):
            d.rectangle([x, y, x + 30, y + 40], fill=(70, 74, 80))
            for _ in range(7):
                cx, cy = x + int(rng.integers(0, 30)), y - int(rng.integers(0, 40))
                c = [(220, 40, 60), (250, 200, 60), (240, 240, 236), (200, 90, 170), (250, 130, 40)][int(rng.integers(0, 5))]
                d.ellipse([cx - 7, cy - 7, cx + 7, cy + 7], fill=c)
            d.rectangle([x + 4, y - 44, x + 26, y], outline=(60, 120, 60), width=3)
    A.put("flowers", _glassy(im, rng))
    # optician: white walls, frames on lit shelves, a round mirror
    im = _interior(512, 400, rng, (232, 230, 224), floor=(190, 186, 180))
    d = ImageDraw.Draw(im)
    for r in range(4):
        y = 120 + 52 * r
        d.rectangle([20, y, 492, y + 4], fill=(250, 250, 250))
        for x in range(30, 480, 38):
            c = tuple(int(v) for v in rng.integers(20, 120, 3))
            d.ellipse([x, y - 16, x + 14, y - 4], outline=c, width=3)
            d.ellipse([x + 16, y - 16, x + 30, y - 4], outline=c, width=3)
    d.ellipse([380, 260, 470, 350], fill=(200, 210, 214), outline=(120, 120, 120), width=4)
    A.put("optic", _glassy(im, rng))
    # hair salon: dark walls, two mirrors with lights, black chairs
    im = _interior(512, 400, rng, (60, 56, 54), floor=(40, 40, 40))
    d = ImageDraw.Draw(im)
    for x in (40, 290):
        d.rectangle([x, 110, x + 170, 260], fill=(170, 178, 184), outline=(240, 236, 220), width=6)
        d.rectangle([x + 50, 270, x + 120, 340], fill=(24, 24, 24))
        d.rectangle([x + 75, 340, x + 95, 370], fill=(150, 150, 150))
    A.put("salon", _glassy(im, rng))
    # grocery: shelves of goods, a fruit stand in front
    im = _interior(512, 400, rng, (200, 196, 186), shelves=3)
    d = ImageDraw.Draw(im)
    for x in range(0, 512, 64):
        d.rectangle([x + 4, 300, x + 60, 350], fill=(140, 100, 60))
        for _ in range(14):
            cx, cy = x + 8 + int(rng.integers(0, 48)), 300 - int(rng.integers(0, 14))
            c = [(220, 40, 30), (250, 180, 40), (110, 170, 50), (240, 130, 30)][int(rng.integers(0, 4))]
            d.ellipse([cx - 6, cy - 6, cx + 6, cy + 6], fill=c)
    A.put("grocery", _glassy(im, rng))
    # motorbike showroom: grey floor, helmets on a wall, a bike outline
    im = _interior(512, 400, rng, (170, 172, 176), floor=(110, 112, 116))
    d = ImageDraw.Draw(im)
    for x in range(30, 480, 48):
        c = [(230, 120, 20), (30, 30, 30), (220, 220, 220), (190, 30, 30)][x // 48 % 4]
        d.ellipse([x, 120, x + 32, 150], fill=c)
    for bx in (60, 290):
        d.ellipse([bx, 280, bx + 70, 350], outline=(20, 20, 20), width=10)
        d.ellipse([bx + 110, 280, bx + 180, 350], outline=(20, 20, 20), width=10)
        d.polygon([(bx + 35, 315), (bx + 90, 250), (bx + 145, 315), (bx + 100, 290)], fill=(230, 110, 20))
    A.put("moto", _glassy(im, rng))
    # the KRAI board (Breno's parody, red with white letters)
    im = Image.new("RGB", (600, 180), (200, 24, 36))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 599, 179], outline=(250, 250, 250), width=8)
    dr._ctext(d, (0, 0, 600, 140), "KRAI", dr._font(pc.INTER_BL, 112), (255, 255, 255), spacing=6)
    dr._ctext(d, (0, 120, 600, 175), "alimentari", dr._font(pc.INTER_SB, 34), (255, 236, 236))
    A.put("krai", im)
    # MDM Adventures: black board, orange word mark, a road line
    im = Image.new("RGB", (800, 200), (24, 24, 26))
    d = ImageDraw.Draw(im)
    dr._ctext(d, (0, 10, 800, 120), "MDM ADVENTURES", dr._font(pc.INTER_BL, 66), (240, 130, 20), spacing=2)
    dr._ctext(d, (0, 120, 800, 190), "MOTO RENTAL  ·  TOURS  ·  TICINO", dr._font(pc.INTER_SB, 34), (230, 230, 230))
    A.put("mdm", im)


# ------------------------------------------------------------------ the boathouse of the boat yard
class Boathouse:
    """The covered berths of the boat yard (Nautica Caslana): the survey's roof (22.3 x 8.3 m, top 280.8) on steel
    posts out of the lake, solar rows on it, a fascia with the yard's name, two timber catwalks at the sides."""
    ZLO, ZHI = 276.0, 286.0
    U, V = 22.3, 8.3
    TOP = 280.8

    def __init__(self):
        self.F = Frame((370.1, -2725.5), (392.4, -2726.3))

    def outline(self):
        return shapely.box(-0.8, -0.8, self.U + 0.8, self.V + 0.8)

    def build(self, A, g):
        m, d, F = self.m, self.d, self.F
        U, V, top = self.U, self.V, self.TOP
        steel, fascia = (92, 98, 104), (236, 238, 240)
        # the roof: a slab with a white fascia, the solar rows on it
        m.prism("mp_kit_metal", [(-0.3, -0.3), (U + 0.3, -0.3), (U + 0.3, V + 0.3), (-0.3, V + 0.3)], top - 0.55, top,
                fascia, tile=2.0, bottom=True)
        m.pv_rows(0.4, U - 0.4, 0.5, V - 0.5, top, 4, tilt=8.0, depth=1.25)
        # the posts (steel tubes from the lake bed) and the beams under the slab along the sides
        for v in (0.0, V):
            for k in range(6):
                u = U * k / 5
                p = F.W(u, v, 0)
                m.tube("mp_kit_metal", [(p[0], p[1], LAKE - 2.5), (p[0], p[1], top - 0.55)], 0.13, steel, k=8)
            m.face("mp_kit_metal", (0, v - 0.15, top - 1.05), (U, v - 0.15, top - 1.05), (U, v - 0.15, top - 0.55),
                   (0, v - 0.15, top - 0.55), (0, -1, 0), steel)
            m.face("mp_kit_metal", (U, v + 0.15, top - 1.05), (0, v + 0.15, top - 1.05), (0, v + 0.15, top - 0.55),
                   (U, v + 0.15, top - 0.55), (0, 1, 0), steel)
        # timber catwalks along the sides and across the shore end, on the lake
        wood = (128, 96, 66)
        z = LAKE + 0.65
        for (u0, u1, v0, v1) in ((0.2, U, 0.2, 1.4), (0.2, U, V - 1.4, V - 0.2), (U - 1.4, U, 0.2, V - 0.2)):
            m.prism("mp_kit_stone", [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], z - 0.25, z, wood, tile=1.0, bottom=True)
        # railings on the shore end
        for v in (0.25, V - 0.25):
            a, b = F.W(U - 1.35, v, z + 1.0), F.W(U - 0.05, v, z + 1.0)
            d.tube("mp_kit_metal", [a, b], 0.03, steel, k=6)
        # the fascia's name on the lake side and on the shore end
        d.picture("mp_kit_atlas", U / 2, -0.3, top - 0.52, 9.0, 0.48, "-v", A, "nautica")
        d.picture("mp_kit_atlas", U + 0.3, V / 2, top - 0.52, 6.0, 0.48, "+u", A, "nautica")


def boathouse_textures():
    rng = np.random.default_rng(2715)
    files = kit.base_files(rng)
    A = dr.Atlas(2048)
    im = Image.new("RGB", (1200, 64), (236, 238, 240))
    d = ImageDraw.Draw(im)
    dr._ctext(d, (0, 0, 1200, 64), "NAUTICA CASLANA  ·  CANTIERE NAUTICO", dr._font(pc.INTER_B, 44), (24, 60, 120),
              spacing=3)
    A.put("nautica", im)
    return files, A


def negozi_caslano_step(root, report=None, only=None):
    """One shape (and one decor shape) per house, then the boathouse."""
    for name, ids in SITES:
        ids = [i for i in ids if not only or i in only]
        if ids:
            spa._ROADS[:] = []
            pc.pura_cantonale_step(root, report and report.replace(".json", f"_{name}.json"), ids, spec_path=SPEC,
                                   group=GROUP, name=name, prefix="nca", house_cls=spa.House, pictures=_pictures)
    if not only or "nautica" in only:
        kit.run_step("nautica_caslano", [Boathouse], boathouse_textures, root,
                     report and report.replace(".json", "_nautica.json"))
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(negozi_caslano_step(sys.argv[1], only=sys.argv[2].split(",") if len(sys.argv) > 2 else None))
