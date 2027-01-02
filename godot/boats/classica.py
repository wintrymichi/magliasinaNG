"""A mahogany runabout of the lakes as they were built about 1960, drawn by ourselves: one inboard V8, two benches, chrome.
No maker and no type."""
import numpy as np

import materials as M
from hull import Hull
from kit import (cleat, cushion, deck_line, edge, finish, flag, gauge, glass, on_side, pit, propeller, put, round_outline,
                 smooth_path, sweep, text, wheel, band)
import shapes as s

NAME = "classica"
HULL = Hull(
    keel=[(0, 3.55, -.30), (.25, 1.9, -.36), (.5, .2, -.42), (.7, -1.35, -.44), (.82, -2.35, -.38), (.9, -3.05, -.24), (.96, -3.55, .02), (1, -3.82, .36)],
    chine=[(0, 3.55, .86, -.17), (.25, 1.85, .98, -.17), (.5, .1, 1.01, -.13), (.7, -1.45, .90, -.03), (.82, -2.45, .66, .10), (.9, -3.12, .41, .22),
           (.96, -3.58, .18, .33), (1, -3.84, .004, .42)],
    sheer=[(0, 3.72, .80, .52), (.12, 2.85, .93, .55), (.25, 1.95, 1.03, .59), (.5, .1, 1.13, .69), (.7, -1.55, 1.05, .81), (.82, -2.65, .80, .90), (.9, -3.38, .53, .96),
           (.96, -3.88, .26, 1.0), (.985, -4.06, .12, 1.015), (1, -4.16, .010, 1.02)],
    swell=[(0, .075), (.3, .05), (.6, 0), (.8, -.045), (.93, -.04), (1, 0)], belly=[(0, 0), (.7, .01), (.9, .03), (1, 0)], camber=.09)
EYE = (-.36, 1.13, -.02)
BONNET = (0, 1.42, -1.15)
DRIVE = (0, -.42, 3.35)                  # the rudder's stock
PROP = (0, -.55, 3.05)


def build():
    m = M.make
    h = HULL
    body = h.solid("hull", [m("hull_wood"), m("deck_wood"), m("trim_wood")], edge=.15)
    band(body, "line", .045, .095, only=("hull_wood",), into="stripe", below="under")
    # the one well with its two benches
    pen = round_outline([(-.80, 1.55), (-.90, .3), (-.86, -.85), (-.45, -1.18), (.45, -1.18), (.86, -.85), (.90, .3), (.80, 1.55)][::-1], .22)
    pit(body, pen, -.04, 2.0, "inside", "teak")
    parts = [body]
    parts.append(sweep("coaming", deck_line(h, pen, .012), .026, "trim_wood", 12, True, .8))
    parts.append(sweep("coaming2", deck_line(h, [(x * .985, z * .99) for x, z in pen], .036), .008, "chrome", 8, True))
    # the rubbing strake, and the line of chrome on the stem
    for side in (1, -1):
        parts.append(sweep("rub", edge(h, 3.68, -4.13, 70, -.012, 0, side, .035), .019, "chrome", 8))
        parts.append(sweep("spray", [(side * (c[1] + .008), c[2] + .012, c[0]) for c in h.c(np.linspace(0, .97, 60))], .016, "trim_wood", 6))
    u = np.linspace(.90, 1, 14)
    stem = [(0, y, z - .012) for z, y in h.k(u)] + [(0, h.s(1.0)[2] - .02, h.s(1.0)[0] - .012)]
    parts.append(sweep("stem", stem, .016, "chrome", 8))
    # the engine's hatch behind the benches: two lids with a gap, louvres, hinges
    for side in (1, -1):
        q = round_outline([(side * .012, 1.86), (side * .012, 2.98), (side * .60, 2.98), (side * .64, 1.86)], .04, 4)
        parts.append(sweep("lid", deck_line(h, q, -.001), .006, "gap", 6, True, .5))
        for i in range(5):
            z = 2.10 + i * .085
            parts.append(sweep("vent", deck_line(h, [(side * x, z) for x in np.linspace(.16, .46, 8)], .006), .016, "chrome", 8, False, .55))
        for z in (2.0, 2.82):
            parts.append(s.box("hinge", (side * .612, float(h.deck(.612, z)) + .004, z), (.05, .012, .10), m("chrome"), .004))
    parts.append(torus_pad(h))
    # the windscreen, bent round the front bench
    arc = smooth_path([(-.93, -.28), (-.90, -.72), (-.66, -1.14), (-.25, -1.34), (0, -1.37), (.25, -1.34), (.66, -1.14), (.90, -.72), (.93, -.28)], 56)
    low = deck_line(h, arc, .012)
    k = np.clip((arc[:, 1] + 1.37) / 1.09, 0, 1)
    high = low + np.stack([-np.sign(arc[:, 0]) * .05 * np.abs(arc[:, 0]), .40 - .20 * k ** 2, .24 - .10 * k], 1)
    parts += glass("screen", low, high, "glass", "chrome", .012)
    parts.append(sweep("foot", low, .014, "chrome", 8))
    parts.append(s.rod("post", (0, low[len(low) // 2][1], -1.37), (0, high[len(high) // 2][1], high[len(high) // 2][2]), .009, m("chrome"), 8))
    # dashboard
    parts.append(s.prism("dash", round_outline([(.33, -1.12), (.70, -1.06), (.71, -.97), (.36, -.84)], .03, 3), -.88, .88, "x", m("trim_wood")))
    for x, r, hand in ((-.48, .062, -60), (-.32, .062, -95), (-.62, .036, 20), (-.18, .036, -10), (-.05, .036, 35)):
        parts.append(gauge((x, .54, -.896), r, -20, hand))
    parts.append(put(s.box("glove", (0, 0, 0), (.44, .19, .012), m("hull_wood"), .003), (.45, .54, -.904), (-20, 0, 0)))
    parts.append(s.rod("knob", (.45, .56, -.92), (.45, .575, -.875), .012, m("chrome"), 10))
    parts.append(s.rod("column", (-.40, .47, -.90), (-.40, .565, -.60), .022, m("chrome"), 12))
    parts.append(s.rod("lever", (-.84, .48, -.42), (-.83, .66, -.38), .009, m("chrome"), 8))
    parts.append(s.turned("ball", [(-.022, 0), (-.016, .016), (0, .022), (.016, .016), (.022, 0)], (-.83, .67, -.378), "y", [m("seat_red")], k=14))
    # benches: cream with red piping
    for z, y in ((.10, .14), (1.12, .16)):
        for x in (-.41, .41):
            parts.append(cushion("seat", (x, y + .05, z), (.78, .15, .50), "seat", 7))
            parts.append(cushion("back", (x, y + .30, z + .29), (.78, .42, .13), "seat", 7, rot=(-10, 0, 0)))
            parts.append(s.rod("pipe", (x - .39, y + .525, z + .32), (x + .39, y + .525, z + .32), .020, m("seat_red"), 10))
        parts.append(s.box("base", (0, y - .15, z + .03), (1.60, .26, .48), m("trim_wood"), .01))
    # on the deck
    for side in (1, -1):
        for z in (-2.55, 3.30):
            w, _ = h.sheer_at(z)
            parts.append(cleat((side * (w - .16), float(h.deck(w - .16, z)) + .004, z)))
    parts.append(cleat((0, float(h.deck(0, -3.55)) + .004, -3.55), k=1.3))
    for side, c in ((1, "lamp_green"), (-1, "lamp_red")):
        y = float(h.deck(.07, -3.12))
        parts.append(s.turned("lamp", [(-.10, 0), (-.085, .030), (0, .042), (.07, .030), (.10, 0)], (side * .030, y + .045, -3.12), "z", [m("chrome")], k=18))
        parts.append(s.turned("glow", [(-.05, 0), (-.045, .018), (0, .027), (.03, .02), (.035, 0)], (side * .056, y + .048, -3.155), "z", [m(c)], k=14))
    for x in (-.13, .13):                                           # horns
        y = float(h.deck(x, -2.35))
        parts.append(s.turned("horn", [(-.22, .050), (-.20, .030), (-.12, .017), (.14, .013), (.16, 0)], (x, y + .045, -2.35), "z", [m("chrome")], k=18))
        parts.append(s.rod("foot", (x, y, -2.28), (x, y + .04, -2.28), .012, m("chrome"), 8))
    pole = (0, float(h.deck(0, 3.52)), 3.52)
    parts.append(s.rod("pole", pole, (0, pole[1] + .78, pole[2] + .20), .012, m("trim_wood"), 10, .008))
    parts.append(s.turned("lamp", [(0, .016), (.045, .016), (.055, .010), (.055, 0)], (0, pole[1] + .78, pole[2] + .20), "y", [m("lamp_white")], k=12))
    # transom: step, pipes, name
    for side in (1, -1):
        parts.append(s.turned("pipe", [(-.10, .040), (.07, .040), (.07, .032), (-.06, .032)], (side * .52, .16, 3.66), "z", [m("chrome"), m("gap")], lambda i, j: 1 if i > 1 else 0, 20))
        parts.append(on_side(body, "TI WINTRYMICHI", .135, "letters", -2.55, .60, side, font="Inter-SemiBold"))
    parts.append(on_transom(h, body, "CERESIO", .17, "gold", .40))
    parts.append(on_transom(h, body, "Magliaso", .085, "gold", .25))
    # under water: shaft, strut, skeg
    parts.append(s.rod("shaft", (0, -.35, 1.6), (0, -.55, 3.02), .016, m("bronze"), 10))
    parts.append(s.box("strut", (0, -.43, 2.88), (.016, .24, .07), m("bronze"), .004))
    parts.append(s.prism("skeg", [(-.36, .6), (-.52, 1.1), (-.52, 1.45), (-.33, 1.7)], -.012, .012, "x", m("under")))
    fixed = finish("hull", parts)
    rudder = s.prism("drive", [(-.28, 3.28), (-.70, 3.30), (-.72, 3.50), (-.30, 3.47)], -.010, .010, "x", m("bronze"))
    s.pivot(rudder, DRIVE)
    prop = propeller("prop", .17, 3, "bronze")
    prop.location = s.to_b(PROP)
    cloth = flag((0, pole[1] + .74, pole[2] + .20), .46, .46)
    s.pivot(cloth, (0, pole[1] + .74, pole[2] + .20))
    return {"hull": fixed, "wheel": wheel((-.40, .575, -.585), .19, -26, "seat"), "drive": rudder, "prop": prop, "flag": cloth}


def torus_pad(h):
    """A chromed filler cap and a rail to hold on."""
    y = float(h.deck(.72, 1.75))
    a = s.turned("cap", [(0, .045), (.014, .045), (.018, .03), (.018, 0)], (.80, y + .005, 2.2), "y", [M.make("chrome")], k=20)
    b = [a]
    for side in (1, -1):
        q = [(side * .5, 3.18), (side * .5, 3.20), (side * .2, 3.22)]
        p = deck_line(h, q, .05)
        p[0][1] -= .05
        b.append(sweep("rail", p, .009, "chrome", 8))
    b.append(s.rod("rail", p[-1] * [1, 1, 1], p[-1] * [-1, 1, 1], .009, M.make("chrome"), 8))
    return s.join("caps", b)


def on_transom(h, body, words, size, mat, y, font="Inter-SemiBoldItalic"):
    """Letters on the stern."""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    import bmesh
    o = text("name", words, size, mat, font)
    hb = bmesh.new()
    hb.from_mesh(body.data)
    tree = BVHTree.FromBMesh(hb)
    for v in o.data.vertices:
        x, up = v.co.x, v.co.y
        hit = tree.ray_cast(Vector((x, -6.0, y + up)), Vector((0, 1, 0)))
        z = -hit[0].y if hit[0] else 3.6
        v.co = Vector((x, -(z + .004), y + up))
    o.data.update()
    hb.free()
    b = bmesh.new()
    b.from_mesh(o.data)
    for f in b.faces:
        f.normal_update()
        if f.normal.y > 0:
            f.normal_flip()
    b.to_mesh(o.data)
    b.free()
    return o


