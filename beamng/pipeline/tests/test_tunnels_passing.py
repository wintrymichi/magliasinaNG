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


class Flat:
    """The ground: a road 5 m over the way in its middle."""

    def __init__(self, up=5.0):
        self.up = up

    def sample(self, x, y):
        y = np.asarray(y, float)
        return np.where((y > 12) & (y < 28), 500.0 + self.up, 500.5)


def box(length=40.0, art="3m Strasse"):
    # chain() keeps the cross-section in columns 3 to 5: carriageway, gallery, underpass
    y = np.linspace(0, length, 9)
    Q = np.column_stack([0 * y, y, 0 * y + 500, 0 * y + 3.6, 0 * y, 0 * y + 1])
    return tunnels.Tube("road", {"OBJEKTART": art}, Q)


def test_an_underpass_stays_under_the_road_over_it():
    tb = box()
    tb.under(Flat())
    assert tb.sticks == 0 and tunnels.BOX_CROWN[0] <= tb.crown <= tunnels.BOX_CROWN[1]
    assert (tb.floor + tb.crown + tb.shell)[len(tb.s) // 2] <= 505.0
    tb = box()
    tb.under(Flat(3.0))                                     # too low: it dips, its ends stay
    assert tb.sticks <= tunnels.BOX_STICKS and tb.floor[len(tb.s) // 2] < 500.0 and tb.floor[0] == tb.floor[-1] == 500.0
    tb = box(30.0)                                          # and here its ends are too near
    tb.under(Flat(1.8))
    assert tb.sticks > tunnels.BOX_STICKS
