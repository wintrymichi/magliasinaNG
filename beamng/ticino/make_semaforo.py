"""The lit lenses of the hand-made traffic lights (pipeline/cadenazzo_kit.signal_head): one small shape per colour and arrow,
a disc (or an arrow) of 200 mm that glows. lights.lua makes one object per lens and hides it while its lamp is off, so no
shape of the game is needed. The files in mod/levels/ticino/art/shapes/semaforo are what this script writes:
    python make_semaforo.py
"""
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "pipeline"))
OUT = os.path.join(HERE, "mod", "levels", "ticino", "art", "shapes", "semaforo")
REL = "/levels/ticino/art/shapes/semaforo"
COLOURS = {"rosso": (1.0, 0.03, 0.02), "giallo": (1.0, 0.42, 0.0), "verde": (0.0, 1.0, 0.42)}
ARROWS = {"": None, "_su": 0.0, "_sx": 90.0, "_dx": -90.0}
R = 0.098                                    # m


def outline(turn):
    """The lens as a polygon (x to the driver's right, z up): a disc, or an arrow turned left by `turn` degrees."""
    if turn is None:
        a = np.linspace(0, 2 * math.pi, 21)[:-1]
        return [[(R * math.cos(t), R * math.sin(t)) for t in a]]
    a = math.radians(turn)
    rot = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
    head = [(-0.056, 0.012), (0.056, 0.012), (0.0, 0.078)]
    shaft = [(-0.016, -0.074), (0.016, -0.074), (0.016, 0.012), (-0.016, 0.012)]
    return [[tuple(rot @ np.array(p)) for p in q] for q in (head, shaft)]


def main():
    import bng
    from PIL import Image
    os.makedirs(OUT, exist_ok=True)
    mats = []
    Image.new("RGB", (16, 16), (255, 255, 255)).save(os.path.join(OUT, "t_semaforo_white.color.png"))
    white = f"{REL}/t_semaforo_white.color.png"
    for c, rgb in COLOURS.items():
        mats.append(bng.material(f"mp_semaforo_{c}", color_map=white, base_color=(*rgb, 1.0), roughness=0.4, double_sided=True,
                                 detail={"emissiveMap": white, "emissiveFactor": list(rgb)}))
        mats[-1]["persistentId"] = f"5e3af0c0-0000-4000-8000-{sum(map(ord, c)):012d}"
        for arrow, turn in ARROWS.items():
            mb = bng.MeshBuilder()
            for P in outline(turn):
                V = np.array([(x, 0.0, z) for x, z in P])
                T = [(0, i, i + 1) for i in range(1, len(V) - 1)]
                mb.add(f"mp_semaforo_{c}", V, uvs=np.zeros((len(V), 2)), normals=np.repeat([[0.0, -1.0, 0.0]], len(V), 0), tris=T)
            mb.write_dae(os.path.join(OUT, f"lente_{c}{arrow}.dae"), name=f"lente_{c}{arrow}", orient=False)
    path = os.path.join(OUT, "main.materials.json")
    if os.path.exists(path):
        os.remove(path)
    bng.write_materials(path, mats)


if __name__ == "__main__":
    main()
