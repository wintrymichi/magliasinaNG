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
