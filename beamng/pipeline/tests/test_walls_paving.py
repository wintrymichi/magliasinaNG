"""walls.under_paving: a supporting wall under the edge of a street keeps its top under the paving."""
import numpy as np
import shapely

import walls


def test_only_a_wall_inside_the_paving_without_higher_ground_is_flush():
    ctx = {"paving": shapely.box(0, 0, 10, 100).buffer(-walls.FLUSH_IN)}
    # in the paving, its outer face, a wall beside the road, a bank 2 m high behind it
    V = np.array([[9.5, 50], [10.1, 50], [11.0, 50], [9.5, 60]])
    zhi = np.array([300.1, 300.1, 300.1, 302.0])
    assert walls.under_paving(ctx, V, zhi, np.full(4, 300.0), 0.7).tolist() == [True, True, False, False]
    assert not walls.under_paving({}, V, zhi, np.full(4, 300.0), 0.7).any()
