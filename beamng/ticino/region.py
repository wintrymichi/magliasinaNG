"""Ticino region: several zone levels (zones/ti/<zone>.json, each built in full by zone_build.yml) joined into the
streaming level `ticino` (the same layout as blocks.py makes from one level, README.md).

Every zone was built over its core (4 x 4 blocks of 1,920 m) + 300 m, on an 8,192 terrain round it; the cores tile
the Malcantone's grid without gaps. So each zone gives only what lies in its core:
  - its terrain blocks (heights put on one height scale for all, layers on one list of terrain materials), and the
    blocks of its terrain beyond its core where no zone of the region has a core (the region's border);
  - the objects in the core: a shape used by one object only (the merged shapes of 384 / 1,152 m chunks, which reach
    across the core's edge) keeps the triangles whose centre lies in the core (clip_dae), copied under z/<zone>/;
    a shape used by several objects and the game's own shapes go by the object's position;
  - its forest items, per 384 m tile (tiles/t_<cx>_<cy>.trees.json): the mod makes them round the car (forest.lua)
    instead of one Forest of millions of items;
  - its roads (DecalRoads) cut exactly at the core's edge and welded to the neighbour's (region_net.py), its water
    blocks cut to the core, its sounds, spawn points, signals, parking spots and fuel stations in the core.
The files every zone has alike (materials, textures, the game's sky, ground cover) are taken once.

    python region.py --zones ti_0_0 ti_1_0 ... --src <folder with levels/<zone>/ of each> --out <folder>

--out gets levels/ticino/ (hard links to the sources where a file is copied unchanged); pack_region.py splits it into
mod zips under 2 GB. The sources are never written to.
"""
import argparse
import collections
import json
import math
import os
import re
import shutil
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import blocks  # noqa: E402
import cdae_cut  # noqa: E402
import region_net  # noqa: E402
from blocks import LEVEL, STREAMED, log, wopen, link_or_copy, read_ndjson, scene_files, quat_conj_from_rows  # noqa: E402

GRID_CFG = os.path.join(HERE, "zones", "malcantone.json")     # the grid, the window and the groups' radii
ZONE_DIR = os.path.join(HERE, "zones", "ti")
DROP_GROUPS = ("level_objects/backdrop",)     # each zone's far backdrop: the far ground tiles stand for it
FOREST_ROW_DIGITS = 2
SKIP_FILES = ("theTerrain.ter", "theTerrain.terrain.json", "signals.json", "signalControllerDefinitions.json",
              "city.sites.json", "facilities.sites.json", "main.decals.json", "facilities/facilities.facilities.json")
# the marks the pipeline's perf_* steps leave in a level (perf_clean: art/clean.txt)
SKIP_MARKS = ("art/perf_", "art/clean.txt", "finish_steps.json", "drive_check.json")
# the game's street lamps, benches and delineators: the zones built before carryover.zone_materials have no definition
# of their materials (red "missing texture" models in the first region, 2026-10-28)
VANILLA_SHAPES = os.path.join(HERE, "..", "dati", "vanilla_shape_materials.json")
VANILLA_REL = "art/shapes/props/vanilla.materials.json"


# a streamed shape of a single object bigger than this is cut into squares of SPLIT_M (half a 384 m tile): michi's
# wave, 2026-10-29 (stream.lua makes the near rings first, and a small piece costs a quarter of a big one)
SPLIT_BYTES = 2_000_000
SPLIT_BYTES_CDAE = 1_050_000    # the same shapes compiled: 0.53 of the .dae (ti_1_7: 951 -> 510 MB)
SPLIT_M = 192.0
# a compiled piece still bigger than this (20 ms/MB in the frame that makes it: 101 ms for 5 MB of Mendrisio's houses, PC
# 2026-12-23) is cut again into squares of 96 m, or of 64 m when it is no wider than SPLIT_FINE_NARROW_M (the 128 m
# tiles of the terrain skin): about four pieces each (64 m for all made nine, with seven times the materials to draw). Its
# levels are drawn to the same distances. 0: not (slice option --split-fine)
SPLIT_FINE_BYTES = 2_000_000
SPLIT_FINE_NARROW_M = 150.0
WARM_MATERIALS = ("mp_ch_", "mp_fuel_")   # sign and fuel station materials (412 sign PNGs cooked while driving)


# ------------------------------------------------------------------ the zones
class Src:
    """One built zone: its level folder, its terrain, its core."""

    def __init__(self, name, root, grid, light=False):
        """light: no terrain heights and layers (region_base.py has only the zone's scene and small files)."""
        self.name = name
        self.cfg = json.load(open(os.path.join(ZONE_DIR, name + ".json")))
        self.dir = os.path.join(root, "levels", self.cfg["level"])
        self.level = self.cfg["level"]
        self.scene = scene_files(self.dir)
        self.tb = next(o for objs in self.scene.values() for o in objs if o.get("class") == "TerrainBlock")
        self.z0, self.maxh = float(self.tb["position"][2]), float(self.tb["maxHeight"])
        if light:
            tj = json.load(open(os.path.join(self.dir, "theTerrain.terrain.json")))
            self.n, self.H, self.L, self.materials = int(tj["size"]), None, None, tj["materials"]
        else:
            self.n, self.H, self.L, self.materials = blocks.read_ter(self.dir, self.tb)
        self.mats = json.load(open(os.path.join(self.dir, "art", "terrains", "main.materials.json")))
        x0, y0, x1, y1 = self.cfg["core_local"]
        self.core = (x0, y0, x1, y1)
        bx0, by0, nbk = self.cfg["core_blocks"]
        self.core_blocks = {(bx0 + i, by0 + j) for i in range(nbk) for j in range(nbk)}
        # the zone's terrain in global samples
        self.ox = int(round((float(self.tb["position"][0]) - grid.x0) / grid.sq))
        self.oy = int(round((float(self.tb["position"][1]) - grid.y0) / grid.sq))
        assert abs(self.ox * grid.sq + grid.x0 - float(self.tb["position"][0])) < 1e-3, "off the grid"
        self.prefix = f"/levels/{self.level}/"
        self.grid = grid

    def in_core(self, x, y):
        x0, y0, x1, y1 = self.core
        return x0 <= x < x1 and y0 <= y < y1

    def core_cell(self, cx, cy):
        """The 384 m tile (cx, cy) moved into the core: a zone writes only the tiles of its own core (an object in the
        core whose shape's box centre lies beyond it, region_slice.py)."""
        x0, y0, x1, y1 = self.core
        g = self.grid
        lo = g.cell_of(x0 + 1e-6, y0 + 1e-6)
        hi = g.cell_of(x1 - 1e-6, y1 - 1e-6)
        return min(max(cx, lo[0]), hi[0]), min(max(cy, lo[1]), hi[1])

    def path(self, level_path):
        """The file of a level path of this zone (None if not one of its own)."""
        if not level_path.startswith(self.prefix):
            return None
        return os.path.join(self.dir, *level_path[len(self.prefix):].split("/"))


# ------------------------------------------------------------------ terrain
def height_scale(srcs):
    z0 = math.floor(min(s.z0 for s in srcs))
    top = math.ceil(max(s.z0 + s.maxh for s in srcs))
    return float(z0), float(top - z0)


def layer_list(srcs):
    out = []
    for s in srcs:
        for m in s.materials:
            if m not in out:
                out.append(m)
    assert len(out) < 255, "too many terrain materials"
    return out


def write_blocks(grid, srcs, Z0, MAXH, layers, out_dir, owner=None):
    """The blocks of every zone's core, then the border blocks of their terrains no core covers. {(bx, by): src}.
    owner: the blocks to write and their zone, given (region_slice.py: the plan decides)."""
    os.makedirs(out_dir, exist_ok=True)
    B = grid.B
    if owner is None:
        owner = {}
        for s in srcs:
            for k in s.core_blocks:
                owner[k] = s
        for s in srcs:                           # the border: whole blocks inside the zone's terrain
            for by in range(math.ceil(s.oy / B), (s.oy + s.n) // B):
                for bx in range(math.ceil(s.ox / B), (s.ox + s.n) // B):
                    owner.setdefault((bx, by), s)
    for (bx, by), s in sorted(owner.items()):
        r = by * B - s.oy + np.arange(B)
        c = bx * B - s.ox + np.arange(B)
        h = np.asarray(s.H[r[0]:r[-1] + 1, c[0]:c[-1] + 1], np.float64) / 65535.0 * s.maxh + s.z0
        q = np.clip(np.round((h - Z0) / MAXH * 65535.0), 0, 65535).astype("<u2")
        lut = np.full(256, 255, np.uint8)
        for i, m in enumerate(s.materials):
            lut[i] = layers.index(m)
        lay = lut[np.asarray(s.L[r[0]:r[-1] + 1, c[0]:c[-1] + 1])]
        with wopen(os.path.join(out_dir, f"t_{bx}_{by}.bin"), "wb") as f:
            f.write(q.tobytes())
            f.write(np.ascontiguousarray(lay).tobytes())
    log("terrain blocks:", len(owner), "(cores %d)" % sum(len(s.core_blocks) for s in srcs))
    return owner


def global_maps(s):
    """{texture key: (material internalName, level path)} of the zone's terrain maps that span its whole terrain."""
    out = {}
    for m in s.mats.values():
        if m.get("class") == "TerrainMaterial" and float(m.get("baseColorBaseTexSize", 0)) >= 2048:
            tex = m["baseColorBaseTex"]
            out[os.path.splitext(os.path.basename(tex))[0]] = tex
    return out


def write_base_maps(grid, owner, srcs, out_dir):
    """Per block, the colour map of each global base texture of its zone (blocks.base_maps, with the zone's terrain
    offset). Returns the texture keys."""
    from scipy.ndimage import map_coordinates
    os.makedirs(out_dir, exist_ok=True)
    nb_px = grid.B // grid.SPP
    keys = set()
    by_src = collections.defaultdict(list)
    for k, s in owner.items():
        by_src[s.name].append(k)
    for s in srcs:
        extent_m = s.n * grid.sq
        for key, tex in global_maps(s).items():
            keys.add(key)
            img = blocks.load_png_rgb(s.path(tex))[::-1].astype(np.float32)
            npx = img.shape[0]
            px_m = extent_m / npx
            for bx, by in by_src[s.name]:
                xs = ((bx * grid.B - s.ox) + (np.arange(nb_px) + 0.5) * grid.SPP) * grid.sq
                ys = ((by * grid.B - s.oy) + (np.arange(nb_px) + 0.5) * grid.SPP) * grid.sq
                u = np.clip(xs / px_m - 0.5, 0, npx - 1)
                v = np.clip(ys / px_m - 0.5, 0, npx - 1)
                V, U = np.meshgrid(v, u, indexing="ij")
                out = np.stack([map_coordinates(img[..., k], [V, U], order=1, mode="nearest") for k in range(3)], -1)
                p = os.path.join(out_dir, f"{key}_{bx}_{by}.rgb")
                if os.path.lexists(p):
                    os.remove(p)
                np.clip(np.round(out), 0, 255).astype("u1").tofile(p)
        log("base maps of", s.name)
    return sorted(keys)


def write_far(grid, owner, srcs, layers, out_dir):
    """blocks.write_far over the cells of the written blocks, each from its zone. Returns the cell keys."""
    step = int(grid.cfg.get("far_step_samples", 8))
    C = grid.C
    k = C // step + 1
    os.makedirs(out_dir, exist_ok=True)
    per_block = grid.B // C
    keys = []
    for s in srcs:
        mean = layer_colors(s)
        gmaps = {}
        for m in s.mats.values():
            if m.get("class") == "TerrainMaterial" and float(m.get("baseColorBaseTexSize", 0)) >= 2048:
                gmaps[m["internalName"]] = blocks.load_png_rgb(s.path(m["baseColorBaseTex"]))[::-1] / 255.0
        lut = np.array([mean.get(mn, np.array([0.4, 0.45, 0.3])) for mn in s.materials])
        for (bx, by), o in owner.items():
            if o is not s:
                continue
            for j in range(per_block):
                for i in range(per_block):
                    gcx, gcy = bx * per_block + i, by * per_block + j
                    r = np.clip(gcy * C - s.oy + np.arange(k) * step, 0, s.n - 1)
                    c = np.clip(gcx * C - s.ox + np.arange(k) * step, 0, s.n - 1)
                    h = s.H[r][:, c].astype(np.float64) / 65535.0 * s.maxh + s.z0
                    lay = s.L[r][:, c].astype(np.int64)
                    lay = np.where(lay < len(lut), lay, 0)
                    col = lut[lay]
                    for li, mn in enumerate(s.materials):
                        if mn in gmaps:
                            sel = lay == li
                            if sel.any():
                                g = gmaps[mn]
                                f = g.shape[0] / s.n
                                rr, cc = np.meshgrid((r * f).astype(int), (c * f).astype(int), indexing="ij")
                                col[sel] = g[np.clip(rr, 0, g.shape[0] - 1), np.clip(cc, 0, g.shape[1] - 1)][sel]
                    blocks.far_cell(os.path.join(out_dir, f"f_{gcx}_{gcy}.cdae"), h, col, k, step, grid.sq,
                                    blocks.far_normals(s.H, r, c, step, grid.sq, s.z0, s.maxh))
                    keys.append(f"{gcx}_{gcy}")
        log("far ground of", s.name)
    blocks.bng.write_materials(os.path.join(out_dir, "far.materials.json"), [blocks.far_material()])
    return keys


def layer_colors(s):
    out = {}
    for m in s.mats.values():
        if m.get("class") == "TerrainMaterial":
            p = s.path(m["baseColorBaseTex"])
            if p and os.path.exists(p):
                out[m["internalName"]] = blocks.load_png_rgb(p).reshape(-1, 3).mean(0) / 255.0
    return out


def terrain_mats(srcs, layers):
    """{object name: material} of every terrain layer (the first zone that has it) with the zone it came from."""
    out, frm = {}, {}
    for name in layers:
        for s in srcs:
            hit = next(((k, m) for k, m in s.mats.items() if m.get("class") == "TerrainMaterial"
                        and m.get("internalName") == name), None)
            if hit:
                out[hit[0]] = hit[1]
                frm[hit[0]] = s
                break
    s0 = srcs[0]
    for k, m in s0.mats.items():
        if m.get("class") == "TerrainMaterialTextureSet":
            out[k] = m
            frm[k] = s0
    return out, frm


def window_materials(grid, mats, frm, base_keys, dst, px=None):
    """blocks.terrain_materials + blocks.resized_textures for materials taken from several zones. px: the texture set's
    base slot (and every base texture's) size, default the built window's base map (grid.W // grid.SPP)."""
    from PIL import Image
    px = px or grid.W // grid.SPP
    out = {}
    done = set()
    os.makedirs(dst, exist_ok=True)
    for k, m in mats.items():
        s = frm[k]
        m = json.loads(json.dumps(m).replace(s.prefix, f"/levels/{LEVEL}/"))
        if m.get("class") == "TerrainMaterialTextureSet":
            m["baseTexSize"] = [px, px]
            m["name"] = LEVEL + "TerrainMaterialTextureSet"
            out[m["name"]] = m
            continue
        src_m = mats[k]
        for f in ("baseColor", "normal", "roughness", "ao", "height"):
            tex = src_m.get(f + "BaseTex")
            if not tex:
                continue
            key = os.path.splitext(os.path.basename(tex))[0]
            m[f + "BaseTex"] = f"/levels/{LEVEL}/art/terrains/w/{key}.png"
            if key in done:
                continue
            done.add(key)
            img = Image.open(s.path(tex))
            if f == "baseColor" and key in base_keys:
                img = Image.new("RGB", (px, px),
                                tuple(int(v) for v in np.asarray(img.convert("RGB")).reshape(-1, 3).mean(0)))
            else:
                img = img.resize((px, px), Image.LANCZOS)
            with wopen(os.path.join(dst, key + ".png"), "wb") as fo:
                img.save(fo, "PNG")
        key = os.path.splitext(os.path.basename(src_m["baseColorBaseTex"]))[0]
        size = (grid.W if grid.cfg.get("base_size_unit", "samples") == "samples" else grid.W * grid.sq) \
            if key in base_keys else src_m.get("baseColorBaseTexSize", 256)
        for f, tex in src_m.items():        # detail and macro pictures the level draws itself (bank_ground.py): as they are
            if f.endswith("Tex") and not f.endswith("BaseTex") and str(tex).startswith(s.prefix) and tex not in done:
                done.add(tex)
                link_or_copy(s.path(tex), os.path.join(os.path.dirname(dst), os.path.basename(tex)))
        for f in ("baseColor", "normal", "roughness", "ao", "height"):
            if f + "BaseTexSize" in m:
                m[f + "BaseTexSize"] = size
        out[k] = m
    log("terrain materials:", len(out), "textures at", px, "px, with the detail pictures:", len(done))
    return out


# ------------------------------------------------------------------ shapes
_GEOM = re.compile(rb"<geometry[ >].*?</geometry>", re.S)
_TRI = re.compile(rb'(<triangles[^>]*count=")(\d+)("[^>]*>)(.*?)(<p>)([^<]*)(</p>\s*</triangles>)', re.S)
_INPUT = re.compile(rb'<input semantic="([A-Z]+)" source="#([^"]+)" offset="(\d+)"')


def _tri_blocks(data, pos, q, scale):
    """Every <triangles> block of a DAE: (geometry match, triangles match, index array (n, 3, stride), centres (n, 3)
    of its triangles in the world, the object at pos / q / scale)."""
    R = blocks_rot(q)
    sc = np.asarray(scale if scale is not None else [1, 1, 1], np.float64)
    p0 = np.asarray(pos, np.float64)
    out = []
    for gm in _GEOM.finditer(data):
        geo = gm.group(0)
        vm = re.search(rb'<vertices id="[^"]+">\s*<input semantic="POSITION" source="#([^"]+)"', geo)
        if not vm:
            continue
        sm = re.search(rb'<source id="' + re.escape(vm.group(1)) + rb'">\s*<float_array[^>]*>([^<]*)</float_array>', geo)
        if not sm:
            continue
        P = np.array(sm.group(1).split(), np.float64).reshape(-1, 3) * sc
        if R is not None:
            P = P @ R.T
        P = P + p0
        for tm in _TRI.finditer(geo):
            inputs = _INPUT.findall(tm.group(4) + tm.group(0))
            stride = max(int(o) for _, _, o in inputs) + 1
            voff = next(int(o) for s, _, o in inputs if s == b"VERTEX")
            idx = np.array(tm.group(6).split(), np.int64).reshape(-1, 3, stride)
            out.append((gm, tm, idx, P[idx[:, :, voff]].mean(1)))
    return out


def _write_kept(data, tris, masks, dst, compact=False, near=None):
    """Writes data to dst with only the triangles of each block whose mask is True (masks parallel to tris).
    compact: each geometry keeps only the vertices (and normals, uvs, colours) its kept triangles use: a shape cut
    into many pieces would otherwise carry all its vertices in every piece. near (x, y): the triangle of no area a
    block with nothing kept needs stands on the corner of its triangle nearest to it (in the piece, not somewhere
    in the whole shape, where the collision cells would count it)."""
    out, last = [], 0
    by_geo = collections.defaultdict(list)
    for (gm, tm, idx, c), ok in zip(tris, masks):
        by_geo[gm.start()].append((gm, tm, idx, ok, c))
    for g0 in sorted(by_geo):
        items = by_geo[g0]
        gm = items[0][0]
        geo = gm.group(0)
        sels, drop = [], []
        for _, tm, idx, ok, c in items:
            sel = idx[ok]
            sels.append(sel)
            drop.append(not len(sel))
        # a block with nothing kept goes: every material block is a draw call per frame and shadow cascade, and the
        # pieces of a sign or prop shape (hundreds of materials) each kept all of them as triangles of no area: the
        # 103 props of Lugano cost ~35 ms a frame (PC test 2026-10-30). Only a geometry left with no block at all
        # keeps one triangle of no area (a geometry needs one)
        if all(drop):
            n = next((i for i, (_, _, idx, _, _) in enumerate(items) if len(idx)), None)
            if n is None:                       # (blocks of no triangles in the source stay as they are)
                drop = [False] * len(items)
            else:
                idx, c = items[n][2], items[n][4]
                k = 0 if near is None else int(np.argmin((c[:, 0] - near[0]) ** 2 + (c[:, 1] - near[1]) ** 2))
                sel = idx[k:k + 1].copy()
                sel[:, :, :] = sel[:, :1, :]
                sels[n], drop[n] = sel, False
        sels_kept = [s_ for s_, d in zip(sels, drop) if not d]
        items_kept = [it for it, d in zip(items, drop) if not d]
        remap = _compact(geo, items_kept, sels_kept) if compact else None
        if remap is None and all(it[3].all() for it in items):
            continue
        parts, glast = [], 0
        for (_, tm, idx, ok, _), sel, d in zip(items, sels, drop):
            if d:                               # the whole <triangles> element goes
                parts.append(geo[glast:tm.start()])
                glast = tm.end()
                continue
            if remap is None and ok.all():
                continue
            if remap is not None:
                sel = sel.copy()
                for off, m in remap["offsets"].items():
                    sel[:, :, off] = m[sel[:, :, off]]
            body = " ".join(map(str, sel.reshape(-1).tolist())).encode()
            parts.append(geo[glast:tm.start()])
            parts.append(tm.group(1) + str(len(sel)).encode() + tm.group(3) + tm.group(4) + tm.group(5) + body
                         + tm.group(7))
            glast = tm.end()
        parts.append(geo[glast:])
        geo2 = b"".join(parts)
        if remap is not None:
            for sid, keep in remap["sources"].items():
                geo2 = _cut_source(geo2, sid, keep)
        out.append(data[last:gm.start()])
        out.append(geo2)
        last = gm.end()
    out.append(data[last:])
    with wopen(dst, "wb") as f:
        f.write(b"".join(out))


def _compact(geo, items, sels):
    """{"offsets": {offset: old -> new index array}, "sources": {source id: old indices kept}} of a geometry whose
    kept triangles are sels, or None when it cannot be compacted (a source read at offsets of different meaning)."""
    vm = re.search(rb'<vertices id="([^"]+)">(.*?)</vertices>', geo, re.S)
    if not vm or len(re.findall(rb"<input ", vm.group(2))) != 1:
        return None
    pos_src = re.search(rb'source="#([^"]+)"', vm.group(2)).group(1)
    src_of = {}                                  # offset -> source id
    for it in items:
        tm = it[1]
        for sem, sid, off in _INPUT.findall(tm.group(4) + tm.group(0)):
            sid = pos_src if sem == b"VERTEX" else sid
            if src_of.setdefault(int(off), sid) != sid:
                return None
    if any(not re.search(_SRC % re.escape(sid), geo, re.S) for sid in set(src_of.values())):
        return None                              # a source with no float array and accessor as bng.write_dae writes
    used = collections.defaultdict(list)
    for sel in sels:
        for off, sid in src_of.items():
            used[sid].append(sel[:, :, off].reshape(-1))
    sources, maps = {}, {}
    for sid, lists in used.items():
        keep = np.unique(np.concatenate(lists))
        m = np.full(int(keep.max()) + 1, -1, np.int64)
        m[keep] = np.arange(len(keep))
        sources[sid], maps[sid] = keep, m
    return {"offsets": {off: maps[sid] for off, sid in src_of.items()}, "sources": sources}


_SRC = rb'(<source id="%s">\s*<float_array[^>]*count=")(\d+)("[^>]*>)([^<]*)(</float_array>.*?<accessor[^>]*count=")(\d+)("[^>]*stride=")(\d+)'


def _cut_source(geo, sid, keep):
    """geo with the float array of source sid cut to the elements keep (its accessor's stride)."""
    m = re.search(_SRC % re.escape(sid), geo, re.S)
    if not m:
        raise ValueError(f"source {sid!r} not found")
    stride = int(m.group(8))
    vals = m.group(4).split()
    A = np.array(vals, dtype=object).reshape(-1, stride)[keep]
    body = b" ".join(A.reshape(-1).tolist())
    rep = (m.group(1) + str(A.size).encode() + m.group(3) + body + m.group(5) + str(len(A)).encode() + m.group(7)
           + m.group(8))
    return geo[:m.start()] + rep + geo[m.end():]


def _in_rect(c, rect):
    x0, y0, x1, y1 = rect
    return (c[:, 0] >= x0) & (c[:, 0] < x1) & (c[:, 1] >= y0) & (c[:, 1] < y1)


def clip_dae(src, dst, pos, q, scale, rect):
    """Writes src to dst with the triangles whose centre (in the world, the object at pos / q / scale) lies in rect
    (x0, y0, x1, y1). Returns the share kept (1.0: dst is a link to src; 0: nothing written)."""
    if src.lower().endswith(".cdae"):
        d, col, levels = cdae_cut.read(src)
        cs = cdae_cut.centres(levels, pos, blocks_rot(q), scale)
        masks = [_in_rect(c, rect) for c in cs]
        total, kept = sum(map(len, masks)), sum(int(m.sum()) for m in masks)
        if not kept:
            return 0.0
        if kept == total:
            link_or_copy(src, dst)
            return 1.0
        cdae_cut.write_kept(d, col, levels, masks, dst, cs=cs, near=(np.clip(pos[0], rect[0], rect[2]),
                                                                     np.clip(pos[1], rect[1], rect[3])))
        return kept / total
    data = open(src, "rb").read()
    tris = _tri_blocks(data, pos, q, scale)
    masks = [_in_rect(c, rect) for _, _, _, c in tris]
    total = sum(len(m) for m in masks)
    kept = sum(int(m.sum()) for m in masks)
    if total == 0 or kept == 0:
        return 0.0
    if kept == total:
        link_or_copy(src, dst)
        return 1.0
    _write_kept(data, tris, masks, dst)
    return kept / total


def split_dae(src, dst, pos, q, scale, rect, x0, y0, step, same_distance=False):
    """The triangles of src in rect, cut into squares of step m from (x0, y0) by their centres: one file per square,
    dst with _q<i>_<j> before .dae / .cdae. Returns [((i, j), path, triangles)] ([] when nothing lies in rect), or the share
    kept as clip_dae (dst written as clip_dae writes it) when the kept triangles reach less than a square across (a
    128 m skin tile: cutting it gains nothing)."""
    compiled = src.lower().endswith(".cdae")
    if compiled:
        d, col, levels = cdae_cut.read(src)
        centres = cdae_cut.centres(levels, pos, blocks_rot(q), scale)
    else:
        data = open(src, "rb").read()
        tris = _tri_blocks(data, pos, q, scale)
        centres = [c for _, _, _, c in tris]
    masks = [_in_rect(c, rect) for c in centres]
    cs = [c[m] for c, m in zip(centres, masks)]
    cs = np.concatenate(cs) if cs else np.zeros((0, 3))
    if len(cs) and (cs[:, :2].max(0) - cs[:, :2].min(0)).max() < step:
        total = sum(len(m) for m in masks)
        if len(cs) == total:
            link_or_copy(src, dst)
            return 1.0
        if compiled:
            cdae_cut.write_kept(d, col, levels, masks, dst, cs=centres, near=cs[0, :2])
        else:
            _write_kept(data, tris, masks, dst)
        return len(cs) / total
    lab = []
    for c in centres:
        i = np.floor((c[:, 0] - x0) / step).astype(np.int64)
        j = np.floor((c[:, 1] - y0) / step).astype(np.int64)
        i[~_in_rect(c, rect)] = np.iinfo(np.int64).min
        lab.append((i, j))
    keys = sorted({(int(a), int(b)) for i, j in lab for a, b in zip(i.tolist(), j.tolist())
                   if a != np.iinfo(np.int64).min})
    base, ext = os.path.splitext(dst)
    if ext.lower() not in (".dae", ".cdae"):
        base, ext = dst, ".dae"
    out = []
    for a, b in keys:
        masks = [(i == a) & (j == b) for i, j in lab]
        n = sum(int(m.sum()) for m in masks)
        path = f"{base}_q{a}_{b}{ext}"
        mid = (x0 + (a + 0.5) * step, y0 + (b + 0.5) * step)
        if compiled:
            cdae_cut.write_kept(d, col, levels, masks, path, cs=centres, near=mid, same_distance=same_distance)
        else:
            _write_kept(data, tris, masks, path, compact=True, near=mid)
        out.append(((a, b), path, n))
    return out


def split_fine(path, pos, q, scale, rect, x0, y0):
    """A compiled piece over SPLIT_FINE_BYTES cut into squares of 96 or 64 m: [(x, y of the square's middle, path)], the
    piece itself gone; None when it stays as it is."""
    if not (SPLIT_FINE_BYTES and path.lower().endswith(".cdae") and os.path.getsize(path) > SPLIT_FINE_BYTES) \
            or cdae_cut.is_col_name(path):
        return None
    base, ext = os.path.splitext(path)
    _, _, levels = cdae_cut.read(path)
    P = np.concatenate([cdae_cut.world(L[1], pos, blocks_rot(q), scale)[:, :2] for L in levels])
    step = 64.0 if (P.max(0) - P.min(0)).max() <= SPLIT_FINE_NARROW_M else 96.0
    out = split_dae(path, base + "_f" + ext, pos, q, scale, rect, x0, y0, step, same_distance=True)
    if not isinstance(out, list):           # less than a square across: split_dae wrote it whole
        os.remove(base + "_f" + ext)
        return None
    if len(out) < 2:
        for _, p, _ in out:
            os.remove(p)
        return None
    os.remove(path)
    return [(x0 + (a + 0.5) * step, y0 + (b + 0.5) * step, p) for (a, b), p, _ in out]


def blocks_rot(q):
    if q is None:
        return None
    import collision
    return collision.quat_matrix(q)


def entry(o, rel, r, level_path):
    """An object as a tile entry (blocks.stream_objects)."""
    e = {k: v for k, v in o.items() if k not in ("persistentId", "__parent", "position", "rotationMatrix", "scale")}
    e["p"] = [round(float(v), 4) for v in o["position"]]
    if "rotationMatrix" in o:
        e["q"] = quat_conj_from_rows(o["rotationMatrix"])
    if "scale" in o:
        e["s"] = [round(float(v), 5) for v in o["scale"]]
    if level_path:
        e["shapeName"] = level_path
    e["g"] = rel
    e["r"] = r
    return e


def split_bytes(shape):
    return SPLIT_BYTES_CDAE if shape.lower().endswith(".cdae") else SPLIT_BYTES


def stream_zone(grid, s, dst, tiles, kept, stats, roads, shapes=True):
    """The zone's objects in its core: streamed ones into tiles, the others into kept {group path: [objects]}, the
    DecalRoads cut to the core into roads [(group path, object, zone, cut at start, cut at end)] (welded later).
    shapes False (region_base.py: the zone's scene only): the streamed objects are left out, no shape is written, an
    object of a static group keeps the path its zone's slice gives its shape. The tile of a streamed object is always
    one of the core's (Src.core_cell): every zone of the slices writes the tiles of its own core only."""
    stale = region_net.stale_cantonale([o for objs in s.scene.values() for o in objs], s, grid)
    if stale:
        log(s.name, "carries the Malcantone's Street View route beyond its terrain: left out")
    uses = collections.Counter(o.get("shapeName", "") for objs in s.scene.values() for o in objs
                               if o.get("class") == "TSStatic")
    cache = {}
    own_shapes = set()

    def add_pieces(o, rel, r, relp, pieces):
        """The pieces [(x, y, file)] of o's shape relp, each an object of the tile it lies in."""
        stem = os.path.basename(os.path.splitext(relp)[0])
        for x, y, p in pieces:
            f = os.path.basename(p)
            e = entry(o, rel, r, f"/levels/{LEVEL}/z/{s.name}/{relp.rpartition('/')[0]}/{f}")
            if e.get("name"):
                e["name"] += os.path.splitext(f)[0][len(stem):]
            tiles.setdefault(s.core_cell(*grid.cell_of(x, y)), []).append(e)
            stats["streamed"] += 1

    for path, objs in s.scene.items():
        rel = path.split("/", 1)[1] if "/" in path else ""
        if any(rel == g or rel.startswith(g + "/") for g in DROP_GROUPS):
            continue
        r = None if blocks.is_static(grid, rel) else blocks.group_radius(grid, rel)
        for o in objs:
            cls = o.get("class")
            if cls in ("TerrainBlock", "Forest", "SimGroup"):
                continue
            if o.get("signalInstance"):           # a traffic light's head: lights.lua makes it (write_spots)
                continue
            pos = o.get("position", [0, 0, 0])
            shape = o.get("shapeName", "")
            lp = None
            pieces = None
            x, y = pos[0], pos[1]
            if not shapes and r is not None and cls in STREAMED:
                continue
            if cls == "TSStatic" and shape.startswith(s.prefix):
                relp = shape[len(s.prefix):]
                if r is None:
                    # a static group (landmarks): the whole shape by the object's position, in the slices and the base
                    if not s.in_core(x, y):
                        continue
                    lp = f"/levels/{LEVEL}/z/{s.name}/{relp}"
                    if shapes:
                        link_or_copy(s.path(shape), os.path.join(dst, "z", s.name, *relp.split("/")))
                        own_shapes.add(shape)
                elif uses[shape] > 1:
                    if not s.in_core(x, y):
                        continue
                    # a model used by several objects (the speed camera box): the zone's own copy. As
                    # /levels/ticino/<path> nothing wrote it: region_base.shared_wanted leaves out every shape the scene
                    # names (no zone had such a model before the steps of v3.5)
                    lp = f"/levels/{LEVEL}/z/{s.name}/{relp}"
                    if shapes and shape not in own_shapes:
                        link_or_copy(s.path(shape), os.path.join(dst, "z", s.name, *relp.split("/")))
                        own_shapes.add(shape)
                elif shapes and os.path.getsize(s.path(shape)) > split_bytes(shape) and isinstance(pieces := split_dae(
                        s.path(shape), os.path.join(dst, "z", s.name, *relp.split("/")), pos,
                        quat_conj_from_rows(o["rotationMatrix"]) if "rotationMatrix" in o else None, o.get("scale"),
                        s.core, grid.x0, grid.y0, SPLIT_M), list):
                    # a heavy shape (a 384 / 1,152 m chunk of buildings, roads, walls...) in squares of SPLIT_M, each
                    # its own object of the tile it lies in: the mod makes them ring by ring, a quarter of the cost
                    # each (the wave of stream.lua; one big shape took up to 110 ms to make, 375 ms to draw first)
                    stats["split" if pieces else "outside"] += 1
                    stats["split_pieces"] += len(pieces)
                    if pieces:
                        own_shapes.add(shape)
                    for (a, b), path_, _ in pieces:
                        mid = (grid.x0 + (a + 0.5) * SPLIT_M, grid.y0 + (b + 0.5) * SPLIT_M)
                        fine = split_fine(path_, pos, quat_conj_from_rows(o["rotationMatrix"]) if "rotationMatrix" in o
                                          else None, o.get("scale"), s.core, grid.x0, grid.y0)
                        stats["split_fine"] += bool(fine)
                        add_pieces(o, rel, r, relp, fine or [(*mid, path_)])
                    continue
                else:
                    q = quat_conj_from_rows(o["rotationMatrix"]) if "rotationMatrix" in o else None
                    out = os.path.join(dst, "z", s.name, *relp.split("/"))
                    if isinstance(pieces, float):         # split_dae found it small and clipped it already
                        share = pieces
                    else:
                        share = clip_dae(s.path(shape), out, pos, q, o.get("scale"), s.core)
                    stats["clipped" if 0 < share < 1 else "whole" if share else "outside"] += 1
                    if share == 0:
                        continue
                    own_shapes.add(shape)
                    lp = f"/levels/{LEVEL}/z/{s.name}/{relp}"
                    fine = split_fine(out, pos, q, o.get("scale"), s.core, grid.x0, grid.y0)
                    if fine:
                        stats["split_fine"] += 1
                        add_pieces(o, rel, r, relp, fine)
                        continue
                    if os.path.getsize(out) > 100_000:
                        cc = blocks.dae_center(out, cache)
                        if cc is not None:
                            x, y = x + cc[0], y + cc[1]
            elif cls in ("WaterBlock",):
                o = clip_box(o, s.core)
                if o is None:
                    continue
            elif cls == "DecalRoad":
                if stale and region_net.is_cantonale(o.get("name", "")):
                    stats["stale_cantonale"] += 1
                    continue
                for piece, c0, c1 in region_net.cut_road(o, s):
                    roads.append((path, piece, s.name, c0, c1))
                continue
            elif cls in ("SpawnSphere",):
                if not s.in_core(x, y):
                    continue
                o = dict(o, name=f"{s.name}_{o.get('name', 'spawn')}")
            elif "position" in o and cls not in ("LevelInfo", "ScatterSky", "TimeOfDay", "CloudLayer",
                                                  "GroundCover", "ForestWindEmitter"):
                if not s.in_core(x, y):
                    continue
            if r is not None and cls in STREAMED:
                cx, cy = s.core_cell(*grid.cell_of(x, y))
                tiles.setdefault((cx, cy), []).append(entry(o, rel, r, lp or (
                    shape.replace(s.prefix, f"/levels/{LEVEL}/") if shape else None)))
                stats["streamed"] += 1
            else:
                if lp:
                    o = dict(o, shapeName=lp)
                kept.setdefault(path, []).append(o)
    return own_shapes


def clip_box(o, core):
    """A WaterBlock (position = centre, scale = size, no rotation) cut to the core; None if nothing is left."""
    if o.get("rotationMatrix") not in (None, [1, 0, 0, 0, 1, 0, 0, 0, 1]):
        return o
    (cx, cy, cz), (sx, sy, sz) = o["position"], o["scale"]
    x0, y0, x1, y1 = max(cx - sx / 2, core[0]), max(cy - sy / 2, core[1]), min(cx + sx / 2, core[2]), min(cy + sy / 2, core[3])
    if x1 <= x0 or y1 <= y0:
        return None
    return dict(o, position=[round((x0 + x1) / 2, 3), round((y0 + y1) / 2, 3), cz],
                scale=[round(x1 - x0, 3), round(y1 - y0, 3), sz])


# ------------------------------------------------------------------ lakes
# Every zone covers its lake with WaterBlocks on its own 25 m lattice (water.py: rectangles that may reach far under
# higher ground, where the water stays under it) at its own level (the median of its DTM over the lake: Lugano
# 270.477-270.482). clip_box cuts them at the zone cores into sizes that are no longer whole lattice cells, next to
# blocks of another lattice and level: from San Salvatore straight light and dark lines ran across the lake along the
# core edges and block sides (PC photos, 2026-11-01). unify_water lays each lake again on ONE lattice at ONE level, as
# the Malcantone level had it within itself (no lines there).
WATER_GRID = 25.0        # m: the lattice (water.py GRID and GRID_ELEMENT, the surface grid of the blocks)
WATER_LEVEL_TOL = 0.05   # m: blocks this close in level are one lake
WATER_LOW = 0.5          # m: water.py LOW, ground this far under the lake outside the zones' blocks stays dry
WATER_WET = 0.05         # m: ground this far under the lake inside the zones' blocks stays under water (the lake bed)
WATER_SAMPLES = 6        # ground samples a side in a cell the lattice cuts


def _rects(mask):
    """Rectangles (r0, r1, c0, c1) that cover every True cell of mask once: the run from the first free cell of a
    row, grown down while the whole run is free in the next rows."""
    m = mask.copy()
    H, W = m.shape
    out = []
    for r in range(H):
        c = 0
        while c < W:
            nz = np.flatnonzero(m[r, c:])
            if not len(nz):
                break
            c0 = c + int(nz[0])
            z = np.flatnonzero(~m[r, c0:])
            c1 = c0 + (int(z[0]) if len(z) else W - c0)
            r1 = r + 1
            while r1 < H and m[r1, c0:c1].all():
                r1 += 1
            m[r:r1, c0:c1] = False
            out.append((r, r1, c0, c1))
            c = c1
    return out


def _lattice(R, G, ox, oy):
    """Lattice lines gx, gy (offset ox, oy mod G) over the rectangles R (n, 4: x0, x1, y0, y1) and the share of each
    cell (rows along y) they cover."""
    gx = np.arange(math.floor((R[:, 0].min() - ox) / G), math.ceil((R[:, 1].max() - ox) / G) + 1) * G + ox
    gy = np.arange(math.floor((R[:, 2].min() - oy) / G), math.ceil((R[:, 3].max() - oy) / G) + 1) * G + oy
    f = np.zeros((len(gy) - 1, len(gx) - 1))
    for x0, x1, y0, y1 in R:
        ax = np.clip(np.minimum(gx[1:], x1) - np.maximum(gx[:-1], x0), 0, None) / G
        ay = np.clip(np.minimum(gy[1:], y1) - np.maximum(gy[:-1], y0), 0, None) / G
        f += ay[:, None] * ax[None, :]
    return gx, gy, np.minimum(f, 1.0)


def _cut_cells(R, gx, gy, f, level, height):
    """The cells the rectangles cover in part: rows, cols, must stay wet (ground under the lake in the covered part:
    the carved bed), must stay dry (ground WATER_LOW under the lake in the part not covered)."""
    G = gx[1] - gx[0]
    part = (f > 1e-6) & (f < 1 - 1e-6)
    rr, cc = np.nonzero(part)
    wet_, dry_ = np.zeros(len(rr), bool), np.zeros(len(rr), bool)
    if height is not None and len(rr):
        s = (np.arange(WATER_SAMPLES) + 0.5) / WATER_SAMPLES * G
        PX, PY = np.broadcast_arrays(gx[cc][:, None, None] + s[None, None, :], gy[rr][:, None, None] + s[None, :, None])
        cov = np.zeros(PX.shape, bool)
        for x0, x1, y0, y1 in R:
            cov |= (PX >= x0) & (PX < x1) & (PY >= y0) & (PY < y1)
        g = np.asarray(height(PX.ravel(), PY.ravel()), np.float64).reshape(PX.shape)
        with np.errstate(invalid="ignore"):
            wet_ = np.any(cov & (g < level - WATER_WET), axis=(1, 2))
            dry_ = np.any(~cov & (g < level - WATER_LOW), axis=(1, 2))
    return rr, cc, wet_, dry_


def unify_water(kept, height=None, grid=WATER_GRID):
    """The WaterBlocks of kept ({group path: [objects]}, after merge_kept) of each lake laid again on one lattice of
    grid metres at one level (the area-weighted mean of its blocks'). The lattice is the one of a zone's own blocks
    (the offset that leaves the fewest cells to decide; a lake inside one zone keeps its blocks as they are). A cell
    the zones' blocks cover in part is water when they cover half of it or more, and in any case when ground under
    the lake lies in the part they cover (height(x, y): the far ground, NaN unknown: the carved lake bed stays under
    water), never when ground WATER_LOW under the lake lies in the part they do not cover (a river below a weir, the
    foot of a dam: water.py's forbidden cells). A cell that is both keeps the zones' blocks as they are in it.
    Changes kept in place; returns a report."""
    rep = {"blocks_before": 0, "blocks_after": 0, "lakes": 0, "km2_before": 0.0, "km2_after": 0.0,
           "cells_kept_wet": 0, "cells_kept_dry": 0, "cells_both": 0}
    found = []
    for path, objs in kept.items():
        for o in objs:
            if o.get("class") == "WaterBlock" and o.get("rotationMatrix") in (None, [1, 0, 0, 0, 1, 0, 0, 0, 1]):
                found.append((path, o))
    if not found:
        return rep
    rep["blocks_before"] = len(found)
    drop = {id(o) for _, o in found}
    for path in {p for p, _ in found}:
        kept[path] = [o for o in kept[path] if id(o) not in drop]
    # lakes: the blocks by level
    found.sort(key=lambda po: po[1]["position"][2])
    lakes, cur = [], []
    for po in found:
        if cur and po[1]["position"][2] - cur[-1][1]["position"][2] > WATER_LEVEL_TOL:
            lakes.append(cur)
            cur = []
        cur.append(po)
    lakes.append(cur)
    G = float(grid)
    for blocks_ in lakes:
        R = np.array([[o["position"][0] - o["scale"][0] / 2, o["position"][0] + o["scale"][0] / 2,
                       o["position"][1] - o["scale"][1] / 2, o["position"][1] + o["scale"][1] / 2]
                      for _, o in blocks_], np.float64)
        area = (R[:, 1] - R[:, 0]) * (R[:, 3] - R[:, 2])
        level = round(float(np.sum(area * [o["position"][2] for _, o in blocks_]) / area.sum()), 3)
        best = None
        for ox in sorted({round(float(v) % G, 3) % G for v in np.r_[R[:, 0], R[:, 1]]}):
            for oy in sorted({round(float(v) % G, 3) % G for v in np.r_[R[:, 2], R[:, 3]]}):
                gx, gy, f = _lattice(R, G, ox, oy)
                cut = _cut_cells(R, gx, gy, f, level, height)
                key = (int((cut[2] & cut[3]).sum()), len(cut[0]))
                if best is None or key < best[0]:
                    best = (key, gx, gy, f, cut)
        _, gx, gy, f, (rr, cc, must_wet, must_dry) = best
        wet = f >= 0.5
        rep["cells_kept_wet"] += int((must_wet & ~must_dry & ~wet[rr, cc]).sum())
        rep["cells_kept_dry"] += int((must_dry & ~must_wet & wet[rr, cc]).sum())
        wet[rr[must_dry], cc[must_dry]] = False
        wet[rr[must_wet], cc[must_wet]] = True
        both = must_wet & must_dry
        rep["cells_both"] += int(both.sum())
        wet[rr[both], cc[both]] = False
        rects = [(gx[c0], gx[c1], gy[r0], gy[r1]) for r0, r1, c0, c1 in _rects(wet)]
        # a cell that must stay wet and dry (the zones' blocks end at a dam or a weir inside it): their own pieces
        for r, c in zip(rr[both], cc[both]):
            for x0, x1, y0, y1 in R:
                a0, a1, b0, b1 = max(x0, gx[c]), min(x1, gx[c + 1]), max(y0, gy[r]), min(y1, gy[r + 1])
                if a1 - a0 > 1e-3 and b1 - b0 > 1e-3:
                    rects.append((a0, a1, b0, b1))
        rep["km2_before"] += float(area.sum()) / 1e6
        rep["km2_after"] += sum((x1 - x0) * (y1 - y0) for x0, x1, y0, y1 in rects) / 1e6
        # the fields of the biggest block (the zones write the same water.py params)
        path, proto = blocks_[int(np.argmax(area))]
        for i, (x0, x1, y0, y1) in enumerate(rects):
            o = dict(proto, name="Lake%d_%03d" % (int(round(level)), i),
                     position=[round((x0 + x1) / 2, 3), round((y0 + y1) / 2, 3), level],
                     scale=[round(x1 - x0, 3), round(y1 - y0, 3), proto["scale"][2]])
            o.pop("persistentId", None)
            kept[path].append(o)
            rep["blocks_after"] += 1
        rep["lakes"] += 1
    rep["km2_before"], rep["km2_after"] = round(float(rep["km2_before"]), 2), round(float(rep["km2_after"]), 2)
    return rep
    rep["blocks_before"] = len(found)
    drop = {id(o) for _, o in found}
    for path in {p for p, _ in found}:
        kept[path] = [o for o in kept[path] if id(o) not in drop]
    # lakes: the blocks by level
    found.sort(key=lambda po: po[1]["position"][2])
    lakes, cur = [], []
    for po in found:
        if cur and po[1]["position"][2] - cur[-1][1]["position"][2] > WATER_LEVEL_TOL:
            lakes.append(cur)
            cur = []
        cur.append(po)
    lakes.append(cur)
    G = float(grid)
    for blocks_ in lakes:
        R = np.array([[o["position"][0] - o["scale"][0] / 2, o["position"][0] + o["scale"][0] / 2,
                       o["position"][1] - o["scale"][1] / 2, o["position"][1] + o["scale"][1] / 2]
                      for _, o in blocks_], np.float64)
        area = (R[:, 1] - R[:, 0]) * (R[:, 3] - R[:, 2])
        level = round(float(np.sum(area * [o["position"][2] for _, o in blocks_]) / area.sum()), 3)
        gx = np.arange(math.floor(R[:, 0].min() / G), math.ceil(R[:, 1].max() / G) + 1) * G
        gy = np.arange(math.floor(R[:, 2].min() / G), math.ceil(R[:, 3].max() / G) + 1) * G
        f = np.zeros((len(gy) - 1, len(gx) - 1))
        for x0, x1, y0, y1 in R:
            ax = np.clip(np.minimum(gx[1:], x1) - np.maximum(gx[:-1], x0), 0, None) / G
            ay = np.clip(np.minimum(gy[1:], y1) - np.maximum(gy[:-1], y0), 0, None) / G
            f += ay[:, None] * ax[None, :]
        f = np.minimum(f, 1.0)
        wet = f >= 0.5
        part = (f > 1e-6) & (f < 1 - 1e-6)
        if height is not None and part.any():
            rr, cc = np.nonzero(part)
            s = (np.arange(WATER_SAMPLES) + 0.5) / WATER_SAMPLES * G
            PX, PY = np.broadcast_arrays(gx[cc][:, None, None] + s[None, None, :], gy[rr][:, None, None] + s[None, :, None])
            cov = np.zeros(PX.shape, bool)
            for x0, x1, y0, y1 in R:
                cov |= (PX >= x0) & (PX < x1) & (PY >= y0) & (PY < y1)
            g = np.asarray(height(PX.ravel(), PY.ravel()), np.float64).reshape(PX.shape)
            with np.errstate(invalid="ignore"):
                must_wet = np.any(cov & (g < level - WATER_WET), axis=(1, 2))
                must_dry = np.any(~cov & (g < level - WATER_LOW), axis=(1, 2))
            rep["cells_kept_wet"] += int((must_wet & ~wet[rr, cc]).sum())
            rep["cells_kept_dry"] += int((must_dry & ~must_wet & wet[rr, cc]).sum())
            rep["cells_both"] += int((must_wet & must_dry).sum())
            wet[rr[must_dry], cc[must_dry]] = False
            wet[rr[must_wet], cc[must_wet]] = True
        rep["km2_before"] += float(area.sum()) / 1e6
        rep["km2_after"] += float(wet.sum()) * G * G / 1e6
        # the fields of the biggest block (the zones write the same water.py params)
        base = blocks_[int(np.argmax(area))]
        path, proto = base
        for i, (r0, r1, c0, c1) in enumerate(_rects(wet)):
            x0, x1, y0, y1 = gx[c0], gx[c1], gy[r0], gy[r1]
            o = dict(proto, name="Lake%d_%03d" % (int(round(level)), i),
                     position=[round((x0 + x1) / 2, 3), round((y0 + y1) / 2, 3), level],
                     scale=[round(x1 - x0, 3), round(y1 - y0, 3), proto["scale"][2]])
            o.pop("persistentId", None)
            kept[path].append(o)
            rep["blocks_after"] += 1
        rep["lakes"] += 1
    return rep


# ------------------------------------------------------------------ forest
def near_type(name):
    """The verge grass (verge_grass.py: edge_tuft_*, edge_tall_*, edge_clump_*), drawn to 30-50 m: 279,000 of the
    614,000 items of ti_m1_0, up to 11,800 in one 384 m tile. forest.lua makes it only round the car."""
    return name.startswith("edge_")


TILT_MIN = 0.3           # degrees off the vertical from which an item's lean is written into its row


def forest_turn(R):
    """A forest item's rotationMatrix (its rows are the item's axes in the world) as forest.lua sets it:
    MatrixF:setFromEuler(x, y, -yaw), all in degrees -> (yaw, x, y); x = y = 0 for an upright one. Torque's matrix of
    the angles (a, b, c), the item's axes in its columns: m12 = sin a, m02 = -cos a sin b, m22 = cos a cos b,
    m10 = -cos a sin c, m11 = cos a cos c."""
    if R[8] >= math.cos(math.radians(TILT_MIN)):
        return math.degrees(math.atan2(R[1], R[0])), 0.0, 0.0
    m02, m22, m12, m10, m11 = R[6], R[8], R[7], R[1], R[4]
    a = math.asin(max(-1.0, min(1.0, m12)))
    if abs(m12) > 0.99999:                      # on its side: b and c turn about the same line
        b, c = 0.0, math.atan2(R[3], R[0])
    else:
        b, c = math.atan2(-m02, m22), math.atan2(-m10, m11)
    return -math.degrees(c), math.degrees(a), math.degrees(b)


def forest_zone(grid, s, types, tiles, item_data, fixed=False):
    """The zone's forest items in its core into tiles {(cx, cy): [rows]}; rows [type, x, y, z, yaw deg, scale], and for
    an item that leans (a verge clump or a guard rail along a slope, a rock face) the two angles more of forest_turn.
    fixed: types is the plan's list (region_plan.py) and a type not in it is an error, not a new index."""
    p = os.path.join(s.dir, "art", "forest", "managedItemData.json")
    if os.path.exists(p):
        for k, v in json.load(open(p)).items():
            if k not in item_data:
                item_data[k] = json.loads(json.dumps(v).replace(s.prefix, f"/levels/{LEVEL}/"))
    fdir = os.path.join(s.dir, "forest")
    n = 0
    if not os.path.isdir(fdir):
        return 0
    for fn in sorted(os.listdir(fdir)):
        if not fn.endswith(".forest4.json"):
            continue
        for it in read_ndjson(os.path.join(fdir, fn)):
            x, y, z = it["pos"]
            if not s.in_core(x, y):
                continue
            t = it["type"]
            if t not in types:
                if fixed:
                    raise KeyError(f"forest type {t} of {s.name} is not in the plan: run region_plan.py --add")
                types[t] = len(types)
            R = it.get("rotationMatrix") or [1, 0, 0, 0, 1, 0, 0, 0, 1]
            yaw, ex, ey = forest_turn(R)
            sc = it.get("scale", 1)
            sc = sc[0] if isinstance(sc, list) else sc
            cx, cy = grid.cell_of(x, y)
            row = [types[t], round(x, 2), round(y, 2), round(z, 3), round(yaw, 1), round(float(sc), 3)]
            tiles.setdefault((cx, cy), []).append(row + [round(ex, 1), round(ey, 1)] if ex or ey else row)
            n += 1
    return n


# ------------------------------------------------------------------ the level's shared files
def same_material(a, b):
    return {k: v for k, v in a.items() if k != "persistentId"} == {k: v for k, v in b.items() if k != "persistentId"}


def copy_shared(srcs, dst, skip_shapes):
    """art/ and the other files of every zone (the first zone's copy of a path wins; material files merged by name),
    level paths rewritten; the shapes in skip_shapes (written under z/) and the per-zone files left out."""
    seen = set()
    mats, other = collections.defaultdict(dict), collections.defaultdict(list)
    n = 0
    for s in srcs:
        skip = {s.path(p) for p in skip_shapes.get(s.name, ())}
        for dp, dns, fs in os.walk(s.dir):
            rel_dir = os.path.relpath(dp, s.dir).replace(os.sep, "/")
            if rel_dir == ".":
                dns[:] = [d for d in dns if d not in ("main", "forest")]
            for fn in fs:
                p = os.path.join(dp, fn)
                rel = os.path.relpath(p, s.dir).replace(os.sep, "/")
                if p in skip or rel in SKIP_FILES or rel.startswith(("art/terrains/",) + SKIP_MARKS) \
                        or fn.endswith((".ter", ".jpg")) or rel == "art/forest/managedItemData.json" \
                        or rel == "info.json":
                    continue
                if fn.endswith(".materials.json") or fn == "materials.json":
                    for k, v in json.load(open(p, encoding="utf-8")).items():
                        v = json.loads(json.dumps(v).replace(s.prefix, f"/levels/{LEVEL}/"))
                        if not same_material(mats[rel].setdefault(k, v), v):
                            other[f"{rel} {k}"].append(s.name)
                    continue
                if rel in seen:
                    continue
                seen.add(rel)
                q = os.path.join(dst, *rel.split("/"))
                if fn.lower().endswith(blocks.TEXT_EXT):
                    data = open(p, "rb").read()
                    if s.prefix.encode() in data:
                        with wopen(q, "wb") as f:
                            f.write(data.replace(s.prefix.encode(), f"/levels/{LEVEL}/".encode()))
                        n += 1
                        continue
                link_or_copy(p, q)
                n += 1
    for k, zones in sorted(other.items()):       # zone_names.py gives what a zone draws itself a name of its content
        log("warning: material", k, "is another one in", " ".join(zones[:6]), f"({len(zones)} zones): drawn as in the first")
    nroof = two_sided_roofs(mats)
    have = {k for d in mats.values() for k in d}
    added = [k for k in json.load(open(VANILLA_SHAPES)) if not k.startswith("_") and k not in have]
    for k, v in json.load(open(VANILLA_SHAPES)).items():
        if k in added:
            mats[VANILLA_REL][k] = v
    plain_names(mats)
    for rel, d in mats.items():
        with wopen(os.path.join(dst, *rel.split("/")), "w") as f:
            json.dump(d, f, indent=1)
    # the materials whose textures the game cooked while driving (0.05-0.14 s each, 2026-10-28): ticino/warmup.lua
    warm = sorted({k for d in mats.values() for k in d if k.startswith(WARM_MATERIALS)})
    # not *.materials.json: the game reads every such file of the level as material definitions (log error)
    with wopen(os.path.join(dst, "warmup_mats.json"), "w") as f:
        json.dump(warm, f)
    log("shared files:", n, "material files:", len(mats), "game model materials added:", added,
        "roof materials drawn from both sides:", nroof)


# The roofs drawn from both sides (2026-12-22): the game draws a face from its front only and the roofs face up. Where
# a roof reaches out over no wall and the zone build gave it no underside (buildings_mesh.soffits takes the building's
# own ground plan, which is the whole roof plan when the walls came from the cadastral survey: close_roofs), it could
# not be seen from the street, and the posts roof_posts.py puts under it stood bare (Chiasso, spawn of ti_2_m3: a row
# of 7 m posts under a roof 2.5 m out from the walls). Seen from below such a roof now shows its back face, lit like
# the front (as the walls, buildings_mesh.WALL_TWO_SIDED); no triangle is added.
ROOF_MATERIAL = re.compile(r"^bld_roof_")
TWO_SIDED = {"doubleSided": True, "invertBackFaceNormals": True}


PLAIN_NAMES = {"mp_steep_bank": "0b6f3c1e-52f7-4d0e-9d0c-1f6a7f0f2a91", "mp_ballast": "0b6f3c1e-52f7-4d0e-9d0c-1f6a7f0f2a92"}


def plain_names(mats):
    """Some tunnels use a material by its plain name in a zone that does not define it (mp_steep_bank in ti_m3_9, dropped by one_ground;
    mp_ballast in ti_m1_8 and ti_m4_7, with no railway in the open), while the other zones' definitions have a name of their content:
    the plain name gets one of those, if nobody defines it."""
    for name, pid in PLAIN_NAMES.items():
        if any(name in d for d in mats.values()):
            continue
        d, k = next(((d, k) for d in mats.values() for k in sorted(d) if k.startswith(name + "__")), (None, None))
        if k:
            d[name] = {**d[k], "name": name, "mapTo": name, "persistentId": pid}


def two_sided_roofs(mats):
    """Sets the roof materials of the building shapes ({file: {name: material}}) to draw both sides; returns how
    many."""
    n = 0
    for d in mats.values():
        for k, v in d.items():
            if ROOF_MATERIAL.match(k) and isinstance(v, dict):
                v.update(TWO_SIDED)
                n += 1
    return n


def merge_kept(kept_by_zone):
    """{group path: [objects]}: every zone's objects; the ones each zone has alike (sky, ground cover, wind) once."""
    out = {}
    names = collections.defaultdict(set)
    for kept in kept_by_zone:
        for path, objs in kept.items():
            lst = out.setdefault(path, [])
            for o in objs:
                cls = o.get("class")
                if cls in ("LevelInfo", "ScatterSky", "TimeOfDay", "CloudLayer", "GroundCover", "ForestWindEmitter",
                           "SimGroup"):
                    if o.get("name") in names[path]:
                        continue
                    names[path].add(o.get("name"))
                lst.append(o)
    return out


def write_scene(kept, dst, tb_new):
    main = os.path.join(dst, "main")
    shutil.rmtree(main, ignore_errors=True)
    groups = set(kept) | {".", "MissionGroup", "MissionGroup/level_objects", "MissionGroup/level_objects/terrain"}
    for p in list(groups):
        parts = p.split("/")
        for i in range(1, len(parts)):
            groups.add("/".join(parts[:i]))
    for path in sorted(groups):
        objs = [o for o in kept.get(path, []) if o.get("class") != "SimGroup"]
        if path.endswith("level_objects/terrain"):
            objs = [tb_new] + [o for o in objs if o.get("class") != "TerrainBlock"]
        children = sorted({g.split("/")[len(path.split("/"))] for g in groups
                           if g.startswith(path + "/") and g != path}) if path != "." else ["MissionGroup"]
        lines = [{"name": c, "class": "SimGroup", "__parent": path.split("/")[-1]} for c in children
                 if path != "."]
        d = os.path.join(main, *path.split("/")) if path != "." else main
        with wopen(os.path.join(d, "items.level.json"), "w", encoding="utf-8") as f:
            if path == ".":
                f.write(json.dumps({"name": "MissionGroup", "class": "SimGroup", "enabled": "1"}) + "\n")
            for o in lines + objs:
                f.write(json.dumps(o, separators=(",", ":")) + "\n")


# ------------------------------------------------------------------ roads, signals, sites
def net_report(srcs, roads):
    """Welds the cut roads across the core edges (region_net.weld) and returns the AI network as the traffic sees
    it before (region.py's first cut: one node beyond the edge) and after."""
    before = []
    for s in srcs:
        stale = region_net.stale_cantonale([o for objs in s.scene.values() for o in objs], s, s.grid)
        for path, objs in s.scene.items():
            for o in objs:
                if region_net.is_ai(o) and not (stale and region_net.is_cantonale(o.get("name", ""))):
                    before.extend(region_net.old_cut(o, s))
    rep = {"ai_before": region_net.graph_report(before)}
    rep["weld"] = region_net.weld([(o, z, c0, c1) for _, o, z, c0, c1 in roads])
    rep["ai_after"] = region_net.graph_report([o for _, o, _, _, _ in roads if region_net.is_ai(o)])
    for k in ("ai_before", "weld", "ai_after"):
        log(k, rep[k])
    return rep


def write_spots(srcs, dst, names):
    """The signals, the sites files and main.decals.json of the region, each spot from its zone's core, and the gas
    stations whose pumps are among the scene's object names. The signals go to ai/signals.json, not where the game loads
    them by itself: without an AI map (the default) it logged "Map node could not be set" for every one of the 8,000 instances and drove no lamp. lights.lua makes and switches the heads of
    lights.json and gives the game the signals round the camera when there is an AI map."""
    rep = {}
    sig, rep["signals"] = region_net.merge_signals(srcs)
    with wopen(os.path.join(dst, "ai", "signals.json"), "w") as f:
        json.dump(sig, f, separators=(",", ":"))
    lights = region_net.light_heads(srcs, sig)
    rep["signals"]["heads"] = len(lights["heads"])
    with wopen(os.path.join(dst, "lights.json"), "w") as f:
        json.dump(lights, f, separators=(",", ":"))
    defs = next((os.path.join(s.dir, "signalControllerDefinitions.json") for s in srcs
                 if os.path.exists(os.path.join(s.dir, "signalControllerDefinitions.json"))), None)
    if defs:
        link_or_copy(defs, os.path.join(dst, "signalControllerDefinitions.json"))
    for fn in ("city.sites.json", "facilities.sites.json"):
        d, rep[fn] = region_net.merge_sites(srcs, fn, LEVEL)
        if d is not None:
            with wopen(os.path.join(dst, fn), "w", encoding="utf-8") as f:
                json.dump(d, f, indent=1)
    fac, rep["facilities"] = region_net.merge_facilities(srcs, names)
    if fac:
        with wopen(os.path.join(dst, "facilities", "facilities.facilities.json"), "w", encoding="utf-8") as f:
            json.dump(fac, f, indent=1)
        pic = next((p for p in (os.path.join(s.dir, "facilities", "fuel.jpg") for s in srcs) if os.path.exists(p)), None)
        if pic:
            link_or_copy(pic, os.path.join(dst, "facilities", "fuel.jpg"))
    dec, rep["decals"] = region_net.merge_decals(srcs)
    with wopen(os.path.join(dst, "main.decals.json"), "w") as f:
        json.dump(dec, f)
    for k in ("signals", "city.sites.json", "facilities.sites.json", "facilities", "decals"):
        log(k, rep[k])
    return rep


# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--zones", nargs="+", required=True)
    ap.add_argument("--src", required=True, help="folder with levels/<zone>/ of every zone (unpacked zone zips)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--no-collision-cells", action="store_true")
    a = ap.parse_args()
    t0 = time.time()
    grid = blocks.Zone(json.load(open(GRID_CFG)))
    srcs = [Src(z, a.src, grid) for z in a.zones]
    dst = os.path.join(a.out, "levels", LEVEL)
    for d in ("blocks", "tiles", "col", "far", "z", "main", "art/terrains/w"):
        shutil.rmtree(os.path.join(dst, *d.split("/")), ignore_errors=True)
    Z0, MAXH = height_scale(srcs)
    layers = layer_list(srcs)
    log("zones:", [s.name for s in srcs], "heights %.0f + %.0f m," % (Z0, MAXH), len(layers), "terrain layers")

    owner = write_blocks(grid, srcs, Z0, MAXH, layers, os.path.join(dst, "blocks", "terrain"))
    base_keys = write_base_maps(grid, owner, srcs, os.path.join(dst, "blocks", "base"))

    tiles, kept_by_zone, own = {}, [], {}
    stats = collections.Counter()
    roads = []
    for s in srcs:
        kept, zs = {}, collections.Counter()
        own[s.name] = stream_zone(grid, s, dst, tiles, kept, zs, roads)
        kept_by_zone.append(kept)
        stats.update(zs)
        log("objects of", s.name, dict(zs))
    report = net_report(srcs, roads)
    for path, o, z, _, _ in roads:
        kept_by_zone[[s.name for s in srcs].index(z)].setdefault(path, []).append(o)
    ftypes, ftiles, item_data = {}, {}, {}
    nf = sum(forest_zone(grid, s, ftypes, ftiles, item_data) for s in srcs)
    for (cx, cy), rows in ftiles.items():
        with wopen(os.path.join(dst, "tiles", f"t_{cx}_{cy}.trees.json"), "w") as f:
            json.dump(rows, f, separators=(",", ":"))
    with wopen(os.path.join(dst, "art", "forest", "managedItemData.json"), "w") as f:
        json.dump(item_data, f, indent=1)
    log("forest items:", nf, "in", len(ftiles), "tiles,", len(ftypes), "types")

    copy_shared(srcs, dst, own)
    report.update(write_spots(
        srcs, dst, {o.get("name") for kept in kept_by_zone for objs in kept.values() for o in objs}))
    with wopen(os.path.join(a.out, "region_report.json"), "w") as f:
        json.dump(report, f, indent=1)
    cells = None
    if not a.no_collision_cells:
        import collision
        cells = collision.build(grid, tiles, dst, LEVEL, os.path.join(dst, "col"), workers=a.workers)
        with wopen(os.path.join(dst, "col", "stats.json"), "w") as f:
            json.dump(cells[2], f, indent=1)
    for (cx, cy), objs in tiles.items():
        with wopen(os.path.join(dst, "tiles", f"o_{cx}_{cy}.json"), "w") as f:
            json.dump(objs, f, separators=(",", ":"))
    # every COLLADA shape of the tiles: the game imports each on first sight (up to 46 s), ticino/warmup.lua does it once
    shapes = sorted({o["shapeName"] for objs in tiles.values() for o in objs
                     if str(o.get("shapeName", "")).lower().endswith(".dae")})
    with wopen(os.path.join(dst, "warmup_shapes.json"), "w") as f:
        json.dump(shapes, f)
    log("warm-up list:", len(shapes), "shapes")
    far = write_far(grid, owner, srcs, layers, os.path.join(dst, "far"))

    mats, frm = terrain_mats(srcs, layers)
    wm = window_materials(grid, mats, frm, set(base_keys), os.path.join(dst, "art", "terrains", "w"))
    with wopen(os.path.join(dst, "art", "terrains", "main.materials.json"), "w") as f:
        json.dump(wm, f, indent=1)

    kept = merge_kept(kept_by_zone)
    s0 = srcs[0]
    info = json.load(open(os.path.join(s0.dir, "info.json")))
    spawns = [o for objs in kept.values() for o in objs if o.get("class") == "SpawnSphere"]
    want = f"{s0.name}_{info.get('defaultSpawnPointName')}"
    sp = next((o for o in spawns if o.get("name") == want), spawns[0] if spawns else None)
    sx, sy = (sp["position"][0], sp["position"][1]) if sp else ((s0.core[0] + s0.core[2]) / 2, (s0.core[1] + s0.core[3]) / 2)
    wx, wy = grid.window_for(sx, sy)
    with wopen(os.path.join(dst, "start.ter"), "wb") as f:
        f.write(blocks.window_ter(grid, os.path.join(dst, "blocks", "terrain"), 0, wx, wy, layers))
    tb_new = dict(s0.tb)
    tb_new.pop("persistentId", None)
    tb_new["position"] = [grid.x0 + wx * grid.sq, grid.y0 + wy * grid.sq, Z0]
    tb_new["maxHeight"] = MAXH
    tb_new["terrainFile"] = f"/levels/{LEVEL}/start.ter"
    tb_new["materialTextureSet"] = LEVEL + "TerrainMaterialTextureSet"
    blocks.bng.write_terrain_json(os.path.join(dst, "start.terrain.json"), LEVEL, "start", grid.W, layers)
    write_scene(kept, dst, tb_new)

    info["title"] = "Ticino (" + ", ".join(s.name for s in srcs) + ")"
    info["description"] = "Ticino region test: " + ", ".join(s.name for s in srcs)
    info["size"] = [grid.W, grid.W]
    if sp:
        info["defaultSpawnPointName"] = sp["name"]
    # the zone's info.json lists its spawns unprefixed and a preview the copy skips (*.jpg): the game found no listed
    # spawn ("Spawnpoint validation failed") and kept West Coast USA (2026-10-28). List the region's own spawns and
    # pack the first zone's preview under the region's name.
    info["spawnPoints"] = [{"objectname": o["name"], "translationId": o["name"]} for o in spawns]
    info["previews"] = []
    for s in srcs:
        try:
            names = json.load(open(os.path.join(s.dir, "info.json"))).get("previews") or []
        except (OSError, ValueError):
            names = []
        for pv in [os.path.join(s.dir, n) for n in names] + [os.path.join(s.dir, s.level + "_preview.jpg")]:
            if os.path.isfile(pv):
                with open(pv, "rb") as fi, wopen(os.path.join(dst, f"{LEVEL}_preview.jpg"), "wb") as fo:
                    shutil.copyfileobj(fi, fo)
                info["previews"] = [f"{LEVEL}_preview.jpg"]
                break
        if info["previews"]:
            break
    with wopen(os.path.join(dst, "info.json"), "w") as f:
        json.dump(info, f, indent=2)

    stream = {
        "version": 2, "zone": "region:" + ",".join(s.name for s in srcs), "level": LEVEL,
        "origin": [grid.x0, grid.y0], "square": grid.sq, "z0": Z0, "maxHeight": MAXH,
        "block": grid.B, "cell": grid.C, "window": grid.W, "basePx": grid.SPP,
        "blocksPerSide": 0, "materials": layers,
        "baseTextures": base_keys,
        "baseMaterials": [[k, m["internalName"], os.path.splitext(os.path.basename(m["baseColorBaseTex"]))[0]]
                          for k, m in mats.items() if m.get("class") == "TerrainMaterial"
                          and os.path.splitext(os.path.basename(m["baseColorBaseTex"]))[0] in base_keys],
        "baseSizeUnit": grid.cfg.get("base_size_unit", "samples"),
        "tiles": {f"{cx}_{cy}": len(v) for (cx, cy), v in tiles.items()},
        "forestTiles": {f"{cx}_{cy}": len(v) for (cx, cy), v in ftiles.items()},
        "forestTypes": sorted(ftypes, key=ftypes.get),
        "forestNear": [i for i, t in enumerate(sorted(ftypes, key=ftypes.get)) if near_type(t)],
        "far": far, "farRadius": int(grid.cfg.get("far_radius", 16)),
        "collisionRadius": int(grid.cfg.get("collision_radius", 1)),
        "colCell": blocks.collision_cell_m() if cells else None, "colCells": cells[0] if cells else [],
        "colGroundTypes": cells[1] if cells else [], "colPieceTris": blocks.collision_piece_tris(),
        "colRadius": int(grid.cfg.get("col_radius", 1)),
        "maxRadius": max(int(v["radius"]) for v in grid.cfg["groups"].values()),
        "start": [wx, wy],
    }
    with wopen(os.path.join(dst, "stream.json"), "w") as f:
        json.dump(stream, f, indent=1)
    log("done in %.0f s ->" % (time.time() - t0), dst, dict(stats))


if __name__ == "__main__":
    main()
