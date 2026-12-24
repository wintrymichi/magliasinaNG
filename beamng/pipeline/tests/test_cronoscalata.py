"""cronoscalata.py: which places the cut keeps, and the level names it rewrites."""
import json
import numpy as np
import cronoscalata as c


def test_area_keeps_the_corridor_inside_the_window():
    a = c.Area([[0, 0, 0], [1000, 0, 0]], (-3000, -3000, 3000, 3000), 1200.0)
    assert a.keep(500, 0)                      # on the road
    assert a.keep(500, 1150)                   # in the corridor
    assert not a.keep(500, 1300)               # beyond it
    assert a.keep(500, 1300, 150.0)            # beyond it, but its bounds reach in
    assert not a.keep(-2000, 0)                # 2 km before the start
    assert not a.keep(5000, 0, 1000.0)         # outside the window
    assert a.inside(2900, 2900) and not a.inside(3100, 0)
    d = a.distance(np.array([0.0, 1000.0]), np.array([600.0, 0.0]))
    assert abs(d[0] - 600) < c.GRID and d[1] < c.GRID


def test_relevel_rewrites_paths_and_mission_ids_only():
    t = ('{"shapeName":"/levels/magliaso_pura/art/x.cdae","set":"magliaso_puraTerrainMaterialTextureSet",'
         '"k":"magliaso_pura/timeTrial/001-Magliaso_Pura","d":"/gameplay/missions/magliaso_pura/timeTrial/"}')
    r = c.relevel(t)
    assert "/levels/magliasina_cronoscalata/art/x.cdae" in r
    assert '"magliasina_cronoscalata/timeTrial/001-Magliaso_Pura"' in r
    assert "/gameplay/missions/magliasina_cronoscalata/timeTrial/" in r
    assert "magliaso_puraTerrainMaterialTextureSet" in r      # an object name, not a path: unchanged


def test_every_race_has_its_own_level_and_scripts():
    levels = [v[0] for v in c.RACES.values()]
    mods = [v[1] for v in c.RACES.values()]
    assert len(set(levels)) == len(levels) and len(set(mods)) == len(mods)
    # the launcher tells a level's zips by the level name at the start: none may start another
    assert not any(a != b and b.startswith(a) for a in levels for b in levels)
    try:
        c.configure("005-Prova_speciale_Aranno")
        assert c.LEVEL == "magliasina_rally_aranno" and c.MOD == "mngcrono5"
        assert '"magliasina_rally_aranno/timeTrial/' in c.relevel('"magliaso_pura/timeTrial/x"')
    finally:
        c.configure("001-Magliaso_Pura")


def test_the_plants_of_the_level_keep_their_shapes(tmp_path):
    f = tmp_path / "art" / "forest" / "managedItemData.json"
    f.parent.mkdir(parents=True)
    f.write_text(json.dumps({"a": {"shapeFile": "/levels/magliaso_pura/art/shapes/groundcover/edge_clump_r0_0.dae"},
                             "b": {"shapeFile": "/levels/italy/art/shapes/trees/x.dae"}, "c": {"name": "no shape"}}))
    assert c.plant_shapes(str(tmp_path)) == {"/levels/magliaso_pura/art/shapes/groundcover/edge_clump_r0_0.dae"}
