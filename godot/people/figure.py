"""The figure under the clothes: joints, torso, face, hands, and the tools that make a part of it into a mesh with weights.

All figures share the same joints, so they share their movements; what differs is how wide, how round and, in the game, how tall they are.
"""
from dataclasses import dataclass, field
import numpy as np
import sdf as S
from sdf import V

ARM = np.array([0.55, 0.0, -0.835]); ARM /= np.linalg.norm(ARM)
SH = np.array([0.172, -0.012, 1.395])
EL = SH + ARM * 0.265 + [0, -0.012, 0]
WR = EL + ARM * 0.245 + [0, 0.018, 0]
JOINTS = {                                     # bone: (parent, where it turns); _r is mirrored
    "hips": (None, (0, 0, 0.93)), "spine": ("hips", (0, 0, 1.05)), "chest": ("spine", (0, -0.005, 1.20)),
    "neck": ("chest", (0, -0.012, 1.45)), "head": ("neck", (0, 0.0, 1.515)),
    "shoulder": ("chest", (0.045, -0.01, 1.39)), "arm": ("shoulder", tuple(SH)), "fore": ("arm", tuple(EL)), "hand": ("fore", tuple(WR)),
    "fingers": ("hand", tuple(WR + ARM * 0.085)),
    "thigh": ("hips", (0.092, 0, 0.90)), "shin": ("thigh", (0.098, 0.008, 0.485)), "foot": ("shin", (0.102, -0.012, 0.085)),
    "toe": ("foot", (0.108, 0.115, 0.025))}
TWO = ["shoulder", "arm", "fore", "hand", "fingers", "thigh", "shin", "foot", "toe"]


def bones():
    """name -> (parent, place), the whole skeleton; a parent comes before its children. Right is +x."""
    out = {}
    for n, (p, at) in JOINTS.items():
        for s, e in ((1, "_r"), (-1, "_l")) if n in TWO else ((1, ""),):
            out[n + e] = (None if p is None else (p + e if p in TWO else p), np.array([at[0] * s, at[1], at[2]]))
    return out


BONES = bones()
NAMES = list(BONES)
# what of a limb belongs to a bone: a stick from its joint to the next
ENDS = {"hips": (0, 0, 0.99), "spine": (0, 0, 1.15), "chest": (0, -0.005, 1.38), "neck": (0, -0.008, 1.50), "head": (0, 0.01, 1.75)}


def stick(n):
    a = BONES[n][1]
    kids = [k for k, (p, _) in BONES.items() if p == n]
    if n in ENDS:
        return a, np.array(ENDS[n])
    if kids:
        return a, BONES[kids[0]][1]
    d = np.array([0, 0.09, 0]) if n.startswith("toe") else ARM * [1 if n.endswith("_r") else -1, 1, 1] * 0.08
    return a, a + d


def weights(p, names, sharp=0.022):
    """(n, 4) bone numbers and weights, by the distance to the bones' sticks."""
    d = []
    for n in names:
        a, b = stick(n)
        ab = b - a
        t = np.clip((p - a) @ ab / (ab @ ab), 0, 1)
        d.append(np.linalg.norm(p - a - t[:, None] * ab, axis=1))
    d = np.stack(d, 1)
    w = np.exp(-(d - d.min(1, keepdims=True)) / sharp)
    return top4(w, [NAMES.index(n) for n in names])


def top4(w, idx):
    idx = np.array(idx)
    k = min(4, w.shape[1])
    o = np.argsort(-w, 1)[:, :k]
    ww = np.take_along_axis(w, o, 1)
    ii = idx[o]
    if k < 4:
        ww = np.pad(ww, ((0, 0), (0, 4 - k)))
        ii = np.pad(ii, ((0, 0), (0, 4 - k)))
    return ii, ww / ww.sum(1, keepdims=True)


def only(name):
    return lambda p: (np.full((len(p), 4), NAMES.index(name)), np.tile([1.0, 0, 0, 0], (len(p), 1)))


ARMS = ["arm_r", "fore_r", "hand_r", "arm_l", "fore_l", "hand_l"]
TORSO = ["hips", "spine", "chest", "neck", "shoulder_r", "shoulder_l"]
LEGS = ["hips", "thigh_r", "shin_r", "foot_r", "thigh_l", "shin_l", "foot_l"]


@dataclass
class Part:
    """A piece with one cloth and colour. kind: the number of the cloth in shaders/person.gdshader."""
    name: str
    kind: int
    color: object                              # sRGB (r, g, b) 0..1, or a function of the points
    p: np.ndarray = None
    f: np.ndarray = None
    n: np.ndarray = None
    bones: tuple = None
    wind: np.ndarray = None                    # 0..1, how far the wind moves it
    shapes: dict = field(default_factory=dict) # of the face: name -> moved points
    sides: int = 1                             # 2: seen from both sides
    field: object = None
    extra: np.ndarray = None                   # of an eye: where on it (looking ahead is 0, 0, 1)


def decimate(p, f, target):
    """Blender's collapse; keeps the outline."""
    if len(f) <= target:
        return p, f
    import bpy
    me = bpy.data.meshes.new("d")
    me.from_pydata(p.tolist(), [], f.tolist())
    ob = bpy.data.objects.new("d", me)
    bpy.context.collection.objects.link(ob)
    m = ob.modifiers.new("d", "DECIMATE")
    m.ratio = target / len(f)
    m.use_collapse_triangulate = True
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    out = ev.to_mesh()
    q = np.empty(len(out.vertices) * 3, np.float32)
    out.vertices.foreach_get("co", q)
    out.calc_loop_triangles()
    t = np.empty(len(out.loop_triangles) * 3, np.int32)
    out.loop_triangles.foreach_get("vertices", t)
    ev.to_mesh_clear()
    bpy.data.objects.remove(ob)
    bpy.data.meshes.remove(me)
    return q.reshape(-1, 3), t.reshape(-1, 3)


def carve(name, kind, color, field_, lo, hi, step, tris, bones_, wind=None, keep_above=None):
    """A part out of a distance field."""
    p, f = S.mesh(field_, lo, hi, step)
    p, f = decimate(p, f, tris if tris < 300 else int(300 + (tris - 300) * 0.55))
    part = Part(name, kind, color, p, f, S.normals(field_, p), bones_(p), field=field_)
    part.wind = np.zeros(len(p)) if wind is None else wind(p)
    return part


def mirrored(a, name=None):
    """The same part on the left side."""
    swap = np.array([NAMES.index(n[:-2] + "_l") if n.endswith("_r") else (NAMES.index(n[:-2] + "_r") if n.endswith("_l") else i)
                     for i, n in enumerate(NAMES)])
    m = V(-1, 1, 1)
    b = Part(name or a.name + "_l", a.kind, a.color, a.p * m, a.f[:, ::-1], a.n * m, (swap[a.bones[0]], a.bones[1]), a.wind, sides=a.sides)
    b.field = (lambda g: lambda p: g(p * m))(a.field) if a.field else None
    b.shapes = {k: v * m for k, v in a.shapes.items()}
    b.extra = None if a.extra is None else a.extra * m
    return b


def sheet(name, kind, color, fn, nu, nv, bones_, wind, closed=False, sides=2):
    """A cloth out of fn(u, v) -> points, u and v in 0..1 (v down)."""
    u = np.linspace(0, 1, nu + 1)
    v = np.linspace(0, 1, nv + 1)
    U, W = np.meshgrid(u, v, indexing="ij")
    p = fn(U.ravel(), W.ravel()).astype(np.float32)
    i = lambda a, b: a * (nv + 1) + b
    A, B = np.meshgrid(np.arange(nu), np.arange(nv), indexing="ij")
    A, B = A.ravel(), B.ravel()
    f = np.concatenate([np.stack([i(A, B), i(A, B + 1), i(A + 1, B)], 1), np.stack([i(A + 1, B), i(A, B + 1), i(A + 1, B + 1)], 1)])
    e = 1e-3
    du = fn(np.clip(U.ravel() + e, 0, 1 if not closed else 2), W.ravel()) - fn(np.clip(U.ravel() - e, 0 if not closed else -1, 1), W.ravel())
    dv = fn(U.ravel(), np.clip(W.ravel() + e, 0, 1)) - fn(U.ravel(), np.clip(W.ravel() - e, 0, 1))
    n = np.cross(dv, du)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    part = Part(name, kind, color, p, f, n.astype(np.float32), bones_(p), wind(U.ravel(), W.ravel()), sides=sides)
    return part


# ---------------------------------------------------------------- the body
def torso(wide=1.0, belly=0.0, woman=0.0, slim=1.0):
    w, s = wide, slim
    hip = 1 + 0.07 * woman
    waist = 1 - 0.13 * woman
    chest = 1 - 0.06 * woman
    base = S.rings([(0.83, 0.150 * w * hip, 0.098, -0.008, 2.2), (0.93, 0.166 * w * hip, 0.114 * s, -0.008, 2.3), (1.06, 0.146 * w * waist, 0.102 * s, 0.0, 2.3),
                    (1.20, 0.162 * w * chest, 0.116 * s, 0.002, 2.4), (1.31, 0.172 * w * chest, 0.118 * s, -0.002, 2.5), (1.385, 0.150 * w, 0.098, -0.012, 2.4),
                    (1.44, 0.085, 0.072, -0.016, 2.1), (1.48, 0.062, 0.060, -0.014, 2.0)])
    parts = [base, S.mirror(S.limb((0.05, -0.012, 1.385), (0.165 * (0.6 + 0.4 * w), -0.012, 1.382), 0.058, 0.062))]
    if belly:
        parts.append(S.egg((0, 0.045 + 0.02 * belly, 1.055), (0.150 + 0.02 * belly, 0.085 + 0.075 * belly, 0.145)))
    if woman:
        parts.append(S.mirror(S.egg((0.066, 0.083, 1.275), (0.060, 0.052 * woman, 0.058))))
    return S.soft(0.045, *parts)


def sleeve(r0, r1, upto=1.0):
    """One arm (right) with the given half widths; `upto`: where it ends, 1 is the wrist, 0.45 a short sleeve."""
    a, b, c = SH + [-0.015, 0, 0.0], EL, WR
    if upto <= 0.5:
        end = a + (b - a) * (upto * 2)
        return S.limb(a, end, r0, r0 * 0.96)
    end = b + (c - b) * (upto * 2 - 1)
    return S.soft(0.02, S.limb(a, b, r0, (r0 + r1) / 2), S.limb(b, end, (r0 + r1) / 2, r1))


def leg(r0, r1, r2, upto=0.09):
    h, k, a = (np.array(JOINTS[n][1]) for n in ("thigh", "shin", "foot"))
    t = (k[2] - upto) / (k[2] - a[2])
    e = k + (a - k) * t
    return S.soft(0.03, S.limb(h + [0, 0, -0.02], k, r0, r1), S.limb(k, e, r1, r2))


def folds(seed=0.0, size=0.045, deep=0.004, where=None):
    """Creases: noise stretched sideways, sharper on top than below."""
    def g(p):
        q = p * V(0.55, 0.55, 1.25) + seed * 7.3
        n = S.noise(q, size) + 0.5 * S.noise(q * 1.9 + 3, size)
        r = 1 - np.abs(n) * 1.7
        m = 1.0 if where is None else where(p)
        return deep * np.clip(r, -0.4, 1) * m
    return g


def near(c, r):
    c = V(*c)
    return lambda p: np.exp(-((np.linalg.norm(p - c, axis=1) / r) ** 2))


# ---------------------------------------------------------------- hands
def hand(skin, glove=None):
    d = ARM
    y = np.array([0, 1.0, 0])
    nrm = np.cross(d, y)                       # away from the body's side
    nrm = nrm / np.linalg.norm(nrm)
    nrm = nrm if nrm[0] > 0 else -nrm
    at = lambda a, b, c: tuple(WR + d * a + y * b + nrm * c)
    palm = S.soft(0.015, S.limb(at(-0.01, 0, 0), at(0.02, 0, 0), 0.026, 0.027), S.limb(at(0.035, 0.016, 0.0), at(0.082, 0.021, 0.0), 0.017, 0.0155),
                  S.limb(at(0.035, -0.014, 0.0), at(0.078, -0.022, 0.0), 0.017, 0.0145), S.limb(at(0.04, 0, 0.0), at(0.08, 0.0, 0.002), 0.018, 0.016))
    fing = []
    for b, l, r in [(0.030, 0.070, 0.0108), (0.0095, 0.078, 0.0112), (-0.0115, 0.073, 0.0108), (-0.031, 0.058, 0.0095)]:
        k0, k1, k2 = at(0.08, b, 0.0), at(0.08 + l * 0.52, b * 1.08, -0.005), at(0.08 + l * 0.95, b * 1.08, -0.022)
        fing.append(S.soft(0.006, S.limb(k0, k1, r, r * 0.95), S.limb(k1, k2, r * 0.95, r * 0.82)))
    thumb = S.soft(0.008, S.limb(at(0.02, 0.018, -0.006), at(0.055, 0.046, -0.014), 0.017, 0.0125), S.limb(at(0.055, 0.046, -0.014), at(0.092, 0.055, -0.020), 0.0125, 0.0098))
    f = S.soft(0.007, palm, S.union(*fing))
    f = S.soft(0.012, f, thumb)

    def w(p):
        t = (p - WR) @ d
        k = np.clip((t - 0.066) / 0.03, 0, 1) * np.clip(((p - WR) @ y < 0.038) | (t > 0.1), 0, 1)
        h = np.clip(1 - (t + 0.03) / 0.03, 0, 1)
        return top4(np.stack([np.clip(1 - k - h, 0, 1), k, h], 1), [NAMES.index(n) for n in ("hand_r", "fingers_r", "fore_r")])
    lo = WR + d * 0.07 - 0.14
    hi = WR + d * 0.07 + 0.14
    r = carve("hand_r", 0 if glove is None else 5, skin if glove is None else glove, f, lo, hi, 0.0035, 1300, w)
    return [r, mirrored(r, "hand_l")]


def bigger(parts, head_=1.17, hand_=1.14):
    """Large heads and hands: figures out of a cartoon, readable from a passing car. Hats, hair, glasses and what a hand holds grow along."""
    i, pair = NAMES.index("head"), {}
    for n in ("hand_r", "hand_l"):
        pair[NAMES.index(n)] = BONES[n][1]
        pair[NAMES.index("fingers" + n[4:])] = BONES[n][1]
    for a in parts:
        b, w = a.bones
        k = (w * (b == i)).sum(1)[:, None]
        c = np.array(JOINTS["head"][1])
        # also the neck's upper end, or the head would sit beside it
        if a.name.startswith(("lid", "eye", "lash", "lens", "teeth")):
            k = np.ones_like(k)
        move = lambda p: p + (p - c) * (head_ - 1) * k
        a.shapes = {n: move(q).astype(np.float32) for n, q in a.shapes.items()}
        rest = a.p
        a.p = move(a.p)
        for j, at in pair.items():
            m = (w * (b == j)).sum(1)[:, None]
            a.p = a.p + (rest - at) * (hand_ - 1) * m
        a.p = a.p.astype(np.float32)
    return parts
