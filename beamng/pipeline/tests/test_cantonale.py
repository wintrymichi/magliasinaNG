"""The Strada Cantonale Magliaso - Pura from open data: its axis, its profile over the survey, the walls beside it, the
material of the walls; and nothing left of the data that was replaced."""
import os
import subprocess
import numpy as np
import pytest
import shapely
import area
import cantonale_axis
import road_profile
import roadside_walls
import walls

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))


def test_the_axis_runs_from_magliaso_to_pura_without_a_gap():
    P = cantonale_axis.axis()
    d = np.hypot(*np.diff(P, axis=0).T)
    assert 3500 < d.sum() < 3900 and d.max() < 200
    assert P[0, 1] < -1000 and P[-1, 1] > 1000
    assert area.route().length == pytest.approx(d.sum())
    with pytest.raises(ValueError):
        cantonale_axis.join([[(0, 0), (10, 0)], [(20, 0), (30, 0)]])


def test_the_profile_finds_the_road_beside_the_axis():
    """A road 6 m wide whose middle runs 2 m left of the axis, a yard joining it on the left between x = 60 and 80."""
    axis = np.array([[0.0, 0.0], [200.0, 0.0]])
    p = road_profile.profile(axis, shapely.union(shapely.box(-5, -1, 205, 5), shapely.box(60, 4, 80, 40)))
    x = p["C"][:, 0]
    road = (x > 5) & (x < 50)
    assert np.allclose(p["tL"][road], 5, atol=0.06) and np.allclose(p["tR"][road], -1, atol=0.06)
    assert np.allclose(p["center"][road, 1], 2, atol=0.1) and np.allclose(p["width"][road], 6, atol=0.12)
    yard = (x > 65) & (x < 75)
    assert p["openL"][yard].all() and not p["openR"].any()
    assert np.allclose(p["center"][yard, 1], 2, atol=0.3) and np.allclose(p["width"][yard], 6, atol=0.12)


def test_the_profile_of_an_axis_off_the_survey():
    p = road_profile.profile(np.array([[0.0, 0.0], [100.0, 0.0]]), shapely.box(0, 6, 100, 12))
    assert np.allclose(p["width"], 6)              # 6 m away is another road: the nominal width on the axis
    assert np.allclose(p["center"][:, 1], 0)


def test_a_sliver_of_the_survey_is_no_carriageway():
    p = road_profile.profile(np.array([[0.0, 0.0], [100.0, 0.0]]), shapely.union(shapely.box(-5, -3, 60, 3), shapely.box(60, -0.2, 70, 0.2)))
    assert np.allclose(p["width"], 6, atol=0.12)


def bank(kind):
    """The terrain beside a road along x (its edge at y = 3): a vertical face of 2.5 m at y = 4, smeared over 1 m as the
    terrain model does, or a bank of 35 degrees."""
    def h(x, y):
        x, y = np.asarray(x, float), np.asarray(y, float)
        rise = np.clip((y - 4.0) / 1.0, 0, 1) * 2.5 if kind == "wall" else np.clip(y - 3.5, 0, 9) * 0.7
        return np.where((x > 30) & (x < 60), rise, 0.0)
    return h


def test_a_wall_in_the_terrain_is_a_wall_and_a_bank_is_none():
    rp = road_profile.profile(np.array([[0.0, 0.0], [100.0, 0.0]]), shapely.box(-5, -3, 105, 3))
    runs = roadside_walls.runs_beside(rp, bank("wall"))
    assert len(runs) == 1 and runs[0]["side"] == 1
    P = np.array(runs[0]["pts"])
    assert abs(P[0, 0] - 30) < 2 and abs(P[-1, 0] - 60) < 2
    assert np.allclose(P[:, 1], 4, atol=0.4) and np.allclose(P[:, 3] - P[:, 2], 2.5, atol=0.4)
    assert roadside_walls.runs_beside(rp, bank("bank")) == []
    assert roadside_walls.runs_beside(rp, bank("wall"), shapely.box(0, 3, 100, 5)) == []      # the survey has it


def test_a_wall_is_concrete_beside_a_new_house_in_the_malcantone(monkeypatch):
    from scipy.spatial import cKDTree
    houses = np.array([[0.0, 0.0], [100.0, 0.0]])
    monkeypatch.setattr(walls, "_wall_mat", {"tree": None, "rows": [], "area": shapely.box(-50, -50, 500, 50),
                                             "houses": (cKDTree(houses), np.array([1995.0, 1880.0]))})
    mat = lambda x, y: walls.wall_material(x, y, "mp_wall_stone")[0]
    assert mat(5, 0) == "mp_wall_concrete"
    assert mat(105, 0) == mat(300, 0) == "mp_wall_stone"
    assert mat(-10, 60) == "mp_wall_stone"          # outside the Malcantone: the default


GONE = ("facade_colors.json", "guardrails_sv.json", "guardrails_final.json", "wall_materials.json", "signs_panorama.json",
        "cantonale_paint_2022.json", "cantonale_route.json", "markings_state.json", "poses.json", "photo_shrubs.npz")


def test_the_replaced_data_stay_out_of_the_repository():
    """Every number of the map comes from open data or from a rule (docs/sources_and_licences.md): the files measured on
    images whose terms do not allow it were taken out, with all that read them."""
    try:
        files = subprocess.run(["git", "ls-files", "beamng", "shared", "godot"], cwd=REPO, capture_output=True, text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("no git here")
    names = {os.path.basename(f) for f in files.splitlines()}
    assert not names & set(GONE)
    bad = subprocess.run(["git", "grep", "-lE", "|".join(g.replace(".", r"\.") for g in GONE if g != "poses.json"), "--", "*.py", "*.yml",
                          f":!beamng/pipeline/tests/{os.path.basename(__file__)}"], cwd=REPO, capture_output=True, text=True).stdout
    assert bad.split() == []
