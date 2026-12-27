"""Manno by hand (step manno): the tables fit the survey, the flat roofs are whole, nothing stands on a lane, the step does nothing elsewhere.

    python -m pytest beamng/pipeline/tests/test_manno.py
"""
import json
import os
import sys

import numpy as np
import pytest
import shapely
from shapely.geometry import Point, Polygon

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("MAGLIASO_ROOT", HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import airolo_paese as ap  # noqa: E402
import case_kit as ck  # noqa: E402
import luoghi  # noqa: E402
import manno  # noqa: E402
import manno_cantonale as mc  # noqa: E402
import manno_paese as mp  # noqa: E402
import manno_strada as ms  # noqa: E402
import zone_steps  # noqa: E402

LUOGHI = os.path.join(HERE, "..", "..", "dati", "luoghi_ticino.json")
DATA = mp.MANNO.data()["case"]
HOUSES = [*mc.CASE, *mp.CASE]
BOX = zone_steps.PLACES["manno"][0]


def luoghi_places():
    with open(LUOGHI, encoding="utf-8") as f:
        return json.load(f)["places"]


def test_every_house_is_built_once():
    N = [c.N for c in HOUSES]
    assert len(N) == len(set(N)) and set(mc.BLOCKS) | set(mp.TABLE) <= set(N) and all(str(n) in DATA for n in N)
    for wall, shut, front, ground, rest in mp.TABLE.values():
        assert all(c in ap.PIECES for c in ground.split()) and np.hypot(*front) > 0.9


def test_houses_lie_in_their_place():
    """Inside the box of the place, listed in luoghi_ticino.json, and nothing cut out of a neighbour that stays."""
    with pytest.MonkeyPatch.context() as mk:
        mk.setattr(mp.MANNO, "made", {c.N for c in HOUSES})
        kept = shapely.unary_union([Polygon(q["poly"]).buffer(0) for k, q in DATA.items() if int(k) not in mp.MANNO.made])
        U = shapely.unary_union([Polygon(p["poly"]).buffer(1.0) for p in luoghi_places() if p["kind"] == "manno"])
        for c in HOUSES:
            o = shapely.affinity.translate(c().outline(), *mp.MANNO.origin)
            b, p = o.bounds, Polygon(DATA[str(c.N)]["poly"]).buffer(0)
            assert o.is_valid and b[0] > BOX[0] and b[1] > BOX[1] and b[2] < BOX[2] and b[3] < BOX[3], c.N
            assert o.intersection(kept).area < 0.5 and U.intersection(p).area > 0.95 * p.area, c.N


def test_flat_roofs_are_whole():
    """No hole beside a lift shaft, no plane of a steep sliver carried on up into the air."""
    for c in mc.CASE:
        b = c()
        G = shapely.unary_union([Polygon(t[:, :2]).buffer(0.01) for t in b.roof.T])
        z, old = b.roof.T[..., 2], np.asarray(DATA[str(c.N)]["roof"]).reshape(-1, 3)[:, 2]
        assert Polygon(b.P).difference(G).area < 1.0 and old.min() - 1.0 < z.min() and z.max() < old.max() + 0.3, c.N


def test_things_stand_beside_the_road():
    """The middle of Via Cantonale at some places (level x, y): totems and flag poles keep 6 m from it."""
    way = shapely.geometry.MultiLineString([[(3763, 4059), (3787, 4113)], [(3682, 3845), (3668, 3793), (3655, 3745)], [(4082, 4584), (4100, 4618), (4120, 4662), (4131, 4699), (4139, 4737), (4148, 4790)],
                                            [(3933, 4397), (3956, 4423), (3994, 4466), (4004, 4478)], [(4148, 4790), (4165, 4905)]])
    for q in [*ms.TOTEMS.values(), *ms.FLAGS, ms.POST]:
        assert way.distance(Point(q[:2])) > 6.0, q[:2]
        assert all(not Polygon(h["poly"]).buffer(0).contains(Point(q[:2])) for h in DATA.values()), q[:2]


@pytest.fixture(scope="module")
def atlas():
    with pytest.MonkeyPatch.context() as mk:
        mk.setattr(manno.gk, "files_of", lambda A, rng: {})
        mk.setattr(manno.ap, "beton", lambda rng: None)
        for k in ("mattoni", "doghe"):
            mk.setattr(manno, k, lambda rng: None)
        return manno.textures()[1]


def test_pictures_and_drawing(atlas):
    """Every picture the tables name is in the atlas; houses of each kind and the small things draw."""
    names = {q[0] for *_, o in mp.TABLE.values() for q in o.get("sign", ())} | {t[-1] for t in ms.TOTEMS.values()}
    for q in mc.BLOCKS.values():
        names |= {x[1] for x in q.get("sign", ())} | set(q["win"]["cells"]) | set(q["ground"][2]) - {"muro"}
        names |= {c for _, f in q.get("by", ()) for c in f["cells"]} | {c for d in q.get("doors", ()) for c in d[1]}
    assert names <= set(atlas.cells)
    for c in [mc.Rivofarm, *mc.CASE[::9], *mp.CASE[::12], mp.SanRocco, *ms.CASE]:
        b = c()
        b.m, b.d = ck.Mesh(b.F), ck.Mesh(b.F)
        low = float(b.roof.T[..., 2].min()) - 9.0 if b.N is not None else 300.0
        b.build(atlas, lambda x, y, z=low: z)
        assert b.m.parts, c.__name__
        for P, *_ in b.m.parts.values():
            assert np.isfinite(np.asarray(P, float)).all(), c.__name__


def test_nothing_elsewhere_and_nothing_twice(tmp_path, monkeypatch):
    monkeypatch.setattr(luoghi, "places", lambda kind: [])
    assert manno.manno_step(str(tmp_path)) is None and not os.listdir(tmp_path)
    monkeypatch.setattr(luoghi, "places", lambda kind: [1])
    (tmp_path / "levels" / manno.LEVEL_NAME / "art" / "shapes" / manno.GROUP).mkdir(parents=True)
    assert manno.manno_step(str(tmp_path)) is None
