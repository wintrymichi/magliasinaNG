"""perf_joints takes out only the walls between two paved pieces of the finest level.

    python tests/test_perf_joints.py        (or pytest)
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("MAGLIASO_ROOT", HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import cdae  # noqa: E402
import perf_joints  # noqa: E402


def _pieces(boxes):
    """Paved rectangles (x0, x1, z) 10 m long, each with a skirt 0.5 m deep under its four sides."""
    P, T, N = [], [], []

    def quad(q, n):
        k = len(P)
        P.extend(q), N.extend([n] * 4), T.extend([[k, k + 1, k + 2], [k, k + 2, k + 3]])
    for x0, x1, z in boxes:
        c = [(x0, 0), (x1, 0), (x1, 10), (x0, 10)]
        quad([(*p, z) for p in c], (0, 0, 1))
        for i in range(4):
            (ax, ay), (bx, by) = c[i], c[(i + 1) % 4]
            ln = np.hypot(bx - ax, by - ay)
            quad([(ax, ay, z - 0.5), (bx, by, z - 0.5), (bx, by, z), (ax, ay, z)], ((by - ay) / ln, (ax - bx) / ln, 0))
    n = len(P)
    return dict(positions=np.array(P, float), tris=np.array(T), tri_materials=np.zeros(len(T), int),
                normals=np.array(N, float), uvs=np.zeros((n, 2)), colors=np.full((n, 4), 255, np.uint8))


def test_pier_stays():
    """The sides of a pier whose head is under the deck are no joint; a skirt at the same place, on a slope too, is."""
    def wall(top, height, rise=0.0):
        P = np.array([(-9, -9, 0), (9, -9, 9 * rise), (9, 9, 9 * rise), (-9, 9, 0),
                      (0, -2, top - height), (0, 2, top - height), (0, 2, top), (0, -2, top)], float)
        P[:, 2] = np.where(np.arange(8) < 4, P[:, 1] * rise, P[:, 2] + P[:, 1] * rise)
        T = np.array([[0, 1, 2], [0, 2, 3], [4, 5, 6], [4, 6, 7]])
        return perf_joints.in_joint(P, T, np.zeros(4, bool), np.ones(4, bool))[2:].tolist()
    assert wall(-0.0005, 0.5) == [True, True]
    assert wall(-0.0005, 0.5, 0.3) == [True, True]
    assert wall(-0.6, 20.0) == [False, False]
    assert wall(-0.0005, 3.0) == [False, False]


def _walls(p, level, x):
    """How many triangles stand on the plane at x."""
    d = cdae.read(p)
    a = cdae.mesh_arrays(d["meshes"][level])
    return int((np.abs(a["verts"][a["indices"]].reshape(-1, 3, 3)[:, :, 0] - x) < 1e-4).all(1).sum())


def _level(tmp, boxes, stages=None):
    lv = os.path.join(str(tmp), "levels", perf_joints.LEVEL_NAME)
    b = os.path.join(lv, "art", "shapes", "roads")
    os.makedirs(b), os.makedirs(os.path.join(lv, "main"))
    p = os.path.join(b, "road_m3_+00_+00.cdae")
    d = _pieces(boxes)
    with open(p, "wb") as f:
        f.write(cdae.encode_details([(350, d), (70, d)], ["mp_road_asphalt"]))
    with open(os.path.join(b, "main.materials.json"), "w") as f:
        json.dump({"mp_road_asphalt": dict({"name": "mp_road_asphalt", "class": "Material", "Stages": [{}]},
                                           **(stages or {}))}, f)
    return p


def test_joints(tmp_path, monkeypatch):
    monkeypatch.setattr(perf_joints, "MIN_GAIN", 1)
    # 0-5 | 5-9 level: joint. 9 | 9-14 is 5 cm lower: a step. 14 | 14-14.1 | 14.1-: a sliver, then nothing
    p = _level(tmp_path, [(0, 5, 0), (5, 9, 0), (9, 14, -.05), (14, 14.1, -.05), (20, 25, 0)])
    old = cdae.read(p)
    st = perf_joints.joints_step(str(tmp_path))
    new = cdae.read(p)
    assert _walls(p, 0, 5) == 0
    assert _walls(p, 0, 9) == 2                    # the wall of the higher piece stays, the lower piece's goes
    assert _walls(p, 0, 14) == 2                   # beside a sliver it stays; the sliver's own goes
    assert [_walls(p, 0, x) for x in (0, 14.1, 20, 25)] == [2, 2, 2, 2]        # outer walls
    assert new["meshes"][1] == old["meshes"][1]                                # the far level, bit for bit
    assert (st["triangles_before"], st["triangles_after"]) == (50, 42)
    with open(p, "rb") as f:
        one = f.read()
    assert "skipped" in perf_joints.joints_step(str(tmp_path))
    with open(p, "rb") as f:
        assert f.read() == one


def test_see_through_neighbour(tmp_path, monkeypatch):
    monkeypatch.setattr(perf_joints, "MIN_GAIN", 1)
    p = _level(tmp_path, [(0, 5, 0), (5, 9, 0)], {"translucent": True})
    perf_joints.joints_step(str(tmp_path))
    assert _walls(p, 0, 5) == 4


if __name__ == "__main__":
    import pytest
    sys.exit(pytest.main([__file__, "-q"]))
