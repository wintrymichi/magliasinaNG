"""Pedestrian crossings where the 10 cm aerial photo shows them (2026-12-27): the measuring half; zebra_photo.py lays them.

markings_rules lays a crossing at every crossing node of OpenStreetMap: square to the road, across the whole carriageway, 3 or 4 m
long. The node is where somebody clicked, so the bars were up to some metres beside the real ones, never at an angle and often one or two
too many. SWISSIMAGE (swisstopo) shows the real bars: yellow, 0.5 m wide, about 1 m apart.

The method and the core of `match` come from fsdviz by Denys Vitali (https://github.com/denysvitali/fsdviz, scripts/surfaces/
ortho_paint.py), used with the author's permission: the photo is sampled along and across the road, a Fourier sum over the likely
spacings finds a regular row of yellow bars, its spacing, phase and slant; then every bar is looked at by itself (paint against
the two gaps beside it) and the ends of the bars give length and skew. Changed here: the width of the road is not needed (a zone has
no measured one before its roads are built), a crossing with an island gives two rows, and the row may lie further from the node.

measure(rgb, d) -> list of rows, each a dict in metres relative to the middle of the window, or [] where nothing is sure: a car, a
tree or a shadow over the crossing is no reason to guess.

    python crossings_photo.py OUT.json.gz     (MAGLIASO_ZONE set, download_osm.py run; needs swisstopo: strisce_misura.yml)
"""
import gzip, json, math, sys
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
import numpy as np
from scipy import ndimage

STEP = 0.10
ALONG = np.arange(-75, 76) * STEP            # m along the road, the rows of a patch
HALF = 9.0                                   # m across to either side
RADIUS = int(round((HALF + 1.2) / STEP))
PITCH = np.arange(0.9, 1.171, 0.015)         # m from bar to bar
SLOPE = np.arange(-0.24, 0.241, 0.03)        # sideways drift of a bar per metre along the road
ENERGY = 3.4                                 # of the regular pattern
SEEN, SEEN_MEAN = 0.17, 0.26                 # paint against its gaps: of one bar, of a row
SHARE = 0.72                                 # of the bars of a row must be seen
BARS = 3                                     # a row has at least so many
FAR = 3.6                                    # m along the road from the node
HOLE = 2                                     # bars in a row that may be hidden (a car); more is an island
BARE_L, BARE_STD, BARE_SAT = 55.0, 13.0, 0.13       # asphalt in the light: brightness, how even it is, how grey
WINDOW = 13.0                                # m, half the side of the window read round a node


@lru_cache(maxsize=1)
def _kernel():
    x = np.arange(-RADIUS, RADIUS + 1) * STEP
    return np.exp(-2j * np.pi * x[:, None] / PITCH).astype(np.complex64)


@lru_cache(maxsize=1)
def _align():
    return np.exp(2j * np.pi * ALONG[:, None, None] * SLOPE[None, :, None] / PITCH).astype(np.complex64)


def yellow(rgb):
    """0..1: road paint yellow, measured against the brightness of the place (bars in the shade of a tree count, leaves do not)."""
    r, g, b = np.moveaxis(rgb.astype(np.float32), -1, 0)
    d = np.minimum(r, g) - b
    return (np.clip((d - 4 - g * 0.043 + 7.5 * np.clip((78 - r) / 40, 0, 1)) / (6 + g * 0.105), 0, 1)
            * np.clip((r - 0.81 * g + 1) / (2 + 0.08 * g), 0, 1) * np.clip((r - 21) / 25, 0, 1))


def patch(rgb, d, centre=(0.0, 0.0)):
    """The window rgb (row 0 = north, STEP m a pixel, its middle at 0, 0) sampled along d (unit vector) and across it (left +)."""
    n = np.array([-d[1], d[0]])
    off = np.arange(-RADIUS, RADIUS + 1) * STEP
    P = np.asarray(centre) + ALONG[:, None, None] * d + off[None, :, None] * n
    h, w = rgb.shape[:2]
    at = (h / 2 - 0.5 - P[..., 1] / STEP, w / 2 - 0.5 + P[..., 0] / STEP)
    return np.stack([ndimage.map_coordinates(rgb[..., k].astype(np.float32), at, order=1, mode="constant") for k in range(3)], -1)


def match(rgb):
    """[{distance, across, count, spacing, slope, skew, length, seen}] of the rows of bars in a patch."""
    mask = yellow(rgb)
    if mask.max() < 0.25 or mask.sum() < 80:
        return []
    spectrum = ndimage.uniform_filter1d((mask @ _kernel())[:, None, :] * _align(), 31, axis=0)
    energy = np.abs(spectrum)
    energy = energy * (np.abs(ALONG) <= FAR)[:, None, None] * (1 - np.abs(ALONG)[:, None, None] / 24)
    row, a, b = np.unravel_index(np.argmax(energy), energy.shape)
    if abs(spectrum[row, a, b]) < ENERGY:
        return []
    pitch, slope = float(PITCH[b]), float(SLOPE[a])
    x = -np.angle(spectrum[row, a, b]) * pitch / (2 * np.pi) + pitch * np.arange(-12, 13)
    x = x[np.abs(x + ALONG[row] * slope) < HALF]
    pos = x[None, :] + ALONG[:, None] * slope
    t = np.broadcast_to(np.arange(len(mask))[:, None], pos.shape)
    smooth = ndimage.uniform_filter1d(mask, 3, axis=1)

    def sample(dx):
        return ndimage.map_coordinates(smooth, (t, (pos + dx) / STEP + RADIUS), order=1)
    contrast = sample(0) - (sample(-pitch / 2) + sample(pitch / 2)) / 2
    strength = ndimage.uniform_filter1d(contrast, 29, axis=0)[max(row - 6, 0):row + 7].max(axis=0)
    seen = np.flatnonzero(strength > SEEN)
    if len(seen) < BARS:
        return []
    fine = ndimage.uniform_filter1d(contrast, 5, axis=0)
    bare = _bare(rgb, x, slope, row)
    out = []
    for idx in np.split(seen, np.where(np.diff(seen) > HOLE + 1)[0] + 1):
        first, count = int(idx[0]), int(idx[-1] - idx[0] + 1)
        if count < BARS or len(idx) < count * SHARE or strength[idx].mean() < SEEN_MEAN:
            continue
        ends = []
        for j in idx:
            on = (fine[:, j] > max(0.14, strength[j] * 0.44)) & (np.abs(ALONG - ALONG[row]) < 3.45)
            v = np.flatnonzero(ndimage.binary_closing(on, structure=np.ones(6)))
            if len(v) >= 18 and 2.3 < ALONG[v[-1]] - ALONG[v[0]] < 6:
                ends.append((x[j], (ALONG[v[0]] + ALONG[v[-1]]) / 2, ALONG[v[-1]] - ALONG[v[0]] + STEP))
        dist, skew, length = float(ALONG[row]), 0.0, None
        if len(ends) >= 3:
            u, c, ln = np.array(ends).T
            k, m = np.polyfit(u, c, 1)
            if abs(k) <= 0.45 and np.median(np.abs(c - m - k * u)) < 0.28:
                skew, dist = float(k), float(m)
            else:
                dist = float(np.median(c))
            length = float(np.clip(np.median(ln), 2.5, 5.9))
        # a bar not seen where the asphalt lies open is none (an island on one level with the road); a hidden one is
        gap = [int(j - first) for j in range(first, first + count) if j not in idx and bare[j]]
        # bars that may go on under a tree, in the dark or under a car, to the right and to the left
        more = []
        for j, step in ((first - 1, -1), (first + count, 1)):
            k = 0
            while 0 <= j < len(x) and not bare[j] and k < 9:
                j, k = j + step, k + 1
            more.append(k)
        out.append({"gap": gap, "more": more, "distance": dist, "across": float(x[first]), "count": count, "spacing": pitch, "slope": slope, "skew": skew,
                    "length": length, "seen": round(float(strength[idx].mean()), 3), "fitted": len(ends)})
    return out


def _bare(rgb, x, slope, row):
    """For every place x of a bar: is there open asphalt, evenly grey and in the light?"""
    out = np.zeros(len(x), bool)
    k = np.arange(max(row - 14, 0), min(row + 15, len(rgb)))
    for j, v in enumerate(x):
        c = (v + ALONG[k] * slope) / STEP + RADIUS
        at = (np.repeat(k, 5), (c[:, None] + np.arange(-2, 3)).ravel())
        q = np.stack([ndimage.map_coordinates(rgb[..., i], at, order=1, mode="nearest") for i in range(3)], -1)
        light = q.mean(1)
        out[j] = light.mean() > BARE_L and light.std() < BARE_STD and np.ptp(q.mean(0)) < BARE_SAT * light.mean()
    return out


def bars(row, d, origin=(0.0, 0.0), more=(0, 0)):
    """The bars of a row of match(): [(from (x, y), to (x, y))], d the way along the road, left +. more: so many on either side."""
    n, out = np.array([-d[1], d[0]]), []
    length = row["length"] or 3.0
    for i in range(-more[0], row["count"] + more[1]):
        if i in row.get("gap", ()):
            continue
        x = row["across"] + i * row["spacing"]
        y = row["distance"] + row["skew"] * x
        c = np.asarray(origin) + n * (x + row["slope"] * y) + d * y
        v = d + row["slope"] * n
        v = v / np.hypot(*v) * length / 2
        out.append((c - v, c + v))
    return out


def measure(rgb, d):
    """The rows of bars round the middle of a window, for a road along d; looked at again from the middle of what was found, so that
    a crossing at the edge of the patch is seen whole."""
    rows = match(patch(rgb, d))
    if rows:
        s = np.mean([r["distance"] for r in rows])
        if abs(s) > 1.0:
            again = match(patch(rgb, d, np.asarray(d) * s))
            if sum(r["count"] for r in again) >= sum(r["count"] for r in rows):
                for r in again:
                    r["distance"] += s
                    r["across"] -= r["slope"] * s                    # (bars() counts the slant from the node)
                rows = again
    return rows


# ---------------------------------------------------------------------- all the crossings of a zone
def way_at(node, ways):
    """The way (unit vector) of the road through a crossing node, or None: a footpath, a cycle track."""
    for w, k in ways.get(node, ()):
        g = w["xy"]
        v = g[min(k + 1, len(g) - 1)] - g[max(k - 1, 0)]
        if np.hypot(*v) > 0.1:
            return v / np.hypot(*v)
    return None


def zone_crossings():
    """[(OSM id, x, y, way)] of the crossings of the zone that are not told to be unmarked, on roads for cars."""
    import osm
    from config import ZONE
    W, N = osm.load()
    N = [n for n in N if n["tags"].get("highway") == "crossing" and n["tags"].get("crossing") not in ("unmarked", "no")]
    if ZONE:
        x0, y0, x1, y1 = ZONE["core_local"]
        N = [n for n in N if x0 <= n["x"] <= x1 and y0 <= n["y"] <= y1]
    ids, ways = {n["id"] for n in N}, {}
    for w in W:
        if w["tags"].get("highway") in osm.DRIVE:
            for k, i in enumerate(w["nodes"]):
                if i in ids:
                    ways.setdefault(i, []).append((w, k))
    out = [(n["id"], n["x"], n["y"], way_at(n["id"], ways)) for n in N]
    return [c for c in out if c[3] is not None]


def window(x, y):
    """The aerial photo round (x, y): row 0 = north, STEP m a pixel."""
    import ortho10
    n = int(round(2 * WINDOW / STEP))
    o = (np.arange(n) + 0.5) * STEP - WINDOW
    X, Y = np.meshgrid(x + o, y - o)
    return np.nan_to_num(ortho10.sample(X, Y)).clip(0, 255).astype(np.uint8).reshape(n, n, 3)


def record(c, rows):
    """A measured crossing as it is kept in dati/strisce_foto.json.gz: LV95, so that every level can read it."""
    from config import local_to_lv95
    e, n = local_to_lv95(c[1], c[2])
    r3 = [{k: (v if v is None or k in ("count", "fitted", "gap", "more") else round(float(v), 3)) for k, v in r.items()} for r in rows]
    return {"id": int(c[0]), "e": round(float(e), 2), "n": round(float(n), 2), "a": round(math.atan2(c[3][1], c[3][0]), 4), "rows": r3}


def merge(out, files):
    """The measured crossings of several zones in one file, each once."""
    all_ = {}
    for f in files:
        for c in json.load(gzip.open(f, "rt"))["crossings"]:
            all_[c["id"]] = c
    save(out, [all_[i] for i in sorted(all_)])
    return len(all_)


def save(out, crossings):
    head = {"about": "Pedestrian crossings measured in SWISSIMAGE 10 cm (c) swisstopo at the crossing nodes of OpenStreetMap ((c) OpenStreetMap "
                     "contributors, ODbL) by crossings_photo.py; method after fsdviz by Denys Vitali, with permission"}
    with open(out, "wb") as f, gzip.GzipFile(fileobj=f, mode="wb", mtime=0) as g:         # the same bytes every time
        g.write(json.dumps({**head, "crossings": crossings}, separators=(",", ":")).encode())


def main(out):
    C = zone_crossings()
    import ortho10
    ortho10.tile_index()
    with ThreadPoolExecutor(8) as ex:
        R = list(ex.map(lambda c: measure(window(c[1], c[2]), c[3]), C))
    got = [record(c, r) for c, r in zip(C, R) if r]
    save(out, got)
    print("crossings_photo: %d of %d crossings measured" % (len(got), len(C)), flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "merge":
        print(merge(sys.argv[2], sys.argv[3:]), "crossings")
    else:
        main(sys.argv[1])
