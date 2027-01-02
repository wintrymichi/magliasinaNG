"""An open fishing boat as the fishermen of the lakes have them, with an outboard motor. Our own drawing, no maker."""
import numpy as np

import materials as M
from hull import Hull
from kit import (band, cleat, edge, fender, finish, flag, on_side, pit, propeller, put, rope, round_outline, smooth_path, sweep, torus, wheel)
import shapes as s

NAME = "pesca"
HULL = Hull(
    keel=[(0, 2.55, -.13), (.25, 1.3, -.165), (.5, .05, -.19), (.7, -1.0, -.185), (.82, -1.65, -.13), (.9, -2.12, -.03), (.96, -2.48, .12), (1, -2.72, .30)],
    chine=[(0, 2.55, .70, -.055), (.25, 1.25, .78, -.060), (.5, .0, .79, -.045), (.7, -1.05, .66, .01), (.82, -1.70, .46, .08), (.9, -2.16, .28, .16),
           (.96, -2.50, .13, .26), (1, -2.74, .004, .37)],
    sheer=[(0, 2.62, .80, .40), (.25, 1.3, .92, .41), (.5, .0, .95, .46), (.7, -1.15, .82, .56), (.82, -1.90, .60, .65), (.9, -2.42, .39, .71),
           (.96, -2.80, .19, .76), (.985, -2.97, .09, .78), (1, -3.05, .010, .79)],
    swell=[(0, .03), (.5, .035), (.8, .015), (1, 0)], camber=.02)
EYE = (.30, 1.05, .75)
BONNET = (0, 1.05, -1.5)
DRIVE = (0, .30, 2.78)
PROP = (0, -.36, 2.98)


def build():
    m = M.make
    h = HULL
    body = h.solid("hull", [m("paint"), m("trim_wood"), m("oar")], edge=.07, n=70)
    band(body, "line", .05, .085, only=("paint",), into="stripe", below="under")
    # open: three wells between the thwarts would hide the floor, so it is one, following the sides
    zs = np.linspace(2.44, -2.15, 18)
    w = np.array([h.width(z, .44) for z in zs]) - .085
    low = np.array([h.width(z, .02) for z in zs]) - .05
    k = len(zs)
    at = lambda x, y: np.concatenate([np.stack([x, np.full(k, y), zs], 1), np.stack([-x[::-1], np.full(k, y), zs[::-1]], 1)])
    c = s.tube("pit", [at(np.clip(low, .01, w), .02), at(w, .44), at(w, 1.5)], [m("inside"), m("teak")], lambda i, j: 0, cap_mat=1)
    c.data.shade_flat()
    s.cut(body, c)
    parts = [body]
    for side in (1, -1):
        parts.append(sweep("rub", edge(h, 2.60, -3.02, 60, -.010, 0, side, .030), .020, "oar", 8))
        parts.append(on_side(body, "TI WINTRYMICHI", .105, "letters", -1.45, .40, side, font="Inter-SemiBold"))
        for z in (1.9, 1.1, .2, -.6, -1.35):                          # frames
            a, b = h.sheer_at(z)[0] - .10, max(h.line(z)[1] - .06, .1)
            parts.append(sweep("frame", [(side * a, .42, z), (side * (a * .6 + b * .4), .22, z), (side * b, .03, z)], .018, "oar", 6))
        y = h.sheer_at(.35)[1]
        parts.append(s.rod("lock", (side * .90, y, .35), (side * .90, y + .07, .35), .012, m("steel"), 8))
        parts.append(torus("ring", (0, 0, 0), .035, .007, "steel", 20, 6))
        put(parts[-1], (side * .90, y + .10, .35))
        # the oars lie along the sides
        x = side * .52
        parts.append(s.rod("oar", (x, .32, 1.75), (x * .86, .36, -.95), .018, m("oar"), 10))
        parts.append(s.box("blade", (x * .85, .36, -1.18), (.11, .016, .50), m("letters"), .006))
        w0, _ = h.sheer_at(2.3)
        parts.append(cleat((side * (w0 - .05), float(h.deck(w0 - .05, 2.3)), 2.3), "steel", .7))
    for z, d in ((1.35, .30), (-.35, .26), (-1.55, .26)):              # thwarts
        ww = h.width(z, .29) - .07
        parts.append(s.box("thwart", (0, .305, z), (2 * ww, .032, d), m("oar"), .008))
        parts.append(s.box("knee", (0, .16, z), (.05, .26, d * .6), m("oar"), .008))
    parts.append(s.box("cushion", (.30, .345, 1.35), (.44, .05, .30), m("green"), .02))
    # a small console for the helm, windscreen, lever
    parts.append(s.prism("console", round_outline([(.02, .28), (.66, .30), (.72, .40), (.60, .58), (.02, .60)], .04, 4), .06, .56, "x", m("gel")))
    low = smooth_path([(.07, .69, .48), (.10, .70, .36), (.31, .70, .33), (.52, .70, .36), (.55, .69, .48)], 20)
    high = low + [0, .24, .05]
    o = s.tube("screen", [low, high], [m("glass")], closed=False, caps=False)
    parts += [o, sweep("r", np.concatenate([low[:1], high, low[-1:]]), .008, "steel", 8)]
    parts.append(s.rod("column", (.31, .56, .56), (.31, .60, .66), .020, m("black"), 10))
    parts.append(s.rod("lever", (.57, .52, .50), (.60, .66, .47), .008, m("steel"), 8))
    parts.append(s.box("grip", (.60, .67, .47), (.04, .035, .035), m("black"), .01))
    # rods, net, bucket, box, fenders, rope
    for x, z in ((-.66, 2.05), (-.60, 2.18), (.66, 2.05)):
        parts.append(s.rod("rod", (x, .22, z), (x * 1.35, 2.15, z + .75), .009, m("black"), 6, .003))
        parts.append(s.rod("cork", (x, .22, z), (x * 1.06, .52, z + .12), .014, m("oar"), 8))
        parts.append(s.turned("reel", [(-.02, 0), (-.02, .035), (.02, .035), (.02, 0)], (x * 1.03, .50, z + .20), "x", [m("steel")], k=14))
    parts.append(s.turned("bucket", [(0, 0), (0, .11), (.25, .145), (.25, .135), (.015, .10), (.015, 0)], (-.40, .025, .95), "y", [m("bucket")], k=26))
    parts.append(torus("handle", (0, 0, 0), .14, .004, "steel", 26, 5))
    put(parts[-1], (-.40, .275, .95), (72, 0, 0))
    parts.append(s.box("crate", (-.34, .125, .15), (.52, .20, .36), m("fender"), .012))
    parts.append(s.box("lid", (-.34, .235, .15), (.54, .03, .38), m("gel"), .010))
    coil = [((.13 - .0006 * i) * np.cos(i * .35), .03 + .0009 * i, -1.05 + (.13 - .0006 * i) * np.sin(i * .35)) for i in range(110)]
    parts.append(rope(coil))
    bow = smooth_path([(0, .82, -2.86), (.06, .70, -2.55), (.10, .30, -2.05), (.12, .06, -1.25)], 30)
    parts.append(rope(bow, .009))
    for z in (-.9, 1.3):
        ww, y = h.sheer_at(z)
        parts.append(fender((-(ww + .07), .17, z)))
        parts.append(rope([(-(ww + .07), .46, z), (-(ww - .02), y + .02, z)], .006))
    parts.append(cleat((0, float(h.deck(0, -2.72)) + .004, -2.72), "steel", .9))
    for side, cc in ((1, "lamp_green"), (-1, "lamp_red")):
        parts.append(s.box("lamp", (side * .05, .80, -2.60), (.045, .05, .07), m(cc), .012))
    pole = (.60, .41, 2.50)
    parts.append(s.rod("pole", pole, (.60, 1.45, 2.50), .010, m("steel"), 8))
    parts.append(s.turned("lamp", [(0, .02), (.05, .02), (.06, .01), (.06, 0)], (.60, 1.45, 2.50), "y", [m("lamp_white")], k=14))
    parts.append(s.box("bracket", (0, .30, 2.66), (.34, .28, .07), m("oar"), .01))
    fixed = finish("hull", parts)
    motor = outboard(m)
    s.pivot(motor, DRIVE)
    prop = propeller("prop", .135, 3, "steel")
    prop.location = s.to_b(PROP)
    cloth = flag((.60, 1.38, 2.51), .34, .34)
    s.pivot(cloth, (.60, 1.38, 2.51))
    return {"hull": fixed, "wheel": wheel((.31, .605, .67), .15, -28, "black", "steel"), "drive": motor, "prop": prop, "flag": cloth}


def outboard(m):
    """Cowl, leg, plate and gear case."""
    rings = []
    for y, zc, hz, hx in ((.46, 2.88, .13, .11), (.50, 2.90, .20, .155), (.62, 2.92, .235, .170), (.80, 2.93, .235, .168), (.92, 2.93, .215, .155),
                          (.99, 2.92, .165, .118), (1.01, 2.91, .08, .055)):
        t = np.arange(36) / 36 * 2 * np.pi
        cx, sz = np.cos(t), np.sin(t)
        rings.append(np.stack([np.sign(cx) * np.abs(cx) ** .7 * hx, np.full(36, y), zc + np.sign(sz) * np.abs(sz) ** .7 * hz], 1))
    cowl = s.tube("cowl", rings, [m("gloss")], lambda i, j: 0)
    s.sharp(cowl, 45)
    line = [(r[0] * 1.006, .66, 2.922 + (r[2] - 2.922) * 1.006) for r in rings[2]]
    belt = sweep("belt", line, .008, "stripe", 6, True)
    neck = s.box("neck", (0, .40, 2.86), (.15, .16, .20), m("black"), .03)
    leg = s.prism("leg", round_outline([(.36, 2.79), (.36, 2.95), (-.14, 3.00), (-.58, 2.97), (-.60, 2.90), (-.40, 2.84), (-.14, 2.80)], .03, 4), -.032, .032, "x", m("black"))
    b = leg.modifiers.new("b", "BEVEL")
    b.width, b.segments, b.limit_method = .018, 3, "ANGLE"
    s.apply(leg)
    s.sharp(leg, 40)
    case = s.turned("case", [(-.17, 0), (-.14, .025), (-.05, .046), (.08, .046), (.10, .035), (.10, 0)], (0, -.36, 2.88), "z", [m("black")], k=18)
    plate = s.box("plate", (0, -.14, 2.97), (.19, .010, .28), m("black"), .003)
    clamp = s.box("clamp", (0, .37, 2.73), (.20, .18, .09), m("steel"), .015)
    return s.join("drive", [cowl, belt, neck, leg, case, plate, clamp])

