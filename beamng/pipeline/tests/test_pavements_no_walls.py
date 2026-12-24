"""A zone without walls (ti_2_0, 2026-12-24): the step stopped with "zero-size array"."""
import numpy as np
from scipy.spatial import cKDTree

import pavements


def test_no_walls():
    lift = pavements.PavementLift.__new__(pavements.PavementLift)
    lift.low = lift.high = cKDTree(np.zeros((5, 2))), np.zeros(5), np.ones(5)
    lift.stones = None
    lift.walls(np.zeros((0, 3, 3)))
    assert lift.stones is None
