"""colomba_tornanti: the railing and the hedge on the pavement stand in one place, whatever the AI roads of the build are called."""
import numpy as np

import case_kit as kit
import colomba_tornanti as ct


def test_the_railing_has_a_length_without_the_level(monkeypatch):
    monkeypatch.setattr(ct.Strada, "ROOT", None)
    s = ct.Strada()
    s.m = kit.Mesh(s.F)
    s.build(None, lambda x, y: 300.0)
    V = np.concatenate([np.asarray(v).reshape(-1, 3) for p in s.m.parts.values() for v in p[0]])
    assert np.isfinite(V).all()
    assert np.ptp(V[:, 0]) > 30 and np.ptp(V[:, 1]) > 30
    d = np.hypot(*(V[:, None, :2] - ct.AXIS[None]).transpose(2, 0, 1)).min(1)
    assert 4.0 < d.min() and d.max() < 7.0
