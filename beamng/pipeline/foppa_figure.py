"""The pictures of the step "foppa": signs, windows, flags. Everything is drawn here; the names are parodies."""
import cadenazzo_kit as cz
import case_kit as ck
import salvatore_figure as sf
from case_kit import INTER_B, SERIF
from facciate import panel_door
from PIL import Image, ImageDraw

RED, YELLOW, WHITE, BLACK = (196, 52, 40), (244, 176, 30), (246, 244, 236), (24, 24, 26)


def minimo(A, rng):
    sf.minimo(A, rng)


def guidepost(rows, w=330, h=60, left=False):
    """A yellow arm of the Swiss footpaths."""
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    P = [(0, 0), (w - 26, 0), (w - 1, h // 2), (w - 26, h - 1), (0, h - 1)]
    d.polygon([(w - 1 - x, y) for x, y in P] if left else P, fill=YELLOW)
    x0 = 34 if left else 10
    for i, (a, b) in enumerate(rows):
        y = h * (i + 0.5) / len(rows)
        d.text((x0, y), a, font=ck.font(INTER_B, 17), fill=BLACK, anchor="lm")
        d.text((x0 + 280, y), b, font=ck.font(INTER_B, 15), fill=BLACK, anchor="rm")
    return im


def church_board(w=360, h=250):
    """The board on the fence: the arch of the walkway against the sky, drawn."""
    im = Image.new("RGBA", (w, h), (96, 146, 190, 255))
    d = ImageDraw.Draw(im)
    d.polygon([(0, 120), (70, 84), (130, 108), (220, 70), (300, 104), (w, 84), (w, h), (0, h)], fill=(70, 104, 132))
    d.rectangle([0, 170, w, h], fill=(108, 132, 74))
    d.polygon([(0, 60), (w, 96), (w, 200), (0, 200)], fill=(176, 122, 92))
    d.pieslice([70, 104, 290, 330], 180, 360, fill=(120, 160, 190))
    d.polygon([(130, 200), (180, 140), (236, 200)], fill=(126, 88, 72))
    d.rectangle([0, 200, w, h], fill=(38, 116, 66))
    d.text((w // 2, 225), "Chiesa di Mario Botta · 1996", font=ck.font(INTER_B, 19), fill=WHITE, anchor="mm")
    return im


def info_board(w=170, h=230):
    im = Image.new("RGBA", (w, h), (226, 232, 214, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, w, 34], fill=(60, 96, 74))
    d.text((w // 2, 17), "MONTE TAMARRO", font=ck.font(INTER_B, 17), fill=WHITE, anchor="mm")
    d.polygon([(24, 60), (146, 48), (140, 150), (30, 160)], fill=(150, 186, 120))
    d.line([(34, 150), (70, 110), (96, 120), (134, 62)], fill=(180, 60, 50), width=4)
    for y in range(172, 224, 10):
        d.line([(16, y), (150 - y % 30, y)], fill=(90, 92, 90), width=2)
    return im


def case(A, rng):
    sf.minimo(A, rng)
    A.put("insegna", cz.testo("RISTORANTE ALPE FUFFA", 900, 120, (*RED, 255), (*WHITE, 255), 62, INTER_B))
    A.put("tamarro", cz.testo("MONTE TAMARRO  ·  Alpe Fuffa 1530 m", 900, 90, (74, 62, 56, 255), (*WHITE, 255), 44, INTER_B))
    A.put("fin", sf.glazed(100, 120, rng, frame=(228, 228, 224)))
    A.put("fin_larga", cz.finestra(190, 120, rng, frame=(226, 226, 222), leaves=3, curtain=0.2))
    A.put("vetrina", cz.finestra(220, 250, rng, frame=(66, 68, 70), leaves=3, trans=0.22, curtain=0.0))
    A.put("fin_bassa", cz.finestra(110, 50, rng, frame=(60, 62, 64), leaves=2))
    im = Image.new("RGBA", (120, 110), (74, 48, 42, 255))                # closed brown shutters
    d = ImageDraw.Draw(im)
    for x in (2, 61):
        d.rectangle([x, 2, x + 56, 107], outline=(50, 32, 28), width=3)
        for y in range(12, 102, 8):
            d.line([(x + 6, y), (x + 50, y)], fill=(52, 34, 30), width=2)
    A.put("scuri", im)
    A.put("porta", panel_door(110, 230, (62, 52, 46), leaves=1))
    A.put("porta_vetro", cz.finestra(220, 230, rng, frame=(170, 174, 176), leaves=2, trans=0.0, curtain=0.0))
    im = Image.new("RGBA", (420, 170), (120, 46, 34, 255))               # the counter of the bar
    d = ImageDraw.Draw(im)
    d.rectangle([12, 14, 408, 118], fill=(56, 40, 32))
    for i in range(26):
        x = 20 + i * 15
        c = tuple(int(v) for v in rng.integers(90, 230, 3))
        d.rectangle([x, 62 - int(rng.integers(0, 22)), x + 9, 84], fill=c)
    d.rectangle([12, 84, 408, 90], fill=(150, 104, 70))
    for x in (142, 278):
        d.rectangle([x - 4, 14, x + 4, 118], fill=(150, 62, 44))
    d.rectangle([0, 118, 420, 130], fill=(186, 122, 82))
    for x in range(0, 420, 28):
        d.line([(x, 130), (x, 170)], fill=(92, 34, 26), width=3)
    A.put("banco", im)
    im = Image.new("RGBA", (240, 150), (54, 40, 34, 255))                # the board with the dishes
    d = ImageDraw.Draw(im)
    d.text((120, 22), "Oggi", font=ck.font(SERIF, 26), fill=WHITE, anchor="mm")
    for i, t in enumerate(("Polenta e brasato", "Pizzoccheri tamarri", "Gazosa al limone", "Torta di pane")):
        d.text((120, 54 + 24 * i), t, font=ck.font(SERIF, 19), fill=(232, 226, 200), anchor="mm")
    A.put("lavagna", im)
    A.put("chiesa", church_board())
    A.put("pannello", info_board())
    A.put("via_a", guidepost((("Capanna Tamaro", "1 h 10"), ("Monte Tamaro", "1 h 50"), ("Monte Lema", "4 h 50")), h=74))
    A.put("via_b", guidepost((("Piano di Mora", "1 h"), ("Rivera", "2 h 30")), h=52, left=True))
    A.put("via_c", guidepost((("Alpe di Neggia", "2 h 40"), ("Indemini", "4 h 30")), h=52))
    W, R, B = (240, 240, 238), (198, 30, 42), (26, 52, 128)
    im = Image.new("RGBA", (110, 110), R)
    d = ImageDraw.Draw(im)
    d.rectangle([44, 20, 66, 90], fill=W)
    d.rectangle([20, 44, 90, 66], fill=W)
    A.put("f_ch", im)
    im = Image.new("RGBA", (120, 90), R)
    ImageDraw.Draw(im).rectangle([0, 45, 120, 90], fill=B)
    A.put("f_ti", im)
    im = Image.new("RGBA", (128, 128), (0, 0, 0, 0))                     # the safety net under the ropes
    d = ImageDraw.Draw(im)
    for k in range(0, 129, 16):
        d.line([(k, 0), (k, 128)], fill=(120, 122, 122), width=2)
        d.line([(0, k), (128, k)], fill=(120, 122, 122), width=2)
    A.put("rete", im)
