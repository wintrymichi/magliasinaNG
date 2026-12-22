"""perf_stream: the far copy is the coarsest level bit for bit, the near one the original (whole or in pieces), nothing that
collides, has a name or is kept for the driver goes to the tile files.

    python -m pytest tests/test_perf_stream.py
"""
import glob
import json
import math
import os
import shutil
import sys

import numpy as np
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("MAGLIASO_ROOT", HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import cdae  # noqa: E402
import perf_stream as ps  # noqa: E402

PRE = f"/levels/{ps.LEVEL_NAME}/art/shapes/"


def _grid(n, x0=0.0, y0=0.0, step=1.0):
    X, Y = np.meshgrid(np.arange(n + 1) * step + x0, np.arange(n + 1) * step + y0)
    i = np.arange(n * (n + 1)).reshape(n, n + 1)[:, :-1].ravel()
    T = np.concatenate([np.stack([i, i + 1, i + n + 2], 1), np.stack([i, i + n + 2, i + n + 1], 1)])
    P = np.stack([X.ravel(), Y.ravel(), np.sin(X.ravel())], 1)
    return P, T


def _shape(path, levels, names=("a", "b", "c"), used=(0, 1, 2)):
    det = []
    for size, n in levels:
        P, T = _grid(n, 100.0, 0.0, 100.0 / n)
        m = np.asarray(used)[np.arange(len(T)) * len(used) // len(T)] if n > 4 else np.full(len(T), 2)
        det.append((size, dict(positions=P, tris=T, tri_materials=m, uvs=P[:, :2] / 7,
                                   normals=np.tile([0.0, 0, 1], (len(P), 1)))))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(cdae.encode_details(det, list(names)))


@pytest.fixture
def level(tmp_path, monkeypatch):
    monkeypatch.setattr(ps, "SPLIT_SAVE", 1000)
    monkeypatch.setattr(ps, "WHOLE_SAVE", 1000)
    lv = str(tmp_path / "levels" / ps.LEVEL_NAME)
    sh = lv + "/art/shapes/"
    for n in ("houses/two", "houses/hits", "houses/named"):
        _shape(sh + n + ".cdae", [(200, 40), (50, 4)])
    _shape(sh + "houses/one.cdae", [(100, 40)])
    _shape(sh + "water/river.cdae", [(100, 40)])
    _shape(sh + "houses/other_col.cdae", [(100, 40)])

    def o(shape, col="None", p=(0.0, 0.0, 300.0), **kw):
        return dict({"class": "TSStatic", "persistentId": shape, "position": list(p),
                     "shapeName": PRE + shape + ".cdae", "collisionType": col, "decalType": "None", "nightEmissive": "1", "__parent": "g"}, **kw)
    turn = [0.0, 1.0, 0.0, -1.0, 0.0, 0.0, 0.0, 0.0, 1.0]            # local x points north
    objs = [o("houses/two"), o("houses/two", p=(5000.0, -900.0, 10.0), rotationMatrix=turn, scale=[2, 2, 2]),
            o("houses/hits", "Visible Mesh Final"), o("houses/named", name="radar"), o("houses/one"),
            o("houses/other_col", "Collision Mesh"), o("water/river"),
            {"class": "TSStatic", "persistentId": "x", "shapeName": "/levels/italy/art/shapes/tree.dae"}]
    road = {"class": "DecalRoad", "drivability": 1, "nodes": [[0, 0, 0, 5], [9000, 0, 0, 5]]}
    for d, v in (("things", objs), ("AIRoads", [road])):
        os.makedirs(f"{lv}/main/MissionGroup/{d}")
        with open(f"{lv}/main/MissionGroup/{d}/items.level.json", "w") as f:
            f.write("".join(json.dumps(x) + "\n" for x in v))
    return str(tmp_path), lv, objs


def _items(lv):
    with open(f"{lv}/main/MissionGroup/things/items.level.json") as f:
        return [json.loads(x) for x in f]


def test_far_is_the_coarsest_level(level):
    root, lv, _ = level
    p = f"{lv}/art/shapes/houses/two.cdae"
    with open(p, "rb") as f:
        before = f.read()
    ps.stream_step(root)
    with open(p, "rb") as f:
        assert f.read() == before                                    # the near shape: the original file
    a, b = cdae.read(p), cdae.read(p[:-5] + "_far.cdae")
    assert (a["center"], a["bounds"], a["radius"]) == (b["center"], b["bounds"], b["radius"])
    assert ps.sizes(a) == [200.0, 50.0] and ps.sizes(b) == [50.0] and b["smallestVisibleSize"] == 50.0
    (m,), o = b["meshes"], a["meshes"][1]
    for k in o:
        assert k == "primitives" or m[k] == o[k], k
    assert [x["name"] for x in b["materials"]] == ["c"]              # no material it does not draw
    x, y = cdae.mesh_arrays(m)["primitives"], cdae.mesh_arrays(o)["primitives"]
    assert (x[:, :2] == y[:, :2]).all() and x[0, 2] == cdae.PRIM_INDEXED and y[0, 2] == cdae.PRIM_INDEXED | 2


def test_far_of_a_mesh_in_several_objects():
    P, T = _grid(260)                                                # over 65,535 vertices: several objects
    Q, U = _grid(4)
    d = cdae.decode(cdae.encode_details([(90, dict(positions=P, tris=T)), (30, dict(positions=Q, tris=U))], ["a"]))
    f = cdae.decode(cdae.encode_raw(ps.far_shape(d)))
    ob = np.frombuffer(f["objects"][2], "<i4").reshape(-1, 6)
    assert len(ob) > 1 and set(ob[:, 1]) == {1} and ob[:, 2].tolist() == list(range(len(ob)))
    assert f["meshes"][0] == d["meshes"][1] and all(m == {"type": 4} for m in f["meshes"][1:])
    assert cdae.finest_meshes(f) == [d["meshes"][1]]


def test_scene_and_tiles(level):
    root, lv, objs = level
    st = ps.stream_step(root)
    new = _items(lv)
    assert (st["split"], st["whole"], st["objects"]) == (1, 1, 3)
    assert st["left"]["collides"] == 2 and st["left"]["named"] == 1 and st["left"]["kept"] == 1
    # the two houses draw their far copy, the one-level one is gone, everything else is as it was
    assert new[:2] == [dict(x, name=f"mgs_{i + n}", shapeName=PRE + "houses/two_far.cdae")
                       for i, x in enumerate(objs[:2]) for n in [int(new[0]["name"][4:])]]
    assert new[2:] == objs[2:4] + objs[5:]
    with open(lv + "/stream/index.json") as f:
        ix = json.load(f)
    tiles = {}
    for f in glob.glob(lv + "/stream/t_*.json"):
        with open(f) as h:
            tiles[os.path.basename(f)[2:-5]] = json.load(h)
    assert (ix["version"], ix["cell"], ix["margin"]) == (1, 384, 300)
    assert ix["tiles"] == {k: len(v) for k, v in tiles.items()}
    every = [e for v in tiles.values() for e in v]
    assert ix["objects"] == len(every) == 3 and ix["rmax"] == max(e["u"] for e in every)
    for k, v in tiles.items():
        for e in v:
            assert k == "%d_%d" % (math.floor(e["c"][0] / 384), math.floor(e["c"][1] / 384))
            assert os.path.exists(lv + e["s"][len(f"/levels/{ps.LEVEL_NAME}"):]) and e["u"] == e["r"] + ps.HYST
            assert e["f"] == {"collisionType": "None", "decalType": "None", "nightEmissive": "1"}
    d = cdae.read(f"{lv}/art/shapes/houses/two.cdae")
    a, b = (next(e for e in every if e["n"] == o["name"]) for o in new[:2])
    one = next(e for e in every if e["n"] is None)
    assert "m" not in a and "k" not in a and b["k"] == [2, 2, 2] and b["m"] == objs[1]["rotationMatrix"]
    assert a["r"] == math.ceil(d["radius"] * 1000 / 200) + 300                 # where the coarsest level takes over
    assert b["r"] == math.ceil(d["radius"] * 2 * 1000 / 200) + 300
    assert one["r"] == math.ceil(d["radius"] * 1000 / 100) + 300               # where it is no longer drawn
    # local (150, 50) twice as big, turned: x north, y west
    assert np.allclose(b["c"][:2], [5000 - 100, -900 + 300], atol=0.01)


def _tris(d, level):
    """{(material, the triangle's vertices with uv, normal and tangent)}: count, of one level."""
    out = {}
    for o in np.frombuffer(d["objects"][2], "<i4").reshape(-1, 6):
        m = d["meshes"][int(o[2]) + level] if level < o[1] else {"type": 4}
        if m["type"]:
            continue
        a = cdae.mesh_arrays(m)
        v = np.hstack([a["verts"], a["tverts"], a["norms"], a["tangents"]])
        for s, n, f in a["primitives"]:
            for t in v[a["indices"][s:s + n].reshape(-1, 3)]:
                k = d["materials"][f & cdae.PRIM_MATERIAL_MASK]["name"], t.tobytes()
                out[k] = out.get(k, 0) + 1
    return out


def test_a_large_near_file_is_cut(level, monkeypatch, tmp_path):
    root, lv, _ = level
    orig = str(tmp_path / "two.cdae")
    p = f"{lv}/art/shapes/houses/two.cdae"
    shutil.copy(p, orig)
    monkeypatch.setattr(ps, "PIECE", os.path.getsize(p) // 3)
    st = ps.stream_step(root)
    d = cdae.read(orig)
    e = next(e for f in glob.glob(lv + "/stream/t_*.json") for e in json.load(open(f)) if e["n"])
    assert e["s"] == [PRE + f"houses/two_{k}_near.cdae" for k in range(1, len(e["s"]) + 1)] and len(e["s"]) >= 3
    assert st["cut"] >= 1 and not os.path.exists(p)                  # the original is drawn by nothing now
    assert _items(lv)[0]["shapeName"] == PRE + "houses/two_far.cdae"
    parts = [cdae.read(lv + x[len(f"/levels/{ps.LEVEL_NAME}"):]) for x in e["s"]]
    for q in parts:                                                  # changes level where the original does
        assert (q["radius"], q["center"], q["bounds"], q["details"]) == tuple(d[k] for k in ("radius", "center", "bounds", "details"))
    for lod in (0, 1):
        got = {}
        for q in parts:
            for k, n in _tris(q, lod).items():
                got[k] = got.get(k, 0) + n
        assert got == _tris(d, lod)


def test_seen_and_hit_stay_together(level):
    """A one-level shape whose collision is a twin of its own stays in the scene: without the Lua it would be hit unseen."""
    root, lv, objs = level
    os.rename(f"{lv}/art/shapes/houses/other_col.cdae", f"{lv}/art/shapes/houses/one_col.cdae")
    f = f"{lv}/main/MissionGroup/things/items.level.json"
    with open(f) as h:
        s = h.read()
    with open(f, "w") as h:
        h.write(s.replace("other_col", "one_col"))
    st = ps.stream_step(root)
    assert st["whole"] == 0 and any(o["shapeName"].endswith("/one.cdae") for o in _items(lv))


def test_the_loader_comes_along(level):
    root, lv, _ = level
    ps.stream_step(lv)                                               # the level folder itself: the same place
    for r in ps.LUA:
        with open(os.path.join(root, r), "rb") as a, open(os.path.join(ps.MOD, r), "rb") as b:
            assert a.read() == b.read()


def test_no_loader_no_split(level, monkeypatch, tmp_path):
    root, lv, objs = level
    monkeypatch.setattr(ps, "MOD", str(tmp_path / "nowhere"))
    with pytest.raises(OSError):
        ps.stream_step(root)
    assert _items(lv) == objs                                        # the scene is as it was


def test_twice_and_stopped_half_way(level):
    root, lv, _ = level
    ps.stream_step(root)
    first = _items(lv)
    assert ps.stream_step(root) == {"skipped": "already run"} and _items(lv) == first
    os.remove(f"{lv}/{ps.MARK}")
    with pytest.raises(RuntimeError):
        ps.stream_step(root)


def test_hard_linked_original_stays(level, tmp_path):
    root, lv, objs = level
    copy = str(tmp_path / "copy")
    shutil.copytree(os.path.join(root, "levels"), copy + "/levels", copy_function=os.link)
    ps.stream_step(copy)
    assert _items(lv) == objs and not os.path.exists(lv + "/stream")


def test_collision_only_and_odd_shapes_are_not_cut():
    P, T = _grid(4)
    d = cdae.decode(cdae.encode(P, T, collision_only=True))
    assert ps.sizes(d) == [2.0]                                      # its collision level is not a drawn one
