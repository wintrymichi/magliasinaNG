"""kerb_grain.py: the picture of the granite lies on tops and faces as it is, in strips, bends and rings of triangles."""
import kerb_grain as kg
import numpy as np
import pytest

STREAKS = np.full((1, 3), kg.TOP)


def strip(mid, wide):
    """A strip of triangles along the points mid, with the texture coordinates low_kerbs gives: one row of the picture."""
    d = np.gradient(mid, axis=0)
    n = np.c_[-d[:, 1], d[:, 0]] / np.hypot(*d.T)[:, None] * wide / 2
    a, b = mid - n, mid + n
    t = np.concatenate([np.stack([a[:-1], a[1:], b[1:]], 1), np.stack([a[:-1], b[1:], b[:-1]], 1)])
    P = np.concatenate([t, np.zeros((len(t), 3, 1))], 2)
    return P, np.stack([P[:, :, 0] / 4, np.repeat(STREAKS, len(P), 0)], 2)


turn = np.linspace(0, 1.5 * np.pi, 40)
@pytest.mark.parametrize("mid", [np.c_[np.arange(0, 30, 2.0), np.zeros(15)], 9 * np.c_[np.cos(turn), np.sin(turn)]])
def test_a_top_gets_its_grain_in_proportion(mid):
    P, U = strip(mid, 0.4)
    assert (kg.grain(P, U)[0] < 0.01).all()
    got, new = kg.tops(P, U)
    low, high = kg.grain(P, got)
    assert new.all() and low.min() > 0.8 and high.max() < 1.25
    assert got[:, :, 1].max() <= kg.DEEP and np.allclose(got[:, :, 1].min(1), 0, atol=0.01)
    assert not kg.tops(P, got)[1].any()                        # once is enough


def test_a_ring_has_two_sides_as_well():
    a = np.linspace(0, 2 * np.pi, 41)
    P, U = strip(9 * np.c_[np.cos(a), np.sin(a)], 0.4)
    low, high = kg.grain(P, kg.tops(P, U)[0])
    assert np.median(low) > 0.8 and (high > 1.3).sum() <= 4     # where it is cut open


def test_a_deep_face_keeps_its_scale():
    a, b = [0, 0, 1.0], [2, 0, 1.0]
    c, d = [2, 0, 0.0], [0, 0, 0.0]
    P = np.array([[d, c, b], [d, b, a]], float)
    end = kg.DEEP + 0.015
    U = np.array([[[0, end], [0.5, end], [0.5, kg.EDGE]], [[0, end], [0.5, kg.EDGE], [0, kg.EDGE]]])
    got, new = kg.faces(P, U)
    low, high = kg.grain(P, got)
    assert new.all() and np.allclose(low, 1, atol=0.01) and np.allclose(high, 1, atol=0.01)
    assert not kg.faces(P, got)[1].any()


def test_slabs_and_usual_kerb_tops_stay():
    P, U = strip(np.c_[np.arange(0, 30, 2.0), np.zeros(15)], 0.15)
    U[:, :, 1] = (P[:, :, 1] + 0.075) / 1.0
    assert not kg.tops(P, U)[1].any()
