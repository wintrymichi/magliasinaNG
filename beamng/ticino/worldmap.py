"""The Ticino map (M key) and the spawn points' names.

The stock big map (freeroam/bigMapMode.lua) is a 3D camera over the loaded level: in Ticino it shows the ~3 km terrain
window round the car and nothing else. As BeamNG.Earth does (c) 2026 TecnaGamer, MIT licence
(github.com/TecnaGamer/BeamNG.Earth: settings.lua redirectBigMap, ui/ui-vue/mods/beamngEarth/EarthMap.vue), the mod
replaces it in the level ticino with a 2D map page of its own (mod/ui/ui-vue/mods/ticino/, lua ticino/worldmap.lua)
that draws image tiles from the level's files. Those tiles are made here, from what the level itself shows:
  - the ground: the far tiles' vertex colours (12 m, every zone; the same colours the far ground has in the game),
  - the roads: the AI roads of the base scene (DecalRoad nodes), drawn by class.
No imagery service is needed (the build and the game stay offline).

    map/map.json           { tile, x0, y1, mpp0, bg, levels: [{z, mpp, nx, ny, tiles: ["i_j", ...]}], places: [...],
                             races: [...] (races.py map_entries), sights: [...], tour: {...} (spots.py map_entries) }
    map/<z>/<i>_<j>.jpg    tile (i, j) of level z (mpp0 * 2^z metres a pixel), (0, 0) the north-west corner

Spawn names (michi 2026-10-31: "voglio i nomi degli spawn accurati"): every zone's build put three spawn points on its
route and called them spawn_magliaso / spawn_mid / spawn_pura after the Malcantone level they came from (an
"ti_m3_7_spawn_magliaso" stands at Airolo), and one per village with an ASCII slug of its name. spawn_names() names each
point by the settlements of swissNAMES3D (swisstopo, OBJEKTART "Ort"): a village point keeps its village's name, a route
point takes the nearest place, a bigger place counting as nearer than a farm (_weight): within NEAR_M its plain name,
beyond it or when another point has that name "<place> (2.3 km NE)". A place's name is its official one (swissNAMES3D
lists Bellinzona also as Bellinzone and Bellenz, Lugano as Ligiaun: exonyms never name a place). Without the gazetteer (no network) the
village slugs are turned back into words and the route points are named after the nearest village point.

    python worldmap.py --ground <ground.npz> --base <levels/ticino folder> --out <folder>     (a test on a base)
"""
import argparse
import csv
import io
import json
import math
import os
import re
import sys
import time
import unicodedata
import urllib.request
import zipfile

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

DIR = "map"
TILE = 512
SCALE0 = 4                  # the finest level has this many pixels per far-ground square (12 m -> 3 m a pixel)
BG = (24, 31, 38)           # outside the level (the page's background is the same)
QUALITY = 80
# LV95 of the level's local frame (beamng/pipeline/config.py)
E0, N0, K = 2710830.0, 1094360.0, 1.0001374973449562
NAMES_STAC = "https://data.geo.admin.ch/api/stac/v0.9/collections/ch.swisstopo.swissnames3d/items"
NEAR_M = 1200.0             # a spawn point this close to a settlement takes its name (x its _weight)
FAR_M = 4000.0              # farther from every place: the nearest one of any size, with its distance
GENERIC = ("magliaso", "mid", "pura")   # the route points of every zone (build_level.stage_spawns)


def log(*a):
    print(time.strftime("%H:%M:%S"), "worldmap:", *a, flush=True)


def lv95_to_local(e, n):
    return (e - E0) / K, (n - N0) / K


# ------------------------------------------------------------------ roads
def road_class(r):
    d = float(r.get("drivability", 1) or 0)
    v = float(r.get("speedLimit", 0) or 0)
    if v >= 27:
        return "motorway"
    if d >= 0.95:
        return "main"
    if d >= 0.75:
        return "secondary"
    if d >= 0.45:
        return "minor"
    return "track"


def roads_of(objects):
    """[(class, points (n, 2))] of the scene's AI roads (DecalRoad with nodes)."""
    out = []
    for o in objects:
        if o.get("class") != "DecalRoad" or not o.get("nodes"):
            continue
        p = np.array([[float(n[0]), float(n[1])] for n in o["nodes"]], np.float64)
        if len(p) >= 2:
            out.append((road_class(o), p))
    return out


# ------------------------------------------------------------------ the HUD minimap's roads
MINI_FILE = "roads.bin"
MINI_CELL = 512.0           # m: the minimap (ticino/minimap.lua) decodes the cells round the car
MINI_TOL = 1.0              # m: Douglas-Peucker tolerance of the lines
MINI_OFF_DM = 10000         # points are uint16 decimetres from the cell corner + this (a line may leave its cell)


def minimap_class(d):
    """The stock minimap's three road colours (ui/apps/minimap: road from drivability 0.9 (BeamNG.Earth: 0.85), low
    over 0.25, else lowest): 1, 2, 3."""
    return 1 if d >= 0.85 else (2 if d > 0.25 else 3)


def _rdp(p, tol):
    if len(p) < 3:
        return p
    keep = np.zeros(len(p), bool)
    keep[0] = keep[-1] = True
    stack = [(0, len(p) - 1)]
    while stack:
        a, b = stack.pop()
        if b <= a + 1:
            continue
        d = p[b] - p[a]
        L = math.hypot(d[0], d[1])
        q = p[a + 1:b] - p[a]
        dist = np.abs(q[:, 0] * d[1] - q[:, 1] * d[0]) / L if L > 1e-9 else np.hypot(q[:, 0], q[:, 1])
        k = int(np.argmax(dist))
        if dist[k] > tol:
            keep[a + 1 + k] = True
            stack += [(a, a + 1 + k), (a + 1 + k, b)]
    return p[keep]


def minimap_roads(objects, out_path, cell=MINI_CELL, tol=MINI_TOL):
    """The AI roads of the scene (DecalRoads) as the HUD minimap's file (ticino/minimap.lua), little endian:
        "TMR1", float64 x0, float64 y0, float32 cell, uint16 nx, uint16 ny, uint32 offsets[nx * ny + 1] (bytes from
        the end of the table, cell (i, j) at j * nx + i), then per cell its pieces: uint8 class (minimap_class),
        uint16 n, n x (uint16 x, uint16 y) in decimetres from the cell's corner + MINI_OFF_DM.
    A road's line goes in pieces to the cell of each segment's middle (a piece runs on to the next cell's first point,
    so nothing is missing at the cell edges). The stock minimap draws the game's AI map (map.getMap()), which the
    streamer keeps empty (stream.AI_MAP false): an empty grey disc in all Ticino (PC, 2026-12-21).
    Returns {roads, pieces, points, bytes}."""
    import struct
    lines = []
    for o in objects:
        if o.get("class") != "DecalRoad" or not o.get("nodes") or len(o["nodes"]) < 2:
            continue
        p = _rdp(np.array([[float(n[0]), float(n[1])] for n in o["nodes"]], np.float64), tol)
        lines.append((minimap_class(float(o.get("drivability", 1) or 0)), p))
    if not lines:
        allp = np.zeros((1, 2))
    else:
        allp = np.concatenate([p for _, p in lines])
    x0, y0 = math.floor(allp[:, 0].min() / cell) * cell, math.floor(allp[:, 1].min() / cell) * cell
    nx = int((allp[:, 0].max() - x0) // cell) + 1
    ny = int((allp[:, 1].max() - y0) // cell) + 1
    cells = {}
    npts = 0
    for cls, p in lines:
        mid = (p[:-1] + p[1:]) / 2
        ci = ((mid[:, 0] - x0) // cell).astype(int)
        cj = ((mid[:, 1] - y0) // cell).astype(int)
        k = 0
        while k < len(mid):
            e = k
            while e + 1 < len(mid) and ci[e + 1] == ci[k] and cj[e + 1] == cj[k]:
                e += 1
            pts = p[k:e + 2]
            cx, cy = x0 + ci[k] * cell, y0 + cj[k] * cell
            q = np.round((pts - [cx, cy]) * 10) + MINI_OFF_DM
            if (q < 0).any() or (q > 65535).any():          # a segment longer than ~5 km: left out
                k = e + 1
                continue
            body = struct.pack("<BH", cls, len(q)) + q.astype("<u2").tobytes()
            cells.setdefault(int(cj[k]) * nx + int(ci[k]), []).append(body)
            npts += len(q)
            k = e + 1
    offs, data = [0], bytearray()
    for c in range(nx * ny):
        for b in cells.get(c, ()):
            data += b
        offs.append(len(data))
    head = b"TMR1" + struct.pack("<ddfHH", x0, y0, cell, nx, ny) + np.array(offs, "<u4").tobytes()
    if os.path.lexists(out_path):
        os.remove(out_path)
    with open(out_path, "wb") as f:
        f.write(head + bytes(data))
    rep = {"roads": len(lines), "pieces": sum(len(v) for v in cells.values()), "points": npts,
           "bytes": len(head) + len(data), "cells": [nx, ny]}
    log("minimap roads:", rep)
    return rep


# ------------------------------------------------------------------ the look
# The far ground's colours are the game's: dark greens and browns made to be seen from a car. On the map they were one murky
# olive (michi, 2026-12-26: "la mappa ... adesso fa un po' schifo"). The map paints them again: each ground colour takes
# the map colour of the anchors near it (a smooth table, so the ground's own shades stay), snow comes with the height,
# the relief is shaded from the heights and the lakes are cut where the ground goes under their level.
LAKE_RGB = (87, 149, 181)
PALETTE = (                 # ground colour of the level -> colour on the map
    ((58, 62, 40), (84, 122, 82)),          # woods
    ((63, 66, 41), (88, 126, 85)),
    ((66, 76, 39), (96, 134, 84)),
    ((94, 79, 69), (104, 134, 92)),         # the woods' floor on the steep slopes
    ((111, 94, 70), (128, 146, 104)),
    ((101, 102, 68), (142, 162, 104)),
    ((89, 102, 68), (146, 172, 106)),       # meadows
    ((101, 123, 80), (164, 191, 117)),
    ((104, 126, 86), (169, 194, 122)),
    ((124, 150, 101), (186, 205, 140)),
    ((103, 110, 88), (170, 177, 145)),      # alpine grass and scree
    ((114, 117, 99), (182, 182, 160)),
    ((104, 102, 87), (170, 162, 142)),      # rock
    ((88, 90, 79), (156, 152, 138)),
    ((134, 138, 121), (202, 199, 186)),
    ((156, 154, 148), (226, 205, 186)),     # houses
    ((190, 190, 188), (226, 214, 202)),
    ((73, 91, 72), LAKE_RGB),               # the small lakes with no water of their own in the level
    ((69, 88, 70), LAKE_RGB),
)
PALETTE_SIGMA = 6.0
SNOW = (2450.0, 3050.0)     # m: from the first traces to all white
SNOW_RGB = (243, 246, 250)
WATER_SHORE, WATER_DEEP = (122, 186, 205), (47, 108, 152)
WATER_DEPTH = 22.0          # m of the carved bed for the deep colour
LAKE_MIN = 60               # ground squares (12 m) of the smallest piece of a lake
SHORE_LINE = (44, 88, 112)
EDGE_FADE = 90              # ground squares over which the map's border melts into the background
SHADOW = (0.50, 0.54, 0.62)                 # what a slope in full shadow keeps of its colour: cool
MARGIN = 12                 # ground squares round a tile, for the resampling and the shading


def _palette_table():
    """(32, 32, 32, 3) uint8: the map colour of a ground colour (steps of 8)."""
    src = np.array([a for a, _ in PALETTE], np.float32)
    dst = np.array([b for _, b in PALETTE], np.float32)
    g = (np.stack(np.meshgrid(*[np.arange(32)] * 3, indexing="ij"), -1) * 8 + 4).astype(np.float32)
    d2 = ((g[..., None, :] - src) ** 2).sum(-1)
    w = np.exp(-(d2 - d2.min(-1, keepdims=True)) / (2 * PALETTE_SIGMA ** 2))
    return np.rint((w[..., None] * dst).sum(-2) / w.sum(-1, keepdims=True)).astype(np.uint8)


def water_levels(shape, gx0, gy0, sq, water):
    """The level of the lakes' WaterBlocks over every ground vertex, -1e4 where there is none."""
    W = np.full(shape, -1e4, np.float32)
    for o in water:
        (x, y, z), (sx, sy) = o["position"][:3], o["scale"][:2]
        c0, c1 = math.ceil((x - sx / 2 - gx0) / sq), math.floor((x + sx / 2 - gx0) / sq)
        r0, r1 = math.ceil((y - sy / 2 - gy0) / sq), math.floor((y + sy / 2 - gy0) / sq)
        if c1 >= 0 and r1 >= 0:
            sub = W[max(r0, 0):r1 + 1, max(c0, 0):c1 + 1]
            np.maximum(sub, z, out=sub)
    return W


def _blur(a, sigma):
    from scipy.ndimage import gaussian_filter
    return gaussian_filter(a, sigma, mode="nearest")


def _shade(h, m, zf):
    """Light on the heights h (rows run south, m metres apart): 0..1, flat ground FLAT; from the north-west, with a
    weaker light from the west and one from the north, so that no valley side is lost in the dark."""
    dy, dx = np.gradient(h, m)
    dx, dy = dx * zf, -dy * zf                       # east, north
    n = 1 / np.sqrt(1 + dx * dx + dy * dy)
    out = 0
    for az, w in ((315, 0.6), (270, 0.2), (0, 0.2)):
        a = math.radians(az)
        out = out + w * np.clip((-dx * math.sin(a) - dy * math.cos(a)) * n * 0.7071 + n * 0.7071, 0, 1)
    return out


FLAT = 0.7071


# ------------------------------------------------------------------ tiles
class Canvas:
    """The painted ground on the map's pixel grid. Pixel (px, py) of level z covers x0 + px * mpp ..., with
    y from y1 down; the ground's vertex (r, c) stands at (gx0 + c * sq, gy0 + r * sq). The ground is painted once, at
    PAINT squares' size (two pixels a square), into self.base; the coarser levels are its means."""

    def __init__(self, H, C, gx0, gy0, sq, water=()):
        from scipy.ndimage import distance_transform_edt, label
        self.gx0, self.gy0, self.sq = gx0, gy0, sq
        self.nr, self.nc = H.shape
        self.ok = np.isfinite(H)
        self.x0 = gx0 - sq / 2
        self.y1 = gy0 + (self.nr - 0.5) * sq
        self.mpp0 = sq / SCALE0
        # north up from here on
        ok = self.ok[::-1]
        W = water_levels(H.shape, gx0, gy0, sq, water)[::-1]
        self.H = np.where(ok, H[::-1], 0).astype(np.float32)
        if not ok.all():                             # beyond the ground its nearest height, so no cliff is shaded
            r, c = distance_transform_edt(~ok, return_distances=False, return_indices=True)
            self.H = self.H[r, c]
        self.depth = np.clip(W - self.H, -8, 60).astype(np.float32)
        lab, n = label(self.depth > 0)               # a cellar or an underpass below a lake's level is no lake
        small = np.bincount(lab.ravel(), minlength=n + 1) < LAKE_MIN
        self.depth[small[lab] & (lab > 0)] = -1
        q = (np.clip(C, 0, 255).astype(np.uint8) >> 3)[::-1]
        self.C = _palette_table()[q[..., 0], q[..., 1], q[..., 2]]
        # squares that only look like a lake (a dark meadow, a shadow) take the ground next to them
        blue = self.C[..., 2].astype(np.int16) - self.C[..., 0] > 20
        lab, n = label(blue)
        fake = (np.bincount(lab.ravel(), minlength=n + 1) < LAKE_MIN)[lab] & blue
        if fake.any():
            r, c = distance_transform_edt(blue, return_distances=False, return_indices=True)
            self.C[fake] = self.C[r[fake], c[fake]]
        self.C[~ok] = BG
        # single squares (a tree's shade, a roof) are grain at this scale
        self.C = np.asarray(Image.fromarray(self.C).filter(ImageFilter.MedianFilter(3)))
        pad = np.pad(ok, 1)                          # the canvas' own border fades too
        self.fade = np.clip(distance_transform_edt(pad)[1:-1, 1:-1] / EDGE_FADE, 0, 1).astype(np.float32)
        self.base = None

    def level_size(self, z):
        mpp = self.mpp0 * (1 << z)
        w = math.ceil(self.nc * self.sq / mpp)
        h = math.ceil(self.nr * self.sq / mpp)
        return mpp, math.ceil(w / TILE), math.ceil(h / TILE)

    def paint(self, i, j):
        """RGB array (TILE, TILE, 3) of the ground alone, two pixels a square, or None where there is no ground."""
        n = TILE // 2
        r0, c0 = j * n, i * n
        if r0 >= self.nr or c0 >= self.nc or not self.ok[::-1][r0:r0 + n, c0:c0 + n].any():
            return None
        R = np.clip(np.arange(r0 - MARGIN, r0 + n + MARGIN), 0, self.nr - 1)
        K_ = np.clip(np.arange(c0 - MARGIN, c0 + n + MARGIN), 0, self.nc - 1)
        cut = np.ix_(R, K_)
        size = (2 * len(K_), 2 * len(R))

        def fine(a, how=Image.BICUBIC):
            return np.asarray(Image.fromarray(np.ascontiguousarray(a)).resize(size, how))
        h, depth, fade = fine(self.H[cut]), fine(self.depth[cut]), fine(self.fade[cut], Image.BILINEAR)
        col = np.asarray(Image.fromarray(fine(self.C[cut])).filter(ImageFilter.GaussianBlur(1.3))).astype(np.float32)
        m = self.sq / 2
        snow = np.clip((_blur(h, 3) - SNOW[0]) / (SNOW[1] - SNOW[0]), 0, 1)[..., None]
        col += (np.array(SNOW_RGB, np.float32) - col) * snow * 0.9
        # the relief: the slope itself and the mountain it is part of
        s = 0.6 * _shade(_blur(h, 1.2), m, 1.15) + 0.4 * _shade(_blur(h, 7), m, 1.6)
        dark = np.clip((FLAT - s) / FLAT, 0, 1)[..., None] ** 0.9
        lit = np.clip((s - FLAT) / (1 - FLAT), 0, 1)[..., None]
        land = col * (1 - dark * (1 - np.array(SHADOW, np.float32)) * 1.05)
        land += (np.array((255, 250, 232), np.float32) - land) * lit * 0.34
        # the lakes, a pixel wide edge
        t = np.clip(depth / WATER_DEPTH, 0, 1)[..., None] ** 0.6
        lake = np.array(WATER_SHORE, np.float32) * (1 - t) + np.array(WATER_DEEP, np.float32) * t
        gy, gx = np.gradient(depth)
        px = depth / np.maximum(np.hypot(gx, gy), 0.02)              # pixels from the shore, + in the water
        wet = np.clip(px + 0.5, 0, 1)[..., None]
        out = land * (1 - wet) + lake * wet
        line = np.clip(1.6 - np.abs(px), 0, 1)[..., None] * 0.55
        out += (np.array(SHORE_LINE, np.float32) - out) * line
        f = (fade * fade * (3 - 2 * fade))[..., None]
        out = out * f + np.array(BG, np.float32) * (1 - f)
        k = 2 * MARGIN
        return np.clip(out[k:-k, k:-k] + 0.5, 0, 255).astype(np.uint8)


# px width of a road by metres a pixel: 3, 6, 12, 24, 48, 96, 192, 384 (0: not drawn), colour, casing colour
STYLES = {
    "track": ((1.5, 0.9, 0.5), (236, 222, 190), None),
    "minor": ((2.9, 1.4, 0.7, 0.35), (255, 255, 252), (112, 112, 104)),
    "secondary": ((4.2, 2.3, 1.4, 0.8, 0.4), (255, 255, 252), (100, 100, 94)),
    "main": ((5.8, 3.6, 2.4, 1.7, 1.1, 0.6), (255, 214, 102), (124, 92, 34)),
    "motorway": ((7.5, 5.2, 4.0, 3.2, 2.5, 1.9, 1.4, 1.0), (244, 128, 54), (122, 52, 18)),
}
CASING = (1.5, 1.2, 0.9, 0.7, 0.6, 0.5, 0.4, 0.3)       # px on each side
SS = 3                                                  # the roads are drawn this much finer and averaged


class Roads:
    """The roads by class with their boxes, to find those of a tile fast."""

    def __init__(self, roads):
        self.by = {}
        for cls in STYLES:
            ps = [p for c, p in roads if c == cls]
            if ps:
                self.by[cls] = (ps, np.array([[*p.min(0), *p.max(0)] for p in ps]))

    def at(self, cls, x0, y0, x1, y1):
        if cls not in self.by:
            return []
        ps, b = self.by[cls]
        return [ps[k] for k in np.flatnonzero((b[:, 2] > x0) & (b[:, 0] < x1) & (b[:, 3] > y0) & (b[:, 1] < y1))]


def _step(mpp):
    return max(0, int(round(math.log2(mpp / 3.0))))


def draw_roads(img, roads, xa, yb, mpp):
    """The roads on tile image img (its top-left corner is world (xa, yb)); returns the image."""
    k = _step(mpp)
    pad = 12 * mpp
    box = (xa - pad, yb - TILE * mpp - pad, xa + TILE * mpp + pad, yb + pad)
    f = SS / mpp
    lines = {}
    for cls, (widths, col, casing) in STYLES.items():
        w = widths[k] if k < len(widths) else 0
        got = roads.at(cls, *box) if w else []
        if got:
            lines[cls] = (w, col, casing, [((p - [xa, yb]) * [f, -f]).ravel().tolist() for p in got])
    if not lines:
        return img
    # a line thinner than a pixel is drawn one fine pixel wide or more and made fainter
    over = Image.new("RGBA", (TILE * SS, TILE * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(over)
    low = [c for c in ("track", "minor", "secondary", "main") if c in lines]
    for group in (low, [c for c in ("motorway",) if c in lines]):
        for cls in group:
            w, _, casing, pts = lines[cls]
            if casing and w >= 0.9:
                for q in pts:
                    d.line(q, fill=(*casing, 255), width=int(round((w + 2 * CASING[k]) * SS)), joint="curve")
        for cls in group:
            w, col, _, pts = lines[cls]
            px = max(1, int(round(w * SS)))
            a = int(255 * min(1.0, w * SS / px, 0.45 + 0.55 * w))
            for q in pts:
                d.line(q, fill=(*col, a), width=px, joint="curve")
    over = over.resize((TILE, TILE), Image.BOX)
    return Image.alpha_composite(img.convert("RGBA"), over).convert("RGB")


_JOB = {}                   # what the tile workers share (forked, not sent)


def _paint_job(key):
    return key, _JOB["canvas"].paint(*key)


def _tile_job(job):
    """One tile of one level: the ground from the painted level, the roads, the file. Returns its bytes, or 0."""
    z, i, j = job
    cv, base, out_dir = _JOB["canvas"], _JOB["base"], _JOB["out"]
    mpp = cv.mpp0 * (1 << z)
    xa, yb = cv.x0 + i * TILE * mpp, cv.y1 - j * TILE * mpp
    if z == 0:                                       # twice as fine as the painted ground
        n = TILE // 2
        pi, pj = i * n, j * n
        crop = base[1][max(pj - 4, 0):pj + n + 4, max(pi - 4, 0):pi + n + 4]
        left, top = min(pi, 4), min(pj, 4)
        img = Image.fromarray(crop).resize((TILE, TILE), Image.BICUBIC, box=(left, top, left + n, top + n))
    else:
        img = Image.fromarray(base[z][j * TILE:(j + 1) * TILE, i * TILE:(i + 1) * TILE])
    img = draw_roads(img, _JOB["roads"], xa, yb, mpp)
    p = os.path.join(out_dir, str(z), f"{i}_{j}.jpg")
    if os.path.lexists(p):
        os.remove(p)
    img.save(p, quality=QUALITY, optimize=True, subsampling=0 if z <= 3 else 2)
    return os.path.getsize(p)


def _run(fn, jobs, workers):
    """map over the jobs, in forked processes where the system has them (they share the arrays)."""
    import multiprocessing as mp
    if workers < 2 or len(jobs) < 8 or "fork" not in mp.get_all_start_methods():
        yield from map(fn, jobs)
        return
    with mp.get_context("fork").Pool(workers) as pool:
        yield from pool.imap(fn, jobs, chunksize=4)


def build(H, C, gx0, gy0, sq, roads, out_dir, places=(), races=(), sights=(), tour=None, water=(), workers=4):
    """Every tile of every level into out_dir/<z>/<i>_<j>.jpg and out_dir/map.json; returns the json dict.
    Level 0 (3 m a pixel) has only the tiles with roads: elsewhere it would show nothing more than level 1."""
    t0 = time.time()
    cv = Canvas(H, C, gx0, gy0, sq, water)
    _, nx, ny = cv.level_size(1)
    top = 1
    while max(cv.level_size(top)[1:]) > 1:
        top += 1
    side = 1 << (top - 1)                            # tiles of level 1 under the coarsest tile
    nx1, ny1 = (nx + side - 1) // side * side, (ny + side - 1) // side * side
    _JOB.clear()
    _JOB.update(canvas=cv, roads=Roads(roads), out=out_dir)
    ground = np.empty((ny1 * TILE, nx1 * TILE, 3), np.uint8)
    ground[:] = BG
    have = {1: []}
    for (i, j), a in _run(_paint_job, [(i, j) for j in range(ny) for i in range(nx)], workers):
        if a is not None:
            ground[j * TILE:(j + 1) * TILE, i * TILE:(i + 1) * TILE] = a
            have[1].append((i, j))
    log("ground painted: %d tiles in %.0f s" % (len(have[1]), time.time() - t0))
    base = {1: ground}
    for z in range(2, top + 1):
        base[z] = np.asarray(Image.fromarray(base[z - 1]).reduce(2))
        have[z] = sorted({(i // 2, j // 2) for i, j in have[z - 1]}, key=lambda t: t[::-1])
    _JOB["base"] = base
    T0 = TILE * cv.mpp0
    near = set()                                     # level 0: the tiles the roads run over
    for _, p in roads:
        n = np.maximum(np.ceil(np.hypot(*np.diff(p, axis=0).T) / (T0 / 4)).astype(int), 1)
        q = np.concatenate([np.linspace(a, b, k + 1) for a, b, k in zip(p[:-1], p[1:], n)]) if n.max() > 1 else p
        near |= set(zip(((q[:, 0] - cv.x0) // T0).astype(int).tolist(), ((cv.y1 - q[:, 1]) // T0).astype(int).tolist()))
    full = set(have[1])
    have[0] = sorted((t for t in near if (t[0] // 2, t[1] // 2) in full), key=lambda t: t[::-1])
    levels, nbytes = [], 0
    for z in range(top + 1):
        mpp, nx, ny = cv.level_size(z)
        os.makedirs(os.path.join(out_dir, str(z)), exist_ok=True)
        size = sum(_run(_tile_job, [(z, i, j) for i, j in have[z]], workers))
        nbytes += size
        levels.append({"z": z, "mpp": mpp, "nx": nx, "ny": ny, "tiles": ["%d_%d" % t for t in have[z]]})
        log("level %d (%.0f m a pixel): %d tiles, %.1f MB" % (z, mpp, len(have[z]), size / 1e6))
    _JOB.clear()
    info = {"version": 2, "tile": TILE, "x0": cv.x0, "y1": cv.y1, "mpp0": cv.mpp0, "bg": list(BG),
            "width_m": cv.nc * sq, "height_m": cv.nr * sq, "levels": levels, "places": list(places),
            "races": list(races), "sights": list(sights), "tour": tour, "waters": lake_names(cv),
            "credits": "Map from the level's own ground and AI roads (swisstopo, OpenStreetMap contributors)"}
    with open(os.path.join(out_dir, "map.json"), "w", encoding="utf-8") as f:       # the game's reader drops the backslash of \u00fc
        json.dump(info, f, separators=(",", ":"), ensure_ascii=False)
    log("%d tiles, %.1f MB in %.0f s" % (sum(len(lv["tiles"]) for lv in levels), nbytes / 1e6, time.time() - t0))
    return info


# the lakes' names: LV95 of a point well out on the water, metres a pixel up to which the name is shown
LAKES = (("Lago Maggiore", 2702500, 1110500, 150), ("Lago di Lugano", 2720200, 1094900, 110),
         ("Lago di Vogorno", 2709500, 1119300, 30), ("Lago Ritom", 2696000, 1155000, 30),
         ("Lago di Luzzone", 2716500, 1158500, 30), ("Lago di Como", 2735500, 1080500, 110))


def lake_names(cv):
    """[{label, x, y, mpp}] of the LAKES that are water on this map."""
    out = []
    for name, e, n, mpp in LAKES:
        x, y = lv95_to_local(e, n)
        c, r = int(round((x - cv.gx0) / cv.sq)), cv.nr - 1 - int(round((y - cv.gy0) / cv.sq))
        if 0 <= r < cv.nr and 0 <= c < cv.nc and (cv.depth[max(r - 40, 0):r + 41, max(c - 40, 0):c + 41] > 0.5).any():
            out.append({"label": name, "x": round(x), "y": round(y), "mpp": mpp})
    return out


# ------------------------------------------------------------------ spawn names
def fetch_settlements(cache_dir=None, timeout=60):
    """[(name, x, y)] of every swissNAMES3D settlement ("Ort") in local metres, or [] without the network."""
    try:
        path = None
        if cache_dir:
            os.makedirs(cache_dir, exist_ok=True)
            got = [f for f in os.listdir(cache_dir) if f.startswith("swissnames3d") and f.endswith("_2056.csv.zip")]
            path = os.path.join(cache_dir, sorted(got)[-1]) if got else None
        if not path:
            items = json.load(urllib.request.urlopen(NAMES_STAC + "?limit=100", timeout=timeout))["features"]
            item = sorted(items, key=lambda f: f["id"])[-1]
            href, name = next((a["href"], n) for n, a in item["assets"].items() if n.endswith("_2056.csv.zip"))
            data = urllib.request.urlopen(href, timeout=600).read()
            path = os.path.join(cache_dir or ".", name)
            with open(path, "wb") as f:
                f.write(data)
        out = []
        with zipfile.ZipFile(path) as z:
            member = next(n for n in z.namelist() if n.endswith("_PKT.csv"))
            r = csv.reader(io.TextIOWrapper(z.open(member), encoding="utf-8-sig"), delimiter=";")
            head = next(r)
            log("swissNAMES3D columns: %s" % ";".join(head))
            places, cats, stat = {}, {}, {}
            for row in r:
                d = dict(zip(head, row))
                if d.get("OBJEKTART") != "Ort":
                    continue
                st = "%s/%s/%s" % (d.get("STATUS", ""), d.get("SPRACHCODE", ""), d.get("NAMEN_TYP", ""))
                stat[st] = stat.get(st, 0) + 1
                key = d.get("UUID") or (d["E"], d["N"])   # one place, its names in several languages and forms
                # the place's own name first: official and no exonym (Lugano, not its Romansh Ligiaun)
                rank = (0 if "offiz" in d.get("STATUS", "").lower() else 2) + ("exonym" in d.get("NAMEN_TYP", "").lower())
                if key not in places:
                    x, y = lv95_to_local(float(d["E"]), float(d["N"]))
                    cat = d.get("EINWOHNERKATEGORIE", "")
                    cats[cat] = cats.get(cat, 0) + 1
                    places[key] = [rank, d["NAME"], x, y, population(cat), []]
                pl = places[key]
                pl[5].append((rank, d["NAME"]))
                if rank < pl[0]:
                    pl[0], pl[1] = rank, d["NAME"]
            # (name, x, y, population, every name of the place): Bellinzona, not its French Bellinzone
            out = [(pl[1], pl[2], pl[3], pl[4], tuple(n for r, n in sorted(pl[5], key=lambda q: q[0])),
                    tuple(n for r, n in pl[5] if r == pl[0])) for pl in places.values()]
        log("swissNAMES3D names (status/language/type): %s" % json.dumps(stat, ensure_ascii=False))
        log("swissNAMES3D: %d settlements (%s), population classes %s" % (
            len(out), os.path.basename(path), json.dumps(cats, ensure_ascii=False)))
        return out
    except Exception as e:                       # the cloud sessions have no swisstopo: the fallback names
        log("swissNAMES3D not available (%s): spawn names from the village points" % e)
        return []


def population(cat):
    """The lower bound of a swissNAMES3D population class ("100 bis 499", "1'000 bis 1'999", "< 20", ""): 0 unknown."""
    nums = re.findall(r"\d+", (cat or "").replace("'", "").replace("\u2019", ""))
    if not nums or cat.strip().startswith("<") or "unter" in cat.lower():
        return 0
    return int(nums[0])


def _unslug(s):
    """'vira__gambarogno' -> 'Vira (Gambarogno)', 'cassina_d_agno' -> "Cassina d'Agno", 's__nazzaro' -> 'S. Nazzaro'."""
    s = re.sub(r"^s__", "s. ", s)
    s = re.sub(r"^sta__", "sta. ", s)
    m = re.fullmatch(r"(.+?)__(.+)", s)
    if m:
        s = "%s (%s)" % (m.group(1), m.group(2))
    s = re.sub(r"_(d|l)_", r" \1'", s).replace("_", " ")
    small = {"di", "in", "d'", "sopra", "del", "della", "al", "da"}
    words = [w if w in small else w[:1].upper() + w[1:] for w in s.split(" ")]
    words = [w[:2].upper() + w[2:] if w.startswith("(") else w for w in words]
    return re.sub(r"(d|l)' ", r"\1'", " ".join(words))


def _slug(name):
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return "".join(c if c.isalnum() else "_" for c in s).strip("_")


DIRS = ("E", "NE", "N", "NW", "W", "SW", "S", "SE")


def _away(x, y, px, py):
    d = math.hypot(x - px, y - py)
    a = math.degrees(math.atan2(y - py, x - px)) % 360
    return d, DIRS[int((a + 22.5) // 45) % 8]


def _weight(pop):
    """How much farther a bigger place may be than a hamlet and still be the one a point is named after."""
    return 1.0 if pop < 20 else 1.3 if pop < 100 else 1.8 if pop < 1000 else 2.5


def _with_dist(lab, d, dirn, fine=False):
    km = ("%.1f" % (d / 1000)) if d < 1950 or fine else "%.0f" % (d / 1000)
    return "%s (%s km %s)" % (lab, km, dirn)


def spawn_names(spawns, settlements):
    """{objectname: label} for the SpawnSphere objects (name, position) of the base, from the settlements.

    A village point (spawn_<slug>) takes its village's name. A route point (GENERIC) takes the place that is nearest
    when a bigger place counts as nearer (_weight: a village 1.5 km off beats a farm 0.7 km off): within NEAR_M x
    weight its plain name, or "<place> (0.6 km S)" when another point has that name already; farther than FAR_M from
    every place, the nearest place of any size with its distance. A label still given twice gets one decimal more,
    then a number."""
    pts = [(o["name"], float(o["position"][0]), float(o["position"][1])) for o in spawns]
    slugs = {}
    for name, x, y in pts:
        m = re.fullmatch(r"ti_[m0-9]+_[m0-9]+_spawn_(.+)", name) or re.fullmatch(r"spawn_(.+)", name)
        slugs[name] = m.group(1) if m else name  # spawn_magliaso_paese: the village Magliaso, not a route point
    village_of = {n: s[:-6] if s.endswith("_paese") else s for n, s in slugs.items()}
    villages = {village_of[n] for n, s in slugs.items() if s not in GENERIC}
    out, fine = {}, {}
    if settlements:
        S = np.array([[s[1], s[2]] for s in settlements])
        W = np.array([_weight(s[3] if len(s) > 3 else 0) for s in settlements])
        names, by_slug = [], {}
        for k, s in enumerate(settlements):
            alts = s[4] if len(s) > 4 else (s[0],)
            best = s[5] if len(s) > 5 else alts       # the names of the best rank (several official languages)
            own = [a for a in best if _slug(a) in villages]   # the name the zone's village point was made from
            names.append(own[0] if own else s[0])
            for a in alts:
                by_slug.setdefault(_slug(a), []).append(k)
        used = set()
        for name, x, y in pts:                    # the village points first: their own name
            if slugs[name] in GENERIC:
                continue
            ks = [q for q in by_slug.get(village_of[name], ())
                  if math.hypot(S[q, 0] - x, S[q, 1] - y) <= 3 * NEAR_M]
            if ks:
                k = min(ks, key=lambda q: (S[q, 0] - x) ** 2 + (S[q, 1] - y) ** 2)
            else:
                k = int(np.argmin(((S - [x, y]) ** 2).sum(1) / W ** 2))
            d, dirn = _away(x, y, S[k, 0], S[k, 1])
            out[name] = names[k] if d <= NEAR_M * W[k] else _with_dist(names[k], d, dirn)
            fine[name] = (names[k], d, dirn)
            used.add(k)
        for name, x, y in sorted(pts):
            if slugs[name] not in GENERIC:
                continue
            d = np.hypot(S[:, 0] - x, S[:, 1] - y)
            k = int(np.argmin(d / W))
            if d[k] > FAR_M:
                k = int(np.argmin(d))
            dd, dirn = _away(x, y, S[k, 0], S[k, 1])
            plain = dd <= NEAR_M * W[k] and k not in used
            out[name] = names[k] if plain else _with_dist(names[k], max(dd, 100.0), dirn)
            fine[name] = (names[k], max(dd, 100.0), dirn)
            used.add(k)
    else:                                        # no gazetteer: the village slugs as words, route points after them
        named = [(_unslug(village_of[n]), x, y) for n, x, y in pts if slugs[n] not in GENERIC]
        for name, x, y in pts:
            if slugs[name] not in GENERIC:
                out[name] = _unslug(village_of[name])
            elif named:
                lab, px, py = min(named, key=lambda q: (q[1] - x) ** 2 + (q[2] - y) ** 2)
                d, dirn = _away(x, y, px, py)
                out[name] = lab if d <= NEAR_M else _with_dist(lab, max(d, 100.0), dirn)
                fine[name] = (lab, max(d, 100.0), dirn)
            else:
                out[name] = name
    # a label still given twice: one decimal more, then a number (the village points keep the plain name)
    count = set()
    for name in sorted(out, key=lambda n: (slugs[n] in GENERIC, n)):
        lab = out[name]
        if lab in count and name in fine:
            lab = _with_dist(*fine[name], fine=True)
        n, base = 2, lab
        while lab in count:
            lab = "%s %d" % (base, n)
            n += 1
        out[name] = lab
        count.add(lab)
    return out


# the towns the map names from afar, also when no gazetteer gave their population
TOWNS = ("Lugano", "Bellinzona", "Locarno", "Mendrisio", "Chiasso", "Biasca", "Airolo")


def place_rank(label, settlements=()):
    """3 a town, 2 a village of 1,000 people or more, 1 a village, 0 a point beside one ("Acla (6 km SW)")."""
    if label in TOWNS:
        return 3
    if re.search(r"\((<|[\d.]+) ?km [NESW]+\)", label) or re.search(r" \d+$", label):
        return 0
    pop = max((s[3] for s in settlements if len(s) > 3 and s[0] == label), default=0)
    return 3 if pop >= 10000 else 2 if pop >= 1000 else 1


def places_of(spawns, labels, settlements=()):
    """[{name, label, x, y, rank}] for the map page, sorted by label."""
    out = [{"name": o["name"], "label": labels.get(o["name"], o["name"]),
            "x": round(float(o["position"][0]), 1), "y": round(float(o["position"][1]), 1)} for o in spawns]
    for p in out:
        p["rank"] = place_rank(p["label"], settlements)
    return sorted(out, key=lambda p: unicodedata.normalize("NFKD", p["label"]).lower())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ground", required=True, help="npz of farlod.Ground.save")
    ap.add_argument("--base", required=True, help="levels/ticino of a base (stream.json, main/)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--names", help="folder with the swissNAMES3D csv zip (cache)")
    a = ap.parse_args()
    s = json.load(open(os.path.join(a.base, "stream.json")))
    d = np.load(a.ground)
    cx0, cy0, ncx, ncy, tm = d["o"]
    sq = float(tm) / 32
    objs = []
    for dp, _, fs in os.walk(os.path.join(a.base, "main")):
        for f in fs:
            if f == "items.level.json":
                objs += [json.loads(l) for l in open(os.path.join(dp, f)) if l.strip()]
    spawns = [o for o in objs if o.get("class") == "SpawnSphere"]
    settlements = fetch_settlements(a.names)
    labels = spawn_names(spawns, settlements)
    for k in sorted(labels)[:400]:
        print(k, "->", labels[k])
    build(d["H"], d["C"].astype(np.float32), s["origin"][0] + int(cx0) * float(tm), s["origin"][1] + int(cy0) * float(tm),
          sq, roads_of(objs), a.out, places_of(spawns, labels, settlements),
          water=[o for o in objs if o.get("class") == "WaterBlock"])


if __name__ == "__main__":
    main()
