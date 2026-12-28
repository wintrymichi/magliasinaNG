"""dirt_roads.py: the middle line of a strip of road, the band laid along it, shared corners and the materials."""
import types
import numpy as np
import pytest
import dirt_roads as dr
from road_mesh import TriSurface


class Ground:
    """Flat ground 7 cm under the road."""

    def at(self, x, y):
        return np.full(len(x), 9.93)


def strip(half=1.8, length=60.0, bump=0.0, step=2.0):
    x = np.arange(0, length + 1, step)
    z = 10 + bump * (np.arange(len(x)) % 2)
    a, b = (np.column_stack([x, np.full(len(x), y), z]) for y in (-half, half))
    return np.concatenate([np.stack([a[:-1], a[1:], b[1:]], 1), np.stack([a[:-1], b[1:], b[:-1]], 1)]) + [30.0, 40.0, 0.0]


def line(T, code=2):
    got = dr.middle_lines(T, np.full(len(T), code, np.uint8))
    assert len(got) == 1
    return got[0]


def test_the_middle_line_runs_along_the_road():
    P, half, code = line(strip())
    k = slice(3, -3)
    assert np.abs(P[k, 1] - 40).max() < 0.2 and np.ptp(P[:, 0]) > 50
    assert half[k] == pytest.approx(1.8, abs=0.15) and (code == 2).all()


@pytest.mark.parametrize("kind", dr.KINDS)
def test_a_band_lies_on_the_road_and_reaches_over_its_edge(kind):
    T = strip()
    S = TriSurface(T)
    P, half, _ = line(T)
    F, U = dr.lay(P, half, kind, S, Ground(), 0.0, np.random.default_rng(1))
    n = np.cross(F[:, 1] - F[:, 0], F[:, 2] - F[:, 0])
    assert (n[:, 2] > 0).all()
    V = F.reshape(-1, 3)
    on = np.abs(V[:, 1] - 40) < 1.6
    assert V[on, 2] == pytest.approx(10 + dr.LIFT, abs=1e-3)
    assert 2.0 < np.abs(V[:, 1] - 40).max() < 2.45 and V[:, 2].min() > 9.93
    assert U[..., 0].min() >= 0 and U[..., 0].max() <= 1


def test_uneven_road_gets_more_rows_and_no_holes():
    T = strip(bump=0.12, step=1.0)
    S = TriSurface(T)
    P, half, code = line(T)
    Q, h, c = dr.refine(P, half, code, S)
    assert len(Q) > len(P) and len(Q) == len(h) == len(c)
    F, U = dr.lay(Q, h, "prato", S, Ground(), 0.0, np.random.default_rng(1))
    assert len(dr.clear(F, U, S)[0]) == len(F)


def test_an_even_straight_road_needs_half_the_rows():
    x = np.arange(0, 61, 2.0)
    P, half, code = np.column_stack([x + 30, np.full(len(x), 40.0)]), np.full(len(x), 1.8), np.full(len(x), 2)
    keep = dr.thin(P, half, code, TriSurface(strip()))
    assert keep[[0, 1, -2, -1]].all() and keep.sum() < 0.65 * len(x) and not (~keep[1:] & ~keep[:-1]).any()


def test_varieties_take_turns_and_earth_roads_stay():
    s = np.arange(0, 600, 2.0)
    rng = np.random.default_rng(3)
    for k in range(5):
        got = dr.mixed(np.full(len(s), k), s, rng)
        assert set(got) <= set(dr.MIX.get(k, (k,)))
        assert len(set(got)) == (len(set(dr.MIX[k])) if k in dr.MIX else 1)


def test_corners_are_shared():
    T = strip()
    V, U, N, F = dr.welded(T, T[..., :2] / 4)
    assert len(V) == len(T) + 2 and np.allclose(V[F], T) and np.allclose(N, [0, 0, 1])


def test_materials_keep_name_and_ground():
    old = {"mp_road_dirt__1a2b3c4d": {"name": "mp_road_dirt__1a2b3c4d", "class": "Material", "groundType": "DIRT", "Stages": [{}, {}, {}, {}]},
           "mp_road_asphalt": {"name": "mp_road_asphalt", "class": "Material", "Stages": [{}, {}, {}, {}]}}
    new = dr.materials(old, "levels/x")
    assert new["mp_road_dirt__1a2b3c4d"]["groundType"] == "DIRT" and "base_terra" in new["mp_road_dirt__1a2b3c4d"]["Stages"][0]["baseColorMap"]
    assert "mp_road_asphalt" not in new and sum(k.startswith("mp_sterrata_") for k in new) == len(dr.KINDS)


def test_the_tone_over_the_ground_is_the_games_own():
    """A tone picture drawn by us gave white and black stains in the game (2026-12-28)."""
    new = dr.materials({"mp_path_dirt": {"name": "mp_path_dirt", "Stages": [{}, {}, {}, {}], "groundType": "DIRT"}}, "levels/x")
    st = new["mp_path_dirt"]["Stages"][0]
    assert st["detailMap"].startswith("/assets/") and "detailBaseColorMapStrength" not in st
    old = {"a": {"Stages": [{**st, "detailMap": "/levels/x/" + dr.OLD_TONE, "detailBaseColorMapStrength": 0.6}, {}]}, "b": {"Stages": [{}]}}
    assert dr.mend_tone(old) == 1 and old["a"]["Stages"][0] == st and dr.mend_tone(old) == 0


def test_a_hole_in_the_terrain_is_no_wood():
    """Lugano has opened ground (layer 255) under a track: it is not one of the named layers."""
    ter = types.SimpleNamespace(names=["Grass", "Forest_Floor"], lay=np.array([[0, 1], [255, 1]], np.uint8))
    wood = dr.in_wood(ter)
    assert not wood[1, 0] and not wood[0, 0] and wood[0, 1] == bool(dr.WOOD.match("Forest_Floor"))
