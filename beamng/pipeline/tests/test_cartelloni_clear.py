"""cartelloni: a board stands on free ground of the level as built, and a level that has boards is corrected once."""
import json
import os

import numpy as np
import pytest
from PIL import Image

import bng
import cartelloni as K
import dae2cdae
import level_shapes

LV = f"levels/{K.LEVEL_NAME}"
MG = f"{LV}/main/MissionGroup"


def rows(root, group, objs):
    d = os.path.join(root, MG, group)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "items.level.json"), "w") as f:
        f.write("".join(json.dumps(o) + "\n" for o in objs))


def shape(root, group, name, parts):
    """A shape of flat rectangles or boxes: parts {material: [(x0, y0, x1, y1, z0, z1)]}, z1 None: flat at z0."""
    S = K.catene.Shape((0, 0, 0))
    for mat, boxes in parts.items():
        for x0, y0, x1, y1, z0, z1 in boxes:
            if z1 is None:
                S.quad(mat, [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)], [(0, 0)] * 4, (255,) * 3)
            else:
                S.box(mat, ((x0 + x1) / 2, (y0 + y1) / 2), (1, 0), x1 - x0, y1 - y0, z0, z1, (255,) * 3)
    rel = f"{LV}/art/shapes/{group}/{name}.dae"
    p = os.path.join(root, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    S.builder().write_dae(p, name=name, origin=(0, 0, 0))
    rows(root, group, [bng.tsstatic(f"/{rel}")])


@pytest.fixture
def level(tmp_path):
    """Flat ground at 100 m; a road along x whose AI line is 6 m wide and whose asphalt is 10 m wide."""
    root, n = str(tmp_path / "z"), 256
    rows(root, "level_objects/terrain", [{"class": "TerrainBlock", "position": [-128, -128, 0], "maxHeight": 200,
                                          "squareSize": 1}])
    with open(os.path.join(root, LV, "theTerrain.ter"), "wb") as f:
        f.write(b"\x09" + np.uint32(n).tobytes() + np.full(n * n, 32767, "<u2").tobytes() + bytes(n * n))
    rows(root, "AIRoads", [{"class": "DecalRoad", "nodes": [[x, 0, 100, 6] for x in range(-100, 101, 10)]}])
    rows(root, "props", [])
    shape(root, "roads/surfaces", "road", {"mp_road_asphalt": [(-100, -5, 100, 5, 100, None)]})
    return root


def around(root, *centres):
    zi = bng.LevelFiles(root)
    return K.Around(zi, LV, centres, K.ca.pc.Ground(root, LV))


T, F = np.array([1.0, 0.0]), np.array([0.0, -1.0])            # north of the road, facing it
W = K.board_width(1)


def test_a_board_on_the_wide_asphalt_is_moved_off_it(level):
    A = around(level, (0, 4.3))
    assert "on the road" in A.faults(np.array([0, 4.3]), T, F, W)
    c, t, f, w = A.place(np.array([0.0, 4.3]), 1)
    assert 5 + K.CLEAR <= c[1] <= 5 + K.CLEAR + 1 and abs(c[0]) < 0.1 and f @ F > 0.99
    assert A.faults(c, t, f, w) == []


@pytest.mark.parametrize("mat", ["mp_sidewalk", "mp_hard_asphalt", "mp_path_paved"])
def test_not_on_pavements_yards_and_paths(level, mat):
    group = "roads/sidewalks" if mat == "mp_sidewalk" else "roads/yards"
    shape(level, group, "paved", {mat: [(-10, 5, 10, 30, 100, None)]})
    A = around(level, (0, 7.5))
    assert A.faults(np.array([0, 7.5]), T, F, W) == ["on paved ground"]
    assert abs(A.place(np.array([0.0, 7.5]), 1)[0][0]) > 10 + W / 2


def test_not_in_a_wall_nor_behind_one(level):
    shape(level, "walls", "wall", {"mp_wall_stone": [(-8, 7.3, 8, 7.7, 99, 102)]})
    A = around(level, (0, 7.5))
    assert "in another object" in A.faults(np.array([0, 7.5]), T, F, W)
    assert A.faults(np.array([0, 9.0]), T, F, W) == ["behind something"]
    c = A.place(np.array([0.0, 7.5]), 1)[0]
    assert abs(c[0]) > 8 or c[1] < 7.3


def test_a_road_on_a_bridge_overhead_does_not_count(level):
    shape(level, "roads/bridge", "deck", {"mp_road_asphalt": [(-10, 5, 10, 30, 106, None)]})
    assert around(level, (0, 7.5)).faults(np.array([0, 7.5]), T, F, W) == []


def test_not_in_the_sight_of_a_side_road(level):
    f = os.path.join(level, MG, "AIRoads/items.level.json")
    with open(f, "a") as h:
        h.write(json.dumps({"class": "DecalRoad", "nodes": [[0, y, 100, 4] for y in (0, 10, 20, 40)]}) + "\n")
    A = around(level, (8, 6.4))
    assert len(A.mouths) == 1
    assert A.faults(np.array([6.0, 4.4]), T, F, W, clear=-9) != [] and "hides a junction" in A.faults(np.array([6.0, 4.4]), T, F, W)
    assert "hides a junction" not in A.faults(np.array([8.0, 7.5]), T, F, W)


def test_no_room_no_board(level):
    shape(level, "roads/yards", "yard", {"mp_hard_asphalt": [(-100, -60, 100, 60, 100, None)]})
    assert around(level, (0, 7.5)).place(np.array([0.0, 7.5]), 1) is None


def with_boards(root, centres, compiled):
    zi = bng.LevelFiles(root)
    uv = [(0.25, 1 - 976 / 4096, 0.5, 1 - 488 / 4096)]
    files, objs = K.shape_files(LV, K.tiles_of([(np.array(c), T, F, 1, uv) for c in centres], K.ca.pc.Ground(root, LV)))
    if compiled:
        files = {n.replace(".dae", ".cdae"): dae2cdae.compile_bytes(d) for n, d in files.items()}
        for o in objs:
            o["shapeName"] = o["shapeName"].replace(".dae", ".cdae")
    level_shapes.write_files(zi, files)
    rows(root, "props/cartelloni", objs)
    Image.new("RGB", (4096, 4096)).save(os.path.join(root, LV, K.D, "t_cart_posters.png"))
    return uv


def snapshot(root):
    out = {}
    for d, _, fs in os.walk(root):
        for f in fs:
            p = os.path.join(d, f)
            with open(p, "rb") as h:
                out[p] = h.read(), os.stat(p).st_mtime_ns
    return out


@pytest.mark.parametrize("compiled", [False, True])
def test_a_level_with_boards_is_corrected_once(level, compiled):
    uv = with_boards(level, [(0.0, 4.3), (50.0, 7.5)], compiled)
    rep = K.cartelloni_step(level)
    assert (rep["bad"], len(rep["moved"]), len(rep["dropped"]), rep["boards_after"]) == (1, 1, 0, 2)
    zi = bng.LevelFiles(level)
    spots, _ = K.spots_there(zi, level_shapes.LevelShapes(zi, LV))
    assert sorted(round(float(s[0][0])) for s in spots) == [0, 50]
    assert all(s[0][1] > 5 + K.CLEAR and s[2] @ F > 0.99 for s in spots)
    mid = np.array([(uv[0][0] + uv[0][2]) / 2, (uv[0][1] + uv[0][3]) / 2])
    assert all(np.allclose(s[4][0], mid, atol=1e-3) for s in spots)                # each keeps its poster
    before = snapshot(level)
    assert K.cartelloni_step(level)["bad"] == 0
    assert snapshot(level) == before


def test_the_step_on_a_level_without_boards(level, monkeypatch, tmp_path):
    pts = tmp_path / "points.json"
    pts.write_text(json.dumps([{"x": 0.0, "y": 4.0, "v": "advertisement"}, {"x": 60.0, "y": -9.0, "v": "billboard"}]))
    monkeypatch.setattr(K, "POINTS", str(pts))
    monkeypatch.setattr(K, "ZONE", None)
    monkeypatch.setattr(K, "posters", lambda: [(Image.new("RGB", K.CELL), "x")] * 3)
    rows(level, "buildings", [])
    rep = K.cartelloni_step(level)
    assert rep["boards"] == 2 and rep["skipped_no_room"] == 0
    before = snapshot(level)
    assert K.cartelloni_step(level)["bad"] == 0
    assert snapshot(level) == before
