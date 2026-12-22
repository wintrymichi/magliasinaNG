"""Camera plan for the MagliasinaNG vs BeamNG.Earth comparison (2026-12-22, for michi's Reddit post).

Writes plan.json for mngcmp.lua: the same shots in both maps, every camera point given as WGS84 lat/lon (BeamNG.Earth
turns it into its own frame) and as x, y of the magliaso_pura level (config.py: LV95 minus the origin, over K).
Heights are not in the plan: mngcmp.lua measures the ground under every point in the game itself, with the same
function in both maps.

Shots:
  drive  a first-person "simulated drive" along a road (no car in the picture): the camera on the right lane at eye
         height, looking ahead along the road; the road comes from OpenStreetMap (beamng/dati/osm_area.json.gz), the
         data both maps were built from, so the camera stays on the carriageway in both.
  orbit  a slow drone arc around a point.
Each shot is FPS * SECONDS frames; frame 0 is also the still for the side-by-side pictures.

    python make_plan.py [out.json]
"""
import gzip, json, math, os, sys

from pyproj import Transformer

HERE = os.path.dirname(os.path.abspath(__file__))
OSM = os.path.join(HERE, "..", "..", "dati", "osm_area.json.gz")
E0, N0, K = 2710830.0, 1094360.0, 1.0001374973449562      # config.py (the level's origin and LV95 scale)
_W2L = Transformer.from_crs("EPSG:4326", "EPSG:2056", always_xy=True)
_L2W = Transformer.from_crs("EPSG:2056", "EPSG:4326", always_xy=True)
FPS, SECONDS = 30, 8
CAR = {"primary", "secondary", "tertiary", "unclassified", "residential", "trunk", "living_street",
       "primary_link", "secondary_link", "tertiary_link"}
# the sun of both maps: 15 July 2026, 16:30 summer time (TimeOfDay.time: 0 = noon, a day = 1)
SKY = {"year": 2026, "month": 7, "day": 15, "time": (16.5 - 12.0) / 24.0, "utcOffset": 2}


def wgs_to_local(lat, lon):
    e, n = _W2L.transform(lon, lat)
    return (e - E0) / K, (n - N0) / K


def local_to_wgs(x, y):
    lon, lat = _L2W.transform(E0 + x * K, N0 + y * K)
    return lat, lon


class Roads:
    def __init__(self, path=OSM):
        els = json.load(gzip.open(path))["elements"]
        self.ways = {}
        self.at_node = {}
        for e in els:
            t = e.get("tags", {})
            if e["type"] != "way" or t.get("highway") not in CAR or not e.get("geometry"):
                continue
            pts = [wgs_to_local(g["lat"], g["lon"]) for g in e["geometry"]]
            self.ways[e["id"]] = {"name": t.get("name", ""), "nodes": e["nodes"], "pts": pts}
            for n in (e["nodes"][0], e["nodes"][-1]):
                self.at_node.setdefault(n, []).append(e["id"])

    def snap(self, x, y, names=None):
        best = None
        for wid, w in self.ways.items():
            if names and not any(s in w["name"] for s in names):
                continue
            for i, ((ax, ay), (bx, by)) in enumerate(zip(w["pts"], w["pts"][1:])):
                dx, dy = bx - ax, by - ay
                L2 = dx * dx + dy * dy or 1e-9
                t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / L2))
                d = math.hypot(ax + t * dx - x, ay + t * dy - y)
                if best is None or d < best[0]:
                    best = (d, wid, i, t)
        return best

    def walk(self, wid, i, t, forward, length, step=1.0):
        """Points every `step` m along the road from segment i (fraction t) of way wid, `length` m, going forward
        (with the way's node order) or back; at a way's end it goes on along the connected way that turns least."""
        w = self.ways[wid]
        pts = list(w["pts"]) if forward else list(reversed(w["pts"]))
        nodes = list(w["nodes"]) if forward else list(reversed(w["nodes"]))
        if not forward:
            i, t = len(pts) - 2 - i, 1.0 - t
        (ax, ay), (bx, by) = pts[i], pts[i + 1]
        cur = (ax + t * (bx - ax), ay + t * (by - ay))
        line = [cur] + pts[i + 1:]
        end_node, used = nodes[-1], {wid}
        out, need = [cur], length
        while True:
            for p in line[1:]:
                seg = math.hypot(p[0] - cur[0], p[1] - cur[1])
                while seg > 0 and need > 0:
                    adv = min(step, seg)
                    f = adv / seg
                    cur = (cur[0] + (p[0] - cur[0]) * f, cur[1] + (p[1] - cur[1]) * f)
                    seg -= adv
                    need -= adv
                    out.append(cur)
                if need <= 0:
                    return out
            # next way at end_node: the one that turns least
            hd = math.atan2(line[-1][0] - line[-2][0], line[-1][1] - line[-2][1])
            best = None
            for ow in self.at_node.get(end_node, []):
                if ow in used:
                    continue
                o = self.ways[ow]
                fwd = o["nodes"][0] == end_node
                op = o["pts"] if fwd else list(reversed(o["pts"]))
                h2 = math.atan2(op[1][0] - op[0][0], op[1][1] - op[0][1])
                turn = abs((h2 - hd + math.pi) % (2 * math.pi) - math.pi)
                if best is None or turn < best[0]:
                    best = (turn, ow, fwd, op)
            if best is None:
                return out
            _, ow, fwd, op = best
            used.add(ow)
            line = op
            nodes = self.ways[ow]["nodes"] if fwd else list(reversed(self.ways[ow]["nodes"]))
            end_node = nodes[-1]


def is_wgs(p):
    return 40.0 < p[0] < 50.0 and 5.0 < p[1] < 12.0


def pt(x, y, agl):
    lat, lon = local_to_wgs(x, y)
    return [round(lat, 8), round(lon, 8), round(x, 2), round(y, 2), agl]


def drive(R, name, title, start, toward, names=None, kmh=50.0, eye=1.3, lane=1.7, ahead=28.0, fov=65.0):
    """start, toward: (x, y) of the level or (lat, lon) if a float < 90 comes first."""
    if is_wgs(start):
        start = wgs_to_local(*start)
    if is_wgs(toward):
        toward = wgs_to_local(*toward)
    d, wid, i, t = R.snap(start[0], start[1], names)
    speed = kmh / 3.6
    length = speed * SECONDS
    cands = []
    for fwd in (True, False):
        p = R.walk(wid, i, t, fwd, 25.0)
        cands.append((math.hypot(p[-1][0] - toward[0], p[-1][1] - toward[1]), fwd))
    fwd = min(cands)[1]
    path = R.walk(wid, i, t, fwd, length + ahead + 5.0, step=0.25)
    cum = [0.0]
    for a, b in zip(path, path[1:]):
        cum.append(cum[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))

    def at(s):
        for k in range(1, len(cum)):
            if cum[k] >= s:
                f = (s - cum[k - 1]) / max(cum[k] - cum[k - 1], 1e-9)
                a, b = path[k - 1], path[k]
                return (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)
        return path[-1]

    def heading(s):
        a, b = at(max(0.0, s - 3.0)), at(s + 3.0)
        return math.atan2(b[0] - a[0], b[1] - a[1])

    cams, looks = [], []
    n = FPS * SECONDS
    for f in range(n):
        s = speed * f / FPS
        x, y = at(s)
        h = heading(s)
        x, y = x + lane * math.cos(h), y - lane * math.sin(h)     # right lane (right of the heading)
        lx, ly = at(s + ahead)
        h2 = heading(s + ahead)
        lx, ly = lx + lane * math.cos(h2), ly - lane * math.sin(h2)
        cams.append(pt(x, y, eye))
        looks.append(pt(lx, ly, eye * 0.6))
    mid = cams[n // 2]
    names_on = sorted({R.ways[w]["name"] for w in [wid]})
    print("%-22s drive %4.0f m from %s (snap %.1f m, %s) -> %s" % (name, length, tuple(round(v) for v in path[0]),
                                                                   d, names_on, tuple(round(v) for v in at(length))))
    return {"name": name, "title": title, "kind": "drive", "fov": fov, "frames": n, "smooth": 15,
            "tele": mid[:4], "cam": cams, "look": looks}


def orbit(name, title, target, dist, az0, az1, el, fov=55.0):
    if is_wgs(target):
        target = wgs_to_local(*target)
    tx, ty = target
    n = FPS * SECONDS
    cams, looks = [], []
    for f in range(n):
        a = math.radians(az0 + (az1 - az0) * f / (n - 1))
        e = math.radians(el)
        cx, cy = tx + dist * math.cos(e) * math.sin(a), ty + dist * math.cos(e) * math.cos(a)
        # height above the TARGET's ground (rel = 'target'), the camera's own ground is not used
        cams.append(pt(cx, cy, round(dist * math.sin(e), 1)))
        looks.append(pt(tx, ty, 0.0))
    print("%-22s orbit %4.0f m around %s az %d->%d el %d" % (name, dist, (round(tx), round(ty)), az0, az1, el))
    return {"name": name, "title": title, "kind": "orbit", "fov": fov, "frames": n, "rel": "target",
            "tele": pt(tx, ty, 0)[:4], "cam": cams, "look": looks}


def main(out):
    R = Roads()
    shots = [
        drive(R, "magliaso_cantonale", "Magliaso, Via Cantonale (fuel stations, McDonald's strip)",
              (1720.0, -640.0), (1450.0, -1000.0), names=["Cantonale"]),
        drive(R, "magliaso_da_renato", "Magliaso, Via Cantonale at Da Renato and the Magliasina bridges",
              (940.0, -995.0), (780.0, -1060.0), names=["Cantonale"]),
        drive(R, "tornanti_pura", "The hairpins from Magliaso up to Pura",
              (679.0, -1028.0), (600.0, -900.0), names=["Cantonale"], kmh=40.0),
        drive(R, "salita_bosco", "The climb to Pura through the wood",
              (560.0, -985.0), (300.0, -950.0), names=["Cantonale"], kmh=40.0),
        drive(R, "pura_paese", "Pura, the Cantonale through the village",
              (66.0, -780.0), (30.0, -660.0), names=["Cantonale"], kmh=40.0),
        drive(R, "ponte_tresa_lago", "Ponte Tresa, the lakefront to the customs",
              (-560.0, -2420.0), (-662.0, -2560.0), names=["Lugano", "Lungolago"], kmh=40.0),
        drive(R, "caslano_piazza", "Caslano, Via Chiesa down to Piazza Lago",
              (1100.0, -2226.0), (1170.0, -2418.0), kmh=30.0),
        drive(R, "agno_centro", "Agno, Contrada Nuova by the FLP station",
              (2330.0, 630.0), (2450.0, 760.0), kmh=40.0),
        drive(R, "novaggio", "Novaggio, the village centre",
              (-1045.0, 1985.0), (-1150.0, 2100.0), kmh=40.0),
        drive(R, "passo_arosio", "The forest pass above Gravesano towards Arosio",
              (46.04242, 8.91074), (46.04256, 8.91093), kmh=40.0),
        orbit("drone_magliaso", "Magliaso and Lake Lugano from a drone", (45.9807, 8.8850), 520.0, 200.0, 214.0, 24.0, 50.0),
        orbit("drone_ponte_tresa", "Ponte Tresa from a drone", (45.9678, 8.8570), 420.0, 60.0, 74.0, 28.0, 50.0),
        orbit("alto_malcantone", "The whole Malcantone from high above (where Earth wins: the world goes on)",
              (45.995, 8.870), 3200.0, 140.0, 147.0, 17.0, 55.0),
    ]
    plan = {"made": "make_plan.py", "fps": FPS, "sky": SKY, "shots": shots}
    with open(out, "w") as f:
        json.dump(plan, f, separators=(",", ":"))
    print(out, len(shots), "shots", sum(s["frames"] for s in shots), "frames")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "plan.json"))
