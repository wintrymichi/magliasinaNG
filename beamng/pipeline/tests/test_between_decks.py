"""Network.between_decks: the carriageway between a bridge deck and the next road at its height does not fall to the ground."""
import numpy as np
from scipy.spatial import cKDTree

import network_mesh


def net(lines):
    """lines: [(x, z, bridge, kind)], each along y 0-40 and 6 m wide."""
    y = np.linspace(0, 40, 21)
    n = network_mesh.Network.__new__(network_mesh.Network)
    n.x = np.concatenate([np.full(21, float(x)) for x, *_ in lines])
    n.y = np.tile(y, len(lines))
    n.z = np.concatenate([np.full(21, float(z)) for _, z, *_ in lines])
    n.w = np.full(len(n.x), 6.0)
    n.seg = np.repeat(np.arange(len(lines)), 21)
    n.bridge = np.array([b for _, _, b, _ in lines])
    n.segs = [{"class": "Autobahn" if k == "road" and x == 0 else "Ausfahrt"} for x, *_, k in lines]
    n.path = np.array([k == "path" for *_, k in lines])
    n.tree = cKDTree(np.column_stack([n.x, n.y]))
    return n


def at(lines, x=6.0, ground=97.0):
    return float(net(lines).between_decks([x], [20.0], [ground])[0])


def test_the_gap_between_a_deck_and_a_slip_road_is_closed():
    assert abs(at([(0, 100, True, "road"), (12, 100.4, False, "road")]) - 100.2) < 0.05


def test_only_beside_a_bridge_and_between_two_roads():
    assert np.isnan(at([(0, 100, False, "road"), (12, 100.4, False, "road")]))
    assert np.isnan(at([(0, 100, True, "road")]))
    assert np.isnan(at([(0, 100, True, "road"), (12, 100, False, "path")]))
    assert np.isnan(at([(0, 100, True, "road"), (25, 100, False, "road")]))


def test_a_yard_beside_both_and_the_middle_of_a_motorway_stay():
    assert np.isnan(at([(0, 100, True, "road"), (12, 100, False, "road")], x=16.0))
    n = net([(0, 100, True, "road"), (12, 100, True, "road")])
    n.segs[1]["class"] = "Autobahn"
    assert np.isnan(n.between_decks([6.0], [20.0], [97.0])[0])


def test_what_lies_under_the_bridge_stays_there():
    decks = [(0, 100, True, "road"), (12, 100, True, "road")]
    assert np.isnan(at(decks, ground=60.0))                                   # a high viaduct
    assert np.isnan(at(decks + [(8, 96, False, "road")]))                     # a road that passes below
