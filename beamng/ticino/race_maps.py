"""The race pictures of the launcher's tab «Cronoscalate»: each hill climb and rally stage drawn on swisstopo's aerial photo,
for the Malcantone's time trials and the Ticino's races alike (michi, 2026-12-26: "entrambi li fai uguali con le mappe
satellitari").

    python race_maps.py lines <roads.json> <folder holding gameplay/missions/magliaso_pura>
        the roads -> dati/race_lines.json (every race's line, 1 m exact) and the launcher's Assets/malcantone_races.json (the
        numbers and heights of the Malcantone's five, the format of dati/races.json). The missions are those of a released map
    python race_maps.py pictures [id ...]
        dati/race_lines.json + the aerial photo -> the launcher's Assets/races/<id>.jpg. Needs wms.geo.admin.ch, which the
        cloud container does not reach: .github/workflows/race_maps.yml runs it (race_maps_stamp.txt)

The photo is SWISSIMAGE of the Federal Office of Topography swisstopo, free to use with its source, which each picture names.
"""
import io
import json
import os
import sys
import time
import urllib.parse
import urllib.request

import races

HERE = os.path.dirname(os.path.abspath(__file__))
LINES = os.path.join(HERE, "dati", "race_lines.json")
ASSETS = os.path.join(HERE, "..", "launcher", "Assets")
MALCANTONE = os.path.join(ASSETS, "malcantone_races.json")
PICTURES = os.path.join(ASSETS, "races")
KINDS = {"001": "climb", "002": "climb", "003": "climb", "004": "rally", "005": "rally"}

E0, N0, K = 2710830.0, 1094360.0, 1.0001374973449562       # LV95 of the level's frame (worldmap.py, pipeline/config.py)
WMS = "https://wms.geo.admin.ch/"
LAYER = "ch.swisstopo.swissimage"
W, H = 990, 540             # px: the launcher shows it 330 x 180, and larger after a click
SS = 2                      # fetched and drawn this much finer
PAD = 0.11                  # of the picture free on every side
MIN_W = 900.0               # m: the narrowest view
DARK = 0.82                 # the photo a little darker, the line stands out
CLIMB, RALLY = (229, 48, 38), (0, 122, 224)
START, FINISH = (46, 160, 67), (24, 24, 22)
QUALITY = 78


# ------------------------------------------------------------------ the lines
def make_lines(roads_path, root):
    P, graph = races._pipeline(), races.Graph(races.read_roads(roads_path))
    out, malcantone = {}, []

    def keep(rid, kind, L, laps=1):
        out[rid] = {"kind": kind, "line": races.simplify(L[:len(L) // laps + 2], 1.0)}

    for race in races.RACES:
        L, _ = races.trace(P, graph, race)
        keep(race[0], race[1], L, race[6].get("laps", 1))
    folder = os.path.join(root, "gameplay", "missions", "magliaso_pura", "timeTrial")
    for rid in sorted(os.listdir(folder)):
        race, info = races.read_mission(os.path.join(folder, rid))
        nodes = sorted(race["pathnodes"], key=lambda n: n["oldId"])
        L, s = P.resample(graph.line([n["pos"][:2] for n in nodes]))
        e = races.entry(rid, KINDS[rid[:3]], race["name"], L, s)
        e["gold_s"] = info["missionTypeData"]["goldTime"]
        malcantone.append(e)
        keep(rid, KINDS[rid[:3]], L)
        print("%-26s %6.2f km  %4d -> %4d m  climb %4d  over itself %d m" % (
            rid, s[-1] / 1000, L[0, 2], L[-1, 2], e["climb_m"], races.overlaps(L, s)))
    races._write(LINES, {"version": 1, "races": dict(sorted(out.items()))}, indent=None)
    races._write(MALCANTONE, {"version": 1, "level": "magliaso_pura", "races": malcantone}, indent=None)


# ------------------------------------------------------------------ the pictures
def view(line):
    """(x0, y0, x1, y1) of the picture in the level's frame: the whole line, PAD free round it, W : H."""
    xs, ys = [p[0] for p in line], [p[1] for p in line]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    w = max((max(xs) - min(xs)) / (1 - 2 * PAD), (max(ys) - min(ys)) / (1 - 2 * PAD) * W / H, MIN_W)
    h = w * H / W
    return cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2


def photo(box):
    from PIL import Image
    e0, n0, e1, n1 = E0 + box[0] * K, N0 + box[1] * K, E0 + box[2] * K, N0 + box[3] * K
    q = {"SERVICE": "WMS", "VERSION": "1.3.0", "REQUEST": "GetMap", "LAYERS": LAYER, "STYLES": "", "CRS": "EPSG:2056",
         "BBOX": "%.1f,%.1f,%.1f,%.1f" % (e0, n0, e1, n1), "WIDTH": W * SS, "HEIGHT": H * SS, "FORMAT": "image/jpeg"}
    for k in range(5):
        try:
            with urllib.request.urlopen(WMS + "?" + urllib.parse.urlencode(q), timeout=90) as r:
                return Image.open(io.BytesIO(r.read())).convert("RGB")
        except OSError as e:              # also what is no picture (an XML error)
            print("  photo: %s, again" % e, flush=True)
            time.sleep(5 * (k + 1))
    raise RuntimeError("no aerial photo of %s" % (box,))


def draw(img, box, race):
    """The line, its start (green) and finish (black) and the source on the photo."""
    from PIL import Image, ImageDraw, ImageEnhance, ImageFont
    img = ImageEnhance.Brightness(img.resize((W * SS, H * SS), Image.LANCZOS)).enhance(DARK)
    k = W * SS / (box[2] - box[0])
    pts = [((x - box[0]) * k, (box[3] - y) * k) for x, y in race["line"]]
    d = ImageDraw.Draw(img)

    def dot(p, r, c):
        d.ellipse((p[0] - r, p[1] - r, p[0] + r, p[1] + r), fill=c)

    for width, colour in ((10 * SS, (255, 255, 255)), (6 * SS, RALLY if race["kind"] == "rally" else CLIMB)):
        d.line(pts, fill=colour, width=width, joint="curve")
        for p in (pts[0], pts[-1]):
            dot(p, width / 2, colour)
    for p, c in ((pts[-1], FINISH), (pts[0], START)):
        dot(p, 17 * SS, (255, 255, 255))
        dot(p, 12 * SS, c)
    img = img.resize((W, H), Image.LANCZOS)
    d, t, f = ImageDraw.Draw(img), "© swisstopo", ImageFont.load_default(20)
    d.text((W - 12, H - 10), t, font=f, fill=(255, 255, 255), anchor="rs", stroke_width=2, stroke_fill=(30, 30, 30))
    return img


def make_pictures(only=()):
    with open(LINES, encoding="utf-8") as f:
        todo = json.load(f)["races"]
    os.makedirs(PICTURES, exist_ok=True)
    for rid, race in todo.items():
        if only and rid not in only and rid[:3] not in only:
            continue
        box = view(race["line"])
        img = draw(photo(box), box, race)
        dst = os.path.join(PICTURES, rid + ".jpg")
        img.save(dst, quality=QUALITY, optimize=True, progressive=True)
        print("%-26s %5.1f km wide  %4d KB" % (rid, (box[2] - box[0]) / 1000, os.path.getsize(dst) // 1024), flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "lines":
        make_lines(*sys.argv[2:4])
    else:
        make_pictures(sys.argv[2:])
