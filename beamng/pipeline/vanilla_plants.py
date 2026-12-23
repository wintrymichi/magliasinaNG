"""v3.4 finish step vanilla_plants (michi 2026-12-20, nightly v3.4 in game: "usa pf vegetali di BeamNG, non costruirli
da 0", a rule for good: wherever the game has a thing, use the game's).

The hand-made sites (case_kit and the steps before it: Osteria Colomba, the Pura climb, Caslano, Ponte Tresa, ...)
drew their plants themselves: clipped hedges as green boxes (a row of 1 m blocks, the "steps" of michi's screenshot at
the Osteria Colomba), shrubs and tree crowns as lumpy balls on a brown tube, palms as balls on a tube, and ferns as
flat cut-out fronds (salita_bosco, 2,700 clumps). In the game they read as plastic.

This step finds those meshes in the shapes of every such site (the triangles of its materials ending in _leaf or _fern,
the trunks under the crowns in its _bark material), removes them and puts BeamNG's own plants in their place as
forest items (instanced, with the game's LODs, imposters, wind and collision):
- a hedge (a run of boxes, faces square to the axes): Italy's cypress_hedge_3m, segments along the run, scaled to its
  height;
- a crown standing more than CROWN_LIFT m over the ground with a trunk under it: a tree of its height (a flat crown:
  Italy's fan palm; a narrow tall one: Italy's cypress; else ECA's small oaks);
- a shrub on the ground: Italy's generibush_small or fluffy_bush of its size, a long row of them as bushes every ROW_M;
- fern fronds: ECA's lush_ferns, one clump per FERN_CELL m cell they cover.
Everything the game draws is the game's, the shapes, materials and textures (their materials are in the level already
for the forest and the undergrowth: art/forest/main.materials.json, groundcover/understory.materials.json).
Idempotent: a second run finds no leaf triangles left.
"""
import glob, json, os, re, time
import numpy as np
import bng
from config import LEVEL_NAME

IT = "/levels/italy/art/shapes/trees/trees_italy/"
EG = "/levels/east_coast_usa/art/shapes/groundcover/"
ET = "/levels/east_coast_usa/art/shapes/trees/"
HEDGE = (IT + "cypress_hedge_3m.dae", 3.0, 1.69)          # model, length, height (asset_bounds.json)
BUSH_S = (IT + "generibush_small.dae", 1.41)               # model, height over its origin
BUSH_L = (IT + "fluffy_bush.dae", 2.41)
PALM = (IT + "fanpalm_short.dae", 10.61)                   # palms.MODEL_H
CYPRESS = (IT + "cypress_tree.dae", 7.18)
TREES = [(ET + "trees_oak/tree_oak_sml_a.dae", 8.58), (ET + "trees_oak/tree_oak_sml_b.dae", 9.5)]
FERNS = [EG + "lush_ferns_01_a.dae", EG + "lush_ferns_01_b.dae", EG + "lush_ferns_02_a.dae", EG + "lush_ferns_02_b.dae"]
HEDGE_MAX_S = 1.3   # the photo hedges (vegetation.py) over this scale of cypress_hedge_3m (2.2 m) are shrubs: tall_hedges_step
BUSH_R = 1.665          # m, half the width of BUSH_L (asset_bounds.json)
BUSH_MIN_S = 0.8        # the smallest fluffy_bush of the level: a shrub of a tall hedge that must be smaller is left out
LINK = 0.45         # m: leaf triangles closer than this belong to one plant
CROWN_LIFT = 1.2    # m: a leaf mass whose bottom is this far over the ground is a crown (on a trunk)
ROW_M = 1.7         # m between the bushes of a shrub row
FERN_CELL = 1.4     # m: one fern clump per cell of this size the drawn fronds cover
TRUNK_R = 0.5       # m round a crown's centre where its drawn trunk (the _bark tube) is removed
SEED = 2012
LEAF = re.compile(r".*_(leaf|fern)$")
SKIP = {"trees", "vineyards"}
SKIP_MATS = {"mp_batt_leaf"}       # battello's potted palms: cut-out fronds in planters (opacity_maps), no game model      # the forest's own models (palms: vanilla_palms) and the vine rows (no game model)


def _geoms(s):
    """[(match, V (n,3) local, [(block match, material, idx (k,3,stride))])] of every geometry of a DAE."""
    out = []
    for gm in re.finditer(r'<geometry id="([^"]+)".*?</geometry>', s, re.S):
        G = gm.group(0)
        pa = re.search(r'<float_array id="%s-pa"[^>]*>([^<]*)</float_array>' % re.escape(gm.group(1)), G)
        V = np.fromstring(pa.group(1), np.float64, sep=" ").reshape(-1, 3)
        blocks = []
        for b in re.finditer(r'<triangles material="([^"]+)" count="(\d+)">(.*?)<p>([^<]*)</p>\s*</triangles>', G, re.S):
            stride = len(re.findall(r"<input ", b.group(3)))
            idx = np.fromstring(b.group(4), np.int64, sep=" ").reshape(-1, 3, stride)
            blocks.append((b, b.group(1)[:-4] if b.group(1).endswith("-mat") else b.group(1), idx))
        out.append((gm, V, blocks))
    return out


def _rewrite(s, keep_of):
    """The DAE with, in every geometry, only the triangles keep_of(material, centroids world) keeps."""
    parts, last = [], 0
    for gm, V, blocks in _geoms(s):
        G = gm.group(0)
        Gs, lg = [], 0
        for b, mat, idx in blocks:
            keep = keep_of(mat, V, idx)
            Gs.append(G[lg:b.start()])          # b matched inside G: its offsets are G's
            k = idx[keep]
            if len(k):
                Gs.append('<triangles material="%s" count="%d">%s<p>%s</p></triangles>'
                          % (b.group(1), len(k), b.group(3), " ".join(map(str, k.ravel()))))
            lg = b.end()
        Gs.append(G[lg:])
        parts.append(s[last:gm.start()])
        parts.append("".join(Gs))
        last = gm.end()
    parts.append(s[last:])
    return "".join(parts)


def _components(P, tris):
    """Labels (per triangle) of the leaf masses: triangles join when corners of theirs are closer than LINK m (the
    blobs of one crown, the boxes of one hedge run)."""
    from scipy.spatial import cKDTree
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    n = len(P)
    pairs = cKDTree(P).query_pairs(LINK, output_type="ndarray")
    tv = np.repeat(np.arange(len(tris)), 3)                 # vertex -> its triangle (P is the triangles' corners)
    a = np.r_[tv[pairs[:, 0]], tv[: n]]
    b = np.r_[tv[pairs[:, 1]], tv[: n]]
    g = coo_matrix((np.ones(len(a), bool), (a, b)), shape=(len(tris), len(tris)))
    nc, lab = connected_components(g, directed=False)
    return lab + 1, nc


def _run(C, ax, L, k):
    """k points and directions spaced evenly along a run of triangle centroids C (a curved hedge)."""
    t = (C[:, :2] - C[:, :2].mean(0)) @ ax
    edges = np.linspace(t.min(), t.max(), k + 1)
    pts = []
    for a, b in zip(edges[:-1], edges[1:]):
        m = (t >= a) & (t <= b)
        pts.append(C[m, :2].mean(0) if m.any() else C[:, :2].mean(0) + ax * (a + b) / 2)
    pts = np.array(pts)
    d = np.gradient(pts, axis=0) if k > 1 else ax[None]
    d = d / (np.linalg.norm(d, axis=1, keepdims=True) + 1e-9)
    return pts, d


def _axis(xy):
    """(centre (2,), unit long axis (2,), length, width) of points in plan."""
    c = xy.mean(0)
    if len(xy) < 3:
        return c, np.array([1.0, 0.0]), 0.5, 0.5
    w, v = np.linalg.eigh(np.cov((xy - c).T))
    a = v[:, 1]
    t = (xy - c) @ a
    s = (xy - c) @ np.array([-a[1], a[0]])
    c = c + a * (t.max() + t.min()) / 2 + np.array([-a[1], a[0]]) * (s.max() + s.min()) / 2
    return c, a, float(t.max() - t.min()), float(s.max() - s.min())


def plants_of(P, N, comp, ncomp, ground, rng, foot=lambda c, z0, g: g):
    """[(model, x, y, z, yaw, scale)] and [(x, y, z_lo, z_hi)] trunk zones for the leaf masses."""
    items, trunks = [], []
    for c in range(1, ncomp + 1):
        sel = comp == c
        if not sel.any():
            continue
        Q = P[sel].reshape(-1, 3)
        n = N[sel]
        z0, z1 = Q[:, 2].min(), Q[:, 2].max()
        cxy, ax, L, W = _axis(Q[:, :2])
        g = ground(*cxy)
        yaw = float(np.arctan2(ax[1], ax[0]))
        # a box: every face square to the vertical or the horizontal, two face directions in plan
        boxy = np.mean((np.abs(n[:, 2]) > 0.98) | (np.abs(n[:, 2]) < 0.02)) > 0.9
        H = z1 - z0
        if boxy and L >= 0.8:
            m, ml, mh = HEDGE
            s = float(np.clip(H / mh, 0.6, 1.5))
            k = max(1, int(round(L / (ml * s))))
            pts, dirs = _run(Q.reshape(-1, 3), ax, L, k)
            for p, d in zip(pts, dirs):
                items.append((m, p[0], p[1], z0, float(np.arctan2(d[1], d[0])), s))
            continue
        if z0 - g > CROWN_LIFT:                         # a crown on a trunk: one tree of its height
            g = foot(cxy, z0, g)                        # on its drawn trunk's foot (a tree on a terrace or deck)
            ht = z1 - g
            R = max(L, W) / 2
            if H < 1.0 and R > 1.0:
                m, mh = PALM
                s = max(ht / mh, 0.42)
            elif max(L, W) < 0.45 * H:
                m, mh = CYPRESS
                s = ht / mh
            else:
                m, mh = TREES[int(rng.integers(len(TREES)))]
                s = ht / mh
            items.append((m, cxy[0], cxy[1], g - 0.1, float(rng.uniform(0, 2 * np.pi)), float(np.clip(s, 0.35, 1.6))))
            trunks.append((cxy[0], cxy[1], g - 1.0, z1))
            continue
        if L > 3.0 and L > 2.5 * max(W, 0.8):          # a row of shrubs
            k = max(2, int(round(L / ROW_M)))
            pts, _ = _run(Q.reshape(-1, 3), ax, L, k)
            for p in pts:
                m, mh = BUSH_S
                items.append((m, p[0], p[1], z0, float(rng.uniform(0, 2 * np.pi)),
                              float(np.clip(H / mh * rng.uniform(0.85, 1.1), 0.4, 1.5))))
            continue
        m, mh = BUSH_S if H < 1.6 else BUSH_L
        items.append((m, cxy[0], cxy[1], z0, float(rng.uniform(0, 2 * np.pi)), float(np.clip(H / mh, 0.35, 1.6))))
    return items, trunks


def ferns_of(C, rng):
    """[(model, x, y, z, yaw, scale)]: one clump per FERN_CELL cell the fern triangles (centroids C) cover."""
    if not len(C):
        return []
    ij = np.floor(C[:, :2] / FERN_CELL).astype(np.int64)
    out = []
    order = np.lexsort((ij[:, 1], ij[:, 0]))
    ij, C = ij[order], C[order]
    cut = np.r_[0, np.flatnonzero((np.diff(ij, axis=0) != 0).any(1)) + 1, len(ij)]
    for a, b in zip(cut[:-1], cut[1:]):
        q = C[a:b]
        out.append((FERNS[int(rng.integers(len(FERNS)))], float(q[:, 0].mean()), float(q[:, 1].mean()),
                    float(q[:, 2].min()), float(rng.uniform(0, 2 * np.pi)), float(rng.uniform(0.7, 1.05))))
    return out


def _site_groups(lvl):
    """{shapes folder: leaf material names} of the hand-made sites."""
    out = {}
    for mf in glob.glob(os.path.join(lvl, "art", "shapes", "*", "*.materials.json")):
        if os.path.basename(os.path.dirname(mf)) in SKIP:
            continue
        try:
            d = json.load(open(mf))
        except ValueError:
            continue
        leaf = {k for k in d if LEAF.match(k) and k not in SKIP_MATS}
        if leaf:
            out.setdefault(os.path.dirname(mf), set()).update(leaf)
    return out


def _tsstatics(lvl):
    """{shape path (level relative, '/levels/...'): [position]} of every TSStatic."""
    out = {}
    for f in glob.glob(os.path.join(lvl, "main", "MissionGroup", "**", "items.level.json"), recursive=True):
        for l in open(f):
            if l.strip() and '"TSStatic"' in l:
                o = json.loads(l)
                out.setdefault(o.get("shapeName", ""), []).append(np.asarray(o.get("position", [0, 0, 0]), float))
    return out


def write_items(lvl, items):
    """Append the forest items and declare their types (managedItemData)."""
    by = {}
    for m, x, y, z, yaw, s in items:
        t = os.path.splitext(os.path.basename(m))[0]
        by.setdefault((t, m), []).append({"ctxid": 1, "pos": [round(x, 3), round(y, 3), round(z, 3)],
                                         "rotationMatrix": bng.rot_local_x_to(yaw), "scale": round(s, 4), "type": t})
    md = os.path.join(lvl, "art", "forest", "managedItemData.json")
    managed = json.load(open(md))
    for (t, m), L in by.items():
        f = os.path.join(lvl, "forest", f"{t}.forest4.json")
        old = open(f).read() if os.path.exists(f) else ""
        tmp = f + ".tmp"
        with open(tmp, "w") as fo:
            fo.write(old if not old or old.endswith("\n") else old + "\n")
            for it in L:
                fo.write(json.dumps(it, separators=(",", ":")) + "\n")
        os.replace(tmp, f)
        if t not in managed:
            managed[t] = {"name": t, "internalName": t, "class": "TSForestItemData", "persistentId": bng.pid(),
                          "radius": 0.5, "shapeFile": m}
    tmp = md + ".tmp"
    json.dump(managed, open(tmp, "w"), indent=1)
    os.replace(tmp, md)
    return {t: len(L) for (t, _), L in by.items()}


def _plan_dist(p, T):
    """Distance in plan from each point of p (n, 2) to each triangle of T (k, 3, 2): (n, k), 0 inside."""
    d = np.full((len(p), len(T)), np.inf)
    side = []
    for i in range(3):
        a, e = T[:, i], T[:, (i + 1) % 3] - T[:, i]
        w = p[:, None] - a
        f = np.clip((w * e).sum(2) / np.maximum((e * e).sum(1), 1e-12), 0, 1)
        d = np.minimum(d, np.linalg.norm(w - f[..., None] * e, axis=2))
        side.append(e[:, 0] * w[..., 1] - e[:, 1] * w[..., 0])
    side = np.array(side)
    flat = np.abs(np.cross(np.c_[T[:, 1] - T[:, 0], np.zeros(len(T))], np.c_[T[:, 2] - T[:, 0], np.zeros(len(T))])[:, 2]) < 1e-9
    d[((side >= 0).all(0) | (side <= 0).all(0)) & ~flat] = 0.0
    return d


def clear_bushes(lvl, bushes):
    """The shrubs of the tall hedges whose crown reaches a carriageway made smaller until it does not, and left out
    under BUSH_MIN_S, with the centre in a road, pavement, yard, footpath or wall, or under a roof. -> (bushes, counts)"""
    import rock_faces as rf
    st = {"shrunk": 0, "no_room": 0, "in_paved": 0, "in_wall": 0, "under_roof": 0}
    if not bushes:
        return bushes, st
    P = np.array([b[1:4] for b in bushes], float)
    s = np.array([b[5] for b in bushes], float)
    R, H = BUSH_R * s, BUSH_L[1] * s
    room = np.full(len(P), np.inf)
    for T in rf._tris(lvl, rf.PAVED_GROUPS, re.compile(r"^mp_road_(?!wall)")):
        lo, hi = T[:, :, :2].min(1), T[:, :, :2].max(1)
        for i in np.flatnonzero(((P[:, :2] + R[:, None] >= lo.min(0)) & (P[:, :2] - R[:, None] <= hi.max(0))).all(1)):
            k = ((lo <= P[i, :2] + R[i]) & (hi >= P[i, :2] - R[i])).all(1)      # and not a bridge over it or a road far down
            k &= (T[:, :, 2].max(1) > P[i, 2] - 2.5) & (T[:, :, 2].min(1) < P[i, 2] + H[i])
            if k.any():
                room[i] = min(room[i], _plan_dist(P[i:i + 1, :2], T[k][:, :, :2]).min())
    drop = {}
    for why, groups, mats, lo, hi in (("in_paved", rf.PAVED_GROUPS, rf.PAVED_MATS, -1.0, 1.5),
                                      ("in_wall", ("walls", "roads/surfaces"), re.compile(r"wall"), 0.1, 6.0),
                                      ("under_roof", ("buildings",), re.compile(r"_roof_"), 0.0, 30.0)):
        for T in rf._tris(lvl, groups, mats):
            i, z = rf.crossings(P, T)
            for j in i[(z > P[i, 2] + lo) & (z < P[i, 2] + hi)]:
                drop.setdefault(int(j), why)
    out = []
    for i, b in enumerate(bushes):
        if i in drop:
            st[drop[i]] += 1
        elif room[i] >= R[i]:
            out.append(b)
        elif room[i] - 0.02 >= BUSH_R * BUSH_MIN_S:
            out.append((*b[:5], (room[i] - 0.02) / BUSH_R))
            st["shrunk"] += 1
        else:
            st["no_room"] += 1
    return out, st


def tall_hedges_step(root, report=None):
    """Finish step tall_hedges (2026-12-21): the photo hedges vegetation.py stretched up to 2.5 times (Italy's clipped
    cypress_hedge_3m as a 7.5 x 4.2 m box, michi's screenshot above Magliaso) become Italy's fluffy_bush of the same
    height (at most BUSH_MAX_S), turned at random: the photos measured 2.5-4 m of shrubs or a row of small trees there,
    not a clipped hedge. clear_bushes keeps them out of the roads, walls and buildings. Idempotent (a second run finds no hedge over HEDGE_MAX_S)."""
    BUSH_MAX_S = 1.8
    lvl = os.path.join(root, "levels", LEVEL_NAME)
    f = os.path.join(lvl, "forest", "cypress_hedge_3m.forest4.json")
    if not os.path.exists(f):
        print("tall_hedges: no hedges", flush=True)
        return 0
    rng = np.random.default_rng(SEED + 7)
    keep, bushes = [], []
    for line in open(f):
        if not line.strip():
            continue
        o = json.loads(line)
        s = float(o.get("scale", 1.0))
        if s <= HEDGE_MAX_S:
            keep.append(line if line.endswith("\n") else line + "\n")
            continue
        h = s * HEDGE[2]
        x, y, z = o["pos"]
        bushes.append((BUSH_L[0], x, y, z, rng.uniform(0, 2 * np.pi), min(h / BUSH_L[1], BUSH_MAX_S)))
    n_tall = len(bushes)
    bushes, cst = clear_bushes(lvl, bushes)
    tmp = f + ".tmp"
    with open(tmp, "w") as fo:
        fo.writelines(keep)
    os.replace(tmp, f)
    n = write_items(lvl, bushes) if bushes else {}
    st = {"hedges_kept": len(keep), "hedges_tall": n_tall, "hedges_to_bushes": len(bushes), **cst, "items": n}
    print("tall_hedges:", json.dumps(st), flush=True)
    if report:
        json.dump(st, open(report, "w"), indent=1)
    return 0


def vanilla_plants_step(root, report=None):
    """Finish step (see the module doc); works on a level folder whose shapes are still .dae."""
    import breno as br
    t0 = time.time()
    lv = f"levels/{LEVEL_NAME}"
    lvl = os.path.join(root, lv)
    ground = br.Ground(root, lv)
    statics = _tsstatics(lvl)
    rng = np.random.default_rng(SEED)
    st = {"sites": {}, "items": {}}
    items = []
    for folder, leaf in sorted(_site_groups(lvl).items()):
        bark = {re.sub(r"_(leaf|fern)$", "_bark", m) for m in leaf}
        site = {"removed_triangles": 0, "plants": 0, "ferns": 0}
        for dae in sorted(glob.glob(os.path.join(folder, "*.dae"))):
            rel = "/" + os.path.relpath(dae, root).replace(os.sep, "/")
            poss = statics.get(rel)
            if not poss:
                continue
            pos = poss[0]
            s = open(dae, encoding="utf-8").read()
            geoms = _geoms(s)
            if not geoms:
                continue
            _, V, blocks = geoms[0]                     # the full detail level
            W = V + pos
            Pl, Nl, Cf = [], [], []
            for b, mat, idx in blocks:
                if mat not in leaf:
                    continue
                T = W[idx[:, :, 0]]
                if mat.endswith("_fern"):
                    Cf.append(T.mean(1))
                    continue
                n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
                n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
                Pl.append(T)
                Nl.append(n)
            if not Pl and not Cf:
                continue
            Bk = [W[idx[:, :, 0]].reshape(-1, 3) for b, mat, idx in blocks if mat in bark]     # trunk corners
            Bk = np.concatenate(Bk) if Bk else np.zeros((0, 3))

            def foot(c, z0, g, Bk=Bk):
                k = (np.hypot(Bk[:, 0] - c[0], Bk[:, 1] - c[1]) < 2 * TRUNK_R) & (Bk[:, 2] < z0)
                return float(Bk[k, 2].min()) + 0.2 if k.any() else g        # the tubes start 0.3 m in the ground
            new, trunks = [], []
            if Pl:
                P, N = np.concatenate(Pl), np.concatenate(Nl)
                flat = P.reshape(-1, 3)
                tri = np.arange(len(flat)).reshape(-1, 3)
                comp, nc = _components(flat, tri)
                new, trunks = plants_of(P, N, comp, nc, ground, rng, foot)
            fern = ferns_of(np.concatenate(Cf), rng) if Cf else []
            tz = np.array(trunks).reshape(-1, 4)

            def keep_of(mat, Vg, idx, pos=pos, tz=tz):
                if mat in leaf:
                    return np.zeros(len(idx), bool)
                if mat in bark and len(tz):
                    C = (Vg[idx[:, :, 0]] + pos).mean(1)
                    d = np.hypot(C[:, None, 0] - tz[None, :, 0], C[:, None, 1] - tz[None, :, 1])
                    inz = (C[:, None, 2] > tz[None, :, 2]) & (C[:, None, 2] < tz[None, :, 3])
                    return ~((d < TRUNK_R) & inz).any(1)
                return np.ones(len(idx), bool)
            s2 = _rewrite(s, keep_of)
            site["removed_triangles"] += int(sum(len(i) for _, m_, i in blocks if m_ in leaf))
            tmp = dae + ".tmp"
            open(tmp, "w", encoding="utf-8").write(s2)
            os.replace(tmp, dae)
            items += new + fern
            site["plants"] += len(new)
            site["ferns"] += len(fern)
        if site["plants"] or site["ferns"]:
            st["sites"][os.path.basename(folder)] = site
    st["items"] = write_items(lvl, items) if items else {}
    st["seconds"] = round(time.time() - t0)
    print("vanilla_plants:", json.dumps(st), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(st, open(report, "w"), indent=1)
    return 0
