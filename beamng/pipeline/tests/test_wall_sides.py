"""network_mesh.wall_sides: two roads side by side with a wall between them are two sides of their surface."""
import numpy as np
import shapely

import network_mesh as nm


def test_a_road_on_a_wall():
    H, W = 80, 24
    r = np.arange(H)[:, None] * 0.5
    up = np.repeat(np.arange(W)[None] < 10, H, 0)
    # the upper road leaves the lower one at the top of the window (row 0) and climbs
    Z = np.where(up, 0.12 * r, 0.0) * np.ones((H, W))
    G = np.where(up, 1, 0)
    A = np.repeat(r, W, 1)
    m = np.ones((H, W), bool)
    LR, LD = np.zeros((H, W), bool), np.zeros((H, W), bool)
    LR[:, :-1] = np.abs(np.diff(Z, axis=1)) < nm.STEP_Z
    LD[:-1] = True
    side = nm.wall_sides(Z, G, A, LR, LD, m)
    wall = np.abs(Z[:, 9] - Z[:, 10]) > nm.STEP_Z
    assert wall.sum() > 60 and (side[wall, 9] != side[wall, 10]).all()
    assert len(np.unique(side[wall][:, 10:])) == 1 and len(np.unique(side)) <= 3


def test_no_wall_no_sides():
    m = np.ones((20, 20), bool)
    L = np.ones((20, 20), bool)
    L[:, -1] = L[-1] = False
    assert (nm.wall_sides(np.zeros((20, 20)), np.zeros((20, 20), int), np.zeros((20, 20)), L, L, m) == -1).all()


def test_no_kerb_of_a_subway_wall_across_the_road_over_it(monkeypatch):
    import walls
    F = shapely.box(0, 0, 100, 12)
    V = np.array([[50.0, 3.0], [50.0, 6.0], [50.0, 20.0]])
    way = np.full(3, 305.0)
    monkeypatch.setattr(walls, "ZONE", {"name": "x"})
    assert walls.kerb_across(V, np.array([305.2, 305.2, 304.0]), way, F)
    assert not walls.kerb_across(V, np.array([304.0, 304.0, 306.0]), way, F)      # under the road, or beside it
    monkeypatch.setattr(walls, "ZONE", None)
    assert not walls.kerb_across(V, np.array([305.2, 305.2, 304.0]), way, F)      # the Malcantone as it was
