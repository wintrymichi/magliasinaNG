"""Show windows of ten kinds of shop and three kiosks, drawn by code: Piazza Indipendenza and Piazza Castello at Lugano (michi, 2026-12-31: every shop
window there showed the same three dummies). Drawn at twice the size and made smaller, so that the edges are soft."""
import math

import case_kit as kit
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

S = 2                       # drawn this much larger
SHOPS = ("abiti", "scarpe", "orologi", "libri", "dolci", "occhiali", "borse", "fiori", "cappotti", "lampade")


def room(w, h, wall, floor, light=(255, 238, 206)):
    """A lit room: back wall, floor, side walls in perspective, spots on the ceiling. (picture, draw, scale of 100 = the width)."""
    im = Image.new("RGB", (w, h), wall)
    d = ImageDraw.Draw(im)
    x0, x1, y0, y1 = w * 0.12, w * 0.88, h * 0.12, h * 0.8
    dark = lambda c, f: tuple(int(v * f) for v in c)
    d.polygon([(0, 0), (w, 0), (x1, y0), (x0, y0)], fill=dark(wall, 0.72))
    d.polygon([(0, 0), (x0, y0), (x0, y1), (0, h)], fill=dark(wall, 0.62))
    d.polygon([(w, 0), (x1, y0), (x1, y1), (w, h)], fill=dark(wall, 0.7))
    d.polygon([(0, h), (x0, y1), (x1, y1), (w, h)], fill=floor)
    glow = Image.new("L", (w, h), 0)
    g = ImageDraw.Draw(glow)
    for i in range(3):
        cx = w * (0.26 + 0.24 * i)
        g.polygon([(cx - w * 0.02, y0 * 0.7), (cx + w * 0.02, y0 * 0.7), (cx + w * 0.17, y1), (cx - w * 0.17, y1)], fill=92)
        g.ellipse([cx - w * 0.03, y0 * 0.45, cx + w * 0.03, y0 * 0.85], fill=255)
    glow = glow.filter(ImageFilter.GaussianBlur(w * 0.022))
    im = Image.composite(Image.new("RGB", (w, h), light), im, glow)
    return im, ImageDraw.Draw(im)


def plinth(d, x, y, w, h, c):
    """A box on the floor with a lighter top; (x, y) the middle of its foot."""
    e = w * 0.12
    d.rectangle([x - w / 2, y - h, x + w / 2, y], fill=c)
    d.polygon([(x - w / 2, y - h), (x + w / 2, y - h), (x + w / 2 - e, y - h - e), (x - w / 2 + e, y - h - e)], fill=tuple(min(255, int(v * 1.18)) for v in c))
    d.rectangle([x + w / 2 - w * 0.1, y - h, x + w / 2, y], fill=tuple(int(v * 0.82) for v in c))


def shelf(d, x0, x1, y, c, t):
    d.rectangle([x0, y, x1, y + t], fill=c)
    d.rectangle([x0, y + t, x1, y + t * 1.6], fill=tuple(int(v * 0.5) for v in c))


def dummy(d, x, y, h, col, skirt=False, coat=False):
    """A dressmaker's dummy: a stand, a body in cloth, no head. (x, y): the foot."""
    u = h / 100
    d.rectangle([x - 0.8 * u, y - 45 * u, x + 0.8 * u, y], fill=(60, 54, 48))
    d.ellipse([x - 9 * u, y - 2 * u, x + 9 * u, y + 2 * u], fill=(60, 54, 48))
    low = 22 if skirt else 14 if coat else 40
    side = [(5, 99), (6, 95), (15, 91), (17, 85), (13, 72), (10.5, 62), (14, 50), (17 if skirt or coat else 13, low)]
    P = [(x + a * u, y - b * u) for a, b in side]
    P += [(x - a * u, y - b * u) for a, b in reversed(side)]
    d.polygon(P, fill=col)
    dark = tuple(int(v * 0.74) for v in col)
    d.polygon([(x + 5 * u, y - 97 * u), (x + 15 * u, y - 91 * u), (x + 17 * u, y - 85 * u), (x + 13 * u, y - 72 * u), (x + 10.5 * u, y - 62 * u), (x + 14 * u, y - 50 * u),
               (x + side[-1][0] * u, y - low * u), (x + 7 * u, y - low * u), (x + 5 * u, y - 62 * u), (x + 9 * u, y - 80 * u)], fill=dark)
    if coat:
        d.line([(x, y - 90 * u), (x, y - low * u)], fill=dark, width=max(1, int(1.2 * u)))
        d.polygon([(x - 6 * u, y - 96 * u), (x, y - 74 * u), (x + 6 * u, y - 96 * u)], fill=(232, 226, 214))
        for i in range(3):
            d.ellipse([x + 2 * u, y - (66 - 9 * i) * u, x + 4 * u, y - (64 - 9 * i) * u], fill=(210, 190, 140))
        for q in (-1, 1):
            d.polygon([(x + q * 15 * u, y - 91 * u), (x + q * 20 * u, y - 60 * u), (x + q * 18 * u, y - 44 * u), (x + q * 13.5 * u, y - 46 * u), (x + q * 13 * u, y - 74 * u)], fill=dark)
    d.ellipse([x - 5 * u, y - 101 * u, x + 5 * u, y - 97 * u], fill=(214, 196, 168))


def goods(kind, w, h, rng):
    """What lies in the window."""
    pick = lambda q: q[int(rng.integers(0, len(q)))]
    if kind in ("abiti", "cappotti"):
        im, d = room(w, h, (188, 170, 150) if kind == "abiti" else (92, 98, 104), (120, 98, 76) if kind == "abiti" else (74, 70, 66))
        if kind == "abiti":
            d.rectangle([w * 0.56, h * 0.2, w * 0.84, h * 0.6], fill=(222, 212, 198))
            for i, c in enumerate(((196, 92, 80), (62, 96, 110), (224, 196, 120), (90, 74, 92), (214, 206, 196))):     # a rail with clothes
                x = w * (0.59 + 0.05 * i)
                d.polygon([(x - w * 0.018, h * 0.29), (x + w * 0.018, h * 0.29), (x + w * 0.026, h * 0.52), (x - w * 0.026, h * 0.52)], fill=c)
            d.line([(w * 0.56, h * 0.28), (w * 0.84, h * 0.28)], fill=(60, 56, 52), width=3 * S)
            dummy(d, w * 0.3, h * 0.88, h * 0.62, (44, 84, 92), skirt=True)
            plinth(d, w * 0.72, h * 0.88, w * 0.3, h * 0.14, (228, 220, 208))
            d.ellipse([w * 0.63, h * 0.695, w * 0.77, h * 0.735], fill=(176, 70, 62))
        else:
            dummy(d, w * 0.27, h * 0.88, h * 0.6, (162, 124, 82), coat=True)
            dummy(d, w * 0.7, h * 0.9, h * 0.64, (46, 52, 70), coat=True)
        return im
    if kind in ("scarpe", "borse", "occhiali", "dolci"):
        wall = {"scarpe": (206, 196, 182), "borse": (62, 72, 66), "occhiali": (226, 232, 234), "dolci": (228, 196, 184)}[kind]
        im, d = room(w, h, wall, (132, 112, 92) if kind != "occhiali" else (150, 154, 156))
        wood = (150, 116, 82) if kind != "occhiali" else (246, 248, 248)
        rows = 4 if kind in ("scarpe", "occhiali") else 3
        for r in range(rows):
            y = h * (0.3 + (0.5 / rows) * r + (0.06 if rows == 3 else 0))
            shelf(d, w * 0.14, w * 0.86, y, wood, h * 0.008)
            n = {"scarpe": 4, "borse": 3, "occhiali": 4, "dolci": 5}[kind]
            for i in range(n):
                x, u = w * (0.14 + 0.72 * (i + 0.5) / n), w * 0.72 / n
                if kind == "scarpe":
                    c = pick(((52, 40, 34), (134, 78, 46), (164, 44, 48), (30, 34, 44), (214, 200, 178)))
                    for q in (0, u * 0.12):
                        d.polygon([(x - u * 0.34 + q, y), (x - u * 0.34 + q, y - u * 0.36), (x - u * 0.12 + q, y - u * 0.36), (x + u * 0.06 + q, y - u * 0.2), (x + u * 0.32 + q, y - u * 0.1), (x + u * 0.32 + q, y)],
                                  fill=c if q else tuple(int(v * 0.75) for v in c))
                elif kind == "borse":
                    c, k = pick(((168, 84, 48), (196, 58, 54), (222, 196, 150), (46, 60, 92), (120, 134, 96))), u * rng.uniform(0.26, 0.36)
                    d.arc([x - k * 0.55, y - k * 2.1, x + k * 0.55, y - k * 0.7], 180, 360, fill=tuple(int(v * 0.6) for v in c), width=3 * S)
                    d.polygon([(x - k * 0.85, y - k * 1.4), (x + k * 0.85, y - k * 1.4), (x + k, y), (x - k, y)], fill=c)
                    d.polygon([(x - k * 0.85, y - k * 1.4), (x + k * 0.85, y - k * 1.4), (x + k * 0.7, y - k * 0.8), (x - k * 0.7, y - k * 0.8)], fill=tuple(int(v * 0.82) for v in c))
                    d.rectangle([x - k * 0.12, y - k * 0.95, x + k * 0.12, y - k * 0.7], fill=(222, 196, 120))
                elif kind == "occhiali":
                    c, k = pick(((36, 38, 42), (120, 70, 44), (60, 90, 130), (170, 60, 60))), u * 0.17
                    for q in (-1, 1):
                        d.ellipse([x + q * k * 1.15 - k, y - k * 2.0, x + q * k * 1.15 + k, y - k * 0.3], fill=(120, 136, 146), outline=c, width=2 * S)
                    d.line([(x - k * 0.2, y - k * 1.3), (x + k * 0.2, y - k * 1.3)], fill=c, width=2 * S)
                else:
                    c, k = pick(((242, 226, 200), (152, 88, 54), (226, 150, 160), (246, 240, 232), (206, 60, 64))), u * 0.34
                    d.rectangle([x - k * 0.1, y - k * 0.5, x + k * 0.1, y], fill=(236, 236, 232))
                    d.rectangle([x - k, y - k * 1.3, x + k, y - k * 0.5], fill=c)
                    d.ellipse([x - k, y - k * 1.5, x + k, y - k * 1.1], fill=tuple(min(255, int(v * 1.1)) for v in c))
                    d.ellipse([x - k * 0.2, y - k * 1.6, x + k * 0.2, y - k * 1.25], fill=(190, 40, 48))
        return im
    if kind == "orologi":
        im, d = room(w, h, (48, 44, 58), (62, 54, 50))
        for x, k in ((0.24, 0.28), (0.5, 0.4), (0.76, 0.3)):
            plinth(d, w * x, h * 0.9, w * 0.2, h * k, (196, 184, 166))
            y = h * (0.9 - k) - w * 0.024
            if x == 0.5:                                         # a velvet bust with a necklace
                d.polygon([(w * 0.5 - w * 0.03, y - h * 0.16), (w * 0.5 + w * 0.03, y - h * 0.16), (w * 0.5 + w * 0.09, y - h * 0.08), (w * 0.5 + w * 0.07, y), (w * 0.5 - w * 0.07, y), (w * 0.5 - w * 0.09, y - h * 0.08)],
                          fill=(104, 30, 44))
                d.arc([w * 0.44, y - h * 0.17, w * 0.56, y - h * 0.05], 20, 160, fill=(238, 210, 130), width=3 * S)
                d.ellipse([w * 0.49, y - h * 0.062, w * 0.51, y - h * 0.045], fill=(230, 244, 250))
            else:
                r = w * 0.055
                d.rectangle([w * x - r * 0.45, y - r * 3.0, w * x + r * 0.45, y], fill=(92, 58, 40))
                d.ellipse([w * x - r, y - r * 2.5, w * x + r, y - r * 0.5], fill=(224, 196, 120))
                d.ellipse([w * x - r * 0.8, y - r * 2.3, w * x + r * 0.8, y - r * 0.7], fill=(248, 246, 240))
                d.line([(w * x, y - r * 1.5), (w * x, y - r * 2.1)], fill=(30, 30, 34), width=2 * S)
                d.line([(w * x, y - r * 1.5), (w * x + r * 0.45, y - r * 1.4)], fill=(30, 30, 34), width=2 * S)
        return im
    if kind == "libri":
        im, d = room(w, h, (170, 138, 100), (108, 82, 60))
        for r in range(4):
            y, x = h * (0.27 + 0.105 * r), w * 0.15
            while x < w * 0.84:
                b, k = w * rng.uniform(0.014, 0.03), h * rng.uniform(0.055, 0.088)
                d.rectangle([x, y - k, x + b, y], fill=pick(((150, 48, 44), (44, 78, 104), (226, 212, 180), (70, 96, 70), (206, 150, 60), (60, 54, 66), (190, 186, 176))))
                x += b + S
            shelf(d, w * 0.14, w * 0.86, y, (116, 82, 54), h * 0.007)
        plinth(d, w * 0.5, h * 0.92, w * 0.62, h * 0.15, (132, 94, 62))
        for i in range(4):
            x = w * (0.28 + 0.15 * i)
            for j in range(int(rng.integers(2, 5))):
                y = h * 0.745 - j * h * 0.014
                d.rectangle([x - w * 0.055, y - h * 0.012, x + w * 0.055, y], fill=pick(((196, 70, 58), (240, 232, 214), (58, 92, 120), (222, 176, 76), (88, 116, 84))))
        return im
    if kind == "fiori":
        im, d = room(w, h, (196, 206, 186), (126, 120, 106))
        for x, y, k in ((0.2, 0.9, 1.1), (0.5, 0.78, 0.9), (0.8, 0.9, 1.15), (0.36, 0.93, 0.7), (0.65, 0.94, 0.75)):
            r, c = w * 0.1 * k, pick(((214, 72, 84), (240, 196, 80), (232, 150, 176), (246, 240, 236), (170, 110, 176)))
            d.polygon([(w * x - r * 0.55, h * y - r * 1.2), (w * x + r * 0.55, h * y - r * 1.2), (w * x + r * 0.4, h * y), (w * x - r * 0.4, h * y)], fill=pick(((176, 108, 76), (96, 108, 114), (232, 230, 222))))
            for _ in range(70):
                a, q = rng.uniform(0, 2 * math.pi), r * 1.25 * math.sqrt(rng.uniform(0, 1))
                p, o, e = w * x + q * math.cos(a), h * y - r * 2.2 + q * math.sin(a), r * rng.uniform(0.1, 0.2)
                d.ellipse([p - e, o - e, p + e, o + e], fill=c if rng.random() < 0.42 else pick(((62, 104, 54), (86, 128, 66), (48, 84, 46))))
        return im
    im, d = room(w, h, (104, 92, 84), (92, 74, 58))                                  # lamps and a chair
    for x, y, r, c in ((0.26, 0.3, 0.11, (246, 214, 150)), (0.55, 0.22, 0.08, (238, 168, 90)), (0.78, 0.34, 0.1, (250, 238, 210))):
        d.line([(w * x, 0), (w * x, h * y)], fill=(40, 36, 34), width=2 * S)
        d.pieslice([w * (x - r), h * y - w * r * 0.2, w * (x + r), h * y + w * r * 1.8], 180, 360, fill=c)
        d.ellipse([w * (x - r * 0.4), h * y + w * r * 0.6, w * (x + r * 0.4), h * y + w * r * 1.1], fill=(255, 246, 220))
    d.rounded_rectangle([w * 0.2, h * 0.56, w * 0.56, h * 0.78], w * 0.05, fill=(58, 96, 98))
    d.rounded_rectangle([w * 0.17, h * 0.69, w * 0.59, h * 0.84], w * 0.03, fill=(74, 118, 118))
    for x in (0.21, 0.54):
        d.line([(w * x, h * 0.84), (w * x, h * 0.92)], fill=(150, 116, 78), width=4 * S)
    plinth(d, w * 0.76, h * 0.9, w * 0.2, h * 0.16, (166, 126, 84))
    d.ellipse([w * 0.7, h * 0.64, w * 0.82, h * 0.725], fill=(214, 206, 194))
    return im


def finish(im, w, h, rng, frame, bars, bottom=0.04, top=0.0):
    """The pane before it: a faint sky in the glass, the metal frame."""
    im = im.resize((w, h), Image.LANCZOS)
    im = Image.blend(im, kit.glass(w, h, rng, base=(60, 72, 84), sky=80).convert("RGB"), 0.15)
    d = ImageDraw.Draw(im)
    light = tuple(min(255, int(v * 1.5)) for v in frame)
    b = max(4, w // 40)
    if top:
        d.rectangle([0, 0, w, int(h * top)], fill=frame)
        d.line([(0, int(h * top)), (w, int(h * top))], fill=light, width=1)
    for i in range(bars + 1):
        x = int(round(i * (w - b) / bars))
        d.rectangle([x, 0, x + b - 1, h], fill=frame)
        d.line([(x + b - 1, 0), (x + b - 1, h)], fill=light, width=1)
    d.rectangle([0, 0, w, b], fill=frame)
    d.rectangle([0, int(h * (1 - bottom)), w, h], fill=frame)
    d.line([(0, int(h * (1 - bottom))), (w, int(h * (1 - bottom)))], fill=light, width=1)
    return im.convert("RGBA")


def shop(kind, w, h, rng, frame, bars=2):
    return finish(goods(kind, w * S, h * S, rng), w, h, rng, frame, bars, top=0.07)


def put_shops(A, rng, w=200, h=300):
    """The ten windows as the cells v_<kind>."""
    for i, k in enumerate(SHOPS):
        A.put(f"v_{k}", shop(k, w, h, rng, ((40, 40, 42), (72, 80, 92), (86, 66, 48))[i % 3]))


def shop_of(L, i):
    """The window of axis i of a front L m long: neighbours differ, and so do two fronts side by side."""
    return "v_" + SHOPS[(int(L * 7) + i * 3) % len(SHOPS)]


def kiosk(kind, w, h, rng):
    """A pane of a round kiosk from the floor to its head: the bar, the newspapers, the bakery."""
    W, H = w * S, h * S
    im, d = room(W, H, {"bar": (120, 84, 60), "giornali": (206, 204, 196), "pane": (222, 194, 150)}[kind], (110, 104, 98))
    pick = lambda q: q[int(rng.integers(0, len(q)))]
    if kind == "bar":
        for r in range(3):
            y = H * (0.28 + 0.13 * r)
            shelf(d, W * 0.12, W * 0.88, y, (86, 58, 40), H * 0.008)
            for i in range(8):
                x, k = W * (0.17 + 0.095 * i), H * rng.uniform(0.06, 0.085)
                c = pick(((60, 104, 66), (150, 62, 40), (212, 170, 90), (190, 206, 210), (60, 66, 96)))
                d.rectangle([x - W * 0.022, y - k * 0.7, x + W * 0.022, y], fill=c)
                d.rectangle([x - W * 0.008, y - k, x + W * 0.008, y - k * 0.7], fill=c)
        plinth(d, W * 0.5, H * 0.93, W * 0.94, H * 0.26, (74, 88, 92))
        d.rectangle([W * 0.6, H * 0.55, W * 0.84, H * 0.665], fill=(196, 200, 202))            # the coffee machine
        d.rectangle([W * 0.63, H * 0.6, W * 0.81, H * 0.63], fill=(70, 74, 78))
    elif kind == "giornali":
        for r in range(5):
            for i in range(4):
                x, y = W * (0.14 + 0.185 * i), H * (0.2 + 0.13 * r)
                c = pick(((236, 234, 226), (206, 60, 54), (70, 110, 150), (238, 200, 90), (90, 130, 96)))
                d.rectangle([x, y, x + W * 0.155, y + H * 0.105], fill=c)
                d.rectangle([x + W * 0.012, y + H * 0.008, x + W * 0.143, y + H * 0.026], fill=pick(((40, 40, 44), (196, 40, 44), (244, 244, 240))))
                d.rectangle([x + W * 0.02, y + H * 0.036, x + W * 0.135, y + H * 0.09], fill=pick(((150, 140, 130), (110, 130, 140), (190, 160, 130))))
    else:
        for r in range(3):
            y = H * (0.34 + 0.13 * r)
            shelf(d, W * 0.12, W * 0.88, y, (140, 100, 66), H * 0.008)
            for i in range(5):
                x, k = W * (0.2 + 0.15 * i), W * rng.uniform(0.045, 0.065)
                d.ellipse([x - k * 1.15, y - k * 1.2, x + k * 1.15, y + k * 0.1], fill=pick(((196, 136, 74), (170, 108, 54), (216, 166, 98))))
                d.arc([x - k * 0.6, y - k, x + k * 0.6, y], 200, 340, fill=(236, 206, 150), width=S)
        plinth(d, W * 0.5, H * 0.93, W * 0.94, H * 0.22, (236, 230, 218))
    return finish(im, w, h, rng, (46, 50, 52), 1, bottom=0.03)
