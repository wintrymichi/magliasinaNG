"""Things for the show windows, modelled in code: dummies with clothes of simulated cloth, shoes, bags, books, bread, flowers, furniture ...
Used by shop_scenes.py (Blender as a module, pip install bpy). Metres, z up, the street is at -y."""
import math

import bpy
import numpy as np
from mathutils import Matrix, Vector
from skimage import measure

TAU = 2 * math.pi


# ---------------------------------------------------------------- materials
def lin(c):
    """sRGB 0 to 255 to linear."""
    c = np.asarray(c, float) / 255
    return tuple(np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)) + (1.0,)


_mats = {}


def reset():
    _mats.clear()
    _loaded.clear()


def mat(kind, colour=(200, 200, 200), colour2=None, scale=1.0):
    """plain, gloss, cloth, knit, velvet, leather, wood, metal, gold, glass, ceramic, paper, glow, mirror, marble, plaster, bread, leaf, petal"""
    key = (kind, tuple(colour), tuple(colour2 or ()), scale)
    if key in _mats:
        return _mats[key]
    m = _mats[key] = bpy.data.materials.new(kind)
    m.use_nodes = True
    t = m.node_tree
    b = next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED")
    c = lin(colour)
    I = b.inputs
    I["Base Color"].default_value = c

    def node(k, **kw):
        n = t.nodes.new(k)
        for a, v in kw.items():
            if a in n.inputs:
                n.inputs[a].default_value = v
            else:
                setattr(n, a, v)
        return n

    def link(a, ao, z, zi):
        t.links.new(a.outputs[ao], z.inputs[zi])

    def coords(s=(1, 1, 1), what="Object"):
        tc, mp = node("ShaderNodeTexCoord"), node("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = s
        link(tc, what, mp, "Vector")
        return mp

    def noise(s, sc, detail=4.0, rough=0.55, dist=0.0):
        mp, n = coords(s), node("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = sc, detail
        n.inputs["Roughness"].default_value, n.inputs["Distortion"].default_value = rough, dist
        link(mp, "Vector", n, "Vector")
        return n

    def ramp(n, out, a, ca, z, cz):
        r = node("ShaderNodeValToRGB")
        e = r.color_ramp.elements
        e[0].position, e[0].color, e[1].position, e[1].color = a, ca, z, cz
        link(n, out, r, "Fac")
        link(r, "Color", b, "Base Color")
        return r

    def bump(n, out, strength, dist):
        q = node("ShaderNodeBump")
        q.inputs["Strength"].default_value, q.inputs["Distance"].default_value = strength, dist
        link(n, out, q, "Height")
        link(q, "Normal", b, "Normal")
    dark = tuple(v * 0.62 for v in c[:3]) + (1,)
    lite = tuple(min(1, v * 1.25) for v in c[:3]) + (1,)
    if kind == "plain":
        I["Roughness"].default_value = 0.55
    elif kind == "gloss":
        I["Roughness"].default_value = 0.16
        I["Coat Weight"].default_value = 0.5
    elif kind in ("cloth", "knit", "velvet"):
        I["Roughness"].default_value = 0.92
        I["Sheen Weight"].default_value = {"cloth": 0.25, "knit": 0.5, "velvet": 0.35}[kind]
        I["Sheen Roughness"].default_value = 0.4
        I["Specular IOR Level"].default_value = 0.2
        if kind == "knit":
            w = node("ShaderNodeTexWave", bands_direction="Z")
            w.inputs["Scale"].default_value, w.inputs["Distortion"].default_value = 60 / scale, 1.5
            link(coords(), "Vector", w, "Vector")
            bump(w, "Fac", 0.5, 0.004)
            ramp(w, "Fac", 0.0, dark, 0.7, c)
        elif colour2:                                   # a check or a stripe
            w = node("ShaderNodeTexChecker")
            w.inputs["Scale"].default_value = 24 / scale
            w.inputs["Color1"].default_value, w.inputs["Color2"].default_value = c, lin(colour2)
            link(coords(), "Vector", w, "Vector")
            link(w, "Color", b, "Base Color")
        else:
            n = noise((1, 1, 1), 180, 2)
            ramp(n, "Fac", 0.3, tuple(v * 0.8 for v in c[:3]) + (1,), 0.7, lite)
            bump(n, "Fac", 0.25, 0.001)
    elif kind == "leather":
        I["Roughness"].default_value = 0.38
        I["Coat Weight"].default_value = 0.25
        I["Coat Roughness"].default_value = 0.25
        n = node("ShaderNodeTexVoronoi")
        n.inputs["Scale"].default_value = 220 / scale
        link(coords(), "Vector", n, "Vector")
        bump(n, "Distance", 0.25, 0.0008)
    elif kind == "wood":
        I["Roughness"].default_value = 0.42
        n = noise((1.2 / scale, 14 / scale, 14 / scale), 3.0, 8, 0.6, 1.2)
        ramp(n, "Fac", 0.32, lin(colour2) if colour2 else dark, 0.68, lite)
        bump(n, "Fac", 0.06, 0.002)
    elif kind == "metal":
        I["Metallic"].default_value, I["Roughness"].default_value = 1.0, 0.28
    elif kind == "gold":
        I["Base Color"].default_value = lin((232, 190, 110))
        I["Metallic"].default_value, I["Roughness"].default_value = 1.0, 0.18
    elif kind == "mirror":
        I["Base Color"].default_value = (0.85, 0.87, 0.88, 1)
        I["Metallic"].default_value, I["Roughness"].default_value = 1.0, 0.02
    elif kind == "glass":
        I["Roughness"].default_value = 0.02
        I["Transmission Weight"].default_value = 1.0
        I["IOR"].default_value = 1.45
    elif kind == "ceramic":
        I["Roughness"].default_value = 0.22
        I["Coat Weight"].default_value = 0.3
        n = noise((1, 1, 1), 9, 6)
        ramp(n, "Fac", 0.35, tuple(v * 0.88 for v in c[:3]) + (1,), 0.65, c)
    elif kind == "marble":
        I["Roughness"].default_value = 0.18
        n = noise((1, 1, 1), 4.5 / scale, 10, 0.62, 2.0)
        ramp(n, "Fac", 0.40, tuple(v * 0.74 for v in c[:3]) + (1,), 0.56, c)
    elif kind == "plaster":
        I["Roughness"].default_value = 0.9
        n = noise((1, 1, 1), 5, 8)
        ramp(n, "Fac", 0.3, tuple(v * 0.965 for v in c[:3]) + (1,), 0.7, c)
        bump(n, "Fac", 0.08, 0.004)
    elif kind == "concrete":
        I["Roughness"].default_value = 0.7
        n = noise((1, 1, 1), 3, 12, 0.65)
        ramp(n, "Fac", 0.3, dark, 0.7, lite)
    elif kind == "bread":
        I["Roughness"].default_value = 0.6
        I["Subsurface Weight"].default_value = 0.1
        I["Subsurface Scale"].default_value = 0.01
        n = noise((1, 1, 1), 16, 8, 0.65)
        ramp(n, "Fac", 0.35, lin(colour2 or (120, 62, 24)), 0.66, c)
        bump(n, "Fac", 0.5, 0.006)
    elif kind in ("leaf", "petal"):
        I["Roughness"].default_value = 0.5
        I["Subsurface Weight"].default_value = 0.25
        I["Subsurface Scale"].default_value = 0.01
        oi = node("ShaderNodeObjectInfo")
        n = noise((1, 1, 1), 22, 3)
        ramp(n, "Fac", 0.3, dark if kind == "leaf" else tuple(v * 0.8 for v in c[:3]) + (1,), 0.7, lite)
        t.nodes.remove(oi)
    elif kind == "paper":
        I["Roughness"].default_value = 0.6
    elif kind == "glow":
        I["Emission Color"].default_value = c
        I["Emission Strength"].default_value = scale
    return m


def picture(img, rough=0.5, name="picture"):
    """A material from a PIL picture, on the uv of plane()."""
    img = img.convert("RGB")
    im = bpy.data.images.new(name, *img.size)
    a = np.ones((img.size[1], img.size[0], 4), np.float32)
    a[..., :3] = np.asarray(img)[::-1] / 255.0
    im.pixels.foreach_set(a.ravel())
    im.pack()
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    b = next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED")
    n = t.nodes.new("ShaderNodeTexImage")
    n.image = im
    t.links.new(n.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rough
    return m


# ---------------------------------------------------------------- shapes
def add(name, V, F, m=None, smooth=True, uv=None, loc=(0, 0, 0), rot=(0, 0, 0), scale=1.0):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, v)) for v in V], [], [tuple(map(int, f)) for f in F])
    me.update()
    if smooth:
        me.shade_smooth()
    if uv is not None:
        l = me.uv_layers.new()
        ix = np.empty(len(me.loops), int)
        me.loops.foreach_get("vertex_index", ix)
        l.data.foreach_set("uv", np.asarray(uv, np.float32)[ix].ravel())
    return put(bpy.data.objects.new(name, me), m, loc, rot, scale)


def put(o, m=None, loc=(0, 0, 0), rot=(0, 0, 0), scale=1.0):
    bpy.context.scene.collection.objects.link(o)
    o.location, o.rotation_euler = loc, rot
    o.scale = (scale,) * 3 if isinstance(scale, (int, float)) else scale
    if m is not None:
        o.data.materials.append(m)
    return o


def again(o, loc, rot=None, scale=None):
    """The same mesh once more."""
    q = bpy.data.objects.new(o.name, o.data)
    bpy.context.scene.collection.objects.link(q)
    q.location = loc
    q.rotation_euler = o.rotation_euler if rot is None else rot
    q.scale = o.scale if scale is None else ((scale,) * 3 if isinstance(scale, (int, float)) else scale)
    for md in o.modifiers:
        n = q.modifiers.new(md.name, md.type)
        for p in ("width", "segments", "levels", "render_levels", "thickness", "offset"):
            if hasattr(md, p):
                setattr(n, p, getattr(md, p))
    return q


def box(x0, x1, y0, y1, z0, z1, m, bevel=0.004, rot=(0, 0, 0)):
    c = np.array([(x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2])
    h = np.array([x1 - x0, y1 - y0, z1 - z0]) / 2
    V = [c * 0 + h * np.array(s) for s in ((-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1), (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1))]
    o = add("box", V, [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], m, False, loc=c, rot=rot)
    if bevel:
        b = o.modifiers.new("bevel", "BEVEL")
        b.width, b.segments = min(bevel, h.min() * 0.45), 3
        o.data.shade_smooth()
        w = o.modifiers.new("normals", "WEIGHTED_NORMAL")
        w.keep_sharp = True
    return o


def plane(x0, x1, z0, z1, y, m, rot=(0, 0, 0)):
    """An upright picture that faces the street."""
    c = ((x0 + x1) / 2, y, (z0 + z1) / 2)
    a, b = (x1 - x0) / 2, (z1 - z0) / 2
    return add("plane", [(-a, 0, -b), (a, 0, -b), (a, 0, b), (-a, 0, b)], [(0, 1, 2, 3)], m, False, [(0, 0), (1, 0), (1, 1), (0, 1)], c, rot)


def lathe(prof, m, loc=(0, 0, 0), n=48, rot=(0, 0, 0), scale=1.0, wave=None):
    """prof: [(radius, height)]; wave(angle, k): a factor on the radius."""
    P = np.asarray(prof, float)
    a = np.arange(n) * TAU / n
    V = np.array([(r * (wave(t, i / (len(P) - 1)) if wave else 1) * math.cos(t), r * (wave(t, i / (len(P) - 1)) if wave else 1) * math.sin(t), z) for i, (r, z) in enumerate(P) for t in a])
    F = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(len(P) - 1) for j in range(n)]
    return add("lathe", V, F, m, True, loc=loc, rot=rot, scale=scale)


def tube(pts, r, m, n=12, loc=(0, 0, 0), closed=False):
    """A round bar along points; r one number or one each."""
    P = np.asarray(pts, float)
    R = np.broadcast_to(np.asarray(r, float), (len(P),))
    T = np.gradient(P, axis=0)
    if closed:
        T = np.roll(P, -1, 0) - np.roll(P, 1, 0)
    T /= np.linalg.norm(T, axis=1, keepdims=True) + 1e-12
    u = np.cross(T[0], (0.31, 0.2, 0.93))
    u /= np.linalg.norm(u)
    V = []
    for p, t, q in zip(P, T, R):
        u = u - t * (u @ t)
        u /= np.linalg.norm(u)
        w = np.cross(t, u)
        V += [p + q * (u * math.cos(a) + w * math.sin(a)) for a in np.arange(n) * TAU / n]
    k = len(P)
    F = [(i * n + j, i * n + (j + 1) % n, ((i + 1) % k) * n + (j + 1) % n, ((i + 1) % k) * n + j) for i in range(k if closed else k - 1) for j in range(n)]
    if not closed:
        F += [tuple(range(n))[::-1], tuple(range((k - 1) * n, k * n))]
    return add("tube", V, F, m, True, loc=loc)


def smooth_line(pts, k=12):
    """Catmull-Rom through the points."""
    P = np.asarray(pts, float)
    Q = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    out = []
    for i in range(len(P) - 1):
        a, b, c, d = Q[i:i + 4]
        for t in np.arange(k) / k:
            out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return np.array(out + [P[-1]])


# ---------------------------------------------------------------- solids from distances
class Field:
    """Distance field on a grid: rounded cones and ellipsoids that melt into each other."""

    def __init__(self, lo, hi, step):
        self.lo, self.step = np.asarray(lo, float), step
        n = np.ceil((np.asarray(hi) - self.lo) / step).astype(int) + 1
        self.X = np.stack(np.meshgrid(*[self.lo[i] + step * np.arange(n[i]) for i in range(3)], indexing="ij"), -1)
        self.D = np.full(self.X.shape[:3], 9.0)

    def melt(self, d, k):
        h = np.clip(0.5 + 0.5 * (self.D - d) / max(k, 1e-6), 0, 1)
        self.D = self.D * (1 - h) + d * h - k * h * (1 - h)

    def ball(self, c, r, k=0.03):
        r = np.broadcast_to(np.asarray(r, float), (3,))
        q = (self.X - np.asarray(c)) / r
        a = np.linalg.norm(q, axis=-1)
        b = np.linalg.norm(q / r, axis=-1)
        self.melt(a * (a - 1) / np.maximum(b, 1e-6), k)

    def rod(self, a, b, ra, rb, k=0.03, flat=(1, 1, 1)):
        a, b, f = np.asarray(a, float), np.asarray(b, float), np.asarray(flat, float)
        X, a, b = self.X / f, a / f, b / f
        ab = b - a
        t = np.clip(((X - a) @ ab) / (ab @ ab), 0, 1)
        self.melt((np.linalg.norm(X - a - t[..., None] * ab, axis=-1) - (ra + (rb - ra) * t)) * f.min(), k)

    def surface(self, level=0.0, keep=None):
        V, F, _, _ = measure.marching_cubes(self.D, level)
        V = V * self.step + self.lo
        if keep is not None:
            F = F[keep(V[F].mean(1))]
            u, F = np.unique(F, return_inverse=True)
            V, F = V[u], F.reshape(-1, 3)
        return V, F


# ---------------------------------------------------------------- the dummy
def joints(pose="stand", tall=1.78, man=False):
    """Left and right shoulder, elbow, wrist, hip, knee, ankle; x to the right, the face to -y."""
    w = 0.185 if man else 0.160
    J = {"sh": (w, 0.01, 1.45 if man else 1.425), "hip": (0.088, 0.0, 0.93), "knee": (0.09, -0.012, 0.50), "ank": (0.085, 0.02, 0.085)}
    R = {k: np.array(v) for k, v in J.items()}
    L = {k: np.array(v) * (-1, 1, 1) for k, v in J.items()}
    R["elb"], R["wri"] = R["sh"] + (0.065, 0.03, -0.29), R["sh"] + (0.085, -0.03, -0.54)
    L["elb"], L["wri"] = L["sh"] + (-0.065, 0.03, -0.29), L["sh"] + (-0.085, -0.03, -0.54)
    if man and pose == "stand":                  # the arms clear of the jacket
        for S, q in ((R, 1), (L, -1)):
            S["elb"], S["wri"] = S["sh"] + (q * 0.10, 0.03, -0.28), S["sh"] + (q * 0.135, -0.04, -0.53)
    if pose == "hip":                            # a hand on the hip, a knee forward
        L["elb"], L["wri"] = L["sh"] + (-0.15, 0.05, -0.25), L["sh"] + (0.0, -0.10, -0.42)
        R["knee"], R["ank"] = R["knee"] + (0.02, -0.09, 0.01), R["ank"] + (0.035, -0.04, 0.0)
    elif pose == "walk":
        R["knee"], R["ank"] = R["knee"] + (0, -0.12, 0.01), R["ank"] + (-0.01, -0.16, 0)
        L["knee"], L["ank"] = L["knee"] + (0, 0.05, 0), L["ank"] + (0, 0.16, 0.015)
        R["wri"] += (0, 0.06, 0)
        L["elb"], L["wri"] = L["elb"] + (0, -0.05, 0.0), L["wri"] + (0.03, -0.15, 0.05)
    elif pose == "arm":
        R["elb"], R["wri"] = R["sh"] + (0.09, 0.02, -0.28), R["sh"] + (0.10, -0.22, -0.34)
        L["ank"] += (-0.05, -0.04, 0)
    return R, L


def torso(f, man, grow=0.0):
    g = grow
    if man:
        f.ball((0, 0.0, 0.97), (0.165 + g, 0.115 + g, 0.13 + g), 0.05)
        f.ball((0, -0.005, 1.12), (0.142 + g, 0.100 + g, 0.13 + g), 0.07)
        f.ball((0, 0.0, 1.31), (0.172 + g, 0.118 + g, 0.17 + g), 0.06)
        f.rod((-0.155, 0.01, 1.44), (0.155, 0.01, 1.44), 0.052 + g, 0.052 + g, 0.06)
    else:
        f.ball((0, 0.01, 0.95), (0.170 + g, 0.118 + g, 0.125 + g), 0.05)
        f.ball((0, 0.0, 1.11), (0.113 + g, 0.085 + g, 0.12 + g), 0.08)
        f.ball((0, 0.005, 1.28), (0.138 + g, 0.098 + g, 0.15 + g), 0.06)
        for s in (-1, 1):
            f.ball((s * 0.066, -0.082, 1.305), 0.052 + g, 0.045)
        f.rod((-0.135, 0.01, 1.42), (0.135, 0.01, 1.42), 0.042 + g, 0.042 + g, 0.06)


def arm(f, S, man, grow=0.0, k=0.03):
    a = 1.18 if man else 1.0
    f.rod(S["sh"], S["elb"], 0.044 * a + grow, 0.036 * a + grow, k)
    f.rod(S["elb"], S["wri"], 0.036 * a + grow, 0.025 * a + grow, 0.02)


def leg(f, S, man, grow=0.0, k=0.05):
    a = 1.06 if man else 1.0
    f.rod(S["hip"], S["knee"], 0.088 * a + grow, 0.052 * a + grow, k)
    f.rod(S["knee"], S["ank"], 0.050 * a + grow, 0.033 * a + grow, 0.03)
    c = S["knee"] * 0.68 + S["ank"] * 0.32
    f.ball(c + (0, 0.022, 0), (0.050 * a + grow, 0.050 * a + grow, 0.12), 0.04)


def grid(man, step=0.011):
    return Field((-0.48, -0.42, -0.01), (0.48, 0.36, 1.95), step)


def dummy(m, man=False, pose="stand", head=True, stand=True):
    """The glossy figure of a shop: a smooth egg for a head, no fingers. An object with its foot at 0, 0, 0."""
    R, L = joints(pose, man=man)
    f = grid(man, 0.009)
    torso(f, man)
    f.rod((0, 0.012, 1.43), (0, 0.0, 1.56), 0.056 if man else 0.046, 0.052 if man else 0.043, 0.05)
    if head:
        f.ball((0, -0.012, 1.675), (0.076, 0.094, 0.118), 0.02)
        f.ball((0, -0.035, 1.62), (0.052, 0.060, 0.060), 0.03)
    for S in (R, L):
        arm(f, S, man)
        d = S["wri"] - S["elb"]
        d = d / np.linalg.norm(d)
        h = S["wri"] + d * 0.075
        f.rod(S["wri"], h, 0.024, 0.030, 0.02, (0.62, 1, 1))
        f.rod(h, h + d * 0.085 + (0, -0.012, 0), 0.027, 0.012, 0.015, (0.55, 1, 1))
        f.rod(S["wri"] + d * 0.03 + (0, -0.02, 0), S["wri"] + d * 0.085 + (0, -0.045, 0), 0.012, 0.009, 0.012)
        leg(f, S, man)
        a = S["ank"]
        f.rod(a + (0, 0.025, -0.045), a + (0.01 * np.sign(a[0]), -0.13, -0.058), 0.034, 0.024, 0.03, (1, 1, 0.9))
    V, F = f.surface()
    o = add("dummy", V, F, m)
    s = o.modifiers.new("soft", "SMOOTH")
    s.factor, s.iterations = 0.5, 4
    return o


def garment(kind, m, man=False, pose="stand", body=None, seed=0, folds=1.0, frames=36, long=None):
    """dress, skirt, shirt, trousers, coat, jacket: a skin round the body, a little too large, that falls as cloth."""
    R, L = joints(pose, man=man)
    rng = np.random.default_rng(seed)
    f = grid(man, 0.0105)
    g = {"dress": 0.010, "skirt": 0.010, "shirt": 0.015, "trousers": 0.014, "coat": 0.036, "jacket": 0.030}[kind]
    hem, top, sleeve = 0.0, 9.0, None
    low = {"dress": long or 0.56, "skirt": long or 0.60, "coat": 0.52, "shirt": long or 0.86, "jacket": 0.84, "trousers": 0.10}[kind]
    if kind != "trousers" and kind != "skirt":
        torso(f, man, g)
    if kind in ("dress", "skirt", "coat"):
        wide = {"dress": 0.27, "skirt": 0.29, "coat": 0.20}[kind]
        mid = (R["ank"] + L["ank"]) / 2
        waist = 1.06 if kind != "coat" else 1.1
        f.rod((0, 0.0, waist), (mid[0] * 0.3, mid[1] * 0.35, low - 0.15), 0.105 + g, wide, 0.03, (1.12, 0.86, 1))
        if kind == "skirt":
            f.ball((0, 0.01, 0.97), (0.172 + g, 0.118 + g, 0.13), 0.04)
    if kind in ("shirt", "jacket", "coat"):
        f.ball((0, 0.01, 0.93), (0.170 + g, 0.120 + g, 0.16 + g), 0.05)
        f.rod((0, 0.005, 0.95), (0, 0.005, 1.18), (0.118 if man else 0.095) + g, (0.118 if man else 0.095) + g, 0.05, (1.25, 0.85, 1))
        for S in (R, L):
            arm(f, {**S, "sh": S["sh"] + (-0.022 * np.sign(S["sh"][0]), 0, -0.034)}, man, g * 0.8, 0.018)
    if kind == "trousers":
        f.ball((0, 0.01, 0.95), (0.168 + g, 0.118 + g, 0.13), 0.04)
        for S in (R, L):
            f.rod(S["hip"], S["knee"], 0.080 + g, 0.062 + g, 0.015)
            f.rod(S["knee"], S["ank"] + (0, 0, -0.03), 0.062 + g, 0.062 + g, 0.02)

    def keep(c):
        k = c[:, 2] > low
        if kind in ("trousers", "skirt"):
            return k & (c[:, 2] < 1.055)
        neck = np.hypot(c[:, 0] / (0.085 if kind != "dress" else 0.10), (c[:, 1] - 0.01) / 0.08)
        k &= ~((neck < 1) & (c[:, 2] > 1.40))
        if kind in ("dress", "shirt") and not man:                       # a round neckline at the front
            k &= ~((np.hypot(c[:, 0] / 0.085, (c[:, 2] - 1.46) / 0.10) < 1) & (c[:, 1] < 0.0))
        if kind in ("coat", "jacket"):                                   # the lapels stand open
            k &= ~((np.abs(c[:, 0]) < np.clip((c[:, 2] - 1.17) * 0.24, 0, 0.058)) & (c[:, 1] < -0.02))
        for S in (R, L):
            if kind == "dress":
                k &= ~((np.sign(S["sh"][0]) * c[:, 0] > 0.155) & (c[:, 2] > 1.25))
            else:
                d = S["wri"] - S["elb"]
                d = d / np.linalg.norm(d)
                t = (c - S["wri"]) @ d
                k &= ~((t > -0.015) & (t < 0.25) & (np.linalg.norm(c - S["wri"] - t[:, None] * d, axis=1) < 0.075))
        return k
    V, F = f.surface(0.0, keep)
    if kind in ("dress", "skirt", "coat"):                               # the folds start at the waist and grow to the hem
        a = np.arctan2(V[:, 1], V[:, 0])
        s = np.clip((1.02 - V[:, 2]) / (1.02 - low), 0, 1) ** 1.2
        n = {"dress": 13, "skirt": 17, "coat": 7}[kind]
        w = np.cos(a * n + rng.uniform(0, 6) + 0.8 * np.sin(2 * a + rng.uniform(0, 6))) * 0.028 * s * folds * (0.5 if kind == "coat" else 1)
        r = np.hypot(V[:, 0], V[:, 1]) + 1e-6
        V[:, :2] *= (1 + w / r)[:, None]
    o = add(kind, V, F, m)
    if kind not in ("dress", "skirt"):                                    # tailored: no falling, only creases
        t = bpy.data.textures.new("creases", "CLOUDS")
        t.noise_scale, t.noise_depth = 0.11, 2
        q = o.modifiers.new("creases", "DISPLACE")
        q.texture, q.strength, q.mid_level = t, {"trousers": 0.014, "shirt": 0.022}.get(kind, 0.016), 0.5
        q.texture_coords = "GLOBAL"
    elif body is not None and frames:
        drape(o, body, frames, {"coat": 1.05, "jacket": 1.05}.get(kind, 1.03), stiff=kind in ("coat", "jacket"))
    s = o.modifiers.new("soft", "SMOOTH")
    s.factor, s.iterations = 0.5, 3
    d = o.modifiers.new("thick", "SOLIDIFY")
    d.thickness = 0.006 if kind in ("coat", "jacket") else 0.003
    d.offset = 0
    return o


def drape(o, body, frames, larger=1.03, stiff=False):
    """Lets the cloth fall on the body and keeps the last shape."""
    sc = bpy.context.scene
    sc.frame_start, sc.frame_end = 1, frames
    if "hit" not in body.modifiers:
        c = body.modifiers.new("hit", "COLLISION")
        body.collision.thickness_outer = 0.004
        body.collision.cloth_friction = 12
    z = np.array([v.co.z for v in o.data.vertices])
    vg = o.vertex_groups.new(name="pin")
    top = z > z.max() - 0.03
    for i in np.flatnonzero(top):
        vg.add([int(i)], 1.0, "REPLACE")
    c = o.modifiers.new("cloth", "CLOTH")
    s = c.settings
    s.quality = 6
    s.mass = 0.35 if stiff else 0.2
    s.tension_stiffness = s.compression_stiffness = 25 if stiff else 12
    s.shear_stiffness = 8
    s.bending_stiffness = 1.2 if stiff else 0.15
    s.shrink_min = 1 - larger                          # negative: it grows
    s.vertex_group_mass = "pin"
    s.air_damping = 2
    c.collision_settings.use_self_collision = False
    c.collision_settings.distance_min = 0.004
    c.point_cache.frame_start, c.point_cache.frame_end = 1, frames
    for i in range(1, frames + 1):
        sc.frame_set(i)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), depsgraph=dg)
    old = o.data
    o.modifiers.remove(c)
    o.data = me
    bpy.data.meshes.remove(old)
    me.shade_smooth()
    sc.frame_set(1)


# ---------------------------------------------------------------- CC0 models (Poly Haven, shared/assets/cc0.json)
MODELS = "models"
_loaded = {}


def model(name, loc=(0, 0, 0), turn=0.0, tall=None, wide=None, part=None, tilt=(0, 0), paint=None):
    """One object of a downloaded model, its foot at `loc`. tall, wide: m. part: the names of its pieces that hold this text.
    paint: a material instead of its own."""
    import os
    key = (name, part, paint.name if paint else None)
    if key not in _loaded:
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(MODELS, name, name + ".gltf"))
        new = [o for o in bpy.data.objects if o not in before]
        bpy.context.view_layer.update()
        me = [o for o in new if o.type == "MESH" and (part is None or part in o.name)]
        if not me:
            raise ValueError(f"{name}: no piece {part} in {[o.name for o in new]}")
        for o in me:
            o.data = o.data.copy()
            o.data.transform(o.matrix_world)
            o.parent = None
            o.matrix_world = Matrix()
        for o in new:
            if o not in me:
                bpy.data.objects.remove(o)
        if len(me) > 1:
            with bpy.context.temp_override(active_object=me[0], selected_editable_objects=me, selected_objects=me):
                bpy.ops.object.join()
        o = me[0]
        V = np.empty(len(o.data.vertices) * 3, np.float32)
        o.data.vertices.foreach_get("co", V)
        V = V.reshape(-1, 3)
        lo, hi = V.min(0), V.max(0)
        V -= ((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2])
        o.data.vertices.foreach_set("co", V.ravel())
        o.data.update()
        if paint:
            o.data.materials.clear()
            o.data.materials.append(paint)
        _loaded[key] = (o.data, hi - lo)
        bpy.data.objects.remove(o)
    me, size = _loaded[key]
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    k = tall / size[2] if tall else wide / size[0] if wide else 1.0
    o.scale, o.location, o.rotation_euler = (k,) * 3, loc, (tilt[0], tilt[1], turn)
    o["size"] = [float(v * k) for v in size]
    return o


# ---------------------------------------------------------------- goods
def shoe(kind, m, sole=None, size=0.27):
    """loafer, pump, sneaker, boot: the toe to -y, one shoe. Several parts joined in one object."""
    L = size
    f = Field((-0.07, -0.20, -0.01), (0.07, 0.13, 0.36 if kind == "boot" else 0.15), 0.0045)
    lift = {"pump": 0.065, "boot": 0.030, "loafer": 0.018, "sneaker": 0.022}[kind]
    toe, heel = -L * 0.5, L * 0.36
    z = lambda y: lift * np.clip((y + 0.05) / 0.12, 0, 1)
    w = {"pump": 0.032, "boot": 0.038, "loafer": 0.040, "sneaker": 0.043}[kind]
    up = 0.008 if kind == "pump" else 0.014
    f.rod((0, toe + 0.045, up + 0.018), (0.002, -0.045, up + 0.024), w * 0.72, w * 0.95, 0.03, (1, 1, 0.62))
    f.rod((0.002, -0.045, up + 0.024), (0, heel - 0.035, lift + 0.032), w * 0.95, w * 0.74, 0.03, (1, 1, 0.9))
    f.ball((0, heel - 0.03, lift + 0.045), (w * 0.72, 0.034, 0.045), 0.02)
    f.rod((0, -0.035, up + 0.045), (0, heel - 0.055, lift + 0.07), w * 0.55, w * 0.62, 0.035)
    if kind == "boot":
        f.rod((0, heel - 0.045, lift + 0.07), (0, heel - 0.05, 0.31), 0.041, 0.055, 0.035, (0.95, 1.1, 1))
    top = {"pump": lift + 0.060, "loafer": lift + 0.068, "sneaker": lift + 0.085, "boot": 0.30}[kind]

    def keep(c):
        zz = c[:, 2]
        k = zz < top + 0.0
        if kind != "boot":                                  # the opening for the foot
            k &= ~((np.hypot(c[:, 0] / (w * 0.78), (c[:, 1] - heel + 0.075) / 0.075) < 1) & (zz > lift + 0.035))
        return k & (zz > z(c[:, 1]) * 0.9 + 0.004)
    V, F = f.surface(0, keep)
    o = add("shoe", V, F, m)
    a = o.modifiers.new("soft", "SMOOTH")
    a.factor, a.iterations = 0.5, 4
    d = o.modifiers.new("thick", "SOLIDIFY")
    d.thickness = 0.004
    sole = sole or mat("plain", (34, 28, 24))
    n = 36
    t = np.arange(n) * TAU / n
    X = np.sin(t) * w * (0.86 + 0.14 * np.cos(t))
    Y = (toe + heel) / 2 - np.cos(t) * (heel - toe) / 2
    th = {"sneaker": 0.024, "pump": 0.005}.get(kind, 0.010)
    lo, hi = z(Y) * (1 if kind == "pump" else 0), z(Y) * 0.9 + 0.006 + (th if kind == "sneaker" else 0.004)
    lo = np.where(Y > heel - 0.065, 0 if kind != "pump" else lo, lo if kind == "pump" else np.clip(z(Y) - th, 0, None))
    A = [(x, y, q) for x, y, q in zip(X, Y, lo)] + [(x * 1.03, y * 1.01, q) for x, y, q in zip(X, Y, hi)]
    F = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)] + [tuple(range(n))[::-1], tuple(range(n, 2 * n))]
    s = add("sole", A, F, sole, False)
    out = [o, s]
    if kind == "pump":
        out.append(tube([(0, heel - 0.022, lift), (0, heel - 0.016, lift * 0.5), (0, heel - 0.014, 0)], [0.014, 0.007, 0.005], sole))
    if kind == "sneaker":
        for i in range(5):
            y = -0.065 + i * 0.016
            out.append(tube(smooth_line([(-w * 0.5, y, up + 0.055 + i * 0.006), (0, y - 0.004, up + 0.068 + i * 0.007), (w * 0.5, y, up + 0.055 + i * 0.006)], 4), 0.0028, mat("cloth", (240, 240, 236))))
    return join(out)


def join(objs):
    """Modifiers applied, one object, its origin at 0."""
    dg = bpy.context.evaluated_depsgraph_get()
    V, F, mats, ix, sm = [], [], [], [], []
    for o in objs:
        o.data.update()
    bpy.context.view_layer.update()
    dg.update()
    for o in objs:
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), depsgraph=dg)
        M = np.array(o.matrix_world)
        b = len(V)
        v = np.empty(len(me.vertices) * 3, np.float64)
        me.vertices.foreach_get("co", v)
        V += list(v.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3])
        slot = []
        for q in me.materials:
            if q not in mats:
                mats.append(q)
            slot.append(mats.index(q))
        for p in me.polygons:
            F.append(tuple(b + i for i in p.vertices))
            ix.append(slot[min(p.material_index, len(slot) - 1)] if slot else 0)
            sm.append(p.use_smooth)
        bpy.data.meshes.remove(me)
        bpy.data.objects.remove(o)
    r = add("joined", V, F, None, False)
    for q in mats:
        r.data.materials.append(q)
    r.data.polygons.foreach_set("material_index", ix)
    r.data.polygons.foreach_set("use_smooth", sm)
    return r


def turned(o, loc, turn=0.0, scale=1.0, tilt=(0, 0)):
    o.location, o.rotation_euler, o.scale = loc, (tilt[0], tilt[1], turn), (scale,) * 3
    return o


def bag(kind, m, gold=None, w=0.30, h=0.22, d=0.12):
    """tote, flap, bucket, clutch: the front to -y, the foot at 0."""
    gold = gold or mat("gold")
    n, k = 40, 14
    a = np.arange(n) * TAU / n
    e = 0.34
    sx = np.sign(np.cos(a)) * np.abs(np.cos(a)) ** e
    sy = np.sign(np.sin(a)) * np.abs(np.sin(a)) ** (e * 1.5)
    V = []
    for i in range(k):
        t = i / (k - 1)
        narrow = {"tote": 1.0 + 0.10 * t, "flap": 1 - 0.08 * t, "bucket": 0.82 + 0.2 * t, "clutch": 1.0}[kind]
        deep = {"tote": 1.0 - 0.45 * t, "flap": 1 - 0.55 * t ** 2, "bucket": 0.9 + 0.1 * t, "clutch": 1 - 0.5 * t}[kind]
        r = 1 - 0.10 * (max(0, 0.12 - t) / 0.12) ** 2
        sag = 0.012 * math.sin(math.pi * t)
        V += [(x * w / 2 * narrow * r, (y * d / 2 * deep + np.sign(y) * sag * (1 - abs(x) ** 2)) * r, t * h - 0.008 * t * (1 - abs(x)) * 2) for x, y in zip(sx, sy)]
    F = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(k - 1) for j in range(n)]
    F += [tuple(range(n))[::-1]]
    if kind in ("flap", "clutch"):
        F += [tuple(range((k - 1) * n, k * n))]
    o = add("bag", V, F, m)
    s = o.modifiers.new("thick", "SOLIDIFY")
    s.thickness = 0.003
    out = [o]
    y = -d / 2 - 0.008
    if kind in ("flap", "clutch"):
        u = np.linspace(-1, 1, 15)
        low = h * (0.42 if kind == "flap" else 0.5)
        P, Q = [], []
        for j, t in enumerate(np.linspace(0, 1, 9)):
            zz = h + 0.006 - t * low * (1 - 0.35 * np.abs(u) ** 3)
            yy = np.where(t < 0.08, d * 0.2, y * (0.62 + 0.42 * min(1, t * 1.4)) - 0.004)
            P += [(x * w / 2 * (0.95 + 0.04 * t), float(np.broadcast_to(yy, u.shape)[i]), zz[i]) for i, x in enumerate(u)]
        Q = [(r * 15 + c, r * 15 + c + 1, (r + 1) * 15 + c + 1, (r + 1) * 15 + c) for r in range(8) for c in range(14)]
        fl = add("flap", P, Q, m)
        t = fl.modifiers.new("thick", "SOLIDIFY")
        t.thickness = 0.005
        out += [fl, box(-0.018, 0.018, y - 0.012, y - 0.002, h - low - 0.004, h - low + 0.022, gold, 0.003)]
    if kind == "tote":
        for s_ in (-1, 1):
            hx = w * 0.24
            yy = s_ * d * 0.28
            out.append(tube(smooth_line([(-hx, yy, h * 0.82), (-hx, yy, h * 1.1), (-hx * 0.6, yy, h * 1.48), (0, yy, h * 1.6), (hx * 0.6, yy, h * 1.48), (hx, yy, h * 1.1), (hx, yy, h * 0.82)]), 0.0055, m, 10))
        for x in (-w * 0.24, w * 0.24):
            out.append(lathe([(0.001, 0.004), (0.009, 0.003), (0.009, 0)], gold, (x, y * 0.72, h * 0.82), 16, (math.pi / 2, 0, 0)))
    if kind in ("flap", "bucket"):
        out.append(tube(smooth_line([(-w * 0.47, 0, h * 0.9), (-w * 0.40, 0.0, h * 1.5), (0, 0.01, h * 2.05), (w * 0.40, 0, h * 1.5), (w * 0.47, 0, h * 0.9)]), 0.0045, m if kind == "bucket" else gold, 8))
    return join(out)


def hung(m, long=0.72, seed=0, w=0.40, t=0.06, hook=None):
    """A garment on its hanger seen from the side: the rail runs along x. The hook at 0, 0, 0."""
    r = np.random.default_rng(seed)
    nz, na = 26, 36
    a = np.arange(na) * TAU / na
    V = []
    p = r.uniform(0, 6, 4)
    for i in range(nz):
        q = i / (nz - 1)
        z = -0.09 - q * long
        half = w / 2 * (0.22 + 0.78 * min(1, (q * long + 0.01) / 0.10) ** 0.55) * (1 + 0.05 * q)
        th = t / 2 * (0.5 + 0.5 * min(1, q * 5)) * (1 + 0.35 * q)
        for b in a:
            y = math.copysign(abs(math.cos(b)) ** 0.8, math.cos(b)) * half
            x = math.sin(b) * th + 0.012 * q ** 0.7 * math.sin(y * 42 + p[0] + 2 * q) + 0.006 * math.sin(y * 90 + p[1])
            V.append((x, y, z + 0.012 * math.sin(b * 3 + p[2]) * q))
    F = [(i * na + j, i * na + (j + 1) % na, (i + 1) * na + (j + 1) % na, (i + 1) * na + j) for i in range(nz - 1) for j in range(na)]
    o = add("hung", V, F, m)
    h = tube(smooth_line([(0, 0.0, 0.012), (0.0, 0.018, 0.0), (0, 0.0, -0.022), (0, 0, -0.05), (0, 0.0, -0.085)], 6), 0.0022, hook or mat("metal", (180, 180, 180)), 8)
    return join([o, h])


def folded(colours, rng, w=0.30, d=0.26, kind="knit"):
    """A pile of folded pullovers."""
    out, z = [], 0.0
    for c in colours:
        t = rng.uniform(0.035, 0.05)
        b = box(-w / 2, w / 2, -d / 2, d / 2, 0, t, mat(kind, c), 0.018)
        b.location = (rng.uniform(-0.008, 0.008), rng.uniform(-0.01, 0.01), z + t / 2)
        b.rotation_euler = (0, 0, rng.uniform(-0.05, 0.05))
        b2 = box(-w / 2 + 0.004, w / 2 - 0.006, -d / 2 - 0.003, d / 2 - 0.02, 0, t * 0.45, mat(kind, c), 0.01)
        b2.location = (b.location[0], b.location[1], z + t * 0.27)
        b2.rotation_euler = b.rotation_euler
        out += [b, b2]
        z += t * 0.97
    return join(out)


def books(x0, x1, y, z, rng, high=0.22, deep=0.15, lean=True):
    """A row of books, their backs to the street, with titles that nobody can read."""
    pal = ((126, 40, 36), (38, 66, 92), (214, 200, 168), (60, 84, 60), (190, 132, 48), (48, 44, 54), (178, 172, 160), (28, 30, 34), (166, 78, 52), (92, 110, 122), (226, 220, 208), (108, 54, 74))
    x = x0
    while x < x1 - 0.012:
        w, h = rng.uniform(0.014, 0.042), high * rng.uniform(0.74, 1.0)
        if x + w > x1:
            break
        c = pal[int(rng.integers(len(pal)))]
        d = deep * rng.uniform(0.85, 1.0)
        box(x, x + w - 0.001, y, y + d, z, z + h, mat("paper", c), 0.002)
        ink = (232, 220, 190) if sum(c) < 400 else (60, 50, 44)
        k = rng.uniform(0.55, 0.72)
        box(x + w * 0.3, x + w * 0.62, y - 0.0006, y + 0.001, z + h * (k - 0.28), z + h * k, mat("paper", ink), 0)
        if rng.random() < 0.5:
            for q in (0.1, 0.88):
                box(x + 0.0005, x + w - 0.0015, y - 0.0005, y + 0.001, z + h * q, z + h * q + 0.004, mat("gold"), 0)
        x += w
        if lean and rng.random() < 0.035:
            x += rng.uniform(0.02, 0.06)


def cover(rng, w=0.15, h=0.22, tilt=0.18, style=None):
    """A book that stands and shows its cover: an invented one. At 0, 0, 0."""
    from PIL import Image, ImageDraw, ImageFilter
    pal = (((196, 70, 52), (244, 226, 190)), ((28, 62, 84), (236, 186, 92)), ((236, 228, 212), (178, 52, 44)), ((58, 92, 70), (238, 226, 198)), ((232, 178, 70), (40, 44, 60)), ((40, 38, 46), (212, 96, 76)))
    a, b = pal[int(rng.integers(len(pal)))]
    im = Image.new("RGB", (150, 220), a)
    d = ImageDraw.Draw(im)
    k = int(rng.integers(4)) if style is None else style
    if k == 0:
        d.ellipse([30, 70, 120, 160], fill=b)
        d.rectangle([0, 130, 150, 176], fill=tuple(int(v * 0.7) for v in a))
    elif k == 1:
        for i in range(5):
            y = 90 + 22 * i
            d.polygon([(0, y + 20), (40 + 9 * i, y - 14), (90 - 6 * i, y + 12), (120, y - 20), (150, y + 6), (150, 220), (0, 220)], fill=tuple(int(a[j] + (b[j] - a[j]) * (i + 1) / 5) for j in range(3)))
    elif k == 2:
        for i in range(6):
            d.rectangle([20 + 19 * i, 100 - int(rng.integers(0, 40)), 32 + 19 * i, 180], fill=b)
    else:
        d.rectangle([22, 66, 128, 180], outline=b, width=3)
        d.polygon([(75, 84), (112, 160), (38, 160)], fill=b)
    for i, (x0, x1) in enumerate(((22, 128), (34, 116))):
        d.rectangle([x0, 20 + 18 * i, x1, 31 + 18 * i], fill=b)
    d.rectangle([46, 196, 104, 202], fill=b)
    o = box(-w / 2, w / 2, 0.002, 0.026, 0, h, mat("paper", tuple(int(v * 0.8) for v in a)), 0.001)
    p = plane(-w / 2, w / 2, 0, h, 0.0, picture(im, 0.35))
    for q in (o, p):
        q.location = (q.location[0], q.location[1], q.location[2])
    r = bpy.data.objects.new("cover", None)
    bpy.context.scene.collection.objects.link(r)
    o.parent = p.parent = r
    r.rotation_euler = (-tilt, 0, 0)
    return r


def loaf(m, long=0.28, w=0.055, cuts=4, seed=0):
    """Bread with cuts, along x, lying at 0."""
    f = Field((-long / 2 - 0.03, -w - 0.03, -0.01), (long / 2 + 0.03, w + 0.03, w * 1.9), 0.006)
    f.rod((-long / 2 + w * 0.7, 0, w * 0.72), (long / 2 - w * 0.7, 0, w * 0.72), w * 0.94, w * 0.94, 0.02, (1, 1, 0.78))
    X = f.X
    for i in range(cuts):
        c = (i + 0.5) / cuts * long * 0.8 - long * 0.4
        u = X[..., 0] - c - X[..., 1] * 0.7
        f.D += 0.011 * np.exp(-(u / 0.008) ** 2) * (X[..., 2] > w * 0.6) * (np.abs(X[..., 1]) < w * 0.75) - 0.005 * np.exp(-((u - 0.016) / 0.008) ** 2) * (X[..., 2] > w * 0.6)
    V, F = f.surface()
    r = np.random.default_rng(seed)
    V *= 1 + 0.02 * np.sin(V * 40 + r.uniform(0, 6, 3))[:, [1, 2, 0]]
    V[:, 2] = np.maximum(V[:, 2], 0)
    return add("loaf", V, F, m)


def cake(rng, r=0.11, h=0.08, base=(246, 236, 222), top=(160, 40, 48), fruit=True):
    """A round cake with cream roses and berries, at 0."""
    out = [lathe([(0.001, 0), (r, 0), (r, h * 0.92), (r * 0.97, h), (0.001, h)], mat("ceramic", base), n=64)]
    out.append(lathe([(r * 0.93, h * 0.995), (r * 0.9, h + 0.004), (0.001, h + 0.004)], mat("gloss", top), n=64))
    n = 12
    rose = [(0.001, 0.022), (0.006, 0.018), (0.008, 0.012), (0.014, 0.010), (0.016, 0.003), (0.013, 0)]
    for i in range(n):
        a = i * TAU / n
        out.append(lathe(rose, mat("ceramic", (250, 244, 234)), (math.cos(a) * r * 0.82, math.sin(a) * r * 0.82, h), 14, wave=lambda t, k: 1 + 0.16 * math.sin(6 * t + 5 * k)))
        if fruit:
            a += 0.5 * TAU / n
            out.append(lathe([(0.001, 0.018), (0.008, 0.014), (0.0095, 0.008), (0.006, 0.001), (0.001, 0)], mat("gloss", (150, 20, 34)), (math.cos(a) * r * 0.55, math.sin(a) * r * 0.55, h + 0.003), 14))
    for z in (0.012, h * 0.9):
        out.append(tube([(math.cos(a) * (r + 0.002), math.sin(a) * (r + 0.002), z) for a in np.arange(64) * TAU / 64], 0.0045, mat("ceramic", (250, 244, 234)), 8, closed=True))
    return join(out)


def stand(loc, r=0.14, h=0.14, m=None, n=48):
    """A cake stand with a foot."""
    return lathe([(0.001, 0), (r * 0.5, 0), (r * 0.46, 0.008), (0.014, 0.02), (0.010, h * 0.5), (0.016, h - 0.014), (r * 0.98, h - 0.01), (r, h + 0.004), (r * 0.97, h), (0.001, h)], m or mat("ceramic", (244, 244, 240)), loc, n)


def rose_bloom(m, r, seed):
    """One bloom of wrapped petals, open to +z."""
    g = np.random.default_rng(seed)
    V, F = [], []
    for k in range(13):
        q = (k + 1) / 13
        a0, wide = k * 2.4 + g.uniform(-0.2, 0.2), 1.5 - 0.5 * q
        R, open_ = r * (0.18 + 0.72 * q), 0.25 + 1.05 * q
        b = len(V)
        for i in range(6):
            t = i / 5
            for j in range(7):
                u = (j / 6 - 0.5) * 2
                a = a0 + u * wide * (0.45 + 0.55 * math.sin(math.pi * min(1, 0.15 + 0.8 * t)))
                rr = R * (0.28 + 0.72 * t ** 0.7) + r * 0.22 * open_ * t ** 3
                z = r * (1.25 - 0.55 * q) * t * (1 - 0.22 * u * u * t) - r * 0.22 * open_ * t ** 4
                V.append((rr * math.cos(a), rr * math.sin(a), z))
        F += [(b + i * 7 + j, b + i * 7 + j + 1, b + (i + 1) * 7 + j + 1, b + (i + 1) * 7 + j) for i in range(5) for j in range(6)]
    return add("rose", V, F, m)


def daisy(m, r, seed, n=18, heart=(226, 170, 40)):
    V, F = [], []
    g = np.random.default_rng(seed)
    for k in range(n):
        a = k * TAU / n + g.uniform(-0.06, 0.06)
        c, s, lift = math.cos(a), math.sin(a), g.uniform(0.0, 0.25)
        b = len(V)
        for i in range(5):
            t = i / 4
            w = r * 0.17 * math.sin(math.pi * (0.16 + 0.78 * t))
            x, z = r * (0.16 + 0.84 * t), r * (lift * t - 0.15 * t * t + 0.02 * (k % 2))
            V += [(x * c - w * s, x * s + w * c, z), (x * c + w * s, x * s - w * c, z)]
        F += [(b + 2 * i, b + 2 * i + 1, b + 2 * i + 3, b + 2 * i + 2) for i in range(4)]
    o = add("daisy", V, F, m)
    return join([o, lathe([(0.001, r * 0.14), (r * 0.12, r * 0.11), (r * 0.2, 0.0)], mat("petal", heart), (0, 0, 0), 14)])


def leaves(n, rng, r=0.12, h=0.18, m=None, long=0.14, wide=0.03):
    """A tuft of leaves out of one point."""
    V, F = [], []
    for k in range(n):
        a, out = rng.uniform(0, TAU), rng.uniform(0.25, 1.0)
        c, s = math.cos(a), math.sin(a)
        L, w = long * rng.uniform(0.7, 1.2), wide * rng.uniform(0.7, 1.2)
        x0, z0 = r * out * 0.55, h * rng.uniform(0.3, 1.0)
        b = len(V)
        for i in range(6):
            t = i / 5
            x, z = x0 + L * t * (0.35 + 0.65 * out), z0 + L * (0.75 * t - 1.0 * out * t * t)
            q = w * math.sin(math.pi * min(1, 0.08 + 0.92 * t)) * 0.5
            V += [(x * c - q * s, x * s + q * c, z + q * 0.5), (x * c, x * s, z), (x * c + q * s, x * s - q * c, z + q * 0.5)]
        F += [(b + 3 * i + j, b + 3 * i + j + 1, b + 3 * i + j + 4, b + 3 * i + j + 3) for i in range(5) for j in range(2)]
    return add("leaves", V, F, m or mat("leaf", (62, 96, 44)))


def bouquet(loc, colour, rng, kind="rose", n=22, r=0.13, high=0.34, pot="bucket", potm=None, leaf=(58, 92, 46)):
    """Flowers in a bucket: the blooms on a dome over their leaves."""
    x, y, z = loc
    ph = high * 0.62
    pm = potm or mat("metal", (150, 154, 156))
    lathe([(0.001, 0.002), (r * 0.62, 0), (r * 0.86, ph), (r * 0.9, ph + 0.004), (r * 0.83, ph), (r * 0.6, 0.01)], pm, loc, 40)
    lathe([(0.001, ph * 0.9), (r * 0.82, ph * 0.9)], mat("leaf", (34, 48, 26)), loc, 24)
    tuft = leaves(int(n * 3.2), rng, r * 1.15, high * 0.55, mat("leaf", leaf), high * 0.5, 0.035)
    tuft.location = (x, y, z + ph * 0.75)
    tones = [colour] if isinstance(colour[0], (int, float)) else list(colour)
    kinds = [(rose_bloom(mat("petal", c), 0.034, i) if kind == "rose" else daisy(mat("petal", c), 0.042, i)) for i, c in enumerate(tones)]
    for i in range(n):
        q = (i + 0.5) / n
        a, t = i * 2.39996, math.sqrt(q)
        px, py = x + r * 1.15 * t * math.cos(a), y + r * 1.15 * t * math.sin(a)
        pz = z + ph + high * (0.52 - 0.34 * t * t) + rng.uniform(-0.02, 0.02)
        b = kinds[i % len(kinds)]
        k = rng.uniform(0.8, 1.2)
        d = Vector((t * math.cos(a), t * math.sin(a), 0.85))
        again(b, (px, py, pz), (d.to_track_quat("Z", "Y").to_matrix() @ Matrix.Rotation(rng.uniform(0, 6), 3, "Z")).to_euler(), k)
        tube([(x + r * 0.5 * t * math.cos(a), y + r * 0.5 * t * math.sin(a), z + ph * 0.8), (px, py, pz)], 0.0022, mat("leaf", leaf), 6)
    for b in kinds:
        bpy.data.objects.remove(b)


def bottle(m, h=0.30, r=0.038, label=(236, 228, 208), cap=(120, 30, 34), kind="bordeaux"):
    """Wine bottle at 0: dark glass, a label, a capsule."""
    P = {"bordeaux": [(0.001, 0), (r, 0.002), (r, h * 0.62), (r * 0.86, h * 0.69), (r * 0.38, h * 0.78), (r * 0.36, h)],
         "burgundy": [(0.001, 0), (r * 1.08, 0.002), (r * 1.08, h * 0.48), (r * 0.8, h * 0.63), (r * 0.38, h * 0.82), (r * 0.36, h)],
         "spirit": [(0.001, 0), (r * 1.15, 0.002), (r * 1.15, h * 0.66), (r * 0.9, h * 0.74), (r * 0.34, h * 0.78), (r * 0.34, h)]}[kind]
    out = [lathe(P, m, n=28)]
    if label:
        q = P[1][0] + 0.0006
        out.append(lathe([(q, h * 0.16), (q, h * 0.44)], mat("paper", label), n=28))
        out.append(lathe([(q + 0.0003, h * 0.33), (q + 0.0003, h * 0.36)], mat("paper", cap), n=28))
    c = P[-1][0] + 0.001
    out.append(lathe([(c, h * 0.84), (c, h + 0.001), (0.001, h + 0.002)], mat("gloss", cap), n=20))
    return join(out)


def bicycle(m, loc=(0, 0, 0), turn=0.0):
    """A racing bicycle, its length along x, standing at 0."""
    black, steel = mat("plain", (26, 26, 28)), mat("metal", (196, 196, 198))
    R, a, b = 0.335, (-0.49, 0, 0.335), (0.50, 0, 0.335)
    bb, st_, hd, hl = (-0.08, 0, 0.27), (-0.22, 0, 0.80), (0.33, 0, 0.84), (0.37, 0, 0.70)
    o = []
    for c in (a, b):
        o.append(tube([(c[0] + R * math.cos(t), 0, c[2] + R * math.sin(t)) for t in np.arange(72) * TAU / 72], 0.013, black, 10, closed=True))
        o.append(tube([(c[0] + (R - 0.022) * math.cos(t), 0, c[2] + (R - 0.022) * math.sin(t)) for t in np.arange(72) * TAU / 72], 0.010, steel, 8, closed=True))
        for k in range(20):
            t = k * TAU / 20
            o.append(tube([(c[0], 0.02 * (-1) ** k, c[2]), (c[0] + (R - 0.025) * math.cos(t), 0, c[2] + (R - 0.025) * math.sin(t))], 0.0011, steel, 4))
        o.append(tube([(c[0], -0.05, c[2]), (c[0], 0.05, c[2])], 0.016, steel, 12))
    for p, q, r in ((bb, st_, 0.016), (st_, hd, 0.016), (bb, hl, 0.020), (hd, hl, 0.019)):
        o.append(tube([p, q], r, m, 14))
    for s in (-1, 1):
        o.append(tube([(bb[0], s * 0.02, bb[2]), (a[0], s * 0.05, a[2])], 0.009, m, 10))
        o.append(tube([(st_[0] + 0.01, s * 0.01, st_[2] - 0.04), (a[0], s * 0.05, a[2])], 0.008, m, 10))
        o.append(tube(smooth_line([(hl[0], s * 0.03, hl[2]), (0.42, s * 0.045, 0.55), (b[0], s * 0.05, b[2])], 6), 0.010, m, 10))
    o.append(tube([st_, (-0.25, 0, 0.93)], 0.013, black, 12))
    o.append(tube(smooth_line([(-0.38, 0, 0.955), (-0.27, 0, 0.945), (-0.14, 0, 0.945)], 6), np.r_[np.linspace(0.055, 0.03, 7), np.linspace(0.028, 0.014, 6)], black, 14))
    o.append(tube([hd, (0.32, 0, 0.90), (0.41, 0, 0.92)], 0.014, black, 10))
    for s in (-1, 1):
        o.append(tube(smooth_line([(0.41, 0, 0.92), (0.41, s * 0.19, 0.92), (0.48, s * 0.21, 0.92), (0.51, s * 0.21, 0.85), (0.46, s * 0.21, 0.79), (0.40, s * 0.21, 0.79)], 6), 0.013, black, 10))
    o.append(lathe([(0.001, 0.004), (0.095, 0.003), (0.095, -0.003), (0.001, -0.004)], steel, (bb[0], -0.045, bb[2]), 40, (math.pi / 2, 0, 0)))
    o.append(tube([(bb[0], -0.06, bb[2]), (bb[0] + 0.15, -0.07, bb[2] - 0.08)], 0.009, black, 8))
    o.append(box(bb[0] + 0.11, bb[0] + 0.19, -0.13, -0.07, bb[2] - 0.095, bb[2] - 0.07, black, 0.004))
    j = join(o)
    j.location, j.rotation_euler = loc, (0, 0, turn)
    return j
