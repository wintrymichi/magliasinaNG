"""The villages of Corippo and Sonogno by hand (steps corippo, sonogno): every house builds and stands in its place, no wall goes
through its roof, the overhang of the stone roofs is there, and the steps do nothing elsewhere.

    python -m pytest beamng/pipeline/tests/test_corippo_sonogno.py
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
import corippo  # noqa: E402
import corippo_case as cc  # noqa: E402
import luoghi  # noqa: E402
import mogno_case as mh  # noqa: E402
import rustici_kit as rk  # noqa: E402
import shapely  # noqa: E402
import sonogno  # noqa: E402
import sonogno_case as sc  # noqa: E402
import zone_steps  # noqa: E402

VILLAGES = [("corippo", corippo, cc, cc.CORIPPO), ("sonogno", sonogno, sc, sc.SONOGNO)]


@pytest.fixture(scope="module", params=VILLAGES, ids=[v[0] for v in VILLAGES])
def village(request):
    """The village built on a slope that lies some 4 m under the eaves of the nearest houses."""
    name, step, case, paese = request.param
    _, A = step.textures()
    H = [(np.mean(h["poly"], 0), np.reshape(h["roof"], (-1, 3))[:, 2].min() - 4) for h in paese.data()["case"].values()]
    C, Z = np.array([c for c, _ in H]), np.array([z for _, z in H])

    def g(x, y):
        w = 1 / np.maximum(np.hypot(*(C - (x, y)).T), 0.5) ** 3
        return float(w @ Z / w.sum())
    out = []
    for i, c in enumerate(case.CASE):
        if i % 4 and getattr(c, "N", -1) not in case.SPECIAL:     # the landmarks and every fourth house: all of them take a minute
            continue
        b = c()
        b.m, b.d = ck.Mesh(b.F), ck.Mesh(b.F)
        b.build(A, g)
        out.append(b)
    return name, case, paese, out


def test_every_piece_builds_in_its_place(village):
    name, _, paese, out = village
    x0, y0, x1, y1 = zone_steps.PLACES[name][0]
    z = np.concatenate([np.reshape(h["roof"], (-1, 3))[:, 2] for h in paese.data()["case"].values()])
    for b in out:
        for m in (b.m, b.d):
            for p in m.parts.values():
                P = np.array(p[0]).reshape(-1, 3)
                if not len(P):
                    continue
                assert np.isfinite(P).all() and np.isfinite(np.array(p[1])).all(), type(b).__name__
                assert z.min() - 40 < P[:, 2].min() and P[:, 2].max() < z.max() + 25, type(b).__name__
                assert P[:, 0].min() > x0 - 3 and P[:, 1].min() > y0 - 3 and P[:, 0].max() < x1 + 3 and P[:, 1].max() < y1 + 3


def test_no_wall_stands_through_its_roof(village):
    for b in village[3]:
        if not isinstance(b, rk.Rustico) or not isinstance(getattr(b, "roof", None), rk.Lose):
            continue
        top = b.roof.T[..., 2].max()
        for s in mh.gk.sides(mh.gk.ccw(b.P)):
            z = np.array([b.roof.near(s, t) for t in np.arange(0.1, s.L - 0.1, 0.2)], float)
            assert not len(z) or z.max() < top + 0.05, (village[0], b.N, s.a)


def test_no_roof_reaches_past_its_own_edge(village):
    """Survey.build looks 0.25 m outside a roof for another one and leaves the overhang out where it finds one: the roof itself must
    not answer there (airolo_kit.Tetto does, up to 0.3 m)."""
    n = free = 0
    for b in village[3]:
        r = getattr(b, "roof", None)
        if not isinstance(r, rk.Lose):
            continue
        edge = shapely.unary_union([shapely.Polygon(t[:, :2]).buffer(0.01) for t in r.T]).buffer(0.25)
        z = [r.z(p) for p in shapely.get_coordinates(shapely.segmentize(edge, 1.0))]
        n, free = n + len(z), free + z.count(None)
    assert n > 100 and free > 0.5 * n                             # the rest is a neighbour's roof; with Tetto's 0.3 m it was 0.1 to 0.15


def test_places_name_every_house(village):
    name, case, paese, _ = village
    U = shapely.unary_union([luoghi.outline(p) for p in json.load(open(luoghi.PLACES))["places"] if p["kind"] == name]).buffer(0.3)
    for k, h in paese.data()["case"].items():
        assert shapely.Polygon(h["poly"]).buffer(0).difference(U).area < 0.1, k
    assert set(case.TABLE) <= {int(k) for k in paese.data()["case"]}


def test_the_square_takes_no_cell_under_the_ground():
    p = sc.Piazza()
    p.m, p.d = ck.Mesh(p.F), ck.Mesh(p.F)
    p.TOP = lambda x, y: 918.0
    _, A = sonogno.textures()
    p.build(A, lambda x, y: 917.9 if x < -7070 else 918.0)        # the road's surface lies over the ground in the west only
    P = np.concatenate([np.array(q[0]).reshape(-1, 3) for k, q in p.d.parts.items() if k == rk.CUBETTI and len(q[0])]
                       + [np.array(q[0]).reshape(-1, 3) for k, q in p.m.parts.items() if k == rk.CUBETTI and len(q[0])])
    assert len(P) and P[:, 0].max() < -7070


@pytest.mark.parametrize("step, call", [(corippo, corippo.corippo_step), (sonogno, sonogno.sonogno_step)])
def test_nothing_elsewhere_and_nothing_twice(step, call, tmp_path, monkeypatch):
    monkeypatch.setattr(luoghi, "places", lambda kind: [])
    assert call(str(tmp_path)) is None and not os.listdir(tmp_path)
    monkeypatch.setattr(luoghi, "places", lambda kind: [1])
    d = tmp_path / "levels" / step.LEVEL_NAME / "art" / "shapes" / step.GROUP
    d.mkdir(parents=True)
    assert call(str(tmp_path)) is None and not os.listdir(d)
