"""street_ground.py: the paint lies over the wear, the lanes of a yard run along its longest side."""
import numpy as np
import pytest

import street_ground as sg


def _quad(x0, y0, x1, y1, z):
    z = np.broadcast_to(z, 4)
    p = np.array([[x0, y0, z[0]], [x1, y0, z[1]], [x1, y1, z[2]], [x0, y1, z[3]]], float)
    return p[[[0, 1, 2], [0, 2, 3]]]


BAR = _quad(0, 0, 4, 0.5, 0.020)
P, T = BAR.reshape(-1, 3), np.arange(6).reshape(-1, 3)
JOINED = np.array([[0, 0, .02], [4, 0, .02], [4, .5, .02], [0, .5, .02]], float), np.array([[0, 1, 2], [0, 2, 3]])


def test_paint_under_the_wear_comes_up_as_one_piece():
    wear = _quad(-1, -1, 2, 2, [0.03, 0.03, 0.03, 0.03])
    dz = sg.lift_of(*JOINED, wear)
    assert np.allclose(dz, 0.010 + sg.CLEAR, atol=1e-6)


def test_paint_over_the_wear_stays():
    assert not sg.lift_of(*JOINED, _quad(-1, -1, 6, 2, 0.0095)).any() or sg.lift_of(*JOINED, _quad(-1, -1, 6, 2, 0.0095)).max() <= 0


def test_a_crest_of_the_wear_inside_a_bar_counts():
    crest = np.array([[[2.0, 0.25, 0.04], [1.0, -1, 0.0], [3.0, -1, 0.0]]])
    assert sg.lift_of(*JOINED, crest).min() == pytest.approx(0.02 + sg.CLEAR, abs=2e-3)


def test_another_road_above_does_not_pull_it_up():
    assert sg.lift_of(*JOINED, _quad(-1, -1, 6, 2, 5.0)).max() <= 0


def test_the_lanes_follow_the_longest_side():
    a = np.deg2rad(33)
    R = np.array([[np.cos(a), np.sin(a)], [-np.sin(a), np.cos(a)]])
    q = _quad(0, 0, 40, 12, 0.0)
    q[..., :2] = q[..., :2] @ R
    lab, way = sg.ways(np.concatenate([q, _quad(100, 0, 120, 9, 0.0)]))
    assert len(way) == 2 and lab[0] == lab[1] != lab[2]
    ang = np.rad2deg(np.arctan2(way[:, 1], way[:, 0]))
    assert abs(ang[lab[0]] - 33) < 2.1 and min(ang[lab[2]], 90 - ang[lab[2]]) < 2.1
