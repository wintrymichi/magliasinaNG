"""street_survey.py: what the open street photos say of guard rails, walls and house tones."""
import types
import numpy as np
import pytest
import shapely
import street_camera as sc
import street_survey as ss

NAMES = {0: "Road", 1: "Sky", 2: "Guard Rail", 3: "Vegetation", 4: "Car", 5: "Wall"}


def view(cls, h=600, w=800):
    """A level camera at 1.8 m looking north; the class map has cls everywhere over the road."""
    cam = sc.Camera("persp", w, h, (0, 0, 1.8), sc.attitude(0), f=0.8)
    cm = np.full((h, w), cls, np.uint8)
    pano = types.SimpleNamespace(lookup=lambda d: (None, None, np.full(len(d), 1e3)))
    return cam, cm, pano


flat = lambda x, y: np.zeros(np.shape(x))


def test_the_normals_point_out():
    P = ss.outline(shapely.box(0, 0, 10, 4), 1.0)
    inside = shapely.contains_xy(shapely.box(0, 0, 10, 4), P[:, 0] + 0.1 * P[:, 2], P[:, 1] + 0.1 * P[:, 3])
    assert len(P) == 28 and not inside.any()


def test_rail_votes():
    E = np.array([[1.0, 8.0, 0, 1], [1.0, 40.0, 0, 1], [1.0, -8.0, 0, 1]])       # seen, too far, behind the camera
    for cls, want in ((2, [(0, 1)]), (3, [(0, 0)]), (4, [])):
        cam, cm, pano = view(cls)
        assert ss.rail_votes(cam, pano, cm, NAMES, E, flat) == want
    cam, cm, _ = view(3)
    near = types.SimpleNamespace(lookup=lambda d: (None, None, np.full(len(d), 3.0)))      # a house in front
    assert ss.rail_votes(cam, near, cm, NAMES, E, flat) == []


def test_wall_views_ask_for_the_faces_towards_the_camera():
    cam, cm, pano = view(5)
    rgb = np.full((*cm.shape, 3), 150, np.uint8)
    W = np.array([[0.0, 8.0, 0, -1], [0.0, 8.0, 0, 1]])
    classify = lambda crops: (np.tile([[0.1, 0.8, 0.1, 0.0]], (len(crops), 1)), ("stone", "concrete", "plaster", "none"))
    v = ss.wall_views(cam, pano, rgb, cm, NAMES, W, flat, np.ones(3), classify=classify)
    assert [(i, k) for i, k, _, _ in v] == [(0, "concrete")]
    assert np.allclose(v[0][3], ss._lin(150 / 255.0))


def test_the_light_goes_out_of_a_tone():
    """The same wall and road under a blue, dark light and in the sun."""
    wall, road = np.array([0.6, 0.5, 0.35]), np.full(3, ss.ASPHALT)
    for light in ((0.5, 0.6, 0.9), (1.5, 1.4, 1.2)):
        img = np.zeros((200, 200, 3))
        img[:100], img[100:] = ss._srgb(wall * light), ss._srgb(road * light)
        cm = np.zeros((200, 200), np.uint8)
        cm[:100] = 5
        g = ss.light_of(np.round(img * 255).astype(np.uint8), cm, NAMES)
        assert np.allclose(ss._lin(img[0, 0]) * g, wall, atol=0.03)


def test_the_tone_is_the_plaster_and_the_shutters_are_named():
    rng = np.random.default_rng(1)
    plaster, glass, green = (ss._lin(np.array(c)) for c in ((0.86, 0.80, 0.65), (0.2, 0.22, 0.25), (0.20, 0.42, 0.28)))
    px = np.concatenate([np.tile(plaster, (700, 1)), np.tile(glass, (180, 1)), np.tile(green, (120, 1))])
    tone, sh = ss.tone_of(px * rng.uniform(0.95, 1.05, (1000, 1)))
    assert np.allclose(ss._srgb(tone), (0.86, 0.80, 0.65), atol=0.03)
    assert set(sh) == {"verde"} and abs(sh["verde"] - 0.12) < 0.02


def test_gather():
    rails = [[0, 0, 1, "a"], [0, 0, 1, "b"], [0, 0, 0, "c"], [5, 0, 1, "a"], [9, 0, 0, "a"], [12, 0, 1, "a"], [12, 0, 0, "b"]]
    assert ss.gather_rails(rails) == [[0, 0, 1], [9, 0, 0]]          # one photo alone puts up no rail
    walls = [[0, 0, "stone", 0.9, [0.2, 0.2, 0.2], "a"], [0, 0, "none", 0.9, None, "b"], [0, 0, "stone", 0.8, None, "c"],
             [3, 0, "none", 0.9, None, "a"], [6, 0, "concrete", 0.4, None, "a"], [9, 0, "plaster", 0.9, None, "a"]]
    W = ss.gather_walls(walls)
    assert [w[:3] for w in W] == [[0, 0, "stone"]]
    T = ss.gather_tones([["u", [0.5, 0.5, 0.4], 900, {"verde": 0.1}, "a"], ["u", [0.25, 0.25, 0.2], 900, {"verde": 0.1}, "b"],
                         ["v", [0.3, 0.3, 0.3], 900, {}, "a", [1, 2]], ["w", [0.05, 0.05, 0.05], 900, {}, "a"]])
    assert T["u"]["shutter"] == "verde" and T["u"]["rgb"][0] > T["u"]["rgb"][2]
    assert "shutter" not in T["v"] and T["v"]["at"] == [1, 2] and "w" not in T       # one dark photo is no plaster


def test_a_tone_finds_its_house_in_another_edition():
    facades = pytest.importorskip("facades")
    wall = lambda x: np.array([[[x, 0, 0], [x + 10, 0, 0], [x + 10, 8, 5]]], float)
    blds = [{"uuid": "a", "walls": wall(0)}, {"uuid": "new", "walls": wall(30)}, {"uuid": "far", "walls": wall(60)}]
    tones = {"a": {"rgb": [1, 1, 1], "at": [5, 4]}, "old": {"rgb": [0, 0, 0], "at": [35.1, 4]}, "gone": {"rgb": [0, 0, 0], "at": [300, 4]}}
    out = facades.tones_of(tones, blds)
    assert set(out) == {"a", "new"} and out["new"] is tones["old"]
