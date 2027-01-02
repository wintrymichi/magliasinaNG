"""Sportiva: a low two-door coupe, engine in front, driven wheels behind."""
import numpy as np

import carlib as c
import kit
from carlib import Curve, poly, smooth
from kit import corner_view, grown, view
from shape import Shape

NAME = "sportiva"
PAINT = (.012, .055, .22)


class Body(Shape):
    lo, hi = (0, .08, -2.14), (1.0, 1.36, 2.12)

    def set(self):
        self.plan = Curve((-2.05, .80), (-1.6, .872), (-1.2, .886), (-.4, .862), (.3, .860), (1.1, .900), (1.5, .902), (2.05, .83))
        self.shoulder = Curve((-2.05, .58), (-1.3, .685), (0, .745), (1.3, .805), (2.05, .82))
        self.section = Curve((-.60, .085), (-.48, .040), (-.34, .024), (-.20, .026), (-.07, .008), (0, 0), (.06, .014), (.14, .06), (.28, .17))
        self.deck = Curve((-2.1, .615), (-1.9, .675), (-1.5, .770), (-.95, .850), (0, .87), (1.2, .885), (1.65, .895), (1.88, .915), (2.1, .955))
        self.crown = Curve((-2.1, .05), (-1.5, .06), (-.9, .045), (0, .03), (2, .035))
        self.nose = Curve((.10, -1.92), (.20, -2.00), (.34, -2.045), (.48, -2.045), (.58, -2.015), (.68, -1.92), (.80, -1.72))
        self.nose_bow = (.15, .46)
        self.tail = Curve((.15, 1.86), (.28, 1.94), (.45, 1.985), (.62, 1.985), (.76, 1.975), (.86, 1.995), (.95, 2.025), (1.05, 2.03))
        self.tail_bow = (.09, .26)
        self.floor = Curve((-2.0, .165), (-1.6, .145), (0, .138), (1.6, .165), (2.0, .25))
        self.edge, self.corner_f, self.corner_r = .075, .065, .045
        self.flare = (.016, .026)
        self.creases = (
            (Curve((-1.0, .60), (0, .655), (1.0, .745)), Curve((-.95, 0), (-.7, .010), (0, .014), (.7, .008), (.95, 0)), .014, 1),
            (Curve((-1, .27), (0, .30), (1, .40)), Curve((-1.0, 0), (-.7, .016), (0, .022), (.7, .018), (.95, 0)), .030, -1),
        )
        # the wings stand over the bonnet, which has a dome of its own
        self.bonnet = lambda x, z: (.050 * np.exp(-((x - .74) / .13) ** 2) * np.exp(-((z + 1.28) / .42) ** 2)
                                    + .012 * (1 - smooth(-.03, .03, x - (.33 + .10 * (z + 1.0)))) * smooth(-1.9, -1.6, z) * smooth(-.6, -.9, z)
                                    + .030 * np.exp(-((x - .78) / .14) ** 2) * np.exp(-((z - 1.32) / .40) ** 2))
        self.cab = dict(belt=.86, plan=Curve((-.9, .71), (-.3, .772), (.3, .775), (.9, .725), (1.4, .645), (1.9, .56)),
                        lean=.34, curve=.42,
                        roof=Curve((-.7, 1.205), (-.2, 1.280), (.2, 1.302), (.6, 1.288), (1.1, 1.215), (1.7, 1.06)),
                        roof_crown=.030, r_roof=.060, r_pillar=.040, r_back=.05,
                        screen=((-.92, .83), (-.03, 1.285), .20, .035),
                        back=((1.86, .885), (.82, 1.265), .13, .030), fillet=.034)


def build(h=.0165, out=None):
    b = Body()
    k = kit.Skin(b, h)
    k.flow(-.10, -.055, .035, .07)
    k.cut("under", lambda P: P[:, 1] - b.floor(P[:, 2]) - .010)
    k.arches()

    # --- windows
    dlo = view("side", [(-.95, .888), *c.loop([(.70, .916), (1.00, .926), (1.160, .970), (1.02, 1.085), (.68, 1.182), (.25, 1.224), (-.15, 1.220), (-.7, 1.05)], 6, False)], .010, out=.4)
    dlo = kit.behind_screen(b, dlo, .060)
    k.cut("seal", grown(dlo, .012))
    k.cut("pillar", dlo, "seal")
    k.cut("quarter", view("side", [(-1, .8), (-.420, .8), (-.420, 1.4), (-1, 1.4)]), "pillar")
    k.cut("win_f", view("side", [(-.395, .8), (.480, .8), (.440, 1.4), (-.395, 1.4)]), "pillar")
    k.cut("quarter2", view("side", [(.555, .8), (1.4, .8), (1.4, 1.4), (.515, 1.4)]), "pillar")
    ws = kit.screen_view(b, .880, 1.258, .046)
    k.cut("frit", ws)
    k.cut("screen", grown(ws, -.024), "frit")
    rw = kit.rear_view(b, .945, 1.235, .070)
    k.cut("rfrit", rw)
    k.cut("rscreen", grown(rw, -.030), "rfrit")

    # --- lamps
    head = corner_view([(.42, .597), (.60, .560), (.86, .578), (1.05, .655), (.98, .672), (.68, .634), (.44, .630)], .009, -1.93, .62)
    k.cut("head", head)
    tail = corner_view([(.345, .735), (.78, .730), (1.00, .742), (1.03, .800), (.80, .812), (.345, .797)], .012, 1.86, .62, 1)
    k.cut("tail", tail)
    k.cut("band", view("front", [(0, .735), (.337, .735), (.337, .797), (0, .797)], .004, back=1.5))

    # --- openings of the front
    grille = view("front", [(0, .215), (.43, .215), (.54, .285), (.45, .440), (0, .455)], .022, front=-1.5)
    k.cut("grille", grille)
    duct = corner_view([(.66, .240), (.92, .270), (.99, .440), (.90, .455), (.74, .375)], .018, -1.93, .62)
    k.cut("duct", duct)
    k.cut("lip", lambda P: np.maximum(P[:, 1] - .192 - .03 * smooth(-1.95, -1.6, P[:, 2]), P[:, 2] + 1.45))
    vent = view("side", [(-.806, .372), (-.772, .378), (-.765, .655), (-.915, .640)], .007, out=.4)
    k.cut("vent", vent)
    k.cut("scoop", view("top", [(.345, -1.44), (.535, -1.375), (.545, -1.30), (.355, -1.355)], .012, over=.6))
    # --- and of the back
    k.cut("diffuser", view("front", [(0, 0), (.95, 0), (.95, .300), (.74, .325), (.62, .385), (0, .385)], .02, back=1.55))
    k.cut("reflector", corner_view([(.70, .455), (.92, .470), (.92, .492), (.70, .477)], .006, 1.86, .62, 1))

    # --- panels
    k.cut("bumper_f", view("side", [(-2.4, 0), (-1.50, 0), (-1.50, .490), (-1.66, .520), (-1.80, .560), (-2.4, .600)], .02))
    k.cut("cowl", lambda P: np.maximum(np.maximum(-.985 - P[:, 2] + .20 * P[:, 0] ** 2, P[:, 2] + .66), np.maximum(P[:, 0] - .640 - .05 * (P[:, 2] + 1.0), P[:, 1] - .93)))
    k.cut("bonnet", lambda P: np.maximum(np.maximum(P[:, 0] - .640 - .05 * (P[:, 2] + 1.0), P[:, 2] + .75), .60 - P[:, 1]))
    df = view("side", [(-.68, .225), (.500, .225), (.525, .55), (.545, .80), (.515, 1.248), (-.3, 1.248), (-1.0, .882), (-.775, .872), (-.735, .72)], .02, out=.4)
    df = kit.behind_screen(b, df, .032)
    k.cut("door_f", df)
    for n in ("seal", "pillar"):
        k.cut(n + "_f", df, n)
    k.cut("bumper_r", view("side", [(2.4, 0), (1.5, 0), (1.5, .560), (1.72, .610), (1.84, .640), (2.4, .640)], .02))
    k.cut("hatch", view("front", [(0, .55), (.62, .55), (.69, .70), (.675, .88), (.555, 1.00), (.455, 1.262), (0, 1.274)], .03, back=.7))
    k.cut("flap", lambda P: np.maximum(poly([(1.23, .705), (1.38, .720), (1.36, .85), (1.24, .84)], .03)(P[:, 2], P[:, 1]), .5 - P[:, 0]))
    k.cut("sill", lambda P: np.maximum(P[:, 1] - .208, np.abs(P[:, 2]) - .98))
    k.cut("wing", lambda P: np.maximum(np.maximum(P[:, 2] + .64, P[:, 1] - .880), .4 - P[:, 0]))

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
    trim = dict(mat="gloss", turn=9, gap=.0003, soft=.001, depth=.034, floor=.004, sink=.0015)
    for into, n in (("body", "seal"), ("body", "pillar"), ("door_f", "seal_f"), ("door_f", "pillar_f"), ("body", "frit"), ("boot", "rfrit"), ("boot", "band")):
        k.panel(into, n, **trim)
    k.pane("window_f", "quarter")
    k.pane("window_f", "win_f")
    k.pane("body", "quarter2", "glass_dark")
    k.pane("rear_window", "rscreen", "glass_dark")
    k.pane("windscreen", "screen")
    k.liners(outer=(.83, .875))

    # --- head lamps: a blade of light over two lenses
    L = k["headlight_"]
    P, T = c.reduce(*k.s.part("head"), b, 9, .08)
    kit.pocket(L, P, T, b, .070, .86, "bowl", "gloss", (-.7, -.35, 1))
    k.pane("headlight_", "head", "lens", 0)
    for x, y in ((.575, .602), (.680, .611)):
        kit.projector(L, k.on_front([x], [y], .052)[0], .0185)
    xs = np.linspace(.450, .800, 16)
    kit.ribbon(L, "lamp_front", k.on_front(xs, .620 + .036 * ((xs - .45) / .40) ** 2, .013), .0075)
    kit.ribbon(L, "lamp_front", k.on_front(np.full(5, .462) + np.linspace(0, .012, 5), np.linspace(.618, .596, 5), .013), .0075)

    # --- tail lamps: an open loop each side of a black band
    L = k["taillight_"]
    P, T = c.reduce(*k.s.part("tail"), b, 9, .08)
    kit.pocket(L, P, T, b, .085, .88, "bowl_red", "bowl_red", (-.1, 0, -1))
    k.pane("taillight_", "tail", "tail_lens", 0)
    x2 = np.linspace(.365, .835, 18)
    kit.ribbon(L, "lamp_rear", k.on_rear(x2, .787 + .006 * smooth(.5, .8, x2), .013), .0095, normal=(0, 0, 1))
    kit.ribbon(L, "lamp_rear", k.on_rear(x2[:9], .7455 + 0 * x2[:9], .013), .0095, normal=(0, 0, 1))
    kit.ribbon(L, "lamp_rear", k.on_rear(np.full(5, .3675), np.linspace(.7455, .787, 5), .013), .0095, normal=(0, 0, 1))
    x2 = np.linspace(.400, .800, 14)
    for y, sink in ((.776, .036), (.766, .052)):                           # two more steps of light deep in the lamp
        kit.ribbon(L, "lamp_rear", k.on_rear(x2, y + 0 * x2, sink), .0045, normal=(0, 0, 1))
    x2 = np.linspace(.645, .825, 9)
    kit.ribbon(L, "clear", k.on_rear(x2, .7465 + 0 * x2, .015), .011, normal=(0, 0, 1))
    k.panel("bumper_rear", "reflector", "reflector", gap=.001, depth=.006)

    # --- grilles and vents
    F, R, B = k["+bumper_front"], k["+bumper_rear"], k["+boot"]
    for n, d, into, way in (("grille", .075, "bumper_front", (0, 0, 1)), ("duct", .06, "bumper_front", (0, 0, 1)),
                            ("vent", .065, "wing_f", (-1, 0, -.6)), ("scoop", .035, "bonnet", (0, -1, -.5))):
        P, T = c.reduce(*k.s.part(n), b, 12, .10)
        kit.pocket(k[into], P, T, b, d, .95, "black", "under", way)
    edge = lambda y: np.interp(y, [.23, .285, .44], [.44, .525, .435])
    kit.bars(F, "gloss", k, (.262, .309, .356, .403), edge, .0065, .020, n=20)
    p = k.on_front([0], [.40])[0]
    kit.plate(F, b, p + (0, -.075, 0))
    for z, y in ((-.812, .47), (-.822, .54)):                               # slats of the side vent
        q = k.on_side([z], [y], .026)[0]
        c.slab("black", q, (.010, .004, .018 + .2 * (y - .47)), .003, c.rot(6), k["wing_f"], 1)
    q = k.on_side([-.836], [.612], .002)[0]                                # a blade of metal over it
    c.slab("alu", q, (.007, .0085, .056), .004, c.rot(4), k["wing_f"], 1)
    for i in range(3):                                                      # and of the bonnet's
        q = c.march(b, np.array([[.445, 1.4, -1.392 + .025 * i]]), (0, -1, 0))[0]
        c.slab("black", q + (0, -.010, 0), (.088, .0025, .009), .002, c.rot(-28) @ c.rot(0, -19, 0), k["bonnet"], 1)
    kit.badge(k["+bonnet"], b, k.on_front([0], [.655])[0], .032)
    kit.badge(B, b, k.on_rear([0], [.766])[0], .030)
    # --- tail
    kit.plate(R, b, k.on_rear([0], [.515])[0], True)
    for x in (-.33, -.20, -.07, .07, .20, .33):
        q = k.on_rear([abs(x)], [.29])[0]
        c.slab("black", (x, .272, q[2] - .045), (.005, .070, .075), .004, None, R, 1)
    for x in (.475, .575):
        q = k.on_rear([x], [.30])[0]
        kit.pipe(k["exhaust"], (x, .300, q[2] - .004), .040)
    # --- things on the outside
    kit.mirror(k["mirror_"], (.905, .965, -.425), (.090, .054, .055), root=(.775, .895, -.44))
    kit.handle(k["door_f"], k, .370, .765, .095)
    X = k["extra"]
    kit.wiper(X, b, (-.60, .905, -.93), (.03, .915, -.95), (-.02, .880, -.885))
    kit.wiper(X, b, (.06, .925, -.93), (.53, .925, -.84), (.53, .880, -.81))
    kit.fin(X, b, .70)
    kit.bones(k, .66, .56)

    # --- inside: two seats, a shelf behind them
    k.lining("body", ["body"], .034, "liner", .905)
    k.lining("boot", ["hatch"], .034, "liner", .905)
    kit.door_card(k, "door_f", "door_f", -.72, .50)
    sw = kit.cabin(k, dash_z=-.36, dash_y=.862, seat_z=.45, seat_y=.415, sport=1.0, rear_seat=False, cloth="cloth", side="leather",
                   round_gauges=True, wheel_at=(-.36, .835, -.17), wheel_r=.176, flat=.12, screen_up=False)
    shelf = lambda P: np.maximum(c.box(P, (0, .50, 1.22), (.62, .22, .46), .06), b(P) + .06)
    c.solid("carpet", shelf, (-.66, .26, .70), (.66, .76, 1.74), .03, k["interior"])
    if out:
        print("normal map: degrees", k.bake(out + NAME + "_paint_n.png"))
    disc, cal = kit.brake(.172)
    return kit.whole(k, sw, wheel(out).merge(disc), cal, {
        "bonnet": (0, .85, -.97), "boot": (0, 1.27, .80), "door_f": (.84, .55, -.70), "bumper_front": (0, .42, -1.75),
        "bumper_rear": (0, .48, 1.76), "wing_f": (.80, .72, -1.10), "mirror_": (.775, .895, -.44)})


def wheel(out):
    dish = lambda r: .050 + .27 * np.maximum(r - .05, 0) - .35 * np.maximum(r - .05, 0) ** 2 + .008 * smooth(.055, .03, r)
    f = kit.blades(10, [(0, 0, .0125, .0088)])
    return kit.rim(f, dish, width=.215, r=.236, path=out and out + NAME + "_rim_n.png").merge(kit.tyre(.232, rim=.236))
