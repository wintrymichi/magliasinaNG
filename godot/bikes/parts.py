"""What the motorbikes share: wheels, fork, bars, swing arm, chain, engines, lamps, plate."""
import math

import numpy as np
from mathutils import Matrix, Vector

from kit import Part, smooth

INCH17 = .2159


class Fork:
    """The fork's own axes: u up along the legs from the front axle, s square to it forwards."""

    def __init__(self, axle, rake, offset):
        self.axle = Vector(axle)
        self.up = Vector((0, -math.sin(rake), math.cos(rake)))
        self.out = Vector((0, math.cos(rake), math.sin(rake)))
        self.offset = offset

    def __call__(self, u, s=0.0, x=0.0):
        """s is counted from the legs."""
        return self.axle + self.up * u + self.out * s + Vector((x, 0, 0))

    def head(self, u):
        """A point on the axis it is steered about."""
        return self(u, -self.offset)


def tyre_line(R, w, rim, n=15):
    """(radius, across) from one bead over the crown to the other."""
    h = R - rim
    half = w / 2
    pts = [(rim - .004, -half * .70), (rim + .010, -half * .84), (rim + h * .36, -half * .985)]
    crown = []
    for a in np.linspace(-1, 1, n):
        crown.append((R - h * .56 * abs(a) ** 2.1, half * 1.0 * math.sin(a * math.pi / 2)))
    pts += crown
    pts += [(r, -x) for r, x in pts[2::-1]]
    return pts


def wheel(name, at, R, w, rim_w, kind="wire", disc=.15, discs=(-1,), sprocket=0.0, rim_mat="rim", lip="black", blocks=False, spokes=10, rim=INCH17, seg=72):
    p = Part(name, at)
    a = Vector(at)
    line = tyre_line(R, w, rim)
    p.turn(line, "tyre", a, n=seg, sharp=60, caps=False)
    # grooves, or knobs for loose ground
    crown = smooth(line[3:-3], 3)
    half = len(crown) // 2

    def on(t, ang, lift=.0005):
        """t: -1 to 1 across the crown."""
        q = (t + 1) / 2 * (len(crown) - 1)
        i = min(int(q), len(crown) - 2)
        r, x = crown[i] + (crown[i + 1] - crown[i]) * (q - i)
        d = crown[i + 1] - crown[i]
        nr, nx = np.array([abs(d[1]), -d[0] * np.sign(d[1])]) / max(np.hypot(*d), 1e-9)
        r, x = r + nr * lift, x + nx * lift
        return a + Vector((x, math.cos(ang) * r, math.sin(ang) * r))
    if blocks:
        n = 34
        for k in range(n):
            for row, t in enumerate((-.78, -.40, 0, .40, .78)):
                g = (k + .5 * (row % 2)) * math.tau / n
                da, dt = .052, .145
                top = [on(t + i * dt, g + j * da, .010) for i, j in ((-.8, -.8), (.8, -.8), (.8, .8), (-.8, .8))]
                low = [on(t + i * dt, g + j * da, -.002) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
                p.grid([low, top], "tyre", sharp=20)
    else:
        n = 18
        for k in range(n):
            for side in (-1, 1):
                g = (k + (.5 if side > 0 else 0)) * math.tau / n
                row = []
                for s in np.linspace(0, 1, 9):
                    t = side * (.10 + .78 * s)
                    ang = g + .34 * s ** .75
                    wide = .0105 * math.sin(math.pi * min(s * .92 + .08, 1)) ** .5
                    row.append([on(t, ang - wide), on(t, ang + wide)])
                p.grid(row, "gap", close=False, caps=(False, False))
    # rim
    rw = rim_w / 2
    inner = rim - (.030 if kind == "wire" else .022)
    p.turn([(rim + .004, -rw), (rim + .004, -rw + .006), (rim - .012, -rw * .62), (inner, -rw * .30), (inner, rw * .30), (rim - .012, rw * .62), (rim + .004, rw - .006), (rim + .004, rw)],
           lip if kind == "wire" else rim_mat, a, n=seg, sharp=28, caps=False)
    for s in (-1, 1):
        p.turn([(rim + .006, s * rw), (rim + .006, s * (rw + .004)), (rim - .006, s * (rw + .0035)), (rim - .016, s * (rw * .66)), (rim - .012, s * (rw * .60))], rim_mat, a, n=seg, closed=True, sharp=28)
    hub = .030
    hw = .055
    if kind == "wire":
        p.turn([(.016, -hw), (.045, -hw), (.045, -hw + .007), (hub, -hw + .014), (hub, hw - .014), (.045, hw - .007), (.045, hw), (.016, hw)], "satin", a, n=28)
        m = 20
        for k in range(m):
            for s in (-1, 1):
                for lean in (-1, 1):
                    g = (k + (.25 if s > 0 else 0)) * math.tau / m + lean * .07
                    e = g + lean * .46
                    p.rod(a + Vector((s * (hw - .003 - .002 * lean), math.cos(g) * .043, math.sin(g) * .043)),
                          a + Vector((s * rw * .52, math.cos(e) * (rim - .012), math.sin(e) * (rim - .012))), .0016, "alu", 5)
    else:
        p.turn([(.016, -hw), (.040, -hw), (.046, -hw * .5), (.046, hw * .5), (.040, hw), (.016, hw)], rim_mat, a, n=28)
        for k in range(spokes):
            g = (k // 2) * math.tau / (spokes // 2) + (.17 if k % 2 else -.17)
            e = (k // 2) * math.tau / (spokes // 2) + (.30 if k % 2 else -.30)
            rows = []
            for s in np.linspace(0, 1, 6):
                r = .034 + (inner + .004 - .034) * s
                an = g + (e - g) * s
                c = Vector((0, math.cos(an) * r, math.sin(an) * r))
                side = Vector((0, -math.sin(an), math.cos(an)))
                b, d = (.0125 - .005 * math.sin(math.pi * s)), (.020 - .006 * s)
                rows.append([a + c + side * (math.cos(q) * b) + Vector((math.copysign(abs(math.sin(q)) ** .6, math.sin(q)) * d, 0, 0)) for q in np.linspace(0, math.tau, 12, endpoint=False)])
            p.grid(rows, rim_mat, caps=(False, False), sharp=40)
    for s in discs:
        brake_disc(p, a + Vector((s * (hw + .012), 0, 0)), disc, s)
    if sprocket:
        x = a + Vector((-(hw + .022), 0, 0))
        teeth = []
        for k in range(44 * 2):
            g = k * math.tau / 88
            r = sprocket + (.004 if k % 2 else -.004)
            teeth.append((a.y + math.cos(g) * r, a.z + math.sin(g) * r))
        p.plate(teeth, x.x - .003, .006, "steel", 0)
        p.turn([(.030, -.006), (sprocket * .62, -.006), (sprocket * .62, 0)], "satin", x, n=20)
        for k in range(5):
            g = k * math.tau / 5
            p.bolt(x + Vector((-.006, math.cos(g) * .042, math.sin(g) * .042)), .006, side=-1)
    return p


def brake_disc(p, at, r, side):
    n = 60
    # wavy outside, with holes drawn on
    for h in (-.0022, .0022):
        rows = [[at + Vector((h, math.cos(a) * q * (1 + wave * math.cos(a * 10)), math.sin(a) * q * (1 + wave * math.cos(a * 10)))) for a in np.linspace(0, math.tau, n, endpoint=False)]
                for q, wave in ((r * .74, .012), (r, .010))]
        p.grid(rows, "disc", caps=(False, False))
    p.grid([[at + Vector((h, math.cos(a) * r * (1 + .01 * math.cos(a * 10)), math.sin(a) * r * (1 + .01 * math.cos(a * 10)))) for a in np.linspace(0, math.tau, n, endpoint=False)] for h in (-.0022, .0022)],
           "disc", caps=(False, False))
    for k in range(40):
        g = k * math.tau / 40
        q = r * (.80 + .07 * (k % 3))
        for h in (-.0025, .0025):
            p.turn([(.0035, 0), (.0034, math.copysign(.0002, h))], "gap", at + Vector((h, math.cos(g) * q, math.sin(g) * q)), n=7)
    for k in range(5):
        g = k * math.tau / 5 + .2
        c, d = math.cos(g), math.sin(g)
        p.rod(at + Vector((0, c * .030, d * .030)), at + Vector((0, math.cos(g + .28) * r * .76, math.sin(g + .28) * r * .76)), .0055, "satin", 6)
        p.turn([(.008, -.004), (.008, .004)], "alu", at + Vector((0, math.cos(g + .28) * r * .76, math.sin(g + .28) * r * .76)), n=10)
    p.turn([(.036, -.003), (.036, .003)], "satin", at, n=24)


def caliper(p, at, r, ang, side, mat="satin", length=.062):
    """Over the disc at the angle `ang` (from the front, upwards)."""
    c = Vector((0, math.cos(ang), math.sin(ang)))
    t = Vector((0, -math.sin(ang), math.cos(ang)))
    turn = Matrix(((1, 0, 0), (0, c.y, t.y), (0, c.z, t.z)))
    m = Vector(at) + c * (r - .012)
    p.box((.042, .052, length * 1.6), m + Vector((side * .006, 0, 0)), mat, .010, turn, seg=3)
    p.box((.052, .030, length * 1.1), m + Vector((side * .008, 0, 0)), mat, .008, turn, seg=3)
    for k in (-1, 1):
        p.turn([(.014, 0), (.014, .004), (.011, .006)], "alu", m + t * (k * length * .42) + Vector((side * .030, 0, 0)), (side, 0, 0), 16)
        p.bolt(m + t * (k * length * .72) + Vector((side * .026, 0, 0)) - c * .01, .0055, side=side)


def fork_legs(fork, slider, f, half, top, upside_down=True, foot=None, stanchion="chrome", sleeve="satin"):
    """The two legs: what turns only (fork), and what moves with the wheel (slider)."""
    for s in (-1, 1):
        x = s * half
        if upside_down:
            fork.turn([(.0245, .30), (.0275, .305), (.0275, .33), (.0262, .335), (.0262, top - .10), (.0275, top - .095), (.0275, top + .012), (.022, top + .018), (.012, top + .018)], sleeve, f(0, 0, x), f.up, 22)
            slider.turn([(.0205, .06), (.0205, .36)], stanchion, f(0, 0, x), f.up, 20)
            slider.turn([(.018, -.035), (.026, -.028), (.0265, .05), (.0235, .075), (.0215, .085)], foot or sleeve, f(0, 0, x), f.up, 20)
        else:
            fork.turn([(.0195, .10), (.0195, top + .012), (.017, top + .018)], stanchion, f(0, 0, x), f.up, 20)
            slider.turn([(.018, -.035), (.027, -.028), (.0275, .24), (.0295, .245), (.0295, .285), (.0225, .292)], foot or "alu", f(0, 0, x), f.up, 20)
            slider.turn([(.027, .285), (.0265, .298), (.0205, .302)], "rubber", f(0, 0, x), f.up, 18)
    slider.rod(f(0, 0, -half - .030), f(0, 0, half + .030), .0105, "alu", 14, bevel=.002)
    for s in (-1, 1):
        slider.turn([(.017, 0), (.017, .010), (.012, .012)], "alu", f(0, 0, s * (half + .020)), (s, 0, 0), 6)
    # the two yokes
    for u, t in ((top - .012, .028), (top - .18, .034)):
        for s in (-1, 1):
            fork.turn([(.037, -t / 2), (.040, -t / 2 + .003), (.040, t / 2 - .003), (.037, t / 2)], "satin", f(u, 0, s * half), f.up, 24)
        turn = Matrix((Vector((1, 0, 0)), f.out, f.up)).transposed()
        fork.box((half * 2, .052, t * .9), f(u, -f.offset * .6), "satin", .006, turn)
        fork.turn([(.020, -t / 2), (.020, t / 2 + .005), (.013, t / 2 + .007)], "alu", f(u, -f.offset), f.up, 18)


def bars(fork, path, mat="satin", r=.011, levers=True, grip=.12, mirrors="round", stalk=None, end=True, cups=True):
    """One half of the handlebar, from the middle to its end (right side), with grip, lever, switches and mirror. The other is its mirror."""
    fork.tube(path, r, mat, 14, 6, mirror=True)
    q = smooth(path, 12)
    tip = Vector(q[-1])
    d = (tip - Vector(q[-3])).normalized()
    fork.turn([(r, 0), (.0195, .002), (.0195, .006), (.0160, .009), (.0165, grip * .5), (.0160, grip - .008), (.0190, grip - .004), (.0190, grip), (r, grip + .001)], "rubber", tip - d * grip, d, 20, mirror=True)
    for k in range(5):
        fork.turn([(.0160, 0), (.0172, .0015), (.0172, .0055), (.0160, .007)], "rubber", tip - d * (grip * (.16 + .15 * k)), d, 18, mirror=True)
    if end:
        fork.turn([(.0155, 0), (.0160, .003), (.0160, .020), (.011, .024)], "satin", tip, d, 18, mirror=True)
    ahead = Vector((0, 1, 0)) - d * d.y
    ahead.normalize()
    sw = tip - d * (grip + .028)
    fork.box((.046, .038, .036), sw, "black", .007, mirror=True, seg=3)
    fork.box((.010, .012, .012), sw + Vector((.005, -.020, .004)), "accent", .002)
    if levers:
        a = sw - d * .018 + ahead * .020
        b = tip - d * .002 + ahead * .070
        fork.tube([a, a + d * .03 + ahead * .034, (a + b) / 2 + ahead * .022, b], [.0065, .0070, .0056, .0062], "satin", 8, 6, mirror=True)
        fork.turn([(.0085, -.001), (.0085, .0)], "satin", b, n=8, mirror=True)
        fork.box((.030, .030, .020), sw - d * .030 + ahead * .016, "satin", .005, mirror=True)
        if cups:
            c = sw - d * .040 + Vector((0, .010, .030))
            fork.turn([(.0165, -.022), (.0185, -.020), (.0185, .014), (.0200, .015), (.0200, .021), (.017, .023)], "satin", c, (0, -.1, 1), 20, mirror=True)
    if mirrors == "round":
        m0 = tip - d * .006 + ahead * .010
        m1 = m0 + Vector((.012, .055, .048))
        m2 = m0 + Vector((.018, .030, .110))
        m3 = m0 + Vector((.020, .000, .140))
        fork.tube([m0, m0 + Vector((.010, .040, .010)), m1, m2, m3], [.0075, .0068, .006, .0055, .007], "satin", 10, 6, mirror=True)
        ax = Vector((-.10, -1, .02)).normalized()
        c = m3 + Vector((.004, -.006, .028))
        fork.turn([(.0, -.020), (.018, -.019), (.040, -.010), (.0485, .001), (.050, .006), (.048, .009), (.0455, .009)], "satin", c, ax, 36, mirror=True)
        fork.turn([(.0458, .0084), (.0, .0084)], "mirror", c, ax, 36, mirror=True)
    elif mirrors == "stalk":
        m0 = sw + Vector((0, .014, .012))
        m2 = m0 + Vector((.075, .050, .125))
        fork.tube([m0, m0 + Vector((.010, .03, .03)), m0 + Vector((.050, .055, .080)), m2], .0055, "satin", 10, 6, mirror=True)
        fork.loft([(m2.y - .016, m2.z + .01, .050, .026, .026, 3.2, 3.2, m2.x + .035), (m2.y - .006, m2.z + .01, .057, .030, .030, 3.2, 2.8, m2.x + .035),
                   (m2.y + .018, m2.z + .01, .030, .018, .018, 2.4, 2.4, m2.x + .030)], "black", 28, 5, mirror=True)
        fork.loft([(m2.y - .0168, m2.z + .01, .046, .0235, .0235, 3.2, 3.2, m2.x + .035), (m2.y - .0164, m2.z + .01, .048, .0245, .0245, 3.2, 3.2, m2.x + .035)], "mirror", 28, 1, mirror=True)
    return tip


def round_lamp(p, at, r, axis=(0, 1, -.05), ring="silver", shell="black"):
    """A round head lamp with a wide ring, and our own light in it: a bar of daylight across and four lenses."""
    at, ax = Vector(at), Vector(axis).normalized()
    p.turn([(.0, -.105), (r * .45, -.100), (r * .80, -.070), (r * .97, -.030), (r * 1.0, -.005)], shell, at, ax, 48, smooth_n=3, caps=False)
    p.turn([(r * .985, -.020), (r * 1.12, -.012), (r * 1.15, .006), (r * 1.10, .020), (r * .95, .022), (r * .93, .008), (r * .93, -.010)], ring, at, ax, 56, closed=True, sharp=40)
    p.turn([(r * .93, .004), (r * .90, -.016), (r * .5, -.030), (.0, -.032)], "bowl", at, ax, 48, caps=False)
    side = Vector((1, 0, 0))
    up = side.cross(ax) * (1 if side.cross(ax).z > 0 else -1)
    turn = Matrix((side, ax, up)).transposed()
    p.box((r * 1.70, .012, r * .10), at + ax * -.008, "lamp_front", .003, turn)
    for s in (-1, 1):
        for k in (-1, 1):
            c = at + side * (s * r * .33) + up * (k * r * .40) + ax * -.020
            p.turn([(r * .25, -.004), (r * .26, .008), (r * .22, .012), (r * .20, .004)], "chrome", c, ax, 24, caps=False)
            p.turn([(r * .20, .002), (r * .17, .009), (r * .09, .014), (.0, .016)], "lamp_front" if k > 0 else "bowl", c, ax, 24, smooth_n=2, caps=False)
    p.turn([(r * .945, .012), (r * .80, .022), (r * .45, .030), (.0, .033)], "lens", at, ax, 48, smooth_n=2, caps=False)


def indicator(p, at, out=1, mirror=True, back=False):
    """A flat arrow with amber light at its end."""
    a = Vector(at)
    f = -1 if back else 1
    p.tube([a, a + Vector((.030, 0, 0))], .006, "rubber", 10, mirror=mirror)
    o = [(-.014, -.010), (.016, -.008), (.022, 0), (.016, .009), (-.014, .011)]
    p.plate([(a.y + y * f, a.z + z) for y, z in o], a.x + .026, .052, "black", .003, mirror=mirror)
    p.plate([(a.y + f * (.0225 + .001 * abs(k)), a.z + k * .006) for k in (-1, 0, 1)] + [(a.y + f * .012, a.z + k * .006) for k in (1, 0, -1)], a.x + .031, .042, "amber", .001, mirror=mirror)


def plate_holder(p, at, tilt=.5, arm=None, uv=(0, 0, 1, 1), lamp=True):
    """The Swiss plate for motorbikes, 180 x 140 mm, on a holder with its little lamp and the rear indicators. `at`: middle of the plate."""
    a = Vector(at)
    up = Vector((0, -math.sin(tilt) * -1, math.cos(tilt)))          # leans: the lower edge farther back
    back = Vector((0, -math.cos(tilt), -math.sin(tilt) * -1))
    back = Vector((0, -up.z, up.y))
    turn = Matrix((Vector((1, 0, 0)), -back, up)).transposed()
    p.box((.176, .003, .136), a - back * .003, "black", .001, turn)
    bm = p.grid([[a + up * (z * .070) + Vector((x * .090, 0, 0)) + back * .0005 for x in (-1, 1)] for z in (-1, 1)], "plate", close=False, caps=(False, False))
    f = list(bm.faces)[0]
    if f.normal.dot(back) < 0:
        f.normal_flip()
    lay = bm.loops.layers.uv.new("UVMap")
    for l in f.loops:
        d = l.vert.co - a
        # glTF turns v over by itself; x is seen from behind, where the right side is right
        l[lay].uv = (uv[0] + (uv[2] - uv[0]) * (d.x / .18 + .5), uv[1] + (uv[3] - uv[1]) * (d.dot(up) / .14 + .5))
    if arm:
        b = Vector(arm)
        for s in (-1, 1):
            p.tube([b + Vector((s * .020, 0, 0)), (a + b) / 2 + Vector((s * .024, 0, .012)), a + up * .045 - back * .010 + Vector((s * .024, 0, 0))], .006, "black", 8, 5)
        p.box((.085, .03, .018), a + up * .080 - back * .004, "black", .005, turn)
        p.box((.060, .016, .006), a + up * .078 + back * .010, "lens", .002, turn)
    return a


def chain(p, a, ra, b, rb, x):
    """Chain round the front sprocket (at a) and the rear one (at b): links as small boxes, one in two seen."""
    a, b = Vector((0, a[1], a[2])), Vector((0, b[1], b[2]))
    d = (a - b)
    L = d.length
    d.normalize()
    n = Vector((0, -d.z, d.y))
    lean = math.asin((rb - ra) / L)
    pts = []
    for s in (1, -1):
        m = (n * s * math.cos(lean) - d * -math.sin(lean) * 1)
        m = (n * s * math.cos(lean) + d * math.sin(lean)).normalized()
        p0, p1 = b + m * rb, a + m * ra
        k = int((p1 - p0).length / .0159)
        line = [p0 + (p1 - p0) * (i / k) - Vector((0, 0, 1)) * (.012 if s * n.z < 0 else .003) * math.sin(math.pi * i / k) for i in range(k)]
        pts.append(line)
    for line in pts:
        for i, (q, r) in enumerate(zip(line, line[1:])):
            t = (r - q)
            w = .016 if i % 2 else .011
            e = t.normalized()
            u = Vector((0, -e.z, e.y))
            turn = Matrix((Vector((1, 0, 0)), e, u)).transposed()
            p.box((w, t.length * 1.12, .0125), (q + r) / 2 + Vector((x, 0, 0)), "chain", .003, turn, seg=1)


def swing_arm(p, pivot, axle, half, mat="satin", braced=True, guard=True, chain_x=-.077, rear_r=.088):
    """Two arms, each higher at the pivot; on the left the chain with its guard."""
    py, pz, ay, az = pivot[1], pivot[2], axle[1], axle[2]
    o = []
    for s, h in ((0, .036), (.15, .040), (.55, .030), (.90, .024), (1.03, .022)):
        o.append((py + (ay - py) * s, pz + (az - pz) * s + .010 * math.sin(math.pi * s), h))
    line = [(y, z + h) for y, z, h in o] + [(ay - .060, az + .012), (ay - .060, az - .012)] + [(y, z - h) for y, z, h in o[::-1]]
    p.plate(line, half - .016, .032, mat, .008, mirror=True, seg=3)
    p.rod((-half, py, pz), (half, py, pz), .030, mat, 20)
    p.box((half * 2, .075, .050), (0, py - .105, pz - .018), mat, .012, seg=3)
    if braced:
        p.tube([(half, py - .06, pz + .035), (half, (py + ay) / 2 + .03, (pz + az) / 2 + .105), (half, ay + .05, az + .035)], .0115, mat, 12, 8, mirror=True)
    p.rod((-half - .030, ay, az), (half + .030, ay, az), .0100, "alu", 14)
    for s in (-1, 1):
        p.turn([(.019, 0), (.019, .009), (.0165, .012), (.009, .012)], "alu", (s * (half + .018), ay, az), (s, 0, 0), 6)
        p.box((.008, .060, .030), (s * (half + .018), ay - .010, az), "alu", .003)
    chain(p, pivot, .034, axle, rear_r + .004, chain_x)
    if guard:
        g = []
        for s in np.linspace(.10, .92, 7):
            y, z = py + (ay - py) * s, pz + (az - pz) * s
            g.append((y, z + .052 + .052 * s))
        p.plate(g + [(y, z - .020) for y, z in g[::-1]], chain_x - .016, .006, "black", .002)
        p.grid([[(x, y, z) for x in (chain_x - .014, chain_x + .014)] for y, z in g], "black", close=False, caps=(False, False))


def finned_cylinder(p, foot, lean, r, h, fins, mat="engine", head="cover", wide=1.0):
    """A cylinder with its head from the crankcase up, leaning forwards by `lean`."""
    a = Vector(foot)
    up = Vector((0, math.sin(lean), math.cos(lean)))
    f = Vector((0, math.cos(lean), -math.sin(lean)))
    turn = Matrix((Vector((1, 0, 0)), f, up)).transposed()
    p.box((r * 1.7 * wide, r * 1.7, h), a + up * h * .5, mat, .012, turn)
    for k in range(fins):
        z = h * (k + .6) / fins
        p.box((r * 2.15 * wide, r * 2.15, h / fins * .36), a + up * z, mat, .002, turn, seg=1)
    return a, up, f, turn


def scoop(p, outline, x, thick, mat, mirror=True, bevel=.006):
    p.plate(outline, x, thick, mat, bevel, mirror, seg=3)


def radiator(p, at, size, lean, mat="radiator", guard="silver"):
    """With its fins and a guard of bent strips."""
    a = Vector(at)
    up = Vector((0, -math.sin(lean), math.cos(lean)))
    f = Vector((0, math.cos(lean), math.sin(lean)))
    turn = Matrix((Vector((1, 0, 0)), f, up)).transposed()
    w, h = size
    p.box((w, .024, h), a, mat, .004, turn)
    for k in range(int(h / .009)):
        p.box((w * .96, .026, .0022), a + up * ((k + .5) * .009 - h / 2), "satin", 0, turn)
    for s in (-1, 1):
        p.box((.022, .034, h * 1.02), a + Vector((s * w * .5, 0, 0)), "black", .006, turn)
    if guard:
        for s in (-1, 1):
            for k in range(9):
                z = (k - 4) * h * .105
                p.box((w * .40, .002, .0055), a + f * .022 + up * z + Vector((s * w * .21, 0, 0)), guard, .0006, turn @ Matrix.Rotation(s * -.5, 3, "Y"), seg=1)
        p.box((.010, .003, h * .96), a + f * .022, guard, .001, turn)
        for z in (-1, 1):
            p.box((w * .86, .003, .006), a + f * .021 + up * (z * h * .48), guard, .001, turn)


def muffler(p, a, b, r, flat=1.0, mat="satin", cap="alu", n=32):
    """A silencer from a to b, `flat`: its width to its height."""
    a, b = Vector(a), Vector(b)
    d = b - a
    L = d.length
    d.normalize()
    bm = p.turn([(r * .45, 0), (r * .80, .03), (r, .07), (r * 1.0, L * .5), (r * .98, L - .035)], mat, (0, 0, 0), (0, 0, 1), n, smooth_n=3)
    c2 = p.turn([(r * .99, L - .036), (r * 1.01, L - .030), (r * .92, L - .004), (r * .62, L), (r * .58, L - .004), (r * .56, L - .05), (0, L - .05)], cap, (0, 0, 0), (0, 0, 1), n)
    c3 = p.turn([(r * .55, L - .049), (0, L - .048)], "gap", (0, 0, 0), (0, 0, 1), 16)
    side = Vector((1, 0, 0))
    side = (side - d * side.dot(d)).normalized()
    m = Matrix((side * flat, d.cross(side), d)).transposed()
    for bm in (bm, c2, c3):
        for v in bm.verts:
            v.co = m @ v.co + a


def dash(p, at, size=(.115, .070), tilt=.9, text="350", shell="black"):
    """A flat screen in front of the rider, lit: numbers as bars of light."""
    a = Vector(at)
    up = Vector((0, math.sin(tilt), math.cos(tilt)))
    n = Vector((0, -math.cos(tilt), math.sin(tilt)))
    turn = Matrix((Vector((1, 0, 0)), -n, up)).transposed()
    w, h = size
    p.box((w * 1.16, .022, h * 1.25), a - n * .010, shell, .008, turn, seg=3)
    p.box((w, .002, h), a + n * .0015, "dial", .0008, turn)
    for k in range(18):                            # the revs, as a bow of bars
        x = (k / 17 - .5) * w * .88
        p.box((w * .030, .001, h * (.05 + .006 * k)), a + n * .003 + up * (h * .34) + Vector((x, 0, 0)), "ui" if k < 7 else "dial", 0, turn)
    seg = {"0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc", "5": "afgcd"}
    for i, ch in enumerate("0"):
        q = a + n * .003 - up * (h * .10)
        s, t = h * .16, h * .030
        bar = {"a": (0, 2, 1), "b": (1, 1, 0), "c": (1, -1, 0), "d": (0, -2, 1), "e": (-1, -1, 0), "f": (-1, 1, 0), "g": (0, 0, 1)}
        for c in seg[ch]:
            x, z, flat = bar[c]
            p.box((s * .9 if flat else t, .001, t if flat else s * .9), q + Vector((x * s * .5, 0, 0)) + up * (z * s * .5), "ui", 0, turn)
