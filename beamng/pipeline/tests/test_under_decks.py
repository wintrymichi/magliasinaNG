"""under_decks: a roof that stands out of the bridge above it goes below the slab, a corner beside the bridge steps aside."""
import numpy as np

import level_shapes as ls
import under_decks as ud
from lane_clear import pieces


def quad(a, b, c, d):
    a, b, c, d = (np.array(p, float) for p in (a, b, c, d))
    return np.array([[a, b, c], [a, c, d]])


def box(x0, y0, x1, y1, h):
    c = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    walls = [quad((*p, 0), (*q, 0), (*q, h), (*p, h)) for p, q in zip(c, c[1:] + c[:1])]
    return np.concatenate(walls + [quad(*[(*p, h) for p in c])])


DECK = quad((0, 0, 15), (100, 0, 15), (100, 20, 15), (0, 20, 15))


def ground(x, y):
    return np.zeros(len(np.atleast_1d(x)))


def run(T):
    out, stay = ud.changes(ud.deck_points(DECK, ground), DECK, T, pieces(T.reshape(-1, 3), np.arange(3 * len(T)).reshape(-1, 3)), ground)
    W = T.reshape(-1, 3)
    return (W + ud.put_right(out)(W, True, None, None)).reshape(-1, 3, 3), out, stay


def test_a_house_under_the_deck_is_squeezed_and_its_neighbour_is_not():
    low = box(60, 5, 70, 15, 9)
    T, out, stay = run(np.concatenate([box(20, 5, 40, 15, 16), low]))
    assert not stay and len(out) == 1
    assert abs(T[:10, :, 2].max() - (15 - ud.SLAB - ud.ROOM)) < 0.02 and T[:10, :, 2].min() == 0
    assert np.array_equal(T[10:], low)
    assert not run(T)[1]                                         # a second run finds nothing


def test_a_corner_over_the_edge_steps_aside():
    T, out, stay = run(box(20, 18.5, 40, 60, 16))
    assert not stay and out[0]["band"] is not None
    assert abs(T[:, :, 1].min() - 20.0 - ud.ROOM) < 0.02 and T[:, :, 2].max() == 16
    assert not run(T)[1]


def test_what_cannot_be_put_right_is_named():
    T = box(20, 10, 40, 60, 16)                                  # half the deck, and only a fifth of the house
    new, out, stay = run(T)
    assert not out and len(stay) == 1 and np.array_equal(new, T)
    assert run(box(20, 18, 40, 60, 40))[1:] == ([], [])          # a tall house beside the bridge is none of its business
    assert run(box(20, 5, 40, 15, 14))[1:] == ([], [])           # nor one that ends below the slab


def test_moved_takes_a_way_to_any_side():
    import cdae
    P, T = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0]], float), np.array([[0, 1, 2]])

    class Files:
        def read(self, name):
            return cdae.encode(P, T, material="m")
    s = ls.Shape("a.cdae", [10, 0, 0], None, None, "", None, None)
    d = cdae.decode(ls.moved(Files(), s, lambda W, f, N, U: np.where(W[:, :1] > 10.5, [[2.0, 0, -1.0]], 0.0)))
    V = cdae.mesh_arrays(cdae.finest_meshes(d)[0])["verts"]
    assert np.allclose(np.sort(V[:, 0]), [0, 3, 3]) and np.isclose(V[:, 2].min(), -1) and d["bounds"][3] >= 3
