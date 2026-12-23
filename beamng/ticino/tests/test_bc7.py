"""bc7.lua: the window's base colour map as the game's own cooked DDS (BC7 sRGB, all mipmaps), decoded with PIL."""
import io
import os
import struct
import time

import numpy as np
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))


def encode(img):
    from lupa import luajit21
    lua = luajit21.LuaRuntime(encoding=None)
    lua.execute(b"package.path = '" + os.path.join(os.path.dirname(HERE), "mod/lua/ge/extensions/?.lua").encode() + b";' .. package.path")
    rows = lua.table_from([r.tobytes() for r in img])
    f = lua.eval(b"function(rows, n) local m, k = require('ticino/bc7'), 0; "
                 b"local p = m.parts(rows, n, function() k = k + 1 end); return table.concat(p), k end")
    t = time.time()
    data, yields = f(rows, img.shape[0])
    return data, yields, time.time() - t


def psnr(a, b):
    return 10 * np.log10(255 ** 2 / max(((a.astype(float) - b.astype(float)) ** 2).mean(), 1e-9))


@pytest.mark.parametrize("kind", ["ground", "flat", "edges"])
def test_bc7_dds(kind):
    pytest.importorskip("lupa")
    from PIL import Image
    n = 256
    y, x = np.mgrid[0:n, 0:n]
    rng = np.random.default_rng(1)
    if kind == "flat":
        img = np.full((n, n, 3), (91, 104, 60), "u1")
    elif kind == "ground":                    # smooth ground colours with a little noise
        img = np.stack([90 + 30 * np.sin(x / 19), 100 + 20 * np.cos(y / 23), 60 + 15 * np.sin((x + y) / 31)], -1)
        img = np.clip(img + rng.normal(0, 4, (n, n, 1)), 0, 255).astype("u1")
    else:                                     # asphalt against meadow, top and bottom different
        img = np.where(((x // 7 + y // 11) % 2 == 0)[..., None], (105, 105, 108), (70, 95, 40)).astype("u1")
        img[:n // 2] //= 2
    data, yields, s = encode(img)
    assert len(data) == 87556                 # the size of the game's own files
    assert data[:4] == b"DDS " and data[84:88] == b"DX10"
    assert struct.unpack("<5I", data[128:148]) == (99, 3, 0, 1, 0) and struct.unpack("<I", data[28:32]) == (9,)
    im = np.asarray(Image.open(io.BytesIO(data)).convert("RGBA"))
    assert (im[..., 3] == 255).all()
    assert psnr(im[..., :3], img) > (45 if kind == "flat" else 38), psnr(im[..., :3], img)
    # the second mipmap: read as a file of its own
    half = data[:12] + struct.pack("<2I", n // 2, n // 2) + data[20:28] + struct.pack("<I", 1) + data[32:148] + data[148 + n * n:]
    im2 = np.asarray(Image.open(io.BytesIO(half)).convert("RGB"))
    assert psnr(im2, img.reshape(n // 2, 2, n // 2, 2, 3).mean((1, 3))) > 36
    print(kind, "%.0f ms, %d yields" % (s * 1000, yields), psnr(im[..., :3], img))
