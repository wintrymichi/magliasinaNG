"""edge_bites (notches and steps in the outline of a carriageway) and edge_lips (a slope at every edge that stands over the
ground) on small levels made here."""
import os

import numpy as np
import pytest
import shapely
from shapely.geometry import Polygon, box

import edge_bites as eb
import edge_lips as el
import level_shapes as ls
from road_humps import _faces_uv, _planar
from test_one_ground import LV, level

ROAD = "roads/surfaces", "roads/road_a", "mp_road_asphalt"


def flat(p, z):
    """The mesh of a polygon seen from above, at the heights z(x, y)."""
    t = shapely.get_coordinates(shapely.constrained_delaunay_triangles(shapely.segmentize(p, 4.0))).reshape(-1, 4, 2)[:, :3]
    e, f = t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]
    k = e[:, 0] * f[:, 1] - e[:, 1] * f[:, 0] < 0
    t[k] = t[k][:, ::-1]
    P, T = np.unique(t.reshape(-1, 2), axis=0, return_inverse=True)
    return np.c_[P, z(P[:, 0], P[:, 1])], T.reshape(-1, 3)


def rise(x, y):
    return 30.1 + 0.05 * (y - 20)


def under(x, y):
    return rise(x, y) - 0.1


def faces(root, file="roads/road_a"):
    """The faces of a shape (k, 3, 3), their texture coordinates, and which are tops (not slopes, not skirts)."""
    with open(os.path.join(root, LV, "art/shapes", file + ".cdae"), "rb") as f:
        q = [(V[T], U) for _, V, T, U in _faces_uv(f.read(), "x.cdae")]
    T, U = (np.concatenate(v) for v in zip(*q))
    return T, U, (ls.normals_of(T)[:, 2] > 0.5) & _planar(T, U)


def seen(T):
    return shapely.union_all(shapely.polygons(T[:, :, :2]), grid_size=0.001)


def test_a_notch_is_filled_to_the_straight_line(tmp_path):
    p = box(40, 20, 47, 100).difference(Polygon([(47.1, 50), (46, 51), (47.1, 53)]))
    root = level(tmp_path, under, [(*ROAD, flat(p, rise)), ("roads/surfaces", "roads/road_a_col", ROAD[2], flat(p, rise))])
    r = eb.edge_bites_step(root, workers=1)
    T, U, top = faces(root)
    assert r["pieces"] == r["drawn"] == r["collision"] == 1
    assert seen(T[top]).symmetric_difference(box(40, 20, 47, 100)).area < 0.02
    assert np.allclose(T[top][:, :, 2], rise(*T[top][:, :, :2].transpose(2, 0, 1)), atol=2e-3)
    assert np.allclose(U[top], np.stack([T[top][:, :, 0] / 4, 1 - T[top][:, :, 1] / 4], -1), atol=1e-3)     # the picture goes on
    side = T[~top]
    n = ls.normals_of(side)
    assert len(side) and np.allclose(np.abs(n[:, 2]), 0, atol=1e-6) and (n[:, 0] > 0.9).all()              # a skirt that looks out
    assert seen(faces(root, "roads/road_a_col")[0]).area > 559.9
    assert eb.edge_bites_step(root, workers=1)["pieces"] == 0


def test_a_step_in_the_outline_becomes_a_bend(tmp_path):
    p = box(40, 20, 47, 60).union(box(41.2, 60, 48.2, 100))
    root = level(tmp_path, under, [(*ROAD, flat(p, rise))])
    r = eb.edge_bites_step(root, workers=1)
    T, _, top = faces(root)
    q = seen(T[top])
    assert r["pieces"] == 2 and q.contains(p.buffer(-0.01)) and 1 < q.area - p.area < 3.5
    # no corner turns inwards by more than 50 degrees any more
    c = shapely.get_coordinates(shapely.geometry.polygon.orient(q).simplify(0.01))[:-1]
    d = np.roll(c, -1, 0) - c
    turn = np.degrees(np.arctan2(d[:, 0] * np.roll(d, -1, 0)[:, 1] - d[:, 1] * np.roll(d, -1, 0)[:, 0], (d * np.roll(d, -1, 0)).sum(1)))
    assert turn.min() > -50


@pytest.mark.parametrize("what", ["wall in it", "behind a wall", "over a drop", "green between two roads"])
def test_what_stays_open(tmp_path, what):
    p = box(40, 20, 47, 100).difference(box(46, 50, 47.1, 53))
    along = shapely.LineString([(47, 40), (47, 50), (46, 50), (46, 53), (47, 53), (47, 60)]).buffer(0.2, cap_style="flat", join_style="mitre")
    shapes = {"wall in it": [("walls", "walls/walls_a", "mp_wall", flat(box(45.9, 49.9, 47.3, 53.1), lambda x, y: rise(x, y) + 1))],
              "behind a wall": [("walls", "walls/walls_a", "mp_wall", flat(along, lambda x, y: rise(x, y) + 1))]}.get(what, [])
    if what == "green between two roads":
        p = box(40, 20, 47, 100).union(box(50, 20, 57, 100)).union(box(40, 100, 57, 107))
    root = level(tmp_path, (lambda x, y: rise(x, y) - np.where(x > 46, 3, 0.1)) if what == "over a drop" else under, [(*ROAD, flat(p, rise)), *shapes])
    r = eb.edge_bites_step(root, workers=1)
    T, _, top = faces(root)
    assert r["pieces"] == (2 if what.startswith("green") else 0) and seen(T[top]).area - p.area < 3


def test_the_missing_slopes(tmp_path):
    """East of the road the ground lies 0.3 m lower, west of it at its edge; a yard and a cliff lie beside it farther on."""
    def ground(x, y):
        return 30 - np.where(x > 46, np.where(y > 80, 4, 0.3), 0.02)
    yard = ("roads/surfaces", "roads/road_b", "mp_hard_asphalt", flat(box(47, 50, 52, 65), lambda x, y: 29.75 + 0 * x))
    root = level(tmp_path, ground, [(*ROAD, flat(box(40, 20, 47, 100), lambda x, y: 30 + 0 * x)), yard])
    r = el.edge_lips_step(root, workers=1)
    T, _, top = faces(root)
    s = T[~top]
    m = s.mean(1)
    assert r["pieces"] and seen(T[top]).equals(box(40, 20, 47, 100)) and s[:, :, 0].min() > 44      # none west of the road
    k = (m[:, 1] > 20.8) & (m[:, 1] < 99.5)                                           # (the two ends have some, too)
    s, m = s[k], m[k]
    assert not ((m[:, 1] > 50.8) & (m[:, 1] < 64.2)).any() and m[:, 1].max() < 80     # not over the yard, not at the cliff
    n = ls.normals_of(s)
    assert (n[:, 2] > 0.85).all() and (n[:, 0] > 0.2).all()
    foot = s[s[:, :, 0] > 47.01]
    assert np.allclose(foot[:, 2], 30 - (foot[:, 0] - 47) * el.TAN - el.BURY, atol=0.01) and np.abs(foot[:, 2] - 29.7).max() < 0.08
    assert abs(seen(s).buffer(0.01).area / (foot[:, 0].max() - 47) - 45) < 4          # y 20-50 and 65-80, without gaps
    assert el.edge_lips_step(root, workers=1)["pieces"] == 0


def test_the_round_end_of_a_green(tmp_path):
    """Where two roads meet, the slopes round the green share their feet: no gap between them, none folds."""
    green = shapely.union_all([shapely.Point(60, 60).buffer(1.4), box(60, 58.6, 95, 61.4)])
    p = box(40, 40, 95, 80).difference(green)
    root = level(tmp_path, lambda x, y: 29.75 + 0 * x, [(*ROAD, flat(p, lambda x, y: 30 + 0 * x))])
    el.edge_lips_step(root, workers=1)
    T, _, top = faces(root)
    s = seen(T[~top])
    ring = green.boundary.intersection(box(58, 58.7, 94, 61.3))
    n = ls.normals_of(T[~top])
    assert (n[:, 2] > 0.6).all() and np.median(n[:, 2]) > 0.85
    assert ring.buffer(0.3).intersection(green).difference(s.buffer(0.005)).area < 0.05


if __name__ == "__main__":
    pytest.main([__file__, "-q"])
