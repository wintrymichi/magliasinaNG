#!/usr/bin/env python3
"""Posts the short changelog of a map release in a Discord channel (.github/workflows/discord_changelog.yml).

The text comes from the notes of the GitHub release (docs/release/RELEASE_vX.Y.md):
  - the bullets of a section "## In brief", as they are, when the notes have one;
  - otherwise the first sentence of the bullets under "## What is new" and "## Fixes".
Above them the first sentence of the introduction, below them the links and up to four pictures: the
in-game screenshots of the notes, or the before/after renders when there are none.

  python3 discord_changelog.py --tag v3.5 --dry-run     # prints the message, sends nothing
  python3 discord_changelog.py --since 2026-12-22T17:00:00Z   # the latest release, only if published after that

DISCORD_WEBHOOK_URL is the address of the channel's webhook. It is a password: whoever has it can write in the channel,
so it is never printed. GITHUB_TOKEN is optional (a higher rate limit). Standard library only.
"""
import argparse
import datetime
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

REPO = os.environ.get("GITHUB_REPOSITORY") or "wintrymichi/magliasinaNG"
AGENT = "MagliasinaNG-changelog/1.0"  # Discord refuses Python's own user agent
SITE = "https://wintrymichi.ch"
LAUNCHER = "https://github.com/wintrymichi/magliasinaNG/releases/download/launcher/MagliasinaNG.exe"
LOGO = "https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/web/img/logo/icon-512.png"
COLOUR = 0xE30613
MAX_LINE, MAX_INTRO, MAX_NEW, MAX_FIXES, MAX_TEXT = 140, 300, 7, 3, 4000
MAX_PICTURES = 4  # a gallery of Discord holds four


def plain(text):
    """Markdown of the notes -> text for Discord: no links, code marks or issue numbers; the bold stays."""
    text = re.sub(r"\s*\(\[#\d+\]\([^)]*\)[^)]*\)", "", text)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"\s*\(issue #\d+\)", "", text)
    return re.sub(r"\s+", " ", text.replace("`", "")).strip()


def shorten(text, limit):
    """The first sentence of a text, at most `limit` characters, cut between words."""
    text = re.sub(r"\s+\([^()]*\)", "", plain(text))
    # a full stop followed by a capital: "3.5 m" and "vs. the" are no end of a sentence
    text = re.split(r"(?<=[.!?])\s+(?=[A-Z*])", text)[0]
    if len(text) > limit:
        # a clause that ends early enough is better than a cut in the middle; a list cut at a comma shows it goes on
        ends = [m.start() for m in re.finditer(r"[;:,]\s", text[:limit])]
        if ends and ends[-1] >= limit // 3:
            text = text[:ends[-1]] + ("…" if text[ends[-1]] == "," else "")
        else:
            text = text[:limit - 1].rsplit(" ", 1)[0] + "…"
    text = text.rstrip(" .;:,")
    return text + "**" if text.count("**") % 2 else text


def section(notes, title):
    m = re.search(rf"^## +{title}\b[^\n]*\n(.*?)(?=^## |\Z)", notes, re.M | re.S | re.I)
    return m.group(1) if m else ""


def bullets(text):
    """The top-level bullets, each with its continuation lines but without its sub-bullets."""
    out, inside = [], False
    for line in text.splitlines():
        if re.match(r"[-*] ", line):
            out.append(line[2:].strip())
            inside = True
        elif inside and re.match(r"\s+\S", line) and not re.match(r"\s+[-*] ", line):
            out[-1] += " " + line.strip()
        else:
            inside = False
    return out


def intro(notes):
    """The first paragraph after the one that says how to install the zips."""
    head = re.split(r"^## ", notes, maxsplit=1, flags=re.M)[0]
    parts = [p.strip() for p in re.split(r"\n\s*\n", head) if p.strip()]
    return shorten(parts[1], MAX_INTRO) + "." if len(parts) > 1 else ""


def brief(notes):
    own = bullets(section(notes, "In brief"))
    if own:
        lines = ["- " + plain(b) for b in own]
    else:
        new, fixes = bullets(section(notes, "What is new")), bullets(section(notes, "Fixes"))
        some = new[:MAX_NEW] + fixes[:MAX_FIXES]
        more = len(new) + len(fixes) - len(some)
        if more == 1:  # the line "and 1 more" would take the same room
            some, more = new + fixes, 0
        lines = ["- " + shorten(b, MAX_LINE) for b in some]
        if more:
            lines.append(f"- …and {more} more")
    text = intro(notes)
    for line in lines:
        if len(text) + len(line) > MAX_TEXT:
            break
        text += ("\n" if text.count("\n") or not text else "\n\n") + line
    return text.strip()


def pictures(notes):
    """The pictures to show: the in-game screenshots, or the before/after renders when the notes have none.

    The heading over a picture says what it is ("Screenshots in the game", "Pictures (renders of the level, ...)").
    """
    game, compare, other, heading = [], [], [], ""
    for line in notes.splitlines():
        if line.startswith("#"):
            heading = line
        for alt, url in re.findall(r"!\[([^\]]*)\]\((https://[^)\s]+)\)", line):
            if re.search(r"\bin[- ](the[- ])?game\b", heading, re.I) and not re.search(r"render", heading, re.I):
                game.append(url)
            elif re.search(r"before.*after|prima_dopo", alt + " " + url, re.I):
                compare.append(url)
            else:
                other.append(url)
    return game or compare or other


def reachable(urls, commit):
    """The first MAX_PICTURES that exist: on main, or at the commit (on main only after the merge of the docs)."""
    out = []
    for url in urls:
        tries = [url] + ([url.replace("/main/", f"/{commit}/", 1)] if commit and "/main/" in url else [])
        out += [u for u in tries if exists(u)][:1]
        if len(out) == MAX_PICTURES:
            break
    return out


def message(release, urls=()):
    tag, url = release["tag_name"], release["html_url"]
    text = brief(release.get("body") or "")
    links = f"[Full changelog]({url}) · [Launcher]({LAUNCHER}) · [Website]({SITE})"
    embed = {
        "title": f"MagliasinaNG {tag} is out",
        "url": url,
        "description": (text + "\n\n" + links).strip(),
        "color": COLOUR,
        "timestamp": release["published_at"],
        "footer": {"text": "Malcantone map for BeamNG.drive"},
    }
    if urls:
        embed["image"] = {"url": urls[0]}
    # Discord joins embeds with the same address into one, with their pictures as a gallery
    embeds = [embed] + [{"url": url, "image": {"url": u}} for u in urls[1:]]
    return {"username": "MagliasinaNG", "avatar_url": LOGO, "embeds": embeds, "allowed_mentions": {"parse": []}}


def is_map(release):
    """A stable version of the map: not a nightly, a draft or the launcher's own release."""
    return bool(re.fullmatch(r"v\d+(\.\d+)*", release["tag_name"])) and not release["draft"] and not release["prerelease"]


def when(text):
    return datetime.datetime.fromisoformat(text.replace("Z", "+00:00"))


def get_release(tag):
    headers = {"User-Agent": AGENT, "Accept": "application/vnd.github+json"}
    if os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    what = f"tags/{tag}" if tag else "latest"
    req = urllib.request.Request(f"https://api.github.com/repos/{REPO}/releases/{what}", headers=headers)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def exists(url):
    try:
        req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": AGENT})
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status == 200
    except OSError:
        return False


def send(webhook, payload, tries=4):
    """Posts the message. Only a refusal (429) is tried again: after a time-out it may have arrived already."""
    req = urllib.request.Request(webhook.split("?")[0] + "?wait=true", data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json", "User-Agent": AGENT})
    for i in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)["id"]
        except urllib.error.HTTPError as e:
            if e.code == 429 and i < tries - 1:
                time.sleep(min(float(e.headers.get("Retry-After") or 5), 60))
                continue
            sys.exit(f"::error::Discord answered {e.code}: {e.read(300).decode(errors='replace')}")
        except urllib.error.URLError as e:
            sys.exit(f"::error::Discord not reached: {e.reason}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tag", help="release to announce (default: the latest)")
    ap.add_argument("--since", help="do nothing if the release was published before this time (ISO 8601)")
    ap.add_argument("--commit", help="commit where the pictures are when they are not on main yet")
    ap.add_argument("--dry-run", action="store_true", help="print the message, send nothing")
    a = ap.parse_args()

    release = get_release(a.tag)
    tag = release["tag_name"]
    if not is_map(release):
        print(f"{tag} is not a stable version of the map: nothing to announce")
        return
    if a.since and when(release["published_at"]) < when(a.since):
        print(f"{tag} was published before {a.since}: nothing new to announce")
        return
    payload = message(release, reachable(pictures(release.get("body") or ""), a.commit))
    if a.dry_run:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return
    webhook = os.environ.get("DISCORD_WEBHOOK_URL", "").strip()
    if not webhook:
        print("::warning::the secret DISCORD_CHANGELOG_WEBHOOK is not set: nothing sent")
        return
    if not re.match(r"https://(\w+\.)?discord(app)?\.com/api/(v\d+/)?webhooks/\d+/", webhook):
        sys.exit("::error::DISCORD_CHANGELOG_WEBHOOK is not the address of a Discord webhook")
    print(f"{tag} announced, message {send(webhook, payload)}")


if __name__ == "__main__":
    main()
