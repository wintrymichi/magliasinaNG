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
