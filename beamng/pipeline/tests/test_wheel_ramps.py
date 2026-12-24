"""wheel_ramps on a small level made here: no vertical edge a tyre can hit is left beside paved ground."""
import glob
import json
import os

import numpy as np

import perf_collision as pc
import wheel_ramps as wr
from config import LEVEL_NAME, TER_X0, TER_Y0
from test_one_ground import level, sheet

LV = f"levels/{LEVEL_NAME}"
X0, Y0 = TER_X0 + 30, TER_Y0 + 30


def slab(x0, x1, y0, y1, z, depth=0.5):
    """A flat top with vertical sides: (P, T)."""
    P, T = sheet(x0, x1, y0, y1, lambda x, y: z + 0 * x, step=min(2.0, x1 - x0, y1 - y0))
    c = np.array([[x0, y0], [x1, y0], [x1, y1], [x0, y1]], float)
    n = len(P)
    P = np.concatenate([P, np.c_[c, np.full(4, z)], np.c_[c, np.full(4, z - depth)]])
    for k in range(4):
        a, b = n + k, n + (k + 1) % 4
        T = np.concatenate([T, [[a, a + 4, b + 4], [a, b + 4, b]]])
    return P, T


def make(tmp, ground=lambda x, y: 10 + 0 * x, more=()):
    root = level(tmp, ground, [*more,
        ("roads/surfaces", "roads/road_m3_+00_+00", "mp_road_asphalt", slab(X0, X0 + 40, Y0, Y0 + 8, 10.10)),
        ("roads/sidewalks", "roads/sidewalks_+00_+00", "mp_sidewalk", slab(X0, X0 + 40, Y0 + 8, Y0 + 10, 10.22)),
        ("walls", "walls/walls_+00_+00", "mp_wall", slab(X0 + 10, X0 + 20, Y0 - 0.6, Y0 - 0.3, 10.95))])
    top = os.path.join(str(tmp), LV, "main", "MissionGroup")
    with open(os.path.join(top, "roads", "items.level.json"), "w") as f:
        f.write('{"class":"SimGroup","name":"surfaces","__parent":"roads"}\n')
    f = os.path.join(top, "level_objects", "terrain", "items.level.json")
    with open(f) as h:
        o = json.loads(h.read())
    with open(f, "w") as h:
        h.write(json.dumps(dict(o, position=[TER_X0, TER_Y0, 0])) + "\n")
    return root or str(tmp)


def ramps(tmp):
    out = []
    with open(os.path.join(str(tmp), LV, "main/MissionGroup/roads/ramps/items.level.json")) as f:
        for ln in f:
            o = json.loads(ln)
            assert o["collisionType"] == "Collision Mesh"
            P, T, _, mats = pc.tile_mesh(os.path.join(str(tmp), o["shapeName"].lstrip("/")))
            assert set(mats) <= {"mp_road_asphalt", "mp_sidewalk", "mp_wall"}
            out.append((P + o["position"])[T[:, ::-1]])
    return np.concatenate(out)


def test_edges_become_ramps(tmp_path):
    make(tmp_path)
    root = str(tmp_path)
    st = wr.wheel_ramps_step(root, workers=1)
    assert st["shapes"] >= 1
    T = ramps(tmp_path)
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    n /= np.linalg.norm(n, axis=1)[:, None]
    assert (n[:, 2] > 0.7).all()                                     # they look up and none is steep
    assert T[:, :, 2].max() < 10.23 and T[:, :, 2].min() < 10.0      # from the border to under the ground
    # nothing climbs on the wall
    assert T[:, :, 2][T[:, :, 1] < Y0 - 0.1].max() < 10.11
    # wheel tracks across every edge: no vertical rise is left
    objs = wr.rows(os.path.join(root, LV))
    with open(os.path.join(root, LV, "main/MissionGroup/roads/ramps/items.level.json")) as f:
        objs += [(wr.GROUP, json.loads(ln)) for ln in f]
    wr.prepare(root, objs)
    t = np.arange(-2, 14, 0.02)
    u = np.arange(-2, 42, 0.02)
    for x, y in [(X0 + v + 0 * t, Y0 + t) for v in (0.7, 7.3, 25.1, 39.9)] + [(X0 + u, Y0 + v + 0 * u) for v in (3.1, 8.9)] + \
            [(X0 - 1 + t / 2, Y0 - 1 + t / 2)]:                      # the last one over the corner
        h = wr.ground(x, y, np.full(len(x), 10.3))
        assert np.abs(np.diff(h)).max() < 0.03


def test_a_second_run_changes_nothing(tmp_path):
    make(tmp_path)

    def run():
        wr.wheel_ramps_step(str(tmp_path), workers=1)
        out = {}
        for f in glob.glob(f"{tmp_path}/{LV}/**/*", recursive=True):
            if os.path.isfile(f):
                with open(f, "rb") as h:
                    out[f] = h.read()
        return out
    assert run() == run()


def lifted(tmp, x, y, z=10.3):
    """The ground without and with the ramps at the points."""
    root = str(tmp)
    objs = wr.rows(os.path.join(root, LV))
    wr.prepare(root, objs)
    a = wr.ground(x, y, np.full(len(x), z))
    with open(os.path.join(root, LV, "main/MissionGroup/roads/ramps/items.level.json")) as f:
        wr.prepare(root, objs + [(wr.GROUP, json.loads(ln)) for ln in f])
    return a, wr.ground(x, y, np.full(len(x), z))


def test_no_ramp_climbs_a_wall_beside_the_road(tmp_path):
    """A wall of 34 cm 10 cm from the road, and one that rises from the ground to 2 m: a ramp there would throw the car."""
    P, T = sheet(X0 + 4, X0 + 24, Y0 - 3.0, Y0 - 2.7, lambda x, y: 10 + (x - X0 - 4) / 10, step=0.3)
    make(tmp_path, more=[("walls", "walls/low_+00_+00", "mp_wall", slab(X0 + 25, X0 + 35, Y0 - 0.4, Y0 - 0.1, 10.44)),
                         ("roads/surfaces", "roads/yard_+00_+00", "mp_road_asphalt", slab(X0, X0 + 40, Y0 - 8, Y0 - 3.4, 10.01)),
                         ("walls", "walls/rising_+00_+00", "mp_wall", (P, T))])
    wr.wheel_ramps_step(str(tmp_path), workers=1)
    v = np.arange(X0 + 25.5, X0 + 34.5, 0.1)
    a, b = lifted(tmp_path, v, np.full(len(v), Y0 + 0.2))            # on the road beside the low wall
    assert np.abs(b - a).max() < 0.005
    T = ramps(tmp_path)
    near = (np.abs(T[:, :, 1] - (Y0 - 2.85)) < 1).all(1)
    assert near.any() and T[near][:, :, 2].max() < 10.5              # the rising wall: only as far as it is low
    assert np.ptp(T[:, :, 2], axis=1).max() < wr.DROP_MAX + 0.15


def test_the_ramps_make_no_edge_of_their_own(tmp_path):
    """A road on rolling ground: every open side of a ramp lies in the ground."""
    make(tmp_path, ground=lambda x, y: 10 + 0.12 * np.sin(x / 1.7) * np.cos(y / 2.3) - 0.1)
    wr.wheel_ramps_step(str(tmp_path), workers=1)
    T = ramps(tmp_path)
    P, F, _ = pc.weld(T.reshape(-1, 3), np.arange(len(T) * 3).reshape(-1, 3), 1e-3)
    a, b, n, _ = wr.borders(P, F[:, ::-1], np.zeros(len(F), np.int64))
    c, L = (a + b) / 2, np.linalg.norm(b - a, axis=1)
    lifted(tmp_path, c[:, 0], c[:, 1])                               # (loads the ground with the ramps)
    q = c[:, :2] + n * 0.03
    step = c[:, 2] - wr.ground(q[:, 0], q[:, 1], c[:, 2])
    assert L[step > 0.05].sum() < 0.01 * L.sum()


def test_only_beside_driven_roads(tmp_path):
    """road=...: a level whose traffic drives nowhere near gets no ramps."""
    make(tmp_path)
    assert wr.wheel_ramps_step(str(tmp_path), workers=1, road=3)["triangles"] == 0


def test_a_level_without_roads(tmp_path):
    level(tmp_path, lambda x, y: 10 + 0 * x, [])
    assert wr.wheel_ramps_step(str(tmp_path), workers=1)["shapes"] == 0
