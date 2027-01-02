"""Slits between the walls of a building closed (part of house_looks, for zones that are finished).

citta.py writes the walls of a town house anew, one plane at a time, and gathers survey triangles up to 8 cm off a plane into it: where the
front steps, the return then ends some centimetres beside its neighbour and a slit runs up the whole building; the sky shows through
(michi's picture of Lugano, 2026-12-31; about 2,000 places in ti_1_0). The survey's own walls have a few such slits too. Here every
upright wall edge that nothing continues gets a strip to the nearest wall within REACH, in the material and colour of its own wall.
Only the finest detail level: from 200 m on a slit is thinner than a pixel."""
import numpy as np
import shapely

import cdae

TOUCH = 0.032           # m: nearer than this the walls meet (the flat window frames of citta.py stand 2.5 cm off their wall)
REACH = 0.35            # m: the widest slit; wider ones are meant (a passage, a recess)
TALL = 2.0              # m: a shorter edge is a piece of trim
STEP = 1.0              # m between the heights looked at
MEET = 0.006            # m: the same as TOUCH for wall against wall when the slits are closed; 1 to 3 cm show as a black line on a white tower
LEAN = 0.1              # m a metre: so far may a free edge lean when the slits are closed (a wall that lost one of its two triangles ends in a slope)
BEND = 0.008            # m: so far may the far side of a slit stand off the straight side of its strip
WALLS = ("bld_plaster", "bld_stone", "bld_panel", "bld_brick")
SOLID = WALLS + ("bld_ashlar", "mp_citta_atlas", "mp_citta_lit", "mp_citta_glass")


def edges(P, wall, lean=0.0):
    """The upright edges of the wall triangles P (k, 3, 3) that only one triangle has: (low (n, 3), high (n, 3), triangle, corners)."""
    q = np.round(P / 0.005).astype(np.int64)
    pairs = ((0, 1), (1, 2), (2, 0))
    a, b = (np.concatenate([q[:, p[i]] for p in pairs]) for i in (0, 1))
    A, B = (np.concatenate([P[:, p[i]] for p in pairs]) for i in (0, 1))
    ca, cb = (np.repeat([p[i] for p in pairs], len(P)) for i in (0, 1))
    own = np.tile(np.arange(len(P)), 3)
    tall = np.abs(A[:, 2] - B[:, 2])
    k = (np.hypot(*(A - B)[:, :2].T) < np.maximum(0.03, lean * tall)) & (tall > TALL)
    turn = a[:, 2] > b[:, 2]
    a, b = np.where(turn[:, None], b, a)[k], np.where(turn[:, None], a, b)[k]
    if not len(a):
        return None
    _, inv, cnt = np.unique(np.c_[a, b], axis=0, return_inverse=True, return_counts=True)
    A, B, own, ca, cb, turn = A[k], B[k], own[k], ca[k], cb[k], turn[k]
    f = (cnt[inv.ravel()] == 1) & wall[own]
    lo, hi = np.where(turn[:, None], B, A)[f], np.where(turn[:, None], A, B)[f]
    return lo, hi, own[f], np.where(turn, cb, ca)[f], np.where(turn, ca, cb)[f]


def section(P, z):
    """Where the plane at height z cuts the triangles P: ((k, 2, 2), which are cut)."""
    A, c = np.zeros((len(P), 2, 2)), np.zeros(len(P), int)
    for i, j in ((0, 1), (1, 2), (2, 0)):
        p, r = P[:, i], P[:, j]
        d = r[:, 2] - p[:, 2]
        flat = np.abs(d) < 1e-9
        t = np.where(flat, -1.0, (z - p[:, 2]) / np.where(flat, 1.0, d))
        w = np.flatnonzero((t >= 0) & (t <= 1) & (c < 2))
        A[w, c[w]] = (p + (r - p) * t[:, None])[w, :2]
        c[w] += 1
    return A, c == 2


def find(P, wall, touch=TOUCH, lean=0.0):
    """The strips that close the walls P (level coordinates; wall: which triangles may get one):
    [(triangle, its corner low, its corner high, plan of the edge, plan of the other side at z0 and at z1 (2, 2), z0, z1)]."""
    n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    ln = np.linalg.norm(n, axis=1)
    up = np.flatnonzero((ln > 1e-6) & (np.abs(n[:, 2]) < 0.1 * ln))
    if not len(up):
        return []
    P, met = P[up], np.where(wall[up], touch, TOUCH)
    e = edges(P, wall[up], lean)
    if e is None or not len(e[0]):
        return []
    lo, hi, own, cl, ch = e
    S, at = [], []
    for i, (a, b) in enumerate(zip(lo, hi)):
        m = max(2, int((b[2] - a[2]) / STEP))
        t = (np.arange(m) + 0.5) / m
        S.append(a + (b - a) * t[:, None])
        at.append(np.full(m, i))
    S, at = np.concatenate(S), np.concatenate(at)
    tree = shapely.STRtree(shapely.linestrings(P[:, :, :2]))
    s, t = tree.query(shapely.points(S[:, :2]), predicate="dwithin", distance=REACH)
    k = (t != own[at[s]]) & (P[t, :, 2].min(1) <= S[s, 2]) & (P[t, :, 2].max(1) >= S[s, 2])
    s, t = s[k], t[k]
    A, ok = section(P[t], S[s, 2])
    d = A[:, 1] - A[:, 0]
    q = S[s, :2] - A[:, 0]
    w = np.clip((q * d).sum(1) / np.maximum((d * d).sum(1), 1e-12), 0, 1)
    Q = A[:, 0] + d * w[:, None]
    v = Q - S[s, :2]
    r = np.hypot(*v.T)
    ok &= r < REACH
    closed = np.zeros(len(S), bool)
    closed[s[ok & (r < met[t])]] = True
    # not back over the wall itself: the far side of a narrow pier is no neighbour
    back = P[own].mean(1)[:, :2] - lo[:, :2]
    back /= np.maximum(np.linalg.norm(back, axis=1, keepdims=True), 1e-9)
    ok &= (v * back[at[s]]).sum(1) < 0.3 * r
    s, Q, r = s[ok], Q[ok], r[ok]
    o = np.lexsort((r, s))
    s, Q = s[o], Q[o]
    first = np.r_[True, s[1:] != s[:-1]] if len(s) else np.zeros(0, bool)
    to = np.full((len(S), 2), np.nan)
    to[s[first]] = Q[first]
    to[closed] = np.nan
    out, seen = [], set()
    for i in np.unique(at[np.isfinite(to[:, 0])]):
        rows = np.flatnonzero(at == i)
        a, b, m = lo[i], hi[i], len(rows)
        j = 0
        while j < m:
            if np.isnan(to[rows[j], 0]):
                j += 1
                continue
            e, side = j, np.tile(to[rows[j]], (2, 1))
            while e + 1 < m and np.hypot(*(to[rows[e + 1]] - to[rows[e]])) < 0.05:          # (nan is not less)
                u = np.arange(e + 2 - j)                                                    # the far side may lean: a slit as a wedge is usual
                fit = np.polyfit(u, to[rows[j:e + 2]], 1)
                if np.abs(u[:, None] * fit[0] + fit[1] - to[rows[j:e + 2]]).max() > BEND:
                    break
                e += 1
                side = np.array([fit[1] - fit[0] / 2, fit[1] + fit[0] * (len(u) - 0.5)])
            z0, z1 = (a[2] + (b[2] - a[2]) * x / m for x in (j, e + 1))
            mid = side.mean(0)
            foot = a[:2] + (b[:2] - a[:2]) * (j + e + 1) / (2 * m)                              # the edge itself, half way up
            key = (frozenset((tuple(np.round(foot / 0.04).astype(int)), tuple(np.round(mid / 0.04).astype(int)))), round(z0))
            if key not in seen:
                seen.add(key)
                out.append((int(up[own[i]]), int(cl[i]), int(ch[i]), a[:2], side, z0, z1))
            j = e + 1
    return out


def add(m, rows):
    """New triangles in a decoded mesh. rows: [(points (4, 3) in the mesh's frame, uv (4, 2) as stored, the vertex to copy, material)]."""
    a = cdae.mesh_arrays(m)
    nv = m["verts"][0]
    P = np.concatenate([r[0] for r in rows]).astype("<f4")
    UV = np.concatenate([r[1] for r in rows]).astype("<f4")
    src = np.repeat([r[2] for r in rows], 4)
    N = []
    for p, *_ in rows:
        n = np.cross(p[1] - p[0], p[3] - p[0])
        N.append(np.tile(n / max(np.linalg.norm(n), 1e-9), (4, 1)))
    N = np.concatenate(N).astype("<f4")
    T = np.concatenate([np.array([[0, 2, 1], [0, 3, 2]]) + nv + 4 * i for i in range(len(rows))])      # stored the other way round
    new = dict(verts=P, tverts=UV, norms=N, tangents=cdae.tangents(P, UV, N, T - nv).astype("<f4"))
    for name in ("verts", "tverts", "tverts2", "colors", "norms", "encodedNorms", "tangents"):
        n, size, data = m[name]
        if n:
            more = new[name].tobytes() if name in new else np.frombuffer(data, np.uint8).reshape(n, size)[src].tobytes()
            m[name] = (n + len(src), size, data + more)
    prims = [tuple(map(int, p)) for p in a["primitives"]] + [
        (a["indices"].size + 6 * i, 6, cdae.PRIM_TRIANGLES | cdae.PRIM_INDEXED | int(r[3])) for i, r in enumerate(rows)]
    idx = a["indices"].astype("<u4")
    tris, out, k = np.concatenate([idx, T.ravel().astype("<u4")]), [], 0
    parts = []
    for f in dict.fromkeys(p[2] for p in prims):                                                     # one primitive a material, as before
        c = np.concatenate([tris[s:s + n] for s, n, g in prims if g == f])
        parts.append(c)
        out.append((k, len(c), f))
        k += len(c)
    m["indices"] = (k, 4, np.concatenate(parts).tobytes())
    m["primitives"] = (len(out), 12, np.array(out, "<i4").tobytes())
    m["vertsPerFrame"] = nv + len(src)


def close(d, pos, corners, plain):
    """The slits in the walls of a decoded shape closed; how many strips. corners, plain: house_looks' (mesh arrays, name of a material)."""
    names = [plain(m["name"]) for m in d["materials"]]
    solid = np.array([n.startswith(SOLID) for n in names] + [False])
    skin = np.array([n.startswith(WALLS) for n in names] + [False])
    meshes = cdae.finest_meshes(d)
    P, wall, of = [], [], []
    for k, m in enumerate(meshes):
        V, _, _, _, T, M = corners(m)
        j = np.flatnonzero(solid[M])
        P.append(V[T[j]].astype(float) + pos), wall.append(skin[M[j]]), of.append(np.c_[np.full(len(j), k), j])
    if not P or not sum(map(len, P)):
        return 0
    P, wall, of = np.concatenate(P), np.concatenate(wall), np.concatenate(of)
    rows = {}
    for t, cl, ch, a, b, z0, z1 in find(P, wall, MEET, LEAN):
        k, j = of[t]
        rows.setdefault(int(k), []).append((int(j), cl, ch, a, b, z0, z1))
    for k, todo in rows.items():
        m = meshes[k]
        V, N, UV, _, T, M = corners(m)
        new = []
        for j, cl, ch, a, b, z0, z1 in todo:
            v0, v1 = T[j, cl], T[j, ch]
            zl, zh = V[v0, 2] + pos[2], V[v1, 2] + pos[2]
            uv = [UV[v0] + (UV[v1] - UV[v0]) * (z - zl) / max(zh - zl, 1e-6) for z in (z0, z1)]
            e = (UV[v1] - UV[v0]) / max(zh - zl, 1e-6)                                               # the picture runs on round the corner
            own = [V[v0, :2] + (V[v1, :2] - V[v0, :2]) * (z - zl) / max(zh - zl, 1e-6) + pos[:2] for z in (z0, z1)]      # (the edge may lean too)
            along = [np.array([-e[1], e[0]]) * np.hypot(*(p - w)) for p, w in zip(b, own)]
            q = np.array([[*own[0], z0], [*b[0], z0], [*b[1], z1], [*own[1], z1]]) - pos
            u = np.array([uv[0], uv[0] + along[0], uv[1] + along[1], uv[1]])
            out = np.cross(q[1] - q[0], q[3] - q[0]) @ N[v0]
            if out < 0:
                q, u = q[[1, 0, 3, 2]], u[[1, 0, 3, 2]]
            new.append((q, u, int(v0), int(M[j])))
        add(m, new)
    if rows:
        cdae.split_oversize(d)
    return sum(map(len, rows.values()))
