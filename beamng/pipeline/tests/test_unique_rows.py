"""lod.unique_rows gives what np.unique(axis=0) gives, whether the columns fit in one 64-bit number or not."""
import numpy as np
import pytest

import lod


@pytest.mark.parametrize("span", [1, 7, 10 ** 6, 10 ** 9, 2 ** 40])
def test_as_np_unique(span):
    rng = np.random.default_rng(1)
    K = rng.integers(-span, span + 1, (500, 4))[rng.integers(0, 500, 3000)]
    _, first, inv = np.unique(K, axis=0, return_index=True, return_inverse=True)
    f, i = lod.unique_rows(K)
    assert np.array_equal(f, first) and np.array_equal(i, inv.ravel())
