"""locarno_centro.py and its parts: the Castello Visconteo and Piazza Grande (Ticino zone ti_m1_2)."""
import json
import numpy as np
import pytest
import shapely
import case_kit
import locarno_case
import locarno_castello
import locarno_centro
import locarno_nord
import locarno_ovest
import locarno_sud
import luoghi
import zone_steps

MODULES = {"castello": locarno_castello, "ovest": locarno_ovest, "nord": locarno_nord, "sud": locarno_sud}


def flat(x, y):
    return 197.2


def test_nothing_outside_locarno(tmp_path, capsys):
    assert locarno_centro.centro_step(str(tmp_path)) == 0 and not list(tmp_path.iterdir())
    assert "nothing done" in capsys.readouterr().out
    assert set(locarno_centro.PARTS) == set(MODULES)


@pytest.mark.parametrize("name", MODULES)
def test_every_part_builds_with_its_textures(name):
    mod = MODULES[name]
    files, A = mod.textures()
    M = mod.materials("g", "art/shapes/g")
    known = {m["name"].replace("mp_g_", "mp_kit_") for m in M}
    own = {m["name"][5:] for m in M if m["name"].startswith("mp_g_")}
    for k in ("ciottoli", "pietrame", "mattoni"):
        assert (k in own) == (k in files), k
    for P in mod.BUILDINGS:
        b = P()
        b.m, b.d = case_kit.Mesh(b.F), case_kit.Mesh(b.F)
        b.build(A, flat)
        assert b.outline().is_valid and set(b.m.parts) | set(b.d.parts) <= known | {case_kit.PLASTER}, P.__name__
        for mesh in (b.m, b.d):
            for mat, L in mesh.parts.items():
                assert np.isfinite(np.asarray(L[0])).all(), (P.__name__, mat)


def test_the_new_fronts_are_kept_from_case_auto():
    P = json.load(open(luoghi.PLACES))["places"]
    area = shapely.unary_union([luoghi.outline(p) for p in P if p["kind"] == "locarno"]).buffer(0.1)
    box = shapely.box(*zone_steps.PLACES["locarno_centro"][0])
    L = [c for mod in MODULES.values() for c in mod.BUILDINGS if getattr(c, "poly", None) is not None]
    assert len(L) > 45
    for c in L:
        assert area.contains(c.poly) and box.contains(c.poly), c.__name__


def test_inset_moves_every_side_inwards():
    ring = [(0, 0), (0, 10), (8, 10), (8, 0)]                 # clockwise, the outside on the left
    assert np.allclose(locarno_case.inset(ring, 1.0), [(1, 1), (1, 9), (7, 9), (7, 1)])


def test_the_paving_faces_up_and_is_cut_once():
    """Cobbles, slabs and rails share the square's triangles without lying over each other."""
    c = locarno_sud.Ciottoli()
    c.m, c.d = case_kit.Mesh(c.F), case_kit.Mesh(c.F)
    q = np.array([(-6060, 19630, 197.0), (-6000, 19630, 197.6), (-6000, 19680, 197.6), (-6060, 19680, 197.0)])
    c.parts = [np.array([q[[0, 1, 2]], q[[0, 2, 3]]])]
    c.build(None, flat)
    T = np.concatenate([np.asarray(L[0]).reshape(-1, 3, 3) for L in c.m.parts.values()])
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    assert (n[:, 2] > 0).all()
    assert n[:, 2].sum() / 2 == pytest.approx(60 * 50, rel=1e-3)
    assert np.allclose(T[..., 2], 197.0 + (T[..., 0] + 6060) / 100, atol=1e-3)


def test_benches_and_pots_stand_off_the_strips():
    keep = shapely.union(locarno_sud.SLABS, locarno_sud.RAILS)
    for x, y, *_ in [*locarno_sud.BENCHES, *locarno_sud.POTS]:
        assert keep.distance(shapely.Point(x, y)) > 0.6, (x, y)


def test_no_ground_floor_is_an_open_hole():
    """The survey's wall is gone behind the new fronts: at bumper height every one stops a car (an arcade at its back wall)."""
    for mod in (locarno_ovest, locarno_nord, locarno_sud):
        _, A = mod.textures()
        for P in mod.BUILDINGS:
            if P.__name__ in ("ManorAlto",) or not P.__qualname__.startswith("house."):
                continue
            b = P()
            b.m, b.d = case_kit.Mesh(b.F), case_kit.Mesh(b.F)
            b.build(A, flat)
            T = np.concatenate([np.asarray(L[0], float).reshape(-1, 3, 3) for L in b.m.parts.values()])
            Q = np.array(b.F.uv(T.reshape(-1, 3))).T.reshape(-1, 3, 2)
            tri = shapely.polygons(np.stack([Q[..., 0], T[..., 2]], -1)[:, [0, 1, 2, 0]])
            L = b.outline().bounds[2]
            for u in np.linspace(0.4, L - 0.6, 15):
                assert shapely.intersects(tri, shapely.Point(u, 198.35)).any(), (P.__name__, u)
