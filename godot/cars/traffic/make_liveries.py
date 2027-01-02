"""The colours of the police cars and the buses of the traffic: one picture for each livery, one below the other.

    python godot/cars/traffic/make_liveries.py            -> godot/game/traffic/liveries.webp

A picture holds five views, drawn in metres: right side, left side, from above, and side by side front and back. shaders/traffic.gdshader lays
them on the paint by the direction a face looks to, so a model needs no texture coordinates; VIEWS and SIZES are written there too.

Everything is ours: the colours tell what it is, the names and signs are invented, no arms. Letters: Archivo (OFL), the font of the game's menu.
"""
import io
import os

import numpy as np
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from PIL import Image, ImageDraw, ImageFont

GAME = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "game")
N, BIG = 2048, 2
# where a view lies in the picture, in parts of it: x, y, width, height
VIEWS = {"right": (0, 0, 1, .27), "left": (0, .27, 1, .27), "top": (0, .54, 1, .16), "front": (0, .70, .5, .30), "back": (.5, .70, .5, .30)}
# width, height, length that the views span
SIZES = {"police_estate": (1.90, 1.60, 4.80), "police_suv": (1.94, 1.78, 4.58), "bus": (2.60, 3.30, 12.0), "coach_yellow": (2.60, 3.50, 12.3), "coach_green": (2.60, 3.50, 12.3)}
WHITE, INK, SILVER, ORANGE = (222, 224, 224), (16, 16, 18), (140, 144, 148), (238, 42, 6)
YELLOW, RED, GREEN, GREY = (255, 196, 0), (205, 14, 24), (128, 200, 44), (84, 88, 90)


def font_of(weight, width=100):
    f = TTFont(os.path.join(GAME, "ui", "fonts", "archivo.woff2"))
    want = {"wght": weight, "wdth": width}
    f = instantiateVariableFont(f, {a.axisTag: float(np.clip(want.get(a.axisTag, a.defaultValue), a.minValue, a.maxValue)) for a in f["fvar"].axes})
    f.flavor = None
    raw = io.BytesIO()
    f.save(raw)
    return raw.getvalue()


FONTS = {"bold": font_of(700), "light": font_of(400), "mark": font_of(800)}


class View:
    """One view. Points are (along, y): along is z on a side and from above, x in front and behind, all in the car's own metres."""

    def __init__(self, sheet, name, size):
        w, h, long = size
        q = VIEWS[name]
        self.at = (round(q[0] * N), round(q[1] * N))
        self.px = (round((q[0] + q[2]) * N) - self.at[0], round((q[1] + q[3]) * N) - self.at[1])
        self.name, self.sheet = name, sheet
        self.span = (w if name in ("front", "back") else long, w if name == "top" else h)
        self.flip = -1 if name in ("right", "front") else 1      # what is right in the picture: -z seen from the right, -x from the front
        self.im = Image.new("RGB", (self.px[0] * BIG, self.px[1] * BIG), WHITE)
        self.d = ImageDraw.Draw(self.im)

    def p(self, a, y):
        u = self.flip * a / self.span[0] + .5
        v = .5 - y / self.span[1] if self.name == "top" else 1 - y / self.span[1]
        return u * self.im.width, v * self.im.height

    def area(self, colour, *pts):
        self.d.polygon([self.p(*q) for q in pts], fill=colour)

    def band(self, colour, a0, a1, y0, y1):
        self.area(colour, (a0, y0), (a1, y0), (a1, y1), (a0, y1))

    def line(self, colour, w, pts):
        """A line of even width, as a row of four-sided pieces and round corners."""
        P = np.array(pts, float)
        for a, b in zip(P, P[1:]):
            n = np.array([a[1] - b[1], b[0] - a[0]])
            n = n / max(np.hypot(*n), 1e-9) * w / 2
            self.area(colour, a + n, b + n, b - n, a - n)
        for q in P[1:-1]:
            self.disc(colour, q, w / 2)

    def disc(self, colour, at, r):
        t = np.linspace(0, 2 * np.pi, 48)
        self.area(colour, *[(at[0] + r * np.cos(q), at[1] + r * np.sin(q)) for q in t])

    def dashes(self, a0, a1, y, w=.030, step=.16):
        """The reflecting tape: light and dark grey in turn."""
        self.band((206, 210, 212), a0, a1, y - w / 2, y + w / 2)
        for a in np.arange(min(a0, a1), max(a0, a1), step):
            self.band(SILVER, a, min(a + step * .78, max(a0, a1)), y - w / 2, y + w / 2)

    def text(self, s, at, high, colour=INK, font="bold", align=.5):
        """`high`: of a capital. `align`: 0 begins there (as one reads), .5 has its middle there."""
        f = ImageFont.truetype(io.BytesIO(FONTS[font]), 400)
        cap = f.getbbox("H")
        l, t, r, b = f.getbbox(s)
        g = Image.new("L", (r - l + 8, 640), 0)
        ImageDraw.Draw(g).text((4 - l, 120), s, font=f, fill=255)
        m = high / (cap[3] - cap[1])                                  # metres of one pixel of the glyphs
        w, h = g.width * m / self.span[0] * self.im.width, g.height * m / self.span[1] * self.im.height
        g = g.resize((max(1, round(w)), max(1, round(h))), Image.LANCZOS)
        x, y = self.p(*at)
        base = (120 + cap[3]) / 640 * h
        self.im.paste(Image.new("RGB", g.size, colour), (round(x - w * align), round(y - base)), g)

    def done(self):
        self.sheet.paste(self.im.resize(self.px, Image.LANCZOS), self.at)


def police(sheet, size, k):
    """White with a bright orange band between two reflecting tapes. k: the heights of this body."""
    w, h, long = size
    a, b = -long / 2, long / 2
    lo, hi = k["band"]
    for side in ("right", "left"):
        v = View(sheet, side, size)
        f = k["front"]                                                # where the band of the doors ends and the wing's begins
        v.area(ORANGE, (k["rear"] + .10, lo), (b, lo + .16), (b, k["lamp"] + .10), (k["rear"] - .30, hi), (f + .07, hi), (f - .02, lo))
        # the wing and the corner: the orange rises to the bonnet and runs down to the bumper
        v.area(ORANGE, (f - .06, lo), (f + .03, hi), (f - .25, hi + .005), (a, k["nose"] + .10), (a, k["low"]), (a + .30, k["low"]), (a + .42, lo - .02))
        v.dashes(f + .05, k["rear"] - .30, hi + .030)
        v.dashes(f - .02, k["rear"] + .10, lo - .030)
        m = k["mark"]                                                 # a white square on its corner in the rear door
        mid, r = (lo + hi) / 2, (hi - lo) / 2 + .035
        v.area(WHITE, (m - r * 1.25, hi + .012), (m + r * 1.25, hi + .012), (m + r * .96, mid + .05), (m, lo - .020), (m - r * .96, mid + .05))
        v.text("TI", (m, mid - .025), .105, INK, "mark")
        v.text("Polizia", (k["word"], mid - .070), .150, INK)
        v.done()
    v = View(sheet, "top", size)
    c = k["cowl"]
    for s in (-1, 1):                                                 # the bonnet: orange at both sides of a white wedge
        v.area(ORANGE, (c, s * w * .5), (c, s * .50), (a + .28, s * .27), (a, s * .24), (a, s * w * .5))
        v.line(SILVER, .022, [(c, s * .475), (a + .28, s * .245), (a, s * .215)])
    v.text(k["number"], (.55, -.19), .38, INK, "bold")
    v.done()
    v = View(sheet, "front", size)
    v.band(ORANGE, -w, w, 0, k["nose"] + .06)
    v.band(WHITE, -.44, .44, 0, h)
    v.area(ORANGE, (-.44, 0), (.44, 0), (.44, k["low"] - .02), (-.44, k["low"] - .02))
    v.done()
    v = View(sheet, "back", size)
    lo, hi = k["back"]
    v.band(ORANGE, -w, w, lo, hi)
    v.dashes(-w / 2, w / 2, lo - .028)
    v.dashes(-w / 2, w / 2, hi + .028)
    v.text("Polizia", k["back_word"], k["back_high"], INK)
    v.done()


def mark(v, at, r, disc=INK, sign=YELLOW):
    """The sign of the yellow line, ours: a mountain road that climbs in bends on a round plate."""
    v.disc(disc, at, r)
    q = lambda x, y: (at[0] + v.flip * x * r, at[1] + y * r)
    v.area(sign, q(-.78, -.30), q(-.18, .62), q(.06, .28), q(.28, .56), q(.80, -.30))
    for w, pts in ((.17, [(-.55, -.56), (.35, -.34), (-.25, -.06)]), (.11, [(-.25, -.06), (.22, .10), (-.10, .28)])):
        v.line(disc, w * r, [q(*p) for p in pts])


def yellow(sheet, size, k):
    """Yellow below, a red line, black round the windows, a white roof."""
    w, h, long = size
    a, b = -long / 2, long / 2
    belt, top = k["belt"], k["top"]
    for side in ("right", "left"):
        v = View(sheet, side, size)
        v.band(YELLOW, a, b, 0, belt)
        step = [(a, k["low"]), (k["step"][0], k["low"]), (k["step"][1], belt), (b, belt)]       # lower beside the driver
        v.area(INK, *step, (b, top), (a, top))
        v.line(RED, .050, [(x, y - .02) for x, y in step])
        m, name = k[side]                                         # where the sign is and the middle of the name: not on a door
        if k.get("panel"):                                        # a light slanting field with the sign on it
            v.area((255, 246, 214), (m - .80, belt - .05), (m + .45, belt - .05), (m + .80, .36), (m - .45, .36))
        mark(v, (m, k["mid"]), k["r"])
        v.text("La Gialla", (name, k["mid"] - .02), .165, INK, "mark")
        v.text("linee di valle", (name, k["mid"] - .20), .085, INK, "light")
        for i in range(9):                                        # air for the engine, in the last window field
            y = k["air"] + i * .085
            v.band((52, 52, 55), b - .78, b - .16, y, y + .045)
        v.done()
    View(sheet, "top", size).done()
    v = View(sheet, "front", size)
    v.band(YELLOW, -w, w, 0, k["low"])
    v.band(INK, -w, w, k["low"], top)
    v.band(RED, -w, w, k["low"] - .045, k["low"] + .005)
    mark(v, (0, k["nose"]), .105)
    v.done()
    v = View(sheet, "back", size)
    v.band(YELLOW, -w, w, 0, belt)
    v.band(INK, -w, w, belt, top)
    v.band(RED, -w, w, belt - .045, belt + .005)
    v.text("La Gialla", (0, k["back"]), .150, INK, "mark")
    v.done()


def sun(v, at, r, turn=0.0, part=1.0):
    """The sign of the valley line, ours: half a sun over a ridge, for they call it the valley of the sun."""
    q = lambda x, y: (at[0] + v.flip * x * r, at[1] + y * r)
    t = np.linspace(0, np.pi, 30)
    v.area(GREEN, *[q(.46 * np.cos(i), .46 * np.sin(i)) for i in t])
    for i in np.linspace(.12, np.pi - .12, 7):
        c, s = np.cos(i), np.sin(i)
        v.area(GREEN, *[q(d * c - e * s, d * s + e * c) for d, e in ((.60, -.055), (1.0, -.10), (1.0, .10), (.60, .055))])
    v.area(GREEN, q(-1.0, -.12), q(-.35, -.30), q(.15, -.16), q(1.0, -.44), q(1.0, -.60), q(.15, -.32), q(-.35, -.46), q(-1.0, -.28))


def green(sheet, size, k):
    """White, with a green sun and wide green rays before the rear wheel."""
    w, h, long = size
    a, b = -long / 2, long / 2
    for side in ("right", "left"):
        v = View(sheet, side, size)
        v.area(INK, (a, k["low"]), (k["step"][0], k["low"]), (k["step"][1], k["belt"]), (b - .62, k["belt"]), (b - .62, k["top"]), (a, k["top"]))
        for i, x in enumerate((1.15, 1.40, 1.65, 1.90)):           # rays that bend backwards as they rise
            t = np.linspace(0, 1, 16)
            z = x + .10 * i * t + .62 * t ** 2
            y = .40 + (k["belt"] - .44) * t
            wide = .050 + .105 * t
            v.area(GREEN, *zip(z - wide / 2, y), *zip((z + wide / 2)[::-1], y[::-1]))
        m = k[side]
        sun(v, (m, k["mid"]), .30)
        v.text("linee", (m + v.flip * .42, k["mid"] + .04), .150, GREY, "bold", 0)
        v.text("del sole", (m + v.flip * .42, k["mid"] - .20), .150, INK, "bold", 0)
        v.done()
    View(sheet, "top", size).done()
    v = View(sheet, "front", size)
    v.band(INK, -w, w, k["low"] + .02, k["top"])
    sun(v, (.42, k["nose"] - .01), .10)
    v.text("linee del sole", (.28, k["nose"] - .04), .060, INK, "bold", 0)
    v.done()
    v = View(sheet, "back", size)
    sun(v, (-.56, k["back"]), .26)
    v.text("linee", (-.22, k["back"] + .03), .135, GREY, "bold", 0)
    v.text("del sole", (-.22, k["back"] - .19), .135, INK, "bold", 0)
    v.done()


def main():
    estate = dict(band=(.520, .800), front=-1.05, rear=1.02, lamp=.84, nose=.66, low=.28, mark=.52, word=-.43, cowl=-1.02, number="2112", back=(.60, .84), back_word=(0, .875), back_high=.085)
    suv = dict(band=(.620, .930), front=-.96, rear=1.05, lamp=.98, nose=.82, low=.46, mark=.66, word=-.33, cowl=-.92, number="2323", back=(.72, .98), back_word=(0, 1.030), back_high=.075)
    city = dict(belt=1.14, low=.96, step=(-4.34, -4.04), top=2.93, right=(1.28, -1.75), left=(.30, -1.55), mid=.72, r=.27, air=1.55, nose=.80, back=.94, panel=True)
    country = dict(belt=1.58, low=1.16, step=(-4.52, -4.18), top=2.93, right=(1.72, -1.10), left=(.95, -.75), mid=1.02, r=.36, air=1.72, nose=.90, back=1.29)
    valley = dict(belt=1.58, low=1.16, step=(-4.52, -4.18), top=2.86, right=-.55, left=-1.95, mid=.92, nose=.97, back=1.40)
    draw = ((police, "police_estate", estate), (police, "police_suv", suv), (yellow, "bus", city), (yellow, "coach_yellow", country), (green, "coach_green", valley))
    sheets = []
    for f, name, k in draw:
        s = Image.new("RGB", (N, N), WHITE)
        f(s, SIZES[name], k)
        sheets.append(s)
    out = Image.new("RGB", (N, N * len(sheets)))
    for i, s in enumerate(sheets):
        out.paste(s, (0, i * N))
    path = os.path.join(GAME, "traffic", "liveries.webp")
    out.save(path, lossless=True, method=4)
    print(path, out.size, os.path.getsize(path) // 1000, "kB")


if __name__ == "__main__":
    main()
