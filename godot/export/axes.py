"""BeamNG axes (x east, y north, z up) to Godot axes (x east, y up, z south): godot = (x, z, -y).

It is a rotation, so it mirrors nothing and triangles keep their winding: .cdae shapes and collision cells are clockwise
seen from outside, and so are Godot's front faces. Texture v is already flipped in a .cdae (0 at the top of the image, as in
Godot): neither may be flipped again."""
import math

import numpy as np

C = np.array([[1.0, 0, 0], [0, 0, 1.0], [0, -1.0, 0]])        # godot = C @ beamng


def vec(v):
    """Vectors (n, 3) or (3,) of BeamNG in Godot axes."""
    v = np.asarray(v)
    return np.stack([v[..., 0], v[..., 2], -v[..., 1]], -1)


def tile_quat(q):
    """The q of a tile entry (the CONJUGATE of the rotation, blocks.quat_conj_from_rows) as the local-to-world quaternion in
    Godot axes."""
    x, y, z, w = -q[0], -q[1], -q[2], q[3]
    return [x, z, -y, w]


def mat_quat(R):
    """Quaternion [x, y, z, w] of a rotation matrix (3, 3), local to world, w >= 0."""
    R = np.asarray(R, float)
    K = np.array([[R[0, 0] - R[1, 1] - R[2, 2], 0, 0, 0],
                  [R[0, 1] + R[1, 0], R[1, 1] - R[0, 0] - R[2, 2], 0, 0],
                  [R[0, 2] + R[2, 0], R[1, 2] + R[2, 1], R[2, 2] - R[0, 0] - R[1, 1], 0],
                  [R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1], R[0, 0] + R[1, 1] + R[2, 2]]]) / 3.0
    q = np.linalg.eigh(K)[1][:, -1]
    return q if q[3] >= 0 else -q


def quat_mat(q):
    x, y, z, w = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def forest_matrix(yaw, ex=0.0, ey=0.0):
    """Local-to-world matrix (BeamNG axes) of a trees.json row's angles in degrees: the inverse of region.forest_turn."""
    a, b, c = math.radians(ex), math.radians(ey), math.radians(-yaw)
    sa, ca, sb, cb, sc, cc = math.sin(a), math.cos(a), math.sin(b), math.cos(b), math.sin(c), math.cos(c)
    r0 = [cb * cc - sa * sb * sc, cb * sc + sa * sb * cc, -ca * sb]
    r1 = [-ca * sc, ca * cc, sa]
    return np.array([r0, r1, np.cross(r0, r1)])


def to_godot(R):
    """A BeamNG local-to-world matrix as the same turn of a shape whose vertices are in Godot axes."""
    return C @ np.asarray(R, float) @ C.T


def spawn_yaw(rows):
    """Yaw about +Y (0 looks along -Z) of a SpawnSphere's rotationMatrix: a car faces minus its y row (bng.rot_local_x_to)."""
    return math.atan2(rows[3], -rows[4])
