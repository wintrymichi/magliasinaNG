"""The woods seen from afar: where the trees stand in a tile, and the same trees from above as a picture.

  python godot/trees/make_far_wood.py <game folder>

far_wood.json: places in a square of 384 m that repeats without a seam, in such an order that the first n are always spread evenly:
a thinner wood has the first ones. far_wood.webp: their crowns from above, for the woods so far away that a tree is a pixel or two.
Red and green: the crown's slope to the east and north; blue: its light, dark between the crowns. world/far_wood.gd plants them.
"""
import json
import os
import sys

import numpy as np
from PIL import Image

GAME = sys.argv[1]
SIDE, N, PX = 384.0, 2400, 1024
SHOWN = 0.72            # the picture has a closed wood's share of them (the density of shaders/far_wood.gdshaderinc)
rng = np.random.default_rng(7)

at = np.zeros((N, 2))
at[0] = rng.uniform(0, SIDE, 2)
for i in range(1, N):
    c = rng.uniform(0, SIDE, (24, 2))
    d = np.abs(c[:, None] - at[None, :i])
    d = np.minimum(d, SIDE - d)
    at[i] = c[np.argmax((d ** 2).sum(2).min(1))]
seed = rng.uniform(0, 1, N)
rows = np.column_stack([at, np.arange(N) / N, seed])
with open(os.path.join(GAME, "trees", "far_wood.json"), "w") as f:
    json.dump({"side": SIDE, "trees": [round(float(v), 4) for v in rows.ravel()]}, f, separators=(",", ":"))

high = np.zeros((PX, PX))
out = np.dstack([np.full((PX, PX), 0.5), np.full((PX, PX), 0.5), np.full((PX, PX), 0.16)])
m = SIDE / PX
for x, n, rank, s in rows[:int(N * SHOWN)]:
    r = 3.0 + 2.6 * ((s * 7.13) % 1)
    top = 15 + 9 * ((s * 31.7) % 1)
    k = int(r * 1.3 / m) + 1
    i0, j0 = int(x / m), int(n / m)
    jj, ii = np.mgrid[j0 - k:j0 + k + 1, i0 - k:i0 + k + 1]
    dx, dn = (ii + 0.5) * m - x, (jj + 0.5) * m - n
    a = np.arctan2(dn, dx)
    edge = r * (1 + 0.10 * np.sin(5 * a + s * 50) + 0.07 * np.sin(9 * a + s * 90))
    q = np.hypot(dx, dn) / edge
    z = top - 6 * q ** 2
    J, I = jj % PX, ii % PX
    on = (q < 1) & (z > high[J, I])
    J, I, q, dx, dn = J[on], I[on], q[on], dx[on], dn[on]
    high[J, I] = z[on]
    out[J, I, 0] = 0.5 + 0.42 * dx / r
    out[J, I, 1] = 0.5 + 0.42 * dn / r
    out[J, I, 2] = (0.62 + 0.38 * ((s * 7.13) % 1)) * (1 - 0.45 * q ** 3)
img = Image.fromarray((np.clip(out[::-1], 0, 1) * 255 + 0.5).astype(np.uint8), "RGB")      # north is up
img.save(os.path.join(GAME, "trees", "textures", "far_wood.webp"), quality=88, method=6)
print(N, "trees, of the picture", round(float((high > 0).mean()), 2), "crowns, mean light", round(float(out[..., 2].mean()), 3))
