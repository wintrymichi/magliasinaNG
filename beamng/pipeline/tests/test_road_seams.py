"""road_seams: writing the heights back into a DAE (_set_z), finding the step between two pieces of carriageway
(seams) and which side of it goes up (lifts: only the low piece, behind the seam)."""
import re

import numpy as np
import pytest

import road_seams as rs


# ---------------------------------------------------------------- _set_z
DAE = ('<geometry id="g"><float_array id="g-pa" count="6">1 2 3 4 5 6</float_array>'
       '<float_array id="g-na" count="3">0 0 1</float_array></geometry>'
       '<geometry id="g1"><float_array id="g1-pa" count="3">7 8 9</float_array></geometry>')


def _arr(text, aid):
    return np.array(re.search(r'id="%s" count="\d+">([^<]*)<' % aid, text).group(1).split(), float)


def test_set_z_round_trip_and_only_g_pa():
    V = np.array([[10.0, -2.5, 0.12345], [100.0, 0.0, -3.1]])
    out = rs._set_z(DAE, V)
    assert np.allclose(_arr(out, "g-pa"), V.ravel(), atol=1e-4)
    assert np.allclose(_arr(out, "g-na"), [0, 0, 1])
    assert np.allclose(_arr(out, "g1-pa"), [7, 8, 9])          # the next detail level is not touched


def test_set_z_strips_trailing_zeros():
    # "%.4f" grew every array by trailing zeros (CLAUDE.md): they are stripped, and -0 is written 0
    V = np.array([[10.0, 0.5, -0.00001], [2.25, 100.0, 7.0]])
    num = re.search(r'id="g-pa" count="\d+">([^<]*)<', rs._set_z(DAE, V)).group(1)
    assert num == "10 0.5 0 2.25 100 7"


# ---------------------------------------------------------------- seams + lifts
def _grid(x0, x1, y0, y1, z, step=1.0):
    """Faces (k, 3, 3) of a flat strip at height z (a plane z(x, y) when z is callable)."""
    xs, ys = np.arange(x0, x1 + 1e-9, step), np.arange(y0, y1 + 1e-9, step)
    f = z if callable(z) else (lambda x, y: np.full_like(x, z))
    T = []
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            a, b, c, d = (xs[i], ys[j]), (xs[i + 1], ys[j]), (xs[i + 1], ys[j + 1]), (xs[i], ys[j + 1])
            for t in ((a, b, c), (a, c, d)):
                P = np.array(t, float)
                T.append(np.column_stack([P, f(P[:, 0], P[:, 1])]))
    return np.array(T)


def _run(T):
    P = T.reshape(-1, 3)
    root = rs._weld(P)
    F = rs.Faces(T)
    sx, snrm, sdz, sR, splane = rs.seams(T, root, F)
    return P, (sx, snrm, sdz, sR, splane), rs.lifts(P, sx, snrm, sdz, sR, splane)


def test_seam_found_on_the_low_piece_only():
    hi = _grid(0, 4, 0, 4, 0.20)          # the rest of the road
    lo = _grid(4, 8, 0, 4, 0.0)           # the lane meshed 20 cm lower
    P, (sx, snrm, sdz, sR, splane), lift = _run(np.concatenate([hi, lo]))
    assert len(sx) > 0
    assert np.allclose(sx[:, 0], 4.0)                      # on the shared edge
    assert np.allclose(sdz, 0.20) and np.allclose(sR, 12 * 0.20)
    assert np.allclose(snrm, [-1.0, 0.0])                  # pointing away from the low face, into the high one
    assert np.allclose(splane[:, 0], 0.20)


def test_lift_ramps_the_low_piece_and_never_the_high():
    hi = _grid(0, 4, 0, 4, 0.20)
    lo = _grid(4, 8, 0, 4, 0.0)
    T = np.concatenate([hi, lo])
    P, s, lift = _run(T)
    on_hi = np.arange(len(P)) < hi.size // 3
    assert np.all(lift[on_hi] == 0)                         # the higher piece never moves
    at_seam = ~on_hi & np.isclose(P[:, 0], 4.0)
    # full step at the seam: no lip left but the mm of the samples' spacing (SAMPLE m, centred on the edge)
    assert np.allclose(lift[at_seam], 0.20, atol=0.003)
    one_m = ~on_hi & np.isclose(P[:, 0], 5.0)
    R = 12 * 0.20
    assert np.allclose(lift[one_m], 0.20 * 0.5 * (1 + np.cos(np.pi * 1.0 / R)), atol=0.003)
    beyond = ~on_hi & (P[:, 0] >= 4.0 + R)
    assert np.all(lift[beyond] == 0)
    assert np.all(np.diff([lift[~on_hi & np.isclose(P[:, 0], x)].max() for x in range(4, 9)]) <= 1e-12)


def test_no_seam_for_a_joint_or_two_levels():
    for dz in (0.01, 0.5):                                  # under STEP_MIN: a joint; over STEP_MAX: two levels
        T = np.concatenate([_grid(0, 4, 0, 4, dz), _grid(4, 8, 0, 4, 0.0)])
        P, (sx, *_), lift = _run(T)
        assert len(sx) == 0 and not lift.any()


def test_welded_surface_has_no_seam():
    T = _grid(0, 8, 0, 4, lambda x, y: 0.02 * x)            # one piece on a 2 % slope
    P, (sx, *_), lift = _run(T)
    assert len(sx) == 0 and not lift.any()


def test_low_side_told_by_position_not_by_piece():
    # the lower strip also reaches round the high one (an L): corners of the low piece in front of the seam go
    # up, the high piece's corners stay, also those near the seam's other end
    hi = _grid(0, 4, 0, 4, 0.15)
    lo = np.concatenate([_grid(4, 8, 0, 4, 0.0), _grid(0, 8, 4, 6, 0.0)])
    P, (sx, snrm, sdz, *_), lift = _run(np.concatenate([hi, lo]))
    on_hi = np.arange(len(P)) < hi.size // 3
    assert np.all(lift[on_hi] == 0)
    assert lift[~on_hi].max() == pytest.approx(0.15, abs=0.003)
    # every lifted corner lies on the low side of some seam sample (SIDE_TOL)
    up = np.flatnonzero(lift > 0)
    side = ((P[up, None, :2] - sx[None]) * snrm[None]).sum(-1)
    assert np.all(side.min(1) <= rs.SIDE_TOL + 1e-9)
