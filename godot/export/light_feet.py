"""Where the poles of the traffic lights stand: the real surface under each foot, and never on a lane.

traffic_net.py knows only the AI roads: their height is that of the lane's middle, give or take half a metre, and the asphalt is
often wider than they say. This reads the finished zones (roads, pavements, islands, terrain) and writes light_feet.json, which
traffic_net.py takes: for each pole, by the place it would have without this, its foot and how much longer the arm of a mast has to
be so that its heads stay over their lanes.

    python godot/export/light_feet.py <roads.json> <signals.json> <osm_ticino.json.gz> <zone folder> [<zone folder> ...]

<zone folder>: what a zone's zip unpacks to (levels/<zone>/...), of the same draft the packs are made from; main/, theTerrain.* and the .cdae of
art/shapes/ are enough. Poles of other
zones keep what the file has. It prints how many feet were wrong before and after.
"""
import collections
import glob
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "light_feet.json")
REACH = 30.0                 # m round an approach whose surfaces are read
GROUPS = ("roads/", "walls", "tunnels", "railway", "buildings", "props/")      # the hand-made places (props/) bring pavements and lanes of their own
SMALL = ("roads/markings", "props/traffic_lights", "props/street_l", "props/signs", "props/osm", "props/delineators", "props/direction_signs",
         "props/entrance_signs", "props/country_poles", "props/radars", "props/motorway", "buildings/details")
UP, HILL = 0.4, 0.03         # m, and for each m from the approach: nothing higher over the road is a place for a pole (walls, steps)
STEP_TER = 0.5               # m of the terrain's samples there
BASE = (0.15, 0.30, 0.30, 0.15)   # m round the foot, by the kind of pole, that must be off the lanes, and level
LEVEL = 0.25                 # m
OFF = 0.05                   # m: a foot further than this from its surface is wrong
SIDE, AHEAD = 0.2, 0.4       # m, the steps of the search
LONGER = 5.0                 # m an arm may grow: a mast that has no place nearer becomes a pole at the roadside
NO_ISLAND = "no island"      # a small head of the middle that finds none: it is left out
RING = np.arange(8) * np.pi / 4


class Near:
    """The surfaces round the lights of one zone."""

    def __init__(self, T, mats, axes, ter, roofs):
        from markings_net import CARRIAGE_MATS
        from road_mesh import TriSurface
        n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
        up = n[:, 2] / np.maximum(np.linalg.norm(n, axis=1), 1e-12) > 0.5
        lane = np.isin(mats, CARRIAGE_MATS)
        self.axes, self.ter = axes, ter
        self.lane, self.rest = TriSurface(T[up & lane]), TriSurface(T[up & ~lane])
        self.roofs = TriSurface(T[up & roofs])

    @classmethod
    def of(cls, folder, zone, axes):
        return cls(*cls.read(folder, zone, axes))

    @staticmethod
    def read(folder, zone, axes):
        import bng
        from level_shapes import LevelShapes, Terrain
        from markings_net import CARRIAGE_MATS
        from scipy.spatial import cKDTree
        zi = bng.LevelFiles(folder)
        L = LevelShapes(zi, f"levels/{zone}")
        C = np.array([a[:2] for a in axes])
        tree = cKDTree(C)
        tris, mats, roofs = [np.zeros((0, 3, 3))], [], []
        for s in L.shapes:
            if not s.group.startswith(GROUPS) or s.group.startswith(SMALL):
                continue
            b = L.bounds(s)
            if b is None or np.hypot(*(np.clip(C, b[0][:2], b[1][:2]) - C).T).min() > REACH:
                continue
            for m, T in L.tris(s):
                lo, hi = T[:, :, :2].min(1), T[:, :, :2].max(1)
                ok = tree.query((lo + hi) / 2)[0] < REACH + np.hypot(*(hi - lo).T) / 2
                tris.append(T[ok])
                mats += [m] * int(ok.sum())
                roofs += [s.group.startswith(("buildings", "props/"))] * int(ok.sum())
        if not np.isin(mats, CARRIAGE_MATS).any():
            raise SystemExit(f"{zone}: no lane near its lights, are the shapes unpacked?")
        t = Terrain(zi, L.lv)
        X, Y = np.meshgrid(*[np.arange(-20, 20.01, STEP_TER)] * 2)
        return np.concatenate(tris), np.array(mats), axes, [t.at((a[0] + X).ravel(), (a[1] + Y).ravel()).reshape(X.shape) for a in axes], np.array(roofs, bool)

    def at(self, k, x, y, z):
        """(height, 0 ground, 1 pavement, island or yard, 2 lane) of the highest surface within 2 m of the height z, near approach k."""
        a, H = self.axes[k], self.ter[k]
        u, v = (np.clip((np.asarray(p) - c + 20) / STEP_TER, 0, H.shape[0] - 1.001) for p, c in ((x, a[0]), (y, a[1])))
        i, j = u.astype(int), v.astype(int)
        u, v = u - i, v - j
        t = (H[j, i] * (1 - u) + H[j, i + 1] * u) * (1 - v) + (H[j + 1, i] * (1 - u) + H[j + 1, i + 1] * u) * v
        Z = np.full(len(x), z)
        S = np.stack([t, self.rest.height(x, y, "near", Z), self.lane.height(x, y, "near", Z)])
        S = np.where(np.isfinite(S) & (np.abs(S - z) < 2.0), S, -1e9)
        return np.where(S.max(0) < -1e8, t, S.max(0)), S.argmax(0)

    def foot(self, k, x, y, z, kind):
        """(height, on a lane, whether a pole may stand there) of one place."""
        h, c = self.at(k, np.r_[x, x + BASE[kind] * np.cos(RING)], np.r_[y, y + BASE[kind] * np.sin(RING)], z)
        roof = self.roofs.height(np.array([x]), np.array([y]), "near", np.array([h[0] + 12.0]))[0]
        free = not (np.isfinite(roof) and 2.0 < roof - h[0] < 30.0) and h[0] - z < UP + HILL * np.hypot(x - self.axes[k][0], y - self.axes[k][1])
        return float(h[0]), c[0] == 2, not (c == 2).any() and np.abs(h - h[0]).max() < LEVEL and free


def find(near, k, post, pole, kind, wide=False):
    """The best place of a pole: (x, y, z, metres the arm gets longer, kind), None without one. wide: on either side, further away."""
    d, c, hw = np.array(post["look"]), np.array(post["axis"]), post["half"]
    right = np.array([d[1], -d[0]])
    side0, on0 = float((np.array(pole[:2]) - c[:2]) @ right), float((np.array(pole[:2]) - c[:2]) @ d)
    z, _, good = near.foot(k, pole[0], pole[1], c[2], kind)
    if good:
        return pole[0], pole[1], z, 0.0, kind
    sides = np.arange(-hw - 6, -hw + 1.5, SIDE) if kind == 3 else np.arange(hw - 1.0, hw + (14.0 if wide else 10.0), SIDE)
    sides = sides[sides - side0 <= LONGER] if kind in (1, 2) else sides
    on = np.arange(-1.0, 10.1 if kind == 3 else (25.0 if wide else 14.1), AHEAD)           # never behind who waits at the line
    G = [(abs(s - side0) + 0.45 * abs(u - on0) + (0.8 if s < side0 - 0.5 else 0.0), s, u) for s in sides for u in on]
    if kind == 0 and (post["oneway"] or wide):                                   # an island on the left does too
        G += [(3.0 + abs(s + side0) + 0.45 * abs(u - on0), s, u) for s in np.arange(-hw - (10 if wide else 5), -hw + 1, SIDE) for u in on]
    G = np.array(sorted(G))
    X = c[:2] + G[:, 2:] * d + G[:, 1:2] * right
    h, cl = near.at(k, X[:, 0], X[:, 1], c[2])
    for i in np.flatnonzero((cl != 2) & (h - c[2] < UP + HILL * np.hypot(*(X - c[:2]).T)) & (h - c[2] > -1.2)):
        z, _, good = near.foot(k, *X[i], c[2], kind)
        if good:
            return float(X[i, 0]), float(X[i, 1]), z, float(G[i, 1] - side0) if kind in (1, 2) else 0.0, kind
    return None


def key(pole):
    return f"{pole[0]:.2f} {pole[1]:.2f} {int(pole[5])}"


def place(near, posts, feet, count):
    """The feet of the poles of one zone into `feet`. posts: [(post, its poles as traffic_net.poles() gives them)]."""
    for k, (post, poles) in enumerate(posts):
        for q in poles:
            z, lane, _ = near.foot(k, q[0], q[1], q[2], int(q[5]))
            count["poles"] += 1
            count["before: off the ground"] += abs(q[2] - z) > OFF
            count["before: on a lane"] += lane
            count["before: either"] += lane or abs(q[2] - z) > OFF
            got = find(near, k, post, q, int(q[5])) or (find(near, k, post, q, 0, True) if int(q[5]) != 3 else None)
            if got is None and int(q[5]) == 3:
                feet[key(q)] = NO_ISLAND
                count["left out, no island"] += 1
                continue
            if got is None:                                            # a street between walls, a tunnel: at least on the ground
                got = (q[0], q[1], z, 0.0, int(q[5]))
                count["no place"] += 1
            feet[key(q)] = [round(float(v), 2) for v in got]
            z, lane, _ = near.foot(k, got[0], got[1], got[2], got[4])
            count["after: off the ground"] += abs(got[2] - z) > OFF
            count["after: on a lane"] += lane
            count["mast to pole"] += got[4] != int(q[5])
            count["moved more than 0.5 m"] += np.hypot(got[0] - q[0], got[1] - q[1]) > 0.5


def main(roads, signals, osm_file, *folders):
    sys.path[:0] = [HERE, os.path.join(HERE, "..", "..", "beamng", "pipeline")]
    import traffic_net as tn
    with open(signals, encoding="utf-8") as f:
        sig = tn.new_lights(roads, json.load(f), osm_file)
    posts = [(i["post"], tn.poles(i, {})) for i in sig["instances"] if "post" in i]
    feet = {}
    if os.path.exists(OUT):
        with open(OUT, encoding="utf-8") as f:
            feet = json.load(f)
    known = {key(q) for _, p in posts for q in p}
    feet = {k: v for k, v in feet.items() if k in known}
    count = collections.Counter()
    for folder in folders:
        zone = os.path.basename(glob.glob(os.path.join(folder, "levels", "*"))[0])
        with open(os.path.join(HERE, "..", "..", "beamng", "ticino", "zones", "ti", zone + ".json"), encoding="utf-8") as f:
            a = json.load(f)["core_local"]
        here = [p for p in posts if a[0] <= p[0]["axis"][0] < a[2] and a[1] <= p[0]["axis"][1] < a[3]]
        if here:
            place(Near.of(folder, zone, [p[0]["axis"] for p in here]), here, feet, count)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(dict(sorted(feet.items())), f, indent=0)
    print({k: int(v) for k, v in count.items()}, "without a surface yet:", len(known - set(feet)))


if __name__ == "__main__":
    main(*sys.argv[1:])
