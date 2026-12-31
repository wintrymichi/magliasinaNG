"""Counts what is still wrong on the walls of a finished level (fault_count.py), nothing is written:

    blind_fronts    buildings the rule of blind_fronts.py would give a front (their openings cover under 2 % of the walls) and that have none
    wall_slits      strips close_walls.py would still put between two walls
    slits_by_hand   the same in the places made by hand, which the rule closes too when they are blocks of citta.py, and leaves otherwise

Places made by hand do not count as blind: they stay as they are."""
import os
import re
import types

import numpy as np
import shapely

import blind_fronts
import building_register
import case_auto as ca
import cdae
import close_walls
import deep_windows
import house_looks as hl
import house_parts
import pura_cantonale as pc
import tilepool

GROUPS = ("case_auto", hl.GROUP, "relief")
ATLAS = ("mp_auto_atlas", "mp_auto_lit", hl.ATLAS, hl.LIT)
NEAR = 0.5                      # m round the plan of a building in which an opening is its own


def _cells():
    """The boxes (u0, v0, u1, v1) of the windows, doors and gates of the atlas."""
    A = pc.textures({"houses": []})[1]
    uv = [A.uv(k) for k in A.cells if k.startswith(("window", "door", "garage"))] + [house_parts.cell_uv(k, A.S) for k in ("gate", "glazing")]
    return np.array([hl.box_of(u) for u in uv])


def _areas(P):
    return np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1) / 2


def openings_work(job):
    """(middles, areas) of the windows, doors and gates a shape of GROUPS puts on walls."""
    f, pos, boxes = job
    d = cdae.read(f)
    on = [i for i, m in enumerate(d["materials"]) if hl.plain(m["name"]) in ATLAS]
    P, S = [np.zeros((0, 3))], [np.zeros(0)]
    for m in cdae.finest_meshes(d) if on else ():
        V, N, UV, _, T, M = hl.corners(m)
        T = T[np.isin(M, on)]
        T = T[np.abs(N[T[:, 0], 2]) < 0.3]
        u = UV[T].mean(1)
        u[:, 1] = 1 - u[:, 1]                                       # (cdae stores 1 - v)
        T = T[((u[:, None] >= boxes[None, :, :2]) & (u[:, None] <= boxes[None, :, 2:])).all(2).any(1)]
        t = V[T].astype(float) + pos
        P.append(t.mean(1)), S.append(_areas(t))
    return np.concatenate(P), np.concatenate(S)


def shape_work(job):
    """(strips that are missing, [(plan, wall triangles, their normals, of stone, own openings)] of the houses of a shape)."""
    f, pos, houses = job
    d = cdae.read(f)
    names = [hl.plain(m["name"]) for m in d["materials"]] + [""]
    solid, skin = (np.array([n in k for n in names]) for k in (close_walls.SOLID, close_walls.WALLS))
    is_wall = np.array([n in hl.WALLS or n.startswith(("bld_plaster_", "bld_stone_")) for n in names])
    skin |= is_wall                                                 # house_looks has given them names of their own
    solid |= is_wall
    stone = np.array([n.startswith("bld_stone") for n in names])
    glass = np.array([n.startswith("bld_openings") for n in names])
    holy = np.array([n.startswith("bld_landmark") for n in names])
    P, N, M = [], [], []
    for m in cdae.finest_meshes(d):
        V, Nm, _, C, T, mat = hl.corners(m)
        if C is not None:                                           # the dark plates behind the openings are no walls (deep_windows)
            wall = ~(C[T][..., :3] == deep_windows.GLASS).all((1, 2))
            T, mat = T[wall], mat[wall]
        P.append(V[T].astype(float) + pos), N.append(Nm[T[:, 0]].astype(float)), M.append(mat)
    if not P or not sum(map(len, P)):
        return [], []
    P, N, M = map(np.concatenate, (P, N, M))
    k = solid[M]
    slits = [(float(a[0]), float(a[1])) for _, _, _, a, _, _, _ in close_walls.find(P[k], skin[M[k]])]
    out = []
    w = np.flatnonzero(is_wall[M]) if houses else ()
    if len(w):
        W, WN = P[w][:, ::-1], N[w]
        lab = ca.components(W)
        o, s, church = P[glass[M]].mean(1), _areas(P[glass[M]]), P[holy[M]].mean(1)
        order = np.argsort(lab, kind="stable")
        for rows in np.split(order, np.flatnonzero(np.diff(lab[order])) + 1):
            t = W[rows]
            hull = shapely.MultiPoint(t.reshape(-1, 3)[:, :2]).convex_hull
            if hull.area < blind_fronts.SMALL or np.ptp(t[:, :, 2]) < blind_fronts.LOW:
                continue
            if len(church) and shapely.contains_xy(hull.buffer(1.0), church[:, 0], church[:, 1]).any():
                continue
            n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
            ln = np.linalg.norm(n, axis=1)
            n /= np.maximum(ln, 1e-9)[:, None]
            up = (np.abs(n[:, 2]) < 0.1) & (ln > 1e-6)
            n[(n * WN[rows]).sum(1) < 0] *= -1
            on = shapely.contains_xy(hull.buffer(NEAR), o[:, 0], o[:, 1])
            if up.any() and s[on].sum() <= blind_fronts.BLIND * ln[up].sum() / 2:
                out.append((hull, t[up], n[up], stone[M[w[rows]]].mean() > 0.5, o[on], s[on].sum()))
    return slits, out


def look(root):
    """(places of the slits (n, 2), [(kind, x, y)] of the blind fronts)."""
    level = os.path.join(root, "levels", hl.LEVEL_NAME)
    g = os.path.join(level, "main/MissionGroup/buildings")
    pick = lambda name, rx: [(hl._file(level, o["shapeName"]), np.asarray(o["position"], float)) for o in hl._rows(f"{g}/{name}items.level.json")
                             if o.get("class") == "TSStatic" and re.search(rx, o.get("shapeName", ""))]
    n = tilepool.workers()
    boxes = _cells()
    # shop windows and gates of house_looks and case_auto; the walls themselves
    jobs = [(f, p, boxes) for k in GROUPS for f, p in pick(k + "/", r"\.cdae$")]
    got = list(tilepool.pmap(openings_work, jobs, n, label="house_faults, openings"))
    new = np.concatenate([np.zeros(0, bool)] + [np.full(len(s), f"/{hl.GROUP}/" in j[0].replace(os.sep, "/")) for j, (_, s) in zip(jobs, got)])
    O = np.concatenate([np.zeros((0, 3))] + [p for p, _ in got])
    S = np.concatenate([np.zeros(0)] + [s for _, s in got])
    plain = pick("", hl.BLD)
    houses = {f for f, _ in plain}
    jobs = [(f, p, f in houses) for f, p in pick("", hl.WALLED)]
    slits, todo = [], []
    for a, b in tilepool.pmap(shape_work, jobs, n, label="house_faults, shapes"):
        slits += a
        todo += b
    slits = np.array(slits).reshape(-1, 2)
    tree = shapely.STRtree(shapely.points(O[:, :2]))
    hand = ca.skip_regions() or shapely.Polygon()
    X = types.SimpleNamespace(ground=pc.Ground(root, f"levels/{hl.LEVEL_NAME}"), roofed=hl.Roofed(plain))
    reg, blind = building_register.Register(), []
    for hull, t, nn, stone, own, area in todo:
        i = tree.query(hull.buffer(NEAR), predicate="contains")
        i = i[(O[i, 2] > t[..., 2].min()) & (O[i, 2] < t[..., 2].max())]
        if area + S[i].sum() > blind_fronts.BLIND * _areas(t).sum() or S[i[new[i]]].sum() > 1.5:       # (a front may be one gate)
            continue
        if hand.intersects(hull):
            continue
        c = hull.centroid
        q = blind_fronts.Front(X, None, f"{c.x:.0f}:{c.y:.0f}", hull, t, nn, own, *reg.of(hull), stone, hl.ATLAS, hl.LIT, hl.TRIM)
        if q.kind[0] != "-":
            blind.append((q.kind, round(c.x, 1), round(c.y, 1)))
    return slits, blind


def faults(root):
    slits, blind = look(root)
    hand = ca.skip_regions() or shapely.Polygon()
    by_hand = int(shapely.contains_xy(hand, slits[:, 0], slits[:, 1]).sum())
    return {"blind_fronts": len(blind), "wall_slits": len(slits) - by_hand, "slits_by_hand": by_hand}
