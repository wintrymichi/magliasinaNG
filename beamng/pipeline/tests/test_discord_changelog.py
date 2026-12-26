"""beamng/release/discord_changelog.py: the announcement of a release for Discord."""
import io
import json
import os
import sys
import urllib.error

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "release"))
import discord_changelog as dc  # noqa: E402

NOTES = """**MagliasinaNG v9.9** for BeamNG.drive. Put the zips in `mods`.

The test release: faster ([#31](https://x/31)), with 3.5 m more road. A second sentence.

## What is new
- **Speed cameras** at 8 places ([#83](https://x/83)): a flash.
- **Buildings**:
  - a sub-bullet that stays out;
- Plain `code` bullet
  on two lines. Second sentence.

## Known issues
- Not a novelty.

![one](https://raw.githubusercontent.com/o/r/main/a.jpg)
"""


def release(**k):
    return {"tag_name": "v9.9", "html_url": "https://x/v9.9", "published_at": "2026-12-24T12:00:00Z", "draft": False,
            "prerelease": False, "body": NOTES, **k}


TEXT = "# Un titolo\n\nDue parole.\n\n- **Una** cosa\n"
DISCORD = os.path.join(HERE, "..", "..", "..", "docs", "discord")


def test_title_and_text():
    assert dc.announcement(TEXT) == ("Un titolo", "Due parole.\n\n- **Una** cosa")
    for bad in ("no title\n\ntext", "# only a title\n", "# t\n" + "x" * 5000):
        with pytest.raises(ValueError):
            dc.announcement(bad)


@pytest.mark.parametrize("name", sorted(n for n in os.listdir(DISCORD) if n.startswith("v")))
def test_every_announcement_can_be_sent(name):
    with open(os.path.join(DISCORD, name), encoding="utf-8") as f:
        embed = dc.message(release(), f.read())["embeds"][0]
    assert name[:-3] in embed["title"] and len(embed["description"]) < 2000


def test_screenshots_first_then_before_and_after():
    def pics(version):
        with open(os.path.join(HERE, "..", "..", "..", "docs", "release", f"RELEASE_{version}.md"), encoding="utf-8") as f:
            return dc.pictures(f.read())

    assert len(pics("v3.5")) == 10
    assert all("/screenshots/v3.1.2/" in u for u in pics("v3.1.2"))  # its renders stay out
    assert [u.rsplit("/", 1)[1] for u in pics("v3.4")][0] == "v34-curio-municipio.jpg"  # renders only
    assert not any("kurhaus" in u for u in pics("v3.4"))  # a single render, no comparison
    embeds = dc.message(release(), TEXT, ["a", "b", "c"])["embeds"]
    assert [e["image"]["url"] for e in embeds] == ["a", "b", "c"] and len({e["url"] for e in embeds}) == 1


def test_news_has_its_pictures_in_its_own_file(monkeypatch):
    monkeypatch.setattr(dc, "exists", lambda url: True)
    with open(os.path.join(DISCORD, "ticino.md"), encoding="utf-8") as f:
        embeds = dc.news(f.read(), "2026-12-24T19:00:00+00:00")["embeds"]
    assert len(embeds) == 4 and "![" not in embeds[0]["description"] and "Gottardo" in embeds[0]["description"]
    for e in embeds:
        assert os.path.isfile(os.path.join(DISCORD, "img", e["image"]["url"].rsplit("/", 1)[1]))


def test_only_stable_versions_of_the_map():
    assert dc.is_map(release())
    assert not dc.is_map(release(tag_name="launcher"))
    assert not dc.is_map(release(prerelease=True))
    assert not dc.is_map(release(draft=True))


def run(monkeypatch, capsys, *args, webhook="https://discord.com/api/webhooks/1/secret", text=TEXT, **k):
    sent = []
    monkeypatch.setattr(dc, "get_release", lambda tag: release(**k))
    monkeypatch.setattr(dc, "exists", lambda url: "/abc/" in url)
    monkeypatch.setattr(dc, "find_announcement", lambda tag, commit: text)
    monkeypatch.setattr(dc, "send", lambda url, payload, edit: sent.append(payload) or "42")
    monkeypatch.setenv("DISCORD_WEBHOOK_URL", webhook)
    monkeypatch.setattr(sys, "argv", ["x", *args])
    dc.main()
    out = capsys.readouterr().out
    assert "secret" not in out or not webhook
    return sent, out


def test_an_old_release_is_not_announced_again(monkeypatch, capsys):
    assert run(monkeypatch, capsys, "--since", "2026-12-24T12:00:01Z")[0] == []
    sent, _ = run(monkeypatch, capsys, "--since", "2026-12-24T11:50:00Z", "--commit", "abc")
    assert sent[0]["embeds"][0]["image"]["url"] == "https://raw.githubusercontent.com/o/r/abc/a.jpg"
    assert sent[0]["allowed_mentions"] == {"parse": []}


def test_nothing_sent_without_webhook_or_in_a_dry_run(monkeypatch, capsys):
    assert run(monkeypatch, capsys, webhook="")[0] == []
    assert run(monkeypatch, capsys, "--dry-run")[0] == []
    with pytest.raises(SystemExit):
        run(monkeypatch, capsys, webhook="https://example.com/api/webhooks/1/secret")


def test_nothing_sent_without_the_text(monkeypatch, capsys):
    with pytest.raises(SystemExit, match="docs/discord/v9.9.md"):
        run(monkeypatch, capsys, text=None)


def test_edit_rewrites_the_message(monkeypatch):
    calls = []
    monkeypatch.setattr(dc.urllib.request, "urlopen", lambda req, timeout: calls.append(req) or io.BytesIO(b'{"id": "7"}'))
    dc.send("https://discord.com/api/webhooks/1/x", dc.message(release(), TEXT), "7")
    assert calls[0].method == "PATCH" and calls[0].full_url.endswith("/webhooks/1/x/messages/7")
    assert set(json.loads(calls[0].data)) == {"embeds", "allowed_mentions"}


def test_send_waits_when_discord_says_so(monkeypatch):
    calls = []

    def urlopen(req, timeout):
        calls.append(req)
        if len(calls) == 1:
            raise urllib.error.HTTPError(req.full_url, 429, "slow down", {"Retry-After": "0"}, io.BytesIO(b""))
        return io.BytesIO(b'{"id": "7"}')

    monkeypatch.setattr(dc.urllib.request, "urlopen", urlopen)
    assert dc.send("https://discord.com/api/webhooks/1/x", {"a": 1}) == "7"
    assert calls[1].full_url.endswith("?wait=true") and json.loads(calls[1].data) == {"a": 1}
