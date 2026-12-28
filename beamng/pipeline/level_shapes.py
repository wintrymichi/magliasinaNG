"""The static shapes of a level as the game draws them close up, wherever the finish steps left them: the TSStatic rows of
the items.level.json files (a build, .dae or .cdae) and, on a level that perf_stream has cut into tiles, the near shapes
of stream/t_*.json (there the scene only holds their far versions, by name, and the collision shapes).

LevelShapes(zi, lv) lists them once; tris(shape) gives the world triangles of the finest detail by material. The faces
come counter-clockwise (normal up for a floor), whatever the file stores. .others holds what is left out of .shapes: the
far copies and the collision twins of the released level."""
import json, os, re, struct
import numpy as np

COLLISION = re.compile(r"_col\.c?dae$")
HASHED = re.compile(r"__[0-9a-f]{8}$")


def plain(material):
    """The name of a material without the hash that zone_names gives it in a Ticino zone (mp_x__1a2b3c4d -> mp_x)."""
    return HASHED.sub("", material)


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
        """The names (plain) of the materials of a shape's file."""
        if s.file not in self._mats:
            data = self.zi.read(s.file)
            if s.file.endswith(".cdae"):
                import cdae
                m = [m["name"] for m in cdae.decode(data)["materials"]]
            else:
                m = sorted(set(re.findall(r'<triangles[^>]*material="([^"]+?)(?:-mat)?"', data.decode("utf-8"))))
            self._mats[s.file] = [plain(n) for n in m]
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
        """[(material, world triangles (k, 3, 3))] of a placed shape (the materials for which keep(name) holds; plain names)."""
        out = []
        for mat, V, T in parts_of(self.zi.read(s.file), s.file):
            mat = plain(mat)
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


# ---------------------------------------------------------------- the terrain, and files written back
class Terrain:
    """theTerrain.ter: the heights q (n, n; uint16, row = north, column = east), the layers lay and their names; the place of
    its first vertex (x0, y0), the height z0 of q = 0, maxh of q = 65535, and the side sq of a square."""

    def __init__(self, zi, lv):
        blk = next(o for o in read_rows(zi, f"{lv}/main/MissionGroup/level_objects/terrain/items.level.json")
                   if o.get("class") == "TerrainBlock")
        self.x0, self.y0, self.z0 = (float(v) for v in blk["position"])
        self.maxh, self.sq = float(blk["maxHeight"]), float(blk.get("squareSize", 1))
        self.name = f"{lv}/theTerrain.ter"
        self.data = d = zi.read(self.name)
        self.n = n = struct.unpack("<I", d[1:5])[0]
        self.q = np.frombuffer(d, "<u2", n * n, 5).reshape(n, n)
        self.lay = np.frombuffer(d, np.uint8, n * n, 5 + 2 * n * n).reshape(n, n)
        self.names = json.loads(zi.read(f"{lv}/theTerrain.terrain.json"))["materials"]

    def heights(self, r0, r1, c0, c1):
        return self.z0 + self.q[r0:r1, c0:c1].astype(np.float64) * (self.maxh / 65535.0)

    def at(self, x, y):
        """The height of the ground at the points x, y, on the triangles the game draws (even squares, row ^ column even, are
        split along the diagonal that goes up to the north-east)."""
        u, v = np.clip((x - self.x0) / self.sq, 0, self.n - 1.001), np.clip((y - self.y0) / self.sq, 0, self.n - 1.001)
        c, r = np.floor(u).astype(np.int64), np.floor(v).astype(np.int64)
        fx, fy = u - c, v - r
        a, b, d, e = (self.q[r + i, c + j].astype(np.float64) for i, j in ((0, 0), (0, 1), (1, 0), (1, 1)))
        even = np.where(fx >= fy, a + (b - a) * fx + (e - b) * fy, a + (d - a) * fy + (e - d) * fx)
        odd = np.where(fx + fy <= 1, a + (b - a) * fx + (d - a) * fy, e + (d - e) * (1 - fx) + (b - e) * (1 - fy))
        return self.z0 + np.where((r ^ c) & 1, odd, even) * (self.maxh / 65535.0)

    def file(self, q=None, lay=None, names=None):
        """The file with other heights and layers, or with other names of the layers."""
        q, lay = self.q if q is None else q, self.lay if lay is None else lay
        tail = self.data[5 + 3 * self.n ** 2:]
        if names is not None:
            tail = struct.pack("<I", len(names)) + b"".join(bytes([len(n)]) + n.encode("ascii") for n in names)
        return self.data[:5] + q.astype("<u2").tobytes() + lay.astype(np.uint8).tobytes() + tail


def write_files(zi, out):
    """Writes the files {name: bytes, or None: goes} into the level's folder (bng.LevelWriter is for whole levels: it removes
    what it was not given). New files, for a level made of hard links to another one; empty folders go."""
    gone = set()
    for name, data in out.items():
        path = zi.path(name)
        if data is None:
            os.remove(path)
            gone.add(os.path.dirname(path))
            continue
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path + ".tmp", "wb") as f:
            f.write(data)
        os.replace(path + ".tmp", path)
    for d in sorted(gone, key=len, reverse=True):
        while d.startswith(zi.root) and d != zi.root and not os.listdir(d):
            os.rmdir(d)
            d = os.path.dirname(d)


# ---------------------------------------------------------------- points over faces, and shapes with moved vertices
def pairs(P, T, tol, cell=2.0):
    """(point, triangle) indices of every triangle of T (k, 3, 3) within tol m of a point of P (n, 3), seen from above."""
    none = np.zeros(0, np.int64), np.zeros(0, np.int64)
    if not len(P) or not len(T):
        return none
    lo, hi = T[:, :, :2].min(1) - tol, T[:, :, :2].max(1) + tol
    near = np.flatnonzero((lo <= P[:, :2].max(0)).all(1) & (hi >= P[:, :2].min(0)).all(1))
    if not len(near):
        return none
    a = np.floor(lo[near] / cell).astype(np.int64)
    w = np.floor(hi[near] / cell).astype(np.int64) - a + 1
    cnt = w[:, 0] * w[:, 1]
    tri = np.repeat(near, cnt)
    k = np.arange(cnt.sum()) - np.repeat(np.cumsum(cnt) - cnt, cnt)
    a, w = np.repeat(a, cnt, 0), np.repeat(w[:, 0], cnt)
    key = (a[:, 0] + k % w) * 4_000_003 + a[:, 1] + k // w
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


class FaceIndex:
    """Finds the faces of a big soup T (k, 3, 3) near a box quickly: by squares of the map."""

    def __init__(self, T, cell=256.0):
        self.cell = cell
        a = np.floor(T[:, :, :2].min(1) / cell).astype(np.int64)
        n = np.floor(T[:, :, :2].max(1) / cell).astype(np.int64) - a + 1
        cnt = n[:, 0] * n[:, 1]
        f = np.repeat(np.arange(len(T)), cnt)
        k = np.arange(cnt.sum()) - np.repeat(np.cumsum(cnt) - cnt, cnt)
        key = (a[f, 0] + k % n[f, 0]) * 100_003 + a[f, 1] + k // n[f, 0]
        o = np.argsort(key, kind="stable")
        self.key, self.f = key[o], f[o]

    def near(self, lo, hi):
        (x0, y0), (x1, y1) = (np.floor(np.asarray(v)[:2] / self.cell).astype(np.int64) for v in (lo, hi))
        ks = [x * 100_003 + y for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)]
        return np.unique(np.concatenate([self.f[slice(*np.searchsorted(self.key, [k, k + 1]))] for k in ks]))


def texture_goes_on(W, N, U, dz):
    """The texture coordinates of upright faces whose corners move by dz: the picture goes on with the height instead of
    being stretched. How fast v goes with the height is taken from the corner above or below in the same face (None: no
    such corners)."""
    k = np.flatnonzero(np.abs(N[:, 2]) < 0.5)
    if not len(k) or not np.any(dz[k]):
        return None
    key = (np.round(np.c_[W[k, :2] * 100, U[k, 0] * 50]).astype(np.int64) * np.array(
        [0x1F3D5B79A2C4E681, 0x5851F42D4C957F2D, 0x2545F4914F6CDD1D])).sum(1)
    _, g = np.unique(key, return_inverse=True)
    lo, hi = np.full(g.max() + 1, np.inf), np.full(g.max() + 1, -np.inf)
    o = np.argsort(W[k, 2])
    vlo, vhi = np.zeros(len(lo)), np.zeros(len(lo))
    vhi[g[o]], hi[g[o]] = U[k[o], 1], W[k[o], 2]                   # the last one written is the highest
    vlo[g[o[::-1]]], lo[g[o[::-1]]] = U[k[o[::-1]], 1], W[k[o[::-1]], 2]
    ok = hi - lo > 0.02
    rate = np.where(ok, (vhi - vlo) / np.where(ok, hi - lo, 1), 0)[g]
    if not np.any(rate * dz[k]):
        return None
    U = U.copy()
    U[k, 1] += (rate * dz[k]).astype(U.dtype)
    return U


def moved(zi, s, change):
    """The file of a placed shape with its vertices moved up or down (None: nothing changes). change(W, finest, N, U) ->
    dz (n,) (or (n, 3): moved to any side), or (dz, N, U) with the new normals and texture coordinates (None: as they were); W (n, 3): the places of the
    vertices of one mesh in the world; finest: is it the detail drawn close up; N, U: what they have now (None in a .dae
    whose normals or texture coordinates are not listed vertex by vertex)."""
    assert s.rot is None or np.allclose(s.rot, np.eye(3)), s.file
    data = zi.read(s.file)

    def ask(P, finest, N, U):
        r = change(s.world(P.astype(np.float64)), finest, N, U)
        dz, N, U = r if isinstance(r, tuple) else (r, None, None)
        if not np.any(dz):
            return None, N, U
        return (dz if dz.ndim == 2 else np.outer(dz, [0, 0, 1.0])) / s.scale, N, U
    hit = False
    if s.file.endswith(".cdae"):
        import cdae
        d = cdae.decode(data)
        fin = {id(m) for m in cdae.finest_meshes(d)}
        for m in d["meshes"]:
            n = m["verts"][0] if m["type"] == 0 else 0
            if not n:
                continue
            a = cdae.mesh_arrays(m)
            N, U = (a[k] if len(a[k]) == n else None for k in ("norms", "tverts"))
            dz, N, U = ask(a["verts"], id(m) in fin, N, U)
            if N is not None:
                m["norms"] = (*m["norms"][:2], np.ascontiguousarray(N, "<f4").tobytes())
            if U is not None:
                m["tverts"] = (*m["tverts"][:2], np.ascontiguousarray(U, "<f4").tobytes())
            hit |= not (dz is None and N is None and U is None)
            if dz is None:
                continue
            P = a["verts"] + dz
            m["verts"] = (*m["verts"][:2], P.astype("<f4").tobytes())
            axes = np.flatnonzero(np.any(dz, axis=0))
            for h in (m, d):
                b = list(h["bounds"])
                for i in axes:
                    b[i], b[i + 3] = min(b[i], float(P[:, i].min())), max(b[i + 3], float(P[:, i].max()))
                h["bounds"] = b
        return cdae.encode_raw(d) if hit else None
    text = data.decode("utf-8")
    out, end = [], 0

    def array(kind, i):
        """The i-th geometry's array: (match, values), (None, None) where it has none."""
        m = arrays[kind].get(i)
        return (m, np.array(m.group(2).split(), np.float64)) if m is not None else (None, None)
    arrays = {"pa": {}, "na": {}, "ta": {}}
    for m in re.finditer(r'<float_array id="g(\d*)-(pa|na|ta)" count="\d+">([^<]*)</float_array>', text):
        arrays[m.group(2)][int(m.group(1) or 0)] = re.compile(r'(>)([^<]*)').search(text, m.start(), m.end())
    new = []
    for i in sorted(arrays["pa"]):
        mp, P = array("pa", i)
        P = P.reshape(-1, 3)
        body = text[mp.end():text.find("</geometry>", mp.end())]
        # normals and texture coordinates are the vertices' own where every corner has one index for all of them
        one = all((q[:, 0] == q[:, 1]).all() and (q[:, 0] == q[:, 2]).all() for q in (
            np.array(t.group(2).split(), np.int64).reshape(-1, t.group(1).count("<input"))
            for t in re.finditer(r"<triangles [^>]*>(.*?)<p>([^<]*)</p>", body, re.S)) if q.shape[1] > 2)
        (mn, N), (mt, U) = array("na", i), array("ta", i)
        N = N.reshape(-1, 3) if one and N is not None and len(N) == P.size else None
        U = U.reshape(-1, 2) if one and U is not None and len(U) == 2 * len(P) else None
        dz, N, U = ask(P, i == 0, N, U)
        if dz is not None:
            new.append((mp, P + dz))
        new += [(m, A) for m, A in ((mn, N), (mt, U)) if A is not None]
    for m, A in sorted(new, key=lambda q: q[0].start()):
        out += [text[end:m.start(2)], " ".join(("%.4f" % v).rstrip("0").rstrip(".") for v in A.ravel()).replace("-0 ", "0 ")]
        end = m.end(2)
    return ("".join(out) + text[end:]).encode("utf-8") if new else None


# ---------------------------------------------------------------- shapes with other faces
def places(P, per_m=1000):
    """(n,) the same number for points (n, 2 or 3) at the same place, to 1 / per_m m; counted from 0."""
    k = np.round(np.asarray(P, np.float64) * per_m).astype(np.int64)
    h = (k * np.array([0x1F3D5B79A2C4E681, 0x5851F42D4C957F2D, 0x2545F4914F6CDD1D])[:k.shape[1]]).sum(1)
    return np.unique(h, return_inverse=True)[1].ravel()


def normals_of(q):
    """The unit normals of the triangles q (k, 3, 3) (0 for one without an area)."""
    n = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
    return n / np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]


def open_edges(ids, T, which):
    """The edges of the triangles T[which] that no other of them has (ids: the places of the vertices): (triangle, corner):
    the edge goes from that corner to the next one."""
    k = np.flatnonzero(which)
    e = ids[T[k]]
    a, b = e.ravel(), np.roll(e, -1, 1).ravel()
    _, inv, cnt = np.unique(np.minimum(a, b) * (int(ids.max(initial=0)) + 1) + np.maximum(a, b), return_inverse=True,
                            return_counts=True)
    i = np.flatnonzero((cnt[inv.ravel()] == 1) & (a != b))
    return k[i // 3], i % 3


class New:
    """Faces to add to a mesh: src (m,): the vertices of the mesh the new ones are copies of; P (m, 3): their places in the
    world; N (m, 3); U (m, 2); T (k, 3) counter-clockwise, among the new; tri (k,): the triangle whose material each has;
    corners: vertices per face."""

    def __init__(self, src, P, N, U, T, tri, corners=4):
        self.src, self.P, self.N, self.U, self.T, self.tri, self.corners = src, P, N, U, T, tri, corners


def mended(zi, s, change, drop=()):
    """The file of a placed shape (no rotation) with faces taken out or added and vertices moved (None: nothing changes).
    change(W, T, M, finest, N, U) -> None, or (dz, U, keep, new): W (n, 3) the places of the vertices of one mesh in the
    world, T (k, 3) its triangles, counter-clockwise, M (k,) their materials (plain names), finest: is it the detail drawn
    close up, N, U: normals and texture coordinates as stored. dz (n,): how far the vertices go up; U: the new texture
    coordinates (None: as they were); keep (k,) bool: the triangles that stay; new: a New or None. drop: materials taken out
    of the file's list once no face has them."""
    assert s.rot is None or np.allclose(s.rot, np.eye(3)), s.file
    data = zi.read(s.file)
    if not s.file.endswith(".cdae"):
        return _mended_dae(data.decode("utf-8"), s, change)
    import cdae
    d = cdae.decode(data)
    mats = [plain(m["name"]) for m in d["materials"]]
    fin = {id(m) for m in cdae.finest_meshes(d)}
    hit = False
    for k, m in enumerate(d["meshes"]):
        n = m["verts"][0] if m["type"] == 0 else 0
        if not n:
            continue
        a = cdae.mesh_arrays(m)
        I = a["indices"].astype(np.int64)
        run = [(int(st), int(cnt), int(f)) for st, cnt, f in a["primitives"]]
        T = np.concatenate([I[st:st + cnt] for st, cnt, _ in run]).reshape(-1, 3)[:, ::-1]
        prim = np.repeat(np.arange(len(run)), [cnt // 3 for _, cnt, _ in run])
        names = np.array([mats[f & cdae.PRIM_MATERIAL_MASK] if (f & cdae.PRIM_MATERIAL_MASK) < len(mats) else "?"
                          for _, _, f in run])
        r = change(s.world(a["verts"].astype(np.float64)), T, names[prim], id(m) in fin, a["norms"], a["tverts"])
        if r is None:
            continue
        dz, U, keep, new = r
        hit = True
        if not keep.any() and not new:
            d["meshes"][k] = {"type": 4}                           # the engine's own empty mesh
            continue
        use = np.unique(T[keep])
        to = np.full(n, -1, np.int64)
        to[use] = np.arange(len(use))
        P = a["verts"].astype(np.float64)
        P[:, 2] += dz / s.scale[2]
        src = np.concatenate([use, new.src]) if new else use
        P = np.concatenate([P[use], (new.P - s.pos) / s.scale]) if new else P[use]
        U = a["tverts"] if U is None else U
        fresh = dict(verts=P, tverts=np.concatenate([U[use], new.U]) if new else U[use],
                     norms=np.concatenate([a["norms"][use], new.N]) if new else a["norms"][use])
        if new:                                                    # along the edge: the first corner to the second
            e = np.repeat(new.P[1::new.corners] - new.P[0::new.corners], new.corners, 0)
            e = np.c_[e / np.maximum(np.linalg.norm(e, axis=1), 1e-9)[:, None], np.ones(len(e))]
            fresh["tangents"] = np.concatenate([a["tangents"][use], e])
        for name in cdae.MESH_VECTORS:
            if name in ("primitives", "indices") or not m[name][0]:
                continue
            cnt, size, raw = m[name]
            assert cnt == n, (s.file, name, cnt, n)
            v = (np.ascontiguousarray(fresh[name], "<f4").tobytes() if name in fresh
                 else np.frombuffer(raw, np.uint8).reshape(n, size)[src].tobytes())
            m[name] = (len(src), size, v)
        idx, prims, at = [], [], 0
        for p, (_, _, f) in enumerate(run):
            t = [to[T[keep & (prim == p)]]]
            if new:
                t.append(new.T[prim[new.tri] == p] + len(use))
            t = np.concatenate(t)[:, ::-1]
            if len(t):
                idx.append(t.ravel())
                prims.append((at, 3 * len(t), f))
                at += 3 * len(t)
        m["indices"] = (at, 4, np.concatenate(idx).astype("<u4").tobytes())
        m["primitives"] = (len(prims), 12, np.array(prims, "<i4").tobytes())
        m["vertsPerFrame"] = len(src)
        for o in (m, d):
            o["bounds"] = [float(v) for v in np.r_[np.minimum(o["bounds"][:3], P.min(0)), np.maximum(o["bounds"][3:], P.max(0))]]
    if not hit:
        return None
    left = {f & cdae.PRIM_MATERIAL_MASK for m in d["meshes"] if m["type"] == 0
            for f in cdae.mesh_arrays(m)["primitives"][:, 2].tolist()}
    out = [i for i, name in enumerate(mats) if name in drop and i not in left]
    if out:                                                        # the numbers of the materials after it change
        num = np.cumsum([i not in out for i in range(len(mats))]) - 1
        for m in d["meshes"]:
            if m["type"] == 0:
                p = cdae.mesh_arrays(m)["primitives"].copy()
                p[:, 2] = (p[:, 2] & ~cdae.PRIM_MATERIAL_MASK) | num[p[:, 2] & cdae.PRIM_MATERIAL_MASK]
                m["primitives"] = (len(p), 12, p.astype("<i4").tobytes())
        d["materials"] = [m for i, m in enumerate(d["materials"]) if i not in out]
    return cdae.encode_raw(cdae.split_oversize(d))


def _mended_dae(text, s, change):
    """mended for a shape of a build (one detail)."""
    import tempfile
    import bng
    import optimize_level
    if "<triangles" not in text:
        return None
    V, N, U, C, parts, node = optimize_level.parse(text)
    parts = [(mat, idx) for mat, idx in parts if len(idx)]
    if not parts:
        return None
    I = np.concatenate([idx[:, :3] for _, idx in parts])           # every corner a vertex of its own
    n = len(I)
    M = np.repeat([plain(mat) for mat, _ in parts], [len(idx) // 3 for _, idx in parts])
    P, N, U0 = V[I[:, 0]], N[I[:, 1]], U[I[:, 2]]
    C = (np.concatenate([C[idx[:, 3]] if idx.shape[1] > 3 else np.ones((len(idx), 4)) for _, idx in parts])
         if C is not None else None)
    T = np.arange(n).reshape(-1, 3)
    r = change(s.world(P), T, M, True, N, U0)
    if r is None:
        return None
    dz, U, keep, new = r
    U = U0 if U is None else U
    P[:, 2] += dz / s.scale[2]
    if not keep.any() and not new:
        return b""
    base, detail = re.match(r"(.*)_a(\d+)$", node).groups()
    mb, first = bng.MeshBuilder(), 0
    for mat, idx in parts:
        t = np.arange(first, first + len(idx) // 3)
        first += len(t)
        c = T[t[keep[t]]].ravel()
        part = [(P[c], U[c], N[c], C[c] if C is not None else None)]
        if new:
            g = new.T[(new.tri >= t[0]) & (new.tri <= t[-1])].ravel()
            part.append(((new.P[g] - s.pos) / s.scale, new.U[g], new.N[g], C[new.src[g]] if C is not None else None))
        p, u, nn, cc = (np.concatenate(v) if v[0] is not None else None for v in zip(*part))
        if len(p):
            mb.add(mat, p, uvs=u, normals=nn, tris=np.arange(len(p)).reshape(-1, 3), colors=cc)
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "s.dae")
        mb.write_dae(path, name=base, origin=(0, 0, 0), detail=int(detail))
        with open(path, "rb") as f:
            return f.read()
