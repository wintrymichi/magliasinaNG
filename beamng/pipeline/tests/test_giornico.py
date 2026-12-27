"""Giornico by hand (step giornico): the pieces stand in their place, the bridges join their banks without a step, the boat
way under them is free, and the step does nothing elsewhere.

    python -m pytest beamng/pipeline/tests/test_giornico.py
"""
import json
import os
import sys

import numpy as np
import shapely

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("MAGLIASO_ROOT", HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import giornico as gc  # noqa: E402
import giornico_ponti as gp  # noqa: E402
import luoghi  # noqa: E402
import zone_steps  # noqa: E402

LUOGHI = os.path.join(HERE, "..", "..", "dati", "luoghi_ticino.json")


def _in_level(b):
    return shapely.transform(b.outline(), lambda c: np.array([b.F.W(*p, 0.0)[:2] for p in c]))


def test_every_outline_in_the_place():
    box = shapely.box(*zone_steps.PLACES["giornico"][0])
    for p in gc.pieces():
        o = _in_level(p())
        assert o.is_valid and o.area > 1 and box.contains(o), p


def test_houses_are_kept_from_case_auto():
    places = [p for p in json.load(open(LUOGHI))["places"] if p["kind"] == "giornico"]
    kept = shapely.unary_union([luoghi.outline(p).buffer(0.5) for p in places])
    for p in gc.pieces():
        if not issubclass(p, gp.Ponte):
            c = _in_level(p()).centroid
            assert kept.contains(c), p


def test_bridges_can_be_walked_and_ridden():
    for p in gp.PIECES:
        b = p()
        u = np.arange(b.DECK[0][0], b.DECK[-1][0], 0.25)
        slope = np.diff(b.z(u)) / 0.25
        assert np.abs(slope).max() < 0.27, (p, slope)
        for a in b.ARCHES:                                          # the arch stays under the paving
            line = b.bow(a)
            ok = (line[:, 0] > u[0]) & (line[:, 0] < u[-1])
            assert (b.z(line[ok, 0]) - line[ok, 1]).min() > 0.3, p


def test_nothing_elsewhere(tmp_path, monkeypatch):
    monkeypatch.setattr(luoghi, "places", lambda kind=None: [])
    assert gc.giornico_step(str(tmp_path)) is None and not list(tmp_path.iterdir())
