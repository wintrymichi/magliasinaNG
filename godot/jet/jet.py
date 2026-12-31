"""Builds the jet: `build()` returns the objects, named as the game wants them (godot/jet/README.md)."""
import math

import bpy
import numpy as np

import materials as M
import plan
import shapes as s

K = 96


def uv_all(o, region_of):
    """Lays the painted faces on the picture. region_of(centre, normal) -> region of plan.SPOTS."""
    me = o.data
    lay = me.uv_layers.active or me.uv_layers.new(name="UVMap")
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    P = np.stack([co[:, 0], co[:, 2], -co[:, 1]], 1).astype(float)
    names = [m.name for m in me.materials]
    for f in me.polygons:
        ids = list(f.vertices)
        c = P[ids].mean(0)
        n = (f.normal.x, f.normal.z, -f.normal.y)
        if names[f.material_index] != "skin":
            continue
        q = plan.place(region_of(c, n), P[ids], c) / plan.SIZE
        for li, t in zip(f.loop_indices, q):
            lay.data[li].uv = t


def foil(stations, n_span=2, k=44):
    """Rings of a thin symmetrical wing section, along the span."""
    st = np.array(stations, float)
    xs = [st[0, 0]]
    for a, b in zip(st[:-1, 0], st[1:, 0]):
        xs += list(np.linspace(a, b, n_span + 1)[1:])
    t = (1 - np.cos(np.linspace(0, np.pi, k // 2 + 1))) / 2
    rings = []
    for x in xs:
        le, te, y, thick = (np.interp(x, st[:, 0], st[:, i]) for i in (1, 2, 3, 4))
        c = te - le
        h = 5 * thick * c * (.2969 * np.sqrt(t) - .1260 * t - .3516 * t ** 2 + .2843 * t ** 3 - .1015 * t ** 4)
        h = np.maximum(h, .0028) * (t > 0)
        up = np.stack([np.full_like(t, x), y + h, le + c * t], 1)
        low = np.stack([np.full_like(t, x), y - h, le + c * t], 1)[::-1]
        rings.append(np.concatenate([up, low[:-1]]))
    # a rounded tip
    a, b = rings[-1], rings[-2]
    mid = a.mean(0)
    for out, flat, short in ((.022, .75, .992), (.036, .30, .975)):
        r = a.copy()
        r[:, 0] += out
        r[:, 1] = mid[1] + (a[:, 1] - mid[1]) * flat
        r[:, 2] = mid[2] + (a[:, 2] - mid[2]) * short
        rings.append(r)
    return rings


def up_down(top, low):
    return lambda c, n: top if n[1] >= 0 else low


def split(o, outline, name, axis="y", gap=.007, low=-1, high=6):
    """Cuts the part inside `outline` off as an object of its own, with a gap round it."""
    dark = M.make("gap")
    c = np.mean(outline, 0)
    q = np.asarray(outline, float)
    d = q - c
    inner = q - d / np.linalg.norm(d, axis=1)[:, None] * gap
    part = s.cut(s.copy(o, name), s.prism("c", inner, low, high, axis, dark), "INTERSECT")
    s.cut(o, s.prism("c", q, low, high, axis, dark))
    return part


def fuselage():
    zs = np.unique(np.concatenate([[-7.42, -7.40, -7.35, -7.28, -7.2], np.linspace(-7.1, 5.6, 100)]))
    rings = [s.ring(*plan.fuse(z), K, z=z) for z in zs]
    o = s.tube("body", rings, [M.make("skin")])
    return o


def intake(dark):
    f = s.curve(plan.INTAKE)

    def rings(inset, zs, turn=0.0):
        out = []
        for z in zs:
            x0, w, top, mid, bot, p = f(z)
            r = s.ring(w - inset, top - inset, mid, bot + inset, p, 64, x0 - turn * max(z + 1.6, 0) ** 2, z)
            # the mouth is cut back at the bottom and outside, which leads the air in
            k = np.clip((-z - .6) / 1.75, 0, 1) ** 1.5
            r[:, 2] += k * (-.62 * (r[:, 1] - 1.84) + .22 * (r[:, 0] - x0))
            out.append(r)
        return out
    zs = np.linspace(-2.35, 3.3, 44)
    body = rings(0, zs)
    lip = [rings(.034, [-2.33])[0], rings(.012, [-2.36])[0]]
    o = s.tube("intake", lip + body, [M.make("skin")])
    hole = s.tube("hole", rings(.034, np.concatenate([[-2.7], np.linspace(-2.3, .9, 16)]), .05), [dark])
    s.cut(o, hole)
    # the face of the compressor, deep inside
    return o


def boom():
    f = s.curve(plan.BOOM)
    rings = []
    for z in np.linspace(.9, 5.95, 36):
        x0, w, top, mid, bot, p = f(z)
        rings.append(s.ring(w, top, mid, bot, p, 32, x0, z))
    return s.tube("boom", rings, [M.make("skin")])


def canopy():
    """Glass and frame, and the outline of the sill for the hole under it."""
    f = s.curve(plan.CANOPY)
    zs = np.unique(np.concatenate([np.linspace(-5.02, -.45, 60), [-4.02, -3.94, -1.92, -1.84]]))
    n = 40
    rings, sill = [], []
    for z in zs:
        w, top = f(z)
        fw, ftop, fmid, fbot, fp = plan.fuse(z)
        skin_y = lambda x: fmid + (ftop - fmid) * max(1 - min(abs(x) / fw, 1) ** fp, 0) ** (1 / fp)
        base = skin_y(w) - .03
        a = np.linspace(0, np.pi, n)
        x, y = w * np.cos(a), base + (top - base) * np.sin(a) ** .92
        rings.append(np.stack([x, y, np.full(n, z)], 1))
        sill.append(w)
    R = np.array(rings)

    def mat(i, j):
        zc, jj = (zs[i] + zs[i + 1]) / 2, min(j, n - 2 - j)
        if zc > -1.88 or zc < -4.86:
            return 0
        if jj < 3 or -4.02 < zc < -3.94 or zc > -1.92:
            return 0
        return 1
    o = s.tube("canopy_all", R, [M.make("skin"), M.make("canopy")], mat, closed=False, caps=False)
    import bmesh
    b = bmesh.new()
    b.from_mesh(o.data)
    b.normal_update()
    if sum(x.normal.z for x in b.faces) < 0:
        bmesh.ops.reverse_faces(b, faces=b.faces)
    b.to_mesh(o.data)
    b.free()
    glass = s.copy(o, "canopy_glass")
    s.keep_faces(glass, lambda c, n_, m: m == "canopy")
    s.keep_faces(o, lambda c, n_, m: m == "skin")
    m = o.modifiers.new("t", "SOLIDIFY")
    m.thickness, m.offset = .022, -1
    s.apply(o)
    o.name = "canopy_frame"
    # behind the glass the frame is a closed spine: it stays with the body
    zz = np.linspace(-4.72, -1.95, 24)
    w = np.array([f(z)[0] for z in zz]) - .055
    hole = np.concatenate([np.stack([w, zz], 1), np.stack([-w, zz], 1)[::-1]])
    return o, glass, hole


def seat_and_pilot():
    dark, cloth, metal = M.make("dash"), M.make("cloth"), M.make("alu")
    out = []
    # the seat, leaning back
    out.append(s.box("seat", (0, 1.80, -2.62), (.42, .12, .46), dark, .03))
    b = s.box("back", (0, 0, 0), (.40, .92, .13), dark, .03)
    b.rotation_euler = (math.radians(-17), 0, 0)
    b.location = s.to_b((0, 2.22, -2.30))
    out.append(b)
    h = s.box("head", (0, 0, 0), (.30, .24, .14), cloth, .035)
    h.rotation_euler = (math.radians(-17), 0, 0)
    h.location = s.to_b((0, 2.70, -2.19))
    out.append(h)
    for x in (-.17, .17):
        out.append(s.rod("rail", (x, 1.62, -2.42), (x, 2.80, -2.06), .018, metal, 12))
    # handles between the knees, black and yellow in the real world: ours yellow
    out.append(s.rod("pull", (-.07, 1.93, -2.86), (.07, 1.93, -2.86), .012, M.make("yellow"), 12))
    seat = s.join("seat", out)

    suit, helmet, visor, strap = M.make("suit"), M.make("helmet"), M.make("visor"), M.make("strap")
    p = []

    def ball(name, at, r, mat, scale=(1, 1, 1), k=28):
        a = np.linspace(-np.pi / 2, np.pi / 2, k // 2)
        o = s.turned(name, [(math.sin(q), max(math.cos(q), .001)) for q in a], (0, 0, 0), "y", [mat], k=k)
        o.data.shade_smooth()
        o.scale = (r * scale[0], r * scale[2], r * scale[1])
        o.location = s.to_b(at)
        return o
    p.append(ball("torso", (0, 2.17, -2.44), .30, suit, (.70, .95, .55)))
    p.append(ball("vest", (0, 2.21, -2.49), .27, strap, (.72, .80, .58)))
    p.append(ball("hips", (0, 1.95, -2.56), .22, suit, (.85, .6, .8)))
    for x in (-1, 1):
        p.append(s.rod("thigh", (x * .10, 1.95, -2.55), (x * .15, 2.04, -3.02), .078, suit, 16, .062))
        p.append(s.rod("shin", (x * .15, 2.03, -3.02), (x * .13, 1.72, -3.38), .058, suit, 16, .05))
        p.append(ball("knee", (x * .15, 2.035, -3.02), .066, suit))
        p.append(ball("shoulder", (x * .19, 2.36, -2.42), .085, suit))
        p.append(ball("boot", (x * .13, 1.70, -3.42), .075, dark, (.8, .8, 1.5)))
        hand = (.27, 2.02, -2.92) if x > 0 else (-.29, 2.02, -2.86)
        elbow = (x * .285, 2.09, -2.56)
        p.append(s.rod("arm", (x * .20, 2.36, -2.42), elbow, .056, suit, 14, .05))
        p.append(s.rod("fore", elbow, hand, .048, suit, 14, .036))
        p.append(ball("elbow", elbow, .052, suit))
        p.append(ball("hand", hand, .048, dark, (.9, .9, 1.2)))
    p.append(s.rod("neck", (0, 2.40, -2.46), (0, 2.52, -2.50), .055, suit, 16))
    p.append(ball("skull", (0, 2.625, -2.515), .138, helmet, (.92, 1.0, 1.08)))
    p.append(ball("visor", (0, 2.625, -2.545), .131, visor, (.90, .62, 1.06)))
    p.append(ball("mask", (0, 2.545, -2.635), .062, dark, (.85, .9, .9)))
    p.append(s.rod("hose", (0, 2.52, -2.66), (.07, 2.30, -2.63), .017, dark, 10))
    pilot = s.join("pilot", p)
    for o in (seat, pilot):
        s.active(o)
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    return seat, pilot


def cockpit():
    dash, metal = M.make("dash"), M.make("alu")
    out = []
    # panel under the coaming
    panel = s.prism("panel", [(1.70, -3.62), (2.40, -3.50), (2.47, -3.62), (2.44, -4.05), (1.70, -4.05)], -.36, .36, "x", dash)
    out.append(panel)
    hood = s.prism("hood", [(-.37, -3.46), (.37, -3.46), (.31, -4.15), (.16, -4.55), (-.16, -4.55), (-.31, -4.15)], 2.425, 2.45, "y", M.make("cloth"))
    out.append(hood)
    for x in (-1, 1):
        out.append(s.box("console", (x * .335, 1.86, -2.85), (.15, .22, 1.25), dash, .015))
        for i in range(7):
            out.append(s.box("switch", (x * (.31 + .05 * (i % 2)), 1.985, -2.45 - .11 * i), (.018, .03, .018), metal))
    out.append(s.rod("stick", (.27, 1.95, -2.98), (.27, 2.07, -2.96), .019, M.make("black"), 14, .025))
    out.append(s.rod("throttle", (-.29, 1.95, -2.92), (-.29, 2.05, -2.90), .022, M.make("black"), 14, .03))
    inside = s.join("cockpit", out)

    def pane(name, x, y, w, h, mat, off=.004):
        """A thin plate on the panel's leaning front."""
        a, b = np.array([1.70, -3.62]), np.array([2.40, -3.50])
        at = lambda yy: a + (b - a) * (yy - a[0]) / (b[0] - a[0])
        q = [(x - w / 2, *at(y - h / 2)), (x + w / 2, *at(y - h / 2)), (x + w / 2, *at(y + h / 2)), (x - w / 2, *at(y + h / 2))]
        v = [(p[0], p[1], p[2] + off) for p in q]
        o = s.mesh(name, v, [(0, 1, 2, 3)], [mat], uvs=[(0, 0), (1, 0), (1, 1), (0, 1)], smooth=False)
        return o
    # the three screens have a picture that the game draws: uv 0..1 on each
    screens = [pane("screen_l", -.215, 2.19, .19, .21, M.make("screen_l")), pane("screen_m", 0, 2.14, .20, .23, M.make("screen_m")),
               pane("screen_r", .215, 2.19, .19, .21, M.make("screen_r"))]
    frames = [pane("frame%d" % i, x, y, w, h, M.make("black"), .002) for i, (x, y, w, h) in
              enumerate(((-.215, 2.19, .212, .232), (0, 2.14, .222, .252), (.215, 2.19, .212, .232)))]
    inside = s.join("cockpit", [inside] + frames + screens)
    # head-up display: a leaning pane, clear, on a foot; the game writes on it
    g = s.mesh("hud_glass", [(-.115, 2.46, -3.82), (.115, 2.46, -3.82), (.095, 2.70, -3.66), (-.095, 2.70, -3.66)], [(0, 1, 2, 3)],
               [M.make("hud")], uvs=[(0, 0), (1, 0), (1, 1), (0, 1)], smooth=False)
    foot = [s.box("hudfoot", (0, 2.455, -3.83), (.25, .035, .14), M.make("black"), .008)]
    for x in (-1, 1):
        foot.append(s.rod("hudarm", (x * .119, 2.455, -3.825), (x * .099, 2.70, -3.662), .0045, M.make("black"), 8))
    return s.join("cockpit", [inside] + foot), g


def nozzle():
    """Petals that open with the afterburner: the shape key "open"."""
    n = 18
    verts, faces, wide = [], [], []
    outer = [(5.58, .625), (5.85, .610), (6.15, .570), (6.45, .505), (6.62, .462)]
    inner = [(6.62, .447), (6.45, .478), (6.15, .505), (5.85, .515), (5.58, .52)]
    openr = lambda z, r: r + max(z - 5.62, 0) * .135
    fm = []
    for i in range(n):
        a0, a1 = (i + .035) / n * 2 * math.pi, (i + .965) / n * 2 * math.pi
        base = len(verts)
        cols = [a0, a0 + (a1 - a0) / 3, a0 + (a1 - a0) * 2 / 3, a1]
        for z, r in outer + inner:
            for j, a in enumerate(cols):
                verts.append((math.cos(a) * r, 1.87 + math.sin(a) * r, z))
                q = openr(z, r)
                wide.append((math.cos(a) * q, 1.87 + math.sin(a) * q, z))
        m = len(outer + inner)
        for k in range(m):
            for j in range(3):
                a, b = base + k * 4 + j, base + ((k + 1) % m) * 4 + j
                faces.append((a, a + 1, b + 1, b))
                fm.append(0 if k < 4 else 1)
        for j, side in ((0, 1), (3, -1)):
            f = [base + k * 4 + j for k in range(m)]
            faces.append(f if side > 0 else f[::-1])
            fm.append(1)
    o = s.mesh("nozzle", verts, faces, [M.make("burnt"), M.make("soot")], fm)
    s.outward(o)
    s.sharp(o, 32)
    o.shape_key_add(name="Basis")
    k = o.shape_key_add(name="open")
    for i, v in enumerate(s.to_b(wide)):
        k.data[i].co = v
    k.value = 0
    # inside: the pipe with its rings, the flame holder and the end of the turbine
    pipe = [(6.05, .50), (5.6, .53), (5.0, .53), (4.2, .50), (3.6, .47), (3.6, .001)]
    inside = s.turned("pipe", pipe, (0, 1.87, 0), "z", [M.make("soot")], k=40)
    s.active(inside)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.flip_normals()
    bpy.ops.object.mode_set(mode="OBJECT")
    parts = [inside]
    for r in (.17, .34):
        parts.append(s.turned("holder", [(4.40, r), (4.47, r + .02), (4.47, r - .02), (4.40, r)], (0, 1.87, 0), "z", [M.make("burnt")], k=40))
    parts.append(s.turned("cone", [(3.62, .20), (4.0, .16), (4.3, .02), (4.31, .001)], (0, 1.87, 0), "z", [M.make("burnt")], k=32))
    for i in range(8):
        a = i / 8 * 2 * math.pi
        parts.append(s.rod("spoke", (math.cos(a) * .15, 1.87 + math.sin(a) * .15, 4.44), (math.cos(a) * .5, 1.87 + math.sin(a) * .5, 4.44), .012, M.make("burnt"), 8))
    return o, s.join("pipe", parts)


def tyre(at, r, w):
    """Wheel with a proper tyre; turns about x."""
    rim = r * .56
    prof = [(-w * .36, rim), (-w * .47, rim + .02), (-w * .5, r * .80), (-w * .42, r * .95), (-w * .25, r * .995), (0, r),
            (w * .25, r * .995), (w * .42, r * .95), (w * .5, r * .80), (w * .47, rim + .02), (w * .36, rim), (-w * .36, rim)]
    t = s.turned("t", prof, at, "x", [M.make("tyre")], k=56)
    groove = [s.turned("g", [(x - .006, r * .985), (x + .006, r * .985), (x + .006, r * 1.003), (x - .006, r * 1.003), (x - .006, r * .985)], at, "x",
                       [M.make("gap")], k=56) for x in (-w * .2, 0, w * .2)]
    hub = [(-w * .30, .001), (-w * .30, rim * .35), (-w * .22, rim * .42), (-w * .22, rim * .82), (-w * .36, rim * .92), (-w * .36, rim + .004),
           (w * .36, rim + .004), (w * .36, rim * .92), (w * .22, rim * .82), (w * .22, rim * .42), (w * .30, rim * .35), (w * .30, .001)]
    h = s.turned("h", hub, at, "x", [M.make("white")], k=40)
    bolts = []
    for i in range(9):
        a = i / 9 * 2 * math.pi
        y, z = at[1] + math.cos(a) * rim * .62, at[2] + math.sin(a) * rim * .62
        bolts.append(s.rod("b", (at[0] - w * .235, y, z), (at[0] + w * .235, y, z), rim * .09, M.make("soot"), 10))
    return s.join("wheel", [t, h] + groove + bolts)


def gear():
    """Legs with their wheels, each a node at its hinge."""
    white, chrome, dark = M.make("white"), M.make("chrome"), M.make("black")
    out = {}
    # nose: one wheel, folds forwards
    top, foot = (0, 1.42, -3.45), (0, .29, -3.62)
    p = [s.rod("a", top, (0, .82, -3.54), .062, white), s.rod("b", (0, .84, -3.537), (0, .46, -3.595), .042, chrome),
         s.rod("c", (0, 1.30, -3.47), (0, 1.02, -3.02), .026, white, 14), s.rod("d", (-.16, 1.40, -3.45), (.16, 1.40, -3.45), .05, white),
         s.rod("lamp", (0, .98, -3.60), (0, .98, -3.70), .075, white, 20, .085), s.rod("lampglass", (0, .98, -3.70), (0, .98, -3.706), .078, M.make("lamp"), 20)]
    for x in (-1, 1):
        p.append(s.rod("fork", (x * .10, .50, -3.60), (x * .10, .27, -3.62), .024, white, 12))
        p.append(s.rod("link", (x * .035, .80, -3.45), (x * .02, .62, -3.40), .012, white, 8))
    p.append(s.rod("bridge", (-.12, .49, -3.595), (.12, .49, -3.595), .034, white, 14))
    p.append(s.rod("axle", (-.13, .29, -3.62), (.13, .29, -3.62), .026, chrome, 14))
    leg = s.join("gear_nose", p)
    wh = tyre(foot, .29, .155)
    out["gear_nose"] = (s.pivot(leg, top), s.pivot(wh, foot))
    # main, the right one: goes out and down from the side of the fuselage, folds forwards
    top, foot = (1.02, 1.50, 1.20), (1.56, .37, 1.32)
    p = [s.rod("a", top, (1.36, .86, 1.27), .082, white), s.rod("b", (1.35, .88, 1.27), (1.405, .40, 1.32), .055, chrome),
         s.rod("c", (1.30, .98, 1.25), (.86, 1.34, 1.62), .034, white, 14), s.rod("d", (1.02, 1.48, 1.02), (1.02, 1.48, 1.38), .065, white),
         s.rod("e", (1.32, .92, 1.38), (1.38, .62, 1.46), .016, white, 10), s.rod("f", (1.38, .62, 1.46), (1.40, .42, 1.40), .016, white, 10),
         s.rod("axle", (1.36, .37, 1.32), (1.66, .37, 1.32), .036, chrome, 16), s.rod("brake", (1.415, .37, 1.32), (1.47, .37, 1.32), .13, dark, 24),
         s.rod("pipe", (1.09, 1.36, 1.29), (1.40, .52, 1.40), .009, dark, 8)]
    leg = s.join("gear_right", p)
    wh = tyre(foot, .37, .225)
    out["gear_right"] = (s.pivot(leg, top), s.pivot(wh, foot))
    return out


def build():
    skin, dark, bay = M.make("skin"), M.make("gap"), M.make("bay")
    parts = {}
    body = fuselage()
    frame, glass, hole = canopy()
    # everything that is one hull is joined by cutting, so that nothing shines through
    inta = intake(M.make("duct"))
    intr = s.copy(inta, "intr")
    inta_l = s.mirrored(inta, "intl")
    bo = boom()
    bo_l = s.mirrored(bo, "bl")
    side = lambda c, n: ("intake_r" if c[0] > 0 else "intake_l") if abs(n[0]) > .70 else ("intake_top" if n[1] > 0 else "intake_low")
    for o in (intr, inta_l):
        uv_all(o, side)
    for o in (bo, bo_l):
        uv_all(o, lambda c, n: "boom_side" if abs(n[0]) > .75 else "boom_top")
    bpy.data.objects.remove(inta, do_unlink=True)

    # cockpit hole, gear bays and their doors
    s.cut(body, s.prism("tub", hole, 1.60, 3.2, "y", M.make("tub")))
    doors = {}
    nose_bay = [(-.21, -4.42), (.21, -4.42), (.21, -3.22), (-.21, -3.22)]
    for name, q in (("door_nose_l", [(-.21, -4.42), (-.003, -4.42), (-.003, -3.22), (-.21, -3.22)]),
                    ("door_nose_r", [(.003, -4.42), (.21, -4.42), (.21, -3.22), (.003, -3.22)])):
        d = s.cut(s.copy(body, name), s.prism("c", q, .8, 1.60, "y", dark), "INTERSECT")
        s.keep_faces(d, lambda c, n, m: m == "skin")
        doors[name] = d
    s.cut(body, s.prism("c", nose_bay, .8, 1.585, "y", bay))
    # the mains' bays reach over fuselage and intake: both are cut, one door covers it
    main = [(.62, -.02), (1.40, -.02), (1.40, 1.52), (.62, 1.52)]
    for o, sg in ((intr, 1), (inta_l, -1)):
        q = [(sg * a, b) for a, b in main]
        d1 = s.cut(s.copy(o, "d1"), s.prism("c", q, .8, 1.52, "y", dark), "INTERSECT")
        s.keep_faces(d1, lambda c, n, m: m == "skin" and n[1] < .1 and abs(c[0]) > .5)
        doors["door_right" if sg > 0 else "door_left"] = d1
        s.cut(o, s.prism("c", q, .8, 1.62, "y", bay))
        s.cut(body, s.prism("c", q, .8, 1.62, "y", bay))
    # the pipe goes into the tail
    s.cut(body, s.rod("c", (0, 1.87, 4.6), (0, 1.87, 5.7), .60, M.make("soot"), 48))
    uv_all(body, lambda c, n: "fuse")
    for n, d in doors.items():
        if "nose" in n:
            uv_all(d, lambda c, n: "fuse")
        else:
            uv_all(d, side)
        m = d.modifiers.new("t", "SOLIDIFY")
        m.thickness, m.offset = .025, -1
        s.apply(d)
        s.sharp(d, 35)
        x0 = min((v.co.x for v in d.data.vertices), key=lambda x: -abs(x))
        ys = [v.co.z for v in d.data.vertices if abs(v.co.x - x0) < .03]
        zs = [-v.co.y for v in d.data.vertices]
        s.pivot(d, (x0, float(np.mean(ys)), (min(zs) + max(zs)) / 2))
        parts[n] = d

    # wings with flap and aileron
    wing = s.tube("wing_right", foil(plan.WING, 6), [skin])
    te = lambda x: float(np.interp(x, [.8, 2.6, 4.62], [4.10, 4.10, 3.92]))
    hinge = lambda x: float(np.interp(x, [.8, 2.6, 4.62], [3.22, 3.26, 3.50]))
    flaps = {}
    for name, a, b in (("flap", 1.30, 2.62), ("aileron", 2.66, 4.18)):
        q = [(a, hinge(a)), (b, hinge(b)), (b, te(b) + .3), (a, te(a) + .3)]
        flaps[name + "_right"] = split(wing, q, name + "_right")
        flaps[name + "_right"]["hinge"] = ((a + b) / 2, 1.99, (hinge(a) + hinge(b)) / 2)
    # the pods at the tips: they draw the smoke at an air show
    zt = np.linspace(0, 1, 26)
    pod = [s.ring(max(.075 * math.sin(min(t * 4, 1) * math.pi / 2) * (1 if t < .72 else 1 - ((t - .72) / .28) ** 2 * .55), .002), 1.95 + .075, 1.95, 1.95 - .075, 2, 24, 4.68, 1.95 + t * 2.35)
           for t in zt]
    pod = [np.stack([r[:, 0], 1.95 + (r[:, 1] - 1.95) * (np.ptp(r[:, 0]) / .15), r[:, 2]], 1) for r in pod]
    pod = s.tube("pod", pod, [M.make("accent")])
    canard = s.tube("canard_right", foil(plan.CANARD, 3, 36), [skin])
    uv_all(canard, up_down("canard_top", "canard_low"))
    for o in [wing] + list(flaps.values()):
        uv_all(o, up_down("wing_top", "wing_low"))
        s.sharp(o, 40)
    s.sharp(canard, 40)
    canard["hinge"] = (1.30, 2.26, -1.42)
    wing = s.join("wing_right", [wing, pod])

    # fins, built upright and then leaned out
    from mathutils import Matrix
    def fin(sign):
        o = s.tube("fin", [np.stack([r[:, 1], r[:, 0], r[:, 2]], 1) for r in foil(plan.FIN, 5)], [skin])
        s.outward(o)
        h = lambda y: (4.72 + (y - 0) * (5.45 - 4.72) / 2.25)
        q = [(.10, h(.10)), (1.72, h(1.72)), (1.72, 6.2), (.10, 6.2)]
        r = split(o, q, "rudder", "x", low=-1, high=1)
        for ob in (o, r):
            uv_all(ob, lambda c, n: ("fin_r" if sign > 0 else "fin_l") if n[0] * sign > 0 else "fin_in")
            s.sharp(ob, 40)
        r["hinge"] = (0, .9, h(.9))
        s.pivot(r, r["hinge"])
        bpy.context.view_layer.update()
        turn = Matrix.Translation(s.to_b((sign * plan.FIN_FOOT[0], plan.FIN_FOOT[1], 0)).tolist()) @ Matrix.Rotation(math.radians(plan.CANT * sign), 4, "Y")
        # the hinge leans with the line from foot to tip
        o.matrix_world = turn @ o.matrix_world
        r.matrix_world = turn @ r.matrix_world
        return o, r
    fin_r, rud_r = fin(1)
    fin_l, rud_l = fin(-1)
    s.active(fin_r)
    fin_l.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    for n in ("flap_right", "aileron_right"):
        s.pivot(flaps[n], flaps[n]["hinge"])
        parts[n] = flaps[n]
        parts[n.replace("right", "left")] = s.mirrored(flaps[n], n.replace("right", "left"))
    s.pivot(canard, canard["hinge"])
    parts["canard_right"], parts["canard_left"] = canard, s.mirrored(canard, "canard_left")
    parts["rudder_right"], parts["rudder_left"] = rud_r, rud_l
    rud_r.name, rud_l.name = "rudder_right", "rudder_left"
    wing_l = s.mirrored(wing, "wing_left")

    nz, pipe = nozzle()
    parts["nozzle"] = nz
    for o in (body, intr, inta_l, bo, bo_l):
        s.sharp(o, 32)
    small = details()
    uv_all(frame, lambda c, n: "misc")
    s.sharp(frame, 40)
    parts["body"] = s.join("body", [body, intr, inta_l, bo, bo_l, fin_r, fin_l, wing, wing_l, pipe, frame] + small)
    parts["canopy_glass"] = glass
    seat, pilot = seat_and_pilot()
    inside, hud = cockpit()
    parts["cockpit"] = s.join("cockpit", [inside, seat])
    parts["pilot"], parts["hud_glass"] = pilot, hud
    g = gear()
    leg, wh = g["gear_nose"]
    parts["gear_nose"], parts["wheel_nose"] = leg, wh
    leg, wh = g["gear_right"]
    parts["gear_right"], parts["wheel_right"] = leg, wh
    parts["gear_left"], parts["wheel_left"] = s.mirrored(leg, "gear_left"), s.mirrored(wh, "wheel_left")
    for n, o in parts.items():
        o.name = n
        o.data.name = n
        for k in list(o.keys()):
            del o[k]
    for a in ("nose", "right", "left"):
        child, par = parts["wheel_" + a], parts["gear_" + a]
        child.parent = par
        child.location = child.location - par.location
    return parts


def details():
    """Probe, aerials, lamps and small scoops."""
    metal, glow = M.make("alu"), M.make("accent")
    out = [s.rod("probe", (0, 1.80, -7.38), (0, 1.80, -8.05), .016, metal, 12, .009),
           s.rod("aoa", (.30, 1.86, -5.95), (.40, 1.87, -5.97), .010, metal, 8), s.rod("aoa", (-.30, 1.86, -5.95), (-.40, 1.87, -5.97), .010, metal, 8)]
    skin = M.make("skin_plain")
    blade = lambda z, y, h, c, sg: s.tube("blade", [np.stack([(np.sin(np.linspace(0, 2 * np.pi, 16, endpoint=False)) * .012 * k),
                                      np.full(16, y + sg * h * t), z + sh * t + c * k * np.cos(np.linspace(0, 2 * np.pi, 16, endpoint=False)) / 2], 1)
                                      for t, k, sh in ((0, 1, .10), (1, .55, .16))], [skin])
    out += [blade(.7, 2.70, .20, .30, 1), blade(-5.0, 1.37, .16, .24, -1), blade(2.6, 1.17, .16, .26, -1)]
    for x, m in ((4.77, "lamp_green"), (-4.77, "lamp_red")):
        out.append(s.box("lamp", (x, 1.95, 2.65), (.02, .05, .16), M.make(m), .008))
    for sg in (-1, 1):
        out.append(s.box("taillamp", (sg * 1.02, 2.10, 5.955), (.05, .05, .02), M.make("lamp_white"), .006))
        # strips that glow in the dark, for flying in formation
        out.append(s.box("strip", (sg * (plan.fuse(-5.2)[0] - .002), 1.93, -5.2), (.012, .05, .42), M.make("strip")))
    return out
