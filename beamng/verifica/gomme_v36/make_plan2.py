"""plan.json of the second tyre test (2026-12-24): twelve edges of the first one and six flat places as a control.

python make_plan2.py LEVELROOT_WITH_RAMPS PLAN1.json PLAN2.json"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_plan as mp  # noqa: E402

# (reached at both speeds with and without the ramps in the first test, from every class of height)
EDGES = "p01 p03 p05 p08 p11 p12 p14 p15 p16 p22 p23 p29".split()


def flat(k):
    """The middle of a road without a step: 11 m before to 20 m after along the road, less than 1.2 cm per 5 cm."""
    p = mp.PTS[k]
    if p[3] < 5:
        return None
    d, n = p[4:6], np.array([-p[5], p[4]])
    t = np.arange(-mp.BACK, 20, mp.DS)
    for w in (-1.7, -0.9, 0.0, 0.9, 1.7):
        x, y = p[0] + d[0] * t + n[0] * w, p[1] + d[1] * t + n[1] * w
        a, b = mp.height(x, y, p[2], 1.6)
        if np.abs(a[1:] - a[:-1]).max() > 0.012 or (b > a + 0.002).any() or np.abs(a - a[0]).max() > 1.0:
            return None
    z = mp.height(p[:1], p[1:2], p[2], 1.6)[0][0]
    g = mp.height(p[:1] - d[0] * 8, p[1:2] - d[1] * 8, p[2], 1.6)[0][0]
    return [round(float(v), 3) for v in (p[0], p[1], z, d[0], d[1], 0, g)]


if __name__ == "__main__":
    root, one, two = sys.argv[1:4]
    mp.load(root)
    with open(one, encoding="utf-8") as f:
        plan = json.load(f)
    edges = [p for p in plan["places"] if p["name"] in EDGES]
    found, k = [], 0
    while len(found) < 6:
        r = flat(k)
        k += 1
        if r and all(np.hypot(r[0] - q[0], r[1] - q[1]) > 300 for q in found):
            found.append(r)
    flats = [dict(name="f%d" % (i + 1), at=r[:3], dir=r[3:5], lip=0, start_z=r[6]) for i, r in enumerate(found)]
    print(k, "looked at;", [f["at"] for f in flats])
    with open(two, "w", encoding="utf-8") as f:
        json.dump(dict(back=8.0, speeds=[50, 80], ramps=plan["ramps"], flat=flats, flat_drifts=[0, 50, 90],
                       places=edges, drifts=[15, 50]), f, indent=0)
