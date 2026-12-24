"""region.plain_bank: a definition for the tunnels that use the bank material by its plain name."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import region  # noqa: E402


def test_plain_bank():
    m = {"a": {"mp_steep_bank__12": {"name": "mp_steep_bank__12", "mapTo": "mp_steep_bank__12", "x": 1}}}
    region.plain_bank(m)
    assert m["a"]["mp_steep_bank"]["mapTo"] == "mp_steep_bank" and m["a"]["mp_steep_bank"]["x"] == 1
    m = {"a": {"mp_steep_bank__12": {}}, "b": {"mp_steep_bank": {"x": 2}}}
    region.plain_bank(m)
    assert "mp_steep_bank" not in m["a"]


if __name__ == "__main__":
    test_plain_bank()
