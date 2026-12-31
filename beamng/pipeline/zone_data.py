"""What the Malcantone level has from its street photos, computed for a Ticino zone from the data its build downloads.

The Malcantone (config.ZONE is None) reads small files of beamng/dati that were measured once on photos of its own
roads: they end at its border, and a zone of Ticino built with the same pipeline got nothing from them, or worse the
Malcantone's own (its fences stood in the scene of ti_1_0). Here the same things come, for the zone being built, from
the surveys the zone's build has on its disk (or can reach: the 10 cm orthophoto is read window by window), and the
steps that read the files ask here first when config.ZONE is set. Without a zone nothing here runs.

- hedges():   the clipped hedges along the streets and round the gardens beside them (understory.npz + street_hedges.json
              of the Malcantone): narrow strips of the surface model over the bare ground (dsm05 - dtm05), not a building,
              a wall or a paved surface of the cadastral survey, green on the orthophoto; and OpenStreetMap's hedges;
- fences():   OpenStreetMap's fences (every level: fences.py);
- radars():   OpenStreetMap's speed cameras (dati/radars.json, chosen places of the Malcantone);
- asphalt():  the age of the asphalt from the 10 cm orthophoto along the zone's AI roads (dati/asphalt_ortho.npz);
- vine_rows(): the direction of the vineyards' rows from the same photo (dati/vineyard_rows.json);
- stop_paint(): the yellow paint of the bus stops from the same photo (dati/stop_paint.json.gz);
- billboards(), drains(): Mapillary's points of all of Ticino (dati/ticino_mly.json.gz, mly_points.py --ticino), those
              in the zone.
The three that read the 10 cm photo need swisstopo: MAGLIASO_ZONE_PHOTO=0 leaves them out (a session that cannot reach
it), and a failure of the network leaves the level without them, with a line in the log, it never stops a build.

    MAGLIASO_ZONE=<zone json> python zone_data.py hedges|fences|radars     (prints counts, writes nothing into dati)
"""
import gzip, json, os, sys, time
import numpy as np
import shapely
from config import WORK, ZONE

DATI = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dati")
TICINO_MLY = os.path.join(DATI, "ticino_mly.json.gz")
ROAD_HEDGE = 30.0             # m from the middle of a road: the hedges a driver sees (route corridor of understory.py: 60)
HEDGE_H = (0.8, 3.4)          # m over the ground: lower is grass or a kerb, higher a row of trees (trees.py)
HEDGE_W = 3.0                 # m, thickest strip (understory.main)
RIM = 1.5                     # m round anything taller than a hedge (first run: 60 % of the points were crown edges)
HEDGE_L = 5.0                 # m, shortest strip that is a hedge, not a bush
COHERENT = 0.55               # of the structure tensor (understory.main)
GREEN = 6.0                   # 2 G - R - B of the 2 m orthophoto, 0-255: a parapet, a row of cars or a sheet is grey
HEDGE_STEP = 2.0              # m between the 3 m hedge models along a strip
OSM_HEDGE_H = 1.5             # m, where OpenStreetMap gives no height and the surface model shows none
TILE, OVER = 1000.0, 20.0     # m
FENCE_ROAD = 60.0             # m from a road: farther fences (pastures) are not drawn
FENCE_GAP = 1.0               # m between a fence and the edge of a road or path it runs beside or across


def photo_on():
    return ZONE is not None and os.environ.get("MAGLIASO_ZONE_PHOTO", "1") != "0"


def _zone_box(margin=0.0):
    import area
    return (area.zone_box() if ZONE else area.malcantone()).buffer(margin, join_style="mitre")


def _roads():
    """(tree of the (non motorway) road stations of the zone's network, their half widths, all stations + half widths)."""
    from scipy.spatial import cKDTree
    import network
    segs, st, _ = network.load()
    road = np.array([s["kind"] == "road" and s["structure"] in ("Keine", "Bruecke") and not s["class"].startswith("Autob")
                     for s in segs])
    P = np.column_stack([st["x"], st["y"]])
    return cKDTree(P[road[st["seg"]]]), cKDTree(P), 0.5 * np.asarray(st["width"], float)


# ------------------------------------------------------------------ hedges
def strips(chm, blocked, res):
    """(mask of the hedge cells, angle of the strip in the image frame) of a window of heights over the ground."""
    from scipy import ndimage as ndi
    # the rim of a tree's crown is as high as a hedge, in a strip as long: nothing within RIM m of anything taller
    tall = ndi.binary_dilation(chm >= HEDGE_H[1], np.ones((3, 3)), int(round(RIM / res)))
    low = (chm > HEDGE_H[0]) & ~tall & ~blocked
    m = ndi.gaussian_filter(low.astype(np.float32), 1.0)
    gy, gx = np.gradient(m)
    Jxx, Jyy, Jxy = (ndi.gaussian_filter(a, 3) for a in (gx * gx, gy * gy, gx * gy))
    tr = Jxx + Jyy
    disc = np.sqrt(np.maximum(tr ** 2 / 4 - (Jxx * Jyy - Jxy * Jxy), 0))
    coh = 2 * disc / np.maximum(tr, 1e-9)
    thick = 2 * ndi.distance_transform_edt(low) * res
    hedge = low & (coh > COHERENT) & (ndi.maximum_filter(thick, 5) < HEDGE_W)
    # the strips long enough: the extent of each connected piece
    lab, n = ndi.label(hedge, np.ones((3, 3)))
    if n:
        ok = np.zeros(n + 1, bool)
        for i, s in enumerate(ndi.find_objects(lab), 1):
            ok[i] = np.hypot(s[0].stop - s[0].start, s[1].stop - s[1].start) * res >= HEDGE_L
        hedge &= ok[lab]
    return hedge, 0.5 * np.arctan2(2 * Jxy, Jxx - Jyy) + np.pi / 2


def thin(P, step):
    """Indices of points of P kept so that no two are nearer than step (first come, first kept)."""
    from scipy.spatial import cKDTree
    gone = np.zeros(len(P), bool)
    keep = []
    for i, near in enumerate(cKDTree(P).query_ball_point(P, step) if len(P) else []):
        if not gone[i]:
            keep.append(i)
            gone[near] = True
    return np.array(keep, int)


def osm_lines(kind):
    """[(tags, (n, 2) xy)] of OpenStreetMap's ways barrier=<kind> in the zone."""
    import osm
    if not osm.available():
        return []
    box = _zone_box()
    return [(w["tags"], w["xy"]) for w in osm.load()[0] if w["tags"].get("barrier") == kind and box.intersects(w["line"])]


def hedges():
    """The dict of work/understory.npz (x, y, z, h, yaw, kind 1 = hedge) for the zone."""
    from rasterio import features
    from rasterio.transform import Affine
    from scipy import ndimage as ndi
    from scipy.spatial import cKDTree
    import trees as trees_mod
    from geo import Grid, ortho_sampler
    from landcover import CODE
    t0 = time.time()
    dtm, dsm = (Grid.load(os.path.join(WORK, f)) for f in ("dtm05.npz", "dsm05.npz"))
    lc = np.load(os.path.join(WORK, "landcover05.npz"))["a"]
    shp = trees_mod.mask_shapes()
    stree = shapely.STRtree(shp)
    ortho = ortho_sampler()
    rtree, _, _ = _roads()
    res = dtm.res
    hard = np.array([CODE[c] for c in ("specchio_acqua", "bacino_idrico", "corso_acqua", "strada_sentiero", "marciapiede",
                                       "altro_rivestimento_duro", "edificio", "ferrovia", "binario", "spartitraffico",
                                       "bosco_fitto", "vigna")])
    got = []
    x0, y0, x1, y1 = _zone_box().bounds
    for tx in np.arange(x0, x1, TILE):
        for ty in np.arange(y0, y1, TILE):
            ex, ey = min(tx + TILE, x1), min(ty + TILE, y1)
            # no road near the tile: a mountain side
            if not rtree.query_ball_point([(tx + ex) / 2, (ty + ey) / 2], TILE, return_length=True):
                continue
            g, r0, c0 = dtm.window(tx - OVER, ty - OVER, ex + OVER, ey + OVER)
            s, _, _ = dsm.window(tx - OVER, ty - OVER, ex + OVER, ey + OVER)
            chm = np.nan_to_num(np.asarray(s.a, np.float32) - np.asarray(g.a, np.float32))
            H, W = chm.shape
            L = lc[r0:r0 + H, c0:c0 + W]
            box = shapely.box(g.x_min, g.y_max - H * res, g.x_min + W * res, g.y_max)
            near = stree.query(box, predicate="intersects")
            blocked = np.isin(L, hard) | (L == CODE["none"])
            if len(near):
                blocked |= features.rasterize([(shp[i], 1) for i in near], out_shape=(H, W), fill=0, dtype=np.uint8,
                                              transform=Affine(res, 0, g.x_min, 0, -res, g.y_max)).astype(bool)
            hedge, theta = strips(chm, blocked, res)
            r, c = np.nonzero(hedge)
            x, y = g.x_min + (c + 0.5) * res, g.y_max - (r + 0.5) * res
            ok = (x >= tx) & (x < ex) & (y >= ty) & (y < ey)
            r, c, x, y = r[ok], c[ok], x[ok], y[ok]
            if not len(x):
                continue
            ok = rtree.query(np.column_stack([x, y]), distance_upper_bound=ROAD_HEDGE)[0] < ROAD_HEDGE
            r, c, x, y = r[ok], c[ok], x[ok], y[ok]
            rgb = ortho(x, y)
            ok = np.nan_to_num(2 * rgb[:, 1] - rgb[:, 0] - rgb[:, 2], nan=-99.0) >= GREEN
            r, c, x, y = r[ok], c[ok], x[ok], y[ok]
            # the middle of the strip first: the cells farthest from its edge
            mid = ndi.distance_transform_edt(hedge)[r, c]
            o = np.argsort(-mid, kind="stable")
            o = o[thin(np.column_stack([x, y])[o], HEDGE_STEP)]
            got.append(np.column_stack([x[o], y[o], ndi.maximum_filter(chm, 3)[r[o], c[o]], theta[r[o], c[o]]]))
    P = np.concatenate(got) if got else np.zeros((0, 4))
    n_dsm = len(P)
    # OpenStreetMap's hedges, where the surface model has none of its own
    tree = cKDTree(P[:, :2]) if len(P) else None
    add = []
    for tags, xy in osm_lines("hedge"):
        line = shapely.LineString(xy)
        n = max(int(line.length / HEDGE_STEP), 1)
        s = (np.arange(n) + 0.5) * line.length / n
        q = shapely.get_coordinates(shapely.line_interpolate_point(line, s))
        d = shapely.get_coordinates(shapely.line_interpolate_point(line, np.minimum(s + 0.5, line.length))) - \
            shapely.get_coordinates(shapely.line_interpolate_point(line, np.maximum(s - 0.5, 0)))
        seen = np.clip(np.nan_to_num(dsm.sample(q[:, 0], q[:, 1]) - dtm.sample(q[:, 0], q[:, 1])), 0, None)
        try:
            hh = float(str(tags.get("height", "")).split()[0])
        except (ValueError, IndexError):
            hh = float(np.median(seen[(seen > HEDGE_H[0]) & (seen < HEDGE_H[1])])) if \
                ((seen > HEDGE_H[0]) & (seen < HEDGE_H[1])).any() else OSM_HEDGE_H
        free = tree.query(q)[0] > HEDGE_STEP if tree is not None else np.ones(n, bool)
        add.append(np.column_stack([q, np.full(n, np.clip(hh, *HEDGE_H)), -np.arctan2(d[:, 1], d[:, 0])])[free])
    if add:
        P = np.concatenate([P] + add)
    print("zone hedges: %d points from the surface model, %d from OpenStreetMap, %.0f s" %
          (n_dsm, len(P) - n_dsm, time.time() - t0), flush=True)
    return {"x": P[:, 0], "y": P[:, 1], "z": dtm.sample(P[:, 0], P[:, 1]) if len(P) else np.zeros(0), "h": P[:, 2],
            "yaw": P[:, 3], "kind": np.ones(len(P), np.int64)}


# ------------------------------------------------------------------ fences
def fences():
    """The items of work/fences.json for the zone: OpenStreetMap's fences near the roads, in pieces that leave the
    roads and paths free (a fence line drawn across a drive has a gate there)."""
    rtree, tree, half = _roads()
    out = []
    for tags, xy in osm_lines("fence"):
        if tags.get("fence_type") in ("electric", "hedge", "stone", "wood"):   # not a chain-link fence
            continue
        line = shapely.LineString(xy)
        n = max(int(line.length / 0.5), 1)
        q = shapely.get_coordinates(shapely.line_interpolate_point(line, np.linspace(0, line.length, n + 1)))
        d, k = tree.query(q)
        ok = (d > half[k] + FENCE_GAP) & (rtree.query(q)[0] < FENCE_ROAD)
        edges = np.flatnonzero(np.diff(np.r_[0, ok.astype(int), 0]))
        for a, b in zip(edges[::2], edges[1::2]):
            if b - a >= 7:                                   # 3 m (fences.main)
                out.append({"kind": "fence", "pts": np.column_stack([q[a:b], np.zeros(b - a)]).round(3).tolist()})
    print("zone fences: %d of OpenStreetMap, %.0f m" % (len(out), sum(len(f["pts"]) - 1 for f in out) * 0.5), flush=True)
    return out


# ------------------------------------------------------------------ speed cameras
def radars():
    """The sites of dati/radars.json for the zone: every speed camera of OpenStreetMap (highway=speed_camera). Where the
    node gives no limit, the step takes that of the road (limit None)."""
    import osm
    if not osm.available():
        return []
    import places
    box = _zone_box()
    villages = places.settlements()
    out = []
    for n in osm.load()[1]:
        t = n["tags"]
        if t.get("highway") != "speed_camera" or not box.contains(shapely.Point(n["x"], n["y"])):
            continue
        v = str(t.get("maxspeed", ""))
        lim = int(v) if v.isdigit() else None
        near = min(((np.hypot(x - n["x"], y - n["y"]), name) for name, x, y, c in villages if c >= 100), default=(0, ""))
        out.append({"id": "osm_%d" % n["id"], "village": near[1], "anchor": [round(n["x"], 1), round(n["y"], 1)], "limit": lim,
                    "reach": 60.0})
    return out


# ------------------------------------------------------------------ the 10 cm orthophoto
def _survey(name, path, fn):
    """path, made by fn() when it is not there yet; None when the photo is switched off or cannot be read."""
    if os.path.exists(path):
        return path
    if not photo_on():
        print(f"zone {name}: the 10 cm orthophoto is switched off (MAGLIASO_ZONE_PHOTO=0), left out", flush=True)
        return None
    t0 = time.time()
    try:
        fn()
    except Exception as e:
        print(f"zone {name}: the 10 cm orthophoto could not be read, left out: {type(e).__name__} {e}", flush=True)
        if os.path.exists(path):
            os.remove(path)
        return None
    print(f"zone {name}: measured in {time.time() - t0:.0f} s", flush=True)
    return path if os.path.exists(path) else None


def asphalt(root):
    """The survey of road_age.py (asphalt_survey.ortho) along the AI roads of the level in root."""
    import asphalt_survey
    out = os.path.join(WORK, "zone_asphalt_ortho.npz")
    return _survey("asphalt", out, lambda: asphalt_survey.ortho(root, out, out.replace(".npz", "_years.json")))


def vine_rows():
    import vineyards
    out = os.path.join(WORK, "zone_vineyard_rows.json")
    return _survey("vineyard rows", out, lambda: vineyards.measure(out))


def stop_points():
    """[{name, x, y, side}] round every bus stop and marked crossing of OpenStreetMap in the zone (one point for
    those closer than 20 m), as luoghi_ref.py gialli chose them on the Malcantone."""
    import osm
    box = _zone_box()
    pts = []
    for n in osm.load()[1] if osm.available() else []:
        t = n["tags"]
        stop = t.get("highway") == "bus_stop"
        zebra = t.get("highway") == "crossing" and (t.get("crossing") in ("marked", "zebra", "uncontrolled") or
                                                    t.get("crossing:markings", "no") not in ("no", "none"))
        if (stop or zebra) and box.contains(shapely.Point(n["x"], n["y"])):
            pts.append((0 if stop else 1, n["id"], n["x"], n["y"]))
    pts.sort()
    P = np.array([p[2:] for p in pts], float).reshape(-1, 2)
    out = []
    for i in thin(P, 20.0):
        k, oid, x, y = pts[i]
        out.append({"name": ("bus_%d" if k == 0 else "zebra_%d") % oid, "x": x, "y": y, "side": 60.0 if k == 0 else 30.0})
    return out


def stop_paint():
    import ortho10
    import stop_paint as sp
    from config import local_to_lv95, lv95_to_local
    out = os.path.join(WORK, "zone_stop_paint.json.gz")

    def crops():
        for p in stop_points():
            e, n = local_to_lv95(p["x"], p["y"])
            k = int(round(p["side"] / ortho10.RES))
            e0, n1 = np.floor(e / ortho10.RES) * ortho10.RES - p["side"] / 2, np.ceil(n / ortho10.RES) * ortho10.RES + p["side"] / 2
            E, N = np.meshgrid(e0 + (np.arange(k) + 0.5) * ortho10.RES, n1 - (np.arange(k) + 0.5) * ortho10.RES)
            x, y = lv95_to_local(E.ravel(), N.ravel())
            img = ortho10.sample(x, y).reshape(k, k, 3)
            if np.isfinite(img).mean() < 0.9:
                continue
            yield p["name"], np.nan_to_num(img).round().clip(0, 255).astype(np.uint8), lv95_to_local(e0, n1)
    return _survey("stop paint", out, lambda: sp.measure(crops(), out))


# ------------------------------------------------------------------ Mapillary's points
def _mly(kinds):
    if not os.path.exists(TICINO_MLY):
        return []
    x0, y0, x1, y1 = _zone_box(50.0).bounds
    with gzip.open(TICINO_MLY, "rt") as f:
        return [p for p in json.load(f) if p["v"] in kinds and x0 <= p["x"] <= x1 and y0 <= p["y"] <= y1]


def billboards():
    return _mly(("billboard", "advertisement"))


def drains():
    return _mly(("manhole", "catch-basin"))


if __name__ == "__main__":
    if ZONE is None:
        sys.exit("zone_data.py: set MAGLIASO_ZONE")
    for what in sys.argv[1:]:
        r = {"hedges": hedges, "fences": fences, "radars": radars}[what]()
        print(what, len(r["x"]) if isinstance(r, dict) else len(r))
        if what == "hedges":
            np.savez_compressed(os.path.join(WORK, "zone_hedges.npz"), **r)
