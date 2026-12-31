"""The windows, shutters and doors of bld_house_atlas (case_auto.py, house_looks.py) modelled in Blender and baked, with the parts of openings.py.

These cells hold only the casement, the leaf or the door: frame, sill and reveal are in the mesh. Shutters, doors, blinds and garages are near
white, the vertices give them their colour. The atlas keeps its layout (pura_cantonale.textures): this is its upper strip, 4096 x STRIP of its
pixels, SCALE times as fine; what is below stays with the picture of the map.

    python house_cells.py OUT_DIR [--only window0 door] [--keep DIR]

Writes cells_b.png, cells_n.png and cells_s.png, as openings.py does its three."""
import argparse, math, os, sys, tempfile

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import openings as op                                                        # noqa: E402

STRIP, SCALE, PPM = 444, 2, 256
CELLS = {"louvre": (0, 0, 128, 320), "window0": (132, 0, 256, 360), "window1": (392, 0, 256, 360), "window2": (652, 0, 256, 360),
         "window3": (912, 0, 256, 360), "window_plain": (1172, 0, 256, 360), "roller": (1432, 0, 256, 320), "garage": (1692, 0, 512, 420),
         "door": (2208, 0, 220, 440), "door_glass": (2432, 0, 220, 440), "door_metal": (2656, 0, 256, 440),
         "shop0": (2916, 0, 512, 400), "shop1": (3432, 0, 512, 400)}         # x, y, width, height in the atlas of 4096
METRES = {"garage": (2.5, 2.1), "shop0": (2.4, 2.0), "shop1": (2.4, 2.0)}    # the others: PPM pixels a metre
WHITE = (0.88, 0.88, 0.86)


def model(b, name, W, H):
    m, r = b.m, b.rng
    paint = m.get("painted_wood", WHITE, 0.55)
    iron, steel = m.get("iron", (0.13, 0.13, 0.13), 0.5), m.get("metal", (0.70, 0.70, 0.71), 0.30)
    if name.startswith("window"):
        return b.casement(0, 0, W, H, (0.86, 0.85, 0.82), 2, 1 if name == "window_plain" else 3, 0.0 if name == "window3" else 0.4)
    if name == "louvre":
        return b.leaf(0, 0, W, H, WHITE)
    if name == "roller":
        return b.rolled(0, 0.02, W, H, WHITE)
    if name == "garage":
        mat, h = m.get("metal", WHITE, 0.42), H / 4
        for i in range(4):
            b.box(0, i * h + 0.003, W, (i + 1) * h - 0.003, -0.020, -0.07, mat, 0.007)
            for k in range(1, 4):
                b.box(0, (i + k / 4) * h - 0.012, W, (i + k / 4) * h + 0.012, -0.0160, -0.07, mat, 0.005)
        b.box(0, 0, W, 0.024, -0.012, -0.07, m.get("metal", (0.10, 0.10, 0.10), 0.8), 0.003)
        return b.box(W / 2 - 0.07, 0.62, W / 2 + 0.07, 0.65, 0.012, -0.04, iron, 0.006)
    if name == "door":
        s = 0.13
        b.box(0, 0, W, H, -0.075, -0.10, paint, 0)
        rows = [(0, 0.20), (0.92, 1.06), (1.42, 1.54), (H - 0.13, H)]
        b.box(0, 0, s, H, -0.030, -0.09, paint, 0.004)
        b.box(W - s, 0, W, H, -0.030, -0.09, paint, 0.004)
        for y0, y1 in rows:
            b.box(s, y0, W - s, y1, -0.0305, -0.09, paint, 0.003)
        for (_, y0), (y1, _) in zip(rows[:-1], rows[1:]):
            b.frame(s, y0, W - s, y1, 0.018, -0.036, -0.085, paint, 0.008)
            b.box(s + 0.045, y0 + 0.045, W - s - 0.045, y1 - 0.045, -0.042, -0.085, paint, 0.018)
        b.box(W - 0.085, 0.95, W - 0.045, 1.17, -0.022, -0.05, steel, 0.004)
        return b.rod(W - 0.16, 1.09, W - 0.055, 1.09, 0.012, 0.010, steel)
    if name == "door_glass":
        alu = m.get("metal", (0.80, 0.80, 0.79), 0.38)
        b.box(0, 0, W, H, -0.235, -0.24, m.get("room", (0.15, 0.15, 0.15)), 0)
        b.frame(0, 0, W, H, 0.10, -0.030, -0.10, alu, 0.004)
        b.box(0.10, 0.10, W - 0.10, 0.52, -0.036, -0.10, alu, 0.004)
        b.frame(0.10, 0.52, W - 0.10, H - 0.10, 0.012, -0.044, -0.09, alu, 0.003)
        b.rod(W - 0.055, 0.85, W - 0.055, 1.30, 0.020, 0.013, steel)
        return None
    if name == "door_metal":
        mat, n = m.get("metal", WHITE, 0.42), 14
        b.box(0, 0, W, H, -0.050, -0.09, mat, 0)
        for i in range(n):
            b.box((i + 0.12) * W / n, 0.0, (i + 0.88) * W / n, H, -0.034, -0.08, mat, 0.006)
        b.box(W * 0.80, 0.98, W * 0.88, 1.14, -0.026, -0.05, iron, 0.004)
        return b.rod(W * 0.72, 1.06, W * 0.86, 1.06, 0.010, 0.010, iron)
    # a shop window: goods on shelves, dim behind the pane
    alu = m.get("metal", op.bt.ALU, 0.36)
    b.box(0, 0, W, H, -0.235, -0.24, m.get("room", (0.20, 0.19, 0.17)), 0)
    b.frame(0, 0, W, H, 0.05, -0.030, -0.12, alu, 0.003)
    b.box(W / 2 - 0.025, 0.05, W / 2 + 0.025, H - 0.05, -0.032, -0.12, alu, 0.003)
    tones = [(0.46, 0.38, 0.28), (0.30, 0.36, 0.42), (0.50, 0.47, 0.42), (0.40, 0.22, 0.20), (0.28, 0.36, 0.28), (0.52, 0.45, 0.25)]
    for y in (0.10, 0.62, 1.14):
        b.box(0.05, y - 0.015, W - 0.05, y, -0.15, -0.23, m.get("room", (0.33, 0.30, 0.26)), 0)
        x = 0.10
        while x < W - 0.30:
            w, h = r.uniform(0.07, 0.24), r.uniform(0.10, 0.38)
            if r.random() < 0.8:
                b.box(x, y, x + w, y + h, -0.16 - r.uniform(0, 0.02), -0.225, m.get("room", r.choice(tones)), 0.004)
            x += w + r.uniform(0.02, 0.14)


def main():
    from PIL import Image
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--keep", help="folder for the rendered cells; those already in it are not rendered again")
    q = ap.parse_args()
    os.makedirs(q.out, exist_ok=True)
    op.model = lambda b, name, W, H: model(b, name.replace("door_modern", "door_glass"), W, H)
    size = (STRIP * SCALE, 4096 * SCALE)
    col, nrm, srd = np.full((*size, 3), 0.5, np.float32), np.zeros((*size, 3), np.float32), np.zeros((*size, 3), np.float32)
    nrm[..., 2] = 1
    srd[:] = (1.0, 0.85, op.FRONT / (op.FRONT + op.BACK))
    with tempfile.TemporaryDirectory() as tmp:
        if q.keep:
            os.makedirs(q.keep, exist_ok=True)
            tmp = q.keep
        for name, (x, y, w, h) in CELLS.items():
            if q.only and name not in q.only:
                continue
            W, H = METRES.get(name, (w / PPM, h / PPM))
            if name.startswith("door"):
                W, H = w / 200, 2.2                          # 1.1 x 2.2 m
            p = op.bake(name.replace("door_glass", "door_modern"), W, H, w, h, SCALE, tmp)
            y0, y1, x0, x1 = y * SCALE, (y + h) * SCALE, x * SCALE, (x + w) * SCALE
            down, right = min(4 * SCALE, size[0] - y1), min(4 * SCALE, size[1] - x1)      # the gap to the next cell, for the mipmaps
            pad = lambda a: np.pad(a, ((0, down), (0, right), (0, 0)), mode="edge")                    # noqa: E731
            s = np.s_[y0:y1 + down, x0:x1 + right]
            col[s], nrm[s] = pad(p["col"]), pad(p["n"])
            srd[s] = pad(np.stack([p["ao"], p["rough"], p["depth"]], -1))
            print("baked", name, flush=True)
    b8 = lambda v: (np.clip(v, 0, 1) * 255 + 0.5).astype(np.uint8)                                   # noqa: E731
    for k, a in (("b", op.srgb(col)), ("n", nrm * 0.5 + 0.5), ("s", srd)):
        Image.fromarray(b8(a)).save(os.path.join(q.out, f"cells_{k}.png"))


if __name__ == "__main__":
    main()
