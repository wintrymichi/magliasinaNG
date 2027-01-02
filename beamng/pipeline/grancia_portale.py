"""The underpass of Grancia under the A2, its east mouth by hand (finish step grancia_portale, 2027-01-02, zone ti_1_m1; on a finished level).

michi (2027-01-01, a picture of it): "Cos'e' sta merda? E' a Grancia. Guarda foto libere e mettila a posto". tunnels.py had set a headwall square
to the line of the road, which goes under the motorway at 67 degrees: a slab of concrete lay askew over the ramp, 4 m in front of the bank, and the walls of the
survey crossed it.

No free photo shows the mouth (46 pictures of Panoramax, all from the motorway above it; KartaView none). The aerial photo (SWISSIMAGE) and the
swisstopo heights show a flat slab with grass on it whose edge runs straight beside the motorway, 17 m long (x 4442.7, y -2587 to -2604), the
road 4.7 m under it, south of the road a small paved bay closed by a wall, and from its corner a stair of 13 m up to the road above. So: the tube
ends at that edge, a straight face of concrete stands there with the tube's own opening in it, the grass goes on over it, the pieces of wall behind the face
go, and the stair, which was a slope without steps, gets them. What the photo does not show (the face's own look, its parapet) is made up, plainly.
"""
import argparse, json, os, time
import numpy as np
import level_shapes as ls

ZONE = "ti_1_m1"
FACE = 4442.7                            # x of the slab's edge
BACK = 4438.0                            # where the grass over the tube is the map's own again
SOUTH, NORTH = -2604.4, -2586.6          # ends of the face
TOP, FOOT = 301.05, 295.0
CURB = 0.35                              # m of parapet over the grass, and its width
OPEN = (-2596.38, -2589.30, 299.77)      # the tube's inside where it meets the face: south wall, north wall, ceiling
AXIS = np.array([0.9166, 0.3998])        # of the tube at its mouth
STAIR = (4445.85, -2603.35, 4454.9, -2612.5)     # foot and head, its middle
STAIR_Z = (296.2, 303.5)
STAIR_W = 1.3
RISE = 0.17
MOUTH = (4440.9, -2598.6, 4446.6, -2588.9)       # the floor laid in front of the opening and into it, where the ground stood in the way
FLOOR = 296.34
NAME = "grancia_portale"


def quad(a, b, c, d):
    return [[a, b, c], [a, c, d]]


def box(x0, y0, z0, x1, y1, z1, sides="NSEWT"):
    """Faces of a box, seen from outside."""
    f = {"E": ((x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)), "W": ((x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1)),
         "N": ((x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1)), "S": ((x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)),
         "T": ((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)), "B": ((x0, y1, z0), (x1, y1, z0), (x1, y0, z0), (x0, y0, z0))}
    return [t for s in sides for t in quad(*f[s])]


def face():
    """The face with its opening, the ends of the slab, the parapet: triangles (k, 3, 3)."""
    a, b, h = OPEN
    t = box(BACK, SOUTH, FOOT, FACE, a, TOP, "ES") + box(BACK, b, FOOT, FACE, NORTH, TOP, "EN") + box(BACK, a, h, FACE, b, TOP, "E")
    t += box(FACE - CURB, SOUTH, TOP - 0.3, FACE + 0.06, NORTH, TOP + CURB, "NSEWTB")
    return np.array(t, float)


def roof():
    """What lies on the slab, under grass."""
    return np.array(quad((BACK, SOUTH, TOP - 0.02), (FACE - CURB, SOUTH, TOP), (FACE - CURB, NORTH, TOP), (BACK, NORTH, TOP - 0.02)), float)


def stair():
    """The steps, each a block as deep as two: triangles (k, 3, 3)."""
    A, B = np.array(STAIR[:2]), np.array(STAIR[2:])
    n = int(round((STAIR_Z[1] - STAIR_Z[0]) / RISE))
    go = float(np.linalg.norm(B - A))
    d = (B - A) / go
    side = np.array([-d[1], d[0]])
    dz = (STAIR_Z[1] - STAIR_Z[0]) / n
    T = np.concatenate([np.array(box(i * go / n, -STAIR_W / 2, (i - 1) * dz, (i + 1) * go / n, STAIR_W / 2, (i + 1) * dz, "WTNS"), float) for i in range(n)])
    return np.dstack([A[0] + T[..., 0] * d[0] + T[..., 1] * side[0], A[1] + T[..., 0] * d[1] + T[..., 1] * side[1], STAIR_Z[0] + T[..., 2]])


def floor():
    x0, y0, x1, y1 = MOUTH
    return np.array(quad((x0, y0, FLOOR), (x1, y0, FLOOR), (x1, y1, FLOOR), (x0, y1, FLOOR)), float)


def lowered(ter):
    """The heights of the ground with nothing over the floor of the mouth."""
    q = ter.q.copy()
    x0, y0, x1, y1 = MOUTH
    c, r = (slice(int(np.ceil((a - o) / ter.sq)), int((b - o) / ter.sq) + 1) for a, b, o in ((x0, x1, ter.x0), (y0, y1, ter.y0)))
    q[r, c] = np.minimum(q[r, c], int((FLOOR - 0.15 - ter.z0) / ter.maxh * 65535))
    return q


def behind(W):
    """Points in the slab, where no wall is to be seen or stands in the way of the road."""
    return (W[..., 0] > BACK + 2) & (W[..., 0] < FACE + 1.3) & (W[..., 1] > SOUTH + 0.05) & (W[..., 1] < NORTH - 0.4)


def to_face(W):
    """Where the tube's vertices in front of the face go: back along its axis, into the face."""
    out = np.zeros((len(W), 3))
    k = (W[:, 0] > FACE - 0.05) & (W[:, 0] < FACE + 8) & (W[:, 1] > SOUTH - 4) & (W[:, 1] < NORTH + 4)
    out[k, :2] = -np.outer((W[k, 0] - FACE + 0.05) / AXIS[0], AXIS)
    return out


def grancia_portale_step(root, report=None, level=None):
    import bng
    from config import LEVEL_NAME
    t0 = time.time()
    level = level or LEVEL_NAME
    if level != ZONE:
        print("grancia_portale: not in this zone", flush=True)
        return {}
    zi, lv = bng.LevelFiles(root), f"levels/{level}"
    if os.path.exists(os.path.join(root, lv, "art", "shapes", "tunnels", NAME + ".cdae")):
        print("grancia_portale: done already", flush=True)
        return {}
    L = ls.LevelShapes(zi, lv)
    near = [s for s in L.shapes + L.others if s.group in ("tunnels", "walls") and (b := L.bounds(s)) is not None
            and b[0][0] < FACE and b[1][0] > FACE and b[0][1] < NORTH and b[1][1] > SOUTH]
    tubes = [s for s in near if "/tunnel_" in s.file]
    if len(tubes) != 1:
        raise RuntimeError(f"grancia_portale: {len(tubes)} tubes at the mouth")
    tube, rep = tubes[0], {"tube": os.path.basename(tubes[0].file)}
    road = np.concatenate([t for m, t in L.tris(tube) if "asphalt" in m]).reshape(-1, 3)
    taken = {"tube": 0, "walls": 0}

    def outside(W, T, M, finest, N, U):
        q = W[T]
        at = (q[:, :, 1] > SOUTH - 4).all(1) & (q[:, :, 1] < NORTH + 4).all(1)
        gone = at & (q[:, :, 0] > FACE - 0.06).all(1) & ~np.char.endswith(M, "asphalt")
        gone |= at & (M == "mp_tunnel_portal") & (q[:, :, 0] > BACK).all(1)
        taken["tube"] += int(gone.sum())
        return (np.zeros(len(W)), None, ~gone, None) if gone.any() else None

    def walls(W, T, M, finest, N, U):
        gone = behind(W[T]).all(1)
        taken["walls"] += int(gone.sum())
        return (np.zeros(len(W)), None, ~gone, None) if gone.any() else None
    ls.write_files(zi, {s.file: d for s in near if s is not tube and (d := ls.mended(zi, s, walls)) is not None})
    ls.write_files(zi, {tube.file: ls.mended(zi, tube, outside)})

    def change(W, finest, N, U):
        from scipy.spatial import cKDTree
        dz = to_face(W)
        dz[cKDTree(road).query(W)[0] < 0.01] = 0
        return dz
    d = ls.moved(zi, tube, change)
    if d is not None:
        ls.write_files(zi, {tube.file: d})
    ter = ls.Terrain(zi, lv)
    ls.write_files(zi, {ter.name: ter.file(lowered(ter))})
    import cdae
    names = {ls.plain(m["name"]): m["name"] for m in cdae.decode(zi.read(tube.file))["materials"]}      # zone_names gave some a name of their own
    mb = bng.MeshBuilder()
    for mat, T, colour in (("mp_tunnel_portal", face(), None), ("mp_road_asphalt", floor(), None), ("mp_tunnel_walk", stair(), None), ("mp_steep_bank", roof(), (0.33, 0.36, 0.20))):
        P = T.reshape(-1, 3)
        C = np.ones((len(P), 3)) if colour is None else np.tile(colour, (len(P), 1))
        mb.add(names.get(mat, mat), P, bng.box_uvs_soup(P, 3.0), bng.flat_normals_soup(P), np.arange(len(P)).reshape(-1, 3), np.c_[C, np.ones(len(P))])
    o = np.array([FACE, (SOUTH + NORTH) / 2, TOP])
    path = os.path.join(root, lv, "art", "shapes", "tunnels", NAME + ".dae")
    mb.write_dae(path, name=NAME, origin=o)
    import compile_shapes
    err = compile_shapes.compile_one(path)[3]
    if err:
        raise RuntimeError(f"grancia_portale: the mouth does not compile: {err}")
    os.remove(path)
    items = f"{lv}/main/MissionGroup/tunnels/items.level.json"
    row = bng.tsstatic(f"/{lv}/art/shapes/tunnels/{NAME}.cdae", o, __parent="tunnels")
    ls.write_files(zi, {items: zi.read(items).rstrip(b"\n") + b"\n" + json.dumps(row, separators=(",", ":")).encode() + b"\n"})
    rep.update(taken, seconds=round(time.time() - t0))
    print("grancia_portale:", json.dumps(rep), flush=True)
    if report:
        with open(report, "w") as f:
            json.dump(rep, f, indent=1)
    return rep


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root")
    ap.add_argument("--level")
    ap.add_argument("--report")
    a = ap.parse_args()
    grancia_portale_step(os.path.abspath(a.root), a.report, a.level)
