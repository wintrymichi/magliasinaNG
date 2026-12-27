"""The church of Mogno and its village by hand (step mogno): the pieces build, stand in their place, the church is cut by the plane
of its roof, and the step does nothing elsewhere.

    python -m pytest beamng/pipeline/tests/test_mogno.py
"""
import json
import os
import sys

import numpy as np
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("MAGLIASO_ROOT", HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import case_kit as ck  # noqa: E402
import luoghi  # noqa: E402
import mogno  # noqa: E402
import mogno_case as mh  # noqa: E402
import mogno_chiesa as mc  # noqa: E402
import mogno_kit as mk  # noqa: E402
import shapely  # noqa: E402
import zone_steps  # noqa: E402
from airolo import Pictures, finestre, pack  # noqa: E402


@pytest.fixture(scope="module")
def built():
    rng, P = np.random.default_rng(1), Pictures()
    finestre(P, rng)
    P.put("porta", mogno.door())
    P.put("rimessa", mogno.shed())
    mh.pictures(P, rng)
    A, _ = pack(P)
    H = {}
    for n, h in mk.MOGNO.data()["case"].items():
        r = np.reshape(h["roof"], (-1, 3))
        H[n] = (np.mean(h["poly"], 0), r[:, 2].min() - 3.4)

    def g(x, y):
        """A slope that lies some 3.4 m under the eaves of the nearest house."""
        d = np.array([np.hypot(x - c[0], y - c[1]) for c, _ in H.values()])
        w = 1 / np.maximum(d, 0.5) ** 3
        return float(w @ [z for _, z in H.values()] / w.sum())
    out = []
    for c in mogno.PARTS:
        b = c()
        b.m, b.d = ck.Mesh(b.F), ck.Mesh(b.F)
        b.build(A, g)
        out.append(b)
    return out


def _points(mesh, mats=None):
    return np.concatenate([np.array(p[0]).reshape(-1, 3) for k, p in mesh.parts.items() if mats is None or k in mats])


def test_what_it_cuts_lies_in_the_place():
    x0, y0, x1, y1 = zone_steps.PLACES["mogno"][0]
    for c in mogno.PARTS:
        b = c()
        P = b.F.W(*shapely.get_coordinates(b.outline()).T, 0.0)
        assert P[:, 0].min() > x0 and P[:, 1].min() > y0 and P[:, 0].max() < x1 and P[:, 1].max() < y1


def test_every_piece_builds(built):
    for b in built:
        P = _points(b.m)
        assert np.isfinite(P).all() and 1155 < P[:, 2].min() and P[:, 2].max() < 1206, type(b).__name__
        N = np.concatenate([np.array(p[1]).reshape(-1, 3) for p in b.m.parts.values()])
        assert np.isfinite(N).all()


def test_the_dark_courses_end_under_the_marble(built):
    church = built[0]
    for mat in (mk.CORSI, mk.RIGATO):
        P = _points(church.m, [mat])
        u, _ = church.F.uv(P)
        assert (P[:, 2] <= mc.crown(u) + 1e-6).all()
    dark = _points(church.m, [mk.CORSI])
    k = (dark[:, 2] - mc.COURT) / mk.COURSE                       # each ends on top of a dark course, never within one
    top = dark[k > 1]
    assert np.allclose((top[:, 2] - mc.COURT) / mk.COURSE % 1, 0.69, atol=1e-6)


def test_the_floors_meet_and_do_not_overlap():
    s = mc.shapes()
    names = list(s)
    for i, a in enumerate(names):
        assert s[a].is_valid and s[a].geom_type == "Polygon"
        for b in names[:i]:
            assert s[a].intersection(s[b]).area < 0.05, (a, b)
    for a, b in (("court", "stairs"), ("stairs", "square"), ("court", "passage")):
        assert s[a].distance(s[b]) < 0.05


def test_the_square_lies_flush_with_the_road():
    p = mc.Piazza()
    p.ROAD = lambda x, y: 1183.4
    a, b = mc.uv((-16680.95, 48529.2), (-16685.05, 48504.7))
    for t in (0.1, 0.5, 0.9):
        assert abs(p.z(*(a + t * (b - a))) - 1183.415) < 0.01


def test_the_roofs_have_no_ridge_cap():
    for c in mh.CASE[:-1]:                                        # the last is the shed, whose roof is not the survey's
        b = c()
        assert len(b.roof.T) and covered(b.roof.T) > 0.9 * shapely.Polygon(b.P).area, c.__name__


def test_no_wall_stands_through_its_roof():
    for c in mh.CASE[:-1]:
        b = c()
        for s in mh.gk.sides(mh.gk.ccw(b.P)):
            if s.L < 0.5:
                continue
            x = np.arange(0.1, s.L - 0.1, 0.1)
            z = np.array([b.roof.near(s, t) for t in x], float)
            spike = (z[1:-1] - z[:-2] > 0.3) & (z[1:-1] - z[2:] > 0.3)
            assert not spike.any() and z.max() < b.roof.T[..., 2].max() + 0.05, (b.N, s.a)


def covered(T):
    return shapely.unary_union([shapely.Polygon(t[:, :2]).buffer(0.01) for t in T]).area


def test_places_name_every_house():
    P = [p for p in json.load(open(luoghi.PLACES))["places"] if p["kind"] == "mogno"]
    U = shapely.unary_union([luoghi.outline(p) for p in P]).buffer(0.2)
    for h in mk.MOGNO.data()["case"].values():
        assert shapely.Polygon(h["poly"]).within(U)
    assert set(mh.TABLE) == {int(k) for k in mk.MOGNO.data()["case"]} - {39}


def test_nothing_elsewhere(tmp_path, monkeypatch):
    monkeypatch.setattr(luoghi, "places", lambda kind: [])
    assert mogno.mogno_step(str(tmp_path)) is None and not os.listdir(tmp_path)


def test_nothing_on_a_level_that_has_it(tmp_path, monkeypatch):
    monkeypatch.setattr(luoghi, "places", lambda kind: [1])
    d = tmp_path / "levels" / mogno.LEVEL_NAME / "art" / "shapes" / mogno.GROUP
    d.mkdir(parents=True)
    assert mogno.mogno_step(str(tmp_path)) is None and not os.listdir(d)
