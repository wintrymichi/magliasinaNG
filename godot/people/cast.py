"""The people of the Ticino. Types, not persons: nobody real is meant, and every name is as common as it gets.

make(name) gives the parts of a figure. TALL is the size in the game (1 is 1.79 m), FACE and CLOTHES are put together from face.py and wear.py.
"""
import numpy as np
import figure as G
import face as F
import wear as W

TALL = {"ermes": 0.94, "marisa": 0.90, "kevin": 0.99, "fiduciario": 1.02, "urs": 1.06, "salvatore": 0.97, "bernasconi": 1.0, "cantoniere": 0.98,
        "giulia": 0.935, "contessa": 0.97, "ornella": 0.92, "nello": 0.985, "guidatore": 1.0}
WHITE = (0.93, 0.92, 0.89)


def make(name):
    return G.bigger([p for p in globals()["_" + name]() if p is not None])


def _ermes():
    """The pensioner from the grotto."""
    skin = (0.83, 0.58, 0.47)
    b = G.torso(1.04, 0.85)
    h, _ = F.head(skin, old=1.0, nose=1.35, hook=0.4, cheeks=1.25, ears=1.25, double=0.9, eye=(0.25, 0.40, 0.52), lid=0.5, blush=0.75, smile=0.7)
    shirt = W.top(b, (0.72, 0.13, 0.11), W.PLAID, 0.007, 0.972, sleeves=1.0, cuff=(0.60, 0.10, 0.09))
    vest = W.jacket(b, (0.30, 0.24, 0.15), W.WOOL, 0.93, thick=0.013, lapel=False, v_at=1.22, sleeves=0, tris=4400, loose=0.004)
    return h + F.hair_bald((0.86, 0.85, 0.82)) + [F.brows((0.80, 0.79, 0.76), 1.6, 0.6, 1), F.moustache((0.88, 0.87, 0.84), 1.4)] + shirt + vest + W.collar((0.72, 0.13, 0.11), W.PLAID) \
        + W.buttons(vest[0].field, [1.19, 1.11, 1.03], (0.35, 0.25, 0.12), 0.007) + W.trousers(b, (0.33, 0.29, 0.22), W.WOOL, 1.15) + W.shoes((0.28, 0.17, 0.09), (0.12, 0.09, 0.07), 0.03, lace=(0.5, 0.35, 0.15)) \
        + W.hat_felt((0.27, 0.30, 0.20), (0.10, 0.11, 0.07)) + G.hand(skin) + W.cup(1)


def _marisa():
    """La sciura: coat, scarf, hair set every Friday, and an opinion."""
    skin = (0.88, 0.68, 0.58)
    b = G.torso(1.0, 0.55, 0.9)
    h, _ = F.head(skin, old=0.9, nose=1.05, hook=0.3, cheeks=1.15, jaw=0.95, double=0.6, lips=0.95, lip_color=(0.75, 0.12, 0.20), eye=(0.28, 0.42, 0.34), lid=0.45, shadow=(0.45, 0.55, 0.75), blush=0.6, brow=0.7, neck=0.92)
    coat = W.top(b, (0.43, 0.13, 0.24), W.WOOL, 0.014, 0.95, loose=0.016, seed=2, deep=0.0035, name="coat", tris=4200)
    return h + F.hair_perm((0.83, 0.79, 0.84)) + [F.brows((0.45, 0.36, 0.30), 0.7, 1.5)] + F.glasses((0.55, 0.12, 0.16), None, 1.1) + coat \
        + W.skirt((0.43, 0.13, 0.24), W.WOOL, 0.46, 0.075, 1.03, 7, 0.008, 1.16, start=(0.160, 0.148), at_y=0.012, name="coat_tail", hang=0.75) + W.buttons(coat[0].field, [1.32, 1.22, 1.12, 1.02], (0.85, 0.70, 0.40), 0.010) \
        + W.scarf((0.90, 0.62, 0.20), W.SILK, 0.20, True, over=coat[0].field) + _stockings((0.55, 0.42, 0.36), 0.95) + W.shoes((0.14, 0.10, 0.10), (0.08, 0.06, 0.06), -0.022, lace=None, sneaker=False) + G.hand(skin) + W.handbag((0.16, 0.12, 0.13))


def _stockings(color, wide=1.0, upto=0.06, kind=W.LYCRA):
    import sdf as S
    f = S.mirror(G.leg(0.070 * wide, 0.050 * wide, 0.037 * wide, upto))
    return [G.carve("stockings", kind, color, f, [-0.2, -0.13, 0.04], [0.2, 0.13, 0.95], 0.0062, 1400, lambda p: G.weights(p, G.LEGS, 0.02))]


def _kevin():
    """Leasing, and a loud exhaust."""
    skin = (0.84, 0.63, 0.50)
    b = G.torso(0.97, 0.0, slim=0.95)
    h, _ = F.head(skin, jaw=1.05, nose=1.05, lips=1.05, stubble=0.40, eye=(0.24, 0.15, 0.08), lid=0.55, smile=0.8)
    tee = W.top(b, (0.10, 0.10, 0.11), W.PLAIN, 0.006, 0.88, sleeves=0.0, seed=7, tris=2400)
    arms = W.top(b, (0.10, 0.10, 0.11), W.KNIT, 0.006, 0.90, sleeves=1.0, seed=7, cuff=(0.13, 0.13, 0.14))
    vest = W.jacket(b, (0.95, 0.33, 0.06), W.PUFF, 0.90, thick=0.024, lapel=False, v_at=1.02, sleeves=0, puff=0.010, tris=4200, open_w=0.030, loose=0.006)
    return h + F.hair_quiff((0.13, 0.09, 0.07)) + [F.brows((0.12, 0.08, 0.06), 1.1, 0.8)] + F.beard((0.15, 0.10, 0.08), -0.008) + arms + vest + W.hood((0.10, 0.10, 0.11)) \
        + W.trousers(b, (0.14, 0.16, 0.20), W.DENIM, 0.86, 0.10, stack=1.3, belt=None) + W.shoes((0.94, 0.94, 0.93), (0.96, 0.96, 0.95), 0.01, big=1.10) + F.glasses((0.05, 0.05, 0.05), (0.06, 0.10, 0.16), 1.28) \
        + G.hand(skin) + W.phone(1)


def _fiduciario():
    """Lugano, second floor, no name at the bell."""
    skin = (0.85, 0.65, 0.54)
    b = G.torso(1.0, 0.25)
    h, _ = F.head(skin, jaw=1.1, chin=1.2, nose=1.1, brow=1.15, eye=(0.30, 0.36, 0.38), lid=0.55, smile=0.5, stubble=0.15)
    shirt = W.top(b, (0.93, 0.94, 0.96), W.PLAIN, 0.005, 0.972, sleeves=0, deep=0.002, tris=2200)
    suit = W.jacket(b, (0.10, 0.14, 0.24), W.WOOL, 0.80, thick=0.014, v_at=1.10)
    return h + F.hair_short((0.30, 0.28, 0.27), 0.011, 0.185, 0.008) + [F.brows((0.24, 0.21, 0.20), 1.1)] + F.glasses((0.45, 0.35, 0.15), (0.05, 0.05, 0.06), 1.22) + shirt + W.collar((0.95, 0.95, 0.96)) + W.tie((0.62, 0.10, 0.14), shirt[0].field, under=1.13) + suit \
        + W.buttons(suit[0].field, [1.085, 0.995], (0.05, 0.05, 0.06), 0.008, 0.012) + W.trousers(b, (0.10, 0.14, 0.24), W.WOOL, 1.0) + W.shoes((0.23, 0.11, 0.06), (0.06, 0.04, 0.03), lace=(0.12, 0.06, 0.03), sneaker=False) + G.hand(skin) + W.phone(1)


def _urs():
    """Over the Gotthard for the sun."""
    skin = (0.92, 0.66, 0.56)
    b = G.torso(1.06, 0.45)
    h, _ = F.head(skin, jaw=1.12, nose=1.15, cheeks=1.15, old=0.5, eye=(0.25, 0.45, 0.65), lid=0.15, blush=1.0, smile=1.0, ears=1.1)
    shirt = W.top(b, (0.35, 0.55, 0.72), W.PLAID, 0.007, 0.84, sleeves=0.42, seed=4, deep=0.0035)
    out = h + F.hair_short((0.82, 0.72, 0.52), 0.010, 0.190, 0.004) + [F.brows((0.78, 0.66, 0.46), 1.1)] + F.beard((0.84, 0.72, 0.52), 0.004) + F.glasses((0.35, 0.35, 0.38)) + shirt + W.collar((0.35, 0.55, 0.72), W.PLAID)
    out += W.backpack((0.80, 0.16, 0.12), (0.12, 0.12, 0.13), shirt[0].field) + W.trousers(b, (0.66, 0.58, 0.42), W.PLAIN, 1.25, 0.46, top_=0.985, stack=0, belt=None)
    out += W.hat_sun((0.76, 0.70, 0.54), (0.30, 0.26, 0.18), 0.20)
    return out + _bare(skin, legs=True, arms=0.40) + W.sandals(skin, (0.30, 0.19, 0.11), (0.88, 0.87, 0.84)) + G.hand(skin)


def _bare(skin, legs=False, arms=None, wide=1.0):
    """Skin that is seen: lower arms, legs."""
    import sdf as S
    out = []
    if legs:
        f = S.soft(0.02, S.mirror(G.leg(0.066 * wide, 0.049 * wide, 0.033 * wide, 0.08)), S.mirror(S.egg((0.100, -0.022, 0.37), (0.043 * wide, 0.048 * wide, 0.095))))
        out.append(G.carve("legs", 0, skin, f, [-0.2, -0.13, 0.05], [0.2, 0.13, 0.98], 0.0062, 1400, lambda p: G.weights(p, G.LEGS, 0.02)))
    if arms is not None:
        f = S.mirror(S.soft(0.02, G.sleeve(0.046 * wide, 0.027 * wide, 1.0), S.egg(tuple(G.EL + G.ARM * 0.07), (0.040 * wide, 0.038 * wide, 0.07))))
        out.append(G.carve("arms", 0, skin, S.both(f, lambda p: 0.15 - np.abs(p[:, 0])), [-0.55, -0.13, 0.92], [0.55, 0.13, 1.46], 0.0056, 1500, W._arms))
    return out


def _salvatore():
    """Up at four, home at eight: the queue at Ponte Tresa is his second home."""
    skin = (0.78, 0.56, 0.43)
    b = G.torso(1.03, 0.30)
    h, _ = F.head(skin, jaw=1.12, nose=1.2, hook=0.2, brow=1.2, stubble=0.65, old=0.45, eye=(0.20, 0.12, 0.06), lid=0.72, smile=-0.3)
    j = W.top(b, (0.18, 0.30, 0.44), W.PLAIN, 0.013, 0.86, seed=11, deep=0.006, cuff=(0.13, 0.22, 0.33), name="jacket")
    return h + F.hair_short((0.12, 0.10, 0.09), 0.012, 0.182, 0.010) + [F.brows((0.10, 0.08, 0.07), 1.5, 0.6)] + j + W.collar((0.16, 0.27, 0.40), W.PLAIN, 0.036, 0.026, (0.074, 0.072)) + W.strip(j[0].field, (0.60, 0.62, 0.64), W.METAL, -0.005, 0.005, 0.87, 1.42, name="zip") \
        + W.strip(j[0].field, (0.15, 0.25, 0.37), W.PLAIN, 0.045, 0.135, 1.22, 1.32, 0.004) + W.trousers(b, (0.25, 0.26, 0.28), W.PLAIN, 1.2, belt=None) + W.shoes((0.30, 0.22, 0.14), (0.10, 0.08, 0.07), 0.045, big=1.08, lace=(0.75, 0.55, 0.15)) + G.hand(skin) + W.shopping_bag((0.05, 0.25, 0.62), -1)


def _bernasconi():
    """Village police, proud of the new radar."""
    skin = (0.85, 0.62, 0.51)
    b = G.torso(1.04, 0.65)
    h, _ = F.head(skin, jaw=1.05, nose=1.1, cheeks=1.1, double=0.7, eye=(0.28, 0.30, 0.25), lid=0.3, smile=0.1, old=0.3)
    sh = W.top(b, (0.52, 0.66, 0.80), W.PLAIN, 0.007, 0.972, sleeves=1.0, cuff=(0.48, 0.62, 0.76))
    v = W.jacket(b, (0.80, 0.90, 0.10), W.HIVIS, 0.92, thick=0.015, lapel=False, v_at=1.34, sleeves=0, tris=4400, loose=0.006)
    bands = W.band(v[0].field, 1.085, 0.022, (0.80, 0.82, 0.84)) + W.band(v[0].field, 1.20, 0.022, (0.80, 0.82, 0.84), x=0.19)
    return h + F.hair_short((0.34, 0.25, 0.18), 0.008, 0.182, 0.0) + [F.brows((0.30, 0.21, 0.15), 1.3), F.moustache((0.34, 0.25, 0.18), 1.05, 0.5)] + sh + W.collar((0.52, 0.66, 0.80)) + W.tie((0.07, 0.09, 0.16), sh[0].field, W.PLAIN, 1.30) + v + bands \
        + W.trousers(b, (0.09, 0.11, 0.19), W.WOOL, 1.1) + W.shoes((0.05, 0.05, 0.06), (0.05, 0.05, 0.05), 0.02, lace=(0.08, 0.08, 0.08)) + W.cap_peak((0.09, 0.11, 0.20), (0.04, 0.04, 0.05), badge=(0.85, 0.72, 0.30), tall=1.0) + G.hand(skin) + W.whistle_radar(1)


def _cantoniere():
    """The road works: begun in spring, which year is not known."""
    skin = (0.76, 0.52, 0.40)
    b = G.torso(1.08, 0.55)
    h, _ = F.head(skin, jaw=1.2, nose=1.25, cheeks=1.1, stubble=0.5, old=0.7, eye=(0.22, 0.14, 0.08), lid=0.5, smile=0.5, ears=1.1)
    j = W.top(b, (0.98, 0.38, 0.05), W.HIVIS, 0.014, 0.86, seed=12, deep=0.006, name="jacket")
    return h + F.hair_short((0.25, 0.20, 0.17), 0.008, 0.18, 0.0) + [F.brows((0.22, 0.17, 0.14), 1.5), F.moustache((0.25, 0.19, 0.16), 1.2, 0.8)] + j + W.collar((0.90, 0.34, 0.05), W.HIVIS, 0.036, 0.022, (0.074, 0.072)) + W.band(j[0].field, 1.06, 0.024, (0.82, 0.84, 0.86), x=0.24) + W.band(j[0].field, 1.19, 0.024, (0.82, 0.84, 0.86), x=0.185) \
        + W.strip(j[0].field, (0.12, 0.12, 0.13), W.METAL, -0.005, 0.005, 0.87, 1.42, name="zip") + W.trousers(b, (0.98, 0.38, 0.05), W.HIVIS, 1.3, belt=None) + W.shoes((0.35, 0.24, 0.14), (0.09, 0.08, 0.07), 0.05, big=1.12, lace=(0.2, 0.15, 0.1)) + W.helmet_work((0.96, 0.80, 0.12)) + G.hand(skin, (0.70, 0.58, 0.38))


def _giulia():
    """Studies in Lugano, pays Zurich's rent."""
    skin = (0.89, 0.69, 0.57)
    b = G.torso(0.88, 0, 1.0, 0.90)
    h, _ = F.head(skin, jaw=0.84, chin=0.85, nose=0.78, lips=1.2, brow=0.55, cheeks=1.05, lip_color=(0.78, 0.38, 0.38), eye=(0.24, 0.38, 0.26), lid=0.12, smile=0.9, neck=0.80, blush=0.55)
    k = W.top(b, (0.93, 0.80, 0.52), W.KNIT, 0.011, 0.86, loose=0.014, seed=14, cuff=(0.88, 0.74, 0.46), deep=0.006)
    return h + F.hair_long((0.42, 0.22, 0.10), 0.20) + [F.brows((0.33, 0.18, 0.09), 0.7, 1.3)] + k + W.scarf((0.20, 0.42, 0.44), W.KNIT, 0.36, over=k[0].field) + W.trousers(b, (0.30, 0.42, 0.58), W.DENIM, 0.84, 0.11, stack=0.4, belt=None) \
        + W.shoes((0.75, 0.22, 0.20), WHITE, 0.03, big=0.94) + W.backpack((0.22, 0.30, 0.28), (0.45, 0.28, 0.16), k[0].field, 0.80) + G.hand(skin)


def _contessa():
    """Ascona. Has not carried anything since 1987."""
    skin = (0.87, 0.67, 0.55)
    b = G.torso(0.86, 0, 1.05, 0.90)
    h, _ = F.head(skin, jaw=0.86, chin=0.9, nose=0.95, hook=0.3, lips=1.25, brow=0.6, cheeks=1.25, lip_color=(0.80, 0.08, 0.14), eye=(0.20, 0.30, 0.34), lid=0.55, smile=0.2, neck=0.80, old=0.35, long=1.1)
    d = W.top(b, (0.13, 0.45, 0.50), W.SILK, 0.006, 0.98, sleeves=0.30, loose=0.004, seed=15, deep=0.002, neck=1.425, tris=3400)
    return h + F.hair_bun((0.80, 0.66, 0.42)) + [F.brows((0.45, 0.33, 0.20), 0.6, 1.9)] + F.glasses((0.10, 0.08, 0.08), (0.10, 0.06, 0.05), 1.35, True) + d + W.skirt((0.13, 0.45, 0.50), W.SILK, 0.74, 0.20, 1.03, 11, 0.022, 0.90, start=(0.138, 0.100)) \
        + W.scarf((0.95, 0.55, 0.45), W.SILK, 0.50, True, over=d[0].field) + _bare(skin, True, 0.3, 0.85) + W.shoes((0.85, 0.66, 0.35), (0.25, 0.16, 0.08), -0.026, lace=None, sneaker=False, big=0.90) + W.hat_sun((0.95, 0.90, 0.78), (0.10, 0.10, 0.12), 0.29) + G.hand(skin) + W.handbag((0.90, 0.60, 0.20))


def _ornella():
    """Runs the grotto. The kitchen closes when she says so."""
    skin = (0.86, 0.63, 0.51)
    b = G.torso(1.0, 0.35, 1.1)
    h, _ = F.head(skin, jaw=0.98, nose=1.0, cheeks=1.25, lips=1.1, brow=0.7, lip_color=(0.70, 0.28, 0.27), eye=(0.26, 0.16, 0.08), lid=0.25, smile=0.8, neck=0.90, blush=0.9, old=0.35, double=0.4)
    bl = W.top(b, (0.94, 0.92, 0.86), W.PLAIN, 0.008, 0.97, sleeves=0.72, seed=16, deep=0.005, neck=1.44)
    return h + F.hair_bun((0.36, 0.20, 0.13)) + [F.brows((0.30, 0.17, 0.10), 0.9, 1.1)] + bl + W.skirt((0.55, 0.12, 0.12), W.WOOL, 0.52, 0.12, 1.03, 12, 0.014, 1.05, start=(0.150, 0.118), at_y=0.006) \
        + W.skirt((0.93, 0.93, 0.90), W.PLAIN, 0.44, 0.115, 1.035, 6, 0.008, 1.07, "apron", True, start=(0.158, 0.130), at_y=0.010) + W.band(bl[0].field, 1.03, 0.016, (0.93, 0.93, 0.90), W.PLAIN, 0.010, 0.2) + _bare(skin, False, 0.7) + _stockings((0.60, 0.44, 0.36)) \
        + W.shoes((0.16, 0.12, 0.10), (0.10, 0.08, 0.07), -0.022, lace=None, sneaker=False) + G.hand(skin)


def _nello():
    """Fifty-eight, 12,000 francs of bicycle, somewhere on the Monte Ceneri."""
    skin = (0.82, 0.58, 0.45)
    b = G.torso(0.97, 0.50, slim=0.95)
    h, _ = F.head(skin, jaw=0.98, nose=1.2, hook=0.5, cheeks=1.0, old=0.8, eye=(0.28, 0.34, 0.30), lid=0.3, smile=0.4, stubble=0.15)
    t = W.top(b, (0.88, 0.10, 0.12), W.LYCRA, 0.0035, 0.93, sleeves=0.40, loose=0.0, deep=0.0012, seed=17)
    return h + F.hair_short((0.60, 0.58, 0.55), 0.006, 0.19, 0.0) + [F.brows((0.50, 0.47, 0.44), 1.2)] + F.glasses((0.9, 0.9, 0.2), (0.10, 0.25, 0.30), 1.25) + t + W.band(t[0].field, 1.19, 0.045, (0.95, 0.95, 0.94), W.LYCRA, 0.0055, 0.165) + W.band(t[0].field, 1.06, 0.075, (0.08, 0.16, 0.45), W.LYCRA, 0.0055, 0.20) + W.trousers(b, (0.06, 0.06, 0.07), W.LYCRA, 0.92, 0.50, stack=0, belt=None) \
        + _bare(skin, True, 0.3) + W.shoes((0.94, 0.94, 0.95), (0.08, 0.08, 0.09), lace=None, sneaker=False) + W.helmet_bike((0.95, 0.95, 0.95), (0.88, 0.10, 0.12)) + G.hand(skin, (0.07, 0.07, 0.08))


def _front_only(parts, x=0.125):
    """Of a shirt under a jacket that hardly lets it room: what the opening shows."""
    a = parts[0]
    a.f = a.f[((a.p[a.f, 1] > 0.0) & (np.abs(a.p[a.f, 0]) < x) | (a.p[a.f, 2] > 1.43)).all(1)]
    return parts


def _guidatore():
    """The player."""
    skin = (0.86, 0.65, 0.53)
    b = G.torso(0.99, 0.0)
    h, _ = F.head(skin, jaw=1.0, nose=1.0, stubble=0.25, eye=(0.26, 0.20, 0.12), lid=0.3, smile=0.5)
    k = W.top(b, (0.88, 0.89, 0.90), W.PLAIN, 0.006, 0.92, sleeves=0, seed=18, tris=2200)
    _front_only(k)
    j = W.jacket(b, (0.14, 0.24, 0.36), W.PLAIN, 0.87, thick=0.015, lapel=False, v_at=1.0, open_w=0.035, loose=0.010, seed=19)
    return h + F.hair_short((0.24, 0.15, 0.10), 0.016, 0.182, 0.020) + [F.brows((0.20, 0.12, 0.08))] + k + j + W.hood((0.13, 0.22, 0.33), W.PLAIN) + W.trousers(b, (0.20, 0.25, 0.34), W.DENIM, 0.98) + W.shoes((0.80, 0.16, 0.12), WHITE, 0.01) + G.hand(skin)
