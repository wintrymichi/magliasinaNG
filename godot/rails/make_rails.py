"""The guard rail and the two railings of the game, modelled in Blender (michi, 2027-01-01: "i guardrail puoi modellarli con Blender").

    python make_rails.py <folder>        needs Blender's Python module (pip install bpy) and Pillow

It writes <folder>/<name>_<level>.json (x along the rail, y up, z towards the road, metres) for game/tools/build_rails.gd, and the
pictures of the zinc into ../game/rails/. Everything is our own drawing. The sizes are those of an ordinary European rail: a W-beam
310 mm high and 81 mm deep, its top 0.75 m over the ground, on C-posts.

The modules of the map are 3 m long and laid every 2.8 m (pipeline/guardrail_mesh.py), so two beams lie over one another for 0.2 m
at a joint: there the later one is drawn 5 mm in front, with its eight bolts, as on a real rail. A railing is 2 m long and laid every 2 m.
"""
import json, math, os, sys
import bpy              # noqa: F401  first: it makes bmesh and mathutils importable
import bmesh
import numpy as np
from mathutils import Matrix, Vector
from PIL import Image
from scipy.ndimage import gaussian_filter, gaussian_filter1d

GAME = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "game", "rails")
TOP, HIGH, DEEP = 0.752, 0.310, 0.081
LAP = 1.3                    # m from the middle: here the beam of the next module begins
TEX_M = 1.5                  # m that the picture of the zinc shows


def profile(n):
    """The W from above to below, seen from its end: [(towards the road, height)], its two ridges round, the edges turned back."""
    key = [(0.000, 0.000), (0.006, 0.006), (0.030, 0.019), (0.064, 0.036), (0.078, 0.047), (0.081, 0.060), (0.078, 0.073), (0.064, 0.086),
           (0.034, 0.108), (0.010, 0.126), (0.002, 0.140), (0.000, 0.155)]
    key += [(d, HIGH - h) for d, h in key[-2::-1]]
    k = np.array(key)
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(k, axis=0).T))]
    if n >= len(k):
        return k, s
    take = {5: [0, 5, 11, 17, 22], 11: [0, 3, 5, 7, 9, 11, 13, 15, 17, 19, 22]}[n]
    return k[take], s[take]


class Thing:
    def __init__(self):
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.new("uv")
        self.tone = self.bm.loops.layers.float_color.new("tone")

    def _finish(self, faces, tone, uv=None):
        for f in faces:
            f.normal_update()
            a = f.normal
            for l in f.loops:
                p = l.vert.co
                l[self.uv].uv = uv(l) if uv else ((p.x + p.y * (abs(a.x) > .7)) / TEX_M, (p.z + p.y * (abs(a.z) > .7)) / TEX_M)
                t = tone(p) if callable(tone) else tone
                l[self.tone] = (t, t, t, 1)

    def sweep(self, prof, run, path, thick, tone, closed_ends=True):
        """A sheet of `thick` m along `path`: [(point, direction to the front)]; front and back have vertices of their own."""
        for side in (0, 1):
            back = thick * side
            rows = []
            for i, (p, front) in enumerate(path):
                rows.append([self.bm.verts.new(p + front * (d - back) + Vector((0, 0, TOP - h))) for d, h in prof])
            far = np.r_[0, np.cumsum([(b[0] - a[0]).length for a, b in zip(path[:-1], path[1:])])]
            for i in range(len(rows) - 1):
                for j in range(len(prof) - 1):
                    q = [rows[i][j], rows[i][j + 1], rows[i + 1][j + 1], rows[i + 1][j]]
                    w = [(i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j)]
                    if side:
                        q, w = q[::-1], w[::-1]
                    f = self.bm.faces.new(q)
                    at = dict(zip(q, w))
                    for l in f.loops:
                        a, b = at[l.vert]
                        l[self.uv].uv = ((far[a] + path[0][0].x) / TEX_M, run[b] / TEX_M + .5 * side)
                        # dirt in the trough and under the lower ridge, and the shade of the back
                        t = tone * (1 - .16 * (1 - prof[b][0] / DEEP)) * (1 - .10 * (prof[b][1] / HIGH)) * (.88 if side else 1)
                        l[self.tone] = (t, t, t, 1)

    def box(self, lo, hi, tone, bevel=0.0):
        m = Matrix.Translation((Vector(lo) + Vector(hi)) / 2) @ Matrix.Diagonal((*(Vector(hi) - Vector(lo)), 1))
        before = set(self.bm.faces)
        v = bmesh.ops.create_cube(self.bm, size=1, matrix=m)["verts"]
        if bevel:
            e = list({e for a in v for e in a.link_edges})
            bmesh.ops.bevel(self.bm, geom=e, offset=bevel, segments=1, affect="EDGES")
        self._finish([f for f in self.bm.faces if f not in before], tone)

    def prism(self, outline, z0, z1, tone):
        """An upright thing with this ground plan (anticlockwise), open below."""
        a = [self.bm.verts.new((x, y, z0)) for x, y in outline]
        b = [self.bm.verts.new((x, y, z1)) for x, y in outline]
        n = len(a)
        fs = [self.bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i])) for i in range(n)] + [self.bm.faces.new(b)]
        self._finish(fs, tone)

    def round(self, a, b, r, n, tone, r2=None, caps=True):
        a, b = Vector(a), Vector(b)
        m = Matrix.Translation((a + b) / 2) @ (b - a).to_track_quat("Z", "Y").to_matrix().to_4x4()
        before = set(self.bm.faces)
        bmesh.ops.create_cone(self.bm, cap_ends=caps, segments=n, radius1=r, radius2=r if r2 is None else r2, depth=(b - a).length, matrix=m)
        self._finish([f for f in self.bm.faces if f not in before], tone)

    def save(self, path, smooth=38):
        bmesh.ops.triangulate(self.bm, faces=self.bm.faces[:])
        me = bpy.data.meshes.new("x")
        self.bm.to_mesh(me)
        for p in me.polygons:
            p.use_smooth = True
        me.set_sharp_from_angle(angle=math.radians(smooth))
        n = len(me.loops)
        vi = np.empty(n, np.int32)
        me.loops.foreach_get("vertex_index", vi)
        co = np.array([v.co for v in me.vertices])[vi]
        no = np.array([c.vector for c in me.corner_normals])
        uv = np.array([d.uv for d in me.uv_layers["uv"].data])
        t = np.array([d.color[0] for d in me.color_attributes["tone"].data])
        # Blender: z up, the road at -y. Godot: y up, the road at +z
        rows = np.round(np.column_stack([co[:, 0], co[:, 2], -co[:, 1], no[:, 0], no[:, 2], -no[:, 1], uv, t]), 4)
        u, inv = np.unique(rows, axis=0, return_inverse=True)
        idx = inv.reshape(-1, 3)[:, ::-1]                      # Godot's front faces go clockwise
        json.dump({"rows": u.ravel().tolist(), "index": idx.ravel().tolist()}, open(path, "w"))
        print(os.path.basename(path), len(idx), "triangles", u[:, :3].min(0).round(3), u[:, :3].max(0).round(3))


ROAD = Vector((0, -1, 0))


def post(p, x, lod, tone=.80):
    """A C-post behind the beam, open to one side, with its spacer."""
    y0, y1, w, t = .050, .150, .060, .006
    if lod == 0:
        c = [(x - w / 2, y0), (x + w / 2, y0), (x + w / 2, y0 + .018), (x + w / 2 - t, y0 + .018), (x + w / 2 - t, y0 + t), (x - w / 2 + t, y0 + t),
             (x - w / 2 + t, y1 - t), (x + w / 2 - t, y1 - t), (x + w / 2 - t, y1 - .018), (x + w / 2, y1 - .018), (x + w / 2, y1), (x - w / 2, y1)]
        p.prism(c, -.35, TOP - .035, lambda q: tone * (.62 if q.z < .05 else 1))
        p.box((x - .055, .004, TOP - .215), (x + .055, y0, TOP - .095), .72, .006)
        p.round((x, -.004, TOP - .155), (x, -.012, TOP - .155), .019, 8, .92)           # washer and the round head of the bolt
        p.round((x, -.012, TOP - .155), (x, -.022, TOP - .155), .015, 8, .95, .007)
    else:
        p.box((x - w / 2, y0, -.35), (x + w / 2, y1, TOP - .035), tone * .9)
        if lod == 1:
            p.box((x - .055, .004, TOP - .215), (x + .055, y0, TOP - .095), .72)


def guardrail(lod):
    p = Thing()
    prof, run = profile({0: 99, 1: 11, 2: 5}[lod])
    X = {0: [-1.5, -1.0, -.5, 0, .5, 1.0, LAP - .004, LAP, 1.5], 1: [-1.5, -.75, 0, .75, 1.5], 2: [-1.5, 0, 1.5]}[lod]
    # the end that lies over the next module comes forward
    off = lambda x: .005 if x >= LAP else 0.0
    p.sweep(prof, run, [(Vector((x, -off(x), 0)), ROAD) for x in X], .004, 1.0)
    for x in (-1.4, 0.0):
        post(p, x, lod)
    if lod == 0:
        for x in (1.34, 1.46):
            for h in (.030, .125, .185, .280):
                d = float(np.interp(h, prof[:, 1], prof[:, 0])) + .004
                p.round((x, -d, TOP - h), (x, -d - .009, TOP - h), .013, 6, .9, .008)
    return p


def guardrail_end(sign, lod):
    """Half a metre beyond the run: the beam curls back away from the road, as a closed round nose."""
    p = Thing()
    prof, run = profile({0: 99, 1: 11, 2: 5}[lod])
    n = {0: 12, 1: 6, 2: 3}[lod]
    r, x0 = .17, .22
    path = [(Vector((-.07, -.003, 0)), ROAD.copy()), (Vector((x0, 0, 0)), ROAD.copy())]
    for k in range(1, n + 1):
        a = math.pi * k / n
        path.append((Vector((x0 + r * math.sin(a), r - r * math.cos(a), 0)), Vector((math.sin(a), -math.cos(a), 0))))
    path.append((Vector((x0 - .14, 2 * r, 0)), Vector((0, 1, 0))))
    if sign < 0:
        path = [(Vector((-q.x, q.y, 0)), Vector((-f.x, f.y, 0))) for q, f in path][::-1]
    p.sweep(prof, run, path, .004, 1.0)                    # the run's own last post holds it
    return p


def railing_bars(lod):
    """Ticino's plain road railing: flat bar on top, upright round bars 11 cm apart, a post every 2 m; 1.05 m high."""
    p = Thing()
    dark = lambda q: .80 if q.z < .08 else 1.0
    p.box((-1.0, -.025, 1.025), (1.0, .025, 1.050), 1.0, .004 if lod == 0 else 0)
    p.box((-1.0, -.015, .115), (1.0, .015, .140), .92)
    p.box((-.96, -.025, -.25), (-.91, .025, 1.027), dark, .004 if lod == 0 else 0)
    if lod == 0:
        p.box((-1.005, -.07, -.02), (-.865, .07, .012), .8, .003)
        for x in (-.985, -.885):
            for y in (-.05, .05):
                p.round((x, y, .012), (x, y, .026), .010, 6, .85)
    xs = np.arange(-.935 + 2 / 18, 1.0, 2 / 18)
    for x in xs[:17]:
        if lod < 2:
            p.round((x, 0, .135), (x, 0, 1.03), .008, 6 if lod == 0 else 3, .95, caps=False)
        else:
            a, b = ([p.bm.verts.new((x + s * .008, 0, z)) for s, z in ((-1, .135), (1, .135), (1, 1.03), (-1, 1.03))] for _ in range(2))
            p._finish([p.bm.faces.new(a), p.bm.faces.new(b[::-1])], .95)
    return p


def railing_pipes(lod):
    """Two pipes on round posts, 1.05 m high, as along paths and mountain roads."""
    p = Thing()
    n = {0: 12, 1: 6, 2: 4}[lod]
    for z in (.55, 1.03):
        p.round((-1.0, 0, z), (1.0, 0, z), .0225, n, 1.0, caps=False)
    p.round((-.0, 0, -.25), (-.0, 0, 1.03), .0240, n, lambda q: .8 if q.z < .08 else .95, caps=False)
    if lod == 0:
        p.round((0, 0, 0), (0, 0, .03), .045, 12, .8, .030)
        for z in (.55, 1.03):
            p.round((-.035, 0, z), (.035, 0, z), .0275, n, .93)
    return p


def zinc():
    """Hot-dip zinc after some winters: pale grey spangle, streaks of rain down the sheet, grey dust. 1.5 m, tiles."""
    rng = np.random.default_rng(7)
    S = 512
    pts = rng.random((2600, 2)) * S
    from scipy.spatial import cKDTree
    wrap = np.concatenate([pts + [i * S, j * S] for i in (-1, 0, 1) for j in (-1, 0, 1)])
    Y, X = np.mgrid[0:S, 0:S]
    shade = rng.random(2600)
    cell = np.tile(shade, 9)[cKDTree(wrap).query(np.column_stack([X.ravel(), Y.ravel()]))[1]].reshape(S, S)
    norm = lambda a: (a - a.mean()) / a.std()
    noise = lambda s: norm(gaussian_filter(rng.standard_normal((S, S)), s, mode="wrap"))
    streak = norm(gaussian_filter1d(gaussian_filter1d(rng.standard_normal((S, S)), 60, axis=0, mode="wrap"), 1.6, axis=1, mode="wrap"))
    v = .66 + .024 * (cell - .5) * 2 + .022 * noise(28) + .010 * streak + .008 * noise(1)
    dirt = np.clip(noise(14) * .5 + streak * .6 - 1.1, 0, 1)[..., None]
    rgb = v[..., None] * np.array([.975, 1.0, 1.018])
    rgb = rgb * (1 - .30 * dirt) + .30 * dirt * np.array([.40, .36, .30])
    rough = np.clip(.50 + .07 * (cell - .5) + .05 * noise(20) + .22 * dirt[..., 0], .3, .9)
    os.makedirs(GAME, exist_ok=True)
    save = lambda a, n: Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8)).save(os.path.join(GAME, n), optimize=True)
    save(rgb, "zinc_albedo.png")
    save(np.dstack([np.ones((S, S)), rough, .28 - .25 * dirt[..., 0]]), "zinc_orm.png")


if __name__ == "__main__":
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    zinc()
    for lod in range(3):
        guardrail(lod).save(f"{out}/guardrail_{lod}.json")
        guardrail_end(-1, lod).save(f"{out}/guardrail_end_cw_{lod}.json")
        guardrail_end(1, lod).save(f"{out}/guardrail_end_ccw_{lod}.json")
        railing_bars(lod).save(f"{out}/railing_bars_{lod}.json")
        railing_pipes(lod).save(f"{out}/railing_pipes_{lod}.json")
