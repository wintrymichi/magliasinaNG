"""madonna_sasso.py and its parts: the sanctuary, its funicular and the chapels round it (Ticino zone ti_m1_2)."""
import json
import numpy as np
import pytest
import shapely
import case_kit
import luoghi
import madonna_sasso
import sasso_cappelle
import sasso_chiesa
import sasso_funicolare as fu
import sasso_kit
import zone_steps

MODULES = {"chiesa": sasso_chiesa, "funicolare": fu, "cappelle": sasso_cappelle}


def flat(x, y):
    return 330.0


def built(P, A, g=flat):
    b = P()
    b.parts = []
    b.m, b.d = case_kit.Mesh(b.F), case_kit.Mesh(b.F)
    b.build(A, g)
    return b


def soup(mesh):
    return np.concatenate([np.asarray(L[0], float).reshape(-1, 3, 3) for L in mesh.parts.values()])


def test_nothing_outside_locarno(tmp_path, capsys):
    assert madonna_sasso.madonna_step(str(tmp_path)) == 0 and not list(tmp_path.iterdir())
    assert "nothing done" in capsys.readouterr().out
    assert [m for m, _ in madonna_sasso.PARTS] == [m.__name__ for m in MODULES.values()]


@pytest.mark.parametrize("name", MODULES)
def test_every_part_builds_with_its_textures(name):
    mod = MODULES[name]
    _, A = mod.textures()
    known = {m["name"].replace("mp_g_", "mp_kit_") for m in sasso_kit.materials("g", "art/shapes/g")}
    for P in mod.BUILDINGS:
        b = built(P, A)
        assert b.outline().is_valid, P.__name__
        for mesh in (b.m, b.d):
            for mat, L in mesh.parts.items():
                assert not mat.startswith("mp_kit_") or mat in known, (P.__name__, mat)
                assert np.isfinite(np.asarray(L[0])).all(), (P.__name__, mat)


def test_the_new_fronts_are_kept_from_case_auto():
    P = json.load(open(luoghi.PLACES))["places"]
    area = shapely.unary_union([luoghi.outline(p) for p in P if p["kind"] == "madonna_sasso"]).buffer(0.1)
    boxes = shapely.unary_union([shapely.box(*b) for b in zone_steps.PLACES["madonna_sasso"]])
    L = [c for c in [*fu.CASA, *fu.ORSELINA, sasso_cappelle.Resurrezione] if getattr(c, "poly", None) is not None]
    assert len(L) == 9
    for c in L:
        assert area.contains(c.poly) and boxes.contains(c.poly.centroid), c.__name__


def test_the_two_cars_balance_on_the_track():
    """Each car stands on the rails, parallel to them; the lower one as far from the bottom as the upper one from the top."""
    _, A = fu.textures()
    cars = [c for c in fu.BUILDINGS if c.__name__.startswith("Carrozza")]
    assert len(cars) == 2
    for c, line, s in zip(cars, (fu.TOWN, fu.SASSO), (171.0, 55.0)):
        T = soup(built(c, A).m).reshape(-1, 3)
        ln = fu.Line(line)
        p, t, n, k = ln.frame(s, 5.5)
        d = T - p
        assert abs(d[:, :2] @ n).max() < 1.5 and 13.5 < np.ptp(d[:, :2] @ t) < 17
        h = d[:, 2] - k * (d[:, :2] @ t)
        assert 0.4 < h.min() < 0.9 and 3.0 < h.max() < 3.8


def test_the_viaduct_has_open_arches_under_the_rails():
    v = built(fu.Viadotto, None, lambda x, y: 300.0)
    T, ln = soup(v.m), fu.Line(fu.SASSO)
    for s in np.arange(fu.VIADUCT[0] + 2, fu.VIADUCT[1] - 2, 7.0):         # nothing of it over the rails
        p = ln.at(s)
        V = T.reshape(-1, 3)
        V = V[np.hypot(*(V[:, :2] - p[:2]).T) < 1.8]
        assert not len(V) or V[:, 2].max() < p[2] + 0.6
    side = T[np.abs(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])[:, 2]) < 1e-6]
    for s in fu.ARCHES[:5]:                                                # and air in the middle of an arch
        q = ln.off(s, 1.45, -9.0)
        d = np.hypot(*(side.mean(1)[:, :2] - q[:2]).T) + abs(side.mean(1)[:, 2] - q[2])
        assert d.min() > 0.8, s


def test_the_chapels_look_at_their_path_and_leave_it_free():
    path = shapely.LineString([(-6159.3, 20258.6), (-6155.5, 20266.0), (-6152.0, 20272.8)])
    _, A = sasso_cappelle.textures()
    for c in sasso_cappelle.CAPPELLE[6:9]:
        T = soup(built(c, A).m)
        assert shapely.distance(path, shapely.MultiPoint(T.reshape(-1, 3)[:, :2])) > 1.0, c.__name__


def test_the_passage_to_the_station_is_open():
    """At walking height no solid piece of the corner house stands in the mouth of the passage."""
    _, A = fu.textures()
    b = built(fu.CASA[1], A, lambda x, y: 201.7)
    T = soup(b.m)
    Q = np.array(b.F.uv(T.reshape(-1, 3))).T.reshape(-1, 3, 2)
    flatwise = Q[..., 1].max(1) - Q[..., 1].min(1) < 0.05
    tri = shapely.polygons(np.stack([Q[flatwise][..., 0], T[flatwise][..., 2]], -1)[:, [0, 1, 2, 0]])
    for u in np.linspace(2.6, 4.5, 6):
        assert not shapely.intersects(tri, shapely.Point(u, 203.2)).any(), u
    assert shapely.intersects(tri, shapely.Point(8.0, 203.2)).any()
