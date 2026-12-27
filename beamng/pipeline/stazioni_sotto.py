"""What lies under a hand-made station (stazioni_ticino.py): its floors stay the highest thing there.

A station lays new floors (platforms, ramps, the island of the buses) over the level of the survey, and the ground, the
yards, the paths, the pavements and the low walls of the old platforms stood up to 0.4 m out of them (Mendrisio, platform 1,
2026-12-23). A Deck is one floor: its outline in the station's frame and its height. clear() then

- lowers the terrain: every vertex of a terrain square that a deck touches goes under the deck (the triangles between them
  too, so nothing comes up at the deck's edge), nothing is ever raised;
- cuts the paved surfaces, their paint and wear and the terrain skin along the deck's outline (the triangles are clipped, not
  dropped by their centre, or the edge would be a row of teeth); where the old surface stood higher than the deck, a small
  face closes the step from the deck up to it;
- takes the low walls (the old platform edges) out of the deck and the 0.5 m round it.

The railway, the buildings, the props and whatever passes over (HIGH) or well under (LOW) a deck are not touched.
Works on the Collada of the build and on the .cdae of a finished zone (stazioni_ticino.refit()). Only stazioni_ticino.py calls it, which
does nothing in the Malcantone.
"""
import json
import os
import re
import sys
import numpy as np
import shapely
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
import bng
from stazione_ponte_tresa import Terrain

SURFACES = ("roads/surfaces", "roads/sidewalks", "level_objects/terrain_skin")
PAINT = ("roads/markings",)
WALLS = ("walls",)
HIGH, LOW = 0.8, 1.5            # a surface up to HIGH over the deck and LOW under it is the old floor of the place
WALL_HIGH, WALL_ROUND = 0.6, 0.5
UNDER_IN, UNDER_EDGE = 0.15, 0.10   # the terrain under the deck: vertices inside it, vertices just outside
STEEP = 0.2                     # slope of the flights of stairs and ramps that landings() looks for
CARVE_MAX = 2.0                 # ground higher than this over a deck is not a bump (a bridge ramp, a slope): left, reported
CLOSE_DOWN = 0.05
REACH = 700.0                   # a merged shape's position is the corner of its chunk


class Deck:
    """poly: the outline in the frame (u, v); z: a number, or z(u, v) for arrays."""

    def __init__(self, poly, z):
        self.poly = poly
        self._z = z

    def z(self, u, v):
        return self._z(np.asarray(u, float), np.asarray(v, float)) if callable(self._z) else np.full(np.shape(u), float(self._z))


# ------------------------------------------------------------------ cutting triangles
def _segments(g):
    for p in getattr(g, "geoms", [g]):
        if p.geom_type == "MultiLineString":
            yield from _segments(p)
        elif p.geom_type in ("LineString", "LinearRing"):
            c = np.asarray(p.coords)
            yield from zip(c[:-1], c[1:])


def _tris(g):
    for p in getattr(g, "geoms", [g]):
        if p.geom_type == "Polygon" and p.area > 1e-6:
            for t in shapely.constrained_delaunay_triangles(p).geoms:
                yield np.asarray(t.exterior.coords)[:3]


def _area(p):
    """Twice the signed area of a triangle of plane points."""
    return (p[1][0] - p[0][0]) * (p[2][1] - p[0][1]) - (p[1][1] - p[0][1]) * (p[2][0] - p[0][0])


def cut(X, deck, wall=False, close=True, others=()):
    """The triangles X (k, 3, 5+): u, v, z and what else a corner carries (normal, uv, colour), cut along the outline of
    the deck. Returns (keep (k,) bool, new pieces (m, 3, c), the triangle each comes from (m,)). Column order: u, v, z,
    normal (3, frame axes), texture uv (2), colour. others: the outlines of the other decks: no step is closed towards them (the
    old surface goes there too, and the face would stand alone)."""
    keep = np.ones(len(X), bool)
    out, src = [], []
    D = deck.poly.buffer(getattr(deck, "round", WALL_ROUND), join_style="mitre") if wall else deck.poly
    hi, lo = (WALL_HIGH, 0.05) if wall else (HIGH, LOW)
    hi, lo, close = getattr(deck, "hi", hi), getattr(deck, "lo", lo), close and getattr(deck, "close", True)      # an exit cut in a slope (passaggi.py)
    if not len(X):
        return keep, np.zeros((0, 3, X.shape[2])), np.zeros(0, int)
    x0, y0, x1, y1 = D.bounds
    a, b = X[:, :, :2].min(1), X[:, :, :2].max(1)
    near = np.flatnonzero((b[:, 0] > x0) & (a[:, 0] < x1) & (b[:, 1] > y0) & (a[:, 1] < y1))
    inner = D.buffer(-0.003, join_style="mitre")                    # a vertical face ON the outline stays (cut() itself makes them)
    shapely.prepare(D)
    shapely.prepare(inner)
    e1, e2 = X[:, 1, :2] - X[:, 0, :2], X[:, 2, :2] - X[:, 0, :2]
    cr = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
    span = np.maximum(np.linalg.norm(b - a, axis=1), 1e-9)

    def fits(top_u, top_v, top_z):
        r = (top_z - deck.z(top_u, top_v)).max()
        return -lo < r < hi

    for i in near:
        t = X[i]
        if abs(cr[i]) > 2e-3 * span[i]:                          # a face with an area seen from above
            T = shapely.Polygon(t[:, :2])
            if not D.intersects(T):
                continue
            I = D.intersection(T)
            if I.area < 1e-5:
                continue
            M = np.linalg.inv(np.stack([e1[i], e2[i]], 1))

            def lift(p, t=t, M=M):
                w = (np.asarray(p)[:, :2] - t[0, :2]) @ M.T
                return np.column_stack([1 - w.sum(1), w]) @ t
            c = lift(shapely.get_coordinates(I))
            if not fits(c[:, 0], c[:, 1], c[:, 2]):
                continue
            keep[i] = False
            ccw = cr[i] > 0
            for p in _tris(T.difference(D)):
                q = lift(p)
                d = _area(p)
                out.append(q if (d > 0) == ccw else q[::-1])
                src.append(i)
            if not close or not ccw:
                continue
            for p, q in _segments(I.intersection(D.boundary)):
                if np.hypot(*(q - p)) < 1e-3:
                    continue
                n = np.array([-(q - p)[1], (q - p)[0]]) / np.hypot(*(q - p))      # towards the deck's inside
                if not D.contains(shapely.Point((p + q) / 2 + 1e-3 * n)):
                    p, q, n = q, p, -n
                if any(g.contains(shapely.Point((p + q) / 2 - 5e-3 * n)) for g in others):
                    continue
                top = lift([p, q])
                foot = deck.z(top[:, 0], top[:, 1]) - (1.2 if wall else CLOSE_DOWN)
                if not (top[:, 2] - deck.z(top[:, 0], top[:, 1]) > (-1.0 if wall else 0.005)).any():
                    continue
                low = top.copy()
                low[:, 2] = np.minimum(foot, top[:, 2] - 0.001)
                top[:, 3:6] = low[:, 3:6] = (*n, 0.0)
                low[:, 7] -= (top[:, 2] - low[:, 2]) / 4.0
                # seen from the inside of the deck, p is on the right: q low, p low, p top, q top turn left
                out += [np.stack([low[1], low[0], top[0]]), np.stack([low[1], top[0], top[1]])]
                src += [i, i]
        else:                                                     # a vertical face: along its line on the map
            P2 = t[:, :2]
            pair = max(((0, 1), (1, 2), (0, 2)), key=lambda k: np.hypot(*(P2[k[1]] - P2[k[0]])))
            o, d = P2[pair[0]], P2[pair[1]] - P2[pair[0]]
            L = np.hypot(*d)
            if L < 1e-3:
                if inner.contains(shapely.Point(o)) and fits(P2[:, 0], P2[:, 1], t[:, 2]):
                    keep[i] = False
                continue
            line = shapely.LineString([P2[pair[0]], P2[pair[1]]])
            if not inner.intersects(line):
                continue
            d = d / L
            iv = [sorted(((p - o) @ d, (q - o) @ d)) for p, q in _segments(inner.intersection(line))]
            if not iv:
                continue
            S = np.column_stack([(P2 - o) @ d, t[:, 2]])
            c2 = _area(S)
            if abs(c2) < 1e-9:
                continue
            T = shapely.Polygon(S)
            ceil = getattr(deck, "ceil", None)               # a covered way: only what stands between its floor and its ceiling goes
            foot = [float(deck.z(*(o + (s0 + s1) / 2 * d))) for s0, s1 in iv] if ceil else [0.0] * len(iv)
            box = shapely.unary_union([shapely.box(s0, f - 0.3 if ceil else S[:, 1].min() - 1, s1, f + ceil if ceil else S[:, 1].max() + 1)
                                       for (s0, s1), f in zip(iv, foot)])
            I = shapely.get_coordinates(T.intersection(box))
            if not len(I):
                continue
            uv = o + I[:, :1] * d
            if not ceil and not fits(uv[:, 0], uv[:, 1], I[:, 1]):
                continue
            keep[i] = False
            M = np.linalg.inv(np.stack([S[1] - S[0], S[2] - S[0]], 1))
            for p in _tris(T.difference(box)):
                w = (p - S[0]) @ M.T
                q = np.column_stack([1 - w.sum(1), w]) @ t
                out.append(q if (_area(p) > 0) == (c2 > 0) else q[::-1])
                src.append(i)
    return keep, np.array(out).reshape(-1, 3, X.shape[2]), np.array(src, int)


def landings(X, deck):
    """Which triangles belong to a stair or a ramp that comes down on the deck (the footbridge of Bellinzona): connected steep
    or vertical faces that climb over HIGH inside its outline. Cut under HIGH, such a flight would hang in the air."""
    x0, y0, x1, y1 = deck.poly.bounds
    out = np.zeros(len(X), bool)
    a, b = X[:, :, :2].min(1), X[:, :, :2].max(1)
    k = np.flatnonzero((b[:, 0] > x0) & (a[:, 0] < x1) & (b[:, 1] > y0) & (a[:, 1] < y1))
    if len(k):
        k = k[shapely.contains_xy(deck.poly, *X[k][:, :, :2].mean(1).T)]
    n = np.cross(X[k, 1, :3] - X[k, 0, :3], X[k, 2, :3] - X[k, 0, :3])
    k = k[np.hypot(n[:, 0], n[:, 1]) > STEEP * np.abs(n[:, 2])]
    if not len(k):
        return out
    c, ids = np.unique(np.round(X[k][:, :, :3].reshape(-1, 3), 2), axis=0, return_inverse=True)
    ids = ids.reshape(-1, 3)
    g = coo_matrix((np.ones(2 * len(k)), (np.r_[ids[:, 0], ids[:, 1]], np.r_[ids[:, 1], ids[:, 2]])), shape=(len(c), len(c)))
    lab = connected_components(g, directed=False)[1]
    over = c[:, 2] - deck.z(c[:, 0], c[:, 1])
    m, low = np.full(lab.max() + 1, -np.inf), np.full(lab.max() + 1, np.inf)
    np.maximum.at(m, lab, over)
    np.minimum.at(low, lab, over)
    out[k] = ((m > 2 * HIGH) & (low < HIGH))[lab[ids[:, 0]]]
    return out


def _cut_all(X, decks, wall, close):
    """cut() by every deck in turn: (rows of X kept (k,) bool, new pieces, the row of X each comes from)."""
    if not wall and len(X):
        lock = np.any([landings(X, d) for d in decks if not hasattr(d, "hi")] or [np.zeros(len(X), bool)], axis=0)
        for d in decks:                                      # not the steps that go on purpose (passaggi.py)
            if hasattr(d, "hi"):
                lock &= ~shapely.contains_xy(d.poly, *X[:, :, :2].mean(1).T)
        if lock.any():
            free = np.flatnonzero(~lock)
            kept, new, src = _cut_all(X[free], decks, wall, close)
            out = lock.copy()
            out[free[np.flatnonzero(kept)]] = True
            return out, new, free[src] if len(src) else src
    src = np.arange(len(X))
    old = np.ones(len(X), bool)
    for i, d in enumerate(decks):
        keep, new, s = cut(X, d, wall, close, [e.poly for j, e in enumerate(decks) if j != i])
        X = np.concatenate([X[keep], new])
        src, old = np.concatenate([src[keep], src[s]]), np.concatenate([old[keep], np.zeros(len(new), bool)])
    kept = np.zeros(src.max(initial=-1) + 1, bool)
    kept[src[old]] = True
    return kept, X[~old], src[~old]


# ------------------------------------------------------------------ shapes
_GEOM = re.compile(r"<geometry id=.*?</geometry>", re.S)
_TRI = re.compile(r'<triangles material="([^"]+)" count="\d+">(.*?)<p>([^<]*)</p>\s*</triangles>', re.S)
_FLOATS = re.compile(r'(<float_array id="([^"]+)" count=")\d+(">)([^<]*)(</float_array>)')
_INPUT = re.compile(r'<input semantic="(\w+)" source="#([^"]+)" offset="(\d+)"')
_SEM = ("VERTEX", "NORMAL", "TEXCOORD", "COLOR")


def _corner(F, X, N, U, C):
    """Corners (k, 3, 8 + colours) in the frame: u, v, z, normal in frame axes, texture uv, colour."""
    u, v = F.uv(X)
    return np.concatenate([np.stack([u, v, X[..., 2], N[..., :2] @ F.T, N[..., :2] @ F.N, N[..., 2]], -1), U, C], -1)


def _world(F, X):
    P = F.W(X[..., 0], X[..., 1], X[..., 2])
    N = np.concatenate([X[..., 3:4] * F.T + X[..., 4:5] * F.N, X[..., 5:6]], -1)
    return P, N / np.maximum(np.linalg.norm(N, axis=-1, keepdims=True), 1e-9), X[..., 6:8], X[..., 8:]


def cut_dae(text, pos, F, decks, wall=False, close=True):
    """(new text, triangles cut) of a Collada shape of bng.write_dae (every geometry: its far levels too)."""
    total = 0

    def geometry(g):
        nonlocal total
        s = g.group(0)
        arrays = {}
        for m in _FLOATS.finditer(s):
            arrays[m.group(2)] = m
        strides = {k: int(m.group(1)) for k in arrays
                   for m in [re.search(r'<accessor source="#%s"[^>]*stride="(\d+)"' % re.escape(k), s)] if m}
        val = {}

        def values(aid):
            if aid not in val:
                val[aid] = np.array(arrays[aid].group(4).split(), np.float64).reshape(-1, strides[aid])
            return val[aid]
        # source id -> its float array (positions through <vertices>)
        array_of = {m.group(1): m.group(2) for m in re.finditer(r'<source id="([^"]+)"[^>]*>\s*<float_array id="([^"]+)"', s)}
        for m in re.finditer(r'<vertices id="([^"]+)">\s*<input semantic="POSITION" source="#([^"]+)"', s):
            array_of[m.group(1)] = array_of[m.group(2)]
        added, blocks = {}, []
        for b in _TRI.finditer(s):
            inp = {sem: (array_of[so], int(o)) for sem, so, o in _INPUT.findall(b.group(2))}
            nin = len(_INPUT.findall(b.group(2)))
            idx = np.array(b.group(3).split(), np.int64).reshape(-1, 3, nin)
            if not len(idx):
                continue
            g3 = lambda sem, n, idx=idx, inp=inp: values(inp[sem][0])[idx[:, :, inp[sem][1]]][..., :n] if sem in inp else np.zeros((*idx.shape[:2], n))
            X = _corner(F, g3("VERTEX", 3) + pos, g3("NORMAL", 3), g3("TEXCOORD", 2), g3("COLOR", 4))
            kept, new, src = _cut_all(X, decks, wall, close)
            kept = np.concatenate([kept, np.zeros(len(X) - len(kept), bool)])
            if kept.all():
                continue
            total += int((~kept).sum())
            P, N, U, C = _world(F, new)
            rows = {"VERTEX": P - pos, "NORMAL": N, "TEXCOORD": U, "COLOR": C}
            ni = np.zeros((len(new), 3, nin), np.int64)
            for sem, (aid, o) in inp.items():
                add = added.setdefault(aid, [])
                first = len(values(aid)) + sum(map(len, add))
                row = rows[sem].reshape(-1, rows[sem].shape[-1])
                w = values(aid).shape[1]
                add.append(np.column_stack([row, np.zeros((len(row), max(0, w - row.shape[1])))])[:, :w])
                ni[:, :, o] = first + np.arange(len(row)).reshape(-1, 3)
            I = np.concatenate([idx[kept], ni])
            blocks.append((b.span(), "" if not len(I) else '<triangles material="%s" count="%d">%s<p>%s</p></triangles>'
                           % (b.group(1), len(I), b.group(2), " ".join(map(str, I.ravel())))))
        if not blocks:
            return s
        edits = list(blocks)
        for aid, rows in added.items():
            if not sum(map(len, rows)):
                continue
            m = arrays[aid]
            R = np.concatenate(rows)
            n = len(values(aid)) + len(R)
            txt = " ".join("%.5f" % x for x in R.ravel())
            edits.append((m.span(), f"{m.group(1)}{n * strides[aid]}{m.group(3)}{m.group(4)} {txt}{m.group(5)}"))
            a = re.search(r'(<accessor source="#%s" count=")\d+' % re.escape(aid), s)
            edits.append((a.span(), a.group(1) + str(n)))
        for (i, j), t in sorted(edits, reverse=True):
            s = s[:i] + t + s[j:]
        return s
    return _GEOM.sub(geometry, text), total


def _cdae_cut():
    d = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "ticino")
    if d not in sys.path:
        sys.path.append(d)
    import cdae_cut
    return cdae_cut


def cut_cdae(path, pos, F, decks, wall=False, close=True):
    """cut_dae() on a compiled shape of a finished zone, written back in place. Returns the triangles cut."""
    cc = _cdae_cut()
    d, col, levels = cc.read(path)
    total, out, masks = 0, [], []
    for size, P, T, TM, N, U, C in levels:
        Cf = np.zeros((len(P), 0)) if C is None else C.astype(np.float64)
        X = _corner(F, P[T].astype(np.float64) + pos, N[T].astype(np.float64), U[T].astype(np.float64), Cf[T])
        kept, new, src = _cut_all(X, decks, wall, close)
        kept = np.concatenate([kept, np.zeros(len(X) - len(kept), bool)])
        total += int((~kept).sum())
        W, Nn, Un, Cn = _world(F, new)
        k = len(P)
        T2 = np.concatenate([T[kept], k + np.arange(3 * len(new)).reshape(-1, 3)])
        TM2 = np.concatenate([TM[kept], TM[src]])
        o = np.argsort(TM2, kind="stable")
        out.append((size, np.concatenate([P, (W - pos).reshape(-1, 3).astype(P.dtype)]), T2[o], TM2[o],
                    np.concatenate([N, Nn.reshape(-1, 3).astype(N.dtype)]), np.concatenate([U, Un.reshape(-1, 2).astype(U.dtype)]),
                    None if C is None else np.concatenate([C, np.clip(np.round(Cn.reshape(-1, C.shape[1])), 0, 255).astype(C.dtype)])))
    if total:
        if not any(len(L[2]) for L in out):
            return -1                                       # nothing left of the shape
        for i, L in enumerate(out):                         # an emptied level keeps a triangle of no area (cdae_cut)
            if not len(L[2]):
                out[i] = (L[0], L[1], np.repeat(levels[i][2][:1, :1], 3, 1), levels[i][3][:1], *L[4:])
        masks = [np.ones(len(L[2]), bool) for L in out]
        cc.write_kept(d, col, out, masks, path)
    return total


def shapes(zi, lv, groups, box):
    """(group, items file, object, shape name, position) of the shapes of `groups` whose chunk may reach the box."""
    x0, y0, x1, y1 = box
    for f in zi.namelist():
        if not f.startswith(f"{lv}/main/MissionGroup/") or not f.endswith("/items.level.json"):
            continue
        group = f.split("/MissionGroup/")[1].rsplit("items.level.json", 1)[0].strip("/")
        if group not in groups:
            continue
        for l in zi.read(f).decode("utf-8").splitlines():
            o = json.loads(l) if l.strip() else {}
            sn = o.get("shapeName", "").lstrip("/")
            if o.get("class") != "TSStatic" or sn not in zi.NameToInfo or not sn.endswith((".dae", ".cdae")):
                continue
            if any(abs(x) > 1e-6 for x in (o.get("rotationMatrix") or [1, 0, 0, 0, 1, 0, 0, 0, 1])[1:4]):
                continue
            p = np.asarray(o.get("position", [0, 0, 0]), np.float64)
            if p[:2].any() and not (x0 - REACH < p[0] < x1 + REACH and y0 - REACH < p[1] < y1 + REACH):
                continue
            yield group, f, o, sn, p


def _top_tris(zi, sn, pos):
    """(k, 3, 3) of the finest level of a shape, in the level."""
    if sn.endswith(".cdae"):
        P, T, _ = _cdae_cut().read_top(zi.path(sn))
        return np.zeros((0, 3, 3)) if P is None else P[T] + pos
    s = zi.read(sn).decode("utf-8")
    g = _GEOM.search(s)
    m = _FLOATS.search(g.group(0)) if g else None
    if not m:
        return np.zeros((0, 3, 3))
    V = np.array(m.group(4).split(), np.float64).reshape(-1, 3)
    L = [np.array(b.group(3).split(), np.int64).reshape(-1, 3, len(_INPUT.findall(b.group(2))))[:, :, 0] for b in _TRI.finditer(g.group(0))]
    return V[np.concatenate(L)] + pos if L else np.zeros((0, 3, 3))


class Top:
    """top(x, y): the height of the old floor there: the highest paved surface up to `over` above the terrain, or it."""

    def __init__(self, root, lv, box, over=1.0):
        zi = bng.LevelFiles(root)
        self.ter = Terrain(zi, lv)
        self.over = over
        self.ter.keep_original((box[0] - 3, box[1] - 3, box[2] + 3, box[3] + 3))
        L = [np.zeros((0, 3, 3))]
        for _, _, _, sn, p in shapes(zi, lv, SURFACES[:2], box):
            X = _top_tris(zi, sn, p)
            a, b = X[:, :, :2].min(1), X[:, :, :2].max(1)
            L.append(X[(b[:, 0] > box[0]) & (a[:, 0] < box[2]) & (b[:, 1] > box[1]) & (a[:, 1] < box[3])])
        X = np.concatenate(L)
        e, f = X[:, 1, :2] - X[:, 0, :2], X[:, 2, :2] - X[:, 0, :2]
        self.cr = e[:, 0] * f[:, 1] - e[:, 1] * f[:, 0]
        k = self.cr > 1e-6
        self.X, self.e, self.f, self.cr = X[k], e[k], f[k], self.cr[k]

    def __call__(self, x, y):
        g = self.ter.height(x, y)
        p = np.array([x, y]) - self.X[:, 0, :2]
        a = (p[:, 0] * self.f[:, 1] - p[:, 1] * self.f[:, 0]) / self.cr
        b = (self.e[:, 0] * p[:, 1] - self.e[:, 1] * p[:, 0]) / self.cr
        k = (a >= -1e-6) & (b >= -1e-6) & (a + b <= 1 + 1e-6)
        z = self.X[k, 0, 2] + a[k] * (self.X[k, 1, 2] - self.X[k, 0, 2]) + b[k] * (self.X[k, 2, 2] - self.X[k, 0, 2])
        z = z[z < g + self.over]
        return max(g, float(z.max())) if len(z) else g


# ------------------------------------------------------------------ the level
def _bounds(F, poly, grow=0.0):
    c = shapely.get_coordinates(poly.buffer(grow))
    P = F.W(c[:, 0], c[:, 1], 0)[:, :2]
    return (*P.min(0), *P.max(0))


def lower_terrain(ter, F, decks):
    """The terrain (stazione_ponte_tresa.Terrain) under the decks. Returns (vertices lowered, deepest, left alone)."""
    n, deep, left = set(), 0.0, 0
    for d in decks:
        x0, y0, x1, y1 = _bounds(F, d.poly, 2 * ter.sq)
        x0, y0 = max(x0, ter.x0 + 2 * ter.sq), max(y0, ter.y0 + 2 * ter.sq)              # a platform past the zone's edge
        x1, y1 = min(x1, ter.x0 + (ter.n - 3) * ter.sq), min(y1, ter.y0 + (ter.n - 3) * ter.sq)
        if x1 <= x0 or y1 <= y0:
            continue
        rs, cs, X, Y, H = ter.window((x0, y0, x1, y1))
        U, V = F.uv(np.stack([X, Y], -1))
        q = np.stack([np.stack([A[:-1, :-1], A[:-1, 1:], A[1:, 1:], A[1:, :-1]], -1) for A in (U, V)], -1)
        shapely.prepare(d.poly)
        hit = shapely.intersects(d.poly, shapely.polygons(q))
        touch = np.zeros(H.shape, bool)
        for a, b in ((0, 0), (0, 1), (1, 0), (1, 1)):
            touch[a:a + hit.shape[0], b:b + hit.shape[1]] |= hit
        cap = d.z(U, V) - np.where(shapely.contains_xy(d.poly, U, V), UNDER_IN, UNDER_EDGE)
        m = touch & (H > cap + ter.maxh / 65535)                 # one step of the .ter: a second run changes nothing
        most = getattr(d, "carve", CARVE_MAX)                    # a floor dug into a slope on purpose (mogno.py)
        left += int((m & (H > cap + most)).sum())
        m &= H <= cap + most
        if m.any():
            deep = max(deep, float((H - cap)[m].max()))
            ter.set(rs, cs, cap, m)
            r, c = np.nonzero(m)
            n.update(zip((r + rs.start).tolist(), (c + cs.start).tolist()))
    return len(n), deep, left


PUT_OFF = None      # swap_buildings.py makes it a list: the cuts of shapes that only stand in for a compiled one, see cut_put_off()


def cut_put_off(root):
    """The cuts that clear() put off, done to the compiled shapes themselves (swap_buildings.py: a cut makes new triangles,
    which a stand-in cannot carry back). Returns {compiled shape: triangles cut}."""
    out = {}
    for sn, pos, F, decks, kw in PUT_OFF or []:
        p = os.path.join(root, sn[:-4] + ".cdae")
        if not os.path.exists(p):                                # the step took it out whole
            continue
        k = cut_cdae(p, pos, F, decks, **kw)
        out[sn[:-4] + ".cdae"] = out.get(sn[:-4] + ".cdae", 0) + abs(k)
        if k < 0:
            os.remove(p)
    return {k: v for k, v in out.items() if v}


def clear(root, lv, F, decks, name="", terrain=True):
    """Lower the terrain and cut the old surfaces under `decks` in the level folder. Returns the counts. terrain=False: the
    step has shaped the ground itself (aeroporto.py)."""
    if not decks:
        return {}
    zi = bng.LevelFiles(root)
    ter = Terrain(zi, lv)
    n, deep, left = lower_terrain(ter, F, decks) if terrain else (0, 0.0, 0)
    stats = {"terrain_vertices": n, "terrain_deepest": round(deep, 2), "terrain_left": left, "cut": {}}
    if n:
        _replace(zi.path(ter.name), bytes(ter.data))
    stats["cut"], gone = {}, {}
    box = _bounds(F, shapely.unary_union([d.poly for d in decks]), 1.0)
    for group, f, o, sn, pos in list(shapes(zi, lv, SURFACES + PAINT + WALLS, box)):
        kw = dict(wall=group in WALLS, close=group not in PAINT)
        if sn.endswith(".cdae"):
            k = cut_cdae(zi.path(sn), pos, F, decks, **kw)
            empty = k < 0
        elif PUT_OFF is not None and os.path.exists(zi.path(sn)[:-4] + ".cdae"):
            PUT_OFF.append((sn, pos, F, decks, kw))
            continue
        else:
            s, k = cut_dae(zi.read(sn).decode("utf-8"), pos, F, decks, **kw)
            empty = k and "<triangles" not in s
            if k and not empty:
                _replace(zi.path(sn), s.encode("utf-8"))
        if k:
            stats["cut"][sn.rsplit("/", 1)[1]] = k
        if empty:
            gone.setdefault(f, set()).add(sn)
    for f, names in gone.items():
        rows = [l for l in zi.read(f).decode("utf-8").splitlines() if l.strip()
                and json.loads(l).get("shapeName", "").lstrip("/") not in names]
        _replace(zi.path(f), ("\n".join(rows) + "\n").encode("utf-8"))
        for sn in names:
            os.remove(zi.path(sn))
    print(f"{name or 'station'}: under its {len(decks)} floors {n} terrain vertices lowered (up to {deep:.2f} m, "
          f"{left} left), old surfaces cut {stats['cut']}", flush=True)
    return stats


def _replace(path, data):
    """A new file in place of the old one (never into it: the level can be a copy made of hard links)."""
    with open(path + ".part", "wb") as f:
        f.write(data)
    os.replace(path + ".part", path)
