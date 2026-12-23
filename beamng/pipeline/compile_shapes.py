"""The level's shapes shipped compiled (.cdae), so the game does not convert 11 GB of Collada at every start (v3.2,
optimisation 7).

BeamNG 0.40 empties temp/levels/<level> at every start and converts every .dae the level loads into its binary
shape format again: v3.1.2 has 5,503 .dae, 10.85 GB of XML, and the conversion is most of its 8-10 minute cold load
and a large part of its RAM peak (the XML, the parsed document and the shape at once). A TSStatic takes a .cdae as
its shapeName directly. dae2cdae.py / cdae.py (from the Ticino branch, BeamNG.Earth MIT) write the file the game
writes into its cache for the same .dae.

This step, the very last one, compiles every .dae of the level that bng.write_dae wrote (one object, its detail
levels '<name>_a<size>'), points the level's json at the .cdae and removes the .dae. The terrain skin carries a
collision mesh of its own (lod.py: Colmesh-1 + collision-1); dae2cdae writes one object per shape, so a skin tile
becomes two shapes: x.cdae with the drawn levels (its TSStatic collides with nothing) and x_col.cdae, a collision-only
shape (cdae.encode collision_only: object "Colmesh", detail "Collision-1", as the Ticino collision cells that were
tested in the game) under a second TSStatic with the same transform and collisionType "Collision Mesh". The
materials of the collision triangles stay (rock and earth have their ground types).

Left as .dae: the forest items' shapes and the shapes with the game's files beside them (the far trees' imposters:
dae2cdae.forest_shapes / _has_companions), and anything dae2cdae refuses (listed in the report).
Idempotent: a level without .dae to compile is left as it is.

The checks and tools that read the level's meshes (check_level, render3d, every finishing step) read Collada only: so
the step runs only with MAGLIASO_CDAE=1, after check_level and right before package.py (nightly_build.yml), or on a
patched zip as its last step. A finishing step of build_level.py (FINISH), last;
alone: MAGLIASO_CDAE=1 python build_level.py --finish compile_shapes
"""
import json, os, re, time
import numpy as np
import bng
import cdae
import dae2cdae
import tilepool
from config import LEVEL_NAME

COL_NODE = "Colmesh-1"
COL_SUFFIX = "_col"


def split_collision(data):
    """(drawn shape as Collada bytes, collision (materials, positions, tris, tri_materials) or None)."""
    if COL_NODE.encode() not in data:
        return data, None
    g = re.search(rb'<geometry id="gc"[^>]*>(.*?)</geometry>', data, re.S)
    node = re.search(rb'<node id="%s" name="%s" type="NODE">.*?</node>' % (COL_NODE.encode(), COL_NODE.encode()),
                     data, re.S)
    if not g or not node:
        raise dae2cdae.Unsupported("collision mesh without its geometry")
    binds = dict(re.findall(rb'<instance_material symbol="([^"]+)" target="#([^"]+)"', node.group(0)))
    mat_name = {m.group(1): m.group(2).decode() for m in dae2cdae._MAT.finditer(data)}
    materials, mindex = [], {}
    mesh = dae2cdae._mesh(g.group(0), binds, mat_name, materials, mindex)
    drawn = data[:node.start()] + data[node.end():]
    drawn = drawn.replace(b'<node id="collision-1" name="collision-1" type="NODE"></node>', b"", 1)
    drawn = re.sub(rb'<geometry id="gc"[^>]*>.*?</geometry>(<!-- col [0-9.]+ -->)?', b"", drawn, count=1, flags=re.S)
    return drawn, (materials, mesh["positions"], mesh["tris"], mesh["tri_materials"])


def compile_one(src):
    """src (.dae path) -> (src, bytes of .cdae, bytes of _col.cdae or 0, None) or (src, None, None, reason)."""
    try:
        data = open(src, "rb").read()
        drawn, col = split_collision(data)
        out = dae2cdae.compile_bytes(drawn)
        ncol = 0
        if col is not None:
            mats, P, T, TM = col
            cbytes = cdae.encode(P, T, material=mats, tri_materials=TM, collision_only=True)
            dst = src[:-4] + COL_SUFFIX + ".cdae"
            with open(dst + ".tmp", "wb") as f:
                f.write(cbytes)
            os.replace(dst + ".tmp", dst)
            ncol = len(cbytes)
        dst = src[:-4] + ".cdae"
        with open(dst + ".tmp", "wb") as f:
            f.write(out)
        os.replace(dst + ".tmp", dst)
    except dae2cdae.Unsupported as e:
        return src, None, None, str(e)
    except Exception as e:                      # anything the parser lets through: the shape stays .dae
        return src, None, None, f"{type(e).__name__}: {e}"
    return src, len(out), ncol, None


def compile_shapes_step(root, report=None, workers=None):
    t0 = time.time()
    rep = {"compiled": 0, "with_collision": 0, "kept": 0, "refused": {}, "bytes_dae": 0, "bytes_cdae": 0}
    if os.environ.get("MAGLIASO_CDAE", "0") != "1":
        print("compile shapes: skipped (set MAGLIASO_CDAE=1, after check_level, to ship compiled shapes)", flush=True)
        return rep
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    level_dir = os.path.join(zi.root, *lv.split("/"))
    game = lambda n: "/" + n                      # zip name -> the game's path
    forest = dae2cdae.forest_shapes(level_dir)
    jobs, kept = [], []
    for n in zi.namelist():
        if not (n.startswith(lv + "/") and n.lower().endswith(".dae")):
            continue
        p = zi.path(n)
        rep["bytes_dae"] += os.path.getsize(p)
        if game(n).lower() in forest or dae2cdae._has_companions(p):
            kept.append(n)
        else:
            jobs.append(n)
    workers = workers or max(int(os.environ.get("PATCH_WORKERS", "2")), tilepool.workers())
    done, split = {}, set()
    for k, (src, nb, ncol, err) in enumerate(tilepool.pmap(compile_one, [zi.path(n) for n in jobs], workers, chunksize=4,
                                                           label="compile shapes", pickled=True)):
        n = jobs[k]
        if nb is None:
            rep["refused"][err] = rep["refused"].get(err, 0) + 1
            kept.append(n)
            continue
        done[game(n).lower()] = game(n)[:-4] + ".cdae"
        rep["bytes_cdae"] += nb + ncol
        if ncol:
            split.add(game(n).lower())
        if (k + 1) % 1000 == 0:
            print(f"compile shapes: {k + 1} of {len(jobs)} ({time.time() - t0:.0f} s)", flush=True)
    rep["compiled"], rep["with_collision"], rep["kept"] = len(done), len(split), len(kept)
    rep["kept_shapes"] = sorted(kept)[:50]
    # the level's json: the compiled shapes' references, and the skin's collision under a second TSStatic
    nref = 0
    for n in zi.namelist():
        if not (n.startswith(lv + "/") and n.endswith(".json")):
            continue
        text = zi.read(n).decode("utf-8")
        low = text.lower()
        if ".dae" not in low:
            continue
        if n.endswith("items.level.json") and any(k in low for k in split):
            lines, changed = [], False
            for line in text.splitlines():
                if not line.strip():
                    continue
                o = json.loads(line)
                sh = str(o.get("shapeName", ""))
                if o.get("class") == "TSStatic" and sh.lower() in done:
                    o["shapeName"] = done[sh.lower()]
                    nref += 1
                    changed = True
                    if sh.lower() in split:
                        c = dict(o, persistentId=bng.pid(), shapeName=done[sh.lower()][:-5] + COL_SUFFIX + ".cdae",
                                 collisionType="Collision Mesh")
                        c.pop("name", None)
                        o["collisionType"] = "None"
                        lines.append(json.dumps(o, separators=(",", ":")))
                        lines.append(json.dumps(c, separators=(",", ":")))
                        continue
                    lines.append(json.dumps(o, separators=(",", ":")))
                else:
                    lines.append(line)
            new = "\n".join(lines) + "\n"
        else:
            k = [0]

            def sub(m):
                v = done.get(m.group(1).lower())
                if v is None:
                    return m.group(0)
                k[0] += 1
                return f'"{v}"'
            new = dae2cdae._REF.sub(sub, text)
            nref += k[0]
        if new != text:
            p = zi.path(n)
            os.remove(p)                          # a new file: the level may be a hard-linked copy (cp -al)
            with open(p, "w", encoding="utf-8") as f:
                f.write(new)
    for g in done:
        p = os.path.join(zi.root, *g.lstrip("/").split("/"))
        if not os.path.exists(p):                 # names are matched in lower case: find the file's own spelling
            d, f = os.path.split(p)
            p = next((os.path.join(d, x) for x in os.listdir(d) if x.lower() == f.lower()), p)
        if os.path.exists(p):
            os.remove(p)
    rep["references"] = nref
    rep["seconds"] = round(time.time() - t0)
    print("compile shapes: %d shapes compiled (%d with a collision shape), %d left as .dae, %.2f GB of Collada -> "
          "%.2f GB, %d references (%d s)" % (rep["compiled"], rep["with_collision"], rep["kept"],
                                            rep["bytes_dae"] / 1e9, rep["bytes_cdae"] / 1e9, nref, rep["seconds"]),
          flush=True)
    if rep["refused"]:
        print("compile shapes: left as .dae:", json.dumps(rep["refused"]), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(rep, open(report, "w"), indent=1)
    return rep


if __name__ == "__main__":
    import sys
    compile_shapes_step(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
