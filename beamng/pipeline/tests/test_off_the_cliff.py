"""network_mesh.off_the_cliff: paving beside a rock face does not climb it, a terrace over a wall stays where it is."""
import numpy as np

import network_mesh as nm


def ground(rise, start=30, width=8):
    """A flat 0, then a face of `rise` m within `width` cells, then flat again."""
    x = np.clip((np.arange(60) - start) / width, 0, 1) * rise
    return np.tile(x, (40, 1))


def test_the_verge_at_the_foot_of_a_cliff_stays_level():
    D = ground(20.0)
    m = np.zeros(D.shape, bool)
    m[:, 10:35] = True                       # the survey's outline reaches 2.5 m into the rock
    Ds, rock = nm.off_the_cliff(D, m)
    assert np.abs(Ds[m]).max() < 0.2 and rock[20, 34] and not rock[20, 12] and not rock[~m].any()
    assert np.ptp(nm.ndi.gaussian_filter(D, 4.0)[m]) > 5.0          # what it was


def test_a_terrace_over_a_wall_keeps_its_height():
    D = ground(4.0, width=2)
    m = np.ones(D.shape, bool)
    Ds, _ = nm.off_the_cliff(D, m)
    assert np.abs(Ds[:, :24]).max() < 0.1 and np.abs(Ds[:, 38:] - 4.0).max() < 0.1


def test_a_steep_lane_is_no_cliff():
    D = np.tile(np.arange(60) * nm.RES * 0.3, (40, 1))
    Ds, rock = nm.off_the_cliff(D, np.ones(D.shape, bool))
    assert not rock.any() and np.allclose(Ds, nm.ndi.gaussian_filter(D, 4.0))
