"""road_buildings: a house front in the lane goes back, a balcony and a table in it go, a sign moves beside the road, a
passage gets its clearance, what stands beside the lane stays, eaves go back in one straight line, shop doors and name
boards are kept, the AI road runs round what stays, and no shape comes out broken.

    python tests/test_road_buildings.py        (or pytest)
"""
import json
import os
import sys

import numpy as np
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("MAGLIASO_ROOT", HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import bng  # noqa: E402
import cdae  # noqa: E402
import road_buildings as rb  # noqa: E402

Z = 10.0          # the road's height; it runs along x at y = 64 and is 6 m wide: the lane is y 61..67


def _box(x0, y0, z0, x1, y1, z1):
    c = np.array([[x, y, z] for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)], float)
    f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    return [[c[a], c[b], c[d]] for q in f for a, b, d in ((q[0], q[1], q[2]), (q[0], q[2], q[3]))]


def _flat(x0, y0, x1, y1, z):
    p = [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]
    return [[p[0], p[1], p[2]], [p[0], p[2], p[3]]]


def _shape(lvl, group, name, mat, tris):
    V = np.array(tris, np.float64).reshape(-1, 3)
    d = os.path.join(lvl, "art", "shapes", *group.split("/"))
    os.makedirs(d, exist_ok=True)
    cdae.write(os.path.join(d, name + ".cdae"), V, np.arange(len(V)).reshape(-1, 3), material=mat)
    g = os.path.join(lvl, "main", "MissionGroup", *group.split("/"))
    os.makedirs(g, exist_ok=True)
    with open(os.path.join(g, "items.level.json"), "a") as f:
        f.write(json.dumps({"class": "TSStatic", "position": [0, 0, 0],
                            "shapeName": f"/levels/{rb.LEVEL_NAME}/art/shapes/{group}/{name}.cdae"}) + "\n")


def _level(root):
    lvl = os.path.join(str(root), "levels", rb.LEVEL_NAME)
    g = os.path.join(lvl, "main", "MissionGroup", "level_objects", "terrain")
    os.makedirs(g), os.makedirs(os.path.join(lvl, "art"))
    bng.write_ter(os.path.join(lvl, "theTerrain.ter"), np.full((128, 128), Z), 0.0, 100.0,
                  np.zeros((128, 128), np.uint8), ["Grass"])
    with open(os.path.join(g, "items.level.json"), "w") as f:
        f.write(json.dumps({"class": "TerrainBlock", "position": [0, 0, 0], "maxHeight": 100.0,
                            "squareSize": 1}) + "\n")
    g = os.path.join(lvl, "main", "MissionGroup", "AIRoads")
    os.makedirs(g)
    with open(os.path.join(g, "items.level.json"), "w") as f:
        f.write(json.dumps({"class": "DecalRoad", "name": "road", "drivability": 1,
                            "nodes": [[x, 64, Z, 6] for x in (4, 40, 80, 120)]}) + "\n")
    _shape(lvl, "roads/surfaces", "road", "mp_road_asphalt", _flat(4, 60.8, 120, 67.2, Z))
    return lvl


def _corners(lvl, group, name):
    p = os.path.join(lvl, "art", "shapes", *group.split("/"), name + ".cdae")
    if not os.path.exists(p):
        return None
    d = cdae.read(p)
    out = []
    for m in cdae.finest_meshes(d):
        a = cdae.mesh_arrays(m)
        assert len(a["verts"]) <= cdae.MAX_MESH_VERTS and np.isfinite(a["verts"]).all()
        assert a["indices"].max() < len(a["verts"])
        out.append(a["verts"][a["indices"].reshape(-1, 3)])
    return np.concatenate(out).astype(float)


@pytest.fixture(scope="module")
def done(tmp_path_factory):
    root = tmp_path_factory.mktemp("lvl")
    lvl = _level(root)
    _shape(lvl, "buildings", "bld_a", "bld_plaster", _box(20, 66, Z - 1, 30, 78, Z + 8))          # 1 m in the lane
    _shape(lvl, "buildings", "bld_far", "bld_plaster", _box(60, 68, Z - 1, 70, 78, Z + 8))        # beside it
    _shape(lvl, "buildings/case_auto", "auto_a", "mp_auto_plaster", _box(22, 65, Z + 3, 24, 66, Z + 3.2)  # in it
           + _box(62, 67.2, Z + 3, 64, 68, Z + 3.2))                                              # and one beside
    _shape(lvl, "props/shopfronts", "shop_props_a", "mp_shop_props0", _box(44, 63, Z, 45, 64, Z + .8))    # a table
    _shape(lvl, "props/osm", "props_signs", "mp_ch_pole", _box(50, 62, Z - .5, 50.1, 62.1, Z + 2.5))
    _shape(lvl, "buildings", "bld_pass", "bld_plaster", _box(90, 50, Z - 1, 94, 60.5, Z + 7)      # over the road
           + _box(90, 67.6, Z - 1, 94, 78, Z + 7) + _box(90, 60.5, Z + 3.4, 94, 67.6, Z + 7))
    # a low house beside the road, its flat roof and the parapet on it 0.8 m into the lane
    _shape(lvl, "buildings", "bld_low", "bld_plaster", _box(74, 68, Z - 1, 84, 78, Z + 3))
    _shape(lvl, "buildings", "bld_lowroof", "bld_roof_flat", _flat(74, 66.2, 84, 78, Z + 3))
    _shape(lvl, "buildings/relief", "relief_r_a", "bld_plaster", _box(74, 66.2, Z + 3, 84, 66.4, Z + 3.5))
    rep = rb.road_buildings_step(root, os.path.join(str(root), "rep.json"))
    return root, lvl, rep


def test_front_goes_back(done):
    T = _corners(done[1], "buildings", "bld_a")
    assert T[..., 1].min() >= 67 - rb.SLACK
    assert T[..., 1].max() == pytest.approx(78, abs=1e-3)                    # the house's back stays
    A = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]).sum(0)
    assert np.abs(A).max() < 1e-2                                            # still closed
    far = _corners(done[1], "buildings", "bld_far")
    assert far[..., 1].min() == pytest.approx(68)


def test_small_pieces(done):
    T = _corners(done[1], "buildings/case_auto", "auto_a")
    assert len(T) == 12 and T[..., 0].min() > 60                             # the one beside the lane is left
    assert _corners(done[1], "props/shopfronts", "shop_props_a") is None
    f = os.path.join(done[1], "main", "MissionGroup", "props", "shopfronts", "items.level.json")
    assert "shop_props_a" not in open(f).read()


def test_sign_moves(done):
    T = _corners(done[1], "props/osm", "props_signs")
    y = T[..., 1]
    assert len(T) == 12 and (y.max() < 61 or y.min() > 67)
    assert np.ptp(T.reshape(-1, 3), axis=0) == pytest.approx([.1, .1, 3], abs=1e-3)


def test_passage(done):
    T = _corners(done[1], "buildings", "bld_pass")
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    c = T.mean(1)
    k = (np.abs(n[:, 2]) > .7 * np.linalg.norm(n, axis=1)) & (np.abs(c[:, 1] - 64) < 3) & (c[:, 2] < Z + 6)
    assert k.any() and T[k][..., 2].min() >= Z + rb.CLEAR


def test_house_keeps_its_roof(done):
    for group, name in (("buildings", "bld_lowroof"), ("buildings/relief", "relief_r_a")):
        T = _corners(done[1], group, name)
        assert T is not None and np.ptp(T[..., 0]) == pytest.approx(10, abs=.01)
        assert T[..., 1].min() >= 67 - .15                                   # its edge is back beside the lane
    assert _corners(done[1], "buildings", "bld_low")[..., 1].min() == pytest.approx(68)


def test_report_and_second_run(done, capsys):
    root, lvl, rep = done
    assert rep["after"]["half_metre"] == 0 < rep["before"]["half_metre"]
    items = json.load(open(os.path.join(str(root), "rep.json")))["items"]
    assert {"front pushed back", "piece taken away", "sign moved", "ceiling lifted"} <= {i["what"] for i in items}
    before = {p: os.path.getmtime(p) for d, _, fs in os.walk(lvl) for p in (os.path.join(d, f) for f in fs)}
    assert rb.road_buildings_step(root) is None and "already" in capsys.readouterr().out
    assert before == {p: os.path.getmtime(p) for p in before}


def _forest(lvl, kind, at):
    os.makedirs(os.path.join(lvl, "forest"), exist_ok=True)
    with open(os.path.join(lvl, "forest", kind + ".forest4.json"), "w") as f:
        f.write(json.dumps({"type": kind, "pos": at, "scale": 1, "rotationMatrix": [1, 0, 0, 0, 1, 0, 0, 0, 1]}) + "\n")


@pytest.fixture(scope="module")
def shops(tmp_path_factory):
    """What an earlier version got wrong: ragged eaves, lost name boards and shop doors, a bin, a wall in the lane."""
    root = tmp_path_factory.mktemp("lvl2")
    lvl = _level(root)
    # a pitched roof 1.2 m over its wall, 0.9 m in the lane and 2.9 m up; the wall is 0.3 m beside the lane
    _shape(lvl, "buildings", "bld_e", "bld_plaster", _box(10, 67.3, Z - 1, 22, 77, Z + 3))
    a, b, c, d = (9.5, 66.1, Z + 2.9), (22.5, 66.1, Z + 2.9), (22.5, 72, Z + 5.2), (9.5, 72, Z + 5.2)
    _shape(lvl, "buildings", "bld_er", "bld_roof_tegole", [[a, b, c], [a, c, d]])
    _shape(lvl, "buildings/details", "gutter_e", "mp_house_zinc", _box(9.5, 66.0, Z + 2.75, 22.5, 66.1, Z + 2.85))
    # an awning in the lane and the name board on the wall behind it, hand-made
    _shape(lvl, "props/some_shop", "wall", "bld_plaster", _box(30, 67.4, Z - 1, 40, 77, Z + 6))
    _shape(lvl, "props/some_shop", "awning", "mp_shop_awning", _box(31, 65.8, Z + 2.6, 34, 67.6, Z + 2.7))
    _shape(lvl, "props/some_shop", "board", "mp_shop_atlas", _box(31, 67.3, Z + 2.8, 34, 67.38, Z + 3.4))
    # a door standing 0.7 m in front of its wall, in the lane
    _shape(lvl, "props/some_shop", "door", "mp_shop_glass", _box(37, 66.55, Z, 38.2, 66.65, Z + 2.2))
    # a bin in the lane
    _forest(lvl, "prop_metal_bin", [50, 61.5, Z])
    # a hand-made tower 2 m in the lane that stays (STAY): the AI road goes round it
    _shape(lvl, "props/curio_bedigliora", "scuola", "bld_plaster", _box(84, 65, Z - 1, 88, 77, Z + 6))
    old = rb.STAY
    rb.STAY = (("curio_bedigliora/scuola", 86, 71, 9),)
    try:
        rep = rb.road_buildings_step(root, os.path.join(str(root), "rep.json"))
    finally:
        rb.STAY = old
    return root, lvl, rep


def test_eave_is_one_straight_line(shops):
    T = _corners(shops[1], "buildings", "bld_er")
    V = T.reshape(-1, 3)
    # the outline towards the road: the lowest y at every x is one line, back in the free but still over the wall
    x = np.linspace(10, 22, 25)
    edge = []
    for q in x:
        y = []
        for t in T:
            for i in range(3):
                p, r = t[i], t[(i + 1) % 3]
                if min(p[0], r[0]) <= q <= max(p[0], r[0]) and abs(p[0] - r[0]) > 1e-6:
                    y.append(p[1] + (r[1] - p[1]) * (q - p[0]) / (r[0] - p[0]))
        edge.append(min(y))
    assert np.ptp(edge) < .01 and 66.9 < np.mean(edge) <= 67.3
    assert V[:, 1].max() == pytest.approx(72, abs=.01)
    k = V[:, 1] > 66.5
    assert np.abs(V[k, 2] - (Z + 2.9 + (V[k, 1] - 66.1) * 2.3 / 5.9)).max() < .02      # in the plane of the old roof
    G = _corners(shops[1], "buildings/details", "gutter_e").reshape(-1, 3)
    assert np.ptp(G[:, 1]) < .12 and G[:, 1].min() == pytest.approx(np.mean(edge) - .1, abs=.03)
    assert _corners(shops[1], "buildings", "bld_e")[..., 1].min() == pytest.approx(67.3)


def test_name_board_stays(shops):
    assert _corners(shops[1], "props/some_shop", "awning") is None
    T = _corners(shops[1], "props/some_shop", "board")
    assert T is not None and T[..., 1].min() == pytest.approx(67.3, abs=1e-3)


def test_shop_door_is_set_on_its_wall(shops):
    T = _corners(shops[1], "props/some_shop", "door")
    assert T is not None and len(T) == 12 and T[..., 1].max() <= 67.41 and T[..., 1].min() > 67.2


def test_bin_moves(shops):
    p = json.loads(open(os.path.join(shops[1], "forest", "prop_metal_bin.forest4.json")).read())["pos"]
    assert p[1] < 61 - .2 and p[0] == pytest.approx(50)


def test_road_runs_round_what_stays(shops):
    f = os.path.join(shops[1], "main", "MissionGroup", "AIRoads", "items.level.json")
    A = np.array(json.loads(open(f).read())["nodes"])
    assert A[0].tolist() == [4, 64, Z, 6] and A[-1].tolist() == [120, 64, Z, 6]            # its ends stay
    x = np.linspace(84, 88, 9)
    y, w = np.interp(x, A[:, 0], A[:, 1]), np.interp(x, A[:, 0], A[:, 3])
    assert (y + w / 2).max() <= 65.01 and (y - w / 2).min() >= 60.99 and w.min() > 3.5
    assert _corners(shops[1], "props/curio_bedigliora", "scuola")[..., 1].min() == pytest.approx(65)
    what = [i["what"] for i in json.load(open(os.path.join(str(shops[0]), "rep.json")))["items"]]
    assert "AI lane narrowed" in what
    assert shops[2]["after"]["half_metre"] > 0                               # counted on the lane as it was


def test_window_without_a_wall_goes(tmp_path):
    """A house at a corner of the lane is pushed back; its window reached over the end of its wall."""
    lvl = _level(tmp_path)
    _shape(lvl, "buildings", "bld_a", "bld_plaster", _box(20, 66, Z - 1, 30, 78, Z + 8))
    _shape(lvl, "buildings/relief", "relief_f_a", "bld_openings", _flat_up(22, 23, 65.97, Z + 1, Z + 2.4)
           + _flat_up(29.7, 30.9, 65.97, Z + 1, Z + 2.4))
    rb.road_buildings_step(tmp_path)
    T = _corners(lvl, "buildings/relief", "relief_f_a")
    wall = _corners(lvl, "buildings", "bld_a")[..., 1].min()
    assert T[..., 0].max() < 24 and np.abs(T[..., 1] - wall).max() < .08


def test_strip_of_a_window_past_the_wall_goes(tmp_path):
    """Of a window that runs on only a little past its wall the strip that hangs free goes, the window stays."""
    lvl = _level(tmp_path)
    _shape(lvl, "buildings", "bld_a", "bld_plaster", _box(20, 66, Z - 1, 30, 78, Z + 8))
    tris = sum((_flat_up(x, x + .3, 65.97, Z + 1, Z + 2.4) for x in np.arange(28.5, 30.55, .3)), [])
    _shape(lvl, "buildings/relief", "relief_f_a", "bld_openings", tris)
    rb.road_buildings_step(tmp_path)
    x = _corners(lvl, "buildings/relief", "relief_f_a")[..., 0]
    assert x.min() == pytest.approx(28.5, abs=.01) and x.max() < 30.45


def _flat_up(x0, x1, y, z0, z1):
    p = [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)]
    return [[p[0], p[1], p[2]], [p[0], p[2], p[3]]]


def test_eave_over_a_lower_roof_goes_back_whole(tmp_path):
    """The board under a roof's edge whose end lies over the lower roof next door goes back with the edge."""
    lvl = _level(tmp_path)
    _shape(lvl, "buildings", "bld_e", "bld_plaster", _box(10, 67.3, Z - 1, 22, 77, Z + 3))
    a, b, c, d = (10, 66.1, Z + 2.9), (22, 66.1, Z + 2.9), (22, 72, Z + 5.2), (10, 72, Z + 5.2)
    _shape(lvl, "buildings", "bld_er", "bld_roof_tegole", [[a, b, c], [a, c, d]])
    _shape(lvl, "buildings", "bld_low", "bld_roof_tegole", _flat(22 - .04, 66.0, 28, 72, Z + 1.2))
    e, f = (9.97, 66.08, Z + 2.88), (22.03, 66.08, Z + 2.88)               # its ends 3 cm beyond the roof's corners
    g, h = (9.97, 66.08, Z + 1.95), (22.03, 66.08, Z + 1.95)               # and it hangs 0.95 m down
    _shape(lvl, "buildings", "bld_board", "bld_plaster", [[e, g, h], [e, h, f]])
    rb.road_buildings_step(tmp_path)
    roof = _corners(lvl, "buildings", "bld_er")[..., 1].min()
    board = _corners(lvl, "buildings", "bld_board")[..., 1]
    assert roof > 66.9 and np.ptp(board) < .02 and board.min() == pytest.approx(roof, abs=.05)


def test_named_boards_and_paint(tmp_path, monkeypatch):
    """A board in PLACES goes to its place whole; paint over the road comes down on it."""
    lvl = _level(tmp_path)
    _shape(lvl, "props/caslano_flp", "caslano", "mp_x_metal", _box(60, 63.9, Z, 60.1, 64, Z + 2.9))
    _shape(lvl, "props/magliasina_caslano", "magliasina_caslano_decor", "mp_x_stone",
           [[(x, y, z + .15) for x, y, z in t] for t in _flat(80, 62, 82, 63, Z)])
    monkeypatch.setattr(rb, "STANDS", (("caslano_flp/", 60, 64, 2),))
    monkeypatch.setattr(rb, "PLACES", ((60, 64, 63, 75),))
    monkeypatch.setattr(rb, "PAINTED", (("magliasina_caslano_decor", 81, 62.5, 7),))
    rb.road_buildings_step(tmp_path)
    T = _corners(lvl, "props/caslano_flp", "caslano").reshape(-1, 3)
    assert T.mean(0)[:2] == pytest.approx([63, 75], abs=.1) and T[:, 2].min() == pytest.approx(Z, abs=.02)
    P = _corners(lvl, "props/magliasina_caslano", "magliasina_caslano_decor").reshape(-1, 3)
    assert P[:, 2].min() > Z + .01 and P[:, 2].max() < Z + .05


def test_too_many_vertices(tmp_path):
    n = 25000
    V = np.random.default_rng(1).random((n * 3, 3))
    p = str(tmp_path / "x.cdae")
    k = 20000
    cdae.write(p, V[:k * 3], np.arange(k * 3).reshape(-1, 3), material="a")
    d = cdae.read(p)
    m = d["meshes"][0]
    a = cdae.mesh_arrays(m)
    for name in ("verts", "tverts", "tverts2", "colors", "norms", "encodedNorms", "tangents"):  # as split() grows it
        c, size, data = m[name]
        if c:
            m[name] = (c + n * 3 - k * 3, size, data + data[:(n * 3 - k * 3) * size])
    I = np.concatenate([a["indices"], np.arange(k * 3, n * 3)]).astype("<u4")
    m["indices"] = (len(I), 4, I.tobytes())
    m["primitives"] = (1, 12, np.array([[0, len(I), a["primitives"][0, 2]]], "<i4").tobytes())
    m["vertsPerFrame"] = n * 3
    rb.save(p, d)
    e = cdae.read(p)
    f = cdae.finest_meshes(e)
    assert len(f) == 2 and max(x["verts"][0] for x in f) <= cdae.MAX_MESH_VERTS
    assert sum(x["indices"][0] for x in f) == n * 3 and e["objects"][0] == e["objectStates"][0] == 2


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
