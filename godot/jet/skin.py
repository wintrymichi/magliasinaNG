"""Paints the jet's one picture: colours, roughness and metal, relief (panel lines, rivets, hatches). All drawn here.

    python3 godot/jet/skin.py [pixels]        # writes jet_skin.png, jet_orm.png, jet_n.png into game/air/models
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont
from scipy.ndimage import gaussian_filter, zoom

import plan

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "game", "air", "models")
FONT = "/usr/share/fonts/opentype/inter/InterDisplay-BoldItalic.otf"
STENCIL = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
UP, LOW = (50, 60, 72), (134, 146, 156)          # slate above, light grey below
RED, BLUE, WHITE = (190, 24, 30), (22, 74, 158), (226, 229, 231)      # Ticino's red and blue


class Sheet:
    def __init__(self, px):
        self.n = px
        self.k = px / plan.SIZE
        self.rgb = Image.new("RGB", (px, px), UP)
        self.high = Image.new("L", (px, px), 128)           # relief
        self.wear = Image.new("L", (px, px), 0)             # bare metal and dirt along the lines
        self.d, self.h, self.w = ImageDraw.Draw(self.rgb), ImageDraw.Draw(self.high), ImageDraw.Draw(self.wear)
        self.rnd = np.random.default_rng(7)

    def at(self, u, v):
        return u * self.k, (plan.SIZE - v) * self.k

    def poly(self, pts, colour):
        self.d.polygon([self.at(*p) for p in pts], fill=colour)

    def tone(self, pts, by):
        """A panel a little lighter or darker than its neighbours."""
        q = [self.at(*p) for p in pts]
        x0, y0 = int(min(a for a, _ in q)), int(min(b for _, b in q))
        x1, y1 = int(max(a for a, _ in q)) + 1, int(max(b for _, b in q)) + 1
        x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, self.n), min(y1, self.n)
        if x1 <= x0 or y1 <= y0:
            return
        m = Image.new("L", (x1 - x0, y1 - y0), 0)
        ImageDraw.Draw(m).polygon([(a - x0, b - y0) for a, b in q], fill=255)
        part = self.rgb.crop((x0, y0, x1, y1))
        self.rgb.paste(part.point(lambda c: int(c * (1 + by))), (x0, y0), m)

    def groove(self, pts, width=.007, rivets=True, closed=False):
        q = [self.at(*p) for p in pts]
        if closed:
            q.append(q[0])
        w = max(int(round(width * self.k)), 1)
        self.h.line(q, fill=70, width=w, joint="curve")
        self.d.line(q, fill=(27, 31, 36), width=max(w - 1, 1))
        self.w.line(q, fill=90, width=w * 5)
        if rivets:
            p = [np.array(a, float) for a in pts] + ([np.array(pts[0], float)] if closed else [])
            for a, b in zip(p[:-1], p[1:]):
                L = np.linalg.norm(b - a)
                if L < .15:
                    continue
                d = (b - a) / L
                n = np.array([-d[1], d[0]]) * .028
                for s in np.arange(.04, L - .03, .055):
                    for side in (-1, 1):
                        self.rivet(*(a + d * s + n * side))

    def rivet(self, u, v, r=.0055):
        x, y = self.at(u, v)
        r *= self.k
        self.h.ellipse((x - r, y - r, x + r, y + r), fill=104)

    def hatch(self, u, v, a, b, corner=.03, screws=True):
        """A door with round corners."""
        x0, y1 = self.at(u, v)
        x1, y0 = self.at(u + a, v + b)
        w = max(int(.007 * self.k), 1)
        self.h.rounded_rectangle((x0, y0, x1, y1), corner * self.k, outline=66, width=w)
        self.d.rounded_rectangle((x0, y0, x1, y1), corner * self.k, outline=(26, 30, 35), width=max(w - 1, 1))
        if screws:
            m = .022
            for s in np.arange(m * 1.5, a - m, .07):
                self.rivet(u + s, v + m, .007)
                self.rivet(u + s, v + b - m, .007)
            for s in np.arange(m * 1.5, b - m, .07):
                self.rivet(u + m, v + s, .007)
                self.rivet(u + a - m, v + s, .007)

    def text(self, s, u, v, height, colour, font=FONT, flip=False, upside=False, stretch=1.0, turn=0):
        """Written with its middle at (u, v). flip: seen from the other side it reads right."""
        f = ImageFont.truetype(font, int(height * self.k * 1.38))
        x0, y0, x1, y1 = f.getbbox(s)
        m = Image.new("L", (x1 - x0 + 4, y1 - y0 + 4), 0)
        ImageDraw.Draw(m).text((2 - x0, 2 - y0), s, 255, f)
        if stretch != 1:
            m = m.resize((m.width, max(int(m.height * stretch), 1)), Image.LANCZOS)
        if flip:
            m = m.transpose(Image.FLIP_LEFT_RIGHT)
        if upside:
            m = m.transpose(Image.FLIP_TOP_BOTTOM)
        if turn:
            m = m.rotate(turn, expand=True, resample=Image.BICUBIC)
        x, y = self.at(u, v)
        self.rgb.paste(Image.new("RGB", m.size, colour), (int(x - m.width / 2), int(y - m.height / 2)), m)


def fuselage(p):
    u0, v0 = plan.SPOTS["fuse"]
    G, L = plan.GIRTH, plan.TAIL - plan.NOSE
    Z = lambda z: u0 + z - plan.NOSE
    V = lambda a: v0 + a * G
    # light below, with a soft wave; the picture is drawn a little beyond its edges
    p.poly([(0, V(-.02)), (Z(5.65), V(-.02)), (Z(5.65), V(1.02)), (0, V(1.02))], LOW)
    zs = np.linspace(-7.6, 5.7, 90)
    edge = lambda z: .235 + .022 * math.sin(z * .9 + .6) + .03 * max(0, (-z - 5) / 2.4)
    p.poly([(Z(z), V(edge(z))) for z in zs] + [(Z(z), V(1 - edge(z))) for z in zs[::-1]], UP)
    # the nose cone is another material, darker
    p.poly([(0, V(-.02)), (Z(-6.05), V(-.02)), (Z(-6.05), V(1.02)), (0, V(1.02))], (44, 48, 53))
    # black against the glare before the windscreen
    p.poly([(Z(-6.05), V(.44)), (Z(-4.7), V(.405)), (Z(-4.7), V(.595)), (Z(-6.05), V(.56))], (20, 22, 24))
    # stripe of red and blue from the nose back along the side
    for m in (lambda a: a, lambda a: 1 - a):
        for lo, hi, c in ((.262, .285, RED), (.2875, .3105, BLUE)):
            k = np.linspace(-6.05, -2.4, 40)
            grow = lambda z: min((z + 6.05) / 1.2, 1)
            mid = .2863
            p.poly([(Z(z), V(m(mid + (lo - mid) * grow(z)))) for z in k] + [(Z(z), V(m(mid + (hi - mid) * grow(z)))) for z in k[::-1]], c)
    frames = [-6.05, -5.45, -4.88, -4.15, -3.3, -2.5, -1.7, -.9, -.1, .75, 1.6, 2.45, 3.3, 4.1, 4.85, 5.35]
    longs = [0, .09, .175, .255, .335, .42, .5, .58, .665, .745, .825, .91]
    for a, b in zip(frames[:-1], frames[1:]):
        for c, d in zip(longs, longs[1:] + [1]):
            if p.rnd.random() < .8:
                p.tone([(Z(a), V(c)), (Z(b), V(c)), (Z(b), V(d)), (Z(a), V(d))], p.rnd.uniform(-.06, .06))
    for z in frames:
        p.groove([(Z(z), V(-.02)), (Z(z), V(1.02))])
    for i, a in enumerate(longs + [1]):
        for j, (b, c) in enumerate(zip(frames[:-1], frames[1:])):
            if a in (0, .5, 1, .255, .745) or (i * 7 + j * 3) % 5 != 0:
                p.groove([(Z(b), V(a)), (Z(c), V(a))])
    for z, a, w, h in ((-5.32, .19, .34, .26), (-5.32, .765, .34, .26), (-4.72, .12, .42, .3), (-4.72, .83, .42, .3), (-3.2, .185, .5, .32), (-3.2, .765, .5, .32),
                       (-.7, .44, .45, .3), (.95, .52, .5, .34), (1.8, .43, .45, .35), (2.7, .52, .42, .3), (3.5, .44, .42, .35), (4.25, .1, .42, .4),
                       (4.25, .82, .42, .4), (2.7, .02, .45, .35), (3.5, .92, .4, .35)):
        p.hatch(Z(z), V(a), w, h)
    # hot metal round the nozzle
    p.poly([(Z(5.35), V(-.02)), (Z(5.66), V(-.02)), (Z(5.66), V(1.02)), (Z(5.35), V(1.02))], (86, 78, 72))
    # names under the canopy, on both sides; the picture is stretched there as the fuselage is thinner than the sheet
    girth = 3.45
    for a, up in ((.342, False), (.658, True)):
        # on the right side forward is to the right of who looks: turned by half a turn; the left side is the sheet turned over
        p.text("WINTRYMICHI", Z(-3.55), V(a), .115, WHITE, stretch=G / girth, flip=not up, upside=up)
    for a, up in ((.21, False), (.79, True)):
        p.text("TICINO DRIVE", Z(-3.6), V(a), .055, (38, 44, 52), STENCIL, stretch=G / girth, flip=not up, upside=up)
    for z, a, s in ((-5.0, .3, "RESCUE"), (-2.75, .31, "NO STEP"), (.6, .37, "NO STEP"), (3.0, .36, "NO STEP")):
        for aa, up in ((a, False), (1 - a, True)):
            p.text(s, Z(z), V(aa), .035, (176, 160, 60) if s == "RESCUE" else (150, 158, 166), STENCIL, stretch=1.6, flip=not up, upside=up)


def wing(p, region):
    u0, v0 = plan.SPOTS[region]
    top = region == "wing_top"
    U, V = lambda z: u0 + z + 1.15, lambda x: v0 + x - .75
    w = np.array(plan.WING)
    le, te = lambda x: float(np.interp(x, w[:, 0], w[:, 1])), lambda x: float(np.interp(x, w[:, 0], w[:, 2]))
    base = UP if top else LOW
    p.poly([(u0 - .05, v0 - .05), (u0 + 5.35, v0 - .05), (u0 + 5.35, v0 + 4.05), (u0 - .05, v0 + 4.05)], base)
    # leading edge darker, slanting bands of red and blue near the tip
    p.poly([(U(le(x)) - .1, V(x)) for x in (.75, 2.6, 4.7)] + [(U(le(x) + .16), V(x)) for x in (4.7, 2.6, .75)], (72, 80, 90) if top else (112, 122, 132))
    slant = lambda x, z: (U(z), V(x))
    for a, b, c in ((3.02, 3.42, RED), (3.46, 3.86, BLUE)):
        p.poly([slant(a + .5, 1.0), slant(b + .5, 1.0), slant(b - .1, 4.3), slant(a - .1, 4.3)], c)
    spans, chords = [.8, 1.3, 1.85, 2.64, 3.25, 3.9, 4.5], [.04, .16, .34, .52, .70]
    cut = lambda x, t: (U(le(x) + (te(x) - le(x)) * t), V(x))
    for a, b in zip(spans[:-1], spans[1:]):
        for c, d in zip(chords[:-1], chords[1:]):
            p.tone([cut(a, c), cut(b, c), cut(b, d), cut(a, d)], p.rnd.uniform(-.06, .06))
    for x in spans[1:]:
        p.groove([cut(x, .04), cut(x, .70)])
    for t in chords[1:]:
        p.groove([cut(x, t) for x in (.8, 2.6, 4.55)])
    for a, b in ((1.32, 2.60), (2.68, 4.16)):
        for x in np.linspace(a, b, 4)[1:-1]:
            p.groove([cut(x, .84), cut(x, .985)], rivets=False)
    for x, t, a, b in ((1.42, .38, .42, .3), (2.0, .2, .34, .28), (2.05, .55, .3, .3), (2.8, .38, .3, .26), (3.4, .2, .22, .26)):
        q = cut(x, t)
        p.hatch(q[0], q[1], a, b)
    if top:
        for x in (1.62, 2.3):
            q = cut(x, .765)
            p.text("NO STEP", q[0], q[1], .05, (160, 168, 176), STENCIL, turn=90)


def fin(p, region):
    u0, v0 = plan.SPOTS[region]
    f = np.array(plan.FIN)
    U, V = lambda z: u0 + z - 2.45, lambda y: v0 + y + .1
    le, te = lambda y: float(np.interp(y, f[:, 0], f[:, 1])), lambda y: float(np.interp(y, f[:, 0], f[:, 2]))
    p.poly([(u0 - .05, v0 - .02), (u0 + 3.6, v0 - .02), (u0 + 3.6, v0 + 2.42), (u0 - .05, v0 + 2.42)], UP)
    if region != "fin_in":
        # the canton's red and blue, side by side, slanting with the leading edge
        s = lambda y, off: (U(3.05 + y * .92 + off), V(y))
        p.poly([s(-.1, .25), s(-.1, 1.15), s(2.4, 1.15), s(2.4, .25)], RED)
        p.poly([s(-.1, 1.21), s(-.1, 3.4), s(2.4, 3.4), s(2.4, 1.21)], BLUE)
        p.poly([s(-.1, 1.15), s(-.1, 1.21), s(2.4, 1.21), s(2.4, 1.15)], WHITE)
        p.text("TI", U(4.60), V(1.18), .42, WHITE, flip=region == "fin_r")
        p.text("001", U(4.98), V(.26), .13, WHITE, flip=region == "fin_r")
    else:
        p.poly([(u0 - .05, V(1.95)), (u0 + 3.6, V(1.95)), (u0 + 3.6, V(2.4)), (u0 - .05, V(2.4))], RED)
    cut = lambda y, t: (U(le(y) + (te(y) - le(y)) * t), V(y))
    for y in (.1, .55, 1.0, 1.4, 1.72, 2.0):
        p.groove([cut(y, .05), cut(y, .72 if y < 1.7 else .97)])
    for t in (.07, .3, .5):
        p.groove([cut(-.1, t), cut(2.2, t)])
    for a, b in zip((.1, .55, 1.0, 1.4), (.55, 1.0, 1.4, 1.72)):
        for c, d in ((.07, .3), (.3, .5), (.5, .7)):
            p.tone([cut(a, c), cut(b, c), cut(b, d), cut(a, d)], p.rnd.uniform(-.05, .05))
    for y in (.75, 1.3):
        p.groove([cut(y, .78), cut(y, .98)], rivets=False)


def rest(p):
    for region, colour in (("canard_top", UP), ("canard_low", LOW)):
        u0, v0 = plan.SPOTS[region]
        U, V = lambda z: u0 + z + 2.15, lambda x: v0 + x - 1.15
        p.poly([(u0 - .05, v0 - .05), (u0 + 1.9, v0 - .05), (u0 + 1.9, v0 + 1.7), (u0 - .05, v0 + 1.7)], colour)
        p.poly([(u0 - .05, V(2.42)), (u0 + 1.9, V(2.42)), (u0 + 1.9, V(2.85)), (u0 - .05, V(2.85))], RED)
        c = np.array(plan.CANARD)
        cut = lambda x, t: (U(float(np.interp(x, c[:, 0], c[:, 1] + (c[:, 2] - c[:, 1]) * t))), V(x))
        for t in (.12, .55):
            p.groove([cut(1.25, t), cut(2.7, t)])
        for x in (1.6, 2.05, 2.42):
            p.groove([cut(x, .12), cut(x, .95)])
    for region, low, high in (("intake_r", 1.1, 2.5), ("intake_l", 1.1, 2.5), ("intake_top", .3, 1.75), ("intake_low", .3, 1.75)):
        u0, v0 = plan.SPOTS[region]
        U, V = lambda z: u0 + z + 2.7, lambda y: v0 + y - low
        side = region[-2] == "_"
        base = UP if region == "intake_top" else LOW
        p.poly([(u0 - .08, v0 - .04), (u0 + 6.05, v0 - .04), (u0 + 6.05, v0 + high - low + .04), (u0 - .08, v0 + high - low + .04)], base)
        if side:
            zs = np.linspace(-2.8, 3.4, 60)
            p.poly([(U(z), V(1.93 + .05 * math.sin(z * 1.3))) for z in zs] + [(U(3.4), V(2.55)), (U(-2.8), V(2.55))], UP)
        frames = [-1.9, -1.2, -.35, .5, 1.35, 2.1, 2.8]
        lines = [1.36, 1.62, 1.93, 2.14] if side else [.72, 1.05, 1.32]
        for a, b in zip(frames[:-1], frames[1:]):
            for c, d in zip(lines[:-1], lines[1:]):
                p.tone([(U(a), V(c)), (U(b), V(c)), (U(b), V(d)), (U(a), V(d))], p.rnd.uniform(-.06, .06))
        for z in frames:
            p.groove([(U(z), V(low - .02)), (U(z), V(high))])
        for y in lines:
            p.groove([(U(-2.0), V(y)), (U(3.2), V(y))])
        if side:
            flip = region == "intake_r"
            # the mouth warns: a thin red edge, and the name of the game on the side
            slant = lambda y: -2.35 - .62 * (y - 1.84)
            p.poly([(U(slant(1.2) + .16), V(1.2)), (U(slant(2.4) + .16), V(2.4)), (U(slant(2.4) + .20), V(2.4)), (U(slant(1.2) + .20), V(1.2))], RED)
            p.hatch(U(-1.05), V(1.42), .5, .34)
            p.hatch(U(.62), V(1.98), .5, .14)
            p.text("PERICOLO", U(-1.72), V(1.78), .06, RED, STENCIL, flip=flip)
            p.text("PRESA D'ARIA", U(-1.72), V(1.70), .036, (40, 46, 52), STENCIL, flip=flip)
    for region in ("boom_side", "boom_top"):
        u0, v0 = plan.SPOTS[region]
        p.poly([(u0 - .05, v0 - .05), (u0 + 5.2, v0 - .05), (u0 + 5.2, v0 + .75), (u0 - .05, v0 + .75)], UP)
        for z in (1.8, 2.6, 3.4, 4.2, 5.0):
            p.groove([(u0 + z - .8, v0), (u0 + z - .8, v0 + .7)])
    u0, v0 = plan.SPOTS["misc"]
    p.poly([(u0 - .05, v0 - .05), (u0 + 2.2, v0 - .05), (u0 + 2.2, v0 + .8), (u0 - .05, v0 + .8)], (36, 43, 51))


def noise(n, cells, rnd, stretch=1):
    a = rnd.random((cells + 3, cells // stretch + 3)).astype(np.float32)
    z = zoom(a, (n / cells, n / (cells // stretch)), order=1)
    return z[:n, :n]


def finish(p, size):
    f = lambda im: np.asarray(im.resize((size, size), Image.BOX), np.float32) / 255
    rgb, high, wear = f(p.rgb), f(p.high), gaussian_filter(f(p.wear), size / 2048 * 1.2)
    rnd = np.random.default_rng(3)
    # dirt is drawn back by the air: long along u, short across
    streak = noise(size, 512, rnd, 8) * .6 + noise(size, 1024, rnd, 16) * .4
    cloud = noise(size, 24, rnd) * .5 + noise(size, 80, rnd) * .3 + noise(size, 300, rnd) * .2
    grime = np.clip(wear * (.35 + 1.1 * streak), 0, 1)
    k = 1 + (cloud - .5) * .16 + (streak - .5) * .10
    rgb = rgb * k[..., None]
    rgb = rgb * (1 - .38 * grime[..., None]) + np.array([.10, .095, .09]) * .38 * grime[..., None]
    # paint gone at some edges
    chips = (noise(size, 1700, rnd) > .93) & (wear > .22) & (cloud > .55)
    rgb[chips] = (.52, .53, .54)
    rough = np.clip(.44 + (cloud - .5) * .22 + grime * .22 + (streak - .5) * .10, .2, .95)
    metal = np.full_like(rough, .12)
    rough[chips], metal[chips] = .35, .9
    u0, v0 = plan.SPOTS["fuse"]
    a, b = int((u0 + 5.35 - plan.NOSE) / plan.SIZE * size), int((u0 + 5.7 - plan.NOSE) / plan.SIZE * size)
    y0 = int((1 - (v0 + plan.GIRTH + .1) / plan.SIZE) * size)
    rough[y0:, a:b], metal[y0:, a:b] = .38 + .2 * streak[y0:, a:b], .85
    Image.fromarray((np.clip(rgb, 0, 1) * 255).astype(np.uint8)).save(os.path.join(OUT, "jet_skin.png"), optimize=True)
    orm = np.stack([np.ones_like(rough), rough, metal], -1)
    Image.fromarray((orm * 255).astype(np.uint8)).resize((size // 2, size // 2), Image.BOX).save(os.path.join(OUT, "jet_orm.png"), optimize=True)
    # relief: metres of depth over metres of width; panels bulge a little between their rivets
    m = plan.SIZE / size
    h = (high - .5) * .010 + (gaussian_filter(cloud, size / 500) - .5) * .004
    gy, gx = np.gradient(h, m)
    n = np.stack([-gx, gy, np.ones_like(gx)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    Image.fromarray(((n * .5 + .5) * 255).round().astype(np.uint8)).save(os.path.join(OUT, "jet_n.png"), optimize=True)


def main(size=4096):
    p = Sheet(size * 2)
    fuselage(p)
    for r in ("wing_top", "wing_low"):
        wing(p, r)
    for r in ("fin_r", "fin_l", "fin_in"):
        fin(p, r)
    rest(p)
    os.makedirs(OUT, exist_ok=True)
    finish(p, size)


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 4096)
