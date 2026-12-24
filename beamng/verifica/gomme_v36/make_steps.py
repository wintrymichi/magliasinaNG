"""Third tyre test (2026-12-24): which step does a tyre stand? One flat road place, a smooth test floor over it with one step of a
known height and slope, for every (height, slope) of STEPS.

python make_steps.py LEVELROOT PLAN2.json OUT_DIR     writes OUT_DIR/plan.json and OUT_DIR/ramps.zip (for kit.ps1)"""
import json
import os
import sys
import zipfile

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "pipeline"))
import make_plan as mp  # noqa: E402
import cdae  # noqa: E402

# height in cm: slopes in degrees (90 = a vertical face)
STEPS = {0: (90,), 2: (90,), 3: (90, 12), 5: (90, 12, 6), 8: (12, 6), 12: (12, 6, 3)}      # (24 degrees: known not to help)
FLOOR = 0.15                      # the test floor lies this much over the road: nothing of the road sticks out of it
BEFORE, AFTER, HALF = 12.0, 14.0, 4.0
DIR = "levels/magliaso_pura/art/shapes/roads/ramps"


def plane(p):
    """Slopes along and across, and the height at the middle, of the road at a flat place."""
    d = np.array(p["dir"]) / np.hypot(*p["dir"])
    t, w = (v.ravel() for v in np.meshgrid(np.arange(-11, 14, 0.25), np.arange(-2.5, 2.6, 0.25)))
    h, _ = mp.height(p["at"][0] + d[0] * t - d[1] * w, p["at"][1] + d[1] * t + d[0] * w, p["at"][2], 1.6)
    c, *_ = np.linalg.lstsq(np.c_[t, w, np.ones(len(t))], h, rcond=None)
    print("road against the plane: %.1f to %.1f cm" % tuple(100 * f(h - np.c_[t, w, np.ones(len(t))] @ c) for f in (np.min, np.max)))
    return d, c


def shape(d, c, z0, h, deg):
    """Vertices round (0, 0, z0) and triangles, counter-clockwise from above (cdae.encode turns them for the engine)."""
    run = 0.0 if deg == 90 else h / np.tan(np.radians(deg))
    prof = [(-BEFORE, 0.0), (0.0, 0.0), (run, h), (AFTER, h)] if h else [(-BEFORE, 0.0), (AFTER, 0.0)]
    P = np.array([[d[0] * t - d[1] * w, d[1] * t + d[0] * w, c[0] * t + c[1] * w + c[2] - z0 + FLOOR + z]
                  for t, z in prof for w in (-HALF, HALF)])
    F = np.array([f for i in range(0, len(P) - 2, 2) for f in ((i, i + 2, i + 1), (i + 1, i + 2, i + 3))])
    n = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    flat = np.abs(n[:, 2]) < 1e-9
    assert (n[~flat, 2] > 0).all() and (n[flat, :2] @ d < 0).all()      # up, and the vertical face looks back at the car
    return P, F


def main(root, plan2, out):
    mp.load(root)
    with open(plan2, encoding="utf-8") as f:
        p = json.load(f)["flat"][0]
    d, c = plane(p)
    z0 = p["at"][2]
    steps = []
    os.makedirs(out, exist_ok=True)
    with zipfile.ZipFile(os.path.join(out, "ramps.zip"), "w", zipfile.ZIP_DEFLATED) as z:
        for cm, degs in STEPS.items():
            for deg in degs:
                P, F = shape(d, c, z0, cm / 100, deg)
                name = f"{DIR}/step_{cm:02d}_{deg:02d}_col.cdae"
                z.writestr(name, cdae.encode(P, F, material=["mp_hard_asphalt"], tri_materials=np.zeros(len(F), np.int64), collision_only=True))
                steps.append(dict(name="s%02d_%02d" % (cm, deg), shape="/" + name, height=cm / 100, slope=deg))
    top = float(c[2] + FLOOR)
    plan = dict(back=8.0, speeds=[50, 80], drifts=[50], repeats=2, ramps=0, steps=steps, origin=p["at"], dir=d.tolist(),
                at=[p["at"][0], p["at"][1], top], start_z=top - 8.0 * float(c[0]), fall=float(c[0]))
    with open(os.path.join(out, "plan.json"), "w", encoding="utf-8") as f:
        json.dump(plan, f, indent=0)
    print(len(steps), "steps,", len(steps) * 4, "throws")


if __name__ == "__main__":
    main(*sys.argv[1:4])
