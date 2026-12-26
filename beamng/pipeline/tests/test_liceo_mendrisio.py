"""liceo_mendrisio.py: the Liceo cantonale of Mendrisio by hand (Ticino zone ti_1_m2)."""
import json
import os

import cadenazzo_kit
import case_kit
import liceo_mendrisio as lm
import numpy as np
import pytest
import shapely
import zone_steps

DATI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "dati")


@pytest.fixture(scope="module")
def atlas():
    return lm.textures()[1]


def built(b, A):
    q = lm.edificio(b[0], b[1], 342.0, 372.0, b[2])()
    q.m, q.d = case_kit.Mesh(q.F), case_kit.Mesh(q.F)
    q.build(A, None)
    return q


def test_nothing_outside_mendrisio(tmp_path, capsys):
    assert lm.liceo_step(str(tmp_path)) == 0 and not list(tmp_path.iterdir())
    assert "nothing done" in capsys.readouterr().out


def test_pictures_fit_the_atlas(atlas):
    assert all(0 <= min(c) and max(c) <= 1 for c in atlas.cells.values())


@pytest.mark.parametrize("b", lm.BUILDINGS, ids=[b[0] for b in lm.BUILDINGS])
def test_every_building_stands_in_what_it_cuts(b, atlas):
    """Known materials, no broken number, all of it over the outline whose old pieces go (a wall outside it would stand in
    the old house)."""
    q = built(b, atlas)
    known = {m["name"].replace("mp_g_", "mp_kit_") for m in cadenazzo_kit.materials("g", "art/shapes/g")} | {"mp_hard_asphalt"}
    assert set(q.m.parts) | set(q.d.parts) <= known
    P = np.concatenate([np.asarray(p[0], float).reshape(-1, 3) for x in (q.m, q.d) for p in x.parts.values()])
    assert np.isfinite(P).all()
    u, v = q.F.uv(P)
    assert shapely.contains_xy(q.outline().buffer(1.0), u, v).all()
    assert P[:, 2].min() > 342 and P[:, 2].max() < 372


def test_the_ground_floor_of_the_main_block_is_open(atlas):
    """A car gets under it between the pillars: nothing solid between the floor and 2.6 m over it."""
    q = built(lm.BUILDINGS[0], atlas)
    P = np.concatenate([np.asarray(p[0], float).reshape(-1, 3, 3) for p in q.m.parts.values()])
    u, v = q.F.uv(P)
    lane = (u.min(1) < 6.5) & (u.max(1) > -1) & (v.max(1) < -11) & (v.min(1) > -16.5)
    z = P[..., 2]
    assert not (lane & (z.max(1) > 349.6) & (z.min(1) < 352.15)).any()


def test_the_places_file_holds_the_footprints():
    p = next(q for q in json.load(open(os.path.join(DATI, "luoghi_ticino.json"), encoding="utf-8"))["places"] if q["kind"] == "liceo_mendrisio")
    there = shapely.union_all([shapely.Polygon(q) for q in (p["poly"], *p["more"])])
    want = shapely.union_all(lm.footprints())
    assert there.symmetric_difference(want).area < 0.02 * want.area
    assert shapely.box(*zone_steps.PLACES["liceo_mendrisio"][0]).contains(want)
