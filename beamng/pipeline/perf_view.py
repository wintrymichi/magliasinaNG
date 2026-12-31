"""Before/after pictures of an unpacked level for the optimisation round (2026-12-21), without the game.

render3d.py draws the DAE levels of the build (three.js); the released levels hold compiled .cdae shapes with several
detail levels, and what an optimisation changes is precisely which detail level is drawn, how many triangles it has and
from how far it is seen. This viewer draws one frame as the game would pick it: a shape of radius r whose centre is d
metres away has the size r * PIX_K / d and is drawn with its finest level not larger than that; nothing under its
smallestVisibleSize. A small software rasteriser in C (compiled once with cc, called through ctypes: exact, the same
picture every time, no GPU) draws triangles with a z-buffer, textures with mipmaps, cut-outs, translucent overlays and
back-face culling, and notes for every pixel which object it shows. That last buffer also measures the occlusion:
what of the drawn geometry is hidden behind the terrain, and what behind anything.

Drawn: the terrain (heights of the .ter, colours of its layers), every TSStatic of the level's own shapes, the water
blocks, the forest: the verge plants with their own meshes, the trees as crowns of their size (their models belong to
the game). Not drawn: shadows, GroundCover, decals, the game's own models and textures (a flat colour instead).

    python perf_view.py LEVELROOT OUT.png --eye x,y,z --look x,y,z [--fov 60] [--size 1600x900] [--stats OUT.json]
    python perf_view.py LEVELROOT OUTDIR --views views.json [--only name,name]
    python perf_view.py compare ROOT_A ROOT_B OUT.png (--eye --look | --views views.json with OUT a folder)
    python perf_view.py occlusion LEVELROOT OUT.json --views views.json
LEVELROOT: the folder that holds levels/<name>, or the level folder itself. --fov is vertical, in degrees. compare
writes A | B | difference, and prints the share of the pixels that changed by more than DIFF_T of 255 in a channel.
"""
import argparse, ctypes, glob, hashlib, json, math, mmap, os, re, subprocess, sys, tempfile, time
import numpy as np
from PIL import Image, ImageDraw
import cdae
import render3d

PIX_K = 1000.0          # shape size in pixels = radius * PIX_K / distance
DIFF_T = 16             # of 255: a pixel changed when a channel differs by more
SS = 2                  # samples per pixel and axis of the pictures
TEX_MAX = 1024          # px, larger textures are halved until they fit
FAR = 12000.0           # m, LevelInfo.visibleDistance
FOG = 8e-05             # LevelInfo.fogDensity
TER_STEP = ((250, 1), (600, 2), (1500, 4), (4000, 8), (1e9, 16))     # terrain: within m -> every n-th vertex
TER_BLOCK = 128
TREE_FULL = 500.0       # m, crowns of 20 triangles, 8 beyond
PLANT_FAR = 80.0        # m, verge plants (the edge_* forest items)
SUN = np.array([-0.254, -0.698, 0.669])                 # towards the sun: azimuth 200, height 42 degrees

C_SRC = r"""
#include <math.h>
#include <stdint.h>
#include <string.h>
typedef struct { int W, H; double f; float *z; float *rgb; int32_t *id; const float *zter; float fog; float fr, fg, fb; } Frame;
typedef struct { const uint8_t *px; int w, h, levels; } Tex;                 /* RGBA, the mip levels one after another */
typedef struct { double x, y, w; float a[6]; } V;                            /* w = 1/z; a = u v r g b alpha, over z */
static float LIN[256]; static int ready = 0;
static void init(void) { for (int i = 0; i < 256; i++) { float c = i / 255.f; LIN[i] = c <= 0.04045f ? c / 12.92f : powf((c + 0.055f) / 1.055f, 2.4f); } ready = 1; }
static void sample(const Tex *t, double u, double v, double lod, float *o) {
    int L = (int)(lod + 0.5); if (L < 0) L = 0; if (L > t->levels - 1) L = t->levels - 1;
    const uint8_t *p = t->px; int w = t->w, h = t->h;
    for (int i = 0; i < L; i++) { p += (size_t)w * h * 4; w = w > 1 ? w / 2 : 1; h = h > 1 ? h / 2 : 1; }
    u -= floor(u); v -= floor(v);
    double x = u * w - 0.5, y = v * h - 0.5; int x0 = (int)floor(x), y0 = (int)floor(y);
    float fx = (float)(x - x0), fy = (float)(y - y0);
    int x1 = x0 + 1, y1 = y0 + 1; x0 = (x0 + w) % w; y0 = (y0 + h) % h; x1 = x1 % w; y1 = y1 % h;
    const uint8_t *a = p + 4 * ((size_t)y0 * w + x0), *b = p + 4 * ((size_t)y0 * w + x1),
                  *c = p + 4 * ((size_t)y1 * w + x0), *d = p + 4 * ((size_t)y1 * w + x1);
    float wa = (1 - fx) * (1 - fy), wb = fx * (1 - fy), wc = (1 - fx) * fy, wd = fx * fy;
    for (int k = 0; k < 3; k++) o[k] = wa * LIN[a[k]] + wb * LIN[b[k]] + wc * LIN[c[k]] + wd * LIN[d[k]];
    o[3] = (wa * a[3] + wb * b[3] + wc * c[3] + wd * d[3]) / 255.f;
}
static void tri(Frame *F, const V *A, const V *B, const V *C, const Tex *t, int mode, float ref, double bias, int id, int64_t *n) {
    double area = (B->x - A->x) * (C->y - A->y) - (B->y - A->y) * (C->x - A->x);
    if (area == 0 || area != area) return;
    double mnx = fmin(A->x, fmin(B->x, C->x)), mxx = fmax(A->x, fmax(B->x, C->x));
    double mny = fmin(A->y, fmin(B->y, C->y)), mxy = fmax(A->y, fmax(B->y, C->y));
    if (mxx < 0 || mxy < 0 || mnx > F->W || mny > F->H) return;
    int x0 = (int)ceil(fmax(mnx, 0) - 0.5), x1 = (int)floor(fmin(mxx, F->W) - 0.5);
    int y0 = (int)ceil(fmax(mny, 0) - 0.5), y1 = (int)floor(fmin(mxy, F->H) - 0.5);
    if (x0 < 0) x0 = 0; if (y0 < 0) y0 = 0; if (x1 > F->W - 1) x1 = F->W - 1; if (y1 > F->H - 1) y1 = F->H - 1;
    if (x0 > x1 || y0 > y1) return;
    double ia = 1.0 / area;
    /* barycentric weights of B and C as planes; every attribute over z is linear on the screen */
    double bx = (C->y - A->y) * ia, by = -(C->x - A->x) * ia, cx = -(B->y - A->y) * ia, cy = (B->x - A->x) * ia;
    double gwx = (B->w - A->w) * bx + (C->w - A->w) * cx, gwy = (B->w - A->w) * by + (C->w - A->w) * cy;
    double gx[2], gy[2];
    for (int k = 0; k < 2; k++) { gx[k] = (B->a[k] - A->a[k]) * bx + (C->a[k] - A->a[k]) * cx; gy[k] = (B->a[k] - A->a[k]) * by + (C->a[k] - A->a[k]) * cy; }
    for (int y = y0; y <= y1; y++) for (int x = x0; x <= x1; x++) {
        double dx = x + 0.5 - A->x, dy = y + 0.5 - A->y;
        double lb = dx * bx + dy * by, lc = dx * cx + dy * cy, la = 1 - lb - lc;
        if (la < 0 || lb < 0 || lc < 0) continue;
        double w = A->w + dx * gwx + dy * gwy; if (w <= 0) continue;
        float zb = (float)(w * bias); size_t i = (size_t)y * F->W + x;
        int hid = F->z[i] >= zb;
        if (hid && !(F->zter && F->zter[i] < zb)) { n[0]++; continue; }
        double z = 1 / w; float c[4];
        for (int k = 0; k < 4; k++) c[k] = (float)((la * A->a[2 + k] + lb * B->a[2 + k] + lc * C->a[2 + k]) * z);
        if (t) {
            double u = (la * A->a[0] + lb * B->a[0] + lc * C->a[0]) * z, v = (la * A->a[1] + lb * B->a[1] + lc * C->a[1]) * z;
            double ux = (gx[0] - u * gwx) * z * t->w, vx = (gx[1] - v * gwx) * z * t->h, uy = (gy[0] - u * gwy) * z * t->w, vy = (gy[1] - v * gwy) * z * t->h;
            double r1 = ux * ux + vx * vx, r2 = uy * uy + vy * vy;
            /* between the two footprints: as an anisotropic filter, less blurred than the longer one */
            double q = sqrt(r1 * r2); if (q < 1e-12) q = 1e-12; q = fmax(q, fmax(r1, r2) / 64);
            float s[4]; sample(t, u, v, 0.5 * log2(q), s);
            for (int k = 0; k < 4; k++) c[k] *= s[k];
        }
        n[0]++;
        if (mode == 1 && c[3] < ref) continue;
        if (F->zter && F->zter[i] < zb) n[1]++;
        if (hid) continue;
        float fg = 1 - expf(-F->fog * (float)z); if (fg > 0.85f) fg = 0.85f;
        c[0] += (F->fr - c[0]) * fg; c[1] += (F->fg - c[1]) * fg; c[2] += (F->fb - c[2]) * fg;
        float *o = F->rgb + 3 * i;
        if (mode == 2) { float a = c[3] < 0 ? 0 : c[3] > 1 ? 1 : c[3]; for (int k = 0; k < 3; k++) o[k] += (c[k] - o[k]) * a; if (a > 0.02f) n[2]++; }
        else { F->z[i] = zb; F->id[i] = id; o[0] = c[0]; o[1] = c[1]; o[2] = c[2]; }
    }
}
/* P: camera space (right, up, forward) in m; cull: 1 = drop the back faces (the front is clockwise, as in the game) */
void raster(Frame *F, int64_t nt, const int32_t *T, const double *P, const float *uv, const float *col, const Tex *t,
            int mode, float ref, double bias, int id, int cull, int64_t *n) {
    if (!ready) init();
    const double NEAR = 0.1, hw = F->W * 0.5, hh = F->H * 0.5;
    for (int64_t k = 0; k < nt; k++) {
        const int32_t *q = T + 3 * k; const double *p[3] = {P + 3 * (size_t)q[0], P + 3 * (size_t)q[1], P + 3 * (size_t)q[2]};
        if (p[0][2] < NEAR && p[1][2] < NEAR && p[2][2] < NEAR) continue;
        if (cull) {
            double e[3], g[3]; for (int j = 0; j < 3; j++) { e[j] = p[1][j] - p[0][j]; g[j] = p[2][j] - p[0][j]; }
            /* camera axes right, up, forward are left-handed: a world clockwise face turns the sign once more */
            double nx = e[1] * g[2] - e[2] * g[1], ny = e[2] * g[0] - e[0] * g[2], nz = e[0] * g[1] - e[1] * g[0];
            if (nx * p[0][0] + ny * p[0][1] + nz * p[0][2] >= 0) continue;
        }
        double c[4][9]; int m = 0;                                            /* clipped polygon: x y z u v r g b a */
        for (int j = 0; j < 3; j++) {
            int j2 = (j + 1) % 3; const double *a = p[j], *b = p[j2]; int ia = q[j], ib = q[j2];
            double A9[9] = {a[0], a[1], a[2], uv ? uv[2 * (size_t)ia] : 0, uv ? uv[2 * (size_t)ia + 1] : 0, col[4 * (size_t)ia], col[4 * (size_t)ia + 1], col[4 * (size_t)ia + 2], col[4 * (size_t)ia + 3]};
            if (a[2] >= NEAR) memcpy(c[m++], A9, sizeof A9);
            if ((a[2] >= NEAR) != (b[2] >= NEAR)) {
                double B9[9] = {b[0], b[1], b[2], uv ? uv[2 * (size_t)ib] : 0, uv ? uv[2 * (size_t)ib + 1] : 0, col[4 * (size_t)ib], col[4 * (size_t)ib + 1], col[4 * (size_t)ib + 2], col[4 * (size_t)ib + 3]};
                double s = (NEAR - a[2]) / (b[2] - a[2]);
                for (int r = 0; r < 9; r++) c[m][r] = A9[r] + s * (B9[r] - A9[r]);
                m++;
            }
        }
        if (m < 3) continue;
        V v[4];
        /* u, v less their whole part: large texture coordinates lose their fraction in floats */
        double u0 = floor(c[0][3]), v0 = floor(c[0][4]);
        for (int j = 0; j < m; j++) {
            double w = 1 / c[j][2]; v[j].x = hw + F->f * c[j][0] * w; v[j].y = hh - F->f * c[j][1] * w; v[j].w = w;
            v[j].a[0] = (float)((c[j][3] - u0) * w); v[j].a[1] = (float)((c[j][4] - v0) * w);
            for (int r = 0; r < 4; r++) v[j].a[2 + r] = (float)(c[j][5 + r] * w);
        }
        for (int j = 1; j + 1 < m; j++) tri(F, &v[0], &v[j], &v[j + 1], t, mode, ref, bias, id, n);
    }
}
"""


class _Frame(ctypes.Structure):
    _fields_ = [("W", ctypes.c_int), ("H", ctypes.c_int), ("f", ctypes.c_double), ("z", ctypes.c_void_p),
                ("rgb", ctypes.c_void_p), ("id", ctypes.c_void_p), ("zter", ctypes.c_void_p), ("fog", ctypes.c_float),
                ("fr", ctypes.c_float), ("fg", ctypes.c_float), ("fb", ctypes.c_float)]


class _Tex(ctypes.Structure):
    _fields_ = [("px", ctypes.c_void_p), ("w", ctypes.c_int), ("h", ctypes.c_int), ("levels", ctypes.c_int)]


_LIB = None


def _lib():
    """The rasteriser, compiled once per version of its source."""
    global _LIB
    if _LIB is None:
        key = hashlib.md5(C_SRC.encode()).hexdigest()[:12]
        so = os.path.join(tempfile.gettempdir(), f"perf_view_{os.getuid() if hasattr(os, 'getuid') else 0}_{key}.so")
        if not os.path.exists(so):
            with tempfile.TemporaryDirectory() as td:
                src = os.path.join(td, "r.c")
                with open(src, "w") as f:
                    f.write(C_SRC)
                tmp = f"{so}.{os.getpid()}"
                subprocess.run([os.environ.get("CC", "cc"), "-O3", "-ffp-contract=off", "-fPIC", "-shared", "-o", tmp, src, "-lm"],
                               check=True)
                os.replace(tmp, so)
        _LIB = ctypes.CDLL(so)
        _LIB.raster.restype = None
    return _LIB


def _p(a):
    return None if a is None else a.ctypes.data_as(ctypes.c_void_p)


# --- shapes ----------------------------------------------------------------------------------------------------------
def header(path):
    """(smallestVisibleSize, radius, centre, [(size, level)] finest first) without reading the meshes."""
    with open(path, "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as b:
        _, i = cdae.unpack_one(b, 8)
        s = cdae._Stream(b, i)
        smallest, _, radius, _ = s.float(), s.int(), s.float(), s.float()
        centre = s.floats(3)
        s.floats(6)
        for _ in range(18):                                  # the vectors before `details`
            s.vector()
        det = s.vector()[2]
    a, sz = np.frombuffer(det, "<i4").reshape(-1, 13), np.frombuffer(det, "<f4").reshape(-1, 13)[:, 3]
    lv = sorted(((float(z), int(k)) for z, k in zip(sz, a[:, 2]) if z >= 0), reverse=True)
    return smallest, radius, np.array(centre), lv


def level_mesh(d, lvl):
    """Positions, triangles, material of every triangle, normals, uvs, colours (or None) of one drawn level."""
    P, T, TM, N, U, C, o = [], [], [], [], [], [], 0
    for ob in np.frombuffer(d["objects"][2], "<i4").reshape(-1, 6):
        if lvl >= ob[1]:
            continue
        m = d["meshes"][ob[2] + lvl]
        if m["type"] != 0:
            continue
        a = cdae.mesh_arrays(m)
        I = a["indices"].reshape(-1, 3)
        tm = np.zeros(len(I), np.int32)
        for s, c, f in a["primitives"]:
            tm[s // 3:(s + c) // 3] = f & cdae.PRIM_MATERIAL_MASK
        nv = len(a["verts"])
        cn, _, cb = m.get("colors", (0, 0, b""))
        P.append(a["verts"]), T.append(I.astype(np.int32) + o), TM.append(tm), N.append(a["norms"])
        U.append(a["tverts"] if len(a["tverts"]) == nv else np.zeros((nv, 2), np.float32))
        C.append(np.frombuffer(cb, np.uint8).reshape(-1, 4) if cn else np.full((nv, 4), 255, np.uint8))
        o += nv
    if not P:
        return None
    return tuple(np.concatenate(v) for v in (P, T, TM, N, U, C))


def level_dir(root):
    if os.path.exists(os.path.join(root, "info.json")):
        return root
    found = sorted(glob.glob(os.path.join(root, "levels", "*", "info.json")))
    if not found:
        raise SystemExit(f"no level in {root}")
    return os.path.dirname(found[0])


def srgb_lin(c):
    return render3d.srgb_to_lin(np.asarray(c, np.float64))


_ROWS, _TEX = {}, {}            # by file identity: the two levels of a comparison are mostly hard links of the same files


def _same(path):
    s = os.stat(path)
    return s.st_dev, s.st_ino, s.st_mtime_ns, s.st_size


def _forest_rows(f):
    """(k, 13) x y z, scale, rotation of a forest file; the numbers are cut out of the text (2.4 M lines)."""
    key = _same(f)
    if key not in _ROWS:
        with open(f, encoding="utf-8") as fh:
            t = fh.read().replace(" ", "")
        n = t.count('"pos":[')
        cut = [re.findall(p, t) for p in (r'"pos":\[([^\]]*)\]', r'"scale":([-\d.eE+]+)', r'"rotationMatrix":\[([^\]]*)\]')]
        if all(len(c) == n for c in cut):
            A = [np.fromstring(",".join(c), np.float64, sep=",").reshape(n, -1) if n else np.zeros((0, k))
                 for c, k in zip(cut, (3, 1, 9))]
            _ROWS[key] = np.concatenate(A, 1)
        else:                                                # a line without scale or rotation
            rows = []
            for o in map(json.loads, filter(None, t.split("\n"))):
                rows.append(list(o["pos"]) + [o.get("scale", 1.0)] + list(o.get("rotationMatrix", (1, 0, 0, 0, 1, 0, 0, 0, 1))))
            _ROWS[key] = np.array(rows, np.float64).reshape(-1, 13)
    return _ROWS[key]


class Level:
    """An unpacked level: the objects read once, the meshes read when drawn."""

    def __init__(self, root):
        self.dir = lv = level_dir(root)
        self.pref = f"/levels/{os.path.basename(os.path.normpath(lv))}/"
        self.statics, self.water, self.rivers, self.other = [], [], [], 0
        blk = None
        for f in sorted(glob.glob(f"{lv}/main/**/items.level.json", recursive=True)):
            with open(f, encoding="utf-8") as fh:
                for line in fh:
                    if '"TSStatic"' not in line and '"WaterBlock"' not in line and '"River"' not in line and '"TerrainBlock"' not in line:
                        continue
                    o = json.loads(line)
                    if o["class"] == "TerrainBlock":
                        blk = o
                    elif o["class"] == "WaterBlock":
                        self.water.append(o)
                    elif o["class"] == "River":
                        self.rivers.append(o)
                    elif o["class"] == "TSStatic":
                        p = self.local(o.get("shapeName"))
                        if p is None:
                            self.other += 1
                        elif not p.endswith("_col.cdae"):
                            self.statics.append((p, np.array(o.get("position", [0, 0, 0]), float), render3d._frame(o)))
        self.tx, self.ty, self.tz = (float(v) for v in blk["position"])
        self.sq, self.maxh = float(blk["squareSize"]), float(blk["maxHeight"])
        ter = f"{lv}/theTerrain.ter"
        n = self.n = int(np.fromfile(ter, "<u4", count=1, offset=1)[0])
        self.q = np.memmap(ter, "<u2", "r", offset=5, shape=(n, n))
        self.lay = np.memmap(ter, np.uint8, "r", offset=5 + 2 * n * n, shape=(n, n))
        with open(ter, "rb") as f:
            f.seek(5 + 3 * n * n)
            tail = f.read()
        names, o = [], 4
        for _ in range(int(np.frombuffer(tail[:4], "<u4")[0])):
            names.append(tail[o + 1:o + 1 + tail[o]].decode("utf-8"))
            o += 1 + tail[o]
        self.mats, self.terrain_mats = {}, {}
        for f in sorted(glob.glob(f"{lv}/**/*materials.json", recursive=True)):
            try:
                with open(f, encoding="utf-8") as fh:
                    d = json.load(fh)
            except ValueError:
                continue
            for k, m in d.items():
                if isinstance(m, dict) and m.get("class") == "Material":
                    self.mats[m.get("mapTo") or m.get("name", k)] = m
                    self.mats.setdefault(m.get("name", k), m)
                elif isinstance(m, dict) and m.get("class") == "TerrainMaterial":
                    self.terrain_mats[m["internalName"]] = m
        self.layers = []
        for nm in names:
            m = self.terrain_mats.get(nm, {})
            p = self.local(m.get("baseColorBaseTex"))
            im = srgb_lin(np.asarray(Image.open(p).convert("RGB"), np.float64) / 255) if p else None
            key = next((k for k in sorted(render3d.LAYER_COLORS, key=len, reverse=True) if nm.startswith(k)), "Mud")
            # (the size of a terrain texture counts squares, as in the game's shader)
            self.layers.append((im, float(m.get("baseColorBaseTexSize", 1024)) * self.sq, srgb_lin(render3d.LAYER_COLORS[key])))
        self.heads, self.tex, self.stage = {}, {}, {}
        self._forest = None

    def local(self, ref):
        if not isinstance(ref, str) or not ref.lower().startswith(self.pref.lower()):
            return None
        p = os.path.join(self.dir, *ref[len(self.pref):].split("/"))
        if os.path.exists(p):
            return p
        for ext in (".dds", ".png"):                         # the game takes either for a texture
            q = os.path.splitext(p)[0] + ext
            if ref.lower().endswith((".png", ".dds")) and os.path.exists(q):
                return q
        return None

    def head(self, p):
        if p not in self.heads:
            self.heads[p] = header(p) if p.endswith(".cdae") else None
        return self.heads[p]

    def material(self, name):
        """dict(tex, col, mode, ref, cull, vert) of a material."""
        if name in self.stage:
            return self.stage[name]
        m = self.mats.get(name)
        s = ((m or {}).get("Stages") or [{}])[0]
        base, op = self.local(s.get("baseColorMap") or s.get("colorMap")), self.local(s.get("opacityMap"))
        fac = s.get("baseColorFactor") or s.get("diffuseColor")
        blend = bool((m or {}).get("translucent"))
        if (m or {}).get("translucentBlendOp") == "None":
            blend = False
        tex = self.texture(base, op if blend or (m or {}).get("alphaTest") else None) if base else None
        if tex is not None:
            col = np.array((list(fac[:3]) if fac else [1, 1, 1]) + [1.0])
        elif "_gc_" in name:                                 # the verge plants, on grass textures of the game
            col, tex = np.append(srgb_lin([0.36, 0.45, 0.20]), 1.0), self.blades()
        else:
            c = (0.30, 0.30, 0.30) if "_wear_" in name else render3d.mat_color(name, fac)
            col = np.append(srgb_lin([0.40, 0.42, 0.30] if min(c) < 0 else c), 1.0)
        if blend:
            col[3] = float(s.get("opacityFactor") or 1.0) if tex is not None else 0.25
        out = dict(tex=tex, col=col, mode=2 if blend else 1 if (m or {}).get("alphaTest") and tex is not None else 0,
                   ref=float((m or {}).get("alphaRef") or 1) / 255, cull=not (m or {}).get("doubleSided", False),
                   vert=bool(s.get("vertColor")), known=m is not None)
        self.stage[name] = out
        return out

    def blades(self):
        """A stand-in for the game's grass: upright stripes, cut out."""
        if "blades" not in self.tex:
            a = np.full((64, 256, 4), 255, np.uint8)
            u = np.abs((np.arange(256) / 256 * 24 + 0.3 * np.sin(np.arange(256))) % 1 - 0.5)
            a[..., 3] = np.where(u < 0.2, 255, 0)
            a[..., :3] = (150 + 100 * np.linspace(1, 0, 64))[:, None, None].astype(np.uint8)
            px = np.ascontiguousarray(a).reshape(-1)
            self.tex["blades"] = (px, _Tex(px.ctypes.data, 256, 64, 1))
        return self.tex["blades"]

    def texture(self, path, opacity=None):
        """(pixels of the mip chain, _Tex) of an image file, with the opacity map in its alpha."""
        key = (_same(path), _same(opacity) if opacity else None)
        if key in _TEX:
            self.tex[key] = _TEX[key]
        if key not in self.tex:
            try:
                im = Image.open(path)
                k = 1
                while max(im.size) // k > TEX_MAX:
                    k *= 2
                im = im.convert("RGBA")
                if k > 1:
                    im = im.reduce(k)
                if opacity:
                    im.putalpha(Image.open(opacity).convert("L").resize(im.size, Image.BOX))
            except (OSError, NotImplementedError, ValueError) as e:
                print(f"perf_view: texture {os.path.basename(path)}: {e}", file=sys.stderr)
                self.tex[key] = _TEX[key] = None
                return None
            mips, a = [], np.asarray(im)
            h, w = a.shape[:2]
            t = _Tex(None, w, h, 0)
            while True:
                mips.append(a.reshape(-1))
                if a.shape[0] == 1 and a.shape[1] == 1:
                    break
                hh, ww = max(a.shape[0] // 2, 1), max(a.shape[1] // 2, 1)
                b = a[:hh * 2 if a.shape[0] > 1 else 1, :ww * 2 if a.shape[1] > 1 else 1].astype(np.uint16)
                b = b.reshape(hh, -1, ww, b.shape[1] // ww, 4)
                a = ((b.sum((1, 3)) + b.shape[1] * b.shape[3] // 2) // (b.shape[1] * b.shape[3])).astype(np.uint8)
            px = np.concatenate(mips)
            t.px, t.levels = px.ctypes.data, len(mips)
            self.tex[key] = _TEX[key] = (px, t)
        return self.tex[key]

    def forest(self):
        """[(name, own mesh file or None, size of the game's model or None, _forest_rows)]."""
        if self._forest is None:
            data = {}
            p = f"{self.dir}/art/forest/managedItemData.json"
            if os.path.exists(p):
                with open(p, encoding="utf-8") as f:
                    data = json.load(f)
            here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            with open(os.path.join(here, "dati", "asset_bounds.json"), encoding="utf-8") as f:
                size = {os.path.basename(k)[:-4]: v for k, v in json.load(f).items() if not k.startswith("_")}
            self._forest = []
            for f in sorted(glob.glob(f"{self.dir}/forest/*.forest4.json")):
                nm = os.path.basename(f)[:-len(".forest4.json")]
                rows = _forest_rows(f)
                if len(rows):
                    ref = data.get(nm, {}).get("shapeFile")
                    self._forest.append((nm, self.local(ref), size.get(os.path.basename(str(ref))[:-4]),
                                         rows))
        return self._forest


ICO = None


def _crowns():
    """Unit crowns: an icosahedron and an octahedron (radius 1, clockwise from outside)."""
    global ICO
    if ICO is None:
        g = (1 + 5 ** 0.5) / 2
        v = np.array([(-1, g, 0), (1, g, 0), (-1, -g, 0), (1, -g, 0), (0, -1, g), (0, 1, g), (0, -1, -g), (0, 1, -g),
                      (g, 0, -1), (g, 0, 1), (-g, 0, -1), (-g, 0, 1)]) / math.hypot(1, g)
        t = np.array([(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2),
                      (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5),
                      (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)])[:, ::-1]
        o = np.array([(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)], float)
        q = np.array([(4, 0, 2), (4, 2, 1), (4, 1, 3), (4, 3, 0), (5, 2, 0), (5, 1, 2), (5, 3, 1), (5, 0, 3)])[:, ::-1]
        ICO = ((v, t), (o, q))
    return ICO


class View:
    """One frame of a level."""

    def __init__(self, level, eye, look, fov=60.0, size=(1600, 900), ss=SS, terrain_ids=True, fine=1.0):
        self.L, self.eye, self.fine = level, np.asarray(eye, float), fine
        f = np.asarray(look, float) - self.eye
        f /= np.linalg.norm(f)
        r = np.cross(f, [0, 0, 1.0])
        r /= np.linalg.norm(r)
        self.R = np.stack([r, np.cross(r, f), f], 1)                         # world -> right, up, forward
        self.W, self.H, self.ss = size[0] * ss, size[1] * ss, ss
        self.f = self.H / 2 / math.tan(math.radians(fov) / 2)
        self.tw, self.th = self.W / 2 / self.f, self.H / 2 / self.f
        self.z = np.zeros((self.H, self.W), np.float32)
        self.rgb = np.zeros((self.H, self.W, 3), np.float32)
        self.id = np.full((self.H, self.W), -1, np.int32)
        self.zter = None
        fog = srgb_lin([0.76, 0.80, 0.86])
        self.F = _Frame(self.W, self.H, self.f, self.z.ctypes.data, self.rgb.ctypes.data, self.id.ctypes.data, None,
                        FOG, *fog)
        # the sky: from the haze at the horizon to blue
        x = (np.arange(self.W) + 0.5 - self.W / 2) / self.f
        for j in range(self.H):
            y = (self.H / 2 - j - 0.5) / self.f
            up = x * self.R[2, 0] + y * self.R[2, 1] + self.R[2, 2]
            t = np.clip(up / np.sqrt(x * x + y * y + 1), 0, 1)[:, None] ** 0.6
            self.rgb[j] = fog * (1 - t) + srgb_lin([0.40, 0.57, 0.80]) * t
        self.names, self.stats, self.blend = [], [], []

    def cam(self, W):
        return np.ascontiguousarray((W - self.eye) @ self.R)

    def seen(self, c, r):
        """Spheres (centre (k, 3), radius) that meet the frustum."""
        p = (np.atleast_2d(c) - self.eye) @ self.R
        a, b = math.hypot(1, self.tw), math.hypot(1, self.th)
        return ((p[:, 2] > -r) & (p[:, 2] < FAR + r) & (np.abs(p[:, 0]) - self.tw * p[:, 2] < r * a)
                & (np.abs(p[:, 1]) - self.th * p[:, 2] < r * b))

    def raster(self, T, P, uv, col, tex=None, mode=0, ref=0.0, bias=1.0, oid=-1, cull=False):
        T = np.ascontiguousarray(T, np.int32)
        uv = None if uv is None or tex is None else np.ascontiguousarray(uv, np.float32)
        col = np.ascontiguousarray(col, np.float32)
        n = np.zeros(3, np.int64)
        _lib().raster(ctypes.byref(self.F), ctypes.c_int64(len(T)), _p(T), _p(P), _p(uv), _p(col),
                      ctypes.byref(tex[1]) if tex is not None else None, mode, ctypes.c_float(ref),
                      ctypes.c_double(bias), oid, int(cull), _p(n))
        return n

    @staticmethod
    def light(N, two=None):
        """Sun and sky on normals (k, 3)."""
        s = N @ SUN
        if two is not None:                                  # double sided: lit from either side, as thin leaves
            s = np.maximum(s, 0.6 * np.abs(s))
        return 0.34 + 0.12 * N[:, 2] + 0.75 * np.clip(s, 0, None)

    # --- the parts of the scene ---
    def terrain(self):
        L, n, B = self.L, self.L.n, TER_BLOCK
        g = (np.arange(0, n - 1, B) + B / 2) * L.sq
        cx, cy = np.meshgrid(L.tx + g, L.ty + g)
        tris = 0
        dist = np.hypot(cx - self.eye[0], cy - self.eye[1])
        for a, b in sorted(((a, b) for a in range(len(g)) for b in range(len(g))), key=lambda k: dist[k]):
            half = B * L.sq * 0.7072
            r0, c0 = a * B, b * B
            r1, c1 = min(r0 + B, n - 1), min(c0 + B, n - 1)
            zz = L.q[r0:r1 + 1:16, c0:c1 + 1:16]
            lo, hi = (L.tz + float(v) / 65535 * L.maxh for v in (zz.min(), zz.max()))
            if not self.seen([cx[a, b], cy[a, b], (lo + hi) / 2], half + (hi - lo) / 2 + 30)[0]:
                continue
            d = max(dist[a, b] - half, 0) / self.fine
            st = next(s for m, s in TER_STEP if d < m)
            rr = np.append(np.arange(r0, r1, st), r1)
            cc = np.append(np.arange(c0, c1, st), c1)
            q = L.tz + L.q[np.ix_(rr, cc)].astype(np.float64) / 65535 * L.maxh
            lay = L.lay[np.ix_(rr, cc)]
            X, Y = np.meshgrid(L.tx + cc * L.sq, L.ty + rr * L.sq)
            gy, gx = np.gradient(q, rr * L.sq, cc * L.sq)
            N = np.stack([-gx, -gy, np.ones_like(q)], -1).reshape(-1, 3)
            N /= np.linalg.norm(N, axis=1)[:, None]
            C = np.ones((q.size, 4))
            near = lay                                       # the ground beside a hole keeps its colour up to the edge (it ran to white)
            for a_, sh in ((0, 1), (0, -1), (1, 1), (1, -1)):
                near = np.where(near == 255, np.roll(near, sh, a_), near)
            fl = near.ravel()
            for k in np.unique(fl):
                if k >= len(L.layers):
                    continue
                im, size, tint = L.layers[k]
                s = np.flatnonzero(fl == k)
                c = np.broadcast_to(tint, (len(s), 3))
                if im is not None:
                    h, w = im.shape[:2]
                    u = ((X.ravel()[s] - L.tx) / size % 1 * w).astype(int) % w
                    v = ((1 - (Y.ravel()[s] - L.ty) / size) % 1 * h).astype(int) % h
                    c = 0.5 * c + 0.5 * im[v, u]
                C[s, :3] = c
            C[:, :3] *= self.light(N)[:, None]
            nr, nc = q.shape
            i = np.arange(nr * nc).reshape(nr, nc)
            A, Bq, D, E = i[:-1, :-1].ravel(), i[:-1, 1:].ravel(), i[1:, :-1].ravel(), i[1:, 1:].ravel()
            solid = (lay[:-1, :-1] != 255).ravel()           # 255: a hole of the terrain
            T = np.concatenate([np.stack([A, E, Bq], 1)[solid], np.stack([A, D, E], 1)[solid]])
            P = np.stack([X, Y, q], -1).reshape(-1, 3)
            # a skirt round the block closes the gaps towards a neighbour with another step
            ring = np.concatenate([i[0], i[1:, -1], i[-1, -2::-1], i[-2:0:-1, 0]])
            m = len(ring)
            sk = P[ring] - [0, 0, 3.0 * st if st > 1 else 1.0]
            j = np.arange(m)
            k = (j + 1) % m
            open_ = lay.ravel()[np.minimum(ring[j], ring[k])] == 255      # no skirt along a hole: it stood as a green post in a tunnel
            j, k = j[~open_], k[~open_]
            S = np.concatenate([np.stack([ring[j], ring[k], nr * nc + j], 1), np.stack([ring[k], nr * nc + k, nr * nc + j], 1)])
            self.raster(np.concatenate([T, S]), self.cam(np.concatenate([P, sk])), None, np.concatenate([C, C[ring]]),
                        bias=1 - {1: 1e-4, 2: 4e-4}.get(st, 1e-3), oid=0)
            tris += len(T)
        self.names.append("terrain")
        self.stats.append(dict(name="terrain", tris=tris))
        self.zter = self.z.copy()
        self.F.zter = self.zter.ctypes.data

    def statics(self):
        L = self.L
        for p, pos, M in L.statics:
            h = L.head(p)
            if h is None:
                self._dae_static(p, pos, M)
                continue
            smallest, radius, c, lv = h
            sc = 1.0 if M is None else float(np.linalg.norm(M, axis=1).max())
            wc = (c if M is None else c @ M) + pos
            r = radius * sc
            d = max(float(np.linalg.norm(wc - self.eye)), 1e-3)
            px = r * PIX_K / d
            pick = next((k for k in lv if k[0] <= px), None)
            if pick is None or px < smallest or not self.seen(wc, r)[0]:
                continue
            g = cdae.read(p)
            m = level_mesh(g, pick[1])
            if m is None:
                continue
            P, T, TM, N, U, C = m
            W = (P.astype(np.float64) if M is None else P @ M) + pos
            if M is not None:
                N = N @ (M / (np.linalg.norm(M, axis=1)[:, None] ** 2))
                N /= np.maximum(np.linalg.norm(N, axis=1), 1e-9)[:, None]
            self._draw(os.path.relpath(p, f"{L.dir}/art/shapes"), W, T, TM, N, U, C,
                       [x["name"] for x in g["materials"]], d, size=pick[0])

    def _draw(self, name, W, T, TM, N, U, C, mats, d, size=None):
        oid = len(self.names)
        self.names.append(name)
        st = dict(name=name, tris=len(T), dist=round(d, 1), size=size, covered=0, terrain=0, blended=0)
        self.stats.append(st)
        P = self.cam(W)
        for k in np.unique(TM):
            mt = self.L.material(mats[k] if k < len(mats) else "")
            t = T[TM == k]
            col = np.broadcast_to(mt["col"], (len(W), 4)).copy()
            if mt["vert"]:
                cc = C.astype(np.float64) / 255
                col[:, :3] *= srgb_lin(cc[:, :3])
                col[:, 3] *= cc[:, 3]
            col[:, :3] *= self.light(N, None if mt["cull"] else True)[:, None]
            if mt["mode"] == 2:                              # translucent: after everything else, bottom up
                order = next((i for i, o in enumerate(render3d.OVERLAYS) if o in (mats[k] if k < len(mats) else "")), 99)
                self.blend.append(((order, -d, oid), t, P, U, col, mt, st))
                continue
            n = self.raster(t, P, U, col, mt["tex"], mt["mode"], mt["ref"], 1.0, oid, mt["cull"])
            st["covered"] += int(n[0])
            st["terrain"] += int(n[1])

    def _dae_static(self, p, pos, M):
        if not self.seen(pos, 60.0)[0] or np.linalg.norm(pos - self.eye) > 600:
            return
        self._dae(p, os.path.relpath(p, f"{self.L.dir}/art/shapes"), pos[None], (np.eye(3) if M is None else M)[None])

    def _dae(self, p, name, pos, M):
        """Instances (k) of a DAE of the level (its first geometry: the finest level)."""
        for mat, t, uv, col in render3d._read_dae_parts(p):
            v = t.reshape(-1, 3).astype(np.float64)
            W = (np.einsum("vj,kji->kvi", v, M) + pos[:, None]).reshape(-1, 3)
            fn = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
            fn = fn / np.maximum(np.linalg.norm(fn, axis=1), 1e-9)[:, None]
            N = np.tile(np.repeat(fn, 3, 0), (len(pos), 1))
            U = np.zeros((len(v), 2), np.float32) if uv is None else uv.reshape(-1, 2) * [1, -1] + [0, 1]
            C = np.full((len(W), 4), 255, np.uint8)
            if col is not None:
                C[:, :3] = np.tile(np.round(col.reshape(-1, 3) * 255), (len(pos), 1))
            self._draw(name, W, np.arange(len(W)).reshape(-1, 3)[:, ::-1], np.zeros(len(W) // 3, int), N,
                       np.tile(U, (len(pos), 1)), C, [mat[:-4] if mat.endswith("-mat") else mat],
                       float(np.linalg.norm(pos - self.eye, axis=1).min()))

    def forest(self):
        for nm, own, size, A in self.L.forest():
            pos, s = A[:, :3], A[:, 3]
            d = np.linalg.norm(pos - self.eye, axis=1)
            if own and nm.startswith("edge_"):
                k = np.flatnonzero((d < PLANT_FAR) & self.seen(pos, 2.0))
                if len(k):
                    if own.endswith(".cdae"):
                        m = level_mesh(cdae.read(own), 0)
                        P, T, TM, N, U, C = m
                        M = A[k, 4:].reshape(-1, 3, 3) * s[k, None, None]
                        W = (np.einsum("vj,kji->kvi", P.astype(float), M) + pos[k, None]).reshape(-1, 3)
                        q = (np.arange(len(k))[:, None, None] * len(P) + T[None]).reshape(-1, 3)
                        self._draw("forest/" + nm, W, q, np.tile(TM, len(k)), np.tile(N, (len(k), 1)), np.tile(U, (len(k), 1)),
                                   np.tile(C, (len(k), 1)), [x["name"] for x in cdae.read(own)["materials"]], 40.0)
                    else:
                        self._dae(own, "forest/" + nm, pos[k], A[k, 4:].reshape(-1, 3, 3) * s[k, None, None])
                continue
            tree = nm.startswith(("tree_", "far_", "skin_")) or any(w in nm for w in ("bush", "palm", "cypress", "oak", "fern"))
            rock = nm.startswith(("italy_rockface_boulder", "italy_rockface_small"))
            if not tree and not rock:
                continue
            if rock:                                         # a grey lump of its box
                from rock_faces import MODELS
                lo, hi = np.array(MODELS[nm][0]), np.array(MODELS[nm][1])
                h, r = 1.7 * hi[2], 0.25 * ((hi[0] - lo[0]) + (hi[1] - lo[1]))
            elif size is None:
                h, r = (16.0, 3.2) if nm.startswith(("far_", "tree_")) else (1.5, 1.0)
                if nm.startswith("far_narrow"):
                    r = 2.2
            else:
                lo, hi = np.array(size[0]), np.array(size[1])
                h, r = hi[2] - max(lo[2], -0.5), 0.25 * ((hi[0] - lo[0]) + (hi[1] - lo[1]))
            low = h < 4 or rock
            conifer = any(w in nm for w in render3d.CONIFER)
            k = np.flatnonzero((d < (250 if low else 6000)) & self.seen(pos + [0, 0, h / 2], h))
            if nm.startswith("far_"):                        # the far crowns stand in for the forest seen from afar
                k = k[d[k] > 30]
            base = srgb_lin([0.66, 0.65, 0.62] if rock else [0.20, 0.30, 0.19] if conifer else [0.33, 0.42, 0.22])
            for shape, sel in ((0, k[d[k] < TREE_FULL]), (1, k[d[k] >= TREE_FULL])):
                v, t = _crowns()[shape]
                for o in range(0, len(sel), 20000):
                    j = sel[o:o + 20000]
                    sz = s[j, None]
                    ax = np.array([r, r, h * (0.5 if low else 0.38)])
                    ctr = pos[j] + np.array([0, 0, 0.0 if rock else h * (0.5 if low else 0.62)]) * sz
                    W = (v[None] * ax * sz[:, None] + ctr[:, None]).reshape(-1, 3)
                    N = v / ax
                    N /= np.linalg.norm(N, axis=1)[:, None]
                    sh = 0.8 + 0.4 * ((pos[j, 0] * 12.9898 + pos[j, 1] * 78.233) % 1.0)     # a shade of its own
                    lum = (self.light(N)[None] * sh[:, None]).reshape(-1)
                    col = np.ones((len(W), 4))
                    col[:, :3] = base * lum[:, None]
                    self.names.append("trees/" + nm)
                    q = (np.arange(len(j))[:, None, None] * len(v) + t[None]).reshape(-1, 3)
                    n = self.raster(q, self.cam(W), None, col, oid=len(self.names) - 1, cull=True)
                    self.stats.append(dict(name="trees/" + nm, tris=len(q), covered=int(n[0]), terrain=int(n[1]), blended=0))

    def lakes(self):
        for o in self.L.water:
            x, y, z = o["position"]
            sx, sy = o["scale"][:2]
            P = np.array([(x + a * sx / 2, y + b * sy / 2, z) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], float)
            col = np.tile(np.append(srgb_lin([0.30, 0.42, 0.46]), 1.0), (4, 1))
            self.names.append("water/" + str(o.get("name")))
            n = self.raster(np.array([(0, 1, 2), (0, 2, 3)]), self.cam(P), None, col, oid=len(self.names) - 1)
            self.stats.append(dict(name=self.names[-1], tris=2, covered=int(n[0]), terrain=int(n[1]), blended=0))
        for o in self.L.rivers:                              # a ribbon through the nodes [x, y, z, width, depth, normal]
            N = np.array(o["nodes"], float)
            t = np.gradient(N[:, :2], axis=0)
            t /= np.maximum(np.linalg.norm(t, axis=1), 1e-9)[:, None]
            side = np.column_stack([-t[:, 1], t[:, 0], np.zeros(len(N))]) * N[:, 3:4] / 2
            P = np.concatenate([N[:, :3] + side, N[:, :3] - side])
            i, k = np.arange(len(N) - 1), len(N)
            T = np.concatenate([np.column_stack([i, i + k, i + 1]), np.column_stack([i + 1, i + k, i + k + 1])])
            self.names.append("water/" + str(o.get("name")))
            n = self.raster(T, self.cam(P), None, np.tile(np.append(srgb_lin([0.30, 0.42, 0.46]), 1.0), (len(P), 1)), oid=len(self.names) - 1)
            self.stats.append(dict(name=self.names[-1], tris=len(T), covered=int(n[0]), terrain=int(n[1]), blended=0))

    def render(self, forest=True):
        t0 = time.time()
        self.terrain()
        self.lakes()
        self.statics()
        if forest:
            self.forest()
        for _, t, P, U, col, mt, st in sorted(self.blend, key=lambda b: b[0]):
            n = self.raster(t, P, U, col, mt["tex"], 2, 0.0, 1 + 2e-5, 0, mt["cull"])
            st["covered"] += int(n[0])
            st["terrain"] += int(n[1])
            st["blended"] += int(n[2])
        self.blend = []
        vis = np.bincount(self.id[self.id >= 0].ravel(), minlength=len(self.names))
        for st, v in zip(self.stats, vis):
            st["visible"] = int(v) + st.get("blended", 0)
        self.seconds = time.time() - t0
        return self

    def image(self):
        a = self.rgb.reshape(self.H // self.ss, self.ss, self.W // self.ss, self.ss, 3).mean((1, 3))
        return Image.fromarray(np.round(np.clip(render3d.lin_to_srgb(np.clip(a, 0, 1)), 0, 1) * 255).astype(np.uint8))

    def totals(self):
        s = [x for x in self.stats if x["name"] != "terrain" and not x["name"].startswith(("trees/", "water/", "forest/"))]
        return dict(objects=len(s), triangles=sum(x["tris"] for x in s),
                    terrain_triangles=self.stats[0]["tris"] if self.stats else 0, seconds=round(self.seconds, 1))


def difference(a, b):
    """(picture of the difference, share of the pixels changed by more than DIFF_T, mean absolute difference)."""
    A, B = np.asarray(a, np.int16), np.asarray(b, np.int16)
    d = np.abs(A - B).max(2)
    grey = (np.asarray(b.convert("L"), np.float32) * 0.35)[..., None].repeat(3, 2)
    hot = np.clip(d / 96.0, 0.35, 1.0)[..., None] * np.array([255.0, 60.0, 30.0])
    out = np.where((d > DIFF_T)[..., None], hot, grey).astype(np.uint8)
    return Image.fromarray(out), float((d > DIFF_T).mean()), float(np.abs(A - B).mean())


def side_by_side(imgs, labels):
    w, h = imgs[0].size
    out = Image.new("RGB", (w * len(imgs), h))
    for i, (im, s) in enumerate(zip(imgs, labels)):
        out.paste(im, (i * w, 0))
        d = ImageDraw.Draw(out)
        d.rectangle((i * w, 0, i * w + 9 + 7 * len(s), 20), fill=(0, 0, 0))
        d.text((i * w + 6, 5), s, fill=(255, 255, 255))
    return out


def save(im, path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    im.save(path + ".tmp", "PNG")
    os.replace(path + ".tmp", path)


def occlusion(root, views, size=(1600, 900)):
    """What of the drawn triangles of the level's shapes is wasted at every viewpoint, looking ahead and to the three
    other sides (no trees: they are stand-ins here). An object counts as hidden only as a whole, as an engine's object
    culling works; a pixel ray per screen pixel decides, against the terrain at four times its usual fineness.
    - terrain: it covers pixels, and the terrain is in front of every one of them;
    - hidden: it covers pixels, and shows none of them (terrain or any other object in front);
    - none: in the frustum by its sphere, but no pixel centre meets a face (beside the screen, sub-pixel, turned away).
    """
    L, out = Level(root), []
    for v in views:
        e, l = np.array(v["eye"], float), np.array(v["look"], float) - v["eye"]
        for turn in (0, 90, 180, 270):
            c, s = round(math.cos(math.radians(turn))), round(math.sin(math.radians(turn)))
            w = View(L, e, e + [c * l[0] - s * l[1], s * l[0] + c * l[1], l[2]], v.get("fov", 60.0), size, 1, fine=4.0)
            w.render(forest=False)
            r = dict(view=v["name"], turn=turn, objects=0, triangles=0, terrain_objects=0, terrain_triangles=0,
                     hidden_objects=0, hidden_triangles=0, none_objects=0, none_triangles=0, far_triangles=0,
                     terrain_far_triangles=0, groups={})
            for o in w.stats:
                if o["name"] == "terrain" or o["name"].startswith("water/"):
                    continue
                g = r["groups"].setdefault(o["name"].split("/")[0], [0, 0, 0])
                kinds = [""] + (["none_"] if not o["covered"] else (["terrain_"] if not o["terrain"] else [])
                                + (["hidden_"] if not o["visible"] else []))
                for k in kinds:
                    r[k + "objects"] += 1
                    r[k + "triangles"] += o["tris"]
                    if k in ("", "terrain_") and o["dist"] > 500:
                        r[k + "far_triangles"] += o["tris"]
                g[0] += o["tris"]
                g[1] += o["tris"] * ("terrain_" in kinds)
                g[2] += o["tris"] * ("hidden_" in kinds)
            out.append(r)
            print(json.dumps({k: x for k, x in r.items() if k != "groups"}), flush=True)
        _TEX.clear(), L.tex.clear(), L.stage.clear()
    return out


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "occlusion":
        with open(argv[argv.index("--views") + 1]) as f:
            res = occlusion(argv[1], json.load(f))
        with open(argv[2] + ".tmp", "w") as f:
            json.dump(res, f)
        os.replace(argv[2] + ".tmp", argv[2])
        return res
    comp = bool(argv) and argv[0] == "compare"
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    if comp:
        argv = argv[1:]
        ap.add_argument("root_a")
    ap.add_argument("root")
    ap.add_argument("out")
    ap.add_argument("--eye")
    ap.add_argument("--look")
    ap.add_argument("--views")
    ap.add_argument("--only", default="")
    ap.add_argument("--fov", type=float, default=60.0)
    ap.add_argument("--size", default="1600x900")
    ap.add_argument("--ss", type=int, default=SS)
    ap.add_argument("--no-forest", action="store_true")
    ap.add_argument("--stats")
    # negative coordinates: argparse takes "--eye -1,2,3" for an option without a value
    for i in range(len(argv) - 1):
        if argv[i] in ("--eye", "--look"):
            argv[i], argv[i + 1] = f"{argv[i]}={argv[i + 1]}", ""
    a = ap.parse_args([x for x in argv if x != ""])
    size = tuple(int(v) for v in a.size.split("x"))
    if a.views:
        with open(a.views) as f:
            views = json.load(f)
        if a.only:
            views = [v for v in views if v["name"] in a.only.split(",")]
    elif a.eye and a.look:
        views = [dict(name=None, eye=[float(v) for v in a.eye.split(",")], look=[float(v) for v in a.look.split(",")])]
    else:
        ap.error("--eye and --look, or --views")
    levels = [Level(r) for r in ([a.root_a, a.root] if comp else [a.root])]
    report = {}
    for v in views:
        shots = [View(l, v["eye"], v["look"], v.get("fov", a.fov), size, a.ss).render(not a.no_forest) for l in levels]
        out = os.path.join(a.out, v["name"] + ".png") if v["name"] else a.out
        ims = [s.image() for s in shots]
        res = dict(totals=[s.totals() for s in shots])
        if comp:
            diff, share, mean = difference(*ims)
            res.update(changed_percent=round(100 * share, 3), mean_difference=round(mean, 4))
            save(side_by_side(ims + [diff], ["A", "B", f"changed {100 * share:.2f} %"]), out)
        else:
            save(ims[0], out)
        print(v["name"] or out, json.dumps(res), flush=True)
        report[v["name"] or "view"] = res if comp else dict(res, objects=shots[0].stats)
        _TEX.clear()                                         # textures of one place only: the memory of a round of views
        for l in levels:
            l.tex.clear(), l.stage.clear()
    if a.stats:
        with open(a.stats + ".tmp", "w") as f:
            json.dump(report, f)
        os.replace(a.stats + ".tmp", a.stats)
    return report


if __name__ == "__main__":
    main()
