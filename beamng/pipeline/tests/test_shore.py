"""shore_scan.py and shore.py: jetties, posts and boats of a lake front, on a small drawn shore."""
import numpy as np
import pytest
import shapely
import finish_guard
import shore
import shore_scan
import water
import zone_steps

LAKE = 270.5


def sheet(x0, y0, x1, y1, z, c, step=0.5):
    X, Y = np.meshgrid(np.arange(x0, x1, step), np.arange(y0, y1, step))
    return np.column_stack([X.ravel(), Y.ravel(), np.full(X.size, z), np.full(X.size, c)])


@pytest.fixture(scope="module")
def seen():
    """Land north of y = 0, a jetty at x 30, a white and a red boat beside it, a post at its head, a bird far out."""
    W = sheet(0, -80, 100, 0, LAKE, shore_scan.WATER)
    W = W[~((abs(W[:, 0] - 30) < 1.2) & (W[:, 1] > -12.2))]
    post = [[31.5, -13, LAKE + h, shore_scan.LOOSE] for h in (1.0, 1.6, 2.0)]
    bird = [[70, -60, LAKE + h, shore_scan.LOOSE] for h in (1.5, 1.7)]
    P = np.vstack([W, sheet(0, 0, 100, 20, LAKE + 1.5, shore_scan.GROUND), sheet(29, -12, 31, 0, LAKE + 0.6, shore_scan.BRIDGE, 0.25), post, bird])
    photo = np.full((500, 500, 3), (30, 50, 52), np.uint8)              # 0.2 m, its corner at 0, 20
    photo[:100] = (120, 120, 118)
    for x, y, half, col in ((34, -6, (1.2, 3.0), (235, 235, 232)), (26, -6, (0.9, 1.9), (200, 40, 35))):
        photo[int((20 - y - half[1]) * 5):int((20 - y + half[1]) * 5), int((x - half[0]) * 5):int((x + half[0]) * 5)] = col
    return shore_scan.scan(P, LAKE, photo, (0.0, 20.0), 0.2)


def test_scan_finds_the_jetty(seen):
    assert len(seen["piers"]) == 1
    p = shapely.Polygon(seen["piers"][0]["ring"])
    assert p.intersection(shapely.box(29, -12, 31, 0)).area > 0.85 * p.area and p.area > 18
    assert seen["piers"][0]["z"] == pytest.approx(0.6, abs=0.02)


def test_scan_finds_the_boats_and_the_post(seen):
    assert len(seen["boats"]) == 2 and len(seen["posts"]) == 1            # not the bird
    white, red = sorted(seen["boats"], key=lambda b: -b[0])
    assert white[:2] == pytest.approx([34, -6], abs=0.3) and white[3:5] == pytest.approx([6.0, 2.4], abs=0.5)
    assert abs(np.sin(white[2])) > 0.99
    assert shore.kind_of(white[5:8]) == "white" and shore.kind_of(red[5:8]) == "red"


def ground(x, y):
    return np.where(np.asarray(y) > -5, LAKE + 1, LAKE - 2.0)             # the level's shore is 5 m farther out


def test_plan_keeps_clear_of_what_is_there(seen):
    D = {**seen, "ships": [(60, -6, 0.0, 30.0, 6.0)]}
    out, rep = shore.plan(D, LAKE, ground, (shapely.STRtree([]),) * 2)
    assert (rep["jetties"], rep["boats"], rep["ships"], rep["posts"]) == (1, 2, 1, 1) and rep["boats_moved"] >= 1
    hulls = [np.concatenate([q[1].reshape(-1, 3) for q in o]) for o in out[1:4]]
    for V in hulls:
        assert (ground(V[:, 0], V[:, 1] - 0.3)[V[:, 2] < LAKE] < LAKE).all()    # afloat
    made = (shapely.STRtree([shapely.box(0, -80, 100, 20)]),) * 2
    _, rep = shore.plan(D, LAKE, ground, made)
    assert not rep["jetties"] and not rep["boats"] and not rep["posts"] and not rep["ships"]


def test_a_harbour_with_boats_is_left_alone(seen):
    there = (shapely.STRtree([]), shapely.STRtree([shapely.box(17, -9, 19, -5)]))    # 7 m from the red boat, 15 m from the white one
    _, rep = shore.plan({**seen, "ships": []}, LAKE, ground, there)
    assert (rep["boats_there"], rep["boats"], rep["posts"]) == (1, 1, 1)


def test_every_measured_shore_has_its_place():
    D = shore.measured()
    assert D["piers"] and D["boats"] and D["posts"]
    boxes = zone_steps.PLACES["shore"]
    assert sorted(boxes) == sorted(shore_scan.SHORES.values()) and set(shore_scan.load(shore.DATA)) <= set(shore_scan.SHORES)
    for q in [p["ring"][0] for p in D["piers"]] + [b[:2] for b in D["ships"]]:
        assert any(x0 - 30 <= q[0] <= x1 + 30 and y0 - 30 <= q[1] <= y1 + 30 for x0, y0, x1, y1 in boxes), q


def test_materials_are_all_written():
    files, _, n = shore.shapes([water.place(shore.boat([0, 0, 0, 6, 2.4, *c], i), np.zeros(2), np.array([1.0, 0]), LAKE)
                                for i, c in enumerate(((230, 230, 230), (230, 230, 230), (200, 40, 40), (60, 80, 160)))]
                               + [water.place(shore.ship(40, 8), np.zeros(2), np.array([1.0, 0]), LAKE)], "levels/x")
    mats = next(v for k, v in files.items() if k.endswith("materials.json")).decode()
    import re
    for k, v in files.items():
        if k.endswith(".dae"):
            for m in set(re.findall(r'<triangles[^>]*material="([^"]+?)(?:-mat)?"', v.decode())):
                assert f'"{m}"' in mats, m
    assert n < 3000
    assert finish_guard.STEPS["shore"]
