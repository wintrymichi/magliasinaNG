"""The static shapes of a level as the game draws them close up, wherever the finish steps left them: the TSStatic rows of
the items.level.json files (a build, .dae or .cdae) and, on a level that perf_stream has cut into tiles, the near shapes
of stream/t_*.json (there the scene only holds their far versions, by name, and the collision shapes).

LevelShapes(zi, lv) lists them once; tris(shape) gives the world triangles of the finest detail by material. The faces
come counter-clockwise (normal up for a floor), whatever the file stores. .others holds what is left out of .shapes: the
far copies and the collision twins of the released level."""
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
        self.shapes, self.others = [], []
        self._bounds, self._mats = {}, {}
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
                left_out = COLLISION.search(sn) or o.get("name") in far
                (self.others if left_out else self.shapes).append(
                    Shape(sn, o.get("position"), o.get("rotationMatrix"), o.get("scale"), g, o.get("name"), None))
        for t, e in near:
            for s in (e["s"] if isinstance(e["s"], list) else [e["s"]]):
                sn = s.lstrip("/")
                if sn in names:
                    g = groups.get(e.get("n")) or group_of(sn, lv)
                    self.shapes.append(Shape(sn, e.get("p"), e.get("m"), e.get("k"), g, e.get("n"), t))

    def select(self, keep):
        """The shapes for which keep(shape) holds."""
        return [s for s in self.shapes if keep(s)]

    def materials(self, s):
        """The names of the materials of a shape's file."""
        if s.file not in self._mats:
            data = self.zi.read(s.file)
            if s.file.endswith(".cdae"):
                import cdae
                m = [m["name"] for m in cdae.decode(data)["materials"]]
            else:
                m = sorted(set(re.findall(r'<triangles[^>]*material="([^"]+?)(?:-mat)?"', data.decode("utf-8"))))
            self._mats[s.file] = m
        return self._mats[s.file]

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


# ---------------------------------------------------------------- points over faces, and shapes with moved vertices
def pairs(P, T, tol, cell=2.0):
    """(point, triangle) indices of every triangle of T (k, 3, 3) within tol m of a point of P (n, 3), seen from above."""
    if not len(P) or not len(T):
        return np.zeros(0, np.int64), np.zeros(0, np.int64)
    a = np.floor((T[:, :, :2].min(1) - tol) / cell).astype(np.int64)
    w = np.floor((T[:, :, :2].max(1) + tol) / cell).astype(np.int64) - a + 1
    cnt = w[:, 0] * w[:, 1]
    tri = np.repeat(np.arange(len(T)), cnt)
    k = np.arange(cnt.sum()) - np.repeat(np.cumsum(cnt) - cnt, cnt)
    key = (a[tri, 0] + k % w[tri, 0]) * 4_000_003 + a[tri, 1] + k // w[tri, 0]
    o = np.argsort(key, kind="stable")
    key, tri = key[o], tri[o]
    pc = np.floor(P[:, :2] / cell).astype(np.int64)
    pk = pc[:, 0] * 4_000_003 + pc[:, 1]
    s = np.searchsorted(key, pk, "left")
    n = np.searchsorted(key, pk, "right") - s
    p = np.repeat(np.arange(len(P)), n)
    t = tri[np.repeat(s, n) + np.arange(n.sum()) - np.repeat(np.cumsum(n) - n, n)]
    q = T[t]
    e, f = q[:, 1, :2] - q[:, 0, :2], q[:, 2, :2] - q[:, 0, :2]
    sg = np.sign(e[:, 0] * f[:, 1] - e[:, 1] * f[:, 0])
    ok = sg != 0
    for i in range(3):                                             # the signed distance from every edge
        d = q[:, (i + 1) % 3, :2] - q[:, i, :2]
        r = P[p, :2] - q[:, i, :2]
        ok &= sg * (d[:, 0] * r[:, 1] - d[:, 1] * r[:, 0]) >= -tol * np.maximum(np.linalg.norm(d, axis=1), 1e-9)
    return p[ok], t[ok]


def on_faces(P, T, lo, hi, tol=0.01):
    """The face of T (k, 3, 3) under (or over) every point of P that is nearest to it in height, among those the point is
    lo..hi m over: (face, -1: none; barycentric weights (n, 3); how far the point is over it)."""
    face, W, over = np.full(len(P), -1, np.int64), np.zeros((len(P), 3)), np.full(len(P), np.nan)
    p, t = pairs(P, T, tol)
    if len(p):
        q = T[t]
        e, f, r = q[:, 1] - q[:, 0], q[:, 2] - q[:, 0], P[p] - q[:, 0]
        det = e[:, 0] * f[:, 1] - e[:, 1] * f[:, 0]
        u = (r[:, 0] * f[:, 1] - r[:, 1] * f[:, 0]) / det
        v = (e[:, 0] * r[:, 1] - e[:, 1] * r[:, 0]) / det
        d = r[:, 2] - u * e[:, 2] - v * f[:, 2]
        ok = (d >= lo) & (d <= hi)
        p, t, u, v, d = p[ok], t[ok], u[ok], v[ok], d[ok]
        o = np.lexsort((np.abs(d), p))
        p, t, u, v, d = p[o], t[o], u[o], v[o], d[o]
        first = np.r_[True, p[1:] != p[:-1]] if len(p) else np.zeros(0, bool)
        p, t, u, v, d = p[first], t[first], u[first], v[first], d[first]
        face[p], over[p] = t, d
        W[p] = np.stack([1 - u - v, u, v], 1)
    return face, W, over


def moved(zi, s, change):
    """The file of a placed shape with its vertices moved up or down (None: none moves). change(W, finest) -> dz (n,), or
    (dz, N) with the new normals of the vertices that move (nan: as it was); W (n, 3): their places in the world;
    finest: is it the detail drawn close up."""
    assert s.rot is None or np.allclose(s.rot, np.eye(3)), s.file
    data = zi.read(s.file)

    def ask(P, finest):
        r = change(s.world(P.astype(np.float64)), finest)
        dz, N = r if isinstance(r, tuple) else (r, None)
        return (dz / s.scale[2], N) if np.any(dz) else (None, None)
    hit = False
    if s.file.endswith(".cdae"):
        import cdae
        d = cdae.decode(data)
        fin = {id(m) for m in cdae.finest_meshes(d)}
        for m in d["meshes"]:
            if m["type"] != 0 or not m["verts"][0]:
                continue
            a = cdae.mesh_arrays(m)
            dz, N = ask(a["verts"], id(m) in fin)
            if dz is None:
                continue
            hit = True
            P = a["verts"].copy()
            P[:, 2] += dz
            m["verts"] = (*m["verts"][:2], P.astype("<f4").tobytes())
            if N is not None and len(a["norms"]) == len(P):
                new = np.where((dz != 0)[:, None] & np.isfinite(N), N, a["norms"])
                m["norms"] = (*m["norms"][:2], new.astype("<f4").tobytes())
        return cdae.encode_raw(d) if hit else None
    text, out, end = data.decode("utf-8"), [], 0
    for k, m in enumerate(re.finditer(r'<float_array id="g\d*-pa" count="\d+">([^<]*)</float_array>', text)):
        P = np.array(m.group(1).split(), np.float64).reshape(-1, 3)
        dz, _ = ask(P, k == 0)                                     # (the normals of a .dae are listed face by face)
        if dz is None:
            continue
        hit = True
        P[:, 2] += dz
        out += [text[end:m.start(1)], " ".join(("%.4f" % v).rstrip("0").rstrip(".") for v in P.ravel()).replace("-0 ", "0 ")]
        end = m.end(1)
    return ("".join(out) + text[end:]).encode("utf-8") if hit else None
