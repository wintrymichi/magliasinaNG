#!/usr/bin/env python3
"""Posts the announcement of a map release in a Discord channel (.github/workflows/discord_changelog.yml).

The text is written by hand for every version, in Italian, in docs/discord/<tag>.md: "# title", then the message (how to
write it: docs/discord/README.md). It is read from this checkout or, when the release branch is not merged yet, at the
commit of the release run. Without the file nothing is sent. Below the text come the links and up to four pictures: the
in-game screenshots of the release notes, or the before/after renders when there are none.

  python3 discord_changelog.py --tag v3.5 --dry-run     # prints the message, sends nothing
  python3 discord_changelog.py --tag v3.6 --edit 1585704293518942243   # rewrites a message that was sent already
  python3 discord_changelog.py --news ticino            # docs/discord/ticino.md: news that is no release of the map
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
LAUNCHER_PAGE = "https://github.com/wintrymichi/magliasinaNG/releases/tag/launcher"
LOGO = "https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/web/img/logo/icon-512.png"
COLOUR = 0xE30613
MAX_TITLE, MAX_TEXT = 256, 3800  # Discord: 256 and, with the links, 4096 characters
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
MAX_PICTURES = 4  # a gallery of Discord holds four


def announcement(text):
    """The file of a version -> title and message."""
    m = re.match(r"# +(\S[^\n]*)\n(.*)\Z", text.strip() + "\n", re.S)
    if not m or not m.group(2).strip():
        raise ValueError("the announcement needs a first line '# title' and a text under it")
    title, body = m.group(1).strip(), m.group(2).strip()
    if len(title) > MAX_TITLE or len(body) > MAX_TEXT:
        raise ValueError(f"the announcement is too long: title {len(title)}/{MAX_TITLE}, text {len(body)}/{MAX_TEXT}")
    return title, body


def find_announcement(tag, commit=None):
    """The text of docs/discord/<tag>.md, here or at the commit; None when there is none."""
    path = f"docs/discord/{tag}.md"
    local = os.path.join(ROOT, path)
    if os.path.isfile(local):
        with open(local, encoding="utf-8") as f:
            return f.read()
    if commit:
        req = urllib.request.Request(f"https://raw.githubusercontent.com/{REPO}/{commit}/{path}",
                                     headers={"User-Agent": AGENT})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read().decode("utf-8")
        except urllib.error.HTTPError as e:
            if e.code != 404:
                raise
    return None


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


def message(release, text, urls=()):
    title, body = announcement(text)
    url = release["html_url"]
    links = f"[Tutte le novità]({url}) · [Launcher]({LAUNCHER}) · [Sito]({SITE})"
    embed = {
        "title": title,
        "url": url,
        "description": body + "\n\n" + links,
        "color": COLOUR,
        "timestamp": release["published_at"],
        "footer": {"text": "Il Malcantone in BeamNG.drive"},
    }
    if urls:
        embed["image"] = {"url": urls[0]}
    # Discord joins embeds with the same address into one, with their pictures as a gallery
    embeds = [embed] + [{"url": url, "image": {"url": u}} for u in urls[1:]]
    return {"username": "MagliasinaNG", "avatar_url": LOGO, "embeds": embeds, "allowed_mentions": {"parse": []}}


def news(text, now, commit=None):
    """A message that belongs to no release: the pictures are written at the end of its own file."""
    lines = text.splitlines()
    urls = pictures("\n".join(lines))
    text = "\n".join(line for line in lines if not line.startswith("!["))
    payload = message({"html_url": LAUNCHER_PAGE, "published_at": now}, text, reachable(urls, commit))
    embed = payload["embeds"][0]
    embed["description"] = embed["description"].replace("[Tutte le novità]", "[Come funziona]", 1)
    embed["footer"] = {"text": "MagliasinaNG per BeamNG.drive"}
    return payload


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


def send(webhook, payload, edit=None, tries=4):
    """Posts the message, or rewrites the message with the id `edit`. Only a refusal (429) is tried again: after a time-out it may have arrived already."""
    url = webhook.split("?")[0].rstrip("/")
    if edit:
        url, payload = f"{url}/messages/{edit}", {k: payload[k] for k in ("embeds", "allowed_mentions")}
    else:
        url += "?wait=true"
    req = urllib.request.Request(url, method="PATCH" if edit else "POST", data=json.dumps(payload).encode(),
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
    ap.add_argument("--news", metavar="NAME", help="send docs/discord/NAME.md instead of a release")
    ap.add_argument("--since", help="do nothing if the release was published before this time (ISO 8601)")
    ap.add_argument("--commit", help="commit where the pictures are when they are not on main yet")
    ap.add_argument("--edit", metavar="ID", help="rewrite this message of the channel instead of sending a new one")
    ap.add_argument("--dry-run", action="store_true", help="print the message, send nothing")
    a = ap.parse_args()

    if a.edit and not a.edit.isdigit():
        sys.exit("::error::--edit needs the id of a message (digits)")
    if a.news:
        if not re.fullmatch(r"[\w.-]+", a.news):
            sys.exit("::error::--news needs the name of a file in docs/discord, without .md")
        tag, text = a.news, find_announcement(a.news, a.commit)
        if text is None:
            sys.exit(f"::error::no docs/discord/{tag}.md: nothing sent")
        payload = news(text, datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"), a.commit)
    else:
        release = get_release(a.tag)
        tag = release["tag_name"]
        if not is_map(release):
            print(f"{tag} is not a stable version of the map: nothing to announce")
            return
        if a.since and when(release["published_at"]) < when(a.since):
            print(f"{tag} was published before {a.since}: nothing new to announce")
            return
        text = find_announcement(tag, a.commit)
        if text is None:
            sys.exit(f"::error::no docs/discord/{tag}.md: nothing sent. Write it (docs/discord/README.md), then start this "
                     f"workflow by hand with the tag {tag}")
        payload = message(release, text, reachable(pictures(release.get("body") or ""), a.commit))
    if a.dry_run:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return
    webhook = os.environ.get("DISCORD_WEBHOOK_URL", "").strip()
    if not webhook:
        print("::warning::the secret DISCORD_CHANGELOG_WEBHOOK is not set: nothing sent")
        return
    if not re.match(r"https://(\w+\.)?discord(app)?\.com/api/(v\d+/)?webhooks/\d+/", webhook):
        sys.exit("::error::DISCORD_CHANGELOG_WEBHOOK is not the address of a Discord webhook")
    print(f"{tag} {'rewritten' if a.edit else 'announced'}, message {send(webhook, payload, a.edit)}")


if __name__ == "__main__":
    main()
