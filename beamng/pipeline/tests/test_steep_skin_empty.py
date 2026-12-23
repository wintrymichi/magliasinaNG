"""A skin tile wholly under a road: clip_road leaves no point, and clip must still give arrays with their columns
(zone ti_0_0 stopped here on 2026-12-23: IndexError in tile_mesh)."""
import numpy as np
import steep_skin


def test_clip_of_nothing_keeps_its_columns():
    P, N, col, T = steep_skin.clip(np.zeros((0, 3)), np.zeros((0, 3)), np.zeros((0, 5)), np.zeros((0, 3), np.int64),
                                   np.zeros(0))
    assert P.shape == (0, 3) and N.shape == (0, 3) and col.shape == (0, 5) and T.shape == (0, 3)
    parts = {steep_skin.MAT: [P, N, col[:, :4], T], steep_skin.MAT_ROCK: [P.copy(), N.copy(), col[:, :4].copy(), T]}
    steep_skin.border(parts)
    steep_skin.add_parts(None, parts)


def test_clip_cuts_a_triangle():
    P = np.array([[0., 0, 0], [2, 0, 0], [0, 2, 0]])
    p, n, c, t = steep_skin.clip(P, np.tile([0., 0, 1], (3, 1)), np.ones((3, 5)), np.array([[0, 1, 2]]),
                                 np.array([1., -1, -1]))
    assert len(t) == 1 and p.shape[1] == 3 and c.shape == (len(p), 5)
