"""The asymmetric box that proves axes, winding, texture v and rotations, through the real exporter: a made-up level with
one shape, 3 m east x 2 m north x 1 m high, a letter on every face (E N W S U D) upright and readable from outside, placed
once as it is and once turned (30 degrees counter-clockwise seen from above, after leaning 20 degrees about its own x axis).

    python testcube.py <folder>        writes <folder>/src (the level) and <folder>/pkg (the package)

What must be seen, for example from the south-east: S left and E right, no letter mirrored, no face missing."""
import json
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "..", "beamng", "ticino")]
import axes  # noqa: E402
import blocks  # noqa: E402
import export_zone  # noqa: E402
import tdm  # noqa: E402
from shapes import cdae  # noqa: E402

SIZE = np.array([3.0, 2.0, 1.0])
# letter: outward normal, the direction of the picture's right and up (BeamNG axes), colour
FACES = {"E": ((1, 0, 0), (0, 1, 0), (0, 0, 1), (200, 60, 50)), "N": ((0, 1, 0), (-1, 0, 0), (0, 0, 1), (60, 90, 200)),
         "W": ((-1, 0, 0), (0, -1, 0), (0, 0, 1), (210, 180, 50)), "S": ((0, -1, 0), (1, 0, 0), (0, 0, 1), (60, 160, 70)),
         "U": ((0, 0, 1), (1, 0, 0), (0, 1, 0), (230, 230, 230)), "D": ((0, 0, -1), (1, 0, 0), (0, -1, 0), (120, 70, 160))}
TURN = (30.0, 20.0)         # degrees: about z, then about the box's own x
PLACES = ((40.0, 40.0, 201.0), (48.0, 40.0, 201.0))


def box():
    """Positions, triangles (counter-clockwise), normals, uv (v up) as a Collada file has them."""
    P, T, N, UV = [], [], [], []
    for i, (n, r, u, _) in enumerate(FACES.values()):
        n, r, u = (np.array(a, float) for a in (n, r, u))
        assert np.allclose(np.cross(r, u), n)
        for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            P.append((n + a * r + b * u) * SIZE / 2)
            N.append(n)
            UV.append(((i + (a + 1) / 2) / 6, (b + 1) / 2))
        T += [[4 * i, 4 * i + 1, 4 * i + 2], [4 * i, 4 * i + 2, 4 * i + 3]]
    return np.array(P), np.array(T), np.array(N), np.array(UV)


def rotation():
    a, b = (math.radians(v) for v in TURN)
    Rz = np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]])
    Rx = np.array([[1, 0, 0], [0, math.cos(b), -math.sin(b)], [0, math.sin(b), math.cos(b)]])
    return Rz @ Rx


def level(root):
    """A level of one tile (flat ground at 200 m) with the two boxes, laid out as the released zips are."""
    L = os.path.join(root, "levels", "ticino")
    for d in ("tiles", "blocks/terrain", "z/t/art/shapes/test", "main/MissionGroup/level_objects/Water", "main/MissionGroup/PlayerDropPoints"):
        os.makedirs(os.path.join(L, d), exist_ok=True)

    def put(name, data):
        with open(os.path.join(L, name), "wb") as f:
            f.write(data if isinstance(data, bytes) else json.dumps(data).encode())

    B = 1280
    put("stream.json", {"origin": [0.0, 0.0], "square": 1.5, "cell": 256, "block": B, "z0": 150.0, "maxHeight": 3500.0, "colCell": 64.0,
                        "materials": ["Grass"], "baseFlat": {"Grass": [107, 103, 72]}, "forestTypes": ["tree_oak_large_a"], "colGroundTypes": ["default", "GRASS"]})
    h = int(round(50 / 3500 * 65535))
    put("blocks/terrain/t_0_0.bin", np.full((B, B), h, "<u2").tobytes() + np.zeros((B, B), "u1").tobytes())
    P, T, N, UV = box()
    put("z/t/art/shapes/test/box.cdae", cdae.encode(P, T, N, UV, material="test_box"))
    im = Image.new("RGB", (6 * 128, 128))
    dr, font = ImageDraw.Draw(im), ImageFont.load_default(100)
    for i, (k, f) in enumerate(FACES.items()):
        dr.rectangle((128 * i, 0, 128 * i + 127, 127), fill=f[3])
        dr.text((128 * i + 64, 64), k, fill="black", font=font, anchor="mm")
    im.save(os.path.join(L, "z/t/art/shapes/test/t_box.png"))
    put("z/t/art/shapes/test/main.materials.json", {"test_box": {"name": "test_box", "mapTo": "test_box", "class": "Material", "Stages": [
        {"baseColorMap": "/levels/ticino/z/t/art/shapes/test/t_box.png", "roughnessFactor": 0.9}]}})
    o = {"class": "TSStatic", "shapeName": "/levels/ticino/z/t/art/shapes/test/box.cdae", "g": "buildings", "r": 6}
    q = blocks.quat_conj_from_rows(rotation().T.reshape(-1).tolist())            # a level's rotationMatrix: the axes in its rows
    put("tiles/o_0_0.json", [dict(o, p=list(PLACES[0]), collisionType="None"), dict(o, p=list(PLACES[1]), q=q, collisionType="Visible Mesh Final")])
    put("tiles/t_0_0.trees.json", [[0, 60.0, 60.0, 200.0, 30.0, 1.0]])
    put("main/MissionGroup/level_objects/Water/items.level.json", b"")
    put("main/MissionGroup/PlayerDropPoints/items.level.json", b"")
    with open(os.path.join(root, "asset_map.json"), "w") as f:
        free = {"licence": "CC0-1.0", "source": "testcube.py"}
        json.dump({"textures": {"/levels/ticino/z/t/*": free}, "shapes": {"tree_oak_large_a": {"mesh": "meshes/post.tdm", **free}},
                   "materials": {"free_post": {"color": [0.5, 0.35, 0.2, 1], "albedo": "textures/post.png", **free}}}, f)
    for d in ("textures", "meshes"):                # the free files: a post for the one tree
        os.makedirs(os.path.join(root, "free", d), exist_ok=True)
    Image.new("RGB", (4, 4), "white").save(os.path.join(root, "free/textures/post.png"))
    with open(os.path.join(root, "free/meshes/post.tdm"), "wb") as f:
        f.write(tdm.encode([{"end_m": 0, "surfaces": [{"material": "free_post", "pos": axes.vec(P * [0.2, 0.2, 2]), "normal": axes.vec(N), "uv": UV, "index": T[:, ::-1]}]}]))


def main(folder):
    src = os.path.join(folder, "src")
    level(src)
    return export_zone.run([src], "testcube", [(0, 0)], os.path.join(folder, "pkg"), 1, os.path.join(src, "asset_map.json"), assets=os.path.join(src, "free"))


if __name__ == "__main__":
    main(sys.argv[1])
