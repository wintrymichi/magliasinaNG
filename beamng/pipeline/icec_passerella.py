"""The footbridge of the Torretta over the Ticino and the motorway, by hand (icec.py): rust-red girders with their railing,
the V pier with the round stairs on the far bank, the two stone arches of the old bridge on the town side. The walkway
itself stays the level's own (its height, its AI path); the grey sides, piers and parapets of the automatic bridge go.

Also what the step does to the ground round the school: the paint of the terrain under the new wing and on the yard, and the
grass and bushes that stood in the houses.
"""
import glob
import json
import os

import bng
import da_renato as dr
import icec_kit as k
import numpy as np
import shapely
import stazioni_kit as sk
from config import LEVEL_NAME
from icec_kit import CONC, CONCRETE, STONE, Bar
from PIL import Image, ImageDraw
from shapely.geometry import Point, Polygon, box
from stazioni_kit import CUT, METAL, Side

B_ = Bar((10530.4, 22621.1), (10327.1, 22710.9))            # s from the town over the river (45-125) and the A2 (143-182)
OLD = (1.5, 42.0)                   # the old stone bridge
NEW = (42.0, 212.0)                 # the steel one
HW, MID = 1.95, -0.35               # half its width, its axis
PIER = 128.0
CORTEN, CORTEN_D = (134, 80, 60), (108, 64, 48)
# the walkway in the level of December 2026, where deck() finds nothing: (s, z)
DECK = ((0, 228.0), (10, 228.4), (23, 228.75), (35, 229.05), (47, 229.35), (59, 229.7), (71, 230.1), (83, 230.55), (95, 231.15), (107, 231.7), (119, 232.15), (131, 232.4), (143, 232.35),
        (155, 232.15), (167, 231.8), (179, 231.35), (191, 230.7), (203, 230.1), (212, 229.6))
Z = [lambda s: float(np.interp(s, *zip(*DECK)))]


def sw(P):
    q = np.asarray(P)[..., :2] - np.array(k.ORIGIN) - B_.o
    return q @ B_.t, q @ B_.n


def surfaces(root):
    zi = bng.LevelFiles(root)
    f = f"levels/{LEVEL_NAME}/main/MissionGroup/roads/surfaces/items.level.json"
    if f not in zi.NameToInfo:
        return zi, []
    out = []
    for ln in zi.read(f).decode("utf-8").splitlines():
        o = json.loads(ln) if ln.strip() else {}
        sn = o.get("shapeName", "").lstrip("/")
        if o.get("class") == "TSStatic" and sn.endswith(".dae") and sn in zi.NameToInfo:
            out.append((sn, np.asarray(o.get("position", [0, 0, 0]), float)))
    f = f.replace("/surfaces/", "/markings/")               # the wear painted on the asphalt lies in shapes of its own
    for ln in zi.read(f).decode("utf-8").splitlines() if f in zi.NameToInfo else []:
        o = json.loads(ln) if ln.strip() else {}
        sn = o.get("shapeName", "").lstrip("/")
        if "_wear_" in sn and sn.endswith(".dae") and sn in zi.NameToInfo:
            out.append((sn, np.asarray(o.get("position", [0, 0, 0]), float)))
    return zi, out


def passage(C):
    """What lies on the steps of the Franscini building: the automatic build had laid asphalt up the slope."""
    from icec_dintorni import F_, STEPS
    q = np.asarray(C)[..., :2] - np.array(k.ORIGIN) - F_.o
    s, w = q @ F_.t, q @ F_.n
    return (s > 63.6) & (s < 70.5) & (w > STEPS[0] - 0.2) & (w < STEPS[1])


def takes(C, mat):
    """The triangles of the automatic bridge that go: its grey sides, piers and parapets, the path of its stairs."""
    s, w = sw(C)
    r = np.zeros(len(C), bool)
    if mat in ("mp_road_wall", "mp_bridge_parapet"):
        r = (s > OLD[0] - 0.5) & (s < NEW[1]) & (np.abs(w + 0.3) < np.where(s < NEW[0] + 1, 4.6, 3.6))
    if mat in ("mp_road_wall", "mp_bridge_parapet", "mp_path_paved"):
        r |= (np.hypot(s - PIER + 1.0, w) < 7.0) & (C[:, 2] > 225.2)
    return r | passage(C)


def clean(root):
    """Take the old sides out and read the height of the walkway."""
    from cadenazzo_strada import write
    from markings_net import shape_tris, read_items
    zi, shapes = surfaces(root)
    new, n = {}, 0
    for sn, pos in shapes:
        s2, cut, _ = dr.rewrite_dae(zi.read(sn).decode("utf-8"), pos, takes, by_mat=True)
        if cut:
            new[sn] = s2.encode("utf-8") if "<triangles" in s2 else None
            n += cut
    lv = f"levels/{LEVEL_NAME}"
    f = f"{lv}/main/MissionGroup/roads/surfaces/items.level.json"
    got = []
    if f in zi.NameToInfo:
        for mat, T in shape_tris(zi, lv, read_items(zi, f)).items():
            if mat == "mp_road_asphalt":
                P = T.reshape(-1, 3)
                s, w = sw(P)
                on = (s > 0) & (s < NEW[1]) & (np.abs(w - MID) < 2.6) & (P[:, 2] > 226.8) & (P[:, 2] > np.interp(s, *zip(*DECK)) - 0.8)
                got.append(np.column_stack([s[on], P[on, 2]]))
    got = np.concatenate(got) if got else np.zeros((0, 2))
    if len(got) > 40:
        a = np.arange(0, NEW[1] + 1, 4.0)
        z = [np.median(got[abs(got[:, 0] - q) < 3.0, 1]) if (abs(got[:, 0] - q) < 3.0).any() else np.nan for q in a]
        ok = np.isfinite(z)
        Z[0] = lambda s: float(np.interp(s, a[ok], np.array(z)[ok]))
    if None in new.values():
        raise SystemExit("icec: a whole road shape would go, the bridge is not where it was")
    write(zi, new)
    print(f"icec: {n} triangles of the automatic footbridge out, walkway read at {len(got)} points", flush=True)


def strip(m, mat, side, a, b, lo, hi, col, step=4.0, o=0.0):
    """A band along the bridge between z + lo and z + hi, on the line w = side, seen from both sides."""
    n = max(1, int(np.ceil((b - a) / step)))
    q = np.linspace(a, b, n + 1)
    for s0, s1 in zip(q[:-1], q[1:]):
        c = [B_.P(s0, side, Z[0](s0) + lo), B_.P(s1, side, Z[0](s1) + lo), B_.P(s1, side, Z[0](s1) + hi), B_.P(s0, side, Z[0](s0) + hi)]
        for e in (1, -1):
            m.face(mat, *c, (*(e * B_.n), 0), col, uvs=[(s0 / 4, 0), (s1 / 4, 0), (s1 / 4, (hi - lo) / 4), (s0 / 4, (hi - lo) / 4)])


def beam(m, w0, w1, a, b, lo, hi, col, step=4.0, mat=METAL):
    """A box along the bridge, following the walkway."""
    n = max(1, int(np.ceil((b - a) / step)))
    q = np.linspace(a, b, n + 1)
    for s0, s1 in zip(q[:-1], q[1:]):
        z0, z1 = Z[0](s0), Z[0](s1)
        for w, e in ((w0, -1), (w1, 1)):
            m.face(mat, B_.P(s0, w, z0 + lo), B_.P(s1, w, z1 + lo), B_.P(s1, w, z1 + hi), B_.P(s0, w, z0 + hi), (*(e * B_.n), 0), col, 4.0)
        for h, e in ((lo, -1), (hi, 1)):
            m.face(mat, B_.P(s0, w0, z0 + h), B_.P(s1, w0, z1 + h), B_.P(s1, w1, z1 + h), B_.P(s0, w1, z0 + h), (0, 0, e), col, 4.0)
    for s, e in ((a, -1), (b, 1)):
        z = Z[0](s)
        m.face(mat, B_.P(s, w0, z + lo), B_.P(s, w1, z + lo), B_.P(s, w1, z + hi), B_.P(s, w0, z + hi), (*(e * B_.t), 0), col, 4.0)


def passerella(m, d, A, z):
    a, b = NEW
    n = round((b - a) / 4.05)
    st = (b - a) / n
    u0, v0, u1, v1 = A.uv("ringhiera")[0] + A.uv("ringhiera")[2]
    for sg in (-1, 1):
        w = MID + sg * (HW + 0.16)
        beam(m, w - 0.16, w + 0.16, a, b, -0.78, 0.12, CORTEN)                   # the girder
        beam(m, w - 0.13, w + 0.13, a, b, 1.12, 1.44, CORTEN)                    # the upper chord
        beam(d, w - sg * 0.16 - 0.05, w - sg * 0.16 + 0.05, a, b, 0.98, 1.04, (120, 122, 122))
        for i in range(n + 1):
            s = min(max(a + i * st, a + 0.2), b - 0.2)
            zz = Z[0](s)
            B_.box(m, s - 0.2, s + 0.2, w - 0.14, w + 0.14, zz + 0.1, zz + 1.14, CORTEN_D, top=False)
            if i == n:
                break
            s0, s1 = s + 0.2, a + (i + 1) * st - 0.2
            z0, z1 = Z[0](s0), Z[0](s1)
            c = [B_.P(s0, w, z0 + 0.12), B_.P(s1, w, z1 + 0.12), B_.P(s1, w, z1 + 1.12), B_.P(s0, w, z0 + 1.12)]
            for e in (1, -1):
                d.face(CUT, *c, (*(e * B_.n), 0), (255, 255, 255), uvs=[(u0, v0), (u1, v0), (u1, v1), (u0, v1)])
    q = np.arange(a, b + 0.1, 4.0)                          # the plate under the walkway and its cross beams
    for s0, s1 in zip(q[:-1], q[1:]):
        c = [B_.P(s, w, Z[0](s) - 0.42) for s, w in ((s0, MID - HW), (s1, MID - HW), (s1, MID + HW), (s0, MID + HW))]
        m.face(METAL, *c, (0, 0, -1), CORTEN_D)
        zz = Z[0](s0)
        B_.box(d, s0 - 0.08, s0 + 0.08, MID - HW, MID + HW, zz - 0.72, zz - 0.42, CORTEN, bottom=True)
    # the V pier
    zg, zt = z(*B_.p(PIER, MID)) - 0.6, Z[0](PIER) - 0.78
    for sg in (-1, 1):
        for w0, w1 in ((-0.55, 0.55),):
            f, h = (0.15, 1.05), (1.35, 2.35)
            c = [(PIER + sg * f[0], zg), (PIER + sg * f[1], zg), (PIER + sg * h[1], zt), (PIER + sg * h[0], zt)]
            for w, e in ((w0, -1), (w1, 1)):
                m.face(CONCRETE, *[B_.P(s, MID + w, zz) for s, zz in c], (*(e * B_.n), 0), CONC, 2.0)
            for (i, j), e in (((1, 2), sg), ((0, 3), -sg)):
                m.face(CONCRETE, B_.P(c[i][0], MID + w0, c[i][1]), B_.P(c[i][0], MID + w1, c[i][1]), B_.P(c[j][0], MID + w1, c[j][1]), B_.P(c[j][0], MID + w0, c[j][1]),
                       (*(e * B_.t), 0), CONC, 2.0)
    B_.box(m, PIER - 1.3, PIER + 1.3, MID - 1.0, MID + 1.0, zg - 1.0, zg + 0.75, CONC, CONCRETE)
    chiocciola(m, d, z)
    ponte_vecchio(m, d, z)


def chiocciola(m, d, z):
    """The round stairs of the pier: one turn and a half round it, closed rust-red sides."""
    c = np.array(B_.p(PIER, MID))
    zt = Z[0](PIER) - 0.05
    zg = z(*c)
    turns, r0, r1 = 1.45, 2.75, 4.35
    n = 44
    a0 = np.arctan2(*(B_.n[::-1]))
    t = np.linspace(0, 1, n + 1)
    P = lambda k_, r, zz: (*(c + r * np.array([np.cos(a0 + 2 * np.pi * turns * k_), np.sin(a0 + 2 * np.pi * turns * k_)])), zz)
    h = lambda k_: zt - (zt - zg) * k_
    for t0, t1 in zip(t[:-1], t[1:]):
        for e in (1, -1):
            m.face(METAL, P(t0, r0, h(t0)), P(t1, r0, h(t1)), P(t1, r1, h(t1)), P(t0, r1, h(t0)), (0, 0, e), (128, 116, 106))
        for r in (r0, r1):
            q = [P(t0, r, h(t0) - 0.3), P(t1, r, h(t1) - 0.3), P(t1, r, h(t1) + (1.05 if r == r1 else 0.12)), P(t0, r, h(t0) + (1.05 if r == r1 else 0.12))]
            tm = (t0 + t1) / 2
            o = np.array(P(tm, 1.0, 0))[:2] - c
            for e in (1, -1):
                m.face(METAL, *q, (*(e * o), 0), CORTEN)
        d.tube(METAL, [d.F.W(*P(t0, r0, h(t0) + 1.0)), d.F.W(*P(t1, r0, h(t1) + 1.0))], 0.03, CORTEN_D, 5)
    m.face(METAL, B_.P(PIER - 0.9, MID + HW, zt), B_.P(PIER + 0.9, MID + HW, zt), B_.P(PIER + 0.9, MID + r1 + 0.1, zt), B_.P(PIER - 0.9, MID + r1 + 0.1, zt), (0, 0, 1), (128, 116, 106))


def ponte_vecchio(m, d, z):
    """Two flat arches of rubble with their parapets and the stone band under them."""
    a, b = OLD
    wall, band = (206, 200, 184), (186, 180, 166)
    arches = ((4.0, 17.6), (21.4, 38.6))
    zf = 223.4
    cut = []
    for s0, s1 in arches:
        L = s1 - s0
        rise = min(4.0, Z[0]((s0 + s1) / 2) - 1.0 - zf)
        cut.append(sk.arch((s0 + s1) / 2, zf, L, rise, rise=rise - 0.05, n=16))
    q = np.linspace(a, b, 21)
    G = Polygon([(a, 221.0), (b, 221.0), *[(s, Z[0](s) - 0.05) for s in q[::-1]]])
    for w, sg in ((-4.15, -1), (3.55, 1)):
        sd = Side(B_.p(a, w), B_.p(b, w)) if sg < 0 else Side(B_.p(b, w), B_.p(a, w))
        f = (lambda g: shapely.transform(g, lambda c: np.stack([c[:, 0] - a, c[:, 1]], 1))) if sg < 0 else (lambda g: shapely.transform(g, lambda c: np.stack([b - c[:, 0], c[:, 1]], 1)))
        sd.panel(m, STONE, f(G.difference(shapely.union_all(cut))), wall, 0.0, 3.0)
        for c in cut:                                       # the ring of cut stones
            ring = c.buffer(0.62).difference(c).intersection(box(-9, zf + 0.35, 99, 260)).intersection(G)
            sd.plate(d, f(ring), (214, 208, 192), 0, 0.05, STONE, 3.0)
        for s0, s1 in zip(q[:-1], q[1:]):
            z0, z1 = Z[0](s0), Z[0](s1)
            for w0, w1, lo, hi, col in ((-0.12, 0.42, -0.02, 0.88, wall), (-0.2, 0.5, 0.88, 1.02, band)):
                ws = [w + (-sg) * w0, w + (-sg) * w1]
                for ww in ws:
                    e = 1 if ww == max(ws) else -1
                    m.face(STONE, B_.P(s0, ww, z0 + lo), B_.P(s1, ww, z1 + lo), B_.P(s1, ww, z1 + hi), B_.P(s0, ww, z0 + hi), (*(e * B_.n), 0), col, 3.0)
                m.face(STONE, B_.P(s0, ws[0], z0 + hi), B_.P(s1, ws[0], z1 + hi), B_.P(s1, ws[1], z1 + hi), B_.P(s0, ws[1], z0 + hi), (0, 0, 1), col, 3.0)
        for s, e in ((a, -1), (b, 1)):
            zz = Z[0](s)
            m.face(STONE, B_.P(s, w - 0.5, zz - 0.1), B_.P(s, w + 0.5, zz - 0.1), B_.P(s, w + 0.5, zz + 1.02), B_.P(s, w - 0.5, zz + 1.02), (*(e * B_.t), 0), band, 3.0)
    for c in cut:                                           # the vaults
        x = np.array(c.exterior.coords)
        x = x[x[:, 1] > zf + 0.01]
        x = x[np.argsort(x[:, 0])]
        cx = x[:, 0].mean()
        x = np.vstack([[x[0, 0], zf - 2], x, [x[-1, 0], zf - 2]])
        for p, r in zip(x[:-1], x[1:]):
            if np.hypot(*(r - p)) < 1e-6:
                continue
            nz = np.array([-(r - p)[1], (r - p)[0]])
            nz = nz if (np.array([cx, zf]) - p) @ nz > 0 else -nz
            m.face(STONE, B_.P(p[0], -4.15, p[1]), B_.P(r[0], -4.15, r[1]), B_.P(r[0], 3.55, r[1]), B_.P(p[0], 3.55, p[1]), (*(nz[0] * B_.t), nz[1]), (190, 184, 170), 3.0)
    s = b                                                   # the end over the river bank
    m.face(STONE, B_.P(s, -4.15, 219.0), B_.P(s, 3.55, 219.0), B_.P(s, 3.55, Z[0](s) - 0.05), B_.P(s, -4.15, Z[0](s) - 0.05), (*B_.t, 0), wall, 3.0)


# ------------------------------------------------------------------ the ground round the school
def paint(root, asphalt):
    """The terrain's asphalt under the outlines `asphalt` (frame): no grass grows there."""
    import walls as pw
    from breno import Ground
    from cadenazzo_strada import write
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    name = f"{lv}/theTerrain.ter"
    if name not in zi.NameToInfo:
        return
    g = Ground(root, lv)
    data = zi.read(name)
    n, _, lay, names = pw.read_ter(data)
    if "Asphalt" not in names:
        return
    lay = np.array(lay).reshape(n, n)
    for poly in asphalt:
        a, b, c, d = poly.bounds
        i0, i1 = (int((k.ORIGIN[0] + t - g.x0) / g.sq) + e for t, e in ((a, 0), (c, 2)))
        j0, j1 = (int((k.ORIGIN[1] + t - g.y0) / g.sq) + e for t, e in ((b, 0), (d, 2)))
        yy, xx = np.mgrid[j0:j1, i0:i1]
        on = shapely.contains_xy(poly, xx * g.sq + g.x0 - k.ORIGIN[0], yy * g.sq + g.y0 - k.ORIGIN[1])
        lay[yy, xx] = np.where(on, names.index("Asphalt"), lay[yy, xx])
    p = 5 + 2 * n * n
    write(zi, {name: data[:p] + lay.astype(np.uint8).tobytes() + data[p + n * n:]})


# the pollarded limes of the avenue, read off the survey: (first, last, across) along the workshop's frame, every 6 m
LIMES = ((-141.5, -21.5, -15.3), (17.0, 41.0, -15.4), (53.0, 71.0, -15.8), (101.0, 107.0, -16.0), (2.5, 59.0, -5.0), (-170.0, -164.0, -6.3), (-170.0, -164.0, -14.5))
LIME, LIME_H = "tree_beech_small_d", 11.71


def limes(root, houses):
    """The rows of low trees on both sides of the avenue; what stood in their place goes."""
    from breno import Ground
    from icec_dintorni import W_
    from lugano_lago import _replace
    lv = os.path.join(root, "levels", LEVEL_NAME)
    f = os.path.join(lv, "forest", f"{LIME}.forest4.json")
    managed = os.path.join(lv, "art", "forest", "managedItemData.json")
    if not os.path.exists(f) or LIME not in json.load(open(managed)):
        print("icec: no forest of", LIME, "in this level, the avenue stays without its rows", flush=True)
        return
    houses = shapely.union_all(houses)
    P = [W_.p(s, w) for s0, s1, w in LIMES for s in np.linspace(s0, s1, round((s1 - s0) / 6.0) + 1)]
    P = np.array([p for p in P if shapely.distance(houses, Point(p)) > 0.4]) + k.ORIGIN
    for t in glob.glob(os.path.join(lv, "forest", "tree_*.forest4.json")):
        L = [x for x in open(t, encoding="utf-8").read().splitlines() if x.strip()]
        if L:
            Q = np.array([json.loads(x)["pos"][:2] for x in L])
            far = np.array([np.hypot(*(P - q).T).min() if abs(q - P[0]).max() < 400 else 99.0 for q in Q])
            if (far < 3.5).any():
                _replace(t, "".join(x + "\n" for x, e in zip(L, far) if e >= 3.5))
    g, rng = Ground(root, f"levels/{LEVEL_NAME}"), np.random.default_rng(32)
    new = [json.dumps({"ctxid": 1, "pos": [round(x, 3), round(y, 3), round(float(g(x, y)) - 0.1, 3)], "rotationMatrix": bng.rot_local_x_to(rng.uniform(0, 2 * np.pi)),
                       "scale": round(rng.uniform(5.4, 6.2) / LIME_H, 4), "type": LIME}, separators=(",", ":")) for x, y in P.tolist()]
    old = open(f, encoding="utf-8").read()
    _replace(f, old + ("" if not old or old.endswith("\n") else "\n") + "\n".join(new) + "\n")
    print(f"icec: {len(new)} limes along the avenue", flush=True)


def weed(root, houses, paved):
    """Out of the forest: all that stands in the houses, the grass and bushes on the paved ground."""
    from lugano_lago import _replace
    houses = shapely.union_all(houses)
    paved = shapely.union_all([houses, *paved])
    gone = 0
    for f in glob.glob(os.path.join(root, "levels", LEVEL_NAME, "forest", "*.forest4.json")):
        kind = os.path.basename(f)
        area = paved if kind.startswith(("edge_", "grass", "fern", "bush")) else houses
        L = [x for x in open(f, encoding="utf-8").read().splitlines() if x.strip()]
        if not L:
            continue
        P = np.array([json.loads(x)["pos"][:2] for x in L]) - np.array(k.ORIGIN)
        kill = shapely.contains_xy(area, P[:, 0], P[:, 1])
        if kill.any():
            gone += int(kill.sum())
            keep = [x for x, q in zip(L, kill) if not q]
            _replace(f, "\n".join(keep) + "\n" if keep else "")
    print(f"icec: {gone} plants out of the houses and the paved ground", flush=True)


BUILDINGS = [("Passerella", Point(-69.6, -78.9).buffer(0.3), 0.0, 1.0, passerella)]


def textures():
    rng = np.random.default_rng(2011)
    A = k.atlas(1024)
    im = Image.new("RGBA", (512, 140), (0, 0, 0, 0))
    q = ImageDraw.Draw(im)
    for x in range(4, 512, 18):
        q.rectangle([x, 0, x + 3, 140], fill=(112, 58, 40, 255))
    A.put("ringhiera", im)
    return k.files_of(A, rng), A
