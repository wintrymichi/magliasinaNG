"""A fast sports boat: a deep V, two bucket seats and a bench, V8 with an outdrive and two propellers that turn against each other.
Our own drawing, no maker and no type."""
import numpy as np

import materials as M
from classica import on_transom
from hull import Hull
from kit import (band, cleat, cushion, deck_line, edge, finish, flag, glass, on_side, pit, propeller, put, round_outline, smooth_path,
                 sweep, wheel)
import shapes as s

NAME = "offshore"
HULL = Hull(
    keel=[(0, 3.95, -.42), (.25, 2.0, -.46), (.5, .1, -.50), (.7, -1.55, -.50), (.82, -2.65, -.40), (.9, -3.45, -.20), (.96, -4.05, .12), (1, -4.45, .46)],
    chine=[(0, 3.95, .96, -.06), (.25, 1.95, 1.03, -.06), (.5, .0, 1.03, -.02), (.7, -1.65, .88, .07), (.82, -2.75, .63, .19), (.9, -3.52, .39, .30),
           (.96, -4.10, .18, .42), (1, -4.48, .004, .54)],
    sheer=[(0, 4.02, 1.04, .62), (.25, 2.0, 1.15, .66), (.5, .0, 1.18, .73), (.7, -1.85, 1.03, .83), (.82, -3.05, .77, .90), (.9, -3.90, .52, .93),
           (.96, -4.52, .27, .945), (.985, -4.80, .13, .95), (1, -4.94, .010, .95)],
    swell=[(0, .02), (.5, .02), (.75, -.01), (.93, -.03), (1, 0)], camber=.13)
EYE = (.42, 1.20, 1.02)
BONNET = (0, 1.45, -.6)
DRIVE = (0, .10, 4.10)
PROP = (0, -.52, 4.52)


def build():
    m = M.make
    h = HULL
    body = h.solid("hull", [m("paint"), m("gel"), m("gloss")], edge=.10)
    band(body, "line", .10, .155, only=("paint",), into="stripe", below="under_dark")
    well = round_outline([(-.86, 2.35), (-.92, .9), (-.86, -.02), (-.5, -.30), (.5, -.30), (.86, -.02), (.92, .9), (.86, 2.35)][::-1], .16)
    pit(body, well, .02, 2.2, "inside_dark", "gel_grey")
    parts = [body]
    parts.append(sweep("coaming", deck_line(h, well, .008), .030, "seat_dark", 10, True, .7))
    for side in (1, -1):
        parts.append(sweep("rub", edge(h, 3.98, -4.90, 70, -.008, 0, side, .022), .020, "rubber", 8))
        u = np.linspace(.02, .96, 60)
        parts.append(sweep("chine", [(side * (c[1] + .012), c[2] + .004, c[0]) for c in h.c(u)], .022, "under_dark", 6))
        for f, last in ((.38, .86), (.70, .92)):                      # strakes on the bottom, they lift and throw the water aside
            line = []
            for a in np.linspace(.03, last, 40):
                kz, ky = h.k(a)
                cz, cx, cy = h.c(a)
                line.append((side * cx * f, ky + (cy - ky) * f - .004, kz + (cz - kz) * f))
            parts.append(sweep("strake", line, .016, "under_dark", 5))
        # the coloured sweep along the side, and the letters
        parts.append(on_side(body, "TI WINTRYMICHI", .15, "letters", -2.25, .62, side, font="Inter-BoldItalic"))
    parts.append(on_transom(h, body, "BREVA", .16, "letters", .40, "Inter-BoldItalic"))
    # dark panel on the foredeck with a hatch
    q = round_outline([(-.36, -1.05), (.36, -1.05), (.10, -3.55), (-.10, -3.55)], .09)
    parts.append(patch(h, q, .006, "gloss"))
    q = round_outline([(-.25, -1.75), (.25, -1.75), (.19, -2.30), (-.19, -2.30)], .07)
    parts.append(patch(h, q, .030, "glass_dark"))
    parts.append(sweep("hatch", deck_line(h, q, .026), .014, "steel", 8, True))
    # a low dark screen
    arc = smooth_path([(-.98, .72), (-.97, .25), (-.78, -.30), (-.34, -.62), (0, -.68), (.34, -.62), (.78, -.30), (.97, .25), (.98, .72)], 56)
    low = deck_line(h, arc, .010)
    k = np.clip((arc[:, 1] + .68) / 1.40, 0, 1)
    high = low + np.stack([-np.sign(arc[:, 0]) * .09 * np.abs(arc[:, 0]), .36 - .26 * k ** 1.6, .36 - .20 * k], 1)
    parts += glass("screen", low, high, "glass_dark", "black", .011)
    # dashboard with two screens
    parts.append(s.prism("dash", round_outline([(.34, -.34), (.76, -.28), (.78, -.12), (.72, -.04), (.40, .04)], .04, 4), -.84, .84, "x", m("seat_dark")))
    for x, w in ((.24, .24), (.56, .24)):
        parts.append(put(s.box("bezel", (0, 0, 0), (w + .03, .17, .014), m("gloss"), .006), (x, .585, -.008), (-14, 0, 0)))
        parts.append(put(s.box("show", (0, 0, .009), (w, .145, .004), m("screen")), (x, .585, -.008), (-14, 0, 0)))
    for i in range(6):
        parts.append(s.rod("switch", (.20 + i * .075, .462, .012), (.20 + i * .075, .470, .036), .010, m("steel"), 8))
    parts.append(s.rod("column", (.42, .52, .0), (.42, .60, .24), .026, m("black"), 12))
    parts.append(s.box("quadrant", (.80, .46, .42), (.07, .10, .20), m("gloss"), .015))
    for z in (.39, .45):
        parts.append(s.rod("lever", (.80, .50, z), (.80, .66, z - .05), .009, m("steel"), 8))
        parts.append(s.box("grip", (.80, .67, z - .055), (.05, .045, .03), m("seat_red"), .010))
    # buckets
    for x in (-.42, .42):
        parts.append(s.box("stand", (x, .14, .86), (.34, .24, .36), m("gloss"), .03))
        parts.append(cushion("seat", (x, .32, .84), (.42, .13, .48), "seat_dark", 4))
        parts.append(cushion("back", (x, .70, 1.13), (.42, .66, .11), "seat_dark", 4, rot=(-11, 0, 0)))
        for a in (-.235, .235):
            parts.append(put(s.box("bolster", (0, 0, 0), (.075, .58, .19), m("seat_red"), .03), (x + a, .66, 1.06), (-11, 0, 0)))
            parts.append(s.box("wing", (x + a, .36, .86), (.07, .13, .46), m("seat_red"), .03))
    # the bench aft and the hatch over the engine: a place to lie in the sun
    parts.append(s.box("base", (0, .14, 1.98), (1.62, .24, .56), m("inside_dark"), .02))
    parts.append(cushion("seat", (0, .33, 1.95), (1.60, .14, .56), "seat_dark", 9))
    parts.append(cushion("back", (0, .64, 2.28), (1.60, .50, .12), "seat_dark", 9, rot=(-8, 0, 0)))
    y = float(h.deck(0, 3.0))
    parts.append(cushion("pad", (0, y + .045, 2.98), (1.30, .10, 1.10), "seat_dark", 7))
    parts.append(s.box("pad_edge", (0, y + .01, 2.98), (1.36, .08, 1.16), m("seat_red"), .03))
    for side in (1, -1):                                              # scoops
        yy = float(h.deck(.86, 2.9))
        rings = [s.ring(.085, yy + top, yy + .02, yy - .06, 4, 20, side * .89, z) for z, top in ((2.62, .12), (2.72, .13), (2.90, .115), (3.15, .07), (3.42, -.02))]
        parts.append(s.tube("scoop", rings, [m("paint")]))
        parts.append(s.box("mouth", (side * .89, yy + .060, 2.618), (.125, .075, .02), m("gap")))
    # the arch with its lamp
    bow = [(-1.06, .62, 2.62), (-1.02, 1.05, 2.86), (-.86, 1.30, 3.00), (0, 1.36, 3.04), (.86, 1.30, 3.00), (1.02, 1.05, 2.86), (1.06, .62, 2.62)]
    parts.append(sweep("arch", smooth_path(bow, 48), .045, "gloss", 12, False, .55))
    parts.append(s.turned("lamp", [(0, .022), (.05, .022), (.062, .012), (.062, 0)], (0, 1.385, 3.04), "y", [m("lamp_white")], k=14))
    for side, c in ((1, "lamp_green"), (-1, "lamp_red")):
        w, yy = h.sheer_at(-3.55)
        parts.append(s.box("lamp", (side * (w - .05), float(h.deck(w - .05, -3.55)) + .018, -3.55), (.05, .04, .16), m(c), .014))
        for z in (-3.95, .55, 3.72):
            w, _ = h.sheer_at(z)
            parts.append(cleat((side * (w - .075), float(h.deck(w - .075, z)) + .003, z), "steel", .85))
        line = edge(h, -1.5, -3.3, 24, .10, .075, side)
        line[0][1] -= .08
        line[-1][1] -= .08
        parts.append(sweep("rail", line, .011, "steel", 8))
    parts.append(s.turned("bow", [(-.02, 0), (-.02, .030), (.03, .030), (.03, 0)], (0, .80, -4.80), "z", [m("steel")], k=14))
    # the stern: platform, pipes, drive
    parts.append(s.box("platform", (0, .10, 4.32), (1.70, .055, .62), m("gel"), .02))
    parts.append(s.box("tread", (0, .129, 4.32), (1.56, .006, .50), m("teak")))
    for side in (1, -1):
        parts.append(s.rod("stay", (side * .6, .09, 4.5), (side * .6, -.12, 3.96), .015, m("steel"), 8))
        for x in (.30, .48):
            parts.append(s.turned("pipe", [(-.12, .052), (.10, .052), (.10, .043), (-.06, .043)], (side * x, .30, 4.02), "z", [m("steel"), m("gap")],
                                  lambda i, j: 1 if i > 1 else 0, 20))
        parts.append(s.box("tab", (side * .66, -.17, 4.10), (.42, .012, .30), m("steel"), .004))
    parts.append(s.box("gimbal", (0, -.10, 4.0), (.42, .36, .10), m("black"), .03))
    pole = (.82, float(h.deck(.82, 3.80)), 3.80)
    parts.append(s.rod("pole", pole, (pole[0], pole[1] + .62, pole[2] + .16), .009, m("steel"), 8))
    fixed = finish("hull", parts)
    leg = [s.prism("leg", round_outline([(.06, 4.08), (.06, 4.40), (-.26, 4.47), (-.72, 4.40), (-.80, 4.30), (-.60, 4.20), (-.26, 4.12)], .05, 4), -.055, .055, "x", m("black")),
           s.turned("bullet", [(-.28, 0), (-.24, .03), (-.10, .068), (.12, .068), (.16, .05), (.16, 0)], (0, -.52, 4.34), "z", [m("black")], k=20),
           s.box("plate", (0, -.24, 4.44), (.30, .014, .44), m("black"), .005)]
    for o in leg[:1]:
        b = o.modifiers.new("b", "BEVEL")
        b.width, b.segments, b.limit_method = .025, 3, "ANGLE"
        s.apply(o)
        s.sharp(o, 40)
    drive = s.join("drive", leg)
    s.pivot(drive, DRIVE)
    prop = s.join("prop", [propeller("p1", .19, 3, "steel"), put(propeller("p2", .17, 4, "steel"), (0, 0, .15))])
    prop.location = s.to_b(PROP)
    cloth = flag((pole[0], pole[1] + .60, pole[2] + .155), .36, .36)
    s.pivot(cloth, (pole[0], pole[1] + .60, pole[2] + .155))
    return {"hull": fixed, "wheel": wheel((.42, .605, .25), .175, -20, "seat_dark", "steel"), "drive": drive, "prop": prop, "flag": cloth}


def patch(h, outline, up, mat, n=14):
    """A thin piece that follows the deck inside an outline that is the same on both sides."""
    q = np.asarray(outline, float)
    zs = np.linspace(q[:, 1].min() + .002, q[:, 1].max() - .002, 26)
    rings = []
    for z in zs:
        hit = []
        for a, b in zip(q, np.roll(q, -1, 0)):
            if (a[1] - z) * (b[1] - z) < 0:
                hit.append(abs(a[0] + (b[0] - a[0]) * (z - a[1]) / (b[1] - a[1])))
        x = np.linspace(-max(hit), max(hit), n)
        top = np.stack([x, h.deck(x, np.full(n, z)) + up, np.full(n, z)], 1)
        rings.append(np.concatenate([top, top[::-1] - [0, up + .01, 0]]))
    return s.tube("patch", rings, [M.make(mat)])

