"""What the open street photos (Mapillary, Panoramax: CC BY-SA 4.0) show along the roads of the Malcantone: the tone of
the houses, the stuff of the walls, the guard rails. Every photo has a pose fitted to the scene (street_pose.py) and a
class map (street_segment.py); a photo whose pose did not find the buildings measures nothing (street_zone.accept).

Points asked (verifica/street/survey_points.json.gz, made once from the cadastral survey: `points`):
- edge: every EDGE_STEP m of the outline of the surveyed roads: is there a guard rail behind it?
- wall: every WALL_STEP m of the outline of the surveyed walls, with the normal out of the wall: what is it made of?
Only the ones within REACH m of an open photo are kept.

One photo (`observe`):
- rails: a short upright line (RAIL_H over the ground, at the edge and RAIL_OUT behind it) cast into the class map:
  a vote for a rail when two of its samples fall on "Guard Rail", one against when every sample falls on something a
  rail would hide; cars, people and poles in front vote for nothing;
- walls: a square crop around the point where the class map has "Wall" there, told apart by CLIP (stone, concrete,
  plaster; "none" for a hedge or a car), the colour of its wall pixels;
- tones: of every facade the photo sees (street_facades.observe), the commonest colour, and the share of its shutters'.
  The colours are relative to the asphalt of the same photo (a grey of known brightness, ASPHALT): the exposure and the
  tint of the light go out.
`gather` turns the votes of all the photos into dati/street_rails.json, street_walls.json and street_tones.json.

    python street_survey.py points                      (the survey in DATA/av: download_av.py)
    python street_survey.py gather | sheet <zone result folder> [...]
"""
import gzip, json, math, os, sys
from collections import Counter, defaultdict
import numpy as np

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATI = os.path.join(REPO, "dati")
POINTS = os.path.join(REPO, "verifica", "street", "survey_points.json.gz")
EDGE_STEP, WALL_STEP = 3.0, 2.0
REACH = 25.0
NEAR, FAR_RAIL, FAR_WALL = 2.5, 18.0, 18.0      # m from the camera
RAIL_OUT = (0.15, 0.45)       # m behind the edge of the road
RAIL_H = (0.35, 0.45, 0.55, 0.65, 0.75)
BEHIND = 1.0                  # m: the scene may be this much nearer along the ray (the face of the thing itself)
HIDES = {"Vegetation", "Terrain", "Sky", "Wall", "Fence", "Building", "Road", "Sidewalk", "Barrier", "Water",
         "Mountain", "Parking", "Service Lane", "Curb", "Curb Cut"}     # a rail would stand in front of these
WALL_UP = 0.6                 # m over the ground: the point of a wall looked at
WALL_CROP = 1.8               # m: the side of the crop
MIN_CROP = 48                 # px
ASPHALT = 0.13                # the luminance (linear) of worn asphalt
PAVED = ("Road", "Service Lane", "Parking")
MIN_ROAD = 2000               # px of road a photo needs for a colour
WALL_KINDS = (("stone", "a photo of a wall built of rough natural stones"), ("stone", "a dry stone wall beside a road"),
              ("concrete", "a photo of a bare grey concrete retaining wall"), ("concrete", "a wall of concrete blocks"),
              ("plaster", "a photo of a smooth plastered garden wall painted in a light colour"),
              ("none", "a green hedge"), ("none", "a car"), ("none", "a fence"), ("none", "an asphalt road"),
              ("none", "a house facade with windows"))
CLIP = "openai/clip-vit-base-patch16"
WALL_SURE = 0.55              # probability of the kind for a view to vote
MAX_VIEWS = 90                # crops of one photo at most
TONE_CELL = 6                 # Lab units of the histogram the tone is the mode of
MIN_TONE = 1500               # cells of 4 cm of a building's facades (2.4 m2)


# ---------------------------------------------------------------------------------------------------- the points
def outline(g, step):
    """Points every step m of the rings of a polygon with the normal out of it: (n, 4) x, y, nx, ny."""
    import shapely
    out = []
    for p in getattr(g, "geoms", [g]):
        if p.geom_type != "Polygon":
            continue
        p = shapely.geometry.polygon.orient(p)
        for ring in (p.exterior, *p.interiors):
            s = np.arange(step / 2, ring.length, step)
            if not len(s):
                continue
            a, b = (shapely.get_coordinates(shapely.line_interpolate_point(ring, np.clip(s + d, 0, ring.length))) for d in (-0.2, 0.2))
            t = b - a
            t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
            out.append(np.column_stack([shapely.get_coordinates(shapely.line_interpolate_point(ring, s)), t[:, 1], -t[:, 0]]))
    return np.concatenate(out) if out else np.zeros((0, 4))


def points():
    import shapely
    from scipy.spatial import cKDTree
    import area, landcover, walls
    av = landcover.load_av(smooth=False)
    with gzip.open(os.path.join(REPO, "verifica", "street", "catalog.json.gz")) as f:
        cat = cKDTree([[p["x"], p["y"]] for p in json.load(f)["photos"]])
    home = area.malcantone()
    shapely.prepare(home)

    def near(P):
        return P[(cat.query(P[:, :2])[0] <= REACH) & shapely.contains_xy(home, P[:, 0], P[:, 1])]
    hard = [g for cls in ("strada_sentiero", "strada", "marciapiede", "isola_spartitraffico", "altro_rivestimento_duro", "edificio")
            for g, _ in av["LCSF"].get(cls, [])]
    tree = shapely.STRtree(hard)
    E = near(np.concatenate([outline(g, EDGE_STEP) for g, _ in av["LCSF"]["strada_sentiero" if "strada_sentiero" in av["LCSF"] else "strada"]]))
    # an edge another paved surface, a pavement or a house joins is none a rail stands on
    B = shapely.points(E[:, 0] + 0.7 * E[:, 2], E[:, 1] + 0.7 * E[:, 3])
    E = np.delete(E, np.unique(tree.query(B, predicate="intersects")[0]), 0)
    W = near(np.concatenate([outline(g, WALL_STEP) for g, _, _ in walls.wall_footprints(av, [])]))
    with gzip.open(POINTS, "wt") as f:
        json.dump({"edge": E.round(2).tolist(), "wall": W.round(2).tolist()}, f, separators=(",", ":"))
    print(len(E), "points of road edges,", len(W), "of walls")


def load_points(rect, pad=20.0):
    x0, y0, x1, y1 = rect
    with gzip.open(POINTS) as f:
        d = json.load(f)
    out = {}
    for k, v in d.items():
        P = np.array(v, float).reshape(-1, 4)
        m = (P[:, 0] > x0 - pad) & (P[:, 0] < x1 + pad) & (P[:, 1] > y0 - pad) & (P[:, 1] < y1 + pad)
        out[k] = P[m]
    return out


# ---------------------------------------------------------------------------------------------------- one photo
def _cast(cam, pano, shape, P):
    """(row, col, dist, seen) of the points P in a class map of this shape; seen: in the frame, nothing of the scene
    much nearer."""
    u, v, dist, ok = cam.project(P)
    H, W = shape
    c = np.floor((np.where(ok, u, -1) + 0.5) * W / cam.W).astype(int)
    r = np.floor((np.where(ok, v, -1) + 0.5) * H / cam.H).astype(int)
    ok = ok & (c >= 1) & (c < W - 1) & (r >= 1) & (r < H - 1)
    D = pano.lookup(P - cam.pos)[2]
    return np.clip(r, 0, H - 1), np.clip(c, 0, W - 1), dist, ok & (D >= dist - BEHIND - 0.05 * dist)


def rail_votes(cam, pano, cm, names, E, ground):
    """[(index of the edge point, 1 | 0)]."""
    d = np.hypot(E[:, 0] - cam.pos[0], E[:, 1] - cam.pos[1])
    idx = np.nonzero((d >= NEAR) & (d <= FAR_RAIL))[0]
    if not len(idx):
        return []
    rail = np.array([names.get(i, "") == "Guard Rail" for i in range(256)])
    hides = np.array([names.get(i, "") in HIDES for i in range(256)])
    hit, none, n = np.zeros(len(idx), int), np.zeros(len(idx), int), 0
    seen_all = np.ones(len(idx), bool)
    for o in RAIL_OUT:
        x, y = E[idx, 0] + o * E[idx, 2], E[idx, 1] + o * E[idx, 3]
        z = np.minimum(ground(x, y), ground(E[idx, 0], E[idx, 1]) + 0.3)
        z = np.maximum(z, ground(E[idx, 0], E[idx, 1]) - 0.2)
        for h in RAIL_H:
            r, c, _, ok = _cast(cam, pano, cm.shape, np.column_stack([x, y, z + h]))
            k = cm[r, c]
            hit += ok & rail[k]
            none += ok & hides[k]
            seen_all &= ok
            n += 1
    return [(int(idx[j]), 1) if hit[j] >= 2 else (int(idx[j]), 0)
            for j in range(len(idx)) if hit[j] >= 2 or (seen_all[j] and hit[j] == 0 and none[j] == n)]


def _lin(c):
    c = np.asarray(c, float)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def _srgb(c):
    c = np.clip(np.asarray(c, float), 0, 1)
    return np.where(c <= 0.0031308, 12.92 * c, 1.055 * c ** (1 / 2.4) - 0.055)


def light_of(rgb, cm, names):
    """The gain (3) that turns linear colours of a photo into reflectances: its asphalt is a neutral ASPHALT. None
    without enough road, or where the road is black or burnt out."""
    road = [i for i, n in names.items() if n in PAVED]
    m = np.isin(cm, road)
    m[: cm.shape[0] // 2] = False
    if m.sum() < MIN_ROAD:
        return None
    med = np.median(_lin(rgb[m][:: max(1, m.sum() // 20000)] / 255.0), axis=0)
    if med.min() < 0.01 or med.max() > 0.85:
        return None
    return ASPHALT / med


_clip = None


def clip_kinds(crops):
    """(n, kinds) probabilities of WALL_KINDS' kinds."""
    global _clip
    import torch
    if _clip is None:
        from transformers import CLIPModel, CLIPProcessor
        _clip = (CLIPModel.from_pretrained(CLIP).eval(), CLIPProcessor.from_pretrained(CLIP))
    net, proc = _clip
    out = []
    with torch.no_grad():
        for i in range(0, len(crops), 16):
            inp = proc(text=[t for _, t in WALL_KINDS], images=crops[i:i + 16], return_tensors="pt", padding=True)
            out.append(net(**inp).logits_per_image.softmax(-1).numpy())
    P = np.concatenate(out)
    kinds = ("stone", "concrete", "plaster", "none")
    return np.stack([P[:, [i for i, (k, _) in enumerate(WALL_KINDS) if k == kind]].sum(1) for kind in kinds], 1), kinds


def wall_views(cam, pano, rgb, cm, names, W, ground, gain, classify=clip_kinds, save=None):
    """[(index of the wall point, kind, probability, reflectance rgb or None)]."""
    from PIL import Image
    V = cam.pos[:2] - W[:, :2]
    d = np.hypot(*V.T)
    cos = (V * W[:, 2:4]).sum(1) / np.maximum(d, 1e-9)
    idx = np.nonzero((d >= NEAR) & (d <= FAR_WALL) & (cos > 0.3))[0]
    if not len(idx):
        return []
    x, y = W[idx, 0] + 0.3 * W[idx, 2], W[idx, 1] + 0.3 * W[idx, 3]
    P = np.column_stack([W[idx, 0], W[idx, 1], ground(x, y) + WALL_UP])
    r, c, dist, ok = _cast(cam, pano, cm.shape, P)
    wall = np.array([names.get(i, "") == "Wall" for i in range(256)])
    half = np.maximum(1, (WALL_CROP / 2 / np.maximum(dist, 1e-6) / math.radians(cam.deg_per_px()) * cm.shape[1] / cam.W)).astype(int)
    ih, iw = rgb.shape[:2]
    s = iw / cm.shape[1]
    keep, crops, cols = [], [], []
    for j in np.argsort(dist):
        if not ok[j] or len(keep) >= MAX_VIEWS or 2 * half[j] * s < MIN_CROP:
            continue
        r0, r1 = max(0, r[j] - half[j]), min(cm.shape[0], r[j] + half[j])
        c0, c1 = max(0, c[j] - half[j]), min(cm.shape[1], c[j] + half[j])
        w = wall[cm[r0:r1, c0:c1]]
        if not wall[cm[r[j] - 1:r[j] + 2, c[j] - 1:c[j] + 2]].all() or w.mean() < 0.4:
            continue
        a = rgb[int(r0 * s):int(r1 * s), int(c0 * s):int(c1 * s)]
        px = np.asarray(Image.fromarray(a).resize((w.shape[1], w.shape[0]), Image.BILINEAR))[w] / 255.0
        keep.append(j)
        crops.append(Image.fromarray(a))
        cols.append(None if gain is None else np.median(_lin(px), axis=0) * gain)
    if not keep:
        return []
    Q, kinds = classify(crops)
    out = []
    for j, q, col, im in zip(keep, Q, cols, crops):
        k = int(np.argmax(q))
        out.append((int(idx[j]), kinds[k], float(q[k]), col))
        if save and kinds[k] != "none" and q[k] >= WALL_SURE:
            save(kinds[k], im)
    return out


def shutter_of(rgb):
    """The name of a shutter's colour in facades.py (sRGB 0-1), or None: only the ones no glass or shade looks like."""
    import colorsys
    h, s, v = colorsys.rgb_to_hsv(*rgb)
    h *= 360
    if 75 <= h <= 175 and s > 0.18:
        return "verde_scuro" if v < 0.33 else "verde"
    if (h >= 340 or h <= 12) and s > 0.40 and v < 0.65:
        return "bordeaux"
    if 12 < h <= 40 and s > 0.42 and 0.15 < v < 0.65:
        return "marrone"
    return None


def tone_of(px):
    """(the commonest colour of the pixels (n, 3 linear reflectance), {shutter: share}); the mode in Lab, the median of
    what lies around it."""
    import cv2
    s = _srgb(px).astype(np.float32)
    lab = cv2.cvtColor(s[None], cv2.COLOR_RGB2LAB)[0]
    q = np.floor(lab / TONE_CELL).astype(int)
    # the mode among the lighter colours: plaster is lighter than its windows
    light = lab[:, 0] >= np.percentile(lab[:, 0], 35)
    best = Counter(map(tuple, q[light])).most_common(1)[0][0]
    centre = np.median(lab[(q == best).all(1)], axis=0)
    m = np.linalg.norm(lab - centre, axis=1) < 10
    tone = np.median(px[m], axis=0)
    far = np.linalg.norm(lab - centre, axis=1) > 18
    sh = Counter()
    if far.any():
        sub = s[far][:: max(1, far.sum() // 3000)]
        for c in sub:
            k = shutter_of(c)
            if k:
                sh[k] += 1
        sh = {k: v / len(sub) * float(far.mean()) for k, v in sh.items()}
    return tone, dict(sh)


def centre(b):
    """The middle of the walls' box: finds the house again in another edition of swissBUILDINGS3D, with other UUIDs."""
    w = np.asarray(b["walls"]).reshape(-1, 3)[:, :2]
    return [] if not len(w) else [round(float(v), 2) for v in (w.min(0) + w.max(0)) / 2]


def tone_views(cam, pano, rgb, lab, blds, gain, facades, max_dist=50.0, seen=None):
    """{building uuid: (reflectance rgb, cells, {shutter: share})}. seen: a list that gets the cells of every building."""
    import street_facades as sf
    out = {}
    for bi in np.unique(pano.bid[pano.bid >= 0]):
        px, tot = [], np.zeros(4, int)
        for f in facades(int(bi)):
            st = []
            r = sf.observe(cam, pano, rgb, lab, int(bi), f, res=0.08, max_dist=max_dist, stages=st)
            tot[:len(st)] += st
            if r is not None:
                m = r[1] > 0.1
                px.append(r[0][m])
        n = sum(len(p) for p in px)
        if seen is not None:
            seen.append((n, *tot.tolist(), len(facades(int(bi)))))
        if n * 4 < MIN_TONE or gain is None:
            continue
        tone, sh = tone_of(_lin(np.concatenate(px) / 255.0) * gain)
        out[blds[bi]["uuid"]] = (tone, n, sh, centre(blds[bi]))
    return out


class Survey:
    """The votes of the photos of one tile."""

    def __init__(self, scene, ground, out):
        self.P = load_points([float(v) for v in scene["rect"]])
        self.blds, self.ground, self.out = scene["buildings"], ground, out
        self.res = {"rails": [], "walls": [], "tones": []}
        self.cache, self.n = {}, Counter()
        print("survey: %d buildings, %d with walls, %d with roofs, %d edge and %d wall points" % (
            len(self.blds), sum(len(b["walls"]) > 0 for b in self.blds), sum(len(b["roofs"]) > 0 for b in self.blds),
            len(self.P["edge"]), len(self.P["wall"])), flush=True)

    def facades(self, bi):
        import street_facades as sf
        if bi not in self.cache:
            self.cache[bi] = sf.facades_of(self.blds[bi])
        return self.cache[bi]

    def save(self, kind, im):
        """A few crops of every kind, to look at."""
        self.n[kind] += 1
        if self.n[kind] <= 6:
            d = os.path.join(self.out, "crops")
            os.makedirs(d, exist_ok=True)
            im.convert("RGB").resize((128, 128)).save(os.path.join(d, f"{kind}_{self.n[kind]}.jpg"), quality=80)

    def photo(self, p, pano, rgb):
        from PIL import Image
        cm, names, cam = np.asarray(Image.open(p["seg"])), p["seg_names"], p["cam"]
        E, W = self.P["edge"], self.P["wall"]
        full = rgb if rgb.shape[:2] == cm.shape else np.asarray(Image.fromarray(rgb).resize(cm.shape[::-1]))
        gain = light_of(full, cm, names)
        for i, v in rail_votes(cam, pano, cm, names, E, self.ground):
            self.res["rails"].append([*E[i, :2].tolist(), v, p["id"]])
        for i, k, q, col in wall_views(cam, pano, rgb, cm, names, W, self.ground, gain, save=self.save):
            self.res["walls"].append([*W[i, :2].tolist(), k, round(q, 3), None if col is None else [round(float(c), 4) for c in col], p["id"]])
        seen = []
        for uid, (tone, n, sh, at) in tone_views(cam, pano, rgb, p["lab"], self.blds, gain, self.facades, seen=seen).items():
            self.res["tones"].append([uid, [round(float(c), 4) for c in tone], n, {k: round(v, 3) for k, v in sh.items()}, p["id"], at])

        share = lambda kinds: float(np.isin(cm, [i for i, n in names.items() if n in kinds]).mean())
        print("  survey %s: light %s, paved %.3f, rail %.4f of the picture, houses in view %d, best (cells, 4 tests, facades) %s" % (
            p["id"], None if gain is None else np.round(gain, 2).tolist(), share(PAVED), share(("Guard Rail",)), len(seen),
            sorted(seen)[::-1][:3]), flush=True)

    def write(self):
        with open(os.path.join(self.out, "survey.json"), "w") as f:
            json.dump(self.res, f, separators=(",", ":"))
        print("survey:", {k: len(v) for k, v in self.res.items()}, dict(self.n), flush=True)


# ---------------------------------------------------------------------------------------------------- all the photos
RAIL_MIN = 2                  # photos that agree on a rail; against one, one is enough where none is for it
TONE_Y = (0.18, 0.75)         # the reflectance a plaster may have
DARK_Y = 0.25
# 700 brown and 242 dark red against 80 green ones in the first survey of all: doors, glass and shade in warm light. A green is one
SHUTTERS = ("verde", "verde_scuro")
SHUTTER_MIN = 0.05            # of the facade, in half of its photos or more


def gather_rails(rows):
    by = defaultdict(dict)
    for x, y, v, pid in rows:
        by[(x, y)][pid] = v
    out = []
    for (x, y), v in sorted(by.items()):
        yes, n = sum(v.values()), len(v)
        if yes >= RAIL_MIN and yes > n / 2:
            out.append([x, y, 1])
        elif yes == 0:
            out.append([x, y, 0])
    return out


def gather_walls(rows):
    by = defaultdict(list)
    for x, y, k, q, col, pid in rows:
        by[(x, y)].append((k, q, col, pid))
    out = []
    for (x, y), v in sorted(by.items()):
        w = Counter()
        for k, q, _, _ in v:
            if q >= WALL_SURE:
                w[k] += q
        if not w:
            continue
        kind, best = w.most_common(1)[0]
        if kind == "none" or best < 0.6 * sum(w.values()):
            continue
        cols = [c for k, q, c, _ in v if k == kind and c is not None]
        if kind == "plaster" and not cols:
            continue
        rgb = [round(float(c), 3) for c in _srgb(np.median(cols, axis=0))] if cols else None
        out.append([x, y, kind, len({p for *_, p in v}), rgb])
    return out


def gather_tones(rows):
    by = defaultdict(dict)
    where = {}
    for uid, tone, n, sh, pid, *at in rows:
        where[uid] = at[0] if at else []
        if n > by[uid].get(pid, (0, 0, 0))[1]:
            by[uid][pid] = (tone, n, sh)
    out = {}
    for uid, v in sorted(by.items()):
        T = np.array([t for t, _, _ in v.values()])
        Y = T @ np.array([0.2126, 0.7152, 0.0722])
        # the hue of all the photos, the brightness of the ones in the sun (the asphalt is in the sun more often)
        chroma = np.median(T / Y[:, None], axis=0)
        y = float(np.clip(np.percentile(Y, 60), *TONE_Y))
        if len(v) == 1 and y < DARK_Y:                 # one photo alone and dark: shade, a truck or a tarpaulin more often than a wall
            continue
        rec = {"at": where[uid], "rgb": [round(float(c), 3) for c in _srgb(chroma * y)], "photos": len(v)}
        c = Counter(k for _, _, sh in v.values() for k, s in sh.items() if s >= SHUTTER_MIN and k in SHUTTERS)
        if c and len(v) >= 2:
            k, n = c.most_common(1)[0]
            if n >= max(2, len(v) / 2):
                rec["shutter"] = k
                rec["shutter_frac"] = round(float(np.median([sh.get(k, 0.0) for _, _, sh in v.values()])), 3)
        out[uid] = rec
    return out


def gather(folders, dati=DATI):
    rows = {"rails": [], "walls": [], "tones": []}
    for d in folders:
        f = os.path.join(d, "survey.json")
        if os.path.exists(f):
            for k, v in json.load(open(f)).items():
                rows[k] += v
    R, W, T = gather_rails(rows["rails"]), gather_walls(rows["walls"]), gather_tones(rows["tones"])
    for name, d in (("street_rails", {"edges": R}), ("street_walls", {"walls": W}), ("street_tones", {"houses": T})):
        with open(os.path.join(dati, name + ".json"), "w", encoding="utf-8") as f:
            json.dump(d, f, separators=(",", ":"))
    print("rails: %d points with, %d without; walls: %s; houses: %d, with shutters %d"
          % (sum(r[2] for r in R), sum(1 - r[2] for r in R), dict(Counter(w[2] for w in W)), len(T), sum("shutter" in t for t in T.values())))
    return R, W, T


def sheet(folders):
    """verifica/street/survey.jpg: crops of every kind of wall, and the tones of the houses with their brightness; and
    survey_votes.json.gz, every vote (to gather them again with other thresholds)."""
    import colorsys, glob
    from PIL import Image
    out = os.path.join(REPO, "verifica", "street")
    rows = {"rails": [], "walls": [], "tones": []}
    im = Image.new("RGB", (128 * 16, 128 * 4), (40, 40, 40))
    for r, kind in enumerate(("stone", "concrete", "plaster")):
        fs = sorted(f for d in folders for f in glob.glob(os.path.join(d, "crops", kind + "_*.jpg")))
        for c, f in enumerate(fs[:: max(1, len(fs) // 16)][:16]):
            im.paste(Image.open(f), (c * 128, r * 128))
    tones = gather([d for d in folders])[2].values()
    cols = sorted((tuple(t["rgb"]) for t in tones), key=lambda c: colorsys.rgb_to_hls(*c)[1])
    for i, c in enumerate(cols[:: max(1, len(cols) // 512 + 1)][:512]):
        im.paste(tuple(int(255 * v) for v in c), (i % 128 * 16, 384 + i // 128 * 32, i % 128 * 16 + 16, 416 + i // 128 * 32))
    im.save(os.path.join(out, "survey.jpg"), quality=82)
    for d in folders:
        f = os.path.join(d, "survey.json")
        if os.path.exists(f):
            for k, v in json.load(open(f)).items():
                rows[k] += v
    with gzip.open(os.path.join(out, "survey_votes.json.gz"), "wt") as f:
        json.dump(rows, f, separators=(",", ":"))


if __name__ == "__main__":
    points() if sys.argv[1] == "points" else (sheet if sys.argv[1] == "sheet" else gather)(sys.argv[2:])
