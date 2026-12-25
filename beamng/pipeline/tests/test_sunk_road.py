"""network.sunk: a plain road under a railway embankment that swissTLM3D calls no underpass."""
import numpy as np
import shapely

import network


class Bank:
    """Ground at 100 m, a railway embankment `up` m high at y 45..60."""

    def __init__(self, up):
        self.up = up

    def sample(self, x, y):
        y = np.asarray(y, float)
        return np.where((y > 45) & (y < 60), 100.0 + self.up, 100.2)


def run(monkeypatch, up=5.5, rail_z=106.0, kind=None, zone="z"):
    rail = np.array([[-50, 52, rail_z], [50, 52, rail_z]], float)
    monkeypatch.setattr(network, "ZONE", zone)
    monkeypatch.setattr(network, "_DTM", Bank(up))
    monkeypatch.setattr(network, "_CROSSING", (shapely.STRtree([shapely.LineString(rail[:, :2])]), [rail]))
    p = {"OBJEKTART": "6m Strasse", "KUNSTBAUTE": kind or "Keine"}
    return p, network.sunk(p, np.array([[0, 0, 100], [0, 110, 100]], float))


def test_the_stretch_under_the_tracks_is_an_underpass(monkeypatch):
    p, out = run(monkeypatch)
    assert [q["KUNSTBAUTE"] for q, _ in out] == ["Keine", network.UNDER, "Keine"]
    assert out[0][0] is p and out[2][0] is p
    a, b = out[1][1][[0, -1], 1]
    assert 43 <= a <= 46 and 59 <= b <= 62
    for (_, k), (_, m) in zip(out, out[1:]):
        assert np.allclose(k[-1], m[0])                                  # the pieces share their ends


def test_every_other_road_stays_as_it_is(monkeypatch):
    for kw in (dict(up=2.0), dict(rail_z=101.0), dict(kind="Bruecke"), dict(zone=None)):
        p, out = run(monkeypatch, **kw)
        assert len(out) == 1 and out[0][0] is p
