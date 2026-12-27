"""The planes, the helicopters and the cars that stand on the airport of Agno (aeroporto.py), where the orthophoto shows them,
and the airliner of the old scheduled flights (docs/aeroporto_foto.md). Lofted from a few sections; the liveries are invented.

A plane has its own axes: x to the nose, y to its left, z up from the ground, metres. Aereo turns them into the level's.
"""
import math

import cadenazzo_kit as k
import numpy as np
from lugano_sud_kit import FRAME
from stazioni_kit import METAL

BIANCO, GRIGIO, NERO, VETRO = (240, 241, 241), (172, 176, 180), (26, 27, 30), (22, 28, 36)
GOMMA = (24, 24, 25)


class Aereo:
    def __init__(self, m, d, at, nose, g):
        self.m, self.d = m, d
        x, y = at
        n = np.asarray(nose, float) / np.hypot(*nose)
        self.R = np.array([[n[0], -n[1], 0], [n[1], n[0], 0], [0, 0, 1.0]])
        self.o = np.array([x, y, g(x, y)])

    def w(self, P):
        return np.asarray(P, float) @ self.R.T + self.o

    def quad(self, P, n, col, deco=False):
        (self.d if deco else self.m).quad(METAL, list(self.w(P)), self.R @ np.asarray(n, float), [(0, 0), (1, 0), (1, 1), (0, 1)], col)

    def soft(self, P, N, C, deco=False):
        """A grid of points (i, j, 3) with normals, one colour a cell (i-1, j-1, 3)."""
        W, N = self.w(P), np.asarray(N, float) @ self.R.T
        N = N / np.maximum(np.linalg.norm(N, axis=-1, keepdims=True), 1e-9)
        q = lambda a: np.stack([a[:-1, :-1], a[1:, :-1], a[1:, 1:], a[:-1, 1:]], 2).reshape(-1, 4, 3)[:, [0, 1, 2, 0, 2, 3]].reshape(-1, 3, 3)
        p, n = q(W), q(N)
        c = np.repeat(np.broadcast_to(np.asarray(C, float), (P.shape[0] - 1, P.shape[1] - 1, 3)).reshape(-1, 3), 2, 0) / 255
        x = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
        ok = np.linalg.norm(x, axis=1) > 1e-6
        p, n, c, x = p[ok], n[ok], c[ok], x[ok]
        b = (x * n.sum(1)).sum(1) < 0
        p[b], n[b] = p[b][:, [0, 2, 1]], n[b][:, [0, 2, 1]]
        D = (self.d if deco else self.m).parts.setdefault(METAL, ([], [], [], []))
        D[0].extend(p)
        D[1].extend(n)
        D[2].extend(np.zeros((len(p), 3, 2)) + 0.4)
        D[3].extend(np.concatenate([np.repeat(c[:, None], 3, 1), np.ones((len(p), 3, 1))], -1))

    def corpo(self, S, colour, k_=16, deco=False, per=2.0, y0=0.0, step=0.7):
        """A body through the sections S [(x, half width, half height, height of the middle)] from tail to nose; colour(x, angle)
        gives the paint, angle 0 = left, 90 = up."""
        S = np.asarray(S, float)
        x = np.unique(np.concatenate([np.linspace(a, b, max(2, int(math.ceil((b - a) / step)) + 1)) for a, b in zip(S[:-1, 0], S[1:, 0])]))
        s = np.r_[0, np.cumsum(np.maximum(np.diff(S[:, 0]), 1e-6))]
        from scipy.interpolate import PchipInterpolator
        f = PchipInterpolator(S[0, 0] + s, S[:, 1:])(x)
        a = np.linspace(0, 2 * math.pi, k_ + 1)
        ca, sa = np.cos(a), np.sin(a)
        r = 1.0 / (np.abs(ca) ** per + np.abs(sa) ** per) ** (1 / per)
        P = np.stack([np.repeat(x[:, None], k_ + 1, 1), y0 + f[:, :1] * ca * r, f[:, 2:3] + f[:, 1:2] * sa * r], -1)
        dx = np.gradient(f[:, 0] + f[:, 1], x)[:, None] * 0.5
        N = np.stack([np.repeat(-dx, k_ + 1, 1), np.broadcast_to(ca * r / np.maximum(f[:, :1], 0.05) * f[:, :1], P.shape[:2]), np.broadcast_to(sa * r, P.shape[:2])], -1)
        xm, am = (x[:-1] + x[1:]) / 2, np.degrees((a[:-1] + a[1:]) / 2)
        self.soft(P, N, np.array([[colour(u, v) for v in am] for u in xm]), deco)
        return lambda u: PchipInterpolator(S[0, 0] + s, S[:, 1:])(u)

    def ala(self, root, tip, cr, ct, t=0.13, col=BIANCO, tipcol=None, vert=False):
        """A wing or a fin from the root to the tip (its leading edge there), chords cr and ct; thick t of the chord."""
        prof = np.array([(0, 0), (0.06, 0.32), (0.28, 0.5), (0.62, 0.34), (1, 0.02), (1, -0.02), (0.62, -0.22), (0.28, -0.34), (0.06, -0.24), (0, 0)])
        root, tip = np.asarray(root, float), np.asarray(tip, float)
        T = np.array([0, 0.62, 0.93, 1.0])
        L = []
        for i, u in enumerate(T):
            c = cr + (ct - cr) * u
            p = root + (tip - root) * u
            th = t * c * (0.35 if i == 3 else 1)
            off = np.array([0, 1.0, 0]) if vert else np.array([0, 0, 1.0])
            L.append(p + np.outer(-prof[:, 0] * c, (1, 0, 0)) + np.outer(prof[:, 1] * (1 if not vert else 0.8) * th, off))
        L = np.array(L)
        N = np.zeros(L.shape)
        e = np.gradient(L, axis=1)
        s = np.gradient(L, axis=0)
        N = np.cross(e, s)
        mid = L.mean(1, keepdims=True)
        sg = np.sign((N * (L - mid)).sum(-1, keepdims=True).sum(1, keepdims=True))
        N *= np.where(sg == 0, 1, sg)
        C = np.broadcast_to(np.asarray(col, float), (3, 9, 3)).copy()
        if tipcol:
            C[1:] = tipcol
        self.soft(L, N, C)
        c = L[-1].mean(0)
        o = tip - root
        for a, b in zip(L[-1][:-1], L[-1][1:]):
            self.m.tri(METAL, [self.w(c), self.w(a), self.w(b)], self.R @ o, [(0, 0)] * 3, tipcol or col)

    def ruota(self, x, y, r=0.25, w=0.16, top=1.0, gamba=0.05, col=GRIGIO):
        self.m.tube(METAL, [self.w((x, y - w / 2, r)), self.w((x, y + w / 2, r))], r, GOMMA, 12)
        for s in (1, -1):
            c = self.w((x, y + s * (w / 2 + 0.004), r))
            q = [self.w((x + r * 0.95 * math.cos(t), y + s * (w / 2 + 0.004), r + r * 0.95 * math.sin(t))) for t in np.linspace(0, 2 * math.pi, 11)]
            for a, b in zip(q[:-1], q[1:]):
                self.d.tri(METAL, [c, a, b], self.R @ np.array([0, s, 0.0]), [(0, 0)] * 3, (90, 92, 95))
        self.m.tube(METAL, [self.w((x, y, r)), self.w((x, y, top))], gamba, col, 6)

    def elica(self, x, y, z, R, n=4, spin=0.17, col=NERO, a0=20):
        self.corpo([(x - 0.05, spin, spin, z), (x + 0.12, spin * 0.9, spin * 0.9, z), (x + 0.36, 0.02, 0.02, z)], lambda *_: (196, 198, 200), 8, y0=y, step=0.2)
        for i in range(n):
            t = math.radians(a0 + 360 * i / n)
            e, f = np.array([0, math.cos(t), math.sin(t)]), np.array([0, -math.sin(t), math.cos(t)])
            c = np.array([x + 0.06, y, z])
            P = [c + e * spin * 0.8 - f * 0.05, c + e * R * 0.4 - f * 0.11 + (0.05, 0, 0), c + e * R - f * 0.05, c + e * R + f * 0.05, c + e * R * 0.4 + f * 0.11 - (0.05, 0, 0), c + e * spin * 0.8 + f * 0.05]
            for s in (1, -1):
                for q in ((0, 1, 4, 5), (1, 2, 3, 4)):
                    self.quad([P[j] for j in q], (s, 0, 0), col, True)
            for s in (1, -1):
                self.quad([c + e * R * 0.93 - f * 0.056 + (0.012 * s, 0, 0), c + e * R - f * 0.05 + (0.012 * s, 0, 0), c + e * R + f * 0.05 + (0.012 * s, 0, 0), c + e * R * 0.93 + f * 0.056 + (0.012 * s, 0, 0)], (s, 0, 0), (236, 236, 232), True)

    def oblo(self, sect, xs, dz=0.18, w=0.28, h=0.36):
        """The cabin windows, on the skin of the body `sect`."""
        for x in xs:
            hw, hh, zc = sect(x)
            for s in (1, -1):
                z0, z1 = zc + dz * hh - h / 2, zc + dz * hh + h / 2
                y = lambda z, hw=hw, hh=hh, zc=zc: hw * math.sqrt(max(0.0, 1 - ((z - zc) / hh) ** 2)) + 0.012
                self.quad([(x - w / 2, s * y(z0), z0), (x + w / 2, s * y(z0), z0), (x + w / 2, s * y(z1), z1), (x - w / 2, s * y(z1), z1)], (0, s, 0.2), VETRO, True)


def livrea(L, x0, stripe, belly, cock, base=BIANCO, a0=-14, a1=2):
    """The paint of a body: a stripe along it, the belly, the windscreen between x0 and x1 of cock."""
    def f(x, a):
        a = a if a <= 180 else a - 360                      # -180..180, 90 = up
        side = a if abs(a) <= 90 else (180 - a if a > 0 else -180 - a)
        c0, c1, lo, hi = cock
        if c0 < x < c1 and lo < side < hi + (x - c0) * 0:
            return VETRO
        if stripe and a0 < side < a1:
            return stripe
        return belly if side < a0 - 1 else base
    return f


def jet(p, L=20.5, span=19.6, stripe=(34, 60, 120), belly=(206, 210, 214), r=1.25, code=0):
    """A business jet with two engines at the tail and a T tail."""
    z, t = 1.0 + r, L / 2
    S = [(-t, 0.12, 0.16, z + 0.62 * r), (-t + 0.12 * L, 0.52 * r, 0.6 * r, z + 0.36 * r), (-t + 0.3 * L, r * 0.97, r, z), (t - 0.3 * L, r, r, z), (t - 0.17 * L, 0.96 * r, 0.96 * r, z - 0.02), (t - 0.09 * L, 0.72 * r, 0.68 * r, z - 0.16 * r),
         (t - 0.03 * L, 0.36 * r, 0.33 * r, z - 0.3 * r), (t, 0.04, 0.04, z - 0.36 * r)]
    s = p.corpo(S, livrea(L, 0, stripe, belly, (t - 0.118 * L, t - 0.072 * L, 22, 64)), 18, step=0.45)
    p.oblo(s, np.arange(-0.16 * L, 0.27 * L, 0.98), 0.2, 0.36, 0.46)
    for q in (1, -1):
        p.ala((0.10 * L, q * r * 0.7, z - 0.72 * r), (-0.13 * L, q * span / 2, z - 0.72 * r + 0.045 * span), 0.21 * L, 0.055 * L, 0.11)
        p.ala((-0.13 * L - 0.0, q * span / 2, z - 0.72 * r + 0.045 * span), (-0.165 * L, q * (span / 2 + 0.18), z - 0.72 * r + 0.045 * span + 0.062 * span), 0.05 * L, 0.025 * L, 0.1, stripe or BIANCO)
        ye = q * (r + 0.42 * r + 0.18)
        en = 0.36 * r + 0.1
        x1 = -0.2 * L
        p.corpo([(x1 - 0.19 * L, en * 0.55, en * 0.55, z + 0.42 * r), (x1 - 0.1 * L, en * 0.95, en * 0.95, z + 0.42 * r), (x1 - 0.02 * L, en * 1.06, en * 1.06, z + 0.42 * r), (x1 + 0.02 * L, en * 0.9, en * 0.9, z + 0.42 * r)],
                lambda x, a: (150, 154, 158) if x > x1 + 0.005 * L or x < x1 - 0.165 * L else BIANCO, 12, y0=ye, step=0.6)
        for xx, rr, n_ in ((x1 + 0.0195 * L, en * 0.88, 1), (x1 - 0.188 * L, en * 0.5, -1)):
            c = np.array([xx - 0.02 * n_, ye, z + 0.42 * r])
            q_ = [c + rr * np.array([0, math.cos(a), math.sin(a)]) for a in np.linspace(0, 2 * math.pi, 13)]
            for a, b in zip(q_[:-1], q_[1:]):
                p.d.tri(METAL, [p.w(c), p.w(a), p.w(b)], p.R @ np.array([n_, 0, 0.0]), [(0, 0)] * 3, (30, 32, 35))
        p.quad([(x1 - 0.02 * L, q * r * 0.8, z + 0.42 * r), (x1 - 0.02 * L, ye - q * en * 0.8, z + 0.46 * r), (x1 - 0.12 * L, ye - q * en * 0.8, z + 0.46 * r), (x1 - 0.12 * L, q * r * 0.7, z + 0.42 * r)], (0, 0, 1), BIANCO)
        zt = z + 0.55 * r + 0.175 * L
        p.ala((-t + 0.015 * L, 0, zt), (-t - 0.045 * L, q * span * 0.19, zt - 0.05), 0.085 * L, 0.035 * L, 0.1)
        p.ruota(-0.05 * L, q * r * 1.15, 0.36, 0.2, z - 0.6 * r)
        p.ruota(-0.05 * L, q * (r * 1.15 + 0.32), 0.36, 0.2, z - 0.6 * r)
    p.ala((-t + 0.2 * L, 0, z + 0.7 * r), (-t + 0.03 * L, 0, z + 0.55 * r + 0.18 * L), 0.19 * L, 0.095 * L, 0.09, stripe or BIANCO, vert=True)
    p.ruota(t - 0.13 * L, 0.13, 0.24, 0.14, z - 0.6 * r)
    p.ruota(t - 0.13 * L, -0.13, 0.24, 0.14, z - 0.6 * r)


def turbo(p, L=14.4, span=16.2, col=BIANCO, stripe=(150, 34, 40), twin=False, r=0.82, tee=True, high=False, blades=5, belly=None):
    """A low-winged turboprop: one propeller on the nose or two on the wings."""
    z, t = 1.05 + r, L / 2
    nose = t - (0.03 * L if not twin else 0)
    S = [(-t, 0.08, 0.12, z + 0.45 * r), (-t + 0.2 * L, 0.5 * r, 0.56 * r, z + 0.2 * r), (-0.08 * L, r, r, z), (0.2 * L, r, r * 1.02, z), (0.29 * L, 0.84 * r, 0.82 * r, z - 0.14 * r), (nose - 0.1 * L, 0.6 * r, 0.56 * r, z - 0.26 * r),
         (nose, 0.24 * r, 0.24 * r, z - 0.24 * r)]
    s = p.corpo(S, livrea(L, 0, stripe, belly or col, (0.215 * L, 0.285 * L, 20, 72), col, -10, 4), 16, step=0.35)
    p.oblo(s, np.arange(-0.12 * L, 0.19 * L, 0.86), 0.28, 0.3, 0.38)
    zw = z - 0.78 * r if not high else z + 0.85 * r
    dih = 0.05 * span if not high else 0.01 * span
    for q in (1, -1):
        p.ala((0.115 * L, q * r * 0.6, zw), (0.045 * L, q * span / 2, zw + dih), 0.155 * L, 0.075 * L, 0.14, col, stripe)
        if twin:
            y = q * span * 0.165
            zz = zw + dih * 0.33 + 0.12
            p.corpo([(-0.1 * L, 0.08, 0.1, zz), (0.03 * L, 0.34, 0.34, zz), (0.17 * L, 0.36, 0.36, zz + 0.02), (0.24 * L, 0.2, 0.2, zz + 0.05)], lambda x, a: col if x > -0.02 * L else GRIGIO, 12, y0=y, step=0.4)
            p.elica(0.24 * L, y, zz + 0.05, 1.18, blades if blades < 5 else 4)
        p.ruota(0.02 * L if not high else 0.0, q * (span * 0.165 if not high else r * 1.3), 0.3, 0.2, zw)
        if tee:
            zt = z + 0.25 * r + 0.17 * L
            p.ala((-t + 0.02 * L, 0, zt), (-t - 0.02 * L, q * span * 0.155, zt), 0.09 * L, 0.055 * L, 0.1, col)
        else:
            p.ala((-t + 0.1 * L, q * 0.1, z + 0.4 * r), (-t + 0.05 * L, q * span * 0.17, z + 0.45 * r), 0.1 * L, 0.06 * L, 0.1, col)
    p.ala((-t + 0.21 * L, 0, z + 0.5 * r), (-t + 0.05 * L, 0, z + 0.25 * r + 0.172 * L), 0.2 * L, 0.1 * L, 0.09, stripe or col, vert=True)
    if not twin:
        p.elica(nose, 0, z - 0.24 * r, 1.3, blades)
        for q in (1, -1):
            p.m.tube(METAL, [p.w((nose - 0.1 * L, q * 0.62 * r, z - 0.3 * r)), p.w((nose - 0.15 * L, q * 0.86 * r, z - 0.4 * r))], 0.09, (120, 122, 124), 7)
    p.ruota(0.31 * L if twin else nose - 0.12 * L, 0, 0.24, 0.15, z - 0.4 * r)


def leggero(p, L=7.4, span=10.8, col=BIANCO, stripe=(30, 70, 150), high=False, twin=False, r=0.56, elitra=None):
    """A light aeroplane: low or high wing, one engine or two."""
    z, t = 0.62 + r, L / 2
    S = [(-t, 0.05, 0.1, z + 0.22 * r), (-0.18 * L, 0.52 * r, 0.62 * r, z + 0.12 * r), (0.0, 0.96 * r, 1.0 * r, z + 0.06 * r), (0.13 * L, r, 1.12 * r, z + 0.1 * r), (0.24 * L, 0.95 * r, 0.76 * r, z - 0.12 * r), (t - 0.04 * L, 0.6 * r, 0.52 * r, z - 0.2 * r),
         (t, 0.2 * r, 0.2 * r, z - 0.2 * r)]

    def paint(x, a):
        a = a if a <= 180 else a - 360
        side = a if abs(a) <= 90 else (180 - a if a > 0 else -180 - a)
        if -0.07 * L < x < 0.215 * L and 16 < side < (90 if not high else 62) and not (0.045 * L < x < 0.075 * L):
            return VETRO
        return stripe if -16 < side < 4 else col
    p.corpo(S, paint, 14, step=0.24)
    zw = z - 0.72 * r if not high else z + 1.12 * r
    dih = 0.055 * span if not high else 0.015 * span
    for q in (1, -1):
        p.ala((0.12 * L, q * r * (0.6 if not high else 0.0), zw), (0.10 * L if not twin else 0.07 * L, q * span / 2, zw + dih), 0.21 * L, 0.15 * L, 0.13, col, elitra or stripe)
        p.ala((-t + 0.13 * L, q * 0.05, z + 0.22 * r), (-t + 0.09 * L, q * span * 0.155, z + 0.22 * r), 0.115 * L, 0.08 * L, 0.09, col)
        if high:
            p.m.tube(METAL, [p.w((0.03 * L, q * r * 0.9, z - 0.7 * r)), p.w((0.03 * L, q * span * 0.26, zw + dih * 0.5))], 0.035, col, 5)
        if twin:
            y = q * span * 0.15
            zz = zw + dih * 0.3 + 0.14
            p.corpo([(-0.08 * L, 0.06, 0.08, zz), (0.04 * L, 0.28, 0.26, zz), (0.19 * L, 0.27, 0.25, zz), (0.24 * L, 0.13, 0.13, zz)], lambda x, a: col, 10, y0=y, step=0.35)
            p.elica(0.24 * L, y, zz, 0.92, 3, 0.12)
        p.ruota(0.0, q * span * (0.13 if not high else 0.11), 0.19, 0.14, zw if not high else z - 0.5 * r, 0.03)
    p.ala((-t + 0.17 * L, 0, z + 0.3 * r), (-t + 0.01 * L, 0, z + 0.3 * r + 0.155 * L), 0.17 * L, 0.085 * L, 0.08, elitra or stripe, vert=True)
    if not twin:
        p.elica(t, 0, z - 0.2 * r, 0.93, 2, 0.13, a0=70)
    p.ruota(t - 0.16 * L, 0, 0.17, 0.12, z - 0.4 * r, 0.03)


def darwino(p):
    """The airliner of the scheduled flights, fifty seats, two propellers of six blades, the tail in red and blue."""
    L, span, r = 27.3, 24.8, 1.16
    z, t = 1.35 + r, L / 2
    blu, rosso = (44, 48, 104), (212, 44, 48)
    S = [(-t, 0.1, 0.14, z + 0.6 * r), (-t + 0.22 * L, 0.86 * r, 0.88 * r, z + 0.1 * r), (-t + 0.3 * L, r, r, z), (t - 0.19 * L, r, r, z), (t - 0.12 * L, 0.88 * r, 0.9 * r, z - 0.05 * r), (t - 0.06 * L, 0.6 * r, 0.6 * r, z - 0.2 * r), (t, 0.05, 0.05, z - 0.36 * r)]
    s = p.corpo(S, livrea(L, 0, None, (222, 224, 226), (t - 0.105 * L, t - 0.072 * L, 18, 62), a0=-30), 20, step=0.45)
    p.oblo(s, np.r_[np.arange(-0.24 * L, -0.02 * L, 0.78), np.arange(0.02 * L, 0.3 * L, 0.78)], 0.2, 0.3, 0.42)
    zw = z - 0.72 * r
    for q in (1, -1):
        p.ala((0.10 * L, q * r * 0.6, zw), (0.055 * L, q * span / 2, zw + 0.06 * span), 0.118 * L, 0.045 * L, 0.15)
        y, zz = q * 4.1, zw + 0.55
        p.corpo([(-0.075 * L, 0.12, 0.16, zz), (0.0, 0.5, 0.55, zz - 0.05), (0.14 * L, 0.52, 0.58, zz), (0.2 * L, 0.27, 0.27, zz + 0.05)], lambda x, a: BIANCO if x > -0.045 * L else GRIGIO, 12, y0=y, step=0.6)
        p.elica(0.2 * L, y, zz + 0.05, 1.9, 6, 0.26)
        for e in (-0.18, 0.18):
            p.ruota(0.03 * L, y + e, 0.42, 0.24, zz, 0.08)
        p.ala((-t + 0.11 * L, q * 0.25, z + 0.42 * r), (-t + 0.06 * L, q * 5.2, z + 0.42 * r + 0.95), 0.078 * L, 0.045 * L, 0.1)
        p.ruota(t - 0.115 * L, q * 0.14, 0.28, 0.15, z - 0.5 * r)
    a, b = np.array([-t + 0.215 * L, 0, z + 0.62 * r]), np.array([-t + 0.055 * L, 0, z + 0.62 * r + 4.7])
    n = 5
    for i in range(n):
        u0, u1 = i / n, (i + 1) / n
        p.ala(a + (b - a) * u0, a + (b - a) * u1, 5.0 - 2.9 * u0, 5.0 - 2.9 * u1, 0.09, (blu, rosso, blu, rosso, blu)[i], vert=True)
    for q in (1, -1):                                         # the white cross
        for w, h in ((1.35, 0.44), (0.44, 1.35)):
            c = np.array([-t + 0.075 * L, q * 0.225, z + 0.62 * r + 2.5])
            p.quad([c + (-w / 2, 0, -h / 2), c + (w / 2, 0, -h / 2), c + (w / 2, 0, h / 2), c + (-w / 2, 0, h / 2)], (0, q, 0), (246, 246, 246), True)


def elicottero(p, col=(206, 60, 40), low=BIANCO):
    """A light helicopter on its skids."""
    z = 1.55
    p.corpo([(-1.35, 0.2, 0.28, z + 0.3), (-0.7, 0.62, 0.72, z + 0.08), (0.5, 0.74, 0.8, z), (1.35, 0.6, 0.62, z - 0.12), (1.95, 0.1, 0.12, z - 0.3)],
            lambda x, a: VETRO if x > 0.25 and (8 < a < 172) else (col if a <= 180 else low), 14, step=0.22)
    p.corpo([(-6.2, 0.07, 0.08, z + 0.62), (-3.5, 0.12, 0.13, z + 0.5), (-1.0, 0.24, 0.3, z + 0.34)], lambda *_: col, 10, step=1.0)
    p.ala((-5.6, 0, z + 0.55), (-6.35, 0, z + 1.75), 0.75, 0.4, 0.1, low, vert=True)
    p.ala((-5.6, 0, z + 0.6), (-6.1, 0, z - 0.1), 0.6, 0.3, 0.1, col, vert=True)
    for q in (1, -1):
        p.ala((-4.3, q * 0.08, z + 0.52), (-4.4, q * 0.85, z + 0.52), 0.4, 0.3, 0.1, col)
        P = [(-1.5, q * 0.95, 0.06), (1.3, q * 0.95, 0.06), (1.75, q * 0.95, 0.24)]
        for a, b in zip(P[:-1], P[1:]):
            p.m.tube(METAL, [p.w(a), p.w(b)], 0.05, (70, 72, 76), 6)
        for x in (-0.75, 0.75):
            p.m.tube(METAL, [p.w((x, q * 0.95, 0.06)), p.w((x, q * 0.45, z - 0.55))], 0.04, (70, 72, 76), 5)
    p.corpo([(-1.0, 0.26, 0.2, z + 0.86), (0.0, 0.34, 0.26, z + 0.9), (0.6, 0.1, 0.1, z + 0.78)], lambda *_: col, 10, step=0.3)
    p.m.tube(METAL, [p.w((-0.1, 0, z + 1.0)), p.w((-0.1, 0, z + 1.5))], 0.07, (90, 92, 96), 7)
    for a in (12, 132, 252):
        t = math.radians(a)
        e, f = np.array([math.cos(t), math.sin(t), 0]), np.array([-math.sin(t), math.cos(t), 0])
        c = np.array([-0.1, 0, z + 1.47])
        for s in (1, -1):
            p.quad([c + e * 0.2 - f * 0.1, c + e * 5.1 - f * 0.1 - (0, 0, 0.22), c + e * 5.1 + f * 0.1 - (0, 0, 0.22), c + e * 0.2 + f * 0.1], (0, 0, s), (40, 41, 44), True)
    c = np.array([-6.15, 0.2, z + 0.75])
    for a in (30, 120):
        t = math.radians(a)
        e, f = np.array([math.cos(t), 0, math.sin(t)]), np.array([-math.sin(t), 0, math.cos(t)])
        for s in (1, -1):
            p.quad([c - e * 0.85 - f * 0.05, c + e * 0.85 - f * 0.05, c + e * 0.85 + f * 0.05, c - e * 0.85 + f * 0.05], (0, s, 0), (224, 224, 220), True)


N_ = (0.3048, 0.9524)                    # along the stands, to the north
S_ = (-0.3048, -0.9524)
E_ = (0.9524, -0.3048)

# (what, where its middle is, where its nose points, how)
AEREI = [
    (jet, (3024.2, 1311.0), (0.25, 0.97), {}),
    (jet, (3032.0, 1376.6), (0.27, 0.96), dict(stripe=(150, 128, 70))),
    (jet, (2980.8, 1250.2), S_, dict(L=14.6, span=13.4, r=0.86, stripe=(120, 30, 40))),
    (turbo, (2959.0, 1255.6), (-0.3, -0.95), {}),
    (turbo, (3004.6, 1251.6), (0.27, 0.96), dict(stripe=(60, 70, 84))),
    (turbo, (2973.8, 1320.4), S_, dict(col=(58, 64, 82), stripe=(170, 176, 186), twin=True, L=13.6, span=16.6)),
    (turbo, (3055.4, 1406.4), (0.95, -0.27), dict(twin=True, L=13.4, span=16.6, stripe=(30, 74, 128), r=0.78)),
    (leggero, (2983.4, 1335.4), (-0.24, -0.97), dict(twin=True, L=8.7, span=13.4, stripe=(214, 216, 220), r=0.62)),
    (leggero, (2991.4, 1309.4), (-0.2, -0.98), dict(twin=True, L=8.7, span=13.4, stripe=(60, 100, 170), r=0.62)),
    (leggero, (3005.2, 1337.0), (-0.1, -0.99), {}),
    (leggero, (3002.8, 1317.0), (0.0, 1.0), dict(L=8.4, span=10.8, stripe=(36, 80, 170))),
    (leggero, (3006.2, 1305.4), (0.3, 0.95), dict(L=8.2, span=10.4, col=(170, 174, 178), stripe=(120, 126, 132))),
    (leggero, (2950.8, 1117.4), (0.3, 0.95), dict(L=8.3, span=11.0, high=True, stripe=(40, 60, 130))),
    (leggero, (3059.4, 1509.6), (0.8, 0.6), dict(L=8.6, span=11.4, high=True, stripe=(190, 60, 40))),
    (turbo, (3076.2, 1498.4), (0.62, 0.78), dict(twin=True, L=12.0, span=14.6, high=True, r=0.74, stripe=(206, 160, 40), tee=False)),
    (leggero, (3074.8, 1526.8), (0.42, 0.91), dict(L=9.4, span=10.4, stripe=(232, 92, 36), col=(232, 234, 234))),
    (leggero, (3331.4, 1658.6), (-0.22, -0.97), dict(twin=True, L=10.6, span=13.6, r=0.7, stripe=(200, 204, 208))),
    (leggero, (3307.2, 1577.0), (-0.72, 0.69), dict(L=7.6, span=9.6, stripe=(214, 216, 214))),
    (darwino, (2965.6, 1190.4), N_, {}),
    (elicottero, (3079.6, 1474.8), (0.96, -0.27), {}),
    (elicottero, (3072.6, 1454.2), (0.96, -0.27), dict(col=(38, 74, 140))),
]

AUTO = [((2930.6, 1226.0), 108, (236, 236, 234)), ((2930.0, 1222.9), 108, (238, 238, 236)), ((2929.2, 1219.9), 288, (236, 238, 238)), ((2948.6, 1307.0), 126, (238, 238, 236)), ((2950.0, 1309.6), 126, (238, 238, 236)),
        ((2951.8, 1311.6), 126, (236, 236, 236)), ((2953.0, 1313.6), 126, (238, 238, 238)), ((2952.2, 1329.4), 126, (232, 234, 236)), ((3046.6, 1369.4), 10, (30, 32, 36)), ((2908.2, 1152.0), 14, (176, 180, 184)), ((3009.8, 1267.2), 60, (236, 236, 232))]


def cisterna(m, d, A, g, at, nose):
    """The fuel lorry."""
    p = Aereo(m, d, at, nose, g)
    p.corpo([(-4.6, 0.2, 0.2, 1.95), (-4.5, 1.1, 0.85, 1.95), (1.4, 1.1, 0.85, 1.95), (1.5, 0.2, 0.2, 1.95)], lambda x, a: (228, 230, 230) if not -1.9 < x < -1.3 else (206, 40, 40), 14, step=0.6, per=3.0)
    w = p.w
    for x0, x1, z0, z1, c in ((-4.4, 1.6, 0.75, 1.1, (60, 62, 66)), (1.7, 3.9, 0.55, 2.6, (238, 238, 236))):
        for y in (1, -1):
            p.quad([(x0, y * 1.15, z0), (x1, y * 1.15, z0), (x1, y * 1.15, z1), (x0, y * 1.15, z1)], (0, y, 0), c)
        for x, s in ((x0, -1), (x1, 1)):
            p.quad([(x, -1.15, z0), (x, 1.15, z0), (x, 1.15, z1), (x, -1.15, z1)], (s, 0, 0), c)
        p.quad([(x0, -1.15, z1), (x1, -1.15, z1), (x1, 1.15, z1), (x0, 1.15, z1)], (0, 0, 1), c)
    p.quad([(3.915, -1.02, 1.45), (3.915, 1.02, 1.45), (3.915, 1.0, 2.4), (3.915, -1.0, 2.4)], (1, 0, 0), VETRO, True)
    for y in (1, -1):
        p.quad([(2.5, y * 1.165, 1.5), (3.6, y * 1.165, 1.5), (3.6, y * 1.165, 2.35), (2.5, y * 1.165, 2.35)], (0, y, 0), VETRO, True)
        for x in (-3.6, -2.4, 2.8):
            m.tube(METAL, [w((x, y * 0.86, 0.48)), w((x, y * 1.17, 0.48))], 0.48, GOMMA, 14)


def trattorino(m, d, g, at, nose, col=(236, 190, 40)):
    """A tug for the planes, a cart behind it."""
    p = Aereo(m, d, at, nose, g)
    for x0, x1, z0, z1, h, c in ((-1.2, 1.2, 0.28, 0.85, 0.72, col), (-0.9, 0.0, 0.85, 1.1, 0.6, (40, 42, 44)), (-3.9, -1.7, 0.5, 0.62, 0.7, (150, 154, 156))):
        for y in (1, -1):
            p.quad([(x0, y * h, z0), (x1, y * h, z0), (x1, y * h, z1), (x0, y * h, z1)], (0, y, 0), c)
        for x, s in ((x0, -1), (x1, 1)):
            p.quad([(x, -h, z0), (x, h, z0), (x, h, z1), (x, -h, z1)], (s, 0, 0), c)
        p.quad([(x0, -h, z1), (x1, -h, z1), (x1, h, z1), (x0, h, z1)], (0, 0, 1), c)
    for x in (-0.8, 0.8, -3.5, -2.1):
        for y in (1, -1):
            m.tube(METAL, [p.w((x, y * 0.5, 0.27)), p.w((x, y * 0.73, 0.27))], 0.27, GOMMA, 10)


def scaletta(m, d, g, at, nose):
    """Steps up to a cabin door."""
    p = Aereo(m, d, at, nose, g)
    for i in range(7):
        p.quad([(0.3 * i, -0.45, 0.35 + 0.25 * i), (0.3 * i + 0.32, -0.45, 0.35 + 0.25 * i), (0.3 * i + 0.32, 0.45, 0.35 + 0.25 * i), (0.3 * i, 0.45, 0.35 + 0.25 * i)], (0, 0, 1), (150, 154, 158))
    for y in (-0.47, 0.47):
        m.tube(METAL, [p.w((0, y, 0.25)), p.w((2.1, y, 1.95))], 0.035, (210, 212, 214), 5)
        d.tube(METAL, [p.w((0, y, 1.2)), p.w((2.1, y, 2.9))], 0.025, (232, 180, 40), 5)
        for x in (0, 2.1):
            d.tube(METAL, [p.w((x, y, 0.3 + x * 0.8)), p.w((x, y, 1.2 + x * 0.81))], 0.025, (232, 180, 40), 5)
        m.tube(METAL, [p.w((0.2, y - 0.05, 0.18)), p.w((0.2, y + 0.05, 0.18))], 0.18, GOMMA, 8)
        m.tube(METAL, [p.w((1.7, y, 0.1)), p.w((1.7, y, 1.6))], 0.035, (150, 154, 158), 5)


def tutto(m, d, A, g):
    for f, at, nose, kw in AEREI:
        f(Aereo(m, d, at, nose, g), **kw)
        n = np.array(nose) / np.hypot(*nose)                          # cones at the wing tips of the big ones
        if f in (jet, darwino):
            for s in (1, -1):
                q = np.array(at) + s * np.array([-n[1], n[0]]) * (kw.get("span", 24.8 if f is darwino else 19.6) / 2 + 0.6)
                z = g(*q)
                m.tube(METAL, [FRAME.W(*q, z), FRAME.W(*q, z + 0.03)], 0.2, (232, 92, 36), 8)
                for r0, z0, z1, c in ((0.13, 0.03, 0.22, (232, 92, 36)), (0.1, 0.22, 0.34, (244, 244, 240)), (0.07, 0.34, 0.5, (232, 92, 36))):
                    m.tube(METAL, [FRAME.W(*q, z + z0), FRAME.W(*q, z + z1)], r0, c, 8)
    for i, ((x, y), h, c) in enumerate(AUTO):
        k.car(m, d, A, x, y, g(x, y), h, c, H=1.9 if i in (3, 4, 5, 6, 7) else 1.44, L=4.7 if i in (3, 4, 5, 6, 7) else 4.3)
    cisterna(m, d, A, g, (2953.0, 1123.6), (0.94, -0.36))
    trattorino(m, d, g, (3048.2, 1376.0), (0.2, 0.98))
    trattorino(m, d, g, (2995.4, 1391.4), (0.57, 0.82), (238, 200, 40))
    trattorino(m, d, g, (3012.6, 1263.6), (0.9, 0.2), (236, 236, 232))
    scaletta(m, d, g, (2963.6, 1199.6), (0.95, -0.3))


def textures():
    import lugano_sud_kit as L
    rng = np.random.default_rng(12)
    A = L.atlante(rng)
    return L.files_of(A, rng), A
