"""The arena of Ambrì and the old aerodrome by hand (step ambri): the pieces build, stand in their place, and the step does
nothing elsewhere.

    python -m pytest beamng/pipeline/tests/test_ambri.py
"""
import json
import os
import sys

import numpy as np
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("MAGLIASO_ROOT", HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import ambri  # noqa: E402
import ambri_campo as campo  # noqa: E402
import case_kit as ck  # noqa: E402
import lugano_tre as tre  # noqa: E402
import luoghi  # noqa: E402
import shapely  # noqa: E402
import zone_steps  # noqa: E402


@pytest.fixture(scope="module")
def built():
    A = tre.packed(np.random.default_rng(1), ambri.pictures)
    out = []
    for c in ambri.PARTS:
        b = c()
        b.m, b.d = ck.Mesh(b.F), ck.Mesh(b.F)
        b.build(A, lambda x, y: 982.0)
        out.append(b)
    return out


def _points(mesh):
    return np.concatenate([np.array(p[0]).reshape(-1, 3) for p in mesh.parts.values()])


def test_what_it_cuts_lies_in_the_place():
    x0, y0, x1, y1 = zone_steps.PLACES["ambri"][0]
    for c in ambri.PARTS:
        b = tre.area_of(c()).bounds
        assert b[0] > x0 and b[1] > y0 and b[2] < x1 and b[3] < y1


def test_the_arena_covers_the_old_house():
    P = json.load(open(luoghi.PLACES))["places"]
    p, = [p for p in P if p["kind"] == "ambri"]
    assert shapely.Polygon(p["poly"]).within(tre.area_of(ambri.Arena(), 0.5))


def test_the_arena_builds(built):
    a = built[0]
    P = _points(a.m)
    assert np.isfinite(P).all() and P[:, 2].min() > 979.5 and P[:, 2].max() < 1006
    u, v = a.F.uv(P)
    k = np.array(a.m.parts[ambri.RIBS][0]).reshape(-1, 3)
    uk, vk = a.F.uv(k)
    assert abs(uk.min()) < 0.01 and abs(uk.max() - ambri.LU) < 0.01 and abs(vk.min()) < 0.01 and abs(vk.max() - ambri.LV) < 0.01
    assert k[:, 2].max() == pytest.approx(ambri.TOP)
    assert sum(len(p[0]) for b in built for q in (b.m, b.d) for p in q.parts.values()) < 30000


def test_the_slits_are_open(built):
    """134 slit windows in all are in the real building's descriptions; here 58 + 58 + 41 + 41 on the four sides."""
    a = built[0]
    T = np.array(a.m.parts[ambri.RIBS][0])
    u, v = a.F.uv(T.reshape(-1, 3))
    P = np.stack([u, T.reshape(-1, 3)[:, 2]], 1).reshape(-1, 3, 2)
    south = [shapely.Polygon(p) for p, q in zip(P, v.reshape(-1, 3)) if (np.abs(q) < 0.01).all()]
    wall = shapely.unary_union([p for p in south if p.area > 1e-6])
    s0 = (ambri.LU - 57 * ambri.PITCH) / 2
    for k in (0, 20, 57):
        assert not wall.contains(shapely.Point(s0 + k * ambri.PITCH, 992.0))
        assert wall.buffer(1e-6).contains(shapely.Point(s0 + k * ambri.PITCH + ambri.PITCH / 2, 991.4))


def test_paving_does_not_overlap_and_leaves_the_streets():
    P = [a for a, _ in campo.paving()]
    for i, a in enumerate(P):
        assert a.is_valid and a.area > 5
        for b in P[i + 1:]:
            assert a.intersection(b).area < 2.0
        assert a.intersection(campo.streets()).area < 1.0
    assert shapely.unary_union(P).area > 70000


def test_paint_lies_on_the_paving():
    memo, (m, d) = {}, (ck.Mesh(campo.F), ck.Mesh(campo.F))
    H = lambda u, v: 980 - 0.012 * u - 0.01 * abs(v)
    box = shapely.box(228, -19, 268, 19)
    campo.drape(m, campo.PISTA, box, (1, 1, 1), H=H, memo=memo)
    for a, c in campo.paint()[:1]:
        campo.drape(d, campo.PAINT, a.intersection(box), c, 0.012, H=H, memo=memo)
    for mesh, lift in ((m, 0.0), (d, 0.012)):
        P = _points(mesh)
        u, v = campo.F.uv(P)
        assert len(P) and np.abs(P[:, 2] - [H(a, b) + lift for a, b in zip(u, v)]).max() < 1e-6
        T = P.reshape(-1, 3, 3)
        assert (np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])[:, 2] > 0).all()


def test_nothing_elsewhere(tmp_path, monkeypatch):
    monkeypatch.setattr(luoghi, "places", lambda kind: [])
    assert ambri.ambri_step(str(tmp_path)) is None and not os.listdir(tmp_path)


def test_nothing_on_a_level_that_has_it(tmp_path, monkeypatch):
    monkeypatch.setattr(luoghi, "places", lambda kind: [1])
    d = tmp_path / "levels" / ambri.LEVEL_NAME / "art" / "shapes" / ambri.GROUP
    d.mkdir(parents=True)
    assert ambri.ambri_step(str(tmp_path)) is None and not os.listdir(d)
