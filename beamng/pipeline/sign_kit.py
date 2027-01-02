"""The board of an invented chain (marchi.py) as one picture of any size, for the atlases of the buildings made by hand and of the
petrol stations: sign("coop", 330, 110, cut=True) gives the letters alone on nothing, sign("coop", 200, 600) a flag."""
import hashlib
import marchi
import shopfronts as sf

DARK = 380          # sum of the colour: a board under it is dark enough for its colour to be the ink of letters cut out


# board, letters, accent of the chains without a row of their own (marchi.CHAINS), by the hash of the name
CHAIN_LOOKS = (((58, 52, 70), (244, 236, 222), (206, 176, 140)), ((224, 216, 200), (62, 54, 60), (150, 104, 84)),
               ((70, 96, 100), (248, 246, 238), (236, 204, 150)), ((108, 76, 84), (250, 238, 228), (232, 184, 160)),
               ((88, 100, 78), (246, 244, 226), (218, 204, 140)), ((206, 214, 222), (50, 62, 84), (110, 126, 160)))
CHAIN_MARK = {"clothes": "button", "furniture": "house", "bank": "coins", "beauty": "drop", "optician": "glasses", "cafe": "cup", "car": "wheel",
              "restaurant": "cup", "fast_food": "bun", "office": "umbrella", "tyres": "wheel", "cinema": "moon", "charging": "bolt",
              "supermarket": "basket", "convenience": "basket", "mall": "crate", "electronics": "plug", "sports": "mountain"}


def look(key):
    """(name, second line, board, letters, accent, lettering, mark) of a shop chain ("coop"), a petrol station ("ene") or another
    chain by its kind of shop ("clothes:gucci": the name marchi.chain_name gives it everywhere on the map)."""
    if key in marchi.INVENTED:
        return marchi.INVENTED[key]
    if ":" in key:
        kind, chain = key.split(":")
        title = marchi.chain_name(chain, kind)
        if title is None:
            raise KeyError(key)
        n = int.from_bytes(hashlib.md5(title.encode()).digest()[:4], "little")
        return title, "", *CHAIN_LOOKS[n % len(CHAIN_LOOKS)], "serif" if kind in ("clothes", "bank") else "sans", CHAIN_MARK[kind]
    name, bg, fg, ac, mk = marchi.FUEL[key]
    return name, "", bg, fg, ac, "sans", mk


def name(key):
    return look(key)[0]


def ink(key):
    """The colour of the letters cut out of a light wall."""
    _, _, bg, fg, _, _, _ = look(key)
    return bg if sum(bg) < sum(fg) else fg


def _lines(text, n):
    """The words of text on at most n lines, the longest line as short as possible."""
    w = text.split()
    if n < 2 or len(w) < 2:
        return [text]
    return min(([" ".join(w[:k]), " ".join(w[k:])] for k in range(1, len(w))), key=lambda p: max(map(len, p)))


ROWS = "large"                          # a name on one or two lines, as its letters get larger; "before": the drawings up to 2027-01-01


def _tall(rows, second, w, h):
    """About how high the letters of the name get in a box w x h; one line wins where two gain little"""
    names = rows[:-1] if second else rows
    high = h / (len(names) + 0.55 * second) * 0.84
    return min(high, w / (0.68 * max(map(len, names)))) * (1 if len(names) == 1 else 0.95)


def draw(sk, box, key, bg, fg, ac, text=None, second=None, mark=True):
    """Mark and name in the box of a Sketch: side by side in a wide box, one over the other in a high one."""
    title, sec, _, _, _, style, mk = look(key)
    text = title if text is None else text
    sec = sec if second is None else second
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    if h > 0.62 * w:
        top = y0
        if mark:
            s = min(w * 0.72, h * 0.5)
            sf.icon(sk, mk, (x0 + (w - s) / 2, y0, x0 + (w + s) / 2, y0 + s), ac, bg)
            top = y0 + s + h * 0.05
        rows = _lines(text, 2) + ([sec] if sec else [])
        rh = min((y1 - top) / len(rows), w * 0.34)
        top += (y1 - top - rh * len(rows)) / 2
        n = max(map(len, rows))
        for k, r in enumerate(rows):
            q = w * (1 - len(r) / n) * 0.4                       # letters of one size on both lines
            sk.text(r, (x0 + q, top + rh * (k + 0.1), x1 - q, top + rh * (k + 0.9)), style, fg)
        return
    left = x0
    if mark:
        s = min(h, w * 0.3)
        sf.icon(sk, mk, (x0, y0 + (h - s) / 2, x0 + s, y0 + (h + s) / 2), ac, bg)
        left = x0 + s + h * 0.18
    rows = _lines(text, 2 if (x1 - left) < 3.2 * h and len(text) > 9 else 1) + ([sec] if sec else [])
    if ROWS == "large":
        rows = max((_lines(text, n) + ([sec] if sec else []) for n in (1, 2)), key=lambda r: _tall(r, bool(sec), x1 - left, h))
    part = [1.0] * len(rows)
    if sec:
        part[-1] = 0.55
    y, tot = y0, sum(part)
    for r, p in zip(rows, part):
        rh = h * p / tot
        sk.text(r, (left, y + rh * 0.08, x1, y + rh * 0.92), style, fg, align="l" if mark else "c")
        y += rh


def sign(key, w, h, cut=False, light=False, vertical=False, text=None, second=None, mark=True, frame=False, colour=None):
    """The board, w x h px, RGBA. cut: the letters alone, in the board's colour (light: in the letters' colour, for a dark wall);
    vertical: the lettering runs upwards; text: other words in the chain's look; frame: a line round it; colour: the ink of letters cut out."""
    if vertical:
        return sign(key, h, w, cut, light, False, text, second, mark, frame, colour).rotate(90, expand=True)
    _, _, bg, fg, ac, _, _ = look(key)
    if cut:
        c = colour or ((fg if sum(fg) > sum(bg) else bg) if light else ink(key))
        light = light and not colour
        ground, fg, ac = (*c, 0), (*c, 255), ((*(ac if light else c), 255))
    else:
        ground, fg, ac = (*bg, 255), (*sf.board_ink(bg, fg, ac), 255), (*ac, 255)
    sk = sf.Sketch(w, h, ground, "RGBA")
    if frame:
        t = max(3, h * 0.03)
        sk.rect(t, t, w - 1 - t, h - 1 - t, outline=ac, width=t)
    p = (0.02 if cut else 0.14) * min(w, h)
    draw(sk, (p, p, w - p, h - p), key, ground, fg, ac, text, second, mark)
    return sk.done()


def put(im, box, key, **kw):
    """The board drawn into a box of another picture."""
    x0, y0, x1, y1 = (int(round(v)) for v in box)
    s = sign(key, x1 - x0, y1 - y0, **kw)
    im.paste(s, (x0, y0), s) if im.mode != "RGBA" else im.alpha_composite(s, (x0, y0))
    return im


def logo(key, n, board=True, colour=None):
    """The mark alone, n x n px, on its board or on nothing."""
    _, _, bg, _, ac, _, mk = look(key)
    c = (*bg, 255) if board else (*(colour or ink(key)), 0)
    sk = sf.Sketch(n, n, c, "RGBA")
    p = n * (0.16 if board else 0.03)
    sf.icon(sk, mk, (p, p, n - p, n - p), (*(ac if board else colour or ink(key)), 255), c)
    return sk.done()
