"""sett_edges.py and false_kerbs.py: a straight border between asphalt and setts with nothing lost, lines along the road on setts, a second kerb inside a lens."""
import numpy as np
import shapely

import false_kerbs as fk
import sett_edges as se
from test_walk_slabs import m2, sheet


def road(bulge):
    """A road of 8 m along x: setts from about x = 10 on, whose border leaves the straight line by `bulge`."""
    asphalt = shapely.Polygon([(0, 0), (10, 0), (10 + bulge, 4), (10, 8), (0, 8)])
    return shapely.box(0, 0, 20, 8).difference(asphalt), asphalt


def test_a_bulge_goes_to_the_other_side():
    for bulge in (3.0, -3.0):
        stone, asphalt = road(bulge)
        gone, come, lines = se.straighten(stone, asphalt)
        now = stone.difference(gone).union(come)
        assert len(lines) == 1 and np.isclose(now.area, 80, atol=0.6)
        assert now.symmetric_difference(shapely.box(10, 0, 20, 8)).area < 0.6


def test_a_straight_border_and_a_long_side_stay():
    stone, asphalt = road(0.02)
    assert not se.straighten(stone, asphalt)[2]
    assert not se.straighten(shapely.box(0, 0, 60, 4), shapely.box(0, 4, 60, 8))[2]


def test_a_cut_loses_nothing():
    P = np.array([[0.0, 0, 1], [4, 0, 1], [0, 4, 2]])
    a, b = se.cut(P, shapely.box(-1, -1, 1.5, 9))
    area = [m2(np.concatenate([t, 0 * t[:, :, :1]], 2)).sum() for t in (a, b)]
    assert np.isclose(sum(area), 8) and 0 < area[0] < 8


def test_lines_along_go_and_what_lies_across_stays():
    stone = shapely.box(0, 0, 60, 8)
    centre, stop, arrow = sheet(5, 11, 3.9, 4.05), sheet(20, 20.3, 0.5, 4), sheet(30, 31, 2, 3)
    gone = se.lines_on(stone, np.concatenate([centre, stop, arrow]))
    assert gone[:len(centre)].all() and not gone[len(centre):].any()


def test_a_line_on_the_asphalt_stays():
    assert not se.lines_on(shapely.box(0, 0, 10, 8), sheet(20, 26, 4, 4.1)).any()


def test_only_the_stone_between_the_road_and_the_lens_goes():
    ring = shapely.box(0, 0, 20, 2).difference(shapely.box(1, 0.3, 19, 1.7))
    left = fk.split(ring, shapely.box(1, 0.3, 19, 1.7), shapely.box(-5, -8, 25, 0))
    assert left.intersection(shapely.box(3, -1, 17, 0.3)).area < 0.1          # the near stone
    assert left.intersection(shapely.box(3, 1.7, 17, 2)).area > 0.9 * 14 * 0.3
