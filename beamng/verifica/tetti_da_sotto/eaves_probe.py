"""World-space: roof plan seen from below with no down-facing face under it and outside every wall ring."""
import sys, glob, json, os, numpy as np, cv2
from scipy import ndimage
sys.path.insert(0, "/home/claude/magliasinaNG/beamng/pipeline")
import cdae
R = 0.25; lv = sys.argv[1]; LOD = int(sys.argv[4]); HAND = sys.argv[2].split(",")
ROOFW = ("roof", "tile", "tegol", "coppi")
pos = {}
for f in glob.glob(lv + "/main/MissionGroup/**/items.level.json", recursive=True):
    for l in open(f):
        o = json.loads(l)
        if "shapeName" in o: pos[o["shapeName"].split("/levels/magliaso_pura/")[-1]] = o.get("position", [0,0,0])
roof, down, wall = [], [], []
files = glob.glob(lv + "/art/shapes/buildings/*.cdae") + [f for h in HAND for f in glob.glob(lv + f"/art/shapes/{h}/*.cdae")]
for f in files:
    rel = f.split("/levels/magliaso_pura/")[-1]
    if rel not in pos: continue
    p = np.array(pos[rel]); s = cdae.read(f); mats = [m["name"] for m in s["materials"]]
    ob = np.frombuffer(s["objects"][2], "<i4").reshape(s["objects"][0], -1)
    want = {int(o[2]) + LOD for o in ob if o[1] > LOD} | ({int(o[2]) for o in ob if o[1] <= LOD} if LOD else set())
    for mi_, m in enumerate(s["meshes"]):
        if m.get("type") != 0 or mi_ not in want: continue
        a = cdae.mesh_arrays(m); V = a["verts"] + p
        for st, n, mi in a["primitives"]:
            nm = mats[mi & 0xFFFFFF]; P = V[a["indices"][st:st+n].reshape(-1, 3)]
            N = -np.cross(P[:,1]-P[:,0], P[:,2]-P[:,0]); L = np.linalg.norm(N, axis=1)+1e-12; nz = N[:,2]/L
            if any(w in nm for w in ROOFW): roof.append(P[nz > 0.2])
            if "opening" in nm or "glass" in nm: continue
            down.append(P[nz < -0.2]); wall.append(P[np.abs(nz) <= 0.2])
roof, down, wall = (np.concatenate(x).astype(np.float64) for x in (roof, down, wall))
print("tris", len(roof), len(down), len(wall), flush=True)
def bucket(T, S=256.0):
    c = np.floor(T[:, :, :2].mean(1) / S).astype(int); d = {}
    order = np.lexsort((c[:, 1], c[:, 0])); c = c[order]
    keys, idx = np.unique(c, axis=0, return_index=True)
    for k, a, b in zip(keys, idx, list(idx[1:]) + [len(c)]): d[tuple(k)] = order[a:b]
    return d
bR, bD, bW = bucket(roof), bucket(down), bucket(wall)
tot_r = tot_b = 0; spots = []
for k, ir in bR.items():
    lo = np.array(k, float) * 256 - 16; W = int(288 / R)
    def get(T, b):
        ids = [i for dx in (-1, 0, 1) for dy in (-1, 0, 1) for i in [b.get((k[0]+dx, k[1]+dy))] if i is not None]
        return T[np.concatenate(ids)] if ids else T[:0]
    def ras(T, thick=False):
        img = np.zeros((W, W), np.uint8)
        if len(T):
            pts = np.round((T[:, :, :2] - lo) / R * 16).astype(np.int64)
            ok = (np.abs(pts) < 2**28).all((1, 2)); pts = pts[ok].astype(np.int32)
            if thick: cv2.polylines(img, list(pts), True, 1, 1, cv2.LINE_8, 4)
            else:
                for q in pts: cv2.fillConvexPoly(img, q, 1, cv2.LINE_8, 4)
        return img
    mR = ras(roof[ir]); mD = ras(get(down, bD)); mW = ras(get(wall, bW), True)
    inside = ndimage.binary_fill_holes(mW) | ndimage.binary_dilation(mW, iterations=1)
    core = np.zeros_like(mR, bool); c0 = int(16 / R); core[c0:c0 + int(256 / R), c0:c0 + int(256 / R)] = True
    bad = (mR > 0) & (mD == 0) & ~inside & core
    bad = ndimage.binary_opening(bad, iterations=1)
    tot_r += (mR.astype(bool) & core).sum() * R * R; tot_b += bad.sum() * R * R
    lab, n = ndimage.label(bad)
    if n:
        sz = ndimage.sum(bad, lab, range(1, n + 1)) * R * R; cm = ndimage.center_of_mass(bad, lab, range(1, n + 1))
        for a_, c in zip(sz, cm):
            if a_ > 2: spots.append((float(a_), lo[0] + c[1] * R, lo[1] + c[0] * R))
print(f"roof plan {tot_r:.0f} m2, uncovered {tot_b:.0f} m2 ({100*tot_b/tot_r:.2f} %), spots>2 m2: {len(spots)}")
spots.sort(reverse=True)
for s_ in spots[:40]: print("%.1f m2 at (%.0f, %.0f)" % s_)
json.dump(spots, open(sys.argv[3], "w"))
