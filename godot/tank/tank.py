"""The tank: our own design, no army's and no maker's. Sizes that the game also knows are at the top (garage/carro_armato.gd)."""
import math

from mathutils import Matrix, Vector

from parts import Kit, bend

MATS = ["paint", "steel", "rubber", "black", "canvas", "glass", "lamp_front", "lamp_rear", "plate", "rope"]

TRACK_X = 1.43             # middle of a track
TRACK_W = .60
ROAD_Z = [-2.36 + .775 * i for i in range(7)]
ROAD_Y = .424               # axles at rest: the rubber of the links is then at 0
ROAD_R = .345
IDLER = (-3.17, .80, .30)  # z, y, radius
SPROCKET = (3.17, .80, .32)
SHOE = .078                # from the wheels' rim to the ground
RING = (0, 1.53, .20)      # the turret turns about this
TRUNNION = (0, 1.94, -1.22)
MUZZLE = -6.30             # z
PITCH = .158               # of the track's links

L, R = -1, 1


def rx(d):
    return Matrix.Rotation(math.radians(d), 3, "X")


def ry(d):
    return Matrix.Rotation(math.radians(d), 3, "Y")


def rz(d):
    return Matrix.Rotation(math.radians(d), 3, "Z")


def hull(k):
    k.node = "hull"
    # the tub between the tracks, and the upper body over them
    k.prism("paint", [(-2.95, .47), (-3.66, .90), (-3.72, 1.05), (-3.30, 1.20), (3.55, 1.20), (3.66, .98), (3.42, .56), (3.20, .47)], -1.08, 1.08, .02)
    top = [(-3.74, 1.03), (-3.70, 1.14), (-1.72, 1.505), (1.52, 1.505), (1.60, 1.585), (3.58, 1.585), (3.74, 1.45), (3.74, 1.16), (3.50, 1.13), (-3.2, 1.13)]
    k.prism("paint", top, -1.12, 1.12, .018)
    side = [(-2.96, 1.16), (-2.90, 1.235), (-1.72, 1.475), (3.50, 1.555), (3.62, 1.46), (3.62, 1.16)]
    for s in (L, R):
        k.prism("paint", side, s * 1.10, s * 1.755, .02)
        # mudguards: thin plates in front and behind, and the rubber under them
        k.hull("paint", [(s * x, y + d, z) for x in (1.10, 1.77) for z, y in ((-3.66, 1.13), (-2.9, 1.215)) for d in (0, .022)], .004)
        k.hull("paint", [(s * x, y + d, z) for x in (1.10, 1.77) for z, y in ((-3.66, 1.13), (-3.80, 1.00)) for d in (0, .022)], .004)
        k.box("rubber", (s * 1.44, .83, -3.80), (.60, .36, .018), .004, rx(-6))
        k.box("rubber", (s * 1.44, .90, 3.72), (.60, .50, .018), .004, rx(5))
        k.hull("paint", [(s * x, y, z) for x in (1.10, 1.77) for z, y in ((3.60, 1.17), (3.76, 1.12), (3.60, 1.20), (3.76, 1.145))], .004)
        skirts(k, s)
    glacis(k)
    deck(k)
    stern(k)


def skirts(k, s):
    # heavy blocks in front, plates with a rubber edge behind
    z = -3.02
    for i in range(7):
        w = .86 if i < 3 else .80
        a, b = z + .008, z + w - .008
        if i < 3:
            lo = .60 if i else .68
            high = lambda q: min(1.235 + .2034 * (q + 2.90), 1.43)           # not above the sloping front
            pts = [(s * x, y, q) for q in (a, b) for x, y in ((1.775, lo + .03), (1.775, high(q)), (1.86, high(q) - .03), (1.90, 1.08), (1.855, lo))]
            k.hull("paint", pts, .012)
            k.bolts("paint", [(s * 1.876, high(q) - .11, q) for q in (a + .09, b - .09)], (s, .2, 0), .020, .014)
            k.box("paint", (s * 1.895, 1.06, (a + b) / 2), (.05, .022, .24), .006)
            k.bolts("paint", [(s * 1.872, .74, a + .08), (s * 1.872, .74, b - .08)], (s, -.1, 0), .017, .012)
        else:
            k.prism("paint", [(a, .86), (b, .86), (b, 1.45), (a, 1.45)], s * 1.775, s * 1.805, .007)
            k.prism("rubber", [(a + .01, .60), (b - .01, .60), (b - .01, .87), (a + .01, .87)], s * 1.778, s * 1.792, .003)
            k.box("paint", (s * 1.810, .885, (a + b) / 2), (.012, .05, w - .05), .003)
            k.bolts("paint", [(s * 1.814, .885, a + .07 + j * (w - .156) / 4) for j in range(5)], (s, 0, 0), .012, .008)
            k.bolts("paint", [(s * 1.803, 1.38, a + .10), (s * 1.803, 1.38, b - .10)], (s, 0, 0), .022, .014)
            k.prism("paint", [(a + .12, .96), (b - .12, .96), (b - .12, 1.28), (a + .12, 1.28)], s * 1.803, s * 1.816, .006)
        z += w


def glacis(k):
    slope = math.degrees(math.atan2(1.505 - 1.14, 3.70 - 1.72))

    def on(x, t, up=0.0):
        """A place on the sloping front: t from its lower edge (0) to the upper (1)."""
        z, y = -3.70 + 1.98 * t, 1.14 + .365 * t
        n = Vector((0, math.cos(math.radians(slope)), -math.sin(math.radians(slope))))
        return Vector((x, y, z)) + n * up
    tilt = rx(-slope)
    # blocks of extra armour, with joints
    for i in range(5):
        x = -.86 + .43 * i
        for t0, t1 in ((.05, .30), (.315, .565)):
            if i == 2 and t0 > .3:
                continue
            c = on(x, (t0 + t1) / 2, .028)
            k.box("paint", c, (.415, .056, (t1 - t0) * 2.0), .010, tilt)
            k.bolts("paint", [c + tilt @ Vector((a * .16, .028, b * .17)) for a in (-1, 1) for b in (-1, 1)], tilt @ Vector((0, 1, 0)), .013, .008)
    # the driver's hatch with its periscopes
    c = on(0, .80, .012)
    k.lathe("paint", [(-.03, .31), (.025, .31), (.045, .285), (.045, 0)], c, tilt @ Vector((0, 1, 0)), 28, 0)
    k.lathe("paint", [(0, .060), (.03, .060), (.03, 0)], c + tilt @ Vector((.14, .045, .1)), tilt @ Vector((0, 1, 0)), 12, 0)
    k.box("paint", c + tilt @ Vector((-.20, .055, .18)), (.16, .04, .07), .008, tilt)
    for a in (-34, 0, 34):
        d = ry(-a) @ Vector((0, 0, -.385))
        p = c + tilt @ (d + Vector((0, .045, 0)))
        m = tilt @ ry(-a)
        k.box("black", p, (.20, .085, .085), .010, m)
        k.box("glass", p + m @ Vector((0, .006, -.040)), (.165, .046, .012), .003, m)
    # lamps in their cages
    for s in (L, R):
        b = on(s * .93, .16, .09)
        k.box("paint", b + Vector((0, .02, .05)), (.235, .15, .11), .014)
        for dx, r in ((-.055, .050), (.058, .040)):
            f = b + Vector((dx, .03, -.006))
            k.lathe("black", [(0, r + .010), (-.018, r + .010), (-.018, r), (-.004, r)], f, (0, 0, 1), 18, 0)
            k.lathe("lamp_front", [(-.006, 0), (-.006, r * .96), (-.001, r * .96)], f, (0, 0, 1), 18, 0)
        for dx in (-.135, 0, .135):
            k.tube("paint", bend([b + Vector((dx, -.07, -.09)), b + Vector((dx, .125, -.10)), b + Vector((dx, .135, .10))], .05), .009, 6)
        k.tube("paint", bend([b + Vector((-.145, .03, .08)), b + Vector((-.145, .03, -.105)), b + Vector((.145, .03, -.105)), b + Vector((.145, .03, .08))], .05), .009, 6)
        # eyes and hooks to tow it
        k.box("paint", (s * .78, .93, -3.68), (.09, .20, .16), .016, rx(20))
        k.tube("steel", [Vector((s * .78, .90, -3.78)) + Vector((0, math.cos(t) * .075, math.sin(t) * .075)) for t in [math.tau * i / 14 for i in range(15)]], .020, 7)
    # spare links across the nose
    for i in range(4):
        k.box("steel", (-.33 + .22 * i, .99, -3.735), (.20, .17, .05), .010, rx(8))
        k.box("rubber", (-.33 + .22 * i, .99, -3.765), (.15, .11, .03), .008, rx(8))
    k.box("steel", (0, .99, -3.785), (.92, .025, .014), .004, rx(8))
    k.box("plate", (-.0, .80, -3.606), (.50, .11, .012), .003, rx(-58))


def deck(k):
    y = 1.585
    # round the turret ring
    k.lathe("paint", [(-.05, 1.20), (.022, 1.20), (.022, 1.12), (-.02, 1.12)], (0, 1.505, RING[2]), (0, 1, 0), 56, 0)
    # engine: two fans under their grilles, louvres, hatches
    for s in (L, R):
        c = Vector((s * .56, y, 3.02))
        k.lathe("paint", [(-.03, .42), (.032, .42), (.032, .375), (-.05, .375)], c, (0, 1, 0), 36, 0)
        k.lathe("black", [(-.07, .375), (-.005, .375), (-.005, 0)], c, (0, 1, 0), 30, 0)
        for i in range(11):
            x = -.34 + .068 * i
            h = math.sqrt(max(.375 ** 2 - x * x, 0))
            k.box("paint", c + Vector((x, .012, 0)), (.011, .030, h * 2), .002)
        for z in (-.18, 0, .18):
            k.box("paint", c + Vector((0, .020, z)), (math.sqrt(.375 ** 2 - z * z) * 2, .014, .014), .002)
        k.box("black", (s * .56, y + .004, 2.10), (.86, .012, .76), .002)
        for i in range(13):
            k.box("paint", (s * .56, y + .030, 1.76 + .057 * i), (.86, .010, .062), .002, rx(-32))
        for x in (-.44, .44):
            k.box("paint", (s * .56 + x, y + .022, 2.10), (.03, .055, .82), .005)
        for z in (1.70, 2.50):
            k.box("paint", (s * .56, y + .022, z), (.91, .055, .03), .005)
        k.bolts("paint", [(s * .56 + x, y + .049, z) for x in (-.44, .44) for z in (1.78, 2.10, 2.42)], (0, 1, 0), .013, .008)
        # boxes and tools over the tracks
        k.box("paint", (s * 1.44, 1.585, 2.86), (.54, .20, 1.16), .016)
        k.box("paint", (s * 1.44, 1.690, 2.86), (.56, .016, 1.18), .005)
        for z in (2.48, 3.22):
            k.box("steel", (s * 1.725, 1.655, z), (.016, .09, .05), .004)
        k.box("paint", (s * 1.44, 1.545, 1.55), (.50, .12, 1.05), .014)
    k.box("paint", (0, y + .012, 2.10), (.15, .03, .80), .008)
    k.box("paint", (0, y + .018, 2.95), (.20, .04, .62), .010)
    # a tow rope along each side and a crowbar, a shovel
    for s in (L, R):
        p = bend([(s * 1.30, 1.49, -1.50), (s * 1.34, 1.505, -.9), (s * 1.50, 1.535, .1), (s * 1.50, 1.548, .85), (s * 1.28, 1.55, 1.0)], .25, 8)
        k.tube("rope", p, .019, 8)
        for q in (p[0], p[-1]):
            k.box("steel", q, (.07, .05, .13), .012)
        for z in (-1.2, .35):
            k.box("steel", (s * (1.325 if z < 0 else 1.50), 1.53 if z < 0 else 1.55, z), (.08, .03, .03), .005)
    k.rod("canvas", (1.66, 1.52, -1.35), (1.66, 1.545, .10), .016, 8)
    k.hull("steel", [(1.66 + x, 1.50 + d, z) for x, z in ((-.05, -1.62), (.05, -1.62), (-.085, -1.40), (.085, -1.40), (0, -1.68)) for d in (0, .012)], .002)


def stern(k):
    # the exhaust between two lamps, hooks, the plate, a telephone box, jerrycans
    k.box("black", (0, 1.34, 3.735), (1.50, .20, .03), .004)
    for i in range(7):
        k.box("steel", (0, 1.258 + .027 * i, 3.755), (1.48, .006, .034), .0015, rx(28))
    for x in (-.755, -.25, .25, .755):
        k.box("paint", (x, 1.34, 3.755), (.03, .235, .05), .006)
    for y in (1.225, 1.455):
        k.box("paint", (0, y, 3.755), (1.54, .03, .05), .006)
    for s in (L, R):
        k.box("paint", (s * 1.30, 1.33, 3.70), (.26, .14, .14), .012)
        k.box("lamp_rear", (s * 1.255, 1.33, 3.772), (.12, .075, .012), .004)
        k.box("lamp_front", (s * 1.375, 1.33, 3.772), (.05, .050, .010), .003)
        k.box("paint", (s * .74, .86, 3.64), (.09, .20, .18), .016, rx(-20))
        k.tube("steel", [Vector((s * .74, .84, 3.75)) + Vector((0, math.cos(t) * .075, math.sin(t) * .075)) for t in [math.tau * i / 14 for i in range(15)]], .020, 7)
    k.box("paint", (0, .84, 3.66), (.20, .16, .10), .014, rx(-20))
    k.lathe("steel", [(0, .035), (.10, .035), (.11, .075), (.15, .075)], (0, .84, 3.70), (0, 0, 1), 14, 0)
    k.box("plate", (-.0, 1.105, 3.752), (.50, .11, .012), .003)
    k.box("paint", (.56, 1.06, 3.74), (.17, .20, .10), .012)


def ring_of(pts, y, z0=RING[2]):
    return [(x, y, z) for x, z in pts]


def turret(k):
    k.node = "turret"
    y0, y1 = 1.56, 2.26
    # body: narrow in front, wide in the middle, a long bustle
    low = [(.62, -1.10), (1.30, -.62), (1.36, .50), (1.20, 2.10)]
    high = [(.56, -1.02), (1.10, -.52), (1.16, .50), (1.06, 2.14)]
    pts = []
    for s in (L, R):
        pts += [(s * x, y0, z) for x, z in low] + [(s * x, y1, z) for x, z in high]
        pts += [(s * (x + .10), 1.80, z) for x, z in low]
    k.hull("paint", pts, .018)
    k.lathe("paint", [(-.07, 1.09), (.04, 1.09)], (0, y0, RING[2]), (0, 1, 0), 56, 0)
    for s in (L, R):
        # cheeks: two arrow-shaped wedges in front, each in two blocks with a joint
        for (xa, za), (xb, zb) in (((.50, -2.02), (.98, -1.56)), ((.995, -1.545), (1.46, -.93))):
            back_a, back_b = (xa, za + .95), (xb, zb + .62)
            p = []
            for (x, z), (bx, bz) in (((xa, za), back_a), ((xb, zb), back_b)):
                top = 2.265 - max(bx - 1.0, 0) * .58
                p += [(s * x, 1.87, z), (s * x, 1.90, z), (s * bx, 1.60, bz - .28), (s * bx, top, bz - .10), (s * bx, 1.60, bz), (s * bx, top, bz)]
            k.hull("paint", p, .014)
        # side blocks with joints
        z = -.80
        for w in (.50, .50, .50):
            a, b = z + .007, z + w - .007
            k.hull("paint", [(s * x, y, q) for q in (a, b) for x, y in ((1.34, 1.60), (1.47, 1.66), (1.53, 1.87), (1.34, 2.20), (1.20, 2.245), (1.20, 1.60))], .012)
            k.bolts("paint", [(s * 1.455, 2.02, a + .08), (s * 1.455, 2.02, b - .08)], (s, .6, 0), .017, .012)
            z += w
        # smoke launchers: eight tubes in a fan
        base = Vector((s * 1.30, 2.00, .98))
        k.hull("paint", [(s * x, y, z) for x, y in ((1.24, 1.82), (1.38, 1.84), (1.38, 2.05), (1.22, 2.16)) for z in (.74, 1.46)], .010)
        for row in range(2):
            for i in range(4):
                d = Vector((s * (.62 + .18 * i), .34 + .10 * row, -1.0 + .30 * i)).normalized()
                a = Vector((s * 1.34, 1.90 + .125 * row, .82 + .17 * i))
                k.lathe("paint", [(0, .043), (.20, .043), (.20, .034), (.16, .034)], a, d, 12, 0)
                k.lathe("rubber", [(.165, .036), (.190, .030), (.190, 0)], a, d, 12, 0)
        # boxes along the bustle
        k.hull("paint", [(s * x, y, z) for x, y in ((1.20, 1.66), (1.44, 1.70), (1.44, 2.06), (1.12, 2.19)) for z in (1.52, 2.10)], .014)
        k.box("steel", (s * 1.448, 1.98, 1.81), (.016, .07, .09), .004)
        # aerials
        k.lathe("paint", [(0, .055), (.05, .055), (.07, .03), (.20, .026)], (s * .86, y1, 1.86), (0, 1, 0), 14, 0)
        k.rod("black", (s * .86, y1 + .18, 1.86), (s * .86, y1 + 1.55, 1.93), .0085, 6, 0, .004)
    roof(k, y1)
    basket(k, y0)


def periscopes(k, c, r, a0, a1, n):
    for i in range(n):
        a = math.radians(a0 + (a1 - a0) * i / max(n - 1, 1))
        m = Matrix.Rotation(-a, 3, "Y")
        p = Vector(c) + m @ Vector((0, 0, -r))
        k.box("black", p, (.145, .085, .075), .010, m)
        k.box("glass", p + m @ Vector((0, .008, -.036)), (.115, .044, .010), .003, m)


def roof(k, y):
    # the commander's cupola on the right
    c = Vector((.52, y, .62))
    k.lathe("paint", [(-.02, .43), (.05, .43), (.085, .40), (.085, 0)], c, (0, 1, 0), 36, 0)
    periscopes(k, c + Vector((0, .115, 0)), .36, 0, 315, 8)
    k.lathe("paint", [(.06, .285), (.15, .285), (.178, .25), (.178, 0)], c, (0, 1, 0), 32, 0)
    k.box("paint", c + Vector((0, .19, .02)), (.24, .022, .035), .006)
    k.box("paint", c + Vector((0, .14, .33)), (.26, .09, .10), .014)
    # the loader's hatch on the left
    d = Vector((-.54, y, .55))
    k.lathe("paint", [(-.02, .36), (.035, .36), (.05, .34), (.05, .30), (.07, .29), (.07, 0)], d, (0, 1, 0), 32, 0)
    k.box("paint", d + Vector((0, .05, .36)), (.30, .07, .10), .012)
    k.box("paint", d + Vector((.05, .085, -.05)), (.20, .022, .03), .006)
    periscopes(k, d + Vector((0, .05, 0)), .43, -28, 28, 2)
    # the commander's own sight: a drum that looks round
    e = Vector((-.48, y, -.30))
    k.lathe("paint", [(-.02, .20), (.05, .20), (.07, .165), (.16, .165)], e, (0, 1, 0), 28, 0)
    k.box("paint", e + Vector((0, .31, 0)), (.36, .31, .34), .026)
    k.box("black", e + Vector((-.06, .32, -.172)), (.17, .20, .012), .004)
    k.box("glass", e + Vector((-.06, .32, -.180)), (.145, .175, .010), .003)
    k.box("glass", e + Vector((.095, .36, -.174)), (.07, .07, .012), .003)
    k.box("paint", e + Vector((0, .478, -.07)), (.37, .018, .26), .005)
    # the gunner's sight with its doors, set into the roof on the right
    g = Vector((.60, y, -.42))
    k.box("paint", g + Vector((0, .09, .05)), (.40, .24, .46), .020)
    k.box("black", g + Vector((0, .10, -.186)), (.32, .165, .012), .004)
    k.box("glass", g + Vector((-.06, .10, -.194)), (.17, .135, .010), .003)
    k.box("glass", g + Vector((.10, .10, -.194)), (.08, .10, .010), .003)
    for s in (-1, 1):
        k.box("paint", g + Vector((s * .225, .10, -.245)), (.014, .18, .13), .004, ry(s * 16))
    # a machine gun on a mount that is worked from inside
    w = Vector((.02, y, .80))
    k.lathe("paint", [(-.01, .15), (.06, .15), (.08, .10), (.22, .09)], w, (0, 1, 0), 22, 0)
    k.box("paint", w + Vector((-.13, .36, .04)), (.035, .30, .36), .010)
    k.box("paint", w + Vector((.13, .36, .04)), (.035, .30, .36), .010)
    k.box("black", w + Vector((0, .40, .02)), (.13, .15, .62), .014)
    k.lathe("steel", [(0, .030), (.30, .030), (.31, .019), (.92, .017), (.92, .029), (1.02, .029), (1.02, .010)], w + Vector((0, .41, -.28)), (0, 0, -1), 14, 0)
    k.box("paint", w + Vector((.245, .33, .02)), (.18, .22, .34), .012)
    k.box("paint", w + Vector((-.235, .42, -.02)), (.15, .17, .26), .014)
    k.box("glass", w + Vector((-.235, .42, -.156)), (.11, .11, .010), .003)
    # the wind mast, lifting eyes, seams
    k.lathe("paint", [(0, .04), (.06, .04), (.08, .018), (.46, .016), (.47, .034), (.56, .034)], (-.02, y, 1.95), (0, 1, 0), 12, 0)
    for x, z in ((-.92, -.20), (.95, .05), (-.88, 1.55), (.88, 1.55)):
        k.tube("paint", [Vector((x, y - .01, z)) + Vector((0, math.sin(t) * .07, math.cos(t) * .07)) for t in [math.pi * i / 8 for i in range(9)]], .015, 7)
    k.box("paint", (-.10, y + .012, 1.45), (.86, .028, .56), .010)
    k.bolts("paint", [(-.10 + x, y + .026, 1.45 + z) for x in (-.38, 0, .38) for z in (-.23, .23)], (0, 1, 0), .015, .010)
    k.box("paint", (.15, y + .010, -.52), (.34, .022, .52), .008)


def basket(k, y0):
    # the rack behind, with what the crew carries
    xs, za, zb = 1.20, 2.10, 2.66
    for y in (1.66, 1.88, 2.12):
        k.tube("paint", bend([(-xs, y, za - .05), (-xs, y, zb), (xs, y, zb), (xs, y, za - .05)], .12), .014, 7)
    for i in range(9):
        x = -xs + .12 + (2 * xs - .24) * i / 8
        k.rod("paint", (x, 1.66, zb), (x, 2.12, zb), .010, 6, 0)
        k.rod("paint", (x, 1.66, za - .05), (x, 1.66, zb), .010, 6, 0)
    for s in (L, R):
        k.rod("paint", (s * xs, 1.66, 2.38), (s * xs, 2.12, 2.38), .010, 6, 0)
    for x, w, r, y in ((-.72, .78, .15, 1.83), (.08, .62, .13, 1.81), (-.35, .9, .11, 2.05)):
        k.lathe("canvas", [(0, r * .75), (.03, r), (w - .03, r), (w, r * .75)], (x - w / 2, y, 2.37), (1, 0, 0), 16, 0)
        for t in (.25, .75):
            k.lathe("black", [(0, r + .006), (.035, r + .006)], (x - w / 2 + w * t, y, 2.37), (1, 0, 0), 16, 0)
    for x in (.62, .84):
        k.box("paint", (x, 1.87, 2.38), (.17, .40, .34), .024)
        k.box("paint", (x, 2.085, 2.38), (.04, .035, .20), .008)
        k.lathe("steel", [(0, .035), (.03, .035)], (x, 2.06, 2.27), (0, 1, 0), 10, 0)
    k.box("canvas", (1.04, 1.80, 2.38), (.20, .26, .42), .05)


def gun(k):
    k.node = "gun"
    y, z = TRUNNION[1], TRUNNION[2]
    # the shield that goes up and down with it
    k.hull("paint", [(s * x, y + h, z + q) for s in (L, R) for x, h, q in ((.46, -.30, .12), (.46, .30, .12), (.46, -.27, -.30), (.46, .24, -.30), (.27, -.17, -.88), (.27, .17, -.88))], .018)
    k.bolts("paint", [(s * .33, y + h, z - .58) for s in (L, R) for h in (.245,)], (0, 1, -.3), .018, .014)
    k.lathe("canvas", [(0, .20), (.05, .215), (.10, .185), (.15, .205), (.20, .17)], (0, y, z - .86), (0, 0, -1), 22, 0)
    k.lathe("black", [(0, .045), (.05, .045), (.05, .020), (.30, .018)], (.20, y + .03, z - .86), (0, 0, -1), 12, 0)
    k.node = "barrel"
    a = z - .80
    prof = [(0, .125), (.34, .125), (.35, .112)]
    s = .35
    for i in range(3):                                  # sleeves that keep the heat even, with their clamps
        prof += [(s + .01, .110), (s + .62, .107), (s + .625, .118), (s + .665, .118), (s + .67, .104)]
        s += .67
        if i == 0:                                      # the fume extractor
            prof += [(s + .05, .118), (s + .10, .158), (s + .62, .158), (s + .70, .110)]
            s += .70
    long = a - MUZZLE
    prof += [(s + .02, .098), (long - .50, .092), (long - .46, .104), (long - .42, .104), (long - .40, .094), (long - .36, .122), (long - .015, .122), (long, .112), (long, .062), (long - .55, .060)]
    k.lathe("paint", prof, (0, y, a), (0, 0, -1), 26, 0)
    # the slots of the muzzle brake, and the mirror for the sight
    for s2 in (L, R):
        for q in (.10, .215):
            k.box("black", (s2 * .100, y, MUZZLE + q), (.060, .135, .070), .004)
    k.box("paint", (0, y + .135, MUZZLE + .43), (.06, .065, .10), .008)
    k.lathe("black", [(.0, .0605), (.3, .0605)], (0, y, MUZZLE + .012), (0, 0, 1), 18, 0)


def wheels(k):
    """One of each on the right side about its own middle; the game sets them in their places."""
    k.node = "road"
    r = ROAD_R
    for x in (-.145, .145):                             # two discs with a gap for the links' teeth
        o = 1 if x > 0 else -1
        k.lathe("rubber", [(-.075, r - .055), (-.075, r - .012), (-.060, r), (.060, r), (.075, r - .012), (.075, r - .055)], (x, 0, 0), (1, 0, 0), 40, 0, ring=True)
        p = [(-.070, r - .05), (.066 * 1, r - .05), (.066, r - .085), (.030, r - .10), (.012, .15), (.050, .12), (.050, 0)]
        k.lathe("paint", [(q * o, w) for q, w in p], (x, 0, 0), (1, 0, 0), 40, 0)
        if o > 0:
            for i in range(8):
                a = math.tau * (i + .5) / 8
                k.lathe("black", [(0, .030), (.006, .030)], (x + .016, math.cos(a) * .195, math.sin(a) * .195), (1, 0, 0), 12, 0)
    k.lathe("paint", [(.14, .105), (.235, .100), (.262, .078), (.262, 0)], (0, 0, 0), (1, 0, 0), 24, 0)
    k.bolts("steel", [(.192, math.cos(a) * .125, math.sin(a) * .125) for a in [math.tau * i / 10 for i in range(10)]], (1, 0, 0), .014, .016)
    k.lathe("steel", [(-.20, .07), (.15, .07)], (0, 0, 0), (1, 0, 0), 14, 0)
    k.node = "idler"
    r = IDLER[2]
    for x in (-.145, .145):
        k.lathe("steel", [(-.07, r - .03), (-.07, r), (.07, r), (.07, r - .03), (.02, r - .06), (.02, .09), (.06, .08), (.06, 0)], (x, 0, 0), (1, 0, 0), 36, 0)
    k.lathe("paint", [(.14, .09), (.23, .08), (.245, 0)], (0, 0, 0), (1, 0, 0), 20, 0)
    k.node = "sprocket"
    r = SPROCKET[2]
    teeth = 13
    for x in (-.225, .225):
        pts = []
        for i in range(teeth):
            for f, q in ((-.30, r - .030), (-.13, r + .050), (.13, r + .050), (.30, r - .030)):
                a = math.tau * (i + f) / teeth
                pts.append((math.sin(a) * q, math.cos(a) * q))
        k.prism("steel", pts, x - .022, x + .022, .004)
    k.lathe("steel", [(-.20, r - .07), (.20, r - .07)], (0, 0, 0), (1, 0, 0), 28, 0)
    k.lathe("paint", [(.24, .19), (.275, .17), (.285, 0)], (0, 0, 0), (1, 0, 0), 26, 0)
    k.bolts("steel", [(.246, math.cos(a) * .215, math.sin(a) * .215) for a in [math.tau * i / 12 for i in range(12)]], (1, 0, 0), .014, .014)
    k.node = "shoe"
    # one link; y = 0 is where the wheels roll, the ground is at -SHOE, z along the track
    w, p = TRACK_W, PITCH
    for s in (L, R):
        k.box("steel", (s * .145, -.022, 0), (.265, .034, p * .78), .006)
        k.box("rubber", (s * .145, -.058, 0), (.235, .042, p * .62), .010)
        k.box("steel", (s * (w / 2 - .018), -.026, p * .5), (.036, .046, .085), .008)
    k.hull("steel", [(x, y, z) for x, y, z in ((-.024, -.03, -.05), (.024, -.03, -.05), (-.024, -.03, .05), (.024, -.03, .05), (-.011, .078, -.018), (.011, .078, -.018), (-.011, .078, .018), (.011, .078, .018))], .004)
    for z in (-p * .5,):
        k.rod("steel", (-w / 2, -.026, z), (w / 2, -.026, z), .017, 8, 0)


def build():
    k = Kit(MATS)
    hull(k)
    turret(k)
    gun(k)
    wheels(k)
    return k
