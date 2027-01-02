"""The other motorbikes: three builders (naked, sport, motard), each bike its own numbers and shapes. Our own designs, no maker's."""
import math

from mathutils import Matrix, Vector

from gekko import engine, foot, q_shock
from kit import Part
import parts as q


def start(wb, rf, rr, rake, offset, pivot, head=.66):
    front, rear = (0, wb / 2, rf), (0, -wb / 2, rr)
    f = q.Fork(front, rake, offset)
    return front, rear, f, Part("frame"), Part("fork", f.head(head)), Part("slider", front), Part("arm", pivot)


def mudguard(p, axle, r, half, a0, a1, mat="paint", point=.5, arms=.0, arm_mat="black", to=None):
    """Over a wheel from angle a0 (front) to a1, pointed in front."""
    rows = []
    n = 16
    for k in range(n + 1):
        t = k / n
        a = math.radians(a0 + (a1 - a0) * t)
        tip = 1 - point * max(0, 1 - t / .3) ** 2 - .25 * max(0, (t - .75) / .25) ** 2
        outer = [(-1, -.34), (-.95, -.12), (-.6, .05), (-.2, .10), (.2, .10), (.6, .05), (.95, -.12), (1, -.34)]
        inner = [(x * .94, d - .05) for x, d in outer[::-1]]
        rows.append([Vector(axle) + Vector((x * half * tip, math.cos(a) * (r + d * .08), math.sin(a) * (r + d * .08))) for x, d in outer + inner])
    p.grid(rows, mat, sharp=26)
    if arms:
        y, z = axle[1], axle[2]
        p.plate([(y - .150, z + .255), (y - .030, z + .300), (y - .045, z + .15), (y - .060, z + .06), (y - .100, z + .07), (y - .125, z + .17)], half * .93, .006, arm_mat, .002, mirror=True)


def tail_plate(frame, at, arm, tilt=.45):
    q.plate_holder(frame, at, tilt, arm)
    q.indicator(frame, (.040, at[1] + .080 * math.sin(tilt) + .004, at[2] + .080 * math.cos(tilt)), back=True)


def inline(p, n, wide, y=.085, lean=.45, mat="engine", pipes=True):
    """An engine with n cylinders side by side: crankcase, block leaning forwards, head, covers, pipes."""
    case = [(.200, .470), (.235, .400), (.215, .310), (.150, .255), (.020, .235), (-.110, .260), (-.150, .350), (-.120, .470), (-.030, .525), (.080, .520)]
    p.plate(case, -wide * .42, wide * .84, mat, .014, seg=3)
    a = Vector((0, y, .490))
    up, f = Vector((0, math.sin(lean), math.cos(lean))), Vector((0, math.cos(lean), -math.sin(lean)))
    turn = Matrix((Vector((1, 0, 0)), f, up)).transposed()
    p.box((wide * .94, .165, .13), a + up * .065, mat, .012, turn, seg=3)
    p.box((wide, .180, .070), a + up * .160, "cover", .014, turn, seg=3)
    p.box((wide * .96, .150, .040), a + up * .212, mat, .014, turn, seg=3)
    for s in (-1, 1):
        for cy, cz, r, d in ((.060, .375, .078, .040), (.155, .350, .048, .026)) if s > 0 else ((.120, .350, .070, .036), (-.085, .405, .050, .020)):
            at = Vector((s * wide * .42, cy, cz))
            p.turn([(r * 1.10, 0), (r * 1.10, d * .55), (r * .98, d * .86), (r * .86, d), (r * .55, d), (r * .50, d * .88), (.0, d * .88)], "cover", at, (s, 0, 0), 40, sharp=26)
            for k in range(7):
                g = k * math.tau / 7 + .3
                p.bolt(at + Vector((s * d * .5, math.cos(g) * r * 1.12, math.sin(g) * r * 1.12)), .006, side=s)
    for i in range(n if pipes else 0):
        x = (i - (n - 1) / 2) * wide * .86 / max(n - 1, 1)
        s0 = a + up * .165 + f * .085 + Vector((x, 0, 0))
        p.tube([s0, s0 + f * .05 - up * .02, Vector((x * .9, .315, .44)), Vector((x * .55, .27, .285)), Vector((x * .18 + .015, .13, .235)), Vector((.03, -.02, .232))], .0185, "steel", 12, 7)


def fairing(p, rows, mat="paint", n=56, steps=7):
    """Skin over flat cuts, from the belly up to the screen: (z, rear end, front end, half width, roundness in front, behind)."""
    return p.loft([(z, (a + b) / 2, w, (b - a) / 2, (b - a) / 2, e1, e2) for z, a, b, w, e1, e2 in rows], mat, n, steps, "z", sharp=42)


def twin_seat(frame, y0, z0, rise, mat="seat", w=.120, tail="paint", up=.10):
    """Rider's seat, step, small pad, and the pointed tail under it."""
    frame.loft([(y0, z0 + .020, w * .55, .020, .030, 2.6, 3), (y0 - .07, z0 + .010, w * .9, .012, .035, 2.8, 3), (y0 - .20, z0, w * 1.05, .010, .040, 3, 3), (y0 - .30, z0 + .012, w * 1.0, .016, .045, 2.8, 3), (y0 - .345, z0 + .040, w * .78, .016, .06, 2.6, 3)], mat, 40, 6)
    frame.loft([(y0 - .335, z0 + .055 + rise, w * .55, .012, .05, 2.6, 3), (y0 - .40, z0 + .065 + rise, w * .80, .018, .05, 2.8, 3), (y0 - .53, z0 + .080 + rise, w * .62, .016, .04, 2.8, 3), (y0 - .58, z0 + .085 + rise, w * .35, .006, .02, 2.6, 3)], mat, 36, 5)
    t = frame.loft([(y0 - .02, z0 - .035, w * .55, .020, .030, 3, 2.6), (y0 - .18, z0 - .030, w * 1.02, .026, .045, 3, 2.6), (y0 - .34, z0 + .010 + rise * .5, w * .98, .050, .055, 2.8, 2.5), (y0 - .48, z0 + .045 + rise, w * .78, .030, .050, 2.6, 2.4),
                    (y0 - .62, z0 + .075 + rise, w * .48, .018, .030, 2.4, 2.2), (y0 - .70, z0 + .092 + rise, w * .22, .008, .012, 2.2, 2)], tail, 44, 7)
    frame.box((w * .62, .012, .016), (0, y0 - .695, z0 + .082 + rise), "lamp_rear", .004, seg=3)
    return t, (y0 - .69, z0 + .065 + rise)


def grille(p, polys, skin, mat, lift=.0008):
    for s in (-1, 1):
        p.decal(skin, polys, mat, s, lift)


def frame_beams(frame, mat, pivot, wide=.115, top=.80):
    """Two beams of pressed alloy from the steering head to the swing arm."""
    for s in (-1, 1):
        o = [(.375, top + .050), (.20, top - .010), (.00, top - .060), (-.110, top - .170), (pivot[1] - .030, pivot[2] + .05), (pivot[1] - .035, pivot[2] - .060), (pivot[1] + .045, pivot[2] - .065), (-.040, top - .250), (.060, top - .140), (.250, top - .105), (.380, top - .040)]
        x = [wide * .45, wide * .9, wide, wide, wide, wide, wide, wide, wide, wide * .9, wide * .45]
        frame.plate([(y, z, s * a - s * .012) for (y, z), a in zip(o, x)], 0, s * .024, mat, .006, seg=3)
        frame.turn([(.022, 0), (.022, .008), (.017, .011), (.008, .011)], "satin", (s * (wide + .010), pivot[1], pivot[2]), (s, 0, 0), 24)


# ------------------------------------------------------------------------------------------------ naked
def naked(small):
    """small: the 125 with one cylinder. Else the 800 with three."""
    wb = 1.345 if small else 1.405
    pivot = (0, -.120, .400)
    rf, rr = (.290, .300) if small else (.300, .317)
    front, rear, f, frame, fork, slider, arm = start(wb, rf, rr, .43 if small else .415, .034, pivot)
    w = (.100, .140) if small else (.120, .180)
    wf = q.wheel("wheel_f", front, rf, w[0], w[0] * .74, "cast", .140 if small else .155, (-1,) if small else (-1, 1), lip="rim")
    wr = q.wheel("wheel_r", rear, rr, w[1], w[1] * .74, "cast", .110, (1,), sprocket=.092 if small else .084, spokes=10)
    half = .092 if small else .104
    q.fork_legs(fork, slider, f, half, .69, upside_down=True, sleeve="satin" if small else "gold")
    for s in (-1,) if small else (-1, 1):
        q.caliper(slider, Vector(front) + Vector((s * .067, 0, 0)), .140 if small else .155, 2.5, s, "satin" if small else "accent")
    mudguard(slider, front, rf + .024, w[0] * .58, 62, 140, "paint" if small else "black", .55, 1)
    # mask: a wedge with two thin eyes and a lens under them
    L = f(.585, .135)
    mask = fork.loft([(L.y + .060, L.z - .055, .030, .030, .040, 2.6, 2.2), (L.y + .035, L.z - .020, .085, .075, .075, 2.6, 2.2), (L.y - .030, L.z + .010, .118, .100, .100, 2.6, 2.4), (L.y - .110, L.z + .030, .112, .095, .100, 2.8, 2.6), (L.y - .150, L.z + .035, .095, .070, .080, 2.8, 2.6)],
                     "paint", 48, 7)
    grille(fork, [[(L.y + .058, L.z - .030), (L.y - .005, L.z + .026), (L.y - .035, L.z + .030), (L.y + .010, L.z - .020)]], mask, "lamp_front", .0016)
    grille(fork, [[(L.y + .070, L.z - .040), (L.y - .005, L.z + .040), (L.y - .060, L.z + .046), (L.y - .030, L.z - .040), (L.y + .02, L.z - .070)]], mask, "gap", .0009)
    fork.turn([(.030, -.01), (.032, .012), (.026, .016), (.0, .020)], "lamp_front", (0, L.y + .052, L.z - .050), (0, 1, -.15), 28, smooth_n=2)
    fork.plate([(L.y - .015, L.z + .115), (L.y - .080, L.z + .175), (L.y - .125, L.z + .190), (L.y - .120, L.z + .120)], -.062, .124, "black", .008, seg=3)
    q.dash(fork, f(.755, .050) + Vector((0, 0, .022)), (.120, .065))
    q.indicator(fork, f(.575, .040, half) + Vector((.018, 0, .0)))
    clamp = f(.710, -.010)
    for s in (-1, 1):
        fork.box((.030, .038, .055), clamp + Vector((s * .048, 0, .016)), "satin", .006, seg=3)
    top = clamp + Vector((0, .002, .042))
    q.bars(fork, [top, top + Vector((.090, -.002, .002)), top + Vector((.160, -.010, .030)), top + Vector((.240, -.045, .040)), top + Vector((.380, -.095, .032))], r=.0125, mirrors="stalk")
    for s, y in ((1, .0), (-1, .01)):
        fork.tube([tuple(top + Vector((s * .21, .03, .04))), tuple(f(.72, .10, s * .09)), tuple(f(.60, .05, s * .05)), tuple(f(.48, -.02, s * .05))], .0035, "rubber", 6, 6)
    # tank with shoulders that reach forwards beside the fork
    k = .92 if small else 1.0
    tank = frame.loft([(.345, .815, .070 * k, .050, .040, 2.6, 2.6), (.290, .840, .125 * k, .085, .070, 2.4, 2.8, 0, .15), (.200, .855, .158 * k, .105, .095, 2.3, 2.8, 0, .30), (.090, .852, .148 * k, .105, .100, 2.4, 2.8, 0, .35),
                       (-.010, .838, .108 * k, .085, .090, 2.5, 3, 0, .25), (-.085, .822, .082 * k, .048, .070, 2.6, 3, 0, .1), (-.120, .812, .070 * k, .018, .050, 2.6, 3)], "paint", 56, 9)
    grille(frame, [[(.300, .800), (.060, .815), (.030, .775), (.260, .760)]], tank, "base")
    grille(frame, [[(.245, .905), (.06, .880), (.02, .868), (.05, .860), (.25, .885)]], tank, "white" if small else "accent")
    frame.turn([(.030, 0), (.030, .004), (.026, .0065), (.0, .0065)], "satin", (0, .175, .958), (0, .05, 1), 32)
    for s in (-1, 1):
        frame.plate([(.400, .800), (.330, .855), (.190, .800), (.130, .730), (.190, .640), (.265, .560), (.300, .650), (.345, .730)], s * .150 * k - .010, .020, "base", .008, seg=3)
        frame.plate([(.375, .795), (.325, .825), (.215, .775), (.245, .740), (.325, .745)], s * .1605 * k - .002, .004, "silver" if small else "accent", .0015)
    _, end = twin_seat(frame, -.085, .795, .012 if small else .03, tail="paint", w=.108 if small else .118)
    tail_plate(frame, (0, -.930, .700), (0, end[0] + .03, end[1] - .01))
    frame_beams(frame, "satin" if small else "alu", pivot, .108 if small else .122)
    for s in (-1, 1):
        frame.tube([(s * .100, -.06, .70), (s * .100, -.34, .775), (s * .070, -.62, .865)], .0115, "satin", 10, 5)
        frame.tube([(s * .105, -.12, .52), (s * .102, -.30, .66), (s * .085, -.46, .815)], .0115, "satin", 10, 5)
        foot(frame, s, (.150, -.215, .350))
    frame.turn([(.032, -.07), (.036, -.065), (.036, .065), (.032, .07)], "satin", f.head(.615), f.up, 24)
    frame.box((.18, .30, .10), (0, .10, .735), "black", .02)
    frame.box((.15, .30, .08), (0, -.25, .740), "black", .02)
    if small:
        engine(frame)
        q.radiator(frame, (0, .300, .610), (.200, .190), .20, guard="satin")
        frame.tube([(.0, .205, .590), (.010, .275, .560), (.030, .295, .480), (.055, .275, .34), (.080, .17, .240), (.095, .02, .232), (.115, -.14, .262), (.140, -.235, .300)], .0165, "steel", 14, 9)
        q.muffler(frame, (.145, -.215, .295), (.168, -.520, .420), .048, .85)
        frame.plate([(-.27, .365), (-.47, .445), (-.485, .415), (-.29, .330)], .190, .004, "paint", .002)
    else:
        inline(frame, 3, .330)
        q.radiator(frame, (0, .345, .560), (.330, .260), .22, guard="satin")
        # belly silencer with a short outlet on the right
        frame.loft([(.050, .215, .085, .045, .030, 3, 3), (-.060, .210, .125, .050, .030, 3, 3), (-.200, .215, .120, .050, .030, 3, 3), (-.260, .225, .085, .035, .025, 3, 3)], "satin", 30, 5)
        q.muffler(frame, (.085, -.150, .215), (.170, -.345, .285), .036, 1.25, "satin", "alu")
        for s in (-1, 1):
            frame.plate([(.285, .395), (.305, .310), (.230, .215), (.060, .165), (-.060, .165), (.010, .235), (.120, .260), (.200, .330)], s * .135 - .009, .018, "paint", .006, seg=3)
    q_shock(frame, (0, -.215, .44), (0, -.135, .70), spring="gold" if small else "accent")
    frame.tube([(-.125, -.03, .235), (-.150, -.14, .215), (-.158, -.26, .225)], .009, "satin", 10, 5)
    q.swing_arm(arm, pivot, rear, .104 if small else .122, "satin" if small else "alu", braced=not small, chain_x=-.077, rear_r=.092 if small else .084)
    q.caliper(arm, Vector(rear) + Vector((.067, 0, 0)), .110, 1.1, 1, length=.042)
    mudguard(arm, rear, rr + .022, w[1] * .52, 30, 100, "black", .3)
    return [frame, fork, slider, arm, wf, wr]


# ------------------------------------------------------------------------------------------------ sport
def sport(kind):
    """kind: 125 (slim, two-stroke with its chamber), 600, 1000 (with wings)."""
    c = {125: dict(wb=1.365, rf=.290, rr=.302, rake=.420, w=(.110, .150), d=.150, wide=.86, z=-.015),
         600: dict(wb=1.380, rf=.300, rr=.315, rake=.415, w=(.120, .180), d=.155, wide=.97, z=0),
         1000: dict(wb=1.425, rf=.300, rr=.322, rake=.410, w=(.120, .198), d=.165, wide=1.0, z=.005)}[kind]
    wb, rf, rr, k, dz = c["wb"], c["rf"], c["rr"], c["wide"], c["z"]
    pivot = (0, -.130, .405)
    front, rear, f, frame, fork, slider, arm = start(wb, rf, rr, c["rake"], .032, pivot, .60)
    two = (-1, 1)
    wf = q.wheel("wheel_f", front, rf, c["w"][0], c["w"][0] * .74, "cast", c["d"], two if kind != 125 else (-1,), lip="rim", spokes=12 if kind == 1000 else 10)
    wr = q.wheel("wheel_r", rear, rr, c["w"][1], c["w"][1] * .74, "cast", .110, (1,), sprocket=.084, spokes=12 if kind == 1000 else 10)
    half = .100
    q.fork_legs(fork, slider, f, half, .60, sleeve={125: "satin", 600: "satin", 1000: "gold"}[kind])
    for s in two if kind != 125 else (-1,):
        q.caliper(slider, Vector(front) + Vector((s * .067, 0, 0)), c["d"], 2.5, s, "gold" if kind == 1000 else "satin", .070)
    mudguard(slider, front, rf + .022, c["w"][0] * .60, 52, 150, "paint", .6, 1, "paint")
    # clip-ons under the top yoke
    for s in two:
        fork.turn([(.036, -.014), (.039, -.011), (.039, .011), (.036, .014)], "satin", f(.525, 0, s * half), f.up, 22)
    b = f(.525, .012)
    q.bars(fork, [b + Vector((half + .03, -.005, 0)), b + Vector((.185, -.030, -.004)), b + Vector((.330, -.085, -.020))], r=.0125, mirrors="", cups=True, grip=.115)
    # ---- fairing
    Z = lambda z: z + dz
    low = {125: .205, 600: .165, 1000: .160}[kind]
    wing = k
    main = [(low, -.170, .165, .060 * wing, 2.2, 2.4), (low + .025, -.215, .235, .105 * wing, 2.2, 2.6), (.300, -.215, .300, .165 * wing, 2.2, 2.8), (.420, -.130, .318, .192 * wing, 2.1, 2.8), (.540, -.045, .325, .212 * wing, 2.1, 2.8),
            (.640, .010, .345, .222 * wing, 2.1, 2.8), (.710, .060, .440, .222 * wing, 2.0, 2.8)]
    nose = {125: [(.770, .120, .640, .200 * wing, 2.0, 2.6), (.830, .190, .735, .178 * wing, 2.0, 2.6), (.890, .270, .745, .150 * wing, 2.0, 2.4), (.945, .340, .690, .112 * wing, 2.0, 2.2), (.975, .400, .620, .060 * wing, 2, 2)],
            600: [(.765, .120, .650, .212 * wing, 1.9, 2.6), (.815, .190, .775, .192 * wing, 1.85, 2.6), (.870, .270, .775, .160 * wing, 1.9, 2.4), (.925, .340, .715, .122 * wing, 2.0, 2.2), (.960, .400, .640, .070 * wing, 2, 2)],
            1000: [(.765, .120, .660, .215 * wing, 1.85, 2.6), (.810, .190, .800, .200 * wing, 1.75, 2.6), (.860, .270, .790, .165 * wing, 1.8, 2.4), (.915, .340, .720, .125 * wing, 2.0, 2.2), (.950, .400, .640, .070 * wing, 2, 2)]}[kind]
    skin = fairing(frame, [(Z(z), *r) for z, *r in main + nose])
    y1 = {125: .735, 600: .775, 1000: .800}[kind]
    if kind != 125:                           # open at the side: engine and frame are seen
        frame.cut(skin, [[(.185, Z(.690)), (-.40, Z(.690)), (-.40, Z(.285)), (.190, Z(.285)), (.140, Z(.50))]])
        inline(frame, 4, .300, lean=.50, y=.07, pipes=False)
        for s in two:                         # a blade over the edge
            frame.plate([(.215, Z(.700)), (.170, Z(.690)), (.128, Z(.500)), (.180, Z(.290)), (.235, Z(.300)), (.185, Z(.510))], s * .205 * k - .006, .012, "base" if kind == 600 else "paint", .004, seg=2)
        for w0, h0, zz in ((.052, .016, .800),):
            frame.loft([(y1 - .06, Z(zz), w0, h0, h0, 2.6, 2.6), (y1 - .012, Z(zz), w0 * .9, h0, h0, 2.6, 2.6)], "gap", 28, 1)
    # lamps, intakes, vents and the second colour are cut from the skin
    if kind == 125:
        grille(frame, [[(y1 - .005, Z(.855)), (y1 - .11, Z(.885)), (y1 - .17, Z(.870)), (y1 - .15, Z(.815)), (y1 - .05, Z(.800))]], skin, "gap", .0008)
        grille(frame, [[(y1 - .020, Z(.848)), (y1 - .10, Z(.872)), (y1 - .14, Z(.862)), (y1 - .125, Z(.825)), (y1 - .05, Z(.813))]], skin, "lamp_front", .0016)
    else:
        grille(frame, [[(y1 - .010, Z(.840)), (y1 - .16, Z(.885)), (y1 - .235, Z(.880)), (y1 - .20, Z(.845)), (y1 - .07, Z(.805))]], skin, "gap", .0008)
        grille(frame, [[(y1 - .035, Z(.838)), (y1 - .16, Z(.874)), (y1 - .205, Z(.873)), (y1 - .165, Z(.852)), (y1 - .06, Z(.824))]], skin, "lamp_front", .0016)
        grille(frame, [[(y1 - .060, Z(.795)), (y1 - .20, Z(.800)), (y1 - .235, Z(.775)), (y1 - .15, Z(.765))]], skin, "gap", .0008)
    if kind == 125:
        grille(frame, [[(.160, Z(.585)), (.045, Z(.560)), (-.020, Z(.470)), (.060, Z(.440)), (.160, Z(.500))], [(.215, Z(.470)), (.190, Z(.545)), (.165, Z(.535)), (.185, Z(.460))]], skin, "gap", .0008)
    low_cut = Z(.345)
    grille(frame, [[(.34, low_cut - .02), (-.30, low_cut - .09), (-.30, low - .05), (.34, low - .05)]], skin, "base", .0006)
    stripe = {125: ("white", .395, .03), 600: ("white", .36, .05), 1000: ("base", .30, .05)}[kind]
    if kind != 125:                           # the second colour runs under the nose and along its edge
        grille(frame, [[(.82, Z(.800)), (.30, Z(.765)), (.30, Z(.715)), (.60, Z(.70))], [(.60, Z(.905)), (.42, Z(.925)), (.30, Z(.850)), (.33, Z(.835))]], skin, "base", .0005)
    grille(frame, [[(.50, Z(stripe[1] + .16)), (-.25, Z(stripe[1] - .045)), (-.25, Z(stripe[1] - .045 - stripe[2])), (.50, Z(stripe[1] + .16 - stripe[2]))]], skin, stripe[0], .0004)
    if kind == 125:
        digits(frame, skin, "125", .245, Z(.625), "base")
    else:
        digits(frame, skin, str(kind), .325, Z(.60 if kind == 600 else .495), "base" if kind == 600 else "white", H=.046, W=.030 if kind == 600 else .024, t=.008, gap=.008)
    # screen: a low bubble
    frame.loft([(y1 - .135, Z(.900), .060, .012, .01, 2, 2), (y1 - .20, Z(.925), .105, .045, .02, 2, 2), (y1 - .30, Z(.945), .118, .075, .02, 2, 2), (y1 - .40, Z(.955), .112, .100, .02, 2, 2), (y1 - .44, Z(.96), .104, .108, .02, 2, 2)], "screen", 36, 6, caps=(False, False))
    q.dash(frame, (0, y1 - .36, Z(.925)), (.110, .060))
    # mirrors on the nose, with the indicators
    m = Vector((.110, y1 - .225, Z(.905)))
    frame.tube([m, m + Vector((.080, .005, .045)), m + Vector((.145, -.005, .060))], [.009, .0075, .0075], "black", 10, 5, mirror=True)
    frame.loft([(m.y - .030, m.z + .070, .060, .032, .030, 2.6, 2.6, m.x + .185), (m.y - .015, m.z + .070, .070, .038, .036, 2.6, 2.6, m.x + .185), (m.y + .030, m.z + .066, .032, .016, .018, 2.2, 2.2, m.x + .175)], "paint", 28, 5, mirror=True)
    frame.loft([(m.y - .0312, m.z + .070, .054, .027, .026, 2.6, 2.6, m.x + .185), (m.y - .0305, m.z + .070, .056, .028, .027, 2.6, 2.6, m.x + .185)], "mirror", 28, 1, mirror=True)
    q.indicator(frame, (.150 * k, .30, Z(.60 if kind == 125 else .70)))
    if kind == 1000:                          # small wings
        for s in two:
            for h, r in ((.655, .085), (.590, .070)):
                rows = []
                for t in (0, .5, 1):
                    y, x = .385 - .05 * t, .215 + r * t
                    c0 = .085 - .025 * t
                    rows.append([(s * x, y + u * c0, h + .012 * t + v) for u, v in ((.5, -.004), (.2, .005), (-.2, .008), (-.5, .012), (-.2, .003), (.2, -.002))])
                frame.grid(rows, "base", sharp=50)
    # tank, seat, tail
    tank = frame.loft([(.290, .800 + dz, .080 * k, .050, .040, 2.6, 2.6), (.230, .825 + dz, .130 * k, .085, .080, 2.4, 2.8, 0, .15), (.130, .838 + dz, .158 * k, .108, .110, 2.3, 2.8, 0, .32), (.020, .828 + dz, .148 * k, .105, .110, 2.3, 2.8, 0, .38),
                       (-.080, .805 + dz, .105 * k, .085, .100, 2.5, 3, 0, .25), (-.145, .785 + dz, .085 * k, .050, .080, 2.6, 3, 0, .1), (-.175, .775 + dz, .070 * k, .018, .060, 2.6, 3)], "paint", 56, 9)
    grille(frame, [[(.20, .80 + dz), (-.10, .76 + dz), (-.12, .70 + dz), (.10, .71 + dz)]], tank, "base")
    frame.turn([(.030, 0), (.030, .004), (.026, .0065), (.0, .0065)], "satin", (0, .120, .9445 + dz), (0, .03, 1), 32)
    tail, end = twin_seat(frame, -.135, .785 + dz, {125: .035, 600: .050, 1000: .060}[kind], w=.108 * k + .01)
    grille(frame, [[(-.42, .80 + dz), (-.62, .895 + dz), (-.72, .93 + dz), (-.60, .87 + dz), (-.44, .775 + dz)]], tail, "base")
    tail_plate(frame, (0, -.955, .735), (0, end[0] + .03, end[1] - .01))
    frame_beams(frame, "alu" if kind != 1000 else "satin", pivot, .118 * k, .775)
    for s in two:
        frame.tube([(s * .095, -.08, .68), (s * .095, -.36, .775), (s * .060, -.66, .880)], .0115, "satin", 10, 5)
        foot(frame, s, (.155 * k, -.300, .420))
    frame.box((.16, .36, .14), (0, .05, .700), "black", .02)
    frame.box((.14, .34, .09), (0, -.27, .745 + dz), "black", .02)
    case = [(.200, .470), (.215, .310), (.150, .255), (.020, .235), (-.110, .260), (-.150, .350), (-.120, .470), (-.030, .525), (.080, .520)]
    frame.plate(case, -.125 * k, .25 * k, "engine", .014, seg=3)
    for s in two:
        frame.turn([(.056, 0), (.056, .012), (.048, .020), (.020, .020), (.018, .016), (.0, .016)], "cover", (s * .120 * k, -.095, .405), (s, 0, 0), 32)
    if kind == 125:
        # the chamber of the two-stroke shows under the engine, its silencer high on the right
        frame.tube([(.045, .10, .215), (.075, -.06, .215), (.118, -.20, .262), (.150, -.33, .360), (.165, -.42, .455), (.166, -.47, .510)], [.030, .046, .044, .032, .016, .013], "steel", 18, 9)
        q.muffler(frame, (.166, -.465, .505), (.178, -.740, .700), .034, 1, "alu", "satin")
    elif kind == 600:
        frame.tube([(.03, -.05, .215), (.085, -.18, .230), (.150, -.270, .290)], .028, "steel", 16, 7)
        q.muffler(frame, (.150, -.260, .285), (.185, -.580, .470), .055, .88, "satin", "steel")
    else:
        for s in two:                          # two short ones under the seat
            frame.tube([(s * .03, -.05, .230), (s * .070, -.20, .30), (s * .082, -.30, .52), (s * .060, -.42, .715)], .022, "steel", 14, 7)
            q.muffler(frame, (s * .060, -.40, .705), (s * .062, -.655, .815), .038, 1.1, "satin", "steel")
    q_shock(frame, (0, -.225, .44), (0, -.145, .70), spring="gold" if kind == 1000 else "accent")
    frame.turn([(.032, -.07), (.036, -.065), (.036, .065), (.032, .07)], "satin", f.head(.53), f.up, 24)
    q.swing_arm(arm, pivot, rear, .112 + .010 * (kind != 125), "alu" if kind != 1000 else "satin", braced=True, chain_x=-.077, rear_r=.084)
    q.caliper(arm, Vector(rear) + Vector((.067, 0, 0)), .110, 1.1, 1, length=.042)
    mudguard(arm, rear, rr + .022, c["w"][1] * .50, 25, 95, "base", .3)
    return [frame, fork, slider, arm, wf, wr]


def digits(p, skin, text, y, z, mat, H=.060, W=.040, t=.011, gap=.012):
    """Figures on both sides of a skin, leaning."""
    lean = .25
    bars = {"1": ("r",), "2": "a r1 m l0 d", "5": "a l1 m r0 d", "6": "a l m r0 d", "0": "a l r d", "3": "a r m d"}
    for side in (-1, 1):
        for i, ch in enumerate(text):
            # the first figure is in front on the left side, at the back on the right one
            at = y - i * (W + gap) if side < 0 else y - (len(text) - 1 - i) * (W + gap)
            what = bars[ch].split() if isinstance(bars[ch], str) else bars[ch]
            for b in what:
                if b in "amd":
                    z0 = {"a": H - t, "m": H / 2 - t / 2, "d": 0}[b]
                    r = (at, at - W, z0, z0 + t)
                else:
                    left = b[0] == "l"
                    front = left if side < 0 else not left
                    z0, z1 = {"": (0, H), "1": (H / 2, H), "0": (0, H / 2)}[b[1:]]
                    r = (at, at - t, z0, z1) if front else (at - W + t, at - W, z0, z1)
                a0, a1, z0, z1 = r
                s = lambda h: lean * (h - H / 2) * (1 if side < 0 else -1) * -1
                p.decal(skin, [[(a0 + s(z0), z + z0), (a1 + s(z0), z + z0), (a1 + s(z1), z + z1), (a0 + s(z1), z + z1)]], mat, side, .0011)


# ------------------------------------------------------------------------------------------------ motard
def motard():
    """A two-stroke 300 off-road bike on road wheels: tall, narrow, long springs, the chamber round the front of the engine."""
    wb = 1.465
    pivot = (0, -.110, .435)
    front, rear, f, frame, fork, slider, arm = start(wb, .297, .305, .455, .030, pivot, .78)
    wf = q.wheel("wheel_f", front, .297, .120, .089, "wire", .160, (-1,), rim_mat="rim", lip="rim")
    wr = q.wheel("wheel_r", rear, .305, .155, .110, "wire", .110, (1,), sprocket=.094, rim_mat="rim", lip="rim")
    half = .102
    q.fork_legs(fork, slider, f, half, .84, sleeve="gold")
    q.caliper(slider, Vector(front) + Vector((-.067, 0, 0)), .160, 2.5, -1, "satin", .066)
    for s in (-1, 1):                         # covers before the legs
        slider.plate([(front[1] + .030, front[2] - .02), (front[1] + .040, front[2] + .10), (front[1] - .060, front[2] + .30), (front[1] - .085, front[2] + .29), (front[1] + .005, front[2] + .08), (front[1] + .0, front[2] - .02)], s * (half + .012) - .020, .040, "base", .004)
    # high front mudguard under the yoke
    g = f(.575, .05)
    fork.loft([(g.y + .330, g.z - .045, .030, .006, .006, 2.4, 2.4), (g.y + .250, g.z - .015, .062, .010, .012, 2.4, 2.4), (g.y + .100, g.z + .005, .075, .012, .016, 2.4, 2.4), (g.y - .060, g.z + .0, .070, .012, .016, 2.4, 2.4), (g.y - .200, g.z - .075, .048, .008, .010, 2.4, 2.4)], "paint", 32, 7)
    # mask with one lamp
    m = f(.745, .070)
    mask = fork.loft([(m.y + .062, m.z - .008, .066, .050, .066, 3.4, 2.2), (m.y + .046, m.z - .002, .088, .078, .092, 3.2, 2.2), (m.y + .010, m.z + .006, .108, .096, .108, 3.2, 2.2), (m.y - .020, m.z + .012, .116, .098, .110, 3.2, 2.3)], "paint", 44, 6)
    fork.loft([(m.y + .0625, m.z - .018, .044, .036, .040, 2.8, 2.6), (m.y + .070, m.z - .018, .040, .032, .036, 2.8, 2.6)], "gap", 32, 1)
    fork.loft([(m.y + .070, m.z - .018, .036, .028, .010, 2.8, 2.6), (m.y + .076, m.z - .018, .030, .022, .006, 2.8, 2.6)], "lamp_front", 32, 1)
    fork.loft([(m.y + .070, m.z - .032, .030, .004, .018, 2.8, 2.6), (m.y + .077, m.z - .032, .024, .003, .012, 2.8, 2.6)], "chrome", 32, 1)
    q.indicator(fork, m + Vector((.085, -.02, -.07)))
    clamp = f(.865, -.005)
    for s in (-1, 1):
        fork.box((.028, .040, .060), clamp + Vector((s * .048, 0, .015)), "satin", .006, seg=3)
    top = clamp + Vector((0, 0, .050))
    q.bars(fork, [top, top + Vector((.090, 0, .002)), top + Vector((.170, -.010, .052)), top + Vector((.250, -.035, .068)), top + Vector((.400, -.085, .066))], r=.014, mirrors="stalk", mat="alu")
    fork.rod(top + Vector((-.165, -.010, .050)), top + Vector((.165, -.010, .050)), .007, "satin", 10)
    fork.box((.150, .045, .045), top + Vector((0, -.010, .052)), "paint", .016, seg=4)
    q.dash(fork, top + Vector((0, .060, .030)), (.070, .040))
    for s in (-1, 1):                         # hand guards
        e = top + Vector((s * .385, -.075, .066))
        fork.grid([[e + Vector((s * (.030 - a * .165), .060 + .035 * math.sin(math.pi * a), h)) for a in [i / 10 for i in range(11)]] + [e + Vector((s * (.026 - a * .158), .055 + .035 * math.sin(math.pi * a), h)) for a in [1 - i / 10 for i in range(11)]] for h in (-.030, -.012, .012, .030)], "base", sharp=40)
    # small tank and a long flat seat
    frame.loft([(.300, .875, .050, .040, .050, 2.6, 2.6), (.230, .880, .100, .065, .090, 2.5, 2.6, 0, .2), (.120, .880, .108, .068, .110, 2.5, 2.6, 0, .25), (.010, .875, .082, .052, .090, 2.6, 2.8, 0, .2), (-.060, .870, .066, .030, .060, 2.6, 3)], "paint", 48, 8)
    frame.turn([(.032, 0), (.032, .014), (.028, .018), (.0, .018)], "black", (0, .165, .945), (0, .05, 1), 28)
    frame.loft([(.120, .930, .050, .018, .030, 2.8, 3), (.040, .920, .072, .016, .045, 2.8, 3), (-.120, .905, .084, .012, .045, 3, 3), (-.320, .905, .100, .012, .045, 3, 3), (-.540, .920, .090, .012, .040, 3, 3), (-.680, .930, .050, .006, .020, 2.6, 3)], "seat", 40, 7)
    for s in (-1, 1):
        scoop = [(.375, .840), (.330, .905), (.160, .890), (.030, .800), (.120, .720), (.215, .640), (.290, .560), (.330, .690)]
        frame.plate([(y, z, s * (.155 if y > .15 else .118) - s * .008) for y, z in scoop], 0, s * .016, "paint", .006, seg=3)
        frame.plate([(y, z, s * (.157 if y > .15 else .120) + s * .008) for y, z in ((.335, .800), (.315, .865), (.200, .850), (.170, .790), (.235, .720), (.300, .690))], 0, s * .003, "base", .001)
        frame.plate([(-.070, .860), (-.370, .865), (-.500, .890), (-.440, .790), (-.300, .690), (-.170, .650), (-.100, .740)], s * .110 - .007, .014, "paint", .005, seg=3)
        frame.plate([(-.150, .820), (-.390, .825), (-.310, .730), (-.190, .690)], s * .1185 - .001, .003, "base", .001)
        frame.tube([(s * .035, .360, .88), (s * .085, .20, .80), (s * .095, .0, .760), (s * .100, -.08, .69), (s * .100, -.11, .52), (s * .100, -.12, .40)], .018, "base", 12, 8)
        frame.tube([(s * .030, .340, .80), (s * .040, .28, .56), (s * .055, .24, .36), (s * .070, .12, .255), (s * .080, -.06, .262), (s * .095, -.12, .38)], .015, "base", 12, 8)
        frame.tube([(s * .090, -.08, .72), (s * .085, -.36, .850), (s * .060, -.60, .895)], .011, "satin", 10, 5)
        frame.tube([(s * .095, -.12, .52), (s * .085, -.32, .70), (s * .070, -.50, .870)], .011, "satin", 10, 5)
        foot(frame, s, (.145, -.150, .375))
        for z in (.0, .0):
            frame.box((.100, .030, .230), (s * .088, .300 - .02, .650), "radiator", .005, Matrix.Rotation(-.18, 3, "X"))
        for k in range(8):
            frame.box((.098, .004, .005), (s * .088, .300 - .002 - (k - 4) * .005, .560 + k * .026), "black", .001, Matrix.Rotation(.5, 3, "X"), seg=1)
    # rear mudguard, lamp, plate
    frame.loft([(-.560, .890, .085, .010, .020, 2.6, 2.6), (-.720, .915, .075, .010, .016, 2.6, 2.6), (-.880, .945, .050, .008, .010, 2.6, 2.6), (-.920, .952, .030, .004, .006, 2.4, 2.4)], "paint", 32, 6)
    frame.box((.070, .014, .024), (0, -.905, .938), "lamp_rear", .005, seg=3)
    tail_plate(frame, (0, -.960, .760), (0, -.840, .932))
    frame.turn([(.030, -.06), (.034, -.055), (.034, .055), (.030, .06)], "satin", f.head(.755), f.up, 24)
    # engine: slim crankcase, one plain cylinder, the chamber
    case = [(.145, .430), (.180, .370), (.160, .295), (.060, .255), (-.060, .262), (-.110, .330), (-.100, .440), (-.030, .490), (.060, .495)]
    frame.plate(case, -.075, .150, "cover", .014, seg=3)
    a, up, fw, turn = q.finned_cylinder(frame, (0, .060, .480), .10, .054, .115, 0, "cover")
    frame.box((.120, .120, .030), a + up * .130, "engine", .010, turn, seg=3)
    frame.turn([(.020, 0), (.020, .018), (.010, .020), (.010, .045), (.006, .046)], "alu", a + up * .142, up, 16)
    for s, c_, r, d in ((1, (.030, .365), .072, .034), (-1, (.085, .350), .062, .030), (-1, (-.070, .405), .046, .018)):
        at = Vector((s * .074, *c_))
        frame.turn([(r * 1.1, 0), (r * 1.1, d * .55), (r * .98, d * .86), (r * .86, d), (r * .5, d), (r * .46, d * .9), (.0, d * .9)], "engine", at, (s, 0, 0), 40, sharp=26)
        for k in range(6):
            t = k * math.tau / 6 + .2
            frame.bolt(at + Vector((s * d * .5, math.cos(t) * r * 1.12, math.sin(t) * r * 1.12)), .006, side=s)
    frame.tube([(.0, .120, .560), (.0, .185, .540), (.015, .255, .470), (.060, .285, .385), (.110, .235, .330), (.135, .130, .345), (.138, .030, .430), (.132, -.060, .560), (.118, -.160, .660), (.112, -.260, .720), (.112, -.315, .745)],
               [.024, .026, .034, .046, .056, .058, .054, .042, .026, .017, .014], "steel", 20, 9)
    q.muffler(frame, (.112, -.305, .742), (.118, -.620, .845), .036, 1, "alu", "satin")
    frame.tube([(-.01, -.01, .570), (-.01, -.09, .590), (-.01, -.16, .620)], .024, "rubber", 16, 5)
    frame.box((.13, .22, .15), (0, -.25, .745), "black", .03)
    q_shock(frame, (0, -.190, .46), (0, -.110, .76), spring="paint")
    frame.tube([(-.110, -.05, .285), (-.140, -.17, .300), (-.150, -.34, .340)], .009, "alu", 10, 5)
    q.swing_arm(arm, pivot, rear, .100, "alu", braced=False, guard=True, chain_x=-.074, rear_r=.094)
    q.caliper(arm, Vector(rear) + Vector((.067, 0, 0)), .110, 1.1, 1, length=.040)
    return [frame, fork, slider, arm, wf, wr]
