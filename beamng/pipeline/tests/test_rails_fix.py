"""rails_fix lays a run of guard rails with shared joints beside the asphalt, at its height, open at a crossing road,
keeps it where the ground drops, and leaves a level it has done alone.

    python tests/test_rails_fix.py        (or pytest)
"""
import collections
import json
import os
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("MAGLIASO_ROOT", HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import guardrail_mesh as gm  # noqa: E402
import rails_fix as rf  # noqa: E402
import road_mesh  # noqa: E402

RISE = 0.05


def height(x):
    return 100.0 + RISE * np.asarray(x, float)


def slab(x0, x1, y0, y1, up=0.0):
    a, b = height(x0) + up, height(x1) + up
    q = np.array([[x0, y0, a], [x1, y0, b], [x1, y1, b], [x0, y1, a]])
    return np.array([q[[0, 1, 2]], q[[0, 2, 3]]])


def strip(x0, x1, y0, y1, up=0.0):
    return np.concatenate([slab(x, x + 1.0, y0, y1, up) for x in np.arange(x0, x1, 1.0)])


def world(road, cap=None, ai=(), ground=0.0, yard=None, house=None, made=None):
    """The carriageway lies south of the rail (y < 0), the ground everywhere `ground` m under its level."""
    W = object.__new__(rf.World)
    W.road = road_mesh.TriSurface(np.concatenate(road))
    W.walk = None
    W.yard = None if yard is None else road_mesh.TriSurface(yard)
    W.cap = None if cap is None else road_mesh.TriSurface(cap)
    W.any = road_mesh.TriSurface(np.concatenate(road + ([] if yard is None else [yard])))
    W.house = rf.House(tri=house)
    W.made = rf.House(tri=made)
    W.ground = ground if callable(ground) else lambda x, y: height(x) - ground
    W.ai = np.array(ai, float).reshape(-1, 8)
    return W


def bank(y0):
    """Ground at the road's level up to y0, falling 1 m per m behind it."""
    return lambda x, y: height(x) - 0.05 - np.maximum(np.asarray(y, float) - y0, 0.0)


def wall(x0, x1, y, up=5.0):
    a, b = height(x0), height(x1)
    q = np.array([[x0, y, a - 1], [x1, y, b - 1], [x1, y, b + up], [x0, y, a + up]])
    return np.array([q[[0, 1, 2]], q[[0, 2, 3]]])


def covered(Q, x0, x1):
    """Largest distance along x from a point between x0 and x1 to the middle of the nearest piece."""
    return np.abs(np.arange(x0, x1, 0.5)[:, None] - Q[None, :, 0]).min(1).max()


def rails(x0, n, y=0.3, noise=0.0, seed=1):
    """n pieces along x, each pitched on its own, as the old layout left them."""
    rng = np.random.default_rng(seed)
    P, R = [], []
    for i in range(n):
        x = x0 + 1.5 + i * rf.PITCH
        t = RISE + rng.normal(0, noise / 2)
        X = np.array([1.0, 0.0, t]) / np.hypot(1, t)
        Y = np.array([0.0, 1.0, 0.0])
        P.append([x, y - gm.FACE_OUT, height(x) + rng.normal(0, noise)])
        R.append([X, Y, np.cross(X, Y)])
    return np.array(P), np.array(R)


def laid(lines):
    P, R, runs = [], [], []
    for L in lines:
        it = [q for q in rf.pieces(L) if q[0] == gm.MODULE]
        runs.append(list(range(len(P), len(P) + len(it))))
        P += [q[1] for q in it]
        R += [q[2].reshape(3, 3) for q in it]
    return np.array(P), np.array(R), runs


def test_smooth_and_joined():
    W = world([strip(-10, 90, -6, 0)])
    P, R = rails(0, 25, noise=0.12)
    runs, lines, _, _ = rf.lay(W, P, R)
    assert len(runs) == 1 and len(lines) == 1
    assert np.abs(rf.joint_steps(P, R, runs)[:, 0]).max() > 0.1
    Q, S, new = laid(lines)
    assert np.abs(rf.joint_steps(Q, S, new)).max() < 0.005
    assert np.abs(Q[:, 2] - height(Q[:, 0])).max() < 0.05
    assert np.abs(Q[:, 1] - 0.3).max() < 0.08 and (S[:, 1, 1] > 0.99).all()


def test_no_rail_in_a_bank():
    """From x = 30 to 60 the ground rises 0.8 m over the edge of the road: the rail lay in it, now it is open there."""
    def ground(x, y):
        up = (np.asarray(x) > 30) & (np.asarray(x) < 60) & (np.asarray(y) > 0.1)
        return height(x) - 0.05 + np.where(up, 0.85, -1.5 * (np.asarray(y) > 1.0))
    P, R = rails(0, 32)
    Q, _, _ = laid(rf.lay(world([strip(-10, 100, -6, 0)], ground=ground), P, R)[1])
    assert not ((Q[:, 0] > 34) & (Q[:, 0] < 56)).any() and (Q[:, 0] < 28).sum() > 7 and (Q[:, 0] > 62).sum() > 7


def test_off_the_asphalt():
    """A rail 0.6 m inside the asphalt goes to its edge; one that left the road comes back to it."""
    for y in (-0.6, 2.5):
        P, R = rails(0, 15, y=y)
        Q, _, _ = laid(rf.lay(world([strip(-10, 60, -6, 0)]), P, R)[1])
        assert len(Q) >= 14 and Q[:, 1].min() > 0.1 and Q[:, 1].max() < 0.6


def test_open_at_a_road():
    side = strip(30, 36, -1, 12)
    W = world([strip(-10, 90, -6, 0), side], ai=[[33, -3, height(33), 33, 12, height(33), 3.0, 0]])
    P, R = rails(0, 25)
    _, lines, _, opened = rf.lay(W, P, R)
    assert len(lines) == 2 and opened
    Q, S, _ = laid(lines)
    x = np.concatenate([Q[:, 0] - 1.5, Q[:, 0] + 1.5])
    assert not ((x > 30.0) & (x < 36.0)).any()


def test_wall_and_bridge():
    """A wall 1.2 m over the road takes the rail's place; a road 5 m over it changes nothing."""
    P, R = rails(0, 25)
    W = world([strip(-10, 90, -6, 0)], cap=strip(20, 40, 0.05, 0.6, up=1.2))
    Q, _, _ = laid(rf.lay(W, P, R)[1])
    assert not ((Q[:, 0] > 21) & (Q[:, 0] < 39)).any() and len(Q) < 21
    W = world([strip(-10, 90, -6, 0), strip(20, 40, -8, 8, up=5.0)])
    Q, _, _ = laid(rf.lay(W, P, R)[1])
    assert len(Q) >= 24 and np.abs(Q[:, 2] - height(Q[:, 0])).max() < 0.05


def test_double_hole_and_stub():
    P, R = rails(0, 25)
    P2, R2 = rails(10, 6, y=1.1)
    keep = np.r_[0:12, 14:25]                                 # a hole of two pieces
    P3, R3 = rails(75, 1)
    W = world([strip(-10, 90, -6, 0)])
    _, lines, log, _ = rf.lay(W, np.vstack([P[keep], P2, P3]), np.concatenate([R[keep], R2, R3]))
    assert len(lines) == 1 and log["joined"] >= 1 and log["double"] > 0


def test_ends():
    L = np.column_stack([np.arange(0, 28.5, 0.5), np.full(57, 0.3), height(np.arange(0, 28.5, 0.5))])
    it = rf.pieces(L)
    assert collections.Counter(q[0] for q in it) == {gm.MODULE: 10, gm.END_START: 1, gm.END_END: 1}
    a, b = [next(q for q in it if q[0] == n) for n in (gm.END_START, gm.END_END)]
    assert np.allclose(a[1][[0, 2]], [-0.1, height(-0.1)], atol=0.12)
    assert np.allclose(b[1][[0, 2]], [28.1, height(28.1)], atol=0.12)


def test_lay_by_over_a_drop():
    """A level lay-by 4 m deep that ends over a drop: the rail goes on along its outer edge."""
    road, bay = strip(-10, 90, -6, 0), strip(30, 46, 0, 4)
    edge = lambda x: np.where((np.asarray(x) > 30) & (np.asarray(x) < 46), 4.0, 0.0)
    W = world([road], yard=bay, ground=lambda x, y: height(x) - 0.05 - np.maximum(np.asarray(y, float) - edge(x), 0))
    # the old rail along the road, and one that already went round the bay
    P, R = rails(0, 25)
    Q, _, _ = laid(rf.lay(W, P, R)[1])
    m = (Q[:, 0] > 35) & (Q[:, 0] < 41)
    assert covered(Q, 2, 68) < 1.8 and m.any() and Q[m, 1].min() > 3.6
    # the same bay with no drop behind it is a yard: no rail across it, none left in the open
    W = world([road], yard=bay)
    Q, _, _ = laid(rf.lay(W, P, R)[1])
    assert not ((Q[:, 0] > 32) & (Q[:, 0] < 44)).any()


def test_lanes_do_not_cut_the_rail():
    """The AI road along the rail is wider than the asphalt, all along or in a bulge: the rail stays, over a drop."""
    P, R = rails(0, 25, y=-0.5)
    z = height
    for ai in ([[-10, -3, z(-10), 90, -3, z(90), 4.2, 0]],
               [[-10, -3, z(-10), 34, -3, z(34), 3.0, 0], [34, -3, z(34), 37, -3, z(37), 4.4, 0],
                [37, -3, z(37), 90, -3, z(90), 3.0, 0]]):
        Q, _, _ = laid(rf.lay(world([strip(-10, 90, -6, 0)], ai=ai, ground=bank(0.0)), P, R)[1])
        assert covered(Q, 2, 68) < 1.8 and 0.1 < Q[:, 1].min() and Q[:, 1].max() < 0.6


def test_bulge_of_the_asphalt():
    """A tongue of asphalt 1 m wide under the rail leaves no hole."""
    W = world([strip(-10, 90, -6, 0), strip(34, 35, 0, 3)], ground=bank(0.0))
    P, R = rails(0, 25)
    Q, _, _ = laid(rf.lay(W, P, R)[1])
    assert covered(Q, 2, 68) < 1.8


def test_forecourt():
    """A rail 5 m from the road on a yard: it goes on a level one and stays on the edge of one over a drop."""
    P, R = rails(20, 10, y=5.2)
    road = [strip(-10, 90, -6, 0)]
    _, lines, _, opened = rf.lay(world(road, yard=strip(10, 60, 0, 12)), P, R)
    assert not lines and opened                               # level all round: no rail at all
    Q, _, _ = laid(rf.lay(world(road, yard=strip(10, 60, 0, 5), ground=bank(5.0)), P, R)[1])
    assert len(Q) >= 9 and Q[:, 1].min() > 4.9


def test_against_a_house():
    """A rail inside the wall of a house is opened there and leaves no stub on the level ground beside it."""
    P, R = rails(20, 6, y=9.0)
    W = world([strip(-10, 90, -6, 0)], house=wall(20, 34, 9.05))
    assert W.house(np.array([25.0, 25.0]), np.array([9.0, 8.0]), height([25, 25]), 0.2).tolist() == [True, False]
    assert not rf.lay(W, P, R)[1]
    P, R = rails(0, 25)
    W = world([strip(-10, 90, -6, 0)], house=wall(30, 40, 0.3), ground=bank(0.0))
    _, lines, log, _ = rf.lay(W, P, R)
    Q, _, _ = laid(lines)
    assert log["building"] > 8 and not ((Q[:, 0] > 31.5) & (Q[:, 0] < 38.5)).any()


def test_a_fence_made_by_hand():
    """A fence in the rail's place opens it, a single post does not."""
    P, R = rails(0, 25)
    for x1, cut in ((40, True), (30.2, False)):
        W = world([strip(-10, 90, -6, 0)], made=wall(30, x1, 0.35, up=2.0), ground=bank(0.0))
        _, lines, log, _ = rf.lay(W, P, R)
        assert (len(lines) == 2 and log["fence"] > 8) if cut else (len(lines) == 1 and not log["fence"])


def test_trim():
    x = np.arange(0, 20, 0.5)
    L = np.column_stack([x, np.zeros(40), x * 0])
    hook = np.array([[19.5, 0.5, 0], [19.5, 1.0, 0], [19.4, 1.5, 0]])
    assert len(rf.trim(np.vstack([L, hook]))) <= 41 and len(rf.trim(L)) == 40


def test_lamp_in_the_rail():
    """A lamp in the beam goes behind it with its light, one that stands clear stays."""
    Q, S = rails(0, 10)
    with tempfile.TemporaryDirectory() as d:
        lv = f"levels/{rf.LEVEL_NAME}"
        lamp, group = f"{lv}/forest/prop_lamp.forest4.json", f"{lv}/main/MissionGroup/props/lights/items.level.json"
        z = float(height(10))
        items = [{"pos": [10.0, y, z], "rotationMatrix": [1, 0, 0, 0, 1, 0, 0, 0, 1], "scale": 1, "type": "prop_lamp"}
                 for y in (0.4, 1.0)]
        lights = [{"class": "SpotLight", "position": [10.0, y, z + 8.4]} for y in (-0.5, -3.0)]
        rf.write(d, lamp, "".join(json.dumps(o) + "\n" for o in items))
        rf.write(d, group, "".join(json.dumps(o) + "\n" for o in lights))
        W = world([strip(-10, 90, -6, 0)], ground=0.2)
        files, moved, n = rf.clear_props(rf.bng.LevelFiles(d), lv, W, Q, S)
    a, b = (json.loads(ln) for ln in files[lamp].splitlines())
    u, v = (json.loads(ln) for ln in files[group].splitlines())
    assert len(moved) == 1 and n == 1 and b == items[1] and v == lights[1]
    assert np.allclose(a["pos"], [10, 0.3 + rf.PROP_BACK, z - 0.2], atol=0.01)
    assert np.allclose(np.subtract(u["position"], lights[0]["position"]), np.subtract(a["pos"], items[0]["pos"]))


def test_holes_are_listed():
    a = np.column_stack([np.arange(0, 20.5, 0.5), np.full(41, 0.3), height(np.arange(0, 20.5, 0.5))])
    b = a + [24.0, 0, 24.0 * RISE]
    got = rf.holes(world([strip(-10, 90, -6, 0)], ground=bank(0.0)), [a, b], [["road", 22.0, 0.3, 101.0, 4.0]])
    assert len(got) == 1 and got[0][0] == 4.0 and got[0][4] > 1.0 and got[0][5] == "road"


def test_marker():
    with tempfile.TemporaryDirectory() as d:
        lv = os.path.join(d, "levels", rf.LEVEL_NAME)
        os.makedirs(os.path.join(lv, "forest"))
        os.makedirs(os.path.join(lv, os.path.dirname(rf.MARKER)))
        open(os.path.join(lv, rf.MARKER), "w").close()
        f = os.path.join(lv, "forest", gm.MODULE + ".forest4.json")
        P, R = rails(0, 3)
        text = "".join(json.dumps({"pos": p.tolist(), "rotationMatrix": m.ravel().tolist(), "scale": 1,
                                   "type": gm.MODULE}) + "\n" for p, m in zip(P, R))
        open(f, "w").write(text)
        assert rf.rails_fix_step(d) == 0
        assert open(f).read() == text


def _level(root, streamed):
    """A level with one road on a bank, as a build's scene has it or (streamed) as perf_stream leaves it."""
    import struct

    import cdae
    lv = f"levels/{rf.LEVEL_NAME}"
    T = strip(-10, 60, -6, 0)
    d = dict(positions=T.reshape(-1, 3), tris=np.arange(3 * len(T)).reshape(-1, 3), tri_materials=np.zeros(len(T), int),
             normals=np.tile([0.0, 0, 1], (3 * len(T), 1)), uvs=np.zeros((3 * len(T), 2)))
    shape = f"{lv}/art/shapes/roads/a{'_1_near' if streamed else ''}.cdae"
    os.makedirs(os.path.dirname(os.path.join(root, shape)))
    with open(os.path.join(root, shape), "wb") as f:
        f.write(cdae.encode_details([(70, d)], ["mp_road_a"]))
    rows = [{"class": "TSStatic", "shapeName": "/" + shape, "position": [0, 0, 0]}]
    if streamed:
        rf.write(root, f"{lv}/stream/t_0_0.json", json.dumps([{"n": None, "s": ["/" + shape], "p": [0, 0, 0]}]))
        rows = []
    rf.write(root, f"{lv}/main/MissionGroup/roads/surfaces/items.level.json", "\n".join(map(json.dumps, rows)))
    rf.write(root, f"{lv}/main/MissionGroup/level_objects/terrain/items.level.json", json.dumps(
        {"class": "TerrainBlock", "position": [-64, -64, 0], "maxHeight": 655.35, "squareSize": 1}))
    n = 128
    with open(os.path.join(root, lv, "theTerrain.ter"), "wb") as f:
        f.write(b"\x09" + struct.pack("<I", n) + np.full((n, n), 9700, "<u2").tobytes() + bytes(n * n))
    P, R = rails(0, 15, noise=0.12)
    rf.write(root, f"{lv}/forest/{gm.MODULE}.forest4.json", "".join(json.dumps(
        {"pos": p.tolist(), "rotationMatrix": m.ravel().tolist(), "scale": 1, "type": gm.MODULE}) + "\n"
        for p, m in zip(P, R)))


def test_on_a_build_and_on_a_released_level():
    """The road is found in the scene and in the tiles of perf_stream; a second run changes nothing."""
    for streamed in (False, True):
        with tempfile.TemporaryDirectory() as d:
            _level(d, streamed)
            rf.rails_fix_step(d, report=os.path.join(d, "r.json"))
            with open(os.path.join(d, "r.json")) as f:
                rep = json.load(f)
            assert rep["steps_over_5cm"][0] > 0 and rep["steps_over_5cm"][1] == 0
            P, _, types = gm.read_modules(rf.bng.LevelFiles(d))
            m = np.array(types) == gm.MODULE
            assert m.sum() >= 14 and np.abs(P[m, 2] - height(P[m, 0])).max() < 0.05
            rf.rails_fix_step(d)
            assert np.array_equal(P, gm.read_modules(rf.bng.LevelFiles(d))[0])


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_"):
            f()
            print(name, "ok")
