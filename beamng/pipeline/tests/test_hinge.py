"""network_surface.hinges: two bridges that meet at an angle in the air keep the height of swissTLM3D there."""
import numpy as np

import network
import network_surface as ns


def make(lines):
    segs, st, first, nodes = [], {k: [] for k in ("x", "y", "z_tlm", "seg", "node", "width", "s")}, 0, []

    def node(p):
        for i, q in enumerate(nodes):
            if np.hypot(q[0] - p[0], q[1] - p[1]) < 0.1:
                return i
        nodes.append(p[:2])
        return len(nodes) - 1
    for k, (a, b, bridge) in enumerate(lines):
        Q, s = network.resample(np.array([a, b], float), 2.0)
        n = len(Q)
        ends = [node(a), node(b)]
        nd = np.full(n, -1)
        nd[[0, -1]] = ends
        segs.append({"id": k, "tlm": str(k), "class": "3m Strasse", "kind": "road", "lc": 30.0, "bridge": bridge,
                     "structure": "Bruecke" if bridge else "Keine", "nodes": ends, "n": n, "first": first})
        first += n
        for key, v in zip(st, (Q[:, 0], Q[:, 1], Q[:, 2], np.full(n, k), nd, np.full(n, 3.0), s)):
            st[key].append(v)
    return segs, {k: np.concatenate(v) for k, v in st.items()}, np.array(nodes)


class Ground:
    """A gorge 12 m deep between two roads at 1425 m."""
    a = np.zeros((2, 2))

    def sample(self, x, y):
        return np.where(np.asarray(y) > 0.5, 1413.0, 1425.0)


def test_two_bridges_in_a_v(monkeypatch, tmp_path):
    net = make([((-40, 0, 1425), (0, 0, 1425), False), ((0, 0, 1425), (14, 16, 1424), True),
                ((14, 16, 1424), (30, 0, 1425), True), ((30, 0, 1425), (70, 0, 1425), False)])
    monkeypatch.setattr(network, "load", lambda: net)
    monkeypatch.setattr(ns.Grid, "load", staticmethod(lambda f: Ground()))
    monkeypatch.setattr(ns, "cantonale_hold", lambda st: (np.zeros(len(st["x"]), bool), np.full(len(st["x"]), np.nan)))
    monkeypatch.setattr(ns, "manual_bridges", dict)
    monkeypatch.setattr(ns, "WORK", str(tmp_path))
    monkeypatch.setattr(ns, "ZONE", {"name": "x"})
    assert len(ns.hinges(net[1], net[0])) == 1
    z = ns.solve(verbose=False)[0]
    assert np.abs(z - net[1]["z_tlm"]).max() < 0.7
    monkeypatch.setattr(ns, "ZONE", None)
    assert np.abs(ns.solve(verbose=False)[0] - net[1]["z_tlm"]).max() > 5      # what happened before
