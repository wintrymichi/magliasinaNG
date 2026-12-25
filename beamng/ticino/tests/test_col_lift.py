"""Collision cells higher than 655 m (TCC2): the Gotthard road tunnel lies up to 1.1 km under roads of the pass and lost its
floor in those cells (2026-12-24)."""
import os
import shutil
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import collision  # noqa: E402


def quad(z, dz=0.0):
    return np.array([[1.0, 1, z], [60, 1, z], [60, 60, z + dz], [1, 60, z + dz]]), np.array([[0, 1, 2], [0, 2, 3]])


def test_a_tunnel_under_a_mountain_road(tmp_path):
    p, types = str(tmp_path / "c.bin"), ["default", "ASPHALT"]
    before = collision.DROPPED[0]
    # the tunnel has few triangles, the road many: the median is up there
    parts = {"ASPHALT": [quad(1148.0)] + [quad(2210.0 + i, 40.0) for i in range(30)], "default": [quad(1600.0, 200.0)]}
    collision.write_cell(p, 0.0, 0.0, parts, types)
    assert collision.DROPPED[0] == before
    data = open(p, "rb").read()
    assert data[:4] == b"TCC2"
    got = [(types[g], round(P[:, 2].min(), 1), round(P[:, 2].max(), 1)) for g, P, _ in collision.read_cell(data, 0.0, 0.0)]
    assert ("ASPHALT", 1148.0, 1148.0) in got and ("default", 1600.0, 1800.0) in got and max(h for _, _, h in got) == 2279.0
    lua = [shutil.which("luajit")] if shutil.which("luajit") else [sys.executable, os.path.join(HERE, "luajit.py")]
    r = subprocess.run(lua + [os.path.join(HERE, "col_lift.lua"), p], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    rows = [x.split() for x in r.stdout.splitlines()]
    assert sorted((m.replace("tc_col_", "").lower(), round(float(a), 1), round(float(b), 1)) for a, b, m in rows) == \
        sorted((n.lower(), a, b) for n, a, b in got)


def test_a_low_cell_stays_as_it_was(tmp_path):
    p = str(tmp_path / "c.bin")
    collision.write_cell(p, 0.0, 0.0, {"default": [quad(300.0)]}, ["default"])
    assert open(p, "rb").read()[:4] == b"TCC1"


def test_long_triangles_are_cut():
    P = np.array([[0.0, 0, 500], [900, 30, 520], [900, 38, 520], [0, 8, 500]])
    T = np.array([[0, 1, 2], [0, 2, 3]])
    Q, U = collision.short(P, T)
    n = lambda P, T: np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
    assert np.isclose(np.linalg.norm(n(P, T), axis=1).sum(), np.linalg.norm(n(Q, U), axis=1).sum())
    assert (n(Q, U)[:, 2] > 0).all() and np.linalg.norm(Q[U] - Q[U].mean(1)[:, None], axis=2).max() < 64
