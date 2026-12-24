"""facades.facade_polygon: a facade group without triangles is no facade (it stopped the build of a Ticino zone)."""
import numpy as np
import pytest

facades = pytest.importorskip("facades")


def test_no_triangles():
    assert facades.facade_polygon(np.zeros((0, 3, 3)), np.array([1.0, 0.0, 0.0])) is None


def test_one_wall():
    q = np.array([[[0, 0, 0], [4, 0, 0], [4, 0, 3]], [[0, 0, 0], [4, 0, 3], [0, 0, 3]]], float)
    assert abs(facades.facade_polygon(q, np.array([1.0, 0.0, 0.0])).area - 12) < 0.01
