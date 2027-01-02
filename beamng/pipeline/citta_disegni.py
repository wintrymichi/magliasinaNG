"""Pictures of the step citta (citta.py): windows, doors, balcony railings, brick and stone panels, all drawn here in code.

atlas()  one picture with every window and door (MODULES: name -> size in m, variants), its night picture and its
         roughness; rects() gives where each one lies
rows()   the same windows small, one storey per row, four bays that repeat along the wall: the far levels
rails(), bricks(), panels()
"""
import functools

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

SIZE = 2048
PX = 128                       # pixels per metre
GAP = 8
# kind: (width m, height m, how many)
MODULES = {
    "alto": (1.12, 1.90, 5),       # casement with glazing bars (the palazzi up to 1945)
    "quad": (1.50, 1.45, 6),       # white frame, roller blind at another height in each
    "scuro": (1.50, 1.60, 5),      # the same with a dark metal frame (from 1980)
    "porta": (2.30, 2.30, 6),      # balcony door and window in one
    "vetro": (2.30, 2.45, 5),      # sliding glass of the new houses
    "stretta": (1.00, 2.40, 5),    # floor to ceiling, one leaf
    "ufficio": (1.50, 1.80, 6),    # office pane
    "vetrina": (2.40, 2.80, 4),    # glazed ground floor, nothing written on it
    "portone": (1.70, 2.50, 2),    # glass entrance
    "legno": (1.50, 2.60, 2),      # wooden entrance
    "box": (2.60, 2.20, 2),        # garage door
    "persiana": (0.56, 1.90, 1),   # shutter leaf, white: the vertex colour paints it
}
ROWS = ("alto", "quad", "balcone", "nastro", "griglia", "stretta", "vetrina", "cortile")
ROW_H = 128


def _rng(*k):
    return np.random.default_rng([len(str(x)) * 7919 + sum(map(ord, str(x))) for x in k])


def _glass(w, h, r, dark=1.0):
    """A pane by day: the room behind it is dark, the sky mirrors in its upper part."""
    y = np.linspace(0, 1, h)[:, None]
    x = np.linspace(0, 1, w)[None]
    base = np.array([58, 68, 76]) * dark
    sky = np.array([128, 148, 164]) * dark
    f = np.clip(0.62 - 0.9 * y + 0.25 * np.sin(3 * x + r.uniform(0, 6)), 0, 1)[..., None]
    a = base * (1 - f) + sky * f
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def _leaf(im, lit, ro, box, fr, r, dark=1.0, curtain=0.45, warm=None):
    """One framed pane into the box, with a curtain now and then."""
    x0, y0, x1, y1 = [int(round(v)) for v in box]
    if x1 - x0 < 4 or y1 - y0 < 4:
        return
    im.paste(_glass(x1 - x0, y1 - y0, r, dark), (x0, y0))
    warm = warm or (255, 206, 140)
    ImageDraw.Draw(lit).rectangle([x0, y0, x1 - 1, y1 - 1], fill=warm)
    ImageDraw.Draw(ro).rectangle([x0, y0, x1 - 1, y1 - 1], fill=38)
    if r.random() < curtain:
        d = ImageDraw.Draw(im)
        c = int(r.integers(150, 200))
        w = (x1 - x0) * r.uniform(0.2, 0.45)
        for a, b in ((x0, x0 + w), (x1 - w, x1)):
            d.rectangle([a, y0, b, y1 - 1], fill=(c, c, int(c * 0.96)))
            for q in np.arange(a + 3, b, 7):
                d.line([q, y0, q, y1 - 1], fill=(c - 26, c - 26, c - 30))
    d = ImageDraw.Draw(im)
    d.line([x0, y0, x1 - 1, y0], fill=(24, 26, 28), width=3)            # shadow under the frame


def _frame(im, lit, ro, box, colour, t):
    x0, y0, x1, y1 = [int(round(v)) for v in box]
    for q, c in ((im, colour), (lit, (0, 0, 0)), (ro, 120)):
        ImageDraw.Draw(q).rectangle([x0, y0, x1 - 1, y1 - 1], outline=c, width=t)


def _blind(im, lit, ro, box, share, colour=(206, 204, 198)):
    x0, y0, x1, y1 = [int(round(v)) for v in box]
    b = int(y0 + (y1 - y0) * share)
    if b <= y0 + 2:
        return
    ImageDraw.Draw(im).rectangle([x0, y0, x1 - 1, b], fill=colour)
    ImageDraw.Draw(lit).rectangle([x0, y0, x1 - 1, b], fill=(0, 0, 0))
    ImageDraw.Draw(ro).rectangle([x0, y0, x1 - 1, b], fill=170)
    d = ImageDraw.Draw(im)
    for y in range(y0, b, 6):
        d.line([x0, y, x1 - 1, y], fill=tuple(int(c * 0.84) for c in colour))
    d.line([x0, b, x1 - 1, b], fill=(70, 70, 68), width=2)


def _module(kind, i):
    w, h, _ = MODULES[kind]
    W, H = int(round(w * PX)), int(round(h * PX))
    r = _rng(kind, i, "a" * i)
    im = Image.new("RGB", (W, H), (200, 200, 198))
    lit = Image.new("RGB", (W, H), (0, 0, 0))
    ro = Image.new("L", (W, H), 150)
    white, grey = (232, 231, 226), (72, 74, 76)
    if kind == "alto":
        t = 9
        for a, b in ((0, W / 2), (W / 2, W)):
            _leaf(im, lit, ro, (a, 0, b, H), white, r)
            _frame(im, lit, ro, (a, 0, b, H), white, t)
            for q in (0.33, 0.66):
                for g, c in ((im, white), (lit, (0, 0, 0))):
                    ImageDraw.Draw(g).line([a, H * q, b, H * q], fill=c, width=5)
    elif kind in ("quad", "scuro"):
        fr = white if kind == "quad" else grey
        if i % 3 == 2:
            _leaf(im, lit, ro, (0, 0, W, H), fr, r)
        else:
            _leaf(im, lit, ro, (0, 0, W / 2, H), fr, r)
            _leaf(im, lit, ro, (W / 2, 0, W, H), fr, r)
            _frame(im, lit, ro, (0, 0, W / 2 + 5, H), fr, 9)
        _frame(im, lit, ro, (0, 0, W, H), fr, 9)
        _blind(im, lit, ro, (3, 0, W - 3, H), (0.12, 0.35, 0.0, 0.6, 0.18, 1.0)[i])
    elif kind in ("porta", "vetro"):
        fr = white if kind == "porta" else grey
        cut = W * (0.38 if kind == "porta" else 0.5)
        dk = 1.0 if kind == "porta" else 0.85
        _leaf(im, lit, ro, (0, 0, cut, H), fr, r, dk)
        _leaf(im, lit, ro, (cut, 0, W, H), fr, r, dk)
        _frame(im, lit, ro, (0, 0, cut + 4, H), fr, 8 if kind == "porta" else 6)
        _frame(im, lit, ro, (0, 0, W, H), fr, 8 if kind == "porta" else 6)
        s = (0.1, 0.45, 0.0, 0.75, 0.2, 1.0)[i]
        _blind(im, lit, ro, (3, 0, W - 3, H) if i % 2 else (cut, 0, W - 3, H), s)
    elif kind == "stretta":
        _leaf(im, lit, ro, (0, 0, W, H), grey, r, 0.85)
        _frame(im, lit, ro, (0, 0, W, H), grey, 7)
        _blind(im, lit, ro, (3, 0, W - 3, H), (0.0, 0.3, 0.1, 0.0, 0.7)[i], (176, 176, 174))
    elif kind == "ufficio":
        _leaf(im, lit, ro, (0, 0, W, H), grey, r, 0.8, 0.0, (255, 240, 214))
        _blind(im, lit, ro, (3, 0, W - 3, H), (0.0, 0.0, 0.3, 0.12, 0.0, 0.55)[i], (188, 192, 194))
        _frame(im, lit, ro, (0, 0, W, H), grey, 5)
    elif kind == "vetrina":
        _leaf(im, lit, ro, (0, 0, W, H), grey, r, 0.8, 0.0, (255, 232, 196))
        ImageDraw.Draw(im).rectangle([0, 0, W, int(H * 0.13)], fill=(96, 98, 100))
        ImageDraw.Draw(lit).rectangle([0, 0, W, int(H * 0.13)], fill=(0, 0, 0))
        if i % 2:
            _frame(im, lit, ro, (0, 0, W / 2, H), grey, 5)
        _frame(im, lit, ro, (0, 0, W, H), grey, 7)
    elif kind == "portone":
        for a, b in ((0, W * 0.62), (W * 0.62, W)):
            _leaf(im, lit, ro, (a, 0, b, H), grey, r, 0.8, 0.0)
            _frame(im, lit, ro, (a, 0, b, H), grey if i else (150, 152, 152), 10)
        ImageDraw.Draw(im).rectangle([W * 0.52, H * 0.45, W * 0.55, H * 0.6], fill=(190, 190, 188))
    elif kind == "legno":
        c = ((96, 62, 40), (70, 78, 64))[i]
        ImageDraw.Draw(im).rectangle([0, 0, W, H], fill=c)
        _leaf(im, lit, ro, (8, 8, W - 8, H * 0.2), c, r, 0.8, 0.0)
        d = ImageDraw.Draw(im)
        for a, b in ((0, W // 2), (W // 2, W)):
            for y0, y1 in ((0.25, 0.55), (0.6, 0.95)):
                d.rectangle([a + 12, H * y0, b - 12, H * y1], outline=tuple(int(q * 0.6) for q in c), width=4)
        d.line([W / 2, H * 0.2, W / 2, H], fill=(30, 26, 22), width=3)
    elif kind == "box":
        c = ((186, 186, 182), (134, 138, 140))[i]
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, W, H], fill=c)
        for y in range(0, H, 34):
            d.line([0, y, W, y], fill=tuple(int(q * 0.72) for q in c), width=3)
    elif kind == "persiana":
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, W, H], fill=(236, 236, 236))
        for y in range(10, H - 10, 9):
            d.rectangle([9, y, W - 10, y + 3], fill=(150, 150, 150))
        d.rectangle([9, H // 2 - 6, W - 10, H // 2 + 6], fill=(228, 228, 228))
    return im, lit, ro


@functools.lru_cache(1)
def rects():
    """{kind: [(u0, v0, u1, v1)] of its variants}, v upwards."""
    todo = sorted(((k, i) for k, m in MODULES.items() for i in range(m[2])), key=lambda q: -MODULES[q[0]][1])
    x = y = GAP
    high, out = 0, {}
    for k, i in todo:
        w, h = (int(round(v * PX)) for v in MODULES[k][:2])
        if x + w + GAP > SIZE:
            x, y, high = GAP, y + high + 2 * GAP, 0
        out[k, i] = (x, y, w, h)
        high = max(high, h)
        x += w + 2 * GAP
    if y + high > SIZE:
        raise ValueError("citta_disegni: the atlas is full")
    _AT.update(out)
    return {k: [((q[0] + 1) / SIZE, 1 - (q[1] + q[3] - 1) / SIZE, (q[0] + q[2] - 1) / SIZE, 1 - (q[1] + 1) / SIZE)
                for q in (out[k, i] for i in range(m[2]))] for k, m in MODULES.items()}


_AT = {}


def atlas():
    """(colour, night, roughness) pictures."""
    rects()
    im = Image.new("RGB", (SIZE, SIZE), (150, 150, 148))
    lit = Image.new("RGB", (SIZE, SIZE), (0, 0, 0))
    ro = Image.new("L", (SIZE, SIZE), 150)
    for (k, i), (x, y, w, h) in _AT.items():
        for big, small in zip((im, lit, ro), _module(k, i)):
            small = small.resize((w, h))
            big.paste(small.resize((w + 2 * GAP, h + 2 * GAP)), (x - GAP, y - GAP))      # its edge goes on round it
            big.paste(small, (x, y))
    return im, lit, ro


# row: windows of one bay, as (module, x0, x1, z0, z1) shares of the bay and the storey
ROW_CELLS = {
    "alto": [("alto", 0.30, 0.70, 0.24, 0.80)],
    "quad": [("quad", 0.27, 0.73, 0.30, 0.80)],
    "balcone": [("porta", 0.12, 0.88, 0.04, 0.82)],
    "nastro": [("ufficio", 0.0, 0.5, 0.30, 0.86), ("ufficio", 0.5, 1.0, 0.30, 0.86)],
    "griglia": [("scuro", 0.2, 0.8, 0.26, 0.82)],
    "stretta": [("stretta", 0.30, 0.70, 0.04, 0.84)],
    "vetrina": [("vetrina", 0.06, 0.94, 0.03, 0.80)],
    "cortile": [("quad", 0.33, 0.67, 0.32, 0.76)],
}


def rows():
    """(colour, night): one row per kind of storey, four bays wide; white where the wall is."""
    W, H = 1024, ROW_H * len(ROWS)
    im, lit = Image.new("RGB", (W, H), (255, 255, 255)), Image.new("RGB", (W, H), (0, 0, 0))
    for j, name in enumerate(ROWS):
        for b in range(4):
            r = _rng(name, b, "far")
            for c, (kind, x0, x1, z0, z1) in enumerate(ROW_CELLS[name]):
                a, n, _ = _module(kind, int(r.integers(0, MODULES[kind][2] - (kind in ("quad", "porta")))))
                box = (int((b + x0) * 256), int((j + 1 - z1) * ROW_H), int((b + x1) * 256), int((j + 1 - z0) * ROW_H))
                size = (max(1, box[2] - box[0]), max(1, box[3] - box[1]))
                im.paste(a.resize(size, Image.LANCZOS), box[:2])
                if r.random() < 0.4:
                    lit.paste(n.resize(size, Image.LANCZOS), box[:2])
    return im, lit


def row_v(name):
    j = ROWS.index(name)
    return 1 - (j + 1) / len(ROWS), 1 - j / len(ROWS)


def window_uv(kind, bay):
    """u0, v0, u1, v1 of one window alone in the picture of the storeys, None for a kind it does not hold."""
    kind = {"portone": "vetrina", "vetro": "porta"}.get(kind, kind)
    for j, name in enumerate(ROWS):
        for c, x0, x1, z0, z1 in ROW_CELLS[name]:
            if c == kind and name != "cortile":
                n, e = len(ROWS), 0.004
                return (bay % 4 + x0 + e) / 4, 1 - (j + 1 - z0) / n, (bay % 4 + x1 - e) / 4, 1 - (j + 1 - z1) / n
    return None


def rails():
    """(colour, opacity): 1 m of a railing with upright bars."""
    W, H = 256, 256
    o = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(o)
    d.rectangle([0, 0, W, 18], fill=255)
    d.rectangle([0, H - 26, W, H - 12], fill=255)
    for x in range(12, W, 32):
        d.rectangle([x, 0, x + 7, H - 12], fill=255)
    return Image.new("RGB", (W, H), (225, 225, 225)), o


def balustrade():
    """(colour, opacity): 1 m of a glass balustrade: a clear pane between two posts, handrail on top."""
    S = 256
    y, x = np.mgrid[0:S, 0:S] / S
    f = np.clip(0.5 - 0.5 * y + 0.35 * np.sin(5 * x + 3 * y), 0, 1)[..., None]
    a = np.array([150, 168, 172]) * (1 - f) + np.array([206, 218, 222]) * f
    im = Image.fromarray(a.astype(np.uint8))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, S, 12], fill=(150, 152, 152))
    d.rectangle([0, 0, 5, S], fill=(120, 124, 126))
    d.rectangle([0, S - 18, S, S], fill=(170, 172, 172))
    o = Image.fromarray((62 + 46 * f[..., 0]).astype(np.uint8))         # what one sees of the pane itself: its green tint and the sky in it
    d = ImageDraw.Draw(o)
    for r in ((0, 0, S, 12), (0, 0, 5, S), (0, S - 18, S, S)):
        d.rectangle(r, fill=255)
    return im, o


def _normal(height, k):
    gy, gx = np.gradient(height)
    n = np.dstack([-gx * k, gy * k, np.ones_like(height)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return Image.fromarray(((n * 0.5 + 0.5) * 255).astype(np.uint8))


def bricks():
    """(colour, normal): 2 x 2 m of brickwork, pale: the vertex colour gives the tone. 1024 px."""
    S, r = 1024, _rng("bricks")
    im, he = Image.new("RGB", (S, S), (214, 210, 204)), Image.new("L", (S, S), 90)
    d, e = ImageDraw.Draw(im), ImageDraw.Draw(he)
    nx, ny = 8, 28
    for j in range(ny):
        y0, y1 = j * S / ny, (j + 1) * S / ny
        for i in range(-1, nx + 1):
            x0 = (i + 0.5 * (j % 2)) * S / nx
            c = _rng("b", j, "x" * (i % nx)).uniform(0.72, 1.0)
            col = tuple(int(250 * c * q) for q in (1.0, 0.97, 0.94))
            d.rectangle([x0 + 3, y0 + 3, x0 + S / nx - 3, y1 - 3], fill=col)
            e.rectangle([x0 + 3, y0 + 3, x0 + S / nx - 3, y1 - 3], fill=200)
    a = np.asarray(im, np.float32) + r.normal(0, 5, (S, S, 1))
    return (Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)),
            _normal(np.asarray(he.filter(ImageFilter.GaussianBlur(1.2)), np.float32) / 255, 3.0))


def panels():
    """(colour, normal): 3 x 3 m of stone or metal panels, 1 m by 0.75 m, open joints."""
    S = 1024
    im, he = Image.new("RGB", (S, S), (120, 120, 118)), Image.new("L", (S, S), 60)
    d, e = ImageDraw.Draw(im), ImageDraw.Draw(he)
    for j in range(4):
        for i in range(3):
            x0, x1, y0, y1 = i * S / 3, (i + 1) * S / 3, j * S / 4, (j + 1) * S / 4
            c = int(_rng("p", j, "x" * i).uniform(222, 250))
            d.rectangle([x0 + 2, y0 + 2, x1 - 2, y1 - 2], fill=(c, c, c))
            e.rectangle([x0 + 2, y0 + 2, x1 - 2, y1 - 2], fill=200)
    r = _rng("panels")
    soft = np.asarray(Image.fromarray(r.integers(0, 255, (S // 8, S // 8), np.uint8)).resize((S, S), Image.BICUBIC), np.float32)
    a = np.asarray(im, np.float32) + (soft[..., None] - 128) * 0.06 + r.normal(0, 2, (S, S, 1))
    return (Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)),
            _normal(np.asarray(he.filter(ImageFilter.GaussianBlur(1)), np.float32) / 255, 2.0))
