"""The mouth of the underpass of Grancia (grancia_portale.py)."""
import numpy as np

import grancia_portale as gp


def up(T):
    return np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])


def test_the_opening_is_free():
    T = gp.face()
    a, b, h = gp.OPEN
    c = T.mean(1)
    assert not ((c[:, 1] > a + 0.01) & (c[:, 1] < b - 0.01) & (c[:, 2] < h - 0.01)).any()
    assert T[..., 0].max() < gp.FACE + 0.1 and T[..., 1].min() == gp.SOUTH and T[..., 1].max() == gp.NORTH


def test_the_face_looks_at_the_road():
    T = gp.face()
    on = (abs(T[..., 0] - gp.FACE) < 1e-6).all(1)
    assert on.sum() == 6 and (up(T[on])[:, 0] > 0).all()
    assert (up(gp.roof())[:, 2] > 0).all() and (up(gp.floor())[:, 2] > 0).all()


def test_the_stair_goes_from_the_bay_to_the_road():
    T = gp.stair()
    flat = up(T)[:, 2] > 1e-6
    z = np.unique(np.round(T[flat][..., 2], 4))
    assert np.allclose(np.diff(z), np.diff(z)[0], atol=2e-4) and 0.15 < np.diff(z)[0] < 0.19
    assert abs(z[-1] - gp.STAIR_Z[1]) < 1e-3 and z[0] > gp.STAIR_Z[0]


def test_what_stood_in_front_goes_back_into_the_face():
    W = np.array([[4445.0, -2594, 297], [4441.0, -2594, 297], [4445.0, -2640, 297]])
    P = W + gp.to_face(W)
    assert abs(P[0, 0] - gp.FACE + 0.05) < 1e-6 and (P[1:] == W[1:]).all() and P[0, 1] < -2594
