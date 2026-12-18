"""Export a built magliaso_pura level for Unreal Engine.

    python -m ue_export <level folder> <output folder> [--bbox x0 y0 x1 y1] [--only terrain,statics,...]

<level folder>: the level as the pipeline builds it, or the release zips extracted into one folder (both
magliaso_pura_v3.2.zip and magliaso_pura_v3.2_skin.zip: the terrain skin is in the second).
--bbox: a window in level metres (x east, y north); the terrain is cut to the smallest Unreal landscape size that
covers it, shapes are taken when their bounds touch it. Without it, the whole map.
Output: see beamng/ue_export/README.md (manifest.json lists every file).
"""
import argparse
import json
import os
import sys
import time

if __package__ in (None, ""):                       # python beamng/ue_export
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    __package__ = "ue_export"

from ue_export import coords, gameplay, materials, scene, terrain           # noqa: E402
from ue_export.level import Level                                 # noqa: E402

PARTS = ("terrain", "statics", "forest", "roads", "lights", "environment", "materials", "gameplay")
FORMAT_VERSION = 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("level")
    ap.add_argument("out")
    ap.add_argument("--bbox", nargs=4, type=float, metavar=("X0", "Y0", "X1", "Y1"))
    ap.add_argument("--only", default=",".join(PARTS), help="comma list of " + ",".join(PARTS))
    ap.add_argument("--terrain-size", type=int, help="landscape vertices per side (an Unreal size)")
    ap.add_argument("--gltf-axes", choices=("blender", "mirror"), default="blender",
                    help="BeamNG -> glTF axis mapping (see coords.py; 'blender' is the checked one)")
    a = ap.parse_args(argv)
    coords.set_gltf_axes(a.gltf_axes)
    only = set(a.only.split(","))
    t0 = time.time()
    lvl = Level(a.level)
    os.makedirs(a.out, exist_ok=True)
    box = scene.Box(a.bbox)
    log_lines = []

    def log(s):
        print(s, flush=True)
        log_lines.append(s)

    manifest = {"format": FORMAT_VERSION, "level": lvl.dir, "bbox_m": a.bbox, "gltf_axes": a.gltf_axes,
                "units": "Unreal centimetres; glTF files in metres (the importer scales them)",
                "frame": "UE = (x * 100, -y * 100, z * 100) of the level's (x east, y north, z up) metres",
                "files": {}}
    if "terrain" in only:
        if a.bbox:
            cx, cy = (a.bbox[0] + a.bbox[2]) / 2, (a.bbox[1] + a.bbox[3]) / 2
            need = int(max(a.bbox[2] - a.bbox[0], a.bbox[3] - a.bbox[1]) / lvl.terrain_block()["squareSize"]) + 1
            size = a.terrain_size or terrain.pick_size(need)
        else:
            cx, cy = content_centre(lvl)
            size = a.terrain_size
        manifest["files"]["terrain"] = "terrain/landscape.json"
        manifest["landscape"] = terrain.export_terrain(lvl, a.out, (cx, cy), size, log=log)["ue"]
    cache = scene.MeshCache(lvl, a.out, log=log)
    game_shapes, game_forest = {}, {}
    if "statics" in only:
        game_shapes = scene.export_statics(lvl, a.out, box, cache, log=log)
        manifest["files"]["statics"] = "statics.json"
    if "forest" in only:
        game_forest = scene.export_forest(lvl, a.out, box, cache, log=log)
        manifest["files"]["forest"] = "forest.json"
    if "roads" in only:
        scene.export_ai_roads(lvl, a.out, box, log=log)
        manifest["files"]["ai_roads"] = "ai_roads.json"
    if "lights" in only:
        scene.export_lights(lvl, a.out, box, log=log)
        manifest["files"]["lights"] = "lights.json"
    if "environment" in only:
        scene.export_misc(lvl, a.out, box, log=log)
        manifest["files"]["environment"] = "environment.json"
    if "gameplay" in only:
        gameplay.export_gameplay(lvl, a.out, log=log)
        manifest["files"]["gameplay"] = "gameplay/"
    if "materials" in only:
        used = set()
        for e in cache.info.values():
            if e and e["written"]:
                used.update(e["materials"])
        cat = materials.export_materials(lvl, a.out, used=used if cache.info else None, log=log)
        missing = sorted(m for m in used if m not in cat)
        materials.write_game_assets(a.out, cat, game_shapes, game_forest, missing)
        manifest["files"]["materials"] = "materials.json"
        manifest["files"]["game_assets"] = "game_assets.json"
    meshes = [e for e in cache.info.values() if e and e["written"]]
    manifest["meshes"] = {"files": len(meshes), "triangles": int(sum(e["triangles"] for e in meshes))}
    manifest["seconds"] = round(time.time() - t0, 1)
    json.dump(manifest, open(os.path.join(a.out, "manifest.json"), "w"), indent=1)
    open(os.path.join(a.out, "export.log"), "w").write("\n".join(log_lines) + "\n")
    log(f"done: {manifest['meshes']['files']} meshes, {manifest['meshes']['triangles']:,} triangles, "
        f"{manifest['seconds']} s")


def content_centre(lvl):
    """Middle of the AI roads' bounding box: the terrain window is centred on what is driven."""
    import numpy as np
    pts = [n[:2] for o in lvl.of_class("DecalRoad") for n in (o.get("nodes") or [])]
    if not pts:
        h, _, _, x0, y0, sq = lvl.terrain()
        n = h.shape[0]
        return x0 + (n - 1) * sq / 2, y0 + (n - 1) * sq / 2
    p = np.array(pts)
    return tuple(((p.min(0) + p.max(0)) / 2).tolist())


if __name__ == "__main__":
    main()
