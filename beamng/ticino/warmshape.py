"""Two small shapes that show one material of every kind of the base's art: texwarm.lua draws them at the start.

The game makes a material's shader at the first draw of its kind (which maps, transparent, double sided, colours in the
mesh...), and the start's warm-up draws quads of the houses' and roads' materials only: the shop signs (colour and
emissive map, double sided) and 17 other kinds of props and signs were first drawn in the middle of a town. A kind is the
set of a material's map and switch fields; of each the material with the smallest textures is taken. Every shape has a
cross of two quads per kind, one shape with colours in the mesh and one without (another vertex format, other shaders).

    python warmshape.py <levels/ticino>        (region_base.py runs it)

Writes art/shapes/warm/kinds.cdae, kinds_colours.cdae and warm_shapes.json (their paths).
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "pipeline")]          # HERE first: package.py is in both
import cdae  # noqa: E402
import textures_dds  # noqa: E402

LEVEL = "ticino"
FIELDS = ("translucent", "alphaTest", "doubleSided", "castShadows", "translucentBlendOp", "invertBackFaceNormals",
          "dynamicCubemap", "version", "translucentZWrite", "activeLayers", "emissive")
SIZE, STEP = 0.1, 0.25      # half side of a quad, distance between two kinds (m)


def kind(m):
    """What of a material chooses its shader, as far as its fields tell."""
    stages = []
    for st in m.get("Stages") or []:
        keys = tuple(k for k, v in sorted(st.items()) if (k.endswith("Map") and v) or v is True)
        if keys:
            stages.append(keys)
    return (tuple(stages),) + tuple((f, str(m[f])) for f in FIELDS if f in m)


def kinds(level_dir):
    """The material names, one a kind (the one with the least bytes of textures), in a fixed order."""
    pre, best = f"/levels/{LEVEL}/", {}
    for p in textures_dds.material_files(level_dir):
        for name, m in json.load(open(p, encoding="utf-8")).items():
            if not isinstance(m, dict) or m.get("class") != "Material":
                continue
            size = 0
            for v in {v for st in m.get("Stages") or [] for v in st.values() if isinstance(v, str) and "/" in v}:
                f = os.path.join(level_dir, *v[len(pre):].split("/")) if v.startswith(pre) else ""
                size += os.path.getsize(f) if os.path.isfile(f) else 1 << 20       # a texture of the game: unknown
            k = kind(m)
            best[k] = min(best.get(k, (1 << 60, "")), (size, name))
    return sorted(name for _, name in best.values())


def shape(names, colours):
    """The bytes of a .cdae with a cross of two quads (both sides) for every material name."""
    cols = int(np.ceil(np.sqrt(len(names))))
    P, T, N, U, M = [], [], [], [], []
    for k in range(len(names)):
        c = np.array([(k % cols - (cols - 1) / 2) * STEP, 0.0, (k // cols - (cols - 1) / 2) * STEP])
        for ax, n in (((1, 0, 0), (0, -1, 0)), ((0, 1, 0), (1, 0, 0))):
            ax, n = np.array(ax, float), np.array(n, float)
            for side in (1, -1):
                o = len(P)
                for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                    P.append(c + ax * a * SIZE + np.array([0, 0, b * SIZE]))
                    N.append(n * side)
                    U.append(((a + 1) / 2, (b + 1) / 2))
                T += [(o, o + 1, o + 2), (o, o + 2, o + 3)] if side > 0 else [(o, o + 2, o + 1), (o, o + 3, o + 2)]
                M += [k, k]
    mesh = dict(positions=np.array(P, np.float32), tris=np.array(T), tri_materials=np.array(M),
                normals=np.array(N, np.float32), uvs=np.array(U, np.float32),
                colors=np.full((len(P), 4), 255, np.uint8) if colours else None)
    return cdae.encode_details([(1.0, mesh)], list(names), object_name="kinds")


def write(level_dir, log=print):
    names = kinds(level_dir)
    d = os.path.join(level_dir, "art", "shapes", "warm")
    os.makedirs(d, exist_ok=True)
    out = []
    for f, c in (("kinds", False), ("kinds_colours", True)):
        p = os.path.join(d, f + ".cdae")
        if os.path.lexists(p):
            os.remove(p)
        with open(p, "wb") as fo:
            fo.write(shape(names, c))
        out.append(f"/levels/{LEVEL}/art/shapes/warm/{f}.cdae")
    p = os.path.join(level_dir, "warm_shapes.json")
    if os.path.lexists(p):
        os.remove(p)
    with open(p, "w") as fo:
        json.dump(out, fo)
    log("kinds of material drawn at the start: %d" % len(names))
    return names


if __name__ == "__main__":
    write(sys.argv[1])
