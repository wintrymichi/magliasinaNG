"""Heads: a skull, a jaw, cheeks, nose, lips and ears melted together, eyes with lids that close, hair in locks."""
import numpy as np
import sdf as S
from sdf import V
import figure as G
from figure import Part, NAMES

H = np.array(G.JOINTS["head"][1])              # the head's own zero, the top of the neck
EYE = np.array([0.0345, 0.0765, 0.128])
RE = 0.0228


def head(skin, jaw=1.0, chin=1.0, nose=1.0, hook=0.0, cheeks=1.0, long=1.0, lips=1.0, brow=1.0, ears=1.0, wide=1.0, old=0.0, double=0.0, lip_color=None, blush=0.35, stubble=0.0,
         eye=(0.25, 0.14, 0.07), lid=0.25, shadow=None, smile=0.3, neck=1.0):
    """The parts of a bare head. Numbers are 1 for the ordinary."""
    z0 = 0.018 - 0.012 * (long - 1) * 4
    w = wide
    # the lips follow a small arc: the corners up for a smile
    up = 0.005 * smile
    skull = S.egg((0, -0.008, 0.160), (0.087 * w, 0.103, 0.100))
    face = S.egg((0, 0.022, 0.088), (0.072 * w, 0.072, 0.083))
    bone = S.egg((0, 0.018, 0.048), (0.060 * jaw * w, 0.064, 0.042))
    f = S.soft(0.035, skull, face, bone)
    f = S.soft(0.022, f, S.egg((0, 0.066 + 0.006 * (chin - 1), 0.022 + z0 * 0.2), (0.027 * jaw, 0.020 * chin, 0.018)))
    f = S.soft(0.026, f, S.mirror(S.egg((0.042 * w, 0.058, 0.082), (0.027 * cheeks, 0.022 * cheeks, 0.024 * cheeks))))
    # the sockets, then the brow above them
    f = S.cut(0.016, f, S.mirror(S.egg((0.0355, 0.108, 0.1285), (0.026, 0.024, 0.0185))))
    f = S.soft(0.014, f, S.mirror(S.limb((0.014, 0.0865, 0.1515), (0.052, 0.071, 0.153), 0.0085 * brow, 0.0065 * brow)))
    n = nose
    tip = (0, 0.103 + 0.014 * n, 0.094 - 0.005 * hook)
    f = S.soft(0.012, f, S.soft(0.012, S.limb((0, 0.084, 0.142), (0, 0.098 + 0.007 * n + 0.006 * hook, 0.115), 0.0085, 0.0095 * n), S.limb((0, 0.098 + 0.007 * n + 0.006 * hook, 0.115), tip, 0.0095 * n, 0.0135 * n)),)
    f = S.soft(0.007, f, S.mirror(S.egg((0.0125 * n, 0.0975 + 0.004 * n, 0.0905), (0.0085 * n, 0.011, 0.008))))
    f = S.cut(0.004, f, S.mirror(S.egg((0.0065 * n, 0.103 + 0.007 * n, 0.0825), (0.0035, 0.006, 0.0045))))
    # lips, a little in front of the teeth, and the mouth between them
    zm = 0.0575
    arc = lambda x: up * (x / 0.026) ** 2
    f = S.soft(0.010, f, S.egg((0, 0.076, zm), (0.032, 0.0165, 0.019)))
    lp = lips
    for z, r, y in ((zm + 0.0060, 0.0050 * lp, 0.0905), (zm - 0.0066, 0.0058 * lp, 0.0895)):
        f = S.soft(0.0045, f, S.path([(-0.0235, 0.0795, zm + arc(0.0235)), (-0.010, y, z), (0.010, y, z), (0.0235, 0.0795, zm + arc(0.0235))], [0.0025, r, r, 0.0025]))
    mouth = lambda p: S.egg((0, 0.073, zm), (0.0245, 0.0265, 0.0026))(p - np.stack([0 * p[:, 0], 0 * p[:, 0], arc(p[:, 0])], 1))
    f = S.cut(0.0015, f, mouth)
    # ears
    t = 0.35
    turn = np.array([[np.cos(t), -np.sin(t), 0], [np.sin(t), np.cos(t), 0], [0, 0, 1]])
    ear = S.cut(0.004, S.egg((0.090 * w, -0.008, 0.120), (0.0085, 0.020 * ears, 0.0305 * ears), turn), S.egg((0.0975 * w, -0.001, 0.124), (0.0065, 0.0125 * ears, 0.019 * ears), turn))
    f = S.soft(0.008, f, S.mirror(ear))
    if double:
        f = S.soft(0.025, f, S.egg((0, 0.040, 0.004), (0.046, 0.036, 0.024 * double)))
    if old:
        # furrows beside the nose, of the brow and round the eyes
        f = S.cut(0.005, f, S.mirror(S.path([(0.019, 0.0985, 0.096), (0.030, 0.0905, 0.078), (0.0335, 0.0815, 0.058)], [0.0012 * old, 0.0022 * old, 0.0008])))
        f = S.cut(0.006, f, *[S.path([(-0.04, 0.081, z), (0, 0.0975, z + 0.003), (0.04, 0.081, z)], [0.0006, 0.0016 * old, 0.0006]) for z in (0.181, 0.196)])
        f = S.cut(0.004, f, S.mirror(S.path([(0.022, 0.0925, 0.1065), (0.036, 0.0905, 0.1030), (0.050, 0.079, 0.107)], [0.0006, 0.0016 * old, 0.0005])))
    nk = S.limb((0, -0.020, -0.10), (0, -0.016, 0.040), 0.054 * neck, 0.045 * neck)
    f = S.soft(0.018, f, nk)
    fw = lambda p: f(p - V(*H))
    hi_f = lambda q: f(q)

    def tint(p):
        q = p - H
        c = np.tile(np.array(skin, np.float32), (len(q), 1))
        red = np.exp(-((np.abs(q[:, 0]) - 0.045) / 0.021) ** 2 - ((q[:, 2] - 0.083) / 0.020) ** 2) * (q[:, 1] > 0.02)
        red = red + 0.8 * np.exp(-(q[:, 0] / 0.018) ** 2 - ((q[:, 2] - 0.094) / 0.014) ** 2) * (q[:, 1] > 0.09) + 0.5 * (np.abs(q[:, 0]) > 0.084 * w)
        c = c * (1 - blush * red[:, None] * V(0.02, 0.42, 0.40))
        socket = np.exp(-((np.abs(q[:, 0]) - 0.0345) / 0.024) ** 2 - ((q[:, 2] - 0.128) / 0.018) ** 2) * (q[:, 1] > 0.04)
        c = c * (1 - 0.16 * socket[:, None])
        if shadow is not None:
            s = np.exp(-((np.abs(q[:, 0]) - 0.036) / 0.022) ** 2 - ((q[:, 2] - 0.1455) / 0.010) ** 2) * (q[:, 1] > 0.04)
            c = c * (1 - 0.75 * s[:, None]) + np.array(shadow) * 0.75 * s[:, None]
        if stubble:
            b = np.clip((0.078 - q[:, 2] + np.abs(q[:, 0]) * 0.35) / 0.014, 0, 1) * np.clip((q[:, 1] + 0.005) / 0.02, 0, 1) * np.clip((q[:, 2] + 0.012) / 0.015, 0, 1)
            c = c * (1 - stubble * b[:, None]) + np.array([0.20, 0.17, 0.16]) * stubble * b[:, None]
        lc = np.array(lip_color if lip_color else np.array(skin) * [0.86, 0.60, 0.58])
        dz = q[:, 2] - zm - arc(np.clip(q[:, 0], -0.03, 0.03))
        taper = np.sqrt(np.clip(1 - (q[:, 0] / 0.0265) ** 2, 0, 1))
        m = np.clip((0.0115 * lp * taper - np.abs(dz + 0.0008)) / 0.0018, 0, 1) * (q[:, 1] > 0.0775) * (np.abs(q[:, 0]) < 0.0265)
        c = c * (1 - m[:, None]) + lc * m[:, None]
        inside = mouth(q) < 0.0012
        c[inside & (q[:, 1] < 0.0865)] = (0.16, 0.035, 0.035)
        return np.clip(c, 0, 1)

    def w_(p):
        q = p - H
        up_ = np.clip((q[:, 2] + 0.030 + np.clip(q[:, 1], 0, 0.05) * 0.9) / 0.045, 0, 1)
        low = np.clip((-q[:, 2] - 0.055) / 0.045, 0, 1)
        return G.top4(np.stack([up_ * (1 - low), (1 - up_) * (1 - low), low], 1), [NAMES.index(x) for x in ("head", "neck", "chest")])

    lo, hi = H + [-0.118, -0.13, -0.098], H + [0.118, 0.145, 0.275]
    # finer at the face: carve twice and keep the finer mesh's own share of triangles by its curvature (the collapse does that)
    part = G.carve("head", 0, tint, fw, lo, hi, 0.0030, 5200, w_)
    q = part.p - H
    # what the mouth does: the lower jaw turns about the ears
    def jaw_open(q, a):
        x, y, z = q.T
        low = np.where(z < zm + arc(np.clip(x, -0.03, 0.03)), 1.0, 0.0)
        side = np.clip(1 - (np.abs(x) - 0.020) / 0.030, 0, 1)
        t = low * np.clip((y - 0.0) / 0.055, 0, 1) * np.clip((z + 0.016) / 0.016, 0, 1)
        t = t * np.where(z > 0.045, np.clip(1 - (np.abs(x) - 0.014) / 0.012, 0, 1), side * 0.75 + 0.25)
        py, pz = -0.005, 0.085
        ca, sa = np.cos(a * t), np.sin(a * t)
        ny = py + (y - py) * ca + (z - pz) * sa
        nz = pz - (y - py) * sa + (z - pz) * ca
        return np.stack([x, ny, nz], 1)
    part.shapes["open"] = (jaw_open(q, 0.27) + H).astype(np.float32)
    k = np.exp(-((np.abs(q[:, 0]) - 0.025) / 0.014) ** 2 - ((q[:, 2] - zm) / 0.016) ** 2) * (q[:, 1] > 0.055)
    ck = np.exp(-((np.abs(q[:, 0]) - 0.044) / 0.018) ** 2 - ((q[:, 2] - 0.088) / 0.018) ** 2) * (q[:, 1] > 0.03)
    s = np.sign(q[:, 0])
    part.shapes["smile"] = (part.p + np.stack([s * k * 0.0065, -k * 0.003 + ck * 0.002, k * 0.0075 + ck * 0.004], 1)).astype(np.float32)
    part.shapes["sad"] = (part.p + np.stack([-s * k * 0.001, k * 0.000, -k * 0.0075], 1)).astype(np.float32)
    teeth = G.sheet("teeth", 15, (0.93, 0.91, 0.86), lambda u, v: H + np.stack([(u - 0.5) * 0.034, 0.0815 - ((u - 0.5) * 2) ** 2 * 0.008, zm + 0.0040 - v * 0.0022], 1),
                    8, 1, G.only("head"), lambda u, v: u * 0)
    teeth.shapes["open"] = teeth.p - V(0, 0, 0.0065) * (teeth.p[:, 2:] < H[2] + zm + 0.003)
    out = [part, teeth]
    for sx in (1, -1):
        out += _eye(sx, eye, np.array(skin), lid, shadow, old)
    return out, hi_f


def _eye(sx, iris, skin, lid, shadow, old):
    e = "_r" if sx > 0 else "_l"
    c = H + EYE * [sx, 1, 1]
    U, W = np.meshgrid(np.linspace(0, 2 * np.pi, 21)[:-1], np.linspace(0, np.pi * 0.62, 10), indexing="ij")
    d = np.stack([np.sin(W) * np.cos(U), np.cos(W), np.sin(W) * np.sin(U)], -1).reshape(-1, 3)
    i = lambda a, b: (a % 20) * 10 + b
    f = []
    for a in range(20):
        for b in range(9):
            f += [[i(a, b), i(a, b + 1), i(a + 1, b)], [i(a + 1, b), i(a, b + 1), i(a + 1, b + 1)]]
    f = np.array(f)
    p = (c + d * RE).astype(np.float32)
    g = np.cross(p[f[:, 1]] - p[f[:, 0]], p[f[:, 2]] - p[f[:, 0]])
    if ((g * (p[f].mean(1) - c)).sum(1)).mean() < 0:
        f = f[:, ::-1]
    ball = Part("eye" + e, 8, iris, p, f, d.astype(np.float32), G.only("head")(p), np.zeros(len(p)))
    ball.extra = np.stack([d[:, 0], d[:, 2], d[:, 1]], 1)
    out = [ball]
    lidc = skin * 0.93 if shadow is None else skin * 0.35 + np.array(shadow) * 0.65

    def cap(upper, closed):
        """A lid: part of a ball just over the eye, from its edge to the socket."""
        def fn(u, v):
            az = (u - 0.5) * 2.5
            s = np.cos(np.clip(az * 1.12, -1.57, 1.57)) ** 0.75
            tilt = 0.10 * az * sx
            if upper:
                edge = (0.62 - 0.55 * lid) * s + tilt if not closed else -0.30 * s + tilt
                end = 1.25
            else:
                edge = -(0.52 - 0.25 * lid) * s + tilt if not closed else -0.32 * s + tilt
                end = -1.2
            el = edge + (end - edge) * v
            r = RE + 0.0022 - 0.0012 * (v == 0) + 0.0009 * np.sin(np.clip(v, 0, 1) * np.pi)
            return c + np.stack([np.sin(az) * np.cos(el) * r, np.cos(az) * np.cos(el) * r, np.sin(el) * r], 1)
        return fn
    for upper, name in ((True, "lid_up"), (False, "lid_low")):
        a = G.sheet(name + e, 0, tuple(lidc if upper else skin * 0.95), cap(upper, False), 10, 5, G.only("head"), lambda u, v: u * 0)
        b = G.sheet("x", 0, tuple(skin), cap(upper, True), 10, 5, G.only("head"), lambda u, v: u * 0)
        out_way = a.p - c
        if (a.n * out_way).sum(1).mean() < 0:
            a.n = -a.n
            a.f = a.f[:, ::-1]
        a.shapes["blink"] = b.p
        out.append(a)
    # the lashes' dark line on the edge of the upper lid
    def lash(closed):
        fn = cap(True, closed)
        def g(u, v):
            q = fn(u, v * 0.09 - 0.045)
            return c + (q - c) * 1.05
        return g
    a = G.sheet("lash" + e, 15, (0.09, 0.06, 0.05), lash(False), 10, 1, G.only("head"), lambda u, v: u * 0)
    a.shapes["blink"] = G.sheet("x", 0, (0, 0, 0), lash(True), 10, 1, G.only("head"), lambda u, v: u * 0).p
    out.append(a)
    return out


def brows(color, thick=1.0, arch=1.0, bushy=0.0):
    f = S.mirror(S.path([(0.0135, 0.0985, 0.1570), (0.033, 0.0955, 0.1590 + 0.004 * arch), (0.0565, 0.0745, 0.1530)], [0.0052 * thick, 0.0050 * thick, 0.0022 * thick], 0.8))
    f = S.bumps(f, lambda p: (0.0007 + 0.0012 * bushy) * np.sin(p[:, 0] * 900 + p[:, 2] * 500))
    g = lambda p: f(p - V(*H))
    a = G.carve("brows", 6, color, g, H + [-0.07, 0.055, 0.135], H + [0.07, 0.115, 0.175], 0.0018, 360, G.only("head"))
    a.shapes["brow_up"] = a.p + V(0, 0, 0.008)
    return a


def _hair(name, color, f, lo, hi, step, tris, wind=None, bones=None):
    return G.carve(name, 6, color, lambda p: f(p - V(*H)), H + lo, H + hi, step, tris, bones or G.only("head"), (lambda p: wind(p - H)) if wind else None)


def locks(n, deep, way="back"):
    """Grooves of combed hair: round the crown, or down the sides."""
    def g(p):
        x, y, z = p.T
        a = np.arctan2(x, z - 0.10) if way == "back" else np.arctan2(x, y + 0.01)
        j = S.noise(p, 0.05) * 0.5
        s = np.sin(a * n + j * 6)
        return deep * (s + 0.45 * np.sin(a * n * 2.7 + 1 + j * 9))
    return g


def cap(thick, front=0.172, side=0.10, back=0.045, w=1.0):
    """The hair's ground: the skull, grown, without the face. front, side, back: how far down it comes."""
    skull = S.soft(0.03, S.egg((0, -0.010, 0.160), (0.088 * w + thick, 0.104 + thick, 0.101 + thick)), S.egg((0, -0.035, 0.09), (0.066 * w + thick, 0.066 + thick, 0.075)))

    def line(p):
        x, y, z = p.T
        a = np.clip((y + 0.02) / 0.10, -1, 1)                       # 1 in front, -1 behind
        s = np.clip(np.abs(x) / 0.075, 0, 1)
        fr = front + 0.010 * s
        lim = np.where(a > 0.30, fr, np.where(a > 0.0, side + (fr - side) * np.clip((a - 0.0) / 0.30, 0, 1) ** 2, side + (back - side) * np.clip(-a * 1.6, 0, 1)))
        return (lim - z) * 0.8
    return S.cut(0.008, skull, lambda p: -line(p) * 1.0)


def hair_short(color, thick=0.013, front=0.178, top=0.012, side=0.105):
    f = S.soft(0.015, cap(thick, front, side), S.egg((0, 0.035, 0.235), (0.062, 0.055, 0.020 + top)))
    f = S.bumps(f, locks(22, 0.0022))
    return [_hair("hair", color, f, [-0.13, -0.15, 0.02], [0.13, 0.13, 0.33], 0.0035, 2200)]


def hair_quiff(color):
    """Shaved sides, a high wave on top."""
    low = cap(0.004, 0.178, 0.105)
    f = S.soft(0.02, S.egg((0, 0.000, 0.243), (0.058, 0.090, 0.030)), S.egg((0, 0.066, 0.250), (0.052, 0.040, 0.034)))
    f = S.bumps(f, locks(26, 0.003))
    return [_hair("hair_low", tuple(np.array(color) * 0.8), low, [-0.11, -0.13, 0.02], [0.11, 0.12, 0.28], 0.004, 800), _hair("hair", color, f, [-0.09, -0.12, 0.18], [0.09, 0.13, 0.31], 0.003, 1500)]


def hair_bald(color):
    """Only a wreath is left."""
    f = S.both(cap(0.012, 0.30, 0.09), lambda p: p[:, 2] - 0.168 - 0.02 * np.clip(-p[:, 1] / 0.1, 0, 1), lambda p: p[:, 1] - 0.022)
    f = S.bumps(f, locks(30, 0.0022, "down"))
    return [_hair("hair", color, f, [-0.13, -0.15, 0.02], [0.13, 0.05, 0.21], 0.0035, 1400)]


def hair_perm(color, seed=1):
    """Set at the hairdresser's every Friday."""
    r = np.random.default_rng(seed)
    base = cap(0.012, 0.186, 0.085, 0.03)
    balls = []
    for i in range(95):
        a = i * 2.39996
        z = 1 - (i + 0.5) / 95 * 1.28
        s = np.sqrt(max(0, 1 - z * z))
        d = np.array([np.cos(a) * s, np.sin(a) * s, z])
        q = np.array([0, -0.012, 0.155]) + d * [0.100, 0.112, 0.112]
        if q[1] > 0.045 and q[2] < 0.205 or q[1] > 0.0 and q[2] < 0.13 and abs(q[0]) < 0.085:
            continue
        balls.append(S.ball(q, 0.021 + r.uniform(-0.003, 0.004)))
    f = S.soft(0.008, base, S.union(*balls))
    f = S.bumps(f, lambda p: 0.0012 * np.sin(p @ V(420, 380, 500)))
    return [_hair("hair", color, f, [-0.15, -0.16, 0.0], [0.15, 0.13, 0.32], 0.004, 2600)]


def hair_long(color, length=0.20, part=0.02, wave=1.0):
    """Down over the shoulders; the lower part moves with the wind."""
    top = cap(0.014, 0.190, 0.10, 0.05)
    def fall(p):
        x, y, z = p.T
        t = np.clip((0.13 - z) / (0.13 + length), 0, 1)
        a = np.arctan2(x, -(y - 0.0))
        k = 1 + 0.035 * wave * np.sin(a * 9 + z * 30) * t
        hx, hy = (0.100 + 0.014 * t) * k, (0.102 + 0.006 * t) * k
        n = np.sqrt((x / hx) ** 2 + ((y + 0.012) / hy) ** 2 + 1e-9)
        d = (n - 1) * 0.1
        inner = (0.74 - n) * 0.1
        lim = 0.004 - 0.020 * t                                     # how far to the front it comes
        return np.max([d, inner, z - 0.16, -length - z + 0.02 * np.sin(a * 5), (y - 0.022 + 0.05 * t) * 0.9], axis=0)
    f = S.soft(0.02, top, fall)
    f = S.bumps(f, locks(34, 0.0024, "down"))
    wind = lambda q: np.clip((0.06 - q[:, 2]) / (0.06 + length), 0, 1) ** 1.3

    def b(p):
        q = p - H
        t = np.clip((0.03 - q[:, 2]) / 0.12, 0, 1) * 0.75
        return G.top4(np.stack([1 - t, t], 1), [NAMES.index("head"), NAMES.index("chest")])
    return [_hair("hair", color, f, [-0.15, -0.16, -length - 0.03], [0.15, 0.13, 0.30], 0.004, 3200, wind, b)]


def hair_bun(color):
    f = S.soft(0.012, cap(0.011, 0.208, 0.095, 0.05), S.ball((0, -0.112, 0.225), 0.040))
    f = S.bumps(f, locks(30, 0.0018))
    return [_hair("hair", color, f, [-0.13, -0.18, 0.0], [0.13, 0.13, 0.30], 0.0035, 2300)]


def hair_tail(color, length=0.22):
    top = S.bumps(cap(0.011, 0.188, 0.095, 0.055), locks(30, 0.0018))
    tail = S.path([(0, -0.10, 0.215), (0, -0.155, 0.19), (0, -0.165, 0.10), (0, -0.14, 0.19 - length)], [0.018, 0.027, 0.029, 0.010])
    tail = S.bumps(tail, lambda p: 0.002 * np.sin(np.arctan2(p[:, 0], p[:, 1] + 0.16) * 9 + p[:, 2] * 40))
    return [_hair("hair", color, top, [-0.13, -0.15, 0.0], [0.13, 0.13, 0.30], 0.0035, 1900),
            _hair("tail", color, tail, [-0.05, -0.21, 0.13 - length], [0.05, -0.07, 0.26], 0.0035, 700, lambda q: np.clip((0.19 - q[:, 2]) / length, 0, 1))]


def moustache(color, big=1.0, droop=0.0):
    f = S.mirror(S.path([(0.003, 0.1015, 0.0745), (0.020, 0.0975, 0.0715), (0.040 + 0.008 * big, 0.079, 0.066 - 0.015 * droop + 0.004 * big)], [0.0085 * big, 0.0085 * big, 0.0022]))
    f = S.bumps(f, lambda p: 0.0011 * np.sin(np.abs(p[:, 0]) * 700 + p[:, 2] * 900))
    return _hair("moustache", color, f, [-0.065, 0.055, 0.04], [0.065, 0.125, 0.095], 0.002, 650)


def beard(color, long=0.02, lip=True):
    jaw = S.soft(0.03, S.egg((0, 0.022, 0.050), (0.070 + long * 0.35, 0.070 + long * 0.4, 0.060 + long)), S.egg((0, 0.060, 0.012 - long * 0.5), (0.036, 0.028, 0.022 + long)))
    def line(p):
        x, y, z = p.T
        top = 0.040 + np.clip(np.abs(x) - 0.018, 0, 1) * 1.15
        return np.maximum(z - np.minimum(top, 0.125), 0.012 - y)
    f = S.cut(0.006, jaw, lambda p: -line(p))
    f = S.cut(0.004, f, S.egg((0, 0.095, 0.057), (0.027, 0.03, 0.0125)))
    f = S.bumps(f, lambda p: 0.0016 * np.sin(p[:, 0] * 420 + S.noise(p, 0.03) * 4) + 0.001 * np.sin(p[:, 0] * 900 + p[:, 2] * 200))
    out = [_hair("beard", color, f, [-0.10, 0.0, -0.07 - long], [0.10, 0.13, 0.14], 0.003, 1500)]
    q = out[0].p - H
    t = np.clip((q[:, 1] - 0.0) / 0.055, 0, 1) * np.clip((0.06 - q[:, 2]) / 0.02, 0, 1)
    out[0].shapes["open"] = (out[0].p + np.stack([0 * t, -0.006 * t, -0.018 * t], 1)).astype(np.float32)
    if lip:
        out.append(moustache(color, 0.8, 0.9))
    return out


def glasses(rim=(0.05, 0.05, 0.05), dark=None, big=1.0, round_=False):
    """Frames; with `dark` the colour of sun glasses."""
    out = []
    y = 0.1035
    st = (1.0 * big, 0.86 * big if not round_ else 1.0 * big, 1)
    turn = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float).T
    f = S.mirror(S.ring((0.0365 * (0.75 + 0.25 * big), y - 0.004, 0.127), 0.0245, 0.0019, turn, st))
    f = S.union(f, S.path([(-0.013, y, 0.131), (0, y + 0.003, 0.134), (0.013, y, 0.131)], [0.0018] * 3),
                S.mirror(S.path([(0.060 * big, y - 0.006, 0.133), (0.0905, 0.070, 0.134), (0.0955, 0.0, 0.132)], [0.0022] * 3)))
    out.append(G.carve("frames", 11 if dark is None else 7, rim, lambda p: f(p - V(*H)), H + [-0.11, -0.02, 0.08], H + [0.11, 0.125, 0.17], 0.0019, 900, G.only("head")))
    for sx in (1, -1):
        if dark is None:
            continue
        c = np.array([0.0365 * (0.75 + 0.25 * big) * sx, y - 0.0025, 0.127])
        out.append(G.sheet("lens", 16, dark, lambda u, v: H + c + np.stack([np.cos(u * 2 * np.pi) * 0.0245 * big * v, 0.003 * (1 - v * v), np.sin(u * 2 * np.pi) * 0.0245 * st[1] * v], 1),
                            20, 2, G.only("head"), lambda u, v: u * 0, True))
    return out
