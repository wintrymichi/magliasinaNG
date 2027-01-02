"""join_far.py: the last levels of a tile in one mesh, and the house of every vertex."""
import json
import os
import sys

import numpy as np
import pytest

pytest.importorskip("scipy")

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import join_far as jf  # noqa: E402
import tdm  # noqa: E402


def box(x, z, w, y=0.0, mat="wall", uv2=None):
    """The roof of a house as one square."""
    P = np.array([[x, y, z], [x + w, y, z], [x + w, y, z + w], [x, y, z + w]], float)
    return {"material": mat, "pos": P, "normal": np.tile([0, 1.0, 0], (4, 1)), "uv": P[:, [0, 2]], "uv2": None if uv2 is None else np.tile(uv2, (4, 1)),
            "color": None, "marks": None, "index": np.array([0, 1, 2, 0, 2, 3])}


def joined(*ss):
    base = np.cumsum([0] + [len(s["pos"]) for s in ss])
    out = {k: None if ss[0][k] is None else np.concatenate([s[k] for s in ss]) for k in ss[0] if k not in ("material", "index")}
    return dict(out, material=ss[0]["material"], index=np.concatenate([s["index"] + b for s, b in zip(ss, base)]))


@pytest.fixture
def zone(tmp_path):
    """Two pieces of houses with three levels, their small parts, and a road that is used twice."""
    for d in ("mesh", "tiles"):
        os.makedirs(tmp_path / d)
    two = joined(box(10, -60, 12, 300), box(40, -60, 12, 300))
    meshes = {"a": [(400, two), (900, two), (0, two)], "b": [(300, box(100, -100, 20, 320))] * 2 + [(0, box(100, -100, 20, 320))],
              "looks": [(260, joined(box(10, -59, 1, 299, "frame", [16, 54]), box(40, -59, 1, 299, "frame", [46, 54]))), (1200, box(10, -59, 1, 299, "frame", [16, 54]))],
              "looks2": [(262, box(101, -99, 1, 299, "frame", [110, 90])), (1200, box(101, -99, 1, 299, "frame", [110, 90]))],
              "road": [(500, box(0, 0, 5)), (0, box(0, 0, 5))]}
    meshes["b"] = [(300, box(100, -100, 20, 320)), (700, box(100, -100, 20, 320)), (0, box(100, -100, 20, 320))]
    for m, lods in meshes.items():
        (tmp_path / "mesh" / (m + ".tdm")).write_bytes(tdm.encode([{"end_m": e, "surfaces": [s]} for e, s in lods]))
    group = {"a": "buildings", "b": "buildings", "looks": "buildings/house_looks", "looks2": "buildings/house_looks", "road": "roads/surfaces"}
    objs = [{"id": m, "mesh": m, "p": [2.0, 0, -5.0], "group": group[m], "radius": 6, "editable": False} for m in ("a", "b", "looks", "looks2", "road", "road")]
    (tmp_path / "tiles" / "3_4.json").write_text(json.dumps({"objects": objs, "instances": []}))
    (tmp_path / "origins.json").write_text("{}")
    (tmp_path / "manifest.json").write_text(json.dumps({"format": 1, "tiles": {"3_4": {"objects": ""}}, "meshes": dict.fromkeys(meshes, ""), "mesh_src": {"a": "1", "road": "2"}}))
    return tmp_path


def mesh(zone, name):
    return tdm.decode((zone / "mesh" / (name + ".tdm")).read_bytes())["lods"]


def test_the_last_levels_go_into_one_mesh_of_the_tile(zone):
    jf.run(str(zone), 1)
    man, tile = json.loads((zone / "manifest.json").read_text()), json.loads((zone / "tiles" / "3_4.json").read_text())
    assert man["format"] == 2
    objs = {o["mesh"]: o for o in tile["objects"]}
    far = objs["gen.far_3_4_houses_0"]
    assert far["cells"] == 2 and far["group"] == "buildings" and objs["a"]["far"] == far["mesh"] and {objs["a"]["cell"], objs["b"]["cell"]} == {0, 1}
    assert len(mesh(zone, "a")) == 2 and len(mesh(zone, "b")) == 2
    lod, = mesh(zone, far["mesh"])
    s, = lod["surfaces"]
    assert len(s["pos"]) == 12 and lod["end_m"] == 0
    for m in "ab":                                        # each piece begins where its finer level ends, by the same middle
        k = (s["uv2"][:, 0].astype(int) >> 16) - 1 == objs[m]["cell"]
        mid, begin = jf.piece_of(int(s["uv2"][k][0, 1]))
        assert begin == mesh(zone, m)[-1]["end_m"] and np.allclose(mid + far["p"], np.add(objs[m]["mid"], objs[m]["p"]))
        fine = mesh(zone, m)[0]["surfaces"][0]["pos"]
        assert np.allclose(s["pos"][k] + far["p"], fine + np.array(objs[m]["p"]))
        assert np.abs(np.array(objs[m]["mid"]) - (fine.min(0) + fine.max(0)) / 2).max() <= 4.0
    # used twice: stays as it was
    assert len(mesh(zone, "road")) == 2 and man["mesh_src"] == {"road": "2"}
    assert "mesh/gen.far_3_4_houses_0.tdm" in json.loads((zone / "origins.json").read_text())


def test_a_house_and_its_small_parts_have_one_value(zone):
    jf.run(str(zone), 1)
    a = [s["uv2"][:, 0].astype(int) & 65535 for lod in mesh(zone, "a") for s in lod["surfaces"]]
    frames = mesh(zone, "looks")[0]["surfaces"][0]["uv2"][:, 0].astype(int) & 65535
    assert (a[0] == a[1]).all() and len(set(a[0])) == 2
    assert set(a[0][:4]) == set(frames[:4]) and set(a[0][4:]) == set(frames[4:])
    far = mesh(zone, "gen.far_3_4_looks15_0")[0]["surfaces"][0]["uv2"][:, 0].astype(int)
    assert set(a[0][:4]) < set(far & 65535) and (far >> 16 >= 1).all()


def test_a_second_run_changes_nothing(zone):
    jf.run(str(zone), 1)
    was = {p: p.read_bytes() for p in zone.rglob("*") if p.is_file()}
    assert jf.run(str(zone), 1) == {}
    assert was == {p: p.read_bytes() for p in zone.rglob("*") if p.is_file()}


def test_codes_fit_into_a_float_and_come_back():
    for mid, begin in (([-60, 0, -444], 24), ([444, 504, 60], 1512), ([191.0, 77.0, -250.0], 260)):
        code = jf.piece_code(mid, begin)
        m, b = jf.piece_of(int(np.float32(code)))
        assert np.abs(m - mid).max() <= 4 and abs(b - begin) <= 12
    assert jf.piece_code([500, 0, 0], 100) is None and jf.piece_code([0, 0, 0], 2000) is None and jf.piece_code([0, 0, 0], 5) is None
    x = np.array([5.0, 389.0, -379.0])
    assert len(set(jf.house_code(x, x).tolist())) == 1 and (jf.house_code(np.array([382.5]), np.array([382.5])) != jf.NO_HOUSE).all()
