"""Light vehicles for the traffic from the same tools as the player's cars (../carlib.py, ../kit.py): one skin from curves, cut into
paint, glass, lamps and trim, thinned to three levels of detail. No maker's shape, no brand, no texture.

Axes as in Godot: x right, y up, -z forwards. The traffic's shader colours everything by the material's name.
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import carlib as c  # noqa: E402
import kit  # noqa: E402
import thin  # noqa: E402
from carlib import Mesh, ball, box, rod, rot, smax, smin, smooth, unit  # noqa: E402
from shape import Shape  # noqa: E402

LEVELS = 3
# what a piece of the skin is made of, by level
MADE = {
    "body": ("paint",) * 3, "under": ("under",) * 3, "trim": ("black", "black", "black"), "seal": ("black", "black", "glass"), "pillar": ("black", "black", "glass"),
    "glass": ("glass",) * 3, "frit": ("black", "black", "glass"), "head": (None, "black", "head"), "core": (None, "head", "head"), "blink_f": (None, "blink_right", "head"),
    "tail": ("tail",) * 3, "blink_r": ("blink_right",) * 3, "ring": ("gap", "black", "tail"), "grille": (None, "black", "black"), "duct": (None, "black", "paint"),
    "panel": ("black", "black", "paint"), "display": ("display",) * 3,
}


class Vehicle(Shape):
    """A shape with what is cut into it. `cuts`: (label, field, among) in their order."""
    name = ""
    h = .022                    # fineness of the first mesh
    cabin = (None, None)        # z where the inside begins and ends
    truck = False
    lining, low = 420, .36      # triangles of the metal's inner side, and where it begins
    tyre = .205                 # width
    track = .77                 # middle of the wheel
    spokes = 5
    budget = (1880, 950, 280)   # triangles of the half skin
    cuts = ()
    seams = ()                  # ("side" | "top" | "rear", [(z, y) | (x, z) | (x, y) ...])
    handles = ()                # (z, y)
    mirror = None               # (middle, half size, root)
    plates = ((0, .40), (0, .70))
    grille_bars = None          # (heights, half width)
    lamps = ()                  # projectors (x, y, radius), at the nose
    strips = ()                 # light strips: (material, [(x, y)...], width)
    seat = (.36, .47, .38)      # x, y and z of the cushion's back edge
    dash = (.90, -.50)          # height, z of the face
    bench = 1.10                # z of the rear seat's back edge, or None
    wheel_at = (-.36, .86, -.22)

    def inside(self, m, k):
        inside(m, self, k)

    def more(self, m, k, level):
        """What only this vehicle has."""


class Skin(kit.Skin):
    """Finds points on longer and wider bodies too."""

    def _from(self, a, b, axis, end, sink):
        a, b = np.broadcast_arrays(np.asarray(a, float), np.asarray(b, float))
        O = np.insert(np.stack([a.ravel(), b.ravel()], 1), axis, (self.f.hi if end > 0 else self.f.lo)[axis] + end * .05, axis=1)
        D = np.zeros(3)
        D[axis] = -end
        return self._sunk(c.march(self.f, O, D), sink)

    def on_front(self, x, y, sink=0.0):
        return self._from(x, y, 2, -1, sink)

    def on_rear(self, x, y, sink=0.0):
        return self._from(x, y, 2, 1, sink)

    def on_side(self, z, y, sink=0.0):
        return self._from(y, z, 0, 1, sink)

    def on_top(self, x, z, sink=0.0):
        return self._from(x, z, 1, 1, sink)


def skin(v):
    """The half skin with all its labels."""
    k = Skin(v, v.h)
    for q, _, soft, _ in v.creases:                 # the mesh follows the creases
        for d in (-soft, 0, soft):
            k.crease(lambda P: P[:, 1] - q(P[:, 2]) - d)
    k.s.cut("under", lambda P: P[:, 1] - v.floor(P[:, 2]) - .012, "body")
    k.arches()
    for label, field, among in v.cuts:
        k.s.cut(label, field, among)
    return k


def cut_skin(k, level):
    """The skin for one level: material -> (points, triangles) that share their lines."""
    s = k.s
    labels = sorted(set(s.L) - {"void"})
    keep = s.L != "void"
    kind = {n: MADE.get(n.split(".")[0], ("paint",) * 3)[level] or "." + ("lamp" if n.split(".")[0] in ("head", "core", "blink_f") else n) for n in labels}
    names = sorted(set(kind.values()))
    num = {n: names.index(kind[n]) for n in labels}
    T = s.T[keep]
    L = np.array([num[n] for n in s.L[keep]])
    for _ in range(4):                              # crumbs that hang on one point only
        e = np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1)
        _, back, cnt = np.unique(e, axis=0, return_inverse=True, return_counts=True)
        free = (cnt[back.ravel()] == 1).reshape(3, -1).sum(0) > 1
        if not free.any():
            break
        T, L = T[~free], L[~free]
    u, inv = np.unique(T, return_inverse=True)
    shape = {i: {"under": .02, "black": .5}.get(n, 1.0) for i, n in enumerate(names)}
    if "paint" in names:
        shape[names.index("paint")] = 12.0          # the large smooth faces show every wave
    P, T, N, L = thin.thin(s.P[u], inv.reshape(-1, 3), unit(c.gradient(k.f, s.P[u])), L, k.f.budget[level], shape)
    T = thin.turn_edges(P, T, N, L, lambda Q: unit(c.gradient(k.f, Q)))
    out = {}
    for i, n in enumerate(names):
        t = T[L == i]
        if len(t):
            u, inv = np.unique(t, return_inverse=True)
            out[n] = (P[u], inv.reshape(-1, 3))
    return out


def drop(tris, P, axis, sign):
    """Points moved along an axis onto the outermost of the triangles; those that miss stay."""
    o = [i for i in range(3) if i != axis]
    a, b, d = tris[:, 0], tris[:, 1], tris[:, 2]
    e, f = (b - a)[:, o], (d - a)[:, o]
    det = e[:, 0] * f[:, 1] - e[:, 1] * f[:, 0]
    good = np.abs(det) > 1e-10
    a, b, d, e, f, det = a[good], b[good], d[good], e[good], f[good], det[good]
    P = P.copy()
    for i, p in enumerate(P):
        r = p[o] - a[:, o]
        u, v = (r[:, 0] * f[:, 1] - r[:, 1] * f[:, 0]) / det, (e[:, 0] * r[:, 1] - e[:, 1] * r[:, 0]) / det
        hit = (u >= -1e-4) & (v >= -1e-4) & (u + v <= 1.0002)
        if hit.any():
            q = a[hit, axis] + u[hit] * (b[hit, axis] - a[hit, axis]) + v[hit] * (d[hit, axis] - a[hit, axis])
            q = q[np.abs(q - p[axis]) < .05]
            if len(q):
                P[i, axis] = sign * (q * sign).max()
    return P


def seam(m, k, how, pts, w=.006, off=.004, mat="gap", step=.085, tris=None):
    """A dark line laid on the skin: the gap round a door."""
    p = np.array(pts, float)
    q = [p[0]]
    for a, b in zip(p, p[1:]):
        n = max(1, int(np.ceil(np.linalg.norm(b - a) / step)))
        q += [a + (b - a) * i / n for i in range(1, n + 1)]
    q = np.array(q)
    if how == "side":
        P = k.on_side(q[:, 0], q[:, 1])
    elif how == "rear":
        P = k.on_rear(q[:, 0], q[:, 1])
    elif how == "front":
        P = k.on_front(q[:, 0], q[:, 1])
    else:
        P = k.on_top(q[:, 0], q[:, 1])
    N = unit(c.gradient(k.f, P))
    if tris is not None:
        P = drop(tris, P, *{"side": (0, 1), "rear": (2, 1), "front": (2, -1), "top": (1, 1)}[how])
    t = unit(np.gradient(P, axis=0))
    s = unit(np.cross(N, t)) * w / 2
    n = len(P)
    i = np.arange(n - 1)
    V = np.concatenate([P + s, P - s]) + np.tile(N, (2, 1)) * off
    T = np.concatenate([np.stack([i, i + 1, i + n], 1), np.stack([i + 1, i + n + 1, i + n], 1)])
    NN = np.tile(N, (2, 1))
    m.add(mat, V, NN, c.orient(V, NN, T))


def strip(m, mat, k, pts, w, sink=.010, rear=False):
    """A light guide in a lamp: flat, three-sided."""
    q = np.array(pts, float)
    P = (k.on_rear if rear else k.on_front)(q[:, 0], q[:, 1], sink)
    n = np.array([0, 0, 1.0 if rear else -1.0])
    up = unit(np.cross(unit(np.gradient(P, axis=0)), n))
    rings = [P + up * w / 2, P + up * w / 2 + n * .006, P - up * w / 2 + n * .006, P - up * w / 2]
    norm = [up, unit(up * .3 + n), unit(-up * .3 + n), -up]
    j = np.arange(len(P) - 1)
    a = len(P)
    T = np.concatenate([np.concatenate([np.stack([j + r * a, j + 1 + r * a, j + (r + 1) * a], 1), np.stack([j + 1 + r * a, j + 1 + (r + 1) * a, j + (r + 1) * a], 1)]) for r in range(3)])
    V, N = np.concatenate(rings), np.concatenate(norm)
    m.add(mat, V, N, c.orient(V, N, T))


def bulb(m, at, r, aim=(0, 0, -1)):
    """A lens in its ring."""
    t = Mesh()
    c.lathe("metal", [(-.02, r * 1.25), (.008, r * 1.25), (.006, r)], 12, t)
    c.lathe("head", [(.001, r), (r * .30, r * .75), (r * .42, 0)], 12, t, 80)
    m.merge(t, np.array([[0, 0, -1.0], [0, 1, 0], [-1.0, 0, 0]]) if aim[2] < 0 else np.array([[0, 0, 1.0], [0, 1, 0], [1.0, 0, 0]]), at)


def plate(m, v, at, rear, level):
    """The number plate: its picture runs from 0 to 1. Swiss sizes, front 300 x 80, rear 500 x 110 mm."""
    at = np.asarray(at, float)
    w, h = (.250, .055) if rear else (.150, .040)
    n = unit(c.gradient(v, at[None]))[0]
    n[0] = 0
    n = unit(n)
    right = np.array([1.0 if rear else -1.0, 0, 0])
    up = np.cross(n, right)
    R = np.stack([right, up, n], 1)
    if level == 0:
        c.slab("black", at + n * .004, (w + .008, h + .008, .008), .003, R, m, front=False)
        quad(m, "black", at + n * .0112, right * (w + .006), up * (h + .006), n)
    P = at + n * (.0135 if level == 0 else .016) + np.array([-right * w - up * h, right * w - up * h, right * w + up * h, -right * w + up * h])
    N = np.tile(n, (4, 1))
    m.add("plate", P, N, c.orient(P, N, np.array([[0, 1, 2], [0, 2, 3]])), np.array([[0, 0], [1, 0], [1, 1], [0, 1.0]]))


def quad(m, mat, at, u, w, n):
    P = np.asarray(at, float) + np.array([-u - w, u - w, u + w, -u + w])
    N = np.tile(np.asarray(n, float), (4, 1))
    m.add(mat, P, N, c.orient(P, N, np.array([[0, 1, 2], [0, 2, 3]])))


def block(m, mat, at, half, level=1, r=.012):
    """A box: with soft edges near by, plain in the lighter levels."""
    if level == 0:
        c.slab(mat, at, half, r, None, m, 1)
        return
    x, y, z = half
    for a, u, w in (((x, 0, 0), (0, y, 0), (0, 0, z)), ((0, y, 0), (0, 0, z), (x, 0, 0)), ((0, 0, z), (x, 0, 0), (0, y, 0))):
        for s in (-1, 1):
            quad(m, mat, np.asarray(at, float) + s * np.array(a), np.array(u), np.array(w), unit(s * np.array(a, float)))


def lump(m, mat, f, lo, hi, h, want):
    """A soft thing from its field, with about `want` triangles."""
    P, T = c.nets(f, lo, hi, h, relax=2)
    g = mat(P[T].mean(1)) if callable(mat) else np.full(len(T), mat)
    names, g = np.unique(g, return_inverse=True)
    P, T, N, g = thin.thin(P, T, unit(c.gradient(f, P)), g.ravel(), want)
    for i, n in enumerate(names):
        m.add(str(n), P, N, T[g == i])


def wheels(r, w, level, spokes=5, double=True, truck=False):
    """A wheel round the x axis, its outer side at +x and that side at x = 0."""
    m = Mesh()
    n = (24, 14, 8)[level]
    rim = r * (.70 if not truck else .56)
    if level == 2:
        c.lathe("tyre", [(-w, r), (0, r)], n, m, 20)
        c.lathe("tyre", [(0, r), (0, rim * .96)], n, m, 20)
        c.lathe("rim", [(0, rim * .96), (0, 0)], n, m, 20)
        return m
    if level == 1:
        c.lathe("tyre", [(-w, r * .95), (-w * .9, r), (-w * .1, r), (0, r * .93), (-.004, rim)], n, m, 60)
        c.lathe("rim", [(-.004, rim), (-.03, rim * .92)], n, m, 60)
        c.lathe("black", [(-.03, rim * .92), (-.045, 0)], n, m, 20)
    else:
        c.lathe("tyre", [(-w, rim), (-w, r * .93), (-w * .90, r * .992), (-w * .5, r), (-w * .10, r * .992), (-w * .015, r * .94), (0, r * .86), (-.007, rim)], n, m, 60)
        c.lathe("rim", [(-.007, rim), (-.004, rim * .985), (-.012, rim * .955), (-.055, rim * .93)], n, m, 40)
        c.lathe("black", [(-.055, rim * .93), (-.085, rim * .80)], n, m, 20)
        c.lathe("metal", [(-.075, rim * .78), (-.075, rim * .30)], 16, m, 20)              # the brake's disc
        c.lathe("under", [(-.086, rim * .95), (-.086, 0)], 12, m, 20)
    x_of = (lambda q: -.030 + .022 * (q / rim) ** 2) if not truck else (lambda q: -.10 + .085 * (q / rim) ** 3)
    if truck:
        c.lathe("rim", [(x_of(rim * q), rim * q) for q in (.93, .75, .50)] + [(-.02, rim * .46), (.0, rim * .40), (.0, 0)], (18, 12)[level], m, 35)
        return m
    st = np.linspace(.16, .955, 4 if level == 0 else 2) * rim
    for s in range(spokes):
        for e in ((-1, 1) if double else (0,)):
            a = 2 * np.pi * s / spokes
            rings = []
            for q in st:
                mid = a + e * (.17 + .10 * q / rim)
                hw = (.026 if double else .045) * (1.15 - .35 * q / rim) * r / .32
                d, t = np.array([0, np.cos(mid), np.sin(mid)]), np.array([0, -np.sin(mid), np.cos(mid)])
                x = np.array([x_of(q), 0, 0])
                f = np.array([1.0, 0, 0])
                rings.append([(d * q + x - f * .030 - t * hw, -t), (d * q + x - t * hw * .72, unit(f - t * .55)), (d * q + x + t * hw * .72, unit(f + t * .55)), (d * q + x - f * .030 + t * hw, t)])
            P = np.array([[p for p, _ in g] for g in rings]).reshape(-1, 3)
            N = np.array([[p for _, p in g] for g in rings]).reshape(-1, 3)
            T = []
            for i in range(len(st) - 1):
                for j in ((0, 1, 2) if level == 0 else (1,)):
                    o = i * 4 + j
                    T += [(o, o + 1, o + 4), (o + 1, o + 5, o + 4)]
            m.add("rim", P, N, c.orient(P, N, np.array(T)))
    c.lathe("rim", [(-.045, rim * .25), (x_of(0) + .004, rim * .235), (x_of(0) + .008, rim * .12), (x_of(0) + .006, 0)] if level == 0 else [(x_of(0), rim * .24), (x_of(0), 0)], (12, 8)[level], m, 40)
    return m


def houses(m, v, level, inner=.42):
    """Dark arches over the wheels."""
    n = (9, 6, 4)[level]
    r, y0 = v.arch + .012, v.hub + v.arch_dy
    a = np.linspace(-.30, np.pi + .30, n)
    k = np.arange(n - 1)
    for z in v.axles:
        if z > v.hi[2]:
            continue
        outer = float(v.plan(z)) - .045
        pts = np.stack([np.sin(a) * r + y0, np.cos(a) * r + z], 1)
        P = np.concatenate([np.column_stack([np.full(n, x), pts]) for x in (inner, outer)])
        N = np.tile(np.stack([0 * a, -np.sin(a), -np.cos(a)], 1), (2, 1))
        T = np.concatenate([np.stack([k, k + 1, k + n], 1), np.stack([k + 1, k + n + 1, k + n], 1)])
        m.add("under", P, N, c.orient(P, N, T))
        P = np.concatenate([[[inner, y0, z]], np.column_stack([np.full(n, inner), pts])])
        N = np.tile([1.0, 0, 0], (n + 1, 1))
        m.add("under", P, N, c.orient(P, N, np.stack([0 * k, k + 1, k + 2], 1)))


def person(m, at, hands, h=.030):
    """A simple driver: `at` is the seat's back edge; skin colour is the material "driver", the clothes are dark."""
    x, y, z = at
    neck = np.array([x, y + .52, z + .10])
    head = neck + (0, .165, -.035)

    def face(P):
        q = np.column_stack([np.abs(P[:, 0] - head[0]), P[:, 1:] - head[1:]])
        s = smin(ball(q, (0, .020, .012), (.076, .098, .098)), ball(q, (0, -.050, -.022), (.056, .068, .070)), .03)     # skull and jaw
        s = smin(s, rod(q, (0, .012, -.088), (0, -.020, -.106), .009, .015), .012)                                    # nose
        s = smax(s, .020 - np.linalg.norm(q - (.032, .016, -.103), axis=1), .012)                                     # eyes lie deeper
        s = smin(s, ball(q, (.077, -.004, .012), (.012, .030, .018)), .008)                                           # ears
        return smin(s, rod(P, neck - (0, .05, -.01), head + (0, -.03, .02), .050), .02) - .007 * hair(P)

    def hair(P):
        q = np.column_stack([np.abs(P[:, 0] - head[0]), P[:, 1:] - head[1:]])
        return smooth(-.006, .006, np.minimum(q[:, 1] - .058 + .95 * np.maximum(-q[:, 2] - .03, 0) * -1 + 1.6 * np.maximum(q[:, 2] - .0, 0) + .3 * np.minimum(q[:, 2] + .03, 0), 1))
    P, T = c.nets(face, head - (.12, .26, .15), head + (.12, .16, .15), .0125, relax=2)
    dark = (hair(P[T].mean(1)) > .5).astype(int)
    P, T, N, dark = thin.thin(P, T, unit(c.gradient(face, P)), dark, 270)
    m.add("driver", P, N, T[dark == 0])
    m.add("under", P, N, T[dark == 1])
    chest, hip = neck - (0, .16, .01), np.array([x, y + .06, z - .07])

    def body(P):
        s = smin(rod(P * (.72, 1, 1), chest * (.72, 1, 1), hip * (.72, 1, 1), .115, .115), rod(P, neck - (.15, .075, 0), neck + (.15, -.075, 0), .062), .06)
        for e, hand in zip((-1, 1), hands):
            sh, hand = neck + (e * .185, -.085, 0), np.asarray(hand, float)
            el = (sh + hand) / 2 + (e * .06, -.12, .03)
            s = smin(s, smin(rod(P, sh, el, .050, .042), rod(P, el, hand, .040, .030), .02), .03)
            s = smin(s, rod(P, hip + (e * .09, -.01, -.02), (x + e * .11, y + .07, z - .52), .075, .06), .04)
        return s
    lump(m, "black", body, (x - .36, y - .10, z - .66), (x + .36, y + .62, z + .28), h, 420)
    for hand in hands:
        lump(m, "driver", lambda P: ball(P, hand, (.034, .045, .040)), np.asarray(hand) - .06, np.asarray(hand) + .06, .020, 24)


def rider(m, at, cloth, turn=0.0):
    """Somebody on a bus seat, seen from the chest up."""
    x, y, z = at
    neck = np.array([x, y + .54, z + .02])
    head = neck + (0, .155, -.03)
    R = rot(0, turn)
    lump(m, cloth, lambda P: smin(rod(P * (.74, 1, 1), (neck - (0, .17, 0)) * (.74, 1, 1), (x * .74, y + .10, z), .115, .12), rod(P, neck - (.155, .08, 0), neck + (.155, -.08, 0), .062), .06), neck - (.32, .62, .24), neck + (.32, .08, .24), .034, 90)
    at_ = lambda P: (P - head) @ R
    f = lambda P: smin(smin(ball(at_(P), (0, 0, 0), (.078, .118, .096)), rod(at_(P), (0, .01, -.085), (0, -.022, -.106), .010, .014), .014), rod(P, neck - (0, .06, 0), head, .050), .02)
    lump(m, lambda P: np.where((at_(P)[:, 1] > .055) | (at_(P)[:, 2] > .025) & (at_(P)[:, 1] > -.07), "under", "driver"), f, head - (.12, .24, .14), head + (.12, .15, .14), .016, 110)


def chair(m, at, w=.235, h=.032):
    x, y, z = at
    o = np.array([x, y, z])
    lean = rot(16, 0, 0)

    def f(P):
        q = P - o
        s = box(q, (0, -.05, -.23), (w, .07, .26), .05)
        t = q @ lean
        s = smin(s, smax(box(t, (0, .29, .05), (w * .95, .33, .055), .05), np.abs(t[:, 0]) - w * (1.0 - .25 * smooth(.35, .62, t[:, 1])), .03), .03)
        return np.minimum(s, box(t, (0, .72, .045), (.12, .075, .042), .04))
    lump(m, "seat", f, o + (-.30, -.16, -.55), o + (.30, .86, .40), h, 260)


def lining(m, v, k, want, z0, z1, low=.36, off=.028):
    """The inner side of the metal: without it one would look through the far door."""
    P, T = k.s.part([n for n in set(k.s.L) if MADE.get(n.split(".")[0], ("paint",))[0] in ("paint", "black", "gap") and n not in ("grille", "duct")])
    g = P[T]
    T = T[(g[:, :, 1].min(1) > low) & (g[:, :, 2].min(1) > z0) & (g[:, :, 2].max(1) < z1)]
    u, inv = np.unique(T, return_inverse=True)
    P, T, N, _ = thin.thin(P[u], inv.reshape(-1, 3), unit(c.gradient(v, P[u])), 0 * T[:, 0], want)
    half = Mesh().add("interior", P - N * off, -N, T[:, ::-1])
    m.merge(half.mirrored())


def inside(m, v, k):
    """What is seen through the glass."""
    z0 = v.cab["screen"][0][0]
    end = v.cabin[1] or 9
    lining(m, v, k, v.lining, z0 + .02, end, v.low)
    dy, dz = v.dash
    w = float(v.cab["plan"](dz)) - .05
    room = lambda P: v(P) + .035
    f = lambda P: np.maximum(smax(smax(P[:, 1] - dy + .05 * smooth(dz - .2, dz - .55, P[:, 2]) - .035 * np.exp(-((P[:, 0] - v.wheel_at[0]) / .19) ** 4), P[:, 2] - dz + .10 * smooth(dy, dy - .25, P[:, 1]), .04),
                                       np.maximum(dy - .30 - P[:, 1], z0 - .02 - P[:, 2]), .01), room(P))
    lump(m, "interior", f, (-w - .1, dy - .33, z0 - .1), (w + .1, dy + .08, dz + .08), .036, 260)
    c.slab("gap", (0, dy + .02, dz - .035), (.115, .062, .008), .004, rot(-12), m, 1)
    c.slab("interior", (0, v.seat[1] - .05, v.wheel_at[2] + .10), (.10, .14, .42), .03, None, m, 1)
    z1 = min(end, 1.70)
    quad(m, "interior", (0, v.seat[1] - .17, (z0 + z1) / 2), np.array([w - .05, 0, 0]), np.array([0, 0, (z1 - z0) / 2]), (0, 1, 0))
    if v.cabin[1]:
        top = float(v.cab["roof"](z1)) - .06
        quad(m, "interior", (0, (.3 + top) / 2 - .05, z1 - .02), np.array([w - .10, 0, 0]), np.array([0, (top - .3) / 2 - .05, 0]), (0, 0, -1))
    quad(m, "interior", (0, dy - .36, z0 + .10), np.array([.66, 0, 0]), np.array([0, .30, 0]), (0, 0, 1))
    x, y, z = v.seat
    for s in (-1, 1):
        chair(m, (s * x, y, z))
    if v.bench is not None:
        c.slab("seat", (0, y - .03, v.bench - .24), (.60, .08, .25), .05, None, m, 1)
        c.slab("seat", (0, y + .24, v.bench + .10), (.60, .29, .055), .045, rot(20), m, 1)
        for s in (-.33, .33):
            c.slab("seat", (s, y + .57, v.bench + .22), (.11, .055, .035), .03, rot(16), m, 1)
    W = np.asarray(v.wheel_at, float)
    R = rot(-24)
    a = np.linspace(0, 2 * np.pi, 19)[:-1]
    c.tube("black", np.column_stack([.182 * np.cos(a), .182 * np.sin(a), 0 * a]) @ R.T + W, .015, 5, m, closed=True)
    c.slab("black", W + R @ (0, -.01, -.01), (.165, .022, .010), .008, R, m, 1)
    c.slab("black", W + R @ (0, -.02, -.01), (.06, .05, .022), .018, R, m, 1)
    hands = [W + R @ np.array([.182 * np.cos(q), .182 * np.sin(q), .012]) for q in (np.radians(158), np.radians(22))]
    person(m, (-x, y, z - .02), hands)


def mirrors(m, v, level):
    at, size, root = v.mirror
    at, size = np.array(at, float), np.array(size, float)
    half = Mesh()
    f = lambda P: smax(box(P - at, (0, 0, 0), size, size.min() * .8), ball(P - at, (0, 0, .02), size * (1.28, 1.25, 1.9)), .01)
    lump(half, "paint", f, at - size * 1.3, at + size * 1.3, .0125, (110, 24)[level])
    if level == 0:
        q = size[:2] * .74
        quad(half, "metal", at + (0, 0, size[2] + .003), np.array([q[0], 0, 0]), np.array([0, q[1], 0]), (0, 0, 1))
        lump(half, "black", lambda P: rod(P, root, at + (-size[0] * .4, -size[1] * .7, 0), .022, .016), np.minimum(root, at) - .05, np.maximum(root, at) + .05, .0125, 32)
    m.merge(half.mirrored())


def outside(m, v, k, level):
    """The skin and what is laid on it."""
    parts = cut_skin(k, level)
    half = Mesh()
    for mat, (P, T) in parts.items():
        N = unit(c.gradient(v, P))
        if mat[0] != ".":
            half.add(mat, P, N, T)
            continue
        if mat == ".lamp":
            half.add("glass", P, N, T)
            kit.pocket(half, P, T, v, .055, .93, "black", "black", (-.12, 0, 1), gap=.001)
        else:
            kit.pocket(half, P, T, v, .05 if mat == ".grille" else .04, .96, "black", "gap", (0, 0, 1), gap=0)
    if level == 0:
        tris = np.concatenate([P[T] for P, T in parts.values()])
        for x, y, r in v.lamps:
            bulb(half, k.on_front([x], [y], .034)[0], r)
        for mat, pts, w in v.strips:
            strip(half, mat, k, pts, w)
        for how, pts in v.seams:
            seam(half, k, how, pts, tris=tris)
        for z, y in v.handles:
            p = k.on_side([z], [y])[0]
            c.slab("paint", p + (.012, 0, 0), (.014, .013, .095), .010, None, half, 1)
        if v.grille_bars:
            ys, w = v.grille_bars
            for y in ys:
                x = np.linspace(0, w, 7)
                strip(half, "black", k, np.column_stack([x, 0 * x + y]), .016, .012)
    houses(half, v, level)
    sides = {"blink_right": "blink_left"}
    m.merge(half).merge(half, np.diag([-1.0, 1, 1]), mats=sides)
    if level < 2:
        for i, at in enumerate(v.plates):
            if at:
                plate(m, v, (k.on_rear if i else k.on_front)([at[0]], [at[1]])[0], bool(i), level)
        if v.mirror:
            mirrors(m, v, level)
    v.more(m, k, level)


def build(v):
    """name -> (mesh, origin): body_0.. and the wheels."""
    k = skin(v)
    out = {}
    P = k.s.P[np.unique(k.s.T[k.s.L != "void"])]
    print("%s: wide %.3f high %.3f long %.3f, from %.3f to %.3f" % (v.name, 2 * P[:, 0].max(), P[:, 1].max(), np.ptp(P[:, 2]), P[:, 2].min(), P[:, 2].max()))
    for level in range(LEVELS):
        m = Mesh()
        outside(m, v, k, level)
        if level == 0:
            v.inside(m, k)
        out["body_%d" % level] = (m, np.zeros(3))
        w = wheels(v.hub, v.tyre, level, v.spokes, True, v.truck)
        for a, z in zip("fr", v.axles):
            for side, s in (("l", -1.0), ("r", 1.0)):
                t = Mesh().merge(w, np.diag([s, 1, 1]), (s * v.tyre / 2, 0, 0))
                at = np.array([s * v.track, v.hub, z])
                out["wheel_%s%s_%d" % (a, side, level)] = (Mesh().merge(t, at=at), at)
    return out
