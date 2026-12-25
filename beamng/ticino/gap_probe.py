"""Where a zone's carriageway between a bridge deck and the next road fell to the ground (network_mesh.Network.between_decks):
python gap_probe.py -> one line "gaps <zone> <m2> [[x, y, m2, m deep], ...]" to tell which zones need a rebuild."""
import json, os, sys
import numpy as np
import shapely
from scipy import ndimage as ndi
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pipeline"))
import network_mesh as nm
from config import WORK, ZONE
from geo import Grid

R = 0.5
net = nm.Network()
dtm = Grid.load(os.path.join(WORK, "dtm05.npz"))
on = net.bridge[net.seg] & ~net.path[net.seg]
near = shapely.union_all(shapely.points(net.x[on], net.y[on]).tolist()).buffer(18.0, quad_segs=2) if on.any() else shapely.Polygon()
cells = {}
for i in net.ptree.query(near, predicate="intersects"):
    if net.polys[i]["cls"] != "road":
        continue
    g = net.polys[i]["geom"].intersection(near)
    x0, y0, x1, y1 = np.floor(np.array(g.bounds) / R) * R
    X, Y = (v.ravel() for v in np.meshgrid(np.arange(x0, x1 + R, R) + R / 2, np.arange(y0, y1 + R, R) + R / 2))
    k = shapely.contains_xy(g, X, Y)
    X, Y = X[k], Y[k]
    k = np.isnan(net.heights(X, Y, np.full(len(X), i)))
    X, Y = X[k], Y[k]
    G = dtm.sample(X, Y)
    z = net.between_decks(X, Y, G)
    for x, y, d in zip(X, Y, z - G):
        if d > 0.3:
            cells[int(np.floor(x / R)), int(np.floor(y / R))] = float(d)
spots = []
if cells:
    K = np.array(list(cells))
    lo = K.min(0)
    A = np.zeros(K.max(0) - lo + 1, bool)
    A[tuple((K - lo).T)] = True
    L, n = ndi.label(A, np.ones((3, 3)))
    lab, d = L[tuple((K - lo).T)], np.array(list(cells.values()))
    for q in range(1, n + 1):
        m = lab == q
        if m.sum() * R * R >= 1.0:
            c = (K[m].mean(0) + 0.5) * R
            spots.append([round(float(c[0])), round(float(c[1])), round(float(m.sum() * R * R), 1), round(float(d[m].max()), 1)])
print("gaps", ZONE["name"] if ZONE else "-", round(sum(s[2] for s in spots), 1), json.dumps(sorted(spots, key=lambda s: -s[2])), flush=True)
