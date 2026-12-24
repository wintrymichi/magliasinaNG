"""region.plain_names: a definition for the tunnels that use the bank material by its plain name."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import region  # noqa: E402


def test_plain_names():
    m = {"a": {"mp_steep_bank__12": {"name": "mp_steep_bank__12", "mapTo": "mp_steep_bank__12", "x": 1}, "mp_ballast__3": {}}}
    region.plain_names(m)
    assert m["a"]["mp_steep_bank"]["mapTo"] == "mp_steep_bank" and m["a"]["mp_steep_bank"]["x"] == 1
    assert m["a"]["mp_ballast"]["mapTo"] == "mp_ballast"
    m = {"a": {"mp_steep_bank__12": {}}, "b": {"mp_steep_bank": {"x": 2}}}
    region.plain_names(m)
    assert "mp_steep_bank" not in m["a"]


if __name__ == "__main__":
    test_plain_names()
