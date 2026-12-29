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


def test_the_parapet_goes_on_along_the_road_before_the_deck():
    """The road goes on 30 m before the deck, the lower one beside it comes up to its height."""
    n = 16
    y = np.linspace(-30, 0, n)
    b = deck()
    b["s"]["nodes"] = [1, 2]
    b.update(beside=(np.full(21, np.inf), np.full(21, np.inf)), top=np.zeros((1, 3, 3)))
    roads = [shapely.box(-8, -30, 4, 40), shapely.box(4, -30, 8, 40)]
    ly = np.arange(-30, 40.1, 2.0)

    def low(y):
        return np.interp(y, [-25, -5], [10.0, 9.0])
    lx = np.column_stack([np.full(len(ly), 6.0), ly, low(ly), np.zeros(len(ly)), np.ones(len(ly))])

    class Net:
        segs = [dict(kind="road", bridge=False, n=n, first=0, nodes=[0, 1])]
        x, y, z = np.zeros(n), np.linspace(-30, 0, n), np.full(n, 10.0)
        polys = [{"geom": g, "cls": "road"} for g in roads]
        ptree = shapely.STRtree(roads)

        def heights(self, X, Y, P):
            return np.where(np.asarray(P) == 0, 10.0, low(Y))
    args = (Net(), lambda x, y: np.full(len(x), 5.0), lx, cKDTree(lx[:, :2]), network.polygon_at(lx[:, :2], roads), roads)
    assert not bridges.parapets_on([b], *args)                            # no road beside this deck
    b["beside"][0][0] = 9.0
    (w,) = bridges.parapets_on([b], *args)
    v = w.reshape(-1, 3)
    assert abs(v[:, 0].max() - 4.0) < 0.05 and v[:, 0].min() > 3.6 and v[:, 1].max() == y[-1]
    assert -21 < v[:, 1].min() < -10 and v[v[:, 1] < v[:, 1].min() + 0.1, 2].max() < 10.3 and v[:, 2].max() == 11.0


def test_no_gap_where_the_drop_is_a_little_less(monkeypatch):
    monkeypatch.setattr(bridges, "ZONE", {"name": "x"})
    s, z = np.arange(0, 20.1, 2.02), np.full(10, 10.0)
    g = z - np.array([0.9, 0.9, 0.5, 0.5, 0.9, 0.9, 0.9, 0.1, 0.1, 0.1])
    assert bridges.parapet_runs(z, g, s) == [(0, 7)]
    g[3] = 9.9
    assert bridges.parapet_runs(z, g, s) == [(0, 2), (4, 7)]


def test_the_asphalt_of_a_deck_has_the_grain_of_the_road():
    import network_mesh
    assert bridges.ASPHALT_TILE == network_mesh.CLASS_MESH["road"][2] == network_mesh.CLASS_MESH["strip_path"][2] == network_mesh.FIXED["sidewalk"][2]
