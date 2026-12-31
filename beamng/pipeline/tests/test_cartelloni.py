"""cartelloni.thin: not the same board twice, not a town full of boards, nothing else touched."""
import numpy as np
import cartelloni

N, S = np.array([0.0, 1.0]), np.array([0.0, -1.0])


def spot(x, f=N, n=1, y=0.0):
    return np.array([x, y]), f, n


def test_a_board_seen_twice_stays_once_the_better_seen_one():
    assert cartelloni.thin([spot(0), spot(12, n=3), spot(60)]) == [1, 2]


def test_the_other_side_of_the_road_may_stand_nearer():
    assert cartelloni.thin([spot(0), spot(12, S)]) == [0, 1]
    assert cartelloni.thin([spot(0), spot(6, S)]) == [0]


def test_no_more_than_the_limit_in_one_area_and_sparse_roads_stay_whole():
    town = [spot(30.0 * k) for k in range(12)]
    assert cartelloni.thin(town) == list(range(cartelloni.AREA_MAX))
    road = [spot(100.0 * k) for k in range(12)]
    assert cartelloni.thin(road) == list(range(12))


def test_posters_are_invented_and_keep_their_cells():
    """29 posters in their order (the boards of finished levels point to the cells); no name near one of a real chain."""
    import difflib
    import signs_before
    posts = cartelloni.posters()
    assert len(posts) == 29 and len({b for _, b in posts}) == len(cartelloni.ADS) == 13
    real = [w.lower() for w in ("Migros", "Coop", "Denner", "Lidl", "Aldi", "Volg", "Manor", "Jumbo", "MediaMarkt", "Raiffeisen", "PostFinance",
                                "Salt", "Decathlon", "Spar", "Landi", "Swisscom", "Sunrise", "UBS", "BancaStato", "Ikea")]
    real += [b[1].lower() for b in signs_before.BRANDS.values()]
    for _, title, *_rest in cartelloni.ADS:
        assert max(difflib.SequenceMatcher(None, title.lower(), r).ratio() for r in real) < 0.67, title
