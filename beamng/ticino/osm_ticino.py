"""The traffic signals, street lamps and driven roads of OpenStreetMap in Ticino (osm_look.yml runs it and prints the result):
    python osm_ticino.py <switzerland.osm.pbf>        prints the file, packed, between two marks
    python osm_ticino.py --read <log> <out.json.gz>   takes it out of the log of the run
The file: {signals: [[id, E, N, tags]], lamps: [[E, N, tags]], ways: [[id, tags, [node ids], [E, N, E, N ...]]]}, LV95, decimetres
as whole numbers in the ways and lamps, metres in the signals."""
import base64
import gzip
import json
import re
import sys

KEEP = ("highway", "lit", "oneway", "lanes", "lanes:forward", "lanes:backward", "junction", "name", "ref", "area", "turn:lanes",
        "turn:lanes:forward", "turn:lanes:backward", "maxspeed", "access", "service", "layer", "tunnel", "bridge", "motor_vehicle")
DRIVE = {"motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential", "living_street", "service", "road",
         "pedestrian", "motorway_link", "trunk_link", "primary_link", "secondary_link", "tertiary_link"}
BEGIN, END = "#### osm_ticino begin", "#### osm_ticino end"
EDGE = 300.0                                 # m round the canton


def canton(path):
    import osmium
    import shapely
    import shapely.wkb
    fab = osmium.geom.WKBFactory()
    for o in osmium.FileProcessor(path).with_areas(osmium.filter.KeyFilter("admin_level")).with_filter(
            osmium.filter.KeyFilter("admin_level")):
        if o.is_area() and o.tags.get("ISO3166-2") == "CH-TI":
            return shapely.wkb.loads(fab.create_multipolygon(o), hex=True)
    return None


def main(path):
    import osmium
    import pyproj
    import shapely
    to = pyproj.Transformer.from_crs(4326, 2056, always_xy=True).transform
    ti = canton(path)
    print("canton:", ti is not None, flush=True)
    if ti is None:
        ti = shapely.box(8.36, 45.80, 9.18, 46.65)
    ti = shapely.transform(ti, lambda c: __import__("numpy").column_stack(to(c[:, 0], c[:, 1]))).buffer(EDGE).simplify(50.0)
    shapely.prepare(ti)
    signals, lamps, ways = [], [], []
    for o in osmium.FileProcessor(path).with_locations().with_filter(osmium.filter.KeyFilter("highway")):
        t = o.tags
        if o.is_node():
            h = t["highway"]
            lit = h == "crossing" and (t.get("crossing") == "traffic_signals" or t.get("crossing:signals") == "yes")
            if h not in ("traffic_signals", "street_lamp") and not lit:
                continue
            e, n = to(o.lon, o.lat)
            if not shapely.contains_xy(ti, e, n):
                continue
            if h == "street_lamp":
                lamps.append([round(e * 10), round(n * 10), {k: v for k, v in dict(t).items() if k != "highway"}])
            else:
                signals.append([o.id, round(e, 2), round(n, 2), dict(t)])
        elif o.is_way() and t["highway"] in DRIVE:
            nn = [(q.ref, *to(q.lon, q.lat)) for q in o.nodes if q.location.valid()]
            if len(nn) < 2 or not shapely.contains_xy(ti, nn[0][1], nn[0][2]) and not shapely.contains_xy(ti, nn[-1][1], nn[-1][2]):
                continue
            ways.append([o.id, {k: t[k] for k in KEEP if k in t}, [q[0] for q in nn], [round(v * 10) for q in nn for v in q[1:]]])
    print("signals", len(signals), "lamps", len(lamps), "ways", len(ways), "lit",
          sum(1 for w in ways if w[1].get("lit") == "yes"), flush=True)
    raw = json.dumps({"signals": signals, "lamps": lamps, "ways": ways}, separators=(",", ":")).encode()
    b = base64.b64encode(gzip.compress(raw, 9)).decode()
    print(BEGIN, len(b))
    for i in range(0, len(b), 4000):
        print(b[i:i + 4000])
    print(END, flush=True)


def read(log, out):
    rows, on, size = [], False, 0
    with open(log, encoding="utf-8") as f:
        lines = f.readlines()
    for line in lines:
        line = re.sub(r"^\ufeff?\S+Z ", "", line.rstrip("\n"))
        if line.startswith(BEGIN):
            on, size = True, int(line.split()[-1])
        elif line.startswith(END):
            break
        elif on:
            rows.append(line.strip())
    b = "".join(rows)
    if not b or len(b) != size:
        raise SystemExit(f"{len(b)} of {size} characters")
    with open(out, "wb") as f:
        f.write(base64.b64decode(b))


if __name__ == "__main__":
    if sys.argv[1] == "--read":
        read(sys.argv[2], sys.argv[3])
    else:
        main(sys.argv[1])
