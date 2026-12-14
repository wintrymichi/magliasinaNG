"""Edit of the Instagram reel "Sunset Drive" (9:16, 1080 x 1920, 30 fps): every frame composed with PIL and
piped to ffmpeg, then the voice and the music mixed in.

Inputs (folder SRC): <shot>.mp4 portrait clips (1080 x 1920, 30 fps) from the PC, the comparison stills
<shot>.jpg (game, 16:9) and the real photos photo_<name>.jpg; voce.mp3; brano.mp3.
    python edit_reel.py SRC OUT.mp4 [--draft]
"""
import json, math, os, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageEnhance

W, H, FPS = 1080, 1920, 30
BEAT = 0.6
SONG0 = 76.85                    # song time at reel 0 (breakdown, 8 bars before the drop at 96.05)
LENGTH = 43.2
ORANGE = (255, 150, 60)
FONT = "/usr/share/fonts/opentype/inter/"


def font(w, size):
    return ImageFont.truetype(FONT + {"b": "Inter-Bold.otf", "x": "Inter-ExtraBold.otf", "s": "Inter-SemiBold.otf",
                                      "l": "Inter-Light.otf", "m": "Inter-Medium.otf"}[w], size)


def ease(u):
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)


class Clip:
    """A portrait clip decoded once to a uint8 array (frames x H x W x 3), at reduced count if long."""
    cache = {}

    def __init__(self, path):
        self.path = path
        if path not in Clip.cache:
            if not os.path.exists(path):
                Clip.cache[path] = None
            else:
                raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "rawvideo", "-pix_fmt", "rgb24",
                                      "-"], capture_output=True, check=True).stdout
                Clip.cache[path] = np.frombuffer(raw, np.uint8).reshape(-1, H, W, 3)
        self.f = Clip.cache[path]

    def at(self, t):
        if self.f is None:
            return placeholder(os.path.basename(self.path), t)
        i = int(round(t * FPS))
        i = max(0, min(len(self.f) - 1, i))
        return Image.fromarray(self.f[i])


def placeholder(name, t):
    im = Image.new("RGB", (W, H), (40, 44, 60))
    d = ImageDraw.Draw(im)
    d.text((80, 900), "%s\n%.2f" % (name, t), font=font("b", 60), fill=(200, 200, 200))
    return im


def stillimg(path, size=(1600, 900), box=None):
    if os.path.exists(path):
        im = Image.open(path).convert("RGB")
    else:
        im = Image.new("RGB", (1600, 900), (70, 70, 80))
        ImageDraw.Draw(im).text((40, 40), os.path.basename(path), font=font("b", 50), fill="white")
    # crop to the card's aspect around box (fractions x0, y0, x1, y1 of the image; default all of it)
    w, h = im.size
    bx = box or (0, 0, 1, 1)
    x0, y0, x1, y1 = bx[0] * w, bx[1] * h, bx[2] * w, bx[3] * h
    a = size[0] / size[1]
    if (x1 - x0) / (y1 - y0) > a:
        nh = (x1 - x0) / a; cy = (y0 + y1) / 2; y0, y1 = cy - nh / 2, cy + nh / 2
    else:
        nw = (y1 - y0) * a; cx = (x0 + x1) / 2; x0, x1 = cx - nw / 2, cx + nw / 2
    dx = -min(0, x0) - max(0, x1 - w); dy = -min(0, y0) - max(0, y1 - h)
    im = im.crop((int(x0 + dx), int(y0 + dy), int(x1 + dx), int(y1 + dy)))
    return im.resize(size, Image.LANCZOS)


# card aspect and crop boxes (photo, game) per comparison; None = centre
CARDS = {"c01_magliaso": (16 / 9, None, None), "c02_pura_muro": (16 / 9, None, None),
         "c03_agno_case": (16 / 9, None, None), "c05_drone_caslano": (16 / 9, None, None),
         "c04_lema": (2.4, (0.10, 0.0, 0.70, 1.0), (0.14, 0.05, 0.86, 0.75))}


# ------------------------------------------------------------------ text helpers
def shadow_text(im, xy, text, f, fill=(255, 255, 255), anchor="mm", spacing=0, shadow=6, alpha=1.0):
    if alpha <= 0:
        return
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    if spacing:
        # letter spacing: draw char by char around the anchor centre
        widths = [d.textlength(c, font=f) + spacing for c in text]
        total = sum(widths) - spacing
        x = xy[0] - total / 2
        for c, w in zip(text, widths):
            d.text((x, xy[1]), c, font=f, fill=fill + (int(255 * alpha),), anchor="lm")
            x += w
    else:
        d.text(xy, text, font=f, fill=fill + (int(255 * alpha),), anchor=anchor)
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    sh.putalpha(layer.getchannel("A").filter(ImageFilter.GaussianBlur(shadow)).point(lambda v: int(v * 0.75)))
    im.paste(Image.new("RGB", im.size, (0, 0, 0)), (0, 0), sh.getchannel("A"))
    im.paste(layer, (0, 0), layer)


def label(im, y, text, alpha=1.0):
    """A small pill label (FOTO REALE / IN GIOCO)."""
    if alpha <= 0:
        return
    f = font("b", 34)
    d = ImageDraw.Draw(im, "RGBA")
    w = d.textlength(text, font=f) + 44
    x0 = (W - w) / 2
    d.rounded_rectangle((x0, y - 30, x0 + w, y + 30), 30, fill=(0, 0, 0, int(150 * alpha)))
    d.text((W / 2, y), text, font=f, fill=(255, 255, 255, int(255 * alpha)), anchor="mm")


# ------------------------------------------------------------------ subtitles
VOICE = [  # (reel start, file start, file end, words with relative times)
    (0.30, 0.00, 2.52, [("Questa", 0.00), ("strada...", 0.42), ("esiste", 1.44), ("davvero.", 1.90)]),
    (2.90, 3.31, 6.32, [("Ma", 3.31), ("quello", 3.50), ("che", 3.86), ("vedi...", 4.05), ("è", 5.21), ("un", 5.38),
                        ("videogioco.", 5.55)]),
    (21.70, 6.86, 11.72, [("Cinquantotto", 6.86), ("chilometri", 7.62), ("quadrati", 8.15), ("di", 8.62),
                          ("Malcantone...", 8.75), ("rifatti", 9.95), ("dai", 10.38), ("dati", 10.58),
                          ("di", 10.88), ("swisstopo.", 11.00)]),
    (28.90, 12.26, 15.83, [("Strade.", 12.26), ("Case.", 13.28), ("Ponti.", 14.04), ("Tutto", 14.83), ("da", 15.13),
                           ("GUIDARE.", 15.30)]),
    (38.60, 16.22, 18.40, [("È", 16.22), ("gratis.", 16.40), ("Il", 17.32), ("link", 17.48), ("è", 17.78),
                           ("in", 17.90), ("bio.", 18.05)]),
]
GROUPS = [2, 2, 3, 3, 3]          # words per subtitle line... per voice line (max)


def sub_lines():
    """(t0, t1, [(word, t_word)]) lines in reel time."""
    out = []
    for (r0, f0, f1, words), g in zip(VOICE, GROUPS):
        sh = r0 - f0
        ws = [(w, t + sh) for w, t in words]
        # break at punctuation first, then at most g words
        cur = []
        for i, (w, t) in enumerate(ws):
            cur.append((w, t))
            if w.endswith((".", "...")) or len(cur) >= g:
                out.append(cur); cur = []
        if cur:
            out.append(cur)
    lines = []
    for k, ln in enumerate(out):
        t0 = ln[0][1]
        nxt = out[k + 1][0][1] if k + 1 < len(out) else 1e9
        t1 = min(nxt, ln[-1][1] + 1.0)
        lines.append((t0, t1, ln))
    return lines


SUBS = sub_lines()


def draw_subs(im, t, y=1390):
    for t0, t1, ln in SUBS:
        if t0 - 0.05 <= t < t1:
            f = font("x", 64)
            d = ImageDraw.Draw(im)
            words = [w for w, _ in ln]
            gap = d.textlength(" ", font=f)
            ws = [d.textlength(w, font=f) for w in words]
            total = sum(ws) + gap * (len(ws) - 1)
            if total > W - 120:      # too wide: smaller font
                f = font("x", int(64 * (W - 120) / total)); ws = [d.textlength(w, font=f) for w in words]
                gap = d.textlength(" ", font=f); total = sum(ws) + gap * (len(ws) - 1)
            x = (W - total) / 2
            pop = ease((t - t0) / 0.12)
            layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
            dl = ImageDraw.Draw(layer)
            for (w, tw), wd in zip(ln, ws):
                col = ORANGE if t >= tw - 0.03 and (t < tw + 0.6 or w == ln[-1][0]) else (255, 255, 255)
                if t < tw - 0.03:
                    col = (255, 255, 255)
                dl.text((x, y + (1 - pop) * 18), w, font=f, fill=col + (int(255 * pop),), anchor="lm",
                        stroke_width=5, stroke_fill=(0, 0, 0, int(220 * pop)))
                x += wd + gap
            im.paste(layer, (0, 0), layer)


# ------------------------------------------------------------------ the timeline
class Reel:
    def __init__(self, src):
        self.src = src
        self.cl = lambda n: Clip(os.path.join(src, n + ".mp4"))
        self.card = {}
        for n, (a, bp, bg) in CARDS.items():
            size = (1600, int(1600 / a))
            self.card[n] = (stillimg(os.path.join(src, "photo_" + n + ".jpg"), size, bp),
                            stillimg(os.path.join(src, n + ".jpg"), size, bg))
        self.bgcache = {}

    def blurred(self, key, img):
        if key not in self.bgcache:
            # the card's background: the image enlarged to cover 9:16, blurred at quarter size, darkened
            sm = img.resize((img.width // 4, img.height // 4))
            sc = (H / 4) / sm.height
            sm = sm.resize((int(sm.width * sc), int(sm.height * sc)))
            x0 = (sm.width - W // 4) // 2
            sm = sm.crop((x0, 0, x0 + W // 4, H // 4)).filter(ImageFilter.GaussianBlur(10))
            sm = ImageEnhance.Brightness(sm).enhance(0.45)
            self.bgcache[key] = sm.resize((W, H), Image.BILINEAR)
        return self.bgcache[key]

    def card_frame(self, name, t, t0, wipe_at, wipe_len=0.5, zoom=(1.0, 1.05), dur=4.8, labels=True, place=""):
        """The 16:9 card: real photo, then the game wiping over it from left to right."""
        photo, game = self.card[name]
        u = (t - t0) / dur
        z = zoom[0] + (zoom[1] - zoom[0]) * u
        cw = 1000
        ch = int(cw * photo.height / photo.width)
        k = ease((t - wipe_at) / wipe_len)
        bg = Image.blend(self.blurred(name + "p", photo), self.blurred(name + "g", game), k)
        im = bg.copy()

        def view(img):
            w, h = img.size
            cw2, ch2 = int(w / z), int(h / z)
            v = img.crop(((w - cw2) // 2, (h - ch2) // 2, (w - cw2) // 2 + cw2, (h - ch2) // 2 + ch2))
            return v.resize((cw, ch), Image.LANCZOS)
        p, g = view(photo), view(game)
        xs = int(cw * k)
        comp = p.copy()
        if xs > 0:
            comp.paste(g.crop((0, 0, xs, ch)), (0, 0))
        y0 = 921 - ch // 2
        mask = Image.new("L", (cw, ch), 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, cw - 1, ch - 1), 28, fill=255)
        im.paste(comp, ((W - cw) // 2, y0), mask)
        if 0 < k < 1:   # the wipe's bright edge
            d = ImageDraw.Draw(im, "RGBA")
            x = (W - cw) // 2 + xs
            d.rectangle((x - 3, y0, x + 3, y0 + ch), fill=(255, 220, 170, 230))
        if labels:
            a = 1 - abs(k - 0.5) * 2 if 0 < k < 1 else 1
            label(im, y0 - 60, "FOTO REALE" if k < 0.5 else "IN GIOCO · BEAMNG.DRIVE", alpha=max(0.0, 1 - min(1, 4 * (1 - abs(2 * k - 1))) * 0) if True else a)
            if place:
                shadow_text(im, (W / 2, y0 + ch + 56), place, font("m", 36), shadow=4)
        return im

    def full(self, name, t, t0, speed=1.0, skip=0.5):
        return self.cl(name).at(skip + (t - t0) * speed).copy()

    def frame(self, t):
        # ---- 0.0-4.8 card Magliaso, wipe on the 5th beat; 4.8-5.6 the card grows into the world
        if t < 4.8:
            im = self.card_frame("c01_magliaso", t, 0.0, wipe_at=2.75, wipe_len=0.55, place="Magliaso · Ticino")
        elif t < 5.6:
            u = ease((t - 4.8) / 0.8)
            a = self.card_frame("c01_magliaso", 4.79, 0.0, wipe_at=2.75, labels=False)
            # zoom the card around its centre until it covers the frame, crossfading into the moving shot
            s = 1 + u * 2.6
            cx, cy = W / 2, 640 + 281
            a = a.resize((int(W * s), int(H * s)), Image.BILINEAR)
            x0, y0 = int(cx * s - W / 2), int(cy * s - H / 2)
            a = a.crop((x0, y0, x0 + W, y0 + H))
            b = self.full("b01_magliaso_sale", t, 4.8)
            im = Image.blend(a, b, ease((u - 0.35) / 0.65))
        elif t < 9.6:
            im = self.full("b01_magliaso_sale", t, 4.8)
            if t >= 7.2:
                a = ease((t - 7.2) / 0.4) * (1 - ease((t - 9.2) / 0.35))
                shadow_text(im, (W / 2, 760), "MAGLIASINA", font("x", 118), spacing=10, alpha=a)
                shadow_text(im, (W / 2, 885), "N G", font("l", 92), fill=ORANGE, spacing=16, alpha=a)
                shadow_text(im, (W / 2, 990), "la tua strada, in BeamNG.drive", font("m", 38), alpha=a)
        # ---- 9.6-14.4 the landscape card (Monte Lema)
        elif t < 14.4:
            im = self.card_frame("c04_lema", t, 9.6, wipe_at=11.95, wipe_len=0.7, zoom=(1.0, 1.06),
                                 place="Malcantone · verso il Monte Lema")
        # ---- 14.4-19.2 cockpit into the sun, flash on the last beat
        elif t < 19.2:
            im = self.full("k01_cockpit_sole", t, 14.4)
            if 15.0 <= t < 18.4:
                a = ease((t - 15.0) / 0.4) * (1 - ease((t - 18.0) / 0.4))
                shadow_text(im, (W / 2, 520), "MALCANTONE", font("x", 84), spacing=8, alpha=a)
                shadow_text(im, (W / 2, 610), "TICINO · SVIZZERA", font("m", 38), spacing=6, alpha=a)
            if t >= 18.75:
                k = (t - 18.75) / 0.45
                im = Image.blend(im, Image.new("RGB", (W, H), (255, 245, 230)), min(1, k * 2)) if k < 0.5 else \
                    Image.blend(Image.new("RGB", (W, H), (255, 245, 230)), Image.new("RGB", (W, H), 0), min(1, (k - 0.5) * 3))
        # ---- 19.2-28.8 the drop: a cut every half bar
        elif t < 28.8:
            # road level only (michi 2026-12-14: no flights over the low-detail plain and villages)
            # d10 stood inside a wall; d01 is used only for its first 0.6 s (then a roof), at half speed
            names = ["d01_tornanti_heli", "d02_muro_chase", "d03_ponte_side", "d04_magliaso_front34",
                     "d05_paese_road", "d06_cantonale_chase", "d09_cantonale_side", "d11_ponte_front"]
            skips = {"d04_magliaso_front34": 2.3, "d03_ponte_side": 1.0, "d01_tornanti_heli": 0.0,
                     "d09_cantonale_side": 1.2, "d11_ponte_front": 1.6}
            speeds = {"d01_tornanti_heli": 0.5}
            i = min(7, int((t - 19.2) / 1.2))
            t0 = 19.2 + i * 1.2
            if names[i] is None:   # the drone photo flips into the game on the last half bar
                im = self.card_frame("c05_drone_caslano", t, t0, wipe_at=t0 + 0.4, wipe_len=0.3, dur=1.2,
                                     zoom=(1.0, 1.04), place="Caslano e Magliaso dal drone")
            else:
                im = self.full(names[i], t, t0, speed=speeds.get(names[i], 1.0), skip=skips.get(names[i], 0.5))
            # a small punch-in on each cut
            p = 1 - ease((t - t0) / 0.25)
            if p > 0:
                s = 1 + 0.04 * p
                im = im.resize((int(W * s), int(H * s)), Image.BILINEAR)
                im = im.crop(((im.width - W) // 2, (im.height - H) // 2, (im.width - W) // 2 + W, (im.height - H) // 2 + H))
            if 21.6 <= t < 24.0:
                a = ease((t - 21.6) / 0.2) * (1 - ease((t - 23.8) / 0.2))
                sz = int(170 * (1 + 0.08 * (1 - ease((t - 21.6) / 0.3))))
                shadow_text(im, (W / 2, 700), "58 km²", font("x", sz), alpha=a, shadow=10)
                shadow_text(im, (W / 2, 830), "di Malcantone", font("s", 46), alpha=a)
            if 24.0 <= t < 27.0:
                a = ease((t - 24.0) / 0.2) * (1 - ease((t - 26.8) / 0.2))
                shadow_text(im, (W / 2, 720), "1 : 1", font("x", 150), alpha=a, shadow=10)
                shadow_text(im, (W / 2, 840), "dai dati di swisstopo", font("s", 46), alpha=a)
        # ---- 28.8-33.6 "Strade. Case. Ponti. Tutto da guidare."
        elif t < 29.9:
            im = self.card_frame("c02_pura_muro", t, 28.8, wipe_at=29.3, wipe_len=0.3, dur=1.1, zoom=(1.0, 1.03),
                                 place="Pura")
        elif t < 30.65:
            im = self.card_frame("c03_agno_case", t, 29.9, wipe_at=30.2, wipe_len=0.25, dur=0.75, zoom=(1.0, 1.03),
                                 place="Agno")
        elif t < 31.4:
            im = self.full("d03_ponte_side", t, 30.65, skip=1.7)
            shadow_text(im, (W / 2, 1180), "Ponte sulla Magliasina", font("m", 36), shadow=4)
        elif t < 33.6:
            im = self.full("k02_cockpit_lampioni", t, 31.4, skip=2.4)
        # ---- 33.6-38.4 sunset, then the evening
        elif t < 36.0:
            im = self.full("e03_tramonto_strada", t, 33.6)
            if t >= 35.7:
                im = Image.blend(im, self.full("e04_sera_lampioni", t, 36.0, skip=0.2), ease((t - 35.7) / 0.3))
        elif t < LENGTH:
            im = self.full("e04_sera_lampioni", t, 36.0, skip=0.2)
            if t >= 38.0:   # the end card
                k = ease((t - 38.0) / 0.6)
                bl = im.resize((W // 4, H // 4)).filter(ImageFilter.GaussianBlur(6)).resize((W, H))
                im = Image.blend(im, ImageEnhance.Brightness(bl).enhance(0.55), k)
                a1 = ease((t - 38.3) / 0.4)
                shadow_text(im, (W / 2, 640), "MAGLIASINA", font("x", 118), spacing=10, alpha=a1)
                shadow_text(im, (W / 2, 765), "N G", font("l", 92), fill=ORANGE, spacing=16, alpha=a1)
                a2 = ease((t - 38.6) / 0.4)
                shadow_text(im, (W / 2, 900), "Mappa GRATUITA per BeamNG.drive", font("s", 44), alpha=a2)
                a3 = ease((t - 39.7) / 0.4)
                d = ImageDraw.Draw(im, "RGBA")
                if a3 > 0:
                    f = font("x", 52)
                    txt = "LINK IN BIO"
                    w = d.textlength(txt, font=f) + 90
                    d.rounded_rectangle(((W - w) / 2, 990, (W + w) / 2, 1090), 50, fill=ORANGE + (int(255 * a3),))
                    d.text((W / 2, 1040), txt, font=f, fill=(20, 20, 20, int(255 * a3)), anchor="mm")
                    shadow_text(im, (W / 2, 1150), "wintrymichi.ch", font("m", 40), alpha=a3)
                a4 = ease((t - 40.2) / 0.5)
                shadow_text(im, (W / 2, 1800), "Musica: Sunset Drive – Future Joust", font("m", 24), alpha=a4 * 0.85,
                            shadow=3)
                shadow_text(im, (W / 2, 1838), "Foto: kaitu / Mapillary (CC BY-SA 4.0) · "
                            "Dominik Ulmer (CC BY 3.0), Wikimedia Commons", font("m", 19), alpha=a4 * 0.85, shadow=3)
        else:
            im = Image.new("RGB", (W, H))
        draw_subs(im, t)
        return im


def render(src, out, draft=False):
    reel = Reel(src)
    tmp = out + ".video.mp4"
    n = int(round(LENGTH * FPS))
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (W, H),
                          "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast" if draft else "slow",
                          "-crf", "23" if draft else "15", "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
    for i in range(n):
        im = reel.frame(i / FPS)
        p.stdin.write(np.asarray(im.convert("RGB"), np.uint8).tobytes())
        if i % 150 == 0:
            print("frame", i, "/", n, flush=True)
    p.stdin.close(); p.wait()
    mix(src, tmp, out)
    mix(src, tmp, out.replace(".mp4", "_senza_musica.mp4"), music=False)
    os.remove(tmp)


def mix(src, video, out, music=True):
    """Music from SONG0, ducked under the voice lines; voice placed by VOICE; -14 LUFS."""
    voce, brano = os.path.join(src, "voce.mp3"), os.path.join(src, "brano.mp3")
    parts, labels = [], []
    for k, (r0, f0, f1, _) in enumerate(VOICE):
        parts.append("[1:a]atrim=%.3f:%.3f,asetpts=PTS-STARTPTS,adelay=%d|%d[v%d]" % (max(0, f0 - 0.05), f1 + 0.15,
                     int((r0 - 0.05) * 1000), int((r0 - 0.05) * 1000), k))
        labels.append("[v%d]" % k)
    fc = ";".join(parts) + ";" + "".join(labels) + "amix=inputs=%d:normalize=0,aformat=channel_layouts=stereo," \
        "highpass=f=80,acompressor=threshold=-18dB:ratio=3:attack=5:release=120,volume=1.6[voice];" % len(labels)
    fc += "[0:a]atrim=%.3f:%.3f,asetpts=PTS-STARTPTS,afade=t=in:d=0.4,afade=t=out:st=%.2f:d=2.4,volume=0.8[mus];" % (
        SONG0, SONG0 + LENGTH, LENGTH - 2.4)
    fc += "[voice]asplit[vsc][vmix];[mus][vsc]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=350[duck];"
    fc += "[duck][vmix]amix=inputs=2:normalize=0,loudnorm=I=-14:TP=-1.0:LRA=9[a]"
    if not music:   # voice only, for the song from Instagram's own library (start it at SONG0)
        fc = fc.split("[0:a]")[0] + "[voice]apad,loudnorm=I=-16:TP=-1.0[a]"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", brano, "-i", voce, "-i", video, "-filter_complex", fc,
                    "-map", "2:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-ar", "48000",
                    "-t", str(LENGTH), "-movflags", "+faststart", out], check=True)


if __name__ == "__main__":
    render(sys.argv[1], sys.argv[2], "--draft" in sys.argv)
