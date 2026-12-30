"""Draws the logo of Ticino Drive: the direction sign, the square mark and the boot picture.

    python godot/game/tools/make_logo.py [<out folder>]      (needs fonttools, brotli; the PNGs need playwright's chromium)

Made from scratch in the manner of the MagliasinaNG sign: the blue of Swiss main-road signs, a white line inside the
edge, an orange plate. The letters are Archivo (OFL), turned into outlines. Nothing of BeamNG is in here.
"""
import sys
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

HERE = Path(__file__).resolve().parents[1] / "ui"
CHROMIUM = "/opt/pw-browsers/chromium"       # of the cloud container
BLUE, EDGE, ORANGE, WHITE = "#00549b", "#1c1d1a", "#c2410c", "#ffffff"


class Letters:
    def __init__(self, wght, wdth):
        f = TTFont(HERE / "fonts" / "archivo.woff2")
        self.font = instantiateVariableFont(f, {"wght": wght, "wdth": wdth})
        self.set, self.cmap = self.font.getGlyphSet(), self.font.getBestCmap()
        self.em, self.cap = f["head"].unitsPerEm, f["OS/2"].sCapHeight

    def path(self, text, x, base, cap_px, track=0.0, fill=WHITE):
        """SVG path of `text` from x on the baseline, capitals `cap_px` high; returns it and its right end."""
        k = cap_px / self.cap
        pen = SVGPathPen(self.set, ntos=lambda v: f"{v:.2f}".rstrip("0").rstrip("."))
        for ch in text:
            g = self.set[self.cmap[ord(ch)]]
            g.draw(TransformPen(pen, (k, 0, 0, -k, x, base)))
            x += (g.width + track * self.em) * k
        return f'<path fill="{fill}" d="{pen.getCommands()}"/>', x - track * self.em * k

    def width(self, text, cap_px, track=0.0):
        return self.path(text, 0, 0, cap_px, track)[1]


def svg(w, h, body):
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">{body}</svg>\n'


def arrow(x0, y0, x1, y1, tip, r, **kw):
    """A direction sign that points right."""
    ym = (y0 + y1) / 2
    a = " ".join(f'{k.replace("_", "-")}="{v}"' for k, v in kw.items())
    return (f'<path stroke-linejoin="round" {a} d="M{x0 + r} {y0}H{x1 - tip}L{x1} {ym}L{x1 - tip} {y1}H{x0 + r}'
            f'Q{x0} {y1} {x0} {y1 - r}V{y0 + r}Q{x0} {y0} {x0 + r} {y0}Z"/>')


def sign():
    f, h, cap, base = Letters(800, 104), 300, 104, 202
    name, x = f.path("Ticino", 62, base, cap)
    pad = 26
    x0 = x + 26
    tag, x = f.path("Drive", x0 + pad, base, cap)
    x1 = x + pad
    w = round(x1 + 178)
    body = (arrow(6, 6, w - 8, h - 6, 132, 12, fill=EDGE)
            + arrow(13, 13, w - 18, h - 13, 128, 8, fill=BLUE)
            + arrow(25, 25, w - 34, h - 25, 122, 4, fill="none", stroke=WHITE, stroke_width=8)
            + f'<rect x="{x0:.1f}" y="{base - cap - 38}" width="{x1 - x0:.1f}" height="{cap + 76}" rx="12" fill="{ORANGE}"/>'
            + name + tag)
    return svg(w, h, body)


def mark():
    """A T whose stem is a road that comes towards you, with the plate of the sign below."""
    f = Letters(800, 112)
    s = 512
    cap = 62
    tw = f.width("DRIVE", cap, 0.03)
    tag = f.path("DRIVE", (s - tw) / 2, 431, cap, 0.03)[0]
    dash = "".join(f'<path fill="{BLUE}" d="M{256 - a} {y0}H{256 + a}L{256 + b} {y1}H{256 - b}Z"/>'
                   for a, b, y0, y1 in ((3.5, 4.5, 178, 206), (5.5, 7, 226, 262), (8, 10, 288, 334)))
    body = (f'<rect x="8" y="8" width="496" height="496" rx="62" fill="{EDGE}"/>'
            f'<rect x="18" y="18" width="476" height="476" rx="53" fill="{BLUE}"/>'
            f'<rect x="38" y="38" width="436" height="436" rx="36" fill="none" stroke="{WHITE}" stroke-width="12"/>'
            f'<path fill="{WHITE}" d="M116 84H396V150H286L330 352H182L226 150H116Z"/>' + dash
            + f'<rect x="84" y="346" width="344" height="108" rx="14" fill="{ORANGE}"/>' + tag)
    return svg(s, s, body)


def boot(sign_svg):
    """The first picture, before anything of the game runs: the sign on the dark ground of the loading screen."""
    w = int(sign_svg.split('width="')[1].split('"')[0])
    k = 760 / w
    inner = sign_svg.split(">", 1)[1].rsplit("</svg>", 1)[0]
    return svg(1920, 1080, f'<rect width="1920" height="1080" fill="#101a22"/>'
               f'<g transform="translate({960 - 380} {540 - 150 * k}) scale({k})">{inner}</g>')


def png(jobs):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROMIUM if Path(CHROMIUM).exists() else None)
        for text, w, h, out in jobs:
            page = b.new_page(viewport={"width": w, "height": h})
            page.set_content(f"<style>*{{margin:0}}svg{{width:{w}px;height:{h}px;display:block}}</style>{text}")
            page.screenshot(path=str(out), omit_background=True)
        b.close()


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "brand"
    out.mkdir(parents=True, exist_ok=True)
    s, m = sign(), mark()
    (out / "logo_sign.svg").write_text(s)
    (out / "logo_mark.svg").write_text(m)
    w, h = (int(s.split(f'{a}="')[1].split('"')[0]) for a in ("width", "height"))
    png([(m, 512, 512, out / "icon_512.png"), (s, w, h, out / "logo_sign.png"), (m, 256, 256, out / "icon.png"), (boot(s), 1920, 1080, out / "boot.png")])
    from PIL import Image
    big = Image.open(out / "icon_512.png")
    big.save(out / "icon.ico", sizes=[(k, k) for k in (16, 24, 32, 48, 64, 128, 256)])
    (out / "icon_512.png").unlink()
