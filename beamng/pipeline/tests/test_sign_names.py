"""sign_names.shops: a shape without a face stays Collada and only its list of materials follows."""
import json

import pytest

import bng
import sign_names


def _level(tmp_path, body):
    d = tmp_path / "levels/z" / sign_names.sf.D
    d.mkdir(parents=True)
    (d / "shop.materials.json").write_text(json.dumps({"mp_shop_sign0__11111111": {"name": "mp_shop_sign0__11111111"}}))
    (d / "shop_awning_a.dae").write_text(f'<material id="m" name="mp_shop_sign0__11111111"/>{body}')
    return bng.LevelFiles(str(tmp_path))


def _run(tmp_path, monkeypatch, body, runs=()):
    from PIL import Image
    zi = _level(tmp_path, body)
    f = next(n for n in zi.namelist() if n.endswith(".dae"))
    import numpy as np
    uv = np.array([[[0.1, 0.1], [0.9, 0.1], [0.9, 0.9]]])
    c = f.replace("awning_a.dae", "b.cdae")
    monkeypatch.setattr(sign_names.Faces, "triangles", lambda self: iter(
        [(c, 0, 0, "mp_shop_sign0__11111111", uv)] + [(f, 0, 0, "mp_shop_sign0__11111111", uv) for _ in runs]))
    monkeypatch.setattr(sign_names, "_picture", lambda zi, lv, m: "p.png")
    monkeypatch.setattr(zi, "read", lambda n, r=zi.read: _png() if n == "p.png" else r(n))
    monkeypatch.setattr(sign_names, "_material", lambda m, n, p: {"name": n})
    known = type("K", (), {"new": lambda s, cut, kind=None: Image.new("RGB", cut.size, (9, 9, 9)), "colour": lambda s, c: c})()
    rep = {k: 0 for k in ("signs", "prints", "patches", "pages_before", "pages_after", "pixels_before", "pixels_after")}
    out = {}
    sign_names.shops(zi, "levels/z", known, out, rep)
    return f, out


def _png():
    import io
    from PIL import Image
    b = io.BytesIO()
    Image.new("RGB", (256, 256), (200, 10, 10)).save(b, "PNG")
    return b.getvalue()


def test_a_shape_without_faces_names_the_new_page(tmp_path, monkeypatch):
    """ti_1_m2, round of 1.1.2027: two shop shapes had no triangle left, compile_shapes leaves those alone."""
    f, out = _run(tmp_path, monkeypatch, "")
    assert b"11111111" not in out[f] and b"mp_shop_sign0__" in out[f]


def test_a_shape_with_faces_must_be_compiled(tmp_path, monkeypatch):
    with pytest.raises(ValueError, match="not compiled"):
        _run(tmp_path, monkeypatch, "<triangles/>", runs=(1,))
