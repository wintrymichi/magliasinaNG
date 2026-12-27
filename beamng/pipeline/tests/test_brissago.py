"""The Brissago islands by hand (step brissago): the pieces build, stand in their place, the floors do not run into each other, and the
step does nothing elsewhere.

    python -m pytest beamng/pipeline/tests/test_brissago.py
"""
import os
import sys

import numpy as np
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("MAGLIASO_ROOT", HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import brissago  # noqa: E402
import brissago_kit as bk  # noqa: E402
import brissago_parco as parco  # noqa: E402
import case_kit as ck  # noqa: E402
import luoghi  # noqa: E402
import shapely  # noqa: E402
import zone_steps  # noqa: E402

CLASSES = [c for spec in brissago.GROUPS.values() for c in spec[0]]


@pytest.fixture(scope="module")
def built():
    out = []
    for parts, fill, _, _ in brissago.GROUPS.values():
        _, A = bk.textures(*fill)()
        for c in parts:
            b = c()
            b.m, b.d = ck.Mesh(b.F), ck.Mesh(b.F)
            b.build(A, lambda x, y: 197.0)
            out.append(b)
    return out


def _world(b, geom):
    return shapely.Polygon(b.F.W(*shapely.get_coordinates(geom).T, 0.0)[:, :2])


def test_every_piece_builds(built):
    for b in built:
        for mesh in (b.m, b.d):
            for p in mesh.parts.values():
                P, N = (np.array(p[k]).reshape(-1, 3) for k in (0, 1))
                assert np.isfinite(P).all() and np.isfinite(N).all(), type(b).__name__
                assert 180 < P[:, 2].min() and P[:, 2].max() < 225, type(b).__name__


def test_what_it_cuts_lies_in_the_place():
    U = shapely.unary_union([shapely.box(*q) for q in zone_steps.PLACES["brissago"]])
    for c in CLASSES:
        b = c()
        assert b.outline().is_valid and _world(b, b.outline().convex_hull).within(U), c.__name__


def test_the_floors_do_not_overlap():
    F = brissago.floors()
    for i, (a, za) in enumerate(F):
        assert a.is_valid
        for b, zb in F[:i]:
            assert a.intersection(b).area < 2.5, (za, zb)       # the wall of the villa on its terrace


def test_the_floors_stand_over_the_lake_and_the_dug_out_ground_under_it():
    assert all(z > bk.LAKE + 1.0 for _, z in brissago.floors())
    dry = shapely.unary_union([g for g, _ in brissago.floors()])
    for d in brissago.decks()[len(brissago.floors()):]:
        assert d.z(0.0, 0.0) < bk.LAKE
    for g in brissago.shallows():
        assert g.intersection(dry).area < 8.0


def test_the_palms_stand_on_the_islands_and_off_the_floors():
    floors = shapely.unary_union([g for g, _ in brissago.floors()][:-1])
    for x, y, h in parco.PALMS:
        p = shapely.Point(x, y)
        assert brissago.ISLAND.contains(p) and 4 < h < 10 and not floors.contains(p), (x, y)


def test_nothing_elsewhere(tmp_path, monkeypatch):
    monkeypatch.setattr(luoghi, "places", lambda kind: [])
    assert brissago.brissago_step(str(tmp_path)) is None and not os.listdir(tmp_path)


def test_nothing_on_a_level_that_has_it(tmp_path, monkeypatch):
    monkeypatch.setattr(luoghi, "places", lambda kind: [1])
    d = tmp_path / "levels" / brissago.LEVEL_NAME / "art" / "shapes"
    for g in brissago.GROUPS:
        (d / g).mkdir(parents=True)
    assert brissago.brissago_step(str(tmp_path)) is None and not os.listdir(d / "brissago_villa")
