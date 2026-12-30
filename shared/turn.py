"""Rotations. An edit holds the true local-to-world quaternion [x, y, z, w] in BeamNG's axes (z up, x east, y north).
The level holds the conjugate in tiles/o_*.json, and yaw plus two lean angles in degrees in tiles/t_*.trees.json."""
import math

import numpy as np

SINGLE_YAW = 1080.0         # fartrees.mark_single: a yaw from 1000 up marks a tree that stands alone
UPRIGHT = math.cos(math.radians(0.3))        # region.TILT_MIN


def norm(q):
    n = math.sqrt(sum(v * v for v in q))
    if n < 1e-9:
        raise ValueError("a quaternion of length 0")
    s = -1.0 if q[3] < 0 else 1.0
    return [s * v / n for v in q]


def conj(q):
    return [-q[0], -q[1], -q[2], q[3]]


def rotate(q, v):
    x, y, z, w = q
    u = np.array([x, y, z])
    v = np.asarray(v, float)
    t = 2 * np.cross(u, v)
    return (v + w * t + np.cross(u, t)).tolist()


def mul(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return [aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz]


def angle(a, b):
    """Degrees between two rotations."""
    d = mul(conj(norm(a)), norm(b))
    return math.degrees(2 * math.atan2(math.sqrt(d[0] ** 2 + d[1] ** 2 + d[2] ** 2), abs(d[3])))


def is_single(row):
    return row[4] >= 1000


def row_yaw(row):
    return round((row[4] - SINGLE_YAW if row[4] >= 1000 else row[4]) % 360.0, 1) % 360.0


def row_quat(row):
    """The true quaternion of a forest row: Torque's matrix of the angles (a, b, c = -yaw), as region.forest_turn reads it
    (the item's axes are its columns)."""
    a, b = (row[6], row[7]) if len(row) > 7 else (0.0, 0.0)
    return norm(mat_quat(_euler(math.radians(a), math.radians(b), -math.radians(row[4]))))


def _euler(a, b, c):
    sx, cx, sy, cy, sz, cz = math.sin(a), math.cos(a), math.sin(b), math.cos(b), math.sin(c), math.cos(c)
    return np.array([[cy * cz - sy * sz * sx, cy * sz + sy * cz * sx, -cx * sy],
                     [-cx * sz, cx * cz, sx],
                     [sy * cz + cy * sz * sx, sy * sz - cy * cz * sx, cx * cy]])


def quat_mat(q):
    return np.array([rotate(q, e) for e in np.eye(3)]).T


def mat_quat(m):
    t = np.trace(m)
    if t > 0:
        s = math.sqrt(t + 1) * 2
        return [(m[2, 1] - m[1, 2]) / s, (m[0, 2] - m[2, 0]) / s, (m[1, 0] - m[0, 1]) / s, s / 4]
    i = int(np.argmax(np.diag(m)))
    j, k = (i + 1) % 3, (i + 2) % 3
    s = math.sqrt(max(0.0, 1 + m[i, i] - m[j, j] - m[k, k])) * 2
    q = [0.0] * 4
    q[i], q[j], q[k], q[3] = s / 4, (m[j, i] + m[i, j]) / s, (m[k, i] + m[i, k]) / s, (m[k, j] - m[j, k]) / s
    return q


def quat_row(q):
    """(yaw, lean x, lean y) in degrees of a true quaternion (the inverse of row_quat)."""
    return axes_row(quat_mat(norm(q)).T.ravel().tolist())


def axes_row(r):
    """The same of a level's rotationMatrix, whose rows are the item's axes in the world (region.forest_turn)."""
    if r[8] >= UPRIGHT:
        return math.degrees(math.atan2(r[1], r[0])), 0.0, 0.0
    a = math.asin(max(-1.0, min(1.0, r[7])))
    if abs(r[7]) > 0.99999:
        b, c = 0.0, math.atan2(r[3], r[0])
    else:
        b, c = math.atan2(-r[6], r[8]), math.atan2(-r[1], r[4])
    return -math.degrees(c), math.degrees(a), math.degrees(b)
