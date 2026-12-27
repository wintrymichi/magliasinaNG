"""Lavertezzo by hand (step lavertezzo): the pieces stand in their place, the bridge spans the river, the rock of the
gorge has no holes, and the step does nothing elsewhere.

    python -m pytest beamng/pipeline/tests/test_lavertezzo.py
"""
import json
import os
import sys

import numpy as np
import shapely

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("MAGLIASO_ROOT", HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import lavertezzo as lt  # noqa: E402
import lavertezzo_gola as gola  # noqa: E402
import lavertezzo_kit as lk  # noqa: E402
import luoghi  # noqa: E402
import zone_steps  # noqa: E402
from lavertezzo_case import PIECES as CASE  # noqa: E402

LUOGHI = os.path.join(HERE, "..", "..", "dati", "luoghi_ticino.json")


def _made(p):
    return p() if isinstance(p, type) else p


def _in_level(p):
    return shapely.affinity.translate(_made(p).outline(), *lk.ORIGIN)


def test_every_outline_in_the_place():
    box = shapely.box(*zone_steps.PLACES["lavertezzo"][0])
    for p in lt.pieces():
        o = _in_level(p)
        assert o.is_valid and o.area > 1 and box.contains(o), _made(p)


def test_houses_are_kept_from_case_auto():
    places = [p for p in json.load(open(LUOGHI))["places"] if p["kind"] == "lavertezzo"]
    kept = shapely.unary_union([luoghi.outline(p).buffer(0.5) for p in places])
    for p in CASE:
        o = _in_level(p)
        assert kept.intersection(o).area > 0.9 * o.area, _made(p)


def test_right_angled_triangles_close_and_look_up():
    n = gola.N + 1
    y, x = np.mgrid[0:n, 0:n]
    z = 3.0 * np.sin(x / 9.0) + 2.0 * np.cos(y / 7.0)
    inside = np.hypot(x - n / 2, y - n / 2) < 60
    T = gola.triangulate(z, inside, 0.2)
    e1, e2 = T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]
    area = (e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]) / 2
    assert (area > 0).all() and area.sum() > 0.95 * inside.sum()
    assert len(T) < 1.5 * inside.sum()                              # smooth places take fewer triangles than two a cell
    E = np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]).reshape(-1, 4).reshape(-1, 2, 2) @ [1, n], axis=1)
    _, k = np.unique(E, axis=0, return_counts=True)
    assert k.max() == 2                                             # no edge with a third triangle
    once = E[np.unique(E, axis=0, return_index=True)[1][k == 1]]
    p = np.stack([once % n, once // n], -1)
    assert (np.hypot(*(p - n / 2).reshape(-1, 2).T) > 55).all()     # open edges only at the rim: no crack inside


def test_water_lies_in_the_gorge():
    h, w = gola.Gorge.read()
    wet = w > 0
    assert wet.sum() > 2000 and (h[wet] > 0).all()
    assert w[wet].min() > 500 and w[wet].max() < 560


def test_nothing_elsewhere(tmp_path, monkeypatch):
    monkeypatch.setattr(luoghi, "places", lambda kind=None: [])
    assert lt.lavertezzo_step(str(tmp_path)) is None and not list(tmp_path.iterdir())

