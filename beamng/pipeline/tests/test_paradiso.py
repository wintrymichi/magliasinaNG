"""Paradiso and Monte San Salvatore by hand (steps san_salvatore and paradiso): the pieces stand in their place, every
picture a sign or a window asks for is there, the platforms keep clear of the trains, the steps do nothing elsewhere.

    python -m pytest beamng/pipeline/tests/test_paradiso.py
"""
import json
import os
import sys

import numpy as np
import pytest
import shapely
from shapely.geometry import Polygon

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("MAGLIASO_ROOT", HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import case_kit as ck  # noqa: E402
import luoghi  # noqa: E402
import paradiso  # noqa: E402
import paradiso_riva as riva  # noqa: E402
import salvatore_kit as sv  # noqa: E402
import san_salvatore  # noqa: E402
import zone_steps  # noqa: E402

LUOGHI = os.path.join(HERE, "..", "..", "dati", "luoghi_ticino.json")
STEPS = {"san_salvatore": san_salvatore.GROUPS, "paradiso": paradiso.GROUPS}
ALL = [(step, group, c) for step, G in STEPS.items() for group, spec in G.items() for c in spec[0]]


def ground(x, y):
    """Good enough a mountain: the track's height behind the lower station, the lake front before it."""
    if y > -20:
        return 272.8
    if y < -1500:
        return 883.0
    if 5945 < x < 6110 and y > -215:
        return 302.0
    return sv.on_line(y, sv.LINE if y > -815 else sv.LINE2)[1] - 0.5


@pytest.fixture(scope="module")
def pictures():
    have = {}

    def of(fill, seed=1):
        if fill not in have:
            have[fill] = san_salvatore.packed(seed, *fill)
        return have[fill]
    return of


@pytest.mark.parametrize("step,group,cls", ALL, ids=[c.__name__ for _, _, c in ALL])
def test_every_piece_is_drawn_inside_its_box(step, group, cls, pictures):
    b = cls()
    b.m, b.d = ck.Mesh(b.F), ck.Mesh(b.F)
    b.build(pictures(STEPS[step][group][1]), ground)
    P = np.concatenate([np.concatenate(p[0]).reshape(-1, 3) for m in (b.m, b.d) for p in m.parts.values() if p[0]])
    assert np.isfinite(P).all()
    boxes = [shapely.box(*q).buffer(15.0) for q in zone_steps.PLACES[step]]
    assert any(shapely.contains_xy(q, P[:, 0], P[:, 1]).all() for q in boxes)


def test_the_platforms_keep_clear_of_the_trains():
    """At least 0.9 m from the outer rail and no higher than 0.6 m over it, all along the bend."""
    R = np.array(riva.RAILS)
    for c in (riva.Nord, riva.Sud):
        P, n, z = riva.edge(c.NORTH, *c.X)
        rail = shapely.LineString(np.stack([R[:, 0] - 6020.0, R[:, 1 if c.NORTH else 2] + 155.0], 1))
        d = shapely.distance(rail, shapely.points(P + n * c.NEAR))
        assert d.min() > 0.9
        assert (z - np.interp(P[:, 0] + 6020.0, R[:, 0], R[:, 3])).max() < 0.6


def test_no_boat_lies_in_a_jetty():
    J = [shapely.LineString(j) for j in riva.JETTIES]
    b = riva.Barche()
    b.m, b.d = ck.Mesh(b.F), ck.Mesh(b.F)
    b.build(san_salvatore.packed(1, *paradiso.GROUPS["paradiso_riva"][1]), ground)
    P = np.concatenate([np.concatenate(p[0]).reshape(-1, 3) for p in b.d.parts.values()])
    assert min(j.distance(q) for j in J for q in shapely.points(P[::7, :2])) > 0.25


def test_the_places_cover_the_houses():
    d = json.load(open(LUOGHI, encoding="utf-8"))
    for step, G in STEPS.items():
        U = shapely.unary_union([Polygon(p["poly"]) for p in d["places"] if p["kind"] == step])
        for c in (c for spec in G.values() for c in spec[0] if len(c.P)):
            o = shapely.affinity.translate(Polygon(c.P), *c.F.W(0.0, 0.0, 0.0)[:2]).buffer(0)
            if c.F.T[0] > 0.999:
                assert U.intersection(o).area > 0.9 * o.area, c.__name__


@pytest.mark.parametrize("step", (san_salvatore.salvatore_step, paradiso.paradiso_step))
def test_nothing_is_done_elsewhere(step, monkeypatch, tmp_path):
    monkeypatch.setattr(luoghi, "places", lambda kind=None: [])
    assert step(str(tmp_path)) is None and not list(tmp_path.iterdir())


def test_no_real_company_is_named():
    """Company names are parodies (michi): the real ones stay out of the drawn signs."""
    for f in ("paradiso_figure.py", "salvatore_figure.py"):
        text = open(os.path.join(HERE, "..", f), encoding="utf-8").read()
        for name in ('"UBS', "SBB", '"HOTEL VICTORIA', '"EDEN', "Mantegazza", "Montesansalvatore.ch"):
            assert name not in text, (f, name)
