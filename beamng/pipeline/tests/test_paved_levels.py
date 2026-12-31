"""Paving over the open stairs of underpasses (openings), the two levels beside a wall (paved_walls), portals that stick up
(network.portal_spikes), and what michi's pictures of 2026-12-30 showed: a terrace of the terrain model in front of its wall, an
island below a wall, the paving on top of one, the spikes of the ground under it (wall_teeth)."""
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


def muro(*rings):
    return paved_walls.Walls({"SOSF": {"muro": [(shapely.Polygon(r), {}) for r in rings]}})


BOX = shapely.box(0, 0, 40, 40)
WALL = [(12, 1), (12.4, 1), (12.4, 39), (12, 39)]          # a wall west of a road (x > 16) and its pavement (12.4-16)


def shifted(X, Y):
    """The terrace behind WALL, 4 m up, reaches 3 m too far east in the terrain model."""
    return 100 + 4.0 * (X < 15.5)


def test_the_pavement_stays_level_with_the_road_in_front_of_a_misplaced_terrace():
    g, w = grid(shifted), muro(WALL)
    n = g.a.shape[0]
    x = (np.arange(n) + 0.5) * RES
    lane = np.tile(x > 16, (n, 1))
    m = np.tile(x > 12.4, (n, 1))
    out = paved_walls.beside(g.a.astype(float), np.where(lane, 100.0, np.nan), lane, m, 0.0, 40.0, RES, w.points(BOX))
    k = (x > 12.5) & (x < 15.4)
    assert np.allclose(out[40, k], 100.0) and np.isnan(out[40, x > 16]).all()


def test_a_pavement_higher_than_the_road_without_a_terrace_behind_it_stays():
    g, w = grid(lambda X, Y: 100 + 1.2 * ((X > 12.4) & (X < 16))), muro(WALL)
    x = (np.arange(g.a.shape[1]) + 0.5) * RES
    lane, m = (np.tile(x > d, (g.a.shape[0], 1)) for d in (16, 12.4))
    assert np.isnan(paved_walls.beside(g.a.astype(float), np.where(lane, 100.0, np.nan), lane, m, 0.0, 40.0, RES, w.points(BOX))).all()


def test_a_wall_between_a_cell_and_its_line():
    w = muro(WALL)
    assert w.between(np.array([[14.0, 20], [10, 20], [12.2, 20]]), np.array([[8.0, 20], [8, 20], [8, 20]])).tolist() == [True, False, False]


def test_two_lines_that_disagree_are_one_surface_unless_the_ground_has_a_step():
    Z = np.tile(np.where(np.arange(20) < 10, 100.0, 100.8), (20, 1))
    slope = np.tile(100 + 0.04 * np.arange(20.0), (20, 1))
    none = np.zeros(Z.shape, bool)
    assert paved_walls.even(slope, Z, 1, none)[5, 9]
    assert not paved_walls.even(Z, Z, 1, none)[5, 9]
    wall = none.copy()
    wall[:, 10] = True
    assert not paved_walls.even(slope, Z, 1, wall)[5, 9]


def smear(X, Y):
    """A yard 6 m over a road, its wall at x = 20-20.4 smeared over 2 m."""
    return 100 + 6 * np.clip((20.4 - X) / 2, 0, 1)


def test_the_paving_on_a_retaining_wall_is_flat_up_to_it():
    g, w = grid(smear), muro([(20, 1), (20.4, 1), (20.4, 39), (20, 39)])
    x = (np.arange(g.a.shape[1]) + 0.5) * RES
    m = np.tile(x < 20.4, (g.a.shape[0], 1))
    D, top = paved_walls.terrace(g.a.astype(float), m, 0.0, 40.0, RES, w.points(BOX))
    assert np.allclose(D[40, x < 20], 106, atol=0.05) and D[40, x > 21].max() < 100.1
    assert top[40, x < 20][-2:].all() and not top[40, x > 21].any()


def test_the_paving_ends_behind_the_face_of_the_wall_under_it():
    g, w = grid(smear), muro([(20, 1), (20.4, 1), (20.4, 39), (20, 39)])
    yard, road = shapely.box(5, 0, 20.4, 40), shapely.box(20.4, 0, 30, 40)
    cut = paved_walls.off_the_face(yard, w.near(yard), g)
    assert not shapely.contains_xy(cut, 20.37, 20) and shapely.contains_xy(cut, 20.3, 20) and cut.geom_type == "Polygon"
    assert paved_walls.off_the_face(road, w.near(road), g) is road
    flat = grid(lambda X, Y: 100 + 0 * X)
    assert paved_walls.off_the_face(yard, w.near(yard), flat) is yard


def test_paving_behind_a_wall_holds_no_spike():
    from scipy.spatial import cKDTree

    import wall_teeth
    P = np.column_stack([np.full(40, 20.0), np.arange(40) * 0.25, np.full(40, 100.0)])
    O = np.tile([1.0, 0.0], (40, 1))
    Q = np.array([[19.0, 5, 106], [21, 5, 106], [19, 5, 100.1], [16, 5, 106]])      # on top, in front, at the foot, far behind
    assert wall_teeth.behind_a_wall(cKDTree(P[:, :2]), P, O, Q).tolist() == [True, False, False, False]


def test_a_stair_between_two_walls_is_not_filled():
    """Two walls 2 m apart, the terrace behind the second: what lies between them is a way down."""
    w = muro([(20, 1), (20.4, 1), (20.4, 39), (20, 39)], [(18, 1), (18.3, 1), (18.3, 39), (18, 39)])
    g = grid(lambda X, Y: 100 + 6 * (X < 18.2))
    x = (np.arange(g.a.shape[1]) + 0.5) * RES
    D, top = paved_walls.terrace(g.a.astype(float), np.tile(x < 20.4, (g.a.shape[0], 1)), 0.0, 40.0, RES, w.points(BOX))
    assert D[40, (x > 18.5) & (x < 20)].max() < 100.1


def test_a_yard_drawn_as_a_wall_is_no_wall_one_stands_on():
    w = muro([(5, 5), (35, 5), (35, 35), (5, 35)])
    assert not len(w.solid.geometries) and w.between(np.array([[6.0, 20]]), np.array([[4.0, 20]])).all()
