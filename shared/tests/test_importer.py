"""A zone as BeamNG's World Editor opens and saves it: main/, forest/ and theTerrain.ter."""
import json
import os
import struct

import numpy as np
import pytest

from shared import apply, edits, importer
from shared.level import Level

I3 = [1, 0, 0, 0, 1, 0, 0, 0, 1]
NORTH = [0, 1, 0, -1, 0, 0, 0, 0, 1]                    # rows = the object's axes: its x looks north


def zone(root, H, L, things, forest):
    d = os.path.join(root, "levels", "za")
    os.makedirs(os.path.join(d, "main", "MissionGroup", "props", "street_lights")), os.makedirs(os.path.join(d, "forest"))
    n = H.shape[0]
    things = [{"class": "TerrainBlock", "position": [-22.0, 8.0, 200.0], "maxHeight": 1000.0, "terrainFile": "/levels/za/theTerrain.ter"}] + things
    with open(os.path.join(d, "main", "MissionGroup", "props", "street_lights", "items.level.json"), "w") as f:
        f.writelines(json.dumps(o) + "\n" for o in things)
    with open(os.path.join(d, "forest", "a.forest4.json"), "w") as f:
        f.writelines(json.dumps(o) + "\n" for o in forest)
    json.dump({"size": n, "materials": ["Asphalt", "Grass"]}, open(os.path.join(d, "theTerrain.terrain.json"), "w"))
    with open(os.path.join(d, "theTerrain.ter"), "wb") as f:
        f.write(struct.pack("<BI", 9, n) + H.astype("<u2").tobytes() + L.astype("u1").tobytes())
    return root


def light(x, y, z, pid):
    return {"class": "SpotLight", "position": [x, y, z], "persistentId": pid, "rotationMatrix": I3, "range": 40.0}


def lamp(x, y, z, R=NORTH):
    return {"type": "prop_italy_light_single", "pos": [x, y, z], "rotationMatrix": R, "scale": 1}


@pytest.fixture
def two(tmp_path):
    H, L = np.full((128, 128), 6000), np.ones((128, 128))            # 8 samples wider than the core on the west and south
    house = {"class": "TSStatic", "shapeName": "/levels/za/art/shapes/buildings/bld_+01_+01.cdae", "position": [14.0, 44.0, 0.0],
             "persistentId": "h"}
    a = zone(str(tmp_path / "a"), H, L, [light(30.0, 51.2, 308.4, "p1"), house], [lamp(30.0, 50.0, 300.0), lamp(60.0, 60.0, 300.0)])
    H2, L2 = H.copy(), L.copy()
    H2[20:24, 30:34] += 10
    L2[20, 30] = 0
    H2[100:, :4] += 500                                              # outside the zone's core: another zone's ground
    b = zone(str(tmp_path / "b"), H2, L2, [dict(light(33.0, 51.2, 308.4, "p1"), range=50.0), dict(house, position=[15.0, 44.0, 0.0])],
             [lamp(33.0, 50.0, 300.0), lamp(60.0, 60.0, 300.0)])
    return a, b


def test_what_the_editor_changed(two, grid):
    a, b = (importer.open_level(d, grid) for d in two)
    es, notes = importer.compare(a, b, "michi", "v1")
    assert [e["type"] for e in es] == ["object", "terrain"] and "1 pieces made by the pipeline" in notes[0]
    e, g = es
    assert e["target"] == "i:prop_italy_light_single@3000,5000" and e["after"]["p"] == [33.0, 50.0, 300.0]
    assert np.allclose(e["before"]["q"], [0, 0, 0.5 ** 0.5, 0.5 ** 0.5])
    assert e["linked"][0]["target"] == "i:props/street_lights/SpotLight@3000,5120" and e["linked"][0]["after"]["fields"]["range"] == 50.0
    s = edits.samples(g, grid)
    x0, y0 = 30 - 8, 20 - 8
    assert s["height"].shape[1] == 16 and s["height"][:2, 0].tolist() == [x0, y0]
    h = 6000 / 65535 * 1000 + 200                                    # the zone's own height scale into the plan's steps
    assert s["height"][2, 0] == round((h - 150) / 3500 * 65535)
    assert s["height"][3, 0] == round((h + 10 / 65535 * 1000 - 150) / 3500 * 65535)
    assert s["layer"][:, 0].tolist() == [x0, y0, 0, 1]


def test_the_same_edit_fits_the_streaming_level(two, grid, root, level):
    es, _ = importer.compare(*(importer.open_level(d, grid) for d in two), "michi", "v1")
    assert apply.plan(level, es).status[es[0]["id"]] == "conflict"   # this level has no lamp there: said, not guessed


def test_folders_that_do_not_go_together(two, grid, root, tmp_path):
    with pytest.raises(ValueError, match="same kind"):
        importer.compare(Level(root, grid), importer.open_level(two[0], grid), "michi", "v1")
    with pytest.raises(ValueError, match="no Ticino level"):
        importer.open_level(str(tmp_path / "a" / "levels" / "za" / "forest"), grid)
