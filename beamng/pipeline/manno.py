"""Manno by hand (2026-12-27, michi: "puoi modellare manno ?"), FINISH step "manno": the offices, halls and shops along Via Cantonale
(manno_cantonale.py), the old core with San Rocco and the Casa comunale (manno_paese.py), the globes of the roundabout, totems, flags and fountains
(manno_strada.py). Zone ti_0_0 and the level of the
Malcantone, whose area holds all of Manno; nothing elsewhere, nothing on a level that has them. The fuel stations of Manno belong to the step "benzinai_auto" and
the shops nd_manno_* to "negozi_d", four restaurants to "ristoranti": they stay as they are."""
import glob
import json
import os
import sys

import airolo
import airolo_portale as ap
import biasca
import bng
import case_kit as ck
import gottardo_kit as gk
import numpy as np
import zone_steps
from breno import Ground
from case_kit import INTER_B, INTER_BL, SERIF
from config import LEVEL_NAME
from facciate import panel_door
from manno_kit import MANNO, doghe, materials, mattoni
from PIL import Image, ImageDraw
from shapely import contains_xy, unary_union
from shapely.affinity import translate
from shapely.geometry import Polygon

cz = airolo.cz
GROUP = "manno"
WHITE, INK, RED, BLUE = (240, 240, 236), (40, 42, 46), (200, 36, 40), (34, 78, 146)


def shutter(w, h, col, step=16):
    """A rolling or sectional door."""
    im = Image.new("RGBA", (w, h), (*col, 255))
    d = ImageDraw.Draw(im)
    for y in range(0, h, step):
        d.rectangle([0, y, w, y + 2], fill=tuple(int(c * 0.78) for c in col))
        d.rectangle([0, y + 3, w, y + 4], fill=tuple(min(255, int(c * 1.08)) for c in col))
    return im


def cut(t, w, h, size, col, font=INTER_BL, spacing=0):
    """Letters alone, without a board."""
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ck.ctext(ImageDraw.Draw(im), (0, h // 2 - 1, w, h // 2 + 1), t, cz.font(font, size), (*col, 255), spacing=spacing)
    return im


def stack(w, h, rows, gap=5, bg=(214, 216, 216)):
    """The face of a totem: boards one over the other [(text, size, ground, letters, share of the height)]."""
    im = Image.new("RGBA", (w, h), (*bg, 255))
    y, k = 0.0, h / sum(r[4] for r in rows)
    for t, size, back, ink, share in rows:
        b = cz.testo(t, w - 2 * gap, max(8, int(share * k) - gap), (*back, 255), (*ink, 255), size, INTER_B)
        im.paste(b, (gap, int(y) + gap // 2))
        y += share * k
    return im


def windows(A, rng):
    """The windows of the offices."""
    dark, alu = (72, 76, 80), (168, 172, 174)
    white = (224, 226, 224)
    A.put("nas", cz.finestra(230, 150, rng, frame=alu, leaves=2, base=(38, 50, 62), sky=54))
    A.put("nas_b", cz.finestra(230, 150, rng, frame=alu, leaves=2, blind=0.45, blind_col=white, base=(38, 50, 62), sky=40))
    A.put("nas_c", cz.finestra(230, 150, rng, frame=alu, leaves=2, blind=0.96, blind_col=white))
    A.put("lamelle", cz.finestra(230, 150, rng, frame=(124, 62, 50), leaves=2, blind=1.0, blind_col=(146, 76, 60)))
    for k, q in (("tapp", 0.62), ("tapp_b", 1.0)):                # four leaves behind dark blinds, a blue-grey panel over them
        im = cz.finestra(300, 240, rng, frame=(150, 156, 160), leaves=4, blind=q, blind_col=(124, 130, 138), base=(38, 48, 60))
        ImageDraw.Draw(im).rectangle([0, 0, 300, 50], fill=(158, 176, 190))
        A.put(k, im)
    A.put("uff", cz.finestra(130, 140, rng, frame=dark, leaves=2, base=(34, 42, 50), sky=46))
    A.put("uff_b", cz.finestra(130, 140, rng, frame=dark, leaves=2, blind=0.55, blind_col=(206, 206, 200), base=(34, 42, 50)))
    A.put("lam", cz.finestra(60, 240, rng, frame=dark, leaves=1, base=(34, 44, 56), sky=60))
    A.put("vetro", ck.curtain_cell(150, 280, rng, frame=(92, 104, 108), mull=1, trans=0.7, base=(46, 78, 88), sky=62))
    A.put("vetro_b", ck.curtain_cell(150, 280, rng, frame=(92, 104, 108), mull=1, trans=0.7, base=(58, 92, 98), sky=40))
    A.put("vet_a", cz.vetrina(300, 260, rng, frame=(222, 116, 40), panes=2, base=(40, 74, 110)))
    A.put("arco_p", cz.vetrina(150, 300, rng, frame=(116, 78, 56), panes=2, trans=0.3))
    A.put("port_y", shutter(260, 260, (232, 192, 48)))
    A.put("port_g", shutter(260, 230, (186, 188, 188)))
    A.put("port_n", shutter(260, 220, (62, 58, 56), 12))


def signs(A):
    """Every name is a parody."""
    def board(n, t, w, h, bg, fg, s, fnt=INTER_B, **kw):
        A.put(n, cz.testo(t, w, h, (*bg, 255), (*fg, 255), s, fnt, **kw))
    A.put("galleria", cut("GALLERIA UNO", 800, 150, 104, (112, 62, 48)))
    board("prodiga", "PRODIGA", 660, 120, (232, 108, 36), WHITE, 92, INTER_BL)
    A.put("rombo", Image.new("RGBA", (120, 120), (0, 0, 0, 0)))
    im = Image.new("RGBA", (160, 160), (0, 0, 0, 0))
    ImageDraw.Draw(im).polygon([(80, 2), (158, 80), (80, 158), (2, 80)], fill=(28, 66, 142, 255))
    ImageDraw.Draw(im).polygon([(80, 40), (120, 80), (80, 120), (40, 80)], fill=(236, 238, 240, 255))
    A.put("rombo", im)
    A.put("ibsina", cut("IBSINA", 420, 90, 78, (28, 66, 142)))
    A.put("rivofarm", cut("RIVOFARM", 520, 90, 78, WHITE))
    A.put("suglio", cut("SUGLIONE BUSINESS CENTER", 900, 130, 60, (60, 58, 54)))
    A.put("vertigine", cut("VERTIGINE", 740, 114, 104, WHITE))
    A.put("onix", cut("ONIX", 540, 126, 122, WHITE, spacing=22))
    A.put("trippa", cut("TRIPPA FALEGNAMI", 560, 100, 58, WHITE))
    board("negozi", "FIORI MANNELLA   ·   PARRUCCHIERE FORBICIOTTO", 760, 91, INK, WHITE, 28)
    board("tajana", "TAJANETTA SA", 720, 104, (232, 196, 56), INK, 78, INTER_BL)
    board("farmamanno", "FARMACIA MANNELLA", 600, 64, (44, 138, 84), WHITE, 42)
    board("arredi", "ARREDI & CUCINE BELLACASA", 700, 70, INK, WHITE, 40)
    board("pneumo", "AUTOPNEUMONIA", 760, 80, BLUE, (244, 214, 60), 62, INTER_BL)
    A.put("ambrosia", cut("CENTRO AMBROSIA", 560, 84, 58, (52, 60, 74)))
    A.put("artisana", cut("ARTISANA", 560, 96, 84, (146, 60, 48)))
    A.put("unna", cut("UNNA", 360, 96, 92, RED))
    A.put("innosano", cut("INNOSANO", 520, 98, 80, BLUE))
    W, G = WHITE, (226, 228, 228)
    A.put("tot_galleria", stack(150, 490, [("GALLERIA", 25, W, (112, 62, 48), 1.6), ("PRODIGA", 22, (232, 108, 36), W, 1), ("PALESTRONA", 17, W, INK, 0.7), ("CONTABILINI", 17, W, BLUE, 0.7),
                                               ("DANZA MANNO", 17, W, RED, 0.7), ("LAVANDINO", 17, W, INK, 0.7), ("", 10, W, W, 2.2)], 4, W))
    A.put("tot_edil", stack(150, 460, [("EDILONE\nGROUP", 25, W, RED, 2.0), ("19", 60, RED, W, 1.6), ("TAJANETTA", 20, (232, 196, 56), INK, 0.9), ("ELLISSI19", 18, (92, 40, 34), W, 0.9), ("", 10, W, W, 1.4)], 4, W))
    A.put("tot_gomme", stack(140, 420, [("AUTO\nPNEUMONIA", 20, BLUE, (244, 214, 60), 1.4), ("MICHELONE", 19, (30, 60, 130), W, 1), ("PIRILLI", 24, W, RED, 1), ("CONTINENTINO", 16, (244, 160, 40), INK, 1),
                                            ("BRIGESTONE", 17, W, INK, 1)], 4, G))
    A.put("tot_violino", stack(140, 410, [("STABILE\nVIOLINISTA", 21, (120, 44, 40), W, 1.6), ("PRIMO PIANO", 15, W, INK, 0.7), ("PIANTERRENO", 15, W, INK, 0.7), ("", 10, W, W, 1.6)], 4, W))
    A.put("tot_trippa", stack(110, 560, [("TRIPPA", 24, (244, 206, 50), INK, 1.2), ("PORTE", 20, W, INK, 0.8), ("SCALE", 20, W, INK, 0.8), ("CUCINE", 20, W, INK, 0.8), ("", 10, W, W, 2.6)], 4, W))
    A.put("tot_ambrosia", stack(140, 470, [("CENTRO\nAMBROSIA", 23, INK, W, 1.7), ("ARTISANA", 19, W, (146, 60, 48), 0.8), ("NOTAIO PENNINO", 13, W, INK, 0.7), ("STUDIO DENTINI", 13, W, INK, 0.7), ("", 10, INK, INK, 1.4)], 4, G))
    A.put("tot_ditte", stack(300, 590, [("ubc", 44, W, (40, 120, 150), 1), ("MB SISTEMONI", 26, (226, 226, 190), (70, 110, 60), 0.9), ("BIPSINA", 34, W, INK, 0.9), ("BESTIAL COMPUTING", 24, W, BLUE, 1),
                                            ("BANCA ADESSINO", 27, (236, 226, 232), (150, 40, 110), 0.9), ("purissimis", 38, W, INK, 1), ("BOUIGHES", 32, W, (226, 90, 40), 1.1), ("MISTER MINUTO", 28, (40, 48, 96), W, 0.9)], 6, (120, 126, 128)))
    im = Image.new("RGBA", (190, 190), (0, 0, 0, 0))
    k = ImageDraw.Draw(im)
    k.ellipse([2, 2, 187, 187], fill=(60, 66, 72, 255), outline=(230, 232, 232, 255), width=8)
    k.text((95, 80), "INSIEMINA", font=cz.font(INTER_B, 27), fill=(240, 240, 236), anchor="mm")
    k.text((95, 116), "Suglione", font=cz.font(INTER_B, 22), fill=(206, 176, 120), anchor="mm")
    A.put("tot_tondo", im)


def textures():
    rng = np.random.default_rng(1597)
    A = airolo.Pictures()
    airolo.finestre(A, rng)
    windows(A, rng)
    signs(A)
    A.put("comunale", cz.testo("CASA COMUNALE", 620, 74, (222, 222, 214, 255), (70, 68, 64, 255), 52, SERIF))
    A.put("bat_fin", biasca.leaded(120, 220, rng, ((58, 62, 66), (74, 80, 82)), 26))
    A.put("oculo_m", biasca.leaded(120, 120, rng, ((62, 70, 88), (110, 92, 70)), 24))
    A.put("porta_n", panel_door(200, 360, (84, 60, 46)))
    A, k = airolo.pack(A)
    print(f"manno: pictures at {k:.2f} of their size", flush=True)
    f = gk.files_of(A, rng)
    f["beton"], f["mattoni"], f["doghe"] = ap.beton(rng), mattoni(rng), doghe(rng)
    return f, A


def buildings():
    import manno_cantonale
    import manno_paese
    import manno_strada
    return [*manno_cantonale.CASE, *manno_paese.CASE, *manno_strada.CASE]


def _replace(path, text):
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(path + ".tmp", path)


HEIGHTS = {"cypress_tree": 5.0, "tree_oak_sml_a": 8.58}       # m, a tree of the kind at scale 1


def green(root, B):
    """The level's plants go from the walls and the totems; the column and the olive tree come onto the roundabouts."""
    import manno_strada as ms
    lvl = os.path.join(root, "levels", LEVEL_NAME)
    walls = unary_union([translate(Polygon(q.P).buffer(0.6), *MANNO.origin) for q in (b() for b in B if b.N is not None)])
    things = unary_union([Polygon([(x - 1, y - 1), (x + 1, y - 1), (x + 1, y + 1), (x - 1, y + 1)]) for x, y in
                         [t[:2] for t in ms.TOTEMS.values()] + ms.FOUNTAINS + [f[:2] for f in ms.FLAGS]])
    all_ = walls.union(things)
    gone = 0
    for f in glob.glob(os.path.join(lvl, "forest", "*.forest4.json")):
        if not os.path.basename(f).startswith(("edge_", "fluffy", "generi", "skin_", "tree_", "holm", "cypress")):
            continue
        with open(f, encoding="utf-8") as h:
            L = [x for x in h.read().splitlines() if x.strip()]
        P = np.array([json.loads(x)["pos"] for x in L], float).reshape(-1, 3)
        bad = contains_xy(all_, P[:, 0], P[:, 1])
        if bad.any():
            gone += int(bad.sum())
            _replace(f, "".join(x + "\n" for x, b in zip(L, bad) if not b))
    g, rng, new = Ground(root, f"levels/{LEVEL_NAME}"), np.random.default_rng(1830), 0
    for x, y, h, t in ms.TREES:
        f = os.path.join(lvl, "forest", f"{t}.forest4.json")
        if not os.path.isfile(f):                                 # a kind the level does not have: no tree
            continue
        with open(f, encoding="utf-8") as q:
            old = q.read()
        row = {"ctxid": 1, "pos": [x, y, round(float(g(x, y)) - 0.05, 3)], "rotationMatrix": bng.rot_local_x_to(rng.uniform(0, 2 * np.pi)), "scale": round(h / HEIGHTS[t], 4), "type": t}
        _replace(f, old.rstrip("\n") + "\n" + json.dumps(row, separators=(",", ":")) + "\n")
        new += 1
    print(f"manno: {gone} plants out of the walls, {new} trees on the roundabouts", flush=True)


def manno_step(root, report=None):
    """report: a json file for what was done."""
    if not any(zone_steps.here(*b, r=zone_steps.NEAR) for b in zone_steps.PLACES[GROUP]) or os.path.isdir(os.path.join(root, "levels", LEVEL_NAME, "art", "shapes", GROUP)):
        print("manno: not in this level, or there already: nothing done", flush=True)
        return None
    B = buildings()
    MANNO.made.update(b.N for b in B if b.N is not None)
    r = ck.run_step(GROUP, B, textures, root, report, origin_z=310.0, near=90.0, mats=materials)
    green(root, B)
    return r


if __name__ == "__main__":
    manno_step(sys.argv[1])
