"""mcd_locarno.py: the restaurant beside Locarno's station with its portal and shops (Ticino zone ti_m1_2)."""
import json
import os

import case_kit
import mcd_locarno as mcd
import numpy as np
import pytest
import shapely
import stazioni_kit
import zone_steps

DATI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "dati")
PIECES = (mcd.Restaurant, mcd.Portal, mcd.Shops)


@pytest.fixture(scope="module")
def atlas():
    return mcd.textures()[1]


def built(P, A):
    b = P()
    b.m, b.d = case_kit.Mesh(b.F), case_kit.Mesh(b.F)
    b.build(A, None)
    return b


def test_nothing_outside_its_zone(tmp_path, capsys):
    assert mcd.mcd_locarno_step(str(tmp_path)) == 0 and not list(tmp_path.iterdir())
    assert "nothing done" in capsys.readouterr().out


@pytest.mark.parametrize("P", PIECES)
def test_every_piece_builds_with_its_pictures(P, atlas):
    assert all(0 <= min(c) and max(c) <= 1 for c in atlas.cells.values())        # the first set ran over the atlas
    known = {m["name"].replace("mp_g_", "mp_kit_") for m in stazioni_kit.materials("g", "art/shapes/g")}
    b = built(P, atlas)
    assert set(b.m.parts) | set(b.d.parts) <= known | {mcd.PLASTER, case_kit.ROOF, case_kit.FLAT_MAT}
    for part in (*b.m.parts.values(), *b.d.parts.values()):
        assert np.isfinite(np.asarray(part[0], float)).all()


@pytest.mark.parametrize("P", PIECES)
def test_the_new_piece_lies_in_the_hole_of_the_old_one(P, atlas):
    """What is built reaches over its cut-out only by the cornice and the roof edges."""
    b = built(P, atlas)
    V = np.concatenate([np.asarray(p[0], float).reshape(-1, 3) for p in (*b.m.parts.values(), *b.d.parts.values())])
    x0, y0, x1, y1 = P.footprint().buffer(0.7).bounds
    assert (V[:, 0] > x0).all() and (V[:, 0] < x1).all() and (V[:, 1] > y0).all() and (V[:, 1] < y1).all()


def test_the_arches_fill_the_front():
    plan = mcd.bays(27.0, 0.45, 1.1)
    w = plan[0][1]
    assert len(plan) == 6 and abs(6 * w + 4 * 1.1 + 3 * 0.45 - 27.0) < 1e-9
    assert abs(plan[0][0] - w / 2 - 1.1) < 1e-9 and abs(plan[-1][0] + w / 2 + 1.1 - 27.0) < 1e-9
    assert mcd.SPRING + w / 2 < mcd.TOP - 0.3


def test_the_places_file_holds_the_footprints():
    places = json.load(open(os.path.join(DATI, "luoghi_ticino.json"), encoding="utf-8"))["places"]
    p = next(q for q in places if q["kind"] == mcd.GROUP)
    there = [shapely.Polygon(q) for q in (p["poly"], *p["more"])]
    for q, P in zip(there, PIECES):
        assert q.symmetric_difference(P.footprint()).area < 0.02 * q.area
    assert shapely.box(*zone_steps.PLACES[mcd.GROUP][0]).contains(shapely.union_all(there))


def test_no_tree_stands_in_the_arcades():
    for t in mcd.TREES:
        for P in PIECES:
            c = P().outline().intersection(shapely.box(-50, -0.5, 50, 50))
            assert not c.contains(shapely.Point(*P.F.uv(np.array(t))))
