"""The shop windows of the exporter: what is found in a mesh, which scene it gets, and that the shader knows the same scenes."""
import os
import re

import numpy as np
import pytest

pytest.importorskip("scipy")
import shopwins as sw  # noqa: E402  (test_export.py puts the folder on the path)

REPO = os.path.join(sw.HERE, "..", "..")
CELLS = [(0.0, 0.0, 0.25, 0.25, "any", False), (0.5, 0.0, 0.75, 0.25, "drop", False)]


def quad(x0, x1, y0, y1, z, uv, whole=(0, 0)):
    """a pane that looks south (+z)"""
    u0, v0, u1, v1 = uv
    return {"material": "m", "pos": np.array([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], np.float32), "normal": np.array([(0, 0, 1)] * 4, np.float32),
            "uv": np.array([(u0, v1), (u1, v1), (u1, v0), (u0, v0)], np.float32) + whole, "index": np.array([0, 2, 1, 0, 3, 2], np.uint32)}


def test_a_window_is_found_whatever_whole_number_its_uv_carries():
    for whole in ((0, 0), (-13, 67)):
        w, gone = sw.find(quad(0, 2, 0, 3, 5, (0.01, 0.01, 0.24, 0.24), whole), CELLS, np.array([100.0, 0, 0]), "a")
        assert len(w) == 1 and gone.all()
        assert np.allclose(w[0].at, (101, 0, 5)) and np.isclose(w[0].w, 2) and np.isclose(w[0].h, 3) and np.allclose(w[0].out, (0, 0, 1))


def test_the_two_triangles_stay_together_where_a_rounding_falls():
    """seen at Piazza Indipendenza: 1 cm of slant put the halves of a window in two planes, and it was left out"""
    for z in np.arange(-6406.80, -6406.70, 0.005):
        s = quad(0, 2, 0, 3, z, (0.01, 0.01, 0.24, 0.24))
        s["pos"][1:3, 2] += 0.01
        w, gone = sw.find(s, CELLS, np.zeros(3), "a")
        assert len(w) == 1 and gone.all()


def test_half_a_window_in_each_of_two_meshes_is_one_window():
    seen, n = {}, 0
    for mesh, tri in (("a", slice(0, 3)), ("b", slice(3, 6))):
        s = quad(0, 2, 0, 3, 5, (0.01, 0.01, 0.24, 0.24))
        s["index"] = s["index"][tri]
        w, gone = sw.find(s, CELLS, np.zeros(3), mesh)
        assert gone.all() and len(w) == 1 and np.isclose(w[0].w, 2)
        n += sum(sw.first(seen, 0, q) for q in w)
    assert n == 1


def test_a_long_front_becomes_several_and_a_dropped_cell_none():
    w, _ = sw.find(quad(0, 11, 0, 3, 5, (0.01, 0.01, 0.24, 0.24)), CELLS, np.zeros(3), "a")
    assert len(w) == 4 and np.isclose(sum(q.w for q in w), 11) and max(q.w for q in w) <= sw.WIDE
    w, gone = sw.find(quad(0, 2, 0, 3, 5, (0.51, 0.01, 0.74, 0.24)), CELLS, np.zeros(3), "a")
    assert not w and gone.all()
    w, gone = sw.find(quad(0, 2, 0, 3, 5, (0.01, 0.51, 0.24, 0.74)), CELLS, np.zeros(3), "a")
    assert not w and not gone.any()


@pytest.mark.parametrize("words,kind", [(["Autosalone Tornante"], "auto"), (["Autosaione Tomante"], "auto"), (["Farmacia"], "farmacia"), (["Polsino"], "moda"),
                                        (["OROLOGERIA"], "orologi"), (["Lugano"], None), (["Ristorante", "da Gino"], "ristorante")])
def test_the_sign_says_what_is_sold(words, kind):
    assert sw.kind_of(words) == kind


def test_the_scene_follows_the_sign_and_does_not_repeat():
    def row(n):
        return [sw.Window(np.array([3.5 * i, 0, 0.0]), np.array([1.0, 0, 0]), np.array([0, 0, 1.0]), 2.3, 3.4, "any", False, "a") for i in range(n)]
    w = row(6)
    sw.choose(w, [(np.array([0.0, 3.6, 0.1]), np.array([0, 0, 1.0]), "auto")])
    w.sort(key=lambda q: q.at[0])
    assert {q.scene for q in w[:2]} <= set(sw.KINDS["auto"]) and w[0].scene != w[1].scene
    assert not {q.scene for q in w[2:]} & set(sw.KINDS["auto"])
    w = row(30)
    sw.choose(w, [])
    w.sort(key=lambda q: q.at[0])
    for i in range(27):
        assert len({q.scene for q in w[i:i + 4]}) == 4


def test_a_copy_with_hard_links_stays_as_it_was(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    a.write_bytes(b"old")
    os.link(a, b)
    sw.write(str(b), b"new")
    assert a.read_bytes() == b"old" and b.read_bytes() == b"new"


def test_scenes_of_the_exporter_the_renders_and_the_shader_are_the_same():
    with open(os.path.join(REPO, "beamng", "blender", "shop_scenes.py"), encoding="utf-8") as f:
        made = re.findall(r"@scene\([\d., ]+\)\ndef (\w+)", f.read())
    with open(os.path.join(REPO, "godot", "game", "shaders", "shop_scenes.gdshaderinc"), encoding="utf-8") as f:
        shader = re.search(r"\};\s+// (.*)", f.read())[1].split(", ")
    assert sorted(made) == sorted(sw.SCENES) and shader == list(sw.SCENES)
    for pool in (sw.ANY, *sw.KINDS.values()):
        assert set(pool) <= set(sw.SCENES)
    for _, kind in sw.WORDS:
        assert kind in sw.SCENES or kind in sw.KINDS
    import json
    with open(os.path.join(sw.HERE, "shop_names.json"), encoding="utf-8") as f:
        assert {k for k in json.load(f).values()} <= set(sw.SCENES) | set(sw.KINDS)
