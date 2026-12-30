import math

import numpy as np
import pytest

from shared import ids, turn


def test_names():
    e = {"class": "TSStatic", "shapeName": "/levels/ticino/z/ti_0_0/art/shapes/roads/road_m3_+03_+10_q44_45.cdae", "p": [0, 0, 0]}
    assert ids.object_ids([e]) == ["s:ti_0_0/roads/road_m3_+03_+10_q44_45"] and not ids.editable(ids.object_ids([e])[0])
    e = {"class": "TSStatic", "shapeName": "/levels/italy/art/shapes/x/pump_a.DAE", "g": "props/benzinai", "p": [1.234, -5.678, 0]}
    assert ids.object_ids([e]) == ["i:props/benzinai/pump_a@123,-568"]
    radar = {"class": "TSStatic", "shapeName": "/levels/ticino/z/ti_0_0/art/shapes/props/radars/radar_box.cdae", "g": "props/radars",
             "p": [2, 3, 0]}
    assert ids.object_ids([radar]) == ["i:props/radars/radar_box@200,300"]
    assert ids.parse("i:props/benzinai/pump_a@123,-568~2") == ("props/benzinai/pump_a", 1.23, -5.68)


def test_equal_things_are_numbered_by_height_whatever_their_order():
    types = ["oak", "edge_tuft_a"]
    a, b, g = [0, 1.0, 2.0, 5.0, 10.0, 1.0], [0, 1.0, 2.0, 4.0, 1090.0, 1.0], [1, 1.0, 2.0, 4.0, 0.0, 1.0]
    assert ids.tree_ids([a, b, g], types) == ["i:oak@100,200~2", "i:oak@100,200", None]
    assert ids.tree_ids([b, g, a], types) == ["i:oak@100,200", None, "i:oak@100,200~2"]
    # the mark of a tree that stands alone (yaw + 1080) comes and goes with its neighbours: it does not change the order
    assert ids.tree_ids([[0, 1.0, 2.0, 4.0, 10.0, 1.0], [0, 1.0, 2.0, 4.0, 1084.0, 1.0]], types)[1] == "i:oak@100,200"
    assert ids.tree_ids([b], types, {"i:oak@100,200": "n:abcdef01"}) == ["n:abcdef01"]


@pytest.mark.parametrize("yaw,a,b", [(0, 0, 0), (123.4, 0, 0), (-90, 0, 0), (200, 12, -7), (33, -40, 25), (301, 3, 60)])
def test_forest_angles_there_and_back(yaw, a, b):
    y2, a2, b2 = turn.quat_row(turn.row_quat([0, 0, 0, 0, yaw, 1, a, b]))
    assert abs((y2 - yaw + 180) % 360 - 180) < 1e-6 and abs(a2 - a) < 1e-6 and abs(b2 - b) < 1e-6


def test_yaw_is_counter_clockwise_and_quaternions_agree():
    q = turn.row_quat([0, 0, 0, 0, 90.0, 1])
    assert np.allclose(turn.rotate(q, [1, 0, 0]), [0, 1, 0])
    r = turn.norm([0.1, -0.2, 0.3, 0.9])
    assert np.allclose(turn.mat_quat(turn.quat_mat(r)), r)
    assert np.allclose(turn.quat_mat(turn.mul(q, r)), turn.quat_mat(q) @ turn.quat_mat(r))
    assert turn.angle(q, turn.row_quat([0, 0, 0, 0, 100.0, 1])) == pytest.approx(10)
    assert math.isclose(turn.angle(q, [-v for v in q]), 0, abs_tol=1e-6)
