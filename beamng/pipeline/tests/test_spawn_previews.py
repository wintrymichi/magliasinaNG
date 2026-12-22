"""Every spawn point gets a picture that exists in the level folder, and a readable name."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("MAGLIASO_ROOT", HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import spawn_previews as sp  # noqa: E402


def test_spawn_previews(tmp_path, monkeypatch):
    monkeypatch.setattr(sp, "PICTURES", str(tmp_path / "pics"))
    lv = tmp_path / "levels" / sp.LEVEL_NAME
    os.makedirs(tmp_path / "pics"), os.makedirs(lv / "main")
    (tmp_path / "pics" / "spawn_molinazzo_di_monteggio.jpg").write_bytes(b"jpg")
    pts = [{"objectname": n, "translationId": n} for n in ("spawn_mid", "spawn_molinazzo_di_monteggio", "spawn_pura_paese")]
    (lv / "info.json").write_text(json.dumps({"previews": ["x.jpg"], "size": [1, 1], "spawnPoints": pts}))
    st = sp.spawn_previews_step(str(tmp_path))
    d = json.loads((lv / "info.json").read_text())
    assert [(s["translationId"], s["preview"]) for s in d["spawnPoints"]] == [
        (sp.NAMES["spawn_mid"], "x.jpg"), ("Molinazzo di Monteggio", "spawn_molinazzo_di_monteggio.jpg"), ("Pura", "x.jpg")]
    assert (lv / "spawn_molinazzo_di_monteggio.jpg").read_bytes() == b"jpg" and d["size"] == [1, 1]
    assert st["pictures"] == 1 and len(st["without"]) == 2
    sp.spawn_previews_step(str(tmp_path))
    assert json.loads((lv / "info.json").read_text()) == d
