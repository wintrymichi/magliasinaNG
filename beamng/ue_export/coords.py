"""BeamNG level frame -> Unreal Engine frame, and the axes written into glTF files.

BeamNG (and the pipeline): metres, x east, y north, z up, right-handed.
Unreal Engine:              centimetres, X forward, Y right, Z up, left-handed.

    UE = (x * 100, -y * 100, z * 100)

North becomes -Y in Unreal, so the map is not mirrored (east stays to the right of north seen from above).

glTF 2.0 is metres, +Y up, right-handed. Unreal's glTF importer (Interchange) converts glTF to its own frame
(axes and centimetres). GLTF_AXES is the matrix that takes a BeamNG vector to the glTF vector which that importer
turns into the UE vector above; it was checked with the asymmetric test shape (testshape.py) imported into the
editor, see beamng/ue_export/README.md. Triangles are rewound when the matrix mirrors.
"""
import numpy as np

CM = 100.0

# BeamNG (x, y, z) -> glTF (x, z, -y): the usual Z-up right-handed to Y-up right-handed turn (Blender's export).
GLTF_AXES = np.array([[1.0, 0.0, 0.0],
                      [0.0, 0.0, 1.0],
                      [0.0, -1.0, 0.0]])

MIRROR_Y = np.diag([1.0, -1.0, 1.0])


def set_gltf_axes(name):
    """Pick another mapping by name (for the axis test): 'blender' (default) or 'mirror' (glTF = (x, z, y))."""
    global GLTF_AXES
    GLTF_AXES = {"blender": np.array([[1.0, 0, 0], [0, 0, 1.0], [0, -1.0, 0]]),
                 "mirror": np.array([[1.0, 0, 0], [0, 0, 1.0], [0, 1.0, 0]])}[name]


def to_gltf(V):
    return np.asarray(V, np.float64) @ GLTF_AXES.T


def gltf_mirrors():
    return np.linalg.det(GLTF_AXES) < 0


def point_ue(p):
    """A BeamNG point (m) -> UE location (cm)."""
    p = np.asarray(p, np.float64)
    return p * np.array([CM, -CM, CM])


def rotation_rows_to_matrix(rows):
    """BeamNG rotationMatrix (9 numbers, row-major; the ROWS are the object's x, y, z axes in the world, see
    bng.rot_local_x_to) -> 3x3 matrix R with world = R @ local."""
    return np.asarray(rows, np.float64).reshape(3, 3).T


def rotation_ue(R):
    """World = R @ local in BeamNG -> the same rotation in UE coordinates (mirror both sides)."""
    return MIRROR_Y @ R @ MIRROR_Y


def quat_from_matrix(R):
    """(x, y, z, w) of a proper rotation matrix (world = R @ local)."""
    R = np.asarray(R, np.float64)
    t = np.trace(R)
    if t > 0:
        s = np.sqrt(t + 1.0) * 2
        w, x, y, z = 0.25 * s, (R[2, 1] - R[1, 2]) / s, (R[0, 2] - R[2, 0]) / s, (R[1, 0] - R[0, 1]) / s
    elif R[0, 0] > R[1, 1] and R[0, 0] > R[2, 2]:
        s = np.sqrt(1.0 + R[0, 0] - R[1, 1] - R[2, 2]) * 2
        w, x, y, z = (R[2, 1] - R[1, 2]) / s, 0.25 * s, (R[0, 1] + R[1, 0]) / s, (R[0, 2] + R[2, 0]) / s
    elif R[1, 1] > R[2, 2]:
        s = np.sqrt(1.0 + R[1, 1] - R[0, 0] - R[2, 2]) * 2
        w, x, y, z = (R[0, 2] - R[2, 0]) / s, (R[0, 1] + R[1, 0]) / s, 0.25 * s, (R[1, 2] + R[2, 1]) / s
    else:
        s = np.sqrt(1.0 + R[2, 2] - R[0, 0] - R[1, 1]) * 2
        w, x, y, z = (R[1, 0] - R[0, 1]) / s, (R[0, 2] + R[2, 0]) / s, (R[1, 2] + R[2, 1]) / s, 0.25 * s
    q = np.array([x, y, z, w])
    return q / np.linalg.norm(q)


def transform_ue(position, rows=None, scale=None):
    """UE transform of a placed object: {"loc": [cm], "quat": [x, y, z, w], "scale": [3]}.

    Scale is applied in the object's own axes, so a non-uniform scale stays on the same axes after the mirror.
    A rotation that is not proper (det < 0, a mirrored object) is split into a proper rotation and scale -1 on z."""
    R = np.eye(3) if rows is None else rotation_rows_to_matrix(rows)
    s = np.ones(3) if scale is None else (np.full(3, float(scale)) if np.isscalar(scale) else np.asarray(scale, float))
    # rows of BeamNG matrices can carry a scale: take it out
    n = np.linalg.norm(R, axis=0)
    n[n == 0] = 1
    R = R / n
    s = s * n
    if np.linalg.det(R) < 0:
        R[:, 2] *= -1
        s[2] *= -1
    return {"loc": [round(float(v), 3) for v in point_ue(position)],
            "quat": [round(float(v), 7) for v in quat_from_matrix(rotation_ue(R))],
            "scale": [round(float(v), 5) for v in s]}
