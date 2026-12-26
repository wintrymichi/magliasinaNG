"""A street that runs on what the survey calls a pavement keeps its height (pavements.own_street)."""
import numpy as np
import pavements


def grid(x0, x1, y0, y1, z):
    """Faces of 1 m squares over the rectangle, z(x, y)."""
    out = []
    for x in range(x0, x1):
        for y in range(y0, y1):
            a, b, c, d = ([float(u), float(v), float(z(u, v))] for u, v in ((x, y), (x + 1, y), (x + 1, y + 1), (x, y + 1)))
            out += [[a, b, c], [a, c, d]]
    return np.array(out)


def test_a_street_on_a_pavement_over_the_road_stays():
    # Riazzino, ti_0_2 928, 20408: the cycle road 2 m over the main road that goes down into its underpass
    kerb = pavements.KERB
    pave = grid(8, 14, 0, 40, lambda x, y: 2.0 + kerb if x > 8 else 1.0)        # its first metre leans on the wall
    road = grid(0, 8, 0, 40, lambda x, y: 0.0)
    M, R = pavements.whole(pave), pavements.Mesh(road, np.ones(len(road), bool))
    street = np.array([[11.0, 1.0, 2.0, 3.2], [11.0, 39.0, 2.0, 3.2]])
    touch = pavements.contacts(M, R)
    at = (np.abs(M.V[:, 0] - 11) < 1.5) & (np.abs(M.V[:, 1] - 20) < 15)
    assert pavements.level_heights(M, *touch)[0][at].max() < 1.0                 # as a pavement it goes down to the road
    own = pavements.own_street(M, [street])
    assert own[at].all()
    assert np.allclose(pavements.level_heights(M, *touch, own)[0][at], 2.0 + kerb)


def test_a_street_across_a_pavement_or_under_it_is_no_reason():
    M = pavements.whole(grid(0, 6, 0, 40, lambda x, y: 2.0))
    across = np.array([[-20.0, 20.0, 2.0, 4.0], [20.0, 20.0, 2.0, 4.0]])
    under = np.array([[3.0, 0.0, -3.0, 4.0], [3.0, 40.0, -3.0, 4.0]])
    assert not pavements.own_street(M, [across, under]).any()
