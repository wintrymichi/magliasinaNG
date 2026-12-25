"""network.lifted: the roundabout of Bellinzona Centro goes up to its true height over the A2."""
import numpy as np
import shapely

import network


def feat(kind, pts, bridge="Keine"):
    return {"props": {"OBJEKTART": kind, "KUNSTBAUTE": bridge}, "parts": [np.array(pts, float)]}


def test_the_roundabout_goes_up_with_its_arms(monkeypatch):
    c = np.array([10252.0, 22390.0])
    ang = np.linspace(0, 2 * np.pi, 41)
    ring = [[*(c + 26 * np.array([np.cos(a), np.sin(a)])), 226.8] for a in ang]
    a2 = feat("Autobahn", [[c[0], c[1] - 400, 225.4], [c[0], c[1] + 400, 225.4]])
    arm = feat("10m Strasse", [ring[0], [c[0] + 100, c[1], 230.0], [c[0] + 160, c[1], 231.4]], "Bruecke")
    ramp = feat("Einfahrt", [ring[30], [c[0] + 5, c[1] - 90, 224.0], [c[0] + 5, c[1] - 168, 225.2]])
    under = feat("4m Strasse", [[c[0] + 60, c[1] - 50, 224.3], [c[0] + 60, c[1] + 50, 224.3]])
    feats = [feat("10m Strasse", ring, "Bruecke"), a2, arm, ramp, under]
    monkeypatch.setattr(network, "ZONE", "z")
    monkeypatch.setattr(network, "_local", lambda part: np.array(part, float))
    monkeypatch.setattr(network.area, "polygon", lambda: shapely.box(7000, 15000, 15500, 23500))
    out = network.lifted(feats)
    assert set(out) == {id(feats[k]) for k in (0, 2, 3)}                       # not the motorway, not the lane under the arm
    assert all(np.allclose(q[:, 2], 231.2) for _, q in out[id(feats[0])])
    rows = out[id(ramp)]
    assert [p["KUNSTBAUTE"] for p, _ in rows] == ["Bruecke", "Keine"]          # it comes down to the ground
    Q = np.concatenate([q for _, q in rows])
    assert abs(Q[0, 2] - 231.2) < 0.01 and abs(Q[-1, 2] - 225.2) < 0.01
    d = np.hypot(*np.diff(Q[:, :2], axis=0).T)
    assert np.abs(np.diff(Q[:, 2])[d > 0.1] / d[d > 0.1]).max() < 0.06
    monkeypatch.setattr(network.area, "polygon", lambda: shapely.box(0, 0, 100, 100))
    assert network.lifted(feats) == {}
