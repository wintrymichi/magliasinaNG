"""Fifth tyre test (2026-12-24): why does a 12 degree slope hold on the test floor and not in the map? In the map the ramp is a sheet of
its own: its foot goes under the ground, and the ground and the old vertical face go on below it. Here the same step with and without them.

python make_layers.py LEVELROOT PLAN2.json OUT_DIR     (for mnggomme3.lua, like make_steps.py)"""
import json
import os
import sys
import zipfile

import numpy as np

import make_steps as ms

H, SINK = 0.10, 0.02
RUN = H / np.tan(np.radians(12))


def strip(d, c, z0, prof):
    """A strip HALF wide on both sides along the profile [(t, z)], counter-clockwise from above."""
    P = np.array([[d[0] * t - d[1] * w, d[1] * t + d[0] * w, c[0] * t + c[1] * w + c[2] - z0 + ms.FLOOR + z]
                  for t, z in prof for w in (-ms.HALF, ms.HALF)])
    return P, np.array([f for i in range(0, len(P) - 2, 2) for f in ((i, i + 2, i + 1), (i + 1, i + 2, i + 3))])


def join(*parts):
    at = np.cumsum([0] + [len(p) for p, _ in parts])
    return np.concatenate([p for p, _ in parts]), np.concatenate([f + k for (_, f), k in zip(parts, at)])


# ground before the step, the vertical face, the top, the ramp sheet whose foot is SINK under the ground
LOW, TOP = [(-ms.BEFORE, 0.0), (0.0, 0.0)], [(0.0, H), (ms.AFTER, H)]
FACE = [(0.0, 0.0), (0.0, H)]
RAMP = [(-(H + SINK) / H * RUN, -SINK), (0.0, H)]
CUT = [(-ms.BEFORE, 0.0), (-RUN, 0.0)]                 # the ground only up to where the ramp comes out of it
SHAPES = {                                             # name: (slope for the table, [profiles])
    "v10": (90, [LOW, FACE, TOP]),                     # the bare step: must flatten tyres
    "map": (12, [LOW, FACE, TOP, RAMP]),               # as in the map
    "noface": (12, [LOW, TOP, RAMP]),                  # ... without the vertical face under the ramp
    "cut": (12, [CUT, FACE, TOP, RAMP]),               # ... without the ground under the ramp
    "one12": (12, [[*CUT, *TOP]]),                     # one surface: held in the third test
    "one24": (24, [[(-ms.BEFORE, 0.0), (-H / np.tan(np.radians(24)), 0.0), *TOP]]),
    "one45": (45, [[(-ms.BEFORE, 0.0), (-H, 0.0), *TOP]]),
}


def main(root, plan2, out):
    ms.mp.load(root)
    with open(plan2, encoding="utf-8") as f:
        p = json.load(f)["flat"][0]
    d, c = ms.plane(p)
    z0, steps = p["at"][2], []
    os.makedirs(out, exist_ok=True)
    with zipfile.ZipFile(os.path.join(out, "ramps.zip"), "w", zipfile.ZIP_DEFLATED) as z:
        for name, (deg, profs) in SHAPES.items():
            P, F = join(*(strip(d, c, z0, q) for q in profs))
            n = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
            flat = np.abs(n[:, 2]) < 1e-9
            assert (n[~flat, 2] > 0).all() and (n[flat, :2] @ d < 0).all()
            f = f"{ms.DIR}/step_{name}_col.cdae"
            z.writestr(f, ms.cdae.encode(P, F, material=["mp_hard_asphalt"], tri_materials=np.zeros(len(F), np.int64), collision_only=True))
            steps.append(dict(name=name, shape="/" + f, height=H, slope=deg))
    top = float(c[2] + ms.FLOOR)
    with open(os.path.join(out, "plan.json"), "w", encoding="utf-8") as f:
        json.dump(dict(back=8.0, speeds=[50, 80], drifts=[50], repeats=2, ramps=0, steps=steps, origin=p["at"], dir=d.tolist(),
                       at=[p["at"][0], p["at"][1], top], start_z=top - 8.0 * float(c[0]), fall=float(c[0])), f, indent=0)
    print(len(steps), "steps,", len(steps) * 4, "throws")


if __name__ == "__main__":
    main(*sys.argv[1:4])
