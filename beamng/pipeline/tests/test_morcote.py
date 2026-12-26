"""morcote.py and its parts: the lake front of Morcote and Santa Maria del Sasso (Ticino zone ti_0_m1)."""
import json
import numpy as np
import pytest
import shapely
import case_kit
import luoghi
import morcote
import morcote_centro
import morcote_est
import morcote_kit
import morcote_ovest
import morcote_riva
import morcote_sasso
import zone_steps

FRONTS = {"ovest": morcote_ovest, "centro": morcote_centro, "est": morcote_est}
SEEDS = {"ovest": morcote_ovest.pictures, "centro": morcote_centro.pictures, "est": morcote_est.pictures}


def test_nothing_outside_morcote(tmp_path, capsys):
    assert morcote.morcote_step(str(tmp_path)) == 0 and not list(tmp_path.iterdir())
    assert "nothing done" in capsys.readouterr().out
    assert set(morcote.PARTS) == {*FRONTS, "riva", "sasso"}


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
    """Known materials, finite numbers, and at bumper height no way into a house (an arcade ends at its back wall)."""
    _, A = morcote_kit.textures(7, SEEDS[name])()
    known = names(morcote_kit.materials("g", "art/shapes/g"))
    for P in FRONTS[name].FACADES:
        b = build(P, A, 272.2)
        check(b, known)
        T = np.concatenate([np.asarray(L[0], float).reshape(-1, 3, 3) for L in b.m.parts.values()])
        Q = np.array(b.F.uv(T.reshape(-1, 3))).T.reshape(-1, 3, 2)
        tri = shapely.polygons(np.stack([Q[..., 0], T[..., 2]], -1)[:, [0, 1, 2, 0]])
        L = b.outline().bounds[2]
        for u in np.linspace(0.4, L - 0.6, 12):
            assert shapely.intersects(tri, shapely.Point(u, 273.0)).any(), (P.__name__, u)


def test_the_church_hill_builds():
    _, A = morcote_sasso.textures()
    known = names(morcote_sasso.materials("g", "art/shapes/g"))
    for P in morcote_sasso.BUILDINGS:
        check(build(P, A, 338.0), known)


def test_the_tower_is_as_high_as_the_survey_says():
    _, A = morcote_sasso.textures()
    b = build(morcote_sasso.Campanile, A, 338.0)
    z = np.concatenate([np.asarray(L[0], float).reshape(-1, 3) for L in (*b.m.parts.values(), *b.d.parts.values())])[:, 2]
    assert 377.0 < z.max() < 381.0


def test_the_new_buildings_are_kept_from_case_auto():
    P = json.load(open(luoghi.PLACES))["places"]
    area = shapely.unary_union([luoghi.outline(p) for p in P if p["kind"] == "morcote"]).buffer(0.1)
    zone = shapely.box(*zone_steps.PLACES["morcote"][0])
    L = [c for mod in FRONTS.values() for c in mod.FACADES] + list(morcote_sasso.BUILDINGS)
    assert len(L) > 45
    for c in L:
        assert area.contains(c.poly) and zone.contains(c.poly), c.__name__
    assert zone.contains(morcote_riva.line)


def test_the_quay_runs_east_with_the_lake_on_its_right():
    x = [p[0] for p in morcote_riva.CREST]
    assert x == sorted(x) and morcote_riva.line.is_simple
    for s in np.linspace(5, morcote_riva.line.length - 5, 20):
        (p, _), (a, _) = morcote_riva.at(s), morcote_riva.at(s, 5.0)
        assert a[1] > p[1], s                                # inland is north


def test_the_material_of_the_needles_is_cut_out():
    m = {k["name"]: k for k in morcote_riva.materials("g", "art/shapes/g")}["mp_g_aghi"]
    assert m["alphaTest"] and m["doubleSided"] and "t_g_aghi" in json.dumps(m)
