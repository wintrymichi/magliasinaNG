"""Every wall a masonry or a concrete of its own (wall_looks.py)."""
import numpy as np

import wall_looks as wl


def many(cast=False, high=2.0, year=0, house=100.0, motorway=1e9, seen=False, n=3000):
    r = np.random.default_rng(1)
    return [wl.look_of(cast, x, y, high, year, house, motorway, seen) for x, y in r.uniform(-9000, 9000, (n, 2))]


def share(looks, *names):
    return np.mean([v in names for v in looks])


def test_every_kind_of_stone_is_seen_and_none_rules():
    L = many()
    assert set(L) == {"mp_wall_stone_blocks", "mp_wall_stone_rubble", "mp_wall_stone_dry"}
    assert max(share(L, k) for k in set(L)) < 0.55


def test_a_high_wall_is_not_laid_dry():
    assert share(many(high=5.0), "mp_wall_stone_dry") == 0
    assert 0.2 < share(many(high=5.0), "mp_wall_stone_boulders") < 0.4
    assert share(many(high=5.0, house=5.0), "mp_wall_stone_boulders") == 0


def test_beside_a_new_house_or_the_motorway_there_is_concrete():
    cast = [n for n in wl.NAMES if n.startswith(wl.CAST)]
    assert share(many(), *cast) == 0
    assert 0.4 < share(many(year=1975), *cast) < 0.6
    assert 0.6 < share(many(motorway=5.0), *cast) < 0.8
    assert share(many(year=1975, seen=True), *cast) == 0        # a photo knows better
    assert share(many(cast=True), *cast) == 1


def test_a_neighbourhood_mostly_shares_its_masons():
    r = np.random.default_rng(2)
    same = []
    for x, y in r.uniform(-50, 50, (200, 2)) * wl.TOWN:
        x0, y0 = np.floor([x / wl.TOWN, y / wl.TOWN]) * wl.TOWN
        L = [wl.look_of(False, x0 + a, y0 + b, 2, 0, 100, 1e9) for a, b in r.uniform(1, wl.TOWN - 1, (20, 2))]
        same.append(max(np.mean([v == k for v in L]) for k in set(L)))
    assert np.mean(same) > 0.65


def test_walls_that_do_not_touch_are_two():
    P = np.array([[0, 0, 0], [1, 0, 0], [1, 0, 1], [5, 0, 0], [6, 0, 0], [6, 0, 1], [1, 0, 1.001], [1, 0, 0], [2, 0, 0]], float)
    assert wl.parts(P, np.arange(9).reshape(3, 3)).tolist() == [0, 1, 0]


def test_the_pictures_are_those_of_the_game():
    p = wl.pictures()
    assert len(p) == 3 * len(wl.NAMES)
    assert all(v[:4] == b"\x89PNG" for v in p.values())


def test_the_cap_has_a_definition_in_every_level():
    assert wl.cap({"mp_wall_stone_top__aa11bb22": {}, "mp_wall_concrete_top__1a2b3c4d": {}}) == ("mp_wall_concrete_top__1a2b3c4d", None)
    assert wl.cap({"mp_wall_concrete_top": {}}) == ("mp_wall_concrete_top", None)
    name, d = wl.cap({"mp_wall_stone_top__aa11bb22": {"name": "mp_wall_stone_top__aa11bb22", "mapTo": "mp_wall_stone_top__aa11bb22", "Stages": [1]}})
    assert name == "mp_wall_concrete_top__aa11bb22" == d["name"] == d["mapTo"] and d["Stages"] == [1]


def test_a_zone_without_walls(tmp_path, monkeypatch):
    """ti_1_9: no wall, so no materials file of walls either."""
    f = tmp_path / "levels" / "empty" / "main" / "MissionGroup" / "items.level.json"
    f.parent.mkdir(parents=True)
    f.write_text("")
    monkeypatch.setattr(wl, "Around", lambda: None)
    rep = wl.wall_looks_step(str(tmp_path), level="empty")
    assert rep["walls"] == rep["files"] == 0
    assert not (tmp_path / "levels" / "empty" / "art").exists()
