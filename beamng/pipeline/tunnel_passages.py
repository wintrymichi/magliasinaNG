"""Buildings opened where a road tunnel runs through them (Ticino v3.8). Ticino zones only.

The north portal of the Gotthard at Goeschenen is a building of swissBUILDINGS3D, 170 m long: its two end walls closed both lanes
of the tunnel from side to side (found in the game, 2026-12-26). buildings_mesh.passages opens a building over every road of the
network, but the tunnels are not in the network: tunnels.py builds them at the end, on their own lines, and cuts only the skin,
the walls, the fences and the yards.

This step reads the finished level: the AI roads of the group `tunnels` give the way, and every face of a building (drawn, far
or for the collision) inside the clear way of a tube is cut out of it along the edge of the way. The tube's own walls and vault
stand there, so the cut is not seen. Nothing to cut on a second run.
    python tunnel_passages.py LEVELROOT [--level ti_m3_9] [--report x.json]"""
import argparse, json, os, sys
import numpy as np
import shapely
import level_shapes as ls
import tilepool
from passage_cut import cut_passage

WALK = 1.05                 # m beside the carriageway up to the tube's wall (tunnels.WALK), into its concrete a little
HIGH = 5.8                  # m over the road: the vault (tunnels: ROAD_CLEARANCE + 0.9), into its concrete a little
DEEP = 0.4                  # m under it
PIECE = 20.0                # m of way cut as one box: over that a road falls or climbs too much
NOTHING = 1e-3              # m2, a face without a surface
LEAST = 0.02                # m2 of a face inside the way, or it stays as it is
PLAIN = 2.0                 # m, least width of a way (paths and galleries for mining stay as they are)
GROUPS = ("/shapes/buildings/",)


def ways(rows):
    """[(polygon, bottom, top)] of the clear way of every road tunnel, PIECE m each, from its AI road."""
    out = []
    for o in rows:
        N = np.asarray(o["nodes"], np.float64)
        N = N[np.r_[True, np.linalg.norm(np.diff(N[:, :2], axis=0), axis=1) > 1e-3]]
        if len(N) < 2 or np.median(N[:, 3]) < PLAIN:
            continue
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(N[:, :2], axis=0), axis=1))]
        cuts = np.linspace(0, s[-1], max(1, int(np.ceil(s[-1] / PIECE))) + 1)
        for a, b in zip(cuts[:-1], cuts[1:]):
            q = np.unique(np.r_[a, s[(s > a) & (s < b)], b])
            P = np.stack([np.interp(q, s, N[:, k]) for k in range(4)], 1)
            band = shapely.LineString(P[:, :2]).buffer(P[:, 3].max() / 2 + WALK, cap_style="flat", join_style="mitre")
            if not band.is_empty:
                out.append((band.buffer(0.02), P[:, 2].min() - DEEP, P[:, 2].max() + HIGH))
    return out


def area(T):
    return 0.5 * float(np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1).sum()) if len(T) else 0.0


def opened(boxes, tree):
    """The change of level_shapes.mended: the faces inside the boxes cut out."""
    def change(W, T, M, finest, N, U):
        X = W[T]
        lo, hi = X.min(1), X.max(1)
        keep, src, P, UV, tri = np.ones(len(T), bool), [], [], [], []
        f, b = tree.query(shapely.box(lo[:, 0], lo[:, 1], hi[:, 0] + 1e-6, hi[:, 1] + 1e-6))
        for i in np.unique(f):
            if area(X[i][None]) < NOTHING:     # three corners on one line, as long as the house: drive_check still ran into it
                keep[i] = not any(hi[i, 2] > boxes[j][1] and lo[i, 2] < boxes[j][2] for j in b[f == i])
                continue
            left = X[i][None]
            for j in b[f == i]:
                band, zb, zt = boxes[j]
                if hi[i, 2] <= zb or lo[i, 2] >= zt:
                    continue
                left = cut_passage(left, band, zb, zt)
            if area(X[i][None]) - area(left) < LEAST:         # it only touches the edge of the way: cut there in an earlier run
                continue
            keep[i] = False
            left = left[[area(t[None]) >= NOTHING for t in left]]
            if len(left):                       # the pieces take the place on the texture they had
                e1, e2 = X[i, 1] - X[i, 0], X[i, 2] - X[i, 0]
                G = np.linalg.inv([[e1 @ e1, e1 @ e2], [e1 @ e2, e2 @ e2]])
                q = left.reshape(-1, 3)
                w = np.stack([(q - X[i, 0]) @ e1, (q - X[i, 0]) @ e2], 1) @ G
                u = U[T[i]].astype(np.float64)
                P.append(q)
                UV.append(u[0] + w[:, :1] * (u[1] - u[0]) + w[:, 1:] * (u[2] - u[0]))
                src.append(np.full(len(q), T[i, 0]))
                tri.append(np.full(len(left), i))
        if keep.all():
            return None
        new = None
        if P:
            src, tri = np.concatenate(src), np.concatenate(tri)
            new = ls.New(src, np.concatenate(P), N[src], np.concatenate(UV), np.arange(len(src)).reshape(-1, 3), tri, corners=3)
        return np.zeros(len(W)), None, keep, new
    return change


def open_level(zi, lv):
    """({file: new bytes}, report) of the level's buildings opened over its road tunnels."""
    names = [n for n in zi.NameToInfo if n.startswith(f"{lv}/main/") and n.endswith("items.level.json")]
    rows = {n: ls.read_rows(zi, n) for n in names}
    boxes = ways([o for n in names if "/MissionGroup/tunnels/" in n for o in rows[n]
                  if o.get("class") == "DecalRoad" and len(o.get("nodes", [])) > 1])
    if not boxes:
        return {}, {"ways": 0, "shapes": []}
    tree = shapely.STRtree([b[0] for b in boxes])
    place = {}
    for n in names:
        for o in rows[n]:
            f = o.get("shapeName", "").lstrip("/")
            if o.get("class") == "TSStatic" and any(g in f for g in GROUPS) and f in zi.NameToInfo:
                place.setdefault(f, []).append(o)
    todo = [(f, r[0]) for f, r in sorted(place.items()) if len(r) == 1]      # a model placed more than once is no house of the survey

    def work(a):
        f, o = a
        s = ls.Shape(f, o.get("position"), o.get("rotationMatrix"), o.get("scale"), "", None, None)
        if s.rot is not None and not np.allclose(s.rot, np.eye(3)):
            return f, None
        return f, ls.mended(zi, s, opened(boxes, tree))
    out = {f: b for f, b in tilepool.pmap(work, todo, tilepool.level_workers(zi), chunksize=4, label="tunnel_passages") if b}
    return out, {"ways": len(boxes), "shapes": sorted(f.rsplit("/", 1)[-1] for f in out)}


def tunnel_passages_step(root, report=None, level=None):
    """Finish step: the buildings of the level in `root` opened over its road tunnels."""
    import bng
    if level is None:                          # the slices have no configuration, nor the libraries it reads with
        from config import LEVEL_NAME as level
    zi = bng.LevelFiles(root)
    out, res = open_level(zi, f"levels/{level}")
    ls.write_files(zi, out)
    if report:
        with open(report, "w") as f:
            json.dump(res, f, indent=1)
    print("tunnel_passages:", json.dumps(res), flush=True)
    return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--level", help="the level's folder name; or else that of the configuration")
    ap.add_argument("--report")
    a = ap.parse_args()
    tunnel_passages_step(os.path.abspath(a.root), a.report, a.level)
    sys.exit(0)
