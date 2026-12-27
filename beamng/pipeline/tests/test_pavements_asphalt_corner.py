"""The carriageway does not go down with the pavement beside it (pavements.PavementLift.at, Ticino zones)."""
import numpy as np
import pavements
from test_pavements_own_street import grid


def lift(dz):
    M = pavements.whole(grid(4, 8, 0, 8, lambda x, y: 10.0))
    left = np.array([[4.0, 4.0, 10.0], [6.0, 4.0, 10.0]])          # of a pavement left in the road shape, the first on the asphalt's edge
    road = grid(0, 4, 0, 8, lambda x, y: 10.0).reshape(-1, 3)
    return pavements.PavementLift(M, np.full(len(M.V), dz), road, left, np.zeros(2)), left


def test_a_corner_shared_with_the_asphalt_stays(monkeypatch):
    # Ascona, ti_m1_2 -6590, 14558: the lake road went 6 m down to the street under it with its pavement
    monkeypatch.setattr(pavements, "ZONE", {"name": "ti_m1_2"})
    L, W = lift(-6.0)
    assert np.allclose(L.at(W, True)[0], [0, -6])
    L, W = lift(0.1)
    assert np.allclose(L.at(W, True)[0], 0.1)                      # onto its kerb as before
