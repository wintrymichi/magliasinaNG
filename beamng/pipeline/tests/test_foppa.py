"""Alpe Foppa on Monte Tamaro by hand (step foppa): the church has its measured size, one can walk through it, every piece
stands in its place, every picture a sign asks for is there, the step does nothing elsewhere.

    python -m pytest beamng/pipeline/tests/test_foppa.py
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
import foppa  # noqa: E402
import foppa_case as case  # noqa: E402
import foppa_chiesa as fc  # noqa: E402
import foppa_kit as fk  # noqa: E402
import luoghi  # noqa: E402
import zone_steps  # noqa: E402

LUOGHI = os.path.join(HERE, "..", "..", "dati", "luoghi_ticino.json")
ALL = fc.CHIESA + case.CASE


def ground(x, y):
    """Good enough an alp: the ridge at the height of the walkway, the slope before the church, the hall below."""
    u, _ = fk.CHIESA.uv(np.array([[x, y, 0.0]]))
    return 1524.2 if float(u[0]) > -20 else 1530.0


def built(cls, A):
    b = cls()
    b.m, b.d = ck.Mesh(b.F), ck.Mesh(b.F)
    b.build(A, ground)
    return b


def points(*meshes):
    return np.concatenate([np.concatenate(p[0]).reshape(-1, 3) for m in meshes for p in m.parts.values() if p[0]])


@pytest.fixture(scope="module")
def pictures():
    mp = pytest.MonkeyPatch()
    mp.setattr(foppa.fk, "files_of", lambda A, rng, stone=True: {})
    yield {k: foppa.textures(v[2], 1996, *v[1])()[1] for k, v in foppa.GROUPS.items()}
    mp.undo()


def sheet(pictures, cls):
    return next(pictures[k] for k, v in foppa.GROUPS.items() if cls in v[0])


@pytest.mark.parametrize("cls", ALL, ids=lambda c: c.__name__)
def test_every_piece_is_drawn_inside_its_box(cls, pictures):
    b = built(cls, sheet(pictures, cls))
    P = points(b.m, b.d)
    assert np.isfinite(P).all()
    boxes = [shapely.box(*x).buffer(1.0) for x in zone_steps.PLACES["foppa"]]
    assert any(shapely.contains_xy(x, P[:, 0], P[:, 1]).all() for x in boxes)


def test_the_church_has_the_measured_size(pictures):
    b = built(fc.Cilindro, sheet(pictures, fc.Cilindro))
    P = points(b.m)
    u, v = b.F.uv(P)
    assert abs(np.abs(v).max() - fc.R) < 0.7                      # the cylinder with its spouts
    wall = P[np.abs(np.hypot(u, v) - fc.R) < 0.01]
    assert abs(wall[:, 2].max() - max(z for _, z in fc.RIM)) < 0.05 and P[:, 2].min() < 1520.0


def test_the_stairs_climb_evenly_to_the_landing():
    rise = (fc.LAND - fc.PLAZA) / fc.STEPS
    assert 0.14 < rise < 0.19
    assert fc.LAND + 2.2 < fc.DECK                                # room under the walkway


def test_the_arch_spans_the_square():
    a = fc.under_arch()
    assert a.bounds[3] < fc.DECK - 0.3                            # the walkway is over it
    assert a.bounds[2] <= fc.PIER + 1e-6


def test_upright_edges_of_a_wall_have_flat_courses():
    m = ck.Mesh(fk.CHIESA)
    fk.along(m, fk.PORFIDO, shapely.box(0, 1520, 10, 1524), -0.3, 0.3, fk.STONE)
    P, _, U, _ = (np.concatenate(x).reshape(-1, k) for x, k in zip(m.parts[fk.PORFIDO], (3, 3, 2, 4)))
    P, U = P.reshape(-1, 3, 3), U.reshape(-1, 3, 2)
    n = 0
    for p, t in zip(P, U):
        u, _ = fk.CHIESA.uv(p)
        if np.ptp(u) < 1e-3 and np.ptp(p[:, 2]) > 1.0:            # an end of the wall
            assert abs(np.ptp(t[:, 1]) * fk.gk.TILE.get(fk.PORFIDO, 4.0) - 4.0) < 1e-3
            n += 1
    assert n == 4


def test_the_places_cover_the_houses():
    d = json.load(open(LUOGHI, encoding="utf-8"))
    U = shapely.unary_union([Polygon(p["poly"]) for p in d["places"] if p["kind"] == "foppa"])
    for c in (case.Stazione, case.Ristorante, fc.Cilindro):
        o = Polygon([c().F.W(u, v, 0.0)[:2] for u, v in c().P])
        assert U.intersection(o).area > 0.6 * o.area, c.__name__


def test_nothing_is_done_elsewhere(monkeypatch, tmp_path):
    monkeypatch.setattr(luoghi, "places", lambda kind=None: [])
    assert foppa.foppa_step(str(tmp_path)) is None and not list(tmp_path.iterdir())
