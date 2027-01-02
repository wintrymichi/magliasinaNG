"""What is behind the signs made of letters alone: the colours of the walls they hang on (for hand_signs.py).

A sign cut out of nothing can be read only if it stands out from its wall, and its atlas does not know the wall: "Autosalone Tornante" at
Piazza Indipendenza was pale grey on grey stone (2027-01-01). Here every face that shows such a cell sends a ray backwards; the first face
it meets within FAR m, its picture and its vertex colours say the colour. Nothing behind, or a picture of the game: no answer, and the
sign keeps its colour.
"""
import io, json
import numpy as np
from PIL import Image
import cdae
from config import LEVEL_NAME

FAR = 1.5                               # m behind the letters
RAYS = 24                               # faces looked at for one cell


def frame(o):
    """(position, 3x3) of an object of the scene: the rows of rotationMatrix are its axes"""
    R = np.array(o.get("rotationMatrix") or np.eye(3).ravel(), float).reshape(3, 3)
    return np.array(o.get("position", [0, 0, 0]), float), R * np.broadcast_to(np.asarray(o.get("scale", 1.0), float).ravel(), (3,))[:, None]


class Shapes:
    """The triangles of a level's shapes in the map's axes: P (k, 3, 3), N (k, 3), uv (k, 3, 2), colour (k, 3) 0..1, names of materials (k)."""

    def __init__(self, zi, lv):
        self.zi, self.lv, self.at = zi, lv, {}
        for n in zi.namelist():
            if n.startswith(f"{lv}/main/") and n.endswith("items.level.json"):
                for row in zi.read(n).decode("utf-8").splitlines():
                    if '"shapeName"' in row:
                        o = json.loads(row)
                        f = o["shapeName"].lstrip("/")
                        self.at.setdefault(f, []).append(frame(o))
        self.got = {}

    def of(self, folder):
        return [f for f in self.at if f.startswith(f"{self.lv}/art/shapes/{folder}/") and f in self.zi.NameToInfo and f.endswith(".cdae")]

    def read(self, f):
        """the faces of a shape (all levels of detail: they say the same), once for every place it stands at"""
        if f in self.got:
            return self.got[f]
        d = cdae.decode(self.zi.read(f))
        names = [m["name"] for m in d["materials"]]
        rows = []
        for m in d["meshes"]:
            if m["type"] != 0 or not m["verts"][0]:
                continue
            a = cdae.mesh_arrays(m)
            I = np.concatenate([a["indices"][s:s + c] for s, c, _ in a["primitives"]]).reshape(-1, 3)
            mat = np.concatenate([np.full(c // 3, int(k) & cdae.PRIM_MATERIAL_MASK) for _, c, k in a["primitives"]])
            k, e, raw = m["colors"]
            C = np.frombuffer(raw, np.uint8).reshape(k, e)[:, :3] / 255 if k else np.ones((len(a["verts"]), 3))
            rows.append((a["verts"][I], a["tverts"][I], C[I].mean(1), mat))
        if not rows:
            return None
        P, U, C, mat = (np.concatenate(x) for x in zip(*rows))
        out = []
        for p, R in self.at[f]:
            Q = P @ R + p
            n = np.cross(Q[:, 1] - Q[:, 0], Q[:, 2] - Q[:, 0])
            out.append((Q, n / np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None], U, C, mat))
        self.got[f] = [np.concatenate(x) for x in zip(*out)], names
        return self.got[f]


class Walls:
    def __init__(self, zi):
        self.zi, self.mats, self._pics, self.shapes = zi, {}, {}, None

    def stage(self, mat):
        return self.mats[mat]["Stages"][0] if mat in self.mats else {}

    def behind(self, folder, pic, cells, size):
        """{cell: [colours (r, g, b) of the walls behind it]}; cells: {name: box in px} of the atlas picture of that size."""
        lv = f"levels/{LEVEL_NAME}"
        if self.shapes is None:                                          # only a level with such signs is read
            self.shapes = Shapes(self.zi, lv)
            for n in self.zi.namelist():
                if n.startswith(f"{lv}/art/") and n.endswith("materials.json"):
                    self.mats.update({k: m for k, m in json.loads(self.zi.read(n)).items() if isinstance(m, dict) and m.get("Stages")})
        got = [g for f in self.shapes.of(folder) if (g := self.shapes.read(f))]
        if not got:
            return {}
        P, N, U, C = (np.concatenate([g[0][i] for g in got]) for i in range(4))
        M = np.concatenate([np.array(g[1])[g[0][4]] for g in got])
        cut = np.isin(M, [k for k in set(M) if "opacityMap" in self.stage(k)])
        mine = np.isin(M, [k for k in set(M) if (self.stage(k).get("baseColorMap") or "").lstrip("/") == pic]) & cut
        uv = U.mean(1)
        uv = (uv - np.floor(uv)) * size
        mid = P.mean(1)
        out = {}
        for c, (x0, y0, x1, y1) in cells.items():
            k = np.flatnonzero(mine & (uv[:, 0] > x0) & (uv[:, 0] < x1) & (uv[:, 1] > y0) & (uv[:, 1] < y1))
            found = set()
            for i in k[::max(1, -(-len(k) // RAYS))]:
                J = np.flatnonzero(~cut & (np.abs(mid - mid[i]).max(1) < 60))
                h = hit(mid[i], N[i], P[J], FAR)                         # the faces of a .cdae turn so that N points into the wall
                if h:
                    j = J[h[1]]
                    w = self.colour(M[j], (np.array(h[2])[:, None] * U[j]).sum(0), C[j])
                    if w is not None:
                        found.add(tuple(int(v) for v in np.clip(np.round(w), 0, 255)))
            if found:
                out[c] = sorted(found)
        return out

    def picture(self, name):
        """an eighth of the picture: the mean colour of a hand's breadth, not of a grain"""
        if name not in self._pics:
            im = Image.open(io.BytesIO(self.zi.read(name))).convert("RGB")
            self._pics[name] = np.asarray(im.resize((max(1, im.size[0] // 8), max(1, im.size[1] // 8)), Image.BOX), float)
        return self._pics[name]

    def colour(self, mat, uv, tint):
        st = self.stage(mat)
        c = np.array((st.get("baseColorFactor") or [1, 1, 1])[:3], float)
        pic = (st.get("baseColorMap") or "").lstrip("/")
        if pic and pic not in self.zi.NameToInfo:
            return None                                                  # a picture of the game: not known here
        if not pic and "baseColorFactor" not in st:
            return None
        rgb = 255 * np.ones(3)
        if pic:
            a = self.picture(pic)
            u, v = uv - np.floor(uv)
            rgb = a[min(int(v * a.shape[0]), a.shape[0] - 1), min(int(u * a.shape[1]), a.shape[1] - 1)]
        return rgb * (linear_to_srgb(c)) * (tint if st.get("vertColor") else 1)


def linear_to_srgb(c):
    return np.where(c <= 0.0031308, 12.92 * c, 1.055 * np.maximum(c, 1e-9) ** (1 / 2.4) - 0.055)


def hit(o, d, P, far):
    """(distance, triangle, barycentric) of the nearest triangle a ray meets, or None"""
    e1, e2 = P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]
    h = np.cross(d, e2)
    a = (e1 * h).sum(1)
    ok = np.abs(a) > 1e-9
    f = np.where(ok, 1 / np.where(ok, a, 1), 0)
    s = o - P[:, 0]
    u = f * (s * h).sum(1)
    q = np.cross(s, e1)
    v = f * (q @ d)
    t = f * (e2 * q).sum(1)
    k = np.flatnonzero(ok & (u >= -1e-4) & (v >= -1e-4) & (u + v <= 1.0002) & (t > 0) & (t < far))
    if not len(k):
        return None
    i = k[t[k].argmin()]
    return t[i], i, (1 - u[i] - v[i], u[i], v[i])
