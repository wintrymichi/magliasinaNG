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
    P, T = sheet(x0, x1, y0, y1, lambda x, y: z + 0 * x, step=2.0)
    c = np.array([[x0, y0], [x1, y0], [x1, y1], [x0, y1]], float)
    n = len(P)
    P = np.concatenate([P, np.c_[c, np.full(4, z)], np.c_[c, np.full(4, z - depth)]])
    for k in range(4):
        a, b = n + k, n + (k + 1) % 4
        T = np.concatenate([T, [[a, a + 4, b + 4], [a, b + 4, b]]])
    return P, T


def make(tmp):
    root = level(tmp, lambda x, y: 10 + 0 * x, [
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
            assert set(mats) <= {"mp_road_asphalt", "mp_sidewalk"}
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
