"""castelli_bellinzona.py and its parts: Montebello and Sasso Corbaro (Ticino zone ti_1_3)."""
import json
import numpy as np
import pytest
import shapely
import castelli_bellinzona
import castelli_kit as ck
import castelli_montebello
import castelli_sasso
import luoghi
import zone_steps

MODULES = {"montebello": castelli_montebello, "sasso": castelli_sasso}


def test_nothing_outside_bellinzona(tmp_path, capsys):
    assert castelli_bellinzona.castelli_step(str(tmp_path)) == 0 and not list(tmp_path.iterdir())
    assert "nothing done" in capsys.readouterr().out
    assert set(castelli_bellinzona.PARTS) == set(MODULES)
    assert all(callable(getattr(m, f"{k}_step")) for k, m in MODULES.items())


@pytest.mark.parametrize("name", MODULES)
def test_the_castle_is_a_place_inside_the_box_of_the_step(name):
    """case_auto keeps off the places of dati/luoghi_ticino.json; the step runs where its boxes are."""
    P = {p["name"]: p for p in json.load(open(luoghi.PLACES))["places"] if p["kind"] == "castle"}
    o = luoghi.outline(P[castelli_bellinzona.PARTS[name]])
    assert any(shapely.box(*b).contains(o.centroid) for b in zone_steps.PLACES["castelli_bellinzona"])


def test_the_corners_of_sasso_corbaro_close():
    c = castelli_sasso
    assert c.CASTLE.is_valid and c.CORTE.is_valid and shapely.Polygon(c.TERRAZZA).is_valid
    assert c.CASTLE.contains(c.CORTE) and c.AREA.contains(c.CASTLE)
    assert shapely.Polygon(c.TERRAZZA).intersection(c.CORTE).area == 0


def test_the_clouds_of_the_textures_wrap():
    """The step over the edge of a tile is no larger than the steps inside it."""
    a = np.asarray(ck.clouds(np.random.default_rng(3), 256, 6, 4), float)
    for axis in (0, 1):
        inside = np.abs(np.diff(a, axis=axis)).max()
        edge = np.abs(np.take(a, 0, axis) - np.take(a, -1, axis)).max()
        assert edge <= inside * 1.5


def test_a_swallow_tail_merlon_is_a_valid_outline():
    assert ck.swallow(1.0, 0.6, 2.0, 3.35).is_valid
