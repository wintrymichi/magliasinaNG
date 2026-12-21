"""config: where the paths come from (environment, .env, defaults) and the clear errors when one is wrong.

Each case imports config.py in a fresh Python process with its own environment, so the imported config of the other
tests is not touched."""
import os
import subprocess
import sys

PIPELINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEYS = ("MAGLIASO_ROOT", "MAGLIASO_DATASET", "MAGLIASO_BEAMNG_USER", "MAGLIASO_BEAMNG_GAME",
        "MAGLIASO_REFERENCE_ZIP", "MAGLIASO_LEVEL_DIR", "MAGLIASO_ENV_FILE")
SHOW = "import config as c; print(c.ROOT, c.DATASET, c.BEAMNG_USER, repr(c.BEAMNG_GAME), c.REFERENCE_ZIP, c.LEVEL_DIR, sep='\\n')"


def _run(env_vars, env_file=os.devnull):
    env = {k: v for k, v in os.environ.items() if k not in KEYS}
    env.update(env_vars)
    env["MAGLIASO_ENV_FILE"] = env_file
    return subprocess.run([sys.executable, "-c", SHOW], cwd=PIPELINE, env=env, capture_output=True, text=True)


def test_root_is_required(tmp_path):
    r = _run({})
    assert r.returncode != 0
    assert "ConfigError" in r.stderr and "MAGLIASO_ROOT is not set" in r.stderr and ".env.example" in r.stderr


def test_defaults_follow_the_workflow_layout(tmp_path):
    root = str(tmp_path / "bm")
    r = _run({"MAGLIASO_ROOT": root})
    assert r.returncode == 0, r.stderr
    out = r.stdout.splitlines()
    repo = os.path.dirname(os.path.dirname(PIPELINE))
    assert out == [root, repo, os.path.join(root, "beamng_user"), "''",
                   os.path.join(root, "dist", "magliaso_pura_v1.1.zip"),
                   os.path.join(root, "beamng_user", "levels", "magliaso_pura")]
    assert os.path.isdir(os.path.join(root, "work")) and os.path.isdir(os.path.join(root, "data"))


def test_workflow_environment_is_used_as_is(tmp_path):
    ws = tmp_path / "ws"
    ws.mkdir()
    bm = f"{ws}/../bm"   # as in the workflows: ${{ github.workspace }}/../bm
    env = {"MAGLIASO_ROOT": bm, "MAGLIASO_DATASET": str(ws), "MAGLIASO_BEAMNG_USER": f"{bm}/beamng_user",
           "MAGLIASO_BEAMNG_GAME": "/nonexistent", "MAGLIASO_REFERENCE_ZIP": f"{bm}/dist/magliaso_pura_v1.1.zip"}
    r = _run(env)
    assert r.returncode == 0, r.stderr
    assert r.stdout.splitlines() == [bm, str(ws), f"{bm}/beamng_user", "'/nonexistent'",
                                     f"{bm}/dist/magliaso_pura_v1.1.zip", f"{bm}/beamng_user/levels/magliaso_pura"]


def test_env_file_fills_only_what_the_environment_lacks(tmp_path):
    root_file, root_env = str(tmp_path / "from_file"), str(tmp_path / "from_env")
    user = tmp_path / "user"
    f = tmp_path / ".env"
    f.write_text(f'# comment\n\nMAGLIASO_ROOT={root_file}\nexport MAGLIASO_BEAMNG_USER="{user}"\n', encoding="utf-8")
    r = _run({}, str(f))
    assert r.returncode == 0, r.stderr
    assert r.stdout.splitlines()[0] == root_file and r.stdout.splitlines()[2] == str(user)
    r = _run({"MAGLIASO_ROOT": root_env}, str(f))
    assert r.returncode == 0, r.stderr
    assert r.stdout.splitlines()[0] == root_env


def test_relative_or_foreign_path_is_refused(tmp_path):
    r = _run({"MAGLIASO_ROOT": "beamng_magliaso" if os.name == "nt" else r"D:\beamng_magliaso"})
    assert r.returncode != 0 and "not an absolute path" in r.stderr


def test_missing_parent_or_dataset_is_refused(tmp_path):
    r = _run({"MAGLIASO_ROOT": str(tmp_path / "no" / "such" / "root")})
    assert r.returncode != 0 and "MAGLIASO_ROOT" in r.stderr and "does not exist" in r.stderr
    r = _run({"MAGLIASO_ROOT": str(tmp_path / "root"), "MAGLIASO_DATASET": str(tmp_path / "nodataset")})
    assert r.returncode != 0 and "MAGLIASO_DATASET" in r.stderr and "does not exist" in r.stderr


def test_bad_env_file_line_is_refused(tmp_path):
    f = tmp_path / ".env"
    f.write_text("MAGLIASO_ROOT /x\n", encoding="utf-8")
    r = _run({}, str(f))
    assert r.returncode != 0 and ".env:1: expected KEY=VALUE" in r.stderr
