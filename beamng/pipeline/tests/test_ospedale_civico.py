"""ospedale_civico.py: the Ospedale Civico of Lugano, the heart centre and the helicopter pad (Ticino zone ti_1_0)."""
import json
import numpy as np
import pytest
import shapely
import case_kit
import civico_intorno as ci
import civico_kit as ck
import luoghi
import ospedale_civico as oc
import zone_steps
from civico_kit import Block

F = oc.Ospedale.F


@pytest.fixture(scope="module")
def built():
    files, A = oc.textures()
    out = []
    for P in oc.PARTS:
        b = P()
        b.m, b.d = case_kit.Mesh(b.F), case_kit.Mesh(b.F)
        b.build(A, lambda x, y: 352.0)
        out.append(b)
    return files, out


def solid(b):
    return np.concatenate([np.stack(D[0]) for D in b.m.parts.values()])


def test_nothing_outside_lugano(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(luoghi, "places", lambda kind: [])
    assert oc.ospedale_civico_step(str(tmp_path)) == 0 and not list(tmp_path.iterdir())
    assert "nothing done" in capsys.readouterr().out


def test_the_parts_build_inside_the_box_of_the_step(built):
    known = {m["name"].replace("mp_g_", "mp_kit_") for m in oc.materials("g", "art/shapes/g")}
    where = shapely.unary_union([shapely.box(*b) for b in zone_steps.PLACES["ospedale_civico"]])
    for b in built[1]:
        name = type(b).__name__
        assert set(b.m.parts) | set(b.d.parts) <= known | {case_kit.PLASTER, case_kit.FLAT_MAT}, name
        for mesh in (b.m, b.d):
            for D in mesh.parts.values():
                P = np.concatenate(D[0])
                assert np.isfinite(P).all() and shapely.contains_xy(where, P[:, 0], P[:, 1]).all(), name


def test_every_material_has_its_picture(built):
    text = json.dumps(oc.materials("g", "art/shapes/g"))
    for name in ("beton", "vetro"):
        assert f"t_g_{name}.png" in text and name in built[0]


def test_the_houses_are_kept_from_the_automatic_ones():
    """The outline in luoghi_ticino.json holds every block and the walk: case_auto and citta leave them alone."""
    P = [p for p in json.load(open(luoghi.PLACES))["places"] if p["name"] == "ospedale_civico"]
    area = luoghi.outline(P[0]).buffer(0.5)
    for b in oc.BLOCKS:
        world = shapely.Polygon([F.W(u, v, 0)[:2] for u, v in b.poly.exterior.coords])
        assert area.contains(world), b.name
    assert area.contains(shapely.LineString(ci.WALK).buffer(1.0, cap_style="flat"))


def test_the_tower_has_the_heights_of_the_survey(built):
    P = solid(built[1][0]).reshape(-1, 3)
    u, v = F.uv(P)
    top = lambda a, b, c, d: P[(u > a) & (u < b) & (v > c) & (v < d), 2].max()
    assert top(-8.3, -4.6, 9.2, 31.7) == pytest.approx(408.7, abs=0.05)
    assert top(24.0, 30.8, 10.8, 24.7) > 420.0
    assert top(78.0, 123.0, -14.1, 24.9) == pytest.approx(376.8, abs=0.05)


def test_a_wall_two_blocks_share_is_drawn_once():
    """The podium ends in the same plane as the tower: only the tower, which goes higher, draws the wall there."""
    low = Block("low", shapely.box(-5, 0, 15, 10), 5.0, None, (0, 0, 0), 0.0)
    high = Block("high", shapely.box(0, 0, 10, 8), 20.0, None, (0, 0, 0), 0.0)
    side = lambda b: sum(abs(e[0] - a[0]) for a, e, *_ in ck.runs([low, high], b, F, lambda x, y: 0.0) if a[1] == e[1] == 0)
    assert side(high) == pytest.approx(10.0) and side(low) == pytest.approx(10.0, abs=0.6)


def test_the_pad_covers_the_wall_along_the_road(built):
    """The stone wall under the pad ends 0.52 m over the ground of the lawn: it must not stick out of the pad."""
    pad = built[1][2]
    assert pad.z == pytest.approx(352.72) and solid(pad)[..., 2].min() < 352.0
