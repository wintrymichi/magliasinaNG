"""Plaster colours of the houses measured in the open 360-degree panoramas of Mapillary (2026-12-21), for case_auto.py:
dati/case_auto_colori.json {"houses": [{"c": [x, y], "tone": [r, g, b], "n": points, "panos": k, "raw": [r, g, b]}]}.

Only Mapillary (CC BY-SA 4.0) is read; the photos stay in the runner's temp folder and only numbers leave this step.
It runs on GitHub (case_auto_colori.yml): the cloud sessions cannot reach Mapillary.

The houses are the ones case_auto.py dresses: per building shape of the built level, the connected pieces of its
plaster walls (case_auto.components), with the centre of their hull as the key case_auto looks the colour up by.
For every panorama (computed position and compass of Mapillary's own reconstruction) and every house within
MIND..MAXD m, points on the plaster walls facing the camera (1 m over the foot up to 0.6 m under the top, 0.15 m in
front of the wall) are projected into the equirectangular image. A point counts when the line of sight crosses no
other house (2D, hulls), and its pixel is not sky, plant green, deep shadow or burnt out. Every photo is white
balanced on the road under the camera (the low-saturation pixels 35-65 degrees down are taken as grey).

The poses are often metres off (Pura: 8-15 m, CLAUDE.md), so a house needs points from PANOS_MIN panoramas whose
medians agree within AGREE (else it keeps the palette of the hand-made houses). The measured colour is then mapped
onto the tones of the hand-made houses: its brightness by rank (photos see a white wall in the shade as grey),
its hue and saturation kept, the saturation scaled by the ratio of the two medians.
    python mly_facades.py <level root> <out json> [x0,y0,x1,y1]

NOT USED (2026-12-21): the debug crops of the first whole-map run (foto-case-auto) showed the projected points on the
road, the sky and the bushes in most panoramas: Mapillary's computed poses are metres and degrees off, and 304 houses
"agreed" by chance. A colour needs a pose fitted against the scene (street_pose.py) first.
"""
import colorsys, io, json, math, os, sys, time
from concurrent.futures import ThreadPoolExecutor
import numpy as np
import requests
import shapely
from PIL import Image
from scipy.spatial import cKDTree
import bng
import case_auto as ca
import facade_relief as fr
import lamps as pl
import site_photos as sp

MIND, MAXD = 3.0, 40.0        # m from the camera to a wall point
CAM_H = 2.3                   # m over the ground (car roofs, backpacks)
FRONT = 0.15                  # m in front of the wall
NPTS = 400                    # wall points per house (area-weighted)
PANOS_MIN = 2
AGREE = 0.12                  # max distance of a photo's median to the house's median (rgb 0..1)
TILE = 0.008                  # degrees of the bbox tiles asked from Mapillary (2000 images at most per answer)
UA = {"User-Agent": "MagliasinaNGPhotos/1.0 (https://github.com/wintrymichi/magliasinaNG)"}


def houses(root):
    """[(centre (x, y), hull, points (k, 3), normals (k, 3))] of every house case_auto dresses."""
    zi = bng.LevelFiles(root)
    lv = f"levels/{ca.LEVEL_NAME}"
    items = pl.read_items(zi, f"{lv}/main/MissionGroup/buildings/items.level.json")
    rng = np.random.default_rng(7)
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
        pm = {m: np.concatenate(v) for m, v in pm.items()}
        wm = [m for m in ca.WALL_MATS if m in pm]
        if not wm or not any(m in pm for m in ca.OPEN_MATS):
            continue
        # the same houses as case_auto: components of ALL wall triangles; points on the plaster ones only
        wall_ix = np.concatenate([pm[m] for m in wm])
        wall_tris = W[wall_ix[:, 0]].reshape(-1, 3, 3)
        lab = ca.components(wall_tris)
        isp = np.zeros(len(wall_tris), bool)
        if "bld_plaster" in pm:
            isp[: len(pm["bld_plaster"]) // 3] = wm[0] == "bld_plaster"
        for h in range(lab.max() + 1):
            sel = lab == h
            pts = wall_tris[sel].reshape(-1, 3)[:, :2]
            if len(pts) < 3:
                continue
            hull = shapely.MultiPoint(pts).convex_hull
            if hull.area < 6.0:
                continue
            tr = wall_tris[sel & isp]
            if not len(tr):
                continue
            nrm = np.cross(tr[:, 1] - tr[:, 0], tr[:, 2] - tr[:, 0])
            area = 0.5 * np.linalg.norm(nrm, axis=1)
            ok = (area > 0.05) & (np.abs(nrm[:, 2]) < 0.3 * (2 * area + 1e-9))
            if not ok.any():
                continue
            tr, nrm, area = tr[ok], nrm[ok], area[ok]
            nrm = nrm / (2 * area[:, None])
            # outward: away from the hull's middle
            cen = np.array([hull.centroid.x, hull.centroid.y])
            flip = ((tr.mean(1)[:, :2] - cen) * nrm[:, :2]).sum(1) < 0
            nrm[flip] *= -1
            k = rng.choice(len(tr), NPTS, p=area / area.sum())
            a, b = rng.random(NPTS), rng.random(NPTS)
            m_ = a + b > 1
            a[m_], b[m_] = 1 - a[m_], 1 - b[m_]
            P = tr[k, 0] + a[:, None] * (tr[k, 1] - tr[k, 0]) + b[:, None] * (tr[k, 2] - tr[k, 0])
            zlo, zhi = tr[:, :, 2].min() + 1.0, tr[:, :, 2].max() - 0.6
            keep = (P[:, 2] > zlo) & (P[:, 2] < zhi)
            if keep.sum() < 30:
                continue
            P = P[keep] + nrm[k][keep] * FRONT
            out.append(((float(cen[0]), float(cen[1])), hull, P, nrm[k][keep]))
    return out


def panoramas(bbox_local, token):
    """Mapillary 360 panoramas over the level bbox, in level coordinates."""
    lon0, lat0 = sp.wgs(bbox_local[0], bbox_local[1])
    lon1, lat1 = sp.wgs(bbox_local[2], bbox_local[3])
    s = requests.Session()
    s.headers.update(UA)
    seen, out, nall = set(), [], [0]
    for lo in np.arange(min(lon0, lon1), max(lon0, lon1), TILE):
        for la in np.arange(min(lat0, lat1), max(lat0, lat1), TILE):
            for k in range(4):
                try:
                    lst = sp.mapillary(s, (lo, la, lo + TILE, la + TILE), token)
                    break
                except Exception as e:
                    print("mapillary retry", round(lo, 3), round(la, 3), e, flush=True)
                    time.sleep(5 * (k + 1))
            else:
                lst = []
            nall[0] += len(lst)
            for p in lst:
                if p["pano"] and p["id"] not in seen:
                    seen.add(p["id"])
                    p["x"], p["y"] = sp.local(p["lon"], p["lat"])
                    out.append(p)
    print("images", nall[0], "panoramas", len(out), flush=True)
    return out


def _debug_crop(a, xi, yi, good, path):
    """A crop of the panorama round a house's points (green: counted, red: thrown out), for checking the poses."""
    from PIL import ImageDraw
    x0, x1 = max(0, xi.min() - 80), min(a.shape[1], xi.max() + 80)
    y0, y1 = max(0, yi.min() - 80), min(a.shape[0], yi.max() + 80)
    im = Image.fromarray(a[y0:y1, x0:x1].copy())
    d = ImageDraw.Draw(im)
    for x, y, g in zip(xi, yi, good):
        d.ellipse((x - x0 - 2, y - y0 - 2, x - x0 + 2, y - y0 + 2), fill=(0, 255, 0) if g else (255, 0, 0))
    im.save(path, quality=85)


def white_balance(a):
    """Channel gains from the road under the camera (low-saturation pixels 35-65 degrees down)."""
    H = a.shape[0]
    band = a[int(H * (0.5 + 35 / 180)): int(H * (0.5 + 65 / 180))].reshape(-1, 3).astype(np.float32)
    mx, mn = band.max(1), band.min(1)
    g = band[(mx > 40) & (mx < 230) & ((mx - mn) < 0.25 * mx)]
    if len(g) < 500:
        return np.ones(3, np.float32)
    ref = np.median(g, 0)
    return np.clip(ref.mean() / np.maximum(ref, 1), 0.8, 1.25)


def good_pixels(c):
    """Not sky, plants, deep shadow or burnt out (c: (k, 3) 0..1)."""
    out = np.ones(len(c), bool)
    for i, (r, g, b) in enumerate(c):
        h, l, s = colorsys.rgb_to_hls(r, g, b)
        v = max(r, g, b)
        if v < 0.22 or min(r, g, b) > 0.97:
            out[i] = False
        elif s > 0.18 and 0.17 < h < 0.5 and g > r:          # green: plants
            out[i] = False
        elif b > r + 0.06 and b > g and l > 0.55:            # sky
            out[i] = False
    return out


def measure(root, out, only=None):
    token = os.environ.get("MAPILLARY_TOKEN", "").strip()
    if not token:
        sys.exit("MAPILLARY_TOKEN missing")
    hs = houses(root)
    if only:
        hs = [h for h in hs if only[0] <= h[0][0] <= only[2] and only[1] <= h[0][1] <= only[3]]
    print("houses", len(hs), flush=True)
    C = np.array([h[0] for h in hs])
    tree = cKDTree(C)
    hulls = [h[1] for h in hs]
    htree = shapely.STRtree(hulls)
    bb = (C[:, 0].min() - 50, C[:, 1].min() - 50, C[:, 0].max() + 50, C[:, 1].max() + 50)
    panos = [p for p in panoramas(bb, token) if len(tree.query_ball_point((p["x"], p["y"]), MAXD + 20))]
    print("panoramas near houses", len(panos), flush=True)
    obs = {}                                          # house -> [(photo median rgb, n)]
    s = requests.Session()
    s.headers.update(UA)

    def get(p):
        for k in range(4):
            try:
                r = s.get(p["url"], timeout=120)
                if r.status_code == 200:
                    return np.asarray(Image.open(io.BytesIO(r.content)).convert("RGB"))
            except Exception as e:
                print("retry", p["id"], e, flush=True)
            time.sleep(3 * (k + 1))
        return None

    ground = ca.pc.Ground(root, f"levels/{ca.LEVEL_NAME}")
    dbg = os.environ.get("CASE_AUTO_DEBUG_DIR")
    dbg_set = set()
    if dbg:
        os.makedirs(dbg, exist_ok=True)
        near = sorted({hi for p in panos for hi in tree.query_ball_point((p["x"], p["y"]), 25.0)})
        dbg_set = set(np.random.default_rng(3).choice(near, min(60, len(near)), replace=False).tolist()) if near else set()
    with ThreadPoolExecutor(8) as ex:
        for p, a in zip(panos, ex.map(get, panos)):
            if a is None:
                continue
            H, Wd = a.shape[:2]
            gain = white_balance(a)
            cam = np.array([p["x"], p["y"], 0.0])
            try:
                cam[2] = ground(cam[0], cam[1]) + CAM_H
            except Exception:
                continue
            for hi in tree.query_ball_point(cam[:2], MAXD + 15):
                _, hull, P, Nn = hs[hi]
                d = P - cam
                dist = np.linalg.norm(d[:, :2], axis=1)
                facing = (-(d * Nn).sum(1)) > 0.25 * np.linalg.norm(d, axis=1)
                sel = facing & (dist > MIND) & (dist < MAXD)
                if sel.sum() < 15:
                    continue
                Ps = P[sel]
                # line of sight: no other house's hull in between (2D), nor this house's own hull
                L = np.linalg.norm(Ps[:, :2] - cam[:2], axis=1)
                ends = cam[:2] + (Ps[:, :2] - cam[:2]) * (1 - 0.3 / np.maximum(L, 0.5))[:, None]
                lines = shapely.linestrings(np.stack([np.broadcast_to(cam[:2], ends.shape), ends], 1))
                hit = htree.query(lines, predicate="intersects")[0]
                vis = np.ones(len(Ps), bool)
                vis[hit] = False
                Ps = Ps[vis]
                if len(Ps) < 15:
                    continue
                d = Ps - cam
                az = np.degrees(np.arctan2(d[:, 0], d[:, 1]))
                yaw = np.radians((az - p["angle"] + 540) % 360 - 180)
                lat = np.arctan2(d[:, 2], np.hypot(d[:, 0], d[:, 1]))
                xi = ((yaw / (2 * np.pi) + 0.5) * Wd).astype(int) % Wd
                yi = np.clip(((0.5 - lat / np.pi) * H).astype(int), 0, H - 1)
                c = np.clip(a[yi, xi].astype(np.float32) * gain / 255.0, 0, 1)
                gp = good_pixels(c)
                if dbg and hi in dbg_set and len(xi) and np.ptp(xi) < Wd / 3:
                    _debug_crop(a, xi, yi, gp, os.path.join(dbg, "h%05d_%s.jpg" % (hi, p["id"])))
                c = c[gp]
                if len(c) < 12:
                    continue
                obs.setdefault(hi, []).append((np.median(c, 0), len(c), p["id"]))
    raw = []
    for hi, lst in obs.items():
        if len({o[2] for o in lst}) < PANOS_MIN:
            continue
        med = np.median(np.array([o[0] for o in lst]), 0)
        agree = [o for o in lst if np.linalg.norm(o[0] - med) < AGREE]
        if len(agree) < PANOS_MIN:
            continue
        m2 = np.average(np.array([o[0] for o in agree]), 0, weights=[o[1] for o in agree])
        raw.append((hi, m2, sum(o[1] for o in agree), len(agree)))
    print("houses measured", len(raw), "of", len(hs), flush=True)
    res = {"source": "Mapillary 360 panoramas (CC BY-SA 4.0), numbers only", "houses": []}
    if raw:
        res["houses"] = [dict(c=[round(hs[hi][0][0], 2), round(hs[hi][0][1], 2)], tone=list(t), raw=[round(float(v), 3)
                         for v in m], n=int(n), panos=int(k)) for (hi, m, n, k), t in zip(raw, to_palette([r[1] for r in raw]))]
    with open(out, "w") as f:
        json.dump(res, f, separators=(",", ":"))
    return res


def to_palette(cols):
    """Measured colours (0..1) -> tones (0..255) in the range of the hand-made houses: brightness by rank, hue kept,
    saturation scaled by the ratio of the medians."""
    P = ca.palette()
    tones = [t for per in P.values() for t in (per or {}).get("tone", [])] or [(230, 226, 216)]
    th = np.array([colorsys.rgb_to_hls(*(np.array(t) / 255.0)) for t in tones])
    ch = np.array([colorsys.rgb_to_hls(*c) for c in cols])
    lq = np.sort(th[:, 1])
    rank = ch[:, 1].argsort().argsort() / max(len(ch) - 1, 1)
    L = np.interp(rank, np.linspace(0, 1, len(lq)), lq)
    ks = np.median(th[:, 2]) / max(np.median(ch[:, 2]), 1e-3)
    S = np.clip(ch[:, 2] * ks, 0, 0.75)
    out = []
    for h, l, s in zip(ch[:, 0], L, S):
        r, g, b = colorsys.hls_to_rgb(h, l, s)
        out.append([int(round(255 * v)) for v in (r, g, b)])
    return out


if __name__ == "__main__":
    only = tuple(map(float, sys.argv[3].split(","))) if len(sys.argv) > 3 else None
    r = measure(sys.argv[1], sys.argv[2], only)
    print("done", len(r["houses"]))
