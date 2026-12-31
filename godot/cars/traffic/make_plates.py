"""The signs on the number plates of the traffic: 0-9, A-Z, the arms of Switzerland and Ticino, a dot, nothing; 8 by 5 cells.

    python godot/cars/traffic/make_plates.py            -> godot/game/traffic/plates.png

Letters: Archivo (OFL), the font of the game's menu (needs fonttools and brotli). The arms are drawn here. The numbers are made up in the shader.
"""
import io
import os

from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from PIL import Image, ImageDraw, ImageFont

W, H, BIG = 48, 96, 4
GAME = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "game")
WHITE, INK, RED, BLUE = (250, 250, 248), (14, 14, 16), (200, 16, 30), (10, 70, 165)

f = TTFont(os.path.join(GAME, "ui", "fonts", "archivo.woff2"))
if "fvar" in f:
    f = instantiateVariableFont(f, {a.axisTag: min(a.maxValue, 600) if a.axisTag == "wght" else max(a.minValue, 80) if a.axisTag == "wdth" else a.defaultValue for a in f["fvar"].axes})
f.flavor = None
raw = io.BytesIO()
f.save(raw)
font = ImageFont.truetype(io.BytesIO(raw.getvalue()), 118 * BIG)
sheet = Image.new("RGB", (8 * W, 5 * H), WHITE)
for i, c in enumerate("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ+|. "):
    w, h = W * BIG, H * BIG
    cell = Image.new("RGB", (w, h), WHITE)
    d = ImageDraw.Draw(cell)
    if c in "+|":
        x0, x1, y0, y1 = w * .06, w * .94, h * .16, h * .84
        shield = Image.new("L", (w, h), 0)
        s = ImageDraw.Draw(shield)
        s.rectangle((x0, y0, x1, h * .55), fill=255)
        s.pieslice((x0, h * .55 - (y1 - h * .55), x1, y1), 0, 180, fill=255)
        arms = Image.new("RGB", (w, h), RED)
        a = ImageDraw.Draw(arms)
        if c == "+":
            m, t, k = h * .48, w * .10, w * .29
            a.rectangle((w / 2 - t, m - k, w / 2 + t, m + k), fill=WHITE)
            a.rectangle((w / 2 - k, m - t, w / 2 + k, m + t), fill=WHITE)
        else:
            a.rectangle((w / 2, 0, w, h), fill=BLUE)             # red and blue, side by side
        cell.paste(arms, mask=shield)
    elif c == ".":
        d.ellipse((w * .36, h * .43, w * .64, h * .57), fill=INK)
    elif c != " ":
        b = d.textbbox((0, 0), c, font=font)
        glyph = Image.new("L", (b[2] - b[0], b[3] - b[1]), 0)
        ImageDraw.Draw(glyph).text((-b[0], -b[1]), c, font=font, fill=255)
        tall = int(h * .84)
        wide = min(int(glyph.width * tall / glyph.height), int(w * .86))
        glyph = glyph.resize((wide, tall), Image.LANCZOS)
        cell.paste(Image.new("RGB", glyph.size, INK), ((w - wide) // 2, (h - tall) // 2), glyph)
    sheet.paste(cell.resize((W, H), Image.LANCZOS), (i % 8 * W, i // 8 * H))
sheet.save(os.path.join(GAME, "traffic", "plates.png"))
