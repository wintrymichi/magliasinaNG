"""The car of the browser demo: a small hatchback of no make, drawn here from scratch (nothing of BeamNG's cars is on the site).

The body is a skin over cross sections: at every x along the car a line of points goes from the middle of the floor out to the
sill, up the side and over the roof to the middle. demo.js paints the windows, lamps, seams and plates on it by their place.
x forward, y left, z up, metres, the origin on the ground between the axles. python web/tools/demo_car.py prints the sizes.
"""
import numpy as np
from scipy.interpolate import PchipInterpolator

AXLE, WHEEL, ARCH = 1.27, 0.315, 0.375         # half the wheelbase; the radii of a wheel and of its arch
NOSE, TAIL = 2.02, -1.98


def curve(*p):
    x, y = zip(*sorted(p))
    return PchipInterpolator(x, y)


# half width at the side, height of the shoulder, height of the middle line (bonnet, windscreen, roof, rear window), half width up there
WIDE = curve((-1.98, .56), (-1.94, .72), (-1.80, .81), (-1.4, .86), (-.5, .875), (.6, .875), (1.4, .86), (1.75, .79), (1.92, .67), (2.02, .46))
SHOULDER = curve((-1.98, .80), (-1.9, .90), (-1.5, .945), (-.6, .93), (.5, .90), (1.0, .865), (1.5, .79), (1.85, .70), (2.02, .58))
TOP = curve((-1.98, .84), (-1.93, .97), (-1.86, 1.06), (-1.72, 1.24), (-1.60, 1.385), (-1.35, 1.44), (-.6, 1.475), (0, 1.465), (.30, 1.41),
            (.75, 1.17), (1.08, .955), (1.2, .915), (1.6, .845), (1.88, .75), (2.02, .60))
HALF = curve((-1.98, .50), (-1.86, .60), (-1.6, .585), (-.6, .60), (.25, .59), (.75, .66), (1.08, .74), (1.6, .70), (1.88, .58), (2.02, .40))
FLOOR = curve((-1.98, .34), (-1.85, .25), (-1.5, .20), (1.5, .20), (1.88, .21), (2.02, .30))


def section(x):
    """The points (m, 2) y, z of the left half at x."""
    w, s, t, h, f = (float(c(x)) for c in (WIDE, SHOULDER, TOP, HALF, FLOOR))
    arch = 0.0
    for a in (AXLE, -AXLE):
        if abs(x - a) < ARCH:
            arch = WHEEL + np.sqrt(ARCH ** 2 - (x - a) ** 2)
    low = max(f, arch)
    t = max(t, s + .012)
    side = [low + (s - low) * u for u in (0, .12, .3, .5, .72, .9)]
    bulge = [.955, .985, 1.0, 1.0, .985, .962]
    p = [(0, f + .02), (w * .62, f + .02), (w * .74, max(f + .01, low - .01)), (w * .90, low)]
    p += [(w * b, z) for b, z in zip(bulge, side)]
    rise = t - s
    p += [(w * .925, s), (w * .885, s + min(.02, rise * .3))]
    a, b = np.array(p[-1]), np.array([h, t - min(.075, rise * .35)])
    p += [tuple(a + (b - a) * u + np.array([.022 * np.sin(np.pi * u) * min(1, rise / .3), 0])) for u in (.33, .67, 1)]
    p += [(h * .93, t - min(.03, rise * .16)), (h * .78, t - min(.012, rise * .06)), (h * .4, t - .003), (0, t)]
    return np.array(p)


def car():
    xs = np.unique(np.round(np.concatenate([np.linspace(TAIL, NOSE, 74), *[a + ARCH * np.cos(np.linspace(0, np.pi, 17)) for a in (AXLE, -AXLE)],
                                            [NOSE - .015, TAIL + .015, NOSE - .04, TAIL + .04]]), 4))
    G = np.array([np.column_stack([np.full(len(section(x)), x), section(x)]) for x in xs])      # (stations, points, 3)
    n, m = G.shape[:2]
    P = np.concatenate([G.reshape(-1, 3), G.reshape(-1, 3) * (1, -1, 1)])
    i, j = np.meshgrid(np.arange(n - 1), np.arange(m - 1), indexing="ij")
    a, b, c, d = (i * m + j).ravel(), ((i + 1) * m + j).ravel(), ((i + 1) * m + j + 1).ravel(), (i * m + j + 1).ravel()
    L = np.concatenate([np.column_stack([a, b, c]), np.column_stack([a, c, d])])
    for k in (0, n - 1):                                            # the flat ends: a fan to the middle of each section
        e = k * m + np.arange(m)
        mid = len(P) // 2
        f = np.column_stack([np.full(m - 2, e[0]), e[1:-1], e[2:]])
        L = np.concatenate([L, f if k else f[:, ::-1]])
    # the left half must look outwards (+y)
    v = P[L]
    nn = np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0])
    out = nn[:, 1] * 1.0 + 0.0
    if out.sum() < 0:
        L = L[:, ::-1]
    F = np.concatenate([L, L[:, ::-1] + n * m])
    # mirrors
    parts_p, parts_f = [P], [F]
    base = len(P)
    u, w = np.meshgrid(np.linspace(0, 2 * np.pi, 13)[:-1], np.linspace(-1, 1, 7), indexing="ij")
    for s in (1, -1):
        r = np.sqrt(np.clip(1 - np.abs(w) ** 2.6, 0, 1))
        E = np.column_stack([(.66 + .055 * r * np.cos(u)).ravel(), (s * (.955 + .105 * w)).ravel(), (.985 + .068 * r * np.sin(u)).ravel()])
        q = []
        for k in range(12):
            for l in range(6):
                A, B = k * 7 + l, (k + 1) % 12 * 7 + l
                q += [(A, B, B + 1), (A, B + 1, A + 1)]
        q = np.array(q)
        v = E[q]
        o = np.einsum("ij,ij->i", np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0]), v.mean(1) - E.mean(0))
        parts_p.append(E)
        parts_f.append((q if o.sum() > 0 else q[:, ::-1]) + base)
        base += len(E)
    P, F = np.concatenate(parts_p), np.concatenate(parts_f)
    return skin(P, F), wheel()


def skin(P, F, crease=.55):
    """Smooth normals, except over edges sharper than crease (cosine): {p f4, n i1, i u2}."""
    v = P[F]
    f = np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0])
    ok = np.linalg.norm(f, axis=1) > 1e-9
    F, f = F[ok], f[ok]
    u = f / np.linalg.norm(f, axis=1)[:, None]
    _, key = np.unique(np.round(P, 4), axis=0, return_inverse=True)
    key = key.ravel()
    at = {}
    for t, k in enumerate(key[F]):
        for q in k:
            at.setdefault(int(q), []).append(t)
    rows, idx, seen = [], np.zeros(F.shape, int), {}
    for t in range(len(F)):
        for c in range(3):
            near = [q for q in at[int(key[F[t, c]])] if u[q] @ u[t] > crease]
            nn = f[near].sum(0)
            nn /= np.linalg.norm(nn) + 1e-12
            k = (int(key[F[t, c]]), *np.round(nn * 40).astype(int))
            if k not in seen:
                seen[k] = len(rows)
                rows.append((*P[F[t, c]], *nn))
            idx[t, c] = seen[k]
    R = np.array(rows)
    return {"p": R[:, :3].astype(np.float32).ravel(), "n": np.round(R[:, 3:] * 127).astype(np.int8).ravel(), "i": idx.astype(np.uint16).ravel()}


def wheel():
    """One wheel round the y axis, its outside towards +y: tyre and rim, a turned profile (the spokes are painted by demo.js)."""
    prof = np.array([(.10, -.10), (.235, -.10), (.295, -.098), (.312, -.075), (.315, -.03), (.315, .03), (.312, .075), (.295, .097), (.232, .100),
                     (.222, .085), (.205, .066), (.07, .058), (.045, .072), (.0, .074)])
    n = 40
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    P = np.array([(r * np.cos(a), y, r * np.sin(a)) for a in t for r, y in prof])
    m, F = len(prof), []
    for k in range(n):
        for j in range(m - 1):
            A, B = k * m + j, (k + 1) % n * m + j
            F += [(A, A + 1, B + 1), (A, B + 1, B)]
    F = np.array(F)
    v = P[F]
    o = np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0])
    if (o * v.mean(1))[:, [0, 2]].sum() < 0:
        F = F[:, ::-1]
    return skin(P, F, .6)


if __name__ == "__main__":
    b, w = car()
    for k, d in (("body", b), ("wheel", w)):
        p = d["p"].reshape(-1, 3)
        print(k, len(p), "vertices", len(d["i"]) // 3, "triangles", p.min(0), p.max(0))
