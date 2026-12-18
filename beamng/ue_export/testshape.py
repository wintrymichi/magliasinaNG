"""Asymmetric test shape for the axis and winding check in Unreal.

    python -m ue_export.testshape <output folder>

Writes axis_test.glb and axis_test.json. The shape is a box 4 m east x 2 m north x 1 m up in level metres, with a
material per face (test_east on the +x face, test_north on +y, test_up on top, test_other on the rest) and a
wedge on top pointing north. Imported into Unreal through glTF it must come out (without any actor transform)
with bounds X 0..400, Y -200..0, Z 0..100 cm (north = -Y), and every face must be visible from outside with
backface culling (one-sided materials). axis_test.json holds those expected bounds and two placements (one turned
30 degrees counter-clockwise seen from above, i.e. from east towards north) for the placement check.
"""
import json
import os
import sys

import numpy as np

from . import coords, gltf
from .shapes import Part


def quad(a, b, c, d):
    """Two triangles of the quad a b c d (counter-clockwise seen from outside)."""
    V = np.array([a, b, c, d], np.float32)
    n = np.cross(V[1] - V[0], V[2] - V[0])
    n = n / np.linalg.norm(n)
    return V, np.repeat(n[None], 4, 0).astype(np.float32), np.array([[0, 0], [1, 0], [1, 1], [0, 1]], np.float32), \
        np.array([[0, 1, 2], [0, 2, 3]], np.int32)


def build():
    X, Y, Z = 4.0, 2.0, 1.0
    faces = {
        "test_east": [quad((X, 0, 0), (X, Y, 0), (X, Y, Z), (X, 0, Z))],
        "test_north": [quad((X, Y, 0), (0, Y, 0), (0, Y, Z), (X, Y, Z))],
        "test_up": [quad((0, 0, Z), (X, 0, Z), (X, Y, Z), (0, Y, Z))],
        "test_other": [quad((0, Y, 0), (0, 0, 0), (0, 0, Z), (0, Y, Z)),          # west
                       quad((0, 0, 0), (X, 0, 0), (X, 0, Z), (0, 0, Z)),          # south
                       quad((0, 0, 0), (0, Y, 0), (X, Y, 0), (X, 0, 0))],         # bottom
    }
    # wedge on the top, pointing north: base along the south half, tip at the north edge
    a, b, tip = np.array([1.5, 0.5, Z]), np.array([2.5, 0.5, Z]), np.array([2.0, 1.8, Z])
    top = np.array([2.0, 0.9, Z + 0.4])
    wedge = []
    for p, q in ((a, b), (b, tip), (tip, a)):
        V = np.array([p, q, top], np.float32)
        n = np.cross(V[1] - V[0], V[2] - V[0])
        n = n / np.linalg.norm(n)
        wedge.append((V, np.repeat(n[None], 3, 0).astype(np.float32), np.zeros((3, 2), np.float32),
                      np.array([[0, 1, 2]], np.int32)))
    faces["test_north"].extend(wedge)
    shape = {}
    for mat, qs in faces.items():
        off, parts = 0, []
        for V, N, UV, T in qs:
            parts.append((V, N, UV, T + off))
            off += len(V)
        shape[mat] = Part(np.concatenate([p[0] for p in parts]), np.concatenate([p[1] for p in parts]),
                          np.concatenate([p[2] for p in parts]), None, np.concatenate([p[3] for p in parts]))
    return shape


def main(out):
    os.makedirs(out, exist_ok=True)
    gltf.write_glb(os.path.join(out, "axis_test.glb"), build(), name="axis_test")
    c, s = np.cos(np.radians(30)), np.sin(np.radians(30))
    places = [{"name": "axis_test_plain", "position_m": [10.0, 20.0, 300.0], "rotationMatrix": None},
              {"name": "axis_test_turned_30", "position_m": [20.0, 20.0, 300.0],
               "rotationMatrix": [c, s, 0, -s, c, 0, 0, 0, 1]}]
    for p in places:
        p.update(coords.transform_ue(p["position_m"], p["rotationMatrix"]))
        # where the box's +x (east) corner (4, 0, 0) must end up in the world, cm
        R = np.eye(3) if p["rotationMatrix"] is None else coords.rotation_rows_to_matrix(p["rotationMatrix"])
        p["expected_corner_4_0_0_cm"] = coords.point_ue(R @ np.array([4.0, 0, 0]) + p["position_m"]).round(2).tolist()
    meta = {"expected_bounds_cm": {"min": [0, -200, 0], "max": [400, 0, 140]},
            "faces": {"test_east": "+X (east)", "test_north": "-Y (north) and the wedge", "test_up": "+Z",
                      "test_other": "west, south, bottom"},
            "placements": places, "gltf_axes": coords.GLTF_AXES.tolist()}
    json.dump(meta, open(os.path.join(out, "axis_test.json"), "w"), indent=1)
    print("wrote", out)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "axis_test")
