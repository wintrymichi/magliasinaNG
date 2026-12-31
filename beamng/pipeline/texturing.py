"""The walls of a building grouped into its flat facades (buildings_mesh.py, facades.py, landmarks.py, street_facades.py)."""
import math
import numpy as np


def facade_groups(tris, ang_tol=6.0, off_tol=0.35):
    """Group wall triangles (n,3,3) of one building into planar facades.
    Returns list of (indices, unit normal (outward), plane offset)."""
    n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    area = 0.5 * np.linalg.norm(n, axis=1)
    nrm = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    nh = nrm.copy(); nh[:, 2] = 0
    nh /= np.maximum(np.linalg.norm(nh, axis=1, keepdims=True), 1e-12)
    groups = []
    used = np.zeros(len(tris), bool)
    order = np.argsort(-area)
    ctr = tris.mean(1)
    for i in order:
        if used[i] or area[i] < 1e-4:
            continue
        d0 = (ctr[i] * nh[i]).sum()
        same = (~used) & ((nh @ nh[i]) > math.cos(math.radians(ang_tol))) & (np.abs((ctr * nh[i]).sum(1) - d0) < off_tol)
        idx = np.where(same)[0]
        used[idx] = True
        groups.append((idx, nh[i], d0))
    return groups
