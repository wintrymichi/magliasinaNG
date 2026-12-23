"""textures_dds: the maps keep their colours and channels, the materials name the new files."""
import io
import json
import struct

import numpy as np
import pytest

pytest.importorskip("etcpak")
import textures_dds as td


def smooth(n):
    y, x = np.mgrid[0:n, 0:n] * 255 // (n - 1)
    return np.dstack([x, y, 255 - x, np.full_like(x, 255)]).astype(np.uint8)


def test_header_mipmaps_and_channels():
    a = smooth(64)
    b = td.dds(a, "bc7s")
    assert struct.unpack("<II", b[12:20]) == (64, 64) and struct.unpack("<I", b[28:32])[0] == 7
    assert b[84:88] == b"DX10" and struct.unpack("<I", b[128:132])[0] == 99
    assert len(b) == 148 + sum(max(1, k // 4) ** 2 * 16 for k in (64, 32, 16, 8, 4, 2, 1))
    from PIL import Image  # not etcpak.decompress_bc7: it crashed Python (0.9.15)
    got = np.asarray(Image.open(io.BytesIO(b)).convert("RGBA")).astype(int)
    assert np.abs(got - a).mean() < 4


def test_level(tmp_path):
    from PIL import Image
    d = tmp_path / "art" / "shapes" / "h"
    d.mkdir(parents=True)
    Image.fromarray(smooth(512)).save(d / "t_a.png")
    Image.fromarray(smooth(512)[..., 0]).save(d / "t_a_o.data.png")
    Image.fromarray(smooth(64)).save(d / "t_small.png")
    L = "/levels/x/art/shapes/h/"
    (d / "h.materials.json").write_text(json.dumps({"m": {"Stages": [
        {"baseColorMap": L + "t_a.png", "opacityMap": L + "t_a_o.data.png"}, {"baseColorMap": L + "t_small.png"},
        {"baseColorMap": "/levels/italy/art/t.png"}]}}))
    n = td.convert_level(str(tmp_path), "x", workers=1, log=lambda *a: None)
    st = json.loads((d / "h.materials.json").read_text())["m"]["Stages"]
    assert n["textures"] == 2
    assert st[0] == {"baseColorMap": L + "t_a.dds", "opacityMap": L + "t_a_o.data.dds"}
    assert st[1]["baseColorMap"].endswith("t_small.png") and st[2]["baseColorMap"].endswith("t.png")
    assert sorted(p.name for p in d.iterdir()) == ["h.materials.json", "t_a.dds", "t_a_o.data.dds", "t_small.png"]


def test_keep_materials(tmp_path):
    d = tmp_path / "art" / "shapes" / "h"
    d.mkdir(parents=True)
    for n, size in (("big", 5000), ("big_o", 3000), ("other", 4000), ("small", 10)):
        (d / f"t_{n}.dds").write_bytes(b"x" * size)
    L = "/levels/x/art/shapes/h/t_"
    mat = lambda *t: {"Stages": [{f"m{k}": f"{L}{v}.dds" for k, v in enumerate(t)}, {}]}  # noqa: E731
    (d / "h.materials.json").write_text(json.dumps({"a": mat("big", "big_o"), "b": mat("big"), "c": mat("other"),
                                                    "d": mat("small")}))
    assert td.keep_materials(str(tmp_path), "x", min_bytes=1000) == (["a", "c"], 12000)
    assert td.keep_materials(str(tmp_path), "x", min_bytes=1000, max_bytes=9000) == (["a"], 8000)


def test_sign_atlas_as_colour_and_emissive(tmp_path):
    """One file as baseColorMap and emissiveMap (the shop signs) is converted too, unless emissive is False; the signs
    are listed to be loaded ahead, not kept."""
    from PIL import Image
    d = tmp_path / "art" / "shapes" / "s"
    d.mkdir(parents=True)
    p = "/levels/x/art/shapes/s/t_sign.color.png"
    f = d / "s.materials.json"

    def put():
        Image.fromarray(smooth(512)).convert("RGB").save(d / "t_sign.color.png")
        f.write_text(json.dumps({"mp_shop_sign0__1": {"Stages": [{"baseColorMap": p, "emissiveMap": p}]},
                                 "house": {"Stages": [{"baseColorMap": p}]}}))
    put()
    assert td.convert_level(str(tmp_path), "x", workers=1, log=lambda *a: None, emissive=False)["textures"] == 0
    assert td.convert_level(str(tmp_path), "x", workers=1, log=lambda *a: None)["textures"] == 1
    st = json.loads(f.read_text())["mp_shop_sign0__1"]["Stages"][0]
    assert st == {"baseColorMap": p[:-4] + ".dds", "emissiveMap": p[:-4] + ".dds"}
    size = (d / "t_sign.color.dds").stat().st_size
    assert td.roll_materials(str(tmp_path), "x") == {"mp_shop_sign0__1": size}
    assert td.keep_materials(str(tmp_path), "x", min_bytes=1000) == (["house"], size)
