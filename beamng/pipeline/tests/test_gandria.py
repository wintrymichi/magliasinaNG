"""gandria.py and its parts: the old village on the lake east of Lugano (Ticino zone ti_1_0)."""
import json
import numpy as np
import pytest
import shapely
import case_kit
import gandria
import gandria_alto
import gandria_est
import gandria_kit
import gandria_ovest
import gandria_riva
import luoghi
import zone_steps

FRONTS = {"ovest": gandria_ovest, "est": gandria_est, "alto": gandria_alto}
OPEN = ("Aperta",)                                           # a terrace on posts, no house


def test_nothing_outside_gandria(tmp_path, capsys):
    assert gandria.gandria_step(str(tmp_path)) == 0 and not list(tmp_path.iterdir())
    assert "nothing done" in capsys.readouterr().out
    assert set(gandria.PARTS) == {*FRONTS, "riva"}


def build(P, A, z):
    b = P()
    b.m, b.d = case_kit.Mesh(b.F), case_kit.Mesh(b.F)
    b.build(A, lambda x, y: z)
    return b


def check(b, known):
    assert set(b.m.parts) | set(b.d.parts) <= known | {case_kit.PLASTER}, type(b).__name__
    for mesh in (b.m, b.d):
        for mat, L in mesh.parts.items():
            assert np.isfinite(np.asarray(L[0], float)).all(), (type(b).__name__, mat)


def names(mats):
    return {m["name"].replace("mp_g_", "mp_kit_") for m in mats}


@pytest.mark.parametrize("name", FRONTS)
def test_every_front_builds_and_stops_a_car(name):
    """Known materials, finite numbers, and a metre over the ground no way into a house: glass and dark arches are only drawn."""
    mod = FRONTS[name]
    _, A = gandria_kit.textures(7, mod.pictures)()
    known = names(gandria_kit.materials("g", "art/shapes/g"))
    for P in mod.FACADES:
        z = max(272.2, P.ZLO + 2.5)
        b = build(P, A, z)
        check(b, known)
        if P.__name__ in OPEN:
            continue
        G = max(z, getattr(P, "ZLO") + 1.5)
        T = np.concatenate([np.asarray(L[0], float).reshape(-1, 3, 3) for L in b.m.parts.values()])
        Q = np.array(b.F.uv(T.reshape(-1, 3))).T.reshape(-1, 3, 2)
        tri = shapely.polygons(np.stack([Q[..., 0], T[..., 2]], -1)[:, [0, 1, 2, 0]])
        for u in np.linspace(0.4, b.outline().bounds[2] - 0.6, 12):
            assert shapely.intersects(tri, shapely.Point(u, G + 0.8)).any(), (P.__name__, u)
    for P in set(mod.BUILDINGS) - set(mod.FACADES):
        check(build(P, A, 285.0), known)


def test_the_new_buildings_are_kept_from_case_auto():
    P = json.load(open(luoghi.PLACES))["places"]
    area = shapely.unary_union([luoghi.outline(p) for p in P if p["kind"] == "gandria"])
    zone = shapely.box(*zone_steps.PLACES["gandria"][0])
    assert zone.contains(area) and zone.contains(gandria_riva.line)
    L = [c for mod in FRONTS.values() for c in mod.FACADES]
    assert len(L) > 90
    for c in L:                                              # the front wall itself; what it takes away reaches 0.6 m out
        assert area.buffer(1.2).contains(c.poly) and zone.contains(c.poly), c.__name__


def test_every_wall_belongs_to_one_house():
    """The two classes that write the plain walls again share them out: none twice, none lost."""
    plain, stones = (c for c in gandria_alto.BUILDINGS if issubclass(c, gandria_kit.Tinte))
    c = np.array([(*t[0].exterior.interpolate(0.3, normalized=True).coords[0], t[3] - 2.0) for t in gandria_alto.tones()])
    a, b = plain.takes(c, "bld_plaster"), stones.takes(c, "bld_plaster")
    assert (a ^ b).all() and b.any()
    assert not plain.takes(c, "bld_openings").any()


def test_the_quay_runs_east_with_the_lake_on_its_right():
    line = gandria_riva.line
    assert line.is_simple and gandria_riva.LAKE_SIDE.is_valid
    assert (gandria_riva.CREST[:, 2] > gandria_riva.LAKE + 0.1).all()
    q = gandria_riva.Quay(lambda x, y: 270.0)
    assert q.poly.intersection(gandria_riva.LAKE_SIDE).area < 1.0
    for s in np.linspace(5, line.length - 5, 25):
        assert gandria_riva.LAKE_SIDE.distance(shapely.Point(gandria_riva.at(s, -0.6)[0])) < 0.1, s


def test_the_shore_builds():
    _, A = gandria_riva.textures()
    check(build(gandria_riva.Riva, A, 271.5), names(gandria_riva.materials("g", "art/shapes/g")))
    assert all(len(t) == 4 for t in gandria_riva.tables())
