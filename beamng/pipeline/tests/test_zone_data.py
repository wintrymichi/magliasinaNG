"""zone_data.py: what a Ticino zone measures itself in place of the Malcantone's files."""
import numpy as np

import zone_data as zd


def test_a_hedge_is_found_and_a_crown_is_not():
    res = 0.5
    chm = np.zeros((160, 160), np.float32)
    chm[40:43, 20:140] = 1.6                               # a hedge 1.5 m thick, 60 m long
    yy, xx = np.mgrid[:160, :160]
    r = np.hypot(yy - 110, xx - 80)
    chm = np.maximum(chm, np.where(r < 24, 9.0 * np.sqrt(np.maximum(1 - (r / 24) ** 2, 0)), 0))      # a tree: its rim is hedge high
    hedge, ang = zd.strips(chm, np.zeros(chm.shape, bool), res)
    assert hedge[40:43, 30:130].mean() > 0.6
    assert not hedge[80:].any()
    a = ang[41, 80] % np.pi
    assert min(a, np.pi - a) < 0.2                         # along the image rows


def test_blocked_cells_and_short_strips_are_no_hedge():
    chm = np.zeros((80, 80), np.float32)
    chm[40:43, 10:70] = 1.5
    blocked = np.zeros(chm.shape, bool)
    blocked[38:46] = True
    assert not zd.strips(chm, blocked, 0.5)[0].any()
    chm[:] = 0
    chm[40:43, 30:36] = 1.5                                # 3 m: a bush
    assert not zd.strips(chm, np.zeros(chm.shape, bool), 0.5)[0].any()


def test_thin_keeps_the_distance():
    P = np.random.default_rng(1).uniform(0, 20, (400, 2))
    k = zd.thin(P, 2.0)
    d = np.hypot(*(P[k][:, None] - P[k][None]).transpose(2, 0, 1)) + np.eye(len(k)) * 9
    assert len(k) > 20 and d.min() > 2.0
    assert len(zd.thin(np.zeros((0, 2)), 2.0)) == 0
