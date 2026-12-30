"""Compatta: a modern five-door hatchback."""
import numpy as np

import carlib as c
import kit
from carlib import Curve, poly, rot, smax, smin, smooth
from kit import corner_view, grown, view
from shape import AXLE, HUB, Shape

NAME = "compatta"
PAINT = (.40, .012, .010)


class Body(Shape):
    lo, hi = (0, .10, -2.12), (1.0, 1.55, 2.12)

    def set(self):
        self.plan = Curve((-2.05, .80), (-1.6, .868), (-1.0, .882), (0, .886), (.9, .888), (1.5, .876), (2.05, .82))
        self.shoulder = Curve((-2.05, .64), (-1.3, .735), (0, .80), (1.3, .845), (2.05, .86))
        self.section = Curve((-.66, .070), (-.52, .030), (-.36, .022), (-.20, .026), (-.07, .008), (0, 0), (.07, .012), (.16, .055), (.3, .15))
        self.deck = Curve((-2.1, .70), (-1.9, .755), (-1.5, .845), (-.95, .935), (0, .95), (1.4, .965), (2.1, .95))
        self.crown = Curve((-2.1, .07), (-1.5, .075), (-.9, .05), (0, .03), (2, .02))
        self.nose = Curve((.15, -1.90), (.25, -1.985), (.38, -2.02), (.55, -2.022), (.68, -1.985), (.78, -1.90), (.9, -1.72))
        self.nose_bow = (.13, .42)
        self.tail = Curve((.15, 1.93), (.28, 1.985), (.45, 2.005), (.62, 1.995), (.80, 1.955), (1.0, 1.90))
        self.tail_bow = (.06, .22)
        self.floor = Curve((-2.0, .195), (-1.6, .175), (0, .165), (1.6, .19), (2.0, .25))
        self.edge, self.corner_f, self.corner_r = .085, .07, .07
        self.creases = (
            (Curve((-1.3, .70), (0, .775), (1.9, .855)), Curve((-1.75, 0), (-1.3, .006), (0, .011), (1.4, .011), (1.9, .004)), .016, 1),
            (Curve((-1, .33), (0, .345), (1, .42)), Curve((-1.0, 0), (-.7, .010), (0, .013), (.75, .010), (1.0, 0)), .025, -1),
        )
        self.bonnet = lambda x, z: .010 * (1 - smooth(-.03, .03, x - (.52 + .13 * (z + 1.0)))) * smooth(-1.95, -1.7, z)
        self.cab = dict(belt=.93, plan=Curve((-1.0, .74), (-.4, .800), (.4, .822), (1.2, .79), (1.9, .69)),
                        lean=.30, curve=.32,
                        roof=Curve((-.9, 1.33), (-.3, 1.425), (.3, 1.468), (.95, 1.445), (1.6, 1.352), (2.0, 1.27)),
                        roof_crown=.030, r_roof=.055, r_pillar=.045, r_back=.05,
                        screen=((-1.07, .90), (-.20, 1.42), .20, .035),
                        back=((1.93, .93), (1.46, 1.385), .12, .025), fillet=.018)

    def extra(self, P, b):
        # the roof's spoiler over the rear window
        x, y, z = np.abs(P[:, 0]), P[:, 1], P[:, 2]
        top = self.cab["roof"](z) + .004 - .028 * (x / .6) ** 2
        s = smax((y - top), (top - .030 - .05 * np.maximum(1.68 - z, 0) - y), .012)
        s = smax(s, z - (1.690 - .10 * x ** 2), .012)
        s = smax(s, 1.34 - z, .01)
        s = smax(s, x - (.575 - .14 * (z - 1.35)), .02)
        return smin(b, s, .012)


def build(h=.0185, out=None):
    b = Body()
    k = kit.Skin(b, h)
    k.flow(-.10, -.055, .035, .07)
    k.cut("under", lambda P: P[:, 1] - b.floor(P[:, 2]) - .010)
    k.arches()

    # --- windows
    dlo = view("side", [(-1.0, .962), (1.17, 1.008), (1.36, 1.075), (1.20, 1.255), (.90, 1.385), (-.35, 1.392), (-.80, 1.2)], .022, out=.4)
    dlo = kit.behind_screen(b, dlo, .062)
    k.cut("seal", grown(dlo, .013))
    k.cut("pillar", dlo, "seal")
    k.cut("quarter", view("side", [(-1, .9), (-.555, .9), (-.555, 1.5), (-1, 1.5)]), "pillar")
    k.cut("win_f", view("side", [(-.530, .9), (.300, .9), (.250, 1.5), (-.530, 1.5)]), "pillar")
    k.cut("win_r", view("side", [(.375, .9), (1.045, .9), (.96, 1.5), (.325, 1.5)]), "pillar")
    k.cut("quarter2", view("side", [(1.075, .9), (1.6, .9), (1.6, 1.5), (.99, 1.5)]), "pillar")
    ws = kit.screen_view(b, .945, 1.402, .050)
    k.cut("frit", ws)
    k.cut("screen", grown(ws, -.026), "frit")
    rw = view("front", [(0, 1.02), (.60, 1.025), (.515, 1.318), (0, 1.33)], .04, back=1.2)
    k.cut("rfrit", rw)
    k.cut("rscreen", grown(rw, -.030), "rfrit")

    # --- lamps
    head = corner_view([(.40, .672), (.62, .640), (.86, .660), (1.02, .742), (.94, .762), (.66, .728), (.42, .716)], .010, -1.93, .62)
    k.cut("head", head)
    tail = corner_view([(.47, .800), (.80, .790), (.99, .800), (1.02, .875), (.80, .905), (.62, .872), (.47, .868)], .014, 1.86, .62, 1)
    k.cut("tail", tail)
    k.cut("tailbar", view("front", [(0, .815), (.455, .815), (.455, .853), (0, .853)], .004, back=1.4))

    # --- openings of the front
    grille = view("front", [(0, .285), (.52, .285), (.63, .345), (.555, .505), (0, .505)], .022, front=-1.5)
    k.cut("grille", grille)
    slot = view("front", [(0, .655), (.37, .668), (.37, .698), (0, .692)], .008, front=-1.5)
    k.cut("slot", slot)
    duct = corner_view([(.735, .300), (.90, .335), (.955, .52), (.875, .555), (.80, .45)], .018, -1.93, .62)
    k.cut("duct", duct)
    k.cut("lip", lambda P: np.maximum(P[:, 1] - .238 - .03 * smooth(-1.95, -1.6, P[:, 2]), P[:, 2] + 1.45))
    # --- and of the back
    k.cut("diffuser", view("front", [(0, 0), (.95, 0), (.95, .285), (.70, .33), (.60, .405), (0, .405)], .02, back=1.55))
    k.cut("reflector", corner_view([(.64, .455), (.90, .470), (.90, .500), (.64, .485)], .008, 1.86, .62, 1))

    # --- panels
    k.cut("bumper_f", view("side", [(-2.4, 0), (-1.50, 0), (-1.50, .545), (-1.66, .585), (-1.80, .645), (-2.4, .715)], .02))
    k.cut("cowl", lambda P: np.maximum(np.maximum(-1.035 - P[:, 2] + .16 * P[:, 0] ** 2, P[:, 2] + .80), np.maximum(P[:, 0] - .735, P[:, 1] - 1.0)))
    k.cut("bonnet", lambda P: np.maximum(np.maximum(P[:, 0] - .735 - .05 * (P[:, 2] + 1.0), P[:, 2] + .9), .70 - P[:, 1]))
    df = view("side", [(-.80, .275), (.345, .275), (.345, 1.418), (-.45, 1.418), (-1.1, .955), (-.875, .945), (-.86, .80)], .02, out=.4)
    df = kit.behind_screen(b, df, .034)
    dr = view("side", [(.349, .275), (.80, .278), (.885, .50), (1.060, .775), (1.150, .985), (1.06, 1.27), (.93, 1.408), (.349, 1.418)], .035, out=.4)
    k.cut("door_f", df)
    k.cut("door_r", dr)
    for n in ("seal", "pillar"):
        k.cut(n + "_f", df, n)
        k.cut(n + "_r", dr, n)
    k.cut("bumper_r", view("side", [(2.4, 0), (1.5, 0), (1.5, .560), (1.72, .600), (1.84, .640), (2.4, .640)], .02))
    k.cut("hatch", view("front", [(0, .60), (.60, .60), (.66, .70), (.665, .93), (.555, 1.345), (0, 1.357)], .03, back=1.3))
    k.cut("flap", lambda P: np.maximum(poly([(1.35, .73), (1.49, .73), (1.49, .87), (1.35, .87)], .03)(P[:, 2], P[:, 1]), .5 - P[:, 0]))
    k.cut("sill", lambda P: np.maximum(P[:, 1] - .258, np.abs(P[:, 2]) - .98))
    k.cut("wing", lambda P: np.maximum(np.maximum(P[:, 2] + .72, P[:, 1] - .945), .4 - P[:, 0]))

    k.panel("body", "body")
    k.panel("wing_f", "wing")
    k.panel("bonnet", "bonnet")
    k.panel("door_f", "door_f")
    k.panel("door_r", "door_r")
    k.panel("bumper_front", "bumper_f")
    k.panel("bumper_rear", "bumper_r")
    k.panel("boot", "hatch")
    k.panel("body", "flap")
    k.panel("bumper_front", "lip", "black", gap=.0008, depth=.010)
    k.panel("bumper_rear", "diffuser", "black", gap=.0008, depth=.010)
    k.panel("body", "sill", "black", gap=.0008, depth=.010)
    k.panel("body", "cowl", "black", gap=.0008, depth=.010)
    k.panel("body", "under", "under", turn=20, longest=.4, gap=0, depth=.004, floor=0)
    trim = dict(mat="gloss", turn=9, gap=.0003, soft=.001, depth=.034, floor=.004, sink=.0015)
    for into, n in (("body", "seal"), ("body", "pillar"), ("door_f", "seal_f"), ("door_f", "pillar_f"), ("door_r", "seal_r"), ("door_r", "pillar_r"),
                    ("body", "frit"), ("boot", "rfrit")):
        k.panel(into, n, **trim)
    k.pane("window_f", "quarter")
    k.pane("window_f", "win_f")
    k.pane("window_r", "win_r", "glass_dark")
    k.pane("body", "quarter2", "glass_dark")
    k.pane("rear_window", "rscreen", "glass_dark")
    k.pane("windscreen", "screen")
    k.liners()

    # --- head lamps
    L = k["headlight_"]
    P, T = c.reduce(*k.s.part("head"), b, 9, .08)
    kit.pocket(L, P, T, b, .085, .90, "bowl", "gloss", (-.18, 0, 1))
    k.pane("headlight_", "head", "lens", 0)
    y_low = lambda x: .664 - .10 * (x - .52) + .30 * np.maximum(x - .52, 0) ** 2
    for i, x in enumerate((.535, .625, .715)):
        p = k.on_front([x], [.688 + .012 * i], .040)[0]
        kit.projector(L, p, .0195)
    xs = np.linspace(.425, .800, 16)
    kit.ribbon(L, "lamp_front", k.on_front(xs, .706 + .045 * ((xs - .42) / .43) ** 2, .014), .0085)
    kit.ribbon(L, "lamp_front", k.on_front(xs[3:], y_low(xs[3:]) - .004 + .03 * np.maximum(xs[3:] - .70, 0), .018), .0055)

    # --- tail lamps: one band of light over the whole width
    L = k["taillight_"]
    P, T = c.reduce(*k.s.part("tail"), b, 9, .08)
    kit.pocket(L, P, T, b, .055, .93, "bowl_red", "bowl", (-.1, 0, -1))
    k.pane("taillight_", "tail", "tail_lens", 0)
    for dy, sink, w in ((-.028, .020, .010), (-.004, .012, .013), (.022, .020, .010)):
        x2 = np.linspace(.485, .81, 12)
        kit.ribbon(L, "lamp_rear", k.on_rear(x2, .838 + dy + .012 * smooth(.45, .8, x2), sink), w, normal=(0, 0, 1))
    x2 = np.linspace(.50, .60, 4)
    kit.ribbon(L, "clear", k.on_rear(x2, .800 + 0 * x2, .016), .012, normal=(0, 0, 1))
    P, T = c.reduce(*k.s.part("tailbar"), b, 9, .08)
    kit.pocket(k["boot"], P, T, b, .03, .98, "bowl_red", "bowl", (0, 0, -1))
    k.pane("boot", "tailbar", "tail_lens", 0)
    kit.ribbon(k["boot"], "lamp_rear", k.on_rear(np.linspace(0, .445, 10), .834, .012), .013, normal=(0, 0, 1))
    k.panel("bumper_rear", "reflector", "reflector", gap=.001, depth=.006)

    # --- grilles
    F, R, B = k["+bumper_front"], k["+bumper_rear"], k["+boot"]
    for n, d in (("grille", .075), ("slot", .035), ("duct", .06)):
        P, T = c.reduce(*k.s.part(n), b, 12, .10)
        kit.pocket(k["bumper_front"], P, T, b, d, .95, "black", "under", (0, 0, 1))
    kit.honeycomb(F, "gloss", k, grown(grille, -.002), -.62, .62, .285, .505, .044, .0040, .022)
    kit.bars(F, "gloss", k, (.6745,), lambda y: .372, .006, .012, n=16)
    P = k.on_front([0], [.40])[0]
    kit.plate(F, b, P + (0, .035, 0))
    c.slab("black", P + (0, -.075, .004), (.05, .05, .012), .012, None, F)       # radar
    kit.badge(k["+bonnet"], b, k.on_front([0], [.742])[0])
    kit.badge(B, b, k.on_rear([0], [.905])[0])
    # --- tail: plate in its hollow, exhaust, fins
    p = k.on_rear([0], [.71])[0]
    kit.plate(B, b, p)
    for x in (-.40, -.20, .20, .40):
        q = k.on_rear([abs(x)], [.325])[0]
        c.slab("black", (x, .315, q[2] - .035), (.006, .062, .050), .005, None, R, 1)
    q = k.on_rear([.56], [.335])[0]
    kit.pipe(k["exhaust"], (.565, .338, q[2] - .008), .036, 1.35)
    # --- things on the outside
    kit.mirror(k["mirror_"], (.940, 1.030, -.590), root=(.80, .955, -.60))
    kit.handle(k["door_f"], k, .205, .842)
    kit.handle(k["door_r"], k, .950, .858)
    X = k["extra"]
    kit.wiper(X, b, (-.60, .965, -1.10), (.03, .975, -1.12), (-.02, .945, -1.05))
    kit.wiper(X, b, (.06, .985, -1.10), (.55, .985, -1.0), (.56, .945, -.97))
    kit.fin(X, b, 1.22)
    kit.bones(k, .80)

    # --- inside
    k.lining("body", ["body"], .036, "liner", .955)
    k.lining("boot", ["hatch"], .036, "liner", .955)
    kit.door_card(k, "door_f", "door_f", -.835, .345)
    kit.door_card(k, "door_r", "door_r", .345, 1.13)
    sw = kit.cabin(k, dash_z=-.47, dash_y=.925)
    if out:
        print("normal map: degrees", k.bake(out + NAME + "_paint_n.png"))
    disc, cal = kit.brake(.155)
    return kit.whole(k, sw, wheel(out).merge(disc), cal, {
        "bonnet": (0, .93, -1.02), "boot": (0, 1.36, 1.36), "door_f": (.86, .60, -.83), "door_r": (.87, .62, .355),
        "bumper_front": (0, .50, -1.75), "bumper_rear": (0, .52, 1.78), "wing_f": (.80, .80, -1.10), "mirror_": (.80, .955, -.60)})


def wheel(out):
    dish = lambda r: .061 + .10 * np.maximum(r - .05, 0) - .30 * np.maximum(r - .05, 0) ** 2 + .008 * smooth(.055, .03, r)
    f = kit.blades(5, [(-6, -15, .0125, .0095), (6, 15, .0125, .0095)])
    return kit.rim(f, dish, path=out and out + NAME + "_rim_n.png").merge(kit.tyre())
