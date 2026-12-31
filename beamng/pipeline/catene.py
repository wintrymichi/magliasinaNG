"""The chain stores the hand-made steps did not build (2026-12-21, michi: "per le migros i denner ... parti da quelli
del malcantone e per tutto il ticino fai una specie di media"): finishing step `catene`.

What the hand-made chain stores of the Malcantone have in common (negozi_magliaso: Denner, Coop Pronto, McDonald's;
caslano_flp and bioggio: Migros; bioggio: Coop, Aldi; coop_caslano: Coop) and the generic shop fronts lack:
  - a fascia all round the top of the building in the chain's colour (Denner's red band, Migros' and Coop's white
    band with the orange name), 8 cm proud of the walls;
  - the name with the logo on that band, over the side that faces the road (shopfronts.sign_image: the parodies of
    shopfronts.BRANDS, the same as the hand-made ones: MIGRUS, Coup, DINNER, ALDA, LIDAL ...);
  - a pylon by the road: a dark grey post with the name panel on both faces, on a concrete foot.
Only where OSM has the shop (shopfronts.load_places: brand of BRANDS among CHAINS, not in shopfronts.HANDMADE); a
store whose façade shopfronts already dressed with its own light box keeps that and gets only the band ends and the
pylon. A building under 3.5 m of wall or with a pitched roof (a corner shop in an old house) gets no band, only a
pylon when there is a free spot 1-4 m from the road edge.

Pieces go in MissionGroup/buildings/catene, one shape per store (art/shapes/buildings/catene). Not idempotent.
    python catene.py <level root>
"""
import json, math, os, shutil, sys, tempfile, time, zipfile
import numpy as np
import shapely
from scipy.spatial import cKDTree
import bng
import case_auto as ca
import facade_relief as fr
import lamps as pl
import shopfronts as sf
import sidewalks

LEVEL_NAME, ZONE = ca.LEVEL_NAME, ca.ZONE
GROUP = "catene"
D = "art/shapes/buildings/catene"
CHAINS = {"coop", "coop_pronto", "migros", "migrolino", "denner", "lidl", "aldi", "volg", "spar", "crai", "manor",
          "jumbo", "coop_city", "voi", "otto", "landi", "topcc", "aligro", "obi", "interdiscount", "fust"}
NEAR = 18.0                   # m from the OSM point to the building's walls
BAND_MIN_WALL = 3.5           # m of wall under the eaves for a fascia
PROUD = 0.08
PYLON_H = 6.0
TOWN_H = 16.0                 # m: a taller building is not the store's own (Ticino zones)
PANEL = (1.6, 1.1)            # m, the name panel on the pylon
DARK = (52, 54, 56)
CONCRETE = (182, 180, 174)
CELL = (1024, 256)            # px of a band sign; the pylon panel is 512 x 352


def buildings(zi, lv):
    """[(hull, wall points (k, 3), shape name)] of every house of the building shapes (the walls' components)."""
    items = pl.read_items(zi, f"{lv}/main/MissionGroup/buildings/items.level.json")
    out = []
    for o in items:
        sn = o.get("shapeName", "").lstrip("/")
        if o.get("class") != "TSStatic" or sn not in zi.NameToInfo or "/buildings/bld_" not in sn:
            continue
        pos = np.asarray(o.get("position", [0, 0, 0]), np.float64)
        V, N, T, C, parts, _ = fr.parse_near(zi.read(sn).decode("utf-8"))
        if C is None:
            continue
        W = V + pos
        pm = {}
        for m, ix in parts:
            pm.setdefault(m, []).append(ix)
        wm = [m for m in ca.WALL_MATS if m in pm]
        if not wm:
            continue
        wall_ix = np.concatenate([np.concatenate(pm[m]) for m in wm])
        tris = W[wall_ix[:, 0]].reshape(-1, 3, 3)
        lab = ca.components(tris)
        for h in range(lab.max() + 1):
            pts = tris[lab == h].reshape(-1, 3)
            if len(pts) < 9:
                continue
            hull = shapely.concave_hull(shapely.MultiPoint(pts[:, :2]), ratio=0.25)
            if hull.geom_type != "Polygon" or hull.area < 20.0:
                hull = shapely.MultiPoint(pts[:, :2]).convex_hull
            if hull.geom_type != "Polygon" or hull.area < 20.0:
                continue
            out.append((hull, pts, sn))
    return out


def edge_tops(pts, a, b, foot):
    """Wall top over the edge a-b: the highest wall points within 0.6 m of it, by stretch."""
    e = b - a
    L = float(np.linalg.norm(e))
    t = e / L
    n = np.array([-t[1], t[0]])
    d = pts[:, :2] - a
    s, o = d @ t, d @ n
    near = (np.abs(o) < 0.7) & (s > -0.3) & (s < L + 0.3)
    if near.sum() < 3:
        return None
    return float(np.percentile(pts[near, 2], 95))


class Shape:
    """One store's pieces (bng.MeshBuilder per material, vertices relative to the origin)."""

    def __init__(self, origin):
        self.o = np.asarray(origin, float)
        self.parts = {}
        self.signs = []                           # (atlas cell, quad): uvs once the atlas is packed

    def quad(self, mat, P, uv, col):
        P = np.asarray(P, float) - self.o
        n = np.cross(P[1] - P[0], P[3] - P[0])
        n = n / (np.linalg.norm(n) + 1e-12)
        V = P[[0, 1, 2, 0, 2, 3]]
        U = np.asarray(uv, float)[[0, 1, 2, 0, 2, 3]]
        c = np.r_[np.asarray(col, float) / 255.0, 1.0]
        L = self.parts.setdefault(mat, ([], [], [], []))
        L[0].append(V), L[1].append(np.tile(n, (6, 1))), L[2].append(U), L[3].append(np.tile(c, (6, 1)))

    def box(self, mat, c, t, w, d, z0, z1, col, skip=()):
        """A box centred on c (x, y), w along the unit vector t, d across it, z0..z1."""
        t = np.array([t[0], t[1], 0.0])
        n = np.array([-t[1], t[0], 0.0])
        c = np.array([c[0], c[1], 0.0])
        P = lambda u, v, z: c + t * u + n * v + np.array([0, 0, z])
        hw, hd = w / 2, d / 2
        F = {"+v": [P(-hw, hd, z0), P(hw, hd, z0), P(hw, hd, z1), P(-hw, hd, z1)],
             "-v": [P(hw, -hd, z0), P(-hw, -hd, z0), P(-hw, -hd, z1), P(hw, -hd, z1)],
             "+u": [P(hw, hd, z0), P(hw, -hd, z0), P(hw, -hd, z1), P(hw, hd, z1)],
             "-u": [P(-hw, -hd, z0), P(-hw, hd, z0), P(-hw, hd, z1), P(-hw, -hd, z1)],
             "+z": [P(-hw, -hd, z1), P(-hw, hd, z1), P(hw, hd, z1), P(hw, -hd, z1)],
             "-z": [P(-hw, -hd, z0), P(hw, -hd, z0), P(hw, hd, z0), P(-hw, hd, z0)]}
        for k, q in F.items():
            if k in skip:
                continue
            uv = [(0, 0), (1, 0), (1, 1), (0, 1)]
            self.quad(mat, q, uv, col)

    def builder(self):
        mb = bng.MeshBuilder()
        for mat, (V, N, U, C) in self.parts.items():
            mb.add(mat, np.concatenate(V), uvs=np.concatenate(U), normals=np.concatenate(N), colors=np.concatenate(C))
        return mb


class Atlas:
    """The band signs (CELL) and pylon panels in one texture, rows from the top."""

    def __init__(self):
        self.cells, self.y = [], 0

    def add(self, img):
        from PIL import Image
        img = img.convert("RGB")
        self.cells.append((img, self.y))
        self.y += img.size[1]
        return len(self.cells) - 1

    def image(self):
        from PIL import Image
        H = 1 << max(8, int(math.ceil(math.log2(max(self.y, 1)))))
        im = Image.new("RGB", (CELL[0], H), (255, 255, 255))
        self.H = H
        for img, y in self.cells:
            im.paste(img, (0, y))
        return im

    def uv(self, k):
        img, y = self.cells[k]
        w, h = img.size
        return (0.0, 1 - (y + h) / self.H, w / CELL[0], 1 - y / self.H)


def catene_step(root, report=None):
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    gi = f"{lv}/main/MissionGroup/buildings/{GROUP}/items.level.json"
    if gi in zi.NameToInfo:
        print("catene: the level has the chain stores already, nothing done", flush=True)
        return 0
    places, _ = sf.load_places(sf.swiss_area())
    import luoghi
    import stazioni_ticino
    own = shapely.unary_union(stazioni_ticino.areas()           # the stations, the restaurant and the shopping centres by hand carry their own signs
                              + [luoghi.outline(p).buffer(2) for p in luoghi.places("mcd_locarno")]
                              + [luoghi.outline(p) for kind in ("lugano_sud", "aree_a2", "serfontana", "muralto", "via_zurigo") for p in luoghi.places(kind)])
    stores = [p for p in places if p.brand in CHAINS and not own.contains(shapely.Point(*p.p))]
    if os.environ.get("CATENE_ONLY"):
        stores = [p for p in stores if p.id in os.environ["CATENE_ONLY"].split(",")]
    print("catene: chain stores without a hand-made model", len(stores), flush=True)
    rep = {"stores": len(stores), "bands": 0, "signs": 0, "pylons": 0, "skipped": {}}
    if not stores:
        return rep
    blds = buildings(zi, lv)
    btree = shapely.STRtree([b[0] for b in blds])
    ai = sidewalks.ai_lines(zi, lv)
    aitree = cKDTree(ai[:, :2]) if len(ai) else None
    ground = ca.pc.Ground(root, lv)
    fronts = shop_front_points(zi, lv)
    A = Atlas()
    shapes = []

    def road_clear(q):
        """Distance from q to the nearest road edge (negative on the road)."""
        if aitree is None:
            return 99.0
        idx = aitree.query_ball_point(q, 20.0)
        if not idx:
            return 99.0
        return float(min(np.hypot(*(ai[i, :2] - q)) - ai[i, 2] for i in idx))

    for p in stores:
        P = shapely.Point(*p.p)
        k = btree.query(P.buffer(NEAR), predicate="intersects")
        if not len(k):
            rep["skipped"]["no building"] = rep["skipped"].get("no building", 0) + 1
            continue
        k = min(k, key=lambda i: blds[i][0].distance(P) - 1e-3 * blds[i][0].area)
        hull, pts, _ = blds[k]
        foot = float(np.percentile(pts[:, 2], 3))
        ring = np.array(hull.exterior.coords)[:-1]
        if shapely.LinearRing(np.r_[ring, ring[:1]]).is_ccw is False:
            ring = ring[::-1]
        n = len(ring)
        tops = []
        for i in range(n):
            tops.append(edge_tops(pts, ring[i], ring[(i + 1) % n], foot))
        valid = [t for t in tops if t is not None]
        if not valid:
            rep["skipped"]["no walls"] = rep["skipped"].get("no walls", 0) + 1
            continue
        # the main roof's height: the top with the most perimeter within 0.6 m of it; a flat roof when that is 40 %
        # of the perimeter or more (a lower wing or an annex makes its own edges lower: no band there)
        lens = np.array([np.linalg.norm(ring[(i + 1) % n] - ring[i]) for i in range(n)])
        tv = np.array([t if t is not None else -1e9 for t in tops])
        share = [(lens[np.abs(tv - t) < 0.6].sum(), t) for t in valid]
        best_share, ztop = max(share)
        # ... and no gable rising over the eaves
        flat = best_share >= 0.4 * lens.sum() and float(np.percentile(pts[:, 2], 99.5)) - ztop < 0.8
        if ZONE and (not flat or ztop - foot > TOWN_H):
            # the towns of Ticino: a store on the ground floor of an old house or of a block of flats has its shop
            # front only (shopfronts.py), no fascia round the seventh floor and no pylon in the lane
            rep["skipped"]["ground floor of a town house"] = rep["skipped"].get("ground floor of a town house", 0) + 1
            continue
        S = Shape((hull.centroid.x, hull.centroid.y, foot))
        # the side towards the road: the longest edge whose middle is closest to a road
        best, bi = None, None
        for i in range(n):
            a, b = ring[i], ring[(i + 1) % n]
            L = float(np.linalg.norm(b - a))
            if L < 4.0:
                continue
            mid = 0.5 * (a + b)
            score = road_clear(mid) - 0.3 * L
            if best is None or score < best:
                best, bi = score, i
        dressed = bi is not None and fronts is not None and len(fronts) and \
            cKDTree(fronts[:, :2]).query(0.5 * (ring[bi] + ring[(bi + 1) % n]))[0] < 6.0
        # fascia all round
        bg, fg, ac = (tuple(c) for c in p.colours)
        band_col = bg if sum(bg) < 690 else (250, 250, 248)
        if flat and ztop - foot >= BAND_MIN_WALL:
            hb = float(np.clip(0.18 * (ztop - foot), 0.8, 1.25))
            z0, z1 = ztop - hb, ztop + 0.12
            out = shapely.Polygon(ring).buffer(PROUD, join_style="mitre")
            R = np.array(out.exterior.coords)[:-1]
            if shapely.LinearRing(np.r_[R, R[:1]]).is_ccw is False:
                R = R[::-1]
            for i in range(len(R)):
                a, b = R[i], R[(i + 1) % len(R)]
                L = float(np.linalg.norm(b - a))
                if L < 0.05:
                    continue
                te = edge_tops(pts, a, b, foot)
                if te is None or abs(te - ztop) > 0.6:
                    continue
                q = [np.r_[a, z0], np.r_[b, z0], np.r_[b, z1], np.r_[a, z1]]
                S.quad("mp_catene_metal", q, [(0, 0), (L, 0), (L, 1), (0, 1)], band_col)
            rep["bands"] += 1
            # the name over the road side, 6 cm in front of the band
            if bi is not None and not dressed:
                a, b = ring[bi], ring[(bi + 1) % n]
                e = b - a
                L = float(np.linalg.norm(e))
                t = e / L
                nn = np.array([t[1], -t[0]])            # outward of a ccw ring
                Ls = float(np.clip(0.5 * L, 3.0, 14.0))
                hs = min(hb + 0.3, 1.6)
                img = sf.sign_image(p, CELL[0], max(64, int(round(CELL[0] * hs / Ls))))
                ci = A.add(img)
                mid = 0.5 * (a + b) + nn * (PROUD + 0.06)
                zc = 0.5 * (z0 + z1)
                # seen from outside (nn), left to right runs along +t on a ccw ring
                pa, pb = mid - t * Ls / 2, mid + t * Ls / 2
                S.signs.append((ci, [np.r_[pa, zc - hs / 2], np.r_[pb, zc - hs / 2], np.r_[pb, zc + hs / 2],
                                     np.r_[pa, zc + hs / 2]]))
                rep["signs"] += 1
        else:
            rep["skipped"]["no band (pitched roof or low)"] = rep["skipped"].get("no band (pitched roof or low)", 0) + 1
        # the pylon: on the road side, 1-4 m from the road edge, not on a road, not in the building
        if bi is not None:
            a, b = ring[bi], ring[(bi + 1) % n]
            e = b - a
            L = float(np.linalg.norm(e))
            t = e / L
            nn = np.array([t[1], -t[0]])
            spot = None
            for s_ in (0.1, 0.9, 0.0, 1.0, 0.5):
                for d_ in np.arange(2.5, 14.0, 0.5):
                    q = a + e * s_ + nn * d_
                    c_ = road_clear(q)
                    if 1.0 <= c_ <= 4.0 and not btree.query(shapely.Point(*q).buffer(1.2), predicate="intersects").size:
                        spot = q
                        break
                if spot is not None:
                    break
            if spot is not None:
                g = ground(*spot)
                S.box("mp_catene_metal", spot, t, 1.0, 1.4, g - 0.3, g + 0.25, CONCRETE, skip=("-z",))
                S.box("mp_catene_metal", spot, t, PANEL[0] + 0.1, 0.4, g + 0.25, g + PYLON_H, DARK, skip=("-z",))
                ci = A.add(sf.sign_image(p, 512, int(512 * PANEL[1] / PANEL[0])))
                zt = g + PYLON_H - 0.25
                for sgn in (1, -1):
                    c0 = spot + nn * sgn * 0.21
                    # seen from the side sgn * nn, left to right runs along +t * sgn (the quad faces sgn * nn)
                    pa, pb = c0 - t * sgn * PANEL[0] / 2, c0 + t * sgn * PANEL[0] / 2
                    S.signs.append((ci, [np.r_[pa, zt - PANEL[1]], np.r_[pb, zt - PANEL[1]], np.r_[pb, zt],
                                         np.r_[pa, zt]]))
                rep["pylons"] += 1
        shapes.append((p, S))
        print("catene:", p.id, p.brand, "flat" if flat else "pitched", "top %.1f foot %.1f" % (ztop, foot),
              "parts", {k: len(v[0]) for k, v in S.parts.items()}, "signs", len(S.signs), flush=True)
    # textures, then the sign quads with their uvs
    tmp = tempfile.mkdtemp(prefix="magliaso_catene_")
    new_files = {}
    try:
        atlas = A.image()
        objs = []
        for p, S in shapes:
            for ci, q in S.signs:
                u0, v0, u1, v1 = A.uv(ci)
                S.quad("mp_catene_sign", q, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], (255, 255, 255))
            if not S.parts:
                continue
            mb = S.builder()
            rel = f"{D}/cat_{p.id}.dae"
            f = os.path.join(tmp, os.path.basename(rel))
            mb.write_dae(f, name="catena", origin=(0, 0, 0), detail=2)
            new_files[f"{lv}/{rel}"] = open(f, "rb").read()
            ob = bng.tsstatic(f"/levels/{LEVEL_NAME}/{rel}", tuple(S.o), collision=True)
            ob["__parent"] = GROUP
            ob["nightEmissive"] = "1"
            ob["nightEmissiveColor"] = "255 255 255"
            objs.append(ob)
        from PIL import Image
        for fn, im in (("t_catene_signs.png", atlas), ("t_catene_white.png", Image.new("RGB", (16, 16), (255,) * 3))):
            ap = os.path.join(tmp, fn)
            im.save(ap)
            new_files[f"{lv}/{D}/{fn}"] = open(ap, "rb").read()
        mf = os.path.join(tmp, "m.json")
        bng.write_materials(mf, materials(D))
        new_files[f"{lv}/{D}/{GROUP}.materials.json"] = open(mf, "rb").read()
        grp = f"{lv}/main/MissionGroup/buildings/items.level.json"
        gitems = [g for g in pl.read_items(zi, grp) if g.get("name") != GROUP]
        gitems.append({"name": GROUP, "class": "SimGroup", "persistentId": bng.pid(), "__parent": "buildings"})
        enc = lambda objs_: ("\n".join(json.dumps(x, separators=(",", ":")) for x in objs_) + "\n").encode("utf-8")
        new_files[grp] = enc(gitems)
        new_files[gi] = enc(objs)
        with zi.writer() as zo:
            for inf in zi.infolist():
                if inf.filename in new_files:
                    continue
                zo.keep(inf)
            now = time.localtime()[:6]
            for name, data in sorted(new_files.items()):
                zo.writestr(zipfile.ZipInfo(name, now), data)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    rep["seconds"] = round(time.time() - t0)
    print("catene:", rep, flush=True)
    if report:
        json.dump(rep, open(report, "w"), indent=1)
    return rep


def shop_front_points(zi, lv):
    """(n, 3) vertices of the shopfronts step's façade pieces (light boxes, bands), to leave a dressed front alone."""
    name = f"{lv}/main/MissionGroup/props/shopfronts/items.level.json"
    if name not in zi.NameToInfo:
        return None
    out = []
    for o in pl.read_items(zi, name):
        sn = o.get("shapeName", "").lstrip("/")
        if "/shop_front_" not in sn or sn not in zi.NameToInfo:
            continue
        V = fr.parse_near(zi.read(sn).decode("utf-8"))[0]
        out.append(V[::7] + np.asarray(o.get("position", [0, 0, 0]), float))
    return np.concatenate(out) if out else None


def materials(rel):
    L = f"/levels/{LEVEL_NAME}/{rel}"
    metal = bng.material("mp_catene_metal", color_map=f"{L}/t_catene_white.png", roughness=0.45, vert_color=True,
                         ground_type="METAL")
    sign = bng.material("mp_catene_sign", color_map=f"{L}/t_catene_signs.png", roughness=0.35, vert_color=True,
                        ground_type="METAL")
    # the signs are lit at night (the light boxes of the hand-made stores)
    sign["Stages"][0].update(emissiveMap=f"{L}/t_catene_signs.png", emissiveFactor=[0.6, 0.6, 0.6], instanceEmissive=True)
    return [metal, sign]


if __name__ == "__main__":
    catene_step(sys.argv[1])
