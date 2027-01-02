"""Draws the Swiss number plate for motorbikes (180 x 140 mm, two lines) into game/bike/models/bike_plate.png. Needs Pillow with WOFF2."""
import os
import sys

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "cars"))
import number_plate as n                   # noqa: E402

W, H = 1152, 896


def draw(canton="TI", number="WINTRYMICHI"):
    im = Image.new("RGB", (W, H), n.WHITE)
    a = n.text(canton, 300)
    im.paste(n.BLACK, ((W - a.width) // 2, 90), a)
    for s, x in ((n.swiss, 110), (n.ticino, W - 110 - 210)):
        pic, mask = n.shield(210, 250, s)
        im.paste(pic, (x, 115), mask)
    b = n.text(number, 300)
    b = n.text(number, 300, min(1.0, (W - 130) / b.width))
    im.paste(n.BLACK, ((W - b.width) // 2, 500), b)
    ImageDraw.Draw(im).rounded_rectangle((8, 8, W - 9, H - 9), 46, outline=(190, 190, 186), width=8)
    im.save(os.path.join(HERE, "..", "game", "bike", "models", "bike_plate.png"), optimize=True)


if __name__ == "__main__":
    draw(*sys.argv[1:3])
