"""Rally 4x4: a boxy three-door with blistered arches, a big wing, spot lamps and a cage."""
import numpy as np

import carlib as c
import kit
from carlib import Curve, Mesh, poly, smax, smin, smooth
from kit import corner_view, grown, view
from shape import AXLE, Shape

NAME = "rally"
PAINT = (.34, .37, .34)


class Body(Shape):
    lo, hi = (0, .12, -2.08), (1.0, 1.55, 2.06)

    def set(self):
        self.plan = Curve((-2.0, .800), (-1.6, .826), (-1.0, .838), (0, .846), (1.0, .846), (1.6, .832), (2.0, .800))
        self.shoulder = Curve((-2.0, .715), (0, .765), (2.0, .800))
        self.section = Curve((-.60, .060), (-.42, .022), (-.20, .012), (0, 0), (.08, .010), (.16, .038), (.30, .13))
        self.deck = Curve((-2.1, .795), (-1.9, .832), (-1.5, .880), (-.95, .932), (0, .95), (2.1, .955))
        self.crown = Curve((-2.1, .030), (-1.5, .035), (-.9, .035), (0, .03), (2, .02))
        self.nose = Curve((.16, -1.86), (.28, -1.955), (.42, -1.985), (.62, -1.980), (.76, -1.955), (.86, -1.89), (.96, -1.70))
        self.nose_bow = (.08, .24)
        self.tail = Curve((.16, 1.82), (.28, 1.905), (.42, 1.930), (.62, 1.925), (.85, 1.905), (1.0, 1.875))
        self.tail_bow = (.04, .15)
        self.floor = Curve((-2.0, .255), (-1.6, .215), (0, .205), (1.6, .225), (2.0, .31))
        self.edge, self.corner_f, self.corner_r = .050, .050, .055
        self.arch, self.flare, self.flare_w = .372, (.066, .070), .085
        self.creases = (
            (Curve((-1.9, .695), (0, .720), (1.9, .755)), Curve((-1.9, .006), (0, .007), (1.9, .006)), .010, 1),
            (Curve((-1.9, .43), (0, .435), (1.9, .45)), Curve((-1.9, .008), (0, .010), (1.9, .008)), .014, -1),
        )
        self.bonnet = lambda x, z: .014 * (1 - smooth(-.02, .02, x - (.50 + .06 * (z + 1.0)))) * smooth(-1.90, -1.72, z) * smooth(-.6, -.9, z)
        self.cab = dict(belt=.93, plan=Curve((-1.0, .745), (-.4, .790), (.4, .802), (1.2, .790), (1.9, .745)),
                        lean=.26, curve=.22,
                        roof=Curve((-.9, 1.300), (-.3, 1.395), (.3, 1.430), (.95, 1.425), (1.6, 1.390), (2.0, 1.350)),
                        roof_crown=.024, r_roof=.045, r_pillar=.035, r_back=.045,
                        screen=((-.99, .900), (-.29, 1.395), .15, .022),
                        back=((1.875, .93), (1.56, 1.390), .06, .015), fillet=.014)


def spot(mesh, at, r=.082):
    """A round lamp for the special stages, facing forward."""
    m = Mesh()
    c.lathe("black", [(-.075, .030), (-.060, r * .62), (-.020, r * .97), (.014, r * 1.03), (.018, r * 1.0), (.014, r * .94)], 26, m, 60)
    c.lathe("chrome", [(.012, r * .94), (-.012, r * .80), (-.032, r * .45), (-.036, r * .16)][::-1], 24, m, 80)
    c.lathe("beam", [(-.034, r * .17), (-.010, r * .15), (-.004, r * .08), (-.004, 0)], 12, m, 60)
    c.lathe("lens", [(.012, r * .95), (.019, r * .6), (.022, 0)], 24, m, 80)
    mesh.merge(m, np.array([[0, 0, 1.0], [0, 1, 0], [-1, 0, 0]]), at)


def build(h=.0185, out=None):
    b = Body()
    k = kit.Skin(b, h)
    k.flow(-.06, .045, .085, arcs=(.012, .034, .062, .085))
    k.cut("under", lambda P: P[:, 1] - b.floor(P[:, 2]) - .010)
    k.arches()

    # --- windows
    dlo = view("side", [(-.99, .966), (1.40, .988), (1.455, 1.020), (1.330, 1.310), (1.250, 1.345), (-.22, 1.345), (-.70, 1.18)], .022, out=.4)
    dlo = kit.behind_screen(b, dlo, .058)
    k.cut("seal", grown(dlo, .012))
    k.cut("pillar", dlo, "seal")
    k.cut("quarter", view("side", [(-1, .9), (-.505, .9), (-.505, 1.5), (-1, 1.5)]), "pillar")
    k.cut("win_f", view("side", [(-.480, .9), (.505, .9), (.480, 1.5), (-.480, 1.5)]), "pillar")
    k.cut("quarter2", view("side", [(.590, .9), (1.6, .9), (1.6, 1.5), (.565, 1.5)]), "pillar")
    ws = kit.screen_view(b, .945, 1.372, .046)
    k.cut("frit", ws)
    k.cut("screen", grown(ws, -.024), "frit")
    rw = view("front", [(0, .990), (.610, .990), (.545, 1.305), (0, 1.318)], .035, back=1.2)
    k.cut("rfrit", rw)
    k.cut("rscreen", grown(rw, -.030), "rfrit")

    # --- the face: a black band with the lamps in it
    head = corner_view([(.435, .652), (.80, .655), (.870, .662), (.870, .742), (.80, .752), (.435, .760)], .010, -1.90, .62)
    grille = view("front", [(0, .652), (.405, .652), (.405, .760), (0, .764)], .010, front=-1.5)
    k.cut("head", head)
    k.cut("grille", grille)
    k.cut("mask", view("front", [(0, .638), (.448, .638), (.448, .774), (0, .778)], .006, front=-1.5))
    tail = corner_view([(.485, .668), (.79, .668), (.865, .676), (.865, .806), (.79, .814), (.485, .814)], .012, 1.84, .62, 1)
    k.cut("tail", tail)
    k.cut("band", view("front", [(0, .668), (.462, .668), (.462, .814), (0, .814)], .008, back=1.4))

    # --- openings of the front
    intake = view("front", [(0, .325), (.47, .325), (.54, .390), (.50, .550), (0, .550)], .020, front=-1.5)
    k.cut("intake", intake)
    duct = corner_view([(.655, .345), (.86, .355), (.90, .530), (.655, .530)], .018, -1.90, .62)
    k.cut("duct", duct)
    k.cut("lip", lambda P: np.maximum(P[:, 1] - .290 + .02 * smooth(-1.95, -1.6, P[:, 2]), P[:, 2] + 1.45))
    k.cut("vents", view("top", [(.140, -1.470), (.400, -1.445), (.395, -1.255), (.140, -1.275)], .015, over=.7))
    k.cut("side", view("side", [(-.870, .520), (-.700, .520), (-.700, .640), (-.850, .640)], .012, out=.4))
    # --- and of the back
    k.cut("diffuser", view("front", [(0, 0), (.95, 0), (.95, .360), (0, .360)], .01, back=1.55))
    k.cut("reflector", corner_view([(.66, .475), (.86, .480), (.86, .510), (.66, .505)], .006, 1.84, .62, 1))

    # --- panels
    k.cut("bumper_f", view("side", [(-2.4, 0), (-1.50, 0), (-1.50, .600), (-1.70, .618), (-2.4, .618)], .01))
    k.cut("cowl", lambda P: np.maximum(np.maximum(-1.050 - P[:, 2] + .15 * P[:, 0] ** 2, P[:, 2] + .72), np.maximum(P[:, 0] - .690, P[:, 1] - 1.0)))
    k.cut("bonnet", lambda P: np.maximum(np.maximum(P[:, 0] - .690, P[:, 2] + .85), .792 - P[:, 1]))
    df = view("side", [(-.785, .300), (.545, .300), (.550, .70), (.555, .96), (.535, 1.372), (-.3, 1.372), (-1.08, .958), (-.850, .948), (-.830, .80)], .02, out=.4)
    df = kit.behind_screen(b, df, .030)
    k.cut("door_f", df)
    for n in ("seal", "pillar"):
        k.cut(n + "_f", df, n)
    k.cut("bumper_r", view("side", [(2.4, 0), (1.5, 0), (1.5, .600), (2.4, .600)], .01))
    k.cut("hatch", view("front", [(0, .612), (.474, .612), (.474, .826), (.655, .840), (.665, .96), (.585, 1.340), (0, 1.352)], .025, back=1.3))
    k.cut("flap", lambda P: np.maximum(poly([(1.22, .775), (1.36, .775), (1.36, .905), (1.22, .905)], .02)(P[:, 2], P[:, 1]), .5 - P[:, 0]))
    k.cut("sill", lambda P: np.maximum(P[:, 1] - .284, np.abs(P[:, 2]) - .98))
    k.cut("wing", lambda P: np.maximum(np.maximum(P[:, 2] + .74, P[:, 1] - .945), .4 - P[:, 0]))

    k.panel("body", "body")
    k.panel("wing_f", "wing")
    k.panel("bonnet", "bonnet")
    k.panel("door_f", "door_f")
    k.panel("bumper_front", "bumper_f")
    k.panel("bumper_rear", "bumper_r")
    k.panel("boot", "hatch")
    k.panel("body", "flap")
    k.panel("bumper_front", "lip", "black", gap=.0008, depth=.010)
    k.panel("bumper_rear", "diffuser", "black", gap=.0008, depth=.010)
    k.panel("body", "sill", "black", gap=.0008, depth=.010)
    k.panel("body", "cowl", "black", gap=.0008, depth=.010)
    k.panel("body", "under", "under", turn=20, longest=.4, gap=0, depth=.004, floor=0)
    trim = dict(mat="black", turn=9, gap=.0003, soft=.001, depth=.034, floor=.004, sink=.0015)
    for into, n in (("body", "seal"), ("body", "pillar"), ("door_f", "seal_f"), ("door_f", "pillar_f"), ("body", "frit"), ("boot", "rfrit"),
                    ("boot", "band"), ("body", "mask")):
        k.panel(into, n, **trim)
    k.pane("window_f", "quarter")
    k.pane("window_f", "win_f")
    k.pane("body", "quarter2")
    k.pane("rear_window", "rscreen", "glass_dark")
    k.pane("windscreen", "screen")
    k.liners(outer=.868)

    # --- head lamps: two round lenses each
    L = k["headlight_"]
    P, T = c.reduce(*k.s.part("head"), b, 9, .08)
    kit.pocket(L, P, T, b, .075, .92, "bowl", "gloss", (-.25, 0, 1))
    k.pane("headlight_", "head", "lens", 0)
    for x in (.515, .665):
        p = k.on_front([x], [.706], .034)[0]
        kit.projector(L, p, .034)
        a = np.linspace(0, 2 * np.pi, 21)
        c.tube("lamp_front", (p + np.column_stack([np.cos(a) * .0445, np.sin(a) * .0445, np.full(21, -.012)]))[:-1], .0032, 6, L, closed=True)
    kit.ribbon(L, "amber", k.on_front(np.full(5, .775), np.linspace(.680, .735, 5), .016), .030)

    # --- tail lamps: three blocks
    L = k["taillight_"]
    P, T = c.reduce(*k.s.part("tail"), b, 9, .08)
    kit.pocket(L, P, T, b, .050, .94, "bowl_red", "bowl", (-.1, 0, -1))
    k.pane("taillight_", "tail", "tail_lens", 0)
    for y0, y1 in ((.688, .728), (.754, .794)):
        for y in np.linspace(y0, y1, 4):
            x2 = np.linspace(.505, .775, 8)
            kit.ribbon(L, "lamp_rear", k.on_rear(x2, y + 0 * x2, .014), .0095, normal=(0, 0, 1))
    x2 = np.linspace(.505, .600, 4)
    kit.ribbon(L, "clear", k.on_rear(x2, .741 + 0 * x2, .015), .013, normal=(0, 0, 1))
    k.panel("bumper_rear", "reflector", "reflector", gap=.001, depth=.006)

    # --- grilles and vents
    F, R, B = k["+bumper_front"], k["+bumper_rear"], k["+boot"]
    for n, d, into, way in (("grille", .05, "body", (0, 0, 1)), ("intake", .075, "bumper_front", (0, 0, 1)), ("duct", .06, "bumper_front", (0, 0, 1)),
                            ("vents", .045, "bonnet", (0, -1, -.3)), ("side", .045, "wing_f", (-1, 0, -.4))):
        P, T = c.reduce(*k.s.part(n), b, 12, .10)
        kit.pocket(k[into], P, T, b, d, .95, "black", "under", way)
    kit.honeycomb(k["extra"], "gloss", k, grown(grille, -.002), -.41, .41, .652, .762, .036, .0032, .016)
    kit.honeycomb(F, "black", k, grown(intake, -.002), -.56, .56, .325, .550, .050, .0040, .022)
    for i in range(6):                                                      # louvres of the bonnet
        q = c.march(b, np.array([[.268, 1.4, -1.440 + .032 * i]]), (0, -1, 0))[0]
        c.slab("black", q + (0, -.010, 0), (.124, .0025, .015), .002, c.rot(-26), k["bonnet"], 1)
    for y in (.553, .580, .607):
        q = k.on_side([-.785], [y], .010)[0]
        c.slab("black", q, (.010, .003, .068), .002, c.rot(0, 0, -20), k["wing_f"], 1)
    for x in (.575,):                                                       # bonnet pins
        q = c.march(b, np.array([[x, 1.4, -1.74]]), (0, -1, 0))[0]
        pin = Mesh()
        c.lathe("alu", [(-.004, .018), (.003, .017), (.004, .010), (.010, .008), (.012, 0)], 14, pin, 40)
        k["bonnet"].merge(pin, c.rot(0, 0, 90), q)
    # --- four spot lamps on a bar
    zf = k.on_front([0], [.60])[0][2]
    for x in (-.420, -.150, .150, .420):
        spot(F, (x, .632, zf - .085 + .10 * x * x))
        c.slab("black", (x, .545, zf - .055 + .10 * x * x), (.012, .035, .010), .003, None, F, 1)
    x = np.linspace(-.52, .52, 15)
    c.tube("black", np.column_stack([x, np.full(15, .520), zf - .055 + .10 * x * x]), .012, 8, F)
    for s in (-.36, .36):
        c.tube("black", [(s, .52, zf - .05), (s, .50, zf + .06)], .011, 8, F)
    p = k.on_front([0], [.42])[0]
    kit.plate(F, b, p + (0, 0, -.004))
    kit.badge(k["+bonnet"], b, k.on_front([0], [.812])[0], .024)
    kit.badge(B, b, k.on_rear([0], [.900])[0], .030)
    # --- tail
    kit.plate(B, b, k.on_rear([0], [.741])[0])
    q = k.on_rear([.50], [.335])[0]
    P = Mesh()
    kit.pipe(P, (.50, .325, q[2] + .018), .046)
    k["+exhaust"].merge(P)
    # --- the wing
    W = k["+spoiler"]
    foil = lambda P: smax(np.abs(P[:, 1] - 1.500 - .10 * (P[:, 2] - 1.76) - .35 * (P[:, 2] - 1.76) ** 2) - .016 * np.sqrt(np.clip(1.02 - ((P[:, 2] - 1.72) / .19) ** 2, .02, 1)),
                          smax(np.abs(P[:, 2] - 1.755) - .150, np.abs(P[:, 0]) - .640, .004), .006)
    c.solid("paint", foil, (-.67, 1.44, 1.58), (.67, 1.58, 1.93), .0125, W, turn=14)
    for s in (-1, 1):
        kit.sheet(W, "paint", [(1.585, 1.405), (1.600, 1.395), (1.70, 1.400), (1.912, 1.480), (1.925, 1.495), (1.925, 1.560), (1.910, 1.573),
                               (1.640, 1.548), (1.622, 1.535)], s * .646, .0065)
        c.slab("black", (s * .30, 1.440, 1.690), (.006, .055, .070), .004, c.rot(0), W, 1)
    # --- the roof's air scoop
    def scoop(P):
        x, y, z = np.abs(P[:, 0]), P[:, 1], P[:, 2]
        s = smax(y - b.cab["roof"](z) - .062 * smooth(.44, .02, z), x - (.150 - .035 * smooth(0, .42, z)), .020)
        s = np.maximum(smax(s, -.115 - z + .30 * (y - 1.44), .008), z - .42)
        return smax(np.maximum(s, b(P) - .10), -c.box(P, (0, 1.448, -.10), (.122, .0125, .07), .008), .004)
    f = lambda P: np.maximum(scoop(P), -b(P) - .008)
    c.solid("paint", f, (-.18, 1.35, -.15), (.18, 1.52, .45), .0095, k["+body"], turn=14)
    c.slab("gap", (0, 1.447, -.045), (.121, .013, .003), .002, None, k["+body"])
    # --- mud flaps
    for z, y0, n in ((-AXLE + .418, .235, "wing_f"), (AXLE + .430, .245, "bumper_rear")):
        c.slab("accent", (.802, y0, z), (.098, .118, .0035), .003, c.rot(-4), k[n], 1)
    # --- things on the outside
    kit.mirror(k["mirror_"], (.925, 1.035, -.560), (.090, .064, .055), root=(.800, .958, -.57), cap="black")
    kit.handle(k["door_f"], k, .405, .815, .095, "black")
    X = k["extra"]
    kit.wiper(X, b, (-.60, .965, -1.01), (.03, .975, -1.03), (-.02, .945, -.965))
    kit.wiper(X, b, (.06, .985, -1.01), (.55, .985, -.93), (.56, .945, -.90))
    kit.bones(k, .76, .60)

    # --- inside: two bucket seats and a cage
    k.lining("body", ["body"], .034, "liner", .955)
    k.lining("boot", ["hatch"], .034, "liner", .955)
    kit.door_card(k, "door_f", "door_f", -.825, .545)
    sw = kit.cabin(k, dash_z=-.44, dash_y=.925, seat_z=.44, sport=1.0, rear_seat=False, cloth="accent", side="cloth2",
                   round_gauges=True, wheel_at=(-.36, .890, -.25), wheel_r=.175, flat=.10, screen_up=False)
    I = k["interior"]
    bar = lambda pts, r=.019, n=4: c.tube("cage", c.loop(np.array(pts, float), n, False), r, 8, I)
    straight = lambda p, q, r=.019: c.tube("cage", [p, q], r, 8, I)
    bar([(-.62, .27, .64), (-.625, .60, .64), (-.620, .95, .64), (-.555, 1.23, .64), (-.44, 1.325, .64), (0, 1.338, .64),
         (.44, 1.325, .64), (.555, 1.23, .64), (.620, .95, .64), (.625, .60, .64), (.62, .27, .64)])
    straight((-.60, .42, .64), (.50, 1.27, .64))
    straight((-.612, .86, .64), (.612, .86, .64))
    for s in (-1, 1):
        straight((s * .50, 1.27, .65), (s * .52, .62, 1.52))
        bar([(s * .535, 1.265, .62), (s * .535, 1.285, .20), (s * .535, 1.255, -.20), (s * .600, 1.09, -.50), (s * .640, .92, -.72)])
        straight((s * .640, .92, -.72), (s * .640, .30, -.74))
        straight((s * .625, .42, .62), (s * .640, .62, -.70), .016)
    c.solid("carpet", lambda P: np.maximum(c.box(P, (0, .42, 1.30), (.62, .16, .50), .06), b(P) + .06), (-.66, .22, .76), (.66, .62, 1.84), .03, I)
    wh = Mesh()                                                             # the spare wheel lies in the back
    wh.merge(kit.tyre(.19, .30, .212, 2)).items
    I.merge(wh, c.rot(0, 0, 90), (0, .67, 1.28))
    if out:
        print("normal map: degrees", k.bake(out + NAME + "_paint_n.png"))
    disc, cal = kit.brake(.150)
    return kit.whole(k, sw, wheel(out).merge(disc), cal, {
        "bonnet": (0, .94, -1.05), "boot": (0, 1.355, 1.52), "door_f": (.83, .60, -.81), "bumper_front": (0, .46, -1.72),
        "bumper_rear": (0, .46, 1.74), "wing_f": (.80, .76, -1.10), "mirror_": (.800, .958, -.57), "spoiler": (0, 1.40, 1.66)})


def wheel(out):
    dish = lambda r: .062 + .20 * np.maximum(r - .05, 0) - .55 * np.maximum(r - .05, 0) ** 2 + .008 * smooth(.055, .03, r)
    f = kit.blades(8, [(0, 0, .0185, .0115)])
    return kit.rim(f, dish, r=.214, path=out and out + NAME + "_rim_n.png").merge(kit.tyre(.225, rim=.214, blocks=20))
