"""The squares of Ticino and what stands on and round them, from an OpenStreetMap extract (piazze_dati.yml runs it on GitHub).

    python piazze_osm.py EXTRACT.osm.pbf OUT.json.gz

A square is an area with place=square, a pedestrian or footway area, or an area or a marketplace whose name starts with a word of
WORDS (Piazza, Sagrato ...). Out: {"areas": [...], "points": [...], "ways": [...], "buildings": [...]}, level metres (config.E0, N0),
points, ways and buildings only within NEAR m of an area or of a street named after a square. Data: (c) OpenStreetMap contributors, ODbL.
"""
import gzip, json, os, re, sys
import numpy as np
import osmium
import shapely
import shapely.wkb
from shapely.strtree import STRtree
from shapely.geometry import LineString, Point

os.environ.setdefault("MAGLIASO_ROOT", "/tmp/bm")
os.environ.setdefault("MAGLIASO_BEAMNG_USER", "/tmp/bm/beamng_user")
os.makedirs("/tmp/bm", exist_ok=True)
import config  # noqa: E402

BOX = (8.37, 45.81, 9.17, 46.64)
WORDS = re.compile(r"^(piazz|sagrato|largo |piaza)", re.I)
NEAR = 45.0
KEEP = ("name", "highway", "area", "place", "amenity", "surface", "building", "natural", "historic", "man_made", "parking", "shop", "tourism",
        "barrier", "religion", "service", "leisure", "landuse", "access", "motor_vehicle", "width", "lanes", "tunnel", "layer", "covered",
        "building:levels", "wikidata", "wikimedia_commons", "genus", "species", "leaf_type", "backrest", "outdoor_seating", "railway")
POINTS = {"amenity": {"fountain", "drinking_water", "bench", "cafe", "restaurant", "bar", "pub", "ice_cream", "bicycle_parking", "post_box", "townhall", "marketplace"},
          "natural": {"tree"}, "historic": None, "highway": {"street_lamp", "bus_stop", "crossing"}, "barrier": None, "leisure": {"playground"},
          "man_made": {"flagpole", "water_well"}, "tourism": {"artwork", "information"}, "shop": None}


def tags(o):
    return {t.k: t.v for t in o.tags if t.k in KEEP}


def inside(lon, lat):
    return BOX[0] < lon < BOX[2] and BOX[1] < lat < BOX[3]


def xy(lon, lat):
    x, y = config.wgs_to_local(lat, lon)
    return round(float(x), 2), round(float(y), 2)


class Read(osmium.SimpleHandler):
    def __init__(self):
        super().__init__()
        self.areas, self.points, self.ways, self.buildings = [], [], [], []
        self.wkb = osmium.geom.WKBFactory()

    def node(self, n):
        if len(n.tags) and inside(n.location.lon, n.location.lat):
            t = tags(n)
            if any(k in t and (v is None or t[k] in v) for k, v in POINTS.items()):
                self.points.append((xy(n.location.lon, n.location.lat), t))

    def way(self, w):
        t = tags(w)
        if not ("highway" in t or "barrier" in t or "railway" in t):
            return
        try:
            p = [(n.lon, n.lat) for n in w.nodes]
        except osmium.InvalidLocationError:
            return
        if len(p) > 1 and inside(*p[0]):
            self.ways.append((w.id, [xy(*q) for q in p], t))

    def area(self, a):
        t = tags(a)
        square = t.get("place") == "square" or t.get("amenity") == "marketplace" or (WORDS.match(t.get("name", "")) and "building" not in t) or (
            t.get("highway") in ("pedestrian", "footway") and (t.get("area") == "yes" or not a.from_way()))
        if not square and "building" not in t and t.get("natural") != "water" and t.get("leisure") not in ("park", "garden") \
                and t.get("landuse") not in ("grass", "flowerbed") and t.get("amenity") not in ("fountain", "parking"):
            return
        try:
            g = shapely.wkb.loads(self.wkb.create_multipolygon(a), hex=True)
        except Exception:
            return
        c = g.centroid
        if not inside(c.x, c.y):
            return
        g = shapely.transform(g, lambda p: np.array([xy(*q) for q in p]))
        self.buildings.append(((("w" if a.from_way() else "r") + str(a.orig_id())), g, t, square))


def main():
    r = Read()
    r.apply_file(sys.argv[1], locations=True, idx="flex_mem")
    sq = [(i, g, t) for i, g, t, s in r.buildings if s]
    streets = [(i, LineString(p), t) for i, p, t in r.ways if WORDS.match(t.get("name", "")) and "highway" in t]
    near = [g.buffer(NEAR) for _, g, _ in sq] + [g.buffer(NEAR) for _, g, _ in streets]
    tree = STRtree(near)

    def close(g):
        return len(tree.query(g, predicate="intersects")) > 0

    def rings(g):
        return [[list(map(list, k.coords)) for k in (q.exterior, *q.interiors)] for q in getattr(g, "geoms", [g])]

    out = {"_": "Squares of Ticino from OpenStreetMap (piazze_osm.py), level metres. (c) OpenStreetMap contributors, ODbL 1.0",
           "areas": [{"id": i, "g": rings(g), "t": t} for i, g, t in sq],
           "buildings": [{"id": i, "g": rings(g), "t": t} for i, g, t, s in r.buildings if not s and close(g)],
           "points": [{"p": p, "t": t} for p, t in r.points if close(Point(p))],
           "ways": [{"id": i, "p": p, "t": t} for i, p, t in r.ways if close(LineString(p))]}
    with gzip.GzipFile(sys.argv[2], "wb", mtime=0) as f:
        f.write(json.dumps(out, separators=(",", ":"), ensure_ascii=False).encode())
    print({k: len(v) for k, v in out.items() if k != "_"}, os.path.getsize(sys.argv[2]))


if __name__ == "__main__":
    main()
