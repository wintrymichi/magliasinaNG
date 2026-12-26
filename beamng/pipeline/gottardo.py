"""FINISH step "gottardo" (2026-12-26, michi: "modella" the Gotthard Pass, the hospice, the lakes and what stands round
them): the buildings (gottardo_case.py), the monuments and what lies about (gottardo_dintorni.py), the water of the small
lakes (gottardo_laghi.py). Zone ti_m3_8; nothing elsewhere, nothing on a level that has it."""
import json
import os
import sys

import cadenazzo_kit as cz
import case_kit as ck
import gottardo_kit as gk
import luoghi
import numpy as np
import shapely
from case_kit import INTER_B, SERIF
from config import LEVEL_NAME
from da_renato import Atlas
from facciate import panel_door
from PIL import Image, ImageDraw

GROUP = "gottardo"
LAKES = (-25550.0, 61600.0, -23600.0, 63200.0)


def textures():
    rng = np.random.default_rng(62)
    A = Atlas(2048)
    W, DARK = (232, 230, 222), (58, 56, 54)
    BRONZE = (74, 54, 44)
    A.put("osp_a", cz.finestra(150, 220, rng, frame=W, leaves=2, curtain=0.2))
    A.put("osp_b", cz.finestra(150, 150, rng, frame=(196, 190, 178), leaves=2, trans=0.5))
    A.put("osp_c", cz.finestra(150, 210, rng, frame=(96, 74, 56), leaves=2, trans=0.5))
    a = cz.finestra(160, 270, rng, frame=W, leaves=2, trans=0.36)
    k = ImageDraw.Draw(a)
    k.rectangle([0, 176, 160, 181], fill=W)
    k.line([(80, 97), (20, 20)], fill=W, width=7)
    k.line([(80, 97), (140, 20)], fill=W, width=7)
    A.put("osp_arco", a)
    A.put("osp_vuota", cz.finestra(150, 200, rng, frame=(150, 146, 138), leaves=1, base=(34, 32, 30), sky=6))
    A.put("abbaino", cz.finestra(130, 130, rng, frame=(74, 78, 84), leaves=1, base=(58, 72, 86), sky=80))
    A.put("abbaino_l", cz.finestra(150, 120, rng, frame=(150, 146, 138), leaves=2, base=(30, 32, 34), sky=24))
    A.put("sosta", cz.finestra(160, 250, rng, frame=BRONZE, leaves=2, trans=0.34, curtain=0.12))
    A.put("rim", cz.finestra(170, 210, rng, frame=(112, 60, 48), leaves=2, trans=0.4, curtain=0.2))
    A.put("alb", cz.finestra(160, 250, rng, frame=BRONZE, leaves=2, trans=0.34, curtain=0.26))
    A.put("alb_b", cz.finestra(170, 330, rng, frame=BRONZE, leaves=2, trans=0.4, curtain=0.2))
    A.put("alb_c", cz.finestra(160, 250, rng, frame=(70, 66, 62), leaves=2, blind=1.0, blind_col=(96, 90, 84)))
    A.put("alb_g", cz.finestra(330, 180, rng, frame=(84, 62, 50), leaves=2, base=(56, 64, 70)))
    A.put("arco_v", cz.vetrina(330, 380, rng, frame=(54, 42, 36), panes=2, trans=0.34))
    A.put("arco_p", cz.vetrina(330, 380, rng, frame=(54, 42, 36), panes=3, trans=0.36, inside=None, base=(30, 30, 30), sky=14))
    A.put("vetrata", cz.vetrina(260, 300, rng, frame=(86, 64, 46), panes=2))
    A.put("porta_v", cz.vetrina(220, 330, rng, frame=(86, 64, 46), panes=2, trans=0.24))
    v = cz.finestra(150, 280, rng, frame=DARK, leaves=1, base=(40, 42, 50), sky=16)
    k = ImageDraw.Draw(v)
    for x in range(30, 150, 30):                                  # the bars before the chapel's window
        k.rectangle([x - 2, 0, x + 2, 280], fill=(20, 20, 22))
    for y in range(40, 280, 40):
        k.rectangle([0, y - 2, 150, y + 2], fill=(20, 20, 22))
    A.put("osp_v", v)
    A.put("porta_osp", ck.glass(150, 300, rng, base=(34, 30, 28), sky=6))
    A.put("porta_capp", panel_door(210, 370, (196, 188, 172)))
    A.put("porta_sosta", panel_door(220, 390, (58, 58, 56)))
    A.put("porta_alb", panel_door(200, 390, (72, 46, 36)))
    A.put("porta_legno", panel_door(160, 320, (92, 64, 48), leaves=1))
    for name, c0 in (("portone", (104, 84, 66)), ("porta_rossa", (84, 50, 44)), ("serranda", (222, 220, 212))):
        p = Image.new("RGBA", (300, 300), (*c0, 255))
        k = ImageDraw.Draw(p)
        for x in range(0, 300, 20):
            c = int(rng.integers(-9, 9))
            k.rectangle([x, 0, x + 18, 300], fill=(*(q + c for q in c0), 255))
        k.rectangle([146, 0, 153, 300], fill=(*(q // 2 for q in c0), 255))
        A.put(name, p)
    r = Image.new("RGBA", (300, 200), (126, 128, 124, 255))
    k = ImageDraw.Draw(r)
    for y in range(0, 200, 28):
        k.rectangle([0, y, 300, y + 3], fill=(84, 86, 84, 255))
    A.put("garage", r)
    A.put("buio", ck.glass(120, 80, rng, base=(24, 24, 24), sky=4))
    none = (0, 0, 0, 0)
    A.put("ins_albergo", cz.testo("ALBERGO SAN GOTTARDINO", 1200, 92, none, (52, 40, 38, 255), 76, INTER_B, spacing=8))
    A.put("ins_cappella", cz.testo("CAPPELLA\nDI SAN GOTTARDO", 300, 80, none, (62, 58, 52, 255), 28, INTER_B, align="lm", x=6))
    A.put("ins_museo", cz.testo("MUSEO NAZIONALE\nDEL\nSAN GOTTARDO", 460, 170, none, (222, 218, 206, 255), 40, SERIF))
    A.put("ins_sosta", cz.testo("MUSEO\nRISTORANTE\nVECCHIA SOSTINA\nPOSTINA", 460, 240, none, (86, 48, 34, 255), 44, SERIF, align="lm", x=10))
    signs(A, rng)
    return gk.files_of(A, rng), A


def signs(A, rng):
    blue = (40, 96, 160, 255)
    A.put("passo", cz.testo("St. Gotthardino\n2091 m\n6860 ft", 420, 390, (236, 236, 230, 255), blue, 50, INTER_B, border=blue))
    A.put("pietra_km", cz.testo("Ospizio", 300, 120, (0, 0, 0, 0), (40, 38, 36, 255), 72, INTER_B))
    A.put("lapide", cz.testo("AL TENENTE AVIATORE\nGUEX\nCADUTO IN SERVIZIO\nFRA QUESTE MONTAGNE\n1927\nTICINESI E CONFEDERATI", 300, 360, (214, 208, 192, 255),
                                (92, 74, 54, 255), 20, SERIF))
    f = Image.new("RGBA", (180, 180), (214, 30, 38, 255))
    k = ImageDraw.Draw(f)
    k.rectangle([74, 36, 106, 144], fill="white")
    k.rectangle([36, 74, 144, 106], fill="white")
    A.put("bandiera_ch", f)
    f = Image.new("RGBA", (220, 160), (206, 32, 40, 255))
    ImageDraw.Draw(f).rectangle([0, 80, 220, 160], fill=(30, 74, 150))
    A.put("bandiera_ti", f)
    f = Image.new("RGBA", (180, 180), (246, 204, 30, 255))       # the bull of Uri, only its shape
    k = ImageDraw.Draw(f)
    k.polygon([(66, 60), (114, 60), (120, 100), (102, 142), (78, 142), (60, 100)], fill=(24, 22, 20))
    k.arc([34, 24, 80, 74], 60, 260, fill=(24, 22, 20), width=9)
    k.arc([100, 24, 146, 74], 280, 120, fill=(24, 22, 20), width=9)
    k.ellipse([78, 130, 102, 154], outline=(206, 32, 40), width=5)
    A.put("bandiera_ur", f)


def gottardo_step(root, report=None):
    """The whole place; report: a json file for what was done."""
    if not luoghi.places("gottardo"):
        print("gottardo: not in this level, nothing done", flush=True)
        return None
    if os.path.isdir(os.path.join(root, "levels", LEVEL_NAME, "art", "shapes", GROUP)):
        print("gottardo: the level has the place already, nothing done", flush=True)
        return None
    from gottardo_case import CASE
    from gottardo_dintorni import DINTORNI
    from gottardo_laghi import lakes
    from gottardo_rocce import rocks
    rep = {"lakes": lakes(root, LAKES)}
    houses = shapely.unary_union([shapely.affinity.translate(c().outline(), *gk.ORIGIN) for c in CASE])
    rep["rocks"] = rocks(root, houses.buffer(2.0))
    rep["triangles"] = ck.run_step(GROUP, CASE + DINTORNI, textures, root, None, origin_z=2090.0, near=90.0, mats=gk.materials)
    if report:
        json.dump(rep, open(report, "w"), indent=1, default=str)
    return rep


if __name__ == "__main__":
    gottardo_step(sys.argv[1])
