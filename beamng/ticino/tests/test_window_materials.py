"""The base must hold every picture its terrain materials name: the banks' detail pictures were left out (2026-12-26)."""
import json
import os
import sys
import types

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import region  # noqa: E402


def test_the_detail_pictures_of_the_level_are_copied(tmp_path):
    src, pre = tmp_path / "ti_x", "/levels/ti_x/"
    (src / "art/terrains").mkdir(parents=True)
    for n in ("t_base_b", "t_grey_h", "t_bank_b", "t_bank_nm"):
        Image.fromarray(np.full((8, 8, 3), 90, np.uint8)).save(src / f"art/terrains/{n}.png")
    t = pre + "art/terrains/"
    mats = {"Bank": {"class": "TerrainMaterial", "internalName": "Bank", "baseColorBaseTex": t + "t_base_b.png",
                     "heightBaseTex": t + "t_grey_h.png", "baseColorDetailTex": t + "t_bank_b.png",
                     "normalDetailTex": t + "t_bank_nm.png", "aoDetailTex": t + "t_grey_h.png",
                     "baseColorMacroTex": "/assets/materials/terrain/rock/t_macro_b.png", "baseColorDetailTexSize": 3.0}}
    s = types.SimpleNamespace(prefix=pre, path=lambda p: str(src / p[len(pre):]))
    grid = types.SimpleNamespace(W=1536, SPP=6, sq=1, cfg={})
    out = tmp_path / "levels" / region.LEVEL
    wm = region.window_materials(grid, mats, {"Bank": s}, set(), str(out / "art/terrains/w"), px=8)
    own = [v for v in wm["Bank"].values() if str(v).startswith(f"/levels/{region.LEVEL}/")]
    assert len(own) == 5
    assert all((tmp_path / v[1:]).exists() for v in own), json.dumps(own)
