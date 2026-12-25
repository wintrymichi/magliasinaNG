"""ai_graph: a road of a single node (Locarno, ti_m1_2) is left out, the others stay."""
import ai_graph


def road(name, nodes, **kw):
    return dict({"class": "DecalRoad", "name": name, "drivability": 1, "position": nodes[0][:3],
                 "nodes": [list(map(float, n)) for n in nodes]}, **kw)


def test_one_node_road_dropped():
    roads = [road("a", [[0, 0, 0, 6], [50, 0, 0, 6]], oneWay=True), road("dot", [[50, 0, 0, 6]], oneWay=True),
             road("b", [[100, 0, 0, 6], [50, 0, 0, 6]], oneWay=True)]
    rep = {}
    ai_graph.ai_graph(roads, rep)
    assert rep["one_node_roads_dropped"] == ["dot"]
    assert {o["name"] for o in roads} == {"a", "b"}


def test_rejoin_road_with_both_ends_in_the_joint():
    """Locarno (ti_m1_2): one road left the source and arrived at the sink; both its ends were cut, one node was left."""
    for order in (((0, 0), (1, 0)), ((1, 0), (0, 0))):
        roads = [road("loop", [[0, 0, 0, 6], [5, 5, 0, 6], [10, 0, 0, 6]], oneWay=True),
                 road("out", [[0, 0, 0, 6], [0, -9, 0, 6], [0, -20, 0, 6]], oneWay=True),
                 road("in", [[10, -20, 0, 6], [10, -9, 0, 6], [10, 0, 0, 6]], oneWay=True)]
        for ins in ([(0, 2), (2, 2)], [(2, 2), (0, 2)]):
            rr = [dict(o, nodes=[list(v) for v in o["nodes"]]) for o in roads]
            ai_graph._rejoin(rr, list(order), ins, [5, 0, 0])
            assert min(len(o["nodes"]) for o in rr) >= 2


def test_a_road_between_two_roundabouts():
    """ti_2_m3: the road lost its nodes inside the first ring and the second one still counted them (IndexError)."""
    import numpy as np

    def ring(name, cx, r=14.0):
        a = np.radians(np.arange(0, 361, 20))
        return [road(name + str(k), [[cx + r * np.cos(t), r * np.sin(t), 0, 6] for t in a[i:j + 1]], oneWay=True)
                for k, (i, j) in enumerate(((0, 9), (9, 18)))]
    arm = road("arm", [[x, 0, 0, 6] for x in (9, 11, 13, 15, 40, 65, 85, 87, 89, 91)])
    for q in (9.0, 91.0):                                           # swissTLM3D: the arms end 5 m inside the ring
        arm["nodes"][0 if q < 50 else -1][0] = q
    roads = ring("a", 0) + ring("b", 100) + [arm]
    for o, i, x in ((roads[0], 0, 9.0), (roads[1], -1, 9.0), (roads[2], -1, 91.0), (roads[3], 0, 91.0)):
        o["nodes"][i][0] = x
    rep = {}
    ai_graph.ring_snap(roads, rep)
    assert rep["rings"] == 2
    x = [v[0] for v in roads[-1]["nodes"]]
    assert abs(x[0] - 14) < 1.0 and abs(x[-1] - 86) < 1.0 and len(x) < 10
