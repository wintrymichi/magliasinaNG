#!/usr/bin/env python3
"""What the game's map needs from swisstopo, fetched where its server can be reached (the cloud sessions cannot).

    python fetch_swisstopo.py probe                      what the collections hold: items, files, sizes, first lines
    python fetch_swisstopo.py names <work> <out folder>  addresses_ticino.csv.gz and names_ticino.csv.gz
    python fetch_swisstopo.py map <work> <out.tmap>      the national map, all scales, cut into the game's squares

Needs numpy, Pillow, requests. <work> keeps the downloads, so a run that was cut off goes on. Free geodata of swisstopo (OGD), also for
commercial use, with the source: (c) swisstopo.

The .tmap: "TMAP", uint32 length of a JSON header, the header, then WebP pictures of 512 x 512. The header's "levels", coarse first:
m (metres a pixel), x0, y0 (the level's west and NORTH edge, metres from the corner of tile 0_0, y to the north), cols, rows, and "at":
for each square, row by row from the north, [offset from the end of the header, length], length 0 where there is none.
"""
import csv, gzip, io, json, os, struct, sys, threading, time, zipfile
from concurrent.futures import ThreadPoolExecutor
import numpy as np
import requests

STAC = "https://data.geo.admin.ch/api/stac/v0.9/collections/"
E0, N0, K = 2710830.0, 1094360.0, 1.0001374973449562     # LV95 = E0 + x * K, N0 + y * K (beamng/pipeline/config.py)
CORNER = (-7230.0, -4731.0)                              # of tile 0_0, in metres of the level
SQ = 512
HERE = os.path.dirname(os.path.abspath(__file__))
PLAN = os.path.join(HERE, "..", "..", "..", "beamng", "ticino", "zones")
# metres a pixel in the game, the map drawn for about that size on a screen, its own metres a pixel
LEVELS = [(100.0, "pk1000", 50.0), (40.0, "pk500", 25.0), (20.0, "pk200", 10.0), (10.0, "pk100", 5.0), (5.0, "pk50", 2.5), (2.5, "pk25", 1.25), (1.25, "pk25", 1.25)]
HOMES = 350.0                                            # the finest level only this near to an address
AROUND = {100.0: 40000.0, 40.0: 12000.0, 20.0: 6000.0, 10.0: 3000.0, 5.0: 1200.0, 2.5: 400.0, 1.25: 0.0}      # m beyond the zones


def get(url, **kw):
    for i in range(6):
        try:
            r = requests.get(url, timeout=120, **kw)
            r.raise_for_status()
            return r
        except Exception as e:
            print("again:", url[:120], e, flush=True)
            time.sleep(4 * (i + 1))
    raise SystemExit("cannot get " + url)


def items(coll, bbox=None):
    url, params, out = STAC + coll + "/items", {"limit": 100}, []
    if bbox:
        params["bbox"] = ",".join("%.5f" % v for v in bbox)
    while url:
        j = get(url, params=params).json()
        out += j["features"]
        params, url = None, next((l["href"] for l in j.get("links", []) if l["rel"] == "next"), None)
    return out


def fetch(url, folder):
    to = os.path.join(folder, url.rsplit("/", 1)[1])
    if not os.path.exists(to):
        os.makedirs(folder, exist_ok=True)
        with get(url, stream=True) as r, open(to + ".part", "wb") as f:
            for b in r.iter_content(1 << 20):
                f.write(b)
        os.replace(to + ".part", to)
    return to


def wgs(e, n):
    """LV95 to WGS84, swisstopo's short formula (1 m)."""
    y, x = (e - 2600000) / 1e6, (n - 1200000) / 1e6
    lon = 2.6779094 + 4.728982 * y + 0.791484 * y * x + 0.1306 * y * x * x - 0.0436 * y ** 3
    lat = 16.9023892 + 3.238272 * x - 0.270978 * y * y - 0.002528 * x * x - 0.0447 * y * y * x - 0.0140 * x ** 3
    return lon * 100 / 36, lat * 100 / 36


def zone_boxes():
    """Of every zone: west, south, east, north in metres from the corner of tile 0_0."""
    out = []
    for z in json.load(open(os.path.join(PLAN, "ticino_plan.json")))["zones"]:
        for root, _, files in os.walk(PLAN):
            if z + ".json" in files:
                c = json.load(open(os.path.join(root, z + ".json")))["core_local"]
                out.append((c[0] - CORNER[0], c[1] - CORNER[1], c[2] - CORNER[0], c[3] - CORNER[1]))
                break
        else:
            raise SystemExit("no plan of zone " + z)
    return np.array(out)


def lonlat_box(margin):
    Z = zone_boxes()
    c = [wgs(E0 + (x + CORNER[0]) * K, N0 + (y + CORNER[1]) * K) for x in (Z[:, 0].min() - margin, Z[:, 2].max() + margin)
         for y in (Z[:, 1].min() - margin, Z[:, 3].max() + margin)]
    return min(p[0] for p in c), min(p[1] for p in c), max(p[0] for p in c), max(p[1] for p in c)


def coll(pk):
    return "ch.swisstopo.pixelkarte-farbe-%s.noscale" % pk


def newest(its):
    """The sheets in their newest edition: {sheet: item}."""
    best = {}
    for f in its:
        parts = f["id"].split("_")
        year = max((p for p in parts if p.isdigit() and len(p) == 4 and "19" <= p[:2] <= "20"), default="0")
        sheet = f["id"].replace(year, "") if year != "0" else f["id"]
        when = f["properties"].get("datetime") or f["properties"].get("start_datetime") or year
        if sheet not in best or when > best[sheet][0]:
            best[sheet] = (when, f)
    return {k: v[1] for k, v in best.items()}


def picture_of(item):
    """The sheet in colour with the shaded relief."""
    tif = {k: a["href"] for k, a in item["assets"].items() if k.lower().endswith((".tif", ".tiff"))}
    for want in ("krel", "komb", ""):
        for k in sorted(tif):
            if want in k.lower():
                return tif[k]
    return None


def probe():
    box = lonlat_box(400)
    print("box", box)
    for pk in ("pk25", "pk50", "pk100", "pk200", "pk500", "pk1000"):
        try:
            its = items(coll(pk), box)
            new = newest(its)
            print(pk, len(its), "items,", len(new), "newest")
            for f in list(new.values())[:2]:
                print("  ", f["id"], f["properties"].get("datetime"), [(k, a.get("proj:epsg"), a.get("eo:gsd")) for k, a in f["assets"].items()])
        except SystemExit as e:
            print(pk, "FAILED", e)
    for c in ("ch.swisstopo.amtliches-gebaeudeadressverzeichnis", "ch.swisstopo.swissnames3d"):
        for f in items(c)[:3]:
            print(c, f["id"], [a["href"] for a in f["assets"].values()])


# ---------------------------------------------------------------- addresses and names
def table(path, want):
    """Rows of the csv in a zip whose name holds `want`."""
    with zipfile.ZipFile(path) as z:
        for n in sorted(z.namelist()):
            if n.lower().endswith(".csv") and want in n.lower():
                with z.open(n) as f:
                    t = io.TextIOWrapper(f, "utf-8-sig", newline="")
                    sep = ";" if ";" in t.readline() else ","
                with z.open(n) as f:
                    yield from csv.DictReader(io.TextIOWrapper(f, "utf-8-sig", newline=""), delimiter=sep)


def write(path, rows, head):
    raw = io.StringIO()
    w = csv.writer(raw, delimiter=";", lineterminator="\n")
    w.writerow(head)
    w.writerows(rows)
    with open(path, "wb") as f:
        f.write(gzip.compress(raw.getvalue().encode("utf-8"), 9, mtime=0))
    print(len(rows), "rows,", os.path.getsize(path) // 1000, "kB", path)


def level_xy(e, n):
    return round((float(e) - E0) / K, 1), round((float(n) - N0) / K, 1)


def names(work, out):
    os.makedirs(out, exist_ok=True)
    Z = zone_boxes()
    here = lambda x, y: bool(((Z[:, 0] <= x - CORNER[0]) & (x - CORNER[0] <= Z[:, 2]) & (Z[:, 1] <= y - CORNER[1]) & (y - CORNER[1] <= Z[:, 3])).any())
    url = next(a["href"] for f in items("ch.swisstopo.amtliches-gebaeudeadressverzeichnis") for a in f["assets"].values()
               if "2056" in a["href"] and a["href"].endswith("csv.zip") and "_ch_" in a["href"])
    rows = []
    for i, r in enumerate(table(fetch(url, work), "")):
        if i == 0:
            print("columns", list(r))
        if r["COM_CANTON"] in ("TI", "GR") and r["ADR_STATUS"] in ("real", "") and r["ADR_EASTING"]:
            x, y = level_xy(r["ADR_EASTING"], r["ADR_NORTHING"])
            if here(x, y):
                rows.append((r["STN_LABEL"], r["ADR_NUMBER"], r["ZIP_LABEL"], r["COM_NAME"], x, y))
    rows.sort(key=lambda r: [str(v) for v in r])
    write(os.path.join(out, "addresses_ticino.csv.gz"), rows, ("street", "number", "zip", "town", "x", "y"))
    url = next(a["href"] for f in sorted(items("ch.swisstopo.swissnames3d"), key=lambda f: f["id"], reverse=True) for a in f["assets"].values()
               if "2056" in a["href"] and a["href"].endswith("csv.zip"))
    rows, first = [], {}
    path = fetch(url, work)
    for what in ("ply", "pkt", "lin"):
        for r in table(path, what):
            if what not in first:
                first[what] = list(r)
                print(what, "columns", first[what])
            e, n = r.get("E") or r.get("X"), r.get("N") or r.get("Y")
            if e and n:
                x, y = level_xy(e, n)
                if here(x, y):
                    rows.append((r["NAME"], r["OBJEKTART"], r.get("Z", ""), r.get("EINWOHNERKATEGORIE", ""), x, y))
    rows = sorted(set(rows), key=lambda r: [str(v) for v in r])
    write(os.path.join(out, "names_ticino.csv.gz"), rows, ("name", "kind", "height", "people", "x", "y"))


# ---------------------------------------------------------------- the map
class Sheets:
    """The sheets of one scale; the last few stay open."""

    def __init__(self, pk, work, box):
        from PIL import Image
        Image.MAX_IMAGE_PIXELS = None
        self.Image, self.all, self.open, self.lock = Image, [], {}, threading.Lock()
        urls = [u for u in (picture_of(f) for f in newest(items(coll(pk), box)).values()) if u]
        with ThreadPoolExecutor(3) as ex:
            paths = list(ex.map(lambda u: fetch(u, os.path.join(work, pk)), urls))
        for p in paths:
            with Image.open(p) as im:
                sx, sy = im.tag_v2[33550][:2]
                i, j, _, e, n, _ = im.tag_v2[33922][:6]
                w, n1 = e - i * sx, n + j * sy
                self.all.append((w, n1 - im.height * sy, w + im.width * sx, n1, sx, p))
        print(pk, len(self.all), "sheets, m a pixel", sorted({s[4] for s in self.all}), flush=True)

    def picture(self, p):
        with self.lock:
            if p not in self.open:
                while len(self.open) > 5:
                    self.open.pop(next(iter(self.open)))
                self.open[p] = self.Image.open(p).convert("RGB")
            else:
                self.open[p] = self.open.pop(p)               # the newest at the end
            return self.open[p]

    def square(self, e0, n1, size):
        """`size` metres of LV95 from (e0, n1) to the south-east, as a picture of SQ pixels, or None."""
        out, mask = None, None
        for w, s, e, n, res, p in self.all:
            if w < e0 + size and e > e0 and s < n1 and n > n1 - size:
                im = self.picture(p)
                box = ((e0 - w) / res, (n - n1) / res, (e0 - w + size) / res, (n - n1 + size) / res)
                px = SQ * max(1, round(size / res / SQ))       # first at a whole part of the size, then made smaller evenly
                a = (box[2] - box[0]) / px
                part = im.transform((px, px), self.Image.Transform.AFFINE, (a, 0, box[0], 0, a, box[1]),
                                    self.Image.Resampling.BILINEAR, fillcolor=(255, 255, 255))
                inside = self.Image.new("L", (1, 1), 255).transform((px, px), self.Image.Transform.EXTENT,
                                    (box[0] / im.width, box[1] / im.height, box[2] / im.width, box[3] / im.height), fillcolor=0)
                if out is None:
                    out, mask = self.Image.new("RGB", (px, px), (255, 255, 255)), self.Image.new("L", (px, px), 0)
                out.paste(part, (0, 0), inside)
                mask.paste(255, (0, 0), inside)
        if out is None or not mask.getextrema()[1]:
            return None
        # made smaller only when all sheets are in, or the white beyond a sheet's edge would show as a pale line at every joint
        return out if out.width == SQ else out.resize((SQ, SQ), self.Image.Resampling.LANCZOS)


def map_file(work, to):
    Z = zone_boxes()
    homes = None
    for p in (os.path.join(HERE, "addresses_ticino.csv.gz"), os.path.join(work, "addresses_ticino.csv.gz")):
        if os.path.exists(p):
            with gzip.open(p, "rt", encoding="utf-8") as f:
                homes = np.array([(float(r["x"]) - CORNER[0], float(r["y"]) - CORNER[1]) for r in csv.DictReader(f, delimiter=";")])
            break
    if homes is None:
        raise SystemExit("run `names` first: the finest level is made round the addresses")
    blob, head, at = open(to + ".part", "wb"), [], 0
    for m, pk, own in LEVELS:
        size, near = m * SQ, AROUND[m]
        x0, y0 = np.floor((Z[:, 0].min() - near) / size) * size, np.ceil((Z[:, 3].max() + near) / size) * size
        cols, rows = int(np.ceil((Z[:, 2].max() + near - x0) / size)), int(np.ceil((y0 - Z[:, 1].min() + near) / size))
        want = set()
        for r in range(rows):
            for c in range(cols):
                w, n = x0 + c * size, y0 - r * size
                if ((Z[:, 0] - near < w + size) & (Z[:, 2] + near > w) & (Z[:, 1] - near < n) & (Z[:, 3] + near > n - size)).any():
                    want.add((r, c))
        if m < 2.0:
            hit = set()
            for dx in (-HOMES, 0, HOMES):
                for dy in (-HOMES, 0, HOMES):
                    hit |= set(map(tuple, np.unique(np.c_[(y0 - homes[:, 1] - dy) // size, (homes[:, 0] + dx - x0) // size].astype(int), axis=0).tolist()))
            want &= hit
        sheets = Sheets(pk, work, lonlat_box(near))
        index, t0, n0 = [[0, 0]] * (rows * cols), time.time(), at
        # sheet by sheet, so that few are open at once
        order = sorted(want, key=lambda q: (int((x0 + q[1] * size) // 17500), int((y0 - q[0] * size) // 12000), q))

        def webp(q):
            im = sheets.square(E0 + (x0 + q[1] * size + CORNER[0]) * K, N0 + (y0 - q[0] * size + CORNER[1]) * K, size * K)
            if im is None:
                return b""
            b = io.BytesIO()
            im.save(b, "WEBP", quality=80, method=4)
            return b.getvalue()

        with ThreadPoolExecutor(4) as ex:
            for i, ((r, c), b) in enumerate(zip(order, ex.map(webp, order))):
                if b:
                    blob.write(b)
                    index[r * cols + c] = [at, len(b)]
                    at += len(b)
                if i % 200 == 0:
                    print("%s m: %d of %d, %.0f MB, %.0f s" % (m, i, len(order), at / 1e6, time.time() - t0), flush=True)
        head.append({"m": m, "x0": float(x0), "y0": float(y0), "cols": cols, "rows": rows, "at": index})
        print("level %s m done: %d squares, %.1f MB" % (m, len(order), (at - n0) / 1e6), flush=True)
    blob.close()
    join(to, head, to + ".part")


def join(to, head, blob):
    j = json.dumps({"format": 1, "px": SQ, "source": "(c) swisstopo", "levels": head}, separators=(",", ":")).encode()
    with open(to, "wb") as f, open(blob, "rb") as b:
        f.write(b"TMAP" + struct.pack("<I", len(j)) + j)
        while part := b.read(1 << 22):
            f.write(part)
    os.remove(blob)
    print(to, os.path.getsize(to) // 10 ** 6, "MB")


def cut(src, to, coarsest, finest, box):
    """A part of a .tmap: the levels from `coarsest` to `finest` m, all of them or only the squares that touch `box` (x0, y0, x1, y1)."""
    with open(src, "rb") as f:
        n = struct.unpack("<4xI", f.read(8))[0]
        head, base, at, out = json.loads(f.read(n)), 8 + n, 0, []
        with open(to + ".part", "wb") as b:
            for l in head["levels"]:
                if not finest <= l["m"] <= coarsest:
                    continue
                size, index = l["m"] * SQ, []
                for i, (o, k) in enumerate(l["at"]):
                    x, y = l["x0"] + i % l["cols"] * size, l["y0"] - i // l["cols"] * size
                    if k and (box is None or x < box[2] and x + size > box[0] and y > box[1] and y - size < box[3]):
                        f.seek(base + o)
                        b.write(f.read(k))
                        index.append([at, k])
                        at += k
                    else:
                        index.append([0, 0])
                out.append(dict(l, at=index))
    join(to, out, to + ".part")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["probe"]:
        probe()
    elif a[:1] == ["names"]:
        names(a[1], a[2])
    elif a[:1] == ["map"]:
        map_file(a[1], a[2])
    elif a[:1] == ["cut"]:                 # cut <src> <to> <coarsest m> <finest m> [x0,y0,x1,y1]
        cut(a[1], a[2], float(a[3]), float(a[4]), [float(v) for v in a[5].split(",")] if len(a) > 5 else None)
    else:
        raise SystemExit(__doc__)
