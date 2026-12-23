"""The steps that share their work between processes or threads give what one process gives (tilepool.py, package.py)."""
import importlib.util
import os
import re
import zipfile

import numpy as np
import pytest

import bng
import clearance
import package
import tilepool

TICINO = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "ticino")
_spec = importlib.util.spec_from_file_location("zone_order", os.path.join(TICINO, "zone_order.py"))
zone_order = importlib.util.module_from_spec(_spec)           # beamng/ticino has a package.py of its own: not on sys.path
_spec.loader.exec_module(zone_order)

needs_fork = pytest.mark.skipif(not hasattr(os, "fork"), reason="forked workers")


@pytest.mark.parametrize("d", [1, 3, 4, 6])
def test_fmt_is_the_text_of_the_regular_expressions(d):
    rng = np.random.default_rng(3)
    a = np.concatenate([rng.uniform(-3000, 3000, 5000), np.round(rng.uniform(-9, 9, 5000), 2), np.arange(-1000., 1001, 10),
                        [0.0, -0.0, -0.0001, 0.0005, 0.0015, 2.5, 100.0, 1e-9, 1e7, np.nan]])
    old = " ".join(f"{v:.{d}f}" for v in a)
    old = re.sub(r"\.(?= |$)", "", re.sub(r"(\.\d*?)0+\b", r"\1", old))
    assert bng.fmt(a, d) == old
    assert bng.fmt(np.zeros((0, 3)), d) == ""


@needs_fork
def test_pmap_keeps_the_order_and_survives_a_dead_worker(tmp_path):
    flag = tmp_path / "died"

    def fn(i):
        if i == 7 and not flag.exists():
            flag.write_text("")
            os._exit(1)
        return i * i
    assert list(tilepool.pmap(fn, range(40), 4, chunksize=3)) == [i * i for i in range(40)]
    assert flag.exists()


def test_one_worker_unless_told(monkeypatch):
    monkeypatch.delenv("TILE_WORKERS", raising=False)
    assert tilepool.workers() == 1


@needs_fork
def test_clear_network(monkeypatch):
    import shapely
    rng = np.random.default_rng(5)
    roads = [shapely.LineString(rng.uniform(-900, 900, (4, 2))).buffer(3.0) for _ in range(12)]
    paths = [shapely.LineString(rng.uniform(-900, 900, (3, 2))).buffer(1.0) for _ in range(12)]
    kinds = ("tree", "bush", "hedge")
    entries = [{"x": x, "y": y, "kind": kinds[k], "r": 0.6, "L": 1.5, "theta": t, "h": h}
               for x, y, k, t, h in zip(rng.uniform(-900, 900, 4000), rng.uniform(-900, 900, 4000),
                                        rng.integers(0, 3, 4000), rng.uniform(0, 3, 4000), rng.uniform(3, 9, 4000))]
    got = []
    for n in ("1", "4"):
        monkeypatch.setenv("TILE_WORKERS", n)
        got.append(clearance.clear_network(entries, clearance.Drivable(roads, paths)))
    assert got[0] == got[1]
    assert any(g is None for g in got[0]) and any(g and g != (e["x"], e["y"]) for g, e in zip(got[0], entries))


def test_the_zip_is_the_same_byte_for_byte(tmp_path):
    rng = np.random.default_rng(1)
    items = []
    for k in range(30):
        f = tmp_path / f"f{k}.{'png' if k % 5 == 0 else 'dae'}"
        f.write_bytes(bytes(rng.integers(0, 9, int(rng.integers(0, 200000)), np.uint8)))
        items.append((str(f), "levels/x/" + f.name, zipfile.ZIP_STORED if k % 5 == 0 else zipfile.ZIP_DEFLATED))
    # numbers as in a real shape: noise packs the same at every level of the deflate
    f = tmp_path / "numbers.dae"
    f.write_text(" ".join(f"{x:.3f}" for x in np.cumsum(rng.normal(0, 0.5, 200000))))
    items.append((str(f), "levels/x/numbers.dae", zipfile.ZIP_DEFLATED))
    when = (2026, 12, 23, 8, 0, 0)
    out = []
    for n in (1, 4):
        p = tmp_path / f"{n}.zip"
        with zipfile.ZipFile(p, "w", zipfile.ZIP_DEFLATED, compresslevel=package.LEVEL) as z:
            for src, arc, ctype, ready in package.deflated(items, n):
                package.add(z, src, arc, ctype, when, ready)
        out.append(p.read_bytes())
    assert out[0] == out[1]
    assert zipfile.ZipFile(tmp_path / "4.zip").testzip() is None


def test_the_biggest_zones_start_first():
    sizes = [("ti_1_0.zip", 1900), ("ti_1_0_part2.zip", 800), ("ti_0_0.zip", 2000), ("ti_m1_0.zip", 500), ("ti_1_0_logs_1.zip", 9)]
    assert zone_order.order(["ti_m1_0", "ti_0_0", "ti_1_0", "ti_m3_12"], sizes) == ["ti_m3_12", "ti_1_0", "ti_0_0", "ti_m1_0"]


def test_keep_leaves_a_file_without_reading_it(tmp_path, monkeypatch):
    lev = tmp_path / "levels" / "x"
    lev.mkdir(parents=True)
    for n in ("a.txt", "b.txt", "c.txt"):
        (lev / n).write_text(n)
    zi = bng.LevelFiles(str(tmp_path))
    monkeypatch.setattr(zi, "read", lambda *a: pytest.fail("a kept file was read"))
    with bng.LevelWriter(zi) as zo:
        for i in zi.infolist():
            if i.filename.endswith("a.txt"):
                zo.keep(i)
            elif i.filename.endswith("b.txt"):
                zo.writestr(i, "longer than before")
    assert sorted(p.name for p in lev.iterdir()) == ["a.txt", "b.txt"]          # c.txt neither kept nor written: gone
    assert (lev / "a.txt").read_text() == "a.txt" and (lev / "b.txt").read_text() == "longer than before"


@needs_fork
def test_wall_faces_in_other_faces_with_workers(monkeypatch):
    import walls
    rng = np.random.default_rng(5)
    base = rng.uniform(0, 12, (260, 2))
    T = []
    for x, y in base:                                   # upright faces along x, many of them in the plane of another
        y = np.round(y)
        w, h = rng.uniform(0.5, 4, 2)
        T += [[[x, y, 0], [x + w, y, 0], [x + w, y, h]], [[x, y, 0], [x + w, y, h], [x, y, h]]]
    T = np.array(T, float)
    N = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    N /= np.linalg.norm(N, axis=1)[:, None]
    res = {}
    for n in ("1", "3"):
        monkeypatch.setenv("TILE_WORKERS", n)
        fs = walls.FaceSet(T, N)
        res[n] = (walls.covered(T, N, fs), walls.covered(T, N, fs, before=np.arange(len(T))), fs.alive.copy())
    assert all(np.array_equal(a, b) for a, b in zip(res["1"], res["3"]))
    assert 0 < res["1"][1].sum() < len(T)


def test_gaussian_filter_as_scipy(monkeypatch):
    """The threaded filter gives scipy's result to the last bit, into a new array and in place."""
    from scipy import ndimage as ndi
    monkeypatch.setenv("TILE_WORKERS", "4")
    a = np.random.default_rng(3).standard_normal((230, 170)).astype(np.float32)
    for mode, s, t in (("reflect", 6.0, 3.0), ("wrap", 1.3, 4.0), ("nearest", 2.0, 4.0)):
        want = ndi.gaussian_filter(a, s, mode=mode, truncate=t)
        assert np.array_equal(tilepool.gaussian_filter(a, s, mode=mode, truncate=t), want)
        b = a.copy()
        assert tilepool.gaussian_filter(b, s, output=b, mode=mode, truncate=t) is b and np.array_equal(b, want)
