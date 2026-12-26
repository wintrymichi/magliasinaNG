"""The line of the Monte Tamaro gondola from Rivera to Alpe Foppa (step "tamaro_linea"): ropes, lattice pylons where
OpenStreetMap has them (way 26428742), four-seat cabins on both tracks; the middle and the top station are houses the
level has already. It crosses two zones (ti_0_2, ti_0_1): each writes the same pieces, a few hundred metres each, into
the "landmarks" group, whose objects the streaming level keeps whole and shows from afar (ticino/region.py takes each
piece from the zone it stands in). Heights of the ground at the pylons: dati/cabinovia_tamaro.json, from both zones."""
import json
import math
import os
import sys

import bng
import numpy as np
from breno import Frame
from case_kit import Mesh
from config import LEVEL_NAME

GAUGE = 4.4                               # m between the two ropes
SAG = 0.018                               # of a span
EVERY = 84.0                              # m between two cabins of a track
ROADS = (2, 3)                            # the spans over the motorway and the street beside it: 9 m free under a cabin
PIECE = 230.0                             # m of the line in one shape
FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dati", "cabinovia_tamaro.json")
FRAME = Frame((0.0, 0.0), (1.0, 0.0))
MAT = "lm_tamaro"
GALV, ROPE, DARK = (150, 156, 158), (52, 54, 56), (38, 46, 54)
BODY = [(150, 62, 120), (186, 60, 66), (226, 170, 46), (52, 110, 178)]
GROUP = "tamaro"


def line():
    """[(x, y, ground)], from the valley up, and the places of the stations in it."""
    return json.load(open(FILE, encoding="utf-8"))


def supports(D):
    """(points of the rope over each support, is it a station)."""
    P = np.array(D["points"], float)
    st = set(D["stations"])
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P[:, :2], axis=0), axis=1))]
    z = np.array([P[i, 2] + (4.07 if i in st else 11.0) for i in range(len(P))])
    z[1] = P[1, 2] + 6.6                                          # the low one on the lawn before the station
    G = np.array(D["profile"], float)                             # [(distance, ground)] every few metres
    for _ in range(60):                                           # the pylons as tall as the ground between them asks
        done = True
        for i in range(len(P) - 1):
            t = (G[:, 0] - L[i]) / (L[i + 1] - L[i])
            k = (t > 0.08) & (t < 0.92)
            if not k.any():
                continue
            s = L[i + 1] - L[i]
            rope = z[i] + (z[i + 1] - z[i]) * t[k] - 4 * SAG * s * t[k] * (1 - t[k])
            free = np.minimum(12.5 if i in ROADS else 8.0, 3.0 + 0.13 * np.abs(G[k, 0][:, None] - L[sorted(st)]).min(1))   # low where it runs into a station
            need = (free - (rope - G[k, 1])).max()
            if need > 0.05:
                for j in (i, i + 1):
                    if j not in st and j != 1 and z[j] - P[j, 2] < 34:
                        z[j] += min(need, 1.5)
                        done = False
        if done:
            break
    return np.c_[P[:, :2], z], P[:, 2], sorted(st), L


def cabin(m, p, axis, mat, col=BODY[0]):
    """A four-seat cabin hanging from the rope point p."""
    e = np.array([axis[0], axis[1]], float)
    e /= np.linalg.norm(e)
    f = np.array([-e[1], e[0]])
    W = m.F.W
    z = p[2]
    prof = [(-3.55, 0.52, 0.56, col), (-3.05, 0.74, 0.70, col), (-2.6, 0.78, 0.72, DARK), (-1.95, 0.70, 0.66, (222, 222, 218)), (-1.72, 0.5, 0.5, (222, 222, 218))]
    ring = [[W(p[0] + a * l * e[0] + b * w * f[0], p[1] + a * l * e[1] + b * w * f[1], z + h) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for h, l, w, _ in prof]
    c = W(p[0], p[1], z - 2.6)
    for r0, r1, q in zip(ring[:-1], ring[1:], prof[:-1]):
        for i in range(4):
            j = (i + 1) % 4
            P = [r0[i], r0[j], r1[j], r1[i]]
            m.quad(mat, P, _out(P, c), [(0, 0)] * 4, q[3])
    m.quad(mat, ring[0], (0, 0, -1), [(0, 0)] * 4, DARK)
    m.quad(mat, ring[-1], (0, 0, 1), [(0, 0)] * 4, (214, 214, 210))
    m.tube(mat, [W(*p[:2], z - 1.75), W(p[0] + 0.12 * f[0], p[1] + 0.12 * f[1], z - 0.05)], 0.045, GALV, 4)
    m.tube(mat, [W(*(p[:2] - 0.42 * e), z + 0.02), W(*(p[:2] + 0.42 * e), z + 0.02)], 0.09, DARK, 4)


def _out(P, c):
    n = np.cross(P[1] - P[0], P[2] - P[0])
    return n if n @ (np.mean(P, 0) - c) > 0 else -n


def pylon(m, x, y, z0, z, axis):
    """A lattice mast with its cross arm and the batteries of wheels."""
    e = np.array(axis, float) / np.hypot(*axis)
    f = np.array([-e[1], e[0]])
    h = z - z0
    foot, head = min(1.0 + h * 0.03, 1.5), 0.42
    w = lambda t: foot + (head - foot) * t
    at = lambda a, b, t: np.array([x + w(t) * (a * e[0] + b * f[0]), y + w(t) * (a * e[1] + b * f[1]), z0 + t * (h - 0.35)])
    K = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    for a, b in K:
        lo = at(a, b, 0) - np.array([0, 0, 0.8])
        m.tube(MAT, [lo, at(a, b, 1)], 0.075, GALV, 4)
    n = max(2, round(h / 2.6))
    for i in range(n):
        for j in range(4):
            p, q = K[j], K[(j + 1) % 4]
            a, b = (p, q) if (i + j) % 2 else (q, p)
            m.tube(MAT, [at(*a, i / n), at(*b, (i + 1) / n)], 0.04, GALV, 3)
            m.tube(MAT, [at(*p, (i + 1) / n), at(*q, (i + 1) / n)], 0.035, GALV, 3)
    g = GAUGE / 2
    top = np.array([x, y, z - 0.55])
    F = np.array([*f, 0.0])
    E = np.array([*e, 0.0])
    m.tube(MAT, [top - (g + 0.5) * F, top + (g + 0.5) * F], 0.16, GALV, 5)
    m.tube(MAT, [top - g * F + (0, 0, 1.5), top + g * F + (0, 0, 1.5)], 0.05, GALV, 4)
    for s in (-1, 1):
        c = top + s * g * F
        m.tube(MAT, [c, c + (0, 0, 1.5)], 0.06, GALV, 4)
        m.tube(MAT, [c - 1.5 * E + (0, 0, 0.3), c + 1.5 * E + (0, 0, 0.3)], 0.11, (112, 118, 120), 4)
        for k in np.linspace(-1.3, 1.3, 5):                       # the wheels under the rope
            q = c + k * E + (0, 0, 0.42)
            m.tube(MAT, [q - 0.05 * F, q + 0.05 * F], 0.15, DARK, 6)


def pieces(D=None):
    """[(name, origin, solid Mesh, decor Mesh)] of the whole line."""
    S, G, st, L = supports(D or line())
    n = math.ceil(L[-1] / PIECE)
    out = [(Mesh(FRAME), Mesh(FRAME)) for _ in range(n)]
    which = lambda s: min(n - 1, int(s / L[-1] * n))
    ax = lambda i: S[min(i + 1, len(S) - 1), :2] - S[max(i - 1, 0), :2]
    side = []
    for i in range(len(S)):
        a = ax(i) / np.hypot(*ax(i))
        side.append(np.array([-a[1], a[0], 0.0]) * GAUGE / 2)
    for i in range(len(S) - 1):
        k = max(2, math.ceil((L[i + 1] - L[i]) / 14.0))
        t = np.linspace(0, 1, k + 1)
        for q in (-1, 1):
            P = S[i] + (S[i + 1] - S[i]) * t[:, None] + q * (side[i] + (side[i + 1] - side[i]) * t[:, None])
            P[:, 2] -= 4 * SAG * (L[i + 1] - L[i]) * t * (1 - t)
            for a, b, u in zip(P[:-1], P[1:], t):
                out[which(L[i] + u * (L[i + 1] - L[i]))][1].tube(MAT, [a, b], 0.035, ROPE, 3)
            s = EVERY * (0.35 if q < 0 else 0.85)
            while s < L[-1] - 14:
                f = (s - L[i]) / (L[i + 1] - L[i])
                if 0 <= f < 1 and min(abs(s - w) for w in L) > 3.2 and min(abs(s - L[w]) for w in st) > 24:
                    p = S[i] + (S[i + 1] - S[i]) * f + q * (side[i] + (side[i + 1] - side[i]) * f)
                    p[2] -= 4 * SAG * (L[i + 1] - L[i]) * f * (1 - f)
                    cabin(out[which(s)][1], p, S[i + 1, :2] - S[i, :2], MAT, BODY[int(s / EVERY) % len(BODY)])
                s += EVERY
    for i in range(1, len(S)):
        m = out[which(L[i])][0]
        if i not in st:                                       # the two stations up there are houses of the level
            pylon(m, S[i, 0], S[i, 1], G[i], S[i, 2], ax(i))
    res = []
    for k, (m, d) in enumerate(out):
        s = (k + 0.5) / n * L[-1]
        c = np.array([np.interp(s, L, S[:, j]) for j in range(3)])
        res.append((f"tamaro_{k:02d}", np.round(c, 1), m, d))
    return res


def linea_step(root, report=None):
    """Write the line into the level: nothing outside its two zones, nothing twice."""
    import luoghi
    lv = f"levels/{LEVEL_NAME}"
    rel = f"art/shapes/landmarks/{GROUP}"
    if not luoghi.places("tamaro_linea") or os.path.isdir(os.path.join(root, *lv.split("/"), *rel.split("/"))):
        print("tamaro_linea: not in this level, or there already: nothing done", flush=True)
        return None
    zi = bng.LevelFiles(root)
    new, items, tri = {}, [], 0
    tmp = os.path.join(root, *lv.split("/"), *rel.split("/"))
    os.makedirs(tmp)
    for name, o, m, d in pieces():
        for mesh, suf, solid in ((m, "", True), (d, "_funi", False)):
            if not mesh.parts:
                continue
            mb = mesh.builder(o)
            tri += mb.triangle_count()
            mb.write_dae(os.path.join(tmp, name + suf + ".dae"), name=name + suf, origin=o, detail=2, orient=False)
            t = bng.tsstatic(f"/{lv}/{rel}/{name}{suf}.dae", o, collision=solid)
            t["__parent"] = "landmarks"
            items.append(t)
    bng.write_materials(os.path.join(tmp, "main.materials.json"), [bng.material(MAT, base_color=(1, 1, 1, 1), roughness=0.5, metallic=0.2, vert_color=True, ground_type="METAL")])
    text = lambda rows: ("\n".join(json.dumps(x, separators=(",", ":")) for x in rows) + "\n").encode("utf-8")
    top, own = f"{lv}/main/MissionGroup/items.level.json", f"{lv}/main/MissionGroup/landmarks/items.level.json"
    rows = lambda f: [json.loads(q) for q in zi.read(f).decode("utf-8").splitlines() if q.strip()] if f in zi.NameToInfo else []
    groups = rows(top)
    if "landmarks" not in {x.get("name") for x in groups}:
        groups.append({"name": "landmarks", "class": "SimGroup", "persistentId": bng.pid(), "__parent": "MissionGroup"})
        new[top] = text(groups)
    new[own] = text(rows(own) + items)
    for f, data in new.items():
        p = os.path.join(root, *f.split("/"))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        if os.path.exists(p):
            os.remove(p)                                          # the level can be a hard-linked copy
        with open(p, "wb") as h:
            h.write(data)
    print(f"tamaro_linea: {len(items)} pieces, {tri} triangles", flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        with open(report, "w") as h:
            json.dump({"pieces": len(items), "triangles": tri}, h)
    return 0


if __name__ == "__main__":
    linea_step(sys.argv[1])
