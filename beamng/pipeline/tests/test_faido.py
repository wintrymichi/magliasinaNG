"""Faido by hand (step faido): the table fits the survey, walls stand where they were measured, the step does nothing elsewhere.

    python -m pytest beamng/pipeline/tests/test_faido.py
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
import airolo_paese as ap  # noqa: E402
import case_kit as ck  # noqa: E402
import faido  # noqa: E402
import faido_paese as fp  # noqa: E402
import luoghi  # noqa: E402
import zone_steps  # noqa: E402

LUOGHI = os.path.join(HERE, "..", "..", "dati", "luoghi_ticino.json")
DATA = fp.FAIDO.data()["case"]
BOX = zone_steps.PLACES["faido"][0]


def test_every_house_of_the_table_is_built_once():
    N = [c.N for c in fp.CASE]
    assert len(N) == len(set(N)) and set(fp.TABLE) <= set(N)
    assert all(str(n) in DATA for n in N)
    for wall, shut, front, ground, rest in fp.TABLE.values():
        assert all(c in ap.PIECES for c in ground.split()) and np.hypot(*front) > 0.9


@pytest.mark.parametrize("cls", fp.CASE, ids=lambda c: c.__name__)
def test_the_houses_lie_in_their_place(cls, monkeypatch):
    """Inside the box of the place, and nothing cut out of a neighbour that stays."""
    monkeypatch.setattr(fp.FAIDO, "made", {c.N for c in fp.CASE})
    o = shapely.affinity.translate(cls().outline(), *fp.FAIDO.origin)
    b = o.bounds
    assert o.is_valid and b[0] > BOX[0] and b[1] > BOX[1] and b[2] < BOX[2] and b[3] < BOX[3]
    kept = shapely.unary_union([Polygon(q["poly"]).buffer(0) for k, q in DATA.items() if int(k) not in fp.FAIDO.made and int(k) != 9])
    assert o.intersection(kept).area < 0.5


def test_walls_stand_under_the_roof():
    """The outline of the survey is the edge of the roof: the walls lie inside it, and the roof gets no second overhang there."""
    n = 0
    for c in fp.CASE:
        q = DATA[str(c.N)]
        if "wall" in q:
            U, P = Polygon(q["poly"]).buffer(0.1), Polygon(q["wall"])
            assert P.is_valid and P.difference(U).area < 0.1 and P.area > 0.6 * U.area, c.N
            h = c()
            assert Polygon(h.P).area == pytest.approx(P.area, rel=0.01) and h.roof.eaves is not None
            n += 1
    assert n > 40


def test_places_cover_the_houses():
    d = json.load(open(LUOGHI, encoding="utf-8"))
    U = shapely.unary_union([Polygon(p["poly"]).buffer(1.0) for p in d["places"] if p["kind"] == "faido"])
    for c in fp.CASE:
        o = Polygon(DATA[str(c.N)]["poly"]).buffer(0)
        assert U.intersection(o).area > 0.95 * o.area, c.N


def test_pictures_and_drawing(monkeypatch):
    """Every sign and window the table names is in the atlas, and the houses draw on flat ground."""
    monkeypatch.setattr(ap.gk, "files_of", lambda A, rng: {})
    out = faido.textures()
    A = next(q for q in (out if isinstance(out, tuple) else (out,)) if hasattr(q, "cells"))
    names = set()
    for *_, o in fp.TABLE.values():
        names |= {q[0] for q in o.get("sign", ())} | ({o["hang"]} if "hang" in o else set()) | set(o.get("cells", ()))
    assert names <= set(A.cells)
    special = [c for c in fp.CASE if c.N not in fp.TABLE]
    for c in special + [c for c in fp.CASE if c.N in fp.TABLE][::6]:
        b = c()
        b.m, b.d = ck.Mesh(b.F), ck.Mesh(b.F)
        low = float(b.roof.T[..., 2].min()) - 9.0
        b.build(A, lambda x, y, z=low: z)
        assert b.m.parts, c.__name__
        for P, *_ in b.m.parts.values():
            assert np.isfinite(np.asarray(P, float)).all(), c.__name__


def test_nothing_elsewhere_and_nothing_twice(tmp_path, monkeypatch):
    monkeypatch.setattr(luoghi, "places", lambda kind: [])
    assert faido.faido_step(str(tmp_path)) is None and not os.listdir(tmp_path)
    monkeypatch.setattr(luoghi, "places", lambda kind: [1])
    (tmp_path / "levels" / faido.LEVEL_NAME / "art" / "shapes" / faido.GROUP).mkdir(parents=True)
    assert faido.faido_step(str(tmp_path)) is None
