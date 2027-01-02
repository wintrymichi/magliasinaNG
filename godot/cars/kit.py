"""What all three cars need: cutting the skin into parts, lamps, windows, wheels, brakes, the cabin."""
import numpy as np

import bake
import carlib as c
from carlib import Mesh, box, ball, rod, rot, smax, smin, smooth, poly, unit

SIZE = 2048               # of the paint's normal map


def view(kind, pts, r=0.0, **guard):
    """A closed curve drawn in the side view (z, y), front view (x, y) or top view (x, z), kept to a part of space:
    front=.. (z below), back=.. (z over), out=.. (x over), over=.. (y over), under=.. (y below)."""
    if kind in ("front", "top"):                      # drawn for one half only: the curve goes on over the middle
        pts = [(-.05 if x == 0 else x, v) for x, v in pts]
    f = poly(pts, r)

    def field(P):
        x, y, z = P.T
        v = f(z, y) if kind == "side" else f(x, y) if kind == "front" else f(x, z)
        if "front" in guard:
            v = np.maximum(v, z - guard["front"])
        if "back" in guard:
            v = np.maximum(v, guard["back"] - z)
        if "out" in guard:
            v = np.maximum(v, guard["out"] - x)
        if "over" in guard:
            v = np.maximum(v, guard["over"] - y)
        if "under" in guard:
            v = np.maximum(v, y - guard["under"])
        return v
    return field


def grown(f, d):
    return lambda P: f(P) - d


def screen_view(shape, low, high, off, bend=0.0):
    """The windscreen: `off` inside the cabin's side edges, between two heights."""
    c0 = shape.cab

    def field(P):
        x, y, z = P.T
        h = np.maximum(y - c0["belt"], 0)
        w = c0["plan"](z) - c0["lean"] * h - c0["curve"] * h ** 2 - off
        f = smax(smax(x - w, low + bend * x ** 2 - y, .03), y - (high - .03 * x ** 2), .03)
        return np.maximum(f, z - .1)
    return field


def rear_view(shape, low, high, off):
    """The rear window of a sloping back, `off` inside the cabin's side edges."""
    c0 = shape.cab

    def field(P):
        x, y, z = P.T
        h = np.maximum(y - c0["belt"], 0)
        w = c0["plan"](z) - c0["lean"] * h - c0["curve"] * h ** 2 - off
        return np.maximum(smax(smax(x - w, low - y, .04), y - (high - .03 * x ** 2), .04), .4 - z)
    return field


def behind_screen(shape, field, off):
    """A side window that keeps `off` behind the windscreen's face."""
    (z0, y0), (z1, y1), bow, _ = shape.cab["screen"]
    k = 1 / np.hypot(1, (z1 - z0) / (y1 - y0))

    def f(P):
        zs = z0 + (z1 - z0) * (P[:, 1] - y0) / (y1 - y0) + bow * .42
        return smax(field(P), (zs - P[:, 2]) * k + off, .02)
    return f


def corner_view(pts, r, z0, k=.55, end=-1):
    """A lamp that runs round the car's corner: drawn over u = x + k * (how far the point lies behind z0)."""
    f = poly(pts, r)
    if end < 0:
        return lambda P: np.maximum(f(P[:, 0] + k * np.maximum(P[:, 2] - z0, 0), P[:, 1]), P[:, 2] + 1.2)
    return lambda P: np.maximum(f(P[:, 0] + k * np.maximum(z0 - P[:, 2], 0), P[:, 1]), 1.2 - P[:, 2])


def pocket(mesh, P, T, f, depth, shrink=.9, wall="bowl", floor="bowl", toward=(0, 0, 1), gap=.002, bend=.0):
    """The hollow behind an opening: walls that go in and a floor of the opening's own shape."""
    N = unit(c.gradient(f, P))
    d, b = c.inward(P, N, T)
    ids = np.unique(b)
    re = np.full(len(P), -1)
    re[ids] = np.arange(len(ids))
    mid = P[ids].mean(0)
    if np.abs(P[:, 0]).min() < 1e-6:
        mid[0] = 0
    D = unit(np.asarray(toward, float))
    go = lambda Q: mid + (Q - mid) * np.array([shrink, shrink, 1 - bend]) + D * depth
    u = unit(d[ids])
    c.strip(mesh, wall, [(P[ids] + d[ids] * gap, u), (go(P[ids] + d[ids] * gap), u)], re[b])
    Q = go(P)
    mesh.add(floor, Q, c.unit(N * .4 - D * .6), T)


class Skin:
    """Cuts the shell of a car and turns every label into panels."""

    def __init__(self, body, h=.017):
        self.f = body
        self.s = c.Shell(body, body.lo, body.hi, h)
        self.parts = {}
        self.baked = []
        self.seams = []

    def __getitem__(self, name):
        return self.parts.setdefault(name, Mesh())

    def cut(self, label, field, among="body"):
        self.s.cut(label, field, among)
        return self

    def crease(self, line, among="body"):
        """Puts points of the mesh on a line of the bodywork (where line(P) is 0), so that its light edge is clean."""
        self.s.cut("_", line, among)
        self.s.L[self.s.L == "_"] = among

    def flow(self, *off, arcs=()):
        """Lines along the shoulder, across every crease and, if wanted, round the arches: the mesh then follows the
        bodywork's bends."""
        b = self.f

        def level(q, d):
            return lambda P: P[:, 1] - q(P[:, 2]) - d
        b.lines = [level(b.shoulder, d) for d in off]
        for line, depth, soft, side in b.creases:
            b.lines += [level(line, d) for d in (-soft, -soft / 2, 0, soft / 2, soft)]
        for a in b.axles:
            b.lines += [lambda P, a=a, e=e: np.hypot(P[:, 1] - b.hub - b.arch_dy, P[:, 2] - a) - b.arch - e for e in arcs]
        for q in b.lines:
            self.crease(q)

    def arches(self):
        r, dy = self.f.arch, self.f.arch_dy
        hub = self.f.hub
        for a in self.f.axles:
            self.cut("void", lambda P, a=a: np.maximum(np.hypot(np.maximum(P[:, 1] - hub - dy, 0), P[:, 2] - a) - r, .42 - P[:, 0]), None)

    def panel(self, into, label, mat="paint", turn=None, longest=.078, **kw):
        P, T = self.s.part(label)
        if not len(T):
            raise RuntimeError("no surface with label " + str(label))
        P, T = c.reduce(P, T, self.f, turn or 7.0, longest)
        if mat == "paint":
            b = c.border(T)
            b = b[~((P[b[:, 0], 0] < 1e-9) & (P[b[:, 1], 0] < 1e-9))]
            self.seams.append((P[b[:, 0]], P[b[:, 1]]))
            kw = {"gap": .0004, "soft": .0009, "shade": bake.SHADE, **kw}
        c.panel(self[into], mat, P, T, self.f, mapped=self._mapped if mat == "paint" else None, **kw)

    def _mapped(self, mesh, mat, P, N, T):
        k = len(mesh.items)
        bake.add_mapped(mesh, mat, P, N, T)
        for (_, p, n, t, uv), ch in zip(mesh.items[k:], np.unique(bake.charts(N, T))):
            self.baked.append((p, n, t, uv, ch))

    def bake(self, path):
        """The normal map of the paint, and the picture of the gaps."""
        return bake.bake(self.baked, self.f, path, SIZE, seams=[np.concatenate(s) for s in zip(*self.seams)])

    def pane(self, into, label, mat="glass", sink=.003, turn=7.0):
        P, T = self.s.part(label)
        P, T = c.reduce(P, T, self.f, turn, .12)
        N = unit(c.gradient(self.f, P))
        self[into].add(mat, P - N * sink, N, T)

    def lining(self, into, labels, off=.034, mat="liner", over=.9):
        """The inside of the cabin's metal."""
        P, T = self.s.part(labels)
        T = T[P[T][:, :, 1].min(1) > over]
        u, inv = np.unique(T, return_inverse=True)
        P, T = c.reduce(P[u], inv.reshape(-1, 3), self.f, 14, .25)
        N = unit(c.gradient(self.f, P))
        self[into].add(mat, P - N * off, -N, T[:, ::-1])

    def liners(self, inner=.40, outer=.865):
        """Wheel houses."""
        r = self.f.arch + .016
        y0 = self.f.hub + self.f.arch_dy
        a = np.linspace(-.35, np.pi + .35, 15)
        for z in self.f.axles:
            pts = np.stack([np.sin(a) * r + y0, np.cos(a) * r + z], 1)
            P = np.concatenate([np.column_stack([np.full(len(a), x), pts]) for x in (inner, outer if np.isscalar(outer) else outer[int(z > 0)])])
            n = np.stack([np.zeros(len(a)), -np.sin(a), -np.cos(a)], 1)
            k = np.arange(len(a) - 1)
            m = len(a)
            T = np.concatenate([np.stack([k, k + 1, k + m], 1), np.stack([k + 1, k + m + 1, k + m], 1)])
            N = np.concatenate([n, n])
            self["body"].add("under", P, N, c.orient(P, N, T))
            P = np.concatenate([[[inner, y0, z]], np.column_stack([np.full(m, inner), pts])])
            N = np.tile([1.0, 0, 0], (len(P), 1))
            T = np.stack([np.zeros(m - 1, int), k + 1, k + 2], 1)
            self["body"].add("under", P, N, c.orient(P, N, T))

    def _sunk(self, P, sink):
        return P - unit(c.gradient(self.f, P)) * sink if sink else P

    def on_front(self, x, y, sink=0.0):
        """Points of the nose seen from the front."""
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
        O = np.stack([x.ravel(), y.ravel(), np.full(x.size, -2.6)], 1)
        return self._sunk(c.march(self.f, O, (0, 0, 1)), sink)

    def on_rear(self, x, y, sink=0.0):
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
        O = np.stack([x.ravel(), y.ravel(), np.full(x.size, 2.6)], 1)
        return self._sunk(c.march(self.f, O, (0, 0, -1)), sink)

    def on_side(self, z, y, sink=0.0):
        z, y = np.broadcast_arrays(np.asarray(z, float), np.asarray(y, float))
        O = np.stack([np.full(z.size, 1.4), y.ravel(), z.ravel()], 1)
        return self._sunk(c.march(self.f, O, (-1, 0, 0)), sink)


# --- small parts ---------------------------------------------------------------------------------------------------


def projector(mesh, at, r=.028, aim=(0, 0, -1), ring="chrome"):
    """A lamp's lens in its ring."""
    a = unit(np.asarray(aim, float))
    m = Mesh()
    c.lathe(ring, [(-.03, r * 1.10), (.010, r * 1.22), (.014, r * 1.18), (.008, r * 1.0)], 18, m)
    t = np.linspace(0, np.pi / 2, 5)
    c.lathe("beam", [(np.sin(q) * r * .45 + .002, np.cos(q) * r) for q in t], 16, m, 80)
    x = a
    u = unit(np.cross([0, 1.0, 0], x))
    M = np.stack([x, np.cross(x, u), u], 1)
    if np.linalg.det(M) < 0:
        M[:, 2] *= -1
    mesh.merge(m, M, at)


def ribbon(mesh, mat, path, w, t=.006, normal=(0, 0, -1)):
    """A flat light guide: w high, along points."""
    p = np.asarray(path, float)
    k = len(p)
    n = unit(np.broadcast_to(np.asarray(normal, float), p.shape))
    tan = unit(np.gradient(p, axis=0))
    up = unit(np.cross(tan, n))
    P, N, T = [], [], []
    prof = [(-w / 2, -t), (-w / 2, 0), (-w * .3, t * .45), (0, t * .6), (w * .3, t * .45), (w / 2, 0), (w / 2, -t)]
    pn = [(-1, 0), (-.8, .6), (-.3, 1), (0, 1), (.3, 1), (.8, .6), (1, 0)]
    for (a, b), (na, nb) in zip(prof, pn):
        P.append(p + up * a + n * b)
        N.append(unit(up * na + n * nb))
    P, N = np.concatenate(P), np.concatenate(N)
    for j in range(len(prof) - 1):
        i = np.arange(k - 1) + j * k
        T += [np.stack([i, i + 1, i + k], 1), np.stack([i + 1, i + k + 1, i + k], 1)]
    T = np.concatenate(T)
    mesh.add(mat, P, N, c.orient(P, N, T))


def bars(mesh, mat, skin, ys, x_at, r=.006, sink=.03, squash=1.0, n=26, rear=False):
    """Bars across an opening: at heights ys, out to x_at(y)."""
    for y in ys:
        w = x_at(y)
        x = np.linspace(-w, w, n)
        p = (skin.on_rear if rear else skin.on_front)(np.abs(x), np.full(n, y), sink)
        p[:, 0] = x
        c.tube(mat, p, r, 6, mesh, caps=False)


def honeycomb(mesh, mat, skin, inside, x0, x1, y0, y1, cell=.030, r=.0032, sink=.03, both=True, rear=False):
    """A grille of hexagons where inside(P) < 0."""
    s = cell / np.sqrt(3)
    segs = []
    j = 0
    y = y0
    while y < y1 + cell:
        x = x0 + (cell / 2 if j % 2 else 0)
        while x < x1 + cell:
            v = [(x + s * np.sin(k * np.pi / 3), y + s * np.cos(k * np.pi / 3)) for k in range(6)]
            segs += [(v[0], v[1]), (v[1], v[2]), (v[2], v[3])]
            x += cell
        y += 1.5 * s
        j += 1
    A = np.array([a for a, _ in segs])
    B = np.array([b for _, b in segs])
    on = skin.on_rear if rear else skin.on_front
    pa, pb = on(np.abs(A[:, 0]), A[:, 1], sink), on(np.abs(B[:, 0]), B[:, 1], sink)
    ok = (inside(np.column_stack([np.abs(pa[:, 0]), pa[:, 1:]])) < .004) & (inside(np.column_stack([np.abs(pb[:, 0]), pb[:, 1:]])) < .004)
    pa[:, 0], pb[:, 0] = A[:, 0], B[:, 0]
    pa, pb = pa[ok], pb[ok]
    if not len(pa):
        return
    # each side a flat three-sided bar: enough at this size
    t = unit(pb - pa)
    n = np.array([0, 0, 1.0 if rear else -1.0])
    side = unit(np.cross(t, n))
    P = np.concatenate([pa + side * r, pa + n * r, pa - side * r, pb + side * r, pb + n * r, pb - side * r])
    N = np.concatenate([unit(side + n * .6), np.tile(n, (len(pa), 1)), unit(-side + n * .6)] * 2)
    k = len(pa)
    i = np.arange(k)
    T = np.concatenate([np.stack(q, 1) for q in ((i, i + k, i + 3 * k), (i + k, i + 4 * k, i + 3 * k), (i + k, i + 2 * k, i + 4 * k), (i + 2 * k, i + 5 * k, i + 4 * k))])
    mesh.add(mat, P, N, c.orient(P, N, T))


def plate(mesh, f, at, rear=False, off=.004):
    """A number plate in its frame, flat on the bodywork: Swiss sizes, front 300 x 80, rear 500 x 110 mm. The picture is
    drawn by number_plate.py, which has the same strips."""
    at = np.asarray(at, float)
    w, h = (.250, .055) if rear else (.150, .040)
    x0, y0, x1, y1 = (0, 64, 2048, 514) if rear else (0, 540, 1688, 990)
    n = unit(c.gradient(f, at[None]))[0]
    n[0] = 0
    n = unit(n)
    R = np.stack([[1.0, 0, 0], np.cross(n, [1.0, 0, 0]), n], 1)
    # no big flat side behind the picture: when a blow bends the car, it would come through the finer picture
    c.slab("black", at + n * off, (w + .007, h + .007, .009), .003, R, mesh, front=False)
    up = np.array([0, n[2] * n[2], -n[1] * n[2]])
    up = unit(up)
    right = np.cross(up, n)
    a, b = np.meshgrid(np.linspace(0, 1, 9), np.linspace(0, 1, 3))
    a, b = a.ravel(), b.ravel()
    P = at + n * (off + .0105) + right * ((a - .5) * 2 * w)[:, None] + up * ((b - .5) * 2 * h)[:, None]
    uv = np.column_stack([(x0 + (x1 - x0) * a) / 2048, 1 - (y1 - (y1 - y0) * b) / 1024])
    i = np.array([r * 9 + q for r in range(2) for q in range(8)])
    T = np.concatenate([np.stack([i, i + 1, i + 9], 1), np.stack([i + 1, i + 10, i + 9], 1)])
    N = np.tile(n, (len(P), 1))
    mesh.add("plate", P, N, c.orient(P, N, T), uv)
    # the frame's front: a band round the picture, on the same points
    ring = [*range(9), 17, *range(26, 17, -1), 9]
    out = P[ring] + right * (np.sign(a[ring] - .5) * np.isin(a[ring], (0, 1)) * .005)[:, None] \
        + up * (np.sign(b[ring] - .5) * np.isin(b[ring], (0, 1)) * .005)[:, None] - n * .0015
    k = len(ring)
    i, j = np.arange(k), (np.arange(k) + 1) % k
    P, N = np.concatenate([P[ring], out]), np.tile(n, (2 * k, 1))
    T = np.concatenate([np.stack([i, j, i + k], 1), np.stack([j, j + k, i + k], 1)])
    mesh.add("black", P, N, c.orient(P, N, T))


def mirror(mesh, at, size=(.095, .062, .055), root=None, cap="paint", foot="gloss"):
    """A door mirror (right side)."""
    at = np.asarray(at, float)
    sx, sy, sz = size

    def f(P):
        q = P - at
        b = box(q, (0, 0, 0), (sx, sy, sz), min(sy, sz) * .8)
        # rounder in front, flat behind, lower towards the outside
        b = smax(b, ball(q, (-.01, -.004, .03), (sx * 1.28, sy * 1.25, sz * 1.9)), .012)
        return smax(b, q[:, 2] - sz * .72 + .10 * q[:, 0], .006)
    P, T = c.nets(f, at - np.array(size) * 1.2, at + np.array(size) * 1.2, .009)
    P, T = c.reduce(P, T, f, 17, .16)
    N = unit(c.gradient(f, P))
    m = P[T].mean(1)
    low = m[:, 1] < at[1] - sy * .52
    mesh.add(cap, P, N, T[~low]).add(foot, P, N, T[low])
    g = np.array([sx - .012, sy - .012, .004])
    c.slab("mirror", at + np.array([0, 0, sz * .72 + .0015]), g, .0035, rot(0, -5.7, 0), mesh, 1)
    root = np.asarray(root if root is not None else at + np.array([-.14, -.075, -.01]), float)
    arm = lambda P: smax(smin(rod(P, root, at + np.array([-sx * .55, -sy * .75, -.005]), .020, .016), ball(P, root, (.028, .016, .060)), .02), -9 - P[:, 0], .001)
    c.solid(foot, arm, root - .08, at + .02, .009, mesh)


def handle(mesh, skin, z, y, w=.105, mat="paint"):
    """A door handle over its hollow."""
    p = skin.on_side([z - w, z, z + w], [y, y, y])
    mid = p.mean(0)
    yaw = np.degrees(np.arctan2(p[2, 0] - p[0, 0], 2 * w))
    R = rot(0, yaw, 0)
    cup = mid + np.array([-.002, .007, 0])
    c.solid("gap", lambda P: ball((P - cup) @ R, (0, 0, 0), (.007, .027, w * .84)), cup - (.03, .04, w), cup + (.03, .04, w), .0075, mesh)
    path = [(-.004, 0, -w), (.022, 0, -w * .92), (.034, 0, -w * .6), (.036, 0, 0), (.034, 0, w * .6), (.022, 0, w * .92), (-.004, 0, w)]
    q = c.loop(path, 4, False) @ R.T + mid
    flat = np.array([1.4, 1, 1])
    f = lambda P: np.min([rod(P * flat, a, b, .0165) for a, b in zip(q[:-1] * flat, q[1:] * flat)], 0)
    c.solid(mat, f, q.min(0) - .022, q.max(0) + .022, .005, mesh, turn=12)


def wiper(mesh, f, a, b, piv, mat="black"):
    """An arm from its shaft to the blade that lies on the glass from a to b (points near the glass)."""
    pts = c.project(f, np.linspace(a, b, 9), 6)
    N = unit(c.gradient(f, pts))
    c.tube("rubber", pts + N * .010, .0045, 6, mesh)
    c.tube(mat, pts + N * .017, .005, 6, mesh)
    m = pts[4] + N[4] * .028
    p = np.asarray(piv, float)
    c.tube(mat, c.loop([p, p + np.array([0, .018, 0]), (p + m) / 2 + N[4] * .02, m], 5, False), .0065, 6, mesh)
    c.lathe(mat, [(-.012, .012), (.012, .012), (.014, .0)], 10, mesh=(t := Mesh()))
    mesh.merge(t, rot(0, 0, 90), p)


# --- wheels --------------------------------------------------------------------------------------------------------


def tyre(width=.215, r=.32, rim=.228, grooves=3, blocks=0):
    """A tyre round the x axis, its outer side at +x."""
    w = width / 2
    side = [(-w * .80, rim - .012), (-w * .86, rim + .004), (-w * .97, rim + .020), (-w * 1.0, rim + (r - rim) * .46),
            (-w * .985, rim + (r - rim) * .66), (-w * .95, r - .016), (-w * .90, r - .0065), (-w * .82, r - .002)]
    m = Mesh()
    top = [side[-1]]
    if grooves:
        cs = np.linspace(-w * .56, w * .56, grooves)
        for q in cs:
            g = .0042
            top += [(q - g, r - .0002), (q - g * .75, r - .007), (q + g * .75, r - .007), (q + g, r - .0002)]
    top += [(-side[-1][0], side[-1][1])]
    if not blocks:
        c.lathe("tyre", side, 36, m, 50)
        c.lathe("tyre", top, 36, m, 30)
        c.lathe("tyre", [(-x, q) for x, q in side[::-1]], 36, m, 50)
    else:
        c.lathe("tyre", side, 36, m, 50)
        c.lathe("tyre", [(-x, q) for x, q in side[::-1]], 36, m, 50)
        c.lathe("tyre", [(-w * .84, r - .010), (w * .84, r - .010)], 40, m)
        for i in range(blocks):
            for k, (x0, x1) in enumerate(((-.90, -.56), (-.50, -.05), (.05, .50), (.56, .90))):
                a = (i + (.5 if k in (1, 2) else 0)) / blocks * 2 * np.pi
                R = np.array([[1, 0, 0], [0, np.cos(a), -np.sin(a)], [0, np.sin(a), np.cos(a)]])
                skew = rot(0, (14 if k < 2 else -14), 0)
                c.slab("tyre", R @ np.array([(x0 + x1) / 2 * w, r - .009, 0]), ((x1 - x0) / 2 * w, .009, np.pi * r / blocks * .72), .002, R @ skew, m, 1)
    return m


def rim(spoke, dish, width=.20, r=.228, face="rim", barrel="rim_dark", lip="rim", hub=.062, bolts=5, thick=.030, soft=.0035, path=None):
    """A rim: barrel, lip, and a face. dish(rad): how far out the face lies; spoke(rad, angle): below 0 where there is metal."""
    m = Mesh()
    w = width / 2
    back = Mesh()
    c.lathe(barrel, [(w * .93, r - .013), (w * .60, r - .019), (w * .1, r - .034), (-w * .75, r - .028), (-w * .95, r - .010)][::-1], 36, back, 60)
    for mat, P, N, T, uv in back.items:                                 # seen from within
        m.add(mat, P, -N, T[:, ::-1])
    c.lathe(lip, [(w * .58, r - .021), (w * .90, r - .015), (w * .975, r - .008), (w * 1.0, r + .000), (w * .97, r + .006), (w * .88, r + .006)][::-1], 48, m, 60)
    c.lathe(barrel, [(-w, r + .004), (-w, r - .012)], 36, m, 60)
    f = lambda P: (P[:, 0] - dish(np.hypot(P[:, 1], P[:, 2]))) * .9
    s = c.Shell(f, (-.02, -r, -r), (w * 1.1, r, r), .0085, "x", False)

    def metal(P):
        rad = np.hypot(P[:, 1], P[:, 2])
        g = smin(spoke(rad, np.arctan2(P[:, 2], P[:, 1])), rad - hub, .016)
        g = np.maximum(g, rad - (r - .010))
        for i in range(bolts):
            t = 2 * np.pi * (i + .5) / bolts
            g = np.maximum(g, .0098 - np.hypot(P[:, 1] - np.cos(t) * hub * .70, P[:, 2] - np.sin(t) * hub * .70))
        return g
    s.cut("m", metal)
    P, T = s.part("m")
    P, T = c.reduce(P, T, f, 12, .06, .0004)
    maps = []

    def mapped(mesh, mat, P, N, T):
        uv = (P[:, [2, 1]] + .24) / .48 * np.array([1, .98])
        mesh.add(mat, P, N, T, uv)
        maps.append((P, N, T, uv, 0))
    c.panel(m, face, P, T, f, gap=0, soft=soft, depth=thick, floor=0, dark=barrel, mapped=mapped)
    if path:
        bake.bake(maps, f, path, 512, (2, 1))
    x = float(dish(np.array([hub * .7]))[0])
    c.lathe(barrel, [(x - thick * .8, hub * 1.02), (x - thick * .8, 0)], 20, m)
    for i in range(bolts):
        t = 2 * np.pi * (i + .5) / bolts
        b = Mesh()
        c.lathe("alu", [(-.02, .0078), (-.003, .0078), (-.001, .0062), (-.001, 0)], 6, b)
        m.merge(b, at=(x, np.cos(t) * hub * .70, np.sin(t) * hub * .70))
    x = float(dish(np.array([0.0]))[0])
    cap = Mesh()
    c.lathe("rim_dark", [(-.006, .027), (.0035, .0265), (.0055, .023), (.006, 0)], 22, cap, 40)
    c.lathe("chrome", [(.0056, .0135), (.007, .0125), (.007, 0)], 16, cap, 40)
    return m.merge(cap, at=(x, 0, 0))


def blades(n, parts):
    """The outline of spokes: n times, blades given as (angle at the hub, angle at the rim in degrees, half widths there)."""
    def f(rad, a):
        out = np.full(len(rad), 9.0)
        for a0, a1, w0, w1 in parts:
            t = np.clip((rad - .055) / .165, -.3, 1.2)
            mid = np.radians(a0 + (a1 - a0) * t)
            d = (a - mid + np.pi / n) % (2 * np.pi / n) - np.pi / n
            v = np.abs(d) * np.maximum(rad, .03) - (w0 + (w1 - w0) * t)
            out = smin(out, v, .008)
        return out
    return f


def brake(r=.165, x=.005, holes=True, colour="caliper", rear=False):
    """Disc (turns) and caliper (stands still)."""
    d = Mesh()
    c.lathe("disc", [(x - .013, .075), (x - .013, r), (x + .013, r), (x + .013, .078), (x + .040, .074), (x + .042, .02)], 36, d, 20)
    if holes:
        for ring, n in ((r * .68, 12), (r * .86, 12)):
            for i in range(n):
                t = 2 * np.pi * (i + ring * 9) / n
                k = np.arange(6) / 6 * 2 * np.pi
                P = np.column_stack([np.full(6, x + .0134), ring * np.cos(t) + .0042 * np.cos(k), ring * np.sin(t) + .0042 * np.sin(k)])
                N = np.tile([1.0, 0, 0], (6, 1))
                T = np.array([[0, j, j + 1] for j in range(1, 5)])
                d.add("gap", P, N, c.orient(P, N, T))
    k = Mesh()
    half = .60 if not rear else .42

    def f(P):
        rad = np.hypot(P[:, 1], P[:, 2])
        a = np.arctan2(P[:, 1], P[:, 2])                     # towards the back of the car
        s = smax(np.abs(rad - r * .85) - .034, (np.abs(a) - half) * rad, .012)
        s = smax(s, np.abs(P[:, 0] - x) - .037, .010)
        s = smax(s, .0155 - np.maximum(np.abs(P[:, 0] - x), rad - r - .004), .003)
        return smax(s, .008 - np.maximum(np.abs(np.abs(a) - half * .42) * rad, 0) + 9 * np.maximum(.027 - np.abs(P[:, 0] - x), 0), .004)
    c.solid(colour, f, (x - .05, -r * .75, r * .3), (x + .05, r * .75, r * 1.12), .0065, k)
    return d, k


def shown(m, at, R, w, h):
    """The middle screen: a map with the way ahead, and a column of buttons."""
    at = np.asarray(at, float)
    put = lambda mat, x, y, a, b, t=0.0: c.slab(mat, at + R @ np.array([x * w, y * h, .0012]), (a * w, b * h, .0006), .0003, R @ rot(0, 0, t), m)
    c.slab("screen", at, (w, h, .001), .0005, R, m)
    put("ui_land", .16, 0, .80, .90)
    m.items[-1][1][:] -= R @ np.array([0, 0, .0005])
    for x, y, a, b, t in ((.05, .30, .50, .025, 12), (.55, -.10, .025 * h / w * 2, .70, -14), (.10, -.45, .60, .025, -8)):
        put("ui_grey", x, y, a, b, t)
    put("ui_way", .22, -.30, .012 * 1.4, .48, -20)
    put("ui_way", .42, .30, .16, .035, 14)
    for y in (.62, .2, -.2, -.62):
        put("gauge", -.83, y, .055, .10)


# --- the cabin -----------------------------------------------------------------------------------------------------


def seat(at, w=.255, sport=0.0, cloth="cloth", side="cloth2", head=True, back=.62):
    """A front seat; at = middle of the cushion's back edge on top."""
    at = np.asarray(at, float)
    lean = rot(17, 0, 0)
    m = Mesh()

    def cushion(P):
        q = P - at
        b = box(q, (0, -.06, -.24), (w * .98, .065, .265), .055)
        b = b + .020 * np.exp(-(q[:, 0] / (w * .55)) ** 2) * smooth(-.1, .0, q[:, 1])       # hollow in the middle
        for s in (-1, 1):
            b = smin(b, rod(q, (s * w * .86, -.012 + .02 * sport, -.44), (s * w * .88, -.002 + .02 * sport, -.03), .042 + .010 * sport), .035)
        return b

    def rest(P):
        q = (P - at) @ lean
        h = back / 2
        b = box(q, (0, h - .03, .045), (w * (.90 - .0), h, .052), .05)
        b = smax(b, np.abs(q[:, 0]) - w * (.95 - .22 * smooth(.30, .66, q[:, 1])), .03)
        b = b + .018 * np.exp(-(q[:, 0] / (w * .5)) ** 2) * smooth(.03, -.02, q[:, 2])
        for s in (-1, 1):
            b = smin(b, rod(q, (s * w * .90, .06, -.012 - .025 * sport), (s * w * .76, .42 + .08 * sport, -.004 - .015 * sport), .042 + .008 * sport, .034), .035)
        return b
    for f, lo, hi in ((cushion, (-.33, -.15, -.56), (.33, .08, .06)), (rest, (-.33, -.10, -.12), (.33, .74, .36))):
        P, T = c.nets(f, at + lo, at + hi, .016)
        P, T = c.reduce(P, T, f, 17, .16)
        N = unit(c.gradient(f, P))
        g = P[T].mean(1) - at
        mid = np.abs(g[:, 0]) < w * .60
        m.add(cloth, P, N, T[mid]).add(side, P, N, T[~mid])
    if head:
        o = at + lean @ np.array([0, back + .075, .045])
        f = lambda P: smax(box((P - o) @ lean, (0, 0, 0), (.125, .085, .045), .042), np.abs((P - o)[:, 0]) - .13 + .25 * np.abs(((P - o) @ lean)[:, 1] - .02) * 1, .02)
        c.solid(side, f, o - .17, o + .17, .014, m)
        for s in (-.055, .055):
            c.tube("chrome", [at + lean @ np.array([s, back - .06, .05]), at + lean @ np.array([s, back + .04, .05])], .006, 6, m)
    # runners and foot
    c.slab("black", at + np.array([0, -.165, -.22]), (w * .8, .045, .20), .02, None, m)
    return m


def steering_wheel(r=.182, flat=0.0, spokes=3, mark="accent"):
    """Round the z axis at the origin, the driver at +z."""
    m = Mesh()
    a = np.linspace(0, 2 * np.pi, 37)[:-1]
    p = np.column_stack([r * np.cos(a), np.maximum(r * np.sin(a), -r * (1 - flat)), np.zeros(36)])
    c.tube("leather", p, .0165, 8, m, closed=True)
    hubf = lambda P: smax(box(P, (0, -.004, -.004), (.072, .055, .024), .022), ball(P, (0, 0, -.05), (.14, .12, .085)), .01)
    c.solid("dash", hubf, (-.1, -.08, -.05), (.1, .08, .05), .009, m)
    for t in ([0, 180, 270] if spokes == 3 else [0, 180, 250, 290]):
        t = np.radians(t)
        d = np.array([np.cos(t), np.sin(t), 0])
        s = np.array([-d[1], d[0], 0])
        reach = r * (1 - flat) if abs(t - np.radians(270)) < .01 else r
        f = lambda P: smax(np.abs(P @ s) - (.024 - .035 * (P @ d - .05)), smax(np.abs(P[:, 2] + .020 - .13 * (P @ d - .05)) - .0085, np.maximum(P @ d - reach, .04 - P @ d), .003), .005)
        lo = np.minimum(d * .03, d * r) - .04
        hi = np.maximum(d * .03, d * r) + .04
        c.solid("black", f, lo, hi, .008, m)
        if t < 4:
            for k in (-.009, .009):
                c.slab("gloss", d * .100 + s * k + np.array([0, 0, -.004]), (.020, .0065, .004), .002, None, m)
    c.slab(mark, (0, r, .003), (.008, .0168, .0165), .006, None, m)
    # column and stalks
    return m


def gauge(mesh, at, r, tilt, marks=9, needle=-.6):
    """A round instrument facing the driver."""
    m = Mesh()
    c.lathe("gloss", [(-.004, r), (.001, r), (.001, 0)], 24, m)
    c.lathe("chrome", [(-.002, r * 1.0), (.006, r * 1.03), (.008, r * 1.07), (.0, r * 1.12)][::-1], 24, m, 70)
    M = np.array([[0, 0, -1.0], [0, 1, 0], [1, 0, 0]])
    t = Mesh().merge(m, M)
    for i in range(marks):
        a = np.radians(225 - 270 * i / (marks - 1))
        d = np.array([np.cos(a), np.sin(a), 0])
        c.slab("gauge", d * r * .85 + np.array([0, 0, .002]), (r * .075, r * .018, .0008), .0005, rot(0, 0, np.degrees(a)), t, 1)
        if i < marks - 1:
            a -= np.radians(135 / (marks - 1))
            c.slab("gauge", np.array([np.cos(a), np.sin(a), 0]) * r * .88 + np.array([0, 0, .002]), (r * .04, r * .010, .0008), .0005, rot(0, 0, np.degrees(a)), t, 1)
    a = np.radians(90) - needle * np.radians(135)
    c.slab("needle", np.array([np.cos(a), np.sin(a), 0]) * r * .36 + np.array([0, 0, .0045]), (r * .42, r * .018, .001), .0008, rot(0, 0, np.degrees(a)), t, 1)
    c.slab("black", (0, 0, .005), (r * .10, r * .10, .003), .003, None, t, 2)
    mesh.merge(t, rot(tilt, 0, 0), at)


def cabin(skin, dash_z=-.44, dash_y=.93, seat_z=.42, seat_y=.47, sport=0.0, rear_seat=True, cloth="cloth", side="cloth2",
          round_gauges=False, wheel_at=(-.36, .885, -.27), wheel_tilt=22.0, wheel_r=.182, screen_up=True, flat=0.0):
    """Dashboard, seats, console, floor, door cards. Everything stays inside the skin."""
    m = skin["interior"]
    body = skin.f
    inside = lambda P, d=.045: body(P) + d

    def dash(P):
        x, y, z = P.T
        front = dash_z - .10 * smooth(dash_y - .02, dash_y - .16, y) + .10 * smooth(.62, .50, y) * 0
        s = smax(y - (dash_y - .012 + .010 * np.cos(x * 4.2) - .05 * smooth(dash_z - .22, dash_z - .5, z)), z - front, .030)
        s = smax(s, .60 + .10 * smooth(.2, .5, np.abs(x)) * 0 - y, .03)
        # the hood over the instruments
        q = P - np.array([wheel_at[0], dash_y + .012, dash_z - .10])
        s = smin(s, box(q, (0, 0, 0), (.175, .035, .10), .032), .03)
        s = smax(s, -box(P, (wheel_at[0], dash_y + .000, dash_z + .010), (.150, .052, .060), .018), .008)
        # a groove across, and the glove box
        s = s + .006 * np.exp(-((y - (dash_y - .085)) / .010) ** 2) * (np.abs(x - wheel_at[0]) > .19)
        return np.maximum(smax(s, -1.25 - z, .02), inside(P))
    P, T = c.nets(dash, (-.86, .56, -1.12), (.86, 1.02, -.28), .019)
    P, T = c.reduce(P, T, dash, 13, .15)
    m.add("dash", P, unit(c.gradient(dash, P)), T)
    # trim strip and vents
    y = dash_y - .115
    zf = lambda x, yy: c.march(dash, np.array([[x, yy, .1]]), (0, 0, -1))[0]
    c.slab("gloss", zf(.38, y) + (0, 0, .001), (.30, .020, .004), .003, None, m)
    for x in (-.70, -.075, .075, .70):
        o = zf(x, y + .002)
        c.slab("black", o, (.055, .028, .008), .006, None, m)
        c.slab("gap", o + (0, 0, .0055), (.047, .021, .004), .003, None, m)
        for k in (-.012, 0, .012):
            c.slab("black", o + (0, k, .008), (.046, .0016, .005), .001, rot(18), m, 1)
    if screen_up:
        c.slab("gloss", (0, dash_y + .030, dash_z - .055), (.128, .066, .008), .006, rot(-10), m)
        shown(m, (0, dash_y + .0315, dash_z - .0465), rot(-10), .120, .058)
    else:
        o = zf(0, dash_y - .185)
        c.slab("gloss", o + (0, 0, .003), (.090, .050, .006), .004, None, m)
        shown(m, o + (0, .010, .0095), np.eye(3), .080, .026)
    for x in (-.05, 0, .05):                                            # knobs of the heating
        k = Mesh()
        c.lathe("alu", [(0, .017), (.016, .0155), (.018, .013), (.018, 0)], 18, k, 40)
        m.merge(k, rot(0, -90, 0), zf(x, dash_y - .262) + (0, 0, -.002))
    # instruments
    gx, gy, gz = wheel_at[0], dash_y - .004, dash_z - .040
    if round_gauges:
        for x, n in ((-.068, -.55), (.068, -.8)):
            gauge(m, (gx + x, gy, gz), .050, -14, needle=n)
        gauge(m, (gx, gy + .018, gz - .002), .022, -14, 5, .1)
    else:
        c.slab("screen", (gx, gy, gz), (.132, .044, .003), .002, rot(-14), m, 1)
        for x, n in ((-.080, -.55), (.080, -.8)):
            gauge(m, (gx + x, gy, gz + .004), .038, -14, needle=n)
    # the console and its lever
    con = lambda P: np.maximum(smax(smax(np.abs(P[:, 0]) - .098, P[:, 1] - (.545 + .085 * smooth(-.18, -.45, P[:, 2]) + .06 * smooth(.12, .2, P[:, 2])), .022), smax(P[:, 2] - .46, -.62 - P[:, 2], .03), .02), .2 - P[:, 1])
    c.solid("dash", con, (-.13, .18, -.66), (.13, .66, .50), .020, m)
    boot = Mesh()
    c.lathe("leather", [(0, .055), (.02, .046), (.05, .022), (.075, .012)], 18, boot, 80)
    m.merge(boot, rot(0, 0, 90), (0, .545, -.10))
    c.tube("chrome", [(0, .60, -.10), (0, .66, -.105)], .006, 8, m)
    c.solid("leather", lambda P: ball(P, (0, .682, -.107), (.024, .030, .026)), (-.04, .64, -.15), (.04, .73, -.06), .008, m)
    c.tube("leather", [(.045, .56, .16), (.045, .60, .06), (.045, .62, .0)], [.014, .015, .013], 8, m)          # hand brake
    # seats
    for s in (-1, 1):
        m.merge(seat((s * .36, seat_y, seat_z), sport=sport, cloth=cloth, side=side))
    if rear_seat:
        def bench(P):
            q = np.column_stack([np.abs(P[:, 0]), P[:, 1:]])
            s = box(q, (0, .43, 1.02), (.60, .075, .25), .06)
            t = (q - np.array([0, .46, 1.26])) @ rot(20)
            s = smin(s, box(t, (0, .27, .05), (.60, .30, .055), .05), .03)
            s = s + .012 * np.exp(-((q[:, 0] - .31) / .12) ** 2) + .006 * np.exp(-(q[:, 0] / .012) ** 2)
            return np.maximum(s, inside(P, .06))
        P, T = c.nets(bench, (-.72, .30, .70), (.72, 1.10, 1.62), .022)
        P, T = c.reduce(P, T, bench, 17, .2)
        N = unit(c.gradient(bench, P))
        mid = np.abs(np.abs(P[T].mean(1)[:, 0]) - .31) < .16
        m.add(cloth, P, N, T[mid]).add(side, P, N, T[~mid])
        for s in (-.32, .32):
            f = lambda P: np.maximum(box(P, (s, 1.045, 1.50), (.115, .055, .035), .032), inside(P, .05))
            c.solid(side, f, (s - .16, .95, 1.42), (s + .16, 1.14, 1.58), .018, m)
    # the floor, and the shelf behind
    tub = lambda P: smax(np.maximum(.24 - P[:, 1], P[:, 1] - 9), -1, .001)
    z0, z1 = -1.05, 1.80
    P = np.array([(-.70, .26, z0), (.70, .26, z0), (.70, .26, z1), (-.70, .26, z1), (-.62, body.cab["belt"] - .11, z0), (.62, body.cab["belt"] - .11, z0)], float)
    m.add("carpet", P[:4], np.tile([0, 1.0, 0], (4, 1)), c.orient(P[:4], np.tile([0, 1.0, 0], (4, 1)), np.array([[0, 1, 2], [0, 2, 3]])))
    w = P[[0, 1, 5, 4]]
    n = np.tile([0, 0, 1.0], (4, 1))
    m.add("carpet", w, n, c.orient(w, n, np.array([[0, 1, 2], [0, 2, 3]])))
    for i, x in enumerate((-.47, -.36, -.27)):                         # pedals
        c.slab("alu", (x, .40, -.74), (.030, .040, .006), .004, rot(-25), m, 1)
        c.tube("black", [(x, .43, -.755), (x, .58, -.80)], .008, 6, m, caps=False)
    # mirror
    top = c.march(body, np.array([[0, body.cab["screen"][1][1] - .12, -1.6]]), (0, 0, 1))[0]
    c.solid("dash", lambda P: smax(box(P, top + (0, -.005, .10), (.115, .032, .016), .015), np.abs(P[:, 0]) - .118, .01), top + (-.15, -.06, .05), top + (.15, .05, .15), .011, m)
    c.slab("mirror", top + (0, -.005, .1165), (.106, .024, .001), .0008, rot(-3), m, 1)
    c.tube("dash", [top + (0, .02, .095), top + (0, .055, .06)], .008, 6, m)
    # the steering wheel is a part of its own
    w = steering_wheel(wheel_r, flat)
    c.tube("dash", [(gx, wheel_at[1] - .01, wheel_at[2] - .03), (gx, wheel_at[1] - .11, wheel_at[2] - .30)], .038, 12, m)
    for s in (-1, 1):
        p = np.array([gx + s * .035, wheel_at[1] - .012, wheel_at[2] - .06])
        c.tube("dash", [p, p + (s * .07, .012, .0), p + (s * .125, .022, .012)], [.007, .008, .010], 7, m)
    return w, np.asarray(wheel_at), wheel_tilt


def door_card(skin, into, label, z0, z1):
    """Inside of a door: the lining, an armrest, a handle."""
    skin.lining(into, label, .055, "dash", .28)
    zc = (z0 + z1) / 2
    y = .66
    x = skin.on_side([zc], [y])[0][0] - .075
    m = skin[into]
    c.solid("leather", lambda P: box(P, (x, y, zc), (.040, .026, (z1 - z0) * .32), .022), (x - .06, y - .05, z0), (x + .06, y + .05, z1), .02, m)
    c.slab("chrome", (x + .002, y + .10, zc - (z1 - z0) * .22), (.006, .010, .045), .005, None, m, 1)


def bones(skin, bonnet_y=.74, pillar=.347):
    """What is seen when a part has come off: beams, radiator, engine, the rear panel, sills."""
    m = skin["extra"]
    zf = skin.on_front([0], [.45])[0][2]
    zr = skin.on_rear([0], [.45])[0][2]
    c.slab("bone", (0, .47, zf + .16), (.52, .050, .035), .012, None, m, 1)
    for s in (-1, 1):
        c.slab("bone", (s * .40, .47, zf + .38), (.035, .055, .20), .012, None, m, 1)
        c.slab("bone", (s * .775, .262, 0), (.035, .055, .90), .012, None, m, 1)
        if pillar:
            top = skin.f.cab["belt"] - .03
            c.slab("bone", (s * .735, (.30 + top) / 2, pillar), (.022, (top - .30) / 2, .055), .012, None, m, 1)
    c.slab("under", (0, .46, zf + .26), (.38, .17, .020), .01, None, m, 1)
    c.slab("bone", (0, .47, zr - .12), (.56, .050, .030), .012, None, m, 1)
    c.slab("bone", (0, .50, -1.33), (.25, .15, .19), .04, None, m, 1)
    c.slab("rim_dark", (.02, bonnet_y - .055, -1.30), (.21, .028, .16), .02, None, m, 1)
    c.slab("under", (.32, .56, -1.22), (.06, .10, .11), .02, None, m, 1)
    c.slab("under", (0, skin.f.cab["belt"] - .39, -1.05), (.60, .27, .012), .01, None, m, 1)
    P = np.array([(-.62, .28, zr - .17), (.62, .28, zr - .17), (.60, .78, zr - .17), (-.60, .78, zr - .17)])
    N = np.tile([0, 0, 1.0], (4, 1))
    m.add("under", P, N, c.orient(P, N, np.array([[0, 1, 2], [0, 2, 3]])))


def whole(skin, steering, wheel, calipers, hinges):
    """Every part with its origin. A part `<name>_` was drawn on the right and becomes <name>_r and <name>_l; the others
    were drawn as a half. "+<name>" is added to a part as it is, without a mirror image."""
    out = {}
    for n, m in skin.parts.items():
        if n in ("extra", "interior") or n[0] == "+":
            continue
        h = hinges.get(n)
        if n[-1] == "_" or n[-2:] in ("_f", "_r"):
            for side, s in (("r", 1.0), ("l", -1.0)):
                out[n + side] = [Mesh().merge(m, np.diag([s, 1, 1])), None if h is None else np.array([h[0] * s, h[1], h[2]])]
        else:
            out[n] = [m.mirrored(), None if h is None else np.array(h, float)]
    out["body"][0].merge(skin["extra"])
    for n, m in skin.parts.items():
        if n[0] == "+":
            out.setdefault(n[1:], [Mesh(), hinges.get(n[1:])])[0].merge(m)
    out["interior"] = [skin["interior"], None]
    for n, v in out.items():
        if v[1] is None:
            P = np.concatenate([i[1] for i in v[0].items])
            v[1] = np.zeros(3) if n in ("body", "interior") else (P.min(0) + P.max(0)) / 2
    return dict(parts=out, steering=steering, wheel=wheel, calipers=calipers)


def sheet(mesh, mat, pts, x, t, edge=.002):
    """A flat plate across the x axis: a convex outline of (z, y), t thick to each side, with a small bevel."""
    q = np.array(pts, float)
    mid = q.mean(0)
    d = unit(np.roll(q, -1, 0) - np.roll(q, 1, 0))
    out = np.stack([d[:, 1], -d[:, 0]], 1)
    out *= np.sign((out * (q - mid)).sum(1))[:, None]
    n = len(q)
    at = lambda v, X: np.column_stack([np.full(len(v), X), v[:, 1], v[:, 0]])
    j = np.arange(n)
    k = (j + 1) % n
    for s in (-1, 1):
        P = at(q - out * edge, x + s * t)
        N = np.tile([float(s), 0, 0], (n, 1))
        mesh.add(mat, P, N, c.orient(P, N, np.array([[0, i, i + 1] for i in range(1, n - 1)])))
        P2 = np.concatenate([P, at(q, x + s * (t - edge))])
        N2 = np.concatenate([N, unit(np.column_stack([np.zeros(n), out[:, 1], out[:, 0]]) + N * .3)])
        T = np.concatenate([np.stack([j, k, j + n], 1), np.stack([k, k + n, j + n], 1)])
        mesh.add(mat, P2, N2, c.orient(P2, N2, T))
    P = np.concatenate([at(q, x - t + edge), at(q, x + t - edge)])
    N = np.concatenate([np.column_stack([np.zeros(n), out[:, 1], out[:, 0]])] * 2)
    mesh.add(mat, P, N, c.orient(P, N, np.concatenate([np.stack([j, k, j + n], 1), np.stack([k, k + n, j + n], 1)])))


def badge(mesh, f, at, r=.036):
    """Two peaks on a hexagon, ours: no maker's."""
    n = unit(c.gradient(f, np.asarray(at, float)[None]))[0]
    m = Mesh()
    c.lathe("chrome", [(-.004, r), (.003, r), (.0045, r * .93), (.003, r * .86)], 6, m, 10)
    c.lathe("gloss", [(.003, r * .86), (.0045, r * .5), (.005, 0)], 6, m, 40)
    peaks = np.array([[-.62, -.36], [-.24, .30], [-.02, -.02], [.24, .52], [.62, -.36]]) * r
    P = np.column_stack([np.full(5, .0060), peaks[:, 1], peaks[:, 0]])
    N = np.tile([1.0, 0, 0], (5, 1))
    m.add("chrome", P, N, c.orient(P, N, np.array([[0, 1, 2], [0, 2, 4], [2, 3, 4]])))
    mesh.merge(m, np.stack([n, np.cross([1.0, 0, 0], n) * -1, [-1.0, 0, 0]], 1), at)


def pipe(mesh, at, r=.036, wide=1.0):
    t = Mesh()
    c.lathe("exhaust", [(-.10, r), (.02, r * 1.05), (.024, r), (.022, r * .92), (-.08, r * .86)], 22, t, 50)
    c.lathe("gap", [(-.06, r * .9), (-.06, 0)], 16, t)
    mesh.merge(t, np.array([[0, 0, -1.0], [0, 1, 0], [1, 0, 0]]) @ np.diag([1, 1, wide]), at)


def fin(mesh, f, z):
    """The aerial on the roof."""
    q = c.march(f, np.array([[0, 2.0, z]]), (0, -1, 0))[0]
    s = lambda P: smax(smax(np.abs(P[:, 0]) - .016 * np.sqrt(np.clip((q[1] + .062 - P[:, 1]) / .062, 0, 2)),
                            P[:, 1] - (q[1] + .060 * smooth(q[2] - .09, q[2] + .055, P[:, 2])), .008), P[:, 2] - q[2] - .070, .006)
    c.solid("gloss", s, q + (-.03, -.012, -.10), q + (.03, .07, .085), .0085, mesh)
