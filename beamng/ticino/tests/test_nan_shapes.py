"""region_slice.drop_nan_shapes: a shape with NaN heights leaves the tiles and the slice, the others stay."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import region_slice


def test_nan_shape_left_out(tmp_path):
    d = tmp_path / "z" / "ti_0_0"
    d.mkdir(parents=True)
    (d / "bad.dae").write_text('<float_array id="g-pa" count="3">-1.5 2 nan</float_array>')
    (d / "good.dae").write_text('<geometry id="nanna inferno"/><float_array id="g-pa" count="3">-1.5 2 3</float_array>')
    pre = f"/levels/{region_slice.LEVEL}/z/ti_0_0/"
    other = {"shapeName": f"/levels/{region_slice.LEVEL}/art/tree.dae"}
    tiles = {(0, 0): [{"shapeName": pre + "bad.dae"}, {"shapeName": pre + "good.dae"}, other, {"class": "SFXEmitter"}]}
    assert region_slice.drop_nan_shapes(tiles, str(tmp_path)) == [pre + "bad.dae"]
    assert tiles[(0, 0)] == [{"shapeName": pre + "good.dae"}, other, {"class": "SFXEmitter"}]
    assert not (d / "bad.dae").exists() and (d / "good.dae").exists()
