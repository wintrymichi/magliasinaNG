"""Side-by-side pictures and the split-screen video of the MagliasinaNG vs BeamNG.Earth comparison (2026-12-22).

Input: the results folder of kit.ps1 encode: <res>/malcantone/<shot>.png|.mp4 and <res>/earth/<shot>.png|.mp4.
Output (<out>):
  pairs/<n>_<shot>.jpg     one picture per shot: our map above, BeamNG.Earth below, the same camera (1920 wide)
  split/<n>_<shot>.jpg     the same frame cut in the middle: our map left, Earth right
  comparison.mp4           title card, every shot as a split screen (8 s), end card with versions and settings

    python compose.py <res> <out> --ours "MagliasinaNG v3.5" --earth "BeamNG.Earth 1.11.6 beta" [--shots a,b,c]
"""
import argparse, json, os, subprocess, sys, tempfile

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
FONT = os.path.join(HERE, "..", "..", "..", "web", "fonts", "archivo-400-800-latin.woff2")
W, H = 1920, 1080
OURS_COL, EARTH_COL = (0, 84, 155), (40, 40, 40)      # Swiss blue for ours, neutral for theirs


def font(size, bold=True):
    f = ImageFont.truetype(FONT, size)
    try:
        f.set_variation_by_axes([800 if bold else 500, 100])
    except Exception:
        pass
    return f


def tag(draw, xy, text, col, size=34, anchor="la"):
    f = font(size)
    l, t, r, b = draw.textbbox(xy, text, font=f, anchor=anchor)
    draw.rectangle((l - 14, t - 10, r + 14, b + 10), fill=col)
    draw.text(xy, text, font=f, fill=(255, 255, 255), anchor=anchor)


def fit(im):
    im = im.convert("RGB")
    if im.size != (W, H):
        im = im.resize((W, int(round(im.size[1] * W / im.size[0]))), Image.LANCZOS).crop((0, 0, W, H))
    return im


def pair(a, b, title, ours, earth, dst, mo="", me=""):
    a, b = fit(Image.open(a)), fit(Image.open(b))
    head = 90
    im = Image.new("RGB", (W, head + 2 * H + 8), (18, 18, 18))
    im.paste(a, (0, head))
    im.paste(b, (0, head + H + 8))
    d = ImageDraw.Draw(im)
    d.text((30, head // 2), title, font=font(42), fill=(255, 255, 255), anchor="lm")
    tag(d, (30, head + 30), ours, OURS_COL)
    tag(d, (30, head + H + 8 + 30), earth, EARTH_COL)
    if mo:
        tag(d, (30, head + 96), mo, (0, 0, 0), size=24)
    if me:
        tag(d, (30, head + H + 8 + 96), me, (0, 0, 0), size=24)
    d.text((W - 30, head // 2), "same camera, same sun, same game settings", font=font(26, False), fill=(200, 200, 200),
           anchor="rm")
    im.save(dst, quality=90)


def split_overlay(title, ours, earth, dst, mo="", me=""):
    """Transparent 1920x1080 PNG: the middle line, the two labels with their numbers and the shot's title."""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle((W // 2 - 2, 0, W // 2 + 1, H), fill=(255, 255, 255, 230))
    tag(d, (30, 30), ours, OURS_COL + (235,))
    tag(d, (W - 30, 30), earth, EARTH_COL + (235,), anchor="ra")
    if mo:
        tag(d, (30, 96), mo, (0, 0, 0, 160), size=24)
    if me:
        tag(d, (W - 30, 96), me, (0, 0, 0, 160), size=24, anchor="ra")
    f = font(36)
    l, t, r, b = d.textbbox((W // 2, H - 50), title, font=f, anchor="mm")
    d.rectangle((l - 18, t - 12, r + 18, b + 12), fill=(0, 0, 0, 170))
    d.text((W // 2, H - 50), title, font=f, fill=(255, 255, 255), anchor="mm")
    im.save(dst)


def single_overlay(title, label, col, dst, metrics=""):
    """Transparent 1920x1080 PNG for one map at full screen (--layout seq): its label, its numbers, the shot's title."""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    tag(d, (30, 30), label, col + (235,), size=40)
    if metrics:
        tag(d, (30, 108), metrics, (0, 0, 0, 160), size=26)
    f = font(36)
    l, t, r, b = d.textbbox((W // 2, H - 50), title, font=f, anchor="mm")
    d.rectangle((l - 18, t - 12, r + 18, b + 12), fill=(0, 0, 0, 170))
    d.text((W // 2, H - 50), title, font=f, fill=(255, 255, 255), anchor="mm")
    im.save(dst)


def split_still(a, b, ovl, dst):
    a, b = fit(Image.open(a)), fit(Image.open(b))
    im = a.copy()
    im.paste(b.crop((W // 2, 0, W, H)), (W // 2, 0))
    im = Image.alpha_composite(im.convert("RGBA"), Image.open(ovl)).convert("RGB")
    im.save(dst, quality=90)


def card(lines, dst):
    im = Image.new("RGB", (W, H), (14, 16, 20))
    d = ImageDraw.Draw(im)
    y = H // 2 - 40 * len(lines)
    for text, size, col in lines:
        d.text((W // 2, y), text, font=font(size, size >= 40), fill=col, anchor="mm")
        y += int(size * 1.7)
    im.save(dst)


def metrics(res, m, name):
    """'82 fps avg · 1% low 55 · RAM 11.2 GB · VRAM 4.8 GB' for a shot of map m, from the real-time pass (fps.json) and
    kit.ps1's samples taken during it (mem.csv rows whose phase is 'measure <name>'); Earth's app separately."""
    out = []
    try:
        f = json.load(open(os.path.join(res, m, name + ".fps.json")))
        out.append("%.0f fps avg · 1%% low %.0f" % (f["avgFps"], f["low1Fps"]))
    except Exception:
        pass
    try:
        rows = [r.strip().split(",") for r in open(os.path.join(res, m, "mem.csv"))][1:]
        rows = [r for r in rows if len(r) >= 7 and r[1] == "measure " + name]
        if rows:
            ws = max(int(r[2]) for r in rows) / 1024
            vr = max(int(r[5]) - int(r[6]) for r in rows) / 1024
            app = max(int(r[4]) for r in rows) / 1024
            out.append("RAM %.1f GB" % ws + (" + Earth app %.1f GB" % app if m == "earth" and app > 0 else ""))
            if vr > 0:
                out.append("VRAM %.1f GB" % vr)
    except Exception:
        pass
    return "  ·  ".join(out)


def run(cmd):
    subprocess.run(cmd, check=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("res")
    ap.add_argument("out")
    ap.add_argument("--plan", default=os.path.join(HERE, "plan.json"))
    ap.add_argument("--ours", default="MagliasinaNG")
    ap.add_argument("--earth", default="BeamNG.Earth 1.11.6 beta")
    ap.add_argument("--game", default="BeamNG.drive 0.41")
    ap.add_argument("--settings", default="same graphics settings in both")
    ap.add_argument("--shots", default="")
    ap.add_argument("--layout", default="split", choices=("split", "seq"),
                    help="split: both maps side by side; seq: Earth at full screen, then our map at full screen")
    ap.add_argument("--seconds", type=float, default=0, help="seq: seconds of each clip (0 = whole clip)")
    ap.add_argument("--cuts", default="", help="seq: per shot 'name=start:seconds,...' (skip where the camera dips)")
    ap.add_argument("--pc", default="RTX 4070 12 GB", help="hardware line of the end card")
    ap.add_argument("--display", default="", help="resolution and graphics preset, e.g. 2560x1440 Ultra")
    a = ap.parse_args()
    plan = json.load(open(a.plan))
    cuts = {}
    for c in filter(None, a.cuts.split(",")):
        n, v = c.split("=")
        st, du = v.split(":")
        cuts[n] = (float(st), float(du))
    titles = {s["name"]: s["title"] for s in plan["shots"]}
    order = [s["name"] for s in plan["shots"]]
    if a.shots:
        order = a.shots.split(",")
    for sub in ("pairs", "split", "tmp"):
        os.makedirs(os.path.join(a.out, sub), exist_ok=True)
    clips = []
    tmp = os.path.join(a.out, "tmp")
    for k, name in enumerate(order, 1):
        title = titles.get(name, name).split(" (")[0]
        pa, pb = (os.path.join(a.res, m, name + ".png") for m in ("malcantone", "earth"))
        ovl = os.path.join(tmp, name + "_ovl.png")
        mo, me = metrics(a.res, "malcantone", name), metrics(a.res, "earth", name)
        print(name, "|", mo, "|", me)
        split_overlay(title, a.ours, a.earth, ovl, mo, me)
        if os.path.exists(pa) and os.path.exists(pb):
            pair(pa, pb, title, a.ours, a.earth, os.path.join(a.out, "pairs", "%02d_%s.jpg" % (k, name)), mo, me)
            split_still(pa, pb, ovl, os.path.join(a.out, "split", "%02d_%s.jpg" % (k, name)))
        va, vb = (os.path.join(a.res, m, name + ".mp4") for m in ("malcantone", "earth"))
        if a.layout == "seq" and os.path.exists(va) and os.path.exists(vb):
            for m, v, lab, col, met in (("earth", vb, a.earth, EARTH_COL, me), ("malcantone", va, a.ours, OURS_COL, mo)):
                o = os.path.join(tmp, "%s_%s_ovl.png" % (name, m))
                single_overlay(title, lab, col, o, met)
                c = os.path.join(tmp, "%02d_%s_%s.mp4" % (k, name, m))
                st, du = cuts.get(name, (0.0, a.seconds))
                cut = (["-ss", str(st)] if st > 0 else []) + (["-t", str(du)] if du > 0 else [])
                run(["ffmpeg", "-y", "-loglevel", "error"] + cut + ["-i", v, "-i", o, "-filter_complex",
                     "[0:v]scale=%d:%d,setsar=1[b];[b][1:v]overlay=0:0,fps=30,format=yuv420p[v]" % (W, H),
                     "-map", "[v]", "-an", "-c:v", "libx264", "-crf", "17", "-preset", "medium", c])
                clips.append(c)
        elif os.path.exists(va) and os.path.exists(vb):
            c = os.path.join(tmp, "%02d_%s.mp4" % (k, name))
            run(["ffmpeg", "-y", "-loglevel", "error", "-i", va, "-i", vb, "-i", ovl, "-filter_complex",
                 "[0:v]scale=%d:%d,setsar=1,crop=%d:%d:0:0[l];[1:v]scale=%d:%d,setsar=1,crop=%d:%d:%d:0[r];"
                 "[l][r]hstack[s];[s][2:v]overlay=0:0,fps=30,format=yuv420p[v]" % (W, H, W // 2, H, W, H, W // 2, H, W // 2),
                 "-map", "[v]", "-an", "-c:v", "libx264", "-crf", "17", "-preset", "medium", c])
            clips.append(c)
    if not clips:
        print("pictures done, no video pairs")
        return
    t1, t2 = os.path.join(tmp, "title.png"), os.path.join(tmp, "end.png")
    card([("Same place, same camera", 72, (255, 255, 255)),
          ("%s  vs  %s" % (a.ours, a.earth), 44, (220, 220, 220)),
          ("Malcantone, Ticino, Switzerland  ·  free camera, no car  ·  first Earth, then mine" if a.layout == "seq" else "Malcantone, Ticino, Switzerland  ·  free camera, no car", 30, (170, 170, 170))], t1)
    card([(a.ours + ": the Malcantone (58.6 km²) built for this one area, landmarks modelled by hand", 30, (230, 230, 230)),
          (a.earth + ": the whole planet streamed from open data (github.com/TecnaGamer/BeamNG.Earth)", 30, (230, 230, 230)),
          ("%s · %s · same sun (15 July, 16:30), clear sky" % (a.game, a.settings), 28, (170, 170, 170)),
          ("PC: %s · %s · FPS from a real-time pass of each shot (no cap, no capture)" % (a.pc, a.display), 28, (170, 170, 170)),
          ("RAM = the game's working set; Earth also runs its own app next to the game (shown apart); VRAM = GPU memory used minus the desktop", 24, (150, 150, 150)),
          ("Earth: Extreme preset, aerial photos (swisstopo), summer season", 28, (170, 170, 170))], t2)
    cards = []
    for png, sec in ((t1, 3), (t2, 5)):
        c = png[:-4] + ".mp4"
        run(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-t", str(sec), "-i", png, "-vf", "fps=30,format=yuv420p",
             "-c:v", "libx264", "-crf", "17", c])
        cards.append(c)
    lst = os.path.join(tmp, "list.txt")
    with open(lst, "w") as f:
        for c in [cards[0]] + clips + [cards[1]]:
            f.write("file '%s'\n" % os.path.abspath(c))
    dst = os.path.join(a.out, "comparison.mp4")
    run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", "-movflags", "+faststart", dst])
    print(dst)


if __name__ == "__main__":
    main()
