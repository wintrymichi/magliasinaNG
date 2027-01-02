"""paving_gaps.py: thin holes between yards and walls are found and filled at the yard's height, tree pits and open ground stay."""
import numpy as np

import paving_gaps as pg
from scipy.spatial import cKDTree
from test_walk_slabs import m2, sheet


def test_a_slit_is_filled_and_a_tree_pit_stays():
    slit = [sheet(0, 10, 0, 3, 1.0), sheet(0, 10, 3.2, 6, 1.0), sheet(0, 2, 3, 3.2, 1.0), sheet(8, 10, 3, 3.2, 1.0)]          # 6 m by 0.2
    pit = [sheet(20, 30, 0, 3), sheet(20, 30, 4, 7), sheet(20, 24, 3, 4), sheet(25, 30, 3, 4)]                                # a metre square
    T = np.concatenate(slit + pit)
    holes = pg.slits(T, np.ones(len(T), bool))
    assert len(holes) == 1 and np.isclose(holes[0].area, 1.2, atol=0.05)
    f = pg.fill(holes[0], T.reshape(-1, 3), cKDTree(T.reshape(-1, 3)[:, :2]))
    assert np.allclose(f[:, :, 2], 1.0) and np.isclose(m2(f).sum(), holes[0].area)


def test_a_step_between_two_levels_is_no_slit():
    T = np.concatenate([sheet(0, 10, 0, 3, 0.0), sheet(0, 10, 3.2, 6, 2.0), sheet(0, 2, 3, 3.2), sheet(8, 10, 3, 3.2)])
    hole, = pg.slits(T, np.ones(len(T), bool))
    assert pg.fill(hole, T.reshape(-1, 3), cKDTree(T.reshape(-1, 3)[:, :2])) is None
