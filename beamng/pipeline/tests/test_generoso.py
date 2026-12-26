"""The top of Monte Generoso by hand (step generoso): the pieces stand in their place and fit each other, every picture a sign
or a window asks for is there, the step does nothing elsewhere.

    python -m pytest beamng/pipeline/tests/test_generoso.py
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
import generoso  # noqa: E402
import generoso_dintorni as gd  # noqa: E402
import generoso_fiore as gf  # noqa: E402
import generoso_kit as gg  # noqa: E402
import luoghi  # noqa: E402
import zone_steps  # noqa: E402

LUOGHI = os.path.join(HERE, "..", "..", "dati", "luoghi_ticino.json")
ALL = gf.FIORI + gd.DINTORNI + gd.VETTA + gd.ANTENNA


def flat_ground(x, y):
    """Good enough a mountain: the plaza is higher than the station, the summit higher still."""
    return 1699.7 if y > -6600 else 1612.0 if y > -6813 and x < 11800 else 1601.0


def built(cls, A):
    b = cls()
    b.m, b.d = ck.Mesh(b.F), ck.Mesh(b.F)
    b.build(A, flat_ground)
    return b


def points(*meshes):
    return np.concatenate([np.concatenate(p[0]).reshape(-1, 3) for m in meshes for p in m.parts.values() if p[0]])


@pytest.fixture(scope="module")
def pictures():
    mp = pytest.MonkeyPatch()
    mp.setattr(generoso.gg, "files_of", lambda A, rng: {})
    yield generoso.textures()[1]
    mp.undo()


@pytest.mark.parametrize("cls", ALL, ids=lambda c: c.__name__)
def test_every_piece_is_drawn_inside_its_box(cls, pictures):
    P = points(*(lambda b: (b.m, b.d))(built(cls, pictures)))
    assert np.isfinite(P).all()
    boxes = [shapely.box(*b).buffer(1.0) for b in zone_steps.PLACES["generoso"]]
    assert any(shapely.contains_xy(b, P[:, 0], P[:, 1]).all() for b in boxes)


def test_the_tower_has_the_measured_size(pictures):
    b = built(gf.Fiore, pictures)
    P = points(b.m)
    u, v = b.F.uv(P)
    assert abs(P[:, 2].max() - 1621.85) < 0.1                     # the vents on the eastern tower
    r = np.hypot(u, v)[u < 8.0]
    assert abs(r.max() - np.hypot(gf.KNEE[0] + 0.05, gf.HALF)) < 0.2       # the knees of the petals
    assert abs(u.max() - gf.BLOCK[0]) < 0.2


def test_the_petals_leave_room_for_the_glass():
    for i in range(1, 7):
        a, b = gf.pt(i, gf.R_IN, gf.HALF), gf.pt(i + 1, gf.R_IN, -gf.HALF)
        assert 2.5 < np.hypot(*np.subtract(a, b)) < 3.0
        assert gf.petal(i, gf.R_IN, 14.25).intersection(gf.petal(i + 1, gf.R_IN, 14.25)).area < 1e-6


def test_the_stairs_go_from_the_station_to_the_terrace(pictures):
    b = gf.Terrazza()
    b.m, b.d = ck.Mesh(b.F), ck.Mesh(b.F)
    b.g = lambda u, v: flat_ground(*b.F.W(u, v, 0.0)[:2])
    b.stairs(b.m, b.d)
    P, n = (np.concatenate(b.m.parts[gg.CONCRETE][k]).reshape(-1, 3) for k in (0, 1))
    z = np.unique(P[n[:, 2] > 0.9][:, 2].round(3))
    assert z[0] < 1601.6 and abs(z[-1] - (gf.DECK - 0.35)) < 1e-3 and np.diff(z).max() < 0.2


def test_the_trains_stand_side_by_side():
    F = [t.F for t in (gd.TRENO_1, gd.TRENO_2)]
    body = [Polygon([f.W(u, v, 0.0)[:2] for u, v in ((-6, -1.25), (30, -1.25), (30, 1.25), (-6, 1.25))]) for f in F]
    assert body[0].distance(body[1]) > 0.2


def test_the_places_cover_the_houses():
    d = json.load(open(LUOGHI, encoding="utf-8"))
    U = shapely.unary_union([Polygon(p["poly"]) for p in d["places"] if p["kind"] == "generoso"])
    for c in (gd.Deposito, gd.Cappella, gd.Foresteria, gd.CasaLunga, gd.Fienile):
        o = Polygon([c().F.W(u, v, 0.0)[:2] for u, v in c().P])
        assert U.intersection(o).area > 0.6 * o.area, c.__name__


def test_nothing_is_done_elsewhere(monkeypatch, tmp_path):
    monkeypatch.setattr(luoghi, "places", lambda kind=None: [])
    assert generoso.generoso_step(str(tmp_path)) is None and not list(tmp_path.iterdir())


def test_plants_go_only_where_the_floors_are(tmp_path, monkeypatch):
    f = tmp_path / "levels" / generoso.LEVEL_NAME / "forest"
    f.mkdir(parents=True)
    rows = [{"pos": [*gg.CENTRE, 1601.0], "type": "a"}, {"pos": [11600.0, -6700.0, 1500.0], "type": "a"}]
    (f / "a.forest4.json").write_text("".join(json.dumps(r) + "\n" for r in rows))
    assert gg.clear_plants(str(tmp_path), generoso.floors()) == 1
    assert json.loads((f / "a.forest4.json").read_text())["pos"][0] == 11600.0
