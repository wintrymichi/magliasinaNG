"""Paving over the open stairs of underpasses (openings), the two levels beside a wall (paved_walls), portals that stick up
(network.portal_spikes)."""
import numpy as np
import pytest
import shapely

import network
import openings
import paved_walls
import tunnels
from geo import Grid

RES = 0.5


def grid(f, w=40.0):
    n = int(w / RES)
    X, Y = np.meshgrid((np.arange(n) + 0.5) * RES, w - (np.arange(n) + 0.5) * RES)
    return Grid(f(X, Y).astype(np.float32), 0.0, w, RES)


STAIR = shapely.box(15, 18, 22, 21)
AV = {"SOSF": {"scala_importante": [(STAIR, {})], "tunnel_sottopassaggio_galleria": [(shapely.box(22, 15, 40, 21), {})]},
      "LCSF": {"altro_rivestimento_duro": [(shapely.box(0, 0, 40, 40), {})]}}


def pit(X, Y):
    return 100 + 0.02 * X - 3.0 * ((X > 15) & (X < 22) & (Y > 18) & (Y < 21)) * (X - 15) / 7


def test_the_stair_of_an_underpass_is_closed():
    g = grid(pit)
    c = openings.Closed(g, openings.find(AV))
    assert len(c.places) == 1
    assert c.sample(np.array([21.0]), np.array([19.5]))[0] == pytest.approx(100.42, abs=0.03)
    w, _, _ = c.window(10, 10, 30, 30)
    assert np.abs(w.a - 100.4).max() < 0.3
    assert g.a.min() < 98                                   # the terrain model itself stays


def test_a_stair_without_an_underpass_or_with_a_road_in_it_stays():
    alone = {"SOSF": {"scala_importante": AV["SOSF"]["scala_importante"], "tunnel_sottopassaggio_galleria": [(shapely.box(30, 0, 40, 8), {})]},
             "LCSF": AV["LCSF"]}
    assert openings.find(alone) == []
    assert openings.find(AV, [shapely.LineString([(10, 19.5), (30, 19.5)])]) == []


def test_a_ramp_that_goes_on_outside_is_no_pit():
    g = grid(lambda X, Y: 100 - 3.0 * ((Y > 18) & (Y < 21) & (X > 15)))
    assert openings.Closed(g, openings.find(AV)).places == []


def yard(X, Y):
    """Two levels 3 m apart, the wall at x = 20 smeared over 2 m."""
    return 100 + 3 * np.clip((X - 19) / 2, 0, 1)


def test_two_levels_flat_up_to_the_wall():
    g = grid(yard)
    m = np.ones(g.a.shape, bool)
    walls = paved_walls.Walls({"SOLI": {"muro": [(shapely.LineString([(20, 5), (20, 35)]), {})]}})
    D, side = paved_walls.level(g.a.astype(float), m, 0.0, 40.0, RES, walls.points(shapely.box(0, 0, 40, 40)))
    Z = paved_walls.smooth(D.copy(), D, side, 4.0, RES)
    row = 40
    assert np.abs(Z[row, 36:40] - 100).max() < 0.05 and np.abs(Z[row, 40:44] - 103).max() < 0.05
    right, down = paved_walls.cuts(side)
    assert right[row, 39] and right[row].sum() == 1 and not down[row].any()


@pytest.mark.parametrize("ground", [lambda X, Y: 100 + 0.6 * X, lambda X, Y: 100 + 0 * X])
def test_a_wall_on_a_slope_or_a_flat_yard_changes_nothing(ground):
    g = grid(ground)
    walls = paved_walls.Walls({"SOLI": {"muro": [(shapely.LineString([(20, 5), (20, 35)]), {})]}})
    D, side = paved_walls.level(g.a, np.ones(g.a.shape, bool), 0.0, 40.0, RES, walls.points(shapely.box(0, 0, 40, 40)))
    assert not side.any() and D is g.a


def line(kunst, *pts, art="8m Strasse"):
    return {"props": {"OBJEKTART": art, "KUNSTBAUTE": kunst}, "parts": [[list(p) for p in pts]]}


def test_a_portal_that_sticks_up_comes_down():
    f = [line("Unterfuehrung", (0, 0, 325.4), (-5, 0, 324.7), (-60, 0, 327.0)), line("Keine", (0, 0, 325.4), (10, 0, 324.2), (30, 0, 323))]
    out = network.portal_spikes(f)
    assert len(out) == 1
    assert f[0]["parts"][0][0][2] == f[1]["parts"][0][0][2] == pytest.approx(324.533, abs=0.01)
    assert network.portal_spikes(f) == []


def test_a_summit_in_the_open_and_a_dip_stay():
    f = [line("Keine", (0, 0, 325.4), (-5, 0, 324.7)), line("Keine", (0, 0, 325.4), (10, 0, 324.2)),
         line("Unterfuehrung", (100, 0, 320), (95, 0, 321)), line("Keine", (100, 0, 320), (110, 0, 321))]
    assert network.portal_spikes(f) == []


def test_a_narrow_gauge_tube_goes_under_a_street_close_over_it():
    y = np.linspace(0, 90, 19)
    tb = tunnels.Tube("rail", {"OBJEKTART": "Schmalspur"}, np.column_stack([0 * y + 60, y + 10, 0 * y + 500]))
    x = np.arange(20.0, 101.0)
    z = float(tb.floor[0]) + 5.1
    tb.under_roads(np.column_stack([x, 0 * x + 55, 0 * x + z, 0 * x + 6]), None)
    assert tunnels.LOW_RAIL["Schmalspur"] <= tb.crown and tb.floor[0] + tb.crown + tb.shell < z - 0.1
