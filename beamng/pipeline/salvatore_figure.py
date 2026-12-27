"""The pictures of the step "san_salvatore": flags, the cars' sides and fronts, signs, windows. Everything is drawn here;
the names are parodies."""
import math

import cadenazzo_kit as cz
import case_kit as ck
import numpy as np
from case_kit import INTER_B, SERIF
from facciate import panel_door
from PIL import Image, ImageDraw

RED, YELLOW, GREEN = (206, 34, 32), (244, 178, 36), (22, 62, 48)
WHITE = (244, 244, 240)


def _im(w, h, bg):
    im = Image.new("RGBA", (w, h), (*bg, 255) if len(bg) == 3 else bg)
    return im, ImageDraw.Draw(im)


def flags(A):
    """Flags hanging from a staff, 90 x 120 px."""
    w, h = 120, 90
    R, W, B = (198, 30, 42), (240, 240, 238), (26, 52, 128)

    def bands(cols, up=True):
        im, d = _im(w, h, cols[0])
        for i, c in enumerate(cols):
            d.rectangle([0, h * i // len(cols), w, h * (i + 1) // len(cols)] if up else [w * i // len(cols), 0, w * (i + 1) // len(cols), h], fill=c)
        return im
    A.put("f_fr", bands((B, W, R), False))
    A.put("f_it", bands((((28, 130, 72)), W, R), False))
    A.put("f_ie", bands(((28, 140, 84), W, (236, 136, 44)), False))
    A.put("f_at", bands((R, W, R)))
    A.put("f_nl", bands((R, W, B)))
    A.put("f_ru", bands((W, B, R)))
    A.put("f_de", bands(((22, 22, 24), R, (240, 196, 40))))
    A.put("f_es", bands((R, (244, 196, 40), (244, 196, 40), R)))
    A.put("f_ti", bands((R, B)))
    im, d = _im(w, h, W)
    d.ellipse([w / 2 - 22, h / 2 - 22, w / 2 + 22, h / 2 + 22], fill=R)
    A.put("f_jp", im)
    im, d = _im(w, h, R)
    d.ellipse([w / 2 - 22, h / 2 - 22, w / 2 + 22, h / 2 + 22], fill=W)
    d.arc([w / 2 - 12, h / 2 - 13, w / 2 + 14, h / 2 + 13], 50, 310, fill=R, width=6)
    A.put("f_tn", im)
    im, d = _im(w, h, B)
    for a, b in (((0, 0), (w, h)), ((0, h), (w, 0))):
        d.line([a, b], fill=W, width=16)
        d.line([a, b], fill=R, width=6)
    d.rectangle([w / 2 - 12, 0, w / 2 + 12, h], fill=W)
    d.rectangle([0, h / 2 - 12, w, h / 2 + 12], fill=W)
    d.rectangle([w / 2 - 7, 0, w / 2 + 7, h], fill=R)
    d.rectangle([0, h / 2 - 7, w, h / 2 + 7], fill=R)
    A.put("f_gb", im)
    im, d = _im(w, h, W)
    for i in range(0, 13, 2):
        d.rectangle([0, h * i // 13, w, h * (i + 1) // 13], fill=R)
    d.rectangle([0, 0, 50, h * 7 // 13], fill=B)
    for y in range(6, 44, 8):
        for x in range(5, 48, 8):
            d.point([(x, y), (x + 1, y), (x, y + 1)], fill=W)
    A.put("f_us", im)
    im, d = _im(100, 120, R)
    d.rectangle([42, 26, 58, 94], fill=W)
    d.rectangle([16, 52, 84, 68], fill=W)
    A.put("f_ch", im)
    im, d = _im(100, 120, (30, 104, 62))                          # the commune's: made up, a yellow tree on green
    d.ellipse([28, 18, 72, 62], fill=(236, 204, 60))
    d.rectangle([46, 60, 54, 100], fill=(236, 204, 60))
    A.put("f_pd", im)
    im, d = _im(230, 230, (236, 226, 214))                        # the sun flag of the cantons
    c = 115
    for i in range(16):
        a = 2 * math.pi * i / 16
        P = [(c + r * math.cos(a + 0.12 * math.sin(r / 13.0)), c + r * math.sin(a + 0.12 * math.sin(r / 13.0))) for r in range(30, 96, 6)]
        d.line(P, fill=(196, 40, 48), width=11 if i % 2 else 7)
    d.ellipse([c - 34, c - 34, c + 34, c + 34], fill=(204, 34, 44), outline=(236, 226, 214), width=4)
    d.rectangle([c - 6, c - 22, c + 6, c + 22], fill=WHITE)
    d.rectangle([c - 22, c - 6, c + 22, c + 6], fill=WHITE)
    for i in range(6):
        for x, y in ((8 + 38 * i, 4), (8 + 38 * i, 200)):
            d.rectangle([x, y, x + 22, y + 24], fill=((206, 40, 44), (60, 128, 112), (222, 190, 70))[i % 3])
    A.put("f_sole", im)


def side(w=1500, h=270, slope=0.24, doors=7):
    """One side of the car, its lower end to the left; the picture is sheared along the slope afterwards."""
    im, d = _im(w, h, RED)
    px = w / 13.9
    x0, x1 = 0.045 * w, 0.975 * w
    n = doors
    c = (x1 - x0) / n
    drop = slope * (c / px) * (h / 2.43)               # how far a level line falls behind the sheared picture in one door
    d.rectangle([0, 0, w, int(h * 0.07)], fill=(214, 44, 38))
    for i in range(n):
        a, b = x0 + i * c, x0 + (i + 1) * c
        yb = h * 0.60
        d.polygon([(a, h * 0.085), (b, h * 0.085), (b, yb + drop), (a, yb)], fill=(34, 38, 44))
        for q0, q1 in ((0.06, 0.40), (0.45, 0.70), (0.72, 0.95)):
            p, r = a + c * q0, a + c * q1
            y = lambda x: yb - 8 + drop * (x - a) / c
            d.polygon([(p, h * 0.13), (r, h * 0.13), (r, y(r)), (p, y(p))], fill=(74, 86, 94))
            m = (p + r) / 2
            d.polygon([(p + 6, y(p) - 6), (m, y(m) - 6), (r - 4, h * 0.16), (m + 4, h * 0.16)], fill=(104, 118, 126))
        d.line([(b, h * 0.085), (b, h * 0.97)], fill=(134, 18, 20), width=3)
        d.line([(a + c * 0.43, h * 0.085), (a + c * 0.43, h * 0.93)], fill=(120, 18, 20), width=2)
    y = h * 0.965
    d.rectangle([0, y, w, h], fill=(70, 26, 26))
    return im


def front(w=300, h=330, text="www.montesansalvadore.ch", up=False):
    """The face of a car: the big window, the mountain before the rising sun, a bunch of camellias. up: the plain upper end."""
    im, d = _im(w, h, RED)
    s = 14
    while ck.font(SERIF, s + 1).getlength(text) < w - 40:
        s += 1
    if up:
        d.text((w / 2, 17), text, font=ck.font(SERIF, s), fill=YELLOW, anchor="mm")
        d.rectangle([22, 40, w - 22, 210], fill=(66, 78, 88), outline=(26, 28, 32), width=6)
        d.rectangle([w / 2 - 3, 40, w / 2 + 3, 210], fill=(26, 28, 32))
        return im
    y = 222
    c = (w * 0.56, y + 16)
    for i in range(24):                                           # the rays of the sun, then the window over them
        a = math.pi * 2 * i / 24
        e = (c[0] + 300 * math.cos(a), c[1] + 300 * math.sin(a))
        t = (-math.sin(a) * 7, math.cos(a) * 7)
        d.polygon([c, (e[0] + t[0], e[1] + t[1]), (e[0] - t[0], e[1] - t[1])], fill=YELLOW)
    d.ellipse([c[0] - 24, c[1] - 16, c[0] + 24, c[1] + 26], fill=(252, 220, 70))
    d.rectangle([0, 0, w, 214], fill=RED)
    d.text((w / 2, 17), text, font=ck.font(SERIF, s), fill=YELLOW, anchor="mm")
    d.rounded_rectangle([12, 32, w - 12, 214], 8, fill=(30, 34, 40))
    for x0, x1 in ((20, w / 2 - 3), (w / 2 + 3, w - 20)):
        d.rectangle([x0, 38, x1, 66], fill=(176, 198, 222))
    d.rectangle([20, 72, w - 20, 196], fill=(58, 56, 60))
    for x in range(34, w - 30, 44):                               # seats and a rail seen through the glass
        d.rectangle([x, 128, x + 26, 194], fill=(112, 40, 40))
    d.polygon([(40, 194), (96, 194), (150, 74), (94, 74)], fill=(88, 92, 98))
    d.line([(20, 112), (w - 20, 112)], fill=(196, 198, 198), width=4)
    d.polygon([(w * 0.3, h - 26), (w * 0.52, y + 14), (w * 0.62, y + 10), (w * 0.72, y + 44), (w * 0.82, h - 26)], fill=GREEN)
    f = ck.font(INTER_B, 19)
    d.text((w * 0.55, h - 56), "monte", font=f, fill=YELLOW, anchor="mm")
    d.text((w * 0.55, h - 38), "s.salvadore", font=f, fill=YELLOW, anchor="mm")
    for dx, dy in ((0, 0), (14, -6), (26, 2), (8, 12), (22, 14), (34, 10)):
        q = (w * 0.8 + dx, y + 14 + dy)
        d.ellipse([q[0] - 9, q[1] - 9, q[0] + 9, q[1] + 9], fill=(238, 130, 160), outline=(250, 190, 208))
    d.polygon([(w * 0.8 + 6, y + 36), (w * 0.8 + 16, y + 60), (w * 0.8 + 26, y + 36)], fill=(60, 120, 60))
    d.rectangle([0, h - 20, w, h], fill=(176, 28, 28))
    return im


def glazed(w, h, rng, frame=(236, 236, 232), curtain=(206, 214, 224)):
    """A window with white frames and drawn-back curtains."""
    im = cz.finestra(w, h, rng, frame=frame, leaves=2, base=(38, 44, 52), sky=40)
    d = ImageDraw.Draw(im)
    for q in (0, 1):
        x0 = 6 + q * (w // 2)
        x1 = x0 + w // 2 - 12
        d.polygon([(x0, 6), (x1, 6), (x0 if not q else x1, h * 0.86)], fill=curtain)
    d.rectangle([w // 2 - 4, 0, w // 2 + 4, h], fill=frame)
    return im


def tall(w, h, rng):
    return cz.finestra(w, h, rng, frame=(238, 238, 234), leaves=2, trans=0.3, base=(44, 52, 60), sky=56, curtain=0.12)


def poster(rng, kind, w=300, h=195):
    im, d = _im(w, h, ((92, 150, 190), (206, 60, 44), (238, 220, 170))[kind])
    if kind == 0:                                                 # the lake from above
        d.rectangle([0, h * 0.5, w, h], fill=(38, 84, 128))
        for i, c in enumerate(((96, 122, 140), (62, 96, 84), (40, 74, 52))):
            x = np.arange(0, w + 6, 6)
            y = h * (0.28 + 0.16 * i) + h * 0.12 * np.sin(x / (34.0 - 6 * i) + i * 2)
            d.polygon([(0, h * (0.5 + 0.12 * i)), *zip(x.tolist(), y.tolist()), (w, h * (0.5 + 0.12 * i))], fill=c)
        d.text((w / 2, h - 18), "360° DAL SALVADORE", font=ck.font(INTER_B, 22), fill=WHITE, anchor="mm")
    elif kind == 1:
        d.polygon([(40, h), (150, 40), (250, h)], fill=GREEN)
        d.ellipse([188, 24, 246, 82], fill=YELLOW)
        d.text((w / 2, h - 20), "DAL 1890", font=ck.font(SERIF, 28), fill=WHITE, anchor="mm")
    else:
        d.rectangle([12, 12, w - 12, 44], fill=(170, 40, 40))
        d.text((w / 2, 28), "ORARIO", font=ck.font(INTER_B, 22), fill=WHITE, anchor="mm")
        for y in range(56, h - 10, 9):
            d.line([(20, y), (20 + int(rng.integers(150, 250)), y)], fill=(80, 80, 84), width=3)
    d.rectangle([0, 0, w - 1, h - 1], outline=(230, 230, 226), width=5)
    return im


def round_sign(n=300):
    """The disc with the sun over the mountain."""
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([2, 2, n - 3, n - 3], fill=(250, 214, 60, 255))
    c = (n * 0.5, n * 0.42)
    for i in range(20):
        a = 2 * math.pi * i / 20
        e = (c[0] + n * math.cos(a), c[1] + n * math.sin(a))
        t = (-math.sin(a) * n * 0.05, math.cos(a) * n * 0.05)
        d.polygon([c, (e[0] + t[0], e[1] + t[1]), (e[0] - t[0], e[1] - t[1])], fill=(226, 86, 34, 255))
    d.polygon([(n * 0.08, n * 0.82), (n * 0.42, n * 0.36), (n * 0.52, n * 0.32), (n * 0.62, n * 0.5), (n * 0.94, n * 0.82)], fill=(24, 74, 54, 255))
    m = Image.new("L", (n, n), 0)
    ImageDraw.Draw(m).ellipse([2, 2, n - 3, n - 3], fill=255)
    im.putalpha(m)
    d = ImageDraw.Draw(im)
    d.rectangle([n * 0.14, n * 0.8, n * 0.86, n * 0.85], fill=(250, 250, 246, 255))
    d.ellipse([2, 2, n - 3, n - 3], outline=(250, 250, 246, 255), width=8)
    return im


def cars(A, rng):
    A.put("fianco", side())
    A.put("fronte", front())
    A.put("retro", front(up=True))


def basso(A, rng):
    no = (0, 0, 0, 0)
    cars(A, rng)
    flags(A)
    A.put("nome", cz.testo("Funicolare San Salvadore", 760, 64, no, (44, 34, 32, 255), 56, SERIF))
    im, d = _im(120, 120, WHITE)
    d.text((60, 18), "MENU", font=ck.font(SERIF, 20), fill=(40, 40, 44), anchor="mm")
    for y in range(36, 112, 8):
        d.line([(14, y), (106, y)], fill=(120, 120, 124), width=2)
    A.put("menu", im)
    im, d = _im(130, 160, (190, 190, 186))
    for y in range(12, 110, 10):
        d.line([(12, y), (118, y)], fill=(70, 72, 76), width=3)
    d.rectangle([6, 118, 124, 154], fill=(30, 104, 62))
    d.text((65, 136), "San Salvadore", font=ck.font(INTER_B, 15), fill=(248, 224, 60), anchor="mm")
    A.put("targa", im)
    A.put("fin_piano", tall(110, 195, rng))
    A.put("fin_tende", glazed(90, 130, rng))
    A.put("fin_doppia", cz.finestra(110, 100, rng, frame=(70, 44, 36), leaves=2, curtain=0.2))
    A.put("fin_blu", cz.finestra(150, 110, rng, frame=(206, 208, 208), leaves=2, blind=0.35, blind_col=(196, 194, 186)))
    im = panel_door(110, 280, (54, 40, 34), leaves=1)              # the open door: a dark hall, a lit fanlight
    d = ImageDraw.Draw(im)
    d.rectangle([8, 54, 102, 280], fill=(34, 30, 30))
    d.rectangle([24, 150, 60, 210], fill=(64, 58, 54))
    d.rectangle([8, 8, 102, 46], fill=(150, 156, 150))
    d.rectangle([28, 18, 82, 28], fill=(240, 240, 226))
    d.line([(55, 8), (55, 46)], fill=(96, 60, 44), width=4)
    A.put("porta", im)
    im, d = _im(120, 240, (178, 34, 40))
    for x in (0, 60):
        for y in range(14, 228, 9):
            d.line([(x + 8, y), (x + 52, y)], fill=(126, 22, 28), width=3)
        d.rectangle([x, 0, x + 59, 239], outline=(112, 18, 24), width=3)
    A.put("scuri", im)
    for i, k in enumerate("abc"):
        A.put(f"poster_{k}", poster(rng, i))
    im, d = _im(500, 128, WHITE)
    d.arc([18, 20, 150, 150], 200, 320, fill=(60, 96, 140), width=6)
    d.text((310, 34), "RISTORANTE VETTINA", font=ck.font(INTER_B, 30), fill=(50, 60, 74), anchor="mm")
    d.text((310, 66), "Aperto tutti i giorni · Täglich offen", font=ck.font(INTER_B, 16), fill=(50, 60, 74), anchor="mm")
    d.rectangle([0, 90, 500, 128], fill=(40, 92, 160))
    d.text((250, 109), "9h00 - 18h00", font=ck.font(INTER_B, 22), fill=WHITE, anchor="mm")
    A.put("vettina", im)
    A.put("tondo", round_sign())
    A.put("top", cz.testo("Cima di Lugano\ndal 1890", 260, 92, (*WHITE, 255), (150, 40, 34, 255), 32, SERIF))


def alto(A, rng):
    """Pazzallo and the summit without the church."""
    f = ck.font
    cars(A, rng)
    A.put("p_fin", glazed(95, 140, rng))
    A.put("p_grande", tall(100, 160, rng))
    A.put("p_persiana", cz.finestra(100, 160, rng, frame=(236, 234, 226), leaves=2, blind=0.72, blind_col=(222, 216, 200)))
    A.put("p_vetri", cz.finestra(150, 220, rng, frame=(240, 240, 236), leaves=2, trans=0.3))
    A.put("p_nastro", cz.finestra(170, 95, rng, frame=(170, 172, 170), leaves=3, blind=0.4, blind_col=(196, 196, 190)))
    A.put("p_porta3", cz.finestra(220, 250, rng, frame=(236, 234, 226), leaves=3, trans=0.0, curtain=0.2))
    A.put("p_porta", panel_door(120, 230, (96, 66, 48), leaves=1))
    A.put("p_scuro", panel_door(100, 210, (170, 34, 40), leaves=1))
    im, d = _im(210, 255, (34, 36, 38))                             # the open way into the hall
    d.rectangle([0, 200, 210, 255], fill=(92, 90, 84))
    d.rectangle([126, 70, 186, 150], fill=(206, 204, 190))
    d.rectangle([20, 86, 90, 96], fill=YELLOW)
    A.put("p_vano", im)
    A.put("p_nome", cz.testo("STAZIONE DI PAZZALLINO · cambio vettura", 640, 80, (*GREEN, 255), (244, 208, 70, 255), 30, INTER_B))
    im, d = _im(800, 74, (46, 52, 44))
    d.text((400, 22), "Grazie e arrivederci!  Danke, auf Wiedersehen!", font=f(SERIF, 26), fill=(240, 196, 60), anchor="mm")
    d.text((400, 54), "Merci et au revoir!  Thank you and goodbye!", font=f(SERIF, 22), fill=(240, 196, 60), anchor="mm")
    A.put("saluti", im)
    im, d = _im(150, 165, WHITE)
    d.rectangle([0, 0, 150, 26], fill=RED)
    d.text((75, 13), "ORARI", font=f(INTER_B, 17), fill=WHITE, anchor="mm")
    for y in range(38, 160, 12):
        d.line([(12, y), (138 - (y * 7) % 40, y)], fill=(90, 92, 96), width=2)
    A.put("avviso", im)
    A.put("vettina2", cz.testo("Ristorante Vettina", 520, 170, (0, 0, 0, 0), (52, 70, 96, 255), 58, SERIF))
    for k, t in (("a", "St.ne di Pazzallino   55 min"), ("b", "Carona   Morcote   3 h 35")):
        A.put(f"cart_{k}", cz.testo(t, 210, 42, (244, 180, 30, 255), (24, 24, 24, 255), 14, INTER_B))


def chiesa(A, rng):
    """The church of the summit and the view point."""
    A.put("ch_porta", panel_door(150, 290, (92, 62, 42), leaves=2))
    im = cz.finestra(85, 210, rng, frame=(92, 88, 80), leaves=1, base=(44, 48, 54), sky=30)
    d = ImageDraw.Draw(im)
    for y in range(12, 210, 18):
        d.line([(4, y), (81, y)], fill=(96, 92, 84), width=2)
    for x in range(14, 84, 14):
        d.line([(x, 4), (x, 206)], fill=(96, 92, 84), width=2)
    A.put("ch_fin", im)
    A.put("ch_fin2", cz.finestra(100, 170, rng, frame=(216, 212, 200), leaves=2, trans=0.2))
    im, d = _im(330, 90, (64, 120, 176))                            # the chain of peaks with their names
    x = np.arange(0, 331, 6)
    for k, (c, y0, h) in enumerate((((150, 176, 200), 44, 16), ((70, 104, 96), 58, 12))):
        y = y0 - h * np.abs(np.sin(x * 0.031 * (k + 1) + k)) - rng.uniform(0, 5, len(x))
        d.polygon([(0, 90), *zip(x.tolist(), y.tolist()), (330, 90)], fill=c)
    for i in range(9):
        d.line([(20 + i * 36, 10), (44 + i * 34, 16)], fill=WHITE, width=2)
    d.rectangle([0, 74, 330, 90], fill=(30, 60, 100))
    d.text((165, 82), "Monte San Salvadore 912 m", font=ck.font(INTER_B, 12), fill=WHITE, anchor="mm")
    A.put("cime", im)


__all__ = ["alto", "chiesa", "basso", "cars", "flags", "poster", "glazed", "tall", "round_sign"]


def minimo(A, rng):
    """A group without pictures of its own."""
    A.put("bianco", Image.new("RGBA", (16, 16), (255, 255, 255, 255)))
