"""Leaf pictures of the Ticino trees: leafy branches modelled from single leaves and seen from above.

  blender --background --factory-startup --python godot/trees/make_twigs.py -- <CC0 textures folder> <out folder> [species ...]

Every species gives <species>_albedo.png (with alpha) and <species>_normal.png (OpenGL): 2 x 2 branches, each with its
foot in the middle of the bottom edge of its cell. The leaves are photographs (ambientCG, CC0) cut out of their atlas and put
on modelled twigs; needles and palm fans are modelled. See godot/CREDITS.md.
"""
import math
import os
import sys

import bpy
import numpy as np

ARGS = sys.argv[sys.argv.index("--") + 1:]
SRC, OUT = ARGS[0], ARGS[1]
PX = 2048

# leaf: atlas and its rows/columns of leaves; long: leaf length (m); wide: width over length, None = as in the picture
# card: height of the cell (m); take: which leaves of the atlas; fit: part of the cell the branch may fill; shoots, gap: side shoots and distance between leaves; tone: mean colour (sRGB)
KINDS = {
    "chestnut": dict(leaf=("LeafSet014", 2, 3), long=0.150, wide=0.35, card=1.25, shoots=14, gap=0.034, tone=(0.285, 0.375, 0.135)),
    "beech": dict(leaf=("LeafSet024", 3, 3), long=0.098, wide=None, card=1.05, shoots=15, gap=0.034, tone=(0.255, 0.355, 0.125)),
    "birch": dict(leaf=("LeafSet001", 2, 3), long=0.070, wide=0.66, card=1.0, shoots=15, gap=0.031, tone=(0.335, 0.435, 0.165), hang=0.5),
    "oak": dict(leaf=("LeafSet016", 2, 3), long=0.098, wide=None, card=1.05, shoots=15, gap=0.029, tone=(0.265, 0.345, 0.125)),
    "robinia": dict(leaf=("LeafSet022", 2, 3), long=0.050, wide=0.50, card=1.15, shoots=9, gap=0.062, tone=(0.315, 0.415, 0.170), pinnate=0.23, take=(1, 2, 4, 5), fit=0.80),
    "spruce": dict(needles=True, card=1.5, tone=(0.170, 0.245, 0.125), wood=(0.24, 0.17, 0.11)),
    "larch": dict(needles=True, card=1.3, tone=(0.325, 0.425, 0.185), wood=(0.36, 0.28, 0.19), tufts=True),
    "palm": dict(palm=True, card=1.5, tone=(0.255, 0.345, 0.150)),
    # hedges, pots and the cypress
    "cypress": dict(scales=True, card=0.95, tone=(0.190, 0.255, 0.130), wood=(0.25, 0.19, 0.13)),
    "laurel": dict(leaf=("LeafSet018", 1, 3), long=0.125, wide=0.38, card=0.72, shoots=10, gap=0.040, tone=(0.185, 0.290, 0.100)),
    "box": dict(leaf=("LeafSet002", 2, 3), long=0.085, wide=0.42, card=0.50, shoots=12, gap=0.030, tone=(0.190, 0.270, 0.100)),
    "camellia": dict(leaf=("LeafSet018", 1, 3), long=0.078, wide=0.50, card=0.50, shoots=9, gap=0.027, tone=(0.160, 0.255, 0.095),
                     flowers=dict(n=5, kind="rose", size=0.036, tones=((0.80, 0.13, 0.22), (0.86, 0.30, 0.42), (0.74, 0.08, 0.15)))),
    "oleander": dict(leaf=("LeafSet018", 1, 3), long=0.125, wide=0.17, card=0.62, shoots=9, gap=0.030, tone=(0.245, 0.335, 0.165),
                     flowers=dict(n=5, kind="cluster", size=0.021, tones=((0.88, 0.45, 0.60), (0.92, 0.62, 0.72), (0.83, 0.33, 0.50)))),
    "geranium": dict(leaf=("LeafSet024", 3, 3), long=0.050, wide=1.05, card=0.36, shoots=9, gap=0.030, tone=(0.265, 0.385, 0.135),
                     flowers=dict(n=6, kind="ball", size=0.013, tones=((0.82, 0.07, 0.06), (0.88, 0.14, 0.10), (0.76, 0.05, 0.09)))),
}


def linear(c):
    c = np.asarray(c, float)
    return np.where(c < 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


class Soup:
    """Quads with uv and colour."""

    def __init__(self):
        self.v, self.uv, self.c, self.n = [], [], [], 0

    def quads(self, p, uv, c):
        p = np.asarray(p, float).reshape(-1, 4, 3)
        k = len(p)
        self.v.append(p.reshape(-1, 3))
        self.uv.append(np.broadcast_to(np.asarray(uv, float).reshape(-1, 4, 2), (k, 4, 2)).reshape(-1, 2))
        c = np.asarray(c, float)
        self.c.append(np.broadcast_to(c if c.ndim == 3 else c.reshape(-1, 1, 3), (k, 4, 3)).reshape(-1, 3))
        self.n += k

    def mesh(self, name, mat):
        v, uv, c = np.concatenate(self.v), np.concatenate(self.uv), np.concatenate(self.c)
        me = bpy.data.meshes.new(name)
        me.vertices.add(len(v))
        me.vertices.foreach_set("co", v.astype(np.float32).ravel())
        me.loops.add(len(v))
        me.loops.foreach_set("vertex_index", np.arange(len(v), dtype=np.int32))
        me.polygons.add(len(v) // 4)
        me.polygons.foreach_set("loop_start", np.arange(0, len(v), 4, dtype=np.int32))
        me.uv_layers.new(name="uv").data.foreach_set("uv", uv.astype(np.float32).ravel())
        col = me.color_attributes.new("tone", "FLOAT_COLOR", "POINT")
        col.data.foreach_set("color", np.column_stack([c, np.ones(len(c))]).astype(np.float32).ravel())
        me.update()
        me.validate()
        ob = bpy.data.objects.new(name, me)
        ob.data.materials.append(mat)
        bpy.context.scene.collection.objects.link(ob)
        return ob


def picture(folder, part):
    d = os.path.join(SRC, folder)
    f = next(f for f in sorted(os.listdir(d)) if f.lower().endswith(".jpg") and part in f)
    im = bpy.data.images.load(os.path.join(d, f))
    im.colorspace_settings.name = "sRGB" if part == "_Color" else "Non-Color"
    return im


def boxes(im, rows, cols):
    """The leaves' boxes in uv, one for each cell of the atlas."""
    w, h = im.size
    a = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(a)
    a = a.reshape(h, w, 4)[..., 0] > 0.5
    out = []
    for r in range(rows):
        for c in range(cols):
            y0, x0 = r * h // rows, c * w // cols
            q = a[y0:(r + 1) * h // rows, x0:(c + 1) * w // cols]
            # leave out crumbs: only rows and columns with a real part of the leaf
            ys, xs = np.nonzero(q.sum(1) > 3)[0], np.nonzero(q.sum(0) > 3)[0]
            if len(ys) and len(xs):
                out.append(((x0 + xs[0]) / w, (y0 + ys[0]) / h, (x0 + xs[-1] + 1) / w, (y0 + ys[-1] + 1) / h, len(xs) / len(ys)))
    return out


def material(name, colour=None, alpha=None, normals=False):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    new, link = t.nodes.new, t.links.new
    out, em = new("ShaderNodeOutputMaterial"), new("ShaderNodeEmission")
    if normals:
        g = new("ShaderNodeNewGeometry")
        # both sides look at the camera, which is above
        sep = new("ShaderNodeSeparateXYZ")
        link(g.outputs["Normal"], sep.inputs[0])
        sign = new("ShaderNodeMath")
        sign.operation = "SIGN"
        link(sep.outputs[2], sign.inputs[0])
        mul = new("ShaderNodeVectorMath")
        mul.operation = "SCALE"
        link(g.outputs["Normal"], mul.inputs[0])
        link(sign.outputs[0], mul.inputs["Scale"])
        half = new("ShaderNodeVectorMath")
        half.operation = "MULTIPLY_ADD"
        half.inputs[1].default_value = half.inputs[2].default_value = (0.5, 0.5, 0.5)
        link(mul.outputs[0], half.inputs[0])
        link(half.outputs[0], em.inputs["Color"])
    else:
        at = new("ShaderNodeAttribute")
        at.attribute_name = "tone"
        if colour:
            tex = new("ShaderNodeTexImage")
            tex.image = colour
            mix = new("ShaderNodeVectorMath")
            mix.operation = "MULTIPLY"
            link(tex.outputs[0], mix.inputs[0])
            link(at.outputs["Color"], mix.inputs[1])
            link(mix.outputs[0], em.inputs["Color"])
        else:
            link(at.outputs["Color"], em.inputs["Color"])
    if alpha:
        tex = new("ShaderNodeTexImage")
        tex.image = alpha
        see, mix = new("ShaderNodeBsdfTransparent"), new("ShaderNodeMixShader")
        cut = new("ShaderNodeMath")
        cut.operation = "GREATER_THAN"
        cut.inputs[1].default_value = 0.5
        link(tex.outputs[0], cut.inputs[0])
        link(cut.outputs[0], mix.inputs[0])
        link(see.outputs[0], mix.inputs[1])
        link(em.outputs[0], mix.inputs[2])
        link(mix.outputs[0], out.inputs[0])
    else:
        link(em.outputs[0], out.inputs[0])
    return m


def path(rng, p, ang, length, bend, n=14):
    """A gently winding line in the plane, rising a little towards the viewer in the middle."""
    s = np.linspace(0, 1, n)
    a = ang + bend * s + 0.10 * np.sin(s * rng.uniform(4, 9) + rng.uniform(0, 6))
    st = length / (n - 1)
    xy = np.cumsum(np.column_stack([np.sin(a), np.cos(a)]) * st, 0)
    xy = np.vstack([[0, 0], xy[:-1]]) + p[:2]
    z = p[2] + rng.uniform(-0.03, 0.05) * length * s
    return np.column_stack([xy, z]), a


def stick(soup, P, r0, r1, tone):
    """A flat twig: seen from above only its width counts; two strips give it a round normal."""
    d = np.gradient(P, axis=0)
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    side = np.column_stack([d[:, 1], -d[:, 0], np.zeros(len(P))])
    r = np.linspace(r0, r1, len(P))[:, None]
    top, a, b = P + [0, 0, 1] * r, P + side * r, P - side * r
    for l, q in ((a, top), (top, b)):
        soup.quads(np.stack([l[:-1], q[:-1], q[1:], l[1:]], 1), np.zeros((4, 2)), np.asarray(tone)[None])


def leaf(soup, rng, box, at, ang, long, wide, tone, tilt=0.55, z=0.0):
    """One leaf from its foot `at`, bent along and folded across; tilted at random about its own length."""
    u0, v0, u1, v1, ratio = box
    w = long * (wide or ratio)
    n = 4
    s = np.linspace(0, 1, n + 1)
    roll, pitch, droop, fold = rng.normal(0, tilt), rng.normal(0.05, 0.35), rng.uniform(0.1, 0.6), rng.uniform(0.05, 0.35)
    y = s * long
    zc = np.sin(pitch) * y - droop * long * s ** 2 * 0.5
    y = y * math.cos(pitch)
    flip = rng.random() < 0.5
    P = []
    for k, f in ((-0.5, fold), (0.0, 0.0), (0.5, fold)):
        P.append(np.column_stack([np.full(n + 1, k * w) * math.cos(roll), y, zc + abs(k) * w * f + k * w * math.sin(roll)]))
    c, sn = math.cos(ang), math.sin(ang)
    R = np.array([[c, sn, 0], [-sn, c, 0], [0, 0, 1]])
    P = [q @ R.T + at + [0, 0, z] for q in P]
    um = (u0 + u1) / 2
    us = (u1, um, u0) if flip else (u0, um, u1)
    vs = v0 + (v1 - v0) * s
    for j in (0, 1):
        q = np.stack([P[j][:-1], P[j + 1][:-1], P[j + 1][1:], P[j][1:]], 1)
        uv = np.stack([np.column_stack([np.full(n, us[j]), vs[:-1]]), np.column_stack([np.full(n, us[j + 1]), vs[:-1]]),
                       np.column_stack([np.full(n, us[j + 1]), vs[1:]]), np.column_stack([np.full(n, us[j]), vs[1:]])], 1)
        soup.quads(q, uv, np.asarray(tone)[None])


def outline(s):
    """How long the side shoots are along the branch: narrow at the foot, widest at two fifths."""
    return np.clip(np.sin(np.pi * np.clip(s, 0, 1) ** 0.75) ** 0.8, 0.12, 1)


def broad(k, rng, wood, green, bx, at):
    H = k["card"] * k.get("fit", 1.0)
    bark = linear((0.33, 0.27, 0.20))
    main, ang = path(rng, np.array([0, 0, 0.0]) + at, rng.uniform(-0.08, 0.08), H * 0.80, rng.uniform(-0.25, 0.25), 24)
    stick(wood, main, 0.0085, 0.002, bark)
    lines = [(main, ang, 0.10)]
    n = k["shoots"]
    for i in range(n):
        s = 0.10 + 0.84 * (i + rng.uniform(-0.3, 0.3)) / n
        j = min(int(max(s, 0.02) * 23), 22)
        side = 1 if i % 2 else -1
        L = 0.42 * H * outline(s) * rng.uniform(0.75, 1.05)
        q, a = path(rng, main[j] + [0, 0, rng.uniform(-0.05, 0.03)], ang[j] + side * rng.uniform(0.65, 1.05), L, -side * rng.uniform(0.0, 0.45))
        stick(wood, q, 0.004, 0.0012, bark)
        lines.append((q, a, 0.12))
        if L > 0.25 * H:                                      # twigs of the shoots fill the gaps
            for f in (0.35, 0.62):
                m = int(f * 13)
                q2, a2 = path(rng, q[m], a[m] + rng.choice((-1, 1)) * rng.uniform(0.6, 1.0), L * 0.42, 0.0)
                stick(wood, q2, 0.002, 0.001, bark)
                lines.append((q2, a2, 0.1))
    todo = []
    for P, a, start in lines:
        L = np.linalg.norm(np.diff(P, axis=0), axis=1).sum()
        m = max(3, int(L * (1 - start) / k["gap"]))
        for i in range(m + 1):
            s = start + (1 - start) * i / m
            f = s * (len(P) - 1)
            j = min(int(f), len(P) - 2)
            todo.append((P[j] + (P[j + 1] - P[j]) * (f - j), a[j], 1 if i % 2 else -1, i == m))
    rng.shuffle(todo)
    for p, a, side, last in todo:
        z = rng.uniform(-0.07, 0.07)
        shade = 0.80 + 0.28 * (z + 0.07) / 0.14                  # what lies deeper is darker
        tone = np.array([1.0, 1.0, 1.0]) * shade * rng.uniform(0.86, 1.14) * (1 + np.array([1.0, 0.25, 0.2]) * rng.normal(0, 0.07))
        turn = a + (0 if last else side * rng.uniform(0.5, 1.15))
        long = k["long"] * rng.uniform(0.72, 1.12)
        if "pinnate" in k:
            Lr = k["pinnate"] * rng.uniform(0.75, 1.1)
            q, b = path(rng, p + [0, 0, z], turn, Lr, rng.uniform(-0.3, 0.3), 9)
            stick(wood, q, 0.0014, 0.0008, linear((0.36, 0.42, 0.18)))
            for i in range(1, 9):
                for sd in (-1, 1):
                    leaf(green, rng, bx[rng.integers(len(bx))], q[i], b[i] + sd * 1.25, long, k["wide"], tone, 0.35)
            leaf(green, rng, bx[rng.integers(len(bx))], q[-1], b[-1], long, k["wide"], tone, 0.35)
        else:
            leaf(green, rng, bx[rng.integers(len(bx))], p + [0, 0, z], turn, long, k["wide"], tone)


def needle(k, rng, wood, green, _bx, at):
    H = k["card"]
    tufts = k.get("tufts")
    bark = linear(k["wood"])
    base = linear(k["tone"])
    main, ang = path(rng, np.array([0, 0, 0.0]) + at, 0.0, H * 0.93, rng.uniform(-0.12, 0.12), 24)
    stick(wood, main, 0.010, 0.002, bark)
    lines = [(main, ang)]
    n = 26 if not tufts else 18
    for i in range(n):
        s = 0.04 + 0.92 * i / n
        j = min(int(s * 23), 22)
        for side in (-1, 1):
            L = 0.43 * H * (1 - s) ** 0.72 * rng.uniform(0.72, 1.05) * (1 if s > 0.12 else 0.7) + 0.05
            q, a = path(rng, main[j], ang[j] + side * rng.uniform(0.75, 1.05), L, -side * 0.25)
            stick(wood, q, 0.0035, 0.001, bark)
            lines.append((q, a))
            m = int(L / (0.085 if not tufts else 0.14))
            for h in range(1, m):
                f = int(h / m * 13)
                L2 = 0.42 * L * (1 - h / m) + 0.03
                q2, a2 = path(rng, q[f] + [0, 0, rng.uniform(-0.02, 0.01)], a[f] + (1 if h % 2 else -1) * rng.uniform(0.6, 0.95), L2, 0.0, 6)
                stick(wood, q2, 0.0018, 0.0008, bark)
                lines.append((q2, a2))
    for P, a in lines:
        L = np.linalg.norm(np.diff(P, axis=0), axis=1).sum()
        if tufts:                                             # larch: brushes of soft needles on short spurs
            m = max(2, int(L / 0.022))
            f = np.repeat(rng.random(m), 16)
            ln = rng.uniform(0.020, 0.034, len(f))
            turn = rng.uniform(0, 2 * np.pi, len(f))
        else:
            m = int(L * 620)
            f = rng.random(m)
            ln = rng.uniform(0.014, 0.022, m)
            turn = np.interp(f * (len(P) - 1), np.arange(len(a)), a) + rng.choice((-1, 1), m) * rng.uniform(0.35, 1.15, m)
        x = f * (len(P) - 1)
        p = np.column_stack([np.interp(x, np.arange(len(P)), P[:, i]) for i in range(3)])
        d = np.column_stack([np.sin(turn), np.cos(turn), rng.uniform(-0.5, 0.7, len(f))])
        side = np.column_stack([d[:, 1], -d[:, 0], rng.uniform(-0.8, 0.8, len(f))]) * 0.0011
        e = p + d * ln[:, None]
        light = rng.uniform(0.62, 1.30, len(f)) * np.interp(d[:, 2], (-0.5, 0.7), (0.75, 1.2))
        tip = 1 + 0.35 * np.clip(f - 0.75, 0, 1) * 4 * (not tufts)        # the year's shoots are lighter
        green.quads(np.stack([p - side, p + side, e + side * 0.6, e - side * 0.6], 1), np.zeros((4, 2)),
                    (base[None] * (light * tip)[:, None])[:, None, :].repeat(4, 1))


def palm(k, rng, wood, green, _bx, at, cell):
    """Fans of the windmill palm (Trachycarpus fortunei); the last cell is a dead one."""
    H = k["card"]
    dead = cell == 3
    base = linear((0.42, 0.33, 0.20) if dead else k["tone"])
    c = np.array([0, 0.50 * H, 0.0]) + at
    stalk = np.linspace(np.array([0, 0, 0.0]) + at, c, 12)
    stick(wood, stalk, 0.013, 0.008, linear((0.36, 0.29, 0.17) if dead else (0.33, 0.40, 0.17)))
    for a in np.linspace(-2.45, 2.45, 44):
        a = a + rng.normal(0, 0.02)
        L = 0.47 * H * (0.80 + 0.20 * math.cos(a * 0.55)) * rng.uniform(0.92, 1.03)
        n = 7
        s = np.linspace(0, 1, n)
        bend = rng.normal(0, 0.10) + (rng.normal(0, 0.5) if dead else 0)
        an = a + bend * s ** 3
        p = c + np.column_stack([np.sin(an) * L * s, np.cos(an) * L * s, 0.02 * np.sin(s * 3) - (0.05 * s ** 3)])
        w = (0.021 * np.sin(np.pi * np.clip(s * 0.80 + 0.13, 0, 1)) ** 0.8 + 0.001)[:, None]
        sd = np.column_stack([np.cos(an), -np.sin(an), np.zeros(n)])
        g = base * rng.uniform(0.80, 1.20)
        for side, light in ((1, 1.10), (-1, 0.86)):                 # every blade is folded along its middle
            e = p + sd * w * side + [0, 0, 0.014 * side]
            cc = np.stack([g * light * (1 - 0.18 * (1 - t)) for t in s])
            green.quads(np.stack([p[:-1], e[:-1], e[1:], p[1:]], 1), np.zeros((4, 2)), np.stack([cc[:-1], cc[:-1], cc[1:], cc[1:]], 1))


def scales(k, rng, wood, green, _bx, at):
    """Cypress and thuja: flat sprays of small cords covered with scale leaves, all pointing forward."""
    H = k["card"]
    base = linear(k["tone"])

    def cord(P, r, z):
        d = np.gradient(P, axis=0)
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        side = np.column_stack([d[:, 1], -d[:, 0], np.zeros(len(P))])
        w = np.linspace(r, r * 0.55, len(P))[:, None]
        # beads: the pairs of scales
        w = w * (1 + 0.22 * np.cos(np.arange(len(P)) * np.pi))[:, None]
        light = rng.uniform(0.70, 1.25) * (0.85 + 2.0 * z) * np.linspace(0.85, 1.25, len(P))
        c = base[None] * light[:, None] * (1 + np.array([0.9, 0.2, 0.0]) * rng.normal(0, 0.10))
        for sd, l in ((1, 1.12), (-1, 0.84)):
            e = P + side * w * sd
            t = P + [0, 0, r]
            cc = np.clip(c * l, 0, 1)
            green.quads(np.stack([t[:-1], e[:-1], e[1:], t[1:]], 1), np.zeros((4, 2)), np.stack([cc[:-1], cc[:-1], cc[1:], cc[1:]], 1))

    main, ang = path(rng, np.array([0, 0, 0.0]) + at, 0.0, H * 0.92, rng.uniform(-0.15, 0.15), 24)
    stick(wood, main, 0.007, 0.002, linear(k["wood"]))
    for i in range(30):
        s = 0.03 + 0.95 * i / 30
        j = min(int(s * 23), 22)
        side = 1 if i % 2 else -1
        z = rng.uniform(-0.05, 0.05)
        L = H * (0.40 * (1 - s) ** 0.6 * min(1, 0.55 + 2 * s) + 0.05) * rng.uniform(0.7, 1.08)
        q, a = path(rng, main[j] + [0, 0, z], ang[j] + side * rng.uniform(0.38, 0.72), L, -side * rng.uniform(0.05, 0.35), 18)
        cord(q, 0.0032, z)
        for h in range(2, 17):
            for sd in (-1, 1):
                L2 = (0.34 * L * (1 - h / 18) ** 0.8 + 0.018) * rng.uniform(0.7, 1.15)
                q2, a2 = path(rng, q[h], a[h] + sd * rng.uniform(0.45, 0.80), L2, -sd * 0.25, 9)
                cord(q2, 0.0026, z)
                for g in (2, 4, 6):
                    if L2 > 0.035:
                        q3, _ = path(rng, q2[g], a2[g] + (1 if g != 4 else -1) * sd * rng.uniform(0.45, 0.75), L2 * 0.42, 0.0, 6)
                        cord(q3, 0.0022, z)


def petal(soup, c, ang, r0, r1, wide, z0, z1, tone):
    """A rounded petal from the middle outwards, lighter at its edge, hollow along its middle."""
    n = 5
    s = np.linspace(0, 1, n)
    w = wide * np.sin(np.pi * np.clip(0.12 + 0.80 * s, 0, 1)) ** 0.6
    d, sd = np.array([math.sin(ang), math.cos(ang), 0]), np.array([math.cos(ang), -math.sin(ang), 0])
    mid = c + d * (r0 + (r1 - r0) * s)[:, None] + np.array([0, 0, 1]) * (z0 + (z1 - z0) * s ** 1.6)[:, None]
    col = np.clip(np.asarray(tone)[None] * np.linspace(0.45, 1.15, n)[:, None], 0, 1)
    for k, l in ((1, 1.06), (-1, 0.90)):
        e = mid + sd * (w * k)[:, None] + [0, 0, 0.35 * wide]
        soup.quads(np.stack([mid[:-1], e[:-1], e[1:], mid[1:]], 1), np.zeros((4, 2)), np.clip(np.stack([col[:-1], col[:-1], col[1:], col[1:]], 1) * l, 0, 1))


def bloom(soup, rng, kind, c, size, tone):
    if kind == "rose":                                        # a full camellia: rings of petals, the inner ones upright
        for ring, (r, n) in enumerate(((1.0, 7), (0.78, 6), (0.55, 5), (0.33, 4))):
            a0 = rng.uniform(0, 6.28)
            for i in range(n):
                petal(soup, c, a0 + 2 * np.pi * i / n + rng.normal(0, 0.08), 0.05 * size, size * r * rng.uniform(0.92, 1.06), size * r * 0.52,
                      0.010 + 0.004 * ring, 0.006 + 0.009 * ring, tone * rng.uniform(0.85, 1.12) * (1 - 0.07 * ring))
        for i in range(7):                                    # stamens
            a = rng.uniform(0, 6.28)
            petal(soup, c, a, 0, size * 0.13, size * 0.05, 0.05, 0.055, linear((0.90, 0.70, 0.20)))
    else:                                                     # five petals; many of them make the head
        a0 = rng.uniform(0, 6.28)
        for i in range(5):
            petal(soup, c, a0 + 2 * np.pi * i / 5, 0.0, size * rng.uniform(0.9, 1.1), size * 0.42, 0.0, 0.004, tone * rng.uniform(0.85, 1.12))


def flowers(f, rng, wood, at, H):
    """Flower heads over the leaves, more of them towards the branch's end."""
    for i in range(f["n"]):
        s = 0.30 + 0.60 * (i + rng.uniform(0.1, 0.9)) / f["n"]
        c = at + np.array([(1 if i % 2 else -1) * rng.uniform(0.02, 0.30) * H * outline(s), s * H, 0.11])
        tone = linear(f["tones"][rng.integers(len(f["tones"]))])
        if f["kind"] == "rose":
            bloom(wood, rng, "rose", c, f["size"] * rng.uniform(0.75, 1.15), tone)
            continue
        n, r = (9, 2.3) if f["kind"] == "cluster" else (22, 2.4)
        for j in range(n):
            q, a = math.sqrt((j + 0.4) / n) * r * f["size"], 2.4 * j
            bloom(wood, rng, "five", c + np.array([q * math.cos(a), q * math.sin(a), 0.03 - 0.25 * q + 0.0006 * j]), f["size"] * rng.uniform(0.85, 1.1), tone)


def make(name):
    k = KINDS[name]
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    rng = np.random.default_rng(sum(map(ord, name)))
    wood, green, H = Soup(), Soup(), k["card"]
    col = al = None
    bx = []
    if "leaf" in k:
        col, al = picture(k["leaf"][0], "_Color"), picture(k["leaf"][0], "_Opacity")
        bx = boxes(al, k["leaf"][1], k["leaf"][2])
        bx = [bx[i] for i in k.get("take", range(len(bx)))]
        print(name, "leaves in the atlas:", len(bx), [round(b[4], 2) for b in bx])
    for cell in range(4):
        at = np.array([(cell % 2 - 0.5) * H, (cell // 2 - 1) * H, 0.0])
        if "leaf" in k:
            broad(k, rng, wood, green, bx, at)
            if "flowers" in k:
                flowers(k["flowers"], rng, wood, at, H * 0.92)
        elif "palm" in k:
            palm(k, rng, wood, green, bx, at, cell)
        elif "scales" in k:
            scales(k, rng, wood, green, bx, at)
        else:
            needle(k, rng, wood, green, bx, at)
    mats = [(material("w"), material("wn", normals=True)), (material("g", col, al), material("gn", None, al, True))]
    obs = [wood.mesh("wood", mats[0][0]), green.mesh("green", mats[1][0])]
    sc = bpy.context.scene
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 2 * H
    cam.location = (0, 0, 5)
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 16
    sc.cycles.use_denoising = False
    sc.cycles.max_bounces = 0
    sc.cycles.transparent_max_bounces = 64
    sc.render.threads_mode = "FIXED"
    sc.render.threads = 10
    sc.render.resolution_x = sc.render.resolution_y = PX
    sc.render.film_transparent = True
    sc.view_settings.view_transform = "Raw"
    sc.render.image_settings.file_format = "OPEN_EXR"
    sc.render.image_settings.color_mode = "RGBA"
    sc.render.image_settings.color_depth = "16"
    got = []
    for i, part in enumerate(("albedo", "normal")):
        for ob, m in zip(obs, mats):
            ob.data.materials[0] = m[i]
        sc.render.filepath = os.path.join(OUT, f"_{name}_{part}.exr")
        bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(sc.render.filepath)
        im.colorspace_settings.name = "Non-Color"
        a = np.empty(PX * PX * 4, np.float32)
        im.pixels.foreach_get(a)
        got.append(a.reshape(PX, PX, 4).copy())
        bpy.data.images.remove(im)
        os.remove(sc.render.filepath)
    a = got[0][..., 3:4]
    rgb = got[0][..., :3] / np.maximum(a, 1e-4)
    solid = a[..., 0] > 0.5
    if "leaf" in k:                                           # the photographs brought to the species' mean colour
        leafy = solid & ~(rgb[..., 0] > 1.35 * rgb[..., 1]) if "flowers" in k else solid
        rgb = np.where(leafy[..., None] | ~solid[..., None], rgb * (linear(k["tone"]) / rgb[leafy].mean(0)), rgb)
    mean = rgb[solid].mean(0)
    rgb = spread(rgb, a[..., 0], mean)
    srgb = np.where(rgb < 0.0031308, rgb * 12.92, 1.055 * np.maximum(rgb, 1e-6) ** (1 / 2.4) - 0.055)
    save(f"{name}_albedo", np.dstack([srgb, a]))
    nm = spread(got[1][..., :3] / np.maximum(got[1][..., 3:4], 1e-4), got[1][..., 3], np.array([0.5, 0.5, 1.0]))
    save(f"{name}_normal", np.dstack([nm, np.ones_like(a)]))
    print(name, "quads", green.n + wood.n, "covered %.2f" % solid.mean())


def spread(rgb, a, mean):
    """Under the transparent part the colour of what is next to it, or the mipmaps get a dark fringe."""
    out = np.where(a[..., None] > 0.3, rgb, 0.0)
    w = (a > 0.3).astype(np.float32)
    done, acc = w.copy(), out.copy()
    n = PX
    levels = []
    c, m = out * w[..., None], w
    while n > 4:
        n //= 2
        c = c.reshape(n, 2, n, 2, 3).sum((1, 3))
        m = m.reshape(n, 2, n, 2).sum((1, 3))
        levels.append((c, m))
    for c, m in levels:
        f = PX // c.shape[0]
        hole = done < 0.5
        cc = np.repeat(np.repeat(c / np.maximum(m, 1e-6)[..., None], f, 0), f, 1)
        mm = np.repeat(np.repeat(m, f, 0), f, 1) > 0
        put = hole & mm
        acc[put] = cc[put]
        done[put] = 1
    acc[done < 0.5] = mean
    return acc


def save(name, a):
    im = bpy.data.images.new(name, PX, PX, alpha=True)
    im.colorspace_settings.name = "Non-Color"
    im.alpha_mode = "CHANNEL_PACKED"
    im.pixels.foreach_set(np.clip(a, 0, 1).astype(np.float32).ravel())
    im.filepath_raw = os.path.join(OUT, name + ".png")
    im.file_format = "PNG"
    im.save()
    bpy.data.images.remove(im)


os.makedirs(OUT, exist_ok=True)
for n in ARGS[2:] or KINDS:
    make(n)
