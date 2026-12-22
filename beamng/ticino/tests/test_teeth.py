"""teeth.py (the terrain's teeth and saw at the wall feet, lowered in the slice) and the two-sided roof materials
of the base (region.two_sided_roofs)."""
import os
import sys
import types

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import teeth  # noqa: E402

N, SQ, Z0, MAXH = 64, 1.5, 300.0, 100.0


def _q(h):
    return np.clip(np.round((h - Z0) / MAXH * 65535.0), 0, 65535).astype(np.uint16)


def _terrain(h):
    return teeth.Terrain(_q(h), Z0, MAXH, 0.0, 0.0, SQ)


def _wall(row):
    """Foot samples of a wall along y = row * SQ - 0.75 facing -y (outward normal (0, -1)), foot at 310."""
    x = np.arange(5.0, (N - 5) * SQ, 0.25)
    P = np.c_[x, np.full(len(x), row * SQ - 0.75), np.full(len(x), 310.0)]
    O = np.tile([0.0, -1.0], (len(x), 1))
    return P, O


def test_saw_finds_the_teeth_in_front_of_a_wall():
    h = np.full((N, N), 310.0)
    h[30:, :] = 314.0                         # behind the wall: the terrace
    h[28, 10:50:2] = 312.5                    # every second vertex of the row in front: the sawn smear
    P, _ = _wall(30)
    ids, op = teeth.saw(_terrain(h), P)
    want = {28 * N + c for c in range(10, 50, 2)}
    assert want <= set(ids.tolist())
    k = np.searchsorted(ids, sorted(want))
    assert np.all(np.abs(op[k] - 310.0) < 0.01)  # down to the bed
    assert not any(r >= 30 for r in (ids // N))  # the terrace stays: wider than the opening


def test_saw_leaves_far_and_flat_ground():
    h = np.full((N, N), 310.0)
    h[5, 5] = 315.0                            # a spike 30 m from any wall: not ours
    P, _ = _wall(30)
    ids, _ = teeth.saw(_terrain(h), P)
    assert len(ids) == 0


def test_solve_lowers_a_hump_at_the_foot():
    h = np.full((N, N), 310.0)
    h[30:, :] = 314.0
    h[29, :] = 312.0                           # the row just in front of the foot stands 2 m up the wall
    P, O = _wall(30)
    ids, ub = teeth.solve(_terrain(h), P, O)
    rows = set((ids // N).tolist())
    assert 29 in rows
    assert np.all(ub[ids // N == 29] < 311.0)


def test_lower_forest_follows_the_ground():
    h = np.full((N, N), 310.0)
    h[20:25, 20:25] = 312.0
    h1 = h.copy()
    h1[20:25, 20:25] = 310.0
    s = types.SimpleNamespace(H=_q(h1), z0=Z0, maxh=MAXH, tb={"position": [0.0, 0.0]},
                              grid=types.SimpleNamespace(sq=SQ))
    on = [0, 22 * SQ, 22 * SQ, 312.0, 0, 1]   # a bush standing on the lowered ground
    up = [0, 22 * SQ, 22 * SQ, 320.0, 0, 1]   # an item 8 m over it (on a roof): stays
    far = [0, 5.0, 5.0, 310.0, 0, 1]
    tiles = {(0, 0): [on, up, far]}
    assert teeth.lower_forest(_q(h), s, tiles) == 1
    assert abs(on[3] - 310.0) < 0.01 and up[3] == 320.0 and far[3] == 310.0


def test_roof_materials_two_sided():
    import region
    mats = {"art/shapes/buildings/main.materials.json": {
        "bld_roof_flat": {"name": "bld_roof_flat", "Stages": [{}]},
        "bld_plaster": {"name": "bld_plaster", "doubleSided": True},
        "bld_openings": {"name": "bld_openings"}}}
    assert region.two_sided_roofs(mats) == 1
    d = mats["art/shapes/buildings/main.materials.json"]
    assert d["bld_roof_flat"]["doubleSided"] and d["bld_roof_flat"]["invertBackFaceNormals"]
    assert "doubleSided" not in d["bld_openings"]
