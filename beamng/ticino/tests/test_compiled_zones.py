"""Zones that come with compiled shapes (.cdae): the slicer's cuts (cdae_cut.py), the forest rows with a lean, the
materials that two zones call by one name, and the plan's lists that only grow."""
import hashlib
import json
import math
import os
import re
import subprocess
import sys

import numpy as np
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import cdae_cut  # noqa: E402
import region  # noqa: E402
import region_base  # noqa: E402
import region_plan  # noqa: E402

cdae = cdae_cut.cdae
EVERYWHERE = (-1e6, -1e6, 1e6, 1e6)


def grid_mesh(n, size):
    """n x n squares over size x size metres, the left half of material 0, the right half of material 1."""
    g = np.linspace(0, size, n + 1)
    X, Y = np.meshgrid(g, g)
    P = np.c_[X.ravel(), Y.ravel(), np.sin(X.ravel())]
    i = (np.arange(n)[:, None] * (n + 1) + np.arange(n)).ravel()
    T = np.r_[np.c_[i, i + 1, i + n + 2], np.c_[i, i + n + 2, i + n + 1]]
    N = np.tile([0.0, 0.0, 1.0], (len(P), 1))
    C = np.random.default_rng(1).integers(0, 255, (len(P), 4), dtype=np.uint8)
    return dict(positions=P, tris=T, tri_materials=(P[T].mean(1)[:, 0] > size / 2).astype(int), normals=N,
                uvs=P[:, :2] / 7, colors=C)


@pytest.fixture
def shape(tmp_path):
    p = str(tmp_path / "house.cdae")
    data = cdae.encode_details([(200, grid_mesh(16, 100)), (20, grid_mesh(2, 100))], ["left", "right"], object_name="house")
    open(p, "wb").write(data)
    return p


def corners(path):
    """{level size: sorted rows of (corner positions, uvs, colours, material name)}."""
    d, _, levels = cdae_cut.read(path)
    names = [m["name"] for m in d["materials"]]
    out = {}
    for size, P, T, TM, N, U, C in levels:
        T, TM = (a[np.ptp(P[T], axis=1).max(1) > 0] for a in (T, TM))
        out[size] = sorted((np.round(np.c_[P[t], U[t], C[t]], 3).tolist(), names[m]) for t, m in zip(T, TM))
    return out


def test_split_keeps_every_triangle_once(shape, tmp_path):
    whole = corners(shape)
    got = region.split_dae(shape, str(tmp_path / "o" / "house.cdae"), [1000, 2000, 5], None, None, EVERYWHERE, 1000, 2000, 40.0)
    assert sorted(k for k, _, _ in got) == [(i, j) for i in range(3) for j in range(3)]
    parts = [corners(p) for _, p, _ in got]
    for size in whole:
        assert all(size in c for c in parts), "a level with nothing left must keep its place"
        assert sorted(t for c in parts for t in c[size]) == whole[size]
    for (i, _), p, _ in got:                                # a part lists only the materials it draws
        used = {m["name"] for m in cdae.read(p)["materials"]}
        assert used == ({"left"} if i == 0 else {"right"} if i == 2 else {"left", "right"})


def test_clip(shape, tmp_path):
    dst = str(tmp_path / "c" / "house.cdae")
    assert region.clip_dae(shape, dst, [0, 0, 0], None, None, (500, 500, 600, 600)) == 0 and not os.path.exists(dst)
    assert region.clip_dae(shape, dst, [0, 0, 0], None, None, EVERYWHERE) == 1.0
    os.remove(dst)
    assert 0.2 < region.clip_dae(shape, dst, [0, 0, 0], None, None, (0, 0, 50, 50)) < 0.3
    whole, part = corners(shape), corners(dst)
    for size in whole:
        assert part[size] == [t for t in whole[size] if np.mean(t[0], 0)[0] < 50 and np.mean(t[0], 0)[1] < 50]


def test_collision_shape_stays_one(tmp_path):
    p, dst = str(tmp_path / "house_col.cdae"), str(tmp_path / "x" / "house_col.cdae")
    m = grid_mesh(8, 100)
    open(p, "wb").write(cdae.encode(m["positions"], m["tris"], material=["ASPHALT", "GRASS"],
                                    tri_materials=m["tri_materials"], collision_only=True))
    assert 0 < region.clip_dae(p, dst, [0, 0, 0], None, None, (0, 0, 50, 100)) < 1
    d, col, _ = cdae_cut.read(dst)
    assert col
    P, T, names = cdae_cut.read_top(dst)
    assert len(T) == 64 and set(names) == {"ASPHALT"}
    a, b, c = (P[T[:, k]] for k in range(3))
    assert (np.cross(b - a, c - a)[:, 2] > 0).all()         # counter-clockwise from above, as the .dae
    assert cdae_cut.is_col_name(dst) and cdae_cut.is_col_name("/a/house_col_q3_-4.cdae")
    assert not cdae_cut.is_col_name("/a/house_q3_4.cdae") and not cdae_cut.is_col_name("/a/protocol.cdae")


def euler(ax, ay, az):
    """The engine's matrix of MatrixF:setFromEuler (m_matF_set_euler, general case), the item's axes in its columns."""
    cx, sx, cy, sy, cz, sz = (f(v) for v in (ax, ay, az) for f in (math.cos, math.sin))
    return np.array([[cy * cz - sy * sz * sx, cy * sz + sy * cz * sx, -cx * sy],
                     [-cx * sz, cx * cz, sx],
                     [sy * cz + cy * sz * sx, sy * sz - cy * cz * sx, cx * cy]])


def test_forest_turn_gives_the_matrix_back():
    rng = np.random.default_rng(3)
    for k in range(300):
        Q, _ = np.linalg.qr(rng.normal(size=(3, 3)))
        Q *= np.sign(np.linalg.det(Q))
        if k < 100:                                         # nearly upright, as the verge clumps
            a, b, c = rng.uniform(-0.5, 0.5, 2).tolist() + [rng.uniform(-3, 3)]
            Q = euler(a, b, c).T
        yaw, ex, ey = region.forest_turn(Q.ravel().tolist())
        M = euler(math.radians(ex), math.radians(ey), -math.radians(yaw))
        assert np.allclose(M.T, Q, atol=2e-2 if abs(Q[2, 1]) > 0.999 else 1e-6)


def test_upright_item_keeps_a_short_turn():
    a = math.radians(30)
    R = [math.cos(a), math.sin(a), 0, -math.sin(a), math.cos(a), 0, 0, 0, 1]
    yaw, ex, ey = region.forest_turn(R)
    assert yaw == pytest.approx(30) and ex == ey == 0
    assert np.allclose(euler(0, 0, -a).T.ravel(), R)


def test_plan_lists_only_grow():
    plan = json.load(open(region_plan.PLAN))
    assert len(plan["layers"]) < 255 and len(plan["groundTypes"]) < 256
    for k in ("layers", "forestTypes", "groundTypes"):
        assert len(set(plan[k])) == len(plan[k])
    assert not [t for t in plan["forestTypes"] if "_pair_" in t]
    old = ["a", "b"]
    region_plan.grow(old, ["c", "a"])
    assert old == ["a", "b", "c"]
    # what the October zones have stays at its place: their tiles name them by number
    for k, (n, h) in {'layers': (21, '09809e92bac1'), 'forestTypes': (43, '69a0e1c9e4f3'), 'groundTypes': (15, '5e95ebe23063')}.items():
        assert hashlib.sha1("\n".join(plan[k][:n]).encode()).hexdigest()[:12] == h, k


def test_two_materials_or_pictures_of_one_name_are_said(tmp_path, capsys):
    a = {"name": "m", "class": "Material", "persistentId": "1", "Stages": [{"colorMap": "x.png"}]}
    assert region.same_material(a, {**a, "persistentId": "2"})
    assert not region.same_material(a, {**a, "Stages": [{"colorMap": "y.png"}]})
    inv = {"ti_0_0": [["levels/ti_0_0/art/s.color.png", 5, 1], ["levels/ti_0_0/art/perf_far.json", 5, 1]],
           "ti_1_0": [["levels/ti_1_0/art/s.color.png", 5, 2], ["levels/ti_1_0/art/t.color.png", 5, 3]]}
    out = region_base.shared_wanted(["ti_0_0", "ti_1_0"], inv, {"ti_0_0": set(), "ti_1_0": set()})
    assert dict(out) == {"ti_0_0": ["levels/ti_0_0/art/s.color.png"], "ti_1_0": ["levels/ti_1_0/art/t.color.png"]}
    assert re.search(r"picture art/s\.color\.png is another one in ti_1_0", capsys.readouterr().out)


def test_forest_lua_rows():
    """forest_rows.lua: rows with a lean and the types made only near the car."""
    r = subprocess.run([sys.executable, os.path.join(HERE, "luajit.py"), os.path.join(HERE, "forest_rows.lua")],
                       capture_output=True, text=True)
    if "No module named 'lupa'" in r.stderr:
        pytest.skip("lupa is not installed")
    assert r.returncode == 0 and "forest rows ok" in r.stdout, r.stdout + r.stderr
    old = subprocess.run([sys.executable, os.path.join(HERE, "luajit.py"), os.path.join(HERE, "forest_rows.lua"), "old"],
                         capture_output=True, text=True)
    assert old.returncode == 0 and "forest rows ok" in old.stdout, old.stdout + old.stderr


def test_forest_grass_cells():
    """forest_grass.lua: the verge grass in cells is what NEAR_M asks for along a drive of half-done passes, once each."""
    r = subprocess.run([sys.executable, os.path.join(HERE, "luajit.py"), os.path.join(HERE, "forest_grass.lua")],
                       capture_output=True, text=True)
    if "No module named 'lupa'" in r.stderr:
        pytest.skip("lupa is not installed")
    assert r.returncode == 0 and "forest grass ok" in r.stdout, r.stdout + r.stderr


def test_split_fine_keeps_triangles_and_distances(tmp_path, monkeypatch):
    """region.split_fine: a piece over the limit in squares, every triangle once, each level drawn to the distance it was
    (pixel size / radius stays); a small one stays as it is, and 0 turns it off."""
    mesh = grid_mesh(24, 160.0)
    f = str(tmp_path / "house.cdae")

    def put():
        with open(f, "wb") as fo:
            fo.write(cdae.encode_details([(400.0, mesh), (100.0, mesh)], ["a", "b"], smallest=100.0))
    put()
    args = ([0, 0, 0], None, None, EVERYWHERE, 0.0, 0.0)
    monkeypatch.setattr(region, "SPLIT_FINE_BYTES", 0)
    assert region.split_fine(f, *args) is None and os.path.exists(f)
    monkeypatch.setattr(region, "SPLIT_FINE_BYTES", os.path.getsize(f))
    assert region.split_fine(f, *args) is None
    monkeypatch.setattr(region, "SPLIT_FINE_BYTES", 1000)
    whole = cdae.read(f)
    out = region.split_fine(f, *args)
    assert len(out) > 1 and not os.path.exists(f)
    n = 0
    for x, y, p in out:
        d = cdae.read(p)
        size = np.frombuffer(d["details"][2], "<f4").reshape(-1, 13)[:, 3]
        assert np.allclose(size / d["radius"], np.array([400.0, 100.0]) / whole["radius"], rtol=1e-3)
        assert abs(d["center"][0] - x) < 60 and abs(d["center"][1] - y) < 60
        n += len(cdae.mesh_arrays(d["meshes"][0])["indices"]) // 3
    assert n == len(mesh["tris"])


def test_warm_shape_has_one_material_a_kind(tmp_path):
    """warmshape: one material of each kind, the one with the least textures, in both shapes."""
    import json
    import warmshape
    d = tmp_path / "art" / "shapes" / "h"
    d.mkdir(parents=True)
    (d / "big.dds").write_bytes(b"x" * 900)
    (d / "small.dds").write_bytes(b"x" * 10)
    L = "/levels/ticino/art/shapes/h/"

    def mat(t, **kw):
        return dict({"class": "Material", "Stages": [{"baseColorMap": L + t}, {}]}, **kw)
    (d / "h.materials.json").write_text(json.dumps({"a": mat("big.dds"), "b": mat("small.dds"),
                                                    "c": mat("big.dds", doubleSided=True)}))
    assert warmshape.write(str(tmp_path), log=lambda *a: None) == ["b", "c"]
    paths = json.loads((tmp_path / "warm_shapes.json").read_text())
    got = [cdae.read(str(tmp_path / p.split("/levels/ticino/")[1])) for p in paths]
    assert [[m["name"] for m in g["materials"]] for g in got] == [["b", "c"]] * 2
    assert [bool(g["meshes"][0]["colors"][0]) for g in got] == [False, True]


def test_tile_files_read_ahead():
    """parse_ahead.lua: slices of a tile file give what the whole file gives, and the tile change decodes nothing."""
    r = subprocess.run([sys.executable, os.path.join(HERE, "luajit.py"), os.path.join(HERE, "parse_ahead.lua")],
                       capture_output=True, text=True)
    if "No module named 'lupa'" in r.stderr:
        pytest.skip("lupa is not installed")
    assert r.returncode == 0 and "parse ahead ok" in r.stdout, r.stdout + r.stderr


def test_wall_teeth_once(tmp_path):
    """A zone built with the pipeline's wall_teeth step does not get the slicer's first pass on top of it."""
    import types

    import teeth
    s = types.SimpleNamespace(dir=str(tmp_path))
    assert not teeth.feet_done(s)                           # an October zone: no record
    hist = [{"step": "wall_teeth", "state": "started"}]
    (tmp_path / "finish_steps.json").write_text(json.dumps({"format": 1, "history": hist}))
    assert not teeth.feet_done(s)
    hist.append({"step": "wall_teeth", "state": "done"})
    (tmp_path / "finish_steps.json").write_text(json.dumps({"format": 1, "history": hist}))
    assert teeth.feet_done(s)


def test_a_cut_keeps_the_second_uv(tmp_path):
    """house_looks keeps the house of every vertex there."""
    src, dst = str(tmp_path / "looks.cdae"), str(tmp_path / "y" / "looks.cdae")
    m = grid_mesh(8, 100)
    house = np.floor(m["positions"][:, :2] / 25) * 25 - 60.5
    open(src, "wb").write(cdae.encode_details([(200, dict(m, uvs2=house))], ["a", "b"], object_name="looks"))
    assert 0 < region.clip_dae(src, dst, [0, 0, 0], None, None, (0, 0, 60, 100)) < 1
    L = cdae_cut.read(dst)[2][0]
    used = np.unique(L[2])
    assert np.allclose(L.uv2[used], np.floor(L[1][used, :2] / 25) * 25 - 60.5, atol=1e-4)
    assert cdae_cut.read(str(_plain(tmp_path)))[2][0].uv2 is None


def _plain(folder):
    p = folder / "plain.cdae"
    p.write_bytes(cdae.encode_details([(200, grid_mesh(4, 10))], ["a", "b"], object_name="plain"))
    return p
