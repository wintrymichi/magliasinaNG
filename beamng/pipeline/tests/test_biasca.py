"""Biasca by hand (step biasca): the table fits the survey, walls stand where they were measured, the step does nothing elsewhere.

    python -m pytest beamng/pipeline/tests/test_biasca.py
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
import airolo_kit as ak  # noqa: E402
import airolo_misure as am  # noqa: E402
import airolo_paese as ap  # noqa: E402
import biasca  # noqa: E402
import biasca_paese as bp  # noqa: E402
import case_kit as ck  # noqa: E402
import luoghi  # noqa: E402
import zone_steps  # noqa: E402

LUOGHI = os.path.join(HERE, "..", "..", "dati", "luoghi_ticino.json")
DATA = bp.BIASCA.data()["case"]
BOX = zone_steps.PLACES["biasca"][0]


def test_every_house_of_the_table_is_built_once():
    N = [c.N for c in bp.CASE]
    assert len(N) == len(set(N)) and set(bp.TABLE) <= set(N)
    assert all(str(n) in DATA for n in N)
    for wall, shut, front, ground, rest in bp.TABLE.values():
        assert all(c in ap.PIECES for c in ground.split()) and np.hypot(*front) > 0.9


@pytest.mark.parametrize("cls", bp.CASE, ids=lambda c: c.__name__)
def test_the_houses_lie_in_their_place(cls, monkeypatch):
    """Inside the box of the place, and nothing cut out of a neighbour that stays."""
    monkeypatch.setattr(bp.BIASCA, "made", {c.N for c in bp.CASE})
    o = shapely.affinity.translate(cls().outline(), *bp.BIASCA.origin)
    b = o.bounds
    assert o.is_valid and b[0] > BOX[0] and b[1] > BOX[1] and b[2] < BOX[2] and b[3] < BOX[3]
    kept = shapely.unary_union([Polygon(q["poly"]).buffer(0) for k, q in DATA.items() if int(k) not in bp.BIASCA.made and int(k) != 9])
    assert o.intersection(kept).area < 0.5


def test_walls_stand_under_the_roof():
    """The outline of the survey is the edge of the roof: the walls lie inside it, and the roof gets no second overhang there."""
    n = 0
    for c in bp.CASE:
        q = DATA[str(c.N)]
        if "wall" in q:
            U, P = Polygon(q["poly"]).buffer(0.1), Polygon(q["wall"])
            assert P.is_valid and P.difference(U).area < 0.1 and P.area > 0.6 * U.area, c.N
            h = c()
            assert Polygon(h.P).area == pytest.approx(P.area, rel=0.01) and h.roof.eaves is not None
            n += 1
    assert n > 40


def test_walls_are_found_behind_the_eaves():
    """A house of 10 x 8 m whose long side stands 0.8 m behind the edge of its roof."""
    U = shapely.box(0, 0, 10, 8)
    ring = [(0, 0.8), (10, 0.8), (10, 8), (0, 8)]
    W = []
    for (a, b), (c, d) in zip(ring, ring[1:] + ring[:1]):
        W += [[(a, b, 0), (c, d, 0), (c, d, 6)], [(a, b, 0), (c, d, 6), (a, b, 6)]]
    P = am.walls(U, np.array(W, float), 3.0)
    assert P.bounds == pytest.approx((0, 0.8, 10, 8), abs=0.03) and P.area == pytest.approx(72, abs=0.5)
    assert am.walls(shapely.box(0, 0.8, 10, 8), np.array(W, float), 3.0).area == pytest.approx(72, abs=0.01)


def test_no_overhang_in_a_plane_that_climbs_outwards():
    s = ak.Survey([[(0, 0, 0), (4, 0, 0), (0, 4, 6)]], over=0.5)
    assert s.reach(np.array([2.0, 0.0]), np.array([0.0, -1.0]), (0, 1.5)) == 0.5
    assert s.reach(np.array([2.0, 0.0]), np.array([0.0, 1.0]), (0, 1.5)) == 0.0


def test_places_cover_the_houses():
    d = json.load(open(LUOGHI, encoding="utf-8"))
    U = shapely.unary_union([Polygon(p["poly"]).buffer(1.0) for p in d["places"] if p["kind"] == "biasca"])
    for c in bp.CASE:
        o = Polygon(DATA[str(c.N)]["poly"]).buffer(0)
        assert U.intersection(o).area > 0.95 * o.area, c.N


def test_pictures_and_drawing(monkeypatch):
    """Every sign and window the table names is in the atlas, and the houses draw on flat ground."""
    monkeypatch.setattr(ap.gk, "files_of", lambda A, rng: {})
    out = biasca.textures()
    A = next(q for q in (out if isinstance(out, tuple) else (out,)) if hasattr(q, "cells"))
    names = set()
    for *_, o in bp.TABLE.values():
        names |= {q[0] for q in o.get("sign", ())} | ({o["hang"]} if "hang" in o else set()) | set(o.get("cells", ()))
    assert names <= set(A.cells)
    special = [c for c in bp.CASE if c.N not in bp.TABLE]
    for c in special + [c for c in bp.CASE if c.N in bp.TABLE][::6]:
        b = c()
        b.m, b.d = ck.Mesh(b.F), ck.Mesh(b.F)
        low = float(b.roof.T[..., 2].min()) - 9.0
        b.build(A, lambda x, y, z=low: z)
        assert b.m.parts, c.__name__
        for P, *_ in b.m.parts.values():
            assert np.isfinite(np.asarray(P, float)).all(), c.__name__


def test_nothing_elsewhere_and_nothing_twice(tmp_path, monkeypatch):
    monkeypatch.setattr(luoghi, "places", lambda kind: [])
    assert biasca.biasca_step(str(tmp_path)) is None and not os.listdir(tmp_path)
    monkeypatch.setattr(luoghi, "places", lambda kind: [1])
    (tmp_path / "levels" / biasca.LEVEL_NAME / "art" / "shapes" / biasca.GROUP).mkdir(parents=True)
    assert biasca.biasca_step(str(tmp_path)) is None
