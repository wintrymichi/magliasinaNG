"""The Walser village of Bosco Gurin by hand (step gurin): every piece builds, stands in its place and stays under its roof, and the step
does nothing elsewhere.

    python -m pytest beamng/pipeline/tests/test_gurin.py
"""
import json
import os
import sys

import numpy as np
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("MAGLIASO_ROOT", HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import case_kit as ck  # noqa: E402
import gurin  # noqa: E402
import gurin_case as gc  # noqa: E402
import gurin_chiesa as gh  # noqa: E402
import gurin_kit as gn  # noqa: E402
import luoghi  # noqa: E402
import shapely  # noqa: E402
import zone_steps  # noqa: E402
from airolo import Pictures, finestre, pack  # noqa: E402

HOUSES = [c for c in gc.CASE if hasattr(c, "N")]


@pytest.fixture(scope="module")
def built():
    rng, P = np.random.default_rng(1), Pictures()
    finestre(P, rng)
    gurin.pictures(P, rng)
    A, _ = pack(P)
    H = [(np.mean(h["poly"], 0), np.reshape(h["roof"], (-1, 3))[:, 2].min() - 3.4) for h in gn.GURIN.data()["case"].values()]
    C, Z = np.array([c for c, _ in H]), np.array([z for _, z in H])

    def g(x, y):
        """A slope that lies some 3.4 m under the eaves of the nearest house."""
        w = 1 / np.maximum(np.hypot(x - C[:, 0], y - C[:, 1]), 0.5) ** 3
        return float(w @ Z / w.sum())
    out = []
    for c in gurin.PARTS:
        b = c()
        b.m, b.d = ck.Mesh(b.F), ck.Mesh(b.F)
        b.build(A, g)
        out.append(b)
    return out


def test_what_it_cuts_lies_in_the_place():
    x0, y0, x1, y1 = zone_steps.PLACES["gurin"][0]
    for c in gurin.PARTS:
        b = c()
        P = b.F.W(*shapely.get_coordinates(b.outline()).T, 0.0)
        assert P[:, 0].min() > x0 and P[:, 1].min() > y0 and P[:, 0].max() < x1 and P[:, 1].max() < y1, c.__name__


def test_every_piece_builds(built):
    for b in built:
        for m in (b.m, b.d):
            for k in (0, 1):
                P = [np.array(p[k]).reshape(-1, 3) for p in m.parts.values()]
                assert not P or np.isfinite(np.concatenate(P)).all(), type(b).__name__
        P = np.concatenate([np.array(p[0]).reshape(-1, 3) for p in b.m.parts.values()])
        assert 1440 < P[:, 2].min() and P[:, 2].max() < 1562, type(b).__name__


def test_the_tower_stands_over_the_church(built):
    P = np.concatenate([np.array(p[0]).reshape(-1, 3) for p in built[0].m.parts.values()])
    top = P[P[:, 2] > 1517.0]
    assert np.hypot(*(top[:, :2] - gh.T0).T).max() < 4.0 and abs(top[:, 2].max() - 1529.5) < 0.6


def test_the_road_goes_through_the_stables(built):
    b = next(b for b in built if isinstance(b, gc.Stalle))
    (p, _, z0, t0), (q, _, z1, t1) = b.ways
    assert 5.0 < np.hypot(*(p - q)) < 9.0 and min(t0 - z0, t1 - z1) > 2.7


def test_no_wall_stands_through_its_roof():
    for c in HOUSES:
        b = c()
        for s in gc.gk.sides(gc.gk.ccw(b.P)):
            if s.L < 0.5:
                continue
            z = np.array([b.roof.near(s, t) for t in np.arange(0.1, s.L - 0.1, 0.1)], float)
            spike = (z[1:-1] - z[:-2] > 0.3) & (z[1:-1] - z[2:] > 0.3)
            assert not spike.any() and np.nanmax(z) < b.roof.T[..., 2].max() + 0.05, (b.N, s.a)


def test_every_house_has_its_look():
    P = [p for p in json.load(open(luoghi.PLACES))["places"] if p["kind"] == "gurin"]
    U = shapely.unary_union([luoghi.outline(p) for p in P]).buffer(0.2)
    case = gn.GURIN.data()["case"]
    for h in case.values():
        assert shapely.Polygon(h["poly"]).within(U)
    assert set(gc.TABLE) | gc.BY_HAND == {int(k) for k in case}


def test_nothing_elsewhere(tmp_path, monkeypatch):
    monkeypatch.setattr(luoghi, "places", lambda kind: [])
    assert gurin.gurin_step(str(tmp_path)) is None and not os.listdir(tmp_path)


def test_nothing_on_a_level_that_has_it(tmp_path, monkeypatch):
    monkeypatch.setattr(luoghi, "places", lambda kind: [1])
    d = tmp_path / "levels" / gurin.LEVEL_NAME / "art" / "shapes" / gurin.GROUP
    d.mkdir(parents=True)
    assert gurin.gurin_step(str(tmp_path)) is None and not os.listdir(d)
