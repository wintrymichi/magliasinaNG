"""Fuoristrada: an open buggy of steel tubes on big mud tyres, with arms and dampers that move. Ours: no maker's shape.

Unlike the other cars it has no closed skin: tubes, a few sheets and solids. What the suspension moves are `links`:
parts that hang between two points, which car/car_body.gd turns and stretches as the wheels go up and down.
"""
import numpy as np

import carlib as c
import kit
from carlib import Mesh, poly, smax, smin, smooth, unit

NAME = "fuoristrada"
AXLE, TRACK, R_TYRE = 1.42, .92, .49          # car_spec.gd has the same: half the wheelbase, half the track, the radius
HUB = np.array([TRACK, R_TYRE, 0])
MAIN, THIN = .0225, .0165


# --- tools ---------------------------------------------------------------------------------------------------------


def bent(pts, r=.09, n=5):
    """A tube's path: straight pieces with bends of about radius r."""
    p = np.array(pts, float)
    out = [p[0]]
    for a, b, d in zip(p[:-2], p[1:-1], p[2:]):
        u, v = unit(a - b), unit(d - b)
        half = np.arccos(np.clip(u @ v, -1, 1)) / 2
        cut = min(r / np.tan(half), .45 * np.linalg.norm(a - b), .45 * np.linalg.norm(d - b)) if half < 1.5 else 0
        if cut < 1e-3:
            out.append(b)
            continue
        for t in np.linspace(0, 1, n):
            out.append((1 - t) ** 2 * (b + u * cut) + 2 * t * (1 - t) * b + t * t * (b + v * cut))
    return np.array(out + [p[-1]])


def both(pts, over=True):
    """The path of a tube that crosses the middle: the points of the right side, and back on the left."""
    p = np.array(pts, float)
    q = p[::-1] * np.array([-1.0, 1, 1])
    return np.concatenate([p, q[1:] if p[-1][0] == 0 else q])


def frame_of(a, b, ref=(0, 0, 1.0)):
    """Axes of a link: x from a to b, z near ref. car_body.gd makes the same."""
    x = unit(np.asarray(b, float) - np.asarray(a, float))
    z = np.asarray(ref, float)
    z = unit(z - x * (x @ z))
    return np.stack([x, np.cross(z, x), z], 1)


def sheet(mesh, mat, f, lo, hi, inside, thick=.008, back="black", h=.022, turn=5.0, edge="black"):
    """A piece of sheet on the surface f = 0 where inside(P) < 0, with its edge and its back."""
    s = c.Shell(f, lo, hi, h, "x", False)
    s.cut("m", inside)
    P, T = s.part("m")
    P, T = c.reduce(P, T, f, turn, .16)
    c.panel(mesh, mat, P, T, f, gap=0, soft=.0025, depth=thick, floor=0, dark=edge)
    N = unit(c.gradient(f, P))
    mesh.add(back, P - N * thick, -N, T[:, ::-1])


def letters(text, height, bold=.035, slant=.0, wide=1.0):
    """Flat letters as triangles: (points (x, y) with the middle at 0, triangles). Blender's own font."""
    import bpy
    cu = bpy.data.curves.new("t", "FONT")
    cu.body, cu.size, cu.offset, cu.shear, cu.resolution_u = text, 1.0, bold, slant, 3
    cu.space_character = 1.12
    o = bpy.data.objects.new("t", cu)
    bpy.context.scene.collection.objects.link(o)
    bpy.context.view_layer.update()
    me = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    me.calc_loop_triangles()
    P = np.array([v.co[:2] for v in me.vertices])
    T = np.array([t.vertices[:] for t in me.loop_triangles])
    bpy.data.objects.remove(o)
    bpy.data.curves.remove(cu)
    P = (P - (P.min(0) + P.max(0)) / 2) / np.ptp(P[:, 1]) * height * np.array([wide, 1])
    return P, T


def decal(mesh, mat, P2, T, place, normal):
    P = place(P2)
    N = np.broadcast_to(np.asarray(normal, float), P.shape) if not callable(normal) else normal(P2)
    mesh.add(mat, P, N, c.orient(P, N, T))


def between(mesh, mat, a, b, r, n=14, prof=None):
    """A turned part that goes from a to b; prof: [(share of the way, radius)]."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    L = np.linalg.norm(b - a)
    m = Mesh()
    c.lathe(mat, [(0, 0), (0, r), (L, r), (L, 0)] if prof is None else [(t * L, q) for t, q in prof], n, m, 40)
    ref = (0, 0, 1.0) if abs(unit(b - a)[2]) < .9 else (0, 1.0, 0)
    mesh.merge(m, frame_of(a, b, ref), a)


# --- the wheel -----------------------------------------------------------------------------------------------------


def wheel():
    """A mud tyre with real lugs on a rim with a ring of bolts."""
    w, r0, rim = .168, R_TYRE - .021, .232
    m = Mesh()
    side = [(-w * .74, rim - .012), (-w * .84, rim + .008), (-w * .955, rim + .040), (-w, rim + .100), (-w * .995, rim + .150),
            (-w * .955, r0 - .040), (-w * .88, r0 - .014), (-w * .74, r0 - .002)]
    c.lathe("tyre", side, 40, m, 50)
    c.lathe("tyre", [(-x, q) for x, q in side[::-1]], 40, m, 50)
    c.lathe("tyre", [(-w * .74, r0 - .002), (-w * .3, r0 + .001), (w * .3, r0 + .001), (w * .74, r0 - .002)], 40, m, 40)
    n = 17
    pitch = 2 * np.pi / n

    def lug(x, r, a, half, skew=0.0, tilt=0.0):
        R = c.rot(np.degrees(a))
        c.slab("tyre", R @ np.array([x, r, 0]), half, .004, R @ c.rot(0, skew, 0) @ c.rot(0, 0, tilt), m, 1)
    for i in range(n):
        for s in (-1, 1):
            a = (i + (.5 if s > 0 else 0)) * pitch
            lug(s * .040, r0 + .006, a, (.036, .015, .041), s * 24)
            lug(s * .012, r0 + .006, a + .46 * pitch, (.030, .015, .020), -s * 14)
            lug(s * .116, r0 + .004, a + .10 * pitch, (.043, .0155, .034), s * 9, -s * 6)
            lug(s * .110, r0 + .004, a + .58 * pitch, (.030, .0150, .024), s * 4, -s * 6)
            # the shoulder's teeth, which bite in a rut
            lug(s * (w - .0045), r0 - .030, a + .10 * pitch, (.012, .030, .026), 0, s * 7)
            lug(s * (w - .0035), r0 - .020, a + .58 * pitch, (.010, .020, .018), 0, s * 9)
    # raised letters on the outer wall
    wall = np.array([(q, -x) for x, q in side])
    for text, at in (("MORENA", 90), ("RAMPIT 40", 270)):
        P2, T = letters(text, .040, .03, wide=1.18)

        def place(p, at=at):
            r = rim + .104 + p[:, 1]
            a = np.radians(at) + p[:, 0] / (rim + .104)               # read from outside, the top of the letters outwards
            return np.stack([np.interp(r, wall[:, 0], wall[:, 1]) + .0022, r * np.sin(a), r * np.cos(a)], 1)
        decal(m, "letter", P2, T, place, (1.0, 0, 0))
    # the rim: a dish with ten round windows, a bolted ring outside
    dish = lambda q: .050 + .22 * np.maximum(q - .07, 0) - .35 * np.maximum(q - .07, 0) ** 2 + .016 * smooth(.085, .055, q)

    def metal(rad, a):
        d = (a + np.pi / 10) % (2 * np.pi / 10) - np.pi / 10
        return .0255 - np.sqrt(np.maximum(rad ** 2 + .152 ** 2 - 2 * rad * .152 * np.cos(d), 0))
    m.merge(kit.rim(metal, dish, width=.27, r=rim - .006, face="rim_dark", barrel="rim_dark", lip="rim_dark", hub=.070, bolts=6, thick=.022))
    x = .135
    c.lathe("accent2", [(x - .012, rim - .030), (x + .006, rim - .028), (x + .010, rim - .022), (x + .010, rim + .002), (x + .004, rim + .008), (x - .014, rim + .008)][::-1], 48, m, 30)
    for i in range(20):
        a = i * np.pi / 10
        b = Mesh()
        c.lathe("alu", [(x + .008, .0075), (x + .015, .0070), (x + .016, 0)][::-1], 6, b, 20)
        m.merge(b, at=(0, np.cos(a) * (rim - .010), np.sin(a) * (rim - .010)))
    return m


# --- what moves ----------------------------------------------------------------------------------------------------


class Links:
    """Parts between a and b (right side, at rest, in the car's axes). wa, wb: how much of the wheel's way up and down the
    end goes along; turn: the end b sits on the upright and steers with it. keep: "" stretch, "a" or "b": stays whole there."""

    def __init__(self):
        self.all = []

    def add(self, name, rear, a, b, wa=0.0, wb=1.0, ref=(0, 0, 1.0), keep="", turn=False, mesh=None, body=None):
        a, b = np.asarray(a, float), np.asarray(b, float)
        M = frame_of(a, b, ref)
        m = Mesh()
        if body:                                   # drawn in the car's axes
            m.merge(body, M.T, -M.T @ a)
        if mesh:                                   # drawn along x from a
            m.merge(mesh)
        self.all.append(dict(name=name, mesh=m, at=a, M=M, data=dict(
            rear=int(rear), a=a.tolist(), b=b.tolist(), wa=float(wa), wb=float(wb), ref=list(map(float, ref)), keep=keep, turn=int(turn))))

    def damper(self, name, rear, a, b, wb, r=.034, ref=(0, 0, 1.0), turns=11, tank=(0, -1)):
        """A coil-over: body and its tank at a, rod at b, the spring over both."""
        L = float(np.linalg.norm(np.asarray(b, float) - np.asarray(a, float)))
        can, rod, coil = Mesh(), Mesh(), Mesh()
        eye = Mesh()
        c.lathe("alu", [(-.022, 0), (-.022, .020), (.022, .020), (.022, 0)], 14, eye, 30)
        can.merge(eye, c.rot(0, 90, 0))
        c.lathe("alu", [(.012, .014), (.030, r * .80), (.048, r), (.056, r * 1.55), (.066, r * 1.62), (.072, r * 1.55), (.074, r)], 20, can, 30)
        c.lathe("black", [(.060, r), (L * .52, r), (L * .52 + .006, r * .9), (L * .525, .013)], 20, can, 30)
        for k in range(4):
            x = .080 + .013 * k
            c.lathe("alu", [(x, r), (x, r + .005), (x + .007, r + .005), (x + .007, r)], 20, can, 30)
        ty, tz = np.array(tank, float) * (r * 1.62 + .030)
        t = Mesh()
        c.lathe("alu", [(.02, 0), (.02, .024), (.032, .029), (.255, .029), (.262, .026)], 18, t, 30)
        c.lathe("accent2", [(.262, .026), (.290, .027), (.296, .022), (.296, 0)], 18, t, 30)
        can.merge(t, at=(0, ty, tz))
        for x in (.09, .20):
            c.slab("alu", (x, ty * .55, tz * .55), (.008, max(abs(ty) * .55, .012), max(abs(tz) * .55, .012)), .003, None, can, 1)
        c.tube("rubber", c.loop([(.03, 0, 0), (.0, ty * .5, tz * .5), (.025, ty, tz)], 4, False), .007, 6, can)
        c.lathe("chrome", [(L * .22, 0), (L * .22, .0115), (L - .05, .0115)], 12, rod, 30)
        c.lathe("alu", [(L - .088, .0115), (L - .086, r * 1.55), (L - .074, r * 1.62), (L - .066, r * 1.5), (L - .050, .020), (L - .012, .016)], 20, rod, 30)
        rod.merge(eye, c.rot(0, 90, 0), (L, 0, 0))
        t = np.linspace(0, 1, turns * 11 + 1)
        ang = t * turns * 2 * np.pi
        rr = r * 1.34
        x = .070 + (L - .090 - .070) * (t + .035 * np.sin(2 * np.pi * np.clip(t, 0, 1)) * 0)
        c.tube("spring", np.stack([x, rr * np.cos(ang), rr * np.sin(ang)], 1), .0082, 7, coil)
        self.add(name + "_can", rear, a, b, 0, wb, ref, "a", mesh=can)
        self.add(name + "_rod", rear, a, b, 0, wb, ref, "b", mesh=rod)
        self.add(name + "_coil", rear, a, b, 0, wb, ref, "", mesh=coil)


def suspension():
    K = Links()
    zf, zr = -AXLE, AXLE
    at = lambda x, y, z: np.array([x, y, z], float)
    gaiter = lambda m, a, b: between(m, "rubber", a, b, .04, 14, [(0, .020), (.02, .046), (.18, .046), (.24, .032), (.38, .036), (.46, .026), (.60, .030), (.70, .022), (1, .018)])
    # --- front: two arms one over the other, the damper on the lower one
    a, b = at(.27, .500, zf), at(.752, .365, zf)
    m = Mesh()
    for s in (-1, 1):
        p = a + (0, 0, s * .215)
        c.tube("arm", bent([p, a + (b - a) * .50 + (0, .004, s * .125), b + (0, 0, s * .018)], .2), .0215, 10, m)
        between(m, "alu", p + (0, 0, -.030), p + (0, 0, .030), .026)
    q = a + (b - a) * .70
    between(m, "arm", q + (0, 0, -.085), q + (0, 0, .085), .016)
    kitp = [(x, z) for x, z in ((.45, .135), (.62, .090), (.62, -.090), (.45, -.135))]
    c.slab("arm", a + (b - a) * .62, (.060, .004, .090), .003, frame_of(a, b) @ np.eye(3), m, 1)
    for s in (-1, 1):
        c.slab("arm", q + (0, .030, s * .033), (.024, .030, .005), .003, None, m, 1)
    K.add("arm_low", 0, a, b, body=m, turn=True)
    a, b = at(.30, .745, zf), at(.752, .625, zf)
    m = Mesh()
    for s in (-1, 1):
        p = a + (0, 0, s * .150)
        c.tube("arm", bent([p, a + (b - a) * .55 + (0, 0, s * .110), b + (0, 0, s * .014)], .18), .0165, 10, m)
        between(m, "alu", p + (0, 0, -.026), p + (0, 0, .026), .022)
    K.add("arm_up", 0, a, b, body=m, turn=True)
    lo, t = at(.27, .500, zf) + .70 * (at(.752, .365, zf) - at(.27, .500, zf)) + (0, .050, 0), .70
    K.damper("damper_f", 0, at(.455, 1.215, zf + .05), lo, t, .031, tank=(-.35, .94))
    a, b = at(.16, .565, zf + .02), HUB + (-.10, 0, zf)
    m = Mesh()
    gaiter(m, a, b)
    K.add("shaft_f", 0, a, b, body=m)
    a, b = at(.20, .585, zf - .185), HUB + (-.165, .035, zf - .150)
    m = Mesh()
    between(m, "alu", a, b, .012, 12, [(0, .010), (.02, .010), (.05, .0135), (.9, .0135), (.94, .009), (1, .009)])
    between(m, "rubber", a, b, .03, 14, [(0, .030), (.06, .030), (.10, .022), (.16, .028), (.20, .020), (.26, .024), (.30, .014)])
    K.add("tie", 0, a, b, turn=True, body=m)
    # --- rear: a trailing arm, two rods to the side, the damper on the arm
    a, b = at(.600, .535, .590), at(.700, .470, zr)
    m = Mesh()

    def arm(P):
        q = (P - a) @ frame_of(a, b, (1.0, 0, 0))
        L = np.linalg.norm(b - a)
        u = np.clip(q[:, 0] / L, 0, 1)
        hi = .034 + .050 * smooth(0, .55, u) + .030 * smooth(.6, 1, u)
        f = smax(np.abs(q[:, 1]) - hi, np.abs(q[:, 2]) - .026, .012)
        f = smax(f, np.maximum(-.03 - q[:, 0], q[:, 0] - L - .05), .02)
        for u0, r in ((.34, .024), (.50, .030), (.86, .030)):
            f = smax(f, r - np.hypot(q[:, 0] - u0 * L, q[:, 1]), .004)
        return f
    c.solid("arm", arm, (.54, .33, .53), (.77, .66, 1.50), .0125, m, turn=14)
    between(m, "alu", a + (-.040, 0, 0), a + (.040, 0, 0), .034)
    between(m, "alu", (.622, .600, 1.185), (.692, .600, 1.185), .013)
    for s in (-.027, .027):
        c.slab("arm", (.657 + s, .588, 1.185), (.004, .032, .030), .003, None, m, 1)
    K.add("trail", 1, a, b, ref=(1.0, 0, 0), body=m)
    up = (1.185 - .59) / (AXLE - .59)
    K.damper("damper_r", 1, at(.590, 1.455, .965), at(.657, .604, 1.185), up, .037, ref=(1.0, 0, 0), turns=14, tank=(.94, -.35))
    for name, y0, y1, dz in (("rod_low", .470, .385, .085), ("rod_up", .700, .600, .060)):
        a, b = at(.185, y0, zr + dz), at(.690, y1, zr + dz)
        m = Mesh()
        between(m, "arm", a, b, .015, 12, [(0, .010), (.04, .010), (.07, .0165), (.93, .0165), (.96, .010), (1, .010)])
        for p in (a, b):
            between(m, "alu", p + (0, 0, -.018), p + (0, 0, .018), .021)
        K.add(name, 1, a, b, body=m)
    a, b = at(.16, .585, zr - .02), HUB + (-.10, 0, zr)
    m = Mesh()
    gaiter(m, a, b)
    K.add("shaft_r", 1, a, b, body=m)
    return K.all


# --- the body ------------------------------------------------------------------------------------------------------


# nodes of the frame, right side
N0, N1, N2 = (.33, .515, -1.78), (.40, .470, -.93), (.625, .470, -.62)
N3, N4, N5 = (.665, .470, .56), (.44, .500, .98), (.37, .600, 1.78)
T0, T1, T2 = (.30, .850, -1.74), (.385, 1.000, -.95), (.655, 1.070, -.58)
T3, T4, T5 = (.690, 1.070, .54), (.47, 1.130, .99), (.36, 1.020, 1.76)
U1, U2, U4 = (.545, 1.680, -.24), (.565, 1.735, .47), (.500, 1.475, 1.02)
SHOCK = (.470, 1.235, -1.37)


def tubes(m):
    bar = lambda pts, r=MAIN, k=.09, n=10: c.tube("frame", bent(pts, k), r, n, m)
    for s in (1, -1):
        w = lambda *ps: [np.array(p, float) * (s, 1, 1) for p in ps]
        bar(w(T0, N0, N1, N2, N3, N4, N5, T5), k=.11)                       # lower rail, up at both ends
        bar(w(T0, T1, T2, T3, T4, T5), k=.12)                               # belt
        bar(w(T1, U1, U2, U4, T5), k=.14)                                   # screen pillar, roof, down to the tail
        bar(w(N3, T3, U2), k=.10)                                           # main hoop's leg
        bar(w(N2, T2, U1), THIN, .10)
        bar(w(N1, T1), THIN)
        bar(w(N4, T4, U4), THIN, .06)
        bar(w(T1, SHOCK, T0), MAIN * .95, .10)                              # the front dampers' hoop
        bar(w(SHOCK, (.385, .492, -1.37)), THIN)
        bar(w(T0, (.368, .490, -1.34), T1), THIN, .03)
        bar(w(N2, (.672, 1.070, .02), N3), THIN, .05)                       # behind the door
        bar(w(T3, N4, T5, (.455, 1.13, .99)), THIN, .03)
        bar(w(U2, T4), THIN)
        bar(w((.672, 1.072, .02), (.555, 1.708, .12)), THIN)
        for p in (U1, U2, T3, T1, U4):                                      # gussets where tubes meet
            c.slab("frame", np.array(p) * (s, 1, 1), (.006, .034, .034), .003, None, m, 1)
    over = lambda p, r=MAIN, lift=0.0: bar([np.array(p), np.array([-p[0], p[1] + lift, p[2]])], r)
    for p in (U1, U2, T1, SHOCK, U4, T5, (.307, .800, -1.748), N3, N1, T3, N4, N5):
        over(p, MAIN if p in (U1, U2) else THIN)
    flip = lambda p: np.array(p) * (-1, 1, 1)
    bar([U2, flip(T3)], THIN)                                               # the cross in the main hoop
    bar([flip(U2), T3], THIN)
    bar([U4, flip(T5)], THIN)
    bar([flip(U4), T5], THIN)
    bar([U1, (0, 1.728, .47), flip(U1)], THIN, .03)


def front(parts):
    """Nose, lamps, bull bar, skid plate, winch, axle drive."""
    B, H, F, L = parts["body"], parts["bonnet"], parts["bumper_front"], parts["headlight_r"]
    top = lambda x, z: .885 + .190 * (z + 1.72) - .16 * x ** 2 - 1.5 * np.maximum(-1.66 - z, 0) ** 2 + .020 * smooth(.20, .14, np.abs(x)) * smooth(-1.70, -1.45, z)
    f = lambda P: (P[:, 1] - top(P[:, 0], P[:, 2])) * .97
    line = poly([(-.27, -1.83), (.27, -1.83), (.325, -1.74), (.415, -.945), (-.415, -.945), (-.325, -1.74)], .03)

    def inside(P):
        x, z = P[:, 0], P[:, 2]
        g = line(x, z)
        for zc in (-1.36, -1.31, -1.26, -1.21, -1.16, -1.11):                            # slots that let the heat out
            g = np.maximum(g, -poly([(.205, zc - .012), (.325, zc - .012), (.325, zc + .012), (.205, zc + .012)], .010)(np.abs(x), z))
        return g
    sheet(H, "paint", f, (-.46, .70, -1.88), (.46, 1.10, -.90), inside, h=.011)
    for s in (-1, 1):                                                       # two stripes and the fasteners
        x, z = np.meshgrid(np.array([.030, .060]) * s, np.linspace(-1.80, -.955, 24))
        P = np.column_stack([x.ravel(), top(x, z).ravel() + .0022, z.ravel()])
        i = np.arange(23) * 2
        T = np.concatenate([np.stack([i, i + 1, i + 2], 1), np.stack([i + 1, i + 3, i + 2], 1)])
        N = unit(c.gradient(f, P))
        H.add("accent2", P, N, c.orient(P, N, T))
        for z in (-1.70, -.985):
            x = s * (.285 if z < -1.2 else .375)
            p = Mesh()
            c.lathe("alu", [(0, .017), (.005, .016), (.008, 0)], 14, p, 30)
            H.merge(p, c.rot(0, 0, 90), (x, top(np.array(x), np.array(z)) - .0005, z))
    # lamps: two round ones a side, in a black holder
    for x, y, r in ((.245, .765, .062), (.110, .765, .050)):
        k = Mesh()
        c.lathe("black", [(-.070, 0), (-.066, r * .55), (-.030, r * .98), (.014, r * 1.10), (.020, r * 1.06), (.014, r * .96)], 28, k, 50)
        c.lathe("dish", [(.012, r * .96), (-.010, r * .80), (-.026, r * .48), (-.030, r * .30)], 26, k, 80)
        c.lathe("lamp_front", [(.0145, r * 1.00), (.0165, r * .95), (.0145, r * .88)], 28, k, 60)
        c.lathe("beam", [(-.030, r * .32), (-.006, r * .28), (.002, r * .14), (.003, 0)], 16, k, 80)
        c.lathe("lens", [(.012, r * .98), (.018, r * .6), (.020, 0)], 26, k, 80)
        L.merge(k, np.array([[0, 0, 1.0], [0, 1, 0], [-1, 0, 0]]), (x, y, -1.80))
    c.slab("black", (.178, .765, -1.752), (.138, .072, .012), .006, None, L)
    # bull bar, hooks, skid plate
    bar = lambda pts, r=MAIN, k=.08: c.tube("frame", bent(pts, k), r, 10, F)
    bar(both([(.315, .530, -1.79), (.325, .585, -1.955), (.270, .700, -1.975)]), k=.07)
    bar(both([(.30, .845, -1.755), (.245, .850, -1.930), (.225, .700, -1.975), (.215, .545, -1.945)]), THIN, .07)
    bar(both([(.325, .585, -1.955)]), THIN)
    for s in (-1, 1):
        hook = np.array([(s * .17, .585, -1.968 - .028 * np.cos(t), ) for t in np.linspace(0, 2 * np.pi, 13)[:-1]])
        hook[:, 1] += .034 * np.sin(np.linspace(0, 2 * np.pi, 13)[:-1])
        c.tube("accent2", hook, .0095, 7, F, closed=True)
    sk = lambda P: (P[:, 1] - (.470 + .62 * np.maximum(-1.62 - P[:, 2], 0) + 1.1 * np.maximum(-1.62 - P[:, 2], 0) ** 2)) * .80
    sheet(F, "skid", sk, (-.34, .40, -2.00), (.34, .86, -1.02),
          lambda P: np.maximum(np.maximum(np.abs(P[:, 0]) - .285, P[:, 2] + 1.06), np.maximum(-1.945 - P[:, 2], .026 - np.hypot(np.abs(P[:, 0]) - .15, (P[:, 2] + 1.72)))), .006, "alu", .022)
    kit.plate(F, lambda P: -(P[:, 2] + 1.985), (0, .640, -1.985))
    # winch behind the bar, the drive between the wheels, radiator of the gearbox
    between(B, "rim_dark", (-.13, .690, -1.855), (.13, .690, -1.855), .046, 18)
    c.tube("alu", np.stack([np.linspace(-.115, .115, 15 * 8 + 1), .690 + .050 * np.sin(np.linspace(0, 30 * np.pi, 121)), -1.855 + .050 * np.cos(np.linspace(0, 30 * np.pi, 121))], 1), .0052, 5, B)
    for s in (-1, 1):
        c.slab("black", (s * .175, .690, -1.855), (.045, .062, .062), .014, None, B)
    drive(B, -AXLE, .565, 1)
    c.slab("alu", (0, .735, -1.20), (.215, .012, .19), .005, None, B, 1)
    for x in np.linspace(-.19, .19, 14):
        c.slab("black", (x, .755, -1.20), (.0035, .018, .175), .001, None, B, 1)


def drive(m, z, y, way):
    """An axle's gear housing with its flanges, and the shaft to the gearbox."""
    f = lambda P: smin(c.ball(P, (0, y, z), (.118, .125, .130)), c.rod(P, (-.155, y, z), (.155, y, z), .060), .03)
    c.solid("cast", f, (-.18, y - .14, z - .15), (.18, y + .14, z + .15), .014, m, turn=15)
    for i in range(10):
        a = i * np.pi / 5
        b = Mesh()
        c.lathe("alu", [(0, .008), (.008, .0075), (.009, 0)], 6, b, 20)
        m.merge(b, frame_of((0, 0, 0), (0, 0, -way), (0, 1.0, 0)), (.088 * np.cos(a), y + .090 * np.sin(a), z - way * .083))
    between(m, "alu", (0, y, z + way * .10), (0, .560, way * -.62), .027, 14)


def roof(parts):
    """The sheet over the cabin with the lamp bar; goes off as a whole."""
    S = parts["spoiler"]
    top = lambda x, z: 1.722 + .060 * smooth(-.24, .35, z) * 1.0 - .055 * x ** 2
    f = lambda P: (P[:, 1] - top(P[:, 0], P[:, 2])) * .99
    line = poly([(-.50, -.30), (.50, -.30), (.545, -.22), (.560, .47), (-.560, .47), (-.545, -.22)], .03)
    sheet(S, "paint", f, (-.62, 1.64, -.36), (.62, 1.84, .54), lambda P: line(P[:, 0], P[:, 2]), h=.022)
    P2, T = letters("47", .34, .05, .18, 1.25)
    decal(S, "letter", P2, T, lambda p: np.column_stack([-p[:, 0] * 1.0, top(p[:, 0], .13 + p[:, 1]) + .0025, .13 + p[:, 1]]) * (1, 1, 1), (0, 1.0, 0))
    # the bar: one housing, fourteen mirrors
    y, z = 1.800, -.335
    c.slab("black", (0, y, z + .030), (.500, .040, .030), .010, None, S)
    for i in range(6):
        c.slab("black", (0, y - .034 + .0136 * i, z + .066), (.490, .0028, .012), .001, None, S, 1)
    for i in range(14):
        x = -.452 + .0695 * i
        k = Mesh()
        c.lathe("dish", [(.003, .031), (-.010, .025), (-.018, .012)], 16, k, 80)
        c.lathe("beam", [(-.018, .012), (-.010, .010), (-.008, 0)], 10, k, 80)
        S.merge(k, np.array([[0, 0, 1.0], [0, 1, 0], [-1, 0, 0]]), (x, y, z - .004))
    c.slab("lens", (0, y, z - .008), (.488, .035, .002), .001, None, S, 1)
    for s in (-1, 1):
        c.slab("black", (s * .440, y - .055, z + .045), (.010, .035, .022), .004, None, S, 1)
        c.slab("accent2", (s * .503, y, z + .030), (.006, .041, .031), .004, None, S, 1)


def door_x(z, y):
    """How far out the door's sheet lies."""
    return .670 + .032 * (z + .62) / 1.18 + .025 * (y - .47) / .6 + .010 * (1 - ((z + .03) / .6) ** 2)


def sides(parts):
    D, W, M = parts["door_fr"], parts["wing_fr"], parts["mirror_r"]
    X = door_x
    f = lambda P: (P[:, 0] - X(P[:, 2], P[:, 1]))
    line = poly([(-.605, .485), (.520, .485), (.535, 1.045), (.330, 1.035), (.100, .935), (-.300, .935), (-.575, 1.045)], .035)
    sheet(D, "paint", f, (.58, .44, -.66), (.78, 1.09, .58), lambda P: line(P[:, 2], P[:, 1]), h=.02)
    low = poly([(-.60, .490), (.515, .490), (.515, .600), (.020, .635), (-.60, .565)], .03)
    strip = poly([(-.598, .580), (.02, .650), (.515, .615), (.515, .632), (.02, .668), (-.598, .597)], .002)
    sheet(D, "black", lambda P: f(P) - .0035, (.58, .44, -.66), (.78, .70, .58), lambda P: low(P[:, 2], P[:, 1]), .003, h=.02)
    sheet(D, "accent2", lambda P: f(P) - .0035, (.58, .54, -.66), (.78, .72, .58), lambda P: strip(P[:, 2], P[:, 1]), .003, h=.0075)
    at = lambda z0, y0, d=.0045: (lambda p: np.column_stack([X(z0 - p[:, 0], y0 + p[:, 1]) + d, y0 + p[:, 1], z0 - p[:, 0]]))
    for text, h, z0, y0, bold, wide in (("47", .205, .305, .800, .05, 1.2), ("MONTE LEMA", .046, -.235, .855, .03, 1.15), ("FUORISTRADA", .030, -.235, .795, .025, 1.25),
                                       ("SQUADRA CERESIO", .030, -.19, .548, .02, 1.2)):
        P2, T = letters(text, h, bold, .15, wide)
        decal(D, "letter", P2, T, at(z0, y0), (1.0, 0, 0))
    for z, y in ((-.560, .52), (-.535, 1.00), (.480, .52), (.490, 1.005), (-.02, .505)):
        k = Mesh()
        c.lathe("alu", [(0, .012), (.004, .011), (.006, 0)], 12, k, 30)
        D.merge(k, at=(X(z, y), y, z))
    # behind the door a sheet with holes up the hoop
    V = lambda z, y: .722 + .012 - .47 * np.maximum(z - .56, 0) - .22 * np.maximum(y - 1.07, 0)
    g = lambda P: (P[:, 0] - V(P[:, 2], P[:, 1])) * .88
    line2 = poly([(.575, .500), (.930, .560), (.925, 1.100), (.800, 1.420), (.560, 1.560)], .03)

    def holes(P):
        z, y = P[:, 2], P[:, 1]
        v = line2(z, y)
        for i in range(9):
            for j in range(4):
                zc, yc = .635 + .070 * j + .035 * (i % 2), .96 + .058 * i
                if line2(np.array([zc]), np.array([yc]))[0] < -.032:
                    v = np.maximum(v, .0165 - np.hypot(z - zc, y - yc))
        return v
    sheet(W, "paint2", g, (.34, .45, .54), (.78, 1.60, .98), holes, .006, h=.0075)
    kit.mirror(M, (.800, 1.235, -.545), (.078, .050, .040), root=(.668, 1.110, -.560), cap="black", foot="black")


def rear(parts):
    """Engine, tank, cooler, exhaust, lamps and the spare wheel."""
    B, E, Q, S = parts["body"], parts["exhaust"], parts["taillight_r"], parts["spare"]
    F = parts["bumper_rear"]
    drive(B, AXLE, .585, -1)
    # the engine: block, heads, covers, intake
    c.slab("cast", (0, .720, .98), (.150, .150, .215), .03, None, B)
    c.slab("cast", (0, .610, .66), (.120, .105, .160), .03, None, B)
    for s in (-1, 1):
        R = c.rot(0, 0, -s * 42)
        c.slab("cast", (s * .175, .860, .98), (.070, .090, .205), .016, R, B)
        c.slab("accent2", (s * .245, .935, .98), (.058, .030, .200), .018, R, B)
        for k in range(4):
            c.slab("black", np.array([s * .245, .935, .835 + .097 * k]) + R @ np.array([0, .032, 0]), (.018, .010, .026), .006, R, B, 1)
        for k in range(4):                                                  # the pipes
            z = .835 + .097 * k
            pts = [(s * .250, .820, z), (s * .335, .770, z), (s * .335, .665, z + .05), (s * .300, .610, 1.20), (s * .270, .600, 1.30)]
            c.tube("exhaust", c.loop(pts, 5, False), .019, 9, E)
        c.tube("exhaust", c.loop([(s * .270, .600, 1.28), (s * .270, .610, 1.42), (s * .275, .690, 1.62), (s * .255, .735, 1.74)], 6, False), .033, 12, E)
        between(E, "exhaust", (s * .255, .735, 1.72), (s * .235, .775, 1.86), .046, 18, [(0, .033), (.12, .050), (.90, .050), (1, .046), (1, .038), (.5, .036)])
        between(E, "gap", (s * .2455, .754, 1.79), (s * .2453, .7545, 1.792), .036, 14)
    c.slab("black", (0, .960, .98), (.095, .050, .180), .025, None, B)
    for s in (-1, 1):
        for k in range(4):
            c.tube("black", c.loop([(s * .030, 1.000, .835 + .097 * k), (s * .125, 1.005, .835 + .097 * k), (s * .165, .930, .835 + .097 * k)], 4, False), .020, 8, B)
    c.tube("black", c.loop([(0, .985, .80), (0, 1.010, .72), (.12, 1.030, .68), (.30, 1.060, .69)], 5, False), .040, 14, B)
    flt = Mesh()
    c.lathe("accent2", [(0, .045), (.01, .066), (.15, .058)], 24, flt, 30)
    c.lathe("alu", [(.15, .060), (.165, .058), (.170, 0)], 24, flt, 30)
    B.merge(flt, c.rot(0, 10, 0), (.29, 1.060, .69))
    # fire wall behind the seats, tank, two coolers with fans up under the roof's end
    c.slab("alu", (0, .795, .625), (.590, .310, .006), .003, None, B)
    for y in np.linspace(.55, 1.05, 6):
        c.slab("alu", (0, y, .617), (.56, .006, .006), .004, None, B, 1)
    c.slab("black", (0, .575, 1.66), (.220, .085, .110), .02, None, B)
    Rk = c.rot(30, 0, 0)
    for s in (-1, 1):
        o = np.array([s * .215, 1.530, .800])
        c.slab("alu", o, (.200, .022, .215), .008, Rk, B)
        c.slab("gap", o + Rk @ np.array([0, .0225, 0]), (.180, .002, .195), .001, Rk, B, 1)
        k = Mesh()
        ring = np.array([(.160 * np.cos(t), .034, .160 * np.sin(t)) for t in np.linspace(0, 2 * np.pi, 25)[:-1]])
        c.tube("black", ring, .012, 7, k, closed=True)
        for i in range(7):
            a = 2 * np.pi * i / 7
            c.slab("black", (.090 * np.cos(a), .032, .090 * np.sin(a)), (.068, .002, .022), .001, c.rot(0, -np.degrees(a), 0) @ c.rot(24), k, 1)
        mo = Mesh()
        c.lathe("black", [(.020, .040), (.048, .038), (.052, 0)], 16, mo, 30)
        k.merge(mo, c.rot(0, 0, 90))
        B.merge(k, Rk, o)
    # the spare wheel lies on the slope of the tail
    a, b = np.array([0, 1.475, 1.02]), np.array([0, 1.020, 1.76])
    along = unit(b - a)
    up = np.array([0, along[2], -along[1]])
    mid = (a + b) / 2 + up * .205 + along * .02
    S.merge(wheel(), np.stack([up, np.cross(along, up), along], 1), mid)
    between(S, "alu", mid - up * .16, mid + up * .075, .020, 14)
    for t in range(18, 378, 72):                                            # five arms: three in the round rim read as a maker's badge
        d = np.cross(up, along) * np.cos(np.radians(t)) + along * np.sin(np.radians(t))
        p = mid + up * .082
        c.slab("alu", p + d * .050, (.060, .006, .013), .004, np.stack([d, up, np.cross(d, up)], 1), S, 1)
    for s in (-1, 1):                                                       # two straps hold it
        side = np.array([s * .24, 0, 0])
        path = [a + side + up * .02 - along * .02, mid + side - along * .445 - up * .02, mid + side - along * .432 + up * .178, mid + side + along * .432 + up * .178,
                mid + side + along * .445 - up * .02, b + side + up * .02]
        q = bent(path, .05)
        nrm = unit(q - (mid + side) + 1e-6)
        kit.ribbon(S, "accent2", q + nrm * .006, .032, .004, nrm)
    # lamps, plate, rear bar
    for x, mat in ((.300, "lamp_rear"), (.215, "lamp_rear"), (.1475, "amber")):
        k = Mesh()
        r = .036 if mat == "lamp_rear" else .024
        c.lathe("black", [(-.030, 0), (-.028, r), (.010, r * 1.18), (.014, r * 1.10), (.010, r)], 24, k, 50)
        c.lathe(mat, [(.006, r * .95), (.010, r * .6), (.011, 0)], 20, k, 80)
        c.lathe("tail_lens" if mat == "lamp_rear" else "lens", [(.011, r), (.017, r * .6), (.018, 0)], 20, k, 80)
        Q.merge(k, np.array([[0, 0, -1.0], [0, 1, 0], [1, 0, 0]]), (x, .955, 1.812))
    c.slab("black", (.225, .955, 1.787), (.125, .050, .010), .005, None, Q)
    c.tube("frame", bent(both([(.37, .620, 1.79), (.375, .575, 1.93), (.20, .560, 1.96)]), .07), MAIN, 10, F)
    c.slab("black", (0, .650, 1.935), (.262, .066, .006), .004, None, F)
    for s in (-1, 1):
        c.slab("black", (s * .22, .600, 1.935), (.012, .050, .010), .003, None, F, 1)
    kit.plate(F, lambda P: P[:, 2] - 1.9412, (0, .650, 1.9412), True)


def cabin(parts):
    """Two seats with their belts, dashboard, floor, levers."""
    m = parts["interior"]
    c.slab("skid", (0, .462, -.02), (.610, .005, .62), .003, None, m, 1)
    c.slab("skid", (0, .462, -.79), (.385, .005, .16), .003, None, m, 1)
    for z in np.linspace(-.52, .0, 9):
        for s in (-1, 1):
            c.slab("rubber", (s * .31, .470, z), (.18, .003, .012), .002, None, m, 1)
    c.slab("black", (0, .740, -.952), (.375, .262, .005), .003, None, m)
    for s in (-1, 1):                                                       # the footwell's sides
        a, b = np.array([s * .395, 0, -.945]), np.array([s * .640, 0, -.600])
        d = unit(b - a)
        c.slab("black", (a + b) / 2 + (0, .765, 0), (np.linalg.norm(b - a) / 2, .285, .004), .002, np.stack([d, (0, 1.0, 0), np.cross(d, (0, 1.0, 0))], 1), m, 1)
    gx, gy, gz = -.30, 1.060, -.512

    def dash(P):
        x, y, z = P.T
        s = smax(y - (1.065 + .028 * np.cos(x * 2.4) - .10 * smooth(-.68, -.95, z)), z + .475 - .12 * (y - 1.0), .03)
        s = smax(s, np.maximum(.900 + .20 * smooth(-.55, -.80, z) * 0 - y, -.955 - z), .02)
        s = smax(s, np.abs(x) - (.608 - .71 * np.maximum(-.62 - z, 0)), .02)
        h = c.box(P, (gx, gy + .005, gz - .03), (.165, .068, .085), .04)
        s = smin(s, h, .03)
        return smax(s, -c.box(P, (gx, gy, gz + .050), (.140, .052, .052), .03), .008)
    c.solid("dash", dash, (-.68, .86, -1.00), (.68, 1.18, -.36), .0165, m, turn=6, longest=.10)
    for x, n in ((-.068, -.55), (.068, -.8)):
        kit.gauge(m, (gx + x, gy, gz), .050, -14, needle=n)
    kit.gauge(m, (gx, gy + .020, gz - .002), .022, -14, 5, .1)
    # a screen with the map, a row of switches, the red one under its cover
    face = lambda x, y: c.march(dash, np.array([[x, y, .1]]), (0, 0, -1))[0]
    o = face(.10, 1.005)
    c.slab("gloss", o + (0, 0, .004), (.090, .054, .008), .005, None, m)
    kit.shown(m, o + (0, 0, .0125), np.eye(3), .080, .045)
    for i in range(7):
        o = face(.255 + .042 * i, 1.000)
        c.slab("alu", o + (0, 0, .002), (.014, .022, .002), .002, None, m, 1)
        c.tube("accent2" if i == 0 else "chrome", [o, o + (0, .012, .020)], .0038, 6, m)
    c.tube("frame", [(.24, .945, -.440), (.52, .945, -.440)], .012, 8, m)   # the passenger holds on here
    for x in (.24, .52):
        c.tube("frame", [(x, .945, -.440), (x, .945, -.50)], .010, 8, m)
    for i, x in enumerate((-.41, -.30, -.21)):
        c.slab("alu", (x, .595, -.800), (.030, .040, .006), .004, c.rot(-25), m, 1)
        c.tube("black", [(x, .620, -.815), (x, .760, -.870)], .008, 6, m, caps=False)
    # seats, and belts over the shoulders
    for s in (-1, 1):
        at = np.array([s * .30, .620, .405])
        m.merge(kit.seat(at, w=.232, sport=1.0, cloth="cloth", side="cloth2", head=True, back=.60))
        lean = c.rot(17)
        q = lambda x, y, z: at + lean @ np.array([x, y, z])
        for k in (-1, 1):
            path = c.loop([q(k * .060, .62, .16), q(k * .062, .625, .05), q(k * .068, .56, -.030), q(k * .066, .36, -.030), q(k * .050, .12, -.042), q(k * .020, .03, -.10)], 6, False)
            t = unit(np.gradient(path, axis=0))
            kit.ribbon(m, "accent2", path, .046, .003, unit(np.cross(t, (1.0, 0, 0))) * 1.0)
            lap = c.loop([at + (k * .215, .03, -.07), at + (k * .13, .050, -.120), at + (k * .03, .040, -.135)], 5, False)
            kit.ribbon(m, "accent2", lap, .044, .003, (0, .8, -.6))
        c.slab("alu", at + (0, .046, -.135), (.032, .028, .007), .005, c.rot(50), m, 1)
    # tunnel, two levers, fire extinguisher
    c.slab("skid", (0, .535, .02), (.046, .070, .50), .012, None, m)
    for x, z, h in ((0, -.14, .25), (.0, .02, .16)):
        c.tube("chrome", [(x, .60, z), (x, .60 + h, z + .02)], .007, 8, m)
        c.solid("leather", lambda P: c.ball(P, (x, .615 + h, z + .021), (.022, .028, .022)), (x - .04, .57 + h, z - .03), (x + .04, .66 + h, z + .07), .008, m)
    ext = Mesh()
    c.lathe("accent", [(0, 0), (0, .030), (.012, .044), (.25, .044), (.275, .022), (.285, .014)], 20, ext, 40)
    c.lathe("black", [(.285, .016), (.318, .016), (.320, 0)], 12, ext, 30)
    m.merge(ext, c.rot(0, 0, 90), (0, .665, .535))
    for y in (.72, .87):
        c.tube("alu", np.array([(.047 * np.cos(t), y, .535 + .047 * np.sin(t)) for t in np.linspace(0, 2 * np.pi, 17)[:-1]]), .005, 5, m, closed=True)
    # mirror under the roof's front bar
    c.slab("black", (0, 1.600, -.225), (.125, .030, .012), .009, c.rot(-4), m)
    c.slab("mirror", (0, 1.600, -.2125), (.116, .024, .001), .0008, c.rot(-4), m, 1)
    for s in (-.06, .06):
        c.tube("black", [(s, 1.62, -.235), (s, 1.672, -.24)], .006, 6, m)
    at = np.array([gx, 1.030, -.285])
    c.tube("dash", [at + (0, -.01, -.03), at + (0, -.085, -.26)], .030, 12, m)
    return kit.steering_wheel(.172, .10), at, 22.0


def build(h=.0165, out=None):
    names = ("body", "bonnet", "bumper_front", "bumper_rear", "headlight_r", "taillight_r", "door_fr", "wing_fr", "mirror_r", "spoiler", "exhaust", "spare", "interior")
    p = {n: Mesh() for n in names}
    tubes(p["body"])
    front(p)
    roof(p)
    sides(p)
    rear(p)
    steering = cabin(p)
    for n in [n for n in names if n.endswith("r") and n[-2:] in ("_r", "fr")]:
        p[n[:-1] + "l"] = mirrored(p[n])
    hinge = {"bonnet": (0, 1.03, -.95), "door_fr": (.67, .76, -.60), "bumper_front": (0, .55, -1.80), "bumper_rear": (0, .60, 1.80), "wing_fr": (.70, 1.0, .58),
             "mirror_r": (.668, 1.11, -.56), "spoiler": (0, 1.74, .10), "spare": (0, 1.30, 1.36)}
    parts = {}
    for n, m in p.items():
        at = hinge.get(n)
        if at is None and n[:-1] + "r" in hinge:
            at = np.array(hinge[n[:-1] + "r"]) * (-1, 1, 1)
        if at is None:
            P = np.concatenate([i[1] for i in m.items])
            at = np.zeros(3) if n in ("body", "interior") else (P.min(0) + P.max(0)) / 2
        parts[n] = [m, np.array(at, float)]
    disc, cal = kit.brake(.165)
    # the upright that the arms hold turns with the steering, like the caliper
    c.slab("cast", (-.130, .0, 0), (.022, .150, .050), .014, None, cal)
    for s in (-1, 1):
        c.slab("cast", (-.155, s * .130, 0), (.026, .020, .030), .008, None, cal, 1)
    between(cal, "cast", (-.14, 0, 0), (-.02, 0, 0), .062, 18)
    c.slab("cast", (-.160, .034, -.10), (.010, .014, .060), .005, None, cal, 1)
    return dict(parts=parts, steering=steering, wheel=wheel().merge(disc), calipers=cal, links=suspension())


def mirrored(m):
    """The left side: letters are not mirrored but laid anew, so that they can be read."""
    out = Mesh()
    rest = Mesh()
    for i in m.items:
        (out if i[0] == "letter" else rest).items.append(i)
    left = Mesh().merge(rest, np.diag([-1.0, 1, 1]))
    for mat, P, N, T, uv in out.items:
        zc = (P[:, 2].min() + P[:, 2].max()) / 2
        Q = P * (-1, 1, 1)
        Q[:, 2] = 2 * zc - Q[:, 2]
        Q[:, 0] = -door_x(Q[:, 2], Q[:, 1]) - .0045          # only the doors have letters
        n = N * (-1, 1, 1)
        left.add(mat, Q, n, c.orient(Q, n, T))
    return left
