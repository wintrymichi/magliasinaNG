"""Portals of the Ticino zones that stood on other roads (2026-12-26)."""
import numpy as np
import pytest
import tunnels


def outside(lines):
    """tunnels.Outside of [(class, separated, points, width)], points every 2 m."""
    segs, st = [], {k: [] for k in ("x", "y", "z_tlm", "seg", "width")}
    for k, (cls, sep, a, b, w) in enumerate(lines):
        n = max(int(np.hypot(*(np.subtract(b, a)[:2])) / 2), 1) + 1
        P = np.linspace(a, b, n)
        segs.append({"kind": "road", "class": cls, "separated": sep})
        for name, v in zip(st, (P[:, 0], P[:, 1], P[:, 2], np.full(n, k), np.full(n, w))):
            st[name].append(v)
    return tunnels.Outside(segs, {k: np.concatenate(v) for k, v in st.items()})


@pytest.fixture
def tube():
    """40 m along x, its first portal at the origin, looking to -x."""
    return tunnels.Tube("road", {"OBJEKTART": "4m Strasse"}, [[0, 0, 100.0], [20, 0, 100], [40, 0, 100]])


def test_a_two_way_tube_starts_between_the_lines_of_its_lanes():
    lanes = outside([("Autostrasse", True, (0, 2.8, 100), (-30, 2.8, 100), 11.0), ("Autostrasse", True, (-30, -2.2, 100), (0, -2.2, 100), 7.0)])
    p, t = np.array([0.0, 0, 100]), np.array([-1.0, 0])
    move, w = lanes(p, t, False)
    assert np.allclose(move, [0, 0.3]) and w == pytest.approx(14.0)
    assert np.allclose(lanes(p, t)[0], [0, -2.2])                                # a one-way tube: its own lane


def test_a_portal_on_a_street_goes_back(tube):
    street = ("4m Strasse", False, (0, -30, 100), (0, 30, 100), 5.0)
    off = tube.trim(outside([street, ("3m Strasse", False, (-30, 0, 100), (0, 0, 100), 3.2)]))
    assert off == [6.0, 0.0] and tube.P[0, 0] == pytest.approx(6.0, abs=0.01) and tube.s[0] == 0 and tube.length == pytest.approx(34.0, abs=0.01)
    assert tube.P[0, 0] - tunnels.PORTAL_OUT - tunnels.HEAD >= 2.49              # the headwall is off the street
    assert len(tube.s) == len(tube.P) == len(tube.half) == len(tube.open_side) == len(tube.floor)


def test_a_portal_stays_where_no_street_crosses(tube):
    link = ("Verbindung", False, (0, -4, 100), (0, 4, 100), 5.0)                 # joins the two lanes of the road itself
    high = ("4m Strasse", False, (0, -30, 106), (0, 30, 106), 5.0)
    assert tube.trim(outside([("4m Strasse", False, (-30, 0, 100), (0, 0, 100), 4.5), link, high])) == [0.0, 0.0]


def test_the_headwall_stays_under_the_road_over_the_portal(tube):
    road = np.column_stack([np.full(61, -2.0), np.arange(-30.0, 31), np.full(61, 106.9), np.full(61, 4.5)])
    tunnels.low_heads([tube], road)
    assert tube.head_up_at[1] == tube.head_up
    top = tube.floor[0] + tube.crown + tube.shell + tube.head_up_at[0] + 0.3
    assert tube.head_up_at[0] == 0.0 or top <= 106.9
    tube.head_up_at = [tube.head_up] * 2
    road[:, 2] = 120.0
    tunnels.low_heads([tube], road)
    assert tube.head_up_at == [tube.head_up] * 2
