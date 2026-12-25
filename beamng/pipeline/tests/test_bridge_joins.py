"""bridges.no_parapet_at_joins and the piers of a bridge over another one."""
import numpy as np
import shapely

import bridges


def deck(x0, z, hw=4.0, kind="road", n=21):
    y = np.linspace(0, 40, n)
    P = np.column_stack([np.full(n, float(x0)), y])
    return dict(s={"kind": kind, "id": 0}, P=P, N=np.tile([1.0, 0.0], (n, 1)), z=np.full(n, float(z)), hw=hw,
                foot=shapely.LineString(P).buffer(hw, cap_style="flat"))


class NoNet:
    ptree = None


def test_no_parapet_where_a_lane_joins():
    a, b, high = deck(0, 10), deck(8.3, 10.1), deck(-6, 15)
    bridges.no_parapet_at_joins([a, b, high], NoNet)
    assert not a["joins"][1].any() and a["joins"][0].all()          # b beside it on the right, the higher one is no neighbour
    assert b["joins"][1].all() and not b["joins"][0].any()
    assert not any(j.any() for j in high["joins"])


def test_below():
    a, b = deck(0, 10), deck(1, 16)
    assert bridges._below(a, b) and not bridges._below(b, a)
