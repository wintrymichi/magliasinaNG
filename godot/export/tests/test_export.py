"""The exporter on a made-up level of one tile (testcube.level): no map to download, a second or two."""
import json
import math
import os
import sys

import numpy as np
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..")]
import axes  # noqa: E402
import draft_zone  # noqa: E402
import export_zone  # noqa: E402
import materials  # noqa: E402
import tdm  # noqa: E402
import testcube  # noqa: E402
import zone_list  # noqa: E402


@pytest.fixture(scope="module")
def cube(tmp_path_factory):
    d = tmp_path_factory.mktemp("cube")
    man, _, _ = testcube.main(str(d))
    return str(d), man


def read(folder, name):
    with open(os.path.join(folder, "pkg", name), "rb") as f:
        b = f.read()
    return json.loads(b) if name.endswith(".json") else b


def outward(s):
    """Per triangle, the normal its clockwise order gives, against its vertices' normals."""
    P, T = s["pos"].astype(float), s["index"].reshape(-1, 3)
    n = np.cross(P[T[:, 2]] - P[T[:, 0]], P[T[:, 1]] - P[T[:, 0]])
    return (n * s["normal"][T].sum(1)).sum(1)


def test_box_stands_where_beamng_has_it(cube):
    """Every corner of both boxes, from the package's quaternion and place, against the plain matrix in BeamNG's axes."""
    folder, _ = cube
    tile = read(folder, "tiles/0_0.json")
    s = tdm.decode(read(folder, "mesh/t.test.box.tdm"))["lods"][0]["surfaces"][0]
    corners, _, _, _ = testcube.box()
    for o, place, R in zip(tile["objects"], testcube.PLACES, (np.eye(3), testcube.rotation())):
        want = axes.vec(corners @ R.T + place)
        got = s["pos"] @ axes.quat_mat(o.get("q", [0, 0, 0, 1])).T + o["p"]
        assert max(np.linalg.norm(got - w, axis=1).min() for w in want) < 1e-3
    assert (outward(s) > 0).all()


def test_texture_is_upright(cube):
    """The top edge of the south face has v = 0, and its east end the larger u."""
    s = tdm.decode(read(cube[0], "mesh/t.test.box.tdm"))["lods"][0]["surfaces"][0]
    south = s["normal"][:, 2] > 0.9
    P, UV = s["pos"][south], s["uv"][south]
    assert np.allclose(UV[P[:, 1] > 0, 1], 0) and np.allclose(UV[P[:, 1] < 0, 1], 1)
    assert UV[P[:, 0] > 0, 0].min() > UV[P[:, 0] < 0, 0].max()


def test_second_run_changes_nothing(cube):
    folder, _ = cube
    src = os.path.join(folder, "src")
    _, changed, made = export_zone.run([src], "testcube", [(0, 0)], os.path.join(folder, "pkg"), 1, os.path.join(src, "asset_map.json"),
                                         assets=os.path.join(src, "free"))
    assert (changed, made) == ([], 0)


def test_every_hash_is_the_files(cube):
    folder, man = cube
    for mid, h in man["meshes"].items():
        assert export_zone.sha(read(folder, f"mesh/{mid}.tdm")) == h
    assert export_zone.sha(read(folder, "terrain/0_0.bin")) == man["tiles"]["0_0"]["terrain"]
    assert len(read(folder, "terrain/0_0.bin")) == 257 * 257 * 2 + 256 * 256


def test_forest_angles_are_the_inverse_of_the_slice():
    import region
    for yaw, ex, ey in ((30, 0, 0), (-120, 25, 0), (75, -10, 35), (200, 40, -20)):
        R = axes.forest_matrix(yaw, ex, ey)
        assert np.allclose(R @ R.T, np.eye(3)) and np.linalg.det(R) > 0
        back = axes.forest_matrix(*region.forest_turn(R.T.reshape(-1).tolist()))
        assert np.allclose(R, back, atol=1e-6)
        assert np.allclose(axes.quat_mat(axes.mat_quat(R)), R)
        v = np.array([1.0, 2, 3])
        assert np.allclose(axes.vec(R @ v), axes.to_godot(R) @ axes.vec(v))


def test_spawn_faces_minus_its_y_row():
    import bng
    for th in (0.0, 1.0, 2.5, -2.0):
        yaw = axes.spawn_yaw(bng.rot_local_x_to(th + math.pi / 2))       # a car that drives towards th
        assert np.allclose([-math.sin(yaw), math.cos(yaw)], [math.cos(th), math.sin(th)])


def test_nothing_of_the_game_is_cleared():
    g = materials.Gate()
    g.tables["textures"] = {"*": {"licence": "CC0", "source": "x"}}
    assert g.texture("/levels/ticino/art/a.png") and not g.texture("/assets/materials/a.png") and not g.texture("/levels/italy/a.png")
    g.tables["textures"] = {}
    assert not g.texture("/levels/ticino/art/a.png")


def test_only_what_collides_by_itself_is_solid(cube):
    a, b = read(cube[0], "tiles/0_0.json")["objects"]
    assert "solid" not in a and b["solid"] and a["id"] != b["id"]


def test_two_folders_are_one_level(cube, tmp_path):
    """The level split over two folders gives the package of the whole one, hashes of the sources included."""
    import shutil
    folder, man = cube
    a, b = tmp_path / "a", tmp_path / "b"
    shutil.copytree(os.path.join(folder, "src"), a)
    for d in ("z", "tiles"):
        os.makedirs(b / "levels/ticino", exist_ok=True)
        shutil.move(a / "levels/ticino" / d, b / "levels/ticino" / d)
    got, _, _ = export_zone.run([str(a), str(b)], "testcube", [(0, 0)], str(tmp_path / "pkg"), 1, str(a / "asset_map.json"), assets=str(a / "free"))
    assert got == man


def test_free_files_take_the_place_of_the_games(cube):
    """The one tree is the free post, and the licence check knows where every file comes from."""
    sys.path[:0] = [os.path.join(HERE, "..", "..", "..", "shared", "assets")]
    import check
    folder, _ = cube
    inst, = read(folder, "tiles/0_0.json")["instances"]
    assert inst["mesh"] == "free.post" and len(inst["ids"]) == len(inst["xf"]) == 1
    assert read(folder, "materials.json")["free_post"]["albedo"] == "textures/post.png"
    assert read(folder, "origins.json")["mesh/free.post.tdm"] == "meshes/post.tdm"
    with open(os.path.join(folder, "src", "asset_map.json")) as f:
        assert check.check_package(os.path.join(folder, "pkg"), json.load(f)) == []


def test_pictures_for_godot():
    from PIL import Image
    a = np.asarray(materials.normal(Image.new("RGB", (2, 2), (128, 128, 0))))
    assert a[0, 0, 2] >= 254                    # a flat normal map without its blue channel
    b = np.asarray(materials.orm(Image.new("L", (2, 2), 90), None))
    assert b[0, 0].tolist() == [255, 90, 255]


def test_the_list_of_zones_and_a_joint_that_does_not_fit():
    def zone(t, border):
        return {"tiles": {t: {"terrain": "ground" + t}}, "col": {"c_" + t: "x"}, "meshes": {"house": "same"}, "border": border}

    mans = {"ti_0_0": zone("0_0", {"1_0": "ground1_0", "0_1": "nobody"}), "ti_1_0": zone("1_0", {"0_0": "ground0_0"})}
    assert zone_list.check(mans) == ([], 2)
    made = zone_list.listing(mans, {"ti_0_0.pck": 5, "ti_0_0.part1.pck": 2, "ti_0_0_textures.zip": 9, "ti_1_0.pck": 1, "textures_0.pck": 4})
    assert made["zones"]["ti_0_0"] == {"tiles": [0, 0, 0, 0], "bytes": 7, "files": {"ti_0_0.part1.pck": 2, "ti_0_0.pck": 5}}
    assert made["bytes"] == 12
    mans["ti_1_0"]["border"]["0_0"] = "other"
    mans["ti_1_0"]["col"]["c_0_0"] = "x"
    mans["ti_1_0"]["meshes"]["house"] = "changed"
    assert len(zone_list.check(mans)[0]) == 3


@pytest.mark.parametrize("missing", [{(1, 1)}, {(1, 0)}, {(0, 1)}, {(0, 1), (1, 1)}, {(1, 0), (1, 1)}, set()])
def test_tiles_share_their_corners_at_the_end_of_the_map(missing):
    src = export_zone.Source.__new__(export_zone.Source)
    src.stream = {"cell": 4, "block": 4}
    rng = np.random.default_rng(1)
    blocks = {(x, y): (rng.integers(0, 60000, (4, 4)), np.zeros((4, 4), "u1")) for x in (0, 1) for y in (0, 1) if (x, y) not in missing}
    src.block = lambda x, y: blocks.get((x, y))
    H = {k: src.terrain(*k)[0] for k in blocks}
    for (x, y), h in H.items():
        if (x + 1, y) in H:
            assert (h[:, 4] == H[(x + 1, y)][:, 0]).all()
        if (x, y + 1) in H:
            assert (h[4] == H[(x, y + 1)][0]).all()
    if (0, 0) in H and (1, 1) in H:
        assert H[(0, 0)][4, 4] == H[(1, 1)][0, 0]


def test_a_zone_of_a_draft_brings_its_own_materials(tmp_path):
    assert draft_zone.zips(["ti_1_0.zip", "ti_1_0_part2.zip", "ti_1_0_logs_2.zip", "ti_1_0_live.txt", "ti_1_01.zip"], "ti_1_0") == ["ti_1_0.zip", "ti_1_0_part2.zip"]
    level = tmp_path / "in"
    for rel, text in {"art/roads/main.materials.json": '{"a": {"colorMap": "/levels/ti_1_0/art/a.png"}}', "art/a.png": "x",
                      "art/terrains/main.materials.json": "{}", "art/shapes/a.cdae": "x"}.items():
        (level / rel).parent.mkdir(parents=True, exist_ok=True)
        (level / rel).write_text(text)
    assert draft_zone.overlay(str(level), "ti_1_0", str(tmp_path / "out")) == (1, 1)
    out = tmp_path / "out" / "levels" / "ticino"
    assert json.loads((out / "art/roads/main.materials.json").read_text())["a"]["colorMap"] == "/levels/ticino/art/a.png"
    assert (out / "art/a.png").exists() and not (out / "art/terrains").exists()


def test_a_forest_shape_of_our_own_goes_out_without_its_collision(tmp_path, monkeypatch):
    """A thing of the squares (piazze.py) is a .dae with a collision node: three levels to draw, nothing else; the map clears it."""
    for v in ("ROOT", "BEAMNG_USER", "DATASET"):                # the pipeline's config wants folders
        monkeypatch.setenv("MAGLIASO_" + v, str(tmp_path))
    import piazze
    import shapes
    p = str(tmp_path / "prop_piazza_bench_wood.dae")
    piazze.write_thing(p, piazze.kit(), "bench_wood")
    lods, off = shapes.convert(export_zone.read_shape(p), lambda m: (m, True))
    assert len(lods) == 3 and not np.any(off) and [bool(x["end_m"]) for x in lods] == [True] * 3
    n = [sum(len(s["index"]) for s in x["surfaces"]) // 3 for x in lods]
    lods, off = shapes.convert(export_zone.read_shape(p), lambda m: (m, True), 9000, 1500.0)
    assert lods[-1]["end_m"] == 1500 and shapes.convert(export_zone.read_shape(p), lambda m: (m, True), 9000, 0.0)[0][-1]["end_m"] == 0
    assert n[0] > n[1] > n[2] > 0 and export_zone.material_names(p) == ["mp_piazza_kit"]
    gate = materials.Gate(export_zone.ASSET_MAP)
    assert gate.get("shapes", "prop_piazza_bench_wood")["own"]


def test_the_border_takes_the_ground_of_the_drafts_that_touch_the_zone():
    m = 1280 * 1.5
    stream = {"origin": [0, 0], "block": 1280, "square": 1.5, "zoneCores": {"a": [0, 0, 4 * m, 4 * m], "b": [4 * m, 0, 8 * m, 4 * m], "c": [8 * m, 0, 12 * m, 4 * m]}}
    assert draft_zone.touching(stream, "a", ["a", "b", "c"]) == ["b"]


def test_every_shared_picture_has_one_layer():
    """layers.json: a place is never given twice, and only pictures that are told by their name are in it."""
    import layer_list
    with open(layer_list.OUT) as f:
        sets = json.load(f)
    assert tuple(sets) == layer_list.SETS and all(len(v) == len(set(v)) < 1000 for v in sets.values())
    assert layer_list.stem("textures/t_wall_b__59050728_0c33661c.png") == "t_wall_b__59050728"
    assert layer_list.stem("textures/asphalt_albedo.jpg") == "asphalt_albedo"


def test_a_zone_with_forest_types_the_base_does_not_have(tmp_path):
    """The trees of a new slice are numbered by the plan; the base of the last ticino_all has the shorter list (Lugano stopped there, 2027-01-01)."""
    import draft_zone
    types = json.load(open(os.path.join(draft_zone.REPO, "beamng/ticino/zones/ticino_plan.json")))["forestTypes"]
    base, level, out = tmp_path / "base/levels/ticino", tmp_path / "z", tmp_path / "out"
    for d in (base, level):
        (d / "art/forest").mkdir(parents=True)
    (base / "stream.json").write_text(json.dumps({"forestTypes": types[:-2], "cell": 1}))
    (base / "art/forest/managedItemData.json").write_text(json.dumps({types[0]: {"shapeFile": "/art/x.dae"}}))
    (level / "art/s.cdae").write_bytes(b"x")
    (level / "art/forest/managedItemData.json").write_text(json.dumps({types[-1]: {"shapeFile": "/levels/ti_9_9/art/s.cdae"}}))
    assert draft_zone.newer(str(tmp_path / "base"), str(level), "ti_9_9", str(out)) == (2, 1)
    st = json.loads((out / "levels/ticino/stream.json").read_text())
    assert st == {"forestTypes": types, "cell": 1} and (out / "levels/ticino/art/s.cdae").exists()
    assert set(json.loads((out / "levels/ticino/art/forest/managedItemData.json").read_text())) == {types[0], types[-1]}


def test_far_pavements_lose_their_kerbs(tmp_path, monkeypatch):
    """The kerb stones of a whole town were 1.5 million of its far triangles."""
    for v in ("ROOT", "BEAMNG_USER", "DATASET"):
        monkeypatch.setenv("MAGLIASO_" + v, str(tmp_path))
    import shapes
    def quad(y, z):
        return dict(positions=np.array([[0, y, z], [200, y, z], [200, y + 1, z], [0, y + 1, z]], float), normals=np.tile([0.0, 0, 1], (4, 1)), uvs=np.zeros((4, 2)))
    a, b = quad(0, 0.1), quad(1, 0.1)
    both = {k: np.concatenate([a[k], b[k]]) for k in a}
    both.update(tris=np.array([[0, 1, 2], [0, 2, 3], [4, 5, 6], [4, 6, 7]]), tri_materials=np.array([0, 0, 1, 1]), colors=np.full((8, 4), 255, np.uint8))
    p = tmp_path / "s.cdae"
    p.write_bytes(shapes.cdae.encode_details([(1000, both), (2, both)], ["mp_kerb_stone__0123abcd", "mp_walk_asphalt"]))
    lods, _ = shapes.convert(export_zone.read_shape(str(p)), lambda m: (m, True), 1500, 1500.0)
    assert [len(x["surfaces"]) for x in lods] == [2, 2, 1] and lods[2]["surfaces"][0]["material"] == "mp_walk_asphalt"
    assert lods[0]["end_m"] < lods[1]["end_m"] == shapes.KERB_M < lods[2]["end_m"]
