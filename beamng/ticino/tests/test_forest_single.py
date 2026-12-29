"""Trees that stand alone, kept beyond the real woods: fartrees.mark_single and forest.SINGLE (forest_single.lua).

    python -m pytest tests/test_forest_single.py          (needs luajit, or pip install lupa)
"""
import copy
import os
import shutil
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..")]
import fartrees  # noqa: E402


def test_the_outer_rings_show_the_lone_trees():
    lua = [shutil.which("luajit")] if shutil.which("luajit") else [sys.executable, os.path.join(HERE, "luajit.py")]
    r = subprocess.run(lua + [os.path.join(HERE, "forest_single.lua")], capture_output=True, text=True, check=False)
    assert r.returncode == 0 and "forest single ok" in r.stdout, r.stdout + r.stderr


def test_a_wood_and_an_avenue():
    names = ["far_tree_oak_large_b", "tree_oak_large_b", "edge_tuft_a"]
    rng = np.random.default_rng(1)
    wood = [[0, round(float(x), 2), round(float(y), 2), 0.0, 10.0, 1.0] for x, y in rng.uniform([200, 0], [460, 384], (2500, 2))]
    alone = [[1, 60.0, 30.0 * i, 0.0, 350.0, 1.0] for i in range(1, 12)]
    small = [[1, 100.0, 100.0, 0.0, 5.0, 0.2], [2, 60.0, 60.0, 0.0, 5.0, 1.0]]
    tiles = {(0, 0): [r for r in wood if r[1] < 384] + alone + small, (1, 0): [r for r in wood if r[1] >= 384]}
    before = copy.deepcopy(tiles)
    fartrees.mark_single(tiles, names, (0.0, 0.0), 384.0)
    once = copy.deepcopy(tiles)
    fartrees.mark_single(tiles, names, (0.0, 0.0), 384.0)
    assert tiles == once                                                        # a second time: nothing more
    for k, rows in tiles.items():
        for a, b in zip(before[k], rows):
            assert a[:4] == b[:4] and a[5] == b[5] and round((b[4] - a[4]) % 360, 1) == 0
    marked = [r for r in tiles[(0, 0)] if r[4] >= 1000]
    assert all(r in marked for r in tiles[(0, 0)] if r[0] == 1 and r[5] == 1.0) and all(r[0] == 0 or r[5] == 1.0 for r in marked)
    inner = [r for v in tiles.values() for r in v if r[0] == 0 and 224 < r[1] < 430 and 24 < r[2] < 360]
    assert len(inner) > 1000 and not any(r[4] >= 1000 for r in inner)           # across the tiles' border too
