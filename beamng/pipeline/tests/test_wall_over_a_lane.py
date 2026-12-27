"""No wall of an upper road stands in the lane that passes under it (Castione, ti_2_3, 13067, 25790)."""
import numpy as np
import pytest
from scipy.spatial import cKDTree
import network_mesh as nm
import road_mesh


@pytest.fixture
def net():
    """A road 8 m wide along x at 240 m, a path along y at x = 0."""
    n = nm.Network.__new__(nm.Network)
    a = np.arange(-20.0, 21.0, 2.0)
    o = np.zeros(len(a))
    n.x, n.y, n.z = np.r_[a, o], np.r_[o, a], np.full(2 * len(a), 240.0)
    n.nx, n.ny = np.r_[o, o + 1], np.r_[o + 1, o]
    n.w, n.seg, n.path = np.full(2 * len(a), 8.0), np.r_[o, o + 1].astype(int), np.array([False, True])
    n.tree = cKDTree(np.column_stack([n.x, n.y]))
    return n


def test_only_what_stands_well_over_the_lane(net):
    x, y = np.array([10.0, 10.0, 10.0, 10.0, 0.0]), np.array([0.0, 3.0, 3.8, 0.0, 12.0])
    z = np.array([246.0, 246.0, 246.0, 241.5, 246.0])        # middle, in the lane, along its edge, a step in the road, over a path
    assert net.over_a_lane(x, y, z).tolist() == [True, True, False, False, False]


def test_the_piece_gets_an_underside():
    V = np.array([[0, 0, 5.0], [2, 0, 5.0], [2, 2, 5.0], [0, 2, 5.0]])
    T = np.array([[0, 1, 2], [0, 2, 3]])
    U = road_mesh.underside(V, T, np.array([1]), 0.6).reshape(-1, 3, 3)
    assert len(U) == 1 and np.allclose(U[:, :, 2], 4.4)
    assert np.cross(U[0, 1] - U[0, 0], U[0, 2] - U[0, 0])[2] < 0


def test_a_face_does_not_climb_from_the_lane_to_the_deck(net):
    # a sliver 1 cm wide from the lane up to a deck, the deck itself, and a steep ramp beside the road
    V = np.array([[9, 0, 240.0], [13, 0, 246.8], [13, 0.01, 246.8], [9, 3, 246.0], [13, 3, 246.0], [13, -3, 246.0],
                  [9, 9, 240.0], [10, 9, 246.0], [10, 12, 246.0]])
    T = np.array([[0, 1, 2], [3, 5, 4], [6, 7, 8]])
    assert net.no_tongues(V, T).tolist() == [[3, 5, 4], [6, 7, 8]]
    assert len(net.no_tongues(V, T[1:])) == 2


def test_the_lane_beside_the_end_of_a_bridge_is_not_cut_into_the_abutment(net):
    net.bridge = np.array([False, True])
    net.path = np.array([False, False])
    net.z = np.where(net.seg == 1, 246.0, 240.0)
    x = np.array([1.0, 10.0, 19.0])
    assert net.under_a_bridge(x, np.zeros(3), np.zeros(3, int)).tolist() == [True, True, True]
    net._under = None
    net.z = np.where(net.seg == 1, 241.0, 240.0)             # a bridge no higher than the lane: the cut is a real one
    assert not net.under_a_bridge(x, np.zeros(3), np.zeros(3, int)).any()
