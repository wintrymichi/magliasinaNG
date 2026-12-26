"""The slides of the water park of Rivera (step "rivera"): fibreglass tubes that leave the second dome, wind round their
steel posts outside and go back in: two mint ones, the wide green one for rafts with the big funnel, a blue, a purple
one with its bowl, a thin green one. The orthophoto gives the lines (corrected for its lean: 0.13 m a metre of height
to the west), its shadows and the photos the heights; swisstopo's survey does not have the slides at all."""
import itertools
import math

import numpy as np
import stazioni_kit as sk
from gottardo_kit import METAL
from rivera_kit import STEEL, TUBO, Cosa, curve, pipe, soft, strut, torus, uv
from rivera_splash import SCIVOLI
from shapely.geometry import Point

G = 471.5
MINT, PALE, GREEN = (132, 204, 132), (152, 214, 160), (118, 196, 96)
YELLOW, PURPLE, BLUE, FUNNEL = (208, 214, 96), (98, 66, 146), (42, 54, 176), (96, 178, 140)


def ring(c, r, h0, h1, a0, turns, n=9):
    """A turn of a slide round (x, y): points from the angle a0 (degrees), turns < 0: clockwise."""
    t = np.linspace(0, 1, n)
    a = math.radians(a0) + 2 * math.pi * turns * t
    return [(c[0] + r * math.cos(b), c[1] + r * math.sin(b), h0 + (h1 - h0) * k) for b, k in zip(a, t)]


A_ = [(3749.5, 15054.5, 14.2), (3751.7, 15058.7, 14.0), (3755.0, 15060.7, 13.9), (3758.8, 15063.3, 13.6), (3761.0, 15067.0, 13.3), (3760.3, 15070.6, 13.0),
      (3757.0, 15072.0, 12.8), (3753.0, 15071.3, 12.6), (3749.5, 15070.0, 12.5), (3745.5, 15069.6, 12.3), (3743.5, 15073.5, 12.0),
      (3741.0, 15078.0, 11.7), (3737.3, 15081.8, 11.4), (3732.6, 15080.8, 10.9), *ring((3727.2, 15083.2), 3.9, 10.5, 9.2, -30, 1.02),
      (3728.4, 15078.6, 9.0), (3724.0, 15075.8, 8.7), (3721.0, 15078.0, 8.3), (3716.5, 15080.2, 7.8), (3712.7, 15079.8, 7.3), (3711.0, 15077.0, 7.0),
      (3712.3, 15074.0, 6.6), (3716.5, 15073.0, 6.1), (3720.5, 15071.5, 5.5), (3724.0, 15067.0, 4.8), (3728.0, 15061.0, 4.0), (3731.0, 15056.5, 3.6)]
C_ = [(3740.8, 15057.0, 11.8), (3741.0, 15061.5, 11.5), (3741.2, 15066.0, 11.3), (3741.2, 15071.0, 11.0), (3739.5, 15074.5, 10.9), (3736.5, 15075.6, 10.8),
      (3733.0, 15074.5, 10.6), (3729.5, 15071.4, 10.0), (3726.0, 15072.6, 9.5), (3722.4, 15076.6, 9.1), (3720.5, 15080.8, 8.8), (3717.5, 15082.0, 8.6),
      (3714.5, 15079.4, 8.3), (3715.0, 15075.5, 7.9), *ring((3712.8, 15068.4), 3.9, 7.6, 6.6, 50, 0.95), (3718.6, 15068.0, 6.2), (3721.4, 15062.0, 5.2),
      (3727.5, 15056.5, 4.4)]
D_ = [(3736.6, 15054.0, 14.6), (3735.0, 15058.5, 14.5), (3733.0, 15063.0, 14.4), (3731.0, 15067.0, 14.1), (3728.0, 15069.6, 13.7), (3724.5, 15069.3, 13.3),
      (3722.3, 15066.5, 12.8), (3723.8, 15063.5, 12.3), (3727.5, 15062.9, 11.8), (3730.2, 15066.0, 11.2), (3733.0, 15069.4, 10.6), (3737.0, 15072.6, 10.0),
      (3741.0, 15076.2, 9.5), (3744.2, 15079.6, 9.3)]
E_ = [(3757.6, 15074.7, 4.4), (3761.5, 15071.8, 3.9), (3763.7, 15068.0, 3.5), (3763.6, 15064.5, 3.1), (3760.5, 15061.5, 2.7), (3756.5, 15058.6, 2.4), (3752.0, 15055.5, 2.2)]
G_ = [(3744.6, 15061.0, 9.2), (3746.4, 15065.4, 8.7), *ring((3748.6, 15069.3), 2.3, 8.4, 6.2, 200, -1.0, 8), (3751.0, 15066.2, 5.6), (3756.0, 15064.4, 4.8), (3759.6, 15060.6, 4.2), (3757.0, 15056.8, 4.0), (3753.0, 15055.0, 3.9)]
B_ = [(3750.8, 15060.0, 9.7), (3751.5, 15064.5, 9.5), (3752.0, 15068.0, 9.3), (3754.0, 15070.0, 9.2), (3757.0, 15069.5, 9.0), (3759.5, 15067.5, 8.8), (3762.5, 15068.8, 8.5),
      (3765.5, 15067.5, 8.2), (3765.3, 15065.0, 7.9), (3762.5, 15064.0, 7.6), (3760.4, 15066.0, 7.3), (3758.0, 15068.2, 7.0), (3755.2, 15067.0, 6.6), (3753.8, 15063.0, 6.3), (3751.6, 15059.0, 6.1)]
P_ = [(3730.6, 15055.6, 8.2), (3728.0, 15059.5, 8.0), (3722.0, 15064.5, 7.6), (3718.0, 15065.0, 7.1), (3714.0, 15062.4, 6.5), (3712.6, 15059.6, 6.0)]
BELLS = [(3745.5, 15069.5, 12.3, 1.9), (3737.4, 15081.7, 11.4, 1.9), (3724.6, 15076.0, 8.7, 2.1)]
FUNNEL_AX = ((3743.9, 15079.6, 7.7), (3758.3, 15074.4, 4.4))      # the open mouth, the narrow end
BOWL = (3716.0, 15057.6)
POSTS = [((3727.5, 15082.4), 9.6), ((3715.7, 15077.5), 8.0), ((3713.2, 15068.3), 7.0), ((3726.6, 15066.6), 12.6), ((3733.5, 15072.5), 10.4),
         ((3739.3, 15071.8), 11.0), ((3736.5, 15066.7), 11.4), ((3753.5, 15068.4), 12.4), ((3745.0, 15074.6), 11.6), ((3722.2, 15072.8), 9.2)]


def level(pts):
    p = np.array(pts, float)
    p[:, :2] = uv(*p[:, :2])
    p[:, 2] += G
    return p


class Scivoli(Cosa):
    AT = uv((3735.0, 15076.0))[0]

    def draw(self, m, d, A):
        T = []
        for pts, r, col, k in ((A_, 0.8, MINT, 10), (C_, 0.8, PALE, 10), (D_, 1.35, GREEN, 12), (E_, 1.4, MINT, 12), (G_, 0.55, GREEN, 8), (B_, 0.45, BLUE, 8), (P_, 0.6, PURPLE, 8)):
            P = curve(level(pts), 0.75 if r < 1 else 1.0)
            pipe(m if pts is E_ else d, P, r, col, k)             # only the low way back can be reached by a car
            T.append((P, r))
            self.collars(d, P, r)
        for x, y, h, r in BELLS:
            self.bell(d, level([(x, y, h)])[0], r)
        self.funnel(m, d)
        self.bowl(m, d)
        for (x, y), h in POSTS:
            self.post(m, d, uv((x, y))[0], G + h, T)

    def collars(self, d, P, r):
        """The white ring where the tube goes through the membrane."""
        s = np.array([p[2] - float(SCIVOLI.z(np.array(min(SCIVOLI.share(p[:2]), 1.27)))) if SCIVOLI.share(p[:2]) < 1.27 else 9.0 for p in P])
        for i in np.flatnonzero(np.sign(s[:-1]) != np.sign(s[1:])):
            t = P[i + 1] - P[i]
            torus(d, (P[i] + P[i + 1]) / 2, t, r + 0.12, 0.2, (232, 234, 234), k=16, q=5)

    def bell(self, d, c, r):
        """A yellow drum over a bend: ribbed, a flat dome on it."""
        a = np.linspace(0, 2 * math.pi, 19)
        prof = [(0.75, -1.15), (0.96, -0.9), (1.0, -0.3), (0.98, 0.45), (0.86, 0.85), (0.5, 1.1), (0.02, 1.18)]
        P = np.stack([np.c_[c[0] + r * q * np.cos(a), c[1] + r * q * np.sin(a), np.full(19, c[2] + z)] for q, z in prof])
        N = P - (c + np.array([0, 0, -0.2]))
        N[..., 2] *= 1.5
        N /= np.linalg.norm(N, axis=-1, keepdims=True)
        soft(d, TUBO, P, N, np.stack(np.broadcast_arrays((a / 2.1)[None], np.linspace(0.1, 0.9, len(prof))[:, None]), -1), YELLOW)
        for z in (-0.35, 0.4):
            torus(d, c + np.array([0, 0, z]), (0, 0, 1), r, 0.07, tuple(int(x * 0.86) for x in YELLOW), k=18, q=4)

    def funnel(self, m, d):
        a, b = level(FUNNEL_AX)
        e = (b - a) / np.linalg.norm(b - a)
        s = np.cross(e, (0, 0, 1.0))
        s /= np.linalg.norm(s)
        u = np.cross(s, e)
        L = np.linalg.norm(b - a)
        k = 24
        t = np.linspace(0, 2 * math.pi, k + 1)
        q = np.array([0, .12, .3, .5, .7, .86, 1.0])
        R = np.array([6.4, 6.1, 5.0, 3.85, 2.75, 1.9, 1.5])
        o = np.cos(t)[:, None] * s + np.sin(t)[:, None] * u
        P = a + (q * L)[:, None, None] * e + R[:, None, None] * o[None]
        N = np.broadcast_to(o[None] + 0.38 * e, P.shape)
        UV = np.stack(np.broadcast_arrays((t * 1.6)[None], (q * L / 2.5)[:, None]), -1)
        soft(d, TUBO, P, N, UV, FUNNEL, both=True)
        torus(d, a, e, 6.42, 0.16, (176, 214, 190), k=k, q=5)
        # the mouth: a flat green net of ribs with the way in below the middle
        for i in range(-3, 4):
            w = math.sqrt(6.35 ** 2 - (i * 1.6) ** 2)
            strut(d, a + i * 1.6 * s - w * u, a + i * 1.6 * s + w * u, 0.05, (126, 156, 146), 4)
            strut(d, a + i * 1.6 * u - w * s, a + i * 1.6 * u + w * s, 0.05, (126, 156, 146), 4)
        cap = np.stack([a + r * o + 0.25 * e for r in (0.05, 6.3)])
        soft(d, TUBO, cap, np.broadcast_to(-e, cap.shape), np.stack([o @ s * r / 2.5 for r in (0.05, 6.3)])[..., None] * [1, 0] + [0, 0.3], (108, 170, 140))
        # the steel cage: rings and slanting bars round the cone, legs to the ground
        J = []
        for f, r in ((0.02, 7.05), (0.24, 6.1), (0.46, 4.85), (0.68, 3.6), (0.9, 2.5)):
            c = a + f * L * e
            torus(d, c, e, r, 0.07, STEEL, k=k // 2 * 2, q=4, mat=METAL)
            J.append((c, r))
        for (c0, r0), (c1, r1) in itertools.pairwise(J):
            for i in range(0, k, 2):
                strut(d, c0 + r0 * o[i], c1 + r1 * o[(i + 1) % k], 0.045, STEEL, 4)
                strut(d, c0 + r0 * o[(i + 2) % k], c1 + r1 * o[(i + 1) % k], 0.045, STEEL, 4)
        for c, r in (J[0], J[1], J[2], J[4]):
            for q in (-1, 1):
                p = c + q * r * 0.62 * s - r * 0.78 * u
                foot = (p[0] + q * 0.5 * s[0], p[1] + q * 0.5 * s[1])
                strut(m, (*foot, self.g(*foot) - 0.4), p, 0.13, STEEL, 7)

    def bowl(self, m, d):
        c = np.array(uv(BOWL)[0])
        n = 28
        t = np.linspace(0, 2 * math.pi, n + 1)
        o = np.c_[np.cos(t), np.sin(t)]
        prof = [(0.7, 1.7), (2.6, 2.7), (4.4, 3.7), (5.4, 4.5), (5.55, 5.1), (5.3, 5.3), (3.6, 5.85), (1.7, 6.3), (0.04, 6.5)]
        P = np.stack([np.c_[c + r * o, np.full(n + 1, G + h)] for r, h in prof])
        g = np.gradient(np.array(prof), axis=0)
        N = np.stack([np.c_[o * z, np.full(n + 1, -r)] for r, z in g])
        UV = np.stack(np.broadcast_arrays((t * 2)[None], np.linspace(0.08, 1.9, len(prof))[:, None]), -1)
        soft(d, TUBO, P, N, UV, PURPLE)
        for i in range(0, n, 2):                                  # the ribs of the lid
            pipe(d, [(*(c + r * o[i]), G + h + 0.04) for r, h in prof[5:]], 0.05, (128, 98, 172), k=4)
        z = self.g(*c)
        pipe(m, [(*c, z - 0.3), (*c, G + 1.2), (*c, G + 2.0)], 0.75, PURPLE, k=12)
        for i in range(0, n, 4):
            p = c + 5.0 * o[i]
            strut(m, (*p, self.g(*p) - 0.4), (*p, G + 4.3), 0.1, STEEL, 6)

    def post(self, m, d, p, zt, T):
        """A steel post and its arms to every tube within reach."""
        z = self.g(*p)
        strut(m, (*p, z - 0.4), (*p, zt), 0.21, STEEL, 9)
        flat = Point(*p).buffer(0.21, 3)
        sk.m_flat(m, METAL, flat, zt, STEEL)
        done = []
        for P, r in T:
            q = np.hypot(P[:, 0] - p[0], P[:, 1] - p[1])
            for i in np.flatnonzero((q < 5.2) & (q > r + 0.2) & (P[:, 2] - r < zt) & (P[:, 2] > z + 2.4)):
                e = (P[i, :2] - p) / q[i]
                if any(abs(P[i, 2] - w) < 1.2 and e @ f > 0.35 for f, w in done):
                    continue
                done.append((e, P[i, 2]))
                end = P[i] - np.array([0, 0, r * 0.92])
                strut(d, (*p, end[2] - 0.55), end, 0.085, STEEL, 5)
                strut(d, (*p, end[2] - 0.12), end, 0.05, STEEL, 4)
