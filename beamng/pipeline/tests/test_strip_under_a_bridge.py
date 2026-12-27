"""A strip of road under a bridge keeps to its own line, however near the bridge's stations are (ti_2_m3, 12880, -16763)."""
import numpy as np
from scipy.spatial import cKDTree


def test_a_strip_does_not_take_the_height_of_the_bridge_over_it(monkeypatch):
    import network_mesh as nm
    monkeypatch.setattr(nm, "ZONE", {"name": "t"})
    net = nm.Network.__new__(nm.Network)
    net.x = np.r_[np.arange(0.0, 40.0, 4.0), np.arange(15.0, 25.0, 0.5)]
    net.y = np.r_[np.zeros(10), np.full(20, 8.0)]
    net.z = np.r_[np.full(10, 232.0), np.full(20, 237.5)]
    net.seg = np.r_[np.zeros(10, int), np.ones(20, int)]
    net.tree = cKDTree(np.column_stack([net.x, net.y]))
    net.polys = [{"own": 0, "segs": {0}}]
    net.path = np.array([True, False])                      # no junction blending
    monkeypatch.setattr(net, "heights", lambda x, y, P, own=None: np.full(len(x), np.nan), raising=False)
    assert net.strip_height(0)([20.0], [7.3]).tolist() == [232.0]
