"""Via Zurigo at Lugano by hand (steps via_zurigo, via_zurigo_tunnel): the houses are there once and in their place, every picture they name exists, the
street's things stand off the lanes, the tube leaves room for a lorry.

    python -m pytest beamng/pipeline/tests/test_via_zurigo.py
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
import via_zurigo as vz  # noqa: E402
import via_zurigo_case as zc  # noqa: E402
import via_zurigo_strada as zs  # noqa: E402
import via_zurigo_tunnel as vt  # noqa: E402
import zone_steps  # noqa: E402
from via_zurigo_kit import ZURIGO  # noqa: E402

DATA = ZURIGO.data()["case"]
BOX = zone_steps.PLACES["via_zurigo"][0]


@pytest.fixture(autouse=True)
def made(monkeypatch):
    monkeypatch.setattr(ZURIGO, "made", {c.N for c in zc.HOUSES})


def test_houses_once_and_in_their_place():
    """Inside the box, listed in luoghi_ticino.json with their old outlines (case_auto and citta leave them alone), on no neighbour that stays; each in one group."""
    N = [c.N for c in zc.HOUSES]
    assert len(N) == len(set(N)) == 82 and set(zc.ROWS) <= set(N) and all(str(n) in DATA for n in N)
    with open(os.path.join(HERE, "..", "..", "dati", "luoghi_ticino.json"), encoding="utf-8") as f:
        P = json.load(f)["places"]
    U = shapely.unary_union([Polygon(p["poly"]).buffer(1.0) for p in P if p["kind"] == "via_zurigo"])
    kept = shapely.unary_union([Polygon(q["poly"]).buffer(0) for k, q in DATA.items() if int(k) not in N])
    for c in zc.HOUSES:
        p = shapely.affinity.translate(c().outline(), *ZURIGO.origin)
        b = p.bounds
        assert p.is_valid and b[0] > BOX[0] and b[1] > BOX[1] and b[2] < BOX[2] and b[3] < BOX[3], c.N
        assert p.intersection(kept).area < 0.5 and p.difference(U).area < 0.05 * p.area, c.N
        assert sum(bool(mine(c.N)) for mine in vz.PARTS.values()) == 1, c.N


@pytest.fixture(scope="module")
def atlas():
    with pytest.MonkeyPatch.context() as mk:
        mk.setattr(vz.gk, "files_of", lambda A, rng: {})
        mk.setattr(vz.ap, "beton", lambda rng: None)
        for k in ("mattoni", "doghe"):
            mk.setattr(vz, k, lambda rng: None)
        return vz.textures()[1]


def drawn(b, A):
    b.m, b.d = ck.Mesh(b.F), ck.Mesh(b.F)
    low = float(np.median(b.roof.T[..., 2])) - 15.0 if getattr(b, "roof", None) else 300.0
    b.build(A, lambda x, y: low)
    P = [np.asarray(q[0], float) for m in (b.m, b.d) for q in m.parts.values()]
    assert P and all(np.isfinite(p).all() for p in P), b.N
    return sum(len(p) for p in P)


def test_everything_draws(atlas):
    """Every picture is in the atlas (a missing one raises), no number is infinite, no house is more than 30,000 triangles."""
    for c in [*zc.HOUSES, *(s for g in zs.STREET.values() for s in g)]:
        assert drawn(c(), atlas) < 30000, c.N


def test_no_name_is_cut_off(monkeypatch):
    cut, wide = vz.cut, []

    def look(text, w, h, *a, **k):
        im = cut(text, w, h, *a, **k)
        x0, _, x1, _ = im.getchannel("A").getbbox()
        wide.extend([text] if x0 < 1 or x1 > im.size[0] - 1 else [])
        return im
    monkeypatch.setattr(vz, "cut", look)
    vz.signs(vz.airolo.Pictures(), np.random.default_rng(1))
    assert not wide


def test_heights_come_from_the_level(monkeypatch):
    """A street built 0.4 m higher takes its railings, boards and gantry with it; without a surface near them the tables' own heights hold."""
    class Up:
        def __init__(self, root, box):
            pass

        def near(self, x, y, z):
            return z + 0.4
    monkeypatch.setattr(zs, "Floors", Up)
    monkeypatch.setattr(zs, "LEVEL", {})
    p = zs.points()[0]
    assert zs.h(p) == p[2]
    assert zs.measure("") == pytest.approx(0.4) and zs.h(p) == pytest.approx(p[2] + 0.4)


def test_tunnel():
    """4.5 m of height over the whole carriageway (6.9 m) and nothing of the tube nearer; the holes and banks: inside the tube only."""
    q = Polygon(vt.section())
    assert q.contains(shapely.box(-3.45, 0, 3.45, 4.5)) and q.is_valid
    A = vt.textures()[1]
    for c in (vt.Tubo, vt.PortaleOvest):
        assert drawn(c(), A) < 8000
    z = vt.Tubo.FLOOR[0] + vt.Tubo.FLOOR[1] * 30.0
    P = np.array([vt.FRAME.W(30.0, v, z + h) for v, h in ((0, 3.0), (0, 7.0), (6.2, 1.0), (5.0, 1.0))])
    assert vt.in_tube(P).tolist() == [True, False, False, True]
    sliver = np.array([[vt.FRAME.W(30.0, 0, z - 4), vt.FRAME.W(30.05, 0, z - 4), vt.FRAME.W(30.0, 0, z + 40)]])      # its centre is above the tube
    assert vt.banks(sliver).all() and not vt.in_tube(sliver.mean(1)).any()


def test_nothing_elsewhere_and_nothing_twice(tmp_path, monkeypatch):
    for mod, step, g in ((vz, vz.via_zurigo_step, "via_zurigo"), (vt, vt.via_zurigo_tunnel_step, "via_zurigo_tunnel")):
        root = tmp_path / g
        root.mkdir()
        monkeypatch.setattr(zone_steps, "here", lambda *a, **k: False)
        assert step(str(root)) is None and not os.listdir(root)
        monkeypatch.setattr(zone_steps, "here", lambda *a, **k: True)
        (root / "levels" / mod.LEVEL_NAME / "art" / "shapes" / g).mkdir(parents=True)
        assert step(str(root)) is None
