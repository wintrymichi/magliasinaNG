"""round_greens.py: a broken green becomes one even dome on the plane of its kerb."""
import numpy as np

import level_shapes as ls
import round_greens as rg

C = np.array([100.0, -50.0])


def middle(rg_=5.0, R=6.6, slope=(0.03, -0.01), up=0.5):
    return {"c": C, "R": R, "rg": rg_, "plane": (*slope, 300.0), "up": up}


def parts(d, rough=0.0):
    out = []
    for m, p, _, _ in rg.faces(d):
        p = p.copy()
        if rough and m == rg.GREEN:
            k = ls.places(p[:, :2])                                # the same place, the same height
            p[:, 2] += (np.random.default_rng(1).random(k.max() + 1) ** 4)[k] * rough
        out.append((m, p.reshape(-1, 3, 3)))
    return out


def test_faces_look_outwards_and_carry_their_normals():
    for d in (middle(), middle(0.0, 2.5, up=0.08)):
        for m, p, n, u in rg.faces(d):
            f = ls.normals_of(p.reshape(-1, 3, 3))
            assert len(p) == len(n) == len(u) and (np.einsum("ij,ij->i", f, n[::3]) > 0.97).all()
            if m == rg.KERB:
                assert (((p.reshape(-1, 3, 3).mean(1)[:, :2] - C) * f[:, :2]).sum(1) > 0).all()
            else:
                assert (f[:, 2] > 0.9).all()


def test_the_middle_is_read_back():
    d, = rg.middles(parts(middle(), rough=1.0))
    assert np.allclose(d["c"], C, atol=0.01) and abs(d["R"] - 6.6) < 0.01 and abs(d["rg"] - 5) < 0.01
    assert np.allclose(d["plane"], (0.03, -0.01, 300.0), atol=0.002)
    assert rg.steep(d) > 0 and not rg.done(d)
    d["up"] = rg.height_of(d)
    new, = rg.middles(parts(d))
    assert rg.steep(new) == 0 and rg.done(new) and rg.DOME[0] * 5 <= d["up"] <= rg.DOME[1] * 5 + 1e-9


def test_things_go_with_the_green():
    d, = rg.middles(parts(middle(), rough=1.0))
    d["up"] = rg.height_of(d)
    top, = [z for z in [ls.on_faces(np.array([[*C, 0.0]]), d["old"], -1e4, 1e4)[2]]]
    P = np.array([[*C, -top[0] + 0.1], [*C, -top[0] + 3.0], [C[0] + 20, C[1], 300.0]])
    dz, of = rg.lifts([(None, d)], P)
    assert of.tolist() == [0, -1, -1] and abs(P[0, 2] + dz[0] - 0.1 - rg.surface(d, P[:1, :2])[0]) < 1e-6


def test_shrubs_stay_on_the_green_and_are_the_same_every_time():
    for r in (3.5, 5.0, 9.0):
        d = middle(r, r + 1.6)
        a = rg.planting(d, sorted(rg.SHRUBS))
        assert a == rg.planting(d, sorted(rg.SHRUBS)) and 4 <= len(a) < 80
        assert max(np.hypot(x - C[0], y - C[1]) for _, x, y, _, _ in a) < 0.75 * r
    assert not rg.planting(middle(2.5, 4.1), sorted(rg.SHRUBS))
