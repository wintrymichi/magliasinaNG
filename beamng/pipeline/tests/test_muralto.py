"""Round the station of Locarno by hand (step muralto): the houses are there once and in their place, every picture they name exists, nothing twice.

    python -m pytest beamng/pipeline/tests/test_muralto.py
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
import muralto  # noqa: E402
import muralto_case as mc  # noqa: E402
import zone_steps  # noqa: E402
from muralto_kit import MURALTO  # noqa: E402

LUOGHI = os.path.join(HERE, "..", "..", "dati", "luoghi_ticino.json")
DATA = MURALTO.data()["case"]
BOX = zone_steps.PLACES["muralto"][0]


@pytest.fixture(autouse=True)
def made(monkeypatch):
    monkeypatch.setattr(MURALTO, "made", {c.N for c in mc.CASE})


def places():
    with open(LUOGHI, encoding="utf-8") as f:
        return json.load(f)["places"]


def test_houses_once_and_in_their_place():
    """Inside the box, listed in luoghi_ticino.json, nothing cut out of a neighbour that stays, nothing on another place made by hand."""
    N = [c.N for c in mc.CASE]
    assert len(N) == len(set(N)) == 30 and set(mc.ROWS) <= set(N) and all(str(n) in DATA for n in N)
    kept = shapely.unary_union([Polygon(q["poly"]).buffer(0) for k, q in DATA.items() if int(k) not in N])
    U = shapely.unary_union([Polygon(p["poly"]).buffer(1.0) for p in places() if p["kind"] == "muralto"])
    others = shapely.unary_union([Polygon(p["poly"]).buffer(0) for p in places() if p["kind"] in ("mcd_locarno", "madonna_sasso", "locarno")])
    for c in mc.CASE:
        o = shapely.affinity.translate(c().outline(), *MURALTO.origin)
        b, p = o.bounds, Polygon(DATA[str(c.N)]["poly"]).buffer(0)
        assert o.is_valid and b[0] > BOX[0] and b[1] > BOX[1] and b[2] < BOX[2] and b[3] < BOX[3], c.N
        assert o.intersection(kept).area < 0.5 and U.intersection(p).area > 0.95 * p.area and others.intersection(p).area < 0.5, c.N


@pytest.fixture(scope="module")
def atlas():
    with pytest.MonkeyPatch.context() as mk:
        mk.setattr(muralto.gk, "files_of", lambda A, rng: {})
        mk.setattr(muralto.ap, "beton", lambda rng: None)
        for k in ("mattoni", "doghe"):
            mk.setattr(muralto, k, lambda rng: None)
        return muralto.textures()[1]


def test_every_house_draws(atlas):
    """Every picture is in the atlas (a missing one raises), no number is infinite, no house is more than 25,000 triangles."""
    for c in mc.CASE:
        b = c()
        b.m, b.d = ck.Mesh(b.F), ck.Mesh(b.F)
        low = float(np.median(b.roof.T[..., 2])) - 15.0
        b.build(atlas, lambda x, y, z=low: z)
        assert b.m.parts, c.__name__
        P = [np.asarray(q[0], float) for m in (b.m, b.d) for q in m.parts.values()]
        assert all(np.isfinite(p).all() for p in P) and sum(len(p) for p in P) < 25000, c.__name__


def test_no_name_is_cut_off(monkeypatch):
    """The ink of every cut-out name keeps off the left and right edge of its picture ("OLD MILD WES")."""
    cut, wide = muralto.cut, []

    def look(text, w, h, *a, **k):
        im = cut(text, w, h, *a, **k)
        x0, _, x1, _ = im.getchannel("A").getbbox()
        wide.extend([text] if x0 < 1 or x1 > im.size[0] - 1 else [])
        return im
    monkeypatch.setattr(muralto, "cut", look)
    muralto.signs(muralto.airolo.Pictures(), np.random.default_rng(1))
    assert not wide


def test_nothing_elsewhere_and_nothing_twice(tmp_path, monkeypatch):
    monkeypatch.setattr(zone_steps, "here", lambda *a, **k: False)
    assert muralto.muralto_step(str(tmp_path)) is None and not os.listdir(tmp_path)
    monkeypatch.setattr(zone_steps, "here", lambda *a, **k: True)
    (tmp_path / "levels" / muralto.LEVEL_NAME / "art" / "shapes" / muralto.GROUP).mkdir(parents=True)
    assert muralto.muralto_step(str(tmp_path)) is None
