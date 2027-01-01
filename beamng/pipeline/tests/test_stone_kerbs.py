"""stone_kerbs.py: the pavement ends at its kerb stones, without holes, and long straight edges cost few triangles."""
import numpy as np

import kerb_textures as kt
import stone_kerbs as sk


def strip(x0, x1, y0, y1, z, step=1.0):
    """A level strip as triangles (k, 3, 3), in pieces of `step` along x."""
    out = []
    for a in np.arange(x0, x1, step):
        b = min(a + step, x1)
        p = [(a, y0, z), (b, y0, z), (b, y1, z), (a, y1, z)]
        out += [[p[0], p[1], p[2]], [p[0], p[2], p[3]]]
    return np.array(out, float)


def upright(x0, x1, y, z0, z1, step=1.0):
    out = []
    for a in np.arange(x0, x1, step):
        b = min(a + step, x1)
        p = [(a, y, z0), (b, y, z0), (b, y, z1), (a, y, z1)]
        out += [[p[0], p[1], p[2]], [p[0], p[2], p[3]]]
    return np.array(out, float)


def scene(width=2.0, long=20.0):
    top = strip(0, long, 0, width, 10.12)
    road = strip(-5, long + 5, -6, 0, 10.0)
    kerbs = np.concatenate([upright(0, long, 0, 9.9, 10.12), upright(0, long, width, 10.0, 10.12)])
    return top, kerbs, road


def area(d, m):
    P, T = d["positions"], d["tris"][d["tri_materials"] == m]
    return sk.area2(P, T) / 2


def drawn(width=2.0):
    top, kerbs, road = scene(width)
    M = sk.build(top, kerbs, road)
    of = np.zeros(len(top), int)
    return M, sk.draw(M, of, True)[0].arrays(np.zeros(3)), sk.draw(M, of, False)[0].arrays(np.zeros(3)), len(top) + len(kerbs)


def test_the_stone_lies_only_along_the_road():
    M, *_ = drawn()
    a, b = (M["P"][M["E"][:, i]] for i in (0, 1))
    at_road = (np.abs(a[:, 1]) < 1e-6) & (np.abs(b[:, 1]) < 1e-6)
    assert (M["stone"] == at_road).all() and at_road.any()


def test_stone_and_asphalt_cover_the_old_pavement():
    _, near, far, _ = drawn()
    for d in (near, far):
        stone, walk = area(d, 0), area(d, 1)
        assert stone.min() > -1e-9 and walk.min() > 0
        assert abs(stone.sum() + walk.sum() - 40.0) < 1e-3
    assert abs(area(near, 0).sum() - 20 * sk.WIDTH) < 0.1


def test_straight_edges_are_not_paid_metre_by_metre():
    M, near, _, before = drawn()
    assert M["edges"][1] < 0.4 * M["edges"][0]
    assert len(near["tris"]) < before


def test_a_narrow_pavement_keeps_its_faces():
    _, near, _, _ = drawn(width=0.2)
    assert area(near, 1).min() > 0 and area(near, 0).min() > -1e-9
    assert abs(area(near, 0).sum() + area(near, 1).sum() - 4.0) < 1e-3


def test_the_edge_is_round_and_the_foot_stays():
    _, near, _, _ = drawn()
    P = near["positions"][np.unique(near["tris"][near["tri_materials"] == 0])]
    front = P[(np.abs(P[:, 1]) < 1e-6) & (np.abs(P[:, 0] - 10) < 9.9)]
    assert abs(front[:, 2].min() - 9.9) < 1e-6 and abs(front[:, 2].max() - (10.12 - sk.EDGE)) < 1e-6
    N = near["normals"]
    assert np.allclose(np.linalg.norm(N, axis=1), 1, atol=1e-5)


def test_stones_go_on_round_a_bend():
    a = np.linspace(0, np.pi / 2, 9)
    P = np.c_[5 * np.sin(a), -5 * np.cos(a), 0 * a]
    E = np.c_[np.arange(8), np.arange(1, 9)]
    na, nb, u, ln, _ = sk.corners(P, E, sk.chains(E))
    assert np.allclose(u[1:], u[:-1] + ln[:-1]) and np.allclose(na[1:], nb[:-1])


def test_pictures_repeat_and_are_ours(tmp_path):
    from PIL import Image
    kt.build(str(tmp_path))
    names = sorted(p.name for p in tmp_path.iterdir())
    assert names == ["t_kerb_stone_b.color.png", "t_kerb_stone_nm.normal.png", "t_kerb_stone_r.data.png", "t_walk_ao.data.png", "t_walk_b.color.png",
                     "t_walk_nm.normal.png", "t_walk_r.data.png"]
    im = np.asarray(Image.open(tmp_path / "t_walk_b.color.png"), float)
    assert np.abs(im.reshape(-1, 3).mean(0) - kt.WALK_TONE).max() < 2
    seam = np.abs(im[:, 0] - im[:, -1]).mean()
    assert seam < 1.3 * np.abs(im[:, 500] - im[:, 501]).mean() + 1


def test_a_house_front_gets_the_strip_with_the_dirt():
    from types import SimpleNamespace as Ns
    top, kerbs, road = scene()
    front = Ns(group="buildings")
    L = Ns(shapes=[front], bounds=lambda s: (np.array([5.0, 2.0, 9]), np.array([15.0, 2.1, 20])), tris=lambda s: [("bld", upright(5, 15, 2.1, 9.0, 20.0, 5.0))])
    M = sk.build(top, kerbs, road, L)
    e = M["P"][M["E"]].mean(1)
    assert (M["wall"] == ((e[:, 1] > 1.99) & (e[:, 0] > 5) & (e[:, 0] < 15))).all() or 8 < sum(
        np.linalg.norm(np.diff(M["P"][M["E"][i]], axis=0)) for i in np.flatnonzero(M["wall"])) <= 20
    d = sk.draw(M, np.zeros(len(top), int), True)[0].arrays(np.zeros(3))
    assert abs(area(d, 0).sum() + area(d, 1).sum() - 40.0) < 1e-3              # nothing twice, no hole
    v = (1 - d["uvs"][np.unique(d["tris"][d["tri_materials"] == 0]), 1]) * kt.SPAN_M
    assert v.max() <= kt.GUTTER_AT + kt.GUTTER_M + 1e-6 and (v > kt.GUTTER_AT - 1e-6).any()


def test_the_joints_lie_square_to_the_kerb():
    c, s = np.cos(np.radians(30)), np.sin(np.radians(30))
    P = np.array([[0.0, 0, 0], [10 * c, 10 * s, 0], [10 * c - 2 * s, 10 * s + 2 * c, 0], [-2 * s, 2 * c, 0]])
    t = sk.turns(P, np.array([[0, 1, 2], [0, 2, 3]]), np.array([[0, 1], [1, 2]]), np.array([True, False]))
    assert np.allclose(t, np.radians(30))


def test_no_earth_over_the_even_top_of_a_raised_square():
    """ti_0_m1: the old top of the car park went up and down with the ground, the even one had its humps of earth on it."""
    import types
    n = 24
    z = np.zeros((n, n))
    z[8:14, 8:14] = 0.4                                           # the hump
    z[2:4, 2:4] = 3.0                                             # a terrace over another corner: no hump
    maxh = 100.0
    ter = types.SimpleNamespace(x0=0.0, y0=0.0, z0=0.0, sq=1.0, n=n, maxh=maxh, q=np.rint(z / maxh * 65535).astype("<u2"))
    ter.at = lambda x, y: z[np.rint(y).astype(int), np.rint(x).astype(int)]
    g = np.arange(1, 21, 1.0)
    P = np.array([(x, y, 0.2) for y in g for x in g])
    i = np.arange(len(P)).reshape(len(g), -1)
    F = np.concatenate([np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:]], -1).reshape(-1, 3), np.stack([i[:-1, :-1], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 3)])
    q, rep = sk.ground_under(ter, [[(1, P, np.tile([0.0, 0, 1], (len(P), 1)), P[:, :2], F)]])
    h = q * maxh / 65535
    assert h[8:14, 8:14].max() < 0.2 and h[2:4, 2:4].min() > 3 - sk.HUMP and rep["terrain_lowered"] >= 36
    assert (z - h).max() <= sk.HUMP + 0.01
