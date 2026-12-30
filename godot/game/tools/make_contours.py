"""Draws the height lines behind the loading screen from the terrain of an exported zone (../FORMAT.md).

    python godot/game/tools/make_contours.py <exported zone folder>        (needs numpy, matplotlib, pillow)

White lines on nothing, 10 m apart, the 50 m ones stronger, as on the national map. Heights: swissALTI3D, (c) swisstopo.
"""
import json
import sys
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "ui" / "brand" / "contours.png"


def main(zone):
    man = json.loads((zone / "manifest.json").read_text())
    keys = [tuple(int(v) for v in k.split("_")) for k in man["tiles"]]
    x0, y0 = min(k[0] for k in keys), min(k[1] for k in keys)
    nx, ny = max(k[0] for k in keys) - x0 + 1, max(k[1] for k in keys) - y0 + 1
    h = np.full((ny * 256 + 1, nx * 256 + 1), np.nan)
    for cx, cy in keys:
        d = np.fromfile(zone / "terrain" / f"{cx}_{cy}.bin", "<u2", 257 * 257).reshape(257, 257)
        r, c = (cy - y0) * 256, (cx - x0) * 256
        h[r:r + 257, c:c + 257] = man["z0"] + d / 65535 * man["max_height"]
    k = np.exp(-np.linspace(-2, 2, 13) ** 2)
    for ax in (0, 1):
        h = np.apply_along_axis(lambda v: np.convolve(np.pad(v, 6, "edge"), k / k.sum(), "valid"), ax, h)
    rows = round(h.shape[1] * 9 / 16)
    a = (h.shape[0] - rows) // 2
    h = h[a:a + rows]
    fig = plt.figure(figsize=(19.2, 10.8), dpi=100)
    ax = fig.add_axes((0, 0, 1, 1))
    ax.axis("off")
    lo, hi = np.floor(h.min() / 10) * 10, h.max()
    for step, width, alpha in ((10, 1.1, 0.55), (50, 2.2, 1.0)):
        ax.contour(h, levels=np.arange(np.ceil(lo / step) * step, hi + step, step), colors="white", linewidths=width, alpha=alpha)
    fig.savefig(OUT, transparent=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
