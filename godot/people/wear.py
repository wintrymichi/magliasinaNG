"""Clothes and things. Each function gives a list of parts."""
import numpy as np
import sdf as S
from sdf import V
import figure as G
from figure import Part, NAMES, SH, EL, WR, ARM, JOINTS

HEAD = np.array(JOINTS["head"][1])
PLAIN, SKIN, DENIM, KNIT, PLAID, LEATHER, HAIR, NYLON, EYE, WOOL, HIVIS, METAL, SILK, LYCRA, PUFF, FLAT, GLASS = 1, 0, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16
EMB = None


def _arms(p):
    """Trunk or arm: by a line that runs from the armpit down between the sleeve and the side. By the distance to the bones alone the side of a stout figure
    would belong to the arm and be pulled off the shirt under it."""
    side = np.abs(p[:, 0])
    dx, dz = side - SH[0], p[:, 2] - SH[2]
    t = dx * ARM[0] + dz * ARM[2]                     # along the arm
    q = dx * ARM[2] - dz * ARM[0]                     # across it, towards the body
    k = np.clip(t / 0.13, 0, 1)
    c, wide = 0.045 + 0.043 * k, 0.055 - 0.040 * k
    st = lambda u: np.clip(u, 0, 1) ** 2 * (3 - 2 * np.clip(u, 0, 1))
    on = st((t + 0.05) / 0.11) * (1 - st((q - c + wide) / (2 * wide)))
    ib, wb = G.weights(p, ["chest", "spine", "hips", "neck", "shoulder_r", "shoulder_l"], 0.020)
    ia, wa = G.weights(p, ["arm_r", "fore_r", "hand_r", "arm_l", "fore_l", "hand_l"], 0.020)
    full = np.zeros((len(p), len(G.NAMES)))
    r = np.arange(len(p))[:, None]
    np.add.at(full, (r, ib), wb * (1 - on[:, None]))
    np.add.at(full, (r, ia), wa * on[:, None])
    return G.top4(full, list(range(len(G.NAMES))))


_torso = _arms


def _creases(seed, deep, long=True):
    c = [G.near(EL, 0.075), G.near(EL * [-1, 1, 1], 0.075), G.near(SH - [0.03, 0, 0.09], 0.09), G.near((SH - [0.03, 0, 0.09]) * [-1, 1, 1], 0.09)]
    if long:
        c += [G.near(WR - ARM * 0.03, 0.06), G.near((WR - ARM * 0.03) * [-1, 1, 1], 0.06)]
    return G.folds(seed, 0.040, deep, lambda p: 0.30 + 0.9 * np.clip(sum(g(p) for g in c), 0, 1) + 0.5 * np.exp(-((p[:, 2] - 1.03) / 0.06) ** 2))


def top(body, color, kind=PLAIN, thick=0.008, hem=0.90, sleeves=1.0, loose=0.012, seed=1, name="top", neck=1.455, deep=0.0045, tris=5200, flare=0.0, cuff=None, extra=None, step=0.0052, puff=0.0):
    """Shirt, jumper or jacket, closed in front."""
    r0, r1 = 0.050 + thick + loose * 0.6, 0.033 + thick + loose * 0.5
    arms = []
    if sleeves > 0:
        arms = [S.mirror(G.sleeve(r0, r1, sleeves * 0.985 if sleeves > 0.5 else sleeves))]
    hull = S.grow(body, thick)
    if flare or hem < 0.9:
        hull = S.soft(0.02, hull, S.rings([(hem - 0.01, 0.168 + loose + flare, 0.125 + loose + flare * 0.7, -0.006, 2.3), (0.95, 0.160 + loose, 0.116 + loose, -0.006, 2.3), (1.08, 0.140 + loose, 0.102 + loose, 0, 2.3)]))
    f = S.soft(0.035, hull, *arms)
    if extra:
        f = S.soft(0.010, f, *extra)
    if puff:
        # the quilting of a down jacket: rolls across, along the sleeves too
        def roll(p):
            a = np.abs(p[:, 0])
            on = np.clip((a - 0.19) / 0.03, 0, 1)
            t = np.where(on > 0.5, ((p * [1, 1, 1] - 0) @ np.array([0, 0, 1]) * 0.835 - a * 0.55), p[:, 2])
            return puff * (np.abs(np.sin(t * np.pi / 0.062)) ** 0.6 - 0.35)
        f = S.bumps(f, roll)
    f = S.bumps(f, _creases(seed, deep, sleeves > 0.6))
    f = S.cut(0.006, f, S.egg((0, 0.030, neck + 0.050), (0.070, 0.082, 0.058)))
    f = S.cut(0.004, f, lambda p: p[:, 2] - hem)
    hi = WR if sleeves > 0.5 else EL
    lo = [-hi[0] - 0.09, -0.24, hem - 0.03]
    wind = lambda p: 0.35 * np.clip((hem + 0.14 - p[:, 2]) / 0.14, 0, 1) * np.clip(np.hypot(p[:, 0], p[:, 1]) / 0.12, 0, 1)
    a = G.carve(name, kind, color, f, lo, [hi[0] + 0.09, 0.28, 1.53], step, tris, _arms if sleeves > 0 else _torso, wind)
    out = [a]
    if cuff:
        for s in (1, -1):
            m = [s, 1, 1]
            g = S.limb((WR - ARM * 0.040) * m, (WR - ARM * 0.004) * m, r1 + 0.002, r1 + 0.0005)
            g = S.both(g, lambda p, m=m: (WR - ARM * 0.046 - p * m) @ ARM, lambda p, m=m: (p * m - WR + ARM * 0.0) @ ARM)
            w = (WR - ARM * 0.02) * m
            out.append(G.carve("cuff", KNIT if kind in (KNIT, PLAIN, PUFF) else kind, cuff, g, w - 0.07, w + 0.07, 0.004, 260, _arms))
    return out


def collar(color, kind=PLAIN, up=0.034, spread=0.030, r=(0.066, 0.064), at=1.470, tilt=0.35, open_=0.16):
    """A turned-down shirt collar."""
    def fn(u, v):
        a = (open_ + (1 - 2 * open_ * 0.5) * 0 + u * (2 * np.pi - 2 * open_)) + np.pi / 2
        front = 0.5 + 0.5 * np.cos(a - np.pi / 2)
        over = np.sin(np.clip(v * 1.0, 0, 1) * np.pi * 0.62)
        h = up * np.where(v < 0.5, v * 2, 2 - v * 2 - 0.0) - np.clip(v - 0.5, 0, 1) * 2 * (0.012 + 0.030 * front ** 3)
        rr = 1 + np.clip(v - 0.42, 0, 1) * (spread / 0.066) * 1.6
        base = at - tilt * 0.10 * front + 0.004
        return np.stack([np.cos(a) * r[0] * rr, np.sin(a) * r[1] * rr - 0.012 + 0.020 * front, base + h], 1)
    return [G.sheet("collar", kind, color, fn, 40, 6, lambda p: G.weights(p, ["neck", "chest"], 0.04), lambda u, v: u * 0)]


def hood(color, kind=KNIT):
    f = S.soft(0.03, S.path([(-0.082, 0.030, 1.440), (-0.095, -0.045, 1.465), (0, -0.115, 1.452), (0.095, -0.045, 1.465), (0.082, 0.030, 1.440)], [0.020, 0.030, 0.042, 0.030, 0.020]),
               S.egg((0, -0.135, 1.385), (0.075, 0.035, 0.070)))
    f = S.bumps(f, G.folds(9, 0.045, 0.006))
    out = [G.carve("hood", kind, color, f, [-0.16, -0.21, 1.27], [0.16, 0.09, 1.54], 0.0055, 1000, lambda p: G.weights(p, ["chest", "neck", "spine"], 0.03))]
    for s in (1, -1):
        g = S.path([(0.030 * s, 0.098, 1.425), (0.034 * s, 0.126, 1.34), (0.032 * s, 0.130, 1.27)], [0.0035, 0.0035, 0.0045])
        out.append(G.carve("cord", PLAIN, (0.92, 0.91, 0.88), g, [0.03 * s - 0.03, 0.07, 1.25], [0.03 * s + 0.03, 0.15, 1.44], 0.0032, 120, _torso, lambda p: np.clip((1.42 - p[:, 2]) / 0.2, 0, 1) * 0.6))
    return out


def trousers(body, color, kind=DENIM, wide=1.0, upto=0.085, seed=3, top_=0.985, stack=1.0, belt=(0.16, 0.10, 0.07)):
    f = S.soft(0.05, S.both(S.grow(body, 0.0045), lambda p: p[:, 2] - top_ - 0.02), S.mirror(G.leg(0.083 * (0.55 + 0.45 * wide), 0.058 * wide, 0.050 * wide, upto)))
    K, A = np.array(JOINTS["shin"][1]), np.array(JOINTS["foot"][1])
    w = lambda p: 0.22 + 0.9 * np.clip(G.near(K, 0.10)(p) + G.near(K * [-1, 1, 1], 0.10)(p), 0, 1) + stack * np.clip((0.26 - p[:, 2]) / 0.12, 0, 1) + 0.7 * np.exp(-((p[:, 2] - 0.86) / 0.05) ** 2)
    f = S.bumps(f, G.folds(seed, 0.042, 0.0055, w))
    f = S.both(f, lambda p: p[:, 2] - top_, lambda p: upto - p[:, 2])
    x = 0.25 if wide < 1.5 else 0.3
    out = [G.carve("trousers", kind, color, f, [-x, -0.20, upto - 0.02], [x, 0.26, top_ + 0.03], 0.0055, 4200, lambda p: G.weights(p, G.LEGS + ["spine"], 0.020),
                   lambda p: 0.10 * np.clip((0.35 - p[:, 2]) / 0.3, 0, 1))]
    if belt:
        b = S.both(S.grow(body, 0.0085), lambda p: np.abs(p[:, 2] - top_ + 0.018) - 0.017)
        b = S.cut(0.002, b, S.grow(body, 0.001))
        out.append(G.carve("belt", LEATHER, belt, b, [-0.24, -0.20, top_ - 0.045], [0.24, 0.27, top_ + 0.01], 0.0045, 700, _torso))
        y = _front(body, 0, top_ - 0.018) + 0.0095
        out.append(G.carve("buckle", METAL, (0.72, 0.68, 0.55), S.cut(0.001, S.box((0, y, top_ - 0.018), (0.021, 0.0035, 0.016), 0.003), S.box((0, y, top_ - 0.018), (0.014, 0.02, 0.009), 0.002)),
                           [-0.03, y - 0.02, top_ - 0.045], [0.03, y + 0.02, top_ + 0.01], 0.0022, 220, _torso))
    return out


def _front(f, x, z):
    """How far to the front a field reaches at (x, z)."""
    y = np.linspace(0.30, -0.1, 400)
    d = f(np.stack([np.full(400, x), y, np.full(400, z)], 1).astype(np.float32))
    i = np.argmax(d < 0)
    return float(y[i])


def _side(f, y, z):
    x = np.linspace(0.40, 0.0, 400)
    d = f(np.stack([x, np.full(400, y), np.full(400, z)], 1).astype(np.float32))
    return float(x[np.argmax(d < 0)])


def buttons(field_, zs, color, r=0.0055, x=0.0, kind=METAL):
    out = []
    for z in zs:
        y = _front(field_, x, z)
        f = S.egg((x, y, z), (r, 0.0030, r))
        out.append(G.carve("button", kind, color, f, [x - 0.012, y - 0.012, z - 0.012], [x + 0.012, y + 0.012, z + 0.012], 0.0024, 40, _torso))
    return out


def strip(field_, color, kind, x0, x1, z0, z1, thick=0.0028, back=False, name="strip", tris=300, bones_=None):
    """Something flat that lies on a garment: a zip, a pocket, a label, a band."""
    sgn = -1 if back else 1
    f = S.both(S.grow(field_, thick), lambda p: np.maximum(np.abs(p[:, 0] - (x0 + x1) / 2) - (x1 - x0) / 2, np.abs(p[:, 2] - (z0 + z1) / 2) - (z1 - z0) / 2), lambda p: 0.02 - sgn * p[:, 1])
    f = S.cut(0.001, f, S.grow(field_, -0.003))
    return [G.carve(name, kind, color, f, [x0 - 0.01, -0.28 if back else 0.0, z0 - 0.01], [x1 + 0.01, 0.0 if back else 0.28, z1 + 0.01], min(0.0035, max(0.0022, (x1 - x0) / 3)), tris, bones_ or _torso)]


def band(field_, z, h, color, kind=HIVIS, thick=0.003, x=0.30, tris=700, name="band"):
    """A band all round the chest."""
    f = S.both(S.grow(field_, thick), lambda p: np.abs(p[:, 2] - z) - h, lambda p: np.abs(p[:, 0]) - x)
    f = S.cut(0.001, f, S.grow(field_, -0.002))
    return [G.carve(name, kind, color, f, [-x - 0.01, -0.25, z - h - 0.01], [x + 0.01, 0.28, z + h + 0.01], 0.0045, tris, _torso)]


def shoes(color, sole=(0.93, 0.92, 0.90), high=0.0, kind=LEATHER, big=1.0, lace=(0.95, 0.95, 0.94), heel=0.0, sneaker=True):
    a = np.array(JOINTS["foot"][1])
    x = a[0] + 0.004
    b = big
    up = S.soft(0.030, S.egg((x + 0.004, 0.125 * b, 0.038), (0.047 * b, 0.072 * b, 0.036 * b)), S.egg((x - 0.001, -0.035, 0.050), (0.039 * b, 0.050 * b, 0.050)),
                S.limb((x, 0.07 * b, 0.050), (x, 0.0, 0.075), 0.038 * b, 0.042 * b), S.limb((x, -0.010, 0.07), (x - 0.002, -0.014, 0.098 + high), 0.043, 0.046 if high else 0.041))
    up = S.cut(0.004, up, S.egg((x - 0.002, -0.014, 0.122 + high), (0.036, 0.042, 0.030)), lambda p: p[:, 2] - 0.018)
    so = S.soft(0.02, S.egg((x + 0.004, 0.118 * b, 0.012), (0.052 * b, 0.084 * b, 0.05)), S.egg((x - 0.002, -0.030, 0.012), (0.043 * b, 0.058 * b, 0.05)), S.limb((x, 0.07, 0.012), (x, 0.0, 0.012), 0.040 * b, 0.038 * b))
    h = 0.030 if sneaker else 0.016
    so = S.both(so, lambda p: np.abs(p[:, 2] - h / 2) - h / 2)
    w = lambda p: G.top4((lambda t, hh: np.stack([(1 - t) * (1 - hh), t * (1 - hh), hh], 1))(np.clip((p[:, 1] - 0.085) / 0.05, 0, 1), np.clip((p[:, 2] - 0.085) / 0.05, 0, 1)), [NAMES.index(n) for n in ("foot_r", "toe_r", "shin_r")])
    lo, hi = [x - 0.08, -0.13, -0.01], [x + 0.08, 0.26 * b, 0.16 + high]
    parts = [G.carve("shoe", kind, color, up, lo, hi, 0.0042, 1000, w), G.carve("sole", PLAIN, sole, so, lo, hi, 0.0042, 500, w)]
    if lace is not None:
        rows = []
        for i in range(4):
            y, z = 0.088 * b - i * 0.022, 0.0
            rows.append(S.limb((x - 0.018, y, _top(up, x - 0.018, y)), (x + 0.018, y + 0.002, _top(up, x + 0.018, y)), 0.0032, 0.0032))
        parts.append(G.carve("lace", PLAIN, lace, S.union(*rows), [x - 0.03, 0.0, 0.03], [x + 0.03, 0.11, 0.16], 0.0032, 220, w))
    return parts + [G.mirrored(q) for q in parts]


def _top(f, x, y):
    z = np.linspace(0.2, 0, 300)
    d = f(np.stack([np.full(300, x), np.full(300, y), z], 1).astype(np.float32))
    return float(z[np.argmax(d < 0)])


def sandals(skin, color, sock):
    """With socks, of course."""
    out = shoes(sock, color, high=0.05, kind=KNIT, lace=None, sneaker=False)
    x = JOINTS["foot"][1][0] + 0.004
    st = []
    for y, r in ((0.125, 0.050), (0.045, 0.047)):
        st.append(S.ring((x, y, 0.030), r, 0.0055, np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float), (1, 1, 2.2)))
    w = G.only("foot_r")
    a = G.carve("strap", LEATHER, color, S.both(S.union(*st), lambda p: 0.012 - p[:, 2]), [x - 0.08, -0.02, 0.0], [x + 0.08, 0.17, 0.11], 0.004, 420, w)
    return out + [a, G.mirrored(a)]


def skirt(color, kind=WOOL, length=0.42, flare=0.10, top_=1.02, pleats=14, deep=0.012, wide=1.0, name="skirt", front_only=False, wave=1.0, start=(0.146, 0.106), at_y=-0.004, seed=0.0, hang=1.0):
    """Hangs from the waist; also aprons and the tails of coats."""
    def fn(u, v):
        a = u * 2 * np.pi if not front_only else (u - 0.5) * 2.25 + np.pi / 2
        hip = np.clip(v * length / 0.12, 0, 1)
        k = v ** 1.15
        rx = (start[0] + 0.026 * np.sin(hip * np.pi / 2)) * wide + flare * k
        ry = (start[1] + 0.022 * np.sin(hip * np.pi / 2)) + flare * 0.85 * k
        w = deep * k * (np.sin(a * pleats + seed + 1.1 * np.sin(a * 3)) + 0.35 * np.sin(a * pleats * 2.3 + 2)) * wave
        z = top_ - v * length + 0.004 * np.sin(a * 5 + seed) * v
        return np.stack([np.cos(a) * (rx + w), np.sin(a) * (ry + w) + at_y, z], 1)

    def b(p):
        t = np.clip((top_ - 0.10 - p[:, 2]) / 0.30, 0, 1) * 0.72
        s = np.clip(0.5 + p[:, 0] / 0.16, 0, 1)
        up = np.clip((p[:, 2] - 0.97) / 0.08, 0, 1) * (1 - t)
        return G.top4(np.stack([1 - t - up, up, t * s, t * (1 - s)], 1), [NAMES.index(n) for n in ("hips", "spine", "thigh_r", "thigh_l")])
    return [G.sheet(name, kind, color, fn, 60 if not front_only else 26, 10, b, lambda u, v: np.clip(v, 0, 1) ** 1.4 * hang, closed=not front_only)]


def scarf(color, kind=KNIT, long=0.34, silk=False, side=1, over=None):
    """Round the neck, with two ends that fly."""
    f = S.soft(0.015, S.path([(0.078 * np.cos(a), 0.078 * np.sin(a) - 0.008, 1.462 + 0.014 * np.sin(a * 2 + 0.6) - 0.020 * max(np.sin(a), 0)) for a in np.linspace(0, 2 * np.pi, 13)], [0.027 if not silk else 0.017] * 13),
               S.ball((0.035 * side, 0.088, 1.425), 0.030 if not silk else 0.020))
    f = S.bumps(f, lambda p: (0.003 if silk else 0.0045) * np.sin(np.arctan2(p[:, 1], p[:, 0]) * 3 + p[:, 2] * 190))
    w = lambda p: G.weights(p, ["neck", "chest"], 0.04)
    out = [G.carve("scarf", kind, color, f, [-0.13, -0.13, 1.37], [0.13, 0.15, 1.53], 0.005, 1100, w)]
    for i, (x, l, wd) in enumerate([(0.030, long, 0.085), (0.062, long * 0.78, 0.075)]):
        def fn(u, v, x=x, l=l, wd=wd, i=i):
            k = 0.35 + 0.65 * np.clip(v * 4, 0, 1)
            xx = x * side + (u - 0.5) * wd * k + 0.018 * i * v
            y = 0.100 + 0.030 * np.sin(np.clip(v * 2.2, 0, 1) * np.pi / 2) + 0.007 * np.sin(u * 7 + v * 5 + i) * k + 0.012 * i
            return np.stack([xx, y, 1.425 - v * l], 1)
        a = G.sheet("scarf_end", kind, color, fn, 6, 14, lambda p: G.weights(p, ["chest", "spine", "neck"], 0.05), lambda u, v: np.clip(v * 1.05, 0, 1) ** 1.2)
        if over is not None:                 # it lies on what is worn under it
            a.p[:, 1] = np.maximum(a.p[:, 1], _fronts(over, a.p) + 0.014 + 0.012 * i)
        out.append(a)
    return out


def tie(color, body_field, kind=SILK, under=0.0):
    """under: a buttoned jacket holds it from this height down."""
    y0 = 0.092
    def fn(u, v):
        w = np.interp(v, [0, 0.07, 0.10, 0.85, 1.0], [0.020, 0.013, 0.017, 0.040, 0.001])
        z = 1.425 - v * 0.42
        y = np.array([_front(body_field, 0, zz) for zz in np.linspace(1.425, 1.0, 20)])
        yy = np.interp(-z, -np.linspace(1.425, 1.0, 20), y) + (0.010 + 0.004 * np.cos((u - 0.5) * 3)) * np.clip((z - under) / 0.05 + 1, 0.25, 1)
        return np.stack([(u - 0.5) * 2 * w, yy + 0.006 * (v < 0.1), z], 1)
    return [G.sheet("tie", kind, color, fn, 4, 16, _torso, lambda u, v: np.clip(v - 0.25, 0, 1) ** 1.3 * (0.0 if under else 0.8))]


def jacket(body, color, kind=WOOL, hem=0.84, under=None, seed=5, thick=0.016, lapel=True, v_at=1.12, loose=0.014, tails=0.0, tris=5600, puff=0.0, sleeves=1.0, open_w=0.0):
    """Open in front: what is under it is seen in the V. Below the buttons two flaps move with the wind."""
    r0, r1 = 0.052 + thick, 0.036 + thick * 0.8
    f = S.soft(0.02, S.grow(body, thick), S.rings([(hem - 0.01, 0.182 + loose, 0.136 + loose, -0.008, 2.4), (0.96, 0.170 + loose, 0.122 + loose, -0.006, 2.4), (1.08, 0.150 + loose, 0.108 + loose, 0, 2.3)]))
    arms = S.mirror(G.sleeve(r0, r1, 0.975 if sleeves >= 1 else sleeves)) if sleeves else None
    f = S.soft(0.032, f, S.mirror(S.limb((0.08, -0.012, 1.40), (0.172, -0.012, 1.392), 0.052 + thick, 0.050 + thick)), *([arms] if sleeves else []))
    if puff:
        f = S.bumps(f, lambda p: puff * (np.abs(np.sin(np.where(np.abs(p[:, 0]) > 0.205, p[:, 2] * 0.835 - np.abs(p[:, 0]) * 0.55, p[:, 2]) * np.pi / 0.062)) ** 0.6 - 0.35))
    f = S.bumps(f, _creases(seed, 0.0042))
    full = f
    # the opening: a V over v_at, a slit that widens below it
    def gap(p):
        z = p[:, 2]
        up = np.clip((z - v_at) / (1.46 - v_at), 0, 1.2)
        dn = np.clip((v_at - 0.05 - z) / 0.25, 0, 1.2)
        w = open_w + 0.078 * up ** 0.9 + 0.045 * dn ** 1.2 - 0.002
        return np.maximum((np.abs(p[:, 0]) - w) * 0.85, 0.0 - p[:, 1])
    f = S.cut(0.004, f, gap, S.grow(body, -0.003), S.egg((0, 0.018, 1.505), (0.074, 0.080, 0.050)))
    f = S.both(f, lambda p: hem - p[:, 2])
    hi = WR if sleeves > 0.5 else SH + [0.03, 0, 0]
    wind = lambda p: np.clip((v_at - 0.06 - p[:, 2]) / 0.26, 0, 1) * np.clip(1.25 - np.abs(p[:, 0]) / 0.15, 0.25, 1) * (p[:, 1] > 0.0) * 0.9 + 0.25 * np.clip((hem + 0.12 - p[:, 2]) / 0.12, 0, 1)
    wind2 = lambda p: np.where(np.abs(p[:, 0]) < 0.235, np.clip(wind(p), 0, 1), 0)
    out = [G.carve("jacket", kind, color, f, [-hi[0] - 0.10, -0.25, hem - 0.02], [hi[0] + 0.10, 0.29, 1.53], 0.0052, tris, _arms, wind2)]
    out[0].field = full
    if lapel:
        for s in (1, -1):
            def fn(u, v, s=s):
                z = 1.462 - v * (1.462 - v_at)
                up = np.clip((z - v_at) / (1.46 - v_at), 0, 1)
                edge = open_w + 0.078 * up ** 0.9
                w = 0.050 * np.interp(v, [0, 0.22, 0.24, 0.30, 1], [0.75, 0.95, 0.70, 1.1, 0.03])
                x = edge - 0.003 + u * w
                return np.stack([x * s, np.zeros_like(x), z], 1)
            a = G.sheet("lapel", kind, tuple(np.array(color) * 0.9), fn, 6, 18, _torso, lambda u, v: u * 0)
            a.p[:, 1] = _fronts(full, a.p) + 0.0045 + 0.002 * np.repeat(np.linspace(0, 1, 7), 19)
            a.n = S.normals(full, a.p)
            g = np.cross(a.p[a.f[:, 1]] - a.p[a.f[:, 0]], a.p[a.f[:, 2]] - a.p[a.f[:, 0]])
            if (g * a.n[a.f[:, 0]]).sum() < 0:
                a.f = a.f[:, ::-1]
            out.append(a)
    return out


def _fronts(f, p):
    """_front for many points at once."""
    lo, hi = np.full(len(p), 0.0, np.float32), np.full(len(p), 0.30, np.float32)
    ys = np.linspace(0.28, 0.0, 120)
    best = np.zeros(len(p))
    done = np.zeros(len(p), bool)
    for y in ys:
        q = p.copy(); q[:, 1] = y
        d = f(q) < 0
        best[d & ~done] = y
        done |= d
    return best


# ---------------------------------------------------------------- hats
def _hat(name, kind, color, f, tris=1500, lo=(-0.24, -0.24, 0.10), hi=(0.24, 0.28, 0.40), step=0.0045):
    return G.carve(name, kind, color, lambda p: f(p - V(*HEAD)), HEAD + lo, HEAD + hi, step, tris, G.only("head"))


def hat_felt(color, ribbon):
    """Grandfather's."""
    crown = S.cut(0.010, S.rings([(0.185, 0.103, 0.120, -0.008, 2.0), (0.235, 0.098, 0.114, -0.008, 2.1), (0.295, 0.086, 0.100, -0.006, 2.2), (0.315, 0.070, 0.085, -0.004, 2.2)]), S.egg((0, -0.002, 0.335), (0.026, 0.085, 0.035)), S.mirror(S.egg((0.078, 0.085, 0.300), (0.03, 0.04, 0.04))))
    brim = lambda p: np.maximum(np.abs(p[:, 2] - 0.190 - 0.35 * np.clip(np.hypot(p[:, 0] / 0.92, p[:, 1] + 0.005) - 0.11, 0, 1) * (np.abs(p[:, 0]) / (np.hypot(p[:, 0], p[:, 1]) + 1e-3)) ** 2 + 0.30 * np.clip(p[:, 1] - 0.10, 0, 1)) - 0.0045,
                                 np.hypot(p[:, 0] / 0.93, p[:, 1] + 0.004) - 0.172) * 0.8
    f = S.soft(0.008, crown, brim)
    f = S.cut(0.004, f, S.egg((0, -0.008, 0.170), (0.090, 0.107, 0.100)))
    r = S.both(S.grow(crown, 0.0030), lambda p: np.abs(p[:, 2] - 0.212) - 0.014)
    return [_hat("hat", WOOL, color, f, 2000), _hat("ribbon", SILK, ribbon, r, 500, (-0.13, -0.15, 0.18), (0.13, 0.13, 0.25))]


def hat_sun(color, ribbon, wide=0.27):
    crown = S.rings([(0.185, 0.104, 0.121, -0.008, 2.0), (0.24, 0.099, 0.115, -0.008, 2.0), (0.285, 0.080, 0.092, -0.006, 2.0), (0.298, 0.05, 0.06, -0.006, 2.0)])
    def brim(p):
        r, a = np.hypot(p[:, 0], p[:, 1] + 0.005), np.arctan2(p[:, 1], p[:, 0])
        z = 0.190 - 0.20 * np.clip(r - 0.13, 0, 1) + 0.010 * np.sin(a * 3 + 0.5) * np.clip((r - 0.12) / 0.12, 0, 1)
        return np.maximum(np.abs(p[:, 2] - z) - 0.0042, r - wide) * 0.85
    f = S.cut(0.004, S.soft(0.008, crown, brim), S.egg((0, -0.008, 0.170), (0.090, 0.107, 0.100)))
    r = S.both(S.grow(crown, 0.0032), lambda p: np.abs(p[:, 2] - 0.208) - 0.013)
    a = G.carve("hat", KNIT, color, lambda p: f(p - V(*HEAD)), HEAD + [-0.30, -0.30, 0.13], HEAD + [0.30, 0.30, 0.32], 0.0050, 2400, G.only("head"),
                lambda p: np.clip((np.hypot(p[:, 0], p[:, 1]) - 0.15) / 0.12, 0, 1) * 0.35)
    return [a, _hat("ribbon", SILK, ribbon, r, 500, (-0.13, -0.15, 0.18), (0.13, 0.13, 0.25))]


def cap_peak(color, peak=None, back=False, badge=None, tall=0.0):
    """Baseball cap; `tall`: a policeman's."""
    dome = S.egg((0, -0.008, 0.172), (0.099, 0.117, 0.099)) if not tall else S.rings([(0.170, 0.097, 0.115, -0.008, 2.0), (0.235, 0.100, 0.118, -0.008, 2.0)])
    f = S.cut(0.003, dome, lambda p: p[:, 2] - 0.176)
    f = S.cut(0.003, f, S.egg((0, -0.008, 0.165), (0.089, 0.106, 0.098)))
    if tall:
        f = S.soft(0.010, f, S.egg((0, 0.002, 0.252), (0.134, 0.150, 0.024)), S.egg((0, 0.062, 0.262), (0.075, 0.075, 0.028)))
    s = -1 if back else 1
    br = lambda p: np.maximum(np.abs(p[:, 2] - 0.186 + 0.10 * np.clip(s * p[:, 1] - 0.09, 0, 1) + 1.9 * p[:, 0] ** 2 - 0.004) - 0.0036,
                              np.maximum(np.hypot(p[:, 0] / 0.90, (s * p[:, 1] - 0.075) / 1.15) - 0.092, 0.060 - s * p[:, 1])) * 0.85
    out = [_hat("cap", PLAIN, color, f, 1100), _hat("peak", PLAIN if not tall else LEATHER, peak or color, br, 500)]
    if badge:
        y = -0.0 + _front(lambda p: f(p), 0, 0.222)
        out.append(_hat("badge", FLAT, badge, S.egg((0, y, 0.222), (0.020, 0.004, 0.017)), 160, (-0.03, 0.05, 0.19), (0.03, 0.16, 0.25), 0.003))
    out.append(_hat("knob", PLAIN, color, S.ball((0, -0.008, 0.272 + tall * 0.1), 0.008), 60, (-0.02, -0.03, 0.25), (0.02, 0.02, 0.31), 0.004)) if not tall else None
    return [o for o in out if o]


def helmet_work(color):
    f = S.egg((0, -0.006, 0.180), (0.116, 0.136, 0.116))
    f = S.soft(0.006, f, S.path([(0, -0.13, 0.215), (0, -0.08, 0.283), (0, 0.0, 0.300), (0, 0.08, 0.277), (0, 0.118, 0.222)], [0.010, 0.014, 0.015, 0.014, 0.010]))
    brim = lambda p: np.maximum(np.abs(p[:, 2] - 0.188 + 0.15 * np.clip(p[:, 1] - 0.1, 0, 1)) - 0.004, np.hypot(p[:, 0] / 0.128, (p[:, 1] - 0.012) / 0.166) * 0.13 - 0.13)
    f = S.soft(0.006, S.both(f, lambda p: 0.185 - p[:, 2]), brim)
    f = S.cut(0.003, f, S.egg((0, -0.008, 0.170), (0.092, 0.110, 0.105)))
    return [_hat("helmet", NYLON, color, f, 1900)]


def helmet_bike(color, second):
    f = S.egg((0, -0.018, 0.190), (0.108, 0.150, 0.105))
    vent = [S.egg((x, y, 0.285 - abs(x) * 0.5), (0.011, 0.045, 0.040)) for x in (-0.066, -0.033, 0, 0.033, 0.066) for y in (-0.095, 0.020)]
    f = S.cut(0.006, S.cut(0.003, f, lambda p: p[:, 2] - 0.188 - 0.25 * np.clip(p[:, 1], 0, 1)), *vent)
    f = S.cut(0.003, f, S.egg((0, -0.008, 0.170), (0.089, 0.107, 0.100)))
    c = lambda p: np.where((np.abs(np.abs(p[:, 0]) - 0.050) < 0.010)[:, None], np.array(second), np.array(color))
    st = S.mirror(S.path([(0.094, 0.030, 0.185), (0.083, 0.030, 0.07), (0.040, 0.050, 0.004), (0, 0.055, -0.004)], [0.0035] * 4))
    return [_hat("helmet", NYLON, c, f, 2300, step=0.004), _hat("strap", PLAIN, (0.06, 0.06, 0.07), st, 260, (-0.11, 0, -0.02), (0.11, 0.08, 0.2), 0.0035)]


# ---------------------------------------------------------------- things
def backpack(color, second, body, big=1.0):
    y = -0.145 - 0.05 * big
    f = S.soft(0.03, S.box((0, y - 0.015, 1.20), (0.135 * big, 0.070 * big, 0.19 * big), 0.05), S.box((0, y - 0.07 * big, 1.12), (0.10 * big, 0.045, 0.085 * big), 0.035))
    f = S.bumps(f, G.folds(4, 0.06, 0.005))
    w = lambda p: G.weights(p, ["chest", "spine"], 0.06)
    out = [G.carve("pack", NYLON, color, f, [-0.19 * big, y - 0.18 * big, 0.92], [0.19 * big, 0.0, 1.46], 0.0062, 1500, w)]
    straps = []
    for s in (1, -1):
        q = [(0.085 * s, -0.135, 1.37), (0.100 * s, -0.060, 1.455), (0.103 * s, 0.030, 1.440), (0.110 * s, 0.105, 1.36), (0.118 * s, 0.120, 1.26), (0.150 * s, 0.070, 1.14), (0.150 * s, -0.10, 1.06)]
        q = [_onto(body, np.array(a), 0.020) for a in q]
        straps.append(S.path(q, [0.018] * 7, 0.42, (0, 0, 1)))
    out.append(G.carve("straps", NYLON, second, S.union(*straps), [-0.22, -0.22, 1.0], [0.22, 0.24, 1.52], 0.0055, 1200, w))
    return out


def _onto(f, q, off):
    """Moves a point onto a field's surface, `off` above it."""
    for _ in range(12):
        p = q[None].astype(np.float32)
        q = q - S.normals(f, p)[0] * float(f(p)[0] - off) * 0.9
    return q


def handbag(color, side=-1):
    c = (WR + ARM * 0.10) * [side, 1, 1] + [0.0, 0.0, -0.14]
    f = S.box(tuple(c), (0.040, 0.105, 0.072), 0.025)
    f = S.soft(0.004, f, S.box(tuple(c + [0, 0, 0.035]), (0.043, 0.107, 0.035), 0.02))
    h = S.path([tuple(c + [0, 0.065, 0.06]), tuple(c + [0, 0.045, 0.125]), tuple(c + [0, 0, 0.145]), tuple(c + [0, -0.045, 0.125]), tuple(c + [0, -0.065, 0.06])], [0.006] * 5)
    b = G.only("hand_l" if side < 0 else "hand_r")
    return [G.carve("bag", LEATHER, color, f, c - 0.15, c + [0.15, 0.15, 0.12], 0.005, 700, b, lambda p: 0 * p[:, 0]), G.carve("handle", LEATHER, tuple(np.array(color) * 0.7), h, c - [0.05, 0.12, 0], c + [0.05, 0.12, 0.17], 0.0045, 320, b),
            G.carve("clasp", METAL, (0.85, 0.70, 0.35), S.ball(tuple(c + [0.045 * side, 0, 0.005]), 0.009), c - 0.07, c + 0.07, 0.0035, 60, b)]


def shopping_bag(color, side=1, text=(0.9, 0.9, 0.88)):
    """The blue one from over the border."""
    c = (WR + ARM * 0.10) * [side, 1, 1] + [0, 0, -0.27]
    f = S.box(tuple(c), (0.085, 0.165, 0.155), 0.03)
    f = S.bumps(f, G.folds(8, 0.07, 0.010))
    f = S.cut(0.004, f, S.box(tuple(c + [0, 0, 0.13]), (0.075, 0.155, 0.11), 0.03))
    h = S.path([tuple(c + [0, 0.09, 0.14]), tuple(c + [0, 0.03, 0.27]), tuple(c + [0, -0.03, 0.27]), tuple(c + [0, -0.09, 0.14])], [0.007] * 4)
    b = G.only("hand_r" if side > 0 else "hand_l")
    stuff = [S.limb(tuple(c + [0, 0.07, 0]), tuple(c + [0.02, 0.10, 0.21]), 0.028, 0.012), S.limb(tuple(c + [0, -0.02, 0.0]), tuple(c + [-0.02, -0.03, 0.17]), 0.045, 0.045), S.limb(tuple(c + [0, -0.10, 0]), tuple(c + [0.01, -0.12, 0.20]), 0.022, 0.018)]
    col = lambda p: np.where((p[:, 1] - c[1] > 0.045)[:, None], np.array([0.10, 0.28, 0.14]), np.where((p[:, 1] - c[1] > -0.075)[:, None], np.array([0.82, 0.16, 0.10]), np.array([0.83, 0.62, 0.34])))
    return [G.carve("bag", NYLON, color, f, c - 0.22, c + 0.22, 0.0062, 1100, b), G.carve("handle", NYLON, color, h, c - [0.05, 0.13, 0], c + [0.05, 0.13, 0.30], 0.005, 260, b),
            G.carve("food", PLAIN, col, S.union(*stuff), c - 0.2, c + 0.24, 0.006, 500, b)]


def phone(side=1):
    d = ARM * [side, 1, 1]
    c = (WR + ARM * 0.095) * [side, 1, 1] + np.array([-0.026 * side, 0.0, -0.005])
    n = np.cross(d, [0, 1, 0]); n /= np.linalg.norm(n)
    turn = np.stack([n, [0, 1, 0], d], 1)
    b = G.only("hand_r" if side > 0 else "hand_l")
    return [G.carve("phone", GLASS, (0.03, 0.03, 0.035), S.box(tuple(c), (0.0045, 0.037, 0.074), 0.004, turn), c - 0.1, c + 0.1, 0.0035, 160, b)]


def cup(side=1, color=(0.55, 0.36, 0.20)):
    """A `tazzin`: the small bowl with which one drinks Merlot."""
    c = (WR + ARM * 0.10) * [side, 1, 1] + np.array([-0.035 * side, 0.02, 0.0])
    f = S.rings([(c[2] - 0.022, 0.024, 0.024, c[1]), (c[2], 0.040, 0.040, c[1]), (c[2] + 0.026, 0.046, 0.046, c[1])])
    f = S.cut(0.003, f, S.egg((0, c[1], c[2] + 0.030), (0.041, 0.041, 0.040)))
    b = G.only("hand_r" if side > 0 else "hand_l")
    return [G.carve("cup", 11, color, lambda p: f(p - V(c[0], 0, 0)), c - 0.07, c + 0.07, 0.003, 420, b)]


def whistle_radar(side=1):
    """The hand-held radar of the village policeman."""
    c = (WR + ARM * 0.09) * [side, 1, 1] + np.array([-0.03 * side, 0.0, 0.0])
    d = ARM * [side, 1, 1]                            # it aims as the forearm points, like a pistol
    n = np.cross(d, [0, 1, 0]); n /= np.linalg.norm(n)
    at = lambda far, up: tuple(c + d * far + np.array([0, up, 0]))
    turn = np.stack([n, d, [0, 1, 0]], 1)
    f = S.soft(0.006, S.box(at(0.05, 0.055), (0.030, 0.080, 0.032), 0.014, turn), S.limb(at(0, 0), at(0.02, 0.05), 0.017, 0.019), S.limb(at(0.10, 0.055), at(0.15, 0.055), 0.028, 0.035))
    b = G.only("hand_r" if side > 0 else "hand_l")
    lens = S.limb(at(0.186, 0.055), at(0.188, 0.055), 0.022, 0.022)
    return [G.carve("radar", NYLON, (0.10, 0.10, 0.11), f, c - 0.26, c + 0.26, 0.005, 650, b), G.carve("radar_lens", GLASS, (0.35, 0.02, 0.02), lens, c - 0.26, c + 0.26, 0.004, 120, b)]
