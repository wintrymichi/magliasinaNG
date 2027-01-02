"""The 350: a modern single with a classic look, after the kind of michi's own bike, in our own shapes."""
import math

from mathutils import Matrix, Vector

from kit import Part
import parts as q

BASE = 1.39
FRONT = (0, BASE / 2, .300)
REAR = (0, -BASE / 2, .312)
PIVOT = (0, -.125, .405)
HEAD = .66                                 # u of the steering's own origin


def build():
    f = q.Fork(FRONT, .43, .034)
    frame, fork, slider = Part("frame"), Part("fork", f.head(HEAD)), Part("slider", FRONT)
    arm = Part("arm", PIVOT)
    wf = q.wheel("wheel_f", FRONT, .300, .120, .089, "wire", .150, (-1,))
    wr = q.wheel("wheel_r", REAR, .312, .160, .114, "wire", .115, (1,), sprocket=.088)
    half = .098
    q.fork_legs(fork, slider, f, half, .70)
    q.caliper(slider, Vector(FRONT) + Vector((-.067, 0, 0)), .150, 2.55, -1)
    slider.plate([(FRONT[1] - .035, .30), (FRONT[1] - .100, .335), (FRONT[1] - .130, .40), (FRONT[1] - .085, .42)], -half - .006, .012, "satin", .004)
    # front mudguard: blue, edged, on black arms
    rows = []
    for k in range(15):
        a = math.radians(56 + 74 * k / 14)
        r = .322 + .004 * math.sin(math.pi * k / 14)
        tip = 1 - .55 * max(0, 1 - k / 4) ** 2 - .15 * max(0, (k - 10) / 4)
        rows.append([Vector(FRONT) + Vector((x * tip, math.cos(a) * (r + dz), math.sin(a) * (r + dz))) for x, dz in
                     ((-.070, -.026), (-.066, -.008), (-.040, .006), (-.012, .011), (.012, .011), (.040, .006), (.066, -.008), (.070, -.026),
                      (.066, -.026), (.062, -.010), (.038, .002), (.0, .006), (-.038, .002), (-.062, -.010), (-.066, -.026))])
    slider.grid(rows, "paint", sharp=24)
    y, z = FRONT[1], FRONT[2]
    slider.plate([(y - .215, z + .235), (y - .100, z + .318), (y - .030, z + .300), (y - .060, z + .18), (y - .050, z + .055), (y - .085, z + .045), (y - .120, z + .11)],
                 .0745, .007, "black", .003, mirror=True)
    slider.plate([(y - .150, z + .215), (y - .105, z + .245), (y - .085, z + .15), (y - .095, z + .09), (y - .108, z + .12)], .0815, .003, "silver", .001, mirror=True)
    # ------------------------------------------------ head lamp, screen, bars
    lamp = f(.585, .150)
    q.round_lamp(fork, lamp, .088)
    for s in (-1, 1):                        # arms that hold it
        fork.plate([(lamp.y - .010, lamp.z + .060), (lamp.y + .010, lamp.z), (lamp.y - .010, lamp.z - .060), (lamp.y - .120, lamp.z - .085), (lamp.y - .155, lamp.z - .020), (lamp.y - .175, lamp.z + .070), (lamp.y - .110, lamp.z + .085)],
                   s * .0865 - .009 * (s > 0) , .009, "black", .004)
    fork.plate([(lamp.y - .135, lamp.z + .172), (lamp.y - .045, lamp.z + .130), (lamp.y - .010, lamp.z + .100), (lamp.y - .05, lamp.z + .085), (lamp.y - .15, lamp.z + .100)], -.070, .140, "black", .008, seg=3)
    fork.loft([(lamp.y - .004, lamp.z + .128, .014, .004, .004, 3, 3), (lamp.y + .012, lamp.z + .104, .022, .004, .004, 3, 3), (lamp.y + .020, lamp.z + .088, .026, .004, .004, 3, 3)], "silver", 16, 3)
    fork.box((.034, .006, .014), lamp + Vector((.085, .022, .006)), "paint", .002)
    q.dash(fork, f(.765, .055) + Vector((0, 0, .025)))
    q.indicator(fork, f(.60, .050, .098) + Vector((.020, 0, .020)))
    clamp = f(.72, -.010)
    for s in (-1, 1):
        fork.box((.030, .038, .062), clamp + Vector((s * .050, 0, .018)), "satin", .006, seg=3)
    top = clamp + Vector((0, .002, .044))
    tip = q.bars(fork, [top, top + Vector((.090, -.002, .002)), top + Vector((.165, -.012, .038)), top + Vector((.245, -.050, .052)), top + Vector((.395, -.105, .046))], r=.0125)
    # cables and hoses
    for s, y in ((1, .0), (-1, .01), (.6, .02)):
        fork.tube([tuple(top + Vector((s * .22, .03, .05))), tuple(f(.72, .10, s * .09)), tuple(f(.60, .07, s * .05)), tuple(f(.48, -.02, s * .05))], .0035, "rubber", 6, 6)
    slider.tube([f(.10, -.05, -.102), f(.20, -.035, -.118), f(.34, .030, -.112)], .0035, "rubber", 6, 5)
    # ------------------------------------------------ tank: wide shoulders, narrow at the knees
    tank = frame.loft([(.330, .835, .052, .055, .040, 2.6, 3.0), (.305, .842, .095, .085, .060, 2.5, 3.0), (.245, .850, .138, .112, .085, 2.5, 3.2, 0, .18), (.155, .852, .150, .122, .100, 2.5, 3.0, 0, .28),
                       (.050, .846, .134, .114, .105, 2.5, 3.0, 0, .30), (-.040, .836, .102, .088, .095, 2.5, 3.0, 0, .22), (-.105, .826, .082, .050, .070, 2.6, 3, 0, .1), (-.135, .820, .070, .020, .050, 2.6, 3)],
                      "base", 56, 9)
    frame.turn([(.030, 0), (.030, .004), (.026, .0065), (.0, .0065)], "satin", (0, .165, .9735), (0, .03, 1), 32)
    for k in range(6):
        a = k * math.tau / 6
        frame.bolt(Vector((math.cos(a) * .024, .165 + math.sin(a) * .024, .979)), .002)
    marks(frame, tank)
    # ------------------------------------------------ seat and tail
    frame.loft([(-.085, .822, .060, .026, .030, 2.8, 3), (-.130, .818, .098, .018, .040, 2.8, 3.2), (-.220, .806, .128, .010, .040, 3.0, 3.2), (-.330, .812, .132, .012, .042, 3.0, 3.2), (-.395, .832, .124, .020, .050, 2.8, 3.2),
                (-.440, .856, .114, .024, .060, 2.8, 3.2), (-.560, .872, .104, .020, .046, 2.8, 3), (-.680, .880, .088, .016, .032, 2.8, 3), (-.735, .880, .060, .008, .020, 2.6, 3)], "seat", 44, 7)
    frame.loft([(-.10, .785, .100, .004, .012, 3, 3), (-.30, .772, .124, .006, .016, 3, 3), (-.45, .800, .116, .010, .020, 3, 3), (-.62, .838, .098, .010, .022, 3, 3), (-.745, .858, .070, .010, .018, 3, 3), (-.775, .864, .040, .006, .010, 3, 3)],
               "black", 32, 6)
    for s in (-1, 1):                        # tail sides
        frame.plate([(-.36, .795), (-.52, .838), (-.755, .872), (-.770, .855), (-.60, .800), (-.40, .740), (-.27, .730)], s * .094 - .007, .014, "black", .005, seg=3)
        frame.plate([(-.53, .822), (-.70, .858), (-.66, .840), (-.54, .806)], s * .1025 - .001, .003, "silver", .001)
    frame.box((.110, .016, .020), (0, -.782, .862), "lamp_rear", .004, seg=3)
    a = (0, -.965, .725)
    q.plate_holder(frame, a, .42, (0, -.775, .850))
    q.indicator(frame, (.045, -.870, .800), back=True)
    # ------------------------------------------------ silver plates: beside the radiator and under the seat
    for s in (-1, 1):
        k = lambda y, z, x: (y, z, s * x)
        frame.plate([(.345, .745), (.300, .775), (.120, .735), (.165, .690), (.205, .640), (.200, .560), (.225, .400), (.262, .365), (.315, .520)], s * .160 - .009, .018, "silver", .007, seg=3)
        frame.plate([(.345, .745), (.315, .520), (.262, .365), (.258, .41), (.290, .53), (.305, .745)], s * .135 - .020, .040, "black", .004)
        frame.plate([(.240, .560), (.190, .655), (.105, .735), (.040, .735), (.060, .690), (.130, .640), (.190, .540)], s * .145 - .012, .024, "black", .005)
        frame.plate([(-.100, .750), (-.330, .765), (-.310, .735), (-.165, .610), (-.135, .640)], s * .122 - .006, .012, "silver", .004, seg=3)
        frame.plate([(-.050, .765), (-.095, .765), (-.130, .640), (-.170, .590), (-.155, .480), (-.160, .400), (-.120, .330), (-.060, .350), (-.060, .480), (-.030, .620)], s * .128 - .014, .028, "black", .006, seg=3)
        frame.turn([(.024, 0), (.024, .008), (.019, .011), (.008, .011), (.007, .006)], "satin", (s * .142, PIVOT[1], PIVOT[2]), (s, 0, 0), 24)
        # frame beams
        frame.tube([(s * .035, .345, .80), (s * .095, .20, .765), (s * .110, .02, .745), (s * .112, -.08, .69), (s * .115, -.125, .52), (s * .115, -.13, .40)], .019, "satin", 12, 8)
        frame.tube([(s * .035, .355, .74), (s * .075, .29, .56), (s * .085, .25, .42)], .017, "satin", 12, 6)
        frame.tube([(s * .105, -.08, .70), (s * .108, -.35, .745), (s * .080, -.70, .840)], .0115, "satin", 10, 5)
        frame.tube([(s * .112, -.13, .52), (s * .112, -.33, .665), (s * .095, -.50, .790)], .0115, "satin", 10, 5)
    frame.turn([(.032, -.07), (.036, -.065), (.036, .065), (.032, .07)], "satin", f.head(.615), f.up, 24)
    frame.box((.19, .26, .10), (0, .12, .735), "black", .02)                       # air box
    frame.box((.17, .30, .09), (0, -.25, .730), "black", .02)                      # battery, rear mudguard
    frame.loft([(-.38, .70, .070, .006, .012, 3, 3), (-.55, .735, .078, .006, .012, 3, 3), (-.74, .80, .075, .006, .010, 3, 3)], "black", 20, 5)
    # ------------------------------------------------ engine
    engine(frame)
    q.radiator(frame, (0, .318, .600), (.235, .250), .20)
    # belly pan: black, angular
    for s in (-1, 1):
        frame.plate([(.285, .400), (.305, .330), (.250, .240), (.130, .190), (-.070, .185), (-.110, .235), (-.040, .285), (.080, .290), (.150, .345), (.215, .440)], s * .118 - .010, .020, "black", .006, seg=3)
        frame.plate([(.235, .315), (.150, .255), (.050, .245), (.120, .285), (.190, .345)], s * .130 - .002, .003, "gap", 0)
    frame.loft([(.300, .33, .100, .050, .050, 3, 3), (.240, .265, .118, .040, .050, 3, 3), (.120, .215, .118, .030, .035, 3, 3), (-.060, .205, .110, .030, .026, 3, 3), (-.100, .215, .095, .020, .012, 3, 3)], "black", 28, 6)
    # exhaust: one pipe down the front, flat silencer low on the right
    frame.tube([(.0, .205, .590), (.010, .275, .560), (.030, .300, .480), (.060, .285, .36), (.085, .20, .275), (.100, .05, .255), (.118, -.12, .262), (.150, -.235, .300)], .021, "steel", 16, 9)
    q.muffler(frame, (.155, -.215, .295), (.178, -.560, .440), .056, .86)
    frame.plate([(-.27, .375), (-.50, .475), (-.515, .445), (-.29, .335)], .207, .004, "silver", .002)
    frame.tube([(.165, -.50, .45), (.120, -.44, .56), (.108, -.40, .69)], .007, "satin", 8, 5)
    # shock absorber
    q_shock(frame, (0, -.215, .44), (0, -.135, .70))
    for s in (-1, 1):
        foot(frame, s)
    # side stand, folded
    frame.tube([(-.125, -.03, .235), (-.150, -.14, .215), (-.158, -.26, .225)], .009, "satin", 10, 5)
    # ------------------------------------------------ swing arm
    q.swing_arm(arm, PIVOT, REAR, .108, chain_x=-.077)
    q.caliper(arm, Vector(REAR) + Vector((.067, 0, 0)), .115, 1.1, 1, length=.045)
    arm.plate([(-.30, .43), (-.46, .520), (-.60, .585), (-.66, .565), (-.50, .480), (-.34, .405)], .100, .008, "black", .003)
    return [frame, fork, slider, arm, wf, wr]


def q_shock(p, a, b, r=.030, spring="accent"):
    a, b = Vector(a), Vector(b)
    d = (b - a)
    L = d.length
    d.normalize()
    s = d.orthogonal().normalized()
    u = d.cross(s)
    p.rod(a, b, .011, "chrome", 12)
    p.turn([(.020, L * .55), (.021, L * .56), (.021, L), (.01, L)], "satin", a, d, 18)
    path = [a + d * (L * (.10 + .72 * k / 96)) + (s * math.cos(k * math.tau / 16) + u * math.sin(k * math.tau / 16)) * r for k in range(97)]
    p.tube(path, .0052, spring, 7, 1)
    for h in (.08, .84):
        p.turn([(.034, L * h), (.036, L * h + .004), (.034, L * h + .010), (.012, L * h + .012)], "satin", a, d, 20)


def foot(p, s, peg=(.155, -.200, .335), heel=True):
    """Peg with its bracket, pedal or gear lever, pillion peg."""
    x, y, z = peg
    p.plate([(y + .060, z + .100), (y + .015, z + .020), (y + .012, z - .012), (y - .022, z - .012), (y - .070, z + .065), (y - .040, z + .120)], s * (x - .020) - .005, .010, "alu", .003)
    p.plate([(y + .030, z + .070), (y + .005, z + .035), (y - .040, z + .070), (y - .030, z + .095)], s * (x - .013) - .003, .004, "gap", 0)
    p.rod((s * (x - .018), y, z), (s * (x + .070), y, z), .0100, "alu", 10)
    p.box((.064, .026, .010), (s * (x + .040), y, z + .008), "rubber", .003)
    for k in range(5):
        p.box((.004, .027, .004), (s * (x + .018 + .011 * k), y, z + .014), "rubber", .001, seg=1)
    if s > 0:
        p.tube([(s * (x - .005), y - .005, z - .018), (s * (x + .002), y + .07, z - .030), (s * (x + .012), y + .155, z - .010)], .0065, "alu", 8, 5)
        p.box((.040, .022, .008), (s * (x + .020), y + .155, z - .006), "alu", .002)
    else:
        p.tube([(s * (x - .005), y + .040, z - .008), (s * (x + .002), y + .100, z - .006), (s * (x + .008), y + .160, z + .010)], .0060, "alu", 8, 5)
        p.rod((s * (x + .004), y + .160, z + .010), (s * (x + .044), y + .160, z + .010), .0085, "rubber", 10)
    # pillion
    p.tube([(s * .110, y - .20, z + .34), (s * .128, y - .235, z + .21), (s * .140, y - .250, z + .150)], .0085, "satin", 8, 5)
    p.tube([(s * .112, y - .06, z + .30), (s * .128, y - .19, z + .19), (s * .140, y - .250, z + .150)], .0085, "satin", 8, 5)
    p.box((.075, .022, .014), (s * .175, y - .250, z + .152), "rubber", .004)


def engine(p):
    """Crankcase, upright finned cylinder leaning a little forwards, covers with bolts, starter, hoses."""
    case = [(.150, .470), (.205, .430), (.215, .350), (.170, .270), (.060, .235), (-.070, .245), (-.120, .320), (-.110, .440), (-.045, .500), (.060, .510)]
    p.plate(case, -.095, .190, "engine", .014, seg=3)
    a, up, f, turn = q.finned_cylinder(p, (0, .105, .490), .22, .062, .105, 5)
    head = a + up * .135
    p.box((.160, .165, .065), head, "cover", .014, turn, seg=3)
    p.box((.140, .145, .034), head + up * .048, "engine", .012, turn, seg=3)
    for s in (-1, 1):
        for k in (-1, 1):
            p.bolt(head + up * .020 + Vector((s * .081, k * .05, 0)), .0075, side=s)
        p.turn([(.030, 0), (.030, .008), (.024, .013), (.0, .013)], "cover", head + Vector((s * .080, 0, .006)), (s, 0, 0), 28)
    # right: clutch. left: generator, front sprocket
    for s, c, r, d in ((1, (.030, .365), .078, .038), (1, (.140, .335), .044, .026), (-1, (.120, .345), .068, .036), (-1, (-.075, .400), .052, .020)):
        at = Vector((s * .094, *c))
        p.turn([(r * 1.10, 0), (r * 1.10, d * .55), (r * .98, d * .86), (r * .86, d), (r * .60, d), (r * .56, d * .90), (r * .20, d * .90), (r * .16, d * 1.02), (.0, d * 1.02)], "cover", at, (s, 0, 0), 44, sharp=26)
        for k in range(7):
            g = k * math.tau / 7 + .3
            p.bolt(at + Vector((s * d * .50, math.cos(g) * r * 1.12, math.sin(g) * r * 1.12)), .0062, side=s)
    for s in (-1, 1):
        p.plate([(-.010, .470), (-.085, .470), (-.100, .430), (-.050, .375), (.020, .440)], s * .108 - .010, .020, "satin", .005, seg=2)
    p.rod((-.070, .02, .530), (.060, .02, .530), .027, "satin", 20, bevel=.004)        # starter
    p.tube([(-.02, .00, .640), (-.02, -.08, .655), (-.02, -.14, .67)], .026, "rubber", 16, 5)   # intake
    for s, pts in ((1, [(.085, .300, .495), (.100, .22, .455), (.100, .12, .445), (.096, .06, .43)]), (-1, [(-.085, .300, .705), (-.105, .21, .700), (-.080, .14, .655)])):
        p.tube(pts, .012, "rubber", 12, 6)
    p.turn([(.032, 0), (.034, .01), (.034, .055), (.028, .07)], "black", (.0, .215, .345), (0, 1, -.1), 24)   # oil filter


def marks(p, tank):
    """The sign on the tank: our own 3 5 0 cut at an angle, blue and white."""
    def slab(y, z, w, h, lean=.30):
        return [(y + lean * (z - .85), z), (y - w + lean * (z - .85), z), (y - w + lean * (z + h - .85), z + h), (y + lean * (z + h - .85), z + h)]
    for side in (-1, 1):
        d = lambda *a: (slab(*a) if side < 0 else slab(*a))
        t, H, W, z = .0165, .088, .058, .806
        # seen from the left the bike looks left: + y is on the left, so a letter begins at the larger y
        first, step = (.222, -.080) if side < 0 else (.062, .080)

        def digit(y, which):
            # bars by their place in the figure: top, middle, foot, left and right of each half
            L, R = (y, y - W + t) if side < 0 else (y - W + t, y)
            m = z + H / 2 - t / 2
            bars = [d(y, z + H - t, W, t), d(y, z, W, t)]
            if which != "0":
                bars.append(d(y, m, W, t))
            for hi, left in {"3": ((1, 0), (0, 0)), "5": ((1, 1), (0, 0)), "0": ((1, 0), (0, 0), (1, 1), (0, 1))}[which]:
                bars.append(d(L if left else R, z + (H / 2 if hi else 0), t, H / 2))
            return bars
        for k, ch in enumerate("350"):
            p.decal(tank, digit(first + step * k, ch), "paint" if k < 2 else "white", side, .0007)
        # a thin line that runs on to the seat
        p.decal(tank, [d(-.010 if side < 0 else -.010, .792, .070, .008)], "silver", side, .0007)
