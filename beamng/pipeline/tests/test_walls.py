"""walls: the side of a wall from the ground beside it (wall_side), the smoothed tops (ring_smooth), the lids
without slivers (_no_slivers) and their small helpers."""
import numpy as np
import pytest
import shapely
import shapely.affinity
from shapely.geometry import Polygon, box

import walls


# ---------------------------------------------------------------- ground: a retaining wall along the x axis
def _terrace(high=5.0, step=0.5):
    """Grid 40 x 40 m (rows ys, columns xs): ground `high` north of the wall (y > 0.2), 0 south of it."""
    xs = np.arange(-20.0, 20.0 + 1e-9, step)
    ys = np.arange(-20.0, 20.0 + 1e-9, step)
    G = np.where(ys[:, None] > 0.2, high, 0.0) * np.ones((1, len(xs)))
    return G, xs, ys


WALL = box(-10.0, -0.2, 10.0, 0.2)          # 0.4 m thick, 20 m long


def test_grid_sample_bilinear():
    xs = np.array([0.0, 1.0, 2.0])
    ys = np.array([0.0, 1.0, 2.0])
    G = xs[None, :] + 10 * ys[:, None]       # plane z = x + 10 y
    z = walls.grid_sample(G, xs, ys, np.array([0.5, 1.25, 0.0]), np.array([0.5, 0.75, 1.0]))
    assert np.allclose(z, [5.5, 8.75, 10.0])


def test_wall_side_high_and_low():
    G, xs, ys = _terrace()
    X = np.array([0.0, 5.0, 0.0, -5.0])
    Y = np.array([1.0, 1.5, -1.0, -2.0])
    side, own = walls.wall_side(WALL, X, Y, G, xs, ys)
    assert np.allclose(side, [5.0, 5.0, -5.0, -5.0])          # high side +, low side -
    assert np.allclose(own, [5.0, 5.0, 0.0, 0.0])


def test_wall_side_reads_beyond_a_smear():
    # the DTM smears the wall into a slope 2 m wide on either side: a vertex on the low side, up the smear,
    # stands higher than the low ground but is still on the low side (it reads 3 m out, beyond the smear)
    G, xs, ys = _terrace()
    G = np.interp(ys, [-2.0, 2.0], [0.0, 5.0])[:, None] * np.ones((1, len(xs)))
    side, own = walls.wall_side(WALL, np.array([0.0]), np.array([-0.5]), G, xs, ys)
    assert G[np.searchsorted(ys, -0.5), 0] > 1.5               # its own height is half way up
    assert side[0] == pytest.approx(-5.0) and own[0] == pytest.approx(0.0)


def test_wall_side_nan_on_the_outline():
    G, xs, ys = _terrace()
    side, own = walls.wall_side(WALL, np.array([3.0, 3.0]), np.array([0.2, 0.22]), G, xs, ys)
    assert np.isnan(side[0]) and np.isnan(own[0])
    assert np.isnan(side[1])                                    # 2 cm out: still on the outline (< 5 cm)


def test_wall_side_flat_ground_is_zero():
    G, xs, ys = _terrace(high=0.0)
    side, own = walls.wall_side(WALL, np.array([2.0, -3.0]), np.array([1.0, -0.6]), G, xs, ys)
    assert np.allclose(side, 0.0) and np.allclose(own, 0.0)


# ---------------------------------------------------------------- ring_smooth
def _square_ring(size=10.0, step=0.5):
    """Closed outline (no repeated first point) of a size x size square, a vertex every step m."""
    t = np.arange(0, size, step)
    return np.vstack([np.column_stack([t, np.zeros_like(t)]), np.column_stack([np.full_like(t, size), t]),
                      np.column_stack([size - t, np.full_like(t, size)]), np.column_stack([np.zeros_like(t), size - t])])


def test_ring_smooth_removes_a_tooth():
    ring = _square_ring()
    z = np.full(len(ring), 2.0)
    z[17] = 4.5                                   # one vertex 2.5 m up (a saw tooth of the caps)
    z[30] = 0.5                                   # one notch
    out = walls.ring_smooth([ring], z)
    assert np.allclose(out, 2.0)


def test_ring_smooth_keeps_a_long_step():
    ring = _square_ring()
    n = len(ring)
    z = np.where(np.arange(n) < n // 2, 2.0, 3.0)   # half the outline (20 m) 1 m higher
    out = walls.ring_smooth([ring], z)
    assert out[n // 4] == pytest.approx(2.0) and out[3 * n // 4] == pytest.approx(3.0)
    assert out.min() >= 2.0 - 1e-9 and out.max() <= 3.0 + 1e-9
    # ramped over about r: the vertices more than r from the step keep their height
    s = np.arange(n) * 0.5
    far = np.minimum(np.abs(s - s[n // 2]), np.abs(s - 0.0))
    far = np.minimum(far, np.abs(s - s[-1] - 0.5))
    assert np.allclose(out[far > walls.TOP_ALONG + 0.01], z[far > walls.TOP_ALONG + 0.01])


def test_ring_smooth_wraps_around_the_closed_ring():
    ring = _square_ring()
    z = np.full(len(ring), 2.0)
    z[0] = 5.0                                     # a tooth at the first vertex: its neighbours are at the end too
    z[-1] = 5.0
    out = walls.ring_smooth([ring], z)
    assert np.allclose(out, 2.0)


def test_ring_smooth_short_ring_is_one_height():
    ring = np.array([[0, 0], [0.5, 0], [0.5, 0.5], [0, 0.5]], float)      # 2 m round: <= 2 r
    out = walls.ring_smooth([ring], np.array([1.0, 1.0, 1.0, 9.0]))
    assert np.allclose(out, 1.0)


def test_ring_smooth_rings_are_independent():
    a, b = _square_ring(), _square_ring() + 100
    za, zb = np.full(len(a), 1.0), np.full(len(b), 7.0)
    out = walls.ring_smooth([a, b], np.r_[za, zb])
    assert np.allclose(out[:len(a)], 1.0) and np.allclose(out[len(a):], 7.0)


# ---------------------------------------------------------------- lids
def test_plane_z():
    t = np.array([[0, 0, 1.0], [2, 0, 1.0], [0, 2, 3.0]])
    assert walls._plane_z(t, 0.0, 1.0) == pytest.approx(2.0)
    assert walls._plane_z(t, 0.0, 10.0) == pytest.approx(3.0)        # clipped to the triangle's heights
    vertical = np.array([[0, 0, 0.0], [1, 0, 0.0], [0, 0, 2.0]])
    assert walls._plane_z(vertical, 0.5, 0.0) == pytest.approx(2.0)  # no plane in plan: its highest corner


def test_xy_width():
    w, i = walls._xy_width([(0, 0), (4, 0), (0, 1)])
    assert w == pytest.approx(4.0 / np.hypot(4, 1)) and i == 1           # longest edge (4,0)-(0,1)
    w, _ = walls._xy_width([(0, 0), (1, 0.001), (2, 0)])
    assert w == pytest.approx(0.001)


def _area(tris):
    return sum(abs(Polygon(t).area) for t in tris)


def test_no_slivers_flips_a_fin():
    # the outline a-b-c-d of a 0.2 m gap with a corner b of almost 180 degrees on the long side a-c: the
    # triangulation joined a, b, c into a sliver 2 mm thin
    a, b, c, d = (0.0, 0.0), (1.0, -0.002), (2.0, 0.0), (1.0, 0.2)
    tris, flips = walls._no_slivers([[a, b, c], [a, c, d]])
    assert flips == 1
    assert min(walls._xy_width(t)[0] for t in tris) > 0.01
    assert _area(tris) == pytest.approx(0.2 + 0.002)                  # the same outline covered
    assert sorted(map(sorted, tris)) == sorted(map(sorted, [[a, b, d], [b, c, d]]))


def test_no_slivers_leaves_good_triangles():
    t = [[(0, 0), (1, 0), (0, 1)], [(1, 0), (1, 1), (0, 1)]]
    out, flips = walls._no_slivers(t)
    assert flips == 0 and out == [list(x) for x in t]


def test_no_slivers_alone_is_left():
    # a sliver with no neighbour across its long edge: nothing to flip with
    out, flips = walls._no_slivers([[(0, 0), (1, 0.001), (2, 0)]])
    assert flips == 0 and len(out) == 1


def test_length_of_a_piece():
    assert walls._length(box(0, 0, 5, 0.3)) == pytest.approx(5.0)
    assert walls._length(shapely.affinity.rotate(box(0, 0, 3, 0.3), 30)) == pytest.approx(3.0)


@pytest.mark.xfail(raises=NameError, strict=True,
                   reason="bug found by the tests (ruff F821): walls.add_photo_pieces uses PIECE, which is defined "
                          "nowhere in walls.py. The function has no caller (the photo wall textures are off, "
                          "config.NO_PHOTO), so no build hits it; calling it raises NameError.")
def test_add_photo_pieces_runs():
    import bng

    class Atlas:
        def add(self, img):
            return 0, (0.0, 0.0, 1.0, 1.0)
    img = np.zeros((8, 16, 3), np.uint8)
    T6 = np.array([[[0, 0, 0], [1, 0, 0], [1, 0, 1], [0, 0, 0], [1, 0, 1], [0, 0, 1]]], float)
    U6 = np.array([[0, 1, 1, 0, 1, 0]], float)
    walls.add_photo_pieces(bng.MeshBuilder(), Atlas(), "w", (img, 1.0, 0.0, 1.0), T6, U6,
                           np.array([0.0]), np.array([1.0]), np.array([0.0]), np.array([1.0]))
