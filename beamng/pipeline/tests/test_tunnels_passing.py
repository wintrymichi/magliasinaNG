"""tunnels.passing: a long tunnel is built in the zone it crosses without a portal, and only there."""
import numpy as np

import tunnels

CORE = (0.0, 0.0, 100.0 * 76.8, 100.0 * 76.8)


def row(points, joined=(False, False), group=0):
    return ("road", {}, np.array(points, float), list(joined), group)


def test_passing():
    rows = [
        row([[3000, -4000, 500], [3000, 12000, 500]], group=0),                     # through the zone
        row([[3000, 2000, 500], [3000, 12000, 500]], group=1),                      # one portal in the zone
        row([[3000, -200, 500], [3000, 12000, 500]], group=2),                      # portal in the strip built round it
        row([[9000, -4000, 500], [9000, 12000, 500]], group=3),                     # beside the zone
        row([[4000, -30000, 500], [4000, 27000, 500]], group=4),                    # 57 km
        row([[4000, 3000, 500], [4400, 3000, 500]], joined=(True, True), group=4),  # and a short link of it
        row([[5000, -4000, 500], [5000, 3000, 500]], joined=(False, True), group=5),    # two pieces of one tunnel
        row([[5000, 3000, 500], [5000, 12000, 500]], joined=(True, False), group=5),
    ]
    assert tunnels.passing(rows, CORE) == {0, 6, 7}


def test_a_fork_whose_lanes_start_beside_the_line():
    """The north end of the Gotthard road tunnel: the two lanes start 1.4 and 1.3 m beside the end of the tunnel's line."""
    p = {"OBJEKTART": "Autostrasse"}
    rows = tunnels.chain([("road", p, np.array(q, float)) for q in (
        [[0, 0, 500], [0, 5000, 500]],
        [[-1.4, 5000.1, 500], [-5, 5400, 490]],
        [[1.3, 5000, 500], [5, 5400, 490]])])
    assert sorted(r[3] for r in rows) == [[False, False], [True, False]] and len({r[4] for r in rows}) == 1
    # the lanes of a portal 4.6 m apart stay apart
    rows = tunnels.chain([("road", p, np.array(q, float)) for q in ([[0, 0, 500], [0, 900, 500]], [[4.6, 0, 500], [4.6, 900, 500]])])
    assert [r[3] for r in rows] == [[False, False]] * 2
