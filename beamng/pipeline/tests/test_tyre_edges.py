"""tyre_edges lays the low wall at the asphalt flush with it, leaves the wall that holds ground, and gives the kerb a
slope in the collision only.

    python tests/test_tyre_edges.py        (or pytest)
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("MAGLIASO_ROOT", HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import cdae  # noqa: E402
import tyre_edges as te  # noqa: E402

LV = os.path.join("levels", te.LEVEL_NAME)
N, MAXH, Z = 80, 100.0, 50.05


def _box(x0, x1, y0, y1, z0, z1):
    """A closed box in pieces of 1 m along y, corners shared."""
    P, T = [], []
    ys = np.arange(y0, y1 + 0.5)
    for y in ys:
        P += [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)]
    for k in range(len(ys) - 1):
        a = 4 * k
        for i in range(4):
            j = (i + 1) % 4
            T += [(a + i, a + 4 + i, a + 4 + j), (a + i, a + 4 + j, a + j)]
    e = 4 * (len(ys) - 1)
    T += [(0, 1, 2), (0, 2, 3), (e, e + 2, e + 1), (e, e + 3, e + 2)]
    P, T = np.array(P, float), np.array(T)
    n = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
    c = P[T].mean(1) - [(x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2]
    side = np.abs(n[:, 1]) < 1e-9
    f = np.where(side, n[:, 0] * c[:, 0] + n[:, 2] * c[:, 2], n[:, 1] * c[:, 1]) < 0
    T[f] = T[f][:, ::-1]
    return P, T


def _level(tmp, shapes):
    """shapes: [(file under art/shapes, material, box)]; ground at 50 m, at 51 m for x > 40."""
    lv = os.path.join(str(tmp), LV)
    g = os.path.join(lv, "main", "MissionGroup")
    for d in ("terrain", "roads", "AIRoads"):
        os.makedirs(os.path.join(g, d))
    with open(os.path.join(g, "terrain", "items.level.json"), "w") as f:
        f.write(json.dumps({"class": "TerrainBlock", "position": [0, 0, 0], "maxHeight": MAXH, "squareSize": 1}) + "\n")
    q = np.full((N, N), 32768, "<u2")
    q[:, 41:] += 656
    with open(os.path.join(lv, "theTerrain.ter"), "wb") as f:
        f.write(b"\x09" + np.array([N], "<u4").tobytes() + q.tobytes() + bytes(N * N))
    with open(os.path.join(g, "AIRoads", "items.level.json"), "w") as f:
        for k, x in enumerate((14, 36)):
            f.write(json.dumps({"class": "DecalRoad", "name": f"road{k}", "drivability": 1,
                                "nodes": [[x, y, Z, 8] for y in range(2, 70, 4)]}) + "\n")
    paths = []
    with open(os.path.join(g, "roads", "items.level.json"), "w") as f:
        for n, mat, (P, T) in shapes:
            p = os.path.join(lv, "art", "shapes", *n.split("/"))
            os.makedirs(os.path.dirname(p), exist_ok=True)
            nn = np.zeros_like(P)
            nn[:, 2] = 1
            d = dict(positions=P, tris=T, tri_materials=np.zeros(len(T), int), normals=nn, uvs=P[:, :2],
                     colors=np.full((len(P), 4), 255, np.uint8))
            with open(p, "wb") as h:
                h.write(cdae.encode_details([(70, d)], [mat]))
            f.write(json.dumps({"class": "TSStatic", "shapeName": "/" + LV.replace(os.sep, "/") + "/art/shapes/" + n,
                                "position": [0, 0, 0]}) + "\n")
            paths.append(p)
    return lv, paths


def test_step(tmp_path):
    lv, p = _level(tmp_path, [
        ("roads/road_m3_+00_+00.cdae", "mp_road_asphalt", _box(10, 18, 2, 70, Z - .5, Z)),
        ("roads/road_m3_+01_+00.cdae", "mp_road_asphalt", _box(32, 40, 2, 70, Z - .5, Z)),
        ("roads/sidewalks_+00_+00.cdae", "mp_sidewalk", _box(18, 20, 2, 70, Z - .5, Z + .12)),
        ("walls/walls_m3_+00_+00.cdae", "mp_wall_stone_top", _box(9.8, 10.2, 20, 40, Z - 1, Z + .25)),
        ("walls/walls_m3_+01_+00.cdae", "mp_wall_stone_top", _box(39.8, 40.2, 20, 40, Z - 1, Z + .4))])
    old = [open(f, "rb").read() for f in p]
    te.tyre_edges_step(str(tmp_path), report=str(tmp_path / "r.json"))
    new = [open(f, "rb").read() for f in p]
    assert [a == b for a, b in zip(old, new)] == [True, True, True, False, True]    # only the wall on the valley side
    V = cdae.mesh_arrays(cdae.decode(new[3])["meshes"][0])["verts"]
    assert V[:, 2].max() < Z and V[:, 2].max() > Z - .05
    # the kerb: 12 cm high as before, with a slope of at most 45 degrees in front of it that starts at its edge
    reach = te.Reach(te.ai_roads(lv))
    F, names = te.load(lv, reach)
    G = te.Ground(te.Terrain(lv), F)
    x = np.arange(17.5, 18.5, .01)
    z, _ = G.below(x, np.full(len(x), 30.3), np.full(len(x), Z + 1))
    assert abs(z[0] - Z) < 1e-3 and abs(z[-1] - Z - .12) < 1e-3 and np.diff(z).max() < .0125
    y = np.arange(15, 45, .01)                                                     # along the wall that went down
    z, _ = G.below(np.full(len(y), 10.1), y, np.full(len(y), Z + 1))
    assert np.abs(np.diff(z)).max() < .025
    # what was added collides and is not drawn
    with open(os.path.join(lv, "main/MissionGroup/roads/tyre_ramps/items.level.json")) as f:
        rows = [json.loads(l) for l in f]
    assert rows and all(o["collisionType"] == "Collision Mesh" for o in rows)
    for o in rows:
        assert not te.lite.levels(cdae.read(os.path.join(str(tmp_path), o["shapeName"].lstrip("/"))))
    assert json.load(open(tmp_path / "r.json"))["ramps"]["triangles"] > 0
    assert te.tyre_edges_step(str(tmp_path)) == {"skipped": "already run"}
    assert [open(f, "rb").read() for f in p] == new


def _heights(root, lv, x, y, up=1.0):
    reach = te.Reach(te.ai_roads(lv))
    F, names = te.load(lv, reach)
    G = te.Ground(te.Terrain(lv), F)
    return G.below(np.asarray(x, float), np.asarray(y, float), np.full(len(x), Z + up))[0]


def _tops(path):
    """{y: height} of the wall's top corners."""
    V = cdae.mesh_arrays(cdae.decode(open(path, "rb").read())["meshes"][0])["verts"].astype(float)
    return {round(float(y)): V[np.abs(V[:, 1] - y) < .01, 2].max() for y in np.unique(V[:, 1])}


ROAD = ("roads/road_m3_+00_+00.cdae", "mp_road_asphalt", _box(10, 18, 2, 70, Z - .5, Z))
LONG = ("walls/walls_m3_+00_+00.cdae", "mp_wall_stone_top")


def _run(tmp, shapes, before=None):
    lv, p = _level(tmp, shapes)
    if before:
        before(lv)
    te.tyre_edges_step(str(tmp))
    return lv, p


def _terrain(lv, f):
    p = os.path.join(lv, "theTerrain.ter")
    b = bytearray(open(p, "rb").read())
    q = np.frombuffer(bytes(b), "<u2", N * N, 5).reshape(N, N).copy()
    f(q)
    b[5:5 + 2 * N * N] = q.tobytes()
    open(p, "wb").write(bytes(b))


def test_wall_goes_down_in_one_piece_or_not_at_all(tmp_path):
    """Ground held at two places of a wall: it stays whole. Held at one end only: one slope, no waves."""
    def bumps(ys):
        def f(q):
            for y in ys:
                q[y:y + 3, 8:10] += 460                       # 70 cm of earth against the wall
        return f
    wall = LONG + (_box(9.8, 10.2, 10, 60, Z - 1, Z + .25),)
    for name, ys, whole in (("a", (17, 36, 53), True), ("b", (12,), False)):
        lv, p = _run(tmp_path / name, [ROAD, wall], lambda l: _terrain(l, bumps(ys)))
        t = np.array([v for _, v in sorted(_tops(p[1]).items())])
        if whole:
            assert np.abs(t - Z - .25).max() < 1e-3
        else:
            down = t < Z + .02
            assert down.sum() > 30 and np.abs(np.diff(down.astype(int))).sum() == 1
            assert not down[0] and np.diff(t).max() < 1e-3    # one way down along the wall


def test_ramps_close_in_front_of_a_higher_wall(tmp_path):
    """A kept low wall that rises over STEP_MAX: no vertical end of the invisible slope in the lane."""
    P, T = _box(9.8, 10.2, 10, 40, Z - 1, Z + .3)
    P = P.copy()
    top = P[:, 2] > Z
    P[top, 2] += np.clip(P[top, 1] - 24, 0, 6) * .15           # 0.3 to 1.2 m high
    lv, _ = _run(tmp_path, [ROAD, LONG + ((P, T),)], lambda l: _terrain(l, lambda q: q[:, :10].__isub__(1800)))
    y = np.arange(5, 45, .01)
    for x in (10.25, 10.3, 10.4, 10.5):
        z = _heights(tmp_path, lv, np.full(len(y), x), y)
        assert np.abs(np.diff(z)).max() < .03, x
        assert z.max() <= Z + te.STEP_MAX + .01


def test_no_hump_round_a_post(tmp_path):
    """A post on the lane gets no slope, and no slope stands higher than STEP_MAX over the road."""
    P, T = _box(13, 13.1, 30, 31, Z - .2, Z + .3)
    P = P.copy()
    P[:, 1] = 30 + (P[:, 1] - 30) * .1
    P2, T2 = _box(12.95, 13.15, 30, 31, Z - .2, Z + .1)
    P2 = P2.copy()
    P2[:, 1] = 29.95 + (P2[:, 1] - 30) * .2
    lv, _ = _run(tmp_path, [ROAD, ("props/post.cdae", "steel", (P, T)), ("props/foot.cdae", "steel", (P2, T2))])
    a = np.arange(-1.5, 1.5, .02)
    X, Y = (v.ravel() for v in np.meshgrid(13.05 + a, 30.05 + a))
    far = np.maximum(np.abs(X - 13.05), np.abs(Y - 30.05)) > .15
    assert np.abs(_heights(tmp_path, lv, X[far], Y[far]) - Z).max() < 1e-3


def test_the_higher_wall_beside_stays(tmp_path):
    """A corner 2 cm from one that goes down, of a wall 1.9 m high, keeps its height."""
    high = _box(9.78, 10.22, 40.02, 50.02, Z - 1, Z + 1.9)
    lv, p = _run(tmp_path, [ROAD, LONG + (_box(9.8, 10.2, 10, 40, Z - 1, Z + .25),),
                            ("walls/walls_m3_+01_+00.cdae", "mp_wall_stone_top", high)])
    assert min(_tops(p[2]).values()) > Z + 1.89
    t = _tops(p[1])
    assert t[15] < Z and max(Z + .25 - v for v in t.values()) < te.HIGH


def test_wall_over_a_drop_stays(tmp_path):
    """It stays over a drop of 3 m, with a slope in front of it; with a guard rail beside it, it goes."""
    def deep(lv):
        _terrain(lv, lambda q: q[:, :10].__isub__(1966))

    def rail(lv):
        deep(lv)
        os.makedirs(os.path.join(lv, "forest"))
        with open(os.path.join(lv, "forest", "italy_guardrails_basic.forest4.json"), "w") as f:
            for y in range(8, 64, 3):
                f.write(json.dumps({"pos": [9.4, y, Z], "type": "italy_guardrails_basic"}) + "\n")
    wall = LONG + (_box(9.8, 10.2, 10, 60, Z - 1, Z + .3),)
    lv, p = _run(tmp_path / "a", [ROAD, wall], deep)
    assert min(_tops(p[1]).values()) > Z + .29
    x = np.arange(10.05, 11.5, .01)
    z = _heights(tmp_path / "a", lv, x, np.full(len(x), 35.3))
    assert abs(z[0] - Z - .3) < 1e-3 and np.abs(np.diff(z)).max() < .0125
    lv, p = _run(tmp_path / "b", [ROAD, wall], rail)
    assert max(_tops(p[1]).values()) < Z + .01


if __name__ == "__main__":
    import pathlib
    import tempfile
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            with tempfile.TemporaryDirectory() as t:
                f(pathlib.Path(t))
    print("ok")
