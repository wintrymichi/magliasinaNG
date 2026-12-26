"""Rivera by hand (steps rivera and tamaro_linea): the domes fit the survey, the pieces stand in their place, the gondola
clears the ground, the steps do nothing elsewhere and nothing twice.

    python -m pytest beamng/pipeline/tests/test_rivera.py
"""
import json
import os
import sys

import numpy as np
import pytest
import shapely
from shapely.geometry import Point, Polygon

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
os.environ.setdefault("MAGLIASO_ROOT", os.path.join(HERE, "_root"))

import case_kit as ck
import luoghi
import rivera
import rivera_kit as rk
import rivera_linea as rl
import rivera_scivoli as rs
import rivera_splash as sp
import rivera_stazione as rst
import zone_steps

LUOGHI = os.path.join(HERE, "..", "..", "dati", "luoghi_ticino.json")
PARTS = (sp.Parco, rs.Scivoli, rst.Stazione, rst.Fermata)


def level(o):
    return shapely.affinity.translate(o, *rk.ORIGIN)


@pytest.fixture(scope="module")
def drawn():
    mp = pytest.MonkeyPatch()
    mp.setattr(rivera.gk, "files_of", lambda A, rng: {})
    mp.setattr(rivera.rk, "files", lambda rng: {})                # the tiling textures are looked at by eye
    _, A = rivera.textures()
    mp.undo()
    out = {}
    for c in PARTS:
        b = c()
        b.m, b.d = ck.Mesh(b.F), ck.Mesh(b.F)
        b.build(A, lambda x, y: 471.5 if x > 3680 else 473.8)
        out[c.__name__] = b
    return out


def points(mesh):
    return np.concatenate([np.asarray(q[0], float).reshape(-1, 3) for q in mesh.parts.values()])


def test_everything_is_drawn_in_its_place(drawn):
    x0, y0, x1, y1 = zone_steps.PLACES["rivera"][0]
    n = 0
    for name, b in drawn.items():
        for mesh in (b.m, b.d):
            P = points(mesh)
            assert np.isfinite(P).all() and P[:, 2].min() > 465 and P[:, 2].max() < 500, name
            assert P[:, 0].min() > x0 and P[:, 0].max() < x1 and P[:, 1].min() > y0 and P[:, 1].max() < y1, name
            for mat, q in mesh.parts.items():
                N = np.linalg.norm(np.asarray(q[1], float).reshape(-1, 3), axis=1)
                assert np.allclose(N, 1, atol=1e-3), (name, mat)
            n += len(P) // 3
    assert n < 60_000


@pytest.mark.parametrize(("dome", "top"), [(sp.GRANDE, 492.1), (sp.SCIVOLI, 493.4), (sp.SPA, 487.2)])
def test_domes_fall_from_the_measured_top(dome, top):
    z = dome.z(np.linspace(0, 1.2, 40))
    assert z[0] == pytest.approx(top, abs=0.05) and (np.diff(z) <= 1e-6).all()
    assert dome.share(dome.c) == 0 and dome.share(dome.xy(np.array(0.7), np.array(1.0))) == pytest.approx(1.0)


def test_the_membrane_looks_outwards():
    m = ck.Mesh(rk.FRAME)
    sp.SPA.cloth(m, [.2, .5, .8, 1.0, 1.2], bulge=0.28)
    P, N = (np.asarray(q, float) for q in m.parts[rk.TELA][:2])
    face = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    assert (N[..., 2] > 0).all() and (np.einsum("ij,ij->i", face, N.mean(1)) > 0).all()


def test_the_slides_start_and_end_in_the_dome():
    for q in (rs.A_, rs.C_, rs.D_, rs.G_, rs.B_, rs.P_):
        assert sp.SCIVOLI.share(rs.level(q)[0]) < 1.25
    for q in (rs.A_, rs.C_, rs.E_, rs.G_, rs.B_):
        p = rs.level(q)[-1]
        assert sp.SCIVOLI.share(p) < 1.25 and p[2] < sp.SCIVOLI.z(np.array(sp.SCIVOLI.share(p)))


def test_places_cover_the_buildings():
    with open(LUOGHI, encoding="utf-8") as f:
        d = json.load(f)
    U = shapely.unary_union([Polygon(p["poly"]).buffer(1.0) for p in d["places"] if p["kind"] == "rivera"])
    for o in (sp.Parco.FOOT, Polygon(rst.Stazione.P)):
        assert U.intersection(level(o)).area > 0.97 * o.area


def test_the_gondola_clears_the_ground():
    D = rl.line()
    S, G, st, L = rl.supports(D)
    assert len(st) == 3 and (np.diff(L) > 5).all() and (S[:, 2] - G < 25).all()
    prof = np.array(D["profile"])
    for i in range(len(S) - 1):
        t = (prof[:, 0] - L[i]) / (L[i + 1] - L[i])
        k = (t > 0.08) & (t < 0.92)
        far = np.abs(prof[k, 0][:, None] - L[st]).min(1) > 60
        s = L[i + 1] - L[i]
        rope = S[i, 2] + (S[i + 1, 2] - S[i, 2]) * t[k] - 4 * rl.SAG * s * t[k] * (1 - t[k])
        assert ((rope - prof[k, 1])[far] > (12.0 if i in rl.ROADS else 7.5)).all(), i


def test_the_line_is_cut_in_pieces_round_their_origin():
    x0, y0, x1, y1 = zone_steps.PLACES["tamaro_linea"][0]
    R = rl.pieces()
    assert len({n for n, *_ in R}) == len(R) == 11
    for name, o, m, d in R:
        for mesh in (m, d):
            P = points(mesh)
            assert np.hypot(*(P[:, :2] - o[:2]).T).max() < 230, name
            assert P[:, 0].min() > x0 and P[:, 0].max() < x1 and P[:, 1].min() > y0 and P[:, 1].max() < y1


def test_nothing_of_the_station_stands_in_the_lane(drawn):
    """The bollards stood 2.5 m inside the lane at first."""
    lane = shapely.LineString([(3612.0, 15084.6), (3640.0, 15086.0)]).buffer(2.6)
    P = points(drawn["Fermata"].m)
    P = P[P[:, 2] < 478]
    assert not any(lane.contains(Point(*p)) for p in P[:, :2])


@pytest.mark.parametrize(("step", "made"), [(rivera.rivera_step, ("rivera",)), (rl.linea_step, ("landmarks", "tamaro"))])
def test_nothing_elsewhere_and_nothing_twice(step, made, tmp_path, monkeypatch):
    monkeypatch.setattr(luoghi, "places", lambda kind: [])
    assert step(str(tmp_path)) is None and not os.listdir(tmp_path)
    monkeypatch.setattr(luoghi, "places", lambda kind: [1])
    tmp_path.joinpath("levels", rivera.LEVEL_NAME, "art", "shapes", *made).mkdir(parents=True)
    assert step(str(tmp_path)) is None


def test_an_upright_pipe_is_round():
    """The chimney had no width at first: the vector across an upright line is zero."""
    m = ck.Mesh(rk.FRAME)
    rk.pipe(m, [(0, 0, 0), (0, 0, 5), (0, 0, 9)], 0.4, (200, 200, 200), k=12)
    P = points(m)
    assert np.allclose(np.hypot(P[:, 0] - rk.ORIGIN[0], P[:, 1] - rk.ORIGIN[1]), 0.4)
