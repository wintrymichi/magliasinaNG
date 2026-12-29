"""A road beside a deck on another level: the width stops at it (network.step_beside), the parapet goes on along it (bridges)."""
import numpy as np
import shapely
from scipy.spatial import cKDTree

import bridges
import network


def beside(z, x=6.0, polys=None, half=None):
    """step_beside of a line along y at x = 0, height 10, with a road at x and height z beside it."""
    y = np.arange(0, 40.1, 2.0)
    n = len(y)
    P, N = np.column_stack([np.zeros(n), y]), np.tile([1.0, 0.0], (n, 1))
    X = np.column_stack([np.full(n, x), y, np.full(n, z), np.zeros(n), np.ones(n)])
    polys = [shapely.box(-5, -5, 4, 45), shapely.box(4, -5, 8, 45)] if polys is None else polys
    return network.step_beside(P, N, np.full(n, 10.0), network.polygon_at(P, polys), X, cKDTree(X[:, :2]),
                               network.polygon_at(X[:, :2], polys), polys, half)


def test_the_width_stops_at_the_border_of_the_lower_road():
    r = beside(9.0)
    assert np.allclose(r[:, 0], 4.0) and np.isinf(r[:, 1]).all()
    assert np.allclose(beside(11.0)[:, 0], 4.0)                           # a higher one too
    assert np.allclose(beside(9.0, x=-6.0, polys=[shapely.box(-4, -5, 5, 45), shapely.box(-8, -5, -4, 45)])[:, 1], 4.0)


def test_a_road_at_its_height_or_far_below_is_no_limit():
    assert np.isinf(beside(9.7)).all() and np.isinf(beside(5.0)).all()


def test_in_one_polygon_only_with_its_own_width():
    one = [shapely.box(-5, -5, 8, 45)]
    assert np.isinf(beside(9.0, polys=one)).all()
    assert np.allclose(beside(9.0, polys=one, half=np.full(21, 1.5))[:, 0], 4.5)


def deck(z=10.0, n=21):
    y = np.linspace(0, 40, n)
    P = np.column_stack([np.zeros(n), y])
    return dict(s={"kind": "road", "id": 0}, P=P, N=np.tile([1.0, 0.0], (n, 1)), z=np.full(n, z), hw=4.0,
                foot=shapely.LineString(P).buffer(4.0, cap_style="flat"), joins=(np.zeros(n, bool), np.zeros(n, bool)))


def test_a_short_piece_of_parapet_on_its_own_goes():
    def ground(x, y):                                                     # 1 m of drop at the left edge for 1 m, 5 m on the right
        return np.where(np.asarray(x) > 0, np.where(np.abs(np.asarray(y) - 20) < 0.5, 9.0, 10.0), 5.0)
    b = deck()
    b["joins"][0][:] = True
    b["joins"][0][10:12] = False
    assert bridges.no_stubs([b], ground) == 1 and b["joins"][0].all() and not b["joins"][1].any()
    b = deck()                                                            # over a real drop it stays
    b["joins"][0][:] = True
    b["joins"][0][10:12] = False
    assert bridges.no_stubs([b], lambda x, y: np.zeros(len(x))) == 0


def test_the_drop_to_the_road_beside_counts():
    n, g = 21, np.full(21, 9.7)
    low = (np.full(n, 8.0), np.full(n, np.inf))
    assert np.allclose(bridges._low(low, 0, g), 8.0) and np.allclose(bridges._low(low, 1, g), 9.7) and bridges._low(None, 0, g) is g
    b = deck()
    args = (b["P"], b["N"], b["z"], 4.0, lambda x, y: np.full(len(x), 9.7), "road", "open")
    assert not len(bridges.deck_geometry(*args)[2]) and len(bridges.deck_geometry(*args, beside=low)[2])


def test_two_decks_with_one_outer_edge_keep_the_parapet(monkeypatch):
    class Net:
        ptree = None
    a, b = deck(), deck()
    monkeypatch.setattr(bridges, "ZONE", {"name": "x"})
    bridges.no_parapet_at_joins([a, b], Net)
    assert not a["joins"][0].any() and not b["joins"][0].any()
