"""Airolo by hand (steps airolo and airolo_portale): the table fits the survey, the houses stand in their place, the steps
do nothing elsewhere.

    python -m pytest beamng/pipeline/tests/test_airolo.py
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
import airolo  # noqa: E402
import airolo_kit as ak  # noqa: E402
import airolo_paese as ap  # noqa: E402
import airolo_portale  # noqa: E402
import airolo_stazione as st  # noqa: E402
import case_kit as ck  # noqa: E402
import luoghi  # noqa: E402
import zone_steps  # noqa: E402
from airolo_dintorni import DINTORNI  # noqa: E402

LUOGHI = os.path.join(HERE, "..", "..", "dati", "luoghi_ticino.json")
VILLAGE = ap.CASE + st.STAZIONE


def _in_level(cls):
    return shapely.affinity.translate(cls().outline(), *ak.ORIGIN)


def test_every_house_of_the_table_is_built_once():
    N = [c.N for c in VILLAGE if c.N is not None]
    assert len(N) == len(set(N)) and set(ap.TABLE) <= set(N)
    assert all(str(n) in ak.data()["case"] for n in N)
    assert set(ap.BLOCKS) <= set(ap.TABLE)
    for wall, shut, front, ground, rest in ap.TABLE.values():
        assert all(c in ap.PIECES for c in ground.split()) and np.hypot(*front) > 0.9


@pytest.mark.parametrize("cls", VILLAGE, ids=lambda c: c.__name__)
def test_the_village_lies_in_its_place(cls):
    o = _in_level(cls)
    x0, y0, x1, y1 = zone_steps.PLACES["airolo"][0]
    b = o.bounds
    assert o.is_valid and b[0] > x0 and b[1] > y0 and b[2] < x1 and b[3] < y1


def test_the_surroundings_of_the_portal_lie_in_their_place():
    x0, y0, x1, y1 = zone_steps.PLACES["airolo_portale"][0]
    for c in DINTORNI:
        b = _in_level(c).bounds
        assert b[0] > x0 and b[1] > y0 and b[2] < x1 and b[3] < y1, c.__name__


def test_a_house_leaves_its_neighbours_alone(monkeypatch):
    """What is cut out of the level never reaches into a house that is not made by hand."""
    monkeypatch.setattr(ak, "MADE", set(ap.TABLE) | {422, 372})
    monkeypatch.setattr(ap, "MADE", ak.MADE)
    kept = shapely.unary_union([Polygon(q["poly"]) for k, q in ak.data()["case"].items() if int(k) not in ak.MADE])
    for c in VILLAGE:
        if c.N is not None or getattr(c, "KEY", None):
            assert _in_level(c).intersection(kept).area < 0.5, c.__name__


def test_every_side_of_every_house_has_its_wall():
    """The survey's roof can end inside the outline: the wall under it stands all the same (Bar Simone had no front)."""
    for c in VILLAGE:
        if issubclass(c, ap.House):
            b = c()
            for s in ap.gk.sides(b.P):
                shape = b.roof.under(s, 1120.0)
                assert shape is not None and shape.is_valid and shape.area > 0.9 * 15.0 * s.L, (c.__name__, s.L)


def test_places_cover_the_houses():
    d = json.load(open(LUOGHI, encoding="utf-8"))
    U = shapely.unary_union([Polygon(p["poly"]).buffer(1.0) for p in d["places"] if p["kind"] == "airolo"])
    for n in ap.TABLE:
        o = Polygon(ak.data()["case"][str(n)]["poly"])
        assert U.intersection(o).area > 0.95 * o.area, n


def test_pictures_and_drawing(monkeypatch):
    """Every sign and window the table names is in the atlas, and the houses draw on flat ground."""
    monkeypatch.setattr(airolo.gk, "files_of", lambda A, rng: {})
    monkeypatch.setattr(airolo.ap, "beton", lambda rng: None)      # the tiling textures take seconds and are tested by eye
    _, A = airolo.textures()
    names = {p[3] for p in ap.PIECES.values() if p[3]} | {"anta", "fin_p", "portafin", "fin_r", "fin_r2", "fin_b", "fin_t"}
    for *_, o in ap.TABLE.values():
        names |= {q[0] for q in o.get("sign", ())} | ({o["hang"]} if "hang" in o else set())
    assert names <= set(A.cells)
    assert A.im.size == (2048, 2048)
    for c in [*ap.CASE[::9], *st.STAZIONE]:                       # all of them take 14 s
        b = c()
        b.m, b.d = ck.Mesh(b.F), ck.Mesh(b.F)
        low = float(b.roof.T[..., 2].min()) - 9.0 if hasattr(b, "roof") else 1141.0
        b.build(A, lambda x, y, z=low: z)
        if c is not st.Fantasma:
            assert b.m.parts, c.__name__
            for P, *_ in b.m.parts.values():
                assert np.isfinite(np.asarray(P, float)).all(), c.__name__


def test_risers_stand_between_two_roofs():
    """A tall flat roof beside a low one: one wall between them, looking to the low one."""
    q = lambda u0, u1, z: [[(u0, 0, z), (u1, 0, z), (u1, 4, z)], [(u0, 0, z), (u1, 4, z), (u0, 4, z)]]
    s = ak.Survey(q(0, 5, 10.0) + q(5, 9, 6.0))
    (w,) = s.risers()
    assert w.L == pytest.approx(4.0) and w.n[0] == pytest.approx(1.0)
    x0, z0, x1, z1 = s.between(w).bounds
    assert z1 == pytest.approx(10.0) and z0 == pytest.approx(5.75)


@pytest.mark.parametrize("step", [airolo.airolo_step, airolo.portale_step])
def test_nothing_elsewhere_and_nothing_twice(step, tmp_path, monkeypatch):
    monkeypatch.setattr(luoghi, "places", lambda kind: [])
    assert step(str(tmp_path)) is None and not os.listdir(tmp_path)
    monkeypatch.setattr(luoghi, "places", lambda kind: [1])
    for g in (airolo.GROUP, airolo.PORTALE):
        (tmp_path / "levels" / airolo.LEVEL_NAME / "art" / "shapes" / g).mkdir(parents=True)
    assert step(str(tmp_path)) is None


def test_no_portal_without_the_two_mouths(tmp_path, monkeypatch):
    monkeypatch.setattr(luoghi, "places", lambda kind: [1])
    monkeypatch.setattr(airolo_portale, "mouths", lambda root: [])
    assert airolo.portale_step(str(tmp_path)) is None and not os.listdir(tmp_path)
