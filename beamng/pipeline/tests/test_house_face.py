"""house_face.py, undressed.py and the variety of citta.py: what makes one house unlike the next."""
import os
import sys
from types import SimpleNamespace

import numpy as np

import citta
import house_face as hf
import house_looks as hl
import undressed

sys.path.append(os.path.join(os.path.dirname(hl.__file__), "..", "ticino"))


def test_lime_lifts_the_middle_tones_and_keeps_the_dark_ones():
    c = np.array([[0.62, 0.40, 0.28], [0.20, 0.17, 0.15], [0.95, 0.94, 0.92]])
    out = hf.lime(c)
    assert out[0].max() > c[0].max() + 0.05 and np.allclose(out[1:], c[1:], atol=0.02)
    hue = lambda v: (v[1] - v[2]) / (v[0] - v[2])
    assert hue(out[0]) > hue(c[0])                                         # orange towards ochre


def _openings():
    """A window 1 m wide in a wall that looks south, with its two leaves open beside it."""
    n = np.array([0.0, -1.0, 0.0])
    return SimpleNamespace(P=np.array([[0, 0, 5], [-0.78, -0.03, 5], [0.78, -0.03, 5]], float), N=np.array([n] * 3), S=np.array([[1, 1.4], [0.5, 1.4], [0.5, 1.4]]),
                           C=np.array([[255] * 3, [225, 222, 215], [215, 212, 205]], np.uint8), K=np.array(["window0", "louvre", "louvre"]), board=np.zeros(3, bool))


def test_a_house_has_one_tone_of_shutters_and_its_leaves_stand_before_the_wall():
    op = _openings()
    plan = hf.plan(op)
    assert plan == {1: (0, -1, True), 2: (0, 1, True)} or plan == {1: (0, 1, True), 2: (0, -1, True)}
    turned = set()
    for i in range(60):
        q = hl.Quads()
        assert hf.leaves(q, op, plan, [0, 1, 2], f"{i}:7", hl.ATLAS, [(0, 0), (1, 0), (1, 1), (0, 1)]) == 2
        P = np.concatenate([b[0] for b in q.b[(1, hl.ATLAS)]])
        tones = {tuple(c) for b in q.b[(1, hl.ATLAS)] for c in b[2].reshape(-1, 4)}
        assert len(tones) == 1 and P[..., 1].max() < 0.01 and P[..., 1].min() > -0.65        # nothing in the wall
        assert abs(P[..., 2].min() - 4.3) < 0.01 and abs(P[..., 2].max() - 5.7) < 0.01
        turned.add(round(float(P[..., 1].min()), 1))
    assert len(turned) > 3                                                  # flat on the wall, half open, closed


def test_quads_survive_the_way_from_a_worker():
    q = hl.Quads((1.0, 2.0))
    q.add(hl.TRIM, [(0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)], [(0, 0)] * 4)
    q.later.append("a window")
    pack = q.packed()
    out = hl.Quads.unpacked([pack, pack])
    assert len(out.q[hl.TRIM]) == 2 and out.q[hl.TRIM][0][3] == (1.0, 2.0) and pack[1] == ["a window"] and not out.later


def test_window_on_a_garage_door_is_not_drawn_anew():
    n = np.array([0.0, -1.0, 0.0])
    G = [(np.array([0.0, 0, 1.2]), n, (2.5, 2.2), "garage")]
    tree = undressed.cKDTree(np.array([G[0][0]]))
    at = lambda x, z: (np.array([x, 0.0, z]), n, (1.0, 1.2), "win")
    assert undressed._on_one(at(0.5, 1.5), G, tree) and not undressed._on_one(at(2.5, 1.5), G, tree) and not undressed._on_one(at(0.0, 4.2), G, tree)
    assert not undressed._on_one(at(0, 1), [], None)


def test_slabs_and_bricks_have_a_look_of_their_own():
    seen = {}
    for i in range(400):
        for kind in ("bld_panel", "bld_brick"):
            m, c = citta.named(kind, citta.Dice(f"{i}:0"), "x")
            assert m.startswith(kind + "_") and m in citta.WALL_TILE
            back = citta.seen(citta.tint(c, m), m) * 255
            assert np.abs(back - np.minimum(c, 255)).max() < 12
            seen[m] = seen.get(m, 0) + 1
    assert set(seen) == {*citta.LOOKS, citta.ORANGE} and min(seen.values()) > 30
    names = {m["name"] for m in citta.materials()}
    assert set(seen) <= names


def test_far_houses_and_slits_know_every_look():
    import close_walls
    import farbld
    for m in (*citta.LOOKS, citta.ORANGE):
        assert farbld.WALL.match(m) and m in farbld.TEX_MEAN and m.startswith(close_walls.WALLS)


def test_neighbours_of_a_street_differ():
    S = [citta.vary(citta.style("condominio", citta.Dice(f"{i}:3")), citta.Dice(f"{i}:3")) for i in range(40)]
    assert len({(s["wall"], s["base"], s["balcony"], s["rail"], s["field"] is None, s["piers"] is None, s["top"] is None, str(s["shutters"])) for s in S}) > 25
    assert citta.unlike(S[0], S[0]) > max(2.5, np.median([citta.unlike(S[0], s) for s in S[1:]]) + 1)
