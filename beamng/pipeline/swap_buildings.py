"""New hand-made buildings put into a level that is finished already, without building it again (2026-12-25, michi: "non
si può semplicemente dirgli di sostituire solo quegli edifici nuovi ... il resto rimane uguale").

A hand-made step (lugano, cadenazzo, the steps of the Malcantone) runs in the middle of the finishing chain, on Collada
shapes; about 40 steps follow it, for the whole zone: 1 h 50 min of them in Lugano west, 5 h with what comes before. Here
the step runs on the FINISHED level instead:

1. The compiled shapes near the step's places (zone_steps.PLACES + MARGIN) get a stand-in .dae each: the same vertices and
   triangles, every detail level a geometry, the materials under their plain names. The street objects that went into the forest
   (forest_props) stand there as objects again. The steps know nothing of all this: they find a level as in a build.
2. The hand-made step runs. What it takes out of a stand-in, or moves there, is then done to the compiled shape itself, by
   vertex numbers, in all its detail levels; every other shape keeps its bytes. A shape changed in another way is an error.
   The old paving under a new floor (stazioni_sotto.clear) is cut in the compiled shape itself afterwards.
3. The dressing (case_auto, catene: steps that come after the hand-made ones and leave their houses alone) of the walls that
   went goes too: a piece belongs to the nearest wall.
4. The new shapes alone go through the later steps that concern them (LATER), in a level of their own that holds nothing else,
   and come back compiled.

What a swap does not do: the ground, the AI roads and the paint are not worked out again (what the step itself writes of them
counts); a building made smaller than its last version leaves the gap of the old one, a street object taken out for it does not
come back. A step that builds with the walls of the old houses (pura_cantonale) cannot run here: it finds them without their
textures, and on a --redo not at all (an error). --redo plants a step's trees a second time (lugano_lago). Then the zone needs its
full build. Every new nightly or release round may still start with one.

On a level cut into tiles by perf_stream (the released Malcantone) the near shapes of stream/ take part in the same way; the
new shapes stay ordinary objects of the scene.

    python swap_buildings.py LEVELROOT --steps lugano_centro [--redo lugano_riforma ...] [--report x.json]

--steps: finish steps of build_level.FINISH, run in its order (zebra_photo and lines_orto, the paint of the roads, after them; dirt_roads, the invented brands (BRANDS), house_looks, calm_lines, round_greens, low_tubes, clean_ground, street_ground, piazze, stone_kerbs, traffic_lights and road_lamps, last). --redo: groups (art/shapes/<group> + props/<group>) a step made
before: they are taken out first, so that the step makes them again. LEVELROOT holds levels/; it is changed in place.
"""
import argparse, glob, importlib, json, os, re, shutil, sys, tempfile, time
import numpy as np
import shapely
import bng
import cdae
import zone_steps
from config import LEVEL_NAME, ZONE
from level_shapes import plain

MARGIN = 60.0            # m round the places of the step: the shapes and objects that get a stand-in
WALL_NEAR = 0.8          # m on plan between a piece of dressing and the wall it belongs to
DRESSING = ("buildings/case_auto", "buildings/catene")
NO_STAND_IN = re.compile(r"/(vineyards|terrain_skin|backdrop|water|trees|groundcover)/")
FAR, FAR_ROOF = "mp_far_blur", "bld_roof_far"
REDO_AREA = 0.7          # of the faces a group made again must have, or its step needed the old walls
PROXY = "swap_props"     # the group of the street objects taken out of the forest for the step
MARK = "<!-- swap_buildings stand-in -->"
FOREST_PROP = "prop_"
SHAPE_EXT = (".dae", ".cdae")


class SwapError(Exception):
    pass


def rows_of(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(ln) for ln in f if ln.strip()]


def put(path, data):
    """A new file in the place of the old one: the level may be a hard-linked copy."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "wb") as f:
        f.write(data)
    os.replace(path + ".tmp", path)


def put_rows(path, rows):
    put(path, "".join(json.dumps(o, separators=(",", ":")) + "\n" for o in rows).encode("utf-8"))


def items_files(lv):
    return sorted(glob.glob(f"{lv}/main/**/items.level.json", recursive=True))


def file_of(root, shape):
    return os.path.join(root, *str(shape).lstrip("/").split("/"))


# ------------------------------------------------------------------ the stand-ins
def head_bounds(path):
    """The box of a compiled shape, from the first bytes of the file."""
    with open(path, "rb") as f:
        b = f.read(65536)
    i = 8 + int.from_bytes(b[4:8], "little")
    for _ in range(5):                                       # smallest visible size and level, radii, centre
        _, i = cdae.unpack_one(b, i)
    box, _ = cdae.unpack_one(b, i)
    return np.array(box[:3], float), np.array(box[3:], float)


def level_meshes(d):
    """[[mesh numbers]] of a decoded shape: the finest detail first, then all the others in one list. A collision shape
    (x_col, perf_collision.py) has no drawn detail: its mesh comes first, the steps read only that one."""
    fin = {id(m) for m in cdae.finest_meshes(d)}
    solid = [k for k, m in enumerate(d["meshes"]) if m["type"] == 0 and m["verts"][0]]
    first = [k for k in solid if id(d["meshes"][k]) in fin]
    rest = [k for k in solid if k not in first]
    return [first, rest] if first else [rest, []]


def corners(d, ks):
    """(vertices, normals, triangles counter-clockwise, material number of each, first vertex and triangle of each mesh) of
    the meshes ks as one."""
    V, N, T, M, at = [], [], [], [], []
    nv = nt = 0
    for k in ks:
        a = cdae.mesh_arrays(d["meshes"][k])
        idx = a["indices"].astype(np.int64).reshape(-1, 3)[:, ::-1]
        mat = np.full(len(idx), -1, np.int64)
        for s, c, f in a["primitives"]:
            mat[s // 3:(s + c) // 3] = f & cdae.PRIM_MATERIAL_MASK
        at.append((k, nv, nt))
        V.append(a["verts"].astype(np.float64)), N.append(a["norms"]), T.append(idx + nv), M.append(mat)
        nv, nt = nv + len(a["verts"]), nt + len(idx)
    if not V:
        return np.zeros((0, 3)), np.zeros((0, 3)), np.zeros((0, 3), np.int64), np.zeros(0, np.int64), at
    return np.concatenate(V), np.concatenate(N), np.concatenate(T), np.concatenate(M), at


def named(d, V, T, M):
    """(material names of the stand-in, material number of each triangle). perf_far joined the far levels' roofs and walls into
    one material: what faces up there is called a roof again, or a step that keeps roofs would take them from the far view."""
    names = [bng.escape(plain(m["name"])) for m in d["materials"]] + ["none", FAR_ROOF]
    n = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    up = n[:, 2] > 0.35 * np.linalg.norm(n, axis=1)
    M = np.where(M < 0, len(names) - 2, M)
    return names, np.where(up & np.isin(M, [k for k, x in enumerate(names) if x == FAR]), len(names) - 1, M)


def _text(A, form):
    return " ".join([form] * A.size) % tuple(A.ravel().tolist()) if A.size else ""


def _geometry(gid, V, N, T, M, names):
    tri = []
    for k in np.unique(M):
        t = T[M == k].ravel()
        tri.append(f'<triangles material="{names[k]}-mat" count="{len(t) // 3}">'
                   f'<input semantic="VERTEX" source="#{gid}-v" offset="0"/><input semantic="NORMAL" source="#{gid}-n" offset="1"/>'
                   f'<input semantic="TEXCOORD" source="#{gid}-t" offset="2" set="0"/>'
                   f'<p>{_text(np.repeat(t, 3), "%d")}</p></triangles>')
    n = len(V)

    def source(key, A, form, names_):
        p = "".join(f'<param name="{q}" type="float"/>' for q in names_)
        return (f'<source id="{gid}-{key}"><float_array id="{gid}-{key}a" count="{A.size}">{_text(A, form)}</float_array>'
                f'<technique_common><accessor source="#{gid}-{key}a" count="{n}" stride="{len(names_)}">{p}</accessor>'
                f'</technique_common></source>')
    return (f'<geometry id="{gid}" name="{gid}"><mesh>{source("p", V, "%.4f", "XYZ")}{source("n", np.asarray(N), "%.3f", "XYZ")}'
            f'{source("t", np.zeros((n, 2)), "%d", "ST")}<vertices id="{gid}-v"><input semantic="POSITION" source="#{gid}-p"/>'
            f'</vertices>{"".join(tri)}</mesh></geometry>')


def stand_in(d):
    """The Collada text of a decoded shape: geometry g is its finest detail (what the steps read), g1 all the others."""
    names, geoms = ["none"], []
    for gid, ks in zip(("g", "g1"), level_meshes(d)):
        V, N, T, M, _ = corners(d, ks)
        names, M = named(d, V, T, M)
        if len(T) or gid == "g":
            geoms.append(_geometry(gid, V, N, T, M, names))
    mats = "".join(f'<material id="{m}-mat" name="{m}"><instance_effect url="#{m}-fx"/></material>'
                   for m in sorted(set(names)))
    return (f'<?xml version="1.0" encoding="utf-8"?>\n<COLLADA version="1.4.1">{MARK}'
            f'<library_materials>{mats}</library_materials><library_geometries>{"".join(geoms)}</library_geometries>'
            '<library_visual_scenes><visual_scene id="Scene" name="Scene"><node id="base00" name="base00" type="NODE">'
            '<node id="s_a2" name="s_a2" type="NODE"><instance_geometry url="#g" name="s_a2"></instance_geometry></node></node>'
            '</visual_scene></library_visual_scenes><scene><instance_visual_scene url="#Scene"/></scene></COLLADA>')


def read_back(text, gid):
    """(vertices, {material: triangles}) of geometry gid of a stand-in after a step; None when it is gone."""
    g = re.search(rf'<geometry id="{gid}".*?</geometry>', text, re.S)
    if g is None:
        return None
    g = g.group(0)
    V = np.array(re.search(rf'<float_array id="{gid}-pa"[^>]*>([^<]*)<', g).group(1).split(), np.float64).reshape(-1, 3)
    tris = {}
    for m in re.finditer(r'<triangles material="([^"]*)-mat" count="\d+">(.*?)<p>([^<]*)</p>', g, re.S):
        idx = np.array(m.group(3).split(), np.int64).reshape(-1, m.group(2).count("<input"))
        tris.setdefault(m.group(1), []).append(idx[:, 0].reshape(-1, 3))
    return V, {k: np.concatenate(v) for k, v in tris.items()}


def _key(T, n):
    return (T[:, 0] * n + T[:, 1]) * n + T[:, 2]


def carry_over(d, text, name="shape"):
    """What a step did to the stand-in `text` done to the decoded shape d. Returns (triangles taken out, vertices moved, the
    finest detail's triangles that went and that stayed, as (k, 3, 3) with the vertices of before)."""
    if MARK not in text:
        raise SwapError(f"{name}: the step wrote this shape anew, not only took pieces out of it")
    ngone = nmoved = 0
    out = np.zeros((0, 3, 3)), np.zeros((0, 3, 3))
    shift = None
    for gid, ks in zip(("g", "g1"), level_meshes(d)):
        V, _, T, M, at = corners(d, ks)
        if not len(T):
            continue
        names, M = named(d, V, T, M)
        back = read_back(text, gid)
        V1, tris = back if back is not None else (V, {})
        if len(V1) != len(V):
            raise SwapError(f"{name}: {len(V1)} vertices for {len(V)}")
        keep = np.zeros(len(T), bool)
        for nm, t in tris.items():
            of = np.isin(M, [k for k, x in enumerate(names) if x == nm])
            now = np.isin(_key(T, len(V)), _key(t, len(V))) & of
            if now.sum() != len(t):
                raise SwapError(f"{name}: triangles of {nm} that the shape does not have")
            keep |= now
        step = np.where(np.abs(V1 - V) > 2e-4, V1 - V, 0.0)
        if gid == "g":
            moved = np.flatnonzero(np.abs(step).max(1) > 0)
            if len(moved):
                from scipy.spatial import cKDTree
                shift = cKDTree(V[moved]), step[moved]
            out = V[T[~keep]], V[T[keep]]
        elif shift is not None:                              # the steps move only what they read, the finest detail
            dist, j = shift[0].query(V, distance_upper_bound=0.05)
            hit = np.isfinite(dist)
            step[hit] = shift[1][j[hit]]
        ngone += int((~keep).sum())
        nmoved += int((np.abs(step).max(1) > 0).sum())
        ends = [q[1:] for q in at[1:]] + [(len(V), len(T))]
        for (k, v0, t0), (v1, t1) in zip(at, ends):
            _change(d, k, step[v0:v1], ~keep[t0:t1])
    return ngone, nmoved, out


def _change(d, k, step, gone):
    """Mesh k of d with its vertices moved by step and without the triangles gone."""
    from perf_joints import drop
    m = d["meshes"][k]
    if np.any(step):
        P = cdae.mesh_arrays(m)["verts"] + step.astype(np.float32)
        m["verts"] = (*m["verts"][:2], P.astype("<f4").tobytes())
        for o in (m, d):                                     # the box may only grow: no detail switch moves
            o["bounds"] = [float(v) for v in np.r_[np.minimum(o["bounds"][:3], P.min(0)), np.maximum(o["bounds"][3:], P.max(0))]]
    if gone.all():
        d["meshes"][k] = {"type": 4}                         # the engine's own empty mesh
    elif gone.any():
        drop(m, gone)


def empty(d):
    return not any(m["type"] == 0 for m in d["meshes"])


# ------------------------------------------------------------------ the level made ready for the step, and back
class Level:
    """The finished level: ready() before the hand-made step, back() after it."""

    def __init__(self, root, boxes):
        self.root = os.path.abspath(root)
        self.lv = os.path.join(self.root, "levels", LEVEL_NAME)
        self.area = shapely.union_all([shapely.box(*b).buffer(MARGIN, join_style="mitre") for b in boxes])
        self.stand = {}                                      # stand-in path -> (compiled path, its text)
        self.streamed = {}                                   # id of a row made for a tile's shape -> (tile, entry, shape)
        self.loose = {}                                      # id of a row made for a forest item -> (file, line)
        self.rows = {}                                       # items file -> its rows as they were

    def near(self, o, path):
        if any(abs(v) > 1e-6 for v in (o.get("rotationMatrix") or [1, 0, 0, 0, 1, 0, 0, 0, 1])[1:4]):
            return False                                     # the steps leave a turned shape alone
        s = np.asarray(o.get("scale") or [1, 1, 1], float).ravel()
        if np.abs(s - 1).max() > 1e-6:
            return False
        lo, hi = head_bounds(path)
        p = np.asarray(o.get("position", [0, 0, 0]), float)
        return self.area.intersects(shapely.box(*(lo + p)[:2], *(hi + p)[:2]))

    def ready(self):
        import tilepool
        files = {f: rows_of(f) for f in items_files(self.lv)}
        self.rows = {f: rows_of(f) for f in files}
        self.lists = {f: open(f, "rb").read() for f in files}
        self._stream_rows(files)
        use = {}
        for f, rows in files.items():
            for o in rows:
                s = str(o.get("shapeName", ""))
                if o.get("class") == "TSStatic" and s.endswith(".cdae"):
                    use.setdefault(s, []).append((f, o))
        jobs = []
        for s, at in sorted(use.items()):
            p = file_of(self.root, s)
            if len(at) == 1 and not NO_STAND_IN.search(s) and os.path.exists(p) and self.near(at[0][1], p):
                jobs.append((p, at[0]))
        texts = tilepool.pmap(_stand_in_file, [p for p, _ in jobs], tilepool.workers(), chunksize=2, label="stand-ins")
        for (p, (f, o)), t in zip(jobs, texts):
            q = p[:-5] + ".dae"
            put(q, t.encode("utf-8"))
            self.stand[q] = p, t
            o["shapeName"] = o["shapeName"][:-5] + ".dae"
        self._forest_rows(files)
        # the steps read every shape of a group as Collada: the compiled ones far away are not in the lists meanwhile.
        # The tunnels stay in: airolo_portale fits a portal to their mouths, no other step looks at them
        for f, rows in files.items():
            # (the rivers stay: a step that takes a piece out of one edits the compiled shape itself, lavertezzo_gola.old_river)
            put_rows(f, [o for o in rows if not str(o.get("shapeName", "")).endswith(".cdae")
                         or "/shapes/water/" in o["shapeName"] or "/tunnels/" in o["shapeName"]])
        print(f"swap: {len(self.stand)} shapes with a stand-in, {len(self.streamed)} of the stream, {len(self.loose)} street "
              "objects", flush=True)

    def _stream_rows(self, files):
        """The near shapes of a level cut into tiles (perf_stream) as rows of their group, for the time of the step."""
        import level_shapes as ls
        tiles = sorted(glob.glob(f"{self.lv}/stream/t_*.json"))
        if not tiles:
            return
        lv = f"levels/{LEVEL_NAME}"
        group = {o["name"]: f for f, rows in files.items() for o in rows if o.get("name") and o.get("class") == "TSStatic"}
        for t in tiles:
            for k, e in enumerate(json.load(open(t, encoding="utf-8"))):
                for s in (e["s"] if isinstance(e["s"], list) else [e["s"]]):
                    p = file_of(self.root, s)
                    o = {"class": "TSStatic", "position": e.get("p", [0, 0, 0]), "shapeName": s, "persistentId": bng.pid()}
                    if e.get("m"):
                        o["rotationMatrix"] = e["m"]
                    if e.get("k"):
                        o["scale"] = e["k"]
                    if not s.endswith(".cdae") or not os.path.exists(p) or not self.near(o, p):
                        continue
                    f = group.get(e.get("n")) or os.path.join(
                        self.lv, "main", "MissionGroup", *ls.group_of(s.lstrip("/"), lv).split("/"), "items.level.json")
                    if f not in files:
                        continue
                    files[f].append(o)
                    self.streamed[o["persistentId"]] = t, k, s

    def _forest_rows(self, files):
        """The street objects that forest_props made forest items, as objects again."""
        mf = f"{self.lv}/art/forest/managedItemData.json"
        types = json.load(open(mf, encoding="utf-8")) if os.path.exists(mf) else {}
        rows = []
        for f in sorted(glob.glob(f"{self.lv}/forest/{FOREST_PROP}*.forest4.json")):
            for line in open(f, encoding="utf-8"):
                if not line.strip():
                    continue
                e = json.loads(line)
                if e["type"] not in types or not shapely.contains_xy(self.area, *e["pos"][:2]):
                    continue
                o = {"class": "TSStatic", "persistentId": bng.pid(), "__parent": PROXY, "position": e["pos"],
                     "rotationMatrix": e["rotationMatrix"], "scale": [e["scale"]] * 3, "shapeName": types[e["type"]]["shapeFile"],
                     "collisionType": "Visible Mesh Final"}
                rows.append(o)
                self.loose[o["persistentId"]] = f, line
        if rows:
            f = f"{self.lv}/main/MissionGroup/props/{PROXY}/items.level.json"
            files[f] = rows

    def back(self):
        """The compiled shapes with what the step did; the rows as they were. Returns (report, walls gone, walls kept)."""
        rep = {"changed": {}, "emptied": [], "street_objects_gone": 0}
        wall = [], []
        drop_files, seen = set(), set()
        files = {f: rows_of(f) for f in items_files(self.lv)}
        for rows in files.values():
            seen |= {o.get("persistentId") for o in rows}
        for q, (p, was) in self.stand.items():
            text = open(q, encoding="utf-8").read() if os.path.exists(q) else None
            if os.path.exists(q):
                os.remove(q)
            is_wall = re.search(r"/buildings/bld_[^/]*(?<!_col)\.cdae$", p.replace(os.sep, "/"))
            if text == was and not is_wall:
                continue
            d = cdae.read(p)
            gone, moved, (a, b) = carry_over(d, text if text is not None else MARK, os.path.basename(p))
            if is_wall:
                at = self.at[p]
                wall[0].append(a + at), wall[1].append(b + at)
            if not gone and not moved:
                continue
            rep["changed"][os.path.relpath(p, self.lv).replace(os.sep, "/")] = [gone, moved]
            if empty(d):
                drop_files.add(p)
                rep["emptied"].append(os.path.relpath(p, self.lv).replace(os.sep, "/"))
            else:
                put(p, cdae.encode_raw(d))
        self._stream_back(drop_files)
        for f in sorted(set(files) | set(self.rows)):
            if os.path.basename(os.path.dirname(f)) == PROXY:
                shutil.rmtree(os.path.dirname(f), ignore_errors=True)
                continue
            rows = self._merged(self.rows.get(f, []), files.get(f, []), drop_files)
            if rows == self.rows.get(f):
                put(f, self.lists[f])                        # as it was, to the byte
            else:
                put_rows(f, rows)
        gone = {i for i in self.loose if i not in seen}
        by = {}
        for i in gone:
            by.setdefault(self.loose[i][0], []).append(self.loose[i][1])
        for f, lines in by.items():
            if not os.path.exists(f):
                continue
            left = open(f, encoding="utf-8").readlines()
            for ln in lines:
                if ln in left:                               # some steps take plants and objects out of the forest themselves
                    left.remove(ln)
            put(f, "".join(left).encode("utf-8"))
        rep["street_objects_gone"] = len(gone)
        for p in drop_files:
            if os.path.exists(p):
                os.remove(p)
        none = np.zeros((0, 3, 3))
        return rep, np.concatenate(wall[0] or [none]), np.concatenate(wall[1] or [none])

    def forget_missing(self, shapes):
        """The rows of the shapes that a cut left without a triangle go."""
        lost = {file_of(self.root, s) for s in shapes if not os.path.exists(file_of(self.root, s))}
        if not lost:
            return
        self._stream_back(lost)
        for f in items_files(self.lv):
            rows = rows_of(f)
            left = [o for o in rows if file_of(self.root, o.get("shapeName", "")) not in lost]
            if len(left) < len(rows):
                put_rows(f, left)

    def _merged(self, old, now, drop_files):
        """The rows of a list after the step: the old ones in their order, without those the step took out, then the new."""
        by = {o["persistentId"]: o for o in now if o.get("persistentId")}
        ids = {o.get("persistentId") for o in old}
        out = []
        for o in old:
            p = file_of(self.root, o.get("shapeName", ""))
            stood = p[:-5] + ".dae" in self.stand
            if p.endswith(".cdae") and not stood:            # was not in the list the step saw
                out.append(o)
                continue
            n = by.get(o.get("persistentId")) if o.get("persistentId") else o
            if n is None or p in drop_files:
                continue
            out.append(dict(n, shapeName=o["shapeName"]) if stood else n)
        return out + [o for o in now if o.get("persistentId") and o["persistentId"] not in ids | self.streamed.keys()]

    def _stream_back(self, drop_files):
        """The tiles without the shapes that have nothing left."""
        if self.streamed:
            stream_drop(self.lv, lambda s: file_of(self.root, s) in drop_files)

    @property
    def at(self):
        """{compiled path: position} of the shapes with a stand-in."""
        if not hasattr(self, "_at"):
            self._at = {}
            for f in items_files(self.lv):
                for o in rows_of(f):
                    q = file_of(self.root, o.get("shapeName", ""))
                    if q in self.stand:
                        self._at[self.stand[q][0]] = np.asarray(o.get("position", [0, 0, 0]), float)
        return self._at


def _stand_in_file(path):
    return stand_in(cdae.read(path))


# ------------------------------------------------------------------ the dressing of the walls that went
def undress(level, gone, kept):
    """The pieces of case_auto and catene that belong to a wall taken out go. Returns {shape: triangles}."""
    from case_auto import components
    up = lambda t: t[np.ptp(t[:, :, 2], axis=1) > 0.4]
    gone, kept = up(gone), up(kept)
    if not len(gone):
        return {}
    plan = lambda t: shapely.linestrings(t[:, [0, 1, 2, 0], :2])
    tg = shapely.STRtree(plan(gone))
    reach = shapely.box(*shapely.total_bounds(tg.geometries)).buffer(5)
    kept = kept[shapely.intersects(reach, plan(kept))] if len(kept) else kept
    tk = shapely.STRtree(plan(kept)) if len(kept) else None
    out, emptied = {}, set()
    for p, pos in level.at.items():
        if not any(f"/{g}/" in p.replace(os.sep, "/") for g in DRESSING) or not os.path.exists(p):
            continue
        d, n = cdae.read(p), 0
        for k, m in enumerate(d["meshes"]):
            if m["type"] != 0 or not m["verts"][0]:
                continue
            V, _, T, _, _ = corners(d, [k])
            W = V[T] + pos
            lab = components(W)
            size = np.bincount(lab)
            pts = shapely.points(np.stack([np.bincount(lab, W[:, :, c].mean(1)) / size for c in (0, 1)], 1))
            far, near = np.full(len(pts), np.inf), np.full(len(pts), np.inf)
            for tree_, dist in ((tg, far), (tk, near)):
                if tree_ is not None:
                    i, dd = tree_.query_nearest(pts, max_distance=WALL_NEAR, return_distance=True, all_matches=False)
                    dist[i[0]] = dd
            bad = np.isfinite(far) & (far < near)
            if bad.any():
                n += int(bad[lab].sum())
                _change(d, k, np.zeros((len(V), 3)), bad[lab])
        if n:
            out[os.path.relpath(p, level.lv).replace(os.sep, "/")] = n
            if empty(d):
                os.remove(p)
                emptied.add(p)
            else:
                put(p, cdae.encode_raw(d))
    if emptied:
        for f in items_files(level.lv):
            rows = rows_of(f)
            left = [o for o in rows if file_of(level.root, o.get("shapeName", "")) not in emptied]
            if len(left) != len(rows):
                put_rows(f, left)
        stream_drop(level.lv, lambda s: file_of(level.root, s) in emptied)
    return out


# ------------------------------------------------------------------ the new shapes on their own
def _edge_strips(root):
    import perf_edges
    perf_edges.edge_strips(os.path.join(root, "levels", LEVEL_NAME), {})


def _clean(root):
    """perf_clean's work on shapes and materials, without what it does to the ground and the forest: faces drawn twice, equal
    pictures, materials and pictures nothing uses."""
    import collections
    import hashlib
    from concurrent.futures import ProcessPoolExecutor
    import perf_clean as pc
    import tilepool
    lv = os.path.join(root, "levels", LEVEL_NAME)
    st, notes = collections.Counter(), []
    statics = [o for f in items_files(lv) for o in rows_of(f) if o.get("class") == "TSStatic"]
    shapes = sorted(glob.glob(f"{lv}/art/shapes/**/*.cdae", recursive=True))
    old = pc.read_materials(lv)
    M = {f: dict(m) for f, m in pc.same_textures(lv, old, st).items()}
    used_in = collections.defaultdict(set)
    for p in shapes:
        for m in cdae.read(p)["materials"]:
            used_in[m["name"]].add(os.path.basename(os.path.dirname(p)))
    rename = pc.one_name_each(lv, M, used_in, st, notes)
    defs = {k: o for m in M.values() for k, o in m.items() if o.get("class") == "Material"}
    canon = {k: hashlib.md5(pc.body(o).encode()).hexdigest() for k, o in defs.items() if not o.get("translucent")}
    with ProcessPoolExecutor(max(1, tilepool.workers()), initializer=pc._init, initargs=(canon, rename)) as ex:
        for _, n in ex.map(pc.clean_shape, shapes):
            st.update(n)
        pc.between_shapes(lv, statics, ex, st)
    used = {m["name"] for p in shapes for m in cdae.read(p)["materials"]}
    pc.write_materials(M, old)
    pc.drop_unused(lv, M, used, st, notes)
    pc.write_materials(M, pc.read_materials(lv))
    print("clean:", dict(st), flush=True)


def _step(mod, fn, **kw):
    return lambda root: getattr(importlib.import_module(mod), fn)(root, **kw)


# the steps after the hand-made ones that change a hand-made shape or its materials, in the order of build_level.FINISH.
# Left out: what works on the level's own tiles (perf_collision, perf_joints, perf_trim, perf_hidden, perf_models, perf_far),
# on the ground, the roads and the forest.
LATER = [
    ("opacity_maps", _step("opacity_maps", "opacity_maps_step")),
    ("lod", _step("lod", "lod_step")),
    ("game_paths", _step("game_paths", "game_paths_step")),
    ("compile_shapes", _step("compile_shapes", "compile_shapes_step")),
    ("roofs_two_sided", _step("roofs_two_sided", "roofs_two_sided_step")),
    ("perf_clean", _clean),
    ("perf_edges", _edge_strips),
    ("perf_distance", _step("perf_distance", "distance_step")),
    ("zone_names", _step("zone_names", "zone_names_step")),
]


def tree(lv):
    return {os.path.relpath(os.path.join(dp, f), lv).replace(os.sep, "/") for dp, _, fs in os.walk(lv) for f in fs}


def finish_new(level, before):
    """The files the step added (not in `before`) through LATER, in a level that holds only them. Returns their names."""
    lv = level.lv
    fresh = sorted(tree(lv) - before - {os.path.relpath(q, lv).replace(os.sep, "/") for q in level.stand})
    shapes = {f"/levels/{LEVEL_NAME}/{n}" for n in fresh if n.endswith(".dae")}
    planted = set()
    mf = f"{lv}/art/forest/managedItemData.json"
    if os.path.exists(mf):
        planted = {str(t.get("shapeFile", "")).lower() for t in json.load(open(mf, encoding="utf-8")).values()}
    shapes = {s for s in shapes if s.lower() not in planted}
    if not shapes:
        return []
    side = tempfile.mkdtemp(prefix=".swap_", dir=level.root)
    try:
        sl = os.path.join(side, "levels", LEVEL_NAME)
        moved = {}                                           # items file -> the rows that stay in the level
        for f in items_files(lv):
            rows = rows_of(f)
            mine = [o for o in rows if o.get("class") == "TSStatic" and o.get("shapeName") in shapes]
            if mine:
                moved[f] = [o for o in rows if o not in mine]
                put_rows(os.path.join(sl, os.path.relpath(f, lv)), mine)
        ground = f"{lv}/main/MissionGroup/level_objects/terrain/items.level.json"
        put(os.path.join(sl, os.path.relpath(ground, lv)), open(ground, "rb").read())
        for n in ("theTerrain.ter", "theTerrain.terrain.json", "info.json"):
            if os.path.exists(f"{lv}/{n}"):
                os.link(f"{lv}/{n}", os.path.join(sl, n))
        dirs = {os.path.dirname(s)[len(f"/levels/{LEVEL_NAME}/"):] for s in shapes}
        mine = [n for n in fresh if f"/levels/{LEVEL_NAME}/{n}" in shapes or
                (n.startswith("art/") and not n.startswith("art/forest/") and os.path.dirname(n) in dirs)]
        for n in mine:
            put(os.path.join(sl, n), open(f"{lv}/{n}", "rb").read())
        given = tree(sl) - set(mine)
        os.environ["MAGLIASO_CDAE"] = "1"
        for name, fn in LATER:
            if name in zone_steps.ZONE_ONLY and not ZONE:
                continue
            print(f"== swap: {name} on the new shapes", flush=True)
            fn(side)
        made = tree(sl)
        for n in mine:
            os.remove(f"{lv}/{n}")
        for f, rows in moved.items():
            now = os.path.join(sl, os.path.relpath(f, lv))
            put_rows(f, rows + (rows_of(now) if os.path.exists(now) else []))
        out = sorted(n for n in made - given if n.startswith("art/") and not re.fullmatch(r"art/perf_[a-z]+\.json", n))
        for n in out:
            if os.path.exists(f"{lv}/{n}"):
                raise SwapError(f"{n}: the level has a file of this name already")
            put(f"{lv}/{n}", open(os.path.join(sl, n), "rb").read())
        return out
    finally:
        shutil.rmtree(side, ignore_errors=True)


def link_materials(level, names):
    """The new shapes' materials that only the level itself defines, under the name it gave them (zone_names). Returns those
    nobody defines."""
    have = set()
    for p in glob.glob(f"{level.lv}/**/*materials.json", recursive=True):
        for k, m in json.load(open(p, encoding="utf-8")).items():
            have.add(m.get("mapTo") or m.get("name") or k)
    alias = {}
    for n in sorted(have):
        alias.setdefault(plain(n), n)
    missing = set()
    for n in names:
        if not n.endswith(".cdae"):
            continue
        d, hit = cdae.read(f"{level.lv}/{n}"), False
        for m in d["materials"]:
            if m["name"] not in have:
                if m["name"] in alias:
                    m["name"], hit = alias[m["name"]], True
                else:
                    missing.add(m["name"])
        if hit:
            put(f"{level.lv}/{n}", cdae.encode_raw(d))
    return sorted(missing)


# ------------------------------------------------------------------ the whole
def stream_drop(lv, out):
    """The tiles of a streamed level (perf_stream) without the shapes for which out(shapeName) is true, and their counts."""
    n = 0
    for t in sorted(glob.glob(f"{lv}/stream/t_*.json")):
        old, new = json.load(open(t, encoding="utf-8")), []
        for e in old:
            ss = e["s"] if isinstance(e["s"], list) else [e["s"]]
            left = [s for s in ss if not out(s)]
            if len(left) < len(ss):
                n += len(ss) - len(left)
                if not left:
                    continue
                e = dict(e, s=left if isinstance(e["s"], list) else left[0])
            new.append(e)
        if new != old:
            put(t, json.dumps(new, separators=(",", ":")).encode("utf-8"))
            f = f"{lv}/stream/index.json"
            idx = json.load(open(f, encoding="utf-8"))
            idx["tiles"][os.path.basename(t)[2:-5]] = len(new)
            idx["objects"] = sum(idx["tiles"].values())
            put(f, json.dumps(idx, separators=(",", ":")).encode("utf-8"))
    return n


def area_of(lv, group):
    """Square metres of the finest detail of a group's shapes."""
    a = 0.0
    for p in glob.glob(f"{lv}/art/shapes/{group}/*.cdae"):
        if not p.endswith("_far.cdae"):                      # the far half of a streamed shape shows the same faces again
            d = cdae.read(p)
            V, _, T, _, _ = corners(d, level_meshes(d)[0])
            a += float(np.linalg.norm(np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]), axis=1).sum()) / 2
    return a


def _roads(lv):
    return {f: open(f, "rb").read() for f in sorted(glob.glob(f"{lv}/main/MissionGroup/AIRoads/**/*.json", recursive=True))
            + [f"{lv}/semafori_a_mano.json"] if os.path.exists(f)}


def _facilities(lv):
    return {f: json.load(open(f, encoding="utf-8"))
            for f in sorted(glob.glob(f"{lv}/*.sites.json") + glob.glob(f"{lv}/facilities/*.facilities.json"))}


def one_each(lv, was):
    """The petrol stations of a step that ran a second time are in the lists twice: the new entry stays."""
    for f, d in _facilities(lv).items():
        old = was.get(f, {})
        for k, v in d.items():
            n = len(old.get(k, [])) if isinstance(v, list) else 0
            if not n or v[:n] != old[k] or len(v) == n:
                continue
            new = {e["name"] for e in v[n:] if isinstance(e, dict) and e.get("name")}
            d[k] = [e for e in v[:n] if not (isinstance(e, dict) and e.get("name") in new)] + v[n:]
        put(f, json.dumps(d, indent=1).encode("utf-8")) if d != old else None


def take_out(lv, group):
    """A hand-made group of an earlier build out of the level: its shapes (the streamed ones too), its objects and its line in
    the scene. Its pictures that other materials show stay, under another name: the step writes its own again."""
    if not re.fullmatch(r"[a-z][a-z0-9_]*", group):
        raise SwapError(f"--redo {group}: not a name of a group")
    shapes, items = f"{lv}/art/shapes/{group}", f"{lv}/main/MissionGroup/props/{group}"
    if not os.path.isdir(shapes) or not os.path.isdir(items):
        raise SwapError(f"--redo {group}: the level has no hand-made group of this name")
    own = set()
    for f in glob.glob(f"{shapes}/*.materials.json"):
        own |= set(json.load(open(f, encoding="utf-8")))
    others = {m["name"] for p in glob.glob(f"{lv}/art/shapes/**/*.cdae", recursive=True) if os.path.dirname(p) != shapes
              for m in cdae.read(p)["materials"]}
    if own & others:
        raise SwapError(f"--redo {group}: other shapes use its materials {sorted(own & others)[:5]}")
    ref = re.compile(rf"(/art/shapes/{group}/)([^\"/]+?)((?:\.data|\.color|\.normal)?\.(?:png|dds|jpg))")
    keep = set()
    for f in glob.glob(f"{lv}/art/**/*.materials.json", recursive=True):
        text = open(f, encoding="utf-8").read()
        if os.path.dirname(f) == shapes or f"/art/shapes/{group}/" not in text:
            continue
        keep |= {(m[2] + m[3], m[2] + "_old" + m[3]) for m in ref.finditer(text)}
        put(f, ref.sub(r"\1\2_old\3", text).encode("utf-8"))
    for f in glob.glob(f"{shapes}/*"):
        new = [b for a, b in keep if a == os.path.basename(f)]
        if new:
            os.replace(f, f"{shapes}/{new[0]}")
        else:
            os.remove(f)
    if not os.listdir(shapes):
        os.rmdir(shapes)
    shutil.rmtree(items)
    f = f"{lv}/main/MissionGroup/props/items.level.json"
    put_rows(f, [o for o in rows_of(f) if o.get("name") != group])
    stream_drop(lv, lambda s: f"/art/shapes/{group}/" in s)


def swap(root, steps, redo=(), report=None):
    import build_level as bl
    import finish_guard as fg
    import forest_props
    import stazioni_sotto
    t0 = time.time()
    finish = {f[0]: f for f in bl.FINISH}
    todo = [n for n in finish if n in steps]
    if len(todo) != len(set(steps)):
        raise SwapError(f"no finish step {' '.join(sorted(set(steps) - set(finish)))}")
    boxes = []
    for n in todo:
        if n not in zone_steps.PLACES:
            raise SwapError(f"{n}: not a hand-made step with places of its own (zone_steps.PLACES)")
        if zone_steps.skip(n):
            raise SwapError(f"{n}: {zone_steps.skip(n)}")
        boxes += [b for b in zone_steps.PLACES[n] if zone_steps.here(*b, r=zone_steps.NEAR)]
    lv = os.path.join(root, "levels", LEVEL_NAME)
    areas, sites = {g: area_of(lv, g) for g in redo}, _facilities(lv)
    roads = _roads(lv)
    reg = fg.load(lv) or fg.new(LEVEL_NAME, "swap_buildings on a level without a record", before_unknown=True)
    for g in redo:
        take_out(lv, g)
    level = Level(root, boxes)
    before = tree(lv)
    level.ready()
    level.at                                                 # the places, before the step takes rows out
    rep = {"steps": todo, "redo": list(redo), "seconds": {}}
    stazioni_sotto.PUT_OFF = []
    for n in todo:
        _, mod, fn, kw = finish[n]
        t1 = time.time()
        print(f"== swap: {n}", flush=True)
        kw = {"report": report.replace(".json", f"_{n}.json")} if report and kw.get("report") else {}
        getattr(importlib.import_module(mod), fn)(root, **kw)
        rep["seconds"][n] = round(time.time() - t1)
    names = finish_new(level, before)
    one_each(lv, sites)
    rep["roads_changed"] = _roads(lv) != roads
    if rep["roads_changed"]:
        print(f"::warning title={LEVEL_NAME} {' '.join(todo)}::the step changed the AI roads or placed traffic lights: the AI graph "
              "and the working lights are made only by a full build", flush=True)
    for g, a in areas.items():
        if area_of(lv, g) < REDO_AREA * a:
            raise SwapError(f"--redo {g}: {area_of(lv, g):.0f} m2 of faces come back for {a:.0f}: the step builds with the walls "
                            "of the old houses, which are gone from a finished level; this one needs the full build")
    got, gone, kept = level.back()
    rep.update(got)
    rep["cut"] = stazioni_sotto.cut_put_off(root)            # the old paving under the new floors
    stazioni_sotto.PUT_OFF = None
    level.forget_missing(rep["cut"])
    print(f"swap: old surfaces cut under the new floors {rep['cut']}", flush=True)
    rep["undressed"] = undress(level, gone, kept)
    forest_props.forest_props_step(root)
    if not names and not rep["changed"]:
        raise SwapError("the steps changed nothing: the level has them already (--redo <group> makes one again)")
    rep["new_files"] = names
    rep["missing_materials"] = link_materials(level, names)
    if rep["missing_materials"]:
        raise SwapError(f"materials nobody defines: {rep['missing_materials']}")
    for n in todo:
        fg.mark(reg, n, "done", note="swapped in on the finished level (swap_buildings.py)")
    fg.save(lv, reg)
    rep["seconds"]["all"] = round(time.time() - t0)
    if report:
        put(os.path.abspath(report), json.dumps(rep, indent=1).encode("utf-8"))
    print("swap: %d shapes of the level changed, %d emptied, dressing out of %d, %d new files, %d s" % (
        len(rep["changed"]), len(rep["emptied"]), len(rep["undressed"]), len(names), rep["seconds"]["all"]), flush=True)
    return rep


def city(root, report=None):
    """The step citta on the finished level: it reads and writes .cdae itself, no stand-ins. After the hand-made steps,
    so that their houses are out of the shells before it looks at them."""
    import citta
    import finish_guard as fg
    import zone_names
    lv = os.path.join(root, "levels", LEVEL_NAME)
    reg = fg.load(lv) or fg.new(LEVEL_NAME, "swap_buildings on a level without a record", before_unknown=True)
    if not citta.citta_step(root, report):
        raise SwapError("citta: no city in this level, or it has the houses of this version already")
    zone_names.zone_names_step(root)
    fg.mark(reg, "citta", "done", note="swapped in on the finished level (swap_buildings.py)")
    fg.save(lv, reg)


def under_decks(root, report=None):
    """The step under_decks on the finished level, which it reads and writes as it is. After every step that makes houses."""
    import finish_guard as fg
    import under_decks as ud
    lv = os.path.join(root, "levels", LEVEL_NAME)
    reg = fg.load(lv) or fg.new(LEVEL_NAME, "swap_buildings on a level without a record", before_unknown=True)
    if not ud.under_decks_step(root, report)["houses"]:
        print("::warning::under_decks: no house stands out of a deck in this level (any more)", flush=True)
    fg.mark(reg, "under_decks", "done", note="swapped in on the finished level (swap_buildings.py)")
    fg.save(lv, reg)


def mouth_ramps(root, report=None):
    """The step mouth_ramps on the finished level, which it reads and writes as it is."""
    import finish_guard as fg
    import mouth_ramps as mr
    lv = os.path.join(root, "levels", LEVEL_NAME)
    reg = fg.load(lv) or fg.new(LEVEL_NAME, "swap_buildings on a level without a record", before_unknown=True)
    if not mr.mouth_ramps_step(root, report)["ledge"]:
        print("::warning::mouth_ramps: no ledge at the mouth of a side road in this level (any more)", flush=True)
    fg.mark(reg, "mouth_ramps", "done", note="swapped in on the finished level (swap_buildings.py)")
    fg.save(lv, reg)


def lugano_corsie(root, report=None):
    """The step lugano_corsie on the finished level, which it reads and writes as it is."""
    import finish_guard as fg
    import lugano_corsie as lc
    lv = os.path.join(root, "levels", LEVEL_NAME)
    reg = fg.load(lv) or fg.new(LEVEL_NAME, "swap_buildings on a level without a record", before_unknown=True)
    if not all(lc.lugano_corsie_step(root, report)["cut"].values()):
        print("::warning::lugano_corsie: nothing to cut at one of its places (any more)", flush=True)
    fg.mark(reg, "lugano_corsie", "done", note="swapped in on the finished level (swap_buildings.py)")
    fg.save(lv, reg)


def water(root, report=None):
    """The step acqua (rivers, lakes) on the finished level. After every step that changes the ground."""
    import acqua
    import finish_guard as fg
    lv = os.path.join(root, "levels", LEVEL_NAME)
    reg = fg.load(lv) or fg.new(LEVEL_NAME, "swap_buildings on a level without a record", before_unknown=True)
    acqua.acqua_step(root, report)
    fg.mark(reg, "acqua", "done", note="swapped in on the finished level (swap_buildings.py)")
    fg.save(lv, reg)


def one_tree(root, report=None):
    """The step one_tree on the finished level: the forest files, the item types and our old far models alone change."""
    import finish_guard as fg
    import one_tree as ot
    lv = os.path.join(root, "levels", LEVEL_NAME)
    reg = fg.load(lv) or fg.new(LEVEL_NAME, "swap_buildings on a level without a record", before_unknown=True)
    ot.one_tree_step(root, report)
    fg.mark(reg, "one_tree", "done", note="swapped in on the finished level (swap_buildings.py)")
    fg.save(lv, reg)


def trees_off_houses(root, report=None):
    """The step trees_off_houses on the finished level: the forest files alone change."""
    import finish_guard as fg
    import trees_off_houses as th
    lv = os.path.join(root, "levels", LEVEL_NAME)
    reg = fg.load(lv) or fg.new(LEVEL_NAME, "swap_buildings on a level without a record", before_unknown=True)
    th.trees_off_houses_step(root, report)
    fg.mark(reg, "trees_off_houses", "done", note="swapped in on the finished level (swap_buildings.py)")
    fg.save(lv, reg)


def entrance_signs(root, report=None):
    """The step entrance_signs on the finished level, which it reads and writes as it is: the last one, so that no sign stands in
    a new house. It needs no hand-made step beside it."""
    import entrance_signs as es
    import finish_guard as fg
    import zone_names
    lv = os.path.join(root, "levels", LEVEL_NAME)
    reg = fg.load(lv) or fg.new(LEVEL_NAME, "swap_buildings on a level without a record", before_unknown=True)
    rep = es.entrance_signs_step(root, report)
    if not rep or not rep.get("shapes"):
        raise SwapError("entrance_signs: no motorway entrance in this level")
    zone_names.zone_names_step(root)
    fg.mark(reg, "entrance_signs", "done", note="swapped in on the finished level (swap_buildings.py)")
    fg.save(lv, reg)


def dirt_roads(root, report=None):
    """The step dirt_roads on the finished level, which it reads and writes as it is. A zone without a dirt road gets the new
    materials all the same: the first zone's definition of a shared name is the one of the whole map."""
    import dirt_roads as dr
    import finish_guard as fg
    import zone_names
    lv = os.path.join(root, "levels", LEVEL_NAME)
    reg = fg.load(lv) or fg.new(LEVEL_NAME, "swap_buildings on a level without a record", before_unknown=True)
    if not dr.dirt_roads_step(root, report):
        raise SwapError("dirt_roads: this level has its bands already (start from the level of the last full build)")
    if ZONE:
        zone_names.zone_names_step(root)
    fg.mark(reg, "dirt_roads", "done", note="swapped in on the finished level (swap_buildings.py)")
    fg.save(lv, reg)


BRANDS = ("poster_names", "sign_names", "hand_signs")


def apart(fn, *args):
    """A step in a process of its own, so that its memory goes back before the next one: in Lugano sign_names kept 5.7 GB and the houses 6.4 GB, and
    the workers of the walls then ran out of 16 GB (2026-12-31). A step only writes files."""
    import multiprocessing as mp
    import tilepool
    if "fork" not in mp.get_all_start_methods():             # Windows
        fn(*args)
        return

    def run():
        tilepool.MAIN_PID = os.getpid()                      # it may start workers
        code = 1
        try:
            fn(*args)
            code = 0
        except SwapError as e:
            print(f"swap_buildings: {e}", flush=True)
        except BaseException:
            import traceback
            traceback.print_exc()
        sys.stdout.flush()
        sys.stderr.flush()
        os._exit(code)                                       # the pool of a failed step keeps Python from ending
    sys.stdout.flush()
    p = mp.get_context("fork").Process(target=run)
    p.start()
    p.join()
    if p.exitcode:
        why = "killed, most likely out of memory" if p.exitcode < 0 else "its error stands above"
        raise SwapError(f"{fn.__name__} failed ({why})")


def brands(root, steps, report=None):
    """The invented brands on the finished level: billboards, shop signs, places by hand and petrol stations. Each may run again."""
    import build_level as bl
    import finish_guard as fg
    import zone_names
    lv = os.path.join(root, "levels", LEVEL_NAME)
    reg = fg.load(lv) or fg.new(LEVEL_NAME, "swap_buildings on a level without a record", before_unknown=True)
    finish = {f[0]: f for f in bl.FINISH}
    for n in BRANDS:
        if n not in steps:
            continue
        _, mod, fn, _ = finish[n]
        t0 = time.time()
        getattr(importlib.import_module(mod), fn)(root, report=report.replace(".json", f"_{n}.json") if report else None)
        print(f"swap: {n} {time.time() - t0:.0f} s", flush=True)
        fg.mark(reg, n, "done", note="swapped in on the finished level (swap_buildings.py)")
    if ZONE:
        zone_names.zone_names_step(root)
    fg.save(lv, reg)


def house_looks(root, report=None):
    """The step house_looks on the finished level: after every step that makes or cuts houses. It runs once on a level
    (a level with version 1 of it gets the new one)."""
    import finish_guard as fg
    import house_looks as hl
    import zone_names
    if not ZONE:
        raise SwapError("house_looks: Ticino zones only")
    lv = os.path.join(root, "levels", LEVEL_NAME)
    if hl.made(lv) >= hl.VERSION:                            # (the first version of the step can be made again)
        raise SwapError("house_looks: this level has the new houses already (start from the level of the last full build)")
    reg = fg.load(lv) or fg.new(LEVEL_NAME, "swap_buildings on a level without a record", before_unknown=True)
    hl.house_looks_step(root, report)
    zone_names.zone_names_step(root)
    fg.mark(reg, "house_looks", "done", note="swapped in on the finished level (swap_buildings.py)")
    fg.save(lv, reg)


def shared_edits(root, report=None):
    """The step shared_edits on the finished level: the lines of the things michi changed, the ground, the new houses."""
    import finish_guard as fg
    import shared_edits as se
    import zone_names
    if not ZONE:
        raise SwapError("shared_edits: Ticino zones only")
    lv = os.path.join(root, "levels", LEVEL_NAME)
    reg = fg.load(lv) or fg.new(LEVEL_NAME, "swap_buildings on a level without a record", before_unknown=True)
    if se.shared_edits_step(root, report)["applied"]:
        zone_names.zone_names_step(root)
    fg.mark(reg, "shared_edits", "done", note="swapped in on the finished level (swap_buildings.py)")
    fg.save(lv, reg)


def dds_textures(root, report=None):
    """The step textures_dds on the finished level. The last of all: the other steps write and read PNG."""
    import finish_guard as fg
    import textures_dds as td
    if ZONE:
        raise SwapError("textures_dds: not in a zone, region_base.py converts the textures of the region")
    lv = os.path.join(root, "levels", LEVEL_NAME)
    reg = fg.load(lv) or fg.new(LEVEL_NAME, "swap_buildings on a level without a record", before_unknown=True)
    n = td.textures_dds_step(root, report)
    print(f"swap: textures as dds {n}", flush=True)
    fg.mark(reg, "textures_dds", "done", note="swapped in on the finished level (swap_buildings.py)")
    fg.save(lv, reg)


def fit_meshes(root):
    """Meshes over the game's 65,535 vertices in any compiled shape of the level cut in two (cdae.split_oversize). The zones
    of v39 came with some: lane_clear had cut gates into house shapes that were full."""
    n = 0
    for p in sorted(glob.glob(os.path.join(root, "levels", "*", "art", "**", "*.cdae"), recursive=True)):
        if os.path.getsize(p) < 12 * cdae.MAX_MESH_VERTS:                # (the places alone take 12 bytes a vertex)
            continue
        d = cdae.read(p)
        if cdae.oversize(d):
            with open(p + ".tmp", "wb") as f:
                f.write(cdae.encode_raw(cdae.split_oversize(d)))
            os.replace(p + ".tmp", p)
            n += 1
    print(f"swap: {n} shapes had a mesh over {cdae.MAX_MESH_VERTS} vertices, cut in two", flush=True)
    return n


def clean_ground(root, steps, report=None):
    """The mounds over shallow tubes and the ground through roads, tracks and roofs (low_tubes, clean_ground), measured before and after.
    A level whose ground got worse gets its old ground, plants and tubes back."""
    import finish_guard as fg
    import ground_check
    import low_tubes
    import clean_ground as cg
    if ZONE is None:
        print("swap: the ground is cleaned in the zones only", flush=True)
        return
    parts = [p for p in ("theTerrain.ter", "forest", "art/shapes/tunnels") if os.path.exists(os.path.join(root, "levels", LEVEL_NAME, p))]
    kept = os.path.join(root, "ground_before")               # hard links: the steps write new files in the place of the old ones
    shutil.rmtree(kept, ignore_errors=True)
    for p in parts:
        os.makedirs(os.path.dirname(os.path.join(kept, p)), exist_ok=True)
        q = os.path.join(root, "levels", LEVEL_NAME, p)
        shutil.copytree(q, os.path.join(kept, p), copy_function=os.link) if os.path.isdir(q) else os.link(q, os.path.join(kept, p))
    a = ground_check.measure(os.path.abspath(root), LEVEL_NAME)
    lv, done = os.path.join(root, "levels", LEVEL_NAME), []
    reg = fg.load(lv) or fg.new(LEVEL_NAME, "swap_buildings on a level without a record", before_unknown=True)
    for name, step in (("low_tubes", low_tubes.low_tubes_step), ("clean_ground", cg.clean_ground_step)):
        if name in steps:
            step(root, report.replace(".json", f"_{name}.json") if report else None)
            done.append(name)
    b, worst = ground_check.look(os.path.abspath(root), LEVEL_NAME)
    bad = ground_check.reject(a, b)
    print("swap: ground before", json.dumps(a), "after", json.dumps(b), flush=True)
    print("worst places left (x, y, how much, height):", json.dumps({k: v[:3] for k, v in worst.items() if v}), flush=True)
    if bad:
        print(f"::warning::{LEVEL_NAME}: the ground got worse in: {', '.join(bad)}; the old ground stays", flush=True)
        for p in parts:
            q = os.path.join(lv, p)
            shutil.rmtree(q) if os.path.isdir(q) else os.remove(q)
            os.rename(os.path.join(kept, p), q)
    else:
        for name in done:
            fg.mark(reg, name, "done", note="swapped in on the finished level (swap_buildings.py)")
        fg.save(lv, reg)
    shutil.rmtree(kept, ignore_errors=True)
    if report:
        put(os.path.abspath(report), json.dumps({"steps": done, "before": a, "after": b, "worse": bad, "places": worst}, indent=1).encode("utf-8"))


def calm_lines(root, report=None):
    """The step calm_lines on the finished level; a second run finds little more to do."""
    import calm_lines as cl
    import finish_guard as fg
    if not ZONE:
        raise SwapError("calm_lines: Ticino zones only")
    lv = os.path.join(root, "levels", LEVEL_NAME)
    reg = fg.load(lv) or fg.new(LEVEL_NAME, "swap_buildings on a level without a record", before_unknown=True)
    cl.calm_lines_step(root, report)
    fg.mark(reg, "calm_lines", "done", note="swapped in on the finished level (swap_buildings.py)")
    fg.save(lv, reg)


def round_greens(root, report=None):
    """The step round_greens on the finished level; a second run changes nothing."""
    import finish_guard as fg
    import round_greens as rg
    if not ZONE:
        raise SwapError("round_greens: Ticino zones only")
    lv = os.path.join(root, "levels", LEVEL_NAME)
    reg = fg.load(lv) or fg.new(LEVEL_NAME, "swap_buildings on a level without a record", before_unknown=True)
    rg.round_greens_step(root, report)
    fg.mark(reg, "round_greens", "done", note="swapped in on the finished level (swap_buildings.py)")
    fg.save(lv, reg)


def grancia_portale(root, report=None):
    """The step grancia_portale on the finished level (zone ti_1_m1); a level that has the new mouth stays as it is."""
    import finish_guard as fg
    import grancia_portale as gp
    lv = os.path.join(root, "levels", LEVEL_NAME)
    reg = fg.load(lv) or fg.new(LEVEL_NAME, "swap_buildings on a level without a record", before_unknown=True)
    gp.grancia_portale_step(root, report)
    fg.mark(reg, "grancia_portale", "done", note="swapped in on the finished level (swap_buildings.py)")
    fg.save(lv, reg)


def wall_looks(root, report=None):
    """The step wall_looks on the finished level; a second run finds the walls that got a look already done."""
    import finish_guard as fg
    import wall_looks as wl
    if not ZONE:
        raise SwapError("wall_looks: Ticino zones only")
    lv = os.path.join(root, "levels", LEVEL_NAME)
    reg = fg.load(lv) or fg.new(LEVEL_NAME, "swap_buildings on a level without a record", before_unknown=True)
    wl.wall_looks_step(root, report)
    fg.mark(reg, "wall_looks", "done", note="swapped in on the finished level (swap_buildings.py)")
    fg.save(lv, reg)


def street_ground(root, report=None):
    """The step street_ground on the finished level; a second run changes nothing."""
    import finish_guard as fg
    import street_ground as sg
    import zone_names
    if not ZONE:
        raise SwapError("street_ground: Ticino zones only")
    lv = os.path.join(root, "levels", LEVEL_NAME)
    reg = fg.load(lv) or fg.new(LEVEL_NAME, "swap_buildings on a level without a record", before_unknown=True)
    sg.street_ground_step(root, report)
    zone_names.zone_names_step(root)
    fg.mark(reg, "street_ground", "done", note="swapped in on the finished level (swap_buildings.py)")
    fg.save(lv, reg)


def piazze(root, report=None):
    """The step piazze on the finished level: after every step that moves the ground or puts something down. It runs once on a level."""
    import finish_guard as fg
    import piazze as pz
    import zone_names
    if not ZONE:
        raise SwapError("piazze: Ticino zones only")
    lv = os.path.join(root, "levels", LEVEL_NAME)
    if os.path.isdir(os.path.join(lv, *pz.D.split("/"))):
        raise SwapError("piazze: this level has its squares already (start from the level of the last full build)")
    reg = fg.load(lv) or fg.new(LEVEL_NAME, "swap_buildings on a level without a record", before_unknown=True)
    pz.piazze_step(root, report)
    zone_names.zone_names_step(root)
    fg.mark(reg, "piazze", "done", note="swapped in on the finished level (swap_buildings.py)")
    fg.save(lv, reg)


def stone_kerbs(root, report=None):
    """The step stone_kerbs on the finished level; a level that has the stones stays as it is."""
    import finish_guard as fg
    import stone_kerbs as sk
    import zone_names
    if not ZONE:
        raise SwapError("stone_kerbs: Ticino zones only")
    lv = os.path.join(root, "levels", LEVEL_NAME)
    reg = fg.load(lv) or fg.new(LEVEL_NAME, "swap_buildings on a level without a record", before_unknown=True)
    sk.stone_kerbs_step(root, report)
    zone_names.zone_names_step(root)
    fg.mark(reg, "stone_kerbs", "done", note="swapped in on the finished level (swap_buildings.py)")
    fg.save(lv, reg)


def pavement_step(root, name, report=None):
    """walk_slabs, lawn_kerbs, sett_edges or street_order on the finished level. They may run again: lawn_kerbs lays no stone where one stands."""
    import importlib
    import finish_guard as fg
    import zone_names
    if not ZONE:
        raise SwapError(f"{name}: Ticino zones only")
    lv = os.path.join(root, "levels", LEVEL_NAME)
    reg = fg.load(lv) or fg.new(LEVEL_NAME, "swap_buildings on a level without a record", before_unknown=True)
    getattr(importlib.import_module(name), name + "_step")(root, report)
    zone_names.zone_names_step(root)
    fg.mark(reg, name, "done", note="swapped in on the finished level (swap_buildings.py)")
    fg.save(lv, reg)


def shop_pictures(root, report=None):
    """The step shop_pictures on the finished level; windows that have their new picture stay as they are."""
    import finish_guard as fg
    import shop_pictures as sp
    lv = os.path.join(root, "levels", LEVEL_NAME)
    reg = fg.load(lv) or fg.new(LEVEL_NAME, "swap_buildings on a level without a record", before_unknown=True)
    sp.shop_pictures_step(root, report)
    fg.mark(reg, "shop_pictures", "done", note="swapped in on the finished level (swap_buildings.py)")
    fg.save(lv, reg)


def road_lamps(root, report=None):
    """The step road_lamps on the finished level; a second run finds a lamp everywhere."""
    import finish_guard as fg
    import road_lamps as rl
    if not ZONE:
        raise SwapError("road_lamps: Ticino zones only")
    lv = os.path.join(root, "levels", LEVEL_NAME)
    reg = fg.load(lv) or fg.new(LEVEL_NAME, "swap_buildings on a level without a record", before_unknown=True)
    rl.road_lamps_step(root, report)
    fg.mark(reg, "road_lamps", "done", note="swapped in on the finished level (swap_buildings.py)")
    fg.save(lv, reg)


OUT_OF_DATA = 120.0      # m from a light of the level to the next signal of dati/osm_semafori.json.gz


def traffic_lights(root, report=None):
    """The step traffic_lights on the finished level, with the OpenStreetMap signals of all Ticino kept in dati; then pensilina_lights.
    It may run again. A zone with a light outside that data (the step would take it out) stays as it is."""
    import finish_guard as fg
    import pensilina
    import traffic_lights as tl
    if not ZONE:
        raise SwapError("traffic_lights: Ticino zones only")
    lv = os.path.join(root, "levels", LEVEL_NAME)
    data = tl.osm_of_ticino()
    added = tl.added_signals([], (-1e9, -1e9), (1e9, 1e9), {})
    known = np.array([(q["x"], q["y"]) for q in data[1] + added])
    zi = bng.LevelFiles(root)
    there = [i["pos"][:2] for i in tl.read_signals(zi, f"levels/{LEVEL_NAME}")["instances"] if i.get("sequenceId")]
    far = [p for p in there if np.hypot(*(known - p).T).min() > OUT_OF_DATA]
    if far:
        print(f"::warning title={LEVEL_NAME} traffic_lights::{len(far)} lights lie outside dati/osm_semafori.json.gz, first at "
              f"{[round(v) for v in far[0]]}: the zone keeps the lights it has", flush=True)
        return
    reg = fg.load(lv) or fg.new(LEVEL_NAME, "swap_buildings on a level without a record", before_unknown=True)
    tl.traffic_lights_step(root, report, osm_data=data)
    pensilina.lights_step(root)
    for n in ("traffic_lights", "pensilina_lights"):
        fg.mark(reg, n, "done", note="swapped in on the finished level (swap_buildings.py)")
    fg.save(lv, reg)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("root")
    ap.add_argument("--steps", nargs="+", required=True)
    ap.add_argument("--redo", nargs="*", default=[])
    ap.add_argument("--report")
    a = ap.parse_args(argv)
    try:
        hand = [n for n in a.steps if n not in ("zebra_photo", "lines_orto", "citta", "under_decks", "mouth_ramps", "lugano_corsie", "acqua", "one_tree", "trees_off_houses",
                                                "entrance_signs", "dirt_roads", *BRANDS, "house_looks", "calm_lines", "round_greens", "low_tubes", "clean_ground", "street_ground", "piazze", "stone_kerbs", "walk_slabs", "lawn_kerbs", "sett_edges", "street_order", "shop_pictures", "grancia_portale", "wall_looks",
                                                "traffic_lights", "road_lamps", "shared_edits",
                                                "textures_dds")]      # these after the others, in this order
        import fault_count
        wrong = fault_count.count(a.root)
        print("swap: faults before", json.dumps(wrong), flush=True)
        if hand:
            swap(a.root, hand, a.redo, a.report)
        if "zebra_photo" in a.steps:                         # works on the compiled paint itself
            import zebra_photo
            apart(zebra_photo.zebra_photo_step, a.root, a.report.replace(".json", "_zebra.json") if a.report else None)
        if "lines_orto" in a.steps:                          # after the crossings, where the new lines stop
            import lines_orto
            apart(lines_orto.lines_orto_step, a.root, a.report.replace(".json", "_lines.json") if a.report else None)
        if "citta" in a.steps:
            apart(city, a.root, a.report.replace(".json", "_citta.json") if a.report else None)
        if "under_decks" in a.steps:
            apart(under_decks, a.root, a.report.replace(".json", "_under_decks.json") if a.report else None)
        if "mouth_ramps" in a.steps:                         # moves roads, ground and plants: before what looks at them
            apart(mouth_ramps, a.root, a.report.replace(".json", "_mouth_ramps.json") if a.report else None)
        if "lugano_corsie" in a.steps:
            apart(lugano_corsie, a.root, a.report.replace(".json", "_corsie.json") if a.report else None)
        if "acqua" in a.steps:
            apart(water, a.root, a.report.replace(".json", "_acqua.json") if a.report else None)
        if "one_tree" in a.steps:                            # before trees_off_houses, which looks at the crowns
            apart(one_tree, a.root, a.report.replace(".json", "_one_tree.json") if a.report else None)
        if "trees_off_houses" in a.steps:                    # after every house, before the signs that look for free places
            apart(trees_off_houses, a.root, a.report.replace(".json", "_trees.json") if a.report else None)
        if "entrance_signs" in a.steps:
            apart(entrance_signs, a.root, a.report.replace(".json", "_entrance_signs.json") if a.report else None)
        if "dirt_roads" in a.steps:
            apart(dirt_roads, a.root, a.report.replace(".json", "_dirt_roads.json") if a.report else None)
        if set(BRANDS) & set(a.steps):                       # after every step that hangs up a sign
            apart(brands, a.root, a.steps, a.report)
        if "house_looks" in a.steps:                         # after the last step that touches a house or a road
            apart(house_looks, a.root, a.report.replace(".json", "_house_looks.json") if a.report else None)
        if "calm_lines" in a.steps:                          # the walls, before the ground that is measured against them
            apart(calm_lines, a.root, a.report.replace(".json", "_calm_lines.json") if a.report else None)
        if "round_greens" in a.steps:                        # lowers the ground under the greens: before it is measured
            apart(round_greens, a.root, a.report.replace(".json", "_round_greens.json") if a.report else None)
        if {"low_tubes", "clean_ground"} & set(a.steps):     # after every step that moves the ground
            apart(clean_ground, a.root, a.steps, a.report.replace(".json", "_ground.json") if a.report else None)
        if "street_ground" in a.steps:                       # after every step that lays paint or wear, or looks for yards
            apart(street_ground, a.root, a.report.replace(".json", "_street_ground.json") if a.report else None)
        if "piazze" in a.steps:                              # on the final ground, off everything that stands there
            apart(piazze, a.root, a.report.replace(".json", "_piazze.json") if a.report else None)
        if "stone_kerbs" in a.steps:                         # after every step that moves a pavement or looks at its materials
            apart(stone_kerbs, a.root, a.report.replace(".json", "_stone_kerbs.json") if a.report else None)
        for name in ("walk_slabs", "lawn_kerbs", "sett_edges", "street_order"):          # on the stones of stone_kerbs
            if name in a.steps:
                apart(pavement_step, a.root, name, a.report.replace(".json", f"_{name}.json") if a.report else None)
        if "shop_pictures" in a.steps:                       # after every step that knows an atlas by what is drawn in it
            apart(shop_pictures, a.root, a.report.replace(".json", "_shop_pictures.json") if a.report else None)
        if "grancia_portale" in a.steps:
            apart(grancia_portale, a.root, a.report.replace(".json", "_grancia_portale.json") if a.report else None)
        if "wall_looks" in a.steps:                          # after every step that builds, moves or takes a wall
            apart(wall_looks, a.root, a.report.replace(".json", "_wall_looks.json") if a.report else None)
        if "traffic_lights" in a.steps:                      # on the final roads, paint and pavements, before the lamps look for free places
            apart(traffic_lights, a.root, a.report.replace(".json", "_traffic_lights.json") if a.report else None)
        if "road_lamps" in a.steps:                          # beside the finished pavements and walls
            apart(road_lamps, a.root, a.report.replace(".json", "_road_lamps.json") if a.report else None)
        if "shared_edits" in a.steps:                        # after every step that places something
            apart(shared_edits, a.root, a.report.replace(".json", "_shared_edits.json") if a.report else None)
        if "textures_dds" in a.steps:                        # always the last: from here on the level has no PNG to read
            apart(dds_textures, a.root, a.report.replace(".json", "_textures_dds.json") if a.report else None)
        fit_meshes(a.root)
        if fault_count.COUNTERS:
            left = fault_count.count(a.root)
            print("swap: faults before", json.dumps(wrong), "after", json.dumps(left), flush=True)
            if a.report:
                put(os.path.abspath(a.report.replace(".json", "_faults.json")), json.dumps({"before": wrong, "after": left}, indent=1).encode("utf-8"))
        if a.report and not os.path.exists(a.report):        # no hand-made step in the list: the workflow uploads this file
            put(os.path.abspath(a.report), json.dumps({"steps": a.steps}, indent=1).encode("utf-8"))
    except SwapError as e:
        sys.exit(f"swap_buildings: {e}")
    except BaseException:                                    # the pool of a failed step keeps Python from ending
        import traceback
        traceback.print_exc()
        sys.stdout.flush()
        sys.stderr.flush()
        os._exit(1)


if __name__ == "__main__":
    main()
