"""Tests of beammp_update.py, no network: fake GitHub releases (file:// downloads) and a fake BeamMP server."""

import hashlib
import importlib.util
import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import threading
import time

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(os.path.dirname(HERE), "beammp_update.py")
FAKE = os.path.join(HERE, "fake_beammp.py")
spec = importlib.util.spec_from_file_location("beammp_update", SCRIPT)
bu = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bu)

AUTH_LINE = b'AuthKey = "0000-secret-key-do-not-print"\n'
OTHER_MODS = ["G_Class_modland.zip", "MODOutlawRiderREDOoioioioo.zip", "BMW_M4_modland.zip", "outlaw.zip"]


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def asset(name, path, digest=None):
    data = open(path, "rb").read()
    return {"name": name, "size": len(data), "digest": digest or "sha256:" + sha(data),
            "browser_download_url": "file://" + path}


def releases(src, map_names, tag="v3.4", digest=None):
    rel_assets = [asset(n, os.path.join(src, n), digest) for n in map_names]
    return [
        {"tag_name": "nightly", "prerelease": True, "draft": False, "published_at": "2026-12-21T00:00:00Z",
         "assets": rel_assets},
        {"tag_name": "launcher-1.6.0", "prerelease": False, "draft": False,
         "published_at": "2026-12-20T00:00:00Z", "assets": [{"name": "MagliasinaLauncher.exe", "size": 1,
                                                              "browser_download_url": "x"}]},
        {"tag_name": tag, "prerelease": False, "draft": False, "published_at": "2026-12-01T00:00:00Z",
         "assets": rel_assets},
        {"tag_name": "v3.1.1", "prerelease": False, "draft": False, "published_at": "2026-10-01T00:00:00Z",
         "assets": [{"name": "magliaso_pura_v3.1.1.zip", "size": 3, "digest": None,
                     "browser_download_url": "x"}]},
    ]


def fake_binary(path, version):
    with open(path, "w") as f:
        f.write("#!/bin/sh\necho 'BeamMP-Server v%s'\n" % version)
    os.chmod(path, 0o755)


@pytest.fixture
def env(tmp_path, monkeypatch):
    """A server folder with the v3.1.1 map and four other mods, a running fake server, a config."""
    sd = tmp_path / "server"
    client = sd / "Resources" / "Client"
    client.mkdir(parents=True)
    (sd / "Resources" / "Server").mkdir()
    (client / "magliaso_pura_v3.1.1.zip").write_bytes(b"old map")
    for m in OTHER_MODS:
        (client / m).write_bytes(b"mod " + m.encode())
    port = free_port()
    (sd / "ServerConfig.toml").write_bytes(
        b"[General]\n" + AUTH_LINE + b"InformationPacket = true\nMap = \"/levels/magliaso_pura/info.json\"\n"
        b"Port = %d\nResourceFolder = \"Resources\"\n\n[Misc]\nImScaredOfUpdates = false\n" % port)
    (sd / "players.txt").write_text("0")
    fake_binary(str(sd / "BeamMP-Server"), "3.9.3")
    src = tmp_path / "release"
    src.mkdir()
    (src / "magliaso_pura_v3.4.zip").write_bytes(b"new map " * 100)
    (src / "magliaso_pura_v3.4_skin.zip").write_bytes(b"new skin " * 100)
    state = tmp_path / "state"
    state.mkdir()
    start = "%s %s %s %d" % (sys.executable, FAKE, sd, port)
    cfg = bu.deep_merge(bu.DEFAULTS, {
        "server_dir": str(sd), "state_dir": str(state), "update_beammp": False, "self_update": False,
        "verify_timeout_s": 8, "verify_extra_s_new_map": 0, "free_space_margin_gb": 0,
        "restart": {"method": "command", "start_cmd": start, "stop_cmd": "kill $(cat fake.pid)",
                    "stop_timeout_s": 10}})
    rels = releases(str(src), ["magliaso_pura_v3.4.zip", "magliaso_pura_v3.4_skin.zip"])
    calls = {"releases": rels, "beammp": None}

    def fetch_json(url):
        if bu.BEAMMP_REPO in url:
            return calls["beammp"]
        return calls["releases"]

    monkeypatch.setattr(bu, "fetch_json", fetch_json)
    srv = bu.Server(cfg, str(state))
    srv.start()
    assert srv.wait_up(10)
    e = {"sd": sd, "client": client, "state": state, "src": src, "cfg": cfg, "calls": calls, "port": port,
         "srv": srv}
    yield e
    try:
        pid = int((sd / "fake.pid").read_text())
        os.kill(pid, 15)
    except (OSError, ValueError):
        pass


def updater(e, **kw):
    return bu.Updater(e["cfg"], SCRIPT, **kw)


def client_files(e):
    return sorted(os.listdir(e["client"]))


# ------------------------------------------------------------------------------------------ pure helpers

def test_pick_map_release_stable_and_nightly(tmp_path):
    src = tmp_path
    (src / "magliaso_pura_v3.4.zip").write_bytes(b"x")
    rels = releases(str(src), ["magliaso_pura_v3.4.zip"])
    t = bu.pick_map_release(rels, "stable")
    assert t["tag"] == "v3.4" and [a["name"] for a in t["assets"]] == ["magliaso_pura_v3.4.zip"]
    assert t["assets"][0]["sha256"] == sha(b"x")
    assert bu.pick_map_release(rels, "nightly")["tag"] == "nightly"
    assert bu.pick_map_release([r for r in rels if r["tag_name"].startswith("l")], "stable") is None


def test_pick_beammp_asset():
    names = ["BeamMP-Server.exe", "BeamMP-Server.ubuntu.22.04.x86_64", "BeamMP-Server.ubuntu.24.04.x86_64",
             "BeamMP-Server.ubuntu.24.04.arm64", "BeamMP-Server.debian.12.x86_64", "debuginfo.ubuntu.24.04.x86_64"]
    ub = {"ID": "ubuntu", "VERSION_ID": "24.04"}
    assert bu.pick_beammp_asset(names, ub, "x86_64")[0] == "BeamMP-Server.ubuntu.24.04.x86_64"
    assert bu.pick_beammp_asset(names, ub, "aarch64")[0] == "BeamMP-Server.ubuntu.24.04.arm64"
    newer = {"ID": "ubuntu", "VERSION_ID": "25.10"}
    assert bu.pick_beammp_asset(names, newer, "x86_64")[0] == "BeamMP-Server.ubuntu.24.04.x86_64"
    assert bu.pick_beammp_asset(names, {"ID": "ubuntu", "VERSION_ID": "20.04"}, "x86_64")[0] is None
    assert bu.pick_beammp_asset(names, {"ID": "fedora", "VERSION_ID": "40"}, "x86_64")[0] is None


class InfoServer:
    def __init__(self, body):
        self.s = socket.socket()
        self.s.bind(("127.0.0.1", 0))
        self.s.listen(2)
        self.port = self.s.getsockname()[1]
        self.body = body
        threading.Thread(target=self.serve, daemon=True).start()

    def serve(self):
        while True:
            try:
                c, _ = self.s.accept()
            except OSError:
                return
            c.recv(1)
            c.sendall(struct.pack("<i", len(self.body)) + self.body)
            c.close()


@pytest.mark.parametrize("body,state,players", [
    (json.dumps({"players": "0", "version": "3.9.3"}).encode(), "ok", 0),
    (json.dumps({"players": "2", "version": "3.9.3"}).encode(), "ok", 2),
    (b"", "empty", None),
])
def test_query_info(body, state, players):
    srv = InfoServer(body)
    st, info = bu.query_info("127.0.0.1", srv.port)
    assert st == state
    assert (bu.player_count(info) if info else None) == players
    srv.s.close()


def test_query_info_down():
    assert bu.query_info("127.0.0.1", free_port(), timeout=1)[0] == "down"


def test_server_config_map_fix_keeps_authkey(tmp_path):
    p = tmp_path / "ServerConfig.toml"
    before = (b"[General]\r\n" + AUTH_LINE.replace(b"\n", b"\r\n") +
              b"Map = \"/levels/gridmap_v2/info.json\" # map\r\nPort = 30814\r\n[Misc]\r\nMap = \"x\"\r\n")
    p.write_bytes(before)
    os.chmod(p, 0o600)
    s = bu.read_server_config(str(p))
    assert "AuthKey" not in s and s["Port"] == 30814 and s["Map"] == "/levels/gridmap_v2/info.json"
    assert bu.ensure_map_setting(str(p)) is True
    after = p.read_bytes()
    assert AUTH_LINE.replace(b"\n", b"\r\n") in after
    assert after.splitlines()[1] == before.splitlines()[1]
    assert b'Map = "/levels/magliaso_pura/info.json"\r\n' in after
    assert b'[Misc]\r\nMap = "x"' in after  # other sections untouched
    assert len(after.splitlines()) == len(before.splitlines())
    assert os.stat(p).st_mode & 0o777 == 0o600
    backups = [n for n in os.listdir(tmp_path) if ".bak-" in n]
    assert len(backups) == 1 and (tmp_path / backups[0]).read_bytes() == before
    assert bu.ensure_map_setting(str(p)) is False


def test_download_rejects_bad_sha(tmp_path):
    src = tmp_path / "a.zip"
    src.write_bytes(b"payload")
    dest = tmp_path / "out.zip"
    with pytest.raises(bu.UpdateError):
        bu.download("file://" + str(src), str(dest), 7, "0" * 64)
    assert not dest.exists() and not (tmp_path / "out.zip.part").exists()
    bu.download("file://" + str(src), str(dest), 7, sha(b"payload"))
    assert dest.read_bytes() == b"payload"


# ------------------------------------------------------------------------------------- apply and rollback

def test_apply_map_with_zero_players(env):
    up = updater(env)
    assert up.run() == 0
    files = client_files(env)
    assert "magliaso_pura_v3.4.zip" in files and "magliaso_pura_v3.4_skin.zip" in files
    assert "magliaso_pura_v3.1.1.zip" not in files
    for m in OTHER_MODS:
        assert m in files and (env["client"] / m).read_bytes() == b"mod " + m.encode()
    assert os.listdir(env["state"] / "backup" / "map") == ["magliaso_pura_v3.1.1.zip"]
    assert (env["client"] / "magliaso_pura_v3.4.zip").read_bytes() == (env["src"] / "magliaso_pura_v3.4.zip").read_bytes()
    st = json.loads((env["state"] / "status.json").read_text())
    assert st["map"]["tag"] == "v3.4" and st["last_restart"]["reason"] == "update map"
    assert not (env["state"] / "apply_journal.json").exists()
    assert env["srv"].query()[0] == "ok"
    # a second run has nothing to do
    assert updater(env).run() == 0
    assert os.listdir(env["state"] / "backup" / "map") == ["magliaso_pura_v3.1.1.zip"]

    # manual rollback puts v3.1.1 back and holds v3.4
    assert updater(env).rollback() == 0
    files = client_files(env)
    assert "magliaso_pura_v3.1.1.zip" in files and "magliaso_pura_v3.4.zip" not in files
    assert all(m in files for m in OTHER_MODS)
    assert updater(env).run() == 0
    assert "magliaso_pura_v3.4.zip" not in client_files(env)  # held


def test_players_online_wait(env):
    (env["sd"] / "players.txt").write_text("2")
    up = updater(env)
    assert up.run() == 0
    assert "magliaso_pura_v3.1.1.zip" in client_files(env)
    assert sorted(n for n in os.listdir(env["state"] / "staging" / "map") if n.endswith(".zip")) == [
        "magliaso_pura_v3.4.zip", "magliaso_pura_v3.4_skin.zip"]
    assert up.status["pending"]["map_staged"] is True


def test_empty_info_reply_does_not_restart(env):
    (env["sd"] / "players.txt").write_text("empty")
    up = updater(env)
    assert up.run() == 0
    assert "magliaso_pura_v3.1.1.zip" in client_files(env)
    assert up.status["players"]["state"] == "empty"


def test_bad_sha_rejected(env):
    env["calls"]["releases"] = releases(str(env["src"]), ["magliaso_pura_v3.4.zip"], digest="sha256:" + "1" * 64)
    up = updater(env)
    assert up.run() == 1
    assert "magliaso_pura_v3.1.1.zip" in client_files(env)
    assert not [n for n in os.listdir(env["state"] / "staging" / "map") if n.endswith(".zip")]
    assert "sha256" in up.status["last_error"]["message"]


def test_failed_start_rolls_back(env):
    (env["src"] / "magliaso_pura_vBAD.zip").write_bytes(b"crashes the fake server")
    env["calls"]["releases"] = releases(str(env["src"]), ["magliaso_pura_vBAD.zip"], tag="v9")
    up = updater(env)
    assert up.run() == 1
    files = client_files(env)
    assert "magliaso_pura_v3.1.1.zip" in files and "magliaso_pura_vBAD.zip" not in files
    assert all(m in files for m in OTHER_MODS)
    assert env["srv"].query()[0] == "ok"
    assert "magliaso_pura_vBAD.zip" in os.listdir(env["state"] / "staging" / "map")
    assert up.status["failed"]["map"].startswith("magliaso_pura_vBAD.zip")
    assert not (env["state"] / "apply_journal.json").exists()
    # the failed version is not tried again
    assert updater(env).run() == 0
    assert "magliaso_pura_v3.1.1.zip" in client_files(env)


def test_interrupted_apply_is_recovered(env):
    up = updater(env)
    # simulate a crash in the middle of a map swap: old zip moved to backup, journal left behind
    shutil.move(str(env["client"] / "magliaso_pura_v3.1.1.zip"), str(env["state"] / "backup" / "map"))
    up.journal({"kind": "map", "time": "x", "old": ["magliaso_pura_v3.1.1.zip"], "new": [],
                "moved_old": ["magliaso_pura_v3.1.1.zip"], "moved_new": []})
    env["cfg"]["update_map"] = False
    assert updater(env).run() == 0
    assert "magliaso_pura_v3.1.1.zip" in client_files(env)
    assert not (env["state"] / "apply_journal.json").exists()


def beammp_release(tmp_path, version, body=None):
    p = tmp_path / ("BeamMP-Server.ubuntu.24.04.x86_64-" + version)
    p.write_bytes(body if body is not None else b"#!/bin/sh\necho 'BeamMP-Server v%s'\n" % version.encode())
    return {"tag_name": "v" + version, "assets": [asset("BeamMP-Server.ubuntu.24.04.x86_64", str(p)),
                                                  asset("BeamMP-Server.exe", str(p))]}


def test_beammp_binary_update(env, tmp_path, monkeypatch):
    monkeypatch.setattr(bu, "os_release", lambda path="": {"ID": "ubuntu", "VERSION_ID": "24.04"})
    monkeypatch.setattr(bu.platform, "machine", lambda: "x86_64")
    env["cfg"]["update_beammp"] = True
    env["cfg"]["update_map"] = False
    env["calls"]["beammp"] = beammp_release(tmp_path, "3.9.4")
    up = updater(env)
    assert up.run() == 0
    assert b"v3.9.4" in (env["sd"] / "BeamMP-Server").read_bytes()
    assert b"v3.9.3" in (env["sd"] / "BeamMP-Server.old").read_bytes()
    assert up.status["server"]["version"] == "3.9.4"
    assert env["srv"].query()[1]["version"] == "3.9.4"


def test_beammp_broken_binary_rejected(env, tmp_path, monkeypatch):
    monkeypatch.setattr(bu, "os_release", lambda path="": {"ID": "ubuntu", "VERSION_ID": "24.04"})
    monkeypatch.setattr(bu.platform, "machine", lambda: "x86_64")
    env["cfg"]["update_beammp"] = True
    env["cfg"]["update_map"] = False
    env["calls"]["beammp"] = beammp_release(tmp_path, "3.9.4", body=b"#!/bin/sh\nexit 127\n")
    up = updater(env)
    assert up.run() == 1
    assert b"v3.9.3" in (env["sd"] / "BeamMP-Server").read_bytes()
    assert up.status["failed"]["beammp"] == "v3.9.4"


# ------------------------------------------------------------------------------------------- self-update

def test_self_update_rejects_broken_file(tmp_path, monkeypatch):
    script = tmp_path / "beammp_update.py"
    shutil.copy(SCRIPT, script)
    original = script.read_bytes()
    cfg = bu.deep_merge(bu.DEFAULTS, {"server_dir": str(tmp_path), "state_dir": str(tmp_path)})
    up = bu.Updater(cfg, str(script))
    monkeypatch.setattr(bu, "fetch_bytes", lambda url: b"# " + bu.SCRIPT_ID.encode() + b"\ndef broken(:\n")
    up.self_update()
    assert script.read_bytes() == original and not (tmp_path / "beammp_update.py.new").exists()
    monkeypatch.setattr(bu, "fetch_bytes", lambda url: b"print('not the updater')\n")
    up.self_update()
    assert script.read_bytes() == original
    good = original + b"\n# newer\n"
    monkeypatch.setattr(bu, "fetch_bytes", lambda url: good)
    up.self_update()
    assert script.read_bytes() == good


def test_cli_status_and_dry_run(env):
    cfgp = env["state"] / "beammp_update.json"
    cfgp.write_text(json.dumps(env["cfg"]))
    p = subprocess.run([sys.executable, SCRIPT, "--config", str(cfgp), "--status"], stdout=subprocess.PIPE,
                       check=True)
    st = json.loads(p.stdout)
    assert st["live"]["players"] == 0 and "AuthKey" not in p.stdout.decode()
    assert "secret" not in p.stdout.decode()
    time.sleep(0.1)
    # dry run (fetch_json is not patched in a subprocess: point it at no network by disabling the map)
    cfg = dict(env["cfg"], update_map=False)
    cfgp.write_text(json.dumps(cfg))
    subprocess.run([sys.executable, SCRIPT, "--config", str(cfgp), "--dry-run"], check=True)
    assert "magliaso_pura_v3.1.1.zip" in client_files(env)
    log = (env["state"] / "beammp_update.log").read_text()
    assert "secret" not in log
