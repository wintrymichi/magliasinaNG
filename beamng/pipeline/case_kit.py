"""Shared kit of the second round of hand-made buildings (2026-12-19, michi: "modella altre case manualmente"):
the frame/mesh helpers of breno.py with a few more pieces (flat roofs of any outline, glass curtain walls, window
rows, solar rows, letters on a fascia) and one step runner that cuts the old pieces of the level under the new
buildings and writes the new shape pair (solid + decor), like breno_step.

A building class here has: F (a breno.Frame), build(A, g) filling self.m (solid, collision) and self.d (decor,
pictures without collision), outline() (a shapely polygon in the frame, the area to cut) and the heights ZLO / ZHI
between which old triangles go. Everything in the frame is (u, v, z): u along the front, v out of the front, z
absolute height.
"""
import json, math, os, re, shutil, time, zipfile
import numpy as np
import shapely
from PIL import Image, ImageDraw, ImageFilter
import bng
import optimize_level
import da_renato as dr
import breno as br
from breno import Frame, Ground, tint, PLASTER, ROOF, PLASTER_MEAN, TEGOLE_MEAN, ROOF_TILE
from config import LEVEL_NAME

CUT_GROUPS = ("buildings", "props/shopfronts", "props/fuel")
INTER_B = br.INTER_B
INTER_BL = br.INTER_BL
SERIF = br.SERIF
FLAT_MAT = "bld_roof_flat"
FLAT_MEAN = (156.4, 154.1, 148.5)
METAL_MEAN = (196.3, 196.3, 198.1)
font = dr._font
ctext = dr._ctext
window = br._window
glass = br._glass
shuttered = br._shuttered


class Mesh(br.Mesh):
    """breno's mesh in a frame, with flat polygons of any outline and a few compound parts."""

    def poly_flat(self, mat, pts, z, up, col, tile=1.0):
        """A flat polygon (frame u, v points, concave allowed) at height z, facing up or down."""
        poly = shapely.Polygon(pts)
        if not poly.is_valid:
            poly = poly.buffer(0)
        tris = shapely.constrained_delaunay_triangles(poly)
        for t in tris.geoms:
            P = np.array(t.exterior.coords)[:3]
            W3 = [self.F.W(p[0], p[1], z) for p in P]
            self.tri(mat, W3, (0, 0, 1 if up else -1), [(p[0] / tile, p[1] / tile) for p in P], col)

    def prism(self, mat, pts, z0, z1, col, tile=1.0, top=True, top_mat=None, top_col=None, bottom=False):
        """A vertical prism over a frame polygon: walls (outward), and its top (and bottom)."""
        self.ring(mat, pts, z0, z1, col, tile)
        if top:
            self.poly_flat(top_mat or mat, pts, z1, True, top_col or col, tile)
        if bottom:
            self.poly_flat(mat, pts, z0, False, col, tile)

    def flat_roof(self, pts, z, col, parapet=0.5, coping=0.3, wall_col=None, mat=FLAT_MAT, mean=FLAT_MEAN):
        """A flat roof over a frame polygon: the gravel slab at z and a parapet with a metal coping round it."""
        poly = shapely.Polygon(pts)
        self.poly_flat(mat, pts, z, True, tint(col, mean), tile=4.0)
        if parapet > 0:
            inner = poly.buffer(-coping, join_style="mitre")
            if inner.is_empty:
                return
            ip = np.array(inner.exterior.coords)[:-1]
            self.ring(PLASTER, pts, z - 0.05, z + parapet, tint(wall_col or (232, 232, 228), PLASTER_MEAN), 2.0)
            self.ring(PLASTER, ip, z, z + parapet, tint(wall_col or (232, 232, 228), PLASTER_MEAN), 2.0, inward=True)
            ring = poly.difference(inner)
            for t in shapely.constrained_delaunay_triangles(ring).geoms:
                P = np.array(t.exterior.coords)[:3]
                self.tri("mp_kit_metal", [self.F.W(p[0], p[1], z + parapet) for p in P], (0, 0, 1),
                         [(p[0], p[1]) for p in P], (176, 178, 180))

    def gable_roof(self, u0, u1, v0, v1, ze, zr, col, mat=ROOF, mean=TEGOLE_MEAN, over=0.5, gable_col=(236, 236, 232)):
        """A pitched roof with its ridge along u (gables at u0 / u1), eaves at ze, over the rectangle + over."""
        F = self.F
        vm = (v0 + v1) / 2
        a0, a1, b0, b1 = u0 - over, u1 + over, v0 - over, v1 + over
        rc = tint(col, mean)
        for vs, ve in ((b1, vm), (b0, vm)):
            P = [F.W(a0, vs, ze), F.W(a1, vs, ze), F.W(a1, ve, zr), F.W(a0, ve, zr)]
            P = [np.asarray(p, float) for p in P]
            n = np.cross(P[1] - P[0], P[2] - P[0])
            n = n if n[2] > 0 else -n
            L = math.hypot(abs(ve - vs), zr - ze)
            self.quad(mat, P, n, [(a0 / ROOF_TILE, 0), (a1 / ROOF_TILE, 0), (a1 / ROOF_TILE, L / ROOF_TILE),
                                  (a0 / ROOF_TILE, L / ROOF_TILE)], rc)
        gc = tint(gable_col, PLASTER_MEAN)
        for u, s in ((u0, -1), (u1, 1)):                            # the gable triangles on the walls
            P = [F.W(u, v0, ze), F.W(u, v1, ze), F.W(u, vm, zr - (zr - ze) * over / max(vm - b0, 0.1))]
            self.tri(PLASTER, P, (s * F.T[0], s * F.T[1], 0), [(v0 / 2, ze / 2), (v1 / 2, ze / 2), (vm / 2, zr / 2)], gc)
        for v, s in ((b0, -1), (b1, 1)):                            # fascia boards
            self.face(PLASTER, (a0, v, ze - 0.2), (a1, v, ze - 0.2), (a1, v, ze), (a0, v, ze), (0, s, 0),
                      tint((240, 240, 236), PLASTER_MEAN))
        self.face(PLASTER, (a0, b1, ze - 0.2), (a1, b1, ze - 0.2), (a1, b0, ze - 0.2), (a0, b0, ze - 0.2), (0, 0, -1),
                  tint((236, 236, 232), PLASTER_MEAN))

    def curtain(self, A, cell, u0, u1, z0, z1, v, facing, bay=1.5, mat="mp_kit_atlas"):
        """A glass curtain wall from u0 to u1 (on the line v), one atlas cell per bay of about `bay` m."""
        n = max(1, int(round((u1 - u0) / bay)))
        w = (u1 - u0) / n
        for i in range(n):
            self.picture(mat, u0 + (i + 0.5) * w, v, z0, w, z1 - z0, facing, A, cell, off=0.02)

    def win_row(self, A, cell, us, v, z0, w, h, facing, mat="mp_kit_cut"):
        for u in us:
            self.picture(mat, u, v, z0, w, h, facing, A, cell)

    def pv_rows(self, u0, u1, v0, v1, z, rows, tilt=10.0, depth=1.0, mat="mp_kit_pv"):
        """Rows of solar panels on a flat roof, along u, tilted to the -v side (south when v points north)."""
        if rows < 1:
            return
        step = (v1 - v0) / rows
        for i in range(rows):
            a = v0 + i * step + 0.2
            dz = depth * math.sin(math.radians(tilt))
            P = [self.F.W(u0, a, z + 0.3), self.F.W(u1, a, z + 0.3), self.F.W(u1, a + depth, z + 0.3 + dz),
                 self.F.W(u0, a + depth, z + 0.3 + dz)]
            n = np.cross(np.subtract(P[1], P[0]), np.subtract(P[2], P[0]))
            n = n if n[2] > 0 else -n
            L = u1 - u0
            self.quad(mat, P, n, [(0, 0), (L / 1.7, 0), (L / 1.7, 1), (0, 1)], (255, 255, 255))
            self.face("mp_kit_metal", (u0, a + depth, z), (u1, a + depth, z), (u1, a + depth, z + 0.3 + dz),
                      (u0, a + depth, z + 0.3 + dz), (0, 1, 0), (150, 152, 156))

    def shrub_row(self, pts, rng, col=(64, 96, 52), r=(0.8, 0.8, 0.7), z=None, g=None):
        for p in pts:
            x, y = self.F.W(p[0], p[1], 0)[:2]
            zz = z if z is not None else g(x, y)
            self.blob("mp_kit_leaf", (x, y, zz + r[2] * 0.6), r, col, rng)

    def tree(self, u, v, z, rng, h=7.0, r=2.6, col=(62, 98, 50)):
        x, y = self.F.W(u, v, 0)[:2]
        self.tube("mp_kit_bark", [(x, y, z - 0.3), (x, y, z + h * 0.55)], 0.16, (96, 78, 60), k=6)
        self.blob("mp_kit_leaf", (x, y, z + h * 0.68), (r, r, h * 0.36), col, rng)


# ------------------------------------------------------------------ textures shared by the groups
def curtain_cell(w, h, rng, frame=(70, 74, 78), mull=3, trans=None, base=(54, 64, 74), sky=36, inside=None):
    """A bay of a glass curtain wall: dark blue-grey glass with sky reflections, slim frames; trans: a transom at
    that fraction of the height; inside: a callable drawing on the glass (shelves, ceilings)."""
    im = Image.new("RGBA", (w, h), frame + (255,))
    g = glass(w - 8, h - 8, rng, base=base, sky=sky)
    if inside:
        inside(ImageDraw.Draw(g), g.size, rng)
    im.paste(g, (4, 4))
    d = ImageDraw.Draw(im)
    for k in range(1, mull):
        x = w * k // mull
        d.line([(x, 0), (x, h)], fill=frame, width=4)
    if trans:
        y = int(h * trans)
        d.line([(0, y), (w, y)], fill=frame, width=5)
    return im


def shop_inside(d, size, rng):
    """Shelves and ceiling lights behind a shop window."""
    w, h = size
    d.rectangle([0, 0, w, int(h * 0.16)], fill=(214, 214, 206))
    for x in range(8, w, 40):
        d.rectangle([x, int(h * 0.08), x + 22, int(h * 0.11)], fill=(250, 250, 240))
    for r in range(3):
        y = int(h * (0.42 + 0.17 * r))
        d.rectangle([0, y, w, y + 4], fill=(170, 170, 166))
        for i in range(w // 9):
            x = int(rng.integers(0, w))
            d.rectangle([x, y - int(rng.integers(10, 22)), x + int(rng.integers(5, 12)), y],
                        fill=tuple(int(v) for v in rng.integers(70, 240, 3)))


def office_inside(d, size, rng):
    w, h = size
    d.rectangle([0, 0, w, int(h * 0.12)], fill=(200, 202, 200))
    for x in range(10, w, 50):
        d.rectangle([x, int(h * 0.05), x + 30, int(h * 0.08)], fill=(246, 246, 238))
    if rng.random() < 0.5:
        d.rectangle([int(w * 0.1), int(h * 0.15), int(w * 0.9), int(h * 0.75)], fill=(150, 150, 144))


def letters(text, w, h, bg, fg, fnt, size, outline=None, spacing=0, rgba_bg=True):
    im = Image.new("RGBA", (w, h), bg)
    d = ImageDraw.Draw(im)
    if outline:
        d.rectangle([0, 0, w - 1, h - 1], outline=outline, width=max(4, h // 20))
    ctext(d, (0, 0, w, h), text, font(fnt, size), fg, spacing=spacing)
    return im


def base_files(rng, extra=()):
    """The small textures every group uses: white, leaves, bark, solar panels."""
    files = {"white": Image.new("RGB", (8, 8), (255, 255, 255))}
    lf = np.clip(170 + rng.normal(0, 40, (128, 128)), 40, 255)
    files["leaf"] = Image.fromarray(np.repeat(lf[..., None], 3, -1).astype(np.uint8))
    n = 512
    y, x = np.mgrid[0:n, 0:n]
    pv = np.zeros((n, n, 3), np.float32) + [30, 44, 78]
    pv[(x % 21) < 1] = [150, 160, 175]
    pv[(y % 26) < 1] = [150, 160, 175]
    pv[(x % 256) < 5] = [190, 192, 196]
    pv[(y % 435) < 5] = [190, 192, 196]
    files["pv"] = Image.fromarray(np.clip(pv, 0, 255).astype(np.uint8))
    gr = np.clip(150 + rng.normal(0, 26, (256, 256)), 60, 230)
    gr = np.asarray(Image.fromarray(gr.astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.6)), np.float32)
    files["gravel"] = Image.fromarray(np.repeat(gr[..., None], 3, -1).astype(np.uint8))
    return files


def materials(group, rel):
    """The kit's materials, named mp_<group>_*. The atlas carries every picture (signs, windows, doors)."""
    L = f"/levels/{LEVEL_NAME}/{rel}"
    t = lambda k: f"{L}/t_{group}_{k}.png"
    return [
        bng.material(f"mp_{group}_metal", color_map=t("white"), roughness=0.45, metallic=0.3, vert_color=True,
                     ground_type="METAL"),
        bng.material(f"mp_{group}_stone", color_map=t("white"), roughness=0.85, vert_color=True, ground_type="ASPHALT"),
        bng.material(f"mp_{group}_gravel", color_map=t("gravel"), roughness=0.95, vert_color=True, ground_type="GRAVEL"),
        bng.material(f"mp_{group}_atlas", color_map=t("atlas"), roughness=0.4, ground_type="METAL"),
        bng.material(f"mp_{group}_cut", color_map=t("atlas"), roughness=0.5, alpha_test=60, ground_type="METAL"),
        bng.material(f"mp_{group}_cloth", color_map=t("atlas"), roughness=0.8, double_sided=True, ground_type="METAL"),
        bng.material(f"mp_{group}_pv", color_map=t("pv"), roughness=0.15, metallic=0.5, ground_type="METAL"),
        bng.material(f"mp_{group}_leaf", color_map=t("leaf"), roughness=0.9, vert_color=True, ground_type="GRASS"),
        bng.material(f"mp_{group}_bark", color_map=t("white"), roughness=0.9, vert_color=True, ground_type="WOOD"),
    ]


# ------------------------------------------------------------------ the step
def _rename(mesh, group):
    """The kit writes the materials as mp_kit_*: they become mp_<group>_* in the group's shape."""
    out = dr.Mesh()
    for mat, L in mesh.parts.items():
        name = mat.replace("mp_kit_", f"mp_{group}_")
        D = out.parts.setdefault(name, ([], [], [], []))
        for k in range(4):
            D[k].extend(L[k])
    return out


def push_back(s, pos, blds):
    """(DAE text, wall vertices moved): what of the level's walls stands out of a facade laid on them goes back onto
    the facade's line (facciate.building)."""
    if not blds:
        return s, 0
    V, _, _, _, parts, _ = optimize_level.parse(s)
    wall = np.zeros(len(V), bool)
    for mat, ix in parts:
        if not mat.startswith("bld_roof"):
            wall[ix[:, 0]] = True
    for mat, ix in parts:
        if mat.startswith("bld_roof"):
            wall[ix[:, 0]] = False
    W = V0 = V + pos
    for b in blds:
        moved = b.push_back(W, wall)
        W = W if moved is None else moved
    n = int((np.abs(W - V0).max(1) > 1e-4).sum())
    if not n:
        return s, 0
    # the position array of the first geometry, the one optimize_level.parse reads
    m = re.search(r'(<float_array id="g-pa"[^>]*>)([^<]*)(</float_array>)', s)
    text = " ".join("%.4f" % x for x in (W - pos).ravel())
    return s[:m.start(2)] + text + s[m.end(2):], n


def run_step(group, buildings, textures, root, report=None, origin_z=None, near=60.0, mats=None, wide=()):
    """Cut the old pieces under `buildings` and write the group's shapes, textures, materials and items.
    textures(): (files {key: PIL image}, Atlas); the files become t_<group>_<key>.png. wide: more groups of the level
    (fences, garden walls, boards), cut only by the buildings with WIDE = True."""
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    rel = f"art/shapes/{group}"
    shape, dshape = f"{lv}/{rel}/{group}.dae", f"{lv}/{rel}/{group}_decor.dae"
    if shape in zi.NameToInfo:
        print(f"{group}: the level has the buildings already, nothing done", flush=True)
        return 0
    files, A = textures()
    files["atlas"] = A.im
    g = Ground(root, lv)
    blds = [B() for B in buildings]
    new_files, stats = {}, {"removed": {}}
    gone, drop = set(), {}
    outlines = [(b, b.outline()) for b in blds]
    # a building may cut the shop fronts and fuel props of the level over a wider area than its own pieces
    # (prop_outline(), frame polygon: the automatic shop front of its shop on another face, its props)
    prop_outlines = [(b, b.prop_outline() if hasattr(b, "prop_outline") else o) for b, o in outlines]

    # low walls of the level that run through an open ground floor: wall_outline(), frame polygon
    yards = [(b, b.wall_outline()) for b in blds if hasattr(b, "wall_outline")]
    groups = (*CUT_GROUPS, *wide, *(("walls",) if yards else ()))

    def rule_of(outs):
        def rule(c):
            r = np.zeros(c.shape[:-1], bool)
            for b, o in outs:
                u, v = b.F.uv(c)
                lo, hi = (b.PROP_ZLO, b.PROP_ZHI) if outs is prop_outlines and hasattr(b, "PROP_ZLO") else (b.ZLO, b.ZHI)
                r |= shapely.contains_xy(o, u, v) & (c[..., 2] < hi) & (c[..., 2] > lo)
            return r
        return rule

    centres = [b.F.W(*np.asarray(o.centroid.coords[0]), 0)[:2] for b, o in outlines]
    for f in zi.namelist() if near > 0 else ():      # near=0: a group that cuts nothing
        if not f.endswith("items.level.json") or not any(f"/MissionGroup/{grp}/" in f for grp in groups):
            continue
        for l in zi.read(f).decode("utf-8").splitlines():
            if not l.strip():
                continue
            o = json.loads(l)
            sn = o.get("shapeName", "").lstrip("/")
            if o.get("class") != "TSStatic" or sn not in zi.NameToInfo or not sn.endswith(".dae"):
                continue
            if any(abs(x) > 1e-6 for x in (o.get("rotationMatrix") or [1, 0, 0, 0, 1, 0, 0, 0, 1])[1:4]):
                continue
            pos = np.asarray(o.get("position", [0, 0, 0]), np.float64)
            s = zi.read(sn).decode("utf-8")
            V = optimize_level.parse(s)[0] + pos
            if not any((np.hypot(V[:, 0] - c[0], V[:, 1] - c[1]) < near).any() for c in centres):
                continue
            low = "/MissionGroup/walls/" in f
            if (low and yards) or any(f"/MissionGroup/{grp}/" in f for grp in wide):
                outs = [(b, o) for b, o in outlines if getattr(b, "WIDE", False)] if not low or "walls" in wide else []
                outs = outs + (yards if low else [])
            elif "/MissionGroup/props/" in f:
                outs = prop_outlines
            elif f.endswith("/MissionGroup/buildings/items.level.json"):
                # the building shells: a shop front laid on a kept building (KEEP_WALLS) leaves them whole, or a
                # wall face standing a little out of the facade line loses a tall triangle (a slot up to the eaves)
                # (shell_outline(): what stands out of a kept wall in the shell, its balconies, goes all the same)
                outs = [(b, b.shell_outline() if hasattr(b, "shell_outline") else o) for b, o in outlines
                        if not getattr(b, "KEEP_WALLS", False) or hasattr(b, "shell_outline")]
            else:
                outs = outlines
            npush = 0
            if f.endswith("/MissionGroup/buildings/items.level.json"):
                every = np.ones(len(V), bool)
                s, npush = push_back(s, pos, [b for b in blds if hasattr(b, "push_back") and b.push_back(V, every) is not None])
            if not outs and not npush:
                continue
            s2, nrem = s, 0
            if outs:
                s2, nrem, _ = dr.rewrite_dae(s, pos, rule_of(outs))
            if npush:
                stats.setdefault("pushed_back", {})[sn.rsplit("/", 1)[1]] = npush
            if nrem:
                stats["removed"][sn.rsplit("/", 1)[1]] = nrem
            if nrem or npush:
                if "<triangles" in s2:
                    new_files[sn] = s2.encode("utf-8")
                else:
                    gone.add(sn)
                    drop.setdefault(f, set()).add(o.get("persistentId"))
    for f, ids in drop.items():
        keep = [l for l in zi.read(f).decode("utf-8").splitlines() if l.strip() and json.loads(l).get("persistentId") not in ids]
        new_files[f] = ("\n".join(keep) + "\n").encode("utf-8")
    stats["objects_dropped"] = sorted(x.rsplit("/", 1)[1] for x in gone)
    print(f"{group}: old pieces removed {stats['removed']}, emptied shapes dropped {stats['objects_dropped']}", flush=True)
    m_all, d_all = dr.Mesh(), dr.Mesh()
    for b in blds:
        b.m, b.d = Mesh(b.F), Mesh(b.F)
        b.build(A, g)
        for src, dst in ((b.m, m_all), (b.d, d_all)):
            for mat, L in src.parts.items():
                D = dst.parts.setdefault(mat, ([], [], [], []))
                for k in range(4):
                    D[k].extend(L[k])
    m_all, d_all = _rename(m_all, group), _rename(d_all, group)
    tmpd = os.path.join(os.environ.get("TEMP", "/tmp"), f"{group}_{os.getpid()}")
    os.makedirs(tmpd, exist_ok=True)
    for key, im in files.items():
        p = os.path.join(tmpd, f"t_{group}_{key}.png")
        im.save(p)
        new_files[f"{lv}/{rel}/t_{group}_{key}.png"] = open(p, "rb").read()
    c = np.mean(centres, 0)
    if origin_z is None:
        origin_z = round(g(c[0], c[1]))
    origin = np.array([c[0], c[1], origin_z])
    items = []
    for mesh, sp, name, col in ((m_all, shape, group, True), (d_all, dshape, group + "_decor", False)):
        mb = mesh.builder(origin)
        stats[f"triangles_{name}"] = mb.triangle_count()
        p = os.path.join(tmpd, name + ".dae")
        mb.write_dae(p, name=name, origin=origin, detail=2, orient=False)
        new_files[sp] = open(p, "rb").read()
        o = bng.tsstatic("/" + sp, origin, collision=col)
        o["__parent"] = group
        items.append(o)
    p = os.path.join(tmpd, "m.json")
    bng.write_materials(p, (mats or materials)(group, rel))
    new_files[f"{lv}/{rel}/{group}.materials.json"] = open(p, "rb").read()
    shutil.rmtree(tmpd, ignore_errors=True)
    props_items = f"{lv}/main/MissionGroup/props/items.level.json"
    groups = [json.loads(l) for l in zi.read(props_items).decode("utf-8").splitlines() if l.strip()]
    if group not in {x.get("name") for x in groups}:
        groups.append({"name": group, "class": "SimGroup", "persistentId": bng.pid(), "__parent": "props"})
    new_files[props_items] = ("\n".join(json.dumps(x, separators=(",", ":")) for x in groups) + "\n").encode("utf-8")
    new_files[f"{lv}/main/MissionGroup/props/{group}/items.level.json"] = \
        ("\n".join(json.dumps(o, separators=(",", ":")) for o in items) + "\n").encode("utf-8")
    with zi.writer() as zo:
        for inf in zi.infolist():
            if inf.filename in gone:
                continue
            if inf.filename in new_files:
                zo.writestr(inf, new_files.pop(inf.filename))
            else:
                zo.keep(inf)
        now = time.localtime()[:6]
        for name, data in sorted(new_files.items()):
            zo.writestr(zipfile.ZipInfo(name, now), data)
    print("%s: %d + %d triangles, written in %.0f s" % (group, stats[f"triangles_{group}"],
                                                         stats[f"triangles_{group}_decor"], time.time() - t0), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(stats, open(report, "w"), indent=1)
    return 0
