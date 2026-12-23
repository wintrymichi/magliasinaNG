"""case_auto's Quads make the mesh pura_cantonale's Mesh makes, face by face and bit by bit."""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("MAGLIASO_ROOT", HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import case_auto as ca  # noqa: E402


def test_quads_are_the_mesh():
    rng = np.random.default_rng(1)
    a, b = ca.pc.Mesh(), ca.Quads()
    for i in range(300):
        o, (ex, ey), h = rng.uniform(-900, 900, 3), rng.uniform(-2, 2, (2, 3)), rng.uniform(-0.5, 2)
        ex[2] = ey[2] = 0
        mat, c = "m%d" % (i % 3), tuple(int(v) for v in rng.integers(0, 256, 3))
        for m in (a, b):
            if i % 7 == 0:
                m.tube(mat, [o, o + [0, 0, 3]], 0.04, c, k=6)
            elif i % 5 == 0:
                m.wq(mat, [o, o + ex, o + ex + [0, 0, h], o + [0, 0, h]], ey, [(0, 0), (1, 0), (1, .5), (0, .5)], c)
            else:
                m.box3(mat, o, ex if i % 11 else ex * 0, ey, [0, 0, h], c, skip=("-y",) if i % 2 else ("-z", "+z"),
                       uvs={"+y": [(0, 0), (.3, 0), (.3, .4), (0, .4)]} if i % 3 else None)
    with np.errstate(invalid="ignore"):                  # a face without a width has no normal, in both
        old, new = a.builder(None), ca.expand({k: [v] for k, v in b.pack().items()})
    assert list(old.parts) == list(new.parts)
    for m, p in old.parts.items():
        q = new.parts[m]
        for k in (0, 1, 2, 3, 5):
            assert np.array_equal(np.concatenate(p[k]), np.concatenate(q[k]), equal_nan=True), (m, k)
