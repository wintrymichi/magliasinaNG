"""network.hanging: the stretch of a road that runs on in the air where it leaves a bridge is a bridge too."""
import numpy as np
from scipy.spatial import cKDTree

import network


class Gorge:
    """Ground at 100 m, `deep` m lower between x 50 and `end`."""

    def __init__(self, deep, end):
        self.deep, self.end = deep, end

    def sample(self, x, y):
        x = np.asarray(x, float)
        return np.where((x > 50) & (x < self.end), 100.0 - self.deep, 100.0)


def run(monkeypatch, cls="Ausfahrt", deep=3.0, end=80, beside=5.0, structure="Keine", zone="z"):
    deck = np.array([[x, beside, 100.0] for x in range(0, 200, 2)])
    monkeypatch.setattr(network, "ZONE", zone)
    monkeypatch.setattr(network, "_DTM", Gorge(deep, end))
    monkeypatch.setattr(network, "_DECK_ENDS", (cKDTree(deck),))
    p = {"OBJEKTART": cls, "KUNSTBAUTE": structure}
    return p, network.hanging(p, np.array([[0, 0, 100], [400, 0, 100]], float))


def test_a_slip_road_beside_its_viaduct(monkeypatch):
    p, out = run(monkeypatch)
    assert [q["KUNSTBAUTE"] for q, _ in out] == ["Keine", "Bruecke", "Keine"]
    assert out[0][0] is p and p["KUNSTBAUTE"] == "Keine"
    a, b = out[1][1][[0, -1], 0]
    assert 49 <= a <= 51 and 79 <= b <= 81
    for (_, k), (_, m) in zip(out, out[1:]):
        assert np.allclose(k[-1], m[0])                                  # the pieces share their ends


def test_a_motorway_on_a_long_structure(monkeypatch):
    """The A2 at Maroggia: 250 m in the air, no bridge of swissTLM3D near."""
    _, out = run(monkeypatch, "Autobahn", end=300, beside=500.0)
    assert [q["KUNSTBAUTE"] for q, _ in out] == ["Keine", "Bruecke", "Keine"]


def test_a_motorway_whose_line_runs_along_the_foot_of_a_wall(monkeypatch):
    """The A2 between Capolago and Maroggia: the line is the carriageway's left edge, on firm ground; the lanes to its right stand in the air."""
    class Slope:
        def sample(self, x, y):
            x, y = np.asarray(x, float), np.asarray(y, float)
            return np.where((y < -2) & (x > 50) & (x < 300), 97.0, 100.0)
    monkeypatch.setattr(network, "ZONE", "z")
    monkeypatch.setattr(network, "_DTM", Slope())
    monkeypatch.setattr(network, "_DECK_ENDS", (cKDTree(np.array([[0.0, 500.0, 100.0]])),))
    Q = np.array([[0, 0, 100], [400, 0, 100]], float)
    kinds = lambda one_way, Q: [q["KUNSTBAUTE"] for q, _ in network.hanging(
        {"OBJEKTART": "Autobahn", "KUNSTBAUTE": "Keine", "RICHTUNGSG": one_way}, Q)]
    assert kinds("Wahr", Q) == ["Keine", "Bruecke", "Keine"]
    assert kinds("Wahr", Q[::-1]) == ["Keine"]                           # the slope lies to its left: nothing to do with it
    assert kinds("Falsch", Q) == ["Keine"]                               # one line for both ways is the middle of the road


def test_every_other_road_stays_as_it_is(monkeypatch):
    for kw in (dict(deep=0.6), dict(end=300), dict(beside=60.0), dict(structure="Bruecke"), dict(cls="1m Weg"), dict(zone=None)):
        p, out = run(monkeypatch, **kw)
        assert len(out) == 1 and out[0][0] is p, kw
