"""Draws the cars' number plates (Swiss, Ticino) into one picture, game/car/models/number_plate.png: change the text here
or swap the picture. Needs Pillow with WOFF2, not Blender:  python godot/cars/number_plate.py ["TI" "WINTRYMICHI"]
The upper strip is the rear plate, 500 x 110 mm with both shields; the lower one the front plate, 300 x 80 mm."""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "game", "car", "models", "number_plate.png")
FONT = os.path.join(HERE, "..", "game", "ui", "fonts", "archivo.woff2")
W, H = 2048, 1024
REAR = (0, 64, 2048, 514)              # pixels; kit.plate() has the same numbers
FRONT = (0, 540, 1688, 990)
WHITE, BLACK = (246, 246, 243), (14, 14, 15)
RED, BLUE = (214, 20, 30), (24, 74, 158)


def text(s, height, squeeze=1.0, weight=640):
    """The words cut to their ink, `height` high, made narrower by `squeeze`."""
    f = ImageFont.truetype(FONT, 600)
    try:
        f.set_variation_by_axes([{b"Weight": weight, b"Width": 75}.get(a["name"], a["default"]) for a in f.get_variation_axes()])
    except OSError:
        pass
    x0, y0, x1, y1 = f.getbbox(s)
    im = Image.new("L", (x1 - x0, y1 - y0), 0)
    ImageDraw.Draw(im).text((-x0, -y0), s, fill=255, font=f)
    w = round(im.width * height / im.height * squeeze)
    return im.resize((w, height), Image.LANCZOS)


def shield(w, h, paint):
    """A shield w x h; paint(draw, w, h) fills it."""
    k = 4
    w, h = w * k, h * k
    mask = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(mask)
    pts = [(0, 0), (w, 0), (w, h * .48)]
    for i in range(41):                                       # round below, to a point
        t = i / 40
        pts.append((w * (1 - t) ** 2 + 2 * w * .98 * t * (1 - t) + w / 2 * t * t, h * .48 * (1 - t) ** 2 + 2 * h * .86 * t * (1 - t) + h * t * t))
    pts += [(w - x, y) for x, y in pts[::-1]]
    d.polygon(pts, fill=255)
    im = Image.new("RGB", (w, h), BLACK)
    paint(ImageDraw.Draw(im), w, h)
    ImageDraw.Draw(im).line(pts + pts[:2], fill=BLACK, width=5 * k)
    return im.resize((w // k, h // k), Image.LANCZOS), mask.resize((w // k, h // k), Image.LANCZOS)


def swiss(d, w, h):
    d.rectangle((0, 0, w, h), fill=RED)
    c, a, b = (w / 2, h * .45), w * .32, w * .10
    d.rectangle((c[0] - a, c[1] - b, c[0] + a, c[1] + b), fill="white")
    d.rectangle((c[0] - b, c[1] - a, c[0] + b, c[1] + a), fill="white")


def ticino(d, w, h):
    d.rectangle((0, 0, w / 2, h), fill=RED)
    d.rectangle((w / 2, 0, w, h), fill=BLUE)


def strip(im, box, canton, number, height, side, shields):
    x0, y0, x1, y1 = box
    mid = (y0 + y1) // 2
    dot = round(height * .16)
    space = round(height * .17)
    room = x1 - x0 - 2 * side - dot - 2 * space
    squeeze = min(1.0, room / (text(canton, height).width + text(number, height).width))
    a, b = text(canton, height, squeeze), text(number, height, squeeze)
    x = x0 + side + (room - a.width - b.width) // 2
    for t in (a, None, b):
        if t is None:
            ImageDraw.Draw(im).ellipse((x, mid - dot / 2, x + dot, mid + dot / 2), fill=BLACK)
            x += dot + space
        else:
            im.paste(BLACK, (x, mid - height // 2), t)
            x += t.width + space
    if shields:
        w, h = 210, 250
        for s, x in ((swiss, x0 + 52), (ticino, x1 - 52 - w)):
            pic, mask = shield(w, h, s)
            im.paste(pic, (x, mid - h // 2), mask)


def draw(canton="TI", number="WINTRYMICHI"):
    im = Image.new("RGB", (W, H), WHITE)
    strip(im, REAR, canton, number, 262, 300, True)
    strip(im, FRONT, canton, number, 272, 64, False)
    im.save(OUT, optimize=True)


if __name__ == "__main__":
    draw(*sys.argv[1:3])
