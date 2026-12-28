"""The Gotthard Pass by hand (step gottardo): the pieces build, stand in their place, and the step does nothing elsewhere.

    python -m pytest beamng/pipeline/tests/test_gottardo.py
"""
import json
import os
import sys

import numpy as np
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("MAGLIASO_ROOT", HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import gottardo  # noqa: E402
import gottardo_kit as gk  # noqa: E402
import gottardo_rocce as gr  # noqa: E402
import luoghi  # noqa: E402
import render3d_models  # noqa: E402
import rock_faces  # noqa: E402
import zone_steps  # noqa: E402
from gottardo_case import CASE  # noqa: E402
from gottardo_dintorni import DINTORNI  # noqa: E402

LUOGHI = os.path.join(HERE, "..", "..", "dati", "luoghi_ticino.json")


def _in_level(cls):
    import shapely
    return shapely.affinity.translate(cls().outline(), *gk.ORIGIN)


@pytest.mark.parametrize("cls", CASE + DINTORNI, ids=lambda c: c.__name__)
def test_outline_in_the_place(cls):
    o = _in_level(cls)
    x0, y0, x1, y1 = zone_steps.PLACES["gottardo"][0]
    b = o.bounds
    assert o.is_valid and o.area > (1 if cls in CASE else 0)      # the monuments cut nothing of the old houses
    assert b[0] > x0 and b[1] > y0 and b[2] < x1 and b[3] < y1


def test_houses_do_not_stand_in_each_other():
    O = [(c.__name__, _in_level(c)) for c in CASE]
    for i, (a, p) in enumerate(O):
        for b, q in O[i + 1:]:
            assert p.intersection(q).area < 0.15 * min(p.area, q.area), (a, b)


def test_places_cover_the_houses():
    import shapely
    from shapely.geometry import Polygon
    d = json.load(open(LUOGHI))
    P = [p for v in d.values() if isinstance(v, list) for p in v if isinstance(p, dict) and p.get("kind") == "gottardo"]
    assert len(P) == 10
    U = shapely.unary_union([Polygon(p["poly"]).buffer(1.0) for p in P])
    for c in CASE:
        if c.__name__ != "Baite":                                 # the two huts are too small to need one
            o = _in_level(c)
            assert U.intersection(o).area > 0.6 * o.area, c.__name__


def test_nothing_elsewhere(tmp_path, monkeypatch):
    monkeypatch.setattr(luoghi, "places", lambda kind: [])
    assert gottardo.gottardo_step(str(tmp_path)) is None and not os.listdir(tmp_path)


def test_nothing_on_a_level_that_has_it(tmp_path, monkeypatch):
    monkeypatch.setattr(luoghi, "places", lambda kind: [1])
    d = tmp_path / "levels" / gottardo.LEVEL_NAME / "art" / "shapes" / gottardo.GROUP
    d.mkdir(parents=True)
    assert gottardo.gottardo_step(str(tmp_path)) is None and not os.listdir(d)


def test_rocks_data():
    d = json.load(open(gr.DATA))
    B = np.array(d["boulders"])
    assert len(d["slabs"]) > 1000 and len(B) > 2000 and (B[:, 2] > 0).all()
    assert (B[:, 0] > gr.BOX[0]).all() and (B[:, 0] < gr.BOX[2]).all() and (B[:, 1] > gr.BOX[1]).all() and (B[:, 1] < gr.BOX[3]).all()
    # one stone seen in two overlapping pictures is there once
    from scipy.spatial import cKDTree
    assert not cKDTree(B[:, :2]).query_pairs(0.3)


def test_renders_know_the_rocks():
    for name, (lo, hi, _) in rock_faces.MODELS.items():
        T, N, C = render3d_models.geometry(name)
        P = T.reshape(-1, 3)
        assert len(N) == len(C) == len(T) and np.isfinite(N).all()
        assert (np.ptp(P, 0) < 1.4 * (np.array(hi) - lo)).all() and (np.ptp(P, 0) > 0.6 * (np.array(hi) - lo)).all()


def test_a_lone_high_vertex_goes_under_and_an_islet_stays():
    import gottardo_laghi as gl

    class Ter:
        sq, names, lay = 1.5, ["Grass", "Mud"], np.zeros((60, 60), np.uint8)

        def window(self, box):
            Y, X = np.mgrid[0:60, 0:60] * 1.5
            H = np.full((60, 60), 10.0)
            H[20, 20] += 0.4
            H[35:42, 35:42] += 0.6
            return slice(None), slice(None), X, Y, H
    Ter.lay[5:55, 5:55] = 1
    (w, z, at), = gl.bodies(Ter(), None)[0]
    assert at == (slice(0, 60), slice(0, 60)) and z == 10.0 and w[20, 20] and not w[38, 38]
