"""region_slice.ground_done: teeth.py stays away from a zone whose ground the pipeline's one_ground has finished."""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import region_slice  # noqa: E402


def test_only_when_the_step_is_done(tmp_path):
    assert not region_slice.ground_done(str(tmp_path))
    for state, want in (("started", False), ("done", True)):
        rows = [{"stages": ["roads"]}, {"step": "one_ground", "state": state}]
        (tmp_path / "finish_steps.json").write_text(json.dumps({"history": rows}))
        assert region_slice.ground_done(str(tmp_path)) == want
