"""The pictures of the step "paradiso": glass, windows, shop fronts, signs. Everything is drawn here; the names are parodies."""
import cadenazzo_kit as cz
import case_kit as ck
import numpy as np
import stazioni_kit as sk
from case_kit import INTER_B, SERIF
from facciate import panel_door
from PIL import Image, ImageDraw

NO = (0, 0, 0, 0)
WHITE = (246, 246, 242)


def pane(w, h, rng, base, frame, cols=2, blind=0.0, blind_col=(214, 218, 212), rail=0.0):
    """Coloured facade glass: a soft sky in the upper part, thin mullions, now and then a blind behind it."""
    y = np.linspace(0, 1, h)[:, None, None]
    x = np.linspace(0, 1, w)[None, :, None]
    k = 1.22 - 0.42 * y + 0.10 * np.sin(3.0 * x + rng.uniform(0, 6)) * (1 - y)
    a = np.clip(np.array(base, float) * k + rng.normal(0, 1.5, (h, w, 1)), 0, 255).astype(np.uint8)
    im = Image.fromarray(a).convert("RGBA")
    d = ImageDraw.Draw(im)
    if blind:
        c = tuple(int(0.55 * b + 0.45 * q) for b, q in zip(blind_col, base))
        i = int(rng.integers(cols))
        d.rectangle([w * i // cols, 0, w * (i + 1) // cols, int(h * blind)], fill=c)
    for i in range(cols + 1):
        q = min(w - 1, w * i // cols)
        d.line([(q, 0), (q, h)], fill=frame, width=5 if i in (0, cols) else 3)
    if rail:
        d.line([(0, h * rail), (w, h * rail)], fill=frame, width=3)
    d.rectangle([0, 0, w - 1, h - 1], outline=frame, width=3)
    return im


def vetro(A, rng):
    g, f = (84, 156, 148), (70, 112, 106)
    A.put("v_a", pane(230, 210, rng, g, f, 3))
    A.put("v_b", pane(230, 210, rng, (66, 128, 126), f, 3, 0.5))
    A.put("v_c", pane(230, 210, rng, (122, 194, 178), f, 3, 0.9))
    A.put("v_d", pane(230, 210, rng, (54, 104, 106), f, 3, 0.25))
    names = (("MANTECCA", (24, 24, 26)), ("GIOIELLI ORO&CO", (62, 40, 28)), ("BOTTIGA", (30, 64, 58)))
    for i, (t, c) in enumerate(names):
        im = cz.vetrina(330, 330, rng, frame=(196, 200, 198), panes=2)
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, 330, 44], fill=c)
        d.text((165, 22), t, font=ck.font(SERIF, 28), fill=WHITE, anchor="mm")
        A.put(f"v_neg{i + 1}", im)


def shops(A, rng):
    A.put("vetrina_a", cz.vetrina(230, 280, rng, frame=(232, 230, 222), panes=2))
    A.put("vetrina_b", cz.vetrina(230, 280, rng, frame=(222, 220, 212), panes=1))


def fila(A, rng):
    shops(A, rng)
    A.put("vetrina_c", cz.vetrina(260, 270, rng, frame=(70, 66, 62), panes=2))
    A.put("pers_v", sk.louvre(110, 200, (176, 184, 190)))
    A.put("pers_c", cz.finestra(130, 210, rng, frame=(236, 234, 226), leaves=2, blind=0.62, blind_col=(222, 214, 196)))
    A.put("fin_c", cz.finestra(130, 150, rng, frame=(238, 236, 230), leaves=2, curtain=0.16))
    A.put("fin_g", cz.finestra(130, 230, rng, frame=(240, 238, 230), leaves=2, trans=0.28, curtain=0.2))
    A.put("porta_f1", pane(230, 215, rng, (60, 78, 92), (232, 232, 228), 3, 0.4))
    A.put("porta_f2", pane(230, 215, rng, (72, 88, 98), (232, 232, 228), 3, 0.85))
    A.put("banca", cz.testo("USB", 420, 70, (34, 36, 40, 255), (214, 36, 40, 255), 64, INTER_B))
    A.put("pers_g", sk.louvre(110, 200, (198, 204, 208)))
    A.put("tetto_v", cz.testo("VIKTORINA", 640, 124, (238, 238, 234, 255), (150, 44, 52, 255), 104, SERIF))
    A.put("vittoria", cz.testo("HOTEL VIKTORINA AL LAGO", 1100, 66, NO, (120, 84, 30, 255), 54, SERIF))
    A.put("pizzeria", cz.testo("PIZZERIA AL PARADISINO", 900, 48, NO, (150, 40, 30, 255), 40, SERIF))
    im = Image.new("RGBA", (400, 40), (244, 226, 160, 255))
    d = ImageDraw.Draw(im)
    for x in range(0, 400, 40):
        d.rectangle([x, 0, x + 19, 40], fill=(250, 248, 240))
    A.put("righe", im)
    im = Image.new("RGBA", (170, 300), (24, 24, 30, 255))
    d = ImageDraw.Draw(im)
    d.ellipse([35, 30, 135, 130], outline=(236, 190, 60), width=8)
    d.text((85, 80), "P", font=ck.font(SERIF, 74), fill=(236, 190, 60), anchor="mm")
    for y, t, s in ((165, "PRIVÉE", 34), (205, "club · ballo", 20), (262, "aperto\nfino a tardi", 17)):
        d.multiline_text((85, y), t, font=ck.font(SERIF, s), fill=WHITE, anchor="mm", align="center")
    A.put("club", im)


def eden(A, rng):
    A.put("fin_v", cz.finestra(110, 175, rng, frame=(226, 222, 212), leaves=2, trans=0.0, curtain=0.18))
    A.put("pers_c", cz.finestra(110, 175, rng, frame=(226, 222, 212), leaves=2, blind=0.7, blind_col=(222, 208, 180)))
    A.put("porta_f1", pane(230, 215, rng, (58, 72, 82), (150, 112, 82), 2, 0.4, (232, 214, 184)))
    A.put("porta_f2", pane(230, 215, rng, (70, 80, 86), (150, 112, 82), 2, 0.9, (232, 214, 184)))
    A.put("porta_r", pane(230, 215, rng, (62, 78, 88), (112, 48, 42), 2, 0.5, (232, 206, 184)))
    A.put("porta_g", panel_door(130, 250, (92, 84, 74), leaves=2))
    im = cz.vetrina(260, 290, rng, frame=(112, 48, 42), panes=2)
    A.put("vetrina_r", im)
    A.put("edem_l", cz.testo("EDEM", 720, 140, NO, (150, 40, 36, 255), 132, SERIF, spacing=40))
    im = cz.testo("GRAND HOTEL EDEM", 800, 108, (112, 48, 42, 255), (240, 214, 170, 255), 62, SERIF)
    A.put("edem_t", im)
    A.put("bar", cz.testo("BAR PARADISINO", 640, 100, NO, (112, 48, 42, 255), 64, SERIF))


def nuovo(A, rng):
    for k, (b, share) in zip("abcd", (((52, 62, 68), 0.0), ((60, 70, 74), 0.45), ((56, 64, 68), 1.0), ((64, 74, 80), 0.7))):
        im = pane(230, 235, rng, b, (96, 84, 68), 2)
        d = ImageDraw.Draw(im)
        y1 = int(235 * share)
        if y1:
            d.rectangle([4, 4, 226, y1 - 4], fill=(150, 128, 98))
            for y in range(8, y1 - 4, 7):
                d.line([(4, y), (226, y)], fill=(118, 98, 74), width=2)
        A.put(f"lam_{k}", im)
    A.put("vetrina_n", cz.vetrina(260, 250, rng, frame=(62, 60, 58), panes=2))
    A.put("vetrina_c", cz.vetrina(260, 250, rng, frame=(62, 60, 58), panes=1, posters=(((0.1, 0.2, 0.42, 0.7), (206, 96, 50)),)))
    A.put("arrivo", cz.testo("RISTORANTE L'ARRIVINO", 1200, 40, NO, (40, 40, 42, 255), 38, INTER_B))


def riva(A, rng):
    shops(A, rng)
    A.put("chiosco", cz.testo("BAR AL PONTILINO", 460, 30, (142, 176, 148, 255), (246, 246, 240, 255), 24, INTER_B))
    A.put("sbarco", cz.testo("PARADISO", 520, 104, (28, 60, 110, 255), (246, 246, 242, 255), 78, INTER_B))
    w, h = 190, 510                                              # the plume: dense in the middle, torn at its rim, falling to the sides
    y, x = np.mgrid[0:h, 0:w]
    t = 1 - y / h
    r = np.abs(x / w - 0.5) * 2
    wide = 0.10 + 0.62 * (1 - t) * (0.35 + 0.65 * (1 - t)) + 0.16 * np.exp(-((t - 0.9) / 0.08) ** 2)
    a = np.clip(1.25 - r / wide, 0, 1) * (0.55 + 0.45 * rng.random((h, w))) > 0.42
    a &= t < 0.97 - 0.05 * rng.random((h, w))
    im = np.full((h, w, 4), 255, np.uint8)
    im[..., :3] = np.array([232, 241, 246]) - (18 * rng.random((h, w, 1))).astype(int)
    im[..., 3] = np.where(a, 255, 0)
    A.put("getto", Image.fromarray(im))


def stazione(A, rng):
    A.put("nome", cz.testo("Lugano-Paradiso", 700, 116, (24, 44, 104, 255), (250, 250, 250, 255), 76, INTER_B))
    A.put("ferrovia", cz.testo("SBR CIF FFZ", 520, 100, (206, 24, 32, 255), (250, 250, 250, 255), 68, INTER_B))
    im = Image.new("RGBA", (190, 270), (240, 240, 236, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 190, 38], fill=(250, 208, 20))
    d.text((95, 19), "Partenze", font=ck.font(INTER_B, 22), fill=(20, 20, 20), anchor="mm")
    for i in range(26):
        for x in (8, 52, 98, 144):
            d.line([(x, 48 + i * 8), (x + int(rng.integers(18, 38)), 48 + i * 8)], fill=(90, 90, 96), width=3)
    A.put("orario", im)
    A.put("poster", Image.fromarray(np.linspace((92, 150, 190), (30, 84, 70), 150).astype(np.uint8)[:, None].repeat(120, 1)).convert("RGBA"))
    im = Image.new("RGBA", (120, 280), (28, 48, 110, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([14, 40, 106, 110], fill=(120, 160, 196))
    d.rectangle([14, 124, 60, 170], fill=(40, 42, 46))
    d.rectangle([24, 200, 96, 236], fill=(18, 18, 20))
    d.text((60, 20), "Biglietti", font=ck.font(INTER_B, 20), fill=WHITE, anchor="mm")
    A.put("biglietti", im)
    A.put("clock", sk.clock_face(128))
    im = pane(110, 250, rng, (92, 126, 132), (120, 126, 130), 2)
    A.put("ascensore", im)


__all__ = ["vetro", "fila", "eden", "nuovo", "riva", "stazione"]
