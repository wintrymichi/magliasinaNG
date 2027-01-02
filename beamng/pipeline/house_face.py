"""What tells a house of the Ticino from a box at 30 m (part of house_looks, 2026-12-31, michi on the first before/after: "ma non cambia niente").

The rules before this one put many small parts on a house; from the street it stayed a box of one tone with flat shutters. Here the big strokes:
- lime(): walls as light as lime paint, the orange ones towards ochre;
- leaves: the shutters of case_auto (flat plates, half of them white) become leaves that hang on their window: against the wall, ajar or
  closed, in the greens, browns and greys of the region, one tone a house;
- gaps(): windows in the wide empty parts of fronts that have windows, on the same floors;
- surrounds: bands of stone or paint round windows without shutters, with a small cornice on old houses;
- portals: doors of old houses between stone jambs, under an arch with a fanlight or a straight lintel;
- courses: the ground floor of a palazzo in bands of cut stone;
- things at the door: pots with a shrub, bins, a bench, a meter box.
All on the window atlas: no material and no draw call more. Colours are of the vertices."""
import math

import numpy as np
from scipy.spatial import cKDTree

# dark green for most houses, as in the region: what sets houses apart is their wall, not a shutter of another colour on every front
SHUTTERS = ((38, 66, 46), (38, 66, 46), (42, 72, 50), (42, 72, 50), (50, 78, 58), (58, 84, 60), (78, 50, 34), (92, 58, 38), (64, 82, 90))
PALE = 80                   # a shutter lighter than this gets a tone of the region
STONE = ((168, 163, 152), (150, 147, 140), (186, 176, 156))
BAND, BAND_OUT = 0.15, 0.030                 # m: width of a surround, how far it stands out
FRAME = 0.07                # m: the frame case_auto draws round a window; round a door 0.10
JAMB = 0.09                 # m of stone or paint between that frame and a shutter that stands open
LEAF = 0.035                # m: a leaf's thickness
GAP = 3.0                   # m of empty front between two columns of windows that get one more
COURSE, JOINT, COURSE_OUT = 0.42, 0.035, 0.035
POT = ((176, 98, 66), (176, 98, 66), (150, 146, 138), (92, 88, 84))


def _u(key, salt=""):
    import house_looks
    return house_looks._u(key, salt)


def lime(c):
    """Colours (n, 3) 0..1 of calmed plaster as light as lime paint: middle tones lifted, orange towards ochre. Dark greys and browns
    (metal, wood) and white stay. A function of the colour alone, like calm()."""
    c = np.asarray(c, np.float64)
    hi, lo = c.max(1), c.min(1)
    s = (hi - lo) / np.maximum(hi, 1e-9)
    want = 0.40 + 0.56 * hi
    k = np.clip((hi - 0.30) / 0.18, 0, 1) * np.clip((s - 0.03) / 0.08, 0.35, 1)
    v = hi + (np.maximum(want, hi) - hi) * k
    out = c * (v / np.maximum(hi, 1e-9))[:, None]
    # the green of an orange wall up: hue 20..35 becomes 30..40
    r, g, b = out.T
    warm = (r >= g) & (g >= b) & (s > 0.12)
    f = np.where(warm, (g - b) / np.maximum(r - b, 1e-9), 0)
    f2 = np.where(warm & (f > 0.12) & (f < 0.66), f + 0.45 * (0.66 - f) * np.clip((f - 0.12) / 0.15, 0, 1), f)
    out[:, 1] = np.where(warm, b + f2 * (r - b), g)
    # strong orange and ochre go halfway back to cream (michi's picture of Melide): the chroma over 0.34 counts 0.4
    hi = np.maximum(out.max(1), 1e-9)
    s = (hi - out.min(1)) / hi
    k = np.where(warm & (s > 0.34), (0.34 + 0.4 * (s - 0.34)) / np.maximum(s, 1e-9), 1.0)
    out = hi[:, None] - (hi[:, None] - out) * k[:, None]
    return np.clip(out, 0, 1)


def shutter_tone(own, key):
    """The tone of a house's shutters: a pale one is changed for most houses."""
    if max(own) > PALE and _u(key, "shutter") < 0.97:
        own = SHUTTERS[int(_u(key, "shuttertone") * (6 if own[1] >= max(own[0], own[2]) else len(SHUTTERS)))]          # green stays green
    elif own[0] > own[1] * 1.15 and _u(key, "greener") < 0.6:                # most brown ones too
        own = SHUTTERS[int(_u(key, "shuttertone") * 6)]
    return tuple(int(v) for v in own)


def tone_of(op, ops, key):
    """The one tone of all the shutters of a house, None without any."""
    k = [j for j in ops if op.K[j] == "louvre" or op.board[j]]
    return shutter_tone(np.median(op.C[k].astype(float), 0), key) if k else None


# ------------------------------------------------------------------ shutters
def plan(op):
    """The leaves of op (house_looks.Openings) that hang on a window: {number: (window, side -1 or 1, stood open)}."""
    out = {}
    K = np.array([str(k) for k in op.K])
    win = np.flatnonzero([k.startswith(("window", "door_glass", "door")) for k in K])
    lou = np.flatnonzero(K == "louvre")
    if not len(win) or not len(lou):
        return out
    tree = cKDTree(op.P[win])
    for j in lou:
        best = None
        for i in win[tree.query_ball_point(op.P[j], 1.9)]:
            n, d = op.N[i], op.P[j] - op.P[i]
            e = np.array([-n[1], n[0], 0.0])
            u = float(d @ e)
            if op.N[j] @ n < 0.97 or abs(d @ n) > 0.2 or abs(op.S[j, 1] - op.S[i, 1]) > 0.35 or abs(d[2]) > 0.3 or abs(u) > op.S[i, 0] * 1.2:
                continue
            if best is None or abs(u) < abs(best[1]):
                best = i, u
        if best is not None:
            i, u = best
            out[int(j)] = int(i), (1 if u > 0 else -1), abs(u) > op.S[i, 0] / 2
    return out


def leaf(q, atlas, uv, hinge, ax, n, W, h, turn, tone):
    """One leaf. hinge: its lower corner at the window, 1 cm before the wall; ax: along the wall away from the window; turn: 0 against the
    wall, 90 straight out, 180 closed (degrees)."""
    a = math.radians(turn)
    d = ax * math.cos(a) + n * math.sin(a)
    m = n * math.cos(a) - ax * math.sin(a)                     # its side to the street when it lies on the wall
    z = np.array([0, 0, h])
    o = hinge + (m * 0.03 if turn < 90 else -m * 0.03)
    A, B = o, o + d * W
    t = m * LEAF
    left = np.cross(d, np.array([0, 0, 1.0])) @ m > 0            # d, up, m: right-handed
    def quad(p, r, u4):
        f = np.array([p, r, r + z, p + z])
        return (f, u4) if left else (f[[1, 0, 3, 2]], u4)
    front, fu = quad(A + t, B + t, uv)
    back, bu = quad(B, A, uv)
    ends = [quad(B + t, B, uv[[0, 0, 3, 3]]), quad(A, A + t, uv[[0, 0, 3, 3]])]
    top = np.array([A + t + z, B + t + z, B + z, A + z])
    ends.append((top if left else top[[1, 0, 3, 2]], uv[[0, 1, 1, 0]]))
    c = np.array(tuple(tone) + (255,), np.uint8)
    put = lambda qs, us, level, f=1.0: q.block(atlas, np.array(qs), np.array(us), np.tile(np.clip(np.r_[c[:3] * f, 255], 0, 255).astype(np.uint8), (len(qs), 4, 1)), level)
    put([back if turn < 90 else front], [bu if turn < 90 else fu], 1)
    put([e[0] for e in ends], [e[1] for e in ends], 0, 0.8)
    put([front if turn < 90 else back], [fu if turn < 90 else bu], 3)


def turn_of(key, was_open):
    if not was_open:
        return 180.0
    u = _u(key, "turn")
    return 180.0 if u < 0.08 else 8 + 14 * _u(key, "wide") if u < 0.18 else 0.0           # (half open ones at any angle made a front untidy)


def leaves(q, op, planned, ops, key, atlas, uv):
    """The leaves of one house (ops: numbers of its openings in op) into q. -> how many"""
    mine = [j for j in ops if int(j) in planned]
    if not mine:
        return 0
    tone = tone_of(op, ops, key)
    uv = np.asarray(uv, float)
    by = {}
    for j in mine:
        by.setdefault(planned[int(j)][0], []).append(int(j))
    for i, js in by.items():
        n = op.N[i]
        e = np.array([-n[1], n[0], 0.0])
        k = f"{key}:{op.P[i][0]:.1f}:{op.P[i][1]:.1f}:{op.P[i][2]:.1f}"
        pair = len(js) == 2 and planned[js[0]][1] != planned[js[1]][1]
        for j in js:
            _, side, was = planned[j]
            t = turn_of(k if pair and _u(k, "half") < 0.8 else f"{k}:{side}", was)
            w, h = op.S[j]
            w = min(w, op.S[i, 0] / 2 + 0.03) if t > 90 else w
            hinge = op.P[i] + e * side * (op.S[i, 0] / 2 + (FRAME + JAMB if t < 90 else 0.0)) + n * (0.022 if t < 90 else 0.05)
            hinge = np.array([hinge[0], hinge[1], op.P[j][2] - h / 2])
            leaf(q, atlas, uv, hinge, e * side, n, w, h, t, tone)
    return len(mine)


def gone(planned, op, V, UV, T, box):
    """Triangles of a shape of case_auto (level coordinates) that are a leaf drawn anew. box: the cell of the leaves in the atlas."""
    out = np.zeros(len(T), bool)
    if not planned or not len(T):
        return out
    uv = UV[T].mean(1)
    uv[:, 1] = 1 - uv[:, 1]
    e = 1e-4
    out = (uv[:, 0] >= box[0] - e) & (uv[:, 0] <= box[2] + e) & (uv[:, 1] >= box[1] - e) & (uv[:, 1] <= box[3] + e)
    i = np.flatnonzero(out)
    if len(i):
        js = np.array(sorted(planned))
        d, _ = cKDTree(op.P[js]).query(V[T[i]].mean(1), distance_upper_bound=1.4)
        out[i[~np.isfinite(d)]] = False
    return out | rims(planned, op, V, T)


def rims(planned, op, V, T):
    """The narrow sides of the leaves that stood open: they are not on the cell of the leaves, and where the new leaf hangs at another angle
    or the front alone is gone they stay as a dark outline on the wall (Caslano, 2026-12-31)."""
    out = np.zeros(len(T), bool)
    js = np.array([j for j in sorted(planned) if planned[j][2]], int)
    if not len(js):
        return out
    c = V[T].mean(1)
    r = 0.5 * float(np.hypot(op.S[js, 0], op.S[js, 1]).max()) + 0.1
    near, _ = cKDTree(op.P[js]).query(c, distance_upper_bound=r)
    i = np.flatnonzero(np.isfinite(near))
    if not len(i):
        return out
    _, k = cKDTree(op.P[js]).query(c[i], k=min(4, len(js)))
    for m in np.reshape(k, (len(i), -1)).T:
        j = js[m]
        d = V[T[i]] - op.P[j][:, None]
        e = np.stack([-op.N[j][:, 1], op.N[j][:, 0]], 1)
        across = np.abs(d[..., 0] * e[:, None, 0] + d[..., 1] * e[:, None, 1])
        depth = (d * op.N[j][:, None]).sum(2)
        out[i] |= ((across < op.S[j, 0][:, None] / 2 + 0.006) & (np.abs(d[..., 2]) < op.S[j, 1][:, None] / 2 + 0.006)
                   & (depth > -0.045) & (depth < 0.01)).all(1)
    return out


# ------------------------------------------------------------------ pieces of stone and paint
class Pieces:
    """Boxes and strips on a wall, on a cell of the atlas."""

    def __init__(self, H, uv_of, atlas):
        self.H, self.uv, self.atlas = H, uv_of, atlas

    def quads(self, cell, P, uv, tone, level, shade=1.0):
        """P (k, 4, 3), uv in metres (k, 4, 2), each moved into the cell."""
        P, uv = np.asarray(P, float), np.asarray(uv, float)
        U, C = self.uv(cell, uv, tone, shade, P)
        self.H.out.block(self.atlas, P, U, C, level)

    def box(self, o, e, n, u0, u1, z0, z1, d, tone, cell="granite", level=1, sides=True, far=False, under=False):
        """A block on the wall: o on the wall, along e, up, d m out."""
        up = np.array([0, 0, 1.0])
        p = lambda u, z, dd: o + e * u + up * z + n * dd
        k = max(1, math.ceil((u1 - u0) / 1.9))
        us = np.linspace(u0, u1, k + 1)
        F = [(p(a, z0, d), p(b, z0, d), p(b, z1, d), p(a, z1, d)) for a, b in zip(us[:-1], us[1:])]
        FU = [((0, 0), (b - a, 0), (b - a, z1 - z0), (0, z1 - z0)) for a, b in zip(us[:-1], us[1:])]
        for lv in (level,) if not far else (3,) if level == 1 else (level, 2):
            self.quads(cell, F, FU, tone, lv)
        if sides:
            S = [(p(a, z1, d), p(b, z1, d), p(b, z1, 0), p(a, z1, 0)) for a, b in zip(us[:-1], us[1:])]
            SU = [((0, 0), (b - a, 0), (b - a, d), (0, d)) for a, b in zip(us[:-1], us[1:])]
            self.quads(cell, S, SU, tone, 0, 1.05)
            S = [(p(u1, z0, d), p(u1, z0, 0), p(u1, z1, 0), p(u1, z1, d)), (p(u0, z0, 0), p(u0, z0, d), p(u0, z1, d), p(u0, z1, 0))]
            SU = [((0, 0), (d, 0), (d, min(z1 - z0, 1.9)), (0, min(z1 - z0, 1.9)))] * 2
            self.quads(cell, S, SU, tone, 0, 0.85)
            if under:
                S = [(p(a, z0, 0), p(b, z0, 0), p(b, z0, d), p(a, z0, d)) for a, b in zip(us[:-1], us[1:])]
                self.quads(cell, S, [((0, 0), (b - a, 0), (b - a, d), (0, d)) for a, b in zip(us[:-1], us[1:])], tone, 0, 0.55)


def contrast(wall, key):
    """The tone of a painted surround: paler than a coloured wall, darker than a white one."""
    w = np.asarray(wall, float)
    if w.min() > 178:
        return tuple(w * (0.80, 0.78, 0.73))
    return tuple(np.clip(w * 0.25 + np.array((236, 230, 214)) * 0.75, 0, 245))


def dress(H, X, old, rich, wall, atlas):
    """The strokes on one house (house_parts.House, before its own dress()). old: built before 1946; wall: its tone."""
    B = Pieces(H, H.kit.piece, atlas)
    key, cnt = H.key, H.count
    P, N, S, K = H.op[:4]
    K = np.array([str(k) for k in K])
    stone = STONE[int(_u(key, "stone") * len(STONE))]
    lou = K == "louvre"
    lou = lou if lou.any() else np.zeros(len(K), bool)
    board = np.array([bool(v) for v in H.op[5]]) if len(H.op) > 5 else np.zeros(len(K), bool)          # windows with shutters drawn by house_looks.redraw
    H.portals = set()
    count = lambda k: cnt.__setitem__(k, cnt.get(k, 0) + 1)
    # doors
    for i in np.flatnonzero([k.startswith("door") for k in K])[:4]:
        n, (w, h) = N[i], S[i]
        e = np.array([-n[1], n[0], 0.0])
        low = P[i][2] - h / 2
        g = H.ground(*(P[i] + n * 0.6)[:2])
        if low - g > 1.2 or h < 1.7:
            continue
        k = f"{key}:{P[i][0]:.1f}:{P[i][1]:.1f}"
        o = P[i] - n * 0.035
        o = np.array([o[0], o[1], low])
        if (old or H.kind in ("palazzo", "village", "rustico")) and H.kind != "shed" and w < 1.9:
            a, j = w / 2 + 0.09, 0.20
            top = o + [0, 0, h]
            R = w / 2 + 0.02
            arch = (_u(k, "arch") < 0.55 and H.wall_at(top + [0, 0, R + 0.45] + n * 0.005, n) and H.wall_at(top + e * (a + j) + [0, 0, .3], n)
                    and H.wall_at(top - e * (a + j) + [0, 0, .3], n) and H.free(top + [0, 0, R / 2 + .25], n, w + 0.5, R + 0.35, i))
            foot = min(0.0, g - low) - 0.05
            for s in (-1, 1):
                u0, u1 = sorted((s * a, s * (a + j)))
                B.box(o, e, n, u0, u1, foot, h + (0.02 if arch else 0.09), 0.065, stone)
            if arch:
                H.portals.add(int(i))
                m = 9
                c = top + [0, 0, 0.09]
                B.box(top, e, n, -a, a, 0.0, 0.09, 0.05, stone, sides=False)
                t = np.linspace(0, math.pi, m + 1)
                r0, r1 = R, R + 0.29
                at = lambda r, x, d: c + e * (r * math.cos(x)) + np.array([0, 0, r * math.sin(x)]) + n * d
                F = [(at(r0, x, .065), at(r1, x, .065), at(r1, y, .065), at(r0, y, .065)) for x, y in zip(t[:-1], t[1:])]
                L = (r0 + r1) / 2 * math.pi / m
                B.quads("granite", F, [((0, 0), (r1 - r0, 0), (r1 - r0, L), (0, L))] * m, stone, 1)
                O = [(at(r1, x, .065), at(r1, x, 0), at(r1, y, 0), at(r1, y, .065)) for x, y in zip(t[:-1], t[1:])]
                I = [(at(r0, x, .01), at(r0, x, .065), at(r0, y, .065), at(r0, y, .01)) for x, y in zip(t[:-1], t[1:])]
                B.quads("granite", O + I, [((0, 0), (.06, 0), (.06, L), (0, L))] * (2 * m), stone, 0, 0.7)
                B.box(c, e, n, -0.11, 0.11, r0 - 0.03, r1 + 0.05, 0.10, stone)                     # the keystone
                G = [(c + n * .012, at(r0, x, .012), at(r0, y, .012), at(r0, y, .012)) for x, y in zip(t[:-1], t[1:])]
                H.kit.glass(H.out, np.array(G), 1)
                for x in (math.pi / 4, math.pi / 2, 3 * math.pi / 4):                             # the bars of the fanlight
                    d = np.array([-math.sin(x)]) * .02
                    q = lambda r, s_, x=x: at(r, x, .03) + (e * -math.sin(x) + np.array([0, 0, math.cos(x)])) * s_
                    B.quads("granite", [(q(.05, -.018), q(r0, -.018), q(r0, .018), q(.05, .018))], [((0, 0), (r0, 0), (r0, .03), (0, .03))], (70, 62, 54), 0)
                count("arch")
            elif H.wall_at(top + [0, 0, .4] + n * 0.005, n):
                B.box(top, e, n, -a - j, a + j, 0.09, 0.33, 0.07, stone)
                B.box(top, e, n, -a - j - .07, a + j + .07, 0.33, 0.40, 0.14, stone, under=True)
                count("lintel")
        things(H, X, o, e, n, w, h, g, k, old, i)
    # surrounds
    paint = contrast(wall, key)
    band = _u(key, "surround")
    share = 0.97 if old else 0.80
    if band < share and H.kind not in ("shed", "rustico"):
        tone = stone if old and _u(key, "stonebands") < 0.65 else paint
        for i in np.flatnonzero([k.startswith("window") for k in K]):
            n, (w, h) = N[i], S[i]
            e = np.array([-n[1], n[0], 0.0])
            d = P[lou] - P[i]
            beside = ((np.abs(d[:, 2]) < 0.5) & (np.abs(d @ e) < w * 1.25) & (np.abs(d @ n) < 0.3)).any() if lou.any() else False
            beside = beside or board[i]
            c = P[i] - n * 0.035
            a, b = w / 2 + FRAME, h / 2 + FRAME
            if not H.free(P[i], n, w + 2 * BAND, h + 0.2, i) and not beside:
                continue
            if not (H.wall_at(c + e * (a + BAND) + n * .005, n) and H.wall_at(c - e * (a + BAND) + n * .005, n)):
                continue
            if beside:                                          # narrow: the leaves hang JAMB further out
                top = H.wall_at(c + [0, 0, b + .25], n)
                for s in (-1, 1):
                    u0, u1 = sorted((s * a, s * (a + JAMB)))
                    B.box(c, e, n, u0, u1, -b, b, BAND_OUT, tone)
                if top:
                    B.box(c, e, n, -a - JAMB, a + JAMB, b, b + 0.15, BAND_OUT, tone, under=True)
                count("surround")
                continue
            for s in (-1, 1):
                u0, u1 = sorted((s * a, s * (a + BAND)))
                B.box(c, e, n, u0, u1, -b, b, BAND_OUT, tone, "lime")
            if H.wall_at(c + [0, 0, b + BAND + .1], n):
                B.box(c, e, n, -a - BAND, a + BAND, b, b + BAND, BAND_OUT, tone, "lime")
                if old:
                    B.box(c, e, n, -a - BAND - .05, a + BAND + .05, b + BAND, b + BAND + .06, 0.11, tone, "lime", under=True)
            count("surround")
    if rich:
        courses(H, B, wall)


def courses(H, B, wall):
    """The ground floor in bands of cut stone, up to the string course under the first floor."""
    from house_parts import at_height, planes, without
    P, N, S, K = H.op[:4]
    win = np.array([str(k).startswith("window") for k in K], bool)
    if win.sum() < 4:
        return
    lv = np.sort(P[win][:, 2] - S[win][:, 1] / 2)
    rows = [float(np.median(g)) for g in np.split(lv, np.flatnonzero(np.diff(lv) > 1.2) + 1) if len(g) >= 2]
    if len(rows) < 2:
        return
    w = np.asarray(wall, float)
    tone = tuple(w * 0.35 + np.array((196, 190, 176)) * 0.65)
    for s in planes(H.t, H.n):
        tt, n = H.t[s], H.n[s].mean(0)
        n = np.array([n[0], n[1], 0.0]) / math.hypot(n[0], n[1])
        e = np.array([-n[1], n[0], 0.0])
        if np.ptp(tt @ e) < 2.0:
            continue
        o = float(np.median(tt.reshape(-1, 3) @ n))
        u = tt @ e
        gs = [H.ground(*(n * (o + .5) + e * x)[:2]) for x in np.linspace(u.min(), u.max(), 5)]
        top = [z for z in rows if z > max(gs) + 2.6]
        if not top or tt[:, :, 2].max() < top[0] + 1.5:
            continue
        top = top[0] - 0.72
        near = np.flatnonzero((N @ n > 0.9) & (np.abs(P @ n - o) < 0.5))
        z = top - COURSE
        while z > min(gs) - COURSE and z > tt[:, :, 2].min():
            holes = [(P[i] @ e - S[i][0] / 2 - .30, P[i] @ e + S[i][0] / 2 + .30) for i in near
                     if P[i][2] - S[i][1] / 2 - .12 < z + COURSE and P[i][2] + S[i][1] / 2 + (1.05 if i in H.portals else .42 if str(K[i]).startswith("door") else .3) > z]
            for a, b in without(at_height(tt, e, z + COURSE / 2), holes):
                B.box(n * o, e, n, a, b, z + JOINT, z + COURSE, COURSE_OUT, tone, "lime", far=True)
            z -= COURSE
        H.count["courses"] = H.count.get("courses", 0) + 1


def things(H, X, o, e, n, w, h, g, k, old, i):
    """What stands beside a door: o its foot on the wall, g the ground before it."""
    if o[2] - g > 0.6 or H.kind == "shed":
        return
    def spot(u, out, need):
        c = o + e * u + n * 0.035
        p = o + e * u + n * out
        z = H.ground(*p[:2])
        if abs(z - g) > 0.35 or not H.wall_at(np.array([c[0], c[1], z + 0.9]), n) or not H.free(np.array([c[0], c[1], z + need[1] / 2]), n, need[0], need[1], i):
            return None
        if X.roads is not None and X.roads.query(p[:2])[0] < 3.4 or H.roofed.share(np.array([(p + n * 1.2)[:2]])) > 0.5:
            return None
        return np.array([p[0], p[1], z])
    done = lambda kind: H.count.__setitem__(kind, H.count.get(kind, 0) + 1)
    u = _u(k, "pots")
    sides = (-1, 1) if u < 0.30 else (-1,) if u < 0.42 else (1,) if u < 0.54 else ()
    for s in sides:
        p = spot(s * (w / 2 + 0.62), 0.36, (0.6, 1.2))
        if p is not None:
            f = 0.85 + 0.4 * _u(f"{k}:{s}", "size")
            H.put("pot", p, e, -n, (0, 0, 1), (f, f, f), {"clay": POT[int(_u(k, "pot") * len(POT))], "leaf": ((116, 140, 86), (134, 150, 96), (98, 122, 84))[int(_u(k, "leaf") * 3)]})
    s = 1 if _u(k, "side") < 0.5 else -1
    v = _u(k, "more")
    if v < 0.16:
        p = spot(s * (w / 2 + 1.75), 0.36, (1.3, 1.1))
        if p is not None:
            for d in (-.33, .33):
                H.put("bin", p + e * d, e, -n, (0, 0, 1), (1, 1, 1), {"paint": ((58, 74, 60), (66, 68, 70), (52, 56, 58))[int(_u(f"{k}{d}", "bin") * 3)]})
    elif v < 0.34 and H.kind in ("village", "rustico", "villa"):
        p = spot(s * (w / 2 + 1.9), 0.30, (1.5, 0.8))
        if p is not None:
            H.put("bench", p, e, -n, (0, 0, 1), (1, 1, 1), {"stone": (150, 148, 142)})


# ------------------------------------------------------------------ parts drawn here
def _box(x0, x1, y0, y1, z0, z1, c, a=1.0, foot=0.7):
    p = lambda x, y, z: (x, y, z)
    q = [[p(x0, y0, z0), p(x1, y0, z0), p(x1, y0, z1), p(x0, y0, z1)], [p(x1, y0, z0), p(x1, y1, z0), p(x1, y1, z1), p(x1, y0, z1)],
         [p(x0, y1, z0), p(x0, y0, z0), p(x0, y0, z1), p(x0, y1, z1)], [p(x0, y0, z1), p(x1, y0, z1), p(x1, y1, z1), p(x0, y1, z1)]]
    s = [foot, foot, 1, 1]
    return [(f, c, [a * v for v in s] if i < 3 else [a] * 4) for i, f in enumerate(q)]


def parts():
    """{name: [(corners (4, 3), class, occlusion of the corners)]}: x along the wall, y into it, z up, as the parts from Blender."""
    out = {}
    # a pot with a shrub: a ring of ten sides, earth, a rough ball of leaves
    q, m = [], 10
    t = np.linspace(0, 2 * math.pi, m + 1)
    ring = lambda r, z, x: (r * math.cos(x), r * math.sin(x), z)
    for x, y in zip(t[:-1], t[1:]):
        for r0, z0, r1, z1, a0, a1 in ((.17, 0, .235, .36, .55, .95), (.262, .36, .262, .43, .9, 1.0)):
            q.append(([ring(r0, z0, x), ring(r0, z0, y), ring(r1, z1, y), ring(r1, z1, x)], "clay", [a0, a0, a1, a1]))
        q.append(([ring(.262, .43, x), ring(.262, .43, y), ring(.2, .40, y), ring(.2, .40, x)], "clay", [1, 1, .4, .4]))
    rng = np.random.default_rng(12)
    lat = np.linspace(-0.42 * math.pi, 0.5 * math.pi, 7)
    R = 0.40 * (1 + 0.16 * rng.standard_normal((7, m)).clip(-1.6, 1.6))
    R[-1] = 0.42
    at = lambda i, j: (R[i, j % m] * math.cos(lat[i]) * math.cos(t[j % m]), R[i, j % m] * math.cos(lat[i]) * math.sin(t[j % m]), 0.86 + 1.18 * R[i, j % m] * math.sin(lat[i]))
    for i in range(6):
        a0, a1 = .42 + .1 * i, .42 + .1 * (i + 1)
        for j in range(m):
            q.append(([at(i, j), at(i, j + 1), at(i + 1, j + 1), at(i + 1, j)], "leaf", [a0, a0, a1, a1]))
    out["pot"] = q
    out["bin"] = _box(-.24, .24, -.27, .27, .05, .92, "paint") + _box(-.26, .26, -.30, .29, .92, 1.0, "paint", 1.15, 1.0)
    out["bench"] = _box(-.7, .7, -.2, .2, .38, .47, "stone", 1.1, 0.8) + _box(-.6, -.42, -.15, .2, 0, .38, "stone", .8, .5) + _box(.42, .6, -.15, .2, 0, .38, "stone", .8, .5)
    return out


def leaf_cell(size):
    """(colour, roughness, normal map) of a hedge seen near: pointed leaves over each other, light grey-green, tinted by the vertices."""
    from PIL import Image, ImageDraw, ImageFilter
    rng = np.random.default_rng(7)
    im = Image.new("L", (size, size), 58)
    d = ImageDraw.Draw(im)
    for k in range(5200):
        v = int(70 + 160 * (k / 5200) ** 1.3 * rng.uniform(.75, 1.1))
        x, y, a, L = rng.uniform(0, size), rng.uniform(0, size), rng.uniform(0, 2 * math.pi), rng.uniform(20, 38)
        c, s = math.cos(a), math.sin(a)
        w = L * .3
        P = [(x - c * L, y - s * L), (x - s * w, y + c * w), (x + c * L, y + s * L), (x + s * w, y - c * w)]
        d.polygon(P, fill=min(v, 250))
        d.line([P[0], P[2]], fill=min(v + 25, 255), width=2)
    g = np.asarray(im.filter(ImageFilter.GaussianBlur(0.8)), np.float32) / 255
    nm = np.full((size, size, 3), (0.5, 0.5, 1.0), np.float32)
    nm[..., 0] -= (np.roll(g, -1, 1) - np.roll(g, 1, 1)) * 0.6
    nm[..., 1] += (np.roll(g, -1, 0) - np.roll(g, 1, 0)) * 0.6
    return g[..., None] * np.array([1.0, 1.06, 0.92], np.float32).clip(0, 1.06), np.full((size, size), 0.6, np.float32), np.clip(nm, 0, 1)


# ------------------------------------------------------------------ more windows
def depth_at(tt, nn, e, u, z):
    """How far out the wall of these triangles is at (u, z); None where there is none."""
    a, b, c = (np.c_[tt[:, i] @ e, tt[:, i, 2]] for i in range(3))
    d = tt @ nn
    f = lambda p, q: (q[:, 0] - p[:, 0]) * (z - p[:, 1]) - (q[:, 1] - p[:, 1]) * (u - p[:, 0])
    w = np.stack([f(b, c), f(c, a), f(a, b)], 1)
    k = np.flatnonzero(((w >= -1e-6).all(1) | (w <= 1e-6).all(1)) & (np.abs(w.sum(1)) > 1e-6))
    return float((w[k[0]] * d[k[0]]).sum() / w[k[0]].sum()) if len(k) else None


def gaps(X, t, n, ops, key, window, planes, at_height, without):
    """Windows in the wide empty parts of the fronts of a house (its upright walls t, n) that have windows. window: house_looks.window.
    -> [(middle, direction, size)] of the new ones."""
    op = X.op
    K, P, N, S = np.array([str(k) for k in op.K[ops]]), op.P[ops], op.N[ops], op.S[ops]
    win = np.array([k.startswith("window") for k in K], bool)
    if win.sum() < 2:
        return []
    lou, rol = K == "louvre", K == "roller"
    lou = lou | op.board[ops]
    sh = tone_of(op, ops, key) if lou.sum() >= 2 else None
    bl = tuple(int(v) for v in np.median(op.C[ops][rol], 0)) if rol.any() else None
    style = dict(sh=sh, blind=bl, frame=(232, 230, 224), sill=(150, 148, 142))
    new, done = [], []
    for s in sorted(planes(t, n), key=lambda s: -np.linalg.norm(np.cross(t[s][:, 1] - t[s][:, 0], t[s][:, 2] - t[s][:, 0]), axis=1).sum()):
        tt, nn = t[s], n[s].mean(0)
        nn = np.array([nn[0], nn[1], 0.0]) / math.hypot(nn[0], nn[1])
        e = np.array([-nn[1], nn[0], 0.0])
        o = float(np.median(tt.reshape(-1, 3) @ nn))
        # a front is seldom quite plane: its two triangles lie in planes of their own (the ochre house at Magliaso kept its blank wall for that)
        if any(m @ nn > 0.985 and abs(o - q) < 0.3 for m, q in done):
            continue
        done.append((nn, o))
        tt = t[(n @ nn > 0.985) & (np.abs(t @ nn - o).max(1) < 0.35)]
        if not len(tt):
            continue
        on = (N @ nn > 0.95) & (np.abs(P @ nn - o) < 0.3)
        mine = np.flatnonzero(on & win)
        if not len(mine) or np.ptp(tt @ e) < GAP + 1.5:
            continue
        w, h = float(np.clip(np.median(S[mine][:, 0]), 0.7, 1.3)), float(np.clip(np.median(S[mine][:, 1]), 0.9, 1.5))
        side = w / 2 + (w / 2 + 0.14 if sh else 0.12)
        low = np.sort(P[mine][:, 2] - S[mine][:, 1] / 2)
        rows = [float(np.median(g)) for g in np.split(low, np.flatnonzero(np.diff(low) > 1.2) + 1)]
        half = S[:, 0] / 2 * np.where(op.board[ops], 2, 1)
        col = [(P[i] @ e - half[i] - .1, P[i] @ e + half[i] + .1) for i in np.flatnonzero(on & (win | lou))]
        mid = rows[len(rows) // 2] + h / 2
        for a, b in without(at_height(tt, e, mid), col):
            k = f"{key}:{nn[0]:.1f}:{nn[1]:.1f}:{a:.0f}"
            if b - a < GAP or _u(k, "gap") < 0.12:
                continue
            m = max(1, int((b - a + 0.6) / 3.3))
            for j in range(m):
                uc = a + (b - a) * (j + 0.5) / m
                base = nn * o + e * uc
                if X.roofed.share(np.array([(base + nn * d + e * v)[:2] for d in (1.2, 2.4, 3.4) for v in (-w / 2, w / 2)])) > 0.1:
                    continue
                g = max(X.ground(*(base + nn * .6 + e * v)[:2]) for v in (-w / 2, w / 2))
                for z in rows:
                    ends = at_height(tt, e, z + h + 0.3), at_height(tt, e, z - 0.15)
                    if z < g + 0.85 or not all(any(x < uc - side and uc + side < y for x, y in r) for r in ends):
                        continue
                    hit = on & (np.abs(P @ e - uc) < half + side + .1) & (np.abs(P[:, 2] - z - h / 2) < (S[:, 1] + h) / 2 + .3)
                    bal = any(q[1] @ nn > .9 and abs((q[0] - base) @ nn) < 2.5 and abs(q[0] @ e - uc) < q[2] / 2 + side and z - 0.35 < q[0][2] < z + h + 0.2 for q in op.bal)
                    if hit.any() or bal:
                        continue
                    out = [depth_at(tt, nn, e, uc + x, z + y) for x in (-w / 2, w / 2) for y in (0, h)]
                    if None in out or max(out) - min(out) > 0.08:
                        continue
                    at = nn * max(out) + e * uc
                    c = np.array([at[0], at[1], z])
                    window(c + nn * 0.004, nn, w, h, style, f"{k}:{j}:{z:.1f}")
                    new.append((c + [0, 0, h / 2] + nn * 0.034, nn, (w, h), "window_s" if sh else "window"))
    return new
