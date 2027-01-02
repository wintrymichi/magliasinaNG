"""The railings of hand-made places: found in a made-up mesh beside a made-up road, moved out of the lane, one of two rows left."""
import os
import sys

import numpy as np
import pytest

pytest.importorskip("scipy")
sys.path[:0] = [os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")]
import railings as R  # noqa: E402

BOX = np.array([(0, 2, 1), (1, 2, 3), (4, 5, 6), (5, 7, 6), (0, 1, 4), (1, 5, 4), (2, 6, 3), (3, 6, 7), (0, 4, 2), (2, 4, 6), (1, 3, 5), (3, 7, 5)])


def box(x0, x1, y0, y1, z0, z1):
    return np.array([(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)], float)


def railing(y, x0=0.0, x1=20.0, z=0.0, bars=False, beam=False):
    """(points, triangles) along x"""
    parts = [box(x, x + .05, y - .025, y + .025, z, z + 1.0) for x in np.arange(x0, x1 + .01, 2.0)]
    if beam:
        parts.append(box(x0, x1, y - .04, y + .04, z + .5, z + .8))
    else:
        parts += [box(x0, x1, y - .02, y + .02, z + h, z + h + .04) for h in (.5, 1.0)]
    if bars:
        parts += [box(x, x + .015, y - .007, y + .007, z + .1, z + 1.0) for x in np.arange(x0 + .1, x1, .12)]
    return np.concatenate(parts), np.concatenate([BOX + 8 * i for i in range(len(parts))])


def road(w=3.0):
    q = np.array([(-10, -w, 0), (30, -w, 0), (30, w, 0), (-10, w, 0)], float)
    return R.Tops(q[[[0, 1, 2], [0, 2, 3]]], np.ones(2, bool))


def work(*rails, own=()):
    return R.work([(P, F, ("m%d" % i, 0), True) for i, (P, F) in enumerate(rails)], road(), list(own), None)


@pytest.mark.parametrize("how, kind", [({}, "railing_pipes"), ({"bars": True}, "railing_bars"), ({"beam": True}, "guardrail")])
def test_a_railing_beside_the_road_is_found_with_its_kind(how, kind):
    runs, _, n = work(railing(3.3, **how))
    assert [r.kind for r in runs] == [kind] and n["lane"] == 0 and n["double"] == 0
    assert abs(len(runs[0].line) * R.STEP - 20) < 1.1 and np.abs(runs[0].line[:, 1] - 3.3).max() < .05
    assert np.abs(runs[0].line[:, 2]).max() < .06                # its feet, not its top


def test_one_in_the_lane_goes_to_the_edge():
    runs, _, n = work(railing(1.6))
    assert n["lane"] > 15
    at = np.array([p[1:3] for p in R.pieces(runs[0])])
    assert (at[:, 1] > 3.0).all() and (at[:, 1] < 3.5).all()


def test_one_in_the_middle_of_a_wide_road_goes():
    wide = R.Tops(road(6.0).t, np.ones(2, bool))
    P, F = railing(0.0)
    runs, _, _ = R.work([(P, F, ("m", 0), True)], wide, [], None)
    assert not runs[0].keep.any() and not R.pieces(runs[0])


def test_of_two_rows_the_bars_stay():
    runs, _, n = work(railing(3.6, bars=True), railing(3.3, beam=True))
    kinds = {r.kind: r.keep.all() for r in runs}
    assert kinds["railing_bars"] and not kinds["guardrail"] and n["double"] > 15


def test_the_maps_own_rail_stays_before_a_places_beam_and_goes_before_bars():
    own = np.column_stack([np.arange(0, 20, 2.8), np.full(8, 3.2), np.zeros(8)])
    runs, gone, _ = work(railing(3.6, beam=True), own=[own])
    assert not runs[0].keep.any() and not gone[0].any()
    runs, gone, _ = work(railing(3.6, bars=True), own=[own])
    assert runs[0].keep.all() and gone[0].all()


def test_far_from_a_road_nothing_is_touched():
    assert work(railing(9.0))[0] == [] and work(railing(3.3, z=3.0))[0] == []


def test_the_pieces_close_up_and_look_to_the_road():
    runs, _, _ = work(railing(3.3, beam=True))
    p = [q for q in R.pieces(runs[0]) if not q[6]]
    assert np.diff([q[1] for q in p]).max() <= R.PITCH["guardrail"] + .25
    assert {q[6] for q in R.pieces(runs[0])} == {"", "first", "last"}
    line = runs[0].line
    turn = np.pi if R.faces_road(runs[0], road()) > 0 else 0
    way = np.arctan2(*(line[-1] - line[0])[[1, 0]]) + turn
    assert -np.cos(way) < 0                    # right of the way is the road, to the south


def test_the_old_one_goes_and_the_kerb_under_it_stays():
    P, F = railing(3.3)
    runs, _, _ = work((P, F))
    K = box(0, 20, 3.2, 3.4, -.1, .15)
    away = R.Away(runs)
    assert away.parts(P, F).all() and not away.parts(K, BOX).any()


def test_a_quaternion_lays_the_piece_along_its_way():
    for way, slope in ((0.3, 0.1), (2.5, -0.2), (-1.0, 0.0)):
        x, y, z, w = R.quaternion(way, slope)
        e = np.array([1 - 2 * (y * y + z * z), 2 * (x * y + z * w), 2 * (x * z - y * w)])
        want = np.array([np.cos(way) * np.cos(slope), np.sin(slope), -np.sin(way) * np.cos(slope)])
        assert np.allclose(e, want, atol=1e-6)


def test_a_sunk_one_comes_up_onto_the_pavement():
    q = np.array([(-10, 3, .7), (30, 3, .7), (30, 6, .7), (-10, 6, .7)], float)
    tops = R.Tops(np.concatenate([road().t, q[[[0, 1, 2], [0, 2, 3]]]]), np.array([True, True, False, False]))
    P, F = railing(2.2)
    runs, _, _ = R.work([(P, F, ("m", 0), True)], tops, [], lambda p: np.full(len(p), -2.0))
    at = np.array([p[1:4] for p in R.pieces(runs[0])])
    assert (at[:, 1] > 3.0).all() and np.abs(at[:, 2] - .7).max() < .05


def test_one_on_the_edge_of_a_drop_stays():
    """Via Zurigo, Lugano (2027-01-02): the road ends 20 cm beside the railing, a path lies 1.6 m below it. It was taken for a floating one."""
    q = np.array([[3.3, -20, -1.6], [6, -20, -1.6], [6, 60, -1.6], [3.3, 60, -1.6]], float)
    tops = R.Tops(np.concatenate([road(3.1).t, q[[[0, 1, 2], [0, 2, 3]]]]), np.array([True, True, False, False]))
    P, F = railing(3.3)
    runs, _, n = R.work([(P, F, ("m", 0), True)], tops, [], lambda p: np.full(len(p), -1.6))
    assert n["floating"] == 0 and runs[0].keep.all()
    assert abs(np.median([x[3] for x in R.pieces(runs[0])])) < .1
    # nothing beside it either: it floats
    P, F = railing(3.9)
    _, _, n = R.work([(P, F, ("m", 0), True)], tops, [], lambda p: np.full(len(p), -1.6))
    assert n["floating"] > 5
