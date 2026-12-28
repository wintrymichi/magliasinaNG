"""acqua.py: the water of a brook, and how the region cuts and merges it."""
import os
import sys
import numpy as np
import acqua

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "ticino"))


def test_water_never_climbs():
    z = acqua.falling(np.array([5.0, 4.0, 4.4, 3.0, 3.2, 1.0]))
    assert (np.diff(z) <= 1e-9).all() and abs(z.mean() - 20.6 / 6) < 1e-9


def test_a_way_down_one_brook_and_up_another_is_two():
    P = np.column_stack([np.arange(41) * 3.0, np.zeros(41)])
    z = np.abs(np.arange(41) - 20) * 0.2
    a, b = acqua.valley(P, z)
    assert len(a[0]) == len(b[0]) == 21 and a[1][-1] == b[1][0] == 0
    assert len(acqua.valley(P, np.linspace(5, 0, 41))) == 1


def test_river_cut_at_the_core():
    import region
    o = {"class": "River", "name": "Fiume_000", "persistentId": "x", "nodes": [[-10, 5, 10, 4, 2, 0, 0, 1], [30, 5, 6, 8, 2, 0, 0, 1]]}
    a, = region.cut_river(o, (0, 0, 20, 20), "ti_a")
    b, = region.cut_river(o, (20, 0, 40, 20), "ti_b")
    assert a["nodes"][-1] == b["nodes"][0] == [20.0, 5.0, 7.0, 7.0, 2.0, 0.0, 0.0, 1.0]      # they meet on the edge
    assert a["nodes"][0][0] == 0 and a["name"] == "ti_a_Fiume_000" and a["position"] == a["nodes"][0][:3]
    assert region.cut_river(o, (0, 6, 20, 20), "ti_c") == []
    o["nodes"] = [[1, 5, 9, 4, 2, 0, 0, 1], [1, 25, 8, 4, 2, 0, 0, 1], [9, 25, 7, 4, 2, 0, 0, 1], [9, 5, 6, 4, 2, 0, 0, 1]]
    out = region.cut_river(o, (0, 0, 20, 20), "ti_a")                                       # out and in again
    assert [len(q["nodes"]) for q in out] == [2, 2] and out[0]["name"] != out[1]["name"] and "persistentId" not in out[1]


def test_unified_lake_keeps_the_deepest_volume_and_the_small_ones_stay():
    import region
    lake = [{"class": "WaterBlock", "name": f"LagoDiLugano_{i}", "position": [12.5 + 25 * i, 12.5, 10.0], "scale": [25, 25, s]} for i, s in enumerate((16.0, 40.0))]
    pond = {"class": "WaterBlock", "name": "ti_a_Laghetto00_00", "position": [3.125, 503.125, 10.0], "scale": [6.25, 6.25, 9.0]}
    kept = {"Water": [*lake, dict(pond)]}
    region.unify_water(kept)
    assert pond in kept["Water"]
    assert {o["scale"][2] for o in kept["Water"] if o != pond} == {40.0}


def test_a_level_gravel_lake_is_found_and_a_rough_car_park_is_not():
    from gottardo_laghi import still
    H = np.full((200, 200), 10.0)
    gravel = np.zeros((200, 200), bool)
    gravel[10:80, 10:80] = gravel[110:190, 110:190] = True
    H[110:190, 110:190] += np.random.default_rng(1).normal(0, 0.04, (80, 80))
    m = still(H, gravel, 1.5)
    assert m[40, 40] and not m[110:190, 110:190].any()


def test_water_over_its_bank_is_measured():
    P = np.column_stack([np.arange(10) * 3.0, np.zeros(10)])
    ground = lambda x, y: np.where(y > 4, 12.0, 8.0)                 # a bank on one side only
    assert np.allclose(acqua.spill(P, np.full(10, 6.0), np.full(10, 10.0), ground), 2.0)


def test_a_zone_without_water_gets_its_group(tmp_path):
    f = tmp_path / "level_objects" / "Water" / "items.level.json"
    f.parent.parent.mkdir()
    up = f.parent.parent / "items.level.json"
    up.write_text('{"name":"terrain","class":"SimGroup"}\n')
    acqua.water_group(str(f))
    acqua.water_group(str(f))
    assert acqua.rows_of(str(f)) == [] and [r["name"] for r in acqua.rows_of(str(up))] == ["terrain", "Water"]
