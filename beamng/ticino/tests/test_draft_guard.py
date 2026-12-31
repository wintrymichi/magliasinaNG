"""draft_guard.sh: only the branch `ticino` writes into the drafts the map is made from, and every workflow that writes there asks it."""
import os
import subprocess

import pytest

TICINO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FLOWS = os.path.join(TICINO, "..", "..", ".github", "workflows")


def run(tag, branch, tmp_path, text="# ticino-zones-v99 in a comment\nticino-zones-v40\n ticino-zones-v39 # old\n"):
    f = tmp_path / "list.txt"
    f.write_text(text)
    env = dict(os.environ, GITHUB_REF_NAME=branch, DRAFT_GUARD_LIST=str(f))
    return subprocess.run(["bash", os.path.join(TICINO, "draft_guard.sh"), tag], env=env, capture_output=True, text=True).returncode


@pytest.mark.parametrize("tag", ["ticino-zones-v40", "ticino-zones-v39", "ticino-zones-swap", "malcantone-swap", "ticino-completo"])
def test_common_drafts(tag, tmp_path):
    assert run(tag, "claude/project-thread-x", tmp_path) == 1
    assert run(tag, "ticino", tmp_path) == 0


@pytest.mark.parametrize("tag", ["ticino-zones-v99", "ticino-zones-v4", "ticino-zones-swap-prova", "malcantone-open-data"])
def test_own_drafts(tag, tmp_path):
    assert run(tag, "claude/project-thread-x", tmp_path) == 0


def test_an_empty_list_stops(tmp_path):
    assert run("my-draft", "claude/project-thread-x", tmp_path, "# nothing\n") == 1


@pytest.mark.parametrize("name", ["zone_build", "zone_finish_part", "zone_patch", "swap_buildings"])
def test_the_workflows_ask(name):
    s = open(os.path.join(FLOWS, name + ".yml"), encoding="utf-8").read()
    ask = s.index("draft_guard.sh \"")
    for writes in ("gh release create", "gh release upload"):
        if writes in s:
            assert ask < s.index(writes)
