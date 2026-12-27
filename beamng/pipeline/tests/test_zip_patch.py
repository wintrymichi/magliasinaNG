"""beamng/release/zip_patch.py: the update files of the launcher (docs/lezioni/build_e_release.md)."""
import os
import random
import shutil
import sys
import zipfile

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "release"))
import zip_patch  # noqa: E402

pytestmark = pytest.mark.skipif(shutil.which("gcc") is None, reason="zip_delta.c needs gcc")


def noise(seed, n, letters=40):
    r = random.Random(seed)
    return bytes(r.choices(range(letters), k=n))


def write(path, files, level=6, date=(2026, 1, 1, 0, 0, 0)):
    with zipfile.ZipFile(path, "w") as z:
        for name, data in files:
            i = zipfile.ZipInfo(name, date)
            i.compress_type = zipfile.ZIP_STORED if name.endswith(".png") else zipfile.ZIP_DEFLATED
            z.writestr(i, data, compresslevel=level)
    return str(path)


@pytest.fixture
def versions():
    big = noise(1, 60000)
    old = [("a/same.cdae", noise(2, 30000)), ("a/few.cdae", big), ("a/pic.png", noise(3, 5000, 256)), ("a/gone.txt", b"x" * 99),
           ("a/moved.bin", noise(4, 20000)), ("a/empty", b""), ("a/other.json", noise(5, 9000))]
    few = bytearray(big[:20000] + noise(6, 700) + big[20000:41000] + big[42000:])       # put in, cut out, changed
    for k in range(100, len(few), 5000):
        few[k] ^= 1
    new = [("a/same.cdae", old[0][1]), ("a/few.cdae", bytes(few)), ("a/pic.png", old[2][1][:4000] + b"new" + old[2][1][4000:]),
           ("a/new.cdae", noise(7, 25000)), ("b/moved.bin", old[4][1]), ("a/empty", b""), ("a/other.json", noise(8, 9000))]
    return old, new


@pytest.mark.parametrize("a, b", [
    (b"", b""), (b"", b"abc"), (b"abc", b""), (b"x" * 1000, b"x" * 1700), (noise(1, 999), noise(1, 999)),
    (noise(1, 5000), noise(1, 5000)[2500:] + noise(1, 5000)[:2500]), (noise(1, 5000), noise(2, 5000)),
    (noise(3, 5000), b"??" + noise(3, 5000)[7:]), (noise(9, 40) * 90, noise(9, 40) * 70 + b"end")])
def test_delta_and_back(a, b):
    steps = zip_patch.delta(a, b, 2 * len(b) + 100)
    assert zip_patch.undelta(a, steps, len(b)) == b


def test_delta_gives_up():
    assert zip_patch.delta(noise(1, 5000), noise(2, 5000), 1000) is None


def test_builds_the_same_zip(tmp_path, versions):
    old, new = (write(tmp_path / n, f, date=d) for n, f, d in (("old.zip", versions[0], (2026, 1, 1, 0, 0, 0)),
                                                              ("new.zip", versions[1], (2026, 2, 2, 2, 2, 2))))
    stats = zip_patch.make(new, [[old]], str(tmp_path / "p"), jobs=2)
    got = zip_patch.apply(str(tmp_path / "p"), new, [old], str(tmp_path / "built.zip"))
    assert open(new, "rb").read() == open(tmp_path / "built.zip", "rb").read()
    want = {i.filename: i.compress_size for i in zipfile.ZipFile(new).infolist()}
    assert got == stats["download"][0] == want["a/new.cdae"] + want["a/other.json"]     # nothing else
    # a player with neither version downloads everything, and still gets the zip
    assert zip_patch.apply(str(tmp_path / "p"), new, [], str(tmp_path / "built.zip")) == sum(want.values())


def test_two_old_versions(tmp_path, versions):
    v1 = write(tmp_path / "v1.zip", versions[0])
    v2 = write(tmp_path / "v2.zip", [(n, d + b"2") for n, d in versions[0]])
    new = write(tmp_path / "new.zip", versions[1])
    stats = zip_patch.make(new, [[v1], [v2]], str(tmp_path / "p"), jobs=1)
    for v, down in zip((v1, v2), stats["download"]):
        assert zip_patch.apply(str(tmp_path / "p"), new, [v], str(tmp_path / "built.zip")) == down


def test_zip_of_another_program(tmp_path, versions):
    """Level 9 stands for Info-ZIP: such members cannot be made again, normalise writes them so that they can."""
    old, new = write(tmp_path / "old.zip", versions[0], 9), write(tmp_path / "new.zip", versions[1], 1)
    assert zip_patch.make(new, [[old]], str(tmp_path / "p"))["not_again"] > 0
    zip_patch.apply(str(tmp_path / "p"), new, [old], str(tmp_path / "built.zip"))
    assert zip_patch.normalise(new, str(tmp_path / "n.zip"))
    assert not zip_patch.normalise(str(tmp_path / "n.zip"), str(tmp_path / "nn.zip"))
    a, b = zipfile.ZipFile(new), zipfile.ZipFile(tmp_path / "n.zip")
    assert [(i.filename, i.date_time, a.read(i)) for i in a.infolist()] == [(i.filename, i.date_time, b.read(i)) for i in b.infolist()]
    assert zip_patch.make(str(tmp_path / "n.zip"), [[old]], str(tmp_path / "p"))["not_again"] == 0


def test_publish_one_update_file_per_old_version(tmp_path, versions, monkeypatch, capsys):
    """The release holds version 2 and a left-over update file; version 1 is on another release."""
    import publish_zips
    old, new = versions
    on = {"nightly": {"m_v2.zip": write(tmp_path / "m_v2.zip", old), "m_v2.zip.11.mngpatch": None, "m_v3.zip.5.mngpatch": None,
                      "m_reports.zip": write(tmp_path / "m_reports.zip", old[:1])},
          "v1": {"m_v1.zip": write(tmp_path / "m_v1.zip", [(n, d + b"1") for n, d in old])}}
    done = []
    monkeypatch.setenv("GH_REPO", "x/y")
    monkeypatch.setattr(publish_zips, "assets", lambda tag: {n: (p and publish_zips.sha256(p), k) for k, (n, p) in
                                                              enumerate(on.get(tag, {}).items())})
    monkeypatch.setattr(publish_zips, "drop_unfinished", lambda tag, name: None)
    monkeypatch.setattr(publish_zips, "fetch", lambda tag, name, sha, folder: on[tag][name])
    monkeypatch.setattr(publish_zips, "upload", lambda tag, path: done.append(os.path.basename(path)))
    monkeypatch.setattr(publish_zips, "gh", lambda *a, **k: done.append("-" + list(on["nightly"])[int(a[-1].split("/")[-1])]))
    z = write(tmp_path / "m_v3.zip", new)
    publish_zips.main(["--tag", "nightly", "--old-tag", "v1", "--match", "m_*.zip", "--prune", z])
    names = [zip_patch.patch_name(z, [on[t][n]]) for t, n in (("nightly", "m_v2.zip"), ("v1", "m_v1.zip"))]
    # the old zips leave before the new one comes: no moment with a part of the old version alone
    assert done == names + ["-m_v2.zip", "-m_v2.zip.11.mngpatch", "-m_v3.zip.5.mngpatch", "m_v3.zip"]
    assert zip_patch.apply(str(tmp_path / names[0]), z, [on["nightly"]["m_v2.zip"]], str(tmp_path / "built.zip")) > 0
    # a run that stopped while it replaced the zips: no new update file, the ones there stay
    done.clear()
    publish_zips.main(["--tag", "nightly", "--match", "m_*.zip", "--prune", "--resume", z])
    assert done == ["-m_v2.zip", "m_v3.zip"]


def test_a_hung_upload_is_tried_again(tmp_path, monkeypatch):
    """The unfinished asset goes before the next attempt, and is no zip that the players have."""
    import subprocess
    import types

    import publish_zips
    rows = [{"name": "a.zip", "id": 7, "state": "starter", "digest": None}, {"name": "b.zip", "id": 8, "state": "uploaded", "digest": "sha256:ff"}]
    calls = []

    def run(args, timeout=None, **kw):
        calls.append(args[1:3])
        if args[1] == "release":
            if len([c for c in calls if c[0] == "release"]) == 1:
                raise subprocess.TimeoutExpired(args, timeout)
            return types.SimpleNamespace(returncode=0, stdout=b"", stderr=b"")
        if "DELETE" in args:
            assert args[-1].endswith("/7")
            rows.pop(0)
        out = rows if "/assets?" in args[-1] else {"id": 1}
        return types.SimpleNamespace(returncode=0, stdout=publish_zips.json.dumps(out).encode(), stderr=b"")

    monkeypatch.setenv("GH_REPO", "x/y")
    monkeypatch.setattr(publish_zips.subprocess, "run", run)
    monkeypatch.setattr(publish_zips.time, "sleep", lambda s: None)
    assert list(publish_zips.assets("t")) == ["b.zip"]
    path = tmp_path / "a.zip"
    path.write_bytes(b"x")
    publish_zips.upload("t", str(path))
    assert [r["name"] for r in rows] == ["b.zip"]
    assert len([c for c in calls if c[0] == "release"]) == 2
