"""The windows and doors that are still flat pictures (part of house_looks, 2026-12-31).

case_auto dressed a part of the houses; the others kept the quads of the openings atlas (bld_openings) with the painted boards that facade_relief.py
put before them: about half of the houses of a zone, michi's street at Magliaso among them. find() reads those quads and says what each shows. The
step then draws windows, blinds, shutters and doors as for every other house, and takes the quads and their boards away."""
import re

import numpy as np
from scipy.spatial import cKDTree

import bld_textures
import case_auto as ca
import cdae

SMALLEST = 0.35             # m
_R = []


def _rects():
    if not _R:
        r = ca.fr.bt.pack(ca._atlas()[0])
        W, H = ca.fr.bt.ATLAS
        names = list(r)
        _R.extend((names, np.array([[r[k][0] / W, 1 - (r[k][1] + r[k][3]) / H, (r[k][0] + r[k][2]) / W, 1 - r[k][1] / H] for k in names])))
    return _R


def find(job):
    """The openings of one shape: [(middle of the glass on the picture, direction, (w, h), kind, colour of the shutters or None, closed, lit,
    name, middle and size of the whole picture)]. job: (file, place, corners)."""
    f, pos, corners = job
    names, R = _rects()
    d = cdae.read(f)
    mats = [re.sub(r"__[0-9a-f]{8}$", "", m["name"]) for m in d["materials"]]
    on = [i for i, m in enumerate(mats) if m in ("bld_openings", "bld_openings_lit")]
    out = []
    for m in cdae.finest_meshes(d) if on else ():
        V, N, UV, _, T, M = corners(m)
        k = np.isin(M, on)
        T, M = T[k], M[k]
        V = V.astype(float) + pos
        i = 0
        while i + 1 < len(T):
            v = np.unique(np.round(V[np.r_[T[i], T[i + 1]]], 3), axis=0, return_index=True)[1]
            if M[i] != M[i + 1] or len(v) != 4:
                i += 1
                continue
            v = np.r_[T[i], T[i + 1]][np.sort(v)]
            q, uv = V[v], UV[v].astype(float)
            n = N[T[i][0]].astype(float)
            i += 2
            if abs(n[2]) > 0.3:
                continue
            uv[:, 1] = 1 - uv[:, 1]
            hit = None
            for w in (uv, np.c_[uv[:, 0], 1 - uv[:, 1]]):                # (cdae stores 1 - v)
                c = (w - np.floor(w.mean(0))).mean(0)
                h = np.flatnonzero(((R[:, :2] - 1e-4 <= c) & (c <= R[:, 2:] + 1e-4)).all(1))
                r = np.ptp(w, axis=0)
                h = [j for j in h if abs(r[0] - (R[j, 2] - R[j, 0])) < 0.1 * r[0] + 1e-3 and np.abs(w.min(0) - np.floor(w.mean(0)) - R[j, :2]).max() < 2e-3]
                if h:
                    hit = names[h[0]]
                    break
            if hit is None:
                continue
            kind, info = ca.classify(hit)
            if kind not in ("win", "tall", "door", "garage"):
                continue
            n = np.array([n[0], n[1], 0.0]) / np.hypot(n[0], n[1])
            e = np.array([-n[1], n[0], 0.0])
            c = (q.min(0) + q.max(0)) / 2
            u = (q - c) @ e
            w, h = np.ptp(u), np.ptp(q[:, 2])
            x0, x1, z0, z1 = ca.glass_frac(hit) if kind != "garage" else (0, 1, 0, 1)
            if min(w, h) < SMALLEST:
                continue
            sh = None
            if "sh" in info:
                s = [k for k in sorted(bld_textures.SHUTTER, key=len, reverse=True) if f"_{k}" in hit]
                sh = tuple(int(255 * v) for v in bld_textures.SHUTTER[s[0]]) if s else (120, 122, 118)
            p = c + e * ((x0 + x1) / 2 - 0.5) * w + np.array([0, 0, ((z0 + z1) / 2 - 0.5) * h])
            out.append((p, n, (w * (x1 - x0), h * (z1 - z0)), kind, sh, bool(info.get("closed")), mats[M[i - 2]].endswith("_lit"), hit, c, (w, h)))
    return out


def _on_one(x, G, tree):
    """Whether the opening x lies on one of the garage doors G."""
    for j in tree.query_ball_point(x[0], 6.0) if G else ():
        g = G[j]
        d = g[0] - x[0]
        if g[1] @ x[1] > 0.95 and abs(d @ g[1]) < 0.3 and abs(d @ np.array([-g[1][1], g[1][0], 0])) < (g[2][0] + x[2][0]) / 2 - 0.1 and abs(d[2]) < (g[2][1] + x[2][1]) / 2 - 0.1:
            return True
    return False


class Set:
    """The openings found, added to house_looks.Openings: op.own (number in op -> number here, else -1)."""

    def __init__(self, op, found, region_has):
        F = [x for f in found for x in f]
        F = [x for x in F if not region_has(x[0])]
        # no window where a garage door is drawn too
        G = [x for x in F if x[3] == "garage"]
        tree = cKDTree(np.array([g[0] for g in G])) if G else None
        F = [x for x in F if x[3] == "garage" or not _on_one(x, G, tree)]
        F = even_rows(F, op.bal)
        self.F = F
        self.used = np.zeros(len(F), bool)
        n = len(op.P)
        op.own = np.r_[np.full(n, -1), np.arange(len(F))]
        op.board = np.r_[np.zeros(n, bool), np.array([x[4] is not None for x in F], bool)]
        if F:
            K = {"win": "window0", "tall": "window0", "door": "door", "garage": "garage"}
            op.P = np.r_[op.P, np.array([x[0] for x in F])]
            op.N = np.r_[op.N, np.array([x[1] for x in F])]
            op.S = np.r_[op.S, np.array([x[2] for x in F], float)]
            op.C = np.r_[op.C, np.array([x[4] or (255, 255, 255) for x in F], op.C.dtype if len(op.C) else np.uint8)]
            op.K = np.r_[op.K.astype("U12"), np.array([K[x[3]] for x in F], "U12")]

    def boxes(self, used):
        """(middles, directions, sizes) of the pictures of the openings drawn anew."""
        F = [self.F[i] for i in used]
        return np.array([x[8] for x in F]).reshape(-1, 3), np.array([x[1] for x in F]).reshape(-1, 3), np.array([x[9] for x in F], float).reshape(-1, 2)


def even_rows(F, balconies):
    """The pictures with French windows that hang among ordinary ones and open on nothing made as tall as those, their tops where they
    were: the modules of the plain fronts come in any order, and a tall one here and there put the sills of a front out of line (the tall
    house at Melide, michi 2027-01-01). One with a balcony under it stays. F: (middle, direction, (width, height), kind, ...)."""
    i = [k for k, x in enumerate(F) if x[3] in ("win", "tall")]
    if len(i) < 3:
        return F
    P, N, S = (np.array([F[k][c] for k in i], float) for c in (0, 1, 2))
    tall = S[:, 1] > 1.9
    tree = cKDTree(P)
    bal = cKDTree(np.array([b[0] for b in balconies])) if len(balconies) else None
    out = list(F)
    for a in np.flatnonzero(tall):
        d = P - P[a]
        near = np.array(tree.query_ball_point(P[a], 15.0))
        near = near[~tall[near] & (N[near] @ N[a] > 0.97) & (np.abs(d[near] @ N[a]) < 0.3)]
        if len(near) < 2:
            continue
        foot = P[a] - [0, 0, S[a, 1] / 2]
        if bal is not None and any(abs(balconies[b][0][2] - foot[2]) < 0.7 and balconies[b][1] @ N[a] > 0.9
                                   and abs((balconies[b][0] - foot) @ [-N[a][1], N[a][0], 0]) < balconies[b][2] / 2 + 0.3 for b in bal.query_ball_point(foot, 6.0)):
            continue
        h = float(np.median(S[near, 1]))
        x = F[i[a]]
        out[i[a]] = (P[a] + [0, 0, (S[a, 1] - h) / 2], x[1], (x[2][0], h), *x[3:])
    return out


def on_pictures(boxes, tree, P):
    """Which triangles P (k, 3, 3) lie in the box of a picture (its boards stand up to 7 cm out)."""
    C, N, S = boxes
    out = np.zeros(len(P), bool)
    if tree is None or not len(P):
        return out
    c = P.mean(1)
    d, near = tree.query(c, k=min(6, len(C)), distance_upper_bound=3.0)
    for D, j in zip(d.reshape(len(P), -1).T, near.reshape(len(P), -1).T):
        ok = np.flatnonzero(np.isfinite(D) & ~out)
        if not len(ok):
            continue
        j = j[ok]
        q = P[ok] - C[j][:, None]
        n = N[j]
        e = np.c_[-n[:, 1], n[:, 0], np.zeros(len(n))]
        a = np.abs(np.einsum("tcd,td->tc", q, e)) < (S[j, :1] / 2 + 0.12)
        b = np.einsum("tcd,td->tc", q, n)
        z = np.abs(q[..., 2]) < S[j, 1:] / 2 + 0.12
        out[ok] |= (a & z & (b > -0.08) & (b < 0.16)).all(1)
    return out
