"""The top of Monte Generoso by hand (2026-12-26, michi: "vai tutti", number 15 of the list), FINISH step "generoso": the
Fiore di pietra with its terrace (generoso_fiore.py), the station with its trains, the chapel, the houses below and the
viewpoint on the summit (generoso_dintorni.py). Zone ti_1_m1; nothing elsewhere, nothing on a level that has it.

On a finished zone: python swap_buildings.py ROOT --steps generoso
"""
import json
import os
import sys

import cadenazzo_kit as cz
import case_kit as ck
import generoso_kit as gg
import luoghi
import numpy as np
import shapely
from case_kit import INTER_B
from config import LEVEL_NAME
from da_renato import Atlas
from facciate import panel_door
from generoso_dintorni import ANTENNA, DINTORNI, VETTA
from generoso_fiore import FIORI
from PIL import Image, ImageDraw

GROUP = "generoso"


def wire(w=256, h=128, step=20):
    """Welded wire mesh, cut out."""
    im = Image.new("RGBA", (w, h), (150, 156, 160, 0))
    d = ImageDraw.Draw(im)
    for x in range(0, w, step):
        d.rectangle([x, 0, x + 1, h], fill=(150, 156, 160, 255))
    for y in range(0, h, step):
        d.rectangle([0, y, w, y + 1], fill=(150, 156, 160, 255))
    return im


def side_of_a_car(w=1160, h=228):
    """One side of a car, its driver's end to the left."""
    red, blue, glass = (212, 72, 36), (38, 76, 148), (52, 58, 64)
    im = Image.new("RGBA", (w, h), (*red, 255))
    d = ImageDraw.Draw(im)
    y = lambda q: int(h * (1 - q))                                # share of the height from the bottom
    d.rectangle([0, y(0.42), w, y(0.12)], fill=blue)
    for q in np.arange(0.15, 0.42, 0.035):                        # the ribs
        d.line([(0, y(q)), (w, y(q))], fill=(28, 56, 112), width=2)
        d.line([(0, y(q) + 2), (w, y(q) + 2)], fill=(66, 104, 176), width=1)
    d.rectangle([0, y(0.10), w, h], fill=(150, 44, 26))

    def pane(x0, x1, q0=0.5, q1=0.9):
        d.rounded_rectangle([x0, y(q1), x1, y(q0)], 6, fill=glass, outline=(30, 30, 32), width=3)
        d.polygon([(x0 + 10, y(q0) - 6), (x0 + 46, y(q0) - 6), (x0 + 74, y(q1) + 6), (x0 + 38, y(q1) + 6)], fill=(84, 94, 102))
        d.line([(x0, y(0.78)), (x1, y(0.78))], fill=(196, 200, 202), width=3)
    pane(26, 110)
    d.rectangle([124, y(0.95), 216, y(0.06)], fill=(206, 210, 212), outline=(60, 62, 64), width=3)      # the folding door
    for x in (134, 174):
        d.rounded_rectangle([x, y(0.9), x + 32, y(0.32)], 5, fill=glass)
    for i in range(7):
        pane(236 + i * 130, 236 + i * 130 + 114)
    d.rectangle([0, y(0.99), w, y(0.955)], fill=(170, 54, 30))
    return im


def front_of_a_car(w=300, h=285):
    red, blue = (212, 72, 36), (38, 76, 148)
    im = Image.new("RGBA", (w, h), (*red, 255))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([22, 18, w - 22, 150], 12, fill=(66, 74, 80), outline=(28, 28, 30), width=5)
    d.polygon([(60, 144), (120, 144), (170, 26), (110, 26)], fill=(104, 116, 124))
    d.line([(80, 146), (140, 90)], fill=(24, 24, 26), width=4)
    d.rectangle([14, 166, w - 14, 246], fill=blue)
    d.polygon([(w / 2 - 15, 188), (w / 2 + 15, 188), (w / 2 + 15, 212), (w / 2, 228), (w / 2 - 15, 212)], fill=(206, 32, 40), outline=(240, 240, 236))
    d.rectangle([w / 2 - 3, 190, w / 2 + 3, 222], fill=(240, 240, 236))
    d.rectangle([w / 2 - 13, 201, w / 2 + 13, 207], fill=(240, 240, 236))
    d.rectangle([0, 256, w, h], fill=(150, 44, 26))
    return im


def mountains(w, h, rng, sky=(150, 186, 216), names=()):
    """A painted panorama: ridges one behind the other, a few names over them."""
    im = Image.new("RGBA", (w, h), (*sky, 255))
    d = ImageDraw.Draw(im)
    for i, c in enumerate(((150, 166, 184), (112, 136, 150), (92, 122, 104), (74, 104, 70))):
        x = np.arange(0, w + 8, 8)
        y = h * (0.36 + 0.15 * i) + sum(np.sin(x / q + rng.uniform(0, 6)) * h * a for q, a in ((90, 0.06), (37, 0.03), (13, 0.012)))
        d.polygon([(0, h), *zip(x.tolist(), y.tolist()), (w, h)], fill=c)
    for i, n in enumerate(names):
        x = w * (i + 0.5) / len(names)
        d.line([(x, h * 0.2), (x, h * 0.36)], fill=(40, 40, 44), width=1)
        d.text((x, h * (0.09 if i % 2 else 0.15)), n, font=cz.font(INTER_B, 15), fill=(30, 34, 40), anchor="mm")
    return im


def textures():
    rng = np.random.default_rng(1704)
    A = Atlas(2048)
    A.put("fianco", side_of_a_car())
    A.put("nome", cz.testo("MONTE GENERINO", 420, 60, (38, 76, 148, 255), (224, 98, 56, 255), 44, INTER_B))
    A.put("muso", front_of_a_car())
    A.put("rete", wire())
    W, K = (238, 238, 234, 255), (44, 48, 52, 255)
    A.put("benvenuti", cz.testo("BENVENUTI\nWILLKOMMEN\nBIENVENUE\nWELCOME\nBIENVENIDOS\nWITAJCIE\nVELKOMMEN\nTERVETULOA\n\nVetta 1605 m\nFIORE DI PIETRINA", 300, 440, W, K, 27, INTER_B))
    t = Image.new("RGBA", (130, 480), (32, 34, 36, 255))
    d = ImageDraw.Draw(t)
    d.rectangle([12, 14, 118, 250], fill=(236, 236, 232))
    for y in range(30, 240, 14):
        d.line([(22, y), (22 + int(rng.integers(40, 84)), y)], fill=(70, 74, 80), width=3)
    d.text((65, 300), "ORARIO", font=cz.font(INTER_B, 20), fill=(240, 240, 236), anchor="mm")
    A.put("totem", t)
    A.put("panorama", mountains(520, 300, rng, (120, 160, 132), ("Bisbino", "Boletto", "Grigna", "Resegone")))
    A.put("cime", mountains(480, 170, rng, names=("Monte Rosa", "Cervino", "Mischabel", "Jungfrau", "San Gottardo")))
    A.put("meteo", mountains(240, 160, rng, (196, 214, 226)))
    A.put("cippo", cz.testo("CS\n24", 100, 156, (172, 168, 160, 255), (60, 58, 54, 255), 50, INTER_B))
    A.put("buio", Image.new("RGBA", (32, 32), (26, 26, 28, 255)))
    A.put("fin", cz.finestra(130, 190, rng, frame=(226, 222, 212), leaves=2, curtain=0.2))
    A.put("fin_b", cz.finestra(130, 190, rng, frame=(226, 222, 212), leaves=2, blind=0.45, blind_col=(200, 194, 180)))
    A.put("porta_l", panel_door(150, 300, (92, 66, 50), leaves=1))
    A.put("porta_c", cz.vetrina(200, 320, rng, frame=(70, 56, 46), panes=2, trans=0.34))
    A.put("vetro_c", cz.finestra(80, 220, rng, frame=(80, 74, 66), leaves=1, base=(66, 74, 84)))
    v = cz.finestra(110, 160, rng, frame=(120, 112, 100), leaves=2, base=(40, 44, 48), sky=20)
    d = ImageDraw.Draw(v)
    for x in range(12, 110, 18):
        d.rectangle([x, 0, x + 3, 160], fill=(34, 34, 36))
    A.put("grata", v)
    return gg.files_of(A, rng), A


def floors():
    """Where nothing may grow: the buildings, floors and stairs of the step, in level coordinates."""
    out = [shapely.Point(*gg.CENTRE).buffer(18.5)]
    for c in FIORI + DINTORNI + VETTA:
        b = c()
        out.append(shapely.affinity.affine_transform(b.outline(), [b.F.T[0], b.F.N[0], b.F.T[1], b.F.N[1], *b.F.O]))
        for n in ("P", "UP", "LOW"):
            q = getattr(b, n, ())
            if len(q) > 2 and b.F is gg.FRAME:
                out.append(shapely.affinity.translate(shapely.Polygon(q), *gg.ORIGIN).buffer(0.5))
    return shapely.unary_union(out)


def old_walls():
    """The level's own walls that stand in the way: those round the terrace and the step in the plaza."""
    F = gg.FIORE
    terrace = shapely.Polygon([F.W(u, v, 0.0)[:2] for u, v in ((13.0, -8.6), (50.0, -8.6), (50.0, 5.45), (13.0, 6.4))])
    return terrace.union(shapely.Polygon([(11774.4, -6808.2), (11787.0, -6810.2), (11785.6, -6817.6), (11783.0, -6817.6), (11783.4, -6813.0), (11774.0, -6811.2)]))


def generoso_step(root, report=None):
    """The whole place; report: a json file for what was done."""
    if not luoghi.places("generoso"):
        print("generoso: not in this level, nothing done", flush=True)
        return None
    if os.path.isdir(os.path.join(root, "levels", LEVEL_NAME, "art", "shapes", GROUP)):
        print("generoso: the level has the place already, nothing done", flush=True)
        return None
    g = gg.ground(root)                                          # once: the hand-made floors join the paved surfaces
    rep = {"plants_out": gg.clear_plants(root, floors()), "walls_out": gg.clear_walls(root, old_walls())}
    was, ck.Ground = ck.Ground, lambda *_: g
    try:
        rep["triangles"] = ck.run_step(GROUP, FIORI + DINTORNI, textures, root, None, origin_z=1601.0, near=90.0, mats=gg.materials)
        ck.run_step("generoso_vetta", VETTA, textures, root, None, origin_z=1700.0, near=0.0, mats=gg.materials)
        ck.run_step("generoso_antenna", ANTENNA, textures, root, None, origin_z=1615.0, near=0.0, mats=gg.materials)
    finally:
        ck.Ground = was
    print(f"generoso: {rep['plants_out']} plants and {rep['walls_out']} triangles of old walls out", flush=True)
    if report:
        json.dump(rep, open(report, "w"), indent=1, default=str)
    return rep


if __name__ == "__main__":
    generoso_step(sys.argv[1])
