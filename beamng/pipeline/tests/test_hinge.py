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


def test_a_deck_keeps_to_its_height(monkeypatch, tmp_path):
    """The roundabout over the A2 at Bellinzona: a deck that rises between two ends on the ground sank to a line between them."""
    net = make([((-80, 0, 100), (0, 0, 100), False), ((0, 0, 100), (80, 0, 106), True), ((80, 0, 106), (160, 0, 100), True),
                ((160, 0, 100), (240, 0, 100), False)])
    flat = type("Flat", (), {"a": np.zeros((2, 2)), "sample": lambda self, x, y: np.full(np.shape(x), 100.0)})
    monkeypatch.setattr(network, "load", lambda: net)
    monkeypatch.setattr(ns.Grid, "load", staticmethod(lambda f: flat()))
    monkeypatch.setattr(ns, "cantonale_hold", lambda st: (np.zeros(len(st["x"]), bool), np.full(len(st["x"]), np.nan)))
    monkeypatch.setattr(ns, "manual_bridges", dict)
    monkeypatch.setattr(ns, "WORK", str(tmp_path))
    top = np.abs(net[1]["x"] - 80) < 1
    monkeypatch.setattr(ns, "ZONE", {"name": "x"})
    assert ns.solve(verbose=False)[0][top].min() > 104.5
    monkeypatch.setattr(ns, "ZONE", None)
    assert ns.solve(verbose=False)[0][top].max() < 103                          # what happened before


def test_a_deck_high_over_the_valley(monkeypatch):
    """The A2 in the Leventina, 45 m over the ground: only a bridge of a Ticino zone may be so far from it."""
    zt, d = np.array([800.0, 800, 800, np.nan]), np.array([755.0, 755, 790, 755])
    bridge = np.array([True, False, False, True])
    monkeypatch.setattr(ns, "ZONE", {"name": "x"})
    assert ns.deck_known(zt, d, bridge).tolist() == [True, False, True, False]
    monkeypatch.setattr(ns, "ZONE", None)
    assert ns.deck_known(zt, d, bridge).tolist() == [False, False, True, False]
