"""Via Zurigo at Lugano by hand (2026-12-30, michi: "Puoi modellare manualmente la via zurigo? fino al tunnel compreso"), FINISH step "via_zurigo", zone
ti_1_0; nothing elsewhere, nothing on a level that has it. 82 houses from Corso Elvezia along Via Zurigo and the lower Via San Gottardo to the crossing
before the railway tunnel (via_zurigo_case.py) and what stands beside the lanes: railings, fences, lamps, boards, the gantry (via_zurigo_strada.py). Three
groups along the road, so that the game draws only the part in view. The tunnel has a step of its own (via_zurigo_tunnel.py)."""
import os
import sys

import airolo
import airolo_portale as ap
import case_kit as ck
import gottardo_kit as gk
import manno
import muralto
import numpy as np
import stazioni_kit as sk
import via_zurigo_case as zc
import via_zurigo_strada as zs
import zone_steps
from case_kit import INTER_B, INTER_BL, SERIF
from config import LEVEL_NAME
from manno import cut, shutter
from manno_kit import doghe, mattoni
from manno_kit import materials as manno_materials
from PIL import Image, ImageDraw
from via_zurigo_kit import ZURIGO

cz = airolo.cz
GROUP = "via_zurigo"
WHITE, INK, RED, BLUE = (240, 240, 236), (40, 42, 46), (206, 36, 44), (30, 78, 160)
# the groups: the houses by the number of the survey, which goes along the road from Corso Elvezia to the tunnel
PARTS = {"via_zurigo": lambda n: n <= 45, "via_zurigo_mezzo": lambda n: 45 < n <= 83, "via_zurigo_sud": lambda n: n > 83}


def clothes(d, size, rng):
    """Dummies in a lit window."""
    w, h = size
    d.rectangle([0, int(h * 0.88), w, h], fill=(176, 160, 134))
    for i in range(4):
        x, c = int(w * (0.14 + 0.24 * i)), tuple(int(v) for v in rng.integers(60, 210, 3))
        d.ellipse([x - 7, h * 0.36, x + 7, h * 0.36 + 17], fill=(206, 190, 170))
        d.polygon([(x - 17, h * 0.45), (x + 17, h * 0.45), (x + 13, h * 0.68), (x - 13, h * 0.68)], fill=c)
        d.rectangle([x - 11, h * 0.68, x + 11, h * 0.88], fill=tuple(int(v * 0.6) for v in c))


def windows(A, rng):
    brown, grey, white, black = (92, 66, 52), (120, 128, 136), (228, 230, 228), (34, 36, 40)
    A.put("fin_a", cz.finestra(190, 160, rng, frame=white, leaves=2, blind=0.5, blind_col=(196, 66, 66)))
    A.put("fin_a2", cz.finestra(190, 160, rng, frame=white, leaves=2, blind=0.9, blind_col=(200, 72, 70)))
    A.put("fin_m", cz.finestra(130, 170, rng, frame=brown, leaves=2, curtain=0.2))
    A.put("fin_m2", cz.finestra(130, 170, rng, frame=brown, leaves=2, blind=0.45, blind_col=(196, 178, 150)))
    A.put("vet_r", cz.vetrina(300, 260, rng, frame=(150, 44, 46), panes=3, posters=(((0.05, 0.7, 0.62, 0.98), (120, 60, 44)),)))
    A.put("vet_blu", cz.vetrina(300, 260, rng, frame=(48, 72, 128), panes=2, trans=0.24))
    A.put("blu", ck.curtain_cell(200, 270, rng, frame=(64, 84, 112), mull=1, trans=0.62, base=(38, 74, 122), sky=70))
    A.put("blu_b", ck.curtain_cell(200, 270, rng, frame=(64, 84, 112), mull=1, trans=0.62, base=(28, 58, 102), sky=48))
    A.put("vetro_s", ck.curtain_cell(230, 210, rng, frame=black, mull=2, base=(36, 48, 58), sky=62))
    A.put("vetro_s2", ck.curtain_cell(230, 210, rng, frame=black, mull=2, base=(48, 60, 68), sky=40))
    A.put("scura", ck.curtain_cell(230, 170, rng, frame=black, mull=2, base=(26, 32, 40), sky=46))
    A.put("scura_b", cz.finestra(230, 170, rng, frame=black, leaves=2, blind=0.5, blind_col=(150, 152, 150), base=(26, 32, 40), sky=36))
    A.put("scuro", muralto.sk_louvre((82, 78, 58), 110, 200))
    for k, c, sky in (("ambra", (206, 116, 34), 46), ("ambra_b", (178, 86, 24), 60), ("verde", (44, 82, 66), 50), ("verde_b", (30, 58, 50), 66)):
        A.put(k, ck.curtain_cell(170, 160, rng, frame=(26, 27, 30), mull=1, base=c, sky=sky))
    A.put("ambra_v", cz.vetrina(300, 260, rng, frame=(26, 27, 30), panes=3, base=(70, 60, 44)))
    A.put("neg_a", cz.vetrina(300, 260, rng, frame=(222, 222, 216), panes=2, base=(112, 100, 82), sky=24, inside=clothes, posters=(((0.56, 0.12, 0.92, 0.5), (190, 60, 70)),)))
    A.put("neg_b", cz.vetrina(300, 260, rng, frame=(96, 62, 42), panes=3, trans=0.22, base=(136, 104, 66), sky=18))
    A.put("neg_c", cz.vetrina(300, 260, rng, frame=(150, 156, 160), panes=2, base=(118, 132, 140), sky=34, inside=ck.shop_inside, posters=(((0.06, 0.62, 0.44, 0.96), (48, 124, 90)),)))
    A.put("neg_d", cz.vetrina(300, 260, rng, frame=(40, 44, 52), panes=1, trans=0.2, base=(86, 92, 98), sky=40, posters=(((0.08, 0.3, 0.4, 0.9), (236, 190, 60)), ((0.6, 0.3, 0.92, 0.9), (60, 100, 170)))))
    A.put("garage_g", shutter(260, 230, (222, 222, 216), 38))
    A.put("hall", cz.vetrina(420, 300, rng, frame=(196, 198, 198), panes=4, trans=0.3, base=(46, 56, 62)))
    im = ck.curtain_cell(280, 140, rng, frame=(150, 132, 104), mull=3, base=(40, 46, 54), sky=40)
    A.put("lunetta", im)
    im = Image.new("RGBA", (640, 200), (24, 25, 28, 255))         # the garage under number 17
    im.paste(cz.vetrina(632, 150, rng, frame=(30, 32, 36), panes=4), (4, 46))
    ImageDraw.Draw(im).text((320, 24), "MOUNIRRO", font=cz.font(INTER_BL, 34), fill=WHITE, anchor="mm")
    A.put("mounirro", im)
    im = Image.new("RGBA", (110, 200), (238, 238, 234, 255))      # the petrol pump
    k = ImageDraw.Draw(im)
    k.rectangle([0, 0, 110, 34], fill=(240, 130, 30))
    k.text((55, 17), "MIGROLO", font=cz.font(INTER_BL, 19), fill=WHITE, anchor="mm")
    k.rectangle([14, 48, 96, 92], fill=(40, 48, 44))
    for y, t in ((58, "88.88"), (80, "1.88")):
        k.text((90, y), t, font=cz.font(INTER_B, 17), fill=(170, 220, 150), anchor="rm")
    for i, c in enumerate(((60, 150, 80), (30, 80, 160), (40, 42, 46))):
        k.rounded_rectangle([12 + 30 * i, 108, 34 + 30 * i, 168], 5, fill=c)
    A.put("pompa", im)
    f = Image.new("RGBA", (400, 70), (0, 0, 0, 0))                # flowers along a balcony
    k = ImageDraw.Draw(f)
    for n, cols in ((900, ((52, 92, 44), (70, 112, 52), (40, 74, 38))), (260, ((206, 52, 70), (226, 96, 128), (236, 232, 226)))):
        for _ in range(n):
            x, y, r = rng.integers(5, 395), 18 + abs(rng.normal(0, 1)) * 20, rng.integers(3, 6)
            k.ellipse([x - r, y - r, x + r, y + r], fill=(*cols[rng.integers(3)], 255))
    A.put("fiori_b", f)
    A.put("railglass", sk.rail_glass())


def poster(w, h, bg, rows):
    im = Image.new("RGBA", (w, h), (*bg, 255))
    k = ImageDraw.Draw(im)
    for x, y, t, f, s, c in rows:
        k.text((w * x, h * y), t, font=cz.font(f, s), fill=c, anchor="mm")
    return im


def signs(A, rng):
    """Every name is a parody."""
    def board(n, t, w, h, bg, fg, s, fnt=INTER_B, **kw):
        A.put(n, cz.testo(t, w, h, (*bg, 255), (*fg, 255), s, fnt, **kw))
    board("tiziano", "TIZIANOTTO  parrucchieri", 560, 72, (238, 236, 228), INK, 38, SERIF)
    board("scarpiello", "SCARPIELLO  calzature", 440, 72, (112, 40, 40), WHITE, 32)
    A.put("sanitax", cut("sanitax", 300, 76, 62, (240, 240, 236)))
    A.put("fantasio", cut("FANTASIO", 460, 54, 50, WHITE, spacing=6))
    im = Image.new("RGBA", (420, 74), (252, 220, 30, 255))
    ImageDraw.Draw(im).text((210, 36), "RAIFFAISEN", font=cz.font(INTER_BL, 48), fill=INK, anchor="mm")
    A.put("raiffa", im)
    A.put("hitelo", cut("HOTEL ZURIGHETTO", 420, 70, 36, (236, 206, 120), SERIF))
    board("fusto", "FUSTO", 380, 74, (222, 34, 40), WHITE, 58, INTER_BL)
    A.put("estetica", cut("Estetica Bella", 240, 64, 34, (246, 244, 236), SERIF))
    A.put("scaramucca", cut("GARAGE SCARAMUCCIA", 520, 62, 40, (250, 214, 40)))
    A.put("febalkasa", cut("febalkasa", 330, 64, 58, WHITE))
    A.put("narchi", cut("NARCHI", 250, 66, 58, WHITE, INTER_BL))
    im = Image.new("RGBA", (200, 250), (244, 244, 242, 255))
    k = ImageDraw.Draw(im)
    k.text((100, 104), "ANN", font=cz.font(INTER_BL, 86), fill=(204, 40, 46), anchor="mm")
    k.text((100, 180), "assicurazioni", font=cz.font(INTER_B, 24), fill=INK, anchor="mm")
    A.put("ann", im)
    A.put("depositi", cut("DEPOSITI PER PRIVATI E AZIENDE", 900, 50, 40, (52, 40, 32)))
    im = Image.new("RGBA", (640, 242), (0, 0, 0, 0))
    k = ImageDraw.Draw(im)
    k.text((56, 118), "S", font=cz.font(INTER_BL, 210), fill=(222, 60, 120), anchor="mm")
    k.text((370, 74), "CASAFORTEZZA", font=cz.font(INTER_BL, 60), fill=WHITE, anchor="mm")
    k.text((370, 150), "self storage", font=cz.font(INTER_B, 54), fill=WHITE, anchor="mm")
    A.put("casafortezza", im)
    A.put("setola", cut("SETOLA", 400, 68, 64, (240, 232, 214), INTER_BL, spacing=16))
    A.put("hertzog", cut("Hertzog", 300, 76, 66, INK, INTER_BL))
    A.put("migrolo", cut("MIGROLO", 340, 50, 46, WHITE, INTER_BL))
    A.put("cart_a", poster(270, 190, (246, 196, 40), ((0.5, 0.3, "GROTTINO", INTER_BL, 46, INK), (0.5, 0.56, "polenta e brasato", INTER_B, 26, INK), (0.5, 0.82, "ogni giovedì", INTER_B, 24, (180, 40, 40)))))
    A.put("cart_b", poster(270, 190, (30, 96, 150), ((0.5, 0.32, "LIDINO", INTER_BL, 58, WHITE), (0.5, 0.62, "l'estate sul Ceresio", INTER_B, 23, (250, 226, 90)), (0.5, 0.84, "da maggio a settembre", INTER_B, 19, WHITE))))
    A.put("cart_c", poster(200, 220, (206, 46, 70), ((0.5, 0.28, "LUGANO", INTER_BL, 42, WHITE), (0.5, 0.5, "BALLA", INTER_BL, 50, (252, 220, 80)), (0.5, 0.76, "luglio in piazza", INTER_B, 21, WHITE))))
    A.put("cart_d", poster(270, 190, (238, 238, 234), ((0.5, 0.3, "Affittasi", INTER_BL, 50, (200, 40, 46)), (0.5, 0.6, "uffici e magazzini", INTER_B, 25, INK), (0.5, 0.82, "091 000 00 00", INTER_B, 24, INK))))
    board("affittasi", "AFFITTASI  uffici", 520, 90, (240, 240, 236), (196, 40, 46), 50)
    im = manno.stack(150, 420, [("Centro\nBettydue", 25, (238, 238, 234), INK, 1.4), ("palestra", 22, (40, 44, 50), WHITE, 0.8), ("pizzeria", 22, (196, 50, 46), WHITE, 0.8), ("farmacia", 22, (40, 140, 84), WHITE, 0.8), ("fiduciaria", 22, (46, 80, 140), WHITE, 0.8)])
    A.put("totem_b", im)
    im = manno.stack(150, 420, [("MIGROLO", 27, (240, 130, 30), WHITE, 1.0), ("95   1.82", 26, (30, 32, 34), (250, 214, 60), 0.8), ("98   1.93", 26, (30, 32, 34), (250, 214, 60), 0.8), ("D    1.96", 26, (30, 32, 34), (250, 214, 60), 0.8), ("SHOPPINO", 22, (240, 240, 236), INK, 0.8)])
    A.put("totem_m", im)
    # the road's own signs
    A.put("s_mil", cz.cartello_corsia(260, 260, [("t", "Milano"), ("t", "Chiasso")]))
    A.put("s_pon", cz.cartello_corsia(260, 260, [("t", "Ponte Tresa"), ("t", "Agno")]))
    im = cz.cartello_corsia(420, 300, [("t", "S. Gottardo"), ("t", "S. Bernardino"), ("t", "Bellinzona"), ("t", "Locarno")])
    A.put("s_got", im)
    im = Image.new("RGBA", (420, 60), (0, 130, 70, 255))
    k = ImageDraw.Draw(im)
    k.rectangle([3, 3, 416, 56], outline=WHITE, width=3)
    cz.freccia(k, 40, 30, 40, "su", WHITE)
    k.text((230, 30), "A2   LUGANO", font=cz.font(INTER_B, 36), fill=WHITE, anchor="mm")
    A.put("s_a2", im)
    A.put("s_var", cz.cartello_corsia(330, 240, [("t", "Varese"), ("t", "Ponte Tresa"), ("t", "Agno")]))
    A.put("s_bio", cz.cartello_corsia(330, 240, [("t", "Bioggio"), ("t", "Breganzona")]))
    for n, rows in (("s_park", (("Besso", "214"), ("Stazione", "88"))), ("s_park2", (("Autosilo Balestro", "307"), ("Motto", "52"), ("Central Parco", "118")))):
        im = Image.new("RGBA", (300, 60 * len(rows) + 10), (30, 78, 160, 255))
        k = ImageDraw.Draw(im)
        for i, (t, q) in enumerate(rows):
            y = 5 + 60 * i
            k.rectangle([6, y + 6, 46, y + 54], fill=WHITE)
            k.text((26, y + 30), "P", font=cz.font(INTER_BL, 38), fill=(30, 78, 160), anchor="mm")
            k.text((56, y + 30), t, font=cz.font(INTER_B, 21), fill=WHITE, anchor="lm")
            k.rectangle([232, y + 10, 292, y + 50], fill=(20, 22, 24))
            k.text((262, y + 30), q, font=cz.font(INTER_B, 26), fill=(250, 190, 60), anchor="mm")
        A.put(n, im)
    for n, t, c in (("f_mil", "Milano  Chiasso", (0, 80, 158)), ("f_var", "Varese  P. Tresa", (0, 80, 158)), ("f_staz", "Stazione", WHITE), ("f_osp", "Ospedale", WHITE)):
        im = Image.new("RGBA", (330, 62), (*c, 255))
        k = ImageDraw.Draw(im)
        ink = WHITE if c != WHITE else INK
        k.rounded_rectangle([3, 3, 326, 58], 8, outline=ink, width=3)
        k.text((150, 31), t, font=cz.font(INTER_B, 31), fill=ink, anchor="mm")
        cz.freccia(k, 298, 31, 36, "dx", ink)
        A.put(n, im)
    im = Image.new("RGBA", (120, 280), (30, 78, 160, 255))        # the digital totem of the bus stop
    k = ImageDraw.Draw(im)
    k.text((60, 40), "BUS", font=cz.font(INTER_BL, 40), fill=WHITE, anchor="mm")
    k.rectangle([10, 74, 110, 250], fill=(20, 22, 26))
    for i, t in enumerate(("4   3'", "5   7'", "6  12'")):
        k.text((60, 106 + 44 * i), t, font=cz.font(INTER_B, 26), fill=(250, 190, 60), anchor="mm")
    A.put("totem_bus", im)


def textures():
    rng = np.random.default_rng(6904)
    A = airolo.Pictures()
    airolo.finestre(A, rng)
    muralto.windows(A, rng)
    manno.windows(A, rng)
    for k in ("grata", "portone", "garage", "garage_b", "bandiera_ch", "bandiera_ti", "porta_n", "fin_p", "portafin", "fin_v", "fin_v2", "vet_v", "spec", "spec_b", "vetrata", "arco_g", "silo_buio", "grigliato",
              "anta_r", "lamelle", "tapp", "tapp_b", "vetro", "vetro_b", "vet_a", "arco_p", "port_y", "port_n"):
        A.pop(k)
    windows(A, rng)
    signs(A, rng)
    A, k = airolo.pack(A)
    print(f"{GROUP}: pictures at {k:.2f} of their size", flush=True)
    f = gk.files_of(A, rng)
    f["beton"], f["mattoni"], f["doghe"] = ap.beton(rng), mattoni(rng), doghe(rng)
    return f, A


def via_zurigo_step(root, report=None):
    """report: a json file for what was done."""
    if not any(zone_steps.here(*b, r=zone_steps.NEAR) for b in zone_steps.PLACES[GROUP]) or os.path.isdir(os.path.join(root, "levels", LEVEL_NAME, "art", "shapes", GROUP)):
        print(f"{GROUP}: not in this level, or there already: nothing done", flush=True)
        return None
    ZURIGO.made.update(b.N for b in zc.HOUSES)
    print(f"{GROUP}: the street's heights differ from the tables by up to {zs.measure(root):.2f} m", flush=True)
    r = None
    for g, mine in PARTS.items():
        B = [b for b in zc.HOUSES if mine(b.N)] + zs.STREET[g]
        r = ck.run_step(g, B, textures, root, report and report.replace(".json", f"_{g}.json"), origin_z=300.0, near=60.0, mats=manno_materials)
    B = [b() for b in zc.HOUSES]
    muralto.old_shops(root, B, ZURIGO, GROUP)
    muralto.green(root, B, ZURIGO, GROUP)
    return r


if __name__ == "__main__":
    via_zurigo_step(sys.argv[1])
