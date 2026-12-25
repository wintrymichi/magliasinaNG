"""The road network of a zone, small enough to work on away from the runner: python net_probe.py <out.npz> [<survey.wkb>]
network.npz, network_surface.npz and what network_surface.solve reads of the terrain model (its samples across every station),
so that solve() can be run again with changed code without the 7 GB of the zone's build (.github/workflows/zone_probe.yml).
survey.wkb: the surveyed carriageways and their islands and pavements within 40 m of a road bridge, one collection."""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pipeline"))
import network, network_surface as ns
from config import WORK
from geo import Grid

segs, st, node_pos = network.load()
dtm = Grid.load(os.path.join(WORK, "dtm05.npz"))
T, N = ns.tangents(st, segs)
D = ns.dtm_across(dtm, st["x"], st["y"], N, st["width"], (-1 / 3, -1 / 6, 0.0, 1 / 6, 1 / 3))
Dc = ns.dtm_across(dtm, st["x"], st["y"], N, st["width"], np.linspace(-0.4, 0.4, 7))
np.savez_compressed(sys.argv[1], node_pos=node_pos, segs=np.array(json.dumps(segs)), D=D.astype(np.float32), Dc=Dc.astype(np.float32),
                    **{"st_" + k: v for k, v in st.items()}, **{"su_" + k: v for k, v in ns.load().items()})
print(sys.argv[1], os.path.getsize(sys.argv[1]) // 1024, "KB", len(segs), "lines")
if len(sys.argv) > 2:
    import pickle
    import shapely
    av = pickle.load(open(os.path.join(WORK, "av_local.pkl"), "rb"))
    L = [shapely.LineString(np.column_stack([st["x"][q["first"]:q["first"] + q["n"]], st["y"][q["first"]:q["first"] + q["n"]]]))
         for q in segs if q["bridge"] and q["kind"] == "road" and q["n"] > 1]
    G = [g for c in ("strada_sentiero", "marciapiede", "spartitraffico") for g, _ in av["LCSF"].get(c, [])]
    hit = np.unique(shapely.STRtree(G).query(L, predicate="dwithin", distance=40.0)[1]) if L and G else []
    open(sys.argv[2], "wb").write(shapely.to_wkb(shapely.GeometryCollection([G[i] for i in hit])))
