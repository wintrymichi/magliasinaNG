"""The static shapes of a level as the game draws them close up, wherever the finish steps left them: the TSStatic rows of
the items.level.json files (a build, .dae or .cdae) and, on a level that perf_stream has cut into tiles, the near shapes
of stream/t_*.json (there the scene only holds their far versions, by name, and the collision shapes).

LevelShapes(zi, lv) lists them once; tris(shape) gives the world triangles of the finest detail by material. The faces
come counter-clockwise (normal up for a floor), whatever the file stores."""
import json, re
import numpy as np

COLLISION = re.compile(r"_col\.c?dae$")


def read_rows(zi, name):
    return [json.loads(ln) for ln in zi.read(name).decode("utf-8").splitlines() if ln.strip()]


def parts_of(data, name):
    """[(material, V (n, 3), T (k, 3) counter-clockwise)] of the finest detail of a shape file."""
    if name.endswith(".cdae"):
        import cdae
        d = cdae.decode(data)
        mats = [m["name"] for m in d["materials"]]
        out = []
        for m in cdae.finest_meshes(d):
            a = cdae.mesh_arrays(m)
            I = a["indices"].astype(np.int64)
            for st, cnt, f in a["primitives"]:
                if f & cdae.PRIM_NO_MATERIAL:
                    continue
                k = int(f) & cdae.PRIM_MATERIAL_MASK
                out.append((mats[k] if k < len(mats) else "?", a["verts"].astype(np.float64),
                            I[st:st + cnt].reshape(-1, 3)[:, ::-1]))        # the engine winds them clockwise
        return out
    import optimize_level
    text = data.decode("utf-8")
    if "<triangles" not in text:
        return []
    V, _, _, _, parts, _ = optimize_level.parse(text)
    return [(mat, V, idx[:, 0].reshape(-1, 3)) for mat, idx in parts]


class Shape:
    """One placed shape: its file, position, axes (rows), scale, the scene group it belongs to and its name."""
    __slots__ = ("file", "pos", "rot", "scale", "group", "name", "stream")

    def __init__(self, file, pos, rot, scale, group, name, stream):
        self.file, self.group, self.name, self.stream = file, group, name, stream
        self.pos = np.asarray(pos if pos is not None else (0, 0, 0), np.float64)
        self.rot = np.asarray(rot, np.float64).reshape(3, 3) if rot is not None else None
        s = 1.0 if scale is None else scale
        self.scale = np.broadcast_to(np.asarray(s, np.float64).ravel(), (3,)).copy()

    def world(self, V):
        W = V * self.scale
        return (W @ self.rot if self.rot is not None else W) + self.pos


class LevelShapes:
    def __init__(self, zi, lv):
        self.zi, self.lv = zi, lv
        self.shapes = []
        self._bounds = {}
        names = zi.NameToInfo
        far = set()
        self.tiles = sorted(n for n in names if re.fullmatch(re.escape(lv) + r"/stream/t_-?\d+_-?\d+\.json", n))
        near = []
        for t in self.tiles:
            for e in json.loads(zi.read(t)):
                if e.get("n"):
                    far.add(e["n"])
                near.append((t, e))
        pre = f"{lv}/main/MissionGroup/"
        groups = {}
        for n in names:
            if not (n.startswith(pre) and n.endswith("items.level.json")):
                continue
            g = n[len(pre):-len("/items.level.json")] if n != pre + "items.level.json" else ""
            for o in read_rows(zi, n):
                sn = o.get("shapeName", "").lstrip("/")
                if o.get("class") != "TSStatic" or sn not in names:
                    continue
                if o.get("name"):
                    groups[o["name"]] = g
                if COLLISION.search(sn) or o.get("name") in far:
                    continue
                self.shapes.append(Shape(sn, o.get("position"), o.get("rotationMatrix"), o.get("scale"), g,
                                         o.get("name"), None))
        for t, e in near:
            for s in (e["s"] if isinstance(e["s"], list) else [e["s"]]):
                sn = s.lstrip("/")
                if sn in names:
                    g = groups.get(e.get("n")) or group_of(sn, lv)
                    self.shapes.append(Shape(sn, e.get("p"), e.get("m"), e.get("k"), g, e.get("n"), t))

    def select(self, keep):
        """The shapes for which keep(shape) holds."""
        return [s for s in self.shapes if keep(s)]

    def bounds(self, s):
        """(min, max) of a shape's world box (None for a shape without triangles)."""
        key = (s.file, tuple(s.pos), None if s.rot is None else tuple(s.rot.ravel()), tuple(s.scale))
        if key not in self._bounds:
            b = None
            if s.file.endswith(".cdae"):
                import cdae
                d = cdae.decode(self.zi.read(s.file))
                lo, hi = np.array(d["bounds"][:3], float), np.array(d["bounds"][3:], float)
                if (hi >= lo).all():
                    c = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
                    w = s.world(c)
                    b = (w.min(0), w.max(0))
            else:
                P = [s.world(V[np.unique(T)]) for _, V, T in parts_of(self.zi.read(s.file), s.file) if len(T)]
                if P:
                    b = (np.min([p.min(0) for p in P], 0), np.max([p.max(0) for p in P], 0))
            self._bounds[key] = b
        return self._bounds[key]

    def tris(self, s, keep=None):
        """[(material, world triangles (k, 3, 3))] of a placed shape (the materials for which keep(name) holds)."""
        out = []
        for mat, V, T in parts_of(self.zi.read(s.file), s.file):
            if len(T) and (keep is None or keep(mat)):
                t = s.world(V)[T]
                if s.rot is not None and np.linalg.det(s.rot) < 0 or np.prod(s.scale) < 0:
                    t = t[:, ::-1]
                out.append((mat, t))
        return out


def group_of(file, lv):
    """The scene group a streamed shape would be in, from its folder (perf_stream keeps no group for it)."""
    p = file[len(lv) + 1:].split("/")
    if p[:2] == ["art", "shapes"]:
        p = p[2:]
    d = "/".join(p[:-1])
    if d == "roads":
        return "roads/surfaces"
    if d == "terrain_skin":
        return "level_objects/terrain_skin"
    return d
