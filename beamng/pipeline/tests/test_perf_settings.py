"""perf_settings on a level of a few triangles: every part changes its case and leaves the case beside it alone.

    python -m pytest tests/test_perf_settings.py
"""
import json
import os
import struct
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("MAGLIASO_ROOT", HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import cdae  # noqa: E402
import perf_settings as ps  # noqa: E402

N, SQ = 64, 10.0                    # terrain: 630 m square from (0, 0), all at height 0 but one vertex


def quad(x, y, z, a=20.0):
    P = np.array([[x - a, y - a, z], [x + a, y - a, z], [x + a, y + a, z], [x - a, y + a, z]], float)
    return dict(positions=P, tris=np.array([[0, 1, 2], [0, 2, 3]]), tri_materials=np.array([0, 0]),
                normals=np.tile([0.0, 0, 1], (4, 1)), uvs=np.zeros((4, 2)),
                colors=np.full((4, 4), 255, np.uint8))


def several(quads):
    d = {k: np.concatenate([q[k] for q in quads]) for k in quads[0] if k != "tris"}
    d["tris"] = np.concatenate([q["tris"] + 4 * i for i, q in enumerate(quads)])
    return d


def shape(lv, rel, d, mats):
    p = os.path.join(lv, "art", "shapes", rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "wb") as f:
        f.write(cdae.encode_details([(10, d)], mats))
    return {"class": "TSStatic", "shapeName": f"/levels/{ps.LEVEL_NAME}/art/shapes/{rel}", "position": [0, 0, 0],
            "collisionType": "Visible Mesh Final"}


def rows(path, objs=None):
    if objs is None:
        return [json.loads(l) for l in open(path)]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write("".join(json.dumps(o) + "\n" for o in objs))


def level(tmp):
    lv = os.path.join(str(tmp), "levels", ps.LEVEL_NAME)
    g = os.path.join(lv, "main", "MissionGroup")
    ter = np.zeros((N, N), "<u2")
    ter[20, 20] = 30000                                            # a bank of 300 m beside the bridge (200, 200)
    os.makedirs(lv)
    with open(os.path.join(lv, "theTerrain.ter"), "wb") as f:
        f.write(struct.pack("<BI", 9, N) + ter.tobytes())
    far = [quad(-300, 300, 0), quad(-3000, 300, 50), quad(-3000, 900, 900), quad(300, 5000, 2000)]
    statics = [shape(lv, "backdrop/backdrop.cdae", several(far), ["mp_backdrop"]),       # near, low, high, high in the north
               shape(lv, "roads/bridge.cdae", quad(155, 155, 5), ["road"]),
               shape(lv, "roads/under.cdae", several([quad(455, 155, 5), quad(455, 155, 12)]), ["road"])]
    with open(os.path.join(lv, "art", "shapes", "backdrop", "main.materials.json"), "w") as f:
        json.dump({"mp_backdrop": {"name": "mp_backdrop", "class": "Material", "Stages": [{"vertColor": True}]}}, f)
    rows(f"{g}/statics/items.level.json", statics + [{"class": "TerrainBlock", "position": [0, 0, 0], "squareSize": SQ,
                                                     "maxHeight": 655.35}])
    lamp = lambda x, y: {"class": "TSStatic", "shapeName": "/levels/italy/x/italy_light_single.dae", "position": [x, y, 0]}
    light = lambda x, y: {"class": "SpotLight", "nightLight": "1", "position": [x, y, 8.4], "__parent": "street_lights"}
    rows(f"{g}/street_lights/items.level.json",
         [lamp(10, 10), light(11.2, 10), lamp(50, 50), light(56, 50), light(100, 400), lamp(80, 80), light(81.2, 80),
          lamp(80, 80.9), light(81.2, 80.9), {"class": "SpotLight", "name": "radar", "position": [1, 1, 1]}])
    road = lambda n, *P: {"class": "DecalRoad", "name": n, "nodes": [list(map(float, p)) + [4.0] for p in P]}
    rows(f"{g}/AIRoads/items.level.json",
         [road("a", (140, 155, 5), (170, 155, 5)), road("b", (455, 155, 5), (470, 155, 5)), road("z", (300, 300, 0), (300, 300, 0)),
          road("c", (300, 300, 0), (320, 300, 0)), road("d", (300, 300, 0), (300, 350, 0)), road("air", (30, 600, 9), (40, 600, 9))])
    spot = lambda n, x: {"name": n, "pos": [x, 0, 0], "rot": [0, 0, 0, 1], "scl": [2.5, 5.0, 3]}
    with open(f"{lv}/city.sites.json", "w") as f:
        json.dump({"parkingSpots": [spot("parking_1_0", 0), spot("parking_1_1", 2.5), spot("parking_2_2", 1.2),
                                    spot("parking_2_3", 20)]}, f, indent=1)
    os.makedirs(f"{lv}/art/terrains")
    for k in ("grass", "natural"):
        open(f"{lv}/art/terrains/t_base_{k}_b.png", "wb").close()
    with open(f"{lv}/art/terrains/main.materials.json", "w") as f:
        json.dump({"t": {"class": "TerrainMaterial", "baseColorBaseTex": "/x/t_base_natural_b.png"}}, f)
    return lv, g


def soup(d):
    A = [cdae.mesh_arrays(m) for m in d["meshes"] if m["type"] == 0]
    return sorted(map(tuple, np.concatenate([a["verts"][a["indices"]].reshape(-1, 9) for a in A]).tolist()))


def test_settings_step(tmp_path):
    lv, g = level(tmp_path)
    S = os.path.join(lv, "art", "shapes")
    old = cdae.read(f"{S}/backdrop/backdrop.cdae")
    st = ps.settings_step(str(tmp_path))
    # backdrop: only the low far quad stops casting (a high one casts in the north too), no triangle moves
    new = cdae.read(f"{S}/backdrop/backdrop.cdae")
    assert (st["backdrop"]["triangles"], st["backdrop"]["no_shadow"]) == (8, 2)
    assert soup(new) == soup(old) and [m["name"] for m in new["materials"]] == ["mp_backdrop", "mp_backdrop_far"]
    a = cdae.mesh_arrays(new["meshes"][0])
    s, c, f = a["primitives"][1]
    y = a["verts"][a["indices"][s:s + c]]
    assert f & cdae.PRIM_MATERIAL_MASK == 1 and set(y[:, 2]) == {50.0}
    M = json.load(open(f"{S}/backdrop/main.materials.json"))
    assert M["mp_backdrop_far"]["castShadows"] is False and "castShadows" not in M["mp_backdrop"]
    # lamps: one back on its lamp, one without a lamp gone, one of the twins gone with its light, the radar left
    o = rows(f"{g}/street_lights/items.level.json")
    assert [x["position"] for x in o if x.get("nightLight")] == [[11.2, 10, 8.4], [51.2, 50.0, 8.38], [81.2, 80, 8.4]]
    assert sum("shapeName" in x for x in o) == 3 and o[-1]["name"] == "radar"
    # AI roads
    o = {x["name"]: x for x in rows(f"{g}/AIRoads/items.level.json")}
    assert list(o) == ["a", "b", "c", "d", "air"]
    assert [k for k, x in o.items() if x.get("overObjects")] == ["a"]
    assert set(st["ai_roads"]["over_objects_not"]) == {"b", "air"}
    # parking spots and files
    assert [s["name"][8:] for s in json.load(open(f"{lv}/city.sites.json"))["parkingSpots"]] == ["1_0", "1_1", "2_3"]
    assert st["files"]["removed"] == ["t_base_grass_b.png"] and os.path.exists(f"{lv}/art/terrains/t_base_natural_b.png")
    # a second run does nothing
    before = {p: os.stat(p).st_mtime_ns for p in (f"{S}/backdrop/backdrop.cdae", f"{lv}/city.sites.json")}
    assert ps.settings_step(str(tmp_path)) == {"skipped": "already run"}
    assert before == {p: os.stat(p).st_mtime_ns for p in before}


def test_nothing_to_do(tmp_path):
    os.makedirs(os.path.join(str(tmp_path), "main"))
    assert "skipped" in ps.settings_step(str(tmp_path))
    assert not os.path.exists(os.path.join(str(tmp_path), ps.MARK))
