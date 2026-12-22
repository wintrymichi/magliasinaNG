"""Hidden faces of the houses, the road walls and the far carriageways are taken out (optimisation round of 2026-12-21).

michi: "optimise the whole map ... make it less heavy", without a visible loss. perf_trim took the faces nobody can see
out of the house dressing and the rails; this step does the same for what perf_trim leaves alone. All of it works on the
compiled shapes (.cdae) of a built level and takes whole triangles, never a part of one:

- BURIED, in every drawn level of the building tiles (bld_*, bld_m3_*) and for the stone walls of the road tiles
  (mp_road_wall): side faces wholly under the terrain, by the rule of perf_trim (the highest corner 0.30 m or more under
  the lowest terrain of every square the triangle touches; nothing where the terrain has a hole). The game draws the
  terrain coarser far away: a face stays if a grid 2, 4 or 8 times as wide would bare more than FAR_PX of it (the
  distances in COARSE are an estimate, from a 16 px terrain error; the game was not asked).
- SKIRTS, in the coarser level of the road tiles (drawn from about 700 m): the vertical faces under the edge of a surface
  whose top is less than SKIRT_H m over the terrain on both sides, and SKIRT_PX pixels or less high at the nearest place
  that level is drawn from. Never the stone walls and the parapets.
- DECOR: the windows and shutters of the two Novaggio shapes that are under the ground (the BURIED rule, all faces).
- AWNINGS: the cloth of the Tresa Bay hotel that was built at the wrong place, 50 m under the ground and 2.5 km from the
  hotel. With it the shape was 1,274 m in radius and so never culled: bounds, centre and radius are worked out again.
- RIVERS: a river shape that lies wholly under the terrain goes, file and scene object.

Collision: a shape that cars still hit with its drawn mesh ("Visible Mesh", "Visible Mesh Final") loses only its BURIED
faces: the terrain, at least 0.30 m above them everywhere, stops a car first. SKIRTS wait for a shape with a collision
mesh of its own or none, so run this after perf_collision.

Left alone: roofs, horizontal faces, rivers partly under the terrain. Bounds, centre, radius (but the hotel's) and detail
sizes stay, so no switch moves. The vertices left are the old ones, bit for bit, in the old order.
Tried and left out: the walls between joined houses (up to a tenth of the finest building level in the audits). Rays from
both sides of a face that all end at a wall or at the ground do not prove it hidden, they may cross the street first: on
three tiles viewers in the open saw 25 to 75 of the 465 to 876 faces picked that way. With places along the rays tested
for a view of the sky only 12 to 44 faces per tile were left: the houses are not closed under their eaves.
Not proved without the game: how coarsely it draws the terrain far away. SKIRTS uses the terrain of the .ter.

Runs after perf_collision (the collision is made from the finest drawn level), perf_joints and perf_trim, before
perf_models, perf_distance and perf_far. Idempotent: art/perf_hidden.json marks a level that had it.
Alone: python perf_hidden.py LEVELROOT [REPORT.json]
"""
import glob, json, os, re, sys, time
import numpy as np
import cdae
import perf_trim as pt
from config import LEVEL_NAME

MARK = "art/perf_hidden.json"
BLD = r"buildings/bld_(m3_)?[-+]\d+_[-+]\d+\.cdae$"
ROAD = r"roads/road_(m3_)?[-+]\d+_[-+]\d+\.cdae$"
RIVER = r"water/river_(m3_)?[-+]\d+_[-+]\d+\.cdae$"
DECOR = r"(novaggio_centro/novaggio_decor|negozi_novaggio/negozi_novaggio_decor)\.cdae$"
HOTEL, CLOTH, DEEP = r"tresa_bay/tresa_bay_decor\.cdae$", "mp_tresa_cloth", 10.0       # m under the terrain
KINDS = (("buildings", BLD), ("roads", ROAD), ("rivers", RIVER), ("decor", DECOR), ("hotel", HOTEL))
ROAD_WALL, KEEP_SKIRT = "mp_road_wall", ("mp_road_wall", "mp_bridge_parapet")
SIDE_NZ = 0.3                # |normal z| of a side face
SKIRT_H = 0.15               # m over the terrain
SKIRT_AT = (0.15, 0.35)      # m to either side of the skirt, where the terrain is looked at
SKIRT_PX, SKIRT_FROM = 0.5, 400.0       # px high at most; m to the centre: a level drawn nearer keeps its skirts
FAR_PX = 0.5                 # px of a buried face that coarser terrain may bare
COARSE = ((2, 190.0), (4, 375.0), (8, 750.0))   # every so many terrain points are drawn from so many m on (estimate)
RIVER_UNDER = 0.20           # m under the terrain, at every point


class Ground(pt.Ground):
    def at(self, x, y):
        """The terrain height at points, the lower of the two ways to split a square; -inf outside and over a hole."""
        u, v = (np.asarray(x) - self.x0) / self.sq, (np.asarray(y) - self.y0) / self.sq
        i, j = np.floor(u).astype(np.int64), np.floor(v).astype(np.int64)
        ok = (i >= 0) & (j >= 0) & (i < self.n - 1) & (j < self.n - 1)
        i, j = np.where(ok, i, 0), np.where(ok, j, 0)
        u, v = u - i, v - j
        a, b, c, d = (self.q[j + r, i + s].astype(np.float64) for r, s in ((0, 0), (0, 1), (1, 0), (1, 1)))
        one = np.where(u > v, a + (b - a) * u + (d - b) * v, a + (c - a) * v + (d - c) * u)
        two = np.where(u + v < 1, a + (b - a) * u + (c - a) * v, d + (c - d) * (1 - u) + (b - d) * (1 - v))
        ok &= self.lay[j, i] != 255
        return np.where(ok, self.z0 + np.minimum(one, two) * self.k, -np.inf)

    def bared(self, W):
        """(m,) whether triangles (m, 3, 3) under the terrain would show over the coarser terrain of far away."""
        P = np.concatenate([W, (W + W[:, [1, 2, 0]]) / 2, W.mean(1)[:, None]], 1)
        out = np.zeros(len(W), bool)
        for s, far in COARSE:
            u, v = (P[:, :, 0] - self.x0) / self.sq / s, (P[:, :, 1] - self.y0) / self.sq / s
            i = np.clip(np.floor(u).astype(np.int64), 0, self.n // s - 2)
            j = np.clip(np.floor(v).astype(np.int64), 0, self.n // s - 2)
            u, v = u - i, v - j
            a, b, c, d = (self.q[(j + r) * s, (i + t) * s].astype(np.float64) for r, t in ((0, 0), (0, 1), (1, 0), (1, 1)))
            low = np.minimum(np.where(u > v, a + (b - a) * u + (d - b) * v, a + (c - a) * v + (d - c) * u),
                             np.where(u + v < 1, a + (b - a) * u + (c - a) * v, d + (c - d) * (1 - u) + (b - d) * (1 - v)))
            out |= (P[:, :, 2] - self.z0 - low * self.k).max(1) * pt.PIX_K > FAR_PX * far
        return out


def normals(W):
    n = np.cross(W[:, 1] - W[:, 0], W[:, 2] - W[:, 0])
    size = np.linalg.norm(n, axis=1)
    return n / np.maximum(size, 1e-12)[:, None], size


def points(W):
    """Points all over a triangle (3, 3), at most half a metre apart: on its edges and inside."""
    n = max(int(np.ceil(np.linalg.norm(W - np.roll(W, -1, 0), axis=1).max() / 0.5)), 2)
    a, b = np.meshgrid(np.arange(n + 1), np.arange(n + 1))
    a, b = a[a + b <= n, None] / n, b[a + b <= n, None] / n
    return W[0] + (W[1] - W[0]) * a + (W[2] - W[0]) * b


def low_skirts(f, near, centre, pos, ground):
    """The low vertical faces under the edges of the road, in a level drawn from `near` m to the centre."""
    W = f.V[f.T]
    n, _ = normals(W)
    out = (np.abs(n[:, 2]) < SIDE_NZ) & ~np.isin(f.names, KEEP_SKIRT)
    k = np.flatnonzero(out)
    w = W[k] + pos
    side = n[k, :2] / np.linalg.norm(n[k, :2], axis=1)[:, None]
    low = np.full(len(k), np.inf)
    for c in (w[:, 0], w[:, 1], w[:, 2], w.mean(1)):
        for d in SKIRT_AT:
            for s in (d, -d):
                low = np.minimum(low, ground.at(c[:, 0] + side[:, 0] * s, c[:, 1] + side[:, 1] * s))
    h = w[:, :, 2].max(1) - low                                 # inf where there is no terrain
    dist = near - np.linalg.norm(W[k] - centre, axis=2).max(1)
    out[k] = (h < SKIRT_H) & (dist > 0) & (h * pt.PIX_K <= SKIRT_PX * dist)
    return out


def under(d, pos, ground):
    """Whether everything the shape draws lies RIVER_UNDER m or more under the terrain."""
    for _, ms in pt.levels(d):
        for m in ms:
            if m["primitives"][0]:
                f = pt.Faces(d, m)
                W = f.V[f.T] + pos
                c = W.mean(1)
                if (c[:, 2] > ground.at(c[:, 0], c[:, 1]) - RIVER_UNDER).any():     # most rivers are out here
                    return False
                for w in W:
                    p = points(w)
                    if (p[:, 2] > ground.at(p[:, 0], p[:, 1]) - RIVER_UNDER).any():
                        return False
    return True


def rebound(d):
    """Bounds, centre and radius of the shape and its meshes from the vertices there are, as cdae.encode has them."""
    los, his = [], []
    for m in d["meshes"]:
        if m["type"] == 0 and m["verts"][0]:
            V = cdae.mesh_arrays(m)["verts"]
            lo, hi = V.min(0), V.max(0)
            c = ((lo + hi) * np.float32(0.5)).astype(np.float32)
            m["bounds"], m["center"] = [float(x) for x in (*lo, *hi)], [float(x) for x in c]
            m["radius"] = float(np.sqrt(((V - c) ** 2).sum(1).max()))
            los.append(lo), his.append(hi)
    lo, hi = np.min(los, 0), np.max(his, 0)
    c = ((lo + hi) * np.float32(0.5)).astype(np.float32)
    d["bounds"], d["center"] = [float(x) for x in (*lo, *hi)], [float(x) for x in c]
    d["radius"] = d["tubeRadius"] = float(np.sqrt((((hi - lo) * np.float32(0.5)) ** 2).sum()))


def one(path, kind, pos, solid_mesh, ground):
    """One shape: its statistics; a river to delete has "gone"."""
    size = os.path.getsize(path)
    st = dict(shapes=1, shapes_written=0, triangles_before=0, triangles_after=0, vertices_before=0, vertices_after=0,
              bytes_before=size, bytes_after=size, whole_meshes_kept=0, waiting_for_collision=0, triangles={})
    d = cdae.read(path)
    if kind == "rivers":
        ms = [m for m in d["meshes"] if m["type"] == 0]
        st["triangles_before"] = st["triangles_after"] = sum(m["indices"][0] // 3 for m in ms)
        st["vertices_before"] = st["vertices_after"] = sum(m["verts"][0] for m in ms)
        if not solid_mesh and under(d, pos, ground):
            st.update(gone=True, triangles_after=0, vertices_after=0, bytes_after=0)
        return st
    done, ch = set(), False
    for near, ms in pt.levels(d):
        ms = [m for m in ms if id(m) not in done]
        done |= {id(m) for m in ms}
        fs = [pt.Faces(d, m) for m in ms if m["primitives"][0]]

        def drop(f, t, what):
            st["triangles"][what] = st["triangles"].get(what, 0) + int((t & ~f.drop).sum())
            f.drop |= t
        for f in fs:
            st["triangles_before"] += len(f.T)
            st["vertices_before"] += len(f.V)
            t = pt.buried(f, pos, ground)
            t[t] = ~ground.bared(f.V[f.T[t]] + pos)
            side = np.abs(normals(f.V[f.T])[0][:, 2]) < SIDE_NZ
            if kind == "buildings":
                drop(f, t & side, "buried")
            elif kind == "roads":
                drop(f, t & side & (f.names == ROAD_WALL), "buried_road_wall")
            elif kind == "decor":
                drop(f, t, "buried_decor")
            elif kind == "hotel":
                deep = pt.buried(f, pos + [0, 0, DEEP - pt.BURIED], ground)
                drop(f, deep & (f.names == CLOTH), "awnings")
        if solid_mesh:
            st["waiting_for_collision"] = 1
        elif kind == "roads" and near >= SKIRT_FROM:
            for f in fs:
                drop(f, low_skirts(f, near, np.array(d["center"]), pos, ground), "low_skirts")
        for f in fs:
            if f.drop.all():                                    # a level needs something to draw: left as it is
                st["whole_meshes_kept"] += 1
                f.drop[:] = False
            if f.drop.any():
                pt.compact(f)
                ch = True
            st["triangles_after"] += int((~f.drop).sum())
            st["vertices_after"] += f.m["verts"][0]
    if ch:
        if kind == "hotel":
            st["radius"] = [d["radius"]]
            rebound(d)
            st["radius"].append(d["radius"])
        data = cdae.encode_raw(d)
        pt._write(path, data)
        st["shapes_written"], st["bytes_after"] = 1, len(data)
    return st


def scene(lv):
    """{shape path under the level: whether cars hit its drawn mesh}, for every TSStatic."""
    out, pre = {}, "/levels/" + LEVEL_NAME + "/"
    for p in glob.glob(f"{lv}/main/**/items.level.json", recursive=True):
        with open(p, encoding="utf-8") as f:
            for line in f:
                if '"TSStatic"' in line:
                    o = json.loads(line)
                    s = "/" + str(o.get("shapeName", "")).lstrip("/")
                    if s.startswith(pre):
                        hit = o.get("collisionType", "Visible Mesh Final") not in ("None", "Collision Mesh")
                        out[s[len(pre):]] = out.get(s[len(pre):], False) or hit
    return out


def unplace(lv, gone):
    """The scene without the TSStatics of the shapes `gone` (paths under the level); every other line as it was."""
    n = 0
    for p in glob.glob(f"{lv}/main/**/items.level.json", recursive=True):
        with open(p, encoding="utf-8", newline="") as f:
            lines = f.readlines()
        keep = [x for x in lines if not (any(g in x for g in gone) and json.loads(x).get("class") == "TSStatic")]
        if len(keep) < len(lines):
            n += len(lines) - len(keep)
            pt._write(p, "".join(keep).encode())
    return n


def hidden_step(root, report=None, workers=1):
    """workers is not used: one shape at a time is fast enough and keeps the memory small."""
    t0 = time.time()
    lv = root if os.path.isdir(os.path.join(root, "main")) else os.path.join(root, "levels", LEVEL_NAME)
    if os.path.exists(os.path.join(lv, MARK)):
        print("perf_hidden: already run on this level (%s): nothing done" % MARK, flush=True)
        return {"skipped": "already run"}
    ground, at, hit, jobs, skipped = Ground(lv), pt.places(lv), scene(lv), [], 0
    for p in sorted(glob.glob(f"{lv}/art/shapes/**/*.cdae", recursive=True)):
        rel = os.path.relpath(p, lv).replace(os.sep, "/")
        kind = next((k for k, rx in KINDS if re.search(rx, rel)), None)
        if kind and at.get(rel) is None:
            skipped += 1                                        # turned, scaled, placed twice or not at all
        elif kind:
            jobs.append((p, rel, kind))
    if not jobs or not ground.ok:
        print("perf_hidden: no compiled tiles (.cdae) or no terrain in this level: nothing done", flush=True)
        return {"skipped": "nothing to work on"}
    fams, gone = {}, []
    for i, (path, rel, kind) in enumerate(jobs):
        st = one(path, kind, at[rel], hit[rel], ground)
        if st.pop("gone", False):
            gone.append(rel)
        s = fams.setdefault(kind, {})
        for k, v in st.items():
            if k == "triangles":
                for w, c in v.items():
                    s.setdefault(k, {})[w] = s.get(k, {}).get(w, 0) + c
            else:
                s[k] = v if k == "radius" else s.get(k, 0) + v
        if i % 100 == 99:
            print("perf_hidden: %d of %d shapes, %.0f s" % (i + 1, len(jobs), time.time() - t0), flush=True)
    out = dict(families=fams, not_plain=skipped, rivers_gone=gone, objects_gone=unplace(lv, gone) if gone else 0)
    for g in gone:
        os.remove(os.path.join(lv, g))
    if not gone and not any(s["shapes_written"] for s in fams.values()):
        print("perf_hidden: no hidden faces found: nothing done", flush=True)
        return {"skipped": "nothing hidden"}
    if any(s["waiting_for_collision"] for s in fams.values()):
        print("perf_hidden: WARNING, shapes without a collision of their own: only their buried faces went "
              "(run perf_collision first)", flush=True)
    out["seconds"] = round(time.time() - t0)
    for k in ("shapes_written", "triangles_before", "triangles_after", "vertices_before", "vertices_after", "bytes_before",
              "bytes_after"):
        out[k] = sum(s[k] for s in fams.values())
    pt._write(os.path.join(lv, MARK), json.dumps(out, indent=1).encode())
    print("perf_hidden:", json.dumps(out), flush=True)
    if report:
        pt._write(report, json.dumps(out, indent=1).encode())
    return out


if __name__ == "__main__":
    hidden_step(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
