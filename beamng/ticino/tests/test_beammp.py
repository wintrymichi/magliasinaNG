"""The Ticino in a BeamMP session: the mod's side and the server plugin, outside the game (stubs of the game and BeamMP)."""
import json
import os
import sys
import zipfile

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "helper"))


def run(engine, name):
    pytest.importorskip("lupa")
    rt = __import__("lupa." + engine, fromlist=["x"]).LuaRuntime()
    g = rt.globals()

    def plain(v):
        if not hasattr(v, "items"):
            return v
        d = dict(v.items())
        return [plain(d[k]) for k in sorted(d)] if d and all(isinstance(k, int) for k in d) else {k: plain(x) for k, x in d.items()}
    g.jsonDecode = lambda s: rt.table_from(json.loads(s), recursive=True)
    g.jsonEncode = lambda t: json.dumps(plain(t))
    cwd = os.getcwd()
    os.chdir(ROOT)
    try:
        rt.execute(open(os.path.join(HERE, name)).read())
    finally:
        os.chdir(cwd)


def test_client():
    run("luajit21", "mp_test.lua")


def test_server_plugin():
    run("lua53", "mp_plugin_test.lua")


def test_beammps_copy_of_the_base_is_left_alone(tmp_path):
    """mods/multiplayer is deleted when the player leaves the server: the helper must not hold a zip open there."""
    import ticino_helper as th
    for d in ("mods/multiplayer", "mods"):
        (tmp_path / d).mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(tmp_path / d / "ticino_base_1.zip", "w") as z:
            z.writestr("levels/ticino/stream.json", "{}")
    files = th.LevelFiles(str(tmp_path))
    assert [os.path.basename(os.path.dirname(p)) for p in files.zips] == ["mods"]
    for z in files.zips.values():
        z.close()
    os.remove(tmp_path / "mods" / "ticino_base_1.zip")
    assert len(th.LevelFiles(str(tmp_path)).zips) == 1           # nothing else there: better than no map
