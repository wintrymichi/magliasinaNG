"""The light vehicles of the traffic, made of curves: no brand, no foreign mesh or texture.

    python godot/cars/traffic/make_traffic.py            -> godot/game/traffic/models.bin

Each body is one skin: cross sections along the car, whose points always mean the same (sill, shoulder, belt line, window, roof),
so a face knows by its place in the grid whether it is paint or glass. Lamps, grille, plates and door gaps are thin patches laid on it. Three
levels of detail come from the same curves. Axes as in Godot: x right, y up, -z forward; the origin is on the ground, in the middle.

A kind that has a <kind>.glb beside this file (made in Blender by build.py) comes from there instead; its nodes are body_0..2 and
wheel_<fl..>_0..2, and a material's name says the part.

File: "TMD2", number of kinds, then for each kind three levels: number of surfaces (the second is see-through glass), and for each
vertices, indices, then position (3 float), normal (3 float), part and spare (2 float), uv2 (2 float), indices (int32). uv2 of a wheel:
height and z of its hub; of a plate: -1 - u, v (+ 2 behind), all others 0.
"""
import json
import os
import struct
import sys

import numpy as np

PAINT, GLASS, BLACK, HEAD, TAIL, LEFT, RIGHT, TYRE, RIM, METAL, UNDER, PLATE, BOX, GAP = range(14)
SEEN_THROUGH, INTERIOR, SEAT, DRIVER = 17, 18, 19, 20              # 14 to 16 are the lamps of a traffic light, 21 and 22 its poles
BLUE, DISPLAY = 23, 24
NAMES = {"paint": PAINT, "glass": GLASS, "black": BLACK, "head": HEAD, "tail": TAIL, "blink_left": LEFT, "blink_right": RIGHT, "tyre": TYRE, "rim": RIM,
         "metal": METAL, "under": UNDER, "plate": PLATE, "box": BOX, "gap": GAP, "interior": INTERIOR, "seat": SEAT, "driver": DRIVER,
         "blue": BLUE, "display": DISPLAY}


def curve(*pts):
    """A smooth curve through the points that does not swing out (monotone cubic)."""
    p = np.array(pts, float)
    x, y = p[:, 0], p[:, 1]
    h = np.diff(x)
    d = np.diff(y) / h
    m = np.zeros(len(x))
    for i in range(1, len(x) - 1):
        if d[i - 1] * d[i] > 0:
            w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])
    m[0], m[-1] = d[0], d[-1]

    def f(q):
        q = np.clip(q, x[0], x[-1])
        i = np.clip(np.searchsorted(x, q, side="right") - 1, 0, len(h) - 1)
        t = (q - x[i]) / h[i]
        return ((1 + 2 * t) * (1 - t) ** 2 * y[i] + t * (1 - t) ** 2 * h[i] * m[i] + t * t * (3 - 2 * t) * y[i + 1] + t * t * (t - 1) * h[i] * m[i + 1])
    return f


class Mesh:
    def __init__(self):
        self.v, self.f, self.part, self.hub, self.group = [], [], [], [], []

    def add(self, V, F, part, group=0, hub=(0.0, 0.0)):
        """V: points, F: triangles, clockwise from outside; part: one or one for each face. Faces of one group share their normals."""
        n = len(self.v)
        self.v += [tuple(p) for p in V]
        self.hub += [hub] * len(V)
        part = [part] * len(F) if np.isscalar(part) else part
        for t, p in zip(F, part):
            self.f.append(tuple(n + i for i in t))
            self.part.append(p)
            self.group.append(group)

    def mirrored(self, V, F, part, group=0, hub=(0.0, 0.0)):
        V = np.asarray(V, float)
        self.add(V, F, part, group, hub)
        swap = {LEFT: RIGHT, RIGHT: LEFT}
        p2 = swap.get(part, part) if np.isscalar(part) else [swap.get(p, p) for p in part]
        self.add(V * [-1, 1, 1], [t[::-1] for t in F], p2, group, hub)

    def done(self, sharp=38.0):
        """Arrays with a point for each (place, part, smooth group)."""
        V = np.array(self.v, float)
        F = np.array(self.f)
        a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
        N = np.cross(c - a, b - a)                       # clockwise from outside
        area = np.linalg.norm(N, axis=1)
        ok = area > 1e-7
        F, N, area = F[ok], N[ok], area[ok]
        part, group = np.array(self.part)[ok], np.array(self.group)[ok]
        U = N / area[:, None]
        key = np.round(V * 2000).astype(int)
        at = {}
        for i, t in enumerate(F):
            for k in t:
                at.setdefault((tuple(key[k]), group[i]), []).append(i)
        out, index, seen = [], [], {}
        cos = np.cos(np.radians(sharp))
        for i, t in enumerate(F):
            for k in t:
                near = [j for j in at[(tuple(key[k]), group[i])] if U[i] @ U[j] > cos]
                n = N[near].sum(0)
                n = n / max(np.linalg.norm(n), 1e-9)
                q = (tuple(key[k]), int(part[i]), tuple(np.round(n * 200).astype(int)))
                if q not in seen:
                    seen[q] = len(out)
                    out.append((*V[k], *n, float(part[i]), 0.0, *self.hub[k]))
                index.append(seen[q])
        return np.array(out, "<f4"), np.array(index, "<i4")


# ---------------------------------------------------------------- the skin of a car
def grid_faces(nu, nv):
    F, cell = [], []
    for i in range(nu - 1):
        for j in range(nv - 1):
            a, b, c, d = i * nv + j, i * nv + j + 1, (i + 1) * nv + j + 1, (i + 1) * nv + j
            F += [(a, b, c), (a, c, d)]
            cell += [(i, j), (i, j)]
    return F, cell


class Car:
    """The numbers of a body. z from the nose (-) to the tail (+)."""

    def __init__(self, **k):
        self.__dict__.update(k)

    def stations(self, level):
        """z of the cross sections: what must be met exactly, and as many between as the level wants."""
        c = self
        step = [0.085, 0.22, 0.6][level]
        keys = [c.z0, c.z1, c.cowl, c.roof0, c.roof1, c.tail_glass]
        for a, b in c.windows:
            keys += [a, b]
        z = list(keys)
        z += [c.z0 + q for q in ([.015, .04, .08, .14, .22] if level == 0 else [.05, .18] if level == 1 else [.12])]
        z += [c.z1 - q for q in ([.012, .035, .075, .14] if level == 0 else [.04, .14] if level == 1 else [.1])]
        for h in c.axles:
            n = [11, 6, 0][level]
            z += [h + c.arch * np.cos(t) for t in np.linspace(0, np.pi, n)] if n else []
        z = sorted(set(np.round([q for q in z if c.z0 <= q <= c.z1], 4)))
        out = [z[0]]
        for q in z[1:]:
            if q - out[-1] < 0.012 and q not in np.round(keys, 4):
                continue
            n = int(np.ceil((q - out[-1]) / step))
            out += list(np.linspace(out[-1], q, n + 1)[1:])
        return np.array(out)

    def section(self, z, level):
        """The half cross section at z: [(x, y)], and the number of the first point of each band."""
        c = self
        w, sh = float(c.width(z)), float(c.shoulder(z))
        top, belt = float(c.top(z)), float(c.belt(z))
        floor = float(c.floor(z))
        low = floor + 0.03
        for h in c.axles:
            if level < 2 and abs(z - h) < c.arch:
                low = max(low, c.hub + np.sqrt(max(c.arch ** 2 - (z - h) ** 2, 0)))
        belt = min(belt, top - 0.004)
        sh = min(sh, belt - 0.02)
        low = min(low, sh - 0.05)
        cab = max(top - belt, 0.0)
        # how far in the roof's edge is
        rise = np.clip(cab / max(c.cab_high, 0.01), 0, 1)
        wr = (w - 0.035) - (w - 0.035 - c.roof_w) * rise
        edge = top - (0.028 + 0.045 * rise)                       # height of the roof's edge
        edge = max(edge, belt + 0.002)
        flare = sum(c.flare * np.exp(-((z - h) / (c.arch * 1.15)) ** 4) for h in c.axles)
        side = {0: [0.0, .12, .3, .5, .7, .86, 1.0], 1: [0.0, .35, .7, 1.0], 2: [0.0, 1.0]}[level]
        P = [(w * 0.55, floor), (w - 0.09, floor), (w - 0.03, floor + 0.012 if low < floor + 0.05 else low - 0.004)]
        for t in side:
            y = low + (sh - low) * t
            bulge = -0.040 * (1 - t) ** 2.2 + c.waist * np.sin(np.pi * np.clip((y - c.waist_y[0]) / (c.waist_y[1] - c.waist_y[0]), 0, 1))
            P.append((w + bulge + flare * (1 - 0.8 * t), y))
        P.append((w - 0.012, belt - 0.4 * (belt - sh)))
        P.append((w - 0.035, belt))
        win0 = belt + min(0.018, cab * 0.3)
        win1 = max(edge - 0.035, win0)
        n = {0: 4, 1: 2, 2: 1}[level]

        def x_at(y):
            t = (y - belt) / max(edge - belt, 1e-6)
            return (w - 0.035) + (wr - w + 0.035) * (t ** 1.25 if cab > 0.05 else t)
        for t in np.linspace(0, 1, n + 1):
            y = win0 + (win1 - win0) * t
            P.append((x_at(y), y))
        P.append((wr, edge))
        for t in ({0: [.93, .8, .55, .28, 0], 1: [.85, .45, 0], 2: [.8, 0]}[level]):
            P.append((wr * t, top - (top - edge) * t ** 3.2))
        k = {"side": 3, "belt": 3 + len(side) + 1, "win": 3 + len(side) + 2, "edge": 3 + len(side) + 2 + n + 1}
        return P, k


def body(m, c, level):
    Z = c.stations(level)
    rows = [c.section(z, level) for z in Z]
    k = rows[0][1]
    bow = [c.bow0, c.bow1]
    V = []
    for z, (P, _) in zip(Z, rows):
        for x, y in P:
            # nose and tail are round seen from above and lean back seen from the side
            q = z
            f = np.clip((c.z0 + 0.55 - z) / 0.55, 0, 1)
            r = np.clip((z - c.z1 + 0.45) / 0.45, 0, 1)
            q += f * (bow[0] * (x / c.wide) ** 2 * 4 + c.lean0 * abs(y - c.nose_y))
            q -= r * (bow[1] * (x / c.wide) ** 2 * 4 + c.lean1 * abs(y - c.nose_y))
            V.append((x, y, q))
    nv = len(rows[0][0])
    F, cell = grid_faces(len(Z), nv)
    part = []
    mid = (Z[1:] + Z[:-1]) / 2
    for i, j in cell:
        z = mid[i]
        p = PAINT
        if j < 2:
            p = UNDER
        elif j == 2 and level < 2:
            p = BLACK
        elif k["win"] <= j < k["edge"] - 1 and any(a < z < b for a, b in c.windows):
            p = GLASS
        elif k["win"] <= j < k["edge"] - 1 and c.windows[0][0] < z < c.windows[-1][1]:
            p = BLACK                                         # between the windows
        elif j >= k["edge"] and (c.cowl < z < c.roof0 or c.roof1 < z < c.tail_glass):
            p = GLASS
        elif k["side"] <= j < k["side"] + (2 if level == 0 else 1) and c.cladding and level < 2:
            p = BLACK
        part.append(p)
    m.mirrored(V, [t[::-1] for t in F], part, 1)
    for e in (0, len(Z) - 1):                                 # the ends
        ring = np.array(V[e * nv:(e + 1) * nv])
        mid_ = np.array([[0, ring[:, 1].mean(), ring[:, 2].mean()]])
        n = len(ring)
        C = np.concatenate([ring, [[0, ring[0, 1], ring[0, 2]]], mid_])
        T = [(i, n + 1, i + 1) if e == 0 else (i, i + 1, n + 1) for i in range(n - 1)] + ([(n, n + 1, 0)] if e == 0 else [(n, 0, n + 1)])
        m.mirrored(C, orient(C, T, (0, ring[:, 1].mean(), 0)), PAINT, 1)
    return Skin(m)


class Skin:
    """The body as it is now, to lay patches on."""

    def __init__(self, m):
        V = np.array(m.v)
        F = np.array(m.f)
        self.a, self.b, self.c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]

    def hit(self, p, axis, sign):
        """The outermost place of the skin over the point p (the two other coordinates), seen along `axis` from `sign`."""
        o = [i for i in range(3) if i != axis]
        a, b, c = self.a[:, o], self.b[:, o], self.c[:, o]
        d = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
        with np.errstate(all="ignore"):
            u = ((p[0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (p[1] - a[:, 1]) * (c[:, 0] - a[:, 0])) / d
            v = ((b[:, 0] - a[:, 0]) * (p[1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (p[0] - a[:, 0])) / d
        ok = (np.abs(d) > 1e-9) & (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6)
        if not ok.any():
            return None
        q = self.a[ok, axis] + u[ok] * (self.b[ok, axis] - self.a[ok, axis]) + v[ok] * (self.c[ok, axis] - self.a[ok, axis])
        return float((q * sign).max() * sign)


def patch(m, skin, quad, axis, sign, part, n=(4, 2), lift=0.006, both=True, group=2):
    """A four-sided patch laid on the skin. quad: corners in the two other coordinates, round the edge."""
    q = np.array(quad, float)
    P, good = [], True
    for i in range(n[0] + 1):
        for j in range(n[1] + 1):
            s, t = i / n[0], j / n[1]
            p = (q[0] * (1 - s) + q[1] * s) * (1 - t) + (q[3] * (1 - s) + q[2] * s) * t
            h = skin.hit(p, axis, sign)
            if h is None:
                good = False
                break
            P.append(np.insert(p, axis, h + sign * lift))
    if not good:
        return False
    F, _ = grid_faces(n[0] + 1, n[1] + 1)
    P = np.array(P)
    a, b, c = P[F[0][0]], P[F[0][1]], P[F[0][2]]
    if np.cross(c - a, b - a)[axis] * sign < 0:
        F = [t[::-1] for t in F]
    (m.mirrored if both else m.add)(P, F, part, group)
    return True


def box(m, lo, hi, part, group=4, both=False, only=None):
    x0, y0, z0 = lo
    x1, y1, z1 = hi
    V = [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    F = [(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)]
    A = np.array(V)
    mid = A.mean(0)
    G = []
    for t in F:
        n = np.cross(A[t[2]] - A[t[0]], A[t[1]] - A[t[0]])
        G.append(t if n @ (A[list(t)].mean(0) - mid) > 0 else t[::-1])
    (m.mirrored if both else m.add)(V, G, part, group)


def wheel(m, x, y, z, r, w, level, double=False):
    n = [20, 10, 6][level]
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    hub = (y, z)

    def ring(x_, q):
        return [(x_, y + q * np.sin(t), z + q * np.cos(t)) for t in a]

    def band(A, B, part, group):
        V = A + B
        F = []
        for i in range(n):
            j = (i + 1) % n
            F += [(i, n + i, n + j), (i, n + j, j)]
        P = np.array(V)
        c = np.array([x - w / 2, y, z])
        t = F[0]
        nn = np.cross(P[t[2]] - P[t[0]], P[t[1]] - P[t[0]])
        if nn @ (P[list(t)].mean(0) - c) < 0:
            F = [q[::-1] for q in F]
        m.mirrored(V, F, part, group, hub)
    if level == 2:
        band(ring(x - w, r), ring(x, r), TYRE, 5)
        C = ring(x, r) + [(x, y, z)]
        m.mirrored(C, [(i, (i + 1) % n, n) for i in range(n)], TYRE, 6, hub)
        return
    band(ring(x - w, r * .97), ring(x - 0.02, r), TYRE, 5)
    band(ring(x - 0.02, r), ring(x, r * .93), TYRE, 5)
    rim = r * 0.68
    band(ring(x, r * .93), ring(x - 0.004, rim), TYRE, 6)
    band(ring(x - 0.004, rim), ring(x - 0.03, rim * .93), RIM, 6)
    # five double spokes, dark between them
    C = ring(x - 0.06, rim * .93) + [(x - 0.06, y, z)]
    m.mirrored(C, [(i, (i + 1) % n, n) for i in range(n)], BLACK, 7, hub)
    if level == 0:
        for s in range(5):
            t = s * 2 * np.pi / 5
            V = []
            for q, h, dx in ((0.02, .16, -.022), (rim * .55, .15, -.018), (rim * .95, .19, -.030)):
                for e in (-1, 1):
                    g = t + e * h * (1 if q > 0.05 else 5)
                    V.append((x + dx, y + q * np.sin(g), z + q * np.cos(g)))
            F = [(0, 1, 3), (0, 3, 2), (2, 3, 5), (2, 5, 4)]
            P = np.array(V)
            if np.cross(P[3] - P[0], P[1] - P[0])[0] < 0:
                F = [f[::-1] for f in F]
            m.mirrored(V, F, RIM, 8, hub)
    else:
        C = ring(x - 0.03, rim * .6) + [(x - 0.03, y, z)]
        m.mirrored(C, [(i, (i + 1) % n, n) for i in range(n)], RIM, 7, hub)


def mirrors(m, x, y, z, size, level):
    if level > 1:
        return
    a, b, c = size
    box(m, (x, y, z - c / 2), (x + a, y + b, z + c / 2), PAINT, 9, True)
    box(m, (x - 0.06, y - 0.01, z - c / 3), (x + 0.02, y + 0.03, z + c / 4), BLACK, 9, True)


def dress(m, c, skin, level):
    """What is on the skin: lamps, grille, plates, gaps of the doors, handles, mirrors, wheels, dark wheel houses."""
    fine = level == 0
    n = [(5, 2), (4, 1), (3, 1)][level]
    lift = [.006, .014, .03][level]                            # a coarse skin has corners that would come through
    for q in c.head:
        patch(m, skin, q, 2, -1, HEAD, n, lift)
    if level < 2:
        if c.grille:
            patch(m, skin, c.grille, 2, -1, BLACK, (6, 3) if fine else (4, 1), lift, both=False)
        for q in c.vents:
            patch(m, skin, q, 2, -1, BLACK, (6, 2) if fine else (4, 1), lift, both=False)
        y = c.plate[0]
        patch(m, skin, [(-.26, y), (.26, y), (.26, y + .11), (-.26, y + .11)], 2, -1, PLATE, (4, 1), lift + .008, False)
        y = c.plate[1]
        patch(m, skin, [(-.26, y), (.26, y), (.26, y + .11), (-.26, y + .11)], 2, 1, PLATE, (4, 1), lift + .008, False)
        for q in c.lights_side:                                # the lamps go round the corner
            patch(m, skin, q[0], 0, 1, q[1], (3, 2) if fine else (3, 1), lift)
    for q in c.tail:
        patch(m, skin, q, 2, 1, TAIL, n, lift)
    for q in c.blink:                                          # quads at the front, then at the back
        patch(m, skin, q[0], 2, q[1], RIGHT, (2, 1), lift + .003)
    if level < 2 and c.rear_black:
        patch(m, skin, c.rear_black, 2, 1, BLACK, (6, 2) if fine else (4, 1), lift, both=False)
    if fine:
        for line in c.gaps:                                    # (z, y) points
            for (z0, y0), (z1, y1) in zip(line, line[1:]):
                d = np.array([z1 - z0, y1 - y0])
                h = np.array([-d[1], d[0]]) / max(np.hypot(*d), 1e-6) * 0.0035
                k = max(1, int(np.hypot(*d) / 0.08))
                quad = [(y0 - h[1], z0 - h[0]), (y1 - h[1], z1 - h[0]), (y1 + h[1], z1 + h[0]), (y0 + h[1], z0 + h[0])]
                patch(m, skin, quad, 0, 1, GAP, (k, 1), .003)
        for z, y in c.handles:
            patch(m, skin, [(y, z - .085), (y, z + .085), (y + .022, z + .085), (y + .022, z - .085)], 0, 1, METAL if c.bright else PAINT, (2, 1), .018)
    if c.mirror:
        mirrors(m, *c.mirror, level)
    for h in c.axles:
        wheel(m, c.track, c.hub, h, c.hub, c.tyre, level)
        if level < 2:
            # the wheel house: a dark arch over the wheel
            a = np.linspace(0, np.pi, 9 if fine else 5)
            r = c.arch + 0.004
            x0, x1 = 0.35, float(c.width(h)) - 0.035
            V = [(x, c.hub + r * np.sin(t), h + r * np.cos(t)) for x in (x0, x1) for t in a]
            k = len(a)
            F = []
            for i in range(k - 1):
                F += [(i, k + i, k + i + 1), (i, k + i + 1, i + 1)]
            P = np.array(V)
            if np.cross(P[F[0][2]] - P[F[0][0]], P[F[0][1]] - P[F[0][0]]) @ (np.array([0, c.hub, h]) - P[F[0][0]] * [0, 1, 1]) < 0:
                F = [f[::-1] for f in F]
            m.mirrored(V, F, UNDER, 10)
            W = [(x0, c.hub + r * np.sin(t), h + r * np.cos(t)) for t in a] + [(x0, c.hub, h)]
            G = [(i, k, i + 1) for i in range(k - 1)]
            P = np.array(W)
            if np.cross(P[G[0][2]] - P[G[0][0]], P[G[0][1]] - P[G[0][0]])[0] < 0:
                G = [f[::-1] for f in G]
            m.mirrored(W, G, UNDER, 10)


def base(long, wide, high, **k):
    """A car's numbers with the usual ones for what is not given."""
    z0, z1 = -long / 2, long / 2
    c = dict(z0=z0, z1=z1, wide=wide, hub=.315, arch=.36, tyre=.20, track=wide / 2 - 0.02, axles=(z0 + .82, z1 - .74), flare=.012, waist=.012, waist_y=(.42, .86),
             bow0=.13, bow1=.07, lean0=.10, lean1=.06, nose_y=.52, cladding=False, vents=[], lights_side=[], blink=[], rear_black=None, bright=False,
             handles=[], gaps=[], mirror=None, plate=(.36, .62), roof_w=wide / 2 - .24, cab_high=.55, grille=None, floor=curve((z0, .24), (z0 + .5, .19), (z1 - .5, .20), (z1, .27)))
    c.update(k)
    return Car(**c)


def gaps(c0, c1, b, belt, low=.27):
    """The outline of the front door c0..b and of the rear door b..c1."""
    return [[(c0, belt), (c0 + .02, .5), (c0 + .05, low)], [(b, belt), (b, low)], [(c0 + .05, low), (c1 - .16, low)], [(c1, belt), (c1 - .02, .72), (c1 - .16, .5), (c1 - .16, low)]]


def city():
    L, W = 3.60, 1.64
    a, b = -L / 2, L / 2
    return base(L, W, 1.52, axles=(a + .62, b - .52), hub=.29, arch=.335, tyre=.175,
                width=curve((a, .60), (a + .12, .70), (a + .45, .795), (-.4, .82), (.9, .82), (b - .25, .78), (b, .69)),
                shoulder=curve((a, .60), (a + .3, .70), (-.6, .80), (.8, .86), (b, .84)),
                belt=curve((a, .66), (a + .3, .80), (-.75, .93), (.4, .98), (1.2, 1.05), (b, 1.02)),
                top=curve((a, .70), (a + .10, .80), (a + .45, .92), (-.92, 1.00), (-.28, 1.42), (.2, 1.52), (.9, 1.50), (1.42, 1.42), (1.70, 1.05), (b, .98)),
                cowl=-.90, roof0=-.26, roof1=1.44, tail_glass=1.69, windows=((-.72, .30), (.37, 1.02)), roof_w=.565, cab_high=.53,
                head=[[(.40, .62), (.66, .64), (.66, .78), (.44, .73)]], lights_side=[([(.655, a + .16), (.67, a + .36), (.77, a + .33), (.76, a + .17)], HEAD)],
                tail=[[(.50, .78), (.68, .78), (.68, .98), (.54, .98)]], blink=[([(.50, .56), (.64, .57), (.64, .60), (.50, .60)], -1), ([(.50, .72), (.68, .72), (.68, .77), (.50, .77)], 1)],
                grille=[(-.44, .33), (.44, .33), (.52, .50), (-.52, .50)], vents=[[(-.30, .60), (.30, .60), (.30, .64), (-.30, .64)]], plate=(.40, .50),
                gaps=[[(-.78, .92), (-.76, .5), (-.70, .28)], [(.335, .97), (.335, .28)], [(-.70, .28), (.335, .28)]], handles=[(.20, .80)], mirror=(.76, .92, -.60, (.16, .11, .11)))


def hatch():
    L, W = 4.25, 1.79
    a, b = -L / 2, L / 2
    return base(L, W, 1.46, axles=(a + .83, b - .78),
                width=curve((a, .64), (a + .10, .74), (a + .40, .85), (-.6, .885), (1.0, .89), (b - .30, .84), (b, .74)),
                shoulder=curve((a, .58), (a + .3, .68), (-.8, .80), (1.0, .87), (b, .86)),
                belt=curve((a, .64), (a + .3, .77), (-.95, .92), (.4, .965), (1.35, 1.03), (b, 1.00)),
                top=curve((a, .67), (a + .08, .76), (a + .45, .87), (-1.08, .965), (-.24, 1.38), (.25, 1.46), (.95, 1.44), (1.55, 1.35), (1.98, 1.03), (b, .97)),
                cowl=-1.06, roof0=-.22, roof1=1.58, tail_glass=1.97, windows=((-.84, .28), (.35, 1.06), (1.11, 1.42)), roof_w=.60, cab_high=.49,
                head=[[(.46, .60), (.74, .63), (.74, .73), (.42, .69)]], lights_side=[([(.62, a + .15), (.64, a + .42), (.735, a + .36), (.725, a + .15)], HEAD), ([(.80, b - .36), (.80, b - .10), (.93, b - .10), (.92, b - .28)], TAIL)],
                tail=[[(.46, .80), (.74, .80), (.74, .93), (.50, .93)]], blink=[([(.50, .555), (.72, .575), (.72, .60), (.50, .59)], -1), ([(.47, .755), (.74, .755), (.74, .795), (.47, .795)], 1)],
                grille=[(-.54, .29), (.54, .29), (.62, .47), (-.62, .47)], vents=[[(-.40, .60), (.40, .60), (.40, .655), (-.40, .655)]], plate=(.37, .62), rear_black=[(-.55, .29), (.55, .29), (.60, .40), (-.60, .40)],
                gaps=gaps(-.93, 1.28, .315, .94), handles=[(.18, .81), (1.02, .84)], mirror=(.82, .91, -.70, (.19, .12, .12)))


def estate():
    L, W = 4.72, 1.83
    a, b = -L / 2, L / 2
    return base(L, W, 1.48, axles=(a + .90, b - 1.00), hub=.325, arch=.37,
                width=curve((a, .64), (a + .10, .75), (a + .42, .87), (-.7, .905), (1.2, .905), (b - .30, .87), (b, .79)),
                shoulder=curve((a, .57), (a + .3, .67), (-.9, .79), (1.2, .86), (b, .87)),
                belt=curve((a, .63), (a + .3, .76), (-1.05, .91), (.4, .955), (1.7, 1.00), (b, .99)),
                top=curve((a, .66), (a + .08, .75), (a + .50, .86), (-1.22, .955), (-.36, 1.38), (.15, 1.475), (1.0, 1.475), (1.92, 1.41), (2.24, 1.03), (b, .97)),
                cowl=-1.20, roof0=-.34, roof1=1.94, tail_glass=2.23, windows=((-.98, .16), (.23, .98), (1.05, 1.80)), roof_w=.62, cab_high=.50,
                head=[[(.44, .61), (.76, .64), (.76, .725), (.42, .68)]], lights_side=[([(.62, a + .15), (.64, a + .46), (.72, a + .40), (.715, a + .15)], HEAD), ([(.80, b - .34), (.80, b - .08), (.93, b - .08), (.92, b - .28)], TAIL)],
                tail=[[(.42, .80), (.78, .80), (.78, .92), (.50, .92)]], blink=[([(.50, .56), (.74, .585), (.74, .608), (.50, .595)], -1), ([(.44, .755), (.78, .755), (.78, .795), (.44, .795)], 1)],
                grille=[(-.40, .42), (.40, .42), (.46, .67), (-.46, .67)], vents=[[(-.66, .28), (.66, .28), (.66, .37), (-.66, .37)]], plate=(.40, .62), rear_black=[(-.6, .30), (.6, .30), (.62, .38), (-.62, .38)],
                gaps=gaps(-1.06, 1.25, .195, .93), handles=[(.06, .81), (.92, .83)], mirror=(.84, .90, -.82, (.19, .12, .12)), bright=True)


def saloon():
    L, W = 4.70, 1.82
    a, b = -L / 2, L / 2
    return base(L, W, 1.43, axles=(a + .87, b - 1.02), hub=.325, arch=.37,
                width=curve((a, .64), (a + .10, .75), (a + .42, .865), (-.7, .90), (1.2, .90), (b - .35, .85), (b, .76)),
                shoulder=curve((a, .57), (a + .3, .67), (-.9, .79), (1.2, .87), (b, .87)),
                belt=curve((a, .63), (a + .3, .76), (-1.0, .90), (.4, .945), (1.5, 1.00), (b, .985)),
                top=curve((a, .66), (a + .08, .75), (a + .50, .85), (-1.18, .945), (-.32, 1.34), (.20, 1.43), (.75, 1.42), (1.10, 1.35), (1.72, 1.07), (2.15, 1.045), (b, .97)),
                cowl=-1.16, roof0=-.30, roof1=1.06, tail_glass=1.72, windows=((-.94, .18), (.25, 1.00), (1.05, 1.34)), roof_w=.60, cab_high=.46,
                head=[[(.42, .60), (.75, .635), (.75, .71), (.42, .665)]], lights_side=[([(.62, a + .15), (.64, a + .45), (.71, a + .40), (.705, a + .15)], HEAD), ([(.82, b - .34), (.82, b - .10), (.93, b - .10), (.93, b - .26)], TAIL)],
                tail=[[(.40, .82), (.75, .82), (.75, .93), (.44, .93)]], blink=[([(.50, .55), (.73, .58), (.73, .60), (.50, .585)], -1), ([(.42, .775), (.75, .775), (.75, .815), (.42, .815)], 1)],
                grille=[(-.36, .44), (.36, .44), (.42, .66), (-.42, .66)], vents=[[(-.66, .28), (.66, .28), (.66, .38), (-.66, .38)]], plate=(.39, .60), rear_black=[(-.6, .29), (.6, .29), (.62, .37), (-.62, .37)],
                gaps=gaps(-1.03, 1.24, .215, .92), handles=[(.08, .80), (.93, .83)], mirror=(.83, .89, -.79, (.19, .12, .12)), bright=True)


def suv():
    L, W = 4.48, 1.86
    a, b = -L / 2, L / 2
    return base(L, W, 1.66, axles=(a + .88, b - .87), hub=.355, arch=.41, tyre=.225, cladding=True, flare=.022, waist_y=(.52, .98), nose_y=.62,
                width=curve((a, .66), (a + .10, .77), (a + .40, .885), (-.6, .915), (1.1, .915), (b - .30, .87), (b, .79)),
                shoulder=curve((a, .70), (a + .3, .82), (-.8, .94), (1.0, 1.01), (b, 1.00)),
                belt=curve((a, .77), (a + .3, .92), (-1.0, 1.06), (.4, 1.10), (1.45, 1.16), (b, 1.13)),
                top=curve((a, .80), (a + .07, .92), (a + .45, 1.03), (-1.10, 1.105), (-.34, 1.55), (.15, 1.655), (1.0, 1.64), (1.68, 1.55), (2.09, 1.17), (b, 1.11)),
                floor=curve((a, .31), (a + .5, .26), (b - .5, .27), (b, .36)),
                cowl=-1.08, roof0=-.32, roof1=1.70, tail_glass=2.08, windows=((-.88, .24), (.31, 1.04), (1.10, 1.52)), roof_w=.635, cab_high=.53,
                head=[[(.46, .74), (.78, .78), (.78, .87), (.44, .83)]], lights_side=[([(.77, a + .15), (.79, a + .42), (.875, a + .36), (.865, a + .15)], HEAD), ([(.94, b - .34), (.94, b - .10), (1.06, b - .10), (1.05, b - .27)], TAIL)],
                tail=[[(.46, .94), (.78, .94), (.78, 1.06), (.52, 1.06)]], blink=[([(.54, .68), (.76, .70), (.76, .73), (.54, .715)], -1), ([(.48, .895), (.78, .895), (.78, .935), (.48, .935)], 1)],
                grille=[(-.44, .52), (.44, .52), (.44, .80), (-.44, .80)], vents=[[(-.70, .34), (.70, .34), (.66, .45), (-.66, .45)]], plate=(.46, .74), rear_black=[(-.74, .38), (.74, .38), (.74, .54), (-.74, .54)],
                gaps=gaps(-.97, 1.28, .275, 1.07, .40), handles=[(.13, .95), (.99, .98)], mirror=(.85, 1.05, -.72, (.20, .15, .13)))


def van():
    L, W = 5.40, 1.98
    a, b = -L / 2, L / 2
    return base(L, W, 2.30, axles=(a + .92, b - 1.05), hub=.345, arch=.40, tyre=.225, nose_y=.60, bow0=.12, bow1=.02, lean0=.10, lean1=.01, waist=.008, flare=.010,
                width=curve((a, .72), (a + .10, .83), (a + .45, .95), (-1.2, .985), (b - .2, .985), (b, .96)),
                shoulder=curve((a, .72), (a + .4, .92), (-1.5, 1.05), (b, 1.05)),
                belt=curve((a, .80), (a + .4, 1.04), (-1.75, 1.18), (b, 1.20)),
                top=curve((a, .84), (a + .10, .98), (a + .55, 1.13), (-2.00, 1.22), (-1.12, 2.10), (-.6, 2.28), (.2, 2.30), (b - .05, 2.26), (b, 2.22)),
                floor=curve((a, .28), (a + .5, .24), (b, .32)),
                cowl=-1.98, roof0=-1.12, roof1=b, tail_glass=b, windows=((-1.62, -.72),), roof_w=.80, cab_high=1.06,
                head=[[(.52, .78), (.84, .82), (.84, .99), (.60, .94)]], lights_side=[([(.80, a + .20), (.84, a + .44), (1.0, a + .44), (.97, a + .22)], HEAD)],
                tail=[[(.82, .92), (.93, .92), (.93, 1.30), (.82, 1.30)]], blink=[([(.56, .73), (.82, .75), (.82, .78), (.56, .76)], -1), ([(.82, 1.31), (.93, 1.31), (.93, 1.42), (.82, 1.42)], 1)],
                grille=[(-.50, .62), (.50, .62), (.50, .80), (-.50, .80)], vents=[[(-.72, .34), (.72, .34), (.70, .48), (-.70, .48)]], plate=(.50, .60),
                gaps=[[(-1.72, 1.12), (-1.72, .75), (-1.52, .60), (-1.45, .34)], [(-.66, 2.05), (-.66, .34)], [(-1.45, .34), (-.66, .34)], [(.50, 2.10), (.50, .34)], [(-.66, 2.10), (.50, 2.10)]], handles=[(-.80, 1.02), (-.52, 1.02)],
                mirror=(.93, 1.18, -1.50, (.22, .30, .10)))


def make_car(c, level, extra=None):
    m = Mesh()
    skin = body(m, c, level)
    dress(m, c, skin, level)
    if extra:
        extra(m, c, level)
    return m


def van_back(m, c, level):
    if level < 2:
        for x in (-.005, .0):
            box(m, (-.004, .5, c.z1 - .01), (.004, 2.15, c.z1 + .004), GAP, 12)
            break


def lorry(level):
    """A cab over the engine and a box on a frame."""
    m = Mesh()
    L, W = 8.60, 2.45
    a, b = -L / 2, L / 2
    w = W / 2
    # cab
    n = [7, 3, 2][level]
    prof = [(a + .10, .45), (a + .02, .75), (a, 1.15), (a + .03, 1.45), (a + .10, 1.62), (a + .30, 2.42), (a + .42, 2.62), (a + .62, 2.72), (a + 1.75, 2.74), (a + 1.80, .55)]
    if level == 2:
        prof = [prof[i] for i in (0, 2, 4, 5, 7, 8, 9)]
    glass = 4 if level < 2 else 2
    V, F, part = [], [], []
    xs = [0, .6, .88, .97, 1.0] if level == 0 else ([0, .85, 1.0] if level == 1 else [0, 1.0])
    for z, y in prof:
        for t in xs:
            r = np.clip((a + .9 - z) / .9, 0, 1)
            V.append((t * (w - .06 - .05 * np.clip((y - 1.6) / 1.1, 0, 1)), y - .03 * t ** 6, z + r * .16 * t ** 5))
    G, cell = grid_faces(len(prof), len(xs))
    for i, j in cell:
        lo = prof[i][1]
        part.append(GLASS if i == glass and j < len(xs) - 2 + (level == 2) else (BLACK if lo < .7 and i == 0 else PAINT))
    G = orient(V, G, (0, 1.5, a + 1.0))
    m.mirrored(V, G, part, 1)
    side = [np.array(V[i * len(xs) + len(xs) - 1]) for i in range(len(prof))]
    c = np.array([w - .06, 1.5, a + 1.0])
    S = np.array(side + [c])
    T = [(i, i + 1, len(side)) for i in range(len(side) - 1)] + [(len(side) - 1, 0, len(side))]
    m.mirrored(S, orient(S, T, (0, 1.5, a + 1.0)), PAINT, 2)
    skin = Skin(m)
    y0 = 1.62
    if level < 2:
        patch(m, skin, [(y0, a + .42), (y0, a + 1.42), (2.42, a + 1.42), (2.42, a + .56)], 0, 1, GLASS, (2, 2))
        patch(m, skin, [(-.86, .95), (.86, .95), (.80, 1.32), (-.80, 1.32)], 2, -1, BLACK, (4, 2), both=False)
        patch(m, skin, [(-.26, .56), (.26, .56), (.26, .67), (-.26, .67)], 2, -1, PLATE, (2, 1), .012, False)
        if level == 0:
            for z in (a + .30, a + 1.50):
                patch(m, skin, [(.75, z - .004), (.75, z + .004), (2.5, z + .004), (2.5, z - .004)], 0, 1, GAP, (1, 5), .003)
        box(m, (w - .02, 1.55, a + .18), (w + .20, 2.25, a + .30), BLACK, 9, True)
    patch(m, skin, [(.66, .66), (1.02, .66), (1.02, .86), (.70, .86)], 2, -1, HEAD, (2, 1), .02)
    patch(m, skin, [(1.03, .66), (1.10, .66), (1.10, .86), (1.03, .86)], 2, -1, RIGHT, (1, 1), .02)
    # box and frame
    box(m, (-w, 1.02, a + 1.95), (w, 3.40, b), BOX, 11)
    if level < 2:
        for e in ((-w - .004, 1.02), (-w - .004, 3.32)):
            box(m, (-w - .008, e[1], a + 1.94), (w + .008, e[1] + .09, b + .008), METAL, 13)
        box(m, (-.42, .62, a + .9), (.42, 1.02, b - .1), UNDER, 14)
        box(m, (w - .16, .48, a + 3.1), (w - .04, .92, b - 2.6), BLACK, 14, True)
        box(m, (-1.05, .50, b - .14), (1.05, .64, b - .02), BLACK, 14)
        box(m, (-.004, 1.1, b), (.004, 3.3, b + .006), GAP, 15)
        box(m, (-.26, .66, b - .06), (.26, .77, b - .015), PLATE, 15)
    box(m, (.72, .72, b - .10), (1.08, .86, b + .004), TAIL, 15, True)
    box(m, (1.08, .72, b - .10), (1.19, .86, b + .004), RIGHT, 15, True)
    for z in (a + 1.15, b - 1.75):
        wheel(m, w - .04, .50, z, .50, .30, level)
    return m


def orient(V, F, inside):
    """Faces turned so that they are clockwise seen from outside."""
    V, inside = np.array(V, float), np.array(inside, float)
    out = []
    for t in F:
        n = np.cross(V[t[2]] - V[t[0]], V[t[1]] - V[t[0]])
        out.append(t if n @ (V[list(t)].mean(0) - inside) >= 0 else t[::-1])
    return out


def bus(level):
    m = Mesh()
    L, W = 11.80, 2.55
    a, b = -L / 2, L / 2
    w = W / 2
    ys = [.34, .60, 1.18, 1.24, 2.52, 2.62, 2.86, 3.02, 3.10]
    inx = [0.03, 0, 0, .004, .03, .035, .07, .16, .45]
    zs = [a, a + .10, a + .35] + list(np.linspace(a + .9, b - .5, [12, 7, 3][level])) + [b - .12, b]
    V, part = [], []
    for z in zs:
        f = np.clip((a + .35 - z) / .35, 0, 1)
        r = np.clip((z - b + .12) / .12, 0, 1)
        for y, i in zip(ys, inx):
            V.append((w - i - .22 * f ** 2 - .10 * r ** 2, y, z + f * .10 * np.clip((y - 1.2) / 1.6, 0, 1)))
        V.append((0, 3.12, z + f * .10))
    nv = len(ys) + 1
    F, cell = grid_faces(len(zs), nv)
    for i, j in cell:
        z = (zs[i] + zs[i + 1]) / 2
        part.append(BLACK if j == 0 else GLASS if j == 3 and a + .2 < z < b - .4 else PAINT)
    m.mirrored(V, orient(V, F, (0, 1.7, 0)), part, 1)
    for e in (0, len(zs) - 1):
        ring = V[e * nv:(e + 1) * nv]
        C = ring + [(0, y, ring[0][2]) for y in ys]
        G = []
        P = []
        k = len(ys)
        for j in range(k - 1):
            G += [(j, j + 1, nv + j + 1), (j, nv + j + 1, nv + j)]
            P += [BLACK if j == 0 else GLASS if j in ((2, 3) if e == 0 else (3,)) else (BLACK if j == 4 and e == 0 else PAINT)] * 2
        C = [(x, y, z if q < nv else ring[min(q - nv, k - 1)][2]) for q, (x, y, z) in enumerate(C)]
        m.mirrored(C, orient(C, G, (0, 1.7, 0)), P, 2)
        m.mirrored([ring[k - 1], ring[k], C[nv + k - 1]], orient([ring[k - 1], ring[k], C[nv + k - 1]], [(0, 1, 2)], (0, 1.7, 0)), PAINT, 2)
    skin = Skin(m)
    patch(m, skin, [(.62, .66), (1.0, .66), (1.0, .86), (.66, .86)], 2, -1, HEAD, (2, 1), .02)
    patch(m, skin, [(1.01, .66), (1.05, .66), (1.05, .86), (1.01, .86)], 2, -1, RIGHT, (1, 1), .02)
    patch(m, skin, [(.98, .80), (1.13, .80), (1.13, 1.12), (.98, 1.12)], 2, 1, TAIL, (1, 1), .02)
    patch(m, skin, [(.98, 1.14), (1.13, 1.14), (1.13, 1.28), (.98, 1.28)], 2, 1, RIGHT, (1, 1), .02)
    if level < 2:
        patch(m, skin, [(-.26, .44), (.26, .44), (.26, .55), (-.26, .55)], 2, -1, PLATE, (2, 1), .012, False)
        patch(m, skin, [(-.26, .70), (.26, .70), (.26, .81), (-.26, .81)], 2, 1, PLATE, (2, 1), .012, False)
        for z in np.linspace(a + 2.6, b - 1.2, 6):              # posts between the panes
            patch(m, skin, [(1.24, z - .035), (1.24, z + .035), (2.52, z + .035), (2.52, z - .035)], 0, 1, BLACK, (1, 1), .006)
        for z in (a + 1.05, a + 6.1):                            # doors, on the right
            V = [(w + .008, y, q) for q in (z - .62, z + .62) for y in (.42, 2.56)]
            m.add(V, orient(V, [(0, 1, 3), (0, 3, 2)], (0, 1.5, z)), GLASS, 16)
            for q in (z - .64, z - .02, z + .60):
                V = [(w + .014, y, k) for k in (q, q + .05) for y in (.42, 2.56)]
                m.add(V, orient(V, [(0, 1, 3), (0, 3, 2)], (0, 1.5, q)), BLACK, 16)
        box(m, (w + .02, 1.9, a + .05), (w + .24, 2.45, a + .16), BLACK, 9, True)
        box(m, (-.8, 3.10, -1.6), (.8, 3.30, 1.4), PAINT, 17)
    for z in (a + 2.65, b - 3.25):
        # a dark house, for the skin has no arch cut out
        for s in (1,):
            t = np.linspace(0, np.pi, 9)
            C = [(w + .003, .34 + .62 * np.sin(q) * .95, z + .60 * np.cos(q)) for q in t] + [(w + .003, .34, z)]
            m.mirrored(C, orient(C, [(i, i + 1, 9) for i in range(8)], (0, .5, z)), UNDER, 18)
        wheel(m, w + .012, .48, z, .48, .30, level)
    return m


KINDS = [("city", lambda q: make_car(city(), q)), ("hatch", lambda q: make_car(hatch(), q)), ("estate", lambda q: make_car(estate(), q)),
         ("saloon", lambda q: make_car(saloon(), q)), ("suv", lambda q: make_car(suv(), q)), ("van", lambda q: make_car(van(), q, van_back)), ("lorry", lorry), ("bus", bus),
         ("police_estate", None), ("police_suv", None), ("coach", None)]           # None: only from Blender


def from_blender(path):
    """The surfaces of each level: [[(points, indices), ...], ...]."""
    with open(path, "rb") as f:
        raw = f.read()
    n = struct.unpack("<I", raw[12:16])[0]
    g = json.loads(raw[20:20 + n])
    data = raw[28 + n:]

    def read(i):
        a = g["accessors"][i]
        v = g["bufferViews"][a["bufferView"]]
        wide = {"SCALAR": 1, "VEC2": 2, "VEC3": 3}[a["type"]]
        kind = {5126: "<f4", 5123: "<u2", 5125: "<u4", 5121: "u1"}[a["componentType"]]
        assert "byteStride" not in v or v["byteStride"] == wide * np.dtype(kind).itemsize
        return np.frombuffer(data, kind, a["count"] * wide, v.get("byteOffset", 0) + a.get("byteOffset", 0)).reshape(-1, wide)

    out = []
    for level in range(3):
        solid, glass = ([], []), ([], [])
        for node in g["nodes"]:
            if not node["name"].endswith("_%d" % level):
                continue
            assert not node.get("rotation") and not node.get("scale"), node["name"] + " is turned or scaled"
            at = np.array(node.get("translation", (0, 0, 0)))
            for p in g["meshes"][node["mesh"]]["primitives"]:
                part = NAMES[g["materials"][p["material"]]["name"]]
                V = read(p["attributes"]["POSITION"]) + at
                P = np.zeros((len(V), 10), "<f4")
                P[:, :3], P[:, 3:6], P[:, 6] = V, read(p["attributes"]["NORMAL"]), part
                if node["name"].startswith("wheel"):
                    P[:, 8:10] = at[1:]
                elif part == PLATE:
                    uv = read(p["attributes"]["TEXCOORD_0"])
                    P[:, 8], P[:, 9] = -1 - uv[:, 0], uv[:, 1] + 2 * (V[:, 2] > 0)
                to = glass if part == GLASS and level == 0 else solid
                if to is glass:
                    P[:, 6] = SEEN_THROUGH
                to[1].append(read(p["indices"]).reshape(-1, 3)[:, ::-1].astype("<i4") + sum(len(q) for q in to[0]))   # Godot: clockwise from outside
                to[0].append(P)
        out.append([(np.concatenate(q[0]), np.concatenate(q[1]).ravel()) for q in (solid, glass) if q[0]])
    return out


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "..", "..", "game", "traffic", "models.bin")
    b = bytearray(struct.pack("<4si", b"TMD2", len(KINDS)))
    for name, make in KINDS:
        say, box = [], []
        glb = os.path.join(here, name + ".glb")
        for surfaces in from_blender(glb) if os.path.exists(glb) else [[make(level).done()] for level in range(3)]:
            b += struct.pack("<i", len(surfaces))
            for V, I in surfaces:
                b += struct.pack("<ii", len(V), len(I)) + V[:, :3].tobytes() + V[:, 3:6].tobytes() + V[:, 6:8].tobytes() + V[:, 8:10].tobytes() + I.tobytes()
                box += [V[:, :3].min(0), V[:, :3].max(0)]
            say.append(sum(len(I) for V, I in surfaces) // 3)
        print(name, say, "triangles; box", np.min(box, 0).round(2), np.max(box, 0).round(2))
    with open(out, "wb") as f:
        f.write(b)
    print(out, round(len(b) / 1e6, 2), "MB")


if __name__ == "__main__":
    main()
