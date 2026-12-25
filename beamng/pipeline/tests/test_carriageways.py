"""carriageways.measure: the edges of the survey beside a one-way line of swissTLM3D."""
import numpy as np
import shapely

import carriageways as c


def test_measure_finds_the_middle():
    # the line lies on the left edge of a carriageway 8 m wide that lies to the right of it (travel north: x 0..8)
    Q = np.column_stack([np.zeros(31), np.linspace(0, 60, 31), np.zeros(31)])
    left, right = c.measure(Q, 8.0, shapely.box(0, -5, 8, 65))
    assert np.abs(left).max() < 0.3 and np.abs(right - 8).max() < 0.3
    left, right = c.measure(Q, 8.0, shapely.box(0, -5, 40, 65))     # a square: no carriageway to measure
    assert np.isnan(left).all()
