import marking_sense as ms


def line(*p, on=None, c="w", k="solid"):
    p = [list(map(float, q)) for q in p]
    n = float(ms.length(__import__("numpy").array(p))[-1])
    return {"c": c, "w": 0.15, "k": k, "p": p, "on": on or [[0.0, n]]}


def box(x0, y0, x1, y1, t, c="w"):
    return {"c": c, "t": t, "p": [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]}


def paint(d):
    return [round(sum(b - a for a, b in ln["on"]), 1) for ln in d["lines"]]


def test_a_lane_line_ends_at_the_stop_line():
    d = {"lines": [line((0, 0), (0, 40))], "polys": [box(0, 34, 3.5, 34.5, "stop")]}
    new, rep = ms.tidy(d)
    assert rep["past_stop"] == 1 and abs(paint(new)[0] - 34.25) < 0.1
    assert d["lines"][0]["on"] == [[0.0, 40.0]]                      # the survey itself stays as it is
    # one that goes on across the junction stays
    assert ms.tidy({"lines": [line((0, 0), (0, 80))], "polys": d["polys"]})[1]["past_stop"] == 0
    # and one along the stop line
    assert ms.tidy({"lines": [line((-9, 34.2), (5, 34.4))], "polys": d["polys"]})[1]["past_stop"] == 0


def test_an_arrow_stands_alone():
    arrow = box(1.6, 10, 2.0, 15, "arrow")
    new, rep = ms.tidy({"lines": [line((1.8, 14.5), (2.2, 18)), line((0, 0), (0, 40))], "polys": [arrow]})
    assert rep["at_arrow"] == 1 and paint(new) == [40.0] and len(new["polys"]) == 1
    new, rep = ms.tidy({"lines": [line((1.8, -20), (1.8, 50))], "polys": [arrow]})
    assert rep["false_arrow"] == 1 and not new["polys"] and paint(new) == [70.0]


def test_lone_dashes_and_strokes_side_by_side():
    dashes = [line((0, 9 * i), (0, 9 * i + 3), k="dash") for i in range(4)]
    assert ms.tidy({"lines": dashes, "polys": []})[1]["lone_dash"] == 0
    new, rep = ms.tidy({"lines": dashes + [line((5, 10), (7, 10.5))], "polys": []})
    assert rep["lone_dash"] == 1 and len(new["lines"]) == 4
    new, rep = ms.tidy({"lines": [line((2, 0), (2, 1.8)), line((3, .2), (3, 2)), line((0, -20), (0, 40))], "polys": []})
    assert rep["side_by_side"] == 2 and paint(new) == [60.0]
    # the two lines of a double line are long
    assert ms.tidy({"lines": [line((0, 0), (0, 40)), line((.4, 0), (.4, 40))], "polys": []})[1]["side_by_side"] == 0


def test_a_second_time_nothing_is_left():
    d = {"lines": [line((0, 0), (0, 40)), line((5, 10), (7, 10.5)), line((1.8, 14.5), (2.2, 18))],
         "polys": [box(0, 34, 3.5, 34.5, "stop"), box(1.6, 10, 2.0, 15, "arrow")]}
    again = ms.tidy(ms.tidy(d)[0])[1]
    assert not again.pop("where") and not any(again.values())
