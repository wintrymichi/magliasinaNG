"""A BeamNG shape (.cdae) as the levels and surfaces of a .tdm mesh."""
import os
import sys

import numpy as np

import axes

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "beamng", "pipeline"))
import cdae  # noqa: E402

PIX_K = 1000.0      # px of 1 m at 1 m, the camera the detail sizes were made for (optimize_level.PIX_K)
FARTHER = 2.0       # the game keeps every level longer than planned (view_dist.py); a guess between the plan and what was measured
NO_END_M = 6000.0   # a last level planned to be drawn this far has no end of its own: the tile's radius decides
KERB, KERB_M = "mp_kerb_stone", 300.0       # the kerb stones and faces of the pavements (stone_kerbs.py): less than a pixel high and wide from there on
RECENTRE_M = 1000.0  # vertices farther than this from their origin are moved to it


def levels(d):
    """[(size in px, [mesh, ...])] of the drawn levels of a decoded shape, finest first; empty ones left out."""
    det = np.frombuffer(d["details"][2], "<i4").reshape(-1, 13)
    size = np.frombuffer(d["details"][2], "<f4").reshape(-1, 13)[:, 3]
    objs = np.frombuffer(d["objects"][2], "<i4").reshape(-1, 6)
    out = []
    for i in np.argsort(-size, kind="stable"):
        k = int(det[i, 2])
        if size[i] <= 0:
            continue                                                                # collision
        ms = [d["meshes"][o[2] + k] for o in objs if k < o[1]]
        ms = [m for m in ms if m["type"] == 0 and m["indices"][0] > 3]              # a cut level keeps one empty triangle
        out.append((float(size[i]), ms))
    return out


def check_nodes(d):
    """The pipeline's shapes stand still at their origin; one with a moved node would come out in the wrong place."""
    rot = np.frombuffer(d["defaultRotations"][2], "<i2").reshape(-1, 4)
    if rot[:, :3].any() or np.frombuffer(d["defaultTranslations"][2], "<f4").any():
        raise ValueError("a shape with a moved node")


def convert(d, material, view_m=None, last_m=None):
    """(levels for tdm.encode, offset (3,) in Godot axes to add to the object's place). material(name) -> (name to write or
    None to leave the surface out, uses vertex colours). view_m: where the last level ends (a tile entry's v);
    last_m: 0 when the last level never ends, else the farthest it may."""
    check_nodes(d)
    names = [m["name"] for m in d["materials"]]
    lv = levels(d)
    lo, hi = np.array(d["bounds"][:3]), np.array(d["bounds"][3:])
    off = np.round((lo + hi) / 2) if np.abs([lo[:2], hi[:2]]).max() > RECENTRE_M else np.zeros(3)
    out = []
    for i, (size, meshes) in enumerate(lv):
        surfaces = {}
        for m in meshes:
            a = cdae.mesh_arrays(m)
            n = len(a["verts"])
            col = np.frombuffer(m["colors"][2], "u1").reshape(-1, 4) if m["colors"][0] == n else None
            for st, cnt, fl in a["primitives"]:
                if fl & cdae.PRIM_NO_MATERIAL or not cnt:
                    continue
                name, vcol = material(names[int(fl) & cdae.PRIM_MATERIAL_MASK])
                if name is None:
                    continue
                used, idx = np.unique(a["indices"][st:st + cnt], return_inverse=True)
                part = {"pos": axes.vec(a["verts"][used] - off), "index": idx,
                        "normal": axes.vec(a["norms"][used]) if len(a["norms"]) == n else None,
                        "uv": a["tverts"][used] if len(a["tverts"]) == n else None,
                        "uv2": a["tverts2"][used] if len(a["tverts2"]) == n else None,
                        "color": col[used] if vcol and col is not None else None}
                surfaces.setdefault((name,) + tuple(v is None for v in part.values()), []).append(part)
        done = []
        for key, parts in surfaces.items():
            base = np.cumsum([0] + [len(p["pos"]) for p in parts])
            s = {k: None if parts[0][k] is None else np.concatenate([p[k] for p in parts]) for k in parts[0]}
            s["index"] = np.concatenate([p["index"] + b for p, b in zip(parts, base)])
            done.append(dict(s, material=key[0]))
        end = d["radius"] * PIX_K / size * FARTHER
        if i == len(lv) - 1:
            if last_m:
                end = min(max(end, (view_m or 0) * FARTHER), last_m)
            else:
                end = 0.0 if last_m == 0 or end > NO_END_M else max(end, (view_m or 0) * FARTHER)
        out.append({"end_m": end, "surfaces": done})
    kerbs = {material(n)[0] for n in names if n.split("__")[0] == KERB} - {None}
    if kerbs and out and not 0 < out[-1]["end_m"] <= KERB_M:    # one level more: the pavements alone
        plain = [s for s in out[-1]["surfaces"] if s["material"] not in kerbs]
        out.append({"end_m": out[-1]["end_m"], "surfaces": plain})
        out[-2]["end_m"] = max(KERB_M, out[-3]["end_m"] if len(out) > 2 else 0)
    while out and not out[-1]["surfaces"]:          # drawn up to where the last level with something in it ends
        out.pop()
    return out, axes.vec(off)
