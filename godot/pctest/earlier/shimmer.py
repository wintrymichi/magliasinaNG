# shimmer.py <tag> <tag>: how much pictures jump there and back between neighbours (second difference), as a share of pixels
import sys, glob, numpy as np
from PIL import Image
D = "TD_ROOT/prova/out/seq/"
for k in ("36_16_28", "36_16_1", "40_20_28", "40_20_1"):
    for t in sys.argv[1:]:
        f = [np.asarray(Image.open(p).convert("L"), np.int16) for p in sorted(glob.glob(f"{D}{t}_{k}_??.png"))]
        if len(f) < 3: print(k, t, "none"); continue
        h = f[0].shape[0]; f = [a[: int(h * .82)] for a in f]
        s = [np.abs(2 * f[i] - f[i - 1] - f[i + 1]) / 2 for i in range(1, len(f) - 1)]
        print(f"{k:10} {t:8} over 12: {100 * np.mean([(x > 12).mean() for x in s]):.2f} %  over 30: {100 * np.mean([(x > 30).mean() for x in s]):.2f} %  mean {np.mean(s):.2f}")
