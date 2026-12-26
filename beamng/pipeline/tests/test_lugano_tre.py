"""lugano_tre.py and its parts: the arena of Cornaredo, the USI campus, the funicular of Monte Brè (Ticino zone ti_1_0)."""
import json
import numpy as np
import pytest
import shapely
import case_kit
import lugano_funicolare as funi
import lugano_stadio as stadio
import lugano_tre as tre
import lugano_usi as usi
import luoghi
import zone_steps


class Flat:
    def __init__(self, z):
        self.z = z

    def __call__(self, x, y):
        return self.z


GROUPS = [(stadio, stadio.PARTS, 296.0), (usi, usi.PARTS, 280.3), (funi, funi.BASSO, 281.0), (funi, funi.MEDIO, 460.0), (funi, funi.ALTO, 908.0)]


def built(mod, parts, z):
    files, A = mod.textures()
    for P in parts:
        b = P()
        b.m, b.d = case_kit.Mesh(b.F), case_kit.Mesh(b.F)
        b.build(A, Flat(z))
        yield b


def test_nothing_outside_lugano(tmp_path, capsys):
    assert tre.tre_step(str(tmp_path)) == 0 and not list(tmp_path.iterdir())
    assert "nothing done" in capsys.readouterr().out


@pytest.mark.parametrize("mod,parts,z", GROUPS, ids=["stadio", "usi", "basso", "medio", "alto"])
def test_every_part_builds_inside_the_box_of_the_step(mod, parts, z):
    """Each part uses only the materials its group writes, has a valid outline and stays in a box of zone_steps.PLACES."""
    known = {m["name"].replace("mp_g_", "mp_kit_") for m in mod.materials("g", "art/shapes/g")}
    where = shapely.unary_union([shapely.box(*b) for b in zone_steps.PLACES["lugano_tre"]]).buffer(15.0)
    for b in built(mod, parts, z):
        name = type(b).__name__
        assert b.outline().is_valid, name
        assert set(b.m.parts) | set(b.d.parts) <= known | {"mp_plaster", case_kit.PLASTER, case_kit.FLAT_MAT}, name
        for mesh in (b.m, b.d):
            for D in mesh.parts.values():
                P = np.concatenate(D[0])
                assert np.isfinite(P).all() and shapely.contains_xy(where, P[:, 0], P[:, 1]).all(), name


def test_the_houses_are_kept_from_case_auto():
    P = json.load(open(luoghi.PLACES))["places"]
    area = shapely.unary_union([luoghi.outline(p) for p in P if p["kind"] == "lugano"]).buffer(1.0)
    for b in (B() for B in usi.PARTS + funi.BASSO + funi.ALTO):
        if hasattr(b, "push_back"):
            L = b.outline().bounds[2] - 0.2
            assert area.contains(shapely.Point(b.F.W(L / 2, -1.0, 0)[:2])), type(b).__name__
    for B in (stadio.Arena, stadio.Hall, *usi.MODERN):
        assert area.contains(tre.area_of(B()).centroid), B.__name__


def test_the_rows_of_seats_go_round_together():
    """ring(): the same points and the same length along the row for every radius, one gap for the gate, in the south."""
    a, b = stadio.ring(7.0), stadio.ring(15.0)
    assert len(a[0]) == len(b[0]) and np.allclose(a[1], b[1]) and a[2] == b[2] and sum(a[2]) == 1
    i = a[2].index(True)
    assert sorted(a[0][i:i + 2, 1]) == list(stadio.GATE) and (a[0][i:i + 2, 0] < 0).all()
    assert shapely.Polygon(b[0]).contains(shapely.Polygon(a[0]))


def test_a_car_can_drive_onto_the_pitch():
    """Nothing solid stands in the way in between knee and roof height, from the street to the pitch."""
    b = next(built(stadio, [stadio.Arena], 296.0))
    v0, v1 = stadio.GATE
    for D in b.m.parts.values():
        T = np.stack(D[0])
        u, v = b.F.uv(T.reshape(-1, 3))
        u, v, z = u.reshape(-1, 3), v.reshape(-1, 3), T[..., 2]
        inside = (u.max(1) < -56.0) & (u.min(1) > stadio.U0 - 4) & (v.min(1) > v0 + 0.05) & (v.max(1) < v1 - 0.05)
        assert not (inside & (z.max(1) > b.P + 0.5) & (z.min(1) < b.P + 3.0)).any()


def test_an_atlas_packed_by_height_holds_more():
    pics = [("a%d" % i, case_kit.Image.new("RGBA", s)) for i, s in enumerate([(1500, 900), (1400, 100), (540, 900), (640, 100)] * 2)]
    A = tre.packed(None, lambda A, rng: [A.put(*p) for p in pics])
    assert set(A.cells) == {k for k, _ in pics}


def test_the_cars_stand_on_a_slope_the_line_has():
    for lo, hi in (funi.CASSARATE, funi.SUVIGLIANA_LOW, funi.SUVIGLIANA_UP, funi.TOP, *funi.STOPS.values()):
        s = (hi[2] - lo[2]) / np.hypot(hi[0] - lo[0], hi[1] - lo[1])
        assert 0.3 < s < 0.62
