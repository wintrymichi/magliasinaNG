"""mendrisio_centro.py and its parts: the church on its hill, Piazza del Ponte, the old streets of Mendrisio (Ticino zone ti_1_m2)."""
import json
import numpy as np
import pytest
import shapely
import case_kit
import luoghi
import mendrisio_case
import mendrisio_centro
import mendrisio_chiesa
import mendrisio_ponte
import mendrisio_stella
import zone_steps

MODULES = {"chiesa": mendrisio_chiesa, "ponte": mendrisio_ponte, "stella": mendrisio_stella}
HEIGHT = {"chiesa": 360.0, "ponte": 354.6, "stella": 360.3}
BUILT = {}


def ground(name, b):
    """The street before a front: about 0.6 m over the foot of its wall."""
    return b.ZLO + 2.1 if type(b).__qualname__.startswith("house.") else HEIGHT[name]


def built(name):
    """Every piece of a part on flat ground, built once."""
    if name not in BUILT:
        files, A = MODULES[name].textures()
        L = []
        for P in MODULES[name].BUILDINGS:
            b = P()
            b.m, b.d = case_kit.Mesh(b.F), case_kit.Mesh(b.F)
            b.build(A, lambda x, y: ground(name, b))
            L.append(b)
        BUILT[name] = files, L
    return BUILT[name]


def test_nothing_outside_mendrisio(tmp_path, capsys):
    assert mendrisio_centro.centro_step(str(tmp_path)) == 0 and not list(tmp_path.iterdir())
    assert "nothing done" in capsys.readouterr().out
    assert set(mendrisio_centro.PARTS) == set(MODULES)


@pytest.mark.parametrize("name", MODULES)
def test_every_part_builds_with_its_textures(name):
    files, L = built(name)
    M = mendrisio_case.materials("g", "art/shapes/g")
    known = {m["name"].replace("mp_g_", "mp_kit_") for m in M} | {case_kit.PLASTER}
    if name != "chiesa":
        assert {"ciottoli", "pietrame", "porfido"} <= set(files)
    for b in L:
        assert b.outline().is_valid and set(b.m.parts) | set(b.d.parts) <= known, type(b).__name__
        for mesh in (b.m, b.d):
            for mat, q in mesh.parts.items():
                assert np.isfinite(np.asarray(q[0], float)).all(), (type(b).__name__, mat)


def test_the_new_fronts_are_kept_from_case_auto():
    P = json.load(open(luoghi.PLACES))["places"]
    area = shapely.unary_union([luoghi.outline(p) for p in P if p["kind"] == "mendrisio_centro"]).buffer(0.1)
    box = shapely.box(*zone_steps.PLACES["mendrisio_centro"][0])
    L = [c for mod in MODULES.values() for c in mod.BUILDINGS if getattr(c, "poly", None) is not None]
    assert len(L) > 100
    for c in L:
        assert area.contains(c.poly) and box.contains(c.poly), c.__name__


def test_no_ground_floor_is_an_open_hole():
    """The survey's wall is gone behind the new fronts: at bumper height every one stops a car (an arcade at its back wall)."""
    for name in MODULES:
        for b in built(name)[1]:
            if not type(b).__qualname__.startswith("house."):
                continue
            T = np.concatenate([np.asarray(q[0], float).reshape(-1, 3, 3) for q in b.m.parts.values()])
            Q = np.array(b.F.uv(T.reshape(-1, 3))).T.reshape(-1, 3, 2)
            tri = shapely.polygons(np.stack([Q[..., 0], T[..., 2]], -1)[:, [0, 1, 2, 0]])
            for u in np.linspace(0.4, b.outline().bounds[2] - 0.6, 15):
                assert shapely.intersects(tri, shapely.Point(u, ground(name, b) + 1.15)).any(), (type(b).__name__, u)


def test_the_paving_faces_up_and_is_cut_once():
    """Setts and slabs share the street's triangles without lying over each other."""
    c = mendrisio_case.lastrico("Prova", shapely.box(2, -1, 4, 30))()
    c.m, c.d = case_kit.Mesh(c.F), case_kit.Mesh(c.F)
    q = np.array([(0, 0, 100.0), (10, 0, 101.0), (10, 20, 101.0), (0, 20, 100.0)])
    c.parts = [np.array([q[[0, 1, 2]], q[[0, 2, 3]]])]
    c.build(None, None)
    T = np.concatenate([np.asarray(L[0], float).reshape(-1, 3, 3) for L in c.m.parts.values()])
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    assert (n[:, 2] > 0).all() and n[:, 2].sum() / 2 == pytest.approx(200, rel=1e-3)
    assert np.allclose(T[..., 2], 100 + T[..., 0] / 10, atol=1e-6)


def test_the_lanterns_span_the_street_over_a_lorry():
    """From wall to wall, their brackets at the walls included, high enough for a lorry in the middle of the street."""
    L = [b for b in built("stella")[1] if type(b).__name__.startswith("Lanterna")]
    assert len(L) == 4
    for b in L:
        T = np.concatenate([np.asarray(q[0], float).reshape(-1, 3) for q in b.d.parts.values()])
        assert not b.m.parts and T[:, 2].min() > HEIGHT["stella"] + 3.0
        u = np.array(b.F.uv(T))[0]
        assert 3.0 < u.max() - u.min() < 9.0
        assert T[(u > 1.2) & (u < u.max() - 1.2), 2].min() > HEIGHT["stella"] + 3.8


def test_nobody_real_has_a_shop():
    """michi: company names are always parodies."""
    import pathlib
    text = "".join((pathlib.Path(mendrisio_case.__file__).parent / f"mendrisio_{k}.py").read_text() for k in ("case", "ponte", "stella"))
    for name in ("SWICA", "BancaStato", '"amplifon"', "MASPOLI"):
        assert name not in text, name
