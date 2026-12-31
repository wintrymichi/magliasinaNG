"""Extract swissBUILDINGS3D 3.0 (LOD2 TIN walls/roofs/floors) into the local frame.

Output work/buildings.pkl: list of dicts
  uuid, egid, kind (OBJEKTART), name, walls/roofs/floors: (n,3,3) float arrays (local x,y,z),
  bbox, footprint centroid.
Only buildings whose bounding box meets the playable area (area.py) + MARGIN are kept.
The FileGDB is read with osgeo.ogr where the GDAL bindings are installed, otherwise with the
GDAL library bundled with pyogrio (ogr_tin.py).
"""
import glob, os, pickle
import numpy as np
import shapely
from config import DATA, WORK, lv95_to_local
import area

MARGIN = 100.0
FIELDS = ["UUID", "EGID", "OBJEKTART", "NAME_KOMPLETT"]


def tin_triangles(geom):
    tris = []
    for i in range(geom.GetGeometryCount()):
        t = geom.GetGeometryRef(i)            # Triangle
        ring = t.GetGeometryRef(0)
        pts = ring.GetPoints()
        if len(pts) >= 3:
            tris.append(pts[:3])
    return tris


def features(g, lname):
    """(fields, triangles (n, 3, 3) LV95) of a layer of a swissBUILDINGS3D FileGDB."""
    try:
        from osgeo import ogr
    except ImportError:
        from ogr_tin import read_tin_layer
        yield from read_tin_layer(g, lname, FIELDS)
        return
    ogr.UseExceptions()
    ds = ogr.Open(g)
    for f in ds.GetLayerByName(lname):
        geom = f.GetGeometryRef()
        if geom is not None:
            yield {k: f.GetField(k) for k in FIELDS}, np.array(tin_triangles(geom), float).reshape(-1, 3, 3)


JOIN = 0.5                    # of the smaller plan: a roof over this much of a house without a roof is its roof


def _plan(tris):
    p = shapely.polygons(tris[..., :2])
    return shapely.union_all(shapely.make_valid(shapely.set_precision(p[shapely.area(p) > 1e-4], 0.001))).buffer(0)


def join_layers(blds):
    """The records of buildings with every roof at its house, for the scene of the street photos (street_scene.py): in
    swissBUILDINGS3D the roof of many houses (in some sheets of all) carries another UUID than the walls and floors, and read
    by UUID such a house is a record of walls and one of a roof. The level draws the two records one over the other
    (buildings_mesh.canopies knows them), so the build does not join them. A roof alone goes to the record without a roof it covers most (the
    same EGID first); one that covers none (a shelter) stays alone. The record keeps the UUID of its walls, "uuids" has all."""
    bare = [b for b in blds if len(b["walls"]) and not len(b["roofs"])]
    lone = [b for b in blds if len(b["roofs"]) and not len(b["walls"])]
    if not bare or not lone:
        return blds
    base = np.array([_plan(b["floors"]) if len(b["floors"]) else shapely.MultiPoint(b["walls"].reshape(-1, 3)[:, :2]).convex_hull
                     for b in bare], object)
    tree, gone, more = shapely.STRtree(base), set(), {}
    for r in lone:
        R = _plan(r["roofs"])
        if R.is_empty:
            continue
        best = None
        for j in tree.query(R, predicate="intersects"):
            share = R.intersection(base[j]).area / max(min(R.area, base[j].area), 1e-6)
            same = bool(r["egid"]) and r["egid"] == bare[j]["egid"]
            if share >= (0.1 if same else JOIN) and (best is None or (same, share) > best[0]):
                best = ((same, share), int(j))
        if best is not None:
            more.setdefault(best[1], []).append(r)
            gone.add(id(r))
    for j, rs in more.items():
        b = bare[j]
        b["roofs"] = np.concatenate([r["roofs"] for r in rs])
        b["floors"] = np.concatenate([b["floors"], *[r["floors"] for r in rs]])
        b["uuids"] = [b["uuid"], *[r["uuid"] for r in rs]]
        allp = np.concatenate([b["walls"], b["roofs"], b["floors"]]).reshape(-1, 3)
        b["bbox"] = [allp.min(0).tolist(), allp.max(0).tolist()]
    print("roofs under another UUID than their walls: %d of %d joined to %d of %d houses without a roof"
          % (len(gone), len(lone), len(more), len(bare)), flush=True)
    return [b for b in blds if id(b) not in gone]


def main():
    gdbs = sorted(glob.glob(os.path.join(DATA, "buildings3d", "unz", "*.gdb")))
    # v3.0.40: and the landmarks out of the area seen from it (the summit of Monte Lema, landmarks.FAR_SITES)
    import landmarks
    keep_area = shapely.union_all([area.polygon().buffer(MARGIN)] + landmarks.far_zones())
    shapely.prepare(keep_area)
    blds = {}
    nouid = 0
    for g in gdbs:
        for lname, key in (("Wall", "walls"), ("Roof", "roofs"), ("Floor", "floors")):
            for props, tris in features(g, lname):
                if len(tris) == 0:
                    continue
                x, y = lv95_to_local(tris[..., 0], tris[..., 1])
                tris = np.stack([x, y, tris[..., 2]], -1)
                if not keep_area.intersects(shapely.box(tris[..., 0].min(), tris[..., 1].min(),
                                                        tris[..., 0].max(), tris[..., 1].max())):
                    continue
                uid = props["UUID"]
                if not uid:
                    # a few features of the Lugano sheets have no UUID (zone ti_m1_7): one building per EGID, else
                    # per feature (all of them under None made one building and buildings_mesh crashed on it)
                    nouid += 1
                    uid = f"EGID-{props['EGID']}" if props["EGID"] else f"nouuid-{nouid}"
                b = blds.setdefault(uid, dict(uuid=uid, egid=props["EGID"], kind=props["OBJEKTART"],
                                              name=props["NAME_KOMPLETT"], walls=[], roofs=[], floors=[],
                                              sheet=os.path.basename(g)))
                b[key].append(tris)
        print(g, len(blds), flush=True)
    out = []
    for b in blds.values():
        for k in ("walls", "roofs", "floors"):
            b[k] = np.concatenate(b[k], 0) if b[k] else np.zeros((0, 3, 3))
        allp = np.concatenate([b["walls"], b["roofs"], b["floors"]], 0).reshape(-1, 3)
        b["bbox"] = [allp.min(0).tolist(), allp.max(0).tolist()]
        out.append(b)
    kinds = {}
    for b in out:
        kinds[b["kind"]] = kinds.get(b["kind"], 0) + 1
    print(len(out), "buildings in the area;", kinds, "features without UUID:", nouid)
    pickle.dump(out, open(os.path.join(WORK, "buildings.pkl"), "wb"))


if __name__ == "__main__":
    main()
