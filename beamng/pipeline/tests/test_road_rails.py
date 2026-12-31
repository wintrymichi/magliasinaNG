"""guardrail_mesh: which roads and edges get a rail in the Malcantone."""
import json
import numpy as np

import cantonale_axis
import guardrail_mesh as gm


def test_the_road_up_to_pura_is_a_main_road_and_its_side_lanes_are_not():
    P = cantonale_axis.axis()[50:90]
    assert gm.on_cantonale(P + 2.0)
    assert not gm.on_cantonale(P + [0.0, 40.0])


def test_what_was_seen_by_hand_goes_before_the_photos(monkeypatch, tmp_path):
    hand, street = tmp_path / "hand.json", tmp_path / "street.json"
    hand.write_text(json.dumps({"edges": [[0, 0, 1]]}))
    street.write_text(json.dumps({"edges": [[1, 0, 0], [50, 0, 0]]}))
    monkeypatch.setattr(gm, "HAND_RAILS", str(hand))
    monkeypatch.setattr(gm, "STREET_RAILS", str(street))
    tree, rail = gm.photo_verdicts()
    assert tree.n == 2 and rail[tree.query([1, 0])[1]] and not rail[tree.query([50, 0])[1]]
    monkeypatch.setattr(gm, "HAND_RAILS", str(tmp_path / "none"))
    monkeypatch.setattr(gm, "STREET_RAILS", str(tmp_path / "none"))
    assert gm.photo_verdicts() is None


def test_the_first_hairpin_has_its_rail():
    with open(gm.HAND_RAILS) as f:
        E = np.array(json.load(f)["edges"])
    assert len(E) > 10 and (np.hypot(E[:, 0] - 634, E[:, 1] + 936) < 18).all()
