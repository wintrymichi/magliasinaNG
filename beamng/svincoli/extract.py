"""The motorways, their ramps and the roads round them out of the OpenStreetMap extracts of all Ticino, for the signs of the
motorway entrances (beamng/pipeline/entrance_signs.py): beamng/dati/svincoli_ticino.json.gz, in the Overpass JSON form that
osm.py reads. A finished zone has no OpenStreetMap data with it (swap_buildings.py), and Overpass is closed to the cloud.

    python extract.py OUT.json.gz A.osm.pbf [B.osm.pbf]       (needs pyosmium; run by .github/workflows/svincoli.yml)
(c) OpenStreetMap contributors, ODbL 1.0.
"""
import gzip, json, math, sys, time
import osmium

DRIVE = {"motorway", "motorway_link", "trunk", "trunk_link", "primary", "primary_link", "secondary", "secondary_link", "tertiary",
         "tertiary_link", "unclassified", "residential", "living_street", "service", "road"}
MOTOR = {"motorway", "motorway_link", "trunk", "trunk_link"}
NEAR = 900.0          # m round the end of a ramp: the other roads that are kept
KEEP = ("highway", "name", "ref", "int_ref", "oneway", "lanes", "maxspeed", "tunnel", "bridge", "layer", "junction", "motorroad", "access",
        "destination", "destination:ref", "destination:ref:to", "destination:symbol", "destination:lanes", "destination:forward",
        "destination:backward", "destination:street", "turn:lanes", "motor_vehicle", "vehicle")
CELL = 0.01


def main(out, pbfs):
    ways, rels, nodes, seen = [], [], [], set()
    for pbf in pbfs:
        for o in osmium.FileProcessor(pbf).with_locations():
            if (type(o).__name__, o.id) in seen:
                continue
            t = {k.k: k.v for k in o.tags}
            if o.is_way() and t.get("highway") in DRIVE | {"rest_area", "services"}:
                g = [(n.ref, round(n.location.lat, 7), round(n.location.lon, 7)) for n in o.nodes if n.location.valid()]
                if len(g) == len(o.nodes) and len(g) > 1:
                    ways.append((o.id, t, g))
                    seen.add((type(o).__name__, o.id))
            elif o.is_relation() and t.get("type") in ("destination_sign", "restriction"):
                rels.append({"type": "relation", "id": o.id, "tags": t, "members": [{"type": m.type, "ref": m.ref, "role": m.role} for m in o.members]})
                seen.add((type(o).__name__, o.id))
            elif o.is_node() and (t.get("highway") == "motorway_junction" or t.get("information") == "guidepost" or "traffic_sign" in t
                                  or "destination" in t):
                nodes.append({"type": "node", "id": o.id, "lat": o.location.lat, "lon": o.location.lon, "tags": t})
                seen.add((type(o).__name__, o.id))
    ends = [p for _, t, g in ways if t["highway"] in MOTOR and t["highway"].endswith("_link") for p in (g[0], g[-1])]
    grid = {}
    for _, la, lo in ends:
        grid.setdefault((int(la / CELL), int(lo / CELL)), []).append((la, lo))
    kx, ky = 111320 * math.cos(math.radians(46.2)), 111180

    def near(la, lo):
        a, b = int(la / CELL), int(lo / CELL)
        return any(math.hypot((lo - q[1]) * kx, (la - q[0]) * ky) < NEAR for i in (-1, 0, 1) for j in (-2, -1, 0, 1, 2)
                   for q in grid.get((a + i, b + j), ()))
    els = [{"type": "way", "id": i, "tags": {k: v for k, v in t.items() if k in KEEP}, "nodes": [p[0] for p in g],
            "geometry": [{"lat": p[1], "lon": p[2]} for p in g]}
           for i, t, g in ways if t["highway"] in ("motorway", "motorway_link", "trunk", "trunk_link", "rest_area", "services")
           or any(near(p[1], p[2]) for p in g)]
    have = {("w", e["id"]) for e in els}
    # the turns that are not allowed, and the signs mapped, at the roads that are kept
    rels = [r for r in rels if any((m["type"], m["ref"]) in have for m in r["members"])]
    els += [n for n in nodes if near(n["lat"], n["lon"]) or n["tags"].get("highway") == "motorway_junction"] + rels
    els.sort(key=lambda e: (e["type"], e["id"]))
    d = {"source": "(c) OpenStreetMap contributors, ODbL 1.0; Geofabrik extracts " + time.strftime("%Y-%m-%d"), "elements": els}
    with open(out, "wb") as f, gzip.GzipFile(fileobj=f, mode="wb", mtime=0) as z:
        z.write(json.dumps(d, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))
    print(len(els), "elements,", len(rels), "relations")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
