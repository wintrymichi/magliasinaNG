"""Puts the zips of a version on a GitHub release together with their update files (zip_patch.py), so the launcher downloads
only what changed. The one way to publish a zip that players install:

    python publish_zips.py --tag nightly --match 'magliaso_pura*.zip' --old-tag v3.5 NEW.zip [NEW_skin.zip]

1. the old versions: the zips on the release now (what players of this release have) and those of every --old-tag;
2. a new zip not written by Python's zipfile is written again (zip_patch.normalise), IN PLACE: do this before testing or
   signing off a zip. --as-is leaves the bytes alone (a stable release takes the tested nightly's bytes);
3. the update files, one per old version and zip; 4. upload of the update files (one for another zip than the one on the release is ignored by the launcher);
5. with --prune: zips of --match that the new version does not have leave the release, and so do the update files to them;
6. upload of the zips, last: while it runs the launcher finds no version rather than half of one.

Needs gh (GH_TOKEN, GH_REPO) and gcc. --dry-run does everything but touch the release (release.yml: the update files lie
beside the zips and go up with them; the tag need not exist).
"""
import argparse
import fnmatch
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

import zip_patch

USEFUL = 0.8                # an update file that saves less than a fifth stays off the release
LIMIT = 2147483648          # GitHub refuses an asset of 2 GiB


def gh(*args, **kw):
    """gh, again after a minute when it fails (GitHub's 503 stopped a copy of the Ticino, 2026-12-26). A DELETE that did go
    through before its answer failed gives 404 the second time: done."""
    for wait in (5, 20, 60, None):
        r = subprocess.run(["gh", *args], check=False, **(kw if kw.get("capture_output") else {"stderr": subprocess.PIPE, **kw}))
        if r.returncode == 0 or ("DELETE" in args and wait != 5 and b"404" in (r.stderr or b"")):
            return r
        print((r.stderr or b"").decode(errors="replace").strip(), file=sys.stderr, flush=True)
        if wait is None:
            r.check_returncode()
        time.sleep(wait)


def assets(tag, unfinished=False):
    """{name: (sha256 or None, id)} of a release (a draft too), {} when there is no such release. unfinished: the uploads that
    never ended too, {name: (sha256 or None, id, ended)}."""
    repo = os.environ["GH_REPO"]
    one = subprocess.run(["gh", "api", "repos/%s/releases/tags/%s" % (repo, tag)], capture_output=True)
    rid = json.loads(one.stdout)["id"] if one.returncode == 0 else None
    for page in range(1, 6):            # a draft is not found by its tag
        if rid:
            break
        rows = json.loads(gh("api", "repos/%s/releases?per_page=100&page=%d" % (repo, page), capture_output=True).stdout)
        rid = next((r["id"] for r in rows if r["tag_name"] == tag), None)
        if len(rows) < 100:
            break
    out = {}
    if rid is None:
        return out
    for page in range(1, 11):
        rows = json.loads(gh("api", "repos/%s/releases/%d/assets?per_page=100&page=%d" % (repo, rid, page),
                             capture_output=True).stdout)
        for a in rows:
            ended = a.get("state", "uploaded") == "uploaded"
            if ended or unfinished:
                out[a["name"]] = ((a.get("digest") or "")[7:] or None, a["id"]) + ((ended,) if unfinished else ())
        if len(rows) < 100:
            break
    return out


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def fetch(tag, name, sha, folder):
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, name)
    for i in range(5):
        time.sleep(i * 20)
        if subprocess.run(["gh", "release", "download", tag, "--pattern", name, "--dir", folder, "--clobber"]).returncode == 0 \
                and (sha is None or sha256(path) == sha):
            return path
        print("%s of %s: again" % (name, tag), flush=True)
    raise SystemExit("%s of %s could not be downloaded" % (name, tag))


def drop_unfinished(tag, name):
    """An upload that stopped half way leaves an asset "starter" of that name: it goes, or the name is taken."""
    for n, (_, i, done) in assets(tag, True).items():
        if n == name and not done:
            gh("api", "-X", "DELETE", "repos/%s/releases/assets/%d" % (os.environ["GH_REPO"], i))


def upload(tag, path):
    # 2 GB take 2 minutes; one hung for 35 with the old base gone from the public release (Ticino, 2026-12-27)
    limit = 300 + os.path.getsize(path) / 3e6
    for i in range(5):
        time.sleep(i * 20)
        try:
            if subprocess.run(["gh", "release", "upload", tag, path, "--clobber"], timeout=limit).returncode == 0:
                return
        except subprocess.TimeoutExpired:
            print("%s: no end after %.0f s" % (os.path.basename(path), limit), flush=True)
        drop_unfinished(tag, os.path.basename(path))
        print("%s: again" % os.path.basename(path), flush=True)
    raise SystemExit("%s could not be uploaded" % path)


def is_zip(name, match):
    return name.endswith(".zip") and "report" not in name.lower() and fnmatch.fnmatchcase(name, match)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("zips", nargs="+")
    ap.add_argument("--tag", required=True)
    ap.add_argument("--match", required=True, help="names of the zips of a version on the releases")
    ap.add_argument("--old-tag", action="append", default=[], help="another release whose players update to this one")
    ap.add_argument("--as-is", action="store_true")
    ap.add_argument("--prune", action="store_true")
    ap.add_argument("--resume", action="store_true",
                    help="a run that stopped while it replaced the zips: the update files on the release are the right ones, only the zips go on")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--jobs", type=int, default=os.cpu_count() or 2)
    a = ap.parse_args(argv)

    if not a.as_is:
        for z in a.zips:
            if zip_patch.normalise(z, z + ".n"):
                os.replace(z + ".n", z)
    new = {os.path.basename(z): (z, sha256(z)) for z in a.zips}
    for n, (z, _) in new.items():
        if os.path.getsize(z) >= LIMIT:
            raise SystemExit("%s has 2 GiB or more: GitHub refuses it" % n)

    here = assets(a.tag)
    work = tempfile.mkdtemp(prefix="old_zips_", dir=os.environ.get("RUNNER_TEMP"))
    try:
        olds, seen = [], {frozenset(s for _, s in new.values())}
        for k, tag in enumerate([] if a.resume else [a.tag] + a.old_tag):
            rel = here if tag == a.tag else assets(tag)
            names = {n: v[0] for n, v in rel.items() if is_zip(n, a.match)}
            key = frozenset(names.values())
            if not names or key in seen:
                print("%s: %s" % (tag, "no such zips" if not names else "the same zips as another version"), flush=True)
                continue
            seen.add(key)
            olds.append([fetch(tag, n, s, os.path.join(work, str(k))) for n, s in sorted(names.items())])
        made = set()
        for n, (z, sha) in new.items():
            for old in olds:
                patch = os.path.join(os.path.dirname(z), zip_patch.patch_name(z, old))
                try:
                    stats = zip_patch.make(z, [old], patch, a.jobs)
                except Exception as e:  # the version matters more: without its update file the launcher downloads the zip whole
                    print("::warning::no update file for %s: %s: %s" % (n, type(e).__name__, e), flush=True)
                    continue
                if stats["patch"] + stats["download"][0] > USEFUL * os.path.getsize(z):
                    print("%s: not worth it" % os.path.basename(patch), flush=True)
                    os.remove(patch)
                    continue
                made.add(os.path.basename(patch))
                if not a.dry_run:
                    upload(a.tag, patch)
        # before the zips: replacing one takes minutes, and a launcher that looks then must not find an old part of the map alone
        gone = [n for n in here if n not in new and is_zip(n, a.match)] if a.prune else []
        for n in here:                  # update files to an older zip, or of a zip that is gone
            of = n[:n.rfind(".zip.") + 4]
            if not a.resume and n.endswith(zip_patch.SUFFIX) and n not in made and is_zip(of, a.match) and (of in new or of in gone or of not in here):
                gone.append(n)
        for n in gone:
            print("%s leaves %s" % (n, a.tag), flush=True)
            if not a.dry_run:
                gh("api", "-X", "DELETE", "repos/%s/releases/assets/%d" % (os.environ["GH_REPO"], here[n][1]))
        for n, (z, sha) in new.items():
            if a.dry_run or here.get(n, (None,))[0] == sha:
                print("%s: %s" % (n, "dry run" if a.dry_run else "there already"), flush=True)
            else:
                drop_unfinished(a.tag, n)
                upload(a.tag, z)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
