"""Petrol stations made like the hand-made ones, for every station no hand step built (2026-12-21, michi: "si
procedurali anche i benzinai eh"): finishing step `benzinai_auto`.

The "average" of the hand-made stations (benzinai.py, distributori_magliaso.py): the survey's canopy (a flat roof
piece with no walls under it, CANOPY_R m from the OSM station) is cut out of the building tiles and built again as
benzinai.Station builds it: a level slab CLEAR_H over the forecourt with the brand's fascia and letters, recessed
lights, posts at the island ends, Italy's petrol station kit for the islands, dispensers, payment terminal and
extinguisher (the game's own assets), a price totem by the road, and a refuel point at every dispenser side.

Only where OpenStreetMap has a station (fuel_stations.stations: amenity=fuel, or a fuel brand's charging point) AND
the survey has its canopy: a station without a canopy is left as it is (nothing invented). A station already built
by hand has refuel points (facilities.facilities.json): those within HAND_R m are skipped, so on the Malcantone this
step only finds the ones the hand steps left. The brands are the parodies of fuel_stations.BRANDS; the four that
benzinai.py drew (Ene, Migrul, SOKAR, OP) keep its pictures, the others get letters and a totem drawn the same way.

Pieces in MissionGroup/props/benzinai_auto, materials mp_benzauto_* (benzinai's under another name, its own atlas).
Not idempotent (refuses a level that has the group).
    python benzinai_auto.py <level root>
"""
import json, math, os, shutil, sys, tempfile, time, zipfile
import numpy as np
import shapely
from PIL import Image, ImageDraw
from scipy.spatial import cKDTree
import bng
import benzinai as bz
import case_auto as ca
import da_renato as dr
import facade_relief as fr
import fuel_stations as fs
import lamps as pl
from distributori_magliaso import Frame, Ground
from config import LEVEL_NAME, ZONE

GROUP = "benzinai_auto"
REL = f"art/shapes/{GROUP}"
CANOPY_R = 25.0
CANOPY_AREA = (40.0, 700.0)
CANOPY_HAG = (3.0, 7.5)        # m: the median height of a canopy piece over the terrain
FLAT_SHARE = 0.6               # of its area within 18 deg of level
MIN_W = 4.5                    # m: a narrower roof is an eave or a lean-to, not a canopy over islands
WALL_AREA = 15.0               # m2 of wall standing under it: a building, not a canopy
EDGE_WALLS = 0.3               # share of the outline with a wall under it: a house (Ticino zones, fuel_stations.wall_share)
HAND_R = 45.0                  # m from a refuel point already in the level: the station is done
WHITE = (242, 242, 238)
# brand -> letters cell, totem cell, fascia colour, bands [(z0, z1, colour)] from the fascia's bottom, post colour,
# Italy dispenser
KNOWN = {
    "ene": ("ene_letters", "ene_totem", bz.ENI_GREY, ((bz.FASCIA - 0.28, bz.FASCIA, bz.ENI_YELLOW),), (236, 236, 234), "pump_b"),
    "migrul": ("migrul_letters", "migrul_totem", bz.MIG_DARK, ((0.0, 0.12, bz.MIG_ORANGE),), (200, 40, 30), "pump_a"),
    "migrolini": ("migrul_letters", "migrul_totem", bz.MIG_DARK, ((0.0, 0.12, bz.MIG_ORANGE),), (200, 40, 30), "pump_a"),
    "sokar": ("sokar_letters", "sokar_totem", WHITE, ((0.0, 0.1, bz.SOK_BLUE),), (225, 227, 229), "pump_b"),
}


def brand_cells(brands):
    """benzinai.textures' extra: letters and a totem for every brand not drawn there."""
    F = dr._font

    def extra(A):
        for b in sorted(brands):
            if b in KNOWN:
                continue
            _, name, bg, fg, ac, logo = fs.BRANDS[b]
            ink = fg if bg in ((255, 255, 255),) else bg
            im = Image.new("RGBA", (1600, 300), (0, 0, 0, 0))
            d = ImageDraw.Draw(im)
            fs.emblem(d, logo, (20, 20, 280, 280), ink, ac)
            d.text((320, 150), name.upper() if len(name) < 9 else name, font=F(bz.INTER_BL, 200 if len(name) < 10 else 140),
                   fill=tuple(ink) + (255,), anchor="lm")
            A.put(f"{b}_letters", im)

            def head(d, box, logo=logo, name=name, bg=bg, fg=fg, ac=ac):
                d.rectangle([0, 0, 499, 470], fill=tuple(bg))
                fs.emblem(d, logo, (150, 40, 350, 240), fg, ac)
                dr._ctext(d, (10, 270, 490, 420), name, F(bz.INTER_BL, 100 if len(name) < 9 else 64), tuple(fg))
            body = tuple(int(c * 0.35) for c in bg) if sum(bg) > 600 else tuple(bg)
            A.put(f"{b}_totem", bz._totem(tuple(bg), head, body,
                                          (("95", (0, 150, 70), "1.78"), ("98", (0, 90, 170), "1.90"),
                                           ("diesel", (40, 40, 40), "1.86"))))
    return extra


def style(b):
    if b in KNOWN:
        return KNOWN[b]
    _, name, bg, fg, ac, logo = fs.BRANDS[b]
    fascia = tuple(bg)
    band = tuple(ac) if bg == (255, 255, 255) else tuple(fg)
    return (f"{b}_letters", f"{b}_totem", fascia, ((0.0, 0.14, band),), (230, 230, 228), "pump_b")


def roof_pieces(zi, lv, pts, R=90.0):
    """Roof and wall triangles (world) of the building shapes near the points: (roofs (k,3,3), walls (m,3,3))."""
    P = np.asarray(pts, float).reshape(-1, 2)
    roofs, walls = [], []
    items = pl.read_items(zi, f"{lv}/main/MissionGroup/buildings/items.level.json")
    for o in items:
        sn = o.get("shapeName", "").lstrip("/")
        if o.get("class") != "TSStatic" or sn not in zi.NameToInfo or "/buildings/bld_" not in sn:
            continue
        pos = np.asarray(o.get("position", [0, 0, 0]), float)
        V, N, T, C, parts, _ = fr.parse_near(zi.read(sn).decode("utf-8"))
        W = V + pos
        for m, ix in parts:
            t = W[ix[:, 0]].reshape(-1, 3, 3)
            c = t.mean(1)[:, :2]
            near = np.zeros(len(t), bool)
            for p in P:
                near |= np.hypot(*(c - p).T) < R
            if not near.any():
                continue
            if m in fs.CANOPY_ROOFS:
                roofs.append(t[near])
            elif m in ca.WALL_MATS:
                walls.append(t[near])
    cat = lambda L: np.concatenate(L) if L else np.zeros((0, 3, 3))
    return cat(roofs), cat(walls)


def canopy_of(p, roofs, walls, ground):
    """The survey canopy of the station at p: ([shapely polygons], median height over the ground) or (None, why)."""
    n = np.cross(roofs[:, 1] - roofs[:, 0], roofs[:, 2] - roofs[:, 0])
    area = 0.5 * np.linalg.norm(n, axis=1)
    nz = np.abs(n[:, 2]) / np.maximum(2 * area, 1e-12)
    near = np.hypot(*(roofs.mean(1)[:, :2] - p).T) < CANOPY_R + 30
    idx = np.flatnonzero(near & (nz > 0.3))
    if not len(idx):
        return None, "no roof"
    R = roofs[idx]
    k, lab = fs._pieces(R)
    wc = walls.mean(1) if len(walls) else np.zeros((0, 3))
    wa = 0.5 * np.linalg.norm(np.cross(walls[:, 1] - walls[:, 0], walls[:, 2] - walls[:, 0]), axis=1) if len(walls) else np.zeros(0)
    good, why = [], "no piece near"
    for c in range(k):
        sel = lab == c
        T = R[sel]
        poly = fs._poly(T)
        if poly.is_empty or poly.geom_type != "Polygon":
            continue
        d = poly.distance(shapely.Point(p))
        if d > CANOPY_R:
            continue
        a = area[idx[sel]]
        if not CANOPY_AREA[0] <= poly.area <= CANOPY_AREA[1]:
            why = "size %.0f" % poly.area
            continue
        V = T.reshape(-1, 3)
        hag = float(np.median([V[i, 2] - ground.xy(V[i, 0], V[i, 1]) for i in range(0, len(V), max(1, len(V) // 60))]))
        if not CANOPY_HAG[0] <= hag <= CANOPY_HAG[1]:
            why = "height %.1f" % hag
            continue
        if a[nz[idx[sel]] > 0.95].sum() < FLAT_SHARE * a.sum():
            why = "not flat"
            continue
        inner = poly.buffer(-0.8)
        if len(wc) and not inner.is_empty:
            ins = np.flatnonzero(shapely.contains_xy(inner, wc[:, 0], wc[:, 1]))
            # only walls standing on the ground count: the survey hangs a skirt from many canopies' edges
            # (buildings_mesh.close_roofs), as much wall area as the canopy has roof
            foot = np.array([walls[i, :, 2].min() - ground.xy(*wc[i, :2]) for i in ins])
            if len(ins) and wa[ins[foot < 1.0]].sum() > WALL_AREA:
                why = "walls under it"
                continue
        if ZONE and len(wc):
            # walls along the edge, standing on the ground: a house with a flat roof (Lugano: 12 of 17 "canopies" were)
            near_ = np.flatnonzero(shapely.dwithin(poly.exterior, shapely.points(wc[:, :2]), 0.8))
            foot = np.array([walls[i, :, 2].min() - ground.xy(*wc[i, :2]) for i in near_])
            if len(near_) and wa[near_[foot < 1.0]].sum() > EDGE_WALLS * poly.exterior.length * hag:
                why = "walls round it"
                continue
        mr = np.asarray(poly.minimum_rotated_rectangle.exterior.coords)
        if min(np.hypot(*(mr[1] - mr[0])), np.hypot(*(mr[2] - mr[1]))) < MIN_W:
            why = "narrow"
            continue
        good.append((d, poly, hag))
    if not good:
        return None, why
    good.sort(key=lambda g: g[0])
    d0, p0, h0 = good[0]
    # a station with two canopies side by side (Eni at Tresa): the others as near and as high
    return [p0] + [g[1] for g in good[1:] if g[1].distance(p0) < 5.0 and abs(g[2] - h0) < 1.0], h0


def frame_of(poly, roads_tree, roads_xy):
    """Frame on the canopy's rectangle: u along its long side from a corner, the canopy at v in [v0, v1]."""
    rect = poly.minimum_rotated_rectangle
    R = np.asarray(rect.exterior.coords)[:4]
    e0, e1 = R[1] - R[0], R[2] - R[1]
    if np.hypot(*e0) >= np.hypot(*e1):
        O, t, L, W = R[0], e0, np.hypot(*e0), np.hypot(*e1)
    else:
        O, t, L, W = R[1], e1, np.hypot(*e1), np.hypot(*e0)
    az = math.degrees(math.atan2(t[0], t[1]))
    F = Frame(O, az)
    _, vc = F.uv(np.asarray(rect.centroid.coords)[0])
    v0, v1 = (0.0, W) if vc > 0 else (-W, 0.0)
    # which side of v the road is on
    _, k = roads_tree.query(np.asarray(rect.centroid.coords)[0])
    _, vr = F.uv(roads_xy[k])
    road_side = "v1" if vr > (v0 + v1) / 2 else "v0"
    return F, float(L), v0, v1, road_side


def build(st, b, L, v0, v1, road_side, totem=True):
    letters, totem_cell, fascia, bands, post_col, pump = style(b)
    W = v1 - v0
    zc = st.gmax([(0, v0), (L, v0), (L, v1), (0, v1)]) + bz.CLEAR_H
    sides = (road_side, "u0", "u1")
    st.canopy(0.0, L, v0, v1, zc, fascia, bands=bands, letters=(letters, min(5.0, L * 0.4)), sides=sides)
    n_rows = int(np.clip(round(W / 4.8), 1, 3))
    n_isl = int(np.clip((L - 2.0) // 9.5, 1, 3))
    seg = (L - 2.0) / n_isl
    il = float(min(7.0, seg - 2.5))
    for r in range(n_rows):
        vc = v0 + W * (r + 0.5) / n_rows
        for i in range(n_isl):
            uc = 1.0 + seg * (i + 0.5)
            if il < 3.0:
                continue
            st.island(uc - il / 2, uc + il / 2, vc, pump=pump, n=2 if il >= 5.0 else 1)
            st.post(uc - il / 2 + 0.3, vc, zc, post_col, round_=b == "ene")
            st.post(uc + il / 2 - 0.3, vc, zc, post_col, round_=b == "ene")
    if not totem:
        return zc
    # the totem at the canopy's end nearer the road, out beyond the corner
    vt = (v1 + 2.0) if road_side == "v1" else (v0 - 2.0)
    step = (0.0, 1.0) if road_side == "v0" else (0.0, -1.0)
    st.totem(-3.0, vt, totem_cell, w=1.3, h=5.5, col=fascia if sum(fascia) < 600 else (236, 236, 234), step=step)
    return zc


def hand_pumps(zi, lv):
    """(n, 2) positions of the refuel areas already in the level (the hand-made stations)."""
    out = []
    for f in zi.namelist():
        if not f.endswith("items.level.json") or "/MissionGroup/" not in f:
            continue
        txt = zi.read(f).decode("utf-8", "replace")
        if "BeamNGGameplayArea" not in txt:
            continue
        for l in txt.splitlines():
            if '"BeamNGGameplayArea"' in l and "pump" in l:
                o = json.loads(l)
                out.append(o["position"][:2])
    return np.asarray(out, float).reshape(-1, 2)


def benzinai_auto_step(root, report=None):
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    gi = f"{lv}/main/MissionGroup/props/{GROUP}/items.level.json"
    if gi in zi.NameToInfo:
        print("benzinai_auto: the level has the stations already, nothing done", flush=True)
        return 0
    roads = fs.Roads(zi, lv)
    sts, why = fs.stations(roads)
    hp = hand_pumps(zi, lv)
    rep = {"osm_stations": len(sts), "left_out": why, "hand_made": 0, "no_canopy": {}, "built": []}
    if len(hp):
        ht = cKDTree(hp)
        keep = []
        for s in sts:
            if ht.query([s["x"], s["y"]])[0] < HAND_R:
                rep["hand_made"] += 1
            else:
                keep.append(s)
        sts = keep
    if os.environ.get("BENZ_AUTO_ONLY"):
        sts = [s for s in sts if str(s["id"]) in os.environ["BENZ_AUTO_ONLY"].split(",")]
    sts = [s for s in sts if CHARGING_OK(s)]
    print("benzinai_auto: stations to build", [(s["id"], s["brand"]) for s in sts], flush=True)
    if not sts:
        print("benzinai_auto:", rep, flush=True)
        if report:
            json.dump(rep, open(report, "w"), indent=1)
        return rep
    ground = Ground(root, lv)
    pts = np.array([[s["x"], s["y"]] for s in sts])
    roofs, walls = roof_pieces(zi, lv, pts)
    rxy = roads.P if hasattr(roads, "P") else None
    sites = []
    for s in sts:
        p = np.array([s["x"], s["y"]])
        polys, info = canopy_of(p, roofs, walls, ground)
        if polys is None:
            rep["no_canopy"][str(s["id"])] = info
            continue
        sites.append((s, polys))
    brands = {s["brand"] for s, _ in sites}
    files, A = bz.textures(brand_cells(brands))
    rtree = cKDTree(roads.tree.data)
    cent = [np.asarray(ps[0].centroid.coords)[0] for _, ps in sites]
    roads_bz = bz.Roads(root, lv, cent)
    built, items, rects_all = [], [], []
    new_files = {}
    tmpd = tempfile.mkdtemp(prefix="benzauto_")
    try:
        for s, polys in sites:
            pumps, zone_pts, info = [], [], []
            for j, poly in enumerate(polys):
                F, L, v0, v1, road_side = frame_of(poly, rtree, roads.tree.data)
                key = f"auto_{s['id']}_{j}"
                st = bz.Station(key, F, ground, A, roads_bz)
                zc = build(st, s["brand"], L, v0, v1, road_side, totem=j == 0)
                rects_all.append((key, F, None, None, [(-0.5, L + 0.5, v0 - 0.5, v1 + 0.5)], None))
                origin = np.array([*F.W(L / 2, (v0 + v1) / 2, 0)[:2], round(st.g(L / 2, (v0 + v1) / 2), 1)])
                for mesh, kind, col in ((st.m, "", True), (st.d, "_decor", False)):
                    if not mesh.parts:
                        continue
                    name = f"benzauto_{s['id']}_{j}{kind}"
                    mb = mesh.builder(origin)
                    p_ = os.path.join(tmpd, name + ".dae")
                    mb.write_dae(p_, name=name, origin=origin, detail=2, orient=False)
                    sp = f"{lv}/{REL}/{name}.dae"
                    new_files[sp] = open(p_, "rb").read().replace(b"mp_benzinai_", b"mp_benzauto_")
                    o = bng.tsstatic("/" + sp, origin, collision=col)
                    o["__parent"] = GROUP
                    items.append(o)
                for o in st.items:
                    o["__parent"] = GROUP
                items += st.items
                pumps += st.pumps
                zone_pts += [F.W(a, b_, 0)[:2] for a, b_ in ((-1, v0 - 1), (L + 1, v0 - 1), (L + 1, v1 + 1), (-1, v1 + 1))]
                info.append({"canopy": [round(L, 1), round(float(v1 - v0), 1)], "ceiling": round(float(zc), 2),
                             "italy_pieces": len(st.items)})
            hull = shapely.MultiPoint(np.asarray(zone_pts)).convex_hull
            zone = np.asarray(hull.exterior.coords)[:-1]
            title = fs.BRANDS[s["brand"]][1] + " " + (fs.village_of(zi, lv, s["x"], s["y"]) or "")
            built.append((f"auto_{s['id']}", title.strip(), pumps, zone))
            rep["built"].append({"id": s["id"], "brand": s["brand"], "dispensers": len(pumps) // 2, "canopies": info})
        # the survey canopies (and what hangs from them) out of the building tiles
        rule = bz.cut_rule_for(rects_all, ground)
        gone, drop = set(), {}
        for f in zi.namelist():
            if not f.endswith("items.level.json") or not any(f"/MissionGroup/{g}/" in f for g in bz.CUT_GROUPS):
                continue
            for l in zi.read(f).decode("utf-8").splitlines():
                if not l.strip():
                    continue
                o = json.loads(l)
                sn = o.get("shapeName", "").lstrip("/")
                if o.get("class") != "TSStatic" or sn not in zi.NameToInfo or not sn.endswith(".dae"):
                    continue
                if any(abs(x) > 1e-6 for x in (o.get("rotationMatrix") or [1, 0, 0, 0, 1, 0, 0, 0, 1])[1:4]):
                    continue
                pos = np.asarray(o.get("position", [0, 0, 0]), np.float64)
                s_ = zi.read(sn).decode("utf-8")
                V = fr.parse_near(s_)[0] + pos
                if not any((np.hypot(V[:, 0] - c[0], V[:, 1] - c[1]) < 70).any() for c in cent):
                    continue
                s2, nrem, _ = dr.rewrite_dae(s_, pos, rule)
                if nrem:
                    rep.setdefault("removed", {})[sn.rsplit("/", 1)[1]] = nrem
                    if "<triangles" in s2:
                        new_files[sn] = s2.encode("utf-8")
                    else:
                        gone.add(sn)
                        drop.setdefault(f, set()).add(o.get("persistentId"))
        for f, ids in drop.items():
            keep = [l for l in zi.read(f).decode("utf-8").splitlines() if l.strip() and json.loads(l).get("persistentId") not in ids]
            new_files[f] = ("\n".join(keep) + "\n").encode("utf-8")
        objs, added = bz.refuel(zi, lv, built, new_files)
        for o in objs:
            o["__parent"] = GROUP
        items += objs
        rep["refuel_added"] = added
        for fn_, im in files.items():
            p_ = os.path.join(tmpd, fn_.replace("benzinai", "benzauto"))
            im.save(p_)
            new_files[f"{lv}/{REL}/{fn_.replace('benzinai', 'benzauto')}"] = open(p_, "rb").read()
        p_ = os.path.join(tmpd, "m.json")
        bng.write_materials(p_, materials())
        new_files[f"{lv}/{REL}/{GROUP}.materials.json"] = open(p_, "rb").read()
    finally:
        shutil.rmtree(tmpd, ignore_errors=True)
    props_items = f"{lv}/main/MissionGroup/props/items.level.json"
    groups = [g for g in pl.read_items(zi, props_items) if g.get("name") != GROUP]
    groups.append({"name": GROUP, "class": "SimGroup", "persistentId": bng.pid(), "__parent": "props"})
    enc = lambda L_: ("\n".join(json.dumps(x, separators=(",", ":")) for x in L_) + "\n").encode("utf-8")
    new_files[props_items] = enc(groups)
    new_files[gi] = enc(items)
    with zi.writer() as zo:
        for inf in zi.infolist():
            if inf.filename in gone or inf.filename in new_files:
                continue
            zo.writestr(inf, zi.read(inf))
        now = time.localtime()[:6]
        for name, data in sorted(new_files.items()):
            zo.writestr(zipfile.ZipInfo(name, now), data)
    rep["seconds"] = round(time.time() - t0)
    print("benzinai_auto:", rep, flush=True)
    if report:
        json.dump(rep, open(report, "w"), indent=1)
    return rep


def CHARGING_OK(s):
    """A fuel brand's charging point alone is a station only where the survey has a canopy: canopy_of decides."""
    return True


def materials():
    L = f"/levels/{LEVEL_NAME}/{REL}"
    return [
        bng.material("mp_benzauto_metal", color_map=f"{L}/t_benzauto_white.png", roughness=0.45, metallic=0.3,
                     vert_color=True, ground_type="METAL"),
        bng.material("mp_benzauto_ceiling", color_map=f"{L}/t_benzauto_ceiling.png", roughness=0.4, ground_type="METAL"),
        bng.material("mp_benzauto_atlas", color_map=f"{L}/t_benzauto_atlas.png", roughness=0.5, ground_type="METAL"),
        bng.material("mp_benzauto_cut", color_map=f"{L}/t_benzauto_atlas.png", roughness=0.4, alpha_test=60,
                     ground_type="METAL", detail={"opacityMap": f"{L}/t_benzauto_atlas_o.data.png"}),
    ]


if __name__ == "__main__":
    benzinai_auto_step(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
