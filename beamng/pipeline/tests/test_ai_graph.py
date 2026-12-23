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
